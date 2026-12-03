import json
from datetime import datetime, timedelta

from drone_analyst import queries
from drone_analyst.events import EventEngine
from drone_analyst.models import Frame


def _frames(object_id, label, location, start_s, count, step=5):
    base = datetime(2026, 1, 1)
    return [Frame(f"X{start_s + i * step:05d}", (base + timedelta(seconds=start_s + i * step)).isoformat(),
                  location, 0.0, 0.0, 30.0, "test", [(object_id, label)]) for i in range(count)]


def _run(frames, **kw):
    engine = EventEngine(**kw)
    for f in frames:
        engine.process_frame(f)
    engine.finish()
    return engine


# ---- the demo scenario ------------------------------------------------------

def test_truck_has_two_visits_across_nine_sightings(replayed):
    visits = queries.list_visits(replayed, "T-201")
    assert len(visits) == 2
    assert sum(len(v["frame_ids"]) for v in visits) == 9
    assert [v["start_ts"] for v in visits] == ["2026-03-14T12:00:00", "2026-03-14T15:30:00"]
    assert visits[0]["frame_ids"][0] == "F0016" and visits[1]["frame_ids"][-1] == "F0024"


def test_brief_gate_pass_through_causes_no_alert(replayed):
    visits = queries.list_visits(replayed, "P-101")
    assert len(visits) == 1 and visits[0]["location"] == "main_gate"
    assert not [a for a in queries.list_alerts(replayed) if a["object_id"] == "P-101"]


def test_loiterer_causes_exactly_one_alert_at_0001_30_on_f0010(replayed):
    alerts = [a for a in queries.list_alerts(replayed) if a["object_id"] == "P-102"]
    assert len(alerts) == 1
    a = alerts[0]
    assert a["rule"] == "loitering" and a["location"] == "main_gate"
    assert a["ts"] == "2026-03-14T00:01:30"
    assert a["frame_ids"][-1] == "F0010"
    assert a["frame_ids"] == [f"F{n:04d}" for n in range(4, 11)]
    assert len(queries.list_alerts(replayed)) == 1        # and nothing else alerted


# ---- rule boundaries --------------------------------------------------------

def test_29_seconds_no_alert_but_exactly_30_alerts():
    assert _run(_frames("P-1", "person", "main_gate", 0, 6)).alerts == []        # 25 s
    just_30 = _run(_frames("P-1", "person", "main_gate", 0, 7))                  # 30 s
    assert len(just_30.alerts) == 1


def test_long_stay_still_alerts_only_once():
    engine = _run(_frames("P-1", "person", "main_gate", 0, 40))                  # 195 s
    assert len(engine.alerts) == 1 and len(engine.visits) == 1


def test_long_stay_outside_alert_zone_does_not_alert():
    assert _run(_frames("T-1", "truck", "garage", 0, 40)).alerts == []


def test_gap_longer_than_15s_splits_visits_but_15s_does_not():
    split = _run(_frames("T-1", "truck", "garage", 0, 2) + _frames("T-1", "truck", "garage", 30, 2))
    assert len(split.visits) == 2                                                 # 25 s gap
    joined = _run(_frames("T-1", "truck", "garage", 0, 2) + _frames("T-1", "truck", "garage", 20, 2))
    assert len(joined.visits) == 1                                                # 15 s gap


def test_dwell_resets_after_leaving_so_two_short_stays_do_not_alert():
    two_stays = _frames("P-1", "person", "main_gate", 0, 4) + _frames("P-1", "person", "main_gate", 100, 4)
    assert _run(two_stays).alerts == []


def test_moving_to_another_place_starts_a_new_visit():
    frames = _frames("P-1", "person", "main_gate", 0, 3) + _frames("P-1", "person", "garage", 15, 3)
    assert len(_run(frames).visits) == 2


def test_alert_frame_ids_are_json_round_trippable(replayed):
    raw = replayed.execute("SELECT frame_ids FROM alerts").fetchone()[0]
    assert json.loads(raw)[0] == "F0004"
