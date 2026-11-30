"""Document processing pipeline: read -> extract text -> classify -> extract fields."""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.config import settings
from app.models import Document, ExtractedField
from app.services.audit.service import AuditService
from app.services.document_processing.fields import (
    SENSITIVE_FIELDS,
    classify_document,
    extract_fields,
)
from app.services.document_processing.text_extract import extract_text
from app.services.extraction import llm
from app.services.storage.backend import get_storage
from app.utils.fields import store_field_value

logger = logging.getLogger(__name__)


def file_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def process_document(db: Session, document: Document, *, commit: bool = False) -> dict:
    """Run extraction for a single document. Idempotent: replaces prior fields."""
    document.processing_status = C.PROC_PROCESSING
    db.flush()

    try:
        data = get_storage().read(document.storage_path)
    except Exception as exc:
        document.processing_status = C.PROC_FAILED
        document.extraction_status = C.EXTRACT_FAILED
        document.extraction_error = f"Stored file could not be read: {exc}"
        AuditService.log(
            db,
            submission_id=document.submission_id,
            event_type="DOCUMENT_PROCESSING_FAILED",
            description=f"{document.original_filename}: stored file could not be read",
            metadata={"document_id": document.id, "error": str(exc)},
        )
        if commit:
            db.commit()
        return {"status": "FAILED", "error": document.extraction_error}

    extraction = extract_text(data, document.mime_type)
    document.page_count = extraction.page_count or document.page_count
    document.extraction_method = extraction.method

    if extraction.error or not extraction.readable:
        document.processing_status = C.PROC_UNREADABLE
        document.extraction_status = C.EXTRACT_FAILED
        document.extraction_error = extraction.error or "Document text is unreadable"
        document.processed_at = datetime.now(timezone.utc)
        AuditService.log(
            db,
            submission_id=document.submission_id,
            event_type="DOCUMENT_UNREADABLE",
            description=(
                f"{document.original_filename} could not be read reliably "
                f"({document.extraction_error}). Manual review required."
            ),
            metadata={
                "document_id": document.id,
                "method": extraction.method,
                "ocr_confidence": extraction.ocr_confidence,
            },
        )
        if commit:
            db.commit()
        return {
            "status": "UNREADABLE",
            "error": document.extraction_error,
            "method": extraction.method,
        }

    detected_type = classify_document(extraction.text, document.document_type)
    document.detected_type = detected_type

    fields = extract_fields(
        detected_type,
        extraction.text,
        method=extraction.method,
        ocr_confidence=extraction.ocr_confidence,
    )

    # Optional LLM assist: only fills gaps, never overrides deterministic regex.
    llm_suggestions = 0
    if llm.is_enabled() and (not fields or min(f.confidence for f in fields.values()) < 0.7):
        for name, value in llm.suggest_fields(detected_type, extraction.text).items():
            if name not in fields:
                from app.services.document_processing.fields import ExtractedValue

                fields[name] = ExtractedValue(value=value, confidence=0.55, method="LLM")
                llm_suggestions += 1

    # Replace any previous extraction output for this document.
    db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
    db.flush()

    lowest = 1.0
    for name, extracted in fields.items():
        if extracted.value is None:
            continue
        confidence = round(float(extracted.confidence), 3)
        lowest = min(lowest, confidence)
        db.add(
            ExtractedField(
                document_id=document.id,
                field_name=name,
                original_extracted_value=store_field_value(name, str(extracted.value)),
                confidence_score=confidence,
                extraction_method=extracted.method,
                is_sensitive=name in SENSITIVE_FIELDS,
            )
        )

    document.processed_at = datetime.now(timezone.utc)
    document.processing_status = C.PROC_COMPLETED
    if not fields:
        document.extraction_status = C.EXTRACT_LOW
        document.extraction_error = "No structured fields could be identified in this document"
    elif lowest < settings.low_confidence_threshold:
        document.extraction_status = C.EXTRACT_LOW
        document.extraction_error = (
            f"Low extraction confidence ({lowest:.2f}) - manual verification recommended"
        )
    else:
        document.extraction_status = C.EXTRACT_OK
        document.extraction_error = None

    AuditService.log(
        db,
        submission_id=document.submission_id,
        event_type="DOCUMENT_PROCESSED",
        description=(
            f"{document.original_filename} processed as {detected_type} "
            f"via {extraction.method}; {len(fields)} field(s) extracted"
        ),
        metadata={
            "document_id": document.id,
            "detected_type": detected_type,
            "method": extraction.method,
            "ocr_confidence": extraction.ocr_confidence,
            "field_count": len(fields),
            "lowest_confidence": lowest if fields else 0,
            "llm_suggestions": llm_suggestions,
        },
    )

    if commit:
        db.commit()

    return {
        "status": document.processing_status,
        "document_type": detected_type,
        "method": extraction.method,
        "field_count": len(fields),
        "lowest_confidence": lowest if fields else 0,
    }


def documents_for_submission(db: Session, submission_id: str) -> list[Document]:
    stmt = (
        select(Document)
        .where(Document.submission_id == submission_id, Document.is_current.is_(True))
        .order_by(Document.uploaded_at)
    )
    return list(db.execute(stmt).scalars().all())
