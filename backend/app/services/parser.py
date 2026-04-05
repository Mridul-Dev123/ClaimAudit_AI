import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

EXCLUSION_KEYWORDS = (
    "excluded",
    "not covered",
    "no coverage",
    "shall not be payable",
    "is not payable",
    "not admissible",
)
LIMIT_KEYWORDS = ("limit", "up to", "maximum", "capped", "cap", "not exceed")
COVERAGE_KEYWORDS = ("covered", "eligible", "payable", "reimbursable", "admissible")
WAITING_PERIOD_PATTERN = re.compile(
    r"waiting period(?: of)?\s+([0-9]{1,3})\s+(day|days|month|months|year|years)",
    flags=re.IGNORECASE,
)
CURRENCY_PATTERN = re.compile(
    r"(?:rs\.?|inr|usd|\$)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)|([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:rs\.?|inr|usd|dollars?)",
    flags=re.IGNORECASE,
)
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "for",
    "if",
    "in",
    "is",
    "of",
    "on",
    "or",
    "the",
    "this",
    "to",
    "under",
    "with",
}
BENEFIT_SECTION_HINTS = (
    "room rent",
    "icu",
    "ambulance",
    "maternity",
    "cataract",
    "knee replacement",
    "day care",
    "organ donor",
    "pre-existing",
    "ayush",
    "diagnostic",
    "surgery",
)
SCOPE_KEYWORDS = {
    "INPATIENT": ("inpatient", "hospitalization", "hospitalisation", "admission"),
    "DAYCARE": ("day care", "daycare"),
    "MATERNITY": ("maternity", "childbirth", "delivery"),
    "OUTPATIENT": ("outpatient", "opd"),
    "DIAGNOSTIC": ("diagnostic", "diagnostics", "lab", "laboratory", "scan"),
}
GLOBAL_CONTEXT_SECTION_KEYWORDS = (
    "general exclusion",
    "general exclusions",
    "exclusion",
    "waiting period",
    "permanent exclusion",
    "definition",
)
ALLOWED_RULE_TYPES = {"EXCLUSION", "LIMIT", "COVERED", "INCLUSION", "UNKNOWN", "GLOBAL_CONTEXT"}
ALLOWED_CHUNK_TYPES = {
    "CLAUSE",
    "DEFINITION",
    "EXCLUSION_SECTION",
    "WAITING_PERIOD",
    "TABLE",
    "GLOBAL_CONTEXT",
}


class PolicyChunkSchema(BaseModel):
    source_file: str = ""
    page_number: int = Field(default=0, ge=0)
    paragraph_number: int = Field(default=0, ge=0)
    section_header: str = "Unknown Section"
    rule_type: str = "UNKNOWN"
    limit_value: float | None = Field(default=None, ge=0)
    rule_id: str
    chunk_index: int = Field(default=0, ge=0)
    chunk_type: str = "CLAUSE"
    benefit_name: str = ""
    coverage_scope: str = ""
    waiting_period: str = ""
    keyword_blob: str = ""
    vector_id: str = ""


def load_policy_document(file_path: str):
    """
    Uses Docling to parse PDF and split into chunks while preserving 
    page numbers and section headers in metadata.
    """
    from langchain_docling import DoclingLoader
    from langchain_docling.loader import ExportType

    # DOC_CHUNKS mode automatically handles semantic chunking for you
    loader = DoclingLoader(
        file_path=file_path,
        export_type=ExportType.DOC_CHUNKS 
    )
    
    docs = loader.load()
    docs = annotate_policy_chunks(docs, file_path)
    print(f"Successfully parsed {len(docs)} chunks from {file_path}")
    return docs


