"""Response serializers. Never expose encrypted columns or internal fields."""
from __future__ import annotations

from datetime import datetime

from app.core import constants as C
from app.core.security import decrypt_value
from app.models import (
    AuditLog,
    DecisionRecord,
    Document,
    EmailNotification,
    ExtractedField,
    InformationRequest,
    ReviewComment,
    Submission,
    User,
    Validation,
    Vendor,
)
from app.services.document_processing.fields import FIELD_LABELS
from app.utils.fields import effective_value
from app.utils.normalization import mask_account, mask_pan


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _mask_gstin(value: str | None) -> str:
    if not value:
        return "—"
    if len(value) <= 6:
        return "*" * len(value)
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


def user_public(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "can_approve": user.can_approve,
        "last_login_at": _dt(user.last_login_at),
        "created_at": _dt(user.created_at),
    }


def vendor_public(vendor: Vendor, *, reveal: bool = False) -> dict:
    pan = decrypt_value(vendor.pan_number_encrypted)
    gstin = decrypt_value(vendor.gstin_encrypted)
    account = decrypt_value(vendor.bank_account_encrypted)
    return {
        "id": vendor.id,
        "company_name": vendor.company_name,
        "trade_name": vendor.trade_name,
        "business_type": vendor.business_type,
        "registration_number": vendor.registration_number,
        "registered_address": vendor.registered_address,
        "country": vendor.country,
        "state": vendor.state,
        "city": vendor.city,
        "postal_code": vendor.postal_code,
        "website": vendor.website,
        "contact_person": vendor.contact_person,
        "designation": vendor.designation,
        "email": vendor.email,
        "phone": vendor.phone,
        "pan_number": pan if reveal else mask_pan(pan),
        "gstin": gstin if reveal else _mask_gstin(gstin),
        "gst_registered": vendor.gst_registered,
        "bank_name": vendor.bank_name,
        "account_holder_name": vendor.account_holder_name,
        "bank_account_number": account if reveal else mask_account(account),
        "ifsc_code": vendor.ifsc_code,
        "account_type": vendor.account_type,
        "created_at": _dt(vendor.created_at),
        "updated_at": _dt(vendor.updated_at),
    }


def submission_summary(submission: Submission, vendor: Vendor | None = None) -> dict:
    vendor = vendor or submission.vendor
    return {
        "id": submission.id,
        "application_id": submission.application_id,
        "vendor_id": submission.vendor_id,
        "company_name": vendor.company_name if vendor else None,
        "contact_person": vendor.contact_person if vendor else None,
        "email": vendor.email if vendor else None,
        "status": submission.status,
        "workflow_state": submission.workflow_state,
        "submission_version": submission.submission_version,
        "submitted_at": _dt(submission.submitted_at),
        "last_processed_at": _dt(submission.last_processed_at),
        "updated_at": _dt(submission.updated_at),
        "decision_summary": submission.decision_summary,
        "missing_documents": submission.missing_documents or [],
        "missing_fields": submission.missing_fields or [],
        "document_count": len([d for d in submission.documents if d.is_current]),
    }


def document_public(document: Document, *, reveal_fields: bool = False) -> dict:
    fields = [extracted_field_public(f, reveal=reveal_fields) for f in document.extracted_fields]
    return {
        "id": document.id,
        "document_type": document.document_type,
        "detected_type": document.detected_type,
        "type_label": C.DOCUMENT_LABELS.get(
            document.detected_type or document.document_type, document.document_type
        ),
        "original_filename": document.original_filename,
        "mime_type": document.mime_type,
        "file_size": document.file_size,
        "processing_status": document.processing_status,
        "extraction_status": document.extraction_status,
        "extraction_error": document.extraction_error,
        "extraction_method": document.extraction_method,
        "page_count": document.page_count,
        "is_current": document.is_current,
        "uploaded_at": _dt(document.uploaded_at),
        "processed_at": _dt(document.processed_at),
        "replaced_document_id": document.replaced_document_id,
        "extracted_fields": fields,
    }


