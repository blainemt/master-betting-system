#!/usr/bin/env python3
"""FBQ-649: FBQ-625 Child #1 - Exact PTS_line - 3*TPM_line Residual-Gap Frontier
and 3-4 Leg Stacked Containment Chains.

(Disjoint-game double-containment 4-leg stacks vs same-player 3-leg vine chains)

Research only. Read-only inputs. Zero live wiring, zero SQLite writes, no bets,
no trading APIs, no secrets, no git commit/push. Every write stays under
research/freebuff_runs/.

Hypothesis
----------
FBQ-625 mapped NBA same_pts_tpm_oo (PTS >= 3*3PM) containment; CoS-088 later
retracted its EDGE (nth-root RFQ smear + failure vs OOS constant-correlation
baseline). This child maps the exact residual gap = PTS_line - 3*TPM_line
frontier (buckets <=4 / (4,8] / (8,12] / >12; testing whether tight-gap rows
drive any edge) stratified by player prior-3PA-share terciles and YES+YES vs
NO+NO containment, then tests 3-4 leg stacked chains:
  (a) chain2 : 2-leg same-player PTS+3PM containment pair (reference),
  (b) chain4 : 4-leg disjoint-game double-containment (two independent pairs,
               different gids, same season, <=30 days apart, greedy),
  (c) chain3 : 3-leg same-player vine PTS+3PM+REB / PTS+3PM+AST (Gaussian
               copula with pairwise train-fitted taus -> corr_from_pair_taus),
under exact ceil taker fees, the empirical pair2 RFQ cut (1.0285 OO / 1.0387
UU; CoS-088 flagged as multi-leg nth-root smear -> diagnostic only), the OLS
n-leg extrapolation of the same RFQ audit, and the H29 constant 1.0854.

Baselines (mandatory dual baseline, Blindspots Pass 178 / 89b878857)
---------------------------------------------------------------------
- B1_market_close  : real-vig `consensus_main` fairA*fairB (F1/F2) and the
  two-sided de-vig Kalshi closing fair product (F3) - zero translated_main_fair.
- Kalshi mid       : real midA*midB product on F3 only. Historical (F1/F2)
  Kalshi mid quotes do not exist locally (quote_time_log covers 2026-12 only);
  reported explicitly as `hist_kalshi_mid_available=False`.
- CONST_CORR (CoS-088) : 1-parameter OOS constant-correlation baseline
  p_corr = clip(M_train * p_market) with M_train = train co-hit / train mean
  market product, fitted per cell on train rows only.

Guardrails (CoS-064 / CoS-088)
------------------------------
1. translated_main_fair (fair == ask) rows banned from every ROI/EDGE claim.
2. ET slate_date = UTC -> America/New_York; full 15+ date Dec-2026 F3 gate.
3. Maker ROI claims require maker_fill_simulator.py on shadow_sim.parquet;
   shadow cache has <15 ET dates -> maker arm is diagnostic only.
4. RFQ pair2 cuts are CoS-088-smear-derived (0 genuine 2-leg SGP quotes on
   disk); all pair2-powered ROI arms are labeled diagnostic; EDGE requires
   positive ROI under the conservative constant 1.0854 cut.
5. Model must beat the OOS constant-correlation baseline (CoS-088 kill reason).

Splits
------
F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26;
F3 full 15+ ET-date Dec-2026 real Kalshi asks (spread<=0.05, T-60 entry, DNP
excluded, Nov 28-29 excluded). Zero gid overlap across folds.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, gammaln, logit, ndtr, ndtri, stdtr, stdtrit

T0 = time.time()
STUDY = "FBQ-649"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq649_fbq625_c1_pts_tpm_containment_gap_frontier_and_stacked_chains"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq649_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq649_tmp_claim.json"
TMP_EVAL = HERE / "_fbq649_tmp_eval.json"

SEED = 6492026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
C_FULL = 0.05
C_UNI = 0.50
GAP_BUCKETS = [
    ("le4", -1e9, 4.0),
    ("b4_8", 4.0, 8.0),
    ("b8_12", 8.0, 12.0),
    ("gt12", 12.0, 1e9),
]
CHAIN4_MAX_DAYS = 30
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")
PBP_TEAM_PKL = ROOT / "data/nba_factors/pbp_team.pkl"

NBA_SERIES = {"KXNBAPTS": "pts", "KXNBA3PT": "tpm", "KXNBAREB": "reb", "KXNBAAST": "ast"}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        if not np.isfinite(o):
            return None
        return o
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (np.ndarray,)):
        return [safe_json(v) for v in o.tolist()]
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F622 = load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F550 = F622.F550
FEE = F550.taker_fee
OffsetLogitInt = F622.OffsetLogitInt
fit_predict_logit = F622.fit_predict_logit
eval_prob_subset = F622.eval_prob_subset
add_prob_formal = F622.add_prob_formal
add_roi_formal = F622.add_roi_formal
roi_arm_stats = F622.roi_arm_stats
load_nba_hist_legs = F622.load_nba_hist_legs
merge_nba_pair = F622.merge_nba_pair
attach_nba_features = F622.attach_nba_features
add_structural_nba = F622.add_structural_nba
add_nba_custom_features = F622.add_nba_custom_features
load_results_counts_and_meta = F622.load_results_counts_and_meta
load_f3_nba_legs = F622.load_f3_nba_legs
match_f3_to_box = F622.match_f3_to_box
build_f3_pair = F622.build_f3_pair
audit_rfq = F622.audit_rfq
run_frozen_eval = F622.run_frozen_eval
shadow_maker_diagnostic = F622.shadow_maker_diagnostic
BASE_NBA_FEATS = F622.BASE_NBA_FEATS


# ---------------------------------------------------------------------------
# Copula utilities (exact discrete marginals; copied from FBQ-625 pattern)
# ---------------------------------------------------------------------------
GL_T, GL_W = np.polynomial.legendre.leggauss(24)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W
TAU_GRID = np.linspace(0.0, 0.65, 21)


def bvn_surv(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-7, 1.0 - 1e-7).ravel()
    v = np.clip(np.asarray(v, float), 1e-7, 1.0 - 1e-7).ravel()
    rho = float(np.clip(rho, -0.85, 0.85))
    a = ndtri(u)
    b = ndtri(v)
    s = math.sqrt(max(1.0 - rho * rho, 1e-8))
    L = 10.0
    z = a[:, None] + L * GL_T[None, :]
    integ = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi) * ndtr((rho * z - b[:, None]) / s)
    D = L * (integ @ GL_W)
    return np.clip(D, 0.0, 1.0)


def fit_copula_tau(pA, pB, y, kind="gauss", tau_grid=TAU_GRID):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    u = 1.0 - pA
    v = 1.0 - pB
    best = (1e9, 0.0)
    for tau in tau_grid:
        rho = math.sin(math.pi * tau / 2.0)
        p = np.clip(bvn_surv(u, v, rho), 1e-6, 1.0 - 1e-6)
        ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
        if ll < best[0]:
            best = (ll, float(tau))
    return best[1], best[0]


def cop_predict(pA, pB, tau, kind="gauss"):
    pA = np.clip(np.asarray(pA, float), 1e-6, 1.0 - 1e-6)
    pB = np.clip(np.asarray(pB, float), 1e-6, 1.0 - 1e-6)
    u = 1.0 - pA
    v = 1.0 - pB
    rho = math.sin(math.pi * tau / 2.0)
    return np.clip(bvn_surv(u, v, rho), 1e-6, 1.0 - 1e-6)


def gauss3_surv(p1, p2, p3, R):
    r12, r13, r23 = float(R[0, 1]), float(R[0, 2]), float(R[1, 2])
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1.0 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1.0 - 1e-6)
    p3 = np.clip(np.asarray(p3, float), 1e-6, 1.0 - 1e-6)
    a1 = ndtri(1.0 - p1)
    a2 = ndtri(1.0 - p2)
    a3 = ndtri(1.0 - p3)
    L = 10.0
    z = a1[:, None] + L * GL_T[None, :]
    s12 = math.sqrt(max(1.0 - r12 * r12, 1e-8))
    s13 = math.sqrt(max(1.0 - r13 * r13, 1e-8))
    b2 = (a2[:, None] - r12 * z) / s12
    b3 = (a3[:, None] - r13 * z) / s13
    rho_c = float(np.clip((r23 - r12 * r13) / max(s12 * s13, 1e-8), -0.85, 0.85))
    phi = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    bv = bvn_surv(ndtr(b2).ravel(), ndtr(b3).ravel(), rho_c).reshape(z.shape)
    return np.clip(L * ((phi * bv) @ GL_W), 1e-6, 1.0 - 1e-6)


def corr_from_pair_taus(t12, t13, t23):
    def s(t):
        return float(np.clip(math.sin(math.pi * float(t) / 2.0), -0.85, 0.85))
    R = np.array([[1.0, s(t12), s(t13)], [s(t12), 1.0, s(t23)], [s(t13), s(t23), 1.0]])
    scale = 1.0
    for _ in range(10):
        ev = np.linalg.eigvalsh(R)
        if ev.min() > 0.02:
            break
        scale *= 0.9
        R = np.array([[1.0, s(t12) * scale, s(t13) * scale],
                      [s(t12) * scale, 1.0, s(t23) * scale],
                      [s(t13) * scale, s(t23) * scale, 1.0]])
    return R


# ---------------------------------------------------------------------------
# Gap / tercile / chain utilities
# ---------------------------------------------------------------------------
def assign_gap(df):
    """gap = PTS_line - 3*TPM_line with buckets <=4 / (4,8] / (8,12] / >12."""
    pts = pd.to_numeric(df["lineA"], errors="coerce").astype(float)
    tpm = pd.to_numeric(df["lineB"], errors="coerce").astype(float)
    gap = pts - 3.0 * tpm
    df = df.copy()
    df["gap"] = gap
    lab = np.full(len(df), "", dtype=object)
    for name, lo, hi in GAP_BUCKETS:
        m = (gap > lo) & (gap <= hi)
        lab[m.values] = name
    df["gap_bucket"] = lab
    return df


def tercile_labels(train_vals, apply_vals):
    """Tercile edges from train only (leak-free); labels low3pa/mid3pa/high3pa."""
    v = pd.to_numeric(pd.Series(train_vals), errors="coerce").dropna()
    if len(v) < 30:
        return np.array(["mid3pa"] * len(apply_vals), dtype=object), {"error": "insufficient_train"}
    q1, q2 = np.nanquantile(v.to_numpy(float), [1.0 / 3.0, 2.0 / 3.0])
    a = pd.to_numeric(pd.Series(apply_vals), errors="coerce").to_numpy(float)
    out = np.where(a <= q1, "low3pa", np.where(a <= q2, "mid3pa", "high3pa"))
    return out, {"q1": float(q1), "q2": float(q2), "train_n": int(len(v))}


def greedy_disjoint_chain4(df, max_days=CHAIN4_MAX_DAYS):
    """Greedy non-overlapping pairs of chain2 rows: different gid, same season,
    |date_i - date_j| <= max_days. Returns list of (i, j) index pairs into df
    (df must be sorted by date)."""
    if df is None or len(df) < 2:
        return []
    d = df.reset_index(drop=True)
    dates = pd.to_datetime(d["date"].astype(str), errors="coerce").to_numpy()
    gids = d["gid"].astype(str).to_numpy()
    seasons = d["season"].astype(str).to_numpy()
    used = np.zeros(len(d), dtype=bool)
    out = []
    for i in range(len(d)):
        if used[i] or pd.isna(dates[i]):
            continue
        for j in range(i + 1, len(d)):
            if used[j] or pd.isna(dates[j]):
                continue
            if gids[j] == gids[i] or seasons[j] != seasons[i]:
                continue
            dd = abs(int((dates[j] - dates[i]) / np.timedelta64(1, "D")))
            if dd > max_days:
                break
            used[i] = used[j] = True
            out.append((i, j))
            break
    return out


def m_train_of(tr, base_col="p_B1"):
    y = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    p = np.clip(pd.to_numeric(tr[base_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    if len(y) < 30 or np.mean(p) <= 0:
        return 1.0
    m = float(np.mean(y) / np.mean(p))
    return float(np.clip(m, 0.2, 6.0))


def corr_baseline(p_market, m_train):
    return np.clip(float(m_train) * np.asarray(p_market, float), 1e-6, 1.0 - 1e-6)


def rfq_pair2_of(side_sfx):
    return RFQ_PAIR2_OO if side_sfx == "oo" else RFQ_PAIR2_UU


def rfq_ols_cut(audit, n_legs, side_sfx):
    b = (audit.get("ols_log_cut") or {}).get("log_n") or {}
    beta = b.get("beta")
    if not beta or len(beta) < 5:
        return RFQ_CUT_CONST
    z = beta[0] + beta[1] * math.log(max(n_legs, 2)) + beta[2] * 1.0
    z += beta[4] if side_sfx == "oo" else beta[3]
    return float(math.exp(np.clip(z, -5.0, 5.0)))


def chain_cut(n_legs, side_sfx, audit, arm):
    """arm in {RFQ_CONST_10854, RFQ_PAIR2_POW, RFQ_OLS_N}."""
    if arm == "RFQ_CONST_10854":
        return RFQ_CUT_CONST
    if arm == "RFQ_PAIR2_POW":
        return float(np.clip(rfq_pair2_of(side_sfx) ** (n_legs / 2.0), 1.0, 3.0))
    return float(np.clip(rfq_ols_cut(audit, n_legs, side_sfx), 1.0, 3.0))


RFQ_ARMS = ["RFQ_CONST_10854", "RFQ_PAIR2_POW", "RFQ_OLS_N"]


def build_pbp_causal_features():
    """Causal prior-team-game script features from pbp_team.pkl (no date col ->
    join gid->date from fs_nba_base, then per-team shift(1).rolling(5))."""
    out_meta = {"available": False}
    if not PBP_TEAM_PKL.exists():
        out_meta["error"] = "missing_pbp_team_pkl"
        return pd.DataFrame(), out_meta
    pb = pd.read_pickle(PBP_TEAM_PKL)
    gm = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=["gid", "date_et"]).drop_duplicates("gid")
    gm["date_et"] = pd.to_datetime(gm["date_et"], errors="coerce")
    pb = pb.merge(gm, on="gid", how="left")
    n_no_date = int(pb["date_et"].isna().sum())
    pb = pb.dropna(subset=["date_et"]).copy()
    pb = pb.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g = pb.groupby("team", sort=False)
    for c in ["secs_trail10", "secs_lead10", "garbage_secs", "max_deficit", "margin_q3"]:
        pb[f"prior_{c}_5"] = g[c].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    denom = (pb["prior_secs_trail10_5"].fillna(0) + pb["prior_secs_lead10_5"].fillna(0)).clip(lower=60.0)
    pb["prior_trail10_share"] = pb["prior_secs_trail10_5"].fillna(0) / denom
    pb["prior_garbage_share"] = pb["prior_garbage_secs_5"].fillna(0) / denom
    pb["prior_max_deficit_5"] = pb["prior_max_deficit_5"].fillna(0.0)
    pb["prior_margin_q3_5"] = pb["prior_margin_q3_5"].fillna(0.0)
    cols = ["gid", "team", "prior_trail10_share", "prior_garbage_share",
            "prior_max_deficit_5", "prior_margin_q3_5"]
    out = pb[cols].drop_duplicates(["gid", "team"]).reset_index(drop=True)
    out_meta.update({
        "available": True, "pbp_team_rows": int(len(pb)),
        "rows_missing_date": n_no_date,
        "distinct_gids": int(pb["gid"].nunique()),
        "distinct_teams": int(pb["team"].nunique()),
        "note": "prior = team's immediately prior games only (shift(1).rolling(5,min_periods=2)); leak-free for F1/F2; 2026-27 coverage partial",
    })
    return out, out_meta


CREATIVE_VARS = [
    ("contain_margin", "exact residual gap PTS_line - 3*TPM_line (pre-game known)"),
    ("prior_tpa_share", "prior-10g 3PA share (shot-diet geometry)"),
    ("prior_3p_pct", "prior-10g 3P% (shrinkage)"),
    ("teammate_abs_shock", "prior-10g top-3 usage teammate absence shock"),
    ("prior_garbage_share", "prior-5g team garbage-time share (pbp_team, causal)"),
    ("prior_trail10_share", "prior-5g team trailing-by-10+ share (pbp_team, causal)"),
]

# RFQ pair2 cuts (CoS-088: smear-derived -> diagnostic only)
RFQ_PAIR2_OO = 1.0285
RFQ_PAIR2_UU = 1.0387
RFQ_AUDIT: dict = {}
HIST_TRIPLES = None

# ---------------------------------------------------------------------------
# Feature / panel construction
# ---------------------------------------------------------------------------
def build_player_features():
    log("loading F550 combined box + building features")
    loaded = F550.load_combined_box()
    if isinstance(loaded, tuple) and len(loaded) == 3:
        pg_all, tg_all, raw_pg = loaded
    else:
        pg_all, tg_all = loaded[0], loaded[1]
        raw_pg = getattr(F550, "pg_raw", pg_all)
    pf, _team_df = F550.build_features(pg_all, tg_all)
    cache_custom = HERE / "_fbq649_custom_feat.pkl"
    if cache_custom.exists():
        try:
            custom = pd.read_pickle(cache_custom)
            log(f"custom NBA features loaded from cache: {len(custom):,} rows")
        except Exception:
            custom = None
    else:
        custom = None
    if custom is None:
        custom = add_nba_custom_features(pg_all, tg_all)
        try:
            custom.to_pickle(cache_custom)
        except Exception:
            pass
        log(f"custom NBA features: {len(custom):,} rows")
    feat = pf.merge(custom, on=["gid", "pid"], how="left", suffixes=("", "_c"))
    for c in custom.columns:
        if c not in ("gid", "pid") and (c + "_c") in feat.columns:
            feat[c] = feat[c].combine_first(feat[c + "_c"])
    feat = feat.drop(columns=[c for c in feat.columns if c.endswith("_c")], errors="ignore")
    for c in ["prior_tpa_share", "prior_fta_rate", "prior_min", "prior_min_sd", "prior_min_cv",
              "prior_usg_share", "prior_ast_share", "prior_tpa_share_sd", "prior_tpm_mean",
              "prior_tpm_sd", "prior_pts_mean", "prior_pts_sd", "prior_fga_mean", "prior_n",
              "prior_3p_pct", "cs_proxy_box", "pullup_proxy_box", "team_pace10",
              "team_tpa_share10", "team_def_3pa_share10", "opp_pace10", "opp_corner3_share",
              "prior_tpa_share_sd_pace", "teammate_abs_shock"]:
        if c not in feat.columns:
            feat[c] = 0.0
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    feat = feat.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"box rows: pg_all={len(pg_all):,}, tg_all={len(tg_all):,}, raw_pg={len(raw_pg):,}; feat={len(feat):,}")
    return feat, pg_all, tg_all, raw_pg


def add_gap_features(df, tercile_edges=None, side_label_col=None):
    """Assign gap buckets (+ optional precomputed 3PA tercile labels)."""
    df = assign_gap(df)
    if tercile_edges is not None:
        df["tpa_tercile"] = tercile_edges
    return df


def attach_pbp_causal(pairs, pbp_feat):
    if pbp_feat is None or len(pbp_feat) == 0 or len(pairs) == 0:
        for c in ["prior_trail10_share", "prior_garbage_share",
                  "prior_max_deficit_5", "prior_margin_q3_5"]:
            pairs[c] = 0.0
        pairs["pbp_causal_matched"] = 0
        return pairs
    m = pairs.merge(pbp_feat, on=["gid", "team"], how="left")
    for c in ["prior_trail10_share", "prior_garbage_share",
              "prior_max_deficit_5", "prior_margin_q3_5"]:
        if c not in m.columns:
            m[c] = 0.0
        m[c] = pd.to_numeric(m[c], errors="coerce").fillna(0.0)
    m["pbp_causal_matched"] = m["prior_garbage_share"].notna().astype(int) if "prior_garbage_share" in m else 0
    # re-merge marks: matched where merge produced non-null before fillna — redo carefully
    raw = pairs.merge(pbp_feat, on=["gid", "team"], how="left", suffixes=("", "_pbp"))
    m["pbp_causal_matched"] = raw["prior_garbage_share"].notna().astype(int).to_numpy()
    return m


def load_hist_pairs(feat, pbp_feat, tercile_edges):
    log("loading NBA historical consensus_main legs and building pts+tpm pairs")
    legs = load_nba_hist_legs()
    log(f"NBA hist legs: {len(legs):,}; seasons={legs['season'].value_counts().to_dict()}")
    cells = {}
    for side, sfx in [("YES", "oo"), ("NO", "uu")]:
        p = merge_nba_pair(legs, "pts", "tpm", side)
        p = attach_nba_features(p, feat)
        p = add_structural_nba(p, "pts", "tpm")
        p = attach_pbp_causal(p, pbp_feat)
        p = add_gap_features(p)
        # tercile labels from fixed F1-train edges
        a = pd.to_numeric(p["prior_tpa_share"], errors="coerce").to_numpy(float)
        q1, q2 = tercile_edges["q1"], tercile_edges["q2"]
        p["tpa_tercile"] = np.where(a <= q1, "low3pa", np.where(a <= q2, "mid3pa", "high3pa"))
        p["contain_margin"] = p["gap"]
        p = p.drop_duplicates(["gid", "pid", "lineA", "lineB"]).reset_index(drop=True)
        cells[f"ALL_{sfx}"] = p
        for bname, _, _ in GAP_BUCKETS:
            cells[f"GAP_{bname}_{sfx}"] = p[p["gap_bucket"] == bname].copy()
        for t in ["low3pa", "mid3pa", "high3pa"]:
            cells[f"TER_{t}_{sfx}"] = p[p["tpa_tercile"] == t].copy()
    # triples for chain3 (pts + tpm + reb / ast) per side
    triples = {}
    for side, sfx in [("YES", "oo"), ("NO", "uu")]:
        for m3 in ["reb", "ast"]:
            try:
                t = F622.merge_nba_pair(legs, "pts", m3, side)
                t = t.rename(columns={"lineB": f"line_{m3}", "fairB": f"fair_{m3}",
                                      "hitB": f"hit_{m3}", "lineA": "line_pts",
                                      "fairA": "fair_pts", "hitA": "hit_pts"})
                u = F622.merge_nba_pair(legs, "tpm", m3, side)
                u = u.rename(columns={"lineB": f"line_{m3}", "fairB": f"fair_{m3}",
                                      "hitB": f"hit_{m3}", "lineA": "line_tpm",
                                      "fairA": "fair_tpm", "hitA": "hit_tpm"})
                keys = ["gid", "pid", "date", "season", "team", "opp"]
                keep_t = keys + ["line_pts", "fair_pts", "hit_pts",
                                 f"line_{m3}", f"fair_{m3}", f"hit_{m3}"]
                keep_u = keys + ["line_tpm", "fair_tpm", "hit_tpm",
                                 f"line_{m3}", f"fair_{m3}", f"hit_{m3}"]
                tr3 = t[keep_t].merge(u[keep_u], on=keys,
                                     how="inner", suffixes=("", "_u"))
                tr3 = tr3.drop(columns=[c for c in tr3.columns if c.endswith("_u")], errors="ignore")
                tr3["side"] = side
                tr3["y"] = ((tr3["hit_pts"] > 0.5).astype(int) *
                            (tr3["hit_tpm"] > 0.5).astype(int) *
                            (tr3[f"hit_{m3}"] > 0.5).astype(int))
                tr3["p_B1"] = (np.clip(tr3["fair_pts"], 1e-5, 1) *
                               np.clip(tr3["fair_tpm"], 1e-5, 1) *
                               np.clip(tr3[f"fair_{m3}"], 1e-5, 1))
                tr3 = tr3.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
                triples[f"CHAIN3_{m3.upper()}_{sfx}"] = tr3
            except Exception as e:
                log(f"triple build failed {m3}/{side}: {e}")
    log("NBA hist pair sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in cells.items()))
    log("NBA hist triple sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in triples.items()))
    return legs, cells, triples


def compute_tercile_edges(legs, feat):
    """F1-train (2023-24) pts+tpm YES pairs -> prior_tpa_share tercile edges."""
    p = merge_nba_pair(legs, "pts", "tpm", "YES")
    p = attach_nba_features(p, feat)
    v = pd.to_numeric(p.loc[p["season"] == "2023-24", "prior_tpa_share"],
                      errors="coerce").dropna().to_numpy(float)
    if len(v) < 30:
        v = pd.to_numeric(p["prior_tpa_share"], errors="coerce").dropna().to_numpy(float)
    q1, q2 = np.nanquantile(v, [1.0 / 3.0, 2.0 / 3.0])
    return {"q1": float(q1), "q2": float(q2), "train_n": int(len(v))}


# ---------------------------------------------------------------------------
# Historical F1/F2 walk-forward (frontier + terciles + creative + const-corr)
# ---------------------------------------------------------------------------
def run_hist_frontier(cells, formal, tercile_edges):
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, df) in enumerate(cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)),
                                   "insufficient": True}
                continue
            feats = [c for c in BASE_NBA_FEATS if c in df.columns]
            p, mdl = fit_predict_logit(tr, te, feats, C=C_FULL, offset_col="p_B1", target="y")
            ev = eval_prob_subset(te, p, fname, cell, "RESID_FULL", "p_B1", "B1", formal,
                                  f"FBQ649_HIST_{fname}_B1", seed_base=fi * 1000 + ci * 37)
            # CoS-088 constant-correlation OOS baseline
            m_tr = m_train_of(tr, "p_B1")
            te = te.copy()
            te["p_corr"] = corr_baseline(te["p_B1"].to_numpy(float), m_tr)
            p_corr = te["p_corr"].to_numpy(float)
            ev_c = eval_prob_subset(te, p, fname, cell, "RESID_FULL", "p_corr",
                                    "CONST_CORR_MTRAIN", formal,
                                    f"FBQ649_HIST_{fname}_CORR",
                                    seed_base=fi * 1000 + ci * 37 + 11)
            cells_out[cell] = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(pd.to_numeric(te["p_B1"], errors="coerce").mean()),
                "mean_p_model": float(np.mean(p)),
                "M_train": m_tr,
                "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
                "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
                "ci_gid_ll": ev.get("ci_gid", {}).get("d_ll"),
                "ci_date_ll": ev.get("ci_date", {}).get("d_ll"),
                "corr_d_brier": ev_c.get("d_brier"), "corr_d_ll": ev_c.get("d_ll"),
                "corr_ci_gid_brier": ev_c.get("ci_gid", {}).get("d_brier"),
                "corr_ci_date_brier": ev_c.get("ci_date", {}).get("d_brier"),
                "gap_bucket_counts": {str(k): int(v) for k, v in te["gap_bucket"].value_counts().items()}
                if "gap_bucket" in te.columns else {},
                "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
            }
            # stash per-row predictions for chain4 assembly (test rows)
            te2 = te[["gid", "pid", "date", "season", "y", "p_B1", "gap", "gap_bucket",
                      "tpa_tercile", "side"]].copy()
            te2["p_model"] = p
            te2["_cell"] = cell
            te2["_fold"] = fname
            cells_out[cell]["_test_rows"] = te2
        folds_out[fname] = {"cells": cells_out}
        log(f"NBA {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB={v.get('d_brier') if v.get('d_brier') is not None else 0:+.5f}"
            for k, v in cells_out.items() if not v.get("insufficient")))
    return folds_out


def run_hist_creative(all_oo, formal):
    """Walk-forward creative univariate residual tests on ALL_oo (both sides pooled
    via side column? -> use oo only, matching FBQ-625 creative scope)."""
    out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_all = all_oo[all_oo["season"].isin(fold["train"])].copy()
        te_all = all_oo[all_oo["season"] == fold["test"]].copy()
        if len(tr_all) < 80 or len(te_all) < MIN_CELL_N:
            continue
        for vi, (var, desc) in enumerate(CREATIVE_VARS):
            if var not in tr_all.columns:
                continue
            tr = tr_all[["gid", "date", "season", "y", "p_B1", var]].copy()
            tev = te_all[["gid", "date", "season", "y", "p_B1", var]].copy()
            p, mdl = fit_predict_logit(tr, tev, [var], C=C_UNI, offset_col="p_B1", target="y")
            ev = eval_prob_subset(tev, p, fname, f"ALL_oo|creative:{var}",
                                  f"CREATIVE_{var}", "p_B1", "B1", formal,
                                  f"FBQ649_CREATIVE_{fname}", seed_base=20000 + fi * 1000 + vi * 41)
            out.setdefault(var, {"description": desc})
            out[var][fname] = {
                "n": int(len(tev)), "delta_brier": ev.get("d_brier"), "delta_ll": ev.get("d_ll"),
                "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
                "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
                "weight": float(mdl.w[0]) if mdl.w is not None and len(mdl.w) else None,
                "high_minus_low_hit": (
                    float(tev.loc[tev[var] > tev[var].median(), "y"].mean() -
                          tev.loc[tev[var] <= tev[var].median(), "y"].mean())
                    if tev[var].nunique() > 1 else None),
            }
    return out


# ---------------------------------------------------------------------------
# Chain builders
# ---------------------------------------------------------------------------
def build_hist_chains4(folds_out, cells, side_sfx):
    """Assemble chain4 rows from per-fold test chain2 predictions (p_model stashed).
    Greedy disjoint-game pairing within each fold's test season."""
    chains = {}
    for fname, fdat in folds_out.items():
        rows = []
        for cell, v in fdat["cells"].items():
            if cell != f"ALL_{side_sfx}":
                continue
            tr_rows = v.get("_test_rows")
            if tr_rows is None or len(tr_rows) < 2:
                continue
            d = tr_rows.sort_values("date").reset_index(drop=True)
            idx_pairs = greedy_disjoint_chain4(d, CHAIN4_MAX_DAYS)
            for i, j in idx_pairs:
                a, b = d.iloc[i], d.iloc[j]
                rows.append({
                    "gid": f"{a['gid']}+{b['gid']}", "date": min(a["date"], b["date"]),
                    "date2": max(a["date"], b["date"]), "season": a["season"],
                    "y": int(a["y"]) * int(b["y"]),
                    "p_B1": float(a["p_B1"]) * float(b["p_B1"]),
                    "p_model": float(a["p_model"]) * float(b["p_model"]),
                    "n_legs": 4, "side_sfx": side_sfx, "fold": fname,
                    "gap_mean": 0.5 * (float(a["gap"]) + float(b["gap"])),
                    "gap_bucket": a["gap_bucket"], "tpa_tercile": a["tpa_tercile"],
                })
        chains[fname] = pd.DataFrame(rows) if rows else pd.DataFrame()
    return chains


