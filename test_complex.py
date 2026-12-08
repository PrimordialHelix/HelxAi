import json
import time
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8080/api/chat"
REPORT_PATH = Path("test_complex_report.json")

PROMPTS = [
    "What is 2 plus 2?",
    "Make a study plan for the next 2 hours",
    "What is the formula for gradient descent?",
]


def run_prompt(prompt: str) -> dict:
    try:
        response = requests.post(BASE_URL, json={"message": prompt, "private_chat": True}, timeout=30)
        response.raise_for_status()
        payload = response.json()
        answer = str(payload.get("response", ""))
        provider = str(payload.get("provider", "unknown"))
        passed = bool(answer)
    except (requests.RequestException, ValueError) as error:
        answer = str(error)
        provider = "none"
        passed = False

    return {
        "timestamp": time.time(),
        "prompt": prompt,
        "answer": answer,
        "provider": provider,
        "pass": passed,
    }


def main() -> int:
    records = [run_prompt(prompt) for prompt in PROMPTS]
    REPORT_PATH.write_text(json.dumps(records, indent=2), encoding="utf-8")
    passed = sum(record["pass"] for record in records)
    print(f"Wrote {len(records)} results to {REPORT_PATH}: {passed}/{len(records)} passed")
    return 0 if passed == len(records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
