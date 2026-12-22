"""Measure how the quick model picks the key chunk of a sentence (real Claude API, costs cents; spec
key-chunk-design 「확인 방법」).

Every sentence below is invented, so the output may be printed and quoted. Each call goes through the server's own
`Claude.chunks` (`CHUNK_SYSTEM`, `CHUNK_SCHEMA`, the request body, the live options, then `chunks.check`), one sentence
per call as the say-it sentence does in production; a fixed sentence carries what the learner said, as `fix.said`
does. (Production sends all of a talk's fixed sentences in one call; here each is its own call, so a fixed sentence's
time is a little under the real one.) A counting client around the API client reads the token usage the answer came
with, and the model's raw pick before the check.

Per sentence: the chunk the check kept, the time, the tokens. Then the totals the pass bar is read from:
- chunk expected: the share that passed `chunks.check` (bar: more than 9 in 10)
- content words highlighted: a chunk holding a word the case lists as that day's content (bar: at most 1 in 30)
- no chunk expected: the share where a chunk was kept anyway (bar: at most 2 in 30)
- time: median, slowest, calls over the say-it wait `SAY_WAIT` (1.5 s)
Whether a chunk is also usable in other talks is judged by reading the output.

Money: Haiku is a fraction of a cent for 30 calls; 3 runs of the 30 cases is 90 calls, a few cents (real API credit,
outside the subscription). Say so before running (AGENTS.md). `--once` calls the first case once, to measure the
tokens of one call and estimate the whole run first.

    uv run python scripts/compare_chunk_models.py --once
    uv run python scripts/compare_chunk_models.py --runs 3 [--model haiku]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS.parent))  # the server package, as in the other scripts
sys.path.insert(0, str(SCRIPTS))

import anthropic  # noqa: E402

import check_jake_recommend as cjr  # noqa: E402
from je_server.claude import QUICKS, Claude  # noqa: E402
from je_server.config import load_settings  # noqa: E402
from je_server.prompts import CHUNK_SCHEMA, CHUNK_SYSTEM  # noqa: E402,F401  (the prompt that ships)
from je_server.talk import SAY_WAIT  # noqa: E402

# $ per million tokens in/out: check_jake_recommend's table, the one the other comparison scripts use
PRICE = cjr.PRICE


@dataclass(frozen=True)
class Case:
    kind: str                    # "say" (a chunk expected), "fix" (a chunk expected, with `said`), "none" (no chunk)
    sentence: str
    said: str | None = None      # what the learner said, for a fixed sentence
    content: tuple[str, ...] = ()  # words of this talk only: a chunk holding one of them is a miss


def _say(sentence: str, *content: str) -> Case:
    return Case("say", sentence, None, content)


def _fix(said: str, sentence: str, *content: str) -> Case:
    return Case("fix", sentence, said, content)


CASES: list[Case] = [
    _say("I'm thinking of taking a day off next Friday.", "Friday"),
    _say("Could you tell me where the pottery studio is?", "pottery", "studio"),
    _say("I ended up staying home because of the rain.", "home", "rain"),
    _say("I'm running late for the meeting at nine.", "meeting", "nine"),
    _say("We should grab a coffee after the hiking trip on Sunday.", "Sunday", "hiking", "trip"),
    _say("I've been meaning to try the new noodle place on Maple Street.", "noodle", "Maple", "Street"),
    _say("It depends on how much time I have this weekend.", "weekend"),
    _say("Do you mind if I open the window?", "window"),
    _say("I'm looking forward to the camping trip in July.", "camping", "July"),
    _say("She asked me to pick up two loaves of bread.", "two", "bread", "loaves"),
    _say("I usually take the bus unless it's raining.", "bus", "raining"),
    _say("Would you like to split a pizza with me tonight?", "pizza", "tonight"),
    _say("I'm not sure if the bakery opens at eight.", "bakery", "eight"),
    _say("Let me know if you need a hand with the boxes.", "boxes"),
    _fix("In the morning I very like drink coffee.", "I really like drinking coffee in the morning.",
         "coffee", "morning"),
    _fix("Yesterday I go to the market buy tomato.", "Yesterday I went to the market to buy tomatoes.",
         "Yesterday", "market", "tomatoes"),
    _fix("I want to know where is the library.", "I'd like to know where the library is.", "library"),
    _fix("My brother is more tall than me.", "My brother is taller than me.", "brother"),
    _fix("I am agree with your opinion about the movie.", "I agree with your opinion about the movie.", "movie"),
    _fix("Please explain me how to use this machine.", "Could you explain how to use this machine?", "machine"),
    _fix("I have lived here since three years.", "I have lived here for three years.", "three"),
    _fix("He don't like spicy food so much.", "He doesn't like spicy food very much.", "spicy", "food"),
    _fix("I look forward to meet you next week.", "I'm looking forward to meeting you next week.", "week"),
    Case("none", "Yes, please."),
    Case("none", "Thank you."),
    Case("none", "Sounds good to me."),
    Case("none", "No, thanks."),
    Case("none", "See you later."),
    Case("none", "Nice to meet you."),
    Case("none", "Of course."),
]


class Counting:
    """Wraps the client: usage and the model's own text of each call, kept in `log`."""

    def __init__(self, inner, log: list | None = None):
        self.inner, self.messages = inner, self
        self.log = log if log is not None else []

    def with_options(self, **kw):
        return Counting(self.inner.with_options(**kw), self.log)

    async def create(self, **kw):
        resp = await self.inner.messages.create(**kw)
        self.log.append({"model": kw["model"], "in": resp.usage.input_tokens, "out": resp.usage.output_tokens,
                         "raw": next((b.text for b in resp.content if b.type == "text"), "")})
        return resp


