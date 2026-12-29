#!/usr/bin/env python3
"""CLA-405 leg-selection rules v2 (follow-through on CLA-356). RESEARCH / SHADOW ONLY.

Pure functions; no network, no database, no order placement. Reads a prewarm-style pool JSON
(list of legs or {"legs": [...]}) and writes shadow rows. Nothing here is wired to the placer.

Changes against the CLA-356 prototype (section numbers refer to the CLA-405 report):
  V2-1  capacity gate = product over games of the top-3 multiplier contributions (safest rung per
        player); CLA-356's code used no game cap (never blocks) and its text used the 3 safest (too strict).
  V2-2  *PROT YES probability = min(protected mid, standard-twin mid) when the twin is quoted; ask >= 0.96 kept.
  V2-3  Protected Picks is void protection, not the one-miss collection: P(<=1 miss) is display only.
  V2-4  posted multiplier <= 1.25 x target (T1) and fair price >= 5 ticks (T2), from CLA-394.
  V2-5  NHL teammates form one exposure unit for wave caps (co-miss ~3x); not a per-ticket cap.
  V2-6  Dabble: rank by raw mid with an explicit tie order; the C2 veto is lifted only for the
        96c/kappa parts (lint PASS kept); no shrink re-ranking.
  V2-7  boosters (totals, team totals, spreads, ML) one per game, from games with no other leg.

Run the self-check and the Dec 28 worked example:
  python3 -I research/claude_architect/reports/CLA-405_scripts/cla405_rules.py \
      research/claude_architect/reports/CLA-405_scripts/pool_snapshot_latest_2114.json
"""
import json, math, sys, collections

SCHEMA_LEG = "cla405.leg_rules.leg.v2"
SCHEMA_TICKET = "cla405.leg_rules.ticket.v2"
CORE_LIVE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}          # NCAAB excluded from live tickets
OUT_OF_SCOPE_HINTS = ("SOCCER", "EPL", "UCL", "MLS", "ATP", "WTA", "ITF", "UFC", "DARTS", "CRICKET", "EUROLEAGUE")
YES_ONLY_PREFIX = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE")
EMPTY_BID = 0.30
MAX_WIDTH = 0.05
FLOOR = 0.85
BOOST_FLOOR = 0.90
PROT_ASK_MIN = 0.96
CORE_P_MAX = 0.96
ASK_MAX_KALSHI = 0.98
KAPPA_MIN = 0.75            # efficiency only (FT1: no accuracy difference by kappa)
MAX_PER_GAME = 3
RUNG_MARGIN = 1.08
POSTED_OVER_TARGET_MAX = 1.25
TICK = 0.0001
MIN_FAIR_TICKS = 5
EPS = 1e-9


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def normalise(raw):
    """Map a prewarm-pool leg (or a CLA-356-style leg) onto the fields the rules use."""
    t = raw.get("ticker") or raw.get("t") or ""
    series = (raw.get("series") or t.split("-")[0]).upper()
    side = (raw.get("side") or "yes").lower()
    bid = _f(raw.get("side_bid", raw.get("bid", raw.get("b"))))
    ask = _f(raw.get("side_ask", raw.get("ask", raw.get("a"))))
    sport = (raw.get("sport") or raw.get("sp") or "").lower()
    game = raw.get("game_key") or raw.get("g") or (t.split("-")[1] if t.count("-") >= 1 else t)
    lt = (raw.get("leg_type") or "").lower()
    is_prop = bool(raw.get("is_prop")) or lt.startswith("prot_") or lt.startswith("prop") or raw.get("cl") in ("B_STD_YES", "C_NO_CEIL")
    player = raw.get("player") or raw.get("sub") or (t.split("-")[2] if is_prop and t.count("-") >= 3 else None)
    team = raw.get("team") or (player[:3] if isinstance(player, str) and player.isupper() else None)
    return {"ticker": t, "series": series, "side": side, "bid": bid, "ask": ask, "sport": sport,
            "game_key": game, "is_prop": is_prop, "player": player, "team": team, "leg_type": lt,
            "protected": bool(raw.get("protected") or series.endswith("PROT")),
            "lint": raw.get("lint_status") or raw.get("st") or ("PASS" if not is_prop or side == "yes" else None),
            "std_twin_mid": _f(raw.get("std_twin_mid")), "y": raw.get("y"), "start_utc": raw.get("start_utc")}


