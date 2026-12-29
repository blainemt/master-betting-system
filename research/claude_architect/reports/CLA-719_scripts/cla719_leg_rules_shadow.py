#!/usr/bin/env python3
"""CLA-719 shadow leg-selection rules (cla719.legrules.v1). RESEARCH ONLY.

Desk-checked, NOT executed (python3 scripts are refused in the architect runner).
Reads a prewarm pool JSON (quotes only) and writes one shadow row per leg plus a
ticket/slip plan. It never places orders, sends RFQs, or touches any database.

Usage (research only):
    python3 cla719_leg_rules_shadow.py --pool data/prewarm_pool/latest_pool.json \
        --out research/claude_architect/reports/CLA-719_scripts/shadow.jsonl
"""
import argparse
import json
import math
import re
from collections import defaultdict

SCHEMA = "cla719.legrules.v1"
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED = {"NCAAB"}            # standing order: no NCAAB legs on live tickets
MAX_WIDTH = 0.05                     # width veto -> REQUOTE
PROT_MIN_MID = 0.96                  # CLA-276/296: *PROT YES under 96c fails
TEAM_MIN_MID = 0.85                  # booster band used by CLA-643/691/719
NEG_PAIR_MAX_COST = 0.003            # max (1-m1)(1-m2) for a negatively coupled pair
MAX_GAME_LEGS_PER_TICKET = 3         # one game-script unit, at most 3 legs
WAVE_GAME_SHARE = 0.5                # a game may sit in at most half the wave's tickets
SHARED_LEG_CAP = 2                   # existing placer cap; no model-edge exemption here
DABBLE_LEGS = 16
DABBLE_MAX_PER_GAME = 2


def mid_width(leg):
    a, b = leg.get("side_ask"), leg.get("side_bid")
    if a is None or b is None:
        return None, None
    return round((a + b) / 2.0, 4), round(a - b, 4)


def team_of(leg):
    if leg.get("kind") == "prot_prop":
        return None
    last = str(leg.get("ticker", "")).split("-")[-1]
    return re.sub(r"[0-9]+$", "", last)


def is_spread_no(l):
    return l.get("kind") == "spread" and l.get("side") == "no"


def is_tt_yes(l):
    return l.get("kind") == "team_total" and l.get("side") == "yes"


def is_tt_no(l):
    return l.get("kind") == "team_total" and l.get("side") == "no"


def is_ml_yes(l):
    return l.get("kind") == "moneyline" and l.get("side") == "yes"


def negatively_coupled(a, b):
    """Same game, same team X: (spread NO X) with (team-total YES X or ML YES X).

    Evidence: NHL A-not-by-3 vs A-scores-4+ phi -0.55 (exact finals, 7,890 team rows);
    NFL fav ML vs fav-not-cover-big phi -0.15 (800 games). Misses are (nearly) mutually
    exclusive, so the hit loss vs independence is at most (1-m_a)(1-m_b).
    """
    if team_of(a) is None or team_of(a) != team_of(b):
        return False
    return (is_spread_no(a) and (is_tt_yes(b) or is_ml_yes(b))) or \
           (is_spread_no(b) and (is_tt_yes(a) or is_ml_yes(a)))


def aligned_stack(a, b):
    """Same game, same team X: (team-total NO X) with (spread NO X): 'X does not dominate'."""
    if team_of(a) is None or team_of(a) != team_of(b):
        return False
    return (is_tt_no(a) and is_spread_no(b)) or (is_tt_no(b) and is_spread_no(a))


def leg_rows(pool):
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    by_game = defaultdict(list)
    for l in legs:
        m, w = mid_width(l)
        l = dict(l, mid=m, width=w)
        by_game[l.get("game_key")].append(l)
    out = []
    for g, G in by_game.items():
        for l in G:
            sport = str(l.get("sport", "")).upper()
            neg = [(o["ticker"], round((1 - l["mid"]) * (1 - o["mid"]), 4))
                   for o in G if o is not l and l["mid"] is not None and o["mid"] is not None
                   and negatively_coupled(l, o)]
            neg_cost = max([c for _, c in neg], default=0.0)
            stack = any(aligned_stack(l, o) for o in G if o is not l)
            if sport not in CORE6:
                dec = "VETO_NON_CORE"
            elif sport in LIVE_EXCLUDED:
                dec = "VETO_NCAAB_LIVE"
            elif l["mid"] is None or l["width"] is None or l["width"] > MAX_WIDTH:
                dec = "REQUOTE"
            elif l.get("kind") == "prot_prop" and (not l.get("protected") or l.get("side") != "yes"):
                dec = "VETO_NOT_PROT"
            elif l.get("kind") == "prot_prop" and l["mid"] < PROT_MIN_MID:
                dec = "VETO_PROT_LT96"
            elif neg_cost >= NEG_PAIR_MAX_COST:
                dec = "VETO_NEG_PAIR"
            elif l.get("kind") != "prot_prop" and l["mid"] < TEAM_MIN_MID:
                dec = "INFO_BELOW_BAND"
            elif neg:
                dec = "PASS_NEG_PAIR_CHEAP"
            elif stack:
                dec = "PASS_STACK_UNIT"
            else:
                dec = "PASS"
            out.append({
                "schema": SCHEMA, "ticker": l.get("ticker"), "side": l.get("side"),
                "sport": sport, "kind": l.get("kind"), "game_key": g, "team": team_of(l),
                "player": l.get("player"), "side_ask": l.get("side_ask"),
                "side_bid": l.get("side_bid"), "mid": l["mid"], "width": l["width"],
                "p_leg": l["mid"],                      # p_leg is ALWAYS the tight mid
                "model_p": l.get("model_p"), "protected": l.get("protected"),
                "neg_partners": neg, "neg_cost_max": neg_cost, "aligned_stack": stack,
                "flag_s719_1": sport == "NFL" and is_tt_yes(l),   # review vs empirical map E
                "decision_shadow": dec,
            })
    return out