def select_cases(once: bool) -> list[Case]:
    return CASES[:1] if once else CASES


def _words(text: str) -> set[str]:
    return set(re.findall(r"[\w']+", text.lower().replace("’", "'")))


def judge(case: Case, chunk: str | None, took: float, tokens_in: int, tokens_out: int, model: str,
          raw: str = "", error: str | None = None) -> dict:
    """One call's row: the chunk the check kept, whether it holds a word this case says must not be highlighted, the
    time, tokens and cost."""
    hit = chunk is not None and bool(_words(chunk) & _words(" ".join(case.content)))
    p = PRICE.get(model, (0.0, 0.0))
    return {"kind": case.kind, "sentence": case.sentence, "said": case.said, "chunk": chunk, "content_hit": hit,
            "took": took, "tokens_in": tokens_in, "tokens_out": tokens_out, "model": model, "raw": raw,
            "error": error, "cost": tokens_in * p[0] / 1e6 + tokens_out * p[1] / 1e6}


async def run_case(claude: Claude, counting: Counting, case: Case, model: str) -> dict:
    """Asks `Claude.chunks` for one case, as the server does, and judges the answer. An API failure gives no chunk, as
    it does in the server, and is noted in the row."""
    item = {"sentence": case.sentence, "said": case.said}
    before = len(counting.log)
    t0 = time.perf_counter()
    try:
        chunk = (await claude.chunks([item]))[0]
        error = None
    except Exception as e:  # the server shows no chunk for any failure; the row says which
        chunk, error = None, f"{type(e).__name__}: {e}"
    took = time.perf_counter() - t0
    last = counting.log[-1] if len(counting.log) > before else None
    if last is None:
        return judge(case, chunk, took, 0, 0, model, error=error)
    return judge(case, chunk, took, last["in"], last["out"], last["model"], raw=last["raw"], error=error)


def totals(rows: list[dict]) -> dict:
    want = [r for r in rows if r["kind"] != "none"]
    none = [r for r in rows if r["kind"] == "none"]
    passed = sum(r["chunk"] is not None for r in want)
    times = [r["took"] for r in rows]
    return {
        "calls": len(rows), "errors": sum(bool(r["error"]) for r in rows),
        "expected": len(want), "passed": passed, "pass_rate": passed / len(want) if want else 0.0,
        "none_total": len(none), "none_picked": sum(r["chunk"] is not None for r in none),
        "content_hits": sum(r["content_hit"] for r in want),
        "median": statistics.median(times) if times else 0.0, "slowest": max(times, default=0.0),
        "over_wait": sum(t > SAY_WAIT for t in times),
        "tokens_in": sum(r["tokens_in"] for r in rows), "tokens_out": sum(r["tokens_out"] for r in rows),
        "cost": sum(r["cost"] for r in rows),
    }


