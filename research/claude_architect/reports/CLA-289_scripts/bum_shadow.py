#!/usr/bin/env python3
"""CLA-289 BUM (Baseball Umpire Metric) shadow prototype: Python port of the jq stages.

Research/shadow only. Port of, in this folder:
    stage_a_bum_games.jq      takes + plate-umpire rows + curve knots -> per-game BUM/CALL/SELL stats
    stage_b_asof.jq           per-game stats -> strictly-prior as-of umpire rows (+ final ustate rows)
    stage_c_shadow_games.jq   ustate/seed rows + assignments + clock -> shadow game rows (cla289.bum.game.v1)
    stage_d_shadow_legs.jq    shadow game rows + leg requests -> shadow leg rows (cla289.bum.leg.v1)

Every number in the CLA-289 report came from the jq programs. This port was desk-checked against
them but has NEVER BEEN EXECUTED (Python was refused in the runner that wrote it). First step wherever
Python runs:  python3 -m unittest test_bum_shadow -v   (from this folder).

Stdlib only. No network, no database, no production imports. shadow_weight is 0 and applied_shift_pp
is 0 everywhere: nothing here may gate, veto, select, size or re-rung a leg.

CLI:
    python3 bum_shadow.py stage-a --in curves.jsonl --in umps.jsonl --in takes.jsonl --out games.jsonl
Inputs are read as one stream of JSON values (like `jq -s` over concatenated files).
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any, Dict, Iterable, List, Optional

# --------------------------------------------------------------------------------------------
# jq semantics helpers
# --------------------------------------------------------------------------------------------


def jq_round(x: float) -> float:
    """C round(): half away from zero (jq `round`). Keeps the sign of zero."""
    if x >= 0:
        return float(math.floor(x + 0.5))
    return -float(math.floor(-x + 0.5))


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def r4n(x: Optional[float]) -> Optional[float]:
    return None if x is None else r4(x)


def r6(x: float) -> float:
    return jq_round(x * 1000000) / 1000000


def alt(x: Any, y: Any) -> Any:
    """jq `x // y`: y when x is null or false."""
    return y if (x is None or x is False) else x


def num(x: Any) -> float:
    """jq addition treats null as the identity."""
    return 0 if x is None else x


def jq_tostring(x: Any) -> str:
    """jq 1.7 `tostring` for computed values (shortest round-trip; integral values without .0)."""
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, str):
        return x
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if x == 0:
            return "-0" if math.copysign(1.0, x) < 0 else "0"
        if x.is_integer() and abs(x) < 1e17:
            return str(int(x))
        return repr(x)
    return json.dumps(x, separators=(",", ":"))


def key_of(x: Any) -> str:
    """jq `x | tostring` used as an object key."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return jq_tostring(x)


_TYPE_RANK = {type(None): 0, bool: 1, int: 3, float: 3, str: 4, list: 5, dict: 6}


def jq_ge(a: Any, b: Any) -> bool:
    """jq `a >= b` for null/number/string (null < false < true < numbers < strings)."""
    ra = _TYPE_RANK.get(type(a), 9)
    rb = _TYPE_RANK.get(type(b), 9)
    if isinstance(a, bool):
        ra = 1 if a is False else 2
    if isinstance(b, bool):
        rb = 1 if b is False else 2
    if ra != rb:
        return ra > rb
    if a is None:
        return True
    return a >= b


def jq_gt(a: Any, b: Any) -> bool:
    """jq `a > b`."""
    return jq_ge(a, b) and not jq_ge(b, a)


def pl(kn: List[List[float]], x: float) -> float:
    """Piecewise-linear map with flat ends (stage A/B `pl`)."""
    if x <= kn[0][0]:
        return kn[0][1]
    if x >= kn[-1][0]:
        return kn[-1][1]
    for i in range(len(kn) - 1):
        if kn[i][0] <= x < kn[i + 1][0]:
            return kn[i][1] + (kn[i + 1][1] - kn[i][1]) * (x - kn[i][0]) / (kn[i + 1][0] - kn[i][0])
    raise ValueError("pl: no segment")


