#!/usr/bin/env python3
"""
FBQ-012: Bankroll compounding frontier simulator.

Read-only research. Uses only derived CSV/JSON/parquet files in
research/freebuff_runs/. No database is opened. No live process/API/bet is touched.
Writes fbq012_bankroll_compounding_frontier.json in the same directory.
"""
import json
import math
import os
import time
from statistics import NormalDist

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(BASE, "fbq012_bankroll_compounding_frontier.json")

SEED = 20261216
N_PATHS = 10000
N_SLATES = 365
EDGES = [-2.0, -1.0, 0.0, 0.5, 1.0, 2.0, 3.0, 5.0]
UPLIFTS = [1.0, 1.15, 1.30]
BANKROLLS = [10.0, 100.0, 1000.0]
SIZINGS = ["flat_1", "kelly_1_4", "kelly_1_2", "kelly_1", "bold_25"]
FEE_COEF = 0.07

ND = NormalDist()
RNG = np.random.default_rng(SEED)


def pct_ci(x, lo=2.5, hi=97.5):
    x = np.asarray(x, float)
    return [float(np.nanpercentile(x, lo)), float(np.nanpercentile(x, hi))]


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return [], []
    order = np.argsort(p)
    q = np.empty(m, float)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.clip(ranked, 0.0, 1.0)
    adj = np.empty(m, float)
    holm_ranked = np.maximum.accumulate(p[order] * (m - np.arange(m)))
    adj[order] = np.clip(holm_ranked, 0.0, 1.0)
    return q.tolist(), adj.tolist()


def logit_haircut_fit(df):
    """OLS log(prefee fill/fair) on log(n_legs), log(posted_mult)."""
    y = np.log(np.clip(df["fill_fair_a_prefee"].to_numpy(float), 0.01, 1.5))
    X = np.column_stack(
        [
            np.ones(len(df)),
            np.log(df["n_legs"].to_numpy(float)),
            np.log(df["posted_mult"].to_numpy(float)),
        ]
    )
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    pred = X @ beta
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return beta, r2


def predict_h(beta, n_legs, posted_mult, cap=1.0, floor=0.05):
    val = math.exp(beta[0] + beta[1] * math.log(n_legs) + beta[2] * math.log(posted_mult))
    return float(min(cap, max(floor, val)))


def cluster_boot_rfq(df, cluster_col="slate_date", B=400):
    """Date-clustered bootstrap of log-linear haircut beta and median h_pre/h_all."""
    clusters = sorted(df[cluster_col].unique())
    groups = {c: df[df[cluster_col] == c] for c in clusters}
    betas = []
    med_pre = []
    med_all = []
    for _ in range(B):
        pick = RNG.integers(0, len(clusters), size=len(clusters))
        sample = pd.concat([groups[clusters[i]] for i in pick], ignore_index=True)
        if sample["fill_fair_a_prefee"].notna().any():
            b, _ = logit_haircut_fit(sample)
            betas.append(b)
            med_pre.append(float(sample["fill_fair_a_prefee"].median()))
            med_all.append(float(sample["fill_fair_a"].median()))
    return np.asarray(betas), np.asarray(med_pre), np.asarray(med_all)


def cluster_sums(df, cluster_col, a_col="a", y_col="y"):
    """Per-cluster sufficient stats for edge and fee-adjusted ROI bootstraps."""
    d = df[[cluster_col, a_col, y_col]].copy()
    d = d.dropna()
    d["fee"] = FEE_COEF * d[a_col] * (1.0 - d[a_col])
    d["cost"] = d[a_col] + d["fee"]
    d["net"] = d[y_col] - d["cost"]
    d["one"] = 1.0
    g = d.groupby(cluster_col).agg(
        n=("one", "sum"),
        sum_y=("y", "sum"),
        sum_a=(a_col, "sum"),
        sum_net=("net", "sum"),
        sum_cost=("cost", "sum"),
    )
    return g.to_numpy(float)


def cluster_boot_metrics(df, cluster_col, B=400, seed=12345):
    """Cluster bootstrap for mean edge (pp) and fee-adjusted ROI (%)."""
    rng = np.random.default_rng(seed)
    arr = cluster_sums(df, cluster_col)
    k = len(arr)
    if k == 0:
        return {"n": 0}
    # point
    s = arr.sum(axis=0)
    edge = 100.0 * (s[1] / s[0] - s[2] / s[0]) if s[0] else float("nan")
    roi = 100.0 * s[3] / s[4] if s[4] else float("nan")
    edges = np.empty(B)
    rois = np.empty(B)
    for i in range(B):
        idx = rng.integers(0, k, size=k)
        ss = arr[idx].sum(axis=0)
        edges[i] = 100.0 * (ss[1] - ss[2]) / ss[0] if ss[0] else np.nan
        rois[i] = 100.0 * ss[3] / ss[4] if ss[4] else np.nan
    return {
        "n": int(s[0]),
        "clusters": int(k),
        "edge_pp": float(edge),
        "edge_ci95": pct_ci(edges),
        "roi_pct": float(roi),
        "roi_ci95": pct_ci(rois),
        "p_edge_gt0_one_sided": float(np.clip(np.mean(edges <= 0), 1.0 / B, 1.0)),
        "boot_edge": edges,
        "boot_roi": rois,
    }


def slice_metrics(df, label, group_cols=("game_id", "date_str"), B=300):
    out = {"label": label, "n": int(len(df))}
    if len(df) == 0:
        return out
    out["games"] = int(df["game_id"].nunique())
    out["dates"] = int(df["date_str"].nunique())
    out["hit"] = float(df["y"].mean())
    out["mean_ask"] = float(df["a"].mean())
    out["edge_pp"] = float(100.0 * (df["y"].mean() - df["a"].mean()))
    fee = FEE_COEF * df["a"] * (1.0 - df["a"])
    out["fee_roi_pct"] = float(100.0 * ((df["y"] - df["a"] - fee).mean() / (df["a"] + fee).mean()))
    gm = cluster_boot_metrics(df, "game_id", B=B, seed=SEED + 11)
    dm = cluster_boot_metrics(df, "date_str", B=B, seed=SEED + 29)
    out["edge_ci_game"] = gm["edge_ci95"]
    out["edge_ci_date"] = dm["edge_ci95"]
    out["roi_ci_game"] = gm["roi_ci95"]
    out["roi_ci_date"] = dm["roi_ci95"]
    out["p_edge_gt0_one_sided"] = gm["p_edge_gt0_one_sided"]
    return out


