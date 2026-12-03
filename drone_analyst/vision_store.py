"""Storage for real-video captions.

Deliberately separate from the simulated data: its own table (clip_captions),
its own functions, and `replay` never touches it. Standard library only, so
importing this never needs the vision packages.
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS clip_captions (
    frame_id     TEXT NOT NULL,     -- e.g. street-f00045 (clip name + frame number)
    model_name   TEXT NOT NULL,     -- which model wrote the caption
    source       TEXT NOT NULL,     -- the clip file
    frame_index  INTEGER NOT NULL,  -- frame number inside the clip
    clip_time_s  REAL NOT NULL,     -- seconds from the start of the clip
    caption      TEXT NOT NULL,
    credit       TEXT NOT NULL,     -- who made the clip / licence note
    PRIMARY KEY (frame_id, model_name)   -- re-running replaces, never duplicates
);
CREATE INDEX IF NOT EXISTS idx_caps_time ON clip_captions(source, clip_time_s);
"""


def ensure_schema(conn):
    conn.executescript(SCHEMA)


def save_caption(conn, frame_id, model_name, source, frame_index, clip_time_s, caption, credit):
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO clip_captions VALUES (?,?,?,?,?,?,?)",
            (frame_id, model_name, source, frame_index, clip_time_s, caption, credit),
        )


def list_captions(conn, source=None):
    """Captions in time order (by clip, then seconds into the clip)."""
    sql = "SELECT * FROM clip_captions"
    params = []
    if source:
        sql += " WHERE source = ?"
        params.append(source)
    return conn.execute(sql + " ORDER BY source, clip_time_s", params).fetchall()
