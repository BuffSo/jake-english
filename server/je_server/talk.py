"""Free talk (spec docs/superpowers/specs/2026-11-08-free-talk-design.md 2, 3).

A free talk is a record of `kind "talk"`: it has no script, but it is kept like a roleplay and its lines go by number
along the same routes. Ryan opens with the next of `TALK_OPENERS` in turn. The recordings stay on the Mac and Claude is
given text only (ADR-0004). Ryan's replies and the fixes are asked with my turns (`messages`, `fix_input`): my Korean
turns (Hangul in the English transcript, or Korean by whisper's probability unless the Korean transcript only writes
the English one's sounds, `_hear`) go to Claude marked `TALK_KOREAN` and Ryan answers them in English; only the fixes
leave them out. Old records'
fixed `help` lines are skipped.

A turn (`Talks.turn`) is my line with its try and recording, then Ryan's line: his English reply streamed sentence by
sentence (spec 4), also when I spoke Korean (spec 3). Its fixed error lines are English (`TALK_PHRASES`). The learner may
cut Ryan's sounds off and speak again once his line is saved (spec 2). An English turn after Sohee's full sentence on
Ryan's latest reply, and close to that sentence, is kept as said from it (`ScriptLine.given`, spec 9 「그 문장을
말하면」): with the words the Mac heard as close-sounding ones, no evaluation then, and fixed last after the talk
(spec 7).

Ending a talk (`Talks.end`, spec 6, 7) asks Claude for the fixes, keeps those `fixes.check` lets through as my `fix`
lines after the talk, and makes the first one's sounds before answering. Those lines mark the talk as ended.

Sohee chance (`Talks.hint` and after, spec 9) is a hint on one of Ryan's replies, made once and kept on his line: a
Korean line Sohee says and English openers in Ryan's voice; then, once asked (「전체 문장 보기」), one full sentence with
its sound and notes. The routes answer each step on its own, like Sohee's interpretation (`/ko`, `/ko/audio`).

「↻ 다시 말하기」 (`Talks.drop`, docs/superpowers/specs/2026-11-09-talk-resay-design.md 3, 4) marks my last turn and
Ryan's reply to it dropped: kept with their numbers and left out of everything that reads the talk (`live`). A reply
still being made is stopped and the talk takes the next turn at once.

Ryan may end a reply with a sentence for me to say after `TALK_SAY`
(docs/superpowers/specs/2026-12-19-talk-say-it-design.md 2): the Mac takes it off his streamed text (`sayit.split_say`)
and keeps it as my `say` line right after his reply. That line goes with the reply wherever the talk is read: Claude
gets it back after the marker, a cut-off count and 「다시 말하기」 go by the reply (`ryan_turn_end`), and it is dropped
with it.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from . import audio, fixes, hints, mixed, sentences
from .asr import WhisperError
from .claude import ClaudeUnavailable, _points
from .compare import FOLLOW_MIN, find_issues, say_keep, similarity, sounds_close, words
from .engine import HANGUL, MAX_SECONDS, NEAR_MIN, Engine, NotFound, _keep
from .models import Attempt, Fix, Frame, Hint, Issue, Roleplay, Said, ScriptLine, ThreeLine
from .phrases import SOHEE_PHRASES, TALK_OPENERS
from .prompts import TALK_CUT, TALK_CUT_SILENT, TALK_ECHO, TALK_HELPED, TALK_HELPED_RYAN, TALK_KOREAN, TALK_SAY, TALK_START
from .sayit import SayFound, split_say
from .tts import VoiceError

log = logging.getLogger("je_server")

# Korean by whisper's language probability (spec 3): forced to English, whisper translated Korean questions and changed
# what they asked. Real English (66) peaked at 0.972, Korean was mostly 0.987 or more (2026-11-09); the numbers are
# logged per turn to set it again
KOREAN_P = 0.98

# how long Ryan's reply waits for the key chunk of his say-it sentence; a later one is dropped (key-chunk spec 2)
SAY_WAIT = 1.5
# the key chunks of the closing fixes are waited for this long more, after the first fix's two sounds are made
FIX_EXTRA_WAIT = 1.0

TALK_FRAME = Frame(title_ko="자유 대화", user_role_ko="나", ryan_role_ko="대화 상대", place_ko="자유 대화",
                   goal_ko="대본 없이 영어로 이야기하기")


def _ryan_text(line: ScriptLine) -> str:
    """Ryan's reply as the learner heard it: when cut off, the sentences heard and a note of where."""
    if line.heard_upto is None:
        return line.text
    if line.heard_upto == 0:
        return TALK_CUT_SILENT
    heard = " ".join(p.text for p in (line.parts or [])[: line.heard_upto])
    return f"{heard} {TALK_CUT}"


def live(rp: Roleplay) -> list[ScriptLine]:
    """The lines not dropped, in order (a turn said again and Ryan's reply to it are left out of everything that reads
    the talk, spec talk-resay 3 「빠지는 곳」). Line numbers stay those of `rp.lines`."""
    return [line for line in rp.lines if not line.dropped]


def ryan_turn_end(rp: Roleplay) -> ScriptLine | None:
    """The last line not dropped, my `say` lines aside: a sentence Ryan gave me to say goes with his reply before it
    (spec talk-say-it 2), so that reply is where the talk stands."""
    return next((line for line in reversed(rp.lines) if not line.dropped and line.kind != "say"), None)


def _say_parts(rp: Roleplay, reply: ScriptLine) -> list[Said]:
    """The sounds of the sentence Ryan gave me to say in `reply`: my `say` line right after it, when not dropped."""
    nxt = reply.idx + 1
    if nxt < len(rp.lines) and rp.lines[nxt].kind == "say" and not rp.lines[nxt].dropped:
        return rp.lines[nxt].parts or []
    return []


def _voiced(said: list[str], cut: int | None) -> tuple[str, str]:
    """Ryan's streamed text (`said`, piece by piece) in the two parts its voice was cut into: before his sentence for
    me to say and after the marker (`cut`: how many pieces came before; None, no sentence), ends stripped."""
    if cut is None:
        return "".join(said).strip(), ""
    return "".join(said[:cut]).strip(), "".join(said[cut:]).strip()


