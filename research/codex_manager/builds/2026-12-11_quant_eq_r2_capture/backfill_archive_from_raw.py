#!/usr/bin/env python3
"""Non-destructive raw-snapshot backfill for quant_eq_r2 (pre-look, zero outcomes read).

Verifies frozen asof_archiver.sha256, reads raw data/*.jsonl skipping malformed JSON lines,
replays the exact frozen qeq_r2_incumbent_v0 math per original pre-tip snapshot timestamp,
and writes ONLY missing (contract_id, side, decision_at) rows into archive_backfill/<date>.jsonl.
Never edits data/*.jsonl, archive/*.jsonl, or asof_archiver.py.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")
sys.path.insert(0, str(HERE))
import asof_archiver as aa  # noqa: E402


def verify_archiver_sha() -> str:
    sha_line = (HERE / "asof_archiver.sha256").read_text().strip()
    expected = sha_line.split()[0]
    actual = hashlib.sha256((HERE / "asof_archiver.py").read_bytes()).hexdigest()
    if actual != expected:
        raise RuntimeError(f"asof_archiver.py sha256 mismatch: expected {expected}, got {actual}")
    return actual


def compute_snapshot_records(snap: list[dict], captured_at: str, start_date=None) -> list[dict]:
    """Exact mirror of frozen asof_archiver.archive() logic for one captured_at snapshot."""
    start = aa.START if start_date is None else start_date
    ladders: dict[tuple[str, str, str], list[dict]] = {}
    for r in snap:
        if r.get("series", "").endswith("TEAMTOTAL"):
            key = r["event_ticker"].split("-", 1)[1]
            ladders.setdefault((r["series"], key, aa.team(r)), []).append(r)
    mains = {k: aa.main_line(v) for k, v in ladders.items()}
    cap_ts = aa.ts(captured_at)
    out: list[dict] = []
    for r in snap:
        occ = r.get("occurrence_datetime")
        series = r.get("series")
        if not occ or series not in aa.SPORT:
            continue
        tip = aa.ts(occ)
        mins = (tip - cap_ts).total_seconds() / 60.0
        tdate = tip.astimezone(PT).date()
        if tdate < start or not (3.0 <= mins <= 90.0):
            continue
        sport = aa.SPORT[series]
        key = r["event_ticker"].split("-", 1)[1]
        t = aa.team(r)
        s = aa.f(r.get("floor_strike"))
        if s is None:
            continue
        if series == "KXNHLSPREAD":
            teams = [k[2] for k in mains if k[0] == "KXNHLTEAMTOTAL" and k[1] == key and mains[k] is not None]
            opp = [x for x in teams if x != t]
            lt = mains.get(("KXNHLTEAMTOTAL", key, t))
            if lt is None or len(opp) != 1:
                continue
            lo = mains[("KXNHLTEAMTOTAL", key, opp[0])]
            a, b = aa.pois_pmf(lt + 1 / 6), aa.pois_pmf(lo + 1 / 6)
            p_yes = sum(a[i] * b[j] for i in range(25) for j in range(25) if i - j > s)
            main = None
            mtype = "nhl_spread"
        else:
            main = mains.get((series, key, t))
            if main is None:
                continue
            p_yes = (
                aa.pois_sf(main + 1 / 6, s)
                if sport == "nhl"
                else 0.5 * math.erfc((s - main) / (aa.SIGMA[sport] * math.sqrt(2)))
            )
            mtype = "team_total_alt"
        p_yes = min(max(p_yes, 1e-4), 1.0 - 1e-4)
        for side, p, ask, size in (
            ("yes", p_yes, r.get("yes_ask_dollars"), r.get("yes_ask_size_fp")),
            ("no", 1.0 - p_yes, r.get("no_ask_dollars"), r.get("no_ask_size_fp")),
        ):
            out.append(
                dict(
                    capture_id=f"quant_eq_r2_{tdate.isoformat()}",
                    protected_cohort_id="",
                    record_kind="single_contract",
                    sport=sport,
                    market_type=mtype,
                    game_id=key,
                    contract_id=r["ticker"],
                    team_id=t,
                    direction="over",
                    side=side,
                    alt_threshold=s,
                    main_team_total_at_decision=main,
                    decision_at=captured_at,
                    tip_at=occ,
                    model_p_asof=round(p, 6),
                    model_p_asof_at=captured_at,
                    model_version=aa.VERSION,
                    side_ask=aa.f(ask),
                    side_ask_at=captured_at,
                    ask_size=aa.f(size),
                    backfilled_from_raw=True,
                )
            )
    return out


def load_existing_keys(folder: Path) -> set[tuple[str, str, str]]:
    seen: set[tuple[str, str, str]] = set()
    if not folder.exists():
        return seen
    for p in sorted(folder.glob("*.jsonl")):
        with p.open() as fh:
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                seen.add((r["contract_id"], r["side"], r["decision_at"]))
    return seen


def run_backfill(dry_run: bool = False, min_raw_date: str = "2026-12-12") -> dict:
    sha = verify_archiver_sha()
    arch_dir = HERE / "archive"
    out_dir = HERE / "archive_backfill"
    existing = load_existing_keys(arch_dir)
    if out_dir.exists():
        existing |= load_existing_keys(out_dir)

    snaps: dict[str, list[dict]] = collections.defaultdict(list)
    bad_lines: list[dict] = []
    files_read = 0
    rows_read = 0
    for p in sorted((HERE / "data").glob("2026-*.jsonl")):
        if p.stem < min_raw_date:
            continue
        files_read += 1
        with p.open() as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError as exc:
                    bad_lines.append({"file": p.name, "line": lineno, "error": str(exc)[:120]})
                    continue
                cap = r.get("captured_at")
                if not cap:
                    continue
                snaps[cap].append(r)
                rows_read += 1

    now_iso = datetime.now(timezone.utc).isoformat()
    by_date: dict[str, list[dict]] = collections.defaultdict(list)
    skipped_existing = 0
    for cap in sorted(snaps):
        recs = compute_snapshot_records(snaps[cap], cap)
        for rec in recs:
            key = (rec["contract_id"], rec["side"], rec["decision_at"])
            if key in existing:
                skipped_existing += 1
                continue
            existing.add(key)
            rec["backfilled_at"] = now_iso
            d = rec["capture_id"].replace("quant_eq_r2_", "")
            by_date[d].append(rec)

    written_by_date: dict[str, int] = {}
    if not dry_run:
        out_dir.mkdir(exist_ok=True)
        for d in sorted(by_date):
            path = out_dir / f"{d}.jsonl"
            with path.open("a") as fh:
                for rec in by_date[d]:
                    fh.write(json.dumps(rec) + "\n")
            written_by_date[d] = len(by_date[d])
    else:
        written_by_date = {d: len(recs) for d, recs in sorted(by_date.items())}

    manifest = {
        "generated_at_utc": now_iso,
        "dry_run": dry_run,
        "asof_archiver_sha256": sha,
        "model_version": aa.VERSION,
        "min_raw_date": min_raw_date,
        "files_read": files_read,
        "raw_rows_valid": rows_read,
        "unique_snapshots": len(snaps),
        "bad_lines_skipped": len(bad_lines),
        "bad_line_details": bad_lines,
        "skipped_existing_keys": skipped_existing,
        "written_total": sum(written_by_date.values()),
        "written_by_tip_pt_date": written_by_date,
    }
    if not dry_run:
        (out_dir / "backfill_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-raw-date", default="2026-12-12")
    args = ap.parse_args()
    m = run_backfill(dry_run=args.dry_run, min_raw_date=args.min_raw_date)
    print(json.dumps({k: v for k, v in m.items() if k != "bad_line_details"}, indent=2))


if __name__ == "__main__":
    main()
