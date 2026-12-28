import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { fetchSeats, reserveSeats, SessionExpired } from '../services/reservations'

interface SeatSelectionProps {
  eventId: number
  token: string | null
  onExpired: () => void
}

export default function SeatSelection({ eventId, token, onExpired }: SeatSelectionProps) {
  const { state, hash } = useLocation()
  const section = useRef<HTMLElement>(null)
  const [selected, setSelected] = useState<string[]>(() =>
    state?.eventId === eventId && Array.isArray(state.seats) ? state.seats : []
  )
  const [message, setMessage] = useState('')

  useEffect(() => {
    if (hash === '#seats') section.current?.scrollIntoView()
  }, [hash])

  const { data, isError, refetch } = useQuery({
    queryKey: ['seats', eventId],
    queryFn: ({ signal }) => fetchSeats(eventId, signal),
    refetchInterval: 5000,
    retry: 1,
  })

  const hold = useMutation({
    mutationFn: (seats: string[]) => reserveSeats(eventId, seats, token!),
    onSuccess: () => {
      setSelected([])
      setMessage('')
    },
    onError: error => {
      if (error instanceof SessionExpired) onExpired()
      setMessage(error.message)
    },
    onSettled: async () => { await refetch() },
  })

  const available = data?.rows.flat().filter(seat => !data.held.includes(seat)) ?? []
  const choice = available.filter(seat => selected.includes(seat))
  // Discard stale choices permanently, even if the other hold later expires.
  if (data && !hold.isPending && choice.length !== selected.length) {
    setSelected(choice)
    setMessage('Some selected seats are now held. Please review your selection.')
  }

  const confirmation = token ? hold.data : undefined
  const { reset } = hold
  useEffect(() => {
    if (!confirmation) return
    const timer = window.setTimeout(() => {
      reset()
      void refetch()
    }, Date.parse(confirmation.expires_at) - Date.now())
    return () => window.clearTimeout(timer)
  }, [confirmation, reset, refetch])

  function toggle(seat: string) {
    setMessage('')
    setSelected(current => current.includes(seat)
      ? current.filter(item => item !== seat)
      : [...current, seat])
  }

  const action = 'block w-full rounded-xl bg-primary px-3 py-3 text-center font-semibold text-white hover:bg-primary-dark disabled:opacity-50'

  return (
    <section id="seats" ref={section} className="mt-8 scroll-mt-6 rounded-2xl border border-border bg-white p-4 sm:p-8">
      <h2 className="text-2xl font-bold">Choose your seats</h2>
      {isError ? (
        <p role="alert" className="mt-4">
          Unable to load seats.{' '}
          <button onClick={() => refetch()} className="font-semibold text-primary">Try again</button>
        </p>
      ) : !data ? (
        <p role="status" className="mt-4">Loading seats…</p>
      ) : data.closed ? (
        <p className="mt-4 text-muted">Reservations are closed for this event.</p>
      ) : (
        <div className="mt-6 grid items-start gap-8 lg:grid-cols-3">
          <div className="mx-auto w-full max-w-lg lg:col-span-2">
            <div className="mx-auto mb-6 w-4/5 rounded-t-full border-t-4 border-indigo-300 bg-linear-to-b from-indigo-50 py-2 text-center text-xs font-semibold tracking-widest text-indigo-800">
              STAGE
            </div>
            <div className="space-y-2">
              {data.rows.map(row => (
                <div key={row[0]} className="grid grid-cols-8 gap-1 sm:gap-3">
                  {row.map(seat => {
                    const held = data.held.includes(seat)
                    const picked = choice.includes(seat)
                    return (
                      <button
                        key={seat}
                        aria-label={`Seat ${seat}${held ? ', held' : ''}`}
                        aria-pressed={picked}
                        disabled={held || hold.isPending}
                        onClick={() => toggle(seat)}
                        className={`h-10 rounded-t-lg rounded-b border-b-4 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 sm:h-12 sm:text-sm ${
                          held ? 'border-slate-300 bg-slate-200 text-slate-500'
                            : picked ? 'border-indigo-800 bg-primary text-white'
                            : 'border-indigo-200 bg-indigo-50 text-indigo-800 hover:bg-indigo-100'
                        }`}
                      >
                        {seat}
                      </button>
                    )
                  })}
                </div>
              ))}
            </div>
            <div className="mt-5 flex flex-wrap justify-center gap-4 text-xs text-slate-600">
              <span><span className="inline-block size-3 rounded bg-indigo-50 ring-1 ring-indigo-200" /> Available</span>
              <span><span className="inline-block size-3 rounded bg-primary" /> Selected</span>
              <span><span className="inline-block size-3 rounded bg-slate-200" /> Held</span>
            </div>
          </div>

          <aside className="space-y-4 rounded-xl bg-background p-5">
            <h3 className="text-lg font-bold">Your selection</h3>
            <p aria-live="polite" className="font-medium text-indigo-800">
              {choice.join(', ') || (available.length ? 'Select seats on the map' : 'All seats are currently held')}
            </p>
            <p className="text-sm text-slate-600">
              Seats are held for {data.hold_minutes} minutes or until the event starts, whichever comes first.
            </p>
            {message && <p role="alert" className="text-sm text-red-700">{message}</p>}
            {confirmation && (
              <p role="status" className="rounded-lg bg-emerald-100 p-3 text-sm font-medium text-emerald-900">
                {confirmation.seats.join(', ')} held until{' '}
                {new Date(confirmation.expires_at).toLocaleTimeString()}.
              </p>
            )}
            {token ? (
              <button
                disabled={!choice.length || hold.isPending}
                onClick={() => hold.mutate(choice)}
                className={action}
              >
                {hold.isPending ? 'Reserving…' : 'Reserve seats'}
              </button>
            ) : (
              <Link to="/login" state={{ eventId, seats: choice }} className={action}>
                Sign in to reserve
              </Link>
            )}
          </aside>
        </div>
      )}
    </section>
  )
}