def letter(g: float) -> str:
    if g >= 90:
        return "A"
    if g >= 80:
        return "B"
    if g >= 70:
        return "C"
    if g >= 60:
        return "D"
    return "F"


GAME_KNOTS = [[-72, 50], [-36, 60], [-16, 70], [16, 80], [36, 90], [72, 99]]
SEASON_KNOTS = [[-30, 50], [-14, 60], [-5, 70], [5, 80], [14, 90], [30, 99]]
EDGE_KEY = {"in": "inside", "out": "outside", "top": "top", "bot": "bot"}
EDG = ["in", "out", "top", "bot"]

# --------------------------------------------------------------------------------------------
# Stage A: per-game BUM / CALL / SELL from taken pitches
# --------------------------------------------------------------------------------------------


def interp(k: List[List[float]], a: float) -> float:
    """League accuracy g at |d| = a inches from four knots (0.1, 1, 2, 3 in); exponential tail past 3 in."""
    if a <= k[0][0]:
        return k[0][1]
    if a >= k[3][0]:
        return 1 - (1 - k[3][1]) * math.exp(0 - (a - k[3][0]))
    i = [j for j in range(3) if k[j][0] <= a < k[j + 1][0]][0]
    return k[i][1] + (k[i + 1][1] - k[i][1]) * (a - k[i][0]) / (k[i + 1][0] - k[i][0])


def gcap(g: float) -> float:
    if g > 0.995:
        return 0.995
    if g < 0.005:
        return 0.005
    return g


def miss_weight(g: float) -> float:
    return 0 - math.log(1 - g)


def _first_cfg(rows: List[dict]) -> Optional[dict]:
    cf = [r for r in rows if isinstance(r, dict) and r.get("kind") == "cfg"]
    return cf[0] if cf else None


def stage_a(rows: List[dict]) -> List[dict]:
    cfg = alt(_first_cfg(rows), {"curve_rule": "prior_season"})
    cv: Dict[str, Any] = {}
    for c in rows:
        if c.get("kind") == "curve":
            cv[key_of(c["season"]) + "|" + c["key"]] = c["knots"]
    seas = sorted(set(c["season"] for c in rows if c.get("kind") == "curve"))
    umps: Dict[str, dict] = {}
    for u in rows:
        if u.get("hp_id") is not None and u.get("pk") is not None:
            umps[key_of(u["pk"])] = u
    scored = []
    for t in rows:
        if t.get("cs") is None or t.get("gp") is None:
            continue
        u = umps.get(key_of(t["gp"]))
        if u is None:
            continue
        S = int(u["d"][0:4])
        if cfg.get("curve_rule") == "same_season":
            cs = S
        else:
            earlier = [s for s in seas if s < S]
            cs = max(earlier) if earlier else S
        sfx = "_strike" if t["d"] > 0 else "_ball"
        g = gcap(interp(cv[key_of(cs) + "|" + EDGE_KEY[t["edge"]] + sfx], abs(t["d"])))
        p = g if t["d"] > 0 else 1 - g
        ok = 1 if ((t["cs"] == 1) == (t["d"] > 0)) else 0
        scored.append({"gp": t["gp"], "edge": t["edge"], "cs": t["cs"], "tb": t["d"] > 0, "g": g, "p": p,
                       "ok": ok, "w": miss_weight(g), "close": g < 0.9, "cseas": cs, "inseason": cs == S})
    groups: Dict[str, List[dict]] = {}
    for s in sorted(scored, key=lambda r: r["gp"]):  # jq group_by: stable sort by key
        groups.setdefault(s["gp"], []).append(s)
    out = []
    for gp in sorted(groups):
        T = groups[gp]
        u = umps[key_of(T[0]["gp"])]
        CB = [x for x in T if x["close"] and not x["tb"]]
        ZR = [x for x in T if not (x["close"] and not x["tb"])]
        RBs = [x for x in T if (not x["tb"]) and (not x["close"])]
        aw = sum((1 - x["ok"]) * x["w"] for x in T)
        ew = sum((1 - x["g"]) * x["w"] for x in T)
        call = sum(x["ok"] - x["g"] for x in T)
        sell = sum(x["cs"] - x["p"] for x in CB) if CB else 0
        rb = sum(x["cs"] - x["p"] for x in RBs) if RBs else 0
        csae = sum(x["cs"] - x["p"] for x in T)
        bum = 100 * (1 - aw / ew)
        edges: Dict[str, dict] = {}
        for e in sorted(set(x["edge"] for x in T)):
            E = [x for x in T if x["edge"] == e]
            edges[e] = {"n": len(E), "n_close": len([x for x in E if x["close"]]),
                        "csae": r4(sum(x["cs"] - x["p"] for x in E))}
        grade = jq_round(pl(GAME_KNOTS, bum))
        out.append({
            "kind": "bum_game", "schema": "cla289.bum.game_stats.v1", "pk": u["pk"], "d": u["d"],
            "hp_id": u["hp_id"], "hp": u.get("hp"), "dn": u.get("dn"), "curve_rule": cfg.get("curve_rule"),
            "curve_season": T[0]["cseas"], "curve_in_season": T[0]["inseason"], "n_take": len(T),
            "n_close": len([x for x in T if x["close"]]), "sell_n": len(CB), "call": r4(call), "sell": r4(sell),
            "rb": r4(rb), "csae": r4(csae), "identity_resid": r4(csae - call - 2 * (sell + rb)),
            "aw": r4(aw), "ew": r4(ew), "zr_aw": r4(sum((1 - x["ok"]) * x["w"] for x in ZR)),
            "zr_ew": r4(sum((1 - x["g"]) * x["w"] for x in ZR)), "misses": sum(1 - x["ok"] for x in T),
            "exp_misses": r4(sum(1 - x["g"] for x in T)),
            "extra_strikes": len([x for x in T if (not x["tb"]) and x["cs"] == 1]),
            "squeezed": len([x for x in T if x["tb"] and x["cs"] == 0]), "edge_csae": edges,
            "bum_raw_game": r4(bum), "bum_grade_game": grade, "bum_letter_game": letter(grade),
        })
    return out

