"""
API v1 router — aggregates all endpoint routers.
"""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.documents import router as documents_router
from app.api.v1.chat import router as chat_router
from app.api.v1.graph import router as graph_router
from app.api.v1.evaluation import router as evaluation_router
from app.api.v1.admin import router as admin_router

router = APIRouter(prefix="/api/v1")

router.include_router(auth_router)
router.include_router(documents_router)
router.include_router(chat_router)
router.include_router(graph_router)
router.include_router(evaluation_router)
router.include_router(admin_router)
