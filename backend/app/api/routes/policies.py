from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.api.dependencies import CurrentUser
from backend.app.models.api import (
    PolicyDocumentResponse,
    PolicyQuestionRequest,
    PolicyQuestionResponse,
    PolicyUploadResponse,
)
from backend.app.services.policy_management_service import (
    delete_policy_for_user,
    list_user_policy_documents,
    upload_policy_for_user,
)
from backend.app.services.policy_query_service import answer_policy_question_for_user

router = APIRouter(prefix="/policies", tags=["policies"])


@router.post("/upload", response_model=PolicyUploadResponse)
async def upload_policy(current_user: CurrentUser, file: UploadFile = File(...)) -> PolicyUploadResponse:
    try:
        result = upload_policy_for_user(
            user_id=current_user["id"],
            original_filename=file.filename or "policy.pdf",
            file_bytes=await file.read(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PolicyUploadResponse(**result)


@router.get("", response_model=list[PolicyDocumentResponse])
async def get_policies(current_user: CurrentUser) -> list[PolicyDocumentResponse]:
    documents = list_user_policy_documents(current_user["id"])
    return [PolicyDocumentResponse(**document) for document in documents]


@router.delete("/{document_id}")
async def delete_policy(document_id: int, current_user: CurrentUser) -> dict:
    try:
        return delete_policy_for_user(current_user["id"], document_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/ask", response_model=PolicyQuestionResponse)
async def ask_policy_question(
    request: PolicyQuestionRequest,
    current_user: CurrentUser,
) -> PolicyQuestionResponse:
    return PolicyQuestionResponse(
        **answer_policy_question_for_user(current_user["id"], request.question)
    )
