"""Explicit, idempotent provisioning of synthetic local demonstration identities."""

import logging
import os

from app.auth.security import hash_password, validate_password_strength
from app.config import settings
from app.database import SessionLocal
from app.models.customer import Customer
from app.models.employee import Employee
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

DEMO_USERS = (
    ("customer", UserRole.CUSTOMER, "demo_customer", "demo.customer@bankflow.synthetic", "CUST-DEMO-001"),
    ("employee", UserRole.BANK_EMPLOYEE, "demo_employee", "demo.employee@bankflow.synthetic", "EMP-DEMO-001"),
    ("supervisor", UserRole.SUPERVISOR, "demo_supervisor", "demo.supervisor@bankflow.synthetic", "EMP-DEMO-002"),
    ("admin", UserRole.ADMINISTRATOR, "demo_admin", "demo.admin@bankflow.synthetic", "EMP-DEMO-003"),
)


def seed_demo() -> None:
    if settings.ENVIRONMENT.lower() == "production":
        raise RuntimeError("Demo provisioning is disabled in production")

    passwords = {role: os.getenv(f"DEMO_{role.upper()}_PASSWORD", "") for role, *_ in DEMO_USERS}
    for role, password in passwords.items():
        valid, reason = validate_password_strength(password)
        if not valid:
            raise RuntimeError(f"DEMO_{role.upper()}_PASSWORD must be set to a strong local password: {reason}")

    with SessionLocal() as db:
        for role_name, role, username, email, code in DEMO_USERS:
            existing = db.query(User).filter((User.username == username) | (User.email == email)).first()
            if existing:
                if existing.username != username or existing.email != email or existing.role != role:
                    raise RuntimeError(f"Demo identity collision for {username}; no existing account was changed")
                profile = existing.customer if role == UserRole.CUSTOMER else existing.employee
                if profile is None or (profile.customer_code if role == UserRole.CUSTOMER else profile.employee_code) != code:
                    raise RuntimeError(f"Demo profile mismatch for {username}; no existing account was changed")
                logger.info("Preserved existing %s identity %s", role_name, username)
                continue

            if role == UserRole.CUSTOMER:
                code_owner = db.query(Customer).filter(Customer.customer_code == code).first()
            else:
                code_owner = db.query(Employee).filter(Employee.employee_code == code).first()
            if code_owner:
                raise RuntimeError(f"Demo profile code collision for {code}; no existing account was changed")

            user = User(
                username=username,
                email=email,
                password_hash=hash_password(passwords[role_name]),
                role=role,
                is_active=True,
            )
            db.add(user)
            db.flush()
            if role == UserRole.CUSTOMER:
                db.add(Customer(user_id=user.id, customer_code=code, full_name="Synthetic Demo Customer", email=email, branch_id="BLR001"))
            else:
                db.add(Employee(user_id=user.id, employee_code=code, full_name=f"Synthetic Demo {role_name.title()}", department="Synthetic Operations", designation=role_name.title(), branch_id="BLR001"))
            db.commit()
            logger.info("Created %s identity %s", role_name, username)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_demo()
