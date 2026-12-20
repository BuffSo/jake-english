"""Saved sentences (spec review-practice 5, 6; ADR-0011). The fake script's lines are made up (tests/fakes.py)."""
import pytest

from je_server.engine import NotFound

pytestmark = pytest.mark.anyio


async def test_save_and_list_newest_first(engine):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 1, True)
    await engine.set_saved(rp.id, 2, True)
    items = engine.saved()
    assert [(i["idx"], i["speaker"], i["text"]) for i in items] == [
        (2, "ryan", "How do I get there?"), (1, "user", "It's right over there.")]
    assert items[0]["title_ko"] == rp.frame.title_ko and items[0]["rp_id"] == rp.id
    assert items[1]["key"] == "it's right over there"


async def test_save_twice_keeps_one(engine):
    rp = await engine.create("길 묻기")
    other = await engine.copy(rp.id)
    assert await engine.set_saved(rp.id, 1, True) == {"key": "it's right over there", "on": True}
    await engine.set_saved(rp.id, 1, True)
    await engine.set_saved(other.id, 1, True)
    assert [i["rp_id"] for i in engine.saved()] == [rp.id]


async def test_unsave_removes_by_sentence(engine):
    rp = await engine.create("길 묻기")
    other = await engine.copy(rp.id)
    await engine.set_saved(rp.id, 1, True)
    assert await engine.set_saved(other.id, 1, False) == {"key": "it's right over there", "on": False}
    assert engine.saved() == []


async def test_saved_survives_restart(engine, engine_factory):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 3, True)
    assert [i["idx"] for i in engine_factory().saved()] == [3]


async def test_saved_list_finds_moved_line(engine):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 3, True)  # "Go straight and turn left."
    moved = engine.store.load(rp.id)
    moved.lines[3].text, moved.lines[5].text = moved.lines[5].text, moved.lines[3].text
    engine.store.save(moved)
    [item] = engine.saved()
    assert item["idx"] == 5 and item["text"] == "Go straight and turn left."


async def test_saved_list_skips_lost_line(engine):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 3, True)
    lost = engine.store.load(rp.id)
    lost.lines[3].text = "Turn right at the bank."
    engine.store.save(lost)
    assert engine.saved() == []
    assert [s.key for s in engine.store.load_saved()] == ["go straight and turn left"]


async def test_save_unknown_line_is_not_found(engine):
    rp = await engine.create("길 묻기")
    with pytest.raises(NotFound):
        await engine.set_saved("000000000000", 1, True)
    with pytest.raises(NotFound):
        await engine.set_saved(rp.id, 99, True)
    assert engine.store.load_saved() == []


async def test_resave_after_line_lost(engine):
    """A saved line that no longer resolves must not block saving the sentence again (PR #27 review)."""
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 3, True)  # "Go straight and turn left."
    lost = engine.store.load(rp.id)
    lost.lines[3].text = "Turn right at the bank."
    engine.store.save(lost)
    other = await engine.create("길 묻기")
    await engine.set_saved(other.id, 3, True)
    [item] = engine.saved()
    assert (item["rp_id"], item["idx"]) == (other.id, 3)
    assert len(engine.store.load_saved()) == 1


# todo 01-2: one unreadable record must not take the whole list down (`Store.all` already skips such a file)
async def test_saved_list_skips_an_unreadable_roleplay(engine):
    rp = await engine.create("길 묻기")
    other = await engine.create("카페 주문")
    await engine.set_saved(rp.id, 1, True)
    await engine.set_saved(other.id, 2, True)
    (engine.store._dir(other.id) / "roleplay.json").write_text("{ not json", encoding="utf-8")
    assert [i["rp_id"] for i in engine.saved()] == [rp.id]


async def test_saved_list_skips_an_unreadable_saved_file(engine):
    (engine.store.root / "saved.json").write_text("{ not json", encoding="utf-8")
    assert engine.saved() == []


async def test_saved_list_skips_an_unreadable_entry(engine):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 1, True)
    path = engine.store.root / "saved.json"
    path.write_text(path.read_text(encoding="utf-8").replace("[", '[{"key": 3},', 1), encoding="utf-8")
    assert [i["idx"] for i in engine.saved()] == [1]


async def test_saving_over_an_unreadable_saved_file_keeps_a_copy(engine):
    rp = await engine.create("길 묻기")
    (engine.store.root / "saved.json").write_text("{ not json", encoding="utf-8")
    await engine.set_saved(rp.id, 1, True)
    assert [i["idx"] for i in engine.saved()] == [1]
    assert (engine.store.root / "saved.broken.json").read_text(encoding="utf-8") == "{ not json"


async def test_a_saved_file_with_one_unreadable_entry_is_kept_before_saving(engine):
    rp = await engine.create("길 묻기")
    await engine.set_saved(rp.id, 1, True)
    path = engine.store.root / "saved.json"
    path.write_text(path.read_text(encoding="utf-8").replace("[", '[{"key": 3},', 1), encoding="utf-8")
    before = path.read_text(encoding="utf-8")
    await engine.set_saved(rp.id, 2, True)
    assert (engine.store.root / "saved.broken.json").read_text(encoding="utf-8") == before


async def test_a_second_unreadable_saved_file_gets_its_own_copy(engine):
    # final review: the copy was made only while saved.broken.json did not exist, so a second breakage was lost
    rp = await engine.create("길 묻기")
    root = engine.store.root
    (root / "saved.json").write_text("{ first", encoding="utf-8")
    await engine.set_saved(rp.id, 1, True)
    (root / "saved.json").write_text("{ second", encoding="utf-8")
    await engine.set_saved(rp.id, 2, True)
    assert (root / "saved.broken.json").read_text(encoding="utf-8") == "{ first"
    assert (root / "saved.broken.2.json").read_text(encoding="utf-8") == "{ second"


async def _say_talk(engine):
    from fakes import talk_example
    from je_server.models import ScriptLine

    rp = talk_example()
    rp.lines = [ScriptLine(idx=0, speaker="ryan", kind="reply", text="Where did he go?"),
                ScriptLine(idx=1, speaker="user", kind="say", text="My father went to the market.")]
    engine.store.save(rp)
    return rp


async def test_say_line_can_be_saved_and_listed(engine):
    rp = await _say_talk(engine)
    await engine.set_saved(rp.id, 1, True)
    items = engine.saved()
    assert [(i["idx"], i["speaker"], i["text"], i["title_ko"]) for i in items] == [
        (1, "user", "My father went to the market.", "자유 대화")]


async def test_say_line_three_is_made_by_the_line_route(engine, fake_claude):
    rp = await _say_talk(engine)
    three = await engine.three(rp.id, 1)
    assert three.words and engine.store.load(rp.id).lines[1].three == three


async def test_saved_item_has_chunk_only_when_the_line_has_one(engine):
    rp = await engine.create("길 묻기")
    await engine.update_line(rp.id, 3, "Go straight and turn left.", chunk="turn left")
    await engine.set_saved(rp.id, 3, True)
    await engine.set_saved(rp.id, 1, True)
    by_idx = {i["idx"]: i for i in engine.saved()}
    assert by_idx[3]["chunk"] == "turn left" and "chunk" not in by_idx[1]
