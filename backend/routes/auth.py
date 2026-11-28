"""POST /login: checks the username + password and returns a login token.

The password check itself is in backend/auth.py (pwdlib, hashed passwords).
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.auth import verify_login
from backend.security import TOKEN_HOURS, create_token

router = APIRouter(tags=["Sign in"])


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    """Valid admin -> {"token": ..., "user": {...}}. Wrong username/password -> 401."""
    user = verify_login(body.username.strip(), body.password)
    if user is None:
        raise HTTPException(401, "Invalid username or password")
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator access only")
    return {"token": create_token(user), "user": user, "expires_in_hours": TOKEN_HOURS}
