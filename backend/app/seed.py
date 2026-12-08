"""Creates tables, loads the starting catalogue, and (in demo mode) realistic sample activity."""

import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from .business import get_business
from .db import Base
from .tools import to_utc
from .models import Booking, Conversation, Customer, Message, Notification, Order, OrderItem, Product, Service


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"

SERVICES = [
    ("Haircut & Style", "Wash, precision cut and blow-dry.", 45, 4500),
    ("Hair Colour", "Full colour with gloss treatment.", 120, 11000),
    ("Swedish Massage", "Relaxing full-body massage.", 60, 7500),
    ("Classic Facial", "Cleanse, exfoliate, mask and moisturise.", 50, 6500),
    ("Manicure", "Shape, cuticle care and polish.", 30, 3000),
]

PRODUCTS = [
    ("SHAMP-01", "Argan Repair Shampoo", "Sulfate-free shampoo, 300 ml.", 1800, 40),
    ("COND-01", "Argan Repair Conditioner", "Deep conditioner, 300 ml.", 1900, 35),
    ("OIL-01", "Lavender Massage Oil", "Organic massage oil, 100 ml.", 2400, 20),
    ("MASK-01", "Hydrating Clay Mask", "Weekly face mask, 75 ml.", 2200, 15),
    ("GIFT-50", "Gift Card $50", "Digital gift card, emailed instantly.", 5000, 999),
]


def init_db(engine, db: Session) -> None:
    Base.metadata.create_all(bind=engine)
    if not db.query(Service).first():
        db.add_all(Service(name=n, description=d, duration_minutes=m, price_cents=p) for n, d, m, p in SERVICES)
    if not db.query(Product).first():
        db.add_all(Product(sku=s, name=n, description=d, price_cents=p, stock=q) for s, n, d, p, q in PRODUCTS)
    db.commit()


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

DEMO_CHATS = [
    (
        "Emma Johnson",
        [
            ("user", "Hi, can I book a haircut on Friday afternoon?"),
            ("assistant", "Of course! On Friday I have **14:00**, **15:30** and **16:00** free for a Haircut & Style ($45, 45 min). Which works best?"),
            ("user", "15:30 please. Emma Johnson, emma.johnson@example.com, 555 010 1001"),
            ("assistant", "You're booked for **Haircut & Style** on Friday at 15:30. A confirmation email is on its way. See you then!"),
        ],
        None,
    ),
    (
        "Liam Patel",
        [
            ("user", "Do you sell the argan shampoo? I'd like 2 for pickup"),
            ("assistant", "Yes, the **Argan Repair Shampoo** is $18.00 and in stock. 2 bottles for pickup comes to **$36.00**. Shall I place the order?"),
            ("user", "Yes"),
            ("assistant", "Done! Your order is placed for pickup. We'll email you when it's ready."),
        ],
        None,
    ),
    (
        "Sofia Garcia",
        [
            ("user", "I had a colour done last week and I'm not happy with it. I want a refund."),
            ("assistant", "I'm really sorry to hear that, Sofia. I've passed this to our team and someone will contact you within one business day to make it right."),
        ],
        "Unhappy with last week's hair colour, asking for a refund.",
    ),
]


def _clear_activity(db: Session) -> None:
    for model in (Notification, Message, Conversation, OrderItem, Order, Booking, Customer):
        db.query(model).delete()
    stock = {sku: qty for sku, _, _, _, qty in PRODUCTS}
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
    services = db.query(Service).filter_by(active=True).all()
    products = db.query(Product).filter(Product.active.is_(True), Product.sku != "GIFT-50").all()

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
    for n, (name, msgs, handoff) in enumerate(DEMO_CHATS):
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
    soph = by_name["Sofia Garcia"]
    events.append((to_utc(now - timedelta(hours=13)), "handoff", "Customer asked for a person", f"{soph.name} ({soph.email}, {soph.phone}): {DEMO_CHATS[2][2]}", f"chats/{handoff_chat}"))
    for i, (at, kind, title, body, link) in enumerate(sorted(events, key=lambda e: e[0])):
        db.add(Notification(kind=kind, title=title, body=body, link=link, created_at=at, read=i < len(events) - 4))
    db.commit()
    return {"customers": len(customers), "bookings": len(bookings), "orders": len(orders), "chats": len(DEMO_CHATS)}

