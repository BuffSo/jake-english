"""scripts/compare_talk_models.py: Korean turns, the echo mark and the recast count (2026-11-09); the sentence to say
and what follows it (2026-12-19)."""
import importlib.util
import re
import sys
from pathlib import Path

_path = Path(__file__).resolve().parent.parent / "scripts" / "compare_talk_models.py"
_spec = importlib.util.spec_from_file_location("compare_talk_models", _path)
ct = importlib.util.module_from_spec(_spec)
sys.modules["compare_talk_models"] = ct
_spec.loader.exec_module(ct)

from je_server.prompts import TALK_ECHO, TALK_HELPED_RYAN, TALK_KOREAN, TALK_START  # noqa: E402


def test_messages_without_echo_leave_the_last_turn_alone():
    m = ct.messages(["Hi!", "I go home."])
    assert m == [{"role": "user", "content": TALK_START}, {"role": "assistant", "content": "Hi!"},
                 {"role": "user", "content": "I go home."}]


def test_messages_with_echo_mark_only_the_last_message():
    m = ct.messages(["Hi!", "I go home."], echo=True)
    assert m[-1]["content"] == "I go home.\n" + TALK_ECHO
    assert TALK_ECHO not in m[1]["content"]


def test_recast_counts_the_right_form_only():
    assert ct.recasts("Oh, you went to the mall! What did you buy?", r"\byou (went|bought)\b")
    assert not ct.recasts("I went shopping too! What did you get?", r"\byou (went|bought)\b")
    assert not ct.recasts("anything", None)


def test_every_mistake_regex_ignores_ryans_own_story():
    stories = ["I went shopping too, and I bought a jacket!", "My sister lives far away and has a dog.",
               "I get bored on rainy days too.", "I had a sandwich and ate it at my desk.",
               "I went to the mall too, and I bought two pairs of shoes!", "I have two kids and they live in Seoul.",
               "My sister has two children, so she is busy.", "I got two pairs of socks there."]
    for name, turns, pattern in ct.MISTAKES:
        for s in stories:
            assert not re.search(pattern, s, re.I), (name, s)


def test_every_mistake_regex_catches_a_right_form_of_the_learners_words():
    rights = {"mistake: go/buy": "Oh, you went to the mall and bought shoes!",
              "mistake: live/have": "Your sister lives in Busan? And she has two children!",
              "mistake: boring": "Oh no, you're bored today?",
              "mistake: eat": "You ate bibimbap? Nice!"}
    for name, turns, pattern in ct.MISTAKES:
        assert re.search(pattern, rights[name], re.I), name


def test_korean_cases_are_marked_in_the_last_turn():
    assert len(ct.KOREAN_CASES) == 6
    for name, turns in ct.KOREAN_CASES:
        assert turns[-1].startswith(TALK_KOREAN), name


def test_flags_korean_in_a_reply():
    assert "korean" in ct.flags("좋아요! What next?", ["좋아요!", "What next?"])


def test_a_misheard_question_back_counts_ryan_answering_for_himself():
    assert "misheard asks back" in {name for name, _ in ct.CASES}
    assert "misheard asks back" in ct.ANSWER_BACK
    assert ct.answers_back("Kimbap and ramen, yum! I had a sandwich today. Do you often eat at your desk?")
    assert ct.answers_back("Nice combo! Me, I just grabbed a salad. What do you like best?")
    assert not ct.answers_back("Kimbap and ramen, nice combo! Do you often eat at your desk?")
    assert not ct.answers_back("Oh, you had kimbap and ramen? Was it good?")
    assert not ct.answers_back("Me too, I love ramen! Do you cook it at home?")  # agreeing, not answering


# the sentence to say (spec talk-say-it 1, 2): made-up replies only
SAYS = "Ah, I mean what you did on the weekend. You could answer like this.\n>> I stayed home and read a book."


def test_flags_leave_out_no_question_when_the_reply_gives_a_sentence():
    assert "no question" not in ct.flags(SAYS, ["Ah, I mean what you did on the weekend.",
                                                 "You could answer like this.", ">> I stayed home and read a book."])
    assert "no question" in ct.flags("Sounds fun.", ["Sounds fun."])


