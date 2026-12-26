# Import Python's datetime type for timestamps
from datetime import datetime

# Import database column types and functions
from sqlalchemy import String, DateTime, func

# Import tools for defining database columns
from sqlalchemy.orm import Mapped, mapped_column

# Import our shared database model foundation
from backend.database import Base


# Define the User model for storing registered users
class User(Base):

    # Specify the table name in PostgreSQL
    __tablename__ = "users"

    # Unique identification number for each user
    id: Mapped[int] = mapped_column(primary_key=True)

    # Store the user's full name
    full_name: Mapped[str] = mapped_column(String(100))

    # Prevent multiple accounts with the same email address
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True
    )

    # Store the hashed password, never the original password
    password_hash: Mapped[str] = mapped_column(String(255))

    # Automatically record when the account was created
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )