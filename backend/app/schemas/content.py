"""
Content Schemas
"""
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

class TopicBase(BaseModel):
    title: str
    content: Optional[str] = None
    content_type: str = "theory"

class TopicCreate(TopicBase):
    chapter_id: int

class TopicResponse(TopicBase):
    id: int
    chapter_id: int
    status: str = "draft"
    order_index: int = 0

    class Config:
        from_attributes = True
        orm_mode = True

class ChapterBase(BaseModel):
    number: int
    unit: Optional[str] = None
    unit_number: Optional[int] = None
    unit_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    status: str = "draft"
    order_index: int = 0

class ChapterResponse(ChapterBase):
    id: int
    book_id: int
    topics: List[TopicResponse] = []

    class Config:
        from_attributes = True
        orm_mode = True

class ExerciseBase(BaseModel):
    question: str
    question_type: str
    options: Optional[List[str]] = None
    difficulty: str = "medium"

class ExerciseCreate(ExerciseBase):
    topic_id: int
    correct_answer: str
    explanation: str

class ExerciseResponse(ExerciseBase):
    id: int
    topic_id: int

    class Config:
        from_attributes = True
        orm_mode = True

class AIExplanationRequest(BaseModel):
    topic_id: int
    explanation_level: str = "student"  # child, student, exam_aspirant, professional
    include_examples: bool = True

class AIExplanationResponse(BaseModel):
    explanation: str
    key_points: List[str]
    examples: List[str]
    follow_up_questions: List[str]
