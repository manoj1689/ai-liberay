"""
Settings, Billing, Notifications, and Sessions Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============= ENUMS =============

class PlanType(str, Enum):
    FREE = "free"
    PREMIUM = "premium"
    PREMIUM_PRO = "premium_pro"
    ENTERPRISE = "enterprise"


class SubscriptionStatus(str, Enum):
    ACTIVE = "active"
    CANCELED = "canceled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"
    EXPIRED = "expired"


class NotificationType(str, Enum):
    REVISION_DUE = "revision_due"
    ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
    GOAL_COMPLETED = "goal_completed"
    SECURITY_ALERT = "security_alert"
    SYSTEM = "system"
    BILLING = "billing"


# ============= AUTO SAVE SETTINGS =============

class AutoSaveSettings(BaseModel):
    summaries: bool = True
    diagrams: bool = True
    transcripts: bool = False
    formulas: bool = True


# ============= NOTIFICATION CHANNELS =============

class NotificationChannels(BaseModel):
    inAppReminders: bool = True
    emailDigest: bool = False
    whatsappUpdates: bool = True
    inAppBadges: bool = True
    emailCertificates: bool = True
    whatsappCelebrations: bool = False
    inAppSecurityAlerts: bool = True
    emailLoginReports: bool = True
    whatsappSecurityCodes: bool = False


# ============= SETTINGS SCHEMAS =============

class LearningPreferencesUpdate(BaseModel):
    show_alternative_solutions: Optional[bool] = None
    step_by_step_validation: Optional[bool] = None
    explanation_depth: Optional[str] = None  # concise, standard, deep_dive, academic


class AITutorSettingsUpdate(BaseModel):
    teaching_tone: Optional[str] = None  # friendly, strict, mentor
    response_speed: Optional[int] = Field(None, ge=0, le=100)
    explanation_detail: Optional[int] = Field(None, ge=0, le=100)
    preferred_language: Optional[str] = None
    ai_step_validation: Optional[bool] = None
    diagram_first_mode: Optional[bool] = None
    wait_for_input: Optional[bool] = None
    auto_save_settings: Optional[AutoSaveSettings] = None


class PrivacySettingsUpdate(BaseModel):
    allow_ai_learning: Optional[bool] = None
    anonymous_analytics: Optional[bool] = None


class NotificationSettingsUpdate(BaseModel):
    study_start_time: Optional[str] = None
    study_end_time: Optional[str] = None
    smart_revision_alerts: Optional[bool] = None
    notification_channels: Optional[NotificationChannels] = None


class UserSettingsResponse(BaseModel):
    id: int
    user_id: int

    # Learning Preferences
    show_alternative_solutions: bool
    step_by_step_validation: bool
    explanation_depth: str

    # AI Tutor Settings
    teaching_tone: str
    response_speed: int
    explanation_detail: int
    preferred_language: str
    ai_step_validation: bool
    diagram_first_mode: bool
    wait_for_input: bool
    auto_save_settings: Dict[str, bool]

    # Privacy Settings
    allow_ai_learning: bool
    anonymous_analytics: bool

    # Notification Settings
    study_start_time: str
    study_end_time: str
    smart_revision_alerts: bool
    notification_channels: Dict[str, bool]

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class AllSettingsResponse(BaseModel):
    account: Dict[str, Any]
    learning: Dict[str, Any]
    ai_tutor: Dict[str, Any]
    privacy: Dict[str, Any]
    notifications: Dict[str, Any]


# ============= BILLING SCHEMAS =============

class PlanFeature(BaseModel):
    name: str
    included: bool


class PlanResponse(BaseModel):
    id: str
    name: str
    price: float
    currency: str
    interval: str
    features: List[str]
    recommended: bool = False


class SubscriptionResponse(BaseModel):
    id: int
    plan_type: PlanType
    status: SubscriptionStatus
    price: float
    currency: str
    interval: str
    current_period_start: Optional[datetime]
    current_period_end: Optional[datetime]
    cancel_at_period_end: bool

    class Config:
        from_attributes = True
        orm_mode = True


class CurrentPlanResponse(BaseModel):
    plan: PlanResponse
    status: SubscriptionStatus
    current_period_start: Optional[datetime]
    current_period_end: Optional[datetime]
    cancel_at_period_end: bool


class SubscribeRequest(BaseModel):
    plan_id: str
    payment_method_id: Optional[str] = None


class CancelSubscriptionRequest(BaseModel):
    reason: Optional[str] = None
    feedback: Optional[str] = None


class PaymentMethodResponse(BaseModel):
    id: int
    type: str
    brand: Optional[str]
    last_four: str
    expiry_month: int
    expiry_year: int
    is_default: bool

    class Config:
        from_attributes = True
        orm_mode = True


class AddPaymentMethodRequest(BaseModel):
    payment_method_id: str  # Stripe payment method ID
    set_as_default: bool = False


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    amount: float
    currency: str
    status: str
    period_start: Optional[datetime]
    period_end: Optional[datetime]
    paid_at: Optional[datetime]
    pdf_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


# ============= NOTIFICATION SCHEMAS =============

class NotificationResponse(BaseModel):
    id: int
    type: NotificationType
    title: str
    message: str
    data: Dict[str, Any]
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class NotificationsListResponse(BaseModel):
    unread_count: int
    notifications: List[NotificationResponse]


class CreateNotificationRequest(BaseModel):
    type: NotificationType
    title: str
    message: str
    data: Optional[Dict[str, Any]] = {}


# ============= SESSION SCHEMAS =============

class SessionResponse(BaseModel):
    id: int
    device_name: Optional[str]
    device_type: Optional[str]
    browser: Optional[str]
    location: Optional[str]
    ip_address: Optional[str]
    is_current: bool
    last_active: datetime
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class SessionsListResponse(BaseModel):
    sessions: List[SessionResponse]


# ============= TWO-FACTOR AUTH SCHEMAS =============

class TwoFactorSetupResponse(BaseModel):
    qr_code: str  # Base64 encoded QR code image
    secret: str  # Manual entry secret
    backup_codes: List[str]


class TwoFactorVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)


class TwoFactorVerifyResponse(BaseModel):
    success: bool
    message: str


# ============= DATA MANAGEMENT SCHEMAS =============

class ClearDataRequest(BaseModel):
    password: str
    data_type: str  # learning_history, all


class ExportDataResponse(BaseModel):
    download_url: str
    expires_at: datetime


# ============= SECURITY SCORE =============

class SecurityScoreResponse(BaseModel):
    score: int  # 0-100
    factors: Dict[str, bool]  # e.g., {"password_strong": True, "2fa_enabled": False}
    recommendations: List[str]
