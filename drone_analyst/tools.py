"""The read-only LangChain tool.

Two layers, so you can follow it easily:
  1. retrieve_security_events()  - plain Python. Calls the existing query
     functions and returns a dict. No LangChain, no API key needed.
  2. build_tool()               - wraps layer 1 as a LangChain "tool": a function
     plus a description a chat model can read and decide to call.

LangChain is imported inside build_tool(), so replaying frames never needs it.
"""

import json

from . import queries
from .db import connect_readonly


def _norm(text):
    """'Main Gate' -> 'main_gate' so people and models can write it naturally."""
    return text.strip().lower().replace(" ", "_") if text else ""


def retrieve_security_events(conn, object_filter="", location=""):
    """Look up visits and alerts. Read-only: it only runs SELECT queries."""
    obj, loc = object_filter.strip(), _norm(location)

    visits = queries.list_visits(conn, obj or None)          # existing function
    if loc:
        visits = [v for v in visits if v["location"] == loc]

    alerts = queries.list_alerts(conn)                       # existing function
    if obj:
        alerts = [a for a in alerts
                  if obj.lower() in (a["object_id"].lower(), a["label"].lower())]
    if loc:
        alerts = [a for a in alerts if a["location"] == loc]

    return {
        "filters": {"object": obj or None, "location": loc or None},
        "visit_count": len(visits),
        # a "sighting" = one frame in which the object was seen
        "sighting_count": sum(len(v["frame_ids"]) for v in visits),
        "visits": [{k: v[k] for k in
                    ("visit_id", "object_id", "label", "location",
                     "start_ts", "end_ts", "frame_ids")} for v in visits],
        "alert_count": len(alerts),
        "alerts": [{k: a[k] for k in
                    ("alert_id", "rule", "object_id", "location", "ts",
                     "message", "frame_ids")} for a in alerts],
    }


def build_tool(db_path):
    """Create the LangChain tool bound to one database file."""
    from langchain_core.tools import tool

    @tool
    def get_security_events(object_filter: str = "", location: str = "") -> str:
        """Look up drone security visits and loitering alerts (read-only).

        Use this to answer questions about who or what was seen, how many times
        an object visited, and whether any alert fired. Returns JSON with visit
        and sighting counts, start/end timestamps, locations, alerts, and the
        supporting frame ids.

        Args:
            object_filter: an object id such as "T-201" or a label such as
                "truck" or "person". Leave empty for all objects.
            location: an area name such as "main_gate" or "garage".
                Leave empty for all locations.
        """
        conn = connect_readonly(db_path)
        try:
            return json.dumps(retrieve_security_events(conn, object_filter, location),
                              indent=2)
        finally:
            conn.close()

    return get_security_events
