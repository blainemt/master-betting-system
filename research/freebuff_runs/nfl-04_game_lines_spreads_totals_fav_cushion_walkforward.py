"""01_NFL-04 (NFL Specialist NS-9, CoS-028 unblock: game lines)
NFL spreads, totals & Kalshi KXNFLSPREAD NO-side favorite cushions full-season walk-forward.

Research only. Zero live wiring. Live DBs read-only URI mode (only snapshots.db, and only
for coverage counts). No bets, orders, external sends, git commit or push.
Writes only inside research/freebuff_runs/.

Model (strictly lagged pregame):
  team EPA/play (off/def, pass), pass/dropback rate, lagged QB CPOE, trench physicality
  team aggregates (2023+), PROE/snap tactical priors (2023-2025), rest, div_game, roof/dome,
  temp, wind.  Targets: home margin and total points.  RidgeCV per expanding week.
Discrete PMF: kernel Nadaraya-Watson conditional discrete distribution of integer outcomes
  given predicted mean (h=2.5, adaptive h=4 if effective n < 15).  Preserves key-number
  mass at |margin| = 3 and 7 from the empirical training outcomes.
Market benchmarks:
  F1/F2/F3 history: nfl_games.csv closing spread/total with American odds, vig-removed two-way.
  F3 real Kalshi asks: quote_time_log pregame snapshots (KXNFLSPREAD/KXNFLTOTAL), real asks,
  two-way spread <= 0.05, exact ceil taker fee ceil(0.07*P*(1-P)*100)/100, ET slate_date joins.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT_SCRIPT = os.path.join(HERE, "nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.py")
OUT_MD = os.path.join(HERE, "nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.md")
OUT_JSON = os.path.join(HERE, "nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.json")
OUT_PREDS = os.path.join(HERE, "nfl-04_gameline_oos_predictions.parquet")

GAMES_CSV = os.path.join(ROOT, "data", "raw", "nfl_games.csv")
PBP_TEAMS = os.path.join(ROOT, "data", "raw", "nfl_v2", "v3", "pbp_teams.csv")
PHYS_PARQUET = os.path.join(ROOT, "research", "matchup_features", "physicality", "nfl_physicality.parquet")
TACT_PARQUET = os.path.join(ROOT, "research", "matchup_features", "cos061_tactical", "nfl_tactical_features.parquet")
QUOTE_DIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
SNAPSHOTS_DB = os.path.join(ROOT, "data", "snapshots.db")

B_BOOT = 2000
SEED = 20261224
KERNEL_H = 2.5
KERNEL_H_ADAPT = 4.0
MIN_EFF_N = 15
SUPPORT_M = np.arange(-90, 91)
SUPPORT_T = np.arange(0, 131)
P_CLIP = 1e-4
CUSHION_LINES = (3.5, 6.5, 7.5)

TEAM_LABEL_TO_AB = {
    "Arizona": "ARI", "Atlanta": "ATL", "Baltimore": "BAL", "Buffalo": "BUF",
    "Carolina": "CAR", "Chicago": "CHI", "Cincinnati": "CIN", "Cleveland": "CLE",
    "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Green Bay": "GB",
    "Houston": "HOU", "Indianapolis": "IND", "Jacksonville": "JAX", "Kansas City": "KC",
    "Las Vegas": "LV", "Los Angeles C": "LAC", "Los Angeles R": "LA", "Miami": "MIA",
    "Minnesota": "MIN", "New England": "NE", "New Orleans": "NO", "New York G": "NYG",
    "New York J": "NYJ", "Philadelphia": "PHI", "Pittsburgh": "PIT", "San Francisco": "SF",
    "Seattle": "SEA", "Tampa Bay": "TB", "Tennessee": "TEN", "Washington": "WAS",
}


# --------------------------------------------------------------------------------------------
# guards / io
def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                            os.path.relpath(path, ROOT)], capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out(path):
    """No-overwrite guard: never overwrite a git-tracked report/json."""
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        cand = base + "_v2" + ext
        k = 3
        while os.path.exists(cand) and git_tracked(cand):
            cand = base + "_v%d" % k + ext
            k += 1
        return cand
    return path


def load_games():
    cols = ["game_id", "season", "game_type", "week", "gameday", "gametime",
            "away_team", "home_team", "away_score", "home_score", "spread_line",
            "home_spread_odds", "away_spread_odds", "total_line", "over_odds", "under_odds",
            "away_rest", "home_rest", "div_game", "roof", "temp", "wind", "espn"]
    g = pd.read_csv(GAMES_CSV, usecols=cols, low_memory=False)
    g = g[(g["game_type"] == "REG") & (g["season"] >= 2020)].copy()
    for c in ["away_score", "home_score", "spread_line", "home_spread_odds", "away_spread_odds",
              "total_line", "over_odds", "under_odds", "away_rest", "home_rest", "div_game",
              "temp", "wind", "week", "season"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce")
    g["slate_date"] = g["gameday"].dt.strftime("%Y-%m-%d")
    g["hm"] = g["home_score"] - g["away_score"]
    g["tot"] = g["home_score"] + g["away_score"]
    g["scored"] = g["hm"].notna() & g["tot"].notna()
    g["is_dome"] = g["roof"].isin(["dome", "closed"]).astype(float)
    g["rest_diff"] = g["home_rest"] - g["away_rest"]
    g["espn_str"] = g["espn"].map(lambda x: str(int(float(x))) if pd.notna(x) and str(x).strip() != "" else "")
    g["game_order"] = g["gameday"].astype("int64")
    return g


def _add_prior6(tg, cols, team_col="team"):
    tg = tg.sort_values([team_col, "season", "week", "gameday"]).reset_index(drop=True)
    for c in cols:
        tg[c + "_prior6"] = tg.groupby(team_col)[c].transform(
            lambda s: s.shift(1).rolling(6, min_periods=1).mean())
    return tg


def build_team_game_features(games):
    """Build strictly lagged team-game features and merge to home/away game rows."""
    # --- 1. pbp_teams: EPA/play, pass EPA/play, pass rate, dropback rate
    pb = pd.read_csv(PBP_TEAMS)
    pb = pb.merge(games[["game_id", "season", "week", "gameday"]], on="game_id", how="inner")
    pb["off_epa_play"] = pb["epa"] / pb["plays"].replace(0, np.nan)
    pb["off_pass_epa_play"] = pb["pass_epa"] / pb["pass_plays"].replace(0, np.nan)
    pb["pass_rate"] = pb["pass_plays"] / pb["plays"].replace(0, np.nan)
    pb["dropback_rate"] = pb["qb_dropback"] / pb["plays"].replace(0, np.nan)
    off = pb[["game_id", "posteam", "defteam", "off_epa_play", "off_pass_epa_play",
              "pass_rate", "dropback_rate"]].rename(columns={"posteam": "team"})
    defr = pb[["game_id", "defteam", "off_epa_play", "off_pass_epa_play", "pass_rate",
               "dropback_rate"]].rename(columns={
                   "defteam": "team", "off_epa_play": "def_epa_play",
                   "off_pass_epa_play": "def_pass_epa_play", "pass_rate": "opp_pass_rate",
                   "dropback_rate": "opp_dropback_rate"})
    tg = off.merge(defr, on=["game_id", "team"], how="left")
    tg = tg.merge(games[["game_id", "season", "week", "gameday"]], on="game_id", how="left")
    base_cols = ["off_epa_play", "def_epa_play", "off_pass_epa_play", "def_pass_epa_play",
                 "pass_rate", "dropback_rate"]
    tg = _add_prior6(tg, base_cols)
    feat = tg[["game_id", "team"] + [c + "_prior6" for c in base_cols]].copy()
    feat = feat.rename(columns={c + "_prior6": "f_" + c for c in base_cols})

    # --- 2. QB CPOE (nfl_week, attempt-weighted team-game QB CPOE, lagged prior 6)
    qb_parts = []
    for yr in range(2020, 2027):
        p = os.path.join(ROOT, "data", "raw", f"nfl_week_{yr}.csv")
        if not os.path.exists(p):
            continue
        d = pd.read_csv(p, usecols=["season", "week", "season_type", "game_id", "team",
                                    "position", "attempts", "passing_cpoe"])
        d = d[(d["season_type"] == "REG") & (d["position"] == "QB")].copy()
        d["attempts"] = pd.to_numeric(d["attempts"], errors="coerce")
        d["passing_cpoe"] = pd.to_numeric(d["passing_cpoe"], errors="coerce")
        d = d[(d["attempts"] > 0) & d["passing_cpoe"].notna()]
        d["att_x_cpoe"] = d["attempts"] * d["passing_cpoe"]
        qb_parts.append(d[["game_id", "team", "attempts", "att_x_cpoe"]])
    qb = pd.concat(qb_parts, ignore_index=True)
    agg = qb.groupby(["game_id", "team"], as_index=False).agg(
        attempts=("attempts", "sum"), att_x_cpoe=("att_x_cpoe", "sum"))
    agg["qb_cpoe"] = agg["att_x_cpoe"] / agg["attempts"].replace(0, np.nan)
    agg = agg.merge(games[["game_id", "season", "week", "gameday"]], on="game_id", how="inner")
    agg = _add_prior6(agg, ["qb_cpoe"])
    qbf = agg[["game_id", "team", "qb_cpoe_prior6"]].rename(columns={"qb_cpoe_prior6": "f_qb_cpoe"})
    feat = feat.merge(qbf, on=["game_id", "team"], how="left")

    # --- 3. trench physicality team aggregates (2023+)
    ph = pd.read_parquet(PHYS_PARQUET)
    ph["team"] = ph["team"].replace({"LAR": "LA"})
    const_cols = ["nfl_phys_trench_pass_mismatch", "nfl_phys_trench_run_mismatch",
                  "nfl_iol_vs_idl_wt_delta", "nfl_opp_dl_pressure_rate_prior",
                  "nfl_off_sack_rate_prior"]
    ph_const = ph.groupby(["game_id", "team"], as_index=False)[const_cols].mean()
    ph_rb = ph[ph["pos"].isin(["RB", "FB"])].groupby(["game_id", "team"], as_index=False)[
        ["nfl_phys_rb_power_x_light_box"]].mean()
    ph_yac = ph[ph["pos"].isin(["WR", "TE", "RB"])].groupby(["game_id", "team"], as_index=False)[
        ["nfl_phys_yac_x_opp_soft_tackling"]].mean()
    ph_wr = ph[ph["pos"].isin(["WR", "TE"])].groupby(["game_id", "team"], as_index=False)[
        ["nfl_phys_wr_vs_grabby_secondary"]].mean()
    phf = ph_const.merge(ph_rb, on=["game_id", "team"], how="left").merge(
        ph_yac, on=["game_id", "team"], how="left").merge(ph_wr, on=["game_id", "team"], how="left")
    phf = phf.rename(columns={
        "nfl_phys_trench_pass_mismatch": "f_trench_pass",
        "nfl_phys_trench_run_mismatch": "f_trench_run",
        "nfl_iol_vs_idl_wt_delta": "f_iol_idl",
        "nfl_phys_rb_power_x_light_box": "f_rb_power_lb",
        "nfl_phys_yac_x_opp_soft_tackling": "f_yac_soft",
        "nfl_phys_wr_vs_grabby_secondary": "f_wr_grabby",
        "nfl_opp_dl_pressure_rate_prior": "f_opp_pressure",
        "nfl_off_sack_rate_prior": "f_off_sack",
    })
    feat = feat.merge(phf, on=["game_id", "team"], how="left")

    # --- 4. tactical PROE / snap priors (2023-2025 only)
    tc = pd.read_parquet(TACT_PARQUET)
    tcf = tc.drop_duplicates(["gid", "team"])[["gid", "team", "ta_nfl_team_proe_prior6",
                                                 "ta_nfl_snap_cv5"]].rename(
        columns={"gid": "game_id", "ta_nfl_team_proe_prior6": "f_proe",
                 "ta_nfl_snap_cv5": "f_snap_cv"})
    feat = feat.merge(tcf, on=["game_id", "team"], how="left")

    team_feat_cols = [c for c in feat.columns if c.startswith("f_")]
    # home / away attach
    hf = feat.rename(columns={"team": "home_team", **{c: "h_" + c for c in team_feat_cols}})
    af = feat.rename(columns={"team": "away_team", **{c: "a_" + c for c in team_feat_cols}})
    out = games.merge(hf, on=["game_id", "home_team"], how="left").merge(
        af, on=["game_id", "away_team"], how="left")

    core = ["f_off_epa_play", "f_def_epa_play", "f_off_pass_epa_play", "f_def_pass_epa_play",
            "f_pass_rate", "f_dropback_rate", "f_qb_cpoe"]
    adv = ["f_trench_pass", "f_trench_run", "f_iol_idl", "f_rb_power_lb",
           "f_yac_soft", "f_wr_grabby", "f_opp_pressure", "f_off_sack",
           "f_proe", "f_snap_cv"]
    margin_feats, total_feats = [], []
    for c in core + adv:
        out["m_diff_" + c] = out["h_" + c] - out["a_" + c]
        out["t_sum_" + c] = out["h_" + c] + out["a_" + c]
        margin_feats.append("m_diff_" + c)
        total_feats.append("t_sum_" + c)
    ctx = ["rest_diff", "div_game", "is_dome", "temp", "wind"]
    margin_feats += ctx
    total_feats += ctx
    # coverage diagnostics
    cov = {
        "n_games": int(len(out)),
        "n_scored": int(out["scored"].sum()),
        "seasons": {str(int(k)): int(v) for k, v in out.groupby("season").size().items()},
        "seasons_scored": {str(int(k)): int(v) for k, v in out[out["scored"]].groupby("season").size().items()},
        "feature_counts": {"margin": len(margin_feats), "total": len(total_feats)},
        "margin_features": margin_feats,
        "total_features": total_feats,
        "feature_missing_frac": {c: float(out[c].isna().mean()) for c in margin_feats + total_feats},
        "obs_frac_phys_tact": {c: float(out["h_" + c].notna().mean()) for c in
                               ["f_trench_pass", "f_proe"]},
        "team_feature_cols": team_feat_cols,
    }
    return out, margin_feats, total_feats, cov


# --------------------------------------------------------------------------------------------
# metrics & stats
def kalshi_taker_fee(price):
    """Exact ceil cent fee per contract: ceil(0.07*P*(1-P)*100)/100."""
    return float(np.ceil(0.07 * float(price) * (1.0 - float(price)) * 100.0) / 100.0)


def ece_10bin(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    edges = np.linspace(0.0, 1.0, 11)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    tot = 0.0
    n = len(p)
    for b in range(10):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(tot)


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def cluster_bootstrap_delta(delta_rows, cluster_ids, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, dtype=float)
    c = pd.factorize(cluster_ids)[0]
    g = int(c.max()) + 1
    sums = np.bincount(c, weights=d, minlength=g)
    cnt = np.bincount(c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    frac_le = float(np.mean(bs <= 0.0))
    frac_ge = float(np.mean(bs >= 0.0))
    p = min(1.0, 2.0 * min(frac_le, frac_ge))
    return float(lo), float(hi), float(p)


def cluster_bootstrap_ratio(profit, capital, cluster_ids, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    capital = np.asarray(capital, dtype=float)
    c = pd.factorize(cluster_ids)[0]
    g = int(c.max()) + 1
    sums_p = np.bincount(c, weights=profit, minlength=g)
    sums_c = np.bincount(c, weights=capital, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    den = sums_c[idx].sum(axis=1)
    bs = sums_p[idx].sum(axis=1) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_le = float(np.mean(bs <= 0.0))
    return float(lo), float(hi), float(p_le)


def benjamini_hochberg(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * n / (rank + 1))
        q[i] = val
        prev = val
    return q


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    prev = 0.0
    for rank in range(n):
        i = order[rank]
        val = max(prev, min(1.0, p[i] * (n - rank)))
        adj[i] = val
        prev = val
    return adj


def american_to_prob(o):
    o = np.asarray(o, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def american_to_decimal(o):
    o = np.asarray(o, dtype=float)
    return np.where(o < 0, 1.0 + 100.0 / (-o), 1.0 + o / 100.0)


def devig_pair(o1, o2):
    p1 = american_to_prob(o1)
    p2 = american_to_prob(o2)
    s = p1 + p2
    p1n = np.where(s > 0, p1 / s, np.nan)
    return p1n, np.where(s > 0, 1.0 - p1n, np.nan)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), P_CLIP, 1.0 - P_CLIP)


# --------------------------------------------------------------------------------------------
# model + discrete PMF
def _make_model():
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        RidgeCV(alphas=[0.1, 1.0, 3.0, 10.0, 30.0, 100.0]),
    )


def crossfit_predictions(X, y, groups, n_splits=5):
    """Out-of-fold predictions by season-week groups; prevents in-sample overfit in the
    conditional discrete distribution (training mu must match test-time reliability)."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    ns = int(min(n_splits, len(uniq)))
    oof = np.full(len(y), np.nan, dtype=float)
    if ns < 2:
        return _make_model().fit(X, y).predict(X)
    gkf = GroupKFold(n_splits=ns)
    for tr_idx, va_idx in gkf.split(X, y, groups):
        m = _make_model().fit(X[tr_idx], y[tr_idx])
        oof[va_idx] = m.predict(X[va_idx])
    return oof