def leg_class(l):
    s, side = l["series"], l["side"]
    if l["is_prop"] and side == "yes":
        return "C1_PROT_YES" if l["protected"] else "REJECT_STD_YES"
    if l["is_prop"]:
        return "C2_NO_CEIL"
    if "TEAMTOTAL" in s or "TOTAL" in s:
        return "C3_TOTAL_NO" if side == "no" else "C5_TOTAL_YES"
    if "SPREAD" in s:
        return "C4_SPREAD_NO" if side == "no" else "REJECT_SPREAD_YES"
    if "GAME" in s and side == "yes":
        return "C5_ML_YES"
    return "REJECT_OTHER"


def gate(raw, floor=FLOOR, dabble=False):
    l = normalise(raw)
    v = []
    if l["sport"] not in CORE_LIVE or any(h in l["series"] for h in OUT_OF_SCOPE_HINTS):
        v.append("U1_scope")
    if l["series"].startswith(YES_ONLY_PREFIX) and l["side"] == "no":
        v.append("U2_yes_only_event")
    if l["sport"] == "nhl" and l["is_prop"] and l["side"] == "yes":
        v.append("U3_no_nhl_prot_series")
    bid, ask = l["bid"], l["ask"]
    if bid is None or ask is None or not (0 < ask < 1):
        v.append("Q0_no_quote"); bid, ask = bid or 0.0, ask or 0.99
    qs = "empty_book" if bid < EMPTY_BID else ("wide" if ask - bid > MAX_WIDTH + EPS else "tight")
    if qs != "tight":
        v.append("Q1Q2_" + qs)
    mid = (bid + ask) / 2
    c = leg_class(l)
    p = mid
    if c == "C1_PROT_YES" and l["std_twin_mid"] is not None:
        p = min(mid, l["std_twin_mid"])                          # V2-2
    kap = math.log(ask) / math.log(p) if 0 < p < 1 and 0 < ask < 1 else 0.0
    if c.startswith("REJECT"):
        v.append(c)
    if p < max(FLOOR, floor) - EPS:
        v.append("Q4_floor")
    if not dabble and ask >= ASK_MAX_KALSHI - EPS:
        v.append("K1_ask_ge_98_kalshi")                          # CLA-363 walk-forward veto (efficiency)
    if c == "C1_PROT_YES" and ask < PROT_ASK_MIN - EPS:
        v.append("C1_prot_ask_lt_96")
    if c == "C2_NO_CEIL":
        if l["lint"] != "PASS":
            v.append("C2_lint_not_pass")
        if not dabble and p >= CORE_P_MAX - EPS:
            v.append("C2_p_ge_96_kalshi")                        # efficiency veto, Kalshi only (V2-6)
        if not dabble and kap < KAPPA_MIN:
            v.append("C2_kappa_lt_075_kalshi")
    if c in ("C3_TOTAL_NO", "C4_SPREAD_NO", "C5_TOTAL_YES", "C5_ML_YES") and p < BOOST_FLOOR - EPS:
        v.append("C3C5_floor_090")
    tier = {"C1_PROT_YES": "ANCHOR", "C2_NO_CEIL": "CORE"}.get(c, "BOOSTER" if c[:2] in ("C3", "C4", "C5") else "REJECT")
    return dict(l, cls=c, tier=tier, quote_state=qs, mid=round(mid, 4), p_leg=round(p, 4),
                kappa=round(kap, 4), veto=v, admit=not v)


def player_key(l):
    return f"{l['game_key']}|{l['player']}" if l["is_prop"] and l["player"] else None


def capacity(admitted, max_per_game=MAX_PER_GAME):
    """V2-1: upper bound on the posted multiplier under the caps (safest rung per player,
    then the largest multiplier contributions per game, boosters one per game)."""
    safest = {}
    for l in admitted:
        k = player_key(l) or l["ticker"]
        if k not in safest or (l["p_leg"], -l["ask"]) > (safest[k]["p_leg"], -safest[k]["ask"]):
            safest[k] = l
    props, boost = collections.defaultdict(list), collections.defaultdict(list)
    for l in safest.values():
        (boost if l["tier"] == "BOOSTER" else props)[l["game_key"]].append(-math.log(l["ask"]))
    tot = 0.0
    for g in set(props) | set(boost):
        xs = sorted(props.get(g, []), reverse=True)
        tot += max(sum(xs[:max_per_game]), max(boost.get(g, [0.0])))   # a booster game holds nothing else
    return math.exp(tot)


