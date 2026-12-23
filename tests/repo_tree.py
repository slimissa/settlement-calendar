"""Build a small, valid repository from the valid fixtures and invented snapshots."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "calendars"
COMPLETE = "calendars/ZZ-INVENTED-SYSTEM.json"
MINIMAL = "calendars/ZZAA.json"


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build(root: Path) -> Path:
    """Two invented calendars, and the files the tools read beside them."""
    (root / "calendars").mkdir(parents=True)
    (root / "tools").mkdir()
    for name in ("schema.json", "VERSION", "tools/registry_meta.json"):
        shutil.copy(ROOT / name, root / name)
    shutil.copy(FIXTURES / "complete.json", root / COMPLETE)
    shutil.copy(FIXTURES / "minimal.json", root / MINIMAL)
    shutil.copy(FIXTURES / "registry.json", root / "settlement_calendar.json")
    return root
