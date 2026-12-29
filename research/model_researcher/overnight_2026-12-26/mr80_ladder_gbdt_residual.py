#!/usr/bin/env python3
"""MR-80: B-MKT-06 (Intra-Ladder Monotonicity & LOO Residual) + B-MKT-09 (Non-Linear Market-Residual HistGBDT).
Strict expanding chronological walk-forward on 73,108 graded near-tip Kalshi rows (Dec 3-25, 2026).
Vectorized LOO ladder calculation + OMP_NUM_THREADS=2 for low-contention execution.
"""
import os
os.environ["OMP_NUM_THREADS"] = "2"
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"

import json, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

warnings.filterwarnings("ignore")

SCRATCH = Path("/tmp/mr_overnight_20261226")
OUT_DIR = Path("/workspace/master-betting/research/model_researcher/overnight_2026-12-26")
OUT_JSON = OUT_DIR / "mr80_results.json"

df = pd.read_parquet(SCRATCH / "qtl_graded_near_tip.parquet")
df = df[(df.ask_valid == True) & (df.ask > 0.01) & (df.ask < 0.99) & df.mid.notna() & df.y.notna()].copy()
df["y"] = df["y"].astype(float)
df["spread"] = (df["ask"] - df["bid"].fillna(df["ask"])).clip(lower=0.0)
df["fee"] = np.ceil(0.07 * df["ask"] * (1.0 - df["ask"]) * 100.0) / 100.0
df["cost"] = (df["ask"] + df["fee"]).clip(upper=0.999)
df["profit"] = (df["y"] - df["cost"]) / df["cost"]

def logit(p):
    p = np.clip(p, 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))

df["logit_mid"] = logit(df["mid"].values)
df["is_yes"] = (df["side"] == "yes").astype(float)
bid_sz = np.where(df["side"] == "yes", df["yes_bid_size"].fillna(0), df["yes_ask_size"].fillna(0))
ask_sz = np.where(df["side"] == "yes", df["yes_ask_size"].fillna(0), df["yes_bid_size"].fillna(0))
df["book_imb"] = (bid_sz - ask_sz) / (bid_sz + ask_sz + 1.0)
df["log_vol"] = np.log1p(df["volume"].fillna(0).clip(lower=0))
df["log_oi"] = np.log1p(df["open_interest"].fillna(0).clip(lower=0))

causal_m = df["model_p"].where(df["model_p"].notna() & (df["saturated"] != True) & (df["model_age_min"].fillna(0) >= 0))
df["model_p_causal"] = causal_m
df["model_minus_mid"] = causal_m - df["mid"]

df["entity"] = df["player"].fillna("").astype(str)
mask_empty = df["entity"].str.len() == 0
df.loc[mask_empty, "entity"] = df.loc[mask_empty, "team"].fillna("GAME").astype(str)
df["line_num"] = pd.to_numeric(df["line"], errors="coerce")

# ============================================================
# H1: Vectorized intra-ladder monotonicity & LOO linear interpolation
# ============================================================
df = df.sort_values(["game_key", "series", "entity", "side", "line_num"]).reset_index(drop=True)
gcols = ["game_key", "series", "entity", "side"]
grp = df.groupby(gcols, sort=False)

df["ladder_len"] = grp["line_num"].transform("count")
prev_line = grp["line_num"].shift(1)
next_line = grp["line_num"].shift(-1)
prev_mid = grp["mid"].shift(1)
next_mid = grp["mid"].shift(-1)
prev_ask = grp["ask"].shift(1)

valid_interior = df["line_num"].notna() & prev_line.notna() & next_line.notna() & (next_line > prev_line) & (df["ladder_len"] >= 3)
w = (df["line_num"] - prev_line) / (next_line - prev_line)
df["ladder_loo_p"] = np.where(valid_interior, prev_mid + w * (next_mid - prev_mid), np.nan)
df["ladder_resid"] = df["ladder_loo_p"] - df["ask"]

