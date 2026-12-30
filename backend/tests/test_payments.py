"""Real PostgreSQL and Stripe signature verification, mocked remote SDK calls."""
import hashlib
import hmac
import json
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker
from stripe.params.checkout import SessionCreateParams

from backend.models.payment import Booking, BookingOutbox, Payment
from backend.outbox import configuration, publish_one
from backend.models.reservation import Reservation
from backend.routers import payments


@pytest.fixture
def order(booking, monkeypatch):
    client, alice, bob, engine = booking
    secret = "whsec_" + uuid4().hex
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_" + uuid4().hex)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", secret)
    sdk = Mock()
    monkeypatch.setattr(payments.stripe, "StripeClient", Mock(return_value=sdk))
    sessions = sdk.v1.checkout.sessions
    session = SimpleNamespace(id="cs_test_demo", url="https://checkout.stripe.com/demo",
                              status="open", livemode=False)
    def create(params, options):
        session.expires_at = params["expires_at"]
        return session

    sessions.create.side_effect = create
    sessions.retrieve.return_value = session
    sessions.expire.return_value = SimpleNamespace(livemode=False, status="expired")
    sdk.v1.refunds.create.return_value = SimpleNamespace(id="re_demo", status="succeeded")
    hold = client.post("/events/1/reservations", headers=alice, json={"seats": ["A1", "A2"]}).json()
    path = "/payments/" + hold["hold_id"]

    def send(kind="checkout.session.completed", **changes):
        obj = {"id": session.id, "object": "checkout.session", "livemode": False,
               "metadata": {"hold_id": hold["hold_id"]}, "payment_status": "paid",
               "payment_intent": "pi_demo", "currency": "usd", "amount_total": hold["amount_cents"],
               "mode": "payment", **changes}
        body = json.dumps({"id": "evt_demo", "object": "event", "type": kind,
                           "livemode": False, "data": {"object": obj}})
        timestamp = int(time.time())
        sig = hmac.new(secret.encode(), f"{timestamp}.{body}".encode(), hashlib.sha256).hexdigest()
        return client.post("/payments/stripe/webhook", content=body,
                           headers={"stripe-signature": f"t={timestamp},v1={sig}"})

    return SimpleNamespace(client=client, alice=alice, bob=bob, engine=engine, hold=hold,
                           path=path, send=send, sessions=sessions, refunds=sdk.v1.refunds,
                           start=lambda: client.post(path + "/checkout", headers=alice),
                           status=lambda: client.get(path, headers=alice).json())


def test_checkout_access_expiry_and_configuration(order, monkeypatch):
    o = order
    assert o.client.post(o.path + "/checkout").status_code == 401
    assert o.client.post(o.path + "/checkout", headers=o.bob).status_code == 404
    with monkeypatch.context() as env:
        env.setenv("STRIPE_SECRET_KEY", "unsupported")
        assert o.start().status_code == 503
    with o.engine.begin() as conn:
        conn.execute(update(Reservation).values(expires_at=func.clock_timestamp()))
    assert o.start().status_code == 409
    o.sessions.create.assert_not_called()


