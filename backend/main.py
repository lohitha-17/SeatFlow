# Import FastAPI to create our backend application
from fastapi import FastAPI

# Import authentication and event management routers
from backend.routers import auth, events, reservations, payments


# Initialize the SeatFlow backend application
app = FastAPI(title="SeatFlow API")


# Register authentication endpoints
app.include_router(auth.router)

# Register event management endpoints
app.include_router(events.router)
app.include_router(reservations.router)
app.include_router(payments.router)


# Define the home endpoint
@app.get("/")
def home():

    # Return a welcome message in JSON format
    return {"message": "Welcome to SeatFlow API"}