strict_up = df["line_num"].notna() & prev_line.notna() & (df["line_num"] > prev_line) & (df["ladder_len"] >= 3)
df["mono_viol"] = (
    (strict_up & (df["side"] == "yes") & (df["ask"] > prev_ask + 1e-6)) |
    (strict_up & (df["side"] == "no") & (df["ask"] < prev_ask - 1e-6))
)

def cluster_boot_mean(vals, clusters, B=2000, seed=20261226):
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return None, [None, None], 1.0
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    if G < 2:
        m = float(vals.mean())
        return m, [m, m], 1.0
    sums = np.bincount(inv, weights=vals, minlength=G)
    cnts = np.bincount(inv, minlength=G)
    pt = float(sums.sum() / cnts.sum())
    idx = rng.integers(0, G, size=(B, G))
    b_means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = float(np.quantile(b_means, 0.025)), float(np.quantile(b_means, 0.975))
    p_val = float(2.0 * min((b_means <= 0).mean(), (b_means >= 0).mean()))
    p_val = min(1.0, max(p_val, 1.0 / (B + 1)))
    return pt, [lo, hi], p_val

def eval_econ_cell(sub, name):
    if len(sub) < 10:
        return None
    roi_g, ci_g, p_g = cluster_boot_mean(sub["profit"].values, sub["game_key"].values, B=2000)
    roi_d, ci_d, p_d = cluster_boot_mean(sub["profit"].values, sub["tip_pt"].values, B=2000, seed=20261227)
    b_ask = float(((sub["ask"] - sub["y"]) ** 2).mean())
    b_mid = float(((sub["mid"] - sub["y"]) ** 2).mean())
    return {
        "cell": name,
        "n": int(len(sub)),
        "games": int(sub["game_key"].nunique()),
        "dates": int(sub["tip_pt"].nunique()),
        "hit": round(float(sub["y"].mean()), 4),
        "ask": round(float(sub["ask"].mean()), 4),
        "cost": round(float(sub["cost"].mean()), 4),
        "roi": round(roi_g, 5),
        "roi_game_ci": [round(ci_g[0], 5), round(ci_g[1], 5)],
        "roi_date_ci": [round(ci_d[0], 5), round(ci_d[1], 5)],
        "p_game": round(p_g, 5),
        "p_date": round(p_d, 5),
        "brier_ask": round(b_ask, 5),
        "brier_mid": round(b_mid, 5),
    }

print("=== H1: INTRA-LADDER MONOTONICITY & LOO RESIDUAL ===", flush=True)
print(f"Total rows={len(df)}, in >=3-rung ladders={(df.ladder_len>=3).sum()}, interior with LOO={df.ladder_loo_p.notna().sum()}, mono_viol={df.mono_viol.sum()}", flush=True)

econ_cells = []
for name, sub in [
    ("H1_MONO_VIOL_ALL", df[df["mono_viol"]]),
    ("H1_LOO_GE02_ALL", df[df["ladder_resid"] >= 0.02]),
    ("H1_LOO_GE03_ALL", df[df["ladder_resid"] >= 0.03]),
    ("H1_LOO_GE05_ALL", df[df["ladder_resid"] >= 0.05]),
    ("H1_LOO_GE02_LATE", df[(df["ladder_resid"] >= 0.02) & (df["tip_pt"] >= "2026-12-16")]),
    ("H1_LOO_GE03_LATE", df[(df["ladder_resid"] >= 0.03) & (df["tip_pt"] >= "2026-12-16")]),
    ("H1_LOO_LE_NEG03_ALL", df[df["ladder_resid"] <= -0.03]),
]:
    r = eval_econ_cell(sub, name)
    if r:
        econ_cells.append(r)
        print(f"  {name:24s}: n={r['n']:5d} g={r['games']:3d} d={r['dates']:2d} hit={r['hit']*100:5.2f}% ask={r['ask']*100:5.2f}% ROI={r['roi']*100:+6.2f}% gCI=[{r['roi_game_ci'][0]*100:+.2f}%,{r['roi_game_ci'][1]*100:+.2f}%] dCI=[{r['roi_date_ci'][0]*100:+.2f}%,{r['roi_date_ci'][1]*100:+.2f}%]", flush=True)

