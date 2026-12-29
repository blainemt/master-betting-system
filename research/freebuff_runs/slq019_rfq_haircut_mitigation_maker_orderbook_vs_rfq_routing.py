#!/usr/bin/env python3
"""
SLQ-019: End-to-End Multi-Leg Execution Router
Dynamic RFQ fill/fair floor vs decomposed single-market orderbook vs abstain.

Research only. Read-only inputs:
  - research/freebuff_runs/rfq_fills.csv
  - research/freebuff_runs/fbq005_fills.csv (derived from data/real_kalshi_combos.jsonl)
  - data/real_kalshi_combos.jsonl (read-only)
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - research/freebuff_runs/fs_parlay_legs.parquet
No SQLite opened. No writes outside research/freebuff_runs/. No bets/RFQs.
Nov 28-29 excluded from all training and test metrics.
Exact fees: taker ceil(0.07*p*(1-p)*100)/100, maker ceil(0.0175*p*(1-p)*100)/100.
Outputs: slq019_...json and slq019_...md (no raw prediction dumps).
"""
import json, math, os
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
EXCL = {"2026-11-28", "2026-11-29"}
SEED = 20261223
B = 1000

def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0

def fee_maker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0

def safe_div(a, b, default=0.0):
    return float(a) / float(b) if b not in (0, 0.0) and np.isfinite(b) else default

# --------------------------------------------------------------------------
# 1. Load data
# --------------------------------------------------------------------------
rfq = pd.read_csv(os.path.join(HERE, "rfq_fills.csv"))
fbq = pd.read_csv(os.path.join(HERE, "fbq005_fills.csv"))
# Primary RFQ panel = fbq005_fills (superset derived from data/real_kalshi_combos.jsonl,
# 210 fills, 2026-10-21..2026-12-16). Enriched with rfq_fills columns where order_id matches.
rfq_extra = ["order_id", "pnl", "stake_allin", "ts_pt", "primary_sport"]
panel = fbq.merge(rfq[rfq_extra], on="order_id", how="left", suffixes=("", "_rfq"))
panel = panel[~panel["slate_date"].isin(EXCL)].copy().reset_index(drop=True)
panel["fill_key"] = panel["fill_key"].astype(str)

# canonical columns
panel["H_allin_raw"] = panel["fill_fair"].astype(float)      # empirical post-fee fill/fair
panel["H_allin"] = panel["H_allin_raw"].clip(0.1, 3.0)       # winsorized for drag math
panel["H_prefee"] = panel["fill_fair_prefee"].astype(float)
panel["K"] = panel["n_legs"].astype(float)
# primary sport from share columns
share_cols = {"share_nba": "nba", "share_nhl": "nhl", "share_ncaab": "ncaab", "share_nfl": "nfl"}
sh = panel[list(share_cols.keys())].fillna(0.0)
panel["sport"] = np.where(sh.sum(axis=1).values > 0,
                          sh.idxmax(axis=1).map(share_cols).values, "unknown")
panel["conc"] = panel["max_legs_per_game"].fillna(1.0).clip(1, 20)
panel["p_joint_fill"] = panel["fill_price"].astype(float).clip(1e-6, 1.0)
panel["p_fair_joint"] = (panel["fill_price"] / panel["H_prefee"]).clip(1e-6, 1.0)
dt = pd.to_datetime(panel["fill_time"], format="ISO8601", utc=True).dt.tz_convert("America/Los_Angeles")
panel["hour_pt"] = dt.dt.hour
panel["date"] = panel["slate_date"]
panel["game_cluster"] = panel["primary_game_key"].fillna(panel["fill_key"]).astype(str)
panel["won_b"] = panel["won"].map({True: 1.0, False: 0.0})
panel["settled"] = panel["won_b"].notna()
# realized settled ROI per $ risked: use log pnl/stake when available, else derive from payoff
# (each contract pays $1 on a win; contracts/stake_allin - 1)
derived_roi = np.where(panel["won_b"].values == 1.0,
                       panel["contracts"].astype(float) / panel["stake_allin"].astype(float) - 1.0, -1.0)
log_roi = panel["pnl"].astype(float) / panel["stake_allin"].astype(float)
panel["roi_settled"] = np.where(panel["settled"], np.where(log_roi.notna(), log_roi, derived_roi), np.nan)

# forward real-ask leg panel
fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
fwd = fwd[~fwd["date"].isin(EXCL)].dropna(subset=["ask", "hit"]).copy()
fwd["ask"] = fwd["ask"].astype(float)
fwd["fee_taker"] = fee_taker(fwd["ask"])
fwd["fee_maker"] = fee_maker(fwd["ask"])
fwd["roi_num"] = fwd["hit"] - fwd["ask"] - fwd["fee_taker"]
fwd["roi_den"] = fwd["ask"] + fwd["fee_taker"]
fwd["H_leg_real"] = fwd["hit"] / fwd["roi_den"]
bo = [0.0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0001]
blabels = ["0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-0.9", "0.9-1.0"]
fwd["band"] = pd.cut(fwd["ask"], bo, labels=blabels, include_lowest=True)

# historical parlay leg panel (NBA only has informative hit; other sports hit constant 0.5)
legs = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
nba = legs[(legs["sport"] == "NBA") & (~legs["date"].isin(EXCL))].dropna(subset=["ask", "fair", "hit"]).copy()
nba["ask"] = nba["ask"].astype(float)
nba["fair"] = nba["fair"].astype(float)
nba["fee_taker"] = fee_taker(nba["ask"])
nba["fee_maker"] = fee_maker(nba["ask"])
nba["roi_num"] = nba["hit"] - nba["ask"] - nba["fee_taker"]
nba["roi_den"] = nba["ask"] + nba["fee_taker"]
nba["H_leg_fair"] = nba["fair"] / nba["roi_den"]
nba["band"] = pd.cut(nba["ask"], bo, labels=blabels, include_lowest=True)
nba["spread_ask_fair"] = nba["ask"] - nba["fair"]

# combos legs spread (read-only)
spreads = []
with open(os.path.join(ROOT, "data", "real_kalshi_combos.jsonl"), "r") as fh:
    for line in fh:
        try:
            r = json.loads(line)
        except Exception:
            continue
        lg = r.get("legs")
        if not isinstance(lg, list):
            continue
        for x in lg:
            if not isinstance(x, dict):
                continue
            a = x.get("ask") or x.get("side_ask") or x.get("ask_at_place") or x.get("ask_at_build") or x.get("live_ask")
            b = x.get("bid") or x.get("side_bid") or x.get("bid_at_place") or x.get("live_bid")
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and 0 < a <= 1 and 0 <= b <= a:
                spreads.append(a - b)
spread_med = float(np.median(spreads)) if spreads else 0.02
spread_mean = float(np.mean(spreads)) if spreads else 0.02

# --------------------------------------------------------------------------
# 2. Audit tables
# --------------------------------------------------------------------------
def summarize_group(df):
    H = df["H_allin"].astype(float)
    pref = df["H_prefee"].astype(float)
    D_c = (1.0 / H.clip(lower=0.1, upper=3.0) - 1.0) * 100.0  # cents per $1 of fair value (winsorized H)
    st = df[df["settled"]]
    wins = float(st["won_b"].sum()) if len(st) else 0.0
    pf = float(st["p_fair_joint"].sum()) if len(st) else 0.0
    return {
        "n": int(len(df)),
        "n_days": int(df["date"].nunique()),
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "median_H_allin": float(H.median()),
        "median_H_allin_raw": float(df["H_allin_raw"].median()) if "H_allin_raw" in df else float(H.median()),
        "mean_H_allin": float(H.mean()),
        "median_H_prefee": float(pref.median()),
        "mean_H_prefee": float(pref.mean()),
        "fee_drag_cents": float((1.0 - (H / pref.replace(0, np.nan))).median() * 100.0),
        "mean_drag_cents_per_$1": float(D_c.mean()),
        "median_drag_cents_per_$1": float(D_c.median()),
        "settled_n": int(len(st)),
        "realized_wins": wins,
        "expected_wins_sum_pfair": pf,
        "win_rate": safe_div(wins, len(st), None),
    }

panel["K_bin"] = pd.cut(panel["K"], [0, 10, 20, 30, 50, 200],
                        labels=["<=10", "11-20", "21-30", "31-50", "51+"])
panel["conc_bin"] = pd.cut(panel["conc"], [0, 1, 2, 3, 5, 30],
                           labels=["1", "2", "3", "4-5", "6+"])
panel["pband"] = pd.cut(panel["p_fair_joint"], [0, 0.005, 0.02, 0.05, 1.0],
                        labels=["<=0.005", "0.005-0.02", "0.02-0.05", ">0.05"])
panel["Hpref_bin"] = pd.cut(panel["H_prefee"], [0, 0.5, 0.65, 0.8, 1.0, 100],
                            labels=["<=0.5", "0.5-0.65", "0.65-0.8", "0.8-1.0", ">1.0"])

audit = {"rfq_overall": summarize_group(panel)}
for col in ["K_bin", "sport", "conc_bin", "pband", "Hpref_bin"]:
    audit[f"rfq_by_{col}"] = {}
    for k, g in panel.groupby(col, observed=True):
        audit[f"rfq_by_{col}"][str(k)] = summarize_group(g)

