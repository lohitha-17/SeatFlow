// Import React's state management hook
import PaymentResult from './pages/PaymentResult'
import { useEffect, useState } from 'react'

// Import icons for the user interface
import { CalendarDays, MapPin, Search, Ticket } from 'lucide-react'

// Import tools for client-side navigation
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'

// Import tools for API data management and caching
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from '@tanstack/react-query'

// Import the login page
import Login from './pages/Login'

// Import the registration page
import Register from './pages/Register'

// Import the event details page
import EventDetails from './pages/EventDetails'


// Initialize a shared API cache for the application
const queryClient = new QueryClient()


// Define the structure of an event returned by FastAPI
interface Event {
  id: number
  name: string
  description: string
  venue: string
  starts_at: string
  organizer_id: number
  created_at: string
}


// Retrieve upcoming events through the Vite proxy
async function fetchEvents(): Promise<Event[]> {

  const response = await fetch('/api/events?limit=100')

  // Handle unsuccessful API requests
  if (!response.ok) {
    throw new Error('Unable to retrieve events')
  }

  // Convert the JSON response into JavaScript objects
  return response.json()
}


// Reusable component for displaying event cover images
function EventCover({ name }: { name: string }) {

  // Normalize the event name for category matching
  const title = name.toLowerCase()

  // Define the default event category and image
  let category = 'Live Event'
  let photo = '1501386761578-eac5c94b800a'

  // Select a temporary image based on the event name
  if (title.includes('music')) {
    category = 'Music'
    photo = '1493225457124-a3eb161ffa5f'

  } else if (title.includes('conference')) {
    category = 'Technology'
    photo = '1540575467063-178a50c2df87'

  } else if (title.includes('comedy')) {
    category = 'Comedy'
    photo = '1475721027785-f74eccf877e2'
  }

  return (
    <div className="relative h-52 shrink-0 overflow-hidden bg-indigo-100">

      {/* Display the event cover image */}
      <img
        src={`https://images.unsplash.com/photo-${photo}?w=900&q=80`}
        alt=""
        loading="lazy"
        className="h-full w-full object-cover motion-safe:transition-transform motion-safe:duration-500 motion-safe:group-hover:scale-105"
      />

      {/* Display the floating category badge */}
      <span className="absolute top-4 left-4 rounded-full bg-white/95 px-3 py-1.5 text-xs font-semibold text-indigo-700">
        {category}
      </span>

    </div>
  )
}


// Reusable component for displaying an individual event card
function EventCard({ event }: { event: Event }) {

  return (
    // Make the entire event card clickable
    <Link
      to={`/events/${event.id}`}
      aria-label={`View details for ${event.name}`}
      className="group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-white shadow-sm hover:shadow-xl motion-safe:transition motion-safe:hover:-translate-y-1 focus-visible:ring-4 focus-visible:ring-indigo-400"
    >

      {/* Display the event cover image */}
      <EventCover name={event.name} />

      {/* Event information container */}
      <div className="flex flex-1 flex-col p-6">

        {/* Event title */}
        <h3 className="mb-3 text-xl font-bold group-hover:text-primary">
          {event.name}
        </h3>

        {/* Event description */}
        <p className="mb-5 text-muted">
          {event.description}
        </p>

        {/* Align the date and venue toward the bottom */}
        <div className="mt-auto space-y-3 text-muted">

          {/* Display the event date in the user's local time zone */}
          <div className="flex items-center gap-2">

            <CalendarDays
              size={18}
              className="shrink-0"
            />

            <time dateTime={event.starts_at}>
              {new Date(event.starts_at).toLocaleString(
                'en-US',
                {
                  dateStyle: 'long',
                  timeStyle: 'short',
                }
              )}
            </time>

          </div>

          {/* Display the event venue */}
          <div className="flex items-center gap-2">

            <MapPin
              size={18}
              className="shrink-0"
            />

            <span>{event.venue}</span>

          </div>

        </div>

      </div>

    </Link>
  )
}


