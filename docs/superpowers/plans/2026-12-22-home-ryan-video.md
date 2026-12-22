# 첫 화면 라이언을 말하는 영상으로 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 첫 화면에서 라이언이 인사하고 물을 때 미리 만든 말하는 영상을 틀고, 틀 수 없으면 멈춘 그림과 지금 소리로 돌아간다.

**Architecture:** 서버는 문장과 영상 이름을 한 표에 두고 `/home`에 이번 묶음의 영상 주소를 함께 준다. 앱은 영상의 흐름(기다림, 말함, 멈춤)을 화면과 떨어진 순수한 상태 기계 `createRyanClip`에 두고, `RyanClip` 화면 조각이 `expo-video`와 잇는다. `HomeScreen`은 영상이 있으면 소리 대기열에 아무것도 넣지 않는다.

**Tech Stack:** Python(FastAPI, pytest), Expo SDK 58, React Native, `expo-video` ~58.0.14, jest

**Spec:** `docs/superpowers/specs/2026-12-22-home-ryan-video-design.md`, 결정 기록 `docs/adr/0018-ryan-video-from-mac-server.md`

사용자가 스펙의 「정한 것」 다섯을 승인했다. 다시 묻지 않는다. 실행 방법은 executing-plans(한 세션에서 차례로)를 추천한다. 작업끼리 이름과 형을 이어 쓰고 양이 작다.

## Global Constraints

- 저장소에 mp4를 넣지 않는다. 자동 검사의 예외를 늘리지 않는다. 시험에서 쓰는 영상은 임시 폴더에 지어낸 바이트로 만든다.
- 영상 이름: `open-1.mp4`, `open-2.mp4`, `open-3.mp4`, `again.mp4`. 멈춘 그림: `ryan-still.png`(512×640).
- 기다리는 한계 3000ms, 말하는 한계 15000ms.
- `expo-video`는 `cd app && npx expo install expo-video`로 넣는다(SDK 58에 맞는 ~58.0.x). 다른 패키지는 더하지 않는다.
- `images.front`, `lines`의 모양은 바꾸지 않는다(옛 앱).
- 영상 소리와 m4a가 겹치지 않는다. m4a는 영상을 멈춘 뒤에만 넣는다.
- 공개 파일에 비용 금액, 홈 폴더 경로, 내부 주소, 사용자의 취향 발언, 다른 앱 이야기를 쓰지 않는다. AI 서명을 넣지 않는다.
- 시험 서버는 데이터 사본으로 8792. 8787과 8790은 쓰지 않는다.

## Review Focus

- 카드를 누른 뒤 영상이 늦게 준비됨: 다음 화면에서 라이언이 말하지 않아야 한다(Task 2 「leave」 시험).
- 3초가 지나 m4a를 튼 뒤 영상이 늦게 준비됨: 두 소리가 겹치지 않아야 한다(Task 2 「late first frame」 시험).
- 영상 넷 중 일부만 있음: 있는 묶음은 영상, 없는 묶음은 지금 소리(Task 1, Task 2의 `homeVideo` 시험).
- 앱을 뒤로 보냈다가 돌아옴: 멈춘 그림이고, 영상도 m4a도 저절로 나오지 않는다(Task 2 「leave」 시험, Task 6).
- 서버가 묶음의 영상 이름까지 라이언 목소리로 만들려 함: `fixed_sounds`가 묶음의 모든 칸을 문장으로 여긴다(Task 1 시험).

## expo-video에서 확인한 것 (58.0.14의 문서와 소스, 다시 조사하지 않아도 된다)