# --------------------------------------------------------------------------------------------
# Stage B: strictly-prior as-of umpire state, league re-centred per season, seasonal decay, shrinkage
# --------------------------------------------------------------------------------------------


B_DEFAULTS = {"k_bum": 220, "k_sell": 270, "k_call": 220, "lam_bum": 0.95, "lam_sell": 0.73, "lam_call": 0.89,
              "qual_close": 300, "league_min_close": 3000, "final_as_of": None}


def addg(a0: Optional[dict], g: dict) -> dict:
    a = alt(a0, {})
    ec = g.get("edge_csae") or {}
    out = {"nc": num(alt(a.get("nc"), 0)) + num(g.get("n_close")),
           "nt": num(alt(a.get("nt"), 0)) + num(g.get("n_take")),
           "games": num(alt(a.get("games"), 0)) + 1,
           "call": num(alt(a.get("call"), 0)) + num(g.get("call")),
           "sell": num(alt(a.get("sell"), 0)) + num(g.get("sell")),
           "csae": num(alt(a.get("csae"), 0)) + num(g.get("csae")),
           "aw": num(alt(a.get("aw"), 0)) + num(g.get("aw")),
           "ew": num(alt(a.get("ew"), 0)) + num(g.get("ew")),
           "zaw": num(alt(a.get("zaw"), 0)) + num(g.get("zr_aw")),
           "zew": num(alt(a.get("zew"), 0)) + num(g.get("zr_ew")),
           "last": g.get("d")}
    for e in EDG:
        cell = ec.get(e) or {}
        out["e_" + e] = alt(a.get("e_" + e), 0) + alt(cell.get("csae"), 0)
        out["n_" + e] = alt(a.get("n_" + e), 0) + alt(cell.get("n_close"), 0)
    return out


