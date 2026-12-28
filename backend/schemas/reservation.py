from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Existing and new events share a layout without needing a data backfill.
ROWS = [[f"{row}{number}" for number in range(1, 9)] for row in "ABCDEF"]
SEATS = {seat for row in ROWS for seat in row}


class ReservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seats: list[str] = Field(min_length=1, max_length=len(SEATS))

    @field_validator("seats")
    @classmethod
    def validate_seats(cls, seats: list[str]) -> list[str]:
        if len(set(seats)) != len(seats) or not SEATS.issuperset(seats):
            raise ValueError("Choose distinct seats from the event layout")
        return sorted(seats)


class ReservationResponse(BaseModel):
    seats: list[str]
    expires_at: datetime
    hold_id: UUID
    amount_cents: int


class SeatMap(BaseModel):
    rows: list[list[str]]
    held: list[str]
    booked: list[str]
    unit_cents: int
    closed: bool
    hold_minutes: int
