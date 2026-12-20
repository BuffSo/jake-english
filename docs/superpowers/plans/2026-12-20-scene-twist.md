# 역할극 상황에 꼬임 넣기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 볼일 상황의 역할극에 작은 문제 하나(꼬임)가 들게 한다. 제이크 추천과 직접 설명은 지시문으로, 「미국 여행하기」 목록은 새 상황 셋으로 한다.

**Architecture:** 맥 서버만 바뀐다. `prompts.SCRIPT_SYSTEM`과 `prompts.RECOMMEND_SYSTEM`에 꼬임 규칙을 더하고, `topics.py`의 추천 예 둘을 고치고, 「미국 여행하기」 목록 끝에 `_pick` 셋을 더한다. 대본 검사, 기록 모양, 앱은 그대로다.

**Tech Stack:** Python 3 (uv), pytest, Anthropic API(실제 모델 확인만).

**Spec:** `docs/superpowers/specs/2026-12-20-scene-twist-design.md`

## Global Constraints

- 시험 명령: `server/`에서 `uv run pytest`. 훅 시험은 저장소 뿌리에서 `node --test 'scripts/**/*.test.mjs'`.
- git은 `/usr/bin/git`으로 부른다(worktree에서 RTK가 바꾼 git이 거절된다). `git add`는 파일을 지정한다. 커밋은 `git commit -F - <<'EOF'`, Conventional Commits 영어, scope `server`(문서는 `prd`, `devlog`), 본문 끝에 `Refs: docs/superpowers/specs/2026-12-20-scene-twist-design.md`. AI 서명 줄을 넣지 않는다.
- 내 대사는 정확히 3번, 12낱말 이하. 라이언 대사는 한두 문장(`a.m.`/`p.m.`은 문장 끝이 아니다).
- 공개 저장소: 예문과 상황은 지어낸 것만. 지난 역할극 기록의 대사나 상황, 다른 앱 이야기를 코드, 주석, 시험, 문서, 커밋에 쓰지 않는다.
- `RECOMMEND_SYSTEM`에는 장면 예(「외국인」, 「케이블카」 같은 것)와 끝말(「추천해요」, `JAKE_ENDINGS`의 글)을 넣지 않는다(`test_recommend_system_has_no_scene_of_its_own`, `test_claude.py:754`). 꼬임의 종류는 장소 없는 일반 영어로만 쓴다.
- 실제 모델 시험은 한 번 돌린 값을 먼저 재고 합계를 어림한다. 1달러를 넘을 것 같으면 멈추고 main 세션에 묻는다.
- 옆 시험 서버는 포트 8792, 데이터는 앱 데이터 폴더의 복사본(`JE_DATA_DIR`). 실제 서버 8787은 건드리지 않는다.

## Review Focus

1. 꼬임을 밝힌 추천 문장에 「상황」이 두 번 드는 경우(「…꽉 찬 상황에서 다른 시간을 묻는 상황을 골라 봤어요.」): 끝말 갈아 끼우기가 마지막 「상황」 뒤만 바꾸고 앞 구를 지우지 않아야 한다. → Task 3에 `strip_endings` 시험.
2. 새 목록 대본의 문장이 지난 역할극 기록의 문장과 같거나 거의 같은 것: 공개 저장소에 기록이 새어 나간다. → Task 1의 기록 대조(개수만 출력).
3. 새 줄의 소희 한국어가 영어보다 더 말하는 것(앞뒤 줄을 이어 읽어 새 뜻이 생김). → Task 1 리뷰에서 줄마다 대조, 시험은 값 낱말만.
4. 「문제 없이」라고 쓴 상황, 인사, 면접에 꼬임이 드는 것: 기계 검사가 없다. → Task 4의 실제 모델 확인과 통과 기준.
5. 꼬임을 넣느라 대본 검사(내 대사 3번)에 자주 걸려 시작이 늦어지거나 대본을 못 만드는 것. → Task 4에서 다시 쓴 수와 실패 수를 센다.

---

### Task 1: 「미국 여행하기」 목록에 꼬임 상황 셋

**Files:**
- Modify: `server/je_server/topics.py` (「미국 여행하기」 `picks` 끝, 머리 주석에 꼬임 상황 한두 줄)
- Test: `server/tests/test_topics.py`

**Interfaces:**
- Produces: 목록 줄 id `u-hotel-early`(나 먼저), `u-cafe-wrong-drink`(라이언 먼저), `u-shirt-exchange`(나 먼저). 카드 이름, 설명, 틀, 대사, 소희 한국어는 스펙 4의 표 그대로.

