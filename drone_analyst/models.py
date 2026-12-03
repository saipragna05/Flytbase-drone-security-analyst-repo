"""Small data containers. A dataclass is just a tidy way to bundle named fields."""

from dataclasses import dataclass, field


@dataclass
class Frame:
    frame_id: str
    ts: str                 # ISO timestamp, e.g. "2026-03-14T12:00:05"
    location: str
    lat: float
    lon: float
    altitude_m: float
    description: str
    # Each detection is (object_id, label), e.g. ("T-201", "truck").
    detections: list = field(default_factory=list)
