from typing import Annotated

from fastapi import Depends, Header, HTTPException

from backend.app.core.security import extract_bearer_token
from backend.app.services.auth_service import get_user_for_access_token


def get_current_access_token(authorization: str | None = Header(default=None)) -> str:
    raw_token = extract_bearer_token(authorization)
    if raw_token is None:
        raise HTTPException(status_code=401, detail="Invalid or missing access token.")
    return raw_token


def get_current_user(current_access_token: Annotated[str, Depends(get_current_access_token)]) -> dict:
    user = get_user_for_access_token(current_access_token)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or missing access token.")
    return user


CurrentAccessToken = Annotated[str, Depends(get_current_access_token)]
CurrentUser = Annotated[dict, Depends(get_current_user)]
