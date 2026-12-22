"""Free talk history (docs/superpowers/specs/2026-12-22-talk-history-design.md)."""
import pytest

from fakes import noted, talk_example
from je_server.engine import Engine
from je_server.models import Attempt, Fix, Hint, Said, Saved, ScriptLine
from je_server.review import sentence_key
from je_server.talk_history import (NAME_INPUT_MAX, archive_of, clean_name, listed, mine, name_input, row, saved_on,
                                    sound_keys, typed_name)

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


# --- list rows, kept records and sound keys (spec talk-history 2, 3, 7, 8) ---------------------------------------


def line(idx, speaker, kind, text, **more) -> ScriptLine:
    return ScriptLine(idx=idx, speaker=speaker, kind=kind, text=text, **more)


def a_talk(*lines, **more):
    return talk_example().model_copy(update={"lines": list(lines), "attempts": {}, **more})


def saved(rp, idx, text, at="2026-12-22T10:00:00") -> Saved:
    return Saved(key=sentence_key(text), rp_id=rp.id, idx=idx, at=at)


def test_only_spoken_talks_are_listed():
    talk = talk_example()
    assert listed(talk)
    assert not listed(talk.model_copy(update={"lines": talk.lines[:1]}))  # only the first question
    assert not listed(talk.model_copy(update={"kept": True}))
    assert not listed(talk.model_copy(update={"kind": "roleplay"}))
    only_dropped = [l.model_copy(update={"dropped": l.kind in ("turn", "ask")}) for l in talk.lines]
    assert not listed(talk.model_copy(update={"lines": only_dropped}))


def test_my_turns_are_english_and_korean_ones_not_said_again():
    talk = a_talk(line(0, "ryan", "reply", "How was your day?"),
                  line(1, "user", "turn", "It was good.", dropped=True),
                  line(2, "user", "ask", "What does this mean?"),
                  line(3, "user", "say", "I had a long day."),
                  line(4, "user", "turn", "I walked home."),
                  line(5, "user", "fix", "I walked back home."))
    assert [l.idx for l in mine(talk)] == [2, 4]


def test_row_counts_my_turns_and_gives_the_first_one():
    talk = talk_example()
    assert row(talk, recordings=3, saved=1) == {
        "id": talk.id, "title": None, "first": mine(talk)[0].text, "created": talk.created,
        "turns": len(mine(talk)), "recordings": 3, "saved": 1}
    assert row(talk.model_copy(update={"name": "주말 등산 이야기"}), 0, 0)["title"] == "주말 등산 이야기"


def test_name_input_labels_the_speakers_and_leaves_out_what_was_not_talked():
    talk = a_talk(line(0, "ryan", "reply", "How was your day?"),
                  line(1, "user", "turn", "Say it again.", dropped=True),
                  line(2, "ryan", "reply", "Sure.", dropped=True),
                  line(3, "user", "turn", "It was good."),
                  line(4, "ryan", "help", "You can say it like this."),
                  line(5, "user", "fix", "It went well."))
    assert name_input(talk) == "Ryan: How was your day?\nMe: It was good."


def test_name_input_is_cut_at_4000():
    long = a_talk(*(line(i, "user", "turn", f"{i:02d} " + "a" * 297) for i in range(20)))
    cut = name_input(long)
    assert NAME_INPUT_MAX == 4000 and len(cut) == 4000
    assert cut.startswith("Me: 00 ")  # from the front


def test_clean_name():
    assert clean_name("  「주말 등산 이야기」. ") == "주말 등산 이야기"
    assert clean_name('“주말 등산 이야기.”') == "주말 등산 이야기"
    assert clean_name("“주말 이야기”.") == "주말 이야기"
    assert clean_name("'Mr. Kim 만난 이야기'") == "Mr. Kim 만난 이야기"
    assert clean_name("주말\n이야기") == "주말 이야기" and clean_name(" 주말  \t 이야기. ") == "주말 이야기"
    assert clean_name("   ") is None and clean_name("「」.") is None
    assert clean_name("가" * 31) is None and clean_name("가" * 30) == "가" * 30


def test_clean_name_keeps_quotes_that_belong_to_the_name():
    for name in ("「안녕」 인사 연습", "인사말 \"hello\"", "「안녕」과 「잘 가」"):
        assert clean_name(name) == name


def test_typed_name_is_only_trimmed():
    assert typed_name("  「안녕」 인사 연습. ") == "「안녕」 인사 연습."
    assert typed_name("「주말 이야기」") == "「주말 이야기」"
    assert typed_name("   ") is None and typed_name("가" * 31) is None
    assert typed_name(" " + "가" * 30 + " ") == "가" * 30


