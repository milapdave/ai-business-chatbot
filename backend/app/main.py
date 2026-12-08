import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import db as dbmod
from .admin import router as admin_router
from .agent import AgentError, handle_message, transcript
from .auth import ensure_first_admin
from .business import get_business, hours_text
from .config import Settings, get_settings
from .llm import LLMNotConfigured, get_llm
from .models import Conversation, Customer
from .seed import init_db, load_demo_data
from .tools import business_now

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    with dbmod.SessionLocal() as db:
        init_db(dbmod.engine, db)
        ensure_first_admin(db)
        if s.demo_mode and not db.query(Customer).first():
            load_demo_data(db, business_now(s))
    yield


settings = get_settings()
app = FastAPI(title="AI Business Assistant", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_methods=["GET", "POST", "PUT", "PATCH"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(admin_router)


# --------------------------------------------------------------------------- dependencies

_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request, s: Settings = Depends(get_settings)) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= s.rate_limit_per_minute:
        raise HTTPException(429, "Too many messages. Please wait a moment and try again.")
    q.append(now)


# --------------------------------------------------------------------------- schemas


class ChatIn(BaseModel):
    message: str = Field(min_length=1)
    conversation_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{8,64}$")


class ChatOut(BaseModel):
    conversation_id: str
    reply: str
    actions: list[dict]
    customer: dict | None
    needs_human: bool


# --------------------------------------------------------------------------- public API


@app.get("/api/health")
def health(s: Settings = Depends(get_settings)):
    try:
        get_llm(s)
        llm_ok, detail = True, ""
    except LLMNotConfigured as e:
        llm_ok, detail = False, str(e)
    return {"status": "ok", "llm_configured": llm_ok, "llm_detail": detail, "provider": s.llm_provider}


@app.get("/api/config")
def public_config(db: Session = Depends(dbmod.get_db), s: Settings = Depends(get_settings)):
    biz = get_business(db)
    return {
        "business_name": biz["business_name"],
        "tagline": biz["tagline"],
        "address": biz["address"],
        "phone": biz["phone"],
        "hours": hours_text(biz),
        "welcome_message": biz["welcome_message"],
        "logo": biz["logo"],
        "hero_title": biz["hero_title"],
        "hero_text": biz["hero_text"],
        "highlights": biz["highlights"],
        "suggestions": biz["suggestions"] or ["What services do you offer?", "Book an appointment", "Where is my order?"],
        "demo_login": {"email": s.admin_email, "password": s.admin_password} if s.demo_mode else None,
    }


@app.post("/api/chat", response_model=ChatOut, dependencies=[Depends(rate_limit)])
def chat(body: ChatIn, db: Session = Depends(dbmod.get_db), s: Settings = Depends(get_settings)):
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "Message is empty.")
    if len(text) > s.max_user_message_chars:
        raise HTTPException(422, f"Message is too long (max {s.max_user_message_chars} characters).")
    try:
        llm = get_llm(s)
    except LLMNotConfigured as e:
        raise HTTPException(503, f"AI is not configured: {e}") from e

    conv_id = body.conversation_id or str(uuid.uuid4())
    try:
        result = handle_message(db, s, llm, conv_id, text)
    except AgentError as e:
        raise HTTPException(502, str(e)) from e

    conv = db.get(Conversation, conv_id)
    c = conv.customer
    return ChatOut(
        conversation_id=conv_id,
        reply=result.reply,
        actions=result.actions,
        customer={"name": c.name, "email": c.email} if c else None,
        needs_human=conv.needs_human,
    )


@app.get("/api/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str, db: Session = Depends(dbmod.get_db)):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    c = conv.customer
    return {"messages": transcript(conv), "customer": {"name": c.name, "email": c.email} if c else None, "needs_human": conv.needs_human}
