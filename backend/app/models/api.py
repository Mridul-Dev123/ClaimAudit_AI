from typing import List

from pydantic import BaseModel, EmailStr, Field

from backend.app.models.responses import AuditEvidence, AuditResponse


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(default="", max_length=255)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class AuthResponse(BaseModel):
    user_id: int
    email: EmailStr
    full_name: str = ""
    access_token: str
    token_type: str = "bearer"


class UserProfileResponse(BaseModel):
    user_id: int
    email: EmailStr
    full_name: str = ""


class PolicyUploadResponse(BaseModel):
    document_id: int
    original_filename: str
    stored_path: str
    chunks_ingested: int
    collection_name: str


class PolicyDocumentResponse(BaseModel):
    document_id: int
    original_filename: str
    stored_path: str
    uploaded_at: str


class PolicyQuestionRequest(BaseModel):
    question: str = Field(min_length=3)


class PolicyQuestionResponse(BaseModel):
    answer: str
    citations: List[AuditEvidence]
    requires_manual_review: bool


class BillAuditResponse(AuditResponse):
    bill_upload_id: int
