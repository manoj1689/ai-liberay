"""
Tutor Agent - Main Teaching Agent with MCP Protocol
"""
from typing import List, Dict, Any, Optional
from ..services.ai_service import ai_service
from ..services.vector_service import vector_service
from ..services.mcp_service import mcp_service

class TutorAgent:
    """
    Agentic AI tutor that can:
    - Teach topics at different levels
    - Solve problems step by step
    - Remember conversation context
    - Auto-save important content
    - Adapt to user's learning style
    """

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.conversation_history: List[Dict] = []
        self.current_topic_id: Optional[int] = None
        self.teaching_mode: str = "student"

    async def process_message(
        self,
        message: str,
        context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Process user message and generate appropriate response.
        Uses RAG for context-aware answers.
        """
        # Add to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": message
        })

        # Get relevant context using RAG
        rag_context = await vector_service.rag_retrieve(
            query=message,
            context_type="all",
            top_k=5
        )

        # Process with MCP service
        response = await mcp_service.process_user_request(
            user_message=message,
            conversation_history=self.conversation_history,
            user_context={
                "user_id": self.user_id,
                "teaching_mode": self.teaching_mode,
                "current_topic": self.current_topic_id,
                "rag_context": rag_context
            }
        )

        # Add response to history
        self.conversation_history.append({
            "role": "assistant",
            "content": response["response"]
        })

        return response

    async def teach(
        self,
        topic_id: int,
        level: str = "student"
    ) -> Dict[str, Any]:
        """
        Teach a specific topic at the requested level.
        """
        self.current_topic_id = topic_id
        self.teaching_mode = level

        # Get topic content from RAG
        context = await vector_service.rag_retrieve(
            query=f"topic:{topic_id}",
            context_type="topic",
            top_k=3
        )

        # Generate teaching content
        explanation = await ai_service.explain_topic(
            topic_content=context[0]["text"] if context else "",
            teaching_mode=level,
            include_examples=True
        )

        return explanation

    async def solve(
        self,
        problem: str,
        problem_type: str = "subjective"
    ) -> Dict[str, Any]:
        """
        Solve a problem with step-by-step explanation.
        """
        if problem_type == "objective":
            return await ai_service.solve_objective(problem, [])
        elif problem_type == "pictorial":
            return await ai_service.solve_pictorial(problem, "general")
        else:
            return await ai_service.solve_subjective(problem)

    async def check_understanding(
        self,
        topic_id: int,
        num_questions: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Generate questions to check user's understanding.
        """
        # TODO: Generate questions based on topic
        return []

    def set_teaching_mode(self, mode: str) -> None:
        """Set the teaching explanation level."""
        valid_modes = ["child", "student", "exam_aspirant", "professional"]
        if mode in valid_modes:
            self.teaching_mode = mode

    def clear_history(self) -> None:
        """Clear conversation history."""
        self.conversation_history = []
        self.current_topic_id = None