# ---------------------------------------------------------------------------
# 1. Empirical haircut surface from RFQ fills (Dec 1-16, excludes Nov 28-29)
# ---------------------------------------------------------------------------
print("Loading RFQ fills and calibration files...")
rfq = pd.read_csv(os.path.join(BASE, "rfq_fills.csv"))
rfq_cred = rfq[rfq["credible"] == True].copy()
# Main cohort Dec 1-16; explicitly filters out Nov 28-29 and all Nov legacy rows.
rfq_dec = rfq_cred[(rfq_cred["slate_date"] >= "2026-12-01") & (rfq_cred["slate_date"] <= "2026-12-16")].copy()
rfq_pre = rfq_dec[rfq_dec["rule"] == "pre"].copy()
rfq_post = rfq_dec[rfq_dec["rule"] == "post"].copy()

beta_dec, r2_dec = logit_haircut_fit(rfq_dec)
beta_post, r2_post = logit_haircut_fit(rfq_post)
beta_pre, r2_pre = logit_haircut_fit(rfq_pre)

boot_beta_dec, boot_medpre_dec, boot_medall_dec = cluster_boot_rfq(rfq_dec, "slate_date", B=300)
boot_beta_post, boot_medpre_post, boot_medall_post = cluster_boot_rfq(rfq_post, "slate_date", B=300)


def med_ci(df, col):
    vals = []
    dates = sorted(df["slate_date"].unique())
    groups = {d: df[df["slate_date"] == d][col].dropna().to_numpy() for d in dates}
    for _ in range(1000):
        pick = RNG.integers(0, len(dates), size=len(dates))
        arr = np.concatenate([groups[dates[i]] for i in pick]) if len(dates) else np.array([])
        vals.append(float(np.median(arr)) if len(arr) else np.nan)
    return {
        "median": float(df[col].median()),
        "mean": float(df[col].mean()),
        "n": int(df[col].notna().sum()),
        "ci95_date": pct_ci(vals),
    }


rfq_summary = {
    "cohort": "Dec 1-16 2026 credible fills; Nov 28-29 excluded; Nov legacy excluded",
    "n_dec": int(len(rfq_dec)),
    "n_pre": int(len(rfq_pre)),
    "n_post": int(len(rfq_post)),
    "dates_dec": int(rfq_dec["slate_date"].nunique()),
    "dates_post": int(rfq_post["slate_date"].nunique()),
    "allin_fill_fair_dec": med_ci(rfq_dec, "fill_fair_a"),
    "allin_fill_fair_pre": med_ci(rfq_pre, "fill_fair_a"),
    "allin_fill_fair_post": med_ci(rfq_post, "fill_fair_a"),
    "prefee_fill_fair_dec": med_ci(rfq_dec, "fill_fair_a_prefee"),
    "prefee_fill_fair_pre": med_ci(rfq_pre, "fill_fair_a_prefee"),
    "prefee_fill_fair_post": med_ci(rfq_post, "fill_fair_a_prefee"),
    "loglin_prefee": {
        "dec_all": {"beta": beta_dec.tolist(), "r2": r2_dec, "n": int(len(rfq_dec))},
        "post_rule": {"beta": beta_post.tolist(), "r2": r2_post, "n": int(len(rfq_post))},
        "pre_rule": {"beta": beta_pre.tolist(), "r2": r2_pre, "n": int(len(rfq_pre))},
    },
    "loglin_beta_boot_ci_date": {
        "dec_all": [pct_ci(boot_beta_dec[:, j]) for j in range(3)],
        "post_rule": [pct_ci(boot_beta_post[:, j]) for j in range(3)],
    },
    "buckets": {},
}
for label, df in [("dec_all", rfq_dec), ("post", rfq_post), ("pre", rfq_pre)]:
    d = df.copy()
    d["leg_bin"] = pd.cut(d["n_legs"], [0, 1, 5, 10, 15, 25, 40, 70, 200])
    d["mult_bin"] = pd.cut(d["posted_mult"], [0, 25, 100, 300, 1000, 1e9])
    by_leg = d.groupby("leg_bin", observed=True).agg(
        n=("n_legs", "size"),
        prefee_med=("fill_fair_a_prefee", "median"),
        allin_med=("fill_fair_a", "median"),
        n_legs_med=("n_legs", "median"),
        posted_med=("posted_mult", "median"),
    ).reset_index()
    by_mult = d.groupby("mult_bin", observed=True).agg(
        n=("n_legs", "size"),
        prefee_med=("fill_fair_a_prefee", "median"),
        allin_med=("fill_fair_a", "median"),
    ).reset_index()
    rfq_summary["buckets"][label] = {
        "by_leg_bucket": [
            {
                "bucket": str(r["leg_bin"]),
                "n": int(r["n"]),
                "n_legs_median": float(r["n_legs_med"]),
                "posted_mult_median": float(r["posted_med"]),
                "prefee_median": float(r["prefee_med"]),
                "allin_median": float(r["allin_med"]),
            }
            for _, r in by_leg.iterrows()
        ],
        "by_posted_mult_bucket": [
            {
                "bucket": str(r["mult_bin"]),
                "n": int(r["n"]),
                "prefee_median": float(r["prefee_med"]),
                "allin_median": float(r["allin_med"]),
            }
            for _, r in by_mult.iterrows()
        ],
    }

# ---------------------------------------------------------------------------
# 2. Calibration surfaces (walk-forward/OOS only; Dec 2026 forward)
# ---------------------------------------------------------------------------
print("Computing calibration surfaces and cluster bootstraps...")
cal_slices = []

# NCAAB forward real Kalshi legs (Dec 1-16; NOV split and Nov 28-29 not used).
nc = pd.read_parquet(os.path.join(BASE, "ncaab_legs.parquet"))
nc_fwd = nc[
    (nc["date_str"] >= "2026-12-01")
    & (nc["date_str"] <= "2026-12-16")
    & (nc["a_ok"] == True)
].copy()
ncaab_forward_slices = []
for label, mask in [
    ("NCAAB_FWD_all", pd.Series(True, index=nc_fwd.index)),
    ("NCAAB_FWD_ask<0.80", nc_fwd["a"] < 0.80),
    ("NCAAB_FWD_ask0.80-0.85", (nc_fwd["a"] >= 0.80) & (nc_fwd["a"] < 0.85)),
    ("NCAAB_FWD_ask0.85-0.90", (nc_fwd["a"] >= 0.85) & (nc_fwd["a"] < 0.90)),
    ("NCAAB_FWD_ask0.90-0.95", (nc_fwd["a"] >= 0.90) & (nc_fwd["a"] < 0.95)),
    ("NCAAB_FWD_ask>=0.95", nc_fwd["a"] >= 0.95),
    ("NCAAB_FWD_p>=0.90", nc_fwd["p"] >= 0.90),
]:
    z = nc_fwd[mask]
    if len(z) > 0:
        m = slice_metrics(z, label, B=300)
        m["sport"] = "NCAAB"
        m["split"] = "FWD Dec1-16 2026"
        m["price_kind"] = "actual Kalshi ask"
        ncaab_forward_slices.append(m)
        cal_slices.append(m)

