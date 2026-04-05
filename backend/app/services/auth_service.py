from sqlite3 import IntegrityError

from backend.app.core.security import (
    extract_bearer_token,
    build_session_expiry_iso,
    generate_password_salt,
    generate_session_token,
    hash_password,
    hash_token,
    is_iso_timestamp_expired,
    utc_now_iso,
    verify_password,
)
from backend.app.repositories.session_repository import (
    delete_session,
    get_session_user,
    save_session_record,
)
from backend.app.repositories.user_repository import create_user_record, get_user_by_email


def register_user(email: str, password: str, full_name: str = "") -> dict:
    normalized_email = normalize_email(email)
    password_salt = generate_password_salt()
    password_hash = hash_password(password, password_salt)

    try:
        return create_user_record(
            email=normalized_email,
            full_name=full_name.strip(),
            password_salt=password_salt,
            password_hash=password_hash,
            created_at=utc_now_iso(),
        )
    except IntegrityError as exc:
        raise ValueError("A user with that email already exists.") from exc


def authenticate_user_credentials(email: str, password: str) -> dict | None:
    user = get_user_by_email(normalize_email(email))
    if user is None:
        return None
    if not verify_password(password, user["password_salt"], user["password_hash"]):
        return None
    return user


def create_access_token(user_id: int) -> str:
    raw_token = generate_session_token()
    save_session_record(
        token_hash=hash_token(raw_token),
        user_id=user_id,
        created_at=utc_now_iso(),
        expires_at=build_session_expiry_iso(),
    )
    return raw_token


def get_user_for_access_token(raw_token: str) -> dict | None:
    session_user = get_session_user(hash_token(raw_token))
    if session_user is None:
        return None
    if is_iso_timestamp_expired(session_user["expires_at"]):
        revoke_access_token(raw_token)
        return None

    session_user.pop("expires_at", None)
    return session_user


def revoke_access_token(raw_token: str) -> None:
    delete_session(hash_token(raw_token))


def get_user_from_authorization_header(authorization: str | None) -> dict | None:
    raw_token = extract_bearer_token(authorization)
    if raw_token is None:
        return None
    return get_user_for_access_token(raw_token)


def normalize_email(email: str) -> str:
    return email.strip().lower()
