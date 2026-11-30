from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_reviewer
from app.core import constants as C
from app.database.session import get_db
from app.models import Document, Submission, User, Validation, Vendor
from app.services.audit.service import AuditService
from app.services.decision.engine import decide
from app.services.document_processing.pipeline import process_document
from app.services.duplicate_detection.detector import detect_duplicates
from app.services.serializers import document_public, validation_public
from app.services.validation.engine import run_validation
from app.services.workflow.orchestrator import run_workflow

router = APIRouter(prefix="/api", tags=["Processing & validation"])


def _get_submission(db: Session, submission_id: str) -> Submission:
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission


@router.post("/submissions/{submission_id}/process")
def process_submission(
    submission_id: str,
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    result = run_workflow(
        db,
        submission,
        trigger="REPROCESS",
        actor_label=user.email,
        force_reprocess=force,
    )
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
    return result


@router.get("/submissions/{submission_id}/processing-status")
def processing_status(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    documents = db.execute(
        select(Document)
        .where(Document.submission_id == submission.id, Document.is_current.is_(True))
        .order_by(Document.uploaded_at)
    ).scalars().all()
    return {
        "application_id": submission.application_id,
        "submission_id": submission.id,
        "workflow_state": submission.workflow_state,
        "status": submission.status,
        "last_processed_at": submission.last_processed_at,
        "documents": [
            {
                "id": d.id,
                "type_label": C.DOCUMENT_LABELS.get(d.detected_type or d.document_type, d.document_type),
                "processing_status": d.processing_status,
                "extraction_status": d.extraction_status,
                "extraction_method": d.extraction_method,
                "extraction_error": d.extraction_error,
                "page_count": d.page_count,
                "processed_at": d.processed_at,
            }
            for d in documents
        ],
    }


@router.post("/documents/{document_id}/reprocess")
def reprocess_document(
    document_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    AuditService.log(
        db,
        submission_id=document.submission_id,
        event_type="DOCUMENT_REPROCESS_REQUESTED",
        description=f"{user.name} requested reprocessing of {document.original_filename}.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        metadata={"document_id": document.id},
    )
    db.commit()
    result = process_document(db, document, commit=True)

    submission = db.get(Submission, document.submission_id)
    workflow = run_workflow(db, submission, trigger="REPROCESS", actor_label=user.email)
    return {"document": document_public(document, reveal_fields=True), "processing": result, "workflow": workflow}


@router.post("/submissions/{submission_id}/validate")
def validate_submission(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    vendor = db.get(Vendor, submission.vendor_id)
    duplicates = detect_duplicates(db, vendor, submission)
    validations = run_validation(db, submission, vendor, duplicates)
    decision = decide(
        validations,
        missing_documents=list(submission.missing_documents or []),
        missing_fields=list(submission.missing_fields or []),
        duplicate_matches=duplicates,
    )
    db.commit()
    return {
        "validations": [validation_public(v, reveal=True) for v in validations],
        "proposed_status": decision.status,
        "reasons": decision.reasons,
    }


@router.get("/submissions/{submission_id}/validations")
def list_validations(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    validations = db.execute(
        select(Validation)
        .where(Validation.submission_id == submission.id)
        .order_by(Validation.validation_category, Validation.rule_name)
    ).scalars().all()
    summary = {
        "PASS": sum(1 for v in validations if v.result == C.PASS),
        "FAIL": sum(1 for v in validations if v.result == C.FAIL),
        "WARNING": sum(1 for v in validations if v.result == C.WARNING),
        "REVIEW_REQUIRED": sum(1 for v in validations if v.result == C.REVIEW_REQUIRED),
        "NOT_APPLICABLE": sum(1 for v in validations if v.result == C.NOT_APPLICABLE),
    }
    return {"items": [validation_public(v, reveal=True) for v in validations], "summary": summary}


@router.get("/validations")
def list_all_validations(
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    result: str | None = Query(None),
    category: str | None = Query(None),
    rule_name: str | None = Query(None),
    search: str | None = Query(None),
):
    from sqlalchemy import func as sa_func, or_

    stmt = (
        select(Validation, Submission.application_id, Vendor.company_name)
        .join(Submission, Validation.submission_id == Submission.id)
        .join(Vendor, Submission.vendor_id == Vendor.id)
        .order_by(Validation.created_at.desc())
    )
    count_stmt = (
        select(sa_func.count(Validation.id))
        .join(Submission, Validation.submission_id == Submission.id)
        .join(Vendor, Submission.vendor_id == Vendor.id)
    )

    conditions = []
    if result:
        conditions.append(Validation.result == result.upper())
    if category:
        conditions.append(Validation.validation_category == category.upper())
    if rule_name:
        conditions.append(Validation.rule_name == rule_name)
    if search:
        term = f"%{search.strip()}%"
        conditions.append(
            or_(Validation.rule_name.ilike(term), Validation.explanation.ilike(term),
                Vendor.company_name.ilike(term))
        )
    for condition in conditions:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()

    items = []
    for validation, application_id, company_name in rows:
        payload = validation_public(validation, reveal=True)
        payload["application_id"] = application_id
        payload["company_name"] = company_name
        payload["submission_id"] = validation.submission_id
        items.append(payload)

    summary_rows = db.execute(
        select(Validation.result, sa_func.count(Validation.id)).group_by(Validation.result)
    ).all()
    summary = {key: 0 for key in ["PASS", "FAIL", "WARNING", "REVIEW_REQUIRED", "NOT_APPLICABLE"]}
    for key, count in summary_rows:
        summary[key] = count

    rule_rows = db.execute(
        select(Validation.rule_name, Validation.validation_category, sa_func.count(Validation.id))
        .where(Validation.result.in_([C.FAIL, C.REVIEW_REQUIRED]))
        .group_by(Validation.rule_name, Validation.validation_category)
        .order_by(sa_func.count(Validation.id).desc())
        .limit(12)
    ).all()

    categories = db.execute(select(Validation.validation_category).distinct()).scalars().all()

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
        "summary": summary,
        "categories": categories,
        "top_failures": [
            {"rule_name": name, "category": cat, "count": count} for name, cat, count in rule_rows
        ],
    }
