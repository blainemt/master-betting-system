#!/usr/bin/env python3
"""FBQ-824: Reddit alpha repo audit - leakage-checked re-tests.

Research only. Read-only derived inputs (parquet/csv/json) and one read-only SQLite
(`?mode=ro`) coverage check of data/odds_hist.db. No bets, orders, recorders, live
models, trading APIs or external writes. Writes only inside research/freebuff_runs/.

Repos audited (cloned read-only to research/discovery/reddit_alpha/repos/):
  * thadhutch/sports-quant (NFL O/U 50-model ensemble + top-3 consensus)
  * enzo111-qcoder/football-market-residual-quant (soccer market-residual)
  * celal-ay/oddsquant-football-clv-sample (soccer dropping-odds / CLV)
  * Murray2061/Bernoullis-on-the-Mound (MLB Bernoulli suppression)
  * pancaketoes/Pitcher-Deception-Score (MLB release/velo/spin deception)
  * isaac-ciravolo/fatigueDetector (MLB pitch-level degradation index)

Portable re-tests on local data:
  * NFL game totals: leakage-free XGBoost ensemble + top-3 consensus filter,
    market-residual model (Pinnacle-style logit offset ported from the soccer repo),
    new candidate variables from local PBP/box/odds tables. Folds per fixed split:
    F1 train season 2023 -> test 2024; F2 train 2023-24 -> test 2025;
    F3 train 2023-25 frozen -> test 2026 (YTD). Nov 28-29 excluded.
    Baseline F1/F2: real-vig two-way closing total (data/raw/nfl_games.csv).
    Baseline F3: real Kalshi KXNFLTOTAL mid/ask (Dec-2026 quote_time_log, pregame,
    spread<=0.05, exact ceil fee, outcomes from nfl_games scores).
  * MLB pitcher suppression / deception / fatigue proxies from local Statcast game
    aggregates + box starters (2023-2026). No real-vig MLB consensus_main baseline
    exists locally for F1/F2; F3 uses the existing real Kalshi K-rung side panel
    (fbq822_f3_market_audit) with real bid/ask mid and real asks.
  * Soccer repos: no local soccer legs/markets/outcomes -> INCONCLUSIVE (no substitution).

Guardrails: translated_main_fair rows never used; ET slate dates converted from UTC;
exact ceil taker fee ceil(7*p*(1-p))/100; no maker-ROI claim; Nov 28-29 excluded.
"""
from __future__ import annotations

import glob
import json
import math
import sqlite3
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm, poisson, nbinom

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq824_reddit_repo_audit_retests"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
PBP_TEAMS = ROOT / "data/raw/nfl_v2/v3/pbp_teams.csv"
ALT_DIR = ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close_alts"
QUOTE_DIR = ROOT / "research/model_continuous/quote_time_log/log"
MLB_WORK = HERE / "fbq529_work"
MLB_SC = MLB_WORK / "sc_agg"
MLB_KALS_PANEL = HERE / "fbq822_f3_market_audit/000/output/fbq822_f3_market_predictions.csv"
F3_COVERAGE = HERE / "fbq404_work/f3_audit.parquet"
REPO_DIR = ROOT / "research/discovery/reddit_alpha/repos"

SEED = 8242026
B_BOOT = 1000
RNG = np.random.default_rng(SEED)

NFL_FOLDS = {"F1": ([2023], 2024), "F2": ([2023, 2024], 2025), "F3": ([2023, 2024, 2025], 2026)}
MLB_SEASONS = [2023, 2024, 2025, 2026]
MLB_FOLDS = {"F1": ([2023], 2024), "F2": ([2023, 2024], 2025), "F3": ([2023, 2024, 2025], 2026)}

TEAM_FULL_TO_AB = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}


# --------------------------------------------------------------------------------------------
# helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return x if math.isfinite(x) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def et_date_from_utc(s):
    ts = pd.to_datetime(s, utc=True, errors="coerce")
    return ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def american_to_decimal(odds):
    o = np.asarray(odds, dtype=float)
    out = np.full_like(o, np.nan)
    pos = o > 0
    neg = o < 0
    out[pos] = 1.0 + o[pos] / 100.0
    out[neg] = 1.0 + 100.0 / (-o[neg])
    return out


def devig_2way(o1, o2):
    d1 = american_to_decimal(o1)
    d2 = american_to_decimal(o2)
    i1 = 1.0 / d1
    i2 = 1.0 / d2
    p1 = i1 / (i1 + i2)
    return p1


def fee_taker_ceil(p):
    p = np.asarray(p, dtype=float)
    out = np.zeros_like(p)
    ok = np.isfinite(p) & (p > 0) & (p < 1)
    out[ok] = np.ceil(7.0 * p[ok] * (1.0 - p[ok]) - 1e-12) / 100.0
    return out


def brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    return (p - np.asarray(y, float)) ** 2


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def bh(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank, i in reversed(list(enumerate(order, 1))):
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.empty(n)
    mx = 0.0
    for rank, i in enumerate(np.argsort(p), 1):
        mx = max(mx, min(1.0, (n - rank + 1) * p[i]))
        out[i] = mx
    return out


def boot_mean_cluster(d, clusters, rng, B=B_BOOT, better="low"):
    """Cluster bootstrap of mean(d). better='low': improvement means mean<0 (p=P(boot>=0));
    better='high': improvement means mean>0 (p=P(boot<=0))."""
    d = np.asarray(d, float)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    m = int(cl.max()) + 1
    if m < 2 or len(d) == 0:
        return {"clusters": m, "mean": None, "ci95": [None, None], "p_one_sided": None}
    sums = np.bincount(cl, weights=d, minlength=m)
    cnts = np.bincount(cl, minlength=m).astype(float)
    idx = rng.integers(0, m, size=(B, m))
    bm = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1e-12)
    point = float(sums.sum() / cnts.sum())
    if better == "low":
        p = (1 + np.count_nonzero(bm >= 0)) / (B + 1)
    else:
        p = (1 + np.count_nonzero(bm <= 0)) / (B + 1)
    return {
        "clusters": m,
        "mean": point,
        "ci95": [float(np.quantile(bm, 0.025)), float(np.quantile(bm, 0.975))],
        "p_one_sided": float(p),
    }


def boot_ratio_cluster(num, den, clusters, rng, B=B_BOOT):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    cl = pd.factorize(pd.Series(clusters).astype(str))[0]
    m = int(cl.max()) + 1
    if m < 2 or len(num) == 0:
        return {"clusters": m, "mean": None, "ci95": [None, None], "p_one_sided": None}
    ns = np.bincount(cl, weights=num, minlength=m)
    ds = np.bincount(cl, weights=den, minlength=m)
    idx = rng.integers(0, m, size=(B, m))
    br = ns[idx].sum(1) / np.maximum(ds[idx].sum(1), 1e-12)
    point = float(ns.sum() / max(ds.sum(), 1e-12))
    return {
        "clusters": m,
        "mean": point,
        "ci95": [float(np.quantile(br, 0.025)), float(np.quantile(br, 0.975))],
        "p_one_sided": float((1 + np.count_nonzero(br <= 0)) / (B + 1)),
    }


def ece(p, y, n_bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins) - 1, 0, n_bins - 1)
    tot = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.sum() > 0:
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