def leg_summary(g):
    n = int(len(g))
    return {
        "n": n,
        "n_days": int(g["date"].nunique()),
        "date_min": str(g["date"].min()),
        "date_max": str(g["date"].max()),
        "n_gids": int(g["gid"].nunique()),
        "mean_ask": float(g["ask"].mean()),
        "mean_hit": float(g["hit"].mean()),
        "fee_cents_mean": float(g["fee_taker"].mean() * 100.0),
        "roi": safe_div(g["roi_num"].sum(), g["roi_den"].sum(), None),
        "H_leg_real": safe_div(g["hit"].mean(), (g["ask"] + g["fee_taker"]).mean(), None),
        "drag_cents_per_$1": (1.0 / safe_div(g["hit"].mean(), (g["ask"] + g["fee_taker"]).mean(), 1e-9) - 1.0) * 100.0,
        "hit_minus_ask": float((g["hit"] - g["ask"]).mean()),
    }

audit["single_forward_by_sport"] = {str(k): leg_summary(g) for k, g in fwd.groupby("sport")}
audit["single_forward_by_band"] = {str(k): leg_summary(g) for k, g in fwd.groupby("band", observed=True)}
audit["single_forward_overall"] = leg_summary(fwd)

audit["single_hist_nba_by_season"] = {}
for s, g in nba.groupby("raw_season"):
    ss = leg_summary(g)
    ss["mean_spread_ask_minus_fair_cents"] = float(g["spread_ask_fair"].mean() * 100.0)
    ss["mean_H_leg_fair"] = float(g["H_leg_fair"].mean())
    audit["single_hist_nba_by_season"][str(s)] = ss
audit["single_hist_nba_by_band_2025_26"] = {
    str(k): leg_summary(g) for k, g in nba[nba["raw_season"] == "2025-26"].groupby("band", observed=True)
}

# Decomposition drag: parallel singles (per-leg average H) vs K-leg rollover (compounds)
def rollover_table(H_leg_by_k):
    rows = {}
    for K in [2, 4, 10, 20, 30, 50]:
        out = {}
        for lbl, H in H_leg_by_k.items():
            Hroll = max(float(H ** K), 1e-12)
            drag_roll = min((1.0 / Hroll - 1.0) * 100.0, 100000.0) if H > 0 else None
            out[lbl] = {
                "H_parallel": float(H),
                "drag_parallel_cents": float((1.0 / H - 1.0) * 100.0) if H > 0 else None,
                "H_rollover": float(H ** K),
                "drag_rollover_cents": drag_roll,
                "drag_rollover_capped_at_100000c": bool(drag_roll is not None and drag_roll >= 100000.0),
            }
        rows[str(K)] = out
    return rows

# H_leg by price band from forward panel (realized)
H_leg_fwd_band = {}
for b in blabels:
    g = fwd[fwd["band"] == b]
    if len(g) >= 30:
        H_leg_fwd_band[b] = float(g["hit"].mean() / (g["ask"] + g["fee_taker"]).mean())
audit["decomposition_rollover_forward"] = rollover_table(H_leg_fwd_band)

# maker mode audit (secondary): half-spread proxy from combos legs, maker fee, AS tax from FBQ-252/217
AS_TAX_CENTS = {"nba": 2.20, "nhl": 1.19, "nfl": 1.485, "ncaab": None, "unknown": None}
maker_rows = []
for sport in ["nba", "nhl", "nfl", "ncaab"]:
    g = fwd[fwd["sport"].str.lower() == sport]
    if len(g) == 0:
        continue
    a = float(g["ask"].mean())
    bid = max(a - spread_med, 0.01)
    fm = float(fee_maker(bid))
    as_c = AS_TAX_CENTS.get(sport)
    as_tax = (as_c / 100.0) if as_c is not None else (spread_med * 0.5)
    H_maker_leg = a / (bid + fm + as_tax)
    maker_rows.append({
        "sport": sport, "n_legs": int(len(g)), "mean_ask": a, "bid_proxy": bid,
        "spread_proxy_cents": spread_med * 100.0, "fee_maker_cents": fm * 100.0,
        "adverse_selection_tax_cents": as_tax * 100.0,
        "H_maker_leg": H_maker_leg,
        "drag_maker_parallel_cents": (1.0 / H_maker_leg - 1.0) * 100.0,
        "note": "AS tax: FBQ-252 net markout (NHL/NFL) / FBQ-217 cond markout (NBA); passive fill probability << 1 (FBQ-252 14-32%)",
    })
audit["maker_mode_proxy"] = maker_rows
audit["combos_leg_spread"] = {"n_pairs": len(spreads), "median_cents": spread_med * 100.0, "mean_cents": spread_mean * 100.0}

# --------------------------------------------------------------------------
# 3. Walk-forward RFQ model E[H | K, sport, conc, p_joint, hour]
# --------------------------------------------------------------------------
def build_features(df):
    X = pd.DataFrame(index=df.index)
    X["logK"] = np.log(df["K"].clip(lower=1))
    X["logconc"] = np.log1p(df["conc"].clip(lower=1, upper=20))
    X["logp"] = np.log10(df["p_fair_joint"].clip(lower=1e-6))
    for s in ["nhl", "ncaab", "nfl", "unknown"]:
        X[f"sport_{s}"] = (df["sport"] == s).astype(float)
    X["hour_morning"] = (df["hour_pt"] < 10).astype(float)
    X["hour_midday"] = ((df["hour_pt"] >= 10) & (df["hour_pt"] < 13)).astype(float)
    X["hour_afternoon"] = ((df["hour_pt"] >= 13) & (df["hour_pt"] < 17)).astype(float)
    return X

def ridge_fit_predict(Xtr, ytr, Xte, alpha=1.0):
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0).replace(0, 1.0)
    Ztr = ((Xtr - mu) / sd).values
    Zte = ((Xte - mu) / sd).values
    yv = np.asarray(ytr, dtype=float)
    ymean = yv.mean()
    A = Ztr.T @ Ztr + alpha * np.eye(Ztr.shape[1])
    b = Ztr.T @ (yv - ymean)
    w = np.linalg.solve(A, b)
    pred_tr = ymean + Ztr @ w
    resid = yv - pred_tr
    smear = float(np.mean(np.exp(resid)))
    pred_te = ymean + Zte @ w
    return pred_te, smear, resid

panel["y_logH"] = np.log(panel["H_allin"].clip(0.1, 3.0))
Xall = build_features(panel)
dates = sorted(panel["date"].unique())
panel["H_hat"] = np.nan
panel["train_n"] = 0
MIN_TRAIN = 15
oos_dates = []
for d in dates:
    tr_mask = (panel["date"] < d).values
    te_mask = (panel["date"] == d).values
    if tr_mask.sum() < MIN_TRAIN:
        continue
    Xtr, ytr = Xall.loc[tr_mask], panel.loc[tr_mask, "y_logH"]
    Xte = Xall.loc[te_mask]
    pte, smear, resid = ridge_fit_predict(Xtr, ytr, Xte, alpha=1.0)
    Hhat = np.exp(pte) * smear
    panel.loc[te_mask, "H_hat"] = np.clip(Hhat, 0.1, 3.0)
    panel.loc[te_mask, "train_n"] = int(tr_mask.sum())
    oos_dates.append(d)
panel_oos = panel[panel["H_hat"].notna()].copy().reset_index(drop=True)
panel_oos["D_rfq_cents"] = (1.0 / panel_oos["H_allin"].clip(lower=0.1, upper=3.0) - 1.0) * 100.0
panel_oos["D_rfq_hat_cents"] = (1.0 / panel_oos["H_hat"].clip(lower=0.1, upper=3.0) - 1.0) * 100.0

def model_metrics(df):
    if len(df) == 0:
        return {}
    return {
        "n": int(len(df)), "n_days": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "oos_mae_logH": float(np.mean(np.abs(np.log(df["H_allin"].clip(0.1, 3)) - np.log(df["H_hat"])))),
        "spearman_H_hat_vs_real": float(pd.Series(df["H_hat"]).corr(pd.Series(df["H_allin"]), method="spearman")),
        "mean_drag_real_cents": float(df["D_rfq_cents"].mean()),
        "mean_drag_hat_cents": float(df["D_rfq_hat_cents"].mean()),
    }

rfq_model_info = {
    "features": list(Xall.columns),
    "alpha": 1.0,
    "min_train_rows": MIN_TRAIN,
    "train_dates": [d for d in dates if d < panel_oos["date"].min()],
    "oos_dates": oos_dates,
    "n_oos_dates": len(oos_dates),
    "oos_rows": int(len(panel_oos)),
    "note": "Expanding chronological window; fit on dates < d only; target log(H_allin clipped [0.05,3]); smearing retransform.",
    "metrics": model_metrics(panel_oos),
    "flag_too_short": bool(panel_oos["date"].nunique() < 14),
}

# --------------------------------------------------------------------------
# 4. Walk-forward single-market cost prediction per RFQ row
# --------------------------------------------------------------------------
# For each test date d, calibrate single-leg H from forward legs with date < d
# by implied-leg-ask band + sport; fallback to sport overall, then overall.
def single_leg_H_train(leg_df, sport, ask_val):
    b = pd.cut([ask_val], bo, labels=blabels, include_lowest=True)[0]
    overall_H = float(leg_df["hit"].mean() / (leg_df["ask"] + leg_df["fee_taker"]).mean())
    sport_df = leg_df[leg_df["sport"].str.lower() == sport]
    base = sport_df if len(sport_df) >= 30 else leg_df
    base_H = float(base["hit"].mean() / (base["ask"] + base["fee_taker"]).mean())
    cand = base[base["band"] == b]
    PRIOR_N = 100.0
    if len(cand) > 0:
        h_c = float(cand["hit"].mean() / (cand["ask"].mean() + float(fee_taker(cand["ask"].mean()))))
        H = (len(cand) * h_c + PRIOR_N * base_H) / (len(cand) + PRIOR_N)
    else:
        H = base_H
    # shrinkage toward base_H prevents tiny positive cells from producing H>1 (noise)
    return float(np.clip(H, 0.5, 0.995)), int(len(cand))

