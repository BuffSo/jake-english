"""scripts/check_scene_twist.py: the made-up inputs and the flag it prints beside the real model's output (spec
scene-twist 5). The twists themselves are read by hand; the flag only points at lines to read first."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "check_scene_twist", Path(__file__).resolve().parent.parent / "scripts" / "check_scene_twist.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)


def test_typed_mixes_every_kind():
    kinds = {k for _, _, k in cs.TYPED}
    assert kinds == {"twist", "none"}
    texts = " ".join(t for _, t, _ in cs.TYPED)
    assert "문제 없이" in texts and "면접" in texts and "인사" in texts


def test_place_fact_flag():
    assert cs.flag_place_fact("Line 2 is closed for construction today.")
    assert cs.flag_place_fact("그 가게는 오늘 쉬는 날이에요")
    assert not cs.flag_place_fact("Sorry, seven is fully booked.")


def test_cost_prices_every_writer_model():
    # JE_CLAUDE_WRITER=opus must not crash the cost line after the paid calls are done
    usage = [("claude-opus-5-5", 1_000_000, 1_000_000), ("claude-sonnet-5-5", 1_000_000, 0), ("claude-haiku-5-5", 0, 1_000_000)]
    assert cs.cost_of(usage) == 24.0 + 2.0 + 0.5