- **만들기와 치우기:** `useVideoPlayer(source, setup)`은 화면 조각이 사라질 때 플레이어를 스스로 놓고(`release`), 그때 소리도 멈춘다. 놓은 뒤에 `pause()`를 부르면 오류가 날 수 있다. 훅의 치우기가 먼저 돌므로, 우리 치우기 코드에서는 타이머만 지우고 플레이어를 부르지 않는다.
- **준비됨 신호:** `VideoView`의 `onFirstFrameRender`. 첫 장면이 실제로 그려진 때다. 주소가 바뀌면 다시 올 수 있다. 플레이어의 `statusChange`는 `idle`, `loading`, `readyToPlay`, `error`를 주는데, `readyToPlay`는 그려지기 전이라 전환에 쓰지 않는다.
- **끝과 오류:** 끝은 `playToEnd`, 오류는 `statusChange`의 `status === "error"`. 듣기는 `expo`의 `useEventListener(player, 이름, cb)`.
- **보이는 면:** 안드로이드 기본은 `surfaceView`이고 투명도와 둥근 모서리가 먹지 않을 수 있다. `surfaceType="textureView"`를 쓴다. 띄운 뒤 바꾸지 않는다. `useExoShutter`는 기본(false)이라 첫 장면 전에 검은 막이 없다.
- **조작 버튼:** 기본이 켜짐이다. `nativeControls={false}`, `fullscreenOptions={{ enable: false }}`, `allowsPictureInPicture={false}`.
- **머리글(토큰):** `source`의 `{ uri, headers }`. 구간 요청에도 붙는다.
- **캐시:** `source`의 `useCaching: true`(기본 false). 주소와 토큰이 같으면 앱을 껐다 켜도 다시 쓴다. 서버가 `Cache-Control`을 줄 필요는 없다. `Vary: *`를 주면 캐시하지 않는다. 처음 한 번은 200이나 206이어야 한다. 기본 크기는 1GB이고 오래된 것부터 지운다.
- **뒤로 보낼 때:** 앱이 뒤로 가면 스스로 멈춘다(`staysActiveInBackground` 기본 false). 화면 속 화면과 전체 화면이 아니면 돌아와서 저절로 다시 틀지 않는다. 그래도 상태를 멈춤으로 바꾸려면 `AppState`를 직접 들어야 한다.
- **다른 소리:** `audioMixingMode` 기본 `auto`는 튼 동안 오디오 포커스를 얻어 다른 앱의 음악을 멈춘다. `mixWithOthers`는 포커스를 얻지 않는다. 지금 앱의 `expo-audio`도 기본 `mixWithOthers`라 포커스를 얻지 않으니 `mixWithOthers`로 맞춘다.
- **녹음에 주는 영향:** 포커스만 다룬다. `expo-audio`의 `setAudioModeAsync`(녹음 허용, 무음 모드 재생)를 읽거나 바꾸는 코드는 보지 못했다. 실제로 영상 뒤에 녹음이 되는지는 Task 6에서 본다.
- **설정 플러그인:** 백그라운드 재생과 화면 속 화면을 쓰지 않으면 필요 없다. `expo install`이 `app.json`의 `plugins`에 저절로 넣으면 옵션 없이 두어도 된다. 라이브러리의 매니페스트가 더하는 권한은 인터넷뿐이다.
- **`play()`와 `pause()`:** 부르면 안드로이드 주 스레드에 넘겨 곧 실행된다. 누른 직후 몇 ms 소리가 남을 수 있으나 순서는 지켜진다.

## 파일

| 파일 | 맡는 일 |
|---|---|
| `server/je_server/phrases.py` | 묶음의 인사, 질문, 영상 이름 |
| `server/je_server/engine.py` | 이번 묶음 고르기 |
| `server/je_server/app.py` | `/home`의 `images.still`, `videos`, `GET /videos/{name}` |
| `server/assets/ryan-still.png` | 멈춘 그림 |
| `contract/home-video.json` | 서버와 앱이 함께 시험하는 본보기 |
| `app/src/flow/homeLines.ts` | 말할 줄, 보일 줄, 틀 영상, 낭독기 글 |
| `app/src/flow/ryanClip.ts` (새로) | 영상의 상태 기계. RN을 부르지 않는다 |
| `app/src/ui/RyanClip.tsx` (새로) | 멈춘 그림과 `VideoView`를 겹쳐 그리고 상태 기계와 잇는다 |
| `app/src/screens/HomeScreen.tsx` | 영상이 있으면 영상, 없으면 지금 소리 |

---

### Task 1: 서버가 영상과 멈춘 그림을 내준다

