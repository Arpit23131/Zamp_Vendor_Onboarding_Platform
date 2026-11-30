from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Configure the app *before* importing it.
_TMP = Path(tempfile.mkdtemp(prefix="vendoraboard-tests-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("STORAGE_DIR", str(_TMP / "storage"))
os.environ.setdefault("EMAIL_PROVIDER", "dev")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("BOOTSTRAP_ADMIN_EMAIL", "admin@vendoraboard.com")
os.environ.setdefault("BOOTSTRAP_ADMIN_PASSWORD", "Admin@12345")
os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")
os.environ.setdefault("PROCESS_INLINE", "true")
os.environ.setdefault("SEED_DEMO_DATA", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api import deps  # noqa: E402
from app.database.init_db import seed_defaults  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.storage.backend import reset_storage_for_tests  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    reset_storage_for_tests(_TMP / "storage")
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()
    deps._buckets.clear()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_headers(client):
    response = client.post(
        "/api/auth/login", json={"email": "admin@vendoraboard.com", "password": "Admin@12345"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def vendor_payload(**overrides) -> dict:
    payload = {
        "company_name": "Acme Components Pvt Ltd",
        "trade_name": "Acme Components",
        "business_type": "Private Limited Company",
        "registered_address": "10 Industrial Estate, Pune",
        "country": "India",
        "state": "Maharashtra",
        "city": "Pune",
        "postal_code": "411001",
        "contact_person": "Ritu Deshmukh",
        "designation": "Finance Manager",
        "email": "finance@acme.example",
        "phone": "+91 9812345678",
        "pan_number": "ACMEA1234B",
        "gstin": "27ACMEA1234B1Z8",
        "gst_registered": True,
        "account_holder_name": "Acme Components Pvt Ltd",
        "bank_name": "HDFC Bank",
        "bank_account_number": "123450987654",
        "ifsc_code": "HDFC0001234",
        "account_type": "CURRENT",
    }
    payload.update(overrides)
    return payload


def register(client, payload: dict) -> dict:
    response = client.post("/api/vendors/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, submission_id: str, token: str, document_type: str, data: bytes,
           filename: str, content_type: str):
    return client.post(
        f"/api/submissions/{submission_id}/documents",
        params={"token": token},
        data={"document_type": document_type},
        files=[("files", (filename, data, content_type))],
    )


def submit(client, submission_id: str, token: str):
    return client.post(f"/api/submissions/{submission_id}/submit", params={"token": token})


def track(client, application_id: str, token: str):
    return client.get(f"/api/submissions/track/{application_id}", params={"token": token})
