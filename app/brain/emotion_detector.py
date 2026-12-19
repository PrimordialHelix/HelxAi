import re
from typing import Dict, List, Optional, Tuple


class EmotionDetector:
    """Phrase-aware emotion detection with intensity scoring and mixed emotions."""

    def __init__(self, data: Optional[Dict] = None):
        self.data = data or {}
        self.emotion_keywords: Dict[str, List[str]] = {
            "lonely": [
                "lonely",
                "alone",
                "isolated",
                "unseen",
                "left out",
                "miss someone",
                "no one",
            ],
            "sad": [
                "sad",
                "depressed",
                "down",
                "tired",
                "hopeless",
                "hurt",
                "empty",
                "crying",
                "miserable",
                "heartbroken",
                "grief",
            ],
            "stressed": [
                "stress",
                "stressed",
                "pressure",
                "overwhelmed",
                "exam",
                "deadline",
                "anxious",
                "worried",
                "panic",
                "burned out",
                "burnout",
                "nervous",
                "tense",
            ],
            "happy": [
                "happy",
                "excited",
                "great",
                "amazing",
                "joy",
                "glad",
                "proud",
                "relieved",
                "good news",
                "celebrate",
                "love this",
                "peaceful",
            ],
            "angry": [
                "angry",
                "mad",
                "furious",
                "annoyed",
                "irritated",
                "frustrated",
                "upset",
                "hate",
                "rage",
                "pissed",
                "fed up",
            ],
            "anxious": [
                "anxious",
                "anxiety",
                "restless",
                "on edge",
                "uneasy",
                "scared",
                "afraid",
            ],
            "confused": [
                "confused",
                "lost",
                "unsure",
                "unclear",
                "don't get it",
                "do not get it",
            ],
        }
        self.phrase_patterns: Dict[str, List[str]] = {
            "lonely": [
                r"\bi feel alone\b",
                r"\bi feel so alone\b",
                r"\bno one understands me\b",
                r"\bi have nobody\b",
            ],
            "sad": [
                r"\bi feel down\b",
                r"\bi want to cry\b",
                r"\bi feel empty\b",
                r"\bmy heart feels heavy\b",
            ],
            "stressed": [
                r"\bi have an exam\b",
                r"\btoo much to do\b",
                r"\bi can't handle this\b",
                r"\bi cannot handle this\b",
                r"\bunder a lot of pressure\b",
            ],
            "happy": [
                r"\bi feel good\b",
                r"\bthis made my day\b",
                r"\bi'm feeling great\b",
            ],
            "angry": [
                r"\bi am so mad\b",
                r"\bthis makes me angry\b",
                r"\bi'm sick of this\b",
            ],
            "anxious": [
                r"\bi feel anxious\b",
                r"\bi'm freaking out\b",
                r"\bmy mind won't stop\b",
            ],
            "confused": [
                r"\bi don't understand\b",
                r"\bthis makes no sense\b",
                r"\bi'm not following\b",
            ],
        }
        self.intensity_markers = {
            5: ["extremely", "completely", "totally", "terribly", "so much", "can't handle", "cannot handle"],
            4: ["really", "very", "deeply", "seriously", "so", "too much"],
            3: ["pretty", "quite", "a lot"],
        }
        self.negation_patterns = (
            r"\bnot\b",
            r"\bnever\b",
            r"\bhardly\b",
            r"\bisn't\b",
            r"\baren't\b",
            r"\bdon't\b",
        )
        custom_keywords = self.data.get("emotion_keywords")
        if isinstance(custom_keywords, dict):
            for emotion, keywords in custom_keywords.items():
                if not isinstance(keywords, list):
                    continue
                existing = self.emotion_keywords.setdefault(emotion, [])
                for word in keywords:
                    lowered_word = str(word).lower()
                    if lowered_word not in existing:
                        existing.append(lowered_word)

    def _contains_phrase(self, lower: str, phrase: str) -> bool:
        if " " in phrase:
            return phrase in lower
        return re.search(rf"\b{re.escape(phrase)}\b", lower) is not None

    def _score_keywords(self, lower: str, tokens: List[str]) -> Dict[str, float]:
        scores = {emotion: 0.0 for emotion in self.emotion_keywords}
        for emotion, keywords in self.emotion_keywords.items():
            for keyword in keywords:
                if " " in keyword:
                    if keyword in lower:
                        scores[emotion] += 2.5
                elif keyword in tokens:
                    scores[emotion] += 2.0
                elif self._contains_phrase(lower, keyword):
                    scores[emotion] += 0.75
        return scores

    def _score_phrases(self, lower: str, scores: Dict[str, float]) -> None:
        for emotion, patterns in self.phrase_patterns.items():
            for pattern in patterns:
                if re.search(pattern, lower):
                    scores[emotion] += 3.0

    def _apply_context_boosts(self, lower: str, scores: Dict[str, float]) -> None:
        if re.search(r"\bi feel\b|\bi am\b|\bi'm\b|\bfeeling\b", lower):
            for emotion, keywords in self.emotion_keywords.items():
                if any(self._contains_phrase(lower, keyword) for keyword in keywords):
                    scores[emotion] += 1.0

        exam_keywords = ["exam", "test", "study", "revision", "tomorrow", "deadline", "assignment"]
        has_exam_context = any(self._contains_phrase(lower, keyword) for keyword in exam_keywords)
        
        if has_exam_context:
            scores["stressed"] += 2.5
            scores["anxious"] += 1.5
            scores["confused"] += 1.0
            
            if self._contains_phrase(lower, "tomorrow") or self._contains_phrase(lower, "today"):
                scores["stressed"] += 1.0
                scores["anxious"] += 1.0

        if self._contains_phrase(lower, "lonely") and (self._contains_phrase(lower, "exam") or self._contains_phrase(lower, "tomorrow")):
            scores["lonely"] += 1.0
            scores["stressed"] += 1.0

        recent_time_markers = ["today", "tomorrow", "tonight", "this week", "this month", "recently", "lately"]
        if any(self._contains_phrase(lower, marker) for marker in recent_time_markers):
            scores["stressed"] += 0.5
            scores["anxious"] += 0.5
            scores["happy"] += 0.5

    def _apply_negation_penalty(self, lower: str, scores: Dict[str, float]) -> None:
        for emotion, keywords in self.emotion_keywords.items():
            for keyword in keywords:
                if " " in keyword:
                    continue
                for negation in self.negation_patterns:
                    if re.search(fr"{negation}\s+{re.escape(keyword)}", lower):
                        scores[emotion] = max(0.0, scores[emotion] - 1.5)

    def _rank_emotions(self, scores: Dict[str, float]) -> List[Tuple[str, float]]:
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return [(emotion, score) for emotion, score in ranked if score > 0]

    def detect_emotion(self, text: str) -> Dict[str, int | str]:
        raw_text = (text or "").strip()
        lower = raw_text.lower()
        if not lower:
            return {"emotion": "neutral", "intensity": 1, "mixed_emotions": [], "emotion_scores": {}}

        tokens = re.findall(r"[a-z']+", lower)
        scores = self._score_keywords(lower, tokens)
        self._score_phrases(lower, scores)
        self._apply_context_boosts(lower, scores)
        self._apply_negation_penalty(lower, scores)

        ranked = self._rank_emotions(scores)
        if not ranked:
            return {"emotion": "neutral", "intensity": 1, "mixed_emotions": [], "emotion_scores": {}}

        top_emotion, top_score = ranked[0]

        intensity = 2
        for level, markers in sorted(self.intensity_markers.items(), reverse=True):
            if any(marker in lower for marker in markers):
                intensity = max(intensity, level)
                break

        if top_score >= 6:
            intensity = max(intensity, 5)
        elif top_score >= 4:
            intensity = max(intensity, 4)
        elif top_score >= 2:
            intensity = max(intensity, 3)

        mixed_emotions = []
        if len(ranked) > 1:
            runner_up_emotion, runner_up_score = ranked[1]
            if runner_up_score >= max(2.0, top_score * 0.65):
                mixed_emotions.append(runner_up_emotion)
        if len(ranked) > 2:
            third_emotion, third_score = ranked[2]
            if third_score >= max(2.0, top_score * 0.75):
                mixed_emotions.append(third_emotion)

        return {
            "emotion": top_emotion,
            "intensity": max(1, min(5, intensity)),
            "mixed_emotions": mixed_emotions[:2],
            "emotion_scores": {emotion: round(score, 2) for emotion, score in ranked[:4]},
        }

    def detect(self, user_input: str) -> Tuple[str, int]:
        result = self.detect_emotion(user_input)
        emotion = str(result.get("emotion", "neutral"))
        if emotion == "neutral":
            return "neutral", 0
        return emotion, int(result.get("intensity", 1))
