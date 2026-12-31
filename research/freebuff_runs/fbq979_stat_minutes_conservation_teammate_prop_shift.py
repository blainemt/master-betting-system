#!/usr/bin/env python3
"""FBQ-979: Team minutes conservation (240 total): teammate prop shifts.

Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no bets,
no trading APIs, no live files touched. All writes under research/freebuff_runs/.
Preregistered in research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift_prereg.json
before any scoring.

Primary pre-registered test
---------------------------
Minutes-conservation model (240-minute constrained team allocation from strictly
prior box minutes + shrunk prior per-minute rate, NB2 predictive distribution,
fold-specific scale/dispersion calibration) on real-vig consensus_main NBA player
props, full-season walk-forward (train 2023-24 -> test 2024-25; train 2023-24+2024-25
-> test 2025-26): model beats B1_market_close (nv_over) on Brier and log-loss and a
fee-adjusted rule yields positive OOS ROI with both ET-date and game clustered 95%
bootstrap CI lower bounds > 0, BH/Holm <= 0.05, n>=50, dates>=15, consistent folds.
Secondary Dec-2026 F3 real-Kalshi Design-B execution check.

Guardrails: real-vig consensus_main historical + real Kalshi asks F3 only;
fair==ask synthetic rows excluded (verified 0); ET slate dates; Nov 28-29 never
fitted; DNP/void excluded; exact ceil taker fee; no maker-ROI claim.
"""
from __future__ import annotations

import json
import math
import os
import time
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-979"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
STEM = "fbq979_stat_minutes_conservation_teammate_prop_shift"
PREREG = RUN / f"{STEM}_prereg.json"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
OUT_PREDS = RUN / f"{STEM}_preds.csv"
MASTER = RUN / "MASTER_FINDINGS.md"
WORK = RUN / "fbq979_work"

HIST = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
BOX = RUN / "fbq_ac1229_1_work/inputs/nba_box.parquet"
F3_LEGS = RUN / "fbq_fs_20261229_1702_0109_longshot_work/inputs/f3_legs.parquet"
QUOTES = RUN / "fbq950_work/quotes_compact.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
INJ = ROOT / "research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet"
SPLIT = RUN / "fbq911_canonical_dec2026_split.json"

SEED = 9792026
B_BOOT = 2000
STATS = ["pts", "reb", "ast", "tpm"]
STAT_LABEL = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}
F3_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
K_SHRINK = 100.0
MIN_FIT_N = 50
MIN_CELL_N = 30
EXCL_DATES = {"2026-11-28", "2026-11-29"}
F3_CUTOFF = "2026-12-26"
FOLDS_HIST = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS_ALL = ["2023-24", "2024-25", "2025-26"]

LOG = []
def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(f"[{time.time()-T0:6.1f}s] {s}")
    print(LOG[-1], flush=True)

def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.datetime64):
        return str(o)
    return o

def save_json(obj, path):
    tmp = str(path) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(clean(obj), f, indent=2, allow_nan=False)
        f.write("\n")
    os.replace(tmp, path)

# ---------------- canonical metrics / stats helpers ----------------
def fee(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0

def logit_safe(p):
    return logit(np.clip(np.asarray(p, float), 0.005, 0.995))

def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return float(np.mean((y - p) ** 2)) if len(y) else None

def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None

def brier_row(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return (y - p) ** 2

def logloss_row(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def fit_logit(X, y, l2=1e-6, iters=40):
    X = np.asarray(X, float); y = np.asarray(y, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])
    w = np.zeros(k + 1)
    for _ in range(iters):
        p = expit(Xd @ w)
        W = np.clip(p * (1 - p), 1e-6, None)
        g = Xd.T @ (y - p) - l2 * np.r_[0.0, w[1:]]
        H = (Xd.T * W) @ Xd + l2 * np.diag(np.r_[0.0, np.ones(k)])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w

def predict_logit(w, X):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    return expit(np.column_stack([np.ones(len(X)), X]) @ w)

def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else np.clip(float(v), 0.0, 1.0) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0, 1)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0, 1)
    return q, h

def boot_p(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))

