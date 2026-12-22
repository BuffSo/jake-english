"""The app's newest version and its APK, kept in the server's data folder (spec app-auto-update, ADR-0016).

`<data dir>/app-update/latest.json` says which version is newest; `jake-english-<versionCode>.apk` beside it is that
version. The phone asks for the APK by the number it read in the manifest, so a manifest read while a new version is
being published never leads to a different file.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import DEFAULT_DATA_DIR, read_env_file

log = logging.getLogger("je_server")

UPDATE_DIR = "app-update"
LATEST = "latest.json"


class AppLatest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    versionCode: int = Field(ge=1)
    version: str
    builtAt: str
    sizeBytes: int = Field(ge=1)
    md5: str = Field(pattern=r"^[0-9a-f]{32}$")
    commit: str


def update_dir(data_dir: Path) -> Path:
    return data_dir / UPDATE_DIR


def apk_name(version_code: int) -> str:
    return f"jake-english-{version_code}.apk"


def read_latest(folder: Path) -> AppLatest | None:
    """None when nothing was published; a broken file is logged and treated the same, so the app stays quiet."""
    path = folder / LATEST
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as e:
        log.warning("app update: cannot read %s: %s", LATEST, e)
        return None
    try:
        return AppLatest.model_validate(json.loads(text))
    except (ValueError, ValidationError) as e:
        log.warning("app update: %s is broken: %s", LATEST, str(e).splitlines()[0])
        return None


# ---- publishing (run on the Mac after a merge: app/scripts/release-android.sh) ----

Run = Callable[[list[str]], str]
"""Runs a command and returns its stdout; raises subprocess.CalledProcessError when it fails."""

KEY_PROPS = ("JE_UPLOAD_STORE_FILE", "JE_UPLOAD_KEY_ALIAS", "JE_UPLOAD_STORE_PASSWORD", "JE_UPLOAD_KEY_PASSWORD")
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
BUNDLE = "assets/index.android.bundle"
APK_FILE = re.compile(r"^jake-english-\d+\.apk$")


class ReleaseError(Exception):
    """Why a release was not published, in words for the person running the script."""


@dataclass(frozen=True)
class Tools:
    aapt2: str
    apksigner: str
    keytool: str


def _run(run: Run, cmd: list[str], what: str) -> str:
    try:
        return run(cmd)
    except (subprocess.CalledProcessError, OSError) as e:
        code = getattr(e, "returncode", None)
        # from None: the command line may hold the key store password, so neither it nor the tool's output is shown
        raise ReleaseError(f"{what}: {Path(cmd[0]).name}가 실패했다 (종료 코드 {code})") from None


def apk_badging(apk: Path, run: Run, aapt2: str) -> tuple[int, str]:
    out = _run(run, [aapt2, "dump", "badging", str(apk)], "APK 버전을 읽지 못했다")
    code = re.search(r"versionCode='(\d+)'", out)
    name = re.search(r"versionName='([^']*)'", out)
    if not code or not name:
        raise ReleaseError("APK 버전을 읽지 못했다: aapt2 출력에 versionCode나 versionName이 없다")
    return int(code.group(1)), name.group(1)


def _digest(line: str) -> str:
    return line.split()[-1].replace(":", "").lower()


def apk_cert_sha256(apk: Path, run: Run, apksigner: str) -> str:
    out = _run(run, [apksigner, "verify", "--print-certs", str(apk)], "APK 서명을 읽지 못했다")
    for line in out.splitlines():
        if "certificate SHA-256 digest:" in line:
            return _digest(line)
    raise ReleaseError("APK 서명을 읽지 못했다: apksigner 출력에 SHA-256 줄이 없다")


def key_cert_sha256(props: Mapping[str, str], run: Run, keytool: str) -> str:
    cmd = [keytool, "-list", "-v", "-keystore", props["JE_UPLOAD_STORE_FILE"],
           "-storepass", props["JE_UPLOAD_STORE_PASSWORD"], "-alias", props["JE_UPLOAD_KEY_ALIAS"]]
    out = _run(run, cmd, "정식 키의 인증서를 읽지 못했다")
    for line in out.splitlines():
        if line.strip().startswith("SHA256:"):
            return _digest(line)
    raise ReleaseError("정식 키의 인증서를 읽지 못했다: keytool 출력에 SHA256 줄이 없다")


def read_gradle_props(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def server_url(env_file: Path) -> str:
    url = read_env_file(env_file).get("EXPO_PUBLIC_SERVER_URL", "")
    if not url:
        raise ReleaseError(f"{env_file.name}에 EXPO_PUBLIC_SERVER_URL이 없다")
    return url


def bundle_has(apk: Path, text: str) -> bool:
    """Is `text` in the APK's JavaScript bundle (the app reads the server address from there)?"""
    try:
        with zipfile.ZipFile(apk) as z:
            return text.encode() in z.read(BUNDLE)
    except (KeyError, zipfile.BadZipFile):
        return False


def _write_then_replace(dst: Path, write: Callable[[Path], None]) -> None:
    tmp = dst.with_name(dst.name + ".tmp")
    write(tmp)
    os.replace(tmp, dst)


