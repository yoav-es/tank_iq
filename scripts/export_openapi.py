# scripts/export_openapi.py
"""
Write the API's OpenAPI description to ui/openapi.json.

    python scripts/export_openapi.py          # write it
    python scripts/export_openapi.py --check  # fail if the file is out of date (CI)

FastAPI builds the description from the routes and the Pydantic models (it is
what /docs shows). The frontend's TypeScript types are generated from this
file (`npm run generate:api` in ui/), so the two sides cannot drift apart: a
model changed in Python changes the file, and CI fails until the types are
regenerated and the frontend compiles against them.

No server or database is needed: the app is built in memory.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.server import create_app  # noqa: E402

TARGET = ROOT / "ui" / "openapi.json"


def openapi_text() -> str:
    app = create_app(Settings(database_url="sqlite://", auto_migrate=False))
    # Sorted keys and a fixed layout: the file only changes when the API does
    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    text = openapi_text()
    if "--check" in sys.argv:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
            print(
                "ui/openapi.json is out of date: run `python scripts/export_openapi.py`, "
                "then `npm run generate:api` in ui/.",
                file=sys.stderr,
            )
            return 1
        print("ui/openapi.json is up to date.")
        return 0
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {TARGET.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
