#!/usr/bin/env python3
"""GB200-009 supporting role/minutes probe: NHL real ticket legs Dec 1-27 2026 (preholdout).

real_distinct_legs.parquet has all role/minutes fields null for NHL, so this uses
real_legs_preholdout.jsonl (NHL, ask 80-95, deduped by ticker, hit non-void) for the
role/minutes dimension. Overlaps discovery dates; NOT independent, NOT holdout. Discovery-only.
"""
import json, math, itertools
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_nhl_band_situations_work")

rows_j = []
with open(BASE / "inputs/real_legs_preholdout.jsonl") as f:
    for line in f:
        r = json.loads(line)
        if r.get("sport") == "nhl":
            rows_j.append(r)
r = pd.DataFrame(rows_j)
df = r[(r.ask >= 0.80) & (r.ask < 0.95)].sort_values("placed").drop_duplicates("ticker").copy()
df["hit"] = df.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
df = df[df.hit.notna()].copy()
df["y"] = df.hit - df.ask
# game cluster: event_id where present, else game code parsed from ticker (KXNHLPTS-26DEC26VGKSJ-...)
df["game_id"] = df.event_id.astype(str)
missing = df.event_id.isna()
df.loc[missing, "game_id"] = "T:" + df.loc[missing, "ticker"].str.split("-").str[1]

df["f_market"] = df.market.astype(str)
df["f_side"] = df.side.astype(str)
df["f_band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                      labels=["80-85", "85-90", "90-95"]).astype(str)
df["f_l5_min"] = pd.cut(df.l5_min, [0, 15, 17, 20, 100], right=False,
                        labels=["<15", "15-17", "17-20", "20+"]).astype(str)
df.loc[df.l5_min.isna(), "f_l5_min"] = "unk"
df["f_l10_rate"] = pd.cut(df.l10_side_rate, [0, 0.7, 0.9, 0.99, 1.001], right=False,
                          labels=["<0.7", "0.7-0.9", "0.9-0.99", "1.0"]).astype(str)
df.loc[df.l10_side_rate.isna(), "f_l10_rate"] = "unk"
df["f_l10_mean"] = pd.cut(df.l10_mean, [0, 0.5, 1.0, 2.01], right=False,
                          labels=["<0.5", "0.5-1.0", "1.0+"]).astype(str)
df.loc[df.l10_mean.isna(), "f_l10_mean"] = "unk"
df["f_l10_ppp"] = pd.cut(df.l10_ppp, [0, 1, 2, 4, 100], right=False,
                         labels=["<1", "1-2", "2-4", "4+"]).astype(str)
df.loc[df.l10_ppp.isna(), "f_l10_ppp"] = "unk"
df["f_n_prior"] = pd.cut(df.n_prior, [0, 20, 30, 100], right=False,
                         labels=["<20", "20-30", "30+"]).astype(str)
df.loc[df.n_prior.isna(), "f_n_prior"] = "unk"
df["f_in_game"] = df.placed_in_game.map({True: "in_game", False: "pregame"}).fillna("unk")

dates = sorted(df.date.unique())
c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
df["fold"] = np.where(df.date < c1, "F1", np.where(df.date < c2, "F2", "F3"))
DIMS = ["f_market", "f_side", "f_band", "f_l5_min", "f_l10_rate", "f_l10_mean", "f_l10_ppp",
        "f_n_prior", "f_in_game"]

def cstats(g):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, se=None, p2=None, games=0, wilson_lo=None)
    edge = float(g.y.mean())
    grp = g.groupby("game_id")["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = None; p2 = None
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = float(math.sqrt((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)))
        p2 = float(2 * stats.t.sf(abs(edge / se), df=m - 1)) if se > 0 else 0.0
    hit = float(g.hit.mean()); z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=int(g.hit.sum()), hit=round(hit, 4),
                price=round(float(g.ask.mean()), 4), edge=round(edge, 4),
                se=round(se, 4) if se is not None else None,
                p2=round(p2, 4) if p2 is not None else None, games=m, wilson_lo=round(wl, 4))

def finfo(g):
    out = {}
    edges = []
    for f_ in ["F1", "F2", "F3"]:
        gg = g[g.fold == f_]
        out[f"n_{f_}"] = int(len(gg))
        out[f"edge_{f_}"] = round(float(gg.y.mean()), 4) if len(gg) else None
        if len(gg) >= 8:
            edges.append(out[f"edge_{f_}"])
    sign = 1 if g.y.mean() > 0 else -1
    out["folds_valid"] = len(edges)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in edges))
    out["fold_stable"] = bool(len(edges) >= 2 and out["folds_same_sign"] == len(edges) and
                              min(abs(e) for e in edges) >= 0.005)
    return out

rows = []
def add(feat, vals, depth):
    m = np.ones(len(df), dtype=bool)
    for fn, v in zip(feat, vals):
        m &= (df[fn].astype(str).values == str(v))
    g = df[m]
    if len(g) < 25 or g.game_id.nunique() < 5:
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
        if cnt < 25 or str(v1) in ("nan", "unk") or str(v2) in ("nan", "unk"):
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
L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                       (L.games >= 8) & (L.n >= 40))
L.to_csv(WORK / "role_scan_ledger.csv", index=False)

out = {"source": "real_legs_preholdout.jsonl (NHL 80-95, dedup ticker, hit non-void, Dec 1-27 2026)",
       "rows": int(len(df)), "games": int(df.game_id.nunique()), "dates": int(df.date.nunique()),
       "date_range": [str(df.date.min()), str(df.date.max())],
       "folds": {"cut1": str(c1), "cut2": str(c2)},
       "variants_tested": int(len(L)), "valid_p": m, "bh_pass": int(L.bh_pass.sum()),
       "bonf_pass": int(L.bonf_pass.sum()), "bonf_alpha": bonf, "baseline": cstats(df),
       "note": "overlaps discovery dates (Dec 2-27); NOT independent and NOT holdout"}
(WORK / "role_scan_meta.json").write_text(json.dumps(out, indent=1, default=str))
pd.set_option("display.width", 300)
print(json.dumps(out, indent=1, default=str))
cols = ["rule", "n", "hit", "price", "edge", "se", "p2", "games", "folds_same_sign", "folds_valid",
        "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("\nBH-KEEP:"); print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(20).to_string(index=False) if (L.bh_pass & (L.edge > 0)).any() else "(none)")
print("\nBH-AVOID:"); print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(20).to_string(index=False) if (L.bh_pass & (L.edge < 0)).any() else "(none)")
print("\nTOP UNCORRECTED:"); print(L[(L.n >= 40) & (L.games >= 8)].sort_values("p2").head(25)[cols].to_string(index=False))
print("\nALL 1-WAY:"); print(L[L.depth == "1way"].sort_values("edge")[cols].to_string(index=False))
