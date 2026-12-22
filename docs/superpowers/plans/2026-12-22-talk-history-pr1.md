# 자유 대화를 복습하기에 남기기 PR 1 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 한 번이라도 말한 자유 대화를 복습하기의 새 탭 「지난 대화」에 남기고, 라이언이 지은 이름으로 목록을 보이고, 다시 열어 보고 듣고, 이름을 고치고, 지울 수 있게 한다(따라 말하기는 PR 2).

**Architecture:** 맥 서버에 `je_server/talk_history.py`를 새로 둔다. 기록을 읽어 목록 줄, 보관 기록, 소리 키를 만드는 순수 함수와, 이름 짓기·이름 고치기·지우기를 하는 `TalkHistory` 클래스(`Talks`처럼 `Services`가 하나 갖는다)가 들어간다. 앱은 `TalkScreen`의 말풍선 그리기를 `screens/talkBubbles.tsx`의 훅으로 떼어 내고, 새 화면 `TalkHistoryScreen`이 같은 훅으로 말풍선을 그린다. 기록에서 말풍선을 만드는 규칙은 `flow/talkHistory.ts`의 순수 함수로 둔다.

**Tech Stack:** FastAPI·pydantic(맥 서버, pytest), Expo React Native(jest, TypeScript). 새 의존성 없음.

**Spec:** `docs/superpowers/specs/2026-12-22-talk-history-design.md` (결정: `docs/adr/0017-delete-free-talk-records.md`). 앞선 스펙 `2026-11-08-free-talk-design.md`, `2026-11-07-review-screens-design.md`, `2026-12-19-talk-say-it-design.md`, `2026-12-20-talk-subtitle-remember-design.md`를 함께 읽는다.

## Global Constraints

- 새 의존성 없음. 역할극 기록은 지우지 않는다(`kind != "talk"`이면 404).
- 기록의 새 칸 `name: str | None`(없으면 JSON에서 뺀다), `kept: bool`(거짓이면 JSON에서 뺀다). `frame.title_ko`는 바꾸지 않는다. `contract/roleplay.json`과 `contract/talk.json`은 그대로 통과해야 한다.
- 이름: 라이언이 짓는 것은 지시문으로 「한국어, 공백 포함 15자 안쪽, 따옴표·마침표·이모지 없이」. 받아들이는 것과 사용자가 고치는 것은 앞뒤 공백을 뗀 1~30자.
- 이름 짓기: `claude_quick` 모델(`Claude.quick`), 대화 글은 앞에서부터 4,000자, 동시에 4개, 8초 기다리고 목록을 돌려준다. 이름 있는 대화는 부르지 않는다. 이름과 대화 글은 로그에 남기지 않는다.
- 맥 경로: 대화 폴더 `data_dir/roleplays/{id}/`, 강세 값 `data_dir/stress/{id}/`, 임시 파일 `data_dir/tmp/{id}-*`, 소리 `data_dir/audio/{key}.m4a`와 느린 사본 `{key}@{rate}.m4a`. 소리 키는 64자 16진수만 파일 이름으로 쓴다.
- 모든 새 경로는 토큰 뒤에, ID는 `ID`(12자 16진수) 패턴(`REVIEW.md` 「맥 서버 보안」).
- 로그에는 지운 대화 ID, 지운 녹음 수, 옮긴 문장 수, 지운 소리 수만(`REVIEW.md` 「녹음 처리」).
- 앱 문구(그대로): 탭 「지난 상황」·「지난 대화」·「모아 둔 문장 N」, 목록 위 「최근에 한 것부터」, 빈 목록 「아직 한 자유 대화가 없어요」, 줄 아래 「12월 22일 오후 12:59 · 10번 말함」, 확인 창 제목 「이 대화를 지울까요?」, 글 「맥에 남은 이 대화와 내 녹음 N개가 지워져요. 되돌릴 수 없어요.」(+ 줄 바꿈 「이 대화에서 모아 둔 문장 M개는 남아요.」), 버튼 「취소」·「지우기」(`destructive`, 안드로이드에서는 시스템 색), 고친 문장 칸 제목 「라이언이 고쳐 준 문장」, 이름 고치기 「취소」·「저장」.
- 탭 글자 16 → 15. 360dp 폭에서 「모아 둔 문장 12」까지 한 줄에 드는지 폰에서 본다.
- 공개 저장소: `AGENTS.md` 「공개 저장소」. 시험용 지어낸 대화에는 개인 내용을 쓰지 않는다. 사용자의 실제 대화 내용을 어떤 파일에도 옮기지 않는다.
- git은 `/usr/bin/git`. `git add`는 파일을 지정. Conventional Commits 영어(scope `server`, `app`, 문서는 `prd`·`guide`), `git commit -F - <<'EOF'`, AI 서명 없음, 끝에 `Refs: docs/superpowers/specs/2026-12-22-talk-history-design.md`.
- 시험: 서버 `cd server && uv run pytest -q`, 앱 `cd app && npx jest` 와 `npx tsc --noEmit`.

## 확인해 둔 것

