import pytest

from drone_analyst import db
from drone_analyst.replay import run_replay
from drone_analyst.scenario import build_demo_frames


@pytest.fixture
def conn(tmp_path):
    """A brand-new temporary SQLite database for each test."""
    c = db.connect(tmp_path / "test.db")
    yield c
    c.close()


@pytest.fixture
def replayed(conn):
    """A temporary database that has already had the demo replay applied once."""
    run_replay(conn, build_demo_frames())
    return conn
