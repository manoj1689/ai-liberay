"""
Law Endpoints - Legal Studies API
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List, Optional
from datetime import datetime, timedelta

from ....core.database import get_db
from ....core.security import get_current_user
from ....models.user import User
from ....models.law import (
    LawSpecialization, LawModule, LawTopic, LawCase, LawStatute,
    LawStatuteSection, LawJurisdiction, LawUserProgress, LawTopicProgress,
    LawAIBrief, LawCaseNote, LawBookmark, LawStudySession
)
from ....schemas.law import (
    LawSpecializationResponse, LawSpecializationListResponse,
    LawModuleResponse, LawModulesListResponse,
    LawTopicResponse, LawTopicsListResponse,
    LawCaseResponse, LawCaseListItem, LawCasesListResponse,
    LawStatuteResponse, LawStatuteListItem, LawStatutesListResponse,
    LawStatuteSectionResponse,
    LawProgressResponse, LawProgressListResponse, LawDashboardStatsResponse,
    AILegalBriefResponse, SimplifyTextRequest, SimplifyTextResponse,
    ExplainConceptRequest, ExplainConceptResponse,
    CompareCasesRequest, CompareCasesResponse, SimilarPrecedentsResponse,
    LawSearchResult, LawSearchResponse,
    LawBookmarkResponse, LawBookmarksListResponse, LawBookmarkCreate,
    LawCaseNoteResponse, LawCaseNotesListResponse, LawCaseNoteCreate,
    StartStudySessionRequest, StartStudySessionResponse, EndStudySessionResponse,
    LawJurisdictionResponse, LawJurisdictionsListResponse,
    SuccessResponse, SuccessWithIdResponse, TopicCompleteResponse
)

router = APIRouter()


# ============ Specializations ============

@router.get("/specializations", response_model=LawSpecializationListResponse)
async def get_specializations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all law specializations with progress"""
    specializations = db.query(LawSpecialization).filter(
        LawSpecialization.is_active == True
    ).order_by(LawSpecialization.order_index).all()

    result = []
    for spec in specializations:
        # Get counts
        modules_count = db.query(func.count(LawModule.id)).filter(
            LawModule.specialization_id == spec.id,
            LawModule.is_active == True
        ).scalar()
        cases_count = db.query(func.count(LawCase.id)).filter(
            LawCase.specialization_id == spec.id,
            LawCase.is_active == True
        ).scalar()

        # Get user progress
        progress = db.query(LawUserProgress).filter(
            LawUserProgress.user_id == current_user.id,
            LawUserProgress.specialization_id == spec.id
        ).first()

        result.append(LawSpecializationResponse(
            id=spec.id,
            slug=spec.slug,
            name=spec.name,
            description=spec.description,
            icon=spec.icon,
            gradient=spec.gradient,
            order_index=spec.order_index,
            is_active=spec.is_active,
            modules_count=modules_count or 0,
            cases_count=cases_count or 0,
            progress=calculate_specialization_progress(db, current_user.id, spec.id) if progress else 0
        ))

    return LawSpecializationListResponse(specializations=result)


