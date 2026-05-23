"""
Notifications Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from ....core.database import get_db
from ....models.settings import Notification, NotificationType
from ....schemas.settings import (
    NotificationResponse,
    NotificationsListResponse,
    CreateNotificationRequest
)
from datetime import datetime

router = APIRouter()


@router.get("/", response_model=NotificationsListResponse)
async def get_notifications(
    unread_only: bool = Query(False, description="Only show unread notifications"),
    notification_type: Optional[str] = Query(None, description="Filter by type"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get user notifications"""
    user_id = 1  # TODO: Get from JWT

    query = db.query(Notification).filter(Notification.user_id == user_id)

    if unread_only:
        query = query.filter(Notification.is_read == False)

    if notification_type:
        try:
            ntype = NotificationType(notification_type)
            query = query.filter(Notification.type == ntype)
        except ValueError:
            pass  # Ignore invalid type

    # Get unread count
    unread_count = db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == False
    ).count()

    # Get paginated notifications
    notifications = query.order_by(
        Notification.created_at.desc()
    ).offset((page - 1) * limit).limit(limit).all()

    # If no notifications, return mock data for demo
    if not notifications:
        mock_notifications = [
            {
                "id": 1,
                "type": NotificationType.REVISION_DUE,
                "title": "Revision Due",
                "message": "Electromagnetic Induction needs revision to maintain your learning progress.",
                "data": {"topicId": "topic_em_induction", "subject": "Physics"},
                "is_read": False,
                "created_at": datetime.utcnow()
            },
            {
                "id": 2,
                "type": NotificationType.ACHIEVEMENT_UNLOCKED,
                "title": "Achievement Unlocked!",
                "message": "Congratulations! You've earned the 'Physics Master' badge.",
                "data": {"achievementId": "ach_physics_master"},
                "is_read": True,
                "created_at": datetime.utcnow()
            },
            {
                "id": 3,
                "type": NotificationType.GOAL_COMPLETED,
                "title": "Goal Completed",
                "message": "You've completed your weekly study goal of 10 hours!",
                "data": {"goalId": "goal_weekly_study"},
                "is_read": True,
                "created_at": datetime.utcnow()
            }
        ]
        return {
            "unread_count": 1,
            "notifications": mock_notifications
        }

    return {
        "unread_count": unread_count,
        "notifications": notifications
    }


@router.post("/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db)
):
    """Mark a notification as read"""
    user_id = 1  # TODO: Get from JWT

    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == user_id
    ).first()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.commit()

    return {
        "success": True,
        "message": "Notification marked as read"
    }


@router.post("/read-all")
async def mark_all_notifications_read(db: Session = Depends(get_db)):
    """Mark all notifications as read"""
    user_id = 1  # TODO: Get from JWT

    db.query(Notification).filter(
        Notification.user_id == user_id,
        Notification.is_read == False
    ).update({
        "is_read": True,
        "read_at": datetime.utcnow()
    })
    db.commit()

    return {
        "success": True,
        "message": "All notifications marked as read"
    }


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: int,
    db: Session = Depends(get_db)
):
    """Delete a notification"""
    user_id = 1  # TODO: Get from JWT

    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == user_id
    ).first()

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    db.delete(notification)
    db.commit()

    return {
        "success": True,
        "message": "Notification deleted"
    }


@router.post("/", response_model=NotificationResponse)
async def create_notification(
    data: CreateNotificationRequest,
    db: Session = Depends(get_db)
):
    """Create a notification (internal/admin use)"""
    user_id = 1  # TODO: Get target user_id from request or JWT

    notification = Notification(
        user_id=user_id,
        type=data.type,
        title=data.title,
        message=data.message,
        data=data.data
    )

    db.add(notification)
    db.commit()
    db.refresh(notification)

    return notification
