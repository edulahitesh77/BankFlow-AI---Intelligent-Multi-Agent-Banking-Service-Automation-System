"""Three independent audit transactions. No gateway branch database connection."""

import time
import uuid
from sqlalchemy import text
from fastapi import APIRouter, Header, Depends

from app.auth.encryption import encrypt_field, decrypt_field
from app.database import get_db, SessionLocal
from app.models.branch import Branch
from app.models.federation_event import FederationEvent
from app.federation.schemas import CrossBranchRequest
from app.federation.security import (
    BRANCH_SECRETS,
    ELIGIBLE,
    POOL,
    binding,
    mac,
    valid_mac,
    policy,
    rpc,
    make_request,
    canonical,
    digest,
)
from app.live.protocol import now

internal = APIRouter()


def journal(req, side):
    return dict(
        side=side,
        source=req.source_branch_id,
        nonce=req.nonce,
        correlation=req.correlation_id,
        digest=digest(binding(req)),
    )


def claim(db, req, side):
    return db.execute(
        text("""INSERT INTO federation_journal(side,source,nonce,correlation,digest,sealed)
           VALUES (:side,:source,:nonce,:correlation,:digest,:sealed)
           ON CONFLICT DO NOTHING RETURNING nonce"""),
        dict(
            journal(req, side),
            sealed=encrypt_field(req.model_dump_json()) if side == "SOURCE" else None,
        ),
    ).first()


def recorded(db, req, side):
    return db.scalar(
        text("""SELECT receipt FROM federation_journal WHERE
        side=:side AND source=:source AND nonce=:nonce AND digest=:digest"""),
        journal(req, side),
    )


def audit(db, req, side, result, save=False):
    event_id = side + "-" + uuid.uuid4().hex
    response = dict(result, **{side.lower() + "_audit": event_id})
    db.add(
        FederationEvent(
            federation_event_id=event_id,
            source_branch_id=req.source_branch_id,
            destination_branch_id=req.destination_branch_id,
            request_id=req.request_id,
            event_type=side,
            requested_scope=req.requested_scope,
            authorization_result=result["authorization_result"],
            correlation_id=req.correlation_id,
            event_status=result["status"],
            response_payload=response,
        )
    )
    if save:
        db.execute(
            text("""UPDATE federation_journal SET receipt=:receipt,sealed=NULL
              WHERE side=:side AND source=:source AND nonce=:nonce AND digest=:digest"""),
            dict(journal(req, side), receipt=canonical(response).decode()),
        )
    db.flush()
    return response


def denied(code, status="REJECTED"):
    return dict(status=status, authorization_result=code, confirmed=False)


def attest(req, branch, purpose, result):
    return dict(result=result, proof=mac(branch, purpose, [binding(req), result]))


def check_reply(req, branch, purpose, reply):
    result = reply["result"]
    if not valid_mac(branch, purpose, [binding(req), result], reply.get("proof")):
        raise ValueError("Response authentication failed")
    return result


def exchange(db, req, signature, recovery=False):
    source, dest = req.source_branch_id, req.destination_branch_id
    signed = valid_mac(
        source, "recover" if recovery else "submit", binding(req), signature
    )
    error = policy(req, not recovery) if signed else "INVALID_SIGNATURE"
    saved = False
    if error:
        result = denied(error)
    elif claim(db, req, "GATEWAY"):
        # Reserve the nonce durably before leaving this database. A crash now
        # permits receipt lookup only, even when the destination never replied.
        db.commit()
        receipt = db.scalar(
            text("""SELECT receipt FROM federation_journal WHERE
            side=:side AND source=:source AND nonce=:nonce AND digest=:digest
            FOR UPDATE"""),
            journal(req, "GATEWAY"),
        )
        if receipt:
            if recovery:
                return receipt
            result = denied("REPLAY")
        else:
            saved = True
    else:
        previous = db.execute(
            text("""SELECT receipt FROM federation_journal
            WHERE side=:side AND source=:source AND nonce=:nonce AND digest=:digest
            FOR UPDATE"""),
            journal(req, "GATEWAY"),
        ).first()
        if recovery and previous is not None:
            if previous.receipt is not None:
                return previous.receipt
            saved = True
        else:
            result = denied("REPLAY")
    claimed = saved
    if saved:
        active = (
            db.query(Branch)
            .filter(
                Branch.branch_id.in_([source, dest]),
                Branch.branch_status == "ACTIVE",
                Branch.is_gateway_enabled.is_(True),
            )
            .count()
            == 2
        )
        if not active:
            result = denied("BRANCH_DISABLED", "FAILED")
        else:
            purpose = "receipt" if recovery else "confirm"
            try:
                reply, tls = rpc(
                    dest,
                    "/" + purpose,
                    req.model_dump(),
                    mac(dest, purpose, binding(req)),
                    timeout=3,
                )
                result = check_reply(req, dest, "destination", reply)
                result = dict(result, destination_tls=tls, response_authenticated=True)
            except Exception:
                # Do not finalize an ambiguous gateway receipt. Source will reconcile
                # with the destination's committed receipt, never repeat the query.
                if recovery:
                    raise
                result = denied("DESTINATION_UNAVAILABLE", "FAILED")
                saved = False
    result.update(
        signature_valid=signed,
        replay=(
            "BLOCKED"
            if result["authorization_result"] == "REPLAY"
            else "CLAIMED"
            if claimed
            else "NOT CLAIMED"
        ),
        source_branch_id=source,
        destination_branch_id=dest,
        requested_scope=req.requested_scope,
        correlation_id=req.correlation_id,
        request_id=req.request_id,
        timestamp=now().isoformat(),
    )
    result = audit(db, req, "GATEWAY", result, saved)
    db.commit()
    return result


