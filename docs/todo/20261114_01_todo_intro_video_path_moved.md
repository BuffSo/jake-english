# TODO: 소개 영상 파일이 강의 영상 저장소 안에서 옮겨진 것 반영

> 작성: 2026-11-14 (강의 영상 세션이 남김. 이 저장소의 커밋과 수정은 jake-english 세션이 한다)
> 상태: **완료** (2026-11-23. main 세션이 비공개 메모의 영상 파일 경로를 새 위치로 고쳤다. git에서 뺀 파일이라 커밋에 든 것은 이 상태 줄뿐이다)

## 무엇이 바뀌었나

- 2026-11-14 강의 영상 저장소의 폴더 이름이 바뀌었다. 새 이름은 금지어 목록에 든 낱말이라 여기 쓰지 않는다.
- 같은 날 그 저장소에서 강의가 아닌 영상을 `lectures/`에서 `videos/`로 옮겼다. 소개 영상은 `lectures/jake-english-intro/`에서 `videos/jake-english-intro/`로 갔다. 안의 파일 이름은 그대로다.
- 새 위치는 비공개 메모에 적었다.

## 할 일

- `docs/private/youtube-intro-video.md` 14행 「올린 파일」이 옛 저장소 이름과 `lectures/jake-english-intro/`를 가리킨다. 새 이름과 `videos/jake-english-intro/`로 고친다. git에서 뺀 파일이라 커밋에는 들지 않는다.
- 다른 곳에 옛 경로가 더 있는지 찾는다: `grep -rn 'lectures/jake-english-intro' . --exclude-dir=.git --exclude-dir=node_modules`. 2026-11-14 기준으로는 위 한 곳뿐이다.
