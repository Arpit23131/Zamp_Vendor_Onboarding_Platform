"""Synthetic demo data and document generator.

Everything here is fictional. Documents are generated at runtime so the
demo can be seeded on a fresh deployment without shipping binaries.
"""
from __future__ import annotations

import io
import logging
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import constants as C
from app.models import Submission, User, Vendor
from app.services.submissions import create_submission, create_vendor, store_document
from app.services.workflow.orchestrator import run_workflow

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Document builders
# ---------------------------------------------------------------------------
def build_pdf(lines: list[str], *, title: str | None = None) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 70
    if title:
        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawString(60, y, title)
        y -= 34
    pdf.setFont("Helvetica", 12)
    for line in lines:
        pdf.drawString(60, y, line)
        y -= 20
        if y < 60:
            pdf.showPage()
            pdf.setFont("Helvetica", 12)
            y = height - 60
    pdf.save()
    return buffer.getvalue()


def build_text_image(lines: list[str], *, width: int = 1400, height: int = 800) -> bytes:
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=44)
    except TypeError:  # older Pillow
        font = ImageFont.load_default()
    y = 70
    for line in lines:
        draw.text((70, y), line, fill="black", font=font)
        y += 70
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def build_noise_image(width: int = 1200, height: int = 700, seed: int = 7) -> bytes:
    rng = random.Random(seed)
    image = Image.new("RGB", (width, height), "white")
    pixels = image.load()
    for y in range(height):
        for x in range(width):
            shade = rng.randint(120, 255)
            pixels[x, y] = (shade, shade, shade)
    # Heavy blur so no characters remain legible.
    from PIL import ImageFilter

    image = image.filter(ImageFilter.GaussianBlur(radius=6))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def pan_pdf(pan: str, holder: str, father: str = "RAJESH KUMAR") -> bytes:
    return build_pdf(
        [
            "INCOME TAX DEPARTMENT",
            "GOVT. OF INDIA",
            "Permanent Account Number Card",
            pan,
            "Name",
            holder,
            "Father's Name",
            father,
            "Date of Birth",
            "01/01/1990",
        ],
        title="INCOME TAX DEPARTMENT",
    )


def gst_pdf(gstin: str, legal_name: str, trade_name: str | None = None, address: str = "") -> bytes:
    return build_pdf(
        [
            "GOVERNMENT OF INDIA",
            "GOODS AND SERVICES TAX",
            "REGISTRATION CERTIFICATE",
            f"GSTIN: {gstin}",
            f"Legal Name: {legal_name}",
            f"Trade Name: {trade_name or legal_name}",
            "Registration Status: Active",
            f"Address: {address or '12 NEHRU PLACE, NEW DELHI, DELHI, 110019'}",
        ],
        title="GST REGISTRATION CERTIFICATE",
    )


def bank_pdf(holder: str, account: str, ifsc: str, bank: str = "HDFC Bank") -> bytes:
    return build_pdf(
        [
            "CANCELLED CHEQUE",
            "HDFC BANK",
            f"Account Holder Name: {holder}",
            f"Account Number: {account}",
            f"IFSC Code: {ifsc}",
            f"Bank Name: {bank}",
        ],
        title="HDFC BANK - CANCELLED CHEQUE",
    )


def registration_form_pdf(company: str, pan: str, gstin: str, account: str, ifsc: str,
                          email: str, phone: str) -> bytes:
    return build_pdf(
        [
            "VENDOR REGISTRATION FORM",
            f"Company Name: {company}",
            f"PAN: {pan}",
            f"GSTIN: {gstin}",
            f"Account Number: {account}",
            f"IFSC: {ifsc}",
            f"Email: {email}",
            f"Phone: {phone}",
        ],
        title="VENDOR REGISTRATION FORM",
    )


# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------
@dataclass
class DemoScenario:
    key: str
    company_name: str
    trade_name: str
    business_type: str
    contact_person: str
    designation: str
    email: str
    phone: str
    address: str
    city: str
    state: str
    postal_code: str
    pan: str
    gstin: str
    account_holder: str
    bank_name: str
    account_number: str
    ifsc: str
    account_type: str
    pan_doc_holder: str
    gst_doc_name: str
    bank_doc_holder: str
    include: list[str] = field(default_factory=list)
    unreadable_pan: bool = False
    expected: str = ""

    @property
    def payload(self):
        from app.schemas import VendorRegisterRequest

        return VendorRegisterRequest(
            company_name=self.company_name,
            trade_name=self.trade_name,
            business_type=self.business_type,
            registration_number=f"U74999DL2019PTC{random.randint(100000, 999999)}",
            registered_address=self.address,
            country="India",
            state=self.state,
            city=self.city,
            postal_code=self.postal_code,
            website=f"https://{self.company_name.split()[0].lower()}.example",
            contact_person=self.contact_person,
            designation=self.designation,
            email=self.email,
            phone=self.phone,
            pan_number=self.pan,
            gstin=self.gstin,
            gst_registered=True,
            account_holder_name=self.account_holder,
            bank_name=self.bank_name,
            bank_account_number=self.account_number,
            ifsc_code=self.ifsc,
            account_type=self.account_type,
        )


