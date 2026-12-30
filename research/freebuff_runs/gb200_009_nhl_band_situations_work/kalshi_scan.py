#!/usr/bin/env python3
"""GB200-009 supporting scan: Kalshi NHL 85-95c pregame universe (Oct 21 - Dec 26 2026, no holdout rows).
Independent larger universe for the 85-95 sub-band. Cluster by game; 3 time folds; BH q=0.10.
"""
import itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_nhl_band_situations_work")

k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
df = k[k.sport == "NHL"].copy()
df["y"] = df.outcome_hit.astype(float) - df.ask.astype(float)
df["f_stat"] = df.stat_family.astype(str)
df["f_legtype"] = df.leg_type.astype(str)
df["f_side"] = df.side.astype(str)
df["f_band"] = pd.cut(df.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501],
                      labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
df["f_time"] = pd.cut(df.quote_minutes_before_start, [-1, 15, 30, 60, 180, 720, 1e9],
                      labels=["<15m", "15-30m", "30-60m", "1-3h", "3-12h", "12h+"]).astype(str)
df["f_width"] = pd.cut(df.ask - df.bid, [-0.001, 0.011, 0.021, 1.0],
                       labels=["1c", "2c", "3c+"]).astype(str)
df["f_month"] = df.date.str[:7].astype(str)
dates = sorted(df.date.unique())
c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
df["fold"] = np.where(df.date < c1, "F1", np.where(df.date < c2, "F2", "F3"))
DIMS = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]

def cstats(g):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, se=None, p2=None, games=0, wilson_lo=None)
    edge = float(g.y.mean())
    grp = g.groupby("game")["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = None; p2 = None
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = float(math.sqrt((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)))
        p2 = float(2 * stats.t.sf(abs(edge / se), df=m - 1)) if se > 0 else 0.0
    hit = float(g.outcome_hit.mean()); z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=int(g.outcome_hit.sum()), hit=round(hit, 4),
                price=round(float(g.ask.mean()), 4), edge=round(edge, 4),
                se=round(se, 4) if se is not None else None,
                p2=round(p2, 4) if p2 is not None else None, games=m, wilson_lo=round(wl, 4))

def finfo(g):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g.fold == f]
        out[f"n_{f}"] = int(len(gg))
        out[f"edge_{f}"] = round(float(gg.y.mean()), 4) if len(gg) else None
        if len(gg) >= 10:
            edges.append(out[f"edge_{f}"])
    sign = 1 if g.y.mean() > 0 else -1
    out["folds_valid"] = len(edges)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in edges))
    out["fold_min_edge"] = round(float(min(edges)), 4) if edges else None
    out["fold_max_edge"] = round(float(max(edges)), 4) if edges else None
    out["fold_stable"] = bool(len(edges) >= 2 and out["folds_same_sign"] == len(edges) and
                              min(abs(e) for e in edges) >= 0.005)
    return out

rows = []
def add(feat, vals, depth):
    m = np.ones(len(df), dtype=bool)
    for fn, v in zip(feat, vals):
        m &= (df[fn].astype(str).values == str(v))
    g = df[m]
    if len(g) < 30 or g.game.nunique() < 5:
        return
    name = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat, vals))
    st = cstats(g); fi = finfo(g)
    rows.append({"depth": depth, "rule": name, **st, **fi,
                 "direction": "keep" if st["edge"] > 0 else "avoid"})

for d in DIMS:
    for lv in sorted(map(str, df[d].unique())):
        if lv in ("nan", "unk"):
            continue
        add([d], [lv], "1way")
for d1, d2 in itertools.combinations(DIMS, 2):
    sub = df.groupby([d1, d2], observed=True).size()
    for (v1, v2), cnt in sub.items():
        if cnt < 30 or str(v1) in ("nan", "unk") or str(v2) in ("nan", "unk"):
            continue
        add([d1, d2], [v1, v2], "2way")

L = pd.DataFrame(rows)
def bh(p, q=0.10):
    p = np.asarray(p, float); n = len(p)
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k_ = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    out = np.zeros(n, bool); out[o[:k_]] = True
    return out

valid = L.p2.notna()
m = int(valid.sum())
L["bh_pass"] = False
L.loc[valid, "bh_pass"] = bh(L.loc[valid, "p2"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = L.p2 < bonf
L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                       (L.games >= 10) & (L.n >= 40))
L.to_csv(WORK / "kalshi85_95_scan_ledger.csv", index=False)
meta = {"source": "kalshi_legs_85_95.csv.gz (NHL only)", "rows": int(len(df)),
        "games": int(df.game.nunique()), "dates": [str(dates[0]), str(dates[-1])],
        "n_dates": int(len(dates)),
        "folds": {"cut1": str(c1), "cut2": str(c2)},
        "variants_tested": int(len(L)), "valid_p": m, "bh_pass": int(L.bh_pass.sum()),
        "bonf_pass": int(L.bonf_pass.sum()), "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": bonf, "baseline": cstats(df)}
(WORK / "kalshi85_95_meta.json").write_text(json.dumps(meta, indent=1))
pd.set_option("display.width", 300)
print(json.dumps(meta, indent=1))
cols = ["rule", "n", "hit", "price", "edge", "se", "p2", "games", "folds_same_sign", "folds_valid",
        "fold_min_edge", "fold_max_edge", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("\nBH-KEEP:"); print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(25).to_string(index=False) if (L.bh_pass & (L.edge > 0)).any() else "(none)")
print("\nBH-AVOID:"); print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(25).to_string(index=False) if (L.bh_pass & (L.edge < 0)).any() else "(none)")
print("\nTOP UNCORRECTED (p2 smallest, n>=40, games>=10):")
print(L[(L.n >= 40) & (L.games >= 10)].sort_values("p2").head(25)[cols].to_string(index=False))
print("\nALL 1-WAY:"); print(L[L.depth == "1way"].sort_values("edge")[cols].to_string(index=False))
