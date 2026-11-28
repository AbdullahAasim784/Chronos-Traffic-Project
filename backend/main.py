"""Chronos-Traffic API (FastAPI): the only part of the project that opens the database.

The Streamlit frontend never touches SQLite; every page asks this API for data through
utils/api_client.py. The endpoints are split into route files by who uses them:

  backend/routes/public.py     no sign-in   datasets, roads, directions, forecasts
  backend/routes/auth.py       no sign-in   POST /login -> login token
  backend/routes/admin.py      admin token  dashboard, historical and model-performance data
  backend/routes/anomalies.py  admin token  cameras, saving detections, alerts, Resolve / Dismiss

Shared helpers: backend/db.py (database connections), backend/security.py (login tokens).

Run:  uvicorn backend.main:app --reload      ->  interactive docs at http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from backend.db import unpack_database
from backend.routes import admin, anomalies, auth, public

unpack_database()   # server only: creates traffic.db from traffic.db.gz on first start

app = FastAPI(title="Chronos-Traffic API", version="2.0")

# Compress large replies (e.g. a year of traffic history), so pages load faster over the internet.
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.include_router(public.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(anomalies.router)
