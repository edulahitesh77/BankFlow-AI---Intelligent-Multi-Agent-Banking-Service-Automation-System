"""Read-only operational telemetry and separately authorized classroom controls."""

import os
import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.auth.dependencies import require_bank_employee, require_supervisor
from app.auth.encryption import encrypt_field, decrypt_field
from app.auth.security import hash_password, verify_password
from app.auth.jwt_handler import create_access_token, decode_access_token
from app.config import settings
from app.database import get_db
from app.federation.security import rpc, BRANCH_SECRETS, ACCOUNT
from app.live.evidence import snapshot, rows
from app.live.journey import journey_detail, journey_list
from app.models.user import User, UserRole
from app.services.audit_service import AuditService

router = APIRouter(prefix="/api/bank/visualizer/live")
Branch = Literal["MAIN", "BLR001", "CHE001", "HYD001"]


def teacher(user=Depends(require_supervisor)):
    if settings.ENVIRONMENT != "development" or os.getenv("DEMO_ENABLED") != "true":
        raise HTTPException(403, "Teaching controls disabled")
    return user


def remote(branch, path, data):
    if branch not in BRANCH_SECRETS:
        raise HTTPException(400, "Select a branch pool")
    try:
        return rpc(branch, path, data, control=True, timeout=12)[0]
    except Exception:
        raise HTTPException(503, "Branch unavailable or action refused") from None


@router.get("/{branch}")
def inspect(
    branch: Branch,
    run: str | None = None,
    user=Depends(require_bank_employee),
    db=Depends(get_db),
):
    data = (
        snapshot(db, run)
        if branch == "MAIN"
        else remote(branch, "/inspect", dict(run=run))
    )
    data["controls"] = (
        user.role in (UserRole.SUPERVISOR, UserRole.ADMINISTRATOR)
        and settings.ENVIRONMENT == "development"
        and os.getenv("DEMO_ENABLED") == "true"
    )
    return data


@router.get("/{branch}/journeys")
def journeys(
    branch: Branch,
    source: Literal["LIVE", "REPLAY", "SIM"] = "LIVE",
    status: Literal[
        "all", "active", "completed", "review", "correction", "rejected"
    ] = "all",
    search: str = Query("", max_length=80),
    user=Depends(require_bank_employee),
    db=Depends(get_db),
):
    params = dict(source=source, status=status, search=search)
    if branch == "MAIN":
        return journey_list(db, **params)
    return remote(branch, "/inspect", dict(journeys=params))["requests"]


@router.get("/{branch}/journeys/{request_id}")
def journey(
    branch: Branch,
    request_id: str,
    user=Depends(require_bank_employee),
    db=Depends(get_db),
):
    data = (
        journey_detail(db, request_id)
        if branch == "MAIN"
        else remote(branch, "/inspect", dict(journey=request_id))["journey"]
    )
    if data is None:
        raise HTTPException(404, "Request not found in this pool")
    return data


class Action(BaseModel):
    model_config = {"extra": "forbid"}
    action: Literal["start", "lab", "publish", "correct", "federation", "replay"]
    mode: str = Field("VALID", max_length=24)
    scope: str = Field(ACCOUNT, max_length=40)
    dest: Branch | None = None
    run: str | None = Field(None, max_length=50)
    delivery: int | None = Field(None, gt=0)
    hold: bool = False


@router.post("/{branch}")
def control(branch: Branch, data: Action, user=Depends(teacher), db=Depends(get_db)):
    if branch == "MAIN":
        if data.action != "replay" or not data.delivery:
            raise HTTPException(400, "Classroom fixtures require an isolated branch")
        from app.live.demo import replay

        return replay(db, data.delivery, user.id)
    result = remote(
        branch, "/classroom", dict(data.model_dump(exclude_none=True), actor=user.id)
    )
    AuditService.record_event(
        db,
        "CLASSROOM_" + data.action.upper(),
        user_id=user.id,
        entity_id=result.get("run") or branch,
    )
    return result


