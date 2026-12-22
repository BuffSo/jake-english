"""Publishing a release APK to the server's update folder (spec app-auto-update 「올리기 스크립트」, ADR-0016).

Every check runs before anything is written, so a refused release leaves the folder as it was. The Android tools
are faked by their first word: each returns the text the real tool prints.
"""
import hashlib
import json
import os
import subprocess
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from je_server import app_update
from je_server.app_update import (
    AppLatest,
    ReleaseError,
    Tools,
    apk_badging,
    apk_cert_sha256,
    apk_name,
    bundle_has,
    key_cert_sha256,
    publish,
    read_gradle_props,
    read_latest,
    release,
    server_url,
    update_dir,
)
from je_server.config import DEFAULT_DATA_DIR

URL = "http://203.0.113.7:8787"
STORE_PW = "s3cret-pw"
CERT = "ab:cd:ef:01:23:45:67:89:ab:cd:ef:01:23:45:67:89:ab:cd:ef:01:23:45:67:89:ab:cd:ef:01:23:45:67:89"
CERT_PLAIN = CERT.replace(":", "")
NOW = datetime(2026, 12, 22, 14, 5, 0, tzinfo=timezone(timedelta(hours=9)))
TOOLS = Tools(aapt2="aapt2", apksigner="apksigner", keytool="keytool")
PROPS = {
    "JE_UPLOAD_STORE_FILE": "/keys/upload.p12",
    "JE_UPLOAD_KEY_ALIAS": "jake-english",
    "JE_UPLOAD_STORE_PASSWORD": STORE_PW,
    "JE_UPLOAD_KEY_PASSWORD": STORE_PW,
}


def badging(code: int, name: str = "1.0.0") -> str:
    return (f"package: name='dev.jakeso.english' versionCode='{code}' versionName='{name}' platformBuildVersionName='16'"
            "\nsdkVersion:'24'\nuses-permission: name='android.permission.REQUEST_INSTALL_PACKAGES'\n")


def apksigner_out(cert: str = CERT_PLAIN) -> str:
    return (f"Signer #1 certificate DN: CN=jake-english\nSigner #1 certificate SHA-256 digest: {cert}\n"
            "Signer #1 certificate SHA-1 digest: 0011\n")


def keytool_out(cert: str = CERT.upper()) -> str:
    return ("Alias name: jake-english\nCertificate fingerprints:\n\t SHA1: 00:11\n"
            f"\t SHA256: {cert}\nSignature algorithm name: SHA256withRSA\n")


class FakeRun:
    def __init__(self, **outs):
        self.outs = outs
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str]) -> str:
        self.calls.append(cmd)
        out = self.outs[Path(cmd[0]).name]
        if isinstance(out, Exception):
            raise out
        return out


def fake_run(code: int = 515040, apk_cert: str = CERT_PLAIN, key_cert: str = CERT.upper()) -> FakeRun:
    return FakeRun(aapt2=badging(code), apksigner=apksigner_out(apk_cert), keytool=keytool_out(key_cert))


def make_apk(path: Path, bundle: str = f'var a="{URL}";') -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", b"\x03\x00")
        z.writestr("assets/index.android.bundle", bundle.encode())
    return path


@pytest.fixture
def apk(tmp_path):
    return make_apk(tmp_path / "app-release.apk")


@pytest.fixture
def env_file(tmp_path):
    p = tmp_path / ".env"
    p.write_text(f"# app settings\nEXPO_PUBLIC_SERVER_URL={URL}\nEXPO_PUBLIC_TOKEN=abc\n", encoding="utf-8")
    return p


@pytest.fixture
def folder(tmp_path):
    return update_dir(tmp_path / "data")


def do_release(apk, folder, env_file, run=None, props=PROPS, expect=515040, allow_loopback=False):
    return release(apk, expect, "d09316a", folder, props, env_file, run or fake_run(), TOOLS, allow_loopback, NOW)


def test_badging_parses(tmp_path):
    assert apk_badging(tmp_path / "a.apk", FakeRun(aapt2=badging(511505, "1.2.0")), "aapt2") == (511505, "1.2.0")


def test_badging_without_version_fails(tmp_path):
    with pytest.raises(ReleaseError):
        apk_badging(tmp_path / "a.apk", FakeRun(aapt2="sdkVersion:'24'\n"), "aapt2")


def test_cert_lines_normalised(tmp_path):
    v2 = FakeRun(apksigner=f"V2 Signer: certificate SHA-256 digest: {CERT.upper()}\n")
    assert apk_cert_sha256(tmp_path / "a.apk", v2, "apksigner") == CERT_PLAIN
    assert apk_cert_sha256(tmp_path / "a.apk", FakeRun(apksigner=apksigner_out()), "apksigner") == CERT_PLAIN
    assert key_cert_sha256(PROPS, FakeRun(keytool=keytool_out()), "keytool") == CERT_PLAIN


def test_keytool_gets_the_store_and_alias():
    run = FakeRun(keytool=keytool_out())
    key_cert_sha256(PROPS, run, "keytool")
    cmd = run.calls[0]
    assert cmd[cmd.index("-keystore") + 1] == PROPS["JE_UPLOAD_STORE_FILE"]
    assert cmd[cmd.index("-alias") + 1] == PROPS["JE_UPLOAD_KEY_ALIAS"]


