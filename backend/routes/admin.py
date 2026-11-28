"""Admin data (sign-in required): Admin Dashboard, Historical Analysis, Model Performance.

Every endpoint has `Depends(require_admin)`, so it only answers requests that carry a
valid login token (see backend/security.py).
Long tables are returned as {"columns": [...], "rows": [[...]]} (see table() in backend/db.py);
the frontend turns them back into pandas DataFrames.
"""
from fastapi import APIRouter, Depends, Query

from backend.db import read_db, table
from backend.security import require_admin

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


# ---------- Admin Dashboard ----------
@router.get("/forecasts")
def forecasts(direction_id: int = Query(..., ge=1)):
    """Every stored forecast for one direction (time, predicted vehicles, congestion)."""
    with read_db() as con:
        return table(con.execute(
            "SELECT datetime AS ts, predicted_count AS vehicles, congestion FROM forecasts "
            "WHERE direction_id = ? ORDER BY datetime", (direction_id,)))


@router.get("/busiest-roads")
def busiest_roads(dataset_id: int = Query(..., ge=1), limit: int = Query(3, ge=1, le=20)):
    """Top roads in a dataset by average forecast per 15 min (fair even if dates differ)."""
    with read_db() as con:
        return table(con.execute(
            """SELECT l.location_name, AVG(f.predicted_count) AS avg_count
               FROM forecasts f
               JOIN location_directions ld ON f.direction_id = ld.direction_id
               JOIN locations l ON ld.location_id = l.location_id
               WHERE l.dataset_id = ?
               GROUP BY l.location_id, l.location_name
               ORDER BY avg_count DESC LIMIT ?""", (dataset_id, limit)))


# ---------- Historical Analysis ----------
@router.get("/traffic-history")
def traffic_history(direction_id: int = Query(..., ge=1)):
    """Every recorded 15-minute count for one direction."""
    with read_db() as con:
        return table(con.execute(
            "SELECT datetime, vehicle_count FROM traffic_counts WHERE direction_id = ? ORDER BY datetime",
            (direction_id,)))


# ---------- Model Performance ----------
@router.get("/model-metrics")
def model_metrics(direction_id: int = Query(..., ge=1)):
    """MAE / RMSE / R² for one direction, one row per evaluation type."""
    with read_db() as con:
        return table(con.execute(
            "SELECT evaluation_type, evaluation_start, evaluation_end, actual_records, matched_records, "
            "mae, rmse, r2_score FROM model_metrics WHERE direction_id = ? ORDER BY evaluation_type",
            (direction_id,)))


@router.get("/validation")
def validation(direction_id: int = Query(..., ge=1), evaluation_type: str = Query(...)):
    """Actual vs predicted, timestamp by timestamp, for one direction and evaluation type."""
    with read_db() as con:
        return table(con.execute(
            "SELECT datetime, actual, predicted, min_predicted, max_predicted, error, absolute_error, status "
            "FROM forecast_validation WHERE direction_id = ? AND evaluation_type = ? ORDER BY datetime",
            (direction_id, evaluation_type)))


@router.get("/model-comparison")
def model_comparison(dataset_id: int = Query(..., ge=1), evaluation_type: str = Query(...)):
    """Every direction in a dataset with its metrics, best (lowest MAE) first."""
    with read_db() as con:
        return table(con.execute(
            """SELECT ld.direction_id, l.location_name, ld.heading,
                      m.mae, m.rmse, m.r2_score, m.matched_records
               FROM model_metrics m
               JOIN location_directions ld ON ld.direction_id = m.direction_id
               JOIN locations l ON l.location_id = ld.location_id
               WHERE l.dataset_id = ? AND m.evaluation_type = ?
               ORDER BY m.mae""", (dataset_id, evaluation_type)))
