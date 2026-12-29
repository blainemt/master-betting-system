#!/usr/bin/env python3
"""CLA-756 prototype: cross-sport availability-gap shadow fields and CAP-1 reach.

RESEARCH / SHADOW ONLY. Desk-checked, NOT executed (the runner refuses python3).
Standard library only. Reads JSONL only. It opens no database and makes no network call.
It must not be wired into fast_parlay_placer.py or prewarm_pool.py without Blaine's yes.

Schema: cla756.xsport_timing_shadow.v1 (one row per candidate leg at submit time t_x).
None of these fields changes admission, rank or p_leg. p_leg stays the tight Kalshi mid.
"""
import argparse
import json
import math
import sys

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}  # standing order: no NCAAB legs on live tickets

# Final availability event, as hours before scheduled start. These are nominal
# league or practice conventions. Each is a SPEC ASSUMPTION to verify against
# stamped news feeds before any test is scored.
AVAIL_OFFSET_H = {
    "nba": 0.5,    # starting lineups / final status, about 30 min before tip
    "nhl": 0.33,   # starting goalie confirmed in warm-ups (pre-game confirmations earlier)
    "nfl": 1.5,    # inactives list 90 min before kickoff
    "ncaaf": 1.5,  # conference availability reports, where they exist (unverified)
    "mlb": 3.0,    # lineup cards about 3 h before first pitch; SP known days ahead
    "ncaab": None, # no league-wide report
}

# Per-sport leg-count cap per "unit" used by CAP-1 reach.
# nba/nfl/ncaaf/mlb: one leg per player (C1). nhl: one NO points leg per team (C3).
UNIT_KEY = {
    "nba": lambda r: (r["date"], r["player_key"]),
    "nfl": lambda r: (r["date"], r["player_key"]),
    "ncaaf": lambda r: (r["date"], r["player_key"]),
    "mlb": lambda r: (r["date"], r["player_key"]),
    "nhl": lambda r: (r["date"], r["game_id"], r.get("team") or r["player_key"]),
    "ncaab": lambda r: (r["date"], r["game_id"], r["market_class"]),
}


def avail_gap_h(sport, start_ts, t_x):
    """Hours between submit and the sport's final availability event (>= 0), or None."""
    off = AVAIL_OFFSET_H.get(sport)
    if off is None or start_ts is None or t_x is None:
        return None
    return max(0.0, (start_ts - off * 3600.0 - t_x) / 3600.0)


def shadow_row(leg, t_x, ticket_legs):
    """One cla756 shadow row. ticket_legs is the full candidate ticket (for the within-ticket rank)."""
    sport = leg["sport"]
    start = leg.get("start_ts")
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2.0 if (ask is not None and bid is not None and bid > 0) else None
    starts = sorted({l.get("start_ts") for l in ticket_legs if l.get("start_ts") is not None})
    rank = starts.index(start) if start in starts else None
    lead_h = (start - t_x) / 3600.0 if start is not None else None
    return {
        "schema": "cla756.xsport_timing_shadow.v1",
        "leg_id": leg["leg_id"],
        "sport": sport,
        "game_id": leg.get("game_id"),
        "player_key": leg.get("player_key"),
        "is_prot": bool(leg.get("is_prot")),
        "ask": ask,
        "mid": mid,
        "p_leg": mid,  # never altered by any shadow field
        "sh_lead_h": lead_h,
        "sh_avail_gap_h": avail_gap_h(sport, start, t_x),
        "sh_ticket_start_rank": rank,  # 0 = earliest game on the ticket
        "sh_ticket_start_span_h": ((starts[-1] - starts[0]) / 3600.0) if len(starts) > 1 else 0.0,
        "sh_long_exposure": (lead_h is not None and lead_h >= 3.0),
        "sport_live_ok": sport in CORE and sport not in LIVE_EXCLUDED,
        "outcome": None,  # filled after settlement only
    }


def cap1_reach(pool):
    """Max nominal multiplier per (sport-set, date) using the safest rung per unit.

    pool rows: sport, date, game_id, player_key, team, market_class, mid, ask, width.
    Returns {date: {"legs": n, "max_mult": x, "by_sport": {...}}}.
    """
    best = {}
    for r in pool:
        s = r["sport"]
        if s not in CORE or s in LIVE_EXCLUDED:
            continue
        if r.get("width") is None or r["width"] > 0.05:
            continue
        if not (0.85 <= r["mid"] < 0.98) or r["ask"] >= 0.98:
            continue
        k = (s,) + UNIT_KEY[s](r)
        if k not in best or r["mid"] > best[k]["mid"]:
            best[k] = r
    out = {}
    for k, r in best.items():
        d = r["date"]
        o = out.setdefault(d, {"legs": 0, "log_mult": 0.0, "by_sport": {}})
        o["legs"] += 1
        o["log_mult"] += -math.log(r["ask"])
        bs = o["by_sport"].setdefault(r["sport"], {"legs": 0, "log_mult": 0.0})
        bs["legs"] += 1
        bs["log_mult"] += -math.log(r["ask"])
    for d, o in out.items():
        o["max_mult"] = math.exp(o.pop("log_mult"))
        for bs in o["by_sport"].values():
            bs["max_mult"] = math.exp(bs.pop("log_mult"))
    return out


