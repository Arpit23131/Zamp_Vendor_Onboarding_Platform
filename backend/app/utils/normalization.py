"""Normalization helpers for names and identifiers."""
from __future__ import annotations

import re

from rapidfuzz import fuzz

LEGAL_SUFFIXES = [
    "private limited",
    "pvt ltd",
    "pvt. ltd.",
    "pvt limited",
    "limited",
    "ltd",
    "llp",
    "l.l.p",
    "inc",
    "incorporated",
    "corporation",
    "corp",
    "company",
    "co",
    "plc",
    "gmbh",
    "pvt",
]


def normalize_company_name(name: str | None) -> str:
    if not name:
        return ""
    value = name.lower().strip()
    value = re.sub(r"[^a-z0-9&\s]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    changed = True
    while changed:
        changed = False
        for suffix in LEGAL_SUFFIXES:
            if value.endswith(" " + suffix):
                value = value[: -(len(suffix) + 1)].strip()
                changed = True
    return value


def name_similarity(a: str | None, b: str | None) -> float:
    na, nb = normalize_company_name(a), normalize_company_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 100.0
    return max(
        fuzz.token_sort_ratio(na, nb),
        fuzz.token_set_ratio(na, nb),
        fuzz.partial_ratio(na, nb) * 0.97,
    )


def names_equivalent(a: str | None, b: str | None, threshold: float = 88.0) -> tuple[bool, float, bool]:
    """Return (equivalent, score, exact_normalized_match)."""
    na, nb = normalize_company_name(a), normalize_company_name(b)
    if not na or not nb:
        return False, 0.0, False
    exact = na == nb
    score = 100.0 if exact else name_similarity(a, b)
    return (exact or score >= threshold), score, exact


def mask_identifier(value: str | None, visible: int = 4) -> str:
    if not value:
        return "—"
    value = str(value)
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]


def mask_pan(value: str | None) -> str:
    if not value or len(value) < 6:
        return mask_identifier(value, 2)
    return f"{value[:2]}***{value[-3:]}"


def mask_account(value: str | None) -> str:
    return mask_identifier(value, 4)


def digits_only(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")