# ============================================================
# H2: Strict Expanding Walk-Forward Non-Linear Market-Residual HistGBDT
# ============================================================
df["sport_code"] = df["sport"].astype("category").cat.codes.astype(float)
df["mtype_code"] = df["market_type"].fillna("UNK").astype("category").cat.codes.astype(float)

FEATS = [
    "logit_mid", "ask", "bid", "spread", "log_vol", "log_oi",
    "book_imb", "main_line_rank", "ladder_resid", "model_minus_mid",
    "proj_minutes", "is_yes", "sport_code", "mtype_code",
]

X_all = df[FEATS].to_numpy(dtype=np.float32)
y_all = df["y"].to_numpy(dtype=np.int32)
dates = sorted(df["tip_pt"].unique())
oof_preds = np.full(len(df), np.nan)

for d_test in dates:
    if d_test < "2026-12-10":
        continue
    tr_mask = (df["tip_pt"] < d_test).to_numpy()
    te_mask = (df["tip_pt"] == d_test).to_numpy()
    if tr_mask.sum() < 2000 or te_mask.sum() == 0:
        continue
    clf = HistGradientBoostingClassifier(
        max_iter=100, max_depth=4, min_samples_leaf=80,
        l2_regularization=5.0, learning_rate=0.05,
        random_state=20261226,
    )
    clf.fit(X_all[tr_mask], y_all[tr_mask])
    oof_preds[te_mask] = clf.predict_proba(X_all[te_mask])[:, 1]

df["p_gbdt"] = oof_preds
oof = df[df["p_gbdt"].notna()].copy()
oof["gbdt_edge"] = oof["p_gbdt"] - oof["cost"]

print(f"\n=== H2: WALK-FORWARD NON-LINEAR GBDT (OOS n={len(oof)}, dates={oof.tip_pt.nunique()}, {oof.tip_pt.min()}..{oof.tip_pt.max()}) ===", flush=True)

def eval_cal_slice(sub, label):
    if len(sub) < 20:
        return None
    y = sub["y"].values
    b_gbdt = (sub["p_gbdt"].values - y) ** 2
    b_mid = (sub["mid"].values - y) ** 2
    b_ask = (sub["ask"].values - y) ** 2
    db_mid, ci_mid, _ = cluster_boot_mean(b_gbdt - b_mid, sub["game_key"].values, B=2000)
    db_ask, ci_ask, _ = cluster_boot_mean(b_gbdt - b_ask, sub["game_key"].values, B=2000)
    has_m = sub["model_p_causal"].notna()
    db_mod, ci_mod = None, [None, None]
    if has_m.sum() >= 20:
        bm = (sub.loc[has_m, "model_p_causal"].values - sub.loc[has_m, "y"].values) ** 2
        bg = (sub.loc[has_m, "p_gbdt"].values - sub.loc[has_m, "y"].values) ** 2
        db_mod, ci_mod, _ = cluster_boot_mean(bg - bm, sub.loc[has_m, "game_key"].values, B=2000)
    eps = 1e-5
    pg = np.clip(sub["p_gbdt"].values, eps, 1 - eps)
    pm = np.clip(sub["mid"].values, eps, 1 - eps)
    ll_g = -(y * np.log(pg) + (1 - y) * np.log(1 - pg))
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    dll_mid, ci_dll, _ = cluster_boot_mean(ll_g - ll_m, sub["game_key"].values, B=2000)
    out = {
        "slice": label, "n": int(len(sub)), "games": int(sub["game_key"].nunique()), "dates": int(sub["tip_pt"].nunique()),
        "hit": round(float(y.mean()), 4), "mid": round(float(sub["mid"].mean()), 4), "p_gbdt": round(float(sub["p_gbdt"].mean()), 4),
        "brier_gbdt": round(float(b_gbdt.mean()), 5), "brier_mid": round(float(b_mid.mean()), 5), "brier_ask": round(float(b_ask.mean()), 5),
        "dB_vs_mid": round(db_mid, 5), "dB_vs_mid_ci": [round(ci_mid[0], 5), round(ci_mid[1], 5)],
        "dB_vs_ask": round(db_ask, 5), "dB_vs_ask_ci": [round(ci_ask[0], 5), round(ci_ask[1], 5)],
        "dB_vs_model": round(db_mod, 5) if db_mod is not None else None,
        "dB_vs_model_ci": [round(ci_mod[0], 5), round(ci_mod[1], 5)] if db_mod is not None else [None, None],
        "dLL_vs_mid": round(dll_mid, 5), "dLL_vs_mid_ci": [round(ci_dll[0], 5), round(ci_dll[1], 5)],
    }
    print(f"  {label:28s}: n={out['n']:5d} g={out['games']:3d} dB_mid={out['dB_vs_mid']:+.5f} [{out['dB_vs_mid_ci'][0]:+.5f},{out['dB_vs_mid_ci'][1]:+.5f}] dB_mod={str(out['dB_vs_model']):>8s} dLL_mid={out['dLL_vs_mid']:+.5f}", flush=True)
    return out