def test_keytool_failure_hides_password():
    err = subprocess.CalledProcessError(1, ["keytool", "-storepass", STORE_PW], output=f"bad {STORE_PW}")
    with pytest.raises(ReleaseError) as e:
        key_cert_sha256(PROPS, FakeRun(keytool=err), "keytool")
    assert STORE_PW not in str(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


def test_read_gradle_props(tmp_path):
    p = tmp_path / "gradle.properties"
    p.write_text("# comment\norg.gradle.jvmargs=-Xmx4g\n\nJE_UPLOAD_KEY_ALIAS = jake-english\nbroken line\n",
                 encoding="utf-8")
    assert read_gradle_props(p) == {"org.gradle.jvmargs": "-Xmx4g", "JE_UPLOAD_KEY_ALIAS": "jake-english"}
    assert read_gradle_props(tmp_path / "missing") == {}


def test_server_url(env_file, tmp_path):
    assert server_url(env_file) == URL
    with pytest.raises(ReleaseError):
        server_url(tmp_path / "none.env")


def test_bundle_has(apk, tmp_path):
    assert bundle_has(apk, URL)
    assert not bundle_has(apk, "http://127.0.0.1:8787")
    plain = tmp_path / "plain.apk"
    with zipfile.ZipFile(plain, "w") as z:
        z.writestr("AndroidManifest.xml", b"")
    assert not bundle_has(plain, URL)


def test_release_happy_path(apk, folder, env_file):
    latest = do_release(apk, folder, env_file)
    data = apk.read_bytes()
    assert latest == AppLatest(versionCode=515040, version="1.0.0", builtAt="2026-12-22T14:05:00+09:00",
                               sizeBytes=len(data), md5=hashlib.md5(data).hexdigest(), commit="d09316a")
    assert (folder / apk_name(515040)).read_bytes() == data
    assert json.loads((folder / "latest.json").read_text(encoding="utf-8")) == latest.model_dump()
    assert read_latest(folder) == latest


def test_release_newer_than_published(apk, folder, env_file):
    do_release(apk, folder, env_file)
    latest = do_release(apk, folder, env_file, run=fake_run(515041), expect=515041)
    assert read_latest(folder) == latest
    assert sorted(p.name for p in folder.glob("*.apk")) == [apk_name(515041)]


def _published(folder, env_file, apk):
    do_release(apk, folder, env_file)
    return {p.name: p.read_bytes() for p in folder.iterdir() if p.name != ".lock"}


REFUSED = {
    "no props": dict(props={k: v for k, v in PROPS.items() if k != "JE_UPLOAD_KEY_PASSWORD"}),
    "empty prop": dict(props={**PROPS, "JE_UPLOAD_STORE_FILE": ""}),
    "versionCode differs": dict(run=fake_run(515099)),
    "cert differs": dict(run=fake_run(apk_cert="00" * 32)),
    "older than published": dict(run=fake_run(515030), expect=515030),
    "same as published": dict(run=fake_run(515040), expect=515040),
}


@pytest.mark.parametrize("case", list(REFUSED))
def test_release_refused_keeps_folder(apk, folder, env_file, tmp_path, case):
    before = _published(folder, env_file, make_apk(tmp_path / "first.apk"))
    with pytest.raises(ReleaseError):
        do_release(apk, folder, env_file, **REFUSED[case])
    assert {p.name: p.read_bytes() for p in folder.iterdir() if p.name != ".lock"} == before


@pytest.mark.parametrize("url", ["http://127.0.0.1:8787", "http://localhost:8787", "http://[::1]:8787"])
def test_release_refuses_loopback_server(tmp_path, folder, url):
    env = tmp_path / "loop.env"
    env.write_text(f"EXPO_PUBLIC_SERVER_URL={url}\n", encoding="utf-8")
    apk = make_apk(tmp_path / "loop.apk", f'"{url}"')
    with pytest.raises(ReleaseError):
        do_release(apk, folder, env)
    assert not folder.exists()


def test_release_refuses_bundle_without_server(tmp_path, folder, env_file):
    apk = make_apk(tmp_path / "other.apk", 'var a="http://198.51.100.1:8787";')
    with pytest.raises(ReleaseError):
        do_release(apk, folder, env_file)
    assert not folder.exists()


def test_allow_loopback_only_for_other_folder(tmp_path, folder):
    env = tmp_path / "loop.env"
    env.write_text("EXPO_PUBLIC_SERVER_URL=http://127.0.0.1:8787\n", encoding="utf-8")
    apk = make_apk(tmp_path / "loop.apk", '"http://127.0.0.1:8787"')
    assert do_release(apk, folder, env, allow_loopback=True).versionCode == 515040
    live = update_dir(Path(DEFAULT_DATA_DIR).expanduser())
    with pytest.raises(ReleaseError):
        release(apk, 515040, "d09316a", live, PROPS, env, fake_run(), TOOLS, True, NOW)


def test_publish_removes_older_apk_and_tmp(apk, folder):
    folder.mkdir(parents=True)
    (folder / apk_name(1)).write_bytes(b"old")
    (folder / "latest.json.tmp").write_text("{", encoding="utf-8")
    (folder / "jake-english-2.apk.tmp").write_bytes(b"half")
    (folder / "notes.txt").write_text("keep", encoding="utf-8")
    latest = AppLatest(versionCode=3, version="1.0.0", builtAt="x", sizeBytes=1, md5="0" * 32, commit="c")
    publish(apk, latest, folder)
    assert sorted(p.name for p in folder.iterdir()) == [".lock", apk_name(3), "latest.json", "notes.txt"]


def test_publish_writes_apk_before_manifest(apk, folder, monkeypatch):
    order: list[str] = []
    real = os.replace

    def spy(src, dst):
        order.append(Path(dst).name)
        real(src, dst)

    monkeypatch.setattr(app_update.os, "replace", spy)
    latest = AppLatest(versionCode=3, version="1.0.0", builtAt="x", sizeBytes=1, md5="0" * 32, commit="c")
    publish(apk, latest, folder)
    assert order == [apk_name(3), "latest.json"]
