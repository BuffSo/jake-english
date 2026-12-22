# TODO: 첫 화면 라이언을 말하는 영상으로

> 작성: 2026-12-22
> 상태: **완료** (2026-12-22, 스펙 `docs/superpowers/specs/2026-12-22-home-ryan-video-design.md`, ADR-0018. 아래 「나중에」는 아직 하지 않았다)

## 정한 것 (2026-12-22 사용자)

- 첫 화면에서 라이언이 인사하고 물을 때, 멈춘 그림 대신 입 모양이 소리에 맞춰 움직이는 영상을 보인다.
- 방식은 미리 만든 말하는 영상이다. 인사와 질문은 고정 문장이라 문장마다 영상을 한 번 만들어 두고 소리와 함께 튼다. 입 그림 몇 장을 소리 시각에 맞춰 바꾸는 방식은 버렸다. 영상은 턱, 볼, 눈 깜빡임까지 움직여 더 자연스럽다.
- 말할 때마다 바로 영상을 만드는 방식은 하지 않는다(맥에서 무겁고 느리다).
- 배경은 카페, 비율은 세로 4:5다. 앱의 멈춘 그림도 같은 배경으로 바꾼다.
- 영상은 저장소 밖, 맥 서버의 데이터 폴더에 둔다. 라이언 밑의 글은 질문 한 줄만 보인다.

## 나중에: 섀도잉 한마디를 영상과 함께 다시 넣기

- 따로 만든 영상을 이어 틀면 이음새에서 고개나 입이 튈 수 있다(사용자). 그래서 넣을 때는 그날 처음 켤 때의 영상을 「인사 + 질문 + 한마디」 한 번에 이어 말하는 것으로 만든다. 한마디가 다섯이면 그 영상이 다섯 개이고, 같은 날 다시 켤 때의 「인사 + 질문」 영상 하나가 따로 있다. 지금은 인사 묶음이 셋이라, 다시 넣을 때 개수를 새로 셈한다.
- 한마디는 영어로 한다(사용자, 2026-12-22: 인사는 영어인데 한마디만 한국어면 어색하다).
- 2026-12-22 home-tip-english 카드가 낸 영어 후보(추천 A, 아직 정하지 않음). 원문은 `server/je_server/phrases.py`의 지난 `TIPS`(git 기록).
  1. 섀도잉은 소리 내서 여러 번 해야 입에 붙어요. → Shadowing works when you say it out loud, many times.
  2. 섀도잉을 하면 듣기도 늘어요. 내가 낼 수 있는 소리는 귀에도 잘 들리거든요. → Shadowing helps your listening, too. Sounds you can say are easier to hear.
  3. 섀도잉은 따라 한 내 소리를 다시 들어 볼 때 더 늘어요. → Shadowing helps more when you listen to your own voice again.
  4. 같은 문장을 섀도잉으로 여러 번 말하다 보면, 실제로 말할 때 자신감이 붙어요. → Shadowing the same sentence many times makes you more confident when you really speak.
  5. 섀도잉하기 전에, 어디를 세게 읽고 어디를 이어 읽는지 잘 들어 보세요. → Before shadowing, listen closely. Which words are strong, and which words run together?
