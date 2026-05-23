"""
Law Models - Legal Studies Content Hierarchy
"""
from sqlalchemy import Column, Integer, String, Text, ForeignKey, JSON, DateTime, Float, Boolean, Table
from sqlalchemy.orm import relationship
from datetime import datetime
from ..core.database import Base

# Association table for case-statute relationships
case_statute_association = Table(
    'law_case_statute_association',
    Base.metadata,
    Column('case_id', Integer, ForeignKey('law_cases.id'), primary_key=True),
    Column('statute_id', Integer, ForeignKey('law_statutes.id'), primary_key=True)
)

# Association table for related cases
related_cases_association = Table(
    'law_related_cases',
    Base.metadata,
    Column('case_id', Integer, ForeignKey('law_cases.id'), primary_key=True),
    Column('related_case_id', Integer, ForeignKey('law_cases.id'), primary_key=True)
)


class LawSpecialization(Base):
    """Law specialization areas (Constitutional, Criminal, Corporate, etc.)"""
    __tablename__ = "law_specializations"

    id = Column(Integer, primary_key=True)
    slug = Column(String(50), unique=True, nullable=False)  # 'constitutional', 'criminal', etc.
    name = Column(String(100), nullable=False)
    description = Column(Text)
    icon = Column(String(50))  # Material icon name
    gradient = Column(String(100))  # CSS gradient classes
    order_index = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    modules = relationship("LawModule", back_populates="specialization", cascade="all, delete-orphan")
    cases = relationship("LawCase", back_populates="specialization")
    statutes = relationship("LawStatute", back_populates="specialization")


