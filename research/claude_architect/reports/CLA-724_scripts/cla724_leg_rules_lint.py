#!/usr/bin/env python3
"""CLA-724 leg-selection rules lint (shadow prototype, research only).

NOT EXECUTED in the authoring session (python3 needed approval in the worker
runner). Standard library only. Reads JSONL legs, writes JSONL shadow rows.
It opens no database, makes no network call, and places nothing.

Usage (paper only):
    python3 cla724_leg_rules_lint.py --legs pool_legs.jsonl --ticket ticket.json \
        --floor 0.85 --target 100 --out shadow.jsonl
    python3 cla724_leg_rules_lint.py --selftest

Input leg fields (one JSON object per line):
    leg_id, sport, game_id, player_key (null for team markets), market_class
    ("prop_yes" | "prop_no" | "line_yes" | "line_no" | "total_no" | "total_yes"),
    is_prot (bool), ask, bid, quote_ts, now_ts, tip_ts,
    own_market_move (float or null; book move in this leg's own market since
    the last Kalshi quote change, signed against the leg), news_hold (bool or null),
    open_line_asof (bool or null; CLA-724 N2 shadow field), s658_gap (float or null).

Shadow schema: cla724.leg_rules_shadow.v1 (see report section 6.3).
"""
import argparse
import json
import math
import sys

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}          # standing order: no NCAAB legs on live tickets
MAX_WIDTH = 0.05                   # G-WIDTH (CLA-637)
MAX_QUOTE_AGE_S = 300              # re-quote at submit (CLA-686 section 7.1)
MAX_ASK = 0.98                     # V1: veto 98c+ (CLA-382, CLA-404)
PROT_YES_MIN_ASK = 0.96            # V2: *PROT YES floor (CLA-276/296/686/724)
GMOVE_AGAINST = 0.02               # own-market move against the leg, probability units
GAME_SHARE_MAX = 0.25              # C2 (price rule, CLA-372; accuracy null, CLA-724 N6)
LINE_LEGS_PER_GAME_MAX = 2         # C2b
SCHEMA = "cla724.leg_rules_shadow.v1"


def mid(leg):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None or b <= 0:
        return None
    return (a + b) / 2.0


def evaluate_leg(leg, floor):
    """Return (verdict, gate, not_evaluated, p_leg). Fail closed."""
    ne = []
    sport = (leg.get("sport") or "").lower()
    if sport not in CORE6:
        return "BLOCK", "NON_CORE_SPORT", ne, None
    if sport in LIVE_EXCLUDED:
        return "BLOCK", "NCAAB_LIVE_EXCLUDED", ne, None
    m = mid(leg)
    if m is None or leg.get("ask") is None:
        return "BLOCK", "NO_QUOTE", ne, None
    now, tip = leg.get("now_ts"), leg.get("tip_ts")
    if tip is None:
        return "BLOCK", "NO_TIP_CLOCK", ne, None
    if now is None or now >= tip:
        return "BLOCK", "IN_PLAY", ne, None
    cls = leg.get("market_class")
    if cls == "prop_yes" and not leg.get("is_prot"):
        return "BLOCK", "YES_PROP_WITHOUT_PROT", ne, None
    if cls == "prop_yes" and leg["ask"] < PROT_YES_MIN_ASK:
        return "BLOCK", "PROT_YES_UNDER_96C", ne, None
    if leg["ask"] - leg["bid"] > MAX_WIDTH + 1e-9:
        return "BLOCK", "WIDE_QUOTE", ne, None
    qts = leg.get("quote_ts")
    if qts is None or now - qts > MAX_QUOTE_AGE_S:
        return "BLOCK", "STALE_QUOTE_REQUOTE", ne, None
    if leg["ask"] >= MAX_ASK:
        return "BLOCK", "ASK_98C_PLUS", ne, None
    if m < floor:
        return "BLOCK", "BELOW_FLOOR", ne, None
    mv = leg.get("own_market_move")
    if mv is None:
        ne.append("G_MOVE")
    elif mv >= GMOVE_AGAINST:
        return "BLOCK", "G_MOVE_OWN_MARKET", ne, None
    nh = leg.get("news_hold")
    if nh is None:
        ne.append("G_NEWS")
    elif nh:
        return "BLOCK", "G_NEWS", ne, None
    return ("PASS_WITH_NE" if ne else "PASS"), None, ne, m


