"""CLA-572 coverage annotation (research/shadow only).

Never changes p_leg: p_shift is always 0.0, there is no veto and no rank shift.
This prototype has NOT been executed (Python was refused in the parallel runner).
Acceptance tests are the golden values in README.md, from the executed jq passes.
"""
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla572.cov.v1"


def game_token(ticker):
    return ticker.split("-")[1]


def player_token(ticker):
    parts = ticker.split("-")
    return parts[2] if len(parts) > 3 else None


def breadth_tables(tracker_rows, t0):
    """Distinct tickers and player tokens per game seen at or before t0."""
    tick, players = defaultdict(set), defaultdict(set)
    for r in tracker_rows:
        if r["ts"] > t0:
            continue
        gt = game_token(r["ticker"])
        tick[gt].add(r["ticker"])
        pt = player_token(r["ticker"])
        if pt and r.get("family", "").startswith("player"):
            players[gt].add(pt)
    return ({k: len(v) for k, v in tick.items()},
            {k: len(v) for k, v in players.items()})


def assign_terciles(legs, gmb):
    """Leg-weighted terciles of gmb within (sport, date); mirrors jq pass a1."""
    groups = defaultdict(list)
    for leg in legs:
        groups[(leg["sport"], leg["date"])].append(leg)
    for grp in groups.values():
        s = sorted(gmb[game_token(L["ticker"])] for L in grp)
        n = len(s)
        lo, hi = s[n // 3], s[(2 * n) // 3]
        for L in grp:
            v = gmb[game_token(L["ticker"])]
            L["gmb"] = v
            L["cov_gq"] = 1 if v < lo else (2 if v < hi else 3)
    return legs


def ncaab_attention(game):
    if game.get("h_rank") is not None or game.get("a_rank") is not None:
        return "HI"
    if game.get("h_tier") == "P" and game.get("a_tier") == "P":
        return "HI"
    if game.get("h_tier") == "L" and game.get("a_tier") == "L":
        return "LO"
    return "MID"


def annotate(leg, players_listed=None, att_tier=None, harvest_flag=False):
    s1 = (leg["sport"] == "nba" and leg["ticker"].startswith("KXNBAREB-")
          and leg["side"] == "no" and leg.get("cov_gq") == 1)
    s2 = (leg["sport"] == "ncaab" and att_tier == "HI" and (
        (leg["family"] == "spread" and leg["side"] == "yes")
        or (leg["family"] == "total" and leg["side"] == "no")))
    return {
        "schema": SCHEMA, "ticker": leg["ticker"], "side": leg["side"],
        "sport": leg["sport"], "family": leg["family"], "slate": leg["date"],
        "mid": leg["mid"], "p_leg": leg["mid"], "p_shift": 0.0,
        "rank_shift": 0, "veto": False,
        "gmb": leg.get("gmb"), "cov_gq": leg.get("cov_gq"),
        "players_listed": players_listed, "att_tier": att_tier,
        "harvest_flag": bool(harvest_flag), "s572_1": s1, "s572_2": s2,
        "outcome": None, "graded_ts": None,
    }


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def wf_offsets(train, key):
    """One logit offset per cell over the mid, Newton x5 (mirrors jq p4/p6)."""
    cells = defaultdict(list)
    for r in train:
        cells[key(r)].append(r)
    out = {}
    for k, rows in cells.items():
        b, sy = 0.0, sum(r["y"] for r in rows)
        for _ in range(5):
            p = [_sig(r["lz"] + b) for r in rows]
            h = sum(q * (1 - q) for q in p)
            if h > 0:
                b += (sy - sum(p)) / h
        out[k] = b
    return out


def walk_forward(legs, key, burn_in_dates=5):
    for L in legs:
        m = min(max(L["mid"], 0.005), 0.995)
        L["mc"], L["lz"] = m, math.log(m / (1 - m))
    dates = sorted({L["date"] for L in legs})
    scored = []
    for i in range(burn_in_dates, len(dates)):
        d = dates[i]
        b = wf_offsets([L for L in legs if L["date"] < d], key)
        for L in legs:
            if L["date"] == d:
                scored.append({**L, "p_cell": _sig(L["lz"] + b.get(key(L), 0.0))})
    return scored


def brier(rows, k):
    return sum((r["y"] - r[k]) ** 2 for r in rows) / len(rows)


if __name__ == "__main__":
    # Usage: python3 cla572_coverage.py a1_legs_cov.jsonl
    # a1 rows use the jq field names: sp, d, tk, sd, fam, m, y, gq
    rows = [json.loads(x) for x in open(sys.argv[1])]
    legs = [{"sport": r["sp"], "date": r["d"], "ticker": r["tk"], "side": r["sd"],
             "family": r["fam"], "mid": r["m"], "y": r["y"], "cov_gq": r["gq"]}
            for r in rows]
    sc = walk_forward(legs, key=lambda L: (L["sport"], L["cov_gq"]))
    print(json.dumps({"n": len(sc), "brier_mid": round(brier(sc, "mc"), 5),
                      "brier_cell": round(brier(sc, "p_cell"), 5)}))
    # Expected (jq p4): n 20397, brier_mid 0.12752, brier_cell 0.12765
