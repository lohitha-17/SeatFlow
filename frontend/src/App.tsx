// Import React's state management hook
import { useState } from 'react'

// Import icons for the user interface
import { Ticket, Search, MapPin, CalendarDays } from 'lucide-react'

// Import tools for managing server-side data
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from '@tanstack/react-query'

// Initialize the query client for API caching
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


// Retrieve event records from our backend API
async function fetchEvents(): Promise<Event[]> {
  const response = await fetch('/api/events?limit=100')

  // Handle unsuccessful HTTP responses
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

  // Default category and cover image
  let category = 'Live Event'
  let image = 'https://images.unsplash.com/photo-1501386761578-eac5c94b800a?w=900&q=80'

  // Select an appropriate image based on the event name
  if (title.includes('music')) {
    category = 'Music'
    image = 'https://images.unsplash.com/photo-1493225457124-a3eb161ffa5f?w=900&q=80'
  } else if (title.includes('conference')) {
    category = 'Technology'
    image = 'https://images.unsplash.com/photo-1540575467063-178a50c2df87?w=900&q=80'
  } else if (title.includes('comedy')) {
    category = 'Comedy'
    image = 'https://images.unsplash.com/photo-1475721027785-f74eccf877e2?w=900&q=80'
  }

  return (
    <div className="relative h-52 shrink-0 overflow-hidden bg-indigo-100">

      {/* Display the event cover image */}
      <img
        src={image}
        alt=""
        loading="lazy"
        className="w-full h-full object-cover transition-transform duration-500 hover:scale-105"
      />

      {/* Display a floating category badge */}
      <span className="absolute top-4 left-4 bg-white/95 text-indigo-700 text-xs font-semibold px-3 py-1.5 rounded-full">
        {category}
      </span>

    </div>
  )
}


// Main event discovery page
function EventDiscovery() {

  // Store the user's search input
  const [search, setSearch] = useState('')

  // Fetch and cache event data from FastAPI
  const {
    data: events = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['events'],
    queryFn: fetchEvents,
  })

  // Filter events based on the user's search input
  const filteredEvents = events.filter((event) =>
    `${event.name} ${event.venue} ${event.description}`
      .toLowerCase()
      .includes(search.trim().toLowerCase())
  )

  return (
    <div className="min-h-screen bg-background">

      {/* Navigation bar */}
      <header className="bg-white border-b border-border">
        <div className="max-w-6xl mx-auto px-6 py-5 flex items-center gap-2">

          <Ticket className="text-primary" size={32} />

          {/* SeatFlow brand logo */}
          <span className="text-2xl font-bold tracking-tight">
            Seat<span className="text-primary">Flow</span>
          </span>

        </div>
      </header>


      {/* Hero section */}
      <section className="bg-linear-to-br from-indigo-950 to-indigo-600 text-white">

        <div className="max-w-6xl mx-auto px-6 py-20 text-center">

          {/* Main heading */}
          <h1 className="text-4xl md:text-6xl font-bold tracking-tight">
            Find your next experience.
          </h1>

          {/* Supporting description */}
          <p className="mt-5 text-lg text-indigo-100">
            Discover concerts, conferences and live events.
          </p>

          {/* Interactive event search */}
          <div className="mt-10 max-w-xl mx-auto flex items-center gap-3 bg-white rounded-xl px-5 py-4 shadow-xl focus-within:ring-4 focus-within:ring-indigo-300">

            <Search className="text-muted" size={22} />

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


      {/* Upcoming events section */}
      <main className="max-w-6xl mx-auto px-6 py-12">

        <h2 className="text-3xl font-bold mb-8">
          Upcoming Events
        </h2>

        {/* Loading state while retrieving API data */}
        {isLoading && (
          <p className="text-muted">
            Loading events...
          </p>
        )}

        {/* Error handling if the API request fails */}
        {isError && (
          <div className="text-center py-10">

            <p className="text-red-600">
              Unable to load events.
            </p>

            {/* Allow the user to retry the API request */}
            <button
              onClick={() => refetch()}
              className="mt-4 bg-primary text-white px-5 py-2 rounded-lg"
            >
              Try again
            </button>

          </div>
        )}


        {/* Responsive event card grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">

          {/* Generate an individual card for each event */}
          {filteredEvents.map((event) => (

            <article
              key={event.id}
              className="flex min-w-0 flex-col overflow-hidden bg-white rounded-2xl border border-border shadow-sm hover:shadow-md transition-shadow"
            >

              {/* Display the cover image at the top of the card */}
              <EventCover name={event.name} />

              {/* Event information container */}
              <div className="flex flex-1 flex-col p-6">

                {/* Event title */}
                <h3 className="text-xl font-bold mb-3">
                  {event.name}
                </h3>

                {/* Event description */}
                <p className="text-muted mb-5">
                  {event.description}
                </p>

                {/* Align date and venue toward the bottom */}
                <div className="mt-auto space-y-3">

                  {/* Display the event date in the user's local time */}
                  <div className="flex items-center gap-2 text-muted">

                    <CalendarDays
                      size={18}
                      className="shrink-0"
                    />

                    <span>
                      {new Date(event.starts_at).toLocaleString(
                        'en-US',
                        {
                          dateStyle: 'long',
                          timeStyle: 'short',
                        }
                      )}
                    </span>

                  </div>

                  {/* Display the event venue */}
                  <div className="flex items-center gap-2 text-muted">

                    <MapPin
                      size={18}
                      className="shrink-0"
                    />

                    <span>{event.venue}</span>

                  </div>

                </div>

              </div>

            </article>
          ))}

        </div>


        {/* Empty state when no events match the search */}
        {!isLoading && !isError && filteredEvents.length === 0 && (
          <p className="text-center text-muted py-12">
            No events found.
          </p>
        )}

      </main>

    </div>
  )
}


// Provide API data management to the entire application
export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <EventDiscovery />
    </QueryClientProvider>
  )
} 