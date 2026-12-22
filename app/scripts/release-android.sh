#!/usr/bin/env bash
# Build the release APK and put it on the Mac server, so phones update in the app (spec app-auto-update, ADR-0016).
# Run from the original folder's main after merging a PR that changed app/ (AGENTS.md, the card's clean-up).
#
#   app/scripts/release-android.sh                      # the live server's data folder
#   app/scripts/release-android.sh --data-dir D --allow-loopback   # a test server's data copy (127.0.0.1 .env)
#
# Extra arguments go to `python -m je_server.app_update publish`, which checks the APK (versionCode, release key,
# server address, newer than published) and writes nothing when a check fails.
# No `head` or `grep -q` after a pipe: with pipefail an early exit there fails the whole line.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  echo "올리지 않았다: 커밋하지 않은 바뀜이 있다 (git status). 커밋한 것만 빌드해 올린다." >&2
  exit 1
fi

# the live server (no --data-dir) gets only what is merged: a worktree has server/.env copied in, so a feature
# branch would otherwise pass every check and reach phones before review
DATA_DIR_GIVEN=0
for arg in "$@"; do
  if [[ "$arg" == --data-dir || "$arg" == --data-dir=* ]]; then DATA_DIR_GIVEN=1; fi
done
if [[ "$DATA_DIR_GIVEN" == 0 ]]; then
  BRANCH="$(git rev-parse --abbrev-ref HEAD)"
  if [[ "$BRANCH" != main ]]; then
    echo "올리지 않았다: 실제 서버에는 main만 올린다 (지금 $BRANCH). 시험 서버는 --data-dir를 준다." >&2
    exit 1
  fi
  if [[ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ]]; then
    echo "올리지 않았다: main이 origin/main과 다르다. 머지한 것을 fast-forward한 뒤 올린다." >&2
    exit 1
  fi
fi

# java_home on its own line: inside "${JAVA_HOME:-$(...)}" its failure would not stop set -e
if [[ -z "${JAVA_HOME:-}" ]]; then
  JAVA_HOME="$(/usr/libexec/java_home -v 17)"
fi
export JAVA_HOME
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"

OUT_DIR="android/app/build/outputs/apk/release"
rm -rf "./${OUT_DIR:?}"

# the packages main's package-lock.json names: the original folder's node_modules may predate a merged dependency,
# and a stale one fails the bundle or builds the old version of a package
npm ci
npx expo prebuild -p android --no-install

VERSION_CODE="$(awk '$1 == "versionCode" && $2 ~ /^[0-9]+$/ { print $2; exit }' android/app/build.gradle)"
if [[ -z "$VERSION_CODE" ]]; then
  echo "올리지 않았다: android/app/build.gradle에서 versionCode를 읽지 못했다" >&2
  exit 1
fi
echo "versionCode $VERSION_CODE 빌드"

(cd android && ./gradlew assembleRelease -PreactNativeArchitectures=arm64-v8a)

# from server/: je_server is not an installed package, python finds it in the folder it runs from
COMMIT="$(git rev-parse --short HEAD)"
cd ../server
uv run python -m je_server.app_update publish \
  --apk "$APP_DIR/$OUT_DIR/app-release.apk" \
  --expect-version-code "$VERSION_CODE" \
  --commit "$COMMIT" \
  "$@"