def messages(rp: Roleplay) -> list[dict]:
    """What Claude is given for Ryan's next answer: the start, Ryan's replies (assistant) and my turns (user). A Korean
    turn is marked `TALK_KOREAN`; a turn said from Sohee's full sentence is what was heard, then `TALK_HELPED`
    (`TALK_HELPED_RYAN` when from the sentence Ryan gave me). When
    my last line is an English turn and its number is a multiple of three (the 3rd, 6th ...; Korean turns do not count,
    helped ones do), the server allows Ryan to echo the right form: `TALK_ECHO` ends that last message only (with the
    cue Ryan recast nearly every mistake, so this gives about a third of them, spec 4 「되받기」). A sentence Ryan gave
    me to say (my `say` line) ends his reply after `TALK_SAY` on a line of its own, as he wrote it, so he keeps that
    form; also after a cut, as I saw it (spec talk-say-it 2). Old records' `help` lines and the fixes are left out.
    The same role twice in a row is joined by a line break (when Claude could not answer, my next turn follows my
    last)."""
    out: list[dict] = [{"role": "user", "content": TALK_START}]
    lines = live(rp)
    for line in lines:
        if line.kind == "reply" and line.speaker == "ryan":
            role, text = "assistant", _ryan_text(line)
        elif line.kind == "say":  # right after his reply: joined to it below
            role, text = "assistant", f"{TALK_SAY} {line.text}"
        elif line.kind == "turn":
            role, text = "user", line.text if line.given is None else line.text + "\n" + (
                TALK_HELPED_RYAN if line.given_by == "ryan" else TALK_HELPED)
        elif line.kind == "ask":
            role, text = "user", TALK_KOREAN + line.text
        else:
            continue
        if out[-1]["role"] == role:
            out[-1]["content"] += "\n" + text
        else:
            out.append({"role": role, "content": text})
    if lines and lines[-1].kind == "turn" and sum(l.kind == "turn" for l in lines) % 3 == 0:
        out[-1]["content"] += "\n" + TALK_ECHO
    return out


def fix_input(rp: Roleplay) -> tuple[list[dict], dict[int, str], dict[int, fixes.Helped]]:
    """What Claude is given to pick the fixes (spec 7): Ryan's English replies and my English turns with their line
    numbers, as heard; my own English turns by line number for `fixes.check`, leaving out a turn that came right after
    a sentence Ryan gave me to say (marked `"문장을 받은 차례"` in the talk: it is compared with his sentence, not
    picked); and my turns said from Sohee's full sentence by line number, apart from those (spec 7 「고르는 차례」),
    only those with the Mac's points: one heard as the sentence has nothing to fix. Those helped turns are marked `"도움 받은 차례": true` in the talk (all of them,
    with points or not), so Claude does not spend one of its own three picks on one (the Mac would drop it). My Korean
    turns and old records' `help` lines are left out (spec 7 「고치지 않는 것」)."""
    conversation: list[dict] = []
    turns: dict[int, str] = {}
    helped: dict[int, fixes.Helped] = {}
    lines = live(rp)
    for at, line in enumerate(lines):
        got = False
        if line.kind == "reply" and line.speaker == "ryan":
            who = "라이언"
        elif line.kind == "turn":
            who = "학습자"
            got = line.given is None and _got_sentence(lines, at)
            if line.given is None:
                if not got:
                    turns[line.idx] = line.text
            else:
                tries = [a for a in rp.attempts.get(line.idx, []) if a.mode == "turn"]
                if tries and tries[-1].issues:
                    helped[line.idx] = fixes.Helped(given=line.given, heard=line.text, issues=tries[-1].issues,
                                                    by=_GIVER[line.given_by])
        else:
            continue
        entry: dict = {"차례": line.idx, "말한 사람": who, "말": line.text}
        if line.kind == "turn" and line.given is not None:
            entry["도움 받은 차례"] = True  # as FIX_SYSTEM 「받는 것」 names it
        if got:
            entry["문장을 받은 차례"] = True  # likewise: Ryan's sentence for the next turn was this one's fix
        conversation.append(entry)
    return conversation, turns, helped


_GIVER = {"sohee": "소희", "ryan": "라이언"}


def _got_sentence(lines: list[ScriptLine], at: int) -> bool:
    """Whether my English turn at `at` of the live lines was answered with a reply that gave me a sentence to say
    (a live `say` line) and my next turn was said near that sentence (`given_by == "ryan"`): then Ryan's sentence
    is the fix of this turn, so it is not picked again (spec talk-say-it 5)."""
    after = lines[at + 1:at + 3]
    if len(after) < 2 or after[0].kind != "reply" or after[1].kind != "say":
        return False
    nxt = next((l for l in lines[at + 3:] if l.kind in ("turn", "ask")), None)
    return nxt is not None and nxt.kind == "turn" and nxt.given is not None and nxt.given_by == "ryan"


def helped_input(helped: dict[int, fixes.Helped]) -> list[dict]:
    """The helped turns as Claude is given them, in turn order, with the Mac's points (`claude._points`)."""
    return [{"차례": idx, "알려 준 사람": h.by, "알려 준 문장": h.given, "들린 말": h.heard, "짚을 것": _points(h.issues)}
            for idx, h in sorted(helped.items())]


