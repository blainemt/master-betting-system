#!/usr/bin/env python3
"""CLA-584 prototype: rung-specific same-game coupling (coupling_v2) + pair lint + ticket budget v2.

Shadow / research only. Stdlib only. Reads CLA-543 legs_<sport>.jsonl (walk-forward class-rate legs),
CLA-305 ticket_legs_rung.jsonl and results_584.json. No database, no network, no production import.

  python3 -I cla584_coupling_v2.py --selftest      unit tests
  python3 -I cla584_coupling_v2.py --validate      walk-forward pair validation + real-ticket check
                                                   -> results_584_v2.json
Live use (if ever approved): leg p = Kalshi mid (CLA-184/262/274); this module only supplies the
same-game joint-miss adjustment and advisory flags. It never changes a leg probability.
"""
import json, math, os, sys
from collections import defaultdict

sys.dont_write_bytecode = True  # never leave __pycache__ in sibling briefs' folders

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
HOLDOUT = "2026-12-27"
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
SCHEMA_TICKET = "cla584_xsport_ticket_budget_v2"
SCHEMA_PAIR = "cla584_pair_lint_v1"

# Admission rule for a non-zero rho (fit on first half of dates, CLA-584 T1/T2):
#   |z_h1| >= 3 on joint misses vs independence AND ratio_h1 outside [0.7, 1.3];
# otherwise rho = 0. Values are filled by fit_table() and frozen in RHO_V2 below for the shadow.
MIN_Z, BAND = 3.0, (0.7, 1.3)


def pair_block(pa, pb, rho):
    """P(0,1,2 misses) for two Bernoulli hits with residual correlation rho (Frechet-clamped)."""
    qa, qb = 1 - pa, 1 - pb
    both = qa * qb + rho * math.sqrt(pa * qa * pb * qb)
    both = min(max(both, max(0.0, qa + qb - 1)), min(qa, qb))
    one = qa + qb - 2 * both
    return [1 - one - both, one, both]


def convolve(dists):
    out = [1.0]
    for d in dists:
        nd = [0.0] * (len(out) + len(d) - 1)
        for i, x in enumerate(out):
            for j, y in enumerate(d):
                nd[i + j] += x * y
        out = nd
    return out


# ------------------------------------------------------------------ class normalisation
# Total family: TN (NO Over line+k / NHL TA absolute NO Over k+0.5), TY (YES Over floor / NHL YA)
# Margin family: FN (NO favourite covers fs+k / MLB FA absolute / NHL FAVN), DN (NO underdog wins by k+)
# NHL HN/AN (home/away) are research-only keys; live NHL uses FAVN/DOGN with the favourite taken from
# the Kalshi moneyline mid at build time.
def rung_bucket(sport, cls, k):
    """Map a leg to the coarse rung bucket used by the frozen table (E = extreme, M = moderate)."""
    ext = {"MLB": {"FN": 6, "DN": 5, "TN": 5}, "NHL": {"FN": 4, "DN": 4, "TN": 9},
           "NFL": {"FN": 17, "DN": 10, "TN": 17}, "NBA": {"FN": 18, "DN": 10, "TN": 20},
           "NCAAB": {"FN": 18, "DN": 10, "TN": 20}, "NCAAF": {"FN": 21, "DN": 14, "TN": 21}}
    t = ext.get(sport, {})
    if cls in ("TY", "YA"):
        return "Y"
    return "E" if k >= t.get(cls, 10 ** 9) else "M"


# Frozen shadow table: (sport, total_cls, total_bucket, margin_cls, margin_bucket) -> rho
# Filled from CLA-584 first-half fits (see report section 4 and results_584_v2.json "table_h1").
RHO_V2 = {}


def load_frozen(path=None, variant="table_h1_B"):
    """Fill RHO_V2 from results_584_v2.json (variant B = multi-season sports only: MLB, NFL, NHL)."""
    path = path or os.path.join(HERE, "results_584_v2.json")
    tab = json.load(open(path))[variant]
    RHO_V2.clear()
    for k, v in tab.items():
        RHO_V2[tuple(k.split("|"))] = v
    return RHO_V2


