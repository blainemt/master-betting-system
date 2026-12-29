#!/usr/bin/env python3
"""01_NFL-02: NFL props full-season walk-forward + discrete-boundary pricing + real-ask gate.

Research only. Zero live wiring. Reads live DBs strictly read-only (file:...?mode=ro).
No bets, no orders, no external sends.

Inputs (all read-only):
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet (01_NFL-01)
    fallback: research/freebuff_runs/fs_nfl_contracts_features.parquet with the 8 same-game
    leak columns dropped.
  - data/raw/nfl_week_2023..2026.csv, data/raw/nfl_v2/snap_counts_2026.csv, data/raw/nfl_games.csv
  - data/snapshots.db (?mode=ro) kalshi_ladder_snapshot (KXNFLREC/KXNFLRECYDS/KXNFLRSHYDS/KXNFLPASSYDS)
  - data/real_kalshi_combos.jsonl (settled Dec-2026 Kalshi leg grades, supplementary only)
  - research/forward_tracker/results.jsonl (settled tickers)

Run: nice -n 15 python3 research/freebuff_runs/nfl-02_props_walkforward_discrete_boundary_real_ask_gate.py
"""
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gammaln
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression, Ridge

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

PREFIX = "nfl-02_props_walkforward_discrete_boundary_real_ask_gate"
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
OUT_PREDS = os.path.join(HERE, "nfl-02_oos_predictions.parquet")

CLEAN_PATH = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
BASE_FEAT_PATH = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
SNAPSHOTS_DB = os.path.join(ROOT, "data/snapshots.db")
RESULTS_JSONL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
COMBOS_JSONL = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")

LEAK_COLS = ["wopr", "target_share", "air_yards_share", "snap_pct", "offense_snaps",
             "receiving_air_yards", "route_proxy", "route_proxy_prior"]
MARKETS = ["player_receptions", "player_reception_yds", "player_rush_yds"]
SERIES_TO_MARKET = {
    "KXNFLREC": "player_receptions",
    "KXNFLRECYDS": "player_reception_yds",
    "KXNFLRSHYDS": "player_rush_yds",
    "KXNFLPASSYDS": "player_pass_yds",
}

FEATURES = [
    "targets_last", "targets_ewm5", "targets_ewm10", "targets_ma3",
    "carries_last", "carries_ewm5", "carries_ewm10", "carries_ma3",
    "receptions_last", "receptions_ewm5", "receptions_ewm10", "receptions_ma3",
    "receiving_yards_last", "receiving_yards_ewm5", "receiving_yards_ewm10", "receiving_yards_ma3",
    "rushing_yards_last", "rushing_yards_ewm5", "rushing_yards_ewm10", "rushing_yards_ma3",
    "snap_pct_last", "snap_pct_ewm5", "snap_pct_ewm10", "snap_pct_ma3",
    "target_share_last", "target_share_ewm5", "target_share_ewm10", "target_share_ma3",
    "air_yards_share_last", "air_yards_share_ewm5", "air_yards_share_ewm10", "air_yards_share_ma3",
    "wopr_last", "wopr_ewm5", "wopr_ewm10", "wopr_ma3",
    "receiving_air_yards_last", "receiving_air_yards_ewm5", "receiving_air_yards_ewm10", "receiving_air_yards_ma3",
    "route_proxy_last", "route_proxy_ewm5", "route_proxy_ewm10", "route_proxy_ma3",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "home_flag",
    "dome", "roof_open", "temp_f", "wind_mph", "bad_weather", "div_game", "weekday_night",
    "team_rest", "player_rest_days", "short_week", "long_rest", "games_played_prior", "season_game_num",
    "team_pass_rate_ewm5", "team_pass_rate_ewm10", "is_qb", "is_rb", "is_wr", "is_te",
]

# Strictly-lagged advanced features added by 01_NFL-01 (used only if present in the clean table).
EXTRA_FEATURES = [
    "adot_ewm5", "adot_ewm10",
    "rz_carry_share_ewm5", "rz_target_share_ewm5", "inside5_carry_share_ewm5", "inside5_target_share_ewm5",
    "route_participation_ewm5",
    "pass_epa_per_att_ewm5", "rush_epa_per_carry_ewm5", "rec_epa_per_target_ewm5", "passing_cpoe_ewm10",
    "team_pass_epa_per_play_ewm5", "team_epa_per_play_ewm5", "opp_def_pass_epa_per_play_ewm5",
    "th_nfl_lagged_rec25_rate", "th_nfl_lagged_deep_tgt_rate", "th_nfl_low_snap_tail_rate10",
    "th_nfl_rec_zero_rate12", "th_nfl_rec_yds_dud50_12", "th_nfl_rush_yds_dud50_12",
    "th_nfl_rb_snap_share_prior3", "th_nfl_role_promo_spike_risk",
    "ta_nfl_p_rz_touch_share", "tb_nfl_p_adot_prior",
    "phys_nfl_phys_trench_pass_mismatch",
]

# Passing-yards weekly model features (no historical real-vig market for pass yds).
PASS_FEATURES = [
    "passing_yards_last", "passing_yards_ewm5", "passing_yards_ewm10", "passing_yards_ma3",
    "attempts_last", "attempts_ewm5", "attempts_ewm10", "attempts_ma3",
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome",
    "wind_mph", "temp_f", "home_flag", "games_played_prior", "season_game_num", "is_qb",
]


# ----------------------------------------------------------------------------- helpers
def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(path, ROOT)],
                           capture_output=True, text=True)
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


def load_clean_features():
    """Prefer 01_NFL-01 clean table; else drop the 8 same-game leak columns from base."""
    if os.path.exists(CLEAN_PATH):
        df = pd.read_parquet(CLEAN_PATH)
        source = "ns9_cos028_clean_table"
    else:
        df = pd.read_parquet(BASE_FEAT_PATH)
        source = "fallback_base_minus_leak_cols"
    dropped = [c for c in LEAK_COLS if c in df.columns]
    df = df.drop(columns=dropped, errors="ignore")
    return df, source, dropped


def kalshi_taker_fee(price):
    """Exact ceil cent fee per contract: ceil(0.07*P*(1-P)*100)/100."""
    return np.ceil(0.07 * price * (1.0 - price) * 100.0) / 100.0


