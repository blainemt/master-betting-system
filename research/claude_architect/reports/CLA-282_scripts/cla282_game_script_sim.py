#!/usr/bin/env python3
"""CLA-282 game-script factor-copula simulator (research prototype, shadow only).

Python port of the jq stages saved beside this file:
  stage_a_atoms.jq        -> collapse_block / collapse_legs
  stage_b1_pairs.jq       -> unique_legs / build_pairs
  stage_b2_rho_wf.jq      -> fit_rho / fit_rho_walk_forward
  stage_c_block_sim.jq    -> loadings / block_joint
plus ticket_joint, miss_count_pmf (Dabble 16-leg miss distribution) and
shadow_row (schema cla282.shadow.v1 for the parlay builder, the Dabble
16-leg builder and the pre-bet audit).

STATUS: never executed. Python is refused in the Claude Architect parallel
runner, so the executed reference is the jq programs. Run
`python3 cla282_game_script_sim.py --selftest` before trusting any number.

Model (one game block = all atoms of one ticket in one game):
  X_i = aT_i*T + aM_i*M + aV_i*V_team(i) + aU_i*U_player(i) + sd_i*e_i
  leg i hits iff X_i > -ninv(p_i)  <=>  P(hit | factors) = Phi((z_i + a.f)/sd_i)
  T = game scoring shock, M = home-margin shock, V = team shock, U = player
  (minutes/usage) shock; all independent N(0,1). T, M integrated with 7-point
  Gauss-Hermite, V and U with 5-point Gauss-Hermite.
Research only: no orders, no RFQs, no database access, no network.
"""

import argparse
import json
import math
import sys

SCHEMA = "cla282.shadow.v1"
STACK_HAIRCUT = 0.038       # shadow-only, per stacked same-player leg (report 6.3)
GAME_LOAD_FULL = 0.85      # full-game total / spread / moneyline legs
GAME_LOAD_PART = 0.60      # first-half / first-quarter legs and team totals
CLIP_TM = 0.45             # |lT|, |lM| bound for player legs
CLIP_V2 = 0.30             # team-factor variance bound
CLIP_U2 = 0.60             # player-factor variance bound
CAP_TOTAL = 0.90           # total loading variance cap per leg
SHRINK_G0 = 30             # rho shrink G/(G+30)
CELL_PRIOR = 20            # cell-mean residual prior count
BAND_FLOOR = 0.01
WF_START = "2026-11-15"

N7 = [(0.0, 0.4571428571428571), (1.154405394739968, 0.2401231786050126),
      (-1.154405394739968, 0.2401231786050126), (2.366759410734541, 0.03075712396758654),
      (-2.366759410734541, 0.03075712396758654), (3.750439717725742, 0.0005482688559722184),
      (-3.750439717725742, 0.0005482688559722184)]
N5 = [(0.0, 0.5333333333333333), (1.355626179974266, 0.2220759220056126),
      (-1.355626179974266, 0.2220759220056126), (2.856970013872806, 0.011257411327720691),
      (-2.856970013872806, 0.011257411327720691)]


# ---------------------------------------------------------------- numerics
def Phi(x):
    return 0.5 * math.erfc((0 - x) / 1.4142135623730951)


def _tail(q):
    return ((((((-0.007784894002430293 * q - 0.3223964580411365) * q - 2.400758277161838) * q
              - 2.549671323277758) * q + 4.374664141464968) * q + 2.938163982698783)
            / ((((0.007784695709041462 * q + 0.3224671290700398) * q + 2.445134137142996) * q
                + 3.754408661907416) * q + 1))


def ninv(p):
    """Acklam inverse normal, identical branches to the jq def.

    p is clamped to [1e-4, 1 - 1e-4]. The jq stage did not clamp: 13 Dec 26
    blocks holding a leg asked at 1.00 returned null there and were excluded
    from scoring (report section 5.1). The clamp is a fix, not a parity item.
    """
    p = clip(p, 1e-4, 1 - 1e-4)
    if p < 0.02425:
        return _tail(math.sqrt(-2 * math.log(p)))
    if p > 0.97575:
        return 0 - _tail(math.sqrt(-2 * math.log(1 - p)))
    q = p - 0.5
    r = q * q
    return ((((((-39.69683028665376 * r + 220.9460984245205) * r - 275.9285104469687) * r
               + 138.3577518672690) * r - 30.66479806614716) * r + 2.506628277459239) * q
            / (((((-54.47609879822406 * r + 161.5858368580409) * r - 155.6989798598866) * r
                + 66.80131188771972) * r - 13.28068155288572) * r + 1))


def clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _group(rows, key):
    """jq group_by: stable sort by key, then contiguous groups."""
    out, cur, ck = [], None, object()
    for r in sorted(rows, key=key):
        k = key(r)
        if k != ck:
            cur = []
            out.append(cur)
            ck = k
        cur.append(r)
    return out


def _first_by(rows, key):
    """jq group_by(key)|map(.[0]): first occurrence per key, sorted by key."""
    return [g[0] for g in _group(rows, key)]


def _mk(l):
    return l["m"] + ":" + l["s"]


def _gf(l):
    if l["lvl"] == "P":
        return "P"
    if l["fam"] == "TEAMTOTAL":
        return "TT"
    if "TOTAL" in l["fam"]:
        return "T"
    return "M"


def _side(l):
    return 1 if l["ts"] == "H" else -1 if l["ts"] == "A" else 0


# ---------------------------------------------------------------- Stage A
def collapse_block(legs):
    """Legs of one ticket in one game (already unique by ticker+side) -> block row."""
    legs = sorted(legs, key=_mk)
    pa = 1
    for l in legs:
        pa = pa * l["a"]
    atoms = []
    for grp in _group(legs, lambda l: l["lk"]):
        ys = [l for l in grp if l["s"] == "yes"]
        ns = [l for l in grp if l["s"] == "no"]
        Y = min(ys, key=lambda l: l["a"]) if ys else None
        N = min(ns, key=lambda l: l["a"]) if ns else None
        f = grp[0]
        a = {"lk": f["lk"], "unit": f["unit"], "fam": f["fam"], "gf": _gf(f), "side": _side(f),
             "n": len(grp), "y": min(l["y"] for l in grp)}
        kind = "nest" if len(grp) > 1 else "single"
        if Y and N:
            a.update({"kind": "band", "dir": 0, "p": max(Y["a"] + N["a"] - 1, BAND_FLOOR)})
        elif Y:
            a.update({"kind": kind, "dir": 1, "p": Y["a"]})
        else:
            a.update({"kind": kind, "dir": -1, "p": N["a"]})
        atoms.append(a)
    pc = 1
    for a in atoms:
        pc = pc * a["p"]
    return {"tk": legs[0]["tk"], "d": legs[0]["d"], "g": legs[0]["game"], "sport": legs[0]["sport"],
            "nl": len(legs), "y": min(l["y"] for l in legs), "pa": pa, "atoms": atoms,
            "na": len(atoms), "pc": pc}


def collapse_legs(rows):
    """legs_keys rows (all tickets) -> list of block rows, ordered as stage_a_atoms.jq."""
    out = []
    for t in _group(rows, lambda l: l["tk"]):
        u = _first_by(t, _mk)
        for g in _group(u, lambda l: l["game"]):
            out.append(collapse_block(g))
    return out


# ---------------------------------------------------------------- Stage B
def unique_legs(rows):
    out = []
    for l in _first_by(rows, _mk):
        z = ninv(l["a"])
        out.append({"d": l["d"], "g": l["game"], "sport": l["sport"], "lk": l["lk"], "unit": l["unit"],
                    "gf": _gf(l), "side": _side(l), "dir": 1 if l["s"] == "yes" else -1,
                    "a": l["a"], "y": l["y"], "ck": l["sport"] + "|" + l["cls"] + "|" + l["s"],
                    "ph": math.exp(0 - z * z / 2) / 2.5066282746310002})
    return out


def _rel(A, B):
    if A["gf"] == "P" and B["gf"] == "P":
        if A["unit"] == B["unit"]:
            return "same"
        return "tm" if A["side"] == B["side"] else "opp"
    if A["gf"] == "P" or B["gf"] == "P":
        return "P" + (B["gf"] if A["gf"] == "P" else A["gf"])
    return "GG"


