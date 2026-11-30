from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import actor_for_submission, get_current_user, require_admin, require_reviewer, rate_limit
from app.core import constants as C
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import (
    AuditLog,
    DecisionRecord,
    Document,
    EmailNotification,
    InformationRequest,
    ReviewComment,
    Submission,
    User,
    Validation,
    Vendor,
)
from app.services.audit.service import AuditService
from app.services.document_processing.pipeline import process_document
from app.services.serializers import (
    audit_public,
    comment_public,
    decision_public,
    document_public,
    information_request_public,
    notification_public,
    submission_summary,
    validation_public,
    vendor_public,
)
from app.services.submissions import create_submission, store_document, validate_upload
from app.services.tokens import validate_tracking_token
from app.services.workflow.orchestrator import run_workflow

router = APIRouter(prefix="/api", tags=["Submissions & documents"])


# ---------------------------------------------------------------------------
# Staff listing
# ---------------------------------------------------------------------------
@router.get("/submissions")
def list_submissions(
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    search: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    vendor_id: str | None = Query(None),
    sort: str = Query("submitted_at"),
    order: str = Query("desc"),
):
    stmt = select(Submission).join(Vendor, Submission.vendor_id == Vendor.id)
    count_stmt = select(func.count(Submission.id)).join(Vendor, Submission.vendor_id == Vendor.id)

    conditions = []
    if vendor_id:
        conditions.append(Submission.vendor_id == vendor_id)
    if status:
        conditions.append(Submission.status == status.upper())
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Vendor.company_name.ilike(term),
                Submission.application_id.ilike(term),
                Vendor.email.ilike(term),
            )
        )
    if date_from:
        conditions.append(Submission.submitted_at >= datetime.fromisoformat(date_from))
    if date_to:
        conditions.append(Submission.submitted_at <= datetime.fromisoformat(date_to + "T23:59:59"))
    for condition in conditions:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    sort_column = {
        "submitted_at": Submission.submitted_at,
        "company_name": Vendor.company_name,
        "status": Submission.status,
        "updated_at": Submission.updated_at,
    }.get(sort, Submission.submitted_at)
    stmt = stmt.order_by(sort_column.asc() if order == "asc" else sort_column.desc())

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    items = []
    for submission in rows:
        vendor = db.get(Vendor, submission.vendor_id)
        items.append(submission_summary(submission, vendor))

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


