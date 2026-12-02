"""End-to-end API tests, including the four mandatory edge cases."""
from __future__ import annotations

from app.core import constants as C
from app.services.demo_data import bank_pdf, build_noise_image, gst_pdf, pan_pdf
from tests.conftest import register, submit, track, upload, vendor_payload


def _upload_all(client, application, *, pan=True, gst=True, bank=True, pan_doc=None, company="ACME COMPONENTS PVT LTD"):
    sid, token = application["submission_id"], application["tracking_token"]
    if pan:
        data = pan_doc or pan_pdf("ACMEA1234B", company)
        if data.startswith(b"\x89PNG"):
            response = upload(client, sid, token, C.DOC_PAN, data, "pan.png", "image/png")
        else:
            response = upload(client, sid, token, C.DOC_PAN, data, "pan.pdf", "application/pdf")
        assert response.status_code == 201, response.text
    if gst:
        data = gst_pdf("27ACMEA1234B1Z8", company)
        assert upload(client, sid, token, C.DOC_GST, data, "gst.pdf", "application/pdf").status_code == 201
    if bank:
        data = bank_pdf(company, "123450987654", "HDFC0001234")
        assert upload(client, sid, token, C.DOC_BANK_PROOF, data, "bank.pdf", "application/pdf").status_code == 201


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def test_login_and_me(client):
    ok = client.post("/api/auth/login", json={"email": "admin@vendoraboard.com", "password": "Admin@12345"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "ADMIN"

    bad = client.post("/api/auth/login", json={"email": "admin@vendoraboard.com", "password": "wrongpass"})
    assert bad.status_code == 401

    anonymous = client.get("/api/submissions")
    assert anonymous.status_code == 401


def test_vendor_cannot_access_other_application(client):
    first = register(client, vendor_payload())
    second = register(
        client,
        vendor_payload(
            company_name="Other Vendor Ltd",
            email="other@vendor.example",
            pan_number="OTHER1234Z",
            gstin="27OTHER1234Z1Z2",
            bank_account_number="999888777666",
        ),
    )
    assert track(client, first["application_id"], second["tracking_token"]).status_code == 401
    assert track(client, first["application_id"], first["tracking_token"]).status_code == 200


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------
def test_happy_path_approved(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application)
    result = submit(client, application["submission_id"], application["tracking_token"])
    assert result.status_code == 200, result.text
    assert result.json()["status"] == C.APPROVED

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["submission"]["status"] == C.APPROVED
    assert body["current_decision"]["new_status"] == C.APPROVED
    assert any(v["rule_name"] == "FORMAT_PAN" and v["result"] == "PASS" for v in body["validations"])

    # Decision history endpoint must serialize automated (undecided) decisions too.
    decision = client.get(
        f"/api/submissions/{application['submission_id']}/decision", headers=admin_headers
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["current"]["new_status"] == C.APPROVED
    assert decision.json()["current"]["decided_by_name"] is None

    # Sensitive identifiers must be masked in list views
    listing = client.get("/api/submissions", headers=admin_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    tracking = track(client, application["application_id"], application["tracking_token"])
    assert tracking.status_code == 200
    assert tracking.json()["status"] == C.APPROVED
    assert tracking.json()["vendor_view"]["pan_number"] != "ACMEA1234B"

    # Notifications: submitted + approved
    notifications = client.get(
        f"/api/submissions/{application['submission_id']}/notifications", headers=admin_headers
    ).json()["items"]
    types = {n["notification_type"] for n in notifications}
    assert C.NOTIF_SUBMITTED in types
    assert C.NOTIF_APPROVED in types
    assert all(n["delivery_status"] == "SENT" for n in notifications)


# ---------------------------------------------------------------------------
# Edge case 1: missing document -> PENDING -> upload -> APPROVED
# ---------------------------------------------------------------------------
def test_edge_case_missing_document(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, bank=False)

    first = submit(client, application["submission_id"], application["tracking_token"])
    assert first.status_code == 200
    assert first.json()["status"] == C.PENDING
    assert C.DOC_BANK_PROOF in first.json()["decision"]["missing_documents"]

    tracking = track(client, application["application_id"], application["tracking_token"]).json()
    assert C.DOC_BANK_PROOF in [d["type"] for d in tracking["missing_documents"]]

    # The pending email must list the missing document
    notifications = client.get(
        f"/api/submissions/{application['submission_id']}/notifications", headers=admin_headers
    ).json()["items"]
    pending_mail = next(n for n in notifications if n["notification_type"] == C.NOTIF_PENDING)
    preview = client.get(
        f"/api/notifications/{pending_mail['id']}/preview", headers=admin_headers
    ).json()
    assert "Cancelled Cheque" in preview["html"] or "Bank Proof" in preview["html"]

    # Vendor supplies the missing document and resubmits - no new application
    assert upload(
        client,
        application["submission_id"],
        application["tracking_token"],
        C.DOC_BANK_PROOF,
        bank_pdf("ACME COMPONENTS PVT LTD", "123450987654", "HDFC0001234"),
        "bank.pdf",
        "application/pdf",
    ).status_code == 201

    second = submit(client, application["submission_id"], application["tracking_token"])
    assert second.status_code == 200
    assert second.json()["status"] == C.APPROVED

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers).json()
    assert detail["submission"]["submission_version"] == 2


# ---------------------------------------------------------------------------
# Edge case 2: inconsistent company name -> REQUIRES_REVIEW
# ---------------------------------------------------------------------------
def test_edge_case_inconsistent_information(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, company="MERIDIAN TRADERS PVT LTD")
    result = submit(client, application["submission_id"], application["tracking_token"])
    assert result.status_code == 200
    assert result.json()["status"] == C.REQUIRES_REVIEW

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers).json()
    names = [v for v in detail["validations"] if v["rule_name"] == "MATCH_COMPANY_NAME_FORM_VS_PAN"]
    assert names and names[0]["result"] == C.REVIEW_REQUIRED


# ---------------------------------------------------------------------------
# Edge case 3: duplicate vendor -> REQUIRES_REVIEW
# ---------------------------------------------------------------------------
def test_edge_case_duplicate_vendor(client, admin_headers):
    first = register(client, vendor_payload())
    _upload_all(client, first)
    assert submit(client, first["submission_id"], first["tracking_token"]).json()["status"] == C.APPROVED

    duplicate = register(
        client,
        vendor_payload(
            company_name="Acme Components Private Limited",
            email="second@acme.example",
            phone="+91 9800000001",
        ),
    )
    _upload_all(client, duplicate)
    result = submit(client, duplicate["submission_id"], duplicate["tracking_token"])
    assert result.status_code == 200
    assert result.json()["status"] == C.REQUIRES_REVIEW

    detail = client.get(f"/api/submissions/{duplicate['submission_id']}", headers=admin_headers).json()
    duplicate_rules = [v for v in detail["validations"] if v["validation_category"] == "DUPLICATE"]
    assert any(v["result"] == C.REVIEW_REQUIRED for v in duplicate_rules)
    assert detail["current_decision"]["duplicate_matches"]

    # Vendor-facing view must not leak the existing vendor's identifiers
    tracking = track(client, duplicate["application_id"], duplicate["tracking_token"]).json()
    assert "existing_application_id" not in str(tracking)


# ---------------------------------------------------------------------------
# Edge case 4: unreadable document -> REQUIRES_REVIEW
# ---------------------------------------------------------------------------
def test_edge_case_unreadable_document(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, pan_doc=build_noise_image())
    result = submit(client, application["submission_id"], application["tracking_token"])
    assert result.status_code == 200
    assert result.json()["status"] == C.REQUIRES_REVIEW

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers).json()
    pan_doc = next(d for d in detail["documents"] if d["document_type"] == C.DOC_PAN)
    assert pan_doc["processing_status"] == C.PROC_UNREADABLE
    assert pan_doc["extraction_error"]
    assert any(v["rule_name"] == "DOC_READABLE_PAN" and v["result"] == C.REVIEW_REQUIRED
               for v in detail["validations"])


# ---------------------------------------------------------------------------
# Definitive rejection
# ---------------------------------------------------------------------------
def test_rejected_when_gstin_embeds_wrong_pan(client, admin_headers):
    application = register(client, vendor_payload(gstin="27XYZAB1234C1Z7"))
    _upload_all(client, application)
    # Upload a GST certificate whose GSTIN matches the form
    upload(
        client,
        application["submission_id"],
        application["tracking_token"],
        C.DOC_GST,
        gst_pdf("27XYZAB1234C1Z7", "ACME COMPONENTS PVT LTD"),
        "gst.pdf",
        "application/pdf",
    )
    result = submit(client, application["submission_id"], application["tracking_token"])
    assert result.json()["status"] == C.REJECTED

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers).json()
    assert any(v["rule_name"] == "MATCH_GSTIN_PAN_STRUCTURE" and v["result"] == C.FAIL
               for v in detail["validations"])


