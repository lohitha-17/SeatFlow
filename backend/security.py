# Import the password hashing utility
from pwdlib import PasswordHash

# Import tools to access environment variables
import os
from dotenv import load_dotenv

# Import tools to calculate token expiration
from datetime import datetime, timedelta, timezone

# Import the JWT library for token generation
import jwt


# Initialize the recommended password hashing algorithm (Argon2)
password_hasher = PasswordHash.recommended()


# Convert a plain-text password into a secure hash
def hash_password(password: str) -> str:

    # Generate and return the hashed password
    return password_hasher.hash(password)


# Check whether the entered password matches the stored hash
def verify_password(password: str, hashed_password: str) -> bool:

    # Return True if the password matches, otherwise False
    return password_hasher.verify(password, hashed_password)


# Load environment variables from the .env file
load_dotenv()

# Retrieve our private JWT secret key
SECRET_KEY = os.environ["JWT_SECRET_KEY"]

# Define the algorithm used to sign tokens
ALGORITHM = "HS256"

# Set access tokens to expire after 30 minutes
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# Generate an access token for a logged-in user
def create_access_token(user_id: int) -> str:

    # Get the current time in UTC
    now = datetime.now(timezone.utc)

    # Calculate when the token should expire
    expiration = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    # Define the information stored inside the token
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expiration
    }

    # Sign and return the access token
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

# Verify a JWT access token and retrieve the user's ID
def verify_access_token(token: str) -> int | None:

    try:
        # Verify the token's signature and expiration
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "iat", "exp"]}
        )

        # Extract the user ID stored inside the token
        user_id = payload["sub"]

        # Convert the user ID from a string to an integer
        return int(user_id)

    # Reject expired, invalid or malformed tokens
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None