def verdict(t: dict) -> dict:
    """The pass bar of the spec: more than 9 in 10 passed, content highlighted at most 1 in 30, no-chunk sentences
    picked at most 2 in 30."""
    return {"pass_rate": t["expected"] > 0 and t["pass_rate"] > 0.9,
            "content": t["content_hits"] * 30 <= t["expected"],
            "none": t["none_picked"] * 30 <= 2 * t["none_total"]}


def show(r: dict) -> str:
    got = r["chunk"] if r["chunk"] is not None else "-"
    raw = ""
    try:
        picks = json.loads(r["raw"]).get("items", []) if r["raw"] else []
        pick = picks[0].get("chunk") if picks else None
        if pick and r["chunk"] is None:
            raw = f"   (model said {pick!r}, the check dropped it)"
    except (ValueError, AttributeError, IndexError):
        raw = "   (answer was not usable JSON)" if r["raw"] else ""
    flags = []
    if r["content_hit"]:
        flags.append("CONTENT")
    if r["kind"] == "none" and r["chunk"] is not None:
        flags.append("WRONG PICK")
    if r["error"]:
        flags.append(r["error"])
    said = f"  <- said: {r['said']}" if r["said"] else ""
    return (f"  {r['kind']:4} {r['took']:.2f}s {r['tokens_in']:>4} in {r['tokens_out']:>3} out  {r['sentence']}{said}\n"
            f"       chunk: {got}{raw}" + (f"   [{', '.join(flags)}]" if flags else ""))


def print_totals(rows: list[dict], once: bool) -> None:
    t = totals(rows)
    print("\n== totals ==")
    print(f"calls {t['calls']} (errors {t['errors']}), tokens {t['tokens_in']} in / {t['tokens_out']} out, "
          f"${t['cost']:.4f}")
    if t["calls"]:
        per = t["cost"] / t["calls"]
        print(f"per call: {t['tokens_in'] / t['calls']:.0f} in / {t['tokens_out'] / t['calls']:.0f} out, ${per:.5f}")
        if once:
            print(f"estimate for {len(CASES)} cases x 3 runs = {len(CASES) * 3} calls: ${per * len(CASES) * 3:.4f}")
    if once:
        print("(--once: one call, no totals to judge)")
        return
    v = verdict(t)
    ok = lambda b: "ok" if b else "MISSED"  # noqa: E731
    print(f"chunk expected, passed the check: {t['passed']}/{t['expected']} = {t['pass_rate']:.0%}"
          f"   (bar: more than 9 in 10) {ok(v['pass_rate'])}")
    print(f"content words highlighted:        {t['content_hits']}/{t['expected']}"
          f"   (bar: at most 1 in 30) {ok(v['content'])}")
    print(f"no chunk expected, one kept:      {t['none_picked']}/{t['none_total']}"
          f"   (bar: at most 2 in 30) {ok(v['none'])}")
    print(f"time: median {t['median']:.2f}s, slowest {t['slowest']:.2f}s, over {SAY_WAIT}s: "
          f"{t['over_wait']}/{t['calls']}")
    print("Read the chunks above for whether they are usable in other talks.")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--model", choices=sorted(QUICKS), default="haiku", help="the quick model (JE_CLAUDE_QUICK)")
    ap.add_argument("--once", action="store_true", help="the first case once, to measure the tokens of one call")
    args = ap.parse_args()
    client = anthropic.AsyncAnthropic(api_key=load_settings().anthropic_api_key)
    counting = Counting(client)
    claude = Claude(counting, quick=QUICKS[args.model])
    cases = select_cases(args.once)
    rows: list[dict] = []
    for run in range(1 if args.once else args.runs):
        print(f"\n## run {run + 1}")
        for case in cases:
            row = await run_case(claude, counting, case, QUICKS[args.model]["model"])
            rows.append(row)
            print(show(row))
    print_totals(rows, args.once)


if __name__ == "__main__":
    asyncio.run(main())