- 녹음 파일: `rec/{idx}-{n}.m4a`, 재생용 사본 `rec/{idx}-{n}.play.m4a`(`store.py`). 녹음 수는 `^\d+-\d+\.m4a$`만 센다.
- 임시 WAV: `tmp/{rp_id}-{idx}-{n}.wav`(`engine.py` 525, `talk.py` 639). 강세 값: `stress.out_path` = `data_dir/stress/{rp_id}/{idx}-{n}.json`. `Store.root`가 `data_dir`다.
- 기록에 없는 고정 소리는 `Engine.warm`이 만드는 것뿐이다(`PHRASES`, `TIPS`는 라이언 한국어, `TALK_OPENERS`, `TALK_PHRASES`는 라이언 영어, `SOHEE_PHRASES["hint_full"]`는 소희 한국어). 그 밖의 소리(평가 한마디, 읽어 준 문장, 목록 상황의 미리 만든 소리)는 기록이 가리키거나 쓸 때 `voice.say`로 다시 만든다. 그래서 지우지 않을 키 = 다른 모든 기록(보관 기록 포함)이 가리키는 키 ∪ 고정 소리 키.
- 소리 키를 모으는 곳: 줄의 `audio`, `parts[].audio`, `ko_audio`, `hint.audio`, `fix.why_audio`, 그리고 시도의 `audio`(평가 한마디 소리, PR 2에서 대화 줄에 쌓인다). 스펙 8의 목록에 시도의 소리를 더했다(그 대화만 쓰던 소리라서).
- 지우는 동안 다른 요청이 기록을 다시 쓰지 않게 `engine.lock(id)` 안에서 지운다. 뒤에 오는 줄 작업(`update_line`, `save_attempt`)은 `store.load`가 `KeyError`를 내 조용히 끝난다. 대화가 아직 돌고 있으면(`Talks.turning`, `Talks.running`, 끝내는 중) 409 `busy`.
- 보관 기록 줄 번호는 0부터 새로 매기므로, ☆ 문장이 고친 문장이어도 `fix`를 옮기지 않는다. `fix` 없는 `kind: "fix"` 줄은 `Engine.context`와 `_make_ko`가 이미 보통 줄로 다룬다. 보관 기록에서는 두 곳 다 앞뒤 줄을 쓰지 않는다(스펙 7, `context`도 같은 까닭으로 더했다).
- `ReviewScreen`은 열릴 때마다 목록을 부른다. 다시 연 대화에서 돌아오면 `ReviewScreen`이 새로 그려지므로, 고친 이름과 지운 줄이 따로 손대지 않아도 목록에 맞게 나온다.

## Review Focus

1. **이미 맥에 있는 14개를 처음 열 때:** 동시에 4개씩 부르다 8초가 지나면 이름 없는 줄이 따옴표 속 첫 말로 나오고, 늦게 온 이름은 저장되어 다음에 나온다. 두 번 빠르게 열어도 대화마다 Claude 호출은 한 번이다 — Task 3 `test_slow_names_come_back_later_once`.
2. **지우는 도중 실패(디스크, 모아 둔 문장 파일 쓰기):** 보관 기록을 만들다 실패하면 대화가 그대로 남고, 모아 둔 문장 파일이 그대로다. 다시 지우면 보관 기록이 둘 생기지 않는다 — Task 5 `test_a_failed_saved_write_leaves_the_talk_and_no_archive`.
3. **같은 글의 소리를 다른 대화가 쓸 때:** 라이언의 첫 질문, 같은 말해 볼 문장을 두 대화에서 받은 경우, 고정 소리와 같은 글. 지운 뒤에도 남은 쪽 🔊가 나온다 — Task 5 `test_shared_and_fixed_sounds_stay`.
4. **보관 기록으로 옮긴 ☆ 문장 연습:** 모아 둔 문장 목록에 「자유 대화」로 그대로 나오고, 줄 불러오기·통역·연습 시도 저장이 되며, 「앞의 말」이 보이지 않는다 — Task 5 `test_saved_sentences_still_work_after_delete`, Task 8 `savedBefore` 시험.
5. **다시 연 대화의 말풍선 규칙:** 다시 말하기로 버린 차례와 그 뒤 라이언 답, 옛 `help` 줄, 소희 찬스는 보이지 않고, 말해 볼 문장은 그 답 아래에 붙는다. 녹음이 없는 차례(첫 시도가 없는 옛 기록)는 「내 녹음」이 없다 — Task 7 `historyBubbles` 시험.

---

## 파일 지도

| 파일 | 맡는 것 |
|---|---|
| `server/je_server/models.py` | `Roleplay.name`, `Roleplay.kept`, 빈 값 JSON에서 빼기 |
| `server/je_server/talk_history.py` (새) | 목록 줄, 이름 짓기 입력, 보관 기록 만들기, 소리 키 모으기(순수 함수) + `TalkHistory`(목록과 이름 짓기, 이름 고치기, 지우기) |
| `server/je_server/claude.py`, `prompts.py` | `Claude.name_talk`, `TALK_NAME_SYSTEM`, `TALK_NAME_SCHEMA` |
| `server/je_server/engine.py` | `fixed_sounds()`(warm과 함께 씀), 보관 기록이면 `context`·`_make_ko`가 앞뒤 줄을 쓰지 않음 |
| `server/je_server/app.py` | `Services.history`, `GET /talks`, `POST /talks/{id}/title`, `DELETE /talks/{id}` |
| `server/je_server/store.py` | 맨 위 주석, `remove(rp_id)`(대화 폴더·강세 값·임시 파일 지우기), `rec_count(rp_id)` |
| `server/scripts/try_talk_names.py` (새) | 지어낸 대화 열 개로 실제 모델 이름 짓기 |
| `contract/talks.json` (새) | `GET /talks` 예 |
| `app/src/api/types.ts`, `client.ts` | `TalkRow`, `Roleplay.name?`, `Roleplay.kept?`, `talks`, `renameTalk`, `deleteTalk` |
| `app/src/flow/talkHistory.ts` (새) | 기록 → 말풍선과 고친 문장, 줄 글, 이름 검사, 확인 창 글 |
| `app/src/flow/state.ts` | 화면 `talks`·`talkView`, `State.talk`, 이동 |
| `app/src/screens/talkBubbles.tsx` (새) | `TalkScreen`에서 떼어 낸 말풍선 그리기 훅 |
| `app/src/screens/TalksTab.tsx`, `TalkHistoryScreen.tsx` (새) | 목록 탭, 다시 연 대화 |
| `app/src/screens/ReviewScreen.tsx`, `ui/Tabs.tsx`, `App.tsx`, `flow/talk.ts` | 탭 셋, 글자 15, 화면 잇기, 보관 기록의 `savedBefore` |

---

### Task 1: 기록의 이름과 보관 표시, 보관 기록의 앞뒤 줄

**Files:**
- Modify: `server/je_server/models.py` (`Roleplay`)
- Modify: `server/je_server/engine.py` (`context`, `_make_ko`)
- Test: `server/tests/test_talk_history.py` (새)

**Interfaces:**
- Produces: `Roleplay.name: str | None = None`, `Roleplay.kept: bool = False`. JSON에서 `name`이 None이면, `kept`가 False이면 뺀다(`ScriptLine._leave_out_no_given`과 같은 `model_serializer(mode="wrap")`).

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
from fakes import talk_example

