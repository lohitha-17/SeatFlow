# Import the password hashing utility
from pwdlib import PasswordHash


# Initialize the recommended password hashing algorithm (Argon2)
password_hasher = PasswordHash.recommended()


# Convert a plain-text password into a secure hash
def hash_password(password: str) -> str:

    # Generate and return the hashed password
    return password_hasher.hash(password)


# Check whether the entered password matches the stored hash
def verify_password(password: str, hashed_password: str) -> bool:

    # Return True if the password matches, otherwise False
    return password_hasher.verify(password, hashed_password)