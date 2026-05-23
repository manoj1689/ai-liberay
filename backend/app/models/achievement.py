"""
Achievement and Learning Progress Models
"""
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, JSON, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from ..core.database import Base

class Achievement(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    title = Column(String, nullable=False)
    description = Column(Text)
    achievement_type = Column(String)  # milestone, goal, badge
    criteria = Column(JSON)  # What was achieved
    earned_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="achievements")

class LearningProgress(Base):
    __tablename__ = "learning_progress"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    content_type = Column(String)  # chapter, topic, exam
    content_id = Column(Integer)
    progress_percentage = Column(Float, default=0.0)
    time_spent_minutes = Column(Integer, default=0)
    last_accessed = Column(DateTime, default=datetime.utcnow)
    status = Column(String)  # not_started, in_progress, completed

    user = relationship("User", back_populates="learning_progress")

class LearningAnalytics(Base):
    __tablename__ = "learning_analytics"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    topic_id = Column(Integer, ForeignKey("topics.id"))
    total_questions_attempted = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    weak_areas = Column(JSON)  # List of weak sub-topics
    strong_areas = Column(JSON)  # List of strong sub-topics
    recommended_next = Column(JSON)  # AI recommendations
    last_updated = Column(DateTime, default=datetime.utcnow)

class RevisionSchedule(Base):
    """Forgetting-curve based revision reminders"""
    __tablename__ = "revision_schedules"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    topic_id = Column(Integer, ForeignKey("topics.id"))
    next_revision_date = Column(DateTime)
    revision_count = Column(Integer, default=0)
    ease_factor = Column(Float, default=2.5)  # Spaced repetition factor
    interval_days = Column(Integer, default=1)
