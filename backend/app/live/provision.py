"""Owner-only bootstrap. Grant no CONNECT across pool boundaries."""

import json
import os
from pathlib import Path
import psycopg2
from psycopg2 import sql
from app.config import settings
from app.database import BranchDatabaseManager


def provision(names):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    bootstrap = json.loads(Path(os.getenv("BANKFLOW_BOOTSTRAP_FILE", "/bootstrap.json")).read_text())
    passwords = json.loads(Path(os.getenv("BANKFLOW_ROLES_FILE", "/roles.json")).read_text())
    for name in names:
        pool = (
            "test"
            if "_test" in name
            else "main"
            if name == settings.DB_NAME
            else name[-3:] + "001"
        )
        with psycopg2.connect(
            host=settings.DB_HOST,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            dbname=name,
        ) as conn:
            with conn.cursor() as cur:
                for kid, identities in bootstrap[pool].items():
                    for sender, seed in identities.items():
                        public = (
                            Ed25519PrivateKey.from_private_bytes(bytes.fromhex(seed))
                            .public_key()
                            .public_bytes_raw()
                        )
                        cur.execute(
                            "INSERT INTO signing_public VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                            (kid, sender, public),
                        )
                database = sql.Identifier(name)
                cur.execute(
                    sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database)
                )
                cur.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
                for key in (pool, pool + "_dispatch"):
                    role = sql.Identifier("bf_" + key)
                    cur.execute(
                        "SELECT 1 FROM pg_roles WHERE rolname=%s", ("bf_" + key,)
                    )
                    if not cur.fetchone():
                        cur.execute(
                            sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(role),
                            (passwords[key],),
                        )
                    cur.execute(
                        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                            database, role
                        )
                    )
                    if key.endswith("_dispatch"):
                        commands = [
                            "GRANT SELECT, UPDATE(published,first_published,status,tls) ON outbox TO {}",
                            "GRANT SELECT, INSERT, UPDATE ON runtime_state TO {}",
                        ]
                    else:
                        commands = [
                            "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO {}",
                            "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}",
                            "GRANT DELETE ON revoked_tokens TO {}",
                            "REVOKE UPDATE ON audit_logs, agent_events, federation_events, receipts, review_records FROM {}",
                            "REVOKE INSERT, UPDATE ON alembic_version, signing_public FROM {}",
                        ]
                        if pool == "test":
                            commands += [
                                "GRANT DELETE ON ALL TABLES IN SCHEMA public TO {}"
                            ]
                    for command in commands:
                        cur.execute(sql.SQL(command).format(role))
    if settings.ENVIRONMENT == "development" and os.getenv("DEMO_ENABLED") == "true":
        from app.federation.seed import seed_all_branches
        from app.seed_demo import seed_demo

        seed_demo()
        seed_all_branches()
        for bid in ("BLR001", "CHE001", "HYD001"):
            with BranchDatabaseManager.get_session(bid) as db:
                fixtures(db, bid)
                db.commit()


def fixtures(db, bid):
    """Dedicated linked subject. Never infer attributes of a pre-existing account."""
    from app.models.user import User, UserRole
    from app.models.customer import Customer
    from app.models.account import Account
    from app.models.request import ServiceType

    for subject, verified in (("CLASSROOM-A", True), ("CLASSROOM-B", False)):
        if db.query(Customer).filter_by(identity_ref=subject).first():
            continue
        user = User(
            username=subject.lower(),
            email=subject + "@bankflow.synthetic",
            role=UserRole.CUSTOMER,
            is_active=True,
        )
        db.add(user)
        db.flush()
        cust = Customer(
            user_id=user.id,
            customer_code=subject,
            full_name="Classroom fixture",
            email=user.email,
            branch_id=bid,
            identity_ref=subject,
            kyc_ok=verified,
            eligible=[s.value for s in ServiceType] if verified else [],
        )
        db.add(cust)
        db.flush()
        db.add(
            Account(
                customer_id=cust.id,
                synthetic_account_number=subject + "-" + bid,
                account_type="SAVINGS",
                account_status="ACTIVE",
                branch_id=bid,
            )
        )
