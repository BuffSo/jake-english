# 앱 안 업데이트 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 맥 서버가 최신 APK와 버전 정보를 내주고, 폰 앱이 그것을 받아 확인한 뒤 첫 화면의 띠에서 한 번 눌러 설치하게 한다. release 빌드는 정식 키로 서명한다.

**Architecture:** 서버는 데이터 폴더의 `app-update/`에서 `latest.json`과 `jake-english-<versionCode>.apk`를 토큰 뒤에서 내준다. 올리기는 `app/scripts/release-android.sh`(prebuild, gradle)와 `python -m je_server.app_update publish`(APK 확인, 쓰기)가 나눠 한다. 앱은 순수 규칙(`logic.ts`), 기기 없이 시험하는 흐름(`updater.ts`, 의존성 주입), 기기 연결(`device.ts`), 띠(`UpdateBand.tsx`)로 나눈다.

**Tech Stack:** FastAPI, pydantic, pytest(uv) / Expo SDK 58, React Native, jest(jest-expo), expo-file-system, expo-application, expo-intent-launcher, expo-network / Expo config plugin(gradle 고치기).

**Spec:** `docs/superpowers/specs/2026-12-22-app-auto-update-design.md`, ADR-0016.

## Global Constraints

- 문구에 「판」을 쓰지 않는다. 「버전」, 「새 버전」, 「업데이트」.
- 띠는 첫 화면(`HomeScreen`)에서만 그린다. 다른 화면에는 없다.
- ✕(「나중에」)는 그 versionCode를 24시간 띄우지 않는다. 더 큰 versionCode는 바로 띄운다.
- 앞으로 돌아올 때(`AppState` `active`)는 지난 확인에서 30분이 지났을 때만 확인한다. 켤 때는 늘 확인한다. `__DEV__`면 저절로 확인하지 않는다.
- 와이파이면 저절로 받고, 아니면 「받기」를 묻는다.
- 크기나 md5가 어긋난 versionCode는 24시간 저절로 다시 받지 않는다(「다시 시도」로만).
- versionCode = 2026-01-01T00:00:00Z부터 지난 분(minute, 내림).
- 서버 파일: `<JE_DATA_DIR>/app-update/latest.json`, `<JE_DATA_DIR>/app-update/jake-english-<versionCode>.apk`. APK를 먼저, 버전 정보를 나중에 쓴다(임시 이름 → `os.replace`).
- 서명 키 gradle 속성 이름: `JE_UPLOAD_STORE_FILE`, `JE_UPLOAD_KEY_ALIAS`, `JE_UPLOAD_STORE_PASSWORD`, `JE_UPLOAD_KEY_PASSWORD`(사용자 `~/.gradle/gradle.properties`). 키 위치, 비밀번호, 인증서 지문을 커밋하는 파일에 쓰지 않는다(위치는 원래 폴더의 `docs/private/mac-env.md`에만).
- 홈 폴더 절대 경로, Tailscale 주소, 토큰을 커밋하는 파일에 쓰지 않는다(pre-commit이 막는다).
- 받아 둔 APK와 `latest.json`은 저장소에 두지 않는다.
- 셸 스크립트는 `set -euo pipefail`이고, 파이프 뒤에 일찍 끝나는 명령(`head`, `grep -q`)을 두지 않는다.

## Review Focus

1. 옛 서버(길이 없음, 404)나 맥에 닿지 않음 → 띠 없이 조용히 끝난다(Task 4 `latestApp` 시험, Task 5 `no latest` 시험).
2. 받다가 끊겨 `.part`가 남음 → 다음 확인 때 지운다(Task 4 `staleFiles` 시험).
3. 설치 화면이 열리지 않음(권한 거부, 화면 없음) → 앱이 죽지 않고 띠가 「준비됨」으로 남는다(Task 5 `openInstaller throws` 시험).
4. 올리는 도중 옛 APK가 지워져 받던 파일이 어긋남 → 그 versionCode만 막히고, 새 versionCode는 바로 받는다(Task 4 `autoDownload` 시험).
5. 폰 시계가 거꾸로 가 「나중에」 시각이 미래 → 영원히 숨지 않는다(Task 4 `isLater` 시험).

