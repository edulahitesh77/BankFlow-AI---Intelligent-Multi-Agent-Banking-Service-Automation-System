"""Classroom provisioning and configuration checks in the isolated test pool."""

import secrets

import pytest
from sqlalchemy.engine import make_url

from app.auth.security import verify_password
from app.config import Settings
from app.models.request import Request
from app.models.user import User, UserRole
from app.models.audit_log import AuditLog
from app.provision_staff import BRANCH, STAFF, provision_staff
from app.schemas.request import CreateServiceRequest
from app.services.bank_service import BankService
from app.services.request_service import RequestService
from app.services.user_service import UserService


def fresh_password():
    return "Z8%" + secrets.token_hex(8) + "a"


def test_provision_rerun_and_update(db_session):
    db = db_session
    password = fresh_password()
    assert all(ok for ok, _ in provision_staff(db, password))
    users = [db.query(User).filter_by(username=name).one() for name, _, _ in STAFF]
    hashes = [u.password_hash for u in users]
    assert len(set(hashes)) == 3 and all(h.startswith("$argon2id$") for h in hashes)
    for u, (_, display, code) in zip(users, STAFF):
        assert u.role == UserRole.BANK_EMPLOYEE and u.is_active and not u.customer
        assert (u.employee.full_name, u.employee.employee_code, u.employee.branch_id) == (
            display, code, BRANCH
        )
    assert all(ok and result.startswith("unchanged") for ok, result in provision_staff(db, password))
    assert [u.password_hash for u in users] == hashes

    # An account promoted after initial provisioning must never be reset.
    users[0].role = UserRole.SUPERVISOR
    db.flush()
    assert UserService.get_employee_profile(db, users[0]).role == "SUPERVISOR"
    new = fresh_password()
    assert [ok for ok, _ in provision_staff(db, new)] == [False, True, True]
    assert users[0].password_hash == hashes[0]
    assert verify_password(new, users[1].password_hash)
    assert db.query(AuditLog).filter_by(
        user_id=users[1].id, action="EMPLOYEE_PASSWORD_UPDATED"
    ).count() == 1


def test_conflicts_do_not_block_other_staff(db_session):
    db = db_session
    # Case-insensitive collision, plus a customer name in the employee-code namespace.
    for name in ("HITESH", STAFF[0][2]):
        db.add(User(username=name, email=f"{name}@bankflow.synthetic", role=UserRole.CUSTOMER))
    db.flush()
    with pytest.raises(ValueError):
        provision_staff(db, "short")
    assert [ok for ok, _ in provision_staff(db, fresh_password())] == [False, False, True]
    assert db.query(User).filter_by(username="HITESH").one().employee is None


def test_new_submission_uses_business_branch_and_exact_status(db_session, sample_customer_and_account):
    customer, account = sample_customer_and_account
    req = RequestService.submit_service_request(db_session, customer, CreateServiceRequest(
        service_type="DEBIT_CARD_REPLACEMENT", account_id=account.id, priority="HIGH",
        payload={"replacement_reason": "Lost Card (simulation only)"},
    ))
    row = db_session.get(Request, req.id)
    assert row.execution_mode == "LIVE" and row.branch_id == customer.branch_id
    found = BankService.get_requests(db_session, search=req.request_id, branch_filter=customer.branch_id)
    assert found.total == 1 and found.items[0].assignment_version == req.assignment_version
    # A referral flag survives intake and corrections. Approval is actionable only in HUMAN_REVIEW.
    assert req.review_required and req.request_status == "NEW"
    assert BankService.get_human_review_requests(db_session, search=req.request_id).total == 0


def test_test_connections_cannot_use_live_overrides():
    cfg = Settings(DB_PASSWORD="%/@:#?[]", BLR_DATABASE_URL="postgresql://db/branch")
    assert make_url(cfg.database_url).password == cfg.DB_PASSWORD
    assert make_url(cfg.get_branch_database_url("BLR001", True)).database == "bankflow_ai_test_blr"
    for url in ("postgresql://db/bankflow_ai",
                "postgresql://db/bankflow_ai_test?dbname=bankflow_ai"):
        cfg.TEST_DATABASE_URL = url
        with pytest.raises(ValueError):
            _ = cfg.test_database_url


def test_lan_overlay_rejects_pool_or_broker_drift(monkeypatch):
    monkeypatch.setenv("POOL", "MAIN")
    cfg = Settings(BANKFLOW_SHARED_ROLE="observer", DB_USER="bf_main", DB_NAME="bankflow_ai",
                   RABBITMQ_VHOST="main", RABBITMQ_USER="main_observer")
    cfg.check_shared_target()
    for change in ({"DATABASE_URL": "postgresql://other/bankflow_ai"},
                   {"DB_USER": "bankflow"}, {"RABBITMQ_VHOST": "test"}):
        with pytest.raises(ValueError):
            cfg.model_copy(update=change).check_shared_target()
