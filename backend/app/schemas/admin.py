"""
Admin Schemas - Request/Response models for Admin endpoints
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============= ENUMS =============

class CouponTypeEnum(str, Enum):
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"
    FREE_TRIAL = "free_trial"


class CouponStatusEnum(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    DISABLED = "disabled"


class BroadcastTypeEnum(str, Enum):
    ANNOUNCEMENT = "announcement"
    MAINTENANCE = "maintenance"
    PROMOTION = "promotion"
    UPDATE = "update"


class BroadcastChannelEnum(str, Enum):
    IN_APP = "in_app"
    EMAIL = "email"
    PUSH = "push"
    ALL = "all"


class ReportTypeEnum(str, Enum):
    USER_ACTIVITY = "user_activity"
    REVENUE = "revenue"
    CONTENT_USAGE = "content_usage"
    AI_USAGE = "ai_usage"
    ERROR_LOGS = "error_logs"


class UserRoleEnum(str, Enum):
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class RestrictionTypeEnum(str, Enum):
    BAN = "ban"
    SUSPEND = "suspend"
    WARN = "warn"


# ============= USER MANAGEMENT =============

class UserListItem(BaseModel):
    id: int
    email: str
    username: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    subscription_plan: Optional[str] = None

    class Config:
        from_attributes = True
        orm_mode = True


class UserListResponse(BaseModel):
    users: List[UserListItem]
    total: int
    page: int
    limit: int


class UserDetailResponse(BaseModel):
    id: int
    email: str
    username: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    subscription: Optional[Dict[str, Any]] = None
    stats: Optional[Dict[str, Any]] = None
    restrictions: Optional[List[Dict[str, Any]]] = None

    class Config:
        from_attributes = True
        orm_mode = True


class UpdateUserRequest(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[UserRoleEnum] = None
    is_active: Optional[bool] = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8)
    send_email: bool = True


class UserRestrictionRequest(BaseModel):
    restriction_type: RestrictionTypeEnum
    reason: str
    duration_days: Optional[int] = None  # None = permanent


class LiftRestrictionRequest(BaseModel):
    reason: str


# ============= SUBSCRIPTION MANAGEMENT =============

class OverrideSubscriptionRequest(BaseModel):
    plan_type: str  # free, premium, premium_pro, enterprise
    duration_months: Optional[int] = None
    reason: str


class IssueRefundRequest(BaseModel):
    invoice_id: int
    amount: Optional[float] = None  # None = full refund
    reason: str


# ============= SUBJECT/TOPIC CRUD =============

class CreateSchoolClassRequest(BaseModel):
    name: str
    grade_number: int
    description: Optional[str] = None


class UpdateSchoolClassRequest(BaseModel):
    name: Optional[str] = None
    grade_number: Optional[int] = None
    description: Optional[str] = None


class CreateSubjectRequest(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    category: str = "school"
    class_id: Optional[int] = None


class UpdateSubjectRequest(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    class_id: Optional[int] = None


class CreateChapterRequest(BaseModel):
    number: int
    title: str
    description: Optional[str] = None
    book_id: int


class UpdateChapterRequest(BaseModel):
    number: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None


class CreateTopicRequest(BaseModel):
    title: str
    content: Optional[str] = None
    content_type: str = "theory"
    chapter_id: int
    extra_data: Optional[Dict[str, Any]] = None


class UpdateTopicRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    content_type: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None


# ============= EXERCISE MANAGEMENT =============

class CreateExerciseRequest(BaseModel):
    question: str
    question_type: str = "objective"  # objective, subjective, pictorial
    options: Optional[List[str]] = None
    correct_answer: str
    explanation: Optional[str] = None
    difficulty: str = "medium"  # easy, medium, hard
    topic_id: int


class UpdateExerciseRequest(BaseModel):
    question: Optional[str] = None
    question_type: Optional[str] = None
    options: Optional[List[str]] = None
    correct_answer: Optional[str] = None
    explanation: Optional[str] = None
    difficulty: Optional[str] = None


class BulkImportExercisesRequest(BaseModel):
    topic_id: int
    exercises: List[CreateExerciseRequest]


class ExerciseResponse(BaseModel):
    id: int
    question: str
    question_type: str
    options: Optional[List[str]]
    correct_answer: str
    explanation: Optional[str]
    difficulty: str
    topic_id: int

    class Config:
        from_attributes = True
        orm_mode = True


# ============= COUPON MANAGEMENT =============

class CreateCouponRequest(BaseModel):
    code: str
    description: Optional[str] = None
    coupon_type: CouponTypeEnum = CouponTypeEnum.PERCENTAGE
    discount_value: float
    applicable_plans: Optional[List[str]] = None
    max_uses: Optional[int] = None
    max_uses_per_user: int = 1
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    min_purchase_amount: float = 0


class UpdateCouponRequest(BaseModel):
    description: Optional[str] = None
    discount_value: Optional[float] = None
    applicable_plans: Optional[List[str]] = None
    max_uses: Optional[int] = None
    max_uses_per_user: Optional[int] = None
    valid_until: Optional[datetime] = None
    min_purchase_amount: Optional[float] = None
    status: Optional[CouponStatusEnum] = None


class CouponResponse(BaseModel):
    id: int
    code: str
    description: Optional[str]
    coupon_type: str
    discount_value: float
    applicable_plans: Optional[List[str]]
    max_uses: Optional[int]
    max_uses_per_user: int
    current_uses: int
    valid_from: datetime
    valid_until: Optional[datetime]
    min_purchase_amount: float
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class CouponListResponse(BaseModel):
    coupons: List[CouponResponse]
    total: int


# ============= BROADCAST NOTIFICATIONS =============

class CreateBroadcastRequest(BaseModel):
    title: str
    message: str
    broadcast_type: BroadcastTypeEnum = BroadcastTypeEnum.ANNOUNCEMENT
    channel: BroadcastChannelEnum = BroadcastChannelEnum.IN_APP
    target_filters: Optional[Dict[str, Any]] = None
    scheduled_at: Optional[datetime] = None
    extra_data: Optional[Dict[str, Any]] = None


class BroadcastResponse(BaseModel):
    id: int
    title: str
    message: str
    broadcast_type: str
    channel: str
    target_filters: Optional[Dict[str, Any]]
    scheduled_at: Optional[datetime]
    sent_at: Optional[datetime]
    total_recipients: int
    delivered_count: int
    read_count: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class BroadcastListResponse(BaseModel):
    broadcasts: List[BroadcastResponse]
    total: int


# ============= COMPETITIVE EXAM MANAGEMENT =============

class CreateExamRequest(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    eligibility: Optional[str] = None


class UpdateExamRequest(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    eligibility: Optional[str] = None


class ExamSubjectMappingRequest(BaseModel):
    exam_id: int
    subject_id: int
    weightage: int = 0


class ExamResponse(BaseModel):
    id: int
    name: str
    code: str
    description: Optional[str]
    eligibility: Optional[str]
    subjects: Optional[List[Dict[str, Any]]] = None

    class Config:
        from_attributes = True
        orm_mode = True


# ============= REPORTS & EXPORTS =============

class GenerateReportRequest(BaseModel):
    report_type: ReportTypeEnum
    name: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    filters: Optional[Dict[str, Any]] = None
    file_format: str = "csv"


class ReportResponse(BaseModel):
    id: int
    name: str
    report_type: str
    parameters: Dict[str, Any]
    file_format: str
    status: str
    requested_at: datetime
    completed_at: Optional[datetime]
    download_url: Optional[str] = None

    class Config:
        from_attributes = True
        orm_mode = True


class ReportListResponse(BaseModel):
    reports: List[ReportResponse]
    total: int


# ============= ADMIN ACTIVITY LOG =============

class ActivityLogResponse(BaseModel):
    id: int
    admin_id: int
    admin_name: Optional[str] = None
    action: str
    resource_type: Optional[str]
    resource_id: Optional[int]
    details: Optional[Dict[str, Any]]
    ip_address: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class ActivityLogListResponse(BaseModel):
    logs: List[ActivityLogResponse]
    total: int
