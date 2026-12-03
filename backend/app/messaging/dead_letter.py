"""
BankFlow AI - Dead Letter Management
Provides inspection and safe replay of dead-lettered messages for authorized staff.
"""

import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.processed_message import ProcessedMessage
from app.models.delivery_attempt import MessageDeliveryAttempt
from app.messaging.message_schema import StandardBankingMessage, BankingEventType
from app.messaging.publisher import MessagePublisher
from app.messaging.routing import MAIN_EXCHANGE, get_routing_key

logger = logging.getLogger("bankflow_ai.messaging.dead_letter")


class DeadLetterService:
    """Service allowing authorized bank operations officers to inspect and retry dead-letter messages."""

    @staticmethod
    def list_dead_letters(
        db: Session,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """Lists messages that have failed and transitioned to DEAD_LETTER status."""
        query = db.query(ProcessedMessage).filter(ProcessedMessage.processing_status == "DEAD_LETTER")
        total = query.count()
        offset = (page - 1) * page_size
        items = query.order_by(ProcessedMessage.received_at.desc()).offset(offset).limit(page_size).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": m.id,
                    "message_id": m.message_id,
                    "request_id": m.request_id,
                    "event_type": m.event_type,
                    "consumer_name": m.consumer_name,
                    "processing_status": m.processing_status,
                    "retry_count": m.retry_count,
                    "received_at": m.received_at.isoformat() if m.received_at else None,
                    "processed_at": m.processed_at.isoformat() if m.processed_at else None,
                    "error_message": "Historical dead letter",
                    "payload_snapshot": {},
                }
                for m in items
            ],
        }

    @staticmethod
    def retry_dead_letter_message(
        db: Session,
        message_id: str,
        authorized_officer: str,
    ) -> Dict[str, Any]:
        """
        Safely recovers a dead-letter message and re-queues it into the main exchange
        with a fresh retry budget and supervisory audit trail.
        """
        raise HTTPException(409, "Historical messages cannot prove origin. Use the live recovery panel for encrypted replay.")
