"""Things Ryan always says the same way, made once when the server starts. What he asks and greets with is English, in
his English voice; corrections and problem notices are Korean, in his Korean voice (user, spec
docs/superpowers/specs/2026-12-22-ryan-questions-english-design.md)."""
from typing import NamedTuple

PHRASES: dict[str, str] = {
    "no_speech": "잘 안 들렸어요. 한 번 더 말해 줄래요?",
    "retry_offscript": "이번에는 대사를 그대로 따라 말해 볼까요?",
    "claude_down": "지금은 제가 대답할 수 없어요. 맥의 인터넷 연결을 확인해 주세요.",
    "too_long": "녹음이 너무 길어요. 한 문장씩 짧게 말해 볼까요?",
    # free talk (spec free-talk-design 2): said when the talk had nothing to fix
    "talk_no_fixes": "이번 대화에서는 고칠 곳을 찾지 못했어요. 수고했어요.",
}

# What Ryan asks and greets with, so the app is a bit of English to hear from its first screen on (user, spec
# docs/superpowers/specs/2026-12-22-home-greeting-english-design.md). Shown as they are, English only.
ENGLISH_PHRASES: dict[str, str] = {
    # coming back to the first screen: a greeting and its question play once, when the app starts (2026-11-06 user)
    "ask_again": "What do you want to practice next?",
    # the situation screen's steps (spec situation-topics 2, 6)
    "ask_topic": "What topic do you want to practice?",
    "ask_how": "How do you want to choose a situation?",
    "ask_pick": "Pick a situation you want to try.",
    "ask_describe": "Tell me about the situation. You can speak or type.",
    "ask_recommend": "Do you want Jake to suggest one?",
    # the end of a conversation
    "closing_retry": "We're done! Nice work. Do you want to try the tricky lines again?",
    "closing_clean": "We're done! Nice work. You did really well today.",
    # no line was said inside the roleplay (all skipped, or only words to teacher Ryan): nothing heard to praise (spec
    # record-cancel-skip 3)
    "closing_plain": "We're done! See you next time.",
}

# Ryan's greeting and question at a start of the app, `/home`'s `greeting` and `ask_mode`: three pairs taken in turn,
# one per start, so the same words never come twice in a row (user, spec
# docs/superpowers/specs/2026-12-22-home-greeting-variety-design.md). None is tied to the time of day (user). `video`
# is the file in the data folder's videos/ in which Ryan says exactly this pair (ADR-0018). Changing the words of a pair
# means a video to make; until it is made, give the pair a new file name, so the old video does not say other words
# than these. With no such file the app plays the sounds.
class Opening(NamedTuple):
    greeting: str
    question: str
    video: str


HOME_OPENINGS: tuple[Opening, ...] = (
    Opening("Hi, I'm Ryan. Good to see you again.", "What do you want to practice today?", "open-1.mp4"),
    Opening("Hi, it's Ryan. I'm glad you're here.", "What do you want to start with?", "open-2.mp4"),
    Opening("Hey, Ryan here. I'm ready when you are.", "What would you like to do first?", "open-3.mp4"),
)
# The video of ENGLISH_PHRASES["ask_again"], under the same rule.
ASK_AGAIN_VIDEO = "again.mp4"
# The only names `/videos/{name}` serves.
HOME_VIDEOS: frozenset[str] = frozenset({*(o.video for o in HOME_OPENINGS), ASK_AGAIN_VIDEO})

# Said in a free talk when its turn cannot be answered (spec free-talk-design 3, PR 2): English, in Ryan's English voice,
# because inside a free talk Ryan speaks only English (2026-11-08 user). Easy words; apart from the tables above, which
# have some of the same names.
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
