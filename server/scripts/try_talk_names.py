"""See how the real quick model names free talks (spec talk-history 3). Real Claude API, costs money: ten calls on the
quick model, under 0.2 cents together. A failed call is not sent again.

The ten talks are made up (public repository). Each is a free-talk record that goes through `name_input` and
`Claude.name_talk` as on the server. A name over 15 characters (what the prompt asks for) or no name is marked.

Run in server/:
    uv run python scripts/try_talk_names.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import anthropic  # noqa: E402

from je_server.claude import QUICKS, Claude, ClaudeUnavailable  # noqa: E402
from je_server.config import load_settings  # noqa: E402
from je_server.models import Frame, Roleplay, ScriptLine  # noqa: E402
from je_server.talk_history import name_input  # noqa: E402

ASKED = 15  # the length the prompt asks for; the server takes up to 30


def ryan(text: str, **more) -> dict:
    return {"speaker": "ryan", "kind": "reply", "text": text, **more}


def me(text: str, **more) -> dict:
    return {"speaker": "user", "kind": "turn", "text": text, **more}


def ask(text: str) -> dict:
    return {"speaker": "user", "kind": "ask", "text": text}


def a_talk(number: int, lines: list[dict]) -> Roleplay:
    frame = Frame(title_ko="자유 대화", user_role_ko="나", ryan_role_ko="라이언", place_ko="어디서나",
                  goal_ko="편하게 말하기")
    return Roleplay(id=f"{number:012x}", created="2026-12-22T10:00:00", situation="자유 대화", frame=frame,
                    lines=[ScriptLine(idx=i, **line) for i, line in enumerate(lines)], kind="talk")


def long_talk() -> list[dict]:
    """Gardening on a balcony, well past the 4,000 characters that are sent."""
    lines = [ryan("Hi! What have you been up to lately?"),
             me("I started growing vegetables on my balcony."),
             ryan("That sounds fun. What did you plant first?")]
    plants = ["tomatoes", "lettuce", "basil", "peppers", "strawberries", "mint", "carrots", "spinach"]
    for round_no in range(1, 6):
        for plant in plants:
            lines.append(me(f"In week {round_no} I checked the {plant} every morning and gave them a little water."))
            lines.append(ryan(f"Nice. How are the {plant} doing now, and do they get enough sun there?"))
    return lines


TALKS: list[tuple[str, list[dict]]] = [
    ("weekend small talk", [
        ryan("Hey! How was your weekend?"),
        me("It was good. I went hiking with my friend."),
        ryan("Nice! Was the trail hard?"),
        me("A little, but the view at the top was great."),
        ryan("I bet. Would you go again?"),
        me("Yes, maybe next month."),
    ]),
    ("food small talk", [
        ryan("What did you have for lunch today?"),
        me("I made kimchi fried rice."),
        ryan("Yum. Do you cook often?"),
        me("Only simple things. I want to learn pasta."),
        ryan("Start with a garlic oil pasta. It takes fifteen minutes."),
        me("I will try it tonight."),
    ]),
    ("weather small talk", [
        ryan("It's pretty cold today, isn't it?"),
        me("Yes, it snowed this morning."),
        ryan("Do you like snow?"),
        me("I like watching it, but I don't like walking on it."),
        ryan("Fair enough. What's your favorite season?"),
        me("Fall, because it's cool and dry."),
    ]),
    ("asked in Korean: ordering coffee", [
        ryan("Hi there! What's on your mind?"),
        ask("카페에서 얼음 적게 넣어 달라고 어떻게 말해?"),
        ryan("You can say, \"Could I get that with light ice?\""),
        me("Could I get that with light ice?"),
        ryan("Perfect. Anything else for your order?"),
        ask("우유를 두유로 바꿔 달라는 건?"),
        ryan("Try, \"Can you swap the milk for soy milk?\""),
    ]),
    ("asked in Korean: the difference between two words", [
        ryan("Good to see you! Any questions today?"),
        ask("borrow랑 lend가 뭐가 달라?"),
        ryan("You borrow from someone, and you lend to someone."),
        me("Can I borrow your pen?"),
        ryan("Sure, I can lend it to you."),
        ask("그럼 돈 빌려줬다는 어떻게 말해?"),
        ryan("\"I lent him some money.\""),
    ]),
    ("written text said sentence by sentence: self-introduction", [
        ryan("Hi! What would you like to do today?"),
        ask("써 온 자기소개를 한 문장씩 따라 말해 볼게."),
        ryan("Great, go ahead with the first sentence."),
        me("Hello, my name is Minsu and I live in a small town."),
        ryan("Good. Next one."),
        me("I work at a library and I love organizing books."),
        ryan("Nice and clear. Next one."),
        me("In my free time, I ride my bike along the river."),
        ryan("Well done. Any more?"),
        me("I'm learning English because I want to travel."),
    ]),
    ("written text said sentence by sentence: a travel story", [
        ryan("Hey! What are we working on?"),
        me("I wrote a story about my trip. I will read it sentence by sentence."),
        ryan("Sure, I'm listening."),
        me("Last summer I took a train to a quiet beach town."),
        ryan("Good. Go on."),
        me("I got lost on the way to the guesthouse."),
        ryan("Uh oh. And then?"),
        me("An old lady showed me the way and gave me a peach."),
        ryan("How sweet. Next sentence?"),
        me("It was the best peach I have ever had."),
    ]),
    ("short talk, two turns", [
        ryan("Hi! How are you doing today?"),
        me("I'm a bit tired. I didn't sleep well."),
        ryan("Sorry to hear that. Was something on your mind?"),
        me("No, my neighbor's dog barked all night."),
        ryan("Oh no, that's rough."),
    ]),
    ("long talk, cut at 4,000 characters", long_talk()),
    ("a turn dropped and said again", [
        ryan("What are your plans for the holidays?"),
        me("I will visit my dentist.", dropped=True),
        ryan("Oh, is your tooth bothering you?", dropped=True),
        me("I will visit my grandparents."),
        ryan("That's lovely. What will you do there?"),
        me("We will make dumplings together."),
        ryan("Sounds delicious. Are you good at folding them?"),
        me("Not really, mine always open."),
    ]),
]


class OneRequest(Claude):
    """`name_talk` is a live call, which on the server is sent once more after a failure (`LIVE_OPTIONS`). Here each
    talk is at most one request, so a run is at most ten."""

    def _client(self, live: bool):
        return self.client


def make_claude(api_key: str, quick: dict, **client_options) -> Claude:
    client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=0, timeout=30, **client_options)
    return OneRequest(client, quick=quick)


async def main() -> None:
    s = load_settings()
    claude = make_claude(s.anthropic_api_key, QUICKS[s.claude_quick])
    print(f"model: {claude.quick['model']}")
    marked = 0
    for number, (about, lines) in enumerate(TALKS, 1):
        sent = name_input(a_talk(number, lines))
        try:
            name = await claude.name_talk(sent)
        except ClaudeUnavailable as e:
            name, mark = None, f"  <- no answer ({e})"
        else:
            mark = "  <- no name" if name is None else f"  <- over {ASKED}" if len(name) > ASKED else ""
        marked += bool(mark)
        length = 0 if name is None else len(name)
        print(f"{number:2}. {about} ({len(sent)} chars sent): {name!r} [{length}]{mark}")
    print(f"marked: {marked}/{len(TALKS)}")


if __name__ == "__main__":
    asyncio.run(main())
