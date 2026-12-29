"""CLA-562 cross-sport transfer of gap-audit section B (pricing, devigging, execution).

Research only. Reads sibling jsonl extracts under research/claude_architect/reports/ (no database,
no Dec 27+ results). Writes json outputs to CLA-562_scripts/out/.

Passes
  A  item 5  game totals and spreads, all 6 sports: location (mean vs median) vs shape (table) decomposition,
             walk-forward by season (multi-season sports) or by week (single-season sports).
  B  item 5  Kalshi ladder inversion (Unabated style) for NBA props, NHL points, NCAAB totals/spreads:
             re-price outer rungs from the near-50% rung vs the outer rung's own tight mid.
  C  item 6  recency-of-move weighting, Kalshi analog by sport: walk-forward blend of first and last mid.
  D  item 7  maker "optimism tax" with adverse selection: simulated resting bid at the first quote, filled only
             if a later quote reaches it; edge after maker fee vs taker-at-ask, by sport x side x band.
  E  item 8  moves in win-chance points by sport: calibration of the last mid after 3+ point moves and a
             walk-forward move-bucket shift.
  F  execution  16-leg multiplier efficiency (mid/ask product) and devig arms by sport on tight Kalshi legs.
"""
import bisect
import collections
import json
import math
import os

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-562_scripts/out/"
os.makedirs(OUT, exist_ok=True)
HOLDOUT = "2026-12-27"  # results on/after this date are sealed


def rows(p):
    with open(R + p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def clip(p, lo=1e-4, hi=1 - 1e-4):
    return min(max(p, lo), hi)


def r4(x):
    return None if x is None else round(x, 4)


def cgap(items, pkey, ykey="y", ckey="cl"):
    """mean(y - p) with cluster-robust SE (clusters = ckey)."""
    n = len(items)
    if n == 0:
        return {"n": 0}
    m = sum(it[ykey] - it[pkey] for it in items) / n
    cl = collections.defaultdict(float)
    for it in items:
        cl[it[ckey]] += it[ykey] - it[pkey] - m
    D = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * (D / (D - 1))) / n if D > 1 else None
    hit = sum(it[ykey] for it in items) / n
    p = sum(it[pkey] for it in items) / n
    bse = math.sqrt(max(hit * (1 - hit), 1e-9) / n)
    return {"n": n, "clusters": D, "hit": r4(hit), "claimed": r4(p), "gap": r4(m), "se": r4(se), "binom_se": r4(bse),
            "z": (round(m / se, 2) if se else None)}


def cbrier(items, a, b, ykey="y", ckey="cl"):
    """paired Brier difference (a - b) x1e4 with cluster SE; negative favours a."""
    n = len(items)
    if n == 0:
        return {"n": 0}
    v = [((it[ykey] - it[a]) ** 2 - (it[ykey] - it[b]) ** 2) for it in items]
    m = sum(v) / n
    cl = collections.defaultdict(float)
    for it, x in zip(items, v):
        cl[it[ckey]] += x - m
    D = len(cl)
    se = math.sqrt(sum(x * x for x in cl.values()) * (D / (D - 1))) / n if D > 1 else None
    ba = sum((it[ykey] - it[a]) ** 2 for it in items) / n
    return {"n": n, "brier_a_x1e4": round(ba * 1e4, 2), "diff_x1e4": round(m * 1e4, 3),
            "se_x1e4": (round(se * 1e4, 3) if se else None), "z": (round(m / se, 2) if se else None)}


def dump(name, obj):
    with open(OUT + name, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)


# --------------------------------------------------------------------------------------------- pass A
def season_of(sp, d):
    y, mth = int(d[:4]), int(d[5:7])
    if sp == "mlb":
        return y
    return y if mth >= 7 else y - 1


def quantile(sorted_v, q):
    if not sorted_v:
        return 0.0
    i = q * (len(sorted_v) - 1)
    lo = int(math.floor(i))
    hi = min(lo + 1, len(sorted_v) - 1)
    return sorted_v[lo] + (sorted_v[hi] - sorted_v[lo]) * (i - lo)


def ecdf(sorted_v, x):
    """P(R < x) with add-one smoothing (x is a half-point offset so ties do not occur for integer data)."""
    k = bisect.bisect_left(sorted_v, x)
    return (k + 0.5) / (len(sorted_v) + 1)


