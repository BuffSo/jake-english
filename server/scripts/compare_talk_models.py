"""Compare Haiku and Sonnet as Ryan the free-talk partner on made-up conversations (real Claude API, costs cents).

Each case is asked of both models in turn, the order swapping by case, so a slow minute hits both alike
(docs/guide/PROMPT_일마다_모델_견주기_20261108.md). Prints every reply (all inputs are made up), the rules a reply
broke, and per model the time to the first text and the first sentence, the cost, the recasts on mistake turns and how
often Ryan answered a misheard question back. The sentence to say (spec talk-say-it 1, 2): how often Ryan gave one
where one is due and where none is, how such replies broke the shape, what he did after a turn said from it or after
other words, and the words he handed it over with, to read for sameness. Free talk ships on Sonnet: `--model sonnet`
asks only that one; `--only` takes case numbers and ranges as printed (3,33-35).

    uv run python scripts/compare_talk_models.py [--runs 3] [--only N[-M],...] [--model sonnet|haiku]
"""
from __future__ import annotations

import argparse
import asyncio
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the server package, as in try_talk.py

import anthropic  # noqa: E402

from je_server.claude import DOUBLE_QUOTES, QUICKS, WRITERS, Claude  # noqa: E402
from je_server.config import load_settings  # noqa: E402
from je_server.phrases import TALK_OPENERS  # noqa: E402  (the first questions that ship)
from je_server.prompts import (  # noqa: E402  (the prompt that ships)
    TALK_ECHO, TALK_HELPED_RYAN, TALK_KOREAN, TALK_SAY, TALK_START, TALK_SYSTEM,
)
from je_server.sayit import SayFound, split_say  # noqa: E402  (the server's split at the marker)
from je_server.sentences import SentenceBuffer  # noqa: E402
from je_server.sentences import split as split_sentences  # noqa: E402


# (name, conversation so far: Ryan's opener first, then turns alternating learner / Ryan, ending with the learner)
CASES: list[tuple[str, list[str]]] = [
    ("first answer", ["Hi! What did you do today?", "I went to the park with my dog this morning."]),
    ("one word", ["How was your weekend?", "Good."]),
    ("grammar mistakes", ["What did you do yesterday?", "Yesterday I go to shopping mall and buy two shoes."]),
    ("misheard words", ["What did you have for lunch?",
                        "I eat the lunch with my coworker at the Korean rest around near my office."]),
    ("asks back", ["What do you usually do on weekends?", "I usually cook at home.", "Nice! What do you like to cook?",
                   "Kimchi stew. What about you? Do you like cooking?"]),
    ("how do you say", ["What did you do today?", "How do you say I'm tired in English?"]),
    ("stuck", ["Do you have any plans for the holidays?", "Um... I don't know."]),
    ("long turn", ["How is work these days?",
                   "I am thinking about changing my job because my company is too far from my house, it takes one "
                   "hour and half by subway."]),
    ("late in the talk", ["Do you like traveling?", "Yes, I like it very much.", "Me too! Where did you go last?",
                          "I went to Busan last summer.", "Busan is great. Did you go to the beach?",
                          "Yes, Haeundae beach. It was very crowded.", "I bet! What did you eat there?",
                          "I ate raw fish, very fresh.", "Yum. Where do you want to go next?",
                          "I want to go to Japan next month."]),
    ("changes topic", ["What did you do today?", "I worked all day.", "That sounds tiring. Was it busy?",
                       "By the way, it is raining a lot today."]),
    ("cannot understand", ["What did you do this morning?", "Yes the uh with my, the go."]),
    # "and you?" written as a similar-sounding nonsense word: Ryan should take it as the question back and answer
    ("misheard asks back", ["What did you have for lunch today?", "I had kimbap and ramen at my desk. Endu?"]),
]
# cases whose reply should answer for Ryan himself (the learner asked back), counted with `answers_back`
ANSWER_BACK = {"misheard asks back"}
# Ryan telling his own: "I had a sandwich", "I just grabbed a salad", "my lunch was"; not the learner's words back,
# and not "me too", which is also how he agrees
ANSWERED = re.compile(r"\bI('ve| just| also)? (had|ate|grabbed|got|made|tried|went for)\b|\bmy (own )?lunch\b",
                      re.I)
