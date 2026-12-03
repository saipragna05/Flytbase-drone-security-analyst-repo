"""The rules. Frames go in one at a time (like a live feed); visits and alerts come out.

Two ideas:
  VISIT  = one uninterrupted stay of one object in one place. If we stop seeing
           it for more than VISIT_GAP_S seconds, the visit ends; a later
           sighting starts a new visit.
  ALERT  = a visit inside an alert zone that reaches LOITER_THRESHOLD_S seconds.
           It fires once, at the first frame that reaches the threshold.
"""

from dataclasses import dataclass, field
from datetime import datetime

from . import config


@dataclass
class Visit:
    object_id: str
    label: str
    location: str
    start: datetime
    end: datetime
    frame_ids: list = field(default_factory=list)
    alerted: bool = False

    @property
    def visit_id(self):
        # Built from the first frame id, so it is the same on every replay.
        return f"VIS-{self.object_id}-{self.frame_ids[0]}"


@dataclass
class Alert:
    rule: str
    object_id: str
    label: str
    location: str
    ts: datetime
    message: str
    frame_ids: list

    @property
    def alert_id(self):
        return f"ALR-{self.object_id}-{self.frame_ids[-1]}"


class EventEngine:
    def __init__(self, visit_gap_s=config.VISIT_GAP_S,
                 loiter_s=config.LOITER_THRESHOLD_S,
                 alert_zones=config.ALERT_ZONES):
        self.visit_gap_s = visit_gap_s
        self.loiter_s = loiter_s
        self.alert_zones = alert_zones
        self.open_visits = {}   # object_id -> Visit that is still going
        self.visits = []        # finished visits
        self.alerts = []

    def process_frame(self, frame):
        """Feed one frame (in time order). Returns any alerts raised by it."""
        now = datetime.fromisoformat(frame.ts)
        self._close_stale(now)
        new_alerts = []

        for object_id, label in frame.detections:
            visit = self.open_visits.get(object_id)

            # Same object but a different place -> that visit is over.
            if visit and visit.location != frame.location:
                self._close(object_id)
                visit = None

            if visit is None:
                visit = Visit(object_id, label, frame.location, start=now, end=now)
                self.open_visits[object_id] = visit

            visit.end = now
            visit.frame_ids.append(frame.frame_id)

            alert = self._check_loitering(visit)
            if alert:
                new_alerts.append(alert)

        return new_alerts

    def finish(self):
        """Call after the last frame to close anything still open."""
        for object_id in list(self.open_visits):
            self._close(object_id)

    # --- internals -----------------------------------------------------------

    def _check_loitering(self, visit):
        if visit.alerted or visit.location not in self.alert_zones:
            return None
        dwell = (visit.end - visit.start).total_seconds()
        if dwell < self.loiter_s:
            return None
        visit.alerted = True  # makes sure this visit alerts exactly once
        alert = Alert(
            rule="loitering",
            object_id=visit.object_id,
            label=visit.label,
            location=visit.location,
            ts=visit.end,
            message=(f"{visit.label.capitalize()} {visit.object_id} loitering at "
                     f"{visit.location.replace('_', ' ')} for {int(dwell)}s "
                     f"(since {visit.start.strftime('%H:%M:%S')})"),
            frame_ids=list(visit.frame_ids),  # copy: all frames up to the trigger
        )
        self.alerts.append(alert)
        return alert

    def _close_stale(self, now):
        for object_id, visit in list(self.open_visits.items()):
            if (now - visit.end).total_seconds() > self.visit_gap_s:
                self._close(object_id)

    def _close(self, object_id):
        self.visits.append(self.open_visits.pop(object_id))
