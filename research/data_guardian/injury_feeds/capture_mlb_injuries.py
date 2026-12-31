#!/usr/bin/env python3
"""MLB injured-list history (2025-2026) and forward capture from statsapi.mlb.com.

Strictly as-of pregame: each transaction's as_of_date = max(date, effectiveDate)
so retroactive IL placements never leak backwards before their announcement date.
Writes rows in injury_snapshot schema + companion as-of IL state timeline + manifest.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
MLB_TX_URL = (
    "https://statsapi.mlb.com/api/v1/transactions"
    "?startDate={start}&endDate={end}&sportId=1"
)
UA = "MasterBettingSnapshotRecorder/1.0 (public pregame research; read-only)"

IL_RE = re.compile(
    r"(injured list|paternity list|bereavement list|restricted list|"
    r"concussion|suspended|reinstated from the restricted|reinstated from the bereavement|"
    r"reinstated from the paternity)",
    re.I,
)
PLACED_RE = re.compile(r"\b(placed|transferred)\b.*\b(injured list|paternity list|bereavement list|restricted list)\b", re.I)
ACTIVATED_RE = re.compile(r"\b(activated|reinstated)\b.*\b(injured list|paternity list|bereavement list|restricted list)\b", re.I)
SUSP_RE = re.compile(r"\bsuspended\b", re.I)


def fetch_json(url: str, timeout: int = 25) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def payload_hash_for_injury_row(row: dict) -> str:
    content = {
        k: v
        for k, v in row.items()
        if k not in ("fetched_at", "started_at", "finished_at", "payload_hash")
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode()
    ).hexdigest()


def classify_tx(desc: str):
    """Return (status, event_kind) or (None, None) if not an availability transition."""
    if not desc or not IL_RE.search(desc):
        return None, None
    if ACTIVATED_RE.search(desc):
        return "Active", "activated"
    if PLACED_RE.search(desc):
        if re.search(r"injured list", desc, re.I):
            return "Injured Reserve", "placed_il" if re.search(r"\bplaced\b", desc, re.I) else "transferred_il"
        return "Out", "placed_leave"
    if SUSP_RE.search(desc):
        return "Suspended", "suspended"
    return None, None


def month_ranges(year: int, start_month: int = 2, end_month: int = 11):
    ranges = []
    for m in range(start_month, end_month + 1):
        d0 = dt.date(year, m, 1)
        if m == 12:
            d1 = dt.date(year, 12, 31)
        else:
            d1 = dt.date(year, m + 1, 1) - dt.timedelta(days=1)
        ranges.append((d0.isoformat(), d1.isoformat()))
    return ranges


def parse_transactions(txs: list, fetched_at: str, slot_prefix: str):
    rows = []
    asof_events = []
    seen_hashes = set()
    for t in txs:
        desc = (t.get("description") or "").strip()
        status, kind = classify_tx(desc)
        if not status:
            continue
        person = t.get("person") or {}
        player = (person.get("fullName") or "").strip()
        team_obj = t.get("toTeam") or t.get("fromTeam") or {}
        team = (team_obj.get("name") or "").strip()
        if not player or not team:
            continue
        tx_date = (t.get("date") or "").strip()[:10]
        eff_date = (t.get("effectiveDate") or tx_date).strip()[:10]
        if not tx_date:
            continue
        # Strictly as-of: never apply a retroactive effectiveDate before announcement date.
        as_of_date = max(tx_date, eff_date) if eff_date else tx_date
        report_time = f"{as_of_date}T00:00:00+00:00"
        detail = desc
        if eff_date and eff_date != tx_date:
            detail = f"{desc} [tx_date={tx_date}, effective_date={eff_date}]"
        slot = f"{slot_prefix}:{as_of_date}"
        row = {
            "source": "MLB StatsAPI transactions",
            "league": "mlb",
            "team": team,
            "player": player,
            "status": status,
            "detail": detail,
            "report_time": report_time,
            "fetched_at": fetched_at,
            "slot": slot,
        }
        row["payload_hash"] = payload_hash_for_injury_row(row)
        if row["payload_hash"] in seen_hashes:
            continue
        seen_hashes.add(row["payload_hash"])
        rows.append(row)
        asof_events.append({
            "tx_id": t.get("id"),
            "player_id": person.get("id"),
            "player": player,
            "team_id": team_obj.get("id"),
            "team": team,
            "status": status,
            "event_kind": kind,
            "tx_date": tx_date,
            "effective_date": eff_date,
            "as_of_date": as_of_date,
            "applies_to_games_after": as_of_date,
            "detail": desc,
        })
    rows.sort(key=lambda r: (r["report_time"], r["team"], r["player"]))
    asof_events.sort(key=lambda r: (r["as_of_date"], r["team"], r["player"], str(r["tx_id"])))
    return rows, asof_events


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--mode", choices=("backfill", "forward"), default="backfill")
    ap.add_argument("--seasons", nargs="+", type=int, default=[2025, 2026])
    ap.add_argument("--lookback-days", type=int, default=7)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    now_utc = dt.datetime.now(UTC)
    now_pt = now_utc.astimezone(PT)
    fetched_at = now_utc.isoformat()

    all_txs = []
    windows = []
    if args.mode == "backfill":
        for yr in args.seasons:
            windows.extend(month_ranges(yr, 2, 11))
        slot_prefix = "backfill"
    else:
        today = now_pt.date()
        d0 = (today - dt.timedelta(days=args.lookback_days)).isoformat()
        d1 = today.isoformat()
        windows.append((d0, d1))
        slot_prefix = "forward"

    for i, (s, e) in enumerate(windows):
        url = MLB_TX_URL.format(start=s, end=e)
        data = fetch_json(url)
        all_txs.extend(data.get("transactions") or [])
        if i + 1 < len(windows):
            time.sleep(0.25)

    rows, asof_events = parse_transactions(all_txs, fetched_at, slot_prefix)

    tag = (
        f"mlb_injuries_{'_'.join(str(y) for y in args.seasons)}_backfill"
        if args.mode == "backfill"
        else f"mlb_injuries_forward_{now_pt.strftime('%Y-%m-%d')}"
    )
    jsonl_path = out_dir / f"{tag}.jsonl"
    with jsonl_path.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")

    csv_path = out_dir / f"{tag}.csv"
    cols = [
        "source", "league", "team", "player", "status",
        "detail", "report_time", "fetched_at", "slot", "payload_hash",
    ]
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    asof_path = out_dir / f"{tag}_asof_events.jsonl"
    with asof_path.open("w") as f:
        for e in asof_events:
            f.write(json.dumps(e, sort_keys=True) + "\n")

    dates = [e["as_of_date"] for e in asof_events]
    by_season = {}
    by_status = {}
    for e in asof_events:
        yr = e["as_of_date"][:4]
        by_season[yr] = by_season.get(yr, 0) + 1
        by_status[e["status"]] = by_status.get(e["status"], 0) + 1

    manifest = {
        "sport": "mlb",
        "mode": args.mode,
        "source": "MLB StatsAPI transactions",
        "source_url_template": MLB_TX_URL,
        "captured_at_utc": fetched_at,
        "captured_at_pt": now_pt.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "raw_transactions_scanned": len(all_txs),
        "row_count": len(rows),
        "unique_players": len({r["player"] for r in rows}),
        "unique_teams": len({r["team"] for r in rows}),
        "min_as_of_date": min(dates) if dates else None,
        "max_as_of_date": max(dates) if dates else None,
        "rows_by_season": by_season,
        "rows_by_status": by_status,
        "as_of_rule": "as_of_date = max(tx_date, effective_date); apply strictly to games after as_of_date.",
        "files": {
            p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in (jsonl_path, csv_path, asof_path)
        },
    }
    manifest_name = "manifest.json" if args.mode == "backfill" else f"manifest_forward_{now_pt.strftime('%Y-%m-%d')}.json"
    (out_dir / manifest_name).write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
