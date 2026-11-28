"""Public endpoints (no sign-in): datasets, roads, directions and forecasts.

Used by Home, the public Traffic Dashboard, and the admin pages' Dataset / Location /
Direction selectors (the same road lists, so they are not repeated in routes/admin.py).
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query

from backend.db import TIME_FMT, read_db, records

router = APIRouter(tags=["Public"])


@router.get("/health")
def health():
    """Quick check that the API is running and can open the database."""
    with read_db() as con:
        con.execute("SELECT 1")
    return {"status": "ok"}


@router.get("/datasets")
def datasets():
    """Datasets that can be picked (Victoria, Karachi)."""
    with read_db() as con:
        return records(con.execute(
            "SELECT dataset_id, dataset_name, region FROM datasets WHERE is_available = 1 ORDER BY dataset_name"))


@router.get("/locations")
def locations(dataset_id: int = Query(..., ge=1)):
    """Monitored roads in one dataset, with map coordinates."""
    with read_db() as con:
        return records(con.execute(
            """SELECT location_id, location_name, latitude, longitude
               FROM locations WHERE dataset_id = ? ORDER BY location_name""", (dataset_id,)))


@router.get("/directions")
def directions(location_id: int = Query(..., ge=1)):
    """Traffic directions (headings) of one road."""
    with read_db() as con:
        return records(con.execute(
            "SELECT direction_id, heading FROM location_directions WHERE location_id = ? ORDER BY heading",
            (location_id,)))


@router.get("/forecast-times")
def forecast_times(direction_id: int = Query(..., ge=1)):
    """Every forecast timestamp for one direction (feeds the date / time picker).
    Plain strings keep the reply small even for months of 15-minute forecasts."""
    with read_db() as con:
        return [row[0] for row in con.execute(
            "SELECT datetime FROM forecasts WHERE direction_id = ? ORDER BY datetime", (direction_id,))]


@router.get("/forecast-dashboard")
def forecast_dashboard(direction_id: int = Query(..., ge=1), reference: str = Query(...)):
    """Everything the public dashboard shows for one direction from a reference time:
    the road, the last recorded count that day, and the next 7 days of forecasts."""
    try:
        reference_dt = datetime.fromisoformat(reference)
        if reference_dt.tzinfo is not None:
            raise ValueError("Reference must be a local time without timezone")
        reference = reference_dt.strftime(TIME_FMT)
    except ValueError:
        raise HTTPException(422, "Use YYYY-MM-DD HH:MM:SS without timezone")

    with read_db() as con:
        location = con.execute(
            """SELECT l.location_name, l.latitude, l.longitude, ld.heading, d.dataset_name
               FROM location_directions ld
               JOIN locations l ON l.location_id = ld.location_id
               JOIN datasets d ON d.dataset_id = l.dataset_id
               WHERE ld.direction_id = ?""", (direction_id,)).fetchone()
        if location is None:
            raise HTTPException(404, "Direction not found")

        # Latest recorded count at or before the reference time, on the same day only.
        observed = con.execute(
            """SELECT datetime, vehicle_count FROM traffic_counts
               WHERE direction_id = ? AND datetime <= ? AND datetime >= substr(?, 1, 10) || ' 00:00:00'
               ORDER BY datetime DESC LIMIT 1""", (direction_id, reference, reference)).fetchone()

        # Only 7 days (+1 h) of forecasts: the UI never needs the whole table.
        end = (reference_dt + timedelta(days=7, hours=1)).strftime(TIME_FMT)
        forecasts = records(con.execute(
            """SELECT datetime, predicted_count, traffic_percentage, congestion, yhat_lower, yhat_upper
               FROM forecasts WHERE direction_id = ? AND datetime >= ? AND datetime <= ?
               ORDER BY datetime""", (direction_id, reference, end)))

    return {"location": dict(location), "reference": reference,
            "observed": dict(observed) if observed else None, "forecasts": forecasts}
