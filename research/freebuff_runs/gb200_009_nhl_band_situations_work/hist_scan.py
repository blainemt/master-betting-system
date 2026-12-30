#!/usr/bin/env python3
"""GB200-009 supporting historical check: fs_parlay_legs.parquet NHL 80-95% real-vig rows.

All NHL rows here have price_source=book_contract and fair < ask (real vig, NOT zero-vig
translated_main_fair and NOT Kalshi asks). Kept separate from Kalshi results.
Sample is small (427 rows, mostly 2023-24). Discovery-only; scan logged for multiple testing.
"""
import itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_nhl_band_situations_work")

f = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet")
df = f[(f.sport == "NHL") & (f.ask >= 0.80) & (f.ask < 0.95)].copy()
# guardrail: exclude zero-vig translated_main_fair rows; keep only real-vig (fair < ask)
df = df[df.fair < df.ask].copy()
df["y"] = df.hit.astype(float) - df.ask.astype(float)   # vs ask (headline)
df["y_fair"] = df.hit.astype(float) - df.fair.astype(float)
df["f_market"] = df.market.astype(str)
df["f_side"] = df.side.astype(str)
df["f_band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                      labels=["80-85", "85-90", "90-95"]).astype(str)
df["f_toi"] = pd.cut(df.f_toi, [0, 16, 18, 20, 100], right=False,
                     labels=["<16", "16-18", "18-20", "20+"]).astype(str)
df["f_pp_toi"] = pd.cut(df.f_pp_toi, [0, 1.5, 2.5, 100], right=False,
                        labels=["<1.5", "1.5-2.5", "2.5+"]).astype(str)
df["f_pp_share"] = pd.cut(df.f_pp_share, [0, 0.35, 0.50, 1.01], right=False,
                          labels=["<0.35", "0.35-0.50", "0.50+"]).astype(str)
df["f_shifts"] = pd.cut(df.f_shifts, [0, 19, 23, 100], right=False,
                        labels=["<19", "19-23", "23+"]).astype(str)
df["f_rest"] = df.f_rest.map(lambda v: "b2b" if v <= 1 else ("2d" if v == 2 else "3d+")).astype(str)
df["f_b2b"] = df.f_b2b.map({0: "no", 1: "yes"}).fillna(df.f_b2b.astype(str))
df["f_opp_b2b"] = df.f_opp_b2b.map({0: "no", 1: "yes"}).fillna(df.f_opp_b2b.astype(str))
df["f_backup"] = df.f_backup.map({0: "no", 1: "yes"}).fillna(df.f_backup.astype(str))
df["f_toi_trend"] = pd.cut(df.f_toi_trend, [-100, -0.5, 0.0, 100], right=False,
                           labels=["<-0.5", "-0.5..0", "0+"]).astype(str)
df["f_rate_prior"] = pd.cut(df.f_rate_prior, [-1, 2.0, 100], right=False,
                            labels=["<2", "2+"]).astype(str)
df["f_close_ml"] = pd.cut(df.f_close_ml, [0, 0.45, 0.60, 1.01], right=False,
                          labels=["<.45", ".45-.60", ".60+"]).astype(str)
med_gf, med_ga = df.f_team_gf10.median(), df.f_team_ga10.median()
med_ogf, med_oga = df.f_opp_team_gf10.median(), df.f_opp_team_ga10.median()
df["f_gf10"] = np.where(df.f_team_gf10 >= med_gf, "hi", "lo")
df["f_ga10"] = np.where(df.f_team_ga10 >= med_ga, "hi", "lo")
df["f_opp_gf10"] = np.where(df.f_opp_team_gf10 >= med_ogf, "hi", "lo")
df["f_opp_ga10"] = np.where(df.f_opp_team_ga10 >= med_oga, "hi", "lo")
df["f_season"] = df.season.astype(str)

# Folds: 3 date tertiles within 2023-24 (dominant season); later seasons are tiny out-of-time
d2324 = df[df.season == "2023-24"].copy()
dates = sorted(d2324.date.unique())
c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
df["fold"] = np.where(df.date < c1, "F1", np.where(df.date < c2, "F2", "F3"))
df.loc[df.season != "2023-24", "fold"] = "OUT"
DIMS = ["f_market", "f_side", "f_band", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rest",
        "f_b2b", "f_opp_b2b", "f_backup", "f_toi_trend", "f_rate_prior", "f_close_ml",
        "f_gf10", "f_ga10", "f_opp_gf10", "f_opp_ga10", "f_season"]

def cstats(g):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, edge_fair=None, se=None, p2=None,
                    gids=0, dates=0, wilson_lo=None)
    edge = float(g.y.mean())
    grp = g.groupby("gid")["y"].agg(["sum", "count"])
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
                edge_fair=round(float(g.y_fair.mean()), 4),
                se=round(se, 4) if se is not None else None,
                p2=round(p2, 4) if p2 is not None else None,
                gids=int(g.gid.nunique()), dates=int(g.date.nunique()), wilson_lo=round(wl, 4))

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
    if len(g) < 25 or g.gid.nunique() < 5:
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
    if d1 == "f_season" or d2 == "f_season":
        continue
    if {d1, d2} == {"f_rest", "f_b2b"}:
        continue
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
                       (L.gids >= 8) & (L.n >= 40))
L.to_csv(WORK / "fs_parlay_scan_ledger.csv", index=False)

out = {"source": "fs_parlay_legs.parquet (NHL 80-95, price_source=book_contract, fair<ask real-vig)",
       "rows": int(len(df)), "gids": int(df.gid.nunique()), "dates": int(df.date.nunique()),
       "seasons": df.season.value_counts().to_dict(),
       "price_source": df.price_source.value_counts().to_dict(),
       "fair_lt_ask_share": float((df.fair < df.ask).mean()),
       "folds": {"cut1": str(c1), "cut2": str(c2), "season": "2023-24 only"},
       "variants_tested": int(len(L)), "valid_p": m, "bh_pass": int(L.bh_pass.sum()),
       "bonf_pass": int(L.bonf_pass.sum()), "bonf_alpha": bonf,
       "baseline": cstats(df),
       "baseline_2023_24": cstats(df[df.season == "2023-24"]),
       "baseline_2024_plus": cstats(df[df.season != "2023-24"]),
       "baseline_market_points": cstats(df[df.market == "player_points"])}
(WORK / "fs_parlay_meta.json").write_text(json.dumps(out, indent=1, default=str))
pd.set_option("display.width", 300)
print(json.dumps(out, indent=1, default=str))
cols = ["rule", "n", "hit", "price", "edge", "edge_fair", "se", "p2", "gids", "folds_same_sign",
        "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("\nBH-KEEP:"); print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(20).to_string(index=False) if (L.bh_pass & (L.edge > 0)).any() else "(none)")
print("\nBH-AVOID:"); print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(20).to_string(index=False) if (L.bh_pass & (L.edge < 0)).any() else "(none)")
print("\nTOP UNCORRECTED:"); print(L[(L.n >= 40) & (L.gids >= 8)].sort_values("p2").head(25)[cols].to_string(index=False))
print("\nALL 1-WAY:"); print(L[L.depth == "1way"].sort_values("edge")[cols].to_string(index=False))
