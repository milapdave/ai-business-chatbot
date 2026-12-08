"""Owner alerts (admin panel bell + optional email) and customer confirmation emails."""

import logging
import smtplib
import threading
from email.message import EmailMessage

from sqlalchemy.orm import Session

from .business import get_business
from .config import get_settings
from .models import Notification

log = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str) -> None:
    """Send in a background thread so the chat never waits on the mail server."""
    s = get_settings()
    if not to:
        return
    if not s.smtp_host:
        log.info("email skipped (SMTP not configured) to=%s subject=%s", to, subject)
        return

    def _send():
        msg = EmailMessage()
        msg["From"] = s.smtp_from or s.smtp_user
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
                if s.smtp_starttls:
                    smtp.starttls()
                if s.smtp_user:
                    smtp.login(s.smtp_user, s.smtp_password)
                smtp.send_message(msg)
            log.info("email sent to=%s subject=%s", to, subject)
        except Exception:  # noqa: BLE001
            log.exception("email failed to=%s", to)

    threading.Thread(target=_send, daemon=True).start()


def notify_owner(db: Session, kind: str, title: str, body: str = "", link: str = "") -> Notification:
    """Record an alert for the admin panel and email the owner if an alert address is set."""
    n = Notification(kind=kind, title=title, body=body, link=link)
    db.add(n)
    db.commit()
    biz = get_business(db)
    if biz.get("notify_email"):
        send_email(biz["notify_email"], f"[{biz['business_name']}] {title}", f"{title}\n\n{body}\n\nOpen the admin panel to see details.")
    return n


def email_customer(db: Session, to: str, subject: str, body: str) -> None:
    biz = get_business(db)
    footer = f"\n\n{biz['business_name']}\n{biz['address']}\n{biz['phone']}".rstrip()
    send_email(to, f"{biz['business_name']}: {subject}", body + footer)
