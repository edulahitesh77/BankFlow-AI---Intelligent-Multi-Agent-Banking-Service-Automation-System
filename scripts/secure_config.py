"""Generate once on the host. Only leaf certificates are mounted in containers."""

import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / ".phase11"
GROUPS = ("intake", "assignment", "verification", "service", "supervisor", "customer")
IDS = [
    "AGT-CUST-SIM-01",
    "AGT-INTAKE-01",
    "AGT-VERIF-01",
    "AGT-SUPERVISOR-01",
    "StaffReview",
    "ServiceAgent_CHEQUE_BOOK",
    "ServiceAgent_DEBIT_CARD",
    "ServiceAgent_ADDRESS",
    "ServiceAgent_APPLICATION",
]
IDS.extend(f"RequestAgent_{i}" for i in range(1, 17))
POOLS = ("MAIN", "BLR001", "CHE001", "HYD001", "TEST")


def fresh():
    return secrets.token_hex(32)


def write(name, data):
    path = STORE / name
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".new")
    tmp.write_text(data if isinstance(data, str) else json.dumps(data))
    tmp.chmod(0o644)  # Container UIDs differ. Host parent is mode 0700.
    tmp.replace(path)


def certificates(renew):
    def ssl(*args):
        subprocess.run(
            ["openssl", *args],
            cwd=STORE,
            env=dict(os.environ, OPENSSL_CONF=str(STORE / "ca.cnf")),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    if not (STORE / "ca.pem").exists():
        write(
            "ca.cnf",
            "[req]\ndistinguished_name=dn\n[dn]\n[ca]\nbasicConstraints=critical,CA:true,pathlen:0\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n",
        )
        ssl(
            "req",
            "-new",
            "-x509",
            "-newkey",
            "rsa:3072",
            "-nodes",
            "-sha256",
            "-days",
            "1825",
            "-config",
            "ca.cnf",
            "-extensions",
            "ca",
            "-subj",
            "/CN=BankFlow local teaching CA",
            "-keyout",
            "ca.key",
            "-out",
            "ca.pem",
        )
        (STORE / "ca.key").chmod(0o600)
    for host in ("frontend", "rabbitmq", "backend", "blr001", "che001", "hyd001"):
        if (STORE / host / "cert.pem").exists() and not renew:
            continue
        names = f"DNS:{host}" + (
            ",DNS:localhost,IP:127.0.0.1" if host in ("frontend", "rabbitmq") else ""
        )
        write(
            host + "/ext",
            "basicConstraints=critical,CA:false\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\nsubjectAltName="
            + names
            + "\n",
        )
        ssl(
            "req",
            "-new",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-sha256",
            "-subj",
            "/CN=" + host,
            "-keyout",
            host + "/key.pem",
            "-out",
            host + "/req",
        )
        ssl(
            "x509",
            "-req",
            "-sha256",
            "-days",
            "180",
            "-in",
            host + "/req",
            "-CA",
            "ca.pem",
            "-CAkey",
            "ca.key",
            "-set_serial",
            str(secrets.randbits(120)),
            "-extfile",
            host + "/ext",
            "-out",
            host + "/cert.pem",
        )
        (STORE / host / "key.pem").chmod(0o644)


def setup():
    STORE.mkdir(exist_ok=True, mode=0o700)
    STORE.chmod(0o700)
    env = dict(
        line.split("=", 1)
        for line in (ROOT / ".env").read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    if shutil.which("openssl"):
        certificates("--renew" in sys.argv)
    else:
        # Only the certificate generator runs in this offline helper.
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "-v",
                f"{STORE}:/work/.phase11",
                "-v",
                f"{ROOT / 'scripts'}:/work/scripts:ro",
                "-w",
                "/work/scripts",
                "python:3.12-slim",
                "python",
                "-B",
                "-c",
                f"from secure_config import certificates; certificates({'--renew' in sys.argv})",
            ],
            check=True,
        )
    definitions = dict(
        users=[], permissions=[], vhosts=[], exchanges=[], queues=[], bindings=[]
    )

    def account(user, password, vhost, configure, write_pattern, read, admin=False):
        salt = os.urandom(4)
        hashed = base64.b64encode(
            salt + hashlib.sha256(salt + password.encode()).digest()
        ).decode()
        definitions["users"].append(
            dict(
                name=user,
                password_hash=hashed,
                hashing_algorithm="rabbit_password_hashing_sha256",
                tags=["administrator"] if admin else [],
            )
        )
        definitions["permissions"].append(
            dict(
                user=user,
                vhost=vhost,
                configure=configure,
                write=write_pattern,
                read=read,
            )
        )

    roles = {}
    bootstrap = {}
    for pool in POOLS:
        p = pool.lower()
        path = STORE / (p + ".json")
        if path.exists():
            bundle = json.loads(path.read_text())
        else:
            bundle = dict(
                db=fresh(),
                consumer=fresh(),
                dispatcher=fresh(),
                observer=fresh(),
                ctl=fresh(),
                ring=dict(identities={i: fresh() for i in IDS}, generations={}),
            )
        keys = bundle["ring"]
        history = bundle.setdefault(
            "signers", {k: keys["identities"] for k in keys["generations"]}
        )
        if not keys["generations"] or "--rotate" in sys.argv:
            kid = secrets.token_hex(8)
            keys["generations"][kid] = {g: fresh() for g in GROUPS}
            keys["active"] = kid
            keys["identities"] = {i: fresh() for i in IDS}
            history[kid] = keys["identities"]
        bootstrap[p] = history
        write(p + ".json", bundle)
        write(
            "keys-" + p + "/ring.json",
            dict(
                keys,
                identities={
                    k: v
                    for k, v in keys["identities"].items()
                    if pool == "TEST"
                    or k != "StaffReview"
                    and (pool != "MAIN" or k != "AGT-CUST-SIM-01")
                },
            ),
        )
        if pool == "MAIN":
            write(
                "keys-api/ring.json",
                dict(
                    active=keys["active"],
                    identities={
                        i: keys["identities"][i]
                        for i in ("AGT-CUST-SIM-01", "StaffReview")
                    },
                    generations={
                        k: {g: v[g] for g in ("intake", "assignment")}
                        for k, v in keys["generations"].items()
                    },
                ),
            )
        role = "bf_" + p
        roles[p] = bundle["db"]
        roles[p + "_dispatch"] = bundle.setdefault("db_dispatch", fresh())
        write(p + ".json", bundle)
        dbname = "bankflow_ai" + (
            "" if pool == "MAIN" else "_test" if pool == "TEST" else "_" + p[:3]
        )
        common = dict(
            POOL=pool,
            DB_HOST="postgres",
            DB_NAME=dbname,
            DB_USER=role,
            DB_PASSWORD=bundle["db"],
            RABBITMQ_HOST="rabbitmq",
            RABBITMQ_PORT=5671,
            RABBITMQ_VHOST=p,
        )
        definitions["vhosts"].append(dict(name=p))
        definitions["exchanges"].append(
            dict(
                name="live",
                vhost=p,
                type="direct",
                durable=True,
                auto_delete=False,
                internal=False,
                arguments={},
            )
        )
        for group in (*GROUPS, "dead"):
            definitions["queues"].append(
                dict(
                    name="live." + group,
                    vhost=p,
                    durable=True,
                    auto_delete=False,
                    arguments={},
                )
            )
            definitions["bindings"].append(
                dict(
                    vhost=p,
                    source="live",
                    destination="live." + group,
                    destination_type="queue",
                    routing_key=group,
                    arguments={},
                )
            )
        for kind in ("consumer", "dispatcher", "observer"):
            if kind == "observer" and pool != "MAIN":
                continue
            user = p + "_" + kind
            permissions = (
                ("^$", "^live$", "^$")
                if kind == "dispatcher"
                else ("^$", "^$", "^live[.].*$")
            )
            if kind == "observer":
                permissions = ("^$", "^$", "^$")
            if pool == "TEST":
                permissions = (".*", ".*", ".*")
            account(user, bundle[kind], p, *permissions)
            params = dict(common, RABBITMQ_USER=user, RABBITMQ_PASSWORD=bundle[kind])
            if kind == "dispatcher":
                params.update(
                    DB_USER=role + "_dispatch", DB_PASSWORD=roles[p + "_dispatch"]
                )
            if kind == "consumer" and pool not in ("MAIN", "TEST"):
                params.update(CONTROL_KEY=bundle["ctl"])
                params[pool[:3] + "_BRANCH_SECRET"] = env[pool[:3] + "_BRANCH_SECRET"]
            write(user + ".env", "".join(f"{k}={v}\n" for k, v in params.items()))
    account("bankflow", env["RABBITMQ_PASSWORD"], "main", ".*", ".*", ".*", True)
    write("definitions.json", definitions)
    write("roles.json", roles)
    write("bootstrap.json", bootstrap)
    write(
        "controls.env",
        "".join(
            f"{p}_CONTROL={json.loads((STORE / (p.lower() + '.json')).read_text())['ctl']}\n"
            for p in POOLS[1:4]
        ),
    )
    print(
        f"Portal {os.getenv('BANKFLOW_BROWSER_MODE', env.get('BANKFLOW_BROWSER_MODE', 'http'))}://localhost:{env['FRONTEND_HOST_PORT']}"
    )


if __name__ == "__main__":
    setup()