---

### Task 1: 서버가 버전 정보와 APK를 내준다

**Files:**
- Create: `server/je_server/app_update.py`
- Modify: `server/je_server/app.py` (`create_app` 안, `/assets/{name}` 길 근처)
- Create: `contract/app-latest.json`
- Test: `server/tests/test_app_update.py`

**Interfaces:**
- Produces:
  - `UPDATE_DIR = "app-update"`
  - `class AppLatest(BaseModel)`: `versionCode: int (ge=1)`, `version: str`, `builtAt: str`, `sizeBytes: int (ge=1)`, `md5: str (pattern ^[0-9a-f]{32}$)`, `commit: str`. 다른 키는 거절(`extra="forbid"`).
  - `update_dir(data_dir: Path) -> Path`
  - `apk_name(version_code: int) -> str` → `f"jake-english-{version_code}.apk"`
  - `read_latest(folder: Path) -> AppLatest | None`: 없으면 None, JSON이 깨졌거나 모양이 틀리면 `log.warning` 뒤 None.
  - 길: `GET /app-update/latest` → `AppLatest.model_dump()` 또는 404 `not_found`. `GET /app-update/apk/{version_code}` (`int`, `PathParam(ge=1)`) → `FileResponse(media_type="application/vnd.android.package-archive")` 또는 404.

- [ ] **Step 1: 실패하는 시험을 쓴다** (`create_app(settings, None)`, `Settings(..., data_dir=tmp_path)`, `TestClient`)
  - `test_contract_example_matches_model`: `contract/app-latest.json`을 `AppLatest.model_validate` 한 것의 `model_dump()`가 원본과 같다.
  - `test_latest_needs_token`, `test_apk_needs_token`: 헤더 없이 401.
  - `test_latest_missing_is_404`: 폴더가 비면 404, 본문 `{"code": "not_found", ...}`.
  - `test_latest_broken_is_404` (매개변수: `"{"`, `{"versionCode": 0, ...}`, 키 하나 빠짐, 모르는 키 더함).
  - `test_latest_returns_manifest`: contract 예시를 써 두면 200이고 그대로.
  - `test_apk_served`: `jake-english-515040.apk`를 써 두면 `/app-update/apk/515040`이 200, `content-type` `application/vnd.android.package-archive`, 본문 같음.
  - `test_apk_missing_is_404`: 다른 번호 404.
  - `test_apk_rejects_non_number` (매개변수: `../latest.json`, `abc`, `0`, `-1`): 200이 아니고 버전 정보 본문이 나오지 않는다.
- [ ] **Step 2:** `cd server && uv run pytest tests/test_app_update.py -q` → 모듈이 없어 실패.
- [ ] **Step 3:** `app_update.py`와 두 길, `contract/app-latest.json`(스펙의 예시 모양, md5는 32자 소문자 16진수, `commit` 7자)을 만든다.
- [ ] **Step 4:** 같은 명령 → 통과. `uv run pytest -q` 전체도 통과.
- [ ] **Step 5:** 커밋 `feat(server): serve the newest app version and its apk`.

### Task 2: 올리기(`publish`)가 APK를 확인하고 서버 폴더에 쓴다

**Files:**
- Modify: `server/je_server/app_update.py`
- Test: `server/tests/test_app_update_publish.py`

