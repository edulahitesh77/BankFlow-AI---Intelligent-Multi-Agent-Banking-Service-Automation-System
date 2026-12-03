"""
BankFlow AI - Multi-Branch Federation Test Suite (Phase 10)
Tests cross-branch information exchange, Federation Gateway authentication,
scope authorization, anti-replay deduplication, destination failure handling,
and FastAPI federation management endpoints.
"""

import sys
import os
import uuid
import pytest
from typing import Tuple
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app
from app.database import get_db, BranchDatabaseManager
from app.models.user import User, UserRole
from app.models.employee import Employee
from app.models.customer import Customer
from app.auth.jwt_handler import create_access_token, clear_revoked_tokens
from app.auth.security import hash_password, login_rate_limiter
from app.federation.schemas import CrossBranchRequest
from app.federation.gateway import exchange
from app.federation.security import ACCOUNT, KYC, ELIGIBLE, binding, mac, make_request
from app.federation.seed import seed_all_branches


@pytest.fixture(scope="session", autouse=True)
def setup_federation_databases():
    """Ensure branch tables and test synthetic data exist across branch databases."""
    seed_all_branches(is_test=True)
    from app.live.provision import fixtures

    for bid in ("CHE001", "HYD001", "BLR001"):
        with BranchDatabaseManager.get_session(bid, is_test=True) as db:
            fixtures(db, bid)
            db.commit()


@pytest.fixture
def destination(monkeypatch):
    # Exercise both real MACs and destination SQL in the isolated branch test
    # databases. HTTPS and the deployed services are covered by phase11_check.
    from app.federation import gateway, branch

    def local(dest, path, data, sig, **kwargs):
        monkeypatch.setattr(branch, "POOL", dest)
        with BranchDatabaseManager.get_session(dest, is_test=True) as db:
            return branch.confirm(
                db, CrossBranchRequest(**data), sig, path == "/receipt"
            ), None

    monkeypatch.setattr(gateway, "rpc", local)


