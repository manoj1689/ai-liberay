"""
Admin Models - Coupons, Broadcasts, Reports
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, ForeignKey, JSON, Text, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from ..core.database import Base


class CouponType(enum.Enum):
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"
    FREE_TRIAL = "free_trial"


class CouponStatus(enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    DISABLED = "disabled"


class BroadcastType(enum.Enum):
    ANNOUNCEMENT = "announcement"
    MAINTENANCE = "maintenance"
    PROMOTION = "promotion"
    UPDATE = "update"


class BroadcastChannel(enum.Enum):
    IN_APP = "in_app"
    EMAIL = "email"
    PUSH = "push"
    ALL = "all"


class ReportType(enum.Enum):
    USER_ACTIVITY = "user_activity"
    REVENUE = "revenue"
    CONTENT_USAGE = "content_usage"
    AI_USAGE = "ai_usage"
    ERROR_LOGS = "error_logs"


class ReportStatus(enum.Enum):
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


# ============= COUPON SYSTEM =============

class Coupon(Base):
    __tablename__ = "coupons"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False, index=True)
    description = Column(String)

    coupon_type = Column(Enum(CouponType), default=CouponType.PERCENTAGE)
    discount_value = Column(Float, nullable=False)  # Percentage or fixed amount

    # Applicable plans (JSON array of plan IDs, null = all plans)
    applicable_plans = Column(JSON, default=None)

    # Usage limits
    max_uses = Column(Integer, default=None)  # None = unlimited
    max_uses_per_user = Column(Integer, default=1)
    current_uses = Column(Integer, default=0)

    # Validity period
    valid_from = Column(DateTime, default=datetime.utcnow)
    valid_until = Column(DateTime, nullable=True)

    # Minimum requirements
    min_purchase_amount = Column(Float, default=0)

    status = Column(Enum(CouponStatus), default=CouponStatus.ACTIVE)

    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    usages = relationship("CouponUsage", back_populates="coupon")


class CouponUsage(Base):
    __tablename__ = "coupon_usages"

    id = Column(Integer, primary_key=True, index=True)
    coupon_id = Column(Integer, ForeignKey("coupons.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    discount_applied = Column(Float)
    original_amount = Column(Float)
    final_amount = Column(Float)

    used_at = Column(DateTime, default=datetime.utcnow)

    coupon = relationship("Coupon", back_populates="usages")


# ============= BROADCAST NOTIFICATIONS =============

class Broadcast(Base):
    __tablename__ = "broadcasts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)

    broadcast_type = Column(Enum(BroadcastType), default=BroadcastType.ANNOUNCEMENT)
    channel = Column(Enum(BroadcastChannel), default=BroadcastChannel.IN_APP)

    # Target audience (JSON with filters)
    # e.g., {"plan_type": ["premium"], "user_role": ["student"]}
    target_filters = Column(JSON, default=None)  # None = all users

    # Scheduling
    scheduled_at = Column(DateTime, nullable=True)  # None = send immediately
    sent_at = Column(DateTime, nullable=True)

    # Stats
    total_recipients = Column(Integer, default=0)
    delivered_count = Column(Integer, default=0)
    read_count = Column(Integer, default=0)

    # Additional data (e.g., action URL, image URL)
    extra_data = Column(JSON, default={})

    is_active = Column(Boolean, default=True)

    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)


# ============= REPORTS & EXPORTS =============

class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    report_type = Column(Enum(ReportType), nullable=False)

    # Report parameters
    parameters = Column(JSON, default={})  # date_from, date_to, filters, etc.

    # File info
    file_path = Column(String)
    file_format = Column(String, default="csv")  # csv, xlsx, pdf
    file_size = Column(Integer)  # bytes

    status = Column(Enum(ReportStatus), default=ReportStatus.PENDING)
    error_message = Column(Text)

    # Timestamps
    requested_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    expires_at = Column(DateTime)  # Auto-delete after this

    requested_by = Column(Integer, ForeignKey("users.id"))


# ============= ADMIN ACTIVITY LOG =============

class AdminActivityLog(Base):
    __tablename__ = "admin_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    action = Column(String, nullable=False)  # e.g., "user_banned", "coupon_created"
    resource_type = Column(String)  # e.g., "user", "coupon", "content"
    resource_id = Column(Integer)

    details = Column(JSON)  # Additional details about the action
    ip_address = Column(String)

    created_at = Column(DateTime, default=datetime.utcnow)


# ============= USER BAN/RESTRICTION =============

class UserRestriction(Base):
    __tablename__ = "user_restrictions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    restriction_type = Column(String, nullable=False)  # "ban", "suspend", "warn"
    reason = Column(Text, nullable=False)

    # Duration
    starts_at = Column(DateTime, default=datetime.utcnow)
    ends_at = Column(DateTime, nullable=True)  # None = permanent

    is_active = Column(Boolean, default=True)

    issued_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    # If lifted early
    lifted_at = Column(DateTime)
    lifted_by = Column(Integer, ForeignKey("users.id"))
    lift_reason = Column(Text)
