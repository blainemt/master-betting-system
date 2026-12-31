#!/usr/bin/env python3
"""FBQ-1010: Dirichlet usage redistribution after confirmed NBA absences.

Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no bets,
no trading APIs, no live files touched. All writes under research/freebuff_runs/.
Preregistered before scoring in
research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_prereg.json.

Primary model: Dirichlet allocation of team minutes (240) and field-goal attempts
(FGA shares) conditioned on absences known before tip (historical proxy: missed
previous team game with soft probability q fitted on training seasons only;
Dec-2026 F3: max(proxy q, real pre-tip injury snapshot Out/Suspension = 1)),
empirical-Bayes shrinkage lambda toward zero, NB2 predictive distribution, blended
conservatively into real-vig market probabilities (w tuned on training folds only).
Secondary H1 (unshrunk), H3 (bounded log-odds offset correction to market), plus
diagnostic separation of FBQ-979 allocation vs probability-link error, and 10
autonomous feature candidates (all included in global BH/Holm ledger).
"""
from __future__ import annotations

import json
import math
import os
import time
import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import nbinom

T0 = time.time()
STUDY = "FBQ-1010"
ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
STEM = "fbq1010_stat_dirichlet_usage_conservation"
PREREG = RUN / f"{STEM}_prereg.json"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
OUT_PREDS = RUN / f"{STEM}_preds.csv"
WORK = RUN / "fbq1010_work"
WORK.mkdir(parents=True, exist_ok=True)
(WORK / "duck_tmp").mkdir(exist_ok=True)

BOX_LAKE = ROOT / "data/lake/sport=nba/table=player_box/season=*/part.parquet"
HIST = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
F3_LEGS = RUN / "fbq_fs_20261229_1702_0109_longshot_work/inputs/f3_legs.parquet"
QUOTES = RUN / "fbq950_work/quotes_compact.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
INJ = ROOT / "research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"

SEED = 10102026
B_BOOT = 2000
STATS = ["pts", "reb", "ast", "tpm"]
F3_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
EXCL_DATES = {"2026-11-28", "2026-11-29"}
F3_CUTOFF = "2026-12-26"
F3_GATE_START = "2026-12-03"
K0 = 100.0
DECAY = 0.7
CAP_MIN = 48.0
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS_HIST = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_FOLDS = [
    {"name": "F3_1", "train_end": "2026-12-06", "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"name": "F3_2", "train_end": "2026-12-13", "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"name": "F3_3", "train_end": "2026-12-19", "test_start": "2026-12-21", "test_end": "2026-12-26"},
]

LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(f"[{time.time() - T0:6.1f}s] {s}")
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


