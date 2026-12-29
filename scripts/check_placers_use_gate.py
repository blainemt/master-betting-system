#!/usr/bin/env python3
"""Refuse new place*.py scripts that do not import place_combo or placer_gate.

Scans research/live_snipe/**/place*.py in night folders on or after the
cutoff (default: nov30_tonight, i.e. 2026-11-30). Existing scripts that
predate the shared entry point are grandfathered and are not edited.
This check is not hooked into the live scanner, the auto-placer, or the
90/90 standing bar.

Exit codes: 0 if every non-grandfathered new placer imports the gate;
1 if any offender is found; 2 on usage/IO errors.

    python3 scripts/check_placers_use_gate.py
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE_SNIPE = ROOT / "research" / "live_snipe"
CUTOFF = date(2026, 11, 30)
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# Existing place*.py on or after the cutoff that we are not allowed to edit.
# Any new place*.py in these folders (or later nights) must import the gate.
GRANDFATHERED = frozenset({
    "research/live_snipe/nov30_tonight/place.py",
    # Dec 1 forced-attempt placers (already run; new scripts must import the gate)
    "research/live_snipe/dec01_today/place.py",
    "research/live_snipe/dec01_hp/place.py",
})

PLACE_NAME = re.compile(r"^place.*\.py$")
NIGHT_PREFIX = re.compile(
    r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)(\d{1,2})",
    re.I,
)
ISO_PREFIX = re.compile(r"^(20\d{2})-(\d{2})-(\d{2})\b")


def folder_date(name: str) -> date | None:
    """Best-effort night date from a live_snipe folder name."""
    iso = ISO_PREFIX.match(name)
    if iso:
        return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    match = NIGHT_PREFIX.match(name)
    if not match:
        return None
    month = MONTHS[match.group(1).lower()]
    day = int(match.group(2))
    try:
        # Season crossing: Oct–Dec belong to 2026, Jan–Sep to 2027,
        # matching the current live_snipe night-folder convention.
        year = 2026 if month >= 10 else 2027
        return date(year, month, day)
    except ValueError:
        return None


def night_date_for(path: Path, root: Path) -> date | None:
    try:
        rel = path.relative_to(root)
    except ValueError:
        return None
    for part in rel.parts[:-1]:
        parsed = folder_date(part)
        if parsed is not None:
            return parsed
    return None


def imports_gate(path: Path) -> bool:
    """True if the file imports scripts.place_combo or scripts.placer_gate."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return False
    wanted_modules = {
        "scripts.place_combo",
        "scripts.placer_gate",
        "place_combo",
        "placer_gate",
    }
    wanted_names = {"place_combo", "placer_gate", "assert_placeable", "check_placeable"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in wanted_modules or alias.name.endswith(".place_combo") or alias.name.endswith(".placer_gate"):
                    return True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod in wanted_modules or mod.endswith(".place_combo") or mod.endswith(".placer_gate"):
                return True
            if any(alias.name in wanted_names for alias in node.names):
                if mod in {"scripts", "scripts.place_combo", "scripts.placer_gate", ""} or mod.endswith("place_combo") or mod.endswith("placer_gate"):
                    return True
    return False


def iter_place_scripts(live_snipe: Path, cutoff: date) -> list[Path]:
    if not live_snipe.is_dir():
        return []
    found = []
    for path in sorted(live_snipe.rglob("place*.py")):
        if not path.is_file() or not PLACE_NAME.match(path.name):
            continue
        when = night_date_for(path, live_snipe)
        if when is None or when < cutoff:
            continue
        found.append(path)
    return found


def is_grandfathered(path: Path, repo: Path, extra: set[str] | None = None) -> bool:
    rel = path.resolve().relative_to(repo.resolve()).as_posix()
    allowed = set(GRANDFATHERED)
    if extra:
        allowed |= extra
    return rel in allowed


def check(
    repo: Path | None = None,
    live_snipe: Path | None = None,
    cutoff: date | None = None,
    grandfathered: set[str] | None = None,
) -> list[Path]:
    """Return new placer scripts that do not import the shared gate."""
    repo = repo or ROOT
    live_snipe = live_snipe or (repo / "research" / "live_snipe")
    cutoff = cutoff or CUTOFF
    offenders = []
    for path in iter_place_scripts(live_snipe, cutoff):
        if is_grandfathered(path, repo, grandfathered):
            continue
        if not imports_gate(path):
            offenders.append(path)
    return offenders


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--cutoff", default="2026-11-30", help="YYYY-MM-DD inclusive")
    args = parser.parse_args(argv)
    try:
        year, month, day = (int(x) for x in args.cutoff.split("-"))
        cutoff = date(year, month, day)
    except ValueError:
        print(f"invalid cutoff: {args.cutoff}", file=sys.stderr)
        return 2
    repo = args.repo.resolve()
    live = repo / "research" / "live_snipe"
    try:
        offenders = check(repo=repo, live_snipe=live, cutoff=cutoff)
    except OSError as exc:
        print(f"check failed: {exc}", file=sys.stderr)
        return 2
    scanned = iter_place_scripts(live, cutoff)
    grand = [p for p in scanned if is_grandfathered(p, repo)]
    print(
        f"checked {len(scanned)} place*.py on or after {cutoff.isoformat()} "
        f"({len(grand)} grandfathered)"
    )
    if not offenders:
        return 0
    print("new placer scripts that do not import place_combo or placer_gate:")
    for path in offenders:
        print(f"  {path.resolve().relative_to(repo).as_posix()}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
