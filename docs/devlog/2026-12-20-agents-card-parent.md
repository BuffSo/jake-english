# 2026-12-20 오르카 카드를 main 밑에 띄우기

- PR: #93
- 문서: PRD 기능과 상관없는 작업 방식 변경이라 PRD, 스펙, 계획, ADR은 없다. 규칙은 `AGENTS.md` 「세션과 worktree」에 있다.

## 한 일

- `AGENTS.md` 「세션과 worktree」의 카드 띄우기 명령을 `--no-parent`에서 `--parent-worktree path:<main 폴더>`로 바꿨다.
- 이미 main과 나란히 뜬 카드를 `orca worktree set`으로 main 밑에 옮기는 줄을 더했다.
- 절의 첫 문단을 「main 밑에」에서 「main 줄에」로 고쳤다. 카드가 main 밑에 뜨는 것이 이제는 바라는 모습이라, 옛 말이 그것을 문제로 읽히게 했다.

## 흐름

| 정할 것 | AI 추천 | 사용자 판단 | 결과 |
|---|---|---|---|
| 카드를 main 밑에 띄울지 | main 세션이 `--parent-worktree`로 바꾸자고 했다 | 사용자가 정했다(2026-12-20) | 명령을 바꾸고 옮기는 명령을 더했다 |
| 2026-11-05에 세션을 나눈 까닭이 아직 맞는지 | 맞다. 카드는 제 worktree 줄에서 돌고, 부모 지정은 그 줄을 main 밑에 붙일 뿐이다 | 묻지 않음(AI 판단) | 까닭은 두고 첫 문단의 말만 고쳤다 |
| `CLAUDE.md` 「worktree」도 고칠지 | 고칠 문장이 없다. 그 절은 `AGENTS.md`를 가리키기만 한다 | 묻지 않음(AI 판단) | 고치지 않았다 |

## 바로잡은 것

- 2026-11-05 규칙은 세션을 나누는 까닭만 적고, 명령의 `--no-parent`는 이유 없이 들어갔다. 카드가 목록 어디에 뜨는지는 규칙이 다루지 않았고, 사용자가 오르카 목록에서 카드를 찾다가 짚었다. 명령 아래에 부모 지정이 무엇을 하는지와 `--no-parent`로 띄우면 생기는 일을 함께 적었다.

## 검증

- `orca worktree list --json`: 이 카드는 `--parent-worktree`로 띄워졌고(capture source `explicit-cli-flag`) 부모가 main이다.
- `orca worktree set --worktree path:<이 카드> --parent-worktree path:<main 폴더> --json`: `ok: true`.
- `wc -l AGENTS.md`: 198줄.
- 커밋 전 공개 금지 검사를 거쳤다. push 전에 `git log -p origin/main..HEAD`를 다시 읽었다.
- 문서만 바꾼 PR이라 pr-review는 건너뛴다(스킬의 고정 동작).

## 다음

- 없음.
