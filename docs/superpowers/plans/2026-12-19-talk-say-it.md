# 자유 대화 「말해 볼 문장」 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 한국어로 물었거나 대답이 안 된 차례에 라이언이 반응과 함께 영어 문장 하나를 주고 기다리며, 그 문장이 말풍선 아래 칸(🔊, 읽는 법, ☆)으로 보이고, 다음 차례는 도움받아 말한 문장으로 다뤄진다.

**Architecture:** 라이언 답의 끝 표시 줄(`>>`) 뒤 글을 맥이 흘려 받으며 떼어 내(`sayit.split_say`), 답 줄(`reply`) 뒤에 새 줄 종류 `say`(말한 사람 `user`, 고친 문장 줄 `fix`와 같은 모양)로 남긴다. ☆, 모아 둔 문장 연습, 세 줄은 줄 단위 기존 경로를 그대로 쓴다. 다음 차례는 소희 전체 문장과 같은 길(`ScriptLine.given`)로 견주고 `given_by`로 누가 준 문장인지 가른다.

**Tech Stack:** Python 3 FastAPI 서버(pytest), Expo React Native 앱(jest, TypeScript), Claude Sonnet(대화 상대).

**Spec:** `docs/superpowers/specs/2026-12-19-talk-say-it-design.md` (자유 대화 스펙 `2026-11-08-free-talk-design.md`의 4, 7, 9를 함께 읽는다)

## Global Constraints

- 공개 저장소: 참고 앱 이야기(이름, 이름 없는 언급 모두)를 공개 파일에 쓰지 않는다. 받아쓴 글과 녹음을 옮기지 않는다. 예 문장은 지어낸 것만.
- git은 worktree에서 `/usr/bin/git`으로 부른다. `git add`는 파일을 지정한다. 커밋 메시지는 Conventional Commits 영어, `git commit -F - <<'EOF'`, AI 서명 없음, 끝에 `Refs: docs/superpowers/specs/2026-12-19-talk-say-it-design.md`.
- 서버 시험: `cd server && uv run pytest -q`. 앱 시험: `cd app && npx jest` 와 `npx tsc --noEmit`. 새 worktree의 앱은 `npm ci`부터.
- CSS/RN 단위 규칙은 앱의 기존 StyleSheet 숫자 관례를 따른다(RN은 dp 숫자).
- 라이언은 대화 안에서 한글을 쓰지 않는다. 말해 볼 문장은 12낱말 안쪽, 반응+건네는 말은 두 문장 안쪽, 문장 뒤에 아무것도 없다.
- 로그에는 시간과 수만 남긴다(받아쓴 글, 문장 글 금지, `REVIEW.md` 「녹음 처리」).

## Review Focus

1. 표시 `>>`가 조각으로 나뉘어 오는 흐름(`">"`, `">"`, `" I went…"`): 표시 글자가 앱 글 이벤트, 기록, 소리 어디에도 새지 않는다 — Task 1 시험.
2. 문장을 준 답을 끊은 뒤(`heard` 0 또는 1) 다음 차례: Claude에 문장이 붙고 끊긴 표시는 답 부분에만 — Task 2 시험.
3. 내 차례를 「다시 말하기」로 지울 때 `say` 줄도 지워지고, 지운 뒤 소희 찬스와 다음 차례 견주기가 지운 문장을 보지 않는다 — Task 2, 3 시험.
4. 옛 서버(reply 이벤트에 `say` 없음)와 옛 기록: 앱이 지금처럼 보인다 — Task 6 시험.
5. 문장 칸의 🔊를 라이언이 말하는 동안이나 녹음 중에 눌러도 소리가 겹치지 않는다(`mayListenTalk`) — Task 7 시험.

---

### Task 1: 표시 줄 떼어 내기 (`sayit.py`)

**Files:** Create `server/je_server/sayit.py`; Modify `server/je_server/prompts.py` (상수만); Test `server/tests/test_sayit.py`

