import { SessionExpired } from './reservations'

export interface Payment {
  event_id: number
  event_name: string
  seats: string[]
  amount_cents: number
  booking_id: string | null
  status: 'pending' | 'paid' | 'failed' | 'expired' | 'cancelled' | 'refunded' | 'refund_pending' | 'refund_failed'
}

export function dollars(cents: number) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100)
}

async function request<T>(id: string, token: string, action = ''): Promise<T> {
  const response = await fetch(`/api/payments/${encodeURIComponent(id)}${action}`, {
    method: action ? 'POST' : 'GET',
    headers: { Authorization: `Bearer ${token}` },
  })
  if (response.status === 401) throw new SessionExpired('Please sign in again.')
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Unable to check payment. Please retry.')
  }
  return response.json()
}

export function getPayment(id: string, token: string) {
  return request<Payment>(id, token)
}

export function verifyPayment(id: string, token: string) {
  return request<Payment>(id, token, '/verify')
}

export function cancelPayment(id: string, token: string) {
  return request<{status: string}>(id, token, '/cancel')
}

export async function openCheckout(id: string, token: string) {
  const { url } = await request<{url: string}>(id, token, '/checkout')
  if (new URL(url).origin !== 'https://checkout.stripe.com') throw new Error('Invalid Checkout URL.')
  // Keep authentication across the hosted redirect in this tab only.
  sessionStorage.setItem('seatflow.checkout', token)
  window.location.assign(url)
}
