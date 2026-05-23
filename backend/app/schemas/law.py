"""
Law Schemas - Pydantic models for Law API
"""
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


# ============ Specialization Schemas ============

class LawSpecializationBase(BaseModel):
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None
    gradient: Optional[str] = None


class LawSpecializationCreate(LawSpecializationBase):
    slug: str


class LawSpecializationResponse(LawSpecializationBase):
    id: int
    slug: str
    order_index: int
    is_active: bool
    modules_count: Optional[int] = 0
    cases_count: Optional[int] = 0
    progress: Optional[float] = 0

    class Config:
        from_attributes = True
        orm_mode = True


class LawSpecializationListResponse(BaseModel):
    specializations: List[LawSpecializationResponse]


# ============ Module Schemas ============

class LawModuleBase(BaseModel):
    title: str
    description: Optional[str] = None
    duration_hours: Optional[float] = 0
    complexity: Optional[str] = 'intermediate'


class LawModuleCreate(LawModuleBase):
    specialization_id: int
    slug: str


class LawModuleResponse(LawModuleBase):
    id: int
    specialization_id: int
    slug: str
    order_index: int
    is_active: bool
    topics_count: Optional[int] = 0
    cases_count: Optional[int] = 0
    progress: Optional[float] = 0
    is_completed: Optional[bool] = False

    class Config:
        from_attributes = True
        orm_mode = True


class LawModulesListResponse(BaseModel):
    modules: List[LawModuleResponse]
    total: int


# ============ Topic Schemas ============

class LawTopicBase(BaseModel):
    title: str
    description: Optional[str] = None
    content: Optional[str] = None
    key_concepts: Optional[List[str]] = []
    estimated_time_minutes: Optional[int] = 30


class LawTopicCreate(LawTopicBase):
    module_id: int


class LawTopicResponse(LawTopicBase):
    id: int
    module_id: int
    related_cases: Optional[List[int]] = []
    related_statutes: Optional[List[int]] = []
    order_index: int
    is_completed: Optional[bool] = False

    class Config:
        from_attributes = True
        orm_mode = True


class LawTopicsListResponse(BaseModel):
    topics: List[LawTopicResponse]


# ============ Case Schemas ============

class LawCaseBase(BaseModel):
    title: str
    citation: Optional[str] = None
    year: Optional[int] = None
    court: Optional[str] = None
    jurisdiction: Optional[str] = None
    summary: Optional[str] = None


class LawCaseCreate(LawCaseBase):
    specialization_id: int
    module_id: Optional[int] = None
    bench: Optional[List[str]] = []
    facts: Optional[str] = None
    issues: Optional[List[str]] = []
    holding: Optional[str] = None
    reasoning: Optional[str] = None
    significance: Optional[str] = None
    tags: Optional[List[str]] = []
    is_landmark: Optional[bool] = False


class LawCaseListItem(LawCaseBase):
    id: int
    specialization_id: int
    tags: Optional[List[str]] = []
    is_landmark: bool = False

    class Config:
        from_attributes = True
        orm_mode = True


class LawCaseResponse(LawCaseBase):
    id: int
    specialization_id: int
    module_id: Optional[int] = None
    bench: Optional[List[str]] = []
    facts: Optional[str] = None
    issues: Optional[List[str]] = []
    holding: Optional[str] = None
    reasoning: Optional[str] = None
    significance: Optional[str] = None
    tags: Optional[List[str]] = []
    related_cases: Optional[List[int]] = []
    is_landmark: bool = False
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class LawCasesListResponse(BaseModel):
    cases: List[LawCaseListItem]
    total: int
    page: int
    limit: int


# ============ Statute Schemas ============

class LawStatuteSubsectionResponse(BaseModel):
    id: int
    number: str
    content: Optional[str] = None

    class Config:
        from_attributes = True
        orm_mode = True


class LawStatuteSectionResponse(BaseModel):
    id: int
    number: str
    title: Optional[str] = None
    content: Optional[str] = None
    subsections: Optional[List[LawStatuteSubsectionResponse]] = []

    class Config:
        from_attributes = True
        orm_mode = True


class LawStatuteBase(BaseModel):
    title: str
    short_title: Optional[str] = None
    year: Optional[int] = None
    jurisdiction: Optional[str] = None


class LawStatuteCreate(LawStatuteBase):
    specialization_id: int
    description: Optional[str] = None


