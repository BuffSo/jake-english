"""The app's newest version and its APK, kept in the server's data folder (spec app-auto-update, ADR-0016).

`<data dir>/app-update/latest.json` says which version is newest; `jake-english-<versionCode>.apk` beside it is that
version. The phone asks for the APK by the number it read in the manifest, so a manifest read while a new version is
being published never leads to a different file.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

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