- [ ] **Step 1: 시험 고치고 더하기**

`test_starting_lists`를 고친다:

```python
assert [len(get(t).picks) for t in ("tourist", "usa", "other")] == [6, 8, 0]
assert [p.id for p in get("usa").picks] == ["u-shrimp-truck", "u-hotel-checkin", "u-sneaker-size",
                                            "u-hotel-online", "u-seafood-walkin",
                                            "u-hotel-early", "u-cafe-wrong-drink", "u-shirt-exchange"]
assert [p.first for p in get("usa").picks] == ["ryan", "user", "user", "ryan", "ryan", "user", "ryan", "user"]
```

새 절 `# --- twist scenes (spec scene-twist 4, 2026-12-20) ---`:

```python
TWIST = ("u-hotel-early", "u-cafe-wrong-drink", "u-shirt-exchange")

def test_twist_values_are_in_the_description():
    hotel, cafe, shirt = (pick("usa", i).situation for i in TWIST)
    assert all(w in hotel for w in ("샌프란시스코", "박(Park)", "오후 3시", "짐을 맡기", "문자"))
    assert all(w in cafe for w in ("시애틀", "따뜻한 바닐라 라테", "아이스", "제이크"))
    assert all(w in shirt for w in ("시카고", "라지", "남색", "회색"))

def test_twist_scripts_say_the_problem():
    said = {i: " ".join(t for _, t in pick("usa", i).script) for i in TWIST}
    assert all(w in said["u-hotel-early"] for w in ("isn't ready", "3 p.m.", "keep my bags", "text you"))
    assert all(w in said["u-cafe-wrong-drink"] for w in ("iced", "hot, not iced", "my mistake"))
    assert all(w in said["u-shirt-exchange"] for w in ("exchange", "out of large", "navy", "gray"))

def test_wrong_drink_is_raised_by_the_learner():
    # spec scene-twist 1: a wrong order is the learner's to point out
    p = pick("usa", "u-cafe-wrong-drink")
    assert p.script[1][0] == "user" and "not iced" in p.script[1][1]

def test_twist_titles_name_no_shop():
    assert all("'" not in pick("usa", i).title_ko for i in TWIST)
```

지금 있는 전체 목록 시험(대본 검사, 제목, 라이언 문장 수, 한글 없음, 소희 한국어)은 `ALL`을 돌므로 새 줄도 저절로 든다.

- [ ] **Step 2: 실패 확인**

Run: `cd server && uv run pytest tests/test_topics.py -q`
Expected: `test_starting_lists`와 새 시험 넷이 FAIL(`KeyError: 'u-hotel-early'` 등).

- [ ] **Step 3: `topics.py`에 `_pick` 셋을 더한다**

스펙 4의 카드 이름, 설명, 먼저 말하는 사람, 틀(나, 라이언, 장소, 목표), 대사와 소희 한국어를 그대로 옮긴다. 낱말을 다듬으면 Step 1의 시험 낱말과 설명의 값이 함께 맞아야 한다. 각 줄 위에 짧은 주석(지어낸 작은 값, 가게 이름이 없는 이유, 카페는 내가 문제를 꺼낸다).

- [ ] **Step 4: 통과 확인**

Run: `cd server && uv run pytest tests/test_topics.py tests/test_picks.py tests/test_api.py -q`
Expected: 모두 PASS.

- [ ] **Step 5: 지난 기록과 대조(개수만)**

앱 데이터 폴더(`server/je_server/config.py`가 정한 기본 데이터 폴더)의 역할극 기록 전부와 새 대사, 소희 한국어, 설명을 맞대 본다. 출력은 개수만: 같은 문장 수, 낱말 다섯 이상 이어지는 겹침 수, 지명과 값(샌프란시스코, 시애틀, 시카고, Park, vanilla latte, navy) 수. 기록의 문장은 출력하지 않는다. 같은 문장이나 다섯 낱말 겹침이 0이 아니면 그 줄을 바꿔 쓴다. 결과 개수는 Task 5의 devlog에 적는다. 스크립트는 scratchpad에 두고 커밋하지 않는다.

- [ ] **Step 6: Commit**

```bash
/usr/bin/git add server/je_server/topics.py server/tests/test_topics.py
/usr/bin/git commit -F - <<'EOF'
feat(server): add three twist scenes to the usa list
...본문: 무엇을, 왜(스펙 4), 시험 결과, 기록 대조 개수...
Refs: docs/superpowers/specs/2026-12-20-scene-twist-design.md
EOF
```