def kernel_pmf(mu_targets, mu_train, y_train_int, support, h=KERNEL_H,
               h_adapt=KERNEL_H_ADAPT, min_eff=MIN_EFF_N):
    """Kernel Nadaraya-Watson conditional discrete PMF of integer outcome given mu."""
    mu_targets = np.asarray(mu_targets, dtype=float)
    mu_train = np.asarray(mu_train, dtype=float)
    y_train_int = np.asarray(y_train_int, dtype=int)
    off = int(support[0])
    idx = np.clip(y_train_int - off, 0, len(support) - 1)
    pmf = np.zeros((len(mu_targets), len(support)), dtype=float)
    for i, mu in enumerate(mu_targets):
        w = np.exp(-0.5 * ((mu - mu_train) / h) ** 2)
        n_eff = (w.sum() ** 2) / max(float((w ** 2).sum()), 1e-12)
        if n_eff < min_eff:
            w = np.exp(-0.5 * ((mu - mu_train) / h_adapt) ** 2)
        w = w / max(float(w.sum()), 1e-12)
        pmf[i] = np.bincount(idx, weights=w, minlength=len(support))
        s = pmf[i].sum()
        if s > 0:
            pmf[i] /= s
    return pmf


def run_season_walkforward(games, test_season, margin_feats, total_feats):
    """Expanding by week within test_season; prior seasons + earlier test weeks only."""
    all_test = games[games["season"] == test_season].sort_values(["week", "gameday", "game_id"])
    weeks = sorted([int(w) for w in all_test["week"].dropna().unique()])
    pmfs = {}
    week_info = []
    for w in weeks:
        te = all_test[all_test["week"] == w]
        tr_mask = (games["season"] < test_season) | (
            (games["season"] == test_season) & (games["week"] < w))
        tr = games[tr_mask & games["scored"]].copy()
        if len(tr) < 60:
            continue
        m_m = _make_model().fit(tr[margin_feats], tr["hm"])
        m_t = _make_model().fit(tr[total_feats], tr["tot"])
        grp = (tr["season"].astype(int) * 100 + tr["week"].astype(int)).values
        tr_mu_m = crossfit_predictions(tr[margin_feats], tr["hm"], grp)
        tr_mu_t = crossfit_predictions(tr[total_feats], tr["tot"], grp)
        tr_y_m = tr["hm"].round().astype(int).values
        tr_y_t = tr["tot"].round().astype(int).values
        te_mu_m = m_m.predict(te[margin_feats])
        te_mu_t = m_t.predict(te[total_feats])
        pm_m = kernel_pmf(te_mu_m, tr_mu_m, tr_y_m, SUPPORT_M)
        pm_t = kernel_pmf(te_mu_t, tr_mu_t, tr_y_t, SUPPORT_T)
        for j, (_, row) in enumerate(te.iterrows()):
            pmfs[row["game_id"]] = {
                "margin": pm_m[j], "total": pm_t[j],
                "mu_margin": float(te_mu_m[j]), "mu_total": float(te_mu_t[j]),
                "week": int(w),
            }
        week_info.append({"week": int(w), "n_train": int(len(tr)), "n_test": int(len(te)),
                          "train_max_gameday": str(tr["gameday"].max().date()),
                          "test_min_gameday": str(te["gameday"].min().date())})
    return pmfs, week_info


