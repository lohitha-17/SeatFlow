# SeatFlow web client

The React app uses TypeScript, Vite, Tailwind CSS, React Router and TanStack Query.
Use the [project setup guide](../README.md#run-locally) to start PostgreSQL and FastAPI first.

From the repository root, run `npm --prefix frontend run dev -- --port 5173 --strictPort`.
Open [SeatFlow](http://localhost:5173). The development server forwards `/api` requests
to FastAPI on port 8000. Stripe keys belong only in the root environment file.

- [Routes and sign-in state](src/App.tsx)
- [Interactive seat map](src/pages/SeatSelection.tsx)
- [Checkout return and verification](src/pages/PaymentResult.tsx)
- [Three-minute demo](../docs/demo-guide.md)
