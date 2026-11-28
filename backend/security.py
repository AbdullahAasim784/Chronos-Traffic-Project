"""Login tokens (JWT) for the admin endpoints.

How it works:
  1. POST /login checks the username + password (backend/auth.py) and returns a token:
     a signed string that says "this is admin <name>, valid for 12 hours".
  2. The Streamlit frontend sends it with every admin request in the header
     Authorization: Bearer <token>
  3. require_admin() checks the signature and expiry. A missing, fake or expired token
     gets 401, so nobody can read admin data or change alerts without signing in.

SECRET_KEY signs the tokens. On a server set your own long random value as the
SECRET_KEY environment variable; the default below is only for running on your PC.
"""
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

SECRET_KEY = os.getenv("SECRET_KEY", "chronos-traffic-local-dev-key-change-on-server")
ALGORITHM = "HS256"
TOKEN_HOURS = 12

_bearer = HTTPBearer(auto_error=False)   # reads "Authorization: Bearer <token>"


def create_token(user):
    """Signed token for a user dict from verify_login()."""
    payload = {
        "sub": user["username"],
        "uid": user["user_id"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    """FastAPI dependency: returns the token's user info, or stops the request with 401/403."""
    if credentials is None:
        raise HTTPException(401, "Sign in required")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Session expired, please sign in again")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid sign-in token")
    if payload.get("role") != "admin":
        raise HTTPException(403, "Administrator access only")
    return {"username": payload["sub"], "user_id": payload["uid"], "role": payload["role"]}
