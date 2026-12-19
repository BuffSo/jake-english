"""Split the say-it sentence off Ryan's streamed reply: text, then a `>>` marker, then one English sentence."""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass

from .prompts import TALK_SAY
from .sentences import NewSentence

HANGUL = re.compile(r"[가-힣]")
LATIN = re.compile(r"[A-Za-z]")
EXTRA = re.compile(rf"\s*{re.escape(TALK_SAY)}\s*")


@dataclass
class SayFound:
    lead: str = ""  # the reply before the marker, ends stripped
    say: str | None = None  # the sentence after it; None if empty or Korean
    marked: bool = False


def _held_len(text: str) -> int:
    """Length of the tail to hold back: a lone trailing `>` and the whitespace just before it."""
    if not text.endswith(">") or text.endswith(TALK_SAY):  # a whole marker is not held
        return 0
    return len(text) - len(text[:-1].rstrip())


async def split_say(pieces: AsyncIterator[str], found: SayFound) -> AsyncIterator[str]:
    """Yield the reply without the marker; the sentence after it follows as pieces (the first a `NewSentence`, so
    the voice cuts there), with any further `>>` dropped even when split across pieces. Fills `found` at the end,
    and the sentence pieces joined and stripped equal `found.say`."""
    held = ""  # a tail that may be the start of a marker
    lead = ""
    said = ""  # what was yielded after the marker
    first_after = True
    skip_ws = False  # the last piece ended at a dropped marker, whose trailing whitespace goes too

    def after(text: str) -> str:
        nonlocal skip_ws, first_after, said
        if skip_ws or first_after:
            text = text.lstrip()
        if not text:
            return ""
        skip_ws = False
        cleaned = EXTRA.sub(" ", text)
        if cleaned != text and text.rstrip().endswith(TALK_SAY):
            skip_ws = True
        if first_after:
            cleaned = cleaned.lstrip()
            if not cleaned:
                return ""
            first_after = False
            cleaned = " " + cleaned
        said += cleaned
        return cleaned

    async for piece in pieces:
        text = held + piece
        held = ""
        if not found.marked:
            at = text.find(TALK_SAY)
            if at < 0:
                n = _held_len(text)
                held = text[len(text) - n:] if n else ""
                send = text[: len(text) - n]
                if send:
                    lead += send
                    yield send
                continue
            found.marked = True
            head, text = text[:at].rstrip(), text[at + len(TALK_SAY):]
            if head:
                lead += head
                yield head
        n = _held_len(text)
        held = text[len(text) - n:] if n else ""
        starts = first_after
        out = after(text[: len(text) - n])
        if out:
            yield NewSentence(out) if starts else out
    if held:  # the stream ended with a lone `>`: not a marker
        if found.marked:
            starts = first_after
            out = after(held)
            if out:
                yield NewSentence(out) if starts else out
        else:
            lead += held
            yield held
    found.lead = lead.strip()
    say = said.strip()
    # no letters to say (a stray `>`) is no sentence either
    found.say = say if say and LATIN.search(say) and not HANGUL.search(say) else None