def moments(v):
    n = len(v)
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    sk = sum((x - m) ** 3 for x in v) / n / sd ** 3
    s = sorted(v)
    return {"n": n, "mean": r4(m), "median": r4(quantile(s, 0.5)), "sd": r4(sd), "skew": r4(sk),
            "mean_minus_median_over_sd": r4((m - quantile(s, 0.5)) / sd)}


KS = [1.0, 1.28, 1.5, 1.75, 2.0, 2.5]


def pass_a():
    games = [g for g in rows("CLA-550_scripts/a3_games_unified.jsonl") if g["d"] < HOLDOUT]
    out = {"moments": {}, "by_season_mean_minus_median": {}, "cells": {}, "pooled": {}}
    legs_all = []
    for market in ("total", "spread"):
        for sp in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"):
            G = []
            for g in games:
                if g["sp"] != sp:
                    continue
                if market == "total":
                    if g.get("L") is None or g.get("T") is None:
                        continue
                    G.append({"d": g["d"], "line": float(g["L"]), "res": float(g["T"]) - float(g["L"]), "x": float(g["T"])})
                else:
                    if g.get("S") is None or g.get("M") is None or float(g["S"]) == 0:
                        continue
                    s = float(g["S"])
                    fm = float(g["M"]) * (1 if s > 0 else -1)
                    G.append({"d": g["d"], "line": abs(s), "res": fm - abs(s), "x": fm})
            if len(G) < 200:
                out["moments"][sp + "|" + market] = {"n": len(G), "note": "too few games with a line"}
                continue
            G.sort(key=lambda r: r["d"])
            out["moments"][sp + "|" + market] = moments([r["res"] for r in G])
            bys = collections.defaultdict(list)
            for r in G:
                bys[season_of(sp, r["d"])].append(r["res"])
            out["by_season_mean_minus_median"][sp + "|" + market] = {
                str(k): {"n": len(v), "mean": r4(sum(v) / len(v)), "median": r4(quantile(sorted(v), 0.5))}
                for k, v in sorted(bys.items())}
            # folds
            seasons = sorted(bys)
            if len(seasons) >= 3:
                blocks = [(s, [r for r in G if season_of(sp, r["d"]) == s]) for s in seasons]
            else:  # single (or two) season: weekly blocks
                wk = collections.OrderedDict()
                d0 = G[0]["d"]
                import datetime as _dt
                t0 = _dt.date.fromisoformat(d0)
                for r in G:
                    k = (_dt.date.fromisoformat(r["d"]) - t0).days // 7
                    wk.setdefault(k, []).append(r)
                blocks = list(wk.items())
            train = []
            for bk, test in blocks:
                if len(train) < 300:
                    train.extend(test)
                    continue
                res = sorted(r["res"] for r in train)
                n = len(res)
                mb = sum(res) / n
                sd = math.sqrt(sum((x - mb) ** 2 for x in res) / (n - 1))
                medb = quantile(res, 0.5)
                for r in test:
                    for k in KS:
                        # ceiling NO: x < theta, theta = floor(line + k sd) + 0.5
                        th = math.floor(r["line"] + k * sd) + 0.5
                        u = th - r["line"]
                        y = 1 if r["x"] < th else 0
                        leg = {"sp": sp, "mk": market, "side": "ceilNO", "k": k, "d": r["d"], "cl": r["d"], "y": y,
                               "n0": clip(phi(u / sd)), "n1": clip(phi((u - mb) / sd)), "n2": clip(phi((u - medb) / sd)),
                               "tab": clip(ecdf(res, u))}
                        legs_all.append(leg)
                        th = math.ceil(r["line"] - k * sd) - 0.5
                        u = th - r["line"]
                        y = 1 if r["x"] > th else 0
                        leg = {"sp": sp, "mk": market, "side": "floorYES", "k": k, "d": r["d"], "cl": r["d"], "y": y,
                               "n0": clip(1 - phi(u / sd)), "n1": clip(1 - phi((u - mb) / sd)),
                               "n2": clip(1 - phi((u - medb) / sd)), "tab": clip(1 - ecdf(res, u))}
                        legs_all.append(leg)
                train.extend(test)
    # score
    groups = collections.defaultdict(list)
    for L in legs_all:
        groups[(L["sp"], L["mk"], L["side"])].append(L)
    for key, LL in sorted(groups.items()):
        cell = {"test_games": len({(x["d"], x["k"]) for x in LL}) // len(KS) if LL else 0, "test_dates": len({x["d"] for x in LL})}
        for arm in ("n0", "n1", "n2", "tab"):
            cell["own90_" + arm] = cgap([x for x in LL if x[arm] >= 0.90], arm)
        common = [x for x in LL if x["n0"] >= 0.90 or x["tab"] >= 0.90]
        cell["common90_brier"] = {a + "_vs_tab": cbrier(common, a, "tab") for a in ("n0", "n1", "n2")}
        cell["common90_gap"] = {a: cgap(common, a) for a in ("n0", "n1", "n2", "tab")}
        out["cells"]["|".join(key)] = cell
    # pooled over sports per market x side for the lower of n1/tab ("min arm")
    for L in legs_all:
        L["mn"] = min(L["n1"], L["tab"])
    for key, LL in sorted(groups.items()):
        out["cells"]["|".join(key)]["own90_min_n1_tab"] = cgap([x for x in LL if x["mn"] >= 0.90], "mn")
    with open(OUT + "a_tail_legs.jsonl", "w") as f:
        for L in legs_all:
            f.write(json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in L.items() if k != "cl"}) + "\n")
    dump("a_game_lines_location_vs_shape.json", out)
    return out


