"""Things Ryan always says the same way, made once when the server starts: Korean in Ryan's Korean voice, and the few
English ones apart from them in his English voice."""

PHRASES: dict[str, str] = {
    "ask_situation": "어떤 상황으로 연습해 볼까요? 말하거나 써 주세요. 정하기 어려우면 제이크가 추천해 줄 거예요.",
    "ask_recommend": "제이크에게 상황을 하나 추천받아 볼까요?",
    # the situation screen's steps (spec situation-topics 2, 6). ask_situation stays for an app from before topics.
    "ask_topic": "어떤 주제로 연습해 볼까요?",
    "ask_how": "어떻게 상황을 정할까요?",
    "ask_pick": "해 보고 싶은 상황을 골라 주세요.",
    "ask_describe": "어떤 상황인지 말하거나 써 주세요.",
    "closing_retry": "대화 끝! 수고했어요. 고칠 것이 남았던 대사를 다시 해 볼까요?",
    "closing_clean": "대화 끝! 수고했어요. 오늘 정말 잘했어요.",
    # no line was said inside the roleplay (all skipped, or only words to teacher Ryan): nothing heard to praise
    # (spec record-cancel-skip 3)
    "closing_plain": "대화 끝! 수고했어요.",
    "no_speech": "잘 안 들렸어요. 한 번 더 말해 줄래요?",
    "retry_offscript": "이번에는 대사를 그대로 따라 말해 볼까요?",
    "claude_down": "지금은 제가 대답할 수 없어요. 맥의 인터넷 연결을 확인해 주세요.",
    "too_long": "녹음이 너무 길어요. 한 문장씩 짧게 말해 볼까요?",
    # free talk (spec free-talk-design 2): said when the talk had nothing to fix
    "talk_no_fixes": "이번 대화에서는 고칠 곳을 찾지 못했어요. 수고했어요.",
}

# Ryan's greeting and questions on the first screen: English, in Ryan's English voice, so each start of the app is a bit
# of English to hear; his feedback stays Korean (spec docs/superpowers/specs/2026-12-22-home-greeting-english-
# design.md). Shown as they are, English only.
# A greeting and a question go together, `/home`'s `greeting` and `ask_mode`: five pairs taken in turn, one per start of
# the app, so the same words never come twice in a row (user, spec docs/superpowers/specs/2026-12-22-home-greeting-
# variety-design.md). None is tied to the time of day (user). Each pair is to get one talking video, so a pair changed
# or added here means a video to make.
HOME_OPENINGS: tuple[tuple[str, str], ...] = (
    ("Hi, I'm Ryan. Good to see you again.", "What do you want to practice today?"),
    ("Hey, it's Ryan. Welcome back.", "What should we practice today?"),
    ("Hi, it's Ryan. I'm glad you're here.", "What do you want to start with?"),
    ("Hello, it's Ryan. Let's speak some English.", "What do you want to try today?"),
    ("Hey, Ryan here. I'm ready when you are.", "What would you like to do first?"),
)
HOME_PHRASES: dict[str, str] = {
    # coming back to the first screen: a greeting and its question play once, when the app starts (2026-11-06 user)
    "ask_again": "What do you want to practice next?",
}

# Said in a free talk when its turn cannot be answered (spec free-talk-design 3, PR 2): English, in Ryan's English voice,
# because inside a free talk Ryan speaks only English (2026-11-08 user). Easy words; not in PHRASES, which are Korean.
TALK_PHRASES: dict[str, str] = {
    "no_speech": "Sorry, I didn't catch that. Could you say it again?",
    "too_long": "That was a little long. Could you say it in a shorter way?",
    "claude_down": "Sorry, I can't answer right now. Let's try again in a moment.",
}

# Sohee's fixed words in Sohee chance (spec free-talk-design 9), in her Korean voice. hint_start is said after the
# hint's Korean line, in one sound with it; hint_full when the full sentence is shown, made once ahead (`Engine.warm`).
SOHEE_PHRASES: dict[str, str] = {
    "hint_start": "이렇게 시작해 보세요.",
    "hint_full": "이렇게 말해 봐요.",
}

# Ryan's first question in a free talk: what the learner wants to talk about (spec
# docs/superpowers/specs/2026-12-01-talk-polish-design.md 3, the user: a fixed everyday question missed what the learner
# wanted to talk about). Four of the same meaning, so it does not sound like a recording (AI), taken in turn, not at
# random. The turn of the next one is kept in the Mac's records folder (`Store.load_talk`), so a restart goes on from
# where it was; a turn kept from the ten everyday questions before goes on by its remainder.
TALK_OPENERS: tuple[str, ...] = (
    "Hi! What would you like to talk about today?",
    "Hey! What do you feel like talking about today?",
    "Hi there! Is there anything you'd like to talk about?",
    "Hello! What's on your mind today? We can talk about anything.",
)
