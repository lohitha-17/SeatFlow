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

# Import the SQLAlchemy tool for retrieving database records
from sqlalchemy import select

# Import our login and token response schemas
from backend.schemas.user import UserLogin, TokenResponse

# Import password verification and token generation functions
from backend.security import verify_password, create_access_token

# Import the dependency that verifies the logged-in user
from backend.dependencies import get_current_user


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


    # Create a dummy hash to reduce login timing differences
# between existing and non-existing accounts
DUMMY_HASH = hash_password("unused-dummy-password")


# Create the login endpoint
@router.post("/login", response_model=TokenResponse)
def login_user(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    # Convert the email to lowercase for consistent searching
    email = credentials.email.lower()

    # Search for the registered user in PostgreSQL
    user = db.scalar(
        select(User).where(User.email == email)
    )

    # Use a dummy hash if the account does not exist
    stored_hash = user.password_hash if user else DUMMY_HASH

    # Verify the entered password against the stored hash
    password_valid = verify_password(
        credentials.password.get_secret_value(),
        stored_hash
    )

    # Reject invalid login credentials
    if user is None or not password_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Generate a JWT access token for the authenticated user
    access_token = create_access_token(user.id)

    # Return the access token to the user
    return TokenResponse(access_token=access_token)

# Create a protected endpoint to retrieve the user's profile
@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    # Return the authenticated user's profile
    # UserResponse excludes sensitive information
    return current_user