#!/usr/bin/env python3
"""GB200-033 - NCAAF A-band situations scan (research only, read-only inputs).

Universe A (primary): kalshi_legs_85_95.csv.gz, sport == NCAAF (pregame, real ask 0.85-0.95).
Universe B (secondary): real_distinct_legs.parquet, sport == cfb, price 0.80-0.95.
Holdout (>= 2026-12-28): none exist in NCAAF extracts; reported separately as n=0.
Every tested variant is logged with cluster-robust (date+game) test and BH/Bonferroni q.
"""
import json
import math
import os
import re
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting/research/gb200_zero_miss"
OUT = "/workspace/master-betting/research/freebuff_runs/gb200_033_work/out"
os.makedirs(OUT, exist_ok=True)

MIN_N_MAIN = 100
MIN_N_REAL = 10
MIN_FOLD_N = 15


def norm_two_sided_p(z):
    if not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_test(diff, clusters):
    """Cluster-robust z-test for mean diff != 0 (H0: sum diff = 0), clusters = game/date."""
    n = len(diff)
    if n == 0:
        return (float("nan"), float("nan"), 0)
    s = pd.Series(diff).groupby(clusters).sum()
    g = len(s)
    total = float(np.sum(diff))
    if g < 2:
        return (float("nan"), 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1)
    # account for finite-sample mean subtraction lightly: use direct sum variance
    if var <= 0:
        return (float("nan"), 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, norm_two_sided_p(z), int(g))


def add_common_stats(rec, sub, price_col, hit_col, fold_col, cluster_col):
    n = int(len(sub))
    hits = float(sub[hit_col].sum()) if n else 0.0
    price = float(sub[price_col].mean()) if n else float("nan")
    hit = hits / n if n else float("nan")
    edge = hit - price if n else float("nan")
    wlo, whi = wilson(hits, n)
    diff = sub[hit_col].astype(float).to_numpy() - sub[price_col].astype(float).to_numpy()
    z, p, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    rec.update({
        "n": n, "hits": int(hits), "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi, "edge_wilson_lo": (wlo - price) if n else float("nan"),
        "clusters": ng,
        "games": int(sub["game"].nunique()) if "game" in sub else ng,
        "dates": int(sub["date"].nunique()) if "date" in sub else 0,
        "z_cluster": z, "p_cluster": p,
    })
    fold_info = {}
    for f in sorted(sub[fold_col].dropna().unique()):
        fs = sub[sub[fold_col] == f]
        fn = int(len(fs))
        if fn == 0:
            continue
        fh = float(fs[hit_col].mean())
        fp = float(fs[price_col].mean())
        fold_info[f] = {"n": fn, "hit": fh, "price": fp, "edge": fh - fp}
    rec["folds"] = fold_info
    rec["fold_edges"] = ";".join(f"{f}:{fold_info[f]['edge']:+.4f}(n={fold_info[f]['n']})" for f in sorted(fold_info))
    tested = [f for f in fold_info if fold_info[f]["n"] >= MIN_FOLD_N]
    rec["folds_tested"] = len(tested)
    rec["folds_same_sign"] = int(sum(1 for f in tested if np.sign(fold_info[f]["edge"]) == np.sign(edge))) if n else 0
    return rec


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


# ---------------------------------------------------------------------------
# Universe A: broad Kalshi NCAAF 85-95 ask
# ---------------------------------------------------------------------------
k = pd.read_csv(f"{BASE}/inputs/kalshi_legs_85_95.csv.gz")
cf = k[k["sport"] == "NCAAF"].copy()
cf["date"] = cf["date"].astype(str)
cf["dt"] = pd.to_datetime(cf["date"])
cf["ask"] = pd.to_numeric(cf["ask"], errors="coerce")
cf["bid"] = pd.to_numeric(cf["bid"], errors="coerce")
cf["hit"] = pd.to_numeric(cf["outcome_hit"], errors="coerce")
cf["price"] = cf["ask"]
cf = cf[cf["price"].notna() & cf["hit"].notna()].copy()

