"""scripts/compare_chunk_models.py: the key chunk comparison's own bookkeeping, with the model call faked."""
import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from je_server import chunks
from je_server.claude import Claude

_path = Path(__file__).resolve().parent.parent / "scripts" / "compare_chunk_models.py"
_spec = importlib.util.spec_from_file_location("compare_chunk_models", _path)
cc = importlib.util.module_from_spec(_spec)
sys.modules["compare_chunk_models"] = cc
_spec.loader.exec_module(cc)


def kinds(kind):
    return [c for c in cc.CASES if c.kind == kind]


def test_three_kinds_with_the_counts_the_brief_asks_for():
    assert len(kinds("say")) >= 12
    assert len(kinds("fix")) >= 8
    assert len(kinds("none")) >= 6


def test_every_case_is_well_formed():
    for c in cc.CASES:
        assert c.sentence.strip()
        assert (c.said is not None) == (c.kind == "fix"), c.sentence  # only fixed sentences carry what was said
        if c.kind == "none":
            assert len(c.sentence.split()) <= 5, c.sentence
        else:
            assert c.content, c.sentence  # words that must not be highlighted
            assert all(w.lower() in c.sentence.lower() for w in c.content), c.sentence


def test_a_chunk_that_is_possible_exists_in_every_expected_sentence():
    # the sentence is long enough for a legal chunk, so a miss is the model's, not the case's
    for c in cc.CASES:
        if c.kind != "none":
            assert len(c.sentence.split()) >= 4, c.sentence


def test_cases_are_invented_and_free_of_personal_things():
    text = " ".join(c.sentence + " " + (c.said or "") for c in cc.CASES).lower()
    for word in ("jake", "ryan", "sohee", "seoul", "http", "@"):
        assert word not in text


def _row(kind, chunk, content=(), took=0.5):
    case = cc.Case(kind, "x y z w", None if kind != "fix" else "x y", tuple(content))
    return cc.judge(case, chunk, took, 100, 20, "m")


def test_judge_counts_a_content_word_in_the_chunk_as_a_hit():
    case = cc.Case("say", "I'm going camping at seven.", None, ("camping", "seven"))
    assert cc.judge(case, "going camping", 0.4, 90, 10, "m")["content_hit"] is True
    assert cc.judge(case, "I'm going", 0.4, 90, 10, "m")["content_hit"] is False
    assert cc.judge(case, None, 0.4, 90, 10, "m")["content_hit"] is False


def test_judge_matches_whole_words_and_ignores_case_and_marks():
    case = cc.Case("say", "We met at Nine Mile Park.", None, ("Nine",))
    assert cc.judge(case, "at nine mile", 0.1, 1, 1, "m")["content_hit"] is True
    assert cc.judge(case, "meeting", 0.1, 1, 1, "m")["content_hit"] is False
    case = cc.Case("say", "I woke up at ten past six.", None, ("six",))
    assert cc.judge(case, "ten past six", 0.1, 1, 1, "m")["content_hit"] is True
    assert cc.judge(case, "sixty", 0.1, 1, 1, "m")["content_hit"] is False


def test_totals_count_pass_rate_wrong_picks_and_content_hits():
    rows = [
        _row("say", "x y"),                       # passes
        _row("say", "x y", ("x",)),               # passes but paints content
        _row("say", None),                        # check dropped it
        _row("fix", "z w"),                       # passes
        _row("none", None),                       # right: no chunk
        _row("none", "x y"),                      # wrong pick
    ]
    t = cc.totals(rows)
    assert (t["expected"], t["passed"]) == (4, 3)
    assert t["pass_rate"] == 0.75
    assert (t["none_total"], t["none_picked"]) == (2, 1)
    assert t["content_hits"] == 1
    assert t["calls"] == 6
    assert t["tokens_in"] == 600 and t["tokens_out"] == 120


def test_totals_times_median_slowest_and_slow_calls():
    rows = [_row("say", "x y", took=t) for t in (0.4, 0.9, 1.6, 2.5)]
    t = cc.totals(rows)
    assert t["median"] == (0.9 + 1.6) / 2
    assert t["slowest"] == 2.5
    assert t["over_wait"] == 2  # more than 1.5 s


def test_totals_verdict_uses_the_bar_from_the_spec():
    good = [_row("say", "x y") for _ in range(20)] + [_row("none", None) for _ in range(30)]
    assert cc.verdict(cc.totals(good)) == {"pass_rate": True, "content": True, "none": True}
    bad = [_row("say", "x y", ("x",)) for _ in range(10)] + [_row("say", None)] * 2 + [_row("none", "x y")] * 5
    v = cc.verdict(cc.totals(bad))
    assert v == {"pass_rate": False, "content": False, "none": False}


def test_cost_uses_the_price_table():
    row = cc.judge(cc.CASES[0], None, 0.1, 1_000_000, 1_000_000, "claude-haiku-5-5")
    assert row["cost"] == cc.PRICE["claude-haiku-5-5"][0] + cc.PRICE["claude-haiku-5-5"][1]


class FakeMessages:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    async def create(self, **kw):
        self.calls.append(kw)
        text = self.answers.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=210, output_tokens=12))


class FakeClient:
    def __init__(self, answers):
        self.messages = FakeMessages(answers)

    def with_options(self, **kw):
        return self


def test_run_case_sends_the_production_request_and_checks_the_answer():
    case = next(c for c in cc.CASES if c.kind == "fix")
    answer = json.dumps({"items": [{"i": 0, "chunk": " " + " ".join(case.sentence.split()[:3]).upper() + " "}]})
    client = FakeClient([answer])
    counting = cc.Counting(client)
    row = asyncio.run(cc.run_case(Claude(counting, quick={"model": "claude-haiku-5-5"}), counting, case,
                                  "claude-haiku-5-5"))
    kw = client.messages.calls[0]
    assert kw["system"] == cc.CHUNK_SYSTEM
    assert kw["output_config"]["format"]["schema"] == cc.CHUNK_SCHEMA
    body = json.loads(kw["messages"][0]["content"])
    assert body == {"sentences": [{"i": 0, "sentence": case.sentence, "learner_said": case.said}]}
    assert row["chunk"] == chunks.check(case.sentence, " ".join(case.sentence.split()[:3]))
    assert row["tokens_in"] == 210 and row["tokens_out"] == 12 and row["raw"] == answer
    assert row["model"] == "claude-haiku-5-5" and row["took"] >= 0


def test_run_case_gives_none_for_a_bad_answer_and_for_an_api_failure():
    case = cc.CASES[0]
    client = FakeClient(["not json"])
    counting = cc.Counting(client)
    row = asyncio.run(cc.run_case(Claude(counting), counting, case, "claude-haiku-5-5"))
    assert row["chunk"] is None and row["error"] is None

    class Boom(FakeClient):
        async def _boom(self, **kw):
            raise RuntimeError("down")

    boom = Boom([])
    boom.messages.create = boom._boom
    counting = cc.Counting(boom)
    row = asyncio.run(cc.run_case(Claude(counting), counting, case, "claude-haiku-5-5"))
    assert row["chunk"] is None and row["error"]


def test_once_picks_the_first_case_only():
    assert cc.select_cases(once=True) == [cc.CASES[0]]
    assert cc.select_cases(once=False) == cc.CASES
