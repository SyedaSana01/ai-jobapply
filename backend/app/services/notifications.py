"""Notification persistence and optional SMTP email delivery."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Notification, NotificationPreference


def send_email_if_configured(to_address: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not (settings.smtp_host and settings.smtp_user and settings.smtp_password and to_address):
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from or settings.smtp_user
        msg["To"] = to_address
        msg.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    category: str = "info",
    meta: dict[str, Any] | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        meta=meta or {},
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()
    if prefs and prefs.email_address:
        should_email = (
            (category == "success" and prefs.on_apply_success)
            or (category == "failure" and prefs.on_apply_failure)
            or (category == "interview" and prefs.on_interview)
            or (category == "shortlisted" and prefs.on_shortlisted)
            or (category == "manual_action" and prefs.on_manual_action)
            or (category == "summary" and prefs.daily_summary_email)
        )
        if should_email:
            send_email_if_configured(prefs.email_address, f"[AI JobApply] {title}", message)
    return notif
