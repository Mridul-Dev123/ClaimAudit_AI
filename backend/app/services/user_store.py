from backend.app.db.state import initialize_database, reset_database
from backend.app.core.security import utc_now_iso
from backend.app.repositories.document_repository import (
    list_policy_documents_for_user as list_policy_documents,
    create_bill_upload_record,
    create_policy_document_record,
    create_question_log_record,
)
from backend.app.repositories.user_repository import get_user_by_email, get_user_by_id
from backend.app.services.auth_service import (
    authenticate_user_credentials as authenticate_user,
    create_access_token as create_session,
    get_user_for_access_token as get_user_for_token,
    register_user as create_user,
    revoke_access_token as revoke_session,
)


def save_policy_document(
    user_id: int,
    original_filename: str,
    stored_path: str,
    collection_name: str,
) -> dict:
    return create_policy_document_record(
        user_id=user_id,
        original_filename=original_filename,
        stored_path=stored_path,
        collection_name=collection_name,
        uploaded_at=utc_now_iso(),
    )


def save_bill_upload(user_id: int, original_filename: str, stored_path: str) -> int:
    return create_bill_upload_record(
        user_id=user_id,
        original_filename=original_filename,
        stored_path=stored_path,
        uploaded_at=utc_now_iso(),
    )


def log_policy_question(user_id: int, question: str, answer: str) -> None:
    create_question_log_record(
        user_id=user_id,
        question=question,
        answer=answer,
        created_at=utc_now_iso(),
    )

__all__ = [
    "authenticate_user",
    "create_session",
    "create_user",
    "get_user_by_email",
    "get_user_by_id",
    "get_user_for_token",
    "initialize_database",
    "list_policy_documents",
    "log_policy_question",
    "reset_database",
    "revoke_session",
    "save_bill_upload",
    "save_policy_document",
]