**Interfaces:**
- Consumes: Task 1의 `AppLatest`, `update_dir`, `apk_name`, `read_latest`.
- Produces:
  - `Run = Callable[[list[str]], str]` (명령을 돌려 stdout을 돌려준다. 실패하면 `subprocess.CalledProcessError`).
  - `class ReleaseError(Exception)` (사람이 읽을 한국어 이유).
  - `apk_badging(apk: Path, run: Run, aapt2: str) -> tuple[int, str]`: `aapt2 dump badging` 출력에서 `versionCode='N'`, `versionName='X'`.
  - `apk_cert_sha256(apk: Path, run: Run, apksigner: str) -> str`: `apksigner verify --print-certs` 출력에서 `certificate SHA-256 digest:`가 든 첫 줄의 마지막 낱말, 소문자, 콜론 없이.
  - `key_cert_sha256(props: dict[str, str], run: Run, keytool: str) -> str`: `keytool -list -v -keystore <JE_UPLOAD_STORE_FILE> -storepass <JE_UPLOAD_STORE_PASSWORD> -alias <JE_UPLOAD_KEY_ALIAS>`에서 `SHA256:` 줄, 같은 정규화. 비밀번호는 오류 글에 넣지 않는다.
  - `read_gradle_props(path: Path) -> dict[str, str]`: `key=value` 줄만, `#` 줄 무시.
  - `server_url(env_file: Path) -> str`: `EXPO_PUBLIC_SERVER_URL` 값.
  - `bundle_has(apk: Path, text: str) -> bool`: zip 안 `assets/index.android.bundle`에 그 글이 있는가.
  - `publish(apk: Path, latest: AppLatest, folder: Path) -> None`: `fcntl.flock`(`folder/.lock`)을 잡고, APK를 `.tmp`로 복사 → `os.replace`, 그다음 `latest.json`을 같은 방식으로, 끝으로 다른 `jake-english-*.apk`와 `*.tmp`를 지운다.
  - `release(apk, expect_code, commit, folder, props, env_file, run, tools, allow_loopback, now) -> AppLatest`: 아래 확인을 이 순서로 하고 하나라도 어긋나면 `ReleaseError`, 다 맞으면 `publish` 뒤 `AppLatest`를 돌려준다.
    1. gradle 속성 네 개가 다 있다(없으면 「정식 키 설정이 없어 올리지 않는다」).
    2. badging versionCode == `expect_code`.
    3. APK 인증서 == 키 인증서.
    4. `server_url`의 호스트가 `127.0.0.1`, `localhost`, `::1`이 아니다(`allow_loopback`이면 건너뜀). `allow_loopback`은 `folder`가 기본 데이터 폴더의 `app-update`일 때 거절한다(시험 서버 사본에만).
    5. `bundle_has(apk, server_url)`.
    6. 지금 `read_latest(folder)`가 있으면 그 versionCode보다 크다.
    7. `sizeBytes`, `md5`(hashlib)를 재고, `version`은 badging의 versionName, `builtAt`은 `now`(맥의 지역 시각, `isoformat(timespec="seconds")`).
  - CLI: `python -m je_server.app_update publish --apk P --expect-version-code N --commit SHA [--data-dir D] [--allow-loopback]`. 도구는 `ANDROID_HOME`의 `build-tools` 중 가장 높은 버전의 `aapt2`, `apksigner`, `JAVA_HOME/bin/keytool`(없으면 PATH). 데이터 폴더는 `--data-dir`이 없으면 `load_settings().data_dir`. 성공하면 versionCode, 크기, md5, builtAt을 찍고 0, `ReleaseError`면 이유를 찍고 1.

- [ ] **Step 1: 실패하는 시험을 쓴다.** 가짜 `run`(명령 첫 낱말로 준비한 출력을 돌려줌)과 `zipfile`로 만든 가짜 APK(`assets/index.android.bundle`에 서버 주소 글)를 쓴다.
  - `test_badging_parses`, `test_cert_lines_normalised`(apksigner의 `V2 Signer: certificate SHA-256 digest: AB:..`와 keytool의 `SHA256: AB:CD..`가 같은 값이 된다).
  - `test_release_happy_path`: 폴더에 APK와 `latest.json`이 생기고 내용이 맞다. 크기, md5가 실제 파일과 같다.
  - 멈추는 경우(매개변수, 각각 `ReleaseError`이고 폴더에 새 파일이 없다): 속성 없음, versionCode 다름, 인증서 다름, 루프백 주소, 번들에 주소 없음, 올라간 것보다 작거나 같은 번호.
  - `test_allow_loopback_only_for_other_folder`.
  - `test_publish_removes_older_apk_and_tmp`.
  - `test_publish_writes_apk_before_manifest`: `os.replace`를 감싸 순서를 기록해 APK가 먼저.
  - `test_keytool_failure_hides_password`: keytool이 `CalledProcessError`를 내면 `ReleaseError` 글에 비밀번호가 없다.
