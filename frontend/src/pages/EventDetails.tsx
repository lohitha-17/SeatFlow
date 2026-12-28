import SeatSelection from './SeatSelection'
// Import routing tools for navigation and URL parameters
import { Link, useParams } from 'react-router-dom'

// Import TanStack Query for API data management
import { useQuery } from '@tanstack/react-query'

// Import icons for the event details interface
import {
  ArrowLeft,
  CalendarDays,
  MapPin,
  Ticket,
  Clock,
} from 'lucide-react'


// Define the expected event data structure
interface EventDetailsData {
  id: number
  name: string
  description: string
  venue: string
  starts_at: string
  organizer_id: number
  created_at: string
}


// Retrieve a specific event from FastAPI
async function fetchEvent(
  eventId: string
): Promise<EventDetailsData | null> {

  // Send a GET request using the event ID
  const response = await fetch(`/api/events/${eventId}`)

  // Handle an event that does not exist
  if (response.status === 404) {
    return null
  }

  // Handle unexpected API errors
  if (!response.ok) {
    throw new Error('Unable to retrieve event details')
  }

  // Return the event information
  return response.json()
}


// Create the Event Details page
interface EventDetailsProps {
  token: string | null
  onExpired: () => void
}

export default function EventDetails({ token, onExpired }: EventDetailsProps) {

  // Extract the event ID from the browser URL
  const { eventId } = useParams()

  // Validate the event ID before making an API request
  const validId = Boolean(
    eventId &&
    /^[1-9]\d*$/.test(eventId) &&
    Number(eventId) <= 2147483647
  )

  // Retrieve and cache the selected event
  const {
    data: event,
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => fetchEvent(eventId!),
    enabled: validId,
  })


  // Display a loading message while retrieving data
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-lg text-muted">
          Loading event details...
        </p>
      </div>
    )
  }


  // Display a retry option if the API request fails
  if (isError) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-5">

        <p className="text-red-600">
          Unable to load event details.
        </p>

        <button
          onClick={() => refetch()}
          className="bg-primary text-white px-6 py-3 rounded-xl"
        >
          Try again
        </button>

      </div>
    )
  }


  // Handle invalid or unavailable events
  if (!validId || !event) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-5">

        <h1 className="text-3xl font-bold">
          Event not found
        </h1>

        <Link to="/" className="text-primary font-semibold">
          Back to events
        </Link>

      </div>
    )
  }


  // Convert the API timestamp into a JavaScript Date object
  const eventDate = new Date(event.starts_at)


  return (
    <div className="min-h-screen bg-background">

      {/* Navigation header */}
      <header className="bg-white border-b border-border">

        <div className="max-w-6xl mx-auto px-6 py-5">

          {/* Navigate back to the homepage */}
          <Link
            to="/"
            className="inline-flex items-center gap-2"
          >
            <Ticket size={32} className="text-primary" />

            <span className="text-2xl font-bold">
              Seat<span className="text-primary">Flow</span>
            </span>
          </Link>

        </div>

      </header>


      {/* Main event information */}
      <main className="max-w-6xl mx-auto px-6 py-10">

        {/* Back navigation */}
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-primary font-medium mb-8"
        >
          <ArrowLeft size={18} />
          Back to events
        </Link>


        {/* Event title banner */}
        <section className="bg-linear-to-br from-indigo-950 to-indigo-600 rounded-3xl px-8 py-16 text-white">

          <span className="text-sm font-medium uppercase tracking-widest text-indigo-200">
            Upcoming Event
          </span>

          <h1 className="text-3xl md:text-5xl font-bold mt-4">
            {event.name}
          </h1>

        </section>


        {/* Responsive two-column layout */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mt-8">

          {/* Event description */}
          <section className="lg:col-span-2 bg-white border border-border rounded-2xl p-8">

            <h2 className="text-2xl font-bold mb-5">
              About this event
            </h2>

            <p className="text-muted leading-8 whitespace-pre-line">
              {event.description}
            </p>

          </section>


          {/* Event date, time and location */}
          <aside className="bg-white border border-border rounded-2xl p-8 shadow-sm">

            <h2 className="text-xl font-bold mb-6">
              Event Details
            </h2>

            <div className="space-y-6">

              {/* Display event date */}
              <div className="flex items-start gap-3">

                <CalendarDays
                  className="text-primary shrink-0"
                  size={22}
                />

                <div>
                  <p className="font-semibold">Date</p>

                  <p className="text-muted mt-1">
                    {eventDate.toLocaleDateString('en-US', {
                      weekday: 'long',
                      month: 'long',
                      day: 'numeric',
                      year: 'numeric',
                    })}
                  </p>
                </div>

              </div>


              {/* Display time in the viewer's local timezone */}
              <div className="flex items-start gap-3">

                <Clock
                  className="text-primary shrink-0"
                  size={22}
                />

                <div>
                  <p className="font-semibold">Local Time</p>

                  <p className="text-muted mt-1">
                    {eventDate.toLocaleTimeString('en-US', {
                      hour: 'numeric',
                      minute: '2-digit',
                      timeZoneName: 'short',
                    })}
                  </p>
                </div>

              </div>


              {/* Display event location */}
              <div className="flex items-start gap-3">

                <MapPin
                  className="text-primary shrink-0"
                  size={22}
                />

                <div>
                  <p className="font-semibold">Venue</p>

                  <p className="text-muted mt-1">
                    {event.venue}
                  </p>
                </div>

              </div>

            </div>


            <a
              href="#seats"
              className="block text-center mt-8 bg-primary hover:bg-primary-dark text-white py-3 rounded-xl font-semibold"
            >
              Select seats
            </a>

          </aside>

        </div>

        <SeatSelection
          key={event.id}
          eventName={event.name}
          venue={event.venue}
          startsAt={event.starts_at}
          eventId={event.id}
          token={token}
          onExpired={onExpired}
        />
      </main>

    </div>
  )
}