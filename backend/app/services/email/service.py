"""Email delivery service with pluggable providers.

Providers:
  dev    -> emails are rendered and captured locally (storage/outbox) - safe default
  resend -> Resend HTTP API
  brevo  -> Brevo (Sendinblue) HTTP API
  smtp   -> any SMTP server

Failures never raise into the caller: they are recorded on the notification row and
can be retried with ``retry_failed``.
"""
from __future__ import annotations

import json
import logging
import re
import smtplib
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.config import settings
from app.models import EmailNotification, Submission, Vendor
from app.services.email.templates import build_notification, layout, render_template
from app.services.storage.backend import get_storage
from app.services.tokens import issue_tracking_token, tracking_url

logger = logging.getLogger(__name__)


def _runtime_support_email(db: Session) -> str:
    from app.models import AppSetting

    row = db.get(AppSetting, "support_email")
    return (row.value if row and row.value else settings.support_email) or settings.support_email


def _active_template(db: Session, notification_type: str):
    from app.models import NotificationTemplate

    template = db.execute(
        select(NotificationTemplate).where(NotificationTemplate.notification_type == notification_type)
    ).scalar_one_or_none()
    if template and template.is_active and template.html_template:
        return template
    return None


class DeliveryResult:
    def __init__(self, ok: bool, provider: str, message_id: str | None = None, error: str | None = None):
        self.ok = ok
        self.provider = provider
        self.message_id = message_id
        self.error = error


def _send_dev(to: str, subject: str, html: str) -> DeliveryResult:
    message_id = f"dev-{uuid.uuid4().hex[:16]}"
    try:
        storage = get_storage()
        key = f"outbox/{datetime.now(timezone.utc).strftime('%Y%m%d')}/{message_id}.json"
        storage.save(
            key,
            json.dumps(
                {"to": to, "from": settings.email_from, "subject": subject, "html": html},
                indent=2,
            ).encode("utf-8"),
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("dev outbox write failed: %s", exc)
    logger.info("[dev-email] to=%s subject=%s", to, subject)
    return DeliveryResult(True, "dev", message_id)


def _send_resend(to: str, subject: str, html: str) -> DeliveryResult:
    if not settings.resend_api_key:
        return DeliveryResult(False, "resend", error="RESEND_API_KEY is not configured")
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.email_from,
                "to": [to],
                "subject": subject,
                "html": html,
            },
            timeout=20.0,
        )
        if response.status_code >= 400:
            return DeliveryResult(False, "resend", error=f"{response.status_code}: {response.text[:400]}")
        return DeliveryResult(True, "resend", response.json().get("id"))
    except Exception as exc:
        return DeliveryResult(False, "resend", error=str(exc))


def _send_smtp(to: str, subject: str, html: str) -> DeliveryResult:
    if not settings.smtp_host:
        return DeliveryResult(False, "smtp", error="SMTP_HOST is not configured")
    try:
        message = EmailMessage()
        message["From"] = settings.email_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content("This email requires an HTML capable client.")
        message.add_alternative(html, subtype="html")

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=25) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
        return DeliveryResult(True, "smtp", f"smtp-{uuid.uuid4().hex[:12]}")
    except Exception as exc:
        return DeliveryResult(False, "smtp", error=str(exc))


def _sender_identity() -> dict:
    """Split ``Name <email>`` into Brevo's sender object."""
    raw = (settings.email_from or "").strip()
    match = re.match(r"^(.*?)<([^>]+)>\s*$", raw)
    if match:
        name = match.group(1).strip().strip('"') or "VendorAboard"
        return {"name": name, "email": match.group(2).strip()}
    return {"name": "VendorAboard", "email": raw}


def _send_brevo(to: str, subject: str, html: str) -> DeliveryResult:
    if not settings.brevo_api_key:
        return DeliveryResult(False, "brevo", error="BREVO_API_KEY is not configured")
    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={
                "api-key": settings.brevo_api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "sender": _sender_identity(),
                "to": [{"email": to}],
                "subject": subject,
                "htmlContent": html,
            },
            timeout=25.0,
        )
        if response.status_code >= 400:
            return DeliveryResult(False, "brevo", error=f"{response.status_code}: {response.text[:400]}")
        return DeliveryResult(True, "brevo", response.json().get("messageId"))
    except Exception as exc:
        return DeliveryResult(False, "brevo", error=str(exc))


