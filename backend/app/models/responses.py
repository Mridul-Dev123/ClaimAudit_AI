from typing import List

from pydantic import BaseModel, Field

from backend.app.models.bills import HospitalBill

class AuditEvidence(BaseModel):
    rule_id: str
    page: int = Field(ge=0)
    paragraph: int = Field(ge=0)
    snippet: str

class ClaimLineItemResult(BaseModel):
    item_description: str
    decision: str  # APPROVED, REJECTED, PARTIAL, PENDING
    approved_amount: float
    rejected_amount: float
    evidence: AuditEvidence
    confidence_score: float = Field(ge=0.0, le=1.0)
    requires_manual_review: bool


class AuditResponse(BaseModel):
    bill_summary: HospitalBill
    audit_results: List[ClaimLineItemResult]
