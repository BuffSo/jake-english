"""The key chunk of a sentence Ryan gives (spec key-chunk-design 1): one stretch of 2 to 6 words the learner can use in
other talks. Claude picks it; the Mac only checks that it is really in the sentence and cuts it from the sentence's own
letters, so a wrong pick shows no chunk instead of a wrong one."""
from __future__ import annotations

import re

MIN_WORDS = 2
MAX_WORDS = 6
_END_MARKS = ".,!?;:"
_SENTENCE_END = re.compile(r"[.?!]\s")  # inside a chunk it means the chunk crosses two sentences


def _fold(text: str) -> str:
    return text.replace("’", "'").lower()


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch in "'’"


def check(sentence: str, chunk: str | None) -> str | None:
    """The chunk as it is written in `sentence`, or None when it does not fit: not found at word edges, fewer than
    MIN_WORDS or more than MAX_WORDS words, the whole sentence, across a sentence end, or not the first place those
    letters occur in the sentence. Spaces around it, end marks, ’ against ' and
    capitals are ignored when looking for it."""
    if not chunk:
        return None
    want = _fold(chunk).strip().rstrip(_END_MARKS).strip()
    if not want:
        return None
    if _SENTENCE_END.search(want):
        return None
    folded = _fold(sentence)
    if len(folded) != len(sentence):  # a letter whose lower case is longer: positions would not match
        return None
    if want == folded.strip().rstrip(_END_MARKS).strip():
        return None
    start = folded.find(want)
    while start != -1:
        end = start + len(want)
        before_ok = start == 0 or not _is_word_char(sentence[start - 1])
        after_ok = end == len(sentence) or not _is_word_char(sentence[end])
        if before_ok and after_ok:
            piece = sentence[start:end]
            # the app paints the first exact occurrence of the letters (`chunkPieces`), even inside a word: give a piece
            # only when that is this place, so both paint the same words
            if sentence.find(piece) != start:
                return None
            return piece if MIN_WORDS <= len(piece.split()) <= MAX_WORDS else None
        start = folded.find(want, start + 1)
    return None
