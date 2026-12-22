"""Free talk history (docs/superpowers/specs/2026-12-22-talk-history-design.md)."""
import asyncio
import logging
import shutil

import pytest

from fakes import noted, talk_example
from je_server.engine import Engine, NotFound
from je_server.models import Attempt, Fix, Hint, Said, Saved, ScriptLine
from je_server.phrases import SOHEE_PHRASES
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


# --- deleting a talk, keeping its saved sentences, and its sounds (spec talk-history 6, 7, 8) ---------------------


def recordings(engine, rp_id, *names):
    rec = engine.store.rec_path(rp_id, 1, 1).parent
    for name in names:
        (rec / name).write_bytes(b"x")


def stress_file(engine, rp_id):
    d = engine.store.root / "stress" / rp_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "1-1.json").write_text("{}")
    return d


async def test_delete_removes_the_talk_everywhere(engine, talks, caplog):
    store, root = engine.store, engine.store.root
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00", said="I went hiking.")
    other = keep(engine, "00000000000b", "2026-12-21T10:00:00")
    recordings(engine, talk.id, "1-1.m4a", "1-2.m4a", "1-1.play.m4a")
    recordings(engine, other.id, "1-1.m4a")
    stress_file(engine, talk.id)
    other_stress = stress_file(engine, other.id)
    (store.tmp_dir / f"{talk.id}-1-1.wav").write_bytes(b"x")
    (store.tmp_dir / f"{other.id}-1-1.wav").write_bytes(b"x")
    caplog.set_level(logging.DEBUG)

    out = await TalkHistory(engine, talks).delete(talk.id)

    assert out == {"recordings": 2, "moved": 0}
    assert not (root / "roleplays" / talk.id).exists() and not (root / "stress" / talk.id).exists()
    assert list(store.tmp_dir.glob(f"{talk.id}-*")) == [] and (store.tmp_dir / f"{other.id}-1-1.wav").exists()
    assert store.load(other.id).id == other.id and store.rec_count(other.id) == 1 and other_stress.exists()
    assert f"talk deleted {talk.id} recordings=2 moved=0 sounds=" in caplog.text
    assert "hiking" not in caplog.text and str(root) not in caplog.text
    with pytest.raises(NotFound):  # gone: a second delete finds nothing
        await TalkHistory(engine, talks).delete(talk.id)


async def test_delete_refuses_what_is_not_a_listed_free_talk(engine, talks):
    roleplay = keep(engine, "00000000000d", "2026-12-20T10:00:00", kind="roleplay")
    kept = keep(engine, "00000000000e", "2026-12-20T10:00:00", kept=True)
    h = TalkHistory(engine, talks)
    for rp_id in (roleplay.id, kept.id, "ffffffffffff"):
        with pytest.raises(NotFound):
            await h.delete(rp_id)
    assert engine.store.load(roleplay.id) == roleplay and engine.store.load(kept.id) == kept


def said_and_fixed_talk(engine):
    """A talk with Ryan's 「말해 볼 문장」 and a corrected sentence, both to be saved."""
    talk = a_talk(line(0, "ryan", "reply", "How was your weekend?", audio="1" * 64),
                  line(1, "user", "turn", "I go hiking."),
                  line(2, "ryan", "reply", "Nice. Where did you go?", audio="2" * 64),
                  line(3, "user", "say", "I went to a mountain.", audio="3" * 64, three=noted("I went to a mountain.")),
                  line(4, "user", "fix", "I went hiking.", audio="4" * 64, three=noted("I went hiking."),
                       fix=Fix(of=1, said="I go hiking.", why_ko="지난 일이에요.", why_audio="5" * 64)),
                  id="00000000000a", created="2026-12-20T10:00:00", name="주말 등산")
    engine.store.save(talk)
    return talk


