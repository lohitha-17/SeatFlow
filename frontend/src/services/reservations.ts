export interface SeatMap {
  rows: string[][]
  held: string[]
  booked: string[]
  unit_cents: number
  closed: boolean
  hold_minutes: number
}

interface Hold {
  hold_id: string
  amount_cents: number
  seats: string[]
  expires_at: string
}

export async function fetchSeats(eventId: number, signal: AbortSignal): Promise<SeatMap> {
  const response = await fetch(`/api/events/${eventId}/seats`, { signal })
  if (!response.ok) throw new Error('Unable to load seats.')
  return response.json()
}

export class SessionExpired extends Error {}

export async function reserveSeats(eventId: number, seats: string[], token: string): Promise<Hold> {
  const response = await fetch(`/api/events/${eventId}/reservations`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ seats }),
  })

  if (response.status === 401) {
    throw new SessionExpired('Your session expired. Sign in again to reserve seats.')
  }
  if (response.status === 409) {
    throw new Error('Your selection is no longer available. Review the updated map.')
  }
  if (!response.ok) throw new Error('Unable to reserve seats. Please try again.')
  return response.json()
}
