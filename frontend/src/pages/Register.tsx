// Import React's state management hook
import { useState } from 'react'

// Import the TypeScript type for form submission events
import type { FormEvent } from 'react'

// Import navigation components
import { Link, useLocation } from 'react-router-dom'

// Import icons for the registration interface
import {
  Ticket,
  Mail,
  Lock,
  User,
  LoaderCircle,
  CircleCheck,
} from 'lucide-react'

// Import our existing registration service
import { registerUser } from '../services/auth'


// Create the registration page component
export default function Register() {

  // Store the user's full name
  const { state } = useLocation()

  const [fullName, setFullName] = useState('')

  // Store the user's email address
  const [email, setEmail] = useState('')

  // Store the user's password
  const [password, setPassword] = useState('')

  // Store the confirmation password
  const [confirmPassword, setConfirmPassword] = useState('')

  // Store validation and API error messages
  const [error, setError] = useState('')

  // Track whether registration is in progress
  const [isLoading, setIsLoading] = useState(false)

  // Track successful account creation
  const [isSuccess, setIsSuccess] = useState(false)


  // Handle registration form submission
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {

    // Prevent the browser from refreshing
    event.preventDefault()

    // Clear previous error messages
    setError('')

    // Validate the user's full name
    if (fullName.trim().length < 2) {
      setError('Please enter a valid full name.')
      return
    }

    // Validate the minimum password length
    if (password.length < 12) {
      setError('Password must contain at least 12 characters.')
      return
    }

    // Ensure both passwords match
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    // Activate the loading state
    setIsLoading(true)

    try {

      // Send registration details to the FastAPI backend
      await registerUser({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
      })

      // Clear sensitive information after registration
      setPassword('')
      setConfirmPassword('')

      // Display the registration success screen
      setIsSuccess(true)

    } catch (error) {

      // Display errors returned by the backend
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to create your account. Please try again.'
      )

    } finally {

      // Reset the loading state
      setIsLoading(false)
    }
  }


  // Display the success screen after account creation
  if (isSuccess) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">

        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">

          {/* Registration success icon */}
          <CircleCheck
            className="mx-auto mb-5 text-green-600"
            size={56}
          />

          <h1 className="text-2xl font-bold text-slate-900">
            Account created successfully!
          </h1>

          <p className="mt-3 text-slate-500">
            Welcome to SeatFlow, {fullName.trim()}.
          </p>

          {/* Redirect the user to the login page */}
          <Link
            to="/login"
            state={state}
            className="mt-6 block rounded-xl bg-indigo-600 px-5 py-3 font-semibold text-white transition hover:bg-indigo-700"
          >
            Continue to sign in
          </Link>

        </div>

      </main>
    )
  }


  // Display the registration form
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">

      {/* Registration form container */}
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
            Create your account
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Discover events and create unforgettable memories.
          </p>

        </div>

        {/* Display registration errors */}
        {error && (
          <div
            role="alert"
            className="mb-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {/* Registration form */}
        <form onSubmit={handleSubmit} className="space-y-5">

          {/* Full name input */}
          <div>

            <label
              htmlFor="fullName"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Full name
            </label>

            <div className="relative">

              <User className="absolute left-3 top-3.5 h-5 w-5 text-slate-400" />

              <input
                id="fullName"
                type="text"
                autoComplete="name"
                placeholder="Enter your full name"
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                maxLength={100}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

            </div>

          </div>


          {/* Email address input */}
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
                maxLength={255}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

            </div>

          </div>


          {/* Password input */}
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
                autoComplete="new-password"
                placeholder="Create a password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                maxLength={128}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

            </div>

            {/* Display password requirements */}
            <p className="mt-2 text-xs text-slate-500">
              Password must contain at least 12 characters.
            </p>

          </div>


          {/* Confirm password input */}
          <div>

            <label
              htmlFor="confirmPassword"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Confirm password
            </label>

            <div className="relative">

              <Lock className="absolute left-3 top-3.5 h-5 w-5 text-slate-400" />

              <input
                id="confirmPassword"
                type="password"
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={confirmPassword}
                onChange={(event) =>
                  setConfirmPassword(event.target.value)
                }
                maxLength={128}
                required
                disabled={isLoading}
                className="w-full rounded-xl border border-slate-300 py-3 pl-11 pr-4 text-slate-900 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

            </div>

          </div>


          {/* Registration button with loading indicator */}
          <button
            type="submit"
            disabled={isLoading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 py-3 font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >

            {isLoading ? (
              <>
                <LoaderCircle className="h-5 w-5 animate-spin" />
                Creating account...
              </>
            ) : (
              'Create account'
            )}

          </button>

        </form>


        {/* Navigation for existing users */}
        <p className="mt-6 text-center text-sm text-slate-500">

          Already have an account?{' '}

          <Link
            to="/login"
            state={state}
            className="font-semibold text-indigo-600 hover:text-indigo-800"
          >
            Sign in
          </Link>

        </p>

      </div>

    </main>
  )
}