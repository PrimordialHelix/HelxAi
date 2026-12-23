"""Adaptive task classifier, auto thinking-level selector, and model recommender."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from helxai.core.config import get_writable_data_dir

TASK_PROFILES = (
    "quick_qa",
    "coding",
    "math_reasoning",
    "planning",
    "research",
    "creative",
    "agent_tools",
)

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|yo|sup|thanks|thank you|ok|okay|gm|good morning|good evening)[!.?\s]*$",
    re.IGNORECASE,
)
_CODE_EXT_RE = re.compile(r"\b[\w\-]+\.(py|js|ts|tsx|jsx|go|rs|cpp|c|h|java|sql|html|css|json|yml|yaml)\b", re.I)

_CODING_TERMS = (
    "code",
    "debug",
    "refactor",
    "traceback",
    "stack trace",
    "exception",
    "function",
    "class ",
    "endpoint",
    "regex",
    "pytest",
    "unit test",
    "compile",
    "syntax error",
    "bug",
    "typescript",
    "python",
    "javascript",
    "sql query",
    "git ",
)
_MATH_TERMS = (
    "prove",
    "proof",
    "derive",
    "theorem",
    "integral",
    "derivative",
    "equation",
    "matrix",
    "probability",
    "big-o",
    "time complexity",
    "algorithm",
    "system design",
    "architecture",
    "tradeoff",
    "trade-off",
    "calculate",
    "solve for",
    "eigenvalue",
)
_PLANNING_TERMS = (
    "plan ",
    "roadmap",
    "schedule",
    "itinerary",
    "checklist",
    "milestone",
    "timeline",
    "step-by-step",
    "strategy",
    "sprint",
    "budget",
    "timebox",
)
_RESEARCH_TERMS = (
    "compare",
    " vs ",
    "benchmark",
    "research",
    "latest",
    "investigate",
    "literature",
    "audit",
    "sources",
    "pros and cons",
    "market analysis",
)
_CREATIVE_TERMS = (
    "story",
    "poem",
    "script",
    "brainstorm",
    "rewrite",
    "copywriting",
    "tagline",
    "essay",
    "novel",
    "lyric",
    "creative",
    "draft an email",
    "write a blog",
)
_AGENT_TOOL_TERMS = (
    "search files",
    "read file",
    "edit file",
    "patch ",
    "workspace",
    "mcp",
    "run tool",
    "list files",
    "inspect repo",
)
_HIGH_COMPLEXITY_TERMS = (
    "multi-step",
    "step by step",
    "deep dive",
    "root cause",
    "architecture",
    "refactor",
    "optimize",
    "prove",
    "derive",
    "debug",
    "security audit",
    "end-to-end",
    "comprehensive",
)
_SIMPLE_EDIT_TERMS = (
    "summarize",
    "tldr",
    "tl;dr",
    "fix grammar",
    "shorten",
    "translate",
    "rephrase",
)


def _adaptive_settings_path(path: Optional[Path | str] = None) -> Path:
    if path is not None:
        return Path(path)
    return get_writable_data_dir() / "adaptive_settings.json"


def load_adaptive_model_switch(path: Optional[Path | str] = None) -> bool:
    """Return whether automatic adaptive model switching is enabled (default False)."""
    target = _adaptive_settings_path(path)
    if not target.is_file():
        return False
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return bool(data.get("adaptive_model_switch", False))
    except (OSError, json.JSONDecodeError):
        pass
    return False


def save_adaptive_model_switch(enabled: bool, path: Optional[Path | str] = None) -> bool:
    """Persist the adaptive_model_switch preference atomically."""
    target = _adaptive_settings_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    value = bool(enabled)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps({"adaptive_model_switch": value}, indent=2), encoding="utf-8")
    os.replace(tmp, target)
    return value


def classify_prompt(
    prompt: str,
    *,
    mode: str = "normal",
    history_len: int = 0,
) -> Dict[str, Any]:
    """Classify a user prompt into a task profile and complexity tier."""
    text = str(prompt or "").strip()
    lower = text.lower()
    words = text.split()
    word_count = len(words)
    norm_mode = str(mode or "normal").strip().lower()

    if _GREETING_RE.match(text):
        return {
            "task_profile": "quick_qa",
            "complexity": "low",
            "reason": "Short greeting",
            "estimated_chars": len(text),
        }

    profile = "quick_qa"
    if norm_mode in {"agent", "code"} or any(term in lower for term in _AGENT_TOOL_TERMS):
        profile = "agent_tools"
    elif "```" in text or _CODE_EXT_RE.search(text) or any(term in lower for term in _CODING_TERMS):
        profile = "coding"
    elif any(term in lower for term in _MATH_TERMS):
        profile = "math_reasoning"
    elif norm_mode == "planner" or any(term in lower for term in _PLANNING_TERMS):
        profile = "planning"
    elif norm_mode == "online" or any(term in lower for term in _RESEARCH_TERMS):
        profile = "research"
    elif any(term in lower for term in _CREATIVE_TERMS):
        profile = "creative"
    elif any(term in lower for term in _SIMPLE_EDIT_TERMS):
        profile = "quick_qa"

    high_hits = sum(1 for term in _HIGH_COMPLEXITY_TERMS if term in lower)
    clause_count = text.count("\n") + text.count(";") + text.count("?")

    if (
        high_hits >= 1
        or len(text) >= 320
        or clause_count >= 3
        or (profile in {"coding", "math_reasoning", "agent_tools"} and word_count >= 25)
    ):
        complexity = "high"
    elif (
        profile == "quick_qa"
        and word_count <= 14
        and not any(term in lower for term in _SIMPLE_EDIT_TERMS)
    ):
        complexity = "low"
    elif any(term in lower for term in _SIMPLE_EDIT_TERMS) and word_count <= 25:
        complexity = "medium"
    elif profile == "creative" and word_count <= 14:
        complexity = "low"
    else:
        complexity = "medium"

    if profile == "quick_qa" and complexity == "high" and word_count > 35:
        profile = "research"

    return {
        "task_profile": profile,
        "complexity": complexity,
        "reason": f"{profile.replace('_', ' ')} ({complexity} complexity)",
        "estimated_chars": len(text) + (history_len * 220),
    }


def choose_thinking_level(
    requested_mode: Optional[str],
    classification: Dict[str, Any],
) -> Tuple[str, str]:
    """Resolve concrete thinking level ('off'|'low'|'medium'|'high') and 1-line reason."""
    raw = str(requested_mode or "auto").strip().lower()
    if raw in {"off", "low", "medium", "high"}:
        return raw, f"Manual setting: {raw} thinking"

    profile = str(classification.get("task_profile") or "quick_qa")
    complexity = str(classification.get("complexity") or "low")

    if profile == "quick_qa":
        if complexity == "low":
            return "off", "Auto: Off for quick Q&A"
        return "low", "Auto: Low thinking for concise edit or summary"

    if profile in {"math_reasoning", "coding", "agent_tools"}:
        if complexity == "high":
            return "high", f"Auto: High thinking for multi-step {profile.replace('_', ' ')}"
        return "medium", f"Auto: Medium thinking for {profile.replace('_', ' ')}"

    if profile in {"planning", "research"}:
        if complexity == "high":
            return "high", f"Auto: High thinking for deep {profile}"
        return "medium", f"Auto: Medium thinking for {profile}"

    if complexity == "low":
        return "low", "Auto: Low thinking for lightweight creative draft"
    return "medium", "Auto: Medium thinking for structured response"


def _score_local_model(model: Dict[str, Any], profile: str, complexity: str) -> Tuple[int, str]:
    model_id = str(model.get("id") or "").lower()
    name = str(model.get("name") or "").lower()
    caps = {str(c).lower() for c in (model.get("capabilities") or [])}
    size_gb = float(model.get("size_gb") or 0.0)
    combined = f"{model_id} {name}"

    if profile == "coding":
        if "coder" in combined or "coding" in caps:
            return 100, "Specialized coding model"
        if "reasoning" in caps or "r1" in combined:
            return 72, "Strong reasoning model for code"
        return 45, "General local model"

    if profile == "math_reasoning":
        if "r1" in combined or "qwq" in combined or "reasoning" in caps:
            return 100, "Dedicated reasoning model"
        if "coder" in combined or size_gb >= 4.0:
            return 65, "Larger local model for reasoning"
        return 40, "General local model"

    if profile == "quick_qa" and complexity == "low":
        if "lfm" in combined or "fast" in caps or (0.0 < size_gb <= 2.5):
            return 95, "Fast lightweight model for quick Q&A"
        return 50, "General local model"

    if profile in {"planning", "research", "agent_tools"}:
        if "tools" in caps and profile == "agent_tools":
            return 92, "Tool-capable local model"
        if size_gb >= 4.0:
            return 75, "Higher-capacity local model"
        return 55, "General local model"

    return 60, "Balanced local model"


def recommend_model(
    classification: Dict[str, Any],
    *,
    installed_models: Optional[List[Dict[str, Any]]] = None,
    configured_providers: Optional[List[Dict[str, Any]]] = None,
    active_model_id: Optional[str] = None,
    active_provider: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """Suggest a better installed local model or configured cloud provider when available."""
    profile = str(classification.get("task_profile") or "quick_qa")
    complexity = str(classification.get("complexity") or "low")
    estimated_chars = int(classification.get("estimated_chars") or 0)

    local_models = [
        m for m in (installed_models or []) if isinstance(m, dict) and m.get("installed", True)
    ]
    hosted = [
        p
        for p in (configured_providers or [])
        if isinstance(p, dict) and p.get("configured") and p.get("kind", "hosted") == "hosted"
    ]

    best_local = None
    best_local_score = -1
    best_local_reason = ""
    active_local_score = -1

    for model in local_models:
        score, reason = _score_local_model(model, profile, complexity)
        mid = str(model.get("id") or "")
        if active_model_id and mid == active_model_id:
            active_local_score = score
        if score > best_local_score:
            best_local_score = score
            best_local = model
            best_local_reason = reason

    needs_large_context = estimated_chars >= 6000 or (
        complexity == "high" and profile in {"research", "math_reasoning", "coding"}
    )
    if needs_large_context and hosted:
        active_is_hosted = any(
            str(p.get("provider") or "") == str(active_provider or "") for p in hosted
        )
        if not active_is_hosted and best_local_score < 90:
            chosen_cloud = hosted[0]
            pid = str(chosen_cloud.get("provider") or "")
            pname = str(chosen_cloud.get("name") or pid.title())
            pmodel = str(chosen_cloud.get("model") or "")
            label = f"{pname} ({pmodel})" if pmodel else pname
            return {
                "id": pid,
                "name": label,
                "kind": "cloud",
                "provider": pid,
                "reason": "Configured cloud provider fits large-context or deep reasoning task",
            }

    if best_local is not None:
        best_id = str(best_local.get("id") or "")
        best_name = str(best_local.get("name") or best_id)
        if best_id and best_id != str(active_model_id or ""):
            if active_local_score < 0 or best_local_score >= active_local_score + 20:
                return {
                    "id": best_id,
                    "name": best_name,
                    "kind": "local",
                    "provider": "local",
                    "reason": best_local_reason,
                }

    return None


def evaluate_adaptive_route(
    prompt: str,
    *,
    thinking_mode: Optional[str] = "auto",
    mode: str = "normal",
    history_len: int = 0,
    installed_models: Optional[List[Dict[str, Any]]] = None,
    configured_providers: Optional[List[Dict[str, Any]]] = None,
    active_model_id: Optional[str] = None,
    active_provider: Optional[str] = None,
    auto_switch: Optional[bool] = None,
) -> Dict[str, Any]:
    """Classify prompt, resolve thinking level, and compute optional model switch recommendation."""
    classification = classify_prompt(prompt, mode=mode, history_len=history_len)
    resolved_thinking, thinking_reason = choose_thinking_level(thinking_mode, classification)
    recommendation = recommend_model(
        classification,
        installed_models=installed_models,
        configured_providers=configured_providers,
        active_model_id=active_model_id,
        active_provider=active_provider,
    )
    auto_switch_enabled = (
        load_adaptive_model_switch() if auto_switch is None else bool(auto_switch)
    )
    return {
        "task_profile": classification["task_profile"],
        "complexity": classification["complexity"],
        "requested_thinking_mode": str(thinking_mode or "auto").strip().lower(),
        "thinking_mode": resolved_thinking,
        "reason": thinking_reason,
        "recommended_switch": recommendation,
        "auto_switch_enabled": auto_switch_enabled,
        "switched_to": recommendation if (auto_switch_enabled and recommendation) else None,
    }
