# TODO: 라이언이 묻고 인사하는 말을 모두 영어로

> 작성: 2026-12-22
> 상태: **완료** (2026-12-22, PR #102)

## 왜

첫 화면의 인사와 질문은 영어로 바꿨는데(PR #99, #101), 바로 다음 화면에서 라이언이 「어떤 주제로 연습해 볼까요?」라고 한국어로 묻는다. 갑자기 언어가 바뀌어 어색하다(사용자).

## 정한 것 (2026-12-22 사용자)

- 기준: **라이언이 묻고 인사하는 말은 영어, 고쳐 주는 설명과 문제 안내는 한국어.**
- 아래 여덟 문장을 바꾼다. 목소리와 글만 바꾸고 말하는 영상은 만들지 않는다(영상은 첫 화면 넷뿐이다).

| 이름(`server/je_server/phrases.py`) | 지금 | 영어 |
|---|---|---|
| `ask_topic` | 어떤 주제로 연습해 볼까요? | What topic do you want to practice? |
| `ask_how` | 어떻게 상황을 정할까요? | How do you want to choose a situation? |
| `ask_pick` | 해 보고 싶은 상황을 골라 주세요. | Pick a situation you want to try. |
| `ask_describe` | 어떤 상황인지 말하거나 써 주세요. | Tell me about the situation. You can speak or type. |
| `ask_recommend` | 제이크에게 상황을 하나 추천받아 볼까요? | Do you want Jake to suggest one? |
| `closing_retry` | 대화 끝! 수고했어요. 고칠 것이 남았던 대사를 다시 해 볼까요? | We're done! Nice work. Do you want to try the tricky lines again? |
| `closing_clean` | 대화 끝! 수고했어요. 오늘 정말 잘했어요. | We're done! Nice work. You did really well today. |
| `closing_plain` | 대화 끝! 수고했어요. | We're done! See you next time. |

- 한국어로 두는 것: 발음 평가, 고쳐 주는 설명, 「잘 안 들렸어요」, 「녹음이 너무 길어요」, 「대사를 그대로 따라 말해 볼까요?」, 자유 대화 끝의 「고칠 곳을 찾지 못했어요」, 연결 안내, 버튼과 메뉴 글, 소희와 제이크의 말.

## 볼 것

- `ask_situation`은 주제 고르기가 생기기 전의 앱만 쓴다. 바꿀지 지울지 카드가 정한다. (지웠다)
- 스펙 `docs/superpowers/specs/2026-12-22-home-greeting-english-design.md`는 「상황 정하기의 라이언 질문」을 한국어로 둔다고 적었다. PRD 「목소리와 역할」의 라이언 줄도 함께 고친다.
- 앱 쪽에 같은 한국어 문장이 박혀 있는지, 글이 길어져 작은 화면에서 넘치지 않는지 본다.
