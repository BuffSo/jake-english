# TODO: 자유 대화의 첫 질문을 「무슨 이야기 하고 싶어?」로 바꾸기

> 작성: 2026-12-01
> 상태: **완료** (2026-12-01, talk-polish 카드, PR #89)

## 왜 하나

자유 대화는 라이언이 정해 둔 질문 열 개(`server/je_server/phrases.py` `TALK_OPENERS`) 가운데 하나로 시작한다. 2026-12-01 사용자가 자유 대화를 시작했을 때 라이언이 화요일인데 「Do you have any plans for this weekend?」로 물었다. 사용자는 바로 다른 이야기를 하고 싶다고 했다(그날의 맥 기록 0~1번 줄).

사용자가 정했다: 자유 대화이니, 첫 질문은 상대에게 어떤 주제로 이야기하고 싶은지 묻는 것이 낫다.

## 할 일

1. 첫 질문을 무슨 이야기를 하고 싶은지 묻는 말로 바꾼다(예: 「What would you like to talk about today?」). 한 문장으로 고정할지, 같은 뜻의 말 몇 개를 돌려 쓸지 정한다.
2. 사용자가 주제를 고르지 못하거나 한국어로 답할 때 라이언이 어떻게 이을지 정한다(예: 고를 만한 주제 두세 개를 짧게 내놓기).
3. 첫 질문은 서버가 켜질 때 소리를 미리 만든다(`server/je_server/engine.py`의 `TALK_OPENERS` 줄). 바꾼 문장도 미리 만들어지는지 확인한다.
4. 폰에서 자유 대화를 시작해 첫 질문과 그다음 한두 차례를 들어 본다.

## 볼 것

- 서버 `server/je_server/phrases.py` `TALK_OPENERS`, `server/je_server/talk.py`, 라이언 지시(`server/je_server/prompts.py`의 자유 대화 부분)
- 스펙 `docs/superpowers/specs/2026-11-08-free-talk-design.md`
