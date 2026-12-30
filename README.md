# SeatFlow

SeatFlow is a full-stack ticket booking application that lets people find an event, hold adjacent seats and pay through Stripe Checkout in test mode. The central engineering problem is deciding who owns a seat when two buyers act on the same availability information.

[Run locally](#run-locally) · [Three-minute demo](docs/demo-guide.md) · [Interview preparation](docs/interview-preparation.md) · [Stripe setup](docs/stripe-test-mode.md)

## Business problem and solution

Two buyers can both see C4 as available. One might select C4 and C5 together while another requests just C4. Selling C4 twice would break the booking promise. Holding only C5 for the first buyer would split their group.

SeatFlow gives PostgreSQL the final decision. A reservation succeeds for the whole selection or rolls back. A temporary hold protects the seats while the buyer checks out. The backend confirms a booking only after verifying payment and rechecking the original seats under lock.

## What you can demonstrate

- **Discovery** — Search the first 100 upcoming events by name, venue or description. Open event details with the start time in the browser's local time zone.
- **Buyer accounts** — Register, sign in and return to an event with the selected seats. Sign out from the session bar.
- **Seat selection** — Choose from 48 seats per event, see held and booked seats, and review the server-calculated USD total.
- **Checkout** — Open Stripe-hosted test Checkout, resume an open session or explicitly cancel to release seats.
- **Confirmation** — See the booking UUID after verification. A second buyer sees the seats marked as booked.
- **Organizer API** — Create events as a signed-in user and manage your own events through FastAPI's interactive docs. Events with payment records cannot be deleted.

The demo runs locally. Stripe Checkout and event cover images use external services. The project has no live payment flow, background reconciliation worker or organizer dashboard.

## Architecture

| Layer | Tools | Responsibility |
| --- | --- | --- |
| Browser | React, TypeScript, React Router, Tailwind CSS, Lucide | Routes, forms, seat map and payment result |
| Client data | TanStack Query, Fetch, Vite | Queries, mutations, polling and local API proxy |
| API | Python, FastAPI, Pydantic, PyJWT, pwdlib | Validation, authentication, ownership and settlement |
| Persistence | PostgreSQL 17, SQLAlchemy, psycopg, Alembic | Transactions, locks, constraints and schema migrations |
| Payments | Stripe Python SDK, hosted Checkout, Stripe CLI | Test sessions, signed events, verification and refunds |
| Development | Docker Compose, pytest, FastAPI TestClient, Oxlint | Local database and repeatable checks |

```mermaid
flowchart LR
    Buyer[Browser] -->|Open SeatFlow| Vite[Vite on port 5173]
    Vite -->|Proxy /api requests| API[FastAPI on port 8000]
    API -->|SQLAlchemy and psycopg| PG[(PostgreSQL on port 5433)]
    API -->|Create or verify session| Stripe[Stripe sandbox]
    Buyer -->|Follow hosted Checkout URL| Stripe
    Stripe -->|Return to success or cancel route| Buyer
    Stripe -->|Sandbox events| CLI[Stripe CLI]
    CLI -->|Signed webhook| API
    Alembic[Alembic] -->|Apply migrations| PG
```

Only PostgreSQL runs in Compose. Vite removes the `/api` prefix before forwarding to FastAPI. The Stripe CLI sends webhooks directly to FastAPI. The browser sends the hold ID for Checkout and never supplies a price.

## Database design

```mermaid
erDiagram
    USERS ||--o{ EVENTS : organizes
    USERS ||--o{ RESERVATIONS : holds
    USERS ||--o{ PAYMENTS : initiates
    EVENTS ||--o{ RESERVATIONS : contains
    EVENTS ||--o{ PAYMENTS : receives
    PAYMENTS ||--o| BOOKINGS : confirms
    BOOKINGS o|--|{ RESERVATIONS : secures

    USERS {
        int id PK
        string full_name
        string email UK
        string password_hash
        timestamp created_at
    }
    EVENTS {
        int id PK
        int organizer_id FK
        string name
        string description
        string venue
        timestamp starts_at
        timestamp created_at
    }
    RESERVATIONS {
        int event_id PK, FK
        string seat PK
        int user_id FK
        uuid hold_id
        int unit_cents
        timestamp expires_at
        uuid booking_id FK
    }
    PAYMENTS {
        uuid id PK
        int event_id FK
        int user_id FK
        string[] seats
        int amount_cents
        string status
        string session_id UK
        string intent_id UK
        string refund_id UK
        timestamp expires_at
    }
    BOOKINGS {
        uuid id PK
        uuid payment_id FK, UK
        timestamp confirmed_at
    }
```

The seat map comes from [six rows of eight labels](backend/schemas/reservation.py). A seat gets a reservation row when first claimed. The composite key is `(event_id, seat)`. A new group shares a `hold_id`, which becomes `payments.id` at checkout. This is an application-level link. Expired reservation rows can be reused, so the payment retains its original seat list. A booking has its own UUID and a unique payment reference. Each confirmed seat points to that booking.

## How a booking works

### Authentication

1. [Registration](backend/routers/auth.py) validates the name, email and 12–128 character password. The API lowercases the email and hashes the password with Argon2. A unique email constraint prevents duplicate accounts.
2. Login verifies the password and returns a 30-minute HS256 JWT. The [authentication dependency](backend/dependencies.py) verifies the bearer token and loads the user identified by its subject.
3. React holds the token in memory. Before the hosted redirect it temporarily saves the token in the same tab's session storage. On return the app reads and removes it. A normal reload may require another sign-in. Sign-out clears client state.

### Seat reservation and concurrency control

[Reserve seats](backend/routers/reservations.py) validates distinct seat labels, sorts them into a consistent lock order and takes a shared lock on the event. The initial deadline is the earlier of five minutes from database time and event start.

PostgreSQL inserts each seat or updates an existing row **only if its hold expired and it has no booking**. The API counts the rows returned. A missing seat causes a rollback and HTTP 409. The seat map refreshes every five seconds while active. A stale map cannot override the database decision.

### Payment and reconciliation

1. [Checkout](backend/routers/payments.py) locks the group and checks ownership, expiry and event time. It multiplies the stored unit price by the number of seats. A stable idempotency key and the saved session ID protect retries.
2. Stripe requires a [minimum session lifetime of 30 minutes](https://docs.stripe.com/payments/checkout/managing-limited-inventory). SeatFlow adds 31 minutes to the original deadline, capped at event start, and requires at least 31 minutes remaining to start a new session. It updates the holds to Stripe's returned expiration.
3. FastAPI verifies the webhook signature against the raw request body and rejects live events. A qualifying paid Checkout event can settle the group. A successful PaymentIntent event triggers a fresh Checkout lookup.
4. The [return page](frontend/src/pages/PaymentResult.tsx) polls local status every three seconds while unresolved. On the success route it can also request server verification immediately and then at 30-second intervals. Verification checks the stored session, metadata, captured charge, currency, amount, refund and dispute state.
5. Settlement locks the payment and seats, checks the original owner, group and deadline, then commits one booking and its seat links together. The redirect alone cannot issue a booking. A late paid Checkout webhook that cannot safely settle requests an idempotent test refund. The verification route cannot initiate refunds.
6. A declined card can be retried. On the cancellation page the buyer explicitly closes an open session before the API releases seats. Expired, unbooked seats become reusable without a cleanup task.

## API summary

Base URL [http://127.0.0.1:8000](http://127.0.0.1:8000) · [Interactive OpenAPI docs](http://127.0.0.1:8000/docs)

| Method | Path | Access and purpose |
| --- | --- | --- |
| GET | `/` | Public welcome response |
| POST | `/auth/register` | Public account creation |
| POST | `/auth/login` | Public sign-in with JSON email and password |
| GET | `/auth/me` | Signed-in user's profile |
| GET | `/events` | Public upcoming events with `skip` and `limit` |
| POST | `/events` | Signed-in user becomes organizer |
| GET | `/events/{event_id}` | Public event details |
| PATCH | `/events/{event_id}` | Organizer edits an event |
| DELETE | `/events/{event_id}` | Organizer deletes an event without payment records |
| GET | `/events/{event_id}/seats` | Public layout, price and availability |
| POST | `/events/{event_id}/reservations` | Signed-in group hold, e.g. `{"seats":["C4","C5"]}` |
| POST | `/payments/{hold_id}/checkout` | Holder opens or reuses Checkout |
| GET | `/payments/{payment_id}` | Owner reads status and booking ID |
| POST | `/payments/{payment_id}/verify` | Owner requests Stripe verification |
| POST | `/payments/{payment_id}/cancel` | Owner closes an open session |
| POST | `/payments/stripe/webhook` | Signed Stripe test events |

## Run locally

The commands assume a macOS or Linux shell in the repository root. The verified environment used Python 3.14.5, Node.js 22.23.2 and npm 10.9.8. Install Docker with Compose and start the Docker engine. Install the Stripe CLI for the payment demo.

### 1. Install dependencies

```sh
python3.14 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
test -f .env || cp .env.example .env
```

### 2. Set environment variables

Edit the root `.env` privately. Keep existing credentials when reusing a database volume. Use independent random values for the database password and signing key on a fresh installation. Never commit this file or place secrets in frontend variables.

| Variable | Local configuration |
| --- | --- |
| `POSTGRES_PASSWORD` | Required by Compose and the API. Must match the initialized database. |
| `JWT_SECRET_KEY` | Required for token signing. Use a private random key of at least 32 bytes. |
| `STRIPE_SECRET_KEY` | Stripe sandbox secret key for Checkout. Only test keys are accepted. |
| `STRIPE_WEBHOOK_SECRET` | Signing secret from the active local Stripe CLI listener. |
| `TICKET_PRICE_CENTS` | Integer USD cents per seat. Defaults to `2500` ($25.00). |
| `FRONTEND_URL` | Exact browser origin for Checkout returns. Defaults to `http://localhost:5173`. |

The API can run without Stripe keys for discovery, authentication, reservations and mocked tests. For payments, follow the [sandbox guide](docs/stripe-test-mode.md) before starting FastAPI. No Stripe frontend key is required.

### 3. Start the database and migrate

```sh
docker compose up -d db
docker compose exec -T db pg_isready -U seatflow_user -d seatflow_db
backend/.venv/bin/python -m alembic upgrade head
```

Wait for the readiness check to report accepting connections before migrating. The database listens on the host at `127.0.0.1:5433`. The named volume persists data between runs.

### 4. Run the services

For payments, run these commands in a dedicated terminal. Authenticate the CLI with the same sandbox as the API key. Keep the signing secret off camera and set it in `.env`.

```sh
stripe login
stripe listen --all-snapshot --forward-to http://127.0.0.1:8000/payments/stripe/webhook
```

Start the API in another terminal.

```sh
backend/.venv/bin/python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Start the web client in a third terminal.

```sh
npm --prefix frontend run dev -- --port 5173 --strictPort
```

Open [SeatFlow](http://localhost:5173). A fresh database starts empty. Follow the [demo setup](docs/demo-guide.md#prepare-the-recording) to create an event through Swagger. Stop foreground processes with Ctrl+C and stop PostgreSQL with `docker compose stop db`.

## Tests and verification

Run from the root with PostgreSQL ready and migrations applied.

```sh
backend/.venv/bin/python -m pytest -q
backend/.venv/bin/python -m alembic check
npm --prefix frontend run lint
npm --prefix frontend run build
```

| Local check | Verified result |
| --- | --- |
| pytest | 19 passed. One existing Starlette TestClient deprecation warning about HTTPX. |
| Alembic | No pending schema differences. |
| Oxlint | Passed. |
| TypeScript and Vite | Production build passed. |

Tests use PostgreSQL. The event lifecycle test rolls back an outer transaction. Reservation and payment tests use temporary schemas so separate connections can observe real commits. Stripe API calls are mocked and synthetic webhook signatures are checked by the SDK. The suite does not make payments or measure production throughput.

For a focused walkthrough, see the [reservation race](backend/tests/test_reservations.py), [payment recovery tests](backend/tests/test_payments.py) and [interview guide](docs/interview-preparation.md).

## Relay booking notifications

After both projects' local setup, start the updated Relay API **before** starting
the publisher. Older Relay builds ignore the caller's event UUID. From SeatFlow
with PostgreSQL running, register one local receiver and run a simulated booking.

```sh
(cd ../Relay && docker compose up --build -d --wait --wait-timeout 90)
docker compose up -d db
backend/.venv/bin/python -m alembic upgrade head
export RELAY_API_URL=http://127.0.0.1:8001
export RELAY_ENDPOINT_ID=$(curl -fsS --max-time 5 "$RELAY_API_URL/api/v1/endpoints" \
  -H 'Content-Type: application/json' \
  -d '{"name":"SeatFlow","url":"http://demo-receiver:9000/bookings"}' | \
  python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
RUN_RELAY_DEMO=1 backend/.venv/bin/python -m pytest -q -s backend/tests/test_payments.py::test_relay_demo
```

The test uses a temporary SeatFlow schema, a mocked Stripe SDK and a signed
fixture. It retries an unavailable local connection, repeats publication and
checks Relay's delivery history for 503 then 200. The Relay event remains
visible in **Events** and **Deliveries** at http://localhost:5174 after starting
`npm --prefix ../Relay/frontend run dev`. Reuse the endpoint UUID for later runs.

For ongoing delivery, set the two exported values in SeatFlow's local `.env`
and run `backend/.venv/bin/python -m backend.outbox` alongside the API.
New paid bookings always queue in the settlement transaction, even when the
publisher is stopped. Existing bookings are untouched. The publisher retries
until acknowledged with delays from 2 to 256 seconds. Keep the endpoint stable
across retries. Check configuration if HTTP 409 or 422 persists. Relay handles
downstream retries and replay after acceptance.