# NOTE: fs_parlay_scored_ncaab.parquet and fs_parlay_scored_nhl.parquet contain BOTH sides
# (YES and NO, and both over/under legs) of each market. Averaging both sides forces hit=0.50
# and measures only vig+fee, not a selected-side OOS edge. They are deliberately excluded from
# the edge calibration and multiplicity family. Historical OOS evidence is taken from the
# parent studies (fs_ncaab_results, fs_gbdt_nhl_legs) instead.
ncaab_hist_all = []
nhl_hist_slices = []

# NHL forward/walk-forward rows from fs_gbdt_nhl_legs.csv (model-selected, held-out seasons).
nhl_fwd_df = pd.read_csv(os.path.join(BASE, "fs_gbdt_nhl_legs.csv"))
nhl_fwd_df["edge_pp"] = 100.0 * (nhl_fwd_df["hit_selected"] - nhl_fwd_df["ask_selected"])
nhl_fwd_all_seasons = []
for (season, task, side), grp in nhl_fwd_df.groupby(["test_season", "task", "side"]):
    bl = grp[grp["model"] == "baseline_logistic"]
    if len(bl) == 0:
        bl = grp.sort_values("n", ascending=False).head(1)
    r = bl.iloc[0]
    nhl_fwd_all_seasons.append(
        {
            "sport": "NHL",
            "split": f"OOS season {season} (in-study model selection; parent fs_gbdt)",
            "task": str(task),
            "side": str(side),
            "model": str(r["model"]),
            "n": int(r["n"]),
            "hit": float(r["hit_selected"]),
            "mean_ask": float(r["ask_selected"]),
            "edge_pp": float(r["edge_pp"]),
            "fee_roi_pct": float(r["roi_selected_pct"]),
            "roi_ci95": [float(r["roi_lo"]), float(r["roi_hi"])],
            "roi_p": float(r["roi_p"]) if pd.notna(r["roi_p"]) else None,
            "edge_range_all_models_pp": [float(grp["edge_pp"].min()), float(grp["edge_pp"].max())],
            "roi_range_all_models_pct": [float(grp["roi_selected_pct"].min()), float(grp["roi_selected_pct"].max())],
            "clustering": "aggregate row; CI from parent fs_gbdt study (game-clustered)",
        }
    )
nhl_fwd_rows = nhl_fwd_df[nhl_fwd_df["test_season"] == "2026-27"].copy()
nhl_fwd_summary = []
for _, r in nhl_fwd_rows.iterrows():
    nhl_fwd_summary.append(
        {
            "sport": "NHL",
            "split": "FWD 2026-27 aggregate (in-study model selection)",
            "task": str(r["task"]),
            "stat": str(r["stat"]),
            "side": str(r["side"]),
            "model": str(r["model"]),
            "n": int(r["n"]),
            "hit": float(r["hit_selected"]),
            "mean_ask": float(r["ask_selected"]),
            "edge_pp": float(r["edge_pp"]),
            "fee_roi_pct": float(r["roi_selected_pct"]),
            "roi_ci95": [float(r["roi_lo"]), float(r["roi_hi"])],
            "roi_p": float(r["roi_p"]) if pd.notna(r["roi_p"]) else None,
            "clustering": "aggregate row; CI from parent fs_gbdt study (game-clustered)",
        }
    )

# NBA forward table (actual asks; 67 rows in fs_nba_forward.csv).
nba_fwd = pd.read_csv(os.path.join(BASE, "fs_nba_forward.csv"))
nba_keys = [
    "all", "all_yes", "all_no", "ask_ge90", "ask_ge90_yes", "ask_ge90_no",
    "ask_ge90_yes", "miss0_no", "z_ge1.5_miss0_no", "all",
]
nba_forward_slices = []
for _, r in nba_fwd.iterrows():
    filt = str(r["filter"])
    src = str(r["source"])
    keep = (
        (src == "ask" and filt in ["all", "all_yes", "all_no", "ask_ge90", "ask_ge90_yes", "ask_ge90_no"])
        or ("miss0" in filt and src == "ask")
    )
    if not keep:
        continue
    edge = float(r["edge_pp"])
    p2 = float(r["p_edge"]) if pd.notna(r["p_edge"]) else np.nan
    p_pos = (p2 / 2.0) if edge > 0 else (1.0 - p2 / 2.0) if pd.notna(p2) else np.nan
    m = {
        "label": f"NBA_FWD_{src}_{filt}",
        "sport": "NBA",
        "split": "FWD Dec1-16 2026 real ticket / all Kalshi legs",
        "source": src,
        "filter": filt,
        "n": int(r["n"]),
        "games": int(r["games"]),
        "hit": float(r["hit"]),
        "mean_ask": float(r["implied_ask"]),
        "edge_pp": edge,
        "edge_ci_game": [float(r["edge_lo"]), float(r["edge_hi"])],
        "edge_ci_date": None,
        "fee_roi_pct": float(r["roi"]),
        "roi_ci_game": [float(r["roi_lo"]), float(r["roi_hi"])],
        "roi_ci_date": None,
        "p_edge_gt0_one_sided": float(np.clip(p_pos, 1e-12, 1.0)) if pd.notna(p_pos) else None,
        "q_edge_parent_BH": float(r["q_edge"]) if pd.notna(r["q_edge"]) else None,
        "q_roi_parent_BH": float(r["q_roi"]) if pd.notna(r["q_roi"]) else None,
        "clustering": "game-clustered CI from parent fs_nba study; date CI unavailable in provided derived file",
    }
    nba_forward_slices.append(m)
    cal_slices.append(m)

# threep real NCAAB alt slice (narrow forward slice from parent study).
with open(os.path.join(BASE, "threep_results.json")) as f:
    threep = json.load(f)
tp = threep["real"]["overall"]["all_ask"]
se_tp = (tp["edge_ci95_pp"][1] - tp["edge_ci95_pp"][0]) / (2 * 1.96)
z_tp = tp["edge_vs_ask_pp"] / se_tp if se_tp > 0 else 0.0
p_tp = float(1.0 - ND.cdf(z_tp))
threep_slice = {
    "label": "THREEP_real_NCAAB_alt",
    "sport": "NCAAB",
    "split": "FWD real combo legs (threep study)",
    "n": int(tp["n"]),
    "games": int(tp["games"]),
    "hit": float(tp["hit"]),
    "mean_ask": float(tp["ask"]),
    "edge_pp": float(tp["edge_vs_ask_pp"]),
    "edge_ci_game": [float(tp["edge_ci95_pp"][0]), float(tp["edge_ci95_pp"][1])],
    "edge_ci_date": None,
    "fee_roi_pct": float(tp["roi_pp"]),
    "roi_ci_game": [float(tp["roi_ci95_pp"][0]), float(tp["roi_ci95_pp"][1])],
    "roi_ci_date": None,
    "p_edge_gt0_one_sided": p_tp,
    "clustering": "game-clustered CI from parent threep study; narrow alt slice; date CI unavailable",
}
cal_slices.append(threep_slice)