def _from_given(rp: Roleplay, heard: str) -> tuple[str | None, Literal["sohee", "ryan"], bool, list[Issue]]:
    """The sentence my English turn was said from, who gave it, whether I followed it, and the words heard
    differently. His latest reply is the one I answer, also when his reply to my last turn failed (Claude down): the
    app's 「소희 찬스」 stays on it (`lastReply`). If a live `say` line follows it, the sentence he gave me is what I
    am compared with (`by="ryan"`, spec talk-say-it 4), also when Sohee's full sentence was shown on that reply; else
    Sohee's full sentence on it, once shown (`by="sohee"`), by the bounds of a roleplay's line (`Engine._attempt`).
    Either way not when a turn of mine after the reply was already said from a sentence. Those words are kept so the
    fixes do not take a transcription slip for my grammar (spec 9 「그 문장을 말하면」), but only those that sound
    close (`compare.sounds_close`; for Ryan's short sentence also one word left out, `compare.say_keep`): a word
    swapped or added is mine, not a mishearing to fix as 「X가 Y처럼 들렸어요」 (final review). Else, or far from
    it (my own words), a plain turn: None, "sohee", False, []."""
    plain: tuple[None, Literal["sohee"], bool, list[Issue]] = (None, "sohee", False, [])
    lines = live(rp)  # a dropped turn said from the sentence does not count: the turn said again is compared to it too
    at = next((i for i in range(len(lines) - 1, -1, -1)
               if lines[i].speaker == "ryan" and lines[i].kind == "reply"), None)
    if at is None:
        return plain
    say = lines[at + 1] if at + 1 < len(lines) and lines[at + 1].kind == "say" else None
    hint = lines[at].hint
    if say is not None:
        target, by, keep = say.text, "ryan", say_keep
    elif hint is not None and hint.full_shown:
        target, by, keep = hint.full, "sohee", sounds_close
    else:
        return plain
    if any(line.kind == "turn" and line.given is not None for line in lines[at + 1:]):
        return plain
    close = similarity(target, heard)
    if close < NEAR_MIN:
        return plain
    return target, by, close >= FOLLOW_MIN, find_issues(target, heard, limit=2, keep=keep)


class TalkEnded(Exception):
    """The talk was ended: it has its fix lines, so it takes no more turns."""


class TalkBusy(Exception):
    """A turn of the talk is running and Ryan's line is not saved yet, or the talk is being ended."""


class NoHint(Exception):
    """A step of Sohee chance asked before the one it follows: the line has no hint yet, or its full sentence was not
    shown yet (the app shows the steps in turn, spec 9)."""