def test_name_and_kept_are_left_out_when_empty():
    raw = talk_example().model_dump(mode="json")
    assert "name" not in raw and "kept" not in raw
    named = talk_example().model_copy(update={"name": "주말 등산 이야기", "kept": True}).model_dump(mode="json")
    assert named["name"] == "주말 등산 이야기" and named["kept"] is True

async def test_a_kept_record_sends_no_lines_around(engine, fake_claude):
    rp = talk_example().model_copy(update={"id": "0123456789ab", "kept": True})
    engine.store.save(rp)
    await engine.ko(rp.id, 1)
    call = fake_claude.interpret_calls[-1]
    assert call["before"] is None and call["after"] is None
    assert Engine.context(rp, 1) == f"장소: {rp.frame.place_ko}. "
```

- [ ] **Step 2:** `cd server && uv run pytest tests/test_talk_history.py -q` → 둘 다 FAIL(`name` 없음).
- [ ] **Step 3:** `Roleplay`에 두 칸과 serializer를 더한다. `Engine.context`는 `rp.kept`이면 `near = []`, `_make_ko`는 `rp.kept`이면 `before, after = None, None`.
- [ ] **Step 4:** 위 시험과 `tests/test_contract.py` 전체 PASS(옛 예가 그대로 맞는지).
- [ ] **Step 5:** 커밋 `feat(server): add a talk name and a kept mark to records`.

### Task 2: 목록 줄과 보관 기록, 소리 키(순수 함수)

**Files:**
- Create: `server/je_server/talk_history.py`
- Modify: `server/je_server/store.py` (`rec_count`, 맨 위 주석)
- Test: `server/tests/test_talk_history.py`

**Interfaces:**
- Consumes: Task 1의 `name`, `kept`.
- Produces:
  - `mine(rp: Roleplay) -> list[ScriptLine]`: `kind in ("turn", "ask")`이고 `dropped` 아닌 줄.
  - `listed(rp: Roleplay) -> bool`: `kind == "talk"`, `not kept`, `mine(rp)`가 있음.
  - `row(rp: Roleplay, recordings: int, saved: int) -> dict`: `{"id", "title": rp.name, "first": mine(rp)[0].text, "created", "turns": len(mine(rp)), "recordings", "saved"}`.
  - `name_input(rp: Roleplay) -> str`: 버리지 않은 줄(`help` 제외)을 「Ryan: …」/「Me: …」 한 줄씩, 고친 문장 줄은 빼고, 앞에서부터 `NAME_INPUT_MAX = 4000`자.
  - `clean_name(text: str) -> str | None`: 앞뒤 공백·따옴표(「」"'“”)·끝 마침표를 떼고 1~30자면 그 글, 아니면 None. `NAME_MAX = 30`.
  - `saved_on(rp: Roleplay, items: list[Saved]) -> list[tuple[Saved, ScriptLine]]`: `s.rp_id == rp.id`인 항목과 그 줄(`Engine._resolve`와 같은 규칙: 제 번호의 줄이 같은 문장이면 그 줄, 아니면 같은 문장의 첫 줄, 없으면 뺀다).
  - `archive_of(rp: Roleplay, picked: list[tuple[Saved, ScriptLine]], new_id: str) -> tuple[Roleplay, list[Saved]]`: 보관 기록(같은 `created`, `situation`, `frame`, `name`, `kind="talk"`, `kept=True`, 시도 없음)과 고쳐 쓴 항목들(`rp_id=new_id`, `idx`는 0부터, `key`와 `at`은 그대로). 줄에 옮기는 칸: `speaker`, `text`, `kind`, `three`, `audio`, `ko`, `ko_audio`, `parts`, `chunk`. 옮기지 않는 칸: `fix`, `hint`, `heard_upto`, `given`, `given_by`, `dropped`.
  - `sound_keys(rp: Roleplay) -> set[str]`: 「확인해 둔 것」의 여섯 곳, `KEY`(64자 16진수)에 맞는 것만.
  - `Store.rec_count(rp_id: str) -> int`: `rec/`에서 `^\d+-\d+\.m4a$`인 파일 수, 폴더가 없으면 0.

- [ ] **Step 1: 실패하는 시험 쓰기** (기록은 `talk_example()`에 줄과 시도를 더해 만든다)

```python
def test_only_spoken_talks_are_listed():
    talk = talk_example()
    assert listed(talk)
    assert not listed(talk.model_copy(update={"lines": talk.lines[:1]}))          # 첫 질문뿐
    assert not listed(talk.model_copy(update={"kept": True}))
    assert not listed(talk.model_copy(update={"kind": "roleplay"}))
    only_dropped = [l.model_copy(update={"dropped": l.kind in ("turn", "ask")}) for l in talk.lines]
    assert not listed(talk.model_copy(update={"lines": only_dropped}))

def test_row_counts_my_turns_and_gives_the_first_one():
    talk = talk_example()
    r = row(talk, recordings=3, saved=1)
    assert r == {"id": talk.id, "title": None, "first": mine(talk)[0].text, "created": talk.created,
                 "turns": len(mine(talk)), "recordings": 3, "saved": 1}

def test_name_input_is_cut_at_4000():
    long = talk_example().model_copy(update={"lines": [...]})  # 한 줄 300자짜리 turn 20개
    assert len(name_input(long)) == 4000

def test_clean_name():
    assert clean_name("  「주말 등산 이야기」. ") == "주말 등산 이야기"
    assert clean_name("   ") is None and clean_name("가" * 31) is None and clean_name("가" * 30) == "가" * 30

def test_archive_keeps_the_saved_lines_only():
    # say 줄과 fix 줄을 ☆한 대화: 보관 기록은 그 두 줄만, 번호 0·1, fix와 hint 없이, 소리와 세 줄과 chunk는 그대로
    ...
    assert [l.idx for l in kept.lines] == [0, 1] and kept.kept and kept.name == talk.name
    assert all(l.fix is None and l.hint is None for l in kept.lines)
    assert [(s.rp_id, s.idx, s.key, s.at) for s in moved] == [(new_id, 0, k0, at0), (new_id, 1, k1, at1)]

