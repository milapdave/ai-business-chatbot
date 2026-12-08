"""Business tools the AI can call: bookings, orders, customer details, handoff.

Each tool:
  * validates its arguments with a pydantic model (see validation.py),
  * runs against the database scoped to the current conversation's customer,
  * alerts the owner (admin panel + optional email) and emails the customer on changes,
  * returns a JSON-serialisable dict. Failures return {"ok": False, "error": ...}
    so the model can explain the problem and ask the customer to correct it.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from . import validation as v
from .business import get_business, hours_text
from .config import Settings, get_settings
from .models import Booking, Conversation, Customer, Order, OrderItem, Product, Service
from .notify import email_customer, notify_owner

log = logging.getLogger(__name__)

SLOT_STEP_MINUTES = 30


class ToolError(Exception):
    """A business-rule failure the customer should hear about."""


def business_now(settings: Settings) -> datetime:
    return datetime.now(ZoneInfo(settings.business_timezone)).replace(tzinfo=None, second=0, microsecond=0)


# Appointment times are stored in the business's local time (that's what customers book in).
# Record timestamps (created_at...) are stored in UTC and converted for display with these.
def to_local(dt_utc: datetime) -> datetime:
    return dt_utc.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(get_settings().business_timezone)).replace(tzinfo=None)


def to_utc(dt_local: datetime) -> datetime:
    return dt_local.replace(tzinfo=ZoneInfo(get_settings().business_timezone)).astimezone(timezone.utc).replace(tzinfo=None)


@dataclass
class ToolContext:
    db: Session
    conversation: Conversation
    settings: Settings
    now: Callable[[], datetime] = field(default=None)  # type: ignore[assignment]
    _biz: dict | None = None

    def __post_init__(self):
        if self.now is None:
            self.now = lambda: business_now(self.settings)

    @property
    def biz(self) -> dict:
        if self._biz is None:
            self._biz = get_business(self.db)
        return self._biz

    def require_customer(self) -> Customer:
        if self.conversation.customer is None:
            raise ToolError(
                "Customer details are missing. Ask for the customer's full name, email and phone, "
                "then call save_customer_details before trying again."
            )
        return self.conversation.customer


def money(cents: int) -> str:
    # Free services exist (table reservations, trial classes, diagnostics); "$0.00" reads like a mistake.
    return "Free" if cents == 0 else f"${cents / 100:,.2f}"


# --------------------------------------------------------------------------- shared rules


def get_service(db: Session, service_id: int) -> Service:
    service = db.get(Service, service_id)
    if not service or not service.active:
        raise ToolError(f"No service with id {service_id}. Call list_services to see valid ids.")
    return service


def _overlapping(db: Session, start: datetime, end: datetime, exclude_id: int | None = None) -> int:
    q = db.query(func.count(Booking.id)).filter(
        Booking.status == "confirmed", Booking.start_at < end, Booking.end_at > start
    )
    if exclude_id:
        q = q.filter(Booking.id != exclude_id)
    return q.scalar() or 0


def validate_slot(
    db: Session, biz: dict, now: datetime, service: Service, start: datetime, exclude_id: int | None = None, enforce_lead: bool = True
) -> datetime:
    """Check a start time against opening hours, notice period and capacity. Returns the end time."""
    end = start + timedelta(minutes=service.duration_minutes)
    lead = biz["min_lead_minutes"] if enforce_lead else 0
    if start < now + timedelta(minutes=lead):
        raise ToolError(f"That time is in the past or less than {lead} minutes away. Current time is {now:%Y-%m-%d %H:%M}.")
    if enforce_lead and start.date() > now.date() + timedelta(days=biz["max_days_ahead"]):
        raise ToolError(f"Bookings can only be made up to {biz['max_days_ahead']} days ahead.")
    if start.weekday() in biz["closed_weekdays"]:
        raise ToolError(f"We are closed on {start:%A}s. Opening hours: {hours_text(biz)}.")
    if start.minute % SLOT_STEP_MINUTES:
        raise ToolError("Appointments start on the hour or half hour.")
    opening = start.replace(hour=biz["opening_hour"], minute=0)
    closing = opening + timedelta(hours=biz["closing_hour"] - biz["opening_hour"])
    if start < opening or end > closing:
        raise ToolError(
            f"{service.name} takes {service.duration_minutes} min and must fit within opening hours "
            f"{biz['opening_hour']:02d}:00-{biz['closing_hour']:02d}:00."
        )
    if _overlapping(db, start, end, exclude_id) >= biz["concurrent_capacity"]:
        raise ToolError("That slot is fully booked. Call check_availability to offer other times.")
    return end


def booking_dict(b: Booking) -> dict:
    return {
        "reference": b.reference,
        "service": b.service.name,
        "start": b.start_at.strftime("%Y-%m-%d %H:%M"),
        "end": b.end_at.strftime("%H:%M"),
        "status": b.status,
        "price": money(b.service.price_cents),
        "notes": b.notes,
    }


def order_dict(o: Order) -> dict:
    return {
        "reference": o.reference,
        "status": o.status,
        "fulfillment": o.fulfillment,
        "address": o.address,
        "items": [
            {"sku": i.product.sku, "name": i.product.name, "quantity": i.quantity, "unit_price": money(i.unit_price_cents)}
            for i in o.items
        ],
        "total": money(o.total_cents),
        "placed_at": to_local(o.created_at).strftime("%Y-%m-%d %H:%M"),
    }


def restock(order: Order) -> None:
    for item in order.items:
        item.product.stock += item.quantity


# --------------------------------------------------------------------------- owner alerts / customer emails


def _when(b: Booking) -> str:
    return f"{b.start_at:%a %d %b %Y, %H:%M}"


def announce_booking(db: Session, b: Booking, kind: str) -> None:
    verb = {"booking_created": "New booking", "booking_rescheduled": "Booking moved", "booking_cancelled": "Booking cancelled"}[kind]
    notify_owner(
        db, kind, f"{verb}: {b.service.name}, {_when(b)}",
        f"{b.customer.name} ({b.customer.email}, {b.customer.phone}) · ref {b.reference}",
        f"bookings?ref={b.reference}",
    )
    subject = {"booking_created": "Booking confirmed", "booking_rescheduled": "Booking updated", "booking_cancelled": "Booking cancelled"}[kind]
    email_customer(
        db, b.customer.email, f"{subject} ({b.reference})",
        f"Hi {b.customer.name.split()[0]},\n\n{subject}: {b.service.name} on {_when(b)}.\nReference: {b.reference}\nPrice: {money(b.service.price_cents)}",
    )


def announce_order(db: Session, o: Order, kind: str) -> None:
    items = ", ".join(f"{i.quantity}x {i.product.name}" for i in o.items)
    verb = "New order" if kind == "order_created" else "Order cancelled"
    notify_owner(db, kind, f"{verb}: {money(o.total_cents)} ({o.fulfillment})", f"{o.customer.name} · {items} · ref {o.reference}", f"orders?ref={o.reference}")
    subject = "Order received" if kind == "order_created" else "Order cancelled"
    email_customer(db, o.customer.email, f"{subject} ({o.reference})", f"Hi {o.customer.name.split()[0]},\n\n{subject}: {items}.\nTotal: {money(o.total_cents)} · {o.fulfillment}\nReference: {o.reference}")


def _own_booking(ctx: ToolContext, reference: str) -> Booking:
    customer = ctx.require_customer()
    b = ctx.db.query(Booking).filter_by(reference=reference, customer_id=customer.id).first()
    if not b:
        raise ToolError(f"No booking {reference} found for {customer.email}.")
    return b


def _own_order(ctx: ToolContext, reference: str) -> Order:
    customer = ctx.require_customer()
    o = ctx.db.query(Order).filter_by(reference=reference, customer_id=customer.id).first()
    if not o:
        raise ToolError(f"No order {reference} found for {customer.email}.")
    return o


# --------------------------------------------------------------------------- tools


def get_business_info(ctx: ToolContext, _: None) -> dict:
    b = ctx.biz
    return {
        "name": b["business_name"],
        "address": b["address"],
        "phone": b["phone"],
        "opening_hours": hours_text(b),
        "current_local_time": ctx.now().strftime("%A %Y-%m-%d %H:%M"),
        "policies": {
            "bookings": f"Book at least {b['min_lead_minutes']} min ahead, up to {b['max_days_ahead']} days ahead. Free cancellation.",
            "orders": "Pickup in store or local delivery. Orders can be cancelled until they are ready or shipped.",
        },
    }


def list_services(ctx: ToolContext, _: None) -> dict:
    services = ctx.db.query(Service).filter_by(active=True).order_by(Service.id).all()
    return {
        "services": [
            {"id": s.id, "name": s.name, "description": s.description, "duration_minutes": s.duration_minutes, "price": money(s.price_cents)}
            for s in services
        ]
    }


def check_availability(ctx: ToolContext, args: v.AvailabilityArgs) -> dict:
    service = get_service(ctx.db, args.service_id)
    day = args.date
    slots: list[str] = []
    now = ctx.now()
    t = datetime.combine(day, datetime.min.time()).replace(hour=ctx.biz["opening_hour"])
    last_start = t + timedelta(hours=ctx.biz["closing_hour"] - ctx.biz["opening_hour"], minutes=-service.duration_minutes)
    while t <= last_start:
        try:
            validate_slot(ctx.db, ctx.biz, now, service, t)
            slots.append(t.strftime("%H:%M"))
        except ToolError:
            pass
        t += timedelta(minutes=SLOT_STEP_MINUTES)
    result: dict[str, Any] = {"service": service.name, "date": day.isoformat(), "available_start_times": slots}
    if not slots:
        result["note"] = "No availability that day. Suggest another date."
    return result


def save_customer_details(ctx: ToolContext, args: v.CustomerDetails) -> dict:
    db = ctx.db
    existing = db.query(Customer).filter_by(email=args.email).first()
    if existing:
        # Lightweight identity check: a returning customer must give the phone on file.
        if existing.phone != args.phone:
            raise ToolError(
                "That email is already registered with a different phone number. Ask the customer to "
                "confirm the phone number they used before."
            )
        existing.name = args.name
        customer = existing
        returning = True
    else:
        customer = Customer(name=args.name, email=args.email, phone=args.phone)
        db.add(customer)
        returning = False
    db.flush()
    ctx.conversation.customer = customer
    db.commit()
    return {"saved": True, "returning_customer": returning, "customer": {"name": customer.name, "email": customer.email, "phone": customer.phone}}


def create_booking(ctx: ToolContext, args: v.CreateBookingArgs) -> dict:
    customer = ctx.require_customer()
    service = get_service(ctx.db, args.service_id)
    end = validate_slot(ctx.db, ctx.biz, ctx.now(), service, args.start_time)
    booking = Booking(customer_id=customer.id, service_id=service.id, start_at=args.start_time, end_at=end, notes=args.notes.strip())
    ctx.db.add(booking)
    ctx.db.commit()
    ctx.db.refresh(booking)
    announce_booking(ctx.db, booking, "booking_created")
    return {"booked": True, "booking": booking_dict(booking)}


def list_my_bookings(ctx: ToolContext, _: None) -> dict:
    customer = ctx.require_customer()
    bookings = (
        ctx.db.query(Booking)
        .filter(Booking.customer_id == customer.id, Booking.start_at >= ctx.now() - timedelta(days=1))
        .order_by(Booking.start_at)
        .all()
    )
    return {"bookings": [booking_dict(b) for b in bookings]}


def reschedule_booking(ctx: ToolContext, args: v.RescheduleArgs) -> dict:
    booking = _own_booking(ctx, args.reference)
    if booking.status != "confirmed":
        raise ToolError(f"Booking {booking.reference} is {booking.status} and cannot be changed.")
    end = validate_slot(ctx.db, ctx.biz, ctx.now(), booking.service, args.new_start_time, exclude_id=booking.id)
    booking.start_at, booking.end_at = args.new_start_time, end
    ctx.db.commit()
    announce_booking(ctx.db, booking, "booking_rescheduled")
    return {"rescheduled": True, "booking": booking_dict(booking)}


def cancel_booking(ctx: ToolContext, args: v.BookingRefArgs) -> dict:
    booking = _own_booking(ctx, args.reference)
    if booking.status != "confirmed":
        raise ToolError(f"Booking {booking.reference} is already {booking.status}.")
    booking.status = "cancelled"
    ctx.db.commit()
    announce_booking(ctx.db, booking, "booking_cancelled")
    return {"cancelled": True, "booking": booking_dict(booking)}


def search_products(ctx: ToolContext, args: v.SearchProductsArgs) -> dict:
    q = ctx.db.query(Product).filter_by(active=True)
    term = args.query.strip()
    if term:
        like = f"%{term}%"
        q = q.filter(or_(Product.name.ilike(like), Product.description.ilike(like), Product.sku.ilike(like)))
    return {
        "products": [
            {"sku": p.sku, "name": p.name, "description": p.description, "price": money(p.price_cents), "in_stock": p.stock}
            for p in q.order_by(Product.id).limit(20)
        ]
    }


def create_order(ctx: ToolContext, args: v.CreateOrderArgs) -> dict:
    customer = ctx.require_customer()
    db = ctx.db
    wanted: dict[str, int] = {}
    for line in args.items:  # merge duplicate SKUs
        wanted[line.sku] = wanted.get(line.sku, 0) + line.quantity

    order = Order(customer_id=customer.id, fulfillment=args.fulfillment, address=args.address.strip())
    total = 0
    for sku, qty in wanted.items():
        product = db.query(Product).filter_by(sku=sku, active=True).first()
        if not product:
            raise ToolError(f"Unknown product SKU {sku}. Use search_products to find valid SKUs.")
        if product.stock < qty:
            raise ToolError(f"Only {product.stock} x {product.name} in stock (requested {qty}).")
        product.stock -= qty
        order.items.append(OrderItem(product=product, quantity=qty, unit_price_cents=product.price_cents))
        total += qty * product.price_cents
    order.total_cents = total
    db.add(order)
    db.commit()
    db.refresh(order)
    announce_order(db, order, "order_created")
    return {"ordered": True, "order": order_dict(order)}


def get_order_status(ctx: ToolContext, args: v.OrderRefArgs) -> dict:
    return {"order": order_dict(_own_order(ctx, args.reference))}


def list_my_orders(ctx: ToolContext, _: None) -> dict:
    customer = ctx.require_customer()
    orders = ctx.db.query(Order).filter_by(customer_id=customer.id).order_by(Order.id.desc()).limit(10).all()
    return {"orders": [order_dict(o) for o in orders]}


def cancel_order(ctx: ToolContext, args: v.OrderRefArgs) -> dict:
    order = _own_order(ctx, args.reference)
    if order.status != "confirmed":
        raise ToolError(f"Order {order.reference} is {order.status} and can no longer be cancelled.")
    restock(order)
    order.status = "cancelled"
    ctx.db.commit()
    announce_order(ctx.db, order, "order_cancelled")
    return {"cancelled": True, "order": order_dict(order)}


def request_human_handoff(ctx: ToolContext, args: v.HandoffArgs) -> dict:
    ctx.conversation.needs_human = True
    ctx.conversation.handoff_reason = args.reason
    ctx.db.commit()
    c = ctx.conversation.customer
    who = f"{c.name} ({c.email}, {c.phone})" if c else "A visitor (no contact details yet)"
    notify_owner(ctx.db, "handoff", "Customer asked for a person", f"{who}: {args.reason}", f"chats/{ctx.conversation.id}")
    return {"handoff_requested": True, "message": "A team member will follow up by email or phone within one business day."}


# --------------------------------------------------------------------------- registry


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable[[ToolContext, Any], dict]
    args_model: type[BaseModel] | None = None

    def spec(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": self.parameters}}


NO_ARGS = {"type": "object", "properties": {}}
REF = {"type": "object", "properties": {"reference": {"type": "string", "description": "Reference code, e.g. BK-ABC123"}}, "required": ["reference"]}
ORDER_REF = {"type": "object", "properties": {"reference": {"type": "string", "description": "Order reference, e.g. OR-ABC123"}}, "required": ["reference"]}

TOOLS: list[Tool] = [
    Tool("get_business_info", "Address, phone, opening hours, policies and the current local date/time. Call this before interpreting relative dates like 'tomorrow'.", NO_ARGS, get_business_info),
    Tool("list_services", "List bookable services with ids, durations and prices.", NO_ARGS, list_services),
    Tool(
        "check_availability",
        "List available start times for a service on a date.",
        {"type": "object", "properties": {"service_id": {"type": "integer"}, "date": {"type": "string", "description": "YYYY-MM-DD"}}, "required": ["service_id", "date"]},
        check_availability,
        v.AvailabilityArgs,
    ),
    Tool(
        "save_customer_details",
        "Validate and save the customer's name, email and phone, and attach them to this conversation. Required before booking or ordering.",
        {"type": "object", "properties": {"name": {"type": "string"}, "email": {"type": "string"}, "phone": {"type": "string"}}, "required": ["name", "email", "phone"]},
        save_customer_details,
        v.CustomerDetails,
    ),
    Tool(
        "create_booking",
        "Book an appointment. Only call after the customer has confirmed service, date and time.",
        {
            "type": "object",
            "properties": {
                "service_id": {"type": "integer"},
                "start_time": {"type": "string", "description": "Local time, YYYY-MM-DDTHH:MM"},
                "notes": {"type": "string", "description": "Optional notes from the customer"},
            },
            "required": ["service_id", "start_time"],
        },
        create_booking,
        v.CreateBookingArgs,
    ),
    Tool("list_my_bookings", "List the current customer's upcoming bookings.", NO_ARGS, list_my_bookings),
    Tool(
        "reschedule_booking",
        "Move one of the customer's bookings to a new start time.",
        {"type": "object", "properties": {"reference": {"type": "string"}, "new_start_time": {"type": "string", "description": "YYYY-MM-DDTHH:MM"}}, "required": ["reference", "new_start_time"]},
        reschedule_booking,
        v.RescheduleArgs,
    ),
    Tool("cancel_booking", "Cancel one of the customer's bookings. Confirm with the customer first.", REF, cancel_booking, v.BookingRefArgs),
    Tool(
        "search_products",
        "Search the product catalogue. Empty query lists everything.",
        {"type": "object", "properties": {"query": {"type": "string"}}},
        search_products,
        v.SearchProductsArgs,
    ),
    Tool(
        "create_order",
        "Place an order. Only call after the customer has confirmed items, quantities, fulfillment method and (for delivery) address.",
        {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {"type": "object", "properties": {"sku": {"type": "string"}, "quantity": {"type": "integer"}}, "required": ["sku", "quantity"]},
                },
                "fulfillment": {"type": "string", "enum": ["pickup", "delivery"]},
                "address": {"type": "string", "description": "Required for delivery"},
            },
            "required": ["items", "fulfillment"],
        },
        create_order,
        v.CreateOrderArgs,
    ),
    Tool("get_order_status", "Look up one of the customer's orders by reference.", ORDER_REF, get_order_status, v.OrderRefArgs),
    Tool("list_my_orders", "List the current customer's recent orders.", NO_ARGS, list_my_orders),
    Tool("cancel_order", "Cancel one of the customer's orders if it is not ready or shipped yet. Confirm with the customer first.", ORDER_REF, cancel_order, v.OrderRefArgs),
    Tool(
        "request_human_handoff",
        "Ask the team to follow up with the customer (complaints, refunds, anything you cannot do). The owner is alerted.",
        {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]},
        request_human_handoff,
        v.HandoffArgs,
    ),
]

TOOLS_BY_NAME = {t.name: t for t in TOOLS}


def tool_specs() -> list[dict]:
    return [t.spec() for t in TOOLS]


def _format_validation(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"]) or "input"
        parts.append(f"{loc}: {err['msg']}")
    return "Invalid input - " + "; ".join(parts)


def run_tool(ctx: ToolContext, name: str, raw_args: str | dict | None) -> dict:
    """Execute a tool call safely. Never raises; always returns a dict."""
    tool = TOOLS_BY_NAME.get(name)
    if not tool:
        return {"ok": False, "error": f"Unknown tool {name}"}
    try:
        data = json.loads(raw_args) if isinstance(raw_args, str) and raw_args.strip() else (raw_args or {})
        if not isinstance(data, dict):
            raise ValueError("arguments must be a JSON object")
    except (ValueError, json.JSONDecodeError):
        return {"ok": False, "error": "Arguments were not valid JSON."}
    try:
        args = tool.args_model.model_validate(data) if tool.args_model else None
        result = tool.fn(ctx, args)
        return {"ok": True, **result}
    except ValidationError as e:
        ctx.db.rollback()
        return {"ok": False, "error": _format_validation(e)}
    except ToolError as e:
        ctx.db.rollback()
        return {"ok": False, "error": str(e)}
    except Exception:  # noqa: BLE001 - never leak internals to the model
        ctx.db.rollback()
        log.exception("tool %s failed", name)
        return {"ok": False, "error": "Internal error while running this action. Apologise and offer a human handoff."}
