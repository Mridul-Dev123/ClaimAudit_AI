from backend.app.core.config import settings
from backend.app.core.security import utc_now_iso
from backend.app.core.storage import (
    build_user_collection_name,
    get_user_policy_dir,
    save_uploaded_bytes,
    validate_file_extension,
)
from backend.app.repositories.document_repository import (
    create_policy_document_record,
    delete_policy_document_record,
    get_policy_document_record,
    list_policy_clause_vector_ids_for_document,
    list_policy_documents_for_user,
    replace_policy_clause_records,
)
from backend.app.services.parser import build_clause_records, load_policy_document
from backend.app.services.rag_store import get_vector_db


def upload_policy_for_user(user_id: int, original_filename: str, file_bytes: bytes) -> dict:
    validate_file_extension(original_filename, settings.supported_policy_extensions)
    policy_path = save_uploaded_bytes(
        get_user_policy_dir(user_id),
        original_filename or "policy.pdf",
        file_bytes,
    )
    return ingest_policy_document(user_id, original_filename or policy_path.name, str(policy_path))


def ingest_policy_document(user_id: int, original_filename: str, file_path: str) -> dict:
    collection_name = build_user_collection_name(user_id)
    db = get_vector_db(collection_name=collection_name)
    docs = load_policy_document(file_path)
    created_at = utc_now_iso()

    ids = []
    for doc in docs:
        metadata = dict(doc.metadata or {})
        metadata["user_id"] = user_id
        metadata["original_filename"] = original_filename
        vector_id = f"{user_id}:{metadata['rule_id']}"
        metadata["vector_id"] = vector_id
        doc.metadata = metadata
        ids.append(vector_id)

    try:
        db.delete(ids=ids)
    except Exception:
        pass
    db.add_documents(docs, ids=ids)

    document = create_policy_document_record(
        user_id=user_id,
        original_filename=original_filename,
        stored_path=file_path,
        collection_name=collection_name,
        uploaded_at=created_at,
    )
    clause_records = build_clause_records(
        docs,
        document_id=document["document_id"],
        user_id=user_id,
        created_at=created_at,
    )
    replace_policy_clause_records(document["document_id"], user_id, clause_records)
    document["chunks_ingested"] = len(docs)
    return document


def list_user_policy_documents(user_id: int) -> list[dict]:
    return list_policy_documents_for_user(user_id)


def delete_policy_for_user(user_id: int, document_id: int) -> dict:
    from pathlib import Path

    record = get_policy_document_record(document_id, user_id)
    if not record:
        raise ValueError(f"Policy {document_id} not found for this user.")

    vector_ids = list_policy_clause_vector_ids_for_document(document_id, user_id)

    # 1. Remove vectors from ChromaDB using the exact vector IDs stored for this document
    collection_name = build_user_collection_name(user_id)
    try:
        db = get_vector_db(collection_name=collection_name)
        if vector_ids:
            db.delete(ids=vector_ids)
    except Exception:
        pass  # Best-effort; don't block the rest of the deletion

    # 2. Remove the stored PDF file from disk
    stored_path = record.get("stored_path") or ""
    stored_file = Path(stored_path)
    if stored_path and stored_file.is_file():
        try:
            stored_file.unlink()
        except OSError:
            pass

    # 3. Remove DB records (clauses + document)
    deleted = delete_policy_document_record(document_id, user_id)
    return {"deleted": deleted, "document_id": document_id, "filename": record["original_filename"]}