def coupling_v2(sport, tc, tk, mc, mk, table=None):
    t = RHO_V2 if table is None else table
    key = (sport, tc, rung_bucket(sport, tc, tk), mc, rung_bucket(sport, mc, mk))
    return t.get(key, 0.0)


def structurally_exclusive(t_leg, m_leg):
    """Total YES 'Over T' and margin NO 'wins by over M' cannot both miss when M >= T:
    a winning margin above M forces the total above M >= T. Needs Kalshi strikes on both legs
    (fields 'strike'); NO total legs and YES margin legs are never exclusive by this rule."""
    if t_leg.get("cls") != "TY" or m_leg.get("cls") not in ("FN", "DN"):
        return False
    T, M = t_leg.get("strike"), m_leg.get("strike")
    return T is not None and M is not None and M >= T


def ticket_budget_v2(legs, table=None):
    """legs: dicts {sport, game, fam ('T'|'M'|None), cls, k, p (Kalshi mid), stake_usd?}.
    One exact block per game for the first T-leg and first M-leg; other legs independent."""
    flags, blocks, singles = [], [], []
    by_game = defaultdict(list)
    for lg in legs:
        if lg["sport"] not in CORE:
            flags.append("non_core_sport")
        by_game[(lg["sport"], lg["game"])].append(lg)
    for (sport, game), ls in by_game.items():
        T = [x for x in ls if x.get("fam") == "T"]
        M = [x for x in ls if x.get("fam") == "M"]
        used = set()
        if T and M:
            a, b = T[0], M[0]
            rho = coupling_v2(sport, a["cls"], a["k"], b["cls"], b["k"], table)
            if structurally_exclusive(a, b):
                rho = -1.0  # Frechet clamp -> P(both miss) = max(0, qa + qb - 1) = 0
                flags.append("structural_bracket:%s:%s" % (sport, game))
            blocks.append(dict(sport=sport, game=game, a="%s%s" % (a["cls"], a["k"]),
                               b="%s%s" % (b["cls"], b["k"]), rho=rho, dist=pair_block(a["p"], b["p"], rho)))
            used = {id(a), id(b)}
            if rho >= 0.05:
                flags.append("coupled_same_game_pair:%s:%s" % (sport, game))
            elif rho <= -0.05:
                flags.append("bracket_like_pair:%s:%s" % (sport, game))
            if sport == "NCAAF":
                flags.append("coupling_unknown:NCAAF:%s" % game)
        for x in ls:
            if id(x) not in used:
                singles.append(x)
        if used and len(ls) > 2:
            flags.append("extra_same_game_legs:%s:%s" % (sport, game))
    dc = convolve([b["dist"] for b in blocks] + [[x["p"], 1 - x["p"]] for x in singles])
    di = convolve([[x["p"], 1 - x["p"]] for x in legs])
    return {"schema": SCHEMA_TICKET, "n_legs": len(legs), "n_games": len(by_game),
            "exp_miss": round(sum(1 - x["p"] for x in legs), 4),
            "p_clean_indep": round(di[0], 5), "p_le1_indep": round(di[0] + di[1], 5),
            "p_clean_coupled": round(dc[0], 5), "p_le1_coupled": round(dc[0] + dc[1], 5),
            "delta_le1_pp": round(100 * ((dc[0] + dc[1]) - (di[0] + di[1])), 3),
            "coupled_blocks": [{k: v for k, v in b.items() if k != "dist"} for b in blocks],
            "flags": sorted(set(flags)), "stake_usd": legs[0].get("stake_usd") if legs else None}


def pair_lint(sport, tc, tk, mc, mk, pa, pb, table=None):
    rho = coupling_v2(sport, tc, tk, mc, mk, table)
    d = pair_block(pa, pb, rho)
    di = pair_block(pa, pb, 0.0)
    verdict = "coupled_prefer_switch_game" if rho >= 0.05 else ("bracket_ok" if rho <= -0.05 else "independent")
    return {"schema": SCHEMA_PAIR, "sport": sport, "a": "%s%s" % (tc, tk), "b": "%s%s" % (mc, mk),
            "rho": rho, "p_both_miss": round(d[2], 5), "p_both_miss_indep": round(di[2], 5),
            "ratio": round(d[2] / di[2], 3) if di[2] else None, "verdict": verdict}


