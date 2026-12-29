#!/usr/bin/env python3
"""CLA-274 gap ledger: Python port of the four jq stages.

RESEARCH PROTOTYPE, SHADOW ONLY. NOT EXECUTED in the research runner: every
python3 form was refused there. The jq stages beside this file
(stage_a_leg_anchor.jq, stage_b_ticket_audit.jq, stage_c_dabble16.jq,
stage_d_scorecard.jq) are the reference implementation and produced every
golden under tests/. Run `python3 -I -m unittest test_gap_ledger -v` from this
folder first and trust nothing here until it passes.

Reads JSON lines on stdin, writes JSON lines on stdout. Opens no database,
calls no network, places no order, sends no RFQ.

  python3 -I gap_ledger.py legs      < legs_in.jsonl          (one leg per line)
  python3 -I gap_ledger.py tickets   < tickets_in.jsonl       (one ticket per line)
  python3 -I gap_ledger.py dabble16  < stage_a_rows_one_slate.jsonl
  python3 -I gap_ledger.py scorecard < graded_stage_a_rows.jsonl
"""
from __future__ import annotations

import json
import math
import re
import sys

CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
K = {"wide_frac": 0.37, "prot_full_ask": 0.96, "ask_haircut": 0.01, "fee_rate": 0.07,
     "tight_w": 0.0505, "min_bid": 0.30, "over_tol": 0.03}
_NUM = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


# ---------------------------------------------------------------- jq helpers
def alt(a, b):
    """jq `a // b`: null and false count as missing (0 and "" do not)."""
    return b if a is None or a is False else a


def jq_round(x):
    """jq `round`: half away from zero (Python's round() is half to even)."""
    a = abs(x)
    f = math.floor(a)
    if a - f >= 0.5:
        f += 1
    return -float(f) if x < 0 else float(f)


def rk(x, k):
    """jq `(. * k | round) / k`, null-safe."""
    return None if x is None else jq_round(x * k) / k


def r4(x):
    return rk(x, 10000)


