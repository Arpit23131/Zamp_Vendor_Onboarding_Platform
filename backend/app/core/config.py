"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.app_name = os.getenv("APP_NAME", "VendorAboard")
        self.environment = os.getenv("ENVIRONMENT", "development")
        self.debug = _bool(os.getenv("DEBUG"), True)

        # Database -------------------------------------------------------
        self.database_url = os.getenv(
            "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'vendoraboard.db').as_posix()}"
        )
        # Render provides postgres:// which SQLAlchemy 2 needs as postgresql://.
        # The app installs psycopg (v3), so select its SQLAlchemy dialect
        # explicitly instead of letting SQLAlchemy default to psycopg2.
        if self.database_url.startswith("postgres://"):
            self.database_url = self.database_url.replace("postgres://", "postgresql://", 1)
        if self.database_url.startswith("postgresql://"):
            self.database_url = self.database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )

        # Security -------------------------------------------------------
        self.secret_key = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
        self.jwt_secret = os.getenv("JWT_SECRET", self.secret_key)
        self.jwt_algorithm = "HS256"
        self.access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))
        self.encryption_key = os.getenv("ENCRYPTION_KEY", "")
        self.tracking_token_ttl_hours = int(os.getenv("TRACKING_TOKEN_TTL_HOURS", "720"))

        # CORS -----------------------------------------------------------
        origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
        )
        self.cors_origins = [o.strip() for o in origins.split(",") if o.strip()]

        # URLs -----------------------------------------------------------
        self.frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
        self.backend_url = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

        # Storage --------------------------------------------------------
        self.storage_provider = os.getenv("STORAGE_PROVIDER", "local").lower()
        self.storage_dir = Path(os.getenv("STORAGE_DIR", str(BASE_DIR / "storage")))
        self.storage_bucket = os.getenv("STORAGE_BUCKET", "")
        self.s3_endpoint_url = os.getenv("S3_ENDPOINT_URL", "")
        self.s3_access_key_id = os.getenv("S3_ACCESS_KEY_ID", "")
        self.s3_secret_access_key = os.getenv("S3_SECRET_ACCESS_KEY", "")
        self.s3_region = os.getenv("S3_REGION", "auto")
        self.max_upload_bytes = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))
        self.allowed_mime_types = {
            "application/pdf": ".pdf",
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
        }

        # Document processing -------------------------------------------
        self.ocr_enabled = _bool(os.getenv("OCR_ENABLED"), True)
        self.tesseract_cmd = os.getenv("TESSERACT_CMD", "")
        self.ocr_min_text_chars = int(os.getenv("OCR_MIN_TEXT_CHARS", "40"))
        self.low_confidence_threshold = float(os.getenv("LOW_CONFIDENCE_THRESHOLD", "0.55"))
        self.fuzzy_match_threshold = float(os.getenv("FUZZY_MATCH_THRESHOLD", "88"))

        # Optional LLM (never decides outcomes) --------------------------
        self.llm_api_key = os.getenv("LLM_API_KEY", "")
        self.llm_base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        self.llm_model = os.getenv("LLM_MODEL", "gpt-4o-mini")

        # Email ----------------------------------------------------------
        self.email_provider = os.getenv("EMAIL_PROVIDER", "dev").lower()
        self.email_from = os.getenv("EMAIL_FROM", "VendorAboard <no-reply@vendoraboard.com>")
        self.support_email = os.getenv("SUPPORT_EMAIL", "support@vendoraboard.com")
        self.resend_api_key = os.getenv("RESEND_API_KEY", "")
        self.brevo_api_key = os.getenv("BREVO_API_KEY", "")
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_use_tls = _bool(os.getenv("SMTP_USE_TLS"), True)

        # Workflow -------------------------------------------------------
        self.process_inline = _bool(os.getenv("PROCESS_INLINE"), True)
        self.bootstrap_admin_email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@vendoraboard.com")
        self.bootstrap_admin_password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "Admin@12345")
        self.seed_demo_data = _bool(os.getenv("SEED_DEMO_DATA"), False)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