def deliver(to: str, subject: str, html: str) -> DeliveryResult:
    provider = settings.email_provider
    if provider == "resend":
        return _send_resend(to, subject, html)
    if provider == "brevo":
        return _send_brevo(to, subject, html)
    if provider == "smtp":
        return _send_smtp(to, subject, html)
    return _send_dev(to, subject, html)


class EmailService:
    @staticmethod
    def notify(
        db: Session,
        submission: Submission,
        vendor: Vendor,
        notification_type: str,
        *,
        event_key: str | None = None,
        message: str | None = None,
        reason: str | None = None,
        commit: bool = True,
    ) -> EmailNotification | None:
        """Create + deliver a notification. Never raises on delivery failure."""
        event_key = event_key or f"{notification_type}:{submission.submission_version}:{submission.status}"

        existing = None
        if event_key:
            existing = db.execute(
                select(EmailNotification).where(
                    EmailNotification.submission_id == submission.id,
                    EmailNotification.event_key == event_key,
                )
            ).scalar_one_or_none()
            if existing and existing.delivery_status in {"SENT", "DELIVERED"}:
                return existing

        missing_docs = [C.DOCUMENT_LABELS.get(d, d) for d in (submission.missing_documents or [])]
        missing_fields = list(submission.missing_fields or [])

        raw_token = issue_tracking_token(db, submission.id)
        support_email = _runtime_support_email(db)
        link = tracking_url(submission.application_id, raw_token)
        subject, html = build_notification(
            notification_type,
            company_name=vendor.company_name,
            application_id=submission.application_id,
            tracking_url=link,
            support_email=support_email,
            status=submission.status,
            missing_documents=missing_docs,
            missing_fields=missing_fields,
            reason=reason or submission.decision_summary,
            message=message,
        )

        template = _active_template(db, notification_type)
        if template:
            context = {
                "company_name": vendor.company_name,
                "application_id": submission.application_id,
                "status": submission.status,
                "tracking_url": link,
                "support_email": support_email,
                "missing_documents": ", ".join(missing_docs) or "None",
                "missing_fields": ", ".join(missing_fields) or "None",
                "reason": reason or submission.decision_summary or "",
                "message": message or "",
                "next_action": submission.decision_summary or "",
            }
            try:
                subject = render_template(template.subject_template, context)
                body = render_template(template.html_template, context)
                html = layout(subject.replace("VendorAboard - ", ""), body)
            except Exception as exc:  # noqa: BLE001 - bad template must not break sending
                logger.warning("template render failed for %s: %s", notification_type, exc)

        if existing:
            record = existing
            record.subject = subject
            record.html_body = html
            record.recipient_email = vendor.email
            record.delivery_status = "PENDING"
            record.error_message = None
        else:
            record = EmailNotification(
                submission_id=submission.id,
                recipient_email=vendor.email,
                subject=subject,
                notification_type=notification_type,
                html_body=html,
                delivery_status="PENDING",
                provider=settings.email_provider,
                event_key=event_key,
            )
            db.add(record)
        db.flush()

        result = deliver(vendor.email, subject, html)
        record.attempts = (record.attempts or 0) + 1
        record.provider = result.provider
        record.provider_message_id = result.message_id
        if result.ok:
            record.delivery_status = "SENT"
            record.sent_at = datetime.now(timezone.utc)
            record.error_message = None
        else:
            record.delivery_status = "FAILED"
            record.error_message = result.error
            logger.warning("email delivery failed for %s: %s", vendor.email, result.error)

        if commit:
            db.commit()
        return record

    @staticmethod
    def retry_failed(db: Session) -> int:
        failed = db.execute(
            select(EmailNotification).where(EmailNotification.delivery_status == "FAILED")
        ).scalars().all()
        count = 0
        for record in failed:
            result = deliver(record.recipient_email, record.subject, record.html_body or "")
            record.attempts = (record.attempts or 0) + 1
            record.provider = result.provider
            if result.ok:
                record.delivery_status = "SENT"
                record.sent_at = datetime.now(timezone.utc)
                record.provider_message_id = result.message_id
                record.error_message = None
                count += 1
            else:
                record.error_message = result.error
        db.commit()
        return count