def build_ticket(pool, M, floor=FLOOR, capped_players=frozenset(), max_anchors=2, policy="R3"):
    g = [gate(x, floor) for x in pool]
    ok = [l for l in g if l["admit"]]
    cap = capacity(ok)
    res = {"target": M, "capacity_mult": round(cap, 2), "policy": policy, "checks_failed": []}
    if cap < RUNG_MARGIN * M:
        res.update(built=False, reason="L1_capacity", legs=[])
        return res
    safest = {}
    for l in ok:
        k = player_key(l) or l["ticker"]
        if k in capped_players:
            continue                                             # I6: switch player, never a tighter rung
        if policy == "R2" and l["tier"] == "CORE":
            safest[l["ticker"]] = l
        elif k not in safest or (l["p_leg"], -l["ask"]) > (safest[k]["p_leg"], -safest[k]["ask"]):
            safest[k] = l
    order = lambda l: (-l["kappa"], -l["p_leg"], l["ask"] - l["mid"], l["ticker"])
    anchors = sorted([l for l in safest.values() if l["tier"] == "ANCHOR"], key=lambda l: (-l["p_leg"], l["ticker"]))
    core = sorted([l for l in safest.values() if l["tier"] == "CORE"], key=order)
    boost = sorted([l for l in safest.values() if l["tier"] == "BOOSTER"], key=order)
    legs, per_game, players, units, lm = [], collections.Counter(), set(), set(), 0.0
    target, ceiling = math.log(M), math.log(POSTED_OVER_TARGET_MAX * M)
    for group in (anchors[:max_anchors], core, boost):
        for l in group:
            if lm >= target - EPS:
                break
            gk, pk = l["game_key"], player_key(l)
            if l["tier"] == "BOOSTER" and per_game[gk]:
                continue                                         # I5 / V2-7
            if l["tier"] != "BOOSTER" and any(x["tier"] == "BOOSTER" and x["game_key"] == gk for x in legs):
                continue
            if per_game[gk] >= MAX_PER_GAME:
                continue                                         # I3
            if pk and pk in players:
                continue                                         # I1 / I2
            step = -math.log(l["ask"])
            if lm + step > ceiling and lm + step >= target:
                continue                                         # V2-4 T1: try a smaller step
            legs.append(l); per_game[gk] += 1; lm += step
            if pk:
                players.add(pk)
    lp = sum(math.log(l["p_leg"]) for l in legs)
    posted = math.exp(lm)
    fair_ticks = 1.0 / posted / TICK if legs else None
    if fair_ticks is not None and fair_ticks < MIN_FAIR_TICKS:
        res["checks_failed"].append("T2_fair_price_under_5_ticks")
    res.update(built=lm >= target - EPS and not res["checks_failed"], legs=legs, n_legs=len(legs),
               n_games=len(per_game), max_legs_per_game=max(per_game.values(), default=0),
               posted_mult=round(posted, 2), p_win=math.exp(lp), R=math.exp(lp + lm),
               lam=sum(1 - l["p_leg"] for l in legs),
               p_le1_display=math.exp(lp) * (1 + sum((1 - l["p_leg"]) / l["p_leg"] for l in legs)),
               fair_ticks=round(fair_ticks, 2) if fair_ticks else None)
    if not res["built"] and "reason" not in res:
        res["reason"] = "did_not_reach_target" if lm < target - EPS else "tick_check"
    return res


def build_dabble16(pool, max_per_game=2):
    g = [gate(x, 0.90, dabble=True) for x in pool]
    ok = [l for l in g if l["admit"]]
    ok.sort(key=lambda l: (-l["p_leg"], -(l["bid"] or 0), l["ask"] - l["mid"], l["ticker"]))  # explicit tie order
    for cap in (max_per_game, 3):
        legs, players, games = [], set(), collections.Counter()
        for l in ok:
            pk = player_key(l)
            if (pk and pk in players) or games[l["game_key"]] >= cap:
                continue
            if not l["is_prop"] and games[l["game_key"]]:
                continue                                         # one game-line leg per game, alone
            legs.append(l); games[l["game_key"]] += 1
            if pk:
                players.add(pk)
            if len(legs) == 16:
                p = math.prod(x["p_leg"] for x in legs)
                return {"legs": legs, "p16": p, "p_ge15": p * (1 + sum((1 - x["p_leg"]) / x["p_leg"] for x in legs)),
                        "game_cap": cap, "flag_low_p16": p < 0.40}
    return {"legs": [], "reason": "cannot_fill_16_with_admitted_legs", "admitted": len(ok)}