# ------------------------------------------------------------------ fitting / validation
def rd(path):
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def resid(p, y):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return (y - p) / math.sqrt(p * (1 - p))


def load_pairs(sport, lo=0.80, hi=0.99):
    """All same-game (total rung, margin rung) pairs from CLA-543 walk-forward legs."""
    idx = defaultdict(dict)
    for r in rd(os.path.join(R, "CLA-543_scripts", "legs_%s.jsonl" % sport.lower())):
        if r["d"] < HOLDOUT:
            idx[r["g"]][(r["c"], r["k"])] = r
    out = []
    for g, m in idx.items():
        T = [(c, k) for (c, k) in m if m[(c, k)]["f"] == "T"]
        M = [(c, k) for (c, k) in m if m[(c, k)]["f"] == "M"]
        for a in T:
            for b in M:
                x, y = m[a], m[b]
                if lo <= x["p"] <= hi and lo <= y["p"] <= hi:
                    tc = {"TA": "TN", "YA": "TY"}.get(a[0], a[0])
                    mc = {"FA": "FN", "HN": "FN", "AN": "FN"}.get(b[0], b[0])  # NHL: either-team margin NO
                    out.append(dict(d=x["d"], g=g, tc=tc, tk=a[1], mc=mc, mk=b[1], raw=(a, b),
                                    pa=x["p"], ya=x["y"], pb=y["p"], yb=y["y"]))
    return out


def fit_table(pairs_by_sport, split, min_train_dates=0):
    """rho per (sport, tc, bucket, mc, bucket) from pairs dated before split[sport].
    min_train_dates > 0 (variant B) admits nothing for a sport with fewer training slates."""
    acc = defaultdict(lambda: [0.0, 0, 0, 0.0])  # sum resid prod, n, both, exp
    for sp, prs in pairs_by_sport.items():
        if len({p["d"] for p in prs if p["d"] < split[sp]}) < min_train_dates:
            continue
        for p in prs:
            if p["d"] >= split[sp]:
                continue
            key = (sp, p["tc"], rung_bucket(sp, p["tc"], p["tk"]), p["mc"], rung_bucket(sp, p["mc"], p["mk"]))
            a = acc[key]
            a[0] += resid(p["pa"], p["ya"]) * resid(p["pb"], p["yb"]); a[1] += 1
            a[2] += int(p["ya"] == 0 and p["yb"] == 0); a[3] += (1 - p["pa"]) * (1 - p["pb"])
    table, diag = {}, {}
    for key, (s, n, both, exp) in acc.items():
        rho = s / n
        z = (both - exp) / math.sqrt(exp) if exp > 0 else 0.0
        ratio = both / exp if exp > 0 else 1.0
        admit = abs(z) >= MIN_Z and not (BAND[0] <= ratio <= BAND[1])
        diag["|".join(map(str, key))] = dict(n=n, both=both, exp=round(exp, 1), ratio=round(ratio, 2),
                                             z=round(z, 2), rho=round(rho, 4), admitted=admit)
        if admit:
            table[key] = round(rho, 4)
    return table, diag


