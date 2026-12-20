# 자유 대화 자막 상태 기억하기 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 자유 대화에서 마지막으로 누른 「자막 보기/접기」를 폰에 기억해, 새 라이언 말풍선이 그 상태로 나오게 한다(처음은 숨김).

**Architecture:** React 없는 `flow/subtitles.ts`가 기억 값(파일 글 읽기·쓰기를 주입받는 작은 저장소)과 말풍선별 자막 상태 계산(새 말풍선에 기억 값 넣기, 누를 때 다음 상태)을 맡고 단위 시험한다. `ui/subtitlePref.ts`가 그것을 `expo-file-system`의 문서 폴더 파일에 잇고, `App.tsx`가 켤 때 한 번 읽는다. `TalkScreen.tsx`는 새 라이언 말풍선이 그려지기 전에(`useLayoutEffect`) 기억 값을 넣고, 누를 때 기억을 바꾼다.

**Tech Stack:** Expo React Native 앱(jest, TypeScript), `expo-file-system`(이미 있음, `File`, `Paths`).

**Spec:** `docs/superpowers/specs/2026-12-20-talk-subtitle-remember-design.md` (자유 대화 스펙 `2026-11-08-free-talk-design.md` 9 「라이언 말풍선」을 함께 읽는다)

## Global Constraints

- 새 의존성 없음. 맥 서버와 역할극 화면은 바꾸지 않는다.
- 처음 값, 파일 없음, 읽기 실패, 모양이 다른 파일은 모두 숨김(`false`).
- 자막이 보기여도 라이언이 말하는 동안은 지금처럼 소리 막대와 「라이언이 말하는 중」만(지금 `subs && !speaking` 조건을 그대로 둔다).
- 저장 파일: `Paths.document`의 `talk-subtitles.json`, 내용 `{"subtitles":true}` 또는 `{"subtitles":false}`. 캐시 폴더는 쓰지 않는다.
- 공개 저장소: `AGENTS.md` 「공개 저장소」를 지킨다. 다른 앱 이야기를 쓰지 않는다.
- git은 worktree에서 `/usr/bin/git`으로 부른다. `git add`는 파일을 지정한다. 커밋 메시지는 Conventional Commits 영어(scope `app`, 문서는 `prd`·`guide`), `git commit -F - <<'EOF'`, AI 서명 없음, 끝에 `Refs: docs/superpowers/specs/2026-12-20-talk-subtitle-remember-design.md`.
- 앱 시험: `cd app && npx jest` 와 `npx tsc --noEmit`.

## 확인해 둔 것

- 스펙 「빌더에게 맡기는 것」의 번호 재사용: 맥은 새 줄 번호를 `len(rp.lines)`로 주고 버린 줄도 기록에 `dropped`로 남긴다(`server/je_server/talk.py` 474, 493). 버린 라이언 답의 번호를 새 라이언 답이 다시 쓰지 않으므로 따로 막지 않는다.
- 새 라이언 말풍선은 `phase: "ryan"`으로 생겨(`talkReduce`의 `reply`, 첫 말) 처음 그릴 때 `ryanSpeaking`이 참이다. 기억 값은 그 전에 들어가지만, 늦어도 말하는 동안에는 글이 보이지 않는다.

## Review Focus

1. 「자막 보기」를 빠르게 두 번 누름(다시 그리기 전 두 번째 누름): 열었다 닫히고 기억도 마지막 상태(숨김)가 된다. 둘 다 「열기」로 읽히지 않는다 — Task 2에서 `koOpenNow`처럼 ref로 지금 상태를 읽는다.
2. 기억 읽기가 끝나기 전에 누름: 읽기가 늦게 끝나도 누른 값을 덮어쓰지 않는다 — Task 1 시험.
3. 쓰기를 빠르게 두 번(켬 → 끔): 파일에 마지막 값(끔)이 남는다. 앞 쓰기가 늦게 끝나도 뒤집히지 않는다 — Task 1 시험.
4. 쓰기 실패: 화면은 멈추지 않고 앱이 켜진 동안 기억한 값대로 돈다 — Task 1 시험.
5. 「↻ 다시 말하기」나 끊고 들어간 뒤의 새 답, 새 대화의 첫 말: 모두 그때의 기억 값으로 나온다. 이미 있던 말풍선은 바뀌지 않는다 — Task 1 `withNewBubbles` 시험.

