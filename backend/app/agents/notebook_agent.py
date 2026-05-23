"""
Notebook Agent - Handles auto-saving and organization of content
"""
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ..models.notebook import Notebook, NotebookEntry, AIAutoSave

class NotebookAgent:
    """
    Agent responsible for:
    - Auto-saving important AI explanations
    - Organizing content into appropriate notebooks
    - Extracting key points from content
    - Managing user's personal knowledge base
    """

    def __init__(self, user_id: int, db: Session):
        self.user_id = user_id
        self.db = db

    async def should_auto_save(
        self,
        content: str,
        content_type: str
    ) -> bool:
        """
        Determine if content should be auto-saved.
        Criteria:
        - New concept explanations
        - Problem solutions with steps
        - Diagram explanations
        - Important summaries
        """
        auto_save_types = ["explanation", "solution", "diagram", "summary"]
        if content_type in auto_save_types:
            # Check content quality/length
            if len(content) > 200:
                return True
        return False

    async def auto_save(
        self,
        content: str,
        content_type: str,
        title: str,
        topic_id: Optional[int] = None,
        key_points: Optional[List[str]] = None
    ) -> int:
        """
        Auto-save content to the pending saves table.
        User can later organize into notebooks.
        """
        auto_save = AIAutoSave(
            user_id=self.user_id,
            content_type=content_type,
            title=title,
            content=content,
            key_points=key_points or [],
            related_topic_id=topic_id,
            saved_to_notebook=False
        )
        self.db.add(auto_save)
        self.db.commit()
        self.db.refresh(auto_save)
        return auto_save.id

    async def save_to_notebook(
        self,
        notebook_name: str,
        title: str,
        content: str,
        entry_type: str,
        key_points: Optional[List[str]] = None,
        images: Optional[List[str]] = None,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Save content to a specific notebook.
        Creates notebook if it doesn't exist.
        """
        # Find or create notebook
        notebook = self.db.query(Notebook).filter(
            Notebook.user_id == self.user_id,
            Notebook.name == notebook_name
        ).first()

        if not notebook:
            notebook = Notebook(
                name=notebook_name,
                user_id=self.user_id,
                category=self._infer_category(notebook_name)
            )
            self.db.add(notebook)
            self.db.commit()
            self.db.refresh(notebook)

        # Create entry
        entry = NotebookEntry(
            title=title,
            content=content,
            entry_type=entry_type,
            key_points=key_points or [],
            images=images or [],
            source_type="ai_generated",
            metadata=metadata or {},
            notebook_id=notebook.id
        )
        self.db.add(entry)
        self.db.commit()

        return {
            "notebook_id": notebook.id,
            "entry_id": entry.id,
            "notebook_name": notebook.name
        }

    async def extract_key_points(self, content: str) -> List[str]:
        """
        Extract key points from content using AI.
        """
        # TODO: Implement with LLM
        # For now, basic extraction
        lines = content.split('\n')
        key_points = []

        for line in lines:
            line = line.strip()
            if line.startswith(('-', '*', '•', '1.', '2.', '3.')):
                key_points.append(line.lstrip('-*•0123456789. '))

        return key_points[:10]  # Limit to 10 key points

    async def organize_content(
        self,
        content: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Automatically organize content with:
        - Title generation
        - Key points extraction
        - Category inference
        - Related topic linking
        """
        title = await self._generate_title(content)
        key_points = await self.extract_key_points(content)
        category = self._infer_category_from_content(content)

        return {
            "title": title,
            "key_points": key_points,
            "category": category,
            "suggested_notebook": self._suggest_notebook(context)
        }

    async def _generate_title(self, content: str) -> str:
        """Generate a title for the content."""
        # TODO: Implement with LLM
        # Basic: Use first sentence or first 50 chars
        first_line = content.split('\n')[0][:50]
        return first_line.strip() + "..." if len(first_line) >= 50 else first_line

    def _infer_category(self, notebook_name: str) -> str:
        """Infer notebook category from name."""
        name_lower = notebook_name.lower()

        subjects = ["maths", "physics", "chemistry", "biology", "history", "geography", "english"]
        for subject in subjects:
            if subject in name_lower:
                return "subject"

        exams = ["jee", "neet", "upsc", "ssc", "banking"]
        for exam in exams:
            if exam in name_lower:
                return "exam"

        if "revision" in name_lower:
            return "revision"

        return "custom"

    def _infer_category_from_content(self, content: str) -> str:
        """Infer category from content text."""
        # TODO: Implement with NLP/classification
        return "general"

    def _suggest_notebook(self, context: Dict[str, Any]) -> str:
        """Suggest appropriate notebook based on context."""
        if "subject" in context:
            return f"{context['subject']} Notes"
        if "exam" in context:
            return f"{context['exam']} Preparation"
        if "topic" in context:
            return f"{context['topic']} Revision"
        return "General Notes"