def validate(pairs_by_sport, split, table, kind=None):
    """Second-half pair-level multinomial log loss (0/1/2 misses): coupled_v2 vs independent vs
    CLA-543 single rho. Date-cluster SE of the per-pair difference. kind: None, 'TN' or 'TY'."""
    sys.path.insert(0, os.path.join(R, "CLA-543_scripts"))
    import cla543_xsport_booster_budget as B  # read-only import of the CLA-543 prototype table
    v1map = {"TN": "TOTAL_NO", "TY": "TOTAL_YES", "FN": "FAV_MARGIN_NO", "DN": "DOG_MARGIN_NO"}
    out = {}
    for sp, prs in pairs_by_sport.items():
        test = [p for p in prs if p["d"] >= split[sp] and (kind is None or p["tc"] == kind)]
        if not test:
            continue
        byd = defaultdict(lambda: [0.0, 0.0, 0, 0.0])
        tot = [0.0, 0.0, 0.0]
        both = exp_i = exp_c = 0.0
        for p in test:
            m = (1 - p["ya"]) + (1 - p["yb"])
            if m == 1:
                pass
            di = pair_block(p["pa"], p["pb"], 0.0)
            dc = pair_block(p["pa"], p["pb"], coupling_v2(sp, p["tc"], p["tk"], p["mc"], p["mk"], table))
            d1 = pair_block(p["pa"], p["pb"], B.coupling(sp, v1map[p["tc"]], v1map[p["mc"]]))
            li, lc, l1 = (-math.log(max(x[m], 1e-9)) for x in (di, dc, d1))
            byd[p["d"]][0] += lc - li; byd[p["d"]][1] += l1 - li; byd[p["d"]][2] += 1; byd[p["d"]][3] += lc - l1
            tot[0] += li; tot[1] += lc; tot[2] += l1
            both += int(m == 2); exp_i += di[2]; exp_c += dc[2]
        N = len(test)
        res = {}
        for j, name in ((0, "v2_minus_indep"), (1, "v1_minus_indep"), (3, "v2_minus_v1")):
            mean = sum(v[j] for v in byd.values()) / N
            G = len(byd)
            se = math.sqrt(sum((v[j] - mean * v[2]) ** 2 for v in byd.values()) * G / (G - 1)) / N if G > 1 else float("nan")
            res[name] = dict(mean_logloss_diff=round(mean, 6), se=round(se, 6), t=round(mean / se, 2) if se else None)
        out[sp] = dict(test_pairs=N, test_dates=len(byd), both_miss=int(both), exp_indep=round(exp_i, 1),
                       exp_v2=round(exp_c, 1), logloss_indep=round(tot[0] / N, 5), logloss_v2=round(tot[1] / N, 5),
                       logloss_v1=round(tot[2] / N, 5), **res)
    return out


