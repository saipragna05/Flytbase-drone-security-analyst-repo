"""Draw docs/architecture.png and docs/architecture.svg.  Needs matplotlib.
Usage: python scripts/make_architecture_diagram.py"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

CODE, STORE, PENDING = "#dbeafe", "#fef3c7", "#fee2e2"
fig, ax = plt.subplots(figsize=(13.5, 9))
ax.set_xlim(0, 13.5)
ax.set_ylim(0, 9)
ax.axis("off")


def box(x, y, w, h, text, fill, dashed=False, size=9.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.12",
                                fc=fill, ec="#374151", lw=1.4, ls="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, linespacing=1.35)


def arrow(p, q, label=None, dashed=False, dy=0.14, dx=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14, lw=1.4,
                                 color="#111827", ls="--" if dashed else "-"))
    if label:
        ax.text((p[0] + q[0]) / 2 + dx, (p[1] + q[1]) / 2 + dy, label, ha="center", fontsize=8, color="#374151")


def lane(y, title):
    ax.text(0.3, y, title, fontsize=11, fontweight="bold", color="#1f2937")


W, H = 2.3, 1.15
# Lane 1: simulated path
lane(8.7, "1. Simulated feed -> events and alerts (standard library only)")
y1 = 7.2
box(0.3, y1, W, H, "scenario.py\nsimulated frames\n+ telemetry", CODE)
box(2.95, y1, W, H, "replay.py\nINSERT OR IGNORE\n(repeatable)", CODE)
box(5.6, y1, W, H, "SQLite\nframes, detections", STORE)
box(8.25, y1, W, H, "events.py\nvisit + loitering\nrules (30 s)", CODE)
box(10.9, y1, W, H, "SQLite\nvisits, alerts\n(rebuilt each replay)", STORE)
for x in (0.3, 2.95, 5.6, 8.25):
    arrow((x + W, y1 + H / 2), (x + W + 0.35, y1 + H / 2))

# Lane 2: read side
lane(6.35, "2. Read-only questions")
y2 = 4.75
box(10.9, y2, W, H, "queries.py\nSELECT only", CODE)
box(8.25, y2, W, H, "tools.py\nLangChain tool\n(read-only connection)", CODE)
box(5.6, y2, W, H, "Chat model (optional)\nchooses + calls tool\nNOT YET VERIFIED", PENDING, dashed=True)
box(10.9, 3.05, W, H, "cli.py commands\nframes / visits /\nalerts / ask", CODE)
arrow((12.05, y2 + H), (12.05, y1), "reads")
arrow((8.25 + W, y2 + H / 2), (10.9, y2 + H / 2), "calls")
arrow((5.6 + W, y2 + H / 2), (8.25, y2 + H / 2), "pending", dashed=True)
arrow((12.05, y2), (12.05, 3.05 + H))
ax.text(8.25, 4.4, "direct tool call: verified", fontsize=8.5, color="#065f46", ha="left")

# Lane 3: vision path
lane(2.55, "3. Real clip -> captions (optional packages: OpenCV, transformers, torch)")
y3 = 0.9
box(0.3, y3, W, H, "Clip you are\nallowed to use\n(+ credit text)", CODE)
box(2.95, y3, W, H, "vision.py\nOpenCV samples\n3-5 frames", CODE)
box(5.6, y3, W, H, "BLIP captioner\n(CPU)\nNOT YET RUN", PENDING, dashed=True)
box(8.25, y3, W, H, "SQLite\nclip_captions\n(separate table)", STORE)
box(10.9, y3, W, H, "vision --show\ntime-ordered\ncaptions", CODE)
for x in (0.3, 2.95, 5.6, 8.25):
    arrow((x + W, y3 + H / 2), (x + W + 0.35, y3 + H / 2), dashed=(x == 2.95))

ax.text(8.25, 0.55, "storage verified with a labelled stub captioner", fontsize=8.5, color="#065f46", ha="left")

# Legend
ax.add_patch(FancyBboxPatch((0.3, 3.3), 0.35, 0.22, boxstyle="round,pad=0.02", fc=CODE, ec="#374151"))
ax.text(0.8, 3.33, "code", fontsize=8.5)
ax.add_patch(FancyBboxPatch((1.5, 3.3), 0.35, 0.22, boxstyle="round,pad=0.02", fc=STORE, ec="#374151"))
ax.text(2.0, 3.33, "stored data", fontsize=8.5)
ax.add_patch(FancyBboxPatch((3.3, 3.3), 0.35, 0.22, boxstyle="round,pad=0.02", fc=PENDING, ec="#374151", ls="--"))
ax.text(3.8, 3.33, "dashed = not yet verified in the build sandbox", fontsize=8.5)

plt.tight_layout()
fig.savefig("docs/architecture.png", dpi=150)
fig.savefig("docs/architecture.svg")
print("wrote docs/architecture.png and docs/architecture.svg")
