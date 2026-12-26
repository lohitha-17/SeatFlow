# Import tools to access environment variables and file paths
import os
from pathlib import Path

# Import the function that reads our .env file
from dotenv import load_dotenv

# Import tools to configure the database connection
from sqlalchemy import create_engine, URL

# Import the tool that creates database sessions
from sqlalchemy.orm import sessionmaker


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