cal_slices = []
for label, sub in [
    ("ALL_OOS", oof),
    ("LATE_HOLDOUT_DEC16PLUS", oof[oof["tip_pt"] >= "2026-12-16"]),
    ("NBA_ALL_OOS", oof[oof["sport"] == "NBA"]),
    ("NBA_LATE_DEC16PLUS", oof[(oof["sport"] == "NBA") & (oof["tip_pt"] >= "2026-12-16")]),
    ("NCAAB_ALL_OOS", oof[oof["sport"] == "NCAAB"]),
    ("NCAAB_LATE_DEC16PLUS", oof[(oof["sport"] == "NCAAB") & (oof["tip_pt"] >= "2026-12-16")]),
    ("NHL_ALL_OOS", oof[oof["sport"] == "NHL"]),
    ("NFL_ALL_OOS", oof[oof["sport"] == "NFL"]),
    ("NBA_95PLUS_MODEL", oof[(oof["sport"] == "NBA") & (oof["model_p_causal"] >= 0.95)]),
    ("NBA_SPREAD_NO_90PLUS", oof[(oof["series"] == "KXNBASPREAD") & (oof["side"] == "no") & (oof["ask"] >= 0.90)]),
    ("NCAAB_TOTAL_YES_80PLUS", oof[(oof["series"] == "KXNCAAMBTOTAL") & (oof["side"] == "yes") & (oof["ask"] >= 0.80)]),
    ("NFL_80_95_GAMELINES", oof[(oof["sport"] == "NFL") & (oof["ask"] >= 0.80) & (oof["ask"] < 0.95)]),
    ("NBA_LOW_MIN_LE24_YES_80PLUS", oof[(oof["sport"] == "NBA") & (oof["side"] == "yes") & (oof["proj_minutes"] <= 24) & (oof["ask"] >= 0.80)]),
]:
    r = eval_cal_slice(sub, label)
    if r:
        cal_slices.append(r)

