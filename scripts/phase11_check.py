"""Live acceptance run. Only the --outage option stops services in this Compose project."""

import json
import os
import ssl
import sys
import subprocess
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from smoke_test import ROOT, configuration

cfg = configuration()
base = (
    os.environ.get("BANKFLOW_BROWSER_MODE", cfg.get("BANKFLOW_BROWSER_MODE", "http"))
    + "://localhost:"
    + cfg["FRONTEND_HOST_PORT"]
    + "/api"
)
tls = ssl.create_default_context(cafile=str(ROOT / ".phase11/ca.pem"))


def call(path, body=None, token=""):
    req = Request(
        base + path,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    with urlopen(req, context=tls, timeout=25) as res:
        return json.load(res)


def login(role):
    staff = role != "CUSTOMER"
    return call(
        "/auth/" + ("bank" if staff else "customer") + "/login",
        {
            ("employee_id_or_username" if staff else "username_or_email"): "demo_"
            + role.lower(),
            "password": cfg["DEMO_" + role + "_PASSWORD"],
        },
    )["access_token"]


def docker(*args):
    subprocess.run(["docker", "compose", *args], check=True, cwd=ROOT)


def boundary_checks():
    # These checks only target the local synthetic pool databases.
    isolation = """
from app.config import settings as cfg
import psycopg2
args=dict(host=cfg.DB_HOST,user=cfg.DB_USER,password=cfg.DB_PASSWORD)
names={'bankflow_ai','bankflow_ai_blr','bankflow_ai_che','bankflow_ai_hyd'}
for name in names - {cfg.DB_NAME}:
    try:
        conn=psycopg2.connect(dbname=name,**args)
    except psycopg2.OperationalError as ex:
        assert 'permission denied for database' in str(ex)
    else:
        conn.close()
        raise AssertionError(name)
with psycopg2.connect(dbname=cfg.DB_NAME,**args) as conn:
    with conn.cursor() as cur:
        for table in ('audit_logs','agent_events','federation_events','signing_public'):
            try:
                cur.execute('DELETE FROM '+table+' WHERE false')
            except psycopg2.errors.InsufficientPrivilege:
                conn.rollback()
            else:
                raise AssertionError(table)
print(cfg.DB_NAME,'3 cross-pool connections and 4 no-row deletes denied')
"""
    for name in ("backend", "blr001", "che001", "hyd001"):
        docker("exec", "-T", name, "python", "-c", isolation)
    simultaneous = """
import uuid
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from app.federation.security import make_request, ACCOUNT
from app.federation.gateway import outbound
r=make_request('CHE001',ACCOUNT,'RACE-'+uuid.uuid4().hex,dict(account='CLASSROOM-A-CHE001',subject='CLASSROOM-A'))
sync=Barrier(2)
def check(i):
    sync.wait(timeout=5)
    return outbound(r,mode='VALID' if i==0 else 'REPLAY')
with ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(check,[0,1]))
assert sorted(f['authorization_result'] for f in results)==['AUTHORIZED','REPLAY']
assert sum(f['confirmed'] for f in results)==1
assert sum('destination_audit' in f for f in results)==1
print(r.correlation_id,'two concurrent gateway calls, one destination confirmation')
"""
    docker("exec", "-T", "blr001", "python", "-c", simultaneous)


def main():
    token = login("SUPERVISOR")
    prefix = "/bank/visualizer/live/"

    def action(kind, mode="normal", pool="BLR001", **kwargs):
        return call(prefix + pool, dict(action=kind, mode=mode, **kwargs), token)

    def inspect(run, pool="BLR001"):
        return call(prefix + pool + "?run=" + run, token=token)

    def wait(run, predicate, pool="BLR001"):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            d = inspect(run, pool)
            if predicate(d):
                return d
            time.sleep(0.35)
        raise AssertionError((run, [(m["event"], m["result"]) for m in d["messages"]]))

    def complete(d):
        return (
            d["requests"]
            and all(r["request_status"] == "COMPLETED" for r in d["requests"])
            and all(m["ack_sent"] for m in d["messages"])
        )

    for role in ("CUSTOMER", "EMPLOYEE"):
        try:
            call(prefix + "BLR001", dict(action="lab", mode="success"), login(role))
            raise AssertionError(role)
        except HTTPError as e:
            assert e.code == 403
    for branch in ("BLR001", "CHE001", "HYD001"):
        run = action("start", pool=branch)["run"]
        d = wait(run, complete, branch)
        assert (
            sum(r["allowed"] for r in d["permissions"]) == 1 and d["audit_append_only"]
        )
        assert all(m["tls"].startswith("TLS") for m in d["messages"])
        assert {
            m["recipient"] for m in d["messages"] if m["event"] == "SERVICE_COMPLETED"
        } == {"customer", "supervisor"}
        assert (
            len(
                {
                    m["message_id"]
                    for m in d["messages"]
                    if m["event"] == "SERVICE_COMPLETED"
                }
            )
            == 1
        )
        assert all(m["rules"] and m["first_published"] for m in d["messages"])
        replay = call(prefix + branch + "/manifest?run=" + run, token=token)
        assert replay["schema_version"] == "1.1.0"
        assert {e["event_id"] for e in replay["events"]} == {
            m["message_id"] + "." + m["recipient"] for m in d["messages"]
        }
        assert all(
            e["encrypted"] and e["delivery_status"] == "PROCESSED"
            for e in replay["events"]
        )
        print(branch, run, d["runtime"]["worker"]["tls"], len(d["agents"]), "agents")
    for mode, expected in [
        ("VALID", "AUTHORIZED"),
        ("INVALID_KEY", "INVALID_SIGNATURE"),
        ("OUTSIDE_SCOPE", "UNAUTHORIZED_SCOPE"),
        ("NEGATIVE", "AUTHORIZED"),
        ("DUPLICATE_REPLAY", "REPLAY"),
        ("OFFLINE", "SIMULATED_OFFLINE"),
    ]:
        result = action("federation", mode)["exchange"]
        assert result["authorization_result"] == expected and result["confirmed"] == (
            mode == "VALID"
        ), result
        if mode == "VALID":
            for branch, side in [
                ("BLR001", "source"),
                ("CHE001", "destination"),
                ("MAIN", "gateway"),
            ]:
                assert any(
                    f["result"].get(side + "_audit") == result[side + "_audit"]
                    for f in inspect(result["correlation_id"], branch)["federation"]
                )
        print("Federation", mode, result["authorization_result"], result["confirmed"])
    for mode in (
        "federated",
        "negative",
        "human",
        "incomplete",
        "concurrent",
        "failure",
        "FIFO",
    ):
        run = action("start", mode)["run"]
        expected = {
            "negative": "REJECTED_INPUT",
            "human": "HUMAN_REVIEW",
            "incomplete": "NEEDS_CORRECTION",
        }.get(mode)
        if expected:
            d = wait(run, lambda d: d["requests"][0]["request_status"] == expected)
            if mode == "incomplete":
                action("correct", run=run)
                d = wait(run, complete)
                assert d["requests"][0]["assignment_version"] == 1
        else:
            d = wait(
                run,
                lambda d: complete(d) and (mode != "FIFO" or len(d["metrics"]) == 2),
            )
        if mode == "failure":
            assert d["failures"][0]["recovery_status"] == "RECOVERED"
            assert (
                len(
                    {
                        m["sender"]
                        for m in d["messages"]
                        if m["event"] == "REQUEST_ACCEPTED"
                    }
                )
                == 2
            )
            assert d["requests"][0]["assignment_version"] == 1
        if mode == "concurrent":
            assert (
                len(
                    {
                        m["sender"]
                        for m in d["messages"]
                        if m["event"] == "REQUEST_ACCEPTED"
                    }
                )
                >= 2
            )
        if mode in ("federated", "failure", "human"):
            replay = call(prefix + "BLR001/manifest?run=" + run, token=token)
            if mode == "federated":
                assert (
                    all(
                        f["confirmed"] and f["reached_destination"]
                        for f in replay["federation_events"]
                    )
                    and replay["federation_events"]
                )
            elif mode == "failure":
                assert any(
                    e["event_type"] == "RECOVERY_COMPLETED" for e in replay["events"]
                )
            else:
                assert any(
                    e["event_type"] == "HUMAN_REVIEW_REQUIRED" for e in replay["events"]
                )
        print(mode, run, d["metrics"] or d["requests"][0]["request_status"])
    for mode in (
        "success",
        "ciphertext",
        "metadata",
        "signature",
        "recipient",
        "key",
        "version",
        "duplicate",
        "retry",
        "exhaust",
    ):
        obj = action("lab", mode, hold=True)
        run = obj["run"]
        assert "CHEQUE_BOOK" not in json.dumps(obj["lab"]["envelope"])
        assert inspect(run)["messages"][0]["status"] == "HELD"
        action("publish", run=run)
        if mode == "exhaust":
            d = wait(
                run,
                lambda d: (
                    d["messages"][0]["status"] == "DEAD_LETTER"
                    and d["messages"][0]["published"]
                ),
            )
            assert d["messages"][0]["retries"] == 4
            assert d["requests"][0]["request_status"] == "HUMAN_REVIEW"
            action("replay", delivery=d["messages"][0]["id"])
        if mode in ("success", "duplicate", "retry", "exhaust"):
            d = wait(run, complete)
            assert (
                len([m for m in d["messages"] if m["event"] == "SERVICE_COMPLETED"])
                == 2
            )
            if mode == "exhaust":
                assert d["failures"][0]["recovery_status"] == "RECOVERED"
            if mode == "duplicate":
                assert d["messages"][-1]["duplicates"] >= 1
            if mode == "retry":
                assert d["messages"][-1]["retries"] == 1
        else:
            d = wait(
                run,
                lambda d: (
                    d["messages"][0]["status"] == "REJECTED"
                    and d["messages"][0]["published"]
                ),
            )
            assert len(d["messages"]) == 1
        print("Lab", mode, d["messages"][-1]["result"])
    boundary_checks()
    if "--outage" in sys.argv:
        docker("stop", "rabbitmq")
        try:
            run = action("start")["run"]
            assert inspect(run)["messages"][0]["status"] == "PENDING"
        finally:
            docker("start", "rabbitmq")
        wait(run, complete)
        print("Broker restart preserved", run)
        docker("stop", "che001")
        try:
            run = action("start", "federated")["run"]
            d = wait(
                run, lambda d: d["requests"][0]["request_status"] == "REJECTED_INPUT"
            )
        finally:
            docker("start", "che001")
        d = wait(
            run, lambda d: any(f["result"].get("reconciled") for f in d["federation"])
        )
        assert d["requests"][0]["request_status"] == "REJECTED_INPUT"
        print("Offline destination denied and audit reconciled", run)
    print("Phase 11 live checks passed")


if __name__ == "__main__":
    main()