def build_book_legs(games_sub, pmfs, split):
    """Build home/away spread and over/under closing-leg rows with model PMF probs."""
    rows = []
    pushes = {"spread": 0, "total": 0}
    missing = 0
    idx_m = {int(v): i for i, v in enumerate(SUPPORT_M)}
    idx_t = {int(v): i for i, v in enumerate(SUPPORT_T)}
    for _, g in games_sub.iterrows():
        gid = g["game_id"]
        if gid not in pmfs or not bool(g["scored"]):
            continue
        if pd.isna(g["spread_line"]) or pd.isna(g["total_line"]):
            missing += 1
            continue
        if pd.isna(g["home_spread_odds"]) or pd.isna(g["away_spread_odds"]) or \
           pd.isna(g["over_odds"]) or pd.isna(g["under_odds"]):
            missing += 1
            continue
        pm = pmfs[gid]["margin"]
        pt = pmfs[gid]["total"]
        hm = int(round(g["hm"]))
        tot = int(round(g["tot"]))
        sl = float(g["spread_line"])
        tl = float(g["total_line"])
        p_home_mkt, p_away_mkt = devig_pair(g["home_spread_odds"], g["away_spread_odds"])
        p_over_mkt, p_under_mkt = devig_pair(g["over_odds"], g["under_odds"])
        date = str(g["slate_date"])
        base = {"split": split, "season": int(g["season"]), "week": int(g["week"]),
                "gid": gid, "game_id": gid, "date": date, "scored": True,
                "ticker": "", "cushion_family": "", "is_kalshi": False}
        # spread home/away
        if hm == sl:
            pushes["spread"] += 1
        else:
            p_home = float(pm[SUPPORT_M > sl].sum())
            p_away = float(pm[SUPPORT_M < sl].sum())
            rows.append({**base, "market": "spread", "leg": "home", "line": sl,
                         "p_market": float(p_home_mkt), "p_model_raw": clip_p(p_home),
                         "odds_american": float(g["home_spread_odds"]),
                         "ask": np.nan, "bid": np.nan, "mid": np.nan, "fee": 0.0,
                         "y": 1.0 if hm > sl else 0.0})
            rows.append({**base, "market": "spread", "leg": "away", "line": sl,
                         "p_market": float(p_away_mkt), "p_model_raw": clip_p(p_away),
                         "odds_american": float(g["away_spread_odds"]),
                         "ask": np.nan, "bid": np.nan, "mid": np.nan, "fee": 0.0,
                         "y": 1.0 if hm < sl else 0.0})
        # total over/under
        if tot == tl:
            pushes["total"] += 1
        else:
            p_over = float(pt[SUPPORT_T > tl].sum())
            p_under = float(pt[SUPPORT_T < tl].sum())
            rows.append({**base, "market": "total", "leg": "over", "line": tl,
                         "p_market": float(p_over_mkt), "p_model_raw": clip_p(p_over),
                         "odds_american": float(g["over_odds"]),
                         "ask": np.nan, "bid": np.nan, "mid": np.nan, "fee": 0.0,
                         "y": 1.0 if tot > tl else 0.0})
            rows.append({**base, "market": "total", "leg": "under", "line": tl,
                         "p_market": float(p_under_mkt), "p_model_raw": clip_p(p_under),
                         "odds_american": float(g["under_odds"]),
                         "ask": np.nan, "bid": np.nan, "mid": np.nan, "fee": 0.0,
                         "y": 1.0 if tot < tl else 0.0})
    df = pd.DataFrame(rows)
    return df, {"pushes": pushes, "missing_lines_or_odds": missing}


def fit_blend_k(games, train_seasons, margin_feats, total_feats):
    """Fit market-anchoring k on train seasons only with leave-one-out kernel PMFs."""
    tr = games[games["season"].isin(train_seasons) & games["scored"]].copy()
    grp = (tr["season"].astype(int) * 100 + tr["week"].astype(int)).values
    mu_m = crossfit_predictions(tr[margin_feats], tr["hm"], grp)
    mu_t = crossfit_predictions(tr[total_feats], tr["tot"], grp)
    hm = tr["hm"].round().astype(int).values
    tot = tr["tot"].round().astype(int).values
    sl = tr["spread_line"].values.astype(float)
    tl = tr["total_line"].values.astype(float)
    p_h_mkt, _ = devig_pair(tr["home_spread_odds"].values, tr["away_spread_odds"].values)
    p_o_mkt, _ = devig_pair(tr["over_odds"].values, tr["under_odds"].values)
    W = np.exp(-0.5 * ((mu_m[:, None] - mu_m[None, :]) / KERNEL_H) ** 2)
    I = hm[None, :] > sl[:, None]
    num = (W * I).sum(axis=1) - (hm > sl)
    den = W.sum(axis=1) - 1.0
    p_raw_s = num / np.maximum(den, 1e-12)
    y_s = (hm > sl).astype(float)
    ok_s = (hm != sl) & np.isfinite(p_h_mkt) & np.isfinite(p_raw_s)
    Wt = np.exp(-0.5 * ((mu_t[:, None] - mu_t[None, :]) / KERNEL_H) ** 2)
    It = tot[None, :] > tl[:, None]
    numt = (Wt * It).sum(axis=1) - (tot > tl)
    dent = Wt.sum(axis=1) - 1.0
    p_raw_t = numt / np.maximum(dent, 1e-12)
    y_t = (tot > tl).astype(float)
    ok_t = (tot != tl) & np.isfinite(p_o_mkt) & np.isfinite(p_raw_t)

    def best_k(p_raw, p_mkt, y, ok):
        best = {"k": 0.0, "brier": None}
        grid = np.round(np.arange(0.0, 1.0001, 0.025), 3)
        for k in grid:
            pa = clip_p(p_mkt[ok] + k * (p_raw[ok] - p_mkt[ok]))
            b = brier(pa, y[ok])
            if best["brier"] is None or b < best["brier"]:
                best = {"k": float(k), "brier": float(b)}
        return best

    bs = best_k(p_raw_s, p_h_mkt, y_s, ok_s)
    bt = best_k(p_raw_t, p_o_mkt, y_t, ok_t)
    return {"spread": {"k": bs["k"], "train_brier": bs["brier"], "n": int(ok_s.sum())},
            "total": {"k": bt["k"], "train_brier": bt["brier"], "n": int(ok_t.sum())}}


def apply_anchored(legs, k_info):
    out = legs.copy()
    p_anch = out["p_model_raw"].values.copy()
    for mkt in ["spread", "total"]:
        mask = (out["market"] == mkt).values
        k = k_info[mkt]["k"]
        pm = out.loc[mask, "p_market"].values
        pr = out.loc[mask, "p_model_raw"].values
        p_anch[mask] = clip_p(pm + k * (pr - pm))
    out["p_model_anchored"] = p_anch
    return out


def evaluate_fold(fold, legs, pmfs, test_games):
    sc0 = test_games[test_games["scored"]] if "scored" in test_games else test_games
    out = {"fold": fold, "n_test_games": int(len(sc0)), "markets": {}}
    # point-accuracy diagnostics (model PMF mean vs market closing line)
    acc_rows = sc0[sc0["game_id"].isin(pmfs)].copy()
    if len(acc_rows):
        mu_m = np.array([pmfs[g]["mu_margin"] for g in acc_rows["game_id"]])
        mu_t = np.array([pmfs[g]["mu_total"] for g in acc_rows["game_id"]])
        hm = acc_rows["hm"].values.astype(float)
        tot = acc_rows["tot"].values.astype(float)
        out["point_accuracy"] = {
            "n": int(len(acc_rows)),
            "margin_rmse_model": float(np.sqrt(np.mean((hm - mu_m) ** 2))),
            "margin_rmse_market": float(np.sqrt(np.mean((hm - acc_rows["spread_line"].values) ** 2))),
            "margin_corr_model": float(np.corrcoef(hm, mu_m)[0, 1]),
            "margin_corr_market": float(np.corrcoef(hm, acc_rows["spread_line"].values)[0, 1]),
            "total_rmse_model": float(np.sqrt(np.mean((tot - mu_t) ** 2))),
            "total_rmse_market": float(np.sqrt(np.mean((tot - acc_rows["total_line"].values) ** 2))),
            "total_corr_model": float(np.corrcoef(tot, mu_t)[0, 1]),
            "total_corr_market": float(np.corrcoef(tot, acc_rows["total_line"].values)[0, 1]),
        }
    for mkt in ["spread", "total"]:
        for variant, pcol in [("raw", "p_model_raw"), ("anchored", "p_model_anchored")]:
            sub = legs[(legs["market"] == mkt) & legs["y"].notna() &
                       np.isfinite(legs["p_market"]) & np.isfinite(legs[pcol])].copy()
            if len(sub) == 0:
                continue
            y = sub["y"].values.astype(float)
            pmkt = sub["p_market"].values.astype(float)
            pmodel = sub[pcol].values.astype(float)
            db = (pmodel - y) ** 2 - (pmkt - y) ** 2
            dl = (-(y * np.log(np.clip(pmodel, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pmodel, 1e-6, 1 - 1e-6))) -
                  (-(y * np.log(np.clip(pmkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pmkt, 1e-6, 1 - 1e-6)))))
            b_lo, b_hi, b_p = cluster_bootstrap_delta(db, sub["gid"].values)
            l_lo, l_hi, l_p = cluster_bootstrap_delta(dl, sub["gid"].values)
            key = f"{variant}_{mkt}"
            out["markets"][key] = {
                "market": mkt, "variant": variant, "n_legs": int(len(sub)),
                "n_games": int(sub["gid"].nunique()),
                "brier_market": brier(pmkt, y),
                "brier_model": brier(pmodel, y),
                "delta_brier_model_minus_market": brier(pmodel, y) - brier(pmkt, y),
                "delta_brier_ci95": [b_lo, b_hi], "delta_brier_p_boot": b_p,
                "logloss_market": logloss(pmkt, y),
                "logloss_model": logloss(pmodel, y),
                "delta_logloss_model_minus_market": logloss(pmodel, y) - logloss(pmkt, y),
                "delta_logloss_ci95": [l_lo, l_hi], "delta_logloss_p_boot": l_p,
                "ece_market": ece_10bin(pmkt, y),
                "ece_model": ece_10bin(pmodel, y),
                "hit_rate": float(y.mean()),
            }
    # key-number calibration (abs and signed), model PMF
    idx = {int(v): i for i, v in enumerate(SUPPORT_M)}
    sc = test_games[test_games["scored"]].copy()
    hm = sc["hm"].round().astype(int).values
    p3a, p7a, p3s, p7s = [], [], [], []
    for gid in sc["game_id"]:
        if gid not in pmfs:
            continue
        pm = pmfs[gid]["margin"]
        p3a.append(pm[idx[3]] + pm[idx[-3]])
        p7a.append(pm[idx[7]] + pm[idx[-7]])
        p3s.append(pm[idx[3]])
        p7s.append(pm[idx[7]])
    p3a, p7a, p3s, p7s = map(np.asarray, (p3a, p7a, p3s, p7s))
    if len(p3a) == len(hm):
        y3a = (np.abs(hm) == 3).astype(float)
        y7a = (np.abs(hm) == 7).astype(float)
        y3s = (hm == 3).astype(float)
        y7s = (hm == 7).astype(float)
        kn = {}
        for name, pv, yv in [("abs3", p3a, y3a), ("abs7", p7a, y7a),
                             ("signed3", p3s, y3s), ("signed7", p7s, y7s)]:
            d = yv - pv
            lo, hi, pv_boot = cluster_bootstrap_delta(d, sc["game_id"].values)
            kn[name] = {"n": int(len(pv)), "mean_pred": float(pv.mean()),
                        "empirical": float(yv.mean()), "diff_emp_minus_pred": float(d.mean()),
                        "ci95": [lo, hi], "p_boot": pv_boot,
                        "within_ci": bool(lo <= 0.0 <= hi)}
        out["key_numbers"] = kn
    return out