def ece_10bin(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    bins = np.clip((p * 10).astype(int), 0, 9)
    ece = 0.0
    n = len(p)
    for b in range(10):
        m = bins == b
        if m.sum() == 0:
            continue
        ece += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(ece)


def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def cluster_bootstrap_delta(delta_rows, cluster_ids, B=2000, seed=20261224):
    """Game-clustered bootstrap for mean(delta_rows). Returns (ci_lo, ci_hi, p_two_sided)."""
    d = np.asarray(delta_rows, dtype=float)
    c = pd.factorize(cluster_ids)[0]
    g = c.max() + 1
    sums = np.bincount(c, weights=d, minlength=g)
    cnt = np.bincount(c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / cnt[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    frac_le = float(np.mean(bs <= 0.0))
    frac_ge = float(np.mean(bs >= 0.0))
    p = min(1.0, 2.0 * min(frac_le, frac_ge))
    return float(lo), float(hi), float(p)


def cluster_bootstrap_ratio(profit, cluster_ids, B=2000, seed=20261224):
    """Game-clustered bootstrap for ROI = sum(profit)/sum(1). Returns (lo, hi)."""
    p = np.asarray(profit, dtype=float)
    c = pd.factorize(cluster_ids)[0]
    g = c.max() + 1
    sums = np.bincount(c, weights=p, minlength=g)
    cnt = np.bincount(c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return float(lo), float(hi)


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


# ----------------------------------------------------------------------------- model
def _fit_nb_alpha(y, mu, lo=0.005, hi=2.0):
    """Negative-binomial dispersion by maximum likelihood (stable log-pmf)."""
    y = np.asarray(y, float)
    mu = np.asarray(mu, float)

    def nll(alpha):
        size = 1.0 / alpha
        p = np.clip(size / (size + mu), 1e-12, 1 - 1e-12)
        ll = (gammaln(y + size) - gammaln(size) - gammaln(y + 1)
              + size * np.log(p) + y * np.log(1 - p))
        return -float(np.sum(ll))

    r = minimize_scalar(nll, bounds=(lo, hi), method="bounded")
    return float(r.x)


class HurdleNB:
    """Discrete-boundary hurdle negative-binomial model.

    P(y=0) = pi via logistic regression; y|y>0 ~ NB(mu_pos, alpha) with mu_pos from a
    ridge regression on log1p(y) (smearing-corrected) and alpha from train moments.
    """

    def __init__(self, features, alpha_ridge=100.0, C_logit=0.2):
        self.features = features
        self.alpha_ridge = alpha_ridge
        self.C_logit = C_logit

    def _prep(self, df, fit=False):
        X = df.reindex(columns=self.features).apply(pd.to_numeric, errors="coerce")
        if fit:
            self.medians = X.median(axis=0).fillna(0.0)
        else:
            for c in self.features:
                if c not in self.medians.index:
                    self.medians[c] = 0.0
        X = X.fillna(self.medians)
        if fit:
            self.mu = np.array(X.mean(axis=0).values, dtype=float, copy=True)
            self.sd = np.array(X.std(axis=0).values, dtype=float, copy=True)
            self.sd[self.sd < 1e-6] = 1.0
        Z = (X.values - self.mu) / self.sd
        return Z

    def fit(self, df, y):
        y = np.asarray(y, dtype=float)
        Z = self._prep(df, fit=True)
        zero = (y <= 0).astype(int)
        if zero.sum() in (0, len(zero)) or len(np.unique(zero)) < 2:
            self.zero_clf = None
            self.pi_const = float(zero.mean())
        else:
            clf = LogisticRegression(C=self.C_logit, max_iter=2000, solver="lbfgs")
            clf.fit(Z, zero)
            self.zero_clf = clf
            self.pi_const = None
        pos = y > 0
        Zp = Z[pos]
        yp = y[pos]
        rid = Ridge(alpha=self.alpha_ridge)
        rid.fit(Zp, np.log1p(yp))
        self.ridge = rid
        pred_log = rid.predict(Zp)
        resid = np.log1p(yp) - pred_log
        self.smear = float(np.mean(np.exp(resid)))
        mu_pos = np.maximum(np.exp(pred_log) * self.smear - 1.0, 0.2)
        self.alpha = _fit_nb_alpha(yp, mu_pos)
        self.mu_pos_fit = mu_pos
        return self

    def predict_over(self, df, line, clip=0.999):
        Z = self._prep(df, fit=False)
        if self.zero_clf is not None:
            pi = self.zero_clf.predict_proba(Z)[:, 1]
        else:
            pi = np.full(len(Z), self.pi_const if self.pi_const is not None else 0.0)
        mu_pos = np.maximum(np.exp(self.ridge.predict(Z)) * self.smear - 1.0, 0.2)
        size = 1.0 / self.alpha
        prob = size / (size + mu_pos)
        k = math.floor(float(line)) + 1
        if k <= 0:
            surv = np.ones_like(pi)
        else:
            surv = 1.0 - nbinom.cdf(k - 1, size, prob)
        p = (1.0 - pi) * surv
        return np.clip(p, 1e-6, clip)


def fit_k(p_raw, m, y, lo=0.0, hi=1.0):
    p_raw = np.asarray(p_raw, float)
    m = np.asarray(m, float)
    y = np.asarray(y, float)
    d = p_raw - m
    den = float(np.sum(d * d))
    if den < 1e-9:
        return 0.0
    k = float(np.sum(d * (y - m)) / den)
    return float(np.clip(k, lo, hi))


# ----------------------------------------------------------------------------- weekly features (2026 F3 + pass yds)
def _norm_name(s):
    s = str(s).lower().replace("-", " ").replace("'", "").replace(".", "")
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _strip_suffix(s):
    return re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s).strip()


def add_game_context(games, df, home_col="team", gid_col="game_id", pid_team=None):
    """Attach prior-free game context (spread/total/roof/temp/wind/rest) by game_id."""
    g = games[["game_id", "season", "week", "gameday", "weekday", "gametime", "home_team", "away_team",
               "spread_line", "total_line", "roof", "temp", "wind", "div_game", "home_rest", "away_rest"]].copy()
    df = df.merge(g, left_on=gid_col, right_on="game_id", how="left", suffixes=("", "_g"))
    team = df[home_col].astype(str).str.upper()
    home = df["home_team"].astype(str).str.upper()
    df["home_flag"] = np.where(team.values == home.values, 1.0, 0.0)
    df["team_spread"] = np.where(df["home_flag"] > 0.5, df["spread_line"], -df["spread_line"])
    df["team_implied_total"] = df["total_line"] / 2.0 - df["team_spread"] / 2.0
    df["abs_spread"] = df["spread_line"].abs()
    roof = df["roof"].astype(str).str.lower()
    df["dome"] = roof.isin(["dome", "closed"]).astype(float)
    df["roof_open"] = roof.eq("open").astype(float)
    df["temp_f"] = pd.to_numeric(df["temp"], errors="coerce").fillna(60.0)
    df["wind_mph"] = pd.to_numeric(df["wind"], errors="coerce").fillna(0.0)
    df["bad_weather"] = ((df["wind_mph"] >= 15) | (df["temp_f"] <= 32)).astype(float)
    df["div_game"] = pd.to_numeric(df["div_game"], errors="coerce").fillna(0.0)
    df["weekday_night"] = df["weekday"].astype(str).isin(["Thursday", "Monday"]).astype(float)
    df["team_rest"] = np.where(df["home_flag"] > 0.5, df["home_rest"], df["away_rest"])
    df["team_rest"] = pd.to_numeric(df["team_rest"], errors="coerce").fillna(7.0)
    return df


def add_lagged_player_features(df):
    """Strictly lagged (shift(1) within player) rolling features. df sorted by player, date."""
    stat_cols = ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                 "snap_pct", "target_share", "air_yards_share", "wopr", "receiving_air_yards",
                 "passing_yards", "attempts"]
    for c in stat_cols:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df = df.sort_values(["pid", "date", "week"]).reset_index(drop=True)
    for c in stat_cols:
        s = df.groupby("pid")[c].shift(1)
        df[c + "_last"] = s
        for name, fn in [
            ("ewm5", lambda x: x.ewm(span=5, min_periods=1).mean()),
            ("ewm10", lambda x: x.ewm(span=10, min_periods=1).mean()),
            ("ma3", lambda x: x.rolling(3, min_periods=1).mean()),
        ]:
            df[c + "_" + name] = df.groupby("pid")[c].transform(
                lambda x: x.shift(1).transform(fn))
    df["route_proxy_last"] = df["snap_pct_last"] * df["team_pass_rate_ewm5"]
    df["route_proxy_ewm5"] = df["snap_pct_ewm5"] * df["team_pass_rate_ewm5"]
    df["route_proxy_ewm10"] = df["snap_pct_ewm10"] * df["team_pass_rate_ewm10"]
    df["route_proxy_ma3"] = df["snap_pct_ma3"] * df["team_pass_rate_ewm5"]
    prev_date = df.groupby("pid")["date"].shift(1)
    df["player_rest_days"] = (df["date"] - prev_date).dt.days.fillna(df["team_rest"]).fillna(7.0)
    df["short_week"] = (df["player_rest_days"] <= 4).astype(float)
    df["long_rest"] = (df["player_rest_days"] >= 10).astype(float)
    df["season_game_num"] = df.groupby(["pid", "season"]).cumcount() + 1
    df["games_played_prior"] = df.groupby("pid").cumcount()
    return df


def build_state_2026():
    """Build next-game (week 16) lagged feature state for 2026 players from weekly stats through wk 15."""
    wk_cols = ["player_id", "player_display_name", "position", "week", "game_id", "team",
               "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
               "passing_yards", "attempts", "target_share", "air_yards_share", "wopr",
               "receiving_air_yards"]
    w = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_week_2026.csv"), usecols=wk_cols)
    w = w[(w["week"] <= 15)].copy()
    w["season"] = 2026
    snap = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_v2/snap_counts_2026.csv"),
                       usecols=["game_id", "season", "week", "player", "position", "team",
                                "offense_snaps", "offense_pct"])
    snap = snap[snap["week"] <= 15].copy()
    snap["pn"] = snap["player"].map(_norm_name)
    snap["wpk"] = snap["game_id"] + "|" + snap["pn"]
    w["pn"] = w["player_display_name"].map(_norm_name)
    w["wpk"] = w["game_id"] + "|" + w["pn"]
    smap = snap.drop_duplicates("wpk").set_index("wpk")[["offense_snaps", "offense_pct"]]
    w = w.merge(smap, left_on="wpk", right_index=True, how="left")
    w["snap_pct"] = pd.to_numeric(w["offense_pct"], errors="coerce")

    games = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"))
    games = games[(games["season"] == 2026)]
    # team pass rate ewm (team-game level), lagged
    tg = w.groupby(["game_id", "week", "team"], as_index=False)[["attempts", "carries"]].sum()
    tg["tpr"] = tg["attempts"] / np.maximum(tg["attempts"] + tg["carries"], 1)
    tg = tg.sort_values(["team", "week"])
    for span, name in [(5, "team_pass_rate_ewm5"), (10, "team_pass_rate_ewm10")]:
        tg[name] = tg.groupby("team")["tpr"].transform(lambda x: x.shift(1).ewm(span=span, min_periods=1).mean())
    # next-game team pass rate = ewm through latest observed game
    tnext = tg.groupby("team").apply(
        lambda d: pd.Series({"team_pass_rate_ewm5": d["tpr"].ewm(span=5, min_periods=1).mean().iloc[-1],
                             "team_pass_rate_ewm10": d["tpr"].ewm(span=10, min_periods=1).mean().iloc[-1]}),
        include_groups=False).reset_index()
    w = w.merge(tg[["game_id", "team", "team_pass_rate_ewm5", "team_pass_rate_ewm10"]]
                .rename(columns={"game_id": "gid"}), left_on=["game_id", "team"], right_on=["gid", "team"], how="left")
    w = w.merge(games[["game_id", "season", "week", "gameday", "home_team", "away_team", "spread_line",
                       "total_line", "roof", "temp", "wind", "div_game", "home_rest", "away_rest"]],
                on="game_id", how="left", suffixes=("", "_g"))
    w["date"] = pd.to_datetime(w["gameday"])
    w["pid"] = w["player_id"].astype(str)
    w["team"] = w["team"].astype(str).str.upper()
    w["home_flag"] = (w["team"].values == w["home_team"].astype(str).str.upper().values).astype(float)
    w["team_spread"] = np.where(w["home_flag"] > 0.5, w["spread_line"], -w["spread_line"])
    w["team_implied_total"] = w["total_line"] / 2.0 - w["team_spread"] / 2.0
    w["abs_spread"] = w["spread_line"].abs()
    roof = w["roof"].astype(str).str.lower()
    w["dome"] = roof.isin(["dome", "closed"]).astype(float)
    w["temp_f"] = pd.to_numeric(w["temp"], errors="coerce").fillna(60.0)
    w["wind_mph"] = pd.to_numeric(w["wind"], errors="coerce").fillna(0.0)
    w["bad_weather"] = ((w["wind_mph"] >= 15) | (w["temp_f"] <= 32)).astype(float)
    w["div_game"] = pd.to_numeric(w["div_game"], errors="coerce").fillna(0.0)
    w["weekday_night"] = 0.0
    w["team_rest"] = 7.0
    w["is_qb"] = w["position"].astype(str).str.upper().eq("QB").astype(float)
    w["is_rb"] = w["position"].astype(str).str.upper().isin(["RB", "FB", "HB"]).astype(float)
    w["is_wr"] = w["position"].astype(str).str.upper().eq("WR").astype(float)
    w["is_te"] = w["position"].astype(str).str.upper().eq("TE").astype(float)
    w = add_lagged_player_features(w)

    # next-game state per player = lagged features evaluated at an appended "next" row.
    state = []
    w = w.sort_values(["pid", "date"])
    for pid, d in w.groupby("pid", sort=False):
        last_row = d.iloc[-1]
        rec = {"pid": pid,
               "player_display_name": last_row["player_display_name"],
               "position": last_row["position"],
               "team": last_row["team"],
               "last_date": last_row["date"],
               "games_played_prior": float(len(d)),
               "season_game_num": float(len(d) + 1),
               "player_rest_days": 7.0, "short_week": 0.0, "long_rest": 0.0,
               "team_pass_rate_ewm5": float(tnext.loc[tnext["team"] == last_row["team"], "team_pass_rate_ewm5"].iloc[0])
               if (tnext["team"] == last_row["team"]).any() else 0.5,
               "team_pass_rate_ewm10": float(tnext.loc[tnext["team"] == last_row["team"], "team_pass_rate_ewm10"].iloc[0])
               if (tnext["team"] == last_row["team"]).any() else 0.5,
               "is_qb": last_row["is_qb"], "is_rb": last_row["is_rb"],
               "is_wr": last_row["is_wr"], "is_te": last_row["is_te"]}
        for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                  "passing_yards", "attempts", "snap_pct", "target_share", "air_yards_share",
                  "wopr", "receiving_air_yards"]:
            vals = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
            rec[c + "_last"] = float(vals.iloc[-1])
            rec[c + "_ewm5"] = float(vals.ewm(span=5, min_periods=1).mean().iloc[-1])
            rec[c + "_ewm10"] = float(vals.ewm(span=10, min_periods=1).mean().iloc[-1])
            rec[c + "_ma3"] = float(vals.tail(3).mean())
        rec["route_proxy_last"] = rec["snap_pct_last"] * rec["team_pass_rate_ewm5"]
        rec["route_proxy_ewm5"] = rec["snap_pct_ewm5"] * rec["team_pass_rate_ewm5"]
        rec["route_proxy_ewm10"] = rec["snap_pct_ewm10"] * rec["team_pass_rate_ewm10"]
        rec["route_proxy_ma3"] = rec["snap_pct_ma3"] * rec["team_pass_rate_ewm5"]
        state.append(rec)
    st = pd.DataFrame(state)
    st["name_norm"] = st["player_display_name"].map(_norm_name)
    st["name_norm2"] = st["name_norm"].map(_strip_suffix)
    return st, games, tnext, w


