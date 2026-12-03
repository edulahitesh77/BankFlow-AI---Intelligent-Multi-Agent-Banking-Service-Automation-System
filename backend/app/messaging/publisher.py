"""Map existing Mesa events to minimal telemetry and transactional live deliveries."""

import uuid
from app.live.protocol import emit, CUSTOMER, RULES
from app.models.agent_event import AgentEvent
from app.models.request import Request


class MessagePublisher:
    @staticmethod
    def publish_event(
        db,
        message,
        previous_state=None,
        new_state=None,
        exchange=None,
        routing_key=None,
    ):
        req = db.query(Request).filter_by(request_id=message.request_id).first()
        event = message.event_type.value
        sender = message.sender_agent_id
        payload = {}
        if req:
            message.correlation_id = req.request_id
            if event in RULES and RULES[event][2]:
                payload = {"service_type": req.service_type.value}
            if req.execution_mode == "LIVE":
                if sender == "CustomerPortal":
                    sender = CUSTOMER
                if event == "REQUEST_ASSIGNED":
                    sender = message.receiver_agent_id
                reason = message.reason_code or {
                    "REQUEST_CLASSIFIED": "FIELDS_COMPLETE",
                    "REQUEST_ASSIGNED": "FIFO_FIRST_AVAILABLE"
                    if req.experiment == "FIFO"
                    else "LEAST_LOADED_AVAILABLE",
                    "REQUEST_ACCEPTED": "EXCLUSIVE_OWNER",
                    "SERVICE_COMPLETED": "SERVICE_FULFILLED",
                }.get(event, event)
                emit(db, req, event, sender, reason, message.message_id)
        db.add(
            AgentEvent(
                event_id="EVT-" + uuid.uuid4().hex,
                request_id=message.request_id,
                agent_id=sender,
                event_type=event,
                previous_state=previous_state,
                new_state=new_state,
                timestamp=message.timestamp,
                reason_code=message.reason_code,
                payload=payload,
            )
        )
        db.flush()
        return message

    @staticmethod
    async def publish_event_async(
        db, message, previous_state=None, new_state=None, **kwargs
    ):
        return MessagePublisher.publish_event(db, message, previous_state, new_state)