**Interfaces:**
- Produces: `prompts.TALK_SAY = ">>"`; `class SayFound` (dataclass: `lead: str = ""`, `say: str | None = None`, `marked: bool = False`); `async def split_say(pieces: AsyncIterator[str], found: SayFound) -> AsyncIterator[str]`.
- 동작: 표시 앞 글은 오는 대로 내보내되 표시의 앞부분일 수 있는 꼬리(`>`와 그 앞 공백·줄바꿈)는 쥐고 있는다. 표시 뒤 첫 조각은 `sentences.NewSentence(" " + 조각)`으로(소리가 거기서 끊긴다), 나머지는 그대로 내보낸다. 끝에 `found.lead`(표시 앞 글, 양끝 공백 없앰), `found.marked`, `found.say`(표시 뒤 글, 다른 `>>`는 지움, 비었거나 한글이 들면 None)를 채운다. 표시가 없으면 모든 글이 lead.

- [ ] **Step 1: 실패하는 시험** — `test_sayit.py`: (a) 표시 없음: 나온 글 == 들어온 글, `say is None`, `marked False`; (b) `["That sounds fun! You can say", ":\n>", "> I went hiking", " last weekend."]` → 나온 글 이어 붙이면 `"That sounds fun! You can say: I went hiking last weekend."`, `>` 없음, 표시 뒤 첫 조각이 `NewSentence`, `lead == "That sounds fun! You can say:"`, `say == "I went hiking last weekend."`; (c) 표시 뒤가 비면 `say is None, marked True`; (d) 표시 뒤에 한글 → `say is None`; (e) 표시가 맨 앞 → `lead == ""`; (f) `"5 > 3"`처럼 `>` 하나는 표시가 아니다.
- [ ] **Step 2:** `uv run pytest -q tests/test_sayit.py` → 실패(모듈 없음)
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** 통과 확인.
- [ ] **Step 5:** 커밋 `feat(server): split the say-it sentence off Ryan's streamed reply`

### Task 2: 차례에 `say` 줄 남기고 Claude에 다시 보내기

**Files:** Modify `server/je_server/models.py`, `server/je_server/talk.py`, `server/je_server/hints.py`(대화 글 만들 때 `say` 줄), `server/je_server/prompts.py`(`TALK_HELPED_RYAN`만), `contract/talk-events.ndjson`, `server/tests/test_contract.py`; Test `server/tests/test_talk.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `LineKind`에 `"say"`. 줄 `say`: `ScriptLine(idx=답+1, speaker="user", kind="say", text=문장, parts=[Said…], audio=parts[0].audio)` — `parts`는 `sentences.split(문장)`마다 `voice.key("ryan","english",s)`. 답 줄은 `found.lead`만(`text`, `parts=sentences.split(lead)`). `reply` 이벤트에 문장이 있을 때만 `"say": {"idx": int, "text": str, "parts": [Said]}`. `ScriptLine.given_by: Literal["sohee","ryan"] = "sohee"`(직렬화에서 `"sohee"`면 뺀다, `given`과 같은 방식). `prompts.TALK_HELPED_RYAN = "(said with help: the sentence Ryan gave)"`. `talk.ryan_turn_end(rp) -> ScriptLine | None`: 지우지 않은 마지막 줄 중 `say`가 아닌 것(`_mark_heard`, `drop`의 마지막 줄 판정이 이것을 쓴다).
- `messages()`: 답 줄 바로 뒤의 살아 있는 `say` 줄은 그 답의 assistant 글 끝에 `"\n" + TALK_SAY + " " + 문장`으로 붙인다(끊긴 표시 `TALK_CUT`은 답 부분 뒤, 문장 앞). `say` 줄 자체는 따로 보내지 않는다.
- `_turn`의 `saved()`: 같은 잠금 안에서 답 줄과 `say` 줄을 함께 붙인다. 표시는 있었으나 `say`가 None이면 문장 글을 답 줄 끝에 붙인다(`parts`는 `split(lead)+split(나머지)`, 소리가 끊긴 자리와 맞춘다). 로그에 `say=True/False`만 더한다.
- `drop(idx)`: 내 차례, 답, 그 뒤 `say` 줄을 모두 `dropped`. `CannotDrop("not_last")`는 답과 `say` 줄 말고 다른 줄이 뒤에 있을 때만.

- [ ] **Step 1: 실패하는 시험** (`test_talk.py`, `fake_claude.talk_pieces`로 표시가 든 답을 준다): `test_turn_with_a_say_sentence_keeps_a_say_line`(줄 셋: turn, reply(lead), say; say의 parts·audio 키), `test_reply_event_carries_the_say_sentence`(이벤트 키와 소리 이벤트 수 = lead 문장 + 문장), `test_reply_without_marker_has_no_say_key`, `test_bad_say_text_stays_on_the_reply`(한글), `test_messages_put_the_say_sentence_after_the_marker`, `test_messages_keep_the_say_sentence_after_a_cut`(heard=1, 내용: `"<첫 문장> " + TALK_CUT + "\n>> <문장>"`), `test_cut_count_ignores_the_say_line`(답을 끝까지 들으면 `heard_upto` 없음), `test_drop_drops_the_say_line_too`, `test_say_line_is_not_a_reason_for_not_last`. `test_contract.py`: `reply` 키는 `{"type","idx","kind","parts"}` 또는 거기에 `"say"`; 계약 파일에 say가 든 reply 줄 하나를 더한다.
- [ ] **Step 2:** 실패 확인. **Step 3:** 구현. **Step 4:** `uv run pytest -q` 전체 통과.
- [ ] **Step 5:** 커밋 `feat(server): keep Ryan's say-it sentence as its own talk line`