**Files:**
- Modify: `server/je_server/phrases.py`, `server/je_server/engine.py`(`home_opening`, `fixed_sounds`), `server/je_server/app.py`(`ASSETS`, `/home`, 새 길)
- Create: `server/assets/ryan-still.png`(받은 파일을 복사. 넣기 전에 PNG에 그림 말고 다른 정보 덩어리가 없는지 본다: `docs/guide/ASSET_제미나이로_얼굴_그림_만들기_20261106.md` 「앱 그림 바꾸기」), `contract/home-video.json`
- Test: `server/tests/test_phrases.py`, `test_engine.py`, `test_api.py`, `test_assets.py`, `test_contract.py`

**Interfaces:**
- Produces:
  - `class Opening(NamedTuple): greeting: str; question: str; video: str`, `HOME_OPENINGS: tuple[Opening, ...]`, `ASK_AGAIN_VIDEO = "again.mp4"`, `HOME_VIDEOS: frozenset[str]`(네 이름)
  - `Engine.home_opening() -> tuple[Said, Said, str]`(셋째가 영상 이름)
  - `/home`: `images.still?: str`, `videos: {"opening"?: str, "again"?: str}`, 주소 꼴 `/videos/open-1.mp4?v=<mtime_ns>`
  - `GET /videos/{name}` → `video/mp4`

- [ ] **Step 1: 실패하는 시험 쓰기**
  - `test_phrases.py`: 표가 정확히 `(("Hi, I'm Ryan. Good to see you again.", "What do you want to practice today?", "open-1.mp4"), ("Hi, it's Ryan. I'm glad you're here.", "What do you want to start with?", "open-2.mp4"), ("Hey, Ryan here. I'm ready when you are.", "What would you like to do first?", "open-3.mp4"))`. `HOME_VIDEOS`는 네 이름. 묶음을 둘로 풀던 곳은 `o.greeting`, `o.question`으로 고친다.
  - `test_engine.py`: 차례대로 부르면 글 둘과 영상 이름이 표의 같은 줄이다. `[t for t, _, _ in engine.fixed_sounds() if t.endswith(".mp4")] == []`.
  - `test_api.py`:
    - `test_home_gives_the_video_of_the_opening_it_picked`: `settings.data_dir / "videos"`에 네 파일을 두고 `/home`을 네 번 부른다. 매번 `greeting` 글로 표에서 찾은 영상 이름과 `videos["opening"]`의 이름이 같고, `videos["again"]`은 `/videos/again.mp4?v=`로 시작한다.
    - `test_home_leaves_out_videos_that_are_not_there`: 폴더가 없으면 `videos == {}`. `open-2.mp4`만 있으면 둘째 부름에만 `opening`이 있다.
    - `test_home_leaves_out_the_still_when_it_is_not_there`: 그림 폴더가 비면 `"still" not in images`, 파일을 두면 `/assets/ryan-still.png?v=`로 시작한다.
    - `test_video_is_served_whole_and_in_part`: 200, `content-type`이 `video/mp4`, 바이트가 같다. `Range: bytes=2-4`는 206과 그 세 바이트.
    - `test_only_listed_videos_are_served`: 폴더에 있는 `secret.mp4`, 목록에 있지만 없는 `again.mp4`, `..%2Fsaved.json`은 404(또는 422).
    - `test_routes_need_token`의 목록에 `/videos/open-1.mp4`를 더한다.
  - `test_assets.py`: `test_fresh_clone_serves_every_home_picture`의 목록에 `images["still"]`을 더하고, 같은 답의 `videos == {}`를 본다.
  - `test_contract.py`: `contract/home-video.json`은 `{"images": {"still": "/assets/ryan-still.png?v=1"}, "videos": {"opening": "/videos/open-1.mp4?v=1", "again": "/videos/again.mp4?v=1"}}`. `videos`의 두 이름이 파일 넷을 둔 실제 `/home`의 이름과 같다.
