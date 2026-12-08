"""Admin panel API: everything here requires a signed-in admin (except /login)."""

import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from . import validation as v
from .agent import transcript
from .auth import bearer, create_session, current_admin, end_session, verify_password
from .business import BusinessSettings, get_business, save_business
from .config import Settings, get_settings
from .db import get_db
from .models import AdminUser, Booking, Conversation, Customer, Notification, Order, Product, Service, utcnow
from .templates import TEMPLATES
from .tools import (
    ToolError,
    announce_booking,
    announce_order,
    booking_dict,
    business_now,
    get_service,
    money,
    order_dict,
    restock,
    to_local,
    to_utc,
    validate_slot,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])
auth = [Depends(current_admin)]

# --------------------------------------------------------------------------- auth

_login_attempts: dict[str, deque] = defaultdict(deque)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


def _admin_out(a: AdminUser) -> dict:
    return {"id": a.id, "name": a.name, "email": a.email}


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    key = request.client.host if request.client else "unknown"
    q, now = _login_attempts[key], time.monotonic()
    while q and now - q[0] > 300:
        q.popleft()
    if len(q) >= 10:
        raise HTTPException(429, "Too many sign-in attempts. Try again in a few minutes.")
    q.append(now)
    admin = db.query(AdminUser).filter_by(email=body.email.strip().lower()).first()
    if not admin or not verify_password(body.password, admin.password_hash):
        raise HTTPException(401, "Wrong email or password.")
    return {"token": create_session(db, admin), "admin": _admin_out(admin)}


@router.post("/logout")
def logout(token: str = Depends(bearer), db: Session = Depends(get_db)):
    end_session(db, token)
    return {"ok": True}


@router.get("/me")
def me(admin: AdminUser = Depends(current_admin), db: Session = Depends(get_db)):
    return {"admin": _admin_out(admin), "business_name": get_business(db)["business_name"]}


# --------------------------------------------------------------------------- dashboard


def _customer_out(c: Customer | None) -> dict | None:
    return {"id": c.id, "name": c.name, "email": c.email, "phone": c.phone} if c else None


def _booking_out(b: Booking) -> dict:
    return {
        "id": b.id,
        **booking_dict(b),
        "date": b.start_at.strftime("%Y-%m-%d"),
        "time": b.start_at.strftime("%H:%M"),
        "duration_minutes": b.service.duration_minutes,
        "service_id": b.service_id,
        "customer": _customer_out(b.customer),
        "created_at": to_local(b.created_at).strftime("%Y-%m-%d %H:%M"),
    }


def _order_out(o: Order) -> dict:
    return {"id": o.id, **order_dict(o), "customer": _customer_out(o.customer)}


