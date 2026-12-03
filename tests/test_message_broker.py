"""
BankFlow AI - Message Broker Tests
Tests RabbitMQ connection, topology declaration, message publishing with confirms,
and manual consumer acknowledgements.
"""

import sys
import os
import pytest
from sqlalchemy.orm import Session

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.messaging.connection import connection_manager
from app.messaging.routing import (
    MAIN_EXCHANGE,
    DEAD_LETTER_EXCHANGE,
    QUEUE_INTAKE,
    QUEUE_REQUEST_AGENT,
    QUEUE_VERIFICATION,
    QUEUE_SERVICE,
    QUEUE_SUPERVISOR,
    QUEUE_NOTIFICATION,
    QUEUE_DEAD_LETTER,
)
from app.messaging.exchanges import declare_exchanges
from app.messaging.queues import declare_queues_and_bindings, inspect_queues_status
from app.messaging.message_schema import StandardBankingMessage, BankingEventType
from app.messaging.publisher import MessagePublisher
from app.messaging.consumer import MessageConsumer


def test_rabbitmq_connection_health():
    """Verify RabbitMQ broker connection manager is operational and healthy."""
    health = connection_manager.check_health()
    assert health["connected"] is True
    assert health["status"] == "HEALTHY"
    assert health["port"] == 5671


def test_topology_declaration_and_queue_inspection():
    """Verify exchanges and queues are declared with active status."""
    declare_exchanges()
    assert MAIN_EXCHANGE == "bankflow.events"
    assert DEAD_LETTER_EXCHANGE == "bankflow.dlx"

    declare_queues_and_bindings()
    queues = inspect_queues_status()

    queue_names = [q["queue_name"] for q in queues]
    assert QUEUE_INTAKE in queue_names
    assert QUEUE_REQUEST_AGENT in queue_names
    assert QUEUE_VERIFICATION in queue_names
    assert QUEUE_SERVICE in queue_names
    assert QUEUE_SUPERVISOR in queue_names
    assert QUEUE_NOTIFICATION in queue_names
    assert QUEUE_DEAD_LETTER in queue_names
    assert all(q["status"] == "ACTIVE" for q in queues)


def test_publish_and_consume_with_manual_ack(db_session):
    """Actual AMQPS, confirms, authenticated ciphertext, manual acknowledgment."""
    from app.live.protocol import emit,canonical,ring,unseal,INTAKE
    from app.live.dispatch import tls_version
    from sqlalchemy import text
    msg=emit(db_session,None,"AGENT_HEARTBEAT",INTAKE)
    env=db_session.scalar(text("SELECT envelope FROM outbox WHERE message_id=:m"),{"m":msg["message_id"]})
    ch=connection_manager.get_sync_channel()
    assert tls_version(ch).startswith("TLS")
    queue=ch.queue_declare("",exclusive=True).method.queue
    ch.basic_publish("",queue,canonical(env),mandatory=True)
    method,_,raw=ch.basic_get(queue,auto_ack=False)
    assert b"AGENT_HEARTBEAT" not in raw and msg["message_id"].encode() not in raw
    assert unseal(raw,"supervisor",ring(),db_session)==msg
    ch.basic_ack(method.delivery_tag)
    ch.queue_delete(queue)
