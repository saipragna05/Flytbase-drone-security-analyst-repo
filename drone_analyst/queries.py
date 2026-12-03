"""Read-only questions you can ask the database. Nothing here changes any data."""

import json


def search_frames(conn, obj=None, since=None, until=None):
    """Find frames by object and/or time.

    obj    : an object id ("T-201") or a label ("truck"), case-insensitive
    since  : keep frames at or after this ISO time  (inclusive)
    until  : keep frames before this ISO time       (exclusive)
    ISO times sort correctly as plain text, so simple comparisons work.
    """
    where, params = [], []
    if obj:
        where.append(
            "EXISTS (SELECT 1 FROM detections x WHERE x.frame_id = f.frame_id "
            "AND (lower(x.object_id) = lower(?) OR lower(x.label) = lower(?)))"
        )
        params += [obj, obj]
    if since:
        where.append("f.ts >= ?")
        params.append(since)
    if until:
        where.append("f.ts < ?")
        params.append(until)

    sql = (
        "SELECT f.*, group_concat(d.object_id || ' ' || d.label, ', ') AS objects "
        "FROM frames f LEFT JOIN detections d ON d.frame_id = f.frame_id "
        + ("WHERE " + " AND ".join(where) + " " if where else "")
        + "GROUP BY f.frame_id ORDER BY f.ts, f.frame_id"
    )
    return conn.execute(sql, params).fetchall()


def list_visits(conn, obj=None):
    """Visits, oldest first. `obj` filters by object id or label."""
    sql = "SELECT * FROM visits"
    params = []
    if obj:
        sql += " WHERE lower(object_id) = lower(?) OR lower(label) = lower(?)"
        params = [obj, obj]
    rows = conn.execute(sql + " ORDER BY start_ts, object_id", params).fetchall()
    return [_with_frame_list(r) for r in rows]


def list_alerts(conn):
    rows = conn.execute("SELECT * FROM alerts ORDER BY ts").fetchall()
    return [_with_frame_list(r) for r in rows]


def visit_counts(conn):
    """How many visits each object has made: [(object_id, label, count), ...]."""
    return [tuple(r) for r in conn.execute(
        "SELECT object_id, label, COUNT(*) FROM visits "
        "GROUP BY object_id, label ORDER BY object_id")]


def table_counts(conn):
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("frames", "detections", "visits", "alerts")}


def _with_frame_list(row):
    d = dict(row)
    d["frame_ids"] = json.loads(d["frame_ids"])  # JSON text -> Python list
    return d
