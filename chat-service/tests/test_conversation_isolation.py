"""Each user and each conversation must be kept apart. No network or LLM needed."""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import jwt
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("GOOGLE_API_KEY", "test")
os.environ["REDIS_URL"] = ""
os.environ["ENABLE_MEMORY"] = "false"

from fastapi.testclient import TestClient  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

import main  # noqa: E402

SECRET = "test-secret-that-is-at-least-32-bytes"


def bearer(sub, secret=SECRET, **overrides):
    claims = {
        "sub": sub,
        "aud": "ai-travel",
        "iss": "https://your-issuer.example",
        "exp": time.time() + 60,
        **overrides,
    }
    claims = {k: v for k, v in claims.items() if v is not None}
    return {"Authorization": f"Bearer {jwt.encode(claims, secret, algorithm='HS256')}"}


@pytest.fixture
def seen(monkeypatch):
    """Records the state the agent receives for each message."""
    calls = []

    async def fake_agent(user_id, message, state, planner_call):
        calls.append(
            {
                "user_id": user_id,
                "conversation": state["current_thread_id"],
                "history": [m["message"] for m in state["history"]],
            }
        )
        return {"text": f"reply to {message}"}

    async def no_entities(message, history=None):
        return {}

    monkeypatch.setattr(main, "_invoke_agent", fake_agent)
    monkeypatch.setattr(main, "_extract_trip_entities", no_entities)
    monkeypatch.setenv("JWT_SECRET", SECRET)
    for name in ("JWT_ALG", "JWT_ISS", "JWT_AUD"):
        monkeypatch.delenv(name, raising=False)
    main.session_states.clear()
    main._seen_at.clear()
    return calls


@pytest.fixture
def client(seen):
    return TestClient(main.app)  # no lifespan: startup needs a database


def send(client, text, thread_id=None, headers=None):
    res = client.post(
        "/message", json={"message": text, "thread_id": thread_id}, headers=headers
    )
    assert res.status_code == 200, res.text
    return res.json()


@pytest.mark.parametrize("start", [None, "", "None"])
def test_guests_do_not_share_a_conversation(client, seen, start):
    a = send(client, "secret of A", start)
    b = send(client, "hello from B", start)
    assert a["thread_id"] != b["thread_id"]
    assert a["user_id"] != b["user_id"]
    assert seen[0]["conversation"] != seen[1]["conversation"]
    assert seen[1]["history"] == ["hello from B"]


def test_guest_continues_with_returned_thread_id(client, seen):
    first = send(client, "one")
    second = send(client, "two", first["thread_id"])
    assert second["thread_id"] == first["thread_id"]
    assert seen[1]["history"] == ["one", "reply to one", "two"]


def test_signed_in_users_are_separate_even_with_the_same_thread_id(client, seen):
    send(client, "secret of alice", "t1", bearer("alice"))
    bob = send(client, "hi from bob", "t1", bearer("bob"))
    guest = send(client, "hi from guest", "t1")
    assert bob["user_id"] == "bob"
    assert guest["user_id"] not in ("alice", "bob")
    assert len({c["conversation"] for c in seen}) == 3
    assert seen[1]["history"] == ["hi from bob"]
    assert seen[2]["history"] == ["hi from guest"]


def test_signed_in_user_continues_or_starts_a_thread(client, seen):
    first = send(client, "one", headers=bearer("alice"))
    assert send(client, "two", headers=bearer("alice"))["thread_id"] == first["thread_id"]
    fresh = send(client, "three", "None", bearer("alice"))
    assert fresh["thread_id"] != first["thread_id"]
    assert seen[2]["history"] == ["three"]


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer some_user_id"},
        {"Authorization": "Basic abc"},
        bearer("alice", secret="another-secret-that-is-32-bytes-long"),
        bearer("alice", exp=1),
        bearer("alice", aud="other"),
        bearer("alice", iss="other"),
        bearer(None),
        bearer("guest:t1"),
    ],
)
@pytest.mark.parametrize("path", ["/message", "/message/stream"])
def test_unverifiable_tokens_are_rejected(client, seen, headers, path):
    res = client.post(path, json={"message": "hi"}, headers=headers)
    assert res.status_code == 401
    assert seen == []


def test_tokens_are_rejected_when_no_secret_is_set(client, monkeypatch):
    monkeypatch.delenv("JWT_SECRET")
    token = bearer("alice", secret="dev-secret-change-me")
    assert client.post("/message", json={"message": "hi"}, headers=token).status_code == 401


def test_streaming_keeps_conversations_apart(client, monkeypatch):
    configs = []

    class FakeAgent:
        async def astream(self, _input, config):
            configs.append(config["configurable"])
            yield {"chat_agent": {"messages": [SimpleNamespace(content="ok")]}}

    async def no_followups(*args, **kwargs):
        return []

    monkeypatch.setitem(sys.modules, "multi_agents", SimpleNamespace(app=FakeAgent(), message_text=lambda m: m.content))
    monkeypatch.setattr("utility_funcs.generate_follow_up_queries", no_followups)

    returned = []
    for headers in (bearer("alice"), bearer("bob"), None):
        body = client.post(
            "/message/stream", json={"message": "hi", "thread_id": "t1"}, headers=headers
        ).text
        returned.append(json.loads(body.split("\n\n")[0].removeprefix("data: "))["thread_id"])
    assert returned == ["t1"] * 3
    assert len({c["thread_id"] for c in configs}) == 3


@pytest.mark.asyncio
async def test_extraction_cache_depends_on_history(monkeypatch):
    replies = iter(['{"destination": "Paris"}', '{"destination": "Tokyo"}'])

    class FakeModel:
        async def ainvoke(self, _prompt):
            return AIMessage(content=[{"type": "text", "text": next(replies)}])

    monkeypatch.setattr("multi_agents.model_chat", FakeModel())
    monkeypatch.setattr(main, "cache", main.Cache())

    def history(city):
        return [{"role": "user", "content": f"I am going to {city}"}]

    paris = await main._extract_trip_entities("yes, let's do that", history("Paris"))
    tokyo = await main._extract_trip_entities("yes, let's do that", history("Tokyo"))
    assert (paris["destination"], tokyo["destination"]) == ("Paris", "Tokyo")
