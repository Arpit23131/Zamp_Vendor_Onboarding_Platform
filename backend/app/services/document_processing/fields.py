"""Document classification and structured field extraction."""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.core import constants as C

PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
GSTIN_RE = re.compile(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z])\b")
IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
ACCOUNT_RE = re.compile(r"\b([0-9]{9,18})\b")
EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})\b")
PHONE_RE = re.compile(r"\b(\+?[0-9][0-9\s\-()]{8,17})\b")
DATE_RE = re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b")

_KNOWN_BANKS = (
    "State Bank of India",
    "HDFC Bank",
    "ICICI Bank",
    "Axis Bank",
    "Kotak Mahindra Bank",
    "Punjab National Bank",
    "Bank of Baroda",
    "Canara Bank",
    "Union Bank of India",
    "Bank of India",
    "Central Bank of India",
    "Indian Bank",
    "IDBI Bank",
    "Yes Bank",
    "IndusInd Bank",
    "Federal Bank",
    "IDFC First Bank",
    "South Indian Bank",
)

SENSITIVE_FIELDS = {
    "pan_number",
    "gstin",
    "account_number",
    "ifsc_code",
    "email",
    "phone",
}

FIELD_LABELS = {
    "pan_number": "PAN Number",
    "holder_name": "PAN Holder Name",
    "legal_name": "Legal Name",
    "trade_name": "Trade Name",
    "gstin": "GSTIN",
    "registration_status": "GST Registration Status",
    "address": "Registered Address",
    "account_holder_name": "Account Holder Name",
    "account_number": "Account Number",
    "ifsc_code": "IFSC Code",
    "bank_name": "Bank Name",
    "company_name": "Company Name",
    "email": "Email",
    "phone": "Phone",
    "father_name": "Father's Name",
    "dob": "Date of Birth",
}


@dataclass
class ExtractedValue:
    value: str | None
    confidence: float
    method: str = "REGEX"

    @property
    def sensitive(self) -> bool:
        return False


def normalize_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    # Common OCR confusions that break identifier formats.
    text = re.sub(r"[ \t]+", " ", text)
    return text


def _lines(text: str) -> list[str]:
    return [line.strip() for line in normalize_text(text).splitlines() if line.strip()]


