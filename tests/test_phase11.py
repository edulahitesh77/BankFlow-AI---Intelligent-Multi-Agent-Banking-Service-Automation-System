"""Phase 11 uses the deployed crypto functions and an isolated PostgreSQL pool."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text

from app.database import BranchDatabaseManager
from app.live import protocol as wire
from app.live.pipeline import handle, pool, register, agent
from app.models.account import Account
from app.models.customer import Customer
from app.models.request import Request, RequestStatus as S, ServiceType
from app.messaging.worker import receive
from app.live.unity import manifest
from app.live.evidence import snapshot


def document():
    rid = uuid.uuid4().hex
    return dict(
        schema="bf1",
        branch=wire.POOL,
        destination=wire.POOL,
        request_id=rid,
        correlation_id=rid,
        causation_id=None,
        version=0,
        message_id=str(uuid.uuid4()),
        sender=wire.CUSTOMER,
        recipient="intake",
        event="REQUEST_CREATED",
        timestamp=wire.now().isoformat(),
        reason="CREATED",
        payload={"service_type": "CHEQUE_BOOK"},
    )


def test_observable_metadata_and_nonce(db_session):
    m = document()
    keys = wire.ring()
    body = wire.seal(db_session, m, keys)
    assert set(body) == wire.META | {"signature", "ciphertext"}
    raw = wire.canonical(body)
    for value in (m["request_id"], m["message_id"], m["event"], "CHEQUE_BOOK"):
        assert value.encode() not in raw
    assert wire.unseal(raw, "intake", keys, db_session) == m
    with db_session.begin_nested() as sp:
        second = wire.seal(db_session, m, keys)
        sp.rollback()
    third = wire.seal(db_session, m, keys)
    assert len({w["nonce"][8:] for w in (body, second, third)}) == 3


@pytest.mark.parametrize(
    "field",
    [
        "ciphertext",
        "nonce",
        "signature",
        "signer",
        "recipient",
        "branch",
        "kid",
        "schema",
        "wrong_key",
        "json",
    ],
)
def test_intake_rejects_altered_wire(db_session, field):
    keys = wire.ring()
    b = wire.seal(db_session, document(), keys, wrong_key=field == "wrong_key")
    if field in b:
        b[field] = ("0" if b[field][0] != "0" else "1") + b[field][1:]
    raw = wire.canonical(b) if field != "json" else b"[]"
    with pytest.raises(wire.Rejected):
        wire.unseal(raw, "intake", keys, db_session)


@pytest.mark.parametrize(
    "change",
    [
        {"sender": wire.VERIFY},
        {"recipient": "service"},
        {"event": "APPROVE"},
        {"payload": {"service_type": "CHEQUE_BOOK", "extra": {"value": "x"}}},
        {"payload": {"service_type": {"nested": "x"}}},
        {"payload": {"service_type": "x"}},
        {"version": True},
        {"correlation_id": "OTHER"},
    ],
)
def test_strict_allowlist(change):
    with pytest.raises(wire.Rejected):
        wire.validate(dict(document(), **change))


def test_each_event_has_a_closed_route_policy():
    for event, (senders, recipients, fields) in wire.RULES.items():
        for sender in set(wire.AGENTS + (wire.REVIEW,)) - set(senders):
            m = dict(document(), sender=sender, recipient=recipients[0], event=event)
            with pytest.raises(wire.Rejected, match="UNAUTHORIZED_ROUTE"):
                wire.validate(m)
        for recipient in set(wire.GROUPS) - set(recipients):
            m = dict(
                document(), sender=next(iter(senders)), recipient=recipient, event=event
            )
            with pytest.raises(wire.Rejected, match="UNAUTHORIZED_ROUTE"):
                wire.validate(m)


def request(db, customer, acc):
    run = "TEST-" + uuid.uuid4().hex
    r = Request(
        request_id=run,
        customer_id=customer.id,
        account_id=acc.id,
        service_type=ServiceType.CHEQUE_BOOK,
        execution_mode="LIVE",
        branch_id=customer.branch_id,
        payload={
            "account_id": acc.id,
            "cheque_leaves": 50,
            "delivery_preference": "Standard Postal",
        },
        run_id=run,
    )
    db.add(r)
    db.flush()
    return r


def test_gate_and_versions(db_session, sample_customer_and_account):
    db = db_session
    r = request(db, *sample_customer_and_account)
    check = pool().verification_agent.verify_request_prerequisites
    r.account_id = None
    assert check(db, r)[1] == "ACCOUNT_MISSING"
    r.account_id = sample_customer_and_account[1].id
    r.requires_federation = True
    assert check(db, r)[1] == "FEDERATION_NOT_CONFIRMED"
    r.assignment_version = 1
    m = dict(document(), request_id=r.request_id)
    for v, code in [(0, "STALE_VERSION"), (2, "FUTURE_VERSION")]:
        with pytest.raises(wire.Rejected, match=code):
            handle(db, dict(m, version=v), 0)
    r.request_status = S.QUEUED
    with pytest.raises(wire.Rejected, match="OWNER_MISMATCH"):
        handle(
            db,
            dict(
                m,
                version=1,
                event="REQUEST_ACCEPTED",
                sender=wire.WORKERS[0],
                recipient="verification",
            ),
            0,
        )


def test_transaction_rollback(db_session, sample_customer_and_account):
    with db_session.begin_nested() as sp:
        r = request(db_session, *sample_customer_and_account)
        rid = r.request_id
        wire.emit(db_session, r, "REQUEST_CREATED", wire.CUSTOMER)
        sp.rollback()
    assert not db_session.query(Request).filter_by(request_id=rid).first()
    assert (
        db_session.scalar(
            text("SELECT count(*) FROM outbox WHERE request_id=:r"), dict(r=rid)
        )
        == 0
    )


def test_concurrent_service_delivery():
    # Two physical PostgreSQL sessions race for the same inbox and business row.
    # Only the delivery setup is synthetic. The separate live script checks AMQPS.
    def session():
        return BranchDatabaseManager.get_session("BLR001", is_test=True)

    with session() as db:
        register(db)
        db.flush()
        customer = db.query(Customer).filter_by(identity_ref="CLASSROOM-A").one()
        acc = db.query(Account).filter_by(customer_id=customer.id).one()
        r = request(db, customer, acc)
        run = r.run_id
        r.request_status = S.VERIFIED
        owner = agent(db, wire.WORKERS[0])
        assert not owner.current_request_id
        owner.current_request_id = r.id
        r.assigned_agent_id = owner.id
        wire.emit(db, r, "VERIFICATION_COMPLETED", wire.VERIFY)
        raw = wire.canonical(
            db.execute(
                text("""UPDATE outbox SET status='DELIVERED'
          WHERE request_id=:r RETURNING envelope"""),
                dict(r=run),
            ).scalar_one()
        )
        db.commit()
    sync = Barrier(2)

    def consume(_):
        with session() as db:
            sync.wait(timeout=10)
            receive(db, raw, "service")
            db.commit()

    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(consume, range(2)))
    with session() as db:
        data = snapshot(db, run)
        assert data["requests"][0]["request_status"] == "COMPLETED"
        assert data["messages"][-1]["duplicates"] == 1
        assert sorted(d["outcome"] for d in data["receipts"]) == [
            "COMPLETED",
            "DUPLICATE",
        ]
        done = [m for m in data["messages"] if m["event"] == "SERVICE_COMPLETED"]
        assert len(done) == 2 and len({m["message_id"] for m in done}) == 1
        replay = manifest(data, run)
        assert replay.schema_version == "1.1.0"
        assert replay.total_ticks == len(data["messages"]) + 1
        assert all(e.encrypted for e in replay.events)


@pytest.mark.parametrize(
    "event",
    [
        "REQUEST_CREATED",
        "REQUEST_CLASSIFIED",
        "REQUEST_ACCEPTED",
        "VERIFICATION_COMPLETED",
        "REVIEW_APPROVED",
        "SERVICE_COMPLETED",
    ],
)
def test_retry_limit(db_session, sample_customer_and_account, monkeypatch, event):
    from app.live.pipeline import STAGES
    from app.live.demo import replay
    from app.messaging import worker
    from fastapi import HTTPException

    db = db_session
    register(db)
    r = request(db, *sample_customer_and_account)
    r.request_status = STAGES.get(event, S.COMPLETED)
    r.approved_version = 0
    if event in ("REQUEST_ACCEPTED", "VERIFICATION_COMPLETED"):
        owner = agent(db, wire.WORKERS[0])
        owner.current_request_id = r.id
        r.assigned_agent_id = owner.id
    senders, groups, _ = wire.RULES[event]
    wire.emit(db, r, event, next(iter(senders)))
    db.flush()
    row = (
        db.execute(
            text(
                "UPDATE outbox SET retries=30,status='DELIVERED' WHERE request_id=:r AND recipient=:g RETURNING *"
            ),
            dict(r=r.request_id, g=groups[0]),
        )
        .mappings()
        .one()
    )

    def fail(*args):
        raise RuntimeError()

    with monkeypatch.context() as patch:
        patch.setattr(worker, "handle", fail)
        receive(db, wire.canonical(row["envelope"]), groups[0])
    db.flush()
    dead = (
        db.execute(
            text("UPDATE outbox SET published=now() WHERE id=:id RETURNING *"),
            dict(id=row["id"]),
        )
        .mappings()
        .one()
    )
    assert dead["status"] == "DEAD_LETTER" and dead["envelope"] == row["envelope"]
    if event == "SERVICE_COMPLETED":
        assert r.request_status == S.COMPLETED and r.assignment_version == 0
        return
    assert r.request_status == S.HUMAN_REVIEW and r.assignment_version == 1
    assert (
        r.assigned_agent_id is None and r.approved_version is None and r.review_required
    )
    if event in ("REQUEST_ACCEPTED", "VERIFICATION_COMPLETED"):
        assert owner.current_request_id is None
    assert (
        db.execute(
            text(
                "SELECT count(*) FROM outbox WHERE cause=:c AND event='HUMAN_REVIEW_REQUIRED'"
            ),
            dict(c=row["message_id"]),
        ).scalar()
        == 2
    )
    replay(db, row["id"], 1)
    assert r.request_status == S.NEW and r.review_required
    fresh = db.execute(
        text("SELECT envelope FROM outbox WHERE cause=:c AND event='REQUEST_CREATED'"),
        dict(c=row["message_id"]),
    ).scalar_one()
    assert wire.unseal(wire.canonical(fresh), "intake", wire.ring(), db)["version"] == 1
    with pytest.raises(HTTPException):
        replay(db, row["id"], 1)
