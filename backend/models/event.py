# Import datetime for event dates and timestamps
from datetime import datetime

# Import database column types and constraints
from sqlalchemy import String, Text, DateTime, ForeignKey, func

# Import tools for defining database columns
from sqlalchemy.orm import Mapped, mapped_column

# Import our shared database model foundation
from backend.database import Base


# Define the Event model for storing event information
class Event(Base):

    # Specify the table name in PostgreSQL
    __tablename__ = "events"

    # Unique identification number for each event
    id: Mapped[int] = mapped_column(primary_key=True)

    # Store the event name
    name: Mapped[str] = mapped_column(String(200))

    # Store a detailed description of the event
    description: Mapped[str] = mapped_column(Text)

    # Store the venue name or address
    venue: Mapped[str] = mapped_column(String(255))

    # Store the event's starting date and time
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True
    )

    # Connect the event to the user who created it
    organizer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True
    )

    # Automatically record when the event was created
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )