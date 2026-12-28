from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.database import Base, engine, get_db
from backend.main import app
from backend.tests.test_events import create_test_user


@pytest.fixture
def booking(monkeypatch):
    # Concurrent requests need separate transactions that can see real commits.
    # Scope every table to a fresh schema so no application records are touched.
    schema = "test_" + uuid4().hex
    isolated = engine.execution_options(schema_translate_map={None: schema})
    with isolated.begin() as connection:
        connection.execute(CreateSchema(schema))
        Base.metadata.create_all(connection)

    def sessions():
        with Session(isolated) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, sessions)
    try:
        with TestClient(app) as client:
            alice = create_test_user(client, "Alice")
            bob = create_test_user(client, "Bob")
            for name in ("Opening Night", "Closing Night"):
                response = client.post("/events", headers=alice, json={
                    "name": name, "venue": "Main Hall", "description": "Live concert",
                    "starts_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
                })
                assert response.status_code == 201
            yield client, alice, bob, isolated
    finally:
        with isolated.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
