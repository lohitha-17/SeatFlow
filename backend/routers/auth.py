# Import FastAPI tools for creating API endpoints
from fastapi import APIRouter, Depends, HTTPException, status

# Import database session and PostgreSQL insert tools
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

# Import our database session function
from backend.database import get_db

# Import our User database model
from backend.models.user import User

# Import our registration and response schemas
from backend.schemas.user import UserCreate, UserResponse

# Import our password hashing function
from backend.security import hash_password


# Create a router for authentication endpoints
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# Create the registration endpoint
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user: UserCreate,
    db: Session = Depends(get_db)
):
    # Remove unnecessary spaces from the user's name
    full_name = user.full_name.strip()

    # Reject names that are too short after trimming spaces
    if len(full_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Please enter a valid full name"
        )

    # Convert the email to lowercase for consistent storage
    email = user.email.lower()

    # Hash the password before storing it
    hashed_password = hash_password(
        user.password.get_secret_value()
    )

    # Prepare the new user for insertion into PostgreSQL
    statement = insert(User).values(
        full_name=full_name,
        email=email,
        password_hash=hashed_password
    )

    # Prevent duplicate registrations with the same email
    statement = statement.on_conflict_do_nothing(
        index_elements=[User.email]
    ).returning(User)

    # Start a transaction that saves successful changes
    # and reverses changes if an error occurs
    with db.begin():

        # Execute the database query
        new_user = db.scalar(statement)

        # Return an error if the email already exists
        if new_user is None:
            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

        # Return only the safe public user information
        return UserResponse.model_validate(new_user)