def test_sound_keys_cover_lines_parts_ko_hint_fix_and_tries(): ...

def test_rec_count_skips_play_copies(engine):
    # rec/1-1.m4a, rec/1-2.m4a, rec/1-1.play.m4a → 2; 폴더 없는 ID → 0
```

- [ ] **Step 2:** 시험 실행 → FAIL(모듈 없음).
- [ ] **Step 3:** 위 함수들을 쓴다. `store.py` 맨 위 주석의 「Recordings are never deleted here」를 「Recordings stay until the learner deletes a free talk (ADR-0017, `Store.remove`).」로 고친다.
- [ ] **Step 4:** 시험 PASS.
- [ ] **Step 5:** 커밋 `feat(server): read free talk rows and build kept records`.

### Task 3: 지난 대화 목록과 라이언의 이름 짓기

**Files:**
- Modify: `server/je_server/claude.py`, `server/je_server/prompts.py`, `server/tests/fakes.py`
- Modify: `server/je_server/talk_history.py` (`TalkHistory`)
- Modify: `server/je_server/app.py` (`Services.history`, `GET /talks`)
- Create: `contract/talks.json`
- Test: `server/tests/test_talk_history.py`, `server/tests/test_claude.py`, `server/tests/test_contract.py`

**Interfaces:**
- Produces:
  - `Claude.name_talk(conversation: str) -> str | None`: `_json(self.quick, prompts.TALK_NAME_SYSTEM, conversation, prompts.TALK_NAME_SCHEMA, 100, live=True)`, 답의 `name`을 `clean_name`에 넣은 값. 모양이 다르면 None. API 실패는 `ClaudeUnavailable`.
  - `TALK_NAME_SCHEMA = _obj({"name": STR})`. `TALK_NAME_SYSTEM`: 자유 대화 하나에 붙일 한국어 이름, 공백 포함 15자 안쪽, 무엇을 이야기했거나 연습했는지(예 「주말 등산 이야기」, 「써 둔 글 문장 연습」), 따옴표·마침표·이모지 없이, 대화 글은 영어와 한국어가 섞인다는 것.
  - `FakeClaude.name_talk(conversation)`: `self.name_calls`에 쌓고, `self.name_gate`(Event)를 기다리고, `fail_next`를 따르고, `self.name_answer`(기본 `"주말 이야기"`)를 돌려준다.
  - `class TalkHistory(engine: Engine, talks: Talks)`(지우기가 도는 대화를 막으려고 `Talks`를 받는다): `NAME_WAIT = 8.0`, `NAME_AT_ONCE = 4`(Semaphore), `self.naming: dict[str, asyncio.Task]`(`_keep`로 대화마다 하나).
  - `async TalkHistory.rows() -> list[dict]`: `listed`인 기록을 `created` 내림차순으로, 이름 없는 것은 `naming` 작업을 띄우고 `asyncio.wait(..., timeout=NAME_WAIT)`, 다시 읽어 `row()`로. `saved`는 `len(saved_on(rp, items))`, `recordings`는 `store.rec_count`.
  - `async TalkHistory._name(rp_id) -> None`: 세마포어 안에서 `name_talk(name_input(rp))`, 값이 있으면 `engine.lock` 안에서 다시 읽어 `name`이 아직 None일 때만 저장. 실패(`ClaudeUnavailable`, None)는 저장하지 않고 `log.info("talk name failed %s", rp_id)`.
  - `Services.history: TalkHistory | None = None`(`__post_init__`에서 `TalkHistory(self.engine, self.talks)`).
  - `GET /talks` → `{"items": [row, ...]}`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
async def test_rows_name_each_unnamed_talk_once(engine, talks, fake_claude):
    # 말한 대화 둘, 첫 질문뿐인 대화 하나, 역할극 하나, 보관 기록 하나
    h = TalkHistory(engine, talks)
    first = await h.rows()
    assert [r["id"] for r in first] == [newer.id, older.id]        # 최근에 시작한 것부터
    assert all(r["title"] == "주말 이야기" for r in first)
    await h.rows()
    assert len(fake_claude.name_calls) == 2                         # 이름이 있으면 다시 부르지 않는다
    assert engine.store.load(newer.id).name == "주말 이야기"

async def test_rows_come_without_claude(engine, talks, fake_claude):
    fake_claude.fail_next = True                                    # 하나 실패, 하나는 짓는다
    rows = await TalkHistory(engine, talks).rows()
    assert sorted(r["title"] is None for r in rows) == [False, True]

async def test_slow_names_come_back_later_once(engine, talks, fake_claude, monkeypatch):
    monkeypatch.setattr(TalkHistory, "NAME_WAIT", 0.05)
    fake_claude.name_gate = asyncio.Event()
    h = TalkHistory(engine, talks)
    assert all(r["title"] is None for r in await h.rows())
    assert all(r["title"] is None for r in await h.rows())         # 기다리는 동안 다시 열어도
    fake_claude.name_gate.set(); await asyncio.sleep(0.01)
    assert all(r["title"] == "주말 이야기" for r in await h.rows())
    assert len(fake_claude.name_calls) == 2                         # 대화마다 한 번

async def test_name_input_and_name_are_not_logged(engine, talks, fake_claude, caplog): ...  # caplog에 대화 글도 이름도 없다

def test_talks_route_needs_token_and_lists(client, settings): ...   # 토큰 없이 401, 있으면 {"items": [...]}

# test_claude.py
async def test_name_talk_uses_quick_model_and_cleans(...): ...      # quick 모델, 「"주말 등산 이야기."」 → 「주말 등산 이야기」, 31자 → None
# test_contract.py
def test_talks_example_has_the_engine_shape(): ...                  # set(i) == {"id","title","first","created","turns","recordings","saved"}
```

- [ ] **Step 2:** 시험 실행 → FAIL.
- [ ] **Step 3:** 위 인터페이스대로 쓰고 `contract/talks.json`에 이름 있는 줄과 `title: null`인 줄을 하나씩 둔다(지어낸 영어 잡담).
- [ ] **Step 4:** `uv run pytest -q` 전체 PASS.
- [ ] **Step 5:** 커밋 `feat(server): list spoken free talks with names from Ryan`.

