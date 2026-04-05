from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.api.dependencies import CurrentUser
from backend.app.models.api import BillAuditResponse
from backend.app.services.claim_audit_service import audit_bill_for_user

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post("/audit", response_model=BillAuditResponse)
async def audit_claim(current_user: CurrentUser, file: UploadFile = File(...)) -> BillAuditResponse:
    try:
        result = audit_bill_for_user(
            user_id=current_user["id"],
            original_filename=file.filename or "bill.jpg",
            file_bytes=await file.read(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return BillAuditResponse(**result)