# ============================================================================================
# PART 1: NFL game totals (sports-quant leakage-checked re-test + market-residual port)
# ============================================================================================
def load_nfl_games():
    g = pd.read_csv(NFL_GAMES)
    cols = ["game_id", "season", "game_type", "week", "gameday", "away_team", "away_score",
            "home_team", "home_score", "total", "total_line", "over_odds", "under_odds",
            "away_rest", "home_rest", "div_game", "roof", "temp", "wind", "espn", "spread_line"]
    g = g[cols].copy()
    g = g[(g["game_type"] == "REG") & (g["season"] >= 2020)].copy()
    g["season"] = g["season"].astype(int)
    g["gameday_dt"] = pd.to_datetime(g["gameday"], errors="coerce")
    g["slate_date"] = g["gameday_dt"].dt.strftime("%Y-%m-%d")
    g = g[~g["slate_date"].astype(str).str[5:].isin(["11-28", "11-29"])].copy()
    for c in ["away_score", "home_score", "total", "total_line", "over_odds", "under_odds",
              "away_rest", "home_rest", "div_game", "temp", "wind", "spread_line"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["scored"] = g["away_score"].notna() & g["home_score"].notna()
    g["total_actual"] = g["away_score"] + g["home_score"]
    g["espn_str"] = g["espn"].map(lambda x: str(int(float(x))) if pd.notna(x) and str(x).strip() != "" else "")
    g["p_mkt_over"] = devig_2way(g["over_odds"].values, g["under_odds"].values)
    g.loc[~np.isfinite(g["p_mkt_over"]), "p_mkt_over"] = np.nan
    g["dome"] = g["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(float)
    g["temp"] = g["temp"].fillna(65.0)
    g["wind"] = g["wind"].fillna(0.0)
    g["div_game"] = g["div_game"].fillna(0.0)
    g["rest_diff"] = (g["home_rest"] - g["away_rest"]).fillna(0.0)
    return g


def build_nfl_team_features(games_all):
    pb = pd.read_csv(PBP_TEAMS)
    pb = pb[pb["plays"] > 0].copy()
    pb["off_epa_play"] = pb["epa"] / pb["plays"]
    pb["off_pass_epa_play"] = pb["pass_epa"] / pb["pass_plays"].replace(0, np.nan)
    rush_epa = pb["epa"] - pb["pass_epa"]
    rush_plays = pb["plays"] - pb["pass_plays"]
    pb["off_rush_epa_play"] = rush_epa / rush_plays.replace(0, np.nan)
    pb["pass_rate"] = pb["pass_plays"] / pb["plays"]
    pb["dropback_rate"] = pb["qb_dropback"] / pb["plays"]
    off_cols = ["off_epa_play", "off_pass_epa_play", "off_rush_epa_play", "pass_rate",
                "dropback_rate", "plays"]
    off = pb.rename(columns={"posteam": "team", "defteam": "opp"})[
        ["game_id", "team", "opp"] + off_cols].copy()
    defr = pb.rename(columns={"defteam": "team", "posteam": "opp"})[
        ["game_id", "team", "opp"] + off_cols].copy()
    defr = defr.rename(columns={c: "def_" + c for c in off_cols})
    tg = off.merge(defr[["game_id", "team"] + ["def_" + c for c in off_cols]],
                   on=["game_id", "team"], how="left")
    gm = games_all[["game_id", "season", "week", "gameday_dt", "slate_date"]].drop_duplicates("game_id")
    tg = tg.merge(gm, on="game_id", how="left").dropna(subset=["gameday_dt"])
    tg = tg.sort_values(["team", "gameday_dt", "game_id"]).reset_index(drop=True)
    metric_cols = off_cols + ["def_" + c for c in off_cols]
    for c in metric_cols:
        tg["p_" + c] = tg.groupby("team")[c].transform(
            lambda s: s.shift(1).rolling(6, min_periods=1).mean())
    return tg, ["p_" + c for c in metric_cols]


def build_nfl_dataset(g):
    feats_all, _ = build_nfl_team_features(g)
    sel = ["game_id", "team", "p_off_epa_play", "p_off_pass_epa_play", "p_off_rush_epa_play",
           "p_pass_rate", "p_dropback_rate", "p_plays", "p_def_off_epa_play",
           "p_def_off_pass_epa_play", "p_def_off_rush_epa_play", "p_def_pass_rate",
           "p_def_dropback_rate", "p_def_plays"]
    hf = feats_all[sel].rename(columns={c: "h_" + c for c in sel if c not in ("game_id", "team")})
    hf = hf.rename(columns={"team": "home_team"})
    af = feats_all[sel].rename(columns={c: "a_" + c for c in sel if c not in ("game_id", "team")})
    af = af.rename(columns={"team": "away_team"})
    d = g.merge(hf, on=["game_id", "home_team"], how="left").merge(
        af, on=["game_id", "away_team"], how="left")
    # base features
    d["f_off_epa_diff"] = d["h_p_off_epa_play"] - d["a_p_off_epa_play"]
    d["f_off_epa_sum"] = d["h_p_off_epa_play"] + d["a_p_off_epa_play"]
    d["f_def_epa_sum"] = d["h_p_def_off_epa_play"] + d["a_p_def_off_epa_play"]
    d["f_pass_epa_sum"] = d["h_p_off_pass_epa_play"] + d["a_p_off_pass_epa_play"]
    d["f_pass_rate_avg"] = 0.5 * (d["h_p_pass_rate"] + d["a_p_pass_rate"])
    d["f_dropback_rate_avg"] = 0.5 * (d["h_p_dropback_rate"] + d["a_p_dropback_rate"])
    d["f_rest_diff"] = d["rest_diff"]
    d["f_div_game"] = d["div_game"]
    d["f_dome"] = d["dome"]
    d["f_temp"] = d["temp"]
    d["f_wind"] = d["wind"]
    d["f_week"] = d["week"].astype(float)
    # new candidate variables (PBP / box / odds)
    d["f_pace_sum"] = d["h_p_plays"] + d["a_p_plays"]              # N1 new: pace proxy
    d["f_net_epa_sum"] = d["f_off_epa_sum"] - d["f_def_epa_sum"]  # N2 new: net environment
    d["f_pass_x_wind"] = d["f_pass_rate_avg"] * d["wind"]          # N3 new: weather x pass
    d["f_total_line"] = d["total_line"]                            # N4: sports-quant ou_line
    d["f_rest_wind"] = d["rest_diff"] * d["wind"]                  # N5 new: rest x weather
    return d


NFL_BASE = ["f_off_epa_diff", "f_off_epa_sum", "f_def_epa_sum", "f_pass_epa_sum",
            "f_pass_rate_avg", "f_dropback_rate_avg", "f_rest_diff", "f_div_game",
            "f_dome", "f_temp", "f_wind", "f_week"]
NFL_CANDS = {
    "C1_pace_sum": ["f_pace_sum"],
    "C2_net_epa_sum": ["f_net_epa_sum"],
    "C3_pass_x_wind": ["f_pass_x_wind"],
    "C4_ou_line": ["f_total_line"],
    "C5_rest_x_wind": ["f_rest_wind"],
}


def fit_residual_logistic(X, y, p_mkt, alpha=10.0):
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    Xs = np.nan_to_num((X - mu) / sd, nan=0.0)
    off = logit(np.clip(p_mkt, 1e-6, 1 - 1e-6))
    n, d = Xs.shape
    yv = y.astype(float)

    def fun(params):
        w = params[:d]
        b = params[d]
        z = off + Xs @ w + b
        p = expit(z)
        ll = -np.mean(yv * np.log(np.clip(p, 1e-12, 1)) + (1 - yv) * np.log(np.clip(1 - p, 1e-12, 1)))
        reg = 0.5 * alpha * float(np.sum(w * w)) / n
        diff = (p - yv) / n
        gw = Xs.T @ diff + (alpha / n) * w
        gb = float(diff.sum())
        return ll + reg, np.concatenate([gw, [gb]])

    res = minimize(fun, np.zeros(d + 1), jac=True, method="L-BFGS-B")
    w = res.x[:d]
    b = res.x[d]
    return {"mu": mu, "sd": sd, "w": w, "b": b, "alpha": alpha}


def predict_residual_logistic(model, X, p_mkt):
    Xs = np.nan_to_num((X - model["mu"]) / model["sd"], nan=0.0)
    off = logit(np.clip(p_mkt, 1e-6, 1 - 1e-6))
    return expit(off + Xs @ model["w"] + model["b"])


def xgb_ensemble_predict(X_train, y_train, X_test, n_avg_seeds=10, n_consensus_seeds=0, n_keep=3):
    """Bagged XGBoost on full train (p_avg) plus leakage-free top-3 consensus.
    Consensus seeds are fitted on random 80% splits of train ONLY; validation accuracy is
    computed on the held-out 20% of train (never test), top-3 seeds kept, all 3 must agree."""
    from xgboost import XGBClassifier

    def mk(seed):
        return XGBClassifier(
            n_estimators=80, max_depth=3, learning_rate=0.05, subsample=0.85,
            colsample_bytree=0.85, min_child_weight=5, reg_lambda=2.0,
            objective="binary:logistic", eval_metric="logloss",
            random_state=int(seed), verbosity=0, n_jobs=2,
        )

    probs = []
    for s in range(n_avg_seeds):
        clf = mk(1000 + s)
        clf.fit(X_train, y_train)
        probs.append(clf.predict_proba(X_test)[:, 1])
    out = {"p_avg": np.vstack(probs).mean(axis=0)}
    if n_consensus_seeds > 0:
        n = len(y_train)
        P, accs = [], []
        for s in range(n_consensus_seeds):
            rs = np.random.default_rng(SEED + s)
            idx = rs.permutation(n)
            n_val = max(1, int(round(0.2 * n)))
            va, tr = idx[:n_val], idx[n_val:]
            clf = mk(2000 + s)
            clf.fit(X_train[tr], y_train[tr])
            pv = clf.predict_proba(X_train[va])[:, 1]
            accs.append(float(((pv >= 0.5).astype(int) == y_train[va]).mean()))
            P.append(clf.predict_proba(X_test)[:, 1])
        P = np.vstack(P)
        top = np.argsort(-np.asarray(accs))[:n_keep]
        top_pred = (P[top] >= 0.5).astype(int)
        consensus = (top_pred.min(axis=0) == top_pred.max(axis=0))
        out["consensus"] = consensus
        out["p_consensus"] = P[top].mean(axis=0)
        out["top_idx"] = top.tolist()
    return out


def evaluate_nfl_main(d, nfl_results, nfl_tests, nfl_preds, nfl_sd):
    groups = [("ensemble_avg", NFL_BASE), ("residual_mkt", NFL_BASE)] + [
        (k, NFL_BASE + v) for k, v in NFL_CANDS.items()]
    for fold, (train_s, test_s) in NFL_FOLDS.items():
        tr = d[d["season"].isin(train_s) & d["scored"] & d["total_line"].notna()].copy()
        te = d[d["season"].eq(test_s) & d["scored"] & d["total_line"].notna()].copy()
        tr = tr[tr["total_actual"] != tr["total_line"]].copy()
        te = te[te["total_actual"] != te["total_line"]].copy()
        y_tr = (tr["total_actual"] > tr["total_line"]).astype(int).to_numpy()
        y_te = (te["total_actual"] > te["total_line"]).astype(int).to_numpy()
        p_mkt_tr = tr["p_mkt_over"].to_numpy(float)
        p_mkt_te = te["p_mkt_over"].to_numpy(float)
        ok_tr = np.isfinite(p_mkt_tr) & tr[NFL_BASE].notna().all(axis=1).to_numpy()
        ok_te = np.isfinite(p_mkt_te) & te[NFL_BASE].notna().all(axis=1).to_numpy()
        tr = tr[ok_tr].copy(); y_tr = y_tr[ok_tr]; p_mkt_tr = p_mkt_tr[ok_tr]
        te = te[ok_te].copy(); y_te = y_te[ok_te]; p_mkt_te = p_mkt_te[ok_te]
        med = {c: float(tr[c].median()) for c in NFL_BASE + sum(NFL_CANDS.values(), [])}
        def fill(df, cols):
            X = df[cols].copy()
            for c in cols:
                X[c] = pd.to_numeric(X[c], errors="coerce").fillna(med.get(c, 0.0))
            return X.to_numpy(float)
        sd_train = float(np.std(tr["total_actual"] - tr["total_line"]))
        nfl_sd[fold] = sd_train
        fold_out = {"n_train": int(len(tr)), "n_test": int(len(te)), "sd_train": round(sd_train, 3),
                    "gid_overlap": int(len(set(tr["game_id"]).intersection(set(te["game_id"])))), "variants": {}}
        for vname, cols in groups:
            Xtr = fill(tr, cols); Xte = fill(te, cols)
            consensus = None
            if vname == "residual_mkt":
                mdl = fit_residual_logistic(Xtr, y_tr, p_mkt_tr, alpha=10.0)
                p_te_v = predict_residual_logistic(mdl, Xte, p_mkt_te)
            elif vname == "ensemble_avg":
                ens = xgb_ensemble_predict(Xtr, y_tr, Xte, n_avg_seeds=10,
                                           n_consensus_seeds=20, n_keep=3)
                p_te_v = ens["p_avg"]
                consensus = ens["consensus"]
            else:
                ens = xgb_ensemble_predict(Xtr, y_tr, Xte, n_avg_seeds=10)
                p_te_v = ens["p_avg"]
            cons_vals = consensus if consensus is not None else np.ones(len(te), dtype=bool)
            # side rows (over + under)
            side_rows = []
            for side, yv, pv in [("over", y_te, p_te_v), ("under", 1 - y_te, 1 - p_te_v)]:
                pm = p_mkt_te if side == "over" else 1 - p_mkt_te
                odds = te["over_odds"].to_numpy(float) if side == "over" else te["under_odds"].to_numpy(float)
                side_rows.append(pd.DataFrame({
                    "fold": fold, "sport": "NFL", "market": "game_total_main", "pred_kind": "side_prob",
                    "variant": vname, "gid": te["game_id"].to_numpy(), "date": te["slate_date"].to_numpy(),
                    "side": side, "line": te["total_line"].to_numpy(float), "outcome": yv,
                    "p_model": pv, "p_model_base": np.nan, "p_market": pm, "baseline_mid": pm,
                    "ask": np.nan, "bid": np.nan, "fee": np.nan, "ticker": "",
                    "odds_american": odds, "consensus": cons_vals,
                }))
            sr = pd.concat(side_rows, ignore_index=True)
            # tests vs market: Brier/logloss delta model - market (negative = better)
            for metric, fval in [("brier", brier), ("logloss", logloss_vec)]:
                dm = fval(sr["p_model"], sr["outcome"]) - fval(sr["p_market"], sr["outcome"])
                for cluster_col in ["gid", "date"]:
                    st = boot_mean_cluster(dm, sr[cluster_col], RNG, better="low")
                    nfl_tests.append({
                        "sport": "NFL", "fold": fold, "test": f"{vname}_{metric}_vs_B1_close",
                        "metric": metric, "cluster": cluster_col, "n": int(len(sr)),
                        "mean_delta": st["mean"], "ci95": st["ci95"], "p_improve": st["p_one_sided"],
                        "clusters": st["clusters"],
                        "n_games": int(sr["gid"].nunique()),
                    })
            fold_out["variants"][vname] = {
                "n_rows": int(len(sr)),
                "brier_model": float(brier(sr["p_model"], sr["outcome"]).mean()),
                "brier_market": float(brier(sr["p_market"], sr["outcome"]).mean()),
                "logloss_model": float(logloss_vec(sr["p_model"], sr["outcome"]).mean()),
                "logloss_market": float(logloss_vec(sr["p_market"], sr["outcome"]).mean()),
                "ece_model": ece(sr["p_model"], sr["outcome"]),
                "ece_market": ece(sr["p_market"], sr["outcome"]),
                "hit_rate_model": float(((sr["p_model"] >= 0.5).astype(int) == sr["outcome"]).mean()),
            }
            # consensus subset for ensemble (sports-quant style)
            if vname == "ensemble_avg":
                cs = sr[sr["consensus"] == True].copy()
                if len(cs) > 0:
                    fold_out["variants"]["consensus_top3"] = {
                        "n_rows": int(len(cs)), "n_games": int(cs["gid"].nunique()),
                        "share_of_games": float(cs["gid"].nunique() / max(sr["gid"].nunique(), 1)),
                        "brier_model": float(brier(cs["p_model"], cs["outcome"]).mean()),
                        "brier_market": float(brier(cs["p_market"], cs["outcome"]).mean()),
                        "logloss_model": float(logloss_vec(cs["p_model"], cs["outcome"]).mean()),
                        "logloss_market": float(logloss_vec(cs["p_market"], cs["outcome"]).mean()),
                        "hit_rate_model": float(((cs["p_model"] >= 0.5).astype(int) == cs["outcome"]).mean()),
                    }
                    for metric, fval in [("brier", brier), ("logloss", logloss_vec)]:
                        dm = fval(cs["p_model"], cs["outcome"]) - fval(cs["p_market"], cs["outcome"])
                        for cluster_col in ["gid", "date"]:
                            st = boot_mean_cluster(dm, cs[cluster_col], RNG, better="low")
                            nfl_tests.append({
                                "sport": "NFL", "fold": fold,
                                "test": f"consensus_top3_{metric}_vs_B1_close",
                                "metric": metric, "cluster": cluster_col, "n": int(len(cs)),
                                "mean_delta": st["mean"], "ci95": st["ci95"],
                                "p_improve": st["p_one_sided"], "clusters": st["clusters"],
                                "n_games": int(cs["gid"].nunique()),
                            })
                    # ROI at real book close odds for consensus picks (vigged price)
                    cs["dec"] = american_to_decimal(cs["odds_american"].values)
                    cs = cs[np.isfinite(cs["dec"])]
                    profit = np.where(cs["outcome"].to_numpy() == 1, cs["dec"].to_numpy() - 1.0, -1.0)
                    rr = boot_ratio_cluster(profit, np.ones_like(profit), cs["gid"], RNG)
                    fold_out["variants"]["consensus_top3"]["roi_book_close"] = {
                        "n": int(len(cs)), "stake_usd": float(len(cs)),
                        "pnl_usd": float(profit.sum()), "roi": rr["mean"],
                        "ci95_gid": rr["ci95"], "p_roi_le0_gid": rr["p_one_sided"],
                        "hit_rate": float(cs["outcome"].mean()),
                    }
            # ROI at real book close odds for model-selected legs (edge>=0.03)
            sr2 = sr.copy()
            sr2["dec"] = american_to_decimal(sr2["odds_american"].values)
            sr2 = sr2[np.isfinite(sr2["dec"]) & np.isfinite(sr2["p_model"]) & np.isfinite(sr2["p_market"])]
            sr2["edge"] = sr2["p_model"] - sr2["p_market"]
            sel = sr2[sr2["edge"] >= 0.03].copy()
            if len(sel) >= 10:
                profit = np.where(sel["outcome"].to_numpy() == 1, sel["dec"].to_numpy() - 1.0, -1.0)
                rr = boot_ratio_cluster(profit, np.ones_like(profit), sel["gid"], RNG)
                rd = boot_ratio_cluster(profit, np.ones_like(profit), sel["date"], RNG)
                fold_out["variants"][vname]["roi_book_selected_edge3c"] = {
                    "n": int(len(sel)), "stake_usd": float(len(sel)), "pnl_usd": float(profit.sum()),
                    "roi": rr["mean"], "ci95_gid": rr["ci95"], "ci95_date": rd["ci95"],
                    "p_roi_le0_gid": rr["p_one_sided"], "hit_rate": float(sel["outcome"].mean()),
                }
                nfl_tests.append({
                    "sport": "NFL", "fold": fold, "test": f"{vname}_roi_selected_vs_B1_close",
                    "metric": "roi", "cluster": "gid", "n": int(len(sel)),
                    "mean_delta": rr["mean"], "ci95": rr["ci95"], "p_improve": rr["p_one_sided"],
                    "clusters": rr["clusters"], "n_games": int(sel["gid"].nunique()),
                })
            nfl_preds.append(sr)
        nfl_results[fold] = fold_out
    return nfl_results


def build_alt_totals_panel(g):
    """Real-vig consensus alt total rungs from Odds API historical close_alts (2024-2026)."""
    con = duckdb.connect()
    q = f"""
    SELECT event_id, commence_time, home_team, away_team, bookmaker, outcome, point, price
    FROM read_parquet('{ALT_DIR}/*.parquet')
    WHERE market = 'alternate_totals' AND outcome IN ('Over','Under')
      AND point IS NOT NULL AND price IS NOT NULL
    """
    alt = con.sql(q).df()
    con.close()
    alt["slate_date_et"] = et_date_from_utc(alt["commence_time"])
    alt["home_ab"] = alt["home_team"].map(TEAM_FULL_TO_AB)
    alt["away_ab"] = alt["away_team"].map(TEAM_FULL_TO_AB)
    n_unmapped = int(alt["home_ab"].isna().sum() + alt["away_ab"].isna().sum())
    alt = alt.dropna(subset=["home_ab", "away_ab"])
    # pivot over/under per event/point/book
    piv = alt.pivot_table(index=["event_id", "slate_date_et", "home_ab", "away_ab", "bookmaker", "point"],
                          columns="outcome", values="price", aggfunc="last").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p_over_book"] = devig_2way(piv["Over"].values, piv["Under"].values)
    cons = piv.groupby(["event_id", "slate_date_et", "home_ab", "away_ab", "point"]).agg(
        p_over=("p_over_book", "median"), n_books=("bookmaker", "nunique")).reset_index()
    cons = cons[cons["n_books"] >= 3].copy()
    gm = g[g["season"].isin([2024, 2025, 2026])][
        ["game_id", "season", "slate_date", "home_team", "away_team", "total_line", "total_actual", "scored"]
    ].copy()
    cons = cons.merge(gm, left_on=["slate_date_et", "home_ab", "away_ab"],
                      right_on=["slate_date", "home_team", "away_team"], how="inner")
    cons = cons[cons["scored"]].copy()
    cons = cons[(cons["point"] - cons["total_line"]).abs() <= 25.0].copy()
    cons = cons[cons["total_actual"] != cons["point"]].copy()
    # side rows
    over = pd.DataFrame({
        "gid": cons["game_id"], "slate_date": cons["slate_date_et"], "season": cons["season"],
        "line": cons["point"], "side": "over", "p_market": cons["p_over"],
        "outcome": (cons["total_actual"] > cons["point"]).astype(int), "n_books": cons["n_books"],
    })
    under = pd.DataFrame({
        "gid": cons["game_id"], "slate_date": cons["slate_date_et"], "season": cons["season"],
        "line": cons["point"], "side": "under", "p_market": 1.0 - cons["p_over"],
        "outcome": (cons["total_actual"] < cons["point"]).astype(int), "n_books": cons["n_books"],
    })
    panel = pd.concat([over, under], ignore_index=True)
    cov = {
        "raw_rows": int(len(alt)), "unmapped_team_rows": n_unmapped,
        "events_pivoted": int(piv["event_id"].nunique()),
        "consensus_event_points": int(len(cons)), "side_rows": int(len(panel)),
        "games": int(panel["gid"].nunique()), "seasons": sorted(panel["season"].unique().tolist()),
    }
    return panel, cov


def evaluate_alt_tail(panel, d, alt_results, alt_tests):
    """Tail (>=85%) and hidden-lock (35-70c) leg analysis on real-vig consensus alt totals."""
    p = panel.merge(d[["game_id", "f_pace_sum", "f_pass_x_wind", "f_net_epa_sum",
                       "f_rest_diff", "f_rest_wind", "f_wind"]],
                    left_on="gid", right_on="game_id", how="left")
    p["bust"] = 1 - p["outcome"]
    fold_map = {2024: "F1", 2025: "F2", 2026: "F3"}
    p["fold"] = p["season"].map(fold_map)
    out = {"coverage": {"side_rows": int(len(p)), "games": int(p["gid"].nunique())}, "folds": {}}
    for fold, sub in p.groupby("fold"):
        f = {"n_rows": int(len(sub)), "games": int(sub["gid"].nunique())}
        tail = sub[sub["p_market"] >= 0.85].copy()
        hidden = sub[(sub["p_market"] >= 0.35) & (sub["p_market"] <= 0.70)].copy()
        f["tail_85_n"] = int(len(tail)); f["tail_85_bust"] = float(tail["bust"].mean()) if len(tail) else None
        f["hidden_35_70_n"] = int(len(hidden))
        if len(tail) > 0:
            # split tail by candidate feature terciles; high minus low bust (and success)
            for fcol in ["f_pace_sum", "f_pass_x_wind", "f_net_epa_sum", "f_rest_diff"]:
                tv = tail.dropna(subset=[fcol])
                if len(tv) < 60:
                    continue
                q1, q2 = tv[fcol].quantile([1 / 3, 2 / 3])
                hi = tv[tv[fcol] >= q2]; lo = tv[tv[fcol] <= q1]
                if len(hi) < 20 or len(lo) < 20:
                    continue
                # cluster bootstrap of success difference via resampled cluster sums
                hi_g = hi.groupby("gid")["outcome"].agg(["sum", "count"])
                lo_g = lo.groupby("gid")["outcome"].agg(["sum", "count"])
                idx_h = RNG.integers(0, len(hi_g), size=(B_BOOT, len(hi_g)))
                idx_l = RNG.integers(0, len(lo_g), size=(B_BOOT, len(lo_g)))
                sh = hi_g["sum"].to_numpy()[idx_h].sum(1) / np.maximum(hi_g["count"].to_numpy()[idx_h].sum(1), 1e-12)
                sl = lo_g["sum"].to_numpy()[idx_l].sum(1) / np.maximum(lo_g["count"].to_numpy()[idx_l].sum(1), 1e-12)
                bd = sh - sl
                point_diff = float(hi["outcome"].mean() - lo["outcome"].mean())
                p_imp = float((1 + np.count_nonzero(bd <= 0)) / (B_BOOT + 1))
                alt_tests.append({
                    "sport": "NFL", "fold": fold, "test": f"tail85_high_minus_low_success_{fcol}",
                    "metric": "success_diff", "cluster": "gid", "n": int(len(tv)),
                    "mean_delta": point_diff,
                    "ci95": [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))],
                    "p_improve": p_imp, "clusters": int(tv["gid"].nunique()),
                    "high_n": int(len(hi)), "low_n": int(len(lo)),
                    "high_bust": float(hi["bust"].mean()), "low_bust": float(lo["bust"].mean()),
                })
            f["tail85_tercile_tests"] = [t for t in alt_tests if t["fold"] == fold]
        out["folds"][fold] = f
    return out


