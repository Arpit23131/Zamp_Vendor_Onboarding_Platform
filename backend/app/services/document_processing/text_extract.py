"""Text extraction from PDFs and images (text layer first, OCR fallback)."""
from __future__ import annotations

import io
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from app.core.config import settings

logger = logging.getLogger(__name__)

_TESSERACT_CONFIGURED = False


def _configure_tesseract() -> None:
    global _TESSERACT_CONFIGURED
    if _TESSERACT_CONFIGURED:
        return
    import pytesseract

    candidates = [
        settings.tesseract_cmd,
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            pytesseract.pytesseract.tesseract_cmd = candidate
            break
    _TESSERACT_CONFIGURED = True


@dataclass
class TextExtraction:
    text: str = ""
    method: str = "NONE"          # PDF_TEXT | PDF_OCR | IMAGE_OCR | NONE
    page_count: int = 0
    ocr_confidence: float = 0.0   # 0..1 mean word confidence when OCR was used
    error: str | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def readable(self) -> bool:
        cleaned = re.sub(r"\s+", "", self.text)
        if len(cleaned) < 25:
            return False
        if len(re.findall(r"[A-Za-z]{2,}", self.text)) < 3:
            return False
        # Low OCR confidence means we must not trust the text at all.
        if self.method.endswith("OCR") and self.ocr_confidence and self.ocr_confidence < 0.35:
            return False
        return True


def _normalize(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _preprocess_image(image: Image.Image) -> Image.Image:
    image = image.convert("L")
    # Upscale small scans - Tesseract needs ~300 DPI equivalent.
    width, height = image.size
    if width < 1200:
        scale = 1200 / max(width, 1)
        image = image.resize((int(width * scale), int(height * scale)), Image.LANCZOS)
    image = ImageOps.autocontrast(image, cutoff=1)
    image = image.filter(ImageFilter.SHARPEN)
    return image


def _ocr_image(image: Image.Image) -> tuple[str, float]:
    _configure_tesseract()
    import pytesseract

    prepared = _preprocess_image(image)
    try:
        data = pytesseract.image_to_data(
            prepared, output_type=pytesseract.Output.DICT, config="--psm 6"
        )
    except Exception as exc:  # tesseract binary missing / crashed
        raise RuntimeError(f"OCR engine unavailable: {exc}") from exc

    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    count = len(data.get("text", []))
    for index in range(count):
        word = (data["text"][index] or "").strip()
        if not word:
            continue
        key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        lines.setdefault(key, []).append(word)
        try:
            value = float(data["conf"][index])
            if value >= 0:
                confidences.append(value)
        except (TypeError, ValueError):
            continue

    text = "\n".join(" ".join(words) for _, words in sorted(lines.items()))
    mean_conf = (sum(confidences) / len(confidences) / 100.0) if confidences else 0.0
    return text, mean_conf


def _extract_pdf_text(data: bytes) -> tuple[str, int]:
    import fitz  # PyMuPDF

    parts: list[str] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        page_count = doc.page_count
        for page in doc:
            parts.append(page.get_text("text") or "")
    return "\n".join(parts), page_count


def _pdfplumber_text(data: bytes) -> str:
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _ocr_pdf(data: bytes) -> tuple[str, int, float]:
    import fitz

    texts: list[str] = []
    confidences: list[float] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        page_count = doc.page_count
        for index, page in enumerate(doc):
            if index >= 5:  # bound OCR cost
                break
            pix = page.get_pixmap(dpi=200)
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            text, conf = _ocr_image(image)
            texts.append(text)
            if conf > 0:
                confidences.append(conf)
    mean_conf = sum(confidences) / len(confidences) if confidences else 0.0
    return "\n".join(texts), page_count, mean_conf


def extract_text(data: bytes, mime_type: str) -> TextExtraction:
    result = TextExtraction()
    is_pdf = mime_type == "application/pdf" or data[:5] == b"%PDF-"
    is_image = mime_type.startswith("image/")

    if is_pdf:
        try:
            text, pages = _extract_pdf_text(data)
            result.page_count = pages
            text = _normalize(text)
            if len(re.sub(r"\s+", "", text)) >= settings.ocr_min_text_chars:
                result.text = text
                result.method = "PDF_TEXT"
                return result
            # Sparse text layer -> try pdfplumber, then OCR.
            try:
                alt = _normalize(_pdfplumber_text(data))
                if len(re.sub(r"\s+", "", alt)) > len(re.sub(r"\s+", "", text)):
                    text = alt
            except Exception as exc:
                result.warnings.append(f"pdfplumber failed: {exc}")
            if len(re.sub(r"\s+", "", text)) >= settings.ocr_min_text_chars:
                result.text = text
                result.method = "PDF_TEXT"
                return result
        except Exception as exc:
            result.warnings.append(f"PDF text extraction failed: {exc}")
            result.page_count = result.page_count or 0

        if not settings.ocr_enabled:
            result.error = "No text layer found and OCR is disabled"
            return result
        try:
            ocr_text, pages, conf = _ocr_pdf(data)
            result.page_count = result.page_count or pages
            result.text = _normalize(ocr_text)
            result.method = "PDF_OCR"
            result.ocr_confidence = conf
            if not result.readable:
                result.error = "OCR could not read meaningful text from this PDF"
            return result
        except Exception as exc:
            result.error = f"OCR failed: {exc}"
            return result

    if is_image:
        try:
            image = Image.open(io.BytesIO(data))
            image.load()
        except Exception as exc:
            result.error = f"Unreadable image file: {exc}"
            return result
        if not settings.ocr_enabled:
            result.error = "OCR is disabled"
            return result
        try:
            text, conf = _ocr_image(image)
            result.text = _normalize(text)
            result.method = "IMAGE_OCR"
            result.page_count = 1
            result.ocr_confidence = conf
            if not result.readable:
                result.error = "OCR could not read meaningful text from this image"
            return result
        except Exception as exc:
            result.error = f"OCR failed: {exc}"
            return result

    result.error = f"Unsupported file type: {mime_type}"
    return result
