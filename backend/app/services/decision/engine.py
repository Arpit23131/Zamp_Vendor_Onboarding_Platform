"""Deterministic, explainable decision engine.

An LLM never influences this logic. Every outcome is derived from stored
validation results, document completeness and duplicate detection output.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.core import constants as C
from app.models import Validation


@dataclass
class DecisionResult:
    status: str
    reasons: list[str] = field(default_factory=list)
    successful_checks: list[str] = field(default_factory=list)
    failed_checks: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    missing_documents: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    next_action: str = ""

    def summary(self) -> str:
        if self.reasons:
            return self.reasons[0]
        return "All mandatory checks passed."


def decide(
    validations: list[Validation],
    *,
    missing_documents: list[str],
    missing_fields: list[str],
    duplicate_matches: list[dict] | None = None,
) -> DecisionResult:
    result = DecisionResult(
        status=C.PENDING,
        missing_documents=list(missing_documents),
        missing_fields=list(missing_fields),
    )

    critical_failures = [
        v
        for v in validations
        if v.result == C.FAIL
        and v.severity == C.SEVERITY_CRITICAL
        and v.validation_category != "DOCUMENTS"
    ]
    review_items = [v for v in validations if v.result == C.REVIEW_REQUIRED]
    failed = [v for v in validations if v.result == C.FAIL]
    warnings = [v for v in validations if v.result == C.WARNING]
    passed = [v for v in validations if v.result == C.PASS]

    result.successful_checks = [f"{v.rule_name}: {v.explanation}" for v in passed]
    result.failed_checks = [f"{v.rule_name}: {v.explanation}" for v in failed]
    result.warnings = [f"{v.rule_name}: {v.explanation}" for v in warnings]

    if critical_failures:
        result.status = C.REJECTED
        result.reasons = [v.explanation for v in critical_failures]
        result.next_action = (
            "The application contains definitive data failures. The vendor must correct the "
            "identified information and submit a new application."
        )
        return result

    if review_items:
        result.status = C.REQUIRES_REVIEW
        result.reasons = [v.explanation for v in review_items]
        if duplicate_matches:
            result.reasons.insert(
                0,
                "Potential duplicate vendor detected: "
                + ", ".join(m["existing_application_id"] for m in duplicate_matches),
            )
        result.next_action = (
            "A reviewer must verify the flagged information, documents or duplicate matches "
            "before a final decision can be issued."
        )
        return result

    if missing_documents or missing_fields:
        result.status = C.PENDING
        reasons: list[str] = []
        if missing_documents:
            reasons.append(
                "Missing document(s): "
                + ", ".join(C.DOCUMENT_LABELS.get(d, d) for d in missing_documents)
            )
        if missing_fields:
            reasons.append("Missing information: " + ", ".join(missing_fields))
        result.reasons = reasons
        if missing_documents:
            result.next_action = (
                "Request the missing document(s) from the vendor: "
                + ", ".join(C.DOCUMENT_LABELS.get(d, d) for d in missing_documents)
            )
        else:
            result.next_action = "Request the missing information from the vendor."
        return result

    result.status = C.APPROVED
    result.reasons = [
        "All mandatory documents are present, all required fields are complete and every "
        "critical validation rule passed."
    ]
    result.next_action = "Proceed with vendor onboarding and issue the vendor code."
    return result