def _jkey(v):
    """Sort key with jq ordering: null < false < true < numbers < strings < arrays."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    if isinstance(v, (list, tuple)):
        return (5, tuple(_jkey(e) for e in v))
    return (6, json.dumps(v, sort_keys=True))


def group_by(rows, f):
    """jq group_by: groups ordered by key, rows keep input order inside a group."""
    out = {}
    for r in rows:
        out.setdefault(_jkey(f(r)), []).append(r)
    return [out[k] for k in sorted(out)]


def pb(ps):
    """Poisson-binomial pmf of the number of MISSES; index 0 is 'every leg hits'."""
    f = [1.0]
    for p in ps:
        f = [(f[j] if j < len(f) else 0.0) * p + (f[j - 1] * (1 - p) if j > 0 else 0.0)
             for j in range(len(f) + 1)]
    return f


def curve(u):
    """CLA-265 frozen quote curve: u = -ln(product of asks) -> q = -ln(fill price)."""
    if u < 2.9957:
        return u - 0.002
    if u < 5.7038:
        return 0.938 * u - 0.0029
    if u < 8.0064:
        return 2.026 + 0.571 * u
    return 5.113 + 0.180 * u


# ------------------------------------------------------------------ stage A
def leg_anchor(x):
    """One input leg -> one cla274.gap_leg.v1 row."""
    g = x.get
    s = str(alt(g("sport"), "")).lower()
    s = {"cbb": "ncaab", "cfb": "ncaaf"}.get(s, s)
    core = s in CORE
    venue = alt(g("venue"), "kalshi")
    tk = alt(g("tk"), "")
    parts = tk.split("-") if tk != "" else []        # jq: "" | split("-") == []
    first = alt(parts[0] if parts else None, "")
    prot = re.search("PROT", first) is not None
    player = len(parts) >= 4
    side = g("side")
    cls = alt(g("cls"), None)
    if cls is None:
        if venue == "dabble":
            cls = "NO_CEIL" if side in ("less", "under", "no") else "YES_PROP"
        elif player:
            cls = "NO_CEIL" if side == "no" else ("PROT_YES" if prot else "YES_PROP")
        elif re.search("TOTAL|SPREAD|WINMARGIN", first):
            cls = "TAIL"
        else:
            cls = "ML"
    ask, bid, cal, twin = g("ask"), g("bid"), g("cal_p"), g("twin_mid")
    w = jq_round((ask - bid) * 1000) / 1000 if ask is not None and bid is not None else None
    if ask is None:
        qs = "none"
    elif bid is None or bid < K["min_bid"]:
        qs = "ask_only" if g("replay") is True else "empty"
    elif w > K["tight_w"]:
        qs = "wide"
    else:
        qs = "tight"
    mid = (ask + bid) / 2 if qs in ("tight", "wide") else None

    if venue == "dabble":
        nv = g("novig_p")
        p, src = (nv, "dabble_novig") if nv is not None else (None, "unpriced")
    elif ask is None:
        p, src = None, "unpriced"
    elif cls == "PROT_YES":
        if twin is not None:
            p, src = min(twin, ask), "prot_twin_mid"
        elif ask >= K["prot_full_ask"]:
            p, src = ask - K["ask_haircut"], "prot_ask96_less_1pp"
        else:
            p, src = ask - (0.09 if ask < 0.85 else (0.04 if ask < 0.90 else 0.07)), "prot_band_haircut"
    elif qs == "tight":
        p, src = mid, "mid"
    elif qs == "wide":
        p, src = ask - K["wide_frac"] * w, "ask_less_0.37_width"
    elif qs == "ask_only":
        p, src = ask - K["ask_haircut"], "replay_ask_less_1pp"
    else:
        p, src = None, "unpriced"

    pg = min(cal, p) if cal is not None and p is not None else p
    c90 = bool(p is not None and p >= 0.90 and (
        venue == "dabble" or qs == "tight"
        or (cls == "PROT_YES" and (twin is not None or ask >= K["prot_full_ask"]))))
    fee = K["fee_rate"] * ask * (1 - ask) if ask is not None else None
    edge = p - ask - fee if p is not None and ask is not None else None
    medge = cal - ask - fee if cal is not None and ask is not None else None
    thr = alt(g("thr"), None)
    if thr is None and parts and _NUM.match(parts[-1]):   # jq: try (last segment | tonumber)
        v = float(parts[-1])
        thr = int(v) if v == int(v) else v
    l20n, l20m = g("l20_n"), g("l20_max")
    z = None
    if cls == "NO_CEIL" and l20n is not None and l20m is not None and thr is not None and l20n >= 10:
        z = 1 if l20m < thr else 0
    tip, logged = g("tip"), g("logged_at")
    inplay = tip is not None and logged is not None and logged >= tip
    eu, ec = g("expo_usd"), g("expo_cap_usd")
    capped = eu is not None and ec is not None and eu >= ec

    fl = []
    if not core:
        fl.append("OUT_OF_SCOPE_SPORT")
    if inplay:
        fl.append("IN_PLAY")
    if p is None:
        fl.append("UNPRICED")
    if qs == "wide":
        fl.append("WIDE_QUOTE")
    if venue == "kalshi" and cls == "YES_PROP":
        fl.append("YES_PROP_NEEDS_PROT")
    if cls == "PROT_YES" and twin is None and ask is not None and ask < K["prot_full_ask"]:
        fl.append("PROT_UNDER_96")
    if cal is not None and p is not None and (cal - p) > K["over_tol"]:
        fl.append("MODEL_ABOVE_MARKET")
    if medge is not None and medge > 0:
        fl.append("MODEL_EDGE_UNPROVEN")
    if capped:
        fl.append("AT_EXPOSURE_CAP")
    if z == 1:
        fl.append("G4_ZERO_REACH_SHADOW")

    if venue != "kalshi":
        ka = "NA"
    elif "OUT_OF_SCOPE_SPORT" in fl or "IN_PLAY" in fl or "UNPRICED" in fl:
        ka = "EXCLUDE"
    elif capped:
        ka = "SWITCH_PLAYER"          # never a tighter rung of the same player
    elif "YES_PROP_NEEDS_PROT" in fl:
        ka = "SWAP_TO_PROT"
    else:
        ka = "OK"
    da = "EXCLUDE" if ("OUT_OF_SCOPE_SPORT" in fl or "IN_PLAY" in fl or p is None) else "USE_P_ANCHOR"

    out = {
        "schema": "cla274.gap_leg.v1", "feed": "CLA274-GAPS", "shadow_only": True,
        "as_of": logged, "slate": (tip[0:10] if tip is not None else g("slate")),
        "venue": venue, "sport": s, "game_id": g("g"), "tip": tip, "ticker": g("tk"), "side": side,
        "leg": alt(g("leg"), alt(g("tk"), "") + ":" + alt(side, "")),
        "unit": alt(g("unit"), parts[2] if player else "-".join(parts[0:2])),
        "ladder": "-".join(parts[0:-1]), "cls": cls, "player": g("player"), "market": g("market"),
        "thr": thr, "ask": ask, "bid": bid, "mid": r4(mid), "width": w, "quote_state": qs,
        "p_model": cal, "p_anchor": r4(p), "p_anchor_src": src, "p_gate": r4(pg),
        "counts_as_90": c90, "tier": ("SECURE90" if c90 else ("PRICED" if p is not None else "UNPRICED")),
        "fee": r4(fee), "edge_at_anchor": r4(edge), "model_edge": r4(medge),
        "model_minus_anchor": (r4(cal - p) if cal is not None and p is not None else None),
        "g4_zero_reach": z, "expo_usd": eu, "expo_cap_usd": ec, "flags": fl,
        "kalshi_action": ka, "dabble_action": da,
    }
    if "y" in x:
        out["y"] = x["y"]
    if "carry" in x:
        out["carry"] = x["carry"]
    return out


# ------------------------------------------------------------------ stage B
def ticket_audit(t):
    """One ticket {ticket_id, venue, slate, stake_usd, posted_multiple, protected_picks, legs} -> audit row."""
    venue = alt(t.get("venue"), "kalshi")
    L = t["legs"]
    n = len(L)
    P = [l for l in L if l.get("p_anchor") is not None]
    ps = [l["p_anchor"] for l in P]
    f = pb(ps)
    pw = math.exp(sum([math.log(p) for p in ps])) if ps else 1.0
    pm = math.exp(sum([math.log(alt(l.get("p_model"), l["p_anchor"])) for l in P])) if P else 1.0
    Q = [l for l in L if l.get("ask") is not None]
    pa = math.exp(sum([math.log(l["ask"]) for l in Q])) if (venue == "kalshi" and len(Q) == n and n > 0) else None
    pp = math.exp(0 - curve(0 - math.log(pa))) if pa is not None else None
    predm = 1 / (pp * (1 + 0.07 * (1 - pp))) if pp is not None else None
    posted = t.get("posted_multiple")
    mult = alt(posted, predm)
    msrc = "posted" if posted is not None else ("cla265_curve" if predm is not None else None)
    eff = mult * pw if mult is not None else None
    G = [len(grp) for grp in group_by(L, lambda l: l.get("game_id"))]
    stk = len([grp for grp in group_by(L, lambda l: l.get("unit")) if len(grp) >= 2])
    AF = [fl for l in L for fl in l["flags"]]
    em = sum([1 - p for p in ps])
    stake = t.get("stake_usd")

    blk = []
    if "OUT_OF_SCOPE_SPORT" in AF:
        blk.append("OUT_OF_SCOPE_SPORT")
    if "IN_PLAY" in AF:
        blk.append("IN_PLAY_LEG")
    if len(P) < n:
        blk.append("UNPRICED_LEG")
    if venue == "kalshi" and t.get("protected_picks") is not True:
        blk.append("PROTECTED_PICKS_NOT_ON")
    if venue == "kalshi" and any(l.get("cls") == "YES_PROP" for l in L):
        blk.append("YES_PROP_WITHOUT_PROT")
    if venue == "dabble" and n != 16:
        blk.append("DABBLE_NOT_16_LEGS")
    if "AT_EXPOSURE_CAP" in AF:
        blk.append("LEG_AT_EXPOSURE_CAP_SWITCH_PLAYER")
    wrn = []
    if pw > 0 and (pm / pw) > 1.25:
        wrn.append("MODEL_OVERSTATES_JOINT")
    if "PROT_UNDER_96" in AF:
        wrn.append("PROT_YES_UNDER_96C")
    if "WIDE_QUOTE" in AF:
        wrn.append("WIDE_QUOTE_LEG")
    if eff is not None and eff < 0.5:
        wrn.append("RETURN_PER_DOLLAR_UNDER_0.50")
    if em >= 2:
        wrn.append("EXPECTED_MISSES_2_PLUS")
    if stk > 0:
        wrn.append("SAME_UNIT_STACK")

    f1 = f[1] if len(f) > 1 else 0
    f2 = f[2] if len(f) > 2 else 0
    out = {
        "schema": "cla274.gap_ticket.v1", "feed": "CLA274-GAPS", "shadow_only": True,
        "ticket_id": t.get("ticket_id"), "venue": venue, "slate": t.get("slate"),
        "stake_usd": stake, "posted_multiple": posted, "multiple_used": r4(mult), "multiple_src": msrc,
        "payout_usd": (jq_round(stake * mult * 100) / 100 if mult is not None and stake is not None else None),
        "n_legs": n, "n_priced": len(P), "n_games": len(G), "max_legs_per_game": (max(G) if G else None),
        "n_sports": len(set(l.get("sport") for l in L)),
        "n_secure90": len([l for l in L if l.get("tier") == "SECURE90"]),
        "n_prot_under_96": len([l for l in L if "PROT_UNDER_96" in l["flags"]]),
        "prod_ask": pa, "p_win_anchor": pw, "p_win_model": pm,
        "overstatement": (r4(pm / pw) if pw > 0 else None),
        "exp_miss": r4(em), "p_le1_miss": r4(f[0] + f1), "p_le2_miss": r4(f[0] + f1 + f2),
        "breakeven_leg_p": (r4(math.exp((0 - math.log(mult)) / n)) if mult is not None and n > 0 else None),
        "mean_leg_p": (r4(sum(ps) / len(ps)) if ps else None),
        "return_per_usd": r4(eff),
        "ev_usd": (jq_round(stake * (eff - 1) * 100) / 100 if eff is not None and stake is not None else None),
        "weakest": [{"leg": l.get("leg"), "cls": l.get("cls"), "p_anchor": l.get("p_anchor")}
                    for l in sorted(P, key=lambda l: _jkey([l["p_anchor"], l.get("leg")]))[0:3]],
        "block_reasons": blk, "warn_reasons": wrn,
        "verdict": ("BLOCK" if blk else ("WARN" if wrn else "PASS")),
    }
    if n > 0 and all("y" in l for l in L):
        out["misses"] = sum([1 - l["y"] for l in L])
        out["won"] = all(l["y"] == 1 for l in L)
    return out


# ------------------------------------------------------------------ stage C
def dabble16(rows):
    """Stage A rows of ONE slate -> a slip of exactly 16 legs, or NO_SLIP. Never 15, never 17."""
    E = [r for r in rows if r.get("venue") == "dabble" and r.get("dabble_action") == "USE_P_ANCHOR"]
    pick, units, games = [], set(), {}
    for x in sorted(E, key=lambda r: _jkey([0 - r["p_anchor"], r.get("leg")])):
        gid = x.get("game_id")
        gk = gid if isinstance(gid, str) else json.dumps(gid)   # jq tostring
        if len(pick) >= 16 or x.get("unit") in units or games.get(gk, 0) >= 2:
            continue
        pick.append(x)
        units.add(x.get("unit"))
        games[gk] = games.get(gk, 0) + 1
    head = {"schema": "cla274.dabble16.v1", "feed": "CLA274-GAPS", "shadow_only": True}
    if len(pick) < 16:
        return dict(head, status="NO_SLIP", reason="FEWER_THAN_16_ELIGIBLE",
                    slate=(alt(rows[0].get("slate"), None) if rows else None),
                    n_eligible=len(E), n_picked=len(pick))
    ps = [x["p_anchor"] for x in pick]
    f = pb(ps)
    mn = min(ps)
    out = dict(head, status="OK", slate=pick[0].get("slate"), n_legs=len(pick), n_eligible=len(E),
               n_games=len(set(x.get("game_id") for x in pick)), min_p=r4(mn), mean_p=r4(sum(ps) / 16),
               exp_hits=r4(sum(ps)), p_all16=r4(f[0]), p_15plus=r4(f[0] + f[1]),
               p_14plus=r4(f[0] + f[1] + f[2]), n_under_80=len([p for p in ps if p < 0.8]),
               quality=("ALL_90" if mn >= 0.9 else ("ALL_80" if mn >= 0.8 else "HAS_SUB_80_LEGS")),
               legs=[{"leg": x.get("leg"), "unit": x.get("unit"), "game_id": x.get("game_id"),
                      "side": x.get("side"), "p_anchor": x.get("p_anchor"), "p_model": x.get("p_model")}
                     for x in pick])
    if all("y" in x for x in pick):
        out["hits"] = sum([x["y"] for x in pick])
    return out


# ------------------------------------------------------------------ stage D
def _cse(rows, f, c):
    """Hit rate minus mean claim with a cluster (slate or game) standard error."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    h = sum([r["y"] for r in rows]) / n
    a = sum([r[f] for r in rows]) / n
    gap = h - a
    g = [(len(grp), sum([r["y"] - r[f] for r in grp])) for grp in group_by(rows, lambda r: r.get(c))]
    D = len(g)
    se = None
    if D > 1:
        se = rk(math.sqrt(sum([(s - k * gap) * (s - k * gap) for k, s in g]) * D / (D - 1)) / n, 10000)
    return {"n": n, "clusters": D, "claim": rk(a, 10000), "hit": rk(h, 10000),
            "hit_minus_claim": rk(gap, 10000), "se": se}