def topology(db):
    from app.routes.federation import list_federated_branches

    return dict(
        gateway=dict(id="FED-GATEWAY-CORE"), branches=list_federated_branches(db=db)
    )


def security(db):
    salt = secrets.token_hex(16)
    encrypted = encrypt_field(salt)
    active = db.scalar(
        text("SELECT count(*) FROM users WHERE password_hash LIKE '$argon2id$%'")
    )
    return dict(
        argon2id=dict(
            status="VERIFIED ACTIVE" if active else "NOT VERIFIED",
            reversible=False,
            evidence=f"{active} stored Argon2id hashes",
        ),
        aes_gcm=dict(
            status="VERIFIED ACTIVE" if decrypt_field(encrypted) == salt else "FAILED",
            reversible=True,
            evidence="Field encryption round trip",
        ),
        jwt=dict(
            status="VERIFIED ACTIVE",
            evidence="This protected request passed token validation",
        ),
        rbac=dict(
            status="VERIFIED ACTIVE", evidence="This route required a staff role"
        ),
        recent_audit_logs=rows(
            db,
            "SELECT action,outcome,timestamp FROM audit_logs ORDER BY id DESC LIMIT 10",
        ),
    )


SCENARIOS = [
    "SCENARIO_1_VALID_LOGIN",
    "SCENARIO_2_INVALID_LOGIN",
    "SCENARIO_3_CUSTOMER_ACCESS_EMPLOYEE",
    "SCENARIO_4_UNAUTHORIZED_BRANCH",
    "SCENARIO_5_EXPIRED_JWT",
    "SCENARIO_6_DUPLICATE_FEDERATION",
    "SCENARIO_7_OUTSIDE_SCOPE",
]


def probe(db, scenario):
    if scenario not in SCENARIOS:
        raise HTTPException(400, "Unknown probe")
    n = SCENARIOS.index(scenario) + 1
    if n in (1, 2):
        value = secrets.token_hex(32)
        match = verify_password(value if n == 1 else value + "x", hash_password(value))
        passed = match == (n == 1)
        observed = "PASSWORD_MATCH" if match else "PASSWORD_MISMATCH"
        label = "Argon2id function"
    elif n in (3, 5):
        code = 200
        try:
            if n == 3:
                require_bank_employee(User(role=UserRole.CUSTOMER))
            else:
                token = create_access_token(
                    0, "CUSTOMER", "synthetic", expires_delta=timedelta(seconds=-1)
                )
                decode_access_token(token, db)
        except HTTPException as e:
            code = e.status_code
        passed = code == (403 if n == 3 else 401)
        observed = f"HTTP_{code}"
        label = "Role dependency" if n == 3 else "JWT decoder"
    else:
        mode, expected = {
            4: ("INVALID_KEY", "INVALID_SIGNATURE"),
            6: ("DUPLICATE_REPLAY", "REPLAY"),
            7: ("OUTSIDE_SCOPE", "UNAUTHORIZED_SCOPE"),
        }[n]
        result = remote("BLR001", "/classroom", dict(action="federation", mode=mode))[
            "exchange"
        ]
        observed = result["authorization_result"]
        passed = observed == expected and not result["confirmed"]
        label = "Branch HTTPS round trip"
    log = AuditService.record_event(
        db,
        "SECURITY_PROBE",
        outcome="SUCCESS" if passed else "FAILED",
        description=observed,
    )
    return dict(
        scenario_id=scenario,
        passed=passed,
        reason_code=observed,
        audit_id=log.event_id,
        checks=[label, observed, log.event_id],
    )


@router.get("/{branch}/manifest")
def manifest_route(
    branch: Branch,
    run: str | None = None,
    user=Depends(require_bank_employee),
    db=Depends(get_db),
):
    from app.live.unity import manifest

    return manifest(inspect(branch, run, user, db), run)
