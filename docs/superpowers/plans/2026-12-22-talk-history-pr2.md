# 지난 대화 PR 2: 다시 연 대화의 따라 말하기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 「지난 대화」에서 다시 연 자유 대화의 라이언 말, 말해 볼 문장, 고친 문장을 대화 연습하기의 따라 말하기 화면에서 순서대로 따라 말하고 같은 평가를 받게 하고, PR 1에서 미룬 것(지운 대화가 연습이나 강세 값 때문에 다시 생기는 것 등)을 마친다.

**Architecture:** 앱은 다시 연 대화의 말풍선 목록(`historyBubbles`)과 고친 문장(`historyFixes`)에서 연습 순서를 만들고, 새 동작 `practiseTalk`로 `RoleplayScreen`의 연습(`Practice.from: "talk"`)에 들어간다. 모아 둔 문장 연습처럼 줄마다 종류(라이언 줄은 `shadow`, 내 줄은 `practice`)를 보고, 끝나거나 뒤로 가면 같은 다시 연 대화(`talkView`)로 돌아온다. 맥 서버는 새 평가를 만들지 않는다. 지우기는 돌고 있는 연습도 바쁨으로 보고, 강세 값 묶음은 지운 대화에 쓰지 않는다. 다시 연 화면은 새 `GET /talks/{id}`로 그 대화 한 줄(이름, 녹음 수, ☆ 수)을 새로 받아, 연습으로 늘어난 녹음 수를 지우기 확인 창에 보인다.

**Tech Stack:** 맥 서버 Python(FastAPI, pydantic, pytest), 앱 Expo React Native(TypeScript, jest).

**Spec:** `docs/superpowers/specs/2026-12-22-talk-history-design.md` 「9. 다시 연 대화의 따라 말하기 (PR 2)」(6 「지우기」, 「맥 서버」와 함께). 미룬 일: `docs/todo/20261222_05_todo_talk_history_pr2_followups.md`(원래 폴더의 untracked 파일, 마지막 작업에서 이 worktree로 복사해 상태 완료로 커밋).

## Global Constraints

- 공개 저장소다: 시험 문장, 주석, 예는 지어낸 것만 쓴다. 맥의 대화 기록, 받아쓴 글, 녹음 경로를 코드, 시험, 로그에 넣지 않는다(`REVIEW.md` 「공개 저장소 노출」, 「녹음 처리」).
- 새 맥 서버 경로는 토큰이 있어야 하고 ID는 12자 16진수 규칙(`ID`)을 지킨다(`REVIEW.md` 「맥 서버 보안」).
- 서버에 요청을 보내는 새 버튼(🎤, 「처음부터 따라 말하기」)은 두 번 눌러도 한 번만 간다(`REVIEW.md` 「앱 화면」).
- 순서(스펙 9): 대화 순서대로 라이언 말(`reply`, `dropped` 아닌 것, 첫 질문 포함), 말해 볼 문장(`say`), 그 뒤에 고친 문장(`fix`). 내 말풍선(`turn`, `ask`)은 들지 않는다.
- 줄 종류(스펙 9): 라이언 줄은 `shadow`, 말해 볼 문장과 고친 문장(`speaker: "user"`)은 `practice`.
- 시도는 그 대화의 줄에 쌓인다(ADR-0011). 「N번 말함」(`mine`)에는 세지 않는다. 지우기 확인 창의 녹음 수 N에는 든다.
- 맥 서버는 새 평가를 만들지 않는다(스펙 9). 따라 말하기 화면을 따로 그리지 않는다.
- 앱 화면 글은 스펙의 글 그대로: 「🎤 따라 말하기」, 「🎤 처음부터 따라 말하기」. main을 거쳐 정한 글(아래 「정한 것」)은 작업 6에 넣는다.
- CSS 단위 규칙은 이 앱(React Native)에 해당하지 않는다. 기존 `StyleSheet` 숫자 방식을 따른다.
- worktree에서 git은 `/usr/bin/git`로 부른다. `git add`는 파일을 지정한다. 커밋은 Conventional Commits 영어, AI 서명 없이, `git commit -F - <<'EOF'`.

