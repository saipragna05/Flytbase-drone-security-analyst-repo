from drone_analyst import queries
from drone_analyst.replay import run_replay
from drone_analyst.scenario import build_demo_frames


def test_replay_twice_leaves_counts_unchanged(conn):
    first = run_replay(conn, build_demo_frames())
    second = run_replay(conn, build_demo_frames())
    assert first["new_frames"] == 24 and first["new_detections"] == 22
    assert second["new_frames"] == 0 and second["new_detections"] == 0
    assert queries.table_counts(conn) == {"frames": 24, "detections": 22,
                                          "visits": 4, "alerts": 1}


def test_search_by_object_id_and_by_label(replayed):
    by_id = queries.search_frames(replayed, obj="T-201")
    by_label = queries.search_frames(replayed, obj="TRUCK")      # case-insensitive
    assert [r["frame_id"] for r in by_id] == [f"F{n:04d}" for n in range(16, 25)]
    assert [r["frame_id"] for r in by_label] == [r["frame_id"] for r in by_id]


def test_search_unknown_object_returns_nothing(replayed):
    assert queries.search_frames(replayed, obj="bicycle") == []


def test_time_window_start_inclusive_end_exclusive(replayed):
    rows = queries.search_frames(replayed, obj="P-102",
                                 since="2026-03-14T00:01:20", until="2026-03-14T00:01:40")
    assert [r["frame_id"] for r in rows] == ["F0008", "F0009", "F0010", "F0011"]

    # until == the timestamp of F0011 (00:01:35): that frame must be EXCLUDED
    rows = queries.search_frames(replayed, obj="P-102",
                                 since="2026-03-14T00:01:20", until="2026-03-14T00:01:35")
    assert [r["frame_id"] for r in rows] == ["F0008", "F0009", "F0010"]

    # since == the timestamp of F0008 (00:01:20): that frame must be INCLUDED
    assert queries.search_frames(replayed, since="2026-03-14T00:01:20",
                                 until="2026-03-14T00:01:25")[0]["frame_id"] == "F0008"


def test_time_window_without_object(replayed):
    rows = queries.search_frames(replayed, since="2026-03-14T00:00", until="2026-03-14T00:01")
    assert [r["frame_id"] for r in rows] == ["F0001", "F0002", "F0003"]


def test_frame_telemetry_is_stored(replayed):
    row = queries.search_frames(replayed, obj="T-201")[0]
    assert row["location"] == "garage" and row["altitude_m"] == 25.0
    assert "Blue Ford F150" in row["description"]
