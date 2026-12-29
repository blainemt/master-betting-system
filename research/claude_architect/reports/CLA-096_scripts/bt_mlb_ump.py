"""CLA-096 re-run: walk-forward test of an outcome-level plate-umpire index on MLB strikeout legs and totals.

This is NOT the pitch-level BUM/SELL rebuild (no multi-season pitch locations with an umpire are on disk). It asks the
leg-level question the Reddit thread implies: does a plate umpire's own history of starter strikeouts above expectation
predict tonight's strikeout rungs, real Kalshi strikeout legs, or the game total?

Inputs (read-only): research/freebuff_runs/fbq529_work/games_20xx.parquet (plate umpire), box_starters_20xx.parquet,
kalshi_k_quotes.parquet (2026 quotes with results), CLA-086_scripts/mlb_feat.jsonl (closing totals 2023-Aug 2025).
As-of rule: every pitcher baseline, league mean and umpire index uses games on strictly earlier dates. 2023 is burn-in.
Residuals are centred on the as-of league mean, so the index is centred (the FBQ-833 index was not).
Placebo: plate umpires shuffled among games within a season, 300 times.
usage (repo root): python3 research/claude_architect/reports/CLA-096_scripts/bt_mlb_ump.py
"""
import json
import math
import os
import random
import unicodedata
from collections import defaultdict

import pyarrow.parquet as pq

D = "research/freebuff_runs/fbq529_work"
FEAT = "research/claude_architect/reports/CLA-086_scripts/mlb_feat.jsonl"
SHRINK = 9.0      # plate games (CLA-095 section 5.2, a pitch-level constant; see T2 for what outcomes imply)
MIN_UMP = 20      # prior plate games needed
LG_K, LG_BB, PRIOR_BF = 0.225, 0.082, 150.0
REPS = 300


def norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()


def cl(vals, keys):
    n = len(vals)
    m = sum(vals) / n
    g = defaultdict(float)
    for v, k in zip(vals, keys):
        g[k] += v - m
    G = len(g)
    return m, math.sqrt(sum(x * x for x in g.values()) / (n * n) * (G / (G - 1))), G


def slope(xs, ys, keys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    g = defaultdict(float)
    for x, y, k in zip(xs, ys, keys):
        g[k] += (x - mx) * (y - my - b * (x - mx))
    G = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * G / (G - 1)) / sxx
    syy = sum((y - my) ** 2 for y in ys)
    return {"n": n, "slope": round(b, 4), "se": round(se, 4), "z": round(b / se, 2), "corr": round(b * math.sqrt(sxx / syy), 4), "clusters": G}