# Multiplicity across computed calibration slices (skip rows missing p).
pvals = [s.get("p_edge_gt0_one_sided") for s in cal_slices]
valid_idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
q_bh, p_holm = bh_holm([pvals[i] for i in valid_idx])
for idx, qv, hv in zip(valid_idx, q_bh, p_holm):
    cal_slices[idx]["q_edge_BH"] = float(qv)
    cal_slices[idx]["p_edge_Holm"] = float(hv)

# ---------------------------------------------------------------------------
# 3. Ticket structures
# ---------------------------------------------------------------------------
struct_defs = [
    # name, category, n_legs, posted_mult target
    ("single_1", "single", 1, 1.0 / 0.90),
    ("short_2", "short", 2, 3.0),
    ("short_3", "short", 3, 6.0),
    ("short_5", "short", 5, 20.0),
    ("medium_10", "medium", 10, 50.0),
    ("medium_15", "medium", 15, 100.0),
    ("medium_25", "medium", 25, 250.0),
    ("long_40_250x", "longshot", 40, 250.0),
    ("long_40_500x", "longshot", 40, 500.0),
    ("long_50_500x", "longshot", 50, 500.0),
    ("long_60_750x", "longshot", 60, 750.0),
    ("long_70_1000x", "longshot", 70, 1000.0),
]
structures = []
for name, cat, n, mp in struct_defs:
    a = mp ** (-1.0 / n)
    if name == "single_1":
        h_post = 1.0
        h_dec = 1.0
        h_pre = 1.0
        h_ci_post = [1.0, 1.0]
        h_ci_dec = [1.0, 1.0]
    else:
        h_post = predict_h(beta_post, n, mp)
        h_dec = predict_h(beta_dec, n, mp)
        h_pre = predict_h(beta_pre, n, mp)
        preds_post = np.array(
            [predict_h(b, n, mp) for b in boot_beta_post]
        )
        preds_dec = np.array(
            [predict_h(b, n, mp) for b in boot_beta_dec]
        )
        h_ci_post = pct_ci(preds_post)
        h_ci_dec = pct_ci(preds_dec)
    c0 = 1.0 / mp  # product of leg asks = fair ticket price before fee/haircut
    fee = FEE_COEF * c0 * (1.0 - c0)
    cost_pre_haircut = c0 + fee
    M_eff_post = h_post / cost_pre_haircut
    structures.append(
        {
            "name": name,
            "category": cat,
            "n_legs": n,
            "posted_mult": mp,
            "ask": a,
            "fair_ticket_price_c0": c0,
            "ticket_fee_per_dollar_payout": fee,
            "fee_share_of_pre_haircut_cost": fee / (c0 + fee),
            "h_pre_post": h_post,
            "h_pre_dec_all": h_dec,
            "h_pre_pre_rule": h_pre,
            "h_pre_post_ci95_date": h_ci_post,
            "h_pre_dec_all_ci95_date": h_ci_dec,
            "M_eff_post": M_eff_post,
            "cost_per_dollar_payout_post": 1.0 / M_eff_post,
            "allin_fill_fair_post_equivalent": h_post / (1.0 + FEE_COEF * (1.0 - c0)),
        }
    )

# Add Dabble 16-leg Hedge structure (payout shape scaled to observed adjusted 500x slip).
with open(os.path.join(BASE, "dabble_hedge_ev_results.json")) as f:
    dabble = json.load(f)
dab_table = {int(k): float(v) for k, v in dabble["payout_tables"]["hedge_16_by_hits"].items()}
DABBLE_SCALE = 0.05  # observed adjusted 500x / table 10000x
DABBLE_BASE_P = 0.635  # recent graded leg hit rate / calibrated p ~63.5%
dab_pay = np.zeros(17, float)
for h, mult in dab_table.items():
    dab_pay[h] = mult * DABBLE_SCALE
DABBLE_FEE = 0.0

# ---------------------------------------------------------------------------
# 4. Analytical break-even hurdles
# ---------------------------------------------------------------------------
def breakeven_edge_for_structure(st, uplift, h_pre):
    n = st["n_legs"]
    a = st["ask"]
    c0 = st["fair_ticket_price_c0"]
    h = max(0.01, h_pre)
    M = h / (c0 * (1.0 + FEE_COEF * (1.0 - c0)))
    def f(e):
        p = min(0.999999, max(0.000001, a + e))
        return uplift * (p ** n) * M - 1.0
    lo = -min(a - 0.0005, 0.20)
    hi = min(1.0 - a - 0.0005, 0.50)
    if hi <= lo:
        return float("nan")
    if f(lo) >= 0:
        return float(lo * 100.0)
    if f(hi) < 0:
        return float("nan")
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) >= 0:
            hi = mid
        else:
            lo = mid
    return float(0.5 * (lo + hi) * 100.0)


break_even = []
for st in structures:
    row = {
        "name": st["name"],
        "category": st["category"],
        "n_legs": st["n_legs"],
        "posted_mult": st["posted_mult"],
        "ask": st["ask"],
        "h_pre_post": st["h_pre_post"],
        "h_pre_dec_all": st["h_pre_dec_all"],
        "M_eff_post": st["M_eff_post"],
    }
    for lbl, h in [
        ("post", st["h_pre_post"]),
        ("dec", st["h_pre_dec_all"]),
        ("none_h1", 1.0),
    ]:
        row[f"breakeven_edge_pp_u1_{lbl}"] = breakeven_edge_for_structure(st, 1.0, h)
        # A 1-leg ticket has no intra-ticket correlation uplift; keep all uplift columns equal.
        u15 = 1.0 if st["n_legs"] == 1 else 1.15
        u30 = 1.0 if st["n_legs"] == 1 else 1.30
        row[f"breakeven_edge_pp_u115_{lbl}"] = breakeven_edge_for_structure(st, u15, h)
        row[f"breakeven_edge_pp_u130_{lbl}"] = breakeven_edge_for_structure(st, u30, h)
    c0 = st["fair_ticket_price_c0"]
    M_post = st["M_eff_post"]
    # correlation multiplier needed at zero edge to reach EV=1
    q0 = st["ask"] ** st["n_legs"]
    if st["n_legs"] == 1:
        row["needed_corr_uplift_zero_edge_post"] = None
        row["needed_corr_uplift_zero_edge_none"] = None
    else:
        row["needed_corr_uplift_zero_edge_post"] = float(1.0 / (q0 * M_post)) if q0 * M_post > 0 else float("inf")
        row["needed_corr_uplift_zero_edge_none"] = float(
            1.0 / (q0 * (1.0 / (c0 * (1.0 + FEE_COEF * (1.0 - c0)))))
        )
    row["ev_at_measured_edge_minus1pp_u1"] = float(
        (st["ask"] - 0.01) ** st["n_legs"] * M_post - 1.0
    )
    u30_eff = 1.0 if st["n_legs"] == 1 else 1.30
    row["ev_at_zero_edge_u130"] = float(min(1.0, u30_eff * q0) * M_post - 1.0)
    break_even.append(row)

