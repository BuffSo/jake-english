# 첫 화면 라이언 인사를 영어로 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 첫 화면의 라이언 인사와 두 질문을 영어 글과 라이언 영어 목소리로 바꾼다.

**Architecture:** 서버 `phrases.py`에 영어 묶음 `HOME_PHRASES`를 새로 두고 `PHRASES`에서 세 이름을 뺀다. `Engine.said`가 그 이름이면 영어 목소리 열쇠를 주고, `fixed_sounds`가 영어로 미리 만든다. `/home` 응답의 이름은 그대로라 앱은 고치지 않는다.

**Tech Stack:** Python(FastAPI, pytest), Expo 앱(손대지 않음)

**Spec:** `docs/superpowers/specs/2026-12-22-home-greeting-english-design.md`

## Global Constraints

- 문구 그대로: `greeting` = 「Hi, I'm Ryan. Good to see you again.」, `ask_mode` = 「What do you want to practice today?」, `ask_again` = 「What do you want to practice next?」
- 목소리: `("ryan", "english")`(1배속). 다른 `PHRASES`와 `TIPS`는 한국어 그대로.
- `/home`의 `lines` 이름 집합은 바뀌지 않는다.

## Review Focus

- 옛 한국어 인사 소리를 가리키는 열쇠가 남아 새 문장에 옛 소리가 나가는 것: 열쇠에 언어와 문장이 들어 있어 생기지 않는다. `/home`의 `audio`가 영어 목소리 열쇠인지 시험한다(Task 1).
- `Engine.said("greeting")`를 부르는 다른 곳이 한국어 목소리를 기대하는 것: `said`가 이름으로 갈라 주므로 부르는 곳은 고치지 않는다. 부르는 곳이 `/home`뿐인지 grep으로 본다.
- 대화 기록 지우기가 고정 소리를 지우는 것: `fixed_keys`가 `fixed_sounds`를 따르므로, 영어 첫 화면 소리가 `fixed_keys`에 드는지 시험한다(Task 1).

---

### Task 1: 서버의 첫 화면 영어 문장

**Files:**
- Modify: `server/je_server/phrases.py`(`PHRASES`에서 세 이름을 빼고 `HOME_PHRASES` 추가)
- Modify: `server/je_server/engine.py`(`said`, `fixed_sounds`)
- Modify: `server/je_server/app.py`(줄 이름 목록은 그대로, 주석만)
- Test: `server/tests/test_phrases.py`, `server/tests/test_engine.py`, `server/tests/test_api.py`

**Interfaces:**
- Produces: `HOME_PHRASES: dict[str, str]`(phrases.py), `Engine.said(name) -> Said`는 `HOME_PHRASES`의 이름이면 `voice.key("ryan", "english", text)`.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_phrases.py`: `test_first_screen_lines_are_english` — 세 문장이 Global Constraints 그대로이고 한글이 없다. `test_greeting_does_not_name_the_learner`는 `HOME_PHRASES["greeting"]`에 「Jake」가 없고 「I'm Ryan」이 있는지로 바꾼다. `test_asking_again_...`은 `HOME_PHRASES["ask_again"]`에 「Hi」, 「Ryan」, 「great job」이 없고 `ask_mode`와 다른지로 바꾼다. `test_first_screen_asks_what_to_practise`는 영어 문장 시험에 합친다. 세 이름이 `PHRASES`에 없다.
  - `test_engine.py`: `test_home_lines_are_ryans_english_sound` — `engine.said(n).audio == fake_voice.key("ryan","english",HOME_PHRASES[n])`; `test_fixed_phrases_are_checked`에 `HOME_PHRASES.values()`도 checked에 든다; `fixed_keys()`에 세 영어 열쇠가 든다.
  - `test_api.py`: `test_home_lists_fixed_lines`에 `j["lines"]["greeting"]["text"] == HOME_PHRASES["greeting"]`.
- [ ] **Step 2:** `cd server && uv run pytest tests/test_phrases.py tests/test_engine.py tests/test_api.py -q` → 새 시험 FAIL
- [ ] **Step 3:** 구현. `fixed_sounds`에 `(text, "ryan", "english") for text in HOME_PHRASES.values()`를 영어 줄에 더한다.
- [ ] **Step 4:** `cd server && uv run pytest -q` → 모두 PASS
- [ ] **Step 5:** 커밋 `feat(server): say ryan's first screen greeting in english`

### Task 2: PRD와 할 일

**Files:**
- Modify: `docs/PRD.md`(맨 위 「고침」, 「목소리와 역할」 라이언 줄, 「첫 화면」 둘째·첫째 줄)
- Add: `docs/todo/20261222_04_todo_home_greeting_in_english.md`(원래 폴더에서 복사, 상태 완료)

- [ ] **Step 1:** PRD 고치기: 인사와 질문이 영어(문구 그대로), 한국어 섀도잉 한마디는 영어 질문 뒤, 첫 화면 글은 영어만. 「목소리와 역할」 라이언의 언어 칸에 「첫 화면 인사와 질문은 영어」.
- [ ] **Step 2:** 앱 시험 `cd app && npx jest src/flow/homeLines.test.ts` PASS(코드 변경 없음 확인).
- [ ] **Step 3:** 커밋 `docs(prd): note ryan's english greeting on the first screen`

### Task 3: 실제로 듣고 보기

- [ ] 8792 포트에 데이터 사본으로 시험 서버를 띄워 `/home`을 받고, 세 소리를 whisper로 받아써 문장과 맞는지 본다.
- [ ] 에뮬레이터(jake-english AVD, 시작과 끝에 main에 알림)에서 시험 서버를 보게 한 앱으로 첫 화면을 찍어 영어 두 줄과 카드 셋이 다 보이는지 본다.
- [ ] 사본과 에뮬레이터 녹음을 지운다.