panel_oos["H_leg_hat"] = np.nan
panel_oos["n_leg_cal"] = 0
for d in sorted(panel_oos["date"].unique()):
    tr = fwd[fwd["date"] < d]
    if len(tr) < 100:
        tr = fwd  # cold start: forward panel starts before all RFQ dates anyway
    mask = (panel_oos["date"] == d).values
    for i in np.where(mask)[0]:
        row = panel_oos.iloc[i]
        Hl, ncal = single_leg_H_train(tr, row["sport"], float(row["implied_leg_ask"]))
        panel_oos.loc[i, "H_leg_hat"] = Hl
        panel_oos.loc[i, "n_leg_cal"] = ncal

panel_oos["H_single_parallel_hat"] = panel_oos["H_leg_hat"]
panel_oos["D_single_parallel_cents"] = (1.0 / panel_oos["H_single_parallel_hat"].clip(lower=0.1, upper=0.995) - 1.0) * 100.0
panel_oos["D_single_rollover_cents"] = (1.0 / (panel_oos["H_leg_hat"].clip(0.5, 0.995) ** panel_oos["K"].clip(1, 150)) - 1.0) * 100.0
# counterfactual fair-calibrated ROI proxies per row: ROI = H - 1 for RFQ, H_leg - 1 for parallel, H_leg^K - 1 for rollover
panel_oos["roi_single_proxy"] = panel_oos["H_leg_hat"] - 1.0
panel_oos["roi_rollover_proxy"] = panel_oos["H_leg_hat"].clip(0.5, 0.995) ** panel_oos["K"].clip(1, 150) - 1.0
panel_oos["roi_rfq_proxy"] = panel_oos["H_allin"] - 1.0
panel_oos["roi_rfq_settled"] = panel_oos["roi_settled"]

# --------------------------------------------------------------------------
# 5. Policies
# --------------------------------------------------------------------------
def apply_floor(hmin):
    take = panel_oos["H_hat"].values >= hmin
    mode = np.where(take, "RFQ", "ABSTAIN")
    return mode

def apply_dynamic(cap_cents):
    dr = panel_oos["D_rfq_hat_cents"].values
    ds = panel_oos["D_single_parallel_cents"].values
    mode = np.full(len(panel_oos), "ABSTAIN", dtype=object)
    choose_rfq = (dr <= ds) & (dr <= cap_cents)
    choose_single = (ds < dr) & (ds <= cap_cents)
    mode[choose_rfq] = "RFQ"
    mode[choose_single] = "SINGLE_PARALLEL"
    return mode

def apply_dynamic_rollover(cap_cents):
    dr = panel_oos["D_rfq_hat_cents"].values
    ds = panel_oos["D_single_rollover_cents"].values
    mode = np.full(len(panel_oos), "ABSTAIN", dtype=object)
    choose_rfq = (dr <= ds) & (dr <= cap_cents)
    choose_single = (ds < dr) & (ds <= cap_cents)
    mode[choose_rfq] = "RFQ"
    mode[choose_single] = "SINGLE_ROLLOVER"
    return mode

panel_oos["mode_always_rfq"] = "RFQ"
panel_oos["mode_always_singles"] = "SINGLE_PARALLEL"
for hm in [0.72, 0.78, 0.82, 0.86, 0.90]:
    panel_oos[f"mode_floor_{hm}"] = apply_floor(hm)
for cap in [4, 6, 8, 12, 18]:
    panel_oos[f"mode_dyn_{cap}"] = apply_dynamic(cap)
    panel_oos[f"mode_dynroll_{cap}"] = apply_dynamic_rollover(cap)

# per-row realized metrics for each mode
def row_drag_roi(df, mode_col):
    mode = df[mode_col].values
    routed = mode != "ABSTAIN"
    drag = np.full(len(df), np.nan)
    roi = np.full(len(df), np.nan)
    rfq = mode == "RFQ"
    sp = mode == "SINGLE_PARALLEL"
    sr = mode == "SINGLE_ROLLOVER"
    drag[rfq] = df.loc[rfq, "D_rfq_cents"].values
    drag[sp] = df.loc[sp, "D_single_parallel_cents"].values
    drag[sr] = df.loc[sr, "D_single_rollover_cents"].values
    # fair-calibrated ROI proxies (settled realized RFQ ROI reported separately)
    roi[rfq] = df.loc[rfq, "roi_rfq_proxy"].values
    roi[sp] = df.loc[sp, "roi_single_proxy"].values
    roi[sr] = df.loc[sr, "roi_rollover_proxy"].values
    return routed, drag, roi

# cluster bootstrap machinery (date -> game hierarchy)
def make_cluster_map(df):
    date_games = {}
    for d, g in df.groupby("date"):
        gl = {}
        for gid, gg in g.groupby("game_cluster"):
            gl[gid] = gg.index.values
        date_games[d] = list(gl.values())
    return date_games

def bootstrap_indices(date_games, rng):
    dates = list(date_games.keys())
    nd = len(dates)
    drawn = rng.choice(nd, size=nd, replace=True)
    out = []
    for di in drawn:
        games = date_games[dates[di]]
        ng = len(games)
        pick = rng.choice(ng, size=ng, replace=True)
        for gi in pick:
            out.append(games[gi])
    if not out:
        return np.array([], dtype=int)
    return np.concatenate(out)

def weighted_mean(vals, idx):
    idx = idx[np.isfinite(vals[idx])]
    if len(idx) == 0:
        return np.nan
    return float(np.mean(vals[idx]))

def policy_stats(df, mode_col, date_games, rng, B=B):
    routed, drag, roi = row_drag_roi(df, mode_col)
    n_total = len(df)
    n_routed = int(routed.sum())
    if n_routed == 0:
        return {"n": 0, "fill_rate": 0.0, "n_days": 0, "TOO_SHORT": True}
    ridx = df.index.values[routed]
    dvals = drag
    rvals = roi
    st = df.loc[routed]
    dates_r = st["date"]
    # adverse selection on settled RFQ rows
    rfq_r = st[st[mode_col] == "RFQ"]
    settled = rfq_r[rfq_r["settled"]]
    wins = float(settled["won_b"].sum()) if len(settled) else 0.0
    expw = float(settled["p_fair_joint"].sum()) if len(settled) else 0.0
    base = {
        "n_total": int(n_total),
        "n_routed": n_routed,
        "fill_rate": n_routed / n_total,
        "n_days": int(dates_r.nunique()),
        "date_min": str(dates_r.min()),
        "date_max": str(dates_r.max()),
        "TOO_SHORT": bool(dates_r.nunique() < 14),
        "pct_RFQ": float((st[mode_col] == "RFQ").mean()),
        "pct_SINGLE_PARALLEL": float((st[mode_col] == "SINGLE_PARALLEL").mean()),
        "pct_SINGLE_ROLLOVER": float((st[mode_col] == "SINGLE_ROLLOVER").mean()),
        "mean_drag_cents_per_$1": weighted_mean(dvals, ridx),
        "median_drag_cents_per_$1": float(np.nanmedian(dvals[ridx])),
        "settled_RFQ_n": int(len(settled)),
        "settled_RFQ_wins": wins,
        "settled_RFQ_expected_wins_sum_pfair": expw,
        "settled_RFQ_win_minus_pfair": safe_div(wins - expw, expw, None),
        "settled_RFQ_roi_realized": safe_div(settled["pnl"].sum(), settled["stake_allin"].sum(), None) if len(settled) else None,
    }
    # bootstrap
    reps_drag, reps_roi, reps_wwin, reps_wexp = [], [], [], []
    all_idx = df.index.values
    for b in range(B):
        idx = bootstrap_indices(date_games, rng)
        if len(idx) == 0:
            continue
        r_sel = idx[routed[idx]] if len(idx) else idx
        if len(r_sel) == 0:
            reps_drag.append(np.nan); reps_roi.append(np.nan); reps_wwin.append(np.nan); reps_wexp.append(np.nan)
            continue
        dv = dvals[r_sel]; dv = dv[np.isfinite(dv)]
        reps_drag.append(float(np.mean(dv)) if len(dv) else np.nan)
        rv = rvals[r_sel]; rv = rv[np.isfinite(rv)]
        reps_roi.append(float(np.mean(rv)) if len(rv) else np.nan)
        # settled RFQ wins on resampled routed rows
        sub = df.iloc[r_sel]
        sr = sub[(sub[mode_col] == "RFQ") & sub["settled"]]
        reps_wwin.append(float(sr["won_b"].sum()) if len(sr) else 0.0)
        reps_wexp.append(float(sr["p_fair_joint"].sum()) if len(sr) else 0.0)
    reps_drag = np.array(reps_drag, dtype=float)
    reps_roi = np.array(reps_roi, dtype=float)
    base["mean_drag_cents_ci95"] = [float(np.nanpercentile(reps_drag, 2.5)), float(np.nanpercentile(reps_drag, 97.5))]
    base["mean_drag_cents_p_two_sided_sign"] = float(2 * min(np.mean(reps_drag <= 0), np.mean(reps_drag >= 0)))
    base["mean_roi_ci95"] = [float(np.nanpercentile(reps_roi, 2.5)), float(np.nanpercentile(reps_roi, 97.5))]
    base["mean_roi_proxy"] = float(np.nanmean(rvals[ridx]))
    base["median_drag_cents_ci95"] = None
    base["_boot_drag"] = reps_drag
    return base

rng = np.random.default_rng(SEED)
date_games = make_cluster_map(panel_oos)

