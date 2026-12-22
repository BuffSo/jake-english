"""Data shapes shared by the server and the app (contract/ holds JSON examples)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, SerializerFunctionWrapHandler, model_serializer

Mark = Literal["s", "w", "n"]  # s: strong (bold dark orange on screen), w: small gray (weak), n: as is


class Syllable(BaseModel):
    en: str
    ko: str
    m: Mark
    hi: str = ""  # only when m == "s": the one Hangul letter in ko to highlight


class Word(BaseModel):
    syl: list[Syllable]
    emph: bool = False  # stressed for meaning, skipped by the dictionary check
    link: bool = False  # Korean joins the next word without a space


class ThreeLine(BaseModel):
    words: list[Word]
    reading: str  # [[...]] marks a pronunciation, shown as 「...」


class Frame(BaseModel):
    """The situation's basic frame (who, where, what), in Korean."""

    title_ko: str
    user_role_ko: str
    ryan_role_ko: str
    place_ko: str
    goal_ko: str


class Said(BaseModel):
    text: str
    audio: str


Speaker = Literal["ryan", "user"]
Draft = list[tuple[Speaker, str]]

# script: a roleplay's line. reply: Ryan's English line (in a free talk also the first question); in records from before
# 2026-11-07 it is also Ryan's in-role answer to something said differently from the line. The rest are free talk only
# (spec free-talk-design 2): turn is my English turn, ask my Korean turn, help Ryan's fixed English line after it
# (only in records from before PR 2; no longer made, skipped when read), and fix the corrected sentence (said by `user`) that the closing 「대화 돌아보기」
# shows. say is the sentence Ryan gave me to say at the end of his reply, kept right after that reply (said by `user`,
# like fix; docs/superpowers/specs/2026-12-19-talk-say-it-design.md 2): it goes with the reply wherever the talk is
# read.
LineKind = Literal["script", "reply", "turn", "ask", "help", "fix", "say"]


class Fix(BaseModel):
    """What the closing review says about one of my English turns (spec free-talk-design 2). The line's `text` is the
    corrected sentence and its `audio` the model sound of it."""

    of: int  # the line number of my turn that was corrected
    said: str  # the one sentence of that turn that had the problem, as it was heard
    why_ko: str  # Ryan's explanation in Korean, with the sound list's explanation when a mispronunciation is guessed
    why_audio: str | None = None  # sound key of Ryan saying why_ko in Korean


class Hint(BaseModel):
    """Sohee chance on one of Ryan's free-talk replies (spec free-talk-design 9), made once and kept on his line. The
    hint routes give `full` only from 「전체 문장 보기」 on (`full_shown`), which the end of the talk also counts."""

    meaning_ko: str  # what Ryan asks, in one Korean line
    starters: list[str]  # two or three English openers ending in …
    full: str  # one short answer that starts with a starter
    audio: str | None = None  # sound key of Sohee saying meaning_ko and 「이렇게 시작해 보세요.」
    full_shown: bool = False
    full_three: ThreeLine | None = None  # the full sentence's notes, made when asked


class ScriptLine(BaseModel):
    idx: int
    speaker: Speaker
    text: str
    kind: LineKind = "script"
    three: ThreeLine | None = None
    audio: str | None = None  # sound key (sha256 hex) of Ryan reading the line
    # Sohee's Korean for the line and the sound key of her saying it (spec korean-translation 5): made when asked, but a
    # list pick's lines start with the Korean written in the repository and their sound is made ahead (todo 13)
    ko: str | None = None
    ko_audio: str | None = None
    # free talk only (spec free-talk-design 2, 8): Ryan's answer sentence by sentence with the sound of each
    parts: list[Said] | None = None
    # how many sentences of the answer were heard when I cut it off; None when heard to the end
    heard_upto: int | None = None
    fix: Fix | None = None
    # the stretch of `text` to paint as the key chunk (spec key-chunk-design 3), the sentence's own letters; only a
    # sentence to say and a corrected sentence have it
    chunk: str | None = None
    hint: Hint | None = None  # free talk only, on Ryan's reply: Sohee chance (spec free-talk-design 9)
    # free talk only, on my English turn said from a full sentence given on Ryan's reply right before it: Sohee
    # chance's full sentence (spec free-talk-design 9 「그 문장을 말하면」) or Ryan's `say` sentence (`given_by`).
    # Left out of the line's JSON when None, so the contract's line keys (and the app's, which never reads it) stay as they were
    given: str | None = None
    # who gave `given`: Sohee's full sentence or Ryan's `say` line (spec talk-say-it 4). Left out of the JSON when
    # "sohee", so the lines from before and the contract's line keys stay as they were
    given_by: Literal["sohee", "ryan"] = "sohee"
    # a turn of mine I said again, and Ryan's reply after it, are marked instead of deleted so line numbers are never
    # reused (docs/superpowers/specs/2026-11-09-talk-resay-design.md 3 「기록」). Left out of the JSON when False, so
    # the contract's line keys stay as they were
    dropped: bool = False

    @model_serializer(mode="wrap")
    def _leave_out_no_given(self, handler: SerializerFunctionWrapHandler) -> dict:
        out = handler(self)
        if self.given is None:
            out.pop("given", None)
        if self.given_by == "sohee":
            out.pop("given_by", None)
        if not self.dropped:
            out.pop("dropped", None)
        if self.chunk is None:
            out.pop("chunk", None)
        return out


