"""Local desktop launcher. Uses only the Python standard library."""

import http.client
import json
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import time
import webbrowser

import setup_local
import secure_config
from setup_local import ROOT, ENV_FILE


def free(port, owned):
    for family, host in [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]:
        if family == socket.AF_INET and owned == f"127.0.0.1:{port}":
            continue
        if family == socket.AF_INET6 and not socket.has_ipv6:
            continue
        try:
            with socket.socket(family) as sock:
                sock.bind((host, port))
        except OSError as exc:
            import errno

            if family == socket.AF_INET6 and exc.errno in (
                errno.EADDRNOTAVAIL,
                errno.EAFNOSUPPORT,
            ):
                continue
            return False
    return True


def choose(current, first, owned, reserved):
    from itertools import chain

    for port in chain([current], range(first, 65536)):
        if 1024 <= port <= 65535 and port not in reserved and free(port, owned):
            return port
    raise RuntimeError("No free loopback port")


def configure():
    fresh = not ENV_FILE.exists()
    if fresh and (ROOT / ".phase11/ca.pem").exists():
        raise RuntimeError("Restore the original .env for this installation.")
    setup_local.main()
    original = ENV_FILE.read_text()
    config = original
    if fresh:
        # Separate fresh copies from existing volumes, even under identical folder names.
        config += "COMPOSE_PROJECT_NAME=bankflow-" + secrets.token_hex(6) + "\n"
    values = dict(
        line.split("=", 1)
        for line in config.splitlines()
        if "=" in line and not line.startswith("#")
    )
    mode = os.environ.get(
        "BANKFLOW_BROWSER_MODE", values.get("BANKFLOW_BROWSER_MODE", "http")
    )
    if mode not in ("http", "https"):
        raise RuntimeError("Set BANKFLOW_BROWSER_MODE to http or https.")
    ports = {}
    for service, key, target, first in [
        ("frontend", "FRONTEND_HOST_PORT", 443, 3001),
        ("rabbitmq", "RABBITMQ_MANAGEMENT_HOST_PORT", 15671, 15672),
    ]:
        owned = ""
        if not fresh:
            check = subprocess.run(
                ["docker", "compose", "port", service, str(target)],
                capture_output=True,
                text=True,
            )
            if check.returncode == 0:
                owned = check.stdout.strip()
        ports[service] = choose(
            int(values.get(key, first)), first, owned, ports.values()
        )
        line = f"{key}={ports[service]}"
        config = (
            re.sub(rf"(?m)^{key}=.*$", line, config)
            if key in values
            else config + "\n" + line + "\n"
        )
        os.environ[key] = str(ports[service])
    if config != original:
        tmp = ENV_FILE.with_name(".env.tmp")
        with tmp.open("x") as out:
            tmp.chmod(0o600)
            out.write(config)
        tmp.replace(ENV_FILE)
    secure_config.setup()
    return mode, ports["frontend"]


def wait_ready(mode, port):
    context = (
        ssl.create_default_context(cafile=str(ROOT / ".phase11/ca.pem"))
        if mode == "https"
        else None
    )
    for _ in range(60):
        conn = (
            http.client.HTTPSConnection("127.0.0.1", port, context=context, timeout=3)
            if context
            else http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        )
        try:
            conn.request("GET", "/health/database")
            response = conn.getresponse()
            if response.status == 200 and json.load(response).get("reachable") is True:
                return
        except (OSError, ValueError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(1)
    raise RuntimeError("Portal health check failed. Check docker compose ps -a.")


def main():
    os.chdir(ROOT)
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or later is required.")
    endpoint = (
        None if os.getenv("DOCKER_CONTEXT") else os.getenv("DOCKER_HOST")
    ) or subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        text=True,
    ).strip()
    if not endpoint.startswith(("unix://", "npipe://")):
        raise RuntimeError("Select the local Docker Desktop context.")
    version = subprocess.check_output(
        ["docker", "info", "--format", "{{.ServerVersion}}"], text=True
    ).strip()
    if not version or int(version.split(".")[0]) < 28:
        raise RuntimeError(
            "Start Docker Desktop with Engine 28 or later for loopback publishing."
        )
    subprocess.run(["docker", "compose", "version"], check=True)
    mode, port = configure()
    subprocess.run(["docker", "compose", "config", "-q"], check=True)
    subprocess.run(["docker", "compose", "up", "-d", "--build"], check=True)
    wait_ready(mode, port)
    url = f"{mode}://localhost:{port}"
    print(f"Customer  {url}\nStaff     {url}/bank/login\nStop with docker compose stop")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Startup failed. Check Docker Desktop and local configuration. {exc}")
