import os
from datetime import timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models.event import Event
from backend.models.reservation import Reservation
from backend.models.user import User
from backend.schemas.reservation import (
    ROWS, ReservationCreate, ReservationResponse, SeatMap,
)

router = APIRouter(prefix="/events", tags=["Reservations"])
EventId = Annotated[int, Path(gt=0, le=2147483647)]
HOLD_MINUTES = 5
UNIT_CENTS = int(os.getenv("TICKET_PRICE_CENTS", "2500"))
if not 50 <= UNIT_CENTS <= 2_000_000:
    raise ValueError("Invalid demo ticket price in cents")


@router.get("/{event_id}/seats")
def get_seats(event_id: EventId, db: Session = Depends(get_db)) -> SeatMap:
    closed = db.scalar(select(Event.starts_at <= func.statement_timestamp()).where(
        Event.id == event_id
    ))
    if closed is None:
        raise HTTPException(404, "Event not found")

    # Expired holds immediately disappear from availability checks without a cleanup job.
    held = db.scalars(select(Reservation.seat).where(
        Reservation.event_id == event_id,
        Reservation.expires_at > func.statement_timestamp(),
        Reservation.booking_id.is_(None),
    ).order_by(Reservation.seat)).all()
    booked = db.scalars(select(Reservation.seat).where(
        Reservation.event_id == event_id, Reservation.booking_id.is_not(None)
    ).order_by(Reservation.seat)).all()
    return SeatMap(rows=ROWS, held=list(held), booked=list(booked), unit_cents=UNIT_CENTS,
                   closed=closed, hold_minutes=HOLD_MINUTES)


@router.post("/{event_id}/reservations", status_code=201)
def reserve_seats(
    event_id: EventId,
    request: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReservationResponse:
    # A shared lock allows concurrent reservations while keeping the event stable.
    starts_at = db.scalar(select(Event.starts_at).where(
        Event.id == event_id
    ).with_for_update(read=True))
    if starts_at is None:
        raise HTTPException(404, "Event not found")

    now = db.scalar(select(func.clock_timestamp()))
    if starts_at <= now:
        raise HTTPException(409, "This event has already started.")
    expires_at = min(now + timedelta(minutes=HOLD_MINUTES), starts_at)

    # Acquire keys in the same order for overlapping requests. PostgreSQL checks
    # expiration under the row lock, so two users cannot claim the same seat.
    hold_id = uuid4()
    claim = insert(Reservation).values([
        dict(hold_id=hold_id, unit_cents=UNIT_CENTS, event_id=event_id,
             seat=seat, user_id=current_user.id, expires_at=expires_at)
        for seat in request.seats
    ])
    claim = claim.on_conflict_do_update(
        index_elements=[Reservation.event_id, Reservation.seat],
        set_={"hold_id": hold_id, "unit_cents": UNIT_CENTS,
              "user_id": claim.excluded.user_id, "expires_at": claim.excluded.expires_at},
        where=(Reservation.expires_at <= now) & Reservation.booking_id.is_(None),
    ).returning(Reservation.seat)

    claimed = db.scalars(claim).all()
    if len(claimed) != len(request.seats) or db.scalar(select(func.clock_timestamp())) >= expires_at:
        # Never leave a partial group held when one seat is unavailable.
        db.rollback()
        raise HTTPException(409, "Seats unavailable. Review the updated seat map.")

    db.commit()
    return ReservationResponse(seats=request.seats, expires_at=expires_at, hold_id=hold_id,
                               amount_cents=len(request.seats) * UNIT_CENTS)
