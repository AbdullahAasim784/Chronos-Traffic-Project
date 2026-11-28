"""Road anomaly alerts (sign-in required): cameras, saving detections, today's alerts,
history by day, Resolve / Dismiss.

The CNN itself runs in the Streamlit app (utils/anomaly_model.py); only its result
(camera, class, confidence) is sent here to be stored. Rows are never deleted:
"dismissed" only hides an alert from the dashboard.
"""
import sqlite3
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.db import TIME_FMT, read_db, table, write_db
from backend.security import require_admin

router = APIRouter(prefix="/anomalies", tags=["Anomaly alerts"], dependencies=[Depends(require_admin)])

KARACHI = ZoneInfo("Asia/Karachi")
DUPLICATE_WINDOW = timedelta(minutes=10)              # same camera + type within 10 min = not saved again
LOGGED_TYPES = ("accident", "flooded", "uncertain")   # normal traffic is not logged
STATUSES = ("active", "resolved", "dismissed")

ALERT_COLUMNS = """SELECT a.anomaly_id, a.detected_time, a.anomaly_type, a.confidence_score, a.status,
                          COALESCE(c.camera_name, 'Camera ' || a.camera_id) AS camera_name
                   FROM anomaly_logs a LEFT JOIN cameras c ON c.camera_id = a.camera_id"""


def karachi_now():
    """Current Karachi time without timezone info (matches the stored text times)."""
    return datetime.now(KARACHI).replace(tzinfo=None)


def _alerts(sql, params):
    """Run an alert query; 503 if the anomaly tables were never set up."""
    try:
        with read_db() as con:
            return table(con.execute(sql, params))
    except sqlite3.OperationalError:
        raise HTTPException(503, "Anomaly tables are not set up (run python -m backend.database, then python -m backend.setup_cameras)")


@router.get("/cameras")
def cameras():
    """All registered road cameras."""
    try:
        with read_db() as con:
            return table(con.execute("SELECT camera_id, camera_name FROM cameras ORDER BY camera_id"))
    except sqlite3.OperationalError:
        return {"columns": ["camera_id", "camera_name"], "rows": []}


@router.get("/today")
def todays_alerts():
    """Today's alerts (since 12:00 AM Karachi), newest first, without dismissed ones."""
    start = karachi_now().replace(hour=0, minute=0, second=0, microsecond=0)
    return _alerts(f"""{ALERT_COLUMNS}
                       WHERE a.detected_time >= ? AND a.status != 'dismissed'
                       ORDER BY a.detected_time DESC, a.anomaly_id DESC""", (start.strftime(TIME_FMT),))


@router.get("")
def alerts_on_day(day: date = Query(...), camera_id: int | None = Query(None, ge=1)):
    """Every alert saved on one calendar day (all statuses), newest first; optionally one camera."""
    start = datetime.combine(day, time.min)
    params = [start.strftime(TIME_FMT), (start + timedelta(days=1)).strftime(TIME_FMT)]
    camera_filter = ""
    if camera_id is not None:
        camera_filter = "AND a.camera_id = ?"
        params.append(camera_id)
    return _alerts(f"""{ALERT_COLUMNS}
                       WHERE a.detected_time >= ? AND a.detected_time < ? {camera_filter}
                       ORDER BY a.detected_time DESC, a.anomaly_id DESC""", params)


class Detection(BaseModel):
    camera_id: int | None = None
    label: str
    confidence_pct: float = Field(..., ge=0, le=100)


@router.post("")
def save_detection(body: Detection, admin: dict = Depends(require_admin)):
    """Store one CNN result in Karachi time. Returns {"outcome": ..., "detail": ...}:

    saved       new alert stored (detail = anomaly_id)
    duplicate   same camera + type already logged in the last 10 minutes (detail = that time)
    not_logged  normal traffic
    no_camera   the file is not from a registered camera
    """
    label = body.label.lower()
    if label not in LOGGED_TYPES:
        return {"outcome": "not_logged", "detail": None}
    if body.camera_id is None:
        return {"outcome": "no_camera", "detail": None}

    now = karachi_now()
    with write_db() as con:
        if not con.execute("SELECT 1 FROM cameras WHERE camera_id = ?", (body.camera_id,)).fetchone():
            return {"outcome": "no_camera", "detail": None}
        recent = con.execute(
            """SELECT detected_time FROM anomaly_logs
               WHERE camera_id = ? AND anomaly_type = ? AND detected_time >= ?
               ORDER BY detected_time DESC LIMIT 1""",
            (body.camera_id, label, (now - DUPLICATE_WINDOW).strftime(TIME_FMT)),
        ).fetchone()
        if recent:
            return {"outcome": "duplicate", "detail": recent[0]}
        cur = con.execute(
            """INSERT INTO anomaly_logs (camera_id, user_id, detected_time, anomaly_type, confidence_score, status)
               VALUES (?, ?, ?, ?, ?, 'active')""",
            (body.camera_id, admin["user_id"], now.strftime(TIME_FMT), label,
             round(min(max(body.confidence_pct / 100, 0.0), 1.0), 4)),   # table stores 0-1
        )
        return {"outcome": "saved", "detail": cur.lastrowid}


class StatusChange(BaseModel):
    status: str


@router.patch("/{anomaly_id}")
def set_status(anomaly_id: int, body: StatusChange):
    """Resolve or dismiss an alert (dismissed = hidden from the dashboard, kept in the database)."""
    if body.status not in STATUSES:
        raise HTTPException(422, f"Status must be one of {', '.join(STATUSES)}")
    with write_db() as con:
        changed = con.execute("UPDATE anomaly_logs SET status = ? WHERE anomaly_id = ?",
                              (body.status, anomaly_id)).rowcount
    if not changed:
        raise HTTPException(404, "Alert not found")
    return {"anomaly_id": anomaly_id, "status": body.status}
