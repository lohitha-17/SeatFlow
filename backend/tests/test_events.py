# Import tools for generating unique test data
from datetime import datetime, timedelta, timezone
from uuid import uuid4

# Import FastAPI's HTTP testing client
from fastapi.testclient import TestClient

# Import database session management
from sqlalchemy.orm import Session

# Import our FastAPI application
from backend.main import app

# Import our database engine and session dependency
from backend.database import engine, get_db


# Create a temporary user and return authentication headers
def create_test_user(client, name):

    # Generate a unique email for every test execution
    email = f"{name.lower()}-{uuid4().hex}@example.com"

    # Use a temporary password exclusively for testing
    password = uuid4().hex

    # Register the test user
    response = client.post("/auth/register", json={
        "full_name": name,
        "email": email,
        "password": password
    })

    # Verify successful registration
    assert response.status_code == 201

    # Authenticate the test user
    response = client.post("/auth/login", json={
        "email": email,
        "password": password
    })

    # Verify successful authentication
    assert response.status_code == 200

    # Extract the JWT access token
    token = response.json()["access_token"]

    # Return authorization headers for protected requests
    return {"Authorization": f"Bearer {token}"}


# Test the complete event management lifecycle
def test_event_lifecycle(monkeypatch):

    # Open an isolated database transaction
    with engine.connect() as connection:
        transaction = connection.begin()

        # Keep application commits inside the test transaction
        def override_get_db():
            with Session(
                bind=connection,
                join_transaction_mode="create_savepoint"
            ) as db:
                yield db

        # Temporarily replace the application's database dependency
        monkeypatch.setitem(
            app.dependency_overrides,
            get_db,
            override_get_db
        )

        try:
            # Initialize the API testing client
            with TestClient(app) as client:

                # Create temporary organizer and secondary accounts
                organizer = create_test_user(client, "Organizer")
                attendee = create_test_user(client, "Attendee")

                # Prepare an event scheduled 30 days from today
                event_data = {
                    "name": "Demo Tech Summit",
                    "description": "Conference on modern software engineering.",
                    "venue": "New York Convention Center",
                    "starts_at": (
                        datetime.now(timezone.utc)
                        + timedelta(days=30)
                    ).isoformat()
                }

                # TEST 1: Organizer creates an event
                response = client.post(
                    "/events", json=event_data, headers=organizer
                )
                assert response.status_code == 201

                # Store the generated event ID
                event_id = response.json()["id"]
                url = f"/events/{event_id}"

                # TEST 2: Retrieve the created event
                response = client.get(url)
                assert response.status_code == 200
                assert response.json()["name"] == "Demo Tech Summit"

                # TEST 3: Organizer updates her own event
                response = client.patch(
                    url,
                    json={"venue": "Chicago Convention Center"},
                    headers=organizer
                )
                assert response.status_code == 200
                assert response.json()["venue"] == "Chicago Convention Center"

                # TEST 4: Attendee cannot modify Organizer's event
                response = client.patch(
                    url,
                    json={"venue": "Unauthorized Venue"},
                    headers=attendee
                )
                assert response.status_code == 403

                # TEST 5: Attendee cannot delete Organizer's event
                response = client.delete(url, headers=attendee)
                assert response.status_code == 403

                # TEST 6: Organizer deletes her own event
                response = client.delete(url, headers=organizer)
                assert response.status_code == 204

                # TEST 7: Deleted event should no longer exist
                response = client.get(url)
                assert response.status_code == 404

        finally:
            # Remove temporary test records, even if a test fails
            transaction.rollback()
