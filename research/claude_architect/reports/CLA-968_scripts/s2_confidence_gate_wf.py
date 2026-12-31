"""CLA-968 s2: walk-forward test of the 'track-record confidence' practice (thread 1tc3o7h, row 5)
on panels new to this chain (CLA-952 unified panel: tracker, period markets, MLB strikeout ladders, placed legs).

Rule under test (fixed before any outcome table was read in this run):
  cell      = class x price band (bands on mid: 80-85, 85-90, 90-93, 93-95, 95-97, 97+)
  evidence  = all legs of that cell on strictly earlier dates of the same panel (expanding)
  eligible  = at least 60 earlier legs on at least 5 earlier dates
  conf_row  = P(mean(y - mid) > 0) from a leg-level resample (what the thread did)  -> normal approx, iid legs
  conf_blk  = same from a date-block bootstrap (B = 300, ratio estimator)
  GOOD      = conf >= 0.88 ; BAD = conf <= 0.12 ; else NEUTRAL
Outputs: forward gap (hit - mid) by flag with date-clustered SE, Brier of mid vs record-adjusted probability,
category tables at 90c+, and a 16-leg selection comparison.  Standard library + numpy only. No database is opened.
"""
import json, math, collections, sys
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports/"
rng = np.random.default_rng(968)
MIN_N, MIN_D, B, SHRINK = 60, 5, 300, 200
BANDS = [(800, 850, "80-85"), (850, 900, "85-90"), (900, 930, "90-93"), (930, 950, "93-95"), (950, 970, "95-97"), (970, 1001, "97+")]

def band(m):
    k = int(round(m * 1000))
    for lo, hi, nm in BANDS:
        if lo <= k < hi: return nm
    return None

def phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def cs(rows, f):
    """mean of f with date-clustered SE"""
    n = len(rows)
    if n == 0: return dict(n=0)
    v = np.array([f(r) for r in rows]); mu = v.mean()
    by = collections.defaultdict(float)
    for r, x in zip(rows, v): by[r["d"]] += x - mu
    D = len(by)
    se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / n if D > 1 else float("nan")
    return dict(n=n, D=D, mu=mu, se=se, z=(mu / se if se and se == se and se > 0 else float("nan")))

def load():
    P = collections.defaultdict(list)
    for ln in open(R + "CLA-952_scripts/u_all.jsonl"):
        r = json.loads(ln)
        if r["d"] >= "2026-12-27": continue          # holdout guard (none expected)
        r["bd"] = band(r["m"])
        if r["bd"] is None: continue
        r["cell"] = r["cls"] + "|" + r["bd"]
        P[r["src"]].append(r)
    return P

def run_panel(src, rows, out):
    dates = sorted({r["d"] for r in rows})
    bydate = collections.defaultdict(list)
    for r in rows: bydate[r["d"]].append(r)
    # per cell: list of (date_idx, sum_resid, n, sum_sq)
    hist = collections.defaultdict(list)
    tested = []
    for i, d in enumerate(dates):
        todays = bydate[d]
        cells_today = {r["cell"] for r in todays}
        flag = {}
        for c in sorted(cells_today):   # sorted: keeps the bootstrap stream reproducible across runs
            h = hist.get(c, [])
            N = sum(x[2] for x in h); D = len(h)
            if N < MIN_N or D < MIN_D:
                flag[c] = dict(fr="INSUFF", fb="INSUFF", N=N, D=D, pre=None, adj=0.0, cr=None, cb=None); continue
            S = np.array([x[1] for x in h]); n = np.array([x[2] for x in h]); Q = sum(x[3] for x in h)
            mu = S.sum() / N
            var = max(Q / N - mu * mu, 1e-12)
            conf_row = phi(mu / math.sqrt(var / N))
            idx = rng.integers(0, D, size=(B, D))
            bs = S[idx].sum(axis=1) / n[idx].sum(axis=1)
            conf_blk = float((bs > 0).mean() + 0.5 * (bs == 0).mean())
            f = lambda c_: "GOOD" if c_ >= 0.88 else ("BAD" if c_ <= 0.12 else "NEUT")
            flag[c] = dict(fr=f(conf_row), fb=f(conf_blk), N=N, D=D, pre=mu, adj=S.sum() / (N + SHRINK), cr=conf_row, cb=conf_blk)
        for r in todays:
            fl = flag[r["cell"]]
            t = dict(r); t.update(i=i, fr=fl["fr"], fb=fl["fb"], pre=fl["pre"], adj=fl["adj"], Ntr=fl["N"], Dtr=fl["D"], cr=fl["cr"], cb=fl["cb"])
            tested.append(t)
        # update history after emitting
        agg = collections.defaultdict(lambda: [0.0, 0, 0.0])
        for r in todays:
            e = r["y"] - r["m"]; a = agg[r["cell"]]; a[0] += e; a[1] += 1; a[2] += e * e
        for c, a in agg.items(): hist[c].append((i, a[0], a[1], a[2]))
    out[src] = tested
    return tested