def annotate_policy_chunks(docs, file_path: str):
    paragraph_counters = defaultdict(int)
    policy_name = Path(file_path).stem.upper()
    normalized_docs = []

    for index, doc in enumerate(docs, start=1):
        if hasattr(doc, "page_content") and isinstance(doc.page_content, str):
            doc.page_content = doc.page_content.replace("Ө", "ti").replace("Ɵ", "ti").replace("ﬁ", "fi").replace("ﬂ", "fl")
        metadata = dict(doc.metadata or {})
        page_number = _extract_page_number(metadata)
        paragraph_counters[page_number] += 1
        paragraph_number = paragraph_counters[page_number]
        section_header = _extract_section_header(metadata)
        rule_type, limit_value = infer_rule_metadata(doc.page_content)
        chunk_type = infer_chunk_type(doc.page_content, section_header)
        benefit_name = infer_benefit_name(doc.page_content, section_header)
        coverage_scope = infer_coverage_scope(doc.page_content, section_header)
        waiting_period = extract_waiting_period(doc.page_content)
        keyword_blob = build_keyword_blob(doc.page_content, section_header, benefit_name, coverage_scope)

        metadata.update(
            {
                "source_file": Path(file_path).name,
                "page_number": page_number,
                "paragraph_number": paragraph_number,
                "section_header": section_header,
                "rule_type": rule_type,
                "limit_value": limit_value,
                "rule_id": f"{policy_name}-P{page_number}-PARA{paragraph_number}",
                "chunk_index": index,
                "chunk_type": chunk_type,
                "benefit_name": benefit_name,
                "coverage_scope": coverage_scope,
                "waiting_period": waiting_period,
                "keyword_blob": keyword_blob,
            }
        )
        doc.metadata = verify_chunk_metadata(metadata, doc.page_content)
        normalized_docs.append(doc)

    global_context_doc = build_global_context_document(normalized_docs, file_path)
    if global_context_doc is not None:
        normalized_docs.append(global_context_doc)

    return normalized_docs


def infer_rule_metadata(text: str):
    normalized_text = " ".join((text or "").split())
    lower_text = normalized_text.lower()

    if any(keyword in lower_text for keyword in EXCLUSION_KEYWORDS):
        return "EXCLUSION", None

    limit_value = _extract_limit_value(normalized_text)
    if limit_value is not None and any(keyword in lower_text for keyword in LIMIT_KEYWORDS):
        return "LIMIT", limit_value

    if any(keyword in lower_text for keyword in COVERAGE_KEYWORDS):
        return "COVERED", None

    return "UNKNOWN", limit_value


def infer_chunk_type(text: str, section_header: str = "") -> str:
    lower_text = " ".join((text or "").split()).lower()
    lower_section = (section_header or "").lower()
    if "definition" in lower_section or lower_text.startswith('"') or "means" in lower_text[:120]:
        return "DEFINITION"
    if "exclusion" in lower_section:
        return "EXCLUSION_SECTION"
    if "waiting period" in lower_section or "waiting period" in lower_text:
        return "WAITING_PERIOD"
    if "table" in lower_section:
        return "TABLE"
    return "CLAUSE"


def infer_benefit_name(text: str, section_header: str = "") -> str:
    normalized_header = " ".join((section_header or "").split())
    if normalized_header and normalized_header.lower() != "unknown section":
        return normalized_header

    lower_text = " ".join((text or "").split()).lower()
    for hint in BENEFIT_SECTION_HINTS:
        if hint in lower_text:
            return hint.title()

    sentence = re.split(r"[.;:\n]", text or "", maxsplit=1)[0]
    phrase_match = re.match(
        r"\s*([A-Za-z0-9()/,\- ]{3,80}?)\s+(?:is|are|shall be|will be|would be|covered|excluded|payable)",
        sentence,
        flags=re.IGNORECASE,
    )
    if phrase_match:
        return " ".join(phrase_match.group(1).split())[:80]
    return ""


def infer_coverage_scope(text: str, section_header: str = "") -> str:
    candidate = f"{section_header} {text}".lower()
    scopes = [scope for scope, keywords in SCOPE_KEYWORDS.items() if any(word in candidate for word in keywords)]
    return ",".join(scopes)


