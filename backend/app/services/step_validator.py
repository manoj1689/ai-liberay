"""
Step Validation Engine - Mathematical Problem Verification
"""
from typing import List, Dict, Any, Optional
import re

class StepValidator:
    """
    Service for validating mathematical solutions step by step.
    Ensures correctness and provides feedback.
    """

    def __init__(self):
        pass

    async def validate_solution(
        self,
        problem: str,
        solution_steps: List[str],
        expected_answer: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate a complete solution with all steps.
        """
        validation_results = []

        for i, step in enumerate(solution_steps):
            step_result = await self._validate_step(
                step,
                solution_steps[:i] if i > 0 else None,
                problem
            )
            validation_results.append(step_result)

        # Check final answer
        final_valid = True
        if expected_answer and solution_steps:
            final_valid = await self._check_final_answer(
                solution_steps[-1],
                expected_answer
            )

        return {
            "is_valid": all(r["valid"] for r in validation_results) and final_valid,
            "step_results": validation_results,
            "final_answer_correct": final_valid,
            "errors": [r["error"] for r in validation_results if not r["valid"]],
            "suggestions": self._generate_suggestions(validation_results)
        }

    async def _validate_step(
        self,
        current_step: str,
        previous_steps: Optional[List[str]],
        problem: str
    ) -> Dict[str, Any]:
        """
        Validate a single step in the solution.
        """
        # TODO: Implement actual mathematical validation
        # This would involve:
        # 1. Parsing the mathematical expression
        # 2. Checking logical consistency with previous steps
        # 3. Verifying algebraic/arithmetic operations

        return {
            "step": current_step,
            "valid": True,
            "error": None,
            "suggestion": None
        }

    async def _check_final_answer(
        self,
        solution_answer: str,
        expected_answer: str
    ) -> bool:
        """
        Check if the final answer matches expected.
        """
        # Normalize and compare
        # TODO: Handle different formats (fractions, decimals, expressions)
        return self._normalize_answer(solution_answer) == self._normalize_answer(expected_answer)

    def _normalize_answer(self, answer: str) -> str:
        """Normalize answer for comparison."""
        # Remove whitespace, convert to standard form
        normalized = re.sub(r'\s+', '', answer.lower())
        return normalized

    def _generate_suggestions(
        self,
        validation_results: List[Dict]
    ) -> List[str]:
        """Generate improvement suggestions based on validation."""
        suggestions = []

        for result in validation_results:
            if not result["valid"] and result["suggestion"]:
                suggestions.append(result["suggestion"])

        return suggestions

    async def verify_diagram(
        self,
        diagram_description: str,
        expected_elements: List[str]
    ) -> Dict[str, Any]:
        """
        Verify user's diagram description against expected elements.
        """
        found_elements = []
        missing_elements = []

        description_lower = diagram_description.lower()

        for element in expected_elements:
            if element.lower() in description_lower:
                found_elements.append(element)
            else:
                missing_elements.append(element)

        return {
            "is_complete": len(missing_elements) == 0,
            "found_elements": found_elements,
            "missing_elements": missing_elements,
            "coverage_percentage": len(found_elements) / len(expected_elements) * 100 if expected_elements else 100
        }

    async def partial_credit_evaluation(
        self,
        problem: str,
        user_answer: str,
        rubric: Dict[str, int]
    ) -> Dict[str, Any]:
        """
        Evaluate answer for partial credit based on rubric.
        """
        earned_points = 0
        max_points = sum(rubric.values())
        breakdown = {}

        user_answer_lower = user_answer.lower()

        for criterion, points in rubric.items():
            # TODO: Implement smarter matching with NLP
            if criterion.lower() in user_answer_lower:
                earned_points += points
                breakdown[criterion] = {"earned": points, "max": points}
            else:
                breakdown[criterion] = {"earned": 0, "max": points}

        return {
            "total_earned": earned_points,
            "total_possible": max_points,
            "percentage": (earned_points / max_points * 100) if max_points > 0 else 0,
            "breakdown": breakdown,
            "missing_elements": [k for k, v in breakdown.items() if v["earned"] == 0]
        }

step_validator = StepValidator()