def table(tested, key, sel=lambda r: True, label=""):
    res = []
    for fl in ["GOOD", "NEUT", "BAD", "INSUFF"]:
        g = [r for r in tested if r[key] == fl and sel(r)]
        if not g: continue
        c = cs(g, lambda r: r["y"] - r["m"])
        pre = [r["pre"] for r in g if r["pre"] is not None]
        bm = float(np.mean([(r["y"] - r["m"]) ** 2 for r in g]))
        ba = float(np.mean([(r["y"] - min(0.995, max(0.5, r["m"] + (r["adj"] if fl in ("GOOD", "BAD") else 0.0)))) ** 2 for r in g]))
        res.append(dict(label=label, key=key, flag=fl, n=c["n"], dates=c["D"], cells=len({r["cell"] for r in g}),
                        hit=round(float(np.mean([r["y"] for r in g])), 4), mid=round(float(np.mean([r["m"] for r in g])), 4),
                        pre_gap_pp=(round(100 * float(np.mean(pre)), 2) if pre else None),
                        fwd_gap_pp=round(100 * c["mu"], 2), se_pp=round(100 * c["se"], 2), z=round(c["z"], 2),
                        brier_mid=round(bm, 5), brier_adj=round(ba, 5), d_brier_e4=round(1e4 * (ba - bm), 2)))
    return res

def topn_hits(rows, N):
    """expected hits of the top N by mid, ties shared"""
    s = sorted(rows, key=lambda r: -r["m"])
    if len(s) < N: return None
    v = s[N - 1]["m"]
    ab = [r for r in s if r["m"] > v]; ti = [r for r in s if r["m"] == v]
    return sum(r["y"] for r in ab) + (N - len(ab)) * (sum(r["y"] for r in ti) / len(ti)), \
           (sum(r["m"] for r in ab) + (N - len(ab)) * v)

