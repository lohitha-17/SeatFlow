# SeatFlow interview preparation

## A short introduction

“SeatFlow is a local ticket booking application built with React, FastAPI and PostgreSQL. I focused on what happens when two buyers want the same seat or a payment succeeds before the application learns about it. PostgreSQL decides who can hold each seat. Stripe handles test payments. A booking is a separate record that the backend creates only after checking the payment and the original reservation.”

## Decisions worth defending

| Decision | Benefit | Cost or limitation |
| --- | --- | --- |
| One FastAPI application with routers by domain | Authentication, event rules and seat transactions share one database and dependency model. | The payment router also coordinates external requests. Some calls hold locks while waiting for Stripe. |
| One reusable seat row per event and label | A composite primary key makes competing buyers contend for the same row. | Earlier abandoned holds are overwritten. Payments retain a separate seat snapshot. |
| Fixed six-by-eight layout | Every event works without seeding inventory. | Different venues cannot define custom sections or accessibility maps. |
| Short holds followed by longer Checkout sessions | Users can finish a hosted payment within Stripe's expiration rules. | Abandoned sessions can block seats longer than the initial five minutes. |
| Polling with TanStack Query | The client can refresh availability and payment state with ordinary HTTP requests. | Views can be stale between polls. More open tabs produce more reads. |
| Signed events plus direct verification | The browser can recover a missed event. The webhook can complete a booking after the tab closes. | If both paths are unavailable, there is no scheduled background recovery. |
| JWT in memory with a temporary redirect handoff | No persistent login is needed to survive a same-tab Checkout return. | JavaScript can access session storage. Reloads may require login, and sign-out does not revoke an issued token server-side. |

## Trace one purchase

Use this example when sketching the system. Buyer A requests B3 and B4. Buyer B wants B4. The default total for A is $50.00.

1. **Selection** happens in [SeatSelection.tsx](../frontend/src/pages/SeatSelection.tsx). The browser can highlight seats without owning them.
2. **Reservation** happens in [reservations.py](../backend/routers/reservations.py). If A wins, B3 and B4 share one hold UUID. A different buyer cannot replace B4 until it expires. If B wins first, A gets HTTP 409 and no partial hold.
3. **Checkout** happens in [payments.py](../backend/routers/payments.py). The hold UUID becomes the local payment ID. The separate Stripe session reference identifies the hosted checkout. A PaymentIntent identifies the payment attempt at Stripe.
4. **Settlement** takes the payment lock and checks the original seat rows. One local booking UUID links both seats to the verified payment.
5. **Confirmation** appears in [PaymentResult.tsx](../frontend/src/pages/PaymentResult.tsx). A success URL provides a lookup ID. The API supplies the actual booking status.

## 20 project-specific questions and answers

### 1. Why put the reservation decision in PostgreSQL?

Two browsers can read an available seat before either sends a request. A frontend check can improve the experience, but each browser has a different copy of the map. PostgreSQL resolves conflicts on a shared key even when requests use different connections.

### 2. How does the conditional upsert prevent double booking?

The primary key is the event ID plus seat label. The insert can create a new row. On conflict it can replace an existing hold only when its expiration is at or before the database time captured for the request and its booking ID is null. An active or booked row fails that condition and is absent from `RETURNING`.

### 3. How do you keep a group reservation atomic?

Atomicity means the request commits every requested seat or none. SeatFlow compares the number of returned rows with the validated selection. A short count or a deadline reached during the request causes a rollback. A buyer never gets just half the requested group from that transaction.

### 4. Why sort seat labels and lock the event?

Consistent seat order reduces the risk that overlapping requests hold different rows while waiting for each other. The shared event lock lets multiple buyers reserve concurrently while preventing an incompatible event change during the transaction. Sorting reduces one source of deadlocks without eliminating every possible lock conflict.

### 5. What actually happens when a hold expires?

The row stays in PostgreSQL. The availability query excludes expired, unbooked holds and a later conditional insert can reuse the row. Confirmed seats have a booking ID, so an old timestamp alone can never make them available. See the [reservation model](../backend/models/reservation.py).

### 6. Why have separate hold, payment and booking concepts?

A hold is temporary inventory. A payment records the amount, original seats and Stripe references. A booking represents confirmed ownership. The hold and payment share a UUID for correlation, while the booking has its own ID. The unique booking payment reference limits a payment to one booking.

### 7. How are registration races and passwords handled?

