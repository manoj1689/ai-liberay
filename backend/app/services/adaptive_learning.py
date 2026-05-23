"""
Adaptive Learning Service - Personalized Learning & Spaced Repetition
"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from ..models.achievement import LearningProgress, LearningAnalytics, RevisionSchedule

class AdaptiveLearningService:
    """
    Service for adaptive learning features.
    Tracks progress, identifies weak areas, and schedules revisions.
    """

    def __init__(self):
        # SM-2 Algorithm parameters
        self.initial_ease_factor = 2.5
        self.min_ease_factor = 1.3

    async def track_exercise_attempt(
        self,
        db: Session,
        user_id: int,
        topic_id: int,
        is_correct: bool,
        time_spent: int,
        difficulty: str
    ) -> None:
        """
        Track user's exercise attempt and update analytics.
        """
        # Get or create analytics record
        analytics = db.query(LearningAnalytics).filter(
            LearningAnalytics.user_id == user_id,
            LearningAnalytics.topic_id == topic_id
        ).first()

        if not analytics:
            analytics = LearningAnalytics(
                user_id=user_id,
                topic_id=topic_id,
                total_questions_attempted=0,
                correct_answers=0,
                weak_areas=[],
                strong_areas=[]
            )
            db.add(analytics)

        # Update stats
        analytics.total_questions_attempted += 1
        if is_correct:
            analytics.correct_answers += 1
        analytics.last_updated = datetime.utcnow()

        db.commit()

        # Update spaced repetition schedule
        await self._update_revision_schedule(db, user_id, topic_id, is_correct)

    async def get_recommendations(
        self,
        db: Session,
        user_id: int
    ) -> Dict[str, Any]:
        """
        Get personalized learning recommendations.
        """
        # Get user's analytics
        analytics = db.query(LearningAnalytics).filter(
            LearningAnalytics.user_id == user_id
        ).all()

        weak_topics = []
        strong_topics = []

        for a in analytics:
            if a.total_questions_attempted > 0:
                accuracy = a.correct_answers / a.total_questions_attempted
                if accuracy < 0.6:
                    weak_topics.append(a.topic_id)
                elif accuracy > 0.8:
                    strong_topics.append(a.topic_id)

        # Get topics due for revision
        due_revisions = db.query(RevisionSchedule).filter(
            RevisionSchedule.user_id == user_id,
            RevisionSchedule.next_revision_date <= datetime.utcnow()
        ).all()

        return {
            "weak_areas": weak_topics,
            "strong_areas": strong_topics,
            "due_for_revision": [r.topic_id for r in due_revisions],
            "recommended_next": await self._get_next_topics(db, user_id, weak_topics),
            "suggested_difficulty": self._calculate_suggested_difficulty(analytics)
        }

    async def _update_revision_schedule(
        self,
        db: Session,
        user_id: int,
        topic_id: int,
        is_correct: bool
    ) -> None:
        """
        Update spaced repetition schedule using SM-2 algorithm.
        """
        schedule = db.query(RevisionSchedule).filter(
            RevisionSchedule.user_id == user_id,
            RevisionSchedule.topic_id == topic_id
        ).first()

        if not schedule:
            schedule = RevisionSchedule(
                user_id=user_id,
                topic_id=topic_id,
                ease_factor=self.initial_ease_factor,
                interval_days=1,
                revision_count=0
            )
            db.add(schedule)

        # SM-2 Algorithm
        if is_correct:
            schedule.revision_count += 1
            if schedule.revision_count == 1:
                schedule.interval_days = 1
            elif schedule.revision_count == 2:
                schedule.interval_days = 6
            else:
                schedule.interval_days = int(schedule.interval_days * schedule.ease_factor)

            # Increase ease factor for correct answers
            schedule.ease_factor = min(schedule.ease_factor + 0.1, 2.5)
        else:
            # Reset on incorrect
            schedule.revision_count = 0
            schedule.interval_days = 1
            # Decrease ease factor
            schedule.ease_factor = max(schedule.ease_factor - 0.2, self.min_ease_factor)

        schedule.next_revision_date = datetime.utcnow() + timedelta(days=schedule.interval_days)
        db.commit()

    async def _get_next_topics(
        self,
        db: Session,
        user_id: int,
        weak_topics: List[int]
    ) -> List[int]:
        """
        Get recommended next topics based on curriculum and weak areas.
        """
        # TODO: Implement topic recommendation logic
        # Consider: curriculum order, prerequisites, weak areas priority
        return []

    def _calculate_suggested_difficulty(
        self,
        analytics: List[LearningAnalytics]
    ) -> str:
        """
        Calculate suggested difficulty level based on performance.
        """
        if not analytics:
            return "medium"

        total_correct = sum(a.correct_answers for a in analytics)
        total_attempted = sum(a.total_questions_attempted for a in analytics)

        if total_attempted == 0:
            return "easy"

        accuracy = total_correct / total_attempted

        if accuracy < 0.5:
            return "easy"
        elif accuracy < 0.75:
            return "medium"
        else:
            return "hard"

    async def adjust_explanation_depth(
        self,
        user_id: int,
        topic_id: int,
        db: Session
    ) -> str:
        """
        Adjust explanation depth based on user's understanding.
        """
        analytics = db.query(LearningAnalytics).filter(
            LearningAnalytics.user_id == user_id,
            LearningAnalytics.topic_id == topic_id
        ).first()

        if not analytics or analytics.total_questions_attempted < 3:
            return "detailed"  # Default to detailed for new topics

        accuracy = analytics.correct_answers / analytics.total_questions_attempted

        if accuracy < 0.5:
            return "simple"  # Need more basic explanation
        elif accuracy < 0.8:
            return "detailed"
        else:
            return "advanced"  # Ready for advanced content

adaptive_learning_service = AdaptiveLearningService()