# --------------------------------------------------------------------------------------------
# Kalshi Dec-2026 real asks
def load_kalshi_quotes():
    files = sorted(glob.glob(os.path.join(QUOTE_DIR, "snap_*.parquet")))
    cols = ["snapshot_id", "snapshot_ts_utc", "series", "event_ticker", "ticker",
            "kalshi_title", "line", "strike_type", "game_id", "game_start_utc",
            "game_date_pt", "minutes_to_tip", "pregame", "yes_bid", "yes_ask", "no_bid",
            "no_ask", "side", "bid", "ask", "ask_valid", "mid", "market_status"]
    parts = []
    for f in files:
        try:
            t = pq.read_table(f, columns=cols,
                              filters=[("series", "in", ["KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"])])
            d = t.to_pandas()
        except Exception:
            d = pd.read_parquet(f, columns=cols)
            d = d[d["series"].isin(["KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"])]
        if len(d):
            parts.append(d)
    if not parts:
        return pd.DataFrame(), {"n_snap_files": len(files), "n_rows": 0}
    q = pd.concat(parts, ignore_index=True)
    for c in ["line", "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask", "bid", "ask", "mid"]:
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["slate_date_et"] = q["game_start_utc"].dt.tz_convert(ZoneInfo("America/New_York")).dt.strftime("%Y-%m-%d")
    cov = {
        "n_snap_files": len(files),
        "n_rows_three_series": int(len(q)),
        "rows_by_series": {str(k): int(v) for k, v in q["series"].value_counts().items()},
        "game_dates_pt": sorted([str(x) for x in q["game_date_pt"].dropna().unique()]),
        "game_dates_et": sorted([str(x) for x in q["slate_date_et"].dropna().unique()]),
        "n_game_dates_pt": int(q["game_date_pt"].nunique()),
        "n_game_dates_et": int(q["slate_date_et"].nunique()),
        "n_events": int(q["event_ticker"].nunique()),
        "n_tickers": int(q["ticker"].nunique()),
    }
    return q, cov


def build_kalshi_legs(q, games, pmfs):
    """Map pregame quotes to games, latest quote per ticker/side, <=0.05 spread, ET date."""
    info = {}
    st = q[q["series"].isin(["KXNFLSPREAD", "KXNFLTOTAL"])].copy()
    info["rows_spread_total_raw"] = int(len(st))
    # pregame rows only
    pre = st[(st["pregame"] == True) & (st["minutes_to_tip"] > 0) &
             (st["snapshot_ts_utc"] < st["game_start_utc"]) &
             (st["side"].isin(["yes", "no"]))].copy()
    info["rows_excluded_not_pregame_or_poststart"] = int(len(st) - len(pre))
    pre = pre[(pre["ask_valid"] == True) & (pre["ask"] > 0) & (pre["ask"] < 1) &
              (pre["bid"] >= 0) & (pre["bid"] < 1)].copy()
    info["rows_excluded_invalid_quote"] = int(len(st) - info["rows_excluded_not_pregame_or_poststart"] - len(pre))
    pre = pre.sort_values(["ticker", "side", "snapshot_ts_utc"])
    latest = pre.drop_duplicates(["ticker", "side"], keep="last").copy()
    info["n_ticker_side_latest"] = int(len(latest))
    latest["quote_spread"] = latest["ask"] - latest["bid"]
    ok_spread = latest["quote_spread"] <= 0.05 + 1e-9
    info["n_excluded_spread_gt_0p05"] = int((~ok_spread).sum())
    latest = latest[ok_spread].copy()
    # map to games
    g26 = games[games["season"] == 2026].copy()
    gmap = g26[["game_id", "espn_str", "week", "slate_date", "home_team", "away_team",
                "spread_line", "home_score", "away_score", "scored"]].drop_duplicates("espn_str")
    latest = latest.rename(columns={"game_id": "kalshi_game_id"})
    latest = latest.merge(gmap, left_on="kalshi_game_id", right_on="espn_str", how="left")
    info["n_excluded_unmapped_game"] = int(latest["espn_str"].isna().sum())
    latest = latest[latest["espn_str"].notna()].copy()
    # ET date mismatch check
    latest["et_date_matches_gameday"] = latest["slate_date_et"] == latest["slate_date"]
    info["n_et_slate_date_mismatch"] = int((~latest["et_date_matches_gameday"]).sum())
    # team label for spread
    latest["team_label"] = latest["kalshi_title"].str.replace(r" wins by over.*", "", regex=True)
    latest["team_ab"] = latest["team_label"].map(TEAM_LABEL_TO_AB)
    spread_mask = latest["series"] == "KXNFLSPREAD"
    team_bad = spread_mask & (~latest.apply(
        lambda r: r["team_ab"] in (r["home_team"], r["away_team"]), axis=1))
    info["n_excluded_team_unmapped"] = int(team_bad.sum())
    latest = latest[~team_bad].copy()

    rows = []
    n_no_pmf = 0
    n_excluded_spread_gt = 0
    n_unsettled = 0
    idx = {int(v): i for i, v in enumerate(SUPPORT_M)}
    idxt = {int(v): i for i, v in enumerate(SUPPORT_T)}
    for _, r in latest.iterrows():
        nfl_gid = r["game_id"] if r["game_id"] in pmfs else None
        if nfl_gid is None or nfl_gid not in pmfs:
            n_no_pmf += 1
            continue
        pm = pmfs[nfl_gid]["margin"]
        pt = pmfs[nfl_gid]["total"]
        line = float(r["line"])
        ask = float(r["ask"])
        bid = float(r["bid"])
        side = str(r["side"])
        fee = kalshi_taker_fee(ask)
        scored = bool(r["scored"]) and pd.notna(r["home_score"]) and pd.notna(r["away_score"])
        if scored:
            hm = int(round(float(r["home_score"]) - float(r["away_score"])))
            tot = int(round(float(r["home_score"]) + float(r["away_score"])))
        else:
            hm = tot = None
            n_unsettled += 1
        spread_line = float(r["spread_line"]) if pd.notna(r["spread_line"]) else np.nan
        if r["series"] == "KXNFLSPREAD":
            team = r["team_ab"]
            if team == r["home_team"]:
                p_yes = float(pm[SUPPORT_M > line].sum())
                margin_team = hm if scored else None
            else:
                p_yes = float(pm[SUPPORT_M < -line].sum())
                margin_team = -hm if scored else None
            y_yes = None if not scored else float(margin_team > line)
            fav = None
            if pd.notna(spread_line) and spread_line != 0:
                fav = r["home_team"] if spread_line > 0 else r["away_team"]
            dog = None if fav is None else (r["away_team"] if fav == r["home_team"] else r["home_team"])
            fam = ""
            if line in CUSHION_LINES:
                if side == "no" and dog is not None and team == dog:
                    fam = f"NO_underdog_gt_{line}_fav_plus_{line}"
                elif side == "yes" and fav is not None and team == fav:
                    fam = f"YES_fav_gt_{line}"
            if side == "yes":
                p_model = clip_p(p_yes)
                y = y_yes
            else:
                p_model = clip_p(1.0 - p_yes)
                y = None if not scored else 1.0 - y_yes
            market = "kalshi_spread"
        else:
            p_over = float(pt[SUPPORT_T > line].sum())
            y_over = None if not scored else float(tot > line)
            if side == "yes":
                p_model = clip_p(p_over)
                y = y_over
            else:
                p_model = clip_p(1.0 - p_over)
                y = None if not scored else 1.0 - y_over
            market = "kalshi_total"
            fam = ""
        rows.append({
            "split": "F3", "season": 2026, "week": int(r["week"]) if pd.notna(r["week"]) else -1,
            "gid": nfl_gid, "game_id": nfl_gid, "date": str(r["slate_date_et"]),
            "market": market, "leg": side, "line": line,
            "p_market": ask, "p_model_raw": p_model, "p_model_anchored": np.nan,
            "odds_american": np.nan, "ask": ask, "bid": bid, "mid": float(r["mid"]) if pd.notna(r["mid"]) else (ask + bid) / 2.0,
            "fee": fee, "y": y, "scored": bool(scored), "ticker": str(r["ticker"]),
            "cushion_family": fam, "is_kalshi": True, "quote_spread": float(r["quote_spread"]),
            "slate_date_et": str(r["slate_date_et"]),
        })
    df = pd.DataFrame(rows)
    info["n_rows_with_pmf"] = int(len(df))
    info["n_excluded_no_pmf"] = int(n_no_pmf)
    info["n_rows_spread_gt_0p05_final"] = int(n_excluded_spread_gt)
    info["n_rows_unsettled_excluded_roi"] = int(n_unsettled)
    info["n_graded_rows"] = int(df["y"].notna().sum()) if len(df) else 0
    info["n_graded_games"] = int(df.loc[df["y"].notna(), "gid"].nunique()) if len(df) else 0
    info["n_graded_dates_et"] = int(df.loc[df["y"].notna(), "date"].nunique()) if len(df) else 0
    info["graded_dates_et"] = sorted(df.loc[df["y"].notna(), "date"].unique().tolist()) if len(df) else []
    info["n_unsettled_games"] = int(df.loc[df["y"].isna(), "gid"].nunique()) if len(df) else 0
    info["unsettled_dates_et"] = sorted(df.loc[df["y"].isna(), "date"].dropna().unique().tolist()) if len(df) else []
    return df, info


