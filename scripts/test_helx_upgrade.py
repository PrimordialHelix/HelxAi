#!/usr/bin/env python3
"""Focused HELX validation for providers, memory, and emotional handling."""

import json
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_DIR = PROJECT_DIR / "app"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from brain import BrainRouter


def main() -> int:
    router = BrainRouter()
    prompts = [
        "what is ai",
        "i feel lonely",
        "i have exam tomorrow",
        "I have two hours, three chapters left, and I keep panicking. How should I prioritize?",
        "A train leaves city A at 60 km/h and another leaves city B 300 km away at 90 km/h toward A. When do they meet?",
    ]

    print("=== HELX PROVIDER CHECK ===")
    provider_status = router.get_provider_status()
    print(json.dumps(provider_status.get("provider_ranking", []), indent=2))

    print("\n=== HELX RESPONSE TESTS ===")
    results = []
    for prompt in prompts:
        response = router.respond(prompt)
        results.append(
            {
                "prompt": prompt,
                "response": response,
                "provider": router.last_provider,
                "emotion": router.last_emotion,
                "memory_retrieval_ms": router.memory_manager.last_debug.get("memory_retrieval_ms"),
                "selected_memory": router.memory_manager.last_debug.get("retrieved_memory", []),
            }
        )
        print(f"\nPROMPT: {prompt}")
        print(f"PROVIDER: {router.last_provider}")
        print(f"EMOTION: {router.last_emotion}")
        print(f"MEMORY RETRIEVAL MS: {router.memory_manager.last_debug.get('memory_retrieval_ms')}")
        print(f"RESPONSE: {response}")

    output_path = PROJECT_DIR / "logs" / "helx_upgrade_test_results.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            {
                "provider_ranking": provider_status.get("provider_ranking", []),
                "results": results,
                "memory_patterns": router.memory_manager.get_pattern_snapshot(),
                "identity_profile": router.identity_memory.get_profile(),
                "reflection": router.reflection_engine.latest(),
            },
            file,
            indent=2,
        )

    print(f"\nSaved results to: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
