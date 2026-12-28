from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Reservation(Base):
    __tablename__ = "reservations"

    # One reusable hold per seat per event, including after expiration.
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    seat: Mapped[str] = mapped_column(String(2), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    # Legacy rows can expire normally. Every new hold gets a fresh identity.
    hold_id: Mapped[UUID | None] = mapped_column(index=True)
    unit_cents: Mapped[int | None]
    booking_id: Mapped[UUID | None] = mapped_column(ForeignKey("bookings.id"))
