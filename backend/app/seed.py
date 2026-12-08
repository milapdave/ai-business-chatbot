"""Creates tables, loads the starting catalogue, and (in demo mode) realistic sample activity."""

import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .business import BusinessSettings, get_business, save_business
from .db import Base
from .models import Booking, Conversation, Customer, Message, Notification, Order, OrderItem, Product, Service
from .templates import DEFAULT_TEMPLATE, get_template, template_business
from .tools import money, to_utc

DIGITAL_STOCK = 999  # products stocked at this level or above are digital (gift cards, class packs)


def _active_template(db: Session) -> dict:
    return get_template(get_business(db)["industry"]) or get_template(DEFAULT_TEMPLATE)


def _add_catalog(db: Session, t: dict) -> None:
    db.add_all(Service(name=n, description=d, duration_minutes=m, price_cents=p) for n, d, m, p in t["services"])
    db.add_all(Product(sku=s, name=n, description=d, price_cents=p, stock=q) for s, n, d, p, q in t["products"])


def init_db(engine, db: Session) -> None:
    Base.metadata.create_all(bind=engine)
    t = _active_template(db)
    if not db.query(Service).first():
        db.add_all(Service(name=n, description=d, duration_minutes=m, price_cents=p) for n, d, m, p in t["services"])
    if not db.query(Product).first():
        db.add_all(Product(sku=s, name=n, description=d, price_cents=p, stock=q) for s, n, d, p, q in t["products"])
    db.commit()


def apply_template(db: Session, template_id: str, now: datetime, with_demo_data: bool) -> dict:
    """Switch the business to an industry template: details, website text, services and products.

    With demo data (demo mode) every customer, booking, order and chat is replaced with matching samples.
    Without it, callers must make sure there are no bookings or orders yet: the old catalogue is deleted."""
    t = get_template(template_id)
    if t is None:
        raise KeyError(template_id)
    keep_email = get_business(db)["notify_email"]
    if with_demo_data:
        for model in (Notification, Message, Conversation, OrderItem, Order, Booking, Customer):
            db.query(model).delete()
    db.query(Service).delete()
    db.query(Product).delete()
    _add_catalog(db, t)
    save_business(db, BusinessSettings(**template_business(template_id), notify_email=keep_email))  # commits
    result = {"template": template_id, "business_name": t["settings"]["business_name"]}
    if with_demo_data:
        result |= load_demo_data(db, now)
    return result


# --------------------------------------------------------------------------- demo data

DEMO_CUSTOMERS = [
    ("Emma Johnson", "emma.johnson@example.com", "+15550101001"),
    ("Liam Patel", "liam.patel@example.com", "+15550101002"),
    ("Sofia Garcia", "sofia.garcia@example.com", "+15550101003"),
    ("Noah Kim", "noah.kim@example.com", "+15550101004"),
    ("Ava Thompson", "ava.thompson@example.com", "+15550101005"),
    ("Lucas Martin", "lucas.martin@example.com", "+15550101006"),
    ("Mia Chen", "mia.chen@example.com", "+15550101007"),
    ("Ethan Brooks", "ethan.brooks@example.com", "+15550101008"),
]

def _clear_activity(db: Session) -> None:
    for model in (Notification, Message, Conversation, OrderItem, Order, Booking, Customer):
        db.query(model).delete()
    stock = {sku: qty for sku, _, _, _, qty in _active_template(db)["products"]}
    for p in db.query(Product).all():
        if p.sku in stock:
            p.stock = stock[p.sku]
    db.commit()