# ---------------------------------------------------------------------------
# Human review, overrides and audit
# ---------------------------------------------------------------------------
def test_manual_review_override_and_audit(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, company="MERIDIAN TRADERS PVT LTD")
    submit(client, application["submission_id"], application["tracking_token"])

    # Approving without override must be blocked while critical issues are open
    blocked = client.post(
        f"/api/submissions/{application['submission_id']}/approve",
        headers=admin_headers,
        json={"reason": "Looks fine to me", "override": False},
    )
    assert blocked.status_code == 409

    approved = client.post(
        f"/api/submissions/{application['submission_id']}/approve",
        headers=admin_headers,
        json={"reason": "Verified the legal name change with the vendor by phone.", "override": True},
    )
    assert approved.status_code == 200
    assert approved.json()["new_status"] == C.APPROVED
    assert approved.json()["decision_source"] == "MANUAL"

    comment = client.post(
        f"/api/submissions/{application['submission_id']}/review",
        headers=admin_headers,
        json={"comment": "Confirmed name change documentation.", "is_internal": True},
    )
    assert comment.status_code == 200

    audit = client.get(
        f"/api/submissions/{application['submission_id']}/audit-logs", headers=admin_headers
    ).json()["items"]
    event_types = {a["event_type"] for a in audit}
    assert {"APPLICATION_CREATED", "VALIDATION_COMPLETED", "DECISION_GENERATED", "REVIEW_APPROVED"} <= event_types

    # Timestamps are chronological
    timestamps = [a["created_at"] for a in audit]
    assert timestamps == sorted(timestamps)


