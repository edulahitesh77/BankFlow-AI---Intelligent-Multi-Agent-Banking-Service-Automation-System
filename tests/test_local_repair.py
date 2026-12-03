"""Regression checks for failures observed during local Docker execution."""

import mesa
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app import database
from app.agents.intake_agent import IntakeAgent
from app.auth.jwt_handler import create_access_token, decode_access_token, revoke_token, clear_revoked_tokens
from app.auth.security import hash_password, verify_password
from app.messaging.publisher import MessagePublisher
from app.models.request import Request, RequestStatus, ServiceType
from app.schemas.request import CreateServiceRequest
from app.services.request_service import RequestService
from app.services.user_service import UserService


def test_frontend_cheque_payload_is_accepted_by_intake(sample_customer_and_account):
    customer, account = sample_customer_and_account
    request = Request(
        request_id="REQ-UI-REPAIR-1",
        customer_id=customer.id,
        account_id=account.id,
        service_type=ServiceType.CHEQUE_BOOK,
        request_status=RequestStatus.NEW,
        priority="MEDIUM",
        payload={"account_id": account.id, "cheque_leaves": 50, "delivery_preference": "Standard Postal"},
    )
    valid, reason, target = IntakeAgent(mesa.Model()).validate_request_completeness(request)
    assert valid and reason is None and target == RequestStatus.CLASSIFIED


def test_failed_broker_publish_rolls_back_request(db_session, sample_customer_and_account, monkeypatch):
    customer, account = sample_customer_and_account

    def unavailable(*args, **kwargs):
        raise ConnectionError("synthetic broker outage")

    monkeypatch.setattr(MessagePublisher, "publish_event", unavailable)
    with pytest.raises(HTTPException) as error:
        RequestService.submit_service_request(
            db_session,
            customer,
            CreateServiceRequest(
                service_type=ServiceType.CHEQUE_BOOK,
                account_id=account.id,
                payload={"account_id": account.id, "cheque_leaves": 25, "delivery_preference": "Standard Postal"},
            ),
        )
    assert error.value.status_code == 503
    assert db_session.query(Request).filter(Request.customer_id == customer.id).count() == 0


def test_staff_seed_preserves_existing_password_and_role(db_session):
    user, employee = UserService.provision_bank_employee(
        db_session, "repair_staff", "repair.staff@bankflow.synthetic", "First1!Password", "EMP-REPAIR-1", "Repair Staff",
    )
    original_hash = user.password_hash
    again, _ = UserService.provision_bank_employee(
        db_session, "repair_staff", "repair.staff@bankflow.synthetic", "Second1!Password", "EMP-REPAIR-1", "Repair Staff",
    )
    assert again.id == user.id
    assert again.password_hash == original_hash
    assert verify_password("First1!Password", again.password_hash)


def test_logout_revocation_survives_memory_reset(db_session):
    token = create_access_token(424242, "CUSTOMER", "synthetic_user")
    revoke_token(token, db_session)
    clear_revoked_tokens()
    with pytest.raises(HTTPException) as error:
        decode_access_token(token, db_session)
    assert error.value.status_code == 401


def test_database_health_reports_failure_without_exposing_credentials(monkeypatch, caplog):
    def unavailable():
        raise ConnectionError("synthetic password=should-not-leak")

    monkeypatch.setattr(database.engine, "connect", unavailable)
    with TestClient(app) as client:
        response = client.get("/health/database")
    assert response.status_code == 503
    assert response.json()["reachable"] is False
    assert "should-not-leak" not in response.text
    assert "should-not-leak" not in caplog.text