def rt(L: Optional[dict], k: str, n: str) -> float:
    L = L or {}
    if alt(L.get(n), 0) > 0:
        return L[k] / L[n]
    return 0


def lg(st: dict, s: int, S: int, cfg: dict) -> dict:
    if s < S:
        return {"L": st["L"].get(key_of(s)), "src": "final"}
    cur = st["L"].get(key_of(s))
    if alt((cur or {}).get("nc"), 0) >= cfg["league_min_close"]:
        return {"L": cur, "src": "same_season_asof"}
    prev = st["L"].get(key_of(s - 1))
    if prev is not None:
        return {"L": prev, "src": "prior_season_final"}
    return {"L": alt(cur, {}), "src": "thin_same_season"}


def asof(st: dict, hp: Any, S: int, cfg: dict) -> dict:
    U = alt(st["u"].get(key_of(hp)), {})
    R = []
    for skey, u in U.items():
        s = int(skey)
        lgo = lg(st, s, S, cfg)
        L = lgo["L"]
        r = {"s": s, "src": lgo["src"], "nc": u["nc"], "games": u["games"], "ew": u["ew"], "zew": u["zew"],
             "last": u["last"],
             "dcall": u["call"] - rt(L, "call", "nc") * u["nc"],
             "dsell": u["sell"] - rt(L, "sell", "nc") * u["nc"],
             "dcsae": u["csae"] - rt(L, "csae", "nc") * u["nc"],
             "dmiss": u["aw"] - rt(L, "aw", "ew") * u["ew"],
             "dzr": u["zaw"] - rt(L, "zaw", "zew") * u["zew"]}
        for e in EDG:
            r["d_" + e] = u["e_" + e] - rt(L, "e_" + e, "n_" + e) * u["n_" + e]
            r["n_" + e] = u["n_" + e]
        R.append(r)

    def ws(lam: float, k: str) -> float:
        if not R:
            return 0
        return sum(math.pow(lam, S - x["s"]) * x[k] for x in R)

    ncb, ncs, ncc = ws(cfg["lam_bum"], "nc"), ws(cfg["lam_sell"], "nc"), ws(cfg["lam_call"], "nc")
    ewb, zewb = ws(cfg["lam_bum"], "ew"), ws(cfg["lam_bum"], "zew")
    ncraw = sum(x["nc"] for x in R) if R else 0
    graw = sum(x["games"] for x in R) if R else 0
    bum = (-100 * ws(cfg["lam_bum"], "dmiss") / ewb) if ewb > 0 else None
    zr = (-100 * ws(cfg["lam_bum"], "dzr") / zewb) if zewb > 0 else None
    sell = (100 * ws(cfg["lam_sell"], "dsell") / ncs) if ncs > 0 else None
    call = (100 * ws(cfg["lam_call"], "dcall") / ncc) if ncc > 0 else None
    csae = (100 * ws(cfg["lam_sell"], "dcsae") / ncs) if ncs > 0 else None
    fb = ncb / (ncb + cfg["k_bum"])
    fs = ncs / (ncs + cfg["k_sell"])
    fc = ncc / (ncc + cfg["k_call"])
    cpg = (ncraw / graw) if graw > 0 else None
    bums = None if bum is None else bum * fb
    csaes = None if csae is None else csae * fs
    cur = [x for x in R if x["s"] == S]
    out = {
        "close_prior": ncraw, "games_prior": graw, "close_w_bum": r4(ncb), "qualified": ncraw >= cfg["qual_close"],
        "through": max(x["last"] for x in R) if R else None,
        "league_src_current": cur[0]["src"] if cur else None,
        "bum_raw_c": r4n(bum), "bum_shrunk": r4n(bums),
        "bum_grade": None if bums is None else jq_round(pl(SEASON_KNOTS, bums)),
        "bum_letter": None if bums is None else letter(jq_round(pl(SEASON_KNOTS, bums))),
        "zr_bum_shrunk": None if zr is None else r4(zr * fb),
        "call100_shrunk": None if call is None else r4(call * fc),
        "sell100_shrunk": None if sell is None else r4(sell * fs),
        "csae100_shrunk": r4n(csaes), "close_per_game": r4n(cpg),
        "csae_pg_shrunk": None if (csaes is None or cpg is None) else r4(csaes * cpg / 100),
    }
    for e in EDG:
        nw = ws(cfg["lam_sell"], "n_" + e)
        out["edge_csae100_" + e + "_shrunk"] = (r4(100 * ws(cfg["lam_sell"], "d_" + e) / (nw + cfg["k_sell"]))
                                                if nw > 0 else None)
    o, i = out["edge_csae100_out_shrunk"], out["edge_csae100_in_shrunk"]
    out["tilt_out_minus_in_shrunk"] = None if (o is None or i is None) else r4(o - i)
    return out


