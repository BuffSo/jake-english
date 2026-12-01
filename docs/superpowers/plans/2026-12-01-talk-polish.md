# 자유 대화 다듬기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 자유 대화에서 섞어 말한 영어 차례를 영어 차례로 남기고, 통역을 해요체로 맞추고 따옴표를 정리하고, 첫 질문을 주제를 묻는 말로 바꾼다.

**Architecture:** 맥 서버(`server/je_server`)만 바꾼다. 새 모듈 `mixed.py`가 두 받아쓰기의 한글 소리를 맞대고, `talk.Talks._hear`가 그 값으로 차례 종류를 정한다. 통역은 `Claude.interpret`에 말투 인자를 더하고 글 정리를 서버에서 한다. 첫 질문과 대화 상대 지시문은 `phrases.py`, `prompts.py`의 글만 바꾼다.

**Tech Stack:** Python 3, pytest(anyio), cmudict, difflib, whisper.cpp(시험 서버), Claude API(실제 모델 확인).

**Spec:** `docs/superpowers/specs/2026-12-01-talk-polish-design.md`

## Global Constraints

- 받아쓴 글, 녹음, 맥 기록에서 온 문장(라이언 답, 통역 포함)은 시험, 주석, 문서, 커밋에 쓰지 않는다. 시험 문장은 지어낸다(`REVIEW.md` 「공개 저장소 노출」).
- 로그에는 숫자만 남긴다. 받아쓴 글을 남기지 않는다(`REVIEW.md` 「녹음 처리」).
- 같은 소리 비율 기준: `SAME_SOUND = 0.6`(이상이면 영어 차례). 맞는 자모 덩어리는 2자모 이상만 센다. (구현 뒤 리뷰에서 0.7로 올리고 사전 낱말 조건 `KNOWN_MIN`을 더했다. 스펙 1.)
- 확률 기준 `KOREAN_P = 0.98`은 바꾸지 않는다.
- 자유 대화 통역 말투: `"해요체"`. 역할극에는 말투를 넘기지 않는다.
- 첫 질문 넷(이 글 그대로): "Hi! What would you like to talk about today?", "Hey! What do you feel like talking about today?", "Hi there! Is there anything you'd like to talk about?", "Hello! What's on your mind today? We can talk about anything."
- 커밋: Conventional Commits 영어, scope `server`, AI 서명 없음, `git commit -F - <<'EOF'`. worktree에서는 `/usr/bin/git`.
- 시험 명령은 `server/`에서 `uv run pytest -q ...`.

## Review Focus

- 영어 받아쓰기에 영어 낱말이 하나도 없거나(받아쓰기가 `-`만 낸 일) 한국어 받아쓰기에 한글·로마자가 없을 때: 같은 소리 비율 0, 한국어 차례 그대로. → Task 1 `test_same_sound_empty_sides`.
- 발음 규칙에 구멍이 있는 낱말(`hangul.reading`이 KeyError 등을 냄)이 와도 차례가 멈추지 않는다. → Task 1 `test_reading_never_raises`.
- 아포스트로피가 든 영어 낱말(I'm, don't, 굽은 ’)도 사전 읽기로 간다. → Task 1 `test_same_sound_contractions`.
- 통역 글의 굽은 따옴표(‘ ’ “ ”)와 「」도 지우고, 영어 낱말 안의 아포스트로피는 남긴다. → Task 3 `test_tidy_ko`.
- 첫 질문 수가 10에서 4로 줄어도 맥에 남은 번호(예: 7)로 이어진다. → Task 4 `test_openers_wrap_after_the_last`(4개 기준으로 고침).

---

### Task 1: 두 받아쓰기의 같은 소리 비율 (`mixed.py`)

**Files:**
- Create: `server/je_server/mixed.py`
- Test: `server/tests/test_mixed.py`

**Interfaces:**
- Consumes: `hangul.reading(word) -> str | None`, `hangul._compose(syllables)`, `hangul.INITIALS/MEDIALS/FINALS`.
- Produces: `same_sound(english: str, korean: str) -> float` (0.0~1.0, 두 몫 중 작은 쪽), `romanized(word: str) -> str`(로마자 표기를 거꾸로 옮긴 한글, 못 옮기면 ""), `SAME_SOUND = 0.6`.

- [ ] **Step 1: 실패하는 시험을 쓴다** (모두 지어낸 글)