---

### Task 1: 자막 기억과 말풍선 상태 계산 (`flow/subtitles.ts`)

**Files:** Create `app/src/flow/subtitles.ts`; Test `app/src/flow/subtitles.test.ts`

**Interfaces:**
- Produces:
  - `export const SUBTITLE_FILE = "talk-subtitles.json"`
  - `export function parseSubtitles(text: string | null): boolean` — `JSON.parse` 결과가 객체이고 `subtitles === true`일 때만 `true`. 그 밖(null, 빈 글, 깨진 JSON, `{"subtitles":"yes"}`, 배열)은 `false`.
  - `export type SubtitleIO = { read: () => Promise<string | null>; write: (text: string) => Promise<void> | void }` — `read`는 파일이 없으면 `null`.
  - `export type SubtitlePref = { load: () => Promise<void>; on: () => boolean; set: (on: boolean) => Promise<void> }`
  - `export function createSubtitlePref(io: SubtitleIO): SubtitlePref` — `on()`은 `load` 전과 실패 뒤 `false`. `load`는 `io.read`가 던지면 `false`로 두고 던지지 않는다. `load`가 끝나기 전에 `set`이 불렸으면 읽은 값으로 덮지 않는다. `set`은 값을 곧바로 바꾸고, 쓰기를 앞 쓰기 뒤에 줄 세워(promise 사슬) 부른 차례대로 쓰며, 쓰기가 던져도 던지지 않는다. 돌려주는 promise는 그 쓰기가 끝나면(실패해도) 끝난다.
  - `export function withNewBubbles(open: Record<number, boolean>, bubbles: readonly TalkBubble[], remembered: boolean): Record<number, boolean>` — 항목이 없는 `kind: "ryan"` 말풍선에만 `[idx]: remembered`를 더한다. 더할 것이 없으면 받은 객체를 그대로(`===`) 돌려준다.
  - `export function tapSub(open: Record<number, boolean>, idx: number): { open: Record<number, boolean>; remember: boolean }` — 그 말풍선만 뒤집은 새 객체와, 기억할 값(뒤집은 뒤 그 말풍선 상태).

- [ ] **Step 1: 실패하는 시험 쓰기** — `subtitles.test.ts`:
  - `parseSubtitles`: `null`, `""`, `"{"`, `'{"subtitles":"yes"}'`, `"[true]"`, `'{"subtitles":false}'` → `false`; `'{"subtitles":true}'` → `true`.
  - `createSubtitlePref`:
    - `load` 전 `on()` false. 읽은 글이 `'{"subtitles":true}'`이면 `load` 뒤 true. `read`가 null이면 false. `read`가 던지면 `load`가 던지지 않고 false.
    - `set(true)` 뒤 `on()` true이고 `write`가 `'{"subtitles":true}'`로 불림.
    - (Review Focus 2) 끝나지 않은 `read`(직접 푸는 promise)로 `load` 시작 → `set(true)` → read를 `'{"subtitles":false}'`로 풂 → `await load` 뒤 `on()` true.
    - (Review Focus 3) 첫 `write`는 직접 푸는 promise로 막아 둠 → `set(true)`, `set(false)` → 첫 쓰기를 풂 → 두 set을 기다린 뒤 `write` 부른 차례가 `['{"subtitles":true}', '{"subtitles":false}']`이고 둘째는 첫째가 끝난 뒤에야 불림(풀기 전 `write` 호출 수 1).
    - (Review Focus 4) `write`가 던지면 `set(true)`이 던지지 않고 `on()` true.
  - `withNewBubbles`: 말풍선 `[ryan 0, me 1, ryan 2]`, `open {0: false}`, `remembered true` → `{0: false, 2: true}`(ryan 0은 그대로, me는 없음). 모두 항목이 있으면 받은 객체 그대로(`toBe`). `help` 말풍선은 더하지 않는다.
  - `tapSub`: `open {0: true, 2: false}`, idx 2 → `open {0: true, 2: true}`, `remember true`; idx 0 → `{0: false, 2: false}`, `remember false`; 항목 없는 idx 4 → `{..., 4: true}`, `remember true`. 받은 객체는 바뀌지 않는다.
  - 말풍선은 `TalkBubble` 모양으로 직접 만든다(`{ kind: "ryan", idx, text: "Hi.", parts: [], heard: null, say: null }` 등, 지어낸 글).

