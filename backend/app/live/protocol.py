"""Version 1 wire policy. Shared by producers, consumers and the isolated lab."""

import base64
import hashlib
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import text

POOL = os.environ.get("POOL", "MAIN")
CUSTOMER = "AGT-CUST-SIM-01"
INTAKE = "AGT-INTAKE-01"
VERIFY = "AGT-VERIF-01"
SUPERVISOR = "AGT-SUPERVISOR-01"
REVIEW = "StaffReview"
SERVICES = dict(
    zip(
        (
            "CHEQUE_BOOK",
            "DEBIT_CARD_REPLACEMENT",
            "ADDRESS_UPDATE",
            "ACCOUNT_APPLICATION",
        ),
        (
            "ServiceAgent_CHEQUE_BOOK",
            "ServiceAgent_DEBIT_CARD",
            "ServiceAgent_ADDRESS",
            "ServiceAgent_APPLICATION",
        ),
    )
)
WORKERS = tuple(f"RequestAgent_{i}" for i in range(1, 17))
AGENTS = (CUSTOMER, INTAKE, VERIFY, SUPERVISOR, *WORKERS, *SERVICES.values())
GROUPS = ("intake", "assignment", "verification", "service", "supervisor", "customer")
# sender set, recipient set, required payload fields
RULES = {
    "REQUEST_CREATED": ((CUSTOMER,), ("intake",), ("service_type",)),
    "REQUEST_CLASSIFIED": ((INTAKE, SUPERVISOR), ("assignment",), ("service_type",)),
    "REQUEST_ASSIGNED": (WORKERS, ("supervisor",), ("service_type",)),
    "REQUEST_ACCEPTED": (WORKERS, ("verification",), ("service_type",)),
    "VERIFICATION_COMPLETED": ((VERIFY,), ("service",), ("service_type",)),
    "REVIEW_APPROVED": ((REVIEW,), ("assignment",), ("service_type",)),
    "REQUEST_NEEDS_CORRECTION": ((INTAKE, VERIFY), ("customer",), ()),
    "HUMAN_REVIEW_REQUIRED": (
        (INTAKE, VERIFY, SUPERVISOR),
        ("customer", "supervisor"),
        (),
    ),
    "VERIFICATION_FAILED": ((INTAKE, VERIFY), ("customer", "supervisor"), ()),
    "SERVICE_STARTED": (SERVICES.values(), ("supervisor",), ("service_type",)),
    "SERVICE_COMPLETED": (
        SERVICES.values(),
        ("customer", "supervisor"),
        ("service_type",),
    ),
    "SERVICE_FAILED": (
        SERVICES.values(),
        ("customer", "supervisor"),
        ("service_type",),
    ),
    "AGENT_HEARTBEAT": (AGENTS, ("supervisor",), ()),
    "AGENT_FAILED": (WORKERS, ("supervisor",), ()),
}
FIELDS = set(
    "schema branch destination message_id correlation_id causation_id request_id version sender recipient event timestamp payload reason".split()
)
META = set("schema branch recipient kid signer nonce".split())


class Rejected(ValueError):
    """Permanent rejection with a fixed, public reason code."""


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def now():
    return datetime.now(timezone.utc)


def ring():
    return json.loads(Path(os.getenv("BANKFLOW_RING_FILE", "/keys/ring.json")).read_text())


def validate(m):
    if (
        set(m) != FIELDS
        or m["schema"] != "bf1"
        or m["branch"] != POOL
        or m["destination"] != POOL
        or type(m["version"]) is not int
        or m["version"] < 0
        or not re.fullmatch(r"[A-Za-z0-9_-]{3,50}", m["request_id"])
        or m["correlation_id"] != m["request_id"]
        or not re.fullmatch("[A-Z0-9_]{1,80}", m["reason"])
        or datetime.fromisoformat(m["timestamp"]).tzinfo is None
    ):
        raise Rejected("INVALID_CONTRACT")
    uuid.UUID(m["message_id"])
    if m["causation_id"] is not None:
        uuid.UUID(m["causation_id"])
    if m["event"] not in RULES:
        raise Rejected("UNAUTHORIZED_EVENT")
    senders, recipients, fields = RULES[m["event"]]
    if m["sender"] not in senders or m["recipient"] not in recipients:
        raise Rejected("UNAUTHORIZED_ROUTE")
    p = m["payload"]
    if (
        type(p) is not dict
        or set(p) != set(fields)
        or (
            fields
            and (
                type(p["service_type"]) is not str or p["service_type"] not in SERVICES
            )
        )
    ):
        raise Rejected("INVALID_PAYLOAD")
    if (
        m["sender"] in SERVICES.values()
        and fields
        and SERVICES[p["service_type"]] != m["sender"]
    ):
        raise Rejected("SKILL_MISMATCH")


def signer(keys, identity):
    return Ed25519PrivateKey.from_private_bytes(
        bytes.fromhex(keys["identities"][identity])
    )


