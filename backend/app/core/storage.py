from pathlib import Path
from uuid import uuid4

from backend.app.core.config import settings


def get_user_root(user_id: int) -> Path:
    root = settings.user_storage_dir / str(user_id)
    root.mkdir(parents=True, exist_ok=True)
    return root


def get_user_policy_dir(user_id: int) -> Path:
    path = get_user_root(user_id) / "policies"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_user_bill_dir(user_id: int) -> Path:
    path = get_user_root(user_id) / "bills"
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_user_collection_name(user_id: int) -> str:
    return f"user_{user_id}_policies"


def validate_file_extension(filename: str | None, allowed_extensions: tuple[str, ...]) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in {extension.lower() for extension in allowed_extensions}:
        allowed = ", ".join(sorted(allowed_extensions))
        raise ValueError(f"Unsupported file type. Allowed extensions: {allowed}.")
    return suffix


def save_uploaded_bytes(directory: Path, original_filename: str, content: bytes) -> Path:
    suffix = Path(original_filename or "").suffix.lower()
    file_path = directory / f"{uuid4().hex}{suffix}"
    file_path.write_bytes(content)
    return file_path
