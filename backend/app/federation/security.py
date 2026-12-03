"""Canonical, purpose-separated MACs. A branch is given only its own key."""

import hashlib
import hmac
import os
import re
import ssl
import time
import http.client
import json
import uuid

from app.config import settings
from app.live.protocol import canonical, digest, POOL, SERVICES

BRANCH_SECRETS = {
    b: getattr(settings, b[:3] + "_BRANCH_SECRET")
    for b in ("BLR001", "CHE001", "HYD001")
}
ACCOUNT = "ACCOUNT_STATUS_CONFIRMATION"
KYC = "CUSTOMER_KYC_VERIFICATION"
ELIGIBLE = "SERVICE_ELIGIBILITY_CONFIRMATION"
PERMITTED_FEDERATION_SCOPES = {
    ACCOUNT: {"subject", "account"},
    KYC: {"subject"},
    ELIGIBLE: {"subject", "service", "account"},
}


def mac(branch, purpose, value):
    key = BRANCH_SECRETS.get(branch)
    if not key:
        raise ValueError("No signing identity")
    return hmac.new(
        bytes.fromhex(key), canonical(["bf-fed-1", purpose, value]), hashlib.sha256
    ).hexdigest()


def binding(req):
    fields = req.model_dump(exclude={"query_params"})
    fields["body_digest"] = digest(req.query_params)
    return fields


def valid_mac(branch, purpose, value, signature):
    return (
        bool(BRANCH_SECRETS.get(branch))
        and isinstance(signature, str)
        and bool(re.fullmatch("[a-f0-9]{64}", signature))
        and hmac.compare_digest(mac(branch, purpose, value), signature)
    )


def policy(req, check_time=True):
    if not settings.FEDERATION_ENABLED:
        return "DISABLED"
    if req.source_branch_id == req.destination_branch_id or any(
        b not in BRANCH_SECRETS
        for b in (req.source_branch_id, req.destination_branch_id)
    ):
        return "UNKNOWN_BRANCH"
    if not req.request_id or not re.fullmatch("[a-f0-9]{32}", req.nonce):
        return "INVALID_REQUEST"
    if check_time and abs(int(time.time()) - req.timestamp) > 90:
        return "EXPIRED"
    fields = PERMITTED_FEDERATION_SCOPES.get(req.requested_scope)
    if fields is None or fields != set(req.query_params):
        return "UNAUTHORIZED_SCOPE"
    if any(
        type(v) != str or not re.fullmatch("[A-Za-z0-9_-]{1,64}", v)
        for v in req.query_params.values()
    ):
        return "INVALID_QUERY"
    if "service" in fields and req.query_params["service"] not in SERVICES:
        return "INVALID_SERVICE"
    return None


def rpc(branch, path, data, signature=None, control=False, timeout=6):
    if branch != "backend" and branch not in BRANCH_SECRETS:
        raise ValueError("Unknown endpoint")
    key = branch.upper()
    host = os.getenv(f"BANKFLOW_HOST_{key}", branch.lower())
    port = int(os.getenv(f"BANKFLOW_PORT_{key}", 8000 if branch == "backend" else 8443))
    conn = http.client.HTTPSConnection(
        host,
        port,
        timeout=timeout,
        context=ssl.create_default_context(cafile=os.getenv("BANKFLOW_CA_FILE", "/ca.pem")),
    )
    headers = {"Content-Type": "application/json"}
    if signature:
        headers["X-Signature"] = signature
    if control:
        headers["X-Control"] = os.environ[branch + "_CONTROL"]
    try:
        conn.connect()
        tls = conn.sock.version()
        conn.request("POST", path, canonical(data), headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ConnectionError(f"Service returned HTTP {response.status}")
        return json.loads(response.read()), tls
    finally:
        conn.close()


def make_request(dest, scope, rid, query, source=POOL):
    from app.federation.schemas import CrossBranchRequest

    return CrossBranchRequest(
        source_branch_id=source,
        destination_branch_id=dest,
        requested_scope=scope,
        request_id=rid,
        correlation_id=rid,
        query_params=query,
        timestamp=int(time.time()),
        nonce=uuid.uuid4().hex,
    )
