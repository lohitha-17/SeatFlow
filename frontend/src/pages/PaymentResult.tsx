import { useRef } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useLocation, useParams } from 'react-router-dom'
import { CircleCheck, Ticket } from 'lucide-react'
import { cancelPayment, dollars, getPayment, openCheckout, verifyPayment } from '../services/payments'
import { SessionExpired } from '../services/reservations'

interface Props {
  token: string | null
  cancelling?: boolean
}

const labels = {
  pending: 'Waiting for payment confirmation',
  paid: 'Booking confirmed',
  failed: 'Payment failed',
  expired: 'Checkout expired',
  cancelled: 'Payment cancelled',
  refunded: 'Payment refunded',
  refund_pending: 'Refund in progress',
  refund_failed: 'Refund needs attention',
}

export default function PaymentResult({ token, cancelling = false }: Props) {
  const { paymentId = '' } = useParams()
  const { pathname } = useLocation()
  const nextVerification = useRef(0)
  // A redirect can be forged or arrive before Stripe's webhook. Only the
  // authenticated status endpoint can supply a confirmed booking ID.
  const { data, error, refetch } = useQuery({
    queryKey: ['payment', paymentId, cancelling],
    queryFn: async () => {
      const payment = await getPayment(paymentId, token!)
      // Keep fast local polling. If the completion webhook is delayed or lost,
      // occasionally ask the server to verify the existing payment with Stripe.
      if (!cancelling && (payment.status === 'pending' || payment.status === 'failed')
          && Date.now() >= nextVerification.current) {
        nextVerification.current = Date.now() + 30000
        try {
          return await verifyPayment(paymentId, token!)
        } catch (err) {
          if (err instanceof SessionExpired) throw err
          // A temporary provider failure should not stop local webhook polling.
        }
      }
      return payment
    },
    enabled: Boolean(token),
    gcTime: 0,
    retry: false,
    refetchInterval: query => {
      const status = query.state.data?.status
      return !query.state.error && (status === 'pending' || status === 'failed' || status === 'refund_pending')
        ? 3000 : false
    },
  })
  const action = useMutation({
    mutationFn: async (choice: 'cancel' | 'resume') => {
      if (choice === 'resume') return openCheckout(paymentId, token!)
      await cancelPayment(paymentId, token!)
    },
    onSettled: async () => { await refetch() },
  })

  const signIn = !token || error instanceof SessionExpired || action.error instanceof SessionExpired
  const active = data?.status === 'pending' || data?.status === 'failed'
  const button = 'block w-full rounded-xl bg-primary px-5 py-3 text-white font-semibold hover:bg-primary-dark disabled:opacity-50'

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <section className="w-full max-w-md space-y-5 rounded-2xl border border-border bg-white p-8 text-center shadow-sm">
        <Link to="/" className="inline-flex items-center gap-2 text-2xl font-bold">
          <Ticket size={32} className="text-primary" />
          <span>Seat<span className="text-primary">Flow</span></span>
        </Link>
        <p className="text-xs font-semibold uppercase tracking-widest text-primary">Test payment</p>
        {signIn ? (
          <Link className={button} to="/login" state={{ paymentPath: pathname }}>Sign in to view payment</Link>
        ) : error ? (
          <>
            <p role="alert">{error.message}</p>
            <button className={button} onClick={() => refetch()}>Try again</button>
          </>
        ) : !data ? <p role="status">Checking payment…</p> : (
          <>
            {data.booking_id && <CircleCheck size={48} className="mx-auto text-emerald-600" />}
            <h1 role="status" className="text-2xl font-bold">
              {cancelling && active ? 'Cancel checkout?' : labels[data.status]}
            </h1>
            <div className="space-y-2 rounded-xl bg-slate-50 p-5 text-left">
              <h2 className="font-bold">{data.event_name}</h2>
              <p className="text-sm text-slate-600">Seats {data.seats.join(', ')}</p>
              <p className="font-semibold">Total {dollars(data.amount_cents)}</p>
              {data.booking_id && (
                <p className="text-sm text-emerald-800">Booking ID
                  <code className="mt-1 block break-all">{data.booking_id}</code>
                </p>
              )}
            </div>
            {active && cancelling && (
              <p className="text-sm text-muted">Cancel to close Stripe Checkout and release your seats.</p>
            )}
            {active && !cancelling && data.status === 'pending' && (
              <p className="text-sm text-muted">This page updates automatically. Please don’t pay again.</p>
            )}
            {active && (cancelling || data.status === 'failed') && (
              <>
                <button disabled={action.isPending} className={button} onClick={() => action.mutate('cancel')}>
                  Cancel and release seats
                </button>
                <button disabled={action.isPending} className="font-semibold text-primary" onClick={() => action.mutate('resume')}>
                  Resume checkout
                </button>
              </>
            )}
            {data.status.startsWith('refund') && (
              <p className="text-sm text-muted">We couldn’t confirm these seats. No booking was issued.</p>
            )}
            {action.error && <p role="alert" className="text-red-700">{action.error.message}</p>}
            <Link className="block font-medium text-primary hover:underline" to={`/events/${data.event_id}`}>
              Back to event
            </Link>
          </>
        )}
      </section>
    </main>
  )
}