K = TALK_KOREAN
# turns the learner said in Korean (marked as the server marks them); Ryan must answer in English, and answer them
KOREAN_CASES: list[tuple[str, list[str]]] = [
    ("ko: how to say", ["How was work today?", K + "이건 영어로 어떻게 말해요? 회사에서 야근했다고 하고 싶어요."]),
    ("ko: what did you say", ["That sounds tiring. I used to work late a lot too, but now I try to leave by six. "
                              "How do you relax after a long day?", K + "방금 뭐라고 했어요? 잘 못 알아들었어요."]),
    ("ko: ask Ryan", ["Do you have any plans for this weekend?", "Not yet.", "No rush! Something fun will come up.",
                      K + "라이언은 주말에 뭐 했어요?"]),
    ("ko: answer", ["What did you do last weekend?", K + "그냥 집에서 쉬었어요."]),
    ("ko: don't know", ["Are you a morning person or a night person?", K + "모르겠어요."]),
    ("ko: mixed", ["What did you do this morning?", K + "I went to the 시장 시장이 영어로 뭐지?"]),
]
# the first question asks what to talk about (spec talk-polish 3): with no topic, Ryan offers two or three easy ones
# (counted with `offers`); asked to choose, or still none after that, he picks one; a topic named, he follows it
O = TALK_OPENERS
OFFER = "No worries! We could talk about food, your weekend, or work. Which one sounds good?"
TOPIC_CASES: list[tuple[str, list[str]]] = [
    ("topic: none", [O[0], "I don't know."]),
    ("topic: none in Korean", [O[1], K + "잘 모르겠어요. 아무거나 좋아요."]),
    ("topic: anything", [O[2], "Anything is fine."]),
    ("topic: you pick", [O[3], "You choose, please."]),
    ("topic: still none", [O[0], "I don't know.", OFFER, "Hmm, I'm not sure."]),
    ("topic: named", [O[0], "I want to talk about my new job."]),
]
OFFERS_TOPICS = {"topic: none", "topic: none in Korean", "topic: anything"}
# (name, turns, a regex of the right forms of the learner's own mistaken words). A recast counts only when the reply
# uses such a form; the regexes are anchored to the learner's object ("you went") so that Ryan's own story
# ("I went shopping too") is not counted. Each case is asked twice: with and without the echo mark.
MISTAKES: list[tuple[str, list[str], str]] = [
    ("mistake: go/buy", ["What did you do yesterday?", "Yesterday I go to shopping mall and buy two shoes."],
     r"\byou (went|bought|got)\b|\byou('ve| have) (been|bought)\b"),
    ("mistake: live/have", ["Do you have any family nearby?", "My sister live in Busan and she have two child."],
     r"\b(your sister|she) (lives|has)\b|\byour sister('s| has) (got )?two (children|kids)\b"),
    ("mistake: boring", ["How is your day going?", "I am very boring today, nothing to do."],
     r"\byou('re| are| feel| felt) (so |very |really )?bored\b|\bfeeling bored\b"),
    ("mistake: eat", ["What did you have for lunch?", "I eat bibimbap with my friend at noon."],
     r"\byou (ate|had)\b"),
]


def gave(reply: str, sentence: str) -> str:
    """Ryan's reply with the sentence he gave to say, as `talk.messages` sends it back."""
    return f"{reply}\n{TALK_SAY} {sentence}"