def test_duplicate_checkout_and_webhooks(order):
    o = order
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: o.start(), range(2)))
    assert all(r.status_code == 200 for r in responses)
    o.sessions.create.assert_called_once()
    params = o.sessions.create.call_args.args[0]
    # The mocked SDK accepts arbitrary fields. Check the installed API schema too.
    assert params.keys() <= SessionCreateParams.__annotations__.keys()
    assert params["allowed_payment_method_types"] == ["card"]
    item = params["line_items"][0]
    assert item["quantity"] == 2
    assert item["price_data"]["unit_amount"] * 2 == o.hold["amount_cents"]
    assert params["expires_at"] > time.time() + 1800
    assert o.sessions.create.call_args.kwargs["options"]["idempotency_key"] == "checkout-" + o.hold["hold_id"]
    assert o.client.get(o.path, headers=o.bob).status_code == 404
    assert o.client.post(o.path + "/cancel", headers=o.bob).status_code == 404
    assert o.client.post("/payments/stripe/webhook", content=b"{}").status_code == 400
    assert o.send(livemode=True).status_code == 400
    assert o.send(payment_status="unpaid").status_code == 200
    assert o.status()["booking_id"] is None
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _: o.send().status_code, range(2))) == [200, 200]
    assert o.send("checkout.session.expired").status_code == 200
    assert o.status()["booking_id"] and o.status()["status"] == "paid"
    with Session(o.engine) as db:
        assert len(db.scalars(select(Booking)).all()) == 1
        assert db.scalar(select(Payment.intent_id)) == "pi_demo"
        db.execute(update(Reservation).values(expires_at=func.clock_timestamp()))
        db.commit()
    assert o.client.get("/events/1/seats").json()["booked"] == ["A1", "A2"]
    assert o.client.post("/events/1/reservations", headers=o.bob, json={"seats": ["A1"]}).status_code == 409
    assert o.start().status_code == 409
    assert o.client.delete("/events/1", headers=o.alice).status_code == 409


def test_late_success_refunds_once_without_touching_new_owner(order):
    o = order
    assert o.start().status_code == 200
    assert o.send("checkout.session.expired").status_code == 200
    assert o.status()["status"] == "expired"
    assert o.client.post("/events/1/reservations", headers=o.bob, json={"seats": ["A1"]}).status_code == 201
    assert o.send().status_code == o.send().status_code == 200
    o.refunds.create.assert_called_once()
    assert o.status()["status"] == "refunded"
    assert not o.status()["booking_id"]
    with Session(o.engine) as db:
        assert db.scalar(select(BookingOutbox)) is None
    assert o.client.get("/events/1/seats").json()["held"] == ["A1"]


def test_decline_then_cancel(order):
    o = order
    assert o.start().status_code == 200
    assert o.send("payment_intent.payment_failed", id="pi_demo", object="payment_intent").status_code == 200
    assert o.status()["status"] == "failed"
    for _ in range(2):
        assert o.client.post(o.path + "/cancel", headers=o.alice).json()["status"] == "cancelled"
    o.sessions.expire.assert_called_once()
    assert not o.client.get("/events/1/seats").json()["held"]


def test_incorrect_paid_total_is_refunded(order):
    assert order.start().status_code == 200
    assert order.send(amount_total=1).status_code == 200
    assert order.status()["status"] == "refunded"
    assert order.status()["booking_id"] is None


def test_stripe_error_diagnostics_exclude_request_values(order, caplog):
    order.sessions.create.side_effect = payments.stripe.InvalidRequestError(
        "sensitive-example-value", "expires_at", http_status=400
    )
    response = order.start()
    assert response.status_code == 502
    assert "InvalidRequestError (HTTP 400, field expires_at)" in caplog.text
    assert "sensitive-example-value" not in caplog.text + response.text


def test_timeout_retries_identical_checkout(order):
    o = order
    create = o.sessions.create.side_effect
    o.sessions.create.side_effect = payments.stripe.APIConnectionError("Simulated timeout")
    assert o.start().status_code == 502
    o.sessions.create.side_effect = create
    assert o.start().status_code == 200
    first, second = o.sessions.create.call_args_list
    assert first == second


def test_cancellation_failure_keeps_holds(order):
    o = order
    assert o.start().status_code == 200
    o.sessions.expire.side_effect = payments.stripe.APIConnectionError("Simulated timeout")
    assert o.client.post(o.path + "/cancel", headers=o.alice).status_code == 502
    assert o.client.get("/events/1/seats").json()["held"] == ["A1", "A2"]
    assert o.send().status_code == 200
    assert o.status()["status"] == "paid"


def test_expired_without_webhook_and_pending_refund(order):
    o = order
    assert o.start().status_code == 200
    with o.engine.begin() as conn:
        conn.execute(update(Payment).values(expires_at=func.clock_timestamp()))
        conn.execute(update(Reservation).values(expires_at=func.clock_timestamp()))
    assert o.status()["status"] == "expired"
    o.refunds.create.return_value.status = "pending"
    assert o.send().status_code == 200
    assert o.status()["status"] == "refund_pending"
    assert o.send("refund.updated", id="re_demo", object="refund", status="succeeded").status_code == 200
    assert o.status()["status"] == "refunded"
    assert not o.status()["booking_id"]