def build_pairs(ulegs):
    """Unique legs (from unique_legs) -> same-game pair rows, as stage_b1_pairs.jq."""
    out = []
    for L in _group(ulegs, lambda l: l["g"]):
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                A, B = L[i], L[j]
                if A["lk"] == B["lk"]:
                    continue
                rel = _rel(A, B)
                if rel == "GG":
                    continue
                oo = A["dir"] * A["side"] * B["dir"] * B["side"] if rel == "PM" else A["dir"] * B["dir"]
                out.append({"d": A["d"], "g": A["g"], "sport": A["sport"], "rel": rel, "ci": A["ck"],
                            "cj": B["ck"], "ei": A["y"] - A["a"], "ej": B["y"] - B["a"], "oo": oo,
                            "ff": A["ph"] * B["ph"],
                            "vv": math.sqrt(A["a"] * (1 - A["a"]) * B["a"] * (1 - B["a"]))})
    return out


def fit_rho(pairs, ulegs, before_date):
    """Centered first-order tetrachoric rho per sport and relation from pairs with d < before_date.
    Returns {sport: {rel: {n, G, num, den, phi, rho}}}."""
    sums = {}
    for l in ulegs:
        if l["d"] < before_date:
            s = sums.setdefault(l["ck"], [0.0, 0])
            s[0] += l["y"] - l["a"]
            s[1] += 1
    c = {k: v[0] / (v[1] + CELL_PRIOR) for k, v in sums.items()}
    out = {}
    for grp in _group([p for p in pairs if p["d"] < before_date], lambda p: p["sport"] + "|" + p["rel"]):
        num = sum(p["oo"] * (p["ei"] - c.get(p["ci"], 0)) * (p["ej"] - c.get(p["cj"], 0)) for p in grp)
        den = sum(p["ff"] for p in grp)
        vv = sum(p["vv"] for p in grp)
        out.setdefault(grp[0]["sport"], {})[grp[0]["rel"]] = {
            "n": len(grp), "G": len({p["g"] for p in grp}), "num": num, "den": den,
            "phi": num / vv, "rho": num / den}
    return out


def fit_rho_walk_forward(pairs, ulegs, start=WF_START):
    """Rows identical in content to b_rho_wf.jsonl (t, sport, rel, n, G, num, den, phi, rho)."""
    rows = []
    for t in sorted({l["d"] for l in ulegs if l["d"] >= start}):
        for sp, rels in sorted(fit_rho(pairs, ulegs, t).items()):
            for rel, v in sorted(rels.items()):
                rows.append(dict(t=t, sport=sp, rel=rel, **v))
    return rows


def rho_table(rows):
    """b_rho_wf.jsonl rows -> {t|sport: {rel: shrunk rho}} (the $R lookup of stage C)."""
    R = {}
    for r in rows:
        R.setdefault(r["t"] + "|" + r["sport"], {})[r["rel"]] = r["rho"] * r["G"] / (r["G"] + SHRINK_G0)
    return R


# ---------------------------------------------------------------- Stage C
def loadings(r, variant="full"):
    """Shrunk rho by relation ({PT, PM, tm, same, ...}) -> {lT, lM, lV2, lU2}."""
    r = r or {}
    lT0 = clip(r.get("PT", 0) / GAME_LOAD_FULL, -CLIP_TM, CLIP_TM)
    lM0 = clip(r.get("PM", 0) / GAME_LOAD_FULL, -CLIP_TM, CLIP_TM)
    if variant == "full":
        L = {"lT": lT0, "lM": lM0, "lV2": clip(r.get("tm", 0) - lT0 * lT0 - lM0 * lM0, 0, CLIP_V2)}
    else:
        L = {"lT": 0, "lM": 0, "lV2": 0}
    L["lU2"] = clip(r.get("same", 0) - L["lT"] * L["lT"] - L["lM"] * L["lM"] - L["lV2"], 0, CLIP_U2)
    if variant != "full":
        L["gameoff"] = 1
    return L


