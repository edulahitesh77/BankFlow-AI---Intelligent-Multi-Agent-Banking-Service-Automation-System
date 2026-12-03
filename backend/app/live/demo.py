"""Branch-only fixtures. Each run owns new requests. Reset never erases history."""

import uuid
from fastapi import HTTPException
from sqlalchemy import text

from app.models.request import Request, RequestStatus, ServiceType
from app.models.customer import Customer
from app.models.account import Account
from app.live.pipeline import pool, COUNT
from app.live.protocol import POOL, CUSTOMER, emit, canonical, ring, unseal
from app.federation.security import ACCOUNT, ELIGIBLE, KYC, make_request, BRANCH_SECRETS
from app.federation.gateway import outbound
from app.schemas.request import CorrectServiceRequest
from app.services.request_service import RequestService
from app.services.audit_service import AuditService

MODES = {
    "VALID",
    "INVALID_KEY",
    "OUTSIDE_SCOPE",
    "DUPLICATE_REPLAY",
    "NEGATIVE",
    "OFFLINE",
}
LAB = {
    "success",
    "ciphertext",
    "signature",
    "metadata",
    "key",
    "recipient",
    "duplicate",
    "version",
    "retry",
    "exhaust",
    "outage",
}


def federation(dest, mode, scope, run):
    if (
        dest not in BRANCH_SECRETS
        or dest == POOL
        or mode not in MODES
        or scope not in (ACCOUNT, ELIGIBLE, KYC)
    ):
        raise HTTPException(400, "Invalid federation fixture")
    query = {"subject": "CLASSROOM-B" if mode == "NEGATIVE" else "CLASSROOM-A"}
    if scope != KYC:
        query["account"] = "CLASSROOM-A-" + dest
    if scope == ELIGIBLE:
        query["service"] = "CHEQUE_BOOK"
    req = make_request(
        dest, "UNPERMITTED" if mode == "OUTSIDE_SCOPE" else scope, run, query
    )
    result = outbound(req, mode)
    if mode == "DUPLICATE_REPLAY":
        second = outbound(req, "REPLAY")
        second["first_attempt"] = result
        return second
    return result


def create(
    db, run, experiment, service="CHEQUE_BOOK", dest=None, lab=False, hold=False
):
    customer = db.query(Customer).filter_by(identity_ref="CLASSROOM-A").one()
    acc = db.query(Account).filter_by(customer_id=customer.id, branch_id=POOL).one()
    rid = "DEMO-" + uuid.uuid4().hex[:20]
    payload = {
        "account_id": acc.id,
        "cheque_leaves": 50,
        "delivery_preference": "Standard Postal",
    }
    if service == "DEBIT_CARD_REPLACEMENT":
        payload = {
            "account_id": acc.id,
            "replacement_reason": "Lost Card (simulation only)",
        }
    if experiment == "incomplete":
        del payload["cheque_leaves"]
    if dest:
        payload["remote_account"] = (
            "CLASSROOM-B-" if experiment == "negative" else "CLASSROOM-A-"
        ) + dest
    r = Request(
        request_id=rid,
        customer_id=customer.id,
        account_id=acc.id,
        service_type=ServiceType(service),
        execution_mode="LIVE",
        branch_id=POOL,
        origin_branch_id=dest,
        requires_federation=bool(dest),
        run_id=run,
        experiment=experiment,
        payload=payload,
    )
    db.add(r)
    db.flush()
    if not lab:
        pool().customer_agent.publish_request_created(db, r)
        return
    original = emit(
        db,
        r,
        "REQUEST_CREATED",
        CUSTOMER,
        "DEMO_" + experiment.upper(),
        experiment=experiment,
    )
    if hold or experiment == "outage":
        db.execute(
            text("""UPDATE outbox SET due=clock_timestamp()+interval '100 years',status='HELD'
            WHERE request_id=:r"""),
            {"r": rid},
        )
    envelope = db.scalar(
        text("SELECT envelope FROM outbox WHERE request_id=:r"), {"r": rid}
    )
    return dict(
        original=original,
        envelope=envelope,
        tag_bits=128,
        held=hold or experiment == "outage",
    )


def benchmark_next(db, request):
    if request.experiment != "FIFO":
        return
    db.flush()
    db.execute(text("SELECT pg_advisory_xact_lock(31013)"))
    others = db.query(Request).filter_by(run_id=request.run_id)
    if (
        others.filter(Request.request_status != RequestStatus.COMPLETED).count()
        or others.filter_by(experiment="LEAST_LOADED").count()
    ):
        return
    db.info.pop("cause", None)
    for _ in range(others.count()):
        create(db, request.run_id, "LEAST_LOADED")


