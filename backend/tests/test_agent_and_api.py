import json

import pytest
from fastapi.testclient import TestClient

from app import llm as llmmod
from app import main
from app.agent import AgentError, handle_message
from app.models import Conversation

from .conftest import FIXED_NOW, FakeLLM, call, make_ctx, say


def fixed_ctx(**kw):
    from app.tools import ToolContext

    return ToolContext(now=lambda: FIXED_NOW, **kw)


def test_agent_runs_tools_and_feeds_results_back(db, settings):
    fake = FakeLLM(
        [
            call("save_customer_details", {"name": "Alice Smith", "email": "alice@example.com", "phone": "5551234567"}, "c1"),
            call("create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"}, "c2"),
            lambda msgs: say(f"Booked! Ref {json.loads(msgs[-1]['content'])['booking']['reference']}"),
        ]
    )
    out = handle_message(db, settings, fake, "conv-agent-1", "Book a haircut tomorrow 10am, I'm Alice", ctx_factory=fixed_ctx)

    assert out.reply.startswith("Booked! Ref BK-")
    assert [a["tool"] for a in out.actions] == ["create_booking"]
    # Third LLM call saw: system, user, assistant(tool_calls), tool, assistant(tool_calls), tool
    roles = [m["role"] for m in fake.calls[2]]
    assert roles == ["system", "user", "assistant", "tool", "assistant", "tool"]
    assert fake.calls[2][2]["tool_calls"][0]["function"]["name"] == "save_customer_details"
    assert "Alice Smith" in fake.calls[2][0]["content"]  # system prompt now knows the customer


def test_agent_sends_gemini_thought_signatures_back(db, settings):
    sig = {"google": {"thought_signature": "abc123"}}
    first = call("list_services", {}, "c1")
    first["tool_calls"][0]["extra_content"] = sig
    fake = FakeLLM([first, say("Here they are."), say("Anything else?")])
    handle_message(db, settings, fake, "conv-agent-sig", "services?", ctx_factory=fixed_ctx)
    handle_message(db, settings, fake, "conv-agent-sig", "thanks", ctx_factory=fixed_ctx)
    for sent in fake.calls[1:]:  # same turn, and the next turn rebuilt from the database
        tool_call = next(m for m in sent if m.get("tool_calls"))["tool_calls"][0]
        assert tool_call["extra_content"] == sig


def test_agent_reports_tool_errors_to_model(db, settings):
    fake = FakeLLM([call("create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"}), say("I need your details first.")])
    out = handle_message(db, settings, fake, "conv-agent-2", "book me in", ctx_factory=fixed_ctx)
    tool_msg = fake.calls[1][-1]
    assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"])["ok"] is False
    assert out.actions == [] and out.reply == "I need your details first."


def test_agent_history_persists_across_turns(db, settings):
    fake = FakeLLM([say("Hi! How can I help?"), say("Sure.")])
    handle_message(db, settings, fake, "conv-agent-3", "hello", ctx_factory=fixed_ctx)
    handle_message(db, settings, fake, "conv-agent-3", "thanks", ctx_factory=fixed_ctx)
    assert [m["role"] for m in fake.calls[1]] == ["system", "user", "assistant", "user"]


def test_agent_stops_runaway_tool_loops(db, settings):
    fake = FakeLLM([call("list_services", {}, f"c{i}") for i in range(20)])
    out = handle_message(db, settings, fake, "conv-agent-4", "loop", ctx_factory=fixed_ctx)
    assert len(fake.calls) == settings.max_tool_rounds
    assert "longer than expected" in out.reply


def test_agent_wraps_llm_failures(db, settings):
    class Boom:
        def complete(self, *a):
            raise TimeoutError("network")

    with pytest.raises(AgentError):
        handle_message(db, settings, Boom(), "conv-agent-5", "hi", ctx_factory=fixed_ctx)


# --------------------------------------------------------------------------- HTTP API


@pytest.fixture
def client(db):
    main._hits.clear()
    with TestClient(main.app) as c:
        yield c
    llmmod.set_llm(None)


def test_chat_returns_503_when_ai_not_configured(client):
    llmmod.set_llm(None)
    r = client.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 503 and "API key" in r.json()["detail"]
    assert client.get("/api/health").json()["llm_configured"] is False


def test_chat_endpoint_and_history(client):
    llmmod.set_llm(FakeLLM([say("Hello there!")]))
    r = client.post("/api/chat", json={"message": "  hi  "})
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == "Hello there!" and body["customer"] is None and body["needs_human"] is False
    hist = client.get(f"/api/conversations/{body['conversation_id']}/messages").json()
    assert [(m["role"], m["content"]) for m in hist["messages"]] == [("user", "hi"), ("assistant", "Hello there!")]


def test_history_restores_confirmation_cards(client):
    from datetime import date, timedelta

    day = date.today() + timedelta(days=1)
    if day.weekday() == 6:
        day += timedelta(days=1)
    llmmod.set_llm(
        FakeLLM(
            [
                call("save_customer_details", {"name": "Alice Smith", "email": "alice@example.com", "phone": "5551234567"}, "c1"),
                call("create_booking", {"service_id": 1, "start_time": f"{day}T11:00"}, "c2"),
                say("Booked!"),
            ]
        )
    )
    body = client.post("/api/chat", json={"message": "book me"}).json()
    assert [a["tool"] for a in body["actions"]] == ["create_booking"]
    hist = client.get(f"/api/conversations/{body['conversation_id']}/messages").json()["messages"]
    assert hist[1]["content"] == "Booked!"
    assert hist[1]["actions"][0]["result"]["booking"]["reference"] == body["actions"][0]["result"]["booking"]["reference"]


def test_chat_input_validation(client):
    llmmod.set_llm(FakeLLM([]))
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 5000}).status_code == 422
    assert client.post("/api/chat", json={"message": "hi", "conversation_id": "../../etc"}).status_code == 422
    assert client.get("/api/conversations/nope-nope-nope/messages").status_code == 404


def test_chat_returns_502_on_llm_failure(client):
    class Boom:
        def complete(self, *a):
            raise RuntimeError("down")

    llmmod.set_llm(Boom())
    r = client.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 502 and "unavailable" in r.json()["detail"]


def test_rate_limit(client, settings):
    llmmod.set_llm(FakeLLM([say("ok")] * 100))
    codes = [client.post("/api/chat", json={"message": "hi"}).status_code for _ in range(settings.rate_limit_per_minute + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def test_public_config_comes_from_business_settings(client):
    cfg = client.get("/api/config").json()
    assert cfg["business_name"] == "Bloom Salon & Spa" and "closed Sun" in cfg["hours"]
    assert cfg["demo_login"] is None  # DEMO_MODE is off in tests
