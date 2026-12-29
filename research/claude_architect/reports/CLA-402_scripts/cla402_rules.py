"""CLA-402 leg-selection rules v2 (follow-through on CLA-365). RESEARCH SPEC, UNEXECUTED.

python3 was refused in the runner that wrote this file, so this code has not been run.
Every number it encodes was measured with inline jq (see README.md, programs Q1-Q10).
Nothing here may be wired into fast_parlay_placer.py, prewarm_pool.py, Dabble slips or any
live model until Blaine has seen it and said yes. No network, no orders, no RFQs.

Changes against CLA-365 section 7:
  * K3 split: K3a totals and team totals (admit, shadow-first); K3b alt-spread / puck-line NO -> K4.
  * Team totals and NHL Over-floor YES now have thresholds (CLA-365 sent them to K4 silently).
  * NHL tail NO admitted by a base-rate cap, not a fixed rung.
  * V12 base-rate plausibility veto (probable in-play or stale quote).
  * Ladder gate uses measured attainment (Q6/Q7), adds an upper trim cap, quote-gates 1000x.
  * Dabble NBA-less haircut removed from ranking (failed walk-forward, Q5).
"""
import math

CORE_LIVE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}      # NCAAB excluded on live tickets (standing order)
PROT_SPORTS = {"nba", "nfl"}                           # NHL has no *PROT series -> no NHL player YES

# Posted product needed for ~80-90% fill attainment (Q7, 162 placed tickets Nov 30 - Dec 26).
P_NEED = {100: 140.0, 250: 600.0, 500: 1100.0}
GATE_MARGIN = 0.10      # nats, covers re-quote drift (CLA-078: 1.8-2.1%)
TRIM_CAP = 0.35         # nats above ln(P_NEED): extra length buys ~nothing (Q6) but costs P(win)
TICK = 0.0001           # combo price grid (161/162 fills on it, Q8; CLA-394 P7)

# Line-relative distance thresholds (points/goals beyond the close on the winning side).
DIST = {
    ("nba", "total_no"): 25.0,     # Q4: 140/147 = 95.2% (walk-forward pred 92.4%)
    ("nba", "total_yes"): 25.0,    # Q4: 139/147 = 94.6%; Nov block 35/39 -> keep shadow
    ("nba", "teamtotal_no"): 14.0, # [S] half the game-total gap; CLA-073 has no team-total table
    ("nba", "teamtotal_yes"): 14.0,
    ("nfl", "total_yes"): 21.0,    # CLA-073: 96.5% at 21 under
    ("nfl", "total_no"): 21.0,     # [S] symmetric with the YES floor
    ("ncaaf", "total_no"): 24.0,   # CLA-073: 94.9%
}

# NHL total goals: P(total < k) for rung k ("-k" ticker = Over k-0.5). Q3.
NHL_PRIOR_NO = {9: 0.825, 10: 0.926, 11: 0.953, 12: 0.986}     # 2023-24..2025-26, 3,935 games
NHL_SEASON_NO = {9: 0.817, 10: 0.923, 11: 0.942, 12: 0.982}    # 2026-27 to Dec 22, 600 games
NHL_MIN_RUNG = 11          # Over 10.5 or higher
NHL_CAP_PER_TICKET = 2


def nhl_base_no(rung, season=NHL_SEASON_NO, prior=NHL_PRIOR_NO, w_season=0.5):
    """As-of base rate for NHL NO Over (rung-0.5). Refit season-to-date from games before build."""
    if rung not in prior:
        return 0.999 if rung > max(prior) else None
    return w_season * season.get(rung, prior[rung]) + (1 - w_season) * prior[rung]


def p_leg(leg):
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is None or ask is None:              # CLA-394 parity defect: never halve a missing bid
        return None
    if ask - bid > 0.05 or leg.get("size", 0) < 5:
        return None
    return (ask + bid) / 2


def vetoes(leg, now_utc):
    v = []
    if leg["sport"] not in CORE_LIVE:
        v.append("V9")
    if leg["quote_ts"] >= leg["start_utc"] - 120 or now_utc >= leg["start_utc"]:
        v.append("V1")
    if p_leg(leg) is None:
        v.append("V2")
    if leg["ask"] >= 0.98:
        v.append("V6")
    if leg["cls"] == "player_no":
        v.append("U3")
    if leg["cls"] == "player_yes" and (not leg.get("is_prot") or leg["sport"] not in PROT_SPORTS):
        v.append("U2")
    if leg["cls"] == "player_yes" and leg.get("star_status") != "active":
        v.append("V8")
    base = leg.get("base_rate")                 # as-of base rate for team/game tail rungs
    if base is not None and leg["ask"] - base > 0.08:
        v.append("V12")                         # quote far richer than history: in-play or stale
    return v