async def test_saved_sentences_still_work_after_delete(engine, talks, client):
    talk = said_and_fixed_talk(engine)
    await engine.set_saved(talk.id, 3, True)
    await engine.set_saved(talk.id, 4, True)
    h = TalkHistory(engine, talks)

    out = await h.delete(talk.id)

    assert out["moved"] == 2
    items = engine.saved()
    assert [i["title_ko"] for i in items] == ["자유 대화", "자유 대화"] and all(i["rp_id"] != talk.id for i in items)
    assert sorted(i["text"] for i in items) == ["I went hiking.", "I went to a mountain."]
    archive = engine.store.load(items[0]["rp_id"])
    assert archive.kept and archive.kind == "talk" and archive.name == "주말 등산"
    assert {i["rp_id"] for i in items} == {archive.id}
    for item in items:
        assert (await engine.line(archive.id, item["idx"])).text == item["text"]
    # the kept record is on none of the lists, and it cannot be copied or deleted
    assert all(r["id"] != archive.id for r in await h.rows())
    assert engine.past() == [] and engine.resume() is None and engine.store.recent_situations() == []
    assert client.post(f"/roleplays/{archive.id}/copy").status_code == 404
    assert client.delete(f"/talks/{archive.id}").status_code == 404
    assert engine.store.load(archive.id).id == archive.id


async def test_saved_sentences_of_other_records_are_left_as_they_were(engine, talks):
    talk = said_and_fixed_talk(engine)
    other = keep(engine, "00000000000b", "2026-12-21T10:00:00", said="I cooked dinner.")
    await engine.set_saved(other.id, 1, True)
    await engine.set_saved(talk.id, 3, True)
    before = engine.store.load_saved()[0]
    await TalkHistory(engine, talks).delete(talk.id)
    after = engine.store.load_saved()
    assert after[0] == before and after[1].rp_id != talk.id and after[1].idx == 0


async def test_shared_and_fixed_sounds_stay(engine, talks, fake_voice):
    from je_server.phrases import TALK_OPENERS, TALK_PHRASES

    def ryan(text):
        return fake_voice.key("ryan", "english", text)

    opener = TALK_OPENERS[0]
    fixed_phrase = next(iter(TALK_PHRASES.values()))
    own = {name: f"{i:x}" * 64 for i, name in enumerate(("reply", "ko", "hint", "why", "try"), start=1)}
    shared = "f" * 64  # a say sound a kept record also points at
    by_roleplay = "e" * 64  # and one a roleplay does
    talk = a_talk(
        line(0, "ryan", "reply", opener, audio=ryan(opener)),
        line(1, "user", "turn", "I go hiking."),
        line(2, "ryan", "reply", "Where?", audio=own["reply"], ko_audio=own["ko"],
             hint=Hint(meaning_ko="어디요?", starters=["Only here …", "Shared start …"], full=fixed_phrase,
                       audio=own["hint"])),
        line(3, "user", "say", "I went up.", audio=shared, parts=[Said(text="I went up.", audio=by_roleplay)]),
        line(4, "user", "fix", "I went hiking.", audio="nokey",
             fix=Fix(of=1, said="I go hiking.", why_ko="지난 일이에요.", why_audio=own["why"])),
        id="00000000000a", attempts={1: [a_try(audio=[own["try"]])]})
    engine.store.save(talk)
    other_hint = Hint(meaning_ko="어디요?", starters=["Shared start …"], full="Somewhere.")
    keep(engine, "00000000000e", "2026-12-20T10:00:00", kept=True)
    archive = engine.store.load("00000000000e")
    archive.lines[0] = archive.lines[0].model_copy(update={"audio": shared, "hint": other_hint})
    engine.store.save(archive)
    roleplay = keep(engine, "00000000000d", "2026-12-20T10:00:00", kind="roleplay")
    roleplay.lines[0] = roleplay.lines[0].model_copy(update={"audio": by_roleplay})
    engine.store.save(roleplay)
    talk_only = [ryan("Only here …")]
    stays = [ryan(opener), shared, by_roleplay, ryan("Shared start …"), ryan(fixed_phrase)]
    for key in [*own.values(), *talk_only, *stays]:
        fake_voice.path(key).write_bytes(b"x")
    for key in (own["reply"], talk_only[0], shared):
        for rate in (0.6, 0.8):
            (fake_voice.audio_dir / f"{key}@{rate}.m4a").write_bytes(b"x")
    (fake_voice.audio_dir / "nokey.m4a").write_bytes(b"x")  # only a 64-character hex key is a sound file

    await TalkHistory(engine, talks).delete(talk.id)

    assert all(fake_voice.path(k).exists() for k in stays)
    assert not any(fake_voice.path(k).exists() for k in [*own.values(), *talk_only])
    assert not list(fake_voice.audio_dir.glob(f"{own['reply']}@*"))
    assert not list(fake_voice.audio_dir.glob(f"{talk_only[0]}@*"))  # a hint sound only this talk had
    assert len(list(fake_voice.audio_dir.glob(f"{shared}@*"))) == 2
    assert (fake_voice.audio_dir / "nokey.m4a").exists()


