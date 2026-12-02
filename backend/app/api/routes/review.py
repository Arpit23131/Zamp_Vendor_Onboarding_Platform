from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_approver, require_reviewer
from app.core import constants as C
from app.core.security import encrypt_value
from app.database.session import get_db
from app.models import (
    DecisionRecord,
    ExtractedField,
    InformationRequest,
    ReviewComment,
    Submission,
    User,
    Validation,
    Vendor,
)
from app.schemas import (
    CommentRequest,
    FieldCorrectionRequest,
    RequestInformationRequest,
    ReviewDecisionRequest,
)
from app.services.audit.service import AuditService
from app.services.email.service import EmailService
from app.services.serializers import (
    comment_public,
    decision_public,
    information_request_public,
)
from app.services.workflow.orchestrator import run_workflow
from app.utils.fields import read_field_value
from app.utils.normalization import mask_account, mask_pan

router = APIRouter(prefix="/api", tags=["Human review"])

STATUS_NOTIFICATION = {
    C.APPROVED: C.NOTIF_APPROVED,
    C.REJECTED: C.NOTIF_REJECTED,
    C.REQUIRES_REVIEW: C.NOTIF_REVIEW,
    C.PENDING: C.NOTIF_PENDING,
}


def _get_submission(db: Session, submission_id: str) -> Submission:
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission


def _apply_manual_decision(
    db: Session,
    submission: Submission,
    user: User,
    new_status: str,
    reason: str,
    *,
    override: bool,
    notification_type: str,
) -> dict:
    vendor = db.get(Vendor, submission.vendor_id)
    previous = submission.status

    if new_status == C.APPROVED:
        unresolved = db.execute(
            select(Validation).where(
                Validation.submission_id == submission.id,
                Validation.result.in_([C.FAIL, C.REVIEW_REQUIRED]),
                Validation.severity.in_([C.SEVERITY_CRITICAL, C.SEVERITY_HIGH]),
            )
        ).scalars().all()
        if unresolved and not override:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Critical validation issues are unresolved. Resubmit with override=true and a "
                    "justification to approve anyway."
                ),
            )

    submission.status = new_status
    submission.workflow_state = "COMPLETED"
    submission.decision_summary = reason
    submission.is_locked = new_status in {C.APPROVED, C.REJECTED}

    record = DecisionRecord(
        submission_id=submission.id,
        previous_status=previous,
        new_status=new_status,
        decision_reason=[reason],
        successful_checks=[],
        failed_checks=[],
        warnings=[],
        missing_documents=[] if new_status != C.PENDING else (submission.missing_documents or []),
        missing_fields=[] if new_status != C.PENDING else (submission.missing_fields or []),
        next_action=(
            "Manual decision recorded by reviewer."
            if not override
            else "Automated decision overridden by an authorized reviewer."
        ),
        duplicate_matches=[],
        decision_source="MANUAL",
        decided_by=user.id,
    )
    db.add(record)
    db.flush()

    AuditService.log(
        db,
        submission_id=submission.id,
        event_type=(
            "REVIEW_APPROVED"
            if new_status == C.APPROVED
            else "REVIEW_REJECTED"
            if new_status == C.REJECTED
            else "REVIEW_STATUS_CHANGED"
        ),
        description=(
            f"{user.name} set the application status to {new_status}. Reason: {reason}"
        ),
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        old_value=previous,
        new_value=new_status,
        metadata={"override": override, "decision_id": record.id},
    )
    db.commit()

    try:
        EmailService.notify(
            db,
            submission,
            vendor,
            notification_type,
            event_key=f"manual:{notification_type}:{record.id}",
            reason=reason,
        )
    except Exception:  # noqa: BLE001
        pass

    return decision_public(record, decided_by_name=user.name)


# ---------------------------------------------------------------------------
@router.post("/submissions/{submission_id}/approve")
def approve_submission(
    submission_id: str,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_approver),
):
    submission = _get_submission(db, submission_id)
    return _apply_manual_decision(
        db,
        submission,
        user,
        C.APPROVED,
        payload.reason,
        override=payload.override,
        notification_type=C.NOTIF_APPROVED,
    )


@router.post("/submissions/{submission_id}/reject")
def reject_submission(
    submission_id: str,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_approver),
):
    submission = _get_submission(db, submission_id)
    return _apply_manual_decision(
        db,
        submission,
        user,
        C.REJECTED,
        payload.reason,
        override=payload.override,
        notification_type=C.NOTIF_REJECTED,
    )