# --------------------------------------------------------------------------------------------- pass B
def nb_sf(k, mu, alpha):
    """P(X >= k) for NB2 (alpha=0 -> Poisson)."""
    if k <= 0:
        return 1.0
    if alpha <= 1e-9:
        p = math.exp(-mu)
        s = p
        for x in range(1, k):
            p *= mu / x
            s += p
        return max(0.0, 1 - s)
    r = 1.0 / alpha
    pr = r / (r + mu)
    lp0 = r * math.log(pr)
    s = 0.0
    lgr = math.lgamma(r)
    for x in range(0, k):
        s += math.exp(math.lgamma(x + r) - lgr - math.lgamma(x + 1) + lp0 + x * math.log(1 - pr))
    return max(0.0, 1 - s)


def solve_mu(k, q, alpha):
    lo, hi = 1e-3, 80.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if nb_sf(k, mid, alpha) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


ALPHAS = [0.0, 0.02, 0.05, 0.1, 0.2, 0.35]
SIGMAS = {"KXNCAAMBTOTAL": [10, 12, 14, 16, 18], "KXNCAAMBSPREAD": [8, 10, 11, 12, 14]}


def pass_b():
    P = [r for r in rows("CLA-264_scripts/panel_cls.jsonl") if r["d"] < HOLDOUT and r.get("mid") is not None]
    lad = collections.defaultdict(dict)  # (se, d, ladder key) -> thr -> {q_yes, width, rows}
    for r in P:
        if r.get("w") is None or r["w"] > 5 or r.get("qc") in ("EMPTY_BOOK", "NO_BID"):
            continue
        tk, sd = r["l"].rsplit(":", 1)
        parts = tk.split("-")
        se = r["se"]
        last = parts[-1]
        if se in ("KXNCAAMBGAME",):
            continue
        if se == "KXNCAAMBTOTAL":
            key, thr = parts[1], float(last)
        elif se == "KXNCAAMBSPREAD":
            team = last.rstrip("0123456789")
            num = last[len(team):]
            if not num:
                continue
            key, thr = parts[1] + "|" + team, float(num)
        else:
            if len(parts) < 4:
                continue
            key, thr = parts[1] + "|" + parts[2], int(last)
        q = r["mid"] if sd == "yes" else 1 - r["mid"]
        cell = lad[(se, r["d"], key)].setdefault(thr, {"q": [], "rows": []})
        cell["q"].append(q)
        cell["rows"].append(r)
    # build anchor + outer legs
    legs = []
    for (se, d, key), rungs in lad.items():
        qs = {t: sum(v["q"]) / len(v["q"]) for t, v in rungs.items()}
        cand = [(abs(q - 0.5), t) for t, q in qs.items() if 0.25 <= q <= 0.75]
        if not cand:
            continue
        _, ta = min(cand)
        qa = qs[ta]
        for t, v in rungs.items():
            if t == ta:
                continue
            for r in v["rows"]:
                if r.get("qc") != "TIGHT" or r["mid"] < 0.85 or r.get("y") is None:
                    continue
                legs.append({"se": se, "sp": r["sp"], "d": d, "cl": r["g"], "y": r["y"], "mid": r["mid"], "a": r["a"],
                             "sd": r["l"].rsplit(":", 1)[1], "thr": t, "ta": ta, "qa": qa})
    dates = sorted({L["d"] for L in legs})
    # per-series walk-forward dispersion fit
    def pred(L, par):
        se = L["se"]
        if se in SIGMAS:
            # normal: P(X > t) ; X - line, line implied by anchor: q_a = P(X > ta) => mu = ta + sigma*Phi^-1(q_a)
            z = inv_phi(L["qa"])
            mu = L["ta"] + par * z
            qy = 1 - phi((L["thr"] - mu) / par)
        else:
            mu = solve_mu(int(L["ta"]), L["qa"], par)
            qy = nb_sf(int(L["thr"]), mu, par)
        return clip(qy if L["sd"] == "yes" else 1 - qy)

    cache = {}
    for L in legs:
        grid = SIGMAS.get(L["se"], ALPHAS)
        for par in grid:
            cache[(id(L), par)] = pred(L, par)
        if L["se"] not in SIGMAS:
            L["pois"] = cache[(id(L), 0.0)]
    scored = []
    by_se = collections.defaultdict(list)
    for L in legs:
        by_se[L["se"]].append(L)
    fits = {}
    for se, LL in by_se.items():
        grid = SIGMAS.get(se, ALPHAS)
        ds = sorted({L["d"] for L in LL})
        fits[se] = {}
        for i, dd in enumerate(ds):
            if i < 5:
                continue
            tr = [L for L in LL if L["d"] < dd]
            best = min(grid, key=lambda par: sum((L["y"] - cache[(id(L), par)]) ** 2 for L in tr))
            fits[se][dd] = best
            for L in LL:
                if L["d"] == dd:
                    L["inv"] = cache[(id(L), best)]
                    L["par"] = best
                    scored.append(L)
    out = {"n_ladder_legs": len(legs), "n_scored": len(scored), "fits_last": {se: (list(v.items())[-1] if v else None) for se, v in fits.items()}, "cells": {}}
    for L in scored:
        L["mn"] = min(L["inv"], L["mid"])
    grp = collections.defaultdict(list)
    for L in scored:
        grp[(L["sp"], L["se"], L["sd"])].append(L)
        grp[(L["sp"], "ALL", "ALL")].append(L)
    for k, LL in sorted(grp.items()):
        c = {"vs_mid": cgap(LL, "mid"), "vs_inv": cgap(LL, "inv"), "brier_inv_vs_mid": cbrier(LL, "inv", "mid"),
             "brier_min_vs_mid": cbrier(LL, "mn", "mid")}
        if "pois" in LL[0]:
            c["brier_pois_vs_mid"] = cbrier(LL, "pois", "mid")
            c["vs_pois"] = cgap(LL, "pois")
        c["mid90_vs_mid"] = cgap([x for x in LL if x["mid"] >= 0.90], "mid")
        c["inv90_vs_inv"] = cgap([x for x in LL if x["inv"] >= 0.90], "inv")
        out["cells"]["|".join(k)] = c
    dump("b_ladder_inversion.json", out)
    return out


