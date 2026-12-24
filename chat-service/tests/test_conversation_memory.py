"""The agent must remember earlier messages in a conversation.

Uses a stand-in for Gemini. Set TEST_POSTGRES_URI to also test Postgres storage.
"""
import os
import sys
from pathlib import Path

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("GOOGLE_API_KEY", "test-key-long-enough")
os.environ["REDIS_URL"] = ""

import multi_agents  # noqa: E402
from trip_context import ComprehensiveTripContext  # noqa: E402

POSTGRES_URI = os.getenv("TEST_POSTGRES_URI")
SEEN = []


class FakeGemini(BaseChatModel):
    """Replies with a list of content blocks, as Gemini 3 models do."""

    @property
    def _llm_type(self):
        return "fake-gemini"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        texts = [str(m.text) for m in messages]
        SEEN.append(texts)
        reply = AIMessage(
            content=[{"type": "text", "text": f"reply to {texts[-1]}", "extras": {"signature": "c2ln"}}]
        )
        return ChatResult(generations=[ChatGeneration(message=reply)])


@pytest.fixture(params=["fallback", "postgres"])
async def storage(request, monkeypatch):
    if request.param == "postgres" and not POSTGRES_URI:
        pytest.skip("TEST_POSTGRES_URI is not set")

    async def nothing(*args, **kwargs):
        return []

    SEEN.clear()
    agent = create_react_agent(
        model=FakeGemini(), tools=[], prompt="system", state_schema=multi_agents.GraphState
    )
    monkeypatch.setattr(multi_agents, "chat_agent", agent)
    monkeypatch.setattr(multi_agents, "summarization_model", FakeGemini())
    monkeypatch.setattr(multi_agents, "generate_follow_up_queries", nothing)
    monkeypatch.setattr(multi_agents, "add_to_memory_fun", nothing)
    monkeypatch.setattr(multi_agents, "FESTIVAL_SERVICE_AVAILABLE", False)
    # Nothing listens on port 1, so this address exercises the in-memory fallback
    monkeypatch.setattr(
        multi_agents, "POSTGRES_URI",
        POSTGRES_URI if request.param == "postgres" else "postgresql://x:x@127.0.0.1:1/x",
    )
    if request.param == "fallback":
        monkeypatch.setattr(multi_agents, "_open_postgres_checkpointer", _refuse)
    await multi_agents.close_checkpointer()
    await multi_agents.get_checkpointer()
    yield request.param
    await multi_agents.close_checkpointer()


async def _refuse():
    raise OSError("database is down")


async def ask(text, thread):
    config = {
        "user_id": "u1",
        "thread_id": thread,
        "trip_context": ComprehensiveTripContext(destination="Kandy"),
        "memory_context": [],
        "memory_context_text": "",
    }
    reply, _ = await multi_agents.invoke_agent(text, config)
    return reply


@pytest.mark.asyncio
async def test_agent_sees_earlier_messages_of_this_conversation_only(storage, request):
    thread = f"{request.node.name}-{os.getpid()}"
    saver = await multi_agents.get_checkpointer()
    assert isinstance(saver, MemorySaver) == (storage == "fallback")

    first = await ask("my name is Nimal", thread)
    assert first.startswith("reply to") and "Nimal" in first
    await ask("what is my name?", thread)
    assert any("Nimal" in text for text in SEEN[-1])

    await ask("hello", thread + "-other")
    assert not any("Nimal" in text for text in SEEN[-1])


@pytest.mark.asyncio
async def test_long_conversations_are_summarized_and_keep_working(storage, request):
    thread = f"{request.node.name}-{os.getpid()}"
    for n in range(6):
        reply = await ask(f"message {n} " + "temple beach train " * 120, thread)
        assert f"message {n}" in reply  # the newest message always comes last
        # One system prompt and at most one summary, however long the conversation
        assert sum(text.startswith("Summary of the conversation") for text in SEEN[-1]) <= 1
    assert any(text.startswith("Summary of the conversation") for text in SEEN[-1])
    assert not any("signature" in text for text in SEEN[-1])


@pytest.mark.asyncio
async def test_one_very_long_message_still_reaches_the_agent(storage, request):
    thread = f"{request.node.name}-{os.getpid()}"
    for n in range(3):
        assert f"message {n}" in await ask(f"message {n} " + "temple beach train " * 600, thread)


@pytest.mark.asyncio
async def test_postgres_conversations_survive_a_restart(storage, request):
    if storage != "postgres":
        pytest.skip("in-memory storage is lost on restart")
    thread = f"{request.node.name}-{os.getpid()}"
    await ask("my name is Nimal", thread)
    await multi_agents.close_checkpointer()
    await multi_agents.get_checkpointer()
    await ask("what is my name?", thread)
    assert any("Nimal" in text for text in SEEN[-1])
