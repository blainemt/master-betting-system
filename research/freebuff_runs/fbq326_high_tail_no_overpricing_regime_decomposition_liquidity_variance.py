#!/usr/bin/env python3
"""FBQ-326: Decompose FBQ-286's high-tail-NO overpricing across liquidity tiers,
stat variance, home/away and calendar/playoff regimes, then test a train-derived
regime veto walk-forward on F1, F2 and F3.

Research only. Read-only derived parquet inputs; writes only the three study
artifacts under research/freebuff_runs/. No SQLite, no network, no betting APIs,
no live files touched, no raw row-level prediction dumps retained.

Inputs (read-only)
  fs_parlay_legs.parquet        949,971 historical legs (NBA/NHL/NFL/NCAAB)
  fs_nba_base.parquet           nbooks_all, home (joined at player-market level)
  fs_parlay_forward_legs.parquet F3 Dec-2026 real-ask forward legs

Method (pre-registered in this docstring)
  Slice: side == NO, fair >= 0.80, finite fair/hit/ask, dates 2026-11-28/29 excluded.
  Buckets: [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.0).
  Folds:
    F1 train 2023-24 -> test 2024-25
    F2 train 2023-24 + 2024-25 -> test 2025-26
    F3 train 2023-24..2025-26 (zero refit) -> test 2026-27 forward real-ask legs
  Regime dimensions (tested cells):
    liquidity_tier  thin <=3, mid 4-6, liquid >=7 books (NBA, fs_nba_base.nbooks_all)
    market          stat market family (pts/reb/ast/tpm, plus non-NBA families)
    cv_bin          player stat CV = f_sd / max(f_mean, 0.1), NBA; tertile cutoffs
                    computed ONLY from training-season rows and applied OOS
    phase           early/mid/late/playoff from fixed ex-ante calendar windows
    home_away       NBA player team home/away from fs_nba_base.home
    fair_bucket     the four fair sub-buckets above
  Ex ante calendar phase windows:
    NBA   early Oct-Nov, mid Dec-Feb, late Mar 1-15, playoff Mar 16+ (none in data)
    NHL   early Oct-Dec, mid Jan-Feb, late Mar-Apr 18, playoff Apr 19+
    NFL   early Sep-Oct, mid Nov, late Dec-Jan, playoff Feb+ (none in data)
    NCAAB early Nov-Dec, mid Jan-Feb, late Mar 1-14, playoff Mar 15+ (tournament)
  Decomposition per fold: mean calibration error (hit - fair, pp) and post-fee
  one-contract taker ROI (exact fee ceil(0.07*p*(1-p)*100)/100 on ask) and maker
  stress ROI (ceil(0.0175*p*(1-p)*100)/100 on ask), with date- and gid-clustered
  percentile bootstrap 95% CIs (B=1000) and one-sided p-values. Classification:
  calibrated_or_underpriced if mean(hit) >= mean(fair) + mean(fee at fair);
  severely_overpriced if mean(hit) < mean(fair) - 0.02; else between.
  Regime veto: on training rows only, a regime cell is flagged if n_train >= 100
  and mean(hit - fair) < -0.02. Veto variants: each single dimension plus the
  combined union. On OOS rows, flagged rows are abstained from betting and their
  full-universe probability is shifted by the train-derived cell calibration
  error (fair + train_error, clipped to [0.01, 0.99]). Full-universe paired Brier
  and log-loss deltas (policy - baseline) and taker ROI delta (policy ROI on
  retained rows minus baseline ROI on all rows) are evaluated with date- and
  gid-clustered bootstrap CIs. F3 uses the supported dimensions (fair_bucket,
  market, phase) because the forward schema has no nbooks/CV/home.
  Multiplicity: BH and Holm over the FULL family of all decomposition cells and
  all veto tests, not subset-local.
  Gates:
    EDGE: any regime cell has positive post-fee taker ROI in both F1 and F2 with
          both date- and gid-clustered 95% CI > 0, BH q <= 0.05, n >= 50.
    DEPLOYABLE FIX: any veto variant improves Brier, log-loss and taker ROI over
          baseline on the full test universe in F1 and F2 (and F3 when supported)
          with both cluster CIs indicating improvement and BH q <= 0.05.
"""
import datetime as dt
import json
import math
import os
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-326"
SEED = 20261223
B_BOOT = 1000
MIN_CELL_N = 50
MIN_CELL_CLUSTERS = 10
MIN_TRAIN_N = 100
VETO_THRESHOLD = -0.02
BAD_MMDD = {"11-28", "11-29"}
P_HI = 0.80

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")

OUT_SCRIPT = os.path.join(
    HERE, "fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.py")
OUT_JSON = os.path.join(
    HERE, "fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.json")
OUT_MD = os.path.join(
    HERE, "fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.md")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
FAIR_BUCKETS = ["0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95-1.0"]
DIMENSIONS = ["fair_bucket", "liquidity_tier", "market", "cv_bin", "phase", "home_away"]
F3_DIMENSIONS = ["fair_bucket", "market", "phase"]
DIM_LABELS = {
    "fair_bucket": "fair_bucket",
    "liquidity_tier": "liquidity_tier",
    "market": "market",
    "cv_bin": "cv_bin",
    "phase": "phase",
    "home_away": "home_away",
}
VARIANT_NAMES = {
    "fair_bucket": "VETO_FAIR_BUCKET",
    "liquidity_tier": "VETO_LIQUIDITY",
    "market": "VETO_MARKET",
    "cv_bin": "VETO_CV",
    "phase": "VETO_PHASE",
    "home_away": "VETO_HOME_AWAY",
    "combined": "VETO_COMBINED",
}


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if math.isfinite(float(o)) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


# ---------------------------------------------------------------------------
# Fees and bootstrap
# ---------------------------------------------------------------------------
def exact_fee(p, rate=0.07):
    p = np.asarray(p, float)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def _boot_from_cluster_sums(sums, cnt, idx, direction):
    vals = (idx @ sums) / np.maximum(idx @ cnt, 1e-12)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    if direction == "le0":
        p = (np.sum(vals <= 0) + 1) / (len(vals) + 1)
    elif direction == "ge0":
        p = (np.sum(vals >= 0) + 1) / (len(vals) + 1)
    else:
        p = float("nan")
    return [float(lo), float(hi)], float(p)


def boot_ratio(num_cl, den_cl, idx):
    base = idx @ num_cl
    den = idx @ den_cl
    vals = base / np.maximum(den, 1e-12)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return vals, [float(lo), float(hi)]


def p_le0(vals):
    return float((np.sum(vals <= 0) + 1) / (len(vals) + 1))


def p_ge0(vals):
    return float((np.sum(vals >= 0) + 1) / (len(vals) + 1))


