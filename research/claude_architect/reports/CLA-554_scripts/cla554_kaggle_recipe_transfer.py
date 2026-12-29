#!/usr/bin/env python3
"""CLA-554: cross-sport transfer of the sources listed under "Not done" in
research/discovery/2026-12-26_discovery.md (Kaggle winners, r/sportsbook, r/NBAanalytics).

Research only. Reads saved JSONL extracts from sibling CLA-xxx_scripts folders. Opens no database,
calls no API, writes only into this folder. Every game or leg dated 2026-12-27 or later is dropped
on load (sealed holdout).

Tests
  T1  Kaggle 19th-place recipe: map line-relative distance to probability with an empirical
      (non-parametric, monotone) residual CDF instead of a Normal(sigma) map.  All 6 sports, totals
      and (where a spread exists) margins.  Arms, all walk-forward by date:
        N    Normal(0, sigma_prev)
        Nmu  Normal(mu_prev, sigma_prev)
        E    empirical CDF of earlier residuals, (count + 0.5) / (n + 1)
        ES   E on the symmetrised sample {r, -r}  (Kaggle 4th-place "symmetric matchup augmentation")
        B    0.65 E + 0.35 N                        (Kaggle 4th-place blend weights)
  T1k r/sportsbook "teasers" thread: key-number mass.  NFL / NCAAF favourite-margin strikes at X.5;
      compare Normal and empirical errors on strikes just above a key number vs elsewhere.
  T2  Kaggle 1st-place recipe: isotonic fit on out-of-fold predictions, clip [0.001, 0.999], applied
      to the Kalshi ask of placed legs (CLA-295 panel), per sport and pooled, walk-forward by date.
"""
import json, math, bisect, sys, os
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-554_scripts"
SEAL = "2026-12-27"


def rows(p):
    with open(p) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    yield json.loads(ln)
                except json.JSONDecodeError:
                    continue


def Phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ------------------------------------------------------------------ game tables
def load_games():
    G = defaultdict(list)  # sport -> list of dict(d, kind, r, line)
    for g in rows(R + "/CLA-550_scripts/a3_games_unified.jsonl"):
        if g["d"] >= SEAL:
            continue
        if g.get("L") is not None and g.get("T") is not None:
            G[(g["sp"], "total")].append({"d": g["d"], "r": g["T"] - g["L"]})
        if g["sp"] == "nfl" and g.get("S") not in (None, 0) and g.get("M") is not None:
            s = 1 if g["S"] > 0 else -1          # nflverse: positive spread_line = home favoured
            G[("nfl", "margin")].append({"d": g["d"], "fm": g["M"] * s, "fs": abs(g["S"])})
    # NHL: no closing total on disk -> residual against expanding mean of earlier totals (proxy)
    nhl = sorted([g for g in rows(R + "/CLA-550_scripts/a3_games_unified.jsonl")
                  if g["sp"] == "nhl" and g["d"] < SEAL and g.get("T") is not None], key=lambda x: x["d"])
    s = n = 0
    for g in nhl:
        if n >= 200:
            G[("nhl", "total_proxy")].append({"d": g["d"], "r": g["T"] - s / n})
        s += g["T"]; n += 1
    for g in rows(R + "/CLA-085_scripts/nba_feat.jsonl"):
        if g["d"] < SEAL and g.get("fs") not in (None, 0) and g.get("fm") is not None:
            G[("nba", "margin")].append({"d": g["d"], "fm": g["fm"], "fs": g["fs"]})
    for g in rows(R + "/CLA-044_scripts/analysis_2027.jsonl"):
        if g.get("lined") and g["day"] < SEAL and g.get("sp_fav") not in (None, 0) and g.get("fav_margin") is not None:
            G[("ncaab", "margin")].append({"d": g["day"], "fm": g["fav_margin"], "fs": abs(g["sp_fav"])})
    for g in rows(R + "/CLA-062_scripts/gx.jsonl"):
        if g["d"] < SEAL and g.get("s") not in (None, 0) and g.get("hm") is not None:
            if g["s"] < 0:
                fm, fs = g["hm"], -g["s"]
            else:
                fm, fs = -g["hm"], g["s"]
            G[("ncaaf", "margin")].append({"d": g["d"], "fm": fm, "fs": fs})
    for k in G:
        for x in G[k]:
            if "fm" in x:
                x["r"] = x["fm"] - x["fs"]
        G[k].sort(key=lambda x: x["d"])
    return G


