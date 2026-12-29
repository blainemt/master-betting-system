#!/usr/bin/env python3
"""CLA-573 shadow tagger: cross-sport transfer of the reddit_alpha "Top 120 scored threads".

RESEARCH / SHADOW ONLY. NEVER EXECUTED in the CLA-573 session (python3 needs approval
in the parallel runner; every number in the report came from inline jq).

It reads a candidate pool (list of legs, or {"legs": [...]}) plus optional history
files and writes one JSON line per leg with AUDIT TAGS ONLY. It never changes a
probability, never removes a leg, never places an order, never sends an RFQ and
never opens a SQLite database.

Tags (schema cla573.shadow.v1):
  T573_PREV  : the same entity (series + Kalshi entity code + side) had a 70c+ leg on
               its previous slate date; value "prevmiss" / "prevhit" / "none".
               CLA-573 T2: no residual vs the mid in NBA / NCAAB / NHL (diffs within 1.3 SE).
  T573_AGREE : model probability and leg probability (tight mid) both >= the band floor
               (0.85 or 0.90); value "agree" / "mid_only" / "model_only".
               CLA-573 T3/T4: agree cells hit at the mid in all sports tested; this is a
               logging field so the forward ledger can keep re-testing it, not a gate.
  T573_GMOM  : team's last-game residual against the closing line (total and margin), in
               sport SD units. CLA-573 T1: lag-1 r within +/-0.075 in NBA, NCAAB, NCAAF,
               NFL, MLB. Logged for the booster audit only.
Ticket-level monitor (schema cla573.monitor.v1):
  record minus closing-line-implied result over a rolling window, in dollars, with its
  noise SD, so a hot or cold record is not read as signal (CLA-573 T5).
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

SCHEMA = "cla573.shadow.v1"
MON_SCHEMA = "cla573.monitor.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_SD_TOTAL = {"nba": 17.4, "ncaab": 16.8, "ncaaf": 14.7, "nfl": 13.4, "mlb": 4.4}
DESIGN_EFFECT = 1.32  # variance inflation for game clustering on unique 90c+ legs (CLA-202)


def entity_key(leg: dict) -> str | None:
    tk = leg.get("ticker") or leg.get("tk")
    if not tk:
        return None
    parts = tk.split("-")
    if len(parts) < 3:
        return None
    return "|".join([parts[0], parts[2], (leg.get("side") or "yes").lower()])


def leg_prob(leg: dict) -> float | None:
    """Tight mid is the leg probability (CLA-274 / CLA-545). Ask is used only if no bid."""
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is not None and ask is not None and ask - bid <= 0.05:
        return (bid + ask) / 2.0
    return leg.get("mid")


def load_history(path: Path | None) -> dict:
    """History rows: {ticker, side, date, mid, hit} for settled legs strictly before as_of."""
    hist = defaultdict(lambda: defaultdict(list))
    if not path or not path.exists():
        return hist
    with path.open() as fh:
        for line in fh:
            r = json.loads(line)
            k = entity_key(r)
            if k and r.get("hit") is not None and (r.get("mid") or 0) >= 0.70:
                hist[k][r["date"]].append(int(r["hit"]))
    return hist


def prev_status(hist: dict, key: str, as_of: str) -> str:
    days = sorted(d for d in hist.get(key, {}) if d < as_of)
    if not days:
        return "none"
    return "prevmiss" if 0 in hist[key][days[-1]] else "prevhit"


def agree_tag(model_p: float | None, mid: float | None) -> tuple[str, float] | tuple[None, None]:
    if model_p is None or mid is None:
        return None, None
    floor = 0.90 if mid >= 0.90 else 0.85
    if mid >= floor and model_p >= floor:
        return "agree", floor
    if mid >= floor:
        return "mid_only", floor
    if model_p >= floor:
        return "model_only", floor
    return "neither", floor


def game_momentum(team_hist: dict, sport: str, team: str, as_of: str) -> dict | None:
    """team_hist[(sport, team)] = list of {date, rt, ra} (residual vs closing total / margin)."""
    rows = sorted((r for r in team_hist.get((sport, team), []) if r["date"] < as_of),
                  key=lambda r: r["date"])
    if not rows:
        return None
    last = rows[-1]
    sd = SPORT_SD_TOTAL.get(sport)
    return {"rt_last": last["rt"], "ra_last": last["ra"],
            "rt_last_z": (last["rt"] / sd) if sd else None}


def record_vs_close_monitor(settled: list[dict], stake_dollars: float) -> dict:
    """settled: [{price, close_mid, hit}] in placement order. Returns dollars, not units."""
    rec = clv_impl = var = 0.0
    for s in settled:
        p, c, y = s["price"], s["close_mid"], int(s["hit"])
        win = stake_dollars * (1 - p) / p
        rec += win if y else -stake_dollars
        clv_impl += stake_dollars * (c - p) / p          # expected profit if the close is true
        var += (stake_dollars ** 2) * c * (1 - c) / (p * p)  # outcome variance at close prob
    sd = math.sqrt(var * DESIGN_EFFECT) if var > 0 else None
    gap = rec - clv_impl
    return {"schema": MON_SCHEMA, "n": len(settled), "record_usd": round(rec, 2),
            "clv_implied_usd": round(clv_impl, 2), "gap_usd": round(gap, 2),
            "gap_sd_usd": round(sd, 2) if sd else None,
            "gap_z": round(gap / sd, 2) if sd else None,
            "verdict": "noise" if (sd is None or abs(gap) < 2 * sd) else "investigate"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--as-of", required=True, help="YYYY-MM-DD slate date; history must be earlier")
    ap.add_argument("--history", default=None, help="settled-leg JSONL (ticker, side, date, mid, hit)")
    ap.add_argument("--team-history", default=None, help="team-game JSONL (sp, tm, date, rt, ra)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.as_of >= "2026-12-27":
        print("note: forward dates are allowed for shadow tagging; results stay sealed for research")
    raw = json.loads(Path(a.pool).read_text())
    legs = raw["legs"] if isinstance(raw, dict) else raw
    legs = [{"ticker": x} if isinstance(x, str) else x for x in legs]
    hist = load_history(Path(a.history) if a.history else None)
    team_hist = defaultdict(list)
    if a.team_history and Path(a.team_history).exists():
        for line in Path(a.team_history).read_text().splitlines():
            r = json.loads(line)
            team_hist[(r["sp"], r["tm"])].append(r)
    with open(a.out, "w") as fh:
        for leg in legs:
            sport = (leg.get("sport") or "").lower()
            if sport and sport not in CORE6:
                continue
            key = entity_key(leg)
            mid = leg_prob(leg)
            tag, floor = agree_tag(leg.get("model_p"), mid)
            row = {
                "schema": SCHEMA, "as_of": a.as_of, "ticker": leg.get("ticker"),
                "side": (leg.get("side") or "yes").lower(), "sport": sport or None,
                "leg_p_mid": mid, "model_p": leg.get("model_p"),
                "protected": bool(leg.get("protected")),
                "T573_PREV": prev_status(hist, key, a.as_of) if key else "none",
                "T573_AGREE": tag, "agree_floor": floor,
                "T573_GMOM": game_momentum(team_hist, sport, leg.get("team"), a.as_of)
                if leg.get("team") else None,
                "action": "log_only",
            }
            fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
