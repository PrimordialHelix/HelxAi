from helxai.features.evaluator.core import EvaluationLoop
from helxai.features.evaluator.improver import SystemImprover
from helxai.features.evaluator.judge import StrictJudge
from helxai.features.evaluator.question_generator import QuestionGenerator

_PASSING_MATH_REPLY = (
    "36 is the answer to what is 15 percent of 240? "
    "First, we work through this step-by-step by splitting fifteen percent into ten percent and five percent. "
    "Next, ten percent of two hundred forty is twenty-four, and five percent is twelve. "
    "Therefore, adding twenty-four and twelve gives 36. "
    "Checking the arithmetic again confirms the result is 36."
)


def test_strict_judge_classifies_and_scores_responses():
    judge = StrictJudge()
    assert judge.classify_question({"category": "math", "tags": []}) == "math"
    assert judge.classify_question({"category": "logic", "tags": []}) == "logic"
    assert judge.classify_question({"category": "emotional", "tags": []}) == "subjective"

    question = {
        "id": 1,
        "category": "math",
        "prompt": "What is 15 percent of 240?",
        "expected": "36",
    }
    good = judge.evaluate_response(question, _PASSING_MATH_REPLY, time_taken=1.2)
    assert good["status"] == "CORRECT"
    assert good["scores"]["stability"] == 5.0
    assert good["has_fallback"] is False
    assert good["avg_score"] >= 4.0

    bad = judge.evaluate_response(
        question,
        "I could not use the main model. Provider failure.",
        time_taken=12.0,
    )
    assert bad["status"] == "WRONG"
    assert bad["has_fallback"] is True


def test_question_generator_returns_diverse_questions():
    generator = QuestionGenerator()
    questions = generator.generate_questions(5)
    assert len(questions) == 5
    for item in questions:
        assert item["prompt"]
        assert item["expected"]
        assert item["category"]
        assert isinstance(item["tags"], list)


def test_system_improver_records_failures_in_tmp_path(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr("helxai.features.evaluator.improver_fixes.fix_provider_health", lambda: called.append(True))

    improver = SystemImprover()
    improver.log_file = str(tmp_path / "evaluator_improvements.json")
    improver.improvements = []

    summary = improver.analyze_failures(
        [
            {
                "q_type": "math",
                "scores": {"correctness": 1.0, "stability": 1.0, "time": 5.0},
            }
        ]
    )
    assert called == [True]
    assert "provider_health.json boosted" in summary
    assert (tmp_path / "evaluator_improvements.json").exists()
    assert isinstance(improver.get_recent_improvements(3), str)


def test_evaluation_loop_single_iteration_offline(monkeypatch, tmp_path):
    monkeypatch.setattr(EvaluationLoop, "_ensure_server_running", lambda self: None)
    monkeypatch.setattr("helxai.features.evaluator.core.time.sleep", lambda _seconds: None)
    monkeypatch.setattr("helxai.features.evaluator.improver_fixes.fix_provider_health", lambda: None)
    monkeypatch.setattr("helxai.features.evaluator.improver_fixes.fix_helx_timeouts", lambda: None)

    loop = EvaluationLoop(max_iter=1)
    loop.improver.log_file = str(tmp_path / "improvements.json")
    loop.improver.improvements = []
    monkeypatch.setattr(loop, "_save_unified_log", lambda: None)
    monkeypatch.setattr(
        loop.generator,
        "generate_questions",
        lambda count=5: [
            {
                "id": index + 1,
                "category": "math",
                "prompt": "What is 15 percent of 240?",
                "expected": "36",
            }
            for index in range(count)
        ],
    )
    monkeypatch.setattr(loop, "_query_helx", lambda _msg: _PASSING_MATH_REPLY)

    loop.run()

    assert loop.iteration == 1
    assert len(loop.iter_log) == 1
    assert loop.iter_log[0]["failed_count"] == 0
    assert loop.consec_success == 1