def load_demo_data(db: Session, now: datetime, reset: bool = False) -> dict:
    """Fill the database with two weeks of believable activity for demos.

    `now` is business-local time; record timestamps are stored in UTC like real ones."""
    if reset:
        _clear_activity(db)
    rng = random.Random(42)
    biz = get_business(db)
    chats = _active_template(db)["chats"]
    services = db.query(Service).filter_by(active=True).all()
    products = db.query(Product).filter(Product.active.is_(True), Product.stock < DIGITAL_STOCK).all()

    customers = []
    for i, (name, email, phone) in enumerate(DEMO_CUSTOMERS):
        c = Customer(name=name, email=email, phone=phone, created_at=to_utc(now - timedelta(days=40 - i * 4)))
        db.add(c)
        customers.append(c)
    db.flush()

    today = now.date()
    bookings = []
    for offset in range(-13, 7):
        day = today + timedelta(days=offset)
        if day.weekday() in biz["closed_weekdays"]:
            continue
        hours = rng.sample(range(biz["opening_hour"], biz["closing_hour"] - 2), k=min(rng.randint(2, 4), biz["closing_hour"] - biz["opening_hour"] - 2))
        for h in sorted(hours):
            svc = rng.choice(services)
            start = datetime.combine(day, datetime.min.time()).replace(hour=h, minute=rng.choice([0, 30]))
            if offset < 0 or (offset == 0 and start < now):
                status = rng.choices(["completed", "no_show", "cancelled"], weights=[8, 1, 1])[0]
            else:
                status = rng.choices(["confirmed", "cancelled"], weights=[9, 1])[0]
            b = Booking(
                customer=rng.choice(customers),
                service=svc,
                start_at=start,
                end_at=start + timedelta(minutes=svc.duration_minutes),
                status=status,
                # booked some days before the appointment, but never in the future
                created_at=to_utc(min(now - timedelta(minutes=rng.randint(20, 600)), start - timedelta(days=rng.randint(1, 6), hours=rng.randint(0, 8)))),
            )
            db.add(b)
            bookings.append(b)

    orders = []
    for i in range(12):
        created = now - timedelta(days=rng.randint(0, 13), hours=rng.randint(0, 9))
        o = Order(customer=rng.choice(customers), fulfillment=rng.choice(["pickup", "pickup", "delivery"]), created_at=to_utc(created))
        if o.fulfillment == "delivery":
            o.address = f"{rng.randint(2, 98)} Maple Avenue, Springfield"
        total = 0
        for p in rng.sample(products, k=rng.randint(1, 2)):
            qty = rng.randint(1, 2)
            o.items.append(OrderItem(product=p, quantity=qty, unit_price_cents=p.price_cents))
            p.stock = max(0, p.stock - qty)
            total += qty * p.price_cents
        o.total_cents = total
        age = (now - created).days
        o.status = "completed" if age > 4 else rng.choice(["confirmed", "ready", "shipped" if o.fulfillment == "delivery" else "ready"])
        db.add(o)
        orders.append(o)

    by_name = {c.name: c for c in customers}
    handoff_chat = ""
    for n, (name, msgs, handoff) in enumerate(chats):
        conv = Conversation(
            id=f"demo-chat-{n + 1}-{rng.randint(10000, 99999)}",
            customer=by_name[name],
            needs_human=bool(handoff),
            handoff_reason=handoff or "",
            created_at=to_utc(now - timedelta(hours=3 + n * 5)),
            updated_at=to_utc(now - timedelta(hours=3 + n * 5) + timedelta(minutes=4)),
        )
        db.add(conv)
        if handoff:
            handoff_chat = conv.id
        for k, (role, text) in enumerate(msgs):
            db.add(Message(conversation=conv, role=role, content=text, created_at=conv.created_at + timedelta(minutes=k)))
    db.flush()

    # Owner alerts for the most recent activity.
    recent_b = sorted([b for b in bookings if b.status == "confirmed"], key=lambda b: b.created_at)[-5:]
    events = [
        (b.created_at, "booking_created", f"New booking: {b.service.name}, {b.start_at:%a %d %b %Y, %H:%M}", f"{b.customer.name} ({b.customer.email}, {b.customer.phone}) · ref {b.reference}", f"bookings?ref={b.reference}")
        for b in recent_b
    ]
    events += [
        (o.created_at, "order_created", f"New order: {money(o.total_cents)} ({o.fulfillment})", f"{o.customer.name} · ref {o.reference}", f"orders?ref={o.reference}")
        for o in sorted(orders, key=lambda o: o.created_at)[-3:]
    ]
    follow_name, _, follow_reason = next(c for c in chats if c[2])
    fc = by_name[follow_name]
    events.append((to_utc(now - timedelta(hours=13)), "handoff", "Customer asked for a person", f"{fc.name} ({fc.email}, {fc.phone}): {follow_reason}", f"chats/{handoff_chat}"))
    for i, (at, kind, title, body, link) in enumerate(sorted(events, key=lambda e: e[0])):
        db.add(Notification(kind=kind, title=title, body=body, link=link, created_at=at, read=i < len(events) - 4))
    db.commit()
    return {"customers": len(customers), "bookings": len(bookings), "orders": len(orders), "chats": len(chats)}

