"""Anomaly alerts, through the API (backend/routes/anomalies.py does the database work).

Used by the Anomaly Detection page (save after Analyze, history) and the Admin Dashboard
(today's alerts, Resolve / Dismiss). Function names are the same as before the API move,
so the pages call them the same way.
"""
import pandas as pd
import requests
import streamlit as st

from utils.api_client import API_ERRORS, fetch_df, get, patch, post


def _table_or_none(endpoint, **params):
    """Alert table as a DataFrame; None if the anomaly tables were never set up (503)."""
    try:
        data = get(endpoint, **params)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 503:
            return None
        raise
    return pd.DataFrame(data["rows"], columns=data["columns"])


def save_detection(camera_id, label, confidence_pct):
    """Store one detection (the backend adds the time and the signed-in admin). Returns (outcome, detail):

    ("saved", anomaly_id)        new alert stored
    ("duplicate", "HH:MM:SS..")  same camera + type already logged in the last 10 minutes
    ("not_logged", None)         normal traffic
    ("no_camera", None)          file is not from a registered camera folder
    """
    reply = post("/anomalies", {"camera_id": camera_id, "label": str(label), "confidence_pct": float(confidence_pct)})
    return reply["outcome"], reply["detail"]


def todays_alerts():
    """Today's alerts (since 12:00 AM Karachi), newest first, without dismissed ones. Not cached,
    so new detections show up on the next refresh. None if anomaly logging isn't set up."""
    return _table_or_none("/anomalies/today")


def set_status(anomaly_id, status):
    """Resolve / Dismiss button callback. A failed request shows a small message instead of an error page."""
    try:
        patch(f"/anomalies/{int(anomaly_id)}", {"status": status})
    except API_ERRORS as exc:
        st.toast(f"Couldn't update the alert: {exc}")


def alerts_on_day(day, camera_id=None):
    """Every alert saved on one calendar day (all statuses), newest first. None if not set up."""
    params = {"day": day.isoformat()}
    if camera_id is not None:
        params["camera_id"] = int(camera_id)
    return _table_or_none("/anomalies", **params)


def camera_list():
    """{camera_id: camera_name} for the filters (empty if the backend can't be reached)."""
    try:
        cams = fetch_df("/anomalies/cameras")
    except API_ERRORS:
        return {}
    return dict(zip(cams["camera_id"].astype(int), cams["camera_name"]))
