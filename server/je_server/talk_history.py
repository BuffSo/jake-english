"""Free-talk records for the past talks list and for deleting one (spec talk-history 2, 3, 7, 8). The functions over
`Roleplay` records call nothing and touch no files; `TalkHistory` reads the records and has Ryan name them."""
from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING

from .models import Roleplay, Saved, ScriptLine
from .review import line_of

if TYPE_CHECKING:  # `claude` takes `clean_name` from here, and the engine takes `claude`
    from .engine import Engine
    from .talk import Talks

log = logging.getLogger("je_server")

KEY = re.compile(r"[0-9a-f]{64}")  # a sound key; only these are used as file names
NAME_MAX = 30  # the app's too (`app/src/flow/talkHistory.ts`); contract/talk-name.json keeps the two in step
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


def _working(rp_id: str, tasks: dict[tuple[str, int], asyncio.Task]) -> bool:
    """Whether a task for one of the talk's lines is not done yet; `Engine.tasks` keeps done ones under their key."""
    return any(key[0] == rp_id and not task.done() for key, task in tasks.items())


class BadName(Exception):
    """A typed name with nothing in it or longer than `NAME_MAX` (spec talk-history 4)."""


class TalkHistory:
    NAME_WAIT = 8.0  # how long the list waits for names before it comes without them
    NAME_AT_ONCE = 4

    def __init__(self, engine: Engine, talks: Talks):
        self.engine = engine
        self.talks = talks  # deleting has to refuse a talk that is running
        self.naming: dict[str, asyncio.Task] = {}  # one task per talk: a list opened again waits for the same call
        self._at_once = asyncio.Semaphore(self.NAME_AT_ONCE)

    async def rows(self) -> list[dict]:
        """The past talks, the latest started first (spec 2). Those without a name are named now; one that takes longer
        than `NAME_WAIT` or fails comes without it, and its task goes on."""
        talks = self._listed()
        waited = [self._name_task(rp.id) for rp in talks if rp.name is None]
        if waited:
            await asyncio.wait(waited, timeout=self.NAME_WAIT)
            talks = self._listed()
        store = self.engine.store
        items = store.load_saved()
        return [row(rp, store.rec_count(rp.id), len(saved_on(rp, items))) for rp in talks]

    def row_of(self, rp_id: str) -> dict:
        """One past talk's row, without naming it: a screen that needs the row again (spec talk-history 9) must not
        call Claude. NotFound: not on the list (see `listed`)."""
        from .engine import NotFound  # imported here, like `_keep` in `_name_task`

        rp = self.engine.load(rp_id)
        if not listed(rp):
            raise NotFound(rp_id)
        store = self.engine.store
        return row(rp, store.rec_count(rp_id), len(saved_on(rp, store.load_saved())))

    def _listed(self) -> list[Roleplay]:
        return sorted(filter(listed, self.engine.store.all()), key=lambda rp: rp.created, reverse=True)

    def _name_task(self, rp_id: str) -> asyncio.Task:
        from .engine import _keep  # imported here, like `ClaudeUnavailable` below: they import this module

        task = self.naming.get(rp_id)
        if task is None or task.done():
            task = _keep(self.naming, rp_id, asyncio.create_task(self._name(rp_id)))
        return task

    async def rename(self, rp_id: str, title: str) -> str:
        """Keeps the name I typed (spec 4) and returns it as kept. A name of Ryan's that comes later leaves it
        (`_name`). NotFound: no such free talk, or the sentences kept from a deleted one. BadName: see `typed_name`."""
        from .engine import NotFound  # imported here, like `_keep` in `_name_task`

        name = typed_name(title)
        if name is None:
            raise BadName(rp_id)
        rp = self.engine.load(rp_id)  # before the lock, so an unknown id makes none
        if rp.kind != "talk" or rp.kept:
            raise NotFound(rp_id)
        async with self.engine.lock(rp_id):
            rp = self.engine.load(rp_id)
            self.engine.store.save(rp.model_copy(update={"name": name}))
        return name

    async def _name(self, rp_id: str) -> None:
        """Names the talk and keeps the name, unless it got one or was deleted meanwhile. Neither the talk nor the name
        is logged (REVIEW.md 「녹음 처리」)."""
        from .claude import ClaudeUnavailable

        store = self.engine.store
        try:
            async with self._at_once:
                name = await self.engine.claude.name_talk(name_input(store.load(rp_id)))
            if name is None:
                log.info("talk name failed %s", rp_id)
                return
            async with self.engine.lock(rp_id):
                rp = store.load(rp_id)
                if rp.name is None:
                    store.save(rp.model_copy(update={"name": name}))
        except ClaudeUnavailable:
            log.info("talk name failed %s", rp_id)
        except KeyError:  # deleted meanwhile
            pass

    async def delete(self, rp_id: str) -> dict:
        """Deletes a free talk for good (spec 6, ADR-0017) and returns how many recordings went and how many saved
        sentences were moved to its kept record. NotFound: no such free talk, or the sentences kept from a deleted one.
        TalkBusy: a turn is running, the talk is being ended, a practice of one of its lines is running (its recording
        and try are still to be written), or a sound or notes of its lines are still being made, in the background or
        inside a request (`Engine.saying`; spec 8: that sound would be written after the cleanup, with nothing pointing
        at it). Done under the talk's lock, so a rename or a name of Ryan's coming later cannot save it again (they
        load it first and find it gone), and with nothing awaited between the checks and the last file: a turn or a
        sound cannot start in between."""
        from .engine import NotFound  # imported here, like `_keep` in `_name_task`
        from .talk import TalkBusy

        engine, store, talks = self.engine, self.engine.store, self.talks
        rp = engine.load(rp_id)  # before the lock, so an unknown id makes none
        if rp.kind != "talk" or rp.kept:
            raise NotFound(rp_id)
        async with engine.lock(rp_id), engine.saved_lock:
            rp = engine.load(rp_id)  # deleted meanwhile: NotFound
            if (talks.busy(rp_id) or rp_id in engine.saying or rp_id in engine.attempting
                    or any(_working(rp_id, tasks) for tasks in self._background())):
                raise TalkBusy(rp_id)
            moved = self._keep_saved(rp)  # first: a failure here leaves the talk as it was (spec 6 「차례」 1)
            recordings, keys = store.rec_count(rp_id), self._sounds(rp)
            store.remove(rp_id)
            sounds = self._remove_unused(keys)
        log.info("talk deleted %s recordings=%d moved=%d sounds=%d", rp_id, recordings, moved, sounds)
        return {"recordings": recordings, "moved": moved}

    def _background(self) -> tuple[dict[tuple[str, int], asyncio.Task], ...]:
        """The work that goes on for a talk's lines after its turn is over, each keyed by (talk ID, line): the line's
        sound and notes, Sohee's Korean, the rest of a cut-off reply, a hint and its notes."""
        engine, talks = self.engine, self.talks
        return engine.tasks, engine.threes, engine.kos, talks.finishing, talks.hinting, talks.hint_threes

    def _keep_saved(self, rp: Roleplay) -> int:
        """Moves the talk's saved sentences to a kept record of their own (spec 7); how many. When the saved-sentence
        file cannot be written, the kept record goes again and the error is raised: the entries still point at the
        talk, so deleting it again makes only one."""
        store = self.engine.store
        items = store.load_saved()
        picked = saved_on(rp, items)
        if not picked:
            return 0
        kept, moved = archive_of(rp, picked, store.new_id())
        store.save(kept)
        new = {id(s): m for (s, _), m in zip(picked, moved)}
        try:
            store.save_saved([new.get(id(s), s) for s in items])
        except BaseException:
            store.remove(kept.id)
            raise
        return len(moved)

    def _sounds(self, rp: Roleplay) -> set[str]:
        """`sound_keys`, and the Sohee chance's openers and full sentence: their sounds are not kept on the record, so
        their keys are made as `Talks.hint_sound` makes them (Ryan's English)."""
        voice = self.engine.voice
        texts = [t for line in rp.lines if line.hint for t in (*line.hint.starters, line.hint.full)]
        return sound_keys(rp) | {voice.key("ryan", "english", t) for t in texts}

    def _remove_unused(self, keys: set[str]) -> int:
        """Deletes the sounds, and their slow copies, that no record left and no fixed sound uses (spec 8); how many.
        None goes when a record cannot be read: what it points at is not known."""
        records = self.engine.store.all_or_none()
        if records is None:
            log.warning("talk sounds kept: a record cannot be read")
            return 0
        used = self.engine.fixed_keys().union(*(self._sounds(r) for r in records))
        voice, removed = self.engine.voice, 0
        for key in sorted(keys - used):
            if not KEY.fullmatch(key):  # only a sound key is made into a file name
                continue
            main = voice.path(key)
            files = [main, *main.parent.glob(f"{key}@*.m4a")]
            if any(f.is_file() for f in files):
                removed += 1
            for f in files:
                f.unlink(missing_ok=True)
        return removed
