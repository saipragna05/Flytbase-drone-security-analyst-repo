# Drone Security Analyst (prototype)

A terminal prototype of an analyst for a docked drone that patrols a fixed property. It replays
**simulated** frames (text descriptions + telemetry), stores them in SQLite, turns them into
**visits** and **loitering alerts**, lets you search by object and time, exposes a read-only
**LangChain tool**, and can caption frames of a real clip with a pretrained vision-language model.

> **Status at a glance**
> - Verified (automated tests, 25 passing): replay, search, visits, alerts, direct LangChain tool lookup, caption storage using a **labelled stub** captioner.
> - **Pending (not yet run anywhere):** a chat model choosing and calling the tool, and real BLIP captions. The build sandbox had no model API key and could not reach Hugging Face.
> - Not tested on Windows. The Windows commands below are written for PowerShell but were run only on Linux.

## Feature spec

**Value to a property owner:** automated monitoring that turns hours of drone footage into a short,
searchable record ("the blue truck visited twice today") and an immediate alert when someone lingers
somewhere they should not.

**Key requirements**
1. **Replay and search.** Ingest frames (timestamp, location, altitude, description, object IDs) into SQLite; the same replay can be run repeatedly without creating duplicates; frames are searchable by object (ID or label) and by time window.
2. **Events and alerts.** Group sightings into visits (the same truck seen twice, hours apart, is two visits). Raise exactly one `loitering` alert when an object stays in an alert zone for 30 seconds, with timestamp and supporting frame IDs. A brief pass-through raises nothing.
3. **Explainable queries.** Visits and alerts can be retrieved through a read-only tool that a LangChain chat model can call, and real-clip captions are stored separately with frame ID, clip time, source and model name.

## Setup and run (Windows PowerShell)

```powershell
cd drone-analyst
py -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m pip install --upgrade pip

python -m drone_analyst replay        # core replay: standard library only, no installs needed
python -m drone_analyst replay        # run again: "new frames inserted: 0"
python -m drone_analyst frames --object truck
python -m drone_analyst frames --object P-102 --since 2026-03-14T00:01:20 --until 2026-03-14T00:01:40
python -m drone_analyst visits
python -m drone_analyst alerts

pip install -r requirements.txt       # LangChain, only needed for `ask`
python -m drone_analyst ask --demo    # direct tool call (no model, no API key), clearly labelled

pip install -r requirements-dev.txt   # pytest (+ matplotlib/reportlab to rebuild docs)
python -m pytest
python scripts\benchmark.py
```

Times are ISO text (`2026-03-14T12:00`). `--since` is inclusive, `--until` is exclusive.
Linux/macOS: use `python3`, `source .venv/bin/activate`, and `/` in paths.

### Optional: model-driven `ask` (pending, never run)
```powershell
$env:ANTHROPIC_API_KEY = "your-key"
python -m drone_analyst ask "How many times did truck T-201 visit?"
```
The model name comes from `DRONE_ANALYST_MODEL` (default `anthropic:claude-sonnet-5-5`, unverified).
If a model is configured, `ask` prints which tool the model chose and with which arguments.
Without one, it says it is making a DIRECT TOOL CALL and that the arguments were chosen by the script.

### Optional: real captions on a clip you are allowed to use (pending, never run)
```powershell
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-vision.txt
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
python -m drone_analyst vision --clip "C:\path\to\clip.mp4" --credit "Author, Title, Licence, URL" --frames 4
python -m drone_analyst vision --show
```
The first run downloads about 1 GB (`Salesforce/blip-image-captioning-base`). To check the sampling
and storage plumbing without a model or a real clip, `python scripts\make_synthetic_clip.py data\synthetic_test.mp4`
makes a tiny test clip (not a realistic scene).

## Architecture

![Architecture](docs/architecture.png)

| File | Job |
|---|---|
| `scenario.py` | Fictional day (24 frames) and a seeded large generator for timing |
| `db.py` | SQLite schema; a read-only connection helper for the tool |
| `replay.py` | `INSERT OR IGNORE` frames, then rebuild visits and alerts |
| `events.py` | Visit grouping and the loitering rule, processed frame by frame |
| `queries.py` | Read-only searches |
| `tools.py`, `ask.py` | The LangChain tool and the `ask` command |
| `vision.py`, `vision_store.py` | Frame sampling, captioning, and the separate `clip_captions` table |
| `config.py` | All thresholds in one place |

