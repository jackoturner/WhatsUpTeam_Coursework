import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlsplit

from fastapi import HTTPException

logger = logging.getLogger(__name__)


def require_mail_configuration() -> None:
    url = urlsplit(os.environ.get("APP_PUBLIC_URL", ""))
    if (
        not os.environ.get("SMTP_HOST")
        or not os.environ.get("SMTP_FROM")
        or not url.hostname or url.username or url.query or url.fragment
        or (url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}))
    ):
        raise HTTPException(status_code=503, detail="Account email delivery is not configured.")


def send_account_link(recipient: str, token: str, purpose: str) -> bool:
    """Deliver a short-lived bearer link without exposing it to access logs."""
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = recipient
    subject, path = {
        "invite": ("Set up your WhatsUpTeam account", "/account/setup"),
        "verify_org": ("Verify your organisation application email", "/register/verify"),
        "activate_org": ("Set up your approved organisation", "/register/setup"),
        "it_reset": ("Recover your WhatsUpTeam account", "/account/setup"),
        "owner_reset": ("Recover your privileged WhatsUpTeam account", "/account/setup"),
    }[purpose]
    message["Subject"] = subject
    url = f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}{path}#{token}"
    message.set_content(f"{message['Subject']} using this single-use link:\n\n{url}\n\nIgnore this email if it was unexpected.")
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587")), timeout=5) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if username := os.environ.get("SMTP_USERNAME"):
                smtp.login(username, os.environ["SMTP_PASSWORD"])
            smtp.send_message(message)
        return True
    except (OSError, ValueError, KeyError):
        # SMTP diagnostics may contain email addresses. The operator gets a generic failure.
        logger.warning("Account email delivery failed for purpose %s", purpose)
        return False
