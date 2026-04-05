from fastapi import APIRouter

from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.claims import router as claims_router
from backend.app.api.routes.legacy import router as legacy_router
from backend.app.api.routes.policies import router as policies_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(policies_router)
api_router.include_router(claims_router)
api_router.include_router(legacy_router)