- [ ] **Step 2:** `uv run pytest tests/test_app_update_publish.py -q` → 실패.
- [ ] **Step 3:** 위 함수와 CLI를 만든다.
- [ ] **Step 4:** 같은 명령과 전체 `uv run pytest -q` → 통과.
- [ ] **Step 5:** 커밋 `feat(server): add the app release check and publish command`.

### Task 3: 빌드 설정(빌드 번호, 정식 키, 권한, 라이브러리)과 빌드 스크립트

**Files:**
- Create: `app/versionCode.js`, `app/app.config.js`, `app/plugins/withReleaseSigning.js`, `app/scripts/release-android.sh`
- Modify: `app/app.json` (권한에 `REQUEST_INSTALL_PACKAGES`), `app/package.json`, `app/package-lock.json`
- Test: `app/versionCode.test.js`, `app/plugins/withReleaseSigning.test.js`

**Interfaces:**
- Produces:
  - `versionCodeAt(date: Date): number` = `Math.floor((date.getTime() - Date.UTC(2026, 0, 1)) / 60000)`.
  - `app.config.js`: `({ config }) => ({ ...config, android: { ...config.android, versionCode: versionCodeAt(new Date()) }, plugins: [...config.plugins, "./plugins/withReleaseSigning"] })`.
  - `addReleaseSigning(gradle: string): string`: `signingConfigs {` 바로 안에 `release { if (findProperty('JE_UPLOAD_STORE_FILE')) { storeFile file(...); storePassword ...; keyAlias ...; keyPassword ... } }`를 넣고, `buildTypes`의 `release {` 블록 안 `signingConfig signingConfigs.debug`를 `signingConfig findProperty('JE_UPLOAD_STORE_FILE') ? signingConfigs.release : signingConfigs.debug`로 바꾼다. 이미 `JE_UPLOAD_STORE_FILE`이 있으면 그대로 돌려준다. 자리를 못 찾으면 `Error("withReleaseSigning: …")`를 던진다(prebuild가 멈춘다).
  - 기본 내보내기: `withAppBuildGradle`(`expo/config-plugins`)로 `addReleaseSigning`을 건다.
  - `release-android.sh [--data-dir D] [--allow-loopback]`: 추적하는 파일에 바뀜이 있으면 멈춘다(`git status --porcelain --untracked-files=no`의 출력이 비어야 한다). `JAVA_HOME`(없으면 `/usr/libexec/java_home -v 17`), `ANDROID_HOME`(없으면 `$HOME/Library/Android/sdk`). 옛 APK 출력 폴더를 지우고 `npx expo prebuild -p android --no-install` → `android/app/build.gradle`에서 `versionCode` 숫자를 읽고 → `(cd android && ./gradlew assembleRelease -PreactNativeArchitectures=arm64-v8a)` → `uv run --project ../server python -m je_server.app_update publish --apk … --expect-version-code N --commit "$(git rev-parse --short HEAD)" "$@"`.

- [ ] **Step 1: 실패하는 시험을 쓴다.**
  - `versionCodeAt(new Date("2026-12-22T05:05:30Z")) === 511505`, `2026-01-01T00:01:00Z`이면 1, 나중 시각이 늘 더 크다, `2100-01-01`이어도 2,100,000,000보다 작다.
  - `addReleaseSigning`: 지금 prebuild 템플릿의 `signingConfigs`와 `buildTypes` 조각(원래 폴더의 `app/android/app/build.gradle` 98~120줄을 시험 안 글로 옮긴다)에 대해 결과에 `signingConfigs.release`가 정의되고, release buildType의 서명 줄이 바뀌고, debug buildType의 `signingConfig signingConfigs.debug`는 그대로다. 두 번 돌려도 같다. 자리가 없는 글은 던진다.
