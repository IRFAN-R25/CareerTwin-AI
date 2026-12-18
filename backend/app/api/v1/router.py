"""API v1 router registration."""

from fastapi import APIRouter

from app.api.v1.endpoints.account import router as account_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.assessments import router as assessments_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.careers import router as careers_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.interviews import router as interviews_router
from app.api.v1.endpoints.mentor import router as mentor_router
from app.api.v1.endpoints.resumes import router as resumes_router
from app.api.v1.endpoints.roadmaps import router as roadmaps_router
from app.api.v1.endpoints.skill_gaps import router as skill_gaps_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(account_router)
api_v1_router.include_router(assessments_router)
api_v1_router.include_router(careers_router)
api_v1_router.include_router(skill_gaps_router)
api_v1_router.include_router(roadmaps_router)
api_v1_router.include_router(interviews_router)
api_v1_router.include_router(resumes_router)
api_v1_router.include_router(mentor_router)
api_v1_router.include_router(analytics_router)