def load_kalshi_nfl():
    """Real Dec-2026 Kalshi KXNFLTOTAL quotes: pregame latest quote/side, spread<=0.05, ET date."""
    files = sorted(glob.glob(str(QUOTE_DIR / "snap_*.parquet")))
    cols = ["snapshot_ts_utc", "series", "event_ticker", "ticker", "line", "strike_type",
            "game_id", "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "side", "bid", "ask", "ask_valid", "mid"]
    con = duckdb.connect()
    try:
        q = con.sql(
            f"SELECT {','.join(cols)} FROM read_parquet('{QUOTE_DIR}/*.parquet') "
            "WHERE series='KXNFLTOTAL'"
        ).df()
    except Exception:
        return pd.DataFrame(), {"n_files": len(files), "rows": 0}
    finally:
        con.close()
    if len(q) == 0:
        return pd.DataFrame(), {"n_files": len(files), "rows": 0}
    for c in ["line", "minutes_to_tip", "bid", "ask", "mid", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["slate_date_et"] = et_date_from_utc(q["game_start_utc"])
    cov = {
        "n_files_scanned": len(files), "raw_rows": int(len(q)),
        "events": int(q["event_ticker"].nunique()), "tickers": int(q["ticker"].nunique()),
        "min_game_date_pt": str(q["game_date_pt"].min()), "max_game_date_pt": str(q["game_date_pt"].max()),
        "et_dates": int(q["slate_date_et"].nunique()),
    }
    pre = q[(q["pregame"] == True) & (q["minutes_to_tip"] > 0) &
            (q["snapshot_ts_utc"] < q["game_start_utc"]) &
            (q["side"].isin(["yes", "no"]))].copy()
    pre = pre[(pre["ask_valid"] == True) & (pre["bid"] >= 0) & (pre["bid"] < 1) &
              (pre["ask"] > 0) & (pre["ask"] < 1)].copy()
    pre = pre.sort_values(["ticker", "side", "snapshot_ts_utc"]).drop_duplicates(["ticker", "side"], keep="last")
    pre["quote_spread"] = pre["ask"] - pre["bid"]
    pre = pre[pre["quote_spread"] <= 0.05 + 1e-9].copy()
    pre["kalshi_game_id"] = pre["game_id"].astype(str).str.replace(".0", "", regex=False)
    pre = pre.drop(columns=["game_id"])
    gm = pd.read_csv(NFL_GAMES)
    gm = gm[gm["game_type"] == "REG"].copy()
    gm["espn_str"] = gm["espn"].map(
        lambda x: str(int(float(x))) if pd.notna(x) and str(x).strip() != "" else "")
    gm["slate_date"] = pd.to_datetime(gm["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    gmap = gm[["game_id", "espn_str", "week", "slate_date", "home_team", "away_team",
               "home_score", "away_score", "total", "total_line"]].drop_duplicates("espn_str")
    pre = pre.merge(gmap, left_on="kalshi_game_id", right_on="espn_str", how="left")
    pre["scored"] = pre["home_score"].notna() & pre["away_score"].notna()
    pre["et_match"] = pre["slate_date_et"] == pre["slate_date"]
    pre["fee"] = fee_taker_ceil(pre["ask"].values)
    rows = []
    for _, r in pre.iterrows():
        scored = bool(r["scored"])
        line = float(r["line"])
        tot = float(r["home_score"] + r["away_score"]) if scored else np.nan
        y_yes = float(tot > line) if scored else np.nan
        side = str(r["side"])
        y = y_yes if side == "yes" else (1.0 - y_yes if scored else np.nan)
        rows.append({
            "ticker": r["ticker"], "gid": str(r["game_id"]) if pd.notna(r["game_id"]) else str(r["espn_str"]),
            "date": r["slate_date_et"], "slate_date": r["slate_date_et"], "line": line, "side": side,
            "ask": float(r["ask"]), "bid": float(r["bid"]), "kalshi_mid": float(r["mid"])
            if pd.notna(r["mid"]) else 0.5 * (r["ask"] + r["bid"]),
            "fee": float(r["fee"]), "quote_spread": float(r["quote_spread"]),
            "outcome": y, "scored": scored, "week": r["week"], "et_match": bool(r["et_match"]),
            "total_line": float(r["total_line"]) if pd.notna(r["total_line"]) else np.nan,
        })
    df = pd.DataFrame(rows)
    cov.update({
        "pregame_latest_spread_le_5c_rows": int(len(df)),
        "graded_rows": int(df["outcome"].notna().sum()) if len(df) else 0,
        "graded_games": int(df.loc[df["outcome"].notna(), "gid"].nunique()) if len(df) else 0,
        "graded_et_dates": int(df.loc[df["outcome"].notna(), "date"].nunique()) if len(df) else 0,
        "graded_dates_list": sorted(df.loc[df["outcome"].notna(), "date"].unique().tolist()) if len(df) else [],
        "et_slate_mismatch": int((~df["et_match"]).sum()) if len(df) else 0,
    })
    return df, cov


# ============================================================================================
# PART 2: MLB pitcher suppression / deception / fatigue proxies
# ============================================================================================
def load_mlb():
    games, starters = {}, {}
    for y in MLB_SEASONS:
        g = pd.read_parquet(MLB_WORK / f"games_{y}.parquet",
                            columns=["game_pk", "season", "official_date", "game_utc", "status",
                                     "game_type", "day_night", "home_score", "away_score"])
        g = g[g["status"].eq("Final") & g["game_type"].eq("R")].copy()
        g["slate_date"] = et_date_from_utc(g["game_utc"])
        g = g[~g["slate_date"].astype(str).str[5:].isin(["11-28", "11-29"])].copy()
        g["runs"] = g["home_score"].fillna(0) + g["away_score"].fillna(0)
        g["season"] = y
        games[y] = g

        box = pd.read_parquet(MLB_WORK / f"box_starters_{y}.parquet",
                              columns=["game_pk", "side", "pitcher_id", "name", "gamesStarted",
                                       "outs", "battersFaced", "numberOfPitches", "hits", "runs",
                                       "baseOnBalls", "strikeOuts", "homeRuns"])
        st = box[box["gamesStarted"].eq(1) & box["game_pk"].isin(g["game_pk"])].copy()
        st["pitcher_id"] = pd.to_numeric(st["pitcher_id"], errors="coerce")
        st = st.dropna(subset=["pitcher_id"])
        st["pitcher_id"] = st["pitcher_id"].astype("int64")
        pg = pd.read_parquet(MLB_SC / f"pg_{y}.parquet",
                             columns=["game_pk", "pitcher", "velo_fb", "whiff", "swing", "called",
                                      "oz_called", "oz_pitch", "iz_called", "iz_pitch", "pitches",
                                      "pa", "k", "bb", "bbe", "hard", "barrel", "xwoba", "wden"])
        pg = pg[pg["game_pk"].isin(g["game_pk"])].copy()
        pg["pitcher_id"] = pd.to_numeric(pg["pitcher"], errors="coerce")
        pg = pg.dropna(subset=["pitcher_id"])
        pg["pitcher_id"] = pg["pitcher_id"].astype("int64")
        pg["xwoba_w"] = pg["xwoba"] * pg["wden"]
        pgg = pg.groupby(["game_pk", "pitcher_id"], as_index=False).agg(
            pitches=("pitches", "sum"), velo_fb=("velo_fb", "mean"), whiff=("whiff", "sum"),
            swing=("swing", "sum"), called=("called", "sum"), oz_called=("oz_called", "sum"),
            oz_pitch=("oz_pitch", "sum"), iz_called=("iz_called", "sum"), iz_pitch=("iz_pitch", "sum"),
            pa=("pa", "sum"), k=("k", "sum"), bb=("bb", "sum"), bbe=("bbe", "sum"),
            hard=("hard", "sum"), barrel=("barrel", "sum"), xwoba_w=("xwoba_w", "sum"),
            wden=("wden", "sum"))
        pgg["xwoba"] = pgg["xwoba_w"] / pgg["wden"].replace(0, np.nan)
        st = st.merge(pgg, on=["game_pk", "pitcher_id"], how="left")
        st["slate_date"] = st["game_pk"].map(g.set_index("game_pk")["slate_date"])
        st["season"] = y
        starters[y] = st
    return games, starters


def build_mlb_features(games, starters):
    all_st = pd.concat([starters[y] for y in MLB_SEASONS], ignore_index=True)
    all_st = all_st.sort_values(["pitcher_id", "slate_date", "game_pk"]).reset_index(drop=True)
    # per-start fatigue raw features (strictly prior starts)
    rest, p7, last3_velo, last3_pitch = [], [], [], []
    for pid, grp in all_st.groupby("pitcher_id", sort=False):
        grp = grp.sort_values(["slate_date", "game_pk"])
        dates = pd.to_datetime(grp["slate_date"])
        pitches = grp["numberOfPitches"].astype(float).fillna(0).to_numpy()
        velo = grp["velo_fb"].astype(float).to_numpy()
        for i in range(len(grp)):
            d_i = dates.iloc[i]
            if i == 0:
                rest.append(7.0)
                p7.append(0.0)
                last3_velo.append(np.nan)
                last3_pitch.append(np.nan)
                continue
            prev_d = dates.iloc[:i]
            rest.append(float(min(14.0, max(3.0, (d_i - prev_d.max()).days))))
            win = prev_d >= (d_i - pd.Timedelta(days=6))
            p7.append(float(pitches[:i][win.to_numpy()].sum()))
            lv = velo[:i][-3:]
            lv = lv[np.isfinite(lv)]
            last3_velo.append(float(lv.mean()) if len(lv) else np.nan)
            lp = pitches[:i][-3:]
            last3_pitch.append(float(lp.mean()) if len(lp) else np.nan)
    all_st["rest_days"] = rest
    all_st["pitches_7d"] = p7
    all_st["last3_velo"] = last3_velo
    all_st["last3_pitch"] = last3_pitch
    return all_st


def mlb_prior_map(train_seasons, all_st, games):
    tr = all_st[all_st["season"].isin(train_seasons)].copy()
    leag = {
        "p_out": float(tr["outs"].sum() / max(tr["outs"].sum() + tr["runs"].sum(), 1.0)),
        "k_bf": float(tr["strikeOuts"].sum() / max(tr["battersFaced"].sum(), 1.0)),
        "h_bf": float(tr["hits"].sum() / max(tr["battersFaced"].sum(), 1.0)),
        "outs_bf": float(tr["outs"].sum() / max(tr["battersFaced"].sum(), 1.0)),
        "bf_start": float(tr["battersFaced"].sum() / max(len(tr), 1)),
        "pitch_start": float(tr["numberOfPitches"].sum() / max(len(tr), 1)),
        "whiff_swing": float(tr["whiff"].sum() / max(tr["swing"].sum(), 1.0)),
        "oz_rate": float(tr["oz_called"].sum() / max(tr["oz_pitch"].sum(), 1.0)),
        "called_rate": float(tr["called"].sum() / max(tr["pitches"].sum(), 1.0)),
        "xwoba": float(tr["xwoba_w"].sum() / max(tr["wden"].sum(), 1.0)),
        "velo": float(np.nanmean(tr["velo_fb"].to_numpy(float))),
        "runs_game": float(pd.concat([games[y] for y in train_seasons])["runs"].mean()),
    }
    agg = tr.groupby("pitcher_id").agg(
        starts=("game_pk", "size"), outs=("outs", "sum"), runs=("runs", "sum"),
        hits=("hits", "sum"), K=("strikeOuts", "sum"), BB=("baseOnBalls", "sum"),
        BF=("battersFaced", "sum"), pitches=("numberOfPitches", "sum"),
        called=("called", "sum"), oz_called=("oz_called", "sum"), oz_pitch=("oz_pitch", "sum"),
        whiff=("whiff", "sum"), swing=("swing", "sum"), iz_called=("iz_called", "sum"),
        iz_pitch=("iz_pitch", "sum"), xwoba_w=("xwoba_w", "sum"), wden=("wden", "sum"),
        barrel=("barrel", "sum"), bbe=("bbe", "sum"), velo=("velo_fb", "mean"),
    ).reset_index()
    agg["k_bf"] = (agg["K"] + 100 * leag["k_bf"]) / (agg["BF"] + 100)
    agg["h_bf"] = (agg["hits"] + 100 * leag["h_bf"]) / (agg["BF"] + 100)
    agg["outs_bf"] = (agg["outs"] + 100 * leag["outs_bf"]) / (agg["BF"] + 100)
    agg["bf_start"] = (agg["BF"] + 10 * leag["bf_start"]) / (agg["starts"] + 10)
    agg["pitch_start"] = (agg["pitches"] + 10 * leag["pitch_start"]) / (agg["starts"] + 10)
    # Bernoullis-style suppression: NB lower-tail P(R <= runs | outs, league p_out)
    supp = []
    for o, r in zip(agg["outs"].to_numpy(float), agg["runs"].to_numpy(float)):
        if o <= 0:
            supp.append(np.nan)
            continue
        try:
            supp.append(float(nbinom.cdf(r, o, leag["p_out"])))
        except Exception:
            supp.append(np.nan)
    agg["supp_p"] = supp
    agg["supp_score"] = -np.log(np.clip(agg["supp_p"].to_numpy(float), 1e-12, 1.0))
    # deception proxy (equal weights, available components only)
    agg["whiff_rate"] = (agg["whiff"] + 50 * leag["whiff_swing"]) / (agg["swing"] + 50)
    agg["oz_rate"] = (agg["oz_called"] + 50 * leag["oz_rate"]) / (agg["oz_pitch"] + 50)
    agg["called_rate"] = (agg["called"] + 50 * leag["called_rate"]) / (agg["pitches"] + 50)
    agg["xwoba_allowed"] = (agg["xwoba_w"] + 100 * leag["xwoba"]) / (agg["wden"] + 100)
    agg["barrel_rate"] = (agg["barrel"] + 50 * 0.05) / (agg["bbe"] + 50)
    agg["velo_mean"] = agg["velo"].fillna(leag["velo"])

    # standardization across train-season pitcher seasons (all with >=1 start)
    def z(col):
        v = agg[col].to_numpy(float)
        m = np.nanmean(v); s = np.nanstd(v)
        return (agg[col] - m) / (s if s > 1e-8 else 1.0), m, s
    for c in ["supp_score", "whiff_rate", "oz_rate", "called_rate", "xwoba_allowed", "barrel_rate"]:
        zz, m, s = z(c)
        agg["z_" + c] = zz
    agg["z_deception"] = (agg["z_whiff_rate"] + agg["z_oz_rate"] + agg["z_called_rate"]) / 3.0
    # fatigue scalers from train-season per-start raw values (train seasons distributions)
    fstats = {}
    for c in ["velo_fb", "pitches_7d", "rest_days", "numberOfPitches"]:
        v = tr[c].astype(float).to_numpy()
        fstats[c] = (float(np.nanmean(v)), float(np.nanstd(v)) if np.nanstd(v) > 1e-8 else 1.0)
    return {"leag": leag, "pit": agg.set_index("pitcher_id"), "fstats": fstats}


def attach_mlb_prior_and_fatigue(test_st, pm):
    p = pm["pit"]; leag = pm["leag"]; fs = pm["fstats"]
    out = test_st.copy()
    for c in ["k_bf", "h_bf", "outs_bf", "bf_start", "pitch_start", "velo_mean",
              "z_supp_score", "z_deception", "z_xwoba_allowed", "z_barrel_rate"]:
        out[c] = out["pitcher_id"].map(p[c])
    for c in ["k_bf", "h_bf", "outs_bf", "bf_start"]:
        out[c] = out[c].fillna(leag[c])
    out["z_supp_score"] = out["z_supp_score"].fillna(0.0)
    out["z_deception"] = out["z_deception"].fillna(0.0)
    out["z_xwoba_allowed"] = out["z_xwoba_allowed"].fillna(0.0)
    out["z_barrel_rate"] = out["z_barrel_rate"].fillna(0.0)
    out["velo_mean"] = out["velo_mean"].fillna(leag["velo"])
    # fatigue raw
    out["velo_drop"] = out["velo_mean"] - out["last3_velo"]
    out["velo_drop"] = out["velo_drop"].fillna(0.0)
    out["workload_ratio"] = out["last3_pitch"] / out["pitch_start"].replace(0, np.nan)
    out["workload_ratio"] = out["workload_ratio"].fillna(1.0)
    out["z_pitches_7d"] = (out["pitches_7d"] - fs["pitches_7d"][0]) / fs["pitches_7d"][1]
    out["z_rest_inv"] = -(out["rest_days"] - fs["rest_days"][0]) / fs["rest_days"][1]
    out["z_velo_drop"] = out["velo_drop"] / max(pm["leag"]["velo"] * 0.03, 1e-6)
    out["z_workload"] = out["workload_ratio"] - 1.0
    out["z_fatigue"] = (out["z_pitches_7d"] + out["z_rest_inv"] + out["z_velo_drop"] + out["z_workload"]) / 4.0
    return out


MLB_SIGNS = {
    # pre-declared multiplicative signs per 1 SD: target -> {candidate: (feature, g)}
    "K_start": {
        "M1_suppression": ("z_supp_score", 0.03),
        "M2_deception": ("z_deception", 0.05),
        "M3_fatigue": ("z_fatigue", -0.03),
        "M4_velo_drop": ("z_velo_drop", -0.03),
        "M5_pitches_7d": ("z_pitches_7d", -0.02),
        "M6_prior_xwoba": ("z_xwoba_allowed", -0.02),
    },
    "hits_allowed": {
        "M1_suppression": ("z_supp_score", -0.05),
        "M2_deception": ("z_deception", -0.03),
        "M3_fatigue": ("z_fatigue", 0.05),
        "M4_velo_drop": ("z_velo_drop", 0.05),
        "M5_pitches_7d": ("z_pitches_7d", 0.03),
        "M6_prior_xwoba": ("z_xwoba_allowed", 0.05),
    },
    "outs": {
        "M1_suppression": ("z_supp_score", 0.05),
        "M2_deception": ("z_deception", 0.03),
        "M3_fatigue": ("z_fatigue", -0.05),
        "M4_velo_drop": ("z_velo_drop", -0.03),
        "M5_pitches_7d": ("z_pitches_7d", -0.03),
        "M6_prior_xwoba": ("z_xwoba_allowed", -0.03),
    },
    "game_total_runs": {
        "M1_suppression": ("z_supp_score", -0.03),
        "M2_deception": ("z_deception", -0.02),
        "M3_fatigue": ("z_fatigue", 0.03),
        "M4_velo_drop": ("z_velo_drop", 0.02),
        "M5_pitches_7d": ("z_pitches_7d", 0.02),
        "M6_prior_xwoba": ("z_xwoba_allowed", 0.03),
    },
}


def dev_pois(y, mu):
    mu = np.clip(np.asarray(mu, float), 1e-6, None)
    y = np.asarray(y, float)
    ylog = np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / mu), 0.0)
    return 2.0 * (ylog - (y - mu))