- [ ] **Step 2:** `cd server && uv run pytest tests/test_phrases.py tests/test_engine.py tests/test_api.py tests/test_assets.py tests/test_contract.py -q` → FAIL
- [ ] **Step 3: 구현**
  - `ASSETS`에 `ryan-still.png`를 더한다. `picture()`는 파일이 없어도 주소를 주므로 `still`과 `videos`에는 쓰지 않고, 파일이 없으면 `None`인 도우미를 따로 둔다: `def versioned(folder: Path, route: str, name: str) -> str | None`.
  - 영상 폴더는 `settings.data_dir / "videos"`. 이름이 `HOME_VIDEOS`에 있고 파일일 때만 `FileResponse(path, media_type="video/mp4")`. Starlette 1.10의 `FileResponse`가 구간 요청을 처리한다.
  - `fixed_sounds`는 묶음의 `greeting`과 `question`만 넣는다.
  - `phrases.py`의 표 주석: 문장을 바꾸면 영상도 새로 만들고, 만들기 전이면 영상 이름을 새 이름으로 바꾼다(옛 영상이 다른 말을 하지 않게).
- [ ] **Step 4:** `cd server && uv run pytest -q` → PASS
- [ ] **Step 5:** 커밋 `feat(server): serve ryan's talking videos with the opening they belong to`

### Task 2: 앱의 글과 영상 고르기, 영상의 상태 기계

**Files:**
- Modify: `app/src/api/types.ts`(`Home`), `app/src/api/client.ts`(`videoSource`), `app/src/flow/homeLines.ts`
- Create: `app/src/flow/ryanClip.ts`
- Test: `app/src/flow/homeLines.test.ts`, `app/src/flow/ryanClip.test.ts`(새로), `app/src/api/client.test.ts`, `app/src/api/contract.test.ts`

**Interfaces:**
- Consumes: Task 1의 `images.still`, `videos`, `contract/home-video.json`
- Produces:
  - `Home.images.still?: string`, `Home.videos?: { opening?: string; again?: string }`
  - `api.videoSource(path) → { uri, headers, useCaching: true }`
  - `homeLines(home, returning): Said[]`(말할 줄, 지금 그대로), `homeShown(home, returning): Said`(보일 질문), `homeVideo(home: Pick<Home, "images" | "videos">, returning): string | undefined`, `ryanLabel(home, returning): string`(낭독기 글: `라이언: ` 뒤에 말할 줄을 빈칸으로 이은 것)
  - `type ClipPhase = "waiting" | "talking" | "still"`, `CLIP_WAIT_MS = 3000`, `CLIP_MAX_MS = 15000`
  - `createRyanClip(deps: { play: () => void; stop: () => void; fallback: () => void; onPhase: (p: ClipPhase) => void }): { start(): void; firstFrame(): void; ended(): void; failed(): void; leave(): void; dispose(): void }`

- [ ] **Step 1: 실패하는 시험 쓰기** (`jest.useFakeTimers()`. `play`, `stop`, `fallback`은 부른 순서를 한 배열에 적는다)
  - `homeLines.test.ts`: `homeShown`은 켤 때 `ask_mode`, 돌아오면 `ask_again`, 옛 서버면 `ask_mode`. `homeVideo`는 켤 때 `opening`, 돌아오면 `again`, `still`이 없으면 늘 `undefined`, `videos`가 없거나 그 이름이 없으면 `undefined`. `ryanLabel`은 켤 때 `"라이언: greeting ask_mode"`, 돌아오면 `"라이언: ask_again"`.
  - `ryanClip.test.ts`:
    - `start` → `["play"]`, 상태 `waiting`. `firstFrame` → `talking`. 그 뒤 3000ms가 지나도 `fallback`이 없다.
    - 2999ms까지는 그대로, 3000ms에 `["play", "stop", "fallback"]`, 상태 `still`.
    - `late first frame`: 3000ms가 지난 뒤의 `firstFrame`은 상태를 바꾸지 않는다.
    - 기다리는 중 `failed` → `stop` 다음 `fallback`, 두 번 불러도 `fallback`은 한 번.
    - 말하는 중 `failed` → `stop`, `still`, `fallback` 없음. 말하는 중 15000ms(`start`부터) → 같다.
    - 말하는 중 `ended` → `still`, `fallback` 없음. 기다리는 중 `ended`도 `fallback` 없음(소리는 이미 났다).
    - `leave`(기다리는 중, 말하는 중 각각) → `stop`, `still`, `fallback` 없음. 뒤이은 `firstFrame`, `failed`, `ended`, 3000ms 모두 아무 일 없음.
    - `dispose` → `stop`을 부르지 않고 타이머만 지운다. 3000ms가 지나도 `fallback`이 없다.
  - `client.test.ts`: `videoSource("/videos/a.mp4?v=1")`이 주소, `Authorization` 머리글, `useCaching: true`를 준다.
  - `contract.test.ts`: `home-video.json`을 `homeVideo`에 넣으면 두 주소가 나온다.
