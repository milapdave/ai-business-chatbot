"""Pydantic models that validate every argument the AI passes to a tool.

The model is never trusted: whatever it sends is parsed here first, and a
readable error is returned to it (and from there to the customer) if the input
is wrong.
"""

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

PHONE_RE = re.compile(r"^\+?[0-9]{7,15}$")


def normalize_phone(raw: str) -> str:
    cleaned = re.sub(r"[\s\-().]", "", raw or "")
    if not PHONE_RE.match(cleaned):
        raise ValueError("phone must contain 7-15 digits, optionally starting with +")
    return cleaned


class CustomerDetails(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not re.search(r"[A-Za-zÀ-ÿ]", v):
            raise ValueError("name must contain letters")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.lower()

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)


class AvailabilityArgs(BaseModel):
    service_id: int = Field(gt=0)
    date: date


class CreateBookingArgs(BaseModel):
    service_id: int = Field(gt=0)
    start_time: datetime
    notes: str = Field(default="", max_length=500)

    @field_validator("start_time")
    @classmethod
    def _naive(cls, v: datetime) -> datetime:
        return v.replace(tzinfo=None, second=0, microsecond=0)


class BookingRefArgs(BaseModel):
    reference: str = Field(min_length=4, max_length=16)

    @field_validator("reference")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class RescheduleArgs(BookingRefArgs):
    new_start_time: datetime

    @field_validator("new_start_time")
    @classmethod
    def _naive(cls, v: datetime) -> datetime:
        return v.replace(tzinfo=None, second=0, microsecond=0)


class SearchProductsArgs(BaseModel):
    query: str = Field(default="", max_length=100)


class OrderLine(BaseModel):
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(gt=0, le=50)

    @field_validator("sku")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class CreateOrderArgs(BaseModel):
    items: list[OrderLine] = Field(min_length=1, max_length=20)
    fulfillment: Literal["pickup", "delivery"] = "pickup"
    address: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def _address_for_delivery(self):
        if self.fulfillment == "delivery" and len(self.address.strip()) < 10:
            raise ValueError("a full delivery address is required for delivery orders")
        return self


class OrderRefArgs(BookingRefArgs):
    pass


class HandoffArgs(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
