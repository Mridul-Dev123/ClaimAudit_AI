import os

from backend.app.core.config import load_environment, settings

load_environment()


def _ensure_google_api_key():
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if api_key:
        os.environ.setdefault("GOOGLE_API_KEY", api_key)

def get_vector_db(collection_name: str = "health_policies"):
    from langchain_chroma import Chroma
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    _ensure_google_api_key()
    settings.chroma_path.mkdir(parents=True, exist_ok=True)
    embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
    
    return Chroma(
        persist_directory=str(settings.chroma_path),
        embedding_function=embeddings,
        collection_name=collection_name,
    )
