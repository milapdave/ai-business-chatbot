import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

# Configure an isolated database and settings *before* the app is imported.
_tmp = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["ADMIN_EMAIL"] = "owner@test.example"
os.environ["ADMIN_PASSWORD"] = "correct-horse"
os.environ["DEMO_MODE"] = "false"
os.environ["BUSINESS_TIMEZONE"] = "UTC"
os.environ["SMTP_HOST"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "openai"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db as dbmod  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import Base  # noqa: E402
from app.models import Conversation  # noqa: E402
from app.seed import init_db  # noqa: E402
from app.tools import ToolContext  # noqa: E402

FIXED_NOW = datetime(2026, 12, 7, 10, 0)  # a Monday, 10:00


@pytest.fixture
def db():
    Base.metadata.drop_all(bind=dbmod.engine)
    s = dbmod.SessionLocal()
    init_db(dbmod.engine, s)
    yield s
    s.close()


@pytest.fixture
def settings():
    return get_settings()


def make_ctx(db, settings, conv_id="conv-test-1"):
    conv = db.get(Conversation, conv_id)
    if conv is None:
        conv = Conversation(id=conv_id)
        db.add(conv)
        db.commit()
    return ToolContext(db=db, conversation=conv, settings=settings, now=lambda: FIXED_NOW)


@pytest.fixture
def ctx(db, settings):
    return make_ctx(db, settings)


class FakeLLM:
    """Replays scripted assistant turns and records what it was sent."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.calls: list[list[dict]] = []

    def complete(self, messages, tools):
        self.calls.append(messages)
        if not self.turns:
            return {"content": "(no more scripted turns)", "tool_calls": []}
        turn = self.turns.pop(0)
        return turn(messages) if callable(turn) else turn


def say(text):
    return {"content": text, "tool_calls": []}


def call(name, arguments, id="call_1"):
    import json

    return {"content": "", "tool_calls": [{"id": id, "name": name, "arguments": json.dumps(arguments)}]}
