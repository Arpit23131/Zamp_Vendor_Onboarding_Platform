from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin, require_reviewer
from app.core import constants as C
from app.core.config import settings
from app.database.session import get_db
from app.models import EmailNotification, NotificationTemplate, Submission, User, Vendor
from app.schemas import SendNotificationRequest
from app.services.email.service import EmailService
from app.services.serializers import notification_public
from app.services.tokens import issue_tracking_token, tracking_url

router = APIRouter(prefix="/api", tags=["Notifications"])


@router.get("/submissions/{submission_id}/notifications")
def submission_notifications(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    rows = db.execute(
        select(EmailNotification)
        .where(EmailNotification.submission_id == submission_id)
        .order_by(EmailNotification.created_at.desc())
    ).scalars().all()
    return {"items": [notification_public(n) for n in rows], "total": len(rows)}


@router.get("/notifications")
def all_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    notification_type: str | None = Query(None),
):
    stmt = select(EmailNotification).order_by(EmailNotification.created_at.desc())
    count_stmt = select(func.count(EmailNotification.id))
    if status_filter:
        stmt = stmt.where(EmailNotification.delivery_status == status_filter.upper())
        count_stmt = count_stmt.where(EmailNotification.delivery_status == status_filter.upper())
    if notification_type:
        stmt = stmt.where(EmailNotification.notification_type == notification_type)
        count_stmt = count_stmt.where(EmailNotification.notification_type == notification_type)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    submission_ids = {r.submission_id for r in rows}
    lookup = {}
    if submission_ids:
        for sid, app_id in db.execute(
            select(Submission.id, Submission.application_id).where(Submission.id.in_(submission_ids))
        ).all():
            lookup[sid] = app_id

    items = []
    for row in rows:
        payload = notification_public(row)
        payload["application_id"] = lookup.get(row.submission_id)
        items.append(payload)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/submissions/{submission_id}/send-notification")
def send_notification(
    submission_id: str,
    payload: SendNotificationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    if payload.notification_type not in C.NOTIFICATION_TYPES:
        raise HTTPException(status_code=400, detail="Unknown notification type")
    vendor = db.get(Vendor, submission.vendor_id)

    record = EmailService.notify(
        db,
        submission,
        vendor,
        payload.notification_type,
        event_key=f"manual-send:{payload.notification_type}:{submission.submission_version}:{user.id}",
        message=payload.message,
    )
    return notification_public(record) if record else {"detail": "Notification suppressed (already sent)"}


@router.post("/notifications/retry")
def retry_notifications(db: Session = Depends(get_db), user: User = Depends(require_admin)):
    count = EmailService.retry_failed(db)
    return {"retried_and_delivered": count}


@router.get("/notifications/{notification_id}/preview")
def preview_notification(
    notification_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    record = db.get(EmailNotification, notification_id)
    if not record:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {
        "subject": record.subject,
        "html": record.html_body or "",
        "recipient_email": record.recipient_email,
        "delivery_status": record.delivery_status,
    }


@router.get("/notifications/templates")
def list_templates(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    rows = db.execute(select(NotificationTemplate).order_by(NotificationTemplate.notification_type)).scalars().all()
    return {
        "items": [
            {
                "id": t.id,
                "notification_type": t.notification_type,
                "subject_template": t.subject_template,
                "html_template": t.html_template,
                "is_active": t.is_active,
            }
            for t in rows
        ],
        "provider": {
            "email_provider": settings.email_provider,
            "email_from": settings.email_from,
            "support_email": settings.support_email,
            "resend_configured": bool(settings.resend_api_key),
            "brevo_configured": bool(settings.brevo_api_key),
            "smtp_configured": bool(settings.smtp_host),
        },
    }


@router.put("/notifications/templates/{notification_type}")
def update_template(
    notification_type: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    template = db.execute(
        select(NotificationTemplate).where(NotificationTemplate.notification_type == notification_type)
    ).scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    if "subject_template" in payload:
        template.subject_template = payload["subject_template"]
    if "html_template" in payload:
        template.html_template = payload["html_template"]
    if "is_active" in payload:
        template.is_active = bool(payload["is_active"])
    db.commit()
    return {"detail": "Template updated"}
