"""Replay = load frames into SQLite, then run the event rules over them in time order."""

import json

from .events import EventEngine


def ingest_frames(conn, frames):
    """Store frames. Returns (new_frames, new_detections) actually inserted.

    INSERT OR IGNORE skips rows whose primary key already exists, so running the
    same replay twice adds nothing the second time.
    """
    new_frames = new_dets = 0
    with conn:  # one transaction: all rows are saved together, or none are
        for f in frames:
            cur = conn.execute(
                "INSERT OR IGNORE INTO frames VALUES (?,?,?,?,?,?,?)",
                (f.frame_id, f.ts, f.location, f.lat, f.lon, f.altitude_m, f.description),
            )
            new_frames += cur.rowcount
            for object_id, label in f.detections:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO detections VALUES (?,?,?)",
                    (f.frame_id, object_id, label),
                )
                new_dets += cur.rowcount
    return new_frames, new_dets


def _load_frames_in_time_order(conn):
    """Read frames back out of SQLite as Frame-like objects for the engine."""
    from .models import Frame

    dets = {}
    for r in conn.execute("SELECT frame_id, object_id, label FROM detections ORDER BY object_id"):
        dets.setdefault(r["frame_id"], []).append((r["object_id"], r["label"]))
    return [
        Frame(r["frame_id"], r["ts"], r["location"], r["lat"], r["lon"],
              r["altitude_m"], r["description"], dets.get(r["frame_id"], []))
        for r in conn.execute("SELECT * FROM frames ORDER BY ts, frame_id")
    ]


def rebuild_events(conn):
    """Throw away old visits/alerts and recompute them from the stored frames.

    Visits and alerts are *derived* data, so recomputing is always safe and
    always gives the same answer for the same frames.
    """
    engine = EventEngine()
    for frame in _load_frames_in_time_order(conn):
        engine.process_frame(frame)
    engine.finish()

    with conn:
        conn.execute("DELETE FROM visits")
        conn.execute("DELETE FROM alerts")
        for v in engine.visits:
            conn.execute(
                "INSERT INTO visits VALUES (?,?,?,?,?,?,?)",
                (v.visit_id, v.object_id, v.label, v.location,
                 v.start.isoformat(), v.end.isoformat(), json.dumps(v.frame_ids)),
            )
        for a in engine.alerts:
            conn.execute(
                "INSERT INTO alerts VALUES (?,?,?,?,?,?,?,?)",
                (a.alert_id, a.rule, a.object_id, a.label, a.location,
                 a.ts.isoformat(), a.message, json.dumps(a.frame_ids)),
            )
    return len(engine.visits), len(engine.alerts)


def run_replay(conn, frames):
    """Full replay. Returns a summary dict used by the CLI."""
    new_frames, new_dets = ingest_frames(conn, frames)
    visits, alerts = rebuild_events(conn)
    return {"new_frames": new_frames, "new_detections": new_dets,
            "visits": visits, "alerts": alerts}