### Task 2: 대본 지시문에 꼬임 규칙

**Files:**
- Modify: `server/je_server/prompts.py` (`SCRIPT_SYSTEM`의 Rules)
- Test: `server/tests/test_claude.py` (지시문 시험 곁)

**Interfaces:**
- Consumes: 없음. `Claude.make_script`와 `script_problems`는 그대로.

- [ ] **Step 1: 실패하는 시험**

```python
def test_script_prompt_puts_one_problem_in_errands_only():
    # spec scene-twist 1, 2: one small problem in errand scenes, none in greetings and small talk or when the
    # situation asks for none; made from the moment, never a made-up fact about a real place
    from je_server import prompts

    s = prompts.SCRIPT_SYSTEM
    assert "one small problem" in s and "errand" in s
    assert "small talk" in s and "문제 없이" in s
    assert "interview" in s  # not an errand
    assert "never a fact about a real place" in s
```

- [ ] **Step 2: 실패 확인** — Run: `cd server && uv run pytest tests/test_claude.py -k problem -q` / Expected: FAIL.

- [ ] **Step 3: `SCRIPT_SYSTEM`에 규칙을 더한다**

스펙 1, 2를 영어 규칙 몇 줄로 쓴다. 들어갈 뜻: 볼일의 정의(서비스나 도움을 받아 일을 보는 장면, 돕는 쪽 포함; interview, meeting, presentation, 아는 사람과의 대화는 아님); 볼일이면 one small problem, 상황이 문제를 말하면 그것을, 아니면 그 자리에서 생기는 일 하나(자리·시간이 참, 다 나감, 주문이 잘못 나옴, 방이 아직, 카드가 안 됨); never a fact about a real place(공사, 노선, 쉬는 날, 영업시간, 값); 누가 꺼내는지는 상황에 맞게(잘못 나온 주문은 the learner); 내 대사 3번의 흐름(첫째 하려는 일, 둘째 문제를 푸는 정중한 부탁이나 물음, 셋째 대안을 받아들이며 마무리); 다투지 않고 대화 안에서 풀림; 돕는 쪽의 풀이도 사실 규칙을 따르고 사실이 들지 않는 풀이를 먼저; greetings and small talk에는 없음; 상황이 「문제 없이」나 그렇게 평범하게 하자고 하면 없음. 끝말이 든 한국어 예는 넣지 않는다. 지금 규칙(번갈아, 3번, 12낱말, 사실) 줄은 지우지 않는다.

- [ ] **Step 4: 통과 확인** — Run: `cd server && uv run pytest -q` / Expected: 모두 PASS.

- [ ] **Step 5: Commit** — `feat(server): put one small problem in errand roleplay scripts`

### Task 3: 제이크 추천에 꼬임

**Files:**
- Modify: `server/je_server/prompts.py` (`RECOMMEND_SYSTEM`), `server/je_server/topics.py` (`usa`, `other`의 `example_ko`)
- Test: `server/tests/test_claude.py`, `server/tests/test_topics.py`

**Interfaces:**
- Consumes: `claude.strip_endings(text: str) -> str | None`(그대로), `JAKE_ENDINGS`.

- [ ] **Step 1: 실패하는 시험**

`test_topics.py`:

```python
def test_errand_topic_examples_carry_a_problem():
    # spec scene-twist 3: the example pulls Jake toward its kind; the Korea one stays a greeting
    assert get("usa").example_ko == "뉴욕 지하철역에서 카드가 개찰구에서 찍히지 않아 역무원에게 묻는 상황"
    assert get("other").example_ko == "외국 회사에 전화해서 주문한 물건이 아직 오지 않았다고 말하는 상황"
```

`test_claude.py`:

```python
def test_recommend_prompt_names_the_problem_of_an_errand():
    from je_server import prompts

    s = prompts.RECOMMEND_SYSTEM
    assert "one small problem" in s and "small talk" in s and "never a fact about a real place" in s


def test_ending_swap_keeps_a_twist_with_two_situation_words():
    # a twist may put 상황 inside the situation; only the tail after the last one is the ending
    text = "식당에 갔는데 원하는 시간이 꽉 찬 상황에서 다른 시간을 묻는 상황을 추천해요."
    assert strip_endings(text) == "식당에 갔는데 원하는 시간이 꽉 찬 상황에서 다른 시간을 묻는 상황"
```

