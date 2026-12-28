// Define the data required to register a new user
export interface RegisterRequest {
  full_name: string
  email: string
  password: string
}

// Define the credentials required to log in
export interface LoginRequest {
  email: string
  password: string
}

// Define the user information returned by FastAPI
export interface UserResponse {
  id: number
  full_name: string
  email: string
  created_at: string
}

// Define the authentication token returned after login
export interface TokenResponse {
  access_token: string
  token_type: string
}

// Handle unsuccessful API responses
async function handleError(response: Response): Promise<never> {
  const error = await response.json().catch(() => null)

  // Extract readable error messages from FastAPI
  if (typeof error?.detail === "string") {
    throw new Error(error.detail)
  }

  // Handle request validation errors
  if (response.status === 422) {
    throw new Error("Please check your input and try again.")
  }

  // Provide a fallback message for unexpected errors
  throw new Error("Something went wrong. Please try again.")
}

// Register a new user through the FastAPI backend
export async function registerUser(
  data: RegisterRequest
): Promise<UserResponse> {
  const response = await fetch("/api/auth/register", {
    method: "POST",

    // Specify that we are sending JSON data
    headers: {
      "Content-Type": "application/json",
    },

    // Convert the JavaScript object into JSON
    body: JSON.stringify(data),
  })

  // Handle unsuccessful registration
  if (!response.ok) {
    return handleError(response)
  }

  // Return the newly registered user
  return response.json()
}

// Authenticate an existing user
export async function loginUser(
  data: LoginRequest
): Promise<TokenResponse> {
  const response = await fetch("/api/auth/login", {
    method: "POST",

    headers: {
      "Content-Type": "application/json",
    },

    body: JSON.stringify(data),
  })

  // Handle unsuccessful authentication
  if (!response.ok) {
    return handleError(response)
  }

  // Return the JWT access token
  return response.json()
}

// Retrieve the currently authenticated user's profile
export async function getCurrentUser(
  token: string
): Promise<UserResponse> {
  const response = await fetch("/api/auth/me", {
    method: "GET",

    // Attach the JWT access token for authentication
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  // Handle invalid or expired access tokens
  if (!response.ok) {
    return handleError(response)
  }

  // Return the authenticated user's information
  return response.json()
}