### Task 4: 이름 고치기

**Files:**
- Modify: `server/je_server/talk_history.py`, `server/je_server/app.py`
- Test: `server/tests/test_talk_history.py`

**Interfaces:**
- Produces: `async TalkHistory.rename(rp_id: str, title: str) -> str`(정리한 이름을 돌려준다). `NotFound`: 없거나 자유 대화가 아니거나 보관 기록. `BadName`(새 예외): `clean_name`이 None. 경로 `POST /talks/{rp_id}/title` 본문 `{"title": str}`(pydantic `max_length=100`) → `{"title": …}`, `BadName`은 422 `bad_request`.

- [ ] **Step 1: 실패하는 시험**

```python
def test_rename_keeps_the_name_and_ryan_does_not_rename(client, engine, fake_claude):
    r = client.post(f"/talks/{talk.id}/title", json={"title": "  써 둔 글 연습 "})
    assert r.json() == {"title": "써 둔 글 연습"}
    assert client.get("/talks").json()["items"][0]["title"] == "써 둔 글 연습" and fake_claude.name_calls == []

def test_rename_checks_length_and_kind(client, engine):
    assert client.post(f"/talks/{talk.id}/title", json={"title": " "}).status_code == 422
    assert client.post(f"/talks/{talk.id}/title", json={"title": "가" * 31}).status_code == 422
    assert client.post(f"/talks/{roleplay.id}/title", json={"title": "이름"}).status_code == 404
    assert client.post("/talks/xyz/title", json={"title": "이름"}).status_code == 422
```

- [ ] **Step 2:** FAIL 확인. **Step 3:** 구현(`engine.lock` 안에서 다시 읽어 저장). **Step 4:** PASS.
- [ ] **Step 5:** 커밋 `feat(server): rename a free talk`.

### Task 5: 지우기, ☆ 문장 보관, 소리 정리

**Files:**
- Modify: `server/je_server/talk_history.py`, `server/je_server/store.py`, `server/je_server/engine.py`, `server/je_server/app.py`
- Test: `server/tests/test_talk_history.py`

**Interfaces:**
- Consumes: Task 2의 `saved_on`, `archive_of`, `sound_keys`.
- Produces:
  - `Engine.fixed_sounds() -> list[tuple[str, str, str]]`: `(text, voice, lang)`. `warm`은 이것을 돌며 만든다(지금 순서와 `check=True` 그대로). `Engine.fixed_keys() -> set[str]`: `voice.key(...)`로.
  - `Store.remove(rp_id: str) -> None`: `roleplays/{id}/` 통째로, `stress/{id}/`, `tmp/{id}-*`. 없는 것은 넘어간다. `_dir`의 ID 검사를 거친다.
  - `async TalkHistory.delete(rp_id: str) -> dict` → `{"recordings": n, "moved": m}`. `NotFound`: 없거나 자유 대화가 아니거나 보관 기록. `TalkBusy`: `rp_id in talks.turning or rp_id in talks.running or talks._ending(rp_id) is not None`.
  - 차례(모두 `engine.lock(rp_id)` 안, 1은 `engine.saved_lock` 안):
    1. `saved_on`이 있으면 `archive_of(rp, picked, store.new_id())` → `store.save(archive)` → 항목을 바꿔 `store.save_saved(items)`. `save_saved`가 실패하면 방금 만든 보관 기록 폴더를 지우고 예외를 올린다(대화는 그대로).
    2. `n = store.rec_count(id)`, `keys = sound_keys(rp)`, `store.remove(id)`.
    3. `keep = ⋃ sound_keys(r) for r in store.all() ∪ engine.fixed_keys()`; `keys - keep`의 `audio/{key}.m4a`와 `audio/{key}@*.m4a`를 지운다.
    4. `log.info("talk deleted %s recordings=%d moved=%d sounds=%d", ...)`.
  - `DELETE /talks/{rp_id}` → 위 dict. `NotFound` 404, `TalkBusy` 409 `busy`.

- [ ] **Step 1: 실패하는 시험**

```python
async def test_delete_removes_the_talk_everywhere(engine, talks):
    # 녹음 2개 + 재생용 사본, stress/{id}/1-1.json, tmp/{id}-1-1.wav, 다른 대화의 tmp 파일
    out = await TalkHistory(engine, talks).delete(talk.id)
    assert out == {"recordings": 2, "moved": 0}
    assert not (root / "roleplays" / talk.id).exists() and not (root / "stress" / talk.id).exists()
    assert list((root / "tmp").glob(f"{talk.id}-*")) == [] and (root / "tmp" / f"{other.id}-1-1.wav").exists()

async def test_saved_sentences_still_work_after_delete(engine, talks, client):
    # say 줄 하나와 fix 줄 하나를 ☆ → 지우기
    out = await TalkHistory(engine, talks).delete(talk.id)
    assert out["moved"] == 2
    items = engine.saved()
    assert [i["title_ko"] for i in items] == ["자유 대화", "자유 대화"] and all(i["rp_id"] != talk.id for i in items)
    archive = engine.store.load(items[0]["rp_id"])
    assert archive.kept and archive.kind == "talk"
    assert (await engine.line(archive.id, items[0]["idx"])).text == items[0]["text"]
    # 보관 기록은 지난 대화·지난 상황·이어 하기·최근 상황·복사에서 빠진다
    assert all(r["id"] != archive.id for r in await TalkHistory(engine, talks).rows())
    assert engine.past() == [] and engine.resume() is None and engine.store.recent_situations() == []
    assert client.post(f"/roleplays/{archive.id}/copy").status_code == 404   # `Engine.copy`가 자유 대화를 막는다
    assert client.delete(f"/talks/{archive.id}").status_code == 404

async def test_shared_and_fixed_sounds_stay(engine, talks, fake_voice):
    # 지울 대화: 첫 질문(고정 소리), 다른 대화와 같은 say 글, 이 대화만의 reply·ko_audio·hint.audio·why_audio·시도 audio,
    # 이 대화만의 키의 느린 사본 @0.6
    await TalkHistory(engine, talks).delete(talk.id)
    assert fake_voice.path(opener_key).exists() and fake_voice.path(shared_key).exists()
    assert not any(fake_voice.path(k).exists() for k in own_keys)
    assert not (fake_voice.audio_dir / f"{own_keys[0]}@0.6.m4a").exists()

async def test_a_failed_saved_write_leaves_the_talk_and_no_archive(engine, talks, monkeypatch):
    monkeypatch.setattr(engine.store, "save_saved", raising_oserror)
    with pytest.raises(OSError):
        await TalkHistory(engine, talks).delete(talk.id)
    assert engine.store.load(talk.id).id == talk.id and not any(r.kept for r in engine.store.all())
    monkeypatch.undo()
    assert (await TalkHistory(engine, talks).delete(talk.id))["moved"] == 1   # 다시 지우면 하나만 만든다
    assert sum(r.kept for r in engine.store.all()) == 1

def test_delete_route(client, ...):
    # 역할극 ID 404, 없는 ID 404, 잘못된 ID 422, 토큰 없이 401, 대화가 도는 중(talks.turning에 넣고) 409 busy

def test_warm_makes_the_fixed_sounds(engine, fake_voice): ...    # fixed_keys()가 warm이 만든 키와 같다
```