# line parsed from ticker suffix (spread handicap size / total points)
def parse_line(t):
    p = str(t).rsplit("-", 1)
    if len(p) == 2:
        m = re.search(r"(\d+(?:\.\d+)?)$", p[1])
        if m:
            return float(m.group(1))
    return np.nan

cf["line"] = cf["kalshi_ticker"].map(parse_line)
cf["width"] = (cf["ask"] - cf["bid"]).round(4)
cf["cluster"] = cf["date"] + "|" + cf["game"].astype(str)

# holdout check
hold_a = cf[cf["date"] >= "2026-12-28"]
cf = cf[cf["date"] < "2026-12-28"].copy()

# folds: 3 chronological balanced blocks
def fold_of(d):
    if d <= "2026-10-17":
        return "F1_2026-08-27_to_10-17"
    if d <= "2026-11-07":
        return "F2_2026-10-20_to_11-07"
    return "F3_2026-11-10_to_11-28"

cf["fold"] = cf["date"].map(fold_of)

# categorical features
cf["stat_family"] = cf["stat_family"].astype(str)
cf["leg_type"] = cf["leg_type"].astype(str)
cf["side"] = cf["side"].astype(str)
cf["ask_band"] = pd.cut(cf["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001],
                        right=False, labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)",
                                            "[0.91,0.93)", "[0.93,0.95]"]).astype(str)
t = cf["quote_minutes_before_start"]
cf["time_bin"] = np.select(
    [t <= 15, t <= 45, t <= 75, t > 75],
    ["<=15m", "16-45m", "46-75m", ">75m"], default="na")
cf["width_bin"] = np.select(
    [cf["width"] <= 0.0101, cf["width"] <= 0.0201, cf["width"] <= 0.0501, cf["width"] > 0.0501],
    ["<=1c", "2c", "3-5c", ">5c"], default="na")
sp_mask = cf["stat_family"] == "Spread"
cf["spread_line_bin"] = pd.Series("na", index=cf.index)
cf.loc[sp_mask, "spread_line_bin"] = pd.cut(
    cf.loc[sp_mask, "line"], bins=[-0.01, 7, 14, 21, 1000], right=True,
    labels=["<=7", "8-14", "15-21", ">21"]).astype(str)
tot_mask = cf["stat_family"] == "Total"
cf["total_line_bin"] = pd.Series("na", index=cf.index)
cf.loc[tot_mask, "total_line_bin"] = pd.cut(
    cf.loc[tot_mask, "line"], bins=[-0.01, 45, 55, 65, 1000], right=True,
    labels=["<=45", "46-55", "56-65", ">65"]).astype(str)
cf["is_saturday"] = np.where(cf["dt"].dt.dayofweek == 5, "sat", "non_sat")

feature_cols = ["stat_family", "leg_type", "side", "ask_band", "time_bin", "width_bin",
                "spread_line_bin", "total_line_bin", "is_saturday"]

# variant definitions: singles, pairs, triples
singles = [[c] for c in feature_cols]
pairs = [
    ["stat_family", "side"], ["stat_family", "ask_band"], ["stat_family", "time_bin"],
    ["stat_family", "width_bin"], ["stat_family", "is_saturday"],
    ["side", "ask_band"], ["side", "time_bin"], ["side", "width_bin"],
    ["ask_band", "time_bin"], ["ask_band", "width_bin"], ["time_bin", "width_bin"],
    ["spread_line_bin", "side"], ["total_line_bin", "side"],
    ["spread_line_bin", "ask_band"], ["total_line_bin", "ask_band"],
    ["leg_type", "ask_band"], ["leg_type", "side"], ["leg_type", "time_bin"],
]
triples = [
    ["stat_family", "side", "ask_band"],
    ["stat_family", "side", "time_bin"],
    ["stat_family", "ask_band", "time_bin"],
    ["stat_family", "ask_band", "width_bin"],
    ["stat_family", "side", "width_bin"],
    ["spread_line_bin", "side", "ask_band"],
    ["total_line_bin", "side", "ask_band"],
]
combos = singles + pairs + triples

