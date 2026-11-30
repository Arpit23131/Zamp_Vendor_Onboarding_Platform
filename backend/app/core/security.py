"""Security primitives: password hashing, JWT, encryption, fingerprints, IDs."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


# ---------------------------------------------------------------------------
# Passwords
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# JWT
# ---------------------------------------------------------------------------
def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    payload = {"sub": subject, "role": role, "iat": int(now.timestamp()), "exp": int(expire.timestamp())}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return None


# ---------------------------------------------------------------------------
# Encryption at rest (Fernet) + keyed fingerprints for lookups
# ---------------------------------------------------------------------------
def _fernet() -> Fernet:
    raw = settings.encryption_key.strip()
    if raw:
        # Accept a raw 32-byte base64 key or an arbitrary passphrase.
        try:
            return Fernet(raw.encode())
        except (ValueError, TypeError):
            pass
        digest = hashlib.sha256(raw.encode()).digest()
    else:
        digest = hashlib.sha256(f"{settings.secret_key}:encryption".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_value(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def fingerprint(value: str | None) -> str | None:
    """Keyed, deterministic fingerprint used only for equality lookups."""
    if not value:
        return None
    normalized = re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if not normalized:
        return None
    key = hashlib.sha256(f"{settings.secret_key}:fingerprint".encode()).digest()
    return hmac.new(key, normalized.encode("utf-8"), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# Identifiers / tokens
# ---------------------------------------------------------------------------
def new_uuid() -> str:
    return str(uuid.uuid4())


def new_tracking_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