def bslope(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((x - mb) ** 2 for x in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else float("nan")


def pois_ge(k, lam):
    lam = max(lam, 0.05)
    t = math.exp(-lam)
    s = t
    for j in range(1, k):
        t *= lam / j
        s += t
    return 1.0 - s


def terc(vals):
    q = sorted(vals)
    return q[len(q) // 3], q[2 * len(q) // 3]


def tnum(x, c):
    return 0 if x < c[0] else 1 if x < c[1] else 2


def precompute():
    """Per game: centred starter-K, walk and run residuals and starter rows. Nothing here depends on the umpire."""
    games, starts = {}, defaultdict(list)
    for y in (2023, 2024, 2025, 2026):
        for r in pq.read_table(os.path.join(D, "games_%d.parquet" % y)).to_pylist():
            if r["game_type"] == "R" and r["status"] == "Final" and r["hp_ump_id"] and r["home_score"] is not None:
                games[r["game_pk"]] = dict(pk=r["game_pk"], s=r["season"], d=r["official_date"], ump=r["hp_ump_id"], runs=r["home_score"] + r["away_score"])
        for r in pq.read_table(os.path.join(D, "box_starters_%d.parquet" % y)).to_pylist():
            if r["gamesStarted"] == 1 and r["battersFaced"]:
                starts[r["game_pk"]].append(dict(pid=r["pitcher_id"], nm=norm(r["name"]), K=r["strikeOuts"], BB=r["baseOnBalls"], BF=r["battersFaced"]))
    order = sorted((g for g in games.values() if len(starts.get(g["pk"]) or []) == 2), key=lambda g: (g["d"], g["pk"]))
    ph = defaultdict(list)
    run = defaultdict(lambda: [0.0, 0.0, 0.0, 0])    # season -> sums of raw kres, bbres, runs, games (to date)
    fin = {}
    G = []
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and order[j]["d"] == order[i]["d"]:
            j += 1
        day = order[i:j]
        S = day[0]["s"]
        cur, prev = run[S], fin.get(S - 1)
        if cur[3] >= 150 or prev is None:
            n = max(cur[3], 1)
            mk, mb, mr = cur[0] / n, cur[1] / n, (cur[2] / n if cur[3] >= 50 else 8.8)
        else:
            w = cur[3] / 150.0
            mk = w * (cur[0] / max(cur[3], 1)) + (1 - w) * prev[0]
            mb = w * (cur[1] / max(cur[3], 1)) + (1 - w) * prev[1]
            mr = w * (cur[2] / max(cur[3], 1)) + (1 - w) * prev[2]
        new = []
        for g in day:
            kres = bbres = 0.0
            srows = []
            for s in starts[g["pk"]]:
                hh = [x for x in ph[s["pid"]] if x[0] >= S - 1]
                bf = sum(x[3] for x in hh)
                pK = (sum(x[1] for x in hh) + LG_K * PRIOR_BF) / (bf + PRIOR_BF)
                pBB = (sum(x[2] for x in hh) + LG_BB * PRIOR_BF) / (bf + PRIOR_BF)
                ebf = (bf + 22.0 * 3) / (len(hh) + 3)
                kres += s["K"] - s["BF"] * pK
                bbres += s["BB"] - s["BF"] * pBB
                srows.append(dict(K=s["K"], lam=pK * ebf + mk / 2.0, nprior=len(hh), nm=s["nm"]))
            rec = dict(pk=g["pk"], s=S, d=g["d"], ump=g["ump"], kres=kres - mk, bbres=bbres - mb, rres=g["runs"] - mr, st=srows)
            G.append(rec)
            new.append((kres, bbres, g["runs"], g))
        for kres, bbres, runs, g in new:
            cur[0] += kres; cur[1] += bbres; cur[2] += runs; cur[3] += 1
            for s in starts[g["pk"]]:
                ph[s["pid"]].append((S, s["K"], s["BB"], s["BF"]))
        if j == len(order) or order[j]["s"] != S:
            fin[S] = (cur[0] / cur[3], cur[1] / cur[3], cur[2] / cur[3])
        i = j
    return G


def index(G, assign):
    """As-of shrunk umpire indices for each game under a given game -> umpire assignment."""
    uh = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
    out = []
    i = 0
    while i < len(G):
        j = i
        while j < len(G) and G[j]["d"] == G[i]["d"]:
            j += 1
        for g in G[i:j]:
            h = uh[assign[g["pk"]]]
            out.append((h[3], h[0] / (h[3] + SHRINK), h[1] / (h[3] + SHRINK), h[2] / (h[3] + SHRINK)))
        for g in G[i:j]:
            h = uh[assign[g["pk"]]]
            h[0] += g["kres"]; h[1] += g["bbres"]; h[2] += g["rres"]; h[3] += 1
        i = j
    return out


def headline(G, idx, close):
    """The five numbers used for the placebo comparison."""
    ev = [(g, x) for g, x in zip(G, idx) if g["s"] >= 2024 and x[0] >= MIN_UMP]
    kb = bslope([x[1] for g, x in ev], [g["kres"] for g, x in ev])
    bb = bslope([x[2] for g, x in ev], [g["bbres"] for g, x in ev])
    tg = [(g, x) for g, x in ev if g["pk"] in close]
    tb = bslope([x[1] for g, x in tg], [close[g["pk"]] for g, x in tg])
    c23 = terc([x[1] for g, x in zip(G, idx) if g["s"] == 2023 and x[0] >= MIN_UMP])
    lo = [1.0 if close[g["pk"]] < 6.5 else 0.0 for g, x in tg if tnum(x[1], c23) == 0]
    hi = [1.0 if close[g["pk"]] < 6.5 else 0.0 for g, x in tg if tnum(x[1], c23) == 2]
    y3 = {0: [0, 0], 2: [0, 0]}
    for S in (2024, 2025, 2026):
        c = terc([x[1] for g, x in zip(G, idx) if g["s"] < S and x[0] >= MIN_UMP])
        for g, x in ev:
            if g["s"] == S:
                t = tnum(x[1], c)
                if t != 1:
                    for s in g["st"]:
                        if s["nprior"] >= 5:
                            y3[t][0] += 1 if s["K"] >= 3 else 0
                            y3[t][1] += 1
    return [kb, bb, tb, 100 * (sum(hi) / len(hi) - sum(lo) / len(lo)), 100 * (y3[2][0] / y3[2][1] - y3[0][0] / y3[0][1])]


def main():
    G = precompute()
    real = {g["pk"]: g["ump"] for g in G}
    idx = index(G, real)
    close = {}
    for l in open(FEAT):
        r = json.loads(l)
        if r.get("tl") is not None and r.get("tot") is not None and r.get("inn", 9) >= 9:
            close[r["pk"]] = r["tot"] - r["tl"]
    out = {"games": len(G), "shrink_games": SHRINK, "min_prior_ump_games": MIN_UMP}
    ev = [(g, x) for g, x in zip(G, idx) if g["s"] >= 2024 and x[0] >= MIN_UMP]
    dk = [g["d"] for g, x in ev]
    out["eval_games_2024_2026"] = len(ev)
    out["idxK_mean_sd"] = [round(sum(x[1] for g, x in ev) / len(ev), 4), round(math.sqrt(sum(x[1] ** 2 for g, x in ev) / len(ev)), 4)]
    out["game_kres_mean_sd"] = [round(sum(g["kres"] for g, x in ev) / len(ev), 4), round(math.sqrt(sum(g["kres"] ** 2 for g, x in ev) / len(ev)), 3)]

    t1 = {"K_pooled": slope([x[1] for g, x in ev], [g["kres"] for g, x in ev], dk), "BB_pooled": slope([x[2] for g, x in ev], [g["bbres"] for g, x in ev], dk), "runs_on_idxR": slope([x[3] for g, x in ev], [g["rres"] for g, x in ev], dk), "runs_on_idxK": slope([x[1] for g, x in ev], [g["rres"] for g, x in ev], dk), "runs_on_idxBB": slope([x[2] for g, x in ev], [g["rres"] for g, x in ev], dk)}
    for S in (2024, 2025, 2026):
        e = [(g, x) for g, x in ev if g["s"] == S]
        t1["K_%d" % S] = slope([x[1] for g, x in e], [g["kres"] for g, x in e], [g["d"] for g, x in e])
        t1["BB_%d" % S] = slope([x[2] for g, x in e], [g["bbres"] for g, x in e], [g["d"] for g, x in e])
    out["T1_slopes"] = t1

    us = defaultdict(list)
    for g in G:
        us[(g["ump"], g["s"])].append(g)
    pr = {"K": ([], []), "BB": ([], []), "runs": ([], [])}
    for (u, s), gs in us.items():
        nx = us.get((u, s + 1))
        if len(gs) >= 15 and nx and len(nx) >= 15:
            for key, f in (("K", "kres"), ("BB", "bbres"), ("runs", "rres")):
                pr[key][0].append(sum(x[f] for x in gs) / len(gs))
                pr[key][1].append(sum(x[f] for x in nx) / len(nx))
    st2 = {"ump_season_pairs": len(pr["K"][0])}
    for key, f in (("K", "kres"), ("BB", "bbres"), ("runs", "rres")):
        big = [gs for gs in us.values() if len(gs) >= 20]
        means = [sum(x[f] for x in gs) / len(gs) for gs in big]
        nbar = sum(len(gs) for gs in big) / len(big)
        sdg = math.sqrt(sum(g[f] ** 2 for g in G) / len(G))
        mm = sum(means) / len(means)
        v_obs = sum((m - mm) ** 2 for m in means) / len(means)
        v_noise = sum(sdg ** 2 / len(gs) for gs in big) / len(big)
        rel = max(v_obs - v_noise, 0.0) / v_obs
        st2[key] = {"yoy_corr": round(corr(*pr[key]), 3), "sd_ump_season_mean": round(math.sqrt(v_obs), 3), "noise_sd": round(math.sqrt(v_noise), 3), "true_sd_between_umps": round(math.sqrt(max(v_obs - v_noise, 0.0)), 3), "reliability_one_season": round(rel, 3), "implied_shrink_games": round(nbar * (1 - rel) / rel, 0) if rel > 0 else None, "mean_games": round(nbar, 1)}
    out["T2_stability"] = st2

    recs = []
    for S in (2024, 2025, 2026):
        c = terc([x[1] for g, x in zip(G, idx) if g["s"] < S and x[0] >= MIN_UMP])
        for g, x in ev:
            if g["s"] == S:
                for s in g["st"]:
                    if s["nprior"] >= 5:
                        recs.append((s, g["d"], x[1], tnum(x[1], c), g["pk"]))
    t3 = {"starter_rows": len(recs)}
    for name, f in (("YES 2+", lambda s: s["K"] >= 2), ("YES 3+", lambda s: s["K"] >= 3), ("YES 4+", lambda s: s["K"] >= 4), ("NO 8+", lambda s: s["K"] < 8), ("NO 9+", lambda s: s["K"] < 9), ("NO 10+", lambda s: s["K"] < 10)):
        cells = []
        for t in (0, 1, 2):
            sub = [(s, d) for s, d, _, tt, _ in recs if tt == t]
            c = cl([1.0 if f(s) else 0.0 for s, d in sub], [d for s, d in sub])
            cells.append([len(sub), round(100 * c[0], 2), round(100 * c[1], 2)])
        d = cells[2][1] - cells[0][1]
        se = math.sqrt(cells[2][2] ** 2 + cells[0][2] ** 2)
        t3[name] = {"low_mid_high_n_hit_se": cells, "high_minus_low_pp": round(d, 2), "se": round(se, 2), "z": round(d / se, 2)}
    br = {}
    for k in (2, 3, 4, 6, 8, 9, 10):
        row = {}
        base = [(pois_ge(k, s["lam"]) - (1.0 if s["K"] >= k else 0.0)) ** 2 for s, d, ix, t, pk in recs]
        row["hit_pct"] = round(100 * sum(1 for s, d, ix, t, pk in recs if s["K"] >= k) / len(recs), 2)
        row["base_pred_pct"] = round(100 * sum(pois_ge(k, s["lam"]) for s, d, ix, t, pk in recs) / len(recs), 2)
        row["brier_base"] = round(sum(base) / len(base), 5)
        for w in (1.0, 0.5, 0.15):
            alt = [(pois_ge(k, s["lam"] + w * ix / 2.0) - (1.0 if s["K"] >= k else 0.0)) ** 2 for s, d, ix, t, pk in recs]
            c = cl([a - b for a, b in zip(base, alt)], [d for s, d, ix, t, pk in recs])
            row["gain_w%s" % w] = [round(c[0], 6), round(c[1], 6), round(c[0] / c[1], 2)]
        br["K>=%d" % k] = row
    t3["poisson_rung_brier_gain_by_umpire_weight_gain_se_z"] = br
    out["T3_starter_K_rungs"] = t3

    c26 = terc([x[1] for g, x in zip(G, idx) if g["s"] < 2026 and x[0] >= MIN_UMP])
    by = {}
    for g, x in ev:
        if g["s"] == 2026:
            for s in g["st"]:
                if s["nprior"] >= 5:
                    by[(g["pk"], s["nm"])] = (g["d"], x[1])
    legs = {"yes_floor": [], "no_ceiling": []}
    seen = unj = 0
    for q in pq.read_table(os.path.join(D, "kalshi_k_quotes.parquet")).to_pylist():
        if q["game_pk"] is None or q["result"] not in ("yes", "no") or q["yes_bid_pre"] is None or q["yes_ask_pre"] is None:
            continue
        seen += 1
        r = by.get((int(q["game_pk"]), norm((q["title"] or "").split(":")[0])))
        if r is None:
            unj += 1
            continue
        w = q["yes_ask_pre"] - q["yes_bid_pre"]
        if w < 0 or w >= 0.05 - 1e-9:
            continue
        mid = 0.5 * (q["yes_ask_pre"] + q["yes_bid_pre"])
        t = tnum(r[1], c26)
        if q["yes_ask_pre"] >= 0.85:
            legs["yes_floor"].append(dict(d=r[0], t=t, idx=r[1], y=1.0 if q["result"] == "yes" else 0.0, mid=mid, ask=q["yes_ask_pre"], g=int(q["game_pk"])))
        if 1.0 - q["yes_bid_pre"] >= 0.85:
            legs["no_ceiling"].append(dict(d=r[0], t=t, idx=r[1], y=1.0 if q["result"] == "no" else 0.0, mid=1.0 - mid, ask=1.0 - q["yes_bid_pre"], g=int(q["game_pk"])))
    t4 = {"quotes_with_game": seen, "unjoined_to_eligible_start": unj, "tercile_cuts_from_2023_2025": [round(c26[0], 3), round(c26[1], 3)]}
    for name, L in legs.items():
        blk = {"n": len(L), "dates": len({x["d"] for x in L}), "games": len({x["g"] for x in L})}
        cells = {}
        for t, lab in ((0, "low"), (1, "mid"), (2, "high")):
            s = [x for x in L if x["t"] == t]
            c = cl([x["y"] - x["mid"] for x in s], [x["d"] for x in s])
            ca = cl([x["y"] - x["ask"] for x in s], [x["d"] for x in s])
            cells[lab] = c
            blk[lab] = {"n": len(s), "hit_pct": round(100 * sum(x["y"] for x in s) / len(s), 2), "mid_pct": round(100 * sum(x["mid"] for x in s) / len(s), 2), "hit_minus_mid_pp": round(100 * c[0], 2), "se": round(100 * c[1], 2), "hit_minus_ask_pp": round(100 * ca[0], 2)}
        d = cells["high"][0] - cells["low"][0]
        se = math.sqrt(cells["high"][1] ** 2 + cells["low"][1] ** 2)
        blk["high_minus_low_pp"] = [round(100 * d, 2), round(100 * se, 2), round(d / se, 2)]
        blk["slope_hit_minus_mid_on_idxK_date_clusters"] = slope([x["idx"] for x in L], [x["y"] - x["mid"] for x in L], [x["d"] for x in L])
        blk["slope_game_clusters"] = slope([x["idx"] for x in L], [x["y"] - x["mid"] for x in L], [x["g"] for x in L])
        t4[name] = blk
    out["T4_kalshi_K_legs_2026_width_lt_5c_ask_ge_0.85"] = t4

    tg = [(g, x) for g, x in ev if g["pk"] in close]
    t5 = {"games_with_close": len(tg), "seasons": sorted({g["s"] for g, x in tg})}
    dt = [g["d"] for g, x in tg]
    t5["resid_on_idxK"] = slope([x[1] for g, x in tg], [close[g["pk"]] for g, x in tg], dt)
    t5["resid_on_idxBB"] = slope([x[2] for g, x in tg], [close[g["pk"]] for g, x in tg], dt)
    t5["resid_on_idxR"] = slope([x[3] for g, x in tg], [close[g["pk"]] for g, x in tg], dt)
    for S in (2024, 2025):
        e = [(g, x) for g, x in tg if g["s"] == S]
        t5["resid_on_idxK_%d" % S] = slope([x[1] for g, x in e], [close[g["pk"]] for g, x in e], [g["d"] for g, x in e])
    c23 = terc([x[1] for g, x in zip(G, idx) if g["s"] == 2023 and x[0] >= MIN_UMP])
    for nm, f in (("NO_Over_close_plus_4.5", lambda r: r < 4.5), ("NO_Over_close_plus_6.5", lambda r: r < 6.5), ("NO_Under_close_minus_4.5", lambda r: r > -4.5)):
        cells = []
        for t in (0, 1, 2):
            s = [(g, x) for g, x in tg if tnum(x[1], c23) == t]
            c = cl([1.0 if f(close[g["pk"]]) else 0.0 for g, x in s], [g["d"] for g, x in s])
            cells.append([len(s), round(100 * c[0], 2), round(100 * c[1], 2)])
        d = cells[2][1] - cells[0][1]
        se = math.sqrt(cells[2][2] ** 2 + cells[0][2] ** 2)
        t5[nm] = {"low_mid_high_n_hit_se": cells, "high_minus_low_pp": round(d, 2), "se": round(se, 2), "z": round(d / se, 2)}
    out["T5_totals_vs_close"] = t5

    random.seed(96)
    obs = headline(G, idx, close)
    bys = defaultdict(list)
    for g in G:
        bys[g["s"]].append(g["pk"])
    sims = []
    for _ in range(REPS):
        a = {}
        for s, pks in bys.items():
            u = [real[p] for p in pks]
            random.shuffle(u)
            a.update(zip(pks, u))
        sims.append(headline(G, index(G, a), close))
    names = ["K_slope", "BB_slope", "total_resid_on_idxK_slope", "NO_Over_close_plus_6.5_high_minus_low_pp", "YES_3plus_high_minus_low_pp"]
    pl = {}
    for i, nm in enumerate(names):
        v = [s[i] for s in sims]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        more = sum(1 for x in v if (x >= obs[i] if obs[i] >= m else x <= obs[i]))
        pl[nm] = {"observed": round(obs[i], 4), "placebo_mean": round(m, 4), "placebo_sd": round(sd, 4), "z_vs_placebo": round((obs[i] - m) / sd, 2), "p_one_sided": round((more + 1) / (REPS + 1), 4)}
    out["placebo_shuffled_umpires_within_season"] = pl
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