- [ ] **Step 2:** `cd app && npx jest src/flow src/api` → FAIL
- [ ] **Step 3:** 구현
- [ ] **Step 4:** `cd app && npx tsc --noEmit && npx jest` → PASS
- [ ] **Step 5:** 커밋 `feat(app): decide what ryan's first screen video plays and when it gives up`

### Task 3: 첫 화면에 영상 붙이기

**Files:**
- Modify: `app/package.json`, `app/package-lock.json`(필요하면 `app/app.json`), `app/src/screens/HomeScreen.tsx`, `app/src/ui/RyanFace.tsx`(낭독기 글)
- Create: `app/src/ui/RyanClip.tsx`

**Interfaces:**
- Consumes: Task 2의 모든 것
- Produces: `RyanClip({ still, video, label, style, onFallback, ref }: { still: string; video?: string; label: string; style?: StyleProp<ViewStyle>; onFallback: () => void; ref?: Ref<RyanClipHandle> })`, `type RyanClipHandle = { leave: () => void }`

- [ ] **Step 1:** `cd app && npx expo install expo-video`. 잠금 파일의 이메일이 커밋 전 검사에 걸리면 `docs/guide/APP_Expo_앱_뼈대와_서버_연결_20261105.md`의 방법대로 한다.
- [ ] **Step 2: `RyanClip` 구현**
  - 틀은 `RyanPortrait`과 같다(너비 100%, 4:5, 모서리 20, 넘침 숨김). 멈춘 그림은 틀을 꽉 채운다. `video`가 있을 때만 플레이어를 가진 안쪽 조각을 그 위에 그린다(훅을 조건 없이 부르려고 조각을 나눈다).
  - 플레이어 설정: `loop = false`, `audioMixingMode = "mixWithOthers"`. `VideoView`: `surfaceType="textureView"`, `nativeControls={false}`, `fullscreenOptions={{ enable: false }}`, `allowsPictureInPicture={false}`, `contentFit="cover"`, `pointerEvents="none"`, 투명도는 `talking`일 때만 1(서서히 바꾸지 않는다).
  - 이음: `onFirstFrameRender` → `firstFrame`, `playToEnd` → `ended`, `statusChange`의 `error` → `failed`, `AppState`가 `active`가 아니게 되면 → `leave`, 사라질 때 → `dispose`.
  - 틀에 `accessible`, `accessibilityRole="image"`, `accessibilityLabel={label}`. `RyanPortrait`에도 같은 `label`을 받게 한다.
- [ ] **Step 3: `HomeScreen` 고치기**
  - `/home`을 받았을 때와 돌아왔을 때: `homeVideo(...)`가 있으면 `sounds.clear()`만 하고, 없으면 지금처럼 `say(homeLines(...))`. `onFallback`은 `say(homeLines(...))`.
  - `images.still`이 있으면 `RyanClip`, 없으면 `RyanPortrait`(지금 그림).
  - 글은 `homeShown` 한 줄.
  - 카드 셋의 `leaveHome`에는 `clear: () => { clip.current?.leave(); sounds.clear(); }`를 넘긴다. 영상을 먼저 멈춘다.
  - 주석 「the fixed lines … stay the same」을 고친다: 돌아올 때 `/home`을 다시 묻지 않는 까닭은, 돌아올 때 쓰는 질문과 영상이 인사 묶음과 달리 하나로 정해져 있고, 다시 물으면 다음에 켤 때의 묶음을 건너뛰기 때문이다. 그림이 말한 뒤에도 정면으로 남는다는 주석도 멈춘 그림에 맞게 고친다.
- [ ] **Step 4:** `cd app && npx tsc --noEmit && npx jest` → PASS
- [ ] **Step 5:** 커밋 둘: `build(app): add expo-video for ryan's talking video`, `feat(app): play ryan's talking video on the first screen`

