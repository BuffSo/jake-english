"""Split the say-it sentence off Ryan's streamed reply: text, then a `>>` marker, then one English sentence."""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass

from .prompts import TALK_SAY
from .sentences import NewSentence

HANGUL = re.compile(r"[가-힣]")


@dataclass
class SayFound:
    lead: str = ""  # the reply before the marker, ends stripped
    say: str | None = None  # the sentence after it; None if empty or Korean
    marked: bool = False


def _held_len(text: str) -> int:
    """Length of the tail to hold back: a lone trailing `>` and the whitespace just before it."""
    if not text.endswith(">"):
        return 0
    body = text[:-1]
    return len(text) - len(body.rstrip())


async def split_say(pieces: AsyncIterator[str], found: SayFound) -> AsyncIterator[str]:
    """Yield the reply without the marker and what follows it, except the sentence's text, which follows as
    pieces (the first a `NewSentence` so the voice cuts there). Fills `found` at the end."""
    held = ""  # before the marker: a tail that may be the start of it
    lead = ""
    after = ""  # after the marker: everything seen, for `found.say`
    first_after = True
    async for piece in pieces:
        if found.marked:
            after += piece
            if first_after:
                piece = piece.lstrip()
                if not piece:
                    continue
                first_after = False
                yield NewSentence(" " + piece.replace(TALK_SAY, ""))
            elif (out := piece.replace(TALK_SAY, "")):
                yield out
            continue
        text = held + piece
        held = ""
        at = text.find(TALK_SAY)
        if at >= 0:
            found.marked = True
            head, tail = text[:at].rstrip(), text[at + len(TALK_SAY):]
            if head:
                lead += head
                yield head
            after = tail
            tail = tail.lstrip()
            if tail:
                first_after = False
                yield NewSentence(" " + tail.replace(TALK_SAY, ""))
            continue
        n = _held_len(text)
        held = text[len(text) - n:] if n else ""
        send = text[: len(text) - n]
        if send:
            lead += send
            yield send
    if held:  # the stream ended with a lone `>`: not a marker
        lead += held
        yield held
    found.lead = lead.strip()
    say = re.sub(rf"\s*{re.escape(TALK_SAY)}\s*", " ", after).strip()
    found.say = say if say and not HANGUL.search(say) else None
