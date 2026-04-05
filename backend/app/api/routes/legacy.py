from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.models.responses import AuditResponse

router = APIRouter(tags=["legacy"])


@router.post("/audit", response_model=AuditResponse)
async def legacy_audit_endpoint(file: UploadFile = File(...)) -> AuditResponse:
    raise HTTPException(
        status_code=410,
        detail="Use /auth/register or /auth/login first, then submit bills to /claims/audit.",
    )
