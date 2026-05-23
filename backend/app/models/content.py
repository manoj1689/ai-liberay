"""
Content Models - Educational Content Hierarchy
"""
from sqlalchemy import Column, Integer, String, Text, ForeignKey, Enum, JSON, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from ..core.database import Base

class ContentCategory(enum.Enum):
    SCHOOL = "school"
    COMPETITIVE = "competitive"
    HIGHER_EDUCATION = "higher_education"
    LAW = "law"
    NOVELS = "novels"

class ContentType(enum.Enum):
    THEORY = "theory"
    EXERCISE = "exercise"
    DIAGRAM = "diagram"
    SUMMARY = "summary"

# School Education Hierarchy
class SchoolClass(Base):
    __tablename__ = "school_classes"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)  # "Class 1", "Class 2", etc.
    grade_number = Column(Integer, nullable=False)
    description = Column(Text)

    subjects = relationship("Subject", back_populates="school_class")

class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    code = Column(String, unique=True)
    description = Column(Text)
    category = Column(Enum(ContentCategory), default=ContentCategory.SCHOOL)
    class_id = Column(Integer, ForeignKey("school_classes.id"))

    school_class = relationship("SchoolClass", back_populates="subjects")
    books = relationship("Book", back_populates="subject")

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    author = Column(String)
    publisher = Column(String)
    edition = Column(String)
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    is_open_source = Column(Integer, default=True)  # Legal compliance
    status = Column(String, default="draft")
    order_index = Column(Integer, default=0)

    subject = relationship("Subject", back_populates="books")
    chapters = relationship("Chapter", back_populates="book")

class Chapter(Base):
    __tablename__ = "chapters"

    id = Column(Integer, primary_key=True)
    number = Column(Integer, nullable=False)
    unit = Column(String)
    unit_number = Column(Integer)
    unit_name = Column(String)
    title = Column(String, nullable=False)
    description = Column(Text)
    book_id = Column(Integer, ForeignKey("books.id"))
    status = Column(String, default="draft")
    order_index = Column(Integer, default=0)

    book = relationship("Book", back_populates="chapters")
    topics = relationship("Topic", back_populates="chapter")

class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    content = Column(Text)
    content_type = Column(Enum(ContentType), default=ContentType.THEORY)
    chapter_id = Column(Integer, ForeignKey("chapters.id"))
    extra_data = Column(JSON)  # For storing additional info
    status = Column(String, default="draft")
    order_index = Column(Integer, default=0)

    chapter = relationship("Chapter", back_populates="topics")
    exercises = relationship("Exercise", back_populates="topic")

class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True)
    question = Column(Text, nullable=False)
    question_type = Column(String)  # objective, subjective, pictorial
    options = Column(JSON)  # For MCQ
    correct_answer = Column(Text)
    explanation = Column(Text)
    difficulty = Column(String)  # easy, medium, hard
    topic_id = Column(Integer, ForeignKey("topics.id"))

    topic = relationship("Topic", back_populates="exercises")

# Competitive Exam Models
class CompetitiveExam(Base):
    __tablename__ = "competitive_exams"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)  # JEE, NEET, UPSC, etc.
    code = Column(String, unique=True)
    description = Column(Text)
    eligibility = Column(Text)

    exam_subjects = relationship("ExamSubject", back_populates="exam")

class ExamSubject(Base):
    __tablename__ = "exam_subjects"

    id = Column(Integer, primary_key=True)
    exam_id = Column(Integer, ForeignKey("competitive_exams.id"))
    subject_id = Column(Integer, ForeignKey("subjects.id"))
    weightage = Column(Integer)  # Percentage weightage in exam

    exam = relationship("CompetitiveExam", back_populates="exam_subjects")

# Higher Education Models
class EducationField(Base):
    __tablename__ = "education_fields"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)  # Engineering, Medical, etc.
    category = Column(String)  # graduation, diploma, professional
    description = Column(Text)

    courses = relationship("Course", back_populates="field")

class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    code = Column(String, unique=True)
    duration = Column(String)
    field_id = Column(Integer, ForeignKey("education_fields.id"))

    field = relationship("EducationField", back_populates="courses")

# Novel/Reading Section
class Novel(Base):
    __tablename__ = "novels"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    author = Column(String)
    genre = Column(String)  # fiction, non-fiction, classic
    summary = Column(Text)
    is_public_domain = Column(Integer, default=True)

    novel_chapters = relationship("NovelChapter", back_populates="novel")

class NovelChapter(Base):
    __tablename__ = "novel_chapters"

    id = Column(Integer, primary_key=True)
    number = Column(Integer)
    title = Column(String)
    summary = Column(Text)
    character_analysis = Column(Text)
    themes = Column(JSON)
    novel_id = Column(Integer, ForeignKey("novels.id"))

    novel = relationship("Novel", back_populates="novel_chapters")


# Document Chunks for Vector DB Storage
class DocumentChunk(Base):
    """
    Stores chunked content for vector database indexing.
    Each chunk is embedded and stored in ChromaDB for semantic search.
    """
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=True)
    chapter_id = Column(Integer, ForeignKey("chapters.id"), nullable=True)
    novel_id = Column(Integer, ForeignKey("novels.id"), nullable=True)

    chunk_index = Column(Integer, nullable=False)  # Order within document
    content = Column(Text, nullable=False)  # The actual chunk text
    token_count = Column(Integer)  # Approximate token count

    # Metadata for filtering and retrieval
    source_type = Column(String, nullable=False)  # "book", "novel", "article"
    source_page = Column(Integer)  # Original page number if available

    # Vector DB reference
    vector_id = Column(String, unique=True)  # UUID for ChromaDB record
    is_indexed = Column(Integer, default=0)  # Whether embedded in vector DB

    chunk_metadata = Column(JSON)  # Additional metadata (headings, etc.)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    book = relationship("Book", backref="chunks")
    chapter = relationship("Chapter", backref="chunks")
    novel = relationship("Novel", backref="chunks")


class UploadedDocument(Base):
    """
    Tracks uploaded documents (PDFs, EPUBs, etc.) before processing.
    """
    __tablename__ = "uploaded_documents"

    id = Column(Integer, primary_key=True)
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # pdf, epub, txt, docx
    file_size = Column(Integer)  # bytes
    file_path = Column(String)  # Storage path

    # Processing status
    status = Column(String, default="pending")  # pending, processing, completed, failed
    error_message = Column(Text)

    # Associated content
    book_id = Column(Integer, ForeignKey("books.id"), nullable=True)
    novel_id = Column(Integer, ForeignKey("novels.id"), nullable=True)

    # Metadata extracted from document
    extracted_title = Column(String)
    extracted_author = Column(String)
    total_pages = Column(Integer)
    total_chunks = Column(Integer)

    uploaded_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)

    book = relationship("Book", backref="source_document")
    novel = relationship("Novel", backref="source_document")
