"""Free talk history (docs/superpowers/specs/2026-12-22-talk-history-design.md)."""
import asyncio
import logging
import shutil

import pytest

from fakes import noted, talk_example
from je_server.engine import Engine, NotFound
from je_server.models import Attempt, Fix, Hint, Said, Saved, ScriptLine
from je_server.review import sentence_key
from je_server.talk_history import (NAME_INPUT_MAX, BadName, TalkHistory, archive_of, clean_name, listed, mine,
                                    name_input, row, saved_on, sound_keys, typed_name)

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


# --- the past talks list and its names (spec talk-history 2, 3) --------------------------------------------------


def keep(engine, rp_id, created, said="I went hiking.", **more):
    rp = a_talk(line(0, "ryan", "reply", "How was your weekend?"), line(1, "user", "turn", said),
                id=rp_id, created=created, **more)
    engine.store.save(rp)
    return rp


def two_talks(engine):
    """The newer and the older spoken talk, beside records that are not on the list."""
    older = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    newer = keep(engine, "00000000000b", "2026-12-21T10:00:00", said="I cooked dinner.")
    asked = a_talk(line(0, "ryan", "reply", "How was your weekend?"), id="00000000000c")
    engine.store.save(asked)
    keep(engine, "00000000000d", "2026-12-22T10:00:00", kind="roleplay")
    keep(engine, "00000000000e", "2026-12-22T10:00:00", kept=True)
    return newer, older


async def settle(h):
    while h.naming:
        await asyncio.sleep(0)


async def test_rows_name_each_unnamed_talk_once(engine, talks, fake_claude):
    newer, older = two_talks(engine)
    h = TalkHistory(engine, talks)
    first = await h.rows()
    assert [r["id"] for r in first] == [newer.id, older.id]  # the latest started first
    assert all(r["title"] == "주말 이야기" for r in first)
    await h.rows()
    assert len(fake_claude.name_calls) == 2  # a named talk is not asked again
    assert sorted(fake_claude.name_calls) == sorted([name_input(newer), name_input(older)])
    assert engine.store.load(newer.id).name == "주말 이야기"


async def test_rows_count_recordings_and_saved_sentences(engine, talks):
    rp = keep(engine, "00000000000a", "2026-12-20T10:00:00", name="등산 이야기")
    rec = engine.store.rec_path(rp.id, 1, 1).parent
    for file in ("1-1.m4a", "1-1.play.m4a"):
        (rec / file).write_bytes(b"x")
    await engine.set_saved(rp.id, 1, True)
    assert await TalkHistory(engine, talks).rows() == [row(rp, recordings=1, saved=1)]


async def test_rows_come_without_claude(engine, talks, fake_claude):
    two_talks(engine)
    fake_claude.fail_next = True  # one naming fails, the other is made
    h = TalkHistory(engine, talks)
    rows = await h.rows()
    assert sorted(r["title"] is None for r in rows) == [False, True]
    assert all(r["title"] is not None for r in await h.rows())  # the next look asks again
    assert len(fake_claude.name_calls) == 3


async def test_an_answer_that_is_no_name_is_not_kept(engine, talks, fake_claude):
    rp = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    fake_claude.name_answer = None
    assert [r["title"] for r in await TalkHistory(engine, talks).rows()] == [None]
    assert engine.store.load(rp.id).name is None


async def test_slow_names_come_back_later_once(engine, talks, fake_claude, monkeypatch):
    two_talks(engine)
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    assert all(r["title"] is None for r in await h.rows())
    assert all(r["title"] is None for r in await h.rows())  # opened again while they are being made
    fake_claude.name_gate.set()
    await settle(h)
    assert all(r["title"] == "주말 이야기" for r in await h.rows())
    assert len(fake_claude.name_calls) == 2  # once per talk


async def test_a_late_name_leaves_one_given_meanwhile_and_a_gone_talk(engine, talks, fake_claude, monkeypatch):
    newer, older = two_talks(engine)
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    await h.rows()
    engine.store.save(newer.model_copy(update={"name": "내가 지은 이름"}))
    shutil.rmtree(engine.store.roleplays / older.id)
    tasks = list(h.naming.values())
    fake_claude.name_gate.set()
    assert await asyncio.gather(*tasks) == [None, None]  # neither raises
    assert engine.store.load(newer.id).name == "내가 지은 이름"
    assert not (engine.store.roleplays / older.id / "roleplay.json").exists()