def inv_phi(p):
    p = clip(p, 1e-6, 1 - 1e-6)
    lo, hi = -8.0, 8.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if phi(m) < p:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------------------------- C, D, E
def fee_taker(p):
    return 0.07 * p * (1 - p)


def fee_maker(p):
    return 0.0175 * p * (1 - p)


def band(p):
    if p < 0.85:
        return "a80_85"
    if p < 0.90:
        return "b85_90"
    if p < 0.95:
        return "c90_95"
    return "d95_99"


def pass_cde():
    F = []
    for r in rows("CLA-090_scripts/legs_fl.jsonl"):
        if r.get("hit") is None or r.get("fm") is None or r.get("lm") is None or r.get("fa") is None or r.get("la") is None:
            continue
        if r["tip"][:10] >= HOLDOUT:
            continue
        r["y"] = r["hit"]
        r["cl"] = r.get("gid") or r["e"]
        r["d"] = r["tip"][:10]
        r["b0"] = round(2 * r["fm"] - r["fa"], 4)
        r["bl"] = round(2 * r["lm"] - r["la"], 4)
        r["w0"] = round(r["fa"] - r["b0"], 4)
        r["wl"] = round(r["la"] - r["bl"], 4)
        r["mv"] = round((r["lm"] - r["fm"]) * 100, 2)
        F.append(r)
    out_c, out_d, out_e = {}, {}, {}
    # ---- C: recency-of-move blend (walk-forward by date, per sport); tight first and last quotes, last mid >= 0.80
    C = [r for r in F if r["w0"] <= 0.05 and r["wl"] <= 0.05 and r["lm"] >= 0.80]
    W = [round(0.05 * i, 2) for i in range(0, 25)]
    for sp in ("nba", "nhl", "ncaab"):
        S = [r for r in C if r["s"] == sp]
        ds = sorted({r["d"] for r in S})
        sc = []
        for i, dd in enumerate(ds):
            if i < 5:
                continue
            tr = [r for r in S if r["d"] < dd]
            wb = min(W, key=lambda w: sum((r["y"] - clip(w * r["lm"] + (1 - w) * r["fm"])) ** 2 for r in tr))
            for r in S:
                if r["d"] == dd:
                    sc.append(dict(r, pw=clip(wb * r["lm"] + (1 - wb) * r["fm"]), wb=wb))
        moved = [r for r in S if abs(r["mv"]) >= 1]
        flat = [r for r in S if abs(r["mv"]) < 1]
        out_c[sp] = {"n": len(S), "moved_last_mid": cgap(moved, "lm"), "flat_last_mid": cgap(flat, "lm"),
                     "moved_first_mid": cgap(moved, "fm"),
                     "wf_blend_vs_last": cbrier(sc, "pw", "lm"),
                     "w_path": sorted(collections.Counter(r["wb"] for r in sc).items())}
    dump("c_recency_blend.json", out_c)
    # ---- D: maker fill simulation
    D = [r for r in F if r["w0"] <= 0.05 and r["b0"] >= 0.80 and r["b0"] <= 0.98 and r["fa"] < 0.995]
    for r in D:
        r["fill_strict"] = 1 if r["la"] <= r["b0"] + 1e-9 else 0
        r["fill_loose"] = 1 if (r["lm"] <= r["b0"] + 1e-9 or (r.get("pm") is not None and r["pm"] <= r["b0"] + 1e-9)) else 0
        r["net_maker"] = r["y"] - r["b0"] - fee_maker(r["b0"])
        r["net_taker"] = r["y"] - r["fa"] - fee_taker(r["fa"])
        r["bf"] = r["b0"]
    grp = collections.defaultdict(list)
    for r in D:
        grp[(r["s"], r["sd"], band(r["fm"]))].append(r)
        grp[(r["s"], "ALL", "ALL")].append(r)
    for k, LL in sorted(grp.items()):
        fs = [r for r in LL if r["fill_strict"]]
        fl = [r for r in LL if r["fill_loose"]]
        nf = [r for r in LL if not r["fill_loose"]]

        def net(xs, key):
            if not xs:
                return None
            return r4(sum(x[key] for x in xs) / len(xs))
        out_d["|".join(k)] = {
            "n": len(LL), "fill_rate_strict": r4(len(fs) / len(LL)), "fill_rate_loose": r4(len(fl) / len(LL)),
            "all_vs_bid": cgap(LL, "bf"), "all_vs_first_mid": cgap(LL, "fm"), "all_vs_first_ask": cgap(LL, "fa"),
            "filled_strict_vs_bid": cgap(fs, "bf"), "filled_loose_vs_bid": cgap(fl, "bf"),
            "unfilled_vs_first_ask": cgap(nf, "fa"),
            "net_per_contract": {"maker_filled_strict": net(fs, "net_maker"), "maker_filled_loose": net(fl, "net_maker"),
                                 "taker_all_at_first_ask": net(LL, "net_taker"), "maker_naive_all": net(LL, "net_maker")}}
    dump("d_maker_fill_sim.json", out_d)
    # ---- E: moves in win-chance points
    E = [r for r in F if r["w0"] <= 0.05 and r["wl"] <= 0.05 and r["lm"] >= 0.80]

    def mb(m):
        if m <= -3:
            return "a_fall3p"
        if m <= -1:
            return "b_fall1_3"
        if m < 1:
            return "c_flat"
        if m < 3:
            return "d_rise1_3"
        return "e_rise3p"
    for r in E:
        r["mb"] = mb(r["mv"])
    g2 = collections.defaultdict(list)
    for r in E:
        g2[(r["s"], r["mb"])].append(r)
    for k, LL in sorted(g2.items()):
        out_e["|".join(k)] = {"last_mid": cgap(LL, "lm"), "first_mid": cgap(LL, "fm"),
                             "share_of_sport": r4(len(LL) / len([x for x in E if x["s"] == k[0]]))}
    # walk-forward shrunk bucket shift
    for sp in ("nba", "nhl", "ncaab"):
        S = [r for r in E if r["s"] == sp]
        ds = sorted({r["d"] for r in S})
        sc = []
        for i, dd in enumerate(ds):
            if i < 5:
                continue
            tr = [r for r in S if r["d"] < dd]
            sh = {}
            for b in {r["mb"] for r in tr}:
                xs = [r for r in tr if r["mb"] == b]
                sh[b] = sum(r["y"] - r["lm"] for r in xs) / (len(xs) + 300)
            for r in S:
                if r["d"] == dd:
                    sc.append(dict(r, ps=clip(r["lm"] + sh.get(r["mb"], 0))))
        out_e[sp + "|WF_shift_vs_last"] = cbrier(sc, "ps", "lm")
        big = [r for r in sc if abs(r["mv"]) >= 3]
        out_e[sp + "|WF_shift_vs_last_moves3p"] = cbrier(big, "ps", "lm")
    dump("e_move_points.json", out_e)
    return out_c, out_d, out_e