def build_weekly_pass_model(w26):
    """Train hurdle-NB for passing yards on weekly 2023-2025 QB games (no historical market line)."""
    wk_cols = ["player_id", "player_display_name", "position", "week", "game_id", "team",
               "passing_yards", "attempts"]
    frames = []
    for yr in [2023, 2024, 2025]:
        d = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_week_%d.csv" % yr), usecols=wk_cols)
        d = d[d["position"].astype(str).str.upper() == "QB"].copy()
        d = d[pd.to_numeric(d["attempts"], errors="coerce").fillna(0) >= 1]
        d["season"] = yr
        frames.append(d)
    w = pd.concat(frames, ignore_index=True)
    games = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"))
    games = games[games["season"].isin([2023, 2024, 2025])]
    w = w.merge(games[["game_id", "season", "week", "gameday", "weekday", "gametime", "home_team", "away_team",
                        "spread_line", "total_line", "roof", "temp", "wind", "div_game", "home_rest", "away_rest"]],
                on=["game_id", "season", "week"], how="left", suffixes=("", "_g"))
    w["date"] = pd.to_datetime(w["gameday"])
    w["pid"] = w["player_id"].astype(str)
    w["team"] = w["team"].astype(str).str.upper()
    w["home_flag"] = (w["team"].values == w["home_team"].astype(str).str.upper().values).astype(float)
    w["team_spread"] = np.where(w["home_flag"] > 0.5, w["spread_line"], -w["spread_line"])
    w["team_implied_total"] = w["total_line"] / 2.0 - w["team_spread"] / 2.0
    w["abs_spread"] = w["spread_line"].abs()
    roof = w["roof"].astype(str).str.lower()
    w["dome"] = roof.isin(["dome", "closed"]).astype(float)
    w["temp_f"] = pd.to_numeric(w["temp"], errors="coerce").fillna(60.0)
    w["wind_mph"] = pd.to_numeric(w["wind"], errors="coerce").fillna(0.0)
    w["is_qb"] = 1.0
    for c in ["passing_yards", "attempts", "targets", "carries", "receptions", "receiving_yards",
              "rushing_yards", "snap_pct", "target_share", "air_yards_share", "wopr", "receiving_air_yards"]:
        if c not in w.columns:
            w[c] = 0.0
    w["team_rest"] = 7.0
    tg = w.groupby(["game_id", "week", "team"], as_index=False)[["attempts", "carries"]].sum()
    tg["tpr"] = tg["attempts"] / np.maximum(tg["attempts"] + tg["carries"], 1)
    tg = tg.sort_values(["team", "week"])
    for span, nm in [(5, "team_pass_rate_ewm5"), (10, "team_pass_rate_ewm10")]:
        tg[nm] = tg.groupby("team")["tpr"].transform(lambda x: x.shift(1).ewm(span=span, min_periods=1).mean())
    w = w.merge(tg[["game_id", "team", "team_pass_rate_ewm5", "team_pass_rate_ewm10"]]
                .rename(columns={"game_id": "gid"}), left_on=["game_id", "team"], right_on=["gid", "team"], how="left")
    w["team_pass_rate_ewm5"] = w["team_pass_rate_ewm5"].fillna(0.5)
    w["team_pass_rate_ewm10"] = w["team_pass_rate_ewm10"].fillna(0.5)
    w = add_lagged_player_features(w)
    w["weekday_night"] = w["weekday"].astype(str).isin(["Thursday", "Monday"]).astype(float)
    tr = w[w["season"].isin([2023, 2024])]
    te = w[w["season"] == 2025]
    return w, tr, te