def _notification_out(n: Notification) -> dict:
    return {"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link, "read": n.read, "at": to_local(n.created_at).strftime("%Y-%m-%d %H:%M")}


@router.get("/overview", dependencies=auth)
def overview(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    now = business_now(s)
    today = now.date()
    day_start = datetime.combine(today, datetime.min.time())
    confirmed = Booking.status.in_(["confirmed", "completed"])

    todays = (
        db.query(Booking)
        .filter(Booking.start_at >= day_start, Booking.start_at < day_start + timedelta(days=1), Booking.status != "cancelled")
        .order_by(Booking.start_at)
        .all()
    )
    upcoming_week = db.query(func.count(Booking.id)).filter(Booking.status == "confirmed", Booking.start_at >= now, Booking.start_at < now + timedelta(days=7)).scalar()
    since = day_start - timedelta(days=29)
    order_rev = db.query(func.coalesce(func.sum(Order.total_cents), 0)).filter(Order.created_at >= to_utc(since), Order.status != "cancelled").scalar()
    booking_rev = (
        db.query(func.coalesce(func.sum(Service.price_cents), 0))
        .join(Booking, Booking.service_id == Service.id)
        .filter(Booking.start_at >= since, Booking.start_at <= now, confirmed)
        .scalar()
    )
    new_customers = db.query(func.count(Customer.id)).filter(Customer.created_at >= to_utc(since)).scalar()
    open_orders = db.query(func.count(Order.id)).filter(Order.status.in_(["confirmed", "ready"])).scalar()
    followups = db.query(func.count(Conversation.id)).filter_by(needs_human=True).scalar()

    # Last 14 days: bookings made by day (by appointment date) and order revenue by day.
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    first = datetime.combine(days[0], datetime.min.time())
    per_day_bookings = defaultdict(int)
    for (start,) in db.query(Booking.start_at).filter(Booking.start_at >= first, Booking.start_at < day_start + timedelta(days=1), Booking.status != "cancelled"):
        per_day_bookings[start.date()] += 1
    per_day_revenue = defaultdict(int)
    for created, total in db.query(Order.created_at, Order.total_cents).filter(Order.created_at >= to_utc(first), Order.status != "cancelled"):
        per_day_revenue[to_local(created).date()] += total

    recent = db.query(Notification).order_by(Notification.id.desc()).limit(8).all()
    return {
        "now": now.strftime("%Y-%m-%d %H:%M"),
        "stats": {
            "today_bookings": len(todays),
            "upcoming_week": upcoming_week,
            "revenue_30d": money(order_rev + booking_rev),
            "new_customers_30d": new_customers,
            "open_orders": open_orders,
            "followups": followups,
        },
        "today": [_booking_out(b) for b in todays],
        "series": [{"date": d.isoformat(), "bookings": per_day_bookings[d], "revenue": per_day_revenue[d] / 100} for d in days],
        "recent": [_notification_out(n) for n in recent],
    }


# --------------------------------------------------------------------------- notifications


@router.get("/notifications", dependencies=auth)
def notifications(after_id: int = 0, limit: int = 30, db: Session = Depends(get_db)):
    q = db.query(Notification)
    if after_id:
        q = q.filter(Notification.id > after_id)
    items = q.order_by(Notification.id.desc()).limit(min(limit, 100)).all()
    unread = db.query(func.count(Notification.id)).filter_by(read=False).scalar()
    latest = db.query(func.max(Notification.id)).scalar() or 0
    return {"items": [_notification_out(n) for n in items], "unread": unread, "latest_id": latest}


@router.post("/notifications/read", dependencies=auth)
def mark_read(ids: list[int] | None = None, db: Session = Depends(get_db)):
    q = db.query(Notification).filter_by(read=False)
    if ids:
        q = q.filter(Notification.id.in_(ids))
    q.update({"read": True}, synchronize_session=False)
    db.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- bookings


@router.get("/bookings", dependencies=auth)
def list_bookings(
    view: str = "upcoming",  # upcoming | today | past | all
    status: str = "",
    q: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    s: Settings = Depends(get_settings),
):
    now = business_now(s)
    day_start = datetime.combine(now.date(), datetime.min.time())
    query = db.query(Booking).join(Customer).join(Service)
    order = Booking.start_at.asc()
    if view == "upcoming":
        query = query.filter(Booking.start_at >= day_start)
    elif view == "today":
        query = query.filter(Booking.start_at >= day_start, Booking.start_at < day_start + timedelta(days=1))
    elif view == "past":
        query, order = query.filter(Booking.start_at < day_start), Booking.start_at.desc()
    else:
        order = Booking.start_at.desc()
    if date_from:
        query = query.filter(Booking.start_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.filter(Booking.start_at < datetime.combine(date_to + timedelta(days=1), datetime.min.time()))
    if status:
        query = query.filter(Booking.status == status)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Booking.reference.ilike(like), Customer.name.ilike(like), Customer.email.ilike(like), Customer.phone.ilike(like), Service.name.ilike(like)))
    return {"bookings": [_booking_out(b) for b in query.order_by(order).limit(300).all()]}


class BookingCreateIn(BaseModel):
    customer: v.CustomerDetails
    service_id: int
    start_time: datetime
    notes: str = Field(default="", max_length=500)


def _find_or_create_customer(db: Session, details: v.CustomerDetails) -> Customer:
    c = db.query(Customer).filter_by(email=details.email).first()
    if c:
        c.name, c.phone = details.name, details.phone
    else:
        c = Customer(name=details.name, email=details.email, phone=details.phone)
        db.add(c)
    db.flush()
    return c


@router.post("/bookings", dependencies=auth)
def create_booking_admin(body: BookingCreateIn, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    """For phone / walk-in bookings entered by staff (no minimum notice)."""
    start = body.start_time.replace(tzinfo=None, second=0, microsecond=0)
    try:
        service = get_service(db, body.service_id)
        end = validate_slot(db, get_business(db), business_now(s), service, start, enforce_lead=False)
    except ToolError as e:
        raise HTTPException(422, str(e)) from e
    customer = _find_or_create_customer(db, body.customer)
    b = Booking(customer_id=customer.id, service_id=service.id, start_at=start, end_at=end, notes=body.notes.strip())
    db.add(b)
    db.commit()
    db.refresh(b)
    announce_booking(db, b, "booking_created")
    return _booking_out(b)


class BookingPatch(BaseModel):
    status: str | None = None  # completed | no_show | cancelled
    start_time: datetime | None = None
    notes: str | None = Field(default=None, max_length=500)


BOOKING_TRANSITIONS = {"confirmed": {"completed", "no_show", "cancelled"}, "completed": set(), "no_show": {"completed"}, "cancelled": set()}


@router.patch("/bookings/{booking_id}", dependencies=auth)
def update_booking(booking_id: int, body: BookingPatch, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    b = db.get(Booking, booking_id)
    if not b:
        raise HTTPException(404, "Booking not found")
    if body.notes is not None:
        b.notes = body.notes.strip()
    if body.start_time is not None:
        if b.status != "confirmed":
            raise HTTPException(422, f"A {b.status} booking cannot be moved.")
        start = body.start_time.replace(tzinfo=None, second=0, microsecond=0)
        try:
            b.end_at = validate_slot(db, get_business(db), business_now(s), b.service, start, exclude_id=b.id, enforce_lead=False)
        except ToolError as e:
            raise HTTPException(422, str(e)) from e
        b.start_at = start
        db.commit()
        announce_booking(db, b, "booking_rescheduled")
    if body.status and body.status != b.status:
        if body.status not in BOOKING_TRANSITIONS.get(b.status, set()):
            raise HTTPException(422, f"Cannot change a {b.status} booking to {body.status}.")
        b.status = body.status
        db.commit()
        if body.status == "cancelled":
            announce_booking(db, b, "booking_cancelled")
    db.commit()
    return _booking_out(b)


# --------------------------------------------------------------------------- orders

ORDER_TRANSITIONS = {
    "confirmed": {"ready", "shipped", "completed", "cancelled"},
    "ready": {"completed", "cancelled"},
    "shipped": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


@router.get("/orders", dependencies=auth)
def list_orders(status: str = "", q: str = "", db: Session = Depends(get_db)):
    query = db.query(Order).join(Customer)
    if status == "open":
        query = query.filter(Order.status.in_(["confirmed", "ready", "shipped"]))
    elif status:
        query = query.filter(Order.status == status)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Order.reference.ilike(like), Customer.name.ilike(like), Customer.email.ilike(like)))
    return {"orders": [_order_out(o) for o in query.order_by(Order.id.desc()).limit(300).all()]}


class OrderPatch(BaseModel):
    status: str


@router.patch("/orders/{order_id}", dependencies=auth)
def update_order(order_id: int, body: OrderPatch, db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(404, "Order not found")
    if body.status not in ORDER_TRANSITIONS.get(o.status, set()):
        raise HTTPException(422, f"Cannot change a {o.status} order to {body.status}.")
    if body.status == "cancelled":
        restock(o)
    o.status = body.status
    db.commit()
    if body.status == "cancelled":
        announce_order(db, o, "order_cancelled")
    elif body.status in ("ready", "shipped"):
        from .notify import email_customer

        msg = "is ready for pickup" if body.status == "ready" else "has been shipped"
        email_customer(db, o.customer.email, f"Order {o.reference} {msg}", f"Hi {o.customer.name.split()[0]},\n\nYour order {o.reference} {msg}.")
    return _order_out(o)


# --------------------------------------------------------------------------- customers


@router.get("/customers", dependencies=auth)
def list_customers(q: str = "", db: Session = Depends(get_db)):
    query = db.query(Customer)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Customer.name.ilike(like), Customer.email.ilike(like), Customer.phone.ilike(like)))
    customers = query.order_by(Customer.created_at.desc()).limit(300).all()
    ids = [c.id for c in customers]
    bookings = dict(db.query(Booking.customer_id, func.count(Booking.id)).filter(Booking.customer_id.in_(ids)).group_by(Booking.customer_id).all())
    orders = dict(db.query(Order.customer_id, func.count(Order.id)).filter(Order.customer_id.in_(ids)).group_by(Order.customer_id).all())
    spent = dict(
        db.query(Order.customer_id, func.sum(Order.total_cents)).filter(Order.customer_id.in_(ids), Order.status != "cancelled").group_by(Order.customer_id).all()
    )
    return {
        "customers": [
            {**_customer_out(c), "since": to_local(c.created_at).strftime("%Y-%m-%d"), "bookings": bookings.get(c.id, 0), "orders": orders.get(c.id, 0), "spent": money(spent.get(c.id) or 0)}
            for c in customers
        ]
    }


@router.get("/customers/{customer_id}", dependencies=auth)
def customer_detail(customer_id: int, db: Session = Depends(get_db)):
    c = db.get(Customer, customer_id)
    if not c:
        raise HTTPException(404, "Customer not found")
    bookings = db.query(Booking).filter_by(customer_id=c.id).order_by(Booking.start_at.desc()).all()
    orders = db.query(Order).filter_by(customer_id=c.id).order_by(Order.id.desc()).all()
    chats = db.query(Conversation).filter_by(customer_id=c.id).order_by(Conversation.updated_at.desc()).all()
    return {
        "customer": {**_customer_out(c), "since": to_local(c.created_at).strftime("%Y-%m-%d")},
        "bookings": [_booking_out(b) for b in bookings],
        "orders": [_order_out(o) for o in orders],
        "chats": [{"id": ch.id, "updated_at": to_local(ch.updated_at).strftime("%Y-%m-%d %H:%M")} for ch in chats],
    }


# --------------------------------------------------------------------------- chats (read-only transcripts)


@router.get("/chats", dependencies=auth)
def list_chats(followup: bool = False, q: str = "", db: Session = Depends(get_db)):
    query = db.query(Conversation).outerjoin(Customer)
    if followup:
        query = query.filter(Conversation.needs_human.is_(True))
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Customer.name.ilike(like), Customer.email.ilike(like)))
    out = []
    for conv in query.order_by(Conversation.updated_at.desc()).limit(200).all():
        visible = [m for m in conv.messages if m.role in ("user", "assistant") and m.content and not m.tool_calls]
        if not visible:
            continue
        last = visible[-1]
        out.append(
            {
                "id": conv.id,
                "customer": _customer_out(conv.customer),
                "needs_human": conv.needs_human,
                "handoff_reason": conv.handoff_reason,
                "messages": len(visible),
                "preview": last.content[:140],
                "updated_at": to_local(conv.updated_at).strftime("%Y-%m-%d %H:%M"),
            }
        )
    return {"chats": out}