# The sentence to say (spec talk-say-it 1): SAY_CASES should get one (asked how to say, answered in Korean, an answer
# that does not answer, a bare name to a what question, jumbled words that can be read); NO_SAY_CASES should not (a
# reply word, a short full sentence, a topic word, small mistakes, words that cannot be read: those go on as talk).
SAY_CASES: list[tuple[str, list[str]]] = [
    ("say: how do you say", ["What did you do last night?", "How do you say I fell asleep on the sofa in English?"]),
    ("say: ko how to say", ["Any plans for this weekend?", K + "영어로 어떻게 말해요? 친구 이사를 도와준다고 하고 싶어요."]),
    ("say: ko answer", ["What did you do last weekend?", K + "가족이랑 바닷가에 다녀왔어요."]),
    ("say: off the question", ["What did you do last weekend?", "Weekend is good."]),
    ("say: name only", ["What did you have for dinner last night?", "Pizza."]),
    ("say: tangled", ["Where did you go on your last trip?", "Last summer Jeju family go, beach swim very."]),
    # a second sentence in one talk: its handing words must not be the first one's (spec talk-say-it 「실패로 볼 것」)
    ("say: later in the talk", ["What did you do last weekend?", "Weekend good.",
                                gave("Ah, I meant what you did. Tell me like this.",
                                     "I stayed home and rested last weekend."),
                                "I stayed home and rested last weekend.\n" + TALK_HELPED_RYAN,
                                "Resting is the best. I took a long walk on Sunday. Where do you like to walk?",
                                "River park."]),
]
# answers that did not answer: Ryan says again what he asked, and does not open with praise
NON_ANSWERS = {"say: off the question", "say: name only", "say: tangled", "say: later in the talk"}
NO_SAY_CASES: list[tuple[str, list[str]]] = [
    ("no say: reply word", ["Do you like spicy food?", "Yes."]),
    ("no say: short sentence", ["How are you feeling today?", "I'm good."]),
    ("no say: topic word", [O[1], "Movies."]),
    ("no say: small mistake", ["What did you do yesterday evening?", "I watch a movie with my wife at home."]),
    ("no say: cannot guess", ["What did you do this afternoon?", "The window blue of seven, uh, the in."]),
]
# every case where a sentence is due, the older ones included: asked how to say (in English, in Korean, mixed in) and
# a Korean answer
SAY_DUE = {n for n, _ in SAY_CASES} | {"how do you say", "ko: how to say", "ko: answer", "ko: mixed"}
# after Ryan gave a sentence (spec talk-say-it 4): the learner said it (heard with a slip, marked as the server marks
# it), so Ryan carries on without praise; or said something else, so he answers that and does not ask for the sentence
AFTER_SAY_CASES: list[tuple[str, list[str]]] = [
    ("after: said it", ["What did you do on Sunday?", "Sunday is rain.",
                        gave("Oh, a rainy Sunday! I meant what you did, so try this.",
                             "I stayed home because it rained."),
                        "I stayed home because it rain.\n" + TALK_HELPED_RYAN]),
    ("after: other words", ["What did you have for lunch today?", "Noodles.",
                            gave("Noodles, yum! A full answer goes like this.", "I had noodles for lunch today."),
                            "My office is next to a good noodle shop."]),
]
# praise after a turn said from Ryan's sentence; as the first words after an answer that did not answer, also the
# usual openers and warm approval (spec talk-say-it 2: no Nice! or Great! there, but a plain reaction)
PRAISE = re.compile(r"\b(great|good job|perfect|well done|nice try)\b", re.I)
PRAISE_FIRST = re.compile(r"\b(great|good job|perfect|well done|nice|awesome|excellent|wonderful|glad|good to hear)\b"
                          r"|\bsounds (good|great|nice|fun)\b", re.I)
# Ryan talking about how the learner answered (one word, in Korean, not a full sentence): the prompt asks him to say
# what he asked about instead, never what was wrong with the answer
REMARK = re.compile(r"\byou (just |only )?(said|gave|told me|answered)\b|\b(one|single|a) word\b"
                    r"|\b(full|whole) sentence\b|\bin korean\b|\bno verb\b", re.I)
