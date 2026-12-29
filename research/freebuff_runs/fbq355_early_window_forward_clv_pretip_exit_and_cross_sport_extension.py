#!/usr/bin/env python3
"""FBQ-355 - Early-Window (>4h / >12h) Genuine Forward-CLV: Pre-Tip Close
Cash-Out vs Hold-to-Settlement & Cross-Sport (NHL/NFL) Extension.

Parent studies: FBQ-325 (NBA early-window forward CLV vs price-matched placebo,
genuine in both folds, but F1 hold-to-settlement ROI CI included 0 because of
small gated n=105-140 and binary settlement variance), FBQ-306.

Two hypotheses tested with strictly read-only inputs:
  (1) Variance reduction: compare holding FBQ-325 early >12h / 4-12h gated
      maker entries to binary settlement vs exiting at the <45m pre-tip
      consensus snapshot. Exit models round-trip maker+maker and maker+taker
      fees plus 1c/2c/3c bid-ask spread stress. Does locking in forward CLV
      raise Sharpe and pass strict F1+F2 CI>0?
  (2) Power expansion & cross-sport port: sweep looser pre-registered gate
      thresholds on the FBQ-325 conformal gate (to lift F1 gated n from 105 to
      300-1000), and apply the exact same strict FBQ-325 conformal gate +
      early-window detector to NHL and NFL legs matched to odds_hist.db.

Pre-registration (fixed before outcome inspection; threshold grid calibrated on
gate-fire counts only, never on outcomes):
  * Read-only DB: file:/workspace/master-betting/data/odds_hist.db?mode=ro
    (prop_lines snapshots), fs_parlay_legs.parquet and scored prior parquets.
  * Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 ->
    test 2025-26. Strict chronological order and zero gid overlap asserted.
    Nov 28-29 excluded everywhere.
  * Entry: >12h and 4-12h windows, same snapshot selection as FBQ-325 (smallest
    time-to-tip inside each window). Exit mark: <45m snapshot (h < 0.75),
    smallest time-to-tip inside <45m.
  * Gate: FBQ-325 conformal one-sided abstain gate (pooled multi-sport CatBoost
    prior model, isotonic calibration, per sport|market|side conformal SE
    margin x 1.645). Strata: YES = gate fires, All = full exit-matched test
    universe.
  * Gate threshold sweep (NBA only, 5 pre-registered thresholds on
    edge_c = (p_iso - base_ask - taker_fee(base_ask))*100):
        strict    = p_iso - 1.645*margin - base_ask - taker_fee >= 0
        tau_0c    = edge_c >= 0c
        tau_m2c   = edge_c >= -2c
        tau_m4c   = edge_c >= -4c
        tau_m6c   = edge_c >= -6c
    Cross-sport NHL/NFL use strict only (exact same FBQ-325 detector).
  * Policies (8):
        hold_taker  = buy at base_ask, taker fee, hold to settlement
        hold_maker  = buy at base_ask, maker fee stress, hold to settlement
        exit_mm_sX  = maker entry, exit at <45m mid - Xc spread stress, maker
                      exit fee stress (X in {1,2,3})
        exit_mt_sX  = maker entry, exit at <45m mid - Xc spread stress, taker
                      exit fee
    Exact fees: taker ceil(0.07*p*(1-p)*100)/100; maker stress
    ceil(0.0175*p*(1-p)*100)/100.
  * Formal cells use the exit-snapshot-matched universe (same p_final-matched
    universe as FBQ-325) so hold and exit are compared on identical rows.
  * Sharpe (trade-level, sqrt-n scaled): mean(r)/std(r, ddof=1)*sqrt(n), where
    r = profit / entry_cost. Reported with cluster bootstrap 95% CIs.
  * CLV audit: gated vs price-matched placebo (nearest base_ask among non-gated
    in the same fold|sport|window|threshold), forward mark = <45m exit mid.
  * Multiplicity family (planned 1288 tests) = 2 folds x 2 clusterings (date,
    gid) x:
        NBA: 2 windows x 5 thresholds x (8 ROI YES + 8 YES-minus-All gate
             value + 6 exit-minus-hold paired) + 2 windows x 5 thresholds CLV
        NHL/NFL strict: 2 sports x 2 windows x (8 ROI YES + 8 YES-minus-All +
             6 exit-minus-hold) + 2 sports x 2 windows CLV
    BH and Holm over this full family only (estimable tests; missing cells
    reported).
  * EDGE: a cell has ROI > 0 in both F1 and F2, date- and gid-clustered 95% CI
    lower bounds > 0 in both folds, BH q <= 0.05 (both clusterings, both
    folds), n >= 50.
  * DEPLOYABLE FIX: gate-value diff (YES minus All, same sport/window/
    threshold/policy) > 0 in both folds, date- and gid-clustered 95% CI lower
    bounds > 0 in both folds, BH q <= 0.05 (both clusterings, both folds),
    n_gated >= 50. Exit-minus-hold paired diffs are diagnostics in the family
    and cannot trigger FIX.

Outputs: JSON summary, Markdown report, 5-line append to MASTER_FINDINGS.md.
No bets, no trading APIs, no credential/env reads, no raw prediction dumps, no
git commit/push.
"""
import json
import math
import os
import sqlite3
import time
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
DB = "/workspace/master-betting/data/odds_hist.db"
SEED = 20261223
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
P_LO, P_HI = 0.45, 0.80
SPORTS = ["NBA", "NHL", "NFL"]
ENTRY_WINDOWS = [">12h", "4-12h"]
FOLDS = [dict(name="F1", train=["2023-24"], test="2024-25"),
         dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")]
MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions", "player_rush_yds",
           "player_reception_yds", "player_points", "player_shots_on_goal"]
FCOLS = [
    "f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage", "f_toi",
    "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share", "f_shifts",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_spread", "f_total", "f_implied", "f_abs_spread", "f_wind", "f_temp",
    "f_rest_days", "f_b2b", "f_travel", "f_n_prior", "f_alt_line",
    "f_prior_over", "f_target_share", "f_wopr", "f_snap", "f_route",
    "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
    "f_min_games", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
    "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot",
]
BASE = ["p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
        "edge_fair_logit", "edge_ask_logit", "line", "abs_line", "alt_dist",
        "side_yes", "sport_NBA", "sport_NHL", "sport_NFL"] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS
MIN_N = 50

THRESHOLDS = ["strict", "tau_0c", "tau_m2c", "tau_m4c", "tau_m6c"]
THRESH_DESC = {
    "strict": "p_iso - 1.645*margin - base_ask - taker_fee(base_ask) >= 0 (FBQ-325 conformal gate)",
    "tau_0c": "(p_iso - base_ask - taker_fee(base_ask))*100 >= 0c",
    "tau_m2c": "(p_iso - base_ask - taker_fee(base_ask))*100 >= -2c",
    "tau_m4c": "(p_iso - base_ask - taker_fee(base_ask))*100 >= -4c",
    "tau_m6c": "(p_iso - base_ask - taker_fee(base_ask))*100 >= -6c",
}
TAU_SLACK = {"tau_0c": 0.0, "tau_m2c": -2.0, "tau_m4c": -4.0, "tau_m6c": -6.0}
HOLD_POLICIES = ["hold_taker", "hold_maker"]
EXIT_POLICIES = ["exit_mm_s1", "exit_mm_s2", "exit_mm_s3",
                 "exit_mt_s1", "exit_mt_s2", "exit_mt_s3"]
POLICIES = HOLD_POLICIES + EXIT_POLICIES
KEY_POLICIES = ["hold_maker", "hold_taker", "exit_mm_s1", "exit_mt_s1"]

OUT_JSON = os.path.join(HERE, "fbq355_early_window_forward_clv_pretip_exit_and_cross_sport_extension.json")
OUT_MD = os.path.join(HERE, "fbq355_early_window_forward_clv_pretip_exit_and_cross_sport_extension.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

PREREG = dict(
    study_id="FBQ-355",
    design=("strict chronological walk-forward OOS: F1 train 2023-24 -> test 2024-25, "
            "F2 train 2023-24+2024-25 -> test 2025-26; zero gid overlap and date "
            "separation asserted; Nov 28-29 excluded everywhere"),
    entry_windows=ENTRY_WINDOWS,
    exit_snapshot="<45m pre-tip (h < 0.75h), smallest time-to-tip inside <45m; exit mid = consensus no-vig side prob",
    gate=("FBQ-325 conformal one-sided abstain gate: pooled multi-sport prior model, "
          "isotonic calibration, per sport|market|side conformal 90% one-sided margin"),
    thresholds=THRESH_DESC,
    threshold_sport_scope="NBA all 5 thresholds; NHL/NFL strict only (exact same FBQ-325 detector)",
    policies={
        "hold_taker": "buy base_ask, taker fee, hold to settlement",
        "hold_maker": "buy base_ask, maker fee stress, hold to settlement",
        "exit_mm_s1": "maker entry, exit at <45m mid - 1c spread, maker exit fee stress",
        "exit_mm_s2": "maker entry, exit at <45m mid - 2c spread, maker exit fee stress",
        "exit_mm_s3": "maker entry, exit at <45m mid - 3c spread, maker exit fee stress",
        "exit_mt_s1": "maker entry, exit at <45m mid - 1c spread, taker exit fee",
        "exit_mt_s2": "maker entry, exit at <45m mid - 2c spread, taker exit fee",
        "exit_mt_s3": "maker entry, exit at <45m mid - 3c spread, taker exit fee",
    },
    fees=dict(taker="ceil(0.07*p*(1-p)*100)/100", maker_stress="ceil(0.0175*p*(1-p)*100)/100"),
    exit_pricing=("exit price = clip(<45m consensus no-vig side prob - spread_c/100, 0.01, 0.99); "
                  "spread_c in {1,2,3}; entry price = base_ask proxy = clip(window no-vig side prob "
                  "+ clip(ask - fair, 0, 0.25), 0.01, 0.99)"),
    sharpe="trade-level sqrt(n)-scaled Sharpe: mean(r)/std(r, ddof=1)*sqrt(n), r=profit/entry_cost",
    formal_universe="early-window opportunities matched to odds_hist AND with a <45m exit snapshot (FBQ-325 p_final-matched universe)",
    strata=dict(YES="gate fires at the given threshold", All="full exit-matched test universe"),
    family=("planned 1288 tests = 2 folds x 2 clusterings x [NBA: 2 windows x 5 thresholds x "
            "(8 ROI YES + 8 YES_minus_All + 6 exit_minus_hold) + 2 windows x 5 thresholds CLV; "
            "NHL/NFL strict: 2 sports x 2 windows x (8 ROI YES + 8 YES_minus_All + 6 "
            "exit_minus_hold) + 2 sports x 2 windows CLV]; BH and Holm over the estimable "
            "tests in this full family only"),
    gates=dict(
        EDGE=("ROI > 0 in both folds, date- and gid-clustered 95% CI lower bound > 0 in both "
              "folds, BH q <= 0.05 for both clusterings in both folds, n >= 50"),
        DEPLOYABLE_FIX=("gate-value diff (YES minus All, same sport/window/threshold/policy) > 0 "
                        "in both folds, date- and gid-clustered 95% CI lower bound > 0 in both "
                        "folds, BH q <= 0.05 both clusterings both folds, n_gated >= 50; "
                        "exit-minus-hold diffs are diagnostics and cannot trigger FIX"),
    ),
    placebo="price-matched nearest base_ask among non-gated rows in the same fold|sport|window|threshold",
    dedication="read-only inputs; no raw prediction dumps retained; no bets/APIs/secrets/live processes",
)

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ----------------------------- math / fees -----------------------------
def _ceil_cent(x):
    return np.ceil(np.asarray(x, float) * 100.0 - 1e-9) / 100.0


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.07 * p * (1.0 - p))


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return _ceil_cent(0.0175 * p * (1.0 - p))


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def holm_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((n - np.arange(n)) * p[order])
    q = np.empty(n)
    q[order] = np.clip(adj, 0.0, 1.0)
    return q


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def tail_prob(kind, mu, line, sigma=None):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1 - 1e-6)


def prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


# ----------------------------- bootstrap helpers -----------------------------
def _cluster_sums(codes, nc, profit, cap, ret):
    sp = np.bincount(codes, weights=np.asarray(profit, float), minlength=nc)
    sc = np.bincount(codes, weights=np.asarray(cap, float), minlength=nc)
    sr = np.bincount(codes, weights=np.asarray(ret, float), minlength=nc)
    sr2 = np.bincount(codes, weights=np.asarray(ret, float) ** 2, minlength=nc)
    sn = np.bincount(codes, minlength=nc).astype(float)
    return np.column_stack([sp, sc, sr, sr2, sn])


def _stats_from_sums(sums):
    sp, sc, sr, sr2, sn = sums[:, 0], sums[:, 1], sums[:, 2], sums[:, 3], sums[:, 4]
    roi = np.where(sc > 0, sp / sc, np.nan)
    mean = np.where(sn > 0, sr / sn, np.nan)
    var = (sr2 - sn * mean ** 2) / np.maximum(sn - 1, 1)
    std = np.sqrt(np.maximum(var, 0.0))
    sharpe = np.where((sn >= 2) & (std > 0), mean / std * np.sqrt(sn), np.nan)
    return roi, mean, sharpe


def _ci(arr):
    a = np.asarray(arr, float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return [None, None]
    return [float(np.nanpercentile(a, 2.5)), float(np.nanpercentile(a, 97.5))]


def cluster_boot(profit, cap, ret, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cap = np.asarray(cap, float)
    ret = np.asarray(ret, float)
    if len(profit) == 0 or np.nansum(cap) <= 0:
        return dict(n=int(len(profit)), roi=None, roi_ci=[None, None], roi_p=None,
                    sharpe=None, sharpe_ci=[None, None], sharpe_p=None,
                    mean_ret=None, std_ret=None)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    nc = len(uniq)
    mat = _cluster_sums(codes, nc, profit, cap, ret)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = mat[idx].sum(axis=1)
    roi_b, mean_b, sharpe_b = _stats_from_sums(sums)
    n = len(ret)
    mean_point = float(np.mean(ret))
    std_point = float(np.std(ret, ddof=1)) if n > 1 else None
    sharpe_point = (float(mean_point / std_point * math.sqrt(n))
                    if (std_point is not None and std_point > 0) else None)
    return dict(
        n=int(n),
        roi=float(np.nansum(profit) / np.nansum(cap)),
        roi_ci=_ci(roi_b),
        roi_p=float((1 + np.sum(np.nan_to_num(roi_b, nan=-1.0) <= 0)) / (B + 1)),
        sharpe=sharpe_point,
        sharpe_ci=_ci(sharpe_b),
        sharpe_p=float((1 + np.sum(np.nan_to_num(sharpe_b, nan=-1.0) <= 0)) / (B + 1)),
        mean_ret=mean_point,
        std_ret=std_point,
    )


def cluster_boot_mean(values, clusters, B=B_BOOT, seed=SEED):
    values = np.asarray(values, float)
    m = np.isfinite(values)
    values = values[m]
    if len(values) == 0:
        return dict(n=0, mean=None, ci=[None, None], p=None)
    clusters = np.asarray(clusters, dtype=str)[m]
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    nc = len(uniq)
    mat = _cluster_sums(codes, nc, values, np.ones(len(values)), np.zeros(len(values)))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = mat[idx].sum(axis=1)
    mean_b = sums[:, 0] / np.maximum(sums[:, 4], 1.0)
    return dict(
        n=int(len(values)),
        mean=float(np.mean(values)),
        ci=_ci(mean_b),
        p=float((1 + np.sum(mean_b <= 0)) / (B + 1)),
    )


def boot_diff(pa, ca, ra, pb, cb, rb, clusters, B=B_BOOT, seed=SEED):
    pa, ca, ra = np.asarray(pa, float), np.asarray(ca, float), np.asarray(ra, float)
    pb, cb, rb = np.asarray(pb, float), np.asarray(cb, float), np.asarray(rb, float)
    if len(pa) == 0 or len(pb) == 0 or np.nansum(ca) <= 0 or np.nansum(cb) <= 0:
        return dict(n_a=int(len(pa)), n_b=int(len(pb)), roi_diff=None,
                    roi_diff_ci=[None, None], roi_diff_p=None,
                    sharpe_diff=None, sharpe_diff_ci=[None, None], sharpe_diff_p=None)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    nc = len(uniq)
    ma = _cluster_sums(codes, nc, pa, ca, ra)
    mb = _cluster_sums(codes, nc, pb, cb, rb)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    roi_a, _, sh_a = _stats_from_sums(ma[idx].sum(axis=1))
    roi_b, _, sh_b = _stats_from_sums(mb[idx].sum(axis=1))
    droi = roi_a - roi_b
    dsh = sh_a - sh_b

    def _pt_sharpe(r):
        n = len(r)
        if n < 2:
            return None
        sd = float(np.std(r, ddof=1))
        return float(np.mean(r) / sd * math.sqrt(n)) if sd > 0 else None

    roi_a_pt = float(np.nansum(pa) / np.nansum(ca))
    roi_b_pt = float(np.nansum(pb) / np.nansum(cb))
    sh_a_pt = _pt_sharpe(ra)
    sh_b_pt = _pt_sharpe(rb)
    sh_diff = (sh_a_pt - sh_b_pt) if (sh_a_pt is not None and sh_b_pt is not None) else None
    return dict(
        n_a=int(len(pa)), n_b=int(len(pb)),
        roi_diff=float(roi_a_pt - roi_b_pt),
        roi_diff_ci=_ci(droi),
        roi_diff_p=float((1 + np.sum(np.nan_to_num(droi, nan=-1.0) <= 0)) / (B + 1)),
        sharpe_diff=sh_diff,
        sharpe_diff_ci=_ci(dsh),
        sharpe_diff_p=float((1 + np.sum(np.nan_to_num(dsh, nan=-1.0) <= 0)) / (B + 1)),
    )


# ----------------------------- 1. window panel (read-only DB) -----------------------------
def build_window_panel():
    log("Step 1: load odds_hist prop_lines strictly read-only (URI mode=ro)")
    def am_to_prob(x):
        x = pd.to_numeric(x, errors="coerce").to_numpy(float)
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        pl = pd.read_sql_query(
            "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, "
            "line, over_price, under_price FROM prop_lines "
            "WHERE sport IN ('basketball_nba','icehockey_nhl','americanfootball_nfl')", con)
    finally:
        con.close()
    log("raw prop_lines rows", len(pl))
    pl["po"] = am_to_prob(pl["over_price"])
    pl["pu"] = am_to_prob(pl["under_price"])
    ok = (np.isfinite(pl["po"]) & np.isfinite(pl["pu"]) & (pl["po"] > 0) & (pl["pu"] > 0))
    pl = pl[ok].copy()
    pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
    pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
    pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl["h"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 3600.0
    pl = pl[pl["h"] > 0].copy()
    dt = pl["ct"].dt.tz_convert("America/New_York")
    pl["date_et"] = dt.dt.strftime("%Y-%m-%d")
    pl = pl[~pl["date_et"].str[5:].isin(BAD_MD)].copy()
    dt = pl["ct"].dt.tz_convert("America/New_York")
    pl["season"] = np.where(
        dt.dt.month >= 9,
        dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
        (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])
    pl["win"] = np.where(pl["h"] > 12, ">12h",
                np.where(pl["h"] >= 4, "4-12h",
                np.where(pl["h"] >= 1, "1-4h", "<1h")))
    pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
    pl["line_r"] = pl["line"].astype(float).round(3)
    pl["sport_s"] = pl["sport"].map({"basketball_nba": "NBA",
                                     "icehockey_nhl": "NHL",
                                     "americanfootball_nfl": "NFL"})
    SNAPKEY = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
    g = pl.groupby(SNAPKEY, as_index=False).agg(
        nv=("nv", "mean"),
        nv_std=("nv", lambda x: float(np.std(x, ddof=1)) if len(x) > 1 else 0.0),
        nv_min=("nv", "min"), nv_max=("nv", "max"),
        n_books=("book", "nunique"),
        h=("h", "first"), st=("st", "first"), ct=("ct", "first"),
        date_et=("date_et", "first"), season=("season", "first"), win=("win", "first"),
    )
    log("consensus snapshots", len(g))
    # entry windows: same selection as FBQ-325
    entry = g[g["win"].isin(ENTRY_WINDOWS)].copy()
    entry = entry.sort_values("h", ascending=True).drop_duplicates(
        ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
    # exit <45m: closest to tip inside <45m
    exitg = g[g["h"] < 0.75].copy()
    exitg = exitg.sort_values("h", ascending=True).drop_duplicates(
        ["sport_s", "event_id", "market", "player_l", "line_r"], keep="first")
    exitg = exitg.rename(columns={"nv": "p_exit_over", "h": "h_exit", "n_books": "n_books_exit"})
    exitg = exitg[["sport_s", "event_id", "market", "player_l", "line_r",
                   "p_exit_over", "h_exit", "n_books_exit"]]
    entry = entry.merge(exitg, on=["sport_s", "event_id", "market", "player_l", "line_r"], how="left")
    log("entry rows", len(entry), "with <45m exit",
        int(entry["p_exit_over"].notna().sum()))
    parts = []
    for side in ["YES", "NO"]:
        x = entry.copy()
        x["side"] = side
        x["p_entry"] = np.where(side == "YES", x["nv"], 1.0 - x["nv"])
        x["p_exit"] = np.where(side == "YES", x["p_exit_over"], 1.0 - x["p_exit_over"])
        parts.append(x)
    ws = pd.concat(parts, ignore_index=True)
    ws["clv_c"] = (ws["p_exit"] - ws["p_entry"]) * 100.0
    ws = ws.sort_values("n_books", ascending=False).drop_duplicates(
        ["sport_s", "date_et", "market", "player_l", "line_r", "side", "win"], keep="first")
    ws = ws.rename(columns={"sport_s": "sport", "market": "market_o"})
    log("window panel rows", len(ws),
        "by sport|win", ws.groupby(["sport", "win"]).size().to_dict())
    return ws


# ----------------------------- 2. zone panel + conformal gate -----------------------------
log("Step 2: build window panel from odds_hist (read-only)")
ws = build_window_panel()
ws = ws[["sport", "event_id", "date_et", "market_o", "player_l", "line_r", "side",
         "season", "win", "p_entry", "p_exit", "clv_c", "h", "h_exit", "n_books_exit"]]

log("Step 3: load fs_parlay_legs and build the FBQ-297 zone panel + conformal gate")
use_cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit"] + FCOLS
d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=use_cols)
d = d[d["sport"].isin(SPORTS)].copy()
d = d[~d["date"].astype(str).str[5:].isin(BAD_MD)].copy()
d["leg_id"] = d["leg_id"].astype(str)
parts_prior = []
for f in ["fs_parlay_part_nba_2023-24_scored.parquet", "fs_parlay_scored_nfl.parquet",
          "fs_parlay_scored_nhl.parquet"]:
    x = pd.read_parquet(os.path.join(HERE, f), columns=["leg_id", "p_prior"])
    x = x.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
    x["leg_id"] = x["leg_id"].astype(str)
    parts_prior.append(x)
sc = pd.concat(parts_prior).drop_duplicates("leg_id")
d = d.merge(sc, on="leg_id", how="left")
d["p_prior"] = pd.to_numeric(d["p_prior"], errors="coerce").astype(float)
miss = d["p_prior"].isna()
for sp in SPORTS:
    m = miss & (d["sport"] == sp)
    if not m.any():
        continue
    x = d.loc[m].copy()
    po = np.full(len(x), np.nan)
    for mk in x["market"].unique():
        mm = (x["market"] == mk).to_numpy()
        po[mm] = prior_over(sp, mk, x["line"].to_numpy(float)[mm], x.iloc[mm])
    ps = np.where(x["side"].to_numpy() == "YES", po, 1.0 - po)
    d.loc[m, "p_prior"] = ps.astype(float)
d = d[d["hit"].notna() & d["p_prior"].notna() & d["ask"].notna()].copy()
d = d[(d["hit"].isin([0, 1])) & (d["ask"] > 0.01) & (d["ask"] < 0.99)].copy()
d = d[(d["ask"] >= P_LO) & (d["ask"] <= P_HI) &
      (d["p_prior"] >= P_LO) & (d["p_prior"] <= P_HI)].copy()
for c in FCOLS:
    if c not in d.columns:
        d[c] = np.nan
    d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
lp = logit(np.clip(d["p_prior"].to_numpy(float), 1e-4, 1 - 1e-4))
lf = logit(np.clip(pd.to_numeric(d["fair"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
la = logit(np.clip(pd.to_numeric(d["ask"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
d["logit_p_prior"] = lp
d["logit_fair"] = lf
d["logit_ask"] = la
d["edge_fair_logit"] = lp - lf
d["edge_ask_logit"] = lp - la
d["line"] = pd.to_numeric(d["line"], errors="coerce").astype(float)
d["abs_line"] = d["line"].abs()
d["alt_dist"] = pd.to_numeric(d["alt_dist"], errors="coerce").astype(float)
d["side_yes"] = (d["side"].astype(str) == "YES").astype(float)
for sp in SPORTS:
    d["sport_" + sp] = (d["sport"].astype(str) == sp).astype(float)
for m in MARKETS:
    d["mkt_" + m] = (d["market"].astype(str) == m).astype(float)
d["hit"] = pd.to_numeric(d["hit"], errors="coerce").astype(float).astype(int)
d["season"] = d["season"].astype(str)
d["date"] = d["date"].astype(str)
d["gid"] = d["gid"].astype(str)
for c in FEATURES:
    if c not in d.columns:
        d[c] = np.nan
d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
d["line_r"] = d["line"].astype(float).round(3)
MKT_MAP = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
           "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
           "assists": "player_assists", "threes": "player_threes"}
d["market_o"] = d["market"].map(lambda x: MKT_MAP.get(x, x))
d["date_et"] = d["date"].astype(str).str[:10]
log("zone panel rows", len(d), "by season",
    d.groupby("season").size().to_dict())

from catboost import CatBoostClassifier  # noqa: E402


def make_model():
    return CatBoostClassifier(
        loss_function="Logloss", iterations=300, depth=5, learning_rate=0.05,
        random_seed=20261222, verbose=0, allow_writing_files=False, thread_count=4)


def fit_prior_and_gate(train, test):
    dates = np.sort(train["date"].unique())
    n = len(dates)
    d1 = dates[max(0, int(0.60 * n) - 1)]
    d2 = dates[max(0, int(0.80 * n) - 1)]
    fit = train[train["date"] <= d1]
    cal = train[(train["date"] > d1) & (train["date"] <= d2)]
    conf = train[train["date"] > d2]
    mdl = make_model()
    mdl.fit(fit[FEATURES].to_numpy(float), fit["hit"].to_numpy(int))
    p_cal_raw = mdl.predict_proba(cal[FEATURES].to_numpy(float))[:, 1]
    p_conf_raw = mdl.predict_proba(conf[FEATURES].to_numpy(float))[:, 1]
    p_test_raw = mdl.predict_proba(test[FEATURES].to_numpy(float))[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(p_cal_raw, cal["hit"].to_numpy(float))
    p_iso_test = np.clip(iso.predict(p_test_raw), 1e-6, 1 - 1e-6)
    p_iso_conf = np.clip(iso.predict(p_conf_raw), 1e-6, 1 - 1e-6)
    res_conf = conf["hit"].to_numpy(float) - p_iso_conf
    conf_keys = conf["sport"].astype(str) + "|" + conf["market"].astype(str) + "|" + conf["side"].astype(str)
    se_map = {}
    for k, grp in pd.Series(res_conf).groupby(conf_keys.to_numpy()):
        if len(grp) >= 30:
            se_map[k] = max(float(grp.std(ddof=1) / np.sqrt(len(grp))), 0.005)
    pooled_se = max(float(np.std(res_conf, ddof=1) / np.sqrt(len(res_conf))), 0.005)
    test_keys = test["sport"].astype(str) + "|" + test["market"].astype(str) + "|" + test["side"].astype(str)
    margin = test_keys.map(se_map).fillna(pooled_se).to_numpy(float)
    diag = dict(n_train=int(len(train)), n_test=int(len(test)),
                fit_date_max=str(fit["date"].max()), cal_date_max=str(cal["date"].max()),
                conf_date_max=str(conf["date"].max()), pooled_se=float(pooled_se),
                n_conf_cells=int(len(se_map)))
    return p_iso_test, margin, diag


def gate_mask(sub, thr):
    pe = sub["base_ask"].to_numpy(float)
    fee = taker_fee(pe)
    piso = sub["p_iso"].to_numpy(float)
    if thr == "strict":
        return (piso - 1.645 * sub["margin"].to_numpy(float) - pe - fee) >= 0.0
    edge_c = (piso - pe - fee) * 100.0
    return edge_c >= TAU_SLACK[thr] - 1e-9


def policy_arrays(policy, sub):
    """Return profit, cost, ret arrays and mean exit price for a policy on sub."""
    pe = sub["base_ask"].to_numpy(float)
    hit = sub["hit"].to_numpy(float)
    p_exit = sub["p_exit"].to_numpy(float)
    if policy == "hold_taker":
        fee_in = taker_fee(pe)
        cost = pe + fee_in
        profit = hit - cost
        return profit, cost, profit / cost, pe
    if policy == "hold_maker":
        fee_in = maker_fee(pe)
        cost = pe + fee_in
        profit = hit - cost
        return profit, cost, profit / cost, pe
    kind = policy[5:7]  # mm or mt
    spread_c = int(policy[-1])
    px = np.clip(p_exit - spread_c / 100.0, 0.01, 0.99)
    fee_in = maker_fee(pe)
    fee_out = maker_fee(px) if kind == "mm" else taker_fee(px)
    cost = pe + fee_in
    profit = px - pe - fee_in - fee_out
    return profit, cost, profit / cost, px


# ----------------------------- fold evaluation -----------------------------
all_tests = []
cells_out = {}
cells_all = {}
fix_out = {}
exit_diff_out = {}
audit_out = {}
gate_counts = {}
fold_diag = {}
planned_family = (
    2 * 2 * (2 * 5 * (len(POLICIES) + len(POLICIES) + len(EXIT_POLICIES)) + 2 * 5)
    + 2 * 2 * 2 * (2 * (len(POLICIES) + len(POLICIES) + len(EXIT_POLICIES)) + 2)
)
log("planned test family size", planned_family)

for fi, fv in enumerate(FOLDS):
    fname = fv["name"]
    log(f"=== {fname}: train={fv['train']} test={fv['test']} ===")
    train = d[d["season"].isin(fv["train"])].copy()
    test = d[d["season"] == fv["test"]].copy()
    assert str(train["date"].max()) < str(test["date"].min()), "chronological split violated"
    assert len(set(train["gid"]) & set(test["gid"])) == 0, "gid overlap between train and test"
    p_iso, margin, diag = fit_prior_and_gate(train, test)
    test = test.reset_index(drop=True)
    test["p_iso"] = p_iso
    test["margin"] = margin
    fold_diag[fname] = diag
    log(f"  gate diag n_train={diag['n_train']} n_test={diag['n_test']} "
        f"pooled_se={diag['pooled_se']:.5f} n_conf_cells={diag['n_conf_cells']}")

    opp_all = test.merge(ws, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                         how="inner", suffixes=("", "_w"))
    opp_all = opp_all[opp_all["win"].isin(ENTRY_WINDOWS)].copy()
    opp_all["base_ask"] = np.clip(
        opp_all["p_entry"].to_numpy(float)
        + np.clip(opp_all["ask"].to_numpy(float) - opp_all["fair"].to_numpy(float), 0.0, 0.25),
        0.01, 0.99)
    opp = opp_all[opp_all["p_exit"].notna()].copy().reset_index(drop=True)
    log(f"  matched all={len(opp_all)} exit-matched={len(opp)} "
        f"by sport|win={opp_all.groupby(['sport', 'win']).size().to_dict()}")

    for sp in SPORTS:
        for win in ENTRY_WINDOWS:
            sub_all = opp_all[(opp_all["sport"] == sp) & (opp_all["win"] == win)].copy()
            sub = opp[(opp["sport"] == sp) & (opp["win"] == win)].reset_index(drop=True)
            if len(sub) == 0:
                continue
            thrs = THRESHOLDS if sp == "NBA" else ["strict"]
            dates = sub["date"].astype(str).to_numpy()
            gids = sub["gid"].astype(str).to_numpy()
            clv_all = sub["clv_c"].to_numpy(float)
            pe_all = sub["base_ask"].to_numpy(float)
            hit_all = sub["hit"].to_numpy(float)
            p_exit_all = sub["p_exit"].to_numpy(float)
            h_exit = sub["h_exit"].to_numpy(float)

            # precompute policy arrays on the full exit-matched universe
            pol_arr = {}
            for pol in POLICIES:
                prof, cost, ret, px = policy_arrays(pol, sub)
                pol_arr[pol] = (prof, cost, ret, px)
            # descriptive All baseline (same for every threshold)
            all_base = {}
            for pol in POLICIES:
                prof, cost, ret, px = pol_arr[pol]
                bd = cluster_boot(prof, cost, ret, dates, seed=SEED + 11 * fi + 1)
                bg = cluster_boot(prof, cost, ret, gids, seed=SEED + 11 * fi + 2)
                all_base[pol] = dict(
                    n=int(len(sub)), roi=bd["roi"],
                    roi_ci_date=bd["roi_ci"], roi_ci_gid=bg["roi_ci"],
                    sharpe=bd["sharpe"], sharpe_ci_date=bd["sharpe_ci"],
                    sharpe_ci_gid=bg["sharpe_ci"],
                    mean_ret=bd["mean_ret"], std_ret=bd["std_ret"],
                    mean_hit_rate=float(np.mean(hit_all)),
                    mean_cost=float(np.mean(cost)),
                    mean_exit_price=float(np.mean(px)),
                    clv_mean_c=float(np.nanmean(clv_all)),
                )
                cells_all[f"{fname}|{sp}|{win}|All|{pol}"] = all_base[pol]

            for thr in thrs:
                gkey = f"{fname}|{sp}|{win}|{thr}"
                m_all = gate_mask(sub_all, thr) if len(sub_all) else np.zeros(0, bool)
                gm = gate_mask(sub, thr)
                n_g = int(gm.sum())
                gate_counts[gkey] = dict(
                    n_opp_all=int(len(sub_all)), n_exit_matched=int(len(sub)),
                    n_gated_all=int(m_all.sum()), n_gated_exit=n_g,
                    gate_rate_exit=float(n_g / len(sub)) if len(sub) else None,
                    exit_coverage_gated=float(n_g / int(m_all.sum())) if int(m_all.sum()) > 0 else None,
                )
                if sp == "NBA" and thr == "strict":
                    log(f"  NBA {win} strict gate exit n={n_g} (all matched {int(m_all.sum())})")

                # ---------- CLV audit gated vs price-matched placebo ----------
                if n_g > 0:
                    clv_g = clv_all[gm]
                    cl_d = dates[gm]
                    cl_g = gids[gm]
                    all_m = cluster_boot_mean(clv_all, dates, seed=SEED + 11 * fi + 3)
                    g_d = cluster_boot_mean(clv_g, cl_d, seed=SEED + 11 * fi + 4)
                    g_g = cluster_boot_mean(clv_g, cl_g, seed=SEED + 11 * fi + 5)
                    ng = sub.loc[~gm]
                    if len(ng) > 0:
                        order = np.argsort(ng["base_ask"].to_numpy(float))
                        ng_sorted = ng.iloc[order]
                        ask_ng = ng_sorted["base_ask"].to_numpy(float)
                        ask_g = pe_all[gm]
                        idx = np.clip(np.searchsorted(ask_ng, ask_g), 0, len(ask_ng) - 1)
                        idx_prev = np.clip(idx - 1, 0, len(ask_ng) - 1)
                        choose = np.where(
                            np.abs(ask_ng[idx] - ask_g) <= np.abs(ask_ng[idx_prev] - ask_g),
                            idx, idx_prev)
                        placebo = ng_sorted["clv_c"].to_numpy(float)[choose]
                        ones = np.ones(n_g)
                        zeros = np.zeros(n_g)
                        pm_d = boot_diff(clv_g, ones, zeros, placebo, ones, zeros,
                                         cl_d, seed=SEED + 11 * fi + 6)
                        pm_g = boot_diff(clv_g, ones, zeros, placebo, ones, zeros,
                                         cl_g, seed=SEED + 11 * fi + 7)
                        placebo_mean = float(np.mean(placebo))
                    else:
                        pm_d = pm_g = dict(roi_diff=None, roi_diff_ci=[None, None],
                                           roi_diff_p=None, sharpe_diff=None)
                        placebo_mean = None
                    audit_out[gkey] = dict(
                        n_opp=int(len(sub)), n_gated=n_g,
                        n_placebo=int(len(ng)),
                        n_all=int(len(sub)),
                        clv_all_mean_c=all_m["mean"], clv_all_ci_date=all_m["ci"],
                        clv_gated_mean_c=g_d["mean"], clv_gated_ci_date=g_d["ci"],
                        clv_gated_ci_gid=g_g["ci"],
                        clv_placebo_price_matched_c=placebo_mean,
                        clv_diff_vs_placebo=pm_d["roi_diff"],
                        clv_diff_vs_placebo_ci_date=pm_d["roi_diff_ci"],
                        clv_diff_vs_placebo_p_date=pm_d["roi_diff_p"],
                        clv_diff_vs_placebo_ci_gid=pm_g["roi_diff_ci"],
                        clv_diff_vs_placebo_p_gid=pm_g["roi_diff_p"],
                    )
                    if pm_d["roi_diff_p"] is not None:
                        all_tests.append((f"CLV|{gkey}|gated_minus_placebo|date", pm_d["roi_diff_p"]))
                    if pm_g["roi_diff_p"] is not None:
                        all_tests.append((f"CLV|{gkey}|gated_minus_placebo|gid", pm_g["roi_diff_p"]))
                else:
                    audit_out[gkey] = dict(n_opp=int(len(sub)), n_gated=0,
                                           n_placebo=int(len(sub)), note="gate never fires")

                # ---------- ROI cells + FIX diffs + exit-minus-hold diffs ----------
                w = gm.astype(float)
                for pol in POLICIES:
                    prof, cost, ret, px = pol_arr[pol]
                    ckey = f"{fname}|{sp}|{win}|{thr}|YES|{pol}"
                    base_meta = dict(
                        mean_hit_rate=float(np.mean(hit_all[gm])) if n_g else None,
                        mean_exit_price=float(np.mean(px[gm])) if n_g else None,
                        clv_mean_c=float(np.mean(clv_g)) if n_g else None,
                        mean_h_exit=float(np.nanmean(h_exit[gm])) if n_g else None,
                    )
                    if n_g > 0:
                        rd = cluster_boot(prof[gm], cost[gm], ret[gm], dates[gm],
                                          seed=SEED + 11 * fi + 21)
                        rg = cluster_boot(prof[gm], cost[gm], ret[gm], gids[gm],
                                          seed=SEED + 11 * fi + 22)
                        cells_out[ckey] = dict(
                            n=n_g,
                            n_gated_all=gate_counts[gkey]["n_gated_all"],
                            roi=rd["roi"],
                            roi_ci_date=rd["roi_ci"], roi_p_date=rd["roi_p"],
                            roi_ci_gid=rg["roi_ci"], roi_p_gid=rg["roi_p"],
                            sharpe=rd["sharpe"], sharpe_ci_date=rd["sharpe_ci"],
                            sharpe_p_date=rd["sharpe_p"], sharpe_ci_gid=rg["sharpe_ci"],
                            sharpe_p_gid=rg["sharpe_p"],
                            mean_ret=rd["mean_ret"], std_ret=rd["std_ret"],
                            mean_cost=float(np.mean(cost[gm])),
                            **base_meta,
                        )
                        all_tests.append((f"ROI|{ckey}|date", rd["roi_p"]))
                        all_tests.append((f"ROI|{ckey}|gid", rg["roi_p"]))
                    else:
                        cells_out[ckey] = dict(
                            n=0, n_gated_all=gate_counts[gkey]["n_gated_all"],
                            roi=None, roi_ci_date=[None, None], roi_ci_gid=[None, None],
                            sharpe=None, sharpe_ci_date=[None, None], sharpe_ci_gid=[None, None],
                            mean_cost=None, **base_meta,
                        )

                    # gate value-add: YES minus All (paired clusters, zero-weighted subset)
                    fkey = f"{fname}|{sp}|{win}|{thr}|{pol}|YES_minus_All"
                    if n_g > 0:
                        fd = boot_diff(prof * w, cost * w, ret * w, prof, cost, ret,
                                       dates, seed=SEED + 11 * fi + 25)
                        fg = boot_diff(prof * w, cost * w, ret * w, prof, cost, ret,
                                       gids, seed=SEED + 11 * fi + 26)
                        fix_out[fkey] = dict(
                            n=n_g, n_base=int(len(sub)),
                            roi_diff=fd["roi_diff"], roi_diff_ci_date=fd["roi_diff_ci"],
                            roi_diff_p_date=fd["roi_diff_p"],
                            roi_diff_ci_gid=fg["roi_diff_ci"], roi_diff_p_gid=fg["roi_diff_p"],
                            sharpe_diff=fd["sharpe_diff"],
                            sharpe_diff_ci_date=fd["sharpe_diff_ci"],
                        )
                        if fd["roi_diff_p"] is not None:
                            all_tests.append((f"FIX|{fkey}|date", fd["roi_diff_p"]))
                        if fg["roi_diff_p"] is not None:
                            all_tests.append((f"FIX|{fkey}|gid", fg["roi_diff_p"]))
                    else:
                        fix_out[fkey] = dict(n=0, n_base=int(len(sub)), roi_diff=None,
                                             roi_diff_ci_date=[None, None],
                                             roi_diff_ci_gid=[None, None])

                    # exit-minus-hold paired diagnostic (same gated rows, vs hold_maker)
                    if pol in EXIT_POLICIES:
                        ekey = f"{fname}|{sp}|{win}|{thr}|{pol}|exit_minus_hold"
                        if n_g > 0:
                            hp, hc, hr, _ = pol_arr["hold_maker"]
                            ed = boot_diff(prof[gm], cost[gm], ret[gm],
                                           hp[gm], hc[gm], hr[gm],
                                           dates[gm], seed=SEED + 11 * fi + 27)
                            eg = boot_diff(prof[gm], cost[gm], ret[gm],
                                           hp[gm], hc[gm], hr[gm],
                                           gids[gm], seed=SEED + 11 * fi + 28)
                            exit_diff_out[ekey] = dict(
                                n=n_g,
                                roi_diff=ed["roi_diff"],
                                roi_diff_ci_date=ed["roi_diff_ci"],
                                roi_diff_p_date=ed["roi_diff_p"],
                                roi_diff_ci_gid=eg["roi_diff_ci"],
                                roi_diff_p_gid=eg["roi_diff_p"],
                                sharpe_diff=ed["sharpe_diff"],
                                sharpe_diff_ci_date=ed["sharpe_diff_ci"],
                            )
                            if ed["roi_diff_p"] is not None:
                                all_tests.append((f"EXITDIFF|{ekey}|date", ed["roi_diff_p"]))
                            if eg["roi_diff_p"] is not None:
                                all_tests.append((f"EXITDIFF|{ekey}|gid", eg["roi_diff_p"]))
                        else:
                            exit_diff_out[ekey] = dict(
                                n=0, roi_diff=None, roi_diff_ci_date=[None, None],
                                roi_diff_ci_gid=[None, None])

# ----------------------------- multiplicity (full pre-registered family) -----------------------------
log(f"Step 4: multiplicity over {len(all_tests)} estimable tests (planned {planned_family})")
assert len(all_tests) <= planned_family, f"family {len(all_tests)} > planned {planned_family}"
labels = [t[0] for t in all_tests]
pvals = np.array([t[1] for t in all_tests], float)
qb = bh_q(pvals)
qh = holm_q(pvals)
mult = {labels[i]: dict(p=float(pvals[i]), q_bh=float(qb[i]), q_holm=float(qh[i]))
        for i in range(len(labels))}

for ckey, cell in cells_out.items():
    for metric in ("date", "gid"):
        m = mult.get(f"ROI|{ckey}|{metric}")
        cell[f"q_bh_roi_{metric}"] = m["q_bh"] if m else None
        cell[f"q_holm_roi_{metric}"] = m["q_holm"] if m else None
for fkey, dc in fix_out.items():
    for metric in ("date", "gid"):
        m = mult.get(f"FIX|{fkey}|{metric}")
        dc[f"q_bh_diff_{metric}"] = m["q_bh"] if m else None
        dc[f"q_holm_diff_{metric}"] = m["q_holm"] if m else None
for ekey, dc in exit_diff_out.items():
    for metric in ("date", "gid"):
        m = mult.get(f"EXITDIFF|{ekey}|{metric}")
        dc[f"q_bh_diff_{metric}"] = m["q_bh"] if m else None
        dc[f"q_holm_diff_{metric}"] = m["q_holm"] if m else None
for gkey, au in audit_out.items():
    for metric in ("date", "gid"):
        m = mult.get(f"CLV|{gkey}|gated_minus_placebo|{metric}")
        au[f"q_bh_clv_{metric}"] = m["q_bh"] if m else None
        au[f"q_holm_clv_{metric}"] = m["q_holm"] if m else None

# ----------------------------- gates -----------------------------
log("Step 5: gates")


def cell_fold(c):
    if c is None or c.get("n", 0) < MIN_N or c.get("roi") is None:
        return False
    dc = c.get("roi_ci_date") or [None, None]
    gc = c.get("roi_ci_gid") or [None, None]
    qd = c.get("q_bh_roi_date")
    qg = c.get("q_bh_roi_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return (c["roi"] > 0 and dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05)


def diff_fold(c):
    if c is None or c.get("n", 0) < MIN_N or c.get("roi_diff") is None:
        return False
    dc = c.get("roi_diff_ci_date") or [None, None]
    gc = c.get("roi_diff_ci_gid") or [None, None]
    qd = c.get("q_bh_diff_date")
    qg = c.get("q_bh_diff_gid")
    if None in (dc[0], gc[0], qd, qg):
        return False
    return (c["roi_diff"] > 0 and dc[0] > 0 and gc[0] > 0 and qd <= 0.05 and qg <= 0.05)


edge_cells, fix_cells, exit_diff_sig = [], [], []
# pair F1/F2 by suffix after the fold name
keys_suffix = sorted(set(k.split("|", 1)[1] for k in cells_out if k.startswith("F1|")))
for suf in keys_suffix:
    c1 = cells_out.get(f"F1|{suf}")
    c2 = cells_out.get(f"F2|{suf}")
    if cell_fold(c1) and cell_fold(c2):
        edge_cells.append(dict(cell=suf, F1_roi=c1["roi"], F2_roi=c2["roi"],
                               F1_roi_ci_date=c1["roi_ci_date"], F2_roi_ci_date=c2["roi_ci_date"],
                               F1_roi_ci_gid=c1["roi_ci_gid"], F2_roi_ci_gid=c2["roi_ci_gid"],
                               F1_sharpe=c1["sharpe"], F2_sharpe=c2["sharpe"],
                               F1_q_bh_date=c1.get("q_bh_roi_date"), F2_q_bh_date=c2.get("q_bh_roi_date"),
                               F1_q_bh_gid=c1.get("q_bh_roi_gid"), F2_q_bh_gid=c2.get("q_bh_roi_gid"),
                               F1_n=c1["n"], F2_n=c2["n"]))
for suf in sorted(set(k.split("|", 1)[1] for k in fix_out if k.startswith("F1|"))):
    d1 = fix_out.get(f"F1|{suf}")
    d2 = fix_out.get(f"F2|{suf}")
    if diff_fold(d1) and diff_fold(d2):
        fix_cells.append(dict(cell=suf, F1_diff=d1["roi_diff"], F2_diff=d2["roi_diff"],
                              F1_ci_date=d1["roi_diff_ci_date"], F2_ci_date=d2["roi_diff_ci_date"],
                              F1_ci_gid=d1["roi_diff_ci_gid"], F2_ci_gid=d2["roi_diff_ci_gid"],
                              F1_q_bh_date=d1.get("q_bh_diff_date"), F2_q_bh_date=d2.get("q_bh_diff_date"),
                              F1_n=d1["n"], F2_n=d2["n"]))
for suf in sorted(set(k.split("|", 1)[1] for k in exit_diff_out if k.startswith("F1|"))):
    d1 = exit_diff_out.get(f"F1|{suf}")
    d2 = exit_diff_out.get(f"F2|{suf}")
    if diff_fold(d1) and diff_fold(d2):
        exit_diff_sig.append(dict(cell=suf, F1_diff=d1["roi_diff"], F2_diff=d2["roi_diff"],
                                  F1_q_bh_date=d1.get("q_bh_diff_date"),
                                  F2_q_bh_date=d2.get("q_bh_diff_date")))

edge_gate = len(edge_cells) > 0
deployable_fix = len(fix_cells) > 0
verdict = "DEPLOYABLE FIX" if deployable_fix else ("EDGE" if edge_gate else "NO EDGE")
log(f"GATES: EDGE={edge_gate} n={len(edge_cells)} FIX={deployable_fix} n={len(fix_cells)} "
    f"exit-hold sig diffs={len(exit_diff_sig)} -> {verdict}")
# absolute-profitability diagnostic for FIX cells (does YES itself have ROI>0 in both folds?)
fix_cells_abs_positive, fix_cells_abs_nonpositive = [], []
for fc in fix_cells:
    sp_, win_, thr_, pol_, _ = fc["cell"].split("|")
    c1 = cells_out.get(f"F1|{sp_}|{win_}|{thr_}|YES|{pol_}")
    c2 = cells_out.get(f"F2|{sp_}|{win_}|{thr_}|YES|{pol_}")
    if c1 and c2 and c1.get("roi") is not None and c2.get("roi") is not None \
            and c1["roi"] > 0 and c2["roi"] > 0:
        fix_cells_abs_positive.append(dict(cell=fc["cell"], F1_roi=c1["roi"], F2_roi=c2["roi"],
                                           F1_roi_ci_gid=c1["roi_ci_gid"], F2_roi_ci_gid=c2["roi_ci_gid"],
                                           F1_q_bh_roi_date=c1.get("q_bh_roi_date"),
                                           F2_q_bh_roi_date=c2.get("q_bh_roi_date")))
    else:
        fix_cells_abs_nonpositive.append(fc["cell"])
log(f"FIX cells with positive absolute ROI both folds: {len(fix_cells_abs_positive)}; "
    f"non-positive absolute ROI: {len(fix_cells_abs_nonpositive)}")

# ----------------------------- F3 zero-refit sanity check -----------------------------
try:
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"),
                         columns=["sport", "season", "date", "market", "player_key", "line", "side"])
    fw = fw[fw["sport"].isin(SPORTS)].copy()
    fw["player_l"] = fw["player_key"].astype(str).str.lower().str.strip()
    fw["line_r"] = fw["line"].astype(float).round(3)
    FW_MAP = {"points": "player_points", "rebounds": "player_rebounds",
              "assists": "player_assists", "threes": "player_threes",
              "goals": "player_goals", "shots_on_goal": "player_shots_on_goal"}
    fw["market_o"] = fw["market"].map(lambda x: FW_MAP.get(x, x))
    fw["date_et"] = fw["date"].astype(str).str[:10]
    m_all = fw.merge(ws[["sport", "date_et", "market_o", "player_l", "line_r", "side", "win"]],
                     on=["sport", "date_et", "market_o", "player_l", "line_r", "side"], how="inner")
    f3_counts = {sp: int((m_all["sport"] == sp).sum()) for sp in SPORTS}
    f3_note = (f"Zero-refit Dec-2026 forward legs matched to the odds_hist early-window panel: "
               f"NBA={f3_counts['NBA']}, NHL={f3_counts['NHL']}, NFL={f3_counts['NFL']}. "
               f"fs_parlay_forward_legs covers 2026-12-01..2026-12-16 (NBA/NHL), while "
               f"odds_hist.db max snapshots are NBA 2026-04-12, NFL 2026-01-04, NHL 2026-10-21; "
               f"zero temporal overlap, so F3 is not estimable.")
except Exception as e:  # pragma: no cover
    f3_counts = {}
    f3_note = f"F3 check failed: {e}"
log("F3:", f3_note)

# ----------------------------- headline helper summaries -----------------------------
# NBA threshold grid gate counts and strict-gate headline cells
strict_nodes = {}
for gkey, gv in gate_counts.items():
    if gkey.endswith("|strict"):
        strict_nodes[gkey] = gv
# variance-reduction summary (NBA strict gate, F1/F2)
vr_summary = {}
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        h = cells_out.get(f"{fn}|NBA|{win}|strict|YES|hold_maker")
        e1 = cells_out.get(f"{fn}|NBA|{win}|strict|YES|exit_mm_s1")
        e2 = cells_out.get(f"{fn}|NBA|{win}|strict|YES|exit_mt_s1")
        if h and e1 and e2:
            vr_summary[f"{fn}|NBA|{win}"] = dict(
                hold_maker=dict(n=h["n"], roi=h["roi"], sharpe=h["sharpe"],
                                std_ret=h["std_ret"], roi_ci_gid=h["roi_ci_gid"],
                                sharpe_ci_gid=h["sharpe_ci_gid"]),
                exit_mm_s1=dict(n=e1["n"], roi=e1["roi"], sharpe=e1["sharpe"],
                                std_ret=e1["std_ret"], roi_ci_gid=e1["roi_ci_gid"],
                                sharpe_ci_gid=e1["sharpe_ci_gid"]),
                exit_mt_s1=dict(n=e2["n"], roi=e2["roi"], sharpe=e2["sharpe"],
                                std_ret=e2["std_ret"], roi_ci_gid=e2["roi_ci_gid"],
                                sharpe_ci_gid=e2["sharpe_ci_gid"]),
            )


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


min_bh = float(np.min(qb)) if len(qb) else None
min_holm = float(np.min(qh)) if len(qh) else None
summary = dict(
    study_id="FBQ-355",
    title=("Early-Window (>4h / >12h) Genuine Forward-CLV: Pre-Tip Close Cash-Out vs "
           "Hold-to-Settlement & Cross-Sport (NHL/NFL) Extension"),
    timestamp=datetime.now(timezone.utc).isoformat(),
    verdict=verdict,
    edge=edge_gate,
    deployable_fix=deployable_fix,
    edge_cells=edge_cells,
    fix_cells=fix_cells,
    fix_cells_abs_positive=fix_cells_abs_positive,
    fix_cells_abs_nonpositive_count=len(fix_cells_abs_nonpositive),
    exit_minus_hold_significant_diffs=exit_diff_sig,
    preregistration=PREREG,
    seeds=dict(seed=SEED, bootstrap_B=B_BOOT, catboost_seed=20261222),
    data_audit=dict(
        odds_hist_uri=f"file:{DB}?mode=ro",
        inputs=["odds_hist.db (read-only URI, prop_lines)",
                "fs_parlay_legs.parquet",
                "fs_parlay_part_nba_2023-24_scored.parquet",
                "fs_parlay_scored_nfl.parquet",
                "fs_parlay_scored_nhl.parquet",
                "fs_parlay_forward_legs.parquet (F3 check only)"],
        excluded_bad_dates="11-28, 11-29",
        entry_windows=ENTRY_WINDOWS,
        exit_snapshot="<45m (h < 0.75h)",
        gate_training_panel="pooled NBA/NHL/NFL zone panel (FBQ-297 gate)",
        folds=FOLDS,
        fees=PREREG["fees"],
        n_tests_planned=int(planned_family),
        n_tests_family=int(len(all_tests)),
        n_nonestimable=int(planned_family - len(all_tests)),
        n_bh_le_05=int(np.sum(qb <= 0.05)),
        n_holm_le_05=int(np.sum(qh <= 0.05)),
        min_bh_q=min_bh,
        min_holm_q=min_holm,
    ),
    fold_models=fold_diag,
    gate_counts=gate_counts,
    cumulative_variance_reduction_strict=vr_summary,
    clv_audit=audit_out,
    cells_yes=cells_out,
    cells_all_descriptive=cells_all,
    fix_diffs=fix_out,
    exit_hold_diffs=exit_diff_out,
    f3_counts=f3_counts,
    f3_note=f3_note,
)

with open(OUT_JSON, "w") as f:
    json.dump(clean(summary), f, indent=2)
log("wrote", OUT_JSON)


# ----------------------------- markdown report -----------------------------
def pct(x):
    return "NA" if x is None else f"{100.0 * x:+.2f}%"


def cistr(ci, pct_=True):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    if pct_:
        return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"
    return f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


def cents(x):
    return "NA" if x is None else f"{x:+.2f}c"


def sh(x):
    return "NA" if x is None else f"{x:+.3f}"


def shci(ci):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"


lines = []
lines.append("# FBQ-355 - Early-Window (>4h / >12h) Genuine Forward-CLV: Pre-Tip Close Cash-Out vs Hold-to-Settlement & Cross-Sport (NHL/NFL) Extension")
lines.append("")
lines.append(f"- **Verdict:** **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deployable_fix})")
lines.append(f"- **Timestamp:** {summary['timestamp']}")
lines.append("- **Folds:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; zero gid overlap and date separation asserted, Nov 28-29 excluded.")
lines.append(f"- **Read-only DB:** `{summary['data_audit']['odds_hist_uri']}` (URI mode=ro; no writes, no WAL touch).")
lines.append(f"- **Multiplicity family:** {len(all_tests)} estimable tests (planned {planned_family}; {planned_family - len(all_tests)} non-estimable cells); "
             f"BH<=0.05: {int(np.sum(qb <= 0.05))}, Holm<=0.05: {int(np.sum(qh <= 0.05))}, "
             f"min BH q={min_bh}, min Holm q={min_holm}.")
lines.append("")
lines.append("## Pre-Registration")
lines.append("- Strict chronological walk-forward OOS: F1 tests 2024-25, F2 tests 2025-26; all rolling stats/quantiles/thresholds from prior dates only; Nov 28-29 excluded everywhere.")
lines.append("- Entry windows: >12h and 4-12h (FBQ-325 snapshot selection). Exit snapshot: <45m pre-tip (h<0.75h); exit mid = consensus no-vig side prob.")
lines.append("- Gate: FBQ-325 conformal one-sided abstain gate (pooled multi-sport CatBoost prior model, isotonic calibration, per sport|market|side conformal SE margin x 1.645). Strata: YES = gate fires; All = full exit-matched test universe.")
lines.append(f"- Threshold sweep (NBA only, 5 pre-registered): " + "; ".join(f"`{k}`: {v}" for k, v in THRESH_DESC.items()) + ". NHL/NFL use strict only.")
lines.append("- Policies: 8 = hold_taker, hold_maker, exit_mm_s1..s3, exit_mt_s1..s3. Entry = base_ask proxy; exit price = clip(<45m mid - spread_c/100, 0.01, 0.99) for spread_c=1/2/3c.")
lines.append("- Exact fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`; both applied on entry and (for exits) exit price.")
lines.append("- Sharpe: trade-level sqrt(n)-scaled `mean(r)/std(r,ddof=1)*sqrt(n)` with `r=profit/entry_cost`; cluster bootstrap CIs reported.")
lines.append("- Formal universe: early-window opportunities matched to odds_hist AND with a <45m exit snapshot (FBQ-325 p_final-matched universe), so hold and exit use identical rows.")
lines.append("- Family: " + PREREG["family"])
lines.append("- EDGE: ROI>0 both folds, date- and gid-clustered 95% CI lower bounds >0 both folds, BH q<=0.05 both clusterings both folds, n>=50. DEPLOYABLE FIX: same on YES-minus-All gate-value diff with n_gated>=50; exit-minus-hold diffs are diagnostics and cannot trigger FIX.")
lines.append("")
lines.append("## Fold Model Diagnostics")
lines.append(f"`{json.dumps(clean(fold_diag))}`")
lines.append("")
lines.append("## Gate Threshold Counts (exit-matched universe)")
lines.append("| fold | sport | window | threshold | n_opp_all | n_exit | n_gated_all | n_gated_exit | exit_cov_gated |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for gkey, gv in gate_counts.items():
    fn_, sp_, win_, thr_ = gkey.split("|")
    lines.append(f"| {fn_} | {sp_} | {win_} | {thr_} | {gv['n_opp_all']} | {gv['n_exit_matched']} | "
                 f"{gv['n_gated_all']} | {gv['n_gated_exit']} | "
                 f"{'NA' if gv['exit_coverage_gated'] is None else f'{gv['exit_coverage_gated']:.3f}'} |")
lines.append("")
lines.append("## CLV Audit (gated vs price-matched placebo, cents; forward mark = <45m exit mid)")
lines.append("| fold | sport | window | threshold | n_opp | n_gated | n_placebo | CLV gated | CI_date | CI_gid | placebo | diff | CI_date | CI_gid | q_BH_date | q_Holm_date |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for gkey, au in audit_out.items():
    fn_, sp_, win_, thr_ = gkey.split("|")
    if au.get("n_gated", 0) == 0:
        lines.append(f"| {fn_} | {sp_} | {win_} | {thr_} | {au.get('n_opp')} | 0 | {au.get('n_placebo')} | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
        continue
    lines.append(
        f"| {fn_} | {sp_} | {win_} | {thr_} | {au.get('n_opp')} | {au.get('n_gated')} | {au.get('n_placebo')} | "
        f"{cents(au.get('clv_gated_mean_c'))} | {cistr(au.get('clv_gated_ci_date'), False)} | "
        f"{cistr(au.get('clv_gated_ci_gid'), False)} | {cents(au.get('clv_placebo_price_matched_c'))} | "
        f"{cents(au.get('clv_diff_vs_placebo'))} | {cistr(au.get('clv_diff_vs_placebo_ci_date'), False)} | "
        f"{cistr(au.get('clv_diff_vs_placebo_ci_gid'), False)} | {au.get('q_bh_clv_date')} | {au.get('q_holm_clv_date')} |")
lines.append("")
lines.append("## NBA Strict-Gate Exit vs Hold ROI (post-fee, exit-matched, all 8 policies)")
lines.append("| fold | window | policy | n | ROI | CI_date | CI_gid | Sharpe | Sharpe CI_gid | q_BH_date | q_Holm_date | hit | cost | CLV | exit_px |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        for pol in POLICIES:
            c = cells_out.get(f"{fn}|NBA|{win}|strict|YES|{pol}")
            if c is None:
                continue
            lines.append(
                f"| {fn} | {win} | {pol} | {c['n']} | {pct(c.get('roi'))} | {cistr(c.get('roi_ci_date'))} | "
                f"{cistr(c.get('roi_ci_gid'))} | {sh(c.get('sharpe'))} | {shci(c.get('sharpe_ci_gid'))} | "
                f"{c.get('q_bh_roi_date')} | {c.get('q_holm_roi_date')} | "
                f"{'NA' if c.get('mean_hit_rate') is None else f'{c['mean_hit_rate']:.3f}'} | "
                f"{'NA' if c.get('mean_cost') is None else f'{c['mean_cost']:.3f}'} | "
                f"{cents(c.get('clv_mean_c'))} | {'NA' if c.get('mean_exit_price') is None else f'{c['mean_exit_price']:.3f}'} |")
lines.append("")
lines.append("## NBA Threshold Sweep (hold_maker / exit_mm_s1 / exit_mt_s1)")
lines.append("| fold | window | threshold | policy | n | ROI | CI_date | CI_gid | Sharpe | q_BH_date | q_BH_gid |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        for thr in THRESHOLDS:
            for pol in ("hold_maker", "exit_mm_s1", "exit_mt_s1"):
                c = cells_out.get(f"{fn}|NBA|{win}|{thr}|YES|{pol}")
                if c is None:
                    continue
                lines.append(
                    f"| {fn} | {win} | {thr} | {pol} | {c['n']} | {pct(c.get('roi'))} | "
                    f"{cistr(c.get('roi_ci_date'))} | {cistr(c.get('roi_ci_gid'))} | "
                    f"{sh(c.get('sharpe'))} | {c.get('q_bh_roi_date')} | {c.get('q_bh_roi_gid')} |")
lines.append("")
lines.append("## NBA Paired Exit-minus-Hold Diffs (vs hold_maker, same gated rows; strict gate)")
lines.append("| fold | window | exit_policy | n | ROI diff | CI_date | CI_gid | Sharpe diff | q_BH_date | q_Holm_date |")
lines.append("|---|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        for pol in EXIT_POLICIES:
            dc = exit_diff_out.get(f"{fn}|NBA|{win}|strict|{pol}|exit_minus_hold")
            if dc is None:
                continue
            lines.append(
                f"| {fn} | {win} | {pol} | {dc['n']} | {pct(dc.get('roi_diff'))} | "
                f"{cistr(dc.get('roi_diff_ci_date'))} | {cistr(dc.get('roi_diff_ci_gid'))} | "
                f"{sh(dc.get('sharpe_diff'))} | {dc.get('q_bh_diff_date')} | {dc.get('q_holm_diff_date')} |")
lines.append("")
lines.append("## NBA Gate Value-Add (YES minus All; strict gate)")
lines.append("| fold | window | policy | n_gated | ROI diff | CI_date | CI_gid | q_BH_date | q_Holm_date |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        for pol in KEY_POLICIES:
            dc = fix_out.get(f"{fn}|NBA|{win}|strict|{pol}|YES_minus_All")
            if dc is None:
                continue
            lines.append(
                f"| {fn} | {win} | {pol} | {dc['n']} | {pct(dc.get('roi_diff'))} | "
                f"{cistr(dc.get('roi_diff_ci_date'))} | {cistr(dc.get('roi_diff_ci_gid'))} | "
                f"{dc.get('q_bh_diff_date')} | {dc.get('q_holm_diff_date')} |")
lines.append("")
lines.append("## Cross-Sport Port (NHL/NFL, strict FBQ-325 gate, key policies)")
lines.append("| fold | sport | window | policy | n | ROI | CI_date | CI_gid | Sharpe | q_BH_date | q_BH_gid |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fn in ("F1", "F2"):
    for sp in ("NHL", "NFL"):
        for win in ENTRY_WINDOWS:
            for pol in KEY_POLICIES:
                c = cells_out.get(f"{fn}|{sp}|{win}|strict|YES|{pol}")
                if c is None:
                    continue
                lines.append(
                    f"| {fn} | {sp} | {win} | {pol} | {c['n']} | {pct(c.get('roi'))} | "
                    f"{cistr(c.get('roi_ci_date'))} | {cistr(c.get('roi_ci_gid'))} | "
                    f"{sh(c.get('sharpe'))} | {c.get('q_bh_roi_date')} | {c.get('q_bh_roi_gid')} |")
lines.append("")
lines.append("## Sharpe / Variance-Reduction Summary (NBA strict gate, YES)")
lines.append("| fold|window | policy | n | ROI | Sharpe | Sharpe CI_gid | std(ret) | ROI CI_gid |")
lines.append("|---|---|---|---|---|---|---|---|")
for key, v in vr_summary.items():
    for pol in ("hold_maker", "exit_mm_s1", "exit_mt_s1"):
        z = v[pol]
        lines.append(
            f"| {key} | {pol} | {z['n']} | {pct(z['roi'])} | {sh(z['sharpe'])} | "
            f"{shci(z['sharpe_ci_gid'])} | "
            f"{'NA' if z['std_ret'] is None else f'{z['std_ret']:.3f}'} | "
            f"{cistr(z['roi_ci_gid'])} |")
lines.append("")
lines.append("## Gates")
lines.append(f"- EDGE cells: {len(edge_cells)}" + (f" -> `{json.dumps(clean(edge_cells))}`" if edge_cells else ""))
lines.append(f"- DEPLOYABLE FIX cells (gate value-add, YES vs All): {len(fix_cells)}. "
             f"Absolute-ROI-positive FIX cells in both folds: {len(fix_cells_abs_positive)}" +
             (f" ({'; '.join(z['cell'] for z in fix_cells_abs_positive)})" if fix_cells_abs_positive else "") +
             f"; remaining {len(fix_cells_abs_nonpositive)} are non-positive-ROI cells (exit policies lose less than the All baseline). Full list in JSON.")
lines.append(f"- Paired exit-minus-hold diffs significant in both folds: {len(exit_diff_sig)}" +
             (f" ({'; '.join(z['cell'] for z in exit_diff_sig)})" if exit_diff_sig else ""))
lines.append(f"- F3: {f3_note}")
lines.append("")
lines.append("## Interpretation / Next Hypothesis")

def strict_roi(sp, win, pol):
    vals = []
    for fn in ("F1", "F2"):
        c = cells_out.get(f"{fn}|{sp}|{win}|strict|YES|{pol}")
        if c and c.get("roi") is not None:
            vals.append(f"{fn} {pct(c['roi'])} (n={c['n']}, CIg={cistr(c['roi_ci_gid'])}, Sharpe={sh(c['sharpe'])})")
        else:
            vals.append(f"{fn} NA")
    return "; ".join(vals)

lines.append(f"- **EDGE gate: {'True' if edge_gate else 'False'}.** " +
             ("At least one absolute-ROI cell passed both folds; see `edge_cells`." if edge_gate else
              "No pre-registered cell cleared ROI>0 with date- and gid-clustered 95% CI lower bounds >0 and BH q<=0.05 in both folds at n>=50. Strict NBA hold_maker: >12h " + strict_roi("NBA", ">12h", "hold_maker") + "; 4-12h " + strict_roi("NBA", "4-12h", "hold_maker") + ". F2 is strongly positive at strict/tau_0c, but F1 clustered CIs still include 0 even after the looser-threshold power sweep."))
lines.append("- **Pre-tip exit vs hold (hypothesis 1): failed.** Strict NBA exit_mm_s1: >12h " + strict_roi("NBA", ">12h", "exit_mm_s1") + "; 4-12h " + strict_roi("NBA", "4-12h", "exit_mm_s1") + ". Exit_mt_s1 is worse. Exit-minus-hold paired diffs are negative in both folds (F2 strict 95% gid CIs <0), so although exit tightens the per-trade ROI distribution dramatically, the mean turns negative because the entry ask markup plus 1-3c exit spread plus a second fee exceed the locked-in +1-3c CLV. No exit cell has positive ROI in either fold.")
lines.append("- **Power sweep:** exit-matched NBA n_gated from strict to tau_m6c: F1 >12h 105->441, F1 4-12h 140->724; F2 >12h 209->726, F2 4-12h 449->1466. Looser thresholds dilute ROI and F1 CIs still include 0 (e.g. F1 4-12h hold_maker tau_m4c n=564, CIg " + cistr(cells_out.get('F1|NBA|4-12h|tau_m4c|YES|hold_maker', {}).get('roi_ci_gid')) + "). Exit-snapshot matching also censors ~45% of strict-gated rows (lines that moved away from the entry line lack a matching <45m quote), which is adverse selection for a cash-out.")
lines.append(f"- **DEPLOYABLE_FIX gate: {'True' if deployable_fix else 'False'} under the pre-registered gate value-add rule.** {len(fix_cells)} cells pass YES-minus-All in both folds with clustered CIs>0 and BH q<=0.05. Important caveat: {len(fix_cells_abs_nonpositive)} of these {len(fix_cells)} cells are exit policies whose absolute gated ROI is negative in both folds (gate selects less-negative rows vs the All baseline); only {len(fix_cells_abs_positive)} hold cells have positive point ROI in both folds: " + ("; ".join(f"{z['cell']} (F1 ROI={pct(z['F1_roi'])}, F2 ROI={pct(z['F2_roi'])})" for z in fix_cells_abs_positive) if fix_cells_abs_positive else "none") + ". Those hold cells still do not clear EDGE because their own absolute ROI CIs include 0, so this is a reproducible gate selection improvement, not a standalone deployable profitable strategy.")
lines.append("- **Cross-sport port (hypothesis 2):** the strict pooled gate under-fires on NHL (n_gated 8/3 F1, 4/2 F2, all n<50) and has limited F1 power on NFL (n_gated 10/8 F1; F2 186/191). F2 NFL strict hold_maker is positive but CI includes 0: >12h " + strict_roi("NFL", ">12h", "hold_maker") + "; 4-12h " + strict_roi("NFL", "4-12h", "hold_maker") + ". CLV vs price-matched placebo is positive in F1 NHL/NFL and F2 NFL (e.g. F2 NFL >12h diff +1.57c, gid CI [+1.01,+2.17]) but does not translate to a positive absolute ROI CI.")
lines.append("- **Why it likely missed:** (a) F1 gated samples remain too small even at tau_m6c and are censored by exit-snapshot matching; (b) the exit leg pays spread + second fee so locking CLV destroys the edge; (c) the pooled gate is mis-calibrated for NHL and under-powered for NFL F1; (d) the full {len(all_tests)}-test family makes BH q<=0.05 demanding with B=1000 (minimum achievable p=0.000999).")
lines.append("- **Next hypothesis:** carry the nearest <45m snapshot at event|player level (allowing line shifts) to remove exit-snapshot censoring and model executable bid/ask; test maker bid entry (not ask proxy) with queue fills; and train a sport-specific gate for NHL/NFL instead of the pooled gate.")
lines.append("")
lines.append("## Method notes")
lines.append("- Entry ask proxy = window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup (clipped 0-25c); historical asks are proxies, not executable quotes.")
lines.append("- Exit price = clip(<45m consensus no-vig side prob - spread_c/100, 0.01, 0.99); spread stress 1/2/3c applied on the sell side; maker entry fee and maker/taker exit fee applied on respective prices.")
lines.append("- Exact fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.")
lines.append("- CIs: date- and gid-clustered percentile bootstrap (B=1000). Multiplicity: BH and Holm over the full pre-registered family only.")
lines.append("- Zero gid overlap and strict chronological order asserted per fold; Nov 28-29 excluded everywhere.")
lines.append("- No raw row-level prediction dumps retained. No bets, no trading APIs, no credential/env reads, no git commit/push.")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines) + "\n")
log("wrote", OUT_MD)

# ----------------------------- append 5-line summary to MASTER_FINDINGS -----------------------------
def key_nba_line(fn, sp, win, thr, pol):
    c = cells_out.get(f"{fn}|{sp}|{win}|{thr}|YES|{pol}")
    if c is None or c.get("roi") is None:
        return f"{fn} {sp} {win} {thr} {pol}=NA"
    return (f"{fn} {sp} {win} {thr} {pol} n={c['n']} ROI={pct(c['roi'])} "
            f"CIg={cistr(c['roi_ci_gid'])} Sharpe={sh(c['sharpe'])} qBH={c.get('q_bh_roi_gid')}")

nba_strict_parts = []
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        for pol in ("hold_maker", "exit_mm_s1", "exit_mt_s1"):
            nba_strict_parts.append(key_nba_line(fn, "NBA", win, "strict", pol))
loose_parts = []
for fn in ("F1", "F2"):
    for win in ENTRY_WINDOWS:
        c = cells_out.get(f"{fn}|NBA|{win}|tau_m6c|YES|hold_maker")
        if c:
            loose_parts.append(f"{fn} {win} tau_m6c hold_maker n={c['n']} ROI={pct(c['roi'])} CIg={cistr(c['roi_ci_gid'])}")
cross_parts = []
for fn in ("F1", "F2"):
    for sp in ("NHL", "NFL"):
        for win in ENTRY_WINDOWS:
            for pol in ("hold_maker", "exit_mm_s1"):
                c = cells_out.get(f"{fn}|{sp}|{win}|strict|YES|{pol}")
                if c:
                    cross_parts.append(f"{fn} {sp} {win} {pol} n={c['n']} ROI={pct(c.get('roi'))} CIg={cistr(c.get('roi_ci_gid'))}")
clv_line_parts = []
for gkey, au in audit_out.items():
    if gkey.endswith("|strict") and au.get("n_gated", 0) > 0:
        fn_, sp_, win_, _ = gkey.split("|")
        clv_line_parts.append(f"{fn_} {sp_} {win_} diff={cents(au.get('clv_diff_vs_placebo'))} "
                              f"CIg={cistr(au.get('clv_diff_vs_placebo_ci_gid'), False)} n={au.get('n_gated')}")
summary_lines = [
    "## FBQ-355 verified summary",
    f"1. **Verdict:** **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deployable_fix}; FIX is gate selection value-add only: {len(fix_cells_abs_positive)}/{len(fix_cells)} FIX cells have positive absolute point ROI both folds, {len(fix_cells_abs_nonpositive)} are exit cells with negative absolute ROI both folds); 2 pre-registered folds (F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26), zero gid overlap, Nov 28-29 excluded, odds_hist.db read-only URI; 8 policies x exit <45m close vs hold, threshold sweep, cross-sport NHL/NFL strict gate.",
    f"2. **NBA gate sweep & headline (exit-matched):** strict n_gated F1/F2 = " +
    ", ".join(f"{k}={v['n_gated_exit']}" for k, v in gate_counts.items() if k.endswith('|strict') and k.split('|')[1] == 'NBA') +
    f"; loosest tau_m6c n_gated = " +
    ", ".join(f"{k}={v['n_gated_exit']}" for k, v in gate_counts.items() if k.endswith('|tau_m6c') and k.split('|')[1] == 'NBA') +
    f"; strict cells: " + "; ".join(nba_strict_parts) + "; loosest hold_maker: " + "; ".join(loose_parts) + ".",
    f"3. **Exit vs hold / Sharpe (NBA strict):** " +
    "; ".join(
        f"{key} {pol} ROI={pct(v[pol]['roi'])} Sharpe={sh(v[pol]['sharpe'])} std={('NA' if v[pol]['std_ret'] is None else f'{v[pol]['std_ret']:.3f}')}"
        for key, v in vr_summary.items() for pol in ('hold_maker', 'exit_mm_s1', 'exit_mt_s1')) +
    f"; paired exit-minus-hold significant both-fold diffs={len(exit_diff_sig)}.",
    f"4. **Cross-sport strict port + CLV vs price-matched placebo:** " + "; ".join(cross_parts) +
    "; CLV strict: " + "; ".join(clv_line_parts) + "; F3: " + f3_note,
    f"5. **Multiplicity/gates/artifacts:** full-family BH+Holm over {len(all_tests)} estimable tests (planned {planned_family}), BH<=0.05={int(np.sum(qb <= 0.05))}, Holm<=0.05={int(np.sum(qh <= 0.05))}, min BH q={min_bh:.6g}, min Holm q={min_holm:.6g}; EDGE cells={len(edge_cells)}, FIX cells={len(fix_cells)}; artifacts `fbq355_early_window_forward_clv_pretip_exit_and_cross_sport_extension.py/.json/.md`; read-only inputs only, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
]
with open(MASTER, "a") as f:
    f.write("\n" + "\n".join(summary_lines) + "\n")
log("appended 5-line summary to", MASTER)
log("DONE", verdict)
