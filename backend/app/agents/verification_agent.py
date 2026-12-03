"""
BankFlow AI - Verification Agent
Simulates banking prerequisite verification, account relationship checks, and human gate routing.
Exchanges messages with Request and Service agents via RabbitMQ.
"""

import logging
from typing import Tuple, Optional
import mesa
from sqlalchemy.orm import Session

from app.models.agent import AgentType
from app.models.request import Request, ServiceType, RequestStatus
from app.models.account import Account
from app.agents.base_agent import BaseBankingAgent
from app.simulation.state_machine import transition_request
from app.messaging.message_schema import StandardBankingMessage, BankingEventType
from app.messaging.publisher import MessagePublisher
from app.messaging.notifications import dispatch_customer_notification

logger = logging.getLogger("bankflow_ai.agents.verification")


class VerificationAgent(BaseBankingAgent):
    """
    Verification Agent verifying synthetic customer-account relationships
    and routing exceptions to human supervisory review.
    """

    def __init__(
        self,
        model: mesa.Model,
        agent_code: str = "AGT-VERIF-01",
    ):
        super().__init__(model, agent_code, AgentType.VERIFICATION)

    def verify_request_prerequisites(
        self, db: Session, request: Request
    ) -> Tuple[bool, Optional[str], RequestStatus]:
        """
        Validates account existence, customer ownership, and prerequisite rules.
        """
        from app.models.customer import Customer
        from app.live.protocol import POOL
        from app.auth.encryption import decrypt_payload_fields

        payload = decrypt_payload_fields(request.payload) or {}
        rules = db.info.get("rules", [])
        rules.append("Active customer")
        customer = db.get(Customer, request.customer_id)
        if not customer or not customer.user or not customer.user.is_active:
            return False, "CUSTOMER_INACTIVE", RequestStatus.REJECTED_INPUT
        if request.execution_mode == "LIVE" and POOL not in ("MAIN", "TEST"):
            rules.append("Local identity, KYC and eligibility")
            if (
                customer.branch_id != POOL
                or not customer.kyc_ok
                or request.service_type.value not in customer.eligible
            ):
                return False, "LOCAL_INELIGIBLE", RequestStatus.REJECTED_INPUT
        if request.service_type != ServiceType.ACCOUNT_APPLICATION:
            rules.append("Account exists")
            account = (
                db.get(Account, request.account_id, with_for_update=True)
                if request.account_id
                else None
            )
            if account is None:
                return False, "ACCOUNT_MISSING", RequestStatus.REJECTED_INPUT
            rules.append("Ownership and account activity")
            if (
                (
                    request.execution_mode == "LIVE"
                    and POOL not in ("MAIN", "TEST")
                    and account.branch_id != POOL
                )
                or account.customer_id != request.customer_id
                or payload.get("account_id", account.id) != account.id
            ):
                return False, "ACCOUNT_OWNERSHIP_MISMATCH", RequestStatus.REJECTED_INPUT
            if account.account_status != "ACTIVE":
                return (
                    False,
                    "ACCOUNT_INACTIVE_OR_DORMANT",
                    RequestStatus.NEEDS_CORRECTION,
                )
        if request.requires_federation or request.origin_branch_id:
            rules.append("Signed destination confirmation")
            from app.federation.gateway import verify_request

            request.federation_status = "FAILED"
            if not verify_request(request, customer, payload):
                return False, "FEDERATION_NOT_CONFIRMED", RequestStatus.REJECTED_INPUT
            request.federation_status = "FEDERATED_VERIFIED"

        rules.append("Risk and version-specific approval")
        reason = None
        if request.service_type == ServiceType.ACCOUNT_APPLICATION:
            reason = "ACCOUNT_PRE_SCREENING_REFERRAL"
        elif str(payload.get("replacement_reason", "")).lower() in (
            "lost",
            "stolen",
            "lost card (simulation only)",
        ):
            reason = "SECURITY_CARD_REPLACEMENT"
        elif request.priority in ("URGENT", "CRITICAL") or request.review_required:
            reason = (
                "REVIEW_REQUIRED"
                if request.review_required
                else "URGENT_PRIORITY_REVIEW"
            )
        if reason and (
            request.approved_version is None
            or request.approved_version != request.assignment_version
        ):
            request.review_required = True
            return True, reason, RequestStatus.HUMAN_REVIEW

        return True, "PREREQUISITES_VERIFIED", RequestStatus.VERIFIED

    def process_request(self, db: Session, request: Request) -> Request:
        """Verifies prerequisites, updates lifecycle state, and publishes RabbitMQ events."""
        orig_status = (
            request.request_status.value
            if hasattr(request.request_status, "value")
            else str(request.request_status)
        )
        is_verified, reason_code, target_status = self.verify_request_prerequisites(
            db, request
        )

        transition_request(
            db=db,
            request=request,
            new_status=target_status,
            agent_code=self.agent_code,
            reason_code=reason_code,
            note="Verification check against synthetic account and customer records.",
        )

        target_status_val = (
            target_status.value
            if hasattr(target_status, "value")
            else str(target_status)
        )

        # --------------------------------------------------------------------
        # Publish Verification Events via RabbitMQ
        # --------------------------------------------------------------------
        if target_status == RequestStatus.VERIFIED:
            msg = StandardBankingMessage(
                request_id=request.request_id,
                request_version=request.assignment_version,
                sender_agent_id=self.agent_code,
                receiver_agent_id="ServiceAgentPool",
                event_type=BankingEventType.VERIFICATION_COMPLETED,
                reason_code=reason_code,
                payload={
                    "service_type": request.service_type.value
                    if hasattr(request.service_type, "value")
                    else str(request.service_type)
                },
            )
            MessagePublisher.publish_event(
                db=db,
                message=msg,
                previous_state=orig_status,
                new_state=target_status_val,
            )

        elif target_status == RequestStatus.HUMAN_REVIEW:
            msg = StandardBankingMessage(
                request_id=request.request_id,
                request_version=request.assignment_version,
                sender_agent_id=self.agent_code,
                receiver_agent_id="AGT-SUPERVISOR-01",
                event_type=BankingEventType.HUMAN_REVIEW_REQUIRED,
                reason_code=reason_code,
                payload={},
            )
            MessagePublisher.publish_event(
                db=db,
                message=msg,
                previous_state=orig_status,
                new_state=target_status_val,
            )
            dispatch_customer_notification(
                db=db,
                request=request,
                title="Supervisory Verification Referral",
                message=f"Request {request.request_id} has been referred for staff review: {reason_code}.",
            )

        elif target_status == RequestStatus.REJECTED_INPUT:
            msg = StandardBankingMessage(
                request_id=request.request_id,
                request_version=request.assignment_version,
                sender_agent_id=self.agent_code,
                receiver_agent_id=f"CUSTOMER_{request.customer_id}",
                event_type=BankingEventType.VERIFICATION_FAILED,
                reason_code=reason_code,
                payload={},
            )
            MessagePublisher.publish_event(
                db=db,
                message=msg,
                previous_state=orig_status,
                new_state=target_status_val,
            )
            dispatch_customer_notification(
                db=db,
                request=request,
                title="Account Verification Failed",
                message=f"Request {request.request_id} was rejected during account verification: {reason_code}.",
            )

        elif target_status == RequestStatus.NEEDS_CORRECTION:
            msg = StandardBankingMessage(
                request_id=request.request_id,
                request_version=request.assignment_version,
                sender_agent_id=self.agent_code,
                receiver_agent_id=f"CUSTOMER_{request.customer_id}",
                event_type=BankingEventType.REQUEST_NEEDS_CORRECTION,
                reason_code=reason_code,
                payload={},
            )
            MessagePublisher.publish_event(
                db=db,
                message=msg,
                previous_state=orig_status,
                new_state=target_status_val,
            )
            dispatch_customer_notification(
                db=db,
                request=request,
                title="Account Status Warning",
                message=f"Request {request.request_id} requires correction: {reason_code}.",
            )

        self.completed_work_count += 1
        return request
