"""
Admin Dashboard Endpoints - Complete Admin Management System
Including: User Management, Subscriptions, Content CRUD, Coupons, Broadcasts, Reports
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List, Optional
from datetime import datetime, timezone, timedelta
from pydantic import BaseModel
import csv
import os

from ....core.database import get_db
from ....core.config import settings
from ....core.security import get_current_user
from ....models.user import User, UserRole
from ....models.content import (
    Topic, Exercise, Chapter, Book, Subject, SchoolClass,
    DocumentChunk, UploadedDocument, CompetitiveExam, ExamSubject,
    EducationField, Course, Novel, NovelChapter
)
from ....models.law import LawSpecialization, LawModule, LawTopic, LawCase, LawStatute
from ....models.notebook import NotebookEntry, Notebook, AIAutoSave
from ....models.achievement import LearningProgress, LearningAnalytics, RevisionSchedule
from ....services.document_processor import document_processor
from ....services.chunking_service import chunking_service
from ....services.vector_service import vector_service

# Import admin models (create if not exists)
try:
    from ....models.admin import (
        Coupon, CouponUsage, CouponType, CouponStatus,
        Broadcast, BroadcastType, BroadcastChannel,
        GeneratedReport, ReportType, ReportStatus,
        AdminActivityLog, UserRestriction
    )
    from ....models.settings import Subscription, Invoice, Notification, NotificationType
except ImportError:
    pass  # Models will be created

async def require_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


router = APIRouter(dependencies=[Depends(require_admin_user)])


# ============ Pydantic Schemas ============

class BookUploadResponse(BaseModel):
    message: str
    book_id: int
    document_id: int
    status: str
    chunks_created: int = 0


class BookMetadata(BaseModel):
    title: str
    author: Optional[str] = None
    publisher: Optional[str] = None
    edition: Optional[str] = None
    subject_id: Optional[int] = None
    is_open_source: bool = True


class ChunkInfo(BaseModel):
    id: int
    chunk_index: int
    content_preview: str
    token_count: int
    is_indexed: bool
    chapter_title: Optional[str] = None


def serialize_book(book: Book, db: Session) -> dict:
    total_chunks = db.query(func.count(DocumentChunk.id)).filter(
        DocumentChunk.book_id == book.id
    ).scalar() or 0
    indexed_chunks = db.query(func.count(DocumentChunk.id)).filter(
        DocumentChunk.book_id == book.id,
        DocumentChunk.is_indexed == 1
    ).scalar() or 0

    return {
        "id": book.id,
        "title": book.title,
        "author": book.author,
        "publisher": book.publisher,
        "edition": book.edition,
        "subject_id": book.subject_id,
        "is_open_source": bool(book.is_open_source),
        "status": book.status or "draft",
        "order_index": book.order_index or 0,
        "total_chunks": total_chunks,
        "indexed_chunks": indexed_chunks,
    }


def serialize_chapter(chapter: Chapter) -> dict:
    return {
        "id": chapter.id,
        "number": chapter.number,
        "unit": chapter.unit,
        "unit_number": chapter.unit_number,
        "unit_name": chapter.unit_name,
        "title": chapter.title,
        "description": chapter.description,
        "book_id": chapter.book_id,
        "status": chapter.status or "draft",
        "order_index": chapter.order_index or 0,
    }


def serialize_topic(topic: Topic) -> dict:
    return {
        "id": topic.id,
        "title": topic.title,
        "content": topic.content,
        "chapter_id": topic.chapter_id,
        "status": topic.status or "draft",
        "order_index": topic.order_index or 0,
    }


# ============ Book Upload & Processing ============

@router.post("/books/upload", response_model=BookUploadResponse)
async def upload_book(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    author: Optional[str] = Form(None),
    publisher: Optional[str] = Form(None),
    edition: Optional[str] = Form(None),
    subject_id: Optional[int] = Form(None),
    is_open_source: bool = Form(True),
    status: str = Form("draft"),
    order_index: int = Form(0),
    auto_index: bool = Form(True),
    db: Session = Depends(get_db)
):
    """
    Upload a book (PDF, EPUB, TXT, DOCX) and process it into chunks for vector DB.

    - Extracts text from the document
    - Creates a Book record without generating chapters/topics
    - Chunks the full book content for direct reading and embedding
    - Optionally indexes chunks in vector DB (background task)
    """
    # Validate file format
    if not document_processor.is_supported(file.filename):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format. Supported: {document_processor.SUPPORTED_FORMATS}"
        )

    # Check file size
    content = await file.read()
    file_size = len(content)
    max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if file_size > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB"
        )

    try:
        # Save file to disk
        saved_filename, file_path = await document_processor.save_upload(
            content, file.filename, user_id=1  # TODO: Get from auth
        )

        # Create Book record
        book = Book(
            title=title,
            author=author,
            publisher=publisher,
            edition=edition,
            subject_id=subject_id,
            is_open_source=1 if is_open_source else 0,
            status=status,
            order_index=order_index
        )
        db.add(book)
        db.flush()  # Get book.id

        # Create UploadedDocument record
        uploaded_doc = UploadedDocument(
            filename=saved_filename,
            original_filename=file.filename,
            file_type=document_processor.get_file_extension(file.filename),
            file_size=file_size,
            file_path=file_path,
            status="processing",
            book_id=book.id,
            uploaded_by=1,  # TODO: Get from auth
            extracted_title=title,
            extracted_author=author
        )
        db.add(uploaded_doc)
        db.flush()

        # Extract text from document
        extracted = await document_processor.extract_text(file_path)

        # Update document metadata
        if extracted.get("metadata"):
            meta = extracted["metadata"]
            uploaded_doc.total_pages = meta.get("page_count")
            if meta.get("title") and not title:
                book.title = meta["title"]
            if meta.get("author") and not author:
                book.author = meta["author"]

        # Complete book upload stays as a direct book. Chapters/topics are created only
        # when the admin explicitly adds or uploads them.
        chunks_created = 0
        chunks = chunking_service.chunk_document(
            text=extracted.get("text", ""),
            source_type="book",
            source_id=book.id,
            additional_metadata={
                "book_id": book.id,
                "book_title": book.title,
                "direct_book": True
            }
        )

        for chunk in chunks:
            db_chunk = DocumentChunk(
                book_id=book.id,
                chapter_id=None,
                chunk_index=chunk.index,
                content=chunk.content,
                token_count=chunk.token_count,
                source_type="book",
                vector_id=chunk.vector_id,
                is_indexed=0,
                chunk_metadata=chunk.metadata
            )
            db.add(db_chunk)
            chunks_created += 1

        uploaded_doc.total_chunks = chunks_created
        uploaded_doc.status = "completed"
        uploaded_doc.processed_at = datetime.now(timezone.utc)

        db.commit()

        # Index in vector DB (background task)
        if auto_index and chunks_created > 0:
            background_tasks.add_task(
                index_book_chunks_background,
                book.id,
                db
            )

        return BookUploadResponse(
            message="Book uploaded and processed successfully",
            book_id=book.id,
            document_id=uploaded_doc.id,
            status="completed" if not auto_index else "indexing",
            chunks_created=chunks_created
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


async def index_book_chunks_background(book_id: int, db: Session):
    """Background task to index book chunks in vector DB"""
    try:
        chunks = db.query(DocumentChunk).filter(
            DocumentChunk.book_id == book_id,
            DocumentChunk.is_indexed == 0
        ).all()

        if not chunks:
            return

        # Prepare chunks for batch indexing
        chunks_data = [
            {
                "content": chunk.content,
                "vector_id": chunk.vector_id,
                "metadata": {
                    "source_type": "book",
                    "book_id": book_id,
                    "chapter_id": chunk.chapter_id,
                    "chunk_index": chunk.chunk_index,
                    **(chunk.chunk_metadata or {})
                }
            }
            for chunk in chunks
        ]

        # Index in vector DB
        result = await vector_service.index_chunks_batch(chunks_data)

        # Update indexed status
        if result["success_count"] > 0:
            for chunk in chunks:
                chunk.is_indexed = 1
            db.commit()

    except Exception as e:
        print(f"Background indexing failed for book {book_id}: {e}")


def create_text_chunks(
    db: Session,
    text: str,
    book: Book,
    chapter: Chapter,
    source_type: str = "book",
    extra_metadata: Optional[dict] = None
) -> int:
    """Create searchable chunks for text attached to a book chapter."""
    if not text or not text.strip():
        return 0

    chunks = chunking_service.chunk_document(
        text=text,
        source_type=source_type,
        source_id=book.id,
        additional_metadata={
            "book_id": book.id,
            "book_title": book.title,
            "chapter_id": chapter.id,
            "chapter_number": chapter.number,
            "chapter_unit": chapter.unit,
            "chapter_unit_number": chapter.unit_number,
            "chapter_unit_name": chapter.unit_name,
            "chapter_title": chapter.title,
            **(extra_metadata or {})
        }
    )

    for chunk in chunks:
        db.add(DocumentChunk(
            book_id=book.id,
            chapter_id=chapter.id,
            chunk_index=chunk.index,
            content=chunk.content,
            token_count=chunk.token_count,
            source_type=source_type,
            vector_id=chunk.vector_id,
            is_indexed=0,
            chunk_metadata=chunk.metadata
        ))

    return len(chunks)


def _delete_topic_chunks(db: Session, topic_id: int):
    """Delete chunks created from an uploaded topic."""
    topic_chunks = db.query(DocumentChunk).filter(DocumentChunk.source_type == "topic").all()
    for chunk in topic_chunks:
        if (chunk.chunk_metadata or {}).get("topic_id") == topic_id:
            db.delete(chunk)


def delete_topic_tree(db: Session, topic: Topic):
    """Delete a topic and dependent learning/exercise records."""
    topic_id = topic.id

    db.query(Exercise).filter(Exercise.topic_id == topic_id).delete(synchronize_session=False)
    db.query(LearningAnalytics).filter(LearningAnalytics.topic_id == topic_id).delete(synchronize_session=False)
    db.query(RevisionSchedule).filter(RevisionSchedule.topic_id == topic_id).delete(synchronize_session=False)
    db.query(LearningProgress).filter(
        LearningProgress.content_type == "topic",
        LearningProgress.content_id == topic_id
    ).delete(synchronize_session=False)
    db.query(AIAutoSave).filter(AIAutoSave.related_topic_id == topic_id).update(
        {"related_topic_id": None},
        synchronize_session=False
    )
    _delete_topic_chunks(db, topic_id)
    db.delete(topic)


def delete_chapter_tree(db: Session, chapter: Chapter):
    """Delete a chapter, its topics, and chapter-level chunks/progress."""
    for topic in db.query(Topic).filter(Topic.chapter_id == chapter.id).all():
        delete_topic_tree(db, topic)

    db.query(DocumentChunk).filter(DocumentChunk.chapter_id == chapter.id).delete(synchronize_session=False)
    db.query(LearningProgress).filter(
        LearningProgress.content_type == "chapter",
        LearningProgress.content_id == chapter.id
    ).delete(synchronize_session=False)
    db.delete(chapter)


async def delete_book_tree(db: Session, book: Book):
    """Delete a book and all dependent chapters, topics, documents, and chunks."""
    await vector_service.delete_book_vectors(book.id)

    for chapter in db.query(Chapter).filter(Chapter.book_id == book.id).all():
        delete_chapter_tree(db, chapter)

    db.query(DocumentChunk).filter(DocumentChunk.book_id == book.id).delete(synchronize_session=False)
    db.query(UploadedDocument).filter(UploadedDocument.book_id == book.id).delete(synchronize_session=False)
    db.query(LearningProgress).filter(
        LearningProgress.content_type == "book",
        LearningProgress.content_id == book.id
    ).delete(synchronize_session=False)
    db.delete(book)


async def delete_subject_tree(db: Session, subject: Subject):
    """Delete a subject and all books under it."""
    for book in db.query(Book).filter(Book.subject_id == subject.id).all():
        await delete_book_tree(db, book)

    db.query(ExamSubject).filter(ExamSubject.subject_id == subject.id).delete(synchronize_session=False)
    db.delete(subject)


async def delete_class_tree(db: Session, school_class: SchoolClass):
    """Delete a class and all subjects under it."""
    for subject in db.query(Subject).filter(Subject.class_id == school_class.id).all():
        await delete_subject_tree(db, subject)

    db.delete(school_class)


@router.post("/books/{book_id}/reindex")
async def reindex_book(
    book_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Re-index all chunks for a book in the vector database"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    # Reset indexed status
    db.query(DocumentChunk).filter(DocumentChunk.book_id == book_id).update(
        {"is_indexed": 0}
    )
    db.commit()

    # Delete existing vectors
    await vector_service.delete_book_vectors(book_id)

    # Trigger background indexing
    background_tasks.add_task(index_book_chunks_background, book_id, db)

    return {"message": "Re-indexing started", "book_id": book_id}


@router.get("/books/{book_id}/chunks")
async def get_book_chunks(
    book_id: int,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get all chunks for a book"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    chunks = db.query(DocumentChunk).filter(
        DocumentChunk.book_id == book_id
    ).order_by(DocumentChunk.chunk_index).offset(skip).limit(limit).all()

    total = db.query(func.count(DocumentChunk.id)).filter(
        DocumentChunk.book_id == book_id
    ).scalar()

    return {
        "book_id": book_id,
        "book_title": book.title,
        "total_chunks": total,
        "chunks": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content_preview": chunk.content[:200] + "..." if len(chunk.content) > 200 else chunk.content,
                "token_count": chunk.token_count,
                "is_indexed": bool(chunk.is_indexed),
                "chapter_id": chunk.chapter_id
            }
            for chunk in chunks
        ]
    }


@router.get("/books")
async def list_books(subject_id: Optional[int] = None, db: Session = Depends(get_db)):
    """List books, optionally filtered by subject."""
    query = db.query(Book)
    if subject_id:
        query = query.filter(Book.subject_id == subject_id)

    books = query.order_by(Book.order_index, Book.title).all()
    return {"books": [serialize_book(book, db) for book in books]}


@router.post("/books")
async def create_book_details(data: dict, db: Session = Depends(get_db)):
    """Create a book record without uploading a full book file."""
    book = Book(
        title=data.get("title"),
        author=data.get("author"),
        publisher=data.get("publisher"),
        edition=data.get("edition"),
        subject_id=data.get("subject_id"),
        is_open_source=1 if data.get("is_open_source", True) else 0,
        status=data.get("status", "draft"),
        order_index=data.get("order_index", 0)
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    return serialize_book(book, db)


@router.patch("/books/{book_id}")
async def update_book(book_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a book record."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    for field in [
        "title",
        "author",
        "publisher",
        "edition",
        "subject_id",
        "status",
        "order_index",
    ]:
        if field in data:
            setattr(book, field, data[field])

    if "is_open_source" in data:
        book.is_open_source = 1 if data["is_open_source"] else 0

    db.commit()
    db.refresh(book)
    return serialize_book(book, db)


@router.delete("/books/{book_id}")
async def delete_book(book_id: int, db: Session = Depends(get_db)):
    """Delete a book and all chapters, topics, exercises, uploads, and chunks below it."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    await delete_book_tree(db, book)
    db.commit()

    return {"message": "Book deleted successfully", "book_id": book_id}