@router.get("/specializations/{specialization_id}", response_model=LawSpecializationResponse)
async def get_specialization(
    specialization_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single specialization by ID or slug"""
    # Try to find by slug first, then by ID
    spec = db.query(LawSpecialization).filter(
        or_(
            LawSpecialization.slug == specialization_id,
            LawSpecialization.id == int(specialization_id) if specialization_id.isdigit() else False
        )
    ).first()

    if not spec:
        raise HTTPException(status_code=404, detail="Specialization not found")

    modules_count = db.query(func.count(LawModule.id)).filter(
        LawModule.specialization_id == spec.id
    ).scalar()
    cases_count = db.query(func.count(LawCase.id)).filter(
        LawCase.specialization_id == spec.id
    ).scalar()

    return LawSpecializationResponse(
        id=spec.id,
        slug=spec.slug,
        name=spec.name,
        description=spec.description,
        icon=spec.icon,
        gradient=spec.gradient,
        order_index=spec.order_index,
        is_active=spec.is_active,
        modules_count=modules_count or 0,
        cases_count=cases_count or 0,
        progress=calculate_specialization_progress(db, current_user.id, spec.id)
    )


# ============ Modules ============

@router.get("/specializations/{specialization_id}/modules", response_model=LawModulesListResponse)
async def get_modules(
    specialization_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get modules for a specialization"""
    # Find specialization
    spec = db.query(LawSpecialization).filter(
        or_(
            LawSpecialization.slug == specialization_id,
            LawSpecialization.id == int(specialization_id) if specialization_id.isdigit() else False
        )
    ).first()

    if not spec:
        raise HTTPException(status_code=404, detail="Specialization not found")

    modules = db.query(LawModule).filter(
        LawModule.specialization_id == spec.id,
        LawModule.is_active == True
    ).order_by(LawModule.order_index).all()

    result = []
    for module in modules:
        topics_count = db.query(func.count(LawTopic.id)).filter(
            LawTopic.module_id == module.id
        ).scalar()
        cases_count = db.query(func.count(LawCase.id)).filter(
            LawCase.module_id == module.id
        ).scalar()

        progress = calculate_module_progress(db, current_user.id, module.id)

        result.append(LawModuleResponse(
            id=module.id,
            specialization_id=module.specialization_id,
            slug=module.slug,
            title=module.title,
            description=module.description,
            duration_hours=module.duration_hours,
            complexity=module.complexity,
            order_index=module.order_index,
            is_active=module.is_active,
            topics_count=topics_count or 0,
            cases_count=cases_count or 0,
            progress=progress,
            is_completed=progress >= 100
        ))

    return LawModulesListResponse(modules=result, total=len(result))


@router.get("/specializations/{specialization_id}/modules/{module_id}", response_model=LawModuleResponse)
async def get_module(
    specialization_id: str,
    module_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single module"""
    module = db.query(LawModule).filter(
        or_(
            LawModule.slug == module_id,
            LawModule.id == int(module_id) if module_id.isdigit() else False
        )
    ).first()

    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    topics_count = db.query(func.count(LawTopic.id)).filter(LawTopic.module_id == module.id).scalar()
    cases_count = db.query(func.count(LawCase.id)).filter(LawCase.module_id == module.id).scalar()
    progress = calculate_module_progress(db, current_user.id, module.id)

    return LawModuleResponse(
        id=module.id,
        specialization_id=module.specialization_id,
        slug=module.slug,
        title=module.title,
        description=module.description,
        duration_hours=module.duration_hours,
        complexity=module.complexity,
        order_index=module.order_index,
        is_active=module.is_active,
        topics_count=topics_count or 0,
        cases_count=cases_count or 0,
        progress=progress,
        is_completed=progress >= 100
    )


@router.get("/specializations/{specialization_id}/modules/{module_id}/topics", response_model=LawTopicsListResponse)
async def get_module_topics(
    specialization_id: str,
    module_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get topics for a module"""
    module = db.query(LawModule).filter(
        or_(
            LawModule.slug == module_id,
            LawModule.id == int(module_id) if module_id.isdigit() else False
        )
    ).first()

    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    topics = db.query(LawTopic).filter(
        LawTopic.module_id == module.id,
        LawTopic.is_active == True
    ).order_by(LawTopic.order_index).all()

    result = []
    for topic in topics:
        # Check if user completed this topic
        topic_progress = db.query(LawTopicProgress).filter(
            LawTopicProgress.user_id == current_user.id,
            LawTopicProgress.topic_id == topic.id
        ).first()

        result.append(LawTopicResponse(
            id=topic.id,
            module_id=topic.module_id,
            title=topic.title,
            description=topic.description,
            content=topic.content,
            key_concepts=topic.key_concepts or [],
            related_cases=topic.related_cases or [],
            related_statutes=topic.related_statutes or [],
            order_index=topic.order_index,
            estimated_time_minutes=topic.estimated_time_minutes,
            is_completed=topic_progress.is_completed if topic_progress else False
        ))

    return LawTopicsListResponse(topics=result)


# ============ Topics ============

@router.get("/topics/{topic_id}", response_model=LawTopicResponse)
async def get_topic(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single topic"""
    topic = db.query(LawTopic).filter(LawTopic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    topic_progress = db.query(LawTopicProgress).filter(
        LawTopicProgress.user_id == current_user.id,
        LawTopicProgress.topic_id == topic.id
    ).first()

    return LawTopicResponse(
        id=topic.id,
        module_id=topic.module_id,
        title=topic.title,
        description=topic.description,
        content=topic.content,
        key_concepts=topic.key_concepts or [],
        related_cases=topic.related_cases or [],
        related_statutes=topic.related_statutes or [],
        order_index=topic.order_index,
        estimated_time_minutes=topic.estimated_time_minutes,
        is_completed=topic_progress.is_completed if topic_progress else False
    )


@router.post("/topics/{topic_id}/complete", response_model=TopicCompleteResponse)
async def mark_topic_complete(
    topic_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Mark a topic as complete"""
    topic = db.query(LawTopic).filter(LawTopic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Create or update progress
    progress = db.query(LawTopicProgress).filter(
        LawTopicProgress.user_id == current_user.id,
        LawTopicProgress.topic_id == topic_id
    ).first()

    if not progress:
        progress = LawTopicProgress(
            user_id=current_user.id,
            topic_id=topic_id,
            is_completed=True,
            completed_at=datetime.utcnow()
        )
        db.add(progress)
    else:
        progress.is_completed = True
        progress.completed_at = datetime.utcnow()

    # Update user's specialization progress
    module = db.query(LawModule).filter(LawModule.id == topic.module_id).first()
    if module:
        update_user_progress(db, current_user.id, module.specialization_id)

    db.commit()

    return TopicCompleteResponse(
        success=True,
        progress=calculate_module_progress(db, current_user.id, topic.module_id)
    )


# ============ Cases ============

@router.get("/cases", response_model=LawCasesListResponse)
async def get_cases(
    specialization: Optional[str] = None,
    module: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    year_from: Optional[int] = None,
    year_to: Optional[int] = None,
    search: Optional[str] = None,
    tags: Optional[str] = None,  # Comma-separated
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get cases with filters"""
    query = db.query(LawCase).filter(LawCase.is_active == True)

    # Apply filters
    if specialization:
        spec = db.query(LawSpecialization).filter(
            or_(LawSpecialization.slug == specialization,
                LawSpecialization.id == int(specialization) if specialization.isdigit() else False)
        ).first()
        if spec:
            query = query.filter(LawCase.specialization_id == spec.id)

    if module:
        mod = db.query(LawModule).filter(
            or_(LawModule.slug == module,
                LawModule.id == int(module) if module.isdigit() else False)
        ).first()
        if mod:
            query = query.filter(LawCase.module_id == mod.id)

    if jurisdiction:
        query = query.filter(LawCase.jurisdiction == jurisdiction)

    if year_from:
        query = query.filter(LawCase.year >= year_from)

    if year_to:
        query = query.filter(LawCase.year <= year_to)

    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                LawCase.title.ilike(search_term),
                LawCase.summary.ilike(search_term),
                LawCase.citation.ilike(search_term)
            )
        )

    if tags:
        tag_list = [t.strip() for t in tags.split(',')]
        for tag in tag_list:
            query = query.filter(LawCase.tags.contains([tag]))

    total = query.count()
    cases = query.order_by(LawCase.year.desc()).offset((page - 1) * limit).limit(limit).all()

    return LawCasesListResponse(
        cases=[LawCaseListItem(
            id=c.id,
            title=c.title,
            citation=c.citation,
            year=c.year,
            court=c.court,
            jurisdiction=c.jurisdiction,
            summary=c.summary,
            specialization_id=c.specialization_id,
            tags=c.tags or [],
            is_landmark=c.is_landmark
        ) for c in cases],
        total=total,
        page=page,
        limit=limit
    )


@router.get("/cases/{case_id}", response_model=LawCaseResponse)
async def get_case(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a single case with full details"""
    case = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Track that user studied this case
    track_case_studied(db, current_user.id, case.specialization_id)

    return LawCaseResponse(
        id=case.id,
        title=case.title,
        citation=case.citation,
        year=case.year,
        court=case.court,
        jurisdiction=case.jurisdiction,
        bench=case.bench or [],
        summary=case.summary,
        facts=case.facts,
        issues=case.issues or [],
        holding=case.holding,
        reasoning=case.reasoning,
        significance=case.significance,
        tags=case.tags or [],
        related_cases=[c.id for c in case.related_cases] if case.related_cases else [],
        specialization_id=case.specialization_id,
        module_id=case.module_id,
        is_landmark=case.is_landmark,
        created_at=case.created_at
    )


@router.get("/cases/{case_id}/related", response_model=dict)
async def get_related_cases(
    case_id: int,
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get related cases"""
    case = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Get explicitly related cases
    related = case.related_cases[:limit] if case.related_cases else []

    # If not enough, get cases from same specialization/tags
    if len(related) < limit:
        additional = db.query(LawCase).filter(
            LawCase.specialization_id == case.specialization_id,
            LawCase.id != case_id,
            LawCase.id.notin_([c.id for c in related]),
            LawCase.is_active == True
        ).limit(limit - len(related)).all()
        related.extend(additional)

    return {"cases": [LawCaseListItem(
        id=c.id,
        title=c.title,
        citation=c.citation,
        year=c.year,
        court=c.court,
        jurisdiction=c.jurisdiction,
        summary=c.summary,
        specialization_id=c.specialization_id,
        tags=c.tags or [],
        is_landmark=c.is_landmark
    ) for c in related]}


@router.get("/landmark-cases", response_model=dict)
async def get_landmark_cases(
    specialization: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get landmark cases"""
    query = db.query(LawCase).filter(
        LawCase.is_landmark == True,
        LawCase.is_active == True
    )

    if specialization:
        spec = db.query(LawSpecialization).filter(
            or_(LawSpecialization.slug == specialization,
                LawSpecialization.id == int(specialization) if specialization.isdigit() else False)
        ).first()
        if spec:
            query = query.filter(LawCase.specialization_id == spec.id)

    cases = query.order_by(LawCase.year.desc()).limit(limit).all()

    return {"cases": [LawCaseListItem(
        id=c.id,
        title=c.title,
        citation=c.citation,
        year=c.year,
        court=c.court,
        jurisdiction=c.jurisdiction,
        summary=c.summary,
        specialization_id=c.specialization_id,
        tags=c.tags or [],
        is_landmark=c.is_landmark
    ) for c in cases]}


# ============ Statutes ============

@router.get("/statutes", response_model=LawStatutesListResponse)
async def get_statutes(
    specialization: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get statutes with filters"""
    query = db.query(LawStatute).filter(LawStatute.is_active == True)

    if specialization:
        spec = db.query(LawSpecialization).filter(
            or_(LawSpecialization.slug == specialization,
                LawSpecialization.id == int(specialization) if specialization.isdigit() else False)
        ).first()
        if spec:
            query = query.filter(LawStatute.specialization_id == spec.id)

    if jurisdiction:
        query = query.filter(LawStatute.jurisdiction == jurisdiction)

    if search:
        search_term = f"%{search}%"
        query = query.filter(
            or_(
                LawStatute.title.ilike(search_term),
                LawStatute.short_title.ilike(search_term)
            )
        )

    total = query.count()
    statutes = query.order_by(LawStatute.year.desc()).offset((page - 1) * limit).limit(limit).all()

    return LawStatutesListResponse(
        statutes=[LawStatuteListItem(
            id=s.id,
            title=s.title,
            short_title=s.short_title,
            year=s.year,
            jurisdiction=s.jurisdiction,
            specialization_id=s.specialization_id
        ) for s in statutes],
        total=total,
        page=page,
        limit=limit
    )


@router.get("/statutes/{statute_id}", response_model=LawStatuteResponse)
async def get_statute(
    statute_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a statute with sections"""
    statute = db.query(LawStatute).filter(LawStatute.id == statute_id).first()
    if not statute:
        raise HTTPException(status_code=404, detail="Statute not found")

    sections = db.query(LawStatuteSection).filter(
        LawStatuteSection.statute_id == statute_id
    ).order_by(LawStatuteSection.order_index).all()

    return LawStatuteResponse(
        id=statute.id,
        title=statute.title,
        short_title=statute.short_title,
        year=statute.year,
        jurisdiction=statute.jurisdiction,
        description=statute.description,
        specialization_id=statute.specialization_id,
        sections=[LawStatuteSectionResponse(
            id=s.id,
            number=s.number,
            title=s.title,
            content=s.content,
            subsections=[{
                "id": sub.id,
                "number": sub.number,
                "content": sub.content
            } for sub in s.subsections]
        ) for s in sections],
        related_cases=[c.id for c in statute.cases] if statute.cases else []
    )


@router.get("/statutes/{statute_id}/sections/{section_number}", response_model=LawStatuteSectionResponse)
async def get_statute_section(
    statute_id: int,
    section_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get a specific section of a statute"""
    section = db.query(LawStatuteSection).filter(
        LawStatuteSection.statute_id == statute_id,
        LawStatuteSection.number == section_number
    ).first()

    if not section:
        raise HTTPException(status_code=404, detail="Section not found")

    return LawStatuteSectionResponse(
        id=section.id,
        number=section.number,
        title=section.title,
        content=section.content,
        subsections=[{
            "id": sub.id,
            "number": sub.number,
            "content": sub.content
        } for sub in section.subsections]
    )


# ============ Progress ============

@router.get("/progress", response_model=LawProgressListResponse)
async def get_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's progress across all specializations"""
    specializations = db.query(LawSpecialization).filter(
        LawSpecialization.is_active == True
    ).all()

    result = []
    for spec in specializations:
        progress = db.query(LawUserProgress).filter(
            LawUserProgress.user_id == current_user.id,
            LawUserProgress.specialization_id == spec.id
        ).first()

        total_modules = db.query(func.count(LawModule.id)).filter(
            LawModule.specialization_id == spec.id
        ).scalar()

        result.append(LawProgressResponse(
            specialization_id=spec.id,
            specialization_name=spec.name,
            overall_progress=calculate_specialization_progress(db, current_user.id, spec.id),
            modules_completed=progress.modules_completed if progress else 0,
            modules_total=total_modules or 0,
            cases_studied=progress.cases_studied if progress else 0,
            ai_briefs_generated=progress.ai_briefs_generated if progress else 0,
            time_spent_hours=(progress.time_spent_minutes / 60) if progress else 0,
            last_activity=progress.last_activity if progress else None
        ))

    return LawProgressListResponse(progress=result)


@router.get("/progress/{specialization_id}", response_model=LawProgressResponse)
async def get_specialization_progress(
    specialization_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's progress for a specific specialization"""
    spec = db.query(LawSpecialization).filter(
        or_(
            LawSpecialization.slug == specialization_id,
            LawSpecialization.id == int(specialization_id) if specialization_id.isdigit() else False
        )
    ).first()

    if not spec:
        raise HTTPException(status_code=404, detail="Specialization not found")

    progress = db.query(LawUserProgress).filter(
        LawUserProgress.user_id == current_user.id,
        LawUserProgress.specialization_id == spec.id
    ).first()

    total_modules = db.query(func.count(LawModule.id)).filter(
        LawModule.specialization_id == spec.id
    ).scalar()

    return LawProgressResponse(
        specialization_id=spec.id,
        specialization_name=spec.name,
        overall_progress=calculate_specialization_progress(db, current_user.id, spec.id),
        modules_completed=progress.modules_completed if progress else 0,
        modules_total=total_modules or 0,
        cases_studied=progress.cases_studied if progress else 0,
        ai_briefs_generated=progress.ai_briefs_generated if progress else 0,
        time_spent_hours=(progress.time_spent_minutes / 60) if progress else 0,
        last_activity=progress.last_activity if progress else None
    )


@router.get("/dashboard/stats", response_model=LawDashboardStatsResponse)
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get dashboard statistics"""
    total_cases = db.query(func.count(LawCase.id)).filter(LawCase.is_active == True).scalar()
    total_statutes = db.query(func.count(LawStatute.id)).filter(LawStatute.is_active == True).scalar()
    total_modules = db.query(func.count(LawModule.id)).filter(LawModule.is_active == True).scalar()

    # User stats
    user_progress = db.query(func.sum(LawUserProgress.cases_studied)).filter(
        LawUserProgress.user_id == current_user.id
    ).scalar()
    user_briefs = db.query(func.count(LawAIBrief.id)).filter(
        LawAIBrief.user_id == current_user.id
    ).scalar()

    # Calculate study streak
    study_streak = calculate_study_streak(db, current_user.id)

    # Weekly progress (last 7 days)
    weekly_progress = []
    for i in range(7):
        date = datetime.utcnow() - timedelta(days=6 - i)
        day_sessions = db.query(func.sum(LawStudySession.duration_minutes)).filter(
            LawStudySession.user_id == current_user.id,
            func.date(LawStudySession.started_at) == date.date()
        ).scalar()
        weekly_progress.append({
            "day": date.strftime("%a"),
            "hours": round((day_sessions or 0) / 60, 1)
        })

    return LawDashboardStatsResponse(
        total_cases=total_cases or 0,
        total_statutes=total_statutes or 0,
        total_modules=total_modules or 0,
        cases_studied=user_progress or 0,
        ai_briefs_generated=user_briefs or 0,
        study_streak_days=study_streak,
        weekly_progress=weekly_progress
    )


# ============ AI Features ============

@router.post("/ai/brief/{case_id}", response_model=AILegalBriefResponse)
async def generate_case_brief(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generate AI brief for a case"""
    case = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # Check if brief already exists
    existing_brief = db.query(LawAIBrief).filter(
        LawAIBrief.user_id == current_user.id,
        LawAIBrief.case_id == case_id
    ).first()

    if existing_brief:
        return AILegalBriefResponse(
            id=existing_brief.id,
            case_id=case_id,
            case_title=case.title,
            summary=existing_brief.summary,
            key_points=existing_brief.key_points or [],
            legal_principles=existing_brief.legal_principles or [],
            practical_implications=existing_brief.practical_implications or [],
            generated_at=existing_brief.generated_at
        )

    # TODO: Integrate with AI service (OpenAI/Claude) for actual generation
    # For now, return a structured summary from case data
    brief = LawAIBrief(
        user_id=current_user.id,
        case_id=case_id,
        summary=case.summary or f"Summary of {case.title}",
        key_points=case.issues or ["Key point 1", "Key point 2"],
        legal_principles=["Principle derived from holding"],
        practical_implications=["Practical implication"]
    )
    db.add(brief)

    # Update user progress
    update_user_ai_briefs(db, current_user.id, case.specialization_id)

    db.commit()
    db.refresh(brief)

    return AILegalBriefResponse(
        id=brief.id,
        case_id=case_id,
        case_title=case.title,
        summary=brief.summary,
        key_points=brief.key_points or [],
        legal_principles=brief.legal_principles or [],
        practical_implications=brief.practical_implications or [],
        generated_at=brief.generated_at
    )


@router.post("/ai/simplify", response_model=SimplifyTextResponse)
async def simplify_legal_text(
    request: SimplifyTextRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Simplify legal text and identify terms"""
    # TODO: Integrate with AI service
    return SimplifyTextResponse(
        simplified=request.text,  # Placeholder
        terms=[]
    )


@router.post("/ai/similar-precedents/{case_id}", response_model=SimilarPrecedentsResponse)
async def find_similar_precedents(
    case_id: int,
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Find similar precedents using vector similarity"""
    case = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    # TODO: Use vector DB for actual similarity search
    # For now, return cases from same specialization
    similar = db.query(LawCase).filter(
        LawCase.specialization_id == case.specialization_id,
        LawCase.id != case_id,
        LawCase.is_active == True
    ).limit(limit).all()

    return SimilarPrecedentsResponse(
        precedents=[LawCaseListItem(
            id=c.id,
            title=c.title,
            citation=c.citation,
            year=c.year,
            court=c.court,
            jurisdiction=c.jurisdiction,
            summary=c.summary,
            specialization_id=c.specialization_id,
            tags=c.tags or [],
            is_landmark=c.is_landmark
        ) for c in similar],
        similarity_scores=[0.8] * len(similar)  # Placeholder
    )


@router.post("/ai/explain", response_model=ExplainConceptResponse)
async def explain_legal_concept(
    request: ExplainConceptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Explain a legal concept"""
    # TODO: Integrate with AI service
    return ExplainConceptResponse(
        explanation=f"Explanation of {request.concept}",
        examples=["Example 1", "Example 2"],
        related_concepts=["Related concept 1"]
    )


@router.post("/ai/compare-cases", response_model=CompareCasesResponse)
async def compare_cases(
    request: CompareCasesRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Compare multiple cases"""
    cases = db.query(LawCase).filter(LawCase.id.in_(request.case_ids)).all()
    if len(cases) < 2:
        raise HTTPException(status_code=400, detail="At least 2 cases required for comparison")

    # TODO: Integrate with AI service
    return CompareCasesResponse(
        comparison={
            "similarities": ["Both cases deal with similar legal issues"],
            "differences": ["Different courts, different years"],
            "analysis": "Comparative analysis placeholder"
        }
    )


# ============ Search ============

@router.get("/search", response_model=LawSearchResponse)
async def search_law_content(
    query: str = Query(..., min_length=2),
    types: Optional[str] = None,  # Comma-separated: case,statute,topic,module
    specialization: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Search across law content"""
    results = []
    search_term = f"%{query}%"
    type_list = types.split(',') if types else ['case', 'statute', 'topic', 'module']

    spec_id = None
    if specialization:
        spec = db.query(LawSpecialization).filter(
            or_(LawSpecialization.slug == specialization,
                LawSpecialization.id == int(specialization) if specialization.isdigit() else False)
        ).first()
        if spec:
            spec_id = spec.id

    # Search cases
    if 'case' in type_list:
        case_query = db.query(LawCase).filter(
            or_(LawCase.title.ilike(search_term), LawCase.summary.ilike(search_term)),
            LawCase.is_active == True
        )
        if spec_id:
            case_query = case_query.filter(LawCase.specialization_id == spec_id)
        for case in case_query.limit(limit // len(type_list)).all():
            results.append(LawSearchResult(
                type='case',
                id=case.id,
                title=case.title,
                excerpt=case.summary[:200] if case.summary else '',
                relevance_score=0.9,
                specialization_id=case.specialization_id
            ))

    # Search statutes
    if 'statute' in type_list:
        statute_query = db.query(LawStatute).filter(
            or_(LawStatute.title.ilike(search_term), LawStatute.short_title.ilike(search_term)),
            LawStatute.is_active == True
        )
        if spec_id:
            statute_query = statute_query.filter(LawStatute.specialization_id == spec_id)
        for statute in statute_query.limit(limit // len(type_list)).all():
            results.append(LawSearchResult(
                type='statute',
                id=statute.id,
                title=statute.title,
                excerpt=statute.description[:200] if statute.description else '',
                relevance_score=0.85,
                specialization_id=statute.specialization_id
            ))

    # Search topics
    if 'topic' in type_list:
        topic_query = db.query(LawTopic).filter(
            or_(LawTopic.title.ilike(search_term), LawTopic.description.ilike(search_term)),
            LawTopic.is_active == True
        )
        for topic in topic_query.limit(limit // len(type_list)).all():
            module = db.query(LawModule).filter(LawModule.id == topic.module_id).first()
            results.append(LawSearchResult(
                type='topic',
                id=topic.id,
                title=topic.title,
                excerpt=topic.description[:200] if topic.description else '',
                relevance_score=0.8,
                specialization_id=module.specialization_id if module else 0
            ))

    # Search modules
    if 'module' in type_list:
        module_query = db.query(LawModule).filter(
            or_(LawModule.title.ilike(search_term), LawModule.description.ilike(search_term)),
            LawModule.is_active == True
        )
        if spec_id:
            module_query = module_query.filter(LawModule.specialization_id == spec_id)
        for module in module_query.limit(limit // len(type_list)).all():
            results.append(LawSearchResult(
                type='module',
                id=module.id,
                title=module.title,
                excerpt=module.description[:200] if module.description else '',
                relevance_score=0.75,
                specialization_id=module.specialization_id
            ))

    return LawSearchResponse(results=results[:limit], total=len(results), query=query)


# ============ Bookmarks ============

@router.get("/bookmarks", response_model=LawBookmarksListResponse)
async def get_bookmarks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's bookmarks"""
    bookmarks = db.query(LawBookmark).filter(
        LawBookmark.user_id == current_user.id
    ).order_by(LawBookmark.created_at.desc()).all()

    return LawBookmarksListResponse(bookmarks=[
        LawBookmarkResponse(
            id=b.id,
            type=b.item_type,
            item_id=b.item_id,
            title=b.title,
            created_at=b.created_at
        ) for b in bookmarks
    ])


@router.post("/bookmarks", response_model=SuccessWithIdResponse)
async def add_bookmark(
    bookmark: LawBookmarkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add a bookmark"""
    # Get title based on type
    title = ""
    if bookmark.item_type == 'case':
        item = db.query(LawCase).filter(LawCase.id == bookmark.item_id).first()
        title = item.title if item else ""
    elif bookmark.item_type == 'statute':
        item = db.query(LawStatute).filter(LawStatute.id == bookmark.item_id).first()
        title = item.title if item else ""
    elif bookmark.item_type == 'topic':
        item = db.query(LawTopic).filter(LawTopic.id == bookmark.item_id).first()
        title = item.title if item else ""

    # Check if already bookmarked
    existing = db.query(LawBookmark).filter(
        LawBookmark.user_id == current_user.id,
        LawBookmark.item_type == bookmark.item_type,
        LawBookmark.item_id == bookmark.item_id
    ).first()

    if existing:
        return SuccessWithIdResponse(success=True, bookmark_id=str(existing.id))

    new_bookmark = LawBookmark(
        user_id=current_user.id,
        item_type=bookmark.item_type,
        item_id=bookmark.item_id,
        title=title
    )
    db.add(new_bookmark)
    db.commit()
    db.refresh(new_bookmark)

    return SuccessWithIdResponse(success=True, bookmark_id=str(new_bookmark.id))


@router.delete("/bookmarks/{bookmark_id}", response_model=SuccessResponse)
async def remove_bookmark(
    bookmark_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Remove a bookmark"""
    bookmark = db.query(LawBookmark).filter(
        LawBookmark.id == bookmark_id,
        LawBookmark.user_id == current_user.id
    ).first()

    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")

    db.delete(bookmark)
    db.commit()

    return SuccessResponse(success=True)


# ============ Notes ============

@router.get("/cases/{case_id}/notes", response_model=LawCaseNotesListResponse)
async def get_case_notes(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get user's notes for a case"""
    notes = db.query(LawCaseNote).filter(
        LawCaseNote.case_id == case_id,
        LawCaseNote.user_id == current_user.id
    ).order_by(LawCaseNote.created_at.desc()).all()

    return LawCaseNotesListResponse(notes=[
        LawCaseNoteResponse(
            id=n.id,
            content=n.content,
            created_at=n.created_at,
            updated_at=n.updated_at
        ) for n in notes
    ])


@router.post("/cases/{case_id}/notes", response_model=SuccessWithIdResponse)
async def add_case_note(
    case_id: int,
    note: LawCaseNoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add a note to a case"""
    case = db.query(LawCase).filter(LawCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    new_note = LawCaseNote(
        user_id=current_user.id,
        case_id=case_id,
        content=note.content
    )
    db.add(new_note)
    db.commit()
    db.refresh(new_note)

    return SuccessWithIdResponse(success=True, note_id=str(new_note.id))


@router.patch("/cases/{case_id}/notes/{note_id}", response_model=SuccessResponse)
async def update_case_note(
    case_id: int,
    note_id: int,
    note: LawCaseNoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update a note"""
    existing_note = db.query(LawCaseNote).filter(
        LawCaseNote.id == note_id,
        LawCaseNote.case_id == case_id,
        LawCaseNote.user_id == current_user.id
    ).first()

    if not existing_note:
        raise HTTPException(status_code=404, detail="Note not found")

    existing_note.content = note.content
    existing_note.updated_at = datetime.utcnow()
    db.commit()

    return SuccessResponse(success=True)


@router.delete("/cases/{case_id}/notes/{note_id}", response_model=SuccessResponse)
async def delete_case_note(
    case_id: int,
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a note"""
    note = db.query(LawCaseNote).filter(
        LawCaseNote.id == note_id,
        LawCaseNote.case_id == case_id,
        LawCaseNote.user_id == current_user.id
    ).first()

    if not note:
        raise HTTPException(status_code=404, detail="Note not found")

    db.delete(note)
    db.commit()

    return SuccessResponse(success=True)


# ============ Study Sessions ============

@router.post("/study-sessions/start", response_model=StartStudySessionResponse)
async def start_study_session(
    request: StartStudySessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Start a study session"""
    module = db.query(LawModule).filter(LawModule.id == request.module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    session = LawStudySession(
        user_id=current_user.id,
        module_id=request.module_id
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return StartStudySessionResponse(
        session_id=session.id,
        started_at=session.started_at
    )


@router.post("/study-sessions/{session_id}/end", response_model=EndStudySessionResponse)
async def end_study_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """End a study session"""
    session = db.query(LawStudySession).filter(
        LawStudySession.id == session_id,
        LawStudySession.user_id == current_user.id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.ended_at = datetime.utcnow()
    duration = int((session.ended_at - session.started_at).total_seconds() / 60)
    session.duration_minutes = duration
    session.progress_earned = min(duration / 30 * 10, 100)  # 10% progress per 30 mins, max 100%

    # Update user progress time
    module = db.query(LawModule).filter(LawModule.id == session.module_id).first()
    if module:
        progress = db.query(LawUserProgress).filter(
            LawUserProgress.user_id == current_user.id,
            LawUserProgress.specialization_id == module.specialization_id
        ).first()

        if progress:
            progress.time_spent_minutes += duration
            progress.last_activity = datetime.utcnow()
        else:
            progress = LawUserProgress(
                user_id=current_user.id,
                specialization_id=module.specialization_id,
                time_spent_minutes=duration
            )
            db.add(progress)

    db.commit()

    return EndStudySessionResponse(
        success=True,
        duration_minutes=duration,
        progress_earned=session.progress_earned
    )


# ============ Jurisdictions ============

@router.get("/jurisdictions", response_model=LawJurisdictionsListResponse)
async def get_jurisdictions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get available jurisdictions"""
    jurisdictions = db.query(LawJurisdiction).filter(
        LawJurisdiction.is_active == True
    ).all()

    return LawJurisdictionsListResponse(jurisdictions=[
        LawJurisdictionResponse(
            code=j.code,
            name=j.name,
            country=j.country
        ) for j in jurisdictions
    ])


# ============ Helper Functions ============

def calculate_specialization_progress(db: Session, user_id: int, specialization_id: int) -> float:
    """Calculate overall progress for a specialization"""
    modules = db.query(LawModule).filter(
        LawModule.specialization_id == specialization_id,
        LawModule.is_active == True
    ).all()

    if not modules:
        return 0

    total_progress = sum(calculate_module_progress(db, user_id, m.id) for m in modules)
    return round(total_progress / len(modules), 1)


def calculate_module_progress(db: Session, user_id: int, module_id: int) -> float:
    """Calculate progress for a module"""
    topics = db.query(LawTopic).filter(
        LawTopic.module_id == module_id,
        LawTopic.is_active == True
    ).all()

    if not topics:
        return 0

    completed = db.query(func.count(LawTopicProgress.id)).filter(
        LawTopicProgress.user_id == user_id,
        LawTopicProgress.topic_id.in_([t.id for t in topics]),
        LawTopicProgress.is_completed == True
    ).scalar()

    return round((completed or 0) / len(topics) * 100, 1)


def update_user_progress(db: Session, user_id: int, specialization_id: int):
    """Update user progress record"""
    progress = db.query(LawUserProgress).filter(
        LawUserProgress.user_id == user_id,
        LawUserProgress.specialization_id == specialization_id
    ).first()

    if not progress:
        progress = LawUserProgress(
            user_id=user_id,
            specialization_id=specialization_id
        )
        db.add(progress)

    # Count completed topics and modules
    topics_completed = db.query(func.count(LawTopicProgress.id)).filter(
        LawTopicProgress.user_id == user_id,
        LawTopicProgress.is_completed == True
    ).scalar()

    progress.topics_completed = topics_completed or 0
    progress.last_activity = datetime.utcnow()


def track_case_studied(db: Session, user_id: int, specialization_id: int):
    """Track that user studied a case"""
    progress = db.query(LawUserProgress).filter(
        LawUserProgress.user_id == user_id,
        LawUserProgress.specialization_id == specialization_id
    ).first()

    if not progress:
        progress = LawUserProgress(
            user_id=user_id,
            specialization_id=specialization_id,
            cases_studied=1
        )
        db.add(progress)
    else:
        progress.cases_studied += 1
        progress.last_activity = datetime.utcnow()


def update_user_ai_briefs(db: Session, user_id: int, specialization_id: int):
    """Update AI briefs count"""
    progress = db.query(LawUserProgress).filter(
        LawUserProgress.user_id == user_id,
        LawUserProgress.specialization_id == specialization_id
    ).first()

    if not progress:
        progress = LawUserProgress(
            user_id=user_id,
            specialization_id=specialization_id,
            ai_briefs_generated=1
        )
        db.add(progress)
    else:
        progress.ai_briefs_generated += 1
        progress.last_activity = datetime.utcnow()


def calculate_study_streak(db: Session, user_id: int) -> int:
    """Calculate consecutive days of study"""
    streak = 0
    current_date = datetime.utcnow().date()

    for i in range(365):  # Check up to a year
        check_date = current_date - timedelta(days=i)
        session = db.query(LawStudySession).filter(
            LawStudySession.user_id == user_id,
            func.date(LawStudySession.started_at) == check_date
        ).first()

        if session:
            streak += 1
        elif i > 0:  # Allow missing today
            break

    return streak