def extract_waiting_period(text: str) -> str:
    match = WAITING_PERIOD_PATTERN.search(text or "")
    if not match:
        return ""
    quantity, unit = match.groups()
    return f"{quantity} {unit.lower()}"


def build_keyword_blob(
    text: str,
    section_header: str = "",
    benefit_name: str = "",
    coverage_scope: str = "",
) -> str:
    tokens = []
    for source in (section_header, benefit_name, coverage_scope.replace(",", " "), text):
        tokens.extend(TOKEN_PATTERN.findall((source or "").lower()))
    keywords = []
    seen = set()
    for token in tokens:
        if len(token) < 3 or token in STOP_WORDS or token in seen:
            continue
        seen.add(token)
        keywords.append(token)
        if len(keywords) >= 24:
            break
    return " ".join(keywords)


def build_clause_records(docs, *, document_id: int, user_id: int, created_at: str) -> list[dict]:
    records = []
    for doc in docs:
        metadata = verify_chunk_metadata(dict(doc.metadata or {}), getattr(doc, "page_content", ""))
        records.append(
            {
                "document_id": document_id,
                "user_id": user_id,
                "rule_id": str(metadata.get("rule_id") or ""),
                "source_file": str(metadata.get("source_file") or ""),
                "section_header": str(metadata.get("section_header") or "Unknown Section"),
                "page_number": _extract_page_number(metadata),
                "paragraph_number": _coerce_int(metadata.get("paragraph_number")) or 0,
                "chunk_index": _coerce_int(metadata.get("chunk_index")) or 0,
                "chunk_type": str(metadata.get("chunk_type") or "CLAUSE"),
                "rule_type": str(metadata.get("rule_type") or "UNKNOWN"),
                "clause_text": " ".join((getattr(doc, "page_content", "") or "").split()),
                "limit_value": _coerce_float(metadata.get("limit_value")),
                "benefit_name": str(metadata.get("benefit_name") or ""),
                "coverage_scope": str(metadata.get("coverage_scope") or ""),
                "waiting_period": str(metadata.get("waiting_period") or ""),
                "keyword_blob": str(metadata.get("keyword_blob") or ""),
                "vector_id": str(metadata.get("vector_id") or metadata.get("rule_id") or ""),
                "created_at": created_at,
            }
        )
    return records


def verify_chunk_metadata(metadata: dict[str, Any], text: str) -> dict[str, Any]:
    normalized_text = " ".join((text or "").split())
    lower_text = normalized_text.lower()
    rule_type = str(metadata.get("rule_type") or "UNKNOWN").upper()
    if rule_type not in ALLOWED_RULE_TYPES:
        rule_type = "UNKNOWN"

    chunk_type = str(metadata.get("chunk_type") or "CLAUSE").upper()
    if chunk_type not in ALLOWED_CHUNK_TYPES:
        chunk_type = "CLAUSE"

    limit_value = _coerce_float(metadata.get("limit_value"))
    if rule_type == "LIMIT" and limit_value is None:
        inferred_limit = _extract_limit_value(normalized_text)
        limit_value = inferred_limit
        if inferred_limit is None:
            rule_type = "UNKNOWN"
    if rule_type != "LIMIT" and limit_value is not None and not any(keyword in lower_text for keyword in LIMIT_KEYWORDS):
        limit_value = None
    if chunk_type == "GLOBAL_CONTEXT":
        rule_type = "GLOBAL_CONTEXT"
        limit_value = None

    verified = PolicyChunkSchema(
        source_file=str(metadata.get("source_file") or ""),
        page_number=_coerce_int(metadata.get("page_number")) or 0,
        paragraph_number=_coerce_int(metadata.get("paragraph_number")) or 0,
        section_header=str(metadata.get("section_header") or "Unknown Section").strip() or "Unknown Section",
        rule_type=rule_type,
        limit_value=limit_value,
        rule_id=str(metadata.get("rule_id") or "UNSPECIFIED-RULE"),
        chunk_index=_coerce_int(metadata.get("chunk_index")) or 0,
        chunk_type=chunk_type,
        benefit_name=str(metadata.get("benefit_name") or "").strip()[:120],
        coverage_scope=str(metadata.get("coverage_scope") or "").strip()[:80],
        waiting_period=str(metadata.get("waiting_period") or extract_waiting_period(normalized_text)).strip()[:60],
        keyword_blob=str(
            metadata.get("keyword_blob")
            or build_keyword_blob(
                normalized_text,
                str(metadata.get("section_header") or ""),
                str(metadata.get("benefit_name") or ""),
                str(metadata.get("coverage_scope") or ""),
            )
        ).strip(),
        vector_id=str(metadata.get("vector_id") or ""),
    )
    if hasattr(verified, "model_dump"):
        return verified.model_dump()
    return verified.dict()


