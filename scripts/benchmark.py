"""Time the replay on larger simulated feeds.  Usage: python scripts/benchmark.py

What the timer INCLUDES (per run, on a fresh on-disk SQLite file):
  1. ingest   - INSERT every frame and detection, then commit
  2. rebuild  - read all frames back, run the visit/alert rules, write visits and alerts
  (these two steps are exactly what `run_replay` does)
What it EXCLUDES: building the simulated frames in Python, creating the empty database,
starting Python, printing, and all vision / LangChain / model work.
"""
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from drone_analyst import db, queries
from drone_analyst.replay import ingest_frames, rebuild_events
from drone_analyst.scenario import build_large_frames

SIZES = [1000, 10000]
RUNS = 5


def one_run(n):
    frames = build_large_frames(n)                       # NOT timed
    with tempfile.TemporaryDirectory() as tmp:
        conn = db.connect(Path(tmp) / "bench.db")        # NOT timed
        t0 = time.perf_counter()
        ingest_frames(conn, frames)
        t1 = time.perf_counter()
        visits, alerts = rebuild_events(conn)
        t2 = time.perf_counter()
        counts = queries.table_counts(conn)
        conn.close()
    return {"ingest_s": t1 - t0, "rebuild_s": t2 - t1, "total_s": t2 - t0,
            "visits": visits, "alerts": alerts, "counts": counts}


def main():
    out = {"python": platform.python_version(), "platform": platform.platform(),
           "runs_per_size": RUNS, "results": []}
    print(f"Python {out['python']} | {out['platform']} | {RUNS} runs per size\n")
    print(f"{'frames':>7} {'median total s':>15} {'min-max s':>14} {'frames/s (median)':>18} "
          f"{'ingest s':>9} {'rebuild s':>10} {'visits':>7} {'alerts':>7}")
    for n in SIZES:
        runs = [one_run(n) for _ in range(RUNS)]
        assert all(r["counts"]["frames"] == n for r in runs)
        totals = [r["total_s"] for r in runs]
        med = statistics.median(totals)
        row = {"frames": n, "median_total_s": med, "min_total_s": min(totals),
               "max_total_s": max(totals), "frames_per_s_median": n / med,
               "median_ingest_s": statistics.median(r["ingest_s"] for r in runs),
               "median_rebuild_s": statistics.median(r["rebuild_s"] for r in runs),
               "visits": runs[0]["visits"], "alerts": runs[0]["alerts"],
               "detections": runs[0]["counts"]["detections"]}
        out["results"].append(row)
        print(f"{n:>7} {med:>15.3f} {min(totals):>6.3f}-{max(totals):<6.3f} {n / med:>18,.0f} "
              f"{row['median_ingest_s']:>9.3f} {row['median_rebuild_s']:>10.3f} "
              f"{row['visits']:>7} {row['alerts']:>7}")
    Path("docs/results").mkdir(parents=True, exist_ok=True)
    Path("docs/results/benchmark.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