## 정한 것 (2026-12-22, 사용자가 main을 거쳐 「ㅇㅋ」, 모두 추천대로)

1. 「지난 대화」 탭을 처음 열 때: 목록이 오기 전(`items === null && !error`) `Waiting who="ryan" text="지난 대화를 불러오고 있어요"`. 0.5초(`SHOW_AFTER`) 안에 오면 보이지 않는다.
2. 소리를 만들지 못한 고친 문장: 「듣기」를 늘 둔다. 소리(`audio`)가 없으면 누를 때 `api.getLine(rp.id, idx)`로 맥이 만들게 하고 받은 소리를 튼다(맥의 목소리라 돈이 들지 않는다).
3. 지우기가 409 `busy`로 거절될 때의 글: 「맥이 아직 이 대화를 정리하고 있어요. 잠시 뒤에 다시 지워 주세요.」
4. 구현: superpowers:subagent-driven-development(작업마다 만드는 에이전트와 검토 에이전트, 마지막에 전체 검토).
5. 실제 모델 시험: Claude 호출 최대 20번(평가 12번, 읽는 법 8번). 넘기지 않는다.

## Review Focus

1. **연습 화면을 떠난 뒤에도 평가가 맥에서 도는 동안 지우기:** 뒤로 나와도 맥의 평가 흐름은 끝까지 돌며 녹음과 시도를 쓴다. 그 사이 「지우기」는 409로 거절되어야 하고, 대화 폴더가 다시 생기면 안 된다. → 작업 1의 `test_a_talk_with_a_practice_running_is_not_deleted`, `test_a_practice_after_delete_makes_no_folder`.
2. **다시 연 화면에서 ☆ 하고 연습한 뒤 지우기:** 확인 창의 녹음 수와 ☆ 수가 연습 전 목록 값으로 나오면 「내 녹음 N개」가 틀린다. → 작업 3의 `GET /talks/{id}` 시험과 작업 5의 `freshRow` 시험.
3. **말해 볼 문장이 붙은 라이언 말이 다시 말하기로 버려진 것:** 화면에 보이지 않는 말해 볼 문장이 순서에 들면 화면과 연습이 어긋난다. 순서는 보이는 말풍선에서 만든다. → 작업 4의 `practiceOrder` 시험(`dropped` 답 뒤의 `say`).
4. **연습 중 뒤로, 또는 끝까지 한 뒤:** 「지난 대화」 목록이 아니라 같은 다시 연 대화로 돌아와야 하고, 그 대화의 행(`talk`)이 남아 있어야 한다. → 작업 4의 `leaves a talk practice back to the talk it came from`.
5. **고친 문장 줄을 불러올 때:** `getLine`이 고친 문장의 소리와 한국어 설명 소리를 함께 만든다(`Engine._sound`). 따라 말하기 첫 줄이 늦게 뜰 수 있으니, 기다림 글이 보이는지 폰에서 본다(확인 방법 「에뮬레이터」).

---

### Task 1: 지우기가 돌고 있는 연습을 바쁨으로 본다, 바쁨 검사를 `Talks.busy`로 모은다, 보관 기록은 차례와 끝내기를 받지 않는다

**Files:**
- Modify: `server/je_server/engine.py` (`__init__`의 `self.saying` 옆, `attempt`)
- Modify: `server/je_server/talk.py` (`Talks.busy` 새 메서드, `check_open`, `end`)
- Modify: `server/je_server/talk_history.py` (`TalkHistory.delete`)
- Test: `server/tests/test_talk_history.py`, `server/tests/test_talk.py`

