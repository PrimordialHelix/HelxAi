import asyncio
from datetime import datetime

from helxai.brain.validation.reasoning_validator import ReasoningValidator
from helxai.brain.validation.self_critic import SelfCritic
from helxai.features.tools.safe_calculator import calculate_expression
from helxai.storage.database.abstract_db import (
    ConversationRecord,
    MessageRecord,
    MessageRole,
    UserProfileRecord,
)
from helxai.storage.database.json_adapter import JSONDatabaseAdapter
from helxai.storage.database.sqlite_adapter import SQLiteDatabaseAdapter


def test_safe_calculator_arithmetic_and_errors():
    assert calculate_expression("2 + 2") == 4
    assert calculate_expression("(12 + 8) * 3") == 60
    assert "Error" in str(calculate_expression("invalid expression"))
    assert "Error" in str(calculate_expression("1 / 0"))


def test_reasoning_validator_flags_unverifiable_statistics():
    validator = ReasoningValidator()
    clean = validator.validate_response("The sky is blue.")
    assert clean["valid"] is True

    flagged = validator.validate_response("Studies show the population is 75%.")
    assert flagged["valid"] is False
    assert any(issue["type"] == "unverifiable_statistic" for issue in flagged["issues"])


def test_self_critic_annotates_flagged_responses():
    critic = SelfCritic()
    _, clean_info = critic.critique_response("The sky is blue.", "What color is the sky?", {})
    assert clean_info["critiqued"] is False

    revised, flagged_info = critic.critique_response(
        "Studies show the population is 75%.", "What is the population?", {}
    )
    assert flagged_info["critiqued"] is True
    assert "Note:" in revised


def test_json_database_adapter_crud(tmp_path):
    async def _run():
        adapter = JSONDatabaseAdapter(
            data_dir=str(tmp_path / "data"),
            backup_dir=str(tmp_path / "backups"),
        )
        assert await adapter.connect() is True

        now = datetime.now()
        conv = ConversationRecord(
            id="conv-1",
            user_id="user-1",
            title="Test Conversation",
            created_at=now,
            updated_at=now,
            tags=["test"],
            metadata={"source": "unit"},
            messages=[],
        )
        conv_id = await adapter.create_conversation(conv)
        retrieved = await adapter.get_conversation(conv_id)
        assert retrieved is not None
        assert retrieved.title == "Test Conversation"

        msg = MessageRecord(
            id="msg-1",
            role=MessageRole.USER,
            content="Hello world",
            timestamp=now,
            metadata={},
        )
        assert await adapter.add_message(conv_id, msg) is True
        assert len(await adapter.list_conversations("user-1")) == 1
        assert len(await adapter.search_conversations("Test", "user-1")) == 1

        profile = UserProfileRecord(
            user_id="user-1",
            preferences={"theme": "dark"},
            restrictions=[],
            interaction_history=[],
        )
        assert await adapter.update_user_profile(profile) is True
        health = await adapter.health_check()
        assert health["status"] == "healthy"
        await adapter.disconnect()

    asyncio.run(_run())


def test_sqlite_database_adapter_crud(tmp_path):
    async def _run():
        adapter = SQLiteDatabaseAdapter(db_path=str(tmp_path / "test.db"))
        assert await adapter.connect() is True

        profile = UserProfileRecord(
            user_id="user-1",
            preferences={"theme": "dark"},
            restrictions=[],
            interaction_history=[],
        )
        assert await adapter.update_user_profile(profile) is True

        now = datetime.now()
        conv = ConversationRecord(
            id="conv-sql-1",
            user_id="user-1",
            title="SQLite Conversation",
            created_at=now,
            updated_at=now,
            tags=["sql"],
            metadata={},
            messages=[],
        )
        conv_id = await adapter.create_conversation(conv)
        retrieved = await adapter.get_conversation(conv_id)
        assert retrieved is not None
        assert retrieved.title == "SQLite Conversation"

        msg = MessageRecord(
            id="msg-sql-1",
            role=MessageRole.USER,
            content="Hello SQLite",
            timestamp=now,
            metadata={},
        )
        assert await adapter.add_message(conv_id, msg) is True
        assert len(await adapter.list_conversations("user-1")) == 1
        await adapter.disconnect()

    asyncio.run(_run())
