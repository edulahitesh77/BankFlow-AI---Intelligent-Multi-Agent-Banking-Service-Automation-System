"""Exercise the running local stack with synthetic data; no credentials are printed."""

import json
import ssl
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def configuration() -> dict[str, str]:
    return dict(
        line.split("=", 1)
        for line in (ROOT / ".env").read_text().splitlines()
        if line and not line.startswith("#") and "=" in line
    )


def main() -> None:
    config = configuration()
    mode = os.environ.get(
        "BANKFLOW_BROWSER_MODE", config.get("BANKFLOW_BROWSER_MODE", "http")
    )
    api = f"{mode}://127.0.0.1:{config['FRONTEND_HOST_PORT']}"

    def call(path, method="GET", data=None, token=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(api + path, data=body, headers=headers, method=method)
        try:
            with urlopen(
                request,
                timeout=15,
                context=ssl.create_default_context(
                    cafile=str(ROOT / ".phase11/ca.pem")
                ),
            ) as response:
                content = response.read()
                return (
                    response.status,
                    json.loads(content)
                    if content
                    and response.headers.get_content_type() == "application/json"
                    else content.decode(),
                )
        except HTTPError as error:
            content = error.read()
            return (
                error.code,
                json.loads(content)
                if content and error.headers.get_content_type() == "application/json"
                else content.decode(),
            )

    def expect(code, path, method="GET", data=None, token=None):
        actual, result = call(path, method, data, token)
        if actual != code:
            raise AssertionError(f"{method} {path}: expected {code}, got {actual}")
        return result

    registration = expect(
        201,
        "/api/auth/customer/register",
        "POST",
        {
            "full_name": "Synthetic Smoke Customer",
            "email": f"smoke.{secrets.token_hex(5)}@bankflow.synthetic",
            "username": (username := f"smoke_{secrets.token_hex(5)}"),
            "phone": "+91-555-0100",
            "password": (password := f"Smoke1!{secrets.token_hex(16)}"),
            "confirm_password": password,
        },
    )
    customer_token = registration["access_token"]
    assert expect(200, "/api/auth/me", token=customer_token)["role"] == "CUSTOMER"
    expect(
        401,
        "/api/auth/customer/login",
        "POST",
        {"username_or_email": username, "password": "wrong"},
    )
    login = expect(
        200,
        "/api/auth/customer/login",
        "POST",
        {"username_or_email": username, "password": password},
    )
    customer_token = login["access_token"]
    expect(200, "/api/customer/dashboard", token=customer_token)
    expect(403, "/api/bank/dashboard", token=customer_token)
    expect(403, "/api/bank/admin/users", token=customer_token)

    account = expect(
        201,
        "/api/customer/accounts",
        "POST",
        {"account_type": "SAVINGS"},
        customer_token,
    )
    account_id = account["id"]
    cases = {
        "cheque": {
            "service_type": "CHEQUE_BOOK",
            "account_id": account_id,
            "priority": "MEDIUM",
            "payload": {
                "account_id": account_id,
                "cheque_leaves": 50,
                "delivery_preference": "Standard Postal",
            },
        },
        "card": {
            "service_type": "DEBIT_CARD_REPLACEMENT",
            "account_id": account_id,
            "priority": "HIGH",
            "payload": {
                "account_id": account_id,
                "replacement_reason": "Lost Card (simulation only)",
            },
        },
        "address": {
            "service_type": "ADDRESS_UPDATE",
            "account_id": account_id,
            "priority": "MEDIUM",
            "payload": {
                "account_id": account_id,
                "new_synthetic_address": "123 Synthetic Lane",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560001",
                "reason_for_update": "Synthetic relocation",
            },
        },
        "application": {
            "service_type": "ACCOUNT_APPLICATION",
            "priority": "MEDIUM",
            "payload": {
                "applicant_name": "Synthetic Smoke Customer",
                "email": "applicant@bankflow.synthetic",
                "phone": "+91-555-0100",
                "requested_account_type": "SAVINGS",
                "branch_preference": "Bengaluru",
            },
        },
    }
    ids = {
        name: expect(201, "/api/customer/requests", "POST", payload, customer_token)[
            "request_id"
        ]
        for name, payload in cases.items()
    }

    staff_tokens = {}
    for role, staff_username, code in (
        ("EMPLOYEE", "demo_employee", "EMP-DEMO-001"),
        ("SUPERVISOR", "demo_supervisor", "EMP-DEMO-002"),
        ("ADMIN", "demo_admin", "EMP-DEMO-003"),
    ):
        staff = expect(
            200,
            "/api/auth/bank/login",
            "POST",
            {
                "employee_id_or_username": code,
                "password": config[f"DEMO_{role}_PASSWORD"],
            },
        )
        assert staff["username"] == staff_username
        staff_tokens[role] = staff["access_token"]
        expect(200, "/api/bank/dashboard", token=staff["access_token"])
    expect(403, "/api/bank/admin/users", token=staff_tokens["EMPLOYEE"])
    expect(200, "/api/bank/admin/users", token=staff_tokens["ADMIN"])
    branches = expect(200, "/api/federation/branches", token=staff_tokens["EMPLOYEE"])
    assert {branch["branch_id"] for branch in branches} == {
        "BLR001",
        "CHE001",
        "HYD001",
    }
    exchange = expect(
        403,
        "/api/federation/exchange",
        "POST",
        {
            "source_branch_id": "BLR001",
            "destination_branch_id": "CHE001",
            "requested_scope": "ACCOUNT_STATUS_CONFIRMATION",
            "correlation_id": f"SMOKE-{secrets.token_hex(8)}",
            "query_params": {"synthetic_account_number": "ACC-CHE001-1001"},
        },
        staff_tokens["EMPLOYEE"],
    )
    exchange = expect(
        200,
        "/api/bank/visualizer/live/BLR001",
        "POST",
        {"action": "federation", "mode": "VALID"},
        staff_tokens["SUPERVISOR"],
    )
    assert exchange["exchange"]["confirmed"], exchange
    expect(200, "/api/bank/visualizer/replay-manifest", token=staff_tokens["EMPLOYEE"])
    expect(200, "/api/bank/recovery/dashboard", token=staff_tokens["EMPLOYEE"])
    subprocess.run(
        ["node", str(ROOT / "scripts/ws_probe.mjs")],
        input=json.dumps(
            {
                "mode": mode,
                "port": config["FRONTEND_HOST_PORT"],
                "token": staff_tokens["EMPLOYEE"],
            }
        ),
        env=dict(os.environ, NODE_EXTRA_CA_CERTS=str(ROOT / ".phase11/ca.pem")),
        text=True,
        check=True,
    )

    deadline = time.monotonic() + 35
    statuses = {}
    while time.monotonic() < deadline:
        statuses = {
            name: expect(
                200, f"/api/customer/requests/{request_id}", token=customer_token
            )["request_status"]
            for name, request_id in ids.items()
        }
        if all(
            status not in ("NEW", "CLASSIFIED", "QUEUED", "VERIFIED", "IN_SERVICE")
            for status in statuses.values()
        ):
            break
        time.sleep(1)
    print("Workflow statuses:", statuses)
    assert statuses["cheque"] == "COMPLETED"
    assert statuses["address"] == "COMPLETED"
    assert statuses["card"] == "HUMAN_REVIEW"
    assert statuses["application"] == "HUMAN_REVIEW"

    expect(
        200,
        f"/api/bank/requests/{ids['card']}/review",
        "POST",
        {
            "decision": "ESCALATED",
            "internal_note": "Synthetic supervisor escalation for verification",
        },
        staff_tokens["EMPLOYEE"],
    )
    expect(
        200,
        f"/api/bank/requests/{ids['card']}/review",
        "POST",
        {
            "decision": "ADDITIONAL_INFORMATION_REQUIRED",
            "internal_note": "Please confirm the replacement reason",
        },
        staff_tokens["SUPERVISOR"],
    )
    expect(
        200,
        f"/api/customer/requests/{ids['card']}/correction",
        "PUT",
        {
            "payload": {"account_id": account_id, "replacement_reason": "Damaged Card"},
            "correction_notes": "Synthetic replacement reason corrected",
        },
        customer_token,
    )
    expect(
        200,
        f"/api/bank/requests/{ids['application']}/review",
        "POST",
        {
            "decision": "REVIEW_COMPLETED",
            "internal_note": "Synthetic pre-screening approved",
        },
        staff_tokens["SUPERVISOR"],
    )
    for _ in range(60):
        if (
            expect(200, f"/api/customer/requests/{ids['card']}", token=customer_token)[
                "request_status"
            ]
            == "HUMAN_REVIEW"
        ):
            break
        time.sleep(0.25)
    else:
        raise AssertionError("Corrected high-risk case lost its human gate")
    approval = {
        "decision": "REVIEW_COMPLETED",
        "internal_note": "Synthetic corrected version reviewed",
    }
    expect(
        403,
        f"/api/bank/requests/{ids['card']}/review",
        "POST",
        approval,
        staff_tokens["EMPLOYEE"],
    )
    expect(
        200,
        f"/api/bank/requests/{ids['card']}/review",
        "POST",
        approval,
        staff_tokens["SUPERVISOR"],
    )
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if all(
            expect(200, f"/api/customer/requests/{ids[name]}", token=customer_token)[
                "request_status"
            ]
            == "COMPLETED"
            for name in ("card", "application")
        ):
            break
        time.sleep(1)
    else:
        raise AssertionError("Reviewed requests did not complete")
    assert expect(200, "/api/customer/notifications", token=customer_token)["items"]

    expect(200, "/health/database")
    assert "<html" in expect(200, "/bank/dashboard").lower()
    subprocess.run(
        ["docker", "compose", "restart", "backend", "agent-worker"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    for _ in range(30):
        try:
            if call("/health/database")[0] == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        raise AssertionError("Backend did not recover after restart")

    relogin = expect(
        200,
        "/api/auth/customer/login",
        "POST",
        {"username_or_email": username, "password": password},
    )
    token = relogin["access_token"]
    assert account_id in {
        item["id"] for item in expect(200, "/api/customer/accounts", token=token)
    }
    assert set(ids.values()).issubset(
        {
            item["request_id"]
            for item in expect(200, "/api/customer/requests?limit=20", token=token)[
                "items"
            ]
        }
    )
    expect(200, "/api/auth/logout", "POST", token=token)
    expect(401, "/api/auth/me", token=token)
    subprocess.run(
        ["docker", "compose", "restart", "backend"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    for _ in range(30):
        try:
            if (
                call("/health/database")[0] == 200
                and call("/api/auth/me", token=token)[0] == 401
            ):
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        raise AssertionError("Backend did not recover with logout revocation intact")
    print(
        "PASS: registration, login, roles, four workflows, federation, visualizer, restart persistence, logout, and Nginx routing"
    )


if __name__ == "__main__":
    main()
