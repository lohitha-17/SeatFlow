"""Test-mode Stripe Checkout. Require a signed webhook or direct Stripe verification."""
import logging
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models.event import Event
from backend.models.payment import Booking, BookingOutbox, Payment
from backend.models.reservation import Reservation
from backend.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/payments", tags=["Payments"])
OPEN = {"pending", "failed"}  # A declined card can be retried in the same session.


def signing_secret():
    secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not secret.startswith("whsec_"):
        raise HTTPException(503, "Stripe test webhooks are not configured.")
    return secret


def stripe_client():
    key = os.getenv("STRIPE_SECRET_KEY", "")
    if not key.startswith("sk_test_"):
        raise HTTPException(503, "Stripe test payments are not configured.")
    signing_secret()
    return stripe.StripeClient(key, http_client=stripe.RequestsClient(timeout=8),
                               max_network_retries=0)


def stripe_call(method, *args, **kwargs):
    try:
        return method(*args, **kwargs)
    except stripe.StripeError as exc:
        # Log only known field names. Stripe messages can contain request values.
        param = getattr(exc, "param", None)
        fields = {"payment_method_types", "allowed_payment_method_types", "expires_at",
                  "success_url", "cancel_url", "mode", "line_items"}
        logger.warning("Stripe %s (HTTP %s, field %s)", type(exc).__name__,
                       exc.http_status, param if param in fields else "unknown")
        raise HTTPException(502, "Stripe is unavailable. Please try again.") from None


def lock_seats(db, hold_id):
    # Match the reservation upsert's lock order, including during late webhooks.
    return db.scalars(select(Reservation).where(
        Reservation.hold_id == hold_id
    ).order_by(Reservation.seat).with_for_update()).all()


def release(db, payment, status):
    now = db.scalar(select(func.clock_timestamp()))
    for seat in lock_seats(db, payment.id):
        if not seat.booking_id:
            seat.expires_at = now
    payment.status = status


