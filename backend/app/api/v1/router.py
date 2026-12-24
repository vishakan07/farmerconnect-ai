from fastapi import APIRouter

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.market import router as market_router
from app.api.v1.endpoints.intelligence import router as intel_router
from app.api.v1.endpoints.admin import router as admin_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(market_router)
api_router.include_router(intel_router)
api_router.include_router(admin_router)

