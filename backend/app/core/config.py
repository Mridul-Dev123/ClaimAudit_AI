import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def load_environment() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(PROJECT_ROOT / "backend" / ".env", override=False)


load_environment()


def _parse_csv_env(name: str, default: list[str]) -> list[str]:
    raw_value = os.getenv(name, "")
    if not raw_value.strip():
        return default
    return [value.strip() for value in raw_value.split(",") if value.strip()]


class Settings:
    def __init__(self) -> None:
        self.app_title = "Claims Audit Engine"
        self.project_root = PROJECT_ROOT
        self.backend_dir = PROJECT_ROOT / "backend"
        self.data_dir = PROJECT_ROOT / "data"
        self.chroma_path = self.data_dir / "chroma_db"
        self.user_storage_dir = self.data_dir / "users"
        self.app_state_db = self.backend_dir / "app_state.db"
        self.supported_bill_extensions = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
        self.supported_policy_extensions = (".pdf",)
        self.default_policy_collection = "health_policies"
        self.session_lifetime_days = int(os.getenv("SESSION_LIFETIME_DAYS", "7"))
        self.reranker_model_name = "BAAI/bge-reranker-base"
        self.retrieval_fused_candidate_limit = 10
        self.retrieval_rrf_k = 60
        self.frontend_origins = _parse_csv_env(
            "FRONTEND_ORIGINS",
            ["http://127.0.0.1:5173", "http://localhost:5173"],
        )


settings = Settings()