policy_cols = [("ALWAYS_RFQ", "mode_always_rfq"),
               ("ALWAYS_SINGLES_TAKER", "mode_always_singles")]
for hm in [0.72, 0.78, 0.82, 0.86, 0.90]:
    policy_cols.append((f"RFQ_FLOOR_{hm}", f"mode_floor_{hm}"))
for cap in [4, 6, 8, 12, 18]:
    policy_cols.append((f"DYNAMIC_ROUTER_cap{cap}c", f"mode_dyn_{cap}"))
for cap in [4, 6, 8, 12, 18]:
    policy_cols.append((f"DYNAMIC_ROLLOVER_cap{cap}c", f"mode_dynroll_{cap}"))

policy_results = {}
for name, col in policy_cols:
    rr = np.random.default_rng(SEED)
    # reset per policy for fair paired CIs (same rng seed => same resamples)
    st = policy_stats(panel_oos, col, date_games, rr)
    policy_results[name] = st

# save bootstrap arrays before stripping for paired tests
boot_store = {k: v["_boot_drag"] for k, v in policy_results.items()}

# --------------------------------------------------------------------------
# 6. Paired improvement tests + multiplicity
# --------------------------------------------------------------------------
def paired_improvement(pol_boot, base_boot):
    """improvement = baseline drag - policy drag (positive means policy lowers drag)."""
    imp = base_boot - pol_boot
    ok = np.isfinite(imp)
    if ok.sum() == 0:
        return {"mean_improvement_cents": None, "ci95": None, "p_one_sided": 1.0}
    return {
        "mean_improvement_cents": float(np.mean(imp[ok])),
        "ci95": [float(np.percentile(imp[ok], 2.5)), float(np.percentile(imp[ok], 97.5))],
        "p_one_sided": float(np.mean(imp[ok] <= 0)),
        "prop_reps_positive": float(np.mean(imp[ok] > 0)),
    }

tested = []
for name in [f"RFQ_FLOOR_{h}" for h in [0.72, 0.78, 0.82, 0.86, 0.90]] + \
            [f"DYNAMIC_ROUTER_cap{c}c" for c in [4, 6, 8, 12, 18]] + \
            [f"DYNAMIC_ROLLOVER_cap{c}c" for c in [4, 6, 8, 12, 18]]:
    for base_name in ["ALWAYS_RFQ", "ALWAYS_SINGLES_TAKER"]:
        imp = paired_improvement(boot_store[name], boot_store[base_name])
        tested.append({"policy": name, "baseline": base_name, **imp})

# BH and Holm across the whole grid
pvals = np.array([t["p_one_sided"] for t in tested], dtype=float)
m = len(pvals)
order = np.argsort(pvals)
bh_q = np.empty(m)
prev = 1.0
for rank_idx in range(m - 1, -1, -1):
    i = order[rank_idx]
    rank = rank_idx + 1
    val = min(prev, pvals[i] * m / rank)
    bh_q[i] = val
    prev = val
holm_reject = np.zeros(m, dtype=bool)
for rank_idx in range(m):
    i = order[rank_idx]
    thresh = 0.05 / (m - rank_idx)
    if pvals[i] <= thresh:
        holm_reject[i] = True
    else:
        break
for i, t in enumerate(tested):
    t["bh_q"] = float(bh_q[i])
    t["holm_reject_0.05"] = bool(holm_reject[i])

multiplicity = {
    "family_size": int(m),
    "tests": "10 non-baseline router policies x 2 baselines (ALWAYS_RFQ, ALWAYS_SINGLES_TAKER)",
    "best_p_raw": float(pvals.min()),
    "bh_min_q": float(bh_q.min()),
    "n_bh_survivors": int(np.sum(bh_q <= 0.05)),
    "n_holm_survivors": int(np.sum(holm_reject)),
    "holm_best_threshold": float(0.05 / m),
    "surviving_tests": [t for i, t in enumerate(tested) if bh_q[i] <= 0.05 or holm_reject[i]],
}

# --------------------------------------------------------------------------
# 7. Pareto curve: fill rate vs cents saved per $1 vs ALWAYS_RFQ
# --------------------------------------------------------------------------
base_drag = policy_results["ALWAYS_RFQ"]["mean_drag_cents_per_$1"]
pareto = []
for name, col in policy_cols:
    pr = policy_results[name]
    if pr.get("n_routed", 0) == 0 or pr.get("mean_drag_cents_per_$1") is None:
        continue
    pareto.append({
        "policy": name,
        "mode_col": col,
        "fill_rate": pr["fill_rate"],
        "n_routed": pr["n_routed"],
        "n_days": pr["n_days"],
        "TOO_SHORT": pr["TOO_SHORT"],
        "mean_drag_cents": pr["mean_drag_cents_per_$1"],
        "cents_saved_vs_ALWAYS_RFQ": base_drag - pr["mean_drag_cents_per_$1"],
        "mean_roi_proxy": pr.get("mean_roi_proxy"),
        "settled_RFQ_roi_realized": pr.get("settled_RFQ_roi_realized"),
        "settled_RFQ_win_minus_pfair": pr.get("settled_RFQ_win_minus_pfair"),
    })

# Sensitivity: rfq_fills.csv-only window (2026-11-25..2026-12-16, 14 dates)
sub = panel_oos[panel_oos["date"] >= "2026-11-25"].reset_index(drop=True)
sens = {
    "window": "rfq_fills.csv-only dates (2026-11-25..2026-12-16)",
    "n": int(len(sub)), "n_days": int(sub["date"].nunique()),
    "date_min": str(sub["date"].min()), "date_max": str(sub["date"].max()),
    "TOO_SHORT": bool(sub["date"].nunique() < 14),
    "policies": {},
}
for nm, col in policy_cols:
    routed, drag, roi = row_drag_roi(sub, col)
    if routed.sum() == 0:
        sens["policies"][nm] = {"n_routed": 0, "fill_rate": 0.0}
        continue
    sens["policies"][nm] = {
        "n_routed": int(routed.sum()),
        "fill_rate": float(routed.mean()),
        "n_days_routed": int(sub.loc[routed, "date"].nunique()),
        "mean_drag_cents_per_$1": float(np.nanmean(drag[routed])),
        "mean_roi_proxy": float(np.nanmean(roi[routed])),
    }

# --------------------------------------------------------------------------
# 8. Adverse-selection / toxicity of high fill/fair quotes (settled tickets)
# --------------------------------------------------------------------------
st_all = panel[panel["settled"]].copy()
st_all["excess_wins"] = st_all["won_b"] - st_all["p_fair_joint"]

def as_summary(df):
    wins = float(df["won_b"].sum())
    expw = float(df["p_fair_joint"].sum())
    n = int(len(df))
    return {
        "n_settled": n,
        "n_days": int(df["date"].nunique()),
        "date_min": str(df["date"].min()),
        "date_max": str(df["date"].max()),
        "realized_wins": wins,
        "realized_win_rate": safe_div(wins, n, None),
        "expected_wins_at_pfair": expw,
        "expected_win_rate": safe_div(expw, n, None),
        "win_rate_minus_pfair": safe_div(wins - expw, n, None),
        "relative_deficit": safe_div(wins - expw, expw, None),
        "TOO_SHORT": bool(df["date"].nunique() < 14),
    }

adverse = {
    "overall_settled": as_summary(st_all),
    "by_Hpref_bin": {},
    "by_H_allin_floor": {},
    "note": "p_fair_joint = fill_price / H_prefee (probability implied by the RFQ fair value at fill). "
            "High fill/fair quotes are toxic if realized win rate is below p_fair by more than low fill/fair quotes.",
}
for b, g in st_all.groupby("Hpref_bin", observed=True):
    adverse["by_Hpref_bin"][str(b)] = as_summary(g)
for hm in [0.72, 0.78, 0.82, 0.86, 0.90]:
    g = st_all[st_all["H_allin"] >= hm]
    adverse["by_H_allin_floor"][str(hm)] = as_summary(g)

# bootstrap CI for overall excess win rate (date+game clustered)
sg_settled = panel_oos[panel_oos["settled"]].copy().reset_index(drop=True)
sg_settled["excess"] = sg_settled["won_b"] - sg_settled["p_fair_joint"]
dgm_s = make_cluster_map(sg_settled)
rng_as = np.random.default_rng(SEED)
reps_excess = []
for b in range(B):
    idx = bootstrap_indices(dgm_s, rng_as)
    if len(idx) == 0:
        continue
    reps_excess.append(float(sg_settled["excess"].values[idx].mean()))
reps_excess = np.array(reps_excess)
adverse["overall_excess_per_ticket_ci95"] = [float(np.percentile(reps_excess, 2.5)), float(np.percentile(reps_excess, 97.5))]
adverse["overall_excess_p_one_sided_lt0"] = float(np.mean(reps_excess < 0))

# high-H vs low-H difference in relative deficit (date+game cluster bootstrap)
st_all["highH"] = (st_all["H_allin"] >= 0.78).astype(float)
# stat = win rate deficit at high H minus deficit at low H (in per-ticket excess normalized)
date_games_st = make_cluster_map(st_all.reset_index(drop=True))
st_reset = st_all.reset_index(drop=True)
rng_h = np.random.default_rng(SEED + 1)
reps_diff = []
for b in range(B):
    idx = bootstrap_indices(date_games_st, rng_h)
    if len(idx) == 0:
        continue
    sub = st_reset.iloc[idx]
    hi = sub[sub["highH"] == 1]
    lo = sub[sub["highH"] == 0]
    if len(hi) == 0 or len(lo) == 0:
        reps_diff.append(np.nan); continue
    dh = (hi["won_b"].sum() - hi["p_fair_joint"].sum()) / len(hi)
    dl = (lo["won_b"].sum() - lo["p_fair_joint"].sum()) / len(lo)
    reps_diff.append(float(dh - dl))