def main():
    P = load(); out = {}; report = {}
    for src in ["trk", "per", "mlb", "plc"]:
        t = run_panel(src, P[src], out)
        rep = {}
        rep["n_all"] = len(t); rep["dates"] = len({r["d"] for r in t})
        rep["all_bands_blk"] = table(t, "fb", label="mid80+")
        rep["all_bands_row"] = table(t, "fr", label="mid80+")
        s90 = lambda r: int(round(r["m"] * 1000)) >= 900
        rep["m90_blk"] = table(t, "fb", s90, "mid90+")
        rep["m90_row"] = table(t, "fr", s90, "mid90+")
        cats = sorted({r["cat"] for r in t})
        rep["m90_by_cat_blk"] = {c: table(t, "fb", lambda r, c=c: s90(r) and r["cat"] == c, "mid90+ " + c) for c in cats}
        rep["m90_by_cat_base"] = {}
        for c in cats:
            g = [r for r in t if s90(r) and r["cat"] == c]
            if g:
                k = cs(g, lambda r: r["y"] - r["m"])
                rep["m90_by_cat_base"][c] = dict(n=k["n"], dates=k["D"], hit=round(float(np.mean([r["y"] for r in g])), 4),
                    mid=round(float(np.mean([r["m"] for r in g])), 4), gap_pp=round(100 * k["mu"], 2), se_pp=round(100 * k["se"], 2),
                    brier_mid=round(float(np.mean([(r["y"] - r["m"]) ** 2 for r in g])), 5))
        # split-half fold stability of GOOD / BAD forward gaps (first vs second half of test dates)
        el = [r for r in t if r["fb"] in ("GOOD", "BAD")]
        if el:
            mid_i = sorted({r["i"] for r in el})[len({r["i"] for r in el}) // 2]
            rep["halves_blk"] = dict(first=table([r for r in t if r["i"] < mid_i], "fb", label="first half"),
                                     second=table([r for r in t if r["i"] >= mid_i], "fb", label="second half"))
        # count of flagged cell-dates under each resampling scheme
        cd = collections.Counter();
        for r in t: cd[("row", r["fr"])] += 1; cd[("blk", r["fb"])] += 1
        rep["flag_leg_counts"] = {k[0] + "_" + k[1]: v for k, v in cd.items()}
        # 16-leg selection per date among mid 90+: all vs not-BAD vs GOOD-only (block flags)
        sel = dict(all=[], notbad=[], good=[])
        bydate = collections.defaultdict(list)
        for r in t:
            if s90(r) and r["fb"] != "INSUFF": bydate[r["d"]].append(r)
        for d, g in sorted(bydate.items()):
            a = topn_hits(g, 16); nb = topn_hits([r for r in g if r["fb"] != "BAD"], 16); gd = topn_hits([r for r in g if r["fb"] == "GOOD"], 16)
            if a and nb:
                sel["all"].append(a); sel["notbad"].append(nb)
                if gd: sel["good"].append((d, gd, a))
        if sel["all"]:
            A = np.array(sel["all"]); NB = np.array(sel["notbad"])
            dlt = NB[:, 0] - A[:, 0]
            rep["top16"] = dict(dates=len(A), hits_all=round(float(A[:, 0].mean()), 3), exp_all=round(float(A[:, 1].mean()), 3),
                                hits_notbad=round(float(NB[:, 0].mean()), 3), exp_notbad=round(float(NB[:, 1].mean()), 3),
                                diff=round(float(dlt.mean()), 3), diff_se=round(float(dlt.std(ddof=1) / math.sqrt(len(dlt))), 3) if len(dlt) > 1 else None)
            if sel["good"]:
                G = np.array([x[1] for x in sel["good"]]); AG = np.array([x[2] for x in sel["good"]]); dg = G[:, 0] - AG[:, 0]
                rep["top16"].update(dates_good=len(G), hits_good=round(float(G[:, 0].mean()), 3), exp_good=round(float(G[:, 1].mean()), 3),
                                    hits_all_same_dates=round(float(AG[:, 0].mean()), 3),
                                    diff_good=round(float(dg.mean()), 3), diff_good_se=round(float(dg.std(ddof=1) / math.sqrt(len(dg))), 3) if len(dg) > 1 else None)
        report[src] = rep
    json.dump(report, open(R + "CLA-968_scripts/o2_confidence_gate.json", "w"), indent=1)
    with open(R + "CLA-968_scripts/wf968_flags.jsonl", "w") as fh:
        for src, t in out.items():
            for r in t:
                fh.write(json.dumps({k: r[k] for k in ("src", "d", "g", "cls", "cat", "m", "a", "y", "cell", "i", "fr", "fb", "Ntr", "Dtr", "cr", "cb")} |
                                    {"pre": (None if r["pre"] is None else round(r["pre"], 5)), "adj": round(r["adj"], 5)}) + "\n")
    # compact print
    for src, rep in report.items():
        print("=====", src, "legs", rep["n_all"], "dates", rep["dates"], rep["flag_leg_counts"])
        for k in ["all_bands_blk", "all_bands_row", "m90_blk", "m90_row"]:
            for row in rep[k]: print(" ", k, {x: row[x] for x in ("flag", "n", "dates", "cells", "hit", "mid", "pre_gap_pp", "fwd_gap_pp", "se_pp", "z", "d_brier_e4")})
        print("  base90 by cat", rep["m90_by_cat_base"])
        for c, tb in rep["m90_by_cat_blk"].items():
            for row in tb:
                if row["flag"] in ("GOOD", "BAD"): print("  cat", c, {x: row[x] for x in ("flag", "n", "dates", "hit", "mid", "pre_gap_pp", "fwd_gap_pp", "se_pp", "z", "d_brier_e4")})
        if "halves_blk" in rep:
            for h in ("first", "second"):
                for row in rep["halves_blk"][h]:
                    if row["flag"] in ("GOOD", "BAD"): print("  half", h, {x: row[x] for x in ("flag", "n", "dates", "fwd_gap_pp", "se_pp", "z")})
        print("  top16", rep.get("top16"))

main()