def test_request_information_and_field_correction(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, bank=False)
    submit(client, application["submission_id"], application["tracking_token"])

    requested = client.post(
        f"/api/submissions/{application['submission_id']}/request-information",
        headers=admin_headers,
        json={
            "message": "Please provide a cancelled cheque for the current account.",
            "documents": [C.DOC_BANK_PROOF],
            "fields": [],
        },
    )
    assert requested.status_code == 200
    assert requested.json()["status"] == "OPEN"

    detail = client.get(f"/api/submissions/{application['submission_id']}", headers=admin_headers).json()
    field = detail["documents"][0]["extracted_fields"][0]
    corrected = client.put(
        f"/api/extracted-fields/{field['id']}/correct",
        headers=admin_headers,
        json={"corrected_value": "ACME COMPONENTS PRIVATE LIMITED", "reason": "OCR dropped a word"},
        params={"rerun": False},
    )
    assert corrected.status_code == 200
    assert corrected.json()["field"]["is_manually_corrected"] is True

    audit = client.get(
        f"/api/submissions/{application['submission_id']}/audit-logs", headers=admin_headers
    ).json()["items"]
    assert any(a["event_type"] == "EXTRACTED_FIELD_CORRECTED" for a in audit)


# ---------------------------------------------------------------------------
# Dashboard + notifications
# ---------------------------------------------------------------------------
def test_dashboard_uses_real_data(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application, bank=False)
    submit(client, application["submission_id"], application["tracking_token"])

    summary = client.get("/api/dashboard/summary", headers=admin_headers)
    assert summary.status_code == 200
    kpis = summary.json()["kpis"]
    assert kpis["total_vendors"] == 1
    assert kpis["total_submissions"] == 1
    assert kpis["pending"] == 1
    assert kpis["approved"] == 0

    analytics = client.get("/api/dashboard/analytics", headers=admin_headers)
    assert analytics.status_code == 200
    distribution = {row["status"]: row["count"] for row in analytics.json()["status_distribution"]}
    assert distribution[C.PENDING] == 1

    activity = client.get("/api/dashboard/recent-activity", headers=admin_headers)
    assert activity.status_code == 200
    assert activity.json()["recently_registered"]


def test_notification_deduplication(client, admin_headers):
    application = register(client, vendor_payload())
    _upload_all(client, application)
    submit(client, application["submission_id"], application["tracking_token"])

    before = client.get(
        f"/api/submissions/{application['submission_id']}/notifications", headers=admin_headers
    ).json()["items"]
    # Re-running processing must not duplicate the approved email
    client.post(
        f"/api/submissions/{application['submission_id']}/process",
        headers=admin_headers,
    )
    after = client.get(
        f"/api/submissions/{application['submission_id']}/notifications", headers=admin_headers
    ).json()["items"]
    assert len(before) == len(after)


def test_upload_security_rejects_wrong_content(client, admin_headers):
    application = register(client, vendor_payload())
    response = upload(
        client,
        application["submission_id"],
        application["tracking_token"],
        C.DOC_PAN,
        b"this is not a pdf",
        "pan.pdf",
        "application/pdf",
    )
    assert response.status_code == 400

    response = upload(
        client,
        application["submission_id"],
        application["tracking_token"],
        C.DOC_PAN,
        b"%PDF-1.4 fake",
        "pan.exe",
        "application/x-msdownload",
    )
    assert response.status_code == 400