- [ ] **Step 2:** `cd app && npx jest versionCode withReleaseSigning` → 실패.
- [ ] **Step 3:** 세 파일을 만들고 `app.json`에 권한을 더한다. `npx expo install expo-application expo-intent-launcher expo-network`. 잠금 파일이 커밋 전 검사에 걸리면 `docs/guide/APP_Expo_앱_뼈대와_서버_연결_20261105.md`의 방법으로 안내 글만 지운다. 스크립트를 만들고 `chmod +x`.
- [ ] **Step 4:** jest 통과, `npm test`, `npm run typecheck` 통과. `npx expo config --type prebuild`로 `android.versionCode`가 50만대이고 권한에 `REQUEST_INSTALL_PACKAGES`가 있는지 본다. `bash -n app/scripts/release-android.sh`.
- [ ] **Step 5:** 커밋 `build(app): stamp build time versionCode and sign release with the mac key`.

### Task 4: 앱의 업데이트 규칙과 서버 묻기

**Files:**
- Create: `app/src/update/logic.ts`
- Modify: `app/src/api/client.ts`, `app/src/api/types.ts` (`LATEST_KEYS`), `app/src/api/contract.test.ts`
- Test: `app/src/update/logic.test.ts`, `app/src/api/client.test.ts`

**Interfaces:**
- Produces (`logic.ts`):
  - `type Latest = { versionCode: number; version: string; builtAt: string; sizeBytes: number; md5: string; commit: string }`
  - `parseLatest(raw: unknown): Latest | null` (모양이 틀리면 null)
  - `DAY_MS = 86_400_000`, `ACTIVE_GAP_MS = 1_800_000`
  - `apkName(vc: number): string` → `jake-english-${vc}.apk`, `partName(vc)` → `apkName(vc) + ".part"`
  - `checkOnActive(lastCheckAt: number | null, now: number): boolean`
  - `type Mark = { versionCode: number; at: number } | null`; `type Memo = { later: Mark; bad: Mark }`
  - `isLater(later: Mark, vc: number, now: number): boolean` (같은 vc이고 `0 <= now - at < DAY_MS`)
  - `autoDownload(bad: Mark, vc: number, now: number): boolean` (같은 vc이고 `0 <= now - at < DAY_MS`면 false)
  - `staleFiles(names: string[], installed: number, keep: number | null): string[]` (우리 이름 꼴의 `.part`는 다, `.apk`는 번호가 `keep`이 아니거나 `<= installed`인 것. 모르는 이름은 건드리지 않는다)
  - `fileMatches(facts: { size: number; md5: string }, latest: Latest): boolean` (md5는 대소문자 무시)
  - `type Phase = { kind: "idle" } | { kind: "ask"; latest: Latest } | { kind: "downloading"; latest: Latest } | { kind: "ready"; latest: Latest; tapped: boolean } | { kind: "failed"; latest: Latest }`
  - `type Band = { title: string; sub: string; action: "download" | "install" | "retry" | null; closable: boolean }`
  - `buildDay(builtAt: string): string` (ISO 글의 날짜 부분을 그대로 읽어 `12월 22일`, 폰의 시간대와 관계없다)
  - `sizeMb(bytes: number): string` (`Math.round(bytes / 1048576)` + `MB`)
  - `bandFor(phase: Phase): Band | null` 문구(스펙 표 그대로):
    - ask: `새 버전이 있어요 (${sizeMb})` / `와이파이가 아니어서 받기 전에 물어요` / download / closable
    - downloading: `새 버전을 받고 있어요` / `다 받으면 여기서 설치할 수 있어요` / null / 닫기 없음
    - ready: `새 버전이 준비됐어요` / `${buildDay} 빌드 · 설치하면 앱이 잠깐 닫혀요` / install / closable
    - ready, tapped: 같은 제목 / `허용을 켰으면 「설치」를 한 번 더 눌러 주세요`
    - failed: `새 버전을 받지 못했어요` / `` / retry / closable
    - idle: null
- Produces (`client.ts`의 `makeApi`): `latestApp(): Promise<Latest | null>` (404, 오프라인, 모양 틀림 모두 null), `apkUrl(vc: number): string`, `authHeaders: { Authorization: string }`.

