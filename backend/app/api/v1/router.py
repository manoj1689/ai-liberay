"""
API v1 Router - Combines all route modules
"""
from fastapi import APIRouter
from .endpoints import (
    auth,
    users,
    content,
    notebooks,
    ai_tutor,
    achievements,
    admin,
    settings,
    billing,
    notifications,
    sessions,
    law
)

api_router = APIRouter()

# Core endpoints
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(content.router, prefix="/content", tags=["Content"])
api_router.include_router(notebooks.router, prefix="/notebooks", tags=["Notebooks"])
api_router.include_router(ai_tutor.router, prefix="/ai", tags=["AI Tutor"])
api_router.include_router(achievements.router, prefix="/achievements", tags=["Achievements"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])

# Law / Legal Studies endpoints
api_router.include_router(law.router, prefix="/law", tags=["Law"])

# Settings & User Management endpoints
api_router.include_router(settings.router, prefix="/settings", tags=["Settings"])
api_router.include_router(billing.router, prefix="/billing", tags=["Billing"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notifications"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["Sessions"])