class LawStatuteListItem(LawStatuteBase):
    id: int
    specialization_id: int

    class Config:
        from_attributes = True
        orm_mode = True


class LawStatuteResponse(LawStatuteBase):
    id: int
    specialization_id: int
    description: Optional[str] = None
    sections: Optional[List[LawStatuteSectionResponse]] = []
    related_cases: Optional[List[int]] = []

    class Config:
        from_attributes = True
        orm_mode = True


class LawStatutesListResponse(BaseModel):
    statutes: List[LawStatuteListItem]
    total: int
    page: int
    limit: int


# ============ Progress Schemas ============

class LawProgressResponse(BaseModel):
    specialization_id: int
    specialization_name: str
    overall_progress: float
    modules_completed: int
    modules_total: int
    cases_studied: int
    ai_briefs_generated: int
    time_spent_hours: float
    last_activity: Optional[datetime] = None

    class Config:
        from_attributes = True
        orm_mode = True


class LawProgressListResponse(BaseModel):
    progress: List[LawProgressResponse]


class LawDashboardStatsResponse(BaseModel):
    total_cases: int
    total_statutes: int
    total_modules: int
    cases_studied: int
    ai_briefs_generated: int
    study_streak_days: int
    weekly_progress: List[dict]


# ============ AI Features Schemas ============

class AILegalBriefResponse(BaseModel):
    id: int
    case_id: int
    case_title: str
    summary: str
    key_points: List[str]
    legal_principles: List[str]
    practical_implications: List[str]
    generated_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class SimplifyTextRequest(BaseModel):
    text: str


class SimplifyTextResponse(BaseModel):
    simplified: str
    terms: List[dict]  # {term: str, definition: str}


class ExplainConceptRequest(BaseModel):
    concept: str
    context: Optional[str] = None


class ExplainConceptResponse(BaseModel):
    explanation: str
    examples: List[str]
    related_concepts: List[str]


class CompareCasesRequest(BaseModel):
    case_ids: List[int]


class CompareCasesResponse(BaseModel):
    comparison: dict  # {similarities: [], differences: [], analysis: str}


class SimilarPrecedentsResponse(BaseModel):
    precedents: List[LawCaseListItem]
    similarity_scores: List[float]


# ============ Search Schemas ============

class LawSearchResult(BaseModel):
    type: str  # 'case', 'statute', 'topic', 'module'
    id: int
    title: str
    excerpt: str
    relevance_score: float
    specialization_id: int


class LawSearchResponse(BaseModel):
    results: List[LawSearchResult]
    total: int
    query: str


# ============ Bookmark Schemas ============

class LawBookmarkBase(BaseModel):
    item_type: str  # 'case', 'statute', 'topic'
    item_id: int


class LawBookmarkCreate(LawBookmarkBase):
    pass


class LawBookmarkResponse(BaseModel):
    id: int
    type: str
    item_id: int
    title: str
    created_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class LawBookmarksListResponse(BaseModel):
    bookmarks: List[LawBookmarkResponse]


# ============ Notes Schemas ============

class LawCaseNoteBase(BaseModel):
    content: str


class LawCaseNoteCreate(LawCaseNoteBase):
    pass


class LawCaseNoteResponse(LawCaseNoteBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        orm_mode = True


class LawCaseNotesListResponse(BaseModel):
    notes: List[LawCaseNoteResponse]


# ============ Study Session Schemas ============

class StartStudySessionRequest(BaseModel):
    module_id: int


class StartStudySessionResponse(BaseModel):
    session_id: int
    started_at: datetime


class EndStudySessionResponse(BaseModel):
    success: bool
    duration_minutes: int
    progress_earned: float


# ============ Jurisdiction Schemas ============

class LawJurisdictionResponse(BaseModel):
    code: str
    name: str
    country: str

    class Config:
        from_attributes = True
        orm_mode = True


class LawJurisdictionsListResponse(BaseModel):
    jurisdictions: List[LawJurisdictionResponse]


# ============ Generic Response Schemas ============

class SuccessResponse(BaseModel):
    success: bool
    message: Optional[str] = None


class SuccessWithIdResponse(SuccessResponse):
    id: Optional[int] = None
    bookmark_id: Optional[str] = None
    note_id: Optional[str] = None


class TopicCompleteResponse(BaseModel):
    success: bool
    progress: float