KS = [1.0, 1.25, 1.5, 1.75, 2.0, 2.5]
ARMS = ["N", "Nmu", "E", "ES", "B"]
BURN = {"nba": 80, "ncaaf": 80}


def ecdf_lt(sorted_vals, x):
    """P(R < x) with half-count smoothing."""
    n = len(sorted_vals)
    c = bisect.bisect_left(sorted_vals, x)
    return (c + 0.5) / (n + 1.0)


def t1_events(sport, kind, games):
    """Walk-forward events.  Two sides per k:
         up  : residual <  +k*sigma   (NO Over a high total / NO on a big favourite alt spread)
         dn  : residual >  -k*sigma   (YES Over a low total floor / YES underdog +big)"""
    burn = BURN.get(sport, 200)
    prev = []          # sorted residuals of strictly earlier dates
    sym = []           # sorted symmetrised residuals
    s1 = s2 = 0.0
    out = []
    i = 0
    while i < len(games):
        d = games[i]["d"]
        j = i
        while j < len(games) and games[j]["d"] == d:
            j += 1
        n = len(prev)
        if n >= burn:
            mu = s1 / n
            sd = math.sqrt(max(s2 / n - mu * mu, 1e-9))
            for g in games[i:j]:
                r = g["r"]
                for k in KS:
                    c = k * sd
                    for side in ("up", "dn"):
                        if side == "up":
                            y = 1 if r < c else 0
                            pN = Phi(c / sd)
                            pNmu = Phi((c - mu) / sd)
                            pE = ecdf_lt(prev, c)
                            pES = (bisect.bisect_left(sym, c) + 0.5) / (2 * n + 1.0)
                        else:
                            y = 1 if r > -c else 0
                            pN = 1 - Phi(-c / sd)
                            pNmu = 1 - Phi((-c - mu) / sd)
                            # P(R > -c) = 1 - P(R <= -c); use the smoothed count of R <= -c
                            pE = 1 - (bisect.bisect_right(prev, -c) + 0.5) / (n + 1.0)
                            pES = 1 - (bisect.bisect_right(sym, -c) + 0.5) / (2 * n + 1.0)
                        pB =0.65 * pE + 0.35 * pN
                        out.append({"sp": sport, "kind": kind, "d": d, "k": k, "side": side, "y": y,
                                    "N": pN, "Nmu": pNmu, "E": pE, "ES": pES, "B": pB})
        for g in games[i:j]:
            r = g["r"]
            bisect.insort(prev, r)
            bisect.insort(sym, r)
            bisect.insort(sym, -r)
            s1 += r; s2 += r * r
        i = j
    return out


def clustered(diffs_by_cluster):
    """mean of per-row diffs and cluster-robust SE; input: dict cluster -> list of diffs."""
    allv = [v for L in diffs_by_cluster.values() for v in L]
    n = len(allv)
    if n == 0:
        return None, None, 0
    m = sum(allv) / n
    var = sum((sum(v - m for v in L)) ** 2 for L in diffs_by_cluster.values()) / (n * n)
    return m, math.sqrt(var), n


def score_t1(ev, lo=0.85, hi=0.995, ref="N"):
    """Restrict to events the reference arm prices in [lo, hi] (our leg zone)."""
    sel = [e for e in ev if lo <= e[ref] <= hi]
    res = {"n": len(sel), "D": len({e["d"] for e in sel})}
    if not sel:
        return res
    res["hit"] = sum(e["y"] for e in sel) / len(sel)
    for a in ARMS:
        res["p_" + a] = sum(e[a] for e in sel) / len(sel)
        res["brier_" + a] = sum((e["y"] - e[a]) ** 2 for e in sel) / len(sel)
    for a in ARMS:
        if a == ref:
            continue
        cl = defaultdict(list)
        for e in sel:
            cl[e["d"]].append((e["y"] - e[a]) ** 2 - (e["y"] - e[ref]) ** 2)
        m, se, _ = clustered(cl)
        res["dB_" + a] = m
        res["z_" + a] = (m / se) if se else None
    return res


# ------------------------------------------------------------------ T1k key numbers
KEY = {"nfl": {3, 7, 10, 14, 17, 21}, "ncaaf": {3, 7, 10, 14, 17, 21}}


