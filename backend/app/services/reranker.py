import math
import re
from functools import lru_cache
from typing import Any

from backend.app.core.config import settings

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def rerank_documents(
    query: str,
    documents: list[Any],
    *,
    global_context_summary: str = "",
    limit: int | None = None,
) -> list[Any]:
    if not documents:
        return []

    pair_texts = [_build_reranker_text(doc, global_context_summary) for doc in documents]
    scores = _score_document_pairs(query, pair_texts)
    ranked_pairs = sorted(zip(documents, scores), key=lambda pair: pair[1], reverse=True)
    ranked_documents = []
    for document, score in ranked_pairs:
        metadata = dict(getattr(document, "metadata", {}) or {})
        metadata["rerank_score"] = round(float(score), 4)
        if global_context_summary:
            metadata["global_context_summary"] = global_context_summary
        document.metadata = metadata
        ranked_documents.append(document)
        if limit is not None and len(ranked_documents) >= limit:
            break
    return ranked_documents


def _score_document_pairs(query: str, pair_texts: list[str]) -> list[float]:
    model = _get_cross_encoder()
    if model is not None:
        try:
            raw_scores = model.predict([(query, text) for text in pair_texts])
            return [_normalize_model_score(score) for score in raw_scores]
        except Exception:
            pass
    return [_fallback_pair_score(query, text) for text in pair_texts]


@lru_cache(maxsize=1)
def _get_cross_encoder():
    try:
        from sentence_transformers import CrossEncoder

        return CrossEncoder(settings.reranker_model_name)
    except Exception:
        return None


def _normalize_model_score(score: Any) -> float:
    try:
        value = float(score)
    except (TypeError, ValueError):
        return 0.0
    return round(1.0 / (1.0 + math.exp(-value)), 4)


def _fallback_pair_score(query: str, text: str) -> float:
    query_tokens = set(TOKEN_PATTERN.findall((query or "").lower()))
    text_tokens = set(TOKEN_PATTERN.findall((text or "").lower()))
    if not query_tokens:
        return 0.0
    overlap = len(query_tokens & text_tokens) / len(query_tokens)
    phrase_bonus = 0.2 if query.lower() in text.lower() else 0.0
    return round(min(overlap + phrase_bonus, 0.99), 4)


def _build_reranker_text(document: Any, global_context_summary: str) -> str:
    metadata = dict(getattr(document, "metadata", {}) or {})
    clause_text = " ".join((getattr(document, "page_content", "") or "").split())
    parts = [
        f"Section: {metadata.get('section_header') or 'Unknown Section'}",
        f"Rule Type: {metadata.get('rule_type') or 'UNKNOWN'}",
        f"Benefit: {metadata.get('benefit_name') or ''}",
        f"Scope: {metadata.get('coverage_scope') or ''}",
        f"Waiting Period: {metadata.get('waiting_period') or ''}",
        f"Clause: {clause_text}",
    ]
    if global_context_summary:
        parts.append(f"Global Context: {global_context_summary}")
    return "\n".join(part for part in parts if part.strip())