```python
from je_server.mixed import SAME_SOUND, romanized, same_sound

def test_romanized_reads_korean_words_whisper_wrote_in_latin():
    assert [romanized(w) for w in ("japchae", "naengmyeon", "gamjatang", "Jeonju", "tteokbokki")] == \
        ["잡채", "냉면", "감자탕", "전주", "떡보끼"]

def test_english_written_in_hangul_is_the_same_sound():
    assert same_sound("I went to the market.", "아이 웬트 투 더 마켓") >= SAME_SOUND

def test_latin_words_with_a_korean_dish_are_the_same_sound():
    assert same_sound("I ate gamjatang for lunch.", "I ate 감자탕 for lunch.") >= SAME_SOUND

def test_a_translated_korean_question_is_not():
    assert same_sound("How do you say I went to the river?", "강가에 갔다는 말은 어떻게 해요?") < SAME_SOUND
    assert same_sound("What does piece of cake mean?", "피스 오브 케이크가 무슨 뜻이에요?") < SAME_SOUND

def test_one_english_word_in_long_korean_is_not():
    assert same_sound("Ryan.", "라이언이 말한 게 너무 빨라서 하나도 못 알아들었어요") < SAME_SOUND

def test_same_sound_empty_sides():
    assert same_sound("-", "다시 할게요") == 0.0 and same_sound("I see.", "...") == 0.0

def test_same_sound_contractions():
    assert same_sound("I'm fine, I don’t mind.", "아임 파인 아이 돈트 마인드") >= SAME_SOUND

def test_reading_never_raises(monkeypatch):
    from je_server import hangul
    monkeypatch.setattr(hangul, "reading", lambda w: (_ for _ in ()).throw(KeyError(w)))
    assert 0.0 <= same_sound("I went home.", "아이 웬트 홈") <= 1.0
```

- [ ] **Step 2: 시험이 실패하는지 본다** — Run: `uv run pytest -q tests/test_mixed.py` / Expected: `ModuleNotFoundError: je_server.mixed`
- [ ] **Step 3: `mixed.py`를 쓴다.** 낱말 읽기는 `hangul.reading`(KeyError, ValueError, IndexError는 None으로)이고, 없거나 빈 값이면 `romanized`. 글을 한글 소리로 바꿀 때 한글 음절은 그대로, 로마자 낱말은 읽기로, 나머지는 버린다. 자모로 풀어 `difflib.SequenceMatcher(None, a, b, autojunk=False)`의 맞는 덩어리 중 크기 2 이상만 더한 수를 두 길이로 나눠 작은 쪽을 돌려준다. 한쪽이 비면 0.0. `romanized`는 모음 덩어리(yae, yeo, wae, ae, ya, eo, ye, wa, oe, yo, wo, we, wi, yu, eu, ui, a, e, i, o, u, y)와 자음 덩어리를 번갈아 읽고, 모음 사이 자음 덩어리의 끝(kk, tt, pp, ss, jj, ch, sh 또는 한 글자)을 다음 음절 첫소리로, 앞의 나머지(ng, k, g, n, t, d, l, r, m, p, b)를 앞 음절 받침으로 둔다. 모듈 머리 주석에 잰 값(스펙 1 「기준」)을 적는다.
- [ ] **Step 4: 시험이 통과하는지 본다** — Run: `uv run pytest -q tests/test_mixed.py` / Expected: all pass. 같은 소리 계산 시간도 잰다(`python -m timeit`, 긴 문장 한 쌍). 1밀리초 안팎이 아니면 기록한다.
- [ ] **Step 5: 커밋** — `feat(server): add same-sound share of the two free-talk transcripts`

### Task 2: 섞어 말한 차례를 영어 차례로 (`talk._hear`)

**Files:**
- Modify: `server/je_server/talk.py` (`_hear`, `turn`의 로그 줄, 머리 주석)
- Test: `server/tests/test_talk.py`

**Interfaces:**
- Consumes: Task 1 `same_sound`, `SAME_SOUND`.
- Produces: `Talks._hear(...) -> tuple[str, bool, float, float | None]` — (보일 글, 한국어인가, 한국어일 확률, 같은 소리 비율 또는 None). None은 맞대 보지 않은 차례.

- [ ] **Step 1: 실패하는 시험을 쓴다** (test_talk.py, 지어낸 글)

```python
async def test_korean_by_probability_with_english_sounds_stays_english(talks, engine, speech_bytes, fake_whisper, fake_claude):
    fake_whisper.by_lang = {"en": "I went to the market.", "ko": "아이 웬트 투 더 마켓"}
    fake_whisper.korean_p = 0.999
    rp = await talks.create()
    ev = await run(talks, rp.id, speech_bytes)
    assert fake_whisper.langs == ["en", "ko"]
    assert ev[0] == {"type": "heard", "text": "I went to the market.", "n": 1, "idx": 1, "korean": False}
    assert engine.load(rp.id).lines[1].kind == "turn"
    assert fake_claude.talk_calls[-1][-1]["content"] == "I went to the market."

async def test_korean_by_probability_with_a_korean_dish_stays_english(...):
    # by_lang en "I ate gamjatang for lunch.", ko "I ate 감자탕 for lunch.", p 0.99 → korean False, text English, kind "turn"

async def test_hangul_in_the_english_transcript_is_not_compared(...):
    # by_lang en "오늘은 그냥 I just relaxed", ko "오늘은 그냥 I just relaxed", p 0.99 → korean True, kind "ask"
```