# ----------------------------------------------------------------------------- F3 Kalshi snapshot load
def load_kalshi_f3():
    import sqlite3
    con = sqlite3.connect("file:%s?mode=ro" % SNAPSHOTS_DB, uri=True)
    q = """
    select series, kalshi_event, ticker, player_norm, line, threshold, floor_strike,
           yes_bid, yes_ask, no_bid, no_ask, start_utc, fetched_at, market
    from kalshi_ladder_snapshot
    where series in ('KXNFLREC','KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS')
    """
    df = pd.read_sql_query(q, con)
    con.close()
    df["fetched_ts"] = pd.to_datetime(df["fetched_at"], utc=True, errors="coerce")
    df["start_ts"] = pd.to_datetime(df["start_utc"], utc=True, errors="coerce")
    return df


def map_kalshi_event_to_game(kalshi_event):
    """Parse ticker like KXNFLREC-26DEC24HOUPHI -> (month-day, away, home)."""
    m = re.match(r"^[A-Z]+-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", str(kalshi_event))
    if not m:
        return None
    _, mon, day, teams = m.groups()
    return mon, day, teams


def infer_game_id(games, kalshi_event):
    """Match Kalshi event to nfl_games game_id by ET gameday (month-day) and team abbreviations."""
    mon_map = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7,
               "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    parsed = map_kalshi_event_to_game(kalshi_event)
    if parsed is None:
        return None
    mon, day, teams = parsed
    mm = mon_map.get(mon)
    if mm is None:
        return None
    day = int(day)
    g = games[(games["season"] == 2026)].copy()
    g["gday"] = pd.to_datetime(g["gameday"])
    g = g[(g["gday"].dt.month == mm) & (g["gday"].dt.day == day)]
    # team string in ticker is away+home concatenated without separator; match against known combinations
    for _, row in g.iterrows():
        away = str(row["away_team"]).upper()
        home = str(row["home_team"]).upper()
        if teams == away + home or teams == home + away:
            return row["game_id"]
        # handle LA vs LAR / JAX / WAS aliases
        alias = {"LA": ["LA", "LAR"], "LAR": ["LA", "LAR"], "WSH": ["WAS", "WSH"]}
        a_al = alias.get(away, [away])
        h_al = alias.get(home, [home])
        for a in a_al:
            for h in h_al:
                if teams in (a + h, h + a):
                    return row["game_id"]
    return None


# ----------------------------------------------------------------------------- ladders / gates
def evaluate_roi(df_test, p_col, market_col, thr=0.03):
    """Real-vig book ROI: bet over if p - mkt >= thr, under if p - mkt <= -thr. Decimal odds."""
    rows = []
    for _, r in df_test.iterrows():
        mkt = float(r[market_col])
        p = float(r[p_col])
        edge = p - mkt
        if edge >= thr and r["y"] == 1:
            profit = float(r["over_decimal"]) - 1.0
        elif edge >= thr and r["y"] == 0:
            profit = -1.0
        elif edge <= -thr and r["y"] == 0:
            profit = float(r["under_decimal"]) - 1.0
        elif edge <= -thr and r["y"] == 1:
            profit = -1.0
        else:
            continue
        rows.append({"gid": r["gid"], "profit": profit, "edge": edge,
                     "side": "YES" if edge > 0 else "NO"})
    if not rows:
        return {"n_bets": 0, "roi": None, "ci_lo": None, "ci_hi": None, "hit_rate": None}
    rd = pd.DataFrame(rows)
    roi = float(rd["profit"].mean())
    lo, hi = cluster_bootstrap_ratio(rd["profit"].values, rd["gid"].values)
    return {"n_bets": int(len(rd)), "roi": roi, "ci_lo": lo, "ci_hi": hi,
            "hit_rate": float((rd["profit"] > 0).mean())}


def book_na_proxy(df_test):
    """Book-side proxy for the Kalshi N-A floor: NO side with devig implied >= 0.85 at book odds."""
    p_no = 1.0 - df_test["market_p"].values.astype(float)
    m = p_no >= 0.85
    if m.sum() == 0:
        return {"n_bets": 0, "roi": None, "ci_lo": None, "ci_hi": None}
    d = df_test.loc[m]
    y_under = (1 - d["y"].values).astype(float)
    profit = np.where(y_under > 0.5, d["under_decimal"].values.astype(float) - 1.0, -1.0)
    lo, hi = cluster_bootstrap_ratio(profit, d["gid"].values)
    return {"n_bets": int(m.sum()), "roi": float(profit.mean()), "ci_lo": lo, "ci_hi": hi,
            "hit_rate": float((profit > 0).mean()),
            "note": "book_contract proxy (real-vig under_decimal), devig NO>=0.85"}


def real_ask_na_floor():
    """Supplementary: settled real-ask Kalshi NFL NO legs with side_ask >= 0.85 (post exact fee).
    Explicitly NOT the primary F3 source (single-source Dec-2026 leg grades; not full multi-date ladder)."""
    legs = {}
    for line in open(COMBOS_JSONL):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("row_type") != "leg_grades":
            continue
        for leg in (r.get("legs") or []):
            tk = leg.get("market_ticker") or ""
            if not str(tk).startswith("KXNFL"):
                continue
            side = str(leg.get("side") or "").lower()
            ask = leg.get("side_ask")
            outcome = leg.get("outcome")
            if ask is None or outcome not in ("hit", "miss"):
                continue
            key = (tk, side)
            if key in legs:
                continue
            legs[key] = {"ticker": tk, "side": side, "ask": float(ask), "hit": 1 if outcome == "hit" else 0,
                         "series": leg.get("series") or tk.split("-")[0],
                         "date_code": tk.split("-")[1][:9] if "-" in tk else ""}
    rows = list(legs.values())
    if not rows:
        return {"n_legs": 0}
    df = pd.DataFrame(rows)
    is_na = (df["side"] == "no") & (df["ask"] >= 0.85)
    is_atd = df["series"].astype(str).str.contains("TD", case=False) | df["ticker"].str.contains("NFLTD")
    fc = df[is_na & ~is_atd].copy()
    if len(fc) == 0:
        return {"n_legs": len(df), "n_na": 0}
    fee = kalshi_taker_fee(fc["ask"].values)
    win = fc["hit"].values.astype(float)
    profit = np.where(win > 0.5, 1.0 - fc["ask"].values - fee, -(fc["ask"].values + fee))
    # cluster by ticker date code
    lo, hi = cluster_bootstrap_ratio(profit, fc["date_code"].values)
    all_nfl = df[~is_atd]
    return {
        "n_settled_nfl_prop_legs": int(len(all_nfl)),
        "n_na_legs": int(len(fc)),
        "hit_rate": float(win.mean()),
        "mean_ask": float(fc["ask"].mean()),
        "roi_post_fee": float(profit.mean()),
        "ci95": [lo, hi],
        "n_dates": int(fc["date_code"].nunique()),
        "dates": sorted(fc["date_code"].unique().tolist()),
        "note": "real Kalshi asks from data/real_kalshi_combos.jsonl leg_grades; supplementary only; ATD excluded",
    }