# ============ Vector DB Management ============

@router.get("/vector-db/stats")
async def get_vector_db_stats():
    """Get vector database statistics"""
    stats = await vector_service.get_collection_stats()
    return stats


@router.post("/vector-db/search")
async def search_vector_db(
    query: str,
    book_id: Optional[int] = None,
    limit: int = 10
):
    """Test semantic search in vector DB"""
    results = await vector_service.semantic_search(
        query=query,
        book_id=book_id,
        limit=limit,
        score_threshold=0.3
    )
    return {
        "query": query,
        "results_count": len(results),
        "results": results
    }


# ============ Content Analytics ============

@router.get("/analytics/popular-topics")
async def get_popular_topics(limit: int = 10, db: Session = Depends(get_db)):
    """Get most accessed topics"""
    # TODO: Implement with proper tracking
    return []


@router.get("/analytics/confusing-chapters")
async def get_confusing_chapters(db: Session = Depends(get_db)):
    """Get chapters with lowest success rates"""
    return []


@router.get("/analytics/content-gaps")
async def get_content_gaps(db: Session = Depends(get_db)):
    """Identify content gaps - topics with few exercises or explanations"""
    return []


@router.get("/analytics/user-activity")
async def get_user_activity_stats(db: Session = Depends(get_db)):
    """Get overall user activity statistics"""
    return {
        "total_users": 0,
        "active_users_today": 0,
        "active_users_week": 0,
        "total_exercises_solved": 0,
        "total_notebooks_created": 0,
        "avg_session_duration_minutes": 0
    }


