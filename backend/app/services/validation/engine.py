"""Deterministic cross-document validation engine."""
from __future__ import annotations

import logging
import re

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.core.config import settings
from app.core.security import decrypt_value
from app.models import Document, ExtractedField, Submission, Validation, Vendor
from app.services.audit.service import AuditService
from app.utils.fields import effective_value
from app.utils.normalization import mask_account, mask_pan, names_equivalent

logger = logging.getLogger(__name__)

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-()]{6,19}$")


class ValidationEngine:
    def __init__(self, db: Session, submission: Submission, vendor: Vendor) -> None:
        self.db = db
        self.submission = submission
        self.vendor = vendor
        self.documents: dict[str, Document] = {}
        self.fields: dict[str, dict[str, str]] = {}
        self.confidence: dict[str, dict[str, float]] = {}
        self.results: list[Validation] = []

    # ------------------------------------------------------------------
    def _load_documents(self) -> None:
        stmt = (
            select(Document)
            .where(Document.submission_id == self.submission.id, Document.is_current.is_(True))
            .order_by(Document.uploaded_at)
        )
        for document in self.db.execute(stmt).scalars().all():
            doc_type = document.detected_type or document.document_type
            # Keep the most recent document for each type.
            self.documents[doc_type] = document

        for doc_type, document in self.documents.items():
            fields = self.db.execute(
                select(ExtractedField).where(ExtractedField.document_id == document.id)
            ).scalars().all()
            self.fields[doc_type] = {}
            self.confidence[doc_type] = {}
            for field in fields:
                value = effective_value(field)
                if value:
                    self.fields[doc_type][field.field_name] = value
                    self.confidence[doc_type][field.field_name] = field.confidence_score

    # ------------------------------------------------------------------
    def _add(
        self,
        rule_name: str,
        category: str,
        result: str,
        *,
        severity: str = C.SEVERITY_MEDIUM,
        expected: str | None = None,
        actual: str | None = None,
        explanation: str,
        action: str | None = None,
        sensitive: bool = False,
    ) -> None:
        record = Validation(
            submission_id=self.submission.id,
            rule_name=rule_name,
            validation_category=category,
            result=result,
            severity=severity,
            expected_value=expected,
            actual_value=actual,
            explanation=explanation,
            recommended_action=action,
            is_sensitive=sensitive,
        )
        self.db.add(record)
        self.results.append(record)

    # ------------------------------------------------------------------
    def _vendor_value(self, attr: str) -> str | None:
        encrypted_columns = {
            "pan_number": "pan_number_encrypted",
            "gstin": "gstin_encrypted",
            "bank_account_number": "bank_account_encrypted",
        }
        if attr in encrypted_columns:
            return decrypt_value(getattr(self.vendor, encrypted_columns[attr], None))
        return getattr(self.vendor, attr, None)

    # ------------------------------------------------------------------
    def run(self, duplicate_matches: list[dict] | None = None) -> list[Validation]:
        self.db.execute(delete(Validation).where(Validation.submission_id == self.submission.id))
        self.db.flush()
        self.results = []
        self._load_documents()

        self._check_documents()
        self._check_required_fields()
        self._check_formats()
        self._check_document_quality()
        self._check_cross_document()
        if duplicate_matches is not None:
            self._check_duplicates(duplicate_matches)

        self.db.flush()
        AuditService.log(
            self.db,
            submission_id=self.submission.id,
            event_type="VALIDATION_COMPLETED",
            description=(
                f"Validation engine executed {len(self.results)} rule(s): "
                f"{sum(1 for r in self.results if r.result == C.PASS)} passed, "
                f"{sum(1 for r in self.results if r.result == C.FAIL)} failed, "
                f"{sum(1 for r in self.results if r.result == C.REVIEW_REQUIRED)} need review"
            ),
            metadata={
                "rule_count": len(self.results),
                "results": {r.rule_name: r.result for r in self.results},
            },
        )
        return self.results

    # ------------------------------------------------------------------
    def _check_documents(self) -> None:
        for doc_type in C.MANDATORY_DOCUMENTS:
            label = C.DOCUMENT_LABELS[doc_type]
            document = self.documents.get(doc_type)
            if document is None:
                self._add(
                    f"DOC_REQUIRED_{doc_type}",
                    "DOCUMENTS",
                    C.FAIL,
                    severity=C.SEVERITY_HIGH,
                    expected=f"{label} uploaded",
                    actual="Not uploaded",
                    explanation=f"Mandatory document '{label}' has not been submitted.",
                    action=f"Request {label} from the vendor",
                )
            elif document.processing_status == C.PROC_UNREADABLE:
                self._add(
                    f"DOC_READABLE_{doc_type}",
                    "DOCUMENT_QUALITY",
                    C.REVIEW_REQUIRED,
                    severity=C.SEVERITY_CRITICAL,
                    expected="Readable document",
                    actual="Unreadable / extraction failed",
                    explanation=(
                        f"{label} could not be read. {document.extraction_error or 'Text extraction failed.'}"
                    ),
                    action="Request a clearer copy of the document",
                )
            else:
                self._add(
                    f"DOC_REQUIRED_{doc_type}",
                    "DOCUMENTS",
                    C.PASS,
                    expected=f"{label} uploaded",
                    actual="Uploaded",
                    explanation=f"Mandatory document '{label}' is present.",
                )

    # ------------------------------------------------------------------
    def _check_required_fields(self) -> None:
        missing: list[str] = []
        for attr, label in C.REQUIRED_VENDOR_FIELDS:
            value = self._vendor_value(attr)
            if value is None or str(value).strip() == "":
                missing.append(label)
                self._add(
                    f"FIELD_REQUIRED_{attr.upper()}",
                    "COMPLETENESS",
                    C.FAIL,
                    severity=C.SEVERITY_MEDIUM,
                    expected=f"{label} provided",
                    actual="Missing",
                    explanation=f"Required field '{label}' is missing from the application.",
                    action=f"Request {label} from the vendor",
                )
            else:
                self._add(
                    f"FIELD_REQUIRED_{attr.upper()}",
                    "COMPLETENESS",
                    C.PASS,
                    expected=f"{label} provided",
                    actual="Provided",
                    explanation=f"Required field '{label}' is present.",
                )
        self.submission.missing_fields = missing

    # ------------------------------------------------------------------
    def _check_formats(self) -> None:
        pan = (self._vendor_value("pan_number") or "").upper()
        if pan:
            ok = bool(PAN_RE.match(pan))
            self._add(
                "FORMAT_PAN",
                "FORMAT",
                C.PASS if ok else C.FAIL,
                severity=C.SEVERITY_CRITICAL,
                expected="PAN format ABCDE1234F",
                actual=mask_pan(pan),
                explanation=(
                    "PAN matches the standard 10-character format."
                    if ok
                    else "PAN does not match the standard 10-character format."
                ),
                action=None if ok else "Correct the PAN number",
                sensitive=True,
            )

        gst_registered = bool(self.vendor.gst_registered)
        gstin = (self._vendor_value("gstin") or "").upper()
        if not gst_registered:
            self._add(
                "FORMAT_GSTIN",
                "FORMAT",
                C.NOT_APPLICABLE,
                expected="GSTIN (not applicable)",
                actual="Vendor declared GST-unregistered",
                explanation="Vendor declared that they are not registered for GST; GSTIN check skipped.",
            )
        elif not gstin:
            self._add(
                "FORMAT_GSTIN",
                "FORMAT",
                C.FAIL,
                severity=C.SEVERITY_CRITICAL,
                expected="GSTIN provided",
                actual="Missing",
                explanation="Vendor is marked GST-registered but no GSTIN was provided.",
                action="Request the GSTIN or the GST-unregistered declaration",
            )
        else:
            ok = bool(GSTIN_RE.match(gstin))
            self._add(
                "FORMAT_GSTIN",
                "FORMAT",
                C.PASS if ok else C.FAIL,
                severity=C.SEVERITY_CRITICAL,
                expected="GSTIN format 22ABCDE1234F1Z5",
                actual=gstin[:2] + "***********" + gstin[-2:] if len(gstin) > 4 else gstin,
                explanation=(
                    "GSTIN matches the standard 15-character format."
                    if ok
                    else "GSTIN does not match the standard 15-character format."
                ),
                action=None if ok else "Correct the GSTIN",
                sensitive=True,
            )

        ifsc = (self._vendor_value("ifsc_code") or "").upper()
        if ifsc:
            ok = bool(IFSC_RE.match(ifsc))
            self._add(
                "FORMAT_IFSC",
                "FORMAT",
                C.PASS if ok else C.FAIL,
                severity=C.SEVERITY_CRITICAL,
                expected="IFSC format ABCD0123456",
                actual=ifsc,
                explanation=(
                    "IFSC matches the standard 11-character format."
                    if ok
                    else "IFSC does not match the standard 11-character format."
                ),
                action=None if ok else "Correct the IFSC code",
            )

        account = self._vendor_value("bank_account_number") or ""
        if account:
            ok = bool(re.fullmatch(r"[0-9]{6,34}", account))
            self._add(
                "FORMAT_BANK_ACCOUNT",
                "FORMAT",
                C.PASS if ok else C.FAIL,
                severity=C.SEVERITY_CRITICAL,
                expected="6-34 digit account number",
                actual=mask_account(account),
                explanation=(
                    "Bank account number format is valid."
                    if ok
                    else "Bank account number format is invalid."
                ),
                action=None if ok else "Correct the bank account number",
                sensitive=True,
            )

        email = self.vendor.email or ""
        self._add(
            "FORMAT_EMAIL",
            "FORMAT",
            C.PASS if EMAIL_RE.match(email) else C.FAIL,
            severity=C.SEVERITY_HIGH,
            expected="Valid email address",
            actual=email,
            explanation="Email address format is valid." if EMAIL_RE.match(email) else "Email format is invalid.",
            action=None if EMAIL_RE.match(email) else "Correct the email address",
        )

        phone = self.vendor.phone or ""
        self._add(
            "FORMAT_PHONE",
            "FORMAT",
            C.PASS if PHONE_RE.match(phone) else C.WARNING,
            expected="Valid phone number",
            actual=phone,
            explanation="Phone number format looks valid." if PHONE_RE.match(phone) else "Phone number format looks unusual.",
            action=None if PHONE_RE.match(phone) else "Confirm the phone number",
        )

    # ------------------------------------------------------------------
    def _check_document_quality(self) -> None:
        expected_fields = {
            C.DOC_PAN: ["pan_number", "holder_name"],
            C.DOC_GST: ["gstin", "legal_name"],
            C.DOC_BANK_PROOF: ["account_number", "ifsc_code"],
        }
        for doc_type, fields in expected_fields.items():
            document = self.documents.get(doc_type)
            if not document or document.processing_status == C.PROC_UNREADABLE:
                continue
            label = C.DOCUMENT_LABELS[doc_type]
            extracted = self.fields.get(doc_type, {})
            for field_name in fields:
                if field_name not in extracted:
                    self._add(
                        f"EXTRACT_MISSING_{doc_type}_{field_name.upper()}",
                        "EXTRACTION",
                        C.REVIEW_REQUIRED,
                        severity=C.SEVERITY_HIGH,
                        expected=f"{field_name} extracted from {label}",
                        actual="Not detected",
                        explanation=(
                            f"The {field_name} could not be extracted from {label}. "
                            "The document may be incomplete or of low quality."
                        ),
                        action=f"Inspect {label} manually or request a clearer copy",
                    )
                    continue
                confidence = self.confidence.get(doc_type, {}).get(field_name, 0.0)
                if confidence < settings.low_confidence_threshold:
                    self._add(
                        f"EXTRACT_CONFIDENCE_{doc_type}_{field_name.upper()}",
                        "EXTRACTION",
                        C.REVIEW_REQUIRED,
                        severity=C.SEVERITY_HIGH,
                        expected=f"Confidence >= {settings.low_confidence_threshold:.2f}",
                        actual=f"{confidence:.2f}",
                        explanation=(
                            f"Extraction confidence for {field_name} in {label} is below the "
                            "configured threshold. Manual verification is required."
                        ),
                        action="Verify the extracted value against the original document",
                    )
                elif confidence < 0.8:
                    self._add(
                        f"EXTRACT_CONFIDENCE_{doc_type}_{field_name.upper()}",
                        "EXTRACTION",
                        C.WARNING,
                        expected=f"Confidence >= 0.80",
                        actual=f"{confidence:.2f}",
                        explanation=(
                            f"{field_name} was extracted from {label} with moderate confidence."
                        ),
                        action="Spot-check the extracted value",
                    )

    # ------------------------------------------------------------------
    def _compare_identifier(self, rule: str, form_value: str | None, doc_value: str | None,
                            label: str, doc_label: str, *, sensitive: bool = True) -> None:
        if not doc_value:
            return
        if not form_value:
            return
        if form_value.strip().upper() == doc_value.strip().upper():
            self._add(
                rule,
                "CROSS_DOCUMENT",
                C.PASS,
                expected=f"{label} in registration form",
                actual=f"{doc_value}",
                explanation=f"{label} matches the value extracted from {doc_label}.",
                sensitive=sensitive,
            )
        else:
            self._add(
                rule,
                "CROSS_DOCUMENT",
                C.REVIEW_REQUIRED,
                severity=C.SEVERITY_HIGH,
                expected=f"{label}: {form_value}",
                actual=f"{doc_label}: {doc_value}",
                explanation=(
                    f"{label} in the registration form does not match the value extracted from "
                    f"{doc_label}. This may be an OCR error or a genuine inconsistency."
                ),
                action=f"Compare the form and {doc_label} and confirm the correct value",
                sensitive=sensitive,
            )

    def _compare_names(self, rule: str, form_name: str | None, doc_name: str | None, doc_label: str) -> None:
        if not doc_name:
            return
        if not form_name:
            return
        equivalent, score, exact = names_equivalent(form_name, doc_name, settings.fuzzy_match_threshold)
        if exact:
            self._add(
                rule,
                "CROSS_DOCUMENT",
                C.PASS,
                expected=form_name,
                actual=doc_name,
                explanation=f"Company name matches the value in {doc_label}.",
            )
        elif equivalent:
            self._add(
                rule,
                "CROSS_DOCUMENT",
                C.WARNING,
                severity=C.SEVERITY_MEDIUM,
                expected=form_name,
                actual=doc_name,
                explanation=(
                    f"Company name in the form and {doc_label} are not identical but are "
                    f"{score:.1f}% similar after normalization. Verify legal identity."
                ),
                action="Confirm the legal entity name",
            )
        else:
            self._add(
                rule,
                "CROSS_DOCUMENT",
                C.REVIEW_REQUIRED,
                severity=C.SEVERITY_HIGH,
                expected=form_name,
                actual=doc_name,
                explanation=(
                    f"Company name in the form ({form_name}) does not match {doc_label} "
                    f"({doc_name}); similarity {score:.1f}% is below the configured threshold."
                ),
                action="Investigate the name mismatch before approving",
            )

    def _check_cross_document(self) -> None:
        pan_doc = self.fields.get(C.DOC_PAN, {})
        gst_doc = self.fields.get(C.DOC_GST, {})
        bank_doc = self.fields.get(C.DOC_BANK_PROOF, {})

        form_pan = (self._vendor_value("pan_number") or "").upper()
        form_gstin = (self._vendor_value("gstin") or "").upper()
        form_account = self._vendor_value("bank_account_number") or ""
        form_ifsc = (self._vendor_value("ifsc_code") or "").upper()

        self._compare_identifier(
            "MATCH_PAN_FORM_VS_DOC", form_pan, pan_doc.get("pan_number"), "PAN", "PAN card"
        )
        self._compare_identifier(
            "MATCH_GSTIN_FORM_VS_DOC", form_gstin, gst_doc.get("gstin"), "GSTIN", "GST certificate"
        )
        self._compare_names(
            "MATCH_COMPANY_NAME_FORM_VS_PAN", self.vendor.company_name, pan_doc.get("holder_name"), "the PAN card"
        )
        self._compare_names(
            "MATCH_LEGAL_NAME_FORM_VS_GST",
            self.vendor.company_name,
            gst_doc.get("legal_name") or gst_doc.get("trade_name"),
            "the GST certificate",
        )
        self._compare_names(
            "MATCH_BANK_HOLDER_VS_COMPANY",
            self.vendor.company_name,
            bank_doc.get("account_holder_name"),
            "the bank proof",
        )
        self._compare_identifier(
            "MATCH_BANK_ACCOUNT_FORM_VS_PROOF",
            form_account,
            bank_doc.get("account_number"),
            "Bank account number",
            "bank proof",
        )
        self._compare_identifier(
            "MATCH_BANK_IFSC_FORM_VS_PROOF",
            form_ifsc,
            bank_doc.get("ifsc_code"),
            "IFSC",
            "bank proof",
            sensitive=False,
        )

        # Structural consistency: GSTIN embeds the PAN at positions 3-12.
        if form_gstin and form_pan and GSTIN_RE.match(form_gstin):
            embedded = form_gstin[2:12]
            if embedded == form_pan:
                self._add(
                    "MATCH_GSTIN_PAN_STRUCTURE",
                    "CROSS_DOCUMENT",
                    C.PASS,
                    expected=f"GSTIN embeds PAN {mask_pan(form_pan)}",
                    actual="Consistent",
                    explanation="The PAN embedded in the GSTIN matches the PAN on record.",
                    sensitive=True,
                )
            else:
                self._add(
                    "MATCH_GSTIN_PAN_STRUCTURE",
                    "CROSS_DOCUMENT",
                    C.FAIL,
                    severity=C.SEVERITY_CRITICAL,
                    expected=f"GSTIN embeds PAN {mask_pan(form_pan)}",
                    actual=f"Embeds {mask_pan(embedded)}",
                    explanation=(
                        "The PAN embedded in the GSTIN does not match the PAN provided in the "
                        "registration form. This is a definitive structural inconsistency."
                    ),
                    action="Correct the PAN or GSTIN before resubmission",
                    sensitive=True,
                )

    # ------------------------------------------------------------------
    def _check_duplicates(self, matches: list[dict]) -> None:
        if not matches:
            self._add(
                "DUPLICATE_CHECK",
                "DUPLICATE",
                C.PASS,
                expected="No matching vendor",
                actual="No matches",
                explanation="No existing vendor matched this application's identifiers.",
            )
            return
        for match in matches:
            self._add(
                f"DUPLICATE_{match['reason_code']}",
                "DUPLICATE",
                C.REVIEW_REQUIRED,
                severity=C.SEVERITY_CRITICAL,
                expected="Unique vendor record",
                actual=f"Possible match with {match['existing_application_id']}",
                explanation=match["explanation"],
                action="Investigate the potential duplicate before approving",
            )


def run_validation(
    db: Session, submission: Submission, vendor: Vendor, duplicate_matches: list[dict] | None = None
) -> list[Validation]:
    return ValidationEngine(db, submission, vendor).run(duplicate_matches)
