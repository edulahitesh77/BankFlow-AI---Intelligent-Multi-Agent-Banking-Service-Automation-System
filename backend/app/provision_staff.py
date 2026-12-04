"""Explicit, owner-run classroom provisioning. Never called on startup."""

import argparse
from getpass import getpass
import sys

from sqlalchemy import func, or_, text

from app.auth.security import hash_password, validate_password_strength, verify_password
from app.config import settings
from app.database import SessionLocal
from app.models.audit_log import AuditLog
from app.models.employee import Employee
from app.models.user import User, UserRole
from app.services.audit_service import AuditService
from app.services.user_service import UserService

STAFF = (
    ("Moulick_staff", "Moulick", "EMP-SYN-0101"),
    ("Hitesh", "Hitesh", "EMP-SYN-0102"),
    ("roshan", "Roshan", "EMP-SYN-0103"),
)
BRANCH = "BR-MAIN-001"


def provision_one(db, name, display, code, password):
    email = f"staff.{name.lower()}@bankflow.synthetic"
    # Staff login accepts either a username or a code. Check both namespaces.
    credentials = (name.lower(), code.lower())
    matches = (
        db.query(User).outerjoin(Employee, Employee.user_id == User.id)
        .filter(or_(func.lower(User.username).in_(credentials),
                    func.lower(Employee.employee_code).in_(credentials),
                    func.lower(User.email) == email))
        .all()
    )
    if matches:
        user = matches[0]
        emp = user.employee
        if (len(matches) != 1 or user.username != name or user.email != email
                or user.role != UserRole.BANK_EMPLOYEE or not user.is_active
                or user.customer or not emp or emp.employee_code != code
                or emp.full_name != display or emp.branch_id != BRANCH
                or not db.query(AuditLog.id).filter_by(
                    user_id=user.id, entity_type="EMPLOYEE", entity_id=code,
                    action="EMPLOYEE_PROVISIONED", outcome="SUCCESS"
                ).first()):
            ids = ", ".join(f"#{u.id} ({u.role.value})" for u in matches)
            return False, f"CONFLICT {name} {code} overlaps {ids}. Left unchanged."
        status = "unchanged"
        if not verify_password(password, user.password_hash):
            user.password_hash = hash_password(password)
            AuditService.record_event(
                db, "EMPLOYEE_PASSWORD_UPDATED", user_id=user.id,
                entity_type="EMPLOYEE", entity_id=code, auto_commit=False,
            )
            status = "updated"
    else:
        user, emp = UserService.provision_bank_employee(
            db, name, email, password, code, display, branch_id=BRANCH, auto_commit=False
        )
        status = "created"

    db.flush()
    db.refresh(user)
    if user.employee != emp or not verify_password(password, user.password_hash):
        raise RuntimeError("Staff verification failed")
    return True, f"{status} {name} {code} {user.role.value} profile and hash verified"


def provision_staff(db, password):
    valid, reason = validate_password_strength(password)
    if not valid:
        raise ValueError(reason)
    # Serialize with other provisioners and registrations for the collision checks.
    db.execute(text("SET LOCAL lock_timeout = '5s'"))
    db.execute(text("LOCK TABLE users, employees IN SHARE ROW EXCLUSIVE MODE"))
    return [provision_one(db, *profile, password) for profile in STAFF]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, choices=["bankflow_ai"])
    parser.add_argument("--password-stdin", action="store_true", help="Read one line from a private pipe")
    args = parser.parse_args()
    if settings.BANKFLOW_SHARED_ROLE != "owner":
        parser.error("Run through the shared migrate service with --no-deps")
    if args.password_stdin:
        if sys.stdin.isatty():
            parser.error("Omit --password-stdin for a hidden interactive prompt")
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        if not sys.stdin.isatty():
            parser.error("A terminal or --password-stdin is required")
        password = getpass("Staff password: ")
        if password != getpass("Confirm staff password: "):
            parser.error("Passwords differ")
    valid, reason = validate_password_strength(password)
    if not valid:
        parser.error(reason)
    try:
        with SessionLocal.begin() as db:
            target = db.execute(text("SELECT current_database(), current_schema(), current_user")).one()
            if tuple(target) != (args.database, "public", "bankflow"):
                parser.error("Refusing unexpected database, schema or provisioning role")
            results = provision_staff(db, password)
    except Exception:
        sys.exit("Could not confirm provisioning. Check database health and grants before retrying.")
    for _, result in results:
        print(result)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
