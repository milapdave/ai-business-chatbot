from app.models import Product
from app.tools import run_tool

from .conftest import make_ctx

ALICE = {"name": "Alice Smith", "email": "Alice@Example.com", "phone": "+1 (555) 123-4567"}


def ok(result):
    assert result["ok"], result
    return result


def test_customer_details_are_validated(ctx):
    r = run_tool(ctx, "save_customer_details", {"name": "A", "email": "not-an-email", "phone": "12"})
    assert not r["ok"]
    assert "email" in r["error"] and "phone" in r["error"] and "name" in r["error"]


def test_customer_details_normalised_and_linked(ctx):
    r = ok(run_tool(ctx, "save_customer_details", ALICE))
    assert r["customer"] == {"name": "Alice Smith", "email": "alice@example.com", "phone": "+15551234567"}
    assert ctx.conversation.customer.email == "alice@example.com"


def test_returning_email_requires_matching_phone(db, settings, ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    other = make_ctx(db, settings, "conv-other-1")
    r = run_tool(other, "save_customer_details", {**ALICE, "phone": "+15550000000"})
    assert not r["ok"] and "different phone" in r["error"]
    assert ok(run_tool(other, "save_customer_details", ALICE))["returning_customer"] is True


def test_booking_requires_customer(ctx):
    r = run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"})
    assert not r["ok"] and "Customer details are missing" in r["error"]


def test_availability_and_booking_flow(ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    slots = ok(run_tool(ctx, "check_availability", {"service_id": 1, "date": "2026-12-08"}))["available_start_times"]
    assert slots[0] == "09:00" and "17:00" in slots and "17:30" not in slots  # 45 min must end by 18:00

    b = ok(run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00", "notes": "short"}))["booking"]
    assert b["reference"].startswith("BK-") and b["start"] == "2026-12-08 10:00" and b["price"] == "$45.00"

    mine = ok(run_tool(ctx, "list_my_bookings", {}))["bookings"]
    assert [x["reference"] for x in mine] == [b["reference"]]


def test_booking_rules(ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    cases = {
        "2026-12-07T10:30": "past",  # less than 60 min lead time
        "2026-12-13T10:00": "Sunday",
        "2026-12-08T10:15": "half hour",
        "2026-12-08T17:30": "opening hours",
        "2027-06-01T10:00": "days ahead",
    }
    for when, expected in cases.items():
        r = run_tool(ctx, "create_booking", {"service_id": 1, "start_time": when})
        assert not r["ok"] and expected in r["error"], (when, r)
    r = run_tool(ctx, "create_booking", {"service_id": 999, "start_time": "2026-12-08T10:00"})
    assert not r["ok"] and "No service" in r["error"]


def test_capacity_blocks_overbooking(db, settings, ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    ok(run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"}))
    ok(run_tool(ctx, "create_booking", {"service_id": 3, "start_time": "2026-12-08T10:00"}))  # capacity 2
    r = run_tool(ctx, "create_booking", {"service_id": 5, "start_time": "2026-12-08T10:30"})
    assert not r["ok"] and "fully booked" in r["error"]
    slots = ok(run_tool(ctx, "check_availability", {"service_id": 5, "date": "2026-12-08"}))["available_start_times"]
    assert "10:00" not in slots and "10:30" not in slots and "11:00" in slots


def test_reschedule_and_cancel(ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    ref = ok(run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"}))["booking"]["reference"]
    moved = ok(run_tool(ctx, "reschedule_booking", {"reference": ref.lower(), "new_start_time": "2026-12-09T14:00"}))
    assert moved["booking"]["start"] == "2026-12-09 14:00"
    ok(run_tool(ctx, "cancel_booking", {"reference": ref}))
    assert not run_tool(ctx, "cancel_booking", {"reference": ref})["ok"]
    assert not run_tool(ctx, "reschedule_booking", {"reference": ref, "new_start_time": "2026-12-09T15:00"})["ok"]


def test_customers_cannot_touch_each_others_bookings_or_orders(db, settings, ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    bref = ok(run_tool(ctx, "create_booking", {"service_id": 1, "start_time": "2026-12-08T10:00"}))["booking"]["reference"]
    oref = ok(run_tool(ctx, "create_order", {"items": [{"sku": "SHAMP-01", "quantity": 1}], "fulfillment": "pickup"}))["order"]["reference"]

    bob = make_ctx(db, settings, "conv-bob-123")
    ok(run_tool(bob, "save_customer_details", {"name": "Bob Jones", "email": "bob@example.com", "phone": "5559876543"}))
    assert not run_tool(bob, "cancel_booking", {"reference": bref})["ok"]
    assert not run_tool(bob, "get_order_status", {"reference": oref})["ok"]
    assert not run_tool(bob, "cancel_order", {"reference": oref})["ok"]


def test_order_flow_stock_and_cancel(db, ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    before = db.query(Product).filter_by(sku="OIL-01").one().stock
    order = ok(
        run_tool(
            ctx,
            "create_order",
            {"items": [{"sku": "oil-01", "quantity": 2}, {"sku": "OIL-01", "quantity": 1}, {"sku": "MASK-01", "quantity": 1}], "fulfillment": "delivery", "address": "12 Harbour Street, Springfield"},
        )
    )["order"]
    assert order["total"] == "$94.00"  # 3 x 24 + 22
    assert db.query(Product).filter_by(sku="OIL-01").one().stock == before - 3

    assert ok(run_tool(ctx, "get_order_status", {"reference": order["reference"]}))["order"]["status"] == "confirmed"
    ok(run_tool(ctx, "cancel_order", {"reference": order["reference"]}))
    assert db.query(Product).filter_by(sku="OIL-01").one().stock == before


def test_order_validation(db, ctx):
    ok(run_tool(ctx, "save_customer_details", ALICE))
    r = run_tool(ctx, "create_order", {"items": [{"sku": "MASK-01", "quantity": 1}], "fulfillment": "delivery"})
    assert not r["ok"] and "address" in r["error"]
    r = run_tool(ctx, "create_order", {"items": [{"sku": "NOPE", "quantity": 1}], "fulfillment": "pickup"})
    assert not r["ok"] and "Unknown product" in r["error"]
    # Failed multi-line order must not leave partial stock changes behind.
    before = db.query(Product).filter_by(sku="SHAMP-01").one().stock
    r = run_tool(ctx, "create_order", {"items": [{"sku": "SHAMP-01", "quantity": 2}, {"sku": "MASK-01", "quantity": 50}], "fulfillment": "pickup"})
    assert not r["ok"] and "in stock" in r["error"]
    db.expire_all()
    assert db.query(Product).filter_by(sku="SHAMP-01").one().stock == before
    r = run_tool(ctx, "create_order", {"items": [], "fulfillment": "pickup"})
    assert not r["ok"]


def test_run_tool_is_defensive(ctx):
    assert run_tool(ctx, "drop_tables", {})["error"].startswith("Unknown tool")
    assert "valid JSON" in run_tool(ctx, "check_availability", "{oops")["error"]
    assert "Invalid input" in run_tool(ctx, "check_availability", {"service_id": "x", "date": "tomorrow"})["error"]
    assert ok(run_tool(ctx, "search_products", {"query": "argan"}))["products"][0]["sku"] == "SHAMP-01"


def test_handoff_flags_conversation(ctx):
    ok(run_tool(ctx, "request_human_handoff", {"reason": "Customer wants a refund"}))
    assert ctx.conversation.needs_human and "refund" in ctx.conversation.handoff_reason
