# 첫 화면 섀도잉 한마디 빼기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 첫 화면에서 그날 처음 켰을 때 하던 섀도잉 한마디를 서버와 앱에서 뺀다.

**Architecture:** 서버는 `TIPS`, `Engine.home_tip`, `Store.load_tip/save_tip`을 지우고 `/home`이 `tip` 질의 값을 받지 않게 한다(옛 앱의 `?tip=1`은 무시된다). 앱은 `homeSounds`를 지우고 소리도 `homeLines`로 틀며, `getHome`은 `/home`을 묻는다.

**Tech Stack:** Python(FastAPI, pytest), Expo 앱(TypeScript, jest)

**Spec:** `docs/superpowers/specs/2026-12-22-home-tip-removal-design.md`

## Global Constraints

- `/home`의 `lines`, 화면 글, 카드는 바뀌지 않는다.
- 「다시 시도」 한 번에 하나(`createHomeLoad`)와 첫 화면을 떠날 때 소리 비우기(`leaveHome`)는 남기고 주석만 고친다.
- 데이터 폴더의 `tip.json`과 미리 만든 한마디 소리는 지우지 않는다.

## Review Focus

- 옛 앱이 `/home?tip=1`로 물을 때 서버가 오류 없이 `tip` 없이 답하는지: 시험으로 본다(Task 1).
- `TIPS`, `home_tip`, `load_tip`을 부르는 곳이 남았는지: grep으로 본다.

---

### Task 1: 서버에서 한마디 빼기

**Files:**
- Modify: `server/je_server/phrases.py`, `server/je_server/engine.py`, `server/je_server/store.py`, `server/je_server/app.py`
- Test: `server/tests/test_api.py`, `server/tests/test_engine.py`, `server/tests/test_phrases.py`

- [ ] 시험을 먼저 고친다: `/home?tip=1`에도 `tip`이 없다. 한마디 시험(`test_tip_*`, `test_tips_*`)을 지운다.
- [ ] 시험이 실패하는 것을 본다.
- [ ] 위 코드를 지운다. 고정 소리 목록에서 `TIPS`를 뺀다.
- [ ] `cd server && uv run pytest -q`가 다 통과한다.
- [ ] 커밋: `refactor(server): drop ryan's shadowing tip from the first screen`

### Task 2: 앱에서 한마디 받기 빼기

**Files:**
- Modify: `app/src/flow/homeLines.ts`, `app/src/screens/HomeScreen.tsx`, `app/src/api/client.ts`, `app/src/api/types.ts`, `app/src/flow/homeActions.ts`
- Test: `app/src/flow/homeLines.test.ts`, `app/src/api/client.test.ts`, `app/src/flow/homeActions.test.ts`

- [ ] 시험을 먼저 고친다: `getHome`은 `/home`을 묻는다. `homeSounds` 시험을 지운다.
- [ ] 실패를 본다, 코드를 고친다, `cd app && npx jest`와 `npx tsc --noEmit`이 통과한다.
- [ ] 커밋: `refactor(app): stop asking for the first screen shadowing tip`

### Task 3: 문서

- [ ] 옛 스펙 머리에 「첫 화면에서 뺌」 상태 줄, home-greeting-english 스펙의 한마디 줄, PRD 「첫 화면」, 「목소리와 역할」, 「독려」, 머리 「고침」 줄.
- [ ] 한마디를 다룬 가이드 줄을 고치거나 지운다.
- [ ] 커밋(PRD와 가이드는 나눠서).

### Task 4: 시험 서버

- [ ] 8792에 데이터 사본으로 띄워 `/home?tip=1`에 `tip`이 없는지 보고 끈다.
