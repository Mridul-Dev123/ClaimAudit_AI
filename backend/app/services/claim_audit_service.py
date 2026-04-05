from backend.app.core.config import settings
from backend.app.core.security import utc_now_iso
from backend.app.core.storage import (
    build_user_collection_name,
    get_user_bill_dir,
    save_uploaded_bytes,
    validate_file_extension,
)
from backend.app.repositories.document_repository import create_bill_upload_record
from backend.app.services.engine import reconcile_claim
from backend.app.services.extractor import extract_bill_data


def audit_bill_for_user(user_id: int, original_filename: str, file_bytes: bytes) -> dict:
    validate_file_extension(original_filename, settings.supported_bill_extensions)
    bill_path = save_uploaded_bytes(
        get_user_bill_dir(user_id),
        original_filename or "bill.jpg",
        file_bytes,
    )
    bill_upload_id = create_bill_upload_record(
        user_id=user_id,
        original_filename=original_filename or bill_path.name,
        stored_path=str(bill_path),
        uploaded_at=utc_now_iso(),
    )
    bill_data = extract_bill_data(str(bill_path))
    audit_results = reconcile_claim(
        bill_data,
        collection_name=build_user_collection_name(user_id),
        user_id=user_id,
    )
    return {
        "bill_upload_id": bill_upload_id,
        "bill_summary": bill_data,
        "audit_results": audit_results,
    }