# Dabble analytical break-even probabilities (Gauss-Hermite one-factor copula).
from scipy.special import ndtr, ndtri
from scipy.stats import binom

GH_X, GH_W = np.polynomial.hermite.hermgauss(80)
GH_Z = math.sqrt(2.0) * GH_X
GH_W = GH_W / math.sqrt(math.pi)


def dabble_hit_probs(p, uplift=1.0):
    p = float(min(0.999, max(0.001, p)))
    if abs(uplift - 1.0) < 1e-12:
        return binom.pmf(np.arange(17), 16, p), 0.0
    target = min(0.999999, uplift * (p ** 16))
    t = ndtri(1.0 - p)

    def probs_for_rho(rho):
        if rho <= 1e-12:
            return binom.pmf(np.arange(17), 16, p)
        rho = min(rho, 0.9995)
        cond_p = 1.0 - ndtr((t - math.sqrt(rho) * GH_Z) / math.sqrt(1.0 - rho))
        cond_p = np.clip(cond_p, 1e-9, 1.0 - 1e-9)
        out = np.zeros(17)
        for z_w, pc in zip(GH_W, cond_p):
            out += z_w * binom.pmf(np.arange(17), 16, pc)
        return out

    lo, hi = 0.0, 0.999
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if probs_for_rho(mid)[16] < target:
            lo = mid
        else:
            hi = mid
    rho = 0.5 * (lo + hi)
    return probs_for_rho(rho), rho


def dabble_breakeven_p(uplift):
    lo, hi = 0.30, 0.95
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        pr, _ = dabble_hit_probs(mid, uplift)
        ev = float(np.dot(pr, dab_pay))
        if ev < 1.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


dab_breakeven = {}
for u in UPLIFTS:
    pstar = dabble_breakeven_p(u)
    dab_breakeven[f"u{u:.2f}"] = {
        "p_star": float(pstar),
        "edge_pp_vs_base_p": float((pstar - DABBLE_BASE_P) * 100.0),
    }
dab_breakeven["scale"] = DABBLE_SCALE
dab_breakeven["base_p"] = DABBLE_BASE_P
dab_breakeven["pay_table_scaled"] = {str(h): float(dab_pay[h]) for h in range(10, 17)}
# needed correlation uplift at base p=0.635
dab_ev0 = float(np.dot(dabble_hit_probs(DABBLE_BASE_P, 1.0)[0], dab_pay))
dab_breakeven["ev_at_base_p_u1"] = dab_ev0
# parent study reference break-evens
dab_breakeven["parent_scale_breakeven_p"] = {
    "scale_1": float(dabble["break_even"]["hedge16_table"]),
    "scale_0.7": float(dabble["break_even"]["hedge16_anchor_0_7"]),
    "scale_0.05": float(dabble["adjusted_slip_scaling"]["scale_break_even_p_equal_independent"]["scale_0.05"]),
}

# ---------------------------------------------------------------------------
# 5. Monte Carlo + analytical compounding grid (10,000 paths, 365 slates)
# ---------------------------------------------------------------------------
print("Running Monte Carlo grid...")
t_start = time.time()
U_RAND = RNG.random((N_SLATES, N_PATHS), dtype=np.float32)
t_rows = np.arange(1, N_SLATES + 1, dtype=np.float32)[:, None]
paths_idx = np.arange(N_PATHS)

FLAT = "flat_1"
KELLY_MAP = {"kelly_1_4": 0.25, "kelly_1_2": 0.5, "kelly_1": 1.0}
BOLD_F = 0.25


def normal_ci(mean, se):
    return [float(mean - 1.96 * se), float(mean + 1.96 * se)]


def prob_ci(p, n=N_PATHS):
    se = math.sqrt(max(0.0, p * (1.0 - p)) / n)
    return [float(max(0.0, p - 1.96 * se)), float(min(1.0, p + 1.96 * se))]


cells = []


def append_cell(st, edge, uplift, B0, sizing, q, M, extra=None):
    d = {
        "structure": st["name"],
        "n_legs": st["n_legs"],
        "posted_mult": st["posted_mult"],
        "corr_uplift": uplift,
        "edge_pp": edge,
        "bankroll_start": B0,
        "sizing": sizing,
        "q_true": float(q),
        "M_eff": float(M),
    }
    if extra:
        d.update(extra)
    cells.append(d)


