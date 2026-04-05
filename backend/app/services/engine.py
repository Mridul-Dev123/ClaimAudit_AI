import re
from typing import Any

from backend.app.models.responses import AuditEvidence, ClaimLineItemResult
from backend.app.services.adjudicator import adjudicate
from backend.app.services.parser import infer_rule_metadata
from backend.app.services.retrieval import hybrid_retrieve_documents

MANUAL_REVIEW_THRESHOLD = 0.35
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def reconcile_claim(bill_data, collection_name: str = "health_policies", user_id: int | None = None):
    results = []

    for item in bill_data.items:
        if user_id is not None:
            retrieval_result = hybrid_retrieve_documents(
                user_id=user_id,
                collection_name=collection_name,
                vector_query=_build_query(item),
                ranking_query=_build_query(item),
                structured_score_fn=lambda row: _score_candidate_from_record(item, row),
                structured_limit=8,
                vector_limit=5,
                final_limit=5,
            )
            docs = retrieval_result.documents
            global_context_summary = retrieval_result.global_context_summary
        else:
            from backend.app.services.rag_store import get_vector_db

            db = get_vector_db(collection_name=collection_name)
            docs = list(db.similarity_search(_build_query(item), k=5))
            global_context_summary = ""
        candidates = _select_best_candidates(item, docs)
        best_candidate = candidates[0] if candidates else None

        if best_candidate is not None and len(candidates) > 1:
            combined_snippets = []
            for i, c in enumerate(candidates, start=1):
                rule_id = c["evidence"].rule_id
                snippet = c["evidence"].snippet
                if snippet:
                    combined_snippets.append(f"[Clause {i} - {rule_id}]:\n{snippet}")
            best_candidate["evidence"].snippet = "\n\n".join(combined_snippets)
            best_candidate["evidence"].rule_id = "MULTIPLE_CLAUSES"

        if (
            best_candidate is None
            or best_candidate["confidence"] < MANUAL_REVIEW_THRESHOLD
            or (
                global_context_summary
                and best_candidate["rule"]["type"] in {"LIMIT", "COVERED", "INCLUSION"}
            )
        ):
            results.append(_build_manual_review_result(item, best_candidate))
            continue

        adjudication = adjudicate(item, best_candidate["rule"])
        if adjudication["decision"] == "PENDING":
            results.append(_build_manual_review_result(item, best_candidate))
            continue

        results.append(
            ClaimLineItemResult(
                item_description=item.service_description,
                decision=adjudication["decision"],
                approved_amount=adjudication["approved_amount"],
                rejected_amount=adjudication["rejected_amount"],
                evidence=best_candidate["evidence"],
                confidence_score=round(best_candidate["confidence"], 3),
                requires_manual_review=adjudication.get("manual_review", False),
            )
        )

    return results


def _build_query(item) -> str:
    code = f" code {item.service_code}" if item.service_code else ""
    return (
        f"coverage exclusion limit policy clause for {item.service_description}{code} "
        f"cost {item.cost} quantity {item.quantity}"
    )


def _select_best_candidates(item, docs) -> list[dict[str, Any]]:
    docs = docs or []
    if not docs:
        return []
    candidates = [_build_candidate(item, doc) for doc in docs]
    candidates.sort(key=lambda c: c["confidence"], reverse=True)
    return candidates[:3]


def _build_candidate(item, doc) -> dict[str, Any]:
    metadata = dict(getattr(doc, "metadata", {}) or {})
    text = " ".join((getattr(doc, "page_content", "") or "").split())

    inferred_rule_type, inferred_limit_value = infer_rule_metadata(text)
    rule_type = str(metadata.get("rule_type") or inferred_rule_type or "UNKNOWN").upper()
    limit_value = _coerce_float(metadata.get("limit_value"))
    if limit_value is None:
        limit_value = inferred_limit_value

    page_number = _coerce_int(metadata.get("page_number"))
    if page_number is None:
        page_number = _coerce_int((metadata.get("dl_meta") or {}).get("page_no")) or 0

    paragraph_number = _coerce_int(metadata.get("paragraph_number")) or 1
    rule_id = str(metadata.get("rule_id") or f"POLICY-P{page_number}-PARA{paragraph_number}")

    evidence = AuditEvidence(
        rule_id=rule_id,
        page=page_number,
        paragraph=paragraph_number,
        snippet=_build_snippet(text, item.service_description, item.service_code),
    )

    return {
        "rule": {"type": rule_type, "limit_value": limit_value},
        "evidence": evidence,
        "confidence": _score_candidate(item, text, rule_type, metadata),
    }


def _score_candidate(item, text: str, rule_type: str, metadata: dict[str, Any] | None = None) -> float:
    normalized_text = text.lower()
    description = item.service_description.lower().strip()
    description_tokens = set(_tokenize(description))
    text_tokens = set(_tokenize(normalized_text))

    overlap_score = 0.0
    if description_tokens:
        overlap_score = len(description_tokens & text_tokens) / len(description_tokens)

    phrase_bonus = 0.2 if description and description in normalized_text else 0.0
    code_bonus = 0.35 if item.service_code and item.service_code.lower() in normalized_text else 0.0
    rule_bonus = 0.15 if rule_type != "UNKNOWN" else 0.0
    metadata_tokens = set(
        _tokenize(
            " ".join(
                [
                    str((metadata or {}).get("section_header") or ""),
                    str((metadata or {}).get("benefit_name") or ""),
                    str((metadata or {}).get("coverage_scope") or ""),
                    str((metadata or {}).get("waiting_period") or ""),
                    str((metadata or {}).get("keyword_blob") or ""),
                ]
            )
        )
    )
    metadata_overlap = len(description_tokens & metadata_tokens) / len(description_tokens) if description_tokens and metadata_tokens else 0.0
    rerank_bonus = float((metadata or {}).get("rerank_score") or 0.0) * 0.45
    rrf_bonus = min(float((metadata or {}).get("rrf_score") or 0.0) * 20, 0.12)

    return round(
        min(overlap_score + phrase_bonus + code_bonus + rule_bonus + (metadata_overlap * 0.35) + rerank_bonus + rrf_bonus, 0.99),
        3,
    )


def _score_candidate_from_record(item, row: dict[str, Any]) -> float:
    return _score_candidate(
        item,
        str(row.get("clause_text") or ""),
        str(row.get("rule_type") or "UNKNOWN"),
        row,
    )


def _build_snippet(text: str, description: str, service_code: str) -> str:
    # Do not substring randomly, let the UI/LLM see the full chunk context
    return text.strip()


def _build_manual_review_result(item, candidate: dict[str, Any] | None) -> ClaimLineItemResult:
    evidence = (
        candidate["evidence"]
        if candidate is not None
        else AuditEvidence(
            rule_id="MANUAL_REVIEW",
            page=0,
            paragraph=0,
            snippet="No sufficiently precise policy clause was matched for autonomous adjudication.",
        )
    )
    confidence_score = round(candidate["confidence"], 3) if candidate is not None else 0.0

    billed_amount = 0.0
    try:
        billed_amount = round(float(item.cost or 0) * int(item.quantity or 1), 2)
    except (TypeError, ValueError):
        pass

    return ClaimLineItemResult(
        item_description=item.service_description,
        decision="PENDING",
        approved_amount=0.0,
        rejected_amount=billed_amount,
        evidence=evidence,
        confidence_score=confidence_score,
        requires_manual_review=True,
    )


def _tokenize(value: str) -> list[str]:
    return TOKEN_PATTERN.findall(value.lower())


def _coerce_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _coerce_float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None