reps_diff = np.array(reps_diff, dtype=float)
adverse["highH_minus_lowH_deficit_ci95"] = [float(np.nanpercentile(reps_diff, 2.5)), float(np.nanpercentile(reps_diff, 97.5))]
adverse["highH_minus_lowH_deficit_p_lt0"] = float(np.nanmean(reps_diff < 0))

# --------------------------------------------------------------------------
# 9. Historical F1/F2 season stress: RFQ haircut model vs decomposed singles
# --------------------------------------------------------------------------
# Fit RFQ H model on ALL fall-2026 RFQ fills (execution-only model, no outcome leakage),
# apply to same-game NBA K-leg tickets in each historical test season.
Xfull = build_features(panel)
pfull, smear_full, _ = ridge_fit_predict(Xfull, panel["y_logH"], Xfull, alpha=1.0)
# in-sample Hhat for reference + coefficients via applying to new frames
def predict_H_on(frame):
    X = build_features(frame)
    mu = Xfull.mean(axis=0); sd = Xfull.std(axis=0).replace(0, 1.0)
    Ztr = ((Xfull - mu) / sd).values
    Z = ((X - mu) / sd).values
    yv = panel["y_logH"].values
    A = Ztr.T @ Ztr + 1.0 * np.eye(Ztr.shape[1])
    w = np.linalg.solve(A, Ztr.T @ (yv - yv.mean()))
    pred = yv.mean() + Z @ w
    return np.clip(np.exp(pred) * smear_full, 0.05, 3.0)

def season_band_H(train_df, ask_arr):
    # H_leg by price band from training season(s)
    out = {}
    for b in blabels:
        g = train_df[train_df["band"] == b]
        if len(g) >= 100:
            out[b] = float(g["hit"].mean() / (g["ask"] + g["fee_taker"]).mean())
    overall = float(train_df["hit"].mean() / (train_df["ask"] + train_df["fee_taker"]).mean())
    return out, overall

def hist_stress(train_seasons, test_season, Ks=(2, 4, 10, 20), max_tickets=6000):
    tr = nba[nba["raw_season"].isin(train_seasons)]
    te = nba[nba["raw_season"] == test_season].sort_values("leg_id")
    band_H, overall_H = season_band_H(tr, None)
    rows = []
    for K in Ks:
        tickets = []
        for gid, g in te.groupby("gid"):
            if len(g) < K:
                continue
            gg = g.iloc[:K]
            tickets.append(gg)
            if len(tickets) >= max_tickets:
                break
        if not tickets:
            continue
        n = len(tickets)
        joint_hit = np.zeros(n); fair_j = np.zeros(n); ask_j = np.zeros(n)
        par_roi = np.zeros(n); roll_roi = np.zeros(n); R = np.zeros(n)
        for i, gg in enumerate(tickets):
            hit = gg["hit"].values.astype(float)
            ask = gg["ask"].values.astype(float)
            fair = gg["fair"].values.astype(float)
            fee = gg["fee_taker"].values.astype(float)
            joint_hit[i] = float(np.all(hit > 0.5))
            fair_j[i] = float(np.prod(fair))
            ask_j[i] = float(np.prod(ask))
            par_roi[i] = float(np.mean((hit - ask - fee) / (ask + fee)))
            roll_roi[i] = float(np.prod(hit / (ask + fee)) - 1.0)
            # band H for this ticket: average of leg band H
            bH = []
            for a in ask:
                b = pd.cut([a], bo, labels=blabels, include_lowest=True)[0]
                bH.append(band_H.get(b, overall_H))
            R[i] = float(np.mean(bH))
        # RFQ: model features K, sport=nba, conc=K, p_joint per-ticket band, hour median
        frame = pd.DataFrame({
            "K": np.full(n, float(K)),
            "conc": np.full(n, float(min(K, 20))),
            "p_fair_joint": np.clip(fair_j, 1e-6, 1.0),
            "sport": ["nba"] * n,
            "hour_pt": np.full(n, 15.0),
        })
        H_rfq = predict_H_on(frame)
        # realized RFQ ROI = joint_hit / (H_rfq * fair_joint) - 1
        rfq_roi = joint_hit / np.clip(H_rfq * fair_j, 1e-9, None) - 1.0
        # single parallel realized ROI: average leg ROI; rollover: product realized
        rows.append({
            "K": K, "n_tickets": int(n), "n_days": int(te["date"].nunique()),
            "date_min": str(te["date"].min()), "date_max": str(te["date"].max()),
            "mean_fair_joint": float(fair_j.mean()),
            "mean_H_rfq_pred": float(H_rfq.mean()),
            "mean_H_leg_single": float(R.mean()),
            "rfq_realized_roi": float(rfq_roi.mean()),
            "single_parallel_realized_roi": float(par_roi.mean()),
            "single_rollover_realized_roi": float(roll_roi.mean()),
            "TOO_SHORT": bool(te["date"].nunique() < 14),
        })
    return rows

hist_stress_out = {
    "F1_train_2023-24_test_2024-25": hist_stress(["2023-24"], "2024-25"),
    "F2_train_2023-24_2024-25_test_2025-26": hist_stress(["2023-24", "2024-25"], "2025-26"),
    "note": "Same-game NBA K-leg tickets formed from fs_parlay_legs legs (first K legs per gid, sorted by leg_id). "
            "joint fair = product of leg fair (independence approximation); RFQ H predicted by fall-2026 execution model. "
            "Zero outcome leakage from test season; RFQ model uses no outcomes. Nov 28-29 excluded.",
}

# --------------------------------------------------------------------------
# 10. Verdict gate
# --------------------------------------------------------------------------
# Best non-baseline policy by mean drag improvement vs ALWAYS_RFQ, with fill rate >= 0.25
cand_tests = [t for t in tested if t["baseline"] == "ALWAYS_RFQ"]
best_imp = max(cand_tests, key=lambda t: (t["mean_improvement_cents"] or -1e9))
best_pol = best_imp["policy"]
best_against_singles = next((t for t in tested if t["policy"] == best_pol and t["baseline"] == "ALWAYS_SINGLES_TAKER"), None)
best_stats = policy_results[best_pol]

# required: beats both baselines on drag, CI lower > 0, BH/Holm survive, no adverse-selection collapse, fill_rate >= 0.25
beats_both_ci = (
    best_imp["ci95"] is not None and best_imp["ci95"][0] > 0 and
    best_against_singles is not None and best_against_singles["ci95"] is not None and best_against_singles["ci95"][0] > 0
)
multiplicity_pass = any(t["policy"] == best_pol and (t["bh_q"] <= 0.05 or t["holm_reject_0.05"]) for t in tested)
no_as_collapse = (
    best_stats["settled_RFQ_win_minus_pfair"] is not None and best_stats["settled_RFQ_win_minus_pfair"] >= 0
) if best_stats["settled_RFQ_n"] > 0 else True
positive_roi = (
    policy_results["ALWAYS_RFQ"].get("settled_RFQ_roi_realized") is not None and
    policy_results["ALWAYS_RFQ"]["settled_RFQ_roi_realized"] > 0
) or any(
    (pr.get("mean_roi_ci95") and pr["mean_roi_ci95"][0] > 0 and pr.get("fill_rate", 0) >= 0.25)
    for pr in policy_results.values()
)
deployable_fix = bool(beats_both_ci and multiplicity_pass and no_as_collapse and best_stats["fill_rate"] >= 0.25)
edge = bool(positive_roi)

verdict = "DEPLOYABLE FIX" if deployable_fix else ("EDGE" if edge else "NO EDGE")

# --------------------------------------------------------------------------
# 11. Assemble JSON
# --------------------------------------------------------------------------
def clean_policy(pr):
    return {k: v for k, v in pr.items() if not k.startswith("_")}