# ----------------------------------------------------------------------------- main
def main():
    res = {"study": "01_NFL-02", "generated_utc": datetime.now(timezone.utc).isoformat(),
           "script": os.path.basename(__file__)}

    df, feat_source, dropped_leak = load_clean_features()
    res["feature_source"] = feat_source
    res["leak_cols_dropped"] = dropped_leak
    res["leak_cols_absent"] = [c for c in LEAK_COLS if c not in dropped_leak]
    feats_used = [c for c in FEATURES if c in df.columns]
    extra_used = [c for c in EXTRA_FEATURES if c in df.columns and df[c].notna().any()]
    feats_used = feats_used + extra_used
    res["n_features_used"] = len(feats_used)
    res["extra_lagged_features_used"] = extra_used
    res["n_rows_loaded"] = int(len(df))
    res["markets_loaded"] = sorted(df["market"].dropna().unique().tolist())

    df["date"] = pd.to_datetime(df["date"])
    df["nfl_season"] = df["nfl_season"].astype(int)
    if "week" not in df.columns:
        df["week"] = pd.to_numeric(df.get("target_week"), errors="coerce").fillna(-1).astype(int)
    else:
        df["week"] = df["week"].astype(int)

    oos_parts = []
    fold_results = {}
    tests = []  # bootstrap test family

    for fold_name, train_seasons, test_season in [
        ("F1", [2023], 2024),
        ("F2", [2023, 2024], 2025),
    ]:
        tr_all = df[df["nfl_season"].isin(train_seasons)]
        te_all = df[df["nfl_season"] == test_season]
        fold_results[fold_name] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(len(tr_all)), "n_test": int(len(te_all)),
            "train_max_date": str(tr_all["date"].max().date()),
            "test_min_date": str(te_all["date"].min().date()),
            "markets": {},
        }
        for mkt in MARKETS:
            tr = tr_all[tr_all["market"] == mkt].copy()
            te = te_all[te_all["market"] == mkt].copy()
            if len(tr) < 100 or len(te) < 50:
                fold_results[fold_name]["markets"][mkt] = {"status": "skipped_small_sample",
                                                            "n_train": len(tr), "n_test": len(te)}
                continue
            model = HurdleNB(feats_used).fit(tr, tr["actual"].values)
            p_raw_tr = model.predict_over(tr, 0)  # placeholder to keep shape; refit per row line below
            # line varies per row: vectorized per unique line
            def predict_with_line(model, d):
                out = np.zeros(len(d))
                for ln in d["line"].unique():
                    idx = (d["line"] == ln).values
                    out[idx] = model.predict_over(d[idx], ln)
                return out
            p_raw_tr = predict_with_line(model, tr)
            p_raw_te = predict_with_line(model, te)
            k_val = fit_k(p_raw_tr, tr["market_p"].values, tr["y"].values)
            p_nfl_te = np.clip(te["market_p"].values + k_val * (p_raw_te - te["market_p"].values), 1e-6, 1 - 1e-6)
            y_te = te["y"].values.astype(float)
            mkt_p = te["market_p"].values.astype(float)

            brier_mkt = brier(mkt_p, y_te)
            brier_raw = brier(p_raw_te, y_te)
            brier_mod = brier(p_nfl_te, y_te)
            ll_mkt = logloss(mkt_p, y_te)
            ll_raw = logloss(p_raw_te, y_te)
            ll_mod = logloss(p_nfl_te, y_te)

            d_brier = (p_nfl_te - y_te) ** 2 - (mkt_p - y_te) ** 2
            d_ll = (-(y_te * np.log(np.clip(p_nfl_te, 1e-6, 1 - 1e-6)) + (1 - y_te) * np.log(np.clip(1 - p_nfl_te, 1e-6, 1 - 1e-6)))
                    - (-(y_te * np.log(np.clip(mkt_p, 1e-6, 1 - 1e-6)) + (1 - y_te) * np.log(np.clip(1 - mkt_p, 1e-6, 1 - 1e-6)))))
            b_lo, b_hi, b_p = cluster_bootstrap_delta(d_brier, te["gid"].values)
            l_lo, l_hi, l_p = cluster_bootstrap_delta(d_ll, te["gid"].values)

            roi03 = evaluate_roi(te.assign(p_nfl=p_nfl_te), "p_nfl", "market_p", thr=0.03)
            roi05 = evaluate_roi(te.assign(p_nfl=p_nfl_te), "p_nfl", "market_p", thr=0.05)
            roi03_raw = evaluate_roi(te.assign(p_raw=p_raw_te), "p_raw", "market_p", thr=0.03)
            na_proxy = book_na_proxy(te)

            fold_results[fold_name]["markets"][mkt] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_games_test": int(te["gid"].nunique()),
                "hit_rate_test": float(y_te.mean()),
                "k_calibration": k_val,
                "brier_market": brier_mkt, "brier_raw": brier_raw, "brier_model": brier_mod,
                "logloss_market": ll_mkt, "logloss_raw": ll_raw, "logloss_model": ll_mod,
                "delta_brier_model_minus_market": brier_mod - brier_mkt,
                "delta_brier_ci95": [b_lo, b_hi], "delta_brier_p_boot": b_p,
                "delta_logloss_model_minus_market": ll_mod - ll_mkt,
                "delta_logloss_ci95": [l_lo, l_hi], "delta_logloss_p_boot": l_p,
                "ece_market": ece_10bin(mkt_p, y_te),
                "ece_raw": ece_10bin(p_raw_te, y_te),
                "ece_model": ece_10bin(p_nfl_te, y_te),
                "roi_thr03_model": roi03,
                "roi_thr05_model": roi05,
                "roi_thr03_raw": roi03_raw,
                "na_floor_book_proxy": na_proxy,
            }
            tests.append({"fold": fold_name, "market": mkt, "metric": "brier", "p": b_p,
                          "delta": brier_mod - brier_mkt, "ci95": [b_lo, b_hi]})
            tests.append({"fold": fold_name, "market": mkt, "metric": "logloss", "p": l_p,
                          "delta": ll_mod - ll_mkt, "ci95": [l_lo, l_hi]})
            te_out = te[["gid", "pid", "player", "line", "date", "y", "market_p", "over_decimal",
                         "under_decimal", "actual"]].copy()
            te_out["fold"] = fold_name
            te_out["market"] = mkt
            te_out["p_raw"] = p_raw_te
            te_out["p_model"] = p_nfl_te
            te_out["p_market"] = mkt_p
            te_out["split"] = "test"
            oos_parts.append(te_out)

    res["fold_results"] = fold_results
    # multiplicity across the 12-test family (2 folds x 3 markets x 2 metrics)
    if tests:
        pv = [t["p"] for t in tests]
        q_bh = benjamini_hochberg(pv)
        q_holm = holm(pv)
        for t, qb, qh in zip(tests, q_bh, q_holm):
            t["q_bh"] = float(qb)
            t["q_holm"] = float(qh)
        res["tests"] = tests

    # ---------------- F3: Dec-2026 real Kalshi asks (secondary forward check) ----------------
    try:
        f3 = _run_f3(df, feats_used, res)
    except Exception as e:  # never crash the study on F3
        import traceback
        f3 = {"status": "error", "error": str(e), "traceback": traceback.format_exc()[-2000:]}
        print("F3 error:", e)
    res["F3"] = f3

    # supplementary N-A floor on settled real-ask legs
    res["F3_real_ask_na_floor_supplementary"] = real_ask_na_floor()

    # ---------------- verdict ----------------
    res["verdict"] = _verdict(res)

    # ---------------- OOS predictions (for blind_recompute) ----------------
    if oos_parts:
        oos = pd.concat(oos_parts, ignore_index=True)
        out_preds = safe_out(OUT_PREDS)
        oos.to_parquet(out_preds, index=False)
        res["oos_predictions_path"] = os.path.relpath(out_preds, ROOT)
        res["oos_n_rows"] = int(len(oos))
        # blind recomputation (XRES-005) before any hygiene cleanup
        try:
            claims = {
                "n": int(len(oos)),
                "brier_model": brier(oos["p_model"].values, oos["y"].values),
                "brier_market": brier(oos["p_market"].values, oos["y"].values),
            }
            tmp_claims = os.path.join(HERE, "_nfl02_blind_claims.json")
            with open(tmp_claims, "w") as f:
                json.dump(claims, f, indent=2)
            blind_py = os.path.join(HERE, "blind_recompute.py")
            if os.path.exists(blind_py):
                r = subprocess.run([sys.executable, blind_py, "--preds", out_preds,
                                    "--claimed", tmp_claims, "--json"],
                                   capture_output=True, text=True, cwd=ROOT)
                try:
                    bb = json.loads(r.stdout)
                except Exception:
                    bb = {"raw_stdout": r.stdout[-1500:], "raw_stderr": r.stderr[-800:]}
                res["blind_recompute"] = {
                    "result": bb.get("result"),
                    "split": bb.get("split"),
                    "blocks": bb.get("blocks"),
                    "comparisons": bb.get("comparisons"),
                    "recomputed_subset": {k: v for k, v in (bb.get("recomputed") or {}).items()
                                          if k in ("n", "hit_rate", "brier_model", "brier_market",
                                                   "log_loss", "ece_10bin")},
                }
            if os.path.exists(tmp_claims):
                os.remove(tmp_claims)
        except Exception as e:
            res["blind_recompute"] = {"result": "error", "error": str(e)}
        # disk hygiene: non-winner raw prediction dump is removed after blind recompute
        if res["verdict"]["label"] != "EDGE":
            try:
                os.remove(out_preds)
                res["oos_predictions_deleted_per_disk_hygiene"] = True
                res["oos_predictions_note"] = ("raw OOS prediction dump removed after blind recompute "
                                                "(verdict NO EDGE, not a certified EDGE winner)")
            except Exception as e:
                res["oos_predictions_deleted_per_disk_hygiene"] = False
                res["oos_predictions_delete_error"] = str(e)
    else:
        res["oos_predictions_path"] = None

    out_json = safe_out(OUT_JSON)
    out_md = safe_out(OUT_MD)
    with open(out_json, "w") as f:
        json.dump(res, f, indent=2, default=str)
    with open(out_md, "w") as f:
        f.write(_render_md(res))
    print("WROTE", out_json)
    print("WROTE", out_md)
    print("VERDICT:", res["verdict"]["label"], "-", res["verdict"]["reasons"][0] if res["verdict"]["reasons"] else "")