def load_atom(a, L, variant="full"):
    if a["kind"] == "band":
        b = (0, 0, 0, 0)
    elif a["gf"] == "P":
        b = (a["dir"] * L["lT"], a["dir"] * a["side"] * L["lM"],
             a["dir"] * math.sqrt(L["lV2"]), a["dir"] * math.sqrt(L["lU2"]))
    else:
        w = GAME_LOAD_PART if a["fam"].startswith("1") else GAME_LOAD_FULL
        if a["gf"] == "T":
            b = (a["dir"] * w, 0, 0, 0)
        elif a["gf"] == "M":
            b = (0, a["dir"] * a["side"] * w, 0, 0)
        else:
            b = (a["dir"] * GAME_LOAD_PART, a["dir"] * a["side"] * GAME_LOAD_PART, 0, 0)
    s = b[0] * b[0] + b[1] * b[1] + b[2] * b[2] + b[3] * b[3]
    k = math.sqrt(CAP_TOTAL / s) if s > CAP_TOTAL else 1
    out = dict(a)
    out.update({"z": ninv(a["p"]), "aT": b[0] * k, "aM": b[1] * k, "aV": b[2] * k, "aU": b[3] * k,
                "sd": math.sqrt(1 - s * k * k)})
    if variant != "full" and a["gf"] != "P":
        out.update({"aT": 0, "aM": 0, "sd": 1})
    return out


def _lc(l, t, m, v, x):
    return Phi((l["z"] + l["aT"] * t + l["aM"] * m + l["aV"] * v + l["aU"] * x) / l["sd"])


def _structure(atoms, L, variant):
    A = [load_atom(a, L, variant) for a in atoms]
    GL = [a for a in A if a["gf"] != "P"]
    TM = [_group(team, lambda a: a["unit"]) for team in _group([a for a in A if a["gf"] == "P"], lambda a: a["side"])]
    return A, GL, TM


def block_joint(atoms, L, variant="full"):
    """P(all atoms of one game block hit) under the factor copula."""
    A, GL, TM = _structure(atoms, L, variant)
    if len(A) == 1:
        return A[0]["p"]
    tot = 0
    for t, wt in N7:
        st = 0
        for m, wm in N7:
            g = 1
            for a in GL:
                g = g * _lc(a, t, m, 0, 0)
            teams = 1
            for team in TM:
                sv = 0
                for v, wv in N5:
                    pl_prod = 1
                    for pl in team:
                        sx = 0
                        for x, wx in N5:
                            pr = 1
                            for l in pl:
                                pr = pr * _lc(l, t, m, v, x)
                            sx = sx + wx * pr
                        pl_prod = pl_prod * sx
                    sv = sv + wv * pl_prod
                teams = teams * sv
            st = st + wm * (g * teams)
        tot = tot + wt * st
    return tot


def ticket_joint(block_probs):
    """Cross-game independence (CLA-087: same-slate cross-game correlation is zero within error)."""
    p = 1
    for b in block_probs:
        p = p * b
    return p