로그 시험(`test_turn_log_has_times_and_counts_only`)에 `same_sound=-` (맞대지 않은 차례)를 더하고, 새 시험 하나: 확률로만 한국어이고 소리가 다른 차례는 `same_sound=0.` 꼴 숫자가 남고 받아쓴 두 글은 로그에 없다.

- [ ] **Step 2: 시험이 실패하는지 본다** — Run: `uv run pytest -q tests/test_talk.py -k "english_sounds or korean_dish or not_compared or log"` / Expected: 새 시험 FAIL
- [ ] **Step 3: `_hear`를 고친다.** 영어 받아쓰기에 한글이 없고 확률로만 한국어인 차례에서, 다시 받아쓴 글에 한글이 있으면 `same_sound(heard, again)`을 재고, `SAME_SOUND` 이상이면 `korean = False`(영어 글을 보임), 아니면 지금처럼 한국어 글. 로그 줄에 `same_sound=%s`(값이 있으면 `%.2f`, 없으면 `-`)를 `korean_p=` 뒤에 더한다.
- [ ] **Step 4: 시험이 통과하는지 본다** — Run: `uv run pytest -q tests/test_talk.py` / Expected: all pass
- [ ] **Step 5: 커밋** — `fix(server): keep a free-talk turn english when korean repeats its sounds`

### Task 3: 자유 대화 통역의 해요체와 따옴표 정리

**Files:**
- Modify: `server/je_server/prompts.py` (`INTERPRET_SYSTEM`, 상수 `TALK_SPEECH = "해요체"`), `server/je_server/claude.py` (`interpret`, 새 `tidy_ko`), `server/je_server/engine.py` (`_make_ko`), `server/tests/fakes.py` (`FakeClaude.interpret`)
- Test: `server/tests/test_claude.py`, `server/tests/test_talk.py`, `server/tests/test_engine.py`

**Interfaces:**
- Produces: `Claude.interpret(frame, line, before, after, speech: str | None = None) -> str`; `claude.tidy_ko(text: str) -> str`; `prompts.TALK_SPEECH`.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_tidy_ko():
    from je_server.claude import tidy_ko
    assert tidy_ko("'버스를 타요.'라고 해 봐요.") == "버스를 타요라고 해 봐요."
    assert tidy_ko("“좋아요!”라고 말해요. ‘그래요’") == "좋아요라고 말해요. 그래요"
    assert tidy_ko("「역까지\n어떻게 가요?」") == "역까지 어떻게 가요?"
    assert tidy_ko("don't는 하지 마요예요") == "don't는 하지 마요예요"

async def test_interpret_passes_the_speech_level_when_given():
    # FakeAnthropic ko "버스 타요." → body has "말투": "해요체"; without speech the body has no "말투"
```

test_talk.py: 자유 대화를 만들고 `engine.ko(rp.id, 0)` → `fake_claude.interpret_calls[-1]["speech"] == TALK_SPEECH`. test_engine.py의 역할극 통역 시험에 `["speech"] is None`.

- [ ] **Step 2: 실패를 본다** — Run: `uv run pytest -q tests/test_claude.py tests/test_talk.py tests/test_engine.py -k "tidy or speech or interpret or ko"` / Expected: 새 시험 FAIL
- [ ] **Step 3: 구현한다.** `tidy_ko`: 줄바꿈과 여러 칸을 한 칸으로, 따옴표(`" “ ” 「 」 『 』 ‘`)를 모두 지우고, `'`와 `’`는 앞뒤가 모두 영문자가 아닐 때만 지우고, `(?<=[가-힣])[.?!]+(?=(?:이)?라고)` 를 지운다. `interpret`는 정리를 `tidy_ko`로 바꾸고, `speech`가 있으면 body에 `"말투": speech`를 더한다. `INTERPRET_SYSTEM`에 두 규칙을 더한다: 「말투」가 있으면 누가 한 말이든 모든 줄을 그 말투로; 말할 문장을 알려 주는 줄(Try saying, …)은 그 문장을 옮긴 뒤 따옴표 없이 「…라고 말해 봐요」. `engine._make_ko`는 `rp.kind == "talk"`면 `TALK_SPEECH`를 넘긴다. FakeClaude는 `speech`를 받아 기록한다.
- [ ] **Step 4: 통과를 본다** — Run: `uv run pytest -q` / Expected: all pass
- [ ] **Step 5: 실제 모델로 잰다.** 지어낸 자유 대화 줄 8개(라이언 답 넷, Try saying 줄 둘, 내 말 하나, 고친 문장 하나)를 Haiku로 바꾸기 전 지시문(git show HEAD~:…)과 후 지시문에 세 번씩. 해요체가 아닌 줄, 따옴표, 「.라고」를 센다. 스크립트는 scratchpad에 둔다. 값은 devlog와 가이드에.
- [ ] **Step 6: 커밋** — `fix(server): interpret free talk in 해요체 and drop stray quotes`

