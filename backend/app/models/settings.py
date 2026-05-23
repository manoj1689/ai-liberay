"""
Settings, Billing, Notifications, and Sessions Models
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, ForeignKey, JSON, Text, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from ..core.database import Base


# ============= ENUMS =============

class PlanType(enum.Enum):
    FREE = "free"
    PREMIUM = "premium"
    PREMIUM_PRO = "premium_pro"
    ENTERPRISE = "enterprise"


class SubscriptionStatus(enum.Enum):
    ACTIVE = "active"
    CANCELED = "canceled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"
    EXPIRED = "expired"


class PaymentMethodType(enum.Enum):
    CARD = "card"
    UPI = "upi"
    NETBANKING = "netbanking"
    WALLET = "wallet"


class NotificationType(enum.Enum):
    REVISION_DUE = "revision_due"
    ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
    GOAL_COMPLETED = "goal_completed"
    SECURITY_ALERT = "security_alert"
    SYSTEM = "system"
    BILLING = "billing"


# ============= USER SETTINGS =============

class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    # Learning Preferences
    show_alternative_solutions = Column(Boolean, default=True)
    step_by_step_validation = Column(Boolean, default=False)
    explanation_depth = Column(String, default="standard")  # concise, standard, deep_dive, academic

    # AI Tutor Settings
    teaching_tone = Column(String, default="friendly")  # friendly, strict, mentor
    response_speed = Column(Integer, default=40)  # 0-100 (accurate to fast)
    explanation_detail = Column(Integer, default=75)  # 0-100 (concise to comprehensive)
    preferred_language = Column(String, default="en")
    ai_step_validation = Column(Boolean, default=True)
    diagram_first_mode = Column(Boolean, default=False)
    wait_for_input = Column(Boolean, default=True)

    # Auto-save Settings (JSON)
    auto_save_settings = Column(JSON, default={
        "summaries": True,
        "diagrams": True,
        "transcripts": False,
        "formulas": True
    })

    # Privacy Settings
    allow_ai_learning = Column(Boolean, default=True)
    anonymous_analytics = Column(Boolean, default=False)

    # Notification Settings
    study_start_time = Column(String, default="09:00")
    study_end_time = Column(String, default="21:00")
    smart_revision_alerts = Column(Boolean, default=True)

    # Notification Channels (JSON)
    notification_channels = Column(JSON, default={
        "inAppReminders": True,
        "emailDigest": False,
        "whatsappUpdates": True,
        "inAppBadges": True,
        "emailCertificates": True,
        "whatsappCelebrations": False,
        "inAppSecurityAlerts": True,
        "emailLoginReports": True,
        "whatsappSecurityCodes": False
    })

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============= SUBSCRIPTION & BILLING =============

class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    plan_type = Column(Enum(PlanType), default=PlanType.FREE)
    status = Column(Enum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE)

    price = Column(Float, default=0.0)
    currency = Column(String, default="USD")
    interval = Column(String, default="monthly")  # monthly, yearly

    current_period_start = Column(DateTime)
    current_period_end = Column(DateTime)
    cancel_at_period_end = Column(Boolean, default=False)

    # External payment provider IDs
    stripe_subscription_id = Column(String, nullable=True)
    stripe_customer_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    invoices = relationship("Invoice", back_populates="subscription")


class PaymentMethod(Base):
    __tablename__ = "payment_methods"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    type = Column(Enum(PaymentMethodType), default=PaymentMethodType.CARD)
    brand = Column(String)  # visa, mastercard, etc.
    last_four = Column(String(4))
    expiry_month = Column(Integer)
    expiry_year = Column(Integer)

    is_default = Column(Boolean, default=False)

    # External payment provider ID
    stripe_payment_method_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"), nullable=True)

    invoice_number = Column(String, unique=True, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="USD")
    status = Column(String, default="paid")  # draft, open, paid, void, uncollectible

    period_start = Column(DateTime)
    period_end = Column(DateTime)
    paid_at = Column(DateTime, nullable=True)

    pdf_url = Column(String, nullable=True)

    # External ID
    stripe_invoice_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    subscription = relationship("Subscription", back_populates="invoices")


# ============= NOTIFICATIONS =============

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    type = Column(Enum(NotificationType), nullable=False)
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)

    # Additional data as JSON
    data = Column(JSON, default={})

    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


# ============= USER SESSIONS =============

class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # Session token (hashed)
    session_token = Column(String, unique=True, nullable=False)

    # Device info
    device_name = Column(String)  # MacBook Pro, iPhone 15, etc.
    device_type = Column(String)  # desktop, mobile, tablet
    browser = Column(String)  # Chrome, Safari, etc.
    os = Column(String)  # macOS, iOS, Windows, etc.

    # Location info
    ip_address = Column(String)
    location = Column(String)  # City, Country

    is_current = Column(Boolean, default=False)

    last_active = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)


# ============= TWO-FACTOR AUTH =============

class TwoFactorAuth(Base):
    __tablename__ = "two_factor_auth"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    secret = Column(String, nullable=False)  # TOTP secret (encrypted)
    is_enabled = Column(Boolean, default=False)

    # Backup codes (JSON array, hashed)
    backup_codes = Column(JSON, default=[])

    created_at = Column(DateTime, default=datetime.utcnow)
    verified_at = Column(DateTime, nullable=True)