class CannotDrop(Exception):
    """My turn cannot be dropped (spec talk-resay 3, 4); `code` names why. `not_last`: more than Ryan's reply to it
    follows it (a turn of mine). `hinted`: Sohee chance was used, or is being made, on his reply to it: using it took
    the turn as said."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class _Running:
    """A turn whose Ryan reply is being made (`Talks.running`): my line's number, the signal a drop sets to stop it
    (`_until`), and that turn's own `release` of the talk's busy guard."""

    idx: int
    stop: asyncio.Event
    release: Callable[[], None]


_END = object()  # `_until`: the events ran out


async def _until(stop: asyncio.Event, events: AsyncIterator[dict]) -> AsyncIterator[dict]:
    """`events` until `stop` is set (a drop, spec talk-resay 3 「만들던 답 버리기」). Each next event is waited for
    beside the signal; when the signal comes first that wait is cancelled, which ends `events` where it was:
    `Engine.speak`'s `finally` then stops reading Claude's text and making the sounds. Once the signal is set no
    event goes out and nothing more is asked of `events`."""
    halt = asyncio.create_task(stop.wait())
    nxt: asyncio.Future | None = None
    try:
        while not stop.is_set():
            nxt = asyncio.ensure_future(anext(events, _END))
            await asyncio.wait((nxt, halt), return_when=asyncio.FIRST_COMPLETED)
            if not nxt.done():
                return
            ev, nxt = nxt.result(), None
            if ev is _END or stop.is_set():
                return
            yield ev
    finally:
        halt.cancel()
        if nxt is not None:  # stopped, or cancelled itself, while it waited for the next event
            nxt.cancel()
            await asyncio.wait((nxt,))  # `events` can be closed only once it is not running
            if not nxt.cancelled():
                nxt.exception()  # retrieved: this ends on the stop or the cancel, not on what the event was
        await events.aclose()


class _Unheard(Exception):
    """The recording holds no turn; `code` names the error to send (`no_speech`, `too_long`)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Talks:
    def __init__(self, engine: Engine):
        self.engine = engine
        # talks with a turn running whose Ryan line is not saved yet; a drop of that turn's line releases it at once
        # (`drop`), so the turn said again is taken while the dropped one closes
        self.turning: set[str] = set()
        # the turn of each talk whose Ryan reply is being made, from my line saved to its last event: a drop of that
        # line stops it (spec talk-resay 3)
        self.running: dict[str, _Running] = {}
        # the rest of a cut-off reply still being made for 「🔊 듣기」, one task per line (`_mark_heard`)
        self.finishing: dict[tuple[str, int], asyncio.Task] = {}
        # talks being ended, one task per talk: a second 「대화 끝내기」 waits for the same Claude call
        self.ending: dict[str, asyncio.Task] = {}
        # hints being made, one task per Ryan line: a second 「소희 찬스」 waits for the same Claude call
        self.hinting: dict[tuple[str, int], asyncio.Task] = {}
        # a hint's full sentence's notes being made, one task per line, like `Engine.threes`
        self.hint_threes: dict[tuple[str, int], asyncio.Task] = {}

    async def create(self) -> Roleplay:
        """A new free talk that starts with Ryan's next first question. The turn is taken and kept in one go, so two
        asks at the same time get two questions."""
        store, voice = self.engine.store, self.engine.voice
        n = store.load_talk()
        opener = TALK_OPENERS[n % len(TALK_OPENERS)]
        store.save_talk(n + 1)
        try:
            audio = await voice.say(opener, "ryan", "english", urgent=True, check=True)
        except VoiceError:
            log.warning("could not make the sound of a first question")
            audio = voice.key("ryan", "english", opener)
        line = ScriptLine(idx=0, speaker="ryan", text=opener, kind="reply",
                          parts=[Said(text=opener, audio=audio)])
        rp = Roleplay(id=store.new_id(), created=datetime.now().isoformat(timespec="seconds"),
                      situation=TALK_FRAME.title_ko, frame=TALK_FRAME, lines=[line], kind="talk")
        store.save(rp)
        return rp

    def check_open(self, rp_id: str) -> Roleplay:
        """The talk, when it can take a turn now. NotFound: no such free talk. TalkEnded: it was ended. TalkBusy: a turn
        is running and Ryan's line is not saved yet, or the talk is being ended (a turn then would take the line number
        of the first fix line). The sentences kept from a deleted talk are not a talk to go on with."""
        rp = self.engine.load(rp_id)
        if rp.kind != "talk" or rp.kept:
            raise NotFound(rp_id)
        if any(line.kind == "fix" for line in rp.lines):
            raise TalkEnded(rp_id)
        if rp_id in self.turning or self._ending(rp_id) is not None:
            raise TalkBusy(rp_id)
        return rp

    def busy(self, rp_id: str) -> bool:
        """Whether a turn of the talk is running, Ryan's reply is still being made, or the talk is being ended."""
        return rp_id in self.turning or rp_id in self.running or self._ending(rp_id) is not None

    def _ending(self, rp_id: str) -> asyncio.Task | None:
        task = self.ending.get(rp_id)
        return task if task is not None and not task.done() else None

    async def end(self, rp_id: str, heard: int | None = None) -> dict:
        """「대화 끝내기」 (spec 6, 7): the fixes of my English turns as `fix` lines, each with the recording of the turn
        it fixes. `heard`: how many sentences of Ryan's last reply I heard (as in `turn`). Asked again, the same lines
        without Claude; two at once share one Claude call. NotFound: no such free talk. TalkBusy: a turn is running.
        ClaudeUnavailable: Claude could not pick the fixes; nothing is kept and the next end asks again."""
        rp = self.engine.load(rp_id)
        if rp.kind != "talk" or rp.kept:
            raise NotFound(rp_id)  # an ended talk is not refused, unlike `check_open`: it answers with its fixes
        if rp_id in self.turning:
            raise TalkBusy(rp_id)
        done = [line for line in rp.lines if line.kind == "fix"]
        if done:
            return self._end_body(rp, done)
        task = self._ending(rp_id)
        if task is None:  # no await since the checks: a turn sent now finds this task and is refused
            task = _keep(self.ending, rp_id, asyncio.create_task(self._end(rp_id, heard)))
        return await asyncio.shield(task)

    async def _end(self, rp_id: str, heard: int | None) -> dict:
        engine, voice = self.engine, self.engine.voice
        t0 = time.perf_counter()
        first_sound = 0.0
        rp = engine.load(rp_id)
        await self._mark_heard(rp, heard)
        last = ryan_turn_end(rp)
        if last is not None and last.speaker == "ryan" and last.kind == "reply" and last.parts:
            # the rest of Ryan's last reply and of the sentence it gave me to say, when their sounds are still being
            # made, waits behind the fixes' sounds (the voice leaves out those made)
            voice.demote([p.audio for p in [*last.parts, *_say_parts(rp, last)]])
        conversation, turns, helped = fix_input(rp)
        # no English turn of mine to fix (none, or only helped ones heard as the sentence): Claude is not asked (spec 6)
        found = (fixes.check(await engine.claude.fixes(conversation, helped_input(helped)), turns, helped)
                 if turns or helped else [])
        lines: list[ScriptLine] = []
        if found:
            async with engine.lock(rp_id):
                rp = engine.store.load(rp_id)
                lines = [line for line in rp.lines if line.kind == "fix"]
                added = not lines  # else made meanwhile: those stand
                if added:
                    lines = [ScriptLine(idx=len(rp.lines) + i, speaker="user", kind="fix", text=f.fixed,
                                        fix=Fix(of=f.of, said=f.said, why_ko=f.why_ko)) for i, f in enumerate(found)]
                    rp.lines.extend(lines)
                    engine.store.save(rp)
            if added:
                # the closing review opens on the first fix with Ryan's explanation, then its model sound: those two
                # first and urgent (spec 7 「기다림」); the rest, and every line's notes, are made behind
                first = lines[0]
                made: dict = {}
                # one quick call for all fixes, asked as the lines are made so it runs while the first sounds do
                picking = asyncio.create_task(engine.claude.chunks(
                    [{"sentence": line.text, "said": line.fix.said} for line in lines]))
                try:
                    try:
                        why = await voice.say(first.fix.why_ko, "ryan", "korean", urgent=True)
                        made["fix"] = first.fix.model_copy(update={"why_audio": why})
                        made["audio"] = await voice.say(first.text, "ryan", "english", urgent=True)
                        first_sound = time.perf_counter() - t0
                    except VoiceError:
                        log.info("first fix sound failed")  # made again behind, with the rest
                    picks = await self._fix_chunks(picking, len(lines))
                finally:
                    if not picking.done():  # a sound failed oddly or this was cancelled: no orphan call left running
                        picking.cancel()
                    elif not picking.cancelled():
                        picking.exception()  # seen, so a failed one is not reported as never retrieved
                if picks[0] is not None:
                    made["chunk"] = picks[0]
                if made:
                    await engine.update_line(rp_id, first.idx, first.text, **made)
                for line, pick in zip(lines[1:], picks[1:]):
                    if pick is not None:
                        await engine.update_line(rp_id, line.idx, line.text, chunk=pick)
                for line in lines:
                    engine.schedule(rp_id, line.idx)
        # the record as it is now, also with nothing to fix: a hint kept while Claude picked counts (`_end_body`)
        rp = engine.load(rp_id)
        lines = [line for line in rp.lines if line.kind == "fix"]
        # times and counts only, never what was said (REVIEW.md 「녹음 처리」)
        log.info("talk end %s fixes=%d first_fix_sound=%.2f total=%.2f", rp_id, len(lines), first_sound,
                 time.perf_counter() - t0)
        return self._end_body(rp, lines)

    def _end_body(self, rp: Roleplay, lines: list[ScriptLine]) -> dict:
        """The answer to `end`: each fix line with the recording of my last try at the turn it fixes (for 「🔊 내 녹음
        들어 보기」), or no lines and Ryan's 「고칠 곳을 찾지 못했어요」 (spec 7). `sohee`: how many Sohee chances I used,
        the hint and the full sentence each counted once on each of Ryan's replies (spec 9 「대화 끝」)."""
        sohee = sum(1 + line.hint.full_shown for line in live(rp)
                    if line.speaker == "ryan" and line.kind == "reply" and line.hint is not None)
        if not lines:
            return {"items": [], "say": self.engine.said("talk_no_fixes").model_dump(), "sohee": sohee}
        items = []
        for line in lines:
            tries = [a for a in rp.attempts.get(line.fix.of, []) if a.mode == "turn"]
            rec = {"rp_id": rp.id, "idx": line.fix.of, "n": tries[-1].n} if tries else None
            items.append({"line": line.model_dump(mode="json"), "rec": rec})
        return {"items": items, "say": None, "sohee": sohee}

    async def turn(self, rp_id: str, body: bytes, heard: int | None) -> AsyncIterator[dict]:
        """One turn of mine and Ryan's line after it. `heard`: how many sentences of Ryan's last reply I heard before I
        spoke (None: the app does not know, read as all). Sohee's sounds made ahead wait while it runs."""
        with self.engine._answering():
            async with contextlib.aclosing(self._turn(rp_id, body, heard)) as events:
                async for ev in events:
                    yield ev

    async def _turn(self, rp_id: str, body: bytes, heard: int | None) -> AsyncIterator[dict]:
        engine = self.engine
        try:
            rp = self.check_open(rp_id)
        except (TalkEnded, TalkBusy) as e:
            # the route's `check_open` answers these first, so only two requests at once get here. No fixed phrase
            # says them (`engine.error` would find none): the app shows its own words
            yield {"type": "error", "code": "ended" if isinstance(e, TalkEnded) else "busy", "say": None}
            return
        self.turning.add(rp_id)  # no await since the check: two turns sent together cannot both pass it
        held = True
        me: _Running | None = None

        def release() -> None:
            # as soon as Ryan's line is saved: while its sounds are still being made, the learner may cut them off and
            # send the next turn (spec 2), or when my line is dropped (`drop`). Only once, so a turn whose sounds end
            # late, or a dropped one, does not free the next one
            nonlocal held
            if held:
                held = False
                self.turning.discard(rp_id)

        try:
            t0 = time.perf_counter()
            timings: dict[str, float] = {}
            await self._mark_heard(rp, heard)
            idx = len(rp.lines)
            n, rec = engine.store.next_rec(rp_id, idx)
            rec.write_bytes(body)  # kept on the Mac (ADR-0004): Claude is given the text only
            try:
                shown, korean, korean_p, compared = await self._hear(rp_id, idx, n, rec)
            except _Unheard as e:
                yield engine.talk_error(e.code)  # no line is kept; the recording stays, as in a roleplay
                return
            timings["transcribed"] = time.perf_counter() - t0
            given, by, followed, issues = (None, "sohee", False, []) if korean else _from_given(rp, shown)
            await self._add(rp_id, ScriptLine(idx=idx, speaker="user", text=shown, kind="ask" if korean else "turn",
                                              given=given, given_by=by),
                            Attempt(n=n, mode="turn", heard=shown, followed=followed, issues=issues, say_ko="",
                                    audio=[], timings=timings, at=datetime.now().isoformat(timespec="seconds")))
            # from here a drop of my line stops this turn: the app may send it as soon as it has my line (spec
            # talk-resay 3). A dropped turn still closing leaves the next turn's record alone (`finally`)
            me = self.running[rp_id] = _Running(idx, asyncio.Event(), release)
            yield {"type": "heard", "text": shown, "n": n, "idx": idx, "korean": korean}

            ryan = idx + 1
            failed = False
            said: list[str] = []  # Ryan's text as it came, for the sounds to put behind when the turn is dropped
            found = SayFound()  # the sentence he gave me to say, once his text has ended
            cut: int | None = None  # how many of his pieces came before that sentence: the voice cut there

            async def reply_text() -> AsyncIterator[str]:
                # his text without the marker; the sentence after it starts a new sentence for the voice
                nonlocal cut
                got = 0
                async for piece in split_say(self._reply_text(rp_id), found):
                    if cut is None and isinstance(piece, sentences.NewSentence):
                        cut = got
                    got += 1
                    yield piece

            def voiced(text: str) -> list[Said]:
                return [Said(text=s, audio=engine.voice.key("ryan", "english", s)) for s in sentences.split(text)]

            async def saved(_: str) -> dict | None:
                # his reply line keeps the text before the marker and my `say` line the sentence after it; one that is
                # no sentence to say (empty, Korean) stays on his reply (spec talk-say-it 2). The parts are the
                # sentences `speak` voiced, cut at the marker, so 「🔊 듣기」 and a cut-off count use the same ones
                rest = _voiced(said, cut)[1] if found.say is None else ""
                if not found.lead and found.say is None and not rest.strip():
                    # only a marker (`>>`): an empty reply line would fail every later request to Claude
                    raise ClaudeUnavailable("empty")
                parts = voiced(found.lead) + voiced(rest)
                say = None
                if found.say is not None:
                    say_parts = voiced(found.say)
                    chunk = await self._say_chunk(found.say)
                    say = ScriptLine(idx=ryan + 1, speaker="user", text=found.say, kind="say", parts=say_parts,
                                     audio=say_parts[0].audio, chunk=chunk)
                async with engine.lock(rp_id):
                    rp = engine.store.load(rp_id)
                    if rp.lines[idx].dropped:
                        # dropped first: no Ryan line and no event (spec talk-resay 3). Not dropped, the turn still
                        # holds the talk, so no line came after mine and his takes the next number
                        return None
                    rp.lines.append(ScriptLine(idx=ryan, speaker="ryan", text=f"{found.lead} {rest}".strip(),
                                               kind="reply", parts=parts))
                    if say is not None:
                        rp.lines.append(say)
                    engine.store.save(rp)
                release()
                ev = {"type": "reply", "idx": ryan, "kind": "reply", "parts": [p.model_dump() for p in parts]}
                if say is not None:  # else the keys are as before
                    ev["say"] = {"idx": say.idx, "text": say.text, "parts": [p.model_dump() for p in say.parts]}
                    if say.chunk:
                        ev["say"]["chunk"] = say.chunk
                return ev

            # Ryan speaks from his first sentence while the rest is written (spec 4, 5: 2.8 s sooner than voicing
            # the whole reply). When Claude cannot answer, my line stays and Ryan's is not kept (spec 4)
            async with contextlib.aclosing(_until(me.stop, engine.speak(
                    reply_text(), said, [], timings, t0, lang="english", on_text_end=saved,
                    down=engine.talk_error("claude_unavailable", "claude_down")))) as events:
                async for ev in events:
                    if ev["type"] == "error":
                        # no Ryan line can be kept after it (`saved` runs only for a whole reply), so the talk is
                        # free as the app reads the error, not once the sentence already written is voiced (1-3 s):
                        # a quick 「대화 끝내기」 or next turn is not refused as busy. `_keep_timings` finds its own try
                        failed = True
                        release()
                    yield ev
            dropped = me.stop.is_set()
            if dropped:
                # its sentences not voiced yet wait behind the next reply's, like a cut-off reply's rest: there is one
                # voice worker (spec talk-resay 3 「만들던 답 버리기」). The voice leaves out those made. Cut at the
                # marker as the voice cut them, also when his text had not ended
                lead, rest = _voiced(said, cut)
                engine.voice.demote([engine.voice.key("ryan", "english", s)
                                     for s in [*sentences.split(lead), *sentences.split(rest)]])
            timings["total"] = time.perf_counter() - t0
            await self._keep_timings(rp_id, idx, n, timings)
            # times and counts only, never what was said (REVIEW.md 「녹음 처리」)
            same, known = ("-", "-") if compared is None else (f"{compared[0]:.2f}", f"{compared[1]:.2f}")
            log.info("talk %s/%d n=%d korean=%s korean_p=%.3f same_sound=%s known=%s helped=%s say=%s dropped=%s "
                     "transcribed=%.2f first_text=%.2f first_audio=%.2f total=%.2f", rp_id, idx, n, korean, korean_p,
                     same, known, given is not None, found.say is not None, dropped, timings["transcribed"],
                     timings.get("first_text", 0), timings.get("first_audio", 0), timings["total"])
            if not failed and not dropped:  # the app has left a dropped turn: it reads none of its events
                yield {"type": "done", "idx": ryan}
        finally:
            if me is not None and self.running.get(rp_id) is me:
                del self.running[rp_id]
            release()

    async def _mark_heard(self, rp: Roleplay, heard: int | None) -> None:
        """Marks how much of Ryan's last reply was heard when I cut it off, so his next reply knows (`messages`). The
        rest of its sounds are put behind the new reply's and still made, for 「🔊 듣기」 (spec 2). Heard to the end
        (or the count not known) marks nothing. A sentence it gave me to say is not counted (spec talk-say-it 2): its
        sound comes after the reply's and waits with the rest."""
        last = ryan_turn_end(rp)
        if (heard is None or last is None or last.speaker != "ryan" or last.kind != "reply" or not last.parts
                or heard >= len(last.parts)):
            return
        await self.engine.update_line(rp.id, last.idx, last.text, heard_upto=heard)
        rest = [*last.parts[heard:], *_say_parts(rp, last)]
        self.engine.voice.demote([p.audio for p in rest])
        key = (rp.id, last.idx)
        if key not in self.finishing:
            _keep(self.finishing, key, asyncio.create_task(self._finish(rest)))

    async def _finish(self, parts: list[Said]) -> None:
        """The sounds of a cut-off reply's rest that are not made yet, not urgent: after the new reply's."""
        voice = self.engine.voice
        for p in parts:
            if voice.path(p.audio).is_file():
                continue
            try:
                await voice.say(p.text, "ryan", "english", urgent=False)
            except VoiceError:
                log.info("cut reply sound failed")  # 「🔊 듣기」 skips it

    async def _hear(self, rp_id: str, idx: int, n: int, rec: Path) -> tuple[str, bool, float, tuple[float, float] | None]:
        """What I said, whether it was Korean, the probability whisper gave Korean, and when the two transcripts were
        compared, their same-sound share and the English one's share of dictionary words. Korean is Hangul in the English transcript, or that probability at
        `KOREAN_P` or more (a question whisper translated, spec 3); then it is heard again in Korean. Korean only by the
        probability needs Hangul from that second pass, else the English turn stands: Claude is not told English text
        is Korean. It also needs a Korean transcript that does not just write the English one's sounds (`mixed`, spec
        talk-polish 1) in mostly dictionary words: that is English said with a Korean accent, and the English transcript
        is what was said (romanized Korean has the same sounds but no English words).
        _Unheard: the recording holds no turn. The WAV is deleted after."""
        whisper = self.engine.whisper
        wav = self.engine.store.tmp_dir / f"{rp_id}-{idx}-{n}.wav"
        try:
            try:
                seconds = await audio.to_wav16k(rec, wav)
            except audio.AudioError:
                raise _Unheard("no_speech") from None
            if seconds > MAX_SECONDS:
                raise _Unheard("too_long")
            if not await audio.has_speech(wav):
                raise _Unheard("no_speech")
            # English only, no auto language (spec 3): with the probability still 0.58 s sooner than English then
            # auto language, and auto took 1 in 4 to 1 in 3 of my English for Korean
            heard, korean_p = await whisper.transcribe_english(wav)
            hangul = bool(HANGUL.search(heard))
            korean = hangul or korean_p >= KOREAN_P
            shown, compared = heard, None
            if korean:
                # Korean said with 「말하기」: heard again in Korean
                try:
                    again = await whisper.transcribe(wav, "ko")
                except WhisperError as e:
                    # the English transcript is shown instead; the error carries its type name only
                    log.info("korean transcription failed: %s", e)
                    korean = hangul
                else:
                    english = False
                    if not hangul and HANGUL.search(again):
                        compared = (mixed.same_sound(heard, again), mixed.known_share(heard))
                        english = compared[0] >= mixed.SAME_SOUND and compared[1] > mixed.KNOWN_MIN
                    if hangul or (HANGUL.search(again) and not english):
                        shown = again
                    else:
                        korean = False
        finally:
            wav.unlink(missing_ok=True)
        if not (words(shown) or HANGUL.search(shown)):
            raise _Unheard("no_speech")
        return shown, korean, korean_p, compared

    async def _reply_text(self, rp_id: str) -> AsyncIterator[str]:
        """Ryan's reply from Claude, given the talk so far as turns (spec 4). No text at all is Claude not answering."""
        got = ""
        async for piece in self.engine.claude.talk(messages(self.engine.load(rp_id))):
            got += piece
            yield piece
        if not got.strip():
            raise ClaudeUnavailable("empty")

    async def _fix_chunks(self, task: asyncio.Task, n: int) -> list[str | None]:
        """The key chunks of the closing fixes, in order, or `n` Nones: any failure or a wait over `FIX_EXTRA_WAIT` gives
        none (a late task is cancelled, so nothing comes to the record later). Only times and counts are logged."""
        t0 = time.perf_counter()
        picks: list[str | None] = [None] * n
        try:
            got = await asyncio.wait_for(asyncio.shield(task), FIX_EXTRA_WAIT)
            if len(got) == n:
                picks = list(got)
        except Exception:  # TimeoutError too
            pass
        if not task.done():
            task.cancel()
        elif not task.cancelled():
            task.exception()  # seen, so a failed one is not reported as never retrieved
        log.info("fix chunks found=%d of %d %.2f", sum(p is not None for p in picks), n, time.perf_counter() - t0)
        return picks

    async def _say_chunk(self, sentence: str) -> str | None:
        """The key chunk of Ryan's say-it sentence, or None: any failure or a wait over `SAY_WAIT` gives none, and the
        box comes as before. Only times and whether one was found are logged, never the sentence."""
        t0 = time.perf_counter()
        chunk = None
        try:
            got = await asyncio.wait_for(self.engine.claude.chunks([{"sentence": sentence, "said": None}]), SAY_WAIT)
            chunk = got[0] if got else None
        except Exception:  # TimeoutError too
            pass
        log.info("say chunk found=%s %.2f", chunk is not None, time.perf_counter() - t0)
        return chunk

    async def _add(self, rp_id: str, line: ScriptLine, attempt: Attempt | None = None) -> None:
        """Adds a line, and my try on it, to the record as it is now."""
        async with self.engine.lock(rp_id):
            rp = self.engine.store.load(rp_id)
            rp.lines.append(line)
            if attempt is not None:
                rp.attempts.setdefault(line.idx, []).append(attempt)
            self.engine.store.save(rp)

    async def _keep_timings(self, rp_id: str, idx: int, n: int, timings: dict[str, float]) -> None:
        """The turn's times, once Ryan's sounds are sent, on its try only: the next turn may have added lines since."""
        async with self.engine.lock(rp_id):
            rp = self.engine.store.load(rp_id)
            for a in rp.attempts.get(idx, []):
                if a.n == n:
                    a.timings = dict(timings)
            self.engine.store.save(rp)

    async def drop(self, rp_id: str, idx: int) -> None:
        """「↻ 다시 말하기」 (spec talk-resay 3): my turn at `idx` and Ryan's reply to it (with the sentence it gave me to
        say, spec talk-say-it 2) marked dropped, kept in the record with their numbers so a late answer, interpretation
        or hint of theirs never lands on a new turn. When that turn's reply is still being made it stops, and the talk
        takes the next turn at once, not when the reply has closed; its sounds not made yet go behind the next
        reply's. Dropped already (the app sent it again): the same, with nothing changed. NotFound: no such free talk,
        or that line is not my turn. TalkEnded: the talk was ended. TalkBusy: it is being ended. CannotDrop: not my
        last turn, or Sohee chance on Ryan's reply to it (spec 4). The app shows no 「다시 말하기」 then, so these come
        only when the two disagree."""
        engine = self.engine
        if engine.load(rp_id).kind != "talk":  # before the lock, so an unknown id makes none
            raise NotFound(rp_id)
        async with engine.lock(rp_id):  # with the reply's save (`_turn`), so one of the two sees the other
            rp = engine.store.load(rp_id)
            if not 0 <= idx < len(rp.lines):
                raise NotFound(f"{rp_id}/{idx}")
            line = rp.lines[idx]
            if line.speaker != "user" or line.kind not in ("turn", "ask"):
                raise NotFound(f"{rp_id}/{idx}")
            if line.dropped:
                return
            if any(l.kind == "fix" for l in rp.lines):
                raise TalkEnded(rp_id)
            if self._ending(rp_id) is not None:
                raise TalkBusy(rp_id)  # Claude is picking the fixes from the talk with this turn in it
            after = [l for l in rp.lines[idx + 1:] if not l.dropped]
            reply = after[0] if after and after[0].speaker == "ryan" and after[0].kind == "reply" else None
            # after it: nothing, or Ryan's reply to it only (and the sentence it gave me to say)
            end = ryan_turn_end(rp).idx  # my turn is not dropped, so there is one
            if end != idx and (reply is None or end != reply.idx):
                raise CannotDrop("not_last")
            if reply is not None and (reply.hint is not None or self._hinting(rp_id, reply.idx)):
                raise CannotDrop("hinted")
            gone = [i for i in range(idx, len(rp.lines)) if not rp.lines[i].dropped]
            for i in gone:
                rp.lines[i] = rp.lines[i].model_copy(update={"dropped": True})
            engine.store.save(rp)
            running = self.running.get(rp_id)
            stopped = running is not None and running.idx == idx
            if stopped:
                running.stop.set()
                running.release()  # the turn said again is taken now, while this one closes (spec 3 「다음 차례」)
        sounds = [p.audio for i in gone for p in rp.lines[i].parts or []]
        if sounds:
            # Ryan's reply saved already: its sounds, and its sentence for me to say, may still be being made (spec 3
            # 「만들던 답 버리기」)
            engine.voice.demote(sounds)
        # times and counts only, never what was said (REVIEW.md 「녹음 처리」)
        log.info("talk drop %s/%d lines=%d running=%s", rp_id, idx, len(gone), stopped)

    def _hinting(self, rp_id: str, idx: int) -> bool:
        """A hint on Ryan's reply at `idx` is being made (「소희 찬스」 pressed, spec talk-resay 4)."""
        task = self.hinting.get((rp_id, idx))
        return task is not None and not task.done()

    # --- Sohee chance (spec 9) ------------------------------------------------------------------------------------

    def _reply(self, rp_id: str, idx: int) -> tuple[Roleplay, ScriptLine]:
        """The free talk and Ryan's reply at `idx`. NotFound: no such free talk, or that line is not his reply (my turn,
        a fix, an old record's fixed `help` line), or it was dropped (spec talk-resay 3): a tap on its old bubble before
        the redraw makes no hint for it."""
        rp = self.engine.load(rp_id)
        if rp.kind != "talk" or not 0 <= idx < len(rp.lines):
            raise NotFound(f"{rp_id}/{idx}")
        line = rp.lines[idx]
        if line.speaker != "ryan" or line.kind != "reply" or line.dropped:
            raise NotFound(f"{rp_id}/{idx}")
        return rp, line

    def _hint(self, rp_id: str, idx: int, full: bool = False) -> tuple[Roleplay, Hint]:
        """The talk and the hint on Ryan's reply at `idx`. NoHint: none yet, or `full` and its full sentence was not
        shown yet."""
        rp, line = self._reply(rp_id, idx)
        if line.hint is None or (full and not line.hint.full_shown):
            raise NoHint(f"{rp_id}/{idx}")
        return rp, line.hint

    async def hint(self, rp_id: str, idx: int) -> Hint:
        """「소희 찬스」 on Ryan's reply at `idx`: made when first asked and kept on the line, so asked again (or the talk
        opened again) it is not made again. Two asks at once share one Claude call. NotFound: not his reply in a free
        talk. ClaudeUnavailable: nothing is kept and the next ask tries again."""
        rp, line = self._reply(rp_id, idx)
        nxt = rp.lines[idx + 1] if idx + 1 < len(rp.lines) else None
        if nxt is not None and nxt.kind == "say" and not nxt.dropped:
            raise NoHint(f"{rp_id}/{idx}")  # Ryan gave the sentence: Sohee has nothing to add (spec talk-say-it 3)
        if line.hint is not None:
            return line.hint
        task = self.hinting.get((rp_id, idx))
        if task is None or task.done():
            task = _keep(self.hinting, (rp_id, idx), asyncio.create_task(self._make_hint(rp_id, idx)))
        return await asyncio.shield(task)

    async def _make_hint(self, rp_id: str, idx: int) -> Hint:
        t0 = time.perf_counter()
        rp, line = self._reply(rp_id, idx)
        hint = await self.engine.claude.hint(hints.conversation(rp, idx), line.text)
        await self.engine.update_line(rp_id, idx, line.text, hint=hint)
        # times and counts only, never what was said (REVIEW.md 「녹음 처리」)
        log.info("hint %s/%d starters=%d total=%.2f", rp_id, idx, len(hint.starters), time.perf_counter() - t0)
        return hint

    async def _keep_hint(self, rp_id: str, idx: int, **changes) -> None:
        """Changes the line's hint as it is now: its sound, 「전체 문장 보기」 and the notes may be asked at once, and
        each keeps the others' changes."""
        async with self.engine.lock(rp_id):
            rp = self.engine.store.load(rp_id)
            line = rp.lines[idx]
            rp.lines[idx] = line.model_copy(update={"hint": line.hint.model_copy(update=changes)})
            self.engine.store.save(rp)

    async def hint_audio(self, rp_id: str, idx: int) -> str:
        """Sohee saying the hint's Korean line and 「이렇게 시작해 보세요.」 in one sound, made when first asked and kept.
        Urgent, since the learner waits, and heard back, like her interpretation (`Engine.ko_audio`)."""
        _, hint = self._hint(rp_id, idx)
        voice = self.engine.voice
        if hint.audio is not None and voice.path(hint.audio).is_file():
            return hint.audio
        with self.engine.making_sound(rp_id):  # deleting the talk waits for it (spec talk-history 6)
            key = await voice.say(f"{hint.meaning_ko} {SOHEE_PHRASES['hint_start']}", "sohee", "korean", urgent=True,
                                  check=True)
            await self._keep_hint(rp_id, idx, audio=key)
        return key

    async def show_full(self, rp_id: str, idx: int) -> dict:
        """「전체 문장 보기」: the full sentence and Sohee's 「이렇게 말해 봐요.」 (made ahead, `Engine.warm`). Marked on
        the line, for the count at the end; the first step's answer never has it."""
        _, hint = self._hint(rp_id, idx)
        if not hint.full_shown:
            await self._keep_hint(rp_id, idx, full_shown=True)
        phrase = SOHEE_PHRASES["hint_full"]
        said = Said(text=phrase, audio=self.engine.voice.key("sohee", "korean", phrase))
        return {"text": hint.full, "say": said.model_dump()}

    async def hint_sound(self, rp_id: str, idx: int, n: int) -> str:
        """Ryan's English model sound of an opener (`n` below their count) or of the full sentence (`n` their count,
        once shown): Ryan's voice, since Sohee's would make a Korean accent the model (spec 9 「소리」). NotFound: no
        such sound."""
        _, hint = self._hint(rp_id, idx)
        if n < len(hint.starters):
            text = hint.starters[n]
        elif n == len(hint.starters):
            if not hint.full_shown:
                raise NoHint(f"{rp_id}/{idx}")
            text = hint.full
        else:
            raise NotFound(f"{rp_id}/{idx}/{n}")
        with self.engine.making_sound(rp_id):  # deleting the talk waits for it (spec talk-history 6)
            return await self.engine.voice.say(text, "ryan", "english", urgent=True)

    async def hint_three(self, rp_id: str, idx: int) -> ThreeLine:
        """The full sentence's notes (「읽는 법 보기」), made when first asked and kept, once it was shown. Two asks at
        once share one Claude call."""
        _, hint = self._hint(rp_id, idx, full=True)
        if hint.full_three is not None:
            return hint.full_three
        task = self.hint_threes.get((rp_id, idx))
        if task is None or task.done():
            task = _keep(self.hint_threes, (rp_id, idx), asyncio.create_task(self._make_hint_three(rp_id, idx)))
        return await asyncio.shield(task)

    async def _make_hint_three(self, rp_id: str, idx: int) -> ThreeLine:
        rp, hint = self._hint(rp_id, idx, full=True)
        async with self.engine.sem:
            three = await self.engine.claude.annotate(hint.full, self.engine.context(rp, idx))
        await self._keep_hint(rp_id, idx, full_three=three)
        return three