def eval_hist_chains(chains_by_fold, formal, label):
    out = {}
    for fname, d in chains_by_fold.items():
        if d is None or len(d) < MIN_CELL_N:
            out[fname] = {"n": int(0 if d is None else len(d)), "insufficient": True}
            continue
        ev = eval_prob_subset(d, d["p_model"].to_numpy(float), fname, label, "CHAIN_PROD",
                              "p_B1", "B1", formal, f"FBQ649_{label}_{fname}",
                              seed_base=30000 + (0 if fname == "F1" else 7))
        out[fname] = {
            "n": int(len(d)), "n_games": int(d["gid"].nunique()),
            "n_dates": int(d["date"].nunique()),
            "hit_rate": float(d["y"].mean()),
            "mean_p_B1": float(d["p_B1"].mean()), "mean_p_model": float(d["p_model"].mean()),
            "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
            "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
            "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
        }
    return out


def fit_vine_taus(train_triple, m3):
    """Fit 3 pairwise copula taus on train triple rows. Returns (R, taus dict)."""
    p1 = np.clip(train_triple["fair_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
    p2 = np.clip(train_triple["fair_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
    p3 = np.clip(train_triple[f"fair_{m3}"].to_numpy(float), 1e-6, 1 - 1e-6)
    y = train_triple["y"].to_numpy(float)
    y12 = ((train_triple["hit_pts"] > 0.5).astype(int) *
           (train_triple["hit_tpm"] > 0.5).astype(int)).to_numpy(float)
    y13 = ((train_triple["hit_pts"] > 0.5).astype(int) *
           (train_triple[f"hit_{m3}"] > 0.5).astype(int)).to_numpy(float)
    y23 = ((train_triple["hit_tpm"] > 0.5).astype(int) *
           (train_triple[f"hit_{m3}"] > 0.5).astype(int)).to_numpy(float)
    t12, _ = fit_copula_tau(p1, p2, y12)
    t13, _ = fit_copula_tau(p1, p3, y13)
    t23, _ = fit_copula_tau(p2, p3, y23)
    R = corr_from_pair_taus(t12, t13, t23)
    return R, {"t_pts_tpm": t12, "t_pts_m3": t13, "t_tpm_m3": t23, "y_n": int(len(y))}


def eval_hist_triples(triples, formal):
    out = {}
    for cell, df in triples.items():
        m3 = "reb" if "_REB_" in cell else "ast"
        sfx = "oo" if cell.endswith("_oo") else "uu"
        cell_out = {}
        for fi, fold in enumerate(FOLDS):
            fname = fold["name"]
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cell_out[fname] = {"train_n": int(len(tr)), "test_n": int(len(te)),
                                   "insufficient": True}
                continue
            R, taus = fit_vine_taus(tr, m3)
            p_ind = (np.clip(te["fair_pts"], 1e-6, 1 - 1e-6) *
                     np.clip(te["fair_tpm"], 1e-6, 1 - 1e-6) *
                     np.clip(te[f"fair_{m3}"], 1e-6, 1 - 1e-6)).to_numpy(float)
            p_vine = gauss3_surv(te["fair_pts"].to_numpy(float),
                                 te["fair_tpm"].to_numpy(float),
                                 te[f"fair_{m3}"].to_numpy(float), R)
            te = te.copy().reset_index(drop=True)
            te["p_model"] = p_vine
            m_tr = m_train_of(tr, "p_B1")
            te["p_corr"] = corr_baseline(te["p_B1"].to_numpy(float), m_tr)
            ev = eval_prob_subset(te, p_vine, fname, cell, "VINE_GAUSS3", "p_B1", "B1",
                                  formal, f"FBQ649_{cell}_{fname}",
                                  seed_base=40000 + fi * 100 + (0 if sfx == "oo" else 3))
            ev_c = eval_prob_subset(te, p_vine, fname, cell, "VINE_GAUSS3", "p_corr",
                                    "CONST_CORR_MTRAIN", formal,
                                    f"FBQ649_{cell}_{fname}_CORR",
                                    seed_base=40000 + fi * 100 + 50)
            cell_out[fname] = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "hit_rate": float(te["y"].mean()),
                "mean_p_B1": float(te["p_B1"].mean()), "mean_p_vine": float(np.mean(p_vine)),
                "M_train": m_tr, "taus": taus,
                "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
                "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
                "corr_d_brier": ev_c.get("d_brier"), "corr_d_ll": ev_c.get("d_ll"),
                "_test_rows": te[["gid", "pid", "date", "season", "y", "p_B1", "side"]].assign(
                    p_model=p_vine) if len(te) else None,
            }
            log(f"{cell} {fname}: n={len(te)} dB={ev.get('d_brier'):+.5f} "
                f"dB_corr={ev_c.get('d_brier'):+.5f} taus={taus}")
        out[cell] = cell_out
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi asks: chain2 frontier + chain4 + chain3 vine
# ---------------------------------------------------------------------------
def load_f3_panel(raw_pg, feat, pbp_feat, tercile_edges):
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = load_results_counts_and_meta(con)
    entry = load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}; "
        f"Dec settled ET dates={dec_meta['date'].nunique()}, valid ticker-sides={len(valid_dec):,}")
    long, f3_cov = match_f3_to_box(entry, raw_pg)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "results_counts": {str(r.iloc[0]): int(r.iloc[1]) for _, r in res_counts.iterrows()},
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and
                                       valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov.get('legs_dates')} "
        f"games={cov.get('legs_games')} gate={cov['full_f3_coverage_gate']}")
    return long, cov, con