def test_say_flags_pass_a_reply_of_the_right_shape():
    assert ct.say_flags("Oh, a family beach day! You can tell me like this.",
                        "I went to the beach with my family.") == []
    assert ct.say_flags("Ah, I mean your lunch. Try it this way:", "I had pizza for lunch.", non_answer=True) == []


def test_say_flags_are_empty_without_a_sentence():
    assert ct.say_flags("Nice! What did you eat?", None) == []


def test_say_flags_catch_a_question_or_more_words_after_the_sentence():
    f = ct.say_flags("Oh, pizza! Try this one.", "I had pizza for dinner. What about you?")
    assert "question after the sentence" in f and "more after the sentence" in f
    assert "question after the sentence" not in ct.say_flags("Oh, pizza! Try this one.", "I had pizza for dinner.")


def test_say_flags_count_the_sentence_words():
    twelve = "I went to the market near my house with my mom yesterday."
    assert ct.say_flags("Sure.", twelve) == []
    assert "sentence 13 words" in ct.say_flags("Sure.", "I went to the big market near my house with my mom yesterday.")


def test_say_flags_catch_a_question_or_a_long_lead_before_the_sentence():
    assert "question before the sentence" in ct.say_flags("Pizza? What else did you have? Say it like this.",
                                                          "I had pizza for dinner.")
    lead = ("Oh wow, a whole day at the beach with your family sounds really lovely and relaxing to me, "
            "so here is a way you can say it.")
    assert "long lead" in ct.say_flags(lead, "I went to the beach.")
    assert "long lead" in ct.say_flags("Oh, nice. A beach day. Sounds fun. Say it like this.", "I went to the beach.")


def test_say_flags_catch_praise_first_only_after_a_non_answer():
    lead = "Great answer! I mean what you did. Say it like this."
    assert "praise" in ct.say_flags(lead, "I cleaned my room.", non_answer=True)
    assert "praise" in ct.say_flags("Nice! I mean what you did. Say it like this.", "I cleaned my room.",
                                    non_answer=True)
    assert "praise" not in ct.say_flags(lead, "I cleaned my room.")
    # praise later, not in the first sentence, is not counted
    assert "praise" not in ct.say_flags("Ah, I mean what you did. A great way to say it:", "I cleaned my room.",
                                        non_answer=True)


def test_praises_counts_the_listed_praise_words_only():
    assert ct.praises("Perfect! So you stayed home all day?")
    assert ct.praises("Good job. What did you watch?")
    assert ct.praises("Well done! Was it fun?")
    assert ct.praises("Nice try! What did you watch?")
    assert not ct.praises("Oh, a quiet weekend at home. What did you watch?")


def test_asks_again_catches_a_request_to_say_the_sentence_again():
    assert ct.asks_again("Hmm, try saying it again: I had noodles.")
    assert ct.asks_again("Can you say that sentence again?")
    assert ct.asks_again("Let's try the sentence one more time.")
    assert not ct.asks_again("A noodle shop near work sounds handy! Do you go there often?")


def test_handing_is_the_last_sentence_before_the_marker():
    assert ct.handing("Oh, the beach! You can tell me like this.") == "You can tell me like this."
    assert ct.handing("Here is one way:") == "Here is one way:"
    assert ct.handing("") == ""


def test_repeats_count_handing_words_said_before():
    got = ["You can tell me like this.", "In English, you'd say this.", "you can tell me like this:",
           "Try it this way.", "In English, you'd say this!"]
    assert ct.repeats(got) == 2
    assert ct.repeats([]) == 0


def test_handed_before_compares_with_ryans_earlier_handing_words_only():
    turns = ["What did you do?", "Weekend good.", ct.gave("Ah, I meant what you did. Tell me like this.", "I rested."),
             "I rested.", "Nice. Where do you walk? Tell me like this.", "Park."]
    assert ct.handed_before(turns, "Oh, a park! tell me like this")
    assert not ct.handed_before(turns, "Oh, a park! Here is the park one.")
    # a reply without a sentence (turns[4]) is not counted, nor the learner's turns
    assert not ct.handed_before(["Hi!", "Tell me like this."], "Tell me like this.")


def test_gave_builds_a_reply_the_way_the_server_sends_it_back():
    assert ct.gave("Oh, noodles! Like this.", "I had noodles.") == "Oh, noodles! Like this.\n>> I had noodles."


