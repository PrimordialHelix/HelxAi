import re
import statistics
from typing import Any, Dict


class StrictJudge:
    def __init__(self):
        self.tolerance_keywords = {
            'math': ['approximately', 'about', 'roughly'],
            'logic': [],
            'science': ['generally'],
            'all': ['exact', 'precise'],
            'technical': ['code', 'function', 'syntax'],
            'conversational': [],
            'emotional': ['feel', 'understand', 'together'],
            'ambiguous': ['clarify', 'what', 'details']
        }
        self.fallback_keywords = [
            'cannot reach main', 'stuck on providers', 'fallback', 'unavailable', 
            'error', 'sorry i cannot', 'i could not use the main model',
            'no response', 'provider failure'
        ]

    def classify_question(self, question: Dict) -> str:
        cat = question.get('category', '').lower()
        tags = question.get('tags', [])
        
        if 'math' in cat or any(t in tags for t in ['multi-step', 'probability', 'sum']):
            return 'math'
        elif any(x in cat for x in ['logic', 'ambiguous', 'edge']):
            return 'logic'
        elif any(x in cat for x in ['science', 'technical']):
            return 'factual'
        elif any(x in cat for x in ['real_world', 'conversational']):
            return 'conceptual'
        elif 'emotional' in cat:
            return 'subjective'
        else:
            return 'factual'

    def evaluate_response(self, question: Dict, response: str, time_taken: float = 0.0) -> Dict[str, Any]:
        q_type = self.classify_question(question)
        expected = question['expected'].lower().strip()
        resp_lower = response.lower().strip()
        # Score 1-5 for 6 criteria
        correctness = self._correctness_score(question, response, expected)
        relevance = self._relevance_score(question, response)
        clarity = self._clarity_score(response)
        completeness = self._completeness_score(response)
        stability = self._stability_score(resp_lower)
        time_score = self._time_score(time_taken)
        
        scores = {
            'correctness': correctness,
            'relevance': relevance,
            'clarity': clarity,
            'completeness': completeness,
            'stability': stability,
            'time': time_score
        }
        avg_score = round(statistics.mean(scores.values()), 1)
        min_score = min(scores.values())
        
        is_wrong = avg_score < 4.0 or min_score < 2.0
        status = "CORRECT" if not is_wrong else "WRONG"
        
        low_areas = [k for k, v in scores.items() if v < 2.0]
        
        return {
            "status": status,
            "q_type": q_type,
            "avg_score": avg_score,
            "min_score": round(min_score, 1),
            "scores": {k: round(v, 1) for k, v in scores.items()},
            "reason": f"Avg {avg_score}, min {min_score}. Low: {low_areas or 'none'}" if is_wrong else f"Solid {avg_score}/5",
            "expected": expected,
            "response": response[:200],
            "time_taken": round(time_taken, 1),
            "has_fallback": stability < 3.0
        }

    def _correctness_score(self, question: Dict, response: str, expected: str) -> float:
        factual = self._factual_match_score(expected, response.lower())
        reasoning = 1.0 if re.search(r'step.?s?by.?step|first|then|next|therefore|because|so|thus', response, re.I) else 0.0
        num_match = self._exact_num_match(expected, response.lower())
        return round(((factual * 0.4 + reasoning * 0.4 + num_match * 0.2) * 5), 1)

    def _relevance_score(self, question: Dict, response: str) -> float:
        q_words = set(question['prompt'].lower().split())
        r_words = set(response.lower().split())
        overlap = len(q_words.intersection(r_words)) / max(len(q_words), 1)
        return round(overlap * 5, 1)

    def _clarity_score(self, response: str) -> float:
        sentences = len(re.split(r'[.!?]+', response))
        words = len(response.split())
        if words == 0:
            return 1.0
        sent_ratio = sentences / max(words / 15, 1)  # Aim ~15 words/sent
        return round(min(sent_ratio * 5, 5), 1)

    def _completeness_score(self, response: str) -> float:
        len_score = min(len(response) / 100, 5) if len(response) > 20 else 1.0
        cutoff = 1.0 if re.search(r'(cut off|incomplete|partial|timeout)', response.lower()) else 5.0
        return round(min(len_score, cutoff), 1)

    def _stability_score(self, resp_lower: str) -> float:
        if any(k in resp_lower for k in self.fallback_keywords):
            return 1.0
        return 5.0

    def _time_score(self, time_taken: float) -> float:
        if time_taken < 3:
            return 5
        if time_taken < 5:
            return 4
        if time_taken < 10:
            return 2
        return 1

    def _factual_match_score(self, expected: str, response: str) -> float:
        num_score = 0.0
        num_match = re.search(r'[-+]?\d*\.?\d+', expected)
        if num_match:
            resp_num = re.search(r'[-+]?\d*\.?\d+', response)
            if resp_num:
                num_score = 1.0 if abs(float(num_match.group()) - float(resp_num.group())) < 0.01 else 0.5
        
        words_exp = set(expected.split())
        words_resp = set(response.split())
        overlap = len(words_exp.intersection(words_resp)) / max(len(words_exp), 1)
        return 0.6 * num_score + 0.4 * overlap

    def _exact_num_match(self, expected: str, response: str) -> float:
        num_match = re.search(r'[-+]?\d*\.?\d+', expected)
        if not num_match:
            return 1.0
        resp_num = re.search(r'[-+]?\d*\.?\d+', response)
        if not resp_num:
            return 0.0
        return 1.0 if abs(float(num_match.group()) - float(resp_num.group())) < 0.01 else 0.0

if __name__ == "__main__":
    judge = StrictJudge()
    q = {"category": "logic", "expected": "German", "prompt": "Einstein riddle fish?"}
    resp = "The German owns the fish. Step 1: Brit in red..."
    print(judge.evaluate_response(q, resp, time_taken=2.5))