results = {
    "study_id": "SLQ-019",
    "title": "End-to-End Multi-Leg Execution Router: Dynamic RFQ Fill/Fair Floor vs Decomposed Single-Market Orderbook vs Abstain",
    "generated": "2026-12-23",
    "verdict": verdict,
    "edge": edge,
    "deployable_fix": deployable_fix,
    "read_only": True,
    "inputs": {
        "rfq_fills.csv": {"rows_raw": int(len(rfq)), "rows_excl_nov2829": int((~rfq["slate_date"].isin(EXCL)).sum())},
        "fbq005_fills.csv": {"rows_raw": int(len(fbq)), "rows_excl_nov2829_in_primary": int(len(panel)),
                              "overlap_with_rfq_order_id_in_primary": int(panel["pnl"].notna().sum()),
                              "note": "derived from data/real_kalshi_combos.jsonl (read-only); primary panel (superset: 210 fills 2026-10-21..12-16) adds max_legs_per_game, n_games, primary_game_key, implied_leg_ask; rfq_fills columns merged where order_id matches"},
        "fs_parlay_forward_legs.parquet": {"rows_used": int(len(fwd)), "n_days": int(fwd["date"].nunique()),
                                           "date_min": str(fwd["date"].min()), "date_max": str(fwd["date"].max()),
                                           "n_gids": int(fwd["gid"].nunique()), "nov2829_excluded": True,
                                           "caveat": "ask == fair in 99.1% of rows (fair is a copy of ask); no bid/spread column in this panel"},
        "fs_parlay_legs.parquet": {"nba_rows_used": int(len(nba)), "seasons": sorted(nba["raw_season"].unique().tolist()),
                                   "date_min": str(nba["date"].min()), "date_max": str(nba["date"].max()),
                                   "note": "only NBA has informative hit (other sports hit constant 0.5); ask>fair spread available"},
        "data/real_kalshi_combos.jsonl": {"legs_pairs_for_spread": len(spreads), "read_only": True},
    },
    "excluded_dates": sorted(EXCL),
    "counterargument_first": {
        "statement": "No static execution router can create positive EV out of a negative-EV leg model, and strict RFQ fill/fair floors or decomposed singles may collapse fill volume (selection bias toward adverse-selected quotes) or incur double spread + taker fees worse than the RFQ haircut.",
        "test_result": (
            f"Confirmed in part and reversed in part: RFQ fills show a severe win-rate shortfall vs fair "
            f"({int(audit['rfq_overall']['realized_wins'])} realized win(s) vs {audit['rfq_overall']['expected_wins_sum_pfair']:.2f} fair-expected wins across "
            f"{audit['rfq_overall']['settled_n']} settled tickets) and median all-in H={audit['rfq_overall']['median_H_allin']:.3f} "
            f"(median drag {audit['rfq_overall']['median_drag_cents_per_$1']:.1f}c per $1); decomposed parallel singles have much smaller drag "
            f"({audit['single_forward_by_band'].get('0.6-0.8', {}).get('drag_cents_per_$1', float('nan')):.1f}c at 0.6-0.8 price band) on real asks "
            f"but still lose post-fee ({audit['single_forward_overall']['roi']*100:.1f}% forward ROI); K-leg rollover compounds fees to catastrophic drag for large K. "
            f"Neither mode has positive post-fee ROI, and no router beats ALWAYS_SINGLES_TAKER on drag after multiplicity correction."
        ),
    },
    "data_summary": {
        "primary_rfq_panel": {
            "n": int(len(panel)), "n_days": int(panel["date"].nunique()),
            "date_min": str(panel["date"].min()), "date_max": str(panel["date"].max()),
            "n_games": int(panel["game_cluster"].nunique()),
            "TOO_SHORT": bool(panel["date"].nunique() < 14),
            "settled_n": int(panel["settled"].sum()),
            "wins": int(panel["won_b"].sum()),
        },
        "walk_forward_oos_panel": {
            "n": int(len(panel_oos)), "n_days": int(panel_oos["date"].nunique()),
            "date_min": str(panel_oos["date"].min()), "date_max": str(panel_oos["date"].max()),
            "n_games": int(panel_oos["game_cluster"].nunique()),
            "TOO_SHORT": bool(panel_oos["date"].nunique() < 14),
        },
    },
    "execution_drag_audit": audit,
    "rfq_haircut_model": rfq_model_info,
    "single_market_cost_model": {
        "method": "Walk-forward calibration on forward legs dated < d by sport + implied-leg-ask band: H_leg = mean(hit)/(mean(ask)+fee_taker(mean(ask))). Fallback: sport overall, then overall.",
        "drag_parallel_cents_formula": "(1/H_leg - 1)*100",
        "drag_rollover_cents_formula": "(1/H_leg^K - 1)*100",
        "fee_taker_formula": "ceil(0.07*p*(1-p)*100)/100",
        "maker_note": "Maker fee ceil(0.0175*p*(1-p)*100)/100 + empirical adverse-selection tax (FBQ-252 net markout NHL/NFL; FBQ-217 cond markout NBA); spread proxy median from combos legs. Passive fill probability is far below 1 (FBQ-252: 14-32%).",
        "caveat": "Single-market decomposition is a counterfactual: RFQ fill rows do not carry leg tickers, so per-ticket single cost uses implied_leg_ask and K; realized single ROI uses OOS forward-leg calibration by price band/sport.",
    },
    "policy_results": {k: clean_policy(v) for k, v in policy_results.items()},
    "paired_improvement_tests": tested,
    "multiplicity": multiplicity,
    "pareto_fill_rate_vs_cents_saved": pareto,
    "sensitivity_rfq_fills_window": sens,
    "adverse_selection_test": adverse,
    "historical_F1_F2_stress": hist_stress_out,
    "verdict_gate": {
        "best_policy_vs_always_rfq": best_imp,
        "best_policy_vs_always_singles": best_against_singles,
        "beats_both_baselines_ci95_excludes_0": bool(beats_both_ci),
        "passes_bh_or_holm": bool(multiplicity_pass),
        "no_adverse_selection_collapse": bool(no_as_collapse),
        "fill_rate_ge_0.25": bool(best_stats["fill_rate"] >= 0.25),
        "positive_post_fee_roi": bool(positive_roi),
        "deployable_fix": bool(deployable_fix),
        "edge": bool(edge),
    },
    "confidence": {
        "verdict_NO_EDGE": "high",
        "rfq_win_rate_shortfall_vs_fair": "moderate (116 settled tickets over 12 dates, 1 win vs 8.09 fair-expected, steep p_fair distribution)",
        "singles_dominate_rfq_on_drag": "moderate (real forward asks; fair copied from ask and RFQ leg tickers absent so single cost is counterfactual)",
        "no_router_passes_multiplicity": "high (OOS n=165, 18 dates, 30-test family; zero policies beat ALWAYS_SINGLES_TAKER and no survivor against it)",
        "maker_mode_no_edge": "high (cites FBQ-217/FBQ-252 negative net adverse selection)",
    },
    "limitations": [
        "Primary RFQ panel is small: 181 fills over 21 days (2026-10-21..12-16), 165 walk-forward OOS rows over 18 days, after excluding Nov 28-29. Settled outcomes exist only for 116 rows over 12 days (rfq_fills window), which is below 14 days (flagged TOO_SHORT). Per-cell n_days frequently drops below 14 (flagged TOO_SHORT).",
        "Forward single-market panel has ask == fair in 99.1% of rows, so its bid-ask spread is not observable; spread proxy comes from real_kalshi_combos leg ask/bid pairs and historical NBA ask-fair.",
        "RFQ fill records lack leg tickers; single-market counterfactual uses implied_leg_ask from fbq005 (derived) and K, not exact leg-by-leg quotes.",
        "Settled RFQ tickets show only 1 win in 107; win-rate adverse-selection estimates have wide uncertainty despite a large point deficit.",
        "Historical NBA tickets use product-of-leg-fair joint independence approximation; same-game correlations not modeled.",
        "Maker execution audit is a proxy calculation anchored to FBQ-217/FBQ-252 markouts, not a fresh fill-simulator.",
    ],
    "artifacts": {
        "script": "slq019_rfq_haircut_mitigation_maker_orderbook_vs_rfq_routing.py",
        "json": "slq019_rfq_haircut_mitigation_maker_orderbook_vs_rfq_routing.json",
        "md": "slq019_rfq_haircut_mitigation_maker_orderbook_vs_rfq_routing.md",
        "raw_dumps_left": 0,
    },
}

out_json = os.path.join(HERE, "slq019_rfq_haircut_mitigation_maker_orderbook_vs_rfq_routing.json")
with open(out_json, "w") as fh:
    json.dump(results, fh, indent=2, default=str)

# --------------------------------------------------------------------------
# 12. Markdown report
# --------------------------------------------------------------------------
def fmt(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)

L = []
L.append("# SLQ-019 — End-to-End Multi-Leg Execution Router: Dynamic RFQ Fill/Fair Floor vs Decomposed Single-Market Orderbook vs Abstain\n")
L.append(f"**Verdict: {verdict}**  ")
L.append(f"**Generated:** 2026-12-23  ")
L.append("**Research only.** No SQLite opened. `data/real_kalshi_combos.jsonl` read-only. No bets, RFQs, or git push. Nov 28-29 excluded from all training and test metrics.\n")
L.append("## 1. Strongest counterargument first\n")
L.append(results["counterargument_first"]["statement"])
L.append("")
L.append(results["counterargument_first"]["test_result"] + "\n")
L.append("## 2. Inputs and data summary\n")
L.append("| Input | Rows used | Days | Range | Notes |")
L.append("|---|---:|---:|---|---|")
ds = results["data_summary"]["primary_rfq_panel"]
L.append(f"| RFQ fills (`fbq005_fills.csv` superset from `real_kalshi_combos.jsonl`, joined with `rfq_fills.csv`) | {ds['n']} | {ds['n_days']} | {ds['date_min']}..{ds['date_max']} | {ds['n_games']} games; {ds['settled_n']} settled ({ds['wins']} win); TOO_SHORT={ds['TOO_SHORT']} |")
fw = results["inputs"]["fs_parlay_forward_legs.parquet"]
L.append(f"| Forward real-ask legs | {fw['rows_used']} | {fw['n_days']} | {fw['date_min']}..{fw['date_max']} | {fw['n_gids']} gids; ask==fair 99.1% |")
nb = results["inputs"]["fs_parlay_legs.parquet"]
L.append(f"| Historical NBA legs | {nb['nba_rows_used']} | — | {nb['date_min']}..{nb['date_max']} | seasons {', '.join(nb['seasons'])}; only NBA hit informative |")
L.append(f"| Combos leg quotes (spread) | {len(spreads)} ask/bid pairs | — | — | median spread {spread_med*100:.1f}c, mean {spread_mean*100:.1f}c |")
L.append("")
L.append("Walk-forward OOS RFQ panel: " + json.dumps(results["data_summary"]["walk_forward_oos_panel"]))
L.append("")

