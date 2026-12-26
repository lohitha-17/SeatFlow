# Import datetime for the account creation timestamp
from datetime import datetime

# Import Pydantic tools for data validation
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


# Define the information required for user registration
class UserCreate(BaseModel):

    # Require a full name between 2 and 100 characters
    full_name: str = Field(min_length=2, max_length=100)

    # Validate the email format and limit its length
    email: EmailStr = Field(max_length=255)

    # Require a password between 12 and 128 characters
    # SecretStr masks the password when displaying the model
    password: SecretStr = Field(min_length=12, max_length=128)


# Define the information returned after successful registration
class UserResponse(BaseModel):

    # Return the user's unique ID
    id: int

    # Return the user's full name
    full_name: str

    # Return the user's email address
    email: EmailStr

    # Return the account creation timestamp
    created_at: datetime

    # Allow Pydantic to read data from SQLAlchemy models
    model_config = ConfigDict(from_attributes=True)

    # Define the information required for user login
class UserLogin(BaseModel):

    # Validate the user's email address
    email: EmailStr = Field(max_length=255)

    # Accept the password without exposing it in logs
    password: SecretStr = Field(min_length=1, max_length=128)

    # Define the response returned after a successful login
class TokenResponse(BaseModel):

    # The JWT access token generated for the user
    access_token: str

    # Specify how the token should be used for authentication
    token_type: str = "bearer"