import random


class ToneScaler:
    def scale(self, emotion, intensity, responses_dict):
        options = responses_dict.get(emotion) or responses_dict.get("neutral") or ["I'm listening."]
        base = random.choice(options)
        if intensity > 8:
            qualifier = "I'm really here for you. " if emotion in ["sad", "angry"] else "That's amazing! "
            return qualifier + base
        elif intensity > 4:
            qualifier = "I can tell you're feeling it. "
            return qualifier + base
        else:
            return base