def klass(leg):
    a, m = leg["ask"], p_leg(leg)
    cls, sp = leg["cls"], leg["sport"]
    if cls == "game_win_side" and 0.80 <= a <= 0.95:
        return "K1"
    if cls == "player_yes" and leg.get("is_prot") and a >= 0.96 and m is not None and m >= 0.955:
        return "K2"
    if cls in ("spread_no", "puckline_no", "alt_spread_no"):
        return "K3b_SHADOW"                     # Q1/Q2: -0.2 pp overall, folds +10.5 / -3.9
    if cls in ("total_no", "total_yes", "teamtotal_no", "teamtotal_yes") and 0.85 <= a <= 0.955:
        if sp == "nhl" and cls == "total_no":
            base = nhl_base_no(leg["rung"])
            if leg["rung"] >= NHL_MIN_RUNG and base is not None and a <= base - 0.01:
                return "K3a"
            return "K3a_SHADOW_NHL"
        if sp == "nhl" and cls == "total_yes" and leg["rung"] <= 3:   # Over 2.5 floor, 97.0% (CLA-073)
            return "K3a"
        need = DIST.get((sp, cls))
        if need is not None and leg.get("dist_from_close") is not None and leg["dist_from_close"] >= need:
            return "K3a"
        return "K4"
    return "K4"


def capacity(legs):
    return sum(-math.log(l["ask"]) for l in legs)


def rung_gate(target):
    if target >= 1000:
        return None                             # L7: quote-gated, see build_rung
    return math.log(P_NEED[target]) + GATE_MARGIN


def build_rung(pool, target, now_utc, exposure_ok, quote_ticks=None):
    """exposure_ok(leg) -> bool implements E1-E4 and I3 (nested rungs count once).

    Returns a decision dict; the placer's dry run does the re-quote (V7) afterwards.
    """
    if target >= 1000:
        if quote_ticks is None or quote_ticks > 10:
            return {"status": "SKIPPED", "target": target, "reason": "L7_no_quote_at_or_under_10_ticks"}
        need = math.log(1000.0 / 0.62) + GATE_MARGIN   # planning only once a quote exists
    else:
        need = rung_gate(target)
    ok = []
    for l in pool:
        l["_v"], l["_k"] = vetoes(l, now_utc), klass(l)
        if not l["_v"] and l["_k"] in ("K1", "K2", "K3a"):
            ok.append(l)
    order = {"K1": 0, "K3a": 1, "K2": 2}
    ok.sort(key=lambda l: (order[l["_k"]], -p_leg(l), l["ticker"]))    # deterministic tie order
    ticket, games, players, n_prot, n_nhl = [], set(), set(), 0, 0
    for l in ok:
        g = l["game"]
        if l["_k"] in ("K1", "K3a") and g in games:
            continue                            # I1: one game leg per game before L3
        if l["_k"] == "K2" and (n_prot >= 6 or l["player"] in players):
            continue
        if l["_k"] == "K3a" and l["sport"] == "nhl" and n_nhl >= NHL_CAP_PER_TICKET:
            continue
        if not exposure_ok(l):
            continue                            # I4: next candidate is another player, never a tighter rung
        ticket.append(l)
        games.add(g)
        if l["_k"] == "K2":
            n_prot += 1
            players.add(l["player"])
        if l["_k"] == "K3a" and l["sport"] == "nhl":
            n_nhl += 1
    c = capacity(ticket)
    if c < need:
        return {"status": "SKIPPED", "target": target, "capacity": round(c, 3), "need": round(need, 3),
                "reason": "L1_capacity"}
    # Trim: drop the lowest-p non-anchor legs while capacity stays above need, then enforce the cap.
    trimmed = sorted(ticket, key=lambda l: (l["_k"] == "K2", p_leg(l)))
    while trimmed and capacity(trimmed) - (-math.log(trimmed[0]["ask"])) >= need and trimmed[0]["_k"] != "K2":
        trimmed.pop(0)
    c = capacity(trimmed)
    return {"status": "READY_FOR_REQUOTE" if c <= need + TRIM_CAP else "TRIM_FAILED",
            "target": target, "legs": trimmed, "capacity": round(c, 3), "need": round(need, 3),
            "posted": round(math.exp(c)), "exp_misses": round(sum(1 - p_leg(l) for l in trimmed), 2),
            "p_win_mid": math.exp(sum(math.log(p_leg(l)) for l in trimmed))}


def fill_multiple(ticks):
    """Kalshi combo fill on the $0.0001 grid (ex-fee): 10 ticks -> 1000x, 11 -> 909x, 12 -> 833x."""
    return 1.0 / (ticks * TICK)


def dabble16(pool):
    """D1 v2: rank by raw pf (no NBA-less haircut); D2 caps; D4 floor; exactly 16 legs or None."""
    pool = [l for l in pool if l["sport"] in CORE_LIVE and l.get("pf") is not None]
    pool.sort(key=lambda l: (-l["pf"], l["leg_id"]))
    chosen, per_game, per_player, per_block = [], {}, set(), {}
    for l in pool:
        blk = (l["team"], l["sport"], l["date"])
        if per_game.get(l["game"], 0) >= 2 or l["player"] in per_player or per_block.get(blk, 0) >= 6:
            continue
        if l["pf"] < 0.65 and any(x["pf"] >= 0.65 for x in pool if x not in chosen and x is not l):
            continue
        chosen.append(l)
        per_game[l["game"]] = per_game.get(l["game"], 0) + 1
        per_player.add(l["player"])
        per_block[blk] = per_block.get(blk, 0) + 1
        if len(chosen) == 16:
            break
    if len(chosen) != 16:
        return None                             # never ship 15 or 17
    p16 = math.exp(sum(math.log(l["pf"]) for l in chosen))
    return {"legs": chosen, "p16": p16, "n_ge_80": sum(l["pf"] >= 0.80 for l in chosen),
            "card_warning": "P16 under 1%" if p16 < 0.01 else None}