- [ ] **Step 1: 실패하는 시험을 쓴다.** 위 함수마다 경계값. 꼭 넣을 것: `isLater`의 23시간 59분은 true, 24시간은 false, 미래 시각(`at > now`)은 false, 다른 vc는 false. `autoDownload`에서 옛 vc가 막혀도 새 vc는 true. `staleFiles(["jake-english-5.apk", "jake-english-6.apk.part", "jake-english-7.apk", "other.txt"], 5, 7)`은 `["jake-english-5.apk", "jake-english-6.apk.part"]`. `buildDay("2026-12-22T23:30:00+09:00") === "12월 22일"`. `sizeMb(22754304) === "22MB"`. 문구는 문자열 그대로 견주고 「판」이 없는지 본다. `client.test.ts`: 가짜 fetch가 404면 null, 오프라인(throw)이면 null, 계약 예시면 그 값, 요청에 토큰 헤더. `contract.test.ts`: `contract/app-latest.json`의 키가 `LATEST_KEYS`와 같다.
- [ ] **Step 2:** `cd app && npx jest src/update src/api` → 실패.
- [ ] **Step 3:** 구현.
- [ ] **Step 4:** `npm test && npm run typecheck` → 통과.
- [ ] **Step 5:** 커밋 `feat(app): add app update rules and the latest version request`.

### Task 5: 업데이트 흐름(`updater.ts`)과 기기 연결(`device.ts`)

**Files:**
- Create: `app/src/update/updater.ts`, `app/src/update/device.ts`, `app/src/update/index.ts`
- Test: `app/src/update/updater.test.ts`

**Interfaces:**
- Consumes: Task 4의 `logic.ts` 전부, `api.latestApp`, `api.apkUrl`, `api.authHeaders`.
- Produces:
  - `type UpdateDeps = { installed(): Promise<number>; latest(): Promise<Latest | null>; onWifi(): Promise<boolean>; listFiles(): Promise<string[]>; deleteFile(name: string): Promise<void>; fileFacts(name: string): Promise<{ size: number; md5: string } | null>; download(vc: number, name: string): Promise<void>; rename(from: string, to: string): Promise<void>; openInstaller(name: string): Promise<void>; loadMemo(): Promise<Memo>; saveMemo(m: Memo): Promise<void>; now(): number }`
  - `createUpdater(deps: UpdateDeps): Updater`, `type Updater = { phase(): Phase; subscribe(fn: () => void): () => void; check(): Promise<void>; onActive(): void; download(): Promise<void>; install(): Promise<void>; later(): Promise<void> }`
  - `device.ts`: `deviceDeps(): UpdateDeps`. 폴더 `new Directory(Paths.cache, "updates")`, 기억 파일 `new File(Paths.document, "app-update.json")`, 깔린 버전 `Number(Application.nativeBuildVersion)`, 와이파이 `Network.getNetworkStateAsync()`의 `type === Network.NetworkStateType.WIFI`, 받기 `File.downloadFileAsync(api.apkUrl(vc), new File(dir, name), { headers: api.authHeaders, idempotent: true })`, 확인 `file.info({ md5: true })`, 설치 `IntentLauncher.startActivityAsync("android.intent.action.VIEW", { data: file.contentUri, type: "application/vnd.android.package-archive", flags: 1 })`(1 = `FLAG_GRANT_READ_URI_PERMISSION`).
  - `index.ts`: `export const updater = createUpdater(deviceDeps())`, `useUpdatePhase(): Phase` (`useSyncExternalStore(updater.subscribe, updater.phase)`).

`check()`의 순서: 기억을 읽는다 → `latest()` → 없으면 `staleFiles(..., installed, null)`을 지우고 idle → 새 버전이 아니면 같게 지우고 idle → 정리(`keep` = 그 vc) → `isLater`면 idle → `apkName(vc)`가 있으면 ready → `autoDownload`가 false면 failed → 와이파이면 `download()` → 아니면 ask. `download()`: downloading → `partName`으로 받기 → 실패하면 `.part`를 지우고 failed(기억은 그대로) → `fileFacts`가 `fileMatches`면 `rename` 뒤 ready, 아니면 `.part`를 지우고 `bad`를 저장하고 failed. 확인과 받기는 한 번에 하나만 돈다(돌고 있으면 같은 promise).

