from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.models.event import Event
from backend.models.reservation import Reservation
from backend.models.user import User


URL = "/events/1/reservations"


def test_auth_and_validation(booking):
    client, alice, _, _ = booking
    payload = {"seats": ["A1"]}
    assert client.post(URL, json=payload).status_code == 401
    assert client.post(URL, json=payload, headers={"Authorization": "Bearer invalid"}).status_code == 401
    for seats in ([], ["A1", "A1"], ["G1"], ["A9"]):
        assert client.post(URL, headers=alice, json={"seats": seats}).status_code == 422
    assert client.post("/events/3/reservations", headers=alice, json=payload).status_code == 404
    assert client.get("/events/3/seats").status_code == 404
    assert client.get("/events/1/seats").json()["held"] == []


def test_atomic_group_and_event_isolation(booking):
    client, alice, bob, _ = booking
    payload = {"seats": ["B2", "B1"]}
    response = client.post(URL, headers=alice, json=payload)
    assert response.status_code == 201
    assert response.json()["seats"] == ["B1", "B2"]
    assert client.post(URL, headers=alice, json=payload).status_code == 409
    conflict = client.post(URL, headers=bob, json={"seats": ["A1", "B2"]})
    assert conflict.status_code == 409
    assert client.get("/events/1/seats").json()["held"] == ["B1", "B2"]
    assert client.post("/events/2/reservations", headers=bob, json=payload).status_code == 201


def test_expiration_and_event_cutoff(booking):
    client, alice, bob, isolated = booking
    payload = {"seats": ["A1"]}
    response = client.post(URL, headers=alice, json=payload)
    with Session(isolated) as db:
        now = db.scalar(select(func.clock_timestamp()))
        remaining = datetime.fromisoformat(response.json()["expires_at"]) - now
        assert 290 < remaining.total_seconds() <= 300
        db.execute(update(Reservation).values(expires_at=now))
        start = now + timedelta(minutes=1)
        db.execute(update(Event).where(Event.id == 1).values(starts_at=start))
        db.commit()

    assert client.get("/events/1/seats").json()["held"] == []
    response = client.post(URL, headers=bob, json=payload)
    assert response.status_code == 201
    assert datetime.fromisoformat(response.json()["expires_at"]) == start
    with Session(isolated) as db:
        assert db.get(Reservation, (1, "A1")).user_id == db.scalar(
            select(User.id).where(User.full_name == "Bob")
        )
        db.execute(update(Event).where(Event.id == 1).values(starts_at=now))
        db.commit()
    assert client.get("/events/1/seats").json()["closed"]
    assert client.post(URL, headers=alice, json={"seats": ["A2"]}).status_code == 409


def test_concurrent_reservations(booking):
    client, alice, bob, isolated = booking
    ready = Barrier(2)

    def claim(headers):
        ready.wait(timeout=5)
        return client.post(URL, headers=headers, json={"seats": ["C4"]}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, [alice, bob]))
    assert sorted(results) == [201, 409]
    with Session(isolated) as db:
        winner = "Alice" if results[0] == 201 else "Bob"
        assert db.scalars(select(User.full_name).join(Reservation)).all() == [winner]