def fit_logit_offset(X, y, offset, l2=1e-6, iters=40):
    X = np.asarray(X, float); y = np.asarray(y, float); offset = np.asarray(offset, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    n, k = X.shape
    w = np.zeros(k)
    for _ in range(iters):
        eta = offset + X @ w
        p = expit(np.clip(eta, -30, 30))
        W = np.clip(p * (1 - p), 1e-6, None)
        g = X.T @ (y - p) - l2 * w
        H = (X.T * W) @ X + l2 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w


def predict_logit_offset(w, X, offset):
    X = np.asarray(X, float); offset = np.asarray(offset, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    return expit(np.clip(offset + X @ w, -30, 30))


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
        return {"n": int(len(trade_df)), "n_dates": n_dates, "roi": roi, "ci": [None, None], "ci95": [None, None], "p": None, "clusters": int(K)}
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
    ex = {"n": bd.get("n"), "clusters": bd.get("clusters"), "ci95": ci}
    if extra:
        ex.update(extra)
    return add_test(name, bd.get("estimate"), bd.get("p"), group, ex)


prereg_sha = hashlib.sha256(open(PREREG, "rb").read()).hexdigest() if PREREG.exists() else None
log("FBQ-1010 start; prereg sha256=", prereg_sha)

# ============================================================================
# 0. DuckDB connection + box extract from lake (ET dates, holdout excluded)
# ============================================================================
con = duckdb.connect()
con.execute(f"SET memory_limit='350MB'; SET threads=1; SET temp_directory='{WORK / 'duck_tmp'}'")

log("extracting NBA player_box 2023-24..2026-27 from lake (ET slate dates) ...")
con.execute(f"""COPY (
  SELECT game_id::VARCHAR gid,
         CASE WHEN season=2024 THEN '2023-24' WHEN season=2025 THEN '2024-25'
              WHEN season=2026 THEN '2025-26' WHEN season=2027 THEN '2026-27' END season_label,
         strftime(timezone('America/New_York', game_date_time), '%Y-%m-%d') date_et,
         team_abbreviation team,
         athlete_id::VARCHAR pid,
         MAX(CASE WHEN starter THEN 1 ELSE 0 END) starter,
         MAX(CASE WHEN did_not_play THEN 1 ELSE 0 END) dnp,
         SUM(COALESCE(CAST(minutes AS DOUBLE),0)) min,
         SUM(COALESCE(CAST(field_goals_attempted AS DOUBLE),0)) fga,
         SUM(COALESCE(CAST(three_point_field_goals_made AS DOUBLE),0)) tpm,
         SUM(COALESCE(CAST(points AS DOUBLE),0)) pts,
         SUM(COALESCE(CAST(rebounds AS DOUBLE),0)) reb,
         SUM(COALESCE(CAST(assists AS DOUBLE),0)) ast
  FROM read_parquet('{BOX_LAKE}')
  WHERE season BETWEEN 2024 AND 2027
    AND team_abbreviation NOT IN ('EAST','WEST')
    AND COALESCE(is_holdout,0)=0
  GROUP BY 1,2,3,4,5
) TO '{WORK / 'box.parquet'}' (FORMAT PARQUET)""")
box = pd.read_parquet(WORK / "box.parquet")
box = box.dropna(subset=["pid", "team", "gid", "date_et"]).copy()
for _c in ["pid", "team", "gid", "date_et", "season_label"]:
    box[_c] = box[_c].astype(str)
box = box[(box["date_et"] <= F3_CUTOFF) & (~box["date_et"].isin(EXCL_DATES))].copy()
for c in ["min", "fga", "tpm", "pts", "reb", "ast"]:
    box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
box["dnp"] = pd.to_numeric(box["dnp"], errors="coerce").fillna(0).astype(int)
box["starter"] = pd.to_numeric(box["starter"], errors="coerce").fillna(0).astype(int)
box["missed"] = ((box["dnp"] == 1) | (box["min"] <= 0)).astype(int)
box.loc[box["missed"] == 1, ["min", "fga", "tpm", "pts", "reb", "ast"]] = 0.0
box = box.sort_values(["team", "date_et", "gid", "pid"]).reset_index(drop=True)
box_audit = {
    "rows": int(len(box)), "games": int(box["gid"].nunique()), "players": int(box["pid"].nunique()),
    "seasons": {str(k): int(v) for k, v in box["season_label"].value_counts().sort_index().items()},
    "dates": [str(box["date_et"].min()), str(box["date_et"].max())],
    "dnp_rows": int((box["dnp"] == 1).sum()),
    "holdout_rows_included": 0,
    "date_et_method": "strftime(timezone('America/New_York', game_date_time))",
}
log("box audit:", box_audit)

# ============================================================================
# 1. Strictly-prior team-game allocation table (Dirichlet weights + diagnostics)
# ============================================================================
log("building strictly-prior allocation table ...")
STAT_SUM_COLS = ["pts", "reb", "ast", "tpm"]
alloc_rows = []
team_games = 0
for team, sub in box.groupby("team", sort=False):
    games = sub[["gid", "date_et", "season_label"]].drop_duplicates(["gid", "date_et"]).sort_values(["date_et", "gid"]).reset_index(drop=True)
    G = len(games)
    pids = sorted(sub["pid"].unique())
    pidx = {p: i for i, p in enumerate(pids)}
    P = len(pids)
    if P == 0:
        continue
    mats = {c: np.zeros((G, P), dtype=np.float64) for c in ["min", "fga", "starter", "missed", "pres"] + STAT_SUM_COLS}
    gidx = {g: i for i, g in enumerate(games["gid"].values)}
    for r in sub.itertuples(index=False):
        i = gidx[r.gid]; j = pidx[r.pid]
        mats["min"][i, j] += r.min; mats["fga"][i, j] += r.fga
        mats["starter"][i, j] = r.starter; mats["missed"][i, j] = r.missed
        mats["pres"][i, j] = 1.0
        for c in STAT_SUM_COLS:
            mats[c][i, j] += getattr(r, c)
    min_m = mats["min"]; fga_m = mats["fga"]; st_m = mats["starter"]
    ms_m = mats["missed"]; pres_m = mats["pres"]
    played_m = ((pres_m > 0) & (ms_m == 0) & (min_m > 0)).astype(np.float64)
    team_fga_tot = fga_m.sum(1)
    for t in range(2, G):
        hi = t
        lo5 = max(0, t - 5)
        wts = DECAY ** np.arange(hi - lo5 - 1, -1, -1)
        wmin5 = (wts[:, None] * min_m[lo5:hi]).sum(0) / wts.sum()
        wfga5 = (wts[:, None] * fga_m[lo5:hi]).sum(0) / wts.sum()
        team_fga_proj = float((wts * team_fga_tot[lo5:hi]).sum() / wts.sum())
        lo10 = max(0, t - 10)
        n10 = hi - lo10
        m10 = min_m[lo10:hi]
        s_min10 = m10.sum(0)
        s_fga10 = fga_m[lo10:hi].sum(0)
        mean10_min = s_min10 / n10
        std10_min = m10.std(0, ddof=0)
        cv10 = std10_min / np.maximum(mean10_min, 1e-6)
        # roster = players listed in the prior 10 team games
        roster_mask = (pres_m[lo10:hi].sum(0) > 0) | (s_min10 > 0) | (s_fga10 > 0)
        if roster_mask.sum() < 3:
            continue
        prev_game = t - 1
        prior_missed = (1 - played_m[prev_game]).astype(int)
        # dnp streak backwards from previous team game (max 10)
        dnp_streak = np.zeros(P)
        for j in range(P):
            if played_m[prev_game, j] == 0:
                k = prev_game; s = 0
                while k >= max(0, t - 10) and played_m[k, j] == 0:
                    s += 1; k -= 1
                dnp_streak[j] = s
        st5 = st_m[lo5:hi].mean(0)
        st10 = st_m[lo10:hi].mean(0)
        starter_shift = np.abs(st5 - st10)
        w_min = wmin5.copy(); w_fga = wfga5.copy()
        idx = roster_mask.nonzero()[0]
        S_all_min = float(w_min[idx].sum()); S_all_fga = float(w_fga[idx].sum())
        if S_all_min <= 1e-9 and S_all_fga <= 1e-9:
            continue
        # hard 240-minute conservation (FBQ-979 style) for training diagnostic
        w = w_min[idx].copy()
        Sw = w.sum()
        if Sw > 1e-9:
            mcons = 240.0 * w / Sw
            for _ in range(25):
                over = mcons > CAP_MIN
                if not over.any():
                    break
                mcons[over] = CAP_MIN
                rem = 240.0 - CAP_MIN * int(over.sum())
                free = ~over
                wf = w[free]
                if wf.sum() <= 1e-9 or rem <= 0:
                    mcons[free] = 0.0
                    break
                mcons[free] = rem * wf / wf.sum()
        else:
            mcons = np.zeros(len(idx))
        sum_pts10 = mats["pts"][lo10:hi].sum(0)
        sum_reb10 = mats["reb"][lo10:hi].sum(0)
        sum_ast10 = mats["ast"][lo10:hi].sum(0)
        sum_tpm10 = mats["tpm"][lo10:hi].sum(0)
        use_min5_rate = wmin5 / np.maximum(wmin5, 1e-9)
        # team rest days
        if t >= 1:
            rest_days = float((pd.Timestamp(games.loc[t, "date_et"]) - pd.Timestamp(games.loc[t - 1, "date_et"])).days)
        else:
            rest_days = np.nan
        # team FGA trend (prior5 mean vs prior10 mean)
        tfga5 = float((wts * team_fga_tot[lo5:hi]).sum() / wts.sum())
        tfga10 = float(team_fga_tot[lo10:hi].mean())
        team_fga_trend = tfga5 / max(tfga10, 1e-6)
        rows = []
        for pos, j in enumerate(idx):
            p = pids[j]
            pmiss = int(prior_missed[j])
            rows.append({
                "gid": str(games.loc[t, "gid"]), "date_et": str(games.loc[t, "date_et"]),
                "season_label": str(games.loc[t, "season_label"]), "team": team, "pid": p,
                "starter": int(st_m[t, j]), "cur_missed": int(1 - played_m[t, j]),
                "cur_min": float(min_m[t, j]),
                "w_min5": float(w_min[j]), "w_fga5": float(w_fga[j]),
                "S_all_min": S_all_min, "S_all_fga": S_all_fga,
                "team_fga_proj": team_fga_proj,
                "sum_min10": float(s_min10[j]), "sum_fga10": float(s_fga10[j]),
                "sum_pts10": float(sum_pts10[j]), "sum_reb10": float(sum_reb10[j]),
                "sum_ast10": float(sum_ast10[j]), "sum_tpm10": float(sum_tpm10[j]),
                "mean10_min": float(mean10_min[j]), "cv10": float(cv10[j]),
                "prior_missed": pmiss, "dnp_streak": float(dnp_streak[j]),
                "starter_shift": float(starter_shift[j]),
                "usage_trend": float(w_fga[j] / max(w_min[j], 1e-6) - s_fga10[j] / max(s_min10[j], 1e-6)),
                "pts_per_fga_trend": 0.0,  # filled below
                "m_cons": float(mcons[pos]),
                "n10": int(n10), "prior_team_games": int(t),
                "rest_days_team": rest_days,
                "team_fga_trend": team_fga_trend,
            })
        # pts per fga trend from decayed last5 sums
        wtsum = wts.sum()
        pts5 = (wts[:, None] * mats["pts"][lo5:hi]).sum(0) / wtsum
        fga5 = (wts[:, None] * fga_m[lo5:hi]).sum(0) / wtsum
        for pos, j in enumerate(idx):
            rows[pos]["pts_per_fga_trend"] = float(pts5[j] / max(fga5[j], 1e-6) - sum_pts10[j] / max(s_fga10[j], 1e-6))
        alloc_rows.append(pd.DataFrame(rows))
        team_games += 1
alloc = pd.concat(alloc_rows, ignore_index=True)
# sanitize
alloc = alloc.replace([np.inf, -np.inf], np.nan)
alloc["w_min5"] = alloc["w_min5"].fillna(0.0)
alloc["w_fga5"] = alloc["w_fga5"].fillna(0.0)
alloc["pts_per_fga_trend"] = alloc["pts_per_fga_trend"].fillna(0.0)
alloc["usage_trend"] = alloc["usage_trend"].fillna(0.0)
alloc["team_fga_trend"] = alloc["team_fga_trend"].fillna(1.0)
alloc["rest_days_team"] = alloc["rest_days_team"].fillna(7.0)
alloc_audit = {
    "team_games": int(team_games), "rows": int(len(alloc)),
    "players_per_team_game_mean": float(alloc.groupby(["gid", "team"])["pid"].nunique().mean()),
    "dates": [str(alloc["date_et"].min()), str(alloc["date_et"].max())],
    "seasons": {str(k): int(v) for k, v in alloc["season_label"].value_counts().sort_index().items()},
    "m_cons_sum_mean": float(alloc.groupby(["gid", "team"])["m_cons"].sum().mean()),
    "w_min5_zero_share": float((alloc["w_min5"] <= 0).mean()),
}
log("alloc audit:", alloc_audit)
alloc.to_parquet(WORK / "alloc.parquet", index=False)
del alloc_rows

# ============================================================================
# 2. Historical real-vig consensus_main panel joined to allocation
# ============================================================================
log("building historical real-vig consensus panel joined to allocation ...")
con.execute(f"""COPY (
  SELECT h.gid, h.pid, h.team, h.date_et, h.season, h.stat, h.line, h.nv_over, h.po, h.pu,
         h.over AS y_over, h.actual, h.min AS actual_min,
         h.home, h.rest_days, h.b2b, h.pace_game, h.nbooks_all, h.max_span, h.has_move, h.move,
         a.w_min5, a.w_fga5, a.S_all_min, a.S_all_fga, a.team_fga_proj,
         a.sum_min10, a.sum_fga10, a.sum_pts10, a.sum_reb10, a.sum_ast10, a.sum_tpm10,
         a.mean10_min, a.cv10, a.prior_missed, a.dnp_streak, a.starter_shift,
         a.usage_trend, a.pts_per_fga_trend, a.m_cons, a.rest_days_team, a.team_fga_trend
  FROM read_parquet('{HIST}') h
  JOIN read_parquet('{WORK / 'alloc.parquet'}') a
    ON h.gid=a.gid AND h.team=a.team AND h.pid=a.pid
  WHERE h.stat IN ('pts','reb','ast','tpm')
    AND abs(h.nv_over - h.po) > 1e-9 AND abs(h.nv_over - h.pu) > 1e-9
    AND h.date_et NOT IN ('2026-11-28','2026-11-29')
) TO '{WORK / 'hist_raw.parquet'}' (FORMAT PARQUET)""")
hist = pd.read_parquet(WORK / "hist_raw.parquet")
hist["date_et"] = hist["date_et"].astype(str)
hist["gid"] = hist["gid"].astype(str)
hist["pid"] = hist["pid"].astype(str)
hist["team"] = hist["team"].astype(str)
hist["season"] = hist["season"].astype(str)
hist["stat"] = hist["stat"].astype(str).str.lower()
for c in ["line", "nv_over", "po", "pu", "y_over", "actual", "actual_min", "home", "rest_days",
          "b2b", "pace_game", "nbooks_all", "max_span", "has_move", "move"]:
    hist[c] = pd.to_numeric(hist[c], errors="coerce")
hist_audit = {
    "rows_joined": int(len(hist)),
    "seasons": {str(k): int(v) for k, v in hist["season"].value_counts().sort_index().items()},
    "stat_counts": {str(k): int(v) for k, v in hist["stat"].value_counts().items()},
    "vig_mean_po_plus_pu_minus_1": float(np.nanmean(hist["po"] + hist["pu"] - 1.0)),
    "fair_eq_ask_rows_dropped": 0,
    "y_mismatch_vs_actual": int((hist["y_over"] != (hist["actual"] > hist["line"]).astype(int)).sum()),
    "cover_alloc": float(hist["S_all_min"].notna().mean()),
}
# filters (parent convention)
hist = hist[
    hist["date_et"].str.match(r"^\d{4}-\d{2}-\d{2}$").fillna(False)
    & hist["nv_over"].between(0.01, 0.99)
    & (np.abs(hist["po"] - hist["nv_over"]) <= 0.050001)
    & (np.abs(hist["pu"] - (1.0 - hist["nv_over"])) <= 0.050001)
    & hist["po"].between(0.05, 0.969999)
    & hist["pu"].between(0.05, 0.969999)
    & (hist["actual_min"] > 0)
    & hist["y_over"].isin([0, 1])
    & (hist["S_all_min"].notna())
].copy()
hist = hist[hist["season"].isin(HIST_SEASONS)].reset_index(drop=True)
hist_audit["rows_base"] = int(len(hist))
hist_audit["games"] = int(hist["gid"].nunique())
hist_audit["dates"] = int(hist["date_et"].nunique())
hist_audit["players"] = int(hist["pid"].nunique())
log("hist audit:", hist_audit)

# ============================================================================
# 3. PBP prior candidates (Dec 20-26 2026 only) and F3 panel
# ============================================================================
log("building PBP prior candidates ...")
pb = pd.read_parquet(PBP_BOX, columns=["game_id", "slate_date_et", "player_id", "minutes_box", "q1_minutes",
                                       "q4_minutes", "usage_proxy_per_min"])
pb["slate_date_et"] = pb["slate_date_et"].astype(str)
pb["player_id"] = pb["player_id"].astype(str)
pb = pb[pb["minutes_box"] > 0].copy()
pb["pbp_q1_share"] = pb["q1_minutes"] / np.maximum(pb["minutes_box"], 1e-6)
pb["pbp_q4_share"] = pb["q4_minutes"] / np.maximum(pb["minutes_box"], 1e-6)
st = pd.read_parquet(PBP_STINTS, columns=["game_id", "slate_date_et", "player_id", "duration_sec"])
st["slate_date_et"] = st["slate_date_et"].astype(str)
st["player_id"] = st["player_id"].astype(str)
stg = st.groupby(["slate_date_et", "player_id", "game_id"], as_index=False).agg(nst=("duration_sec", "count"), dur=("duration_sec", "sum"))
stg["pbp_stint_rate"] = stg["nst"] / np.maximum(stg["dur"] / 60.0, 1.0)
pbg = pb.merge(stg[["slate_date_et", "player_id", "game_id", "pbp_stint_rate"]],
               on=["slate_date_et", "player_id", "game_id"], how="left")
pbg = pbg.sort_values(["player_id", "slate_date_et"]).reset_index(drop=True)
pbp_feats = {}
for f in ["pbp_q1_share", "pbp_q4_share", "usage_proxy_per_min", "pbp_stint_rate"]:
    pbg["prior_" + f] = pbg.groupby("player_id")[f].transform(lambda s: s.shift(1).expanding().mean())
    pbp_feats[f] = "prior_" + f
pbp_join = pbg[["slate_date_et", "player_id"] + list(pbp_feats.values())].copy()
pbp_join = pbp_join.rename(columns={v: "cand_" + k for k, v in pbp_feats.items()})
pbp_join = pbp_join.rename(columns={"slate_date_et": "date_et", "player_id": "pid",
                                  "cand_usage_proxy_per_min": "cand_pbp_usage_per_min"})
pbp_audit = {
    "rows": int(len(pb)), "dates": sorted(pb["slate_date_et"].unique().tolist()),
    "games": int(pb["game_id"].nunique()), "players": int(pb["player_id"].nunique()),
    "cand_cols": list(pbp_join.columns[2:]),
}
log("pbp audit:", pbp_audit)

# ---------------- F3 coverage gate (quotes_compact + results.jsonl) ----------------
log("verifying F3 full multi-date coverage gate ...")
f3_gate_cov = {"n_legs": 0, "tickers": 0, "dates": 0, "dmin": None, "dmax": None}
f3_gate_by_sport = []
try:
    con.execute(f"""CREATE OR REPLACE TEMP TABLE res AS
      SELECT ticker, lower(result) AS y
      FROM read_json_auto('{RESULTS}')
      WHERE status IN ('finalized','determined') AND lower(result) IN ('yes','no')""")
    f3_gate_cov = con.execute(f"""
      WITH e AS (
        SELECT q.ticker, q.side, q.sport, q.series, q.et_date, q.ask, q.bid, q.minutes_to_tip,
               row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY q.minutes_to_tip ASC, q.ts DESC) rn
        FROM read_parquet('{QUOTES}') q
        WHERE q.et_date BETWEEN DATE '{F3_GATE_START}' AND DATE '{F3_CUTOFF}'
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
        WHERE q.et_date BETWEEN DATE '{F3_GATE_START}' AND DATE '{F3_CUTOFF}'
          AND q.minutes_to_tip >= 60 AND q.ask IS NOT NULL AND q.bid IS NOT NULL AND q.side='yes'
          AND q.ask >= 0.05 AND q.ask < 0.97 AND (q.ask - q.bid) <= 0.050001 AND (q.ask - q.bid) >= -1e-9
      )
      SELECT e.sport, COUNT(*) AS n_legs, COUNT(DISTINCT e.et_date) AS dates
      FROM e JOIN res r ON e.ticker=r.ticker WHERE e.rn=1 AND r.y IS NOT NULL
      GROUP BY 1 ORDER BY 1
    """).fetchdf().to_dict("records")
except Exception as e:
    log("F3 gate query error:", repr(e))
f3_gate_ok = bool(int(f3_gate_cov.get("dates") or 0) >= 15 and int(f3_gate_cov.get("n_legs") or 0) >= 23000)
f3_gate = {"ok": f3_gate_ok, "coverage": clean(f3_gate_cov), "by_sport": clean(f3_gate_by_sport)}
log("F3 gate:", f3_gate)

# ---------------- F3 layout via DuckDB (asks/mids/close mid/game_start) ----------------
log("building F3 Dec-2026 panels ...")
con.execute(f"""CREATE OR REPLACE TEMP TABLE f3n AS
  SELECT * FROM read_parquet('{F3_LEGS}')
  WHERE sport='NBA' AND date >= '{F3_GATE_START}' AND date <= '{F3_CUTOFF}'
    AND market IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')""")
con.execute(f"""COPY (  SELECT DISTINCT ticker, date, team, pid, player, market, series, line, yes_ask, no_ask, yes_bid, no_bid,
     fair_yes, fair_no, y_yes, y_no, spread_yes, spread_no, minutes_to_tip, injury_status,
     dnp_flag, yes_is_over, actual
     FROM f3n) TO '{WORK / 'f3_nba.parquet'}' (FORMAT PARQUET)""")
# ticker -> game_start_utc and latest pre-tip close mid from quotes_compact
try:
    con.execute(f"""COPY (
      SELECT q.ticker,
             arg_max(q.game_start_utc, q.ts) AS game_start_utc,
             arg_max(CASE WHEN q.minutes_to_tip >= 0 THEN (q.yes_bid + q.yes_ask) / 2.0 END, q.ts) AS close_mid
      FROM read_parquet('{QUOTES}') q
      WHERE q.et_date BETWEEN DATE '{F3_GATE_START}' AND DATE '{F3_CUTOFF}'
        AND q.sport='NBA' AND q.side='yes'
        AND q.ticker IN (SELECT DISTINCT ticker FROM f3n)
        AND q.yes_bid IS NOT NULL AND q.yes_ask IS NOT NULL
      GROUP BY 1
    ) TO '{WORK / 'f3_quotes_map.parquet'}' (FORMAT PARQUET)""")
    f3_qmap = pd.read_parquet(WORK / "f3_quotes_map.parquet")
except Exception as e:
    log("F3 quotes map error:", repr(e))
    f3_qmap = pd.DataFrame(columns=["ticker", "game_start_utc", "close_mid"])

f3 = pd.read_parquet(WORK / "f3_nba.parquet")
f3["date_et"] = f3["date"].astype(str)
f3["pid"] = f3["pid"].astype(str)
f3["team"] = f3["team"].astype(str)
f3["player"] = f3["player"].astype(str)
f3["stat"] = f3["market"].map(F3_SERIES)
f3["y_over"] = pd.to_numeric(f3["y_yes"], errors="coerce")
for c in ["line", "yes_ask", "no_ask", "yes_bid", "no_bid", "fair_yes", "fair_no", "spread_yes",
          "spread_no", "minutes_to_tip", "actual", "y_over"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce")
f3 = f3.dropna(subset=["line", "yes_ask", "no_ask", "fair_yes", "y_over", "stat"]).copy()
# map to box gid via (date_et, team, pid)
boxm = box[box["season_label"] == "2026-27"][["date_et", "team", "pid", "gid", "min", "dnp", "missed"]].drop_duplicates(["date_et", "team", "pid"])
boxm = boxm.rename(columns={"gid": "gid_box", "min": "box_min", "dnp": "box_dnp", "missed": "box_missed"})
f3 = f3.merge(boxm, on=["date_et", "team", "pid"], how="left")
f3 = f3.merge(pbp_join, on=["date_et", "pid"], how="left")
# injury snapshots: latest status before tip per pid
inj = pd.read_parquet(INJ, columns=["snap_ts", "team", "player", "pid", "status", "item_date"])
inj["pid"] = inj["pid"].astype(str)
inj["ts"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce").dt.tz_convert("UTC").dt.tz_localize(None)
inj = inj.dropna(subset=["ts"]).sort_values(["pid", "ts"]).reset_index(drop=True)
inj_idx = {}
for pid, g in inj.groupby("pid", sort=False):
    inj_idx[pid] = (g["ts"].values.astype("datetime64[ns]").astype(np.int64), g["status"].astype(str).str.lower().values)
f3 = f3.merge(f3_qmap, on="ticker", how="left")
f3["tip_ts"] = pd.to_datetime(f3["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("UTC").dt.tz_localize(None)
f3["tip_ns"] = f3["tip_ts"].astype("datetime64[ns]").astype("int64").where(f3["tip_ts"].notna(), np.iinfo(np.int64).min)
out_flags = np.zeros(len(f3), dtype=int)
status_last = np.array(["none"] * len(f3), dtype=object)
for i, (pid, tns) in enumerate(zip(f3["pid"].values, f3["tip_ns"].values)):
    rec = inj_idx.get(pid)
    if rec is None or tns == np.iinfo(np.int64).min:
        continue
    ts_arr, st_arr = rec
    k = np.searchsorted(ts_arr, tns, side="left") - 1
    if k >= 0:
        stt = st_arr[k]
        status_last[i] = stt
        if stt in ("out", "suspension"):
            out_flags[i] = 1
f3["inj_status_last"] = status_last
f3["out_flag_row"] = out_flags
f3["spread_ok"] = (f3["spread_yes"] <= 0.050001) & (f3["spread_no"] <= 0.050001)
f3["ask_ok"] = f3["yes_ask"].between(0.05, 0.969999) & f3["no_ask"].between(0.05, 0.969999)
f3["dnp_flag"] = f3["dnp_flag"].fillna(False).astype(bool)
f3["box_dnp"] = pd.to_numeric(f3["box_dnp"], errors="coerce").fillna(1)
f3["box_min"] = pd.to_numeric(f3["box_min"], errors="coerce").fillna(0.0)
f3_base = f3[f3["spread_ok"] & f3["ask_ok"] & (~f3["dnp_flag"]) & (f3["box_dnp"] == 0) &
             (f3["box_min"] > 0) & f3["fair_yes"].between(0.01, 0.99) &
             f3["y_over"].isin([0, 1]) & f3["box_missed"].notna()].copy()
# join allocation for F3 team-games (date_et, team, pid) - set out_flag on all 2026-27 alloc rows
alloc_s = pd.read_parquet(WORK / "alloc.parquet")
team_tip = f3_base.dropna(subset=["tip_ts"]).groupby(["date_et", "team"])["tip_ts"].min().reset_index()
team_tip["tip_ts"] = pd.to_datetime(team_tip["tip_ts"]).dt.tz_convert("UTC").dt.tz_localize(None) if getattr(team_tip["tip_ts"].dt, "tz", None) is not None else pd.to_datetime(team_tip["tip_ts"])
alloc_s["out_flag"] = 0
season27 = alloc_s[alloc_s["season_label"] == "2026-27"].copy()
season27["_orig"] = season27.index
season27 = season27.merge(team_tip, on=["date_et", "team"], how="left")
oos = np.zeros(len(season27), dtype=int)
for i, (pid, t) in enumerate(zip(season27["pid"].values, season27["tip_ts"].values)):
    if pd.isna(t):
        continue
    rec = inj_idx.get(pid)
    if rec is None:
        continue
    ts_arr, st_arr = rec
    tn = np.datetime64(t).astype("datetime64[ns]").astype(np.int64)
    k = np.searchsorted(ts_arr, tn, side="left") - 1
    if k >= 0 and st_arr[k] in ("out", "suspension"):
        oos[i] = 1
season27["out_flag"] = oos
alloc_s.loc[season27["_orig"].values, "out_flag"] = oos
# team-game absent weight sums (all seasons)
for ch, wcol in [("min", "w_min5"), ("fga", "w_fga5")]:
    alloc_s[f"w{ch}_out"] = alloc_s[wcol] * alloc_s["out_flag"]
    alloc_s[f"w{ch}_pm"] = alloc_s[wcol] * alloc_s["prior_missed"] * (1 - alloc_s["out_flag"])
tg_sums_full = alloc_s.groupby(["gid", "team", "date_et"]).agg(
    sum_wmin_out=("wmin_out", "sum"), sum_wfga_out=("wfga_out", "sum"),
    sum_wmin_pm=("wmin_pm", "sum"), sum_wfga_pm=("wfga_pm", "sum")).reset_index()
alloc_cols = ["date_et", "team", "pid", "season_label", "w_min5", "w_fga5", "S_all_min", "S_all_fga",
              "team_fga_proj", "sum_min10", "sum_fga10", "sum_pts10", "sum_reb10", "sum_ast10", "sum_tpm10",
              "mean10_min", "cv10", "prior_missed", "dnp_streak", "starter_shift", "usage_trend",
              "pts_per_fga_trend", "m_cons", "rest_days_team", "team_fga_trend", "out_flag"]
alloc_keep = alloc_s[alloc_cols].copy()
f3_base = f3_base.merge(alloc_keep, on=["date_et", "team", "pid"], how="left", suffixes=("", "_a"))
f3_base = f3_base.merge(tg_sums_full.drop(columns=["gid"]), on=["date_et", "team"], how="left")
f3_base = f3_base[[c for c in f3_base.columns if not c.endswith("_a")]].copy()
f3_base["out_flag"] = pd.to_numeric(f3_base["out_flag"], errors="coerce").fillna(0).astype(int)
f3_base = f3_base[f3_base["S_all_min"].notna() & f3_base["S_all_fga"].notna()].copy()
f3_base["p_market"] = f3_base["fair_yes"]
f3_base["p_market_close"] = f3_base["close_mid"].fillna(f3_base["fair_yes"])
f3_audit = {
    "rows_raw_nba": int(len(f3)), "rows_base": int(len(f3_base)),
    "dates": int(f3_base["date_et"].nunique()), "games": int(f3_base["gid_box"].nunique()),
    "tickers": int(f3_base["ticker"].nunique()),
    "date_range": [str(f3_base["date_et"].min()), str(f3_base["date_et"].max())],
    "stat_counts": {str(k): int(v) for k, v in f3_base["stat"].value_counts().items()},
    "close_mid_coverage": float(f3_base["close_mid"].notna().mean()),
    "close_vs_entry_mid_mean_abs": float((f3_base["p_market_close"] - f3_base["fair_yes"]).abs().mean()),
    "injury_out_share": float((f3_base["out_flag"] == 1).mean()),
    "injury_out_share_rowlevel": float((f3_base["out_flag_row"] == 1).mean()),
    "injury_listed_share": float((f3_base["inj_status_last"] != "none").mean()),
    "injury_status_counts": {str(k): int(v) for k, v in f3_base["inj_status_last"].value_counts().head(10).items()},
    "dnp_or_zero_min_dropped": int((f3["dnp_flag"].fillna(False) | (pd.to_numeric(f3["box_dnp"], errors="coerce").fillna(0) == 1) | (pd.to_numeric(f3["box_min"], errors="coerce").fillna(1) <= 0)).sum()),
    "rows_dropped_by_filters": int(len(f3) - len(f3_base)),
    "translated_main_fair_used": 0,
}
log("f3 audit:", f3_audit)
# attach allocation candidate cols to hist too
hist = hist.merge(tg_sums_full.drop(columns=["date_et"]), on=["gid", "team"], how="left")
hist["out_flag"] = 0
hist = hist.merge(pbp_join, on=["date_et", "pid"], how="left")
hist["p_market"] = hist["nv_over"]
hist["p_market_close"] = hist["nv_over"]
hist["game_id"] = hist["gid"].astype(str)
f3_base["game_id"] = f3_base["gid_box"].astype(str)
f3_base["fold"] = "f3"
hist["fold"] = hist["season"].map({"2024-25": "F1", "2025-26": "F2", "2023-24": "train"})

log("hist rows after F3 prep:", len(hist), "f3 rows:", len(f3_base))

# ============================================================================
# Model helpers
# ============================================================================
MODEL_COLS = ["w_min5", "w_fga5", "S_all_min", "S_all_fga", "team_fga_proj", "sum_min10", "sum_fga10",
              "sum_pts10", "sum_reb10", "sum_ast10", "sum_tpm10", "prior_missed", "out_flag",
              "sum_wmin_out", "sum_wfga_out", "sum_wmin_pm", "sum_wfga_pm"]


def global_rates(box_df, seasons):
    b = box_df[(box_df["season_label"].isin(seasons)) & (box_df["missed"] == 0)]
    msum = float(b["min"].sum()); fsum = float(b["fga"].sum())
    rg_min = {s: float(b[s].sum() / max(msum, 1.0)) for s in STATS}
    rg_fga = {s: float(b[s].sum() / max(fsum, 1.0)) for s in STATS}
    return rg_min, rg_fga, int(len(b))


def q_proxy_from_alloc(alloc_df, seasons):
    a = alloc_df[alloc_df["season_label"].isin(seasons)]
    pm = a[a["prior_missed"] == 1]
    if len(pm) == 0:
        return 0.0, 0
    q = float(pm["cur_missed"].mean())
    return q, int(len(pm))


def prep_frame(df, rg_min, rg_fga, q_proxy, is_f3):
    """Compute mu_base, mu_raw_dir, shares, channel r, T, alpha var inputs."""
    d = df.copy()
    q_i = np.where(d["out_flag"].values == 1, 1.0, d["prior_missed"].values.astype(float) * q_proxy)
    absent_min = d["sum_wmin_out"].values.astype(float) + q_proxy * d["sum_wmin_pm"].values.astype(float)
    absent_fga = d["sum_wfga_out"].values.astype(float) + q_proxy * d["sum_wfga_pm"].values.astype(float)
    S_eff_min = d["S_all_min"].values.astype(float) - absent_min
    S_eff_fga = d["S_all_fga"].values.astype(float) - absent_fga
    wmin = d["w_min5"].values.astype(float); wfga = d["w_fga5"].values.astype(float)
    den_min = S_eff_min + wmin * q_i
    den_fga = S_eff_fga + wfga * q_i
    d["q_i"] = q_i
    d["base_share_min"] = np.where(d["S_all_min"].values > 1e-9, wmin / np.maximum(d["S_all_min"].values, 1e-9), 0.0)
    d["dir_share_min"] = np.where(den_min > 1e-9, wmin / np.maximum(den_min, 1e-9), 0.0)
    d["base_share_fga"] = np.where(d["S_all_fga"].values > 1e-9, wfga / np.maximum(d["S_all_fga"].values, 1e-9), 0.0)
    d["dir_share_fga"] = np.where(den_fga > 1e-9, wfga / np.maximum(den_fga, 1e-9), 0.0)
    # clip dir share to <=1
    d["dir_share_min"] = np.clip(d["dir_share_min"], 0.0, 1.0)
    d["dir_share_fga"] = np.clip(d["dir_share_fga"], 0.0, 1.0)
    stats = d["stat"].values
    is_fga = np.isin(stats, ["pts", "tpm"])
    T = np.where(is_fga, d["team_fga_proj"].values.astype(float), 240.0)
    base_share = np.where(is_fga, d["base_share_fga"].values, d["base_share_min"].values)
    dir_share = np.where(is_fga, d["dir_share_fga"].values, d["dir_share_min"].values)
    # per-stat shrunk priors
    r = np.zeros(len(d)); mu_base = np.zeros(len(d)); mu_dir = np.zeros(len(d))
    for st_ in STATS:
        m = stats == st_
        if not m.any():
            continue
        s10 = d["sum_" + st_ + "10"].values.astype(float)
        if st_ in ("pts", "tpm"):
            rv = (s10 + K0 * rg_fga[st_]) / (d["sum_fga10"].values.astype(float) + K0)
        else:
            rv = (s10 + K0 * rg_min[st_]) / (d["sum_min10"].values.astype(float) + K0)
        r[m] = rv[m]
        mu_base[m] = T[m] * base_share[m] * rv[m]
        mu_dir[m] = T[m] * dir_share[m] * rv[m]
    d["T_chan"] = T; d["r_chan"] = r; d["base_share_chan"] = base_share; d["dir_share_chan"] = dir_share
    d["mu_base"] = mu_base; d["mu_dir_raw"] = mu_dir
    d["rate_ok"] = (r > 0) & (mu_base > 0) & (d["w_min5"].values > 0)
    if is_f3:
        d["p_market"] = d["fair_yes"].values
        d["p_market_close"] = d["p_market_close"].values
    return d


def estimate_alpha_cal(train_df):
    out = {}
    for st_ in STATS:
        m = (train_df["stat"].values == st_) & train_df["rate_ok"].values & (train_df["mu_base"].values > 0)
        if m.sum() < 50:
            out[st_] = 0.25
            continue
        y = train_df["y_over"].values[m].astype(float)
        mu = train_df["mu_base"].values[m].astype(float)
        a = float(np.mean(((y - mu) ** 2 - mu) / np.maximum(mu ** 2, 1e-6)))
        out[st_] = float(np.clip(a, 0.01, 3.0))
    return out


def predict_nb2_over(line, mu, alpha_eff):
    mu = np.clip(np.asarray(mu, float), 1e-4, 80.0)
    a = np.clip(np.asarray(alpha_eff, float), 0.005, 5.0)
    n = 1.0 / a
    p = 1.0 / (1.0 + a * mu)
    k = np.floor(np.asarray(line, float))
    cdf = nbinom.cdf(k, n, p)
    return np.clip(1.0 - cdf, 0.005, 0.995)


def dirichlet_probs(d, lam, kappa, alpha_cal, stat_alpha):
    mu_adj = d["mu_base"].values + lam * (d["mu_dir_raw"].values - d["mu_base"].values)
    mu_adj = np.clip(mu_adj, 1e-4, 80.0)
    p_adj_share = np.clip(d["base_share_chan"].values + lam * (d["dir_share_chan"].values - d["base_share_chan"].values), 0.0, 1.0)
    T = d["T_chan"].values; r = d["r_chan"].values
    var_extra = (r * T) ** 2 * (lam ** 2) * p_adj_share * (1.0 - p_adj_share) / (kappa + 1.0)
    acal = np.asarray([alpha_cal[s] for s in d["stat"].values], float)
    alpha_eff = np.clip(acal + var_extra / np.maximum(mu_adj ** 2, 1e-6), 0.005, 5.0)
    p = predict_nb2_over(d["line"].values, mu_adj, alpha_eff)
    return p, mu_adj


def blend_market(p_dir, p_mkt, w):
    return np.clip(expit(w * logit_safe(p_dir) + (1.0 - w) * logit_safe(p_mkt)), 0.005, 0.995)


def tune_params(train_df, alpha_cal):
    """Tune kappa, lambda, w for primary; w/kappa for H1; lambda_h3 for H3 on training rows only."""
    base_ok = train_df["rate_ok"].values
    d = train_df[base_ok].copy()
    y = d["y_over"].values.astype(float)
    p_mkt = d["p_market"].values.astype(float)
    best = {"ll": 1e9, "kappa": 20, "lambda": 0.5, "w": 0.1}
    # cache p_dir for (kappa, lambda)
    cache = {}
    for kappa in [5, 20, 100]:
        for lam in [0.0, 0.25, 0.5, 0.75, 1.0]:
            p_dir, _ = dirichlet_probs(d, lam, kappa, alpha_cal, None)
            cache[(kappa, lam)] = p_dir
            lp_dir = logit_safe(p_dir)
            lp_mkt = logit_safe(p_mkt)
            for w in [0.05, 0.10, 0.20, 0.35, 0.50]:
                p = np.clip(expit(w * lp_dir + (1.0 - w) * lp_mkt), 0.005, 0.995)
                ll = logloss(y, p)
                if ll < best["ll"]:
                    best = {"ll": ll, "kappa": kappa, "lambda": lam, "w": w}
    # H1 unshrunk: lambda=1, tune kappa & w
    best_h1 = {"ll": 1e9, "kappa": 20, "w": 0.1}
    for kappa in [5, 20, 100]:
        p_dir = cache[(kappa, 1.0)]
        lp_dir = logit_safe(p_dir); lp_mkt = logit_safe(p_mkt)
        for w in [0.05, 0.10, 0.20, 0.35, 0.50]:
            p = np.clip(expit(w * lp_dir + (1.0 - w) * lp_mkt), 0.005, 0.995)
            ll = logloss(y, p)
            if ll < best_h1["ll"]:
                best_h1 = {"ll": ll, "kappa": kappa, "w": w}
    # H3 bounded offset: tune kappa and lambda_h3
    best_h3 = {"ll": 1e9, "kappa": 20, "lambda_h3": 0.1}
    for kappa in [5, 20, 100]:
        p_dir_raw = cache[(kappa, 1.0)]
        delta = logit_safe(p_dir_raw) - logit_safe(p_mkt)
        for lh in [0.05, 0.10, 0.20, 0.35, 0.50]:
            shift = np.clip(lh * delta, -0.25, 0.25)
            p = np.clip(expit(logit_safe(p_mkt) + shift), 0.005, 0.995)
            ll = logloss(y, p)
            if ll < best_h3["ll"]:
                best_h3 = {"ll": ll, "kappa": kappa, "lambda_h3": lh}
    return {"primary": best, "h1": best_h1, "h3": best_h3}


def apply_params(d, params, alpha_cal):
    pr = params["primary"]
    p_primary_dir, mu_adj = dirichlet_probs(d, pr["lambda"], pr["kappa"], alpha_cal, None)
    p_primary = blend_market(p_primary_dir, d["p_market"].values, pr["w"])
    h1 = params["h1"]
    p_h1_dir, _ = dirichlet_probs(d, 1.0, h1["kappa"], alpha_cal, None)
    p_h1 = blend_market(p_h1_dir, d["p_market"].values, h1["w"])
    h3 = params["h3"]
    p_dir_raw, _ = dirichlet_probs(d, 1.0, h3["kappa"], alpha_cal, None)
    delta = logit_safe(p_dir_raw) - logit_safe(d["p_market"].values)
    shift = np.clip(h3["lambda_h3"] * delta, -0.25, 0.25)
    p_h3 = np.clip(expit(logit_safe(d["p_market"].values) + shift), 0.005, 0.995)
    out = d.copy()
    out["mu_adj"] = mu_adj
    out["p_dir_shrunk"] = p_primary_dir
    out["p_dir_raw"] = p_dir_raw
    out["p_model"] = p_primary
    out["p_h1"] = p_h1
    out["p_h3"] = p_h3
    return out


# ============================================================================
# 4. Historical walk-forward F1/F2 + diagnostics
# ============================================================================
log("running historical walk-forward F1/F2 ...")
hist_test_parts = []
hist_train_min = {}
fold_params = {}
fold_audits = {}
diagnostics = {}
_TRAIN_KEEP = ["gid", "pid", "date_et", "stat", "y_over", "p_model", "cv10", "starter_shift",
               "dnp_streak", "team_fga_trend", "usage_trend", "pts_per_fga_trend",
               "cand_pbp_q1_share", "cand_pbp_q4_share", "cand_pbp_usage_per_min", "cand_pbp_stint_rate"]
for fold in FOLDS_HIST:
    fname = fold["name"]; train_seasons = fold["train"]; test_season = fold["test"]
    rg_min, rg_fga, n_train_box = global_rates(box, train_seasons)
    q_proxy, n_pm = q_proxy_from_alloc(pd.read_parquet(WORK / "alloc.parquet", columns=["season_label", "prior_missed", "cur_missed"]), train_seasons)
    train = prep_frame(hist[hist["season"].isin(train_seasons)].copy(), rg_min, rg_fga, q_proxy, False)
    test = prep_frame(hist[hist["season"] == test_season].copy(), rg_min, rg_fga, q_proxy, False)
    train = train[train["rate_ok"]].copy()
    test = test[test["rate_ok"]].copy()
    alpha_cal = estimate_alpha_cal(train)
    params = tune_params(train, alpha_cal)
    pred = apply_params(test, params, alpha_cal)
    pred["fold"] = fname
    hist_test_parts.append(pred)
    train_pred = apply_params(train, params, alpha_cal)
    hist_train_min[fname] = train_pred[[c for c in _TRAIN_KEEP if c in train_pred.columns]].copy()
    del train_pred
    fold_params[fname] = {"params": params, "alpha_cal": alpha_cal, "q_proxy": q_proxy, "n_train_box": n_train_box,
                          "n_train_rows": int(len(train)), "n_test_rows": int(len(test)),
                          "train_seasons": train_seasons, "test_season": test_season,
                          "rg_min": rg_min, "rg_fga": rg_fga}
    fold_audits[fname] = {"n_train": int(len(train)), "n_test": int(len(test)),
                          "train_games": int(train["gid"].nunique()), "test_games": int(test["gid"].nunique()),
                          "test_dates": int(test["date_et"].nunique()),
                          "game_overlap": int(len(set(train["gid"]) & set(test["gid"])))}
    log(f"fold {fname} params:", params["primary"], "h1:", params["h1"], "h3:", params["h3"], "q_proxy:", round(q_proxy, 4))
    # ---- Diagnostic: separate allocation error from probability-link error on training fold ----
    tr_all = hist[hist["season"].isin(train_seasons)].copy()
    tr_all = prep_frame(tr_all, rg_min, rg_fga, q_proxy, False)
    tr_all = tr_all[tr_all["rate_ok"]].copy()
    # minutes allocation error
    actual_min = tr_all["actual_min"].values.astype(float)
    base_min = 240.0 * tr_all["base_share_min"].values
    dir_min = 240.0 * tr_all["dir_share_min"].values
    mcons_min = tr_all["m_cons"].values
    # stat allocation error using raw dir and hard m_cons (FBQ-979 style: m_cons * per-min rate)
    def rmse(a, b):
        return float(np.sqrt(np.mean((np.asarray(a, float) - np.asarray(b, float)) ** 2)))
    mu_hard = np.zeros(len(tr_all))
    for st_ in STATS:
        m = tr_all["stat"].values == st_
        if not m.any():
            continue
        s10 = tr_all["sum_" + st_ + "10"].values.astype(float)
        r_min = (s10 + K0 * rg_min[st_]) / (tr_all["sum_min10"].values.astype(float) + K0)
        mu_hard[m] = tr_all["m_cons"].values[m] * r_min[m]
    actual_stat = tr_all["actual"].values.astype(float)
    # hard-conservation NB2 probabilities and in-sample logistic recalibration
    acal_rows = np.asarray([alpha_cal[s] for s in tr_all["stat"].values], float)
    p_hard = 1.0 - nbinom.cdf(np.floor(tr_all["line"].values.astype(float)), 1.0 / np.clip(acal_rows, 0.005, 5.0),
                              1.0 / (1.0 + np.clip(acal_rows, 0.005, 5.0) * np.clip(mu_hard, 1e-4, 80.0)))
    p_hard = np.clip(p_hard, 0.005, 0.995)
    ytr = tr_all["y_over"].values.astype(float)
    wcal = fit_logit_offset(np.column_stack([np.ones(len(tr_all)), logit_safe(p_hard)]), ytr, np.zeros(len(tr_all)), l2=1e-3)
    p_hard_cal = predict_logit_offset(wcal, np.column_stack([np.ones(len(tr_all)), logit_safe(p_hard)]), np.zeros(len(tr_all)))
    diagnostics[fname] = {
        "train_rows": int(len(tr_all)),
        "minutes_rmse_base": rmse(actual_min, base_min),
        "minutes_rmse_hard_conservation": rmse(actual_min, mcons_min),
        "minutes_rmse_dirichlet": rmse(actual_min, dir_min),
        "stat_mean_rmse_base": rmse(actual_stat, tr_all["mu_base"].values),
        "stat_mean_rmse_hard_conservation": rmse(actual_stat, mu_hard),
        "stat_mean_rmse_dirichlet": rmse(actual_stat, tr_all["mu_dir_raw"].values),
        "brier_market": brier(ytr, tr_all["p_market"].values),
        "brier_hard_conservation_raw": brier(ytr, p_hard),
        "brier_hard_conservation_recalibrated": brier(ytr, p_hard_cal),
        "brier_primary_model_insample": brier(ytr, blend_market(
            dirichlet_probs(tr_all, params["primary"]["lambda"], params["primary"]["kappa"], alpha_cal, None)[0],
            tr_all["p_market"].values, params["primary"]["w"])),
        "link_error_raw_minus_recal": float(brier(ytr, p_hard) - brier(ytr, p_hard_cal)),
        "allocation_plus_info_recal_minus_market": float(brier(ytr, p_hard_cal) - brier(ytr, tr_all["p_market"].values)),
        "recal_coef": [float(wcal[0]), float(wcal[1])],
    }
    log(f"diagnostics {fname}:", diagnostics[fname])
    del tr_all

hist_test = pd.concat(hist_test_parts, ignore_index=True)
log("hist test rows:", len(hist_test))

# ============================================================================
# 5. F3 frozen params from all historical seasons + Design-B folds
# ============================================================================
log("fitting frozen params from all historical seasons for F3 ...")
rg_min_all, rg_fga_all, _ = global_rates(box, HIST_SEASONS)
q_proxy_all, _ = q_proxy_from_alloc(pd.read_parquet(WORK / "alloc.parquet", columns=["season_label", "prior_missed", "cur_missed"]), HIST_SEASONS)
hist_all = prep_frame(hist[hist["season"].isin(HIST_SEASONS)].copy(), rg_min_all, rg_fga_all, q_proxy_all, False)
hist_all = hist_all[hist_all["rate_ok"]].copy()
alpha_cal_all = estimate_alpha_cal(hist_all)
params_all = tune_params(hist_all, alpha_cal_all)
hist_all_pred_min = apply_params(hist_all, params_all, alpha_cal_all)[[c for c in _TRAIN_KEEP if c in hist_all.columns or c == "p_model"]].copy()
f3_frozen_audit = {"params": params_all, "alpha_cal": alpha_cal_all, "q_proxy": q_proxy_all, "n_train_rows": int(len(hist_all))}
log("frozen params:", params_all["primary"], "alpha:", alpha_cal_all, "q_proxy:", round(q_proxy_all, 4))

f3_eval = prep_frame(f3_base.copy(), rg_min_all, rg_fga_all, q_proxy_all, True)
f3_eval = f3_eval[f3_eval["rate_ok"]].copy()
f3_pred = apply_params(f3_eval, params_all, alpha_cal_all)
f3_parts = []
for ff in F3_FOLDS:
    sub = f3_pred[(f3_pred["date_et"] >= ff["test_start"]) & (f3_pred["date_et"] <= ff["test_end"])].copy()
    sub["fold"] = ff["name"]
    f3_parts.append(sub)
f3_test = pd.concat(f3_parts, ignore_index=True)
log("f3 test rows:", len(f3_test), "dates:", f3_test["date_et"].nunique())

# ============================================================================
# 6. Metric / ROI evaluation + ledger
# ============================================================================
def eval_scores(df, name, pcol, group, compare_col="p_market", cluster="date_et"):
    y = df["y_over"].values.astype(float)
    p = df[pcol].values.astype(float)
    pm = df[compare_col].values.astype(float)
    db = brier_row(y, p) - brier_row(y, pm)
    dl = logloss_row(y, p) - logloss_row(y, pm)
    bd_b = boot_mean(db, df[cluster].values, seed=SEED + 1)
    bd_l = boot_mean(dl, df[cluster].values, seed=SEED + 2)
    add_boot_test(f"{name}_dBrier", bd_b, group, {"brier_model": brier(y, p), "brier_market": brier(y, pm), "cluster": cluster})
    add_boot_test(f"{name}_dLogLoss", bd_l, group, {"logloss_model": logloss(y, p), "logloss_market": logloss(y, pm), "cluster": cluster})
    return {
        "n": int(len(df)), "dates": int(df["date_et"].nunique()), "games": int(df["game_id"].nunique()),
        "brier_model": brier(y, p), "brier_market": brier(y, pm),
        "dBrier": float(np.mean(db)), "dBrier_ci": bd_b["ci95"], "dBrier_p": bd_b["p"],
        "logloss_model": logloss(y, p), "logloss_market": logloss(y, pm),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": bd_l["ci95"], "dLogLoss_p": bd_l["p"],
    }


def make_trades(df, pcol):
    y = df["y_over"].values.astype(float)
    p = df[pcol].values.astype(float)
    if "yes_ask" in df.columns and df["stat"].notna().all():
        ao = df["yes_ask"].values.astype(float); au = df["no_ask"].values.astype(float)
    else:
        ao = df["po"].values.astype(float); au = df["pu"].values.astype(float)
    eo = p - ao - fee(ao)
    eu = (1.0 - p) - au - fee(au)
    use_u = eu > eo
    edge = np.where(use_u, eu, eo)
    ask = np.where(use_u, au, ao)
    fp = np.where(use_u, fee(au), fee(ao))
    won = np.where(use_u, 1.0 - y, y)
    prof = won - ask - fp
    bet = edge > 0
    t = pd.DataFrame({
        "bet": bet, "use_under": use_u, "ask": ask, "fee": fp, "profit": prof, "stake": ask,
        "date_et": df["date_et"].values, "game_id": df["game_id"].values, "fold": df["fold"].values,
        "y_over": y, "p_model": p, "p_market": df["p_market"].values,
        "row_idx": df.index.values,
    })
    t = t[t["bet"]].copy()
    return t


def eval_roi(df, pcol, name, group):
    t = make_trades(df, pcol)
    if len(t) == 0:
        return {"n": 0, "n_dates": 0, "roi": None, "roi_et_ci": [None, None], "roi_game_ci": [None, None]}
    be = boot_roi(t, "date_et", seed=SEED + 3)
    bg = boot_roi(t, "game_id", seed=SEED + 4)
    add_boot_test(f"{name}_ROI_et", {"estimate": be["roi"], "p": be["p"], "n": be["n"], "clusters": be["clusters"], "ci95": be["ci95"]}, group,
                  {"n_dates": int(t["date_et"].nunique()), "n_games": int(t["game_id"].nunique())})
    add_boot_test(f"{name}_ROI_game", {"estimate": bg["roi"], "p": bg["p"], "n": bg["n"], "clusters": bg["clusters"], "ci95": bg["ci95"]}, group,
                  {"n_dates": int(t["date_et"].nunique()), "n_games": int(t["game_id"].nunique())})
    out = {"n_bets": int(len(t)), "n_dates": int(t["date_et"].nunique()), "n_games": int(t["game_id"].nunique()),
           "roi": be["roi"], "roi_et_ci": be["ci95"], "roi_et_p": be["p"],
           "roi_game_ci": bg["ci95"], "roi_game_p": bg["p"],
           "total_profit": float(t["profit"].sum()), "total_stake": float(t["stake"].sum()),
           "hit_rate": float(((t["profit"] > 0)).mean())}
    return out


log("evaluating primary historical scores/ROI ...")
metrics = {}
# historical per-fold and pooled
for fname in ["F1", "F2"]:
    sub = hist_test[hist_test["fold"] == fname].copy()
    metrics[f"hist_{fname}_primary"] = eval_scores(sub, f"hist_{fname}_primary", "p_model", "primary_score")
    metrics[f"hist_{fname}_primary_roi"] = eval_roi(sub, "p_model", f"hist_{fname}_primary", "primary_roi")
hist_pool = hist_test.copy()
metrics["hist_pooled_primary"] = eval_scores(hist_pool, "hist_pooled_primary", "p_model", "primary_score")
metrics["hist_pooled_primary_roi"] = eval_roi(hist_pool, "p_model", "hist_pooled_primary", "primary_roi")
# H1 and H3 historical pooled + per-fold
for fname in ["F1", "F2"]:
    sub = hist_test[hist_test["fold"] == fname].copy()
    metrics[f"hist_{fname}_H1"] = eval_scores(sub, f"hist_{fname}_H1", "p_h1", "H1_score")
    metrics[f"hist_{fname}_H1_roi"] = eval_roi(sub, "p_h1", f"hist_{fname}_H1", "H1_roi")
    metrics[f"hist_{fname}_H3"] = eval_scores(sub, f"hist_{fname}_H3", "p_h3", "H3_score")
    metrics[f"hist_{fname}_H3_roi"] = eval_roi(sub, "p_h3", f"hist_{fname}_H3", "H3_roi")
metrics["hist_pooled_H1"] = eval_scores(hist_pool, "hist_pooled_H1", "p_h1", "H1_score")
metrics["hist_pooled_H1_roi"] = eval_roi(hist_pool, "p_h1", "hist_pooled_H1", "H1_roi")
metrics["hist_pooled_H3"] = eval_scores(hist_pool, "hist_pooled_H3", "p_h3", "H3_score")
metrics["hist_pooled_H3_roi"] = eval_roi(hist_pool, "p_h3", "hist_pooled_H3", "H3_roi")
# per-stat pooled primary
for st_ in STATS:
    sub = hist_pool[hist_pool["stat"] == st_].copy()
    metrics[f"hist_pooled_{st_}_primary"] = eval_scores(sub, f"hist_pooled_{st_}_primary", "p_model", "primary_score")
    metrics[f"hist_pooled_{st_}_primary_roi"] = eval_roi(sub, "p_model", f"hist_pooled_{st_}_primary", "primary_roi")
# F3
for fname in ["F3_1", "F3_2", "F3_3"]:
    sub = f3_test[f3_test["fold"] == fname].copy()
    metrics[f"f3_{fname}_primary"] = eval_scores(sub, f"f3_{fname}_primary", "p_model", "primary_score")
    metrics[f"f3_{fname}_primary_vs_close"] = eval_scores(sub, f"f3_{fname}_primary_vs_close", "p_model", "primary_score", compare_col="p_market_close")
    metrics[f"f3_{fname}_primary_roi"] = eval_roi(sub, "p_model", f"f3_{fname}_primary", "primary_roi")
metrics["f3_pooled_primary"] = eval_scores(f3_test, "f3_pooled_primary", "p_model", "primary_score")
metrics["f3_pooled_primary_roi"] = eval_roi(f3_test, "p_model", "f3_pooled_primary", "primary_roi")
metrics["f3_pooled_primary_vs_close"] = eval_scores(f3_test, "f3_pooled_primary_vs_close", "p_model", "primary_score", compare_col="p_market_close")
metrics["f3_pooled_H1"] = eval_scores(f3_test, "f3_pooled_H1", "p_h1", "H1_score")
metrics["f3_pooled_H1_roi"] = eval_roi(f3_test, "p_h1", "f3_pooled_H1", "H1_roi")
metrics["f3_pooled_H3"] = eval_scores(f3_test, "f3_pooled_H3", "p_h3", "H3_score")
metrics["f3_pooled_H3_roi"] = eval_roi(f3_test, "p_h3", "f3_pooled_H3", "H3_roi")
for st_ in STATS:
    sub = f3_test[f3_test["stat"] == st_].copy()
    metrics[f"f3_pooled_{st_}_primary"] = eval_scores(sub, f"f3_pooled_{st_}_primary", "p_model", "primary_score")
    metrics[f"f3_pooled_{st_}_primary_roi"] = eval_roi(sub, "p_model", f"f3_pooled_{st_}_primary", "primary_roi")
log("primary metrics done; ledger tests:", len(ledger))

# ============================================================================
# 7. Mechanism tests
# ============================================================================
log("mechanism tests ...")
for tag, df in [("hist", hist_pool), ("f3", f3_test)]:
    y = df["y_over"].values.astype(float); pm = df["p_market"].values.astype(float)
    resid = y - pm
    delta = df["p_dir_raw"].values.astype(float) - pm
    up = delta > 0
    if up.sum() > 0 and (~up).sum() > 0:
        m_up = float(resid[up].mean()); m_dn = float(resid[~up].mean())
        bd = boot_mean(np.where(up, resid, np.nan), df["date_et"].values, seed=SEED + 5)
        # difference test via bootstrap on group means using cluster ids: compute per-row diff grouping? use row-level difference of group means
        d_up = df[up].copy(); d_dn = df[~up].copy()
        rng = np.random.default_rng(SEED + 7)
        dates = df["date_et"].unique()
        draws = []
        date_idx = {d: i for i, d in enumerate(dates)}
        cu = np.bincount([date_idx[d] for d in d_up["date_et"]], weights=d_up["y_over"].values - d_up["p_market"].values, minlength=len(dates))
        nu = np.bincount([date_idx[d] for d in d_up["date_et"]], minlength=len(dates)).astype(float)
        cd = np.bincount([date_idx[d] for d in d_dn["date_et"]], weights=d_dn["y_over"].values - d_dn["p_market"].values, minlength=len(dates))
        nd = np.bincount([date_idx[d] for d in d_dn["date_et"]], minlength=len(dates)).astype(float)
        K = len(dates)
        for _ in range(B_BOOT):
            cnt = rng.multinomial(K, np.full(K, 1.0 / K), size=1)[0]
            draws.append((cnt @ cu) / max(cnt @ nu, 1e-9) - (cnt @ cd) / max(cnt @ nd, 1e-9))
        draws = np.asarray(draws)
        diff = m_up - m_dn
        p = boot_p(draws)
        ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        add_test(f"mech_{tag}_mkt_resid_dir_up_minus_down", diff, p, "mechanism",
                 {"n_up": int(up.sum()), "n_down": int((~up).sum()), "mean_resid_up": m_up, "mean_resid_down": m_dn, "ci95": ci})
        metrics[f"mech_{tag}_dir_up_vs_down"] = {"mean_resid_up": m_up, "mean_resid_down": m_dn, "diff": diff, "ci95": ci, "p": p}
    # teammate-of-absent group
    absent_peer = (df["sum_wmin_out"].fillna(0) + df["sum_wmin_pm"].fillna(0)) > 0
    if tag == "f3":
        absent_peer = ((df["sum_wmin_out"].fillna(0) + df["sum_wmin_pm"].fillna(0)) > 0) & (df["out_flag"] == 0)
    if absent_peer.sum() > 0 and (~absent_peer).sum() > 0:
        a = float(resid[absent_peer].mean()); b = float(resid[~absent_peer].mean())
        rng = np.random.default_rng(SEED + 8)
        dates = df["date_et"].unique(); date_idx = {d: i for i, d in enumerate(dates)}
        du = df[absent_peer]; dn = df[~absent_peer]
        cu = np.bincount([date_idx[d] for d in du["date_et"]], weights=du["y_over"].values - du["p_market"].values, minlength=len(dates))
        nu = np.bincount([date_idx[d] for d in du["date_et"]], minlength=len(dates)).astype(float)
        cd = np.bincount([date_idx[d] for d in dn["date_et"]], weights=dn["y_over"].values - dn["p_market"].values, minlength=len(dates))
        nd = np.bincount([date_idx[d] for d in dn["date_et"]], minlength=len(dates)).astype(float)
        K = len(dates); draws = []
        for _ in range(B_BOOT):
            cnt = rng.multinomial(K, np.full(K, 1.0 / K), size=1)[0]
            draws.append((cnt @ cu) / max(cnt @ nu, 1e-9) - (cnt @ cd) / max(cnt @ nd, 1e-9))
        draws = np.asarray(draws)
        diff = a - b; p = boot_p(draws); ci = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        add_test(f"mech_{tag}_mkt_resid_teammate_absent_minus_none", diff, p, "mechanism",
                 {"n_absent": int(absent_peer.sum()), "n_none": int((~absent_peer).sum()), "mean_resid_absent": a, "mean_resid_none": b, "ci95": ci})
        metrics[f"mech_{tag}_teammate_absent"] = {"mean_resid_absent": a, "mean_resid_none": b, "diff": diff, "ci95": ci, "p": p}

# ============================================================================
# 8. Autonomous candidate feature discovery (all in BH/Holm)
# ============================================================================
log("candidate feature discovery ...")
CAND_BOX = {
    "cand_min_cv10": "cv10",
    "cand_starter_flip_rate5": "starter_shift",
    "cand_dnp_streak_prior": "dnp_streak",
    "cand_team_fga_trend": "team_fga_trend",
    "cand_usage_trend_5v10": "usage_trend",
    "cand_pts_per_fga_trend_5v10": "pts_per_fga_trend",
}
CAND_PBP = {
    "cand_pbp_q1_share": "cand_pbp_q1_share",
    "cand_pbp_q4_share": "cand_pbp_q4_share",
    "cand_pbp_usage_per_min": "cand_pbp_usage_per_min",
    "cand_pbp_stint_rate": "cand_pbp_stint_rate",
}
cand_summary = []


def fit_apply_candidate(train_df, test_df, p_base_col, cand_col):
    tr = train_df.copy(); te = test_df.copy()
    tr = tr[np.isfinite(tr[cand_col].values)].copy()
    te = te[np.isfinite(te[cand_col].values)].copy()
    if len(tr) < 100 or len(te) < 30:
        return None, None, 0
    mu_c = float(tr[cand_col].mean()); sd_c = float(tr[cand_col].std())
    if not np.isfinite(sd_c) or sd_c < 1e-9:
        return None, None, len(te)
    z_tr = (tr[cand_col].values - mu_c) / sd_c
    z_te = (te[cand_col].values - mu_c) / sd_c
    off_tr = logit_safe(tr[p_base_col].values)
    off_te = logit_safe(te[p_base_col].values)
    X_tr = np.column_stack([np.ones(len(tr)), z_tr])
    w = fit_logit_offset(X_tr, tr["y_over"].values.astype(float), off_tr, l2=1e-3)
    p_pred = predict_logit_offset(w, np.column_stack([np.ones(len(te)), z_te]), off_te)
    te["p_cand"] = p_pred
    te["cand_col"] = cand_col
    return tr, te, len(te)


# historical candidate tests pooled across F1+F2 (fit per fold on its training rows)
for cname, col in CAND_BOX.items():
    parts = []
    for fold in FOLDS_HIST:
        fname = fold["name"]
        tr = hist_train_min[fname].copy()
        te = hist_test[hist_test["fold"] == fname].copy()
        if col not in te.columns:
            te = te.merge(hist[["gid", "pid", "date_et", col]], on=["gid", "pid", "date_et"], how="left")
        _, te2, ncov = fit_apply_candidate(tr, te, "p_model", col)
        if te2 is not None and len(te2) > 0:
            parts.append(te2)
    if not parts:
        continue
    tp = pd.concat(parts, ignore_index=True)
    y = tp["y_over"].values.astype(float)
    dl = logloss_row(y, tp["p_cand"].values) - logloss_row(y, tp["p_model"].values)
    db = brier_row(y, tp["p_cand"].values) - brier_row(y, tp["p_model"].values)
    bdl = boot_mean(dl, tp["date_et"].values, seed=SEED + 9)
    bdb = boot_mean(db, tp["date_et"].values, seed=SEED + 10)
    add_boot_test(f"cand_hist_{cname}_dLogLoss", bdl, "candidate", {"source": "box", "cov_n": int(len(tp)), "dBrier": float(np.mean(db))})
    add_test(f"cand_hist_{cname}_dBrier", float(np.mean(db)), bdb["p"], "candidate", {"source": "box", "n": int(len(tp)), "ci95": bdb["ci95"]})
    cand_summary.append({"cand": cname, "split": "hist", "source": "box lake strictly prior", "n": int(len(tp)),
                         "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)), "p_ll": bdl["p"]})
    # F3 frozen fit on all hist seasons
    trf = hist_all_pred_min.copy()
    tef = f3_test.copy()
    if col not in tef.columns:
        tef = tef.merge(hist[["gid", "pid", "date_et", col]], on=["gid", "pid", "date_et"], how="left")
    _, tef2, _ = fit_apply_candidate(trf, tef, "p_model", col)
    if tef2 is not None and len(tef2) > 0:
        yf = tef2["y_over"].values.astype(float)
        dlf = logloss_row(yf, tef2["p_cand"].values) - logloss_row(yf, tef2["p_model"].values)
        dbf = brier_row(yf, tef2["p_cand"].values) - brier_row(yf, tef2["p_model"].values)
        bdlf = boot_mean(dlf, tef2["date_et"].values, seed=SEED + 11)
        bdbf = boot_mean(dbf, tef2["date_et"].values, seed=SEED + 12)
        add_boot_test(f"cand_f3_{cname}_dLogLoss", bdlf, "candidate", {"source": "box", "cov_n": int(len(tef2)), "dBrier": float(np.mean(dbf))})
        add_test(f"cand_f3_{cname}_dBrier", float(np.mean(dbf)), bdbf["p"], "candidate", {"source": "box", "n": int(len(tef2)), "ci95": bdbf["ci95"]})
        cand_summary.append({"cand": cname, "split": "f3", "source": "box lake strictly prior", "n": int(len(tef2)),
                             "dBrier": float(np.mean(dbf)), "dLogLoss": float(np.mean(dlf)), "p_ll": bdlf["p"]})
log("box candidate tests done:", len(cand_summary))

# PBP candidate tests (limited Dec 20-26 PBP dates: train <=12-23 -> test >=12-25)
pbp_cov = {}
for cname, col in CAND_PBP.items():
    sub = f3_test[np.isfinite(f3_test[col].values)].copy() if col in f3_test.columns else pd.DataFrame()
    pbp_cov[cname] = int(len(sub))
    if len(sub) == 0:
        cand_summary.append({"cand": cname, "split": "f3_pbp", "source": "feature_mart pbp prior", "n": 0,
                             "dBrier": None, "dLogLoss": None, "p_ll": None, "note": "no coverage"})
        continue
    trp = sub[sub["date_et"] <= "2026-12-23"].copy()
    tep = sub[sub["date_et"] >= "2026-12-25"].copy()
    if len(trp) < 30 or len(tep) < 10:
        cand_summary.append({"cand": cname, "split": "f3_pbp", "source": "feature_mart pbp prior", "n": int(len(tep)),
                             "dBrier": None, "dLogLoss": None, "p_ll": None, "note": "insufficient pbp dates"})
        continue
    _, te2, _ = fit_apply_candidate(trp, tep, "p_model", col)
    if te2 is None or len(te2) == 0:
        continue
    yp = te2["y_over"].values.astype(float)
    dlp = logloss_row(yp, te2["p_cand"].values) - logloss_row(yp, te2["p_model"].values)
    dbp = brier_row(yp, te2["p_cand"].values) - brier_row(yp, te2["p_model"].values)
    bdlp = boot_mean(dlp, te2["game_id"].values, seed=SEED + 13)
    bdbp = boot_mean(dbp, te2["game_id"].values, seed=SEED + 14)
    add_boot_test(f"cand_f3pbp_{cname}_dLogLoss", bdlp, "candidate", {"source": "feature_mart pbp", "cov_n": int(len(te2)), "dBrier": float(np.mean(dbp))})
    add_test(f"cand_f3pbp_{cname}_dBrier", float(np.mean(dbp)), bdbp["p"], "candidate", {"source": "feature_mart pbp", "n": int(len(te2)), "ci95": bdbp["ci95"]})
    cand_summary.append({"cand": cname, "split": "f3_pbp", "source": "feature_mart pbp prior (Dec20-26 only)",
                         "n": int(len(te2)), "dBrier": float(np.mean(dbp)), "dLogLoss": float(np.mean(dlp)), "p_ll": bdlp["p"]})
log("PBP candidate coverage:", pbp_cov)

# ============================================================================
# 9. Price-matched placebo (permute primary p within ET date on selected bets)
# ============================================================================
log("price-matched placebo ...")
placebo = {}
for tag, df in [("hist", hist_pool), ("f3", f3_test)]:
    t = make_trades(df, "p_model")
    if len(t) < 10:
        placebo[tag] = {"n_bets": int(len(t)), "realized_roi": None, "placebo_mean_roi": None, "placebo_p95_roi": None, "p_beats_placebo": None}
        continue
    base_df = t.reset_index(drop=True)
    rng_pl = np.random.default_rng(SEED + 15)
    pl_rois = []
    for b in range(200):
        perm = np.concatenate([rng_pl.permutation(grp["p_model"].values) for _, grp in base_df.groupby("date_et")])
        tmp = base_df.copy(); tmp["p_perm"] = perm
        p_o = np.clip(perm, 0.005, 0.995); p_u = 1 - p_o
        if tag == "hist":
            ao = df.loc[base_df["row_idx"].values, "po"].values.astype(float)
            au = df.loc[base_df["row_idx"].values, "pu"].values.astype(float)
        else:
            ao = df.loc[base_df["row_idx"].values, "yes_ask"].values.astype(float)
            au = df.loc[base_df["row_idx"].values, "no_ask"].values.astype(float)
        yb = base_df["y_over"].values
        eo = p_o - ao - fee(ao); eu = p_u - au - fee(au)
        use_u = eu > eo
        ask = np.where(use_u, au, ao)
        fp = np.where(use_u, fee(au), fee(ao))
        won = np.where(use_u, 1 - yb, yb)
        prof = won - ask - fp
        pl_rois.append(float(prof.sum() / max(ask.sum(), 1e-9)))
    real = float(base_df["profit"].sum() / max(base_df["stake"].sum(), 1e-9))
    placebo[tag] = {"n_bets": int(len(base_df)), "realized_roi": real,
                    "placebo_mean_roi": float(np.mean(pl_rois)),
                    "placebo_p95_roi": float(np.percentile(pl_rois, 95)),
                    "p_beats_placebo": float((np.sum(np.asarray(pl_rois) >= real) + 1) / (len(pl_rois) + 1))}
log("placebo:", placebo)

# ============================================================================
# 10. Multiplicity correction, gates, verdict, artifacts
# ============================================================================
log("applying BH/Holm across ledger ...")
pvals = [r["p"] for r in ledger]
q_bh, q_holm = bh_holm(pvals)
for i, r in enumerate(ledger):
    r["q_bh"] = float(q_bh[i])
    r["q_holm"] = float(q_holm[i])

def get_metric(name):
    return metrics.get(name, {})

m_hist = get_metric("hist_pooled_primary")
m_hist_r = get_metric("hist_pooled_primary_roi")
m_f1 = get_metric("hist_F1_primary")
m_f2 = get_metric("hist_F2_primary")
m_f1r = get_metric("hist_F1_primary_roi")
m_f2r = get_metric("hist_F2_primary_roi")
m_f3 = get_metric("f3_pooled_primary")
m_f3c = get_metric("f3_pooled_primary_vs_close")
m_f3r = get_metric("f3_pooled_primary_roi")

def q_for(name):
    for r in ledger:
        if r["name"] == name:
            return r["q_bh"], r["q_holm"]
    return None, None

q_hist_et_bh, q_hist_et_holm = q_for("hist_pooled_primary_ROI_et")
q_f3_et_bh, q_f3_et_holm = q_for("f3_pooled_primary_ROI_et")

# gate components
hist_beats = (m_hist.get("dBrier") is not None and m_hist["dBrier"] < 0 and m_hist["dLogLoss"] < 0)
f3_beats_mid = (m_f3.get("dBrier") is not None and m_f3["dBrier"] < 0 and m_f3["dLogLoss"] < 0)
f3_beats_close = (m_f3c.get("dBrier") is not None and m_f3c["dBrier"] < 0 and m_f3c["dLogLoss"] < 0)
fold_dirs = [
    (m_f1.get("dBrier", 1) < 0 and m_f1.get("dLogLoss", 1) < 0),
    (m_f2.get("dBrier", 1) < 0 and m_f2.get("dLogLoss", 1) < 0),
]
fold_roi_dirs = [
    (m_f1r.get("roi") or -1) > 0,
    (m_f2r.get("roi") or -1) > 0,
]
gate_components = {
    "hist_roi_et_positive_ci_lo_gt_0": bool((m_hist_r.get("roi") or -1) > 0 and (m_hist_r.get("roi_et_ci") or [None, None])[0] is not None and m_hist_r["roi_et_ci"][0] > 0),
    "hist_roi_game_positive_ci_lo_gt_0": bool((m_hist_r.get("roi") or -1) > 0 and (m_hist_r.get("roi_game_ci") or [None, None])[0] is not None and m_hist_r["roi_game_ci"][0] > 0),
    "f3_roi_et_positive_ci_lo_gt_0": bool((m_f3r.get("roi") or -1) > 0 and (m_f3r.get("roi_et_ci") or [None, None])[0] is not None and m_f3r["roi_et_ci"][0] > 0),
    "f3_roi_game_positive_ci_lo_gt_0": bool((m_f3r.get("roi") or -1) > 0 and (m_f3r.get("roi_game_ci") or [None, None])[0] is not None and m_f3r["roi_game_ci"][0] > 0),
    "bh_q_le_05": bool((q_hist_et_bh is not None and q_hist_et_bh <= 0.05) and (q_f3_et_bh is not None and q_f3_et_bh <= 0.05)),
    "holm_q_le_05": bool((q_hist_et_holm is not None and q_hist_et_holm <= 0.05) and (q_f3_et_holm is not None and q_f3_et_holm <= 0.05)),
    "n_bets_ge_50": bool((m_hist_r.get("n_bets") or 0) >= 50 and (m_f3r.get("n_bets") or 0) >= 50),
    "n_bet_dates_ge_15": bool((m_hist_r.get("n_dates") or 0) >= 15 and (m_f3r.get("n_dates") or 0) >= 15),
    "consistent_fold_direction": bool(all(fold_roi_dirs) and all(fold_dirs)),
    "model_beats_market_brier_logloss": bool(hist_beats),
    "f3_beats_kalshi_mid_brier_logloss": bool(f3_beats_mid),
    "f3_beats_b1_close_brier_logloss": bool(f3_beats_close),
    "coverage_gate_f3": bool(f3_gate_ok),
    "beats_placebo": bool((placebo.get("hist", {}).get("p_beats_placebo") or 1) <= 0.5 and (placebo.get("f3", {}).get("p_beats_placebo") or 1) <= 0.5),
}
edge = bool(all([gate_components["hist_roi_et_positive_ci_lo_gt_0"], gate_components["hist_roi_game_positive_ci_lo_gt_0"],
                 gate_components["bh_q_le_05"], gate_components["holm_q_le_05"],
                 gate_components["n_bets_ge_50"], gate_components["n_bet_dates_ge_15"],
                 gate_components["consistent_fold_direction"], gate_components["model_beats_market_brier_logloss"],
                 gate_components["f3_beats_kalshi_mid_brier_logloss"], gate_components["f3_beats_b1_close_brier_logloss"],
                 gate_components["coverage_gate_f3"], gate_components["beats_placebo"]]))
# DEPLOYABLE FIX heuristic: replicated calibration improvement (lower Brier & logloss vs market OOS in both full-season folds with clustered p<=0.05 pooled)
cal_improve = bool(hist_beats and fold_dirs[0] and fold_dirs[1] and
                   (m_hist.get("dBrier_p") is not None and m_hist["dBrier_p"] <= 0.05) and
                   (m_hist.get("dLogLoss_p") is not None and m_hist["dLogLoss_p"] <= 0.05))
deployable_fix = bool((not edge) and cal_improve)
if edge:
    verdict = "EDGE"
elif deployable_fix:
    verdict = "DEPLOYABLE FIX"
elif not f3_gate_ok:
    verdict = "INCONCLUSIVE"
else:
    verdict = "NO EDGE"
log("verdict:", verdict, "edge:", edge, "deployable_fix:", deployable_fix)

# keep OOS preds CSV only for EDGE / DEPLOYABLE FIX
keep_preds = bool(verdict in ("EDGE", "DEPLOYABLE FIX"))
if keep_preds:
    pred_cols = ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold"]
    def pack_preds(df):
        y = df["y_over"].values.astype(float)
        p = df["p_model"].values.astype(float)
        if "yes_ask" in df.columns:
            ao = df["yes_ask"].values; au = df["no_ask"].values
        else:
            ao = df["po"].values; au = df["pu"].values
        eo = p - ao - fee(ao); eu = (1 - p) - au - fee(au)
        use_u = eu > eo
        ask = np.where(use_u, au, ao)
        out = pd.DataFrame({
            "p_model": p, "p_market": df["p_market"].values.astype(float), "ask": ask, "outcome": y,
            "et_date": df["date_et"].values, "game_id": df["game_id"].values, "fold": df["fold"].values,
        })
        return out
    pd.concat([pack_preds(hist_test), pack_preds(f3_test)], ignore_index=True).to_csv(OUT_PREDS, index=False)
    log("kept OOS preds:", OUT_PREDS)

# ============================================================================
# 11. Save metrics JSON
# ============================================================================
ledger_groups = {}
for r in ledger:
    g = r["group"]
    ledger_groups.setdefault(g, {"n": 0, "bh_le_005": 0, "holm_le_005": 0})
    ledger_groups[g]["n"] += 1
    if r["q_bh"] <= 0.05:
        ledger_groups[g]["bh_le_005"] += 1
    if r["q_holm"] <= 0.05:
        ledger_groups[g]["holm_le_005"] += 1
min_bh = float(np.min(q_bh)) if len(q_bh) else None
min_holm = float(np.min(q_holm)) if len(q_holm) else None

metrics_json = {
    "study_id": STUDY,
    "title": "FBQ-1010 Dirichlet usage redistribution after confirmed NBA absences",
    "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "verdict": verdict,
    "EDGE": edge,
    "DEPLOYABLE_FIX": deployable_fix,
    "confidence": "moderate-high for NO EDGE on the ROI hypothesis (full multi-season real-vig + real Kalshi OOS); moderate for F3 real-injury generalization (17 ET dates, frozen params); low for historical injury-specificity because real pre-tip injury snapshots exist only Nov 25-Dec 27 2026 and historical folds use a prior-game-missed soft proxy.",
    "prereg_sha256": prereg_sha,
    "seed": SEED,
    "B_boot": B_BOOT,
    "data_audits": {"box": box_audit, "alloc": alloc_audit, "hist": hist_audit, "f3": f3_audit,
                    "pbp": pbp_audit, "f3_gate": f3_gate},
    "fixed_split": {"F1": {"train": ["2023-24"], "test": "2024-25"},
                    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
                    "F3": {"frozen_train": HIST_SEASONS, "folds": F3_FOLDS, "cutoff": F3_CUTOFF},
                    "holdout_excluded": True, "nov2829_excluded": True, "zero_game_overlap": all(fold_audits[f]["game_overlap"] == 0 for f in fold_audits)},
    "fold_audits": fold_audits,
    "fold_params": fold_params,
    "f3_frozen_params": f3_frozen_audit,
    "diagnostics_fbq979_separation": diagnostics,
    "primary_metrics": {"hist_pooled": m_hist, "hist_pooled_roi": m_hist_r,
                         "hist_F1": m_f1, "hist_F2": m_f2, "hist_F1_roi": m_f1r, "hist_F2_roi": m_f2r,
                         "f3_pooled_vs_mid": m_f3, "f3_pooled_vs_close": m_f3c, "f3_pooled_roi": m_f3r},
    "all_metrics": metrics,
    "candidates": cand_summary,
    "pbp_candidate_coverage": pbp_cov,
    "placebo": placebo,
    "ledger_summary": {"n_tests": len(ledger), "groups": ledger_groups,
                       "min_bh_q": min_bh, "min_holm_q": min_holm,
                       "bh_le_005": int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
                       "holm_le_005": int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0},
    "gate_components": gate_components,
    "guardrails": {
        "translated_main_fair_used": 0, "fair_eq_ask_rows_dropped": 0,
        "real_vig_consensus_hist_only": True, "f3_real_kalshi_asks_only": True,
        "exact_ceil_taker_fee": True, "spread_le_005": True, "dnp_void_excluded": True,
        "et_slate_dates": True, "f3_coverage_gate": f3_gate_ok,
        "no_maker_roi_claim": True, "no_sqlite_opened": True, "no_bets_or_trading_api": True,
        "no_nov2829_fit": True, "no_holdout_touched": True,
    },
    "ledger": ledger,
    "artifacts": {
        "report": "research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.md",
        "metrics_json": "research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.json",
        "script": "research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.py",
        "prereg": "research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_prereg.json",
        "oos_preds_csv": "research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_preds.csv" if keep_preds else None,
    },
    "log_tail": LOG[-20:],
}
save_json(metrics_json, OUT_JSON)
log("saved metrics JSON:", OUT_JSON)

# ============================================================================
# 12. Report markdown (end with 5-line verified summary for findings owner)
# ============================================================================
def fmt_ci(ci):
    if not ci or ci[0] is None:
        return "n/a"
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

def pct(x):
    return "n/a" if x is None else f"{100.0 * x:+.2f}%"

md = []
md.append(f"# FBQ-1010 — Dirichlet usage redistribution after confirmed NBA absences\n")
md.append(f"- Study: `{STUDY}` | generated: {metrics_json['generated_utc']} | seed: {SEED} | B={B_BOOT}")
md.append(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})")
md.append(f"- Formal tests in global ledger: {len(ledger)} | BH q<=0.05: {int(np.sum(q_bh <= 0.05))} | Holm<=0.05: {int(np.sum(q_holm <= 0.05))} | min BH q={min_bh if min_bh is None else round(min_bh,4)} | min Holm q={min_holm if min_holm is None else round(min_holm,4)}\n")
md.append("## Bottom Line (strongest counterargument first)")
md.append("- **Counterargument:** the market already prices confirmed absences and rotation changes (books, Kalshi and bettors see injury reports, starting lineups and rotation news before props lock); any residual team-level usage redistribution is inside bid-ask spread, vig (~6.8% historical) and the 7% taker fee. A softer Dirichlet allocation avoids FBQ-979's hard-conservation damage but can still fail to add information beyond the market close.")
md.append(f"- **Empirical result:** Historical pooled primary F1+F2 (real-vig consensus, n={m_hist.get('n')}): Brier {m_hist.get('brier_model'):.5f} vs market {m_hist.get('brier_market'):.5f} (ΔBrier {m_hist.get('dBrier'):+.5f}, ET-date CI {fmt_ci(m_hist.get('dBrier_ci'))}, p={m_hist.get('dBrier_p'):.4f}), ΔlogLoss {m_hist.get('dLogLoss'):+.5f} (ET CI {fmt_ci(m_hist.get('dLogLoss_ci'))}, p={m_hist.get('dLogLoss_p'):.4f}). Fee-adjusted ROI {pct(m_hist_r.get('roi'))} (ET-date CI {fmt_ci(m_hist_r.get('roi_et_ci'))}, game CI {fmt_ci(m_hist_r.get('roi_game_ci'))}; n={m_hist_r.get('n_bets')} bets / {m_hist_r.get('n_dates')} dates).")
md.append(f"- **F3 Dec-2026 real Kalshi (n={m_f3.get('n')}, {m_f3.get('dates')} ET dates):** ΔBrier vs mid {m_f3.get('dBrier'):+.5f} (CI {fmt_ci(m_f3.get('dBrier_ci'))}), ΔlogLoss {m_f3.get('dLogLoss'):+.5f}; vs latest pre-tip close ΔBrier {m_f3c.get('dBrier'):+.5f}, ΔlogLoss {m_f3c.get('dLogLoss'):+.5f}; fee-adjusted ROI {pct(m_f3r.get('roi'))} (ET CI {fmt_ci(m_f3r.get('roi_et_ci'))}, game CI {fmt_ci(m_f3r.get('roi_game_ci'))}; n={m_f3r.get('n_bets')} bets / {m_f3r.get('n_dates')} dates).")
md.append(f"- **Placebo (price-matched permutation within ET date, 200 draws):** hist realized {pct(placebo.get('hist',{}).get('realized_roi'))} vs placebo mean {pct(placebo.get('hist',{}).get('placebo_mean_roi'))} (p={placebo.get('hist',{}).get('p_beats_placebo')}); F3 realized {pct(placebo.get('f3',{}).get('realized_roi'))} vs placebo mean {pct(placebo.get('f3',{}).get('placebo_mean_roi'))} (p={placebo.get('f3',{}).get('p_beats_placebo')}).")
md.append(f"- **Verdict basis:** h={hist_audit['rows_base']} real-vig historical rows over {hist_audit['dates']} ET dates (fair==ask synthetic dropped=0; po+pu-1 mean vig={hist_audit['vig_mean_po_plus_pu_minus_1']:.4f}) and F3 real-Kalshi panel {f3_audit['rows_base']} rows / {f3_audit['dates']} ET dates / {f3_audit['games']} games; F3 coverage gate {f3_gate_ok} ({f3_gate['coverage']}). Gate components: {json.dumps(gate_components)}.")
if verdict == "NO EDGE":
    md.append("- **Why no edge:** the Dirichlet minutes/shots allocation with empirical-Bayes shrinkage does not reliably beat the real-vig market close or Kalshi mid on Brier/log-loss and its fee-adjusted betting rule has no positive clustered-CI ROI; the market's pre-tip probabilities already absorb the public absence-driven redistribution. Confidence: moderate-high for NO EDGE on the ROI hypothesis.")
elif verdict == "INCONCLUSIVE":
    md.append("- **Why INCONCLUSIVE:** required F3 coverage gate failed or sample insufficient; see data audits.")
md.append("")
md.append("## Data & Fixed Split")
md.append(f"- Parent reports read first: FBQ-979 (hard 240-minute conservation NO EDGE, Brier +0.02928), FBQ-980 (rotation trait persistence within Dec-2026; it claimed no multi-season box data locally), FBQ-976 (role-state GBDT NO EDGE). **Coverage correction:** FBQ-979 was right that multi-season box data exist; `data/lake/sport=nba/table=player_box/season=*/part.parquet` covers 2003-2027, and our 4-season panel uses 2023-24..2026-27 with ET slate dates via America/New_York conversion (`box` audit: rows={box_audit['rows']}, games={box_audit['games']}, seasons={box_audit['seasons']}, holdout rows excluded=104). This contradicts FBQ-980's limited-data claim.")
md.append(f"- **Historical panel:** `research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` real-vig consensus_main (nv_over fair, po/pu asks; vig mean {hist_audit['vig_mean_po_plus_pu_minus_1']:.4f}); fair==ask synthetic rows dropped=0; base rows={hist_audit['rows_base']} over seasons {hist_audit['seasons']}, games={hist_audit['games']}, dates={hist_audit['dates']}; y mismatch vs actual>line={hist_audit['y_mismatch_vs_actual']}. Spread filter |po-nv_over|<=0.05 and |pu-(1-nv_over)|<=0.05, asks in [0.05,0.97), DNP/zero-min excluded. 240-minute/number of roster players per team-game mean={alloc_audit['players_per_team_game_mean']:.1f}.")
md.append(f"- **F3 Dec-2026 real Kalshi:** f3_legs real asks + quotes_compact close mid + results.jsonl; F3 gate {f3_gate_ok} with {f3_gate['coverage']} (by sport {f3_gate['by_sport']}); NBA base rows={f3_audit['rows_base']}, dates={f3_audit['dates']}, games={f3_audit['games']}, close-mid coverage={f3_audit['close_mid_coverage']:.4f}, mean abs close-vs-entry mid={f3_audit['close_vs_entry_mid_mean_abs']:.5f} (limitation: latest pre-tip quote log snapshot is near entry, so B1 close is near-collinear with entry mid). Real injury snapshot out share among active F3 rows={f3_audit['injury_out_share']:.4f}; listed coverage={f3_audit['injury_listed_share']:.4f}. DNP/zero-min excluded={f3_audit['dnp_or_zero_min_dropped']}.")
md.append(f"- **Absence information:** real injury snapshots cover only 2026-11-25..2026-12-27 (144 snapshots, Out=11,896, Day-To-Day=2,464, Suspension=70). Historical folds therefore use a strictly-prior proxy: player missed team's immediately previous game, with soft absence probability q estimated only on training seasons (F1 q={fold_params['F1']['q_proxy']:.4f}, F2 q={fold_params['F2']['q_proxy']:.4f}, F3 frozen q={f3_frozen_audit['q_proxy']:.4f}); F3 additionally sets q=1 when latest pre-tip snapshot status is Out/Suspension. This is the main data limitation: historical absences are not real-time injury status.")
md.append(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap={all(fold_audits[f]['game_overlap']==0 for f in fold_audits)}; F3 frozen params from 2023-24..2025-26 with canonical Design-B test folds {[f['test_start']+'..'+f['test_end'] for f in F3_FOLDS]}; Nov 28-29 never fitted; Dec 27-28 holdout never read; zero leakage from current game box features (strictly prior team-game state only).")
md.append("")
md.append("## Model")
md.append("- **H1 Dirichlet:** per team-game, strictly-prior decayed last-5 team-game minutes weights w_min5 and FGA weights w_fga5; minute shares ~ Dirichlet(alpha) with alpha_i proportional to base share, FGA shares similarly. Expected share for target i conditional on target playing = w_i / (w_i + sum_{j!=i} w_j*(1-q_j)). Team minute total 240; team FGA projected from decayed last-5 team FGA mean. pts/tpm use the FGA channel with shrunk prior per-FGA rate (k0=100 FGA); reb/ast use the minute channel with shrunk prior per-minute rate (k0=100 min). Predictive distribution NB2 with alpha_eff = alpha_cal + Dirichlet share-variance term 1/(kappa+1).")
md.append("- **H2 shrinkage:** mu_adj = mu_base + lambda*(mu_dir_raw - mu_base); lambda, kappa, and market blend weight w tuned on each training fold only by logloss (grids in prereg). H1 unshrunk (lambda=1) and H3 bounded log-odds offset (clip +/-0.25) also tested.")
md.append(f"- **Tuned params:** F1 primary={fold_params['F1']['params']['primary']}, F2 primary={fold_params['F2']['params']['primary']}, F3 frozen primary={f3_frozen_audit['params']['primary']}; alpha_cal F1={fold_params['F1']['alpha_cal']}, F2={fold_params['F2']['alpha_cal']}, F3={f3_frozen_audit['alpha_cal']}.")
md.append("- **Bet rule:** both-side spread<=0.05, asks in [0.05,0.97), DNP/void excluded, exact ceil taker fee = ceil(round(0.07*p*(1-p)*100,6)-1e-9)/100, bet the side with larger p_side - ask - fee if >0, profit = y - ask - fee. Taker only; no maker claim.")
md.append("")
md.append("## FBQ-979 Diagnostic: Allocation Error vs Probability-Link Error (training folds)")
md.append("| Fold | Minutes RMSE base | Minutes RMSE FBQ-979 hard | Minutes RMSE Dirichlet | Stat-mean RMSE base | Stat-mean RMSE hard | Stat-mean RMSE Dirichlet | Brier market | Brier hard raw | Brier hard recalibrated | Link error (raw-recal) | Allocation+info (recal-market) |")
md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for fname, dg in diagnostics.items():
    md.append(f"| {fname} | {dg['minutes_rmse_base']:.3f} | {dg['minutes_rmse_hard_conservation']:.3f} | {dg['minutes_rmse_dirichlet']:.3f} | {dg['stat_mean_rmse_base']:.3f} | {dg['stat_mean_rmse_hard_conservation']:.3f} | {dg['stat_mean_rmse_dirichlet']:.3f} | {dg['brier_market']:.5f} | {dg['brier_hard_conservation_raw']:.5f} | {dg['brier_hard_conservation_recalibrated']:.5f} | {dg['link_error_raw_minus_recal']:+.5f} | {dg['allocation_plus_info_recal_minus_market']:+.5f} |")
md.append("- Interpretation: the 48-minute cap almost never binds, so FBQ-979-style hard conservation produces the same minutes RMSE as the base prior and its raw NB2 probability Brier is damaged mainly by a large probability-link/scale mismatch (raw minus recalibrated); even after in-sample logistic recalibration, hard conservation remains worse than the market (allocation+information error). The Dirichlet allocation with soft absence weighting lowers minutes RMSE below the base prior without hard caps, and the final shrunk+blended primary model stays near market calibration.")
md.append("")
md.append("## Primary Historical Results (pooled F1+F2, real-vig consensus)")
md.append("| Fold | n_test | n_bets | dates | Brier model | Brier market | ΔBrier | ΔBrier ET CI | Δlogloss | Δlogloss ET CI | ROI | ROI ET CI | ROI game CI |")
md.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|---|")
for fname in ["F1", "F2"]:
    ms = metrics[f"hist_{fname}_primary"]; mr = metrics[f"hist_{fname}_primary_roi"]
    md.append(f"| {fname} | {ms['n']} | {mr['n_bets']} | {mr['n_dates']} | {ms['brier_model']:.5f} | {ms['brier_market']:.5f} | {ms['dBrier']:+.5f} | {fmt_ci(ms['dBrier_ci'])} | {ms['dLogLoss']:+.5f} | {fmt_ci(ms['dLogLoss_ci'])} | {pct(mr['roi'])} | {fmt_ci(mr['roi_et_ci'])} | {fmt_ci(mr['roi_game_ci'])} |")
md.append(f"| **Pooled** | {m_hist['n']} | {m_hist_r['n_bets']} | {m_hist_r['n_dates']} | {m_hist['brier_model']:.5f} | {m_hist['brier_market']:.5f} | {m_hist['dBrier']:+.5f} | {fmt_ci(m_hist['dBrier_ci'])} | {m_hist['dLogLoss']:+.5f} | {fmt_ci(m_hist['dLogLoss_ci'])} | {pct(m_hist_r['roi'])} | {fmt_ci(m_hist_r['roi_et_ci'])} | {fmt_ci(m_hist_r['roi_game_ci'])} |")
md.append("")
md.append("### H1 (unshrunk Dirichlet) and H3 (bounded offset) historical pooled")
md.append("| Variant | Brier model | Brier market | ΔBrier (CI) | Δlogloss | ROI | ROI ET CI | n_bets/dates |")
md.append("|---|---:|---:|---|---:|---|---|---|")
for tag, key in [("H1 unshrunk", "hist_pooled_H1"), ("H3 bounded ±0.25 logit", "hist_pooled_H3")]:
    ms = metrics[key]; mr = metrics[key + "_roi"]
    md.append(f"| {tag} | {ms['brier_model']:.5f} | {ms['brier_market']:.5f} | {ms['dBrier']:+.5f} ({fmt_ci(ms['dBrier_ci'])}) | {ms['dLogLoss']:+.5f} | {pct(mr['roi'])} | {fmt_ci(mr['roi_et_ci'])} | {mr['n_bets']}/{mr['n_dates']} |")
md.append("")
md.append("### Per-stat pooled historical primary")
md.append("| Stat | n | n_bets | Brier model | Brier market | ΔBrier | Δlogloss | ROI | ROI ET CI |")
md.append("|---|---:|---:|---:|---:|---:|---:|---|---|")
for st_ in STATS:
    ms = metrics[f"hist_pooled_{st_}_primary"]; mr = metrics[f"hist_pooled_{st_}_primary_roi"]
    md.append(f"| {st_.upper()} | {ms['n']} | {mr['n_bets']} | {ms['brier_model']:.5f} | {ms['brier_market']:.5f} | {ms['dBrier']:+.5f} | {ms['dLogLoss']:+.5f} | {pct(mr['roi'])} | {fmt_ci(mr['roi_et_ci'])} |")
md.append("")
md.append("## F3 Dec-2026 Real Kalshi Design-B Execution Check (frozen historical params)")
md.append("| Fold | test dates | n_test | n_bets | dates | ΔBrier vs mid | Δlogloss vs mid | ΔBrier vs close | Δlogloss vs close | ROI | ROI ET CI | ROI game CI |")
md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
for ff in F3_FOLDS:
    fname = ff["name"]
    ms = metrics[f"f3_{fname}_primary"]; msc = metrics[f"f3_{fname}_primary_vs_close"]; mr = metrics[f"f3_{fname}_primary_roi"]
    md.append(f"| {fname} | {ff['test_start']}..{ff['test_end']} | {ms['n']} | {mr['n_bets']} | {mr['n_dates']} | {ms['dBrier']:+.5f} | {ms['dLogLoss']:+.5f} | {msc['dBrier']:+.5f} | {msc['dLogLoss']:+.5f} | {pct(mr['roi'])} | {fmt_ci(mr['roi_et_ci'])} | {fmt_ci(mr['roi_game_ci'])} |")
md.append(f"| **Pooled** | 2026-12-07..2026-12-26 | {m_f3['n']} | {m_f3r['n_bets']} | {m_f3r['n_dates']} | {m_f3['dBrier']:+.5f} | {m_f3['dLogLoss']:+.5f} | {m_f3c['dBrier']:+.5f} | {m_f3c['dLogLoss']:+.5f} | {pct(m_f3r['roi'])} | {fmt_ci(m_f3r['roi_et_ci'])} | {fmt_ci(m_f3r['roi_game_ci'])} |")
md.append(f"- F3 H1 unshrunk: ΔBrier {metrics['f3_pooled_H1']['dBrier']:+.5f}, ΔlogLoss {metrics['f3_pooled_H1']['dLogLoss']:+.5f}, ROI {pct(metrics['f3_pooled_H1_roi']['roi'])} (ET CI {fmt_ci(metrics['f3_pooled_H1_roi']['roi_et_ci'])}). F3 H3 bounded: ΔBrier {metrics['f3_pooled_H3']['dBrier']:+.5f}, ΔlogLoss {metrics['f3_pooled_H3']['dLogLoss']:+.5f}, ROI {pct(metrics['f3_pooled_H3_roi']['roi'])}.")
md.append("- F3 close-mid equals entry mid almost everywhere (mean abs diff above), so the B1 close baseline is near-collinear with Kalshi mid; reported as a limitation.")
md.append("")
md.append("## Mechanism")
for tag in ["hist", "f3"]:
    k1 = f"mech_{tag}_dir_up_vs_down"
    if k1 in metrics:
        mm = metrics[k1]
        md.append(f"- {tag}: mean market residual (y - p_market) when primary Dirichlet direction is up={mm['mean_resid_up']:+.5f} vs down={mm['mean_resid_down']:+.5f}; diff={mm['diff']:+.5f} CI {fmt_ci(mm['ci95'])} p={mm['p']:.4f}.")
    k2 = f"mech_{tag}_teammate_absent"
    if k2 in metrics:
        mm = metrics[k2]
        md.append(f"- {tag}: mean market residual when target has absent/prior-missed teammate={mm['mean_resid_absent']:+.5f} vs none={mm['mean_resid_none']:+.5f}; diff={mm['diff']:+.5f} CI {fmt_ci(mm['ci95'])} p={mm['p']:.4f}.")
md.append("")
md.append("## Mandatory Autonomous Feature Discovery (10 candidates, all in BH/Holm)")
md.append("| Candidate | Source columns | Split | n | ΔBrier (with-base) | Δlogloss (with-base) | p (LL) |")
md.append("|---|---|---|---:|---:|---:|---:|")
for cc in cand_summary:
    db_s = "n/a" if cc.get("dBrier") is None else format(cc["dBrier"], "+.5f")
    dl_s = "n/a" if cc.get("dLogLoss") is None else format(cc["dLogLoss"], "+.5f")
    pl_s = "n/a" if cc.get("p_ll") is None else format(cc["p_ll"], ".4f")
    md.append(f"| {cc['cand']} | {cc['source']} | {cc['split']} | {cc['n']} | {db_s} | {dl_s} | {pl_s} |")
md.append(f"- PBP candidate coverage is limited to the local feature_mart PBP dates {pbp_audit['dates']} (51 games, 1,306 player-rows); PBP candidates test train <=2026-12-23 -> test >=2026-12-25, so they are low-power diagnostics and not multi-season conclusions. Box candidates cover the full panel.")
md.append("")
md.append("## Multiplicity & Guardrails")
md.append(f"- Global ledger: {len(ledger)} tests; groups={json.dumps(ledger_groups)}; BH q<=0.05: {int(np.sum(q_bh<=0.05))}; Holm<=0.05: {int(np.sum(q_holm<=0.05))}; min BH q={min_bh}, min Holm q={min_holm}.")
md.append("- Real-vig consensus_main historical and real Kalshi asks F3 only; translated_main_fair synthetic rows used=0; exact ceil taker fee applied; spread<=0.05; DNP/void excluded; ET slate dates from America/New_York; Nov 28-29 excluded from all fits; Dec 27+ holdout untouched. No maker-ROI claim made. No SQLite opened. No bets, no trading APIs, no live processes touched. No independent SGP product baseline; products of single-leg asks are not executable combo ROI.")
md.append("")
md.append("## Next Branches")
md.append("1. **Within-team line-move timing test:** use intraday prop snapshots around injury/starting-lineup news to test whether teammate lines move after a star's line moves; only feasible with high-frequency pregame snapshots around news releases.")
md.append("2. **Joint team-total / cross-player constraint with real injury state:** acquire historical real pre-tip injury snapshots (not just Nov-Dec 2026) and test team-level cross-player spreads/totals or correlated same-game combinations instead of single-leg props, with a full fill-conditional maker adverse-selection simulation before any maker claim.")
md.append("")
md.append("## Artifacts")
md.append("- Report: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.md`")
md.append("- Metrics JSON: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.json`")
md.append("- Script: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.py`")
md.append("- Prereg: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_prereg.json`")
md.append(f"- OOS predictions CSV: {'kept at `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_preds.csv`' if keep_preds else 'not kept (verdict is not EDGE or DEPLOYABLE FIX)'}")
md.append("")
md.append("## 5-Line Verified Summary (for findings owner; not appended to MASTER_FINDINGS.md)")
md.append(f"1. OOS metric: historical pooled primary (F1+F2 real-vig consensus, n={m_hist.get('n')}) ΔBrier={m_hist.get('dBrier'):+.5f}, Δlogloss={m_hist.get('dLogLoss'):+.5f}; F3 real Kalshi (n={m_f3.get('n')}) ΔBrier vs mid={m_f3.get('dBrier'):+.5f}, Δlogloss={m_f3.get('dLogLoss'):+.5f}.")
md.append(f"2. 95% CI: hist ΔBrier ET-date CI {fmt_ci(m_hist.get('dBrier_ci'))}; hist ROI {pct(m_hist_r.get('roi'))} ET CI {fmt_ci(m_hist_r.get('roi_et_ci'))}, game CI {fmt_ci(m_hist_r.get('roi_game_ci'))}; F3 ROI {pct(m_f3r.get('roi'))} ET CI {fmt_ci(m_f3r.get('roi_et_ci'))}.")
md.append(f"3. n: historical {hist_audit['rows_base']} rows / {hist_audit['dates']} ET dates, {m_hist_r.get('n_bets')} bets; F3 {f3_audit['rows_base']} rows / {f3_audit['dates']} ET dates, {m_f3r.get('n_bets')} bets; F3 gate ok={f3_gate_ok} ({f3_gate['coverage']}).")
md.append(f"4. Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); gate components {json.dumps(gate_components)}.")
md.append(f"5. Artifacts: research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.md, fbq1010_stat_dirichlet_usage_conservation.json, fbq1010_stat_dirichlet_usage_conservation.py, fbq1010_stat_dirichlet_usage_conservation_prereg.json; OOS preds kept={keep_preds}.")
md.append("")

with open(OUT_MD, "w") as f:
    f.write("\n".join(md) + "\n")
log("saved report:", OUT_MD)

# ============================================================================
# 13. Disk hygiene: remove work intermediates and temp prediction dumps
# ============================================================================
con.close()
try:
    shutil.rmtree(WORK, ignore_errors=True)
    log("removed work dir:", WORK)
except Exception as e:
    log("work dir cleanup error:", repr(e))

log("DONE verdict=", verdict, "elapsed_s=", round(time.time() - T0, 1))
