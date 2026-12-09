"""
The API description the frontend's TypeScript types are generated from
(ui/openapi.json) must match the API: a model or route changed in Python
fails here until the file and the types are regenerated.
"""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "export_openapi", ROOT / "scripts" / "export_openapi.py"
)
export_openapi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(export_openapi)


def test_the_frontends_api_description_is_up_to_date():
    current = (ROOT / "ui" / "openapi.json").read_text(encoding="utf-8")
    assert current == export_openapi.openapi_text(), (
        "ui/openapi.json is out of date: run `python scripts/export_openapi.py`, "
        "then `npm run generate:api` in ui/"
    )
