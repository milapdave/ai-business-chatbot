"""Business settings the owner edits in the admin panel (stored in the settings table)."""

import json

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Setting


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
    return BusinessSettings(
        business_name=get_settings().business_name,
        tagline="Salon · Spa · Shop",
        address="12 Harbour Street, Springfield",
        phone="+1 555 010 2000",
        welcome_message="Hi! I'm the virtual assistant. I can book or change appointments, place product orders and answer questions. What can I do for you today?",
        opening_hour=9,
        closing_hour=18,
        closed_weekdays=[6],
        concurrent_capacity=2,
        min_lead_minutes=60,
        max_days_ahead=90,
    ).model_dump(mode="json")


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