- [ ] **Step 1: 실패하는 시험을 쓴다** (메모리 안 가짜 `UpdateDeps`).
  - `no latest`: idle, `.part` 지움. `not newer`: idle, 받아 둔 apk 지움.
  - `wifi downloads to ready`: `download`가 `partName`으로 불리고 `rename` 뒤 ready(tapped false).
  - `mobile data asks`: ask, `download` 불리지 않음. `download()` 뒤 ready.
  - `ready file reused`: `apkName`이 있으면 받지 않고 ready.
  - `network failure`: failed, `.part` 지움, `bad` 저장 안 함. 다음 `check()`에서 와이파이면 다시 받는다.
  - `md5 mismatch`: failed, `bad` 저장. 다음 `check()`는 받지 않고 failed. `download()`(다시 시도)는 받는다. 25시간 뒤 `check()`는 받는다.
  - `later hides for a day`: `later()` 뒤 idle, 기억 저장. 같은 vc의 `check()`는 idle. 더 큰 vc가 오면 보인다.
  - `install opens installer`: `openInstaller(apkName)`, ready tapped true. `openInstaller throws`: 던지지 않고 ready tapped true로 남는다.
  - `onActive gap`: 29분 뒤에는 확인하지 않고, 31분 뒤에는 확인한다.
  - `one at a time`: `check()`를 두 번 부르면 `latest()`는 한 번.
  - `subscribe`가 phase가 바뀔 때 불린다.
- [ ] **Step 2:** `npx jest src/update/updater` → 실패.
- [ ] **Step 3:** `updater.ts`, `device.ts`, `index.ts`를 만든다. `device.ts`의 import가 jest를 깨면(네이티브 모듈) 시험은 `updater.ts`만 import한다.
- [ ] **Step 4:** `npm test && npm run typecheck` → 통과.
- [ ] **Step 5:** 커밋 `feat(app): download, check and install the newest app version`.

### Task 6: 첫 화면의 띠

**Files:**
- Create: `app/src/ui/UpdateBand.tsx`
- Modify: `app/src/screens/HomeScreen.tsx` (`wrap` 맨 위), `app/App.tsx` (켤 때 확인, `AppState`)

**Interfaces:**
- Consumes: Task 5의 `updater`, `useUpdatePhase`, Task 4의 `bandFor`.
- Produces: `UpdateBand()` (props 없음. `bandFor(useUpdatePhase())`가 null이면 아무것도 그리지 않는다).

화면 초안 A를 따른다: 둥근 칸, 배경 `colors.user`, 테두리 `colors.voiceLine`, 제목(굵게)과 작은 둘째 줄(`colors.sub`), 오른쪽에 `colors.primary` 단추와 ✕. 크기는 앱의 기존 단위(dp 숫자)를 쓴다. 단추는 action에 따라 `updater.download()` / `install()` / `download()`(retry), ✕는 `later()`. 띠는 라이언 그림 위에 놓고, 그림은 이미 `flexShrink`라 카드는 밀리지 않는다.

`App.tsx`: 처음 그릴 때 `if (!__DEV__) void updater.check()`, `AppState.addEventListener("change", s => s === "active" && !__DEV__ && updater.onActive())`.

- [ ] **Step 1:** 띠와 연결을 만든다(화면 모양은 단위 시험 대신 에뮬레이터로 본다. 문구와 갈림은 Task 4, 5에서 시험했다).
- [ ] **Step 2:** `npm test && npm run typecheck` → 통과.
- [ ] **Step 3:** 커밋 `feat(app): show the update band on the first screen`.

### Task 7: 정식 키 만들기와 문서

**Files:**
- Modify: `AGENTS.md` (「카드의 질문과 머지는 main 세션을 거친다」의 카드 정리 단계), `app/README.md` (빌드와 설치), `docs/guide/README.md`
- Create: `docs/guide/APP_앱_안_업데이트_20261222.md`
- 저장소 밖: 키 파일, 사용자 gradle 속성, 원래 폴더의 `docs/private/mac-env.md`

