"""Reading free-talk records for the past talks list and for deleting one (spec talk-history 2, 3, 7, 8). Pure
functions over `Roleplay` records; nothing here calls Claude or touches files."""
from __future__ import annotations

import re

from .models import Roleplay, Saved, ScriptLine
from .review import line_of

KEY = re.compile(r"[0-9a-f]{64}")  # a sound key; only these are used as file names
NAME_MAX = 30
NAME_INPUT_MAX = 4000
_QUOTE_PAIRS = ("「」", '""', "''", "“”")
# what a line takes to the kept record (spec 7): not what points at another line or belongs to the talk as it ran
_KEPT_FIELDS = ("speaker", "text", "kind", "three", "audio", "ko", "ko_audio", "parts", "chunk")


def mine(rp: Roleplay) -> list[ScriptLine]:
    """My turns, English and Korean, without the ones I said again: what 「N번 말함」 counts."""
    return [l for l in rp.lines if l.kind in ("turn", "ask") and not l.dropped]


def listed(rp: Roleplay) -> bool:
    """On the past talks list: a free talk I said something in, not the sentences kept from a deleted one."""
    return rp.kind == "talk" and not rp.kept and bool(mine(rp))


def row(rp: Roleplay, recordings: int, saved: int) -> dict:
    """A `listed` talk's row; `first` stands in for the name while it has none."""
    turns = mine(rp)
    return {"id": rp.id, "title": rp.name, "first": turns[0].text, "created": rp.created, "turns": len(turns),
            "recordings": recordings, "saved": saved}


def name_input(rp: Roleplay) -> str:
    """The talk as sent for a name, cut from the front (spec 3). Corrected sentences were never said in it."""
    lines = (f"{'Ryan' if l.speaker == 'ryan' else 'Me'}: {l.text}" for l in rp.lines
             if not l.dropped and l.kind not in ("help", "fix"))
    return "\n".join(lines)[:NAME_INPUT_MAX]


def _sized(name: str) -> str | None:
    return name if 1 <= len(name) <= NAME_MAX else None


def typed_name(text: str) -> str | None:
    """A name I typed: only trimmed (spec 4); None when nothing or more than `NAME_MAX` is left."""
    return _sized(text.strip())


def _wrapped(text: str) -> bool:
    """One pair of quotes around the whole name, not quotes of its own at either end (「안녕」 인사 연습)."""
    inner = text[1:-1]
    return any(len(text) >= 2 and text[0] == o and text[-1] == c and o not in inner and c not in inner
               for o, c in _QUOTE_PAIRS)


def clean_name(text: str) -> str | None:
    """Claude's answer as a name: on one line, without quotes around the whole of it or a last period."""
    name = " ".join(text.split())
    if name.endswith(".") and _wrapped(name[:-1]):  # the period after the closing quote
        name = name[:-1]
    if _wrapped(name):
        name = name[1:-1].strip()
    return _sized(name.removesuffix(".").strip())


def saved_on(rp: Roleplay, items: list[Saved]) -> list[tuple[Saved, ScriptLine]]:
    """The saved sentences of this record and the line each points at; one whose sentence is gone is left out."""
    found = ((s, line_of(rp, s)) for s in items if s.rp_id == rp.id)
    return [(s, line) for s, line in found if line is not None]


def archive_of(rp: Roleplay, picked: list[tuple[Saved, ScriptLine]], new_id: str) -> tuple[Roleplay, list[Saved]]:
    """The record that keeps a deleted talk's saved sentences, and their entries pointing at it (spec 7). It stays a
    free talk, so what is fitted to one still applies."""
    lines = [ScriptLine(idx=i, **{f: getattr(line, f) for f in _KEPT_FIELDS}) for i, (_, line) in enumerate(picked)]
    kept = Roleplay(id=new_id, created=rp.created, situation=rp.situation, frame=rp.frame, lines=lines,
                    kind="talk", name=rp.name, kept=True)
    moved = [s.model_copy(update={"rp_id": new_id, "idx": i}) for i, (s, _) in enumerate(picked)]
    return kept, moved


def sound_keys(rp: Roleplay) -> set[str]:
    """Every sound the record points at, its tries' included (spec 8)."""
    keys: list[str | None] = []
    for line in rp.lines:
        keys += [line.audio, line.ko_audio, *(part.audio for part in line.parts or [])]
        keys += [line.hint.audio if line.hint else None, line.fix.why_audio if line.fix else None]
    keys += [key for tries in rp.attempts.values() for a in tries for key in a.audio]
    return {key for key in keys if key and KEY.fullmatch(key)}
