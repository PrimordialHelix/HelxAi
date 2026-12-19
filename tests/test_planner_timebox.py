from helxai.brain.agent_manager import AgentManager
from helxai.brain.planner_agent import PlannerAgent
from helxai.brain.task_analyzer_agent import TaskAnalyzerAgent


def _active_goal_result(goal_text="career development"):
    active_goal = {"goal_text": goal_text, "status": "active"}
    return {
        "goal_context": {"has_active_goal": True, "active_goal": active_goal},
        "active_goal": active_goal,
        "events": [],
    }


def test_timeboxed_request_does_not_force_active_goal_planner():
    manager = AgentManager.__new__(AgentManager)

    assert not manager._should_force_goal_planner(
        "plan my next 2 hours",
        {"intent": "planning", "subtype": None},
        _active_goal_result(),
    )


def test_explicit_goal_reference_still_forces_goal_planner():
    manager = AgentManager.__new__(AgentManager)

    assert manager._should_force_goal_planner(
        "continue my goal",
        {"intent": "info", "subtype": None},
        _active_goal_result(),
    )


def test_active_goal_title_overlap_is_explicit_even_with_timebox():
    manager = AgentManager.__new__(AgentManager)

    assert manager._should_force_goal_planner(
        "schedule biology for this weekend",
        {"intent": "planning", "subtype": None},
        _active_goal_result("learn biology"),
    )


def test_no_active_goal_routes_afternoon_schedule_to_planner():
    analyzer = TaskAnalyzerAgent()
    manager = AgentManager.__new__(AgentManager)
    analysis = analyzer.analyze("schedule my afternoon", {"emotion": "neutral"}, {})
    goal_result = {"goal_context": {"has_active_goal": False}, "events": []}

    assert analysis["allowed_agents"] == ["planner"]
    assert not manager._should_force_goal_planner(
        "schedule my afternoon", analysis, goal_result
    )


def test_timeboxed_plan_ignores_unrelated_active_goal_steps():
    planner = PlannerAgent()
    result = planner.run(
        "plan my next 2 hours",
        {"emotion": "neutral"},
        {
            "analysis": {"secondary_intent": None},
            "goal_context": {
                "has_active_goal": True,
                "active_goal": {"goal_text": "career development"},
            },
            "goal_guidance": {
                "current_step_text": "Update the career portfolio",
                "progress": 25,
            },
        },
    )

    assert result["agent"] == "planner"
    assert "Minutes 0-" in result["response"]
    assert "career" not in result["response"].lower()


def test_windowed_plan_is_focused_without_goal_context():
    result = PlannerAgent().run(
        "schedule my afternoon",
        {"emotion": "neutral"},
        {
            "analysis": {"secondary_intent": None},
            "goal_context": {"has_active_goal": False},
            "goal_guidance": {},
        },
    )

    assert "afternoon" in result["response"].lower()
    assert "focused block" in result["response"].lower()
    assert result["response"].startswith("1.")
