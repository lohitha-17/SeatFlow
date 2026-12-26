# Import FastAPI to create our backend application
from fastapi import FastAPI

# Import our authentication router
from backend.routers import auth


# Initialize the SeatFlow backend application
app = FastAPI(title="SeatFlow API")


# Register authentication endpoints with FastAPI
app.include_router(auth.router)


# Define the home endpoint
@app.get("/")
def home():

    # Return a welcome message in JSON format
    return {"message": "Welcome to SeatFlow API"}