def build_global_context_document(docs, file_path: str):
    selected_docs = [doc for doc in docs if _is_global_context_candidate(doc)]
    if not selected_docs:
        return None

    from langchain_core.documents import Document

    policy_name = Path(file_path).stem.upper()
    summary_text = summarize_global_context(selected_docs)
    metadata = verify_chunk_metadata(
        {
            "source_file": Path(file_path).name,
            "page_number": 0,
            "paragraph_number": 0,
            "section_header": "Global Context Summary",
            "rule_type": "GLOBAL_CONTEXT",
            "limit_value": None,
            "rule_id": f"{policy_name}-GLOBAL-CONTEXT",
            "chunk_index": len(docs) + 1,
            "chunk_type": "GLOBAL_CONTEXT",
            "benefit_name": "General Exclusions and Conditions",
            "coverage_scope": "",
            "waiting_period": "",
            "keyword_blob": build_keyword_blob(summary_text, "Global Context Summary"),
        },
        summary_text,
    )
    return Document(page_content=summary_text, metadata=metadata)


def summarize_global_context(docs) -> str:
    snippets = []
    for doc in docs[:4]:
        metadata = dict(getattr(doc, "metadata", {}) or {})
        section = str(metadata.get("section_header") or "General Context")
        page = _extract_page_number(metadata)
        text = " ".join((getattr(doc, "page_content", "") or "").split())
        snippets.append(f"[Page {page}] {section}: {text[:180].strip()}")
    return "General exclusions and overriding policy conditions. " + " | ".join(snippets)


def _is_global_context_candidate(doc) -> bool:
    metadata = dict(getattr(doc, "metadata", {}) or {})
    section = str(metadata.get("section_header") or "").lower()
    text = " ".join((getattr(doc, "page_content", "") or "").split()).lower()
    if any(keyword in section for keyword in GLOBAL_CONTEXT_SECTION_KEYWORDS):
        return True
    return (
        str(metadata.get("rule_type") or "").upper() == "EXCLUSION"
        and any(
            phrase in text
            for phrase in (
                "all expenses",
                "any claim arising",
                "not covered",
                "shall not be payable",
                "not admissible",
            )
        )
    )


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


def _extract_page_number(metadata: dict[str, Any]) -> int:
    dl_meta = metadata.get("dl_meta") or {}
    for candidate in (metadata.get("page_number"), metadata.get("page"), dl_meta.get("page_no")):
        try:
            if candidate is not None and candidate != "":
                return int(candidate)
        except (TypeError, ValueError):
            continue
    return 0


def _extract_section_header(metadata: dict[str, Any]) -> str:
    dl_meta = metadata.get("dl_meta") or {}
    heading = metadata.get("section_header") or metadata.get("heading") or dl_meta.get("heading")
    if isinstance(heading, list):
        return " > ".join(str(part) for part in heading if part)
    return str(heading or "Unknown Section")


def _extract_limit_value(text: str) -> float | None:
    for match in CURRENCY_PATTERN.finditer(text):
        amount = match.group(1) or match.group(2)
        if amount:
            try:
                return float(amount.replace(",", ""))
            except ValueError:
                continue
    return None