# --------------------------------------------------------------------------------------------- F
def pass_f():
    T = [r for r in rows("CLA-188_scripts/dv_rows.jsonl") if r["d"] < HOLDOUT]
    out = {"devig_by_sport_band": {}, "multiplier16": {}}
    for r in T:
        r["cl"] = r["g"]
    grp = collections.defaultdict(list)
    for r in T:
        if r.get("w") is None or r["w"] > 5 or r.get("m") is None:
            continue
        grp[(r["sp"], "90p" if r["m"] >= 0.90 else "80_90")].append(r)
    for k, LL in sorted(grp.items()):
        out["devig_by_sport_band"]["|".join(k)] = {
            "mid": cgap(LL, "m"), "ask": cgap(LL, "a"), "bid": cgap(LL, "b"), "proportional": cgap(LL, "pr"),
            "power": cgap(LL, "pw"), "brier_power_vs_mid": cbrier(LL, "pw", "m"), "brier_prop_vs_mid": cbrier(LL, "pr", "m")}
    # multiplier efficiency: sixteen legs at the ask vs mid, by sport x band; plus taker fee per leg
    for k, LL in sorted(grp.items()):
        lr = [math.log(r["m"] / r["a"]) for r in LL]
        mean_lr = sum(lr) / len(lr)
        fee = sum(fee_taker(r["a"]) for r in LL) / len(LL)
        out["multiplier16"]["|".join(k)] = {"n": len(LL), "mean_ln_mid_over_ask": r4(mean_lr),
                                            "payout16_at_ask_over_mid": r4(math.exp(16 * mean_lr)),
                                            "payout8_at_ask_over_mid": r4(math.exp(8 * mean_lr)),
                                            "mean_half_spread_c": r4(sum(r["a"] - r["m"] for r in LL) / len(LL) * 100),
                                            "mean_taker_fee_c_single": r4(fee * 100)}
    dump("f_devig_and_multiplier.json", out)
    return out


if __name__ == "__main__":
    a = pass_a()
    print("A done", len(a["cells"]))
    b = pass_b()
    print("B done", b["n_ladder_legs"], b["n_scored"])
    pass_cde()
    print("CDE done")
    pass_f()
    print("F done")
