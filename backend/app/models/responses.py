from pydantic import BaseModel
from typing import List, Optional

class AuditEvidence(BaseModel):
    rule_id: str
    page: int
    paragraph: int
    snippet: str

class ClaimLineItemResult(BaseModel):
    item_description: str
    decision: str # APPROVED, REJECTED, PARTIAL, PENDING
    approved_amount: float
    rejected_amount: float
    evidence: AuditEvidence
    confidence_score: float
    requires_manual_review: bool