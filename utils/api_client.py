"""The frontend's ONLY connection to data: every page gets and saves data through these
functions, which call the FastAPI backend over HTTP. No page opens the database itself.

  fetch(endpoint, **params)     GET, cached for 5 minutes (lists, forecasts, history...)
  fetch_df(endpoint, **params)  same, returned as a pandas DataFrame (admin tables)
  get(endpoint, **params)       GET without cache (things that change often: today's alerts)
  post(endpoint, payload) / patch(endpoint, payload)   send data (save a detection, resolve an alert)
  login(username, password)     POST /login, returns (user, token) or None

Admin requests carry the login token from st.session_state["token"] automatically.
The backend address is API_BASE_URL in utils/config.py.
"""
import pandas as pd
import requests
import streamlit as st

from utils.config import API_BASE_URL, API_TIMEOUT

# Errors to catch around any call here: backend down, timeout, error reply, bad JSON.
API_ERRORS = (requests.RequestException, ValueError)


def _headers():
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _request(method, endpoint, headers, params=None, json=None):
    """Send one request; raise a readable error for anything that isn't a success."""
    response = requests.request(method, f"{API_BASE_URL}{endpoint}", params=params, json=json,
                                headers=headers, timeout=API_TIMEOUT)
    if response.status_code == 401 and endpoint != "/login":
        # Token missing or expired: sign the admin out, so the page sends them to Sign In.
        for key in ("authenticated", "user", "token"):
            st.session_state.pop(key, None)
        raise requests.HTTPError("Your session has expired. Please sign in again.", response=response)
    if not response.ok:
        try:
            detail = response.json().get("detail", response.reason)
        except ValueError:
            detail = response.reason
        raise requests.HTTPError(f"{response.status_code}: {detail}", response=response)
    return response.json()


@st.cache_data(ttl=300, show_spinner=False)
def _cached_get(endpoint, params, _headers):
    # The leading underscore keeps the token out of the cache key (same data for every admin).
    return _request("GET", endpoint, _headers, params=dict(params))


def fetch(endpoint, **params):
    """Cached GET. Reruns and page switches reuse the reply for 5 minutes."""
    return _cached_get(endpoint, tuple(sorted(params.items())), _headers())


def fetch_df(endpoint, **params):
    """Cached GET of a {"columns": [...], "rows": [...]} table, as a DataFrame (columns kept even if empty)."""
    data = fetch(endpoint, **params)
    return pd.DataFrame(data["rows"], columns=data["columns"])


def get(endpoint, **params):
    """GET without cache."""
    return _request("GET", endpoint, _headers(), params=params)


def post(endpoint, payload):
    return _request("POST", endpoint, _headers(), json=payload)


def patch(endpoint, payload):
    return _request("PATCH", endpoint, _headers(), json=payload)


def login(username, password):
    """(user, token) for a valid admin, None for a wrong username/password.
    Raises API_ERRORS if the backend can't be reached."""
    try:
        reply = _request("POST", "/login", {}, json={"username": username, "password": password})
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in (401, 403):
            return None
        raise
    return reply["user"], reply["token"]