def rung_buildable(reach_for_date, target):
    """CAP-1: build a rung only if the pool reaches it. Never fill with tighter rungs."""
    return reach_for_date is not None and reach_for_date["max_mult"] >= target


def within_ticket_contrast(rows, short_h=1.5, long_h=3.0):
    """Weighted within-ticket (short-lead minus long-lead) residual vs ask (graded rows only)."""
    by_t = {}
    for r in rows:
        if r.get("y") is None or r.get("ask") is None or r.get("lead_h") is None:
            continue
        by_t.setdefault(r["ticket_id"], []).append(r)
    num = den = 0.0
    parts = []
    for legs in by_t.values():
        s = [l["y"] - l["ask"] for l in legs if l["lead_h"] < short_h]
        g = [l["y"] - l["ask"] for l in legs if l["lead_h"] >= long_h]
        if s and g:
            w = min(len(s), len(g))
            dd = sum(s) / len(s) - sum(g) / len(g)
            parts.append((w, dd))
            num += w * dd
            den += w
    if not den:
        return {"k": 0}
    m = num / den
    se = math.sqrt(sum(w * w * (dd - m) ** 2 for w, dd in parts)) / den
    return {"k": len(parts), "diff": m, "se": se, "pos": sum(1 for _, dd in parts if dd > 0)}


def _selftest():
    t_x = 1_800_000_000
    nba = {"leg_id": "a", "sport": "nba", "start_ts": t_x + 4 * 3600, "ask": 0.91, "bid": 0.90}
    nba2 = {"leg_id": "b", "sport": "nba", "start_ts": t_x + 1 * 3600, "ask": 0.93, "bid": 0.92}
    row = shadow_row(nba, t_x, [nba, nba2])
    assert abs(row["sh_avail_gap_h"] - 3.5) < 1e-9
    assert row["sh_ticket_start_rank"] == 1 and row["sh_long_exposure"] is True
    assert abs(row["p_leg"] - 0.905) < 1e-9
    assert shadow_row(nba2, t_x, [nba, nba2])["sh_ticket_start_rank"] == 0
    assert avail_gap_h("nfl", t_x + 3600, t_x) == 0.0          # inside the inactives window
    assert avail_gap_h("ncaab", t_x + 3600, t_x) is None
    assert shadow_row({"leg_id": "c", "sport": "ncaab", "start_ts": t_x, "ask": 0.9, "bid": 0.89}, t_x, [])["sport_live_ok"] is False
    pool = [{"sport": "nba", "date": "D", "game_id": "g", "player_key": "P%d" % i, "market_class": "prop_no",
             "mid": 0.905, "ask": 0.91, "width": 0.01} for i in range(49)]
    pool += [{"sport": "nba", "date": "D", "game_id": "g", "player_key": "P0", "market_class": "prop_no",
              "mid": 0.86, "ask": 0.865, "width": 0.01}]            # tighter rung, same player: ignored
    pool += [{"sport": "nhl", "date": "D", "game_id": "h", "player_key": "X%d" % i, "team": "T1",
              "market_class": "prop_no", "mid": 0.9, "ask": 0.905, "width": 0.01} for i in range(3)]
    r = cap1_reach(pool)["D"]
    assert r["by_sport"]["nba"]["legs"] == 49 and r["by_sport"]["nhl"]["legs"] == 1   # C1 and C3
    assert rung_buildable(r, 100) and not rung_buildable(r, 250)    # 0.91^-49 * 0.905^-1 ~ 112x
    c = within_ticket_contrast([
        {"ticket_id": 1, "y": 1, "ask": 0.9, "lead_h": 1.0}, {"ticket_id": 1, "y": 0, "ask": 0.9, "lead_h": 4.0},
        {"ticket_id": 2, "y": 1, "ask": 0.9, "lead_h": 0.8}, {"ticket_id": 2, "y": 1, "ask": 0.9, "lead_h": 3.5}])
    assert c["k"] == 2 and abs(c["diff"] - 0.5) < 1e-9 and c["pos"] == 1
    print("selftest ok (10 assert statements)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pool", help="JSONL candidate pool for CAP-1 reach")
    ap.add_argument("--out", help="JSONL output path")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not a.pool:
        ap.error("--pool or --selftest required")
    with open(a.pool) as f:
        pool = [json.loads(x) for x in f if x.strip()]
    reach = cap1_reach(pool)
    out = open(a.out, "w") if a.out else sys.stdout
    for d in sorted(reach):
        out.write(json.dumps({"schema": "cla756.cap1_reach.v1", "date": d, **reach[d]}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