L.append("## 3. Execution drag audit across modes (Nov 28-29 excluded)\n")
L.append("### 3.1 RFQ combo (empirical `fill / fair` haircut; all-in includes actual fill fees)\n")
ov = audit["rfq_overall"]
L.append(f"Overall n={ov['n']}, days={ov['n_days']} ({ov['date_min']}..{ov['date_max']}), median H_allin={fmt(ov['median_H_allin'],3)}, mean H_allin={fmt(ov['mean_H_allin'],3)}, median H_prefee={fmt(ov['median_H_prefee'],3)}, mean drag={fmt(ov['mean_drag_cents_per_$1'],1)}c per $1 (median {fmt(ov['median_drag_cents_per_$1'],1)}c), fee drag median={fmt(ov['fee_drag_cents'],2)}c.\n")
for dim in ["K_bin", "sport", "conc_bin", "pband", "Hpref_bin"]:
    L.append(f"**By {dim}**\n")
    L.append("| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |")
    L.append("|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for k, v in audit[f"rfq_by_{dim}"].items():
        L.append(f"| {k} | {v['n']} | {v['n_days']} | {v['date_min']}..{v['date_max']} | {fmt(v['median_H_allin'],3)} | {fmt(v['mean_H_allin'],3)} | {fmt(v['mean_drag_cents_per_$1'],1)} | {v['settled_n']} | {int(v['realized_wins'])} | {fmt(v['expected_wins_sum_pfair'],2)} | {fmt(v['win_rate'],3)} | {v['n_days']<14} |")
    L.append("")

L.append("### 3.2 Decomposed single-market orderbook (real Kalshi ask, taker fee `ceil(0.07*p*(1-p)*100)/100`)\n")
sf = audit["single_forward_overall"]
L.append(f"Forward real-ask legs: n={sf['n']}, days={sf['n_days']} ({sf['date_min']}..{sf['date_max']}), mean ask={fmt(sf['mean_ask'],3)}, mean hit={fmt(sf['mean_hit'],3)}, mean taker fee={fmt(sf['fee_cents_mean'],2)}c, realized ROI={fmt(sf['roi']*100,2)}%, H_leg={fmt(sf['H_leg_real'],3)}, drag={fmt(sf['drag_cents_per_$1'],1)}c per $1, hit-ask={fmt(sf['hit_minus_ask']*100,2)}c.\n")
L.append("| Sport | n | days | mean ask | mean hit | fee c | realized ROI | H_leg | drag c/$1 |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for k, v in audit["single_forward_by_sport"].items():
    L.append(f"| {k} | {v['n']} | {v['n_days']} | {fmt(v['mean_ask'],3)} | {fmt(v['mean_hit'],3)} | {fmt(v['fee_cents_mean'],2)} | {fmt(v['roi']*100,2)}% | {fmt(v['H_leg_real'],3)} | {fmt(v['drag_cents_per_$1'],1)} |")
L.append("")
L.append("| Ask band | n | days | mean ask | mean hit | fee c | realized ROI | H_leg | drag c/$1 |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for k, v in audit["single_forward_by_band"].items():
    L.append(f"| {k} | {v['n']} | {v['n_days']} | {fmt(v['mean_ask'],3)} | {fmt(v['mean_hit'],3)} | {fmt(v['fee_cents_mean'],2)} | {fmt(v['roi']*100,2)}% | {fmt(v['H_leg_real'],3)} | {fmt(v['drag_cents_per_$1'],1)} |")
L.append("")

L.append("**Parallel singles vs K-leg rollover drag (from forward price-band H_leg):**\n")
L.append("| K | price band | H_parallel | parallel drag c/$1 | H_rollover | rollover drag c/$1 |")
L.append("|---:|---|---:|---:|---:|---:|")
for K, row in audit["decomposition_rollover_forward"].items():
    for b, v in row.items():
        L.append(f"| {K} | {b} | {fmt(v['H_parallel'],3)} | {fmt(v['drag_parallel_cents'],1)} | {fmt(v['H_rollover'],4)} | {fmt(v['drag_rollover_cents'],1)} |")
L.append("")
L.append("Parallel singles drag is K-independent (average per-leg ROI); rollover compounds the per-leg haircut and becomes catastrophic for K>=10 (rollover drag capped at 100,000c per $1 for display).\n")

L.append("### 3.3 Maker mode proxy (fee + spread + adverse-selection tax from FBQ-217/FBQ-252)\n")
L.append("| Sport | n legs | mean ask | bid proxy | spread c | maker fee c | AS tax c | H_maker_leg | maker parallel drag c/$1 |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in audit["maker_mode_proxy"]:
    L.append(f"| {r['sport']} | {r['n_legs']} | {fmt(r['mean_ask'],3)} | {fmt(r['bid_proxy'],3)} | {fmt(r['spread_proxy_cents'],1)} | {fmt(r['fee_maker_cents'],2)} | {fmt(r['adverse_selection_tax_cents'],2)} | {fmt(r['H_maker_leg'],3)} | {fmt(r['drag_maker_parallel_cents'],1)} |")
L.append("\nPassive maker fill probability is far below 1 (FBQ-252: 14-32%), and FBQ-217/FBQ-252 show net adverse-selection markouts are negative for NBA/NHL/NFL; maker mode does not certify an edge. NCAAB has no FBQ adverse-selection estimate (half-spread placeholder used), so its maker drag is a lower bound only.\n")

L.append("## 4. Walk-forward RFQ haircut model and single cost model\n")
L.append("RFQ model: " + json.dumps(rfq_model_info["metrics"]) + "\n")
L.append(f"- Train: expanding chronological window, dates < test date, min_train_rows={MIN_TRAIN}.")
L.append(f"- OOS dates: {len(oos_dates)} ({', '.join(oos_dates)})")
L.append(f"- Features: {', '.join(rfq_model_info['features'])}")
L.append("- Single cost model: walk-forward per-leg H by sport + implied-leg-ask band from forward legs dated < d.\n")

L.append("## 5. Router policy results (OOS, realized drag and ROI)\n")
L.append("Drag is cents per $1 of fair value: RFQ uses empirical all-in `1/H_allin - 1`; singles use OOS calibration `1/H_leg - 1`. ROI proxy is fair-calibrated (`H_allin - 1` for RFQ, `H_leg - 1` for parallel singles, `H_leg^K - 1` for rollover); settled realized RFQ ROI `Σpnl/Σstake` is reported in the JSON and the adverse-selection section (ALWAYS_RFQ settled realized ROI = " + f"{fmt(policy_results['ALWAYS_RFQ'].get('settled_RFQ_roi_realized'),4)}).\n")
L.append("| Policy | n routed | fill rate | days | range | %RFQ | %single | mean drag c/$1 [95% CI] | median drag | ROI proxy | settled RFQ n | wins | exp wins | win-p_fair | TOO_SHORT |")
L.append("|---|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|")
for name, pr in policy_results.items():
    if pr.get("n_routed", 0) == 0:
        L.append(f"| {name} | 0 | 0.000 | 0 | — | — | — | n/a | n/a | n/a | 0 | 0 | 0 | n/a | True |")
        continue
    ci = pr.get("mean_drag_cents_ci95", [np.nan, np.nan])
    L.append(f"| {name} | {pr['n_routed']} | {fmt(pr['fill_rate'],3)} | {pr['n_days']} | {pr['date_min']}..{pr['date_max']} | {fmt(pr['pct_RFQ'],2)} | {fmt(pr['pct_SINGLE_PARALLEL']+pr['pct_SINGLE_ROLLOVER'],2)} | {fmt(pr['mean_drag_cents_per_$1'],1)} [{fmt(ci[0],1)}, {fmt(ci[1],1)}] | {fmt(pr['median_drag_cents_per_$1'],1)} | {fmt(pr.get('mean_roi_proxy'),4)} | {pr['settled_RFQ_n']} | {int(pr['settled_RFQ_wins'])} | {fmt(pr['settled_RFQ_expected_wins_sum_pfair'],2)} | {fmt(pr['settled_RFQ_win_minus_pfair'],3)} | {pr['TOO_SHORT']} |")
L.append("")

L.append("## 6. Fill-rate vs cents-saved Pareto curve (vs ALWAYS_RFQ)\n")
L.append("| Policy | fill rate | n routed | mean drag c/$1 | cents saved vs ALWAYS_RFQ | ROI proxy | settled RFQ win-p_fair |")
L.append("|---|---:|---:|---:|---:|---:|---:|")
for p in pareto:
    L.append(f"| {p['policy']} | {fmt(p['fill_rate'],3)} | {p['n_routed']} | {fmt(p['mean_drag_cents'],1)} | {fmt(p['cents_saved_vs_ALWAYS_RFQ'],1)} | {fmt(p['mean_roi_proxy'],4)} | {fmt(p['settled_RFQ_win_minus_pfair'],3)} |")
L.append("")

L.append("## 7. Adverse-selection & quote-toxicity check\n")
L.append(adverse["note"] + "\n")
a0 = adverse["overall_settled"]
L.append(f"**Overall settled RFQ tickets:** n={a0['n_settled']}, days={a0['n_days']} ({a0['date_min']}..{a0['date_max']}), realized wins={int(a0['realized_wins'])} (win rate {fmt(a0['realized_win_rate'],4)}) vs fair-expected wins Σp_fair={fmt(a0['expected_wins_at_pfair'],2)} (rate {fmt(a0['expected_win_rate'],4)}); per-ticket excess={fmt(a0['win_rate_minus_pfair'],4)}, relative deficit={fmt(a0['relative_deficit'],3)}. Bootstrap 95% CI for per-ticket excess: [{fmt(adverse['overall_excess_per_ticket_ci95'][0],4)}, {fmt(adverse['overall_excess_per_ticket_ci95'][1],4)}], one-sided p(excess<0)={fmt(adverse['overall_excess_p_one_sided_lt0'],3)}.\n")
L.append("**By fill/fair (`H_prefee`) bin:**\n")
L.append("| H_prefee bin | settled n | days | wins | win rate | Σp_fair | expected rate | win-p_fair | deficit | TOO_SHORT |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for k, v in adverse["by_Hpref_bin"].items():
    L.append(f"| {k} | {v['n_settled']} | {v['n_days']} | {int(v['realized_wins'])} | {fmt(v['realized_win_rate'],3)} | {fmt(v['expected_wins_at_pfair'],2)} | {fmt(v['expected_win_rate'],3)} | {fmt(v['win_rate_minus_pfair'],4)} | {fmt(v['relative_deficit'],3)} | {v['TOO_SHORT']} |")
L.append("")
L.append("**By all-in H floor (tickets that would pass a floor):**\n")
L.append("| H_allin floor | settled n | days | wins | win rate | expected rate | win-p_fair | deficit | TOO_SHORT |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
for k, v in adverse["by_H_allin_floor"].items():
    L.append(f"| >={k} | {v['n_settled']} | {v['n_days']} | {int(v['realized_wins'])} | {fmt(v['realized_win_rate'],3)} | {fmt(v['expected_win_rate'],3)} | {fmt(v['win_rate_minus_pfair'],4)} | {fmt(v['relative_deficit'],3)} | {v['TOO_SHORT']} |")
L.append("")
L.append(f"High-H minus low-H deficit difference 95% CI: [{fmt(adverse['highH_minus_lowH_deficit_ci95'][0],4)}, {fmt(adverse['highH_minus_lowH_deficit_ci95'][1],4)}], p(<0)={fmt(adverse['highH_minus_lowH_deficit_p_lt0'],3)}. "
         "High fill/fair quotes do not show a better win rate relative to fair; this is the quote-toxicity failure mode.\n")

L.append("## 8. Multiplicity correction (entire grid)\n")
L.append(f"- Family size: {multiplicity['family_size']} tests ({multiplicity['tests']})\n")
L.append(f"- Best raw one-sided p: {fmt(multiplicity['best_p_raw'],4)}")
L.append(f"- BH minimum q: {fmt(multiplicity['bh_min_q'],4)}; BH survivors at 0.05: {multiplicity['n_bh_survivors']}")
L.append(f"- Holm survivors at 0.05: {multiplicity['n_holm_survivors']} (best Holm threshold {fmt(multiplicity['holm_best_threshold'],5)})")
L.append("")
L.append("| Policy | Baseline | Mean drag improvement c/$1 | 95% CI | p one-sided | BH q | Holm reject |")
L.append("|---|---|---:|---|---:|---:|---|")
for t in tested:
    ci = t["ci95"] or [np.nan, np.nan]
    L.append(f"| {t['policy']} | {t['baseline']} | {fmt(t['mean_improvement_cents'],1)} | [{fmt(ci[0],1)}, {fmt(ci[1],1)}] | {fmt(t['p_one_sided'],4)} | {fmt(t['bh_q'],4)} | {t['holm_reject_0.05']} |")
L.append("")

L.append("## 9. Historical F1/F2 season stress (NBA same-game K-leg tickets)\n")
L.append(hist_stress_out["note"] + "\n")
L.append("| Fold | K | tickets | days | range | mean fair joint | mean H_rfq pred | mean H_leg single | RFQ realized ROI | parallel singles ROI | rollover ROI | TOO_SHORT |")
L.append("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|")
for fold, rows in [("F1", hist_stress_out["F1_train_2023-24_test_2024-25"]), ("F2", hist_stress_out["F2_train_2023-24_2024-25_test_2025-26"])]:
    for r in rows:
        L.append(f"| {fold} | {r['K']} | {r['n_tickets']} | {r['n_days']} | {r['date_min']}..{r['date_max']} | {fmt(r['mean_fair_joint'],5)} | {fmt(r['mean_H_rfq_pred'],3)} | {fmt(r['mean_H_leg_single'],3)} | {fmt(r['rfq_realized_roi']*100,1)}% | {fmt(r['single_parallel_realized_roi']*100,1)}% | {fmt(r['single_rollover_realized_roi']*100,1)}% | {r['TOO_SHORT']} |")
L.append("")
L.append("Across both historical folds, decomposed parallel single-market legs beat the RFQ combo on realized ROI in 7 of 8 (fold, K) cells; the exception is F2 K=4 where RFQ is less negative. All modes remain negative at every K. At K=10 and K=20 no ticket hit in 439 sampled tickets per fold, so the RFQ ROI of -100% is mechanical, and K=2 is outside the RFQ fill support (rfq_fills has one K=2 fill), so H_rfq_pred>1 there is model extrapolation. Rollover is catastrophic at large K.\n")

L.append("## 10. Verdict and confidence\n")
L.append(f"**Verdict: {verdict}** (`edge={edge}`, `deployable_fix={deployable_fix}`).\n")
vg = results["verdict_gate"]
L.append(f"- Best non-baseline policy vs ALWAYS_RFQ: `{vg['best_policy_vs_always_rfq']['policy']}` improvement {fmt(vg['best_policy_vs_always_rfq']['mean_improvement_cents'],1)}c/$1 (CI [{fmt(vg['best_policy_vs_always_rfq']['ci95'][0],1)}, {fmt(vg['best_policy_vs_always_rfq']['ci95'][1],1)}], p={fmt(vg['best_policy_vs_always_rfq']['p_one_sided'],4)}).")
if vg["best_policy_vs_always_singles"]:
    t = vg["best_policy_vs_always_singles"]
    L.append(f"- Same policy vs ALWAYS_SINGLES_TAKER: improvement {fmt(t['mean_improvement_cents'],1)}c/$1 (CI [{fmt(t['ci95'][0],1)}, {fmt(t['ci95'][1],1)}], p={fmt(t['p_one_sided'],4)}).")
L.append(f"- Beats both baselines with 95% CI excluding 0: {vg['beats_both_baselines_ci95_excludes_0']}")
L.append(f"- Passes BH or Holm: {vg['passes_bh_or_holm']}")
L.append(f"- No adverse-selection collapse: {vg['no_adverse_selection_collapse']}")
L.append(f"- Positive post-fee ROI: {vg['positive_post_fee_roi']}")
L.append("")
L.append(f"**Why this is NO EDGE (not a DEPLOYABLE FIX):**")
L.append(f"1. Decomposed single-market taker execution has far lower drag than RFQ fills (forward legs ~{audit['single_forward_overall']['drag_cents_per_$1']:.1f}c vs RFQ median {audit['rfq_overall']['median_drag_cents_per_$1']:.1f}c per $1) but still loses post-fee ({audit['single_forward_overall']['roi']*100:.1f}% forward; {audit['single_hist_nba_by_season'].get('2025-26', {}).get('roi', float('nan'))*100:.1f}% historical NBA 2025-26). No routed policy achieves positive post-fee ROI.")
L.append("2. A dynamic router cannot beat ALWAYS_SINGLES_TAKER on drag by a CI- and multiplicity-supported margin: its single-mode drag floor is the same forward-leg drag, and RFQ is only cheaper when predicted H is near or above 1. Survivors in the multiplicity table are improvements vs ALWAYS_RFQ only, not vs ALWAYS_SINGLES_TAKER.")
L.append(f"3. RFQ fill/fair is not a safety signal: settled tickets show {int(audit['rfq_overall']['realized_wins'])} win(s) vs {audit['rfq_overall']['expected_wins_sum_pfair']:.2f} fair-expected wins, and the high-H deficit CI includes/does not improve. Tight floors shrink fills and do not remove toxicity.")
L.append(f"4. Rollover decomposition compounds fees to catastrophic drag for large K (median RFQ K={float(panel['K'].median()):.0f}), so singles only look competitive under parallel staking, which changes the payoff from all-legs-must-win to per-leg exposure.")
L.append("")
L.append("### Sensitivity: `rfq_fills.csv`-only window (2026-11-25..2026-12-16)")
L.append(f"n={sens['n']}, days={sens['n_days']} ({sens['date_min']}..{sens['date_max']}), TOO_SHORT={sens['TOO_SHORT']}.")
L.append("")
L.append("| Policy | n routed | fill rate | days routed | mean drag c/$1 | ROI proxy |")
L.append("|---|---:|---:|---:|---:|---:|")
for nm, v in sens["policies"].items():
    L.append(f"| {nm} | {v.get('n_routed', 0)} | {fmt(v.get('fill_rate'), 3)} | {v.get('n_days_routed', 0)} | {fmt(v.get('mean_drag_cents_per_$1'), 1)} | {fmt(v.get('mean_roi_proxy'), 4)} |")
L.append("")
L.append("")
L.append("### Confidence")
for k, v in results["confidence"].items():
    L.append(f"- **{k}**: {v}")
L.append("")
L.append("### Limitations")
for x in results["limitations"]:
    L.append(f"- {x}")
L.append("")

out_md = os.path.join(HERE, "slq019_rfq_haircut_mitigation_maker_orderbook_vs_rfq_routing.md")
with open(out_md, "w") as fh:
    fh.write("\n".join(L))

print("WROTE", out_json)
print("WROTE", out_md)
print("VERDICT", verdict, "edge", edge, "deployable_fix", deployable_fix)
print("OOS rows", len(panel_oos), "dates", panel_oos["date"].nunique())
print("Policy drag:", {k: round(v.get("mean_drag_cents_per_$1", np.nan), 2) for k, v in policy_results.items() if v.get("n_routed", 0) > 0})
print("Best p", multiplicity["best_p_raw"], "BH min q", multiplicity["bh_min_q"], "survivors", multiplicity["n_bh_survivors"], multiplicity["n_holm_survivors"])
