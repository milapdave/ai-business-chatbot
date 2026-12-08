"""Business settings the owner edits in the admin panel (stored in the settings table)."""

import json

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Setting
from .templates import DEFAULT_TEMPLATE, get_template, template_business


class BusinessSettings(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    tagline: str = Field(default="", max_length=200)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)
    welcome_message: str = Field(min_length=5, max_length=500)
    opening_hour: int = Field(ge=0, le=23)
    closing_hour: int = Field(ge=1, le=24)
    closed_weekdays: list[int] = Field(default_factory=list)  # 0 = Monday ... 6 = Sunday
    concurrent_capacity: int = Field(ge=1, le=50)  # bookings that may overlap (e.g. number of staff)
    min_lead_minutes: int = Field(ge=0, le=7 * 24 * 60)
    max_days_ahead: int = Field(ge=1, le=365)
    notify_email: EmailStr | None = None  # owner's email for new booking / order alerts
    extra_instructions: str = Field(default="", max_length=2000)  # extra rules for the AI

    # Public website and chat
    industry: str = Field(default="custom", max_length=40)  # template this setup started from
    logo: str = Field(default="✿", max_length=4)
    hero_title: str = Field(default="", max_length=120)
    hero_text: str = Field(default="", max_length=400)
    highlights: list[tuple[str, str]] = Field(default_factory=list, max_length=6)  # (bold part, rest)
    suggestions: list[str] = Field(default_factory=list, max_length=6)  # quick-reply buttons in the chat

    @field_validator("suggestions")
    @classmethod
    def _suggestions(cls, v: list[str]) -> list[str]:
        v = [s.strip() for s in v if s.strip()]
        if any(len(s) > 80 for s in v):
            raise ValueError("each suggestion must be 80 characters or fewer")
        return v

    @field_validator("highlights")
    @classmethod
    def _highlights(cls, v: list[tuple[str, str]]) -> list[tuple[str, str]]:
        v = [(a.strip(), b.strip()) for a, b in v if a.strip()]
        if any(len(a) + len(b) > 100 for a, b in v):
            raise ValueError("each highlight must be 100 characters or fewer")
        return v

    @field_validator("closed_weekdays")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("weekdays must be 0 (Mon) to 6 (Sun)")
        return sorted(set(v))

    @field_validator("notify_email", mode="before")
    @classmethod
    def _blank_email(cls, v):
        return v or None

    @model_validator(mode="after")
    def _hours(self):
        if self.closing_hour <= self.opening_hour:
            raise ValueError("closing hour must be after opening hour")
        if len(self.closed_weekdays) == 7:
            raise ValueError("the business must be open at least one day")
        return self


def defaults() -> dict:
    """Settings before the owner saves anything: the starter industry template."""
    tid = get_settings().starter_template
    return BusinessSettings(**template_business(tid if get_template(tid) else DEFAULT_TEMPLATE)).model_dump(mode="json")


def get_business(db: Session) -> dict:
    data = defaults()
    for row in db.query(Setting).all():
        if row.key in data:
            data[row.key] = json.loads(row.value)
    return data


def save_business(db: Session, new: BusinessSettings) -> dict:
    for key, value in new.model_dump(mode="json").items():
        row = db.get(Setting, key)
        if row:
            row.value = json.dumps(value)
        else:
            db.add(Setting(key=key, value=json.dumps(value)))
    db.commit()
    return get_business(db)


WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def hours_text(biz: dict) -> str:
    open_days = [WEEKDAYS[i] for i in range(7) if i not in biz["closed_weekdays"]]
    closed = [WEEKDAYS[i] for i in biz["closed_weekdays"]]
    text = f"{', '.join(open_days)} {biz['opening_hour']:02d}:00-{biz['closing_hour']:02d}:00"
    return text + (f", closed {', '.join(closed)}" if closed else "")