(`strip_endings`의 실제 반환 모양을 먼저 지금 시험에서 확인하고 기대값을 맞춘다. 이 시험은 지금 코드로도 통과할 수 있다. 통과하면 지키는 시험으로 둔다.)

- [ ] **Step 2: 실패 확인** — Run: `cd server && uv run pytest tests/test_topics.py tests/test_claude.py -k "problem or twist or examples" -q` / Expected: 앞의 둘 FAIL.

- [ ] **Step 3: 구현**

`example_ko` 둘을 위 글로 바꾼다(주석에 스펙 3과 까닭). `RECOMMEND_SYSTEM`에 영어 몇 줄: 볼일 상황을 고르면 one small problem을 상황 구 안에 밝힌다, 그 자리에서 생기는 일로만(never a fact about a real place), 인사와 small talk는 문제 없이, 문제를 밝혀도 상황은 「상황」 앞에서 끝나는 짧은 한 구. 장면 예와 끝말은 넣지 않는다(Global Constraints). 「한국에서 영어 쓰기」의 섞임을 줄이지 않게, small talk를 덜 고르라는 말로 읽히지 않게 쓴다.

- [ ] **Step 4: 통과 확인** — Run: `cd server && uv run pytest -q` / Expected: 모두 PASS(`test_examples_end_at_the_situation_without_an_ending`, `test_korea_topic_example_is_a_greeting` 포함).

- [ ] **Step 5: Commit** — `feat(server): have Jake name one small problem in errand suggestions`

### Task 4: 실제 모델로 확인

**Files:**
- Create: `server/scripts/check_scene_twist.py`
- Test: `server/tests/test_check_scene_twist.py`

**Interfaces:**
- Consumes: `check_jake_recommend.py`의 `Counting`, `QUICKS`, `RECENT`, 비용 출력(로드 방식은 `check_topic_scenes.py`처럼 `importlib`); `Claude.recommend`, `Claude.make_script`, `claude.pick_ending`; 서버 설정의 모델(`WRITERS[s.claude_writer]`, `cj.QUICKS[s.claude_recommend]`).
- Produces: `TYPED: tuple[tuple[str, str, str], ...]` — (주제 id, 지어낸 상황, 기대: `"twist"` | `"none"`). `flag_place_fact(text: str) -> bool` — 공사, 노선이 끊김, 쉬는 날, 영업시간, 값 같은 낱말(한국어·영어)을 가리키는 표시. 판정이 아니라 사람이 먼저 읽을 곳.

- [ ] **Step 1: 실패하는 시험**

```python
def test_typed_mixes_every_kind():
    kinds = {k for _, _, k in cs.TYPED}
    assert kinds == {"twist", "none"}
    texts = " ".join(t for _, t, _ in cs.TYPED)
    assert "문제 없이" in texts and "면접" in texts and "인사" in texts

def test_place_fact_flag():
    assert cs.flag_place_fact("Line 2 is closed for construction today.")
    assert cs.flag_place_fact("그 가게는 오늘 쉬는 날이에요")
    assert not cs.flag_place_fact("Sorry, seven is fully booked.")
```

(`cs`는 `test_check_topic_scenes.py`처럼 스크립트를 불러온 모듈.)

- [ ] **Step 2: 실패 확인 → Step 3: 스크립트 작성**

`--presses N`(주제마다 추천 수, 기본 7), `--scripts`(TYPED와 각 주제 첫 추천 둘의 대본), `--topics`. 주제 셋마다 `pick_ending`으로 끝말을 골라 `recommend`를 이어 부르고(앞 추천을 거절 목록에 더함, 최근 상황은 `cj.RECENT`), 추천 문장, 대본(틀, 줄마다 말하는 사람과 글), 꼬임 기대, `flag_place_fact` 표시, `make_script`가 첫 번째 검사에 걸렸는지(Counting의 부름 수로)와 실패(`ClaudeUnavailable`)를 출력한다. 끝에 부름 수, 토큰, 비용. 독스트링에 비용 어림과 실행 명령(`uv run python scripts/check_scene_twist.py --presses 7 --scripts`). TYPED는 지어낸 것: 손님 볼일 둘(문제 없음), 돕는 볼일 하나(한국), 인사 하나, 면접 하나, 「문제 없이」를 쓴 볼일 하나.

