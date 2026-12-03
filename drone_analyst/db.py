"""Database setup. SQLite is a database stored in one ordinary file - no server needed."""

import sqlite3
from pathlib import Path

SCHEMA = """
-- One row per video frame. frame_id is the PRIMARY KEY, which means SQLite
-- refuses a second row with the same id. That is what makes replays repeatable.
CREATE TABLE IF NOT EXISTS frames (
    frame_id    TEXT PRIMARY KEY,
    ts          TEXT NOT NULL,      -- ISO time, e.g. 2026-03-14T12:00:05
    location    TEXT NOT NULL,      -- area the drone is looking at
    lat         REAL,               -- telemetry: drone position
    lon         REAL,
    altitude_m  REAL,               -- telemetry: drone altitude
    description TEXT NOT NULL       -- text standing in for the video image
);
CREATE INDEX IF NOT EXISTS idx_frames_ts ON frames(ts);

-- Which simulated objects appear in which frame.
CREATE TABLE IF NOT EXISTS detections (
    frame_id  TEXT NOT NULL REFERENCES frames(frame_id),
    object_id TEXT NOT NULL,        -- e.g. T-201
    label     TEXT NOT NULL,        -- e.g. truck
    PRIMARY KEY (frame_id, object_id)
);
CREATE INDEX IF NOT EXISTS idx_det_object ON detections(object_id);

-- DERIVED tables: rebuilt from frames every replay, never edited by hand.
CREATE TABLE IF NOT EXISTS visits (
    visit_id  TEXT PRIMARY KEY,
    object_id TEXT NOT NULL,
    label     TEXT NOT NULL,
    location  TEXT NOT NULL,
    start_ts  TEXT NOT NULL,
    end_ts    TEXT NOT NULL,
    frame_ids TEXT NOT NULL         -- JSON list of supporting frame ids
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id  TEXT PRIMARY KEY,
    rule      TEXT NOT NULL,
    object_id TEXT NOT NULL,
    label     TEXT NOT NULL,
    location  TEXT NOT NULL,
    ts        TEXT NOT NULL,        -- moment the alert fired
    message   TEXT NOT NULL,
    frame_ids TEXT NOT NULL         -- JSON list of supporting frame ids
);
"""


def connect(path) -> sqlite3.Connection:
    """Open (and create if needed) the database, making sure tables exist."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row  # lets us read columns by name: row["ts"]
    conn.executescript(SCHEMA)
    return conn


def connect_readonly(path) -> sqlite3.Connection:
    """Open the database so that writing is impossible (SQLite enforces mode=ro).

    The LangChain tool uses this, so even a buggy or tricked tool cannot change data.
    """
    uri = f"file:{Path(path).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn
