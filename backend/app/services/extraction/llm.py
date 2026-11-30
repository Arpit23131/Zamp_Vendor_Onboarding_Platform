"""Optional LLM-assisted extraction.

The LLM only ever *suggests* field values. Its output is stored with method
"LLM" and capped confidence, and it can never approve or reject a vendor.
When no API key is configured every function degrades to a no-op.
"""
from __future__ import annotations

import json
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_FIELDS = {
    "pan_number",
    "holder_name",
    "legal_name",
    "trade_name",
    "gstin",
    "registration_status",
    "address",
    "account_holder_name",
    "account_number",
    "ifsc_code",
    "bank_name",
    "company_name",
    "email",
    "phone",
}


def is_enabled() -> bool:
    return bool(settings.llm_api_key)


def suggest_fields(document_type: str, text: str) -> dict[str, str]:
    """Return suggested fields or {} when unavailable. Never raises."""
    if not is_enabled() or not text.strip():
        return {}
    prompt = (
        "Extract structured fields from the document text below. "
        f"Document type: {document_type}. "
        "Return ONLY a JSON object using these keys when present: "
        f"{sorted(ALLOWED_FIELDS)}. Do not invent values. Use null for unknown."
    )
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": "You extract fields from documents. Output JSON only."},
                    {"role": "user", "content": f"{prompt}\n\n---\n{text[:6000]}"},
                ],
                "response_format": {"type": "json_object"},
            },
            timeout=25.0,
        )
        if response.status_code >= 400:
            logger.warning("LLM extraction failed: %s", response.status_code)
            return {}
        content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        return {
            key: str(value)
            for key, value in data.items()
            if key in ALLOWED_FIELDS and value not in (None, "", "null")
        }
    except Exception as exc:  # noqa: BLE001 - optional integration must never break the pipeline
        logger.warning("LLM extraction unavailable: %s", exc)
        return {}


def explain(text: str) -> str | None:
    """Optional natural-language explanation. Returns None when unavailable."""
    if not is_enabled():
        return None
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "temperature": 0.2,
                "messages": [
                    {
                        "role": "system",
                        "content": "You explain vendor verification outcomes to procurement staff in 2 sentences.",
                    },
                    {"role": "user", "content": text[:3000]},
                ],
            },
            timeout=20.0,
        )
        if response.status_code >= 400:
            return None
        return response.json()["choices"][0]["message"]["content"].strip()
    except Exception:  # noqa: BLE001
        return None