def leg_row(l, built_at, slate):
    return {"schema": SCHEMA_LEG, "built_at": built_at, "slate": slate, "ticker": l["ticker"], "side": l["side"],
            "sport": l["sport"], "series": l["series"], "class": l["cls"], "tier": l["tier"], "is_prot": l["protected"],
            "bid": l["bid"], "ask": l["ask"], "width": None if l["bid"] is None else round(l["ask"] - l["bid"], 4),
            "quote_state": l["quote_state"], "mid": l["mid"], "std_twin_mid": l["std_twin_mid"], "p_leg": l["p_leg"],
            "kappa": l["kappa"], "game_key": l["game_key"], "player_key": player_key(l),
            "exposure_unit": (f"{l['game_key']}|{l['team']}" if l["sport"] == "nhl" and l["is_prop"] else player_key(l) or l["ticker"]),
            "veto": l["veto"], "admit_kalshi": l["admit"], "outcome": None}


def _selfcheck():
    mk = lambda **k: dict({"sport": "nba", "side": "no", "bid": 0.88, "ask": 0.89, "game_key": "G1"}, **k)
    assert gate(mk(ticker="KXNBATOTAL-G1-250", series="KXNBATOTAL"))["admit"] is False      # 0.885 < 0.90 booster floor
    assert gate(mk(ticker="KXNBATOTAL-G1-250", series="KXNBATOTAL", bid=0.92, ask=0.93))["admit"]
    assert "Q1Q2_wide" in gate(mk(ticker="KXNBATOTAL-G1-250", series="KXNBATOTAL", bid=0.90, ask=0.97))["veto"]
    assert "C1_prot_ask_lt_96" in gate(mk(ticker="KXNBAPTSPROT-G1-AAA1-10", series="KXNBAPTSPROT", side="yes",
                                          leg_type="prot_yes_floor", bid=0.93, ask=0.95, player="AAA1"))["veto"]
    a = gate(mk(ticker="KXNBAPTSPROT-G1-AAA1-10", series="KXNBAPTSPROT", side="yes", leg_type="prot_yes_floor",
                bid=0.96, ask=0.97, player="AAA1", std_twin_mid=0.95))
    assert a["p_leg"] == 0.95 and a["admit"]
    assert "U1_scope" in gate(mk(sport="ncaab", ticker="KXNCAAMBTOTAL-G1-150", series="KXNCAAMBTOTAL", bid=0.92, ask=0.93))["veto"]
    assert "U2_yes_only_event" in gate(mk(ticker="KXNBAGAME-G1-BOS", series="KXNBAGAME", bid=0.92, ask=0.93))["veto"]
    # capacity: two games, three core legs each at ask .89 -> (1/.89)^6
    legs = [gate(mk(ticker=f"KXNBAPTS-G{g}-P{i}-20", series="KXNBAPTS", game_key=f"G{g}", player=f"P{g}{i}",
                    leg_type="prop_no", lint_status="PASS")) for g in (1, 2) for i in range(5)]
    assert abs(capacity(legs) - (1 / 0.89) ** 6) < 1e-6
    return "selfcheck ok"


if __name__ == "__main__":
    print(_selfcheck())
    if len(sys.argv) > 1:
        d = json.load(open(sys.argv[1]))
        pool = d["legs"] if isinstance(d, dict) else d
        built_at = d.get("generated_pt") if isinstance(d, dict) else None
        gl = [gate(x) for x in pool]
        cnt = collections.Counter(v for l in gl for v in (l["veto"] or ["ADMIT"]))
        print("pool legs", len(pool), "admitted", sum(l["admit"] for l in gl), dict(cnt))
        for l in gl:
            if l["admit"]:
                print("  ADMIT", l["cls"], l["ticker"], l["side"], l["bid"], l["ask"], "p", l["p_leg"], "k", l["kappa"])
        print("capacity (3 player legs per game, or one booster alone)", round(capacity([l for l in gl if l["admit"]]), 2))
        for M in (100, 250, 500, 1000):
            t = build_ticket(pool, M)
            print("rung", M, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in t.items() if k != "legs"})
        dz = build_dabble16(pool)
        print("dabble16", {k: v for k, v in dz.items() if k != "legs"})
        with open(sys.argv[1].replace(".json", "_cla405_shadow_legs.jsonl"), "w") as f:
            for l in gl:
                f.write(json.dumps(leg_row(l, built_at, "2026-12-28")) + "\n")
