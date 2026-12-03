"""Bounded read models. Never return raw customer fields or credentials."""

from datetime import timedelta
from sqlalchemy import text
from app.live.protocol import POOL, now


def rows(db, sql, **params):
    return [dict(r) for r in db.execute(text(sql), params).mappings()]


def snapshot(db, run=None, summary=False):
    agents = rows(
        db,
        """SELECT substring(a.agent_code from 3) AS code,agent_type AS role,health_status AS health,
        availability_status AS availability,processing_status AS state,last_heartbeat_at AS heartbeat,
        is_paused AS paused,completed_work_count AS completed,failed_work_count AS failures,r.request_id AS task
        FROM agents a LEFT JOIN requests r ON a.current_request_id=r.id
        WHERE a.agent_code LIKE 'L.%' AND health_status<>'DISABLED' ORDER BY a.id""",
    )
    runtime = {
        row["name"]: dict(row["value"], updated=row["updated"])
        for row in rows(
            db, "SELECT * FROM runtime_state WHERE name IN ('worker','dispatcher')"
        )
    }
    threshold = now() - timedelta(seconds=20)
    online = "worker" in runtime and runtime["worker"]["updated"] > threshold
    for a in agents:
        if a["health"] == "HEALTHY" and (
            not a["heartbeat"] or a["heartbeat"] < threshold
        ):
            a["health"] = "UNRESPONSIVE"
    counts = rows(
        db,
        """SELECT count(*) FILTER(WHERE request_status='COMPLETED') completed,
             count(*) FILTER(WHERE request_status NOT IN ('REJECTED_INPUT','COMPLETED','FAILED')) pending
             FROM requests WHERE execution_mode='LIVE'""",
    )[0]
    data = dict(
        pool=POOL,
        online=online,
        agents=agents,
        runtime=runtime,
        active=sum(a["health"] == "HEALTHY" for a in agents),
        **counts,
    )
    if summary:
        return data
    data["backlog"] = rows(
        db,
        """SELECT count(*) AS due,
        count(*) FILTER(WHERE due<clock_timestamp()-interval '10 seconds') AS delayed,
        coalesce(max(extract(epoch FROM clock_timestamp()-due)),0) AS oldest_seconds
        FROM outbox WHERE published IS NULL AND due<=now()""",
    )[0]
    data["requests"] = rows(
        db,
        """SELECT request_id,service_type,request_status,assignment_version,
         approved_version,reason_code,run_id,experiment,federation_status,created_at,completed_at
         FROM requests WHERE execution_mode='LIVE' AND (:run IS NULL OR run_id=:run)
         ORDER BY (reason_code='RETRY_LIMIT' AND request_status='HUMAN_REVIEW') IS TRUE DESC,id DESC LIMIT 70""",
        run=run,
    )
    data["messages"] = rows(
        db,
        """SELECT o.id,message_id,o.request_id,recipient,version,sender,event,cause,reason,
        created,published,first_published,rules,processed,ack_sent,status,result,actor,retries,duplicates,dlq,encrypt_us,decrypt_us,tls,
        o.envelope->>'kid' AS kid,r.service_type,r.run_id,extract(epoch FROM processed-created)*1000 AS latency_ms
        FROM outbox o LEFT JOIN requests r ON o.request_id=r.request_id
        WHERE (:run IS NULL OR r.run_id=:run) AND (event<>'AGENT_HEARTBEAT' OR created>now()-interval '1 minute')
        ORDER BY (r.reason_code='RETRY_LIMIT' AND o.status='DEAD_LETTER' AND o.version=r.assignment_version-1) IS TRUE DESC,o.id DESC LIMIT 200""",
        run=run,
    )
    data["receipts"] = rows(
        db,
        """SELECT d.delivery,d.recipient,d.at,d.outcome FROM receipts d
        LEFT JOIN outbox o ON o.id=d.delivery LEFT JOIN requests r ON o.request_id=r.request_id
        WHERE (:run IS NULL OR r.run_id=:run) ORDER BY d.id DESC LIMIT 250""",
        run=run,
    )
    data["failures"] = rows(
        db,
        """SELECT f.agent_code,f.request_code,f.failure_type,f.recovery_status,
        f.created_at,f.recovered_at,extract(epoch FROM f.recovered_at-f.created_at)*1000 AS recovery_ms
        FROM agent_failures f LEFT JOIN requests r ON f.request_code=r.request_id
        WHERE (:run IS NULL OR r.run_id=:run) ORDER BY f.id DESC LIMIT 60""",
        run=run,
    )
    data["federation"] = rows(
        db,
        """SELECT f.federation_event_id AS audit,f.event_type,f.correlation_id,
        jsonb_build_object('source_branch_id',f.source_branch_id, 'destination_branch_id',f.destination_branch_id,
             'correlation_id',f.correlation_id,'requested_scope',f.requested_scope) || f.response_payload::jsonb AS result
        FROM federation_events f WHERE f.event_type IN ('SOURCE','GATEWAY','DESTINATION')
        AND (:run IS NULL OR f.correlation_id IN (SELECT request_id FROM requests WHERE run_id=:run)
             OR f.correlation_id=:run) ORDER BY f.id DESC LIMIT 50""",
        run=run,
    )
    data["permissions"] = rows(
        db,
        """SELECT datname,has_database_privilege(current_user,datname,'CONNECT') AS allowed
        FROM pg_database WHERE datname LIKE 'bankflow_ai%' ORDER BY datname""",
    )
    data["audit_append_only"] = not db.scalar(
        text("""SELECT has_table_privilege(current_user,'audit_logs',
        'UPDATE,DELETE,TRUNCATE')""")
    )
    if run:
        data["metrics"] = comparison(db, run)
    return data


def comparison(db, run):
    return rows(
        db,
        """WITH samples AS (
       SELECT experiment,created_at,completed_at,extract(epoch FROM completed_at-created_at) AS latency,
          (SELECT min(created) FROM outbox WHERE request_id=r.request_id AND event='REQUEST_ACCEPTED') AS assigned
       FROM requests r WHERE run_id=:run AND experiment IN ('FIFO','LEAST_LOADED')
    ), cohorts AS (
       SELECT experiment, count(*) AS size,count(completed_at) AS completed,avg(latency)*1000 AS mean_ms,
         percentile_cont(0.95) WITHIN GROUP (ORDER BY latency)*1000 AS p95_ms,
         avg(extract(epoch FROM assigned-created_at))*1000 AS wait_ms,
         sum(extract(epoch FROM completed_at-assigned)) AS busy,
         extract(epoch FROM max(completed_at)-min(created_at)) AS span
       FROM samples GROUP BY experiment
    ) SELECT experiment,size,completed,mean_ms,p95_ms,wait_ms,completed/nullif(span,0) AS per_second,
        100*busy/nullif(span*(SELECT count(*) FROM agents WHERE agent_code LIKE 'L.Request%'
                        AND health_status<>'DISABLED'),0) AS utilization_pct
      FROM cohorts ORDER BY experiment""",
        run=run,
    )
