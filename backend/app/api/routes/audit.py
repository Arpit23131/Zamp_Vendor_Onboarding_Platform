from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_reviewer
from app.database.session import get_db
from app.models import AuditLog, Document, Submission, User
from app.services.serializers import audit_public

router = APIRouter(prefix="/api", tags=["Audit"])


@router.get("/submissions/{submission_id}/audit-logs")
def submission_audit_logs(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    logs = db.execute(
        select(AuditLog)
        .where(AuditLog.submission_id == submission_id)
        .order_by(AuditLog.created_at.asc())
    ).scalars().all()
    return {"items": [audit_public(log) for log in logs], "total": len(logs)}


@router.get("/audit-logs")
def global_audit_logs(
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    event_type: str | None = Query(None),
    actor_type: str | None = Query(None),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    count_stmt = select(func.count(AuditLog.id))
    if event_type:
        stmt = stmt.where(AuditLog.event_type == event_type)
        count_stmt = count_stmt.where(AuditLog.event_type == event_type)
    if actor_type:
        stmt = stmt.where(AuditLog.actor_type == actor_type.upper())
        count_stmt = count_stmt.where(AuditLog.actor_type == actor_type.upper())

    total = db.execute(count_stmt).scalar_one()
    logs = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    application_ids = {}
    submission_ids = {log.submission_id for log in logs if log.submission_id}
    if submission_ids:
        rows = db.execute(
            select(Submission.id, Submission.application_id).where(Submission.id.in_(submission_ids))
        ).all()
        application_ids = {row[0]: row[1] for row in rows}

    items = []
    for log in logs:
        payload = audit_public(log)
        payload["application_id"] = application_ids.get(log.submission_id)
        items.append(payload)

    event_types = db.execute(select(AuditLog.event_type).distinct().order_by(AuditLog.event_type)).scalars().all()
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "event_types": event_types,
    }