**Interfaces:**
- Produces: `Engine.attempting: dict[str, int]`(대화 ID마다 지금 도는 연습 수, 0이면 키가 없다). `Talks.busy(rp_id: str) -> bool`(차례가 돌거나 `running`에 있거나 끝내는 중). `TalkHistory.delete`는 `talks.busy(rp_id) or rp_id in engine.saying or rp_id in engine.attempting or 뒤에서 도는 일`이면 `TalkBusy`.

- [ ] **Step 1: 실패하는 시험을 쓴다** (`test_talk_history.py`)

```python
async def test_a_talk_with_a_practice_running_is_not_deleted(engine, talks):
    from je_server.talk import TalkBusy
    talk = said_and_fixed_talk(engine)
    h = TalkHistory(engine, talks)
    engine.attempting[talk.id] = 1
    with pytest.raises(TalkBusy):
        await h.delete(talk.id)
    assert engine.store.load(talk.id) == talk
    del engine.attempting[talk.id]
    assert (await h.delete(talk.id))["recordings"] == 0

async def test_a_practice_holds_the_talk_until_its_stream_ends(engine, talks, fake_whisper, speech_bytes):
    # the attempt generator is entered (first event pulled): `attempting` counts it; closed: the key is gone
    talk = said_and_fixed_talk(engine)
    idx = <a ryan reply line of the talk>
    events = engine.attempt(talk.id, idx, speech_bytes, "shadow")
    await events.__anext__()  # "heard"
    assert engine.attempting == {talk.id: 1}
    await events.aclose()
    assert talk.id not in engine.attempting

async def test_a_practice_after_delete_makes_no_folder(engine, talks, speech_bytes):
    talk = said_and_fixed_talk(engine)
    await TalkHistory(engine, talks).delete(talk.id)
    with pytest.raises(NotFound):
        await engine.attempt(talk.id, 0, speech_bytes, "shadow").__anext__()
    assert not (engine.store.roleplays / talk.id).exists() and talk.id not in engine.attempting
```

`test_talk.py`:

```python
def test_a_kept_record_takes_no_turn_and_no_end(engine, talks):
    kept = <a talk record saved with kept=True and one reply line>
    with pytest.raises(NotFound):
        talks.check_open(kept.id)
    with pytest.raises(NotFound):
        asyncio.run(talks.end(kept.id))  # or await in an async test

def test_busy_covers_turning_running_and_ending(talks): ...  # each of the three makes it True, none False
```

`test_a_talk_still_running_is_not_deleted`는 그대로 통과해야 한다(바쁨 검사를 모아도 같은 셋을 막는다).

- [ ] **Step 2: 돌려 실패를 본다**

Run: `cd server && uv run pytest tests/test_talk_history.py tests/test_talk.py -q -k "practice or kept_record or busy_covers"`
Expected: FAIL (`AttributeError: 'Engine' object has no attribute 'attempting'`, `Talks.busy` 없음, 보관 기록이 차례를 받음)

- [ ] **Step 3: 구현한다**

- `Engine.attempting`은 `making_sound`와 같은 방식으로 센다: `attempt()`의 맨 앞(첫 `await`과 `target_line`보다 먼저)에서 늘리고, `finally`에서 줄여 0이면 키를 지운다. 이 자리는 `_attempt`의 `target_line`, `next_rec`, `write_bytes`와 같은 동기 구간이라, 지우기의 검사와 `store.remove` 사이(그 사이에 `await`이 없다)에 끼지 못한다. 주석에 이 이유와 스펙 6을 적는다.
- `Talks.busy(rp_id)`: `rp_id in self.turning or rp_id in self.running or self._ending(rp_id) is not None`. `check_open`은 그 가운데 `turning`과 `_ending`만 보던 것을 그대로 둔다(차례 하나가 `running`인 동안 다음 차례가 들어오는 흐름이 있다면 바뀌므로, `check_open`은 고치지 않는다).
- `TalkHistory.delete`의 조건을 `talks.busy(rp_id) or rp_id in engine.saying or rp_id in engine.attempting or any(_working(...))`로 바꾼다. docstring에 「연습이 도는 동안」을 더한다.
- `check_open`, `end`: `rp.kind != "talk" or rp.kept`이면 `NotFound`.