## Design decisions and assumptions

- **SQLite, one file.** No server to install; frame IDs are primary keys, so replays are repeatable.
- **Derived data is rebuilt.** Visits and alerts are deleted and recomputed from stored frames on each replay, so rule changes never leave stale rows.
- **Visit** = uninterrupted sightings of one object in one place; a gap over **15 s** (three missed frames at 5 s cadence) or a change of place ends it. *Assumption.*
- **Loitering** = a visit in an alert zone (`main_gate` only) lasting **at least 30 s**, fired once, at the first frame that reaches 30 s. Counting "after 30 seconds" as `>= 30` is an interpretation.
- **Single visible object per frame** in the large benchmark generator; the demo scenario has no overlaps either. Real footage would have several.
- **Read-only tool.** It opens SQLite with `mode=ro`; a test confirms a `DELETE` through it is refused.
- **Captions are separate.** Own table keyed by `(frame_id, model_name)`; `replay` never touches it. Optional packages are imported only inside the functions that need them.
- **Fictional data.** Date, coordinates and objects are invented.

## Testing

`python -m pytest` → **25 passed** (final run: 0.62 s; full list in `docs/results/test_output.txt`). Every test uses a temporary database.

- Replaying twice leaves 24 frames, 22 detections, 4 visits, 1 alert (second replay inserts 0 new rows).
- Search by object ID and by label; time windows with inclusive start and **exclusive end**.
- T-201: 2 visits across 9 sightings. P-101: no alert. P-102: exactly 1 alert at 00:01:30, last supporting frame F0010.
- Rule boundaries: 25 s no alert, exactly 30 s alerts, a 195 s stay alerts once, garage never alerts, 25 s gap splits a visit, 15 s gap does not.
- Direct LangChain tool invocation returns the expected JSON; the read-only connection rejects writes.
- Caption storage with a **stub captioner** (not a model): time-ordered, no duplicates on rerun, untouched by replay.
- Replay works in a Python where cv2, torch, transformers and LangChain cannot be imported.
- I also temporarily changed the threshold to 35 s: 5 tests failed, and passed again after restoring 30 s.

## Benchmark

`python scripts/benchmark.py`: 5 runs per size, fresh on-disk SQLite file each run, Linux sandbox (1 vCPU), Python 3.12.3.
The timer covers inserting every frame and detection (with commit), reading them back, running the visit and alert rules, and
writing visits and alerts. It excludes generating the frames, creating the empty database, Python start-up, and any vision or LLM work.

| Frames | Median time | Range | Frames/s (median) | Visits | Alerts |
|---|---|---|---|---|---|
| 1,000 | 0.013 s | 0.012–0.015 s | 77,585 | 80 | 16 |
| 10,000 | 0.070 s | 0.067–0.105 s | 142,148 | 814 | 148 |

Your machine will differ. These are simulated text frames, so the numbers say nothing about real video processing speed.

## How Claude assisted

Built interactively with Claude (Anthropic) in the claude.ai chat using its code-execution sandbox (not Claude Code). The milestones, acceptance
numbers and constraints came from the requester; Claude wrote the code, tests, diagram and documents, ran them, and reported failures
(for example, that the model could not be downloaded). Claude suggested the assumptions above (15 s gap, gate-only zone, `>= 30`).

[YOUR NOTES: what you reviewed, changed or learned]

## Limitations and next steps

- Model-driven tool calling and real BLIP captions are **unverified**; no captioning errors can be reported yet. After running locally, record any wrong captions here.
- Detection is simulated; there is no object detector or tracker, so object IDs are given, not inferred.
- One object per frame at a time in the generated data; no per-object zone rules beyond a single alert zone.
- Vision captions are not yet linked to the simulated frames; they are queried by clip time only.
- Possible next steps: a video-summary sentence, follow-up question answering with memory, a stronger VLM.

## Demo video

[WATCH THE DEMO VIDEO : https://drive.google.com/file/d/1dVAwSNna21tY9ZNVmtlhGkHPzWeyw6Zo/view?usp=sharing]

## Clip credit

The repository contains no third-party video. When you caption a clip, the `--credit` text you supply is stored with every caption
and shown by `vision --show`. Add the credit for your clip here: [CLIP CREDIT: ADD HERE]
