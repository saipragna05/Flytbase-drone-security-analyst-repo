"""Command-line interface. Run:  python -m drone_analyst <command> --help"""

import argparse

from . import config, db, queries
from .replay import run_replay
from .scenario import build_demo_frames


def _t(iso):
    """2026-03-14T12:00:05 -> 2026-03-14 12:00:05 (easier to read)."""
    return iso.replace("T", " ")


def cmd_replay(conn, args):
    s = run_replay(conn, build_demo_frames())
    print("Replay finished")
    print(f"  new frames inserted      : {s['new_frames']}")
    print(f"  new detections inserted  : {s['new_detections']}")
    print(f"  visits (rebuilt)         : {s['visits']}")
    print(f"  alerts (rebuilt)         : {s['alerts']}")
    print("Rows now in database:", queries.table_counts(conn))


def cmd_frames(conn, args):
    rows = queries.search_frames(conn, args.object, args.since, args.until)
    for r in rows:
        objs = r["objects"] or "-"
        print(f"{r['frame_id']}  {_t(r['ts'])}  {r['location']:<9} "
              f"alt {r['altitude_m']:>4.0f}m  [{objs}]  {r['description']}")
    print(f"{len(rows)} frame(s) matched")


def cmd_visits(conn, args):
    visits = queries.list_visits(conn, args.object)
    for v in visits:
        secs = int((_parse(v['end_ts']) - _parse(v['start_ts'])).total_seconds())
        print(f"{v['visit_id']}  {v['label']} {v['object_id']} at {v['location']}")
        print(f"    {_t(v['start_ts'])} -> {_t(v['end_ts'])} ({secs}s)  "
              f"frames: {', '.join(v['frame_ids'])}")
    print("\nVisit counts per object:")
    for object_id, label, n in queries.visit_counts(conn):
        if not args.object or args.object.lower() in (object_id.lower(), label.lower()):
            print(f"  {object_id} ({label}): {n} visit(s)")


def cmd_alerts(conn, args):
    alerts = queries.list_alerts(conn)
    for a in alerts:
        print(f"ALERT {a['alert_id']}  [{a['rule']}]  {_t(a['ts'])}")
        print(f"    {a['message']}")
        print(f"    supporting frames: {', '.join(a['frame_ids'])}")
    print(f"{len(alerts)} alert(s)")


def cmd_ask(conn, args):
    # Imported here so replay/search never need LangChain installed.
    from . import ask
    if not (args.demo or args.question or args.object or args.location):
        raise SystemExit("give a question, --demo, or --object/--location")
    code = ask.run(args.db, args.question, args.demo, args.direct, args.object, args.location)
    if code:
        raise SystemExit(code)


def cmd_vision(conn, args):
    from . import vision, vision_store
    vision_store.ensure_schema(conn)

    if args.show:
        rows = vision_store.list_captions(conn, args.source)
        for r in rows:
            print(f"{r['frame_id']}  t={r['clip_time_s']:>7.3f}s  [{r['model_name']}]")
            print(f"    caption: {r['caption']}")
            print(f"    source : {r['source']}   credit: {r['credit']}")
        print(f"{len(rows)} caption(s) stored")
        return

    if not (args.clip and args.credit):
        raise SystemExit("vision needs --clip and --credit (or use --show)")
    try:
        vision.run_vision(conn, args.clip, args.credit, args.frames, args.model)
    except vision.VisionError as e:
        raise SystemExit(f"\nVISION BLOCKED: {e}")
    print("\nSaved. Read them back with:  python3 -m drone_analyst vision --show")


def _parse(iso):
    from datetime import datetime
    return datetime.fromisoformat(iso)


def build_parser():
    p = argparse.ArgumentParser(prog="drone_analyst",
                                description="Drone Security Analyst prototype")
    p.add_argument("--db", default=str(config.DB_PATH), help="SQLite file path")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("replay", help="load the demo frames and (re)build visits/alerts") \
        .set_defaults(func=cmd_replay)

    f = sub.add_parser("frames", help="search frames by object and/or time")
    f.add_argument("--object", help='object id or label, e.g. T-201 or truck')
    f.add_argument("--since", help="ISO time, inclusive, e.g. 2026-03-14T12:00")
    f.add_argument("--until", help="ISO time, exclusive")
    f.set_defaults(func=cmd_frames)

    v = sub.add_parser("visits", help="list visits and per-object visit counts")
    v.add_argument("--object", help="object id or label")
    v.set_defaults(func=cmd_visits)

    sub.add_parser("alerts", help="list alerts").set_defaults(func=cmd_alerts)

    vi = sub.add_parser("vision", help="caption frames of a real clip with a pretrained model")
    vi.add_argument("--clip", help="path to a short video you are allowed to use")
    vi.add_argument("--credit", help='attribution, e.g. "Name, title, licence, URL"')
    vi.add_argument("--frames", type=int, choices=[3, 4, 5], default=4, help="frames to sample")
    vi.add_argument("--model", default="Salesforce/blip-image-captioning-base")
    vi.add_argument("--show", action="store_true", help="print stored captions in time order")
    vi.add_argument("--source", help="with --show: only this clip file name")
    vi.set_defaults(func=cmd_vision)

    a = sub.add_parser("ask", help="answer a question via the read-only LangChain tool")
    a.add_argument("question", nargs="?", help="question for a chat model (needs ANTHROPIC_API_KEY)")
    a.add_argument("--demo", action="store_true", help="run the two Milestone 3 test questions")
    a.add_argument("--direct", action="store_true", help="skip the model; call the tool directly")
    a.add_argument("--object", help="direct mode: object id or label")
    a.add_argument("--location", help="direct mode: area, e.g. main_gate")
    a.set_defaults(func=cmd_ask)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    conn = db.connect(args.db)
    args.func(conn, args)