def t1k(sport, games):
    burn = 200 if sport == "nfl" else 80
    prev = []
    prevpairs = []
    s1 = s2 = 0.0
    out = []
    i = 0
    while i < len(games):
        d = games[i]["d"]
        j = i
        while j < len(games) and games[j]["d"] == d:
            j += 1
        n = len(prev)
        if n >= burn:
            mu = s1 / n
            sd = math.sqrt(max(s2 / n - mu * mu, 1e-9))
            for g in games[i:j]:
                # spread-conditioned empirical margin distribution (key-number aware): earlier games with |fs - g.fs| <= 1
                nb = [m for (f_, m) in prevpairs if abs(f_ - g["fs"]) <= 1.0]
                nb.sort()
                for X in range(0, 36):
                    strike = X + 0.5                     # event: favourite margin < strike (NO on "fav wins by over X.5")
                    c = strike - g["fs"]                 # residual threshold
                    pN = Phi(c / sd)
                    if not (0.80 <= pN <= 0.995):
                        continue
                    pE = ecdf_lt(prev, c)                # residuals are of mixed half-point lines; see report
                    y = 1 if g["fm"] < strike else 0
                    pEb = ((bisect.bisect_left(nb, strike) + 0.5) / (len(nb) + 1.0)) if len(nb) >= 60 else pN
                    out.append({"sp": sport, "d": d, "X": X, "key": X in KEY[sport], "y": y, "N": pN, "E": pE,
                                "Eb": pEb, "Bb": 0.5 * pEb + 0.5 * pN, "nb": len(nb)})
        for g in games[i:j]:
            prevpairs.append((g["fs"], g["fm"]))
            bisect.insort(prev, g["r"])
            s1 += g["r"]; s2 += g["r"] ** 2
        i = j
    return out


def score_k(ev):
    res = {}
    for flag in (True, False):
        sel = [e for e in ev if e["key"] == flag]
        if not sel:
            continue
        n = len(sel)
        extra = {}
        for arm in ("Eb", "Bb"):
            c2 = defaultdict(list)
            for e in sel:
                c2[e["d"]].append((e["y"] - e[arm]) ** 2 - (e["y"] - e["N"]) ** 2)
            m2, se2, _ = clustered(c2)
            extra["dB_%s_minus_N" % arm] = m2
            extra["z_" + arm] = (m2 / se2) if se2 else None
            extra["p" + arm] = sum(e[arm] for e in sel) / n
        cl = defaultdict(list)
        for e in sel:
            cl[e["d"]].append((e["y"] - e["E"]) ** 2 - (e["y"] - e["N"]) ** 2)
        m, se, _ = clustered(cl)
        gapN = defaultdict(list)
        for e in sel:
            gapN[e["d"]].append(e["y"] - e["N"])
        mg, seg, _ = clustered(gapN)
        res["key" if flag else "nonkey"] = {"n": n, "hit": sum(e["y"] for e in sel) / n,
                                             "pN": sum(e["N"] for e in sel) / n, "pE": sum(e["E"] for e in sel) / n,
                                             "gapN_pp": 100 * mg, "gapN_se_pp": 100 * seg,
                                             "dB_E_minus_N": m, "z": (m / se) if se else None, **extra}
    return res


# ------------------------------------------------------------------ T2 isotonic on asks
def pav(xs, ys):
    """Pool-adjacent-violators.  xs sorted ascending.  Returns block (x_hi, value) steps."""
    blocks = []  # [sum_y, n, x_lo, x_hi]
    for x, y in zip(xs, ys):
        blocks.append([y, 1, x, x])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop()
            blocks[-1][0] += b[0]; blocks[-1][1] += b[1]; blocks[-1][3] = b[3]
    return [(b[2], b[3], b[0] / b[1]) for b in blocks]


def iso_pred(steps, x):
    if not steps:
        return None
    for lo, hi, v in steps:
        if x <= hi:
            return v
    return steps[-1][2]


def t2():
    legs = [l for l in rows(R + "/CLA-295_scripts/wf_plc.jsonl")
            if l.get("kind") == "leg" and l["d"] < SEAL and l.get("a") is not None and l.get("y") is not None]
    legs.sort(key=lambda l: l["d"])
    dates = sorted({l["d"] for l in legs})
    out = []
    for scope in ("pooled", "own"):
        hist = defaultdict(list)  # key -> list of (a, y)
        for d in dates:
            today = [l for l in legs if l["d"] == d]
            fits = {}
            for l in today:
                key = "all" if scope == "pooled" else l["sp"]
                if key not in fits:
                    h = sorted(hist[key])
                    fits[key] = pav([a for a, _ in h], [y for _, y in h]) if len(h) >= 300 else None
                st = fits[key]
                if st is None or l["a"] < 0.80:
                    continue
                pi = iso_pred(st, l["a"])
                pi = min(max(pi, 0.001), 0.999)
                # Kaggle 1st place used isotonic outright; also score a half-shrunk version
                out.append({"scope": scope, "sp": l["sp"], "cls": l["cls"], "gk": l["gk"], "d": d, "a": l["a"],
                            "y": l["y"], "iso": pi, "iso_half": 0.5 * pi + 0.5 * l["a"], "p_sp": l.get("p_sp")})
            for l in today:
                hist["all"].append((l["a"], l["y"]))
                hist[l["sp"]].append((l["a"], l["y"]))
    return out