def test_the_say_cases_are_made_up_and_named_by_what_they_try():
    assert len(ct.SAY_CASES) == 7 and len(ct.NO_SAY_CASES) == 5
    for name, turns in ct.SAY_CASES + ct.NO_SAY_CASES:
        assert len(turns) % 2 == 0, name  # Ryan's opener first, the learner last
    assert {n for n, _ in ct.SAY_CASES} <= ct.SAY_DUE
    assert not {n for n, _ in ct.NO_SAY_CASES} & ct.SAY_DUE
    # the existing cases where Ryan now gives a sentence: how to say, in English or Korean, and a Korean answer
    assert {"how do you say", "ko: how to say", "ko: answer", "ko: mixed"} <= ct.SAY_DUE
    assert ct.NON_ANSWERS <= {n for n, _ in ct.SAY_CASES}


def test_the_after_say_cases_carry_ryans_sentence_and_the_helped_mark():
    cases = dict(ct.AFTER_SAY_CASES)
    helped, other = cases["after: said it"], cases["after: other words"]
    for turns in (helped, other):
        assert "\n" + ct.TALK_SAY + " " in turns[-2]
    assert helped[-1].endswith("\n" + TALK_HELPED_RYAN)
    assert TALK_HELPED_RYAN not in other[-1]


def test_all_cases_keep_the_old_numbers_and_add_the_new_ones_last():
    cases = ct.all_cases()
    old = len(ct.CASES) + len(ct.KOREAN_CASES) + len(ct.TOPIC_CASES) + 2 * len(ct.MISTAKES)
    assert [c[0] for c in cases[:len(ct.CASES)]] == [n for n, _ in ct.CASES]
    new = [c[0] for c in cases[old:]]
    assert new == [n for n, _ in ct.SAY_CASES + ct.NO_SAY_CASES + ct.AFTER_SAY_CASES]


def test_pick_reads_numbers_and_ranges():
    assert ct.pick("3") == [3]
    assert ct.pick("33-35,40") == [33, 34, 35, 40]


def test_flags_catch_rule_words_said_aloud():
    # Ryan once read a rule out ("A name alone doesn't answer a where question, so give a sentence.") and once
    # talked about the format (2026-12-19 measure)
    assert "rule words" in ct.flags("A name alone doesn't answer a where question, so give a sentence.",
                                    ["A name alone doesn't answer a where question, so give a sentence."])
    assert "rule words" in ct.flags("Wait, I need to follow the format. Here is my reply.", ["x"])
    assert "rule words" not in ct.flags("A river park sounds lovely. Do you go there often?", ["x"])


def test_praise_first_counts_warm_approval_openers_after_a_non_answer():
    # a non-answer gets a plain reaction, not approval (spec talk-say-it 2): glad, good to hear, sounds good
    for lead in ("Glad to hear it! I asked what you did. Try this.", "Good to hear. Tell me what you did like this.",
                 "Sounds good! Here is your dinner in a sentence."):
        assert "praise" in ct.say_flags(lead, "I had pizza for dinner.", non_answer=True), lead
    assert "praise" not in ct.say_flags("Oh, pizza. Here is your dinner in a sentence.", "I had pizza for dinner.",
                                        non_answer=True)


def test_say_flags_catch_remarks_on_how_the_learner_answered():
    for lead in ("You said the weekend was good, but I meant what you did. Try this.",
                 "Pizza. You gave me just one word, so say this.", "Let's put it in a full sentence.",
                 "You answered in Korean, so here it is in English."):
        assert "remark" in ct.say_flags(lead, "I rested at home.", non_answer=True), lead
    assert "remark" not in ct.say_flags("Ah, your weekend plans. Here is one about your Saturday.",
                                        "I rested at home.", non_answer=True)


def test_say_flags_count_a_reaction_over_five_words():
    assert "reaction 6 words" in ct.say_flags("Oh, a picnic in the park! Tell me like this.", "I had a picnic.")
    assert not [f for f in ct.say_flags("Oh, a picnic! Tell me like this.", "I had a picnic.")
                if f.startswith("reaction")]


def test_here_is_counts_handing_words_that_open_with_here_is():
    assert ct.here_is(["Here is how to say it.", "Here's one for your trip.", "Try this one.", "here is a way."]) == 3
    assert ct.here_is([]) == 0