@router.post("/{hold_id}/checkout")
def checkout(hold_id: UUID, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    event_id = db.scalar(select(Reservation.event_id).where(
        Reservation.hold_id == hold_id, Reservation.user_id == user.id
    ))
    if event_id is None:
        raise HTTPException(404, "Reservation not found.")
    event = db.get(Event, event_id, with_for_update={"read": True})
    seats = lock_seats(db, hold_id)
    now = db.scalar(select(func.clock_timestamp()))
    if not event or not seats or event.starts_at <= now or any(
        s.user_id != user.id or s.event_id != event_id or s.booking_id or s.expires_at <= now
        for s in seats
    ):
        raise HTTPException(409, "Reservation is no longer available.")

    # Serialize double clicks on the seats. An existing session is reused, never replaced.
    payment = db.get(Payment, hold_id)
    if payment:
        if payment.status not in OPEN or payment.expires_at <= now:
            raise HTTPException(409, "Checkout is closed.")
        session = stripe_call(stripe_client().v1.checkout.sessions.retrieve, payment.session_id)
    else:
        # Stripe requires at least 30 minutes. Derive a stable timestamp from the
        # original hold so a network retry sends identical idempotency parameters.
        end = min(seats[0].expires_at + timedelta(minutes=31), event.starts_at)
        if end < now + timedelta(minutes=31):
            raise HTTPException(409, "Checkout closes 31 minutes before the event.")
        unit = seats[0].unit_cents
        origin = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
        metadata = {"hold_id": str(hold_id)}
        params = {
            "mode": "payment",
            # Stripe's Endive API filters eligible Checkout methods with this field.
            "allowed_payment_method_types": ["card"],
            "line_items": [{
                "quantity": len(seats),
                "price_data": {"currency": "usd", "unit_amount": unit,
                               "product_data": {"name": f"SeatFlow event #{event_id}"}},
            }],
            "metadata": metadata,
            "payment_intent_data": {"metadata": metadata},
            "expires_at": int(end.timestamp()),
            "success_url": f"{origin}/payment/success/{hold_id}",
            "cancel_url": f"{origin}/payment/cancel/{hold_id}",
        }
        session = stripe_call(stripe_client().v1.checkout.sessions.create, params,
                              options={"idempotency_key": f"checkout-{hold_id}"})
        expires = datetime.fromtimestamp(session.expires_at, timezone.utc)
        if db.scalar(select(func.clock_timestamp())) >= seats[0].expires_at:
            raise HTTPException(409, "Reservation expired before checkout opened.")
        payment = Payment(id=hold_id, user_id=user.id, event_id=event_id,
                          seats=[s.seat for s in seats], amount_cents=unit * len(seats),
                          status="pending", session_id=session.id, expires_at=expires)
        db.add(payment)
        for seat in seats:
            seat.expires_at = expires

    if session.livemode or session.status != "open" or not session.url:
        raise HTTPException(409, "This checkout is no longer open.")
    db.commit()
    return {"url": session.url}


@router.get("/{payment_id}")
def payment_status(payment_id: UUID, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    payment = db.get(Payment, payment_id)
    if not payment or payment.user_id != user.id:
        raise HTTPException(404, "Payment not found.")
    event = db.get(Event, payment.event_id)
    status = payment.status
    if status in OPEN and payment.expires_at <= db.scalar(select(func.clock_timestamp())):
        status = "expired"
    booking_id = db.scalar(select(Booking.id).where(Booking.payment_id == payment_id))
    return {"status": status, "booking_id": booking_id, "event_id": event.id,
            "event_name": event.name, "seats": payment.seats, "amount_cents": payment.amount_cents}


@router.post("/{payment_id}/cancel")
def cancel(payment_id: UUID, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    payment = db.get(Payment, payment_id, with_for_update=True)
    if not payment or payment.user_id != user.id:
        raise HTTPException(404, "Payment not found.")
    if payment.status in OPEN:
        # The cancel URL alone proves nothing. Close the remote session first.
        if payment.expires_at > db.scalar(select(func.clock_timestamp())):
            session = stripe_call(stripe_client().v1.checkout.sessions.expire, payment.session_id,
                                  options={"idempotency_key": f"cancel-{payment_id}"})
            if session.livemode or session.status != "expired":
                raise HTTPException(409, "Checkout has not closed.")
            release(db, payment, "cancelled")
        else:
            release(db, payment, "expired")
        db.commit()
    return {"status": payment.status}


def settle(db, payment, obj, *, allow_refund=True):
    # Verify the entire original group under lock. Never recreate lost seats.
    seats = lock_seats(db, payment.id)
    now = db.scalar(select(func.clock_timestamp()))
    if (payment.status in OPEN and now < payment.expires_at
            and db.get(Event, payment.event_id).starts_at > now
            and obj["amount_total"] == payment.amount_cents and obj["currency"] == "usd"
            and [s.seat for s in seats] == payment.seats
            and all(s.event_id == payment.event_id and s.user_id == payment.user_id
                    and not s.booking_id and s.expires_at > now for s in seats)):
        payment.intent_id = obj["payment_intent"]
        booking = Booking(payment_id=payment.id)
        db.add(booking)
        db.flush()
        for seat in seats:
            seat.booking_id = booking.id
        payment.status = "paid"
        db.add(BookingOutbox(booking_id=booking.id, payload={
            "booking_id": str(booking.id),
            "event_id": payment.event_id,
            "seats": payment.seats,
            "amount_cents": payment.amount_cents,
            "currency": "usd",
            "confirmed_at": booking.confirmed_at.isoformat(),
        }))
    elif allow_refund:
        payment.intent_id = obj["payment_intent"]
        # A delayed success may arrive after another customer took the seats.
        # Reuse the refund key if Stripe succeeds but the DB commit is interrupted.
        refund = stripe_call(stripe_client().v1.refunds.create,
                             {"payment_intent": payment.intent_id},
                             options={"idempotency_key": f"refund-{payment.id}"})
        payment.refund_id = refund.id
        release(db, payment, refund_status(refund.status))


def verify_checkout(db, payment, expected_intent=None):
    """Recover a missing completion event using only Stripe reads."""
    if payment.status not in OPEN or payment.refund_id:
        return
    if payment.expires_at <= db.scalar(select(func.clock_timestamp())):
        return

    # Always use the stored session ID. Neither a redirect nor a successful
    # PaymentIntent alone proves that this reservation was paid in full.
    session = stripe_call(
        stripe_client().v1.checkout.sessions.retrieve, payment.session_id,
        {"expand": ["payment_intent.latest_charge"]},
    ).to_dict()
    intent = session.get("payment_intent")
    charge = intent.get("latest_charge") if isinstance(intent, dict) else None
    if not isinstance(charge, dict):
        return
    if not (
        session.get("id") == payment.session_id
        and session.get("mode") == "payment" and session.get("status") == "complete"
        and session.get("payment_status") == "paid"
        and all(item.get("livemode") is False for item in (session, intent, charge))
        and all((item.get("metadata") or {}).get("hold_id") == str(payment.id)
                for item in (session, intent))
        and intent.get("id") and charge.get("payment_intent") == intent["id"]
        and expected_intent in (None, intent["id"])
        and intent.get("status") == charge.get("status") == "succeeded"
        and session.get("currency") == intent.get("currency") == charge.get("currency") == "usd"
        and session.get("amount_total") == intent.get("amount_received")
        == charge.get("amount_captured") == payment.amount_cents
        and charge.get("paid") is True and charge.get("captured") is True
        and charge.get("amount_refunded") == 0 and charge.get("disputed") is False
    ):
        logger.warning("Stripe verification did not match an eligible payment")
        return

    # A webhook may have committed while we waited for Stripe. Refresh under
    # its same lock before checking ownership and expiry in settle().
    current = db.get(Payment, payment.id, populate_existing=True, with_for_update=True)
    if (current.status in OPEN and not current.refund_id
            and current.session_id == session["id"] and current.intent_id in (None, intent["id"])):
        settle(db, current, {**session, "payment_intent": intent["id"]}, allow_refund=False)


@router.post("/{payment_id}/verify")
def verify_payment(payment_id: UUID, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    payment = db.get(Payment, payment_id)
    if not payment or payment.user_id != user.id:
        raise HTTPException(404, "Payment not found.")
    verify_checkout(db, payment)
    db.commit()
    return payment_status(payment_id, db, user)


def refund_status(status):
    if status == "succeeded":
        return "refunded"
    return "refund_failed" if status in ("failed", "canceled") else "refund_pending"


def process_event(db, kind, obj):
    # Lock the payment before testing its state. Duplicate or out-of-order
    # deliveries cannot undo a booking, issue another refund or release new holds.
    payment = None
    if kind in ("refund.updated", "refund.failed"):
        payment = db.scalar(select(Payment).where(Payment.refund_id == obj["id"]).with_for_update())
        if payment and payment.status == "refund_pending":
            payment.status = refund_status(obj["status"])
    elif kind in ("payment_intent.payment_failed", "payment_intent.succeeded"):
        try:
            hold_id = UUID((obj.get("metadata") or {}).get("hold_id", ""))
        except ValueError:
            return
        succeeded = kind == "payment_intent.succeeded"
        payment = db.get(Payment, hold_id, with_for_update=not succeeded)
        if payment and succeeded:
            verify_checkout(db, payment, expected_intent=obj["id"])
        elif payment and payment.status in OPEN:
            payment.status = "failed"
            payment.intent_id = obj["id"]
    elif kind in ("checkout.session.completed", "checkout.session.expired",
                  "checkout.session.async_payment_failed", "checkout.session.async_payment_succeeded"):
        payment = db.scalar(select(Payment).where(Payment.session_id == obj["id"]).with_for_update())
        if not payment:
            logger.warning("Stripe %s had no matching Checkout session", kind)
            return
        if payment.status == "paid" or payment.refund_id:
            return
        if kind == "checkout.session.expired" and payment.status in OPEN:
            release(db, payment, "expired")
        elif kind == "checkout.session.async_payment_failed" and payment.status in OPEN:
            release(db, payment, "failed")
        elif (kind in ("checkout.session.completed", "checkout.session.async_payment_succeeded")
              and obj.get("payment_status") == "paid" and obj.get("mode") == "payment"
              and obj.get("payment_intent") and (obj.get("metadata") or {}).get("hold_id") == str(payment.id)):
            settle(db, payment, obj)
        else:
            logger.warning("Stripe %s did not meet settlement conditions", kind)
    outcome = payment.status if payment else "ignored"
    db.commit()
    logger.info("Stripe event %s processed, outcome=%s", kind, outcome)


@router.post("/stripe/webhook")
async def webhook(request: Request, db: Session = Depends(get_db)):
    # Signature verification needs the exact body bytes, before JSON conversion.
    try:
        event = stripe.Webhook.construct_event(
            await request.body(), request.headers.get("stripe-signature", ""), signing_secret()
        ).to_dict()
    except (ValueError, stripe.SignatureVerificationError, KeyError):
        raise HTTPException(400, "Invalid Stripe webhook.") from None
    obj = event["data"]["object"]
    # Refund objects may omit livemode. The signed event must explicitly be test mode.
    if event.get("livemode") is not False or obj.get("livemode", False) is not False:
        raise HTTPException(400, "Only test events are accepted.")
    await run_in_threadpool(process_event, db, event["type"], obj)
    return {"received": True}
