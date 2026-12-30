#!/usr/bin/env python3
"""GB200-009 NHL 80-95% band situations -- discovery scan on real distinct legs.

Discovery = placed_date <= 2026-12-27 (is_holdout == 0). Holdout is NOT read for selection.
Outputs go to the work dir only (research/freebuff_runs/gb200_009_nhl_band_situations_work).
"""
import itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_nhl_band_situations_work")
WORK.mkdir(parents=True, exist_ok=True)

d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
d["mp"] = d["cal_p"].fillna(d["model_p"])
d["gap"] = d["mp"] - d["price"]
d["y"] = d["hit"].astype(float) - d["price"].astype(float)

# ---- feature bins (all pregame-knowable or placement-time-knowable)
def bin_feats(x):
    b = pd.DataFrame(index=x.index)
    b["market"] = x["mtype2"].fillna(x["mtype"]).astype(str)
    b["side"] = x["side"].astype(str)
    b["band"] = pd.cut(x["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
    b["live"] = x["live"].map({True: "live", False: "pregame"}).fillna("unk")
    b["lead_h"] = pd.cut(x["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                         labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str).fillna("unk")
    b.loc[x["live"].fillna(False).astype(bool), "lead_h"] = "after_start"
    b["rest"] = x["rest_days"].map(lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
    b["b2b"] = x["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    b["opp_b2b"] = x["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    # explicit gap bins: keep exact gap==0 (cal_p == price fallback) as its own level
    def gap_bin(v):
        if pd.isna(v):
            return "no_model"
        if abs(v) < 1e-9:
            return "=0"
        if v < -0.05:
            return "<-5c"
        if v < -0.02:
            return "-5..-2c"
        if v < 0:
            return "-2..0c"
        if v < 0.02:
            return "0..2c"
        if v < 0.05:
            return "2..5c"
        return "5c+"
    b["gap"] = x["gap"].map(gap_bin)
    b["model"] = pd.cut(x["mp"], [0, 0.80, 0.85, 0.90, 0.95, 1.01], right=False,
                        labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
    b.loc[x["mp"].isna(), "model"] = "no_model"
    b["home_away"] = x["home_away"].fillna("unk").astype(str)
    b.columns = ["f_" + c for c in b.columns]
    return b

disc = d[d.is_holdout == 0].copy()
Bdisc = pd.concat([disc, bin_feats(disc)], axis=1)

DIMS = ["f_market", "f_side", "f_band", "f_live", "f_lead_h", "f_rest", "f_b2b", "f_opp_b2b",
        "f_gap", "f_model", "f_home_away"]

# Time folds on discovery by unique placed_date tertiles (3 folds)
dates = sorted(Bdisc["placed_date"].unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
def fold_of(dt):
    return "F1" if dt < c1 else ("F2" if dt < c2 else "F3")
Bdisc["fold"] = Bdisc["placed_date"].map(fold_of)
fold_map = {f: {"start": str(min([dt for dt in dates if fold_of(dt) == f])),
                "end": str(max([dt for dt in dates if fold_of(dt) == f]))} for f in ["F1", "F2", "F3"]}

def cluster_stats(g, cluster="game_key"):
    """Cluster-robust analytic SE + t p-value for mean(hit-price) != 0."""
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan, t=np.nan,
                    p2=np.nan, games=0, wilson_lo=np.nan)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan; p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
        se = float(math.sqrt(max(var, 1e-18)))
        if se == 0:
            p2 = 0.0 if abs(edge) > 0 else 1.0
        else:
            t = edge / se
            p2 = float(2 * stats.t.sf(abs(t), df=m - 1))
    hit = float(g["hit"].mean()); k = int(g["hit"].sum())
    z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=k, hit=round(hit, 4), price=round(float(g["price"].mean()), 4),
                edge=round(edge, 4), se=round(se, 4) if se == se else np.nan,
                t=round(edge / se, 3) if se == se and se > 0 else np.nan,
                p2=round(p2, 4) if p2 == p2 else np.nan, games=int(g["game_key"].nunique()),
                wilson_lo=round(wl, 4),
                mp_mean=round(float(g["mp"].mean()), 4) if g["mp"].notna().any() else np.nan,
                edge_vs_model=round(float((g["hit"] - g["mp"]).mean()), 4) if g["mp"].notna().any() else np.nan)

def date_p(g):
    n = len(g)
    if n == 0 or g["placed_date"].nunique() < 2:
        return np.nan
    edge = float(g["y"].mean())
    grp = g.groupby("placed_date")["y"].agg(["sum", "count"])
    m = len(grp)
    resid = grp["sum"].values - grp["count"].values * edge
    var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 0.0 if abs(edge) > 0 else 1.0
    return float(2 * stats.t.sf(abs(edge / se), df=m - 1))

def fold_info(g):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        out[f"n_{f}"] = int(len(gg))
        out[f"edge_{f}"] = round(float(gg["y"].mean()), 4) if len(gg) else np.nan
        edges.append(out[f"edge_{f}"])
    if np.isfinite(g["y"].mean()):
        sign = 1 if g["y"].mean() > 0 else -1
    else:
        sign = 0
    tested = [(out[f"n_{f}"] >= 10, out[f"edge_{f}"]) for f in ["F1", "F2", "F3"]]
    valid = [e for ok, e in tested if ok and np.isfinite(e)]
    out["folds_valid"] = len(valid)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in valid)) if sign != 0 else 0
    out["fold_min_edge"] = round(float(min(valid)), 4) if valid else np.nan
    out["fold_max_edge"] = round(float(max(valid)), 4) if valid else np.nan
    out["fold_stable"] = bool(len(valid) >= 2 and out["folds_same_sign"] >= 2 and
                              all(np.sign(e) == sign for e in valid) and abs(out["fold_min_edge"]) >= 0.005)
    return out

rows = []
def add_cell(prefix, feat_names, keyvals, dtypes="1way"):
    mask = np.ones(len(Bdisc), dtype=bool)
    for fn, kv in zip(feat_names, keyvals):
        mask &= (Bdisc[fn].astype(str).values == str(kv))
    g = Bdisc[mask]
    if len(g) < 30 or g["game_key"].nunique() < 5:
        return
    name = " AND ".join(f"{fn}={kv}" for fn, kv in zip(feat_names, keyvals))
    st = cluster_stats(g)
    fi = fold_info(g)
    r = {"tier_scope": prefix, "depth": dtypes, "rule": name, "dims": "|".join(feat_names),
         **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
         "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
         "n_dates": int(g["placed_date"].nunique())}
    r.update({k: (round(v, 4) if isinstance(v, float) else v) for k, v in fi.items()})
    r["direction"] = "keep" if st["edge"] > 0 else "avoid"
    rows.append(r)

# 1-way levels
for dim in DIMS:
    for lv in sorted(map(str, Bdisc[dim].astype(str).unique())):
        add_cell("one_way", [dim], [lv], "1way")

# 2-way conjunctions of different dimensions (all pairs)
for d1, d2 in itertools.combinations(DIMS, 2):
    sub = Bdisc.groupby([d1, d2], observed=True).size()
    for (v1, v2), cnt in sub.items():
        if cnt < 30:
            continue
        g = Bdisc[(Bdisc[d1].astype(str) == str(v1)) & (Bdisc[d2].astype(str) == str(v2))]
        if g["game_key"].nunique() < 5:
            continue
        name = f"{d1}={v1} AND {d2}={v2}"
        st = cluster_stats(g)
        fi = fold_info(g)
        r = {"tier_scope": "two_way", "depth": "2way", "rule": name, "dims": f"{d1}|{d2}",
             **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
             "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
             "n_dates": int(g["placed_date"].nunique())}
        r.update({k: (round(v, 4) if isinstance(v, float) else v) for k, v in fi.items()})
        r["direction"] = "keep" if st["edge"] > 0 else "avoid"
        rows.append(r)

L = pd.DataFrame(rows)
valid_p = L["p2"].notna()
m = int(valid_p.sum())
def bh(p, q=0.10):
    p = np.asarray(p, float); n = len(p)
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    out = np.zeros(n, bool); out[o[:k]] = True
    return out

L["bh_pass"] = False
L.loc[valid_p, "bh_pass"] = bh(L.loc[valid_p, "p2"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = L["p2"] < bonf
L["usable_feature"] = ~L["rule"].str.contains("=unk|no_model", regex=True)
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       (L["edge"].abs() >= 0.015) & (L["games"] >= 10) & (L["n"] >= 40))

out = {
    "meta": {
        "sport": "nhl", "band": "[0.80, 0.95)", "discovery_rows": int(len(Bdisc)),
        "discovery_games": int(Bdisc["game_key"].nunique()),
        "discovery_dates": [str(dates[0]), str(dates[-1])],
        "discovery_n_dates": int(Bdisc["placed_date"].nunique()),
        "folds": fold_map,
        "variants_tested": int(len(L)), "valid_p_variants": m,
        "bh_pass": int(L["bh_pass"].sum()), "bonf_pass": int(L["bonf_pass"].sum()),
        "candidate_pass": int(L["candidate_pass"].sum()),
        "bonferroni_alpha": bonf,
        "baseline": cluster_stats(Bdisc),
        "baseline_date_p": round(date_p(Bdisc), 4),
        "fold_summary": {f: cluster_stats(Bdisc[Bdisc.fold == f]) for f in ["F1", "F2", "F3"]},
    },
}
(WORK / "real_scan_meta.json").write_text(json.dumps(out, indent=1, default=str))
L.to_csv(WORK / "real_scan_ledger.csv", index=False)

pd.set_option("display.width", 300)
print("DISCOVERY:", len(Bdisc), "rows,", Bdisc["game_key"].nunique(), "games; variants", len(L),
      "valid_p", m, "BH-pass", int(L["bh_pass"].sum()), "Bonf-pass", int(L["bonf_pass"].sum()),
      "candidate_pass", int(L["candidate_pass"].sum()))
print("baseline:", cluster_stats(Bdisc), "date_p", round(date_p(Bdisc), 4))
print("\nTOP AVOID (discovery BH pass, sorted by edge):")
cols = ["rule", "n", "hit", "price", "edge", "se", "p2", "p2_date", "games", "folds_same_sign",
        "folds_valid", "fold_min_edge", "fold_max_edge", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
av = L[L.bh_pass & (L.edge < 0)].sort_values("edge")
print(av[cols].head(30).to_string(index=False) if len(av) else "(none)")
print("\nTOP KEEP (discovery BH pass, sorted by edge):")
kp = L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)
print(kp[cols].head(30).to_string(index=False) if len(kp) else "(none)")
print("\nCANDIDATE PASS (BH+folds+|edge|>=1.5c+n>=40+games>=10):", int(L["candidate_pass"].sum()))
print(L[L.candidate_pass][cols].sort_values("edge").to_string(index=False) if L.candidate_pass.any() else "(none)")
print("\nTOP UNCORRECTED (p2 smallest, usable, n>=40, games>=10):")
top = L[L.usable_feature & (L.n >= 40) & (L.games >= 10)].sort_values("p2").head(25)
print(top[cols].to_string(index=False))
print("\nALL 1-WAY:")
c1s = ["rule", "n", "hit", "price", "edge", "se", "p2", "p2_date", "games", "n_dates",
       "folds_same_sign", "folds_valid", "fold_stable"]
print(L[L.depth == "1way"][c1s].sort_values("edge").to_string(index=False))