def score_t2(ev, arm):
    cl = defaultdict(list)
    for e in ev:
        if e.get(arm) is None:
            continue
        cl[e["gk"]].append((e["y"] - e[arm]) ** 2 - (e["y"] - e["a"]) ** 2)
    m, se, n = clustered(cl)
    return {"n": n, "G": len(cl), "dB": m, "z": (m / se) if se else None}


def main():
    G = load_games()
    summary = {"t1": [], "t1_halves": [], "t1k": {}, "t2": []}
    allev = []
    for (sp, kind), games in sorted(G.items()):
        ev = t1_events(sp, kind, games)
        allev += ev
        for side in ("up", "dn"):
            e2 = [e for e in ev if e["side"] == side]
            r = score_t1(e2)
            r.update({"sp": sp, "kind": kind, "side": side, "games": len(games)})
            summary["t1"].append(r)
            ds = sorted({e["d"] for e in e2})
            if ds:
                mid = ds[len(ds) // 2]
                for h, sub in (("h1", [e for e in e2 if e["d"] < mid]), ("h2", [e for e in e2 if e["d"] >= mid])):
                    rr = score_t1(sub)
                    rr.update({"sp": sp, "kind": kind, "side": side, "half": h})
                    summary["t1_halves"].append(rr)
    with open(OUT + "/t1_events_sample.jsonl", "w") as f:
        for e in allev[::25]:
            f.write(json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in e.items()}) + "\n")
    for sp in ("nfl", "ncaaf"):
        ev = t1k(sp, G[(sp, "margin")])
        summary["t1k"][sp] = score_k(ev)
        # NFL only: restrict to 2018+ (modern extra-point era already in sample since 2015) as a stability cut
        if sp == "nfl":
            summary["t1k"]["nfl_2018plus"] = score_k([e for e in ev if e["d"] >= "2018-01-01"])
            summary["t1k"]["nfl_pre2018"] = score_k([e for e in ev if e["d"] < "2018-01-01"])
            summary["t1k"]["nfl_2026"] = score_k([e for e in ev if e["d"] >= "2026-08-01"])
            with open(OUT + "/t1k_nfl_events.jsonl", "w") as f:
                for e in ev:
                    f.write(json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in e.items()}) + "\n")
    ev2 = t2()
    with open(OUT + "/t2_iso_legs.jsonl", "w") as f:
        for e in ev2:
            f.write(json.dumps(e) + "\n")
    for scope in ("pooled", "own"):
        e_s = [e for e in ev2 if e["scope"] == scope]
        for grp in ["ALL", "ALL_ex_ncaab"] + sorted({e["sp"] for e in e_s}):
            if grp == "ALL":
                sub = e_s
            elif grp == "ALL_ex_ncaab":
                sub = [e for e in e_s if e["sp"] != "ncaab"]
            else:
                sub = [e for e in e_s if e["sp"] == grp]
            for band, lo, hi in (("80-100", 0.80, 1.01), ("90-100", 0.90, 1.01)):
                bs = [e for e in sub if lo <= e["a"] < hi]
                if not bs:
                    continue
                row = {"scope": scope, "grp": grp, "band": band, "n": len(bs),
                       "hit": sum(e["y"] for e in bs) / len(bs), "ask": sum(e["a"] for e in bs) / len(bs),
                       "iso": sum(e["iso"] for e in bs) / len(bs)}
                for arm in ("iso", "iso_half", "p_sp"):
                    row[arm + "_dB"] = score_t2(bs, arm)
                summary["t2"].append(row)
    with open(OUT + "/results.json", "w") as f:
        json.dump(summary, f, indent=1, default=lambda x: round(x, 6))
    print(json.dumps({"games": {f"{k[0]}|{k[1]}": len(v) for k, v in G.items()}, "t1_events": len(allev), "t2_legs": len(ev2)}))


if __name__ == "__main__":
    main()
