"""Shared domain constants."""
from __future__ import annotations

APPROVED = "APPROVED"
PENDING = "PENDING"
REJECTED = "REJECTED"
REQUIRES_REVIEW = "REQUIRES_REVIEW"

FINAL_STATUSES = [APPROVED, PENDING, REJECTED, REQUIRES_REVIEW]

PASS = "PASS"
FAIL = "FAIL"
WARNING = "WARNING"
REVIEW_REQUIRED = "REVIEW_REQUIRED"
NOT_APPLICABLE = "NOT_APPLICABLE"

# Document types
DOC_PAN = "PAN"
DOC_GST = "GST_CERTIFICATE"
DOC_BANK_PROOF = "BANK_PROOF"
DOC_REG_FORM = "REGISTRATION_FORM"
DOC_OTHER = "OTHER"

DOCUMENT_TYPES = [DOC_PAN, DOC_GST, DOC_BANK_PROOF, DOC_REG_FORM, DOC_OTHER]
MANDATORY_DOCUMENTS = [DOC_PAN, DOC_GST, DOC_BANK_PROOF]

DOCUMENT_LABELS = {
    DOC_PAN: "PAN Card",
    DOC_GST: "GST Registration Certificate",
    DOC_BANK_PROOF: "Cancelled Cheque / Bank Proof",
    DOC_REG_FORM: "Vendor Registration Form",
    DOC_OTHER: "Other Supporting Document",
}

# Processing / extraction states
PROC_PENDING = "UPLOADED"
PROC_PROCESSING = "PROCESSING"
PROC_COMPLETED = "COMPLETED"
PROC_FAILED = "FAILED"
PROC_UNREADABLE = "UNREADABLE"

EXTRACT_OK = "EXTRACTED"
EXTRACT_LOW = "LOW_CONFIDENCE"
EXTRACT_FAILED = "FAILED"

# Roles
ROLE_ADMIN = "ADMIN"
ROLE_REVIEWER = "REVIEWER"

# Notification types
NOTIF_SUBMITTED = "APPLICATION_SUBMITTED"
NOTIF_APPROVED = "APPLICATION_APPROVED"
NOTIF_PENDING = "ADDITIONAL_INFORMATION_REQUIRED"
NOTIF_REJECTED = "APPLICATION_REJECTED"
NOTIF_REVIEW = "APPLICATION_REQUIRES_REVIEW"
NOTIF_INFO_RECEIVED = "ADDITIONAL_INFORMATION_RECEIVED"
NOTIF_REPROCESSED = "APPLICATION_REPROCESSED"

NOTIFICATION_TYPES = [
    NOTIF_SUBMITTED,
    NOTIF_APPROVED,
    NOTIF_PENDING,
    NOTIF_REJECTED,
    NOTIF_REVIEW,
    NOTIF_INFO_RECEIVED,
    NOTIF_REPROCESSED,
]

SEVERITY_CRITICAL = "CRITICAL"
SEVERITY_HIGH = "HIGH"
SEVERITY_MEDIUM = "MEDIUM"
SEVERITY_LOW = "LOW"

# Required vendor fields for completeness checks
REQUIRED_VENDOR_FIELDS = [
    ("company_name", "Legal Company Name"),
    ("business_type", "Business Type"),
    ("registered_address", "Registered Address"),
    ("country", "Country"),
    ("state", "State"),
    ("city", "City"),
    ("postal_code", "Postal Code"),
    ("contact_person", "Contact Person"),
    ("designation", "Designation"),
    ("email", "Email Address"),
    ("phone", "Phone Number"),
    ("pan_number", "PAN Number"),
    ("bank_name", "Bank Name"),
    ("account_holder_name", "Account Holder Name"),
    ("bank_account_number", "Bank Account Number"),
    ("ifsc_code", "IFSC Code"),
    ("account_type", "Account Type"),
]
