#!/usr/bin/env python3
"""CLA-109 prototype: NBA rebound / assist ceiling-risk ladder, flags, shadow rows.

STATUS: written 2026-12-26 PT. NEVER EXECUTED (the worker session refuses Python).
Run `python3 cla109_ceiling_risk.py --selftest` first; the expected values in the
self-test were produced by the jq programs in README.md with the same weights.

Research / shadow only. Standard library only. Opens no database, no network,
places nothing. Every output of `decide()` is a SHADOW verdict: nothing here is
meant to block a live leg until the promotion criteria in the report (section 9)
are met and the owner signs off.
"""
import argparse
import json
import math
import sys

RUNGS = {"reb": (4, 6, 8, 10, 12, 14, 16), "ast": (4, 6, 8, 10, 12, 14)}
C_SHAPE = {"reb": 1.8, "ast": 1.5}
POS_FLAG = {"reb": "C", "ast": "G"}          # centre flag for rebounds, guard flag for assists
VAC_UNIT = {"reb": 6.0, "ast": 4.0}          # one vacancy unit = 6 frontcourt rebounds / 4 assists out
# All-data weights (fold 5 of oof109.jsonl, 13,686 / 13,804 rung rows through 2026-12-25).
# Order: [1, z, z^2, ln(mu + 1) - c, pos_flag, vac]
W0 = {"reb": [-0.315, -1.312, -0.007, -0.414], "ast": [-0.211, -1.439, -0.034, -0.041]}
W1 = {"reb": [-0.736, -1.168, -0.065, -0.602, 0.485], "ast": [-0.536, -1.272, -0.091, -0.029, 0.027]}
W1V = {"reb": [-0.951, -1.113, -0.080, -0.569, 0.483, 0.290],
       "ast": [-0.929, -1.195, -0.110, 0.033, 0.013, 0.349]}

STALE_MIN_GAP = 6.0      # ceiling minutes minus production projected minutes
BUDGET_GAP = 4.0         # 240 minus sum of production minutes of non-Out players
VAC_L1, VAC_L2 = 1.0, 2.0
AST_HIGH_RUNG = 10
AST_CREATOR_MEAN = 6.0
OVER_ASK = 0.05          # ladder NO probability at least this far below the ask
MP_OVER_ASK = 0.03       # production raw model_p this far above the ask


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def shape(k, mu, c):
    z = (k - 0.5 - mu) / math.sqrt(mu + 1.0)
    return [1.0, z, z * z, math.log(mu + 1.0) - c]


def dot(w, x):
    return sum(a * b for a, b in zip(w, x))


def features(stat, win_stat, win_min, pos, vac_raw=0.0, started_last=False, start_share=1.0):
    """Strictly pre-game features. win_* = the player's previous <=20 played games, oldest first.

    vac_raw: freshness-weighted last-20 mean rebounds of absent F/C teammates (reb) or
    mean assists of absent teammates (ast); only teammates with baseline minutes >= 15;
    weight = 1 - min(games_missed, 20) / 20.
    """
    if len(win_stat) < 8 or len(win_stat) != len(win_min) or sum(win_min) <= 0:
        return None
    n = len(win_stat)
    mu0 = sum(win_stat) / n
    pmin = sum(win_min) / n
    l3 = sum(win_min[-3:]) / len(win_min[-3:])
    mhi = max(l3, pmin)                                  # ceiling minutes
    r36 = sum(win_stat) / sum(win_min) * 36.0
    return {
        "n": n, "mu0": mu0, "pmin": pmin, "l3": l3, "mhi": mhi, "r36": r36,
        "mur": r36 * mhi / 36.0,                         # rate x ceiling minutes
        "pos_flag": 1 if pos == POS_FLAG[stat] else 0,
        "vac": min(max(vac_raw / VAC_UNIT[stat], 0.0), 3.0),
        "promo": 1 if (started_last and start_share <= 0.3) else 0,
        "win_max": max(win_stat),
    }


def p_reach(stat, k, f, arm="p1v"):
    """P(stat >= k). For a NO leg use 1 - p_reach."""
    c = C_SHAPE[stat]
    if arm == "p0":
        return sigmoid(dot(W0[stat], shape(k, f["mu0"], c)))
    x = shape(k, f["mur"], c) + [f["pos_flag"]]
    if arm == "p1":
        return sigmoid(dot(W1[stat], x))
    return sigmoid(dot(W1V[stat], x + [f["vac"]]))


def flags(stat, k, f, ask, model_p=None, prod_minutes=None, team_avail_minutes=None, pos=None):
    """Fixed-threshold shadow flags. None of these is a live veto (report section 7)."""
    out = []
    if prod_minutes is not None and f["mhi"] - prod_minutes >= STALE_MIN_GAP:
        out.append("CEIL_STALE_MIN")
    if f["vac"] >= VAC_L2:
        out.append("CEIL_VAC2")
    elif f["vac"] >= VAC_L1:
        out.append("CEIL_VAC1")
    if team_avail_minutes is not None and 240.0 - team_avail_minutes >= BUDGET_GAP:
        out.append("CEIL_BUDGET")
    if f["promo"]:
        out.append("CEIL_PROMO")
    q = 1.0 - p_reach(stat, k, f, "p1v")
    if ask is not None and q <= ask - OVER_ASK:
        out.append("LADDER_OVER5")
    if ask is not None and model_p is not None and model_p - ask >= MP_OVER_ASK:
        out.append("MP_OVER_ASK")
    if stat == "ast" and (k >= AST_HIGH_RUNG or f["mu0"] >= AST_CREATOR_MEAN):
        out.append("AST_CREATOR")
    if stat == "ast" and pos == "C":
        out.append("AST_C")
    if stat == "reb" and pos in ("F", "C"):
        out.append("REB_FC")
    return out