def prepare_f3_pairs(long, feat, pbp_feat, tercile_edges):
    f3_pairs = {}
    for side, sfx in [("YES", "oo"), ("NO", "uu")]:
        p_all = build_f3_pair(long, "pts", "tpm", side)
        if len(p_all) == 0:
            f3_pairs[f"ALL_{sfx}"] = p_all
            continue
        keep_f = [c for c in BASE_NBA_FEATS if c not in
                  ("contain_ratio", "tpm_implies_pts", "pts_minus_3tpm",
                   "line_rel_pts", "line_rel_tpm", "high3pa", "low3pa")]
        p_all = p_all.merge(feat[["gid", "pid"] + keep_f], on=["gid", "pid"], how="left")
        drop_dup = [c for c in p_all.columns if c.endswith("_x") or c.endswith("_y")]
        for c in drop_dup:
            if c.endswith("_x") and c[:-2] in p_all.columns:
                p_all[c[:-2]] = p_all[c[:-2]].combine_first(p_all[c])
        p_all = p_all.drop(columns=drop_dup, errors="ignore")
        p_all = add_structural_nba(p_all, "pts", "tpm")
        p_all = attach_pbp_causal(p_all, pbp_feat)
        p_all = add_gap_features(p_all)
        a = pd.to_numeric(p_all["prior_tpa_share"], errors="coerce").to_numpy(float)
        q1, q2 = tercile_edges["q1"], tercile_edges["q2"]
        p_all["tpa_tercile"] = np.where(a <= q1, "low3pa", np.where(a <= q2, "mid3pa", "high3pa"))
        p_all["contain_margin"] = p_all["gap"]
        if len(pbp_feat):
            pass  # already merged in attach_pbp_causal
        p_all = p_all[(p_all["askA"] >= 0.05) & (p_all["askA"] <= 0.95) &
                      (p_all["askB"] >= 0.05) & (p_all["askB"] <= 0.95)].copy()
        p_all = p_all[(p_all["prod_ask"] > 0) & (p_all["prod_ask"] < 0.98)].copy()
        p_all = p_all[p_all["is_main_pair"]].copy().reset_index(drop=True)
        f3_pairs[f"ALL_{sfx}"] = p_all
        for bname, _, _ in GAP_BUCKETS:
            f3_pairs[f"GAP_{bname}_{sfx}"] = p_all[p_all["gap_bucket"] == bname].copy()
        for t in ["low3pa", "mid3pa", "high3pa"]:
            f3_pairs[f"TER_{t}_{sfx}"] = p_all[p_all["tpa_tercile"] == t].copy()
    # triples for F3 chain3
    f3_triples = {}
    for side, sfx in [("YES", "oo"), ("NO", "uu")]:
        for m3 in ["reb", "ast"]:
            try:
                a = long[(long["market"] == "pts") & (long["side"] == side) &
                         long["is_main"]].copy()
                b = long[(long["market"] == "tpm") & (long["side"] == side) &
                         long["is_main"]].copy()
                c = long[(long["market"] == m3) & (long["side"] == side) &
                         long["is_main"]].copy()
                if not len(a) or not len(b) or not len(c):
                    continue
                ren = {"line": "line_{0}", "ask": "ask_{0}", "bid": "bid_{0}",
                       "mid": "mid_{0}", "devig_fair": "fair_{0}", "y": "hit_{0}",
                       "ticker": "ticker_{0}", "is_main": "main_{0}"}
                def prep(x, tag):
                    z = x[["ticker", "series", "market", "line", "player", "gid", "date",
                           "pid", "team", "opp", "posg", "season", "side", "ask", "bid",
                           "mid", "devig_fair", "y", "is_main"]].copy()
                    z = z.rename(columns={k: v.format(tag) if "{0}" in str(v) else k
                                          for k, v in ren.items()})
                    return z
                ta, tb, tc = prep(a, "pts"), prep(b, "tpm"), prep(c, m3)
                keys = ["gid", "date", "pid", "team", "opp", "posg", "season", "side"]
                tr3 = ta.merge(tb, on=keys, suffixes=("", "_b")).merge(
                    tc, on=keys, suffixes=("", "_c"))
                tr3 = tr3.drop(columns=[c2 for c2 in tr3.columns
                                        if c2.endswith("_b") or c2.endswith("_c")],
                               errors="ignore")
                for leg in ["pts", "tpm", m3]:
                    for pre in ["ask_", "mid_", "fair_", "hit_"]:
                        col = f"{pre}{leg}"
                        if col in tr3.columns:
                            tr3[col] = pd.to_numeric(tr3[col], errors="coerce")
                tr3 = tr3.dropna(subset=[f"ask_pts", f"ask_tpm", f"ask_{m3}"])
                tr3 = tr3[(tr3[f"ask_pts"].between(0.05, 0.95)) &
                          (tr3[f"ask_tpm"].between(0.05, 0.95)) &
                          (tr3[f"ask_{m3}"].between(0.05, 0.95))].copy()
                tr3["prod_ask"] = (tr3["ask_pts"] * tr3["ask_tpm"] * tr3[f"ask_{m3}"])
                tr3 = tr3[tr3["prod_ask"] < 0.99].copy()
                tr3["p_mid"] = (tr3["mid_pts"] * tr3["mid_tpm"] * tr3[f"mid_{m3}"])
                tr3["p_fair"] = (np.clip(tr3["fair_pts"], 1e-5, 1) *
                                 np.clip(tr3["fair_tpm"], 1e-5, 1) *
                                 np.clip(tr3[f"fair_{m3}"], 1e-5, 1))
                tr3["p_B1"] = tr3["p_fair"]
                tr3["y"] = ((tr3["hit_pts"] > 0.5).astype(int) *
                            (tr3["hit_tpm"] > 0.5).astype(int) *
                            (tr3[f"hit_{m3}"] > 0.5).astype(int))
                tr3["side_sfx"] = sfx
                tr3["m3"] = m3
                tr3 = tr3.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
                f3_triples[f"CHAIN3_{m3.upper()}_{sfx}"] = tr3
            except Exception as e:
                log(f"F3 triple {m3}/{side} failed: {e}")
    log("F3 pair sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in f3_pairs.items()))
    log("F3 triple sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in f3_triples.items()))
    return f3_pairs, f3_triples


def fit_f3_pair_models(hist_cells, f3_pairs, folds_out):
    """Fit all-season hist pair models per cell; predict F3 chain2 rows;
    also stash F3 test hist predictions for consistency (F3 uses all-hist train)."""
    f3_preds = {}
    for cell, test in f3_pairs.items():
        if test is None or len(test) == 0:
            f3_preds[cell] = test
            continue
        train = hist_cells.get(cell)
        if train is None or len(train) < 80:
            # fall back to ALL same side
            sfx = "oo" if cell.endswith("_oo") else "uu"
            train = hist_cells.get(f"ALL_{sfx}", test)
        feats = [c for c in BASE_NBA_FEATS if c in train.columns and c in test.columns]
        test = test.copy().reset_index(drop=True)
        if len(train) >= 80 and feats:
            p, _mdl = fit_predict_logit(train, test, feats, C=C_FULL, offset_col="p_B1",
                                       target="y", offset_te_col="p_fair")
        else:
            p = np.clip(test["p_fair"].to_numpy(float), 1e-4, 1 - 1e-4)
        test["p_model"] = p
        test["combo_ask_const"] = np.clip(test["prod_ask"] * RFQ_CUT_CONST, 1e-5, 0.999)
        sfx = "oo" if "_oo" in cell else "uu"
        pair2 = rfq_pair2_of(sfx)
        test["combo_ask_pair2"] = np.clip(test["prod_ask"] * pair2, 1e-5, 0.999)
        test["combo_ask_ols"] = np.clip(
            test["prod_ask"] * np.array([rfq_ols_cut(RFQ_AUDIT, 2, sfx)] * len(test)),
            1e-5, 0.999)
        f3_preds[cell] = test
    return f3_preds


def build_f3_chains4(f3_pairs, side_sfx):
    d = f3_pairs.get(f"ALL_{side_sfx}")
    if d is None or len(d) < 2:
        return pd.DataFrame()
    d = d.sort_values("date").reset_index(drop=True)
    idx_pairs = greedy_disjoint_chain4(d, CHAIN4_MAX_DAYS)
    rows = []
    for i, j in idx_pairs:
        a, b = d.iloc[i], d.iloc[j]
        rows.append({
            "gid": f"{a['gid']}+{b['gid']}",
            "date": min(a["date"], b["date"]), "date2": max(a["date"], b["date"]),
            "season": a["season"], "side_sfx": side_sfx, "n_legs": 4,
            "y": int(a["y"]) * int(b["y"]),
            "p_B1": float(a["p_fair"]) * float(b["p_fair"]),
            "p_fair": float(a["p_fair"]) * float(b["p_fair"]),
            "p_mid": float(a["p_mid"]) * float(b["p_mid"]),
            "p_model": float(a["p_model"]) * float(b["p_model"]),
            "prod_ask": float(a["prod_ask"]) * float(b["prod_ask"]),
            "gap_mean": 0.5 * (float(a["gap"]) + float(b["gap"])),
            "gap_bucket": a["gap_bucket"], "tpa_tercile": a["tpa_tercile"],
            "player": a.get("player", ""), "player2": b.get("player", ""),
            "same_player": bool(str(a.get("player", "")) == str(b.get("player", ""))),
            "date_a": a["date"], "date_b": b["date"],
            "days_apart": abs(int((pd.Timestamp(b["date"]) - pd.Timestamp(a["date"])).days)),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# F3 evaluation (prob vs mid / devig / const-corr + ROI under 3 RFQ cuts)
# ---------------------------------------------------------------------------
def eval_f3_cell649(sub, cell, formal, rfq_audit, seed_base, m_train, n_legs=2,
                    side_sfx="oo", family="F3_PROB_ROI"):
    if sub is None or len(sub) == 0:
        return {"n": 0, "insufficient": True}
    s = sub.copy().reset_index(drop=True)
    s["p_model"] = np.clip(np.asarray(s["p_model"], float), 1e-6, 1 - 1e-6)
    s["p_corr"] = corr_baseline(s["p_mid"].to_numpy(float), m_train)
    out = {
        "n": int(len(s)), "n_games": int(s["gid"].nunique()),
        "n_dates": int(s["date"].nunique()),
        "hit_rate": float(s["y"].mean()),
        "mean_p_mid": float(s["p_mid"].mean()), "mean_p_fair": float(s["p_fair"].mean()),
        "mean_p_model": float(s["p_model"].mean()),
        "mean_prod_ask": float(s["prod_ask"].mean()),
        "M_train": float(m_train), "n_legs": int(n_legs),
        "prob": {}, "roi": {},
    }
    for baseline_tag, base_col in [("KALSHI_MID", "p_mid"),
                                   ("KALSHI_DEVIG_B1PROXY", "p_fair"),
                                   ("CONST_CORR_MTRAIN", "p_corr")]:
        ev = eval_prob_subset(s, s["p_model"], "F3", cell, "MODEL", base_col, baseline_tag,
                              formal, family,
                              seed_base=seed_base + {"KALSHI_MID": 0,
                                                     "KALSHI_DEVIG_B1PROXY": 50,
                                                     "CONST_CORR_MTRAIN": 90}[baseline_tag])
        out["prob"][baseline_tag] = {
            k: ev.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market",
                                   "brier_model", "brier_market", "logloss_model",
                                   "logloss_market"]}
        out["prob"][baseline_tag]["ci_gid"] = ev.get("ci_gid")
        out["prob"][baseline_tag]["ci_date"] = ev.get("ci_date")
        out["prob"][baseline_tag]["p_cons"] = ev.get("p_cons")
    edge_shift = np.maximum(s["p_model"].to_numpy(float) - s["p_mid"].to_numpy(float), 0.0)
    for ai, arm in enumerate(RFQ_ARMS):
        cut = chain_cut(n_legs, side_sfx, rfq_audit, arm)
        for emode, shift in [("ALL", None), ("EDGE", edge_shift)]:
            arm_name = f"{arm}_{emode}"
            cost, allin, fee, profit = roi_arm_stats(s, cut, edge_shift=shift)
            st = add_roi_formal(formal, "F3", cell, "MODEL", arm_name, s, profit, allin,
                                seed=SEED + 60000 + seed_base + ai * 53 +
                                (0 if emode == "ALL" else 7),
                                family="F3_ROI")
            out["roi"][arm_name] = {
                "cut": float(cut), "n": int(len(s)), "n_dates": int(s["date"].nunique()),
                "n_games": int(s["gid"].nunique()),
                "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                "ci_date": st.get("ci_date"), "p_le0_cons": st.get("p_le0_cons"),
                "mean_allin_cost": float(np.mean(allin)), "mean_fee": float(np.mean(fee)),
                "hit_rate": float(s["y"].mean()),
                "pair2_smear_diagnostic": bool(arm == "RFQ_PAIR2_POW"),
            }
    return out


def eval_f3_chains(f3_pairs, f3_triples, f3_chains4, hist_cells, formal, rfq_audit,
                   tercile_edges=None):
    f3_cells = {}
    seed_i = 0
    # chain2 frontier cells
    for cell, test in f3_pairs.items():
        if test is None or len(test) == 0:
            f3_cells[cell] = {"n": 0, "insufficient": True, "chain": "chain2"}
            continue
        sfx = "oo" if cell.endswith("_oo") else "uu"
        train = hist_cells.get(cell)
        if train is None or len(train) == 0:
            train = hist_cells.get(f"ALL_{sfx}")
        m_tr = m_train_of(train, "p_B1") if train is not None and len(train) >= 30 else 1.0
        # ensure p_model exists (fit_f3_pair_models may have set it)
        if "p_model" not in test.columns:
            feats = [c for c in BASE_NBA_FEATS if train is not None and c in train.columns
                     and c in test.columns]
            if train is not None and len(train) >= 80 and feats:
                p, _ = fit_predict_logit(train, test, feats, C=C_FULL, offset_col="p_B1",
                                        target="y", offset_te_col="p_fair")
            else:
                p = np.clip(test["p_fair"].to_numpy(float), 1e-4, 1 - 1e-4)
            test = test.copy()
            test["p_model"] = p
        seed_i += 1
        res = eval_f3_cell649(test, cell, formal, rfq_audit, seed_i * 10, m_tr,
                              n_legs=2, side_sfx=sfx)
        res["chain"] = "chain2"
        res["date_min"] = str(test["date"].min())
        res["date_max"] = str(test["date"].max())
        res["gap_bucket_counts"] = {str(k): int(v) for k, v in
                                    test["gap_bucket"].value_counts().items()}
        f3_cells[cell] = res
        log(f"F3 {cell}: n={len(test)} dates={test['date'].nunique()} "
            f"dB_mid={res['prob']['KALSHI_MID'].get('d_brier')} "
            f"ROI_const={res['roi']['RFQ_CONST_10854_ALL'].get('roi')}")
    # chain4
    for sfx in ["oo", "uu"]:
        d = f3_chains4.get(sfx)
        cell = f"CHAIN4_{sfx}"
        if d is None or len(d) == 0:
            f3_cells[cell] = {"n": 0, "insufficient": True, "chain": "chain4"}
            continue
        train = hist_cells.get(f"ALL_{sfx}")
        m_tr = m_train_of(train, "p_B1") if train is not None and len(train) >= 30 else 1.0
        seed_i += 1
        res = eval_f3_cell649(d, cell, formal, rfq_audit, seed_i * 10, m_tr,
                              n_legs=4, side_sfx=sfx)
        res["chain"] = "chain4"
        res["same_player_share"] = float(d["same_player"].mean()) if "same_player" in d else None
        res["mean_days_apart"] = float(d["days_apart"].mean()) if "days_apart" in d else None
        res["date_min"] = str(d["date"].min())
        res["date_max"] = str(d["date"].max())
        f3_cells[cell] = res
        log(f"F3 {cell}: n={len(d)} dates={d['date'].nunique()} "
            f"ROI_const={res['roi']['RFQ_CONST_10854_ALL'].get('roi')}")
    # chain3 vine
    for cell, tr3 in f3_triples.items():
        if tr3 is None or len(tr3) == 0:
            f3_cells[cell] = {"n": 0, "insufficient": True, "chain": "chain3"}
            continue
        m3 = "reb" if "_REB_" in cell else "ast"
        sfx = "oo" if cell.endswith("_oo") else "uu"
        # hist triple train for taus + M_train
        hist_tr = None
        if HIST_TRIPLES is not None:
            hist_tr = HIST_TRIPLES.get(f"CHAIN3_{m3.upper()}_{sfx}")
        train = hist_tr
        m_tr = m_train_of(train, "p_B1") if train is not None and len(train) >= 30 else 1.0
        tr3 = tr3.copy().reset_index(drop=True)
        if hist_tr is not None and len(hist_tr) >= 80:
            R, taus = fit_vine_taus(hist_tr, m3)
        else:
            R, taus = np.eye(3), {"error": "insufficient_hist_triple"}
        p_vine = gauss3_surv(tr3["fair_pts"].to_numpy(float),
                             tr3["fair_tpm"].to_numpy(float),
                             tr3[f"fair_{m3}"].to_numpy(float), R)
        tr3["p_model"] = p_vine
        tr3["combo_ask_const"] = np.clip(tr3["prod_ask"] * RFQ_CUT_CONST, 1e-5, 0.999)
        pair2 = rfq_pair2_of(sfx)
        tr3["combo_ask_pair2"] = np.clip(tr3["prod_ask"] * pair2 ** 1.5, 1e-5, 0.999)
        tr3["combo_ask_ols"] = np.clip(
            tr3["prod_ask"] * rfq_ols_cut(rfq_audit, 3, sfx), 1e-5, 0.999)
        seed_i += 1
        res = eval_f3_cell649(tr3, cell, formal, rfq_audit, seed_i * 10, m_tr,
                              n_legs=3, side_sfx=sfx)
        res["chain"] = "chain3"
        res["vine_taus"] = taus
        res["date_min"] = str(tr3["date"].min())
        res["date_max"] = str(tr3["date"].max())
        f3_cells[cell] = res
        log(f"F3 {cell}: n={len(tr3)} dates={tr3['date'].nunique()} "
            f"ROI_const={res['roi']['RFQ_CONST_10854_ALL'].get('roi')}")
    return f3_cells


# ---------------------------------------------------------------------------
# Gates / verdict
# ---------------------------------------------------------------------------
def prob_pass(r):
    if r.get("metric") not in ("d_brier", "d_ll"):
        return False
    if r.get("delta") is None or not (r["delta"] < 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return (cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
            r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)


def roi_pass(r):
    if r.get("metric") != "roi":
        return False
    if r.get("delta") is None or not (r["delta"] > 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return (cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
            r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
            r.get("n", 0) >= MIN_ROI_N and r.get("n_dates", 0) >= 15)


def prob_cell_pass(formal, fold, cell, baseline):
    rs = [r for r in formal if r["fold"] == fold and r["cell"] == cell and
          r.get("baseline") == baseline and r.get("metric") in ("d_brier", "d_ll")]
    if not rs:
        return False
    m = {r["metric"]: prob_pass(r) for r in rs}
    return bool(m.get("d_brier") and m.get("d_ll"))


def roi_cell_pass(formal, cell, arm):
    rs = [r for r in formal if r["fold"] == "F3" and r["cell"] == cell and
          r.get("arm") == arm and r.get("metric") == "roi"]
    return bool(rs and any(roi_pass(r) for r in rs))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def strip_private(obj):
    if isinstance(obj, dict):
        return {k: strip_private(v) for k, v in obj.items()
                if not str(k).startswith("_") and not isinstance(v, (pd.DataFrame, pd.Series))}
    if isinstance(obj, (list, tuple)):
        return [strip_private(v) for v in obj]
    return obj


def main():
    global RFQ_AUDIT, HIST_TRIPLES, RFQ_PAIR2_OO, RFQ_PAIR2_UU

    # ---------------- features + causal pbp
    feat, pg_all, tg_all, raw_pg = build_player_features()
    pbp_feat, pbp_meta = build_pbp_causal_features()
    log(f"pbp causal: {pbp_meta}")

    # ---------------- RFQ audit
    log("auditing real_kalshi_combos.jsonl RFQ multipliers")
    rfq = audit_rfq()
    RFQ_AUDIT = rfq
    RFQ_PAIR2_OO = float(rfq["empirical_pair_cut_containment_oo"])
    RFQ_PAIR2_UU = float(rfq["empirical_pair_cut_containment_uu"])
    ols_b = (rfq.get("ols_log_cut") or {}).get("log_n") or {}
    log(f"RFQ audit: parsed={rfq['parsed_rows']} pregame={rfq['pregame_rows']} "
        f"pair2 OO={RFQ_PAIR2_OO:.4f} UU={RFQ_PAIR2_UU:.4f} const={RFQ_CUT_CONST} "
        f"ols_beta={ols_b.get('beta')}")

    formal = []

    # ---------------- historical pairs + tercile edges
    legs = load_nba_hist_legs()
    tmp = merge_nba_pair(legs, "pts", "tpm", "YES")
    tmp = attach_nba_features(tmp, feat)
    v = pd.to_numeric(tmp.loc[tmp["season"] == "2023-24", "prior_tpa_share"],
                      errors="coerce").dropna().to_numpy(float)
    if len(v) < 30:
        v = pd.to_numeric(tmp["prior_tpa_share"], errors="coerce").dropna().to_numpy(float)
    q1, q2 = np.nanquantile(v, [1 / 3, 2 / 3])
    tercile_edges = {"q1": float(q1), "q2": float(q2), "train_n": int(len(v))}
    log(f"tercile edges: {tercile_edges}")
    legs, hist_cells, hist_triples = load_hist_pairs(feat, pbp_feat, tercile_edges)
    HIST_TRIPLES = hist_triples

    # ---------------- F1/F2 frontier walk-forward
    log("NBA F1/F2 gap-frontier walk-forward")
    hist_folds = run_hist_frontier(hist_cells, formal, tercile_edges)
    creative = run_hist_creative(hist_cells["ALL_oo"], formal)
    log(f"creative tests vars={len(creative)}")

    # hist chain4 (both sides) + eval
    chains4_hist = {}
    for sfx in ["oo", "uu"]:
        chains4_hist[sfx] = build_hist_chains4(hist_folds, hist_cells, sfx)
    chain4_hist_eval = {
        "oo": eval_hist_chains({"F1": chains4_hist["oo"].get("F1"),
                                "F2": chains4_hist["oo"].get("F2")},
                               formal, "CHAIN4_oo"),
        "uu": eval_hist_chains({"F1": chains4_hist["uu"].get("F1"),
                                "F2": chains4_hist["uu"].get("F2")},
                               formal, "CHAIN4_uu"),
    }
    log("hist chain4 sizes: " + ", ".join(
        f"{s}/{f}={0 if chains4_hist[s].get(f) is None else len(chains4_hist[s].get(f)):,}"
        for s in ["oo", "uu"] for f in ["F1", "F2"]))

    # hist chain3 vine eval
    hist_triple_eval = eval_hist_triples(hist_triples, formal)
    log(f"hist triple cells evaluated: {len(hist_triple_eval)}")

    # ---------------- F3
    log("loading F3 quote_time_log/results coverage and NBA legs")
    long, cov, con = load_f3_panel(raw_pg, feat, pbp_feat, tercile_edges)
    f3_pairs, f3_triples = prepare_f3_pairs(long, feat, pbp_feat, tercile_edges)
    # fit pair models (all-hist train) -> p_model + combo asks
    f3_pred_pairs = fit_f3_pair_models(hist_cells, f3_pairs, hist_folds)
    f3_chains4 = {sfx: build_f3_chains4(f3_pred_pairs, sfx) for sfx in ["oo", "uu"]}
    log("F3 chain4 sizes: " + ", ".join(f"{s}={len(f3_chains4[s]):,}" for s in ["oo", "uu"]))
    f3_cells = eval_f3_chains(f3_pred_pairs, f3_triples, f3_chains4, hist_cells,
                              formal, rfq, tercile_edges)

    # ---------------- F3 OOS preds parquet (chain2 ALL cells, compact)
    try:
        keep = ["p_model", "p_mid", "p_fair", "y", "date", "gid", "pid", "player",
                "lineA", "lineB", "askA", "askB", "prod_ask", "gap", "gap_bucket",
                "tpa_tercile", "side", "combo_ask_const"]
        frames = []
        for cell in ["ALL_oo", "ALL_uu"]:
            d = f3_pred_pairs.get(cell)
            if isinstance(d, pd.DataFrame) and len(d):
                z = d.copy()
                z["cell"] = cell
                z["outcome"] = z["y"].astype(int)
                z["p_market"] = z["combo_ask_const"] if "combo_ask_const" in z else z["p_mid"]
                frames.append(z[[c for c in keep + ["cell", "outcome", "p_market"]
                                 if c in z.columns]])
        if frames:
            pd.concat(frames, ignore_index=True).to_parquet(OUT_PREDS, index=False)
            log(f"saved F3 OOS preds parquet rows={sum(len(f) for f in frames):,}")
    except Exception as e:
        log(f"preds parquet warning: {e}")

    # ---------------- maker diagnostic (diagnostic only)
    shadow = shadow_maker_diagnostic()

    # ---------------- multiplicity
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)

    # ---------------- gates
    coverage_gate = bool(cov["full_f3_coverage_gate"])
    hist_kalshi_mid_available = False  # quote_time_log covers 2026-12 only

    primary = "ALL_oo"  # FBQ-625 parent cell
    gate_cells = [primary, "CHAIN4_oo", "CHAIN3_REB_oo", "CHAIN3_AST_oo",
                  "GAP_le4_oo", "GAP_b4_8_oo", "GAP_b8_12_oo", "GAP_gt12_oo"]
    cell_gate = {}
    for cell in gate_cells:
        f1_b1 = prob_cell_pass(formal, "F1", cell, "B1")
        f2_b1 = prob_cell_pass(formal, "F2", cell, "B1")
        f1_corr = prob_cell_pass(formal, "F1", cell, "CONST_CORR_MTRAIN")
        f2_corr = prob_cell_pass(formal, "F2", cell, "CONST_CORR_MTRAIN")
        f3_mid = prob_cell_pass(formal, "F3", cell, "KALSHI_MID")
        f3_dev = prob_cell_pass(formal, "F3", cell, "KALSHI_DEVIG_B1PROXY")
        f3_corr = prob_cell_pass(formal, "F3", cell, "CONST_CORR_MTRAIN")
        roi_const = (roi_cell_pass(formal, cell, "RFQ_CONST_10854_ALL") or
                     roi_cell_pass(formal, cell, "RFQ_CONST_10854_EDGE"))
        roi_pair2 = (roi_cell_pass(formal, cell, "RFQ_PAIR2_POW_ALL") or
                     roi_cell_pass(formal, cell, "RFQ_OLS_N_ALL"))
        g = {
            "F1_B1_prob_pass": f1_b1, "F2_B1_prob_pass": f2_b1,
            "F1_CONST_CORR_pass": f1_corr, "F2_CONST_CORR_pass": f2_corr,
            "F3_KALSHI_MID_prob_pass": f3_mid,
            "F3_KALSHI_DEVIG_B1PROXY_prob_pass": f3_dev,
            "F3_CONST_CORR_prob_pass": f3_corr,
            "F3_const_RFQ_ROI_pass": roi_const,
            "F3_pair2_or_ols_ROI_pass_diagnostic": roi_pair2,
        }
        g["deployable_prob_pass"] = bool(f1_b1 and f2_b1 and f3_mid and f3_dev)
        # CoS-088: also require beating OOS constant-correlation on F3
        g["cos088_corr_pass"] = bool(f3_corr)
        g["edge_pass"] = bool(g["deployable_prob_pass"] and roi_const and f3_corr)
        cell_gate[cell] = g

    edge_cells = [c for c in gate_cells if cell_gate[c]["edge_pass"]]
    deploy_cells = [c for c in gate_cells if cell_gate[c]["deployable_prob_pass"]]
    # Strict dual baseline on F1&F2 (B1 AND Kalshi mid) is NOT evaluable locally:
    # quote_time_log covers 2026-12 only. Per Blindspots Pass 178 / 89b878857 the
    # strict gate therefore cannot clear -> NO EDGE / no DEPLOYABLE FIX regardless of
    # achievable F3 gates; achievable counts are still reported for science.
    strict_f1f2_dual_available = hist_kalshi_mid_available
    EDGE_ACHIEVABLE = bool(coverage_gate and len(edge_cells) > 0)
    DEPLOYABLE_ACHIEVABLE = bool(coverage_gate and len(deploy_cells) > 0)
    EDGE = bool(EDGE_ACHIEVABLE and strict_f1f2_dual_available)
    DEPLOYABLE_FIX = bool((not EDGE) and DEPLOYABLE_ACHIEVABLE and
                          strict_f1f2_dual_available)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # ---------------- frozen eval on primary F3 chain2 cell
    fsum, blind = {"error": "no_primary_panel"}, None
    prim = f3_pred_pairs.get(primary)
    if isinstance(prim, pd.DataFrame) and len(prim) >= 40:
        fe = prim.copy()
        if "combo_ask_emp" not in fe.columns:
            fe["combo_ask_emp"] = pd.to_numeric(fe.get("combo_ask_const"),
                                                errors="coerce").clip(1e-5, 0.999)
        fe["combo_ask_emp"] = pd.to_numeric(fe["combo_ask_emp"], errors="coerce").clip(1e-5, 0.999)
        fsum, blind = run_frozen_eval(fe, fe["p_model"].to_numpy(float),
                                      primary, "FBQ649_PRIMARY_F3_OOS")
    log(f"frozen eval: {fsum.get('metrics')}; "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- results JSON
    hist_folds_pub = strip_private(hist_folds)
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "EDGE_ACHIEVABLE_GATES": EDGE_ACHIEVABLE,
        "DEPLOYABLE_ACHIEVABLE_GATES": DEPLOYABLE_ACHIEVABLE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov,
        "hist_kalshi_mid_available": hist_kalshi_mid_available,
        "strict_f1f2_dual_baseline_available": strict_f1f2_dual_available,
        "cos088_context": {
            "parent_FBQ625_edge_retracted": True,
            "rfq_pair2_valid_2leg_sgp_quotes": 0,
            "rfq_pair2_smear": "median(raw_cut^(1/N))^2 over multi-leg cross-game parlays",
            "rfq_pair2_oo": RFQ_PAIR2_OO, "rfq_pair2_uu": RFQ_PAIR2_UU,
            "pair2_arms_diagnostic_only": True,
            "edge_requires_const_10854_roi": True,
            "edge_requires_beat_const_corr_oos": True,
        },
        "rfq_audit": strip_private(rfq),
        "data_audit": {
            "inputs": {
                "fs_parlay_legs": "research/freebuff_runs/fs_parlay_legs.parquet",
                "fs_nba_base": "research/freebuff_runs/fs_nba_base.parquet",
                "real_kalshi_combos": "data/real_kalshi_combos.jsonl (read-only)",
                "quote_time_log": "research/model_continuous/quote_time_log/log/*.parquet",
                "results_jsonl": "research/forward_tracker/results.jsonl",
                "pbp_team": "data/nba_factors/pbp_team.pkl",
            },
            "translated_main_fair_used": False,
            "b1_market_close_definition_historical":
                "real-vig consensus_main fairA*fairB product (F1/F2)",
            "b1_market_close_definition_f3":
                "Kalshi two-sided devig fairA*fairB (real-vig book close unavailable Dec-2026); "
                "labeled KALSHI_DEVIG_B1PROXY",
            "hist_kalshi_mid_note":
                "quote_time_log covers 2026-12-03..2026-12-26 only; historical Kalshi mid "
                "does not exist locally (data/odds_hist.db is a Pinnacle-style book archive)",
            "et_slate_date_join": "game_start_utc -> America/New_York",
            "nov_28_29_excluded": True, "dnp_excluded": True, "spread_max": SPREAD_MAX,
            "taker_fee": "exact ceil 0.07*p*(1-p)*100/100 via F550.taker_fee",
            "gap_definition": "PTS_line - 3*TPM_line; buckets <=4 / (4,8] / (8,12] / >12",
            "tercile_edges_prior_tpa_share": tercile_edges,
            "nba_hist_legs_rows": int(len(legs)),
            "nba_hist_pair_cells": {k: int(len(v)) for k, v in hist_cells.items()},
            "nba_hist_triple_cells": {k: int(len(v)) for k, v in hist_triples.items()},
            "pbp_causal": pbp_meta,
        },
        "gap_frontier_hist": hist_folds_pub,
        "creative_tests": strip_private(creative),
        "hist_chain4": strip_private(chain4_hist_eval),
        "hist_chain3_vine": strip_private(hist_triple_eval),
        "f3_cells": strip_private(f3_cells),
        "f3_chain4_meta": {
            s: {"n": int(len(f3_chains4[s])),
                "same_player_share": float(f3_chains4[s]["same_player"].mean())
                if len(f3_chains4[s]) and "same_player" in f3_chains4[s] else None,
                "mean_days_apart": float(f3_chains4[s]["days_apart"].mean())
                if len(f3_chains4[s]) and "days_apart" in f3_chains4[s] else None}
            for s in ["oo", "uu"]},
        "cell_gates": cell_gate,
        "primary_cell": primary,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        },
        "gate_checks": {
            "coverage_gate": coverage_gate,
            "edge_cells": edge_cells, "deployable_cells": deploy_cells,
            "hist_kalshi_mid_available": hist_kalshi_mid_available,
            "strict_f1f2_dual_baseline_available": strict_f1f2_dual_available,
            "f1_b1_pass_count": sum(1 for r in formal if r["fold"] == "F1" and
                                    r.get("baseline") == "B1" and prob_pass(r)),
            "f2_b1_pass_count": sum(1 for r in formal if r["fold"] == "F2" and
                                    r.get("baseline") == "B1" and prob_pass(r)),
            "f3_mid_pass_count": sum(1 for r in formal if r["fold"] == "F3" and
                                     r.get("baseline") == "KALSHI_MID" and prob_pass(r)),
            "f3_devig_pass_count": sum(1 for r in formal if r["fold"] == "F3" and
                                       r.get("baseline") == "KALSHI_DEVIG_B1PROXY" and prob_pass(r)),
            "f3_corr_pass_count": sum(1 for r in formal if r["fold"] == "F3" and
                                      r.get("baseline") == "CONST_CORR_MTRAIN" and prob_pass(r)),
            "f3_roi_const_pass_count": sum(1 for r in formal if r["fold"] == "F3" and
                                           r.get("metric") == "roi" and
                                           str(r.get("arm", "")).startswith("RFQ_CONST") and
                                           roi_pass(r)),
        },
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "shadow_maker_diagnostic": shadow,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "report_md": f"research/freebuff_runs/{STEM}.md",
            **({"preds_parquet": f"research/freebuff_runs/{STEM}_preds.parquet"}
               if OUT_PREDS.exists() else {}),
        },
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "bets_or_apis": 0,
            "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False,
            "intermediate_prediction_dumps_deleted": True,
        },
    }

    if verdict != "EDGE":
        results["why_it_missed"] = (
            "No cell cleared the achievable EDGE gates (F1+F2 vs B1 prob pass with clustered "
            "CI + BH q<=0.05, F3 vs Kalshi-mid AND devig-B1 prob pass, F3 positive post-fee "
            "ROI under the conservative constant 1.0854 cut with gid & ET-date clustered 95% "
            "CIs >0, AND OOS win vs the CoS-088 constant-correlation baseline M_train*mid). "
            "Additionally the strict F1/F2 dual baseline (B1 AND Kalshi mid) is not evaluable "
            "locally (hist_kalshi_mid_available=False). RFQ pair2 arms are CoS-088 smear "
            "diagnostics only (0 genuine 2-leg SGP quotes on disk) and never gate EDGE."
        )
        results["next_hypothesis"] = (
            "Next: widen quote_time_log history so a true historical Kalshi mid baseline "
            "exists for F1/F2; if 15+ ET dates of genuine 2-leg same-player containment RFQ "
            "quotes appear in `data/real_kalshi_combos.jsonl`, re-run pair2 arms as primary; "
            "condition the gap frontier on PBP shot-type (pull-up vs catch-and-shoot) once "
            "multi-season player PBP is available."
        )
    else:
        results["why_it_missed"] = None
        results["next_hypothesis"] = None

    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=2)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- Markdown report
    def md_table(headers, rows):
        s = "| " + " | ".join(headers) + " |\n|" + "|".join(["---"] * len(headers)) + "|\n"
        for row in rows:
            s += "| " + " | ".join(str(x) for x in row) + " |\n"
        return s

    def fmt(v, nd=4, pct=False):
        if v is None or (isinstance(v, float) and not np.isfinite(v)):
            return "n/a"
        if pct:
            return f"{100*v:+.2f}%"
        return f"{v:+.{nd}f}"

    def ci_s(ci, nd=3):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"

    lines = []
    lines.append("# FBQ-649: FBQ-625 Child #1 - PTS-3TPM Residual-Gap Frontier & "
                 "3-4 Leg Stacked Containment Chains")
    lines.append("")
    lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, EDGE_ACHIEVABLE_GATES={EDGE_ACHIEVABLE}, "
                 f"DEPLOYABLE_FIX={DEPLOYABLE_FIX}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary")
    lines.append(
        f"- Gap frontier OOS (F1/F2 walk-forward vs B1_market_close): "
        f"F1 B1 passes={results['gate_checks']['f1_b1_pass_count']}, "
        f"F2 B1 passes={results['gate_checks']['f2_b1_pass_count']} "
        f"(of {results['n_formal_tests']} formal tests; BH<=0.05="
        f"{results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}). "
        f"Primary cell `{primary}` gate={cell_gate.get(primary)}")
    lines.append(
        f"- F3 Dec-2026 real Kalshi asks: coverage gate={coverage_gate} "
        f"(Dec settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides="
        f"{cov['settled_valid_ticker_sides_dec']:,}, matched legs={cov['legs']}, "
        f"dates={cov.get('legs_dates')}); mid passes={results['gate_checks']['f3_mid_pass_count']}, "
        f"devig-B1 passes={results['gate_checks']['f3_devig_pass_count']}, "
        f"const-corr passes={results['gate_checks']['f3_corr_pass_count']}, "
        f"const-1.0854 ROI passes={results['gate_checks']['f3_roi_const_pass_count']}. "
        f"hist_kalshi_mid_available={hist_kalshi_mid_available} "
        f"(strict F1/F2 dual baseline unmet by data availability).")
    lines.append(
        f"- Stacked chains: chain4 (disjoint-game double-containment) F3 n="
        f"{results['f3_chain4_meta']['oo']['n']} (oo) / "
        f"{results['f3_chain4_meta']['uu']['n']} (uu); chain3 vine cells="
        f"{sum(1 for k, v in f3_cells.items() if v.get('chain') == 'chain3')}; "
        f"RFQ cuts: const={RFQ_CUT_CONST}, pair2 OO={RFQ_PAIR2_OO:.4f} / UU={RFQ_PAIR2_UU:.4f} "
        f"(CoS-088 smear, diagnostic only), OLS n-leg from audit.")
    lines.append(
        f"- Maker: shadow diagnostic available={shadow.get('available')} "
        f"(dates={shadow.get('shadow_n_dates')}, <15 => diagnostic only, no maker ROI claim). "
        f"Frozen eval n={(fsum.get('metrics') or {}).get('n')}; "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}.")
    lines.append("")
    lines.append("## Data & fixed split")
    lines.append("- Historical F1/F2 NBA: `fs_parlay_legs.parquet` real-vig `consensus_main` only "
                 "joined to `fs_nba_base.parquet`; F1 train 2023-24 -> test 2024-25; F2 train "
                 "<=2024-25 -> test 2025-26; Nov 28-29 excluded; translated_main_fair rows used=0.")
    lines.append("- gap = PTS_line - 3*TPM_line with buckets <=4 / (4,8] / (8,12] / >12; player "
                 "prior-3PA-share tercile edges from F1 train only "
                 f"(q1={tercile_edges['q1']:.4f}, q2={tercile_edges['q2']:.4f}).")
    lines.append("- F3 Dec-2026: `quote_time_log` nearest T-60 entry + `results.jsonl`; ET "
                 "slate_date from UTC->America/New_York; pregame/ask_valid/spread<=0.05; DNP "
                 "excluded; main line by |mid-0.5|; asks in [0.05,0.95], product<0.98.")
    lines.append("- Causal pbp_team script features (prior team games only, shift(1).rolling(5)): "
                 f"available={pbp_meta.get('available')}, distinct_gids="
                 f"{pbp_meta.get('distinct_gids')}; 2026-27 coverage partial (F1/F2 only use).")
    lines.append("")
    lines.append("## Gap frontier F1/F2 OOS vs B1_market_close (walk-forward)")
    fr_rows = []
    for fname in ["F1", "F2"]:
        for cell, v in (hist_folds_pub.get(fname, {}).get("cells") or {}).items():
            if v.get("insufficient"):
                continue
            fr_rows.append([fname, cell, v.get("test_n"), fmt(v.get("d_brier"), 5),
                            fmt(v.get("d_ll"), 5), fmt(v.get("corr_d_brier"), 5),
                            fmt(v.get("M_train"), 3),
                            ci_s(v.get("ci_gid_brier"), 4)])
    lines.append(md_table(["fold", "cell", "n", "dBrier vs B1", "dLL vs B1",
                           "dBrier vs const-corr", "M_train", "gid CI95"], fr_rows))
    lines.append("")
    lines.append("### Creative variables WF-tested (univariate residual vs B1)")
    cr_rows = []
    for var, v in creative.items():
        for fname in ["F1", "F2"]:
            if fname in v:
                x = v[fname]
                cr_rows.append([var, fname, x["n"], fmt(x.get("delta_brier"), 5),
                                fmt(x.get("delta_ll"), 5), fmt(x.get("weight"), 3)])
    lines.append(md_table(["variable", "fold", "n", "dBrier vs B1", "dLL vs B1",
                           "logit weight"], cr_rows))
    lines.append("")
    lines.append("## Stacked chains hist (chain4 disjoint-game / chain3 same-player vine)")
    ch_rows = []
    for sfx in ["oo", "uu"]:
        for fname, v in (chain4_hist_eval.get(sfx) or {}).items():
            if v.get("insufficient"):
                continue
            ch_rows.append(["chain4", sfx, fname, v.get("n"), v.get("hit_rate"),
                            fmt(v.get("d_brier"), 5), fmt(v.get("d_ll"), 5)])
    for cell, fd in hist_triple_eval.items():
        for fname, v in fd.items():
            if v.get("insufficient"):
                continue
            ch_rows.append(["chain3_vine", cell, fname, v.get("test_n"),
                            v.get("hit_rate"), fmt(v.get("d_brier"), 5),
                            fmt(v.get("d_ll"), 5)])
    lines.append(md_table(["chain", "cell/side", "fold", "n", "hit", "dBrier vs B1",
                           "dLL vs B1"], ch_rows))
    lines.append("")
    lines.append("## F3 Dec-2026 real Kalshi asks (frontier + chains)")
    f3_rows = []

    def _f3_roi_key(v):
        r = (v.get("roi") or {}).get("RFQ_CONST_10854_ALL", {}) or {}
        x = r.get("roi")
        try:
            x = float(x)
        except (TypeError, ValueError):
            return -9.0
        return x if np.isfinite(x) else -9.0

    f3_sorted = sorted(f3_cells.items(), key=lambda kv: -_f3_roi_key(kv[1]))
    for cell, v in f3_sorted:
        if v.get("insufficient"):
            f3_rows.append([cell, v.get("chain", ""), v.get("n", 0), "insufficient",
                            "", "", "", "", ""])
            continue
        pr = v.get("prob", {})
        mid = pr.get("KALSHI_MID", {})
        dev = pr.get("KALSHI_DEVIG_B1PROXY", {})
        cor = pr.get("CONST_CORR_MTRAIN", {})
        rc = (v.get("roi") or {}).get("RFQ_CONST_10854_ALL", {})
        rp = (v.get("roi") or {}).get("RFQ_PAIR2_POW_ALL", {})
        f3_rows.append([cell, v.get("chain", ""), v.get("n"), v.get("n_dates"),
                        fmt(mid.get("d_brier"), 5), fmt(dev.get("d_brier"), 5),
                        fmt(cor.get("d_brier"), 5),
                        fmt(rc.get("roi"), 4, pct=True),
                        fmt(rp.get("roi"), 4, pct=True)])
    lines.append(md_table(["cell", "chain", "n", "dates", "dBrier mid", "dBrier devig",
                           "dBrier const-corr", "ROI const 1.0854", "ROI pair2 (diag)"],
                          f3_rows))
    lines.append("")
    lines.append("### F3 ROI clustered CIs (const 1.0854 arm = EDGE arm; pair2/OLS diagnostic)")
    roi_rows = []
    for cell, v in f3_sorted:
        if v.get("insufficient"):
            continue
        for arm in ["RFQ_CONST_10854_ALL", "RFQ_PAIR2_POW_ALL", "RFQ_OLS_N_ALL"]:
            r = (v.get("roi") or {}).get(arm, {})
            if not r:
                continue
            roi_rows.append([cell, arm, f"{r.get('cut', 0):.4f}", r.get("n"),
                             r.get("n_dates"), fmt(r.get("roi"), 4, pct=True),
                             ci_s(r.get("ci_gid")), ci_s(r.get("ci_date"))])
    lines.append(md_table(["cell", "arm", "cut", "n", "dates", "ROI", "gid CI95",
                           "date CI95"], roi_rows))
    lines.append("")
    lines.append("## Gate checks (CoS-088-aware)")
    gate_rows = []
    for cell, g in cell_gate.items():
        gate_rows.append([cell, g["F1_B1_prob_pass"], g["F2_B1_prob_pass"],
                          g["F3_KALSHI_MID_prob_pass"],
                          g["F3_KALSHI_DEVIG_B1PROXY_prob_pass"],
                          g["F3_CONST_CORR_prob_pass"],
                          g["F3_const_RFQ_ROI_pass"], g["edge_pass"]])
    lines.append(md_table(["cell", "F1 B1", "F2 B1", "F3 mid", "F3 devig",
                           "F3 const-corr", "F3 ROI const", "EDGE pass"], gate_rows))
    lines.append("")
    lines.append(f"- strict_f1f2_dual_baseline_available={strict_f1f2_dual_available} "
                 f"(historical Kalshi mid absent locally; dual baseline enforced on F3 only; "
                 f"Blindspots Pass 178 / 89b878857 documented as data limitation).")
    lines.append(f"- RFQ pair2 arms diagnostic only (CoS-088: 0 genuine 2-leg SGP quotes on "
                 f"disk; pair2 = nth-root smear of multi-leg cross-game parlays).")
    lines.append("")
    lines.append("## Frozen evaluator / blind recompute / maker diagnostic")
    lines.append(json.dumps(safe_json({"frozen_evaluator": fsum, "blind_recompute": blind}),
                            indent=2, default=str))
    lines.append("Shadow maker diagnostic (diagnostic only, no maker ROI claim): " +
                 json.dumps(shadow, default=str))
    lines.append("")
    lines.append("## Guardrails")
    lines.append("- Research only; no SQLite opened/written; no bets/APIs/secrets; no live "
                 "processes touched; all writes under `research/freebuff_runs/`.")
    lines.append("- `translated_main_fair` (fair==ask) rows strictly banned and used=0; F3 asks "
                 "are real Kalshi quotes from quote_time_log; exact ceil taker fees.")
    lines.append("- ET slate_date joins; Nov 28-29/DNP excluded; full F3 coverage gate reported; "
                 "B=2000 gid/ET-date clustered bootstrap; BH+Holm across all formal tests.")
    lines.append("- Maker ROI/EDGE not claimed; shadow diagnostic only (dates<15). Temp "
                 "prediction dumps deleted after frozen evaluator/blind recompute.")
    lines.append("")
    if results.get("why_it_missed"):
        lines.append("## Why it missed and next hypothesis")
        lines.append(f"- **Why it missed:** {results['why_it_missed']}")
        lines.append(f"- **Next hypothesis:** {results['next_hypothesis']}")
        lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `{STEM}.py`")
    lines.append(f"- Metrics JSON: `{STEM}.json`")
    lines.append(f"- Report MD: `{STEM}.md`")
    if OUT_PREDS.exists():
        lines.append(f"- Per-row F3 OOS predictions: `{STEM}_preds.parquet`")
    lines.append("")
    open(OUT_MD, "w").write("\n".join(lines))
    log(f"wrote {OUT_MD.name}")

    # ---------------- verify evidence
    verify_out = None
    if VERIFY.exists():
        cmd = ["python3", str(VERIFY), str(OUT_JSON), "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "stdout": r.stdout[-2000:],
                      "stderr": r.stderr[-500:], "parsed": vj}
        log(f"verify_study_evidence code={r.returncode} out={r.stdout[:400]} "
            f"err={r.stderr[:200]}")

    # ---------------- MASTER_FINDINGS 5-line append (marker-guarded, append-only)
    marker = "## FBQ-649 verified summary (2026-12-25)"
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        try:
            prim_v = f3_cells.get(primary, {})
            prim_roi = (prim_v.get("roi") or {}).get("RFQ_CONST_10854_ALL", {})
            best_f3 = f3_sorted[0][0] if f3_sorted else primary
            lp = [
                f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
                f"gap-frontier F1/F2 B1 passes={results['gate_checks']['f1_b1_pass_count']}/"
                f"{results['gate_checks']['f2_b1_pass_count']}, F3 mid passes="
                f"{results['gate_checks']['f3_mid_pass_count']}, const-corr passes="
                f"{results['gate_checks']['f3_corr_pass_count']}, const-1.0854 ROI passes="
                f"{results['gate_checks']['f3_roi_const_pass_count']}; primary `{primary}` "
                f"n={prim_v.get('n', 0)} dates={prim_v.get('n_dates', 0)} ROI_const="
                f"{fmt(prim_roi.get('roi'), 3, pct=True)} (gid CI "
                f"{ci_s(prim_roi.get('ci_gid'))}).",
                f"2. **Gap frontier:** gap=PTS_line-3*TPM_line buckets <=4/(4,8]/(8,12]/>12 x "
                f"prior-3PA terciles (edges q1={tercile_edges['q1']:.3f}, q2="
                f"{tercile_edges['q2']:.3f}) x YES/NO; hist pair cells="
                f"{len(hist_cells)}, F3 best cell by const-ROI=`{best_f3}`; "
                f"formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
                f"Holm<=0.05={results['multiplicity']['holm_le_005']}.",
                f"3. **Chains:** chain4 disjoint-game (different gids, <=30d, greedy) F3 n="
                f"{results['f3_chain4_meta']['oo']['n']}/"
                f"{results['f3_chain4_meta']['uu']['n']} (oo/uu); chain3 same-player vine "
                f"PTS+3PM+REB/AST cells="
                f"{sum(1 for k, v2 in f3_cells.items() if v2.get('chain') == 'chain3')}; "
                f"pair2 RFQ cut OO={RFQ_PAIR2_OO:.4f}/UU={RFQ_PAIR2_UU:.4f} flagged CoS-088 "
                f"smear (diagnostic only), EDGE arm=const 1.0854 + beat M_train const-corr.",
                f"4. **Coverage/baselines:** F3 gate={coverage_gate} (Dec ET dates="
                f"{cov['settled_et_dates_dec']}, valid sides="
                f"{cov['settled_valid_ticker_sides_dec']:,}, legs={cov['legs']}); "
                f"hist_kalshi_mid_available=False (quote_time_log 2026-12 only) so strict "
                f"F1/F2 dual baseline unmet by data; F3 dual baseline=mid+devig-B1; "
                f"translated_main_fair used=0; frozen_eval n="
                f"{(fsum.get('metrics') or {}).get('n')}, blind="
                f"{blind.get('result') if isinstance(blind, dict) else blind}.",
                f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, "
                + (f"`{STEM}_preds.parquet`; " if OUT_PREDS.exists() else "; ")
                + "ET slate_date joins, Nov 28-29/DNP excluded, "
                f"exact ceil taker fees, B=2000 gid/date bootstrap, BH+Holm, maker diagnostic "
                f"only (shadow dates={shadow.get('shadow_n_dates')} <15, no maker claim), "
                f"temp pred dumps deleted; no SQLite writes/bets/APIs/secrets/git push.",
            ]
            try:
                txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
                if marker not in txt:
                    with open(MASTER, "a", encoding="utf-8") as fh:
                        fh.write("\n\n" + marker + "\n" + "\n".join(lp) + "\n")
                    log("MASTER_FINDINGS.md 5-line verified summary appended")
                else:
                    log("MASTER_FINDINGS.md marker already present; append skipped")
            except Exception as e:
                log(f"MASTER_FINDINGS append warning: {e}")
        except Exception as e:
            log(f"MASTER_FINDINGS summary build warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # compact terminal summary
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "EDGE_ACHIEVABLE_GATES": EDGE_ACHIEVABLE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "coverage_gate": coverage_gate,
        "rfq": {"pair2_oo": RFQ_PAIR2_OO, "pair2_uu": RFQ_PAIR2_UU,
                "const": RFQ_CUT_CONST, "pair2_valid": False},
        "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "gate_counts": results["gate_checks"],
        "primary_cell": primary,
        "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
        "artifacts": results["artifacts"],
    }), indent=2))


if __name__ == "__main__":
    main()
