"""Create private, stable local configuration without replacing an existing .env."""

from pathlib import Path
import secrets
import socket

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"


def secret() -> str:
    return secrets.token_hex(32)


def main() -> int:
    if ENV_FILE.exists():
        print("Existing .env preserved. Check LOCAL_SETUP_MAC.md before changing stored database or encryption credentials.")
        return 0

    def available(port: int) -> bool:
        with socket.socket() as listener:
            try:
                listener.bind(("0.0.0.0", port))
                return True
            except OSError:
                return False

    choices = {
        "POSTGRES_HOST_PORT": (5432, 55433),
        "BACKEND_HOST_PORT": (8000, 8001),
        "FRONTEND_HOST_PORT": (3000, 3001),
        "RABBITMQ_HOST_PORT": (5672, 5673),
        "RABBITMQ_MANAGEMENT_HOST_PORT": (15672, 15673),
    }
    ports = {}
    for name, candidates in choices.items():
        chosen = next((port for port in candidates if available(port)), None)
        if chosen is None:
            raise RuntimeError(f"No free host port for {name}; inspect active listeners and configure .env manually")
        ports[name] = chosen

    lines = [
        "# Local-only BankFlow configuration. Keep this file private and do not commit it.",
        *(f"{name}={port}" for name, port in ports.items()),
        f"DB_PASSWORD={secret()}",
        f"RABBITMQ_PASSWORD={secret()}",
        f"JWT_SECRET_KEY={secret()}",
        f"DATA_ENCRYPTION_KEY={secret()}",
        f"FEDERATION_GATEWAY_SECRET={secret()}",
        f"BLR_BRANCH_SECRET={secret()}",
        f"CHE_BRANCH_SECRET={secret()}",
        f"HYD_BRANCH_SECRET={secret()}",
        f"DEMO_CUSTOMER_PASSWORD=DemoC1!{secret()[:20]}",
        f"DEMO_EMPLOYEE_PASSWORD=DemoE1!{secret()[:20]}",
        f"DEMO_SUPERVISOR_PASSWORD=DemoS1!{secret()[:20]}",
        f"DEMO_ADMIN_PASSWORD=DemoA1!{secret()[:20]}",
        f"BRANCH_DEMO_CUSTOMER_PASSWORD=DemoB1!{secret()[:20]}",
        f"BRANCH_DEMO_EMPLOYEE_PASSWORD=DemoO1!{secret()[:20]}",
    ]
    with ENV_FILE.open("x") as output:
        output.write("\n".join(lines) + "\n")
    ENV_FILE.chmod(0o600)
    print("Created private .env with stable local secrets and optional demo credentials.")
    print("Host ports: " + ", ".join(f"{name}={port}" for name, port in ports.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