def _label_value(lines: list[str], labels: list[str]) -> tuple[str | None, int]:
    """Find ``Label: value`` or the line following a bare label."""
    for index, line in enumerate(lines):
        lowered = line.lower()
        for label in labels:
            if label.lower() not in lowered:
                continue
            # Same-line value
            match = re.search(re.escape(label) + r"\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
            if match:
                value = _clean_value(match.group(1))
                if value:
                    return value, index
            # Strip the label plus any trailing qualifier ("Trade Name, if any").
            remainder = re.sub(re.escape(label), "", line, count=1, flags=re.IGNORECASE)
            remainder = remainder.strip(" :-,;.")
            remainder = re.sub(
                r"^(?:if any|if applicable|optional)\b[ :,.\-]*", "", remainder, flags=re.IGNORECASE
            ).strip(" :-,;.")

            # Line is *only* the label (e.g. "Legal Name") -> value sits on the next line.
            # Requiring the whole line means "HDFC BANK" is not read as a bare "Bank" label.
            if not remainder:
                if index + 1 < len(lines):
                    value = _clean_value(lines[index + 1])
                    if value:
                        return value, index + 1
                continue

            # Value follows the label on the same line without a separator.
            value = _clean_value(remainder)
            if value and len(value) > 2:
                return value, index
    return None, -1


def _clean_value(value: str) -> str | None:
    value = value.strip().strip(" :|,;-.")
    # Drop list numbering that precedes a label ("4, Address of ...").
    value = re.sub(r"^\d{1,2}[.,)]\s*", "", value)
    value = re.sub(r"\s{2,}", " ", value)
    if not value or len(value) < 2:
        return None
    if value.lower() in {"name", "na", "n/a", "nil"}:
        return None
    # Labels such as "Legal Name of Registered Person" leave connector residue:
    # "of Registered Person ACME PVT LTD" -> "ACME PVT LTD".
    value = re.sub(r"^(?:of|the|is)\s+", "", value, flags=re.I)
    value = re.sub(
        r"^(?:registered person|registered business|principal place of business|"
        r"place of business|registered office)\b[\s:,\-]*",
        "",
        value,
        flags=re.I,
    ).strip()
    if not value or len(value) < 2:
        return None
    # Trim trailing boilerplate labels on the same line.
    value = re.split(r"\s{2,}(?:father|date of birth|dob|pan|gstin|address)\b", value, flags=re.I)[0]
    return value.strip() or None


def _confidence(base: float, ocr_confidence: float, method: str) -> float:
    if method in {"PDF_TEXT", "REGEX"}:
        return round(min(base, 0.99), 2)
    # OCR-derived values are discounted by the OCR engine's own confidence.
    adjusted = base * max(0.45, min(1.0, ocr_confidence / 0.85))
    return round(min(adjusted, 0.96), 2)


def classify_document(text: str, declared_type: str | None) -> str:
    lowered = normalize_text(text).lower()
    scores = {C.DOC_PAN: 0, C.DOC_GST: 0, C.DOC_BANK_PROOF: 0, C.DOC_REG_FORM: 0}
    keywords = {
        C.DOC_PAN: ["income tax", "permanent account number", "pan card", "pan number"],
        C.DOC_GST: ["goods and services tax", "gstin", "registration certificate", "gst certificate"],
        C.DOC_BANK_PROOF: [
            "account number",
            "ifsc",
            "cancelled cheque",
            "cheque",
            "account payee",
            "bank statement",
            "account holder",
        ],
        C.DOC_REG_FORM: ["vendor registration", "registration form", "vendor application"],
    }
    for doc_type, words in keywords.items():
        for word in words:
            if word in lowered:
                scores[doc_type] += 2 if " " in word else 1

    best_type, best_score = None, 0
    for doc_type, score in scores.items():
        if score > best_score:
            best_type, best_score = doc_type, score

    if best_score < 2:
        return declared_type or C.DOC_OTHER
    if declared_type and declared_type != C.DOC_OTHER and scores.get(declared_type, 0) >= best_score - 1:
        return declared_type
    return best_type


_PAN_NAME_LABELS = ("father", "date of birth", "dob", "signature", "income tax",
                    "permanent account", "govt", "government", "name")


def _pan_name_candidate(value: str | None) -> str | None:
    """Reject bilingual label residue (``aa / Name``) and keep real names."""
    if not value:
        return None
    value = value.strip(" :|,;-.Â·")
    if not value or "/" in value:
        return None
    lowered = value.lower()
    if any(label in lowered for label in _PAN_NAME_LABELS):
        return None
    if PAN_RE.search(value.upper()) or re.search(r"\d{3,}", value):
        return None
    if not re.search(r"[A-Za-z]{3,}", value):
        return None
    return value


def _pan_fields(text: str, method: str, ocr_conf: float) -> dict[str, ExtractedValue]:
    fields: dict[str, ExtractedValue] = {}
    lines = _lines(text)
    normalized = normalize_text(text)
    pan_match = PAN_RE.search(normalized)
    pan_index = -1
    if pan_match:
        fields["pan_number"] = ExtractedValue(pan_match.group(1), _confidence(0.97, ocr_conf, method), method)
        for index, line in enumerate(lines):
            if pan_match.group(1) in line.upper():
                pan_index = index
                break

    # Name: a clean labelled value, else the first name-like line after the PAN.
    name = _pan_name_candidate(_label_value(lines, ["Name", "à¤¨à¤¾à¤®"])[0])
    if not name:
        start = pan_index + 1 if pan_index >= 0 else 0
        for line in lines[start : start + 6]:
            name = _pan_name_candidate(line)
            if name:
                break
    if not name:
        for index, line in enumerate(lines):
            if re.search(r"permanent account number", line, re.I) and index + 1 < len(lines):
                name = _pan_name_candidate(lines[index + 1])
                if name:
                    break
    if name:
        fields["holder_name"] = ExtractedValue(name, _confidence(0.9, ocr_conf, method), method)

    # Father's name: the first clean name after the "Father's Name" label.
    for index, line in enumerate(lines):
        if "father" not in line.lower():
            continue
        for candidate in lines[index : index + 4]:
            father = _pan_name_candidate(candidate)
            if father:
                fields["father_name"] = ExtractedValue(
                    father, _confidence(0.85, ocr_conf, method), method
                )
                break
        break

    # Date of birth: labelled value first, then the first standalone date.
    dob = _label_value(lines, ["Date of Birth", "DOB"])[0]
    if not dob or not DATE_RE.search(dob):
        match = DATE_RE.search(normalized)
        dob = match.group(0) if match else None
    if dob:
        fields["dob"] = ExtractedValue(dob, _confidence(0.85, ocr_conf, method), method)
    return fields


def _gst_fields(text: str, method: str, ocr_conf: float) -> dict[str, ExtractedValue]:
    fields: dict[str, ExtractedValue] = {}
    lines = _lines(text)
    gstin_match = GSTIN_RE.search(normalize_text(text).upper())
    if gstin_match:
        fields["gstin"] = ExtractedValue(gstin_match.group(1), _confidence(0.97, ocr_conf, method), method)

    legal, _ = _label_value(lines, ["Legal Name", "Legal Name of Business"])
    if legal:
        fields["legal_name"] = ExtractedValue(legal, _confidence(0.9, ocr_conf, method), method)

    trade, _ = _label_value(lines, ["Trade Name", "Trade Name of Business"])
    if trade:
        fields["trade_name"] = ExtractedValue(trade, _confidence(0.88, ocr_conf, method), method)

    status, _ = _label_value(lines, ["Registration Status", "Status"])
    if status:
        fields["registration_status"] = ExtractedValue(
            status, _confidence(0.85, ocr_conf, method), method
        )

    address, _ = _label_value(lines, ["Address", "Registered Address", "Principal Place of Business"])
    if address:
        fields["address"] = ExtractedValue(address, _confidence(0.8, ocr_conf, method), method)
    return fields


def _bank_fields(text: str, method: str, ocr_conf: float) -> dict[str, ExtractedValue]:
    fields: dict[str, ExtractedValue] = {}
    lines = _lines(text)
    holder, _ = _label_value(
        lines,
        [
            "Account Holder Name",
            "Account Holder",
            "Account Name",
            "Beneficiary Name",
            "Name",
        ],
    )
    if holder:
        fields["account_holder_name"] = ExtractedValue(
            holder, _confidence(0.88, ocr_conf, method), method
        )

    account, _ = _label_value(lines, ["Account Number", "A/C No", "Account No"])
    if not account:
        numbers = [m.group(1) for m in ACCOUNT_RE.finditer(normalize_text(text))]
        numbers = [n for n in numbers if len(n) >= 9]
        if numbers:
            account = max(numbers, key=len)
    if account:
        account = re.sub(r"\D", "", account)
        fields["account_number"] = ExtractedValue(account, _confidence(0.85, ocr_conf, method), method)

    ifsc_match = IFSC_RE.search(normalize_text(text).upper())
    if ifsc_match:
        fields["ifsc_code"] = ExtractedValue(ifsc_match.group(1), _confidence(0.95, ocr_conf, method), method)

    bank, _ = _label_value(lines, ["Bank Name"])
    if not bank:
        # Cheques rarely label the bank; match well-known names instead of
        # letting "State Bank of India" be parsed as a bare "Bank" label.
        for known in _KNOWN_BANKS:
            if re.search(rf"\b{re.escape(known)}\b", text, re.I):
                bank = known
                break
    if not bank:
        for line in lines:
            cleaned = re.sub(r"[^A-Za-z&.' ]", " ", line).strip()
            if re.fullmatch(
                r"(?:[A-Za-z&.']+\s+){0,3}[A-Za-z&.']*[Bb]ank(?:\s+of\s+[A-Za-z ]+)?",
                cleaned,
            ) and len(cleaned) <= 60:
                bank = cleaned
                break
    if bank and len(bank) > 2 and not re.search(r"ifsc|account|branch|cheque", bank, re.I):
        fields["bank_name"] = ExtractedValue(bank, _confidence(0.82, ocr_conf, method), method)
    return fields


def _reg_form_fields(text: str, method: str, ocr_conf: float) -> dict[str, ExtractedValue]:
    fields: dict[str, ExtractedValue] = {}
    lines = _lines(text)
    company, _ = _label_value(lines, ["Company Name", "Legal Company Name", "Company"])
    if company:
        fields["company_name"] = ExtractedValue(company, _confidence(0.88, ocr_conf, method), method)
    fields.update({k: v for k, v in _pan_fields(text, method, ocr_conf).items() if k == "pan_number"})
    fields.update({k: v for k, v in _gst_fields(text, method, ocr_conf).items() if k == "gstin"})
    fields.update({k: v for k, v in _bank_fields(text, method, ocr_conf).items() if k in {"account_number", "ifsc_code"}})

    email_match = EMAIL_RE.search(text)
    if email_match:
        fields["email"] = ExtractedValue(email_match.group(1), _confidence(0.9, ocr_conf, method), method)
    phone_match = PHONE_RE.search(text)
    if phone_match:
        phone = re.sub(r"[^0-9+]", "", phone_match.group(1))
        if len(re.sub(r"\D", "", phone)) >= 8:
            fields["phone"] = ExtractedValue(phone, _confidence(0.7, ocr_conf, method), method)
    return fields


def extract_fields(
    document_type: str, text: str, *, method: str, ocr_confidence: float = 0.0
) -> dict[str, ExtractedValue]:
    if not text.strip():
        return {}
    if document_type == C.DOC_PAN:
        fields = _pan_fields(text, method, ocr_confidence)
    elif document_type == C.DOC_GST:
        fields = _gst_fields(text, method, ocr_confidence)
    elif document_type == C.DOC_BANK_PROOF:
        fields = _bank_fields(text, method, ocr_confidence)
    elif document_type == C.DOC_REG_FORM:
        fields = _reg_form_fields(text, method, ocr_confidence)
    else:
        fields = {}
        for extractor in (_pan_fields, _gst_fields):
            fields.update(extractor(text, method, ocr_confidence))

    # Record the extraction method actually used for traceability.
    for value in fields.values():
        value.method = method
    return fields