- [ ] **Step 4: 통과 확인** — Run: `cd server && uv run pytest tests/test_check_scene_twist.py tests/test_check_topic_scenes.py -q` / Expected: PASS.

- [ ] **Step 5: 한 번 재고 어림** — `--presses 1`로 한 번 돌려 비용을 본다. 전체(`--presses 7 --scripts`) 어림이 1달러를 넘으면 멈추고 main 세션에 묻는다.

- [ ] **Step 6: 전체 돌리고 스펙 5의 통과 기준으로 읽는다**

못 넘으면 Task 2, 3의 지시문을 고쳐 다시 돌린다(두 바퀴까지, 고칠 때마다 `uv run pytest -q`). 결과(돌린 수, 기준마다 몇 번, 다시 쓴 수, 실패 수, 쓴 돈, 고친 지시문)를 scratchpad 파일에 적어 Task 5로 넘긴다. 모델 출력은 지어낸 입력에서 나온 것이라 devlog에 예로 한두 줄 옮겨도 된다.

- [ ] **Step 7: Commit** — `test(server): add a real-model check for roleplay twists` (지시문을 고쳤으면 그 커밋은 `fix(server): ...`로 따로)

### Task 5: 서버 시험, PRD, devlog, PR

**Files:**
- Modify: `docs/PRD.md` (맨 위 「고침」 줄, 「상황 정하기」), `docs/superpowers/specs/2026-11-07-situation-topics-design.md`와 `2026-11-08-fixed-list-scripts-design.md` 머리에 한 줄씩(「넓힘(2026-12-20): … 지금은 scene-twist 스펙」)
- Create: `docs/devlog/2026-12-20-scene-twist.md` (양식 `docs/devlog/README.md`)

- [ ] **Step 1: 옆 서버로 API 시험** — `docs/guide/DEVENV_맥서버_저절로_띄우기_20261107.md` 「카드가 서버를 시험할 때」대로, 앱 데이터 폴더 복사본으로 이 worktree의 서버를 `JE_PORT=8792`, `JE_HOST=127.0.0.1`에 띄운다. `/home`에 새 목록 셋이 나오는지, `POST /roleplays`로 `u-cafe-wrong-drink`를 골라 대본이 Claude 없이 바로 오고 첫 줄이 라이언인지, `POST /recommend`(주제 `usa`) 한 번이 꼬임을 밝히는지 본다. 끝나면 포트로 서버를 끄고 복사본 폴더를 지운다(경로는 `"${VAR:?}"` 꼴).
- [ ] **Step 2: 폰 화면** — 화면 코드는 바뀌지 않았다. 새 목록 카드를 폰에서 보려면 폰이 이 서버를 봐야 하므로, 폰이나 에뮬레이터로 볼지는 main 세션에 묻는다(폰은 사용자가 쓰고 있을 수 있다). 볼 수 없으면 PR `## 한계`에 「머지 뒤 서버를 다시 띄우고 확인」으로 적는다.
- [ ] **Step 3: PRD와 앞선 스펙 머리 줄** — 스펙 7대로. 사용자의 취향 발언은 옮기지 않는다.
- [ ] **Step 4: devlog** — 한 일, 흐름(AI 추천 넷과 사용자 「ㅇㅋ」, 설계 승인), 바로잡은 것, 검증(시험 수, Task 1의 기록 대조 개수, Task 4 결과와 비용, API 시험), 다음(미룬 것 둘).
- [ ] **Step 5: 커밋, push 전 다시 읽기** — `docs(prd): ...`, `docs(devlog): ...`. push 전에 `/usr/bin/git log -p origin/main..HEAD`로 옮긴 사용자의 말과 다른 앱 이야기가 없는지 다시 읽는다(서브에이전트에 맡겨 결과만 받는다).
- [ ] **Step 6: PR** — `gh pr create`, 제목 `feat(server): add one small problem to errand roleplay scenes`, 본문은 `AGENTS.md` 「PR과 머지」의 절(요약, 배경, 한계, 테스트 체크리스트, 위험, 되돌리는 법, 문서). 되돌리는 법: 머지 뒤 맥 서버를 다시 띄운다(launchd), 앱 빌드 없음, 새 목록 줄로 만든 기록은 되돌려도 「지난 상황」에 남는다.
- [ ] **Step 7: pr-review, Actions, 머지 준비 됨** — pr-review 스킬로 리뷰하고 확인된 문제를 고쳐 push, Actions 통과 확인, devlog에 리뷰 결과 더해 커밋, main 세션에 「머지 준비 됨」.