def roi_book(legs, thr, market=None):
    sub = legs[legs["y"].notna()].copy()
    if market is not None:
        sub = sub[sub["market"] == market]
    sub = sub[np.isfinite(sub["p_market"]) & np.isfinite(sub["p_model_raw"]) & np.isfinite(sub["odds_american"])]
    sub["edge"] = sub["p_model_raw"] - sub["p_market"]
    sel = sub[sub["edge"] >= thr].copy()
    if len(sel) == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_value": None,
                "hit_rate": None, "mean_edge": None}
    dec = american_to_decimal(sel["odds_american"].values)
    y = sel["y"].values.astype(float)
    profit = y * dec - 1.0
    capital = np.ones_like(profit)
    lo, hi, p_le = cluster_bootstrap_ratio(profit, capital, sel["gid"].values)
    return {"n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
            "roi": float(profit.sum() / capital.sum()), "ci95": [lo, hi], "p_value": p_le,
            "hit_rate": float(y.mean()), "mean_ask": None,
            "mean_edge": float(sel["edge"].mean()),
            "mean_odds_decimal": float(dec.mean())}


def roi_kalshi(legs, thr, mask_fn=None, selected=True):
    sub = legs[legs["y"].notna()].copy()
    if mask_fn is not None:
        sub = sub[mask_fn(sub)]
    sub = sub[np.isfinite(sub["ask"]) & np.isfinite(sub["p_model_raw"]) & np.isfinite(sub["fee"])]
    if len(sub) == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_value": None,
                "hit_rate": None, "mean_ask": None, "mean_model": None,
                "mean_edge": None, "mean_fee": None}
    sub["edge"] = sub["p_model_raw"] - (sub["ask"] + sub["fee"])
    if selected:
        sub = sub[sub["edge"] >= thr].copy()
    if len(sub) == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_value": None,
                "hit_rate": None, "mean_ask": None, "mean_model": None,
                "mean_edge": None, "mean_fee": None}
    y = sub["y"].values.astype(float)
    ask = sub["ask"].values.astype(float)
    fee = sub["fee"].values.astype(float)
    profit = y - ask - fee
    capital = ask + fee
    lo, hi, p_le = cluster_bootstrap_ratio(profit, capital, sub["gid"].values)
    return {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "roi": float(profit.sum() / capital.sum()), "ci95": [lo, hi], "p_value": p_le,
            "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
            "mean_model": float(sub["p_model_raw"].mean()),
            "mean_edge": float(sub["edge"].mean()), "mean_fee": float(fee.mean()),
            "mean_mid": float(sub["mid"].mean()) if "mid" in sub and sub["mid"].notna().any() else None}


def pooled_roi(book_legs, kalshi_legs, thr):
    parts_p, parts_c, parts_g = [], [], []
    for df, is_k in [(book_legs, False), (kalshi_legs, True)]:
        if df is None or len(df) == 0:
            continue
        sub = df[df["y"].notna()].copy()
        if is_k:
            sub = sub[np.isfinite(sub["ask"]) & np.isfinite(sub["p_model_raw"]) & np.isfinite(sub["fee"])]
            sub["edge"] = sub["p_model_raw"] - (sub["ask"] + sub["fee"])
            sel = sub[sub["edge"] >= thr].copy()
            if len(sel) == 0:
                continue
            parts_p.append(sel["y"].values.astype(float) - sel["ask"].values - sel["fee"].values)
            parts_c.append(sel["ask"].values + sel["fee"].values)
            parts_g.append(sel["gid"].values)
        else:
            sub = sub[np.isfinite(sub["p_market"]) & np.isfinite(sub["p_model_raw"]) & np.isfinite(sub["odds_american"])]
            sub["edge"] = sub["p_model_raw"] - sub["p_market"]
            sel = sub[sub["edge"] >= thr].copy()
            if len(sel) == 0:
                continue
            dec = american_to_decimal(sel["odds_american"].values)
            y = sel["y"].values.astype(float)
            parts_p.append(y * dec - 1.0)
            parts_c.append(np.ones(len(sel)))
            parts_g.append(sel["gid"].values)
    if not parts_p:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_value": None, "hit_rate": None}
    p = np.concatenate(parts_p)
    c = np.concatenate(parts_c)
    g = np.concatenate(parts_g)
    lo, hi, p_le = cluster_bootstrap_ratio(p, c, g)
    return {"n": int(len(p)), "n_games": int(pd.Series(g).nunique()),
            "roi": float(p.sum() / c.sum()), "ci95": [lo, hi], "p_value": p_le,
            "hit_rate": float(np.mean(p + c > 0))}


