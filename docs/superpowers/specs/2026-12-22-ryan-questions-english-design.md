# 라이언이 묻고 인사하는 말을 모두 영어로 (짧은 설계)

> PRD 「목소리와 역할」의 라이언 줄, 「상황 정하기」, 대화 끝 화면
> 앞선 스펙: `docs/superpowers/specs/2026-12-22-home-greeting-english-design.md`(첫 화면만 영어)
> 작성: 2026-12-22, 할 일: `docs/todo/20261222_11_todo_ryan_questions_english.md`

## 왜

첫 화면의 인사와 질문은 영어인데, 바로 다음 화면에서 라이언이 한국어로 묻는다. 갑자기 언어가 바뀌어 어색하다(사용자).

## 정한 것 (2026-12-22 사용자)

기준: **라이언이 묻고 인사하는 말은 영어, 고쳐 주는 설명과 문제 안내는 한국어.** 여덟 문장을 바꾼다.

| 이름 | 어디서 | 영어 |
|---|---|---|
| `ask_topic` | 주제 고르기 | What topic do you want to practice? |
| `ask_how` | 정하는 방법 고르기 | How do you want to choose a situation? |
| `ask_pick` | 상황 목록 | Pick a situation you want to try. |
| `ask_describe` | 직접 말하거나 쓰기 | Tell me about the situation. You can speak or type. |
| `ask_recommend` | 「모르겠어」라고 했을 때 | Do you want Jake to suggest one? |
| `closing_retry` | 대화 끝, 고칠 것이 남음 | We're done! Nice work. Do you want to try the tricky lines again? |
| `closing_clean` | 대화 끝, 고칠 것 없음 | We're done! Nice work. You did really well today. |
| `closing_plain` | 대화 끝, 한 줄도 말하지 않음 | We're done! See you next time. |

화면 글도 영어만 보인다. 한국어 뜻은 달지 않는다(첫 화면과 같다).

한국어로 두는 것: 발음 평가, 고쳐 주는 설명, 「잘 안 들렸어요」, 「녹음이 너무 길어요」, 「대사를 그대로 따라 말해 볼까요?」, 자유 대화 끝의 「고칠 곳을 찾지 못했어요」, 연결 안내, 버튼과 메뉴 글, 소희와 제이크의 말.

## 하지 않을 것

- 말하는 영상은 만들지 않는다. 화면 배치는 바꾸지 않는다.

## 검토한 길

- **(고름) 서버의 영어 문장 묶음 하나로 모은다(AI 판단).** 첫 화면의 `HOME_PHRASES`를 `ENGLISH_PHRASES`로 바꿔, 라이언이 이름으로 찾아 말하는 영어 문장(`ask_again`과 이 여덟)을 모두 둔다. 기준이 하나라 묶음도 하나다. 이름과 응답 모양이 그대로라 옛 앱에도 영어 말이 나온다.
- 화면마다 묶음을 하나씩 둔다: 언어를 고르는 곳이 묶음 수만큼 늘어난다.
- 앱에 영어 문장을 넣는다: 소리는 서버가 만들어 글과 소리가 두 곳으로 갈린다.

## 설계

- `Engine.said`는 이름이 `ENGLISH_PHRASES`에 있으면 라이언 영어 목소리, 아니면 한국어 목소리 열쇠를 준다. 서버가 켜질 때 미리 만들고 되들어 확인하는 목록(`fixed_sounds`)과 대화를 지울 때 남기는 목록은 같은 묶음을 따른다.
- **`ask_situation`은 지운다(AI 판단).** 주제 고르기가 생기기 전(2026-11-07)의 앱만 썼고, 지금 앱은 이 이름을 읽지 않는다. 그 뒤로 앱을 여러 번 새로 깔아 그 앱이 남은 폰이 없다. 서버의 문장과 `/home`의 이름, 앱의 타입에서 뺀다.
- **영어로 「I don't know」라고 해도 제이크 추천을 묻는다(2026-12-22 브랜치 리뷰 뒤 더함, AI 판단).** 전에는 「모르겠어」와 「추천」만 알아들었다. 라이언이 영어로 물으면 영어로 답하기 쉬운데, 그 말을 상황으로 보고 Claude로 대본을 만들었다. 모른다는 말, 추천해 달라는 말이 문장 전체일 때만 알아듣는다. 「I don't know the way to the station」은 상황이다. 이 부분만 앱 업데이트가 필요하다.
- 머지하고 처음 다시 띄울 때 새 소리 여덟을 만드는 동안 앱이 붙지 못하고 「다시 시도」가 보인다.

## 시험

- 서버 단위 시험: 여덟 문장의 글, 한글이 없는 것, 라이언 영어 목소리 열쇠, 미리 만드는 목록, `/home`의 이름.
- 앱 단위 시험: 「I don't know.」, 「Can you recommend one?」은 추천을 묻고, 그 낱말이 든 상황 설명은 그대로 쓴다.
- 시험 서버(8792, 데이터 사본)가 만든 소리 여덟을 받아써 글과 견준다.
- 에뮬레이터(폭 360dp)에서 상황 정하기의 다섯 단계와 대화 끝 화면을 보고, 글이 넘치거나 버튼이 화면 밖으로 밀리지 않는지 본다.
