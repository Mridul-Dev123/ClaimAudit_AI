from fastapi import APIRouter, HTTPException

from backend.app.api.dependencies import CurrentAccessToken, CurrentUser
from backend.app.models.api import (
    AuthResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegisterRequest,
)
from backend.app.services.auth_service import (
    authenticate_user_credentials,
    create_access_token,
    register_user,
    revoke_access_token,
)

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=AuthResponse)
async def register(request: UserRegisterRequest) -> AuthResponse:
    try:
        user = register_user(request.email, request.password, request.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return AuthResponse(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        access_token=create_access_token(user["id"]),
    )


@router.post("/auth/login", response_model=AuthResponse)
async def login(request: UserLoginRequest) -> AuthResponse:
    user = authenticate_user_credentials(request.email, request.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    return AuthResponse(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        access_token=create_access_token(user["id"]),
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_me(current_user: CurrentUser) -> UserProfileResponse:
    return UserProfileResponse(
        user_id=current_user["id"],
        email=current_user["email"],
        full_name=current_user.get("full_name", ""),
    )


@router.post("/auth/logout")
async def logout(current_access_token: CurrentAccessToken) -> dict:
    revoke_access_token(current_access_token)
    return {"signed_out": True}