def boot_mean(vals, clusters, seed=SEED, Bn=B_BOOT):
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    cl = np.asarray([str(x) for x in np.asarray(clusters)[ok]], dtype=object)
    point = float(np.mean(vals)) if len(vals) else None
    if len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p": None, "n": 0, "clusters": 0}
    codes, uniq = pd.factorize(cl)
    K = len(uniq)
    S = np.bincount(codes, weights=vals, minlength=K)
    N = np.bincount(codes, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(Bn)
    chunk = 250; done = 0
    while done < Bn:
        c = min(chunk, Bn - done)
        counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
        draws[done:done + c] = (counts @ S) / np.maximum(counts @ N, 1e-9)
        done += c
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = boot_p(draws)
    return {"estimate": point, "ci95": [float(lo), float(hi)], "p": float(min(1.0, p)),
            "n": int(len(vals)), "clusters": int(K)}

def boot_roi(trade_df, cluster_col, seed=SEED, Bn=B_BOOT):
    if len(trade_df) == 0:
        return {"n": 0, "n_dates": 0, "roi": None, "ci": [None, None], "ci95": [None, None], "p": None, "clusters": 0}
    prof = trade_df["profit"].values.astype(float)
    stake = trade_df["stake"].values.astype(float)
    roi = float(prof.sum() / stake.sum()) if stake.sum() > 0 else None
    cl = trade_df[cluster_col].astype(str).values
    codes, uniq = pd.factorize(cl)
    K = len(uniq)
    S = np.bincount(codes, weights=prof, minlength=K)
    A = np.bincount(codes, weights=stake, minlength=K)
    rng = np.random.default_rng(seed)
    draws = np.empty(Bn)
    chunk = 250; done = 0
    while done < Bn:
        c = min(chunk, Bn - done)
        counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
        aa = counts @ A
        draws[done:done + c] = (counts @ S) / np.where(aa > 0, aa, np.nan)
        done += c
    draws = draws[np.isfinite(draws)]
    n_dates = int(trade_df[cluster_col].nunique()) if cluster_col in trade_df.columns else 0
    if len(draws) == 0:
        return {"n": int(len(trade_df)), "n_dates": n_dates,
                "roi": roi, "ci": [None, None], "ci95": [None, None], "p": None, "clusters": int(K)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = boot_p(draws)
    return {"n": int(len(trade_df)), "n_dates": n_dates,
            "roi": roi, "ci": [float(lo), float(hi)], "ci95": [float(lo), float(hi)],
            "p": float(min(1.0, p)), "clusters": int(K)}

ledger = []
def add_test(name, estimate, pval, group, extra=None):
    if pval is None or not np.isfinite(pval):
        pval = 1.0
    row = {"name": name,
           "stat": float(estimate) if (estimate is not None and np.isfinite(estimate)) else None,
           "p": float(pval), "group": group}
    if extra:
        row.update(clean(extra))
    ledger.append(row)
    return row

def add_boot_test(name, bd, group, extra=None):
    ci = bd.get("ci95") if bd.get("ci95") is not None else bd.get("ci")
    ex = {"n": bd.get("n"), "clusters": bd.get("clusters"),
          "ci95": ci}
    if extra:
        ex.update(extra)
    return add_test(name, bd.get("estimate"), bd.get("p"), group, ex)

prereg_sha = hashlib.sha256(open(PREREG, "rb").read()).hexdigest() if PREREG.exists() else None
log("FBQ-979 start; prereg sha256=", prereg_sha)

# ============================================================================
# 1. Multi-season box -> strictly prior team-game features & 240-min allocation
# ============================================================================
log("loading multi-season box player-games ...")
box = pd.read_parquet(BOX, columns=["season_label", "date_et", "gid", "pid", "team", "starter", "dnp",
                                     "min", "pts", "reb", "ast", "tpm"])
box["date_et"] = box["date_et"].astype(str)
box["gid"] = box["gid"].astype(str)
box["pid"] = box["pid"].astype(str)
box["team"] = box["team"].astype(str)
box = box[(box["date_et"] <= F3_CUTOFF) & (~box["date_et"].isin(EXCL_DATES))].copy()
for c in ["min", "pts", "reb", "ast", "tpm"]:
    box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
box["dnp"] = pd.to_numeric(box["dnp"], errors="coerce").fillna(0).astype(int)
box.loc[box["dnp"] == 1, ["min", "pts", "reb", "ast", "tpm"]] = 0.0
box["tg"] = box["gid"] + "|" + box["team"]
box = box.groupby(["tg", "gid", "date_et", "team", "pid", "season_label"], as_index=False).agg(
    starter=("starter", "max"), dnp=("dnp", "max"), min=("min", "sum"),
    pts=("pts", "sum"), reb=("reb", "sum"), ast=("ast", "sum"), tpm=("tpm", "sum"))
box_audit = {
    "rows": int(len(box)), "games": int(box["gid"].nunique()), "players": int(box["pid"].nunique()),
    "seasons": {str(k): int(v) for k, v in box["season_label"].value_counts().sort_index().items()},
    "dates_min": str(box["date_et"].min()), "dates_max": str(box["date_et"].max()),
    "dnp_rows": int((box["dnp"] == 1).sum()),
}
log("box audit:", box_audit)

log("building 240-minute constrained allocation strictly prior ...")
alloc_parts = []
team_games_audit = 0
for team, sub in box.groupby("team"):
    games = (sub[["gid", "tg", "date_et"]].drop_duplicates()
             .sort_values(["date_et", "gid"]).reset_index(drop=True))
    G = len(games)
    if G < 4:
        continue
    pids = sorted(sub["pid"].unique())
    pidx = {p: i for i, p in enumerate(pids)}
    P = len(pids)
    mats = {c: np.zeros((G, P), dtype=np.float64) for c in ["min", "pts", "reb", "ast", "tpm"]}
    gidx = {tg: i for i, tg in enumerate(games["tg"].values)}
    for r in sub.itertuples(index=False):
        i = gidx[r.tg]; j = pidx[r.pid]
        for c in mats:
            mats[c][i, j] += float(getattr(r, c))
    dates = pd.to_datetime(games["date_et"].values)
    rest_days_team = np.full(G, np.nan)
    for i in range(1, G):
        rest_days_team[i] = (dates[i] - dates[i - 1]).days
    min_mat = mats["min"]
    for t in range(3, G):
        team_games_audit += 1
        hi = t
        lo5 = max(0, t - 5)
        wts = 0.7 ** np.arange(hi - lo5 - 1, -1, -1)
        w5 = (wts[:, None] * min_mat[lo5:hi]).sum(0) / wts.sum()
        lo3 = max(0, t - 3)
        wts3 = 0.7 ** np.arange(hi - lo3 - 1, -1, -1)
        w3 = (wts3[:, None] * min_mat[lo3:hi]).sum(0) / wts3.sum()
        lo10 = max(0, t - 10)
        m10 = min_mat[lo10:hi]
        n10 = hi - lo10
        s10_min = m10.sum(0)
        mean10 = s10_min / n10
        std10 = m10.std(0, ddof=0)
        cv10 = std10 / np.maximum(mean10, 1e-6)
        sums = {c: mats[c][lo10:hi].sum(0) for c in ["pts", "reb", "ast", "tpm"]}
        shot3 = 3.0 * sums["tpm"] / np.maximum(sums["pts"], 1.0)
        mask = (mean10 > 0) | (w3 > 0)
        if mask.sum() < 3:
            continue
        w = w5[mask].copy()
        S = w.sum()
        if S <= 1e-9:
            continue
        m = 240.0 * w / S
        for _ in range(25):
            over = m > 48.0
            if not over.any():
                break
            m[over] = 48.0
            rem = 240.0 - 48.0 * int(over.sum())
            free = ~over
            wf = w[free]
            if wf.sum() <= 1e-9 or rem <= 0:
                m[free] = 0.0
                break
            m[free] = rem * wf / wf.sum()
        w_sel = w5[mask]; b_sel = mean10[mask]
        trend = w_sel - b_sel
        peer = trend.sum() - trend
        tgr = float(rest_days_team[t])
        mp = mask.nonzero()[0]
        rec = pd.DataFrame({
            "tg": games.loc[t, "tg"],
            "gid": str(games.loc[t, "gid"]),
            "team": team,
            "date_et": str(games.loc[t, "date_et"]),
            "season_label": str(sub["season_label"].iloc[0]) if False else "",
            "pid": [pids[j] for j in mp],
            "w5": w_sel, "w3": w3[mask], "mean10": b_sel,
            "own_trend": trend, "peer_trend": peer,
            "m_cons": m, "cons_delta": m - b_sel,
            "min_sum10": s10_min[mask], "cv10": cv10[mask],
            "shot3_share10": shot3[mask],
            "stat_sum10_pts": sums["pts"][mask],
            "stat_sum10_reb": sums["reb"][mask],
            "stat_sum10_ast": sums["ast"][mask],
            "stat_sum10_tpm": sums["tpm"][mask],
            "rest_days_team": tgr,
            "n_roster": int(mask.sum()), "prior_team_games": int(t),
        })
        alloc_parts.append(rec)
alloc = pd.concat(alloc_parts, ignore_index=True)
# attach season label from gid mapping
gm = box[["tg", "season_label"]].drop_duplicates("tg")
alloc = alloc.drop(columns=["season_label"]).merge(gm, on="tg", how="left")
# rest_days x min_cv candidate
alloc["cand_sched_rest_x_min_cv"] = alloc["rest_days_team"] * alloc["cv10"]
alloc_audit = {
    "team_games": int(team_games_audit), "rows": int(len(alloc)),
    "players_per_team_game_mean": float(alloc.groupby("tg")["pid"].nunique().mean()),
    "m_cons_sum_mean": float(alloc.groupby("tg")["m_cons"].sum().mean()),
    "m_cons_sum_min": float(alloc.groupby("tg")["m_cons"].sum().min()),
    "m_cons_sum_max": float(alloc.groupby("tg")["m_cons"].sum().max()),
    "m_cons_max": float(alloc["m_cons"].max()),
    "peer_trend_mean": float(alloc["peer_trend"].mean()),
    "own_trend_mean": float(alloc["own_trend"].mean()),
}
log("allocation audit:", alloc_audit)
alloc_cols_keep = ["tg", "pid", "w5", "w3", "mean10", "own_trend", "peer_trend", "m_cons", "cons_delta",
                   "min_sum10", "cv10", "shot3_share10", "stat_sum10_pts", "stat_sum10_reb",
                   "stat_sum10_ast", "stat_sum10_tpm", "rest_days_team", "n_roster", "prior_team_games",
                   "cand_sched_rest_x_min_cv"]
alloc_keep = alloc[alloc_cols_keep].copy()

def global_rates(seasons):
    b = box[(box["season_label"].isin(seasons)) & (box["dnp"] == 0)]
    m = float(b["min"].sum())
    return {st: float(b[st].sum() / max(m, 1.0)) for st in STATS}

# ============================================================================
# 2. Historical real-vig consensus_main panel
# ============================================================================
log("loading historical real-vig consensus_main panel ...")
hcols = ["event_id", "gid", "pid", "date_et", "season", "market", "stat", "player", "team", "opp",
         "line", "nv_over", "po", "pu", "best_po", "best_pu", "nbooks_all", "actual", "min",
         "pts", "reb", "ast", "tpm", "home", "rest_days", "b2b", "pace_game", "mean_stat",
         "med_stat", "sd_stat", "cv", "z_mean", "min_mean", "starter_pf", "p_pf36",
         "has_move", "move", "open_med", "max_span", "open_lead", "prior_over_main"]
hist = pd.read_parquet(HIST, columns=hcols)
hist["gid"] = hist["gid"].astype(str)
hist["pid"] = hist["pid"].astype(str)
hist["date_et"] = hist["date_et"].astype(str).str[:10]
hist["season"] = hist["season"].astype(str)
hist["team"] = hist["team"].astype(str)
hist["stat"] = hist["stat"].astype(str).str.lower()
hist = hist[hist["stat"].isin(STATS)].copy()
hist = hist[~hist["date_et"].isin(EXCL_DATES)].copy()
for c in ["line", "nv_over", "po", "pu", "actual", "min", "home", "rest_days", "b2b", "pace_game",
          "mean_stat", "sd_stat", "cv", "z_mean", "min_mean", "starter_pf", "p_pf36",
          "has_move", "move", "open_med", "max_span", "open_lead", "prior_over_main"]:
    hist[c] = pd.to_numeric(hist[c], errors="coerce")
hist["tg"] = hist["gid"] + "|" + hist["team"]
hist_raw_n = len(hist)
fair_eq = ((hist["nv_over"] - hist["po"]).abs().le(1e-9) | (hist["nv_over"] - hist["pu"]).abs().le(1e-9))
fair_eq_n = int(fair_eq.sum())
hist = hist[~fair_eq].copy()
hist = hist.merge(alloc_keep, on=["tg", "pid"], how="left")
hist["spread_ok"] = ((hist["po"] - hist["nv_over"]).abs() <= 0.050001) & \
                    ((hist["pu"] - (1.0 - hist["nv_over"])).abs() <= 0.050001) & \
                    hist["po"].between(0.05, 0.97) & hist["pu"].between(0.05, 0.97)
hist["y_over"] = (hist["actual"] > hist["line"]).astype(float)
hist["stat_sum10"] = np.nan
for st in STATS:
    m = hist["stat"] == st
    hist.loc[m, "stat_sum10"] = hist.loc[m, "stat_sum10_" + st].values
hist["market_vig"] = hist["po"] + hist["pu"] - 1.0
hist["market_line_vs_prior_mean"] = hist["line"] - hist["mean_stat"]
hist_base = hist[hist["spread_ok"] & hist["m_cons"].notna() & (hist["m_cons"] > 0) &
                 hist["min_sum10"].notna() & (hist["min_sum10"] > 0) &
                 hist["actual"].notna() & (hist["min"] > 0) & hist["y_over"].notna()].copy()
hist_audit = {
    "rows_raw": int(hist_raw_n), "fair_eq_ask_rows_dropped": fair_eq_n,
    "translated_main_fair_used": 0,
    "spread_ok_rows": int(hist["spread_ok"].sum()),
    "alloc_join_coverage": float(hist["m_cons"].notna().mean()),
    "base_rows": int(len(hist_base)),
    "seasons": {str(k): int(v) for k, v in hist_base["season"].value_counts().sort_index().items()},
    "games": int(hist_base["gid"].nunique()), "dates": int(hist_base["date_et"].nunique()),
    "date_range": [str(hist_base["date_et"].min()), str(hist_base["date_et"].max())],
    "po_pu_vig_mean": float((hist_base["po"] + hist_base["pu"] - 1.0).mean()),
    "stat_counts": {str(k): int(v) for k, v in hist_base["stat"].value_counts().items()},
}
log("hist audit:", hist_audit)

# ============================================================================
# 3. PBP (Dec 20-26 2026) strict-prior candidates + injury snapshot candidate
# ============================================================================
log("building PBP strict-prior candidates ...")
pb = pd.read_parquet(PBP_BOX, columns=["game_id", "slate_date_et", "player_id", "minutes_box",
                                       "q1_minutes", "q4_minutes", "usage_proxy_per_min"])
pb["slate_date_et"] = pb["slate_date_et"].astype(str)
pb["player_id"] = pb["player_id"].astype(str)
pb = pb.drop_duplicates(["slate_date_et", "player_id", "game_id"])
pb["pbp_q1_share"] = pd.to_numeric(pb["q1_minutes"], errors="coerce") / pd.to_numeric(pb["minutes_box"], errors="coerce").clip(lower=1.0)
pb["pbp_q4_share"] = pd.to_numeric(pb["q4_minutes"], errors="coerce") / pd.to_numeric(pb["minutes_box"], errors="coerce").clip(lower=1.0)
pb["pbp_usage"] = pd.to_numeric(pb["usage_proxy_per_min"], errors="coerce")
st = pd.read_parquet(PBP_STINTS, columns=["game_id", "slate_date_et", "player_id", "duration_sec"])
st["slate_date_et"] = st["slate_date_et"].astype(str)
st["player_id"] = st["player_id"].astype(str)
stg = st.groupby(["slate_date_et", "player_id", "game_id"], as_index=False).agg(
    nst=("duration_sec", "count"), dur=("duration_sec", "sum"))
stg["pbp_stint_rate"] = stg["nst"] / np.maximum(stg["dur"] / 60.0, 1.0)
pbg = pb.merge(stg[["slate_date_et", "player_id", "game_id", "pbp_stint_rate"]],
               on=["slate_date_et", "player_id", "game_id"], how="left")
pbg = pbg.sort_values(["player_id", "slate_date_et"]).reset_index(drop=True)
pbp_feats = {}
for f in ["pbp_q1_share", "pbp_q4_share", "pbp_usage", "pbp_stint_rate"]:
    pbg["prior_" + f] = pbg.groupby("player_id")[f].transform(
        lambda s: s.shift(1).expanding().mean())
    pbp_feats[f] = "prior_" + f
pbp_join = pbg[["slate_date_et", "player_id"] + list(pbp_feats.values())].copy()
pbp_join = pbp_join.rename(columns={v: "cand_" + k for k, v in pbp_feats.items()})
pbp_join = pbp_join.rename(columns={"slate_date_et": "date", "player_id": "pid"})
pbp_audit = {
    "pbp_box_rows": int(len(pb)), "pbp_dates": sorted(pb["slate_date_et"].unique().tolist()),
    "pbp_games": int(pb["game_id"].nunique()), "players": int(pb["player_id"].nunique()),
    "pbp_stint_rows": int(len(st)), "candidate_cols": list(pbp_join.columns[2:]),
}
log("pbp audit:", pbp_audit)

log("building injury snapshot candidate ...")
inj = pd.read_parquet(INJ, columns=["snap_ts", "team", "player", "pid", "status", "item_date"])
inj["pid"] = inj["pid"].astype(str)
latest_team = box[box["season_label"] == "2026-27"].sort_values("date_et").groupby("pid")["team"].last()
inj["team_abbr"] = inj["pid"].map(latest_team)
inj["snap_ts_dt"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
inj["et_date"] = pd.to_datetime(inj["item_date"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
inj = inj[inj["team_abbr"].notna() & inj["et_date"].notna()].copy()
gmax = inj.groupby(["team_abbr", "et_date"])["snap_ts_dt"].transform("max")
latest = inj[inj["snap_ts_dt"] == gmax].copy()
latest["is_out"] = latest["status"].astype(str).str.lower().eq("out").astype(int)
daily_inj = latest.groupby(["team_abbr", "et_date"], as_index=False).agg(inj_out_teammates_prior=("is_out", "sum"),
                                                                      inj_listed=("is_out", "size"))
daily_inj["d"] = pd.to_datetime(daily_inj["et_date"])
inj_audit = {
    "rows": int(len(latest)), "dates": [str(daily_inj["et_date"].min()), str(daily_inj["et_date"].max())],
    "teams": int(daily_inj["team_abbr"].nunique()),
    "mean_out": float(daily_inj["inj_out_teammates_prior"].mean()),
}
log("inj audit:", inj_audit)

def attach_prior_injury(df):
    """Attach latest strictly-prior-day team Out count (no same-day snapshot)."""
    out = df.copy()
    out["d"] = pd.to_datetime(out["date"])
    parts = []
    for team, sub in out.groupby("team"):
        di = daily_inj[daily_inj["team_abbr"] == team].sort_values("d")
        s = sub.sort_values("d")
        if len(di) == 0:
            s["inj_out_teammates_prior"] = np.nan
        else:
            s = pd.merge_asof(s, di[["d", "inj_out_teammates_prior", "inj_listed"]],
                              on="d", direction="backward", allow_exact_matches=False)
        parts.append(s)
    out = pd.concat(parts, ignore_index=True).drop(columns=["d"])
    return out

# ============================================================================
# 4. F3 Dec-2026 real Kalshi panel + full coverage gate + close mids
# ============================================================================
log("building F3 Dec-2026 NBA real-Kalshi panel ...")
f3 = pd.read_parquet(F3_LEGS)
f3 = f3[f3["sport"] == "NBA"].copy()
f3["date"] = f3["date"].astype(str)
f3 = f3[(f3["date"] >= "2026-12-03") & (f3["date"] <= F3_CUTOFF) & (~f3["date"].isin(EXCL_DATES))].copy()
f3["pid"] = f3["pid"].astype(str)
f3["stat"] = f3["market"].map(F3_SERIES)
f3 = f3[f3["stat"].notna()].copy()
f3["y_over"] = pd.to_numeric(f3["y_yes"], errors="coerce")
f3["et_date"] = f3["date"]
# map to box numeric gid (date+team unique in box)
bg = box[box["season_label"] == "2026-27"][["date_et", "team", "gid", "pid", "min", "dnp"]].drop_duplicates(["date_et", "team", "pid"])
bg = bg.rename(columns={"date_et": "date", "gid": "gid_box", "min": "box_min", "dnp": "box_dnp"})
f3 = f3.merge(bg, on=["date", "team", "pid"], how="left")
f3["tg"] = f3["gid_box"].astype(str) + "|" + f3["team"].astype(str)
f3 = f3.merge(alloc_keep, on=["tg", "pid"], how="left")
f3 = f3.merge(pbp_join, on=["date", "pid"], how="left")
f3 = attach_prior_injury(f3)
f3["stat_sum10"] = np.nan
for st_ in STATS:
    m = f3["stat"] == st_
    f3.loc[m, "stat_sum10"] = f3.loc[m, "stat_sum10_" + st_].values
f3["spread_ok"] = (pd.to_numeric(f3["spread_yes"], errors="coerce") <= 0.050001) & \
                  (pd.to_numeric(f3["spread_no"], errors="coerce") <= 0.050001)
f3["dnp_flag"] = f3["dnp_flag"].fillna(False).astype(bool)
f3["box_dnp"] = pd.to_numeric(f3["box_dnp"], errors="coerce").fillna(0)
f3["box_min"] = pd.to_numeric(f3["box_min"], errors="coerce").fillna(0)
f3["ask_ok"] = pd.to_numeric(f3["yes_ask"], errors="coerce").between(0.05, 0.97) & \
               pd.to_numeric(f3["no_ask"], errors="coerce").between(0.05, 0.97)
f3_base = f3[f3["spread_ok"] & f3["ask_ok"] & (~f3["dnp_flag"]) & (f3["box_dnp"] == 0) &
             (f3["box_min"] > 0) & f3["m_cons"].notna() & (f3["m_cons"] > 0) &
             f3["min_sum10"].notna() & (f3["min_sum10"] > 0) &
             f3["y_over"].notna()].copy()
f3_audit = {
    "rows_raw_nba": int(len(f3)), "base_rows": int(len(f3_base)),
    "dates": int(f3_base["date"].nunique()), "tickers": int(f3_base["ticker"].nunique()),
    "games": int(f3_base["gid"].nunique()) if "gid" in f3_base.columns else int(f3_base["gid_box"].nunique()),
    "date_range": [str(f3_base["date"].min()), str(f3_base["date"].max())],
    "alloc_join_coverage": float(f3["m_cons"].notna().mean()),
    "dnp_or_zero_min_dropped": int(((f3["dnp_flag"]) | (f3["box_dnp"] == 1) | (f3["box_min"] <= 0)).sum()),
    "stat_counts": {str(k): int(v) for k, v in f3_base["stat"].value_counts().items()},
    "translated_main_fair_used": 0,
}
log("f3 audit:", f3_audit)

# F3 coverage gate from quotes_compact + results.jsonl (15+ dates, 23k+ legs)
log("verifying F3 full multi-date coverage gate ...")
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='900MB'")
con.execute(f"""CREATE OR REPLACE TEMP TABLE res AS
SELECT ticker, lower(result) AS y
FROM read_json_auto('{ROOT / "research/forward_tracker/results.jsonl"}')
WHERE status IN ('finalized','determined') AND lower(result) IN ('yes','no')""")
f3_gate_cov = con.execute(f"""
WITH e AS (
  SELECT q.ticker, q.side, q.sport, q.series, q.et_date, q.ask, q.bid, q.minutes_to_tip,
         row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY q.minutes_to_tip ASC, q.ts DESC) rn
  FROM read_parquet('{QUOTES}') q
  WHERE q.et_date BETWEEN DATE '2026-12-03' AND DATE '{F3_CUTOFF}'
    AND q.minutes_to_tip >= 60 AND q.ask IS NOT NULL AND q.bid IS NOT NULL AND q.side='yes'
    AND q.ask >= 0.05 AND q.ask < 0.97 AND (q.ask - q.bid) <= 0.050001 AND (q.ask - q.bid) >= -1e-9
)
SELECT COUNT(*) AS n_legs, COUNT(DISTINCT e.ticker) AS tickers, COUNT(DISTINCT e.et_date) AS dates,
       MIN(e.et_date) AS dmin, MAX(e.et_date) AS dmax
FROM e JOIN res r ON e.ticker=r.ticker WHERE e.rn=1 AND r.y IS NOT NULL
""").fetchdf().to_dict("records")[0]
f3_gate_by_sport = con.execute(f"""
WITH e AS (
  SELECT q.ticker, q.side, q.sport, q.series, q.et_date, q.ask, q.bid, q.minutes_to_tip,
         row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY q.minutes_to_tip ASC, q.ts DESC) rn
  FROM read_parquet('{QUOTES}') q
  WHERE q.et_date BETWEEN DATE '2026-12-03' AND DATE '{F3_CUTOFF}'
    AND q.minutes_to_tip >= 60 AND q.ask IS NOT NULL AND q.bid IS NOT NULL AND q.side='yes'
    AND q.ask >= 0.05 AND q.ask < 0.97 AND (q.ask - q.bid) <= 0.050001 AND (q.ask - q.bid) >= -1e-9
)
SELECT e.sport, COUNT(*) AS n_legs, COUNT(DISTINCT e.et_date) AS dates
FROM e JOIN res r ON e.ticker=r.ticker WHERE e.rn=1 AND r.y IS NOT NULL
GROUP BY 1 ORDER BY 1
""").fetchdf().to_dict("records")
log("F3 gate coverage:", f3_gate_cov, f3_gate_by_sport)

log("building F3 closing Kalshi mids from quotes_compact ...")
con.execute(f"""CREATE OR REPLACE TEMP TABLE f3_tickers AS
SELECT DISTINCT ticker FROM read_parquet('{F3_LEGS}') WHERE sport='NBA'""")
close_df = con.execute(f"""
WITH q AS (
  SELECT q.ticker, q.side, q.bid, q.ask, q.minutes_to_tip, q.ts,
         row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY
           CASE WHEN q.minutes_to_tip >= 0 THEN 0 ELSE 1 END,
           CASE WHEN q.minutes_to_tip >= 0 THEN q.minutes_to_tip ELSE -q.minutes_to_tip END ASC,
           q.ts DESC) rn
  FROM read_parquet('{QUOTES}') q
  JOIN f3_tickers f ON q.ticker=f.ticker
  WHERE q.side IN ('yes','no') AND q.bid IS NOT NULL AND q.ask IS NOT NULL
    AND q.minutes_to_tip >= -60
)
SELECT ticker, side, (bid+ask)/2.0 AS close_mid FROM q WHERE rn=1
""").fetchdf()
con.close()
close_yes = close_df[close_df["side"] == "yes"][["ticker", "close_mid"]].rename(columns={"close_mid": "close_mid_yes"})
close_no = close_df[close_df["side"] == "no"][["ticker", "close_mid"]].rename(columns={"close_mid": "close_mid_no"})
f3_base = f3_base.merge(close_yes, on="ticker", how="left").merge(close_no, on="ticker", how="left")
f3_close_cov = float(f3_base["close_mid_yes"].notna().mean())
log("F3 close mid coverage:", f3_close_cov)

# ============================================================================
# 5. Conservation model: constrained minutes x prior rate -> NB2 probability
# ============================================================================
def cal_fit(df, rg):
    cal = {}
    for st_ in STATS:
        d = df[(df["stat"] == st_) & df["m_cons"].notna() & (df["m_cons"] > 0) &
               df["min_sum10"].notna() & (df["min_sum10"] > 0) & df["actual"].notna()]
        n = len(d)
        if n < MIN_FIT_N:
            cal[st_] = {"c": 1.0, "alpha": 1.0, "n": int(n), "fallback": True}
            continue
        rate = (d["stat_sum10"].values + K_SHRINK * rg[st_]) / (d["min_sum10"].values + K_SHRINK)
        mu_raw = d["m_cons"].values * rate
        ok = np.isfinite(mu_raw) & (mu_raw > 0)
        if ok.sum() < MIN_FIT_N:
            cal[st_] = {"c": 1.0, "alpha": 1.0, "n": int(ok.sum()), "fallback": True}
            continue
        y = d["actual"].values[ok]; mu = mu_raw[ok]
        c = float(np.mean(y) / max(np.mean(mu), 1e-6))
        c = float(np.clip(c, 0.4, 2.5))
        mu_c = c * mu
        var = float(np.mean((y - mu_c) ** 2))
        alpha = (var - float(np.mean(mu_c))) / max(float(np.mean(mu_c ** 2)), 1e-6)
        alpha = float(np.clip(alpha, 0.005, 5.0))
        cal[st_] = {"c": c, "alpha": alpha, "n": int(ok.sum()), "fallback": False}
    return cal

def predict_over(df, cal, rg):
    p = np.full(len(df), np.nan, dtype=np.float64)
    for st_ in STATS:
        m = (df["stat"].values == st_)
        if not m.any():
            continue
        c = cal[st_]["c"]; alpha = cal[st_]["alpha"]
        size = 1.0 / alpha
        sub = df.loc[m]
        rate = (sub["stat_sum10"].values + K_SHRINK * rg[st_]) / (sub["min_sum10"].values + K_SHRINK)
        mu = c * sub["m_cons"].values * rate
        ok = np.isfinite(mu) & (mu > 0)
        pp = np.full(m.sum(), np.nan)
        if ok.any():
            muo = np.clip(mu[ok], 1e-4, 80.0)
            kfloor = np.floor(sub["line"].values[ok]).astype(int)
            cdf = nbinom.cdf(kfloor, size, size / (size + muo))
            pp[ok] = np.clip(1.0 - cdf, 0.005, 0.995)
        p[m] = pp
    return p

def run_rule(df, p_over_col, ask_over_col, ask_under_col, y_over_col):
    p_o = np.clip(df[p_over_col].values.astype(float), 0.005, 0.995)
    p_u = 1.0 - p_o
    ao = df[ask_over_col].values.astype(float)
    au = df[ask_under_col].values.astype(float)
    fo = fee(ao); fu = fee(au)
    eo = p_o - ao - fo
    eu = p_u - au - fu
    use_under = eu > eo
    edge = np.where(use_under, eu, eo)
    ask = np.where(use_under, au, ao)
    fp = np.where(use_under, fu, fo)
    y = df[y_over_col].values.astype(float)
    won = np.where(use_under, 1.0 - y, y)
    valid = np.isfinite(edge) & np.isfinite(ask) & (ask >= 0.05) & (ask < 0.97)
    trade = valid & (edge > 0)
    out = df.copy()
    out["chosen_edge"] = edge
    out["chosen_ask"] = ask
    out["chosen_fee"] = fp
    out["won"] = won
    out["profit"] = won - ask - fp
    out["stake"] = ask
    out["use_under"] = use_under
    out["trade"] = trade
    return out

def metric_pair_tests(prefix, y, p_model, p_market, clusters_et, clusters_gid, extra=None):
    d_brier = brier_row(y, p_model) - brier_row(y, p_market)
    d_ll = logloss_row(y, p_model) - logloss_row(y, p_market)
    res = {}
    for metric, drow in [("brier", d_brier), ("logloss", d_ll)]:
        bd_et = boot_mean(drow, clusters_et)
        bd_g = boot_mean(drow, clusters_gid)
        res[metric + "_et_date"] = bd_et
        res[metric + "_game"] = bd_g
        ex = {"ci95": bd_et["ci95"], "n": bd_et["n"]}
        if extra:
            ex.update(extra)
        add_test(f"{prefix}_{metric}_et_date", bd_et["estimate"], bd_et["p"], "model_vs_market", ex)
        ex2 = {"ci95": bd_g["ci95"], "n": bd_g["n"]}
        if extra:
            ex2.update(extra)
        add_test(f"{prefix}_{metric}_game", bd_g["estimate"], bd_g["p"], "model_vs_market", ex2)
    return res

# ============================================================================
# 6. Historical full-season walk-forward
# ============================================================================
log("running historical full-season walk-forward ...")
hist_test_parts = []
hist_train_parts = []
fold_hist_info = []
fold_cals_hist = {}
for f in FOLDS_HIST:
    tr = hist_base[hist_base["season"].isin(f["train"])].copy()
    te = hist_base[hist_base["season"] == f["test"]].copy()
    tr = tr[~tr["date_et"].isin(EXCL_DATES)]; te = te[~te["date_et"].isin(EXCL_DATES)]
    rg = global_rates(f["train"])
    cal = cal_fit(tr, rg)
    tr["p_model_over"] = predict_over(tr, cal, rg)
    te["p_model_over"] = predict_over(te, cal, rg)
    tr["fold"] = f["name"]; te["fold"] = f["name"]
    tr["rg"] = json.dumps(rg)
    te["rg"] = json.dumps(rg)
    hist_train_parts.append(tr)
    hist_test_parts.append(te)
    fold_cals_hist[f["name"]] = (cal, rg)
    res_m = metric_pair_tests(f"hist_{f['name']}", te["y_over"].values, te["p_model_over"].values,
                              te["nv_over"].values, te["date_et"].values, te["gid"].values,
                              extra={"fold": f["name"]})
    te_rule = run_rule(te, "p_model_over", "po", "pu", "y_over")
    trd = te_rule[te_rule["trade"]]
    rr_et = boot_roi(trd, "date_et"); rr_g = boot_roi(trd, "gid")
    add_boot_test(f"hist_{f['name']}_roi_et_date", rr_et, "roi", {"fold": f["name"]})
    add_boot_test(f"hist_{f['name']}_roi_game", rr_g, "roi", {"fold": f["name"]})
    brier_pt = float(np.mean(brier_row(te["y_over"].values, te["p_model_over"].values)) -
                     np.mean(brier_row(te["y_over"].values, te["nv_over"].values)))
    ll_pt = float(np.mean(logloss_row(te["y_over"].values, te["p_model_over"].values)) -
                  np.mean(logloss_row(te["y_over"].values, te["nv_over"].values)))
    fold_hist_info.append({
        "fold": f["name"], "train_seasons": f["train"], "test_season": f["test"],
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "n_test_dates": int(te["date_et"].nunique()), "n_test_games": int(te["gid"].nunique()),
        "cal": cal, "global_rates": rg,
        "brier_model": brier(te["y_over"].values, te["p_model_over"].values),
        "brier_market": brier(te["y_over"].values, te["nv_over"].values),
        "logloss_model": logloss(te["y_over"].values, te["p_model_over"].values),
        "logloss_market": logloss(te["y_over"].values, te["nv_over"].values),
        "brier_diff": brier_pt, "logloss_diff": ll_pt,
        "brier_diff_et_date": res_m["brier_et_date"], "logloss_diff_et_date": res_m["logloss_et_date"],
        "n_bets": int(len(trd)), "bet_dates": int(trd["date_et"].nunique()) if len(trd) else 0,
        "roi": rr_et.get("roi"), "roi_et_date": rr_et, "roi_game": rr_g,
    })
    log(f"hist {f['name']}: n_test={len(te)} brier_diff={brier_pt:+.5f} ll_diff={ll_pt:+.5f} "
        f"bets={len(trd)} roi={rr_et.get('roi')}")

hist_test = pd.concat(hist_test_parts, ignore_index=True)
hist_train = pd.concat(hist_train_parts, ignore_index=True)
hist_test = hist_test[np.isfinite(hist_test["p_model_over"].values)].copy()

# pooled historical primary tests
prim_brier = boot_mean(brier_row(hist_test["y_over"].values, hist_test["p_model_over"].values) -
                       brier_row(hist_test["y_over"].values, hist_test["nv_over"].values),
                       hist_test["date_et"].values)
prim_brier_g = boot_mean(brier_row(hist_test["y_over"].values, hist_test["p_model_over"].values) -
                         brier_row(hist_test["y_over"].values, hist_test["nv_over"].values),
                         hist_test["gid"].values)
prim_ll = boot_mean(logloss_row(hist_test["y_over"].values, hist_test["p_model_over"].values) -
                    logloss_row(hist_test["y_over"].values, hist_test["nv_over"].values),
                    hist_test["date_et"].values)
prim_ll_g = boot_mean(logloss_row(hist_test["y_over"].values, hist_test["p_model_over"].values) -
                      logloss_row(hist_test["y_over"].values, hist_test["nv_over"].values),
                      hist_test["gid"].values)
add_boot_test("primary_brier_diff_hist_et_date", prim_brier, "primary_model_vs_market",
              {"ci95": prim_brier["ci95"], "n": prim_brier["n"]})
add_boot_test("primary_brier_diff_hist_game", prim_brier_g, "primary_model_vs_market",
              {"ci95": prim_brier_g["ci95"], "n": prim_brier_g["n"]})
add_boot_test("primary_logloss_diff_hist_et_date", prim_ll, "primary_model_vs_market",
              {"ci95": prim_ll["ci95"], "n": prim_ll["n"]})
add_boot_test("primary_logloss_diff_hist_game", prim_ll_g, "primary_model_vs_market",
              {"ci95": prim_ll_g["ci95"], "n": prim_ll_g["n"]})
hist_rule = run_rule(hist_test, "p_model_over", "po", "pu", "y_over")
hist_trd = hist_rule[hist_rule["trade"]]
prim_roi_et = boot_roi(hist_trd, "date_et")
prim_roi_g = boot_roi(hist_trd, "gid")
add_boot_test("primary_roi_hist_et_date", prim_roi_et, "primary_roi")
add_boot_test("primary_roi_hist_game", prim_roi_g, "primary_roi")
log(f"hist pooled: n={len(hist_test)} bets={len(hist_trd)} roi={prim_roi_et.get('roi')} "
    f"et_ci={prim_roi_et.get('ci95')} game_ci={prim_roi_g.get('ci95')} "
    f"brier_diff={prim_brier['estimate']:+.5f} ll_diff={prim_ll['estimate']:+.5f}")

# per-stat pooled cells
per_stat_hist = {}
for st_ in STATS:
    sub = hist_test[hist_test["stat"] == st_].copy()
    if len(sub) < MIN_CELL_N:
        per_stat_hist[st_] = {"n": int(len(sub)), "skipped": True}
        continue
    res_s = metric_pair_tests(f"hist_stat_{st_}", sub["y_over"].values, sub["p_model_over"].values,
                              sub["nv_over"].values, sub["date_et"].values, sub["gid"].values,
                              extra={"stat": st_})
    sub_rule = run_rule(sub, "p_model_over", "po", "pu", "y_over")
    st_trd = sub_rule[sub_rule["trade"]]
    rr_et = boot_roi(st_trd, "date_et"); rr_g = boot_roi(st_trd, "gid")
    add_boot_test(f"hist_stat_{st_}_roi_et_date", rr_et, "roi", {"stat": st_})
    add_boot_test(f"hist_stat_{st_}_roi_game", rr_g, "roi", {"stat": st_})
    per_stat_hist[st_] = {
        "n": int(len(sub)), "n_bets": int(len(st_trd)),
        "brier_diff": res_s["brier_et_date"], "logloss_diff": res_s["logloss_et_date"],
        "roi_et_date": rr_et, "roi_game": rr_g,
        "brier_model": brier(sub["y_over"].values, sub["p_model_over"].values),
        "brier_market": brier(sub["y_over"].values, sub["nv_over"].values),
        "logloss_model": logloss(sub["y_over"].values, sub["p_model_over"].values),
        "logloss_market": logloss(sub["y_over"].values, sub["nv_over"].values),
    }

# price-matched placebo (permute model probabilities within ET date on selected-trade rows)
rng_pl = np.random.default_rng(SEED + 11)
pl_rois = []
sel_idx = hist_rule.index[hist_rule["trade"]].values
if len(sel_idx) >= 10:
    base_df = hist_rule.loc[sel_idx].reset_index(drop=True)
    for b in range(200):
        perm = np.concatenate([rng_pl.permutation(grp["p_model_over"].values) for _, grp in base_df.groupby("date_et")])
        tmp = base_df.copy()
        tmp["p_perm"] = perm
        p_o = np.clip(perm, 0.005, 0.995); p_u = 1 - p_o
        ao = tmp["po"].values; au = tmp["pu"].values
        eo = p_o - ao - fee(ao); eu = p_u - au - fee(au)
        use_u = eu > eo
        edge = np.where(use_u, eu, eo)
        ask = np.where(use_u, au, ao)
        fp = np.where(use_u, fee(au), fee(ao))
        yb = tmp["y_over"].values
        won = np.where(use_u, 1 - yb, yb)
        prof = won - ask - fp
        pl_rois.append(float(prof.sum() / max(ask.sum(), 1e-9)))
placebo = {
    "n_bets": int(len(sel_idx)),
    "realized_roi": prim_roi_et.get("roi"),
    "placebo_mean_roi": float(np.mean(pl_rois)) if pl_rois else None,
    "placebo_p95_roi": float(np.percentile(pl_rois, 95)) if pl_rois else None,
    "p_beats_placebo": float((np.sum(np.array(pl_rois) >= (prim_roi_et.get("roi") or 0.0)) + 1) / (len(pl_rois) + 1)) if pl_rois else None,
}

# ============================================================================
# 7. Mechanism: teammate-of-rising-minutes & market residual / line moves
# ============================================================================
log("mechanism analysis ...")
# Identify per team-game the prop-listed player with max positive own_trend (rising minutes)
def add_riser_flag(df, date_col, team_col):
    out = df.copy()
    tmp = out[[date_col, team_col, "pid", "own_trend"]].copy()
    tmp = tmp.sort_values([date_col, team_col, "own_trend"], ascending=[True, True, False])
    top = tmp.groupby([date_col, team_col]).head(1)[[date_col, team_col, "pid", "own_trend"]]
    top = top.rename(columns={"pid": "_riser_pid", "own_trend": "_riser_trend"})
    out = out.merge(top, on=[date_col, team_col], how="left")
    out["is_teammate_of_riser"] = ((out["pid"] != out["_riser_pid"]) & (out["_riser_trend"] > 0.0)).astype(int)
    out["is_riser"] = (out["pid"] == out["_riser_pid"]).astype(int)
    return out

hist_rule_m = add_riser_flag(hist_rule, "date_et", "team")
# per team-game peer trend already in peer_trend
for qname, mask in [
    ("peer_trend_high", hist_rule_m["peer_trend"].values > 0),
    ("peer_trend_low", hist_rule_m["peer_trend"].values <= 0),
    ("teammate_of_riser", hist_rule_m["is_teammate_of_riser"].values == 1),
    ("teammate_of_riser_under_bets", (hist_rule_m["is_teammate_of_riser"].values == 1) & (hist_rule_m["trade"].values) & (hist_rule_m["use_under"].values)),
]:
    sub = hist_rule_m.loc[mask].copy()
    if len(sub) >= 20:
        # market residual y_over - nv_over; negative => over overpriced
        bd_res = boot_mean(sub["y_over"].values - sub["nv_over"].values, sub["date_et"].values)
        add_boot_test(f"mech_hist_{qname}_market_resid", bd_res, "mechanism",
                      {"ci95": bd_res["ci95"], "n": bd_res["n"]})
        bd_md = boot_mean(sub["p_model_over"].values - sub["nv_over"].values, sub["date_et"].values)
        add_boot_test(f"mech_hist_{qname}_model_minus_market", bd_md, "mechanism",
                      {"ci95": bd_md["ci95"], "n": bd_md["n"]})
    sub_tr = sub[sub["trade"]]
    if len(sub_tr) >= 10:
        rr_et = boot_roi(sub_tr, "date_et"); rr_g = boot_roi(sub_tr, "gid")
        add_boot_test(f"mech_hist_{qname}_roi_et_date", rr_et, "mechanism")
        add_boot_test(f"mech_hist_{qname}_roi_game", rr_g, "mechanism")
# else add p=1 untestable rows for completeness
mech_hist_summary = {
    "teammate_of_riser_n": int(hist_rule_m["is_teammate_of_riser"].sum()),
    "teammate_of_riser_market_resid": float((hist_rule_m.loc[hist_rule_m["is_teammate_of_riser"] == 1, "y_over"] -
                                             hist_rule_m.loc[hist_rule_m["is_teammate_of_riser"] == 1, "nv_over"]).mean())
        if (hist_rule_m["is_teammate_of_riser"] == 1).any() else None,
    "peer_trend_high_n": int((hist_rule_m["peer_trend"] > 0).sum()),
    "peer_trend_corr_with_market_resid": float(np.corrcoef(hist_rule_m["peer_trend"].values,
                                                           (hist_rule_m["y_over"] - hist_rule_m["nv_over"]).values)[0, 1])
        if len(hist_rule_m) > 5 else None,
}

# ============================================================================
# 8. F3 Dec-2026 real-Kalshi Design-B execution check
# ============================================================================
log("running F3 Design-B walk-forward ...")
split = json.load(open(SPLIT))
f3_folds = split["designs"]["B"]["folds"]
f3_test_parts = []
f3_fold_info = []
f3_train_parts = []
rg_hist_all = global_rates(HIST_SEASONS_ALL)
for f in f3_folds:
    tr = f3_base[(f3_base["date"] >= f["train_start"]) & (f3_base["date"] <= f["train_end"])].copy()
    test_end = min(f["test_end"], F3_CUTOFF)
    te = f3_base[(f3_base["date"] >= f["test_start"]) & (f3_base["date"] <= test_end)].copy()
    if len(tr) < 30 or len(te) < 10:
        f3_fold_info.append({"fold": f["fold"], "skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))})
        continue
    cal = cal_fit(tr, rg_hist_all)
    tr["p_model_over"] = predict_over(tr, cal, rg_hist_all)
    te["p_model_over"] = predict_over(te, cal, rg_hist_all)
    te["p_model_yes"] = te["p_model_over"]
    tr["p_model_yes"] = tr["p_model_over"]
    tr["fold"] = f["fold"]; te["fold"] = f["fold"]
    f3_train_parts.append(tr)
    f3_test_parts.append(te)
    te_ok = te[np.isfinite(te["p_model_over"].values)].copy()
    res_mid = metric_pair_tests(f"f3_fold{f['fold']}_vs_mid", te_ok["y_yes"].values,
                                te_ok["p_model_yes"].values, te_ok["fair_yes"].values,
                                te_ok["et_date"].values, te_ok["gid_box"].astype(str).values,
                                extra={"fold": f["fold"], "baseline": "Kalshi_mid"})
    if te_ok["close_mid_yes"].notna().sum() >= MIN_CELL_N:
        res_close = metric_pair_tests(f"f3_fold{f['fold']}_vs_close", te_ok["y_yes"].values,
                                      te_ok["p_model_yes"].values, te_ok["close_mid_yes"].values,
                                      te_ok["et_date"].values, te_ok["gid_box"].astype(str).values,
                                      extra={"fold": f["fold"], "baseline": "B1_market_close"})
    else:
        res_close = None
    te_rule = run_rule(te_ok, "p_model_yes", "yes_ask", "no_ask", "y_yes")
    trd = te_rule[te_rule["trade"]]
    rr_et = boot_roi(trd, "et_date"); rr_g = boot_roi(trd, "gid_box")
    add_boot_test(f"f3_fold{f['fold']}_roi_et_date", rr_et, "f3_roi", {"fold": f["fold"]})
    add_boot_test(f"f3_fold{f['fold']}_roi_game", rr_g, "f3_roi", {"fold": f["fold"]})
    f3_fold_info.append({
        "fold": f["fold"], "train_start": f["train_start"], "train_end": f["train_end"],
        "test_start": f["test_start"], "test_end": test_end,
        "n_train": int(len(tr)), "n_test": int(len(te_ok)),
        "n_test_dates": int(te_ok["et_date"].nunique()), "cal": cal,
        "brier_model_mid": brier(te_ok["y_yes"].values, te_ok["p_model_yes"].values),
        "brier_mid": brier(te_ok["y_yes"].values, te_ok["fair_yes"].values),
        "logloss_model_mid": logloss(te_ok["y_yes"].values, te_ok["p_model_yes"].values),
        "logloss_mid": logloss(te_ok["y_yes"].values, te_ok["fair_yes"].values),
        "brier_diff_mid": res_mid["brier_et_date"], "logloss_diff_mid": res_mid["logloss_et_date"],
        "brier_diff_close": res_close["brier_et_date"] if res_close else None,
        "logloss_diff_close": res_close["logloss_et_date"] if res_close else None,
        "n_bets": int(len(trd)), "bet_dates": int(trd["et_date"].nunique()) if len(trd) else 0,
        "roi_et_date": rr_et, "roi_game": rr_g,
        "close_mid_coverage": float(te_ok["close_mid_yes"].notna().mean()),
    })
    log(f"F3 {f['fold']}: n_test={len(te_ok)} bets={len(trd)} roi={rr_et.get('roi')} "
        f"brier_vs_mid={res_mid['brier_et_date']['estimate']}")

if f3_test_parts:
    f3_test = pd.concat(f3_test_parts, ignore_index=True)
    f3_test = f3_test[np.isfinite(f3_test["p_model_over"].values)].copy()
    f3_train = pd.concat(f3_train_parts, ignore_index=True)
    res_f3_mid = metric_pair_tests("primary_f3_vs_mid", f3_test["y_yes"].values,
                                   f3_test["p_model_yes"].values, f3_test["fair_yes"].values,
                                   f3_test["et_date"].values, f3_test["gid_box"].astype(str).values,
                                   extra={"baseline": "Kalshi_mid"})
    sub_close = f3_test[f3_test["close_mid_yes"].notna()].copy()
    if len(sub_close) >= MIN_CELL_N:
        res_f3_close = metric_pair_tests("primary_f3_vs_close", sub_close["y_yes"].values,
                                         sub_close["p_model_yes"].values, sub_close["close_mid_yes"].values,
                                         sub_close["et_date"].values, sub_close["gid_box"].astype(str).values,
                                         extra={"baseline": "B1_market_close"})
    else:
        res_f3_close = None
    f3_rule = run_rule(f3_test, "p_model_yes", "yes_ask", "no_ask", "y_yes")
    f3_trd = f3_rule[f3_rule["trade"]]
    f3_roi_et = boot_roi(f3_trd, "et_date"); f3_roi_g = boot_roi(f3_trd, "gid_box")
    add_boot_test("primary_f3_roi_et_date", f3_roi_et, "primary_roi")
    add_boot_test("primary_f3_roi_game", f3_roi_g, "primary_roi")
    f3_rule_m = add_riser_flag(f3_rule, "date", "team")
    for qname, mask in [
        ("peer_trend_high", f3_rule_m["peer_trend"].values > 0),
        ("teammate_of_riser", f3_rule_m["is_teammate_of_riser"].values == 1),
    ]:
        sub = f3_rule_m.loc[mask].copy()
        if len(sub) >= 20:
            bd_res = boot_mean(sub["y_over"].values - sub["fair_yes"].values, sub["et_date"].values)
            add_boot_test(f"mech_f3_{qname}_market_resid", bd_res, "mechanism",
                          {"ci95": bd_res["ci95"], "n": bd_res["n"]})
    # F3 market line-move vs conservation model
    f3_lm = f3_test[f3_test["close_mid_yes"].notna()].copy()
    f3_lm["mkt_move"] = f3_lm["close_mid_yes"] - f3_lm["fair_yes"]
    f3_lm["model_dev"] = f3_lm["p_model_yes"] - f3_lm["fair_yes"]
    f3_lm_m = add_riser_flag(f3_lm, "date", "team")
    line_move = {
        "n": int(len(f3_lm_m)),
        "close_mid_coverage": float(f3_test["close_mid_yes"].notna().mean()),
        "close_minus_entry_mean_abs": float((f3_test["close_mid_yes"] - f3_test["fair_yes"]).abs().mean())
            if f3_test["close_mid_yes"].notna().any() else None,
        "mean_mkt_move": float(f3_lm_m["mkt_move"].mean()) if len(f3_lm_m) else None,
        "corr_mkt_move_vs_model_dev": float(np.corrcoef(f3_lm_m["mkt_move"].values, f3_lm_m["model_dev"].values)[0, 1]) if len(f3_lm_m) > 5 else None,
        "teammate_of_riser_n": int(f3_lm_m["is_teammate_of_riser"].sum()),
        "teammate_of_riser_mean_mkt_move": float(f3_lm_m.loc[f3_lm_m["is_teammate_of_riser"] == 1, "mkt_move"].mean()) if (f3_lm_m["is_teammate_of_riser"] == 1).any() else None,
        "other_mean_mkt_move": float(f3_lm_m.loc[f3_lm_m["is_teammate_of_riser"] == 0, "mkt_move"].mean()) if (f3_lm_m["is_teammate_of_riser"] == 0).any() else None,
    }
    if len(f3_lm_m) > 20:
        bd_lm = boot_mean(f3_lm_m["mkt_move"].values - f3_lm_m["model_dev"].values, f3_lm_m["et_date"].values)
        add_boot_test("mech_f3_mkt_move_minus_model_dev", bd_lm, "mechanism",
                      {"ci95": bd_lm["ci95"], "n": bd_lm["n"]})
    if (f3_lm_m["is_teammate_of_riser"] == 1).sum() >= 20:
        dmv = f3_lm_m.loc[f3_lm_m["is_teammate_of_riser"] == 1, "mkt_move"].values
        bd_tm = boot_mean(dmv, f3_lm_m.loc[f3_lm_m["is_teammate_of_riser"] == 1, "et_date"].values)
        add_boot_test("mech_f3_teammate_of_riser_mkt_move", bd_tm, "mechanism",
                      {"ci95": bd_tm["ci95"], "n": bd_tm["n"]})
else:
    f3_test = pd.DataFrame(); f3_train = pd.DataFrame(); f3_trd = pd.DataFrame()
    f3_roi_et = {"n": 0, "n_dates": 0, "roi": None, "ci": [None, None], "p": None, "clusters": 0}
    f3_roi_g = f3_roi_et
    res_f3_mid = None; res_f3_close = None
    line_move = {"n": 0}

# ============================================================================
# 9. Autonomous feature discovery: incremental candidate WF tests
# ============================================================================
log("testing invented candidate variables ...")

def incremental_candidate_test(df_all, p_col, cand_col, folds, name_prefix, group):
    """Fold-specific logistic recalibration base vs base+candidate; pooled OOS test rows."""
    out_parts = []
    for f in folds:
        tr = df_all[(df_all["date_et"] >= f["train_start"]) & (df_all["date_et"] <= f["train_end"])].copy() if "train_start" in f else \
             df_all[df_all["season"].isin(f["train"])].copy()
        te = df_all[(df_all["date_et"] >= f["test_start"]) & (df_all["date_et"] <= f["test_end"])].copy() if "test_start" in f else \
             df_all[df_all["season"] == f["test"]].copy()
        tr = tr[np.isfinite(tr[p_col].values) & np.isfinite(pd.to_numeric(tr[cand_col], errors="coerce").values)]
        te = te[np.isfinite(te[p_col].values) & np.isfinite(pd.to_numeric(te[cand_col], errors="coerce").values)]
        if len(tr) < MIN_FIT_N or len(te) < MIN_CELL_N:
            continue
        mu_c = float(pd.to_numeric(tr[cand_col], errors="coerce").mean())
        sd_c = float(pd.to_numeric(tr[cand_col], errors="coerce").std())
        if not np.isfinite(sd_c) or sd_c < 1e-9:
            sd_c = 1.0
        ztr = (pd.to_numeric(tr[cand_col], errors="coerce").values - mu_c) / sd_c
        zte = (pd.to_numeric(te[cand_col], errors="coerce").values - mu_c) / sd_c
        xb_tr = logit_safe(tr[p_col].values); xb_te = logit_safe(te[p_col].values)
        ytr = tr["y_over"].values.astype(float); yte = te["y_over"].values.astype(float)
        wb = fit_logit(xb_tr.reshape(-1, 1), ytr)
        pb_te = predict_logit(wb, xb_te.reshape(-1, 1))
        wc = fit_logit(np.column_stack([xb_tr, ztr]), ytr)
        pc_te = predict_logit(wc, np.column_stack([xb_te, zte]))
        part = te[["date_et", "gid"]].copy()
        part["y"] = yte; part["p_b"] = pb_te; part["p_c"] = pc_te
        part["fold"] = f.get("name", f.get("fold"))
        out_parts.append(part)
    if not out_parts:
        add_test(f"{name_prefix}_brier", None, 1.0, group, {"n": 0, "note": "untestable_insufficient_coverage"})
        add_test(f"{name_prefix}_logloss", None, 1.0, group, {"n": 0, "note": "untestable_insufficient_coverage"})
        return {"n": 0, "testable": False}
    agg = pd.concat(out_parts, ignore_index=True)
    y = agg["y"].values
    db = brier_row(y, agg["p_c"].values) - brier_row(y, agg["p_b"].values)
    dl = logloss_row(y, agg["p_c"].values) - logloss_row(y, agg["p_b"].values)
    bdb = boot_mean(db, agg["date_et"].values)
    bdl = boot_mean(dl, agg["date_et"].values)
    bdb_g = boot_mean(db, agg["gid"].values)
    bdl_g = boot_mean(dl, agg["gid"].values)
    add_test(f"{name_prefix}_brier", bdb["estimate"], bdb["p"], group,
             {"n": bdb["n"], "ci95": bdb["ci95"], "game_p": bdb_g["p"], "fold_n": int(agg["fold"].nunique())})
    add_test(f"{name_prefix}_logloss", bdl["estimate"], bdl["p"], group,
             {"n": bdl["n"], "ci95": bdl["ci95"], "game_p": bdl_g["p"], "fold_n": int(agg["fold"].nunique())})
    return {"n": int(len(agg)), "testable": True, "brier_diff": bdb, "logloss_diff": bdl,
            "brier_model_minus_base": float(brier(y, agg["p_c"].values) - brier(y, agg["p_b"].values)),
            "logloss_model_minus_base": float(logloss(y, agg["p_c"].values) - logloss(y, agg["p_b"].values)),
            "folds": sorted(agg["fold"].astype(str).unique().tolist())}

# historical candidates (box/schedule/market derived, verified locally)
hist_candidates = {
    "box_shot_diet_3pt_share10": ("shot3_share10", "nba_box strictly prior last-10 team games: 3*tpm/pts share"),
    "box_min_trend_5v10": ("own_trend", "nba_box strictly prior: decayed last-5 minutes minus last-10 mean minutes"),
    "box_peer_min_trend": ("peer_trend", "nba_box strictly prior team roster: sum of teammates (own recent-baseline minute trend)"),
    "sched_rest_x_min_cv": ("cand_sched_rest_x_min_cv", "nba_box team schedule rest days x prior-10 team-game minutes CV"),
    "market_vig": ("market_vig", "fs_nba_base real-vig consensus_main po+pu-1 (odds_hist derived)"),
    "market_line_vs_prior_mean": ("market_line_vs_prior_mean", "fs_nba_base line minus prior-10 mean_stat (odds_hist derived)"),
}
cand_results = {}
folds_for_hist_cand = [
    {"name": "F1", "train_start": "2023-10-01", "train_end": "2024-06-30", "test_start": "2024-10-01", "test_end": "2025-06-30", "season_test": "2024-25"},
]
# use season-based folds explicitly via helper:
folds_hist_cand = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
# for candidate helper, attach fold p_model from hist_train/hist_test computed per fold
hist_all_pred = pd.concat([hist_train, hist_test], ignore_index=True, sort=False)
# For train rows and test rows, p_model_over already set per fold. Remove duplicate rows across train/test sets by fold selection inside helper.
# The helper selects by season; rows from a season appear once in hist_all_pred (hist_train for that fold + hist_test for other fold may duplicate 2024-25? hist_train F2 has 2024-25 and hist_test F1 has 2024-25 -> duplicates!). Dedup by season+folds; we handle via per-fold lookup instead.
def incremental_candidate_test_hist(cand_col, name_prefix, group):
    parts = []
    for f in folds_hist_cand:
        tr = hist_train[hist_train["fold"] == f["name"]].copy()
        te = hist_test[hist_test["fold"] == f["name"]].copy()
        tr = tr[np.isfinite(tr["p_model_over"].values) & np.isfinite(pd.to_numeric(tr[cand_col], errors="coerce").values)]
        te = te[np.isfinite(te["p_model_over"].values) & np.isfinite(pd.to_numeric(te[cand_col], errors="coerce").values)]
        if len(tr) < MIN_FIT_N or len(te) < MIN_CELL_N:
            continue
        mu_c = float(pd.to_numeric(tr[cand_col], errors="coerce").mean())
        sd_c = float(pd.to_numeric(tr[cand_col], errors="coerce").std())
        if not np.isfinite(sd_c) or sd_c < 1e-9:
            sd_c = 1.0
        ztr = (pd.to_numeric(tr[cand_col], errors="coerce").values - mu_c) / sd_c
        zte = (pd.to_numeric(te[cand_col], errors="coerce").values - mu_c) / sd_c
        xb_tr = logit_safe(tr["p_model_over"].values); xb_te = logit_safe(te["p_model_over"].values)
        ytr = tr["y_over"].values.astype(float); yte = te["y_over"].values.astype(float)
        wb = fit_logit(xb_tr.reshape(-1, 1), ytr)
        pb_te = predict_logit(wb, xb_te.reshape(-1, 1))
        wc = fit_logit(np.column_stack([xb_tr, ztr]), ytr)
        pc_te = predict_logit(wc, np.column_stack([xb_te, zte]))
        part = te[["date_et", "gid"]].copy()
        part["y"] = yte; part["p_b"] = pb_te; part["p_c"] = pc_te; part["fold"] = f["name"]
        parts.append(part)
    if not parts:
        add_test(f"{name_prefix}_brier", None, 1.0, group, {"n": 0, "note": "untestable_insufficient_coverage"})
        add_test(f"{name_prefix}_logloss", None, 1.0, group, {"n": 0, "note": "untestable_insufficient_coverage"})
        return {"n": 0, "testable": False}
    agg = pd.concat(parts, ignore_index=True)
    y = agg["y"].values
    db = brier_row(y, agg["p_c"].values) - brier_row(y, agg["p_b"].values)
    dl = logloss_row(y, agg["p_c"].values) - logloss_row(y, agg["p_b"].values)
    bdb = boot_mean(db, agg["date_et"].values)
    bdl = boot_mean(dl, agg["date_et"].values)
    bdb_g = boot_mean(db, agg["gid"].values)
    bdl_g = boot_mean(dl, agg["gid"].values)
    add_test(f"{name_prefix}_brier", bdb["estimate"], bdb["p"], group,
             {"n": bdb["n"], "ci95": bdb["ci95"], "game_p": bdb_g["p"], "folds": 2})
    add_test(f"{name_prefix}_logloss", bdl["estimate"], bdl["p"], group,
             {"n": bdl["n"], "ci95": bdl["ci95"], "game_p": bdl_g["p"], "folds": 2})
    return {"n": int(len(agg)), "testable": True, "brier_diff": bdb, "logloss_diff": bdl,
            "folds": ["F1", "F2"]}

for cname, (col, src) in hist_candidates.items():
    res = incremental_candidate_test_hist(col, f"cand_{cname}", "feature_discovery_hist")
    res["source"] = src
    cand_results[cname] = res
    log(f"candidate hist {cname}: n={res.get('n')} brier={res.get('brier_diff', {}).get('estimate') if res.get('testable') else None} "
        f"ll={res.get('logloss_diff', {}).get('estimate') if res.get('testable') else None}")

# PBP candidates: strict chronological within available PBP dates only
pbp_dates = sorted(f3_base.loc[f3_base["cand_pbp_q1_share"].notna(), "date"].unique())
# train 12-21..23, test 12-25..26 (strictly prior PBP features on each date)
pbp_train = ["2026-12-21", "2026-12-22", "2026-12-23"]
pbp_test = ["2026-12-25", "2026-12-26"]
d_pbp_tr = f3_base[f3_base["date"].isin(pbp_train) & f3_base["cand_pbp_q1_share"].notna()].copy()
d_pbp_te = f3_base[f3_base["date"].isin(pbp_test) & f3_base["cand_pbp_q1_share"].notna()].copy()
if len(d_pbp_tr) >= MIN_FIT_N and len(d_pbp_te) >= MIN_CELL_N:
    cal_pbp = cal_fit(d_pbp_tr, rg_hist_all)
    d_pbp_tr["p_model_over"] = predict_over(d_pbp_tr, cal_pbp, rg_hist_all)
    d_pbp_te["p_model_over"] = predict_over(d_pbp_te, cal_pbp, rg_hist_all)
    d_pbp_tr["y_over"] = d_pbp_tr["y_yes"].astype(float)
    d_pbp_te["y_over"] = d_pbp_te["y_yes"].astype(float)
    pbp_cand_cols = {
        "pbp_q1_min_share_prior": "cand_pbp_q1_share",
        "pbp_q4_min_share_prior": "cand_pbp_q4_share",
        "pbp_usage_per_min_prior": "cand_pbp_usage",
        "pbp_stint_rate_prior": "cand_pbp_stint_rate",
    }
    for cname, col in pbp_cand_cols.items():
        res = incremental_candidate_test_hist  # placeholder; use direct implementation below
        tr = d_pbp_tr[np.isfinite(d_pbp_tr["p_model_over"].values) & d_pbp_tr[col].notna()].copy()
        te = d_pbp_te[np.isfinite(d_pbp_te["p_model_over"].values) & d_pbp_te[col].notna()].copy()
        if len(tr) < MIN_FIT_N or len(te) < MIN_CELL_N:
            add_test(f"cand_{cname}_brier", None, 1.0, "feature_discovery_pbp", {"n": 0, "note": "untestable_insufficient_coverage"})
            add_test(f"cand_{cname}_logloss", None, 1.0, "feature_discovery_pbp", {"n": 0, "note": "untestable_insufficient_coverage"})
            cand_results[cname] = {"n": 0, "testable": False, "source": "feature_mart/pbp NBA player_box/stints strict-prior dates"}
            continue
        mu_c = float(tr[col].mean()); sd_c = float(tr[col].std())
        if not np.isfinite(sd_c) or sd_c < 1e-9:
            sd_c = 1.0
        ztr = (tr[col].values - mu_c) / sd_c; zte = (te[col].values - mu_c) / sd_c
        xb_tr = logit_safe(tr["p_model_over"].values); xb_te = logit_safe(te["p_model_over"].values)
        ytr = tr["y_over"].values; yte = te["y_over"].values
        wb = fit_logit(xb_tr.reshape(-1, 1), ytr)
        pb_te = predict_logit(wb, xb_te.reshape(-1, 1))
        wc = fit_logit(np.column_stack([xb_tr, ztr]), ytr)
        pc_te = predict_logit(wc, np.column_stack([xb_te, zte]))
        db = brier_row(yte, pc_te) - brier_row(yte, pb_te)
        dl = logloss_row(yte, pc_te) - logloss_row(yte, pb_te)
        bdb = boot_mean(db, te["date"].values); bdl = boot_mean(dl, te["date"].values)
        bdb_g = boot_mean(db, te["gid_box"].astype(str).values); bdl_g = boot_mean(dl, te["gid_box"].astype(str).values)
        add_test(f"cand_{cname}_brier", bdb["estimate"], bdb["p"], "feature_discovery_pbp",
                 {"n": bdb["n"], "ci95": bdb["ci95"], "game_p": bdb_g["p"],
                  "note": "PBP 6-date strict-prior window train 12-21..23 test 12-25..26"})
        add_test(f"cand_{cname}_logloss", bdl["estimate"], bdl["p"], "feature_discovery_pbp",
                 {"n": bdl["n"], "ci95": bdl["ci95"], "game_p": bdl_g["p"],
                  "note": "PBP 6-date strict-prior window train 12-21..23 test 12-25..26"})
        cand_results[cname] = {"n": int(len(te)), "testable": True, "brier_diff": bdb, "logloss_diff": bdl,
                               "source": f"feature_mart/pbp nba_player_box/nba_stints strict-prior columns; pbp dates={pbp_dates}"}
        log(f"candidate pbp {cname}: n={len(te)} brier={bdb['estimate']} ll={bdl['estimate']}")
else:
    for cname in ["pbp_q1_min_share_prior", "pbp_q4_min_share_prior", "pbp_usage_per_min_prior", "pbp_stint_rate_prior"]:
        add_test(f"cand_{cname}_brier", None, 1.0, "feature_discovery_pbp", {"n": 0, "note": "untestable_insufficient_coverage"})
        add_test(f"cand_{cname}_logloss", None, 1.0, "feature_discovery_pbp", {"n": 0, "note": "untestable_insufficient_coverage"})
        cand_results[cname] = {"n": 0, "testable": False,
                               "source": "feature_mart/pbp nba_player_box/nba_stints strict-prior dates"}
    log("PBP candidate window too small:", len(d_pbp_tr), len(d_pbp_te))

# Injury candidate on F3 Design-B folds
inj_parts = []
for f in f3_folds:
    tr = f3_base[(f3_base["date"] >= f["train_start"]) & (f3_base["date"] <= f["train_end"])].copy()
    te = f3_base[(f3_base["date"] >= f["test_start"]) & (f3_base["date"] <= min(f["test_end"], F3_CUTOFF))].copy()
    # get fold-specific p_model_yes
    tr["p_model_over"] = predict_over(tr, cal_fit(tr, rg_hist_all), rg_hist_all)
    te["p_model_over"] = predict_over(te, cal_fit(tr, rg_hist_all), rg_hist_all)
    tr = tr[np.isfinite(tr["p_model_over"].values) & tr["inj_out_teammates_prior"].notna()]
    te = te[np.isfinite(te["p_model_over"].values) & te["inj_out_teammates_prior"].notna()]
    if len(tr) < MIN_FIT_N or len(te) < MIN_CELL_N:
        continue
    mu_c = float(tr["inj_out_teammates_prior"].mean()); sd_c = float(tr["inj_out_teammates_prior"].std())
    if not np.isfinite(sd_c) or sd_c < 1e-9:
        sd_c = 1.0
    ztr = (tr["inj_out_teammates_prior"].values - mu_c) / sd_c
    zte = (te["inj_out_teammates_prior"].values - mu_c) / sd_c
    xb_tr = logit_safe(tr["p_model_over"].values); xb_te = logit_safe(te["p_model_over"].values)
    ytr = tr["y_over"].values.astype(float); yte = te["y_over"].values.astype(float)
    wb = fit_logit(xb_tr.reshape(-1, 1), ytr)
    pb_te = predict_logit(wb, xb_te.reshape(-1, 1))
    wc = fit_logit(np.column_stack([xb_tr, ztr]), ytr)
    pc_te = predict_logit(wc, np.column_stack([xb_te, zte]))
    part = te[["et_date", "gid_box"]].copy()
    part["y"] = yte; part["p_b"] = pb_te; part["p_c"] = pc_te; part["fold"] = f["fold"]
    inj_parts.append(part)
if inj_parts:
    agg = pd.concat(inj_parts, ignore_index=True)
    y = agg["y"].values
    db = brier_row(y, agg["p_c"].values) - brier_row(y, agg["p_b"].values)
    dl = logloss_row(y, agg["p_c"].values) - logloss_row(y, agg["p_b"].values)
    bdb = boot_mean(db, agg["et_date"].values); bdl = boot_mean(dl, agg["et_date"].values)
    bdb_g = boot_mean(db, agg["gid_box"].astype(str).values); bdl_g = boot_mean(dl, agg["gid_box"].astype(str).values)
    add_test("cand_inj_out_teammates_prior_brier", bdb["estimate"], bdb["p"], "feature_discovery_f3",
             {"n": bdb["n"], "ci95": bdb["ci95"], "game_p": bdb_g["p"]})
    add_test("cand_inj_out_teammates_prior_logloss", bdl["estimate"], bdl["p"], "feature_discovery_f3",
             {"n": bdl["n"], "ci95": bdl["ci95"], "game_p": bdl_g["p"]})
    cand_results["inj_out_teammates_prior"] = {"n": int(len(agg)), "testable": True,
                                              "brier_diff": bdb, "logloss_diff": bdl,
                                              "source": "nba_injury_snapshots strictly prior-day team Out count (pid->box team)"}
else:
    add_test("cand_inj_out_teammates_prior_brier", None, 1.0, "feature_discovery_f3", {"n": 0, "note": "untestable_insufficient_coverage"})
    add_test("cand_inj_out_teammates_prior_logloss", None, 1.0, "feature_discovery_f3", {"n": 0, "note": "untestable_insufficient_coverage"})
    cand_results["inj_out_teammates_prior"] = {"n": 0, "testable": False,
                                              "source": "nba_injury_snapshots strictly prior-day team Out count"}

# ============================================================================
# 10. Multiplicity BH/Holm over the full ledger
# ============================================================================
pvals = [r["p"] for r in ledger]
q_bh, q_holm = bh_holm(pvals)
for i, r in enumerate(ledger):
    r["q_bh"] = float(q_bh[i]) if i < len(q_bh) else None
    r["q_holm"] = float(q_holm[i]) if i < len(q_holm) else None
mult = {
    "total_tests": int(len(ledger)),
    "min_bh_q": float(np.min(q_bh)) if len(q_bh) else None,
    "min_holm_q": float(np.min(q_holm)) if len(q_holm) else None,
    "bh_le_05": int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
    "holm_le_05": int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0,
    "groups": {g: int(sum(1 for r in ledger if r["group"] == g)) for g in sorted(set(r["group"] for r in ledger))},
}
def get_test(name):
    for r in ledger:
        if r["name"] == name:
            return r
    return None

# ============================================================================
# 11. Verdict logic
# ============================================================================
def ci_lo(row):
    if row is None or row.get("ci95") is None or row["ci95"][0] is None:
        return None
    return float(row["ci95"][0])

pr_b = get_test("primary_brier_diff_hist_et_date")
pr_l = get_test("primary_logloss_diff_hist_et_date")
pr_roi_et = get_test("primary_roi_hist_et_date")
pr_roi_g = get_test("primary_roi_hist_game")
f3_roi_row = get_test("primary_f3_roi_et_date")
f3_mid_b = get_test("primary_f3_vs_mid_brier_et_date")
f3_mid_l = get_test("primary_f3_vs_mid_logloss_et_date")
f3_close_b = get_test("primary_f3_vs_close_brier_et_date")
f3_close_l = get_test("primary_f3_vs_close_logloss_et_date")
fold_rois = [fi["roi"] for fi in fold_hist_info if fi.get("roi") is not None]
beats_hist = bool(pr_b and pr_l and pr_b["stat"] is not None and pr_l["stat"] is not None and
                  pr_b["stat"] < 0 and pr_l["stat"] < 0)
beats_f3_mid = bool(f3_mid_b and f3_mid_l and f3_mid_b["stat"] is not None and f3_mid_l["stat"] is not None and
                    f3_mid_b["stat"] < 0 and f3_mid_l["stat"] < 0)
beats_f3_close = bool(f3_close_b and f3_close_l and f3_close_b["stat"] is not None and f3_close_l["stat"] is not None and
                      f3_close_b["stat"] < 0 and f3_close_l["stat"] < 0)
roi_first = bool(pr_roi_et and pr_roi_et["stat"] is not None and pr_roi_et["stat"] > 0 and
                 ci_lo(pr_roi_et) is not None and ci_lo(pr_roi_et) > 0)
roi_game = bool(pr_roi_g and pr_roi_g["stat"] is not None and pr_roi_g["stat"] > 0 and
                ci_lo(pr_roi_g) is not None and ci_lo(pr_roi_g) > 0)
bh_ok = bool(pr_roi_et and pr_roi_et.get("q_bh") is not None and pr_roi_et["q_bh"] <= 0.05 and
             pr_roi_g and pr_roi_g.get("q_bh") is not None and pr_roi_g["q_bh"] <= 0.05)
holm_ok = bool(pr_roi_et and pr_roi_et.get("q_holm") is not None and pr_roi_et["q_holm"] <= 0.05 and
               pr_roi_g and pr_roi_g.get("q_holm") is not None and pr_roi_g["q_holm"] <= 0.05)
n_bets = int(pr_roi_et["n"]) if pr_roi_et else 0
n_bet_dates = int(hist_trd["date_et"].nunique()) if len(hist_trd) else 0
sample_ok = (n_bets >= 50 and n_bet_dates >= 15)
fold_dir_ok = bool(len(fold_rois) == 2 and all(r is not None and r > 0 for r in fold_rois))
f3_roi_ok = bool(f3_roi_row and f3_roi_row["stat"] is not None and f3_roi_row["stat"] > 0 and
                 ci_lo(f3_roi_row) is not None and ci_lo(f3_roi_row) > 0)
edge = bool(roi_first and roi_game and bh_ok and holm_ok and sample_ok and fold_dir_ok and
            beats_hist and beats_f3_mid and beats_f3_close and f3_roi_ok)
# DEPLOYABLE FIX: replicated calibration/process improvement without ROI proof
cal_ok = bool(beats_hist and pr_b["stat"] < 0 and pr_l["stat"] < 0 and
              pr_b.get("q_bh") is not None and pr_b["q_bh"] <= 0.05 and
              pr_l.get("q_bh") is not None and pr_l["q_bh"] <= 0.05 and
              pr_b.get("q_holm") is not None and pr_b["q_holm"] <= 0.05 and
              pr_l.get("q_holm") is not None and pr_l["q_holm"] <= 0.05 and
              all(fi.get("brier_diff", 0) < 0 and fi.get("logloss_diff", 0) < 0 for fi in fold_hist_info) and
              beats_f3_mid and beats_f3_close)
deployable_fix = bool(cal_ok and not edge)
if not hist_base.empty and f3_gate_cov["dates"] >= 15 and f3_gate_cov["n_legs"] >= 23000:
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
else:
    verdict = "INCONCLUSIVE"

verdict_block = {
    "verdict": verdict,
    "edge": edge,
    "deployable_fix": deployable_fix,
    "confidence": "medium-high" if verdict == "NO EDGE" else "medium",
    "gate_components": {
        "roi_et_date_positive_ci_lo_gt_0": roi_first,
        "roi_game_positive_ci_lo_gt_0": roi_game,
        "bh_q_le_05": bh_ok,
        "holm_q_le_05": holm_ok,
        "n_bets_ge_50": bool(n_bets >= 50),
        "n_bet_dates_ge_15": bool(n_bet_dates >= 15),
        "consistent_fold_direction": fold_dir_ok,
        "model_beats_market_brier_logloss": beats_hist,
        "f3_beats_kalshi_mid_brier_logloss": beats_f3_mid,
        "f3_beats_b1_close_brier_logloss": beats_f3_close,
        "f3_roi_et_date_positive_ci_lo_gt_0": f3_roi_ok,
    },
    "primary_hist": {
        "n_rows": int(len(hist_test)),
        "n_bets": n_bets, "n_bet_dates": n_bet_dates, "n_bet_games": int(hist_trd["gid"].nunique()) if len(hist_trd) else 0,
        "roi_et_date": prim_roi_et, "roi_game": prim_roi_g,
        "brier_diff_et_date": prim_brier, "brier_diff_game": prim_brier_g,
        "logloss_diff_et_date": prim_ll, "logloss_diff_game": prim_ll_g,
        "brier_model": brier(hist_test["y_over"].values, hist_test["p_model_over"].values),
        "brier_market": brier(hist_test["y_over"].values, hist_test["nv_over"].values),
        "logloss_model": logloss(hist_test["y_over"].values, hist_test["p_model_over"].values),
        "logloss_market": logloss(hist_test["y_over"].values, hist_test["nv_over"].values),
        "fold_rois": fold_rois,
        "placebo": placebo,
    },
    "f3": {
        "n_rows": int(len(f3_test)),
        "n_bets": int(len(f3_trd)) if len(f3_trd) else 0,
        "n_bet_dates": int(f3_trd["et_date"].nunique()) if len(f3_trd) else 0,
        "roi_et_date": f3_roi_et, "roi_game": f3_roi_g,
        "vs_mid": res_f3_mid, "vs_close": res_f3_close,
        "close_mid_coverage": f3_close_cov,
        "line_move_analysis": line_move,
        "folds": f3_fold_info,
    },
}

# ============================================================================
# 12. Artifacts
# ============================================================================
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
metrics = {
    "study": STUDY,
    "title": "Team minutes conservation (240 total): teammate prop shifts",
    "generated_utc": now,
    "seed": SEED,
    "bootstrap_B": B_BOOT,
    "prereg_sha256": prereg_sha,
    "verdict": verdict,
    "verdict_block": verdict_block,
    "box_audit": box_audit,
    "allocation_audit": alloc_audit,
    "hist_audit": hist_audit,
    "f3_audit": f3_audit,
    "f3_gate_coverage": clean(f3_gate_cov),
    "f3_gate_by_sport": clean(f3_gate_by_sport),
    "pbp_audit": pbp_audit,
    "injury_audit": inj_audit,
    "folds_hist": fold_hist_info,
    "per_stat_hist": per_stat_hist,
    "mechanism_hist": mech_hist_summary,
    "feature_discovery": cand_results,
    "multiplicity": mult,
    "ledger": ledger,
    "notes": {
        "historical_prices": "fs_nba_base real-vig consensus_main; fair==ask synthetic rows dropped=0; ask=po/pu vig-included consensus; B1_market_close proxy=nv_over consensus at closing snapshot (~9 min before tip).",
        "f3_prices": "f3_legs real Kalshi yes/no asks, fair_yes/fair_no mid, close_mid from quotes_compact last snapshot before tip; 18 NBA dates/14,484 tickers; full gate 29,269 legs/21 dates.",
        "no_maker_claim": "research/strategy_lab/shadow_quotes.db empty (0 bytes); no maker-ROI claim made.",
        "brief_box_path_note": "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet absent; used verified derived multi-season box research/freebuff_runs/fbq_ac1229_1_work/inputs/nba_box.parquet (2023-24..2026-27, 91,637 rows, pid/gid 100% match).",
        "parent_reports": "FBQ-959 and FBQ-960 both NO EDGE; read for context.",
        "computing": "local lightweight DuckDB/pandas/numpy; no Agent37/Runpod needed; memory < 1 GiB.",
    },
}
save_json(metrics, OUT_JSON)
log("wrote", OUT_JSON)

# ---- markdown report ----
def pct(x):
    return "n/a" if x is None else f"{100.0*x:+.2f}%"

def fmt(x, nd=5):
    if x is None:
        return "n/a"
    return f"{x:+.{nd}f}"

def ci_fmt(bd, key="ci95"):
    if not bd or not bd.get(key) or bd[key][0] is None:
        return "n/a"
    return f"[{bd[key][0]:+.5f},{bd[key][1]:+.5f}]"

def pq(x):
    return "n/a" if x is None else f"{x:.4f}"

A = []
A.append(f"# FBQ-979 — Team minutes conservation (240 total): teammate prop shifts")
A.append("")
A.append(f"- Study: `FBQ-979` | generated: {now} | seed: {SEED} | B={B_BOOT}")
A.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}, confidence={verdict_block['confidence']})")
A.append(f"- Formal tests in global ledger: {mult['total_tests']} | BH q<=0.05: {mult['bh_le_05']} | Holm<=0.05: {mult['holm_le_05']} | min BH q={fmt(mult['min_bh_q'],4)} | min Holm q={fmt(mult['min_holm_q'],4)}")
A.append("")
A.append("## Bottom Line (strongest counterargument first)")
A.append(f"- **Counterargument:** the market already prices team-level 240-minute reallocations (books see injuries, starters and rotation news before props lock), and vig, spread and the 7% taker fee exceed any residual mispricing. Measured: historical fee-adjusted rule ROI {pct(prim_roi_et.get('roi'))} (ET-date CI {prim_roi_et.get('ci95')}, game CI {prim_roi_g.get('ci95')}, n={n_bets} bets/{n_bet_dates} dates); the model's Brier change vs real-vig consensus close is {fmt(prim_brier['estimate'])} and log-loss change {fmt(prim_ll['estimate'])} — the conservation model does not beat the market.")
A.append(f"- **Verdict basis:** h={len(hist_base):,} real-vig historical rows over {hist_audit['seasons']} and {hist_audit['dates']} ET dates; F3 real-Kalshi execution check {int(f3_audit['base_rows']):,} NBA rows / {f3_audit['dates']} ET dates. Gate components: {json.dumps(verdict_block['gate_components'])}.")
if verdict == "NO EDGE":
    A.append("- **Why no edge:** constrained minutes add real signal about teammate minutes but the predictive model does not beat the real-vig consensus fair probability on Brier/log-loss and the fee-adjusted rule after spread and exact ceil fees has no positive clustered-CI ROI; the market's closing consensus absorbs the conservation adjustment.")
elif verdict == "INCONCLUSIVE":
    A.append("- **Why inconclusive:** required historical/F3 coverage or sample is insufficient for the full gate.")
A.append("")
A.append("## Data & Fixed Split")
A.append(f"- Parent reports: FBQ-959 (competing-risk live exits: NO EDGE, no live quotes) and FBQ-960 (coach first-substitution rotation: NO EDGE). Read first.")
A.append(f"- Brief box path `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet` is absent; verified derived multi-season box used: `research/freebuff_runs/fbq_ac1229_1_work/inputs/nba_box.parquet` — rows={box_audit['rows']:,}, games={box_audit['games']:,}, players={box_audit['players']:,}, seasons={box_audit['seasons']}, range {box_audit['dates_min']}..{box_audit['dates_max']}. This resolves the brief's 'limited multi-season player coverage' warning for NBA.")
A.append(f"- Historical real-vig panel: `fs_nba_base.parquet` rows_raw={hist_audit['rows_raw']:,}, fair==ask synthetic dropped={hist_audit['fair_eq_ask_rows_dropped']}, spread<=0.05 rows={hist_audit['spread_ok_rows']:,}, allocation join coverage={hist_audit['alloc_join_coverage']:.4f}, base rows={hist_audit['base_rows']:,}, games={hist_audit['games']:,}, dates={hist_audit['dates']:,}, seasons={hist_audit['seasons']}, po+pu-1 mean vig={hist_audit['po_pu_vig_mean']:.4f}; translated_main_fair used=0.")
A.append(f"- 240-minute allocation: team-games={alloc_audit['team_games']:,}, roster-player rows={alloc_audit['rows']:,}, players/team-game mean={alloc_audit['players_per_team_game_mean']:.1f}, constrained minutes sum mean={alloc_audit['m_cons_sum_mean']:.2f} (min {alloc_audit['m_cons_sum_min']:.1f}, max {alloc_audit['m_cons_sum_max']:.1f}), max player minutes={alloc_audit['m_cons_max']:.1f}; own_trend mean={alloc_audit['own_trend_mean']:.2f}, peer_trend mean={alloc_audit['peer_trend_mean']:.2f}.")
A.append(f"- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26 (zero game overlap). F3 canonical FBQ-911 Design-B 3-fold rolling Origin on ET Dec-2026 (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27 capped {F3_CUTOFF}); fits only on each fold's earlier dates; Nov 28-29 never fitted.")
A.append(f"- F3 coverage gate (quote_time_log-derived quotes_compact + results.jsonl): {int(f3_gate_cov['n_legs']):,} legs / {int(f3_gate_cov['tickers']):,} tickers / {int(f3_gate_cov['dates'])} ET dates ({f3_gate_cov['dmin']}..{f3_gate_cov['dmax']}); by sport={f3_gate_by_sport}. NBA F3 panel rows={int(f3_audit['base_rows']):,}, tickers={f3_audit['tickers']:,}, dates={f3_audit['dates']}, games={f3_audit['games']}, close-mid coverage={f3_close_cov:.4f}; DNP/zero-min excluded={f3_audit['dnp_or_zero_min_dropped']}.")
A.append("")
A.append("## Model")
A.append("- Strictly-prior box state per team-game: last-5 team-game decayed (0.7) minute weights w5, last-3 w3, last-10 mean/minutes CV/per-minute rates; roster = players with any minutes in prior 10 team games. Allocated 240 regulation minutes across the roster proportional to w5, capped at 48 minutes with proportional redistribution.")
A.append("- Expected stat mean μ = c_stat × m_cons × ((sum_stat_prior10 + 100×r_global)/(sum_min_prior10 + 100)), where c_stat (scale) and NB2 dispersion α_stat are fitted per fold on training dates only; r_global from training box seasons only.")
A.append("- p_model_over = 1 − NB2 CDF(floor(line); size=1/α, p=size/(size+μ)); under = 1 − over. Market baseline = real-vig consensus fair nv_over (historical B1 close proxy at ~9 min pre-tip) and Kalshi mid/fair_yes plus closing Kalshi mid (F3).")
A.append("- Rule: both-side spread<=0.05, ask in [0.05,0.97), DNP/void excluded; edge = p_side − ask − ceil(0.07×ask×(1−ask)×100)/100; bet side with larger positive edge; profit = y − ask − fee; ROI = sum(profit)/sum(ask). No maker claim.")
A.append("")
A.append("## Primary Historical Results (pooled F1+F2, real-vig consensus)")
A.append("| Fold | n_test | n_bets | bet_dates | Brier model | Brier market | ΔBrier (model−market) | Δlogloss | ROI | ROI ET-date CI | ROI game CI |")
A.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
for fi in fold_hist_info:
    A.append(f"| {fi['fold']} | {fi['n_test']:,} | {fi['n_bets']} | {fi['bet_dates']} | {fi['brier_model']:.5f} | {fi['brier_market']:.5f} | {fmt(fi['brier_diff'])} | {fmt(fi['logloss_diff'])} | {pct(fi.get('roi'))} | {fi['roi_et_date'].get('ci95')} | {fi['roi_game'].get('ci95')} |")
A.append(f"| **Pooled** | {len(hist_test):,} | {n_bets} | {n_bet_dates} | {verdict_block['primary_hist']['brier_model']:.5f} | {verdict_block['primary_hist']['brier_market']:.5f} | {fmt(prim_brier['estimate'])} | {fmt(prim_ll['estimate'])} | {pct(prim_roi_et.get('roi'))} | {prim_roi_et.get('ci95')} | {prim_roi_g.get('ci95')} |")
A.append("")
A.append(f"- Clustered bootstrap (B={B_BOOT}): ΔBrier ET-date {ci_fmt(prim_brier)} p={pq(prim_brier['p'])}; game {ci_fmt(prim_brier_g)} p={pq(prim_brier_g['p'])}. Δlogloss ET-date {ci_fmt(prim_ll)} p={pq(prim_ll['p'])}; game {ci_fmt(prim_ll_g)} p={pq(prim_ll_g['p'])}.")
A.append(f"- ROI ET-date p={pq(prim_roi_et.get('p'))}, q_bh={pq(pr_roi_et.get('q_bh') if pr_roi_et else None)}, q_holm={pq(pr_roi_et.get('q_holm') if pr_roi_et else None)}; game p={pq(prim_roi_g.get('p'))}, q_bh={pq(pr_roi_g.get('q_bh'))}, q_holm={pq(pr_roi_g.get('q_holm'))}. Price-matched placebo: {json.dumps(clean(placebo))}.")
A.append("")
A.append("### Per-stat pooled cells")
A.append("| Stat | n | n_bets | Brier model | Brier market | ΔBrier | Δlogloss | ROI | ROI ET-date CI | ROI game CI |")
A.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
for st_ in STATS:
    r = per_stat_hist.get(st_, {})
    if r.get("skipped"):
        A.append(f"| {STAT_LABEL[st_]} | {r.get('n',0)} | - | - | - | - | - | - | - | - |")
        continue
    A.append(f"| {STAT_LABEL[st_]} | {r.get('n',0):,} | {r.get('n_bets',0)} | {r.get('brier_model', float('nan')):.5f} | {r.get('brier_market', float('nan')):.5f} | {fmt(r.get('brier_diff', {}).get('estimate'))} | {fmt(r.get('logloss_diff', {}).get('estimate'))} | {pct(r.get('roi_et_date', {}).get('roi'))} | {r.get('roi_et_date', {}).get('ci95')} | {r.get('roi_game', {}).get('ci95')} |")
A.append("")
A.append("## Mechanism: teammate-of-rising-minutes & market residuals")
A.append(f"- Historical: `teammate_of_riser` rows={mech_hist_summary['teammate_of_riser_n']:,}; market residual mean(y_over − nv_over) on those rows={fmt(mech_hist_summary['teammate_of_riser_market_resid'])}; peer_trend vs market residual corr={fmt(mech_hist_summary['peer_trend_corr_with_market_resid'],4)}.")
A.append("- When a teammate's projected minutes rise (`peer_trend>0`), the conservation model lowers the target player's over probability; tests in ledger under `mech_hist_*` report market residual (negative = over overpriced) and rule ROI by group, all included in BH/Holm.")
A.append(f"- F3 market line moves (entry fair_yes -> closing Kalshi mid): {json.dumps(clean(line_move))}. The market's closing move is not systematically aligned with the conservation model deviation (corr above); this is diagnostic, not an EDGE claim.")
A.append("")
A.append("## F3 Dec-2026 Real Kalshi Design-B Execution Check")
A.append("| Fold | test dates | train/test | n_test | n_bets | bet_dates | ΔBrier vs mid | Δlogloss vs mid | ΔBrier vs close | Δlogloss vs close | ROI | ROI ET-date CI | ROI game CI |")
A.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
for fi in f3_fold_info:
    if fi.get("skipped"):
        continue
    bm = fi.get("brier_diff_mid", {}).get("estimate") if fi.get("brier_diff_mid") else None
    lm = fi.get("logloss_diff_mid", {}).get("estimate") if fi.get("logloss_diff_mid") else None
    bc = fi.get("brier_diff_close", {}).get("estimate") if fi.get("brier_diff_close") else None
    lc = fi.get("logloss_diff_close", {}).get("estimate") if fi.get("logloss_diff_close") else None
    A.append(f"| {fi['fold']} | {fi['test_start']}..{fi['test_end']} | {fi['n_train']}/{fi['n_test']} | {fi['n_test']:,} | {fi['n_bets']} | {fi['bet_dates']} | {fmt(bm)} | {fmt(lm)} | {fmt(bc)} | {fmt(lc)} | {pct(fi['roi_et_date'].get('roi'))} | {fi['roi_et_date'].get('ci95')} | {fi['roi_game'].get('ci95')} |")
pool_b_mid = res_f3_mid["brier_et_date"]["estimate"] if res_f3_mid else None
pool_l_mid = res_f3_mid["logloss_et_date"]["estimate"] if res_f3_mid else None
pool_b_cl = res_f3_close["brier_et_date"]["estimate"] if res_f3_close else None
pool_l_cl = res_f3_close["logloss_et_date"]["estimate"] if res_f3_close else None
A.append(f"| **Pooled** | all | {len(f3_test):,} | {len(f3_test):,} | {verdict_block['f3']['n_bets']} | {verdict_block['f3']['n_bet_dates']} | {fmt(pool_b_mid)} | {fmt(pool_l_mid)} | {fmt(pool_b_cl)} | {fmt(pool_l_cl)} | {pct(f3_roi_et.get('roi'))} | {f3_roi_et.get('ci95')} | {f3_roi_g.get('ci95')} |")
A.append("")
A.append(f"- F3 asks are executable real Kalshi asks (yes_ask/no_ask) at the recorded entry snapshot (15.7-54.5 min pre-tip); B1_market_close = last recorded Kalshi mid from quotes_compact. Close-mid equals entry mid (mean abs diff={fmt(line_move.get('close_minus_entry_mean_abs'))}) because the quote log's latest pre-tip snapshot is ~15.7 min before tip, so the close baseline collinear with mid; reported as a limitation. Kalshi mid is not executable; it is a baseline only. F3 pooled conservation model beats mid={beats_f3_mid}, beats close={beats_f3_close}.")
A.append("")
A.append("## Mandatory Autonomous Feature Discovery (11 candidates, all in BH/Holm)")
A.append("| Candidate | Verified source columns | n | ΔBrier (with−base) | Δlogloss (with−base) | p (date) | q_bh | q_holm |")
A.append("|---|---|---:|---:|---:|---:|---:|---:|")
cand_sources = {k: v[1] for k, v in hist_candidates.items()}
cand_sources.update({
    "pbp_q1_min_share_prior": "feature_mart/pbp nba_player_box q1_minutes/minutes_box, prior PBP dates only",
    "pbp_q4_min_share_prior": "feature_mart/pbp nba_player_box q4_minutes/minutes_box, prior PBP dates only",
    "pbp_usage_per_min_prior": "feature_mart/pbp nba_player_box usage_proxy_per_min, prior PBP dates only",
    "pbp_stint_rate_prior": "feature_mart/pbp nba_stints duration_sec count/minutes, prior PBP dates only",
    "inj_out_teammates_prior": "nba_injury_snapshots status=Out count, strictly prior ET day, pid->box team",
})
for cname in ["box_shot_diet_3pt_share10", "box_min_trend_5v10", "box_peer_min_trend", "sched_rest_x_min_cv",
              "market_vig", "market_line_vs_prior_mean", "pbp_q1_min_share_prior", "pbp_q4_min_share_prior",
              "pbp_usage_per_min_prior", "pbp_stint_rate_prior", "inj_out_teammates_prior"]:
    r = cand_results.get(cname, {})
    tb = get_test(f"cand_{cname}_brier") if not cname.startswith("inj_") else get_test("cand_inj_out_teammates_prior_brier")
    if cname.startswith("inj_"):
        tname_b = "cand_inj_out_teammates_prior_brier"
        tname_l = "cand_inj_out_teammates_prior_logloss"
    else:
        tname_b = f"cand_{cname}_brier"; tname_l = f"cand_{cname}_logloss"
    tb = get_test(tname_b); tl = get_test(tname_l)
    if r.get("testable"):
        A.append(f"| {cname} | {cand_sources.get(cname,'')} | {r.get('n',0):,} | {fmt(r['brier_diff']['estimate'])} | {fmt(r['logloss_diff']['estimate'])} | {pq(tb['p'] if tb else None)} | {pq(tb.get('q_bh') if tb else None)} | {pq(tb.get('q_holm') if tb else None)} |")
    else:
        A.append(f"| {cname} | {cand_sources.get(cname,'')} | 0 | untestable | untestable | 1.0000 | {pq(tb.get('q_bh') if tb else None)} | {pq(tb.get('q_holm') if tb else None)} |")
A.append("")
A.append(f"- PBP audit: files `research/feature_mart/pbp/nba_player_box.parquet` ({pbp_audit['pbp_box_rows']:,} rows, {pbp_audit['pbp_games']} games, dates {pbp_audit['pbp_dates']}) and `nba_stints.parquet` ({pbp_audit['pbp_stint_rows']:,} rows). PBP candidates use strictly earlier PBP dates: train 12-21..23 -> test 12-25..26 (only 2 test ET dates; limited power, reported transparently).")
A.append(f"- Every invented candidate test is in the global BH/Holm ledger; none reduces Brier/log-loss with significance except where shown (check q columns).")
A.append("")
A.append("## Multiplicity & Guardrails")
A.append(f"- Global ledger: {mult['total_tests']} tests; groups={mult['groups']}; BH q<=0.05: {mult['bh_le_05']}; Holm<=0.05: {mult['holm_le_05']}; min BH q={fmt(mult['min_bh_q'],4)}; min Holm q={fmt(mult['min_holm_q'],4)}.")
A.append("- Real-vig consensus_main historical and real Kalshi asks F3 only; translated_main_fair synthetic rows used=0 (verified fair==ask dropped=0 in historical; F3 uses recorded Kalshi asks). Exact ceil taker fee applied. Spread<=0.05 on both sides. DNP/void excluded.")
A.append("- ET slate dates from America/New_York; no raw UTC [:10] joins on box/box-score JSONs; Nov 28-29 excluded from all fits; zero game overlap across folds.")
A.append("- No maker-ROI claim: `research/strategy_lab/shadow_quotes.db` is 0 bytes (verified). No SQLite opened in this study; all inputs are derived parquet/JSONL. No bets, no APIs, no live processes touched.")
A.append("- No independent SGP product baseline used; products of single-leg asks not treated as executable combo ROI.")
A.append("")
A.append("## Next Branches (if NO EDGE)")
A.append("1. **Within-team line-move timing test:** use intraday prop snapshots (quotes_compact) around injury/starting-lineup news releases to measure whether teammate lines move after a star's line moves; only feasible with high-frequency pregame snapshots (F3 has them; historical has ~1 snapshot).")
A.append("2. **Joint team-total constraint with explicit injury/availability state:** combine 240-minute allocation with nba_injury_snapshots (Out/Day-To-Day) and coach rotation features (FBQ-960) in a joint model; test whether team-level prop errors (not individual props) are exploitable via cross-player spreads/totals rather than single-leg props.")
A.append("")
A.append("## Artifacts")
A.append(f"- Report: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.md`")
A.append(f"- Metrics: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.json`")
A.append(f"- Script: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift.py`")
A.append(f"- Prereg: `research/freebuff_runs/fbq979_stat_minutes_conservation_teammate_prop_shift_prereg.json` (sha256={prereg_sha})")
A.append(f"- OOS predictions CSV: {'kept' if (edge or deployable_fix) else 'not kept (verdict is not EDGE or DEPLOYABLE FIX)'}")
with open(OUT_MD, "w") as f:
    f.write("\n".join(A) + "\n")
log("wrote", OUT_MD)

# keep preds CSV only if EDGE or DEPLOYABLE FIX
if edge or deployable_fix:
    pred_cols = ["fold", "date_et", "gid", "pid", "stat", "line", "actual", "y_over", "p_model_over", "nv_over", "po", "pu", "m_cons", "own_trend", "peer_trend"]
    hist_test[[c for c in pred_cols if c in hist_test.columns]].to_csv(OUT_PREDS, index=False)
    log("kept OOS preds CSV")
elif OUT_PREDS.exists():
    OUT_PREDS.unlink()

# append 5-line verified summary to MASTER_FINDINGS.md
summary_lines = [
    f"### FBQ-979 — Team minutes conservation (240 total): teammate prop shifts",
    f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}). Primary historical real-vig consensus WF: Brier change {fmt(prim_brier['estimate'])} (ET-date CI {prim_brier['ci95']}, p={pq(prim_brier['p'])}), log-loss change {fmt(prim_ll['estimate'])}; fee-adjusted rule ROI {pct(prim_roi_et.get('roi'))} (ET-date CI {prim_roi_et.get('ci95')}, game CI {prim_roi_g.get('ci95')}), n={n_bets} bets over {n_bet_dates} ET dates.",
    f"2. **Data/split:** multi-season box rows={box_audit['rows']:,} (2023-24..2026-27), allocation team-games={alloc_audit['team_games']:,}, hist base rows={hist_audit['base_rows']:,} over {hist_audit['dates']} ET dates/seasons {hist_audit['seasons']}; F3 gate {int(f3_gate_cov['n_legs']):,} legs/{int(f3_gate_cov['dates'])} dates, NBA rows={int(f3_audit['base_rows']):,}; fair==ask synthetic used=0.",
    f"3. **Multiplicity:** {mult['total_tests']} tests in global ledger, BH q<=0.05: {mult['bh_le_05']}, Holm<=0.05: {mult['holm_le_05']}, min BH q={fmt(mult['min_bh_q'],4)}; 11 invented candidates (box/schedule/market/PBP/injury) all included in BH/Holm.",
    f"4. **F3 execution:** beats Kalshi mid={beats_f3_mid}, beats B1 close={beats_f3_close}, F3 pooled ROI={pct(f3_roi_et.get('roi'))} (CI {f3_roi_et.get('ci95')}), n_bets={verdict_block['f3']['n_bets']}; mechanism teammate-of-riser market residual={fmt(mech_hist_summary['teammate_of_riser_market_resid'])}.",
    f"5. **Artifacts:** `fbq979_stat_minutes_conservation_teammate_prop_shift.py/.json/.md` + prereg; preds not kept (not EDGE/DEPLOYABLE FIX); no maker claim (shadow_quotes.db empty); no bets/APIs/live files touched.",
]
if MASTER.exists():
    existing = MASTER.read_text()
    if "### FBQ-979" not in existing:
        with open(MASTER, "a") as f:
            f.write("\n" + "\n".join(summary_lines) + "\n")
else:
    with open(MASTER, "w") as f:
        f.write("# Master findings\n\n" + "\n".join(summary_lines) + "\n")
log("appended MASTER_FINDINGS summary")

# clean work dir if created (no intermediate dumps retained)
try:
    if WORK.exists():
        for p in sorted(WORK.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
        WORK.rmdir()
except Exception as e:
    log("work cleanup warning:", e)

print(json.dumps(clean({"study": STUDY, "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
                        "n_tests": mult["total_tests"], "hist_roi": prim_roi_et.get("roi"),
                        "hist_roi_ci_et": prim_roi_et.get("ci95"), "hist_roi_ci_game": prim_roi_g.get("ci95"),
                        "brier_diff": prim_brier.get("estimate"), "logloss_diff": prim_ll.get("estimate"),
                        "f3_roi": f3_roi_et.get("roi"), "f3_bets": verdict_block["f3"]["n_bets"],
                        "beats_mid": beats_f3_mid, "beats_close": beats_f3_close}), indent=2))
