# 폰 앱

갤럭시에 직접 까는 Expo 앱이다(ADR-0002, ADR-0008). 화면, 녹음, 재생만 하고 계산은 맥 서버가 한다(ADR-0001).

## 준비

```sh
cd app
npm install
cp .env.example .env   # 맥 서버 주소와 토큰(server/.env 의 JE_TOKEN)
npm test && npx tsc --noEmit
```

## 빌드와 설치

JDK 17과 안드로이드 SDK가 필요하다. JDK 17은 `/usr/libexec/java_home -v 17`로 찾는다(아래 첫 줄). SDK는 `ANDROID_HOME`에 그 위치를 둔다. 안드로이드 스튜디오로 깔았으면 대개 `~/Library/Android/sdk`다. 새로 받은 저장소나 worktree에는 `android/local.properties`가 없어서, `ANDROID_HOME`이 없으면 빌드가 `SDK location not found`로 멈춘다.

```sh
export JAVA_HOME="$(/usr/libexec/java_home -v 17)"
export ANDROID_HOME="$HOME/Library/Android/sdk"   # SDK를 다른 곳에 깔았으면 그 위치
npx expo prebuild -p android --no-install
cd android && ./gradlew assembleRelease -PreactNativeArchitectures=arm64-v8a --info
adb install -r app/build/outputs/apk/release/app-release.apk   # adb 는 SDK 의 platform-tools
```

- 처음 빌드는 React Native 본체(170MB쯤)를 받느라 오래 걸린다. 멈춘 것 같으면 `docs/guide/APP_Expo_앱_뼈대와_서버_연결_20261105.md`를 본다.
- `app/.env`의 주소와 토큰이 APK에 들어간다. APK는 커밋하지 않고 남에게 주지 않는다.
- `android/`는 prebuild가 만드는 폴더라 git에서 뺐다. 손으로 고치지 않는다.

## 정식 키와 앱 안 업데이트 (ADR-0016)

release 빌드는 이 맥에만 있는 정식 키로 서명한다. 키 파일과 비밀번호는 저장소 밖에 두고, 빌드는 사용자 gradle 속성(`~/.gradle/gradle.properties`)의 네 값으로 읽는다: `JE_UPLOAD_STORE_FILE`, `JE_UPLOAD_KEY_ALIAS`, `JE_UPLOAD_STORE_PASSWORD`, `JE_UPLOAD_KEY_PASSWORD`. 넣는 일은 `plugins/withReleaseSigning.js`가 prebuild 때 한다. 속성이 없는 맥(CI 포함)에서는 템플릿의 디버그 키로 빌드되고, 아래 올리기 명령이 그 APK를 올리지 않는다.

빌드 번호(`versionCode`)는 빌드한 시각이다(2026-01-01 00:00 UTC부터 지난 분, `versionCode.js`). 손으로 올리지 않는다.

머지한 뒤 원래 폴더의 main에서 빌드해 맥 서버에 올린다. 폰은 다음에 앱을 켤 때 받아 첫 화면 맨 위 띠로 알린다.

```sh
app/scripts/release-android.sh                                   # 맥 서버의 데이터 폴더로
app/scripts/release-android.sh --data-dir <사본> --allow-loopback   # 시험 서버의 데이터 사본으로(127.0.0.1 .env)
```

- 커밋하지 않은 바뀜이 있으면 멈춘다. 정식 키 서명, 빌드 번호, APK 안의 서버 주소(`127.0.0.1`이면 멈춤), 올라간 것보다 큰 번호를 확인하고, 하나라도 어긋나면 아무것도 쓰지 않는다.
- 이 기능이 들기 전의 앱(디버그 키 서명)은 서명이 달라 업데이트되지 않는다. 그 폰은 앱을 한 번 지우고 정식 키 APK를 `adb install`로 깐다. 폰에 남던 것은 자유 대화의 자막 설정 하나다(연습 기록은 맥에 있다).
- 흐름, 시험 방법, 겪은 문제: `docs/guide/APP_앱_안_업데이트_20261222.md`.