[Registration](../backend/routers/auth.py) normalizes the email and hashes the password with Argon2. A database uniqueness constraint and conflict-aware insert make duplicate registrations return 409. Login verifies a dummy hash for nonexistent accounts to reduce timing differences. Responses exclude the stored hash.

### 8. How does authorization differ from authentication here?

The [bearer dependency](../backend/dependencies.py) verifies the token and loads a user. That establishes identity. Each protected operation then checks permission. For instance, a second user cannot update another organizer's event. A payment lookup for another owner returns 404 to avoid confirming its existence.

### 9. What does the JWT contain and how long does it last?

[security.py](../backend/security.py) signs a subject, issued-at time and expiration using HS256. The subject is the user ID and the lifetime is 30 minutes. The API requires those claims and looks up the user on protected requests. A signature protects integrity. Token contents should never be treated as confidential storage.

### 10. Why use integer cents and store a price on each seat?

A two-seat order at 2,500 cents per seat totals 5,000 cents with integer arithmetic. The backend records the price at reservation time, so a subsequent configuration change does not silently reprice an existing hold. Checkout accepts a group ID and derives the amount from the locked rows.

### 11. How does a five-minute reservation work with hosted Checkout?

Checkout requires at least 30 minutes of session lifetime. SeatFlow calculates a deadline 31 minutes beyond the original hold deadline and caps it at event start. It rejects a new session with less than 31 minutes available. After creation, the API copies Stripe's returned expiration to the seat rows.

### 12. What if someone clicks Proceed to Payment twice?

The checkout handler locks the reservation rows before looking up a payment. A repeat request can retrieve the existing open session. If the first network response was lost before the database commit, a stable idempotency key and repeatable parameters let Stripe recognize a retry. Idempotency means repeating the operation can produce the same result without an extra effect.

### 13. Why is the success URL insufficient proof of payment?

Anyone can visit a route, and the redirect can arrive before a webhook. The owner must authenticate. The frontend displays the booking returned by the API. It never marks a seat paid based on the browser URL or a client-supplied amount.

### 14. How do you authenticate a Stripe webhook?

The handler reads the original bytes and passes them, the Stripe signature header and the local endpoint secret to the SDK. Reformatting JSON beforehand would change the signed bytes. The handler rejects invalid signatures and live-mode events. It then evaluates the event type, session reference and applicable payment checks.

### 15. How do duplicate webhooks and direct verification interact?

The payment row is locked before settlement. Direct verification refreshes it under lock after the remote read because a webhook may have committed in the meantime. Paid or refunded records cannot be settled again. A unique payment reference in [Booking](../backend/models/payment.py) provides a second database safeguard. The code uses payment state rather than a separate webhook event log.

### 16. How would you diagnose a paid Stripe session with a pending screen?

First compare the stored session ID with Stripe and check status, amount, currency, metadata and capture. Check the local payment, booking and seat owner. Then check which webhook received HTTP 200. An unrelated event can be acknowledged without creating a booking. The success page also calls the authenticated verification route, which reads the stored session with its PaymentIntent and latest charge.

### 17. What happens when a late payment arrives after a seat changes hands?

Settlement compares the entire locked group with the payment's original seats, owner, event and expiration. If a paid Checkout webhook cannot safely settle, the backend requests an idempotent test refund. Release only touches unbooked rows still bearing the original hold ID. The direct verification endpoint cannot initiate a refund or reclaim another buyer's seat.

### 18. Why distinguish a decline, a cancellation and expiration?

A declined card may be retried in the same open session. Returning to the cancel page alone does not prove the remote session closed. The explicit cancel action expires the open session first. If that Stripe request fails, the holds remain protected. After expiration, unbooked seats are reusable by time.

### 19. How do the tests establish more than a happy path?

The [concurrency test](../backend/tests/test_reservations.py) uses a barrier, two workers, independent request sessions and real PostgreSQL commits. It expects one 201 and one 409 and checks the stored owner. [Payment tests](../backend/tests/test_payments.py) mock Stripe calls, sign local payloads and race verification against a webhook. They do not establish throughput or real network reliability.

### 20. What would you improve first for production?

I would prioritize durable reconciliation for payments that remain unresolved after the browser closes. A worker could retry verification and alert operators about failed refunds. I would also measure lock wait times before changing checkout transaction boundaries. Moving external calls outside locks would require a durable intermediate state to preserve retry safety. These are proposed changes beyond the local project.
