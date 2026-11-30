"""Pydantic request/response schemas."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str = "REVIEWER"
    can_approve: bool = True

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if v.upper() not in {"ADMIN", "REVIEWER"}:
            raise ValueError("role must be ADMIN or REVIEWER")
        return v.upper()


class UserUpdate(BaseModel):
    name: str | None = None
    role: str | None = None
    is_active: bool | None = None
    can_approve: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# Vendor registration
# ---------------------------------------------------------------------------
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-()]{6,19}$")


class VendorRegisterRequest(BaseModel):
    # Company
    company_name: str = Field(min_length=2, max_length=300)
    trade_name: str | None = Field(default=None, max_length=300)
    business_type: str = Field(min_length=2, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    registered_address: str = Field(min_length=5, max_length=1000)
    country: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    city: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)
    website: str | None = Field(default=None, max_length=255)
    # Contact
    contact_person: str = Field(min_length=2, max_length=200)
    designation: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=40)
    # Tax
    pan_number: str
    gstin: str | None = None
    gst_registered: bool = True
    gst_declaration: str | None = None
    # Bank
    account_holder_name: str = Field(min_length=2, max_length=300)
    bank_name: str = Field(min_length=2, max_length=200)
    bank_account_number: str = Field(min_length=6, max_length=34)
    ifsc_code: str
    account_type: str = Field(default="CURRENT", max_length=40)

    @field_validator("pan_number")
    @classmethod
    def _pan(cls, v: str) -> str:
        v = v.strip().upper()
        if not PAN_RE.match(v):
            raise ValueError("PAN must match the format ABCDE1234F")
        return v

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        v = v.strip().upper()
        if not GSTIN_RE.match(v):
            raise ValueError("GSTIN must be a valid 15-character GSTIN")
        return v

    @field_validator("ifsc_code")
    @classmethod
    def _ifsc(cls, v: str) -> str:
        v = v.strip().upper()
        if not IFSC_RE.match(v):
            raise ValueError("IFSC must match the format ABCD0123456")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        v = v.strip()
        if not PHONE_RE.match(v):
            raise ValueError("Enter a valid phone number")
        return v

    @field_validator("bank_account_number")
    @classmethod
    def _account(cls, v: str) -> str:
        v = re.sub(r"\s+", "", v)
        if not re.fullmatch(r"[0-9]{6,34}", v):
            raise ValueError("Bank account number must be 6-34 digits")
        return v


class VendorUpdateRequest(BaseModel):
    company_name: str | None = None
    trade_name: str | None = None
    business_type: str | None = None
    registered_address: str | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    postal_code: str | None = None
    contact_person: str | None = None
    designation: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    pan_number: str | None = None
    gstin: str | None = None
    gst_registered: bool | None = None
    account_holder_name: str | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    ifsc_code: str | None = None
    account_type: str | None = None


# ---------------------------------------------------------------------------
# Review actions
# ---------------------------------------------------------------------------
class ReviewDecisionRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)
    override: bool = False


class RequestInformationRequest(BaseModel):
    message: str = Field(min_length=5, max_length=2000)
    documents: list[str] = Field(default_factory=list)
    fields: list[str] = Field(default_factory=list)


class CommentRequest(BaseModel):
    comment: str = Field(min_length=1, max_length=4000)
    is_internal: bool = True


class FieldCorrectionRequest(BaseModel):
    corrected_value: str = Field(min_length=0, max_length=500)
    reason: str | None = Field(default=None, max_length=1000)


class SendNotificationRequest(BaseModel):
    notification_type: str
    message: str | None = None


class ValidationRuleUpdate(BaseModel):
    is_enabled: bool | None = None
    severity: str | None = None
    configuration: dict[str, Any] | None = None


class NotificationSettingsUpdate(BaseModel):
    support_email: EmailStr | None = None
    frontend_url: str | None = None
    email_provider: str | None = None


class SubmissionCreate(BaseModel):
    vendor_id: str


class Pagination(BaseModel):
    page: int = 1
    page_size: int = 20


class TrackDocumentUpload(BaseModel):
    document_type: str


def serialize_dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