async def test_four_names_are_made_at_once(engine, talks, fake_claude, monkeypatch):
    for i in range(6):
        keep(engine, f"00000000000{i}", f"2026-12-2{i}T10:00:00")
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    await h.rows()
    assert len(fake_claude.name_calls) == 4 == TalkHistory.NAME_AT_ONCE
    fake_claude.name_gate.set()
    await settle(h)
    assert len(fake_claude.name_calls) == 6


async def test_name_input_and_name_are_not_logged(engine, talks, fake_claude, caplog):
    two_talks(engine)
    caplog.set_level(logging.DEBUG)
    fake_claude.fail_next = True
    h = TalkHistory(engine, talks)
    await h.rows()
    await h.rows()
    assert "talk name failed" in caplog.text
    for text in ("hiking", "cooked dinner", "How was your weekend", "주말 이야기"):
        assert text not in caplog.text


def test_talks_route_needs_token_and_lists(client, engine):
    assert client.get("/talks", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/talks").json() == {"items": []}
    rp = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    assert client.get("/talks").json() == {"items": [
        {"id": rp.id, "title": "주말 이야기", "first": "I went hiking.", "created": rp.created, "turns": 1,
         "recordings": 0, "saved": 0}]}


# --- renaming (spec talk-history 4) ------------------------------------------------------------------------------


def test_rename_keeps_the_name_and_ryan_does_not_rename(client, engine, fake_claude):
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    r = client.post(f"/talks/{talk.id}/title", json={"title": "  써 둔 글 연습 "})
    assert r.status_code == 200 and r.json() == {"title": "써 둔 글 연습"}
    assert engine.store.load(talk.id).name == "써 둔 글 연습"
    assert client.get("/talks").json()["items"][0]["title"] == "써 둔 글 연습"
    assert fake_claude.name_calls == []
    # what I typed is only trimmed, unlike Claude's answer
    assert client.post(f"/talks/{talk.id}/title", json={"title": "「안녕」."}).json() == {"title": "「안녕」."}


def test_rename_checks_token_length_and_kind(client, engine):
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00", name="등산 이야기")
    roleplay = keep(engine, "00000000000d", "2026-12-20T10:00:00", kind="roleplay")
    kept = keep(engine, "00000000000e", "2026-12-20T10:00:00", kept=True)

    def rename(rp_id, title, **more):
        return client.post(f"/talks/{rp_id}/title", json={"title": title}, **more)

    assert rename(talk.id, "이름", headers={"Authorization": "Bearer wrong"}).status_code == 401
    for title in (" ", "가" * 31, "가" * 101):
        r = rename(talk.id, title)
        assert r.status_code == 422 and r.json()["code"] == "bad_request"
    assert client.post(f"/talks/{talk.id}/title", json={}).status_code == 422
    assert engine.store.load(talk.id).name == "등산 이야기"
    for rp_id in (roleplay.id, kept.id, "ffffffffffff"):
        assert rename(rp_id, "이름").status_code == 404
    assert engine.store.load(roleplay.id).name is None and engine.store.load(kept.id).name is None
    assert rename("xyz", "이름").status_code == 422


async def test_a_name_still_being_made_does_not_replace_a_typed_one(engine, talks, fake_claude, monkeypatch):
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    await h.rows()
    pending = list(h.naming.values())
    assert await h.rename(talk.id, "내가 지은 이름") == "내가 지은 이름"
    fake_claude.name_gate.set()
    await asyncio.gather(*pending)
    assert engine.store.load(talk.id).name == "내가 지은 이름"
    with pytest.raises(BadName):
        await h.rename(talk.id, " ")
    with pytest.raises(NotFound):
        await h.rename("ffffffffffff", "이름")


def a_try(n=1, audio=()) -> Attempt:
    return Attempt(n=n, mode="practice", heard="", followed=True, issues=[], say_ko="", audio=list(audio),
                   timings={})
