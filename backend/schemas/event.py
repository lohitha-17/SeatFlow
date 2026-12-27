# Import tools for working with dates and time zones
from datetime import datetime, timezone

# Import the tool for validating an entire request
from pydantic import model_validator
# Import Pydantic tools for data validation
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
    field_validator
)


# Define the information required to create an event
class EventCreate(BaseModel):

    # Remove unnecessary spaces from text fields
    model_config = ConfigDict(str_strip_whitespace=True)

    # Require an event name between 3 and 200 characters
    name: str = Field(min_length=3, max_length=200)

    # Require a meaningful event description
    description: str = Field(min_length=10)

    # Require a valid venue name
    venue: str = Field(min_length=2, max_length=255)

    # Require an event date with a time zone
    starts_at: AwareDatetime

    # Validate the event's starting date
    @field_validator("starts_at")
    @classmethod
    def validate_future_date(cls, value: datetime) -> datetime:

        # Prevent users from creating events in the past
        if value <= datetime.now(timezone.utc):
            raise ValueError("Event date must be in the future")

        return value


# Define the information returned by the event API
class EventResponse(BaseModel):

    # Return event identification and details
    id: int
    name: str
    description: str
    venue: str
    starts_at: datetime

    # Return the organizer's user ID
    organizer_id: int

    # Return the event creation timestamp
    created_at: datetime

    # Allow Pydantic to read SQLAlchemy database objects
    model_config = ConfigDict(from_attributes=True)


    # Define the fields that an organizer can update
class EventUpdate(BaseModel):

    # Remove extra spaces and reject unexpected fields
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    # Allow updating the event name
    name: str | None = Field(
        default=None, min_length=3, max_length=200
    )

    # Allow updating the event description
    description: str | None = Field(
        default=None, min_length=10
    )

    # Allow updating the venue
    venue: str | None = Field(
        default=None, min_length=2, max_length=255
    )

    # Allow rescheduling the event
    starts_at: AwareDatetime | None = None

    # Validate the submitted changes
    @model_validator(mode="after")
    def validate_updates(self):

        # Reject requests without any changes
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")

        # Prevent existing fields from being cleared with null
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        # Prevent rescheduling an event into the past
        if self.starts_at and self.starts_at <= datetime.now(timezone.utc):
            raise ValueError("Event date must be in the future")

        return self