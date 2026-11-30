"""Database bootstrap: table creation, default admin, rules and templates."""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.config import settings
from app.core.security import hash_password
from app.database.session import Base, SessionLocal, engine
from app.models import NotificationTemplate, User, ValidationRule

logger = logging.getLogger(__name__)

DEFAULT_RULES = [
    ("DOC_REQUIRED_PAN", "Mandatory PAN document is present", "DOCUMENTS", C.SEVERITY_HIGH),
    ("DOC_REQUIRED_GST_CERTIFICATE", "Mandatory GST certificate is present", "DOCUMENTS", C.SEVERITY_HIGH),
    ("DOC_REQUIRED_BANK_PROOF", "Mandatory bank proof is present", "DOCUMENTS", C.SEVERITY_HIGH),
    ("DOC_READABLE_PAN", "PAN document could be read", "DOCUMENT_QUALITY", C.SEVERITY_CRITICAL),
    ("DOC_READABLE_GST_CERTIFICATE", "GST certificate could be read", "DOCUMENT_QUALITY", C.SEVERITY_CRITICAL),
    ("DOC_READABLE_BANK_PROOF", "Bank proof could be read", "DOCUMENT_QUALITY", C.SEVERITY_CRITICAL),
    ("FORMAT_PAN", "PAN matches the statutory format", "FORMAT", C.SEVERITY_CRITICAL),
    ("FORMAT_GSTIN", "GSTIN matches the statutory format", "FORMAT", C.SEVERITY_CRITICAL),
    ("FORMAT_IFSC", "IFSC matches the statutory format", "FORMAT", C.SEVERITY_CRITICAL),
    ("FORMAT_BANK_ACCOUNT", "Bank account number meets length constraints", "FORMAT", C.SEVERITY_CRITICAL),
    ("FORMAT_EMAIL", "Contact email is valid", "FORMAT", C.SEVERITY_HIGH),
    ("FORMAT_PHONE", "Contact phone is plausible", "FORMAT", C.SEVERITY_LOW),
    ("MATCH_PAN_FORM_VS_DOC", "PAN on the form matches the PAN card", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_GSTIN_FORM_VS_DOC", "GSTIN on the form matches the GST certificate", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_GSTIN_PAN_STRUCTURE", "GSTIN embeds the declared PAN", "CROSS_DOCUMENT", C.SEVERITY_CRITICAL),
    ("MATCH_COMPANY_NAME_FORM_VS_PAN", "Company name matches the PAN holder name", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_LEGAL_NAME_FORM_VS_GST", "Company name matches the GST legal name", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_BANK_HOLDER_VS_COMPANY", "Bank account holder matches the company", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_BANK_ACCOUNT_FORM_VS_PROOF", "Bank account on the form matches the bank proof", "CROSS_DOCUMENT", C.SEVERITY_HIGH),
    ("MATCH_BANK_IFSC_FORM_VS_PROOF", "IFSC on the form matches the bank proof", "CROSS_DOCUMENT", C.SEVERITY_MEDIUM),
    ("DUPLICATE_CHECK", "No duplicate vendor exists", "DUPLICATE", C.SEVERITY_CRITICAL),
    ("EXTRACT_CONFIDENCE", "Extraction confidence meets the threshold", "EXTRACTION", C.SEVERITY_HIGH),
]

TEMPLATE_BODIES = {
    C.NOTIF_SUBMITTED: (
        "VendorAboard - Application Received",
        "<p>Dear {{company_name}},</p><p>We received your vendor application "
        "<strong>{{application_id}}</strong>. Automated verification has started.</p>"
        "<p><a href=\"{{tracking_url}}\">Track your application</a></p>"
        "<p>Questions? Contact {{support_email}}.</p>",
    ),
    C.NOTIF_APPROVED: (
        "VendorAboard - Vendor Application Approved",
        "<p>Dear {{company_name}},</p><p>Your application <strong>{{application_id}}</strong> "
        "has been approved.</p><p><a href=\"{{tracking_url}}\">View application</a></p>",
    ),
    C.NOTIF_PENDING: (
        "VendorAboard - Additional Information Required",
        "<p>Dear {{company_name}},</p><p>Application <strong>{{application_id}}</strong> needs "
        "more information.</p><p>Missing documents: {{missing_documents}}</p>"
        "<p>Missing fields: {{missing_fields}}</p><p>{{message}}</p>"
        "<p><a href=\"{{tracking_url}}\">Submit the requested information</a></p>",
    ),
    C.NOTIF_REJECTED: (
        "VendorAboard - Application Status Update",
        "<p>Dear {{company_name}},</p><p>Application <strong>{{application_id}}</strong> was not "
        "approved.</p><p>Reason: {{reason}}</p><p>Contact {{support_email}} for clarification.</p>",
    ),
    C.NOTIF_REVIEW: (
        "VendorAboard - Application Under Review",
        "<p>Dear {{company_name}},</p><p>Application <strong>{{application_id}}</strong> requires "
        "additional verification and is under review. We will notify you when the status changes.</p>",
    ),
    C.NOTIF_INFO_RECEIVED: (
        "VendorAboard - Information Received",
        "<p>Dear {{company_name}},</p><p>We received the additional information for "
        "<strong>{{application_id}}</strong>. Reprocessing has started.</p>",
    ),
    C.NOTIF_REPROCESSED: (
        "VendorAboard - Application Status Updated",
        "<p>Dear {{company_name}},</p><p>Application <strong>{{application_id}}</strong> was "
        "reprocessed. Current status: {{status}}.</p>",
    ),
}


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


def seed_defaults(db: Session) -> None:
    # Admin ---------------------------------------------------------------
    admin = db.execute(
        select(User).where(User.email == settings.bootstrap_admin_email.lower())
    ).scalar_one_or_none()
    if not admin:
        db.add(
            User(
                name="Platform Administrator",
                email=settings.bootstrap_admin_email.lower(),
                password_hash=hash_password(settings.bootstrap_admin_password),
                role=C.ROLE_ADMIN,
                can_approve=True,
            )
        )
        logger.info("Seeded bootstrap administrator %s", settings.bootstrap_admin_email)

    # Validation rules ----------------------------------------------------
    existing_rules = {
        name for name in db.execute(select(ValidationRule.rule_name)).scalars().all()
    }
    for rule_name, description, category, severity in DEFAULT_RULES:
        if rule_name not in existing_rules:
            db.add(
                ValidationRule(
                    rule_name=rule_name,
                    description=description,
                    category=category,
                    severity=severity,
                    is_enabled=True,
                    configuration={},
                )
            )

    # Notification templates ---------------------------------------------
    existing_templates = {
        t.notification_type for t in db.execute(select(NotificationTemplate)).scalars().all()
    }
    for notification_type, (subject, html) in TEMPLATE_BODIES.items():
        if notification_type not in existing_templates:
            db.add(
                NotificationTemplate(
                    notification_type=notification_type,
                    subject_template=subject,
                    html_template=html,
                    is_active=True,
                )
            )

    db.commit()


def init_db() -> None:
    create_tables()
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()


if __name__ == "__main__":  # pragma: no cover
    init_db()
    print("Database initialised.")
