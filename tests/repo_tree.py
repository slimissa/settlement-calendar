"""Build a small, valid repository from the valid fixtures and invented snapshots."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from built_format import BUILT, compact, read_full

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "calendars"
COMPLETE = "calendars/ZZ-INVENTED-SYSTEM.json"
MINIMAL = "calendars/ZZAA.json"
EMPTY_BLOCK = "<!-- facts:start -->\n<!-- facts:end -->\n"


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def built_calendar(root: Path, identity: str) -> Any:
    """One calendar of the built file, in its full form."""
    (found,) = [c for c in read_full(root)["calendars"] if c["calendar_id"] == identity]
    return found


def snapshot(root: Path, name: str, key: str, statuses: dict[str, str], **more: Any) -> None:
    """One entry per code. more holds fields that every entry has."""
    codes = [{key: code, "status": status, **more} for code, status in statuses.items()]
    write(root / f"tools/{name}_snapshot.json", {"codes": codes})


def build(root: Path) -> Path:
    """Two invented calendars, and the files the tools read beside them."""
    (root / "calendars").mkdir(parents=True)
    (root / "tools").mkdir()
    for name in ("schema.json", "schema/built.schema.json", "tools/registry_meta.json"):
        (root / name).parent.mkdir(exist_ok=True)
        shutil.copy(ROOT / name, root / name)
    (root / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    write(root / "tools/prediction_exceptions.json", {"exceptions": []})
    write(root / "tools/reference_comparisons.json", {"comment": "None.", "comparisons": []})
    (root / "tests/ground_truth").mkdir(parents=True)
    shutil.copy(FIXTURES / "complete.json", root / COMPLETE)
    shutil.copy(FIXTURES / "minimal.json", root / MINIMAL)
    write(root / BUILT, compact(read(FIXTURES / "registry.json")))
    snapshot(root, "iso4217", "code", {"QAA": "active", "QBB": "active", "QCC": "withdrawn"},
             classification="circulating")
    countries = {"EU": "exceptionally-reserved", "ZW": "withdrawn", "ZZ": "officially-assigned"}
    snapshot(root, "iso3166", "alpha_2", countries)
    mics = {"QQAA": "ACTIVE", "QQBB": "UPDATED", "QQCC": "EXPIRED"}
    snapshot(root, "iso10383", "mic", mics)
    write(root / "tools/fpml/business_center.json", {"codes": ["ZZAA", "ZZBB"]})
    vendored = (root / "tools/iso4217_snapshot.json").read_bytes()
    write(root / "tools/iso4217_snapshot.meta.json", {"meta": {
        "source": "iso4217", "source_version": "1.0.0", "vendored_at": "2050-01-02",
        "review_by": "2050-03-01", "source_url": "https://example.org/iso4217.json",
        "snapshot_sha256": hashlib.sha256(vendored).hexdigest(),
    }})
    write(root / "tools/sentinel_gates.json", {"gates": [{"id": "one"}, {"id": "two"}]})
    (root / "README.md").write_text(f"# Test\n\n{EMPTY_BLOCK}", encoding="utf-8")
    return root


def git(root: Path, *args: str) -> str:
    """Run git in a folder, away from the configuration of the machine."""
    environment = {"PATH": os.environ["PATH"], "HOME": str(root), "GIT_CONFIG_NOSYSTEM": "1"}
    command = ["git", "-C", str(root), *args]
    done = subprocess.run(command, capture_output=True, text=True, env=environment, check=True)
    return done.stdout


def write_texts(root: Path, texts: dict[str, str]) -> Path:
    """A git repository that holds these files, none of them committed."""
    for name, text in texts.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    git(root, "init", "--quiet", "--initial-branch=main")
    return root
