from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable

from backend.app.core.config import settings
from backend.app.repositories.document_repository import list_policy_clause_records_for_user
from backend.app.services.rag_store import get_vector_db
from backend.app.services.reranker import rerank_documents

# Fix common PDF font ligature corruptions at retrieval time
# so even stale database records are cleaned before reaching UI/LLM
_LIGATURE_MAP = [
    ("Ɵ", "ti"),
    ("Ө", "ti"),
    ("ﬁ", "fi"),
    ("ﬂ", "fl"),
    ("ﬀ", "ff"),
    ("ﬃ", "ffi"),
    ("ﬄ", "ffl"),
    ("ƟƟ", "tti"),  # double hit
]


def sanitize_text(text: str) -> str:
    if not text:
        return text
    for bad, good in _LIGATURE_MAP:
        text = text.replace(bad, good)
    return text


@dataclass
class HybridRetrievalResult:
    documents: list[Any]
    global_context_summary: str


def hybrid_retrieve_documents(
    *,
    user_id: int,
    collection_name: str,
    vector_query: str,
    ranking_query: str,
    structured_score_fn: Callable[[dict], float],
    structured_limit: int = 8,
    vector_limit: int = 6,
    final_limit: int = 5,
) -> HybridRetrievalResult:
    rows = list_policy_clause_records_for_user(user_id)
    global_context_rows = [row for row in rows if str(row.get("chunk_type") or "").upper() == "GLOBAL_CONTEXT"]
    searchable_rows = [row for row in rows if str(row.get("chunk_type") or "").upper() != "GLOBAL_CONTEXT"]
    structured_docs = _rank_structured_rows(searchable_rows, structured_score_fn, limit=structured_limit)

    db = get_vector_db(collection_name=collection_name)
    vector_docs = list(db.similarity_search(vector_query, k=vector_limit))
    # Sanitize ligature corruptions from ChromaDB-stored text at retrieval time
    for doc in vector_docs:
        if hasattr(doc, "page_content") and doc.page_content:
            doc.page_content = sanitize_text(doc.page_content)
    fused_docs = reciprocal_rank_fusion([structured_docs, vector_docs], limit=settings.retrieval_fused_candidate_limit)
    global_context_summary = build_global_context_summary(global_context_rows)
    reranked_docs = rerank_documents(
        ranking_query,
        fused_docs,
        global_context_summary=global_context_summary,
        limit=final_limit,
    )
    return HybridRetrievalResult(documents=reranked_docs, global_context_summary=global_context_summary)


def reciprocal_rank_fusion(ranked_lists: list[list[Any]], *, limit: int | None = None) -> list[Any]:
    fused_scores: dict[str, float] = {}
    fused_docs: dict[str, Any] = {}

    for ranked_list in ranked_lists:
        for rank, document in enumerate(ranked_list, start=1):
            key = _document_key(document, fallback_index=rank)
            fused_docs[key] = document
            fused_scores[key] = fused_scores.get(key, 0.0) + (1.0 / (settings.retrieval_rrf_k + rank))

    ordered = sorted(fused_docs.items(), key=lambda item: fused_scores[item[0]], reverse=True)
    fused = []
    for key, document in ordered:
        metadata = dict(getattr(document, "metadata", {}) or {})
        metadata["rrf_score"] = round(fused_scores[key], 6)
        document.metadata = metadata
        fused.append(document)
        if limit is not None and len(fused) >= limit:
            break
    return fused


def build_global_context_summary(rows: list[dict]) -> str:
    if not rows:
        return ""
    lines = []
    for row in rows[:3]:
        section = str(row.get("section_header") or "General Context")
        text = " ".join(str(row.get("clause_text") or "").split())
        snippet = text[:220].strip()
        lines.append(f"{section}: {snippet}")
    return " | ".join(lines)


def document_from_clause_row(row: dict) -> Any:
    return SimpleNamespace(
        page_content=sanitize_text(row["clause_text"]),
        metadata={
            "rule_id": row["rule_id"],
            "page_number": row["page_number"],
            "paragraph_number": row["paragraph_number"],
            "section_header": sanitize_text(row["section_header"]),
            "rule_type": row["rule_type"],
            "limit_value": row["limit_value"],
            "chunk_type": row["chunk_type"],
            "benefit_name": sanitize_text(row["benefit_name"]),
            "coverage_scope": row["coverage_scope"],
            "waiting_period": row["waiting_period"],
            "keyword_blob": row["keyword_blob"],
            "source_file": row["source_file"],
        },
    )


def _rank_structured_rows(rows: list[dict], score_fn: Callable[[dict], float], *, limit: int) -> list[Any]:
    scored_rows = []
    for row in rows:
        score = score_fn(row)
        if score <= 0:
            continue
        scored_rows.append((row, score))

    scored_rows.sort(key=lambda item: item[1], reverse=True)
    documents = []
    for row, score in scored_rows[:limit]:
        document = document_from_clause_row(row)
        metadata = dict(getattr(document, "metadata", {}) or {})
        metadata["structured_score"] = round(float(score), 4)
        document.metadata = metadata
        documents.append(document)
    return documents


def _document_key(document: Any, fallback_index: int) -> str:
    metadata = dict(getattr(document, "metadata", {}) or {})
    rule_id = str(metadata.get("rule_id") or "").strip()
    if rule_id:
        return rule_id
    section_header = str(metadata.get("section_header") or "").strip()
    return f"{section_header or 'candidate'}:{fallback_index}"