class LawModule(Base):
    """Learning modules within a specialization"""
    __tablename__ = "law_modules"

    id = Column(Integer, primary_key=True)
    specialization_id = Column(Integer, ForeignKey("law_specializations.id"), nullable=False)
    slug = Column(String(100), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    duration_hours = Column(Float, default=0)
    complexity = Column(String(20), default='intermediate')  # beginner, intermediate, advanced
    order_index = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    specialization = relationship("LawSpecialization", back_populates="modules")
    topics = relationship("LawTopic", back_populates="module", cascade="all, delete-orphan")
    cases = relationship("LawCase", back_populates="module")


class LawTopic(Base):
    """Topics within a module"""
    __tablename__ = "law_topics"

    id = Column(Integer, primary_key=True)
    module_id = Column(Integer, ForeignKey("law_modules.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text)
    content = Column(Text)  # Rich text content
    key_concepts = Column(JSON)  # List of key concepts
    related_cases = Column(JSON)  # List of case IDs
    related_statutes = Column(JSON)  # List of statute IDs
    order_index = Column(Integer, default=0)
    estimated_time_minutes = Column(Integer, default=30)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    module = relationship("LawModule", back_populates="topics")


class LawCase(Base):
    """Legal cases with full details"""
    __tablename__ = "law_cases"

    id = Column(Integer, primary_key=True)
    specialization_id = Column(Integer, ForeignKey("law_specializations.id"), nullable=False)
    module_id = Column(Integer, ForeignKey("law_modules.id"), nullable=True)

    # Basic Info
    title = Column(String(300), nullable=False)
    citation = Column(String(200))  # Legal citation format
    year = Column(Integer)
    court = Column(String(100))  # Supreme Court, High Court, etc.
    jurisdiction = Column(String(100))  # India, US, UK, International, etc.
    bench = Column(JSON)  # List of judges

    # Case Content
    summary = Column(Text)
    facts = Column(Text)
    issues = Column(JSON)  # List of legal issues
    holding = Column(Text)  # Court's decision
    reasoning = Column(Text)  # Legal reasoning
    significance = Column(Text)  # Historical/legal significance

    # Metadata
    tags = Column(JSON)  # List of tags for categorization
    is_landmark = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    specialization = relationship("LawSpecialization", back_populates="cases")
    module = relationship("LawModule", back_populates="cases")
    statutes = relationship("LawStatute", secondary=case_statute_association, back_populates="cases")
    related_cases = relationship(
        "LawCase",
        secondary=related_cases_association,
        primaryjoin=id == related_cases_association.c.case_id,
        secondaryjoin=id == related_cases_association.c.related_case_id,
        backref="referencing_cases"
    )
    briefs = relationship("LawAIBrief", back_populates="case", cascade="all, delete-orphan")
    notes = relationship("LawCaseNote", back_populates="case", cascade="all, delete-orphan")


class LawStatute(Base):
    """Statutes, Acts, and Laws"""
    __tablename__ = "law_statutes"

    id = Column(Integer, primary_key=True)
    specialization_id = Column(Integer, ForeignKey("law_specializations.id"), nullable=False)

    title = Column(String(300), nullable=False)
    short_title = Column(String(100))
    year = Column(Integer)
    jurisdiction = Column(String(100))
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    specialization = relationship("LawSpecialization", back_populates="statutes")
    sections = relationship("LawStatuteSection", back_populates="statute", cascade="all, delete-orphan")
    cases = relationship("LawCase", secondary=case_statute_association, back_populates="statutes")


class LawStatuteSection(Base):
    """Sections within a statute"""
    __tablename__ = "law_statute_sections"

    id = Column(Integer, primary_key=True)
    statute_id = Column(Integer, ForeignKey("law_statutes.id"), nullable=False)

    number = Column(String(50), nullable=False)  # Section number
    title = Column(String(300))
    content = Column(Text)
    order_index = Column(Integer, default=0)

    # Relationships
    statute = relationship("LawStatute", back_populates="sections")
    subsections = relationship("LawStatuteSubsection", back_populates="section", cascade="all, delete-orphan")


class LawStatuteSubsection(Base):
    """Subsections within a section"""
    __tablename__ = "law_statute_subsections"

    id = Column(Integer, primary_key=True)
    section_id = Column(Integer, ForeignKey("law_statute_sections.id"), nullable=False)

    number = Column(String(50), nullable=False)
    content = Column(Text)
    order_index = Column(Integer, default=0)

    # Relationships
    section = relationship("LawStatuteSection", back_populates="subsections")


class LawJurisdiction(Base):
    """Available jurisdictions"""
    __tablename__ = "law_jurisdictions"

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)  # 'IN', 'US', 'UK', etc.
    name = Column(String(100), nullable=False)
    country = Column(String(100))
    is_active = Column(Boolean, default=True)


class LawUserProgress(Base):
    """User progress tracking for law content"""
    __tablename__ = "law_user_progress"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    specialization_id = Column(Integer, ForeignKey("law_specializations.id"), nullable=False)

    modules_completed = Column(Integer, default=0)
    topics_completed = Column(Integer, default=0)
    cases_studied = Column(Integer, default=0)
    ai_briefs_generated = Column(Integer, default=0)
    time_spent_minutes = Column(Integer, default=0)
    last_activity = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LawTopicProgress(Base):
    """Track individual topic completion"""
    __tablename__ = "law_topic_progress"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    topic_id = Column(Integer, ForeignKey("law_topics.id"), nullable=False)
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime)
    time_spent_minutes = Column(Integer, default=0)


class LawAIBrief(Base):
    """AI-generated case briefs"""
    __tablename__ = "law_ai_briefs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    case_id = Column(Integer, ForeignKey("law_cases.id"), nullable=False)

    summary = Column(Text)
    key_points = Column(JSON)  # List of key points
    legal_principles = Column(JSON)  # List of legal principles
    practical_implications = Column(JSON)  # List of implications
    generated_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    case = relationship("LawCase", back_populates="briefs")


class LawCaseNote(Base):
    """User notes on cases"""
    __tablename__ = "law_case_notes"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    case_id = Column(Integer, ForeignKey("law_cases.id"), nullable=False)

    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    case = relationship("LawCase", back_populates="notes")


class LawBookmark(Base):
    """User bookmarks for law content"""
    __tablename__ = "law_bookmarks"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    item_type = Column(String(20), nullable=False)  # 'case', 'statute', 'topic'
    item_id = Column(Integer, nullable=False)
    title = Column(String(300))  # Cached title for display
    created_at = Column(DateTime, default=datetime.utcnow)


class LawStudySession(Base):
    """Track study sessions"""
    __tablename__ = "law_study_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    module_id = Column(Integer, ForeignKey("law_modules.id"), nullable=False)

    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime)
    duration_minutes = Column(Integer)
    progress_earned = Column(Float, default=0)
