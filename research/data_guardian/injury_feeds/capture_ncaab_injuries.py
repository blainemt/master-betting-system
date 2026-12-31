#!/usr/bin/env python3
"""NCAAB injury capture from Action Network (__NEXT_DATA__) into injury_snapshot schema.

Read-only against live DBs (never touches snapshots.db). Writes append-only JSONL,
CSV, raw receipt, Dec 31 (or target date) ESPN scoreboard coverage report, and
manifest.json into an output directory under data/_guardian_backfill/.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
AN_URL = "https://www.actionnetwork.com/ncaab/injury-report"
ESPN_SB_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/scoreboard?dates={ymd}&groups=50&limit=300"
)
UA = "MasterBettingSnapshotRecorder/1.0 (public pregame research; read-only)"

STATUS_MAP = {
    "out": "Out",
    "out_for_season": "Out",
    "out_indefinitely": "Out",
    "doubtful": "Doubtful",
    "questionable": "Questionable",
    "probable": "Probable",
    "day_to_day": "Day-To-Day",
    "day-to-day": "Day-To-Day",
    "suspended": "Suspended",
    "active": "Active",
    "available": "Available",
}


def fetch_bytes(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def normalize_status(raw_status: str) -> str:
    key = (raw_status or "").strip().lower().replace(" ", "_")
    return STATUS_MAP.get(key, (raw_status or "unknown").strip() or "unknown")


def build_detail(item: dict) -> str:
    parts = []
    raw_status = (item.get("status") or "").strip().lower()
    if raw_status == "out_for_season":
        parts.append("Out for season")
    elif raw_status == "out_indefinitely":
        parts.append("Out indefinitely")
    comment = (item.get("comment") or "").strip()
    desc = (item.get("description") or "").strip()
    if comment:
        parts.append(comment)
    if desc and desc.lower() not in comment.lower():
        parts.append(desc)
    return " | ".join(parts)


def payload_hash_for_injury_row(row: dict) -> str:
    """Exact payload_hash algorithm from recorder/storage.py."""
    content = {
        k: v
        for k, v in row.items()
        if k not in ("fetched_at", "started_at", "finished_at", "payload_hash")
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode()
    ).hexdigest()


def parse_action_network_html(html: str, fetched_at: str, slot: str):
    m = re.search(
        r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S
    )
    if not m:
        raise RuntimeError("Action Network __NEXT_DATA__ script tag not found")
    nd = json.loads(m.group(1))
    raw_injuries = nd.get("props", {}).get("pageProps", {}).get("injuries") or []
    rows = []
    seen_hashes = set()
    for item in raw_injuries:
        team_obj = item.get("team") or {}
        player_obj = item.get("player") or {}
        team = (team_obj.get("full_name") or team_obj.get("display_name") or "").strip()
        player = (player_obj.get("full_name") or "").strip()
        if not team or not player:
            continue
        row = {
            "source": "Action Network injuries",
            "league": "ncaab",
            "team": team,
            "player": player,
            "status": normalize_status(item.get("status") or ""),
            "detail": build_detail(item),
            "report_time": item.get("updated_at") or item.get("started_at") or "",
            "fetched_at": fetched_at,
            "slot": slot,
        }
        row["payload_hash"] = payload_hash_for_injury_row(row)
        if row["payload_hash"] in seen_hashes:
            continue
        seen_hashes.add(row["payload_hash"])
        rows.append(row)
    return raw_injuries, rows


def norm_team(name: str) -> str:
    s = (name or "").lower().replace("&", "and").replace("'", "").replace(".", "").replace("-", " ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def check_slate_coverage(raw_injuries: list, slate_date: str) -> dict:
    ymd = slate_date.replace("-", "")
    sb = json.loads(fetch_bytes(ESPN_SB_URL.format(ymd=ymd)).decode("utf-8", errors="replace"))
    events = sb.get("events", [])
    an_by_norm = {}
    for item in raw_injuries:
        t = item.get("team") or {}
        for k in (t.get("full_name"), t.get("display_name")):
            if k:
                an_by_norm.setdefault(norm_team(k), []).append(item)

    teams_playing = set()
    teams_with_inj = {}
    games_covered = 0
    games_detail = []
    for ev in events:
        comp = ev["competitions"][0]
        comps = comp["competitors"]
        game_teams = []
        game_inj_count = 0
        for c in comps:
            t = c["team"]
            dn = t.get("displayName", "")
            teams_playing.add(dn)
            matched = None
            for cand in (dn, t.get("shortDisplayName"), t.get("location")):
                nk = norm_team(cand)
                if nk in an_by_norm:
                    matched = an_by_norm[nk]
                    break
            cnt = len(matched) if matched else 0
            if cnt:
                teams_with_inj[dn] = cnt
                game_inj_count += cnt
            game_teams.append({"team": dn, "injury_entries": cnt})
        if game_inj_count > 0:
            games_covered += 1
        games_detail.append({
            "event_id": str(ev["id"]),
            "start_utc": ev["date"],
            "short_name": ev.get("shortName", ""),
            "teams": game_teams,
            "has_injury_entry": game_inj_count > 0,
        })

    return {
        "slate_date": slate_date,
        "espn_games_total": len(events),
        "espn_teams_playing": len(teams_playing),
        "teams_with_injury_entries": len(teams_with_inj),
        "total_injury_entries_on_slate": sum(teams_with_inj.values()),
        "games_with_at_least_one_injury_entry": games_covered,
        "matched_teams": dict(sorted(teams_with_inj.items())),
        "games": games_detail,
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--slate-date", default="2026-12-31")
    ap.add_argument("--slot", default="")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    now_utc = dt.datetime.now(UTC)
    now_pt = now_utc.astimezone(PT)
    fetched_at = now_utc.isoformat()
    slot = args.slot or f"pregame:{args.slate_date}"

    raw_html_bytes = fetch_bytes(AN_URL)
    raw_html = raw_html_bytes.decode("utf-8", errors="replace")
    raw_injuries, rows = parse_action_network_html(raw_html, fetched_at, slot)

    stamp = now_pt.strftime("%Y%m%d_%H%MPT")
    raw_path = out_dir / f"raw_actionnetwork_ncaab_{stamp}.json"
    raw_path.write_text(json.dumps(raw_injuries, indent=2) + "\n")

    jsonl_path = out_dir / f"ncaab_injuries_{args.slate_date}.jsonl"
    with jsonl_path.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")

    csv_path = out_dir / f"ncaab_injuries_{args.slate_date}.csv"
    cols = [
        "source", "league", "team", "player", "status",
        "detail", "report_time", "fetched_at", "slot", "payload_hash",
    ]
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    coverage = check_slate_coverage(raw_injuries, args.slate_date)
    cov_path = out_dir / f"coverage_{args.slate_date}.json"
    cov_path.write_text(json.dumps(coverage, indent=2) + "\n")

    report_times = sorted(r["report_time"] for r in rows if r["report_time"])
    manifest = {
        "sport": "ncaab",
        "source": "Action Network injuries",
        "source_url": AN_URL,
        "captured_at_utc": fetched_at,
        "captured_at_pt": now_pt.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "slate_date": args.slate_date,
        "slot": slot,
        "row_count": len(rows),
        "unique_teams": len({r["team"] for r in rows}),
        "min_report_time_utc": report_times[0] if report_times else None,
        "max_report_time_utc": report_times[-1] if report_times else None,
        "historical_backfill_note": (
            "Action Network serves only currently active NCAAB injuries with "
            "report updated_at timestamps; it does not expose a historical pregame "
            "archive of players who already returned. Forward capture only — no "
            "synthetic historical backfill."
        ),
        "coverage_summary": {
            k: coverage[k]
            for k in (
                "slate_date",
                "espn_games_total",
                "espn_teams_playing",
                "teams_with_injury_entries",
                "total_injury_entries_on_slate",
                "games_with_at_least_one_injury_entry",
            )
        },
        "files": {
            p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in (jsonl_path, csv_path, raw_path, cov_path)
        },
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