- [ ] **Step 2: 실패 확인** — Run: `cd app && npx jest src/flow/subtitles.test.ts` / Expected: FAIL (`Cannot find module './subtitles'`).

- [ ] **Step 3: `app/src/flow/subtitles.ts` 구현** — 위 Interfaces 그대로. 파일 머리에 자유 대화 스펙 9와 이 스펙을 가리키는 한두 줄 주석. `TalkBubble`은 `./talk`에서 `import type`.

- [ ] **Step 4: 통과 확인** — Run: `cd app && npx jest src/flow/subtitles.test.ts && npx tsc --noEmit` / Expected: PASS, 타입 오류 없음.

- [ ] **Step 5: 커밋** — `app/src/flow/subtitles.ts`, `app/src/flow/subtitles.test.ts`. 예: `feat(app): add the remembered free-talk subtitle choice and bubble states`.

### Task 2: 폰 파일에 잇고 자유 대화 화면에 붙이기

**Files:** Create `app/src/ui/subtitlePref.ts`; Modify `app/App.tsx`(켤 때 읽기), `app/src/screens/TalkScreen.tsx`(123-124 `subOpen`, 415-419 `toggleSub`, 머리 주석)

**Interfaces:**
- Consumes: Task 1의 `SUBTITLE_FILE`, `createSubtitlePref`, `withNewBubbles`, `tapSub`.
- Produces: `export const subtitlePref: SubtitlePref` (`ui/subtitlePref.ts`) — `io.read`: `const f = new File(Paths.document, SUBTITLE_FILE); return f.exists ? await f.text() : null`; `io.write`: `new File(Paths.document, SUBTITLE_FILE).write(text)`.

- [ ] **Step 1: `ui/subtitlePref.ts`** — 위대로. 주석: 문서 폴더인 까닭(캐시는 폰이 비울 수 있다), 앱을 지우면 처음 값으로.

- [ ] **Step 2: `App.tsx`** — 켤 때의 `useEffect`(`prepareCues()` 옆)에서 `void subtitlePref.load();`. 한 줄 주석(자유 대화의 자막 기억, 첫 라이언 말은 맥 답 뒤라 대개 그 전에 읽힘).

- [ ] **Step 3: `TalkScreen.tsx`**
  - `subOpen` 옆에 `const subOpenNow = useRef(subOpen);`와 `function setSub(next: Record<number, boolean>) { subOpenNow.current = next; setSubOpen(next); }`(`setKo`와 같은 모양). 주석을 「새 말풍선은 마지막으로 고른 상태로(처음은 숨김), 그 뒤는 말풍선마다」로 고친다.
  - `useLayoutEffect(() => { const next = withNewBubbles(subOpenNow.current, s.bubbles, subtitlePref.on()); if (next !== subOpenNow.current) setSub(next); }, [s.bubbles]);` — 그리기 전에 들어가 말풍선이 다른 상태로 깜빡이지 않는다. `react` import에 `useLayoutEffect` 추가.
  - `toggleSub(idx)`: `const { open, remember } = tapSub(subOpenNow.current, idx); setSub(open); void subtitlePref.set(remember);`. 주석에 「누른 것을 기억한다, 다른 말풍선은 그대로」.
  - 렌더의 `subs && !speaking`은 그대로 둔다(말하는 동안 글 숨김).
  - 파일 머리 주석에 한 문단: 자막 기억(이 스펙)과 `flow/subtitles.ts`, `ui/subtitlePref.ts`.

