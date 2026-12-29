# SeatFlow · Three-minute recording guide

**Story** — Two buyers want the same seats. Show how one buyer holds and pays for the group while the other sees availability change. End on the confirmed booking and the database-backed race test.

## Start the application

Complete the [one-time installation](../README.md#run-locally) first. Start Docker and open three terminals in the repository root. Use test mode only.

**Terminal 1 — PostgreSQL and Stripe**

```sh
docker compose up -d db
docker compose exec -T db pg_isready -U seatflow_user -d seatflow_db
backend/.venv/bin/python -m alembic upgrade head
stripe listen --all-snapshot --forward-to http://127.0.0.1:8000/payments/stripe/webhook
```

If PostgreSQL is starting, rerun the readiness check before migrating. Run `stripe login` first if the CLI is not authenticated. Confirm that the listener and API use the same Stripe sandbox. Copy the listener signing secret into the root `.env` privately if needed. Leave this terminal running and out of the recording.

**Terminal 2 — FastAPI**

```sh
backend/.venv/bin/python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 3 — React**

```sh
npm --prefix frontend run dev -- --port 5173 --strictPort
```

Open [SeatFlow](http://localhost:5173) and [FastAPI docs](http://127.0.0.1:8000/docs). Use the same frontend origin as `FRONTEND_URL` throughout Checkout.

## Prepare the recording

1. Record a browser window, keeping the editor, terminal history, Stripe CLI, personal profiles, autofill, notifications and developer tools off screen. Use a clean browser profile and a separate private window. Mask email, payment identifiers, address bar and booking UUID in the final cut.
2. Register two fictional buyers using distinct addresses under `example.com` and unique passwords of 12–128 characters. Use **Create account** and **Continue to sign in**. Sign in as Buyer A and Buyer B in separate windows.
3. Pick an event more than an hour away. For a fresh database, use Swagger **POST /auth/login** with a demo account, then **Authorize** with the returned access token in the HTTP Bearer field. Do this off camera. Any signed-in user can create an event. Generate a valid future timestamp locally.

   ```sh
   backend/.venv/bin/python -c 'from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc) + timedelta(days=30)).isoformat())'
   ```

   In **POST /events**, choose **Try it out**. Replace the timestamp placeholder below with that output and execute. Expect HTTP 201. Sign out of Swagger authorization and close the tab.

   ```json
   {
     "name": "City Lights Music Night",
     "description": "An evening of live music at the downtown concert hall.",
     "venue": "Riverside Hall",
     "starts_at": "REPLACE_WITH_FUTURE_TIMESTAMP"
   }
   ```

4. Refresh both event lists. Check that two adjacent seats are available, for example B3 and B4. Substitute another pair if necessary. At the default price two seats cost $50.00. Use fresh seats for each successful take. A completed sandbox checkout creates a persistent local booking.
5. Prepare the race test below in a separate cropped terminal. A dry run can end on the cancellation page with **Cancel and release seats**. Simply closing the hosted tab leaves the hold active.

## Three-minute walkthrough

| Time | Show | Suggested narration |
| --- | --- | --- |
| 0:00–0:20 | Open discovery, search for the event and click its card. | “SeatFlow lets two people browse the same live inventory. The interesting part happens when both want the same seat.” |
| 0:20–0:40 | Show date, venue, stage and availability. Use Buyer A to select B3 and B4. | “The browser shows a selection. No seat is protected until the API accepts the group.” |
| 0:40–1:05 | Show the same seats in Buyer B's window. In A click **Reserve seats**. Return to B and wait for the map to refresh. | “The original hold lasts up to five minutes. PostgreSQL checks each seat. A conflict rolls back the whole group.” |
| 1:05–1:25 | Show the focused concurrency test and highlight the assertion for 201 and 409. | “This test sends two attempts for one seat using separate database transactions. One request succeeds and the other gets a conflict.” |
| 1:25–1:50 | Return to A. Show the event, seats, deadline and total. Click **Proceed to Payment**. | “The backend checks ownership and computes the total from the stored price. It reuses the Checkout session on retries.” |
| 1:50–2:20 | Show the hosted sandbox total and complete the test payment. Cut away from form entry. | “Stripe hosts the payment form. SeatFlow stores provider references and payment status. The return URL alone cannot confirm a booking.” |
| 2:20–2:45 | Show **Booking confirmed**, the seat labels and the masked booking ID. | “A signed event or a direct check with Stripe verifies the payment. The backend locks the seats again before it confirms them.” |
| 2:45–3:00 | Return to B. Show the same seats marked **Booked**. | “Both buyers now see the same outcome. The confirmed seats stay unavailable even after the original hold deadline.” |

If confirmation happens immediately, show the final state. Avoid promising a specific network response time.

## Show double-booking prevention

The browser demonstration shows how another user sees held seats. A selection can disappear at the next five-second refresh before Buyer B can submit it. Use the automated test to show an actual race.

```sh
backend/.venv/bin/python -m pytest -q backend/tests/test_reservations.py::test_concurrent_reservations
```

Open [the test source](../backend/tests/test_reservations.py) beside the passing result. Two workers wait at a barrier, then submit C4 for two users in an isolated test schema. The test asserts `sorted(results) == [201, 409]` and checks who owns the row. The terminal prints the test result. The HTTP codes are in the assertion.

## Stripe sandbox checklist

- Check the hosted page is in test mode and the amount matches the selected group. Use the [Stripe test card guide](https://docs.stripe.com/testing) for the successful Visa scenario, a future expiration date and test CVC. Never use genuine card details.
- Keep the same tab for the redirect. If sign-in expires, authenticate again with the original buyer account.
- A webhook HTTP 200 acknowledges a delivery. Use **Booking confirmed**, the booking ID and the booked seats as evidence of settlement. Never submit a second payment to resolve a pending page.

## Troubleshooting

| Symptom | Next check |
| --- | --- |
| No events appear | Clear the search, refresh and verify a future event exists in `GET /events`. The UI loads up to 100. |
| API cannot reach PostgreSQL | Check `docker compose ps`, readiness and port 5433. Preserve the existing volume and password. |
| Vite refuses to start | Check whether port 5173 is already serving SeatFlow. Match the exact host and port in `FRONTEND_URL`. |
| Seats disappear or return HTTP 409 | Refresh availability and pick an open group. Start a new checkout more than 31 minutes before the event. |
| Checkout returns 503 or 502 | Check the sandbox API key and current CLI signing secret privately. Restart FastAPI after edits. Check the sanitized provider error category and connectivity. |
| Webhook returns 400 | Confirm the active listener forwards to port 8000 at `/payments/stripe/webhook` and uses the correct signing secret. |
| Waiting for payment confirmation | Keep the success page active. It polls every three seconds and can request direct verification every 30 seconds. Check the sandbox session and CLI delivery. If needed, review the owner's payment status off camera. |
| Cancellation did not free seats | Follow the cancel return and explicitly click **Cancel and release seats**. Check that the session closed before retrying. |

After recording, stop the three foreground processes with Ctrl+C. Use `docker compose stop db` to stop PostgreSQL while retaining the volume.
