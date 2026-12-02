from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin, require_reviewer
from app.core.config import settings
from app.database.session import get_db
from app.models import AppSetting, NotificationTemplate, User, ValidationRule
from app.schemas import NotificationSettingsUpdate, ValidationRuleUpdate

router = APIRouter(prefix="/api/settings", tags=["Settings"])

SETTING_KEYS = {
    "support_email": "Support email address",
    "frontend_url": "Frontend base URL used in email links",
}


@router.get("/validation-rules")
def list_validation_rules(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    rules = db.execute(select(ValidationRule).order_by(ValidationRule.category, ValidationRule.rule_name)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "rule_name": r.rule_name,
                "description": r.description,
                "category": r.category,
                "severity": r.severity,
                "is_enabled": r.is_enabled,
                "configuration": r.configuration or {},
            }
            for r in rules
        ]
    }


@router.put("/validation-rules/{rule_name}")
def update_validation_rule(
    rule_name: str,
    payload: ValidationRuleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    rule = db.execute(select(ValidationRule).where(ValidationRule.rule_name == rule_name)).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Validation rule not found")
    if payload.is_enabled is not None:
        rule.is_enabled = payload.is_enabled
    if payload.severity is not None:
        rule.severity = payload.severity.upper()
    if payload.configuration is not None:
        rule.configuration = payload.configuration
    db.commit()
    return {"detail": "Rule updated", "rule_name": rule.rule_name, "is_enabled": rule.is_enabled}


@router.get("/notification")
def notification_settings(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    stored = {
        row.key: row.value
        for row in db.execute(select(AppSetting).where(AppSetting.key.in_(SETTING_KEYS))).scalars().all()
    }
    templates = db.execute(select(NotificationTemplate)).scalars().all()
    return {
        "email_provider": settings.email_provider,
        "email_from": settings.email_from,
        "support_email": stored.get("support_email", settings.support_email),
        "frontend_url": stored.get("frontend_url", settings.frontend_url),
        "resend_configured": bool(settings.resend_api_key),
        "brevo_configured": bool(settings.brevo_api_key),
        "smtp_configured": bool(settings.smtp_host),
        "dev_mode": settings.email_provider == "dev",
        "templates": [
            {
                "notification_type": t.notification_type,
                "subject_template": t.subject_template,
                "is_active": t.is_active,
            }
            for t in templates
        ],
    }


@router.put("/notification")
def update_notification_settings(
    payload: NotificationSettingsUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    updates = {
        "support_email": str(payload.support_email) if payload.support_email else None,
        "frontend_url": payload.frontend_url,
    }
    for key, value in updates.items():
        if value is None:
            continue
        row = db.get(AppSetting, key)
        if row:
            row.value = value
        else:
            db.add(AppSetting(key=key, value=value))
    db.commit()
    return {"detail": "Notification settings updated"}
