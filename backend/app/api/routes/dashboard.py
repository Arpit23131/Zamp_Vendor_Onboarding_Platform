from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_reviewer
from app.core import constants as C
from app.database.session import get_db
from app.models import (
    AuditLog,
    DecisionRecord,
    Document,
    EmailNotification,
    Submission,
    User,
    Validation,
    Vendor,
)
from app.services.serializers import submission_summary

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _status_counts(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(Submission.status, func.count(Submission.id)).group_by(Submission.status)
    ).all()
    counts = {status: 0 for status in C.FINAL_STATUSES}
    for status, count in rows:
        counts[status] = count
    return counts


def _avg_processing_minutes(db: Session) -> float:
    rows = db.execute(
        select(Submission.submitted_at, Submission.last_processed_at).where(
            Submission.last_processed_at.is_not(None)
        )
    ).all()
    durations = []
    for submitted, processed in rows:
        submitted, processed = _aware(submitted), _aware(processed)
        if submitted and processed and processed >= submitted:
            durations.append((processed - submitted).total_seconds() / 60)
    return round(sum(durations) / len(durations), 1) if durations else 0.0


@router.get("/summary")
def summary(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    counts = _status_counts(db)
    total_vendors = db.execute(select(func.count(Vendor.id))).scalar_one()
    total_submissions = db.execute(select(func.count(Submission.id))).scalar_one()
    total_documents = db.execute(
        select(func.count(Document.id)).where(Document.is_current.is_(True))
    ).scalar_one()
    unreadable = db.execute(
        select(func.count(Document.id)).where(
            Document.is_current.is_(True), Document.processing_status == C.PROC_UNREADABLE
        )
    ).scalar_one()
    low_confidence = db.execute(
        select(func.count(Document.id)).where(
            Document.is_current.is_(True), Document.extraction_status == C.EXTRACT_LOW
        )
    ).scalar_one()
    emails_sent = db.execute(
        select(func.count(EmailNotification.id)).where(EmailNotification.delivery_status == "SENT")
    ).scalar_one()
    emails_failed = db.execute(
        select(func.count(EmailNotification.id)).where(EmailNotification.delivery_status == "FAILED")
    ).scalar_one()
    manual_reviews = db.execute(
        select(func.count(func.distinct(DecisionRecord.submission_id))).where(
            DecisionRecord.decision_source == "MANUAL"
        )
    ).scalar_one()
    critical_flags = db.execute(
        select(func.count(Validation.id)).where(
            Validation.result.in_([C.FAIL, C.REVIEW_REQUIRED]),
            Validation.severity == C.SEVERITY_CRITICAL,
        )
    ).scalar_one()

    total_decisions = max(total_submissions, 1)
    approval_rate = round(counts[C.APPROVED] / total_decisions * 100, 1)

    return {
        "kpis": {
            "total_vendors": total_vendors,
            "total_submissions": total_submissions,
            "approved": counts[C.APPROVED],
            "pending": counts[C.PENDING],
            "rejected": counts[C.REJECTED],
            "requires_review": counts[C.REQUIRES_REVIEW],
            "avg_processing_minutes": _avg_processing_minutes(db),
            "approval_rate": approval_rate,
            "manual_reviews": manual_reviews,
            "critical_flags": critical_flags,
        },
        "documents": {
            "total": total_documents,
            "unreadable": unreadable,
            "low_confidence": low_confidence,
        },
        "email": {"sent": emails_sent, "failed": emails_failed},
    }


@router.get("/analytics")
def analytics(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    counts = _status_counts(db)

    submissions = db.execute(
        select(Submission.submitted_at, Submission.status).order_by(Submission.submitted_at)
    ).all()

    now = datetime.now(timezone.utc)
    weekly: dict[str, dict[str, int]] = {}
    monthly: dict[str, int] = defaultdict(int)
    for submitted, status in submissions:
        submitted = _aware(submitted)
        if not submitted:
            continue
        week_start = (submitted - timedelta(days=submitted.weekday())).date().isoformat()
        weekly.setdefault(week_start, {"submitted": 0, C.APPROVED: 0, C.REJECTED: 0})
        weekly[week_start]["submitted"] += 1
        if status in {C.APPROVED, C.REJECTED}:
            weekly[week_start][status] += 1
        monthly[submitted.strftime("%Y-%m")] += 1

    trend = [
        {
            "week": week,
            "submitted": values["submitted"],
            "approved": values[C.APPROVED],
            "rejected": values[C.REJECTED],
        }
        for week, values in sorted(weekly.items())[-12:]
    ]
    month_trend = [{"month": month, "submissions": count} for month, count in sorted(monthly.items())[-12:]]

    status_distribution = [
        {"status": status, "count": count} for status, count in counts.items()
    ]

    # Manual review workload per reviewer
    rows = db.execute(
        select(DecisionRecord.decided_by, func.count(DecisionRecord.id))
        .where(DecisionRecord.decision_source == "MANUAL", DecisionRecord.decided_by.is_not(None))
        .group_by(DecisionRecord.decided_by)
    ).all()
    workload = []
    for reviewer_id, count in rows:
        reviewer = db.get(User, reviewer_id)
        workload.append({"reviewer": reviewer.name if reviewer else "Unknown", "decisions": count})

    # Rule-level failure hotspots
    hotspots = db.execute(
        select(Validation.rule_name, func.count(Validation.id))
        .where(Validation.result.in_([C.FAIL, C.REVIEW_REQUIRED]))
        .group_by(Validation.rule_name)
        .order_by(func.count(Validation.id).desc())
        .limit(8)
    ).all()

    return {
        "status_distribution": status_distribution,
        "submission_trend": trend,
        "monthly_trend": month_trend,
        "approval_vs_rejection": [
            {"label": "Approved", "value": counts[C.APPROVED]},
            {"label": "Rejected", "value": counts[C.REJECTED]},
            {"label": "Pending", "value": counts[C.PENDING]},
            {"label": "Requires review", "value": counts[C.REQUIRES_REVIEW]},
        ],
        "avg_processing_minutes": _avg_processing_minutes(db),
        "review_workload": workload,
        "rule_hotspots": [{"rule_name": name, "count": count} for name, count in hotspots],
    }


@router.get("/recent-activity")
def recent_activity(db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    def _summaries(stmt, limit=6):
        rows = db.execute(stmt.limit(limit)).scalars().all()
        return [submission_summary(s, db.get(Vendor, s.vendor_id)) for s in rows]

    recently_registered = _summaries(select(Submission).order_by(Submission.submitted_at.desc()))
    recently_approved = _summaries(
        select(Submission).where(Submission.status == C.APPROVED).order_by(Submission.updated_at.desc())
    )
    recently_rejected = _summaries(
        select(Submission).where(Submission.status == C.REJECTED).order_by(Submission.updated_at.desc())
    )
    recently_updated = _summaries(select(Submission).order_by(Submission.updated_at.desc()))

    documents = db.execute(
        select(Document).where(Document.is_current.is_(True)).order_by(Document.uploaded_at.desc()).limit(8)
    ).scalars().all()
    recent_documents = []
    for document in documents:
        submission = db.get(Submission, document.submission_id)
        vendor = db.get(Vendor, submission.vendor_id) if submission else None
        recent_documents.append(
            {
                "id": document.id,
                "filename": document.original_filename,
                "type_label": C.DOCUMENT_LABELS.get(
                    document.detected_type or document.document_type, document.document_type
                ),
                "processing_status": document.processing_status,
                "uploaded_at": document.uploaded_at.isoformat() if document.uploaded_at else None,
                "application_id": submission.application_id if submission else None,
                "company_name": vendor.company_name if vendor else None,
            }
        )

    events = db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(12)
    ).scalars().all()
    activity_feed = [
        {
            "id": e.id,
            "event_type": e.event_type,
            "description": e.description,
            "actor_type": e.actor_type,
            "actor_label": e.actor_label,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in events
    ]

    return {
        "recently_registered": recently_registered,
        "recently_approved": recently_approved,
        "recently_rejected": recently_rejected,
        "recently_updated": recently_updated,
        "recent_documents": recent_documents,
        "activity_feed": activity_feed,
    }