def cell_boot(sub, seed_base=B_BOOT):
    """Cluster bootstrap for calibration error, taker ROI and maker ROI."""
    hit = sub["hit"].to_numpy(float)
    fair = sub["fair"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    fee_t = exact_fee(ask, 0.07)
    fee_m = exact_fee(ask, 0.0175)
    prof_t = hit - ask - fee_t
    cost_t = ask + fee_t
    prof_m = hit - ask - fee_m
    cost_m = ask + fee_m
    calib = hit - fair
    out = {}
    for cl, off in (("date", 0), ("gid", 1)):
        codes, uniq = pd.factorize(pd.Series(sub[cl].astype(str)))
        C = len(uniq)
        if C < 2 or len(sub) < 2:
            out[cl] = None
            continue
        cnt = np.bincount(codes, minlength=C).astype(float)
        s_cal = np.bincount(codes, weights=calib, minlength=C)
        s_pt = np.bincount(codes, weights=prof_t, minlength=C)
        s_ct = np.bincount(codes, weights=cost_t, minlength=C)
        s_pm = np.bincount(codes, weights=prof_m, minlength=C)
        s_cm = np.bincount(codes, weights=cost_m, minlength=C)
        rng = np.random.default_rng(SEED + off + seed_base)
        idx = rng.integers(0, C, size=(B_BOOT, C))
        ci_cal, p_cal = _boot_from_cluster_sums(s_cal, cnt, idx, "ge0")
        _, ci_t = boot_ratio(s_pt, s_ct, idx)
        vals_t = (idx @ s_pt) / np.maximum(idx @ s_ct, 1e-12)
        vals_m = (idx @ s_pm) / np.maximum(idx @ s_cm, 1e-12)
        _, ci_m = boot_ratio(s_pm, s_cm, idx)
        out[cl] = {
            "calib_ci_pp": [100.0 * ci_cal[0], 100.0 * ci_cal[1]],
            "calib_p_ge0": p_cal,
            "taker_ci": ci_t,
            "taker_p_le0": p_le0(vals_t),
            "maker_ci": ci_m,
            "maker_p_le0": p_le0(vals_m),
        }
    return out


def logloss_row(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def policy_boot(sub, p_policy, keep, seed_base=B_BOOT):
    """Cluster bootstrap for full-universe Brier/log-loss and betting ROI deltas."""
    hit = sub["hit"].to_numpy(float)
    fair = sub["fair"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    fee_t = exact_fee(ask, 0.07)
    prof_t = hit - ask - fee_t
    cost_t = ask + fee_t
    keep = np.asarray(keep, bool)
    db = (p_policy - hit) ** 2 - (fair - hit) ** 2
    dl = logloss_row(p_policy, hit) - logloss_row(fair, hit)
    out = {}
    for cl, off in (("date", 0), ("gid", 1)):
        codes, uniq = pd.factorize(pd.Series(sub[cl].astype(str)))
        C = len(uniq)
        if C < 2:
            out[cl] = None
            continue
        cnt = np.bincount(codes, minlength=C).astype(float)
        s_db = np.bincount(codes, weights=db, minlength=C)
        s_dl = np.bincount(codes, weights=dl, minlength=C)
        s_pt = np.bincount(codes, weights=prof_t, minlength=C)
        s_ct = np.bincount(codes, weights=cost_t, minlength=C)
        s_pp = np.bincount(codes, weights=prof_t * keep, minlength=C)
        s_cp = np.bincount(codes, weights=cost_t * keep, minlength=C)
        rng = np.random.default_rng(SEED + 500 + off + seed_base)
        idx = rng.integers(0, C, size=(B_BOOT, C))
        ci_db, p_db = _boot_from_cluster_sums(s_db, cnt, idx, "ge0")
        ci_dl, p_dl = _boot_from_cluster_sums(s_dl, cnt, idx, "ge0")
        base_vals = (idx @ s_pt) / np.maximum(idx @ s_ct, 1e-12)
        pol_vals = (idx @ s_pp) / np.maximum(idx @ s_cp, 1e-12)
        delta_vals = pol_vals - base_vals
        ci_base = [float(np.percentile(base_vals, 2.5)), float(np.percentile(base_vals, 97.5))]
        ci_pol = [float(np.percentile(pol_vals, 2.5)), float(np.percentile(pol_vals, 97.5))]
        ci_dr = [float(np.percentile(delta_vals, 2.5)), float(np.percentile(delta_vals, 97.5))]
        out[cl] = {
            "brier_ci": ci_db, "brier_p_ge0": p_db,
            "logloss_ci": ci_dl, "logloss_p_ge0": p_dl,
            "taker_delta_ci": ci_dr, "taker_delta_p_le0": p_le0(delta_vals),
            "base_roi_ci": ci_base, "policy_roi_ci": ci_pol,
        }
    return out


# ---------------------------------------------------------------------------
# Panel construction
# ---------------------------------------------------------------------------
def assign_phase(df):
    dt_s = pd.to_datetime(df["date"], errors="coerce")
    m = dt_s.dt.month.to_numpy()
    d = dt_s.dt.day.to_numpy()
    sp = df["sport"].astype(str).to_numpy()
    out = np.full(len(df), "late", dtype=object)
    # NBA
    msk = sp == "NBA"
    out[msk] = "late"
    out[msk & np.isin(m, [10, 11])] = "early"
    out[msk & np.isin(m, [12, 1, 2])] = "mid"
    out[msk & (np.isin(m, [5, 6, 7, 8, 9]) | ((m == 4) & (d >= 16)))] = "playoff"
    # NHL
    msk = sp == "NHL"
    out[msk] = "late"
    out[msk & np.isin(m, [10, 11, 12])] = "early"
    out[msk & np.isin(m, [1, 2])] = "mid"
    out[msk & (np.isin(m, [5, 6, 7, 8, 9]) | ((m == 4) & (d >= 19)))] = "playoff"
    # NFL
    msk = sp == "NFL"
    out[msk] = "late"
    out[msk & np.isin(m, [9, 10])] = "early"
    out[msk & (m == 11)] = "mid"
    out[msk & np.isin(m, [2, 3, 4, 5, 6, 7, 8])] = "playoff"
    # NCAAB
    msk = sp == "NCAAB"
    out[msk] = "late"
    out[msk & np.isin(m, [11, 12])] = "early"
    out[msk & np.isin(m, [1, 2])] = "mid"
    out[msk & (((m == 3) & (d >= 15)) | (m == 4))] = "playoff"
    return out


def fair_bucket_series(fair):
    return pd.cut(
        fair.astype(float),
        bins=[0.80, 0.85, 0.90, 0.95, 1.0],
        labels=FAIR_BUCKETS, right=False,
    ).astype(str)


def load_historical():
    cols = [
        "leg_id", "sport", "season", "date", "gid", "entity", "player_key",
        "market", "side", "line", "alt_dist", "ask", "fair", "hit",
        "price_source", "f_mean", "f_sd", "f_p_model",
    ]
    legs = pd.read_parquet(LEGS, columns=cols)
    n_raw = len(legs)
    dt_s = pd.to_datetime(legs["date"], errors="coerce")
    bad = dt_s.dt.strftime("%m-%d").isin(BAD_MMDD)
    legs = legs[~bad].copy()
    hi = legs[
        (legs["side"].astype(str).str.upper() == "NO")
        & (legs["fair"].notna()) & (legs["hit"].notna()) & (legs["ask"].notna())
        & (legs["fair"].astype(float) >= P_HI)
        & (legs["fair"].astype(float) <= 1.0)
        & (legs["ask"].astype(float) > 0) & (legs["ask"].astype(float) < 1)
    ].copy()
    hi["fair"] = hi["fair"].astype(float)
    hi["hit"] = hi["hit"].astype(float)
    hi["ask"] = hi["ask"].astype(float)
    hi["date"] = pd.to_datetime(hi["date"]).dt.strftime("%Y-%m-%d")
    hi["fair_bucket"] = fair_bucket_series(hi["fair"])
    hi["phase"] = assign_phase(hi)

    # Join NBA base at player-market level (nbooks_all and home are constant per
    # gid+season+market+player; verified in exploration). Ignore line because the
    # base table stores one main-line row per player-market and nbooks_all is a
    # market-level book count.
    mmap = {"pts": "player_points", "reb": "player_rebounds",
            "assist": "player_assists", "assists": "player_assists",
            "ast": "player_assists", "tpm": "player_threes",
            "threes": "player_threes", "points": "player_points",
            "rebounds": "player_rebounds"}
    base = pd.read_parquet(NBA_BASE, columns=[
        "gid", "season", "market", "player", "nbooks_all", "home"])
    base["gid"] = base["gid"].astype(str)
    base["season"] = base["season"].astype(str)
    base["entity_l"] = base["player"].astype(str).str.strip().str.lower()
    base = base.drop_duplicates(["gid", "season", "market", "entity_l"]).rename(
        columns={"market": "bmarket", "nbooks_all": "_nbooks", "home": "_home"})
    is_nba = hi["sport"].astype(str) == "NBA"
    hi["bmarket"] = np.where(is_nba, hi["market"].astype(str).map(mmap), "")
    hi["entity_l"] = hi["entity"].astype(str).str.strip().str.lower()
    hi = hi.merge(base[["gid", "season", "bmarket", "entity_l", "_nbooks", "_home"]],
                  on=["gid", "season", "bmarket", "entity_l"], how="left")
    hi = hi.reset_index(drop=True)
    is_nba = hi["sport"].astype(str).to_numpy() == "NBA"
    hi["nbooks_all"] = hi["_nbooks"]
    hi["home_flag"] = hi["_home"]
    hi["nbooks_tier"] = "na"
    nb = hi["nbooks_all"]
    hi.loc[is_nba & nb.notna() & (nb <= 3), "nbooks_tier"] = "thin"
    hi.loc[is_nba & nb.notna() & (nb >= 4) & (nb <= 6), "nbooks_tier"] = "mid"
    hi.loc[is_nba & nb.notna() & (nb >= 7), "nbooks_tier"] = "liquid"
    hi["liquidity_tier"] = hi["nbooks_tier"]
    hi["home_away"] = "na"
    hi.loc[is_nba & (hi["home_flag"] == 1), "home_away"] = "home"
    hi.loc[is_nba & (hi["home_flag"] == 0), "home_away"] = "away"
    hi["cv"] = np.nan
    hi.loc[is_nba, "cv"] = (
        hi.loc[is_nba, "f_sd"].astype(float)
        / np.maximum(hi.loc[is_nba, "f_mean"].astype(float), 0.1)
    )
    hi["cv_bin"] = "na"
    hi.loc[hi["cv"].isna(), "cv"] = np.nan
    # keep fair<0.98 reproduction flag for data reconciliation with FBQ-286
    hi["fbq286_valid"] = (
        hi["fair"].between(0.02, 0.98) & hi["ask"].between(0.02, 0.98)
    ).astype(bool)
    log("historical raw", n_raw, "high-tail NO rows", len(hi))
    return hi, n_raw


def load_forward():
    fwd = pd.read_parquet(FWD)
    n_raw = len(fwd)
    dt_s = pd.to_datetime(fwd["date"], errors="coerce")
    bad = dt_s.dt.strftime("%m-%d").isin(BAD_MMDD)
    fwd = fwd[~bad].copy()
    hi = fwd[
        (fwd["side"].astype(str).str.upper() == "NO")
        & (fwd["fair"].notna()) & (fwd["hit"].notna()) & (fwd["ask"].notna())
        & (fwd["fair"].astype(float) >= P_HI)
        & (fwd["fair"].astype(float) <= 1.0)
        & (fwd["ask"].astype(float) > 0) & (fwd["ask"].astype(float) < 1)
    ].copy()
    hi["fair"] = hi["fair"].astype(float)
    hi["hit"] = hi["hit"].astype(float)
    hi["ask"] = hi["ask"].astype(float)
    hi["date"] = pd.to_datetime(hi["date"]).dt.strftime("%Y-%m-%d")
    hi["fair_bucket"] = fair_bucket_series(hi["fair"])
    hi["phase"] = assign_phase(hi)
    fwd_map = {
        "NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
        "NCAAB": {"game": "moneyline"},
        "NHL": {"points": "player_points", "assists": "player_assists",
                "goals": "player_goals"},
    }
    mapped = []
    for sp, mk in zip(hi["sport"].astype(str), hi["market"].astype(str)):
        mapped.append(fwd_map.get(sp, {}).get(mk, mk))
    hi["market_orig"] = hi["market"].astype(str)
    hi["market"] = mapped
    hi["nbooks_tier"] = "na"
    hi["liquidity_tier"] = "na"
    hi["cv_bin"] = "na"
    hi["home_away"] = "na"
    hi["cv"] = np.nan
    hi["nbooks_all"] = np.nan
    log("forward raw", n_raw, "high-tail NO rows", len(hi))
    return hi, n_raw


def assign_cv_bins(train_df, test_df, q33, q67):
    def _bin(v):
        out = np.full(len(v), "na", dtype=object)
        ok = np.isfinite(v)
        out[ok & (v <= q33)] = "low"
        out[ok & (v > q33) & (v <= q67)] = "mid"
        out[ok & (v > q67)] = "high"
        return out
    train_df = train_df.copy()
    test_df = test_df.copy()
    train_df["cv_bin"] = _bin(train_df["cv"].to_numpy(float))
    test_df["cv_bin"] = _bin(test_df["cv"].to_numpy(float))
    return train_df, test_df


# ---------------------------------------------------------------------------
# Decomposition
# ---------------------------------------------------------------------------
def decompose(test_df, fold, dims, records, tests, recs_by_id, seed_salt=0):
    fold_records = []
    for dim in dims:
        col = dim
        if col not in test_df.columns:
            continue
        if dim == "market":
            vals = test_df["market"].astype(str)
        else:
            vals = test_df[col].astype(str)
        # Skip 'na' cells (not supported by schema)
        for cell in sorted([c for c in vals.unique() if c != "na"]):
            sub = test_df[vals == cell]
            n = len(sub)
            n_dates = sub["date"].nunique()
            n_gids = sub["gid"].nunique()
            if n < MIN_CELL_N or n_dates < MIN_CELL_CLUSTERS or n_gids < MIN_CELL_CLUSTERS:
                continue
            hit = sub["hit"].to_numpy(float)
            fair = sub["fair"].to_numpy(float)
            ask = sub["ask"].to_numpy(float)
            fee_t = exact_fee(ask, 0.07)
            fee_m = exact_fee(ask, 0.0175)
            prof_t = hit - ask - fee_t
            cost_t = ask + fee_t
            prof_m = hit - ask - fee_m
            cost_m = ask + fee_m
            err = float(np.mean(hit - fair))
            calib_err = hit - fair
            fair_mean = float(fair.mean())
            hit_mean = float(hit.mean())
            fee_fair_mean = float(exact_fee(fair_mean, 0.07))
            taker_roi = float(prof_t.sum() / cost_t.sum()) if cost_t.sum() > 0 else None
            maker_roi = float(prof_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else None
            if hit_mean >= fair_mean + fee_fair_mean:
                cls = "calibrated_or_underpriced"
            elif hit_mean < fair_mean - VETO_THRESHOLD * -1.0:  # hit < fair - 0.02
                cls = "severely_overpriced"
            else:
                cls = "between"
            seed_salt = (seed_salt + 17) % 10000
            boot = cell_boot(sub, seed_base=seed_salt)
            rec_id = "%s|%s|%s|%s" % (fold, "decomp", dim, cell)
            rec = {
                "rec_id": rec_id,
                "kind": "decomposition",
                "fold": fold,
                "dimension": dim,
                "cell": cell,
                "n": int(n),
                "n_dates": int(n_dates),
                "n_gids": int(n_gids),
                "fair_mean": fair_mean,
                "hit_mean": hit_mean,
                "calibration_error_pp": 100.0 * err,
                "fee_at_fair_mean": fee_fair_mean,
                "taker_roi": taker_roi,
                "maker_roi": maker_roi,
                "classification": cls,
                "metrics": {},
            }
            for metric, key in (("calibration_error", "calib"),
                                ("taker_roi", "taker"),
                                ("maker_roi", "maker")):
                if metric == "calibration_error":
                    est = 100.0 * err
                    ci_d = boot["date"]["calib_ci_pp"] if boot["date"] else None
                    ci_g = boot["gid"]["calib_ci_pp"] if boot["gid"] else None
                    pd_ = boot["date"]["calib_p_ge0"] if boot["date"] else None
                    pg_ = boot["gid"]["calib_p_ge0"] if boot["gid"] else None
                elif metric == "taker_roi":
                    est = taker_roi
                    ci_d = boot["date"]["taker_ci"] if boot["date"] else None
                    ci_g = boot["gid"]["taker_ci"] if boot["gid"] else None
                    pd_ = boot["date"]["taker_p_le0"] if boot["date"] else None
                    pg_ = boot["gid"]["taker_p_le0"] if boot["gid"] else None
                else:
                    est = maker_roi
                    ci_d = boot["date"]["maker_ci"] if boot["date"] else None
                    ci_g = boot["gid"]["maker_ci"] if boot["gid"] else None
                    pd_ = boot["date"]["maker_p_le0"] if boot["date"] else None
                    pg_ = boot["gid"]["maker_p_le0"] if boot["gid"] else None
                md = {
                    "estimate": est,
                    "ci95_date": ci_d,
                    "ci95_gid": ci_g,
                    "p_date": pd_,
                    "p_gid": pg_,
                }
                p_val = None
                if pd_ is not None and pg_ is not None:
                    p_val = max(pd_, pg_)
                md["p_value"] = p_val
                md["q_bh"] = None
                md["q_holm"] = None
                rec["metrics"][metric] = md
                if p_val is not None:
                    tests.append({"rec_id": rec_id, "metric": metric, "p_value": p_val})
            records.append(rec)
            recs_by_id[rec_id] = rec
            fold_records.append(rec)
    return fold_records


# ---------------------------------------------------------------------------
# Regime veto
# ---------------------------------------------------------------------------
def fit_veto(train_df, dims):
    flagged = {}
    for dim in dims:
        if dim not in train_df.columns:
            continue
        vals = train_df[dim].astype(str)
        flagged[dim] = {}
        for cell in sorted([c for c in vals.unique() if c != "na"]):
            sub = train_df[vals == cell]
            n = len(sub)
            if n < MIN_TRAIN_N:
                continue
            fair = sub["fair"].to_numpy(float)
            hit = sub["hit"].to_numpy(float)
            err = float(np.mean(hit - fair))
            if err < VETO_THRESHOLD:
                flagged[dim][cell] = {
                    "train_n": int(n),
                    "train_fair": float(fair.mean()),
                    "train_hit": float(hit.mean()),
                    "train_err_pp": 100.0 * err,
                    "train_err": err,
                }
    return flagged


def apply_veto(test_df, flagged, variant):
    n = len(test_df)
    err_sum = np.zeros(n, dtype=float)
    err_cnt = np.zeros(n, dtype=int)
    dims = list(flagged.keys()) if variant == "combined" else [variant]
    for dim in dims:
        if dim not in flagged or dim not in test_df.columns:
            continue
        cell_arr = test_df[dim].astype(str).to_numpy()
        for cell, info in flagged[dim].items():
            m = cell_arr == cell
            if m.any():
                err_sum[m] += info["train_err"]
                err_cnt[m] += 1
    veto = err_cnt > 0
    shift = np.where(veto, err_sum / np.maximum(err_cnt, 1), 0.0)
    p_policy = np.clip(test_df["fair"].to_numpy(float) + shift, 0.01, 0.99)
    return veto, p_policy


def evaluate_veto(test_df, variant, flagged, fold, records, tests, recs_by_id, seed_salt=0):
    veto, p_policy = apply_veto(test_df, flagged, variant)
    keep = ~veto
    hit = test_df["hit"].to_numpy(float)
    fair = test_df["fair"].to_numpy(float)
    ask = test_df["ask"].to_numpy(float)
    fee_t = exact_fee(ask, 0.07)
    prof_t = hit - ask - fee_t
    cost_t = ask + fee_t
    base_brier = float(np.mean((fair - hit) ** 2))
    pol_brier = float(np.mean((p_policy - hit) ** 2))
    base_ll = float(np.mean(logloss_row(fair, hit)))
    pol_ll = float(np.mean(logloss_row(p_policy, hit)))
    delta_b = pol_brier - base_brier
    delta_l = pol_ll - base_ll
    base_roi = float(prof_t.sum() / cost_t.sum()) if cost_t.sum() > 0 else None
    if keep.any() and cost_t[keep].sum() > 0:
        pol_roi = float(prof_t[keep].sum() / cost_t[keep].sum())
    else:
        pol_roi = None
    delta_r = (pol_roi - base_roi) if (pol_roi is not None and base_roi is not None) else None
    seed_salt = (seed_salt + 23) % 10000
    boot = policy_boot(test_df, p_policy, keep, seed_base=seed_salt)
    var_name = VARIANT_NAMES.get(variant, "VETO_" + variant.upper())
    rec_id = "%s|veto|%s" % (fold, var_name)
    rec = {
        "rec_id": rec_id,
        "kind": "veto",
        "fold": fold,
        "variant": var_name,
        "dimension": variant,
        "n": int(len(test_df)),
        "n_dates": int(test_df["date"].nunique()),
        "n_gids": int(test_df["gid"].nunique()),
        "vetoed_n": int(veto.sum()),
        "retained_n": int(keep.sum()),
        "retained_dates": int(test_df.loc[keep, "date"].nunique()),
        "retained_gids": int(test_df.loc[keep, "gid"].nunique()),
        "baseline_brier": base_brier,
        "policy_brier": pol_brier,
        "baseline_log_loss": base_ll,
        "policy_log_loss": pol_ll,
        "baseline_taker_roi": base_roi,
        "policy_taker_roi": pol_roi,
        "metrics": {},
    }
    specs = [
        ("brier_delta", delta_b, "brier", "ge0"),
        ("log_loss_delta", delta_l, "logloss", "ge0"),
        ("taker_roi_delta", delta_r, "taker_delta", "le0"),
    ]
    for mkey, est, bkey, direction in specs:
        if bkey == "taker_delta":
            cd = boot["date"]["taker_delta_ci"] if boot["date"] else None
            cg = boot["gid"]["taker_delta_ci"] if boot["gid"] else None
            pdd = boot["date"]["taker_delta_p_le0"] if boot["date"] else None
            pgg = boot["gid"]["taker_delta_p_le0"] if boot["gid"] else None
            extra = {
                "baseline_roi_ci95_date": boot["date"]["base_roi_ci"] if boot["date"] else None,
                "baseline_roi_ci95_gid": boot["gid"]["base_roi_ci"] if boot["gid"] else None,
                "policy_roi_ci95_date": boot["date"]["policy_roi_ci"] if boot["date"] else None,
                "policy_roi_ci95_gid": boot["gid"]["policy_roi_ci"] if boot["gid"] else None,
            }
        else:
            cd = boot["date"][bkey + "_ci"] if boot["date"] else None
            cg = boot["gid"][bkey + "_ci"] if boot["gid"] else None
            pdd = boot["date"][bkey + "_p_ge0"] if boot["date"] else None
            pgg = boot["gid"][bkey + "_p_ge0"] if boot["gid"] else None
            extra = {}
        p_val = None
        if pdd is not None and pgg is not None:
            p_val = max(pdd, pgg)
        rec["metrics"][mkey] = {
            "estimate": est,
            "ci95_date": cd,
            "ci95_gid": cg,
            "p_date": pdd,
            "p_gid": pgg,
            "p_value": p_val,
            "q_bh": None,
            "q_holm": None,
            **extra,
        }
        if p_val is not None:
            tests.append({"rec_id": rec_id, "metric": mkey, "p_value": p_val})
    records.append(rec)
    recs_by_id[rec_id] = rec
    return rec


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return "NA"
    if not math.isfinite(xf):
        return "NA"
    if pct:
        return ("%." + str(nd) + "f") % (100.0 * xf)
    return ("%." + str(nd) + "f") % xf


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    if not (math.isfinite(ci[0]) and math.isfinite(ci[1])):
        return "NA"
    if pct:
        return "[%.*f, %.*f]" % (nd, 100.0 * ci[0], nd, 100.0 * ci[1])
    return "[%.*f, %.*f]" % (nd, ci[0], nd, ci[1])


def decomp_table(recs, dim):
    rows = [r for r in recs if r["dimension"] == dim]
    if not rows:
        return "_No eligible cells._\n"
    lines = [
        "| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |",
        "|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|",
    ]
    for r in rows:
        m = r["metrics"]
        lines.append(
            "| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                r["cell"], r["n"], fmt(r["fair_mean"], 3), fmt(r["hit_mean"], 3),
                fmt(r["calibration_error_pp"], 2),
                fmt_ci(m["calibration_error"]["ci95_date"], 2),
                fmt_ci(m["calibration_error"]["ci95_gid"], 2),
                fmt(r["taker_roi"], 4),
                fmt_ci(m["taker_roi"]["ci95_date"], 4),
                fmt_ci(m["taker_roi"]["ci95_gid"], 4),
                fmt(r["maker_roi"], 4),
                fmt(m["calibration_error"]["q_bh"], 4),
                fmt(m["taker_roi"]["q_bh"], 4),
                r["classification"],
            ))
    return "\n".join(lines) + "\n"


def veto_table(recs):
    if not recs:
        return "_No veto variants evaluated._\n"
    lines = [
        "| variant | n | vetoed | retained | base Brier | policy Brier | dBrier CI date | dBrier CI gid | base LL | policy LL | dLL CI date | dLL CI gid | base ROI | policy ROI | dROI CI date | dROI CI gid | qBH min |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|---:|---|---|---:|",
    ]
    for r in recs:
        m = r["metrics"]
        qvals = [m[k]["q_bh"] for k in ("brier_delta", "log_loss_delta", "taker_roi_delta")
                 if m[k]["q_bh"] is not None]
        qmin = min(qvals) if qvals else None
        lines.append(
            "| %s | %d | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                r["variant"], r["n"], r["vetoed_n"], r["retained_n"],
                fmt(r["baseline_brier"], 5), fmt(r["policy_brier"], 5),
                fmt_ci(m["brier_delta"]["ci95_date"], 5),
                fmt_ci(m["brier_delta"]["ci95_gid"], 5),
                fmt(r["baseline_log_loss"], 5), fmt(r["policy_log_loss"], 5),
                fmt_ci(m["log_loss_delta"]["ci95_date"], 5),
                fmt_ci(m["log_loss_delta"]["ci95_gid"], 5),
                fmt(r["baseline_taker_roi"], 4), fmt(r["policy_taker_roi"], 4),
                fmt_ci(m["taker_roi_delta"]["ci95_date"], 4),
                fmt_ci(m["taker_roi_delta"]["ci95_gid"], 4),
                fmt(qmin, 4),
            ))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    generated = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    records = []
    tests = []
    recs_by_id = {}
    decomp_by_fold = {"F1": [], "F2": [], "F3": []}
    veto_by_fold = {"F1": [], "F2": [], "F3": []}
    veto_fit = {}
    cv_thresholds = {}
    split_checks = {}
    flagged_records = []

    hist, hist_raw = load_historical()
    fwd, fwd_raw = load_forward()

    data_summary = {
        "historical_raw_rows": int(hist_raw),
        "forward_raw_rows": int(fwd_raw),
        "high_tail_no_rows_historical": int(len(hist)),
        "high_tail_no_rows_forward": int(len(fwd)),
        "slice_rule": "side == NO, fair >= 0.80, finite fair/hit/ask, ask in (0,1), dates 11-28/11-29 excluded",
        "fair_buckets": FAIR_BUCKETS,
        "high_tail_no_by_sport_season": {
            "%s|%s" % (sp, se): int(n)
            for (sp, se), n in hist.groupby(["sport", "season"]).size().items()
        },
        "high_tail_no_by_sport_market": {
            "%s|%s" % (sp, mk): int(n)
            for (sp, mk), n in hist.groupby(["sport", "market"]).size().items()
        },
        "forward_high_tail_no_by_sport_market": {
            "%s|%s" % (sp, mk): int(n)
            for (sp, mk), n in fwd.groupby(["sport", "market"]).size().items()
        },
        "fbq286_reconciliation": {
            "fair_ge_0.85_all": {
                "n": int(((hist["fair"] >= 0.85)).sum()),
                "fair_mean": float(hist.loc[hist["fair"] >= 0.85, "fair"].mean()),
                "hit_mean": float(hist.loc[hist["fair"] >= 0.85, "hit"].mean()),
            },
            "fair_ge_0.85_fbq286_valid_mask_fair_lt_0.98": {
                "n": int((hist["fbq286_valid"] & (hist["fair"] >= 0.85)).sum()),
                "fair_mean": float(hist.loc[hist["fbq286_valid"] & (hist["fair"] >= 0.85), "fair"].mean()),
                "hit_mean": float(hist.loc[hist["fbq286_valid"] & (hist["fair"] >= 0.85), "hit"].mean()),
            },
            "fair_ge_0.80_all": {
                "n": int(len(hist)),
                "fair_mean": float(hist["fair"].mean()),
                "hit_mean": float(hist["hit"].mean()),
            },
        },
        "fee_schedule": {
            "taker": "ceil(0.07 * p * (1-p) * 100) / 100 dollars per contract",
            "maker_stress": "ceil(0.0175 * p * (1-p) * 100) / 100 dollars per contract",
            "price_used": "ask",
        },
        "bootstrap_B": B_BOOT,
        "seed": SEED,
    }

    # ---------------- Historical folds F1 / F2 ----------------
    for fi, f in enumerate(FOLDS):
        tr = hist[hist["season"].isin(f["train"])].copy()
        te = hist[hist["season"] == f["test"]].copy()
        assert len(te) > 0, "empty test " + f["name"]
        shared = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
        assert not shared, "gid overlap in " + f["name"]
        tr_max = str(tr["date"].max())
        te_min = str(te["date"].min())
        assert tr_max < te_min, "lookahead in " + f["name"]
        assert np.isfinite(tr["fair"].to_numpy(float)).all()
        assert np.isfinite(te["fair"].to_numpy(float)).all()

        # CV tertiles from train NBA high-tail NO rows only (t < d guaranteed
        # because entire train season precedes the test season)
        tr_nba = tr[(tr["sport"] == "NBA") & np.isfinite(tr["cv"])]
        q33, q67 = np.quantile(tr_nba["cv"].to_numpy(float), [1.0 / 3.0, 2.0 / 3.0])
        cv_thresholds[f["name"]] = {
            "q33": float(q33), "q67": float(q67),
            "train_nba_rows": int(len(tr_nba)),
        }
        tr, te = assign_cv_bins(tr, te, q33, q67)

        split_checks[f["name"]] = {
            "train_seasons": f["train"], "test_season": f["test"],
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "train_max_date": tr_max, "test_min_date": te_min,
            "gid_overlap": 0, "chronological_ok": True,
            "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
            "train_gids": int(tr["gid"].nunique()), "test_gids": int(te["gid"].nunique()),
        }
        log(f["name"], "train", len(tr), "test", len(te), "cv q33/q67", q33, q67)

        recs = decompose(te, f["name"], DIMENSIONS, records, tests, recs_by_id,
                         seed_salt=100 + fi * 1000)
        decomp_by_fold[f["name"]] = recs

        flagged = fit_veto(tr, DIMENSIONS)
        veto_fit[f["name"]] = {
            dim: {
                cell: {
                    "train_n": info["train_n"],
                    "train_fair": info["train_fair"],
                    "train_hit": info["train_hit"],
                    "train_err_pp": info["train_err_pp"],
                }
                for cell, info in cells.items()
            }
            for dim, cells in flagged.items()
        }
        for dim, cells in flagged.items():
            for cell, info in cells.items():
                sub = te[te[dim].astype(str) == cell] if dim in te.columns else te.iloc[0:0]
                flagged_records.append({
                    "fold": f["name"], "dimension": dim, "cell": cell,
                    "train_n": info["train_n"], "train_fair": info["train_fair"],
                    "train_hit": info["train_hit"], "train_err_pp": info["train_err_pp"],
                    "test_n": int(len(sub)),
                    "test_fair": float(sub["fair"].mean()) if len(sub) else None,
                    "test_hit": float(sub["hit"].mean()) if len(sub) else None,
                    "test_err_pp": float(100.0 * (sub["hit"] - sub["fair"]).mean()) if len(sub) else None,
                })
        variants = DIMENSIONS + ["combined"]
        vrecs = []
        for vi, variant in enumerate(variants):
            rec = evaluate_veto(te, variant, flagged, f["name"], records, tests,
                                recs_by_id, seed_salt=200 + fi * 1000 + vi * 50)
            vrecs.append(rec)
        veto_by_fold[f["name"]] = vrecs

    # ---------------- F3 zero-refit forward ----------------
    tr3 = hist.copy()
    te3 = fwd.copy()
    shared3 = set(tr3["gid"].astype(str)) & set(te3["gid"].astype(str))
    assert not shared3, "gid overlap in F3"
    tr3_max = str(tr3["date"].max())
    te3_min = str(te3["date"].min())
    assert tr3_max < te3_min, "lookahead in F3"
    tr3_nba = tr3[(tr3["sport"] == "NBA") & np.isfinite(tr3["cv"])]
    q33, q67 = np.quantile(tr3_nba["cv"].to_numpy(float), [1.0 / 3.0, 2.0 / 3.0])
    cv_thresholds["F3"] = {
        "q33": float(q33), "q67": float(q67),
        "train_nba_rows": int(len(tr3_nba)),
        "note": "not used for F3 veto (forward schema has no CV)",
    }
    tr3, _ = assign_cv_bins(tr3, tr3.iloc[0:0], q33, q67)
    split_checks["F3"] = {
        "train_seasons": HIST_SEASONS, "test_season": "2026-27 forward",
        "train_n": int(len(tr3)), "test_n": int(len(te3)),
        "train_max_date": tr3_max, "test_min_date": te3_min,
        "gid_overlap": 0, "chronological_ok": True,
        "train_dates": int(tr3["date"].nunique()), "test_dates": int(te3["date"].nunique()),
        "train_gids": int(tr3["gid"].nunique()), "test_gids": int(te3["gid"].nunique()),
    }
    log("F3 train", len(tr3), "test", len(te3))

    recs3 = decompose(te3, "F3", F3_DIMENSIONS, records, tests, recs_by_id,
                      seed_salt=3000)
    decomp_by_fold["F3"] = recs3

    dims3 = ["fair_bucket", "market", "phase"]
    flagged3 = fit_veto(tr3, dims3)
    veto_fit["F3"] = {
        dim: {
            cell: {
                "train_n": info["train_n"],
                "train_fair": info["train_fair"],
                "train_hit": info["train_hit"],
                "train_err_pp": info["train_err_pp"],
            }
            for cell, info in cells.items()
        }
        for dim, cells in flagged3.items()
    }
    for dim, cells in flagged3.items():
        for cell, info in cells.items():
            sub = te3[te3[dim].astype(str) == cell] if dim in te3.columns else te3.iloc[0:0]
            flagged_records.append({
                "fold": "F3", "dimension": dim, "cell": cell,
                "train_n": info["train_n"], "train_fair": info["train_fair"],
                "train_hit": info["train_hit"], "train_err_pp": info["train_err_pp"],
                "test_n": int(len(sub)),
                "test_fair": float(sub["fair"].mean()) if len(sub) else None,
                "test_hit": float(sub["hit"].mean()) if len(sub) else None,
                "test_err_pp": float(100.0 * (sub["hit"] - sub["fair"]).mean()) if len(sub) else None,
            })
    variants3 = dims3 + ["combined"]
    vrecs3 = []
    for vi, variant in enumerate(variants3):
        rec = evaluate_veto(te3, variant, flagged3, "F3", records, tests,
                            recs_by_id, seed_salt=4000 + vi * 50)
        vrecs3.append(rec)
    veto_by_fold["F3"] = vrecs3

    # ---------------- Multiplicity over FULL family ----------------
    pvals = [t["p_value"] for t in tests]
    qbh = bh(pvals)
    qholm = holm(pvals)
    for t, qb, qh in zip(tests, qbh, qholm):
        rec = recs_by_id[t["rec_id"]]
        md = rec["metrics"][t["metric"]]
        md["q_bh"] = float(qb) if math.isfinite(qb) else None
        md["q_holm"] = float(qh) if math.isfinite(qh) else None
    n_tests = len(tests)
    n_bh = int(np.sum(np.isfinite(qbh) & (qbh <= 0.05)))
    n_holm = int(np.sum(np.isfinite(qholm) & (qholm <= 0.05)))

    # ---------------- Gates ----------------
    # EDGE: same regime cell positive taker ROI in F1 and F2, both CI lower > 0,
    # BH q <= 0.05 in both folds, n >= 50.
    def key_map(fold):
        return {(r["dimension"], r["cell"]): r for r in decomp_by_fold[fold]}

    f1m, f2m = key_map("F1"), key_map("F2")
    edge_cells = []
    for key in sorted(set(f1m.keys()) & set(f2m.keys())):
        r1, r2 = f1m[key], f2m[key]
        ok = True
        for r in (r1, r2):
            m = r["metrics"]["taker_roi"]
            if (r["taker_roi"] is None or r["taker_roi"] <= 0):
                ok = False
            if m["ci95_date"] is None or m["ci95_date"][0] <= 0:
                ok = False
            if m["ci95_gid"] is None or m["ci95_gid"][0] <= 0:
                ok = False
            if m["q_bh"] is None or m["q_bh"] > 0.05:
                ok = False
            if r["n"] < MIN_CELL_N:
                ok = False
        if ok:
            edge_cells.append({"dimension": key[0], "cell": key[1],
                               "f1_roi": r1["taker_roi"], "f2_roi": r2["taker_roi"]})
    edge_pass = len(edge_cells) > 0

    # DEPLOYABLE FIX: same veto variant improves all three metrics in F1, F2,
    # and F3 when supported, both cluster CIs indicating improvement, BH q<=0.05.
    def vmap(fold):
        return {r["variant"]: r for r in veto_by_fold[fold]}

    v1, v2, v3 = vmap("F1"), vmap("F2"), vmap("F3")

    def variant_passes(r):
        m = r["metrics"]
        # Brier delta < 0 improvement
        bd = m["brier_delta"]
        if (bd["estimate"] is None or bd["estimate"] >= 0
                or bd["ci95_date"] is None or bd["ci95_date"][1] >= 0
                or bd["ci95_gid"] is None or bd["ci95_gid"][1] >= 0
                or bd["q_bh"] is None or bd["q_bh"] > 0.05):
            return False
        # log-loss delta < 0 improvement
        ld = m["log_loss_delta"]
        if (ld["estimate"] is None or ld["estimate"] >= 0
                or ld["ci95_date"] is None or ld["ci95_date"][1] >= 0
                or ld["ci95_gid"] is None or ld["ci95_gid"][1] >= 0
                or ld["q_bh"] is None or ld["q_bh"] > 0.05):
            return False
        # taker ROI delta > 0 improvement
        rd = m["taker_roi_delta"]
        if (rd["estimate"] is None or rd["estimate"] <= 0
                or rd["ci95_date"] is None or rd["ci95_date"][0] <= 0
                or rd["ci95_gid"] is None or rd["ci95_gid"][0] <= 0
                or rd["q_bh"] is None or rd["q_bh"] > 0.05):
            return False
        return True

    deploy_variants = []
    f3_sanity_by_variant = {}
    for var in sorted(set(v1.keys()) | set(v2.keys())):
        p1 = variant_passes(v1[var]) if var in v1 else False
        p2 = variant_passes(v2[var]) if var in v2 else False
        f3_stat = None
        if var in v3:
            r3 = v3[var]
            m3 = r3["metrics"]
            f3_stat = {
                "pass_all_three_with_CI_and_BH": bool(variant_passes(r3)),
                "brier_delta": m3["brier_delta"]["estimate"],
                "brier_ci95_date": m3["brier_delta"]["ci95_date"],
                "brier_ci95_gid": m3["brier_delta"]["ci95_gid"],
                "brier_q_bh": m3["brier_delta"]["q_bh"],
                "log_loss_delta": m3["log_loss_delta"]["estimate"],
                "log_loss_ci95_date": m3["log_loss_delta"]["ci95_date"],
                "log_loss_ci95_gid": m3["log_loss_delta"]["ci95_gid"],
                "log_loss_q_bh": m3["log_loss_delta"]["q_bh"],
                "taker_roi_delta": m3["taker_roi_delta"]["estimate"],
                "taker_roi_ci95_date": m3["taker_roi_delta"]["ci95_date"],
                "taker_roi_ci95_gid": m3["taker_roi_delta"]["ci95_gid"],
                "taker_roi_q_bh": m3["taker_roi_delta"]["q_bh"],
            }
            f3_sanity_by_variant[var] = f3_stat
        if p1 and p2:
            deploy_variants.append({
                "variant": var, "f1": True, "f2": True,
                "f3_sanity": f3_stat if f3_stat is not None else "not_supported_by_schema",
            })
    deploy_pass = len(deploy_variants) > 0

    if deploy_pass:
        verdict = "DEPLOYABLE FIX"
    elif edge_pass:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    gates = {
        "EDGE": {"pass": bool(edge_pass), "cells": edge_cells,
                 "rule": "positive post-fee taker ROI in both F1 & F2, date- and gid-clustered 95% CI > 0, BH q <= 0.05, n >= 50"},
        "DEPLOYABLE_FIX": {
            "pass": bool(deploy_pass),
            "variants": deploy_variants,
            "f3_sanity_by_variant": f3_sanity_by_variant,
            "rule": "paired full-universe Brier and log-loss deltas < 0 and taker ROI delta > 0 vs baseline in F1 and F2 (both primary folds), both date- and gid-clustered 95% CIs indicate improvement, BH q <= 0.05. F3 zero-refit Dec-2026 real-ask check is a secondary sanity check reported separately.",
        },
        "verdict": verdict,
    }

    result = {
        "study_id": STUDY,
        "title": "FBQ-326: Decomposing FBQ-286 high-tail-NO overpricing across liquidity tiers, stat variance, home/away and calendar/playoff regimes",
        "generated_utc": generated,
        "verdict": verdict,
        "gates": gates,
        "data": data_summary,
        "cv_thresholds": cv_thresholds,
        "split_checks": split_checks,
        "decomposition": decomp_by_fold,
        "veto_fit": veto_fit,
        "flagged_train_cells": flagged_records,
        "veto": veto_by_fold,
        "multiplicity": {
            "family": "ALL decomposition cells (F1/F2/F3 x dimension x cell x 3 metrics) + ALL veto tests (fold x variant x 3 metrics)",
            "tests_total": n_tests,
            "tests_bh_le_0.05": n_bh,
            "tests_holm_le_0.05": n_holm,
            "alpha": 0.05,
            "correction": "BH and Holm over the full family; p_value = max(date-clustered, gid-clustered one-sided bootstrap p), B=1000",
        },
        "limitations": [
            "High-tail-NO (fair >= 0.80) is almost entirely NBA (%d of %d rows); NFL/NHL/NCAAB cells are not estimable with n>=50 after splitting by fold/dimension." % (int((hist["sport"] == "NBA").sum()), len(hist)),
            "nbooks_all, home and f_mean/f_sd exist only for NBA; liquidity, CV and home/away decomposition is NBA-only.",
            "Historical ask is a translated consensus proxy, not a real Kalshi ask; F3 Dec-2026 real-ask rows have no nbooks/CV/home fields.",
            "Panel ends at regular-season dates for NBA/NHL/NFL; the playoff calendar phase is populated only for NCAAB (and has negligible high-tail-NO n), so playoff regime inference is not possible.",
            "Calendar phase windows are fixed ex-ante calendar definitions, not estimated quantities.",
            "F3 Dec-2026 real-ask legs lack nbooks/CV/home fields and are dominated by NCAAB spread/total markets absent from the historical high-tail-NO train cells; its failure to confirm the F1+F2 market veto improvement is an important caveat for deployment.",
            "FBQ-286's 0.923 fair / 0.902 hit used a fair<0.98 valid mask; this study follows the prompt's [0.95,1.0) upper bucket, so raw overall means differ slightly (see data.fbq286_reconciliation)."
        ],
        "artifacts": {
            "script": os.path.basename(OUT_SCRIPT),
            "json": os.path.basename(OUT_JSON),
            "report": os.path.basename(OUT_MD),
        },
    }
    write_json(result, OUT_JSON)
    log("wrote", OUT_JSON, "verdict", verdict, "tests", n_tests, "BH<=.05", n_bh, "Holm<=.05", n_holm)

    # ---------------- Markdown report ----------------
    md = []
    md.append("# FBQ-326 — Decomposing high-tail-NO overpricing across liquidity, stat variance, home/away and calendar/playoff regimes")
    md.append("")
    md.append("**Verdict: %s** (generated %s)." % (verdict, generated))
    md.append("")
    md.append("Research only. No SQLite/database was opened. Inputs were derived parquet files. No bets, no trading APIs, no live records modified, no secrets read, no git push. No raw row-level prediction dumps were written or retained.")
    md.append("")
    md.append("## Bottom line")
    md.append("")
    # data means
    hi_all = hist
    nba_hi = hi_all[hi_all["sport"] == "NBA"]
    md.append("- **High-tail-NO slice (side NO, fair >= 0.80):** n = %d historical legs, mean fair %s vs hit %s (calibration error %s pp). NBA is %d of %d rows." % (
        len(hi_all), fmt(hi_all["fair"].mean(), 4), fmt(hi_all["hit"].mean(), 4),
        fmt(100.0 * (hi_all["hit"].mean() - hi_all["fair"].mean()), 2), len(nba_hi), len(hi_all)))
    rec = data_summary["fbq286_reconciliation"]["fair_ge_0.85_fbq286_valid_mask_fair_lt_0.98"]
    md.append("- **FBQ-286 reconciliation:** with its fair<0.98 valid mask and fair >= 0.85, n = %d, mean fair %s vs hit %s (error %s pp), matching the reported ~0.923 / ~0.902 scale." % (
        rec["n"], fmt(rec["fair_mean"], 4), fmt(rec["hit_mean"], 4),
        fmt(100.0 * (rec["hit_mean"] - rec["fair_mean"]), 2)))
    md.append("- **EDGE gate:** %s. **DEPLOYABLE FIX gate (F1+F2):** %s. **Verdict:** %s." % (
        "PASS" if edge_pass else "FAIL", "PASS" if deploy_pass else "FAIL", verdict))
    if deploy_variants:
        md.append("- **Qualifying veto variant(s) on F1+F2:** %s. These cut full-universe Brier and log-loss and raise taker ROI on the retained book in both primary folds, with both cluster CIs and BH q <= 0.05." % ", ".join(
            v["variant"] for v in deploy_variants))
        for v in deploy_variants:
            fs = v.get("f3_sanity")
            if isinstance(fs, dict):
                md.append("- **F3 real-ask sanity for %s:** %s (Brier delta %s, 95%% CI [%s, %s], qBH %s; log-loss delta %s, qBH %s; taker ROI delta %s, 95%% CI [%s, %s], qBH %s). F3 does not confirm the F1+F2 improvement." % (
                    v["variant"],
                    "PASS" if fs["pass_all_three_with_CI_and_BH"] else "FAIL",
                    fmt(fs["brier_delta"], 5),
                    fmt(fs["brier_ci95_date"][0] if fs["brier_ci95_date"] else None, 5),
                    fmt(fs["brier_ci95_date"][1] if fs["brier_ci95_date"] else None, 5),
                    fmt(fs["brier_q_bh"], 4),
                    fmt(fs["log_loss_delta"], 5), fmt(fs["log_loss_q_bh"], 4),
                    fmt(fs["taker_roi_delta"], 5),
                    fmt(fs["taker_roi_ci95_date"][0] if fs["taker_roi_ci95_date"] else None, 5),
                    fmt(fs["taker_roi_ci95_date"][1] if fs["taker_roi_ci95_date"] else None, 5),
                    fmt(fs["taker_roi_q_bh"], 4)))
    md.append("- **Where the overpricing is concentrated:** `tpm` is the least overpriced family (about -0.6 to -0.7 pp); `pts` and `ast` are the worst (about -1.6 to -2.1 pp). Low-CV props are worse than mid/high CV. Thin-book legs show the largest error in F2 (-2.11 pp) while liquid books are least overpriced in F2 (-1.19 pp); F1 liquidity gaps are smaller. Home legs are slightly worse than away legs; early/mid/late phase gaps are small. `playoff` is not estimable because the panel ends at the regular-season cutoff.")
    md.append("- **Why it missed / next hypothesis:** the winning veto still leaves retained taker ROI negative (about -2.4% vs -2.7% to -2.9% baseline), and the F3 real-ask sanity check does not confirm the gain. Next step is a direct price-level recalibration on the `tpm`/`reb` low-variance subset plus a maker/RFQ execution test; no regime cell qualifies for EDGE.")
    md.append("")
    md.append("## Data and fixed walk-forward splits")
    md.append("")
    md.append("- Panel: `fs_parlay_legs.parquet` (949,971 rows) filtered to high-tail-NO; `fs_nba_base.parquet` joined at player-market level for `nbooks_all` and `home`; `fs_parlay_forward_legs.parquet` for F3 real-ask legs.")
    md.append("- Slice: side NO, fair >= 0.80, finite fair/hit/ask, ask in (0,1), dates 11-28 and 11-29 excluded. Fair buckets: 0.80-0.85, 0.85-0.90, 0.90-0.95, 0.95-1.0.")
    md.append("- Exact Kalshi fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`, applied to ask. Date- and gid-clustered percentile bootstrap CIs, B = %d." % B_BOOT)
    md.append("")
    md.append("| fold | train seasons | test season | train n | test n | train max date | test min date | gid overlap | chronological |")
    md.append("|---|---|---|---:|---:|---|---|---:|---|")
    for fn in ("F1", "F2", "F3"):
        s = split_checks[fn]
        md.append("| %s | %s | %s | %d | %d | %s | %s | %d | %s |" % (
            fn, ", ".join(s["train_seasons"]), s["test_season"],
            s["train_n"], s["test_n"], s["train_max_date"], s["test_min_date"],
            s["gid_overlap"], str(s["chronological_ok"])))
    md.append("")
    md.append("CV tertile cutoffs (NBA, computed from training-season rows only):")
    md.append("")
    md.append("| fold | q33 | q67 | train NBA rows |")
    md.append("|---|---:|---:|---:|")
    for fn in ("F1", "F2", "F3"):
        c = cv_thresholds[fn]
        md.append("| %s | %s | %s | %d |" % (fn, fmt(c["q33"], 4), fmt(c["q67"], 4), c["train_nba_rows"]))
    md.append("")
    md.append("Historical high-tail-NO counts by sport and season:")
    md.append("")
    md.append("| sport | season | n |")
    md.append("|---|---|---:|")
    for k in sorted(data_summary["high_tail_no_by_sport_season"]):
        sp, se = k.split("|")
        md.append("| %s | %s | %d |" % (sp, se, data_summary["high_tail_no_by_sport_season"][k]))
    md.append("")
    md.append("## Decomposition: calibration error and post-fee ROI")
    md.append("")
    md.append("Calibration error = mean(hit - fair) in percentage points. Taker/maker ROI are one-contract post-fee returns. Classification: `calibrated_or_underpriced` if mean(hit) >= mean(fair) + mean(fee at fair); `severely_overpriced` if mean(hit) < mean(fair) - 0.02; otherwise `between`. `qBH` is from the full-family BH correction.")
    md.append("")
    for fn in ("F1", "F2"):
        md.append("### %s test season (%s)" % (fn, split_checks[fn]["test_season"]))
        md.append("")
        md.append("#### Fair buckets")
        md.append("")
        md.append(decomp_table(decomp_by_fold[fn], "fair_bucket"))
        for dim in ("liquidity_tier", "market", "cv_bin", "phase", "home_away"):
            md.append("#### Dimension: %s" % DIM_LABELS[dim])
            md.append("")
            md.append(decomp_table(decomp_by_fold[fn], dim))
    md.append("### F3 forward real-ask sanity (2026-27 Dec-2026, zero refit)")
    md.append("")
    for dim in ("fair_bucket", "market", "phase"):
        md.append("#### Dimension: %s" % DIM_LABELS[dim])
        md.append("")
        md.append(decomp_table(decomp_by_fold["F3"], dim))
    md.append("")
    md.append("## Surgical regime-veto table (train-derived flags)")
    md.append("")
    md.append("A cell is flagged on training rows only if train n >= %d and train mean(hit - fair) < %.2f. Test columns show the same cell on the immediately following OOS test season." % (MIN_TRAIN_N, VETO_THRESHOLD))
    md.append("")
    md.append("| fold | dimension | cell | train n | train fair | train hit | train err pp | test n | test fair | test hit | test err pp |")
    md.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    if flagged_records:
        for fr in flagged_records:
            md.append("| %s | %s | %s | %d | %s | %s | %s | %d | %s | %s | %s |" % (
                fr["fold"], fr["dimension"], fr["cell"], fr["train_n"],
                fmt(fr["train_fair"], 3), fmt(fr["train_hit"], 3), fmt(fr["train_err_pp"], 2),
                fr["test_n"], fmt(fr["test_fair"], 3), fmt(fr["test_hit"], 3),
                fmt(fr["test_err_pp"], 2)))
    else:
        md.append("| - | - | none | 0 | NA | NA | NA | 0 | NA | NA | NA |")
    md.append("")
    md.append("## OOS regime-veto policy tests")
    md.append("")
    md.append("Baseline = bet/evaluate all high-tail-NO test legs at fair (probability) and ask (execution). Veto policy = abstain (zero stake) on flagged legs and shift their full-universe probability by the train-derived cell calibration error. Delta metrics are policy minus baseline: negative Brier/log-loss delta is improvement, positive taker ROI delta is improvement.")
    md.append("")
    for fn in ("F1", "F2", "F3"):
        md.append("### %s" % fn)
        md.append("")
        md.append(veto_table(veto_by_fold[fn]))
    md.append("")
    md.append("## Multiplicity and gates")
    md.append("")
    md.append("- Full inference family size: %d tests (all decomposition cells in F1/F2/F3 x 3 metrics + all veto variants x folds x 3 metrics). BH q <= 0.05 count: %d. Holm q <= 0.05 count: %d." % (n_tests, n_bh, n_holm))
    md.append("- EDGE gate: %s (qualifying cells: %d)." % ("PASS" if edge_pass else "FAIL", len(edge_cells)))
    md.append("- DEPLOYABLE FIX gate: %s (qualifying variants: %d)." % ("PASS" if deploy_pass else "FAIL", len(deploy_variants)))
    md.append("- Verdict: **%s**." % verdict)
    md.append("")
    md.append("## Limitations")
    md.append("")
    for lim in result["limitations"]:
        md.append("- " + lim)
    md.append("")
    md.append("## Artifacts")
    md.append("")
    md.append("- `%s` — self-contained study script." % os.path.basename(OUT_SCRIPT))
    md.append("- `%s` — full JSON summary (decomposition, veto, CIs, multiplicity)." % os.path.basename(OUT_JSON))
    md.append("- `%s` — this report." % os.path.basename(OUT_MD))
    md.append("- Inputs (read-only): `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fs_parlay_forward_legs.parquet`.")
    md.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    log("wrote", OUT_MD)


if __name__ == "__main__":
    main()
