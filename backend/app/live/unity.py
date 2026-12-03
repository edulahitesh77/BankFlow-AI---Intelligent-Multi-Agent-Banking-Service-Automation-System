"""Unity 1.1. Historical frames show observed actions. Final frame is a current snapshot."""

from collections import Counter
from app.live.protocol import now
from app.schemas.unity_export import SimulationManifestExport
from app.simulation.exporter import STAGE_MAPPING


def manifest(data, run):
    ts = now().isoformat()
    agents = [
        dict(
            agent_code=a["code"],
            agent_type=a["role"],
            availability_status=a["availability"],
            processing_status=a["state"],
            health_status=a["health"],
            current_request_id=a["task"],
            completed_count=a["completed"],
            failed_count=a["failures"],
            is_paused=a["paused"],
            last_heartbeat_at=str(a["heartbeat"]),
        )
        for a in data["agents"]
    ]
    requests = {
        r["request_id"]: dict(
            request_id=r["request_id"],
            service_type=r["service_type"],
            status=r["request_status"],
            stage=STAGE_MAPPING[r["request_status"]],
            assignment_version=r["assignment_version"],
        )
        for r in data["requests"]
    }
    events = []
    for m in data["messages"]:
        if m["event"] == "AGENT_HEARTBEAT":
            continue
        events.append(
            dict(
                event_id=m["message_id"] + "." + m["recipient"],
                timestamp=str(m["processed"] or m["created"]),
                event_type=m["event"],
                request_id=m["request_id"],
                sender_agent=m["sender"],
                receiver_agent=m["actor"] or m["recipient"],
                assignment_version=m["version"],
                reason_code=m["result"] if m["dlq"] else m["reason"],
                new_state=m["result"],
                encrypted=True,
                delivery_status=m["status"],
                correlation_id=m["request_id"],
                branch=data["pool"],
            )
        )
    for i, f in enumerate(data["failures"]):
        if f["recovered_at"]:
            events.append(
                dict(
                    event_id=f["request_code"] + ".recovery." + str(f["recovered_at"]),
                    timestamp=str(f["recovered_at"]),
                    event_type="RECOVERY_COMPLETED",
                    request_id=f["request_code"],
                    sender_agent="AGT-SUPERVISOR-01",
                    receiver_agent="",
                    reason_code=f["failure_type"],
                    delivery_status=f["recovery_status"],
                )
            )
    federated = []
    for item in data["federation"]:
        f = item["result"]
        if f.get("gateway_audit"):
            fed = dict(
                federation_event_id=f["gateway_audit"],
                source_branch_id=f["source_branch_id"],
                destination_branch_id=f["destination_branch_id"],
                requested_scope=f["requested_scope"],
                event_type="EXCHANGE",
                authorization_result=f["authorization_result"],
                event_status=f["status"],
                correlation_id=f["correlation_id"],
                timestamp=f["timestamp"],
                confirmed=f["confirmed"],
                reached_destination=bool(f.get("destination_audit")),
            )
            federated.append(fed)
            events.append(
                dict(
                    event_id=f["gateway_audit"],
                    timestamp=f["timestamp"],
                    event_type="FEDERATION",
                    request_id=f["correlation_id"],
                    sender_agent=f["source_branch_id"],
                    receiver_agent="Gateway",
                    delivery_status=f["status"],
                    reason_code=f["authorization_result"],
                )
            )
    snapshots = []
    events.sort(key=lambda e: e["timestamp"].replace(" ", "T"))
    ticks = {}
    for i, e in enumerate(events):
        ticks[e["event_id"]] = e["tick"] = i
        state = e.get("new_state")
        rid = e["request_id"]
        active = []
        if rid in requests and state in STAGE_MAPPING:
            active.append(
                dict(
                    requests[rid],
                    status=state,
                    stage=STAGE_MAPPING[state],
                    assignment_version=e.get("assignment_version", 0),
                )
            )
        frame = []
        for a in agents:
            code = a["agent_code"]
            failed = e["event_type"] == "AGENT_FAILED" and code == e["sender_agent"]
            acting = (
                code == e["receiver_agent"] and e.get("delivery_status") == "PROCESSED"
            )
            frame.append(
                dict(
                    agent_code=code,
                    agent_type=a["agent_type"],
                    availability_status="UNKNOWN",
                    health_status="FAILED" if failed else "UNKNOWN",
                    processing_status=e["event_type"] if acting else "UNKNOWN",
                    current_request_id=rid if acting else None,
                )
            )
        snapshots.append(
            dict(
                tick=i,
                timestamp=e["timestamp"],
                queue_counts={},
                agents=frame,
                active_requests=active,
            )
        )
    for f in federated:
        f["tick"] = ticks[f["federation_event_id"]]
    counts = Counter(r["status"] for r in requests.values())
    snapshots.append(
        dict(
            tick=len(events),
            timestamp=ts,
            agents=agents,
            active_requests=list(requests.values()),
            queue_counts=dict(counts),
        )
    )
    failed = counts["FAILED"] + counts["REJECTED_INPUT"]
    workers = [a for a in agents if a["agent_type"] == "REQUEST"]
    metrics = dict(
        total_requests=len(requests),
        completed_requests=counts["COMPLETED"],
        failed_requests=failed,
        pending_requests=len(requests) - failed - counts["COMPLETED"],
        human_review_requests=counts["HUMAN_REVIEW"],
        recovered_requests=sum(f["recovered_at"] is not None for f in data["failures"]),
        avg_waiting_time_ticks=-1,
        avg_completion_time_ticks=-1,
        throughput_per_minute=-1,
        message_integrity_rate=-1,
        request_agent_utilization=sum(bool(a["current_request_id"]) for a in workers)
        / max(len(workers), 1),
    )
    return SimulationManifestExport(
        schema_version="1.1.0",
        simulation_id=run or data["pool"],
        scenario_name=data["pool"] + " · recorded actions + current snapshot",
        exported_at=ts,
        total_ticks=len(snapshots),
        total_events=len(events),
        metrics=metrics,
        snapshots=snapshots,
        events=events,
        federation_events=federated,
    )
