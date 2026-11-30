from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import rate_limit, require_reviewer
from app.core import constants as C
from app.core.security import fingerprint
from app.database.session import get_db
from app.models import Submission, User, Vendor
from app.schemas import VendorRegisterRequest, VendorUpdateRequest
from app.services.audit.service import AuditService
from app.services.serializers import vendor_public
from app.services.submissions import create_submission, create_vendor
from app.services.tokens import issue_tracking_token, tracking_url
from app.utils.normalization import normalize_company_name

router = APIRouter(prefix="/api/vendors", tags=["Vendors"])


@router.get("")
def list_vendors(
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    state: str | None = Query(None),
):
    stmt = select(Vendor).order_by(Vendor.created_at.desc())
    count_stmt = select(func.count(Vendor.id))
    if search:
        term = f"%{search.strip()}%"
        condition = or_(
            Vendor.company_name.ilike(term),
            Vendor.email.ilike(term),
            Vendor.contact_person.ilike(term),
        )
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)
    if state:
        stmt = stmt.where(Vendor.state == state)
        count_stmt = count_stmt.where(Vendor.state == state)

    total = db.execute(count_stmt).scalar_one()
    vendors = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    items = []
    for vendor in vendors:
        submissions = db.execute(
            select(Submission)
            .where(Submission.vendor_id == vendor.id)
            .order_by(Submission.submitted_at.desc())
        ).scalars().all()
        latest = submissions[0] if submissions else None
        payload = vendor_public(vendor)
        payload["submission_count"] = len(submissions)
        payload["latest_status"] = latest.status if latest else None
        payload["latest_application_id"] = latest.application_id if latest else None
        payload["latest_submission_id"] = latest.id if latest else None
        items.append(payload)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("register"))])
def register_vendor(payload: VendorRegisterRequest, db: Session = Depends(get_db)):
    """Public vendor registration. Creates the vendor + application, returns a tracking token."""
    if not payload.gst_registered and not payload.gstin:
        pass  # GST-unregistered vendors are allowed via declaration
    elif payload.gst_registered and not payload.gstin:
        raise HTTPException(status_code=422, detail="GSTIN is required for GST-registered vendors")

    vendor = create_vendor(db, payload)
    submission = create_submission(db, vendor)
    raw_token = issue_tracking_token(db, submission.id)
    db.commit()

    return {
        "application_id": submission.application_id,
        "submission_id": submission.id,
        "vendor_id": vendor.id,
        "status": submission.status,
        "tracking_token": raw_token,
        "tracking_url": tracking_url(submission.application_id, raw_token),
        "required_documents": [
            {"type": t, "label": C.DOCUMENT_LABELS[t]} for t in C.MANDATORY_DOCUMENTS
        ],
    }


@router.get("/{vendor_id}")
def get_vendor(vendor_id: str, db: Session = Depends(get_db), user: User = Depends(require_reviewer)):
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    return vendor_public(vendor, reveal=True)


@router.put("/{vendor_id}")
def update_vendor(
    vendor_id: str,
    payload: VendorUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_reviewer),
):
    vendor = db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    from app.core.security import encrypt_value

    data = payload.model_dump(exclude_unset=True)
    changes: list[str] = []

    sensitive_map = {
        "pan_number": ("pan_number_encrypted", "pan_fingerprint"),
        "gstin": ("gstin_encrypted", "gstin_fingerprint"),
        "bank_account_number": ("bank_account_encrypted", "bank_account_fingerprint"),
    }
    for field, value in data.items():
        if field in sensitive_map:
            encrypted_attr, fp_attr = sensitive_map[field]
            setattr(vendor, encrypted_attr, encrypt_value(value) if value else None)
            setattr(vendor, fp_attr, fingerprint(value) if value else None)
        else:
            setattr(vendor, field, value)
        changes.append(field)

    if "company_name" in data:
        vendor.company_name_normalized = normalize_company_name(vendor.company_name)

    AuditService.log(
        db,
        event_type="VENDOR_UPDATED",
        description=f"{user.name} updated vendor {vendor.company_name} ({', '.join(changes)}).",
        actor_type="USER",
        actor_id=user.id,
        actor_label=user.email,
        metadata={"vendor_id": vendor.id, "fields": changes},
    )
    db.commit()
    return vendor_public(vendor, reveal=True)