rows = []
skipped = 0
for combo in combos:
    # cells are observed combinations (exclude 'na' for line-specific bins)
    sub_all = cf.copy()
    if "spread_line_bin" in combo:
        sub_all = sub_all[sub_all["spread_line_bin"] != "na"]
    if "total_line_bin" in combo:
        sub_all = sub_all[sub_all["total_line_bin"] != "na"]
    grouped = sub_all.groupby(combo, observed=True, dropna=True)
    for key, sub in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        # skip 'na' values in categorical dims
        if any(str(v) == "na" for v in key):
            continue
        if len(sub) < MIN_N_MAIN:
            skipped += 1
            continue
        rec = {"universe": "kalshi85_95_NCAAF", "cell": cell, "depth": len(combo),
               "rule_features": ",".join(combo)}
        add_common_stats(rec, sub, "price", "hit", "fold", "cluster")
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        rows.append(rec)

led = pd.DataFrame(rows)
# multiple testing within main family
led["q_bh"] = bh_q(led["p_cluster"].to_numpy())
m_main = len(led)
led["p_bonferroni"] = np.minimum(1.0, led["p_cluster"] * m_main)
led["bh_pass"] = led["q_bh"] <= 0.10
led["bonf_pass"] = led["p_bonferroni"] <= 0.05
# fold stability requirement
led["fold_ok"] = (led["folds_tested"] >= 2) & (led["folds_same_sign"] == led["folds_tested"])
led["discovery_pass"] = led["bh_pass"] & led["bonf_pass"] & led["fold_ok"]
# holdout is empty for NCAAF
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")

led = led.sort_values(["p_cluster", "n"], ascending=[True, False])
led.to_csv(f"{OUT}/ledger_kalshi85_95_NCAAF.csv", index=False)

# overall reference slices
def slice_stats(sub, name):
    gcol = "game" if "game" in sub.columns else "game_key"
    rec = {"slice": name, "n": int(len(sub)),
           "hit": float(sub["hit"].mean()), "price": float(sub["price"].mean()),
           "edge": float(sub["hit"].mean() - sub["price"].mean()),
           "games": int(sub[gcol].nunique()), "dates": int(sub["date"].nunique()),
           "clusters": int(sub["cluster"].nunique())}
    wlo, _ = wilson(sub["hit"].sum(), len(sub))
    rec["wilson_lo"] = wlo
    diff = sub["hit"].to_numpy() - sub["price"].to_numpy()
    z, p, ng = cluster_test(diff, sub["cluster"].to_numpy())
    rec["z_cluster"] = z
    rec["p_cluster"] = p
    return rec

refs = [slice_stats(cf, "ALL NCAAF kalshi 85-95 ask, pregame, pre-holdout")]
for f, sub in cf.groupby("stat_family"):
    refs.append(slice_stats(sub, f"stat_family={f}"))
for f, sub in cf.groupby("side"):
    refs.append(slice_stats(sub, f"side={f}"))
for f, sub in cf.groupby("ask_band"):
    refs.append(slice_stats(sub, f"ask_band={f}"))
for f, sub in cf.groupby("time_bin"):
    refs.append(slice_stats(sub, f"time_bin={f}"))
for f, sub in cf.groupby("width_bin"):
    refs.append(slice_stats(sub, f"width_bin={f}"))
for f, sub in cf.groupby("fold"):
    refs.append(slice_stats(sub, f"fold={f}"))
if len(hold_a) > 0:
    pass
pd.DataFrame(refs).to_csv(f"{OUT}/reference_slices_kalshi85_95_NCAAF.csv", index=False)

# ---------------------------------------------------------------------------
# Universe B: real distinct ticket legs NCAAF 80-95 price
# ---------------------------------------------------------------------------
r = pd.read_parquet(f"{BASE}/inputs/real_distinct_legs.parquet")
rb = r[(r["sport"] == "cfb")].copy()
rb["price"] = pd.to_numeric(rb["price"], errors="coerce")
rb["hit"] = pd.to_numeric(rb["hit"], errors="coerce")
rb_band = rb[(rb["price"] >= 0.80) & (rb["price"] < 0.95) & rb["hit"].notna()].copy()
rb_band["date"] = rb_band["placed_date"].astype(str)
rb_band["cluster"] = rb_band["date"] + "|" + rb_band["game_key"].astype(str)
rb_band["price_band"] = pd.cut(rb_band["price"], bins=[0.80, 0.85, 0.90, 0.95],
                              right=False, labels=["[0.80,0.85)", "[0.85,0.90)", "[0.90,0.95)"]).astype(str)