def sb_sim_straight(st, edge, uplift, q, M):
    """Simulate all sizing/bankroll cells for one straight ticket regime."""
    # ---------- Flat $1 ----------
    wins = (U_RAND < q)
    if q <= 0:
        W = np.zeros((N_SLATES, N_PATHS), dtype=np.int16)
    else:
        W = np.cumsum(wins, axis=0, dtype=np.int16)
    G = W.astype(np.float32) * np.float32(M) - t_rows
    for B0 in BANKROLLS:
        B_path = np.float32(B0) + G
        ruin_mask = B_path < 1.0
        has_ruin = ruin_mask.any(axis=0)
        ruin_idx = np.argmax(ruin_mask, axis=0)  # 0 if no ruin; handled below
        valid = (~has_ruin[None, :]) | (t_rows <= ruin_idx[None, :])
        B_for_max = np.where(valid, B_path, -np.inf)
        max_B = B_for_max.max(axis=0)
        final_B = np.where(
            has_ruin,
            np.take_along_axis(B_path, ruin_idx[None, :], axis=0)[0],
            B_path[-1],
        )
        log_change = np.log(np.maximum(final_B, 0.01).astype(np.float64) / B0)
        g = float(log_change.mean() / N_SLATES)
        g_se = float(log_change.std(ddof=1) / math.sqrt(N_PATHS) / N_SLATES)
        ruin = float(has_ruin.mean())
        reach = {
            k: float((max_B >= targ).mean())
            for k, targ in [
                ("reach_10x", 10.0 * B0),
                ("reach_100x", 100.0 * B0),
                ("reach_1000x", 1000.0 * B0),
                ("reach_1m", 1_000_000.0),
            ]
        }
        append_cell(
            st, edge, uplift, B0, FLAT, q, M,
            {
                "g": g,
                "g_se": g_se,
                "g_ci95": normal_ci(g, g_se),
                "ruin": ruin,
                "ruin_ci95": prob_ci(ruin),
                **reach,
                "reach_1m_ci95": prob_ci(reach["reach_1m"]),
                "max_median": float(np.median(max_B)),
            },
        )
    # ---------- Proportional sizing ----------
    ev = q * M
    kelly_f = max(0.0, (ev - 1.0) / (M - 1.0)) if M > 1.0 else 0.0
    kelly_f = min(kelly_f, 0.95)
    f_list = []
    if kelly_f > 0:
        for s in ["kelly_1_4", "kelly_1_2", "kelly_1"]:
            f_list.append((s, min(0.95, KELLY_MAP[s] * kelly_f)))
    else:
        for s in ["kelly_1_4", "kelly_1_2", "kelly_1"]:
            f_list.append((s, 0.0))
    f_list.append(("bold_25", BOLD_F))
    for sizing, f in f_list:
        if f <= 0.0:
            for B0 in BANKROLLS:
                reach0 = {"reach_10x": 0.0, "reach_100x": 0.0, "reach_1000x": 0.0, "reach_1m": 0.0}
                append_cell(
                    st, edge, uplift, B0, sizing, q, M,
                    {
                        "g": 0.0,
                        "g_se": 0.0,
                        "g_ci95": [0.0, 0.0],
                        "ruin": 0.0,
                        "ruin_ci95": [0.0, 0.0],
                        **reach0,
                        "reach_1m_ci95": [0.0, 0.0],
                        "max_median": float(B0),
                        "kelly_fraction": float(kelly_f),
                        "stake_fraction": 0.0,
                    },
                )
            continue
        log_u = math.log(1.0 + f * (M - 1.0))
        log_d = math.log(1.0 - f)
        log_gain = W.astype(np.float32) * np.float32(log_u - log_d) + t_rows * np.float32(log_d)
        for B0 in BANKROLLS:
            thresh = math.log(1.0 / B0)
            ruin_mask = log_gain < thresh
            has_ruin = ruin_mask.any(axis=0)
            ruin_idx = np.argmax(ruin_mask, axis=0)
            valid = (~has_ruin[None, :]) | (t_rows <= ruin_idx[None, :])
            lg_for_max = np.where(valid, log_gain, -np.inf)
            max_lg = lg_for_max.max(axis=0)
            term_lg = np.where(
                has_ruin,
                np.take_along_axis(log_gain, ruin_idx[None, :], axis=0)[0],
                log_gain[-1],
            )
            g = float(term_lg.mean() / N_SLATES)
            g_se = float(term_lg.std(ddof=1) / math.sqrt(N_PATHS) / N_SLATES)
            ruin = float(has_ruin.mean())
            reach = {
                "reach_10x": float((max_lg >= math.log(10.0)).mean()),
                "reach_100x": float((max_lg >= math.log(100.0)).mean()),
                "reach_1000x": float((max_lg >= math.log(1000.0)).mean()),
                "reach_1m": float((max_lg >= math.log(1_000_000.0 / B0)).mean()),
            }
            append_cell(
                st, edge, uplift, B0, sizing, q, M,
                {
                    "g": g,
                    "g_se": g_se,
                    "g_ci95": normal_ci(g, g_se),
                    "ruin": ruin,
                    "ruin_ci95": prob_ci(ruin),
                    **reach,
                    "reach_1m_ci95": prob_ci(reach["reach_1m"]),
                    "max_median": float(B0 * math.exp(np.median(max_lg))),
                    "kelly_fraction": float(kelly_f),
                    "stake_fraction": float(f),
                },
            )


# Straight structures grid
for st in structures:
    for edge in EDGES:
        p_leg = min(0.999, max(0.001, st["ask"] + edge / 100.0))
        for uplift in UPLIFTS:
            u_eff = 1.0 if st["n_legs"] == 1 else uplift
            q = min(1.0, u_eff * (p_leg ** st["n_legs"]))
            M = st["M_eff_post"]
            sb_sim_straight(st, edge, uplift, q, M)
    print(f"  done {st['name']} ({time.time() - t_start:.1f}s)")