### Task 3: 다음 차례를 그 문장과 견주기

**Files:** Modify `server/je_server/talk.py`(`_from_full` → `_from_given`), `server/je_server/compare.py`; Test `server/tests/test_talk.py`, `server/tests/test_compare.py`

**Interfaces:**
- Produces: `compare.say_keep(i: Issue) -> bool` = `sounds_close(i)` 이거나 (`i.target` 낱말 하나이고 `i.heard == ""`). `talk._from_given(rp, heard) -> tuple[str | None, Literal["sohee","ryan"], bool, list[Issue]]`: 라이언의 마지막 답 바로 뒤에 살아 있는 `say` 줄이 있으면 그 문장(`by="ryan"`, `keep=say_keep`), 없으면 지금 소희 전체 문장(`by="sohee"`, `keep=sounds_close`). 기준 `NEAR_MIN`, `FOLLOW_MIN`, `limit=2`, 「그 답 뒤에 이미 그 문장으로 말한 차례가 있으면 아님」은 지금 그대로. 차례 줄에 `given`, `given_by`를 남긴다. `messages()`는 `given_by == "ryan"`이면 `TALK_HELPED_RYAN`, 아니면 `TALK_HELPED`.
- [ ] **Step 1: 실패하는 시험:** `test_turn_after_ryans_sentence_is_compared_with_it`(parametrize: 따라 말함+소리 가까운 낱말 → 그 점; `the` 빠짐 → `("the","")`; `father`를 `dad`로 바꿈 → 점 없음; 두 낱말 빠짐 → 점 없음), `test_far_from_ryans_sentence_is_a_plain_turn`, `test_helped_by_ryan_tells_claude_with_its_own_note`, `test_korean_turn_after_ryans_sentence_is_not_compared`, `test_dropped_say_line_is_not_compared`. `test_compare.py`: `say_keep` 네 경우.
- [ ] **Step 2–4:** 실패 확인, 구현, 전체 통과.
- [ ] **Step 5:** 커밋 `feat(server): take a turn near Ryan's sentence as said with help`

### Task 4: 고쳐 주기, 소희 찬스 막기, 모아 두기

**Files:** Modify `server/je_server/talk.py`(`fix_input`, `helped_input`, `hint`), `server/je_server/fixes.py`(`Helped.by`), `server/je_server/prompts.py`(`FIX_SYSTEM`), `server/je_server/app.py`(hint 경로가 `NoHint`를 409 `no_hint`로); Test `server/tests/test_talk.py`, `server/tests/test_fixes.py`, `server/tests/test_api.py`, `server/tests/test_saved.py`

