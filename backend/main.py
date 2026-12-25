# Import FastAPI to create our web application
from fastapi import FastAPI

# Create our backend application and set its title
app = FastAPI(title="SeatFlow API")


# Define the endpoint that responds to GET requests at "/"
@app.get("/")
# Define the function that handles this request
def home():
    # Return a welcome message that FastAPI converts into JSON
    return {"message": "Welcome to SeatFlow API"}