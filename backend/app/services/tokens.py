"""Vendor tracking token issuance and validation."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_token, new_tracking_token, utcnow
from app.models import ApplicationAccessToken


def issue_tracking_token(db: Session, submission_id: str) -> str:
    raw = new_tracking_token()
    db.add(
        ApplicationAccessToken(
            submission_id=submission_id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(hours=settings.tracking_token_ttl_hours),
        )
    )
    db.flush()
    return raw


def validate_tracking_token(db: Session, submission_id: str, raw_token: str | None) -> bool:
    if not raw_token:
        return False
    token_hash = hash_token(raw_token)
    stmt = select(ApplicationAccessToken).where(
        ApplicationAccessToken.submission_id == submission_id,
        ApplicationAccessToken.token_hash == token_hash,
    )
    record = db.execute(stmt).scalar_one_or_none()
    if not record:
        return False
    if record.revoked_at is not None:
        return False
    expires = record.expires_at
    if expires.tzinfo is None:
        from datetime import timezone

        expires = expires.replace(tzinfo=timezone.utc)
    return expires > utcnow()


def tracking_url(application_id: str, raw_token: str) -> str:
    return f"{settings.frontend_url}/track/{application_id}?token={raw_token}"