@router.post("/submissions/{submission_id}/review")
def add_comment(
    submission_id: str,
    payload: CommentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    comment = ReviewComment(
        submission_id=submission.id,
        reviewer_id=user.id,
        comment=payload.comment,
        comment_type="GENERAL",
        is_internal=payload.is_internal,
    )
    db.add(comment)
    db.flush()
    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="REVIEW_COMMENT_ADDED",
        description=f"{user.name} added a review comment.",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        metadata={"comment_id": comment.id, "internal": payload.is_internal},
    )
    db.commit()
    return comment_public(comment, user.name)


@router.get("/submissions/{submission_id}/comments")
def list_comments(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    comments = db.execute(
        select(ReviewComment)
        .where(ReviewComment.submission_id == submission.id)
        .order_by(ReviewComment.created_at.desc())
    ).scalars().all()
    return {
        "items": [
            comment_public(c, (db.get(User, c.reviewer_id).name if c.reviewer_id else None))
            for c in comments
        ]
    }


@router.post("/submissions/{submission_id}/request-information")
def request_information(
    submission_id: str,
    payload: RequestInformationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    vendor = db.get(Vendor, submission.vendor_id)

    invalid = [d for d in payload.documents if d not in C.DOCUMENT_TYPES]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Unknown document types: {invalid}")

    previous = submission.status
    submission.status = C.PENDING
    submission.workflow_state = "COMPLETED"
    submission.missing_documents = payload.documents
    submission.missing_fields = payload.fields
    submission.decision_summary = payload.message
    submission.is_locked = False

    request = InformationRequest(
        submission_id=submission.id,
        requested_documents=payload.documents,
        requested_fields=payload.fields,
        message=payload.message,
        requested_by=user.id,
        status="OPEN",
    )
    db.add(request)
    db.add(
        ReviewComment(
            submission_id=submission.id,
            reviewer_id=user.id,
            comment=payload.message,
            comment_type="INFO_REQUEST",
            is_internal=False,
        )
    )
    db.flush()

    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="INFORMATION_REQUESTED",
        description=f"{user.name} requested additional information: {payload.message}",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        old_value=previous,
        new_value=C.PENDING,
        metadata={
            "documents": payload.documents,
            "fields": payload.fields,
            "request_id": request.id,
        },
    )
    db.commit()

    EmailService.notify(
        db,
        submission,
        vendor,
        C.NOTIF_PENDING,
        event_key=f"info-request:{request.id}",
        message=payload.message,
    )
    return information_request_public(request)


@router.put("/extracted-fields/{field_id}/correct")
def correct_field(
    field_id: str,
    payload: FieldCorrectionRequest,
    rerun: bool = True,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    field = db.get(ExtractedField, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Extracted field not found")

    old_value = read_field_value(field.field_name, field.original_extracted_value)
    new_value = payload.corrected_value.strip()

    field.corrected_value = encrypt_value(new_value) if field.is_sensitive else new_value
    field.is_manually_corrected = True
    field.corrected_by = user.id

    def _mask(value: str | None) -> str | None:
        if not value:
            return value
        if field.field_name == "pan_number":
            return mask_pan(value)
        if "account" in field.field_name:
            return mask_account(value)
        return value

    AuditService.log(
        db,
        submission_id=field.document.submission_id,
        event_type="EXTRACTED_FIELD_CORRECTED",
        description=(
            f"{user.name} corrected {field.field_name} from '{_mask(old_value)}' to "
            f"'{_mask(new_value)}'."
        ),
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        old_value=_mask(old_value),
        new_value=_mask(new_value),
        metadata={
            "field_id": field.id,
            "document_id": field.document_id,
            "reason": payload.reason,
        },
    )
    db.commit()

    result = None
    if rerun:
        submission = db.get(Submission, field.document.submission_id)
        result = run_workflow(db, submission, trigger="REPROCESS", actor_label=user.email)

    from app.services.serializers import extracted_field_public

    return {"field": extracted_field_public(field, reveal=True), "workflow": result}


@router.post("/submissions/{submission_id}/decide")
def rerun_decision(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    result = run_workflow(db, submission, trigger="REPROCESS", actor_label=user.email)
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
    return result


@router.get("/submissions/{submission_id}/decision")
def get_decision(
    submission_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    submission = _get_submission(db, submission_id)
    records = db.execute(
        select(DecisionRecord)
        .where(DecisionRecord.submission_id == submission.id)
        .order_by(DecisionRecord.created_at.desc())
    ).scalars().all()
    if not records:
        raise HTTPException(status_code=404, detail="No decision recorded yet")

    def decider_name(decided_by: str | None) -> str | None:
        if not decided_by:
            return None
        decider = db.get(User, decided_by)
        return decider.name if decider else None

    return {
        "current": decision_public(
            records[0], decided_by_name=decider_name(records[0].decided_by)
        ),
        "history": [
            decision_public(r, decided_by_name=decider_name(r.decided_by))
            for r in records
        ],
    }
