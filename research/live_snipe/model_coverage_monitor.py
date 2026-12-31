#!/usr/bin/env python3
"""GB-213: model_p coverage monitor for open pre-tip Kalshi markets in the 6 core sports.

Reads the newest Kalshi listener bronze market snapshot (read-only), keeps core-sport
markets on the slate date(s) that have not tipped, and asks the same in-house sources the
mandatory model gate uses (prop forecasts in data/predictions, game_line_model for game
lines) for a model_p on each market. Writes a JSON + markdown report listing every market
family with no model_p and why. Never places orders; never opens master.db/pm.db/snapshots.db.

Usage: python3 research/live_snipe/model_coverage_monitor.py [--dates 2026-12-30,2026-12-31]
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PT = ZoneInfo("America/Los_Angeles")
LAKE = ROOT / "data/lake/layer=bronze/source=kalshi_listener/stream=market_snapshot"
OUT = ROOT / "research/live_snipe/coverage"
CORE = ("NBA", "NHL", "NFL", "NCAAB", "NCAAF", "MLB")
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def latest_snapshot_rows() -> tuple:
    files = sorted(glob.glob(str(LAKE / "date=*" / "hour=*" / "*")))
    if not files:
        return [], None
    latest = {}
    for f in files[-3:]:
        if f.endswith(".zst"):
            raw = subprocess.run(["zstd", "-dc", f], capture_output=True, check=True).stdout
        elif f.endswith(".gz"):
            import gzip
            raw = gzip.open(f, "rb").read()
        else:
            raw = Path(f).read_bytes()
        for line in io.BytesIO(raw):
            if not line.strip():
                continue
            r = json.loads(line)
            t = r.get("ticker")
            if t and (t not in latest or r.get("snap_ms", 0) >= latest[t].get("snap_ms", 0)):
                latest[t] = r
    snap = max((r.get("snap_ms", 0) for r in latest.values()), default=0)
    return list(latest.values()), datetime.fromtimestamp(snap / 1000, PT).isoformat(timespec="seconds") if snap else None


def event_day(event_ticker: str):
    parts = str(event_ticker).split("-")
    if len(parts) < 2:
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", parts[1])
    if not m:
        return None
    return "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))


def family(series: str) -> str:
    s = series.upper()
    if re.search(r"\d[HQP]", s[2:]):
        return "period"
    if "PROT" in s:
        return "prot_prop"
    if s.endswith("TEAMTOTAL"):
        return "team_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if s.endswith("SPREAD"):
        return "spread"
    if s.endswith("GAME"):
        return "moneyline"
    return "other_player_or_special"


def model_for(r: dict) -> tuple:
    """Return (has_model, reason)."""
    from research.live_snipe import mandatory_model_gate as mg
    series = r["series"]
    fam = family(series)
    if fam == "prot_prop":
        player = str(r.get("yes_sub_title") or "").split(":")[0].strip()
        leg = {"ticker": r["ticker"], "sport": r["sport"], "player": player, "side": "yes",
               "title": r.get("yes_sub_title")}
        try:
            out = mg.prop_model_lookup(leg)
        except Exception as exc:  # noqa: BLE001
            return False, "prop lookup error %s" % type(exc).__name__
        if out:
            return True, ""
        body = series[2:]
        for p in ("NCAAF", "NCAAMB", "NBA", "NHL", "NFL", "MLB"):
            if body.startswith(p):
                body = body[len(p):]
                break
        from research.live_snipe.prewarm_pool import PROP_STAT
        if not PROP_STAT.get(body.replace("PROT", "")):
            return False, "stat has no forecast market (e.g. steals/blocks/double-double)"
        return False, "player or slate forecast missing"
    if fam in ("team_total", "game_total", "spread", "moneyline", "period"):
        from research.live_snipe import game_line_model as glm
        leg = {"ticker": r["ticker"], "side": "yes", "floor_strike": r.get("floor_strike"),
               "title": r.get("yes_sub_title"), "sport": r["sport"]}
        try:
            m = glm.game_model_lookup(leg)
        except Exception as exc:  # noqa: BLE001
            return False, "game model error %s" % type(exc).__name__
        if m:
            return True, ""
        if fam == "period":
            return False, "period market: full-game model abstains (no period model)"
        return False, "no in-house game model_p (unmapped game or unsupported series)"
    if r["sport"] == "NHL" and series in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLSAVE"):
        return False, "NHL player prop has no *PROT version (Protected Picks required)"
    return False, "market family not priced by any in-house model"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dates", default=None, help="comma slate dates (default today and tomorrow PT)")
    ap.add_argument("--out-dir", default=str(OUT))
    args = ap.parse_args(argv)
    now = datetime.now(timezone.utc)
    if args.dates:
        dates = set(args.dates.split(","))
    else:
        today = datetime.now(PT).date()
        from datetime import timedelta
        dates = {today.isoformat(), (today + timedelta(days=1)).isoformat()}
    rows, snap_pt = latest_snapshot_rows()
    stats = defaultdict(lambda: {"markets": 0, "with_model": 0, "reasons": defaultdict(int),
                                 "in_band_85_95": 0, "in_band_with_model": 0})
    missing = []
    for r in rows:
        if r.get("sport") not in CORE or r.get("status") not in ("active", "open"):
            continue
        day = event_day(r.get("event_ticker"))
        if day not in dates:
            continue
        occ = r.get("occurrence_datetime")
        try:
            if occ and datetime.fromisoformat(occ.replace("Z", "+00:00")) <= now:
                continue
        except ValueError:
            pass
        ok, why = model_for(r)
        k = (r["sport"], r["series"])
        st = stats[k]
        st["markets"] += 1
        ya, na = r.get("yes_ask") or 0, r.get("no_ask") or 0
        band = 0.85 <= ya <= 0.95 or 0.85 <= na <= 0.95
        st["in_band_85_95"] += int(band)
        if ok:
            st["with_model"] += 1
            st["in_band_with_model"] += int(band)
        else:
            st["reasons"][why] += 1
            missing.append({"ticker": r["ticker"], "sport": r["sport"], "series": r["series"], "why": why})
    table = []
    for (sport, series), st in sorted(stats.items()):
        table.append({"sport": sport, "series": series, "family": family(series), **{k: v for k, v in st.items() if k != "reasons"},
                      "reasons": dict(st["reasons"])})
    total = sum(t["markets"] for t in table)
    covered = sum(t["with_model"] for t in table)
    report = {"generated_pt": datetime.now(PT).isoformat(timespec="seconds"), "snapshot_pt": snap_pt,
              "dates": sorted(dates), "markets": total, "with_model": covered,
              "coverage": round(covered / total, 4) if total else None, "by_series": table}
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "latest.json").write_text(json.dumps(report, indent=1))
    (out / "missing_latest.json").write_text(json.dumps(missing, indent=0))
    lines = ["# Model coverage monitor (GB-213)", "",
             "Generated %s from listener snapshot %s; slate %s." % (report["generated_pt"], snap_pt, ", ".join(sorted(dates))),
             "",
             "Open pre-tip core-sport markets: %d; with in-house model_p: %d (%.1f%%)." % (
                 total, covered, 100.0 * covered / total if total else 0.0), "",
             "| sport | series | family | markets | with model | in band | in band w/ model | gap reason |",
             "|---|---|---|---:|---:|---:|---:|---|"]
    for t in table:
        why = "; ".join("%s (%d)" % kv for kv in sorted(t["reasons"].items(), key=lambda kv: -kv[1]))
        lines.append("| %s | %s | %s | %d | %d | %d | %d | %s |" % (t["sport"], t["series"], t["family"], t["markets"],
                                                             t["with_model"], t["in_band_85_95"], t["in_band_with_model"], why))
    (out / "latest.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({k: report[k] for k in ("generated_pt", "snapshot_pt", "dates", "markets", "with_model", "coverage")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