@internal.post("/internal/exchange", include_in_schema=False)
def signed_exchange(
    req: CrossBranchRequest, x_signature: str = Header(""), db=Depends(get_db)
):
    result = exchange(db, req, x_signature)
    if not BRANCH_SECRETS.get(req.source_branch_id):
        return {"result": result}
    return attest(req, req.source_branch_id, "gateway", result)


@internal.post("/internal/reconcile", include_in_schema=False)
def signed_receipt(
    req: CrossBranchRequest, x_signature: str = Header(""), db=Depends(get_db)
):
    result = exchange(db, req, x_signature, True)
    if not BRANCH_SECRETS.get(req.source_branch_id):
        return {"result": result}
    return attest(req, req.source_branch_id, "reconciliation", result)


def outbound(req, mode="VALID", recovering=False):
    if req.source_branch_id != POOL or not BRANCH_SECRETS.get(POOL):
        raise ValueError("Source outside signing boundary")
    replay = mode == "REPLAY"
    if not replay and not recovering:
        with SessionLocal.begin() as db:
            if not claim(db, req, "SOURCE"):
                return audit(db, req, "SOURCE", denied("REPLAY"))
            audit(
                db,
                req,
                "OUTBOUND",
                dict(status="PENDING", authorization_result="PENDING"),
            )
    start = time.monotonic()
    signature = mac(POOL, "recover" if recovering else "submit", binding(req))
    if mode == "INVALID_KEY":
        signature = "0" * 64
    try:
        path = "/internal/reconcile" if recovering else "/internal/exchange"
        reply, tls = rpc("backend", path, req.model_dump(), signature)
        result = check_reply(
            req, POOL, "reconciliation" if recovering else "gateway", reply
        )
        result.update(source_tls=tls, gateway_response_authenticated=True)
    except Exception:
        result = denied("GATEWAY_UNAVAILABLE", "FAILED")
    pending = result["authorization_result"] in (
        "DESTINATION_UNAVAILABLE",
        "GATEWAY_UNAVAILABLE",
    )
    result.update(
        latency_ms=round((time.monotonic() - start) * 1000, 2),
        correlation_id=req.correlation_id,
        source_branch_id=POOL,
        destination_branch_id=req.destination_branch_id,
        requested_scope=req.requested_scope,
    )
    with SessionLocal.begin() as db:
        if recovering and pending:
            return result
        return audit(
            db,
            req,
            "SOURCE",
            dict(result, reconciled=recovering),
            not pending and not replay,
        )


def reconcile():
    """Repair orphan receipts without changing any banking decision."""
    with SessionLocal() as db:
        pending = db.scalars(
            text("""SELECT sealed FROM federation_journal
            WHERE side='SOURCE' AND receipt IS NULL AND started < now()-interval '20 seconds'
            ORDER BY started LIMIT 3""")
        ).all()
    for sealed in pending:
        outbound(
            CrossBranchRequest.model_validate_json(decrypt_field(sealed)),
            recovering=True,
        )


def verify_request(r, customer, payload):
    if (
        POOL != r.branch_id
        or POOL not in BRANCH_SECRETS
        or not customer.identity_ref
        or r.origin_branch_id not in BRANCH_SECRETS
        or not payload.get("remote_account")
    ):
        return False
    try:
        req = make_request(
            r.origin_branch_id,
            ELIGIBLE,
            r.request_id,
            dict(
                subject=customer.identity_ref,
                service=r.service_type.value,
                account=payload["remote_account"],
            ),
        )
        result = outbound(req)
        return (
            result["authorization_result"] == "AUTHORIZED"
            and result["confirmed"] is True
            and result["status"] == "SUCCESS"
        )
    except Exception:
        return False
