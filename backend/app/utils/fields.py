"""Helpers for reading extracted field values that may be encrypted at rest."""
from __future__ import annotations

from app.core.security import decrypt_value, encrypt_value
from app.models import ExtractedField
from app.services.document_processing.fields import SENSITIVE_FIELDS


def store_field_value(field_name: str, value: str | None) -> str | None:
    if value is None:
        return None
    if field_name in SENSITIVE_FIELDS:
        return encrypt_value(value)
    return value


def read_field_value(field_name: str, stored: str | None) -> str | None:
    if stored is None:
        return None
    if field_name in SENSITIVE_FIELDS:
        return decrypt_value(stored)
    return stored


def effective_value(field: ExtractedField) -> str | None:
    raw = field.corrected_value if field.is_manually_corrected else field.original_extracted_value
    return read_field_value(field.field_name, raw)


def effective_values_for_document(fields: list[ExtractedField]) -> dict[str, str]:
    result: dict[str, str] = {}
    for field in fields:
        value = effective_value(field)
        if value:
            result[field.field_name] = value
    return result
