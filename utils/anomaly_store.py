# Anomaly alerts, through the API (backend/routes/anomalies.py does the database work).
# Used by the Anomaly Detection page (save after Analyze, history) and the Admin Dashboard (today's alerts, Resolve / Dismiss).

import pandas as pd
import requests
import streamlit as st

from utils.api_client import API_ERRORS, fetch_df, get, patch, post

def _table_or_none(endpoint, **params):
    try:
        data = get(endpoint, **params)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 503:
            return None
        raise
    return pd.DataFrame(data["rows"], columns=data["columns"])


def save_detection(camera_id, label, confidence_pct):
    reply = post("/anomalies", {"camera_id": camera_id, "label": str(label), "confidence_pct": float(confidence_pct)})
    return reply["outcome"], reply["detail"]


def todays_alerts():
    return _table_or_none("/anomalies/today")


def set_status(anomaly_id, status):
    try:
        patch(f"/anomalies/{int(anomaly_id)}", {"status": status})
    except API_ERRORS as exc:
        st.toast(f"Couldn't update the alert: {exc}")


def alerts_on_day(day, camera_id=None):
    params = {"day": day.isoformat()}
    if camera_id is not None:
        params["camera_id"] = int(camera_id)
    return _table_or_none("/anomalies", **params)


def camera_list():
    try:
        cams = fetch_df("/anomalies/cameras")
    except API_ERRORS:
        return {}
    return dict(zip(cams["camera_id"].astype(int), cams["camera_name"]))
