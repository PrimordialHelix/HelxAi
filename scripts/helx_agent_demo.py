import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from helxai.brain import BrainRouter


def main():
    helx = BrainRouter()

    prompts = [
        "I'm feeling lonely tonight.",
        "My exam is tomorrow and I'm really stressed.",
        "Can you remember that my exam is tomorrow?",
        "What do you remember about me right now?",
    ]

    for prompt in prompts:
        print(f"\nUSER: {prompt}")
        reply = helx.respond(prompt)
        print(f"HELX: {reply}")


if __name__ == "__main__":
    main()