def _bs(rows, f):
    if not rows:
        return None
    return rk(sum([(r[f] - r["y"]) * (r[f] - r["y"]) for r in rows]) / len(rows), 100000)


def _j16(rows, f):
    if not rows:
        return None
    h = sum([r["y"] for r in rows]) / len(rows)
    if h <= 0:
        return None
    return rk(math.exp(16 * (sum([math.log(r[f]) for r in rows]) / len(rows) - math.log(h))), 1000)


def scorecard(rows):
    """Graded stage A rows (with y) -> one cla274.gap_scorecard.v1 object."""
    R = [r for r in rows if r.get("y") is not None and r.get("p_anchor") is not None
         and "OUT_OF_SCOPE_SPORT" not in r["flags"] and "IN_PLAY" not in r["flags"]]
    S = sorted(set(r.get("slate") for r in R), key=_jkey)
    c = "slate" if len(S) > 1 else "game_id"
    A90 = [r for r in R if r.get("ask") is not None and r["ask"] >= 0.9]
    M = [r for r in R if r.get("p_model") is not None and r.get("ask") is not None]
    C90 = [r for r in M if r["p_model"] >= 0.9]
    SEC = [r for r in R if r.get("tier") == "SECURE90"]
    Z = [r for r in R if r.get("g4_zero_reach") is not None and r.get("ask") is not None and r["ask"] >= 0.9]
    sec = _cse(SEC, "p_anchor", c)
    g1 = _cse(A90, "ask", c)
    g1["roi_after_fee"] = (rk(sum([r["y"] - r["ask"] - r["fee"] for r in A90])
                              / sum([r["ask"] + r["fee"] for r in A90]), 10000) if A90 else None)
    prot = [r for r in R if r.get("cls") == "PROT_YES"]
    sec_ok = None
    if alt(sec.get("n"), 0) >= 100 and sec.get("se") is not None:
        sec_ok = abs(sec["hit_minus_claim"]) <= 2 * max(sec["se"], 0.01)
    big = len(M) >= 100
    return {
        "schema": "cla274.gap_scorecard.v1", "feed": "CLA274-GAPS", "shadow_only": True,
        "n": len(R), "slates": S, "cluster": c, "G1_ask90": g1,
        "G2_all": {"n": len(M), "brier_anchor": _bs(M, "p_anchor"), "brier_ask": _bs(M, "ask"),
                   "brier_model": _bs(M, "p_model"), "brier_gate": _bs(M, "p_gate")},
        "G2_model90": {"anchor": _cse(C90, "p_anchor", c), "model": _cse(C90, "p_model", c),
                       "j16_anchor": _j16(C90, "p_anchor"), "j16_model": _j16(C90, "p_model")},
        "G2_secure90": sec,
        "G4_zero_reach": {"flag1": _cse([r for r in Z if r["g4_zero_reach"] == 1], "ask", c),
                          "flag0": _cse([r for r in Z if r["g4_zero_reach"] == 0], "ask", c)},
        # jq: null < 0.96 is true, so a protected leg with no ask lands in under96
        "PROT": {"under96": _cse([r for r in prot if r.get("ask") is None or r["ask"] < 0.96], "p_anchor", c),
                 "full96": _cse([r for r in prot if r.get("ask") is not None and r["ask"] >= 0.96], "p_anchor", c)},
        "checks": {"secure90_within_2se": sec_ok,
                   "anchor_brier_le_model": ((_bs(M, "p_anchor") <= _bs(M, "p_model")) if big else None),
                   "anchor_brier_le_ask_plus_tol": ((_bs(M, "p_anchor") <= _bs(M, "ask") + 0.0005) if big else None)},
    }


# ---------------------------------------------------------------------- CLI
def _rows(stream):
    return [json.loads(line) for line in stream if line.strip()]


def main(argv):
    if len(argv) != 2 or argv[1] not in ("legs", "tickets", "dabble16", "scorecard"):
        sys.stderr.write(__doc__)
        return 2
    rows = _rows(sys.stdin)
    if argv[1] == "legs":
        for r in rows:
            print(json.dumps(leg_anchor(r)))
    elif argv[1] == "tickets":
        for r in rows:
            print(json.dumps(ticket_audit(r)))
    elif argv[1] == "dabble16":
        print(json.dumps(dabble16(rows)))
    else:
        print(json.dumps(scorecard(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