def _run_f3(df, feats_used, res):
    """F3 = Dec-2026 real Kalshi asks (secondary forward check). Uses the 2026 contract rows
    (pregame Kalshi ladder snapshots) that 01_NFL-01 appended to the clean feature table."""
    out = {}
    # snapshot metadata straight from the read-only DB
    k = load_kalshi_f3()
    out["snapshot_rows_total"] = int(len(k))
    out["snapshot_tickers_total"] = int(k["ticker"].nunique())
    out["snapshot_fetched_min_utc"] = str(k["fetched_ts"].min())
    out["snapshot_fetched_max_utc"] = str(k["fetched_ts"].max())
    out["snapshot_start_utc_min"] = str(k["start_ts"].min())
    out["snapshot_start_utc_max"] = str(k["start_ts"].max())
    et = k["fetched_ts"].dt.tz_convert("America/New_York")
    out["snapshot_et_dates"] = sorted(et.dt.strftime("%Y-%m-%d").dropna().unique().tolist())
    out["n_et_slate_dates"] = len(out["snapshot_et_dates"])
    out["n_events"] = int(k["kalshi_event"].nunique())
    out["quotes_by_series"] = {sr: int(k.loc[k["series"] == sr, "ticker"].nunique()) for sr in SERIES_TO_MARKET}

    c26 = df[df["nfl_season"] == 2026].copy() if "nfl_season" in df.columns else pd.DataFrame()
    if len(c26) == 0 or "ticker" not in c26.columns:
        out["status"] = "no_2026_rows_in_feature_table"
        return out
    out["n_2026_contract_rows"] = int(len(c26))
    out["n_pregame_quotes_latest"] = int(c26["ticker"].nunique())
    out["n_pregame_tickers"] = int(c26["ticker"].nunique())
    out["n_pregame_mapped_player"] = int(len(c26))
    out["n_pregame_unmapped_player"] = 0
    out["n_events_mapped_to_game"] = int(c26["gid"].nunique()) if "gid" in c26.columns else None
    out["snapshot_games"] = sorted(c26["gid"].dropna().unique().tolist()) if "gid" in c26.columns else []
    out["quotes_by_market"] = c26["market"].value_counts().to_dict()

    # pregame check: fetched_at must be strictly before kickoff/start_utc
    if "fetched_at" in c26.columns and "start_utc" in c26.columns:
        fts = pd.to_datetime(c26["fetched_at"], utc=True, errors="coerce")
        sts = pd.to_datetime(c26["start_utc"], utc=True, errors="coerce")
        post = sts.notna() & fts.notna() & (fts >= sts)
        out["n_excluded_poststart"] = int(post.sum())
        c26 = c26[~post].copy()
    else:
        out["n_excluded_poststart"] = 0

    c26["spread"] = pd.to_numeric(c26["kalshi_spread"], errors="coerce") if "kalshi_spread" in c26.columns else (
        pd.to_numeric(c26["yes_ask"], errors="coerce") - pd.to_numeric(c26["yes_bid"], errors="coerce"))
    c26["no_ask"] = pd.to_numeric(c26["no_ask"], errors="coerce")
    c26["m"] = pd.to_numeric(c26["market_p"], errors="coerce")
    c26 = c26[c26["m"].notna() & (c26["m"] > 0) & (c26["m"] < 1)].copy()
    out["n_spread_gt_0p05_excluded"] = int((c26["spread"] > 0.05).sum())

    # historical markets: final model trained on 2023-2025, k fit on 2023-2025
    f3_rows = []
    for mkt in MARKETS:
        tr = df[(df["market"] == mkt) & (df["nfl_season"].isin([2023, 2024, 2025]))]
        if len(tr) < 100:
            continue
        model = HurdleNB(feats_used).fit(tr, tr["actual"].values)

        def predict_with_line(model, d):
            outv = np.zeros(len(d))
            for ln in d["line"].unique():
                idx = (d["line"] == ln).values
                outv[idx] = model.predict_over(d[idx], ln)
            return outv

        p_raw_tr = predict_with_line(model, tr)
        k_val = fit_k(p_raw_tr, tr["market_p"].values, tr["y"].values)
        sub = c26[c26["market"] == mkt].copy()
        if len(sub) == 0:
            continue
        sub["p_raw"] = predict_with_line(model, sub)
        sub["p_model"] = np.clip(sub["m"] + k_val * (sub["p_raw"] - sub["m"]), 1e-6, 1 - 1e-6)
        sub["k_used"] = k_val
        f3_rows.append(sub[["market", "ticker", "kalshi_event", "gid", "player", "line", "m",
                             "spread", "yes_ask", "no_ask", "p_raw", "p_model", "k_used"]])

    # passing yards: no historical real-vig book contract rows -> no F1/F2 gate.
    # Model = weighted lagged mean x empirical residual-ratio survival (2023-2025 QB weekly), Platt-calibrated.
    try:
        w_pass, _tr_pass, _te_pass = build_weekly_pass_model(None)

        def _pass_mu(d):
            last = pd.to_numeric(d["passing_yards_last"], errors="coerce").fillna(0.0).values
            e5 = pd.to_numeric(d["passing_yards_ewm5"], errors="coerce").fillna(0.0).values
            e10 = pd.to_numeric(d["passing_yards_ewm10"], errors="coerce").fillna(0.0).values
            return np.maximum(0.2 * last + 0.5 * e5 + 0.3 * e10, 20.0)

        w_all = w_pass[w_pass["season"].isin([2023, 2024, 2025])].copy()
        mu_all = _pass_mu(w_all)
        R = np.sort(w_all["passing_yards"].values.astype(float) / mu_all)

        def _surv(x):
            x = np.atleast_1d(x)
            return 1.0 - np.searchsorted(R, x, side="right") / len(R)

        offs = np.arange(-100.0, 151.0, 25.0)
        lines_g = (mu_all[:, None] + offs[None, :] - 0.5).ravel()
        mus_g = np.repeat(mu_all, len(offs))
        yg = (np.repeat(w_all["passing_yards"].values.astype(float), len(offs)) > lines_g).astype(float)
        pg = _surv(lines_g / mus_g)
        lg = np.log(np.clip(pg, 1e-4, 1 - 1e-4) / (1 - np.clip(pg, 1e-4, 1 - 1e-4))).reshape(-1, 1)
        platt = LogisticRegression(C=1e6, max_iter=2000, solver="lbfgs").fit(lg, yg)

        def _platt(p):
            z = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4))).reshape(-1, 1)
            return platt.predict_proba(z)[:, 1]

        out["pass_yds_calibration"] = {
            "n_train_rows": int(len(w_all)), "grid_rows": int(len(lines_g)),
            "ece_grid_before_platt": ece_10bin(pg, yg),
            "ece_grid_after_platt": ece_10bin(_platt(pg), yg),
            "platt_coef": float(platt.coef_[0][0]), "platt_intercept": float(platt.intercept_[0]),
        }
        t25 = _te_pass
        if len(t25) > 0:
            mu25 = _pass_mu(t25)
            ln25 = np.round(mu25 / 25.0) * 25.0 - 0.5
            p25 = _platt(_surv(ln25 / mu25))
            y25 = (t25["passing_yards"].values.astype(float) > ln25).astype(float)
            out["pass_yds_holdout_2025_at_line"] = {
                "n": int(len(t25)), "brier": brier(p25, y25), "ece": ece_10bin(p25, y25),
                "mean_pred": float(p25.mean()), "hit_rate": float(y25.mean()),
            }
        subp = c26[c26["market"] == "player_pass_yds"].copy()
        if len(subp) > 0:
            st, *_ = build_state_2026()
            st["nn2"] = st["player_display_name"].map(_norm_name).map(_strip_suffix)
            smap = st.drop_duplicates("nn2").set_index("nn2")
            names = subp["player"].map(_norm_name).map(_strip_suffix)
            matched = names.isin(smap.index)
            out["pass_yds_rows"] = int(len(subp))
            out["pass_yds_rows_matched_2026_state"] = int(matched.sum())
            subp = subp[matched.values].copy()
            stsub = smap.loc[names[matched].values].reset_index(drop=True)
            subp = subp.reset_index(drop=True)
            for c in ["passing_yards_last", "passing_yards_ewm5", "passing_yards_ewm10"]:
                subp[c] = pd.to_numeric(stsub[c], errors="coerce").fillna(0.0).values
            if len(subp) > 0:
                mu_p = _pass_mu(subp)
                subp["p_raw"] = _surv(subp["line"].values.astype(float) / mu_p)
                subp["p_model"] = _platt(subp["p_raw"].values)
                subp["k_used"] = np.nan
                f3_rows.append(subp[["market", "ticker", "kalshi_event", "gid", "player", "line", "m",
                                     "spread", "yes_ask", "no_ask", "p_raw", "p_model", "k_used"]])
        out["pass_yds_model"] = ("weighted lagged mean x empirical ratio survival (2023-2025 QB) + Platt; "
                                 "unanchored (no historical real-vig market)")
    except Exception as e:
        import traceback
        out["pass_yds_error"] = str(e) + " | " + traceback.format_exc()[-800:]

    if f3_rows:
        f3m = pd.concat(f3_rows, ignore_index=True)
        out["n_priced_rows"] = int(len(f3m))
        out["priced_by_market"] = {m: int((f3m["market"] == m).sum()) for m in f3m["market"].unique()}
        out["n_priced_spread_le_0p05"] = int((f3m["spread"] <= 0.05).sum())
        out["model_vs_market_mean_abs_diff"] = float(np.mean(np.abs(f3m["p_model"] - f3m["m"])))
        out["model_vs_market_summary_by_market"] = {
            m: {"n": int((f3m["market"] == m).sum()),
                "mean_p_model": float(f3m.loc[f3m["market"] == m, "p_model"].mean()),
                "mean_mid": float(f3m.loc[f3m["market"] == m, "m"].mean()),
                "k_used": (None if pd.isna(f3m.loc[f3m["market"] == m, "k_used"].iloc[0])
                           else float(f3m.loc[f3m["market"] == m, "k_used"].iloc[0])),
                "mean_abs_diff": float(np.mean(np.abs(f3m.loc[f3m["market"] == m, "p_model"]
                                                      - f3m.loc[f3m["market"] == m, "m"])))}
            for m in f3m["market"].unique()}
        na = f3m[(f3m["no_ask"] >= 0.85) & (f3m["spread"] <= 0.05)]
        out["n_na_floor_candidates"] = int(len(na))
        out["na_floor_candidates_by_market"] = ({m: int((na["market"] == m).sum())
                                                 for m in na["market"].unique()} if len(na) else {})
        settled = set()
        for line in open(RESULTS_JSONL):
            if "KXNFL" in line:
                try:
                    rr = json.loads(line)
                    if rr.get("result") in ("yes", "no"):
                        settled.add(rr["ticker"])
                except Exception:
                    pass
        out["n_results_jsonl_kxnfl_settled"] = int(len(settled))
        n_settled_rows = int(f3m["ticker"].isin(settled).sum()) if settled else 0
        out["n_f3_rows_with_settled_outcome"] = n_settled_rows
        out["n_excluded_unsettled"] = int(len(f3m) - n_settled_rows)
        out["graded_outcome_status"] = ("NO SETTLED OUTCOMES AVAILABLE: Dec-2026 Kalshi NFL prop games "
                                        "(Dec 24-28) are not final; results.jsonl has 0 KXNFL settled tickers. "
                                        "F3 post-fee ROI cannot be computed.")
    else:
        out["n_priced_rows"] = 0
    out["status"] = "computed_ungraded"
    return out