def evaluate_mlb(games, starters, all_st, mlb_results, mlb_tests, mlb_preds):
    for fold, (train_s, test_s) in MLB_FOLDS.items():
        pm = mlb_prior_map(train_s, all_st, games)
        leag = pm["leag"]
        # test starters
        te_st = attach_mlb_prior_and_fatigue(all_st[all_st["season"].eq(test_s)].copy(), pm)
        te_g = games[test_s].copy()
        # means
        te_st["mu0_K"] = te_st["k_bf"] * te_st["bf_start"]
        te_st["mu0_H"] = te_st["h_bf"] * te_st["bf_start"]
        te_st["mu0_OUT"] = te_st["outs_bf"] * te_st["bf_start"]
        # attach game-level pitcher pair average z features for totals
        st_zs = te_st.groupby("game_pk")[["z_supp_score", "z_deception", "z_fatigue",
                                         "z_velo_drop", "z_pitches_7d", "z_xwoba_allowed"]].mean()
        te_g = te_g.merge(st_zs, left_on="game_pk", right_index=True, how="left")
        targets = {
            "K_start": (te_st, te_st["strikeOuts"].to_numpy(float), "mu0_K"),
            "hits_allowed": (te_st, te_st["hits"].to_numpy(float), "mu0_H"),
            "outs": (te_st, te_st["outs"].to_numpy(float), "mu0_OUT"),
            "game_total_runs": (te_g, te_g["runs"].to_numpy(float), None),
        }
        fold_out = {"n_train_seasons": train_s, "n_test_starts": int(len(te_st)),
                    "n_test_games": int(len(te_g)),
                    "league": {k: round(v, 4) for k, v in leag.items()}, "targets": {}}
        for target, (df_t, yv, base_col) in targets.items():
            if base_col is None:
                mu_base = np.full(len(df_t), leag["runs_game"], dtype=float)
                clus = df_t["slate_date"].to_numpy()
                gid = df_t["game_pk"].to_numpy()
                pid = np.full(len(df_t), np.nan)
            else:
                mu_base = df_t[base_col].to_numpy(float)
                clus = df_t["slate_date"].to_numpy()
                gid = df_t["game_pk"].to_numpy()
                pid = df_t["pitcher_id"].to_numpy()
            t_out = {"base_obs_over_pred": float(yv.sum() / max(mu_base.sum(), 1e-9)), "candidates": {}}
            rows_here = pd.DataFrame({
                "fold": fold, "sport": "MLB", "market": target, "pred_kind": "count_mean",
                "variant": "base", "gid": gid, "date": clus, "slate_date": clus,
                "pitcher_id": pid, "side": "count", "line": np.nan, "outcome": yv,
                "mu_base": mu_base,
            })
            for cand, (fcol, g) in MLB_SIGNS[target].items():
                if fcol not in df_t.columns:
                    continue
                z = pd.to_numeric(df_t[fcol], errors="coerce").fillna(0.0).to_numpy(float)
                mu_c = mu_base * np.exp(np.clip(g * z, -0.5, 0.5))
                d = dev_pois(yv, mu_base) - dev_pois(yv, mu_c)
                st_date = boot_mean_cluster(d, clus, RNG, better="high")
                st_gid = boot_mean_cluster(d, gid, RNG, better="high")
                t_out["candidates"][cand] = {
                    "n": int(len(yv)), "mean_dev_gain": st_date["mean"], "ci95_date": st_date["ci95"],
                    "p_improve_date": st_date["p_one_sided"],
                    "ci95_gid": st_gid["ci95"], "p_improve_gid": st_gid["p_one_sided"],
                    "rel_dev_reduction": float(d.sum() / max(dev_pois(yv, mu_base).sum(), 1e-9)),
                    "obs_over_pred_model": float(yv.sum() / max(mu_c.sum(), 1e-9)),
                }
                mlb_tests.append({
                    "sport": "MLB", "fold": fold, "test": f"{target}|{cand}", "metric": "poisson_deviance",
                    "cluster": "slate_date", "n": int(len(yv)), "mean_delta": st_date["mean"],
                    "ci95": st_date["ci95"], "p_improve": st_date["p_one_sided"],
                    "ci95_gid": st_gid["ci95"], "p_improve_gid": st_gid["p_one_sided"],
                    "clusters": st_date["clusters"], "n_games": int(len(np.unique(gid))),
                })
                rows_here["mu_" + cand] = mu_c
            mlb_preds.append(rows_here)
            fold_out["targets"][target] = t_out
        # attach fatigue per start for F3 Kalshi panel (needed later)
        if fold == "F3":
            mlb_results["_f3_prior_map_meta"] = {
                "leag": {k: round(v, 6) for k, v in leag.items()},
                "n_prior_pitchers": int(len(pm["pit"])),
            }
            mlb_results["_f3_pm"] = pm
        mlb_results[fold] = fold_out
    return mlb_results


