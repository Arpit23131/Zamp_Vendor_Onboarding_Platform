"""Unit tests for document extraction and validation rules (no HTTP)."""
from __future__ import annotations

import pytest

from app.core import constants as C
from app.services.document_processing.fields import classify_document, extract_fields
from app.services.document_processing.text_extract import extract_text
from app.services.demo_data import bank_pdf, gst_pdf, pan_pdf
from app.services.validation.engine import PAN_RE, GSTIN_RE, IFSC_RE


def test_pan_pdf_extraction():
    data = pan_pdf("ABCDE1234F", "ABC TECHNOLOGIES PVT LTD")
    extraction = extract_text(data, "application/pdf")
    assert extraction.method == "PDF_TEXT"
    assert extraction.readable
    assert "ABCDE1234F" in extraction.text

    fields = extract_fields(C.DOC_PAN, extraction.text, method=extraction.method)
    assert fields["pan_number"].value == "ABCDE1234F"
    assert fields["holder_name"].value == "ABC TECHNOLOGIES PVT LTD"
    assert fields["pan_number"].confidence >= 0.9


def test_gst_pdf_extraction():
    data = gst_pdf("07ABCDE1234F1Z5", "ABC TECHNOLOGIES PVT LTD", "ABC TECH")
    extraction = extract_text(data, "application/pdf")
    fields = extract_fields(C.DOC_GST, extraction.text, method=extraction.method)
    assert fields["gstin"].value == "07ABCDE1234F1Z5"
    assert fields["legal_name"].value == "ABC TECHNOLOGIES PVT LTD"
    assert fields["trade_name"].value == "ABC TECH"


def test_bank_pdf_extraction():
    data = bank_pdf("ABC TECHNOLOGIES PVT LTD", "123456789012", "HDFC0001234")
    extraction = extract_text(data, "application/pdf")
    fields = extract_fields(C.DOC_BANK_PROOF, extraction.text, method=extraction.method)
    assert fields["account_number"].value == "123456789012"
    assert fields["ifsc_code"].value == "HDFC0001234"
    assert "ABC TECHNOLOGIES" in fields["account_holder_name"].value.upper()


def test_document_classification():
    pan_text = "INCOME TAX DEPARTMENT\nPermanent Account Number Card\nABCDE1234F"
    assert classify_document(pan_text, None) == C.DOC_PAN
    gst_text = "GOODS AND SERVICES TAX\nGSTIN: 07ABCDE1234F1Z5\nLegal Name: ABC"
    assert classify_document(gst_text, None) == C.DOC_GST
    bank_text = "CANCELLED CHEQUE\nAccount Number: 123456789012\nIFSC Code: HDFC0001234"
    assert classify_document(bank_text, None) == C.DOC_BANK_PROOF


def test_identifier_regexes():
    assert PAN_RE.match("ABCDE1234F")
    assert not PAN_RE.match("ABCDE12345")
    assert not PAN_RE.match("abcde1234f")
    assert GSTIN_RE.match("07ABCDE1234F1Z5")
    assert not GSTIN_RE.match("07ABCDE1234F1Z")
    assert IFSC_RE.match("HDFC0001234")
    assert not IFSC_RE.match("HDFC1001234")


def test_unreadable_document_is_detected():
    from app.services.demo_data import build_noise_image

    extraction = extract_text(build_noise_image(), "image/png")
    assert extraction.readable is False
    assert extraction.error is not None


@pytest.mark.skipif(
    not __import__("shutil").which("tesseract")
    and not __import__("os").path.exists(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    reason="Tesseract is not installed",
)
def test_ocr_on_rendered_image():
    from app.services.demo_data import build_text_image

    data = build_text_image(
        ["INCOME TAX DEPARTMENT", "Permanent Account Number Card", "ABCDE1234F", "Name", "ACME COMPONENTS PVT LTD"]
    )
    extraction = extract_text(data, "image/png")
    assert extraction.method == "IMAGE_OCR"
    assert "ABCDE1234F" in extraction.text.replace(" ", "")