def stage_b(rows: List[dict]) -> List[dict]:
    cfg = dict(B_DEFAULTS)
    cfg.update(alt(_first_cfg(rows), {}))
    games = [g for g in rows if g.get("kind") == "bum_game" and g.get("hp_id") is not None
             and g.get("n_close") is not None]
    games = sorted(games, key=lambda g: (g["d"], g["pk"]))
    days: List[List[dict]] = []
    for g in games:
        if days and days[-1][0]["d"] == g["d"]:
            days[-1].append(g)
        else:
            days.append([g])
    st: Dict[str, dict] = {"u": {}, "L": {}, "nm": {}}
    out: List[dict] = []
    for day in days:
        S = int(day[0]["d"][0:4])
        for g in day:  # as-of rows use only dates strictly before this one
            row = asof(st, g["hp_id"], S, cfg)
            row.update({"kind": "asof", "schema": "cla289.bum.asof.v1", "pk": g["pk"], "d": g["d"],
                        "hp_id": g["hp_id"], "hp": g.get("hp"), "season": S})
            out.append(row)
        for g in day:
            hk, sk = key_of(g["hp_id"]), g["d"][0:4]
            st["u"].setdefault(hk, {})
            st["u"][hk][sk] = addg(st["u"][hk].get(sk), g)
            st["L"][sk] = addg(st["L"].get(sk), g)
            st["nm"][hk] = g.get("hp")
    if cfg.get("final_as_of") is not None:
        S = int(cfg["final_as_of"][0:4])
        for h in sorted(st["u"].keys()):
            row = asof(st, int(h), S, cfg)
            row.update({"kind": "ustate", "schema": "cla289.bum.ustate.v1", "hp_id": int(h), "hp": st["nm"].get(h),
                        "as_of_date": cfg["final_as_of"], "season": S})
            out.append(row)
    return out

# --------------------------------------------------------------------------------------------
# Stage C: pregame shadow game rows
# --------------------------------------------------------------------------------------------


C_DEFAULTS = {"qual_close": 300, "lean_cs_pg": 1.0, "k_per_cs": 0.21, "bb_per_cs": -0.20, "runs_per_cs": -0.125,
              "starter_pa_share": 0.62}


def _sd(xs: List[float], m: float) -> float:
    return math.sqrt(sum((x - m) * (x - m) for x in xs) / (len(xs) - 1))