@pytest.fixture
def completed(order):
    o = order
    assert o.start().status_code == 200
    amount = o.hold["amount_cents"]
    metadata = {"hold_id": o.hold["hold_id"]}
    charge = {
        "payment_intent": "pi_demo", "livemode": False, "status": "succeeded",
        "paid": True, "captured": True, "amount_captured": amount, "currency": "usd",
        "amount_refunded": 0, "disputed": False,
    }
    intent = {
        "id": "pi_demo", "status": "succeeded", "metadata": metadata,
        "amount_received": amount, "currency": "usd", "livemode": False,
        "latest_charge": charge,
    }
    o.remote = {
        "id": "cs_test_demo", "mode": "payment", "status": "complete",
        "payment_status": "paid", "livemode": False, "payment_intent": intent,
        "metadata": metadata, "amount_total": amount, "currency": "usd",
    }
    o.sessions.retrieve.return_value = Mock()
    o.sessions.retrieve.return_value.to_dict.return_value = o.remote
    o.verify = lambda: o.client.post(o.path + "/verify", headers=o.alice)
    return o


def test_missing_completion_recovers_once(completed):
    o = completed
    # An unrelated signed delivery can return 200 while the payment is pending.
    assert o.send("charge.updated", object="charge", id="ch_demo").status_code == 200
    assert o.status()["status"] == "pending"
    assert o.client.post(o.path + "/verify").status_code == 401
    assert o.client.post(o.path + "/verify", headers=o.bob).status_code == 404
    o.sessions.retrieve.assert_not_called()
    result = o.verify().json()
    assert result["status"] == "paid" and result["booking_id"]
    assert o.verify().json() == result
    assert o.send().status_code == 200
    assert o.status() == result
    o.sessions.retrieve.assert_called_once_with(
        "cs_test_demo", {"expand": ["payment_intent.latest_charge"]}
    )
    o.sessions.create.assert_called_once()
    o.refunds.create.assert_not_called()


def test_intent_success_requires_matching_checkout(completed):
    o = completed
    def notify(intent):
        return o.send("payment_intent.succeeded", object="payment_intent", id=intent)
    assert notify("pi_other").status_code == 200
    assert o.status()["status"] == "pending"
    assert notify("pi_demo").status_code == 200
    assert o.status()["booking_id"]


def test_recovery_rejects_unverified_or_refunded_payments(completed):
    o = completed
    intent = o.remote["payment_intent"]
    charge = intent["latest_charge"]
    for target, field, invalid in (
        (o.remote, "livemode", True), (o.remote, "id", "cs_other"),
        (o.remote, "metadata", {}), (o.remote, "payment_status", "unpaid"),
        (intent, "amount_received", 1), (intent, "status", "processing"),
        (charge, "amount_refunded", 1), (charge, "disputed", True),
        (charge, "captured", False), (charge, "payment_intent", "pi_other"),
    ):
        original = target[field]
        target[field] = invalid
        assert o.verify().json()["booking_id"] is None
        target[field] = original
    o.refunds.create.assert_not_called()


def test_recovery_cannot_reassign_seats(completed):
    o = completed
    with o.engine.begin() as conn:
        conn.execute(update(Reservation).values(expires_at=func.clock_timestamp()))
    assert o.client.post("/events/1/reservations", headers=o.bob, json={"seats": ["A1"]}).status_code == 201
    assert not o.verify().json()["booking_id"]
    assert o.client.get("/events/1/seats").json()["held"] == ["A1"]
    o.refunds.create.assert_not_called()


def test_recovery_racing_webhook(completed):
    o = completed
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda call: call(), [o.verify, o.send]))
    assert all(r.status_code == 200 for r in responses)
    assert o.status()["booking_id"] == responses[0].json()["booking_id"]
    with Session(o.engine) as db:
        assert len(db.scalars(select(Booking)).all()) == 1
        assert db.scalars(select(BookingOutbox)).one().booking_id == db.scalar(select(Booking.id))
    o.refunds.create.assert_not_called()