print("\n=== H2: ECONOMIC CELLS (p_gbdt - cost >= thresh, exact ceil taker fee) ===", flush=True)
for thresh in (0.01, 0.02, 0.03, 0.05):
    t_str = f"{int(thresh*100):02d}c"
    for suffix, sub in [
        ("ALL", oof[oof["gbdt_edge"] >= thresh]),
        ("LATE", oof[(oof["gbdt_edge"] >= thresh) & (oof["tip_pt"] >= "2026-12-16")]),
        ("ASK_35_70", oof[(oof["gbdt_edge"] >= thresh) & (oof["ask"] >= 0.35) & (oof["ask"] <= 0.70)]),
        ("ASK_80_99", oof[(oof["gbdt_edge"] >= thresh) & (oof["ask"] >= 0.80)]),
    ]:
        r = eval_econ_cell(sub, f"H2_GBDT_GE{t_str}_{suffix}")
        if r:
            econ_cells.append(r)
            print(f"  {r['cell']:24s}: n={r['n']:5d} g={r['games']:3d} d={r['dates']:2d} hit={r['hit']*100:5.2f}% cost={r['cost']*100:5.2f}% ROI={r['roi']*100:+6.2f}% gCI=[{r['roi_game_ci'][0]*100:+.2f}%,{r['roi_game_ci'][1]*100:+.2f}%] dCI=[{r['roi_date_ci'][0]*100:+.2f}%,{r['roi_date_ci'][1]*100:+.2f}%]", flush=True)

m = len(econ_cells)
if m > 0:
    pvals = [max(c["p_game"], c["p_date"]) for c in econ_cells]
    order = np.argsort(pvals)
    qvals = np.empty(m)
    prev = 1.0
    for rank_rev, idx in enumerate(order[::-1]):
        rank = m - rank_rev
        q = min(prev, pvals[idx] * m / rank)
        qvals[idx] = q
        prev = q
    for i, c in enumerate(econ_cells):
        c["q_bh"] = round(float(qvals[i]), 5)
        c["passes_econ_gate"] = bool(
            c["n"] >= 100 and c["roi"] > 0 and c["roi_game_ci"][0] > 0 and c["roi_date_ci"][0] > 0 and c["q_bh"] <= 0.05
        )

n_pass = sum(1 for c in econ_cells if c.get("passes_econ_gate"))
print(f"\nEconomic promotion gate passed: {n_pass} / {len(econ_cells)} cells", flush=True)

print("\n=== DIAGNOSTIC: NBA YES props by proj_minutes band (ask >= 0.75) ===", flush=True)
nba_yes = df[(df["sport"] == "NBA") & (df["side"] == "yes") & (df["proj_minutes"].notna()) & (df["ask"] >= 0.75)].copy()
nba_yes["min_bin"] = pd.cut(nba_yes["proj_minutes"], bins=[0, 18, 24, 30, 60], labels=["<=18", "18-24", "24-30", ">30"])
min_diag = {}
for b, sub in nba_yes.groupby("min_bin", observed=False):
    if len(sub) == 0: continue
    cm = sub["model_p_causal"].dropna()
    min_diag[str(b)] = {
        "n": int(len(sub)), "games": int(sub["game_key"].nunique()),
        "hit": round(float(sub["y"].mean()), 4), "ask": round(float(sub["ask"].mean()), 4),
        "model": round(float(cm.mean()), 4) if len(cm) else None,
        "gap_vs_ask_pp": round(float(sub["y"].mean() - sub["ask"].mean()) * 100, 2),
    }
    print(f"  proj_min {str(b):6s}: n={len(sub):4d} g={sub['game_key'].nunique():3d} hit={sub['y'].mean()*100:.2f}% ask={sub['ask'].mean()*100:.2f}% model={min_diag[str(b)]['model']} gap_ask={(sub['y'].mean()-sub['ask'].mean())*100:+.2f}pp", flush=True)

out = {
    "n_total": int(len(df)),
    "n_oof": int(len(oof)),
    "n_mono_viol": int(df["mono_viol"].sum()),
    "n_loo_interior": int(df["ladder_loo_p"].notna().sum()),
    "econ_cells": econ_cells,
    "cal_slices": cal_slices,
    "nba_yes_proj_minutes_diag": min_diag,
    "n_econ_pass": n_pass,
}
with open(OUT_JSON, "w") as f:
    json.dump(out, f, indent=2)
print(f"Saved {OUT_JSON}", flush=True)
