"""Submission creation and document upload helpers."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.config import settings
from app.core.security import fingerprint, new_uuid
from app.models import Document, Submission, Vendor
from app.services.audit.service import AuditService
from app.services.storage.backend import get_storage
from app.utils.normalization import normalize_company_name

MAGIC_SIGNATURES = {
    "application/pdf": [b"%PDF"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
}


def generate_application_id(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"VA-{year}-"
    last = db.execute(
        select(Submission.application_id)
        .where(Submission.application_id.like(f"{prefix}%"))
        .order_by(Submission.application_id.desc())
    ).scalars().first()
    sequence = 1
    if last:
        match = re.search(r"(\d+)$", last)
        if match:
            sequence = int(match.group(1)) + 1
    return f"{prefix}{sequence:04d}"


def create_vendor(db: Session, payload) -> Vendor:
    from app.core.security import encrypt_value

    vendor = Vendor(
        company_name=payload.company_name.strip(),
        company_name_normalized=normalize_company_name(payload.company_name),
        trade_name=payload.trade_name,
        business_type=payload.business_type,
        registration_number=payload.registration_number,
        registered_address=payload.registered_address,
        country=payload.country,
        state=payload.state,
        city=payload.city,
        postal_code=payload.postal_code,
        website=payload.website,
        contact_person=payload.contact_person,
        designation=payload.designation,
        email=str(payload.email).lower().strip(),
        phone=payload.phone,
        pan_number_encrypted=encrypt_value(payload.pan_number),
        pan_fingerprint=fingerprint(payload.pan_number),
        gstin_encrypted=encrypt_value(payload.gstin) if payload.gstin else None,
        gstin_fingerprint=fingerprint(payload.gstin) if payload.gstin else None,
        gst_registered=payload.gst_registered,
        bank_account_encrypted=encrypt_value(payload.bank_account_number),
        bank_account_fingerprint=fingerprint(payload.bank_account_number),
        ifsc_code=payload.ifsc_code,
        bank_name=payload.bank_name,
        account_holder_name=payload.account_holder_name,
        account_type=payload.account_type,
    )
    db.add(vendor)
    db.flush()
    return vendor


def create_submission(db: Session, vendor: Vendor) -> Submission:
    submission = Submission(
        application_id=generate_application_id(db),
        vendor_id=vendor.id,
        status=C.PENDING,
        workflow_state="AWAITING_DOCUMENTS",
        submission_version=1,
        missing_documents=list(C.MANDATORY_DOCUMENTS),
        missing_fields=[],
    )
    db.add(submission)
    db.flush()
    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="APPLICATION_CREATED",
        description=f"Application {submission.application_id} created for {vendor.company_name}.",
        actor_type="VENDOR",
        actor_label=vendor.email,
        metadata={"vendor_id": vendor.id},
    )
    return submission


def validate_upload(file: UploadFile, data: bytes) -> str:
    if not data:
        raise HTTPException(status_code=400, detail=f"{file.filename}: empty file")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"{file.filename}: exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB limit",
        )

    content_type = (file.content_type or "").lower()
    if content_type not in settings.allowed_mime_types:
        raise HTTPException(
            status_code=400,
            detail=f"{file.filename}: only PDF, JPG and PNG files are accepted",
        )

    signatures = MAGIC_SIGNATURES.get(content_type, [])
    if not any(data.startswith(sig) for sig in signatures):
        raise HTTPException(
            status_code=400,
            detail=f"{file.filename}: file content does not match the declared type",
        )
    return content_type


def store_document(
    db: Session,
    submission: Submission,
    *,
    data: bytes,
    filename: str,
    content_type: str,
    document_type: str,
    actor_label: str,
) -> Document:
    if document_type not in C.DOCUMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown document type: {document_type}")

    extension = settings.allowed_mime_types.get(content_type, ".bin")
    key = f"submissions/{submission.id}/{new_uuid()}{extension}"
    get_storage().save(key, data)
    digest = hashlib.sha256(data).hexdigest()

    # Supersede the previous current document of the same type.
    previous = db.execute(
        select(Document).where(
            Document.submission_id == submission.id,
            Document.document_type == document_type,
            Document.is_current.is_(True),
        )
    ).scalars().all()
    for old in previous:
        old.is_current = False
        AuditService.log(
            db,
            submission_id=submission.id,
            event_type="DOCUMENT_SUPERSEDED",
            description=f"{C.DOCUMENT_LABELS[document_type]} replaced by a newer upload.",
            metadata={"document_id": old.id},
        )

    document = Document(
        submission_id=submission.id,
        document_type=document_type,
        original_filename=filename[:400],
        storage_path=key,
        mime_type=content_type,
        file_size=len(data),
        file_hash=digest,
        processing_status=C.PROC_PENDING,
        extraction_status="NOT_STARTED",
        is_current=True,
        replaced_document_id=previous[0].id if previous else None,
    )
    db.add(document)
    db.flush()

    AuditService.log(
        db,
        submission_id=submission.id,
        event_type="DOCUMENT_UPLOADED",
        description=f"{C.DOCUMENT_LABELS[document_type]} uploaded ({filename}).",
        actor_type="VENDOR" if actor_label != "staff" else "USER",
        actor_label=actor_label,
        metadata={
            "document_id": document.id,
            "document_type": document_type,
            "file_size": len(data),
            "file_hash": digest,
        },
    )

    if document_type in (submission.missing_documents or []):
        submission.missing_documents = [
            d for d in submission.missing_documents if d != document_type
        ]
    return document
