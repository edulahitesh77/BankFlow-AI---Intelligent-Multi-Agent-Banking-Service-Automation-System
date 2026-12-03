"""Registered AMQPS consumers. Inbox identity is (message_id, recipient)."""

import hashlib
import json
import logging
import os
import signal
import threading
import time
from pathlib import Path

from sqlalchemy import text
from app.config import settings
from app.database import SessionLocal
from app.messaging.connection import connection_manager
from app.live.protocol import GROUPS, POOL, Rejected, ring, unseal
from app.live.pipeline import Capacity, handle, register, heartbeat
from app.live.dispatch import state, tls_version

logger = logging.getLogger(__name__)


def receive(db, raw, group):
    fingerprint = hashlib.sha256(raw).hexdigest()
    row = (
        db.execute(
            text(
                """SELECT * FROM outbox WHERE digest=:d AND recipient=:g FOR UPDATE"""
            ),
            dict(d=fingerprint, g=group),
        )
        .mappings()
        .first()
    )
    params = dict(d=fingerprint, g=group, id=row["id"] if row else None)
    authenticated = False
    try:
        start = time.perf_counter_ns()
        m = unseal(raw, group, ring(), db)
        params["elapsed"] = (time.perf_counter_ns() - start) / 1000
        if not row or (row["message_id"], row["version"], row["request_id"]) != (
            m["message_id"],
            m["version"],
            m["request_id"],
        ):
            raise Rejected("UNCOMMITTED_EVENT")
        if row["status"] != "DELIVERED":
            # Includes a duplicate racing a scheduled retry or interrupted publish.
            params["outcome"] = "DUPLICATE"
            db.execute(
                text("UPDATE outbox SET duplicates=duplicates+1 WHERE id=:id"), params
            )
        else:
            authenticated = True
            db.info["rules"] = ["Signature, GCM and event policy", "Committed delivery"]
            with db.begin_nested():
                actor, result = handle(db, m, row["retries"])
                if m["reason"] == "AUTHORIZED_RESTART":
                    db.execute(
                        text("""UPDATE agent_failures SET recovery_status='RECOVERED',
                        recovered_at=clock_timestamp() WHERE error_details IN
                        (SELECT 'Delivery ' || id FROM outbox WHERE message_id=:cause
                         AND request_id=:rid AND result='RESTART_AUTHORIZED')
                        AND recovery_status='ESCALATED_TO_HUMAN'"""),
                        dict(cause=m["causation_id"], rid=m["request_id"]),
                    )
                if row["result"] or row["retries"]:
                    db.execute(
                        text("""UPDATE agent_failures SET recovery_status='RECOVERED',
                        recovered_at=clock_timestamp()
                        WHERE failure_type='REPEATED_PROCESSING_FAILURE'
                        AND error_details=:tag AND recovered_at IS NULL"""),
                        dict(tag=f"Delivery {row['id']}"),
                    )
                db.flush()
            params.update(
                actor=actor, outcome=result, rules=json.dumps(db.info["rules"])
            )
            db.execute(
                text("""UPDATE outbox SET status='PROCESSED',actor=:actor,result=:outcome,
                processed=clock_timestamp(),rules=:rules,decrypt_us=:elapsed WHERE id=:id"""),
                params,
            )
    except Rejected as exc:
        params["outcome"] = str(exc)
        if row and row["status"] == "DELIVERED":
            db.execute(
                text("""UPDATE outbox SET status='REJECTED',result=:outcome,dlq=true,
                published=NULL,processed=clock_timestamp() WHERE id=:id"""),
                params,
            )
    except Exception as exc:
        if not authenticated or not row or row["status"] != "DELIVERED":
            raise
        capacity = isinstance(exc, Capacity)
        limit = 30 if capacity else settings.RABBITMQ_MAX_RETRIES
        dead = row["retries"] >= limit
        params.update(
            dead=dead,
            status="DEAD_LETTER" if dead else "RETRY",
            outcome="RETRY_LIMIT"
            if dead
            else "WAITING_FOR_CAPACITY"
            if capacity
            else "TRANSIENT_FAILURE",
            delay=0
            if dead
            else min(8, (0.25 if capacity else 1) * 2 ** min(row["retries"], 6)),
        )
        db.execute(
            text("""UPDATE outbox SET status=:status,result=:outcome,dlq=:dead,
            retries=retries+1,published=NULL,due=clock_timestamp()+:delay*interval '1 second'
            WHERE id=:id"""),
            params,
        )
        if not capacity:
            logger.warning("Delivery %d failed (%s)", row["id"], type(exc).__name__)
        if dead:
            from app.live.pipeline import escalate_exhaustion
            from app.models.failure_record import AgentFailure
            import uuid

            db.add(
                AgentFailure(
                    failure_id=uuid.uuid4().hex,
                    request_code=row["request_id"],
                    failure_type="REPEATED_PROCESSING_FAILURE",
                    error_details=f"Delivery {row['id']}",
                    recovery_status=escalate_exhaustion(db, row),
                )
            )
    # Unknown input is never persisted verbatim, including malformed plaintext.
    db.execute(
        text("""INSERT INTO receipts(delivery,digest,recipient,outcome)
        VALUES (:id,:d,:g,:outcome)"""),
        params,
    )
    return params["id"]


