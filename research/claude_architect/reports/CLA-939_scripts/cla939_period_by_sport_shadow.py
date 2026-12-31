#!/usr/bin/env python3
"""cla939.period_by_sport_shadow.v1 -- UNEXECUTED prototype (CLA-939, 2026-12-30).

Shadow-only logger for Kalshi period-market legs (NBA quarters/halves, NHL periods).
It never shifts a probability, never sizes a stake and never talks to Kalshi.
Input : JSONL rows shaped like CLA-939_scripts/per939_raw.jsonl WITHOUT the result
        field (tk, sp, per, mt, ev, d, T, S, ts, b, a, fs).
Output: JSONL shadow rows (schema in the CLA-939 report, section 9).
Standard library only. No SQLite, no network, no production import.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

SCHEMA = "cla939.period_by_sport_shadow.v1"
# Anchored on purpose: the loose pattern [1-4][QHP] also matches KXNBA3PT (threes).
PERIOD_RE = re.compile(r"^KX(NBA|NHL)([1-4][QHP])(SPREAD|TOTAL|TEAMTOTAL)?$")
MAX_WIDTH = 0.05      # tight-quote guard (same 5c block as CLA-781)
P_LO, P_HI = 0.80, 0.99
PICK_LO, PICK_HI = 0.90, 0.97


def high_side(bid, ask):
    """Return (side, mid, ask_of_side) for the 50%+ side of a YES bid/ask pair."""
    mid = (ask + bid) / 2.0
    if mid >= 0.5:
        return "yes", mid, ask
    return "no", 1.0 - mid, 1.0 - bid


def build_row(r):
    series = r["tk"].split("-")[0]
    m = PERIOD_RE.match(series)
    if not m:
        return None
    sport, period, mtype = m.group(1), m.group(2), (m.group(3) or "WIN")
    bid, ask = float(r["b"]), float(r["a"])
    one_sided = bid <= 0.001 or ask >= 0.999
    side, mid, side_ask = high_side(bid, ask)
    width = ask - bid
    tight = (not one_sided) and width <= MAX_WIDTH
    in_scope = tight and P_LO <= mid <= P_HI
    flags = []
    if in_scope and sport == "NBA" and period == "4Q" and mtype == "SPREAD" and side == "no":
        flags.append("S939_1_NBA_4Q_SPREAD_NO")
    if in_scope and sport == "NBA" and period == "1H" and mtype == "TEAMTOTAL" and side == "yes":
        flags.append("S939_2_NBA_1H_TEAMTOTAL_YES")
    if in_scope and sport == "NHL":
        flags.append("S939_3_NHL_PERIOD_MONITOR")
    return {
        "schema": SCHEMA,
        "slate_date": r["d"],
        "ticker": r["tk"],
        "game_key": r["ev"],
        "sport": sport,
        "period": period,
        "market_type": mtype,
        "side": side,
        "strike": r.get("fs"),
        "cell": "/".join([sport, period, mtype, side]),
        "bid": round(1.0 - ask if side == "no" else bid, 4),
        "ask": round(side_ask, 4),
        "mid": round(mid, 4),
        "width_c": round(width * 100, 1),
        "one_sided": one_sided,
        "tight": tight,
        "in_scope": in_scope,
        "quote_ts": r["ts"],
        "game_start_ts": r["S"],
        "lead_min": round((r["S"] - r["ts"]) / 60.0, 1),
        "p_leg": round(mid, 4),          # the mid, never shifted by sport or cell
        "flags": flags,
        "shadow_only": True,
        "stake_usd": 0.0,
        "y": None,                        # filled by the grader after settlement
    }


def one_per_game(rows):
    """Rank in-scope 90-97c legs per slate, at most one per game (highest mid first)."""
    by_slate = defaultdict(list)
    for x in rows:
        if x["in_scope"] and PICK_LO <= x["mid"] <= PICK_HI:
            by_slate[x["slate_date"]].append(x)
    for slate, legs in by_slate.items():
        used, rank = set(), 0
        for x in sorted(legs, key=lambda z: (-z["mid"], z["ticker"])):
            if x["game_key"] in used:
                continue
            used.add(x["game_key"])
            rank += 1
            x["slate_rank_one_per_game"] = rank


def quarter_stacks(rows):
    """Tag the best NBA NO-Over leg per quarter so a 4-quarter stack can be graded."""
    best = {}
    for x in rows:
        if (x["in_scope"] and x["sport"] == "NBA" and x["market_type"] == "TOTAL"
                and x["side"] == "no" and x["period"] in ("1Q", "2Q", "3Q", "4Q")
                and PICK_LO <= x["mid"] <= PICK_HI):
            k = (x["game_key"], x["period"])
            if k not in best or x["mid"] > best[k]["mid"]:
                best[k] = x
    per_game = defaultdict(list)
    for (game, _), x in best.items():
        per_game[game].append(x)
    for game, legs in per_game.items():
        if len(legs) == 4:
            for x in legs:
                x["stack_id"] = "NBA4Q_NO_OVER:" + game


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    with open(a.src) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            raw.pop("r", None)            # never carry a result into a pre-bet row
            row = build_row(raw)
            if row:
                rows.append(row)
    one_per_game(rows)
    quarter_stacks(rows)
    with open(a.out, "w") as g:
        for x in rows:
            g.write(json.dumps(x) + "\n")
    print(f"{len(rows)} shadow rows, {sum(1 for x in rows if x['flags'])} flagged", file=sys.stderr)


if __name__ == "__main__":
    main()