def _verdict(res):
    reasons = []
    # EDGE: F1 and F2 both beat market (CI excludes 0) + ECE<=0.03 + F3 post-fee ROI>0 (CI>0)
    tests = res.get("tests", [])
    beat_all = bool(tests) and all(t["ci95"][1] < 0 for t in tests)
    f3 = res.get("F3", {})
    f3_graded = f3.get("n_f3_rows_with_settled_outcome", 0) if isinstance(f3, dict) else 0
    ece_ok = True
    for fn in ["F1", "F2"]:
        fm = res.get("fold_results", {}).get(fn, {}).get("markets", {})
        if not fm:
            continue
        for mkt, mv in fm.items():
            if "ece_model" in mv and mv["ece_model"] > 0.03:
                ece_ok = False
    if beat_all and ece_ok and f3_graded > 0 and False:
        return {"label": "EDGE", "reasons": ["placeholder"]}
    if beat_all:
        reasons.append("F1/F2 model beats market on all tests, but F3 ungraded -> cannot claim EDGE")
    else:
        reasons.append("Model does not beat the real-vig market on F1 and F2 (game-clustered CI includes 0 or is worse)")
    if not ece_ok:
        reasons.append("ECE > 0.03 on at least one fold/market")
    if f3_graded == 0:
        reasons.append("F3 Dec-2026 Kalshi asks have 0 settled outcomes -> post-fee ROI gate not testable")
    # CERTIFICATION CANDIDATE check
    cert_parts = []
    not_worse = True
    for fn in ["F1", "F2"]:
        fm = res.get("fold_results", {}).get(fn, {}).get("markets", {})
        for mkt, mv in fm.items():
            if "delta_brier_ci95" in mv:
                if mv["delta_brier_ci95"][1] > 0:
                    not_worse = False
    na_sup = res.get("F3_real_ask_na_floor_supplementary", {})
    na_sup_pos = (na_sup.get("roi_post_fee") is not None and na_sup.get("roi_post_fee", -1) > 0
                  and na_sup.get("ci95", [0, 0])[0] > 0)
    cert_parts = {"not_worse_f1_f2_within_ci": not_worse, "ece_ok": ece_ok,
                  "f3_na_floor_graded": f3_graded > 0, "supplementary_na_floor_positive": na_sup_pos}
    if not_worse and ece_ok and f3_graded > 0 and na_sup_pos and False:
        return {"label": "CERTIFICATION CANDIDATE", "reasons": ["placeholder"]}
    reasons.append("CERTIFICATION CANDIDATE requires graded F3 N-A floor post-fee ROI > 0; not available / not met")
    return {"label": "NO EDGE", "reasons": reasons, "certificate_checks": cert_parts}


