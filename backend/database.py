# Import tools to access environment variables and file paths
import os
from pathlib import Path

# Import the function that reads our .env file
from dotenv import load_dotenv

# Import tools to configure the database connection
from sqlalchemy import create_engine, URL

# Import tools for database sessions and model definitions
from sqlalchemy.orm import sessionmaker, DeclarativeBase


# Locate the .env file in the SeatFlow root directory
env_path = Path(__file__).resolve().parent.parent / ".env"

# Load environment variables from the .env file
load_dotenv(env_path)


# Configure our PostgreSQL connection details
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username="seatflow_user",
    password=os.environ["POSTGRES_PASSWORD"],
    host="127.0.0.1",
    port=5433,
    database="seatflow_db",
)


# Create the engine that manages database connections
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


# Create a factory for generating database sessions
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Create a shared base class for all database models
# SQLAlchemy uses this to keep track of our table definitions
class Base(DeclarativeBase):
    pass


# Provide a database session for each API request
def get_db():

    # Create a new database session
    db = SessionLocal()

    try:
        # Make the session available to the API endpoint
        yield db

    finally:
        # Close the session after the request finishes
        # This prevents unnecessary database resource usage
        db.close()