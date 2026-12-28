# SeatFlow Stripe sandbox

Use Stripe test mode only. Keep the existing database and JWT settings in the root
`.env`. Add the payment settings from `.env.example` without overwriting that file.
Never add secrets to a Vite variable, the repository or a screenshot.

## Local setup

1. Install the backend dependencies and apply the migration from the repository root with PostgreSQL running.

   ```sh
   backend/.venv/bin/python -m pip install -r backend/requirements.txt
   backend/.venv/bin/python -m alembic upgrade head
   ```

2. Install the [Stripe CLI](https://docs.stripe.com/stripe-cli/install) and connect it to the same sandbox as the test API key. Start a local listener and keep it running.

   ```sh
   stripe login
   stripe listen --events checkout.session.completed,checkout.session.expired,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,payment_intent.payment_failed,payment_intent.succeeded,refund.updated,refund.failed --forward-to http://127.0.0.1:8000/payments/stripe/webhook
   ```

3. Configure the root `.env` locally. Set `STRIPE_SECRET_KEY` to the sandbox secret key beginning with `sk_test_`. Set `STRIPE_WEBHOOK_SECRET` to the listener's signing secret beginning with `whsec_`. Hosted Checkout needs no frontend key. Set `FRONTEND_URL` to the exact origin used in the browser, normally `http://localhost:5173`. The return flow uses the same browser tab. The default `TICKET_PRICE_CENTS=2500` represents USD 25.00 per seat. Restart FastAPI after changes.

4. Run the API and Vite in separate terminals from the project root.

   ```sh
   backend/.venv/bin/python -m uvicorn backend.main:app --reload
   ```

   ```sh
   npm --prefix frontend run dev
   ```

## Manual sandbox check

Choose an event at least an hour away, sign in, reserve two seats and check the USD 50.00 total at the default price. Choose **Proceed to Payment** and use a [Stripe test card](https://docs.stripe.com/testing) on the hosted page. Never enter a real card. Verify that the CLI reports a successful webhook response, the app displays a booking ID, and another user cannot reserve those seats. To test cancellation, return from a second Checkout and choose **Cancel and release seats**.

## What to expect

- Holds last five minutes until checkout. Stripe's [minimum expiration](https://docs.stripe.com/payments/checkout/managing-limited-inventory) is 30 minutes. Checkout adds 31 minutes to the original hold deadline, capped at event start. New checkouts close 31 minutes before the event.
- A declined card can be retried in the same session. Closing the tab leaves the hold until expiration. Explicit cancellation closes the Stripe session before releasing seats.
- A verified paid Checkout session is required for a booking. Late or mismatched payments trigger a full test refund. Check the sandbox dashboard for any failed refund. The success page polls local status every three seconds and requests direct Stripe verification for unresolved payments every 30 seconds. Keep the CLI listener running for customers who close the page. HTTP 200 alone does not indicate that a booking was created.
- Run `backend/.venv/bin/python -m pytest -q` with PostgreSQL running. The automated payment tests mock Stripe API calls and sign synthetic events locally. They never send a transaction to Stripe.
