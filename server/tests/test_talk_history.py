"""Free talk history (docs/superpowers/specs/2026-12-22-talk-history-design.md)."""
import pytest

from fakes import talk_example
from je_server.engine import Engine

pytestmark = pytest.mark.anyio


def test_name_and_kept_are_left_out_when_empty():
    raw = talk_example().model_dump(mode="json")
    assert "name" not in raw and "kept" not in raw
    named = talk_example().model_copy(update={"name": "주말 등산 이야기", "kept": True}).model_dump(mode="json")
    assert named["name"] == "주말 등산 이야기" and named["kept"] is True


async def test_a_kept_record_sends_no_lines_around(engine, fake_claude):
    rp = talk_example().model_copy(update={"id": "0123456789ab", "kept": True})
    engine.store.save(rp)
    await engine.ko(rp.id, 1)
    call = fake_claude.interpret_calls[-1]
    assert call["before"] is None and call["after"] is None
    assert Engine.context(rp, 1) == f"장소: {rp.frame.place_ko}. "


async def test_a_missed_try_on_a_kept_record_sends_no_history(engine, fake_claude, fake_whisper, speech_bytes):
    rp = talk_example().model_copy(update={"id": "0123456789ab", "kept": True})
    engine.store.save(rp)
    fake_whisper.text = "What does this mean?"
    [_ async for _ in engine.attempt(rp.id, 5, speech_bytes, "practice")]
    assert fake_claude.aside_calls[-1]["history"] == []