- [ ] **Step 4: 돌려 통과를 본다**

Run: `cd server && uv run pytest -q`
Expected: 모두 통과(PR 1 끝의 1290 통과 · 4 건너뜀에 새 시험이 더해진 수)

- [ ] **Step 5: 커밋**

```bash
/usr/bin/git add server/je_server/engine.py server/je_server/talk.py server/je_server/talk_history.py server/tests/test_talk_history.py server/tests/test_talk.py
/usr/bin/git commit -F - <<'EOF'
fix(server): refuse deleting a talk while a practice of it runs
...본문: 왜(연습이 지우기를 건너 돌면 next_rec가 지운 대화의 rec/를 다시 만든다), Talks.busy로 모은 것, 보관 기록이 차례와 끝내기를 받지 않는 것, 돌린 시험...
Refs: docs/superpowers/specs/2026-12-22-talk-history-design.md
EOF
```

### Task 2: 강세 값 묶음이 지운 대화에 값을 쓰지 않는다

**Files:**
- Modify: `server/scripts/measure_stress.py` (`_chunk`의 `stress.write` 앞)
- Test: `server/tests/test_measure_stress.py`

**Interfaces:**
- Consumes: `stress.Job.rp_id`, `data_dir / "roleplays" / rp_id / "roleplay.json"`.
- Produces: 없음(세는 값의 모양 `counts`는 그대로).

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
def test_a_talk_deleted_while_measuring_gets_no_values(data):
    # the record goes between the pending list and the write: the fake align deletes it
    fake = Fake()
    def align(mfa_env, corpus, out, work):
        fake.align(mfa_env, corpus, out, work)
        shutil.rmtree(data / "roleplays" / RP)
    counts = run(data, fake, align=align)
    assert not (data / "stress" / RP).exists()
    assert counts["measured"] == 0 and counts["unaligned"] == 0 and counts["failed"] == 0
    assert not tmp_left(data)
```

- [ ] **Step 2: 돌려 실패를 본다**

Run: `cd server && uv run pytest tests/test_measure_stress.py -q -k deleted`
Expected: FAIL (`stress/{RP}/`가 다시 생긴다)

- [ ] **Step 3: 구현한다** — `_chunk`에서 각 `job`의 값을 쓰기 직전에 `roleplay.json`이 없으면 그 `job`을 세지 않고 넘어간다(지워진 대화, 스펙 6). 맨 위 docstring 「Records and recordings are only read」 단락에 한 줄 더한다.

- [ ] **Step 4: 돌려 통과를 본다**

Run: `cd server && uv run pytest tests/test_measure_stress.py -q`
Expected: 모두 통과

- [ ] **Step 5: 커밋** — `fix(server): skip stress values of a talk deleted while measuring`(본문에 이유와 시험, `Refs:` 스펙).

### Task 3: 대화 한 줄을 이름 짓지 않고 돌려주는 `GET /talks/{id}`와 앱의 `api.talk`

**Files:**
- Modify: `server/je_server/talk_history.py` (`TalkHistory.row_of`)
- Modify: `server/je_server/app.py` (`GET /talks` 옆에 경로)
- Modify: `app/src/api/client.ts` (`talk`), `app/src/api/client.test.ts`
- Test: `server/tests/test_talk_history.py`

**Interfaces:**
- Produces: `TalkHistory.row_of(rp_id: str) -> dict`(`row()`와 같은 칸, Claude를 부르지 않는다. 없거나 `listed`가 아니면 `NotFound`). `GET /talks/{rp_id}` → 그 dict(404 `not_found`). 앱 `api.talk(id: string): Promise<TalkRow>`.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```python
async def test_row_of_counts_now_without_claude(engine, talks, fake_claude):
    talk = said_and_fixed_talk(engine)  # unnamed
    h = TalkHistory(engine, talks)
    <write one more recording file for one of its lines, star one of its lines>
    got = h.row_of(talk.id)
    assert got["title"] is None and got["recordings"] == <before + 1> and got["saved"] == 1
    assert fake_claude.calls == []  # whatever the fake records as calls

