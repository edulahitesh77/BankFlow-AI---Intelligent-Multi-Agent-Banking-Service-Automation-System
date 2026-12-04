"""Staff playback evidence. Keep all reads local to the selected pool and request."""

import re

from app.live.evidence import rows
from app.live.protocol import POOL
from app.models.agent_event import AgentEvent
from app.simulation.exporter import SimulationExporter
from sqlalchemy.orm import defer


def public_reason(value):
    # Staff can enter arbitrary text. Exclude notes, instructions and account references.
    if value in (
        "Document Illegible",
        "Address Mismatch",
        "Invalid Leaf Count Selection",
        "Incomplete Identification Reference",
        "Other Discrepancy",
    ) or (value and re.fullmatch(r"[A-Z]+(?:_[A-Z]+)+", value)):
        return value
    return None


def journey_list(db, source, status, search):
    modes = {"LIVE": ["LIVE"], "REPLAY": ["LIVE", "LEGACY"], "SIM": ["SIM"]}
    filters = {
        "active": [
            "NEW",
            "CLASSIFIED",
            "QUEUED",
            "VERIFIED",
            "IN_SERVICE",
            "HUMAN_REVIEW",
            "NEEDS_CORRECTION",
        ],
        "completed": ["COMPLETED"],
        "review": ["HUMAN_REVIEW"],
        "correction": ["NEEDS_CORRECTION"],
        "rejected": ["REJECTED_INPUT", "FAILED"],
    }
    return rows(
        db,
        """
        SELECT request_id,service_type,request_status,execution_mode,created_at
        FROM requests WHERE execution_mode=ANY(:modes)
        AND (:unfiltered OR request_status=ANY(:statuses))
        AND (strpos(lower(request_id),lower(:q))>0
             OR strpos(lower(service_type),replace(lower(:q),' ','_'))>0)
        ORDER BY id DESC LIMIT 100
    """,
        modes=modes[source],
        unfiltered=status == "all",
        statuses=filters.get(status, []),
        q=search.strip(),
    )


def journey_detail(db, request_id):
    # Unlike snapshot(), no global time window or recent-message limit applies.
    request = rows(
        db,
        """
        SELECT r.id,r.request_id,r.service_type,r.request_status,r.execution_mode,
        r.assignment_version,r.reason_code,r.created_at,r.updated_at,r.completed_at,
        a.agent_code AS owner,r.federation_status,r.origin_branch_id
        FROM requests r LEFT JOIN agents a ON a.id=r.assigned_agent_id
        WHERE r.request_id=:rid
    """,
        rid=request_id,
    )
    if not request:
        return None
    data = request[0]
    pk = data.pop("id")
    data["pool"] = POOL
    data["reason_code"] = public_reason(data["reason_code"])
    events = (
        db.query(AgentEvent)
        .options(defer(AgentEvent.payload))
        .filter(
            AgentEvent.request_id == request_id,
            AgentEvent.event_type != "AGENT_HEARTBEAT",
        )
        .order_by(AgentEvent.id)
    )
    data["events"] = [
        dict(
            SimulationExporter.event_fields(ev),
            reason_code=public_reason(ev.reason_code),
        )
        for ev in events
    ]
    data["messages"] = rows(
        db,
        """
        SELECT id,message_id,event,sender,recipient,actor,version,reason,cause,created,
        status,result,processed,rules,encrypt_us IS NOT NULL AS encrypted
        FROM outbox WHERE request_id=:rid ORDER BY id
    """,
        rid=request_id,
    )
    data["reviews"] = rows(
        db,
        """
        SELECT r.id,r.created_at,r.review_decision,e.employee_code
        FROM review_records r LEFT JOIN employees e ON e.id=r.employee_id
        WHERE r.request_id=:pk ORDER BY r.id
    """,
        pk=pk,
    )
    data["corrections"] = rows(
        db,
        """
        SELECT c.id,c.created_at,c.correction_reason,e.employee_code
        FROM correction_records c LEFT JOIN employees e ON e.id=c.employee_id
        WHERE c.request_id=:pk ORDER BY c.id
    """,
        pk=pk,
    )
    for correction in data["corrections"]:
        correction["correction_reason"] = public_reason(correction["correction_reason"])
    data["failures"] = rows(
        db,
        """
        SELECT id,agent_code,failure_type,created_at,recovery_status
        FROM agent_failures WHERE request_code=:rid OR request_id=:pk ORDER BY id
    """,
        rid=request_id,
        pk=pk,
    )
    # Customer subscriber receipts are on the outbox. Mesa writes its notice
    # directly, in the fulfillment transaction, without a broker delivery.
    data["completion_notice"] = rows(
        db,
        """
        SELECT id,created_at FROM notifications WHERE request_id=:pk
        AND notification_title IN ('Service Request Completed','Service Completed')
        ORDER BY id LIMIT 1
    """,
        pk=pk,
    )
    data["federation"] = rows(
        db,
        """
        SELECT id,timestamp,source_branch_id,destination_branch_id,event_status,
        response_payload->>'gateway_audit' IS NOT NULL AS gateway,
        response_payload->>'destination_audit' IS NOT NULL AS destination,
        response_payload->>'confirmed'='true' AS confirmed
        FROM federation_events WHERE correlation_id=:rid AND event_type='SOURCE'
        ORDER BY id
    """,
        rid=request_id,
    )
    return data