- [ ] **Step 4: 시험** — Run: `cd app && npx jest && npx tsc --noEmit` / Expected: 모든 시험 통과, 타입 오류 없음.

- [ ] **Step 5: 커밋** — `app/src/ui/subtitlePref.ts`, `app/App.tsx`, `app/src/screens/TalkScreen.tsx`. 예: `feat(app): open new free-talk bubbles with the remembered subtitle choice`.

### Task 3: 앞선 문서 고치기와 가이드

**Files:** Modify `docs/superpowers/specs/2026-11-08-free-talk-design.md`(9 「라이언 말풍선」 둘째 줄), `docs/PRD.md`(맨 위 고침 줄, 자유 대화 「라이언 말풍선은 처음에 자막이 없다」 줄), `docs/guide/APP_Expo_앱_뼈대와_서버_연결_20261105.md`(새 절), `docs/guide/README.md`(색인에 절이 적혀 있으면)

- [ ] **Step 1: 자유 대화 스펙 9** — 「말풍선마다 따로 펴고, 새 말풍선은 숨긴 채로 나온다(초안 물어볼 것 5의 추천).」를 「말풍선마다 따로 펴고, 새 말풍선은 마지막으로 고른 상태로 나온다(처음은 숨김, 2026-12-20 사용자, `docs/superpowers/specs/2026-12-20-talk-subtitle-remember-design.md`). 처음에는 늘 숨긴 채로 나왔다(초안 물어볼 것 5의 추천).」로.
- [ ] **Step 2: PRD** — 자유 대화 줄의 「라이언 말풍선은 처음에 자막이 없다. 실제 대화에는 자막이 없고, 글이 보이면 듣기 대신 읽기에 기대기 때문이다」 뒤에 「한 번 자막을 펴면 다음 말풍선과 다음 대화도 편 채로 나오고, 접으면 다시 숨긴 채로 나온다(2026-12-20 사용자, 스펙: `docs/superpowers/specs/2026-12-20-talk-subtitle-remember-design.md`)」를 넣는다. 맨 위 고침 줄 끝에 「2026-12-20 자유 대화에서 마지막으로 고른 자막 상태를 폰에 기억해 새 말풍선이 그 상태로 나오게 했다(talk-subtitle-remember).」
- [ ] **Step 3: 가이드 절 「정한 것: 폰에 남기는 설정」** — 앱이 폰에 남기는 첫 설정이라 다음 설정도 따를 기준: 문서 폴더(`Paths.document`) JSON 파일, 캐시 폴더는 폰이 비울 수 있어 쓰지 않음, 읽기·쓰기는 React 없는 저장소(`flow/subtitles.ts`의 `createSubtitlePref`)에 주입해 시험, 못 읽으면 처음 값, 쓰기는 차례대로 줄 세움, 앱을 지우면 처음으로. 색인(`docs/guide/README.md`)에 이 가이드의 절이 나열돼 있으면 한 줄 더한다.
- [ ] **Step 4: 커밋** — 문서별 type 하나씩: `docs(prd): ...`(PRD와 자유 대화 스펙 9는 같은 결정이라 함께), `docs(guide): ...`.

### 그 뒤 (계획 밖, `AGENTS.md` 흐름)

- 에뮬레이터 화면 확인은 main 세션에 물어 허락을 받은 뒤 한다(스펙 「확인 방법」). 옆 시험 서버가 필요하면 8794.
- PR, pr-review, devlog, origin/main 합치기(PR #94가 `TalkScreen.tsx`와 PRD를 고친다), 「머지 준비 됨」.
