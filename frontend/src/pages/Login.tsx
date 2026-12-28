// Import React's state management hook
import { useState } from "react"

// Import the TypeScript type for form submission events
import type { FormEvent } from "react"

// Import navigation components from React Router
import { Link, useLocation, useNavigate } from "react-router-dom"

// Import icons for the login interface
import { Ticket, Mail, Lock, LoaderCircle } from "lucide-react"

// Import our authentication service
import { loginUser } from "../services/auth"

// Define the properties received from the parent component
interface LoginProps {
  onLogin: (token: string) => void
}

// Create the Login page component
export default function Login({ onLogin }: LoginProps) {

  // Store the user's email address
  const [email, setEmail] = useState("")

  // Store the user's password
  const [password, setPassword] = useState("")

  // Store authentication error messages
  const [error, setError] = useState("")

  // Track whether authentication is in progress
  const [isLoading, setIsLoading] = useState(false)

  // Enable programmatic navigation between pages
  const navigate = useNavigate()
  const { state } = useLocation()

  // Handle login form submission
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {

    // Prevent the browser from refreshing the page
    event.preventDefault()

    // Clear previous error messages
    setError("")

    // Activate the loading state
    setIsLoading(true)

    try {

      // Send the user's credentials to FastAPI
      const response = await loginUser({
        email: email.trim(),
        password,
      })

      // Pass the JWT access token to the parent component
      onLogin(response.access_token)

      // Redirect the authenticated user to the homepage
      // Only return to an internal event route after authentication.
      const eventId = state?.eventId
      if (/^\/payment\/(success|cancel)\/[a-f0-9-]{36}$/.test(state?.paymentPath)) {
        navigate(state.paymentPath, { replace: true })
      } else if (Number.isInteger(eventId) && eventId > 0) {
        navigate(`/events/${eventId}#seats`, { replace: true, state })
      } else {
        navigate("/", { replace: true })
      }

    } catch (error) {

      // Display authentication errors to the user
      setError(
        error instanceof Error
          ? error.message
          : "Unable to sign in. Please try again."
      )

    } finally {

      // Reset the loading state after the request completes
      setIsLoading(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">

      {/* Login form container */}
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">

        {/* SeatFlow brand logo */}
        <Link
          to="/"
          className="mb-8 flex items-center justify-center gap-2"
        >
          <Ticket className="h-8 w-8 text-indigo-600" />

          <span className="text-2xl font-bold tracking-tight text-slate-900">
            Seat<span className="text-indigo-600">Flow</span>
          </span>
        </Link>

        {/* Page heading */}
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-slate-900">
            Welcome back
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Sign in to your SeatFlow account
          </p>
        </div>

        {/* Display authentication errors */}
        {error && (
          <div
            role="alert"
            className="mb-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {/* Login form */}
        <form onSubmit={handleSubmit} className="space-y-5">

          {/* Email input field */}
          <div>
            <label
              htmlFor="email"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Email address
            </label>

            <div className="relative">
              <Mail className="absolute left-3 top-3.5 h-5 w-5 text-slate-400" />

              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>
          </div>

          {/* Password input field */}
          <div>
            <label
              htmlFor="password"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Password
            </label>

            <div className="relative">
              <Lock className="absolute left-3 top-3.5 h-5 w-5 text-slate-400" />

              <input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>
          </div>

          {/* Submit button with loading indicator */}
          <button
            type="submit"
            disabled={isLoading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 py-3 font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isLoading ? (
              <>
                <LoaderCircle className="h-5 w-5 animate-spin" />
                Signing in...
              </>
            ) : (
              "Sign in"
            )}
          </button>
        </form>

        {/* Navigation back to event discovery */}
        <p className="mt-6 text-center text-sm text-slate-500">
          New to SeatFlow?{" "}
          <Link to="/register" state={state} className="font-semibold text-indigo-600 hover:underline">
            Create account
          </Link>
        </p>

        <div className="mt-4 text-center">
          <Link
            to="/"
            className="text-sm font-medium text-indigo-600 hover:text-indigo-800"
          >
            Back to events
          </Link>
        </div>

      </div>
    </main>
  )
}