def pick_ticket(rows, n_legs, used, wave_game_count, n_tickets):
    """Greedy safest-first build that never tightens a rung on a capped leg.

    rows: PASS* rows. used: leg -> tickets so far. Switch to another game's safest rung
    rather than the next rung of the same ladder (T8: tighter rungs are fair but cost the
    mid drop; cross-game legs are independent of the mid).
    """
    ladder_key = lambda r: (r["game_key"], r["kind"], r["side"], r["team"], r["player"])
    best = {}
    for r in sorted(rows, key=lambda r: -r["mid"]):
        k = ladder_key(r)
        if used.get(r["ticker"], 0) >= SHARED_LEG_CAP:
            continue                       # capped: do NOT fall through to a tighter rung
        best.setdefault(k, r)
    ticket, per_game = [], defaultdict(int)
    game_cap = max(1, math.floor(WAVE_GAME_SHARE * n_tickets))
    for r in sorted(best.values(), key=lambda r: -r["mid"]):
        g = r["game_key"]
        if per_game[g] >= MAX_GAME_LEGS_PER_TICKET:
            continue
        if per_game[g] == 0 and wave_game_count.get(g, 0) >= game_cap:
            continue
        if any(negatively_coupled(r, t) and (1 - r["mid"]) * (1 - t["mid"]) >= NEG_PAIR_MAX_COST
               for t in ticket):
            continue
        ticket.append(r)
        per_game[g] += 1
        if len(ticket) >= n_legs:
            break
    for r in ticket:
        used[r["ticker"]] = used.get(r["ticker"], 0) + 1
    for g in per_game:
        wave_game_count[g] = wave_game_count.get(g, 0) + 1
    return ticket


def ticket_summary(ticket):
    p = 1.0
    for r in ticket:
        p *= r["mid"]
    return {"legs": len(ticket), "p_product": round(p, 5),
            "fair_multiplier": round(1 / p, 2) if p > 0 else None,
            "games": len({r["game_key"] for r in ticket})}


def dabble_slip(rows):
    """Exactly 16 legs, at most 2 per game, no negatively coupled pair, safest first."""
    slip, per_game = [], defaultdict(int)
    for r in sorted(rows, key=lambda r: -r["mid"]):
        if per_game[r["game_key"]] >= DABBLE_MAX_PER_GAME:
            continue
        if any(negatively_coupled(r, t) for t in slip):
            continue
        slip.append(r)
        per_game[r["game_key"]] += 1
        if len(slip) == DABBLE_LEGS:
            return slip
    return None                            # cannot fill 16 -> do not build a short slip


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rungs", default="100,250,500,1000")
    a = ap.parse_args()
    with open(a.pool) as f:
        pool = json.load(f)
    rows = leg_rows(pool)
    ok = [r for r in rows if r["decision_shadow"].startswith("PASS")]
    used, wave_games, plans = {}, {}, {}
    rungs = [int(x) for x in a.rungs.split(",")]
    for m in rungs:
        need = 1
        while need < 40:
            t = pick_ticket(ok, need, dict(used), dict(wave_games), len(rungs))
            if ticket_summary(t)["fair_multiplier"] and ticket_summary(t)["fair_multiplier"] >= m:
                break
            need += 1
        t = pick_ticket(ok, need, used, wave_games, len(rungs))
        plans[str(m)] = dict(ticket_summary(t), tickers=[r["ticker"] for r in t],
                             target_met=(ticket_summary(t)["fair_multiplier"] or 0) >= m)
    slip = dabble_slip([r for r in ok])
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
        f.write(json.dumps({"schema": SCHEMA + ".plan", "kalshi": plans,
                            "dabble16": [r["ticker"] for r in slip] if slip else None}) + "\n")


if __name__ == "__main__":
    main()