# ============ Content Management ============

@router.get("/content/review-queue")
async def get_content_review_queue(db: Session = Depends(get_db)):
    """Get AI-generated content pending review"""
    return []


@router.post("/content/approve/{content_id}")
async def approve_content(content_id: int, db: Session = Depends(get_db)):
    """Approve AI-generated content as human-verified"""
    return {"message": "Content approved"}


@router.post("/content/reject/{content_id}")
async def reject_content(content_id: int, reason: str, db: Session = Depends(get_db)):
    """Reject content with reason"""
    return {"message": "Content rejected"}


# ============ Quality Metrics ============

@router.get("/quality/ai-accuracy")
async def get_ai_accuracy_metrics(db: Session = Depends(get_db)):
    """Get AI response accuracy based on user feedback"""
    return {
        "overall_accuracy": 0.0,
        "by_subject": {},
        "by_question_type": {},
        "error_reports": []
    }


@router.get("/quality/error-reports")
async def get_error_reports(
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get user-reported errors"""
    return []


@router.post("/quality/resolve-error/{report_id}")
async def resolve_error_report(report_id: int, resolution: str, db: Session = Depends(get_db)):
    """Resolve an error report"""
    return {"message": "Error resolved"}


# ============ System Health ============

@router.get("/system/health")
async def get_system_health():
    """Get system health metrics"""
    vector_stats = await vector_service.get_collection_stats()

    return {
        "database": "healthy",
        "vector_db": vector_stats.get("status", "unknown"),
        "ai_service": "healthy" if settings.OPENAI_API_KEY else "not_configured",
        "cache": "healthy"
    }


@router.get("/system/usage")
async def get_system_usage(db: Session = Depends(get_db)):
    """Get system resource usage"""
    vector_stats = await vector_service.get_collection_stats()

    total_chunks = db.query(func.count(DocumentChunk.id)).scalar() or 0
    total_books = db.query(func.count(Book.id)).scalar() or 0

    return {
        "api_calls_today": 0,
        "ai_tokens_used": 0,
        "storage_used_gb": 0,
        "vector_db_entries": vector_stats.get("points_count", 0),
        "total_chunks": total_chunks,
        "total_books": total_books
    }


# ============ HELPER FUNCTIONS ============

def log_admin_activity(db: Session, admin_id: int, action: str, resource_type: str = None,
                       resource_id: int = None, details: dict = None, ip_address: str = None):
    """Log admin activity for audit trail"""
    try:
        log = AdminActivityLog(
            admin_id=admin_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address
        )
        db.add(log)
        db.commit()
    except:
        pass  # Don't fail on logging errors


# ============ USER MANAGEMENT ============

@router.get("/users")
async def list_users(
    search: Optional[str] = None,
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all users with filters"""
    query = db.query(User)

    if search:
        query = query.filter(or_(
            User.email.ilike(f"%{search}%"),
            User.username.ilike(f"%{search}%"),
            User.full_name.ilike(f"%{search}%")
        ))

    if role:
        query = query.filter(User.role == UserRole(role))

    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * limit).limit(limit).all()

    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "username": u.username,
                "full_name": u.full_name,
                "role": u.role.value if u.role else "student",
                "is_active": u.is_active,
                "created_at": u.created_at
            } for u in users
        ],
        "total": total,
        "page": page,
        "limit": limit
    }


@router.get("/users/{user_id}")
async def get_user_detail(user_id: int, db: Session = Depends(get_db)):
    """Get detailed user information"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Get subscription
    subscription = None
    try:
        subscription = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    except:
        pass

    # Get user stats
    notebook_count = 0
    try:
        notebook_count = db.query(func.count(Notebook.id)).filter(Notebook.user_id == user_id).scalar() or 0
    except:
        pass

    # Get restrictions
    restrictions = []
    try:
        restriction_records = db.query(UserRestriction).filter(
            UserRestriction.user_id == user_id,
            UserRestriction.is_active == True
        ).all()
        restrictions = [
            {
                "id": r.id,
                "type": r.restriction_type,
                "reason": r.reason,
                "starts_at": r.starts_at,
                "ends_at": r.ends_at
            } for r in restriction_records
        ]
    except:
        pass

    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role.value if user.role else "student",
        "is_active": user.is_active,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "subscription": {
            "plan_type": subscription.plan_type.value if subscription else "free",
            "status": subscription.status.value if subscription else None,
            "current_period_end": subscription.current_period_end if subscription else None
        } if subscription else None,
        "stats": {
            "notebooks": notebook_count
        },
        "restrictions": restrictions
    }


@router.patch("/users/{user_id}")
async def update_user(user_id: int, data: dict, db: Session = Depends(get_db)):
    """Update user information"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    allowed_fields = ["email", "username", "full_name", "is_active"]
    for field, value in data.items():
        if field in allowed_fields:
            setattr(user, field, value)
        elif field == "role" and value:
            user.role = UserRole(value)

    db.commit()
    log_admin_activity(db, 1, "user_updated", "user", user_id, data)

    return {"success": True, "message": "User updated successfully"}