// Main event discovery page
// Receive authentication status from the parent component
function EventDiscovery({ signedIn }: { signedIn: boolean }) {

  // Store the user's search input
  const [search, setSearch] = useState('')

  // Retrieve and cache event data from FastAPI
  const {
    data: events = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['events'],
    queryFn: fetchEvents,
  })

  // Normalize the user's search input
  const term = search.trim().toLowerCase()

  // Filter events by name, venue or description
  const filteredEvents = events.filter((event) =>
    `${event.name} ${event.venue} ${event.description}`
      .toLowerCase()
      .includes(term)
  )

  return (
    <div className="min-h-screen bg-background">

      {/* Navigation bar */}
      <header className="border-b border-border bg-white">

        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-6 py-5">

          {/* SeatFlow ticket icon */}
          <Ticket
            className="text-primary"
            size={32}
          />

          {/* SeatFlow brand logo */}
          <span className="text-2xl font-bold tracking-tight">
            Seat<span className="text-primary">Flow</span>
          </span>

          {/* Display authentication links for signed-out users */}
          {!signedIn && (

            <nav className="ml-auto flex items-center gap-4 text-sm font-semibold">

              {/* Navigate to the login page */}
              <Link
                to="/login"
                className="text-primary hover:underline"
              >
                Sign in
              </Link>

              {/* Navigate to the registration page */}
              <Link
                to="/register"
                className="rounded-lg bg-primary px-4 py-2 text-white"
              >
                Create account
              </Link>

            </nav>

          )}

        </div>

      </header>


      {/* Hero section */}
      <section className="bg-linear-to-br from-indigo-950 to-indigo-600 text-white">

        <div className="mx-auto max-w-6xl px-6 py-20 text-center">

          {/* Main heading */}
          <h1 className="text-4xl font-bold tracking-tight md:text-6xl">
            Find your next experience.
          </h1>

          {/* Supporting description */}
          <p className="mt-5 text-lg text-indigo-100">
            Discover concerts, conferences and live events.
          </p>

          {/* Interactive event search */}
          <div className="mx-auto mt-10 flex max-w-xl items-center gap-3 rounded-xl bg-white px-5 py-4 shadow-xl focus-within:ring-4 focus-within:ring-indigo-300">

            <Search
              className="text-muted"
              size={22}
            />

            <input
              type="search"
              aria-label="Search events"
              placeholder="Search events or venues..."
              className="w-full text-heading outline-none"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />

          </div>

        </div>

      </section>


      {/* Upcoming event listings */}
      <main className="mx-auto max-w-6xl px-6 py-12">

        <h2 className="mb-8 text-3xl font-bold">
          Upcoming Events
        </h2>

        {/* Loading state during API requests */}
        {isLoading && (
          <p role="status">
            Loading events...
          </p>
        )}

        {/* Error state when the API request fails */}
        {isError && (

          <div className="py-10 text-center">

            <p role="alert" className="text-red-600">
              Unable to load events.
            </p>

            {/* Allow the user to retry the failed request */}
            <button
              onClick={() => refetch()}
              className="mt-4 rounded-lg bg-primary px-5 py-2 text-white"
            >
              Try again
            </button>

          </div>

        )}


        {/* Responsive grid containing clickable event cards */}
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">

          {/* Render a reusable card for each event */}
          {filteredEvents.map((event) => (

            <EventCard
              key={event.id}
              event={event}
            />

          ))}

        </div>


        {/* Empty state when no matching events are available */}
        {!isLoading && !isError && filteredEvents.length === 0 && (

          <p role="status" className="py-12 text-center text-muted">

            {term
              ? 'No events found. Try another search.'
              : 'No upcoming events yet.'}

          </p>

        )}

      </main>

    </div>
  )
}


// Root component of the SeatFlow application
export default function App() {

  // Store the JWT access token in React memory
  const [accessToken, setAccessToken] = useState<string | null>(() =>
    sessionStorage.getItem('seatflow.checkout')
  )

  useEffect(() => {
    sessionStorage.removeItem('seatflow.checkout')
  }, [])

  return (

    // Provide API caching across the application
    <QueryClientProvider client={queryClient}>

      {/* Enable browser-based navigation */}
      <BrowserRouter>

        {/* Display the authenticated session status */}
        {accessToken && (

          <div className="flex items-center justify-between bg-indigo-50 px-6 py-3 text-sm text-indigo-700">

            <span>
              Signed in
            </span>

            {/* Remove the access token when signing out */}
            <button
              type="button"
              onClick={() => {
                sessionStorage.removeItem('seatflow.checkout')
                queryClient.removeQueries({ queryKey: ['payment'] })
                setAccessToken(null)
              }}
              className="font-semibold hover:underline"
            >
              Sign out
            </button>

          </div>

        )}


        {/* All application routes belong inside Routes */}
        <Routes>

          {/* Homepage displaying upcoming events */}
          <Route
            path="/"
            element={
              <EventDiscovery signedIn={Boolean(accessToken)} />
            }
          />

          {/* Dynamic route for individual event details */}
          <Route
            path="/events/:eventId"
            element={
              <EventDetails
                token={accessToken}
                onExpired={() => setAccessToken(null)}
              />
            }
          />

          <Route path="/payment/success/:paymentId" element={<PaymentResult token={accessToken} />} />
          <Route path="/payment/cancel/:paymentId" element={<PaymentResult token={accessToken} cancelling />} />

          {/* User login page */}
          <Route
            path="/login"
            element={<Login onLogin={setAccessToken} />}
          />

          {/* User registration page */}
          <Route
            path="/register"
            element={<Register />}
          />

        </Routes>

      </BrowserRouter>

    </QueryClientProvider>
  )
}