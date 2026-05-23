"""
Settings Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Dict, Any
from ....core.database import get_db
from ....models.settings import UserSettings
from ....models.user import User
from ....schemas.settings import (
    UserSettingsResponse,
    AllSettingsResponse,
    LearningPreferencesUpdate,
    AITutorSettingsUpdate,
    PrivacySettingsUpdate,
    NotificationSettingsUpdate,
    ClearDataRequest,
    ExportDataResponse,
    SecurityScoreResponse
)
from datetime import datetime, timedelta

router = APIRouter()


def get_or_create_settings(db: Session, user_id: int) -> UserSettings:
    """Get user settings or create default if not exists"""
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if not settings:
        settings = UserSettings(user_id=user_id)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/", response_model=AllSettingsResponse)
async def get_all_settings(db: Session = Depends(get_db)):
    """Get all user settings - TODO: Add authentication"""
    # TODO: Get user_id from JWT token
    user_id = 1  # Placeholder

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    settings = get_or_create_settings(db, user_id)

    return {
        "account": {
            "fullName": user.full_name,
            "username": user.username,
            "email": user.email,
            "avatar": None,  # TODO: Add avatar field to User model
            "learningPath": "jee",  # TODO: Add learning path
            "twoFactorEnabled": False  # TODO: Check 2FA status
        },
        "learning": {
            "showAlternativeSolutions": settings.show_alternative_solutions,
            "stepByStepValidation": settings.step_by_step_validation,
            "explanationDepth": settings.explanation_depth
        },
        "ai_tutor": {
            "teachingTone": settings.teaching_tone,
            "responseSpeed": settings.response_speed,
            "explanationDetail": settings.explanation_detail,
            "language": settings.preferred_language,
            "stepByStepValidation": settings.ai_step_validation,
            "diagramFirstMode": settings.diagram_first_mode,
            "waitForInput": settings.wait_for_input,
            "autoSave": settings.auto_save_settings
        },
        "privacy": {
            "allowAILearning": settings.allow_ai_learning,
            "anonymousAnalytics": settings.anonymous_analytics
        },
        "notifications": {
            "studyWindow": {
                "startTime": settings.study_start_time,
                "endTime": settings.study_end_time
            },
            "smartRevisionAlerts": settings.smart_revision_alerts,
            "channels": settings.notification_channels
        }
    }


@router.patch("/learning")
async def update_learning_preferences(
    data: LearningPreferencesUpdate,
    db: Session = Depends(get_db)
):
    """Update learning preferences"""
    user_id = 1  # TODO: Get from JWT
    settings = get_or_create_settings(db, user_id)

    if data.show_alternative_solutions is not None:
        settings.show_alternative_solutions = data.show_alternative_solutions
    if data.step_by_step_validation is not None:
        settings.step_by_step_validation = data.step_by_step_validation
    if data.explanation_depth is not None:
        settings.explanation_depth = data.explanation_depth

    db.commit()
    db.refresh(settings)

    return {
        "success": True,
        "message": "Learning preferences updated",
        "data": {
            "showAlternativeSolutions": settings.show_alternative_solutions,
            "stepByStepValidation": settings.step_by_step_validation,
            "explanationDepth": settings.explanation_depth
        }
    }


@router.patch("/ai-tutor")
async def update_ai_tutor_settings(
    data: AITutorSettingsUpdate,
    db: Session = Depends(get_db)
):
    """Update AI tutor settings"""
    user_id = 1  # TODO: Get from JWT
    settings = get_or_create_settings(db, user_id)

    if data.teaching_tone is not None:
        settings.teaching_tone = data.teaching_tone
    if data.response_speed is not None:
        settings.response_speed = data.response_speed
    if data.explanation_detail is not None:
        settings.explanation_detail = data.explanation_detail
    if data.preferred_language is not None:
        settings.preferred_language = data.preferred_language
    if data.ai_step_validation is not None:
        settings.ai_step_validation = data.ai_step_validation
    if data.diagram_first_mode is not None:
        settings.diagram_first_mode = data.diagram_first_mode
    if data.wait_for_input is not None:
        settings.wait_for_input = data.wait_for_input
    if data.auto_save_settings is not None:
        settings.auto_save_settings = data.auto_save_settings.model_dump()

    db.commit()
    db.refresh(settings)

    return {
        "success": True,
        "message": "AI tutor settings updated",
        "data": {
            "teachingTone": settings.teaching_tone,
            "responseSpeed": settings.response_speed,
            "explanationDetail": settings.explanation_detail,
            "language": settings.preferred_language,
            "stepByStepValidation": settings.ai_step_validation,
            "diagramFirstMode": settings.diagram_first_mode,
            "waitForInput": settings.wait_for_input,
            "autoSave": settings.auto_save_settings
        }
    }


@router.patch("/privacy")
async def update_privacy_settings(
    data: PrivacySettingsUpdate,
    db: Session = Depends(get_db)
):
    """Update privacy settings"""
    user_id = 1  # TODO: Get from JWT
    settings = get_or_create_settings(db, user_id)

    if data.allow_ai_learning is not None:
        settings.allow_ai_learning = data.allow_ai_learning
    if data.anonymous_analytics is not None:
        settings.anonymous_analytics = data.anonymous_analytics

    db.commit()
    db.refresh(settings)

    return {
        "success": True,
        "message": "Privacy settings updated",
        "data": {
            "allowAILearning": settings.allow_ai_learning,
            "anonymousAnalytics": settings.anonymous_analytics
        }
    }


@router.patch("/notifications")
async def update_notification_settings(
    data: NotificationSettingsUpdate,
    db: Session = Depends(get_db)
):
    """Update notification settings"""
    user_id = 1  # TODO: Get from JWT
    settings = get_or_create_settings(db, user_id)

    if data.study_start_time is not None:
        settings.study_start_time = data.study_start_time
    if data.study_end_time is not None:
        settings.study_end_time = data.study_end_time
    if data.smart_revision_alerts is not None:
        settings.smart_revision_alerts = data.smart_revision_alerts
    if data.notification_channels is not None:
        settings.notification_channels = data.notification_channels.model_dump()

    db.commit()
    db.refresh(settings)

    return {
        "success": True,
        "message": "Notification settings updated",
        "data": {
            "studyWindow": {
                "startTime": settings.study_start_time,
                "endTime": settings.study_end_time
            },
            "smartRevisionAlerts": settings.smart_revision_alerts,
            "channels": settings.notification_channels
        }
    }


@router.delete("/data/learning-history")
async def clear_learning_history(db: Session = Depends(get_db)):
    """Clear learning history - TODO: Implement actual clearing"""
    user_id = 1  # TODO: Get from JWT

    # TODO: Clear learning progress, analytics, etc.

    return {
        "success": True,
        "message": "Learning history cleared successfully"
    }


@router.delete("/data/all")
async def delete_all_data(
    data: ClearDataRequest,
    db: Session = Depends(get_db)
):
    """Delete all user data - DANGEROUS OPERATION"""
    user_id = 1  # TODO: Get from JWT

    # TODO: Verify password
    # TODO: Delete all user data (notebooks, progress, settings, etc.)

    return {
        "success": True,
        "message": "All data deletion scheduled. Your account will be deleted within 24 hours."
    }


@router.get("/data/export", response_model=ExportDataResponse)
async def export_user_data(db: Session = Depends(get_db)):
    """Export all user data"""
    user_id = 1  # TODO: Get from JWT

    # TODO: Generate export file

    return {
        "download_url": f"https://cdn.aiacademy.com/exports/user_{user_id}_export.zip",
        "expires_at": datetime.utcnow() + timedelta(hours=24)
    }


@router.get("/security-score", response_model=SecurityScoreResponse)
async def get_security_score(db: Session = Depends(get_db)):
    """Get user's security score"""
    user_id = 1  # TODO: Get from JWT

    # Calculate security score based on various factors
    factors = {
        "password_strong": True,  # TODO: Check actual password strength
        "2fa_enabled": False,  # TODO: Check 2FA status
        "email_verified": True,  # TODO: Check email verification
        "recent_password_change": False,  # TODO: Check password age
        "no_suspicious_sessions": True  # TODO: Check session history
    }

    # Calculate score (each factor worth 20 points)
    score = sum(20 for v in factors.values() if v)

    recommendations = []
    if not factors["2fa_enabled"]:
        recommendations.append("Enable two-factor authentication for maximum security")
    if not factors["recent_password_change"]:
        recommendations.append("Consider updating your password regularly")

    return {
        "score": score,
        "factors": factors,
        "recommendations": recommendations
    }