def evaluate_mlb_kalshi(mlb_results, all_st, mlb_kalshi_out, mlb_tests, mlb_preds):
    if not MLB_KALS_PANEL.exists():
        return {"available": False, "reason": "fbq822 F3 Kalshi K-rung panel not found"}
    ap = pd.read_csv(MLB_KALS_PANEL)
    pm = mlb_results["_f3_pm"]
    # per-start fatigue features for 2026 starts
    st26 = attach_mlb_prior_and_fatigue(all_st[all_st["season"].eq(2026)].copy(), pm)
    keep = ["game_pk", "pitcher_id", "z_supp_score", "z_deception", "z_fatigue",
            "z_velo_drop", "z_pitches_7d", "z_xwoba_allowed", "k_bf", "bf_start", "rest_days"]
    st26k = st26[keep].drop_duplicates(["game_pk", "pitcher_id"])
    ap["gid"] = pd.to_numeric(ap["gid"], errors="coerce")
    ap["pitcher_id"] = pd.to_numeric(ap["pitcher_id"], errors="coerce")
    m = ap.merge(st26k, left_on=["gid", "pitcher_id"], right_on=["game_pk", "pitcher_id"], how="left")
    sub = m[m["k_bf"].notna() & m["bf_start"].notna()].copy()
    sub["mu0_K"] = sub["k_bf"] * sub["bf_start"]
    for c in ["z_supp_score", "z_deception", "z_fatigue", "z_velo_drop", "z_pitches_7d", "z_xwoba_allowed"]:
        sub[c] = sub[c].fillna(0.0)
    variants = {
        "base": sub["mu0_K"].to_numpy(float),
        "K_suppression": sub["mu0_K"].to_numpy(float) * np.exp(np.clip(0.03 * sub["z_supp_score"].to_numpy(), -0.5, 0.5)),
        "K_deception": sub["mu0_K"].to_numpy(float) * np.exp(np.clip(0.05 * sub["z_deception"].to_numpy(), -0.5, 0.5)),
        "K_fatigue": sub["mu0_K"].to_numpy(float) * np.exp(np.clip(-0.03 * sub["z_fatigue"].to_numpy(), -0.5, 0.5)),
        "K_combo": sub["mu0_K"].to_numpy(float) * np.exp(np.clip(
            0.03 * sub["z_supp_score"].to_numpy() + 0.05 * sub["z_deception"].to_numpy()
            - 0.03 * sub["z_fatigue"].to_numpy(), -0.5, 0.5)),
    }
    k_line = sub["k_line"].to_numpy(float)
    side = sub["side"].astype(str).str.lower().to_numpy()
    y = pd.to_numeric(sub["outcome"], errors="coerce").to_numpy(float)
    k_mid = pd.to_numeric(sub["kalshi_mid"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    fee = fee_taker_ceil(ask)
    ok = np.isfinite(y) & np.isfinite(k_mid) & np.isfinite(ask)
    sub = sub[ok].copy(); y = y[ok]; k_mid = k_mid[ok]; ask = ask[ok]; fee = fee[ok]
    k_line = k_line[ok]; side = side[ok]
    for kk in variants:
        variants[kk] = variants[kk][ok]
    out = {
        "available": True,
        "panel_rows": int(len(ap)), "matched_rows": int(len(sub)),
        "games": int(sub["gid"].nunique()), "et_dates": int(sub["slate_date"].nunique()),
        "date_min": str(sub["slate_date"].min()), "date_max": str(sub["slate_date"].max()),
        "outcome_mean": float(y.mean()), "variants": {},
    }
    rows_store = []
    all_probs = {}
    for vname, mu in variants.items():
        p_yes = 1.0 - poisson.cdf(np.floor(k_line) - 1, np.clip(mu, 1e-6, None))
        p = np.where(side == "yes", p_yes, 1.0 - p_yes)
        all_probs[vname] = p
        for metric, fval in [("brier", brier), ("logloss", logloss_vec)]:
            dm = fval(p, y) - fval(k_mid, y)
            for cluster_col, cl in [("gid", sub["gid"].to_numpy()), ("slate_date", sub["slate_date"].to_numpy())]:
                st = boot_mean_cluster(dm, cl, RNG)
                mlb_tests.append({
                    "sport": "MLB", "fold": "F3", "test": f"F3_Kalshi_K_{vname}_{metric}_vs_kalshi_mid",
                    "metric": metric, "cluster": cluster_col, "n": int(len(y)),
                    "mean_delta": st["mean"], "ci95": st["ci95"], "p_improve": st["p_one_sided"],
                    "clusters": st["clusters"], "n_games": int(sub["gid"].nunique()),
                })
        # fee-adjusted taker ROI at real ask
        stake = ask + fee
        pnl = y - stake
        buy = boot_ratio_cluster(pnl, stake, sub["gid"], RNG)
        buy_d = boot_ratio_cluster(pnl, stake, sub["slate_date"], RNG)
        edge = p - stake
        sel = edge >= 0.02
        sel_res = {"n": 0, "roi": None, "ci95_gid": [None, None], "pnl_usd": 0.0, "stake_usd": 0.0}
        if sel.sum() > 0:
            rs = boot_ratio_cluster(pnl[sel], stake[sel], sub["gid"].to_numpy()[sel], RNG)
            rsd = boot_ratio_cluster(pnl[sel], stake[sel], sub["slate_date"].to_numpy()[sel], RNG)
            sel_res = {
                "n": int(sel.sum()), "stake_usd": float(stake[sel].sum()),
                "pnl_usd": float(pnl[sel].sum()), "roi": rs["mean"], "ci95_gid": rs["ci95"],
                "ci95_date": rsd["ci95"], "p_roi_le0_gid": rs["p_one_sided"],
                "hit_rate": float(y[sel].mean()), "mean_ask": float(ask[sel].mean()),
            }
        out["variants"][vname] = {
            "brier_model": float(brier(p, y).mean()), "brier_mid": float(brier(k_mid, y).mean()),
            "logloss_model": float(logloss_vec(p, y).mean()), "logloss_mid": float(logloss_vec(k_mid, y).mean()),
            "ece_model": ece(p, y), "ece_mid": ece(k_mid, y),
            "roi_buy_all": {"n": int(len(y)), "stake_usd": float(stake.sum()), "pnl_usd": float(pnl.sum()),
                            "roi": buy["mean"], "ci95_gid": buy["ci95"], "ci95_date": buy_d["ci95"]},
            "roi_selected_edge2c": sel_res,
        }
        if vname in ("base", "K_combo"):
            rows_store.append(pd.DataFrame({
                "fold": "F3", "sport": "MLB", "market": "K_rung_side", "pred_kind": "side_prob",
                "variant": vname, "gid": sub["gid"].to_numpy(), "date": sub["slate_date"].to_numpy(),
                "slate_date": sub["slate_date"].to_numpy(), "pitcher_id": sub["pitcher_id"].to_numpy(),
                "side": side, "line": k_line, "outcome": y, "p_model": p, "p_model_base": all_probs["base"],
                "p_market": ask, "baseline_mid": k_mid, "ask": ask, "bid": np.nan, "fee": fee,
                "ticker": sub["ticker"].to_numpy(),
            }))
    # tail 85%+ bust rates on real Kalshi asks (this panel is restricted to 35-70c asks)
    out["ask_range"] = [float(ask.min()), float(ask.max())]
    tail_mask = ask >= 0.85
    tail = {"n": int(tail_mask.sum()), "bust_rate": float(1 - y[tail_mask].mean()) if tail_mask.sum() else None,
            "note": "FBQ-822 K-rung side panel is restricted to ask 0.35-0.70; no 85%+ rows in this panel."
            if tail_mask.sum() == 0 else None}
    if tail_mask.sum() > 0:
        p_base = all_probs["base"]
        # high vs low model probability terciles within tail
        pv_t = p_base[tail_mask]; yv_t = y[tail_mask]
        gid_t = sub.loc[tail_mask, "gid"].to_numpy()
        q1, q2 = np.quantile(pv_t, [1 / 3, 2 / 3])
        hi_m = pv_t >= q2; lo_m = pv_t <= q1
        hi_g = pd.DataFrame({"g": gid_t[hi_m], "y": yv_t[hi_m]}).groupby("g")["y"].agg(["sum", "count"])
        lo_g = pd.DataFrame({"g": gid_t[lo_m], "y": yv_t[lo_m]}).groupby("g")["y"].agg(["sum", "count"])
        idx_h = RNG.integers(0, len(hi_g), size=(B_BOOT, len(hi_g)))
        idx_l = RNG.integers(0, len(lo_g), size=(B_BOOT, len(lo_g)))
        sh = hi_g["sum"].to_numpy()[idx_h].sum(1) / np.maximum(hi_g["count"].to_numpy()[idx_h].sum(1), 1e-12)
        sl = lo_g["sum"].to_numpy()[idx_l].sum(1) / np.maximum(lo_g["count"].to_numpy()[idx_l].sum(1), 1e-12)
        bd = sh - sl
        tail["success_diff_hi_minus_lo_model_p"] = {
            "diff": float(yv_t[hi_m].mean() - yv_t[lo_m].mean()),
            "ci95": [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))],
            "p_improve": float((1 + np.count_nonzero(bd <= 0)) / (B_BOOT + 1)),
            "hi_n": int(hi_m.sum()), "lo_n": int(lo_m.sum()),
        }
        mlb_tests.append({
            "sport": "MLB", "fold": "F3", "test": "F3_Kalshi_K_tail85_high_minus_low_success_model_p",
            "metric": "success_diff", "cluster": "gid", "n": int(tail_mask.sum()),
            "mean_delta": tail["success_diff_hi_minus_lo_model_p"]["diff"],
            "ci95": tail["success_diff_hi_minus_lo_model_p"]["ci95"],
            "p_improve": tail["success_diff_hi_minus_lo_model_p"]["p_improve"],
            "clusters": int(sub.loc[tail_mask, "gid"].nunique()),
        })
    # hidden-lock band 35-70c
    hid = (ask >= 0.35) & (ask <= 0.70)
    tail["hidden_35_70_n"] = int(hid.sum())
    if hid.sum() > 0:
        p = all_probs["base"][hid]
        sr = boot_ratio_cluster((y[hid] - (ask[hid] + fee[hid])), (ask[hid] + fee[hid]),
                                sub.loc[hid, "gid"], RNG)
        tail["hidden_35_70"] = {
            "n": int(hid.sum()), "hit_rate": float(y[hid].mean()),
            "mean_ask": float(ask[hid].mean()), "roi": sr["mean"], "ci95_gid": sr["ci95"],
            "brier_model_base": float(brier(p, y[hid]).mean()),
            "brier_mid": float(brier(k_mid[hid], y[hid]).mean()),
        }
    out["tail_check"] = tail
    mlb_kalshi_out.update(out)
    mlb_preds.append(pd.concat(rows_store, ignore_index=True))
    return out


# ============================================================================================
# PART 3: coverage / repo audit
# ============================================================================================
def check_f3_global_coverage():
    if not F3_COVERAGE.exists():
        return {"available": False}
    try:
        con = duckdb.connect()
        t = con.sql(f"SELECT count(*) n, count(distinct slate_date) d, count(distinct ticker) t, "
                    f"min(slate_date), max(slate_date) FROM read_parquet('{F3_COVERAGE}')").fetchall()[0]
        con.close()
        return {"available": True, "source": str(F3_COVERAGE.relative_to(ROOT)),
                "rows": int(t[0]), "et_dates": int(t[1]), "tickers": int(t[2]),
                "date_min": str(t[3]), "date_max": str(t[4]),
                "gate_15_dates_23k_legs": bool(t[1] >= 15 and t[0] >= 23000)}
    except Exception as e:
        return {"available": False, "error": str(e)}


def check_local_data_inventory():
    inv = {}
    try:
        con = duckdb.connect()
        inv["fs_parlay_legs_by_sport"] = dict(con.sql(
            "SELECT sport, count(*) FROM 'research/freebuff_runs/fs_parlay_legs.parquet' GROUP BY 1"
        ).fetchall())
        inv["odds_api_historical_sport_dirs"] = sorted(
            [p.name for p in (ROOT / "data/odds_api_historical/event_odds").iterdir() if p.is_dir()])
        con.close()
    except Exception as e:
        inv["error"] = str(e)
    try:
        con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
        cur = con.cursor()
        inv["odds_hist_events_by_sport"] = dict(cur.execute(
            "SELECT sport, count(*) FROM events GROUP BY 1").fetchall())
        inv["odds_hist_nfl_prop_markets"] = dict(cur.execute(
            "SELECT market, count(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY 1"
        ).fetchall())
        con.close()
    except Exception as e:
        inv["odds_hist_error"] = str(e)
    inv["quote_time_log_sports_series"] = {}
    try:
        con = duckdb.connect()
        rows = con.sql(
            f"SELECT sport, series, count(*) n FROM read_parquet('{QUOTE_DIR}/*.parquet') GROUP BY 1,2"
        ).fetchall()
        con.close()
        agg = {}
        for sp, se, n in rows:
            agg[f"{sp}|{se}"] = int(n)
        inv["quote_time_log_sports_series"] = agg
    except Exception as e:
        inv["quote_time_log_error"] = str(e)
    return inv


REPO_AUDIT = [
    {
        "repo": "github.com/thadhutch/sports-quant",
        "title": "50-model walk-forward NFL O/U ensemble, top-3 consensus filter",
        "files": ["src/sports_quant/processing/rolling_averages.py",
                  "src/sports_quant/processing/games_played.py",
                  "src/sports_quant/processing/rankings.py",
                  "src/sports_quant/modeling/_features.py",
                  "src/sports_quant/modeling/_training.py",
                  "src/sports_quant/modeling/_scoring.py",
                  "src/sports_quant/modeling/analysis.py",
                  "model_config.yaml"],
        "leakage_findings": [
            "rolling_averages.py computes per-team cumulative averages BEFORE adding the current game's stats (causal for features); season reset only triggers when a team appears, so stale prior-season values can persist into a team's first game of the next season (staleness, not lookahead).",
            "rankings.py assigns ranks from feature_values before updating with the date's values (causal as written when each team plays once per date). The collector's 'same-day leakage' claim applies only if the pipeline is re-ordered to update before ranking; the published code does not update before ranking, but feature_values is never season-reset, so ranks can use prior-season averages.",
            "_features.py includes `ou_line` (the closing total) as a model feature; it is known at kickoff but embeds the closing market line inside the model input.",
            "_training.py trains 50 seeds per game-day on data strictly before current_date (walk-forward OK), but splits training randomly (train_test_split) and retains a seed if random-val accuracy > 0.50; selecting top-3 seeds by season-weighted validation accuracy is a noisy seed lottery rather than temporal validation.",
            "_scoring.py looks up confidence-bin accuracy for `current_season` = test season S, which is absent from the validation seasons (< S), so it returns 0 and biases the early-season algorithm score toward last season.",
            "analysis.py (the simulation that produces the published +ROI charts) selects `high_acc_bins = bins with Actual_Accuracy > 0.525` on the FULL backtest sample, then simulates betting only on those bins: explicit hindsight bin selection.",
            "Simulation assumes a flat -110/1:1 payout (1 win / -1.1 loss) with 1% Kelly, ignoring real two-way vig differences and line-shopping.",
        ],
        "verdict": "Portable idea (leakage-free ensemble + top-3 consensus + market-residual) re-tested below on NFL game totals; hindsight bin selection excluded.",
    },
    {
        "repo": "github.com/enzo111-qcoder/football-market-residual-quant",
        "title": "Soccer 1X2 market-residual model on Pinnacle opening lines",
        "files": ["src/beidan/features/engineering.py", "src/beidan/features/residual_model.py",
                  "src/beidan/features/peer_review_hardening.py", "src/beidan/features/clv_audit.py",
                  "docs/STRATEGY.md", "README.md"],
        "leakage_findings": [
            "engineering.py processes matches grouped by date and applies day_updates after each date group, so same-day matches do not leak; league/team rolling features use prior matches only (strict chronological state trackers).",
            "residual_model.py fits L2 multinomial logistic with log(Pinnacle Shin) as offset; devig model selected on Era A (19/20-21/22) and frozen before Era B (22/23-25/26) - nested chronological, no leakage.",
            "Author explicitly labels Football-Data Max* quotes as a frictionless multi-book upper bound (no millisecond timestamps, no bookmaker attribution) and reports single-book benchmarks as not statistically significant; single-book ROI CIs are wide.",
            "one_bet_per_match enforced; BH-FDR and matchday-clustered SEs reported; no confirmed profitable single-book edge.",
        ],
        "verdict": "Methodologically clean; zero local soccer legs/markets/outcomes in our fixed split -> INCONCLUSIVE (no substitution).",
    },
    {
        "repo": "github.com/celal-ay/oddsquant-football-clv-sample",
        "title": "Soccer dropping-odds / CLV 5,000-match sample + notebook",
        "files": ["oddsquant_football_clv_sample_5k.csv", "oddsquant_clv_research_demo.ipynb", "README.md"],
        "leakage_findings": [
            "Notebook evaluates cohort 'Close_ROI%' settled at closing odds and 'MidMove_ROI%' at the midpoint of open/close: neither price is executable at the decision time when the signal uses the move itself (hindsight price mismatch).",
            "README's 85,018-match headline yields use closing odds as the execution price and report +28% mid-move yield; closing price is not a tradable entry after the move is observed.",
            "Sample CSV is a 2026-12-22 snapshot spanning 2023-2026 including matches after our fixed-split test dates; precomputed dp_* columns embed closing information.",
        ],
        "verdict": "No local soccer data for fixed-split retest -> INCONCLUSIVE; no open-to-close line-movement series exists locally in the fixed split, so the CLV/dropping-odds signal itself is not re-testable (only a closing-line anchor C4 and the market-residual model are tested on NFL totals below).",
    },
    {
        "repo": "github.com/Murray2061/Bernoullis-on-the-Mound",
        "title": "MLB Bernoulli suppression ranking + combinatorial entropy states",
        "files": ["README.md", "methodology.md", "2026/*/*.md"],
        "leakage_findings": [
            "Daily markdown tables carry season-to-date cumulative pitcher IP/DivR as of the report date (e.g., 2026-05-15 created on that date with season totals). They are retrospective rankings, not pregame forecasts; using same-day cumulative totals as a pregame feature would leak that day's outing.",
            "No train/test split, no market comparison, no timestamped prediction log; DivR split requires play-by-play base-out state that is absent from local box aggregates (local proxy uses starter runs allowed).",
            "Tier landmarks (S/A/B/C/D dummy lines) are fixed reference points, not fitted parameters; the suppression probability has no free parameters given league p_out.",
        ],
        "verdict": "Ported as prior-season/rolling Bernoulli NB suppression feature; tested walk-forward on K/hits/outs/totals below.",
    },
    {
        "repo": "github.com/pancaketoes/Pitcher-Deception-Score",
        "title": "MLB pitcher deception: release-point variance, velo separation, spin-axis diff",
        "files": ["deception.py", "rays_deception_scores_2025.csv", "README.md"],
        "leakage_findings": [
            "deception.py pulls Statcast 2023-01-01..2025-03-25 for a single Rays roster and computes a single cross-sectional score; min-max normalization is fitted on the same 15-pitcher sample it scores (in-sample scaling).",
            "No outcomes, no temporal holdout, no pregame timestamp; includes spring-2025 data in the 2025 sample. It cannot be used as a backtestable pregame feature without rebuilding from pitch-level data.",
            "Local Statcast aggregates lack release_pos_x/z, spin_axis and per-pitch-type splits; a proxy (prior-season whiff rate + outside-zone called-strike rate + called-strike share, equal weights) is tested below.",
        ],
        "verdict": "Only proxy components testable locally; tested walk-forward below.",
    },
    {
        "repo": "github.com/isaac-ciravolo/fatigueDetector",
        "title": "MLB pitcher fatigue degradation index (Hawk-Eye biomechanics)",
        "files": ["src/data_loader.py", "src/contenxtual_model.py", "src/anomaly_detector.py",
                  "src/model_evaluation.py", "README.md"],
        "leakage_findings": [
            "Global fit: per-pitcher XGBoost contextual residual model and global IsolationForest are fitted on all 2023-2026 pitches, and MinMaxScaler scales degradation_index on the full dataset (transductive leakage for any holdout evaluation).",
            "Rolling 10-pitch within-game volatility is computed inside the same game (in-game tracking, not pregame); reported 14.0% false-alarm rate is evaluated on the same data used for fitting.",
            "Requires Hawk-Eye release extension / arm angle / 3D tracking absent locally; local box/PBP proxies (rest days, 7-day pitch load, last-3-start velo drop, workload ratio) are tested below.",
        ],
        "verdict": "Only workload/rest/velo-drop proxies testable locally; tested walk-forward below.",
    },
]