@pytest.fixture(scope="function")
def client(db_session: Session) -> TestClient:
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    login_rate_limiter.reset_all()
    clear_revoked_tokens()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def bank_employee_auth(db_session: Session) -> Tuple[User, Employee, str]:
    """Helper creating a test bank employee with JWT token."""
    user = User(
        username="fed_test_officer",
        email="fed_officer@bankflow.test",
        password_hash=hash_password("FedSecure@2026!"),
        role=UserRole.BANK_EMPLOYEE,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    emp = Employee(
        user_id=user.id,
        employee_code="EMP-TEST-FED-01",
        full_name="Federation Test Officer",
        department="Inter-Branch Operations",
        designation="Federation Supervisor",
        branch_id="BLR001",
    )
    db_session.add(emp)
    db_session.commit()

    token = create_access_token(
        role="BANK_EMPLOYEE",
        username=user.username,
        user_id=user.id,
    )
    return user, emp, token


@pytest.fixture(scope="function")
def customer_auth(db_session: Session) -> Tuple[User, Customer, str]:
    """Helper creating a customer user with JWT token."""
    user = User(
        username="fed_test_customer",
        email="fed_cust@bankflow.test",
        password_hash=hash_password("CustSecure@2026!"),
        role=UserRole.CUSTOMER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    cust = Customer(
        user_id=user.id,
        customer_code="CUST-FED-CUST-01",
        full_name="Federation Test Customer",
        email=user.email,
        phone="+91-80-000-9999",
        branch_id="BLR001",
    )
    db_session.add(cust)
    db_session.commit()

    token = create_access_token(
        role="CUSTOMER",
        username=user.username,
        user_id=user.id,
    )
    return user, cust, token


# ============================================================================
# 1. Functional Federation Scenarios (F1 - F6)
# ============================================================================


def fixture_request(dest="CHE001", scope=ACCOUNT, subject="CLASSROOM-A"):
    query = {"subject": subject}
    if scope != KYC:
        query["account"] = "CLASSROOM-A-" + dest
    if scope == ELIGIBLE:
        query["service"] = "CHEQUE_BOOK"
    return make_request(dest, scope, uuid.uuid4().hex, query, source="BLR001")


def signed(req):
    return mac(req.source_branch_id, "submit", binding(req))


@pytest.mark.parametrize(
    "dest,scope,subject,ok",
    [
        ("CHE001", ACCOUNT, "CLASSROOM-A", True),
        ("HYD001", KYC, "CLASSROOM-A", True),
        ("HYD001", KYC, "CLASSROOM-B", False),
        ("CHE001", ACCOUNT, "CLASSROOM-B", False),
        ("CHE001", ELIGIBLE, "MISSING", False),
    ],
)
def test_scoped_confirmation(db_session, destination, dest, scope, subject, ok):
    req = fixture_request(dest, scope, subject)
    res = exchange(db_session, req, signed(req))
    assert res["authorization_result"] == "AUTHORIZED" and res["confirmed"] is ok
    assert res["destination_audit"] and res["gateway_audit"]
    assert not set(res) & {
        "balance",
        "subject",
        "account",
        "customer_code",
        "password_hash",
    }


@pytest.mark.parametrize(
    "problem,code",
    [
        ("key", "INVALID_SIGNATURE"),
        ("body", "INVALID_SIGNATURE"),
        ("scope", "UNAUTHORIZED_SCOPE"),
        ("expiry", "EXPIRED"),
        ("branch", "UNKNOWN_BRANCH"),
    ],
)
def test_authorization_before_destination(db_session, problem, code):
    req = fixture_request()
    if problem == "scope":
        req.requested_scope = "FORBIDDEN"
    if problem == "expiry":
        req.timestamp -= 300
    if problem == "branch":
        req.destination_branch_id = "NONE"
    sig = signed(req) if problem != "key" else "invalid"
    if problem == "body":
        req.query_params["subject"] = "OTHER"
    result = exchange(db_session, req, sig)
    assert result["authorization_result"] == code
    assert not result["confirmed"] and "destination_audit" not in result


def test_f5_duplicate_federation_request(db_session, destination):
    req = fixture_request()
    assert exchange(db_session, req, signed(req))["confirmed"]
    assert exchange(db_session, req, signed(req))["authorization_result"] == "REPLAY"


def test_f6_destination_branch_unavailable(db_session, monkeypatch):
    def offline(*args, **kwargs):
        raise ConnectionError()

    monkeypatch.setattr("app.federation.gateway.rpc", offline)
    req = fixture_request()
    result = exchange(db_session, req, signed(req))
    assert not result["confirmed"] and result["status"] == "FAILED"
    assert exchange(db_session, req, signed(req))["authorization_result"] == "REPLAY"


def test_api_exchange_endpoint(client, bank_employee_auth, destination):
    req = fixture_request()
    headers = {"Authorization": "Bearer " + bank_employee_auth[2]}
    assert (
        client.post(
            "/api/federation/exchange", json=req.model_dump(), headers=headers
        ).status_code
        == 403
    )
    headers["X-Signature"] = signed(req)
    res = client.post(
        "/api/federation/exchange", json=req.model_dump(), headers=headers
    )
    assert res.status_code == 200 and res.json()["result"]["confirmed"]
    assert all(
        res.json()["result"].get(side + "_audit")
        for side in ("source", "gateway", "destination")
    )


def test_api_branches_endpoint(client: TestClient, bank_employee_auth):
    """Verify GET /api/federation/branches lists all three registered branches."""
    _, _, token = bank_employee_auth
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/federation/branches", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 3

    branch_ids = [b["branch_id"] for b in data]
    assert "BLR001" in branch_ids
    assert "CHE001" in branch_ids
    assert "HYD001" in branch_ids


def test_api_statistics_endpoint(client: TestClient, bank_employee_auth):
    """Verify GET /api/federation/statistics returns operational telemetry."""
    _, _, token = bank_employee_auth
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/federation/statistics", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_branches"] >= 3
    assert "successful_exchanges" in data
    assert "rejected_exchanges" in data


def test_api_events_endpoint(client: TestClient, bank_employee_auth):
    """Verify GET /api/federation/events returns audit events with filtering."""
    _, _, token = bank_employee_auth
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/federation/events?limit=10", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)


def test_customer_rbac_forbidden_from_federation(client: TestClient, customer_auth):
    """Verify customer role is strictly forbidden from all federation endpoints (HTTP 403)."""
    _, _, token = customer_auth
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "source_branch_id": "BLR001",
        "destination_branch_id": "CHE001",
        "requested_scope": "ACCOUNT_STATUS_CONFIRMATION",
        "correlation_id": "customer-attempt",
        "query_params": {},
    }

    resp1 = client.post("/api/federation/exchange", json=payload, headers=headers)
    assert resp1.status_code == 403

    resp2 = client.get("/api/federation/branches", headers=headers)
    assert resp2.status_code == 403

    resp3 = client.get("/api/federation/statistics", headers=headers)
    assert resp3.status_code == 403

    resp4 = client.get("/api/federation/events", headers=headers)
    assert resp4.status_code == 403
