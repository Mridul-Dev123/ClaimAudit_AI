import re
from typing import Any

from backend.app.core.security import utc_now_iso
from backend.app.core.storage import build_user_collection_name
from backend.app.models.responses import AuditEvidence
from backend.app.repositories.document_repository import create_question_log_record
from backend.app.services.parser import infer_rule_metadata
from backend.app.services.retrieval import hybrid_retrieve_documents

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STRUCTURED_RESULT_LIMIT = 8
VECTOR_RESULT_LIMIT = 6


def answer_policy_question_for_user(user_id: int, question: str) -> dict:
    collection_name = build_user_collection_name(user_id)
    retrieval_result = hybrid_retrieve_documents(
        user_id=user_id,
        collection_name=collection_name,
        vector_query=question,
        ranking_query=question,
        structured_score_fn=lambda row: _score_question_match(question, row["clause_text"], row),
        structured_limit=STRUCTURED_RESULT_LIMIT,
        vector_limit=VECTOR_RESULT_LIMIT,
        final_limit=4,
    )
    docs = retrieval_result.documents

    if not docs:
        answer = "I could not find any uploaded policy clauses for this user yet. Upload a policy PDF first."
        create_question_log_record(user_id, question, answer, utc_now_iso())
        return {
            "answer": answer,
            "citations": [],
            "requires_manual_review": True,
        }

    ranked = sorted(
        (_build_question_candidate(question, doc) for doc in docs),
        key=lambda candidate: candidate["score"],
        reverse=True,
    )
    top_candidates = ranked[:3]
    primary = top_candidates[0]

    answer = _compose_answer(primary, question, retrieval_result.global_context_summary, all_candidates=top_candidates)
    create_question_log_record(user_id, question, answer, utc_now_iso())
    return {
        "answer": answer,
        "citations": [candidate["evidence"] for candidate in top_candidates],
        "requires_manual_review": (
            primary["score"] < 0.3
            or primary["rule_type"] == "UNKNOWN"
            or bool(retrieval_result.global_context_summary and primary["rule_type"] in {"LIMIT", "COVERED", "INCLUSION"})
        ),
    }


def _build_question_candidate(question: str, doc) -> dict:
    metadata = dict(getattr(doc, "metadata", {}) or {})
    text = " ".join((getattr(doc, "page_content", "") or "").split())
    rule_type, limit_value = infer_rule_metadata(text)

    page = int(metadata.get("page_number") or (metadata.get("dl_meta") or {}).get("page_no") or 0)
    paragraph = int(metadata.get("paragraph_number") or 1)
    evidence = AuditEvidence(
        rule_id=str(metadata.get("rule_id") or f"POLICY-P{page}-PARA{paragraph}"),
        page=page,
        paragraph=paragraph,
        snippet=_build_snippet(text, question),
    )

    return {
        "score": _score_question_match(question, text, metadata),
        "rule_type": str(metadata.get("rule_type") or rule_type or "UNKNOWN").upper(),
        "limit_value": metadata.get("limit_value") or limit_value,
        "evidence": evidence,
    }


def _compose_answer(candidate: dict, question: str, global_context_summary: str = "", all_candidates: list | None = None) -> str:
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.prompts import PromptTemplate

    rule_type = candidate.get("rule_type", "UNKNOWN")
    limit_value = candidate.get("limit_value")

    if rule_type == "EXCLUSION":
        preamble = f"Based on the most relevant uploaded policy clause, this appears **EXCLUDED** for the question: '{question}'.\n\n**AI Analysis:**\n"
    elif rule_type == "LIMIT" and limit_value is not None:
        preamble = f"Based on the uploaded policy, this appears conditionally covered with a monetary limit of **{limit_value}**.\n\n**AI Analysis:**\n"
    elif rule_type in {"COVERED", "INCLUSION"}:
        preamble = "Based on the uploaded policy, this appears **COVERED**, subject to the exact conditions in the cited clause.\n\n**AI Analysis:**\n"
    else:
        preamble = "I found related policy text, but the exact rule is flagged for manual review.\n\n**AI Analysis:**\n"

    # Build a combined policy context from ALL retrieved citation chunks
    chunks_to_use = all_candidates if all_candidates else [candidate]
    combined_snippets = []
    for i, c in enumerate(chunks_to_use, start=1):
        rule_id = getattr(c.get("evidence"), "rule_id", f"Clause {i}")
        snippet = getattr(c.get("evidence"), "snippet", "")
        if snippet:
            combined_snippets.append(f"[Clause {i} - {rule_id}]:\n{snippet}")
    full_context = "\n\n".join(combined_snippets)

    try:
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.1)
        prompt_text = (
            "You are an expert insurance auditor. Analyze ALL provided policy clauses to answer the user's question.\n"
            "Synthesize information across all clauses — do not just summarize one. Be clear, accurate, and professional.\n"
            "If coverage limits, waiting periods, or exclusions are mentioned in any clause, include them.\n"
            "Keep the final analysis to 4-5 sentences maximum.\n\n"
            "Question: {question}\n\n"
            "Retrieved Policy Clauses:\n{snippets}\n\n"
            "Global Policy Context:\n{context}\n\n"
            "Analysis:"
        )
        prompt = PromptTemplate.from_template(prompt_text)
        formatted_prompt = prompt.format(
            question=question,
            snippets=full_context,
            context=global_context_summary or "None provided."
        )

        response = llm.invoke(formatted_prompt)
        return f"{preamble}{response.content.strip()}"
    except Exception as e:
        return f"{preamble}(AI Generation failed: {str(e)})"


def _score_question_match(question: str, text: str, metadata: dict[str, Any] | None = None) -> float:
    question_tokens = set(TOKEN_PATTERN.findall(question.lower()))
    text_tokens = set(TOKEN_PATTERN.findall(text.lower()))
    if not question_tokens:
        return 0.0
    overlap = len(question_tokens & text_tokens) / len(question_tokens)
    phrase_bonus = 0.2 if question.lower() in text.lower() else 0.0
    metadata_tokens = set(
        TOKEN_PATTERN.findall(
            " ".join(
                [
                    str((metadata or {}).get("section_header") or ""),
                    str((metadata or {}).get("benefit_name") or ""),
                    str((metadata or {}).get("coverage_scope") or ""),
                    str((metadata or {}).get("waiting_period") or ""),
                    str((metadata or {}).get("keyword_blob") or ""),
                ]
            ).lower()
        )
    )
    metadata_overlap = len(question_tokens & metadata_tokens) / len(question_tokens) if metadata_tokens else 0.0
    rerank_bonus = float((metadata or {}).get("rerank_score") or 0.0) * 0.45
    rrf_bonus = min(float((metadata or {}).get("rrf_score") or 0.0) * 20, 0.12)
    return round(min(overlap + phrase_bonus + (metadata_overlap * 0.35) + rerank_bonus + rrf_bonus, 0.99), 3)


def _build_snippet(text: str, question: str) -> str:
    # Instead of randomly substringing the text based on word matches (which breaks context),
    # feed the entire parsed clause to the UI and the LLM analysis prompt.
    return text.strip()



