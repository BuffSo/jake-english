"""Splitting the say-it sentence (marker `>>`) off Ryan's streamed reply (spec talk-say-it)."""
import pytest

from je_server.sayit import SayFound, split_say
from je_server.sentences import NewSentence

pytestmark = pytest.mark.anyio


async def run(pieces):
    async def gen():
        for p in pieces:
            yield p

    found = SayFound()
    out = [p async for p in split_say(gen(), found)]
    return out, found


async def test_no_marker_passes_text_through():
    pieces = ["Nice to meet you", "! What do you do", " for fun?"]
    out, found = await run(pieces)
    assert "".join(out) == "".join(pieces)
    assert found.say is None and found.marked is False
    assert found.lead == "Nice to meet you! What do you do for fun?"


async def test_marker_split_across_pieces():
    out, found = await run(["That sounds fun! You can say", ":\n>", "> I went hiking", " last weekend."])
    assert "".join(out) == "That sounds fun! You can say: I went hiking last weekend."
    assert ">" not in "".join(out)
    after = [p for p in out if isinstance(p, NewSentence)]
    assert len(after) == 1 and out.index(after[0]) == next(i for i, p in enumerate(out) if "hiking" in p)
    assert found.lead == "That sounds fun! You can say:"
    assert found.say == "I went hiking last weekend."
    assert found.marked is True


async def test_empty_after_marker():
    out, found = await run(["Good job.\n>>", "  "])
    assert found.say is None and found.marked is True
    assert found.lead == "Good job."


async def test_hangul_after_marker():
    _, found = await run(["Try this.\n>> 한국어 문장"])
    assert found.say is None and found.marked is True


async def test_marker_first():
    out, found = await run([">> I like tea."])
    assert found.lead == "" and found.say == "I like tea."
    assert "".join(out) == " I like tea."


async def test_single_gt_is_not_a_marker():
    pieces = ["Is 5 >", " 3? Yes."]
    out, found = await run(pieces)
    assert "".join(out) == "".join(pieces)
    assert found.marked is False and found.say is None


async def test_extra_marker_removed():
    _, found = await run(["Say:\n>> I am here. >> Really."])
    assert found.say == "I am here. Really."


async def test_extra_marker_split_across_pieces_is_dropped():
    out, found = await run(["Say:\n>> I went", " >", "> hiking", " >", ">", " today."])
    joined = "".join(out)
    assert ">" not in joined
    assert joined == "Say: I went hiking today."
    assert found.say == "I went hiking today."
    assert joined.split(":", 1)[1].strip() == found.say


async def test_lone_gt_after_marker_is_kept():
    out, found = await run(["Say:\n>> Is 5 >", " 3?"])
    assert found.say == "Is 5 > 3?"
    assert "".join(out).split(":", 1)[1].strip() == found.say


async def test_blank_line_before_the_marker_is_trimmed():
    # Ryan sometimes leaves an empty line before the marker (2026-12-19 measure); in one piece or apart, the reply
    # line keeps no trailing space and the sentence starts clean
    for pieces in (["Oh, a park! Tell me like this.\n\n>> I walk in the park."],
                   ["Oh, a park! Tell me like this.\n\n", ">> I walk", " in the park."],
                   ["Oh, a park! Tell me like this.\n", "\n>", "> I walk in the park."]):
        out, found = await run(pieces)
        assert found.lead == "Oh, a park! Tell me like this.", pieces
        assert found.say == "I walk in the park.", pieces
        assert "".join(out).split()[-5:] == ["I", "walk", "in", "the", "park."], pieces


async def test_stray_gt_after_marker_is_a_new_sentence_and_no_say():
    # `>> >`: the lone `>` held back at the end is the first piece after the marker, so the voice cuts there; with no
    # letters in it there is no sentence to say
    out, found = await run(["Try it.\n>> ", ">"])
    assert [p for p in out if isinstance(p, NewSentence)] == [" >"]
    assert "".join(out) == "Try it. >" and found.lead == "Try it."
    assert found.say is None and found.marked is True


async def test_say_without_latin_letters_is_none():
    _, found = await run(["Try it.\n>> 123 !"])
    assert found.say is None