@router.post("/users/{user_id}/reset-password")
async def reset_user_password(user_id: int, data: dict, db: Session = Depends(get_db)):
    """Reset user password (admin action)"""
    from ....core.security import get_password_hash

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    new_password = data.get("new_password")
    if not new_password or len(new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    user.hashed_password = get_password_hash(new_password)
    db.commit()

    log_admin_activity(db, 1, "password_reset", "user", user_id)

    return {"success": True, "message": "Password reset successfully"}


@router.post("/users/{user_id}/ban")
async def ban_user(user_id: int, data: dict, db: Session = Depends(get_db)):
    """Ban a user"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    reason = data.get("reason", "No reason provided")
    duration_days = data.get("duration_days")

    ends_at = None
    if duration_days:
        ends_at = datetime.utcnow() + timedelta(days=duration_days)

    try:
        restriction = UserRestriction(
            user_id=user_id,
            restriction_type="ban",
            reason=reason,
            ends_at=ends_at,
            issued_by=1
        )
        db.add(restriction)
    except:
        pass

    user.is_active = False
    db.commit()

    log_admin_activity(db, 1, "user_banned", "user", user_id, {"reason": reason})

    return {"success": True, "message": "User banned successfully"}


@router.post("/users/{user_id}/unban")
async def unban_user(user_id: int, db: Session = Depends(get_db)):
    """Unban a user"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = True

    try:
        db.query(UserRestriction).filter(
            UserRestriction.user_id == user_id,
            UserRestriction.is_active == True
        ).update({"is_active": False, "lifted_at": datetime.utcnow()})
    except:
        pass

    db.commit()
    log_admin_activity(db, 1, "user_unbanned", "user", user_id)

    return {"success": True, "message": "User unbanned successfully"}


# ============ SUBSCRIPTION MANAGEMENT ============

@router.post("/users/{user_id}/override-subscription")
async def override_subscription(user_id: int, data: dict, db: Session = Depends(get_db)):
    """Override user subscription (admin grant/change)"""
    from ....models.settings import PlanType, SubscriptionStatus

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    plan_type = data.get("plan_type", "premium")
    duration_months = data.get("duration_months")
    reason = data.get("reason", "Admin override")

    subscription = db.query(Subscription).filter(Subscription.user_id == user_id).first()

    if not subscription:
        subscription = Subscription(user_id=user_id)
        db.add(subscription)

    subscription.plan_type = PlanType(plan_type)
    subscription.status = SubscriptionStatus.ACTIVE
    subscription.current_period_start = datetime.utcnow()

    if duration_months:
        subscription.current_period_end = datetime.utcnow() + timedelta(days=30 * duration_months)

    db.commit()
    log_admin_activity(db, 1, "subscription_override", "user", user_id, {
        "plan": plan_type,
        "reason": reason
    })

    return {"success": True, "message": "Subscription updated successfully"}


@router.post("/refunds")
async def issue_refund(data: dict, db: Session = Depends(get_db)):
    """Issue a refund for an invoice"""
    invoice_id = data.get("invoice_id")
    if not invoice_id:
        raise HTTPException(status_code=400, detail="Invoice ID required")

    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    refund_amount = data.get("amount") or invoice.amount
    reason = data.get("reason", "Admin refund")

    # TODO: Process refund through payment provider (Stripe, etc.)

    invoice.status = "refunded"
    db.commit()

    log_admin_activity(db, 1, "refund_issued", "invoice", invoice_id, {
        "amount": refund_amount,
        "reason": reason
    })

    return {"success": True, "message": f"Refund of ${refund_amount} processed"}


# ============ SUBJECT/TOPIC CRUD ============

@router.get("/classes")
async def list_school_classes(db: Session = Depends(get_db)):
    """List all school classes"""
    classes = db.query(SchoolClass).order_by(SchoolClass.grade_number).all()
    return {"classes": [{"id": c.id, "name": c.name, "grade_number": c.grade_number, "description": c.description} for c in classes]}


@router.post("/classes")
async def create_school_class(data: dict, db: Session = Depends(get_db)):
    """Create a new school class"""
    school_class = SchoolClass(
        name=data.get("name"),
        grade_number=data.get("grade_number"),
        description=data.get("description")
    )
    db.add(school_class)
    db.commit()
    db.refresh(school_class)
    return {
        "id": school_class.id,
        "name": school_class.name,
        "grade_number": school_class.grade_number,
        "description": school_class.description
    }


@router.patch("/classes/{class_id}")
async def update_school_class(class_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a school class"""
    school_class = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")

    for field in ["name", "grade_number", "description"]:
        if field in data:
            setattr(school_class, field, data[field])

    db.commit()
    return {"success": True, "message": "Class updated"}


@router.delete("/classes/{class_id}")
async def delete_school_class(class_id: int, db: Session = Depends(get_db)):
    """Delete a school class and all subjects, books, chapters, and topics below it."""
    school_class = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
    if not school_class:
        raise HTTPException(status_code=404, detail="Class not found")

    await delete_class_tree(db, school_class)
    db.commit()
    return {"success": True, "message": "Class deleted"}


@router.get("/subjects")
async def list_subjects(
    category: Optional[str] = None,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """List all subjects"""
    query = db.query(Subject)
    if category:
        query = query.filter(Subject.category == category)
    if class_id:
        query = query.filter(Subject.class_id == class_id)

    subjects = query.all()
    return {"subjects": [{"id": s.id, "name": s.name, "code": s.code, "category": s.category.value if s.category else None, "class_id": s.class_id} for s in subjects]}


@router.post("/subjects")
async def create_subject(data: dict, db: Session = Depends(get_db)):
    """Create a new subject"""
    code = data.get("code")
    existing = db.query(Subject).filter(Subject.code == code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Subject code already exists")

    subject = Subject(
        name=data.get("name"),
        code=code,
        description=data.get("description"),
        class_id=data.get("class_id")
    )
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return {
        "id": subject.id,
        "name": subject.name,
        "code": subject.code,
        "category": subject.category.value if subject.category else None,
        "class_id": subject.class_id
    }


@router.patch("/subjects/{subject_id}")
async def update_subject(subject_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a subject"""
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    for field in ["name", "code", "description", "class_id"]:
        if field in data:
            setattr(subject, field, data[field])

    db.commit()
    return {"success": True, "message": "Subject updated"}


@router.delete("/subjects/{subject_id}")
async def delete_subject(subject_id: int, db: Session = Depends(get_db)):
    """Delete a subject and all books, chapters, and topics below it."""
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    await delete_subject_tree(db, subject)
    db.commit()
    return {"success": True, "message": "Subject deleted"}


@router.post("/chapters")
async def create_chapter(data: dict, db: Session = Depends(get_db)):
    """Create a new chapter"""
    chapter = Chapter(
        number=data.get("number"),
        unit=data.get("unit"),
        unit_number=data.get("unit_number"),
        unit_name=data.get("unit_name") or data.get("unit"),
        title=data.get("title"),
        description=data.get("description"),
        book_id=data.get("book_id"),
        status=data.get("status", "draft"),
        order_index=data.get("order_index", 0)
    )
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    return serialize_chapter(chapter)


@router.get("/chapters")
async def list_chapters(book_id: Optional[int] = None, db: Session = Depends(get_db)):
    """List chapters, optionally filtered by book."""
    query = db.query(Chapter)
    if book_id:
        query = query.filter(Chapter.book_id == book_id)

    chapters = query.order_by(Chapter.order_index, Chapter.number).all()
    return {"chapters": [serialize_chapter(chapter) for chapter in chapters]}


@router.post("/chapters/upload")
async def upload_chapter(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    book_id: int = Form(...),
    number: int = Form(...),
    unit: Optional[str] = Form(None),
    unit_number: Optional[int] = Form(None),
    unit_name: Optional[str] = Form(None),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    status: str = Form("draft"),
    order_index: int = Form(0),
    auto_index: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Upload a chapter file and attach extracted content to one book chapter."""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    if not document_processor.is_supported(file.filename):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format. Supported: {document_processor.SUPPORTED_FORMATS}"
        )

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB")

    try:
        saved_filename, file_path = await document_processor.save_upload(content, file.filename, user_id=1)
        extracted = await document_processor.extract_text(file_path)
        text = extracted.get("text", "")

        chapter = Chapter(
            number=number,
            unit=unit,
            unit_number=unit_number,
            unit_name=unit_name or unit,
            title=title,
            description=description or text[:500],
            book_id=book_id,
            status=status,
            order_index=order_index,
        )
        db.add(chapter)
        db.flush()

        chunks_created = create_text_chunks(db, text, book, chapter, "book")

        uploaded_doc = UploadedDocument(
            filename=saved_filename,
            original_filename=file.filename,
            file_type=document_processor.get_file_extension(file.filename),
            file_size=len(content),
            file_path=file_path,
            status="completed",
            book_id=book.id,
            uploaded_by=1,
            extracted_title=title,
            total_pages=extracted.get("metadata", {}).get("page_count"),
            total_chunks=chunks_created,
            processed_at=datetime.now(timezone.utc)
        )
        db.add(uploaded_doc)
        db.commit()
        db.refresh(chapter)

        if auto_index and chunks_created > 0:
            background_tasks.add_task(index_book_chunks_background, book.id, db)

        return {**serialize_chapter(chapter), "chunks_created": chunks_created}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Chapter upload failed: {str(e)}")


@router.patch("/chapters/{chapter_id}")
async def update_chapter(chapter_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a chapter"""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    for field in [
        "number",
        "unit",
        "unit_number",
        "unit_name",
        "title",
        "description",
        "book_id",
        "status",
        "order_index",
    ]:
        if field in data:
            setattr(chapter, field, data[field])

    db.commit()
    db.refresh(chapter)
    return serialize_chapter(chapter)


@router.delete("/chapters/{chapter_id}")
async def delete_chapter(chapter_id: int, db: Session = Depends(get_db)):
    """Delete a chapter and all topics/exercises below it."""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    delete_chapter_tree(db, chapter)
    db.commit()
    return {"success": True, "message": "Chapter deleted"}


@router.post("/topics")
async def create_topic(data: dict, db: Session = Depends(get_db)):
    """Create a new topic"""
    topic = Topic(
        title=data.get("title"),
        content=data.get("content"),
        chapter_id=data.get("chapter_id"),
        extra_data=data.get("extra_data"),
        status=data.get("status", "draft"),
        order_index=data.get("order_index", 0)
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return serialize_topic(topic)


@router.get("/topics")
async def list_topics(chapter_id: Optional[int] = None, db: Session = Depends(get_db)):
    """List topics, optionally filtered by chapter."""
    query = db.query(Topic)
    if chapter_id:
        query = query.filter(Topic.chapter_id == chapter_id)

    topics = query.order_by(Topic.order_index, Topic.title).all()
    return {"topics": [serialize_topic(topic) for topic in topics]}


@router.post("/topics/upload")
async def upload_topic(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    chapter_id: int = Form(...),
    title: str = Form(...),
    status: str = Form("draft"),
    order_index: int = Form(0),
    auto_index: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Upload a topic file and store extracted content on a topic."""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    book = db.query(Book).filter(Book.id == chapter.book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found for chapter")

    if not document_processor.is_supported(file.filename):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format. Supported: {document_processor.SUPPORTED_FORMATS}"
        )

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB")

    try:
        saved_filename, file_path = await document_processor.save_upload(content, file.filename, user_id=1)
        extracted = await document_processor.extract_text(file_path)
        text = extracted.get("text", "")

        topic = Topic(
            title=title,
            content=text,
            chapter_id=chapter_id,
            status=status,
            order_index=order_index,
        )
        db.add(topic)
        db.flush()

        chunks_created = create_text_chunks(
            db,
            text,
            book,
            chapter,
            "topic",
            {"topic_id": topic.id, "topic_title": topic.title}
        )

        uploaded_doc = UploadedDocument(
            filename=saved_filename,
            original_filename=file.filename,
            file_type=document_processor.get_file_extension(file.filename),
            file_size=len(content),
            file_path=file_path,
            status="completed",
            book_id=book.id,
            uploaded_by=1,
            extracted_title=title,
            total_pages=extracted.get("metadata", {}).get("page_count"),
            total_chunks=chunks_created,
            processed_at=datetime.now(timezone.utc)
        )
        db.add(uploaded_doc)
        db.commit()
        db.refresh(topic)

        if auto_index and chunks_created > 0:
            background_tasks.add_task(index_book_chunks_background, book.id, db)

        return {**serialize_topic(topic), "chunks_created": chunks_created}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Topic upload failed: {str(e)}")


@router.patch("/topics/{topic_id}")
async def update_topic(topic_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a topic"""
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    for field in [
        "title",
        "content",
        "chapter_id",
        "extra_data",
        "status",
        "order_index",
    ]:
        if field in data:
            setattr(topic, field, data[field])

    db.commit()
    db.refresh(topic)
    return serialize_topic(topic)


@router.delete("/topics/{topic_id}")
async def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    """Delete a topic and all exercises/progress below it."""
    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    delete_topic_tree(db, topic)
    db.commit()
    return {"success": True, "message": "Topic deleted"}


# ============ EXERCISE MANAGEMENT ============

@router.get("/exercises")
async def list_exercises(
    topic_id: Optional[int] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List exercises with filters"""
    query = db.query(Exercise)

    if topic_id:
        query = query.filter(Exercise.topic_id == topic_id)
    if difficulty:
        query = query.filter(Exercise.difficulty == difficulty)
    if question_type:
        query = query.filter(Exercise.question_type == question_type)

    total = query.count()
    exercises = query.offset((page - 1) * limit).limit(limit).all()

    return {
        "exercises": [
            {
                "id": e.id,
                "question": e.question,
                "question_type": e.question_type,
                "options": e.options,
                "correct_answer": e.correct_answer,
                "explanation": e.explanation,
                "difficulty": e.difficulty,
                "topic_id": e.topic_id
            } for e in exercises
        ],
        "total": total,
        "page": page,
        "limit": limit
    }


@router.post("/exercises")
async def create_exercise(data: dict, db: Session = Depends(get_db)):
    """Create a new exercise"""
    exercise = Exercise(
        question=data.get("question"),
        question_type=data.get("question_type", "objective"),
        options=data.get("options"),
        correct_answer=data.get("correct_answer"),
        explanation=data.get("explanation"),
        difficulty=data.get("difficulty", "medium"),
        topic_id=data.get("topic_id")
    )
    db.add(exercise)
    db.commit()
    db.refresh(exercise)
    return {"id": exercise.id, "question": exercise.question}


@router.patch("/exercises/{exercise_id}")
async def update_exercise(exercise_id: int, data: dict, db: Session = Depends(get_db)):
    """Update an exercise"""
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    for field in ["question", "question_type", "options", "correct_answer", "explanation", "difficulty"]:
        if field in data:
            setattr(exercise, field, data[field])

    db.commit()
    return {"success": True, "message": "Exercise updated"}


@router.delete("/exercises/{exercise_id}")
async def delete_exercise(exercise_id: int, db: Session = Depends(get_db)):
    """Delete an exercise"""
    exercise = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    db.delete(exercise)
    db.commit()
    return {"success": True, "message": "Exercise deleted"}


@router.post("/exercises/bulk-import")
async def bulk_import_exercises(data: dict, db: Session = Depends(get_db)):
    """Bulk import exercises"""
    topic_id = data.get("topic_id")
    exercises_data = data.get("exercises", [])

    if not topic_id:
        raise HTTPException(status_code=400, detail="Topic ID required")

    topic = db.query(Topic).filter(Topic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    created_count = 0
    for ex_data in exercises_data:
        exercise = Exercise(
            question=ex_data.get("question"),
            question_type=ex_data.get("question_type", "objective"),
            options=ex_data.get("options"),
            correct_answer=ex_data.get("correct_answer"),
            explanation=ex_data.get("explanation"),
            difficulty=ex_data.get("difficulty", "medium"),
            topic_id=topic_id
        )
        db.add(exercise)
        created_count += 1

    db.commit()
    log_admin_activity(db, 1, "exercises_bulk_imported", "topic", topic_id, {"count": created_count})

    return {"success": True, "message": f"{created_count} exercises imported", "count": created_count}


# ============ WEBSITE CATALOG CRUD ============

@router.get("/higher-education/fields")
async def list_education_fields(db: Session = Depends(get_db)):
    fields = db.query(EducationField).order_by(EducationField.name).all()
    return {"fields": [serialize_education_field(field) for field in fields]}


@router.post("/higher-education/fields")
async def create_education_field(data: dict, db: Session = Depends(get_db)):
    field = EducationField(name=data.get("name"), category=data.get("category"), description=data.get("description"))
    db.add(field)
    db.commit()
    db.refresh(field)
    return serialize_education_field(field)


@router.delete("/higher-education/fields/{field_id}")
async def delete_education_field(field_id: int, db: Session = Depends(get_db)):
    field = db.query(EducationField).filter(EducationField.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Education field not found")
    db.delete(field)
    db.commit()
    return {"success": True, "message": "Education field deleted"}


@router.get("/higher-education/courses")
async def list_courses(field_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(Course)
    if field_id:
        query = query.filter(Course.field_id == field_id)
    courses = query.order_by(Course.name).all()
    return {"courses": [serialize_course(course) for course in courses]}


@router.post("/higher-education/courses")
async def create_course(data: dict, db: Session = Depends(get_db)):
    course = Course(
        name=data.get("name"),
        code=data.get("code"),
        duration=data.get("duration"),
        field_id=data.get("field_id"),
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return serialize_course(course)


@router.delete("/higher-education/courses/{course_id}")
async def delete_course(course_id: int, db: Session = Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    db.delete(course)
    db.commit()
    return {"success": True, "message": "Course deleted"}


@router.get("/novels")
async def list_admin_novels(db: Session = Depends(get_db)):
    novels = db.query(Novel).order_by(Novel.title).all()
    return {"novels": [serialize_novel(novel) for novel in novels]}


@router.post("/novels")
async def create_novel(data: dict, db: Session = Depends(get_db)):
    novel = Novel(
        title=data.get("title"),
        author=data.get("author"),
        genre=data.get("genre"),
        summary=data.get("summary"),
        is_public_domain=1 if data.get("is_public_domain", True) else 0,
    )
    db.add(novel)
    db.commit()
    db.refresh(novel)
    return serialize_novel(novel)


@router.delete("/novels/{novel_id}")
async def delete_novel(novel_id: int, db: Session = Depends(get_db)):
    novel = db.query(Novel).filter(Novel.id == novel_id).first()
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    db.delete(novel)
    db.commit()
    return {"success": True, "message": "Novel deleted"}


@router.get("/novels/{novel_id}/chapters")
async def list_novel_chapters(novel_id: int, db: Session = Depends(get_db)):
    chapters = db.query(NovelChapter).filter(NovelChapter.novel_id == novel_id).order_by(NovelChapter.number).all()
    return {"chapters": [serialize_novel_chapter(chapter) for chapter in chapters]}


@router.post("/novels/{novel_id}/chapters")
async def create_novel_chapter(novel_id: int, data: dict, db: Session = Depends(get_db)):
    chapter = NovelChapter(
        novel_id=novel_id,
        number=data.get("number"),
        title=data.get("title"),
        summary=data.get("summary"),
        character_analysis=data.get("character_analysis"),
        themes=data.get("themes") or [],
    )
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    return serialize_novel_chapter(chapter)


@router.delete("/novel-chapters/{chapter_id}")
async def delete_novel_chapter(chapter_id: int, db: Session = Depends(get_db)):
    chapter = db.query(NovelChapter).filter(NovelChapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="Novel chapter not found")
    db.delete(chapter)
    db.commit()
    return {"success": True, "message": "Novel chapter deleted"}


@router.get("/law/specializations")
async def list_admin_law_specializations(db: Session = Depends(get_db)):
    specializations = db.query(LawSpecialization).order_by(LawSpecialization.order_index).all()
    return {"specializations": [serialize_law_specialization(item) for item in specializations]}


@router.post("/law/specializations")
async def create_law_specialization(data: dict, db: Session = Depends(get_db)):
    item = LawSpecialization(
        slug=data.get("slug"),
        name=data.get("name"),
        description=data.get("description"),
        icon=data.get("icon"),
        gradient=data.get("gradient"),
        order_index=data.get("order_index", 0),
        is_active=data.get("is_active", True),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_law_specialization(item)


@router.delete("/law/specializations/{specialization_id}")
async def delete_law_specialization(specialization_id: int, db: Session = Depends(get_db)):
    item = db.query(LawSpecialization).filter(LawSpecialization.id == specialization_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Law specialization not found")
    db.delete(item)
    db.commit()
    return {"success": True, "message": "Law specialization deleted"}


@router.get("/law/modules")
async def list_admin_law_modules(specialization_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(LawModule)
    if specialization_id:
        query = query.filter(LawModule.specialization_id == specialization_id)
    modules = query.order_by(LawModule.order_index).all()
    return {"modules": [serialize_law_module(item) for item in modules]}


@router.post("/law/modules")
async def create_law_module(data: dict, db: Session = Depends(get_db)):
    item = LawModule(
        specialization_id=data.get("specialization_id"),
        slug=data.get("slug"),
        title=data.get("title"),
        description=data.get("description"),
        duration_hours=data.get("duration_hours", 0),
        complexity=data.get("complexity", "intermediate"),
        order_index=data.get("order_index", 0),
        is_active=data.get("is_active", True),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_law_module(item)


@router.delete("/law/modules/{module_id}")
async def delete_law_module(module_id: int, db: Session = Depends(get_db)):
    item = db.query(LawModule).filter(LawModule.id == module_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Law module not found")
    db.delete(item)
    db.commit()
    return {"success": True, "message": "Law module deleted"}


@router.get("/law/topics")
async def list_admin_law_topics(module_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(LawTopic)
    if module_id:
        query = query.filter(LawTopic.module_id == module_id)
    topics = query.order_by(LawTopic.order_index).all()
    return {"topics": [serialize_law_topic(item) for item in topics]}


@router.post("/law/topics")
async def create_law_topic(data: dict, db: Session = Depends(get_db)):
    item = LawTopic(
        module_id=data.get("module_id"),
        title=data.get("title"),
        description=data.get("description"),
        content=data.get("content"),
        key_concepts=data.get("key_concepts") or [],
        related_cases=data.get("related_cases") or [],
        related_statutes=data.get("related_statutes") or [],
        order_index=data.get("order_index", 0),
        estimated_time_minutes=data.get("estimated_time_minutes", 30),
        is_active=data.get("is_active", True),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_law_topic(item)


@router.delete("/law/topics/{topic_id}")
async def delete_law_topic(topic_id: int, db: Session = Depends(get_db)):
    item = db.query(LawTopic).filter(LawTopic.id == topic_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Law topic not found")
    db.delete(item)
    db.commit()
    return {"success": True, "message": "Law topic deleted"}


@router.get("/law/cases")
async def list_admin_law_cases(specialization_id: Optional[int] = None, module_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(LawCase)
    if specialization_id:
        query = query.filter(LawCase.specialization_id == specialization_id)
    if module_id:
        query = query.filter(LawCase.module_id == module_id)
    cases = query.order_by(LawCase.title).all()
    return {"cases": [serialize_law_case(item) for item in cases]}


@router.post("/law/cases")
async def create_law_case(data: dict, db: Session = Depends(get_db)):
    item = LawCase(
        specialization_id=data.get("specialization_id"),
        module_id=data.get("module_id"),
        title=data.get("title"),
        citation=data.get("citation"),
        year=data.get("year"),
        court=data.get("court"),
        jurisdiction=data.get("jurisdiction"),
        bench=data.get("bench") or [],
        summary=data.get("summary"),
        facts=data.get("facts"),
        issues=data.get("issues") or [],
        holding=data.get("holding"),
        reasoning=data.get("reasoning"),
        significance=data.get("significance"),
        tags=data.get("tags") or [],
        is_landmark=data.get("is_landmark", False),
        is_active=data.get("is_active", True),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_law_case(item)


@router.delete("/law/cases/{case_id}")
async def delete_law_case(case_id: int, db: Session = Depends(get_db)):
    item = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Law case not found")
    db.delete(item)
    db.commit()
    return {"success": True, "message": "Law case deleted"}


# ============ COUPON MANAGEMENT ============

@router.get("/coupons")
async def list_coupons(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all coupons"""
    query = db.query(Coupon)

    if status:
        query = query.filter(Coupon.status == CouponStatus(status))

    total = query.count()
    coupons = query.order_by(Coupon.created_at.desc()).offset((page - 1) * limit).limit(limit).all()

    return {
        "coupons": [
            {
                "id": c.id,
                "code": c.code,
                "description": c.description,
                "coupon_type": c.coupon_type.value if c.coupon_type else "percentage",
                "discount_value": c.discount_value,
                "max_uses": c.max_uses,
                "current_uses": c.current_uses,
                "valid_from": c.valid_from,
                "valid_until": c.valid_until,
                "status": c.status.value if c.status else "active",
                "created_at": c.created_at
            } for c in coupons
        ],
        "total": total
    }


@router.post("/coupons")
async def create_coupon(data: dict, db: Session = Depends(get_db)):
    """Create a new coupon"""
    code = data.get("code", "").upper()
    existing = db.query(Coupon).filter(Coupon.code == code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Coupon code already exists")

    coupon = Coupon(
        code=code,
        description=data.get("description"),
        coupon_type=CouponType(data.get("coupon_type", "percentage")),
        discount_value=data.get("discount_value", 0),
        applicable_plans=data.get("applicable_plans"),
        max_uses=data.get("max_uses"),
        max_uses_per_user=data.get("max_uses_per_user", 1),
        valid_from=datetime.utcnow(),
        valid_until=data.get("valid_until"),
        min_purchase_amount=data.get("min_purchase_amount", 0),
        created_by=1
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)

    log_admin_activity(db, 1, "coupon_created", "coupon", coupon.id, {"code": coupon.code})

    return {"id": coupon.id, "code": coupon.code, "message": "Coupon created successfully"}


@router.patch("/coupons/{coupon_id}")
async def update_coupon(coupon_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a coupon"""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    allowed_fields = ["description", "discount_value", "max_uses", "max_uses_per_user", "valid_until", "min_purchase_amount"]
    for field in allowed_fields:
        if field in data:
            setattr(coupon, field, data[field])

    if "status" in data:
        coupon.status = CouponStatus(data["status"])

    db.commit()
    return {"success": True, "message": "Coupon updated"}


@router.delete("/coupons/{coupon_id}")
async def delete_coupon(coupon_id: int, db: Session = Depends(get_db)):
    """Delete a coupon"""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    db.delete(coupon)
    db.commit()
    log_admin_activity(db, 1, "coupon_deleted", "coupon", coupon_id)

    return {"success": True, "message": "Coupon deleted"}


@router.get("/coupons/{coupon_id}/usage")
async def get_coupon_usage(coupon_id: int, db: Session = Depends(get_db)):
    """Get coupon usage history"""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    usages = db.query(CouponUsage).filter(CouponUsage.coupon_id == coupon_id).all()

    return {
        "coupon_code": coupon.code,
        "total_uses": coupon.current_uses,
        "max_uses": coupon.max_uses,
        "usages": [
            {
                "user_id": u.user_id,
                "discount_applied": u.discount_applied,
                "used_at": u.used_at
            } for u in usages
        ]
    }


# ============ BROADCAST NOTIFICATIONS ============

@router.get("/broadcasts")
async def list_broadcasts(
    broadcast_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all broadcasts"""
    query = db.query(Broadcast)

    if broadcast_type:
        query = query.filter(Broadcast.broadcast_type == BroadcastType(broadcast_type))

    total = query.count()
    broadcasts = query.order_by(Broadcast.created_at.desc()).offset((page - 1) * limit).limit(limit).all()

    return {
        "broadcasts": [
            {
                "id": b.id,
                "title": b.title,
                "message": b.message,
                "broadcast_type": b.broadcast_type.value if b.broadcast_type else "announcement",
                "channel": b.channel.value if b.channel else "in_app",
                "scheduled_at": b.scheduled_at,
                "sent_at": b.sent_at,
                "total_recipients": b.total_recipients,
                "delivered_count": b.delivered_count,
                "read_count": b.read_count,
                "is_active": b.is_active,
                "created_at": b.created_at
            } for b in broadcasts
        ],
        "total": total
    }


@router.post("/broadcasts")
async def create_broadcast(
    data: dict,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Create and send a broadcast notification"""
    broadcast = Broadcast(
        title=data.get("title"),
        message=data.get("message"),
        broadcast_type=BroadcastType(data.get("broadcast_type", "announcement")),
        channel=BroadcastChannel(data.get("channel", "in_app")),
        target_filters=data.get("target_filters"),
        scheduled_at=data.get("scheduled_at"),
        extra_data=data.get("extra_data") or {},
        created_by=1
    )
    db.add(broadcast)
    db.commit()
    db.refresh(broadcast)

    # Send immediately if not scheduled
    if not data.get("scheduled_at"):
        background_tasks.add_task(send_broadcast_background, broadcast.id)

    log_admin_activity(db, 1, "broadcast_created", "broadcast", broadcast.id)

    return {"id": broadcast.id, "message": "Broadcast created successfully"}


async def send_broadcast_background(broadcast_id: int):
    """Background task to send broadcast notifications"""
    from ....core.database import SessionLocal
    db = SessionLocal()

    try:
        broadcast = db.query(Broadcast).filter(Broadcast.id == broadcast_id).first()
        if not broadcast:
            return

        # Build user query based on filters
        query = db.query(User).filter(User.is_active == True)

        if broadcast.target_filters:
            filters = broadcast.target_filters
            if "user_role" in filters:
                query = query.filter(User.role.in_([UserRole(r) for r in filters["user_role"]]))

        users = query.all()
        broadcast.total_recipients = len(users)

        # Create notifications for each user
        for user in users:
            notification = Notification(
                user_id=user.id,
                type=NotificationType.SYSTEM,
                title=broadcast.title,
                message=broadcast.message,
                data={"broadcast_id": broadcast_id, **(broadcast.extra_data or {})}
            )
            db.add(notification)
            broadcast.delivered_count += 1

        broadcast.sent_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()


@router.delete("/broadcasts/{broadcast_id}")
async def delete_broadcast(broadcast_id: int, db: Session = Depends(get_db)):
    """Delete a broadcast"""
    broadcast = db.query(Broadcast).filter(Broadcast.id == broadcast_id).first()
    if not broadcast:
        raise HTTPException(status_code=404, detail="Broadcast not found")

    db.delete(broadcast)
    db.commit()
    return {"success": True, "message": "Broadcast deleted"}


# ============ COMPETITIVE EXAM MANAGEMENT ============

@router.get("/exams")
async def list_competitive_exams(db: Session = Depends(get_db)):
    """List all competitive exams"""
    exams = db.query(CompetitiveExam).all()
    return {
        "exams": [
            {
                "id": e.id,
                "name": e.name,
                "code": e.code,
                "description": e.description,
                "eligibility": e.eligibility
            } for e in exams
        ]
    }


@router.post("/exams")
async def create_exam(data: dict, db: Session = Depends(get_db)):
    """Create a new competitive exam"""
    code = data.get("code")
    existing = db.query(CompetitiveExam).filter(CompetitiveExam.code == code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Exam code already exists")

    exam = CompetitiveExam(
        name=data.get("name"),
        code=code,
        description=data.get("description"),
        eligibility=data.get("eligibility")
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return {"id": exam.id, "name": exam.name, "code": exam.code}


@router.patch("/exams/{exam_id}")
async def update_exam(exam_id: int, data: dict, db: Session = Depends(get_db)):
    """Update a competitive exam"""
    exam = db.query(CompetitiveExam).filter(CompetitiveExam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    for field in ["name", "code", "description", "eligibility"]:
        if field in data:
            setattr(exam, field, data[field])

    db.commit()
    return {"success": True, "message": "Exam updated"}


@router.delete("/exams/{exam_id}")
async def delete_exam(exam_id: int, db: Session = Depends(get_db)):
    """Delete a competitive exam"""
    exam = db.query(CompetitiveExam).filter(CompetitiveExam.id == exam_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")

    db.delete(exam)
    db.commit()
    return {"success": True, "message": "Exam deleted"}


@router.post("/exams/{exam_id}/subjects")
async def add_exam_subject(exam_id: int, data: dict, db: Session = Depends(get_db)):
    """Add subject to exam with weightage"""
    subject_id = data.get("subject_id")
    weightage = data.get("weightage", 0)

    existing = db.query(ExamSubject).filter(
        ExamSubject.exam_id == exam_id,
        ExamSubject.subject_id == subject_id
    ).first()

    if existing:
        existing.weightage = weightage
    else:
        mapping = ExamSubject(exam_id=exam_id, subject_id=subject_id, weightage=weightage)
        db.add(mapping)

    db.commit()
    return {"success": True, "message": "Subject mapping updated"}


@router.delete("/exams/{exam_id}/subjects/{subject_id}")
async def remove_exam_subject(exam_id: int, subject_id: int, db: Session = Depends(get_db)):
    """Remove subject from exam"""
    mapping = db.query(ExamSubject).filter(
        ExamSubject.exam_id == exam_id,
        ExamSubject.subject_id == subject_id
    ).first()

    if mapping:
        db.delete(mapping)
        db.commit()

    return {"success": True, "message": "Subject mapping removed"}


# ============ REPORTS & EXPORTS ============

@router.get("/reports")
async def list_reports(
    report_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List generated reports"""
    query = db.query(GeneratedReport)

    if report_type:
        query = query.filter(GeneratedReport.report_type == ReportType(report_type))

    total = query.count()
    reports = query.order_by(GeneratedReport.requested_at.desc()).offset((page - 1) * limit).limit(limit).all()

    return {
        "reports": [
            {
                "id": r.id,
                "name": r.name,
                "report_type": r.report_type.value if r.report_type else None,
                "file_format": r.file_format,
                "status": r.status.value if r.status else "pending",
                "requested_at": r.requested_at,
                "completed_at": r.completed_at
            } for r in reports
        ],
        "total": total
    }


@router.post("/reports/generate")
async def generate_report(
    data: dict,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Generate a new report"""
    report_type = data.get("report_type", "user_activity")
    report_name = data.get("name") or f"{report_type}_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

    report = GeneratedReport(
        name=report_name,
        report_type=ReportType(report_type),
        parameters={
            "date_from": data.get("date_from"),
            "date_to": data.get("date_to"),
            "filters": data.get("filters")
        },
        file_format=data.get("file_format", "csv"),
        status=ReportStatus.PENDING,
        requested_by=1,
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    background_tasks.add_task(generate_report_background, report.id)

    return {"id": report.id, "status": "pending", "message": "Report generation started"}


async def generate_report_background(report_id: int):
    """Background task to generate report"""
    from ....core.database import SessionLocal
    db = SessionLocal()

    try:
        report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
        if not report:
            return

        report.status = ReportStatus.GENERATING
        db.commit()

        try:
            # Generate based on report type
            data = []
            if report.report_type == ReportType.USER_ACTIVITY:
                users = db.query(User).all()
                data = [
                    {
                        "user_id": u.id,
                        "email": u.email,
                        "username": u.username,
                        "role": u.role.value if u.role else "student",
                        "is_active": u.is_active,
                        "created_at": u.created_at.isoformat() if u.created_at else ""
                    }
                    for u in users
                ]
            elif report.report_type == ReportType.REVENUE:
                invoices = db.query(Invoice).filter(Invoice.status == "paid").all()
                data = [
                    {
                        "invoice_id": i.id,
                        "invoice_number": i.invoice_number,
                        "amount": i.amount,
                        "currency": i.currency,
                        "paid_at": i.paid_at.isoformat() if i.paid_at else ""
                    }
                    for i in invoices
                ]

            # Save to file
            reports_dir = "/tmp/reports"
            os.makedirs(reports_dir, exist_ok=True)
            file_path = f"{reports_dir}/{report.name}.{report.file_format}"

            if report.file_format == "csv" and data:
                with open(file_path, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=data[0].keys())
                    writer.writeheader()
                    writer.writerows(data)

            report.file_path = file_path
            report.file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
            report.status = ReportStatus.COMPLETED
            report.completed_at = datetime.utcnow()

        except Exception as e:
            report.status = ReportStatus.FAILED
            report.error_message = str(e)

        db.commit()
    finally:
        db.close()


@router.get("/reports/{report_id}/download")
async def download_report(report_id: int, db: Session = Depends(get_db)):
    """Get report download URL"""
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.status != ReportStatus.COMPLETED:
        raise HTTPException(status_code=400, detail=f"Report status: {report.status.value if report.status else 'unknown'}")

    return {"download_url": f"/api/v1/admin/reports/{report_id}/file", "expires_in": 3600}


# ============ ADMIN ACTIVITY LOG ============

@router.get("/activity-logs")
async def get_activity_logs(
    admin_id: Optional[int] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get admin activity logs"""
    query = db.query(AdminActivityLog)

    if admin_id:
        query = query.filter(AdminActivityLog.admin_id == admin_id)
    if action:
        query = query.filter(AdminActivityLog.action == action)
    if resource_type:
        query = query.filter(AdminActivityLog.resource_type == resource_type)

    total = query.count()
    logs = query.order_by(AdminActivityLog.created_at.desc()).offset((page - 1) * limit).limit(limit).all()

    # Enrich with admin names
    admin_ids = list(set(log.admin_id for log in logs))
    admins = {u.id: u.full_name or u.username for u in db.query(User).filter(User.id.in_(admin_ids)).all()} if admin_ids else {}

    return {
        "logs": [
            {
                "id": log.id,
                "admin_id": log.admin_id,
                "admin_name": admins.get(log.admin_id),
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "details": log.details,
                "ip_address": log.ip_address,
                "created_at": log.created_at
            }
            for log in logs
        ],
        "total": total
    }


# ============ DASHBOARD STATS ============

@router.get("/dashboard/stats")
async def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get admin dashboard statistics"""
    today = datetime.utcnow().date()
    week_ago = today - timedelta(days=7)

    total_users = db.query(func.count(User.id)).scalar() or 0
    active_users = db.query(func.count(User.id)).filter(User.is_active == True).scalar() or 0
    new_users_week = db.query(func.count(User.id)).filter(
        User.created_at >= week_ago
    ).scalar() or 0

    total_books = db.query(func.count(Book.id)).scalar() or 0
    total_exercises = db.query(func.count(Exercise.id)).scalar() or 0
    total_subjects = db.query(func.count(Subject.id)).scalar() or 0

    active_coupons = 0
    try:
        active_coupons = db.query(func.count(Coupon.id)).filter(
            Coupon.status == CouponStatus.ACTIVE
        ).scalar() or 0
    except:
        pass

    return {
        "users": {
            "total": total_users,
            "active": active_users,
            "new_this_week": new_users_week
        },
        "content": {
            "books": total_books,
            "subjects": total_subjects,
            "exercises": total_exercises
        },
        "coupons": {
            "active": active_coupons
        }
    }


def serialize_education_field(field: EducationField) -> dict:
    return {
        "id": field.id,
        "name": field.name,
        "category": field.category,
        "description": field.description,
    }


def serialize_course(course: Course) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "code": course.code,
        "duration": course.duration,
        "field_id": course.field_id,
    }


def serialize_novel(novel: Novel) -> dict:
    return {
        "id": novel.id,
        "title": novel.title,
        "author": novel.author,
        "genre": novel.genre,
        "summary": novel.summary,
        "is_public_domain": bool(novel.is_public_domain),
    }


def serialize_novel_chapter(chapter: NovelChapter) -> dict:
    return {
        "id": chapter.id,
        "number": chapter.number,
        "title": chapter.title,
        "summary": chapter.summary,
        "character_analysis": chapter.character_analysis,
        "themes": chapter.themes or [],
        "novel_id": chapter.novel_id,
    }


def serialize_law_specialization(item: LawSpecialization) -> dict:
    return {
        "id": item.id,
        "slug": item.slug,
        "name": item.name,
        "description": item.description,
        "icon": item.icon,
        "gradient": item.gradient,
        "order_index": item.order_index,
        "is_active": item.is_active,
    }


def serialize_law_module(item: LawModule) -> dict:
    return {
        "id": item.id,
        "specialization_id": item.specialization_id,
        "slug": item.slug,
        "title": item.title,
        "description": item.description,
        "duration_hours": item.duration_hours,
        "complexity": item.complexity,
        "order_index": item.order_index,
        "is_active": item.is_active,
    }


def serialize_law_topic(item: LawTopic) -> dict:
    return {
        "id": item.id,
        "module_id": item.module_id,
        "title": item.title,
        "description": item.description,
        "content": item.content,
        "key_concepts": item.key_concepts or [],
        "order_index": item.order_index,
        "estimated_time_minutes": item.estimated_time_minutes,
        "is_active": item.is_active,
    }


def serialize_law_case(item: LawCase) -> dict:
    return {
        "id": item.id,
        "specialization_id": item.specialization_id,
        "module_id": item.module_id,
        "title": item.title,
        "citation": item.citation,
        "year": item.year,
        "court": item.court,
        "jurisdiction": item.jurisdiction,
        "summary": item.summary,
        "tags": item.tags or [],
        "is_landmark": item.is_landmark,
        "is_active": item.is_active,
    }
