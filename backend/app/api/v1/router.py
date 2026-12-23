from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.demo import router as demo_router
from app.api.v1.health import router as health_router
from app.api.v1.intake import router as intake_router
from app.api.v1.optimizations import router as optimizations_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.reports import router as reports_router
from app.api.v1.workloads import router as workloads_router

api_router = APIRouter()
api_router.include_router(analytics_router)
api_router.include_router(demo_router)
api_router.include_router(auth_router)
api_router.include_router(health_router)
api_router.include_router(workloads_router)
api_router.include_router(intake_router)
api_router.include_router(optimizations_router)
api_router.include_router(organizations_router)
api_router.include_router(reports_router)