def decide(stat, k, f, ask, model_p=None, cal_p=None, prod_minutes=None,
           team_avail_minutes=None, pos=None, floor=0.92):
    """Shadow verdict for one NO ceiling leg. Returns a dict; never raises on missing inputs."""
    fl = flags(stat, k, f, ask, model_p, prod_minutes, team_avail_minutes, pos)
    known = [x for x in (model_p, cal_p, ask) if x is not None]
    p_used = min(known) if known else None               # H1: never above the ask
    q = 1.0 - p_reach(stat, k, f, "p1v")
    blind = any(x in fl for x in ("CEIL_STALE_MIN", "CEIL_BUDGET", "CEIL_VAC2"))
    reasons = []
    if p_used is None or ask is None:
        reasons.append("missing_price_fail_closed")
    elif ask < floor or p_used < floor:
        reasons.append("below_floor")                    # H2 (assists) / BP-87 rule 3 (rebounds)
    if blind and q < floor:
        reasons.append("model_blind_ladder_below_floor")  # P2, shadow only
    return {"flags": fl, "p_used": p_used, "q_ladder": q, "model_blind": blind,
            "shadow_action": "WOULD_REFUSE" if reasons else "WOULD_PASS", "reasons": reasons}


def pick_alternatives(cands, capped_legs, players_on_ticket, floor=0.92, n=5):
    """Replacement NO ceiling legs when a leg is refused or at its exposure cap.

    cands: dicts with ticker, player, stat, k, ask, p_used, q_ladder, flags.
    capped_legs: tickers already at MAX_TICKETS_PER_NO_LEG_SLATE.
    Rule: a capped or refused leg is replaced by a DIFFERENT player, never by a
    tighter rung on the same player (any player with a capped leg is skipped).
    """
    capped_players = {c["player"] for c in cands if c["ticker"] in capped_legs}
    ok = [c for c in cands
          if c["ticker"] not in capped_legs
          and c["player"] not in capped_players
          and c["player"] not in players_on_ticket
          and c["ask"] is not None and c["ask"] >= floor
          and c["p_used"] is not None and c["p_used"] >= floor
          and not any(x in c["flags"] for x in ("AST_CREATOR", "AST_C", "REB_FC", "MP_OVER_ASK"))]
    ok.sort(key=lambda c: (-min(c["p_used"], c["q_ladder"]), -c["ask"]))
    return ok[:n]


def shadow_row(leg, f, verdict, now_iso):
    """One JSONL row per candidate leg; schema in report section 8."""
    return {
        "schema": "cla109.ceiling_risk.v1", "logged_at": now_iso,
        "slate_date": leg.get("slate_date"), "ticker": leg.get("ticker"),
        "player": leg.get("player"), "team": leg.get("team"), "stat": leg["stat"],
        "rung": leg["k"], "side": "no", "ask": leg.get("ask"), "bid": leg.get("bid"),
        "model_p": leg.get("model_p"), "cal_p": leg.get("cal_p"),
        "prod_minutes": leg.get("prod_minutes"), "team_avail_minutes": leg.get("team_avail_minutes"),
        "mu0": f["mu0"], "r36": f["r36"], "pmin": f["pmin"], "l3": f["l3"], "mhi": f["mhi"],
        "mur": f["mur"], "vac": f["vac"], "promo": f["promo"], "pos_flag": f["pos_flag"],
        "q0": 1.0 - p_reach(leg["stat"], leg["k"], f, "p0"),
        "q1": 1.0 - p_reach(leg["stat"], leg["k"], f, "p1"),
        "q_ladder": verdict["q_ladder"], "p_used": verdict["p_used"],
        "flags": verdict["flags"], "model_blind": verdict["model_blind"],
        "shadow_action": verdict["shadow_action"], "reasons": verdict["reasons"],
        "placed": leg.get("placed", False), "result": None, "final_stat": None,
        "final_minutes": None,
    }


def selftest():
    # Vucevic as of 2026-12-21 (last game on disk): mean 4.1, 10.77 per 36, 13.7 mean minutes,
    # last three 33/31/26. Expected values from the jq scoring pass in README.md section 6.
    f = {"mu0": 4.1, "mur": 8.978102, "pos_flag": 1, "vac": 0.0, "mhi": 30.0, "promo": 0}
    checks = [
        (p_reach("reb", 12, f, "p0"), 0.00977, 0.0005),
        (p_reach("reb", 12, f, "p1"), 0.17856, 0.001),
        (p_reach("reb", 12, dict(f, vac=2.0), "p1v"), 0.24744, 0.001),
        (p_reach("reb", 16, f, "p1"), 0.03766, 0.001),
    ]
    bad = [(got, want) for got, want, tol in checks if abs(got - want) > tol]
    v = decide("reb", 12, dict(f, vac=2.0), ask=0.89, model_p=0.934, cal_p=0.896,
               prod_minutes=18.6, team_avail_minutes=227.8, pos="C")
    if v["shadow_action"] != "WOULD_REFUSE" or "CEIL_STALE_MIN" not in v["flags"]:
        bad.append(("decide", v))
    print(json.dumps({"ok": not bad, "bad": bad, "verdict": v}, indent=1, default=str))
    return 0 if not bad else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    sys.exit(selftest() if a.selftest else 0)