# Dabble structure grid
dab_struct = {
    "name": "dabble16_hedge_500x",
    "category": "dabble_hedge",
    "n_legs": 16,
    "posted_mult": 1.0 / DABBLE_SCALE,  # effective max multiplier 500x
    "ask": DABBLE_BASE_P,
}
# cache hit probability distributions
dab_probs_cache = {}
for edge in EDGES:
    p_leg = min(0.999, max(0.001, DABBLE_BASE_P + edge / 100.0))
    for uplift in UPLIFTS:
        key = (round(p_leg, 8), uplift)
        if key not in dab_probs_cache:
            dab_probs_cache[key] = dabble_hit_probs(p_leg, uplift)
        pr, rho = dab_probs_cache[key]
        cdf = np.cumsum(pr)
        cdf[-1] = 1.0
        # categorical hit counts using the shared uniforms
        H = np.searchsorted(cdf, U_RAND, side="right").astype(np.int8)
        H = np.clip(H, 0, 16)
        pay = dab_pay[H].astype(np.float32)
        ev_gross = float(np.dot(pr, dab_pay))
        # Flat $1
        for B0 in BANKROLLS:
            B = np.full(N_PATHS, float(B0), dtype=np.float32)
            active = np.ones(N_PATHS, dtype=bool)
            max_B = B.copy()
            for t in range(N_SLATES):
                B_new = B + (pay[t] - 1.0)
                B = np.where(active, B_new, B)
                max_B = np.maximum(max_B, B)
                newly = active & (B < 1.0)
                active &= ~newly
            log_change = np.log(np.maximum(B, 0.01).astype(np.float64) / B0)
            g = float(log_change.mean() / N_SLATES)
            g_se = float(log_change.std(ddof=1) / math.sqrt(N_PATHS) / N_SLATES)
            ruin = float((~active).mean())
            reach = {
                "reach_10x": float((max_B >= 10.0 * B0).mean()),
                "reach_100x": float((max_B >= 100.0 * B0).mean()),
                "reach_1000x": float((max_B >= 1000.0 * B0).mean()),
                "reach_1m": float((max_B >= 1_000_000.0).mean()),
            }
            append_cell(
                dab_struct, edge, uplift, B0, FLAT, 1.0, ev_gross,
                {
                    "g": g,
                    "g_se": g_se,
                    "g_ci95": normal_ci(g, g_se),
                    "ruin": ruin,
                    "ruin_ci95": prob_ci(ruin),
                    **reach,
                    "reach_1m_ci95": prob_ci(reach["reach_1m"]),
                    "max_median": float(np.median(max_B)),
                    "dabble_copula_rho": float(rho),
                    "dabble_ev_gross": ev_gross,
                    "dabble_p_leg": float(p_leg),
                },
            )
        # Kelly optimal fraction for this discrete payout
        deriv0 = float(np.sum(pr * (dab_pay - 1.0)))
        if deriv0 <= 0.0:
            f_opt = 0.0
        else:
            lo, hi = 0.0, 0.999
            for _ in range(70):
                mid = 0.5 * (lo + hi)
                der = float(np.sum(pr * (dab_pay - 1.0) / (1.0 + mid * (dab_pay - 1.0))))
                if der > 0:
                    lo = mid
                else:
                    hi = mid
            f_opt = 0.5 * (lo + hi)
        f_list = [(s, min(0.95, KELLY_MAP[s] * f_opt)) for s in ["kelly_1_4", "kelly_1_2", "kelly_1"]]
        f_list.append(("bold_25", BOLD_F))
        for sizing, f in f_list:
            if f <= 0.0:
                for B0 in BANKROLLS:
                    reach0 = {"reach_10x": 0.0, "reach_100x": 0.0, "reach_1000x": 0.0, "reach_1m": 0.0}
                    append_cell(
                        dab_struct, edge, uplift, B0, sizing, 1.0, ev_gross,
                        {
                            "g": 0.0, "g_se": 0.0, "g_ci95": [0.0, 0.0],
                            "ruin": 0.0, "ruin_ci95": [0.0, 0.0],
                            **reach0, "reach_1m_ci95": [0.0, 0.0],
                            "max_median": float(B0),
                            "kelly_fraction": float(f_opt),
                            "stake_fraction": 0.0,
                            "dabble_copula_rho": float(rho),
                            "dabble_ev_gross": ev_gross,
                            "dabble_p_leg": float(p_leg),
                        },
                    )
                continue
            factors = 1.0 + f * (pay - 1.0)
            factors = np.maximum(factors, 1e-6)
            log_gain = np.cumsum(np.log(factors.astype(np.float64)), axis=0)
            for B0 in BANKROLLS:
                thresh = math.log(1.0 / B0)
                ruin_mask = log_gain < thresh
                has_ruin = ruin_mask.any(axis=0)
                ruin_idx = np.argmax(ruin_mask, axis=0)
                valid = (~has_ruin[None, :]) | (np.arange(1, N_SLATES + 1)[:, None] <= ruin_idx[None, :])
                lg_for_max = np.where(valid, log_gain, -np.inf)
                max_lg = lg_for_max.max(axis=0)
                term_lg = np.where(
                    has_ruin,
                    np.take_along_axis(log_gain, ruin_idx[None, :], axis=0)[0],
                    log_gain[-1],
                )
                g = float(term_lg.mean() / N_SLATES)
                g_se = float(term_lg.std(ddof=1) / math.sqrt(N_PATHS) / N_SLATES)
                ruin = float(has_ruin.mean())
                reach = {
                    "reach_10x": float((max_lg >= math.log(10.0)).mean()),
                    "reach_100x": float((max_lg >= math.log(100.0)).mean()),
                    "reach_1000x": float((max_lg >= math.log(1000.0)).mean()),
                    "reach_1m": float((max_lg >= math.log(1_000_000.0 / B0)).mean()),
                }
                append_cell(
                    dab_struct, edge, uplift, B0, sizing, 1.0, ev_gross,
                    {
                        "g": g,
                        "g_se": g_se,
                        "g_ci95": normal_ci(g, g_se),
                        "ruin": ruin,
                        "ruin_ci95": prob_ci(ruin),
                        **reach,
                        "reach_1m_ci95": prob_ci(reach["reach_1m"]),
                        "max_median": float(B0 * math.exp(np.median(max_lg))),
                        "kelly_fraction": float(f_opt),
                        "stake_fraction": float(f),
                        "dabble_copula_rho": float(rho),
                        "dabble_ev_gross": ev_gross,
                        "dabble_p_leg": float(p_leg),
                    },
                )
print(f"  done dabble16_hedge_500x ({time.time() - t_start:.1f}s), total cells={len(cells)}")

# ---------------------------------------------------------------------------
# 6. Multiplicity on simulation zero-edge viability (flat $1, $100 start)
# ---------------------------------------------------------------------------
sim_tests = []
for st in list(structures) + [dab_struct]:
    c = next(
        (
            x for x in cells
            if x["structure"] == st["name"]
            and x["edge_pp"] == 0.0
            and x["corr_uplift"] == 1.0
            and x["bankroll_start"] == 100.0
            and x["sizing"] == FLAT
        ),
        None,
    )
    if c is not None:
        se = c["g_se"]
        z = c["g"] / se if se > 0 else (-1e9 if c["g"] < 0 else 1e9)
        p = float(1.0 - ND.cdf(z))
        sim_tests.append({"structure": st["name"], "g": c["g"], "g_se": se, "p_g_gt0_flat100": p})
if sim_tests:
    q_sim, h_sim = bh_holm([t["p_g_gt0_flat100"] for t in sim_tests])
    for t, qv, hv in zip(sim_tests, q_sim, h_sim):
        t["q_BH"] = qv
        t["p_Holm"] = hv

# ---------------------------------------------------------------------------
# 7. Headline extracts and JSON
# ---------------------------------------------------------------------------
def find_cell(struct_name, edge, uplift, B0, sizing):
    for c in cells:
        if (
            c["structure"] == struct_name
            and c["edge_pp"] == edge
            and c["corr_uplift"] == uplift
            and c["bankroll_start"] == B0
            and c["sizing"] == sizing
        ):
            return c
    return None


headline_regimes = []
# Representative set across structures/sizing/bankrolls for report tables
headline_keys = []
for st in structures:
    for edge in [-1.0, 0.0, 2.0, 5.0]:
        for uplift in [1.0, 1.3]:
            for B0 in [10.0, 100.0, 1000.0]:
                for sizing in ["flat_1", "kelly_1_4", "kelly_1_2", "kelly_1", "bold_25"]:
                    # keep JSON compact: only zero/realistic and +2pp for key sizings/bankrolls
                    if (edge in [-1.0, 0.0] and sizing in ["flat_1", "kelly_1_4", "bold_25"]) or (
                        edge in [2.0, 5.0] and sizing in ["flat_1", "kelly_1_4", "kelly_1"] and B0 in [100.0, 1000.0]
                    ):
                        c = find_cell(st["name"], edge, uplift, B0, sizing)
                        if c:
                            headline_regimes.append(c)
