import re

from je_server.phrases import ASK_AGAIN_VIDEO, ENGLISH_PHRASES, HOME_OPENINGS, HOME_VIDEOS, PHRASES


def test_jake_is_the_one_who_recommends():
    # 2026-11-05 the user: the recommendation comes from Jake, not Ryan, so Ryan says Jake will suggest one
    assert "Jake" in ENGLISH_PHRASES["ask_recommend"]


def test_greeting_does_not_name_the_learner():
    # 2026-11-05 the user: leave the name out (later it should be the signed-in person's name) and have Ryan
    # introduce himself instead
    for o in HOME_OPENINGS:
        assert "Jake" not in o.greeting and "Ryan" in o.greeting


def test_asking_again_neither_greets_nor_assumes_a_finished_roleplay():
    # 2026-11-06 the user: Ryan greets once, when the app starts; coming back to the first screen he only asks
    # again. The app cannot tell why the learner came back (done, or left halfway), so no 「수고했어요」.
    again = ENGLISH_PHRASES["ask_again"]
    assert "Hi" not in again and "Ryan" not in again and "job" not in again.lower()
    assert again not in [o.question for o in HOME_OPENINGS]


def test_ryan_asks_and_greets_in_english():
    # spec ryan-questions-english (user): what Ryan asks and greets with is English, on the first screen, in the
    # situation steps and at the end of a conversation. The words are the ones the user approved.
    assert ENGLISH_PHRASES == {
        "ask_again": "What do you want to practice next?",
        "ask_topic": "What topic do you want to practice?",
        "ask_how": "How do you want to choose a situation?",
        "ask_pick": "Pick a situation you want to try.",
        "ask_describe": "Tell me about the situation. You can speak or type.",
        "ask_recommend": "Do you want Jake to suggest one?",
        "closing_retry": "We're done! Nice work. Do you want to try the tricky lines again?",
        "closing_clean": "We're done! Nice work. You did really well today.",
        "closing_plain": "We're done! See you next time.",
    }


def test_corrections_and_problem_notices_stay_korean():
    # the other half of the rule (user): one name is never in both tables, so it has one language
    assert set(PHRASES) == {"no_speech", "retry_offscript", "claude_down", "too_long", "talk_no_fixes"}
    assert all(re.search(r"[가-힣]", text) for text in PHRASES.values())
    assert not set(ENGLISH_PHRASES) & set(PHRASES)


def test_three_openings_in_the_order_the_user_picked():
    # spec home-greeting-variety: three pairs taken in turn (user), none tied to the time of day (user). Each has the
    # video in which he says it (spec home-ryan-video)
    assert HOME_OPENINGS == (
        ("Hi, I'm Ryan. Good to see you again.", "What do you want to practice today?", "open-1.mp4"),
        ("Hi, it's Ryan. I'm glad you're here.", "What do you want to start with?", "open-2.mp4"),
        ("Hey, Ryan here. I'm ready when you are.", "What would you like to do first?", "open-3.mp4"),
    )


def test_the_first_screen_has_four_videos():
    assert ASK_AGAIN_VIDEO == "again.mp4"
    assert HOME_VIDEOS == {"open-1.mp4", "open-2.mp4", "open-3.mp4", "again.mp4"}


def test_ryan_does_not_say_roleplay():
    # spec review-screens 6: on screen and in Ryan's fixed lines the roleplay is 「대화」
    assert not [t for t in PHRASES.values() if "역할극" in t]
    assert not [t for t in ENGLISH_PHRASES.values() if "role" in t.lower()]


def test_plain_closing_does_not_praise():
    # spec record-cancel-skip 3: no line was said, so nothing the Mac heard to praise
    plain = ENGLISH_PHRASES["closing_plain"].lower()
    assert "nice work" not in plain and "well" not in plain


def test_openers_ask_what_to_talk_about():
    # spec talk-polish 3: the first question asks what the learner wants to talk about (user), four of the same
    # meaning taken in turn (AI), easy English, no Korean
    from je_server.phrases import TALK_OPENERS

    assert TALK_OPENERS == (
        "Hi! What would you like to talk about today?",
        "Hey! What do you feel like talking about today?",
        "Hi there! Is there anything you'd like to talk about?",
        "Hello! What's on your mind today? We can talk about anything.",
    )
    for q in TALK_OPENERS:
        assert "?" in q and len(q.split()) <= 12 and not re.search(r"[가-힣]", q)


def test_ryan_offers_topics_when_the_learner_has_none():
    # spec talk-polish 3: two or three easy topics, then one of his own pick
    from je_server.prompts import TALK_SYSTEM

    words = " ".join(TALK_SYSTEM.split())
    assert "two or three easy everyday topics" in words and "pick one yourself" in words


def test_talk_phrases():
    from je_server.phrases import TALK_PHRASES

    # inside a free talk Ryan speaks only English (2026-11-08 user): easy English lines, apart from the Korean table
    assert set(TALK_PHRASES) == {"no_speech", "too_long", "claude_down"}
    assert TALK_PHRASES["no_speech"] == "Sorry, I didn't catch that. Could you say it again?"
    assert TALK_PHRASES["too_long"] == "That was a little long. Could you say it in a shorter way?"
    assert TALK_PHRASES["claude_down"] == "Sorry, I can't answer right now. Let's try again in a moment."
    assert not [t for t in TALK_PHRASES.values() if re.search(r"[가-힣]", t)]
    assert PHRASES["talk_no_fixes"] == "이번 대화에서는 고칠 곳을 찾지 못했어요. 수고했어요."
