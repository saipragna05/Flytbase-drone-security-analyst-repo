"""Build docs/report.pdf from the saved results in docs/results/. Needs reportlab.
Usage (from the project root): python scripts/build_report.py
Run the tests and benchmark first so the saved results are current."""
import datetime
import json
import sys
import tempfile
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from drone_analyst import db, queries
from drone_analyst.replay import run_replay
from drone_analyst.scenario import build_demo_frames
from drone_analyst.tools import retrieve_security_events

RES = ROOT / "docs" / "results"
styles = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13)
H1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=15, spaceBefore=10, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=7, leading=8.6, backColor=colors.HexColor("#f3f4f6"),
                      borderPadding=4, spaceBefore=3, spaceAfter=6)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.5, leading=11)


def P(text, style=BODY):
    return Paragraph(text, style)


def bullets(items):
    return [P("- " + escape(t), BODY) for t in items]


def code(text, width=105):
    lines = []
    for line in text.rstrip().splitlines():
        lines += textwrap.wrap(line, width, subsequent_indent="    ") or [""]
    return Preformatted("\n".join(lines), CODE)


def table(rows, widths, header=True):
    data = [[P(escape(str(c)), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9ca3af")),
             ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")))
    t.setStyle(TableStyle(style))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawString(0.8 * inch, 0.5 * inch, "Drone Security Analyst - prototype report")
    canvas.drawRightString(letter[0] - 0.8 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


# ---- live evidence, produced at build time ---------------------------------
with tempfile.TemporaryDirectory() as tmp:
    conn = db.connect(Path(tmp) / "report.db")
    run_replay(conn, build_demo_frames())
    q1 = retrieve_security_events(conn, object_filter="T-201")
    q2 = retrieve_security_events(conn, location="main_gate")
    conn.close()

bench = json.loads((RES / "benchmark.json").read_text())
test_out = (RES / "test_output.txt").read_text()
passed_line = [l for l in test_out.splitlines() if " passed" in l or " failed" in l][-1].strip("= ")
test_names = [l.split("::")[1].split(" PASSED")[0] for l in test_out.splitlines() if " PASSED" in l]
demo_out = (RES / "demo_output.txt").read_text()
vision_out = (RES / "vision_blocked_output.txt").read_text()

story = []
story.append(P("Drone Security Analyst - Prototype Report", styles["Title"]))
story.append(P(f"Generated {datetime.date.today().isoformat()} from the results saved in docs/results/", BODY))

# 1
story.append(P("1. Summary and status", H1))
story.append(P("A terminal prototype that replays simulated drone frames into SQLite, derives visits and loitering alerts, "
               "answers searches by object and time, exposes a read-only LangChain tool, and has a separate path for "
               "captioning frames of a real clip with a pretrained model. All numbers below come from runs in the build sandbox."))
story.append(Spacer(1, 6))
story.append(table([
    ["Item", "Status", "Evidence"],
    ["Replay, repeatable ingest", "Verified", "Replay twice leaves 24 frames, 22 detections, 4 visits, 1 alert"],
    ["Search by object and time", "Verified", "ID and label search; start inclusive, end exclusive"],
    ["Visits and loitering alert", "Verified", "T-201: 2 visits, 9 sightings; P-101: no alert; P-102: 1 alert, 00:01:30, frame F0010"],
    ["LangChain tool, direct call", "Verified", "Tool object invoked directly; no chat model involved"],
    ["Caption storage", "Verified with a labelled stub", "A fake captioner (not a model) wrote and read back rows"],
    ["Chat model chooses and calls the tool", "PENDING - never run", "No model API key in the sandbox"],
    ["Real BLIP captions", "PENDING - never run", "Sandbox could not reach huggingface.co; no captions, so no error analysis"],
    ["Windows run", "Not tested", "Commands written for PowerShell, executed only on Linux"],
], [1.9 * inch, 1.5 * inch, 3.4 * inch]))

# 2
story.append(P("2. Feature spec", H1))
story.append(P("<b>Value:</b> automated monitoring that turns drone footage into a short, searchable record and raises an "
               "immediate alert when someone lingers where they should not."))
story += bullets([
    "Replay and search: frames with timestamp, location, altitude, description and object IDs are stored in SQLite; replays are repeatable; search by object (ID or label) and time.",
    "Events and alerts: sightings are grouped into visits; one loitering alert fires when an object stays in an alert zone for 30 seconds, with timestamp and supporting frame IDs.",
    "Explainable queries: a read-only tool retrieves visits and alerts; real-clip captions are stored separately with frame ID, clip time, source and model name.",
])

# 3
story.append(KeepTogether([P("3. Architecture", H1),
                           Image(str(ROOT / "docs" / "architecture.png"), width=6.8 * inch, height=6.8 * inch * 9 / 13.5)]))
story.append(P("The simulated path uses only the standard library. LangChain and the vision packages are imported "
               "inside the functions that need them, so <font face='Courier'>replay</font> runs without them (a test proves it). "
               "Visits and alerts are derived tables rebuilt on each replay; captions live in their own table that replay never touches."))
story.append(PageBreak())

# 4
story.append(P("4. Approach and assumptions", H1))
story += bullets([
    "SQLite in one file: no server, and primary keys on frame IDs make replays repeatable.",
    "A visit is an uninterrupted stay of one object in one place. A gap over 15 s (three missed frames at a 5 s cadence) or a change of place ends it. This 15 s value is my assumption.",
    "Loitering = a visit in an alert zone (main_gate only) lasting at least 30 s, fired once at the first frame that reaches 30 s. Reading 'after 30 seconds' as >= 30 is an interpretation.",
    "Frames are text descriptions with telemetry; object IDs are given, not detected. The date, coordinates and objects are fictional.",
    "The tool opens SQLite with mode=ro; a test shows a DELETE through it is refused.",
    "Model choice for captions: Salesforce/blip-image-captioning-base, because it is small enough for CPU and needs no paid key. This choice has not been validated on real footage.",
])

# 5
story.append(P("5. Results", H1))
story.append(P("5.1 Replay, visits and alert (actual CLI output)", H2))
story.append(code(demo_out))

story.append(P("5.2 Automated tests", H2))
story.append(P(f"pytest result: <b>{escape(passed_line)}</b>. Every test uses a temporary SQLite database. Test names:"))
story.append(code("\n".join(test_names)))
story.append(P("A mutation check (threshold temporarily set to 35 s) made 5 tests fail; they passed again after restoring 30 s."))

story.append(P("5.3 Direct LangChain tool lookup", H2))
story.append(P("<b>DIRECT TOOL CALL - no chat model was involved</b>; the arguments were chosen by the script, not by an AI. "
               "Values below were produced when this PDF was built."))
v = q1["visits"]
story.append(table([
    ["Question", "Arguments", "Result"],
    ["How many times did truck T-201 visit?", "object_filter='T-201'",
     f"visit_count={q1['visit_count']}, sighting_count={q1['sighting_count']}; visits {v[0]['start_ts']} ({v[0]['frame_ids'][0]}-{v[0]['frame_ids'][-1]}) "
     f"and {v[1]['start_ts']} ({v[1]['frame_ids'][0]}-{v[1]['frame_ids'][-1]}), both at {v[0]['location']}"],
    ["Was there a loitering alert at the main gate?", "location='main_gate'",
     f"alert_count={q2['alert_count']}: {q2['alerts'][0]['message']}, ts {q2['alerts'][0]['ts']}, supporting frames "
     f"{q2['alerts'][0]['frame_ids'][0]}-{q2['alerts'][0]['frame_ids'][-1]}"],
], [1.8 * inch, 1.4 * inch, 3.6 * inch]))

story.append(P("5.4 Replay benchmark", H2))
rows = [["Frames", "Median time (s)", "Range (s)", "Frames/s (median)", "Visits", "Alerts"]]
for r in bench["results"]:
    rows.append([f"{r['frames']:,}", f"{r['median_total_s']:.3f}", f"{r['min_total_s']:.3f}-{r['max_total_s']:.3f}",
                 f"{r['frames_per_s_median']:,.0f}", r["visits"], r["alerts"]])
story.append(table(rows, [0.9 * inch, 1.2 * inch, 1.2 * inch, 1.5 * inch, 0.8 * inch, 0.8 * inch]))
story.append(P(f"{bench['runs_per_size']} runs per size, fresh on-disk SQLite file each run; {escape(bench['platform'])}, Python {bench['python']}. "
               "<b>The timer includes</b> inserting every frame and detection (with commit), reading them back, running the visit and alert rules, "
               "and writing visits and alerts. <b>It excludes</b> generating the frames, creating the empty database, Python start-up and any vision or LLM work. "
               "The frames are simulated text, so this says nothing about real video throughput, and other machines will differ."))

story.append(P("5.5 Vision: what ran and what blocked it", H2))
story.append(P("The real command was run on a synthetic 4-second test clip generated by the project (no third-party material). "
               "Frame sampling worked. Loading the model failed because the sandbox could not resolve huggingface.co. "
               "No real caption exists, so there is no caption-error analysis and no clip credit to report yet."))
story.append(code(vision_out))
story.append(P("The storage path was checked separately with a stub captioner named STUB-not-a-model (fixed text, not a vision model): "
               "four rows were stored with frame ID, clip time, source, model name and credit, read back in time order, "
               "not duplicated on rerun, and not affected by replay."))

# 6
story.append(P("6. Limitations and what could be better", H1))
story += bullets([
    "The model-driven LangChain path and real BLIP captions are unverified. After running locally, record wrong or vague captions here.",
    "Detection and tracking are simulated; object IDs are supplied. The generated data shows one visible object at a time and a single alert zone.",
    "Captions are not yet linked to the simulated frames; they are queried by clip time only.",
    "Next steps with more time: a one-sentence video summary, follow-up questions with conversation memory, a stronger VLM, real tracking.",
])

# 7
story.append(P("7. How Claude assisted", H1))
story.append(P("The project was built interactively with Claude (Anthropic) in the claude.ai chat using its code-execution sandbox; it was not Claude Code. "
               "The requester set the milestones, acceptance numbers and constraints. Claude wrote the code, tests, diagram and documents, ran them, "
               "and reported failures honestly (for example that the model could not be downloaded). Claude proposed the assumptions in section 4. "
               "[YOUR NOTES: what you reviewed, changed or learned.]"))

# 8
story.append(P("8. Demo video and clip credit", H1))
story.append(P("<b>[VOICEOVER VIDEO LINK: https://drive.google.com/file/d/1dVAwSNna21tY9ZNVmtlhGkHPzWeyw6Zo/view?usp=sharing]</b>"))
story.append(P("<b>[CLIP CREDIT: ADD HERE after you caption a clip]</b>"))

doc = SimpleDocTemplate(str(ROOT / "docs" / "report.pdf"), pagesize=letter, leftMargin=0.8 * inch,
                        rightMargin=0.8 * inch, topMargin=0.8 * inch, bottomMargin=0.8 * inch,
                        title="Drone Security Analyst - Prototype Report")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("wrote docs/report.pdf")