**Interfaces:**
- Produces: `fixes.Helped(given, heard, issues, by: str = "소희")`; `helped_input` 항목에 `"알려 준 사람": h.by`(`"소희"` 또는 `"라이언"`). `fix_input`: 다음 살아 있는 차례가 `given_by == "ryan"`인 `say` 줄의 앞 답에 답한 내 영어 차례는 `turns`에서 빼고 대화 항목에 `"문장을 받은 차례": True`. `FIX_SYSTEM`: 「도움 받은 차례」를 「소희나 라이언이 알려 준 문장」으로 넓히고, 더 들린 말 설명은 「{알려 준 사람}이/가 알려 준 문장에 없는 Y도 들렸어요」(소희가, 라이언이), 「문장을 받은 차례」는 고르지 않는다. `Talks.hint`: 답 바로 뒤에 살아 있는 `say` 줄이 있으면 `NoHint`.
- [ ] **Step 1: 실패하는 시험:** `test_end_sends_ryan_helped_turns_with_who_gave`, `test_turn_that_got_a_sentence_is_not_picked_again`(그 차례가 `turns`에 없고 표시가 있다), `test_turn_that_got_a_sentence_but_was_not_said_stays`(다음 차례가 먼 말이면 그대로), `test_hint_on_a_reply_with_a_say_line_is_refused`(+ API 409 `no_hint`), `test_say_line_can_be_saved_and_listed`(`set_saved`, `/saved` 항목 text == 문장, title_ko 「자유 대화」), `test_say_line_three_is_made_by_the_line_route`, `FIX_SYSTEM`에 「라이언이 알려 준 문장」과 「문장을 받은 차례」가 든다.
- [ ] **Step 2–4:** 실패 확인, 구현, 전체 통과.
- [ ] **Step 5:** 커밋 `feat(server): fix Ryan-helped turns at the end and keep Sohee off them`

### Task 5: 대화 상대 지시문과 실제 모델 시험

**Files:** Modify `server/je_server/prompts.py`(`TALK_SYSTEM`), `server/scripts/compare_talk_models.py`; Test `server/tests/test_compare_talk_models.py`

- `TALK_SYSTEM`에 스펙 1, 2의 규칙을 영어로: 문장을 주는 때(어떻게 말하는지 물음, 한국어로 한 답, 질문과 맞지 않는 답, 무엇·어디·언제에 이름만 한 답, 뒤엉켰지만 짐작되는 답), 주지 않는 때(맞장구, 짧은 완성 문장, 주제 고르기, 작은 실수, 짐작 못 하는 말 → 지금처럼 다시 말해 달라), 모양(내용에 반응 → 건네는 말 → 줄을 바꿔 `>> ` + 문장, 새 질문 없음, 칭찬 금지(대답이 안 된 답), 건네는 말 되풀이 금지, 문장 12낱말 안쪽), 두 도움 표시(`TALK_HELPED`, `TALK_HELPED_RYAN`)에는 칭찬·평가 없이 이어 가기, 다른 말을 하면 그 말에 답하기. 지금의 「어떻게 말하는지 물으면 … carry on」 두 줄은 이 규칙으로 바꾼다. 예 문장을 넣으면 베끼는지 본다(`docs/guide/PROMPT_정해진_말투를_섞기_20261108.md`).
- 스크립트: `SAY_CASES`(줘야 함: 영어로 how do you say, 한국어 어떻게 말해, 한국어 답, 맞지 않는 답, 이름만 한 답, 뒤엉킨 답) / `NO_SAY_CASES`(맞장구, 짧은 완성 문장, 첫 질문에 주제 낱말, 작은 실수, 알 수 없는 말) / 도움 뒤 이어 가기(라이언 답에 `>>` 문장, 학습자가 그 문장 + `TALK_HELPED_RYAN`; 칭찬 말 `great|good job|perfect|well done|nice try` 세기) / 문장 뒤 다른 말. 세는 것: 줄 것에 `>>`가 있음, 문장 뒤 `?` 없음, 문장 12낱말 이하, 대답 안 된 답 뒤 첫 문장이 칭찬 아님, 안 줄 것에 `>>` 없음. 기존 `flags`의 `no question`은 `>>`가 든 답에는 걸지 않는다.
- [ ] **Step 1:** 스크립트의 새 세기 함수 단위 시험(`test_compare_talk_models.py`, 지어낸 답 글로).
- [ ] **Step 2:** 지시문 고치기. 서버 단위 시험 전체 통과.
- [ ] **Step 3:** `cd server && uv run python scripts/compare_talk_models.py --runs 3` (실제 API, 몇십 센트). 기준: 줄 것 15번 중 13번 넘게 주고, 안 줄 것 잘못 줌 15번 중 1번 이하, 기존 경우(한글, 되받기, 주제) 나빠지지 않음. 닿지 않으면 지시문을 고쳐 다시. 끝내 닿지 않으면 값을 스펙 「한계」에 적는다.
- [ ] **Step 4:** 커밋 `feat(server): have Ryan give a sentence to say and wait`(본문에 잰 값)

