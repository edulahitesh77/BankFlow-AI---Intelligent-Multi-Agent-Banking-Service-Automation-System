"""Private HTTPS service. This process can connect only to its own database."""

import hmac
import os
from fastapi import FastAPI, Depends, Header, HTTPException
from app.database import get_db
from app.models.customer import Customer
from app.models.account import Account
from app.federation.schemas import CrossBranchRequest
from app.federation.security import binding, valid_mac, policy, POOL, KYC, ELIGIBLE
from app.federation.gateway import denied, claim, recorded, audit, attest

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def evaluate(db, req):
    q = req.query_params
    c = db.query(Customer).filter_by(identity_ref=q["subject"], branch_id=POOL).first()
    if not c or not c.user.is_active:
        return False
    if req.requested_scope == KYC:
        return c.kyc_ok
    owned = (
        db.query(Account.id)
        .filter_by(
            synthetic_account_number=q["account"],
            branch_id=POOL,
            customer_id=c.id,
            account_status="ACTIVE",
        )
        .first()
    )
    return bool(
        owned
        and (
            req.requested_scope != ELIGIBLE or (c.kyc_ok and q["service"] in c.eligible)
        )
    )


def confirm(db, req, signature, receipt=False):
    purpose = "receipt" if receipt else "confirm"
    if req.destination_branch_id != POOL or not valid_mac(
        POOL, purpose, binding(req), signature
    ):
        raise HTTPException(403, "Destination authentication failed")
    if policy(req, not receipt):
        raise HTTPException(403, "Invalid scope or request")
    if not claim(db, req, "DESTINATION"):
        result = recorded(db, req, "DESTINATION") if receipt else None
        if not result:
            result = denied("REPLAY")
    else:
        if receipt:
            result = denied("INTERRUPTED", "FAILED")
        elif (
            req.request_id.startswith("OFFLINE-")
            and os.getenv("DEMO_ENABLED") == "true"
        ):
            # Intentional per-run refusal. Other requests stay online.
            result = denied("SIMULATED_OFFLINE", "FAILED")
        else:
            result = dict(
                status="SUCCESS",
                authorization_result="AUTHORIZED",
                confirmed=evaluate(db, req),
            )
        result = audit(db, req, "DESTINATION", result, True)
    db.commit()
    return attest(req, POOL, "destination", result)


@app.post("/submit")
def submit(req: CrossBranchRequest, x_signature: str = Header("")):
    from app.federation.gateway import outbound

    if req.source_branch_id != POOL or not valid_mac(
        POOL, "submit", binding(req), x_signature
    ):
        raise HTTPException(403, "Source authentication failed")
    return attest(req, POOL, "source", outbound(req))


@app.post("/confirm")
def inbound(req: CrossBranchRequest, x_signature: str = Header(""), db=Depends(get_db)):
    return confirm(db, req, x_signature)


@app.post("/receipt")
def lookup(req: CrossBranchRequest, x_signature: str = Header(""), db=Depends(get_db)):
    return confirm(db, req, x_signature, True)


def control(x_control: str = Header("")):
    if not x_control or not hmac.compare_digest(x_control, os.environ["CONTROL_KEY"]):
        raise HTTPException(403, "Controller required")


@app.post("/inspect", dependencies=[Depends(control)])
def inspect(body: dict, db=Depends(get_db)):
    from app.live.evidence import snapshot
    from app.live.journey import journey_detail, journey_list

    if "journeys" in body:
        return dict(requests=journey_list(db, **body["journeys"]))
    if "journey" in body:
        return dict(journey=journey_detail(db, body["journey"]))

    return snapshot(db, body.get("run"), body.get("summary", False))


@app.post("/classroom", dependencies=[Depends(control)])
def classroom(body: dict, db=Depends(get_db)):
    from app.live.demo import execute

    if os.getenv("DEMO_ENABLED") != "true":
        raise HTTPException(403, "Teaching mode disabled")
    return execute(db, body)
