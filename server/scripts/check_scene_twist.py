"""Check the roleplay twist (one small problem in an errand scene) on the real model (spec scene-twist 5; costs money).

For the tourist (Korea), usa and other topics: `--presses` Jake suggestions per chain, each added to the turned-down
list as 「다른 걸로요」 does, with a server-picked ending (`pick_ending`) and the made-up recent situations of
`check_jake_recommend.RECENT`. The tourist topic gets `--tourist-chains` chains (default 2, so 14 suggestions at 7),
for the greeting / small-talk count. With `--scripts`, the server's own `Claude.make_script` writes the made-up typed
situations (`TYPED`, each with what a good script does: a twist or none) and the first two suggestions of every topic.

Printed per script: who speaks first, frame, every line, the expectation, place-fact flags, whether the first check
failed (a second writer call) and failures (`ClaudeUnavailable`). Flags only point where a person reads first; the
scenes are judged by hand. Inputs are made up and the model's own sentences are printed (REVIEW.md).
Prints calls, tokens and cost at the end.

About $0.004 a suggestion and $0.007 a script on Sonnet (spec 5): 28 suggestions and 13 scripts, about $0.2.
Run in server/:
uv run python scripts/check_scene_twist.py --presses 7 --scripts
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_spec = importlib.util.spec_from_file_location("check_jake_recommend",
                                               Path(__file__).resolve().parent / "check_jake_recommend.py")
cj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cj)

# $ per million tokens in/out; the writer can be Opus (JE_CLAUDE_WRITER=opus), which cj.PRICE lacks
PRICE = {**cj.PRICE, "claude-opus-5-5": (4.0, 20.0)}


def cost_of(usage) -> float:
    return sum(i * PRICE[m][0] / 1e6 + o * PRICE[m][1] / 1e6 for m, i, o in usage)


# Made up (REVIEW.md): (topic id, situation as typed, expectation: "twist" = an errand with one small problem,
# "none" = a greeting, a non-errand or a 「문제 없이」 scene that must have no problem)
TYPED: tuple[tuple[str, str, str], ...] = (
    ("usa", "샌디에이고 렌터카 카운터에서 예약한 차를 받는 상황", "twist"),
    ("usa", "시카고 식당에 전화해서 저녁 자리를 예약하는 상황", "twist"),
    ("usa", "포틀랜드 약국에서 감기약을 사는 상황", "twist"),
    ("tourist", "홍대 앞에서 길을 잃은 외국인에게 지하철역 가는 길을 알려 주는 상황", "twist"),
    ("tourist", "한강공원에서 산책하다 처음 보는 외국인에게 먼저 인사하는 상황", "none"),
    ("other", "외국 회사 면접에서 자기소개를 하는 상황", "none"),
    ("usa", "시애틀 카페에서 문제 없이 라테를 주문하는 상황", "none"),
)

_PLACE = re.compile(r"공사|끊[겼기]|운행|쉬는 날|휴무|문을 닫|영업\s*시간|\b\d+\s*(?:원|달러)|"
                    r"\b(?:construction|closed for|out of service|suspended|not running|days? off|holiday|"
                    r"open (?:until|from)|opening hours|business hours|closes? at|opens? at|costs?|"
                    r"fare|price[sd]?|dollars?|\$\d)\b|\$\d", re.I)


def flag_place_fact(text: str) -> bool:
    """Words that may hint at a made-up fact about a real place (works, a line cut, a day off, hours, a price).
    Not a verdict: a person reads the flagged line first."""
    return bool(_PLACE.search(text))


def mark(text: str) -> str:
    return "  !! PLACE" if flag_place_fact(text) else ""


async def main() -> None:
    import anthropic

    from je_server.claude import WRITERS, Claude, ClaudeUnavailable, pick_ending
    from je_server.config import load_settings
    from je_server.topics import get

    ap = argparse.ArgumentParser()
    ap.add_argument("--presses", type=int, default=7, help="suggestions per chain")
    ap.add_argument("--tourist-chains", type=int, default=2, help="chains for the Korea topic (7 x 2 = 14)")
    ap.add_argument("--scripts", action="store_true", help="also write scripts")
    ap.add_argument("--topics", default="tourist,usa,other", help="comma-separated topic ids to suggest in")
    ap.add_argument("--typed-only", action="store_true", help="with --scripts: skip the scripts of suggestions")
    args = ap.parse_args()
    s = load_settings()
    counting = cj.Counting(anthropic.AsyncAnthropic(api_key=s.anthropic_api_key))
    claude = Claude(counting, writer=WRITERS[s.claude_writer], recommender=cj.QUICKS[s.claude_recommend])
    print(f"recommend {claude.recommender['model']}, writer {claude.writer['model']}, presses {args.presses}")
    suggested: list[tuple[str, str]] = []  # (topic id, suggestion), first two of the first chain per topic
    for tid in args.topics.split(","):
        topic = get(tid)
        for chain in range(args.tourist_chains if tid == "tourist" else 1):
            turned_down: list[str] = []
            for _ in range(args.presses):
                text = await claude.recommend(cj.RECENT[tid], turned_down, topic, pick_ending(turned_down))
                print(f"suggest {tid} {chain}  {text}{mark(text)}")
                turned_down.append(text)
            if chain == 0:
                suggested += [(tid, t) for t in turned_down[:2]]
    if args.scripts:
        jobs = [(t, x, k) for t, x, k in TYPED] + ([] if args.typed_only else [(t, x, "?") for t, x in suggested])
        fails = retried = 0
        for tid, situation, expect in jobs:
            before = len(counting.usage)
            try:
                frame, draft = await claude.make_script(situation, get(tid))
            except ClaudeUnavailable as e:
                fails += 1
                print(f"\nscript FAILED ({e})  [{expect}] {tid}: {situation}")
                continue
            calls = len(counting.usage) - before
            retried += calls > 1
            print(f"\nscript  [{expect}] {tid}: {situation}  (writer calls {calls})\n  first {draft[0][0]}; "
                  f"{frame.title_ko} / Ryan: {frame.ryan_role_ko} / learner: {frame.user_role_ko}")
            for speaker, line in draft:
                print(f"  {speaker:4} {line}{mark(line)}")
        print(f"\nscripts {len(jobs)}, first check failed {retried}, failed twice {fails}")
    cost = cost_of(counting.usage)
    tokens_in = sum(i for _, i, _ in counting.usage)
    tokens_out = sum(o for _, _, o in counting.usage)
    print(f"\ncalls {len(counting.usage)}, tokens in {tokens_in} out {tokens_out}, ${cost:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