SCENARIOS: list[DemoScenario] = [
    DemoScenario(
        key="approved",
        company_name="ABC Technologies Pvt Ltd",
        trade_name="ABC Tech",
        business_type="Private Limited Company",
        contact_person="Ananya Sharma",
        designation="Finance Manager",
        email="accounts@abctech.example",
        phone="+91 9810012345",
        address="12 Nehru Place, New Delhi",
        city="New Delhi",
        state="Delhi",
        postal_code="110019",
        pan="ABCDE1234F",
        gstin="07ABCDE1234F1Z5",
        account_holder="ABC Technologies Pvt Ltd",
        bank_name="HDFC Bank",
        account_number="123456789012",
        ifsc="HDFC0001234",
        account_type="CURRENT",
        pan_doc_holder="ABC TECHNOLOGIES PVT LTD",
        gst_doc_name="ABC TECHNOLOGIES PVT LTD",
        bank_doc_holder="ABC TECHNOLOGIES PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST, C.DOC_BANK_PROOF],
        expected=C.APPROVED,
    ),
    DemoScenario(
        key="missing_bank_proof",
        company_name="Nova Supplies Pvt Ltd",
        trade_name="Nova Supplies",
        business_type="Private Limited Company",
        contact_person="Rahul Mehta",
        designation="Procurement Head",
        email="finance@novasupplies.example",
        phone="+91 9820034567",
        address="45 MG Road, Bengaluru",
        city="Bengaluru",
        state="Karnataka",
        postal_code="560001",
        pan="NOVAB1234C",
        gstin="29NOVAB1234C1Z2",
        account_holder="Nova Supplies Pvt Ltd",
        bank_name="ICICI Bank",
        account_number="556677889900",
        ifsc="ICIC0004567",
        account_type="CURRENT",
        pan_doc_holder="NOVA SUPPLIES PVT LTD",
        gst_doc_name="NOVA SUPPLIES PVT LTD",
        bank_doc_holder="NOVA SUPPLIES PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST],
        expected=C.PENDING,
    ),
    DemoScenario(
        key="name_mismatch",
        company_name="Sunrise Logistics Pvt Ltd",
        trade_name="Sunrise Logistics",
        business_type="Private Limited Company",
        contact_person="Priya Nair",
        designation="Operations Manager",
        email="ops@sunriselogistics.example",
        phone="+91 9845098765",
        address="7 Anna Salai, Chennai",
        city="Chennai",
        state="Tamil Nadu",
        postal_code="600002",
        pan="SUNRS5678L",
        gstin="33SUNRS5678L1Z9",
        account_holder="Sunrise Logistics Pvt Ltd",
        bank_name="Axis Bank",
        account_number="998877665544",
        ifsc="UTIB0002345",
        account_type="CURRENT",
        pan_doc_holder="MERIDIAN TRADERS PVT LTD",
        gst_doc_name="SUNRISE LOGISTICS PVT LTD",
        bank_doc_holder="SUNRISE LOGISTICS PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST, C.DOC_BANK_PROOF],
        expected=C.REQUIRES_REVIEW,
    ),
    DemoScenario(
        key="duplicate_vendor",
        company_name="ABC Technologies Private Limited",
        trade_name="ABC Tech Duplicate",
        business_type="Private Limited Company",
        contact_person="Vikram Rao",
        designation="Director",
        email="vikram@abctech-dup.example",
        phone="+91 9811122233",
        address="88 Connaught Place, New Delhi",
        city="New Delhi",
        state="Delhi",
        postal_code="110001",
        pan="ABCDE1234F",
        gstin="07ABCDE1234F1Z5",
        account_holder="ABC Technologies Private Limited",
        bank_name="HDFC Bank",
        account_number="123456789012",
        ifsc="HDFC0001234",
        account_type="CURRENT",
        pan_doc_holder="ABC TECHNOLOGIES PVT LTD",
        gst_doc_name="ABC TECHNOLOGIES PVT LTD",
        bank_doc_holder="ABC TECHNOLOGIES PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST, C.DOC_BANK_PROOF],
        expected=C.REQUIRES_REVIEW,
    ),
    DemoScenario(
        key="unreadable_pan",
        company_name="Pinnacle Hardware Pvt Ltd",
        trade_name="Pinnacle Hardware",
        business_type="Private Limited Company",
        contact_person="Sneha Kulkarni",
        designation="Accounts Lead",
        email="accounts@pinnaclehw.example",
        phone="+91 9867788990",
        address="23 FC Road, Pune",
        city="Pune",
        state="Maharashtra",
        postal_code="411004",
        pan="PINNA5555H",
        gstin="27PINNA5555H1Z3",
        account_holder="Pinnacle Hardware Pvt Ltd",
        bank_name="Kotak Mahindra Bank",
        account_number="334455667788",
        ifsc="KKBK0000789",
        account_type="CURRENT",
        pan_doc_holder="PINNACLE HARDWARE PVT LTD",
        gst_doc_name="PINNACLE HARDWARE PVT LTD",
        bank_doc_holder="PINNACLE HARDWARE PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST, C.DOC_BANK_PROOF],
        unreadable_pan=True,
        expected=C.REQUIRES_REVIEW,
    ),
    DemoScenario(
        key="rejected_structure",
        company_name="Zenith Traders Pvt Ltd",
        trade_name="Zenith Traders",
        business_type="Private Limited Company",
        contact_person="Imran Sheikh",
        designation="Partner",
        email="contact@zenithtraders.example",
        phone="+91 9899001122",
        address="5 Park Street, Kolkata",
        city="Kolkata",
        state="West Bengal",
        postal_code="700016",
        pan="ZENIT9999T",
        gstin="19XYZAB1234C1Z7",
        account_holder="Zenith Traders Pvt Ltd",
        bank_name="State Bank of India",
        account_number="112233445566",
        ifsc="SBIN0001234",
        account_type="CURRENT",
        pan_doc_holder="ZENITH TRADERS PVT LTD",
        gst_doc_name="ZENITH TRADERS PVT LTD",
        bank_doc_holder="ZENITH TRADERS PVT LTD",
        include=[C.DOC_PAN, C.DOC_GST, C.DOC_BANK_PROOF],
        expected=C.REJECTED,
    ),
]