async def test_sounds_stay_when_a_record_cannot_be_read(engine, talks, fake_voice):
    talk = said_and_fixed_talk(engine)
    broken = engine.store.roleplays / "00000000000b"
    broken.mkdir()
    (broken / "roleplay.json").write_text("{")  # it may point at any of them
    fake_voice.path("2" * 64).write_bytes(b"x")
    out = await TalkHistory(engine, talks).delete(talk.id)
    assert out == {"recordings": 0, "moved": 0} and not (engine.store.roleplays / talk.id).exists()
    assert fake_voice.path("2" * 64).exists()


async def test_sounds_stay_when_a_record_cannot_be_opened(engine, talks, fake_voice, monkeypatch):
    """An OS error reading another record counts as unreadable: the delete still answers (final review minor 1)."""
    from pathlib import Path

    talk = said_and_fixed_talk(engine)
    other = keep(engine, "00000000000b", "2026-12-21T10:00:00")
    fake_voice.path("2" * 64).write_bytes(b"x")
    read = Path.read_text

    def refuse_other(self, *args, **kwargs):
        if self.parent.name == other.id and not (engine.store.roleplays / talk.id).exists():
            raise PermissionError(self)
        return read(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", refuse_other)
    out = await TalkHistory(engine, talks).delete(talk.id)
    assert out == {"recordings": 0, "moved": 0} and not (engine.store.roleplays / talk.id).exists()
    assert fake_voice.path("2" * 64).exists()


async def test_a_failed_saved_write_leaves_the_talk_and_no_archive(engine, talks, monkeypatch):
    talk = said_and_fixed_talk(engine)
    recordings(engine, talk.id, "1-1.m4a")
    await engine.set_saved(talk.id, 3, True)
    saved_before = engine.store.load_saved()

    def refuse(items):
        raise OSError("disk full")

    monkeypatch.setattr(engine.store, "save_saved", refuse)
    with pytest.raises(OSError):
        await TalkHistory(engine, talks).delete(talk.id)
    assert engine.store.load(talk.id) == talk and engine.store.rec_count(talk.id) == 1
    assert not any(r.kept for r in engine.store.all()) and engine.store.load_saved() == saved_before
    monkeypatch.undo()
    assert (await TalkHistory(engine, talks).delete(talk.id))["moved"] == 1  # deleted again, only one is made
    assert sum(r.kept for r in engine.store.all()) == 1


async def test_a_talk_still_running_is_not_deleted(engine, talks):
    from je_server.talk import TalkBusy

    talk = said_and_fixed_talk(engine)
    h = TalkHistory(engine, talks)
    talks.turning.add(talk.id)
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    talks.turning.clear()
    talks.running[talk.id] = object()
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    talks.running.clear()
    talks.ending[talk.id] = asyncio.ensure_future(asyncio.sleep(10))
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    talks.ending[talk.id].cancel()
    assert engine.store.load(talk.id) == talk
    await asyncio.sleep(0)
    assert (await h.delete(talk.id))["recordings"] == 0  # once the end is over


async def test_a_talk_with_a_practice_running_is_not_deleted(engine, talks):
    from je_server.talk import TalkBusy

    talk = said_and_fixed_talk(engine)
    h = TalkHistory(engine, talks)
    engine.attempting[talk.id] = 1
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    assert engine.store.load(talk.id) == talk
    del engine.attempting[talk.id]
    assert (await h.delete(talk.id))["recordings"] == 0


async def test_a_practice_holds_the_talk_until_its_stream_ends(engine, fake_whisper, speech_bytes):
    talk = said_and_fixed_talk(engine)
    fake_whisper.text = "Nice. Where did you go?"
    events = engine.attempt(talk.id, 2, speech_bytes, "shadow")
    assert (await events.__anext__())["type"] == "heard"
    assert engine.attempting == {talk.id: 1}
    await events.aclose()
    assert talk.id not in engine.attempting


async def test_a_practice_after_delete_makes_no_folder(engine, talks, speech_bytes):
    talk = said_and_fixed_talk(engine)
    await TalkHistory(engine, talks).delete(talk.id)
    with pytest.raises(NotFound):
        await engine.attempt(talk.id, 0, speech_bytes, "shadow").__anext__()
    assert not (engine.store.roleplays / talk.id).exists() and talk.id not in engine.attempting


@pytest.mark.parametrize("where", ["tasks", "threes", "kos", "finishing", "hinting", "hint_threes"])
async def test_a_talk_still_making_sounds_is_not_deleted(engine, talks, where):
    """Its background work would write a sound after the cleanup that nothing points at (final review 1)."""
    from je_server.talk import TalkBusy

    talk = said_and_fixed_talk(engine)
    other = keep(engine, "00000000000b", "2026-12-21T10:00:00")
    tasks = getattr(engine if where in ("tasks", "threes", "kos") else talks, where)
    h = TalkHistory(engine, talks)
    pending = asyncio.ensure_future(asyncio.sleep(10))
    tasks[(talk.id, 4)] = pending
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    assert engine.store.load(talk.id) == talk
    assert (await h.delete(other.id))["recordings"] == 0  # another talk's work does not hold this one
    pending.cancel()
    done = asyncio.ensure_future(asyncio.sleep(0))
    await done
    tasks[(talk.id, 4)] = done  # a done task kept under its key (`Engine.tasks` keeps them)
    assert (await h.delete(talk.id))["recordings"] == 0


def a_talk_with_ko_and_hint(engine):
    talk = a_talk(line(0, "ryan", "reply", "How was your weekend?", ko="주말 어땠어요?",
                       hint=Hint(meaning_ko="주말이 어땠는지 물어요.", starters=["It was …"], full="It was fine.")),
                  line(1, "user", "turn", "I went hiking."), id="00000000000a", created="2026-12-20T10:00:00")
    engine.store.save(talk)
    return talk


def sound_asked(engine, talks, rp_id, asked):
    """The three sounds made inside the request, while the learner waits: 「통역」 🔊, the hint's and an opener's."""
    return {"ko_audio": lambda: engine.ko_audio(rp_id, 0), "hint_audio": lambda: talks.hint_audio(rp_id, 0),
            "hint_sound": lambda: talks.hint_sound(rp_id, 0, 0)}[asked]()


@pytest.mark.parametrize("asked", ["ko_audio", "hint_audio", "hint_sound"])
async def test_a_talk_making_a_sound_in_a_request_is_not_deleted(engine, talks, fake_voice, asked):
    """The sound is written once `voice.say` is done: deleted meanwhile, nothing would point at it (PR #97 review)."""
    from je_server.talk import TalkBusy

    talk = a_talk_with_ko_and_hint(engine)
    other = keep(engine, "00000000000b", "2026-12-21T10:00:00")
    h = TalkHistory(engine, talks)
    fake_voice.say_gate = asyncio.Event()
    sound = asyncio.create_task(sound_asked(engine, talks, talk.id, asked))
    while not fake_voice.calls:
        await asyncio.sleep(0)
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    assert engine.store.load(talk.id) == talk
    assert (await h.delete(other.id))["recordings"] == 0  # another talk's sound does not hold this one
    fake_voice.say_gate.set()
    key = await sound
    assert fake_voice.path(key).is_file()
    await h.delete(talk.id)
    assert not fake_voice.path(key).is_file()  # the sound went with the talk


@pytest.mark.parametrize("asked", ["ko_audio", "hint_audio", "hint_sound"])
async def test_a_sound_that_failed_does_not_hold_the_talk(engine, talks, fake_voice, asked):
    from je_server.tts import VoiceError

    talk = a_talk_with_ko_and_hint(engine)
    fake_voice.fail_text = {"ko_audio": "주말 어땠어요?", "hint_sound": "It was …"}.get(
        asked, f"주말이 어땠는지 물어요. {SOHEE_PHRASES['hint_start']}")
    with pytest.raises(VoiceError):
        await sound_asked(engine, talks, talk.id, asked)
    assert (await TalkHistory(engine, talks).delete(talk.id))["recordings"] == 0


async def test_delete_waits_for_a_change_being_saved(engine, talks):
    talk = said_and_fixed_talk(engine)
    h = TalkHistory(engine, talks)
    async with engine.lock(talk.id):
        deleting = asyncio.create_task(h.delete(talk.id))
        await asyncio.sleep(0.01)
        assert not deleting.done() and engine.store.load(talk.id) == talk
    await deleting
    assert not (engine.store.roleplays / talk.id).exists()


async def test_a_name_made_after_delete_saves_nothing(engine, talks, fake_claude, monkeypatch):
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    await h.rows()
    pending = list(h.naming.values())
    await h.delete(talk.id)
    fake_claude.name_gate.set()
    assert await asyncio.gather(*pending) == [None]
    assert not (engine.store.roleplays / talk.id).exists()
    with pytest.raises(NotFound):
        await h.rename(talk.id, "이름")
    assert not (engine.store.roleplays / talk.id).exists()


def test_delete_route(settings, auth, engine, talks, fake_voice, fake_whisper):
    from fastapi.testclient import TestClient

    from je_server.app import Services, create_app

    talk = said_and_fixed_talk(engine)
    roleplay = keep(engine, "00000000000d", "2026-12-20T10:00:00", kind="roleplay")
    recordings(engine, talk.id, "1-1.m4a")
    app = create_app(settings, Services(engine=engine, voice=fake_voice, whisper=fake_whisper, talks=talks))
    with TestClient(app, headers=auth) as c:
        assert c.delete(f"/talks/{talk.id}", headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert c.delete(f"/talks/{roleplay.id}").status_code == 404
        assert c.delete("/talks/ffffffffffff").status_code == 404
        assert c.delete("/talks/xyz").status_code == 422
        talks.turning.add(talk.id)
        r = c.delete(f"/talks/{talk.id}")
        assert r.status_code == 409 and r.json()["code"] == "busy"
        talks.turning.clear()
        assert engine.store.load(talk.id) == talk and engine.store.load(roleplay.id) == roleplay
        r = c.delete(f"/talks/{talk.id}")
        assert r.status_code == 200 and r.json() == {"recordings": 1, "moved": 0}
        assert c.delete(f"/talks/{talk.id}").status_code == 404


async def test_warm_makes_the_fixed_sounds(engine, fake_voice):
    await engine.warm()
    made = {fake_voice.key(voice, lang, text) for text, voice, lang, _ in fake_voice.calls}
    assert made == engine.fixed_keys() and len(fake_voice.checked) == len(fake_voice.calls)
    assert all(fake_voice.path(k).exists() for k in made)
    assert engine.fixed_sounds()[0][1:] == ("ryan", "korean") and engine.fixed_sounds()[-1][1:] == ("sohee", "korean")


def test_remove_checks_the_id_and_passes_over_what_is_missing(engine):
    for bad in ("../roleplays", "", "0123456789aB"):
        with pytest.raises(KeyError):
            engine.store.remove(bad)
    engine.store.remove("0123456789ab")  # nothing there
    assert engine.store.roleplays.is_dir() and engine.store.tmp_dir.is_dir()


# --- one row without naming it (GET /talks/{id}) ------------------------------------------------------------------


async def test_row_of_counts_now_without_claude(engine, talks, fake_claude):
    talk = said_and_fixed_talk(engine).model_copy(update={"name": None})
    engine.store.save(talk)
    h = TalkHistory(engine, talks)
    assert h.row_of(talk.id) == row(talk, recordings=0, saved=0)

    recordings(engine, talk.id, "3-1.m4a", "3-1.play.m4a")  # a try on the 「말해 볼 문장」
    await engine.set_saved(talk.id, 3, True)

    got = h.row_of(talk.id)
    assert got["title"] is None and got["recordings"] == 1 and got["saved"] == 1 and got["turns"] == 1
    assert fake_claude.name_calls == [] and h.naming == {}


def test_talk_route_needs_token_and_refuses_others(client, engine, fake_claude):
    talk = keep(engine, "00000000000a", "2026-12-20T10:00:00")
    roleplay = keep(engine, "00000000000d", "2026-12-20T10:00:00", kind="roleplay")
    kept = keep(engine, "00000000000e", "2026-12-20T10:00:00", kept=True)

    assert client.get(f"/talks/{talk.id}").json() == row(talk, recordings=0, saved=0)
    assert client.get(f"/talks/{talk.id}", headers={"Authorization": "Bearer wrong"}).status_code == 401
    for rp_id in (roleplay.id, kept.id, "ffffffffffff"):
        r = client.get(f"/talks/{rp_id}")
        assert r.status_code == 404 and r.json()["code"] == "not_found"
    assert client.get("/talks/xyz").status_code == 422
    del client.headers["Authorization"]  # no header at all
    assert client.get(f"/talks/{talk.id}").status_code == 401
    assert fake_claude.name_calls == []
