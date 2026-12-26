# Import FastAPI tools for dependencies and error handling
from fastapi import Depends, HTTPException, status

# Import tools to extract Bearer tokens from API requests
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# Import the database session type
from sqlalchemy.orm import Session

# Import our database connection dependency
from backend.database import get_db

# Import our User database model
from backend.models.user import User

# Import our JWT verification function
from backend.security import verify_access_token


# Configure FastAPI to accept Bearer tokens
bearer_scheme = HTTPBearer(auto_error=False)


# Identify the currently authenticated user
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> User:

    # Define a reusable authentication error
    auth_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    # Reject requests that do not contain a token
    if credentials is None:
        raise auth_error

    # Verify the token and extract the user ID
    user_id = verify_access_token(credentials.credentials)

    # Reject invalid or expired tokens
    if user_id is None:
        raise auth_error

    # Retrieve the user from PostgreSQL
    user = db.get(User, user_id)

    # Reject requests if the user no longer exists
    if user is None:
        raise auth_error

    # Return the authenticated user
    return user