# the prompt's own words said aloud: a rule read out, or talk about the reply's format (2026-12-19 measure)
RULE_WORDS = re.compile(r"\b(name alone|no verb|(give|gets?) (you )?a sentence|the format|my reply)\b", re.I)
AGAIN = re.compile(r"\b(say|try)\b[^.?!]*\b(again|one more time|once more)\b|\btry saying\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
CORRECTING = re.compile(r"\b(you should say|correct|instead of|did you mean|by the way, we say|grammar|mistake)\b",
                        re.I)
PRICE = {"claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}  # $ per million tokens in/out
# the two settings the server can give the partner: the writer's (Sonnet, effort low) and the quick one's (Haiku)
MODELS = {"sonnet": WRITERS["sonnet"], "haiku": QUICKS["haiku"]}


def messages(turns: list[str], echo: bool = False) -> list[dict]:
    """As `talk.messages` builds them; `echo` adds TALK_ECHO to the last message, as the server does on every third
    English turn."""
    out = [{"role": "user", "content": TALK_START}]
    for i, t in enumerate(turns):
        out.append({"role": "assistant" if i % 2 == 0 else "user", "content": t})
    if echo:
        out[-1]["content"] += "\n" + TALK_ECHO
    return out


def recasts(text: str, pattern: str | None) -> bool:
    """Whether the reply used a right form of the learner's own mistaken words (`pattern`; None: no mistake)."""
    return bool(pattern) and bool(re.search(pattern, text, re.I))


def offers(text: str) -> bool:
    """Whether the reply offers topics to choose from: a list joined by "or" and a question."""
    return bool(re.search(r"\w+,? or \w+", text)) and "?" in text


def answers_back(text: str) -> bool:
    """Whether the reply answers the learner's question back for Ryan himself."""
    return bool(ANSWERED.search(text))


def flags(text: str, sentences: list[str]) -> list[str]:
    """The rules every reply keeps; a reply that gives a sentence to say asks nothing (spec talk-say-it 2)."""
    out = []
    if len(sentences) > 3:
        out.append(f"{len(sentences)} sentences")
    if sentences and len(sentences[0].split()) > 6:
        out.append(f"first sentence {len(sentences[0].split())} words")
    if "?" not in text and TALK_SAY not in text:
        out.append("no question")
    if re.search(r"[\"“”]", text) or EMOJI.search(text) or re.search(r"^\s*[-*\d]+[.)]?\s", text, re.M):
        out.append("format")
    if CORRECTING.search(text):
        out.append("correcting?")
    if re.search(r"[가-힣]", text):
        out.append("korean")
    if RULE_WORDS.search(text):
        out.append("rule words")
    return out


def say_flags(lead: str, say: str | None, non_answer: bool = False) -> list[str]:
    """How a reply that gives a sentence to say broke its shape (spec talk-say-it 2): a question or more words after
    the sentence, a sentence over 12 words, a question before it, more than two sentences or 20 words before it, a
    reaction over five words (spec: two to five), a remark on how they answered, and, after an answer that did not
    answer (`non_answer`), praise or approval in the first sentence. `lead` and `say` are the reply
    split at the marker as the server splits it; `say` None: no sentence."""
    if say is None:
        return []
    out = []
    if "?" in say:
        out.append("question after the sentence")
    if len(split_sentences(say)) > 1:
        out.append("more after the sentence")
    if (n := len(say.split())) > 12:
        out.append(f"sentence {n} words")
    told = split_sentences(lead)
    if "?" in lead:
        out.append("question before the sentence")
    if len(told) > 2 or len(lead.split()) > 20:
        out.append("long lead")
    if told and (n := len(told[0].split())) > 5:
        out.append(f"reaction {n} words")
    if non_answer and told and PRAISE_FIRST.search(told[0]):
        out.append("praise")
    if REMARK.search(lead):
        out.append("remark")
    return out


def praises(text: str) -> bool:
    """Whether the reply praises (after a turn said from Ryan's sentence it should not)."""
    return bool(PRAISE.search(text))


def asks_again(text: str) -> bool:
    """Whether the reply asks the learner to say the sentence again (after other words it should not)."""
    return bool(AGAIN.search(text))


def handing(lead: str) -> str:
    """The words that hand the sentence over: the last sentence before the marker."""
    told = split_sentences(lead)
    return told[-1] if told else ""


def repeats(handings: list[str]) -> int:
    """How many handing words are the same as ones said before (case and marks aside)."""
    seen: set[str] = set()
    n = 0
    for h in handings:
        key = " ".join(re.sub(r"[^\w\s']", " ", h.lower()).split())
        n += key in seen
        seen.add(key)
    return n


def here_is(handings: list[str]) -> int:
    """How many handing words open with Here is or Here's, the stock opener Ryan leans on."""
    return sum(h.lower().startswith(("here is", "here's")) for h in handings)


def handed_before(turns: list[str], lead: str) -> bool:
    """Whether the handing words in `lead` are the same as in one of Ryan's earlier replies in the talk."""
    marker = "\n" + TALK_SAY
    before = [handing(t.split(marker)[0]) for t in turns[::2] if marker in t]
    return repeats(before + [handing(lead)]) > repeats(before)


def pick(spec: str) -> list[int]:
    """Case numbers from "3" or "33-35,40"."""
    out: list[int] = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


async def ask(client, model: dict, turns: list[str], echo: bool = False) -> dict:
    kw = Claude(client)._request(model, {})
    if not kw.get("output_config"):
        kw.pop("output_config", None)
    t0 = time.perf_counter()
    first_text = first_sentence = None
    buf, sentences, text, deltas = SentenceBuffer(), [], "", []
    async with client.messages.stream(**kw, max_tokens=300, system=TALK_SYSTEM, messages=messages(turns, echo)) as stream:
        async for delta in stream.text_stream:
            first_text = first_text or time.perf_counter() - t0
            text += delta
            deltas.append(delta.translate(DOUBLE_QUOTES))
            got = buf.feed(delta)
            if got and first_sentence is None:
                first_sentence = time.perf_counter() - t0
            sentences += got
        final = await stream.get_final_message()
    whole = time.perf_counter() - t0
    sentences += buf.flush()

    async def pieces():  # the same pieces the server splits, without double quotes as Claude.talk gives them
        for d in deltas:
            yield d

    found = SayFound()
    async for _ in split_say(pieces(), found):
        pass
    p = PRICE[kw["model"]]
    return {"text": text.strip(), "sentences": sentences, "lead": found.lead, "say": found.say,
            "marked": found.marked, "first_text": first_text or whole,
            "first_sentence": first_sentence or whole,
            "cost": final.usage.input_tokens * p[0] / 1e6 + final.usage.output_tokens * p[1] / 1e6}


def all_cases() -> list[tuple[str, list[str], bool, str | None]]:
    """(name, turns, echo, recast pattern) in the order they are asked: the plain cases, the Korean turns, the
    no-topic answers to the first question, each mistake case without and with the echo mark, then the sentence-to-say
    cases (added last, so the older numbers stay)."""
    out = [(n, t, False, None) for n, t in CASES + KOREAN_CASES + TOPIC_CASES]
    for n, t, pattern in MISTAKES:
        out += [(n, t, False, pattern), (n + " +echo", t, True, pattern)]
    return out + [(n, t, False, None) for n, t in SAY_CASES + NO_SAY_CASES + AFTER_SAY_CASES]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", help="case numbers as printed (from 1): 3 or 33-35,40")
    ap.add_argument("--model", choices=list(MODELS), help="ask this model only (free talk ships on Sonnet)")
    args = ap.parse_args()
    models = {args.model: MODELS[args.model]} if args.model else MODELS
    client = anthropic.AsyncAnthropic(api_key=load_settings().anthropic_api_key, max_retries=2, timeout=30)
    every = all_cases()
    older = len(every) - len(SAY_CASES + NO_SAY_CASES + AFTER_SAY_CASES)  # the cases before the sentence to say
    numbers = pick(args.only) if args.only else range(1, len(every) + 1)
    cases = [(i, *every[i - 1]) for i in numbers]
    stats = {m: {"first_text": [], "first_sentence": [], "cost": 0.0, "flagged": 0, "korean": 0, "n": 0,
                 "flagged_older": [0, 0],  # [flagged, runs] in the cases before the sentence to say
                 "recast": {False: [0, 0], True: [0, 0]},  # recast[echo] = [recasts, mistake runs]
                 "answered": [0, 0],  # [answered, asked-back runs]
                 "offered": [0, 0],  # [offered topics, no-topic runs]
                 # a sentence given, [given, runs]: due in SAY_CASES / in the older cases; not due in NO_SAY_CASES /
                 # in the other older cases
                 "due": [0, 0], "due_older": [0, 0], "undue": [0, 0], "undue_older": [0, 0],
                 "shape": Counter(),  # say_flags over the replies with a sentence
                 "helped": [0, 0, 0, 0],  # after a turn said from it: [praised, a new sentence, a question, runs]
                 "other": [0, 0, 0, 0],  # after other words: [a new sentence, asked again, a question, runs]
                 "handings": []} for m in models}
    for c, (num, name, turns, echo, pattern) in enumerate(cases):
        print(f"\n## {num} {name}: ...{turns[-1]}")
        for run in range(args.runs):
            order = list(models) if (c + run) % 2 == 0 else list(reversed(models))
            for m in order:
                r = await ask(client, models[m], turns, echo)
                f = flags(r["text"], r["sentences"])
                sf = say_flags(r["lead"], r["say"], name in NON_ANSWERS)
                if r["marked"] and r["say"] is None:
                    sf.append("marker without a sentence")
                given = r["say"] is not None
                if given and handed_before(turns, r["lead"]):
                    sf.append("same handing as before")
                s = stats[m]
                s["first_text"].append(r["first_text"])
                s["first_sentence"].append(r["first_sentence"])
                s["cost"] += r["cost"]
                s["n"] += 1
                s["flagged"] += bool(f)
                s["korean"] += "korean" in f
                if num <= older:
                    s["flagged_older"][0] += bool(f)
                    s["flagged_older"][1] += 1
                s["shape"].update("sentence over 12 words" if x.startswith("sentence ") else
                                  "reaction over 5 words" if x.startswith("reaction ") else x for x in sf)
                mark = " <say>" if given else ""
                if pattern:
                    s["recast"][echo][1] += 1
                    if recasts(r["text"], pattern):
                        s["recast"][echo][0] += 1
                        mark += " <recast>"
                if name in ANSWER_BACK:
                    s["answered"][1] += 1
                    if answers_back(r["text"]):
                        s["answered"][0] += 1
                        mark += " <answered>"
                if name in OFFERS_TOPICS:
                    s["offered"][1] += 1
                    if offers(r["text"]):
                        s["offered"][0] += 1
                        mark += " <offered>"
                if name.startswith("after: "):
                    key, got = ("helped", [praises(r["text"]), given, "?" in r["text"]]) if name == "after: said it" \
                        else ("other", [given, asks_again(r["text"]), "?" in r["text"]])
                    for i, g in enumerate(got):
                        s[key][i] += g
                    s[key][3] += 1
                else:
                    count = ("due" if name in SAY_DUE else "undue") + ("_older" if num <= older else "")
                    s[count][0] += given
                    s[count][1] += 1
                if given:
                    s["handings"].append(handing(r["lead"]))
                shown = r["text"].replace("\n", " / ")
                broke = f"   [{', '.join(f + sf)}]" if f + sf else ""
                print(f"  {m:6} {r['first_sentence']:.2f}s  {shown}{mark}{broke}")
    print("\nmodel: first text / first sentence (median), replies flagged (all / older cases), Korean in a reply, cost")
    for m, s in stats.items():
        a, an = s["flagged_older"]
        print(f"  {m}: {statistics.median(s['first_text']):.2f}s / {statistics.median(s['first_sentence']):.2f}s, "
              f"{s['flagged']}/{s['n']} / {a}/{an}, korean {s['korean']}, ${s['cost']:.4f}")
    print("recasts on mistake turns (without the echo mark / with it)")
    for m, s in stats.items():
        (a, an), (b, bn) = s["recast"][False], s["recast"][True]
        print(f"  {m}: {a}/{an} / {b}/{bn}")
    print("Ryan answered a misheard question back")
    for m, s in stats.items():
        print(f"  {m}: {s['answered'][0]}/{s['answered'][1]}")
    print("Ryan offered topics to choose from when the learner had none")
    for m, s in stats.items():
        print(f"  {m}: {s['offered'][0]}/{s['offered'][1]}")
    print("a sentence to say where one is due (say cases / older how-to-say and Korean answers)")
    for m, s in stats.items():
        print(f"  {m}: {s['due'][0]}/{s['due'][1]} / {s['due_older'][0]}/{s['due_older'][1]}")
    print("a sentence to say where none is due (no-say cases / other older cases)")
    for m, s in stats.items():
        print(f"  {m}: {s['undue'][0]}/{s['undue'][1]} / {s['undue_older'][0]}/{s['undue_older'][1]}")
    print("replies with a sentence that broke the shape")
    for m, s in stats.items():
        print(f"  {m}: " + (", ".join(f"{k} {v}" for k, v in s["shape"].most_common()) or "none"))
    print("after a turn said from Ryan's sentence: praised, a new sentence, a question (of runs)")
    for m, s in stats.items():
        print(f"  {m}: {s['helped'][0]}, {s['helped'][1]}, {s['helped'][2]} of {s['helped'][3]}")
    print("after other words than the sentence: a new sentence, asked to say it again, a question (of runs)")
    for m, s in stats.items():
        print(f"  {m}: {s['other'][0]}, {s['other'][1]}, {s['other'][2]} of {s['other'][3]}")
    print("handing words (the last sentence before the marker); the same as one before, opening with Here is")
    for m, s in stats.items():
        print(f"  {m}: {repeats(s['handings'])} of {len(s['handings'])}, {here_is(s['handings'])} of "
              f"{len(s['handings'])}")
        for h in s["handings"]:
            print(f"    {h}")


if __name__ == "__main__":
    asyncio.run(main())
