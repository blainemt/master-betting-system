#!/usr/bin/env python3
"""GB-209 Round 4: Live News-Latency Trigger (Proposal + Dry-Run ONLY — never places bets).

Coordinates:
  - data/edge_watch/news_watch.db (timestamped injury/lineup news)
  - data/lake/layer=bronze/source=kalshi_listener/ (live Kalshi listener bronze)
  - research/live_snipe/mandatory_model_gate.py + promoted_mainline_models.py
Enforces:
  - 85%+ per-leg floor (model_p >= 0.85, ask >= 0.85, ask <= 0.95, model_p >= ask)
  - Side-first gate (model lean must match leg direction)
  - Empirical guardrail: NEVER blindly fade the injured team on spreads (35-42% historical hit rate
    on lagging ESPN feeds); targets model-rescored teammate player-prop vacated-usage legs & model-confirmed legs.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path("/workspace/master-betting")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from research.live_snipe import mandatory_model_gate as mmg

NW_DB = f"file:{REPO / 'data/edge_watch/news_watch.db'}?mode=ro"
POOL_PATHS = [
    REPO / "data/prewarm_pool/latest_pool.json",
    REPO / "data/prewarm_pool/ncaab_team_legs_separate.json",
]
KALSHI_BRONZE = REPO / "data/lake/layer=bronze/source=kalshi_listener"

NBA_ABBR = {
    "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA",
    "Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN",
    "Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND",
    "LA Clippers":"LAC","Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM",
    "Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP",
    "New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI",
    "Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS",
    "Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS",
}


def load_recent_out_news(lookback_hours: float = 24.0) -> list[dict[str, Any]]:
    con = sqlite3.connect(NW_DB, uri=True)
    since = (datetime.now(timezone.utc) - timedelta(hours=lookback_hours)).isoformat()
    rows = con.execute("""
        SELECT id, sport, team, player, status, short_comment, first_seen
        FROM news
        WHERE first_seen >= ?
          AND (UPPER(status) LIKE '%OUT%' OR UPPER(short_comment) LIKE '% OUT %'
               OR UPPER(short_comment) LIKE '%WILL NOT PLAY%' OR UPPER(short_comment) LIKE '%RULED OUT%'
               OR UPPER(short_comment) LIKE '%DOUBTFUL%')
        ORDER BY first_seen DESC
        LIMIT 80
    """, (since,)).fetchall()
    con.close()
    out = []
    seen = set()
    for r in rows:
        key = (r[1], r[2], r[3])
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "news_id": r[0], "sport": r[1], "team": r[2], "team_abbr": NBA_ABBR.get(r[2], ""),
            "player": r[3], "status": r[4], "comment": (r[5] or "")[:120], "first_seen": r[6],
        })
    return out


def load_board_legs() -> list[dict[str, Any]]:
    legs = []
    seen = set()
    for p in POOL_PATHS:
        if not p.exists():
            continue
        obj = json.loads(p.read_text())
        arr = obj.get("legs", obj) if isinstance(obj, dict) else obj
        if isinstance(arr, list):
            for leg in arr:
                tk = leg.get("ticker")
                if tk and tk not in seen:
                    seen.add(tk)
                    legs.append(leg)
    return legs


def run_dry_run(lookback_hours: float = 24.0, floor: float = mmg.DEFAULT_FLOOR, max_ask: float = 0.95) -> dict[str, Any]:
    shocks = load_recent_out_news(lookback_hours=lookback_hours)
    injured_teams = {s["team_abbr"] for s in shocks if s["team_abbr"]}
    injured_players = {s["player"].lower() for s in shocks}
    legs = load_board_legs()

    impacted = []
    for leg in legs:
        tk = str(leg.get("ticker") or "")
        ev_part = tk.split("-")[1] if len(tk.split("-")) > 1 else ""
        team_hit = next((ab for ab in injured_teams if ab and (f"-{ab}" in tk or ab in ev_part)), None)
        if not team_hit:
            continue
        pname = str(leg.get("player_name") or leg.get("player") or "").lower()
        if pname and pname in injured_players:
            continue
        if tk.startswith("KXNBASPREAD"):
            continue
        ask = float(leg.get("ask") or leg.get("yes_ask") or 0.0)
        if ask < floor or ask > max_ask:
            continue
        leg_copy = dict(leg)
        leg_copy["_impacted_team"] = team_hit
        impacted.append(leg_copy)

    rescored = len(impacted)
    _g = mmg.gate_legs(impacted, floor=floor) if impacted else []
    passed_legs = _g.get("passed", []) if isinstance(_g, dict) else (_g[0] if isinstance(_g, tuple) else _g)
    candidates = []
    for leg in passed_legs:
        ask = float(leg.get("ask") or leg.get("yes_ask") or 0.0)
        mp = float(leg.get("model_p") or leg.get("gate_model_p") or 0.0)
        candidates.append({
            "ticker": leg.get("ticker"), "side": leg.get("side"), "ask": round(ask, 4),
            "model_p": round(mp, 4), "edge": round(mp - ask, 4),
            "source": leg.get("gate_model_source") or leg.get("model_source"),
            "impacted_team": leg.get("_impacted_team"), "action": "DRY_RUN_PROPOSAL_ONLY",
        })

    candidates.sort(key=lambda x: -x["edge"])
    bronze_streams = sorted([p.name for p in KALSHI_BRONZE.iterdir()]) if KALSHI_BRONZE.exists() else []
    return {
        "mode": "DRY_RUN_PROPOSAL_ONLY",
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "lookback_hours": lookback_hours,
        "news_shocks_found": len(shocks),
        "impacted_nba_teams": sorted(injured_teams),
        "board_legs_total": len(legs),
        "impacted_legs_rescored": rescored,
        "passed_87_side_first_model_gate": len(candidates),
        "kalshi_listener_bronze_streams": bronze_streams,
        "top_candidates": candidates[:10],
        "sample_shocks": shocks[:5],
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", default=True)
    ap.add_argument("--hours", type=float, default=24.0)
    args = ap.parse_args()
    out = run_dry_run(lookback_hours=args.hours)
    print(json.dumps(out, indent=2))
