from je_server.phrases import HOME_OPENINGS, HOME_PHRASES, PHRASES


def test_jake_is_the_one_who_recommends():
    # 2026-11-05 the user: the recommendation comes from Jake, not Ryan, so Ryan says Jake will suggest one
    assert "제이크" in PHRASES["ask_situation"] and "제이크" in PHRASES["ask_recommend"]
    assert "추천해 드릴" not in PHRASES["ask_situation"] + PHRASES["ask_recommend"]


def test_greeting_does_not_name_the_learner():
    # 2026-11-05 the user: leave the name out (later it should be the signed-in person's name) and have Ryan
    # introduce himself instead
    for greeting, _ in HOME_OPENINGS:
        assert "Jake" not in greeting and "Ryan" in greeting


def test_asking_again_neither_greets_nor_assumes_a_finished_roleplay():
    # 2026-11-06 the user: Ryan greets once, when the app starts; coming back to the first screen he only asks
    # again. The app cannot tell why the learner came back (done, or left halfway), so no 「수고했어요」.
    again = HOME_PHRASES["ask_again"]
    assert "Hi" not in again and "Ryan" not in again and "job" not in again.lower()
    assert again not in [question for _, question in HOME_OPENINGS]


def test_topic_steps_have_ryans_lines():
    # spec situation-topics 6: topic, how to pick, the list, describing it
    assert PHRASES["ask_topic"] == "어떤 주제로 연습해 볼까요?"
    assert PHRASES["ask_how"] == "어떻게 상황을 정할까요?"
    assert PHRASES["ask_pick"] == "해 보고 싶은 상황을 골라 주세요."
    assert PHRASES["ask_describe"] == "어떤 상황인지 말하거나 써 주세요."


def test_first_screen_lines_are_english():
    # spec home-greeting-english: Ryan greets and asks in English, so each start is a bit of English to hear; what to
    # practise, not how to talk (spec review-screens 1: 「복습하기」 is not a way of talking)
    assert HOME_PHRASES == {"ask_again": "What do you want to practice next?"}
    assert not set(HOME_PHRASES) & set(PHRASES)


def test_five_openings_in_the_order_the_user_heard():
    # spec home-greeting-variety: five pairs taken in turn (user), none tied to the time of day (user)
    assert HOME_OPENINGS == (
        ("Hi, I'm Ryan. Good to see you again.", "What do you want to practice today?"),
        ("Hey, it's Ryan. Welcome back.", "What should we practice today?"),
        ("Hi, it's Ryan. I'm glad you're here.", "What do you want to start with?"),
        ("Hello, it's Ryan. Let's speak some English.", "What do you want to try today?"),
        ("Hey, Ryan here. I'm ready when you are.", "What would you like to do first?"),
    )


def test_ryan_says_daehwa_not_roleplay():
    # spec review-screens 6: on screen and in Ryan's fixed lines the roleplay is 「대화」
    assert PHRASES["closing_retry"].startswith("대화 끝! 수고했어요.")
    assert PHRASES["closing_clean"].startswith("대화 끝! 수고했어요.")
    assert not [k for k, v in PHRASES.items() if "역할극" in v]


def test_plain_closing_does_not_praise():
    # spec record-cancel-skip 3: no line was said, so nothing the Mac heard to praise
    assert PHRASES["closing_plain"] == "대화 끝! 수고했어요."
    assert "잘했어요" not in PHRASES["closing_plain"]


def test_openers_ask_what_to_talk_about():
    # spec talk-polish 3: the first question asks what the learner wants to talk about (user), four of the same
    # meaning taken in turn (AI), easy English, no Korean
    import re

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
    import re

    from je_server.phrases import TALK_PHRASES

    # inside a free talk Ryan speaks only English (2026-11-08 user): easy English lines, apart from the Korean table
    assert set(TALK_PHRASES) == {"no_speech", "too_long", "claude_down"}
    assert TALK_PHRASES["no_speech"] == "Sorry, I didn't catch that. Could you say it again?"
    assert TALK_PHRASES["too_long"] == "That was a little long. Could you say it in a shorter way?"
    assert TALK_PHRASES["claude_down"] == "Sorry, I can't answer right now. Let's try again in a moment."
    assert not [t for t in TALK_PHRASES.values() if re.search(r"[가-힣]", t)]
    assert PHRASES["talk_no_fixes"] == "이번 대화에서는 고칠 곳을 찾지 못했어요. 수고했어요."
