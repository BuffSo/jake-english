"""Sohee chance: the Mac's checks on a hint and the conversation Claude is given (spec free-talk-design 9). The
talks and answers are made up."""
import pytest

from je_server import hints
from je_server.models import Hint, Said, ScriptLine
from fakes import talk_example

MEANING = "주말에 보통 뭐 하는지 물어요."
STARTERS = ["I usually…", "This weekend I…", "Not much, just…"]
FULL = "I usually stay home and watch movies."


def answer(**changes) -> dict:
    """What Claude gives for a hint (prompts.HINT_SCHEMA), with `changes`."""
    return {"meaning_ko": MEANING, "starters": list(STARTERS), "full": FULL, **changes}


def test_check_keeps_a_good_hint():
    assert hints.check(answer()) == Hint(meaning_ko=MEANING, starters=STARTERS, full=FULL)


def test_check_normalizes_spaces_and_dots():
    starters = ["I usually …", "This  weekend I...", "Not much, just…"]
    got = hints.check(answer(meaning_ko=f'"{MEANING}\n"', starters=starters, full=f"“{FULL}”"))
    assert got == Hint(meaning_ko=MEANING, starters=STARTERS, full=FULL)


def test_check_keeps_apostrophes_and_takes_two_to_six_words():
    got = hints.check(answer(starters=["I'm not…", "Yes, I go there every…"], full="I’m not sure yet."))
    assert got is not None and got.starters == ["I'm not…", "Yes, I go there every…"]
    assert got.full == "I’m not sure yet."  # matched with the straight apostrophe of its starter


def test_check_matches_the_full_sentence_without_the_comma_and_case():
    got = hints.check(answer(starters=["Not really,…", "Yes, I…"], full="not really. I was busy."))
    assert got is not None and got.full == "not really. I was busy."


def test_check_keeps_a_meaning_of_eighty_letters():
    meaning = "가" * 79 + "."
    assert hints.check(answer(meaning_ko=meaning)).meaning_ko == meaning


@pytest.mark.parametrize("bad", [
    pytest.param(answer(starters=["I usually…"]), id="one_starter"),
    pytest.param(answer(starters=["I usually…", "I usually go to the park with…"]),
                 id="four_word_limit_broken_7_words"),  # 7 words, over the 6
    pytest.param(answer(starters=["I usually…", "I usually 집에…"]), id="hangul_in_starter"),
    pytest.param(answer(starters=["I usually", "This weekend I…"]), id="starter_without_dots"),
    pytest.param(answer(starters=["Yes…", "This weekend I…"]), id="one_word_starter"),
    pytest.param(answer(meaning_ko=""), id="empty_meaning"),
    pytest.param(answer(meaning_ko="He asks what you do on weekends."), id="english_only_meaning"),
    pytest.param(answer(meaning_ko="가" * 81), id="meaning_over_80_chars"),
    pytest.param(answer(full="On weekends I stay home."), id="full_not_from_a_starter"),
    pytest.param(answer(full="I usually stay home and watch movies with my family on Saturday nights."),
                 id="full_over_12_words"),
    pytest.param(answer(full="I usually 집에 있어요."), id="hangul_in_full"),
    pytest.param(answer(starters="I usually…"), id="starters_not_a_list"),
    pytest.param(answer(starters=["I usually…", 3]), id="starter_not_text"),
    pytest.param({"meaning_ko": MEANING, "starters": STARTERS}, id="no_full"),
    pytest.param(None, id="not_json"),
    pytest.param([answer()], id="not_an_object"),
])
def test_check_drops_a_bad_hint(bad):
    assert hints.check(bad) is None


@pytest.mark.parametrize("starters, bad, good", [
    (["Yes, I…", "Not really,…"], "Yes, it was fun.", "Yes, I had fun."),  # 「Yes, I」 is not 「Yes, it」
    (["I go…", "Not really,…"], "I got home late.", "I go home late."),
])
def test_check_needs_the_full_sentence_to_start_with_a_whole_opener(starters, bad, good):
    # final review (T3 m1): the second step must match the first (spec 9)
    assert hints.check(answer(starters=starters, full=bad)) is None
    assert hints.check(answer(starters=starters, full=good)) is not None


RYAN = "Do you have any plans for this weekend?"


def test_check_drops_an_opener_that_repeats_ryans_words():
    # spec 9: an opener of three or more words found in Ryan's line, case aside, is his words back, not an answer
    starters = ["Plans for this weekend…", "Not really,…", "Yes, I'm going to…"]
    got = hints.check(answer(starters=starters, full="Not really, I'll just rest."), ryan=RYAN)
    assert got is not None and got.starters == ["Not really,…", "Yes, I'm going to…"]
    # no Ryan line given (or a short opener): nothing dropped
    assert hints.check(answer(starters=starters, full="Not really, I'll just rest.")).starters == starters
    assert hints.check(answer(starters=["Any plans…", "Not really,…"], full="Not really."), ryan=RYAN) is not None


def test_check_is_a_retry_when_repeats_leave_fewer_than_two_openers():
    starters = ["Any plans for this…", "Not really,…"]
    assert hints.check(answer(starters=starters, full="Not really, I'll just rest."), ryan=RYAN) is None
    # the full sentence must start with an opener that is kept
    starters = ["For this weekend…", "Not really,…", "Yes, I'm going to…"]
    assert hints.check(answer(starters=starters, full="For this weekend, I will rest."), ryan=RYAN) is None


