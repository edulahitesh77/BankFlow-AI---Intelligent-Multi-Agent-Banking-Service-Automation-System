"""One broker delivery, one rule stage. PostgreSQL owns assignments across restarts."""

import os
import uuid
from datetime import timedelta

from sqlalchemy import text

from app.live.protocol import (
    POOL,
    CUSTOMER,
    INTAKE,
    VERIFY,
    SUPERVISOR,
    SERVICES,
    WORKERS,
    emit,
    now,
    Rejected,
)
from app.models.request import Request, RequestStatus as S
from app.models.agent import Agent
from app.models.failure_record import AgentFailure
from app.messaging.notifications import dispatch_customer_notification
from app.simulation.model import BankingSimulationModel
from app.simulation.configuration import SimulationConfig
from app.services.audit_service import AuditService

COUNT = int(os.getenv("REQUEST_AGENTS", "3"))
if not 2 <= COUNT <= len(WORKERS):
    raise ValueError("Choose 2–16 live Request Agents")


class Capacity(Exception):
    pass


def pool():
    return BankingSimulationModel(SimulationConfig(num_request_agents=COUNT))


def agent(db, code):
    return db.query(Agent).filter_by(agent_code="L." + code).with_for_update().one()


def register(db):
    db.execute(text("SELECT pg_advisory_xact_lock(31011)"))
    for a in pool().get_all_agents():
        if not db.query(Agent).filter_by(agent_code="L." + a.agent_code).first():
            db.add(
                Agent(
                    agent_code="L." + a.agent_code,
                    agent_type=a.agent_type,
                    branch_id=POOL,
                    last_heartbeat_at=now(),
                )
            )


def release(db, r, completed=True):
    if r.assigned_agent_id:
        owner = db.get(Agent, r.assigned_agent_id, with_for_update=True)
        if owner and owner.current_request_id == r.id:
            owner.current_request_id = None
            owner.availability_status = "AVAILABLE"
            owner.processing_status = "IDLE"
            owner.completed_work_count += int(completed)
        r.assigned_agent_id = None


def recover(db, r, owner, why):
    if (
        r.request_status not in (S.QUEUED, S.VERIFIED)
        or owner.current_request_id != r.id
    ):
        raise Rejected("NO_ACTIVE_OWNERSHIP")
    failure = AgentFailure(
        failure_id=uuid.uuid4().hex,
        agent_id=owner.id,
        agent_code=owner.agent_code,
        request_id=r.id,
        request_code=r.request_id,
        failure_type=why,
        recovery_status="RECOVERING",
    )
    db.add(failure)
    release(db, r, False)
    owner.failed_work_count += 1
    owner.health_status = "RECOVERING"
    owner.last_error_message = why
    owner.last_active_at = now()
    r.assignment_version += 1
    r.retry_count += 1
    r.last_recovery_at = now()
    r.recovery_reason = owner.agent_code
    # Human approval is fenced to the old version.
    if r.retry_count > 3 or r.approved_version is not None:
        r.request_status = S.HUMAN_REVIEW
        r.review_required = True
        r.approved_version = None
        failure.recovery_status = "ESCALATED_TO_HUMAN"
        emit(db, r, "HUMAN_REVIEW_REQUIRED", SUPERVISOR, "RECOVERY_LIMIT_OR_REAPPROVAL")
    else:
        r.request_status = S.CLASSIFIED
        emit(db, r, "REQUEST_CLASSIFIED", SUPERVISOR, "REASSIGN_FAILED_OWNER")
    AuditService.record_event(
        db, "RECOVERY", request_id=r.request_id, description=why, auto_commit=False
    )