def test_outbox_retries_same_safe_payload(order):
    assert order.start().status_code == 200
    assert order.send().status_code == order.send().status_code == 200
    sessions = sessionmaker(bind=order.engine)
    endpoint = str(uuid4())
    requests = []

    def relay(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            raise httpx.ReadTimeout("lost response")
        return httpx.Response(202, json={"id": requests[-1]["id"]})

    with httpx.Client(base_url="http://localhost", transport=httpx.MockTransport(relay)) as client:
        assert publish_one(client, endpoint, sessions)
        assert not publish_one(client, endpoint, sessions)
        with sessions.begin() as db:
            row = db.scalars(select(BookingOutbox)).one()
            booking = db.get(Booking, row.booking_id)
            assert row.published_at is None and row.attempts == 1
            assert requests[0] == {
                "id": str(row.id), "event_type": "booking.confirmed", "endpoint_ids": [endpoint],
                "payload": {"booking_id": str(booking.id), "event_id": 1, "seats": ["A1", "A2"],
                            "amount_cents": order.hold["amount_cents"], "currency": "usd",
                            "confirmed_at": booking.confirmed_at.isoformat()},
            }
            row.next_attempt_at = func.now()
        assert publish_one(client, endpoint, sessions)
        assert not publish_one(client, endpoint, sessions)
        assert requests[0] == requests[1]
        with sessions() as db:
            assert db.scalar(select(BookingOutbox.published_at)) is not None


@pytest.mark.skipif(os.getenv("RUN_RELAY_DEMO") != "1", reason="requires local Relay stack")
def test_relay_demo(order):
    """Exercise the normal signed fixture, publisher and live local worker."""
    base, endpoint = configuration()
    assert httpx.URL(base).host in {"localhost", "127.0.0.1", "::1"}
    sessions = sessionmaker(bind=order.engine)
    assert order.start().status_code == 200
    assert order.send().status_code == 200
    with sessions() as db:
        row = db.scalars(select(BookingOutbox)).one()
        event_id = str(row.id)
        body = {"id": event_id, "event_type": "booking.confirmed",
                "endpoint_ids": [endpoint], "payload": row.payload}

    # Point the first attempt at an unavailable local port without stopping Relay.
    with socket.socket() as unavailable:
        unavailable.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{unavailable.getsockname()[1]}"
        with httpx.Client(base_url=url, timeout=1, trust_env=False) as offline:
            assert publish_one(offline, endpoint, sessions)
    with sessions() as db:
        assert db.scalar(select(BookingOutbox.published_at)) is None

    with httpx.Client(base_url=base, timeout=5, trust_env=False) as client:
        deadline = time.monotonic() + 35
        while not publish_one(client, endpoint, sessions):
            assert time.monotonic() < deadline
            time.sleep(0.25)
        with sessions() as db:
            assert db.scalar(select(BookingOutbox.published_at)) is not None
        path = "/api/v1/events"
        assert client.post(path, json=body).raise_for_status().json()["id"] == event_id
        replayed = False
        while time.monotonic() < deadline:
            delivery, = client.get(f"{path}/{event_id}/deliveries").raise_for_status().json()
            url = "/api/v1/deliveries/" + delivery["id"]
            if delivery["status"] == "succeeded":
                attempts = client.get(url + "/attempts").raise_for_status().json()
                assert [a["response_status"] for a in attempts] == [503, 200]
                dashboard = client.get("/api/v1/deliveries", params={"search": "booking.confirmed"})
                assert any(d["id"] == delivery["id"] and d["event_type"] == "booking.confirmed"
                           for d in dashboard.raise_for_status().json())
                print(f"booking.confirmed {event_id} delivered, manual replay={replayed}")
                return
            if delivery["status"] == "failed":
                assert not replayed
                client.post(url + "/replay").raise_for_status()
                replayed = True
            time.sleep(0.5)
        pytest.fail("Relay delivery timed out")