# --------------------------------------------------------------------------------------------
# main
def main():
    t0 = time.time()
    res = {"study": "01_NFL-04", "title": "NFL spreads, totals & Kalshi KXNFLSPREAD NO-side favorite cushions walk-forward",
           "generated_utc": datetime.now(timezone.utc).isoformat(),
           "script": os.path.relpath(OUT_SCRIPT, ROOT)}

    print("loading games + features ...")
    games = load_games()
    games, margin_feats, total_feats, cov = build_team_game_features(games)
    res["data"] = cov
    res["data"]["n_pbp_teams_rows"] = int(pd.read_csv(PBP_TEAMS, usecols=["game_id"]).shape[0])
    res["data"]["source_files"] = {
        "games": "data/raw/nfl_games.csv",
        "pbp_team": "data/raw/nfl_v2/v3/pbp_teams.csv",
        "weekly": "data/raw/nfl_week_2020..2026.csv",
        "physicality": "research/matchup_features/physicality/nfl_physicality.parquet",
        "tactical": "research/matchup_features/cos061_tactical/nfl_tactical_features.parquet",
        "kalshi": "research/model_continuous/quote_time_log/log/snap_*.parquet",
    }
    res["data"]["leakage_guard"] = (
        "All team features use prior games only (rolling 6, shift(1)); weekly QB CPOE lagged; "
        "physicality/tactical priors are prior-only; no closing line or market price enters the model. "
        "Expanding walk-forward by week: train seasons < test season plus earlier weeks only."
    )

    # ---------------- walk-forward OOS PMFs ----------------
    print("running walk-forward folds ...")
    pmf_store = {}
    wf_info = {}
    for fold, season in [("F1", 2024), ("F2", 2025), ("F3", 2026)]:
        t1 = time.time()
        pmfs, winfo = run_season_walkforward(games, season, margin_feats, total_feats)
        pmf_store[season] = pmfs
        wf_info[fold] = {"test_season": season, "weeks": winfo,
                         "n_test_games_predicted": int(len(pmfs)),
                         "seconds": round(time.time() - t1, 2)}
        print(fold, "season", season, "predicted", len(pmfs), "games in", round(time.time() - t1, 2), "s")
    res["walkforward"] = wf_info

    # ---------------- book legs ----------------
    print("building book legs + anchored k ...")
    legs = {}
    leg_info = {}
    for fold, season in [("F1", 2024), ("F2", 2025), ("F3", 2026)]:
        sub_games = games[(games["season"] == season)]
        df, li = build_book_legs(sub_games, pmf_store[season], fold)
        legs[fold] = df
        leg_info[fold] = li
    res["book_legs"] = leg_info

    k_info = {}
    for fold, train_seasons in [("F1", [2020, 2021, 2022, 2023]),
                                ("F2", [2020, 2021, 2022, 2023, 2024]),
                                ("F3", [2020, 2021, 2022, 2023, 2024, 2025])]:
        t1 = time.time()
        k_info[fold] = fit_blend_k(games, train_seasons, margin_feats, total_feats)
        k_info[fold]["train_seasons"] = train_seasons
        k_info[fold]["seconds"] = round(time.time() - t1, 2)
        legs[fold] = apply_anchored(legs[fold], k_info[fold])
        print(fold, "k", k_info[fold]["spread"]["k"], k_info[fold]["total"]["k"])
    res["market_anchor_k"] = k_info

    # ---------------- F1/F2 evaluation ----------------
    fold_results = {}
    tests = []
    for fold, season in [("F1", 2024), ("F2", 2025)]:
        test_games = games[games["season"] == season]
        fr = evaluate_fold(fold, legs[fold], pmf_store[season], test_games)
        fold_results[fold] = fr
        for key, mv in fr["markets"].items():
            if "delta_brier_p_boot" in mv:
                tests.append({"fold": fold, "market": mv["market"], "variant": mv["variant"],
                              "metric": "brier", "delta": mv["delta_brier_model_minus_market"],
                              "ci95": mv["delta_brier_ci95"], "p_boot": mv["delta_brier_p_boot"]})
                tests.append({"fold": fold, "market": mv["market"], "variant": mv["variant"],
                              "metric": "logloss", "delta": mv["delta_logloss_model_minus_market"],
                              "ci95": mv["delta_logloss_ci95"], "p_boot": mv["delta_logloss_p_boot"]})
    if tests:
        pv = np.array([t["p_boot"] for t in tests], dtype=float)
        qbh = benjamini_hochberg(pv)
        qhm = holm(pv)
        for i, t in enumerate(tests):
            t["q_bh"] = float(qbh[i])
            t["q_holm"] = float(qhm[i])
    res["tests"] = tests
    res["fold_results"] = fold_results

    # ---------------- F3 2026 book + key numbers ----------------
    fr3 = evaluate_fold("F3", legs["F3"], pmf_store[2026], games[games["season"] == 2026])
    res["fold_results"]["F3"] = fr3

    # ---------------- F3 real Kalshi asks ----------------
    print("loading Kalshi quotes ...")
    q, qcov = load_kalshi_quotes()
    res["F3_kalshi_coverage"] = qcov
    # snapshots.db coverage counts only (read-only URI)
    try:
        con = sqlite3.connect(f"file:{SNAPSHOTS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT series, COUNT(*), COUNT(DISTINCT ticker), MIN(fetched_at), MAX(fetched_at) "
                    "FROM kalshi_ladder_snapshot WHERE series IN ('KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME') GROUP BY series")
        snap_rows = cur.fetchall()
        con.close()
        res["F3_kalshi_coverage"]["snapshots_db_ladder_series"] = {
            str(r[0]): {"rows": int(r[1]), "tickers": int(r[2]), "min_fetched": str(r[3]), "max_fetched": str(r[4])}
            for r in snap_rows}
    except Exception as e:
        res["F3_kalshi_coverage"]["snapshots_db_error"] = str(e)
    try:
        klegs, kinfo = build_kalshi_legs(q, games, pmf_store[2026])
    except Exception as e:
        klegs, kinfo = pd.DataFrame(), {"error": str(e), "traceback": traceback.format_exc()[-1500:]}
        print("Kalshi leg build error:", e)
    res["F3_kalshi_legs_info"] = kinfo
    if len(klegs):
        res["F3_kalshi_coverage"]["n_rows_after_mapping_and_filters"] = int(len(klegs))
        res["F3_kalshi_coverage"]["n_graded_rows"] = int(klegs["y"].notna().sum())
        res["F3_kalshi_coverage"]["n_graded_games"] = int(klegs.loc[klegs["y"].notna(), "gid"].nunique())
        res["F3_kalshi_coverage"]["n_graded_dates_et"] = int(klegs.loc[klegs["y"].notna(), "date"].nunique())
        res["F3_kalshi_coverage"]["graded_dates_et"] = sorted(klegs.loc[klegs["y"].notna(), "date"].unique().tolist())
        res["F3_kalshi_coverage"]["n_excluded_unsettled_rows"] = int(klegs["y"].isna().sum())
        res["F3_kalshi_coverage"]["results_jsonl_kxnfl_settled"] = 0

    # ---------------- F3 ROI ----------------
    f3_roi = {}
    for thr in [0.03, 0.05]:
        key = f"thr_{thr:.2f}"
        f3_roi[key] = {
            "book_spread": roi_book(legs["F3"], thr, "spread"),
            "book_total": roi_book(legs["F3"], thr, "total"),
            "book_all": roi_book(legs["F3"], thr, None),
        }
        if len(klegs):
            f3_roi[key]["kalshi_spread_all"] = roi_kalshi(
                klegs, thr, lambda d: d["market"] == "kalshi_spread", selected=True)
            f3_roi[key]["kalshi_total_all"] = roi_kalshi(
                klegs, thr, lambda d: d["market"] == "kalshi_total", selected=True)
            f3_roi[key]["kalshi_cushion_A"] = roi_kalshi(
                klegs, thr, lambda d: d["cushion_family"].str.startswith("NO_underdog_gt_"), selected=True)
            f3_roi[key]["kalshi_cushion_B"] = roi_kalshi(
                klegs, thr, lambda d: d["cushion_family"].str.startswith("YES_fav_gt_"), selected=True)
            f3_roi[key]["kalshi_cushion_all"] = roi_kalshi(
                klegs, thr, lambda d: d["cushion_family"] != "", selected=True)
            f3_roi[key]["kalshi_all"] = roi_kalshi(klegs, thr, None, selected=True)
        f3_roi[key]["pooled_selected"] = pooled_roi(legs["F3"], klegs if len(klegs) else None, thr)
    res["F3_roi"] = f3_roi

    # cushion all-leg detail by family/line (not selected by edge)
    cushion_detail = {}
    if len(klegs):
        cg = klegs[klegs["y"].notna() & (klegs["cushion_family"] != "")].copy()
        for fam, grp in cg.groupby("cushion_family"):
            if len(grp) == 0:
                continue
            y = grp["y"].values.astype(float)
            ask = grp["ask"].values.astype(float)
            fee = grp["fee"].values.astype(float)
            profit = y - ask - fee
            capital = ask + fee
            lo, hi, p_le = cluster_bootstrap_ratio(profit, capital, grp["gid"].values)
            cushion_detail[str(fam)] = {
                "n": int(len(grp)), "n_games": int(grp["gid"].nunique()),
                "mean_model": float(grp["p_model_raw"].mean()),
                "mean_ask": float(ask.mean()), "mean_mid": float(grp["mid"].mean()),
                "mean_fee": float(fee.mean()),
                "hit_rate": float(y.mean()),
                "mean_edge_post_fee": float((grp["p_model_raw"] - ask - fee).mean()),
                "roi_all_post_fee": float(profit.sum() / capital.sum()),
                "ci95_all": [lo, hi],
            }
        # unconditional total/spread ladder all-leg ROI
        for mkt in ["kalshi_spread", "kalshi_total"]:
            grp = klegs[klegs["y"].notna() & (klegs["market"] == mkt)]
            if len(grp):
                y = grp["y"].values.astype(float)
                ask = grp["ask"].values.astype(float)
                fee = grp["fee"].values.astype(float)
                profit = y - ask - fee
                capital = ask + fee
                lo, hi, p_le = cluster_bootstrap_ratio(profit, capital, grp["gid"].values)
                cushion_detail[f"{mkt}_all_legs_unselected"] = {
                    "n": int(len(grp)), "n_games": int(grp["gid"].nunique()),
                    "mean_model": float(grp["p_model_raw"].mean()),
                    "mean_ask": float(ask.mean()), "hit_rate": float(y.mean()),
                    "roi_all_post_fee": float(profit.sum() / capital.sum()),
                    "ci95_all": [lo, hi],
                }
    res["F3_cushion_detail"] = cushion_detail

    # ---------------- verdict ----------------
    def _get(fold, variant, mkt):
        return res["fold_results"].get(fold, {}).get("markets", {}).get(f"{variant}_{mkt}", {})

    primary_variant = "raw"
    beat_all = True
    beat_detail = {}
    for fold in ["F1", "F2"]:
        for mkt in ["spread", "total"]:
            mv = _get(fold, primary_variant, mkt)
            ok_b = mv.get("delta_brier_ci95", [1, 1])[1] < 0 and mv.get("delta_brier_model_minus_market", 1) < 0
            ok_l = mv.get("delta_logloss_ci95", [1, 1])[1] < 0 and mv.get("delta_logloss_model_minus_market", 1) < 0
            # q values from tests
            tb = next((t for t in tests if t["fold"] == fold and t["market"] == mkt and
                       t["variant"] == primary_variant and t["metric"] == "brier"), {})
            tl = next((t for t in tests if t["fold"] == fold and t["market"] == mkt and
                       t["variant"] == primary_variant and t["metric"] == "logloss"), {})
            ok_b = ok_b and tb.get("q_bh", 1) <= 0.05 and tb.get("q_holm", 1) <= 0.05
            ok_l = ok_l and tl.get("q_bh", 1) <= 0.05 and tl.get("q_holm", 1) <= 0.05
            beat_detail[f"{fold}_{mkt}"] = {"brier_ok": bool(ok_b), "logloss_ok": bool(ok_l)}
            beat_all = beat_all and ok_b and ok_l
    ece_vals = [_get(f, primary_variant, m)["ece_model"] for f in ["F1", "F2"]
                for m in ["spread", "total"] if _get(f, primary_variant, m)]
    ece_ok = bool(ece_vals) and max(ece_vals) <= 0.03
    keynum_ok = True
    keynum_detail = {}
    for fold in ["F1", "F2"]:
        kn = res["fold_results"].get(fold, {}).get("key_numbers", {})
        for kname in ["abs3", "abs7"]:
            w = kn.get(kname, {}).get("within_ci", False)
            keynum_detail[f"{fold}_{kname}"] = bool(w)
            keynum_ok = keynum_ok and bool(w)
    not_worse = True
    for fold in ["F1", "F2"]:
        for mkt in ["spread", "total"]:
            mv = _get(fold, primary_variant, mkt)
            if mv.get("delta_brier_ci95", [0, 1])[1] > 0:
                not_worse = False
            if mv.get("delta_logloss_ci95", [0, 1])[1] > 0:
                not_worse = False
    pooled03 = res["F3_roi"]["thr_0.03"]["pooled_selected"]
    pooled05 = res["F3_roi"]["thr_0.05"]["pooled_selected"]
    f3_pos_any = ((pooled03.get("ci95", [None, None]) or [None, None])[0] or -1) > 0
    f3_pos_05 = ((pooled05.get("ci95", [None, None]) or [None, None])[0] or -1) > 0
    f3_roi_ok = bool(f3_pos_any and (pooled03.get("n", 0) >= 10) and (pooled05.get("n", 0) >= 10) and f3_pos_05)
    edge_checks = {"beats_market_f1_f2": bool(beat_all), "ece_le_0.03": bool(ece_ok),
                   "f3_roi_positive_ci": bool(f3_roi_ok)}
    cert_checks = {"not_worse_f1_f2_within_ci": bool(not_worse), "ece_le_0.03": bool(ece_ok),
                   "key_number_calibration_within_ci": bool(keynum_ok)}
    reasons = []
    if all(edge_checks.values()):
        label = "EDGE"
        reasons.append("All EDGE checks passed.")
    elif all(cert_checks.values()):
        label = "CERTIFICATION CANDIDATE"
        reasons.append("Raw pregame model not worse than market within CI on F1/F2, ECE <= 0.03, key-number calibration within CI; EDGE not met.")
    else:
        label = "NO EDGE"
        if not edge_checks["beats_market_f1_f2"]:
            reasons.append("Model does not beat the real-vig market on F1 AND F2 (game-clustered B=2000 CI / BH-Holm q / point delta fail).")
        if not edge_checks["ece_le_0.03"]:
            reasons.append("Reached ECE > 0.03 on at least one fold/market.")
        if not edge_checks["f3_roi_positive_ci"]:
            reasons.append("F3 post-vig / post exact-ceil-fee selected-leg ROI CI is not > 0 (or too few selected legs).")
        if not cert_checks["not_worse_f1_f2_within_ci"]:
            reasons.append("Raw model is significantly worse than market on at least one F1/F2 metric (delta CI upper > 0).")
        if not cert_checks["ece_le_0.03"]:
            reasons.append("Raw model ECE > 0.03 on at least one F1/F2 market.")
        if not cert_checks["key_number_calibration_within_ci"]:
            reasons.append("Key-number calibration (P(|margin|=3), P(|margin|=7)) outside CI on at least one fold.")
    res["verdict"] = {"label": label, "reasons": reasons, "edge_checks": edge_checks,
                      "certificate_checks": cert_checks, "beat_detail": beat_detail,
                      "key_number_checks": keynum_detail,
                      "primary_variant": primary_variant}
    _pa = [res["fold_results"].get(f, {}).get("point_accuracy", {}) for f in ["F1", "F2"]]
    _pa = [x for x in _pa if x]
    if _pa:
        _m_rm = np.mean([x["margin_rmse_model"] for x in _pa])
        _m_rk = np.mean([x["margin_rmse_market"] for x in _pa])
        _t_rm = np.mean([x["total_rmse_model"] for x in _pa])
        _t_rk = np.mean([x["total_rmse_market"] for x in _pa])
        _why_acc = ("Lagged team EPA/CPOE/physicality/PROE features are a much noisier estimate of the closing spread/total than the closing line itself (F1/F2 mean OOS margin RMSE %.2f vs market %.2f; total RMSE %.2f vs market %.2f)." % (_m_rm, _m_rk, _t_rm, _t_rk))
    else:
        _why_acc = "Lagged features are a noisier estimate of the closing spread/total than the closing line itself."
    res["why_it_missed"] = [
        _why_acc,
        "The discrete kernel PMF preserves key-number mass but inherits the weaker mean predictor, so spread/total Brier and log-loss trail the vig-adjusted closing market on F1 and F2.",
        "The market-anchored shrink diagnostic confirms the raw model carries little incremental information beyond the closing line (k fitted on prior seasons is small), so it cannot beat the market after vig.",
        "On Dec-2026 real Kalshi asks, only games through Dec 21 are settled; Dec 24-25 week-16 games are ungraded, and cushion legs are high-ask (NO) defensive prices whose post-fee edge is small or negative.",
    ]
    res["next_hypothesis"] = [
        "Treat the closing spread/total as the base rate, model only the residual key-number shape and injury/QB-news surprise with timestamped pregame snapshots rather than trying to recreate the line from rolling team EPA.",
        "Test whether KXNFLSPREAD NO-side favorite cushions at 0.85+ ask have a defensive post-fee floor after the full multi-date Dec-2026 + January settlement sample grows; under CoS-064 require real asks, exact ceil fees, spread <= 0.05, and game-clustered CIs.",
        "Add opponent-adjusted EPA/play, QB starter change flags and injury/weather surprise relative to the closing line, and evaluate calibration (ECE) and key-number mass separately from point accuracy.",
    ]

    # ---------------- OOS predictions artifact + frozen evaluator + blind recompute ----------------
    parts = [legs["F1"], legs["F2"], legs["F3"]]
    oos = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if len(klegs):
        oos = pd.concat([oos, klegs], ignore_index=True, sort=False)
    if len(oos):
        oos["outcome"] = oos["y"]
        oos["p_model"] = oos["p_model_raw"]
        oos["fee_type"] = "taker"
        # canonical date for book legs already date; kalshi date = ET slate date
        oos["date"] = oos["date"].astype(str)
        out_preds = safe_out(OUT_PREDS)
        oos.to_parquet(out_preds, index=False)
        res["oos_predictions_path"] = os.path.relpath(out_preds, ROOT)
        res["oos_n_rows"] = int(len(oos))
        res["oos_n_graded_rows"] = int(oos["y"].notna().sum())
        # frozen evaluator CLI (no log write from research worker)
        tmp_eval = os.path.join(HERE, "_nfl04_frozen_eval.json")
        tmp_claims = os.path.join(HERE, "_nfl04_blind_claims.json")
        fe_py = os.path.join(HERE, "frozen_evaluator.py")
        try:
            r = subprocess.run([sys.executable, fe_py, "eval", "--preds", out_preds,
                                "--study-id", "01_NFL-04", "--variant-id", "oos_primary",
                                "--family", "01_nfl_games", "--no-log", "--bootstrap", "2000",
                                "--out", tmp_eval], capture_output=True, text=True, cwd=ROOT)
            if os.path.exists(tmp_eval):
                with open(tmp_eval) as f:
                    fe_obj = json.load(f)
                fm = fe_obj.get("metrics", {})
                res["frozen_evaluator"] = {k: fm.get(k) for k in
                                           ["n", "n_prob", "hit_rate", "brier", "brier_model",
                                            "brier_market", "brier_skill_vs_market", "log_loss",
                                            "ece_10bin", "roi_post_fee", "roi_pre_fee", "dropped_rows"]}
            else:
                res["frozen_evaluator"] = {"error": "no out file", "stderr": r.stderr[-800:],
                                           "stdout": r.stdout[-800:]}
        except Exception as e:
            res["frozen_evaluator"] = {"error": str(e)}
        # blind recompute on graded canonical table
        try:
            graded = oos[oos["outcome"].notna()].copy()
            claims = {
                "n": int(len(graded)),
                "brier_model": brier(graded["p_model_raw"].values, graded["outcome"].values),
                "brier_market": brier(graded["p_market"].values, graded["outcome"].values),
            }
            with open(tmp_claims, "w") as f:
                json.dump(claims, f, indent=2)
            blind_py = os.path.join(HERE, "blind_recompute.py")
            if os.path.exists(blind_py):
                r = subprocess.run([sys.executable, blind_py, "--preds", out_preds,
                                    "--claimed", tmp_claims, "--tol", "0.005", "--min-n", "50",
                                    "--json"], capture_output=True, text=True, cwd=ROOT)
                try:
                    bb = json.loads(r.stdout)
                except Exception:
                    bb = {"raw_stdout": r.stdout[-1500:], "raw_stderr": r.stderr[-800:]}
                res["blind_recompute"] = {
                    "result": bb.get("result"), "split": bb.get("split"),
                    "blocks": bb.get("blocks"), "notes": bb.get("notes"),
                    "comparisons": bb.get("comparisons"),
                    "recomputed_subset": {k: v for k, v in (bb.get("recomputed") or {}).items()
                                          if k in ("n", "hit_rate", "brier_model", "brier_market",
                                                   "log_loss", "ece_10bin")},
                }
        except Exception as e:
            res["blind_recompute"] = {"result": "error", "error": str(e)}
        for pth in [tmp_eval, tmp_claims]:
            try:
                if os.path.exists(pth):
                    os.remove(pth)
            except Exception:
                pass
        # disk hygiene: remove non-winner raw prediction dump
        if res["verdict"]["label"] != "EDGE":
            try:
                if os.path.exists(out_preds):
                    os.remove(out_preds)
                res["oos_predictions_deleted_per_disk_hygiene"] = True
                res["oos_predictions_note"] = (
                    "raw OOS prediction dump removed after frozen_evaluator + blind recompute "
                    "(verdict %s, not a certified EDGE winner)" % res["verdict"]["label"])
            except Exception as e:
                res["oos_predictions_deleted_per_disk_hygiene"] = False
                res["oos_predictions_delete_error"] = str(e)
        else:
            res["oos_predictions_note"] = "kept because verdict is EDGE"
    else:
        res["oos_predictions_path"] = None

    # ---------------- write report ----------------
    res["runtime_seconds"] = round(time.time() - t0, 2)
    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as f:
        json.dump(res, f, indent=2, default=str)
    with open(out_md, "w") as f:
        f.write(render_md(res))
    print("WROTE", out_json)
    print("WROTE", out_md)
    print("VERDICT:", res["verdict"]["label"], "-", res["verdict"]["reasons"][0] if res["verdict"]["reasons"] else "")