def _build_documents(scenario: DemoScenario) -> dict[str, tuple[bytes, str, str]]:
    """Return document_type -> (bytes, filename, mime_type)."""
    documents: dict[str, tuple[bytes, str, str]] = {}
    if C.DOC_PAN in scenario.include:
        if scenario.unreadable_pan:
            documents[C.DOC_PAN] = (
                build_noise_image(),
                "pan_card_blurry.png",
                "image/png",
            )
        else:
            documents[C.DOC_PAN] = (
                pan_pdf(scenario.pan, scenario.pan_doc_holder),
                "pan_card.pdf",
                "application/pdf",
            )
    if C.DOC_GST in scenario.include:
        documents[C.DOC_GST] = (
            gst_pdf(scenario.gstin, scenario.gst_doc_name, scenario.trade_name, scenario.address),
            "gst_certificate.pdf",
            "application/pdf",
        )
    if C.DOC_BANK_PROOF in scenario.include:
        documents[C.DOC_BANK_PROOF] = (
            bank_pdf(scenario.bank_doc_holder, scenario.account_number, scenario.ifsc, scenario.bank_name),
            "cancelled_cheque.pdf",
            "application/pdf",
        )
    return documents


def seed_demo_data(db: Session, *, only_if_empty: bool = True) -> dict:
    if only_if_empty:
        existing = db.execute(select(Submission.id)).first()
        if existing:
            return {"skipped": True, "reason": "submissions already exist"}

    results = []
    for scenario in SCENARIOS:
        vendor = create_vendor(db, scenario.payload)
        submission = create_submission(db, vendor)
        for doc_type, (data, filename, mime) in _build_documents(scenario).items():
            store_document(
                db,
                submission,
                data=data,
                filename=filename,
                content_type=mime,
                document_type=doc_type,
                actor_label="demo-seed",
            )
        submission.workflow_state = "DOCUMENTS_UPLOADED"
        db.commit()

        outcome = run_workflow(db, submission, trigger="SUBMISSION", actor_label="demo-seed")
        results.append(
            {
                "scenario": scenario.key,
                "application_id": submission.application_id,
                "company": scenario.company_name,
                "expected": scenario.expected,
                "actual": outcome.get("status") or outcome.get("error"),
                "match": outcome.get("status") == scenario.expected,
            }
        )
        logger.info(
            "Seeded %s -> %s (expected %s)",
            scenario.key,
            outcome.get("status"),
            scenario.expected,
        )

    return {"seeded": len(results), "results": results}


def repair_demo_documents(db: Session) -> dict:
    """Re-create demo documents whose files are missing from storage.

    Render's free tier has an ephemeral filesystem: the database survives a
    restart but the uploaded files do not. Because every demo document is
    generated from code, we can rebuild the missing files and re-run the
    workflow so the live demo keeps working after a redeploy.
    """
    from sqlalchemy import select

    from app.models import Document
    from app.services.storage.backend import get_storage

    storage = get_storage()
    repaired: list[str] = []

    for scenario in SCENARIOS:
        vendor = db.execute(
            select(Vendor).where(Vendor.company_name == scenario.company_name)
        ).scalar_one_or_none()
        if not vendor:
            continue
        submission = db.execute(
            select(Submission)
            .where(Submission.vendor_id == vendor.id)
            .order_by(Submission.submitted_at.desc())
        ).scalars().first()
        if not submission:
            continue
        documents = db.execute(
            select(Document).where(
                Document.submission_id == submission.id, Document.is_current.is_(True)
            )
        ).scalars().all()
        if not documents:
            continue
        if all(storage.exists(d.storage_path) for d in documents):
            continue

        for doc_type, (data, filename, mime) in _build_documents(scenario).items():
            store_document(
                db,
                submission,
                data=data,
                filename=filename,
                content_type=mime,
                document_type=doc_type,
                actor_label="demo-repair",
            )
        submission.workflow_state = "DOCUMENTS_UPLOADED"
        db.commit()
        run_workflow(db, submission, trigger="REPROCESS", actor_label="demo-repair")
        repaired.append(submission.application_id)
        logger.info("Repaired demo documents for %s", submission.application_id)

    return {"repaired": repaired}
