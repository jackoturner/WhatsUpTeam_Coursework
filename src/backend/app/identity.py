import json
import os
import re
from typing import Annotated
from uuid import uuid4

from pydantic import AfterValidator, Field

DOMAIN = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
    re.ASCII,
)
LOCAL_ATOM = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+", re.ASCII)


def normalise_email(value: str) -> str:
    email = value.strip().lower()
    local, separator, domain = email.partition("@")
    if (
        len(email) > 254 or not separator or len(local) > 64
        or not all(LOCAL_ATOM.fullmatch(atom) for atom in local.split("."))
        or DOMAIN.fullmatch(domain) is None
    ):
        raise ValueError("Enter a valid email address.")
    return email


AccountEmail = Annotated[str, Field(max_length=254), AfterValidator(normalise_email)]


def workspace_domains() -> dict[int, str]:
    """Return the operator-assigned domain for each participating workspace."""
    configured = json.loads(os.environ.get("EXTERNAL_ORGANISATION_DOMAINS") or "{}")
    if not isinstance(configured, dict):
        raise ValueError("EXTERNAL_ORGANISATION_DOMAINS must be a JSON object.")
    result: dict[int, str] = {}
    for domain, organisation_id in configured.items():
        if DOMAIN.fullmatch(domain) is None or type(organisation_id) is not int or organisation_id < 1 or organisation_id in result:
            raise ValueError("Configure one lowercase DNS domain per organisation ID.")
        result[organisation_id] = domain
    return result


def email_available_to_workspace(email: str, organisation_id: int | None) -> bool:
    domain = email.rsplit("@", 1)[1]
    return all(
        domain != managed_domain or owner_id == organisation_id
        for owner_id, managed_domain in workspace_domains().items()
    )


def account_handle(email: str) -> str:
    prefix = re.sub(r"[^a-z0-9._-]", "-", email.split("@", 1)[0]).strip("-._")[:15] or "account"
    return f"{prefix}-{uuid4().hex[:16]}"