def real_tickets():
    """Size-controlled real-ticket check (CLA-305 placed legs, <= Dec 26): realised minus ask-implied
    P(<=1 miss) and excess misses, tickets with vs without a same-game full-game total + margin pair."""
    rows = [r for r in rd(os.path.join(R, "CLA-305_scripts", "ticket_legs_rung.jsonl")) if r["ld"] < HOLDOUT]
    tk = defaultdict(dict)
    for r in rows:
        tk[r["tk"]][r["m"]] = r  # dedupe (tk, market)
    core = {"nba", "nfl", "nhl", "cbb", "cfb", "mlb"}

    def fam(r):
        ser = r["m"].split("-")[0]
        if r.get("prop") or any(s in ser for s in ("PROT", "TEAMTOTAL", "1H", "1Q", "2H")):
            return None
        if ser.endswith("TOTAL"):
            return "T"
        if ser.endswith("SPREAD") or ser.endswith("GAME"):
            return "M"
        return None

    grp = defaultdict(lambda: dict(n=0, le1=0, f_le1=0.0, miss=0, f_miss=0.0, var=0.0, legs=0,
                                   pair_legs=0, pair_miss=0, pair_f=0.0, pair_both=0, pair_both_f=0.0))
    for t, legs in tk.items():
        ls = list(legs.values())
        if any(r["sp"] not in core for r in ls):
            continue
        if any(r.get("a") is None or r.get("y") not in (0, 1) for r in ls):
            continue
        by_g = defaultdict(set)
        for r in ls:
            f = fam(r)
            if f:
                by_g[(r["sp"], r["m"].split("-")[1])].add((f, r["s"]))
        pair_sports = {g[0] for g, fs in by_g.items() if {"T", "M"} <= {f for f, s in fs}}
        tn_sn = {g[0] for g, fs in by_g.items() if ("T", "no") in fs and ("M", "no") in fs}
        d = convolve([[r["a"], 1 - r["a"]] for r in ls])
        misses = sum(1 - r["y"] for r in ls)
        # the TN + MN pair legs themselves (first T-NO and first M-NO on each such game)
        pl = []
        for r in ls:
            f = fam(r)
            if f and r["s"] == "no" and (r["sp"], r["m"].split("-")[1]) in {g for g, fs in by_g.items()
                                                                          if ("T", "no") in fs and ("M", "no") in fs}:
                pl.append((f, r))
        pair_games = defaultdict(dict)
        for f, r in pl:
            pair_games[r["m"].split("-")[1]].setdefault(f, r)
        for sp in {r["sp"] for r in ls}:
            key = "%s|%s" % (sp, "TNMN_pair" if sp in tn_sn else ("any_pair" if sp in pair_sports else "no_pair"))
            g = grp[key]
            g["n"] += 1; g["le1"] += int(misses <= 1); g["f_le1"] += d[0] + d[1]
            g["miss"] += misses; g["f_miss"] += sum(1 - r["a"] for r in ls)
            g["var"] += sum(r["a"] * (1 - r["a"]) for r in ls); g["legs"] += len(ls)
            for gm, fr in pair_games.items():
                if "T" in fr and "M" in fr and fr["T"]["sp"] == sp:
                    a, b = fr["T"], fr["M"]
                    g["pair_legs"] += 2; g["pair_miss"] += (1 - a["y"]) + (1 - b["y"])
                    g["pair_f"] += (1 - a["a"]) + (1 - b["a"])
                    g["pair_both"] += int(a["y"] == 0 and b["y"] == 0); g["pair_both_f"] += (1 - a["a"]) * (1 - b["a"])
    out = {}
    for k, g in sorted(grp.items()):
        n = g["n"]
        out[k] = dict(tickets=n, mean_legs=round(g["legs"] / n, 1),
                      realised_le1=round(g["le1"] / n, 4), forecast_le1=round(g["f_le1"] / n, 4),
                      excess_miss_per_ticket=round((g["miss"] - g["f_miss"]) / n, 3),
                      excess_miss_per_leg_pp=round(100 * (g["miss"] - g["f_miss"]) / g["legs"], 2),
                      z_excess=round((g["miss"] - g["f_miss"]) / math.sqrt(g["var"]), 2) if g["var"] else None,
                      pair_legs=g["pair_legs"], pair_excess_per_leg_pp=round(100 * (g["pair_miss"] - g["pair_f"]) / g["pair_legs"], 2) if g["pair_legs"] else None,
                      pair_both=g["pair_both"], pair_both_indep_ask=round(g["pair_both_f"], 2))
    return out