- [ ] **Step 2:** FAIL 확인. **Step 3:** 구현. **Step 4:** `uv run pytest -q` 전체 PASS.
- [ ] **Step 5:** 커밋 `feat(server): delete a free talk and keep its saved sentences`.

### Task 6: 실제 모델로 이름 짓기 보기

**Files:**
- Create: `server/scripts/try_talk_names.py`

**Interfaces:**
- Consumes: `Claude.name_talk`, `name_input`. 설정은 `Settings`(`.env`)에서, `claude_quick` 모델.

- [ ] **Step 1:** 지어낸 대화 열 개를 스크립트 안에 둔다: 영어 잡담 셋(주말, 음식, 날씨), 한국어로 물은 것 둘, 말해 볼 문장으로 써 둔 글을 문장마다 따라 말한 것 둘(글은 지어낸 짧은 자기소개와 여행 이야기), 짧은 대화(두 차례) 하나, 4,000자를 넘는 긴 대화 하나, 다시 말하기로 버린 차례가 있는 것 하나. 각 이름과 글자 수를 찍고, 15자를 넘거나 None이면 표시한다.
- [ ] **Step 2:** `cd server && uv run python scripts/try_talk_names.py` 실행(비용: Haiku 5.5 열 번, 모두 합쳐 0.2센트 안쪽). 결과를 읽고 엉뚱하거나 15자를 넘는 것이 있으면 `TALK_NAME_SYSTEM`을 고쳐 다시 돌린다.
- [ ] **Step 3:** 커밋 `test(server): try free talk names on the real model` (본문에 이름 열 개와 고친 지시문 요약).

### Task 7: 앱 API와 기록에서 말풍선 만들기

**Files:**
- Modify: `app/src/api/types.ts`, `app/src/api/client.ts`, `app/src/api/contract.test.ts`
- Create: `app/src/flow/talkHistory.ts`, `app/src/flow/talkHistory.test.ts`

**Interfaces:**
- Produces:
  - `type TalkRow = { id: string; title: string | null; first: string; created: string; turns: number; recordings: number; saved: number }`, `TALK_ROW_KEYS`. `Roleplay`에 `name?: string; kept?: boolean`(계약의 `Same<keyof Roleplay, …>`은 `Omit<Roleplay, "name" | "kept">`로).
  - `api.talks(): Promise<TalkRow[]>`(`GET /talks`, 이름 짓기를 기다리므로 `TIMEOUT`), `api.renameTalk(id, title): Promise<{ title: string }>`, `api.deleteTalk(id): Promise<{ recordings: number; moved: number }>`(`DELETE`, `request`에 `method: "DELETE"`).
  - `historyBubbles(rp: Roleplay): TalkBubble[]`: 버린 줄과 `help`와 `fix` 줄은 빼고, `reply`는 `{kind:"ryan", parts: parts ?? [], heard: heard_upto ?? null, say}`(바로 뒤 `say` 줄을 `SayLine`으로), `turn`·`ask`는 `{kind:"me", korean: kind === "ask", rec}`. `rec`는 그 줄의 `mode === "turn"` 시도 가운데 마지막 것, 없으면 `null`(`TalkBubble`의 `me.rec`를 `TryRef | null`로 넓히고 `TalkScreen`은 그대로 값을 넣는다).
  - `historyFixes(rp: Roleplay): ScriptLine[]`: `kind === "fix"` 줄, 번호 순.
  - `rowTitle(row: TalkRow): string`: `title ?? "“" + first + "”"`.
  - `rowWhen(row: Pick<TalkRow, "created" | "turns">): string`: 「12월 22일 오후 12:59 · 10번 말함」(오전/오후, 12시는 오후 12, 0시는 오전 12, 분 두 자리).
  - `nameToSave(text: string): string | null`: 앞뒤 공백을 떼고 1~30자면 그 글.
  - `deleteNotice(row: Pick<TalkRow, "recordings" | "saved">): string`: 전역 제약의 글, `saved > 0`일 때만 둘째 줄.

- [ ] **Step 1: 실패하는 시험** (`contract/talk.json`과 `contract/talks.json`으로)