def test_saved_on_takes_its_own_line_else_the_first_with_the_sentence():
    talk = a_talk(line(0, "ryan", "reply", "Nice to hear."),
                  line(1, "user", "turn", "I like tea."),
                  line(2, "ryan", "reply", "Nice to hear."))
    own = saved(talk, 2, "Nice to hear.")
    moved = saved(talk, 9, "I like tea.")
    gone = saved(talk, 0, "Not in this talk.")
    elsewhere = saved(talk, 1, "I like tea.").model_copy(update={"rp_id": "ffffffffffff"})
    assert [(s, l.idx) for s, l in saved_on(talk, [own, moved, gone, elsewhere])] == [(own, 2), (moved, 1)]


def test_archive_keeps_the_saved_lines_only():
    note = noted("I walked home.")
    talk = a_talk(
        line(0, "ryan", "reply", "How was your day?"),
        line(1, "user", "turn", "I walk home."),
        line(2, "ryan", "reply", "Good.", audio="d" * 64, hint=Hint(meaning_ko="어땠어요?", starters=["It was …"],
                                                                    full="It was fine.")),
        line(3, "user", "say", "I had a long day.", three=note, audio="a" * 64, ko="긴 하루였어요.",
             ko_audio="b" * 64, parts=[Said(text="I had a long day.", audio="a" * 64)], chunk="a long day",
             heard_upto=1),
        line(4, "user", "fix", "I walked home.", audio="c" * 64, fix=Fix(of=1, said="I walk home.", why_ko="과거예요."),
             given="I walked home.", given_by="ryan", dropped=True),
        name="주말 등산 이야기", attempts={3: [a_try()]}, pos=4)
    first = saved(talk, 3, "I had a long day.", at="2026-12-20T09:00:00")
    second = saved(talk, 4, "I walked home.", at="2026-12-21T09:00:00")
    new_id = "0123456789ab"

    kept, moved = archive_of(talk, saved_on(talk, [first, second]), new_id)

    assert (kept.id, kept.created, kept.situation, kept.frame) == (new_id, talk.created, talk.situation, talk.frame)
    assert kept.kind == "talk" and kept.kept and kept.name == talk.name and kept.attempts == {} and kept.pos == 0
    assert [l.idx for l in kept.lines] == [0, 1]
    carried = ("speaker", "text", "kind", "three", "audio", "ko", "ko_audio", "parts", "chunk")
    for new, old in zip(kept.lines, talk.lines[3:]):
        assert all(getattr(new, f) == getattr(old, f) for f in carried)
        assert new.fix is None and new.hint is None and new.heard_upto is None
        assert new.given is None and new.given_by == "sohee" and not new.dropped
    assert [(s.rp_id, s.idx, s.key, s.at) for s in moved] == [(new_id, 0, first.key, first.at),
                                                              (new_id, 1, second.key, second.at)]


def test_sound_keys_cover_lines_parts_ko_hint_fix_and_tries():
    k = [f"{i:x}" * 64 for i in range(1, 8)]
    talk = a_talk(
        line(0, "ryan", "reply", "Good.", audio=k[0], parts=[Said(text="Good.", audio=k[1])], ko_audio=k[2],
             hint=Hint(meaning_ko="어땠어요?", starters=["It was …"], full="It was fine.", audio=k[3])),
        line(1, "user", "fix", "I walked home.", audio="../secret",
             fix=Fix(of=0, said="I walk home.", why_ko="과거예요.", why_audio=k[4])),
        line(2, "user", "turn", "No sound here.", audio=k[0] + "\n", ko_audio="A" * 64),
        attempts={2: [a_try(audio=[k[5], "x"]), a_try(n=2, audio=[k[6]])]})
    assert sound_keys(talk) == set(k)


def test_rec_count_skips_play_copies(engine):
    rp_id = "0123456789ab"
    rec = engine.store.rec_path(rp_id, 1, 1).parent
    for name in ("1-1.m4a", "1-2.m4a", "1-1.play.m4a", "notes.txt"):
        (rec / name).write_bytes(b"x")
    assert engine.store.rec_count(rp_id) == 2
    assert engine.store.rec_count("ba9876543210") == 0
    assert not (engine.store.roleplays / "ba9876543210").exists()  # counting creates no folder


def a_try(n=1, audio=()) -> Attempt:
    return Attempt(n=n, mode="practice", heard="", followed=True, issues=[], say_ko="", audio=list(audio),
                   timings={})
