import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from drone_analyst import queries, vision_store
from drone_analyst.replay import run_replay
from drone_analyst.scenario import build_demo_frames

ROOT = Path(__file__).resolve().parent.parent
STUB_MODEL = "STUB-not-a-model"


def _make_clip(path):
    pytest.importorskip("cv2")
    pytest.importorskip("PIL")
    spec = importlib.util.spec_from_file_location("make_clip", ROOT / "scripts" / "make_synthetic_clip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.make_clip(path)


def stub_captioner(image):
    """NOT a vision model. Returns fixed text so storage can be tested."""
    return f"STUB caption for image {image.size}"


def test_stub_captions_are_stored_and_read_back_in_time_order(conn, tmp_path):
    from drone_analyst import vision
    clip = _make_clip(tmp_path / "clip.mp4")
    saved = vision.run_vision(conn, clip, "test credit", n=4, model_name=STUB_MODEL,
                              captioner=stub_captioner, log=lambda *_: None)
    assert len(saved) == 4

    rows = vision_store.list_captions(conn)
    times = [r["clip_time_s"] for r in rows]
    assert times == sorted(times) == [0.5, 1.5, 2.5, 3.5]
    assert all(r["model_name"] == STUB_MODEL and r["credit"] == "test credit" for r in rows)
    assert rows[0]["frame_id"] == "clip-f00005" and rows[0]["source"] == "clip.mp4"


def test_rerunning_captioning_does_not_duplicate_rows(conn, tmp_path):
    from drone_analyst import vision
    clip = _make_clip(tmp_path / "clip.mp4")
    for _ in range(2):
        vision.run_vision(conn, clip, "c", n=3, model_name=STUB_MODEL,
                          captioner=stub_captioner, log=lambda *_: None)
    assert len(vision_store.list_captions(conn)) == 3


def test_list_captions_orders_by_clip_time_not_insert_order(conn):
    vision_store.ensure_schema(conn)
    for t in (3.0, 1.0, 2.0):
        vision_store.save_caption(conn, f"a-{t}", STUB_MODEL, "a.mp4", int(t), t, "x", "c")
    assert [r["clip_time_s"] for r in vision_store.list_captions(conn)] == [1.0, 2.0, 3.0]


def test_captions_are_separate_from_simulated_data(conn):
    vision_store.ensure_schema(conn)
    vision_store.save_caption(conn, "a-1", STUB_MODEL, "a.mp4", 1, 0.1, "x", "c")
    run_replay(conn, build_demo_frames())                  # rebuilds visits/alerts
    run_replay(conn, build_demo_frames())
    assert len(vision_store.list_captions(conn)) == 1      # untouched by replay
    assert queries.table_counts(conn)["frames"] == 24      # captions did not leak in


def test_replay_and_search_work_without_any_vision_or_langchain_packages(tmp_path):
    """Run replay in a fresh Python where those packages cannot be imported."""
    code = (
        "import sys\n"
        "for m in ('cv2','PIL','torch','transformers','huggingface_hub','langchain','langchain_core','langchain_anthropic'):\n"
        "    sys.modules[m] = None\n"
        "from drone_analyst.cli import main\n"
        f"main(['--db', r'{tmp_path / 'x.db'}', 'replay'])\n"
        f"main(['--db', r'{tmp_path / 'x.db'}', 'alerts'])\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "ALR-P-102-F0010" in out.stdout
