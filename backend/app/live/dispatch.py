"""Independent publisher. No signing or encryption keys are mounted here."""

import logging
import signal
import threading
import time

import pika
from sqlalchemy import text

from app.database import SessionLocal
from app.messaging.connection import connection_manager
from app.live.protocol import canonical


def state(db, name, value):
    db.execute(
        text("""INSERT INTO runtime_state(name,value) VALUES (:n,:v)
        ON CONFLICT(name) DO UPDATE SET value=EXCLUDED.value,updated=clock_timestamp()"""),
        dict(n=name, v=canonical(value).decode()),
    )


def tls_version(channel):
    # Pika BlockingConnection currently has no public negotiated TLS accessor.
    sock = channel.connection._impl._transport._sock
    if not sock.getpeercert() or not sock.context.check_hostname:
        raise RuntimeError("Unverified broker")
    return sock.version()


def flush(db, channel):
    tls = tls_version(channel)
    row = (
        db.execute(
            text("""SELECT * FROM outbox WHERE published IS NULL AND due<=now()
                  ORDER BY due,id LIMIT 1 FOR UPDATE SKIP LOCKED""")
        )
        .mappings()
        .first()
    )
    if not row:
        return False
    for _ in range(2 if row["reason"] == "DEMO_DUPLICATE" and not row["dlq"] else 1):
        channel.basic_publish(
            "live",
            "dead" if row["dlq"] else row["recipient"],
            canonical(row["envelope"]),
            pika.BasicProperties(delivery_mode=2, content_type="application/json"),
            mandatory=True,
        )
    db.execute(
        text("""UPDATE outbox SET published=clock_timestamp(),first_published=COALESCE(first_published,clock_timestamp()),tls=:tls,
        status=CASE WHEN dlq THEN status ELSE 'DELIVERED' END WHERE id=:id"""),
        dict(id=row["id"], tls=tls),
    )
    return True


def run():
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    faults = 0
    report = 0
    while not stop.is_set():
        try:
            ch = connection_manager.get_sync_channel()
            ch.connection.process_data_events(time_limit=0)
            with SessionLocal.begin() as db:
                if time.monotonic() >= report:
                    state(db, "dispatcher", dict(circuit="CLOSED", tls=tls_version(ch)))
                    report = time.monotonic() + 5
                sent = flush(db, ch)
            faults = 0
            if not sent:
                stop.wait(0.12)
        except Exception as exc:
            logging.warning("Delivery pending (%s)", type(exc).__name__)
            faults += 1
            report = 0
            try:
                with SessionLocal.begin() as db:
                    state(
                        db, "dispatcher", dict(circuit="OPEN", error=type(exc).__name__)
                    )
            except Exception:
                pass
            connection_manager.close_all()
            stop.wait(min(15, 2 ** min(faults, 4)))
    connection_manager.close_all()


if __name__ == "__main__":
    run()