### Task 4: 「복습하기」 카드의 설명을 한 줄로

**Files:** Modify: `app/src/screens/HomeScreen.tsx`(「복습하기」 `ChoiceCard`의 `line`)

영상과 다른 일이라 커밋을 나눈다. 이 글을 옮겨 적은 시험은 없다. PRD는 스펙과 함께 이미 고쳤다. 지난 스펙과 devlog에 남은 옛 글은 그때의 기록이라 고치지 않는다.

- [ ] `지난 상황과 대화, 모아 둔 문장을 다시 말해 봐요` → `지난 대화와 모아 둔 문장을 다시 말해요`
- [ ] `/usr/bin/grep -rn "지난 상황과 대화, 모아 둔" app server contract README.md` → 나오는 것 없음. `cd app && npx tsc --noEmit && npx jest` → PASS
- [ ] 커밋 `fix(app): shorten the review card's line to one line`

### Task 5: 안내 문서

- [ ] `server/assets/README.md`: 한국어 원본에 「라이언의 말하는 영상도 AI로 만들었고 조건이 같다. 영상 파일은 저장소에 없다」를 더하고 영어 절도 맞춘다. 저장소 `README.md` 「라이선스」의 인물 그림 줄도 맞춘다.
- [ ] `server/README.md`: 「인물 그림」 뒤에 「라이언의 말하는 영상」 절. 데이터 폴더의 `videos/`, 네 이름과 문장 짝, 없으면 멈춘 그림과 목소리로 도는 것, 영상을 바꿀 때 같은 이름으로 덮어쓰면 폰이 새로 받는 것(서버를 다시 띄우지 않아도 된다).
- [ ] 커밋 `docs: say where ryan's talking videos live and how they may be used`

### Task 6: 에뮬레이터로 보기와 재기

시작할 때와 끝낼 때 main에 알린다. 방법은 `docs/guide/DEVENV_폰을_adb로_시험하기_20261108.md`, 서버 사본은 `docs/guide/DEVENV_맥서버_저절로_띄우기_20261107.md` 「launchd 서버를 멈추지 않고 시험하기」. 받아쓰기 포트도 8788과 겹치지 않게 빈 것을 준다. 앱은 release로 빌드하고 주소는 에뮬레이터가 맥을 부르는 주소의 8792다. 폭은 `wm density 480`(360dp), 끝나면 되돌린다.

- [ ] 데이터 사본에 `videos/`를 만들어 받은 mp4 넷을 복사한다.
- [ ] 앱을 네 번 켜 묶음 1, 2, 3, 1의 글과 영상이 맞는지, 들어갔다 돌아오면 `again.mp4`인지 본다.
- [ ] 화면을 녹화해 그림 → 영상 → 그림의 앞뒤 장면을 뽑아 깜빡임, 크기, 살색 차이를 본다.
- [ ] 카드 셋이 다 보이는지: 띠가 없을 때와 있을 때. 세 카드의 설명이 모두 한 줄이고 높이가 같은지 화면 덤프의 `bounds`로 잰다.
- [ ] 말하는 중에 카드 셋을 각각 누르고, 홈 버튼으로 뒤로 보낸다. `logcat`의 `AudioTrack`으로 소리가 바로 멈추는지 보고, 돌아왔을 때 다시 나오지 않는지 본다. 이어서 「자유 대화」에서 녹음이 되는지 본다.
- [ ] 돌아가기: (가) `videos/`를 치움 (나) `open-1.mp4`를 깨진 파일로 바꿈 (다) 서버가 영상을 5초 늦게 내줌(시험 서버를 띄우는 임시 파일에서 `/videos`만 늦춘다). 셋 다 멈춘 그림과 m4a이고 소리가 한 번만 나는지 `AudioTrack`으로 센다.
- [ ] 옛 앱과 새 서버: 지금 올라가 있는 APK(versionCode 512004, main `3dae76b`)를 시험 서버에 붙게 main에서 빌드해 첫 화면이 전과 같은지 본다. 새 앱과 옛 서버: main 코드의 서버를 8792에 띄워 지금 그림, 지금 소리, 질문 한 줄인지 본다.
- [ ] **기다린 시간:** `start`부터 `firstFrame`까지를 잠깐 넣은 로그로 잰다(커밋하지 않는다). 처음 받을 때(앱 데이터를 지우고) 5번, 폰에 남은 것을 쓸 때 5번. 중앙값과 가장 긴 값을 적는다. 연결을 늦춘 것(`adb emu network delay`, `speed`)으로도 한 번씩. 3초가 답답하거나 모자라면 숫자와 함께 main에 알린다.
- [ ] **앱 크기:** 같은 방법으로 빌드한 main의 APK와 견준다(main `3dae76b`의 올라간 APK는 22,878,446바이트).
- [ ] 시험 서버와 데이터 사본, 시험 소리를 지우고 main에 끝났다고 알린다.