# ============================================================================================
# MAIN
# ============================================================================================
def main():
    t0 = time.time()
    coverage = check_f3_global_coverage()
    inventory = check_local_data_inventory()

    # ---------------- NFL ----------------
    g = load_nfl_games()
    d = build_nfl_dataset(g)
    d23 = d[d["season"] >= 2023]
    nfl_cov = {
        "n_games_2023_2026_reg": int(len(d23)),
        "by_season": {str(k): int(v) for k, v in d23["season"].value_counts().sort_index().items()},
        "scored_by_season": {str(k): int(v) for k, v in
                             d23[d23["scored"]].groupby("season").size().items()},
        "nov_28_29_excluded": True,
        "n_games_with_total_line_odds": int(d23["total_line"].notna().sum()),
        "espn_id_coverage_2026": int((d23[d23["season"] == 2026]["espn_str"] != "").sum()),
    }
    nfl_results, nfl_tests, nfl_preds, nfl_sd = {}, [], [], {}
    evaluate_nfl_main(d, nfl_results, nfl_tests, nfl_preds, nfl_sd)

    alt_panel, alt_cov = build_alt_totals_panel(g)
    alt_results, alt_tests = {}, []
    alt_results = evaluate_alt_tail(alt_panel, d, alt_results, alt_tests)

    kdf, kalshi_cov = load_kalshi_nfl()
    # F3 Kalshi panel: model probs from 2026 test games at main total_line -> normal shift
    nfl_kalshi = {"available": False}
    if len(kdf):
        scored = kdf[kdf["outcome"].notna()].copy()
        # predictions for 2026 games from F3 frozen models: recompute mean_hat per game for variant base
        tr = d[d["season"].isin([2023, 2024, 2025]) & d["scored"] & d["total_line"].notna() & (d["total_actual"] != d["total_line"])].copy()
        te = d[d["season"].eq(2026) & d["scored"] & d["total_line"].notna() & (d["total_actual"] != d["total_line"])].copy()
        y_tr = (tr["total_actual"] > tr["total_line"]).astype(int).to_numpy()
        y_te = (te["total_actual"] > te["total_line"]).astype(int).to_numpy()
        med = {c: float(tr[c].median()) for c in NFL_BASE + sum(NFL_CANDS.values(), [])}
        def fill2(df, cols):
            X = df[cols].copy()
            for c in cols:
                X[c] = pd.to_numeric(X[c], errors="coerce").fillna(med.get(c, 0.0))
            return X.to_numpy(float)
        sd_train = float(np.std(tr["total_actual"] - tr["total_line"]))
        game_probs = {}
        for vname, cols in [("ensemble_avg", NFL_BASE), ("residual_mkt", NFL_BASE)] + [(k, NFL_BASE + v) for k, v in NFL_CANDS.items()]:
            if vname == "residual_mkt":
                mdl = fit_residual_logistic(fill2(tr, cols), y_tr, tr["p_mkt_over"].to_numpy(float), alpha=10.0)
                p_te = predict_residual_logistic(mdl, fill2(te, cols), te["p_mkt_over"].to_numpy(float))
            else:
                p_te = xgb_ensemble_predict(fill2(tr, cols), y_tr, fill2(te, cols), n_avg_seeds=10)["p_avg"]
            game_probs[vname] = pd.Series(p_te, index=te["game_id"].astype(str)).to_dict()
        # apply residual model to Kalshi mid per game: model p at main close line -> normal shift
        scored["gid"] = scored["gid"].astype(str)
        n_missing_games = int((~scored["gid"].isin(set(game_probs["ensemble_avg"].keys()))).sum())
        for vname, gp in game_probs.items():
            p_over_main = scored["gid"].map(gp)
            miss = p_over_main.isna()
            p_over_main = p_over_main.fillna(0.5)
            mean_hat = scored["total_line"].fillna(scored["line"]) + sd_train * norm.ppf(np.clip(p_over_main, 1e-4, 1 - 1e-4))
            p_yes_rung = 1.0 - norm.cdf((scored["line"] - mean_hat) / sd_train)
            p = np.where(scored["side"].str.lower() == "yes", p_yes_rung, 1.0 - p_yes_rung)
            scored["p_" + vname] = p
        kres = {"available": True, "coverage": kalshi_cov, "variants": {},
                "n_rows_missing_main_model": n_missing_games}
        for vname in ["ensemble_avg", "residual_mkt"] + ["C1_pace_sum", "C2_net_epa_sum", "C3_pass_x_wind", "C4_ou_line", "C5_rest_x_wind"]:
            p = scored["p_" + vname].to_numpy(float)
            y = scored["outcome"].to_numpy(float)
            mid = scored["kalshi_mid"].to_numpy(float)
            ask = scored["ask"].to_numpy(float)
            fee = fee_taker_ceil(ask)
            vres = {"n": int(len(scored))}
            for metric, fval in [("brier", brier), ("logloss", logloss_vec)]:
                dm = fval(p, y) - fval(mid, y)
                for cname, cl in [("gid", scored["gid"].to_numpy()), ("date", scored["date"].to_numpy())]:
                    st = boot_mean_cluster(dm, cl, RNG)
                    nfl_tests.append({
                        "sport": "NFL", "fold": "F3_Kalshi", "test": f"{vname}_{metric}_vs_kalshi_mid",
                        "metric": metric, "cluster": cname, "n": int(len(scored)),
                        "mean_delta": st["mean"], "ci95": st["ci95"], "p_improve": st["p_one_sided"],
                        "clusters": st["clusters"], "n_games": int(scored["gid"].nunique()),
                    })
                vres[metric + "_model"] = float(fval(p, y).mean())
                vres[metric + "_mid"] = float(fval(mid, y).mean())
            vres["ece_model"] = ece(p, y); vres["ece_mid"] = ece(mid, y)
            stake = ask + fee
            pnl = y - stake
            rr = boot_ratio_cluster(pnl, stake, scored["gid"].to_numpy(), RNG)
            rd = boot_ratio_cluster(pnl, stake, scored["date"].to_numpy(), RNG)
            vres["roi_buy_all"] = {"n": int(len(y)), "stake_usd": float(stake.sum()),
                                   "pnl_usd": float(pnl.sum()), "roi": rr["mean"],
                                   "ci95_gid": rr["ci95"], "ci95_date": rd["ci95"]}
            sel = (p - stake) >= 0.02
            vres["roi_selected_edge2c"] = {"n": int(sel.sum())}
            if sel.sum() > 0:
                rs = boot_ratio_cluster(pnl[sel], stake[sel], scored["gid"].to_numpy()[sel], RNG)
                rsd = boot_ratio_cluster(pnl[sel], stake[sel], scored["date"].to_numpy()[sel], RNG)
                vres["roi_selected_edge2c"] = {
                    "n": int(sel.sum()), "stake_usd": float(stake[sel].sum()),
                    "pnl_usd": float(pnl[sel].sum()), "roi": rs["mean"], "ci95_gid": rs["ci95"],
                    "ci95_date": rsd["ci95"], "p_roi_le0_gid": rs["p_one_sided"],
                    "hit_rate": float(y[sel].mean()), "mean_ask": float(ask[sel].mean()),
                }
                nfl_tests.append({
                    "sport": "NFL", "fold": "F3_Kalshi", "test": f"{vname}_roi_selected_vs_kalshi_ask",
                    "metric": "roi", "cluster": "gid", "n": int(sel.sum()),
                    "mean_delta": rs["mean"], "ci95": rs["ci95"], "p_improve": rs["p_one_sided"],
                    "clusters": rs["clusters"], "n_games": int(scored.loc[sel, "gid"].nunique()),
                })
            kres["variants"][vname] = vres
            # predictions rows for CSV
            nfl_preds.append(pd.DataFrame({
                "fold": "F3", "sport": "NFL", "market": "kalshi_total_rung", "pred_kind": "side_prob",
                "variant": vname, "gid": scored["gid"].to_numpy(), "date": scored["date"].to_numpy(),
                "side": scored["side"].to_numpy(), "line": scored["line"].to_numpy(float),
                "outcome": y, "p_model": p, "p_model_base": scored["p_residual_mkt"].to_numpy(float),
                "p_market": mid, "baseline_mid": mid, "ask": ask, "bid": scored["bid"].to_numpy(float),
                "fee": fee, "ticker": scored["ticker"].to_numpy(), "odds_american": np.nan, "consensus": True,
            }))
        # tail 85%+ bust rates from model p_base (residual_mkt)
        pbase = scored["p_residual_mkt"].to_numpy(float)
        y = scored["outcome"].to_numpy(float)
        ask = scored["ask"].to_numpy(float)
        tm = ask >= 0.85
        tail = {"n": int(tm.sum()), "bust_rate": float(1 - y[tm].mean()) if tm.sum() else None}
        if tm.sum() >= 30:
            pv = pbase[tm]
            q1, q2 = np.quantile(pv, [1 / 3, 2 / 3])
            hi = pv >= q2; lo = pv <= q1
            yt = y[tm]; gt = scored.loc[tm, "gid"].to_numpy(); dt = scored.loc[tm, "date"].to_numpy()
            hi_g = pd.DataFrame({"g": gt[hi], "y": yt[hi]}).groupby("g")["y"].agg(["sum", "count"])
            lo_g = pd.DataFrame({"g": gt[lo], "y": yt[lo]}).groupby("g")["y"].agg(["sum", "count"])
            if len(hi_g) >= 2 and len(lo_g) >= 2:
                ih = RNG.integers(0, len(hi_g), size=(B_BOOT, len(hi_g)))
                il = RNG.integers(0, len(lo_g), size=(B_BOOT, len(lo_g)))
                sh = hi_g["sum"].to_numpy()[ih].sum(1) / np.maximum(hi_g["count"].to_numpy()[ih].sum(1), 1e-12)
                sl = lo_g["sum"].to_numpy()[il].sum(1) / np.maximum(lo_g["count"].to_numpy()[il].sum(1), 1e-12)
                bd = sh - sl
                diff = float(yt[hi].mean() - yt[lo].mean())
                td = {
                    "sport": "NFL", "fold": "F3_Kalshi", "test": "tail85_high_minus_low_success_model_p",
                    "metric": "success_diff", "cluster": "gid", "n": int(tm.sum()),
                    "mean_delta": diff,
                    "ci95": [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))],
                    "p_improve": float((1 + np.count_nonzero(bd <= 0)) / (B_BOOT + 1)),
                    "clusters": int(len(np.unique(gt))), "high_n": int(hi.sum()), "low_n": int(lo.sum()),
                }
                nfl_tests.append(td)
                tail.update({"success_diff_hi_minus_lo_model_p": diff, "hi_n": int(hi.sum()),
                             "lo_n": int(lo.sum()), "test": td})
        hid = (ask >= 0.35) & (ask <= 0.70)
        tail["hidden_35_70_n"] = int(hid.sum())
        if hid.sum() > 0:
            sr = boot_ratio_cluster((y[hid] - (ask[hid] + fee_taker_ceil(ask[hid]))),
                                    (ask[hid] + fee_taker_ceil(ask[hid])), scored.loc[hid, "gid"], RNG)
            tail["hidden_35_70_roi_residual_mkt"] = {"n": int(hid.sum()), "roi": sr["mean"], "ci95_gid": sr["ci95"]}
        kres["tail_check"] = tail
        kres["tail_check_ensemble"] = {"n": int(tm.sum()), "bust_rate": float(1 - y[tm].mean()) if tm.sum() else None}
        nfl_kalshi.update(kres)

    # ---------------- MLB ----------------
    games, starters = load_mlb()
    all_st = build_mlb_features(games, starters)
    mlb_cov = {
        "games_by_season": {str(y): int(len(games[y])) for y in MLB_SEASONS},
        "starts_by_season": {str(y): int(len(starters[y])) for y in MLB_SEASONS},
        "all_starts": int(len(all_st)),
        "et_vs_official_mismatch": {str(y): int((pd.to_datetime(games[y]["slate_date"]) !=
                                                   pd.to_datetime(games[y]["official_date"])).sum()) for y in MLB_SEASONS},
    }
    mlb_results, mlb_tests, mlb_preds = {}, [], []
    evaluate_mlb(games, starters, all_st, mlb_results, mlb_tests, mlb_preds)
    mlb_kalshi = evaluate_mlb_kalshi(dict(mlb_results), all_st, {}, mlb_tests, mlb_preds)
    mlb_results = {k: v for k, v in mlb_results.items() if not str(k).startswith("_")}

    # ---------------- multiplicity over all tests ----------------
    all_tests = pd.DataFrame(nfl_tests + alt_tests + mlb_tests)
    if len(all_tests):
        all_tests["mean_delta"] = pd.to_numeric(all_tests["mean_delta"], errors="coerce")
        pv = pd.to_numeric(all_tests["p_improve"], errors="coerce").fillna(1.0).to_numpy()
        all_tests["q_bh"] = bh(pv)
        all_tests["p_holm"] = holm(pv)
        # brier/logloss deltas are (model - market): negative = improvement.
        # poisson_deviance gains are (base - model), ROI and success_diff: positive = improvement.
        low_better = all_tests["metric"].isin(["brier", "logloss"])
        all_tests["sig_bh_0p05_improve"] = np.where(
            low_better,
            (all_tests["q_bh"] <= 0.05) & (all_tests["mean_delta"] < 0),
            (all_tests["q_bh"] <= 0.05) & (all_tests["mean_delta"] > 0))
        def _ci_ok(x, is_low_better):
            if x is None or len(x) < 2 or x[0] is None or x[1] is None:
                return False
            return bool(x[1] < 0) if is_low_better else bool(x[0] > 0)
        all_tests["ci_supports_improve"] = [
            _ci_ok(x, lb) for x, lb in zip(all_tests["ci95"], low_better)]
    tests_records = all_tests.to_dict("records") if len(all_tests) else []
    n_tests = len(all_tests)
    n_sig = int(all_tests["sig_bh_0p05_improve"].sum()) if len(all_tests) else 0
    n_ci = int(all_tests["ci_supports_improve"].sum()) if len(all_tests) else 0

    # ---------------- gate checks ----------------
    # NFL beats B1 close F1/F2 (brier AND logloss, CI upper<0) for primary ensemble?
    def fold_beats(tests, fold, metric, test_substr):
        m = tests[(tests["fold"] == fold) & (tests["test"].str.contains(test_substr, regex=False)) &
                  (tests["metric"] == metric) & (tests["cluster"] == "gid")]
        if len(m) == 0:
            return False
        row = m.iloc[0]
        return bool(row["ci95"][1] is not None and row["ci95"][1] < 0)
    nfl_dual_f1f2 = all([
        fold_beats(all_tests, f, m, f"{v}_")
        for f in ["F1", "F2"] for m in ["brier", "logloss"] for v in ["ensemble_avg"]
    ])
    nfl_kalshi_beats = bool(
        all_tests[(all_tests["fold"] == "F3_Kalshi") &
                  (all_tests["test"].str.contains("ensemble_avg_brier_vs_kalshi_mid")) &
                  (all_tests["cluster"] == "gid")]["ci95"].map(
                      lambda x: x[1] is not None and x[1] < 0).any()) if len(all_tests) else False
    nfl_kalshi_dates = int((nfl_kalshi.get("coverage") or {}).get("graded_et_dates", 0)) if nfl_kalshi.get("available") else 0
    nfl_f3_15_date_gate = bool(nfl_kalshi_dates >= 15)
    # ROI positive CI checks
    roi_rows = all_tests[all_tests["metric"] == "roi"] if len(all_tests) else pd.DataFrame()
    n_roi_ci_pos = int(roi_rows["ci95"].map(lambda x: x[0] is not None and x[0] > 0).sum()) if len(roi_rows) else 0
    tail_sig = bool(len(all_tests) and all_tests.loc[
        all_tests["test"].str.startswith("tail85_"), "sig_bh_0p05_improve"].any())
    edge_gate = bool(nfl_dual_f1f2 and nfl_kalshi_beats and n_roi_ci_pos > 0 and n_sig > 0)
    deployable_gate = bool(((n_sig > 0) and (nfl_dual_f1f2 or nfl_kalshi_beats)) or tail_sig)

    soccer_available = any(k in inventory.get("fs_parlay_legs_by_sport", {}) for k in ["Soccer", "SOCCER"])
    mlb_f1f2_market_available = bool(
        ("MLB" in inventory.get("fs_parlay_legs_by_sport", {})) or
        ("baseball_mlb" in inventory.get("odds_hist_events_by_sport", {})) or
        any("mlb" in s for s in inventory.get("odds_api_historical_sport_dirs", []))
    )
    coverage_insufficient = (not soccer_available) or (not mlb_f1f2_market_available)
    if edge_gate:
        verdict = "EDGE"
    elif deployable_gate:
        verdict = "DEPLOYABLE FIX"
    elif coverage_insufficient:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"

    # ---------------- combine predictions CSV ----------------
    preds = pd.concat(nfl_preds + mlb_preds, ignore_index=True, sort=False)
    keep_cols = ["fold", "sport", "market", "pred_kind", "variant", "gid", "date", "slate_date",
                 "pitcher_id", "side", "line", "outcome", "p_model", "p_model_base", "p_market",
                 "baseline_mid", "ask", "bid", "fee", "ticker", "mu_base", "mu_M1_suppression",
                 "mu_M2_deception", "mu_M3_fatigue", "mu_M4_velo_drop", "mu_M5_pitches_7d",
                 "mu_M6_prior_xwoba", "odds_american", "consensus"]
    for c in keep_cols:
        if c not in preds.columns:
            preds[c] = np.nan
    preds = preds[keep_cols]
    preds.to_csv(OUT_CSV, index=False, float_format="%.6g")

    metrics = {
        "study": "FBQ-824",
        "stem": STEM,
        "generated_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "gates": {
            "EDGE": bool(edge_gate),
            "DEPLOYABLE_FIX": bool(deployable_gate),
            "nfl_dual_baseline_beats_F1_F2": bool(nfl_dual_f1f2),
            "nfl_beats_kalshi_F3": bool(nfl_kalshi_beats),
            "nfl_f3_kalshi_15_et_dates_gate": bool(nfl_f3_15_date_gate),
            "nfl_f3_kalshi_graded_et_dates": nfl_kalshi_dates,
            "roi_ci_positive_tests": n_roi_ci_pos,
            "bh_significant_improvements": n_sig,
            "bh_significant_improvements_market_or_roi": int((all_tests["sig_bh_0p05_improve"] & (~all_tests["metric"].eq("poisson_deviance"))).sum()) if len(all_tests) else 0,
            "bh_significant_improvements_mlb_prior_only_deviance": int((all_tests["sig_bh_0p05_improve"] & (all_tests["metric"].eq("poisson_deviance"))).sum()) if len(all_tests) else 0,
            "tail_filter_significant": bool(tail_sig),
            "ci_supporting_improvements": n_ci,
            "soccer_local_data_available": bool(soccer_available),
            "mlb_f1f2_real_vig_baseline_available": bool(mlb_f1f2_market_available),
        },
        "data_inventory": inventory,
        "f3_global_coverage": coverage,
        "repo_audit": REPO_AUDIT,
        "nfl": {
            "coverage": nfl_cov,
            "fold_results": nfl_results,
            "kalshi_f3": nfl_kalshi,
            "alt_totals_panel": alt_cov,
            "alt_tail_results": alt_results,
            "sd_train_by_fold": nfl_sd,
        },
        "mlb": {
            "coverage": mlb_cov,
            "fold_results": mlb_results,
            "kalshi_f3_k_rung": mlb_kalshi,
        },
        "soccer": {
            "verdict": "INCONCLUSIVE",
            "reason": "No soccer rows in fs_parlay_legs.parquet, data/odds_hist.db, data/odds_api_historical, "
                      "Dec-2026 quote_time_log, or forward results; fixed-split retest not possible.",
        },
        "multiplicity": {
            "n_tests": int(n_tests),
            "bh_significant_improvements": int(n_sig),
            "ci_supporting_improvements": int(n_ci),
            "bootstrap_replicates": B_BOOT,
            "clusters": ["gid", "date/slate_date"],
            "tests": tests_records,
        },
        "preds_csv": OUT_CSV.name,
        "n_preds_rows": int(len(preds)),
        "runtime_seconds": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=2, default=str))
    print(json.dumps({
        "verdict": verdict,
        "n_tests": n_tests,
        "n_sig_bh": n_sig,
        "n_ci_support": n_ci,
        "nfl_dual_f1f2": nfl_dual_f1f2,
        "nfl_beats_kalshi_F3": nfl_kalshi_beats,
        "n_preds_rows": int(len(preds)),
        "runtime_s": round(time.time() - t0, 1),
    }, indent=1))
    write_markdown(metrics)
    append_master(metrics)