### Task 6: 앱 타입, 리듀서, 소희 찬스 막기

**Files:** Modify `app/src/api/types.ts`, `app/src/flow/talk.ts`, `app/src/flow/soheeChance.ts`, `app/src/api/contract.test.ts`; Test `app/src/flow/talk.test.ts`, `app/src/flow/soheeChance.test.ts`

**Interfaces:**
- Produces: `LineKind`에 `"say"`. `export type SayLine = { idx: number; text: string; parts: Said[] }`. `TalkEvent` reply에 `say?: SayLine`. `TalkBubble` ryan에 `say: SayLine | null`(opened 첫 질문과 `say` 없는 reply는 null). `ScriptLine`에 `given_by?: "sohee" | "ryan"`(LINE_KEYS 비교의 Omit에 `dropped`처럼 넣는다). `talk.ts`: `export const sayOf = (s: TalkState): SayLine | null` — 마지막 말풍선이 ryan이고 say가 있으면 그것. `soheeChance.chanceTarget`은 마지막 라이언 말풍선에 say가 있으면 null.
- [ ] **Step 1: 실패하는 시험:** reducer가 `reply`의 `say`를 말풍선에 둔다 / 없으면 null; `sayOf`; `canAskHint`가 say 있는 답에 false; 계약 시험이 say 든 reply 줄을 받는다.
- [ ] **Step 2–4:** 실패 확인, 구현, `npx jest`와 `npx tsc --noEmit` 통과.
- [ ] **Step 5:** 커밋 `feat(app): carry Ryan's say-it sentence on his talk bubble`

### Task 7: 「말해 볼 문장」 칸

**Files:** Create `app/src/ui/SayBox.tsx`; Modify `app/src/screens/TalkScreen.tsx`; Test `app/src/ui/SayBox.test.tsx`(앱에 UI 시험 관례가 없으면 `talk.test.ts`에 순수 함수로)

