"""Duplicate vendor detection against existing vendor records."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_value, fingerprint
from app.models import Submission, Vendor
from app.utils.normalization import mask_pan, names_equivalent


def _latest_application_id(db: Session, vendor_id: str) -> str:
    stmt = (
        select(Submission.application_id)
        .where(Submission.vendor_id == vendor_id)
        .order_by(Submission.submitted_at.desc())
    )
    return db.execute(stmt).scalars().first() or "N/A"


def detect_duplicates(db: Session, vendor: Vendor, submission: Submission) -> list[dict]:
    matches: list[dict] = []
    pan_fp = vendor.pan_fingerprint or fingerprint(decrypt_value(vendor.pan_number_encrypted))
    gst_fp = vendor.gstin_fingerprint or fingerprint(decrypt_value(vendor.gstin_encrypted))

    stmt = select(Vendor).where(Vendor.id != vendor.id)
    candidates = db.execute(stmt).scalars().all()

    seen: set[tuple[str, str]] = set()
    for candidate in candidates:
        # Identifiers -------------------------------------------------
        if pan_fp and candidate.pan_fingerprint == pan_fp:
            key = ("PAN", candidate.id)
            if key not in seen:
                seen.add(key)
                matches.append(
                    {
                        "reason_code": "PAN",
                        "existing_vendor_id": candidate.id,
                        "existing_company_name": candidate.company_name,
                        "existing_application_id": _latest_application_id(db, candidate.id),
                        "score": 100.0,
                        "explanation": (
                            f"The PAN on this application matches the PAN of existing vendor "
                            f"'{candidate.company_name}' "
                            f"({_latest_application_id(db, candidate.id)}). "
                            f"PAN: {mask_pan(decrypt_value(vendor.pan_number_encrypted))}."
                        ),
                    }
                )
        if gst_fp and candidate.gstin_fingerprint == gst_fp:
            key = ("GSTIN", candidate.id)
            if key not in seen:
                seen.add(key)
                matches.append(
                    {
                        "reason_code": "GSTIN",
                        "existing_vendor_id": candidate.id,
                        "existing_company_name": candidate.company_name,
                        "existing_application_id": _latest_application_id(db, candidate.id),
                        "score": 100.0,
                        "explanation": (
                            f"The GSTIN on this application matches the GSTIN of existing vendor "
                            f"'{candidate.company_name}' "
                            f"({_latest_application_id(db, candidate.id)})."
                        ),
                    }
                )

        # Company name ------------------------------------------------
        equivalent, score, exact = names_equivalent(
            vendor.company_name, candidate.company_name, settings.fuzzy_match_threshold
        )
        if equivalent:
            key = ("NAME", candidate.id)
            if key not in seen:
                seen.add(key)
                matches.append(
                    {
                        "reason_code": "NAME",
                        "existing_vendor_id": candidate.id,
                        "existing_company_name": candidate.company_name,
                        "existing_application_id": _latest_application_id(db, candidate.id),
                        "score": round(score, 1),
                        "explanation": (
                            f"Company name '{vendor.company_name}' is {score:.1f}% similar to "
                            f"existing vendor '{candidate.company_name}' "
                            f"({_latest_application_id(db, candidate.id)})."
                        ),
                    }
                )

        # Email -------------------------------------------------------
        if vendor.email and candidate.email and vendor.email.strip().lower() == candidate.email.strip().lower():
            key = ("EMAIL", candidate.id)
            if key not in seen:
                seen.add(key)
                matches.append(
                    {
                        "reason_code": "EMAIL",
                        "existing_vendor_id": candidate.id,
                        "existing_company_name": candidate.company_name,
                        "existing_application_id": _latest_application_id(db, candidate.id),
                        "score": 100.0,
                        "explanation": (
                            f"Contact email {vendor.email} is already used by existing vendor "
                            f"'{candidate.company_name}' "
                            f"({_latest_application_id(db, candidate.id)})."
                        ),
                    }
                )

    return matches