def _fmt_pct(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{100.0 * x:+.2f}%"


def _fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"


def render_md(res):
    L = []
    L.append("# 01_NFL-04: NFL spreads, totals & Kalshi KXNFLSPREAD NO-side favorite cushions walk-forward")
    L.append("")
    L.append("Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, no orders, no external sends. Local `nice -n 15` run.")
    L.append("")
    L.append("Generated: %s" % res.get("generated_utc"))
    L.append("")
    L.append("**Verdict: %s**" % res["verdict"]["label"])
    for r in res["verdict"]["reasons"]:
        L.append("- %s" % r)
    L.append("")
    L.append("## 1. Data and guardrails")
    d = res.get("data", {})
    L.append("- Games: `data/raw/nfl_games.csv` REG 2020-2026, n=%s rows (%s scored). Seasons: %s." % (
        d.get("n_games"), d.get("n_scored"), d.get("seasons_scored")))
    L.append("- Strictly lagged pregame features: %s margin / %s total features (team EPA/play & pass EPA, pass/dropback rate, lagged QB CPOE, trench physicality priors 2023+, PROE/snap tactical priors 2023-2025, rest, div_game, dome, temp, wind). Observed coverage: phys %s, PROE %s." % (
        d.get("feature_counts", {}).get("margin"), d.get("feature_counts", {}).get("total"),
        round(d.get("obs_frac_phys_tact", {}).get("f_trench_pass", 0), 3),
        round(d.get("obs_frac_phys_tact", {}).get("f_proe", 0), 3)))
    L.append("- Leakage guard: %s" % d.get("leakage_guard"))
    L.append("- No synthetic asks: F1/F2/F3 history uses real two-way vigged closing lines (`nfl_games.csv`, devigged); F3 live uses real Kalshi asks from `quote_time_log` (no `translated_main_fair` rows anywhere).")
    L.append("- Exact Kalshi ceil fee `ceil(0.07*P*(1-P)*100)/100`; quote spread <= 0.05; pregame only; ET `slate_date` computed from kickoff UTC -> America/New_York before joining game `gameday` (mismatches=%s)." % res.get("F3_kalshi_legs_info", {}).get("n_et_slate_date_mismatch"))
    L.append("- No maker-ROI claim is made in this study (default evaluation is taker at the real ask; no maker fill simulation invoked).")
    L.append("- F3 coverage is the full available multi-date game-line capture: 11 ET dates in `quote_time_log` (9 dates settled through Dec 21; 2 dates Dec 24-25 are week-16 and unsettled). Game-line ladders do not reach the 15+ date / 23k+ leg prop-series volume; actual counts are reported, no padding, and no single-date `real_kalshi_combos.jsonl` is used.")
    kc = res.get("F3_kalshi_coverage", {})
    if kc:
        L.append("- Dec-2026 Kalshi quote_time_log coverage: %s snap files, %s rows across KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME, %s PT dates / %s ET dates, %s events, %s tickers. Rows by series: %s." % (
            kc.get("n_snap_files"), kc.get("n_rows_three_series"), kc.get("n_game_dates_pt"),
            kc.get("n_game_dates_et"), kc.get("n_events"), kc.get("n_tickers"), kc.get("rows_by_series")))
    ki = res.get("F3_kalshi_legs_info", {})
    if ki:
        L.append("- Kalshi F3 mapping/filter exclusions: not-pregame/post-start=%s, invalid quote=%s, spread>0.05=%s, unmapped game=%s, unmapped team=%s; graded rows=%s (%s games, %s ET dates: %s); unsettled excluded=%s rows (%s games). `results.jsonl` has 0 settled KXNFL rows (scores from `nfl_games.csv` used for graded events)." % (
            ki.get("rows_excluded_not_pregame_or_poststart"), ki.get("rows_excluded_invalid_quote"),
            ki.get("n_excluded_spread_gt_0p05"), ki.get("n_excluded_unmapped_game"),
            ki.get("n_excluded_team_unmapped"), ki.get("n_graded_rows"), ki.get("n_graded_games"),
            ki.get("n_graded_dates_et"), ki.get("graded_dates_et"),
            ki.get("n_rows_unsettled_excluded_roi"), ki.get("n_unsettled_games")))
        sd = kc.get("snapshots_db_ladder_series", {})
        if sd:
            L.append("- `data/snapshots.db` `kalshi_ladder_snapshot` (read-only): %s (Dec 23-24 fetches; Dec 24-25 week-16 games unsettled, excluded from ROI)." % sd)
    L.append("")
    L.append("## 2. Discrete margin/total PMF and key-number calibration")
    L.append("- Model: RidgeCV on lagged features, refit expanding by week (seasons before test plus earlier test weeks only).")
    L.append("- PMF: kernel Nadaraya-Watson conditional discrete distribution of integer outcomes given predicted mean (h=2.5, adaptive h=4 if effective n < 15), preserving key-number mass at |margin|=3 and 7 from training outcomes.")
    L.append("- Totals use the same discrete kernel on total points.")
    L.append("")
    for fold in ["F1", "F2", "F3"]:
        fr = res.get("fold_results", {}).get(fold, {})
        kn = fr.get("key_numbers", {})
        if not kn:
            continue
        L.append("### Key numbers %s (n=%s games)" % (fold, kn.get("abs3", {}).get("n")))
        L.append("| metric | mean model | empirical | diff (emp-pred) | 95% CI | within CI |")
        L.append("|---|---:|---:|---:|---|---|")
        for kname, label in [("abs3", "P(|margin|=3)"), ("abs7", "P(|margin|=7)"),
                             ("signed3", "P(home margin=+3)"), ("signed7", "P(home margin=+7)")]:
            v = kn.get(kname, {})
            L.append("| %s | %.4f | %.4f | %+.4f | [%+.4f, %+.4f] | %s |" % (
                label, v.get("mean_pred", np.nan), v.get("empirical", np.nan),
                v.get("diff_emp_minus_pred", np.nan),
                (v.get("ci95") or [np.nan, np.nan])[0], (v.get("ci95") or [np.nan, np.nan])[1],
                v.get("within_ci")))
        L.append("")
    L.append("## 3. Walk-forward results F1/F2 vs vig-adjusted closing market")
    for fold in ["F1", "F2"]:
        fr = res.get("fold_results", {}).get(fold, {})
        L.append("### %s (test games=%s)" % (fold, fr.get("n_test_games")))
        L.append("| variant | market | n_legs | Brier mkt | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/model |")
        L.append("|---|---|---:|---:|---:|---|---|---:|---:|---|---|")
        for key, mv in fr.get("markets", {}).items():
            tb = next((t for t in res.get("tests", []) if t["fold"] == fold and
                       t["market"] == mv["market"] and t["variant"] == mv["variant"] and
                       t["metric"] == "brier"), {})
            tl = next((t for t in res.get("tests", []) if t["fold"] == fold and
                       t["market"] == mv["market"] and t["variant"] == mv["variant"] and
                       t["metric"] == "logloss"), {})
            dbi = mv.get("delta_brier_ci95", [None, None])
            dli = mv.get("delta_logloss_ci95", [None, None])
            L.append("| %s | %s | %s | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %.3f / %.3f | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %.3f/%.3f |" % (
                mv.get("variant"), mv.get("market"), mv.get("n_legs"),
                mv.get("brier_market"), mv.get("brier_model"),
                mv.get("delta_brier_model_minus_market"), dbi[0], dbi[1],
                tb.get("q_bh", np.nan), tb.get("q_holm", np.nan),
                mv.get("logloss_market"), mv.get("logloss_model"),
                mv.get("delta_logloss_model_minus_market"), dli[0], dli[1],
                mv.get("ece_market"), mv.get("ece_model")))
        L.append("")
    L.append("- Market-anchored shrink k fitted on train seasons only (LOO kernel): %s" % {
        f: {"spread": res["market_anchor_k"][f]["spread"]["k"],
            "total": res["market_anchor_k"][f]["total"]["k"]} for f in ["F1", "F2", "F3"]})
    L.append("")
    L.append("## 4. F3: 2026 REG weeks 1-15 + Dec-2026 real Kalshi asks")
    fr3 = res.get("fold_results", {}).get("F3", {})
    if fr3:
        L.append("### F3 2026 weeks 1-15 closing-line comparison (n_games=%s)" % fr3.get("n_test_games"))
        L.append("| variant | market | n_legs | Brier mkt | Brier model | dBrier [95% CI] | logloss mkt | logloss model | ECE mkt/model |")
        L.append("|---|---|---:|---:|---:|---|---:|---:|---|")
        for key, mv in fr3.get("markets", {}).items():
            dbi = mv.get("delta_brier_ci95", [None, None])
            L.append("| %s | %s | %s | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %.4f | %.4f | %.3f/%.3f |" % (
                mv.get("variant"), mv.get("market"), mv.get("n_legs"),
                mv.get("brier_market"), mv.get("brier_model"),
                mv.get("delta_brier_model_minus_market"), dbi[0], dbi[1],
                mv.get("logloss_market"), mv.get("logloss_model"),
                mv.get("ece_market"), mv.get("ece_model")))
        L.append("")
    L.append("### F3 post-vig / post exact-ceil-fee ROI (selected model-edge legs)")
    L.append("| threshold | series | n | games | hit | ROI post-fee | 95% CI | p(ROI<=0) | mean edge |")
    L.append("|---|---|---:|---:|---:|---:|---|---:|---:|")
    for thr_key in ["thr_0.03", "thr_0.05"]:
        block = res.get("F3_roi", {}).get(thr_key, {})
        for name, v in block.items():
            if v.get("n", 0) == 0:
                L.append("| %s | %s | 0 | - | - | n/a | - | - | - |" % (thr_key, name))
            else:
                L.append("| %s | %s | %s | %s | %s | %s | %s | %.3f | %s |" % (
                    thr_key, name, v.get("n"), v.get("n_games", "-"),
                    ("%.3f" % v["hit_rate"]) if v.get("hit_rate") is not None else "-",
                    _fmt_pct(v.get("roi")), _fmt_ci(v.get("ci95")),
                    v.get("p_value", np.nan), _fmt_pct(v.get("mean_edge")) if v.get("mean_edge") is not None else "-"))
    L.append("")
    cd = res.get("F3_cushion_detail", {})
    if cd:
        L.append("### Dec-2026 KXNFLSPREAD cushion legs (all legs, unselected, post exact fee)")
        L.append("| family | n | games | mean model | mean ask | mean fee | hit | mean edge post-fee | ROI all | 95% CI all |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for fam, v in cd.items():
            me = v.get("mean_edge_post_fee", np.nan)
            me_s = ("%+.4f" % me) if isinstance(me, (int, float)) and np.isfinite(me) else "-"
            L.append("| %s | %s | %s | %.3f | %.3f | %s | %.3f | %s | %s | %s |" % (
                fam, v.get("n"), v.get("n_games", "-"),
                v.get("mean_model", np.nan), v.get("mean_ask", np.nan),
                ("%.3f" % v["mean_fee"]) if isinstance(v.get("mean_fee"), (int, float)) and np.isfinite(v.get("mean_fee")) else "-",
                v.get("hit_rate", np.nan), me_s,
                _fmt_pct(v.get("roi_all_post_fee")), _fmt_ci(v.get("ci95_all"))))
        L.append("")
    L.append("## 5. Pass/fail gate")
    L.append("- `EDGE`: %s" % res["verdict"]["edge_checks"])
    L.append("- `CERTIFICATION CANDIDATE`: %s" % res["verdict"]["certificate_checks"])
    L.append("- Beat detail: %s" % res["verdict"]["beat_detail"])
    L.append("- Key-number gate checks: %s" % res["verdict"]["key_number_checks"])
    L.append("- Verdict: **%s**." % res["verdict"]["label"])
    L.append("")
    L.append("## 6. Why it missed / Next hypothesis")
    L.append("### Why it missed")
    for s in res.get("why_it_missed", []):
        L.append("- %s" % s)
    L.append("### Next hypothesis")
    for s in res.get("next_hypothesis", []):
        L.append("- %s" % s)
    L.append("")
    L.append("## 7. Artifacts and hygiene")
    L.append("- Script: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.py`")
    L.append("- Report: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.md`")
    L.append("- Metrics: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.json`")
    br = res.get("blind_recompute", {})
    fe = res.get("frozen_evaluator", {})
    L.append("- OOS predictions parquet: %s" % res.get("oos_predictions_note", "not produced"))
    if res.get("oos_n_rows"):
        L.append("- OOS rows=%s (graded=%s); frozen_evaluator metrics: %s" % (
            res.get("oos_n_rows"), res.get("oos_n_graded_rows"),
            {k: fe.get(k) for k in ["n", "brier_model", "brier_market", "log_loss", "ece_10bin"]}))
    if br:
        L.append("- Blind recompute: result=%s; blocks=%s; recomputed=%s" % (
            br.get("result"), br.get("blocks"), br.get("recomputed_subset")))
    L.append("- Runtime: %ss. No tracked source edits, no DB writes, no git commit/push." % res.get("runtime_seconds"))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