@router.get("/chats/{conversation_id}", dependencies=auth)
def chat_detail(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Chat not found")
    return {
        "id": conv.id,
        "customer": _customer_out(conv.customer),
        "needs_human": conv.needs_human,
        "handoff_reason": conv.handoff_reason,
        "messages": transcript(conv),
    }


@router.post("/chats/{conversation_id}/resolve", dependencies=auth)
def resolve_chat(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Chat not found")
    conv.needs_human = False
    db.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- catalogue


class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    duration_minutes: int = Field(ge=15, le=480)
    price: float = Field(ge=0, le=100000)
    active: bool = True


class ProductIn(BaseModel):
    sku: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    price: float = Field(ge=0, le=100000)
    stock: int = Field(ge=0, le=1_000_000)
    active: bool = True


def _service_out(sv: Service) -> dict:
    return {"id": sv.id, "name": sv.name, "description": sv.description, "duration_minutes": sv.duration_minutes, "price": sv.price_cents / 100, "active": sv.active}


def _product_out(p: Product) -> dict:
    return {"id": p.id, "sku": p.sku, "name": p.name, "description": p.description, "price": p.price_cents / 100, "stock": p.stock, "active": p.active}


@router.get("/services", dependencies=auth)
def list_services_admin(db: Session = Depends(get_db)):
    return {"services": [_service_out(sv) for sv in db.query(Service).order_by(Service.id)]}


@router.post("/services", dependencies=auth)
def create_service(body: ServiceIn, db: Session = Depends(get_db)):
    if db.query(Service).filter(func.lower(Service.name) == body.name.strip().lower()).first():
        raise HTTPException(422, "A service with that name already exists.")
    sv = Service(name=body.name.strip(), description=body.description.strip(), duration_minutes=body.duration_minutes, price_cents=round(body.price * 100), active=body.active)
    db.add(sv)
    db.commit()
    return _service_out(sv)


@router.put("/services/{service_id}", dependencies=auth)
def update_service(service_id: int, body: ServiceIn, db: Session = Depends(get_db)):
    sv = db.get(Service, service_id)
    if not sv:
        raise HTTPException(404, "Service not found")
    clash = db.query(Service).filter(func.lower(Service.name) == body.name.strip().lower(), Service.id != service_id).first()
    if clash:
        raise HTTPException(422, "A service with that name already exists.")
    sv.name, sv.description, sv.duration_minutes = body.name.strip(), body.description.strip(), body.duration_minutes
    sv.price_cents, sv.active = round(body.price * 100), body.active
    db.commit()
    return _service_out(sv)


@router.get("/products", dependencies=auth)
def list_products_admin(db: Session = Depends(get_db)):
    return {"products": [_product_out(p) for p in db.query(Product).order_by(Product.id)]}


@router.post("/products", dependencies=auth)
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    sku = body.sku.strip().upper()
    if db.query(Product).filter_by(sku=sku).first():
        raise HTTPException(422, "A product with that SKU already exists.")
    p = Product(sku=sku, name=body.name.strip(), description=body.description.strip(), price_cents=round(body.price * 100), stock=body.stock, active=body.active)
    db.add(p)
    db.commit()
    return _product_out(p)


@router.put("/products/{product_id}", dependencies=auth)
def update_product(product_id: int, body: ProductIn, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    sku = body.sku.strip().upper()
    if db.query(Product).filter(Product.sku == sku, Product.id != product_id).first():
        raise HTTPException(422, "A product with that SKU already exists.")
    p.sku, p.name, p.description = sku, body.name.strip(), body.description.strip()
    p.price_cents, p.stock, p.active = round(body.price * 100), body.stock, body.active
    db.commit()
    return _product_out(p)


# --------------------------------------------------------------------------- settings


@router.get("/settings", dependencies=auth)
def read_settings(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return {"settings": get_business(db), "email_configured": bool(s.smtp_host), "demo_mode": s.demo_mode}


@router.put("/settings", dependencies=auth)
def write_settings(body: dict, db: Session = Depends(get_db)):
    try:
        new = BusinessSettings.model_validate(body)
    except ValidationError as e:
        msg = "; ".join(f"{'.'.join(str(x) for x in err['loc']) or 'settings'}: {err['msg']}" for err in e.errors())
        raise HTTPException(422, msg) from e
    return {"settings": save_business(db, new)}


@router.post("/demo-data", dependencies=auth)
def demo_data(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    if not s.demo_mode:
        raise HTTPException(403, "Demo data is only available when DEMO_MODE is on.")
    from .seed import load_demo_data

    return load_demo_data(db, business_now(s), reset=True)


# --------------------------------------------------------------------------- industry templates


def _template_blocker(db: Session, s: Settings) -> str | None:
    """Why a template can't be applied right now (None if it can)."""
    if s.demo_mode:
        return None
    if db.query(Booking).first() or db.query(Order).first():
        return "Templates replace your services and products, so they can only be used before the first booking or order."
    return None


@router.get("/templates", dependencies=auth)
def list_templates(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    return {
        "current": get_business(db)["industry"],
        "demo_mode": s.demo_mode,
        "blocked": _template_blocker(db, s),
        "templates": [
            {
                "id": tid,
                "label": t["label"],
                "summary": t["summary"],
                "logo": t["site"]["logo"],
                "business_name": t["settings"]["business_name"],
                "services": [name for name, *_ in t["services"]],
                "products": len(t["products"]),
            }
            for tid, t in TEMPLATES.items()
        ],
    }


@router.post("/templates/{template_id}/apply", dependencies=auth)
def use_template(template_id: str, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    if template_id not in TEMPLATES:
        raise HTTPException(404, "Unknown template")
    if reason := _template_blocker(db, s):
        raise HTTPException(409, reason)
    from .seed import apply_template

    return apply_template(db, template_id, business_now(s), with_demo_data=s.demo_mode)