def test_check_keeps_the_first_three_starters():
    got = hints.check(answer(starters=[*STARTERS, "저는…"]))
    assert got is not None and got.starters == STARTERS
    # the full sentence starts with a starter the learner is shown
    assert hints.check(answer(starters=[*STARTERS, "On weekends I…"], full="On weekends I stay home.")) is None


def _talk(*lines: ScriptLine):
    rp = talk_example()
    rp.lines = [line.model_copy(update={"idx": i}) for i, line in enumerate(lines)]
    return rp


def _line(speaker: str, kind: str, text: str, **more) -> ScriptLine:
    return ScriptLine(idx=0, speaker=speaker, kind=kind, text=text, **more)


def test_conversation_is_text_only_and_stops_at_the_line():
    cut = ["Oh, nice!", "Who did you go with?"]
    rp = _talk(
        _line("ryan", "reply", "Hi! What did you do today?"),
        _line("user", "turn", "I go park."),
        _line("ryan", "help", "Could you try that in English?"),  # an old record's fixed line
        _line("user", "ask", "공원에 갔다고 어떻게 말해요?"),
        _line("ryan", "reply", " ".join(cut), parts=[Said(text=s, audio="a" * 64) for s in cut], heard_upto=1),
        _line("user", "turn", "My friend."),
        _line("ryan", "reply", "Cool! What did you eat?", audio="b" * 64),
        _line("user", "turn", "Pizza."),
        _line("ryan", "reply", "Yum! Was it good?"),
    )
    assert hints.conversation(rp, 6) == [
        {"말한 사람": "라이언", "말": "Hi! What did you do today?"},
        {"말한 사람": "학습자", "말": "I go park."},
        {"말한 사람": "학습자", "말": "공원에 갔다고 어떻게 말해요?"},  # my Korean turn as it was heard
        {"말한 사람": "라이언", "말": "Oh, nice!"},  # cut off: what I heard of it
        {"말한 사람": "학습자", "말": "My friend."},
        {"말한 사람": "라이언", "말": "Cool! What did you eat?"},
    ]


def test_conversation_leaves_out_fixes_and_a_reply_cut_before_a_word():
    rp = _talk(
        _line("ryan", "reply", "Hi! What did you do today?"),
        _line("user", "turn", "I go park."),
        _line("ryan", "reply", "Nice!", parts=[Said(text="Nice!", audio="a" * 64)], heard_upto=0),
        _line("user", "turn", "It was fun."),
        _line("ryan", "reply", "Great!"),
        _line("user", "fix", "I went to the park."),
    )
    assert [c["말"] for c in hints.conversation(rp, 5)] == ["Hi! What did you do today?", "I go park.", "It was fun.",
                                                           "Great!"]


def test_conversation_puts_ryans_say_sentence_after_his_reply():
    # as Claude is given it for Ryan's next reply (`talk.messages`), so the hint knows what Ryan asked me to say
    rp = _talk(
        _line("ryan", "reply", "Hi! What did you do today?"),
        _line("user", "ask", "소풍 갔어요"),
        _line("ryan", "reply", "Oh, a picnic! You can say it like this:"),
        _line("user", "say", "I had a picnic in the park."),
        _line("user", "turn", "I had a picnic in the park."),
        _line("ryan", "reply", "Fun! Who did you go with?"),
    )
    assert hints.conversation(rp, 5) == [
        {"말한 사람": "라이언", "말": "Hi! What did you do today?"},
        {"말한 사람": "학습자", "말": "소풍 갔어요"},
        {"말한 사람": "라이언", "말": "Oh, a picnic! You can say it like this:\n>> I had a picnic in the park."},
        {"말한 사람": "학습자", "말": "I had a picnic in the park."},
        {"말한 사람": "라이언", "말": "Fun! Who did you go with?"},
    ]


def test_hide_unshown_drops_the_full_sentence_until_it_is_shown():
    unshown = {"meaning_ko": MEANING, "starters": STARTERS, "full": FULL, "audio": None, "full_shown": False,
               "full_three": None}
    shown = {**unshown, "full_shown": True}
    answer_ = {"roleplay": {"lines": [{"idx": 0, "hint": unshown}, {"idx": 1, "hint": None},
                                      {"idx": 2, "hint": shown}]},
               "summary": {"lines": [{"line": {"idx": 0, "hint": unshown}}]}}
    got = hints.hide_unshown(answer_)
    kept = {k: v for k, v in unshown.items() if k not in ("full", "full_three")}
    assert got["roleplay"]["lines"] == [{"idx": 0, "hint": kept}, {"idx": 1, "hint": None}, {"idx": 2, "hint": shown}]
    assert got["summary"]["lines"][0]["line"]["hint"] == kept
    assert answer_["roleplay"]["lines"][0]["hint"]["full"] == FULL  # the dump given is not changed


def test_hint_conversation_leaves_dropped_lines_out():
    rp = _talk(
        _line("ryan", "reply", "Hi! What did you do today?"),
        _line("user", "turn", "I go park.", dropped=True),
        _line("ryan", "reply", "Nice!", dropped=True),
        _line("user", "turn", "I went to the park."),
        _line("ryan", "reply", "Great!"),
    )
    assert [c["말"] for c in hints.conversation(rp, 4)] == ["Hi! What did you do today?", "I went to the park.",
                                                            "Great!"]