rb_band["mtype"] = rb_band["mtype"].astype(str)
rb_band["side"] = rb_band["side"].astype(str)
rb_band["live_state"] = rb_band["live"].map(lambda x: "missing" if pd.isna(x) else str(bool(x)))
rb_band["gap_bin"] = pd.cut(rb_band["model_p"] - rb_band["price"],
                            bins=[-1, -0.01, -0.0051, 0.0, 1],
                            right=True, labels=["<-1c", "-1c..-0.5c", "-0.5c..0", ">0"]).astype(str)
rb_band["lead_bin"] = pd.cut(rb_band["lead_h"], bins=[-0.01, 1, 3, 6, 100],
                             right=True, labels=["<=1h", "1-3h", "3-6h", ">6h"]).astype(str)
rb_band["fold"] = np.where(rb_band["date"] <= "2026-11-30", "F1_nov", "F2_dec")

real_feats = ["mtype", "side", "price_band", "live_state", "gap_bin", "lead_bin"]
real_rows = []
for c in real_feats:
    for v, sub in rb_band.groupby(c, observed=True):
        if len(sub) < MIN_N_REAL:
            continue
        rec = {"universe": "real_distinct_NCAAF_80_95", "cell": f"{c}={v}", "depth": 1}
        add_common_stats(rec, sub, "price", "hit", "fold", "cluster")
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        real_rows.append(rec)
# a couple of pairs with n>=10
for combo in [["mtype", "side"], ["mtype", "price_band"], ["side", "price_band"]]:
    for key, sub in rb_band.groupby(combo, observed=True):
        if len(sub) < MIN_N_REAL:
            continue
        if not isinstance(key, tuple):
            key = (key,)
        cell = "|".join(f"{c}={v}" for c, v in zip(combo, key))
        rec = {"universe": "real_distinct_NCAAF_80_95", "cell": cell, "depth": 2}
        add_common_stats(rec, sub, "price", "hit", "fold", "cluster")
        rec["tier"] = "KEEP" if rec["edge"] > 0 else "AVOID"
        real_rows.append(rec)

