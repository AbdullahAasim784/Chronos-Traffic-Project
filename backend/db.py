"""The ONLY place the API opens the SQLite database.

Every route file uses these helpers, so connection settings live in one spot:
  read_db()   read-only connection (most endpoints; can never change data by accident)
  write_db()  read-write connection, commits on success (login check, anomaly alerts)
  records()   rows as a list of dicts   -> e.g. [{"location_id": 1, "location_name": "..."}]
  table()     columns + rows (compact)  -> {"columns": [...], "rows": [[...], ...]}
              used for long tables (traffic history, forecasts): no repeated keys,
              and the frontend can rebuild a pandas DataFrame with the same columns.
"""
import gzip
import shutil
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from backend.database import DB_PATH   # backend/traffic.db

TIME_FMT = "%Y-%m-%d %H:%M:%S"          # how datetimes are stored in SQLite

# Compressed copy of the database for servers (traffic.db itself is too large for GitHub).
PACKED_DB = Path(__file__).resolve().parent / "traffic.db.gz"


def unpack_database():
    """On a server: build traffic.db from traffic.db.gz the first time the API starts.
    Does nothing when the database already exists (your PC, or a server that already has it)."""
    if DB_PATH.exists() or not PACKED_DB.exists():
        return
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    part = DB_PATH.with_name(DB_PATH.name + ".part")    # renamed only when complete
    with gzip.open(PACKED_DB, "rb") as src, open(part, "wb") as dst:
        shutil.copyfileobj(src, dst, 1024 * 1024)
    part.replace(DB_PATH)


def _require_db():
    if not DB_PATH.exists():
        raise HTTPException(503, "SQLite database not found")


@contextmanager
def read_db():
    """Read-only connection for one request; rows behave like dicts (row["column"])."""
    _require_db()
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


@contextmanager
def write_db():
    """Read-write connection with foreign keys on. Commits if the block finishes without an error."""
    _require_db()
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def records(cursor):
    """All rows of a query as a list of dicts (FastAPI turns them into JSON)."""
    return [dict(row) for row in cursor.fetchall()]


def table(cursor):
    """All rows of a query as {"columns": [...], "rows": [[...]]} (compact JSON for long tables)."""
    columns = [d[0] for d in cursor.description]
    return {"columns": columns, "rows": [list(row) for row in cursor.fetchall()]}