```ts
test("bubbles from a talk record", () => {
  const b = historyBubbles(talk as Roleplay);
  expect(b.map((x) => x.kind)).toEqual(["ryan", "me", "me", "ryan", "me", "ryan"]); // help와 fix는 빠진다
  expect(b[1]).toMatchObject({ kind: "me", korean: true });
});
test("a dropped turn and Ryan's reply after it are left out; a say line goes under its reply", ...);
test("a turn without a try has no recording", ...);
test("row text", () => {
  expect(rowWhen({ created: "2026-12-22T12:59:00", turns: 10 })).toBe("12월 22일 오후 12:59 · 10번 말함");
  expect(rowWhen({ created: "2026-12-22T00:05:00", turns: 1 })).toBe("12월 22일 오전 12:05 · 1번 말함");
  expect(rowTitle({ ...row, title: null, first: "I went hiking." })).toBe("“I went hiking.”");
});
test("names to save", () => {
  expect(nameToSave("  연습  ")).toBe("연습");
  expect(nameToSave(" ")).toBeNull();
  expect(nameToSave("가".repeat(31))).toBeNull();
});
test("delete notice", () => {
  expect(deleteNotice({ recordings: 3, saved: 0 })).toBe("맥에 남은 이 대화와 내 녹음 3개가 지워져요. 되돌릴 수 없어요.");
  expect(deleteNotice({ recordings: 3, saved: 2 })).toBe(
    "맥에 남은 이 대화와 내 녹음 3개가 지워져요. 되돌릴 수 없어요.\n이 대화에서 모아 둔 문장 2개는 남아요.");
});
test("talks example has the keys the app reads", ...);
```

- [ ] **Step 2:** `npx jest src/flow/talkHistory.test.ts src/api` → FAIL. **Step 3:** 구현. **Step 4:** `npx jest` 와 `npx tsc --noEmit` PASS.
- [ ] **Step 5:** 커밋 `feat(app): read free talk rows and build bubbles from a record`.

### Task 8: 화면 이동과 보관 기록의 앞의 말

**Files:**
- Modify: `app/src/flow/state.ts`, `app/src/flow/state.test.ts`, `app/src/flow/talk.ts`, `app/src/flow/talk.test.ts`

**Interfaces:**
- Produces:
  - `Screen`에 `"talks"`(지난 대화 탭), `"talkView"`(다시 연 대화). `State.talk: TalkRow | null`(초기 null).
  - 액션 `{ type: "openTalks" }`(탭: `past`·`saved`·`talks` 사이에서만), `{ type: "openTalkRun"; row: TalkRow }`(`talks`에서만 → `talkView`, `talk: row`), `{ type: "talkDeleted" }`(`talkView`에서만 → `talks`). `back`: `talkView` → `{ ...initial, screen: "talks" }`, `talks` → 홈(지금 `past`·`saved`와 같다).
  - `savedBefore(rp, line)`: `rp.kept`이면 `undefined`.

- [ ] **Step 1: 실패하는 시험**

```ts
test("the talks tab sits beside the other two", () => {
  const s = reduce({ ...initial, screen: "past" }, { type: "openTalks" });
  expect(s.screen).toBe("talks");
  expect(reduce(s, { type: "openSaved" }).screen).toBe("saved");
  expect(reduce({ ...initial, screen: "home" }, { type: "openTalks" }).screen).toBe("home");
});
test("a talk opened from the list goes back to the list", () => {
  const v = reduce({ ...initial, screen: "talks" }, { type: "openTalkRun", row });
  expect(v).toMatchObject({ screen: "talkView", talk: row });
  expect(reduce(v, { type: "back" })).toMatchObject({ screen: "talks", talk: null });
  expect(reduce(v, { type: "talkDeleted" })).toMatchObject({ screen: "talks", talk: null });
  expect(reduce({ ...initial, screen: "talks" }, { type: "back" }).screen).toBe("home");
});
test("a kept record shows no line before", () => {
  expect(savedBefore({ ...talkRp, kept: true }, talkRp.lines[3])).toBeUndefined();
});
```

- [ ] **Step 2:** FAIL. **Step 3:** 구현. **Step 4:** `npx jest`, `npx tsc --noEmit` PASS.
- [ ] **Step 5:** 커밋 `feat(app): move between the talks tab and an opened talk`.

### Task 9: 말풍선 그리기를 `TalkScreen`에서 떼어 내기

**Files:**
- Create: `app/src/screens/talkBubbles.tsx`
- Modify: `app/src/screens/TalkScreen.tsx`

**Interfaces:**
- Produces: `useTalkBubbles(o: { rp: Roleplay | null; sounds: SoundQueue; bubbles: TalkBubble[]; mayListen: () => boolean; mayAutoKo: (auto: boolean) => boolean; mounted: { current: boolean } })` →
  `{ ryanBubble(b, o: { isNow: boolean; speaking: boolean }): ReactNode; sayBox(say: SayLine, current: boolean): ReactNode; myBubble(b, below?: ReactNode): ReactNode; playFromBubble(srcs, tag): void; toggleBubble(idx): void; openRow: string | null; listenOk: boolean; playingTag: string | null; styles }`.
  훅이 갖는 상태: `openRow`, `threes`, `notesOpen`(+ `notesGates`), `subOpen`(+ `useLayoutEffect`의 `withNewBubbles`), `koOpen`(+ `useInterpret`), `useSaved`. 소희 찬스, 다시 말하기, 마이크, 「help」 말풍선은 `TalkScreen`에 남는다(`myBubble`의 `below`로 다시 말하기 버튼을 넣는다). 말풍선 스타일(`bubble`, `ryan`, `user`, `ryanOpen`, `userOpen`, `ryanText`, `plainText`, `unheard`, `links`, `link`)은 이 파일로 옮기고 `TalkScreen`은 가져다 쓴다. `HiddenWords`도 옮긴다.
- 그리는 결과는 지금과 한 글자도 다르지 않아야 한다(동작을 바꾸지 않는 정리).

- [ ] **Step 1:** 옮기기 전에 `npx jest`, `npx tsc --noEmit`가 통과하는 것을 본다.
- [ ] **Step 2:** 옮긴다. `TalkScreen`의 `mayListen`은 `() => mounted.current && mayListenTalk(now.current)`, `mayAutoKo`는 지금 `useInterpret`에 넘기는 함수 그대로.
- [ ] **Step 3:** `npx jest`, `npx tsc --noEmit`, `npx eslint src/screens` PASS. 자유 대화 화면은 Task 11 폰 시험에서 함께 본다.
- [ ] **Step 4:** 커밋 `refactor(app): move free talk bubbles into a shared hook`.

### Task 10: 지난 대화 탭과 다시 연 대화 화면

**Files:**
- Create: `app/src/screens/TalksTab.tsx`, `app/src/screens/TalkHistoryScreen.tsx`
- Modify: `app/src/screens/ReviewScreen.tsx`, `app/src/ui/Tabs.tsx`, `app/App.tsx`