### Task 7: 폰으로 보기

폰은 맥에 연결돼 있지 않다. 준비가 되면 main에 알리고, 사용자가 연결하면 한 번에 끝낸다. 폰의 앱을 덮어 깔고 서버도 바꿔 띄우니, 시작 전에 사용자가 앱을 쓰는 중인지 main에 묻는다.

한 번에 볼 것:
1. 그림 → 영상 → 그림에서 살색이 달라 보이는지(스크린샷과 사용자 눈). 다르면 main에 알린다. 영상을 만든 세션이 색 표시만 바꿔 다시 준다.
2. 소리와 입이 맞는지(사용자 눈과 귀). 맥 스피커가 아니라 폰에서 본다.
3. 켤 때 셋과 돌아올 때 하나, 카드 셋이 다 보이는지.
4. 말하는 중에 카드 누르기, 앱 뒤로 보내기.
5. 영상을 들은 뒤 「자유 대화」에서 녹음 한 번(생긴 녹음은 「지울 폰 시험 녹음」으로 알린다).
6. 집 와이파이와 모바일 데이터에서 처음 받을 때의 기다림.

### Task 8: PR과 리뷰

- [ ] devlog(`docs/devlog/2026-12-22-home-ryan-video.md`, 날짜는 끝낸 날)와 색인. 「흐름」에 질문 셋의 추천과 결과.
- [ ] 가이드: 다음 작업이 따를 것이나 또 겪을 함정이 생겼을 때만. 후보는 `docs/guide/APP_Expo_앱_뼈대와_서버_연결_20261105.md`에 「영상 틀기」 절(위 「expo-video에서 확인한 것」 가운데 실제로 맞았던 것).
- [ ] 할 일 파일 `docs/todo/20261222_08_todo_home_ryan_talking_video.md`(이 worktree에 untracked로 있다)의 상태를 완료로 고쳐 마지막 커밋에 넣는다. 섀도잉 한마디를 영상과 함께 다시 넣는 「나중에」 절은 파일에 남긴다.
- [ ] push 전에 `git log -p origin/main..HEAD`를 다시 읽는다. PR은 `AGENTS.md` 「PR과 머지」의 절대로. pr-review로 리뷰하고 고친다.
- [ ] 「머지 준비 됨」에 적을 것: 앱 크기가 얼마나 늘었는지, 기다린 시간(처음과 남은 것을 쓸 때), 폰에서 본 것, 지울 폰 시험 녹음, 위험 한 줄, Actions 결과.

### 머지 뒤 정리 (main이 맡긴 것. 컨텍스트가 70%를 넘으면 main에 넘긴다)

1. 원래 폴더의 untracked 할 일 사본을 지우고 main을 fast-forward한다.
2. 실제 데이터 폴더에 `videos/`를 만들어 받은 mp4 넷을 복사한다. 서버를 다시 띄우기 전에 해도 옛 서버에는 영향이 없다.
3. `server/scripts/autostart.sh restart`. 로그 끝의 `Uvicorn running on`을 본다. `/home`은 부를 때마다 묶음 차례가 넘어가니 한 번만 불러 `videos`와 `images.still`을 확인한다.
4. 원래 폴더에서 `npm ci` 뒤 `app/scripts/release-android.sh`로 앱을 올린다. 폰은 다음에 켤 때 받는다.
5. 머지한 로컬 브랜치를 지우고, 이 worktree를 origin/main에 떼어 두고 main에 알린다.
