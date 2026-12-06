"""The version is written in several files; they must agree (see scripts/bump_version.py)."""

import json
import tomllib
from pathlib import Path

from app import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_the_same_everywhere():
    with open(ROOT / "pyproject.toml", "rb") as file:
        pyproject = tomllib.load(file)["project"]["version"]
    package = json.loads((ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "ui" / "package-lock.json").read_text(encoding="utf-8"))

    assert pyproject == __version__
    assert package["version"] == __version__
    assert lock["version"] == lock["packages"][""]["version"] == __version__


def test_health_reports_the_version(anon_client):
    assert anon_client.get("/health").json() == {"status": "ok", "version": __version__}


def test_api_docs_report_the_version(app):
    assert app.version == __version__