### Task 4: 첫 질문과 주제를 못 고를 때

**Files:**
- Modify: `server/je_server/phrases.py` (`TALK_OPENERS`, 주석), `server/je_server/prompts.py` (`TALK_SYSTEM`, 주석), `server/tests/test_phrases.py`, `server/tests/test_talk.py` (`test_openers_wrap_after_the_last`), `server/scripts/compare_talk_models.py` (경우 다섯), `docs/guide/DEVENV_시연_영상_만들기_20261109.md` (`talk.json` 예)
- Test: `server/tests/test_phrases.py`, `server/tests/test_talk.py`

- [ ] **Step 1: 시험을 고친다.** `test_openers_are_short_everyday_questions` → `test_openers_ask_what_to_talk_about`: 정확히 Global Constraints의 넷, 서로 다름, 모두 `?`를 포함하고 `talk about` 또는 `on your mind`가 있음, 한글 없음. `test_openers_wrap_after_the_last`는 `len(TALK_OPENERS) + 1`번 만들어 마지막이 첫 질문인지. `TALK_SYSTEM`에 주제 규칙이 있는지(`"two or three" in TALK_SYSTEM`).
- [ ] **Step 2: 실패를 본다** — Run: `uv run pytest -q tests/test_phrases.py tests/test_talk.py -k opener` / Expected: FAIL
- [ ] **Step 3: 구현한다.** `TALK_OPENERS`를 넷으로. `TALK_SYSTEM`의 「Follow what the learner wants to talk about.」 뒤에: 학습자가 주제가 없거나 모르겠다거나 아무거나라거나 라이언에게 고르라고 하면(한국어로도) 쉬운 일상 주제 두세 개를 한 문장으로 내놓고 어느 것이 좋은지 묻는다; 그래도 못 고르면 하나를 골라 쉬운 질문을 한다. `compare_talk_models.py` CASES에 「no topic」, 「no topic in Korean」(TALK_KOREAN 표시), 「anything」, 「you pick」, 「names a topic」을 첫 질문 넷 중 하나로 더하고, 시연 가이드의 `{"next": 5}` 예를 새 첫 질문으로 고친다.
- [ ] **Step 4: 통과를 본다** — Run: `uv run pytest -q` / Expected: all pass
- [ ] **Step 5: 실제 모델로 잰다.** `uv run python scripts/compare_talk_models.py --runs 3 --only N`으로 새 경우 다섯(Sonnet과 Haiku). 고를 거리를 내놓는지, 규칙 어김을 읽는다.
- [ ] **Step 6: 커밋** — `feat(server): open free talk by asking what to talk about`

### Task 5: 시험 서버, 폰, 문서, PR

- [ ] **Step 1: 시험 서버(8791, 데이터 사본, 이 브랜치 코드)에 학습자 목소리 녹음을 보낸다.** `scripts/try_talk.py --port 8791`로 섞은 녹음(한국어 억양 영어와 음식 이름), 한국어 질문, 영어를 보내 `korean`, 받아쓰기 시간, 첫 소리를 본다. `--end`로 섞은 차례가 고쳐 주기에 드는지 본다. 끝나면 녹음, 사본, 시험 서버를 정리한다.
- [ ] **Step 2: 폰(adb) 또는 이 앱 전용 에뮬레이터로** 시험 서버에 붙여 첫 질문, 통역(해요체), 섞은 녹음 차례를 본다. 폰 시험 녹음은 「머지 준비 됨」에 적는다.
- [ ] **Step 3: 가이드** `docs/guide/SPEECH_자유대화_기다림과_한국어_가르기_20261108.md`에 「섞어 말한 차례는 두 받아쓰기의 소리를 맞댄다」 절과 겪은 문제(맞는 영어 받아쓰기를 버림)를 더하고, 통역 따옴표는 같은 가이드나 통역 쪽 가이드에 한 절. 색인(`docs/guide/README.md`) 확인.
- [ ] **Step 4: devlog** `docs/devlog/2026-12-01-talk-polish.md`(양식 `docs/devlog/README.md`), 할 일 셋의 상태 줄을 완료로(02의 기록 인용은 설명으로 바꿈), 커밋.
- [ ] **Step 5: push, PR, pr-review, Actions, 「머지 준비 됨」을 main 세션(jake-english-fa)에.**