def publish(apk: Path, latest: AppLatest, folder: Path) -> None:
    """Write the APK first and the manifest second, each under a temporary name: a phone reading the old manifest
    meanwhile finds its own APK, and one reading the new manifest finds the new APK already whole."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        name = apk_name(latest.versionCode)
        _write_then_replace(folder / name, lambda tmp: shutil.copyfile(apk, tmp))
        _write_then_replace(folder / LATEST,
                            lambda tmp: tmp.write_text(json.dumps(latest.model_dump()), encoding="utf-8"))
        for p in folder.iterdir():
            if p.name.endswith(".tmp") or (APK_FILE.match(p.name) and p.name != name):
                p.unlink(missing_ok=True)


def _same_dir(a: Path, b: Path) -> bool:
    return a.expanduser().resolve() == b.expanduser().resolve()


def release(apk: Path, expect_code: int, commit: str, folder: Path, props: Mapping[str, str], env_file: Path,
            run: Run, tools: Tools, allow_loopback: bool, now: datetime) -> AppLatest:
    """Check the release APK, then publish it. Every check runs before anything is written."""
    missing = [k for k in KEY_PROPS if not props.get(k)]
    if missing:
        raise ReleaseError(f"정식 키 설정이 없어 올리지 않는다 (gradle 속성 {', '.join(missing)})")
    code, version = apk_badging(apk, run, tools.aapt2)
    if code != expect_code:
        raise ReleaseError(f"APK의 versionCode {code}가 이번 빌드의 {expect_code}와 다르다")
    if apk_cert_sha256(apk, run, tools.apksigner) != key_cert_sha256(props, run, tools.keytool):
        raise ReleaseError("APK가 정식 키로 서명되지 않았다 (디버그 키로 빌드됐을 수 있다)")
    url = server_url(env_file)
    if allow_loopback:
        if _same_dir(folder, update_dir(Path(DEFAULT_DATA_DIR))):
            raise ReleaseError("--allow-loopback은 시험 서버의 데이터 사본에만 쓴다 (기본 데이터 폴더다)")
    elif (urlsplit(url).hostname or "") in LOOPBACK:
        raise ReleaseError(f"서버 주소가 {url}이다: USB 시험용 주소로 만든 APK는 올리지 않는다")
    if not bundle_has(apk, url):
        raise ReleaseError(f"APK 안에 서버 주소 {url}가 없다 (다른 .env로 빌드됐다)")
    current = read_latest(folder)
    if current is not None and code <= current.versionCode:
        raise ReleaseError(f"versionCode {code}가 올라가 있는 {current.versionCode}보다 크지 않다")
    data = apk.read_bytes()
    latest = AppLatest(versionCode=code, version=version, builtAt=now.isoformat(timespec="seconds"),
                       sizeBytes=len(data), md5=hashlib.md5(data).hexdigest(), commit=commit)
    publish(apk, latest, folder)
    return latest


def _version_key(name: str) -> tuple[int, ...]:
    return tuple(int(x) if x.isdigit() else -1 for x in name.split("."))


def find_tools(env: Mapping[str, str]) -> Tools:
    sdk = Path(env.get("ANDROID_HOME") or Path.home() / "Library/Android/sdk")
    versions = sorted((p for p in (sdk / "build-tools").glob("*") if p.is_dir()), key=lambda p: _version_key(p.name))
    if not versions:
        raise ReleaseError(f"Android build-tools가 없다 ({sdk}/build-tools)")
    java = env.get("JAVA_HOME")
    keytool = str(Path(java) / "bin" / "keytool") if java else (shutil.which("keytool") or "keytool")
    return Tools(aapt2=str(versions[-1] / "aapt2"), apksigner=str(versions[-1] / "apksigner"), keytool=keytool)


def _subprocess_run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def main(argv: list[str] | None = None) -> int:
    from .config import REPO_DIR, load_settings

    ap = argparse.ArgumentParser(prog="python -m je_server.app_update")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pub = sub.add_parser("publish", help="check a release APK and put it on the server")
    pub.add_argument("--apk", type=Path, required=True)
    pub.add_argument("--expect-version-code", type=int, required=True)
    pub.add_argument("--commit", required=True)
    pub.add_argument("--data-dir", type=Path, help="the server's data folder (default: the server's settings)")
    pub.add_argument("--allow-loopback", action="store_true",
                     help="allow a 127.0.0.1 server address; only for a test server's data copy")
    args = ap.parse_args(argv)
    try:
        try:
            live: Path | None = load_settings().data_dir
        except ValueError:
            live = None  # no server settings here (a worktree without server/.env): only --data-dir works
        data_dir = args.data_dir or live
        if data_dir is None:
            raise ReleaseError("서버 설정(server/.env)을 읽지 못했다. --data-dir로 데이터 폴더를 준다")
        if args.allow_loopback and live is not None and _same_dir(data_dir, live):
            raise ReleaseError("--allow-loopback은 시험 서버의 데이터 사본에만 쓴다 (서버의 데이터 폴더다)")
        props = read_gradle_props(Path.home() / ".gradle" / "gradle.properties")
        latest = release(args.apk, args.expect_version_code, args.commit, update_dir(data_dir), props,
                         REPO_DIR / "app" / ".env", _subprocess_run, find_tools(os.environ), args.allow_loopback,
                         datetime.now().astimezone())
    except (ReleaseError, ValueError) as e:
        print(f"올리지 않았다: {e}", file=sys.stderr)
        return 1
    print(f"올렸다: versionCode {latest.versionCode}, {latest.sizeBytes} bytes, md5 {latest.md5}, "
          f"builtAt {latest.builtAt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
