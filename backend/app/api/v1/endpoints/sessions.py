"""
User Sessions Management Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ....core.database import get_db
from ....models.settings import UserSession
from ....schemas.settings import SessionResponse, SessionsListResponse
from datetime import datetime

router = APIRouter()


@router.get("/", response_model=SessionsListResponse)
async def get_user_sessions(db: Session = Depends(get_db)):
    """Get all active sessions for the current user"""
    user_id = 1  # TODO: Get from JWT

    sessions = db.query(UserSession).filter(
        UserSession.user_id == user_id
    ).order_by(UserSession.last_active.desc()).all()

    # If no sessions, return mock data for demo
    if not sessions:
        mock_sessions = [
            {
                "id": 1,
                "device_name": "MacBook Pro",
                "device_type": "desktop",
                "browser": "Chrome 120",
                "location": "Mumbai, India",
                "ip_address": "192.168.1.xxx",
                "is_current": True,
                "last_active": datetime.utcnow(),
                "created_at": datetime.utcnow()
            },
            {
                "id": 2,
                "device_name": "iPhone 15",
                "device_type": "mobile",
                "browser": "Safari",
                "location": "Mumbai, India",
                "ip_address": "192.168.1.xxx",
                "is_current": False,
                "last_active": datetime.utcnow(),
                "created_at": datetime.utcnow()
            }
        ]
        return {"sessions": mock_sessions}

    return {"sessions": sessions}


@router.get("/current", response_model=SessionResponse)
async def get_current_session(db: Session = Depends(get_db)):
    """Get the current session details"""
    user_id = 1  # TODO: Get from JWT

    session = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.is_current == True
    ).first()

    if not session:
        # Return mock current session
        return {
            "id": 1,
            "device_name": "MacBook Pro",
            "device_type": "desktop",
            "browser": "Chrome 120",
            "location": "Mumbai, India",
            "ip_address": "192.168.1.xxx",
            "is_current": True,
            "last_active": datetime.utcnow(),
            "created_at": datetime.utcnow()
        }

    return session


@router.delete("/{session_id}")
async def revoke_session(
    session_id: int,
    db: Session = Depends(get_db)
):
    """Revoke/logout a specific session"""
    user_id = 1  # TODO: Get from JWT

    session = db.query(UserSession).filter(
        UserSession.id == session_id,
        UserSession.user_id == user_id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.is_current:
        raise HTTPException(
            status_code=400,
            detail="Cannot revoke current session. Use logout instead."
        )

    db.delete(session)
    db.commit()

    return {
        "success": True,
        "message": "Session revoked successfully"
    }


@router.post("/revoke-all")
async def revoke_all_sessions(db: Session = Depends(get_db)):
    """Revoke all sessions except the current one"""
    user_id = 1  # TODO: Get from JWT

    # Delete all sessions except current
    deleted_count = db.query(UserSession).filter(
        UserSession.user_id == user_id,
        UserSession.is_current == False
    ).delete()

    db.commit()

    return {
        "success": True,
        "message": f"Revoked {deleted_count} session(s)",
        "revoked_count": deleted_count
    }