# ------------------------------------------------------------------ selftest
def selftest():
    # 1 rho = 0 -> independent
    d = pair_block(0.9, 0.92, 0.0)
    assert abs(d[2] - 0.1 * 0.08) < 1e-12 and abs(sum(d) - 1) < 1e-12
    # 2 marginals preserved under coupling
    for rho in (-0.3, -0.1, 0.1, 0.3, 0.9):
        d = pair_block(0.88, 0.93, rho)
        assert abs(d[1] + 2 * d[2] - (0.12 + 0.07)) < 1e-12 and min(d) >= -1e-12
    # 3 bucket mapping
    assert rung_bucket("MLB", "FN", 7) == "E" and rung_bucket("MLB", "FN", 5) == "M"
    assert rung_bucket("NHL", "TN", 9) == "E" and rung_bucket("NHL", "TY", 3) == "Y"
    # 4 lookup with a toy table; unknown -> 0
    toy = {("MLB", "TN", "E", "FN", "E"): 0.16, ("NHL", "TY", "Y", "FN", "E"): -0.1}
    assert coupling_v2("MLB", "TN", 6, "FN", 7, toy) == 0.16
    assert coupling_v2("NBA", "TN", 20, "FN", 18, toy) == 0.0
    # 5 ticket budget: coupled pair lowers P(<=1) and raises P(clean); flags set
    legs = [dict(sport="MLB", game="g1", fam="T", cls="TN", k=6, p=0.90),
            dict(sport="MLB", game="g1", fam="M", cls="FN", k=7, p=0.92),
            dict(sport="NHL", game="h1", fam="T", cls="TY", k=3, p=0.88),
            dict(sport="NHL", game="h1", fam="M", cls="FN", k=4, p=0.91),
            dict(sport="NBA", game="n1", fam=None, cls="PROP", k=0, p=0.93, stake_usd=2.5)]
    b = ticket_budget_v2(legs, toy)
    assert b["schema"] == SCHEMA_TICKET and b["stake_usd"] is None  # stake read from first leg only
    assert "coupled_same_game_pair:MLB:g1" in b["flags"] and "bracket_like_pair:NHL:h1" in b["flags"]
    # 6 a bracket pair raises P(<=1 miss)
    b2 = ticket_budget_v2(legs[2:4], toy)
    assert b2["p_le1_coupled"] > b2["p_le1_indep"] - 1e-12
    # 7 non-core flag
    assert "non_core_sport" in ticket_budget_v2([dict(sport="EPL", game="x", fam="T", cls="TN", k=3, p=0.9)], toy)["flags"]
    # 8 convolution against brute force for 3 independent legs
    ps = [0.9, 0.85, 0.95]
    dist = convolve([[p, 1 - p] for p in ps])
    brute = [0.0] * 4
    for m in range(8):
        pr = 1.0; k = 0
        for i, p in enumerate(ps):
            if m >> i & 1:
                pr *= 1 - p; k += 1
            else:
                pr *= p
        brute[k] += pr
    assert all(abs(a - b) < 1e-12 for a, b in zip(dist, brute))
    # 9 pair lint verdicts
    assert pair_lint("MLB", "TN", 6, "FN", 7, 0.9, 0.92, toy)["verdict"] == "coupled_prefer_switch_game"
    assert pair_lint("NBA", "TN", 20, "FN", 18, 0.9, 0.92, toy)["verdict"] == "independent"
    # 10 structural bracket: NHL YES Over 3.5 + NO team wins by over 3.5 -> P(both miss) = 0
    sb = ticket_budget_v2([dict(sport="NHL", game="z", fam="T", cls="TY", k=3, strike=3.5, p=0.87),
                           dict(sport="NHL", game="z", fam="M", cls="FN", k=4, strike=3.5, p=0.91)], {})
    assert abs(sb["p_le1_coupled"] - 1.0) < 1e-12 and "structural_bracket:NHL:z" in sb["flags"]
    nb = ticket_budget_v2([dict(sport="NHL", game="z", fam="T", cls="TY", k=3, strike=4.5, p=0.87),
                           dict(sport="NHL", game="z", fam="M", cls="FN", k=4, strike=3.5, p=0.91)], {})
    assert "structural_bracket:NHL:z" not in nb["flags"]
    print("selftest: 10 groups passed")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    if "--validate" in sys.argv:
        sports = ["NBA", "NCAAB", "NFL", "NCAAF", "MLB", "NHL"]
        pairs = {sp: load_pairs(sp) for sp in sports}
        res584 = json.load(open(os.path.join(HERE, "results_584.json")))
        split = {sp: res584["T1"][sp]["split_date"] for sp in sports}
        table, diag = fit_table(pairs, split)                        # variant A
        tableB, _ = fit_table(pairs, split, min_train_dates=150)     # variant B (multi-season sports only)
        val = validate(pairs, split, table)
        valB = {k: validate(pairs, split, tableB, kind=k) for k in ("TN", "TY")}
        valB["all"] = validate(pairs, split, tableB)
        tick = real_tickets()
        out = dict(split=split, admission=dict(min_z=MIN_Z, band=BAND, variant_B_min_train_dates=150),
                   table_h1={"|".join(map(str, k)): v for k, v in sorted(table.items())},
                   table_h1_B={"|".join(map(str, k)): v for k, v in sorted(tableB.items())},
                   diag_h1=diag, validation_h2=val, validation_h2_B=valB, real_tickets=tick)
        with open(os.path.join(HERE, "results_584_v2.json"), "w") as f:
            json.dump(out, f, indent=1)
        print("wrote results_584_v2.json")
