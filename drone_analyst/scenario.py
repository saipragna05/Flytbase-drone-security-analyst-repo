"""A made-up day on a made-up property.

Every frame is invented text standing in for what a camera would see.
Frame ids are numbered in time order (F0001, F0002, ...), so the same scenario
always produces the same ids. That is what lets us replay it safely.
"""

from datetime import datetime, timedelta

from .config import FRAME_INTERVAL_S
from .models import Frame

DEMO_DATE = "2026-03-14"

# Fictional drone position and altitude (metres) for each area it can look at.
LOCATIONS = {
    "main_gate": (37.00010, -122.00040, 30.0),
    "garage":    (37.00030, -122.00010, 25.0),
    "driveway":  (37.00020, -122.00025, 35.0),
}


def _burst(rows, start_time, count, location, description, detections):
    """Add `count` frames, one every FRAME_INTERVAL_S seconds, starting at start_time."""
    start = datetime.fromisoformat(f"{DEMO_DATE}T{start_time}")
    lat, lon, alt = LOCATIONS[location]
    for i in range(count):
        ts = (start + timedelta(seconds=i * FRAME_INTERVAL_S)).isoformat()
        rows.append((ts, location, lat, lon, alt, description, list(detections)))


def build_demo_frames():
    rows = []

    # 1) Brief pass-through: person P-101 crosses the gate in 10 s -> NO alert.
    _burst(rows, "00:00:00", 3, "main_gate",
           "Person walking through the main gate", [("P-101", "person")])

    # 2) Loiterer: person P-102 stands at the gate for 45 s -> exactly ONE alert.
    _burst(rows, "00:01:00", 10, "main_gate",
           "Person standing at the main gate, not moving", [("P-102", "person")])

    # 3) Quiet patrol, nothing to see.
    _burst(rows, "06:00:00", 2, "driveway",
           "Driveway clear, no activity", [])

    # 4) Truck T-201, first visit: 5 consecutive frames (20 s).
    _burst(rows, "12:00:00", 5, "garage",
           "Blue Ford F150 parked at the garage", [("T-201", "truck")])

    # 5) The SAME truck comes back hours later: a second visit.
    _burst(rows, "15:30:00", 4, "garage",
           "Blue Ford F150 returns to the garage", [("T-201", "truck")])

    rows.sort(key=lambda r: r[0])  # time order, so ids are stable
    return [
        Frame(f"F{n:04d}", ts, loc, lat, lon, alt, desc, dets)
        for n, (ts, loc, lat, lon, alt, desc, dets) in enumerate(rows, start=1)
    ]


def build_large_frames(n_frames, seed=7):
    """A bigger, repeatable simulated day for timing tests.

    Time moves forward one frame every FRAME_INTERVAL_S seconds. The feed is a
    series of "episodes": one object stays in one place for 1-12 frames, then
    the camera sees nothing for 4-8 frames, then the next episode starts. Only
    one object is visible at a time (a simplification). Same seed = same data.
    """
    import random

    rng = random.Random(seed)
    objects = [("P-%03d" % i, "person") for i in range(1, 21)] + \
              [("T-%03d" % i, "truck") for i in range(1, 11)] + \
              [("C-%03d" % i, "car") for i in range(1, 11)]
    places = list(LOCATIONS)
    start = datetime.fromisoformat(f"{DEMO_DATE}T00:00:00")

    frames = []
    while len(frames) < n_frames:
        object_id, label = rng.choice(objects)
        place = rng.choice(places)
        lat, lon, alt = LOCATIONS[place]
        for _ in range(rng.randint(1, 12)):                    # object present
            frames.append((place, lat, lon, alt, [(object_id, label)]))
        for _ in range(rng.randint(4, 8)):                     # nothing visible
            frames.append(("driveway", *LOCATIONS["driveway"], []))
    frames = frames[:n_frames]

    width = max(6, len(str(n_frames)))
    result = []
    for i, (place, lat, lon, alt, dets) in enumerate(frames):
        ts = (start + timedelta(seconds=i * FRAME_INTERVAL_S)).isoformat()
        text = (f"{dets[0][1].capitalize()} {dets[0][0]} at {place.replace('_', ' ')}"
                if dets else "Nothing visible")
        result.append(Frame(f"B{i + 1:0{width}d}", ts, place, lat, lon, alt, text, dets))
    return result