def callback(ch, method, properties, body):
    try:
        with SessionLocal.begin() as db:
            delivery = receive(db, body, method.consumer_tag)
    except Exception:
        ch.basic_nack(method.delivery_tag, requeue=True)
        raise
    ch.basic_ack(method.delivery_tag)
    if delivery:
        with SessionLocal.begin() as db:
            db.execute(
                text("""UPDATE outbox SET ack_sent=clock_timestamp() WHERE id=:id
                AND status IN ('PROCESSED','REJECTED','DEAD_LETTER') AND ack_sent IS NULL"""),
                dict(id=delivery),
            )


def run():
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    server = None
    if POOL not in ("MAIN", "TEST"):
        import uvicorn
        from app.federation.branch import app

        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="0.0.0.0",
                port=int(os.getenv("BANKFLOW_BRANCH_PORT", "8443")),
                access_log=False,
                ssl_certfile=os.getenv("BANKFLOW_TLS_CERT", "/tls/cert.pem"),
                ssl_keyfile=os.getenv("BANKFLOW_TLS_KEY", "/tls/key.pem"),
                log_level="warning",
            )
        )
        threading.Thread(target=server.run, daemon=True).start()
    beat = 0
    while not stop.is_set():
        try:
            ch = connection_manager.get_sync_channel()
            with SessionLocal.begin() as db:
                register(db)
            ch.basic_qos(prefetch_count=2)
            for group in GROUPS:
                ch.basic_consume(
                    "live." + group, callback, auto_ack=False, consumer_tag=group
                )
            report = 0
            while ch.is_open and not stop.is_set():
                ch.connection.process_data_events(time_limit=0.5)
                if time.monotonic() >= report:
                    queues = {}
                    for group in (*GROUPS, "dead"):
                        q = ch.queue_declare("live." + group, passive=True).method
                        queues[group] = dict(
                            ready=q.message_count, consumers=q.consumer_count
                        )
                    with SessionLocal.begin() as db:
                        heartbeat(db, beat)
                        state(db, "worker", dict(tls=tls_version(ch), queues=queues))
                    if server and beat % 6 == 0:
                        from app.federation.gateway import reconcile

                        reconcile()
                    Path(os.getenv("BANKFLOW_READY_FILE", "/tmp/ready")).touch()
                    report = time.monotonic() + 5
                    beat += 1
            ch.stop_consuming()
        except Exception as exc:
            logger.error("Worker reconnecting (%s)", type(exc).__name__)
            stop.wait(2)
        finally:
            connection_manager.close_all()
    if server:
        server.should_exit = True


if __name__ == "__main__":
    run()
