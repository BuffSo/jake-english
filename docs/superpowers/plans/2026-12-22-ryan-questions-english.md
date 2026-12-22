# 라이언이 묻고 인사하는 말을 모두 영어로 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 상황 정하기의 다섯 질문과 대화 끝의 세 인사를 영어 글과 라이언 영어 목소리로 바꾼다.

**Architecture:** 서버 `phrases.py`의 `HOME_PHRASES`를 `ENGLISH_PHRASES`로 바꾸고 여덟 문장을 `PHRASES`에서 옮긴다. `Engine.said`와 `fixed_sounds`는 이 묶음을 따른다. 쓰이지 않는 `ask_situation`은 서버와 앱 타입에서 뺀다.

**Tech Stack:** Python(FastAPI, pytest), Expo 앱(타입과 시험만)

**Spec:** `docs/superpowers/specs/2026-12-22-ryan-questions-english-design.md`

## Global Constraints

- 여덟 문장은 스펙의 표 그대로다.
- 목소리는 `("ryan", "english")`. `PHRASES`에 남는 다섯(`no_speech`, `retry_offscript`, `claude_down`, `too_long`, `talk_no_fixes`)은 한국어 그대로.
- `/home`의 `lines`에서 빠지는 이름은 `ask_situation` 하나다.

## Review Focus

- 영어 글에 한국어 목소리 열쇠가 붙는 것: `ENGLISH_PHRASES`의 모든 이름을 돌며 열쇠를 본다(Task 1).
- 한 이름이 두 묶음에 다 있어 어느 말이 나갈지 헷갈리는 것: 두 묶음의 이름이 겹치지 않는지 본다(Task 1).
- 한 줄도 말하지 않은 대화를 칭찬하는 것: `closing_plain`에 「Nice work」와 「well」이 없는지 본다(Task 1).
- 글이 길어져 폭 360dp에서 버튼이 밀리는 것: `ask_describe`(입력칸과 버튼 둘)와 `closing_retry`(가장 긴 글)를 에뮬레이터로 본다(Task 3).

---

### Task 1: 서버의 영어 문장 묶음

**Files:**
- Modify: `server/je_server/phrases.py`, `server/je_server/engine.py`(`said`, `fixed_sounds`), `server/je_server/app.py`(`/home`의 이름)
- Modify: `app/src/api/types.ts`, `app/src/flow/homeLines.test.ts`(`ask_situation` 빼기), `contract/summary.json`(`say.text`를 `closing_retry` 영어 글로)
- Test: `server/tests/test_phrases.py`, `test_engine.py`, `test_api.py`, `test_picks.py`

**Interfaces:**
- Produces: `ENGLISH_PHRASES: dict[str, str]`(`HOME_PHRASES`를 대신함), 이름은 `ask_again`과 스펙의 여덟. `Engine.said(name) -> Said`는 그대로.

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_phrases.py`: `ENGLISH_PHRASES`가 아홉 문장과 정확히 같다. `PHRASES`와 이름이 겹치지 않는다. `ENGLISH_PHRASES`에 한글이 없고 `PHRASES`에는 모두 한글이 있다. `closing_plain`에 「nice work」, 「well」이 없다. `ask_recommend`에 「Jake」가 있다.
  - `test_engine.py`: `ENGLISH_PHRASES`의 모든 이름이 영어 목소리 열쇠이고 `fixed_keys()`에 든다. `said("no_speech")`는 한국어 목소리 열쇠다.
  - `test_api.py`: `/home`의 이름 집합에서 `ask_situation`이 빠지고, `ask_*` 글이 `ENGLISH_PHRASES`와 같다.
  - `test_picks.py`: 기준 녹음 시험의 `ask_topic`을 한국어로 남는 `no_speech`로 바꾼다.
- [ ] **Step 2:** `cd server && uv run pytest tests/test_phrases.py tests/test_engine.py tests/test_api.py tests/test_picks.py -q` → FAIL
- [ ] **Step 3:** 구현
- [ ] **Step 4:** `cd server && uv run pytest -q`, `cd app && npx tsc --noEmit && npx jest` → PASS
- [ ] **Step 5:** 커밋 `feat(server): ask and close in ryan's english voice`

### Task 2: 문서

- [ ] PRD: 맨 위 「고침」, 「목소리와 역할」의 라이언 언어 칸, 「상황 정하기」. 앞선 스펙 `2026-12-22-home-greeting-english-design.md`에 상황 정하기 질문도 바뀌었다는 줄.
- [ ] 커밋 `docs(prd): note that ryan asks and greets in english`

### Task 3: 실제로 듣고 보기

- [ ] 시험 서버(8792, 데이터 사본)에서 소리 여덟을 받아써 글과 견준다. 다르게 난 소리는 같은 문장을 몇 번 더 만들어 받아쓰기 버릇인지 가른다.
- [ ] 에뮬레이터(jake-english, 폭 360dp)로 다섯 단계와 대화 끝 화면 셋을 본다.
- [ ] 데이터 사본과 시험 녹음을 지우고, 할 일 파일을 완료로 고쳐 devlog와 함께 커밋한다.
