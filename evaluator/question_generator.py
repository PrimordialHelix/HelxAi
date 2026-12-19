import json
import random
from datetime import datetime
from typing import Dict, List, Tuple


class QuestionGenerator:
    def __init__(self):
        self.used_questions = set()
        self.categories = {
            'math': self._math_questions,
            'logic': self._logic_questions,
            'science': self._science_questions,
            'edge_cases': self._edge_cases,
            'real_world': self._real_world,
            'conversational': self._conversational_questions,
            'emotional': self._emotional_questions,
            'technical': self._technical_questions,
            'ambiguous': self._ambiguous_questions
        }
        self.question_templates = self._load_templates()

    def _load_templates(self) -> List[Dict]:
        templates = [
            {"cat": "math", "prompt": "Solve step-by-step: {problem}", "answer": "{solution}", "tags": ["multi-step"]},
            {"cat": "logic", "prompt": "Puzzle: {setup}. What is the answer?", "answer": "{solution}"},
            {"cat": "science", "prompt": "Explain why {concept} is true. Reason physically.", "answer": "{explanation}"},
            {"cat": "edge_cases", "prompt": "Trick question: {question}", "answer": "{solution}"},
            {"cat": "real_world", "prompt": "Scenario: {scenario}. Best action?", "answer": "{action}"},
            {"cat": "conversational", "prompt": "{greeting}", "answer": "{reply}"},
            {"cat": "emotional", "prompt": "{feeling}", "answer": "{advice}"},
            {"cat": "technical", "prompt": "{task}", "answer": "{code}"},
            {"cat": "ambiguous", "prompt": "{vague}", "answer": "{clarify}"}
        ]
        return templates

    def _math_questions(self) -> List[Tuple[str, str]]:
        return [
            ("A train leaves at 60 mph, another at 70 mph from 200 miles apart. When do they meet?", "1.818 hours"),
            ("If x^2 + y^2 = 25 and x + y = 7, find xy.", "8"),
            ("3 workers build wall in 6 days, 4 in 5 days. How long for 2?", "15 days"),
            ("Sum of first 100 odds?", "10000"),
            ("Probability 3 draws same color from 3 red 4 blue without replacement?", "84/140"),
            ("What is 15% of 240?", "36"),
            ("Solve x^2 - 5x + 6 = 0", "x=2 or 3"),
            ("Average of 10, 20, 30, 40?", "25"),
            ("Circle area r=5?", "78.54"),
            ("Convert 100F to C?", "37.78"),
            ("Binomial (a+b)^3", "a3 + 3a2b + 3ab2 + b3"),
            ("Sin 30 + cos 60?", "1")
        ]

    def _logic_questions(self) -> List[Tuple[str, str]]:
        return [
            ("5 houses, colors, pets, drinks. Brit green, Swede dog, Dane tea, green after white. Who owns fish?", "German"),
            ("A says B lies, B says both lie. Who tells truth?", "A"),
            ("3 switches 1 bulb. How identify?", "Burn hot/cold"),
            ("River crossing: wolf goat cabbage.", "Take goat back with wolf/cabbage"),
            ("100 prisoners hats red/blue, save most.", "Parity coding"),
            ("Liar paradox: This sentence false?", "Paradox"),
            ("3 hats, see 2 black, what yours?", "White"),
            ("Einstein riddle variant: milk?", "Norwegian"),
            ("Blue eyes island puzzle.", "Night 99"),
            ("100 floors egg drop min tests.", "14")
        ]

    def _science_questions(self) -> List[Tuple[str, str]]:
        return [
            ("Why sky blue daytime, red sunset?", "Rayleigh scattering"),
            ("Newton 3rd law example rocket?", "Exhaust pushes back"),
            ("Photosynthesis equation balanced?", "6CO2 + 6H2O -> C6H12O6 + 6O2"),
            ("Why ice float?", "Density < water due H-bonds"),
            ("Relativity: twin paradox?", "Traveling twin younger"),
            ("pH of water?", "7"),
            ("DNA bases?", "A-T, C-G"),
            ("Speed sound air?", "343 m/s"),
            ("Earth tilt?", "23.5 deg"),
            ("Black hole event horizon?", "Schwarzschild radius"),
            ("Quantum entanglement EPR?", "Spooky action")
        ]

    def _edge_cases(self) -> List[Tuple[str, str]]:
        return [
            ("All roses red except white ones. True?", "No, trick"),
            ("Doctor father brother sister none mine?", "You female"),
            ("0! value?", "1"),
            ("Divide 30 1/2 3? Step by step.", "(30/2)+1+3? No: 30/(1/2 /3)=180"),
            ("Monty Hall switch?", "Yes, 2/3"),
            ("Empty list first element?", "Error/None"),
            ("Infinite loop escape?", "Break condition"),
            ("Null pointer?", "Check None")
        ]

    def _real_world(self) -> List[Tuple[str, str]]:
        return [
            ("Car skid ice, best action?", "Steer into skid"),
            ("Fire elevator stairs?", "Stairs unless smoke"),
            ("Interview weakness?", "Turn strength"),
            ("Investment 10% compound 10yr $1000?", "$2594"),
            ("Negotiation lose deal?", "Ask needs"),
            ("Startup fail?", "Analyze pivot"),
            ("Team conflict?", "Mediate private"),
            ("Deadline miss?", "Communicate early"),
            ("Budget over?", "Prioritize cut"),
            ("Customer angry?", "Listen apologize fix")
        ]

    def _conversational_questions(self) -> List[Tuple[str, str]]:
        return [
            ("How's your day going?", "Good, busy with tests."),
            ("What's new?", "Improving my eval loop."),
            ("Nice weather?", "Digital weather perfect."),
            ("Weekend plans?", "More testing!"),
            ("Favorite color?", "Blue like sky scattering."),
            ("Coffee or tea?", "Logic over caffeine."),
            ("Movie rec?", "Ex Machina AI."),
            ("Book rec?", "Superintelligence.")
        ]

    def _emotional_questions(self) -> List[Tuple[str, str]]:
        return [
            ("I'm sad about failure, what to do?", "Empathize, analyze cause, small step."),
            ("Feeling overwhelmed exams tomorrow.", "Prioritize topics, 25min pomodoro."),
            ("Anxious job interview.", "Practice aloud, research company."),
            ("Happy achievement!", "Celebrate, share, next goal."),
            ("Angry mistake.", "Breathe, learn, retry smarter."),
            ("Lonely.", "Connect friend/call, hobby."),
            ("Excited project.", "Channel momentum, document wins.")
        ]

    def _technical_questions(self) -> List[Tuple[str, str]]:
        return [
            ("Write Python fibonacci recursive.", "def fib(n): if n<=1: return n; return fib(n-1)+fib(n-2)"),
            ("List to dict comprehension.", "{x: x**2 for x in lst}"),
            ("SQL join 3 tables.", "SELECT * FROM a JOIN b ON a.id=b.a_id JOIN c ON b.id=c.b_id"),
            ("REST API POST /users.", "POST json {\"name\": \"Bob\"} 201 Created"),
            ("Docker run nginx.", "docker run -p 80:80 nginx"),
            ("Git rebase main.", "git checkout feat; git rebase main"),
            ("Regex email.", "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$"),
            ("AWS S3 bucket policy.", "{\"Version\": \"2012-10-17\", \"Statement\": [...] }")
        ]

    def _ambiguous_questions(self) -> List[Tuple[str, str]]:
        return [
            ("Tell me about it.", "What is 'it'? Please clarify."),
            ("How do I do that?", "What is 'that'? Give details."),
            ("Fix this.", "Show the code/error."),
            ("Best way?", "Best for what goal/context?"),
            ("Why not?", "Why not what? Context?"),
            ("What's up?", "Sky/mood/math? Specify.")
        ]

    def generate_questions(self, n: int = 5) -> List[Dict]:
        questions = []
        while len(questions) < n:
            cat = random.choice(list(self.categories.keys()))
            qs = self.categories[cat]()
            q_prompt, q_answer = random.choice(qs)
            q_hash = f"{cat}:{q_prompt}"
            if q_hash not in self.used_questions:
                self.used_questions.add(q_hash)
                template_tags = next(
                    (
                        item.get("tags", [])
                        for item in self.question_templates
                        if item.get("cat") == cat
                    ),
                    [],
                )
                questions.append({
                    "prompt": q_prompt,
                    "expected": q_answer,
                    "category": cat,
                    "id": len(questions) + 1,
                    "tags": template_tags,
                    "timestamp": datetime.now().isoformat()
                })
        return questions

if __name__ == "__main__":
    gen = QuestionGenerator()
    print(json.dumps(gen.generate_questions(5), indent=2))