def seal(db, m, keys, wrong_key=False):
    validate(m)
    kid = keys["active"]
    key = bytes.fromhex(keys["generations"][kid][m["recipient"]])
    # nextval is atomic and survives transaction rollback. Keys are unique per pool.
    nonce = os.urandom(4) + db.scalar(text("SELECT nextval('message_nonce')")).to_bytes(
        8, "big"
    )
    header = dict(
        schema="bf1",
        branch=POOL,
        recipient=m["recipient"],
        kid=kid,
        signer=m["sender"],
        nonce=nonce.hex(),
    )
    ciphertext = AESGCM(os.urandom(32) if wrong_key else key).encrypt(
        nonce, canonical(m), canonical(header)
    )
    body = dict(header, ciphertext=base64.b64encode(ciphertext).decode())
    return dict(body, signature=signer(keys, m["sender"]).sign(canonical(body)).hex())


def unseal(raw, recipient, keys, db):
    try:
        if len(raw) > 8192:
            raise Rejected("OVERSIZE")
        body = json.loads(raw)
        if canonical(body) != raw or set(body) != META | {"ciphertext", "signature"}:
            raise Rejected("MALFORMED")
        if (
            body["schema"] != "bf1"
            or body["branch"] != POOL
            or body["recipient"] != recipient
        ):
            raise Rejected("UNAUTHORIZED_ROUTE")
        sig = bytes.fromhex(body.pop("signature"))
        if (
            type(body["signer"]) != str
            or body["signer"] not in (*AGENTS, REVIEW)
            or type(body["kid"]) != str
        ):
            raise Rejected("UNKNOWN_SIGNER")
        public = db.scalar(
            text(
                "SELECT public_key FROM signing_public WHERE kid=:kid AND signer=:signer"
            ),
            {"kid": body["kid"], "signer": body["signer"]},
        )
        if public is None:
            raise Rejected("UNKNOWN_SIGNER")
        Ed25519PublicKey.from_public_bytes(bytes(public)).verify(sig, canonical(body))
        ciphertext = base64.b64decode(body.pop("ciphertext"), validate=True)
        nonce = bytes.fromhex(body["nonce"])
        if len(nonce) != 12:
            raise Rejected("INVALID_NONCE")
        key = bytes.fromhex(keys["generations"][body["kid"]][recipient])
        m = json.loads(AESGCM(key).decrypt(nonce, ciphertext, canonical(body)))
        validate(m)
        if m["sender"] != body["signer"] or m["recipient"] != recipient:
            raise Rejected("UNAUTHORIZED_ROUTE")
        return m
    except Rejected:
        raise
    except InvalidSignature:
        raise Rejected("INVALID_SIGNATURE") from None
    except InvalidTag:
        raise Rejected("INVALID_GCM_TAG") from None
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        RecursionError,
        OverflowError,
    ):
        raise Rejected("MALFORMED_OR_UNKNOWN_IDENTITY") from None


def emit(db, request, event, sender, reason=None, message_id=None, experiment=None):
    """Append one encrypted delivery for each subscriber in the caller's transaction."""
    mid = message_id or str(uuid.uuid4())
    rid = request.request_id if request else "HEARTBEAT"
    cause = db.info.get("cause")
    if not cause and request:
        cause = db.scalar(
            text(
                "SELECT message_id FROM outbox WHERE request_id=:r ORDER BY id DESC LIMIT 1"
            ),
            {"r": rid},
        )
    _, recipients, fields = RULES[event]
    keys = ring()
    for recipient in recipients:
        m = dict(
            schema="bf1",
            branch=POOL,
            destination=POOL,
            request_id=rid,
            correlation_id=rid,
            causation_id=cause,
            version=(request.assignment_version if request else 0),
            message_id=mid,
            sender=sender,
            recipient=recipient,
            event=event,
            timestamp=now().isoformat(),
            reason=reason or event,
            payload={"service_type": request.service_type.value} if fields else {},
        )
        if experiment == "version":
            m["version"] += 1
        start = time.perf_counter_ns()
        wire = seal(db, m, keys, wrong_key=experiment == "key")
        elapsed = (time.perf_counter_ns() - start) / 1000
        if experiment in ("ciphertext", "signature", "metadata"):
            field = "nonce" if experiment == "metadata" else experiment
            wire[field] = ("1" if wire[field][0] == "0" else "0") + wire[field][1:]
        if experiment == "recipient":
            wire["recipient"] = "service" if recipient != "service" else "intake"
        db.execute(
            text("""INSERT INTO outbox(message_id,recipient,request_id,version,sender,event,cause,reason,
                         envelope,digest,encrypt_us) VALUES (:message_id,:recipient,:request_id,:version,:sender,
                         :event,:causation_id,:reason,:wire,:digest,:elapsed)"""),
            dict(
                m, wire=canonical(wire).decode(), digest=digest(wire), elapsed=elapsed
            ),
        )
    return m
