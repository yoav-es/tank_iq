"""
Set the TankIQ version everywhere it is written down.

    python scripts/bump_version.py 2.1.0

Every commit carries its own semantic version (MAJOR.MINOR.PATCH):
    - MAJOR: a change that breaks existing clients or data;
    - MINOR: a new feature;
    - PATCH: a fix, documentation, tests or tooling.

The version lives in pyproject.toml, app/__init__.py (the API reports it at
/health and in its docs) and ui/package.json with its lock file (the footer
shows it). tests/test_version.py fails when they disagree. After running this,
add a "## [X.Y.Z] - date" section to CHANGELOG.md, commit with a message that
starts with "vX.Y.Z:" and tag the commit vX.Y.Z.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _replace_once(path: Path, pattern: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8")
    new_text, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Version not found in {path}")
    path.write_text(new_text, encoding="utf-8", newline="")


def _set_json_version(path: Path, version: str, lock: bool = False) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["version"] = version
    if lock:
        data["packages"][""]["version"] = version
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not SEMVER.match(argv[0]):
        print(__doc__)
        return 2
    version = argv[0]
    _replace_once(ROOT / "pyproject.toml", r'^version = "[^"]*"', f'version = "{version}"')
    _replace_once(
        ROOT / "app" / "__init__.py", r'^__version__ = "[^"]*"', f'__version__ = "{version}"'
    )
    _set_json_version(ROOT / "ui" / "package.json", version)
    _set_json_version(ROOT / "ui" / "package-lock.json", version, lock=True)
    print(f"Version set to {version}.")
    print(f"Next: CHANGELOG section, commit 'v{version}: ...', tag v{version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
