"""The server hands the app its newest version and that version's APK (spec app-auto-update 「맥 서버」, ADR-0016).

Both routes sit behind the token like every other route. A missing or broken `latest.json` is a 404 so an app on an
old server, or a half-written file, stays quiet; the APK is asked for by its versionCode so a manifest read during an
upload never points at a different file.
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from je_server.app import create_app
from je_server.app_update import UPDATE_DIR, AppLatest, apk_name, read_latest, update_dir

CONTRACT = Path(__file__).resolve().parents[2] / "contract"
EXAMPLE = json.loads((CONTRACT / "app-latest.json").read_text(encoding="utf-8"))
APK = b"PK\x03\x04 not really an apk"


@pytest.fixture
def folder(settings):
    f = update_dir(settings.data_dir)
    f.mkdir(parents=True)
    return f


@pytest.fixture
def client(settings, auth):
    with TestClient(create_app(settings, None), headers=auth) as c:
        yield c


@pytest.fixture
def anon(settings):
    with TestClient(create_app(settings, None)) as c:
        yield c


def test_update_dir_and_apk_name(tmp_path):
    assert update_dir(tmp_path) == tmp_path / UPDATE_DIR == tmp_path / "app-update"
    assert apk_name(515040) == "jake-english-515040.apk"


def test_contract_example_matches_model():
    assert AppLatest.model_validate(EXAMPLE).model_dump() == EXAMPLE


def test_latest_needs_token(anon, folder):
    (folder / "latest.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
    assert anon.get("/app-update/latest").status_code == 401


def test_apk_needs_token(anon, folder):
    (folder / apk_name(515040)).write_bytes(APK)
    assert anon.get("/app-update/apk/515040").status_code == 401


def test_latest_missing_is_404(client, settings):
    r = client.get("/app-update/latest")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


BROKEN = [
    "{",
    json.dumps({**EXAMPLE, "versionCode": 0}),
    json.dumps({k: v for k, v in EXAMPLE.items() if k != "md5"}),
    json.dumps({**EXAMPLE, "notes": "extra key"}),
    json.dumps({**EXAMPLE, "md5": "ABC"}),
]


@pytest.mark.parametrize("text", BROKEN)
def test_latest_broken_is_404(client, folder, text, caplog):
    (folder / "latest.json").write_text(text, encoding="utf-8")
    with caplog.at_level("WARNING", logger="je_server"):
        r = client.get("/app-update/latest")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"
    assert any("latest.json" in m for m in caplog.messages)


def test_read_latest_missing_is_none(tmp_path):
    assert read_latest(tmp_path) is None


def test_latest_returns_manifest(client, folder):
    (folder / "latest.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
    r = client.get("/app-update/latest")
    assert r.status_code == 200
    assert r.json() == EXAMPLE


def test_latest_read_each_request(client, folder):
    # publishing must not need a server restart
    (folder / "latest.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
    assert client.get("/app-update/latest").json()["versionCode"] == EXAMPLE["versionCode"]
    (folder / "latest.json").write_text(json.dumps({**EXAMPLE, "versionCode": EXAMPLE["versionCode"] + 1}),
                                        encoding="utf-8")
    assert client.get("/app-update/latest").json()["versionCode"] == EXAMPLE["versionCode"] + 1


def test_apk_served(client, folder):
    (folder / apk_name(515040)).write_bytes(APK)
    r = client.get("/app-update/apk/515040")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/vnd.android.package-archive"
    assert r.content == APK


def test_apk_missing_is_404(client, folder):
    (folder / apk_name(515040)).write_bytes(APK)
    r = client.get("/app-update/apk/515041")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


def test_apk_very_long_number_is_refused_not_500(client, folder):
    # a 300-digit number made Path.is_file() raise "File name too long" (a 500)
    r = client.get("/app-update/apk/" + "9" * 300)
    assert r.status_code in (404, 422)


@pytest.mark.parametrize("path", ["..%2Flatest.json", "../latest.json", "abc", "0", "-1", "1.5"])
def test_apk_rejects_non_number(client, folder, path):
    (folder / "latest.json").write_text(json.dumps(EXAMPLE), encoding="utf-8")
    r = client.get(f"/app-update/apk/{path}")
    assert r.status_code != 200
    assert b"versionCode" not in r.content