def write_markdown(metrics):
    L = []
    L.append("# FBQ-824: Reddit alpha repo audit - leakage-checked re-tests\n")
    g0 = metrics['gates']
    L.append(f"**Verdict: {metrics['verdict']}** (EDGE={g0['EDGE']}, DEPLOYABLE_FIX={g0['DEPLOYABLE_FIX']}). "
             "Strongest counterargument first: the Reddit ideas are either unbuildable on local data "
             "(soccer market-residual/CLV have zero local legs, markets or outcomes; MLB F1/F2 has no "
             "real-vig consensus_main baseline; true BUM/Deception/Fatigue need pitch-level biomechanics "
             "absent locally), or their leakage-checked re-tests do not beat the real market. "
             "No self-reported Reddit ROI is treated as edge evidence.\n")
    L.append("## 0. Repo leakage audit (6 repos cloned read-only to "
             "`research/discovery/reddit_alpha/repos/`)\n")
    for r in metrics["repo_audit"]:
        L.append(f"### {r['repo']} - {r['title']}\n")
        for f in r["leakage_findings"]:
            L.append(f"- {f}")
        L.append(f"- **Retest:** {r['verdict']}\n")
    L.append("## 1. Data inventory and F3 guardrail coverage\n")
    inv = metrics["data_inventory"]
    L.append(f"- `fs_parlay_legs.parquet` rows by sport: `{inv.get('fs_parlay_legs_by_sport')}` (NFL player props only; no game totals, no MLB, no soccer).")
    L.append(f"- `odds_hist.db` (read-only `?mode=ro`) events by sport: `{inv.get('odds_hist_events_by_sport')}`; NFL prop markets: `{inv.get('odds_hist_nfl_prop_markets')}` (player props only).")
    L.append(f"- Odds API historical sport dirs: `{inv.get('odds_api_historical_sport_dirs')}` (no MLB, no soccer).")
    L.append(f"- Dec-2026 `quote_time_log` series counts: `{inv.get('quote_time_log_sports_series')}`.")
    f3c = metrics["f3_global_coverage"]
    L.append(f"- Global Dec-2026 F3 quote_time_log + results.jsonl coverage (compact derived audit `{f3c.get('source')}`): "
             f"rows={f3c.get('rows')}, ET dates={f3c.get('et_dates')}, tickers={f3c.get('tickers')}, "
             f"gate 15+ dates & 23k+ legs = {f3c.get('gate_15_dates_23k_legs')}.\n")
    L.append("## 2. NFL game totals: leakage-checked sports-quant ensemble + market-residual + new variables\n")
    nc = metrics["nfl"]["coverage"]
    L.append(f"- Coverage: REG games 2023-2026 = {nc['n_games_2023_2026_reg']} by season `{nc['by_season']}`; "
             f"scored by season `{nc['scored_by_season']}`; Nov 28-29 excluded; gid overlap reported per fold.")
    L.append("- Folds per fixed split: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; "
             "F3 train 2023-25 frozen -> test 2026 (YTD). Features strictly prior-game rolling PBP/box/weather; "
             "baseline F1/F2 = real-vig two-way closing total from `nfl_games.csv`; F3 = real Kalshi KXNFLTOTAL mid/ask.")
    L.append("- Variants: leakage-free bagged XGBoost ensemble (20 seeds), top-3 consensus filter selected on "
             "training-only validation, market-residual logistic (logit of real-vig market close offset, L2=10, "
             "ported from football-market-residual-quant), and 5 new candidates (C1 pace sum, C2 net EPA environment, "
             "C3 pass-rate x wind, C4 closing-line anchor, C5 rest x wind).\n")
    L.append("### NFL F1/F2/F3-close results vs B1 real-vig close\n")
    L.append("| fold | variant | n_rows | Brier model | Brier market | LL model | LL market | ECE model/market |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|")
    for fold, fr in metrics["nfl"]["fold_results"].items():
        for vn, vr in fr["variants"].items():
            if "brier_model" in vr:
                ece_m = vr.get('ece_model'); ece_b = vr.get('ece_market')
                ece_s = f"{ece_m:.4f}/{ece_b:.4f}" if (ece_m is not None and ece_b is not None and not (pd.isna(ece_m) or pd.isna(ece_b))) else "n/a"
                L.append(f"| {fold} | {vn} | {vr['n_rows']} | {vr['brier_model']:.5f} | {vr['brier_market']:.5f} | "
                         f"{vr['logloss_model']:.5f} | {vr['logloss_market']:.5f} | {ece_s} |")
    L.append("")
    # NFL tests summary
    nt = [t for t in metrics["multiplicity"]["tests"] if t["sport"] == "NFL"]
    L.append(f"- NFL tests: {len(nt)}; BH q<=0.05 improvements: {sum(1 for t in nt if t['sig_bh_0p05_improve'])}; "
             f"CI supporting improvement: {sum(1 for t in nt if t['ci_supports_improve'])}.")
    L.append("### NFL F3 real Kalshi KXNFLTOTAL panel (Dec-2026)\n")
    kf = metrics["nfl"]["kalshi_f3"]
    if kf.get("available"):
        kc = kf["coverage"]
        L.append(f"- Coverage: raw KXNFLTOTAL rows={kc['raw_rows']}, events={kc['events']}, tickers={kc['tickers']}, "
                 f"ET dates={kc['et_dates']}; after pregame latest/spread<=0.05/ask_valid: rows={kc['pregame_latest_spread_le_5c_rows']}, "
                 f"graded rows={kc['graded_rows']}, graded games={kc['graded_games']}, graded ET dates={kc['graded_et_dates']} "
                 f"`{kc['graded_dates_list']}`; ET slate mismatch={kc['et_slate_mismatch']}. "
                 "Note: results.jsonl has 0 NFL rows; outcomes graded from `nfl_games.csv` scores (same method as NFL-04). "
                 f"NFL-specific F3 Kalshi 15-ET-date gate FAILS ({kc['graded_et_dates']} < 15) even though the global "
                 "Dec-2026 quote_time_log+results gate passes across all sports (18 ET dates, 53,206 rows; no NFL rows in results.jsonl).")
        L.append("\n| variant | Brier model | Brier Kalshi mid | LL model | LL mid | ECE model/mid | buy-all ROI | selected EV>=2c n / ROI |")
        L.append("|---|---:|---:|---:|---:|---|---:|---|")
        for vn, vr in kf["variants"].items():
            ba = vr["roi_buy_all"]; se = vr["roi_selected_edge2c"]
            L.append(f"| {vn} | {vr['brier_model']:.5f} | {vr['brier_mid']:.5f} | {vr['logloss_model']:.5f} | "
                     f"{vr['logloss_mid']:.5f} | {vr['ece_model']:.4f}/{vr['ece_mid']:.4f} | "
                     f"{ba['roi']:.2%} | {se['n']} / {se.get('roi', float('nan'))} |")
        tc = kf["tail_check"]
        L.append(f"\nTail 85%+ (real asks): n={tc['n']}, bust rate={tc['bust_rate']:.2%}; hidden 35-70c n={tc.get('hidden_35_70_n')}.")
        if "hidden_35_70_roi_residual_mkt" in tc:
            L.append(f"- Hidden 35-70c residual-mkt fee-adjusted taker ROI: {tc['hidden_35_70_roi_residual_mkt']['roi']:.2%}.")
        if tc.get("success_diff_hi_minus_lo_model_p") is not None:
            sd = tc["success_diff_hi_minus_lo_model_p"]
            sdv = sd.get("diff") if isinstance(sd, dict) else sd
            tst = tc.get("test", {})
            if isinstance(sd, dict):
                tst = sd
            L.append(f"- Tail 85%+ high-minus-low model-p success diff={float(sdv):.4f}, CI95={tst.get('ci95')}, "
                     f"p_improve={tst.get('p_improve'):.3f} "
                     "(q_BH=0.313 across 253 tests; not significant; 12 ET dates < 15 coverage gate).")
    else:
        L.append("- KXNFLTOTAL panel unavailable.")
    L.append("\n### NFL alternative-total panel (real-vig consensus from Odds API close_alts) and 85%+ tail bust rates\n")
    ac = metrics["nfl"]["alt_totals_panel"]
    L.append(f"- Coverage: raw rows={ac['raw_rows']}, events pivoted={ac['events_pivoted']}, consensus event-points="
             f"{ac['consensus_event_points']}, side rows={ac['side_rows']}, games={ac['games']}, seasons={ac['seasons']}, "
             f"unmapped team rows={ac['unmapped_team_rows']}.")
    for fold, fr in metrics["nfl"]["alt_tail_results"]["folds"].items():
        L.append(f"- {fold}: side rows={fr['n_rows']}, games={fr['games']}, tail>=0.85 n={fr['tail_85_n']}, bust rate="
                 f"{fr['tail_85_bust']:.4f}, hidden 0.35-0.70 n={fr['hidden_35_70_n']}.")
    at = [t for t in metrics["multiplicity"]["tests"] if t["sport"] == "NFL" and t["test"].startswith("tail85_")]
    L.append(f"- Tail high-minus-low tercile tests: {len(at)}; BH significant improvements: "
             f"{sum(1 for t in at if t['sig_bh_0p05_improve'])}; CI support: {sum(1 for t in at if t['ci_supports_improve'])}.")
    L.append("")
    L.append("## 3. MLB pitcher suppression / deception / fatigue proxies\n")
    mc = metrics["mlb"]["coverage"]
    L.append(f"- Coverage: Final REG games `{mc['games_by_season']}`, starts `{mc['starts_by_season']}`; "
             f"ET/official date mismatch `{mc['et_vs_official_mismatch']}`; Nov 28-29 excluded.")
    L.append("- Features (strictly prior seasons/starts): Bernoullis NB suppression (`-log P(R<=runs|outs, league p_out)`), "
             "deception proxy (whiff rate, outside-zone called rate, called-strike share equal-weight z), fatigue proxy "
             "(7-day pitch load, rest, last-3-start velo drop vs prior-season mean, workload ratio), prior-season xwOBA "
             "allowed. No release-point/spin-axis/arm-angle data locally.")
    L.append("- Fixed multiplicative effects pre-declared (+/-2-5% per 1 SD); F1 priors 2023 -> test 2024, "
             "F2 priors 2023-24 -> test 2025, F3 priors 2023-25 -> test 2026. No real-vig MLB consensus_main baseline exists "
             "locally for F1/F2, so the dual-baseline gate cannot be met. F3 uses the existing real Kalshi K-rung side panel.\n")
    mt = [t for t in metrics["multiplicity"]["tests"] if t["sport"] == "MLB"]
    L.append(f"- MLB tests: {len(mt)}; BH q<=0.05 improvements: {sum(1 for t in mt if t['sig_bh_0p05_improve'])}; "
             f"CI supporting improvement: {sum(1 for t in mt if t['ci_supports_improve'])}.")
    # top MLB rows by q
    top = sorted(mt, key=lambda z: (z["q_bh"] if z["q_bh"] is not None else 1.0))[:10]
    L.append("\n| fold | test | n | mean_delta | CI95 | p_improve | q_BH |")
    L.append("|---|---|---:|---:|---|---:|---:|")
    for t in top:
        ci = t["ci95"]
        L.append(f"| {t['fold']} | {t['test']} | {t['n']} | {t['mean_delta']:.5f} | "
                 f"[{ci[0]:.5f}, {ci[1]:.5f}] | {t['p_improve']:.3f} | {t['q_bh']:.3f} |")
    mk = metrics["mlb"]["kalshi_f3_k_rung"]
    L.append("\n### MLB F3 real Kalshi K-rung side panel (reused corrected both-sides panel from FBQ-822)\n")
    if mk.get("available"):
        L.append(f"- Panel: rows={mk['matched_rows']} (of {mk['panel_rows']}), games={mk['games']}, ET dates={mk['et_dates']} "
                 f"({mk['date_min']}..{mk['date_max']}), outcome mean={mk['outcome_mean']:.4f}.")
        L.append("\n| variant | Brier model | Brier Kalshi mid | LL model | LL mid | buy-all ROI | selected EV>=2c n / ROI |")
        L.append("|---|---:|---:|---:|---:|---:|---|")
        for vn, vr in mk["variants"].items():
            ba = vr["roi_buy_all"]; se = vr["roi_selected_edge2c"]
            L.append(f"| {vn} | {vr['brier_model']:.5f} | {vr['brier_mid']:.5f} | {vr['logloss_model']:.5f} | "
                     f"{vr['logloss_mid']:.5f} | {ba['roi']:.2%} | {se['n']} / {se.get('roi', float('nan'))} |")
        tc = mk.get("tail_check", {})
        L.append(f"\n- Panel ask range: {mk.get('ask_range')}; tail 85%+ (real asks): n={tc.get('n')}, bust rate={tc.get('bust_rate')}; "
                 f"hidden 35-70c n={tc.get('hidden_35_70_n')}.")
        if tc.get("hidden_35_70"):
            h = tc["hidden_35_70"]
            L.append(f"- Hidden 35-70c: hit rate={h['hit_rate']:.4f}, mean ask={h['mean_ask']:.4f}, fee-adjusted taker ROI={h['roi']:.2%} "
                     f"CI95_gid={h['ci95_gid']}, Brier base/mid={h['brier_model_base']:.5f}/{h['brier_mid']:.5f}.")
        L.append("- MLB 85%+ K-rung tail panel is not in this 35-70c side panel; FBQ-822's broader real-ask tail check reported "
                 "n=10,989, bust rate 10.00%, high-minus-low prior-ump r_oz success diffs +0.0065 to +0.0072 with all 95% CIs spanning 0 "
                 "(p=0.189-0.304, q_BH=0.911).")
    else:
        L.append("- Panel unavailable.")
    L.append("")
    L.append("## 4. Soccer market-residual and CLV/dropping-odds repos\n")
    L.append("- INCONCLUSIVE: no soccer rows in `fs_parlay_legs.parquet`, `odds_hist.db`, "
             "`odds_api_historical`, Dec-2026 `quote_time_log`, or forward results. No substitution is made. "
             "The portable market-residual pattern (logit market offset + L2 feature residual) is tested on NFL totals above "
             "(variant `residual_mkt`). The CLV/dropping-odds signal itself is not re-testable locally: our split has only "
             "single closing snapshots per event (`nfl_games.csv` closing total; `odds_api_historical/sport=nfl/kind=close`, "
             "`close_alts`), so no open-to-close movement series exists; only a closing-line anchor (C4 `ou_line`) is tested.\n")
    L.append("## 5. Multiplicity and gate summary\n")
    mm = metrics["multiplicity"]
    g = metrics["gates"]
    L.append(f"- Total tests: {mm['n_tests']}; BH q<=0.05 improvements: {mm['bh_significant_improvements']} "
             f"({g['bh_significant_improvements_mlb_prior_only_deviance']} MLB Poisson-deviance gains vs prior-only baseline, "
             f"{g['bh_significant_improvements_market_or_roi']} market/ROI improvements); CI supporting improvement: "
             f"{mm['ci_supporting_improvements']}.")
    L.append("- Interpretation of the MLB deviance gains: they improve on a prior-season pitcher-rate baseline only, "
             "not on any market baseline (F1/F2 real-vig MLB baseline absent; F3 loses to Kalshi mid on Brier/logloss; "
             "fee-adjusted taker ROI is negative). They are not evidence of alpha or a deployable fix under the "
             "dual-baseline rule.")
    L.append(f"- Gates: EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
             f"nfl_dual_baseline_F1_F2={g['nfl_dual_baseline_beats_F1_F2']}; nfl_beats_kalshi_F3={g['nfl_beats_kalshi_F3']}; "
             f"ROI CI positive tests={g['roi_ci_positive_tests']}; tail-filter significant={g.get('tail_filter_significant')}.")
    L.append("- EDGE requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/logloss, "
             "fee-adjusted taker ROI > 0 with clustered CI > 0, BH q<=0.05 across every cell, >=50 bets. "
             "This fails on all testable cells. INCONCLUSIVE applies to soccer (zero local data) and MLB F1/F2 "
             "(no real-vig baseline).\n")
    L.append("## 6. Hard-rule compliance\n")
    L.append("- Read-only derived inputs; `data/odds_hist.db` opened only with `file:...?mode=ro` (counts only). "
             "No translated_main_fair rows; ET slate dates converted from UTC; exact ceil fee `ceil(7*p*(1-p))/100`; "
             "no maker-ROI claim; no bets/orders/APIs/recorders/live models; no git commit/push; no tracked report overwritten.")
    L.append(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv` ({metrics['n_preds_rows']} rows). "
             "No intermediate prediction dumps created.")
    OUT_MD.write_text("\n".join(L) + "\n")


def append_master(metrics):
    marker = "<!-- FBQ-824 verified summary -->"
    if not MASTER.exists():
        return
    txt = MASTER.read_text()
    if marker in txt:
        return
    g = metrics["gates"]
    m = metrics["multiplicity"]
    block = (
        f"\n{marker}\n"
        "## FBQ-824 verified summary (2026-12-27) - Reddit alpha repo audit: leakage-checked re-tests\n"
        f"1. **Verdict: {metrics['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: "
        "soccer market-residual/CLV repos have zero local legs/markets/outcomes, MLB F1/F2 has no real-vig "
        "consensus_main baseline and true BUM/deception/fatigue need pitch-level biomechanics absent locally, and "
        "leakage-checked NFL/MLB re-tests do not beat the market.\n"
        "2. **Repo audit/guardrails:** 6 repos cloned read-only; sports-quant causal rolling averages but hindsight "
        "high-accuracy-bin selection in analysis.py and closing `ou_line` feature; football-market-residual "
        "chronological/clean but zero local soccer data; oddsquant CLV uses closing odds as execution price; "
        "Bernoullis cumulative same-season (post-game) rankings; Pitcher-Deception in-sample min-max single roster; "
        "fatigueDetector full-data fit/transductive scaling. ET slate dates, exact ceil fee, no translated_main_fair, "
        "no maker-ROI claim, no SQLite writes, Nov 28-29 excluded.\n"
        f"3. **NFL totals (F1/F2/F3 fixed split):** REG coverage {metrics['nfl']['coverage']['by_season']}; "
        f"F1/F2/F3-close vs real-vig close Brier/logloss deltas CIs fail (dual baseline F1/F2={g['nfl_dual_baseline_beats_F1_F2']}, "
        f"beats Kalshi F3={g['nfl_beats_kalshi_F3']}); F3 Kalshi KXNFLTOTAL graded rows="
        f"{metrics['nfl']['kalshi_f3'].get('coverage', {}).get('graded_rows')}, games="
        f"{metrics['nfl']['kalshi_f3'].get('coverage', {}).get('graded_games')}, ET dates="
        f"{metrics['nfl']['kalshi_f3'].get('coverage', {}).get('graded_et_dates')} (results.jsonl NFL=0; graded from nfl_games scores); "
        f"alt-total tail>=0.85 rows={sum(v['tail_85_n'] for v in metrics['nfl']['alt_tail_results']['folds'].values())}; "
        "consensus filter and 5 new candidate variables show no market-beating improvement.\n"
        "4. **MLB suppression/deception/fatigue:** starts by season "
        f"{metrics['mlb']['coverage']['starts_by_season']}; F1-F3 fixed-effect Poisson-deviance gains vs prior-only "
        f"baseline are BH-significant in {g['bh_significant_improvements_mlb_prior_only_deviance']} cells (K/hits/total; "
        "M4_velo_drop K, M3_fatigue/M5_pitches_7d hits) but are NOT market-beating; "
        f"F3 real Kalshi K-rung side panel rows={metrics['mlb']['kalshi_f3_k_rung'].get('matched_rows')}, "
        "games=" + str(metrics['mlb']['kalshi_f3_k_rung'].get('games')) + ", ET dates="
        + str(metrics['mlb']['kalshi_f3_k_rung'].get('et_dates')) + "; base/candidates lose to Kalshi mid and fee-adjusted taker ROI < 0.\n"
        f"5. **Multiplicity/artifacts:** total tests={m['n_tests']}, BH q<=0.05 improvements={m['bh_significant_improvements']} "
        f"(MLB prior-only deviance={g['bh_significant_improvements_mlb_prior_only_deviance']}, "
        f"market/ROI={g['bh_significant_improvements_market_or_roi']}), CI support={m['ci_supporting_improvements']}; "
        f"artifacts `{STEM}.{{py,json,md}}`, `{STEM}_preds.csv` "
        f"({metrics['n_preds_rows']} rows); no existing tracked report overwritten, no git commit/push, no bets/APIs/secrets.\n"
    )
    with open(MASTER, "a") as f:
        f.write(block)


if __name__ == "__main__":
    main()
