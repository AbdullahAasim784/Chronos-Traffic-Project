# Backend (FastAPI) server image, used by Railway.
# Only the backend/ folder goes in: no Streamlit, no TensorFlow, so it stays small and fast.
# (Streamlit Community Cloud ignores this file; it runs the frontend from requirements.txt.)
FROM python:3.12-slim

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/

# Railway gives the port in $PORT. On first start the API unpacks backend/traffic.db.gz.
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