- [ ] **Step 1:** 키를 만든다. `keytool -genkeypair -storetype PKCS12 -keyalg RSA -keysize 4096 -validity 10000 -alias jake-english -dname "CN=jake-english"`, 비밀번호는 `openssl rand`로 만들어 저장소 밖 키 폴더(권한 700, 파일 600)에 둔다. 사용자 gradle 속성에 네 줄을 더한다(다른 줄은 건드리지 않는다). 원래 폴더의 `docs/private/mac-env.md`에 키 파일과 속성 파일의 위치를 적는다(비밀번호 값은 적지 않는다).
- [ ] **Step 2:** main 세션에 「키 파일 위치와 비밀번호가 든 파일 위치를 백업하세요」를 보낸다. 비밀번호 값은 보내지 않는다.
- [ ] **Step 3:** 문서를 고친다.
  - `AGENTS.md`: 카드의 정리에 「앱 코드(`app/`)가 바뀐 PR이면, 원래 폴더의 main을 fast-forward한 뒤 `app/scripts/release-android.sh`로 최신 버전을 맥 서버에 올린다. 폰은 다음에 앱을 켤 때 받는다」. 200줄 안쪽을 지킨다.
  - `app/README.md`: 정식 키(gradle 속성 이름만), 올리기 스크립트, 이 기능 전 앱에서는 한 번 지우고 깔기.
  - 가이드: 흐름, 올리는 법, 시험 방법(Task 8의 순서), 겪은 문제. `docs/guide/README.md` 색인.
- [ ] **Step 4:** 커밋 `docs: add the app update guide and the release step after merge`.

### Task 8: 에뮬레이터와 폰에서 끝까지 보기

- [ ] **Step 1:** main에 에뮬레이터(jake-english AVD, emulator-5556)를 쓰기 시작한다고 한 줄 알린다.
- [ ] **Step 2:** 시험 서버: 원래 폴더의 데이터 폴더를 저장소 밖 임시 폴더로 복사하고, 이 worktree의 서버를 `JE_PORT=8791 JE_DATA_DIR=<사본>`으로 띄운다. `adb -s emulator-5556 reverse tcp:8787 tcp:8791`. worktree의 `app/.env`는 `http://127.0.0.1:8787`.
- [ ] **Step 3:** 에뮬레이터의 앱을 지우고(디버그 키 서명이라 업데이트가 안 된다) `release-android.sh --data-dir <사본> --allow-loopback`으로 빌드해 올린 APK를 `adb install`한다. 다시 한 번 스크립트를 돌려 더 큰 번호를 올린다.
- [ ] **Step 4:** 앱을 켠다 → 띠 「준비됨」 → 「설치」 → 「이 출처 허용」 → 돌아와 「한 번 더」 문구 → 「설치」 → 업데이트 → 새 번호로 열림(`dumpsys package dev.jakeso.english | grep versionCode`) → 받아 둔 파일이 지워졌는지(다음 켬 뒤 캐시 크기).
- [ ] **Step 5:** ✕ 뒤 다시 켜도 띠 없음. 사본의 `latest.json` md5를 틀리게 → 「받지 못했어요」와 「다시 시도」. 와이파이 끄기(`adb shell svc wifi disable`) → 「새 버전이 있어요 (NMB)」와 「받기」. 옛 서버(사본에서 `app-update/` 지움) → 띠 없음. 매번 `adb exec-out screencap`.
- [ ] **Step 6:** 시험 서버를 포트로 끄고, 사본과 스크린샷 중 필요 없는 것을 지운다. 에뮬레이터를 다 썼다고 main에 알린다.
- [ ] **Step 7:** 폰: main에 「폰의 앱을 지웠다 깐다」를 먼저 알린다. 폰에도 2~4를 같게 한다(`adb -s <폰> reverse`). 폰 시험에는 녹음이 없다.
- [ ] **Step 8:** 문구나 흐름을 고쳤으면 Task 4~6의 시험을 고치고 커밋한다. 가이드의 「폰에서 보이는 것」을 채워 커밋한다.

머지 뒤 정리(이 계획 밖, 카드가 한다): 원래 폴더 main fast-forward → 서버 다시 띄우기(서버 코드가 바뀌었다) → `release-android.sh`로 첫 정식 버전을 올림 → 폰의 시험 앱을 지우고 그 APK를 케이블로 한 번 깐다(main에 알린다) → 다음 업데이트부터는 앱 안에서 된다.