for edge in [-1.0, 0.0, 2.0, 5.0]:
    for uplift in [1.0, 1.3]:
        for B0 in [10.0, 100.0, 1000.0]:
            for sizing in SIZINGS:
                if (edge in [-1.0, 0.0]) or (sizing in ["flat_1", "kelly_1_4", "kelly_1"] and B0 == 100.0):
                    c = find_cell("dabble16_hedge_500x", edge, uplift, B0, sizing)
                    if c:
                        headline_regimes.append(c)

# Best positive-g cells at realistic edges and at any positive edge
nonzero_pos = [c for c in cells if c["edge_pp"] <= 0.0 and c["g"] > 0]
all_pos_counts = {}
for st in list(structures) + [dab_struct]:
    sub = [c for c in cells if c["structure"] == st["name"]]
    all_pos_counts[st["name"]] = int(sum(1 for c in sub if c["g"] > 0))

grid_summary = {
    "n_paths": N_PATHS,
    "n_slates": N_SLATES,
    "seed": SEED,
    "n_cells": len(cells),
    "edges_swept_pp": EDGES,
    "uplifts_swept": UPLIFTS,
    "bankrolls_swept": BANKROLLS,
    "sizings_swept": SIZINGS,
    "positive_g_cells_at_edge_le_0": len(nonzero_pos),
    "positive_g_cells_by_structure": all_pos_counts,
    "sim_zero_edge_viability_tests_flat100": sim_tests,
    "sim_zero_edge_BH_survivors": int(sum(1 for t in sim_tests if t.get("q_BH", 1.0) < 0.05)),
}

summary = {
    "meta": {
        "study": "FBQ-012 Bankroll compounding frontier",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "n_paths": N_PATHS,
        "n_slates": N_SLATES,
        "fee_formula": "fee_per_contract = 0.07*p*(1-p); ticket fee = 0.07*c0*(1-c0), c0=product(leg asks)",
        "rfq_haircut_definition": "h_pre = fill_fair_a_prefee = prefee all-in multiple / posted multiple; all-in cost = (c0+fee)/h_pre",
        "walk_forward_discipline": "Calibration uses only held-out seasons and Dec 2026 forward data; NCAAB FWD Dec 1-16; Nov 28-29 and NOV split excluded from fitting/scoring.",
        "validation_note": "No historical calibration data were used to fit the simulator except empirical haircut regression and forward OOS edges; parent studies supplied held-out season results.",
    },
    "rfq_haircut": rfq_summary,
    "calibration_surfaces": {
        "ncaab_forward_actual_ask": ncaab_forward_slices,
        "excluded_both_side_scored_files": "fs_parlay_scored_ncaab.parquet and fs_parlay_scored_nhl.parquet contain both sides (YES/NO) of each market; averaging both sides forces 50% hit and only measures vig/fee. Excluded from edge calibration.",
        "nhl_walkforward_all_seasons_aggregate": nhl_fwd_all_seasons,
        "nhl_forward_2026_27_aggregate": nhl_fwd_summary,
        "nba_forward_actual_ask": nba_forward_slices,
        "threep_real_ncaab_alt": threep_slice,
        "all_slices_with_multiplicity": cal_slices,
        "bh_holm_family_size": len(valid_idx),
        "bh_holm_positive_edge_survivors_q05": [
            s["label"] for s in cal_slices if s.get("q_edge_BH", 1.0) < 0.05 and s.get("edge_pp", 0) > 0
        ],
        "bh_holm_negative_edge_survivors_q05": [
            s["label"] for s in cal_slices if s.get("q_edge_BH", 1.0) < 0.05 and s.get("edge_pp", 0) < 0
        ],
    },
    "structures": structures,
    "dabble16_hedge": {
        "scale_of_table": DABBLE_SCALE,
        "base_p": DABBLE_BASE_P,
        "fee": 0.0,
        "payout_table_scaled": {str(h): float(dab_pay[h]) for h in range(17)},
        "break_even": dab_breakeven,
    },
    "break_even_hurdles": break_even,
    "grid_summary": grid_summary,
    "headline_regimes": headline_regimes,
    "cells": cells,
    "verdict": {
        "short": "NO VERIFIED COMPOUNDING EDGE at measured OOS per-leg edges; arithmetic hurdles are explicit and steep for 250x-1000x tickets.",
        "confidence": "High confidence in the arithmetic break-even/haircut model given inputs; low confidence that any current model clears those hurdles out of sample.",
    },
}

print("Writing JSON...")
with open(OUT_JSON, "w") as f:
    json.dump(summary, f, indent=1)
print(f"Wrote {OUT_JSON} ({os.path.getsize(OUT_JSON)/1e6:.2f} MB) in {time.time()-t_start:.1f}s")

# concise console summary
print("\n=== RFQ haircut summary ===")
print("Dec all all-in median", rfq_summary["allin_fill_fair_dec"]["median"], "CI", rfq_summary["allin_fill_fair_dec"]["ci95_date"])
print("Post all-in median", rfq_summary["allin_fill_fair_post"]["median"], "CI", rfq_summary["allin_fill_fair_post"]["ci95_date"])
print("\n=== Break-even edges (post-rule h_pre) ===")
for r in break_even:
    cc = r['needed_corr_uplift_zero_edge_post']
    cc_txt = "n/a" if cc is None else f"{cc:.2f}x"
    print(f"{r['name']:15s} n={r['n_legs']:2d} a={r['ask']:.3f} h={r['h_pre_post']:.3f} M_eff={r['M_eff_post']:.1f} "
          f"be_u1={r['breakeven_edge_pp_u1_post']:+.2f}pp be_u115={r['breakeven_edge_pp_u115_post']:+.2f}pp "
          f"be_u130={r['breakeven_edge_pp_u130_post']:+.2f}pp corr_need0={cc_txt}")
print("Dabble BE", dab_breakeven["u1.00"], dab_breakeven["u1.15"], dab_breakeven["u1.30"])
print("\n=== Calibration positive BH survivors ===", summary["calibration_surfaces"]["bh_holm_positive_edge_survivors_q05"])
print("Negative BH survivors:", len(summary["calibration_surfaces"]["bh_holm_negative_edge_survivors_q05"]))
print("Zero-edge sim BH survivors:", grid_summary["sim_zero_edge_BH_survivors"], "positive-g cells edge<=0:", len(nonzero_pos))
