#!/usr/bin/env python3
"""CLA-733 post-mortem and pre-bet audit add-ons to CLA-707 gate v3 (research prototype).

Pure functions. No network, no database, no order or RFQ calls. Not executed in the
CLA-733 runner (python3 needed approval); the self-test expectations are the inline jq
outputs saved beside this file (t1..t8 JSON).

Adds four things CLA-707 lacked:
  1. pick_in_unit(): accuracy-first selection inside an independence unit. rho is a
     tie-break only among candidates within RHO_TIE_MID_TOL of the best mid
     (fixes the CLA-707 S707-1 rule; see report section 3.2).
  2. markup_log() / fill_mult_est(): RFQ fill estimate with same-game concentration
     (ln maxg) instead of the leg-count-only table (report section 3.3).
  3. pruned_counterfactual(): two-sided dollar counterfactual of a settled ticket cut
     to its gate-pass legs, at an estimated fill (report section 3.1).
  4. dabble16(): exactly-16 or SHORT, with a reporting-only NBA 97c+ shrink
     (report section 3.4). Never pads, never returns a slip that is not 16 legs.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA_PM = "cla733.postmortem.v1"
SCHEMA_PICK = "cla733.unit_pick.v1"

RHO_TIE_MID_TOL = 0.005          # rho may only choose among legs within 0.5c of the best mid
# Pregame fill markup model, CLA-733 T3 (M1_pregame, 163 tickets, 14 dates).
# log(fill P / prod ask) = c + b_n ln n + b_g ln maxg + class shares.  Descriptive only.
MARKUP_COEF = {
    "const": -0.452, "ln_n": 0.131, "ln_maxg": 0.324,
    "f_prot": -0.038, "f_gl_no": 0.077, "f_gl_yes": 0.106,
}
# CLA-707 leg-count table (all 230 fills, includes in-play) kept for comparison.
MARKUP_TABLE = [(6, -0.006), (12, 0.151), (26, 0.385), (50, 0.577), (10**9, 1.020)]
NBA_TOP_SHRINK = {"min_mid": 0.97, "delta": -0.022}   # reporting only (T7: 95.2 vs 97.4)
POSTED_TARGETS = {"50X": 110, "100X": 220, "250X": 650, "500X": 1600, "1000X": 2200}
OK_ACTIONS = {"ANCHOR_OK", "CORE_OK", "BOOSTER_OK"}


def mid_of(leg: Mapping[str, Any]) -> Optional[float]:
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None:
        return leg.get("mid")
    return (a + b) / 2.0


def rho(leg: Mapping[str, Any]) -> Optional[float]:
    a, m = leg.get("ask"), mid_of(leg)
    if a is None or m is None or not (0 < m <= a < 1):
        return None
    return math.log(a / m) / math.log(1.0 / a)


def pick_in_unit(cands: Sequence[Mapping[str, Any]], mode: str = "accuracy") -> Optional[Dict[str, Any]]:
    """One leg per independence unit.

    accuracy (default, live-eligible after sign-off): highest mid; rho breaks ties only
    among candidates within RHO_TIE_MID_TOL of that mid; then lowest ask.
    multiplier: lowest ask (CLA-707 mode M, report only).
    rho_raw: lowest rho (CLA-707 S707-1 as written; report only - T2 shows it drops hit
    rate 4.5 pp per unit).
    """
    c = [dict(x) for x in cands if mid_of(x) is not None and x.get("ask") is not None]
    if not c:
        return None
    if mode == "multiplier":
        best = min(c, key=lambda x: x["ask"])
    elif mode == "rho_raw":
        best = min(c, key=lambda x: (rho(x) if rho(x) is not None else 9e9))
    else:
        top = max(mid_of(x) for x in c)
        tied = [x for x in c if mid_of(x) >= top - RHO_TIE_MID_TOL - 1e-12]
        best = min(tied, key=lambda x: ((rho(x) if rho(x) is not None else 9e9), x["ask"]))
    best["_pick_mode"] = mode
    best["_rho"] = rho(best)
    return best


def markup_table(n: int) -> float:
    for cap, v in MARKUP_TABLE:
        if n <= cap:
            return v
    return MARKUP_TABLE[-1][1]


def ticket_shape(legs: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    n = len(legs)
    games: Dict[str, int] = {}
    for x in legs:
        games[x.get("game_key", "")] = games.get(x.get("game_key", ""), 0) + 1
    prot = sum(1 for x in legs if x.get("prot"))
    gl_no = sum(1 for x in legs if not x.get("prot") and x.get("side") == "no")
    gl_yes = n - prot - gl_no
    return {"n": n, "maxg": max(games.values()) if games else 0, "n_games": len(games),
            "f_prot": prot / n if n else 0.0, "f_gl_no": gl_no / n if n else 0.0,
            "f_gl_yes": gl_yes / n if n else 0.0}


def markup_log(shape: Mapping[str, Any]) -> float:
    k = MARKUP_COEF
    return (k["const"] + k["ln_n"] * math.log(shape["n"]) + k["ln_maxg"] * math.log(max(shape["maxg"], 1))
            + k["f_prot"] * shape["f_prot"] + k["f_gl_no"] * shape["f_gl_no"] + k["f_gl_yes"] * shape["f_gl_yes"])


def fill_mult_est(legs: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    if not legs:
        return {"posted": None, "fill_est": None}
    posted = 1.0
    fair = 1.0
    for x in legs:
        posted /= x["ask"]
        m = mid_of(x)
        fair = fair / m if m else float("nan")
    sh = ticket_shape(legs)
    mk = markup_log(sh)
    fill = posted / math.exp(mk)
    return {"posted": posted, "fair_mid": fair, "markup_log": mk, "fill_est": fill,
            "rungs_reachable_posted": {r: posted >= t for r, t in POSTED_TARGETS.items()},
            "rungs_reachable_fill": {r: fill >= float(r[:-1]) for r in POSTED_TARGETS},
            **sh}


def pruned_counterfactual(ticket: Mapping[str, Any], legs: Sequence[Mapping[str, Any]],
                          strict_v3: bool = True) -> Dict[str, Any]:
    """Two-sided counterfactual for one settled ticket. legs carry ask, hit, ok, cls."""
    def kept(x):
        return bool(x.get("ok")) and (not strict_v3 or x.get("cls") != "prop_no_ceiling")
    K = [x for x in legs if kept(x) and x.get("ask") is not None]
    R = [x for x in legs if not kept(x)]
    out = {"schema": SCHEMA_PM, "ticket": ticket.get("tk"), "gate": "v3" if strict_v3 else "v2",
           "actual_win": ticket.get("win"), "actual_fill_P": ticket.get("P"),
           "n_legs": len(legs), "n_kept": len(K),
           "removed_miss": sum(1 for x in R if x.get("hit") == 0),
           "removed_hit": sum(1 for x in R if x.get("hit") == 1),
           "kept_miss": sum(1 for x in K if x.get("hit") == 0)}
    if not K:
        out.update({"pruned_status": "NO_TICKET", "pruned_win": None, "est_return_per_1": 0.0})
        return out
    pa = 1.0
    for x in K:
        pa *= x["ask"]
    ps = min(pa * math.exp(markup_table(len(K))), 0.995)
    win = int(all(x.get("hit") == 1 for x in K))
    out.update({"pruned_status": "RESCUED" if (win and not ticket.get("win")) else
                ("KEPT_WIN" if win else "STILL_LOST"),
                "pruned_win": win, "pruned_posted": 1.0 / pa, "pruned_fill_P_est": ps,
                "est_return_per_1": win / ps, "exp_return_per_1_at_ask": pa / ps})
    return out


def dabble16(cands: Iterable[Mapping[str, Any]], per_game_cap: int = 2,
             exclude_ncaab: bool = True) -> Dict[str, Any]:
    """Accuracy-first 16-leg list. Returns OK_16 with exactly 16 legs, or SHORT(n)."""
    units: Dict[str, List[Mapping[str, Any]]] = {}
    for x in cands:
        if exclude_ncaab and str(x.get("sport", "")).upper() == "NCAAB":
            continue
        if x.get("action") not in OK_ACTIONS and x.get("action") is not None:
            continue
        units.setdefault(x["indep_unit"], []).append(x)
    picks = [p for p in (pick_in_unit(v) for v in units.values()) if p]
    by_game: Dict[str, List[Dict[str, Any]]] = {}
    for p in sorted(picks, key=lambda x: -mid_of(x)):
        g = by_game.setdefault(p.get("game_key", ""), [])
        if len(g) < per_game_cap:
            g.append(p)
    flat = sorted([p for g in by_game.values() for p in g], key=lambda x: -mid_of(x))[:16]
    if len(flat) < 16:
        return {"status": "SHORT", "n": len(flat), "legs": [], "note": "do not pad; slips are exactly 16"}

    def p_rep(x):
        m = mid_of(x)
        if str(x.get("sport", "")).upper() == "NBA" and m >= NBA_TOP_SHRINK["min_mid"]:
            return m + NBA_TOP_SHRINK["delta"]
        return m
    p_all_mid = math.prod(mid_of(x) for x in flat)
    p_all_rep = math.prod(p_rep(x) for x in flat)
    return {"status": "OK_16", "n": 16, "legs": [x.get("ticker") for x in flat],
            "exp_hits_mid": sum(mid_of(x) for x in flat), "exp_hits_shrunk": sum(p_rep(x) for x in flat),
            "p_all_mid": p_all_mid, "p_all_shrunk": p_all_rep, "per_game_cap": per_game_cap,
            "nhl_note": "finalize NHL legs after goalie/injury reports (~2:30 PM PT)"}


# ---------------------------------------------------------------- self-test
def _selftest() -> int:
    fails = []

    def chk(name, cond):
        if not cond:
            fails.append(name)

    # rho golden (CLA-707): ask .97 bid .96 -> 0.1696
    chk("rho", abs(rho({"ask": 0.97, "bid": 0.96}) - 0.1696) < 1e-3)
    # accuracy pick ignores lower-rho tighter rung
    a = {"ticker": "safe", "ask": 0.98, "bid": 0.96, "game_key": "g"}   # mid .97, rho ~0.505
    b = {"ticker": "tight", "ask": 0.90, "bid": 0.89, "game_key": "g"}  # mid .895, rho ~0.053
    chk("pick_accuracy", pick_in_unit([a, b])["ticker"] == "safe")
    chk("pick_rho_raw", pick_in_unit([a, b], "rho_raw")["ticker"] == "tight")
    c = {"ticker": "safe_tight_quote", "ask": 0.975, "bid": 0.965, "game_key": "g"}  # mid .97, lower rho
    chk("pick_tie", pick_in_unit([a, b, c])["ticker"] == "safe_tight_quote")
    # markup model: doubling maxg adds 0.324 ln2
    s1 = {"n": 20, "maxg": 2, "f_prot": 0, "f_gl_no": 0, "f_gl_yes": 0}
    s2 = dict(s1, maxg=4)
    chk("markup_maxg", abs((markup_log(s2) - markup_log(s1)) - 0.324 * math.log(2)) < 1e-9)
    # pruned counterfactual: blocked miss removed -> RESCUED
    legs = [{"ask": 0.97, "hit": 1, "ok": True, "cls": "prot_yes"},
            {"ask": 0.90, "hit": 0, "ok": False, "cls": "prot_yes"},
            {"ask": 0.93, "hit": 1, "ok": True, "cls": "prop_no_ceiling"}]
    r3 = pruned_counterfactual({"tk": "t", "win": 0, "P": 0.5}, legs, strict_v3=True)
    chk("pruned_v3_n", r3["n_kept"] == 1 and r3["pruned_status"] == "RESCUED")
    r2 = pruned_counterfactual({"tk": "t", "win": 0, "P": 0.5}, legs, strict_v3=False)
    chk("pruned_v2_n", r2["n_kept"] == 2 and r2["removed_miss"] == 1)
    # dabble: 15 units -> SHORT, never a short slip
    cands = [{"ticker": f"t{i}", "ask": 0.97, "bid": 0.96, "game_key": f"g{i}", "indep_unit": f"g{i}|GL",
              "sport": "NBA", "action": "CORE_OK"} for i in range(15)]
    d = dabble16(cands)
    chk("dabble_short", d["status"] == "SHORT" and d["legs"] == [])
    cands.append(dict(cands[0], ticker="t15", game_key="g15", indep_unit="g15|GL"))
    d = dabble16(cands)
    chk("dabble_ok16", d["status"] == "OK_16" and len(d["legs"]) == 16)
    chk("dabble_shrink", d["exp_hits_shrunk"] < d["exp_hits_mid"])
    # NCAAB excluded
    nc = [dict(x, sport="NCAAB") for x in cands]
    chk("dabble_ncaab", dabble16(nc)["status"] == "SHORT")
    print("PASS" if not fails else "FAIL " + ",".join(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    print(json.dumps({"usage": "python3 -I cla733_postmortem.py --selftest"}))