def heartbeat(db, beat):
    # Lock requests before agents, matching the stage handlers' lock order.
    for r in (
        db.query(Request)
        .filter(
            Request.execution_mode == "LIVE",
            Request.assigned_agent_id.isnot(None),
            Request.request_status.in_([S.QUEUED, S.VERIFIED]),
        )
        .with_for_update(skip_locked=True)
    ):
        owner = db.get(Agent, r.assigned_agent_id, with_for_update=True)
        if owner.health_status == "FAILED" or (
            owner.last_heartbeat_at
            and owner.last_heartbeat_at < now() - timedelta(seconds=45)
        ):
            recover(db, r, owner, "UNRESPONSIVE_HEARTBEAT")
        elif r.updated_at < now() - timedelta(seconds=90):
            recover(db, r, owner, "PROCESSING_TIMEOUT")
    agents = (
        db.query(Agent)
        .filter(Agent.agent_code.startswith("L."))
        .order_by(Agent.id)
        .with_for_update()
        .all()
    )
    for a in agents:
        code = a.agent_code[2:]
        if code in WORKERS[COUNT:]:
            a.health_status = "DISABLED"
            continue
        if a.health_status == "DISABLED" or (
            a.health_status == "RECOVERING"
            and a.last_active_at < now() - timedelta(seconds=6)
        ):
            a.health_status = "HEALTHY"
        if not a.is_paused and a.health_status == "HEALTHY":
            a.last_heartbeat_at = now()
    healthy = [a for a in agents if a.health_status == "HEALTHY" and not a.is_paused]
    healthy = [a for a in healthy if POOL != "MAIN" or a.agent_code != "L." + CUSTOMER]
    if healthy and beat % 3 == 0:
        emit(
            db,
            None,
            "AGENT_HEARTBEAT",
            healthy[(beat // 3) % len(healthy)].agent_code[2:],
        )


STAGES = {
    "REQUEST_CREATED": S.NEW,
    "REQUEST_CLASSIFIED": S.CLASSIFIED,
    "REQUEST_ACCEPTED": S.QUEUED,
    "VERIFICATION_COMPLETED": S.VERIFIED,
    "REVIEW_APPROVED": S.CLASSIFIED,
}


def escalate_exhaustion(db, row):
    """Fence only the current business stage, atomically with the dead letter."""
    event = row["event"]
    if event not in STAGES:
        return "DELIVERY_FAILED"
    r = (
        db.query(Request)
        .filter_by(request_id=row["request_id"], execution_mode="LIVE")
        .populate_existing()
        .with_for_update()
        .first()
    )
    if (
        not r
        or r.assignment_version != row["version"]
        or r.request_status != STAGES[event]
    ):
        return "SUPERSEDED"
    release(db, r, False)
    mandatory = r.review_required or r.approved_version is not None
    r.assignment_version += 1
    r.approved_version = None
    r.review_required = True
    r.request_status = S.HUMAN_REVIEW
    r.reason_code = "RETRY_LIMIT"
    r.recovery_reason = f"DLQ:{row['id']}:{int(bool(mandatory))}"
    db.info["cause"] = row["message_id"]
    emit(db, r, "HUMAN_REVIEW_REQUIRED", SUPERVISOR, "RETRY_LIMIT")
    AuditService.record_event(
        db,
        "RETRY_ESCALATED",
        request_id=r.request_id,
        description=f"Supervisor stopped {event}, delivery {row['id']}",
        auto_commit=False,
    )
    return "ESCALATED_TO_HUMAN"


def handle(db, m, retries):
    event = m["event"]
    recipient = m["recipient"]
    db.info["cause"] = m["message_id"]
    if event == "AGENT_HEARTBEAT":
        agent(db, m["sender"])
        return SUPERVISOR, "HEARTBEAT_OBSERVED"
    r = (
        db.query(Request)
        .filter_by(request_id=m["request_id"], execution_mode="LIVE")
        .with_for_update()
        .first()
    )
    if not r or (POOL not in ("TEST", "MAIN") and r.branch_id != POOL):
        raise Rejected("REQUEST_OUTSIDE_POOL")
    if r.assignment_version != m["version"]:
        raise Rejected(
            "STALE_VERSION" if r.assignment_version > m["version"] else "FUTURE_VERSION"
        )
    if m["payload"] and m["payload"]["service_type"] != r.service_type.value:
        raise Rejected("SERVICE_MISMATCH")
    if event in STAGES and r.request_status != STAGES[event]:
        raise Rejected("UNEXPECTED_STATE")
    rules = db.info.setdefault("rules", [])
    rules.append("Pool, version and stage")
    if event == "REQUEST_CREATED":
        rules.append("Required fields and risk flags for " + r.service_type.value)
        if r.experiment == "retry" and retries == 0 or r.experiment == "exhaust":
            raise RuntimeError("Isolated transient failure")
        actor = INTAKE
        pool().intake_agent.process_request(db, r)
    elif recipient == "assignment":
        if event == "REVIEW_APPROVED" and r.approved_version != r.assignment_version:
            raise Rejected("REVIEW_REQUIRED")
        q = db.query(Agent).filter(
            Agent.agent_code.in_(["L." + s for s in WORKERS[:COUNT]]),
            Agent.current_request_id.is_(None),
            Agent.health_status == "HEALTHY",
            Agent.is_paused.is_(False),
        )
        if r.recovery_reason:
            q = q.filter(Agent.agent_code != r.recovery_reason)
        if r.experiment == "concurrent" and r.run_id:
            # Prior classroom runs may have left very uneven lifetime counts.
            q = q.order_by(
                text("""(SELECT count(*) FROM outbox o
                JOIN requests t ON t.request_id=o.request_id WHERE t.run_id=:cohort
                AND o.event='REQUEST_ACCEPTED' AND 'L.' || o.sender=agents.agent_code)""").bindparams(
                    cohort=r.run_id
                )
            )
        if r.experiment == "FIFO":
            if (
                db.query(Request.id)
                .filter(
                    Request.run_id == r.run_id,
                    Request.id < r.id,
                    Request.request_status.in_([S.NEW, S.CLASSIFIED]),
                )
                .first()
            ):
                raise Capacity()
            q = q.order_by(Agent.id)
        owner = (
            q.order_by(Agent.completed_work_count, Agent.id)
            .with_for_update(skip_locked=True)
            .first()
        )
        if not owner:
            raise Capacity()
        actor = owner.agent_code[2:]
        rules.append(
            "Locked idle owner with "
            + str(owner.completed_work_count)
            + " completed tasks"
        )
        worker = next(a for a in pool().request_agent_pool if a.agent_code == actor)
        worker.db_id = owner.id
        owner.current_request_id = r.id
        owner.availability_status = owner.processing_status = "BUSY"
        worker.accept_and_queue_request(db, r)
        for f in db.query(AgentFailure).filter_by(
            request_id=r.id, recovery_status="RECOVERING"
        ):
            f.recovery_status = "RECOVERED"
            f.error_details = "Reassigned to " + actor
            f.recovered_at = now()
        if r.experiment == "failure" and r.assignment_version == 0:
            owner.health_status = "FAILED"
            emit(db, r, "AGENT_FAILED", actor, "INJECTED_AGENT_STOP")
    elif event in ("REQUEST_ACCEPTED", "VERIFICATION_COMPLETED", "AGENT_FAILED"):
        owner = (
            db.get(Agent, r.assigned_agent_id, with_for_update=True)
            if r.assigned_agent_id
            else None
        )
        if (
            not owner
            or owner.current_request_id != r.id
            or (
                event != "VERIFICATION_COMPLETED"
                and owner.agent_code != "L." + m["sender"]
            )
        ):
            raise Rejected("OWNER_MISMATCH")
        rules.append("Exclusive owner " + owner.agent_code[2:])
        if event == "AGENT_FAILED":
            actor = SUPERVISOR
            recover(db, r, owner, "CRASH_DURING_EXECUTION")
        else:
            if owner.health_status != "HEALTHY" or owner.is_paused:
                raise Capacity()
            model = pool()
            if event == "REQUEST_ACCEPTED":
                actor = VERIFY
                model.verification_agent.process_request(db, r)
            else:
                rules.append("Service skill and form completeness")
                actor = SERVICES[r.service_type.value]
                model.scheduler.dispatch_service_agent(
                    model.service_agent_pool, r.service_type
                ).execute_service(db, r)
            if r.request_status != S.VERIFIED:
                release(db, r)
            if r.experiment == "FIFO" and r.request_status == S.COMPLETED:
                from app.live.demo import benchmark_next

                benchmark_next(db, r)
    elif recipient == "customer":
        actor = CUSTOMER
        db.info["notify"] = True
        dispatch_customer_notification(
            db, r, event.replace("_", " ").title(), f"{r.request_id} · {m['reason']}"
        )
    else:
        actor = SUPERVISOR
    a = agent(db, actor)
    if a.is_paused or (a.health_status != "HEALTHY" and recipient != "assignment"):
        raise Capacity()
    a.last_active_at = now()
    if actor not in WORKERS:
        a.completed_work_count += 1
    return actor, r.request_status.value