def kappa(leg, m):
    # multiplier efficiency: share of the paid log-price that is true log-probability
    return math.log(leg["ask"]) / math.log(m)


def shadow_row(leg, verdict, gate, ne, p_leg):
    lead_h = None
    if leg.get("tip_ts") is not None and leg.get("now_ts") is not None:
        lead_h = (leg["tip_ts"] - leg["now_ts"]) / 3600.0
    return {
        "schema": SCHEMA,
        "leg_id": leg.get("leg_id"),
        "sport": leg.get("sport"),
        "game_id": leg.get("game_id"),
        "player_key": leg.get("player_key"),
        "market_class": leg.get("market_class"),
        "is_prot": bool(leg.get("is_prot")),
        "ask": leg.get("ask"),
        "mid": mid(leg),
        "width": (leg["ask"] - leg["bid"]) if leg.get("ask") is not None and leg.get("bid") is not None else None,
        "p_leg": p_leg,                      # always the tight mid at submit
        "kappa": kappa(leg, p_leg) if p_leg else None,
        "verdict": verdict,
        "gate": gate,
        "not_evaluated": ne,
        "rank_eligible": verdict == "PASS",  # PASS_WITH_NE needs Blaine's explicit override
        # shadow-only fields: never change p_leg, rank or admission
        "sh_s658_flag": (leg.get("s658_gap") is not None and leg["s658_gap"] >= 0.03),
        "sh_open_line_asof": leg.get("open_line_asof"),
        "sh_lead_h": lead_h,
        "outcome": None,
    }


def build_ticket(rows, target_mult, exposure=None, max_per_player=1):
    """Greedy kappa-order builder with per-player and per-game caps.

    exposure: dict player_key -> count already open across earlier waves.
    A capped player is skipped (switch player); a tighter rung is never used.
    """
    exposure = dict(exposure or {})
    elig = [r for r in rows if r["rank_eligible"]]
    best = {}
    for r in elig:                      # safest rung per player = highest mid
        k = r["player_key"] or r["leg_id"]
        if k not in best or r["mid"] > best[k]["mid"]:
            best[k] = r
    cands = sorted(best.values(), key=lambda r: (-r["kappa"], -r["mid"]))
    n_est = max(1, math.ceil(math.log(target_mult) / -math.log(0.91)))
    game_cap = max(3, math.floor(GAME_SHARE_MAX * n_est))
    legs, la, games, lines = [], 0.0, {}, {}
    for r in cands:
        if -la >= math.log(target_mult):
            break
        pk = r["player_key"]
        if pk and exposure.get(pk, 0) >= max_per_player:
            continue                    # switch players; never tighten the rung
        g = r["game_id"]
        if games.get(g, 0) >= game_cap:
            continue
        if r["market_class"].startswith(("line_", "total_")) and lines.get(g, 0) >= LINE_LEGS_PER_GAME_MAX:
            continue
        legs.append(r)
        la += math.log(r["ask"])
        games[g] = games.get(g, 0) + 1
        if r["market_class"].startswith(("line_", "total_")):
            lines[g] = lines.get(g, 0) + 1
        if pk:
            exposure[pk] = exposure.get(pk, 0) + 1
    mult = math.exp(-la)
    p_mid = math.exp(sum(math.log(r["mid"]) for r in legs)) if legs else 0.0
    return {
        "reached": mult >= target_mult,
        "n_legs": len(legs),
        "nominal_mult": mult,
        "p_win_mid": p_mid,
        "spread_drag": p_mid * mult,     # 1.0 = no half-spread cost
        "max_game_share": (max(games.values()) / len(legs)) if legs else 0.0,
        "legs": [r["leg_id"] for r in legs],
        "exposure_after": exposure,
    }


