"""Continuous RabbitMQ worker using the existing Mesa agents and message consumer."""

import logging
import time

from app.messaging.consumer import MessageConsumer
from app.messaging.message_schema import BankingEventType
from app.messaging.queues import declare_queues_and_bindings
from app.messaging.routing import (
    QUEUE_INTAKE, QUEUE_REQUEST_AGENT, QUEUE_VERIFICATION,
    QUEUE_SERVICE, QUEUE_SUPERVISOR, QUEUE_NOTIFICATION,
)
from app.models.request import Request, RequestStatus
from app.database import SessionLocal
from app.simulation.model import BankingSimulationModel

logger = logging.getLogger(__name__)


def run() -> None:
    model = BankingSimulationModel()
    queues = (
        QUEUE_INTAKE, QUEUE_REQUEST_AGENT, QUEUE_VERIFICATION,
        QUEUE_SERVICE, QUEUE_SUPERVISOR, QUEUE_NOTIFICATION,
    )

    def handle(db, message):
        event = message.event_type
        if event not in (
            BankingEventType.REQUEST_CREATED,
            BankingEventType.REQUEST_CLASSIFIED,
            BankingEventType.REQUEST_ACCEPTED,
            BankingEventType.VERIFICATION_COMPLETED,
        ):
            return
        request = db.query(Request).filter(Request.request_id == message.request_id).first()
        if request is None:
            raise ValueError(f"Request {message.request_id} is not present in PostgreSQL")
        if event == BankingEventType.REQUEST_CREATED and request.request_status == RequestStatus.NEW:
            model.intake_agent.process_request(db, request)
        elif event == BankingEventType.REQUEST_CLASSIFIED and request.request_status == RequestStatus.CLASSIFIED:
            agent = model.scheduler.dispatch_request_agent(model.request_agent_pool, request)
            if agent is None:
                raise RuntimeError("No RequestAgent is available")
            agent.accept_and_queue_request(db, request)
        elif event == BankingEventType.REQUEST_ACCEPTED and request.request_status == RequestStatus.QUEUED:
            model.verification_agent.process_request(db, request)
            if request.request_status in (RequestStatus.HUMAN_REVIEW, RequestStatus.NEEDS_CORRECTION, RequestStatus.REJECTED_INPUT):
                for agent in model.request_agent_pool:
                    if agent.current_request_id == request.request_id:
                        agent.complete_and_release(db, request, final_status=request.request_status)
                        break
        elif event == BankingEventType.VERIFICATION_COMPLETED and request.request_status == RequestStatus.VERIFIED:
            agent = model.scheduler.dispatch_service_agent(model.service_agent_pool, request.service_type)
            if agent is None:
                raise RuntimeError("No matching ServiceAgent is available")
            agent.execute_service(db, request)
            for owner in model.request_agent_pool:
                if owner.current_request_id == request.request_id:
                    owner.complete_and_release(db, request, final_status=request.request_status)
                    break

    def reconcile_verified() -> bool:
        """Resume a staff-approved request even if no broker event was emitted by review."""
        with SessionLocal() as db:
            request = db.query(Request).filter(Request.request_status == RequestStatus.VERIFIED).with_for_update(skip_locked=True).first()
            if request is None:
                return False
            agent = model.scheduler.dispatch_service_agent(model.service_agent_pool, request.service_type)
            if agent is None:
                return False
            try:
                agent.execute_service(db, request)
                db.commit()
                return True
            except Exception:
                db.rollback()
                raise

    topology_ready = False
    while True:
        try:
            if not topology_ready:
                declare_queues_and_bindings()
                topology_ready = True
            handled = 0
            for queue in queues:
                results = MessageConsumer.consume_batch(queue, f"worker:{queue}", handle, max_messages=10)
                handled += len(results)
            if handled == 0:
                if not reconcile_verified():
                    time.sleep(0.5)
        except Exception:
            topology_ready = False
            logger.exception("Worker cycle failed; retrying without dropping queued messages")
            time.sleep(2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