**Interfaces:**
- Consumes: Task 7의 API와 함수, Task 8의 화면과 액션, Task 9의 `useTalkBubbles`.
- `ReviewScreen`의 `tab: "past" | "talks" | "saved"`. `api.talks()`를 `past`와 함께 열 때 한 번 부른다(`talks`, `talksError`, `loadTalks`). 탭 순서 지난 상황 · 지난 대화 · 모아 둔 문장 N. `Tabs`의 `label.fontSize` 15.
- `TalksTab({ items, error, onRetry, dispatch })`: `PastTab`과 같은 모양. 위 작은 글 「최근에 한 것부터」, 줄마다 `ListCard` 안에 `rowTitle`(한 줄, `numberOfLines={1}`)과 그 아래 작은 회색 `rowWhen`, 누르면 `openTalkRun`. 빈 목록 「아직 한 자유 대화가 없어요」.
- `TalkHistoryScreen({ row, sounds, dispatch })`:
  - 열 때 `api.getRoleplay(row.id)` 한 번, 불러오는 동안 `Waiting`, 실패하면 `ErrorText`와 「다시 시도」.
  - 위: `BackButton`(그리고 `useBackKey`), 같은 줄 오른쪽 끝 빨간 글 「지우기」. 그 아래 제목(지금 이름, 없으면 `rowTitle`)과 「✎」, 그 아래 `rowWhen(row)`.
  - 「✎」: 제목 자리가 `TextInput`(지금 이름)이 되고 아래 「취소」·「저장」. 「저장」은 `nameToSave`가 null이면 `disabled`. 저장은 `createGate`로 한 번만, 성공하면 제목을 바꾸고 입력을 닫는다. 실패하면 입력 아래 오류 글.
  - 말풍선: `historyBubbles(rp)`를 `useTalkBubbles`로 그린다. `ryanBubble(b, { isNow: false, speaking: false })`, 말해 볼 문장 `sayBox(b.say, false)`, 내 말풍선 `myBubble(b)`(`rec`가 null이면 「내 녹음」 없음). `mayListen`은 `() => mounted.current`. 🎤, 대화 끝내기, 다시 말하기, 소희 찬스는 없다.
  - 고친 문장: `historyFixes(rp)`가 있으면 맨 아래 「라이언이 고쳐 준 문장」 아래 노란 칸(`colors.feedback`, `TalkFixScreen`의 칸과 같은 색)마다 `fix.said`(회색 취소선), `Chunked`로 칠한 고친 문장, 🔊(`audio`를 `playFromBubble`로), ☆(`useSaved().toggle(rp.id, line.idx, line.text)`). 한국어 설명은 넣지 않는다.
  - 「지우기」: `Alert.alert("이 대화를 지울까요?", deleteNotice(row), [{ text: "취소", style: "cancel" }, { text: "지우기", style: "destructive", onPress }])`. `onPress`는 `createGate`로 `api.deleteTalk(row.id)` 한 번, 끝나면 소리를 멈추고 `dispatch({ type: "talkDeleted" })`, 실패하면 위에 오류 글. 나갈 때(`back`, 지우기) `sounds.clear()`.
- `App.tsx`: `talks`도 `ReviewScreen`, `talkView`는 `<TalkHistoryScreen key={state.talk.id} row={state.talk} …/>`.

- [ ] **Step 1:** 화면 글 규칙 가운데 순수한 것은 Task 7에서 시험했다. 여기서는 `npx tsc --noEmit`, `npx jest`, `npx eslint src` PASS를 본다.
- [ ] **Step 2:** 커밋 `feat(app): add the past talks tab and the opened talk screen`.

### Task 11: 문서와 시험 마무리

**Files:**
- Modify: `docs/PRD.md`(「복습하기」에 「지난 대화」, 고침 줄에 이 스펙, 열린 질문 4를 ADR-0017대로), `docs/superpowers/specs/2026-11-08-free-talk-design.md`(「하지 않을 것」과 8의 「지난 상황에 나오지 않는다」 옆에 「복습하기의 지난 대화에는 나온다(2026-12-22, `2026-12-22-talk-history-design.md`)」), `docs/superpowers/specs/2026-11-07-review-screens-design.md`(맨 위 고침 줄: 탭 셋), `docs/adr/0011-review-from-stored-records.md`(「영향」의 지우지 않는다 줄 옆에 「자유 대화는 ADR-0017」)
- Create: `docs/guide/SERVER_기록_지우기_20261222.md`, 색인 `docs/guide/README.md`

- [ ] **Step 1:** 위 문서를 고친다. 가이드에는 맥 기록 하나가 흩어진 네 곳(대화 폴더, 강세 값, 임시 파일, 소리 저장소)과 소리 키를 여러 기록이 함께 쓴다는 것, 고정 소리는 기록에 없어 `fixed_sounds`로 지킨다는 것, 모아 둔 문장이 가리키는 기록을 지울 때는 먼저 옮긴다는 것, 확인 방법(`test_talk_history.py`의 시험 이름)을 쓴다.
- [ ] **Step 2:** 서버 `uv run pytest -q`, 앱 `npx jest`, `npx tsc --noEmit` 전체 PASS.
- [ ] **Step 3:** 폰 시험(main에 폰·에뮬레이터를 써도 되는지 먼저 묻는다): 실제 데이터 사본을 8792 포트로 띄워(`docs/guide/DEVENV_폰을_adb로_시험하기_20261108.md`) 탭 셋이 한 줄에 드는지, 14개에 이름이 붙는지(처음 8초), 다시 연 대화의 말풍선·듣기·자막·읽는 법·통역·내 녹음, 이름 고치기, 지우기와 확인 창, 지운 뒤 모아 둔 문장 연습, 자유 대화 화면이 전과 같은지(Task 9). 지우기는 사본에서만. 사본은 시험 뒤 저장소 밖 임시 폴더로 옮기고 「지울 폰 시험 녹음」으로 알린다.
- [ ] **Step 4:** 커밋 `docs(prd): add past talks to review` 와 `docs(guide): add where a deleted record lives on the Mac`(type이 다르면 나눈다).
