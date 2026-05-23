"""
Content Management Endpoints - Educational Content Hierarchy
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from ....core.database import get_db
from ....schemas.content import (
    TopicResponse, ChapterResponse, ExerciseResponse,
    TopicCreate, ExerciseCreate
)
from ....models.content import (
    SchoolClass, Subject, Book, Chapter, Topic, Exercise,
    CompetitiveExam, EducationField, Course, Novel, DocumentChunk
)

router = APIRouter()

# ============ School Education Routes ============

@router.get("/classes", response_model=List[dict])
async def get_all_classes(db: Session = Depends(get_db)):
    """Get all school classes (Class 1-12)"""
    classes = db.query(SchoolClass).order_by(SchoolClass.grade_number).all()
    return [{"id": c.id, "name": c.name, "grade": c.grade_number} for c in classes]

@router.get("/classes/{class_id}/subjects", response_model=List[dict])
async def get_subjects_by_class(class_id: int, db: Session = Depends(get_db)):
    """Get all subjects for a class"""
    subjects = db.query(Subject).filter(Subject.class_id == class_id).all()
    return subjects

@router.get("/subjects/{subject_id}/books", response_model=List[dict])
async def get_books_by_subject(subject_id: int, db: Session = Depends(get_db)):
    """Get all books for a subject"""
    books = db.query(Book).filter(Book.subject_id == subject_id).all()
    return books

@router.get("/books/{book_id}/read", response_model=dict)
async def read_book_directly(book_id: int, db: Session = Depends(get_db)):
    """Read a complete uploaded book directly from stored chunks"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    chunks = db.query(DocumentChunk).filter(
        DocumentChunk.book_id == book_id
    ).order_by(DocumentChunk.chunk_index).all()

    return {
        "book": {
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "publisher": book.publisher,
            "edition": book.edition,
            "subject_id": book.subject_id,
        },
        "chunks": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "chapter_id": chunk.chapter_id,
            }
            for chunk in chunks
        ],
        "content": "\n\n".join(chunk.content for chunk in chunks),
        "has_manual_chapters": db.query(Chapter).filter(Chapter.book_id == book_id).count() > 0
    }

@router.get("/books/{book_id}/chapters", response_model=List[ChapterResponse])
async def get_chapters_by_book(book_id: int, db: Session = Depends(get_db)):
    """Get all chapters in a book"""
    chapters = db.query(Chapter).filter(
        Chapter.book_id == book_id
    ).order_by(Chapter.order_index, Chapter.number).all()
    return chapters

@router.get("/chapters/{chapter_id}/topics", response_model=List[TopicResponse])
async def get_topics_by_chapter(chapter_id: int, db: Session = Depends(get_db)):
    """Get all topics in a chapter"""
    topics = db.query(Topic).filter(
        Topic.chapter_id == chapter_id
    ).order_by(Topic.order_index, Topic.title).all()
    return topics

@router.get("/topics/{topic_id}", response_model=TopicResponse)
async def get_topic(topic_id: int, db: Session = Depends(get_db)):
    """Get topic details"""
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    return topic

@router.get("/topics/{topic_id}/exercises", response_model=List[ExerciseResponse])
async def get_exercises_by_topic(
    topic_id: int,
    question_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get exercises for a topic with optional filters"""
    query = db.query(Exercise).filter(Exercise.topic_id == topic_id)

    if question_type:
        query = query.filter(Exercise.question_type == question_type)
    if difficulty:
        query = query.filter(Exercise.difficulty == difficulty)

    return query.all()

# ============ Competitive Exam Routes ============

@router.get("/competitive-exams", response_model=List[dict])
async def get_competitive_exams(db: Session = Depends(get_db)):
    """Get all competitive exams (JEE, NEET, UPSC, etc.)"""
    exams = db.query(CompetitiveExam).all()
    return exams

@router.get("/competitive-exams/{exam_id}", response_model=dict)
async def get_exam_details(exam_id: int, db: Session = Depends(get_db)):
    """Get exam details with subjects and weightage"""
    exam = db.query(CompetitiveExam).filter(CompetitiveExam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    return exam

# ============ Higher Education Routes ============

@router.get("/higher-education/fields", response_model=List[dict])
async def get_education_fields(
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get education fields (Engineering, Medical, etc.)"""
    query = db.query(EducationField)
    if category:
        query = query.filter(EducationField.category == category)
    return query.all()

@router.get("/higher-education/fields/{field_id}/courses", response_model=List[dict])
async def get_courses_by_field(field_id: int, db: Session = Depends(get_db)):
    """Get courses in an education field"""
    courses = db.query(Course).filter(Course.field_id == field_id).all()
    return courses

# ============ Novels/Reading Section Routes ============

@router.get("/novels", response_model=List[dict])
async def get_novels(
    genre: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get novels with optional genre filter"""
    query = db.query(Novel).filter(Novel.is_public_domain == True)
    if genre:
        query = query.filter(Novel.genre == genre)
    return query.all()

@router.get("/novels/{novel_id}", response_model=dict)
async def get_novel_details(novel_id: int, db: Session = Depends(get_db)):
    """Get novel with chapters and analysis"""
    novel = db.query(Novel).filter(Novel.id == novel_id).first()
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    return novel

# ============ Search Routes ============

@router.get("/search")
async def search_content(
    q: str = Query(..., min_length=2),
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Search across all content types"""
    # TODO: Implement semantic search with vector embeddings
    results = {
        "topics": [],
        "exercises": [],
        "novels": []
    }
    return results
