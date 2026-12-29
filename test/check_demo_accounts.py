"""Check the documented demo accounts in a running, local Compose stack."""

from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
ROLES = {
    "Employee": ("employee", True),
    "Inactive employee": ("employee", False),
    "Group manager": ("group_manager", True),
    "Organisation administrator": ("org_admin", True),
    "Security reviewer": ("security_reviewer", True),
    "User administrator": ("user_admin", True),
}


def documented_accounts():
    guide = (ROOT / "docs/demo-accounts/README.md").read_text(encoding="utf-8")
    accounts = []
    workspace = ""
    for line in guide.splitlines():
        if line.startswith("## "):
            workspace = line[3:]
        row = re.match(r"^\| `([^\s`]+\.test)` \| ([^|]+) \|", line)
        if row is not None:
            email, label = row.groups()
            role, active = ROLES[label]
            accounts.append((email, workspace, role, active))
    if not accounts:
        raise RuntimeError("The demo account guide contains no account rows.")
    return accounts


def check_accounts():
    script = f"""
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_engine
from app.models.organisation import Organisation
from app.models.user import User
from app.services.auth import verify_password

expected_accounts = {documented_accounts()!r}
errors = []
with Session(get_engine()) as db:
    for email, workspace, role, active in expected_accounts:
        row = db.execute(
            select(User, Organisation.name).join(Organisation).where(User.email == email)
        ).one_or_none()
        if row is None:
            errors.append(f"{{email}} is missing its documented sign-in address")
            continue
        user, organisation_name = row
        if (user.username, organisation_name, user.role, user.is_active) != (
            email.split("@", 1)[0], workspace, role, active
        ):
            errors.append(f"{{email}} has a different username, workspace, role or activation status")
        if not verify_password("password", user.password_hash):
            errors.append(f"{{email}} uses a different password from the demo guide")

if errors:
    raise SystemExit("\\n".join(errors))
print(f"Verified {{len(expected_accounts)}} demo accounts, their roles, activation status and fixture password.")
"""
    subprocess.run(
        ["docker", "compose", "exec", "-T", "backend", "python", "-"],
        cwd=ROOT, input=script, text=True, check=True,
    )


if __name__ == "__main__":
    check_accounts()
