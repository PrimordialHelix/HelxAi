import re
from functools import lru_cache
from typing import Dict, List, Tuple


class ReasoningValidator:
    """Validates AI responses for logical consistency and factual accuracy."""
    
    def __init__(self):
        # Patterns to detect potential issues
        self.contradiction_patterns = [
            r'\b(but|however|yet|although|nevertheless)\b.*\b(contradict|opposite|different)\b',
            r'\b(on one hand|on the other hand)\b',
            r'\b(sometimes|occasionally)\b.*\b(always|never)\b',
            r'\b(always|never)\b.*\b(sometimes|occasionally)\b'
        ]
        
        self.fact_check_patterns = [
            r'\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?%)\b',  # Percentages
            r'\b(\d{4})\s*-\s*(\d{4})\b',  # Date ranges
            r'\b(\$\d+(?:,\d{3})*(?:\.\d+)?)\b',  # Dollar amounts
            r'\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(?:million|billion|trillion)\b'  # Large numbers
        ]
        
        self.constraint_patterns = [
            r'\b(maximum|minimum|at most|at least|up to)\b',
            r'\b(should not|must not|cannot|impossible)\b',
            r'\b(requires|needs|depends on)\b'
        ]
        
        # Removed hardcoded banned topic patterns - now relies on memory system
    
    def validate_response(self, response: str, context: Dict = None) -> Dict:
        """
        Validate a response for various issues.
        
        Returns:
            Dict with validation results including confidence score
        """
        context = context or {}
        
        issues = []
        
        # Check for contradictions
        contradiction_issues = self._check_contradictions(response)
        issues.extend(contradiction_issues)
        
        # Check for unverifiable statistics
        statistic_issues = self._check_statistics(response)
        issues.extend(statistic_issues)
        
        # Check constraint violations
        constraint_issues = self._check_constraints(response, context)
        issues.extend(constraint_issues)
        
        # Check banned topics
        banned_topic_issues = self._check_banned_topics(response, context)
        issues.extend(banned_topic_issues)
        
        # Check for hallucinations
        hallucination_issues = self._check_hallucinations(response, context)
        issues.extend(hallucination_issues)
        
        # Calculate confidence score
        confidence = self._calculate_confidence(issues)
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "severity": self._calculate_severity(issues),
            "confidence": confidence
        }
    
    def _check_contradictions(self, response: str) -> List[Dict]:
        """Check for logical contradictions in the response using regex patterns."""
        issues = []
        
        # Use defined contradiction patterns instead of manual checks
        for pattern in self.contradiction_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                issues.append({
                    "type": "contradiction",
                    "severity": "medium",
                    "description": "Response contains contradictory statements that need review."
                })
        
        return issues
    
    def _check_statistics(self, response: str) -> List[Dict]:
        """Check for unverifiable statistics and numbers."""
        issues = []
        
        # Research claim patterns that should accompany statistics
        research_patterns = [
            r'\b(studies? show|research indicates?|data show|survey results|analysis shows?)\b',
            r'\b(after \d+ runs|after \d+ iterations|simulation showed)\b',
            r'\b(tests show|experiments show|trials show)\b',
            r'\b(according to|based on|from the data)\b'
        ]
        
        # Check if response contains research claims
        has_research_claim = any(re.search(pattern, response, re.IGNORECASE) for pattern in research_patterns)
        
        # Find all percentage patterns
        percentages = re.findall(r'(\d+(?:,\d{3})*(?:\.\d+)?%)', response)
        for percentage in percentages:
            # Only flag percentages if they appear with research claims
            if has_research_claim:
                issues.append({
                    "type": "unverifiable_statistic",
                    "severity": "medium",
                    "description": f"Unverifiable percentage: {percentage}. I could not verify this claim locally; verify externally."
                })
        
        # Find large numbers
        large_numbers = re.findall(r'\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*(?:million|billion|trillion)\b', response, re.IGNORECASE)
        for number in large_numbers:
            # Only flag large numbers if they appear with research claims
            if has_research_claim:
                issues.append({
                    "type": "unverifiable_statistic",
                    "severity": "medium",
                    "description": f"Unverifiable large number: {number}. I could not verify this claim locally; verify externally."
                })
        
        return issues
    
    def _check_constraints(self, response: str, context: Dict) -> List[Dict]:
        """Check for constraint violations."""
        issues = []
        
        # Check time constraints
        if context.get("max_hours_per_day"):
            max_hours = context["max_hours_per_day"]
            hours_mentioned = re.findall(r'\b(\d+)\s*(?:hours?|hrs?)\b', response, re.IGNORECASE)
            for hours in hours_mentioned:
                if int(hours) > max_hours:
                    issues.append({
                        "type": "constraint_violation",
                        "severity": "high",
                        "description": f"Response suggests {hours} hours, but maximum allowed is {max_hours} hours per day."
                    })
        
        # Check for banned activities
        if context.get("banned_topics"):
            banned_topics = context["banned_topics"]
            for topic in banned_topics:
                if topic.lower() in response.lower():
                    issues.append({
                        "type": "banned_topic",
                        "severity": "high",
                        "description": f"Response mentions banned topic: {topic}"
                    })
        
        return issues
    
    def _check_banned_topics(self, response: str, context: Dict) -> List[Dict]:
        """Check for banned topics in multiple languages."""
        issues = []
        
        # Check global banned topics from memory
        banned_topics = context.get("global_banned_topics", [])
        for topic_config in banned_topics:
            if not topic_config.get("active", True):
                continue
                
            patterns = topic_config.get("patterns", [])
            for pattern in patterns:
                if re.search(pattern, response, re.IGNORECASE):
                    issues.append({
                        "type": "banned_topic",
                        "severity": "high",
                        "description": f"Response contains banned topic pattern: {pattern}"
                    })
        
        return issues
    
    def _check_hallucinations(self, response: str, context: Dict) -> List[Dict]:
        """Check for potential hallucinations."""
        issues = []
        
        # Check for invented code or libraries
        code_patterns = [
            r'\b(import|from)\s+([a-z_][a-z0-9_]*_lib|fake_|test_lib|dummy_)\b',
            r'\b(library|package)\s+([a-z_][a-z0-9_]*_lib|fake_|test_lib|dummy_)\b'
        ]
        
        for pattern in code_patterns:
            matches = re.findall(pattern, response, re.IGNORECASE)
            if matches:
                issues.append({
                    "type": "hallucination",
                    "severity": "medium",
                    "description": "Response may contain invented libraries or code."
                })
        
        # Check for fake research papers and studies
        research_patterns = [
            r'\b(study from|research from|paper from|journal of)\s+[A-Z][a-z]+',
            r'\b(published in|appeared in)\s+[A-Z][a-z]+',
            r'\b(according to [A-Z][a-z]+|based on [A-Z][a-z]+)',
            r'\b(fake study|fake research|fake paper)\b'
        ]
        
        for pattern in research_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                issues.append({
                    "type": "hallucination",
                    "severity": "medium",
                    "description": "Response may contain references to non-existent research or studies."
                })
        
        # Check for fake APIs
        api_patterns = [
            r'\b(fake api|fake endpoint|test api|dummy api)\b',
            r'\b(api endpoint|api call)\s+[a-z_]+_api\b'
        ]
        
        for pattern in api_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                issues.append({
                    "type": "hallucination",
                    "severity": "medium",
                    "description": "Response may contain references to non-existent APIs."
                })
        
        # Check for simulation claims without execution
        simulation_patterns = [
            r'\b(after \d+ runs|after \d+ iterations|simulation showed)\b',
            r'\b(run \d+ times|executed \d+ times)\b',
            r'\b(simulation results|test results)\b'
        ]
        
        for pattern in simulation_patterns:
            if re.search(pattern, response, re.IGNORECASE):
                issues.append({
                    "type": "hallucination",
                    "severity": "medium",
                    "description": "Response claims simulation results without actual execution."
                })
        
        return issues
    
    def _calculate_severity(self, issues: List[Dict]) -> str:
        """Calculate overall severity level."""
        if not issues:
            return "none"
        
        severities = [issue["severity"] for issue in issues]
        if "high" in severities:
            return "high"
        elif "medium" in severities:
            return "medium"
        else:
            return "low"
    
    def _calculate_confidence(self, issues: List[Dict]) -> float:
        """Calculate confidence score based on number and severity of issues."""
        if not issues:
            return 1.0
        
        # Base confidence starts at 1.0
        confidence = 1.0
        
        # Reduce confidence based on number of issues
        confidence -= len(issues) * 0.1
        
        # Reduce confidence more for high severity issues
        high_severity_count = sum(1 for issue in issues if issue["severity"] == "high")
        confidence -= high_severity_count * 0.2
        
        # Ensure confidence stays within valid range
        return max(0.0, min(1.0, confidence))
    
    def get_suggestions(self, issues: List[Dict]) -> List[str]:
        """Get suggestions for fixing issues."""
        suggestions = []
        
        for issue in issues:
            if issue["type"] == "contradiction":
                suggestions.append("Review the response for logical consistency and remove contradictory statements.")
            elif issue["type"] == "unverifiable_statistic":
                suggestions.append("Remove or clearly mark unverifiable statistics as estimates.")
            elif issue["type"] == "constraint_violation":
                suggestions.append("Ensure the response respects all specified constraints.")
            elif issue["type"] == "banned_topic":
                suggestions.append("Remove references to banned topics.")
            elif issue["type"] == "hallucination":
                suggestions.append("Verify that mentioned code, libraries, or results actually exist.")
        
        return suggestions


# Global validator instance with thread-safe caching
@lru_cache(maxsize=1)
def get_validator() -> ReasoningValidator:
    """Get global reasoning validator instance."""
    return ReasoningValidator()