rled = pd.DataFrame(real_rows)
if len(rled):
    rled["q_bh"] = bh_q(rled["p_cluster"].to_numpy())
    m_real = len(rled)
    rled["p_bonferroni"] = np.minimum(1.0, rled["p_cluster"] * m_real)
    rled["bh_pass"] = rled["q_bh"] <= 0.10
    rled["bonf_pass"] = rled["p_bonferroni"] <= 0.05
    rled["fold_ok"] = (rled["folds_tested"] >= 2) & (rled["folds_same_sign"] == rled["folds_tested"])
    rled["discovery_pass"] = rled["bh_pass"] & rled["bonf_pass"] & rled["fold_ok"]
    rled["holdout_n"] = 0
    rled["verdict"] = np.where(rled["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
    rled = rled.sort_values(["p_cluster", "n"], ascending=[True, False])
    rled.to_csv(f"{OUT}/ledger_real_distinct_NCAAF_80_95.csv", index=False)
else:
    m_real = 0
    rled.to_csv(f"{OUT}/ledger_real_distinct_NCAAF_80_95.csv", index=False)

real_refs = []
if len(rb_band):
    real_refs.append(slice_stats(rb_band.rename(columns={}), "ALL real distinct NCAAF 80-95"))
    for c in ["mtype", "side", "price_band", "live_state"]:
        for v, sub in rb_band.groupby(c, observed=True):
            rec = {"slice": f"{c}={v}", "n": int(len(sub)),
                   "hit": float(sub["hit"].mean()), "price": float(sub["price"].mean()),
                   "edge": float(sub["hit"].mean() - sub["price"].mean()),
                   "games": int(sub["game_key"].nunique()), "dates": int(sub["date"].nunique()),
                   "clusters": int(sub["cluster"].nunique()), "wilson_lo": wilson(sub["hit"].sum(), len(sub))[0]}
            diff = sub["hit"].to_numpy() - sub["price"].to_numpy()
            z, p, ng = cluster_test(diff, sub["cluster"].to_numpy())
            rec["z_cluster"] = z
            rec["p_cluster"] = p
            real_refs.append(rec)
pd.DataFrame(real_refs).to_csv(f"{OUT}/reference_slices_real_NCAAF_80_95.csv", index=False)

summary = {
    "study": "GB200-033 A_band_situations NCAAF",
    "research_only": True,
    "universes": {
        "kalshi85_95_NCAAF": {
            "n": int(len(cf)), "dates": int(cf["date"].nunique()),
            "games": int(cf["game"].nunique()), "clusters": int(cf["cluster"].nunique()),
            "date_min": cf["date"].min(), "date_max": cf["date"].max(),
            "hit": float(cf["hit"].mean()), "price": float(cf["price"].mean()),
            "edge": float(cf["hit"].mean() - cf["price"].mean()),
            "holdout_rows_ge_2026_12_28": int(len(hold_a)),
        },
        "real_distinct_NCAAF_80_95": {
            "n_total_cfb": int(len(rb)),
            "n_band_80_95": int(len(rb_band)) if len(rb_band) else 0,
            "dates": sorted(rb_band["date"].unique().tolist()) if len(rb_band) else [],
            "games": int(rb_band["game_key"].nunique()) if len(rb_band) else 0,
            "hit": float(rb_band["hit"].mean()) if len(rb_band) else None,
            "price": float(rb_band["price"].mean()) if len(rb_band) else None,
            "holdout_rows_ge_2026_12_28": int((rb["placed_date"].astype(str) >= "2026-12-28").sum()) if len(rb) else 0,
        },
    },
    "variant_count_main": int(m_main),
    "variant_count_real": int(m_real),
    "skipped_small_cells_main": int(skipped),
    "bh_q": 0.10,
    "bonferroni_alpha": 0.05,
    "min_n_main": MIN_N_MAIN,
    "min_n_real": MIN_N_REAL,
    "min_fold_n": MIN_FOLD_N,
    "main_bh_pass": int(led["bh_pass"].sum()),
    "main_bonf_pass": int(led["bonf_pass"].sum()),
    "main_discovery_pass": int(led["discovery_pass"].sum()),
    "real_bh_pass": int(rled["bh_pass"].sum()) if len(rled) else 0,
    "real_bonf_pass": int(rled["bonf_pass"].sum()) if len(rled) else 0,
    "real_discovery_pass": int(rled["discovery_pass"].sum()) if len(rled) else 0,
    "holdout_note": "No NCAAF rows on/after 2026-12-28 in either extract; holdout n=0.",
    "top_main": led.head(15).to_dict(orient="records"),
    "top_real": rled.head(10).to_dict(orient="records") if len(rled) else [],
}
with open(f"{OUT}/summary_gb200_033.json", "w") as fh:
    json.dump(summary, fh, indent=1, default=str)

print("MAIN n=", len(cf), "variants=", m_main, "bh=", summary["main_bh_pass"],
      "bonf=", summary["main_bonf_pass"], "disc=", summary["main_discovery_pass"])
print("REAL n=", len(rb_band), "variants=", m_real, "bh=", summary["real_bh_pass"],
      "disc=", summary["real_discovery_pass"])
print("Overall kalshi hit/price/edge:",
      round(cf["hit"].mean(), 4), round(cf["price"].mean(), 4),
      round(cf["hit"].mean() - cf["price"].mean(), 4))
if len(led):
    cols = ["cell", "n", "hit", "price", "edge", "folds_tested", "folds_same_sign",
            "p_cluster", "q_bh", "tier", "verdict"]
    print("\nTop 20 main by p_cluster:")
    print(led.head(20)[cols].to_string(index=False))
