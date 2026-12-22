# 첫 화면 인사 다섯 가지 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 앱을 켤 때마다 라이언이 다섯 묶음 중 다음 인사와 질문을 하게 한다.

**Architecture:** 서버의 첫 화면 문장을 묶음 목록 `HOME_OPENINGS`와 돌아올 때 질문 `HOME_PHRASES`로 나눈다. `/home`이 불릴 때마다 `Engine.home_opening()`이 다음 묶음을 주고, 차례는 `Store`가 `home.json`에 적는다. 앱은 고치지 않는다.

**Tech Stack:** Python(FastAPI, pytest)

**Spec:** `docs/superpowers/specs/2026-12-22-home-greeting-variety-design.md`

## Global Constraints

- 묶음의 글과 순서는 스펙의 표 그대로다.
- `/home` 응답의 이름(`greeting`, `ask_mode`, `ask_again`)과 모양은 바뀌지 않는다. `app/`은 고치지 않는다.
- 소리는 라이언 영어 목소리(`"ryan", "english"`)이고 `fixed_sounds()`에 들어간다.

## Review Focus

- `home.json`을 적지 못할 때(디스크가 참): 첫 화면은 그대로 나온다. Task 1에서 시험한다.
- `home.json`이 깨졌거나 음수일 때: 1번부터 한다. Task 1에서 시험한다.
- `/home` 요청 둘이 겹칠 때: 서로 다른 묶음을 받는다. `/home`을 `async def`로 두어 읽고 적는 사이에 끊기지 않게 한다. Task 1에서 시험한다.
- 자유 대화의 차례(`talk.json`)와 섞이지 않는다. Task 1에서 시험한다.

---

### Task 1: 서버가 묶음을 차례로 준다

**Files:**
- Modify: `server/je_server/phrases.py`, `server/je_server/store.py`, `server/je_server/engine.py`, `server/je_server/app.py`
- Test: `server/tests/test_phrases.py`, `server/tests/test_store.py`, `server/tests/test_engine.py`, `server/tests/test_picks.py`, `server/tests/test_api.py`

**Interfaces:**
- `HOME_OPENINGS: tuple[tuple[str, str], ...]` (인사, 질문). `HOME_PHRASES`에는 `ask_again`만 남는다.
- `Store.load_home() -> int`, `Store.save_home(next_: int) -> None`. `load_talk`/`save_talk`과 읽기 코드를 함께 쓴다.
- `Engine.home_opening() -> tuple[Said, Said]`: 다음 묶음을 주고 차례를 하나 올린다.

- [ ] 시험을 먼저 쓴다: 스펙의 표와 같은 글, `/home` 여섯 번이 1, 2, 3, 4, 5, 1, 새 `Store`로 이어짐, 깨진 파일, `OSError`, 겹친 요청, 소리 열쇠와 `fixed_keys()`.
- [ ] `cd server && uv run pytest -q tests/test_phrases.py tests/test_store.py tests/test_engine.py tests/test_picks.py tests/test_api.py`가 새 이름이 없어 실패하는 것을 본다.
- [ ] 위 인터페이스대로 구현하고 `/home`을 `async def`로 바꾼다.
- [ ] 서버 시험 전체가 통과한다.
- [ ] 커밋: `feat(server): rotate five ryan greetings on the first screen`

### Task 2: 문서

- [ ] PRD 「첫 화면」 첫 항목과 머리 「고침」 줄. 커밋 `docs(prd): ...`
- [ ] 가이드: 시연 영상 가이드의 데이터 파일 목록에 `home.json`, 앱 가이드의 「한 번만」 항목에 `/home`이 차례를 넘긴다는 것. 커밋 `docs(guide): ...`

### Task 3: 시험 서버와 에뮬레이터

- [ ] 8792에 데이터 사본으로 띄워 `/home`을 여섯 번 받아 순서를 보고, 새 소리를 받아쓰기로 확인한다.
- [ ] main에 알린 뒤 에뮬레이터에서 다섯 묶음의 화면과 돌아올 때 질문을 본다.
- [ ] 시험 서버를 끄고 데이터 사본을 지운다.