class Issue(BaseModel):
    """One place the transcript differs from the line (spec 「평가」 3)."""

    target: str  # the line's words here, joined by spaces; "" when words were added
    heard: str  # what was heard instead; "" when the line's words were not heard
    sound: tuple[str, str] | None = None  # (line phoneme, heard phoneme), only for a sound on the sound list
    explain: str = ""  # that sound's explanation from the list


# turn: the roleplay's first try at a line; retry: 「다시 해 보기」 inside the roleplay; practice: the learner's lines
# again after the roleplay (spec roleplay-practice 4); shadow: following Ryan's lines after the roleplay (5)
Mode = Literal["turn", "retry", "practice", "shadow"]


class Attempt(BaseModel):
    n: int
    mode: Mode
    heard: str
    followed: bool
    issues: list[Issue]
    say_ko: str
    audio: list[str]
    timings: dict[str, float]
    # when it was recorded, ISO to the second; None on tries made before 2026-11-07 (ADR-0011)
    at: str | None = None
    # the line was not followed and teacher Ryan answered: not a turn, kept out of the end screen, the conversation
    # and the past-situation list (spec offscript-aside 6). Absent on tries from before 2026-11-07.
    aside: bool = False


class Roleplay(BaseModel):
    id: str
    created: str
    situation: str
    frame: Frame
    lines: list[ScriptLine]
    attempts: dict[int, list[Attempt]] = {}
    pos: int = 0
    # the first roleplay of its group when made by 「이 상황 다시 하기」 or by picking the same list line again;
    # None on that first one (ADR-0011, ADR-0013)
    origin: str | None = None
    # the situation topic's id (je_server.topics); None on roleplays made before topics, read as "other"
    # (spec situation-topics 7)
    topic: str | None = None
    # the list line's id (je_server.topics) when picked from a topic's list; runs of one pick share one group
    # (spec fixed-list-scripts 5, ADR-0013). None on other roleplays and on records from before.
    pick: str | None = None
    # a free talk has no script and stays out of the past-situation list, resuming, recent situations and copying;
    # records from before free talk are roleplays
    kind: Literal["roleplay", "talk"] = "roleplay"
    # a free talk's name, by Ryan or by me (spec talk-history 3, 4); `frame.title_ko` stays as it is
    name: str | None = None
    # the record holding only the saved sentences of a deleted talk (spec talk-history 7): its lines do not follow
    # one another, and it stays out of the past talks list
    kept: bool = False

    @model_serializer(mode="wrap")
    def _leave_out_empty(self, handler: SerializerFunctionWrapHandler) -> dict:
        # left out of the JSON when empty, so the contract's record keys stay as they were
        out = handler(self)
        if self.name is None:
            out.pop("name", None)
        if not self.kept:
            out.pop("kept", None)
        return out


class Saved(BaseModel):
    """A sentence the learner saved to practise (spec review-practice 5). The line's words, speaker and situation
    are read from the roleplay, not kept twice (ADR-0011)."""

    key: str  # sentence_key of the line's text: one entry per sentence
    rp_id: str
    idx: int
    at: str  # when it was saved, ISO to the second
