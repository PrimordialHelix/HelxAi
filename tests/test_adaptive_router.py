"""Offline tests for adaptive task classification, thinking-level selection, and model routing."""

from __future__ import annotations

from pathlib import Path

from helxai.brain.adaptive_router import (
    choose_thinking_level,
    classify_prompt,
    evaluate_adaptive_route,
    load_adaptive_model_switch,
    recommend_model,
    save_adaptive_model_switch,
)


def test_classify_prompt_covers_all_task_profiles():
    assert classify_prompt("hi!")["task_profile"] == "quick_qa"
    assert classify_prompt("What is the capital of Japan?")["task_profile"] == "quick_qa"
    assert classify_prompt("Fix the bug in routes.py and refactor the endpoint")["task_profile"] == "coding"
    assert classify_prompt("Prove that the square root of 2 is irrational")["task_profile"] == "math_reasoning"
    assert classify_prompt("Build a 2-week sprint roadmap and milestone schedule")["task_profile"] == "planning"
    assert classify_prompt("Compare SQLite vs PostgreSQL benchmarks and pros and cons")["task_profile"] == "research"
    assert classify_prompt("Write a short sci-fi story about Mars")["task_profile"] == "creative"
    assert classify_prompt("Search files and inspect repo", mode="agent")["task_profile"] == "agent_tools"


def test_choose_thinking_level_auto_and_manual():
    qa_cls = classify_prompt("hello")
    level, reason = choose_thinking_level("auto", qa_cls)
    assert level == "off"
    assert reason.startswith("Auto:")

    edit_cls = classify_prompt("Summarize this paragraph briefly")
    level, _ = choose_thinking_level("auto", edit_cls)
    assert level == "low"

    code_cls = classify_prompt("Write a Python function to parse CSV rows")
    level, _ = choose_thinking_level("auto", code_cls)
    assert level == "medium"

    deep_cls = classify_prompt(
        "Debug this multi-step race condition and design the root cause architecture fix"
    )
    level, _ = choose_thinking_level("auto", deep_cls)
    assert level == "high"

    manual_level, manual_reason = choose_thinking_level("low", deep_cls)
    assert manual_level == "low"
    assert "Manual" in manual_reason


def test_recommend_model_prefers_specialized_local_and_cloud_for_large_context():
    installed = [
        {
            "id": "lfm-1.7b",
            "name": "LFM3 1.7B",
            "capabilities": ["fast"],
            "size_gb": 1.2,
            "installed": True,
        },
        {
            "id": "qwen2.5-coder-7b",
            "name": "Qwen2.5 Coder 7B",
            "capabilities": ["coding", "tools"],
            "size_gb": 4.7,
            "installed": True,
        },
        {
            "id": "deepseek-r1-distill-7b",
            "name": "DeepSeek R1 Distill 7B",
            "capabilities": ["reasoning"],
            "size_gb": 4.7,
            "installed": True,
        },
    ]
    hosted = [
        {
            "provider": "openai",
            "name": "OpenAI",
            "kind": "hosted",
            "configured": True,
            "model": "gpt-4o-mini",
        }
    ]

    coding_cls = classify_prompt("Refactor the Python parser in app.py")
    rec_code = recommend_model(
        coding_cls,
        installed_models=installed,
        configured_providers=hosted,
        active_model_id="lfm-1.7b",
    )
    assert rec_code is not None
    assert rec_code["id"] == "qwen2.5-coder-7b"
    assert rec_code["kind"] == "local"

    math_cls = classify_prompt("Prove this probability theorem step by step")
    rec_math = recommend_model(
        math_cls,
        installed_models=installed,
        configured_providers=hosted,
        active_model_id="lfm-1.7b",
    )
    assert rec_math is not None
    assert rec_math["id"] == "deepseek-r1-distill-7b"

    qa_cls = classify_prompt("hi")
    rec_qa = recommend_model(
        qa_cls,
        installed_models=installed,
        configured_providers=hosted,
        active_model_id="qwen2.5-coder-7b",
    )
    assert rec_qa is not None
    assert rec_qa["id"] == "lfm-1.7b"

    large_ctx_cls = {
        "task_profile": "research",
        "complexity": "high",
        "estimated_chars": 9000,
    }
    rec_cloud = recommend_model(
        large_ctx_cls,
        installed_models=[installed[0]],
        configured_providers=hosted,
        active_model_id="lfm-1.7b",
    )
    assert rec_cloud is not None
    assert rec_cloud["kind"] == "cloud"
    assert rec_cloud["provider"] == "openai"


def test_adaptive_model_switch_persistence_and_default_off(tmp_path: Path):
    pref_path = tmp_path / "adaptive_settings.json"
    assert load_adaptive_model_switch(pref_path) is False
    assert save_adaptive_model_switch(True, pref_path) is True
    assert load_adaptive_model_switch(pref_path) is True

    decision_suggest = evaluate_adaptive_route(
        "Refactor routes.py",
        installed_models=[
            {"id": "lfm-1.7b", "name": "LFM3 1.7B", "capabilities": ["fast"], "size_gb": 1.2, "installed": True},
            {"id": "qwen2.5-coder-7b", "name": "Qwen2.5 Coder 7B", "capabilities": ["coding"], "size_gb": 4.7, "installed": True},
        ],
        active_model_id="lfm-1.7b",
        auto_switch=False,
    )
    assert decision_suggest["recommended_switch"]["id"] == "qwen2.5-coder-7b"
    assert decision_suggest["switched_to"] is None

    decision_auto = evaluate_adaptive_route(
        "Refactor routes.py",
        installed_models=[
            {"id": "lfm-1.7b", "name": "LFM3 1.7B", "capabilities": ["fast"], "size_gb": 1.2, "installed": True},
            {"id": "qwen2.5-coder-7b", "name": "Qwen2.5 Coder 7B", "capabilities": ["coding"], "size_gb": 4.7, "installed": True},
        ],
        active_model_id="lfm-1.7b",
        auto_switch=True,
    )
    assert decision_auto["switched_to"]["id"] == "qwen2.5-coder-7b"