def extracted_field_public(field: ExtractedField, *, reveal: bool = False) -> dict:
    value = effective_value(field)
    original = field.original_extracted_value
    if field.is_sensitive:
        from app.utils.fields import read_field_value

        original_plain = read_field_value(field.field_name, original)
    else:
        original_plain = original

    def _mask(v: str | None) -> str | None:
        if not field.is_sensitive or reveal or v is None:
            return v
        if field.field_name == "pan_number":
            return mask_pan(v)
        if field.field_name in {"account_number", "bank_account_number"}:
            return mask_account(v)
        if field.field_name == "gstin":
            return _mask_gstin(v)
        if len(v) <= 4:
            return "*" * len(v)
        return "*" * (len(v) - 2) + v[-2:]

    return {
        "id": field.id,
        "document_id": field.document_id,
        "field_name": field.field_name,
        "field_label": FIELD_LABELS.get(field.field_name, field.field_name),
        "value": _mask(value),
        "original_value": _mask(original_plain),
        "confidence_score": round(field.confidence_score or 0.0, 3),
        "extraction_method": field.extraction_method,
        "is_sensitive": field.is_sensitive,
        "is_manually_corrected": field.is_manually_corrected,
        "corrected_by": field.corrected_by,
        "created_at": _dt(field.created_at),
    }


def validation_public(validation: Validation, *, reveal: bool = False) -> dict:
    def _mask(v: str | None) -> str | None:
        if v is None or not validation.is_sensitive or reveal:
            return v
        if "PAN" in validation.rule_name:
            return mask_pan(v)
        if "ACCOUNT" in validation.rule_name:
            return mask_account(v)
        if len(v) <= 4:
            return "*" * len(v)
        return "*" * (len(v) - 2) + v[-2:]

    return {
        "id": validation.id,
        "rule_name": validation.rule_name,
        "validation_category": validation.validation_category,
        "result": validation.result,
        "severity": validation.severity,
        "expected_value": _mask(validation.expected_value),
        "actual_value": _mask(validation.actual_value),
        "explanation": validation.explanation,
        "recommended_action": validation.recommended_action,
        "is_sensitive": validation.is_sensitive,
        "created_at": _dt(validation.created_at),
    }


def decision_public(record: DecisionRecord, *, decided_by_name: str | None = None) -> dict:
    return {
        "id": record.id,
        "previous_status": record.previous_status,
        "new_status": record.new_status,
        "decision_reason": record.decision_reason or [],
        "successful_checks": record.successful_checks or [],
        "failed_checks": record.failed_checks or [],
        "warnings": record.warnings or [],
        "missing_documents": record.missing_documents or [],
        "missing_fields": record.missing_fields or [],
        "next_action": record.next_action,
        "duplicate_matches": record.duplicate_matches or [],
        "decision_source": record.decision_source,
        "decided_by": record.decided_by,
        "decided_by_name": decided_by_name,
        "created_at": _dt(record.created_at),
    }


def audit_public(log: AuditLog) -> dict:
    return {
        "id": log.id,
        "submission_id": log.submission_id,
        "actor_type": log.actor_type,
        "actor_id": log.actor_id,
        "actor_label": log.actor_label,
        "event_type": log.event_type,
        "description": log.description,
        "old_value": log.old_value,
        "new_value": log.new_value,
        "metadata": log.event_metadata or {},
        "created_at": _dt(log.created_at),
    }


def comment_public(comment: ReviewComment, reviewer_name: str | None = None) -> dict:
    return {
        "id": comment.id,
        "reviewer_id": comment.reviewer_id,
        "reviewer_name": reviewer_name,
        "comment": comment.comment,
        "comment_type": comment.comment_type,
        "is_internal": comment.is_internal,
        "created_at": _dt(comment.created_at),
    }


def notification_public(record: EmailNotification) -> dict:
    return {
        "id": record.id,
        "submission_id": record.submission_id,
        "recipient_email": record.recipient_email,
        "subject": record.subject,
        "notification_type": record.notification_type,
        "delivery_status": record.delivery_status,
        "provider": record.provider,
        "provider_message_id": record.provider_message_id,
        "error_message": record.error_message,
        "attempts": record.attempts,
        "sent_at": _dt(record.sent_at),
        "created_at": _dt(record.created_at),
    }


def information_request_public(request: InformationRequest) -> dict:
    return {
        "id": request.id,
        "requested_documents": request.requested_documents or [],
        "requested_fields": request.requested_fields or [],
        "message": request.message,
        "status": request.status,
        "created_at": _dt(request.created_at),
        "fulfilled_at": _dt(request.fulfilled_at),
    }
