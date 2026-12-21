from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.intake import router as intake_router
from app.api.v1.optimizations import router as optimizations_router
from app.api.v1.workloads import router as workloads_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(workloads_router)
api_router.include_router(intake_router)
api_router.include_router(optimizations_router)