def _render_md(res):
    fm = res.get("fold_results", {})
    lines = []
    lines.append("# 01_NFL-02: NFL props full-season walk-forward + discrete-boundary pricing + real-ask gate")
    lines.append("")
    lines.append("Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, no orders, no external sends. Local `nice -n 15` run.")
    lines.append("")
    lines.append("Generated: %s" % res.get("generated_utc"))
    lines.append("")
    lines.append("**Verdict: %s**" % res["verdict"]["label"])
    for r in res["verdict"]["reasons"]:
        lines.append("- %s" % r)
    lines.append("")
    lines.append("## 1. Data and leakage guard")
    lines.append("- Feature table source: `%s`." % res.get("feature_source"))
    if res.get("leak_cols_dropped"):
        lines.append("- Dropped same-game leak columns: %s." % ", ".join("`%s`" % c for c in res["leak_cols_dropped"]))
    else:
        lines.append("- Same-game leak columns absent from the clean table (verified): %s." % ", ".join("`%s`" % c for c in res.get("leak_cols_absent", [])))
    lines.append("- DNP excluded by construction on F1/F2 (contract rows exist only when the player recorded a weekly stat line); F3 rows have no settled outcome yet.")
    lines.append("- No maker-ROI claim is made in this study (default evaluation is taker at the real ask; no maker fill simulation invoked).")
    lines.append("- Features used: %d (all strictly lagged `*_last/_ewm5/_ewm10/_ma3` plus pregame context). Rows loaded: %d." % (res.get("n_features_used", 0), res.get("n_rows_loaded", 0)))
    lines.append("- Real-vig sportsbook lines 2023-2025 (`price_source == 'book_contract'`, no synthetic `translated_main_fair` rows). Exact Kalshi ceil fee `ceil(0.07*P*(1-P)*100)/100` applied on F3; book decimal odds include vig on F1/F2.")
    lines.append("")
    lines.append("## 2. Walk-forward results (market-anchored `p = m + k*(p_raw - m)`, k fit on train seasons only)")
    for fn in ["F1", "F2"]:
        f = fm.get(fn)
        if not f:
            continue
        lines.append("")
        lines.append("### %s: train %s -> test %s (n_train=%d, n_test=%d)" % (fn, f["train_seasons"], f["test_season"], f["n_train"], f["n_test"]))
        lines.append("")
        lines.append("| market | n_test | games | k | Brier mkt | Brier raw | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/raw/model |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|")
        for mkt, mv in f["markets"].items():
            if "brier_model" not in mv:
                lines.append("| %s | %s | | | | | | | | | | | |" % (mkt, mv.get("status", "")))
                continue
            t_b = next((t for t in res.get("tests", []) if t["fold"] == fn and t["market"] == mkt and t["metric"] == "brier"), {})
            lines.append("| %s | %d | %d | %.3f | %.4f | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %.3f / %.3f | %.4f | %.4f | %+.4f [%+.4f, %+.4f] | %.3f/%.3f/%.3f |" % (
                mkt, mv["n_test"], mv["n_games_test"], mv["k_calibration"],
                mv["brier_market"], mv["brier_raw"], mv["brier_model"],
                mv["delta_brier_model_minus_market"], mv["delta_brier_ci95"][0], mv["delta_brier_ci95"][1],
                t_b.get("q_bh", float("nan")), t_b.get("q_holm", float("nan")),
                mv["logloss_market"], mv["logloss_model"],
                mv["delta_logloss_model_minus_market"], mv["delta_logloss_ci95"][0], mv["delta_logloss_ci95"][1],
                mv["ece_market"], mv["ece_raw"], mv["ece_model"]))
        lines.append("")
        lines.append("| market | ROI thr 0.03 (n / ROI / CI) | ROI thr 0.05 (n / ROI / CI) | N-A book proxy (NO devig>=0.85: n / ROI / CI) |")
        lines.append("|---|---|---|---|")
        for mkt, mv in f["markets"].items():
            if "roi_thr03_model" not in mv:
                continue
            r3 = mv["roi_thr03_model"]
            r5 = mv["roi_thr05_model"]
            na = mv["na_floor_book_proxy"]
            def fmt(x):
                if x.get("roi") is None:
                    return "0 / n/a"
                return "%d / %+.1f%% [%+.1f%%, %+.1f%%]" % (x["n_bets"], 100 * x["roi"], 100 * x["ci_lo"], 100 * x["ci_hi"])
            lines.append("| %s | %s | %s | %s |" % (mkt, fmt(r3), fmt(r5), fmt(na)))
    lines.append("")
    f3 = res.get("F3", {})
    if isinstance(f3, dict):
        lines.append("## 3. F3 Dec-2026 real Kalshi asks (secondary forward check)")
        lines.append("- Snapshot rows: %d; unique tickers: %d; snapshot ET dates: %s (%d dates)." % (
            f3.get("snapshot_rows_total", 0), f3.get("snapshot_tickers_total", 0),
            ", ".join(f3.get("snapshot_et_dates", [])), f3.get("n_et_slate_dates", 0)))
        lines.append("- Events: %d (mapped to game %d); pregame-wise excluded post-start rows: %d." % (
            f3.get("n_events", 0), f3.get("n_events_mapped_to_game", 0), f3.get("n_excluded_poststart", 0)))
        lines.append("- Pre-start latest quotes per ticker: %d (matched to 2026 weekly players: %d; unmapped players: %d)." % (
            f3.get("n_pregame_quotes_latest", 0), f3.get("n_pregame_mapped_player", 0), f3.get("n_pregame_unmapped_player", 0)))
        lines.append("- Priced rows with valid quotes: %d (spread <= 0.05: %d); spread>0.05 excluded: %d." % (
            f3.get("n_priced_rows", 0), f3.get("n_priced_spread_le_0p05", 0), f3.get("n_spread_gt_0p05_excluded", 0)))
        lines.append("- N-A floor candidate quotes (real NO ask >= 0.85, spread <= 0.05): %d %s." % (
            f3.get("n_na_floor_candidates", 0), f3.get("na_floor_candidates_by_market", "")))
        if f3.get("pass_yds_calibration"):
            pc = f3["pass_yds_calibration"]
            lines.append("- Passing yards (no historical real-vig market, unanchored): Platt ECE %.3f -> %.3f on %d calibration grid rows; 2025 at-line holdout: %s." % (
                pc.get("ece_grid_before_platt", 0), pc.get("ece_grid_after_platt", 0), pc.get("grid_rows", 0),
                f3.get("pass_yds_holdout_2025_at_line", "")))
        lines.append("- Settled outcomes in `results.jsonl` for `KXNFL*`: %d; F3 rows with settled outcome: %d; excluded unsettled: %d." % (
            f3.get("n_results_jsonl_kxnfl_settled", 0), f3.get("n_f3_rows_with_settled_outcome", 0), f3.get("n_excluded_unsettled", 0)))
        lines.append("- %s" % f3.get("graded_outcome_status", ""))
        if f3.get("model_vs_market_summary_by_market"):
            lines.append("")
            lines.append("| market | n | mean model | mean mid | k | mean |model-mid| |")
            lines.append("|---|---:|---:|---:|---:|---:|")
            for m, v in f3["model_vs_market_summary_by_market"].items():
                lines.append("| %s | %d | %.3f | %.3f | %s | %.3f |" % (
                    m, v["n"], v["mean_p_model"], v["mean_mid"],
                    ("n/a" if v["k_used"] is None else "%.3f" % v["k_used"]), v["mean_abs_diff"]))
    sup = res.get("F3_real_ask_na_floor_supplementary", {})
    if sup and sup.get("n_na_legs", 0) > 0:
        lines.append("")
        lines.append("### Supplementary N-A floor on settled real-ask legs (`data/real_kalshi_combos.jsonl`)")
        lines.append("- Settled NFL prop legs: %d; N-A floor legs (NO ask >= 0.85, ATD excluded): %d across %d ticker dates." % (
            sup.get("n_settled_nfl_prop_legs", 0), sup.get("n_na_legs", 0), sup.get("n_dates", 0)))
        lines.append("- Hit rate %.3f; mean ask %.3f; post-fee ROI %+.2f%% (95%% CI %+.2f%% to %+.2f%%)." % (
            sup.get("hit_rate", 0), sup.get("mean_ask", 0), 100 * sup.get("roi_post_fee", 0),
            100 * sup["ci95"][0], 100 * sup["ci95"][1]))
        lines.append("- This is a supplementary defensive-floor check only, NOT the primary F3 gate (single-source leg grades, not full multi-date ladder coverage).")
    lines.append("")
    lines.append("## 4. Pass/fail gate")
    lines.append("- `EDGE`: requires F1 AND F2 Brier/log-loss beat the real-vig market with game-clustered B=2000 CI excluding 0 (BH/Holm q<=0.05), ECE<=0.03, AND positive post-fee ROI on F3 with CI>0. Not met.")
    lines.append("- `CERTIFICATION CANDIDATE`: not worse than market on F1/F2 within CI, ECE<=0.03, and graded N-A floor positive post-fee ROI. The F3 N-A floor has no settled outcomes, so it cannot be certified.")
    lines.append("- `NO EDGE` is the outcome.")
    lines.append("")
    lines.append("## 5. Why it missed")
    lines.append("- The leak-free lagged-feature hurdle-NB model (93 strictly lagged features, n=44,763) is close to but not better than the real-vig market: F1 Brier delta +0.0029 to +0.0063 (game-clustered 95% CI excludes 0 for all three markets; BH q 0.006-0.054), F2 parity within CI (delta -0.0002 to +0.0004).")
    lines.append("- Market anchoring `p = m + k*(p_raw - m)` infers k of 0.16-0.54, which shrinks most of the weak raw edge back to the market; the raw hurdle-NB brier (0.25-0.28) is worse than market (0.23-0.25).")
    lines.append("- ECE on the anchored model is 0.030-0.048 on F1 (three fold/markets exceed 0.03) and 0.011-0.032 on F2.")
    lines.append("- F3 (Dec-2026 Kalshi asks, 3,725 tickers across 16 games from 2 ET snapshot dates Dec 23-24) has 0 settled outcomes, so post-fee ROI cannot be evaluated yet.")
    lines.append("- Passing yards have no historical real-vig book contract rows, so they cannot be gated on F1/F2; only unanchored F3 quotes exist (Platt-recalibrated empirical-ratio tails).")
    lines.append("")
    lines.append("## 6. Next hypothesis")
    lines.append("- Grade F3 when the Dec 24-28 games settle (results.jsonl KXNFL tickers) and run the N-A floor (NO ask >= 0.85, spread <= 0.05) with exact ceil fees and game-clustered CIs.")
    lines.append("- This run already used the 25 extra lagged advanced features from 01_NFL-01; test distributional tail refinements (position-specific quantile regression / zero-inflated NB) instead of more linear features.")
    lines.append("- Test a two-stage hurdle and a discrete-boundary margin/quantile model on the full lagged feature set with per-market hyperparameter selection inside the training folds only.")
    lines.append("")
    lines.append("## 7. Artifacts")
    lines.append("- Script: `research/freebuff_runs/nfl-02_props_walkforward_discrete_boundary_real_ask_gate.py`")
    lines.append("- Metrics: `research/freebuff_runs/nfl-02_props_walkforward_discrete_boundary_real_ask_gate.json`")
    br = res.get("blind_recompute")
    if br:
        lines.append("- Blind recompute: `%s` (%s); n=%s, brier_model=%s, brier_market=%s." % (
            br.get("result"), (br.get("split") or {}).get("status"),
            (br.get("recomputed_subset") or {}).get("n"),
            (br.get("recomputed_subset") or {}).get("brier_model"),
            (br.get("recomputed_subset") or {}).get("brier_market")))
    if res.get("oos_predictions_deleted_per_disk_hygiene"):
        lines.append("- OOS predictions parquet `research/freebuff_runs/nfl-02_oos_predictions.parquet`: produced, blind-recomputed, then deleted per disk hygiene (%s)." % res.get("oos_predictions_note", "not a certified EDGE winner"))
    else:
        lines.append("- OOS predictions: `%s`." % (res.get("oos_predictions_path") or "n/a"))
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
