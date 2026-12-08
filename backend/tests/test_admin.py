import threading

import pytest
from fastapi.testclient import TestClient

from app import main
from app.business import BusinessSettings
from app.models import Notification, Product
from app.seed import DEMO_CUSTOMERS
from app.templates import TEMPLATES, template_business
from app.tools import run_tool

from .conftest import make_ctx

ALICE = {"name": "Alice Smith", "email": "alice@example.com", "phone": "5551234567"}


@pytest.fixture
def client(db):
    main._hits.clear()
    from app import admin

    admin._login_attempts.clear()
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def auth(client):
    r = client.post("/api/admin/login", json={"email": "Owner@Test.example", "password": "correct-horse"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def book(db, settings, when="2026-12-08T10:00", conv="conv-admin-1"):
    ctx = make_ctx(db, settings, conv)
    run_tool(ctx, "save_customer_details", ALICE)
    r = run_tool(ctx, "create_booking", {"service_id": 1, "start_time": when})
    assert r["ok"], r
    return r["booking"]["reference"]


# --------------------------------------------------------------------------- auth


def test_login_and_protected_routes(client):
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/overview", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/api/admin/login", json={"email": "owner@test.example", "password": "wrong"}).status_code == 401

    token = client.post("/api/admin/login", json={"email": "owner@test.example", "password": "correct-horse"}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/admin/me", headers=h).json()["admin"]["email"] == "owner@test.example"
    client.post("/api/admin/logout", headers=h)
    assert client.get("/api/admin/me", headers=h).status_code == 401


def test_login_is_rate_limited(client):
    codes = [client.post("/api/admin/login", json={"email": "x@y.z", "password": "bad"}).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


# --------------------------------------------------------------------------- owner alerts


def test_booking_by_ai_alerts_owner(client, auth, db, settings):
    ref = book(db, settings)
    data = client.get("/api/admin/notifications", headers=auth).json()
    assert data["unread"] == 1
    n = data["items"][0]
    assert n["kind"] == "booking_created" and "Haircut & Style" in n["title"] and ref in n["body"] and "Alice Smith" in n["body"]

    # polling for new alerts only returns newer ones
    assert client.get(f"/api/admin/notifications?after_id={data['latest_id']}", headers=auth).json()["items"] == []
    client.post("/api/admin/notifications/read", headers=auth)
    assert client.get("/api/admin/notifications", headers=auth).json()["unread"] == 0


def test_cancel_and_order_and_handoff_alert_owner(db, settings):
    ctx = make_ctx(db, settings)
    run_tool(ctx, "save_customer_details", ALICE)
    ref = run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"})["booking"]["reference"]
    run_tool(ctx, "cancel_booking", {"reference": ref})
    run_tool(ctx, "create_order", {"items": [{"sku": "SHAMP-01", "quantity": 1}], "fulfillment": "pickup"})
    run_tool(ctx, "request_human_handoff", {"reason": "wants a refund"})
    kinds = [n.kind for n in db.query(Notification).order_by(Notification.id)]
    assert kinds == ["booking_created", "booking_cancelled", "order_created", "handoff"]


def test_owner_and_customer_emails_when_smtp_configured(db, settings, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def login(self, *a):
            pass

        def send_message(self, msg):
            sent.append((msg["To"], msg["Subject"]))

    class SyncThread:
        def __init__(self, target, daemon=None):
            self.target = target

        def start(self):
            self.target()

    from app import business, notify

    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(threading, "Thread", SyncThread)
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    data = business.get_business(db)
    data["notify_email"] = "owner@shop.example"
    business.save_business(db, business.BusinessSettings(**data))

    book(db, settings)
    assert ("owner@shop.example", "[Bloom Salon & Spa] New booking: Haircut & Style, Tue 08 Dec 2026, 10:00") in sent
    assert any(to == "alice@example.com" and "Booking confirmed" in subj for to, subj in sent)


# --------------------------------------------------------------------------- dashboard & bookings


def test_overview(client, auth, db, settings):
    book(db, settings)
    data = client.get("/api/admin/overview", headers=auth).json()
    assert len(data["series"]) == 14 and data["stats"]["new_customers_30d"] == 1
    assert data["recent"][0]["kind"] == "booking_created"


def test_admin_booking_management(client, auth, db, settings):
    # far future so it's "upcoming" with the real clock
    ref = client.post("/api/admin/bookings", headers=auth, json={"customer": ALICE, "service_id": 1, "start_time": "2030-01-08T10:00"}).json()["reference"]
    bookings = client.get(f"/api/admin/bookings?view=all&q={ref}", headers=auth).json()["bookings"]
    assert len(bookings) == 1 and bookings[0]["customer"]["name"] == "Alice Smith"
    bid = bookings[0]["id"]

    r = client.patch(f"/api/admin/bookings/{bid}", headers=auth, json={"start_time": "2030-01-08T13:00"})
    assert r.status_code == 200 and r.json()["time"] == "13:00"
    r = client.patch(f"/api/admin/bookings/{bid}", headers=auth, json={"start_time": "2030-01-08T19:00"})
    assert r.status_code == 422 and "opening hours" in r.json()["detail"]

    assert client.patch(f"/api/admin/bookings/{bid}", headers=auth, json={"status": "completed"}).json()["status"] == "completed"
    r = client.patch(f"/api/admin/bookings/{bid}", headers=auth, json={"status": "cancelled"})
    assert r.status_code == 422


def test_admin_creates_phone_booking(client, auth, db):
    body = {"customer": {"name": "Walk In", "email": "walkin@example.com", "phone": "5550001111"}, "service_id": 3, "start_time": "2030-01-09T11:00"}
    r = client.post("/api/admin/bookings", headers=auth, json=body)
    assert r.status_code == 200 and r.json()["reference"].startswith("BK-")
    assert db.query(Notification).filter_by(kind="booking_created").count() == 1
    body["customer"]["email"] = "bad"
    assert client.post("/api/admin/bookings", headers=auth, json=body).status_code == 422


# --------------------------------------------------------------------------- orders


def test_admin_order_status_flow(client, auth, db, settings):
    ctx = make_ctx(db, settings)
    run_tool(ctx, "save_customer_details", ALICE)
    run_tool(ctx, "create_order", {"items": [{"sku": "OIL-01", "quantity": 2}], "fulfillment": "pickup"})
    stock_after_order = db.query(Product).filter_by(sku="OIL-01").one().stock
    oid = client.get("/api/admin/orders?status=open", headers=auth).json()["orders"][0]["id"]

    assert client.patch(f"/api/admin/orders/{oid}", headers=auth, json={"status": "ready"}).json()["status"] == "ready"
    assert client.patch(f"/api/admin/orders/{oid}", headers=auth, json={"status": "shipped"}).status_code == 422
    assert client.patch(f"/api/admin/orders/{oid}", headers=auth, json={"status": "cancelled"}).json()["status"] == "cancelled"
    db.expire_all()
    assert db.query(Product).filter_by(sku="OIL-01").one().stock == stock_after_order + 2


# --------------------------------------------------------------------------- catalogue, customers, chats


def test_catalogue_management_feeds_the_ai(client, auth, db, settings):
    r = client.post("/api/admin/services", headers=auth, json={"name": "Beard Trim", "duration_minutes": 30, "price": 20})
    assert r.status_code == 200
    assert client.post("/api/admin/services", headers=auth, json={"name": "beard trim", "duration_minutes": 30, "price": 20}).status_code == 422

    pid = client.get("/api/admin/products", headers=auth).json()["products"][0]["id"]
    p = client.get("/api/admin/products", headers=auth).json()["products"][0]
    client.put(f"/api/admin/products/{pid}", headers=auth, json={**p, "price": 21.5, "active": False})

    ctx = make_ctx(db, settings)
    names = [s["name"] for s in run_tool(ctx, "list_services", {})["services"]]
    assert "Beard Trim" in names
    assert all(x["sku"] != p["sku"] for x in run_tool(ctx, "search_products", {})["products"])


def test_customers_and_chats(client, auth, db, settings):
    book(db, settings)
    ctx = make_ctx(db, settings, "conv-admin-1")
    run_tool(ctx, "request_human_handoff", {"reason": "complaint about colour"})
    from app.models import Message

    db.add(Message(conversation_id="conv-admin-1", role="user", content="hello"))
    db.commit()

    customers = client.get("/api/admin/customers?q=alice", headers=auth).json()["customers"]
    assert customers[0]["bookings"] == 1
    detail = client.get(f"/api/admin/customers/{customers[0]['id']}", headers=auth).json()
    assert detail["bookings"][0]["service"] == "Haircut & Style"

    chats = client.get("/api/admin/chats?followup=true", headers=auth).json()["chats"]
    assert chats[0]["id"] == "conv-admin-1" and chats[0]["needs_human"]
    assert client.get("/api/admin/chats/conv-admin-1", headers=auth).json()["messages"][0]["content"] == "hello"
    client.post("/api/admin/chats/conv-admin-1/resolve", headers=auth)
    assert client.get("/api/admin/chats?followup=true", headers=auth).json()["chats"] == []


# --------------------------------------------------------------------------- settings & demo


def test_settings_change_business_rules(client, auth, db, settings):
    current = client.get("/api/admin/settings", headers=auth).json()["settings"]
    bad = client.put("/api/admin/settings", headers=auth, json={**current, "opening_hour": 18, "closing_hour": 9})
    assert bad.status_code == 422 and "closing hour" in bad.json()["detail"]

    r = client.put("/api/admin/settings", headers=auth, json={**current, "business_name": "Glow Studio", "closed_weekdays": [1, 6], "opening_hour": 10})
    assert r.status_code == 200
    ctx = make_ctx(db, settings)
    assert run_tool(ctx, "check_availability", {"service_id": 1, "date": "2026-12-08"})["available_start_times"] == []  # Tuesday now closed
    slots = run_tool(ctx, "check_availability", {"service_id": 1, "date": "2026-12-09"})["available_start_times"]
    assert slots[0] == "10:00"
    assert client.get("/api/config").json()["business_name"] == "Glow Studio"


@pytest.mark.parametrize("tid", list(TEMPLATES))
def test_every_template_is_valid_and_bookable(tid):
    t = TEMPLATES[tid]
    biz = BusinessSettings(**template_business(tid))  # raises if any field is invalid
    open_minutes = (biz.closing_hour - biz.opening_hour) * 60
    assert all(minutes <= open_minutes for _, _, minutes, _ in t["services"])
    assert len({sku for sku, *_ in t["products"]}) == len(t["products"])
    names = {name for name, _, _ in DEMO_CUSTOMERS}
    assert all(name in names for name, _, _ in t["chats"])
    assert sum(1 for *_, followup in t["chats"] if followup) == 1
    assert len(biz.suggestions) == 4 and len(biz.highlights) == 4


@pytest.mark.parametrize("tid", list(TEMPLATES))
def test_template_switches_whole_demo(tid, client, auth, db, monkeypatch, settings):
    monkeypatch.setattr(settings, "demo_mode", True)
    client.put("/api/admin/settings", headers=auth, json={**client.get("/api/admin/settings", headers=auth).json()["settings"], "notify_email": "boss@test.example"})

    r = client.post(f"/api/admin/templates/{tid}/apply", headers=auth)
    assert r.status_code == 200, r.text
    assert r.json()["customers"] == 8 and r.json()["orders"] == 12 and r.json()["bookings"] > 10

    t = TEMPLATES[tid]
    cfg = client.get("/api/config").json()
    assert cfg["business_name"] == t["settings"]["business_name"]
    assert cfg["hero_title"] == t["site"]["hero_title"] and cfg["suggestions"] == t["site"]["suggestions"]
    assert [s["name"] for s in client.get("/api/admin/services", headers=auth).json()["services"]] == [s[0] for s in t["services"]]
    current = client.get("/api/admin/settings", headers=auth).json()["settings"]
    assert current["industry"] == tid and current["notify_email"] == "boss@test.example"  # owner's alert email survives

    followup = client.get("/api/admin/chats?followup=true", headers=auth).json()["chats"]
    assert len(followup) == 1 and followup[0]["handoff_reason"] == next(c[2] for c in t["chats"] if c[2])
    assert client.get("/api/admin/templates", headers=auth).json()["current"] == tid


def test_template_on_live_setup_only_before_first_booking(client, auth, db, settings):
    assert client.post("/api/admin/templates/nope/apply", headers=auth).status_code == 404
    listed = client.get("/api/admin/templates", headers=auth).json()
    assert listed["blocked"] is None and listed["current"] == "salon" and len(listed["templates"]) == len(TEMPLATES)

    r = client.post("/api/admin/templates/gym/apply", headers=auth)
    assert r.status_code == 200 and "customers" not in r.json()  # no sample data outside demo mode
    ctx = make_ctx(db, settings)
    services = run_tool(ctx, "list_services", {})["services"]
    assert services[0]["name"] == "Free Trial Class" and services[0]["price"] == "Free"

    run_tool(ctx, "save_customer_details", ALICE)
    assert run_tool(ctx, "create_booking", {"service_id": services[1]["id"], "start_time": "2026-12-08T10:00"})["ok"]
    assert client.get("/api/admin/templates", headers=auth).json()["blocked"]
    assert client.post("/api/admin/templates/salon/apply", headers=auth).status_code == 409
    assert client.get("/api/config").json()["business_name"] == "Pulse Fitness Studio"


def test_demo_data_only_in_demo_mode(client, auth, db, settings, monkeypatch):
    assert client.post("/api/admin/demo-data", headers=auth).status_code == 403
    monkeypatch.setattr(settings, "demo_mode", True)
    counts = client.post("/api/admin/demo-data", headers=auth).json()
    assert counts["customers"] == 8 and counts["bookings"] > 10 and counts["orders"] == 12
    overview = client.get("/api/admin/overview", headers=auth).json()
    assert overview["stats"]["followups"] == 1 and sum(d["bookings"] for d in overview["series"]) > 0
