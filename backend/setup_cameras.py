"""Adds the four Karachi road cameras to the `cameras` table.

The IDs come from the camera folder names, so camera001_Karsaz_Rd is camera_id 1, and so on.
That way the Anomaly page and the database always agree on which camera is which.

Run from the project folder (after backend/database.py):   python -m backend.setup_cameras
Safe to run more than once.
"""
import re

from backend.database import DB_PATH, get_connection

PROJECT_DIR = DB_PATH.parent.parent
# Camera/camera001_Karsaz_Rd, ... (the folder may be named "Camera" or "camera")
CAMERA_DIR = next((PROJECT_DIR / n for n in ("Camera", "camera") if (PROJECT_DIR / n).is_dir()),
                  PROJECT_DIR / "Camera")

# Display names. Keys are the camera numbers in the folder names (camera001_... -> 1).
CAMERA_NAMES = {
    1: "Karsaz Rd",
    2: "Shah re Faisal Rd",
    3: "Rashid Minhas Rd",
    4: "Hassan Square",
}


def folder_cameras():
    """Read camera numbers from the camera folder: {1: 'camera001_Karsaz_Rd', ...}."""
    found = {}
    if CAMERA_DIR.is_dir():
        for folder in CAMERA_DIR.iterdir():
            match = re.match(r"camera0*(\d+)_", folder.name, re.IGNORECASE)
            if folder.is_dir() and match:
                found[int(match.group(1))] = folder.name
    return found


def add_cameras(conn):
    folders = folder_cameras()
    for cam_id, name in CAMERA_NAMES.items():
        # If the name is already used by another ID, free it first (keeps camera_name UNIQUE happy).
        conn.execute("DELETE FROM cameras WHERE camera_name = ? AND camera_id != ?", (name, cam_id))
        conn.execute(
            """INSERT INTO cameras (camera_id, camera_name) VALUES (?, ?)
               ON CONFLICT(camera_id) DO UPDATE SET camera_name = excluded.camera_name""",
            (cam_id, name),
        )
        folder = folders.get(cam_id, "no matching folder found")
        print(f"  camera_id {cam_id}: {name:<20} <- {folder}")

    extra = sorted(set(folders) - set(CAMERA_NAMES))
    if extra:
        print("  Note: these folders have no name in CAMERA_NAMES:", [folders[i] for i in extra])


def main():
    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH} (run python -m backend.database first)")

    with get_connection() as conn:   # one transaction: all or nothing
        add_cameras(conn)
        print("\nCameras table now:")
        for row in conn.execute("SELECT camera_id, camera_name FROM cameras ORDER BY camera_id"):
            print("  ", row)


if __name__ == "__main__":
    main()