def test_talk_route_needs_token_and_refuses_others(client, engine):
    # no token: 401; a roleplay, a kept record, an unknown id: 404; a bad id: 422 (or what the ID pattern gives)
```

`client.test.ts`: `api.talk("0123456789ab")`가 `GET /talks/0123456789ab`를 토큰과 함께 보내고 몸을 돌려주는 것.

- [ ] **Step 2: 돌려 실패를 본다**

Run: `cd server && uv run pytest tests/test_talk_history.py -q -k "row_of or talk_route"` 와 `cd app && npx jest src/api/client.test.ts -t talk`
Expected: FAIL (`row_of` 없음, 404 없는 경로, `api.talk` 없음)

- [ ] **Step 3: 구현한다** — `row_of`는 `engine.load`로 읽어 `listed`가 아니면 `NotFound`, 아니면 `row(rp, store.rec_count(rp_id), len(saved_on(rp, store.load_saved())))`. 경로는 `GET /talks`와 같은 토큰 의존과 `PathParam(pattern=ID)`. 이 경로는 스펙 「맥 서버」에 없던 것이라 작업 7에서 스펙에 한 줄 더한다.

- [ ] **Step 4: 돌려 통과를 본다** — 같은 두 명령, PASS. 계약 시험(`server/tests/test_contract.py`, `app/src/api/contract.test.ts`)도 그대로 통과.

- [ ] **Step 5: 커밋** — `feat(server): serve one past talk row without naming it`(앱 클라이언트도 같은 커밋: 같은 계약).

### Task 4: 연습 순서와 상태 이동 (`practiceOrder`, `practiseTalk`)

**Files:**
- Modify: `app/src/flow/talkHistory.ts` (`practiceOrder`)
- Modify: `app/src/flow/state.ts` (`Practice.from`, `Action`, `reduce`, `leavePractice`, `advance`)
- Test: `app/src/flow/talkHistory.test.ts`, `app/src/flow/state.test.ts`

**Interfaces:**
- Consumes: `historyBubbles(rp): TalkBubble[]`, `historyFixes(rp): ScriptLine[]`(PR 1).
- Produces:
  - `practiceOrder(bubbles: TalkBubble[], fixes: ScriptLine[]): number[]` — 라이언 말풍선마다 `b.idx`, 그 말풍선에 `say`가 있으면 바로 뒤에 `b.say.idx`, 끝에 `fixes`의 `idx`.
  - `orderFrom(order: number[], idx: number): number[]` — `idx`부터 끝까지(없으면 `[]`).
  - `Practice.from`에 `"talk"`을 더한다.
  - `Action` `{ type: "practiseTalk"; roleplay: Roleplay; order: number[] }` — `talkView`에서만 받고, `order`가 비면 무시. 새 상태: `screen: "roleplay"`, `roleplay`, `talk: s.talk`(돌아올 행), `practice: { kind: kindAt(첫 줄), order, at: 0, from: "talk" }`, `mode`는 `shadow`/`practice`, `idx: order[0]`, `phase: "loading"`, `practiceNo: s.practiceNo + 1`.

- [ ] **Step 1: 실패하는 시험을 쓴다**

`talkHistory.test.ts`:

```ts
test("practiceOrder goes Ryan, his sentence to say, then the fixes", () => {
  // reply 0, turn 1, reply 2, say 3, turn 4, fix 5, fix 6 (made-up English)
  expect(practiceOrder(historyBubbles(rp), historyFixes(rp))).toEqual([0, 2, 3, 5, 6]);
});
test("practiceOrder leaves out what the talk does not show", () => {
  // a dropped turn and Ryan's dropped reply with a say after it; an old record's help line
  expect(...).toEqual(<only the shown reply and say lines>);
});
test("orderFrom starts at the line tapped", () => {
  expect(orderFrom([0, 2, 3, 5], 3)).toEqual([3, 5]);
  expect(orderFrom([0, 2], 9)).toEqual([]);
});
```

`state.test.ts` (`describe("talk practice")`):

```ts
test("practiseTalk is taken on an opened talk only, with lines", ...)  // from talks, roleplay, home: same state; [] too
test("a talk practice follows Ryan in shadow and says my lines", ...)  // order [0, 3]: at 0 mode shadow; next → idx 3 mode practice, kind mine
test("leaves a talk practice back to the talk it came from", ...)       // back, endPractice and next after the last: screen talkView, talk === row
test("a missing line in a talk practice is skipped", ...)              // lineMissing → advance, not the end screen
```

- [ ] **Step 2: 돌려 실패를 본다**

Run: `cd app && npx jest src/flow/talkHistory.test.ts src/flow/state.test.ts`
Expected: FAIL (`practiceOrder` 없음, `practiseTalk`가 상태를 바꾸지 않음)

- [ ] **Step 3: 구현한다**

- `leavePractice`: `from === "talk"`이면 `{ ...initial, screen: "talkView", talk: s.talk }`.
- `advance`: 줄마다 종류를 보는 분기를 `saved`와 `talk` 둘에 쓴다. `talk`은 `runs` 없이 `s.roleplay`에서 `kindAt`.
- `lineMissing`: `talk`도 `saved`처럼 `advance`.
- `practiceFor`, `restarted`, `leavesScreen`은 그대로(`talk`은 화면을 떠나는 연습이다).

- [ ] **Step 4: 돌려 통과를 본다** — 같은 명령, PASS. `cd app && npx tsc --noEmit` 깨끗.

- [ ] **Step 5: 커밋** — `feat(app): practise an opened past talk line by line`(본문: 순서 규칙과 스펙 9, 돌아오는 곳).

### Task 5: 다시 연 대화의 🎤 버튼, 연습 화면의 제목, 새로 받은 대화 한 줄

**Files:**
- Modify: `app/src/screens/talkBubbles.tsx` (`Options`에 `practise`, `ryanBubble`의 버튼 줄, `sayBox`)
- Modify: `app/src/ui/SayBox.tsx` (🎤 자리)
- Modify: `app/src/screens/TalkHistoryScreen.tsx` (🎤, 「🎤 처음부터 따라 말하기」, `api.talk`로 행 새로 받기)
- Modify: `app/src/screens/RoleplayScreen.tsx` (`from === "talk"`의 제목과 아래 글)
- Modify: `app/src/flow/talkHistory.ts` (`freshRow`)
- Test: `app/src/flow/talkHistory.test.ts`

**Interfaces:**
- Consumes: `practiceOrder`, `orderFrom`, `practiseTalk`(작업 4), `api.talk`(작업 3).
- Produces: `useTalkBubbles({ ..., practise?: (idx: number) => void })` — 주어지면 라이언 말풍선의 펼친 버튼 줄 끝에 「🎤 따라 말하기」, 말해 볼 문장 칸(펼쳤을 때)에 🎤가 나온다. 대화 화면(`TalkScreen`)은 넘기지 않아 그대로다. `freshRow(row: TalkRow, got: TalkRow | null): TalkRow` — 받은 것이 있으면 그것, 없으면 목록의 행.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```ts
test("freshRow takes the Mac's row of now, else the list's", () => {
  expect(freshRow(listRow, { ...listRow, title: "새 이름", recordings: 7, saved: 2 })).toEqual({ ...listRow, title: "새 이름", recordings: 7, saved: 2 });
  expect(freshRow(listRow, null)).toBe(listRow);
});
```

- [ ] **Step 2: 돌려 실패를 본다** — `cd app && npx jest src/flow/talkHistory.test.ts -t freshRow`, FAIL.

- [ ] **Step 3: 구현한다**

- `TalkHistoryScreen`: 열 때 `api.getRoleplay`와 함께 `api.talk(row.id)`를 부르고(실패하면 목록의 행을 쓴다), 제목, 날짜 줄, 지우기 확인 창은 `freshRow`의 값을 쓴다. 이름(`name` 상태)도 받은 행의 `title`에서 시작한다(할 일 「하면 좋은 것」 2). 연습에서 돌아오면 화면이 다시 열리므로 다시 받는다.
- 🎤 하나를 누르면 `dispatch({ type: "practiseTalk", roleplay: rp, order: orderFrom(order, idx) })`, 「🎤 처음부터 따라 말하기」는 `order` 전체. `order = practiceOrder(bubbleList, fixes)`(`useMemo`). 누르기 전에 `sounds.clear()`. 두 번 누름은 상태(`talkView`에서만 받음)가 막는다. 기록을 받기 전(`rp === null`)과 `order`가 비었을 때는 큰 버튼을 보이지 않는다.
- 고친 문장 칸(`fixBox`)의 버튼 줄 끝에 🎤. 큰 버튼은 `Button`(파랑, 기본 모양)으로 고친 문장 아래, 없으면 마지막 말풍선 아래.
- `RoleplayScreen`: `practice.from === "talk"`이면 제목 「따라 말하기」, 수 `at+1/길이`(한 줄이면 없음), 아래 글은 `rp.name ?? rp.frame.title_ko`. 앞 줄 보이기(`before`, `savedBefore`)와 「이 상황 다시 하기」는 보이지 않는다.

- [ ] **Step 4: 돌려 통과를 본다** — `cd app && npx jest && npx tsc --noEmit`, 모두 통과.

- [ ] **Step 5: 커밋** — `feat(app): add follow buttons to an opened past talk`.

### Task 6: 정한 글과 작은 고침 (탭 기다림, 고친 문장의 「듣기」, 409와 404, 이름 보내는 동안 「취소」)

**Files:**
- Modify: `app/src/screens/TalksTab.tsx`, `app/src/screens/TalkHistoryScreen.tsx`
- Modify: `app/src/flow/talkHistory.ts` (`deleteFailure`)
- Test: `app/src/flow/talkHistory.test.ts`

**Interfaces:**
- Produces: `deleteFailure(e: unknown): "gone" | string` — `ApiError`의 `status === 404`(또는 `code === "not_found"`)면 `"gone"`(지운 것으로 보고 목록으로), `status === 409`면 정한 것 3의 글, 그 밖에는 `messageOf(e)`.

- [ ] **Step 1: 실패하는 시험을 쓴다**

```ts
test("deleteFailure", () => {
  expect(deleteFailure(new ApiError("not_found", undefined, 404))).toBe("gone");
  expect(deleteFailure(new ApiError("unknown", undefined, 409))).toBe("맥이 아직 이 대화를 정리하고 있어요. 잠시 뒤에 다시 지워 주세요.");
  expect(deleteFailure(new ApiError("offline"))).toBe(OFFLINE);
});
```

- [ ] **Step 2: 돌려 실패를 본다** — `cd app && npx jest src/flow/talkHistory.test.ts -t deleteFailure`, FAIL.

- [ ] **Step 3: 구현한다**

- 지우기의 `catch`: `deleteFailure`가 `"gone"`이면 `talkDeleted`로 목록에 돌아가고, 아니면 그 글을 지금처럼 보인다(할 일 「하면 좋은 것」 1).
- 정한 것 1: `TalksTab`에서 `items === null && !error`일 때 `<Waiting who="ryan" text="지난 대화를 불러오고 있어요" />`.
- 정한 것 2: 고친 문장 칸의 「듣기」를 소리가 없어도 보이고, 누르면 `api.getLine(rp.id, idx)`로 받은 줄의 `audio`를 틀며 기록(`rp`)의 그 줄을 바꿔 둔다. 받는 동안 같은 칸의 두 번째 누름은 무시한다(`createGate`). 실패하면 그 칸 아래 `ErrorText`.
- 이름을 보내는 동안(`renaming`) 「취소」를 끈다(할 일 「하면 좋은 것」 3).

- [ ] **Step 4: 돌려 통과를 본다** — `cd app && npx jest && npx tsc --noEmit`.

- [ ] **Step 5: 커밋** — `feat(app): tell a busy delete apart and replay a fix without sound`(정한 것과 이유를 본문에).

### Task 7: 문서, 할 일 닫기, jest 끝의 경고 보기

**Files:**
- Modify: `docs/superpowers/specs/2026-12-22-talk-history-design.md` (「맥 서버」에 `GET /talks/{id}`, 9에 `from: "talk"`과 돌아오는 곳, 6의 바쁨에 「돌고 있는 연습」, 정한 것 셋)
- Modify: `docs/guide/SERVER_기록_지우기_20261222.md` (바쁨 검사에 연습, 강세 값 묶음이 지운 대화를 넘기는 것)
- Create: `docs/todo/20261222_05_todo_talk_history_pr2_followups.md` (원래 폴더 파일을 복사, 상태 완료)
- Possibly modify: `app/jest.config.*` 또는 시험 파일 (경고의 원인을 찾았을 때만)

- [ ] **Step 1:** `cd app && npx jest --detectOpenHandles 2>&1 | tail -40`로 「worker failed to exit gracefully」의 원인을 찾는다. PR 1 전부터 있던 것이고, 원인이 이 PR 밖(라이브러리 타이머)이면 고치지 않고 할 일의 그 줄에 그 사실을 적는다.
- [ ] **Step 2:** 위 문서를 고친다. 스펙의 고침 줄에 PR 2 날짜를 적는다.
- [ ] **Step 3:** 할 일 파일을 원래 폴더(`git worktree list`의 첫 줄)의 `docs/todo/20261222_05_todo_talk_history_pr2_followups.md`를 이 worktree의 `docs/todo/`로 복사해 상태 줄을 「**완료** (2026-12-22, PR 2)」로 고치고, 항목마다 한 일(또는 하지 않은 이유)을 한 줄 더한다.
- [ ] **Step 4:** 전체 시험: `cd server && uv run pytest -q`, `cd app && npx jest && npx tsc --noEmit`, `node --test 'scripts/**/*.test.mjs'`.
- [ ] **Step 5: 커밋** — `docs: close the talk history pr2 follow-ups`(문서와 할 일; jest 고침이 있으면 `test:` 커밋으로 나눈다).

---

## 확인 (작업 뒤, 계획 밖의 손)

- **실제 녹음을 서버에 보내는 시험:** 8792 포트, 데이터 사본. 학습자 목소리로 만든 녹음(`docs/guide/DEVENV_폰없이_녹음_시험하기_20261108.md`)을 다시 연 대화의 라이언 말(`shadow`), 말해 볼 문장과 고친 문장(`practice`)에 보낸다. 따라 말한 시도(Haiku 평가)와 따라 하지 않은 시도(Sonnet 선생님 라이언)를 모두 본다. 부르기 전에 main에 횟수와 비용을 적어 승인받은 수를 넘기지 않는다. 끝나면 녹음과 사본을 바로 지운다.
- **에뮬레이터:** jake-english AVD(emulator-5556), 8792 서버. 🎤 자리, 「처음부터」 순서, 여러 문장 라이언 말과 말해 볼 문장이 따라 말하기 화면에 제대로 보이는지, 뒤로와 끝에서 다시 연 대화로 돌아오는지, 연습 뒤 지우기 확인 창의 녹음 수, 연습이 도는 동안 지우기 409 글, 탭 기다림. 시작과 끝에 main에 한 줄 알린다. 녹음과 사본은 끝나면 바로 지운다.