def stage_c(rows: List[dict]) -> List[dict]:
    cfg = dict(C_DEFAULTS)
    cfg.update(alt(_first_cfg(rows), {}))
    clocks = [r for r in rows if r.get("kind") == "clock"]
    clock = alt(clocks[0].get("generated_at_utc"), None) if clocks else None
    ST = [r for r in rows if r.get("kind") in ("ustate", "seed")]
    SM: Dict[str, dict] = {}
    for s in ST:
        SM[key_of(s.get("hp_id"))] = s
    Q = [s for s in ST if s.get("qualified") and s.get("bum_shrunk") is not None]
    nq = len(Q)
    mb = sum(s["bum_shrunk"] for s in Q) / nq if nq > 1 else 0
    sb = _sd([s["bum_shrunk"] for s in Q], mb) if nq > 1 else None
    cvals = [alt(s.get("csae_pg_shrunk"), 0) for s in Q]
    mc = sum(cvals) / nq if nq > 1 else 0
    sc = _sd(cvals, mc) if nq > 1 else None
    SB = sorted(s["bum_shrunk"] for s in Q)
    cut = [SB[nq // 3], SB[(2 * nq) // 3]] if nq >= 3 else None
    out = []
    for a in rows:
        if a.get("kind") != "assign":
            continue
        hp_id = a.get("hp_id")
        u = SM.get(key_of(alt(hp_id, "none")))
        ug = (lambda k: u.get(k) if u is not None else None)
        fs, fp = a.get("first_seen_utc"), a.get("first_pitch_utc")
        flags = []
        if hp_id is None:
            flags.append("NO_ASSIGNMENT")
        if hp_id is not None and u is None:
            flags.append("NO_HISTORY")
        if u is not None and not u.get("qualified"):
            flags.append("UNQUALIFIED")
        if u is not None and u.get("through") is not None and jq_ge(u.get("through"), a.get("slate_date")):
            flags.append("LOOKAHEAD")
        if clock is None:
            flags.append("NO_CLOCK")
        if clock is not None and fs is not None and jq_gt(fs, clock):
            flags.append("ASSIGNMENT_AFTER_BUILD")
        if clock is not None and fp is not None and jq_ge(clock, fp):
            flags.append("BUILT_AFTER_FIRST_PITCH")
        if a.get("src") == "final_backfill":
            flags.append("BACKFILL_ONLY")
        if fs is None and a.get("src") != "final_backfill":
            flags.append("ASSIGNMENT_TIME_UNKNOWN")
        usable = len([f for f in flags if f != "ASSIGNMENT_TIME_UNKNOWN"]) == 0
        bs = ug("bum_shrunk")
        bz = None if (bs is None or sb is None or sb == 0) else (bs - mb) / sb
        cs = alt(ug("csae_pg_shrunk"), None)
        cz = None if (cs is None or sc is None or sc == 0) else (cs - mc) / sc
        if bs is None or cut is None:
            third = None
        elif bs < cut[0]:
            third = "low"
        elif bs < cut[1]:
            third = "mid"
        else:
            third = "high"
        if cs is None:
            lean = None
        elif cs >= cfg["lean_cs_pg"]:
            lean = "pitcher"
        elif cs <= (0 - cfg["lean_cs_pg"]):
            lean = "hitter"
        else:
            lean = "neutral"
        out.append({
            "kind": "shadow_game", "schema": "cla289.bum.game.v1", "pk": a.get("pk"), "slate_date": a.get("slate_date"),
            "away": a.get("away"), "home": a.get("home"), "first_pitch_utc": fp, "hp_id": hp_id,
            "hp": alt(alt(a.get("hp"), ug("hp")), None), "assign_src": a.get("src"), "first_seen_utc": fs,
            "generated_at_utc": clock, "state_kind": alt(ug("kind"), None), "state_through": alt(ug("through"), None),
            "close_prior": alt(ug("close_prior"), None), "games_prior": alt(ug("games_prior"), None),
            "qualified": alt(ug("qualified"), False), "bum_shrunk": r4n(alt(bs, None)),
            "bum_grade": alt(ug("bum_grade"), None), "bum_letter": alt(ug("bum_letter"), None),
            "bum_z": r4n(bz), "bum_third": third, "zr_bum_shrunk": alt(ug("zr_bum_shrunk"), None),
            "call100_shrunk": alt(ug("call100_shrunk"), None), "sell100_shrunk": alt(ug("sell100_shrunk"), None),
            "csae100_shrunk": alt(ug("csae100_shrunk"), None), "csae_pg_shrunk": r4n(cs), "csae_z": r4n(cz),
            "tilt_out_minus_in_shrunk": alt(ug("tilt_out_minus_in_shrunk"), None), "zone_lean": lean,
            "bum_direction_proxy": None if bz is None else r4(0 - bz),
            "info_d_k_per_starter": None if cs is None else r4(cfg["k_per_cs"] * cs * 0.5 * cfg["starter_pa_share"]),
            "info_d_bb_per_starter": None if cs is None else r4(cfg["bb_per_cs"] * cs * 0.5 * cfg["starter_pa_share"]),
            "info_d_runs_game": None if cs is None else r4(cfg["runs_per_cs"] * cs),
            "dist_n_qualified": nq, "dist_bum_mean": r4(mb), "dist_bum_sd": r4n(sb), "flags": flags,
            "usable_prebet": usable, "shadow_weight": 0, "role": "shadow_log_only",
        })
    return out

# --------------------------------------------------------------------------------------------
# Stage D: shadow leg rows and the printed pre-bet audit line
# --------------------------------------------------------------------------------------------


PITCHER_FRIENDLY_HELPS = {"K": "over", "OUTS": "over", "BB": "under", "HITS_ALLOWED": "under", "ER": "under",
                          "TOTAL": "under", "F5_TOTAL": "under", "TEAM_TOTAL": "under"}
PLAYER_PROPS = ["K", "BB", "OUTS", "HITS_ALLOWED", "ER"]


def ppmf(k: float, lam: float) -> float:
    if k < 0:
        return 0
    return math.exp((0 - lam) + k * math.log(lam) - math.lgamma(k + 1))


def psf(k: float, lam: float) -> float:
    """P(X >= k) for Poisson(lam); jq `[range(0; k)]` sums i = 0, 1, ... while i < k."""
    tot, i, any_ = 0.0, 0, False
    while i < k:
        tot = ppmf(i, lam) if not any_ else tot + ppmf(i, lam)
        any_ = True
        i += 1
    return 1 - (tot if any_ else 0)


def lamfor(k: float, p: float) -> float:
    lo, hi = 0.01, 30.0
    for _ in range(50):
        m = (lo + hi) / 2
        if psf(k, m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def phi(x: float) -> float:
    return math.exp(0 - x * x / 2) / 2.5066282746


def bigphi(x: float) -> float:
    a = abs(x)
    t = 1 / (1 + 0.2316419 * a)
    v = 1 - phi(a) * t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return v if x >= 0 else 1 - v


def zinv(p: float) -> float:
    lo, hi = -8.0, 8.0
    for _ in range(60):
        m = (lo + hi) / 2
        if bigphi(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def fmt(x: Optional[float]) -> str:
    return "na" if x is None else jq_tostring(r4(x))


def stage_d(rows: List[dict]) -> List[dict]:
    G: Dict[str, dict] = {}
    for g in rows:
        if g.get("kind") == "shadow_game":
            G[key_of(g.get("pk"))] = g
    out = []
    for l in rows:
        if l.get("kind") != "leg":
            continue
        g = G.get(key_of(l.get("pk")))
        gg = (lambda k: g.get(k) if g is not None else None)
        side, direction, market, mid = l.get("side"), l.get("direction"), l.get("market"), l.get("mid")
        if side == "yes":
            pays = direction
        elif direction == "over":
            pays = "under"
        else:
            pays = "over"
        helps = PITCHER_FRIENDLY_HELPS.get(market)
        ms = None if helps is None else (1 if pays == helps else -1)
        pov = None if mid is None else (mid if pays == "over" else 1 - mid)
        cs = gg("csae_pg_shrunk")
        dpo: Optional[float]
        if g is None or cs is None or helps is None or mid is None:
            dpo = None
        elif market == "K":
            dpo = ppmf(l["line"] - 1, lamfor(l["line"], pov)) * g["info_d_k_per_starter"]
        elif market == "BB":
            dpo = ppmf(l["line"] - 1, lamfor(l["line"], pov)) * g["info_d_bb_per_starter"]
        elif market == "TOTAL":
            dpo = phi(zinv(1 - pov)) / 4.4 * g["info_d_runs_game"]
        elif market == "F5_TOTAL":
            dpo = phi(zinv(1 - pov)) / 3.0 * g["info_d_runs_game"] * 0.55
        elif market == "TEAM_TOTAL":
            dpo = phi(zinv(1 - pov)) / 3.1 * g["info_d_runs_game"] * 0.5
        else:
            dpo = None
        info = None if dpo is None else (100 * dpo if pays == "over" else -100 * dpo)
        flags = []
        if alt(l.get("sport"), "MLB") != "MLB":
            flags.append("NOT_MLB")
        if helps is None:
            flags.append("UNSUPPORTED_MARKET")
        if g is None:
            flags.append("NO_UMP_ROW")
        if g is not None and not g.get("usable_prebet"):
            flags.append("UMP_NOT_USABLE")
        if (alt(l.get("product"), "") == "kalshi_parlay" and side == "yes" and market in PLAYER_PROPS
                and l.get("prot") is not True):
            flags.append("PROT_REQUIRED_MISSING")
        flags = flags + ["G:" + f for f in alt(gg("flags"), [])]
        bz = alt(gg("bum_z"), None)
        own = [f for f in flags if not f.startswith("G:")]
        line_s = jq_tostring(l.get("line"))
        audit = ("BUM shadow | " + alt(gg("hp"), "no ump") + " | BUM " + fmt(alt(gg("bum_shrunk"), None)) + " "
                 + alt(gg("bum_letter"), "-") + " z " + fmt(bz) + " " + alt(gg("bum_third"), "-") + " | zone "
                 + alt(gg("zone_lean"), "-") + " " + fmt(alt(cs, None)) + " cs/g | " + market + " " + side + " "
                 + direction + " " + line_s + " pays " + pays + " | info " + fmt(info) + " pp | applied 0 | "
                 + ("ok" if len(flags) == 0 else ",".join(flags)))
        out.append({
            "kind": "shadow_leg", "schema": "cla289.bum.leg.v1", "leg_id": l.get("leg_id"), "pk": l.get("pk"),
            "ticker": alt(l.get("ticker"), None), "product": alt(l.get("product"), None), "market": market,
            "direction": direction, "side": side, "line": l.get("line"), "pays_on": pays, "mid": mid,
            "ask": alt(l.get("ask"), None), "prot": alt(l.get("prot"), None), "hp": alt(gg("hp"), None),
            "bum_shrunk": alt(gg("bum_shrunk"), None), "bum_letter": alt(gg("bum_letter"), None), "bum_z": bz,
            "bum_third": alt(gg("bum_third"), None), "csae_pg_shrunk": alt(cs, None),
            "zone_lean": alt(gg("zone_lean"), None), "mech_sign": ms,
            "signed_bum_proxy": None if (ms is None or g is None or g.get("bum_z") is None) else r4(ms * (0 - g["bum_z"])),
            "signed_csae_pg": None if (ms is None or g is None or cs is None) else r4(ms * cs),
            "info_shift_pp": r4n(info), "applied_shift_pp": 0,
            "usable_prebet": len(own) == 0 and bool(alt(gg("usable_prebet"), False)),
            "flags": flags, "never_gate": True, "audit_line": audit,
        })
    return out

# --------------------------------------------------------------------------------------------
# I/O
# --------------------------------------------------------------------------------------------


def read_stream(paths: Iterable[str]) -> List[Any]:
    """All JSON values in the files, in order (jq -s over concatenated files)."""
    dec = json.JSONDecoder()
    vals: List[Any] = []
    for p in paths:
        with open(p, "r", encoding="utf-8") as fh:
            txt = fh.read()
        i, n = 0, len(txt)
        while True:
            while i < n and txt[i] in " \t\r\n":
                i += 1
            if i >= n:
                break
            v, i = dec.raw_decode(txt, i)
            vals.append(v)
    return vals


def write_jsonl(rows: Iterable[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")


STAGES = {"stage-a": stage_a, "stage-b": stage_b, "stage-c": stage_c, "stage-d": stage_d}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-289 BUM shadow prototype (research only; weight 0)")
    ap.add_argument("stage", choices=sorted(STAGES))
    ap.add_argument("--in", dest="inputs", action="append", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = [r for r in read_stream(a.inputs) if isinstance(r, dict)]
    write_jsonl(STAGES[a.stage](rows), a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
