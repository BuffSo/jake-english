"""Whether a free-talk turn heard as Korean was English said with a Korean accent (spec
docs/superpowers/specs/2026-12-01-talk-polish-design.md 1).

A turn whose English transcript has no Hangul is still taken for Korean when whisper gives Korean a probability of
0.98 or more (`talk.KOREAN_P`), and is heard again in Korean. 2026-12-01 an English answer ending in a Korean dish
came out like that: the English transcript was what the learner meant, and the Korean one wrote the English words in
Hangul by their sound, so the turn was kept as a Korean ask and left out of the fixes. Here both transcripts are turned
into Hangul sounds (English words by their CMUdict reading, `hangul.reading`; words it lacks, as whisper writes Korean
words in the Revised Romanization, by `romanized`) and their letters (jamo) matched.

`same_sound` is the smaller of the two shares of matched letters; `known_share` keeps out romanized Korean. Real Korean
turns heard again this way (17 of the learner's recordings) were at most 0.41, a short question on an English phrase;
made-up Korean ones under 0.29; English said with a Korean accent 0.75-0.97 (made up) and 0.83 (the real turn); real
English the probability had left English 0.85 and 0.88. The bar was 0.6 at first; the PR #89 reviews made up Korean
questions quoting a long English phrase at 0.62 and 0.65, so `SAME_SOUND` is 0.7, below the lowest English (0.75). Both
shares count: one English word whisper kept from a long Korean sentence leaves the Korean share low, a translation that
adds words leaves the English share low.
"""
from __future__ import annotations

import difflib
import re

from . import cmu, hangul

SAME_SOUND = 0.7
# Korean whisper wrote in romanization instead of translating matches the Korean pass letter for letter (Jal
# moreugesseoyo. and 잘 모르겠어요. are 0.93, final review), so English also needs English words: more than half of the
# English transcript's words in CMUdict. The real turn of 2026-12-01 had 3 of 5 (its dish not in it), made-up accented
# English 4 of 5 or more; romanized Korean 0, or 1 of 2 (Ne, majayo.).
KNOWN_MIN = 0.5

LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
PIECE = re.compile(r"[A-Za-z][A-Za-z'’]*|[^A-Za-z]+")
SYLLABLE = re.compile(r"[가-힣]")
# matched runs of one letter are left out: a lone ㅏ or ㅇ is in nearly any two Korean texts
MIN_RUN = 2

# Revised Romanization read back, roughly: vowels longest first; a y left alone (an English spelling) is ㅣ
VOWELS = (("yae", "ㅒ"), ("yeo", "ㅕ"), ("wae", "ㅙ"), ("ae", "ㅐ"), ("ya", "ㅑ"), ("eo", "ㅓ"), ("ye", "ㅖ"),
          ("wa", "ㅘ"), ("oe", "ㅚ"), ("yo", "ㅛ"), ("wo", "ㅝ"), ("we", "ㅞ"), ("wi", "ㅟ"), ("wu", "ㅜ"), ("yu", "ㅠ"),
          ("eu", "ㅡ"), ("ui", "ㅢ"), ("a", "ㅏ"), ("e", "ㅔ"), ("i", "ㅣ"), ("o", "ㅗ"), ("u", "ㅜ"), ("y", "ㅣ"))
INITIAL = {"kk": "ㄲ", "tt": "ㄸ", "pp": "ㅃ", "ss": "ㅆ", "jj": "ㅉ", "ch": "ㅊ", "sh": "ㅅ", "g": "ㄱ", "k": "ㅋ",
           "c": "ㅋ", "q": "ㅋ", "n": "ㄴ", "d": "ㄷ", "t": "ㅌ", "r": "ㄹ", "l": "ㄹ", "m": "ㅁ", "b": "ㅂ", "p": "ㅍ",
           "f": "ㅍ", "v": "ㅂ", "s": "ㅅ", "j": "ㅈ", "z": "ㅈ", "h": "ㅎ", "x": "ㅅ"}
FINAL = {"ng": "ㅇ", "k": "ㄱ", "g": "ㄱ", "n": "ㄴ", "t": "ㅅ", "d": "ㄷ", "l": "ㄹ", "r": "ㄹ", "m": "ㅁ", "p": "ㅂ",
         "b": "ㅂ"}
# a w or y before a vowel belongs to it (gwa, yeo): a consonant run stops before such a w (it once took the w, and gwa
# was read 아, PR #89 review); otherwise letters split into vowel and consonant runs
RUNS = re.compile(r"((?:[wy](?=[aeiou]))?[aeiouy]+)|((?:(?!w[aeiou])[^aeiouy])+)")


def romanized(word: str) -> str:
    """Hangul for a romanized Korean word (japchae 잡채, Jeonju 전주), roughly: the consonants before a vowel are its
    initial, and what is left of them closes the syllable before. "" when there is no vowel."""
    letters = re.sub(r"[^a-z]", "", word.lower())
    syllables: list[list[str]] = []  # [initial, medial, final], as `hangul._compose` takes them
    pending = ""
    for m in RUNS.finditer(letters):
        vowels, consonants = m.group(1), m.group(2)
        if consonants is not None:
            pending += consonants
            continue
        initial = next((pending[-n:] for n in (2, 1) if len(pending) >= n and pending[-n:] in INITIAL), "")
        rest = pending[: len(pending) - len(initial)]
        if rest in FINAL and syllables and not syllables[-1][2]:
            syllables[-1][2] = FINAL[rest]
        pending = ""
        i = 0
        while i < len(vowels):
            # every letter a vowel run can hold starts one of VOWELS; a letter that does not is skipped, never raised on
            v, medial = next(((v, med) for v, med in VOWELS if vowels.startswith(v, i)), (vowels[i], ""))
            if medial:
                syllables.append([INITIAL[initial] if initial else "ㅇ", medial, ""])
                initial = ""
            i += len(v)
    if pending and syllables and not syllables[-1][2]:
        final = next((pending[:n] for n in (2, 1) if pending[:n] in FINAL), None)
        if final is not None:
            syllables[-1][2] = FINAL[final]
    return hangul._compose(syllables) if syllables else ""


def _reading(word: str) -> str:
    try:
        said = hangul.reading(word)
    except (KeyError, ValueError, IndexError):  # a hole in the rules: the romanized reading stands in
        said = None
    return said or romanized(word)


def sounds(text: str) -> str:
    """The Hangul sounds of a text: its Hangul syllables as they are, its Latin words read; the rest left out."""
    return "".join(_reading(p) if LATIN_WORD.fullmatch(p) else "".join(SYLLABLE.findall(p))
                   for p in PIECE.findall(text))


def _letters(text: str) -> list[str]:
    out: list[str] = []
    for ch in text:
        code = ord(ch) - 0xAC00
        out += [hangul.INITIALS[code // 588], hangul.MEDIALS[code % 588 // 28]]
        if code % 28:
            out.append(hangul.FINALS[code % 28])
    return out


def known_share(english: str) -> float:
    """The share of the English transcript's words that CMUdict has. 0.0 when it has no words."""
    words = LATIN_WORD.findall(english)
    return sum(bool(cmu.prons(w)) for w in words) / len(words) if words else 0.0


def same_sound(english: str, korean: str) -> float:
    """The share of letters the two transcripts' sounds have in common: the smaller of the English one's and the Korean
    one's. 0.0 when either has no sounds."""
    a, b = _letters(sounds(english)), _letters(sounds(korean))
    if not a or not b:
        return 0.0
    blocks = difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
    matched = sum(block.size for block in blocks if block.size >= MIN_RUN)
    return min(matched / len(a), matched / len(b))