# ---------------------------------------------------------------------------
# Vendor tracking (public, token protected) - must be declared before /{id}
# ---------------------------------------------------------------------------
@router.get("/submissions/track/{application_id}")
def track_application(
    application_id: str,
    token: str | None = Query(None),
    x_tracking_token: str | None = None,
    db: Session = Depends(get_db),
):
    submission = db.execute(
        select(Submission).where(Submission.application_id == application_id)
    ).scalar_one_or_none()
    if not submission:
        raise HTTPException(status_code=404, detail="Application not found")
    raw_token = x_tracking_token or token
    if not validate_tracking_token(db, submission.id, raw_token):
        raise HTTPException(status_code=401, detail="A valid tracking link is required")

    vendor = db.get(Vendor, submission.vendor_id)
    documents = db.execute(
        select(Document)
        .where(Document.submission_id == submission.id, Document.is_current.is_(True))
        .order_by(Document.uploaded_at)
    ).scalars().all()
    requests = db.execute(
        select(InformationRequest)
        .where(InformationRequest.submission_id == submission.id)
        .order_by(InformationRequest.created_at.desc())
    ).scalars().all()
    timeline = db.execute(
        select(AuditLog)
        .where(
            AuditLog.submission_id == submission.id,
            AuditLog.event_type.in_(
                [
                    "APPLICATION_CREATED",
                    "DOCUMENT_UPLOADED",
                    "WORKFLOW_STARTED",
                    "VALIDATION_COMPLETED",
                    "DECISION_GENERATED",
                    "STATUS_CHANGED",
                    "NOTIFICATION_DISPATCHED",
                    "DOCUMENT_MISSING",
                    "INFORMATION_REQUESTED",
                    "REVIEW_APPROVED",
                    "REVIEW_REJECTED",
                    "STATUS_OVERRIDDEN",
                    "DOCUMENT_SUPERSEDED",
                ]
            ),
        )
        .order_by(AuditLog.created_at)
    ).scalars().all()

    return {
        "application_id": submission.application_id,
        "submission_id": submission.id,
        "company_name": vendor.company_name,
        "contact_person": vendor.contact_person,
        "email": vendor.email,
        "submitted_at": submission.submitted_at.isoformat() if submission.submitted_at else None,
        "status": submission.status,
        "workflow_state": submission.workflow_state,
        "decision_summary": submission.decision_summary,
        "missing_documents": [
            {"type": d, "label": C.DOCUMENT_LABELS.get(d, d)} for d in (submission.missing_documents or [])
        ],
        "missing_fields": submission.missing_fields or [],
        "documents": [
            {
                "id": d.id,
                "type_label": C.DOCUMENT_LABELS.get(d.detected_type or d.document_type, d.document_type),
                "original_filename": d.original_filename,
                "processing_status": d.processing_status,
                "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
            }
            for d in documents
        ],
        "information_requests": [information_request_public(r) for r in requests],
        "timeline": [
            {
                "event_type": log.event_type,
                "description": log.description,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in timeline
        ],
        "vendor_view": {
            "pan_number": vendor_public(vendor)["pan_number"],
            "bank_account_number": vendor_public(vendor)["bank_account_number"],
            "gstin": vendor_public(vendor)["gstin"],
        },
    }


# ---------------------------------------------------------------------------
# Staff detail
# ---------------------------------------------------------------------------
@router.get("/submissions/{submission_id}")
def get_submission(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    vendor = db.get(Vendor, submission.vendor_id)

    documents = db.execute(
        select(Document)
        .where(Document.submission_id == submission.id, Document.is_current.is_(True))
        .order_by(Document.uploaded_at)
    ).scalars().all()
    validations = db.execute(
        select(Validation)
        .where(Validation.submission_id == submission.id)
        .order_by(Validation.validation_category, Validation.rule_name)
    ).scalars().all()
    decisions = db.execute(
        select(DecisionRecord)
        .where(DecisionRecord.submission_id == submission.id)
        .order_by(DecisionRecord.created_at.desc())
    ).scalars().all()
    comments = db.execute(
        select(ReviewComment)
        .where(ReviewComment.submission_id == submission.id)
        .order_by(ReviewComment.created_at.desc())
    ).scalars().all()
    audit_logs = db.execute(
        select(AuditLog)
        .where(AuditLog.submission_id == submission.id)
        .order_by(AuditLog.created_at.desc())
        .limit(200)
    ).scalars().all()
    notifications = db.execute(
        select(EmailNotification)
        .where(EmailNotification.submission_id == submission.id)
        .order_by(EmailNotification.created_at.desc())
    ).scalars().all()
    requests = db.execute(
        select(InformationRequest)
        .where(InformationRequest.submission_id == submission.id)
        .order_by(InformationRequest.created_at.desc())
    ).scalars().all()

    return {
        "submission": submission_summary(submission, vendor),
        "vendor": vendor_public(vendor, reveal=True),
        "documents": [document_public(d, reveal_fields=True) for d in documents],
        "validations": [validation_public(v, reveal=True) for v in validations],
        "decisions": [
            decision_public(
                d,
                decided_by_name=(db.get(User, d.decided_by).name if d.decided_by else None),
            )
            for d in decisions
        ],
        "comments": [
            comment_public(c, (db.get(User, c.reviewer_id).name if c.reviewer_id else None))
            for c in comments
        ],
        "audit_logs": [audit_public(a) for a in audit_logs],
        "notifications": [notification_public(n) for n in notifications],
        "information_requests": [information_request_public(r) for r in requests],
        "current_decision": decision_public(decisions[0]) if decisions else None,
    }


# ---------------------------------------------------------------------------# Create submission for an existing vendor (staff)
# ---------------------------------------------------------------------------
@router.post("/submissions", status_code=201)
def create_submission_endpoint(
    vendor_id: str = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    submission = create_submission(db, vendor)
    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="SUBMISSION_CREATED",
        description=f"{user.name} created a new submission for {vendor.company_name}.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
    )
    db.commit()
    return submission_summary(submission, vendor)


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
@router.post("/submissions/{submission_id}/documents", status_code=201)
def upload_documents(
    submission_id: str,
    document_type: str = Form(...),
    files: list[UploadFile] = File(...),
    actor=Depends(actor_for_submission),
    db: Session = Depends(get_db),
    _=Depends(rate_limit("upload")),
):
    actor_type, user, submission = actor
    if submission.is_locked:
        raise HTTPException(status_code=409, detail="This application is locked")

    created = []
    for file in files:
        data = file.file.read()
        content_type = validate_upload(file, data)
        actor_label = user.email if user else "vendor"
        document = store_document(
            db,
            submission,
            data=data,
            filename=file.filename or "document",
            content_type=content_type,
            document_type=document_type,
            actor_label=actor_label,
        )
        created.append(document)

    if submission.workflow_state == "AWAITING_DOCUMENTS":
        submission.workflow_state = "DOCUMENTS_UPLOADED"
    db.commit()

    return {
        "uploaded": [document_public(d) for d in created],
        "missing_documents": submission.missing_documents or [],
    }


@router.get("/submissions/{submission_id}/documents")
def list_documents(
    submission_id: str,
    actor=Depends(actor_for_submission),
    db: Session = Depends(get_db),
):
    actor_type, user, submission = actor
    documents = db.execute(
        select(Document)
        .where(Document.submission_id == submission.id, Document.is_current.is_(True))
        .order_by(Document.uploaded_at)
    ).scalars().all()
    reveal = actor_type == "STAFF"
    return {
        "items": [document_public(d, reveal_fields=reveal) for d in documents],
        "missing_documents": [
            {"type": d, "label": C.DOCUMENT_LABELS.get(d, d)}
            for d in (submission.missing_documents or [])
        ],
    }


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.document_type in C.MANDATORY_DOCUMENTS:
        raise HTTPException(
            status_code=400,
            detail="Mandatory documents must be retained for audit purposes. Upload a replacement instead.",
        )
    document.is_current = False
    AuditService.log(
        db,
        submission_id=document.submission_id,
        event_type="DOCUMENT_REMOVED",
        description=f"{user.name} removed {document.original_filename}.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        metadata={"document_id": document.id},
    )
    db.commit()
    return {"detail": "Document removed"}


@router.get("/documents/{document_id}/file")
def download_document(
    document_id: str,
    token: str | None = Query(None),
    x_tracking_token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    authorized = False
    if authorization and authorization.lower().startswith("bearer "):
        payload = decode_access_token(authorization.split(" ", 1)[1])
        if payload and payload.get("sub"):
            staff = db.get(User, payload["sub"])
            if staff and staff.is_active:
                authorized = True

    if not authorized and validate_tracking_token(db, document.submission_id, x_tracking_token or token):
        authorized = True

    if not authorized:
        raise HTTPException(status_code=401, detail="Authorized access required")

    from app.services.storage.backend import get_storage

    data = get_storage().read(document.storage_path)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", document.original_filename)
    return Response(
        content=data,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


# ---------------------------------------------------------------------------
# Submit / reprocess
# ---------------------------------------------------------------------------
@router.post("/submissions/{submission_id}/submit")
def submit_application(
    submission_id: str,
    actor=Depends(actor_for_submission),
    db: Session = Depends(get_db),
):
    actor_type, user, submission = actor
    documents = db.execute(
        select(Document).where(
            Document.submission_id == submission.id, Document.is_current.is_(True)
        )
    ).scalars().all()
    if not documents:
        raise HTTPException(status_code=400, detail="Upload at least one document before submitting")

    trigger = "SUBMISSION" if submission.workflow_state == "DOCUMENTS_UPLOADED" else "RESUBMISSION"
    if submission.status in {C.APPROVED, C.REJECTED} and trigger == "SUBMISSION":
        raise HTTPException(status_code=409, detail="This application has already been decided")

    if trigger == "RESUBMISSION":
        submission.submission_version += 1

    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="SUBMISSION_RECEIVED" if trigger == "SUBMISSION" else "ADDITIONAL_INFORMATION_RECEIVED",
        description=(
            f"Application {submission.application_id} submitted for automated verification."
            if trigger == "SUBMISSION"
            else f"Additional information received for {submission.application_id}; reprocessing started."
        ),
        actor_type="VENDOR" if actor_type == "VENDOR" else "USER",
        actor_id=user.id if user else None,
        actor_label=user.email if user else "vendor",
    )
    db.commit()

    result = run_workflow(
        db,
        submission,
        trigger=trigger,
        actor_label=user.email if user else "vendor",
    )
    if result.get("error"):
        raise HTTPException(status_code=500, detail=f"Workflow failed: {result['error']}")
    return {
        "application_id": submission.application_id,
        "status": submission.status,
        "decision": result,
    }
