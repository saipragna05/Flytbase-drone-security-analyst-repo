import json

import pytest

from drone_analyst import db
from drone_analyst.tools import retrieve_security_events


def test_retrieve_truck_visits_plain_python(replayed):
    r = retrieve_security_events(replayed, object_filter="T-201")
    assert (r["visit_count"], r["sighting_count"], r["alert_count"]) == (2, 9, 0)


def test_retrieve_gate_alert_plain_python(replayed):
    r = retrieve_security_events(replayed, location="Main Gate")   # spaces/case are normalised
    assert r["alert_count"] == 1
    alert = r["alerts"][0]
    assert alert["object_id"] == "P-102" and alert["ts"] == "2026-03-14T00:01:30"
    assert alert["frame_ids"][-1] == "F0010"


def test_read_only_connection_cannot_write(tmp_path, replayed):
    import sqlite3
    path = replayed.execute("PRAGMA database_list").fetchone()[2]
    ro = db.connect_readonly(path)
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("DELETE FROM alerts")
    assert ro.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 1
    ro.close()


def test_direct_langchain_tool_invocation(replayed):
    """DIRECT call of the LangChain tool object. No chat model is involved."""
    pytest.importorskip("langchain_core")
    from drone_analyst.tools import build_tool
    path = replayed.execute("PRAGMA database_list").fetchone()[2]
    tool = build_tool(path)
    assert tool.name == "get_security_events"

    q1 = json.loads(tool.invoke({"object_filter": "T-201"}))
    assert (q1["visit_count"], q1["sighting_count"]) == (2, 9)

    q2 = json.loads(tool.invoke({"location": "main_gate"}))
    assert q2["alert_count"] == 1
    assert q2["alerts"][0]["ts"] == "2026-03-14T00:01:30"
    assert q2["alerts"][0]["frame_ids"][-1] == "F0010"