def replay(db, delivery, actor):
    o = (
        db.execute(
            text("SELECT * FROM outbox WHERE id=:id FOR UPDATE"), dict(id=delivery)
        )
        .mappings()
        .first()
    )
    if not o or o["status"] != "DEAD_LETTER" or not o["published"]:
        raise HTTPException(
            409, "Only confirmed transient dead letters can be replayed"
        )
    r = db.query(Request).filter_by(request_id=o["request_id"]).with_for_update().one()
    from app.live.pipeline import STAGES

    marker = f"DLQ:{delivery}:"
    if (
        o["event"] in STAGES
        and r.request_status == RequestStatus.HUMAN_REVIEW
        and r.assignment_version == o["version"] + 1
        and r.recovery_reason in (marker + "0", marker + "1")
        and r.reason_code == "RETRY_LIMIT"
    ):
        r.review_required = r.recovery_reason == marker + "1"
        r.recovery_reason = None
        r.reason_code = "AUTHORIZED_RESTART"
        r.request_status = RequestStatus.NEW
        if r.run_id and r.experiment == "exhaust":
            r.experiment = "restored"
        db.info["cause"] = o["message_id"]
        emit(db, r, "REQUEST_CREATED", CUSTOMER, "AUTHORIZED_RESTART")
        db.execute(
            text("UPDATE outbox SET result='RESTART_AUTHORIZED' WHERE id=:id"),
            dict(id=delivery),
        )
        AuditService.record_event(
            db,
            "RESTART_AUTHORIZED",
            request_id=r.request_id,
            description=f"Staff {int(actor)} restarted delivery {delivery} from intake",
            auto_commit=False,
        )
        db.commit()
        return dict(status="PENDING")
    if r.assignment_version != o["version"] or (
        o["event"] in STAGES and STAGES[o["event"]] != r.request_status
    ):
        raise HTTPException(409, "Stale delivery")
    if r.run_id and r.experiment == "exhaust":
        r.experiment = "restored"
    db.execute(
        text("""UPDATE outbox SET published=NULL,dlq=false,due=now(),retries=0,ack_sent=NULL,
          status='PENDING',result='AUTHORIZED_REPLAY' WHERE id=:id"""),
        dict(id=delivery),
    )
    AuditService.record_event(
        db,
        "ENCRYPTED_REPLAY",
        request_id=r.request_id,
        description=f"Portal staff ID {int(actor)} authorized delivery {delivery}",
        auto_commit=False,
    )
    db.commit()
    return dict(status="PENDING")


def execute(db, body):
    action = body.get("action", "start")
    mode = body.get("mode", "VALID")
    run = ("OFFLINE-" if mode == "OFFLINE" else "RUN-") + uuid.uuid4().hex[:16]
    dest = body.get("dest") or ("CHE001" if POOL != "CHE001" else "BLR001")
    if action == "replay":
        return replay(db, int(body["delivery"]), body["actor"])
    if action == "publish":
        result = db.execute(
            text("""UPDATE outbox SET due=now(),status='PENDING'
            WHERE status='HELD' AND request_id IN (SELECT request_id FROM requests WHERE run_id=:run)
            RETURNING id"""),
            dict(run=body["run"]),
        ).first()
        if not result:
            raise HTTPException(409, "No staged envelope")
        db.commit()
        return dict(status="PENDING")
    if action == "correct":
        r = (
            db.query(Request)
            .filter_by(run_id=body["run"], experiment="incomplete")
            .one()
        )
        RequestService.submit_correction(
            db,
            r.customer_id,
            r.request_id,
            CorrectServiceRequest(
                payload={
                    "account_id": r.account_id,
                    "cheque_leaves": 50,
                    "delivery_preference": "Standard Postal",
                }
            ),
        )
        return dict(run=body["run"])
    if action == "federation":
        return dict(
            run=run, exchange=federation(dest, mode, body.get("scope", ACCOUNT), run)
        )
    if action == "lab":
        if mode not in LAB:
            raise HTTPException(400, "Unknown lab preset")
        if body.get("delivery"):
            row = db.execute(
                text("""SELECT envelope FROM outbox o JOIN requests r USING(request_id)
                WHERE o.id=:id AND o.event='REQUEST_CREATED' AND r.run_id IS NOT NULL
                AND o.status='PROCESSED'"""),
                dict(id=int(body["delivery"])),
            ).first()
            if not row:
                raise HTTPException(400, "Select a processed synthetic intake delivery")
            source = unseal(canonical(row.envelope), "intake", ring(), db)
            service = source["payload"]["service_type"]
        else:
            source = None
            service = "CHEQUE_BOOK"
        result = create(db, run, mode, service, lab=True, hold=bool(body.get("hold")))
        db.commit()
        return dict(run=run, lab=result, source=source)
    if mode not in (
        "normal",
        "concurrent",
        "incomplete",
        "failure",
        "human",
        "FIFO",
        "federated",
        "negative",
    ):
        raise HTTPException(400, "Unknown scenario")
    n = 6 if mode == "FIFO" else min(COUNT + 1, 8) if mode == "concurrent" else 1
    for _ in range(n):
        create(
            db,
            run,
            mode,
            "DEBIT_CARD_REPLACEMENT" if mode == "human" else "CHEQUE_BOOK",
            dest if mode in ("federated", "negative") else None,
        )
    db.commit()
    return dict(run=run)
