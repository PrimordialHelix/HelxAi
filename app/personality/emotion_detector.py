class EmotionDetector:
    def __init__(self, data):
        self.data = data

    def detect(self, user_input):
        user_input = user_input.lower()
        tokens = user_input.split()
        emotion_scores = {}
        for emotion, keywords in self.data["emotion_keywords"].items():
            score = 0
            for word in keywords:
                word = word.lower()
                if word in tokens:
                    score += 3
                if word in user_input:
                    score += 2
                for token in tokens:
                    if token[:4] == word[:4]:
                        score += 1
            if score > 0:
                emotion_scores[emotion] = score
        if emotion_scores:
            emotion = max(emotion_scores, key=emotion_scores.get)
            intensity = emotion_scores[emotion]
            return emotion, intensity
        return "neutral", 0