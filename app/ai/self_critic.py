import re
from typing import Dict, List, Tuple, Optional

from app.ai.reasoning_validator import get_validator


class SelfCritic:
    """Performs self-critique on AI responses to improve quality."""
    
    def __init__(self):
        self.validator = get_validator()
        self.max_critiques = 2  # Limit to prevent infinite loops
    
    def critique_response(
        self, 
        original_response: str, 
        user_prompt: str, 
        context: Dict = None
    ) -> Tuple[Optional[str], Dict]:
        """
        Perform self-critique on a response.
        
        Returns:
            Tuple of (critiqued_response, critique_info)
        """
        context = context or {}
        
        # First, validate the original response
        validation_result = self.validator.validate_response(original_response, context)
        
        if validation_result["valid"]:
            return original_response, {
                "critiqued": False,
                "reason": "Response passed validation",
                "issues": [],
                "suggestions": []
            }
        
        # If there are issues, perform critique
        issues = validation_result["issues"]
        suggestions = self.validator.get_suggestions(issues)
        
        # Generate critique prompt
        critique_prompt = self._build_critique_prompt(
            original_response, user_prompt, issues, suggestions
        )
        
        # For now, we'll return a modified response with warnings
        # In a full implementation, this would call the AI model again
        critiqued_response = self._apply_critique(
            original_response, issues, suggestions
        )
        
        return critiqued_response, {
            "critiqued": True,
            "reason": f"Response had {len(issues)} issues",
            "issues": issues,
            "suggestions": suggestions,
            "severity": validation_result["severity"]
        }
    
    def _build_critique_prompt(
        self, 
        response: str, 
        prompt: str, 
        issues: List[Dict], 
        suggestions: List[str]
    ) -> str:
        """Build a critique prompt for the AI model."""
        
        issue_descriptions = "\n".join([f"- {issue['description']}" for issue in issues])
        suggestion_descriptions = "\n".join([f"- {suggestion}" for suggestion in suggestions])
        
        critique_prompt = f"""
Review your previous answer critically. Identify up to 3 mistakes and produce a corrected answer.

Original user prompt: {prompt}

Your previous answer: {response}

Issues found:
{issue_descriptions}

Suggested fixes:
{suggestion_descriptions}

Please provide a corrected answer that addresses these issues. If you cannot verify certain claims, clearly state that they are estimates or unverified.
"""
        
        return critique_prompt
    
    def _apply_critique(
        self, 
        response: str, 
        issues: List[Dict], 
        suggestions: List[str]
    ) -> str:
        """Apply critique to improve the response."""
        
        improved_response = response
        
        # Add warnings for unverifiable statistics
        statistic_issues = [issue for issue in issues if issue["type"] == "unverifiable_statistic"]
        if statistic_issues:
            warning = "\n\n⚠️ **Note**: I could not verify the statistics mentioned above locally. Please verify these claims from reliable sources."
            improved_response += warning
        
        # Add hallucination warnings
        hallucination_issues = [issue for issue in issues if issue["type"] == "hallucination"]
        if hallucination_issues:
            warning = "\n\n⚠️ **Note**: Some information in this response may be inaccurate or unverified. Please double-check any mentioned code, libraries, or results."
            improved_response += warning
        
        # Add contradiction warnings
        contradiction_issues = [issue for issue in issues if issue["type"] == "contradiction"]
        if contradiction_issues:
            warning = "\n\n⚠️ **Note**: This response may contain contradictory information. Please review carefully for logical consistency."
            improved_response += warning
        
        # Add constraint violation warnings
        constraint_issues = [issue for issue in issues if issue["type"] == "constraint_violation"]
        if constraint_issues:
            warning = "\n\n⚠️ **Note**: This response may not respect all specified constraints. Please review for compliance."
            improved_response += warning
        
        return improved_response
    
    def should_retry(self, critique_info: Dict) -> bool:
        """Determine if we should retry with another critique."""
        if not critique_info.get("critiqued", False):
            return False
        
        severity = critique_info.get("severity", "low")
        if severity == "high":
            return True
        elif severity == "medium" and len(critique_info.get("issues", [])) > 2:
            return True
        
        return False
    
    def get_final_response(
        self, 
        response: str, 
        prompt: str, 
        context: Dict = None,
        max_attempts: int = 2
    ) -> Tuple[str, Dict]:
        """
        Get the final response after self-critique.
        
        Returns:
            Tuple of (final_response, critique_summary)
        """
        current_response = response
        current_context = context or {}
        
        critique_history = []
        attempt = 1
        
        while attempt <= max_attempts:
            critiqued_response, critique_info = self.critique_response(
                current_response, prompt, current_context
            )
            
            critique_history.append({
                "attempt": attempt,
                "critiqued": critique_info["critiqued"],
                "issues_count": len(critique_info["issues"]),
                "severity": critique_info["severity"]
            })
            
            if not self.should_retry(critique_info):
                break
            
            current_response = critiqued_response
            attempt += 1
        
        return current_response, {
            "final_attempt": attempt,
            "critique_history": critique_history,
            "total_issues_found": sum(len(info["issues"]) for info in critique_history),
            "final_severity": critique_history[-1]["severity"] if critique_history else "none"
        }


# Global self-critic instance
_critic = None


def get_self_critic() -> SelfCritic:
    """Get global self-critic instance."""
    global _critic
    if _critic is None:
        _critic = SelfCritic()
    return _critic