"""All the tunable numbers live here so the rules are easy to find and change."""

from pathlib import Path

# Where the SQLite database file is stored.
DB_PATH = Path("data/drone.db")

# The simulated drone takes one frame every 5 seconds while it is on patrol.
FRAME_INTERVAL_S = 5

# If we do not see an object for longer than this, its "visit" is over.
# 15 s = three missed frames. A later sighting then counts as a NEW visit.
VISIT_GAP_S = 15

# Loitering rule: an object staying in an alert zone this long triggers an alert.
LOITER_THRESHOLD_S = 30

# Zones where staying around is suspicious. The garage is NOT one of them.
ALERT_ZONES = {"main_gate"}