**Interfaces:**
- Consumes: Task 6의 `SayLine`, `sayOf`.
- `SayBox` props: `{ say: SayLine; current: boolean; open: boolean; onToggle(): void; three: ThreeLine | "loading" | undefined; notesOpen: boolean; onNotes(): void; playing: boolean; listenOk: boolean; onListen(): void; star: { saved: boolean; busy?: boolean; onPress(): void } }`. 모양: 초안 A — `current`면 역할극 `now` 말풍선과 같은 파랑 바탕·파란 테두리(2)·오른쪽, 위에 작게 「말해 볼 문장」, 글 22, 아래 「🔊 듣기」(`InRowButton`), 「읽는 법 보기 ›/접기」, `StarButton`. 펼친 세 줄은 글 자리에(`notesView`, `ThreeLineView bare`). 지난 칸(`!current`)은 테두리 없이 글 17, 누르면(`open`) 버튼이 펼쳐지고, 모아 둔 문장이면 접혀 있어도 `StarMark`.
- TalkScreen: ryan 말풍선과 소희 말풍선 뒤에 `b.say`가 있으면 `SayBox`(current = `b.idx === nowIdx`). 🔊 = `playFromBubble(say.parts 소리, "say:"+say.idx)`. 세 줄 = `api.getThree(rp.id, say.idx)`(Ryan 줄과 같은 경로, 상태는 say idx로 따로, 게이트로 한 번). ☆ = TalkFixScreen이 쓰는 모아 두기 훅 그대로(`say.idx`, `say.text`; 뺄 때 한 번 묻기). 「다시 듣기」(`playLine`)는 답 parts 뒤에 say parts까지. `sayOf(s)`이고 말할 수 있을 때 🎤 위 안내는 「🎤를 누르고 말해 보세요」.
- [ ] **Step 1:** 시험(가능한 만큼: 다시 듣기 소리 목록 순서, 안내 문구 고르기를 순수 함수로).
- [ ] **Step 2–4:** 구현, `npx jest`, `npx tsc --noEmit`.
- [ ] **Step 5:** 에뮬레이터(`jake-english` AVD, emulator-5556)에 깔아 칸, 지난 칸, ☆, 소희 찬스 회색을 스크린샷으로 본다(`docs/guide/DEVENV_폰을_adb로_시험하기_20261108.md`). 말소리는 Task 9에서.
- [ ] **Step 6:** 커밋 `feat(app): show the say-it box under Ryan's bubble`

### Task 8: PRD, 자유 대화 스펙, 가이드, 할 일

**Files:** Modify `docs/PRD.md`(머리 「고침」에 한 줄, 「목소리와 역할」 라이언 칸, 「말이 막혔을 때」의 자유 대화, 「고쳐 주기」 첫 줄 「자유 대화 중에는 끊지 않는다」), `docs/superpowers/specs/2026-11-08-free-talk-design.md`(4 「어떻게 말하는지 물으면」, 「한국어로 물었을 때」, 7 「고르는 차례」, 9 소희 찬스 대상에 이 스펙을 가리키는 줄), `docs/guide/SPEECH_자유대화_기다림과_한국어_가르기_20261108.md`(「답에서 따로 받을 글은 흘려 받는 표시 줄로」 절: 첫 소리를 지키는 까닭, 조각난 표시, 줄을 따로 두어 ☆와 세 줄을 다시 쓰는 것, 잰 값), `docs/guide/README.md` 색인 한 줄, `docs/todo/20261219_02_todo_talk_say_it_save_sentence.md`(상태 **완료**)
- [ ] 바꾼 규칙을 덧붙이지 말고 그 자리를 고친다(옛 내용은 git 이력). 참고 앱 언급 없이.
- [ ] 커밋 `docs: record the say-it sentence in the PRD, free talk spec and guide`

### Task 9: 시험 서버, 폰, PR

- [ ] 학습자 목소리 녹음(만드는 명령은 원래 폴더 `docs/private/mac-env.md`): 한국어로 어떻게 말하는지 묻기, 맞지 않는 영어 답, 이름만 한 답, 그 문장을 따라 한 것. 데이터 사본으로 8791에 이 브랜치 서버를 띄워 `scripts/try_talk.py --port 8791 … --end --show`로 이벤트, 첫 소리, 대화 끝 고쳐 주기를 본다(`docs/guide/DEVENV_폰없이_녹음_시험하기_20261108.md`). 끝나면 녹음과 사본을 지운다.
- [ ] main 세션에 폰을 쓴다고 알린 뒤 폰(adb)으로 시험 서버에 붙인 앱에서 맥 스피커로 녹음을 틀어 본다. 칸, 소리 순서, 🔊, 읽는 법, ☆, 지난 칸, 소희 찬스 회색, 대화 돌아보기를 스크린샷으로 남긴다(「머지 준비 됨」에 붙인다). 폰 시험 녹음은 목록만 적고 지우지 않는다.
- [ ] `git log -p origin/main..HEAD`로 공개 금지(참고 앱, 받아쓴 글, 사용자 인용)를 다시 읽고 push, PR(본문 절은 `AGENTS.md` 「PR과 머지」), pr-review, devlog, Actions 확인, 「머지 준비 됨」을 main 세션으로.
