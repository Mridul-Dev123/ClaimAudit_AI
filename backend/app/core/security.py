import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from backend.app.core.config import settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def generate_password_salt() -> str:
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        100_000,
    ).hex()


def verify_password(password: str, salt: str, password_hash: str) -> bool:
    candidate_hash = hash_password(password, salt)
    return secrets.compare_digest(candidate_hash, password_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_session_expiry_iso() -> str:
    expires_at = utc_now() + timedelta(days=settings.session_lifetime_days)
    return expires_at.isoformat()


def is_iso_timestamp_expired(value: str) -> bool:
    return datetime.fromisoformat(value) <= utc_now()


def extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token.strip()