# ---------------------------------------------------------------- miss distribution
def _conv(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _mix(acc, pmf, w):
    if acc is None:
        return [w * q for q in pmf]
    return [p + w * q for p, q in zip(acc, pmf)]


def miss_count_pmf(atoms, L, variant="full"):
    """P(k misses), k = 0..n_atoms, for one game block. pmf[0] equals block_joint (same products
    and sums), single-atom blocks return [p, 1-p] exactly as block_joint returns p."""
    A, GL, TM = _structure(atoms, L, variant)
    if len(A) == 1:
        return [A[0]["p"], 1 - A[0]["p"]]
    tot = None
    for t, wt in N7:
        st = None
        for m, wm in N7:
            pm = [1.0]
            for a in GL:
                h = _lc(a, t, m, 0, 0)
                pm = _conv(pm, [h, 1 - h])
            for team in TM:
                sv = None
                for v, wv in N5:
                    tp = [1.0]
                    for pl in team:
                        sx = None
                        for x, wx in N5:
                            pp = [1.0]
                            for l in pl:
                                h = _lc(l, t, m, v, x)
                                pp = _conv(pp, [h, 1 - h])
                            sx = _mix(sx, pp, wx)
                        tp = _conv(tp, sx)
                    sv = _mix(sv, tp, wv)
                pm = _conv(pm, sv)
            st = _mix(st, pm, wm)
        tot = _mix(tot, st, wt)
    return tot


def slip_miss_pmf(block_pmfs):
    """Dabble 16-leg slip: convolve independent game-block miss pmfs."""
    out = [1.0]
    for p in block_pmfs:
        out = _conv(out, p)
    return out


# ---------------------------------------------------------------- shadow output
def _pair_rho(a, b):
    r = a["aT"] * b["aT"] + a["aM"] * b["aM"]
    if a["gf"] == "P" and b["gf"] == "P" and a["side"] == b["side"]:
        r += a["aV"] * b["aV"]
        if a["unit"] == b["unit"]:
            r += a["aU"] * b["aU"]
    return r


def worst_pair(atoms, L, variant="full"):
    """Most negative model latent correlation between two atoms of a block (script conflict)."""
    A = [load_atom(a, L, variant) for a in atoms]
    best = None
    for i in range(len(A)):
        for j in range(i + 1, len(A)):
            r = _pair_rho(A[i], A[j])
            if best is None or r < best["rho"]:
                best = {"a": A[i]["lk"], "b": A[j]["lk"], "rho": r}
    return best


def leg_flags(ticket):
    flags = []
    venue = ticket.get("venue", "kalshi")
    legs = ticket.get("legs", [])
    for l in legs:
        if l.get("lvl") == "P" and l.get("s") == "yes" and not str(l.get("series", "")).endswith("PROT"):
            flags.append("PROT_MISSING_ON_YES_PROP")
            break
    if venue == "dabble" and len(legs) != 16:
        flags.append("DABBLE_NOT_16")
    if venue == "kalshi" and any(l.get("sport") == "ncaab" for l in legs):
        flags.append("NCAAB_LEG_ON_LIVE_TICKET")
    return flags


def shadow_row(ticket, blocks, L, posted_multiple=None, fill_multiple=None, stake_usd=None):
    """ticket: {ticket_id, venue, slate, as_of, legs:[legs_keys-style rows]}.
    blocks: collapse_block outputs for this ticket.
    L: {sport: {rel: shrunk rho}} as of the slate (pairs strictly before the slate date).
    Returns one cla282.shadow.v1 object."""
    flags = leg_flags(ticket)
    brows, p_sim, p_sp, p_col, p_ask = [], 1, 1, 1, 1
    pmfs = []
    for b in blocks:
        r = L.get(b["sport"], {})
        Lf, Ls = loadings(r, "full"), loadings(r, "sp")
        ps = block_joint(b["atoms"], Lf, "full")
        pss = block_joint(b["atoms"], Ls, "sp")
        lift = ps / b["pc"] if b["pc"] > 0 else None
        p_sim, p_sp, p_col, p_ask = p_sim * ps, p_sp * pss, p_col * b["pc"], p_ask * b["pa"]
        if any(a["kind"] in ("nest", "band") for a in b["atoms"]) and "NESTED_RUNG_COLLAPSED" not in flags:
            flags.append("NESTED_RUNG_COLLAPSED")
        units = [a["unit"] for a in b["atoms"] if a["gf"] == "P"]
        if len(units) != len(set(units)) and "SAME_PLAYER_STACK" not in flags:
            flags.append("SAME_PLAYER_STACK")
        if lift is not None and lift > 1.02 and "SCRIPT_ALIGNED" not in flags:
            flags.append("SCRIPT_ALIGNED")
        if lift is not None and lift < 0.98 and "SCRIPT_CONFLICT" not in flags:
            flags.append("SCRIPT_CONFLICT")
        if ticket.get("venue") == "dabble":
            pmfs.append(miss_count_pmf(b["atoms"], Lf, "full"))
        brows.append({"game": b["g"], "sport": b["sport"], "n_legs": b["nl"], "n_atoms": b["na"],
                      "p_collapsed": b["pc"], "p_sim": ps, "lift": lift,
                      "worst_pair": worst_pair(b["atoms"], Lf, "full")})
    # Shadow-only stack haircut (report section 6.3): legs in a same-player stack
    # hit 3.8 pp under their ask on Nov 15 - Dec 26 (855 legs, 85 games, SE 1.6 pp).
    # Not promoted; recorded so the forward test can score it.
    n_stk, stack_mult = 0, 1.0
    for b in blocks:
        cnt = {}
        for a in b["atoms"]:
            if a["gf"] == "P":
                cnt[a["unit"]] = cnt.get(a["unit"], 0) + 1
        for a in b["atoms"]:
            if a["gf"] == "P" and cnt[a["unit"]] >= 2:
                n_stk += 1
                stack_mult *= max(a["p"] - STACK_HAIRCUT, 0.0) / a["p"]
    dab = None
    if ticket.get("venue") == "dabble":
        pmf = slip_miss_pmf(pmfs)
        dab = {"miss_pmf": pmf, "p_all": pmf[0]}
    eff = fill_multiple * p_sim if fill_multiple else None
    return {"schema": SCHEMA, "ticket_id": ticket.get("ticket_id"), "venue": ticket.get("venue", "kalshi"),
            "slate": ticket.get("slate"), "as_of": ticket.get("as_of"),
            "n_legs": sum(b["nl"] for b in blocks), "n_atoms": sum(b["na"] for b in blocks),
            "n_games": len(blocks), "p_ask_product": p_ask, "p_collapsed": p_col, "p_sim": p_sim,
            "p_sim_sp": p_sp, "corr_lift": p_sim / p_col if p_col > 0 else None,
            "fair_multiple": 1 / p_sim if p_sim > 0 else None, "posted_multiple": posted_multiple,
            "fill_multiple": fill_multiple, "multiple_efficiency": eff,
            "ev_usd_per_ticket": stake_usd * (eff - 1) if (stake_usd is not None and eff is not None) else None,
            "n_stacked_player_legs": n_stk, "p_stack_haircut_shadow": p_ask * stack_mult,
            "recommended_anchor": "p_ask_product",
            "flags": flags, "blocks": brows, "dabble": dab, "loadings_asof": ticket.get("slate"),
            "research_only": True}


# ---------------------------------------------------------------- CLI
def _read_jsonl(path):
    with open(path) as f:
        return [json.loads(x) for x in f if x.strip()]


def _sport_table(R, d):
    out = {}
    for k, v in R.items():
        t, sp = k.split("|", 1)
        if t == d:
            out[sp] = v
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--legs", help="legs_keys.jsonl-style ticket legs")
    ap.add_argument("--rho", help="b_rho_wf.jsonl walk-forward table")
    ap.add_argument("--out", help="shadow JSONL output")
    ap.add_argument("--blocks-out", help="optional c_blocks-style parity output")
    ap.add_argument("--variant", default="full", choices=["full", "sp"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        import os
        import unittest
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(here, "tests"))
        suite = unittest.defaultTestLoader.discover(os.path.join(here, "tests"), pattern="test_cla282.py")
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
    rows = _read_jsonl(a.legs)
    R = rho_table(_read_jsonl(a.rho))
    blocks = collapse_legs(rows)
    by_tk = {}
    for b in blocks:
        by_tk.setdefault(b["tk"], []).append(b)
    legs_by_tk = {}
    for l in rows:
        legs_by_tk.setdefault(l["tk"], []).append(l)
    if a.blocks_out:
        with open(a.blocks_out, "w") as f:
            for b in blocks:
                L = loadings(R.get(b["d"] + "|" + b["sport"], {}), a.variant)
                f.write(json.dumps({"tk": b["tk"], "d": b["d"], "g": b["g"], "sport": b["sport"], "na": b["na"],
                                    "nl": b["nl"], "y": b["y"], "pa": b["pa"], "pc": b["pc"],
                                    "ps": block_joint(b["atoms"], L, a.variant), "L": L}) + "\n")
    with open(a.out, "w") as f:
        for tk, bl in by_tk.items():
            legs = legs_by_tk[tk]
            stake = legs[0].get("stake")
            fill = legs[0]["contracts"] / stake if stake else None
            t = {"ticket_id": tk, "venue": "kalshi", "slate": bl[0]["d"], "as_of": None, "legs": legs}
            f.write(json.dumps(shadow_row(t, bl, _sport_table(R, bl[0]["d"]), None, fill, stake)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