def dabble16(rows):
    """Exactly 16 legs, one per player, at most 2 per game, ranked by mid."""
    elig = sorted((r for r in rows if r["rank_eligible"]), key=lambda r: -r["mid"])
    out, seen, games = [], set(), {}
    for r in elig:
        k = r["player_key"] or r["leg_id"]
        if k in seen or games.get(r["game_id"], 0) >= 2:
            continue
        out.append(r)
        seen.add(k)
        games[r["game_id"]] = games.get(r["game_id"], 0) + 1
        if len(out) == 16:
            break
    if len(out) != 16:
        return {"ok": False, "reason": "fewer than 16 eligible legs; do not pad", "n": len(out)}
    return {"ok": True, "legs": [r["leg_id"] for r in out],
            "p16_mid": math.exp(sum(math.log(r["mid"]) for r in out))}


def _fixture(i, **kw):
    base = {"leg_id": "L%d" % i, "sport": "nba", "game_id": "G%d" % (i % 8),
            "player_key": "P%d" % i, "market_class": "prop_no", "is_prot": False,
            "ask": 0.91, "bid": 0.89, "quote_ts": 1000, "now_ts": 1100, "tip_ts": 9000,
            "own_market_move": 0.0, "news_hold": False}
    base.update(kw)
    return base


def selftest():
    ok = True

    def check(name, got, want):
        nonlocal ok
        if got != want:
            ok = False
            print("FAIL", name, got, want)

    check("ncaab", evaluate_leg(_fixture(1, sport="ncaab"), 0.85)[1], "NCAAB_LIVE_EXCLUDED")
    check("soccer", evaluate_leg(_fixture(1, sport="epl"), 0.85)[1], "NON_CORE_SPORT")
    check("yes_no_prot", evaluate_leg(_fixture(1, market_class="prop_yes"), 0.85)[1], "YES_PROP_WITHOUT_PROT")
    check("prot_95", evaluate_leg(_fixture(1, market_class="prop_yes", is_prot=True, ask=0.95, bid=0.93), 0.85)[1], "PROT_YES_UNDER_96C")
    check("prot_96", evaluate_leg(_fixture(1, market_class="prop_yes", is_prot=True, ask=0.96, bid=0.95), 0.85)[0], "PASS")
    check("wide", evaluate_leg(_fixture(1, ask=0.92, bid=0.85), 0.85)[1], "WIDE_QUOTE")
    check("stale", evaluate_leg(_fixture(1, quote_ts=100), 0.85)[1], "STALE_QUOTE_REQUOTE")
    check("98c", evaluate_leg(_fixture(1, ask=0.98, bid=0.97), 0.85)[1], "ASK_98C_PLUS")
    check("inplay", evaluate_leg(_fixture(1, now_ts=9001), 0.85)[1], "IN_PLAY")
    check("move_ne", evaluate_leg(_fixture(1, own_market_move=None), 0.85)[0], "PASS_WITH_NE")
    check("move_block", evaluate_leg(_fixture(1, own_market_move=0.03), 0.85)[1], "G_MOVE_OWN_MARKET")
    check("floor", evaluate_leg(_fixture(1, ask=0.86, bid=0.82), 0.85)[1], "BELOW_FLOOR")
    legs = [_fixture(i) for i in range(60)]
    rows = [shadow_row(l, *evaluate_leg(l, 0.85)) for l in legs]
    t = build_ticket(rows, 100)
    check("ticket_reached", t["reached"], True)
    check("ticket_legs", t["n_legs"], 49)      # ln(100)/-ln(0.91) = 48.8, so 49 legs (0.91^-49 = 101x)
    t2 = build_ticket(rows, 100, exposure={"P%d" % i: 1 for i in range(30)})
    check("switch_players", all(int(x[1:]) >= 30 for x in t2["legs"]), True)
    d = dabble16(rows)
    check("dabble_len", len(d.get("legs", [])), 16) if d["ok"] else check("dabble_ok", d["ok"], True)
    print("selftest", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--floor", type=float, default=0.85)
    ap.add_argument("--target", type=float, default=100.0)
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    with open(a.legs) as f:
        legs = [json.loads(x) for x in f if x.strip()]
    rows = [shadow_row(l, *evaluate_leg(l, a.floor)) for l in legs]
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(json.dumps({k: v for k, v in build_ticket(rows, a.target).items() if k != "exposure_after"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
