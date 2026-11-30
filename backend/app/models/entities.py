"""SQLAlchemy ORM models for VendorAboard.

UUIDs are stored as 36-char strings so the same models run on SQLite (local
development) and PostgreSQL (production). JSON columns use SQLAlchemy's
portable JSON type.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import new_uuid
from app.database.session import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="REVIEWER")  # ADMIN | REVIEWER
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    can_approve: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# Vendors
# ---------------------------------------------------------------------------
class Vendor(Base, TimestampMixin):
    __tablename__ = "vendors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    company_name: Mapped[str] = mapped_column(String(300), index=True)
    company_name_normalized: Mapped[str] = mapped_column(String(300), index=True)
    trade_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    business_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registered_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    contact_person: Mapped[str | None] = mapped_column(String(200), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)

    pan_number_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    pan_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    gstin_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    gstin_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    gst_registered: Mapped[bool] = mapped_column(Boolean, default=True)

    bank_account_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    bank_account_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    ifsc_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    bank_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    account_holder_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    account_type: Mapped[str | None] = mapped_column(String(40), nullable=True)

    submissions: Mapped[list["Submission"]] = relationship(back_populates="vendor")


# ---------------------------------------------------------------------------
# Submissions
# ---------------------------------------------------------------------------
class Submission(Base, TimestampMixin):
    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    application_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    vendor_id: Mapped[str] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", index=True)
    submission_version: Mapped[int] = mapped_column(Integer, default=1)
    workflow_state: Mapped[str] = mapped_column(String(30), default="RECEIVED")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_documents: Mapped[list | None] = mapped_column(JSON, default=list)
    missing_fields: Mapped[list | None] = mapped_column(JSON, default=list)
    assigned_reviewer_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)

    vendor: Mapped[Vendor] = relationship(back_populates="submissions")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    validations: Mapped[list["Validation"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["DecisionRecord"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    comments: Mapped[list["ReviewComment"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["EmailNotification"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(40), default="OTHER")
    detected_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(400))
    storage_path: Mapped[str] = mapped_column(String(600))
    mime_type: Mapped[str] = mapped_column(String(120))
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    file_hash: Mapped[str] = mapped_column(String(64), index=True)
    processing_status: Mapped[str] = mapped_column(String(30), default="UPLOADED")
    extraction_status: Mapped[str] = mapped_column(String(30), default="NOT_STARTED")
    extraction_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_method: Mapped[str | None] = mapped_column(String(40), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_document_id: Mapped[str | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )

    submission: Mapped[Submission] = relationship(back_populates="documents")
    extracted_fields: Mapped[list["ExtractedField"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# Extracted fields
# ---------------------------------------------------------------------------
class ExtractedField(Base, TimestampMixin):
    __tablename__ = "extracted_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    field_name: Mapped[str] = mapped_column(String(80), index=True)
    original_extracted_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    extraction_method: Mapped[str] = mapped_column(String(40), default="REGEX")
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    is_manually_corrected: Mapped[bool] = mapped_column(Boolean, default=False)
    corrected_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    document: Mapped[Document] = relationship(back_populates="extracted_fields")

    @property
    def effective_value(self) -> str | None:
        return self.corrected_value if self.is_manually_corrected else self.original_extracted_value


# ---------------------------------------------------------------------------
# Validations
# ---------------------------------------------------------------------------
class Validation(Base):
    __tablename__ = "validations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    rule_name: Mapped[str] = mapped_column(String(120), index=True)
    validation_category: Mapped[str] = mapped_column(String(60))
    result: Mapped[str] = mapped_column(String(30), index=True)  # PASS/FAIL/WARNING/REVIEW_REQUIRED/NOT_APPLICABLE
    severity: Mapped[str] = mapped_column(String(20), default="MEDIUM")
    expected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    actual_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    submission: Mapped[Submission] = relationship(back_populates="validations")


# ---------------------------------------------------------------------------
# Decision records
# ---------------------------------------------------------------------------
class DecisionRecord(Base):
    __tablename__ = "decision_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    previous_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str] = mapped_column(String(30))
    decision_reason: Mapped[list | None] = mapped_column(JSON, default=list)
    successful_checks: Mapped[list | None] = mapped_column(JSON, default=list)
    failed_checks: Mapped[list | None] = mapped_column(JSON, default=list)
    warnings: Mapped[list | None] = mapped_column(JSON, default=list)
    missing_documents: Mapped[list | None] = mapped_column(JSON, default=list)
    missing_fields: Mapped[list | None] = mapped_column(JSON, default=list)
    next_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_matches: Mapped[list | None] = mapped_column(JSON, default=list)
    decision_source: Mapped[str] = mapped_column(String(20), default="AUTOMATED")
    decided_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    submission: Mapped[Submission] = relationship(back_populates="decisions")


# ---------------------------------------------------------------------------
# Review comments
# ---------------------------------------------------------------------------
class ReviewComment(Base):
    __tablename__ = "review_comments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    comment: Mapped[str] = mapped_column(Text)
    comment_type: Mapped[str] = mapped_column(String(40), default="GENERAL")
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    submission: Mapped[Submission] = relationship(back_populates="comments")


# ---------------------------------------------------------------------------
# Audit logs
# ---------------------------------------------------------------------------
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str | None] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    actor_type: Mapped[str] = mapped_column(String(20), default="SYSTEM")  # SYSTEM/USER/VENDOR
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    actor_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_metadata: Mapped[dict | None] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)

    submission: Mapped[Submission | None] = relationship(back_populates="audit_logs")


# ---------------------------------------------------------------------------
# Email notifications
# ---------------------------------------------------------------------------
class EmailNotification(Base):
    __tablename__ = "email_notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    recipient_email: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(300))
    notification_type: Mapped[str] = mapped_column(String(60), index=True)
    html_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(20), default="PENDING")
    provider: Mapped[str] = mapped_column(String(30), default="dev")
    provider_message_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_key: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    submission: Mapped[Submission] = relationship(back_populates="notifications")

    __table_args__ = (UniqueConstraint("submission_id", "event_key", name="uq_notification_event"),)


# ---------------------------------------------------------------------------
# Notification templates
# ---------------------------------------------------------------------------
class NotificationTemplate(Base, TimestampMixin):
    __tablename__ = "notification_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    notification_type: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    subject_template: Mapped[str] = mapped_column(String(300))
    html_template: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


# ---------------------------------------------------------------------------
# Application access tokens (vendor tracking)
# ---------------------------------------------------------------------------
class ApplicationAccessToken(Base):
    __tablename__ = "application_access_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# ---------------------------------------------------------------------------
# Validation rules (configurable)
# ---------------------------------------------------------------------------
class ValidationRule(Base, TimestampMixin):
    __tablename__ = "validation_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    rule_name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(20), default="MEDIUM")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    configuration: Mapped[dict | None] = mapped_column(JSON, default=dict)


# ---------------------------------------------------------------------------
# Information requests (vendor-facing follow-ups)
# ---------------------------------------------------------------------------
class InformationRequest(Base):
    __tablename__ = "information_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    requested_documents: Mapped[list | None] = mapped_column(JSON, default=list)
    requested_fields: Mapped[list | None] = mapped_column(JSON, default=list)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


Index("ix_submissions_status_submitted", Submission.status, Submission.submitted_at)
Index("ix_documents_submission_type", Document.submission_id, Document.document_type)


class AppSetting(Base, TimestampMixin):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
