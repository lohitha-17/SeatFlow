# Import FastAPI tools for creating API endpoints
from fastapi import APIRouter, Depends, status

# Import the database session type
from sqlalchemy.orm import Session

# Import our database session dependency
from backend.database import get_db

# Import our authentication dependency
from backend.dependencies import get_current_user

# Import our Event and User database models
from backend.models.event import Event
from backend.models.payment import Payment
from backend.models.user import User

# Import our event validation and response schemas
# Import schemas for creating, retrieving and updating events
from backend.schemas.event import EventCreate, EventResponse, EventUpdate
# Import tools for working with dates and time zones
from datetime import datetime, timezone

# Import the SQLAlchemy tool for retrieving records
from sqlalchemy import select

# Import Query to validate pagination parameters
from fastapi import Query

# Import tools for handling errors and validating URL parameters
from fastapi import HTTPException, Path

# Create a router for event management endpoints
router = APIRouter(
    prefix="/events",
    tags=["Events"]
)


# Create a protected endpoint for creating events
@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED
)
def create_event(
    event: EventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Create a new event using the submitted information
    new_event = Event(
        name=event.name,
        description=event.description,
        venue=event.venue,
        starts_at=event.starts_at,

        # Automatically assign the logged-in user as organizer
        organizer_id=current_user.id
    )

    # Add the new event to the database session
    db.add(new_event)

    # Permanently save the event in PostgreSQL
    db.commit()

    # Retrieve automatically generated values from the database
    db.refresh(new_event)

    # Return the newly created event
    return new_event


# Create a public endpoint to retrieve upcoming events
@router.get("", response_model=list[EventResponse])
def get_events(
    # Number of events to skip
    skip: int = Query(default=0, ge=0),

    # Number of events to return per request
    limit: int = Query(default=10, ge=1, le=100),

    # Provide a database session
    db: Session = Depends(get_db)
):
    # Retrieve upcoming events in chronological order
    statement = (
        select(Event)

        # Exclude events that have already started
        .where(Event.starts_at > datetime.now(timezone.utc))

        # Display the earliest upcoming events first
        .order_by(Event.starts_at, Event.id)

        # Skip records from previous pages
        .offset(skip)

        # Limit the number of results
        .limit(limit)
    )

    # Execute the query and retrieve matching events
    events = db.scalars(statement).all()

    # Return the list of upcoming events
    return events

# Create a public endpoint to retrieve a specific event
@router.get("/{event_id}", response_model=EventResponse)
def get_event(
    # Accept a positive event ID from the URL
    event_id: int = Path(gt=0, le=2147483647),

    # Provide a database session
    db: Session = Depends(get_db)
):
    # Search for the event using its primary key
    event = db.get(Event, event_id)

    # Return a 404 error if the event does not exist
    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    # Return the requested event details
    return event

# Create a protected endpoint for updating an event
@router.patch("/{event_id}", response_model=EventResponse)
def update_event(
    updates: EventUpdate,
    event_id: int = Path(gt=0, le=2147483647),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Retrieve the existing event from PostgreSQL
    event = db.get(Event, event_id)

    # Check whether the event exists
    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    # Ensure only the original organizer can edit the event
    if event.organizer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to update this event"
        )

    # Extract only the fields submitted by the organizer
    updated_fields = updates.model_dump(exclude_unset=True)

    # Apply each submitted change to the existing event
    for field, value in updated_fields.items():
        setattr(event, field, value)

    # Save the changes permanently in PostgreSQL
    db.commit()

    # Retrieve the updated information
    db.refresh(event)

    # Return the updated event
    return event


# Create a protected endpoint for deleting an event
@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_event(
    event_id: int = Path(gt=0, le=2147483647),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Retrieve the event from PostgreSQL
    event = db.get(Event, event_id, with_for_update=True)

    # Return 404 if the requested event does not exist
    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Event not found"
        )

    # Enforce ownership-based authorization
    # Only the original organizer can delete the event
    if event.organizer_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to delete this event"
        )

    # Payment records retain their event reference for reconciliation.
    if db.scalar(select(Payment.id).where(Payment.event_id == event_id).limit(1)):
        raise HTTPException(409, "Events with payment records cannot be deleted.")

    # Mark the event for deletion
    db.delete(event)

    # Permanently remove the event from PostgreSQL
    db.commit()