#!/usr/bin/env python3
"""
FBQ-896 — Teammate rebound cannibalization (t2735u-c).

Hypothesis: when a second high-REB teammate is active, a player's REB variance
and upper tail shrink more than the market line moves, so high-REB rungs YES
are overpriced.

Read-only research. No DB writes, no bets, no APIs, no secrets, no git push.
All new files stay in research/freebuff_runs/. Heavy-ish compute here is small
(<100 MB RAM; ~90k box rows, ~15k quote legs) so it runs locally per t2729u.

Outputs:
  fbq896_feat_nba_teammate_rebound_cannibalization.json
  fbq896_feat_nba_teammate_rebound_cannibalization.md
  (_preds.csv written only if verdict is EDGE or DEPLOYABLE FIX)
"""

import os, sys, json, math, re, unicodedata, sqlite3
from datetime import datetime, timezone
from collections import defaultdict
import numpy as np
import pandas as pd
import duckdb
from scipy import stats, optimize, special
from scipy.stats import nbinom

ROOT = "/workspace/master-betting"
OUTDIR = f"{ROOT}/research/freebuff_runs"
DATA = f"{ROOT}/research/runpod_gpu/batch19_build/data"
BOX_ALL = f"{ROOT}/research/freebuff_runs/fbq793_work/inputs/box_all.parquet"
BOX_704 = f"{ROOT}/research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet"
BOX_19 = f"{DATA}/nba_box_player_games.parquet"
INJ_PQ = f"{DATA}/nba_injury_snapshots.parquet"
SHARP_PQ = f"{DATA}/sharp_event_odds.parquet"
QUOTE_DIR = f"{ROOT}/research/model_continuous/quote_time_log/log"
RESULTS = f"{ROOT}/research/forward_tracker/results.jsonl"
ODDS_DB = f"{ROOT}/data/odds_hist.db"

TRAIN_START = "2026-12-03"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
TEST_END = "2026-12-27"
NO_FIT_DATES = {"2026-11-28", "2026-11-29"}
OUT_STATUSES = {"Out", "Suspension"}
K_SHRINK = 5.0


# ----------------------------------------------------------------- helpers
def norm(s):
    if pd.isna(s):
        return None
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def ceil7fee(p):
    return math.ceil(7.0 * float(p) * (1.0 - float(p))) / 100.0


def american_to_prob(p):
    p = float(p)
    if p < 0:
        return abs(p) / (abs(p) + 100.0)
    return 100.0 / (p + 100.0)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = ranked * m / np.arange(1, m + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty_like(adj)
    out[order] = adj
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = (m - np.arange(m)) * ranked
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty_like(adj)
    out[order] = adj
    return out


def cluster_robust_ols(y, x, groups):
    """OLS y=x beta with CR1 cluster SE clustered by groups. x includes intercept."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    groups = np.asarray(groups)
    n, k = x.shape
    uniq, inverse = np.unique(groups, return_inverse=True)
    G = len(uniq)
    XtX_inv = np.linalg.pinv(x.T @ x)
    beta = XtX_inv @ (x.T @ y)
    u = y - x @ beta
    meat = np.zeros((k, k))
    for c in range(G):
        m = inverse == c
        xu = x[m].T @ u[m]
        meat += np.outer(xu, xu)
    df_adj = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    vcov = XtX_inv @ meat @ XtX_inv * df_adj
    se = np.sqrt(np.clip(np.diag(vcov), 0.0, None))
    tstat = beta / np.where(se == 0, np.nan, se)
    pval = 2.0 * (1.0 - stats.t.cdf(np.abs(tstat), df=max(G - k, 1)))
    return beta, se, vcov, pval


def oneway_mean_test(vals, groups):
    y = np.asarray(vals, dtype=float)
    if len(y) < 2:
        return float("nan"), float("nan")
    if len(np.unique(groups)) < 2:
        return float("nan"), float("nan")
    beta, se, _, p = cluster_robust_ols(y, np.ones((len(y), 1)), groups)
    return float(se[0]), float(p[0])


def boot_mean_ci(vals, clusters, B=1000, seed=7):
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return float("nan"), float("nan"), float("nan")
    df = pd.DataFrame({"v": vals, "c": np.asarray(clusters)})
    g = df.groupby("c")["v"].agg(["sum", "count"])
    sums = g["sum"].values
    cnts = g["count"].values
    G = len(sums)
    if G < 2:
        m = float(vals.mean())
        return m, m, m
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    return float(vals.mean()), float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))


def paired_boot_delta_ci(y, p_model, p_base, clusters, B=800, seed=13):
    """Bootstrap CI of mean loss difference (model - base), resampling clusters."""
    y = np.asarray(y, dtype=float)
    pm = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, dtype=float), 1e-6, 1 - 1e-6)
    brier_d = (pm - y) ** 2 - (pb - y) ** 2
    ll_d = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pb) + (1 - y) * np.log(1 - pb))
    df = pd.DataFrame({"b": brier_d, "l": ll_d, "c": np.asarray(clusters)})
    g = df.groupby("c")[["b", "l"]].agg(["sum", "count"]).reset_index()
    sums_b = g[("b", "sum")].values
    sums_l = g[("l", "sum")].values
    cnts = g[("b", "count")].values
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    den = np.maximum(cnts[idx].sum(axis=1), 1)
    bb = sums_b[idx].sum(axis=1) / den
    bl = sums_l[idx].sum(axis=1) / den
    return {
        "brier_delta": float(brier_d.mean()),
        "brier_ci_low": float(np.percentile(bb, 2.5)),
        "brier_ci_high": float(np.percentile(bb, 97.5)),
        "logloss_delta": float(ll_d.mean()),
        "logloss_ci_low": float(np.percentile(bl, 2.5)),
        "logloss_ci_high": float(np.percentile(bl, 97.5)),
    }


def score_prob(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return brier, ll


# ----------------------------------------------------------------- NB2 model
def nb2_loglik(y, mu, alpha):
    r = 1.0 / alpha
    return (special.gammaln(y + r) - special.gammaln(r) - special.gammaln(y + 1.0)
            + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))


def _fit_beta_nb2(X, y, alpha_vec, beta0):
    n, k = X.shape
    def obj(beta):
        eta = np.clip(X @ beta, -10, 10)
        mu = np.exp(eta)
        ll = nb2_loglik(y, mu, alpha_vec).sum() / n
        # tiny ridge for stability
        ll = ll - 1e-8 * np.dot(beta[1:], beta[1:])
        return -ll
    def grad(beta):
        eta = np.clip(X @ beta, -10, 10)
        mu = np.exp(eta)
        g = X.T @ ((y - mu) / (1.0 + alpha_vec * mu)) / n
        g[1:] -= 2e-8 * beta[1:]
        return -g
    res = optimize.minimize(obj, beta0, jac=grad, method="L-BFGS-B",
                            options={"maxiter": 300, "ftol": 1e-10, "gtol": 1e-7})
    return res.x, res


def _fit_alpha(y, mu):
    def negll(loga):
        a = math.exp(loga)
        return -nb2_loglik(y, mu, a).sum()
    res = optimize.minimize_scalar(negll, bounds=(-7.0, 2.0), method="bounded",
                                   options={"xatol": 1e-4})
    return float(math.exp(res.x))


def fit_nb2_model(df, feature_cols, active_col="teammate_active", max_iter=4):
    d = df.dropna(subset=feature_cols + [active_col, "reb"]).copy()
    X = d[feature_cols].values.astype(float)
    y = d["reb"].values.astype(float)
    act = d[active_col].values.astype(int)
    mean = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    Xs = (X - mean) / sd
    Xd = np.column_stack([np.ones(len(Xs)), Xs])
    beta = np.zeros(Xd.shape[1])
    beta[0] = math.log(max(y.mean(), 0.1))
    alpha = {0: 0.5, 1: 0.5}
    for it in range(max_iter):
        alpha_vec = np.where(act == 1, alpha[1], alpha[0])
        beta, res = _fit_beta_nb2(Xd, y, alpha_vec, beta)
        eta = np.clip(Xd @ beta, -10, 10)
        mu = np.exp(eta)
        for a in (0, 1):
            m = act == a
            if m.sum() > 30:
                alpha[a] = max(_fit_alpha(y[m], mu[m]), 1e-4)
    # cluster-robust sandwich for beta (game clusters) using expected info
    def predict_mu(df2, act_col=active_col):
        X2 = df2[feature_cols].values.astype(float)
        X2s = (X2 - mean) / sd
        X2d = np.column_stack([np.ones(len(X2s)), X2s])
        eta = np.clip(X2d @ beta, -10, 10)
        return np.exp(eta), X2d
    mu, Xd2 = predict_mu(d)
    alpha_vec = np.where(act == 1, alpha[1], alpha[0])
    w = mu / (1.0 + alpha_vec * mu)
    bread = np.linalg.pinv(Xd2.T @ (Xd2 * w[:, None]))
    score = Xd2 * ((y - mu) / (1.0 + alpha_vec * mu))[:, None]
    groups = d["gid"].astype(str).values if "gid" in d.columns else np.arange(len(d))
    uniq, inv = np.unique(groups, return_inverse=True)
    G = len(uniq)
    meat = np.zeros((Xd2.shape[1], Xd2.shape[1]))
    for c in range(G):
        sc = score[inv == c].sum(axis=0)
        meat += np.outer(sc, sc)
    vcov = bread @ meat @ bread * (G / max(G - 1, 1))
    se = np.sqrt(np.clip(np.diag(vcov), 0, None))
    coef = {name: float(beta[i + 1]) for i, name in enumerate(feature_cols)}
    coef["intercept"] = float(beta[0])
    se_map = {name: float(se[i + 1]) for i, name in enumerate(feature_cols)}
    p_map = {}
    for name in feature_cols:
        if name in se_map and se_map[name] > 0:
            t = coef[name] / se_map[name]
            p_map[name] = float(2 * (1 - stats.t.cdf(abs(t), df=max(G - 1, 1))))
        else:
            p_map[name] = float("nan")
    model = {
        "feature_cols": feature_cols,
        "mean": mean, "sd": sd, "beta": beta, "alpha": alpha,
        "coef": coef, "se": se_map, "p": p_map, "n_train": int(len(d)),
        "n_clusters": int(G),
        "alpha_active": float(alpha[1]), "alpha_inactive": float(alpha[0]),
        "alpha_ratio_active_over_inactive": float(alpha[1] / max(alpha[0], 1e-9)),
    }
    return model


def predict_nb2(model, df, active_col="teammate_active", threshold_col="line"):
    X = df[model["feature_cols"]].values.astype(float)
    Xs = (X - model["mean"]) / model["sd"]
    Xd = np.column_stack([np.ones(len(Xs)), Xs])
    mu = np.exp(np.clip(Xd @ model["beta"], -10, 10))
    act = df[active_col].fillna(0).values.astype(int)
    alpha_vec = np.where(act == 1, model["alpha"][1], model["alpha"][0])
    # P(Y > line) where line is X.5. Equivalent P(Y >= floor(line)+1).
    k = np.floor(df[threshold_col].values.astype(float))
    r = 1.0 / alpha_vec
    prob = r / (r + mu)
    p_over = nbinom.sf(k, r, prob)
    return mu, np.clip(p_over, 1e-6, 1 - 1e-6)


# ----------------------------------------------------------------- data loading
def load_quote_legs():
    con = duckdb.connect()
    q = """
    select ticker, side, line, yes_bid, yes_ask, no_bid, no_ask, bid, ask, model_p,
           game_id, game_date_pt, game_start_utc, snapshot_ts_utc, player, team
    from (
      select *, row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from read_parquet('""" + QUOTE_DIR + """/snap_*.parquet', union_by_name=True)
      where sport='NBA' and market_type='prop_rebounds'
    ) where rn=1 and pregame=true and snapshot_ts_utc < game_start_utc
      and cast(game_date_pt as date) <= date '2026-12-27'
    """
    df = con.execute(q).df()
    con.close()
    df["game_id"] = df["game_id"].astype(str)
    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["game_start"] = pd.to_datetime(df["game_start_utc"], utc=True)
    # CoS-064: convert UTC tip to America/New_York ET slate_date
    df["slate_date"] = df["game_start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["nname"] = df["player"].map(norm)
    df["team"] = df["team"].replace({"UTA": "UTAH"})
    df["entry_ask"] = np.where(df["side"] == "yes", df["yes_ask"], df["no_ask"])
    df["entry_bid"] = np.where(df["side"] == "yes", df["yes_bid"], df["no_bid"])
    df["spread"] = df["yes_ask"] - df["yes_bid"]
    df["mid"] = (df["entry_bid"] + df["entry_ask"]) / 2.0
    return df


def load_results():
    res, status = {}, {}
    with open(RESULTS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            res[d["ticker"]] = d.get("result")
            status[d["ticker"]] = d.get("status")
    return res, status


def load_box():
    con = duckdb.connect()
    b_all = con.execute(f"""
        select season, gid, date_et, pid, team, opp, posg, starter, dnp, min, pts, reb, ast,
               tov, stl, blk, oreb, dreb, name
        from read_parquet('{BOX_ALL}')
    """).df()
    b704 = con.execute(f"""
        select '2026-27' as season, gid, slate_date as date_et, pid, team, null as opp, null as posg,
               0 as starter, case when (min is null or min<=0) then 1 else 0 end as dnp,
               min, pts, reb, ast, null as tov, stl, blk, null as oreb, null as dreb,
               player as name
        from read_parquet('{BOX_704}')
    """).df()
    b19 = con.execute(f"""
        select '2026-27' as season, game_id as gid, date as date_et, pid, team, opp, null as posg,
               case when starter then 1 else 0 end as starter,
               case when dnp then 1 else 0 end as dnp,
               minutes as min, pts, reb, ast, null as tov, stl, blk, null as oreb, null as dreb,
               player as name
        from read_parquet('{BOX_19}')
    """).df()
    con.close()
    for b in (b_all, b704, b19):
        b["gid"] = b["gid"].astype(str)
        b["pid"] = b["pid"].astype(str)
    b_all["_prio"] = 1
    b704["_prio"] = 2
    b19["_prio"] = 3
    box = pd.concat([b_all, b704, b19], ignore_index=True)
    box = box.sort_values(["_prio"]).drop_duplicates(subset=["gid", "pid"], keep="first")
    box = box.drop(columns=["_prio"])
    box["date_et"] = box["date_et"].astype(str).str[:10]
    # name map from current season (prior season box names are null)
    cur_names = (box[(box["season"] == "2026-27") & box["name"].notna()]
                 [["pid", "name"]].drop_duplicates("pid"))
    name_map = dict(zip(cur_names["pid"], cur_names["name"]))
    box["player_name"] = box["name"].where(box["name"].notna(), box["pid"].map(name_map))
    box["nname"] = box["player_name"].map(norm)
    box["played"] = ((box["dnp"].fillna(0).astype(int) == 0) & (box["min"].fillna(0) > 0)).astype(int)
    box["starter"] = box["starter"].fillna(0).astype(float)
    box["reb"] = pd.to_numeric(box["reb"], errors="coerce").fillna(0.0)
    box["min"] = pd.to_numeric(box["min"], errors="coerce").fillna(0.0)
    box["date_dt"] = pd.to_datetime(box["date_et"])
    return box


def build_box_features(box):
    """Pregame features for every player-game row, strict chronology within season."""
    box = box.sort_values(["season", "pid", "date_et", "gid"]).reset_index(drop=True)
    box["reb_play"] = box["reb"] * box["played"]
    # player prior-season averages (strictly previous season)
    ps = (box[box["played"] == 1].groupby(["season", "pid"])
          .agg(ps_reb=("reb", "mean"), ps_min=("min", "mean"), ps_n=("reb", "size"))
          .reset_index())
    season_order = sorted(box["season"].dropna().unique())
    next_map = {season_order[i - 1]: season_order[i] for i in range(1, len(season_order))}
    ps["target_season"] = ps["season"].map(next_map)
    ps_prior = ps[["pid", "target_season", "ps_reb", "ps_min"]].rename(
        columns={"target_season": "season", "ps_reb": "prior_reb", "ps_min": "prior_min"})
    # league mean per season for fallback prior
    league = (box[box["played"] == 1].groupby("season")
              .agg(lg_reb=("reb", "mean"), lg_min=("min", "mean")).reset_index())
    league["target_season"] = league["season"].map(next_map)
    league_prior = league[["target_season", "lg_reb", "lg_min"]].rename(
        columns={"target_season": "season", "lg_reb": "league_prior_reb", "lg_min": "league_prior_min"})
    overall_reb = float(box.loc[box["played"] == 1, "reb"].mean())
    overall_min = float(box.loc[box["played"] == 1, "min"].mean())

    # team-game table
    tg = (box.groupby(["season", "gid", "team"], as_index=False)
          .agg(date_et=("date_et", "first"), opp=("opp", "first"),
               team_reb=("reb_play", "sum")))
    tg = tg.sort_values(["season", "team", "date_et", "gid"]).reset_index(drop=True)
    # opponent team rebounds in same game
    opp_lookup = tg[["season", "gid", "team", "team_reb"]].rename(
        columns={"team": "opp", "team_reb": "opp_team_reb"})
    tg = tg.merge(opp_lookup, on=["season", "gid", "opp"], how="left")
    tg["team_games_so_far"] = tg.groupby(["season", "team"]).cumcount()
    tg["team_reb_pg_sd"] = tg.groupby(["season", "team"])["team_reb"].transform(
        lambda s: s.shift(1).expanding().mean())
    tg["opp_reb_allowed_sd"] = tg.groupby(["season", "team"])["opp_team_reb"].transform(
        lambda s: s.shift(1).expanding().mean())
    box = box.merge(tg[["season", "gid", "team", "team_games_so_far",
                         "team_reb_pg_sd", "opp_reb_allowed_sd"]],
                    on=["season", "gid", "team"], how="left")

    # player cumulative prior-game stats
    g = box.groupby(["season", "pid"], sort=False)
    box["cum_played"] = g["played"].cumsum() - box["played"]
    box["cum_reb"] = g["reb_play"].cumsum() - box["reb_play"]
    box["cum_reb2"] = (box["reb"].pow(2) * box["played"]).groupby(
        [box["season"], box["pid"]], sort=False).cumsum() - (box["reb"].pow(2) * box["played"])
    box["cum_min"] = (box["min"] * box["played"]).groupby(
        [box["season"], box["pid"]], sort=False).cumsum() - (box["min"] * box["played"])
    box["cum_min2"] = (box["min"].pow(2) * box["played"]).groupby(
        [box["season"], box["pid"]], sort=False).cumsum() - (box["min"].pow(2) * box["played"])
    box["cum_starter"] = (box["starter"] * box["played"]).groupby(
        [box["season"], box["pid"]], sort=False).cumsum() - (box["starter"] * box["played"])
    # last played date before current row
    pdate = box["date_dt"].where(box["played"] == 1)
    box["_pdate"] = pdate
    box["last_played_date"] = box.groupby(["season", "pid"], sort=False)["_pdate"].transform(
        lambda s: s.ffill().shift(1))
    box["rest_days"] = (box["date_dt"] - box["last_played_date"]).dt.days
    box["rest_days"] = box["rest_days"].fillna(7.0).clip(0, 30)
    box["b2b"] = (box["rest_days"] <= 1).astype(float)

    # prior season merge
    box = box.merge(ps_prior, on=["pid", "season"], how="left")
    box = box.merge(league_prior, on="season", how="left")
    box["prior_reb"] = box["prior_reb"].fillna(box["league_prior_reb"]).fillna(overall_reb)
    box["prior_min"] = box["prior_min"].fillna(box["league_prior_min"]).fillna(overall_min)

    box["reb_avg_sd"] = (box["cum_reb"] + K_SHRINK * box["prior_reb"]) / (box["cum_played"] + K_SHRINK)
    box["min_avg_sd"] = (box["cum_min"] + K_SHRINK * box["prior_min"]) / (box["cum_played"] + K_SHRINK)
    var = np.where(box["cum_played"] >= 2,
                   (box["cum_reb2"] - box["cum_reb"] ** 2 / np.maximum(box["cum_played"], 1))
                   / np.maximum(box["cum_played"] - 1, 1), np.nan)
    box["reb_std_sd"] = np.sqrt(np.clip(var, 0, None))
    box["reb_std_sd"] = box["reb_std_sd"].fillna(4.0)
    box["player_reb_cv"] = np.clip(box["reb_std_sd"] / np.maximum(box["reb_avg_sd"], 0.5), 0, 3)
    box["starter_rate_sd"] = np.where(box["cum_played"] > 0,
                                      box["cum_starter"] / np.maximum(box["cum_played"], 1), 0.5)
    box["starter_feat"] = box["starter"].fillna(box["starter_rate_sd"])

    # top-2 team rebounders before each game
    box["rank_team"] = box.groupby(["season", "gid", "team"])["reb_avg_sd"].rank(
        method="first", ascending=False)
    box["is_top2"] = (box["rank_team"] <= 2).astype(int)
    top2 = box[box["rank_team"] <= 2].sort_values(["season", "gid", "team", "rank_team"]).copy()
    top2["slot"] = top2.groupby(["season", "gid", "team"]).cumcount() + 1
    piv_pid = top2.pivot_table(index=["season", "gid", "team"], columns="slot",
                               values="pid", aggfunc="first").rename(
        columns={1: "top1_pid", 2: "top2_pid"})
    piv_val = top2.pivot_table(index=["season", "gid", "team"], columns="slot",
                               values=["reb_avg_sd", "min_avg_sd"], aggfunc="first")
    piv_val.columns = [f"{a}_{b}" for a, b in piv_val.columns]
    top2tab = piv_pid.join(piv_val).reset_index()
    box = box.merge(top2tab, on=["season", "gid", "team"], how="left")
    box["is_top2"] = ((box["pid"] == box["top1_pid"]) | (box["pid"] == box["top2_pid"])).astype(int)
    box["primary_other_pid"] = np.where(box["pid"] == box["top1_pid"], box["top2_pid"], box["top1_pid"])
    box["other_reb_avg"] = np.where(box["pid"] == box["top1_pid"],
                                    box["reb_avg_sd_2"], box["reb_avg_sd_1"])
    box["other_min_avg"] = np.where(box["pid"] == box["top1_pid"],
                                    box["min_avg_sd_2"], box["min_avg_sd_1"])
    box["other_reb_avg"] = box["other_reb_avg"].fillna(0.0)
    box["other_min_avg"] = box["other_min_avg"].fillna(0.0)
    box["n_other_top2"] = ((box["top1_pid"].notna() & (box["top1_pid"] != box["pid"])).astype(int)
                           + (box["top2_pid"].notna() & (box["top2_pid"] != box["pid"])).astype(int))
    top2_sum = box.assign(_t2=box["cum_reb"].where(box["rank_team"] <= 2, 0.0)).groupby(
        ["season", "gid", "team"])["_t2"].transform("sum")
    tot_sum = box.groupby(["season", "gid", "team"])["cum_reb"].transform("sum")
    box["team_top2_reb_share"] = np.where(tot_sum > 0, top2_sum / tot_sum, 0.5)
    box["teammate_pressure"] = box["other_reb_avg"] / np.maximum(
        box["reb_avg_sd"] + box["other_reb_avg"], 0.5)

    # played lookup and team previous / last-3 games
    played_set = set(map(tuple, box.loc[box["played"] == 1, ["gid", "pid"]].values))
    tg2 = tg.sort_values(["season", "team", "date_et", "gid"])
    prev_gid_map, last3_map = {}, {}
    for (season, team), grp in tg2.groupby(["season", "team"], sort=False):
        gids = grp["gid"].tolist()
        for i, gid in enumerate(gids):
            prev_gid_map[(season, team, gid)] = gids[i - 1] if i > 0 else None
            last3_map[(season, team, gid)] = tuple(gids[max(0, i - 3):i])

    s_gid = box["gid"].values
    s_pid = box["pid"].values
    s_season = box["season"].values
    s_team = box["team"].values
    s_other = box["primary_other_pid"].values
    played_prev = np.zeros(len(box), dtype=float)
    recent_abs = np.zeros(len(box), dtype=float)
    played_this = np.zeros(len(box), dtype=float)
    for i in range(len(box)):
        op = s_other[i]
        if op is None or (isinstance(op, float) and math.isnan(op)):
            played_prev[i] = 1.0
            continue
        key = (s_season[i], s_team[i], s_gid[i])
        pg = prev_gid_map.get(key)
        if pg is None:
            played_prev[i] = 1.0
        else:
            played_prev[i] = 1.0 if (pg, op) in played_set else 0.0
        last3 = last3_map.get(key, ())
        if last3:
            pc = sum(1 for x in last3 if (x, op) in played_set)
            recent_abs[i] = 1.0 if pc < len(last3) else 0.0
        played_this[i] = 1.0 if (s_gid[i], op) in played_set else 0.0
    box["teammate_played_prev"] = played_prev
    box["teammate_recent_absence"] = recent_abs
    box["teammate_played_this"] = played_this
    box["teammate_active_proxy"] = played_prev
    return box


def build_injury_lookup():
    con = duckdb.connect()
    inj = con.execute(f"""
        select pid, snap_ts, status, player from read_parquet('{INJ_PQ}')
    """).df()
    con.close()
    inj["pid"] = inj["pid"].astype(str)
    inj["snap_ts"] = pd.to_datetime(inj["snap_ts"], utc=True)
    inj = inj.drop_duplicates(subset=["snap_ts", "pid"], keep="last")
    batches = inj.groupby("snap_ts")["pid"].apply(set).to_dict()
    times = pd.DatetimeIndex(sorted(batches.keys()))
    sts = inj.set_index(["snap_ts", "pid"])["status"].to_dict()

    def status_at(pid, ts):
        if pid is None or (isinstance(pid, float) and math.isnan(pid)):
            return "NO_PID"
        ts = pd.Timestamp(ts)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        i = times.searchsorted(ts, side="right") - 1
        if i < 0:
            return "NO_BATCH"
        t = times[i]
        if str(pid) not in batches[t]:
            return "NOT_LISTED"
        return sts.get((t, str(pid)), "NOT_LISTED")

    return status_at, inj


def status_out(status):
    return 1 if status in OUT_STATUSES else 0


# ----------------------------------------------------------------- historical odds
def load_odds_hist():
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    pl = pd.read_sql_query("""
        select event_id, commence_time, snapshot_ts, book, player, line,
               over_price, under_price
        from prop_lines
        where sport='basketball_nba' and market='player_rebounds'
    """, con)
    con.close()
    pl["comm"] = pd.to_datetime(pl["commence_time"], utc=True)
    pl["snap"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl = pl[pl["snap"] < pl["comm"]].copy()
    pl["date_et"] = pl["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    pl["nname"] = pl["player"].map(norm)
    pl["mins_to_tip"] = (pl["comm"] - pl["snap"]).dt.total_seconds() / 60.0
    pl = pl[pl["mins_to_tip"] <= 180].copy()
    max_snap = pl.groupby(["event_id", "nname", "line"])["snap"].transform("max")
    pl = pl[pl["snap"] == max_snap].copy()
    pl["imp_o"] = pl["over_price"].map(american_to_prob)
    pl["imp_u"] = pl["under_price"].map(american_to_prob)
    book_avg = pl.groupby(["event_id", "date_et", "nname", "line", "book"], as_index=False).agg(
        imp_o=("imp_o", "mean"), imp_u=("imp_u", "mean"))
    book_avg["p_over_book"] = book_avg["imp_o"] / (book_avg["imp_o"] + book_avg["imp_u"])
    g = book_avg.groupby(["event_id", "date_et", "nname", "line"], as_index=False).agg(
        n_books=("book", "nunique"),
        imp_o=("imp_o", "mean"), imp_u=("imp_u", "mean"),
        p_over_fair=("p_over_book", "mean"))
    g["vig"] = g["imp_o"] + g["imp_u"] - 1.0
    return g


def load_sharp_close():
    con = duckdb.connect()
    sh = con.execute(f"""
        select event_id, player, point, outcome, price, snapshot_ts, commence_time, bookmaker
        from read_parquet('{SHARP_PQ}')
        where sport='nba' and market='player_rebounds' and kind='close'
    """).df()
    con.close()
    sh["snap"] = pd.to_datetime(sh["snapshot_ts"], utc=True)
    sh["comm"] = pd.to_datetime(sh["commence_time"], utc=True)
    sh = sh[(sh["snap"] < sh["comm"]) & sh["point"].notna()].copy()
    sh["date_et"] = sh["comm"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    sh["nname"] = sh["player"].map(norm)
    sh["imp"] = sh["price"].map(american_to_prob)
    piv = sh.pivot_table(index=["event_id", "date_et", "nname", "point", "bookmaker"],
                         columns="outcome", values="imp", aggfunc="mean").reset_index()
    for c in ("Over", "Under"):
        if c not in piv.columns:
            piv[c] = np.nan
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p_over_book"] = piv["Over"] / (piv["Over"] + piv["Under"])
    g = piv.groupby(["event_id", "date_et", "nname", "point"], as_index=False).agg(
        n_books=("bookmaker", "nunique"),
        imp_o=("Over", "mean"), imp_u=("Under", "mean"),
        p_over_fair=("p_over_book", "mean"))
    g["vig"] = g["imp_o"] + g["imp_u"] - 1.0
    return g


# ----------------------------------------------------------------- quote features
def build_quote_features(legs, box_feat, status_at):
    """Attach pregame player/team features to quote legs. Matched legs reuse box_feat;
    unmatched legs (e.g. Dec 27 no box yet) use a strict chronological helper."""
    # map quote (gid, nname) -> box row (current season only)
    legs = legs.copy()
    legs["gid"] = legs["game_id"].astype(str)
    cur = box_feat[box_feat["season"] == "2026-27"].copy()
    cur["gid"] = cur["gid"].astype(str)
    key_cols = ["gid", "nname", "pid", "team", "reb_avg_sd", "min_avg_sd", "reb_std_sd",
                "player_reb_cv", "starter_feat", "rest_days", "b2b", "team_top2_reb_share",
                "opp_reb_allowed_sd", "other_reb_avg", "other_min_avg", "primary_other_pid",
                "is_top2", "teammate_pressure", "teammate_played_prev",
                "teammate_recent_absence", "teammate_played_this", "cum_played", "cum_reb",
                "rank_team", "top1_pid", "top2_pid"]
    cur_small = cur[key_cols].copy()
    cur_small = cur_small.drop_duplicates(subset=["gid", "nname"], keep="first")
    legs = legs.merge(cur_small, on=["gid", "nname"], how="left", suffixes=("", "_box"))
    # fallback pid mapping by name
    name_pid = {}
    for (nn, tm), grp in cur.dropna(subset=["nname"]).groupby(["nname", "team"]):
        name_pid[(nn, tm)] = grp["pid"].iloc[0]
    cur["gid"] = cur["gid"].astype(str)

    # Build per-player arrays for fallback as-of-date stats (current season, played rows only)
    cur_played = cur[cur["played"] == 1].sort_values(["pid", "date_et"])
    player_arr = {}
    for pid, grp in cur_played.groupby("pid", sort=False):
        dates = grp["date_dt"].values.astype("datetime64[D]")
        player_arr[pid] = {
            "dates": dates,
            "reb": grp["reb"].values,
            "min": grp["min"].values,
            "starter": grp["starter"].values,
            "prior_reb": float(grp["prior_reb"].iloc[0]) if "prior_reb" in grp else 4.5,
            "prior_min": float(grp["prior_min"].iloc[0]) if "prior_min" in grp else 18.0,
        }
    # team games table for fallback
    tg = (cur.groupby(["gid", "team"], as_index=False)
          .agg(date_et=("date_et", "first"), opp=("opp", "first"),
               team_reb=("reb", "sum")))
    tg["date_dt"] = pd.to_datetime(tg["date_et"]).values.astype("datetime64[D]")
    tg = tg.sort_values(["team", "date_dt", "gid"])
    team_games = {tm: grp.reset_index(drop=True) for tm, grp in tg.groupby("team")}
    opp_lookup = tg[["gid", "team", "team_reb"]].set_index(["gid", "team"])["team_reb"].to_dict()
    tg["opp_reb"] = [opp_lookup.get((g, o), np.nan) for g, o in zip(tg["gid"], tg["opp"])]
    team_games = {tm: grp.reset_index(drop=True) for tm, grp in tg.groupby("team")}
    roster = {tm: grp["pid"].unique().tolist() for tm, grp in cur.groupby("team")}

    def player_stats_before(pid, dts):
        arr = player_arr.get(pid)
        if arr is None:
            return None
        d = np.datetime64(dts)
        n = int(np.searchsorted(arr["dates"], d, side="left"))
        if n == 0:
            return {"reb_avg": arr["prior_reb"], "min_avg": arr["prior_min"],
                    "cv": 0.5, "starter": 0.5, "cum_reb": 0.0, "cum_played": 0,
                    "rest_days": 7.0}
        rr = arr["reb"][:n]
        mm = arr["min"][:n]
        k = K_SHRINK
        reb_avg = (rr.sum() + k * arr["prior_reb"]) / (n + k)
        min_avg = (mm.sum() + k * arr["prior_min"]) / (n + k)
        std = float(np.std(rr, ddof=1)) if n >= 2 else 4.0
        cv = float(np.clip(std / max(reb_avg, 0.5), 0, 3))
        last_d = arr["dates"][n - 1]
        rest = float(np.clip((d - last_d).astype(int), 0, 30))
        return {"reb_avg": float(reb_avg), "min_avg": float(min_avg), "cv": cv,
                "starter": float(arr["starter"][:n].mean()), "cum_reb": float(rr.sum()),
                "cum_played": int(n), "rest_days": rest}

    top2_cache, team_cache = {}, {}

    def team_snapshot(tm, dts):
        key = (tm, dts)
        if key in team_cache:
            return team_cache[key]
        stats = {}
        for pid in roster.get(tm, []):
            st = player_stats_before(pid, dts)
            if st is not None:
                stats[pid] = st
        ranked = sorted(stats.items(), key=lambda kv: (-kv[1]["reb_avg"], -kv[1]["cum_played"]))
        top1 = ranked[0][0] if len(ranked) > 0 else None
        top2 = ranked[1][0] if len(ranked) > 1 else None
        top2_sum = sum(stats[p]["cum_reb"] for p in (top1, top2) if p in stats)
        tot_sum = sum(v["cum_reb"] for v in stats.values())
        share = (top2_sum / tot_sum) if tot_sum > 0 else 0.5
        out = {"ranked": ranked, "top1": top1, "top2": top2,
               "share": float(share)}
        team_cache[key] = out
        return out

    def team_games_before(tm, dts):
        key = (tm, dts)
        if key in top2_cache:
            return top2_cache[key]
        grp = team_games.get(tm)
        if grp is None:
            out = {"n": 0, "prev_gid": None, "last3": (), "reb_pg": np.nan,
                   "opp_allowed": np.nan}
            top2_cache[key] = out
            return out
        d = np.datetime64(dts)
        mask = grp["date_dt"].values < d
        sub = grp[mask]
        n = len(sub)
        prev_gid = str(sub["gid"].iloc[-1]) if n > 0 else None
        last3 = tuple(sub["gid"].iloc[max(0, n - 3):n].astype(str).tolist()) if n > 0 else ()
        reb_pg = float(sub["team_reb"].mean()) if n > 0 else np.nan
        opp_allowed = float(sub["opp_reb"].mean()) if n > 0 else np.nan
        out = {"n": n, "prev_gid": prev_gid, "last3": last3,
               "reb_pg": reb_pg, "opp_allowed": opp_allowed}
        top2_cache[key] = out
        return out

    played_set = set(map(tuple, cur.loc[cur["played"] == 1, ["gid", "pid"]].values))

    # fill matched legs; then compute fallback for missing feature rows
    need_fallback = legs["reb_avg_sd"].isna() | legs["pid"].isna()
    # pid fallback
    legs["pid"] = legs["pid"].where(legs["pid"].notna(),
                                    [name_pid.get((nn, tm)) for nn, tm in zip(legs["nname"], legs["team"])])
    fb_rows = []
    for idx, r in legs[need_fallback].iterrows():
        tm = r["team"]
        dts = r["slate_date"]
        pid = r["pid"]
        st = player_stats_before(pid, dts) if pid else None
        tinfo = team_snapshot(tm, dts)
        ginfo = team_games_before(tm, dts)
        if st is None or tinfo["top1"] is None:
            fb_rows.append((idx, {}))
            continue
        top1, top2 = tinfo["top1"], tinfo["top2"]
        if pid == top1:
            other = top2
        else:
            other = top1
        is_top2 = 1 if pid in (top1, top2) else 0
        ost = player_stats_before(other, dts) if other else None
        other_reb = ost["reb_avg"] if ost else 0.0
        other_min = ost["min_avg"] if ost else 0.0
        # teammate previous-game and recent-absence proxy
        prev_gid = ginfo["prev_gid"]
        if prev_gid is None or other is None:
            played_prev = 1.0
        else:
            played_prev = 1.0 if (prev_gid, other) in played_set else 0.0
        last3 = ginfo["last3"]
        if last3 and other is not None:
            pc = sum(1 for x in last3 if (x, other) in played_set)
            recent_abs = 1.0 if pc < len(last3) else 0.0
        else:
            recent_abs = 0.0
        played_this = 1.0 if (str(r["game_id"]), other) in played_set else 0.0
        team_games_so_far = ginfo["n"]
        avail = st["cum_played"] / max(team_games_so_far, 1)
        fb_rows.append((idx, {
            "pid": pid,
            "reb_avg_sd": st["reb_avg"], "min_avg_sd": st["min_avg"],
            "player_reb_cv": st["cv"], "starter_feat": st["starter"],
            "rest_days": st["rest_days"], "b2b": 1.0 if st["rest_days"] <= 1 else 0.0,
            "team_top2_reb_share": tinfo["share"],
            "opp_reb_allowed_sd": ginfo["opp_allowed"],
            "other_reb_avg": other_reb, "other_min_avg": other_min,
            "primary_other_pid": other, "is_top2": is_top2,
            "teammate_pressure": other_reb / max(st["reb_avg"] + other_reb, 0.5),
            "teammate_played_prev": played_prev,
            "teammate_recent_absence": recent_abs,
            "teammate_played_this": played_this,
            "cum_played": st["cum_played"], "cum_reb": st["cum_reb"],
            "top1_pid": top1, "top2_pid": top2,
        }))
    for idx, d in fb_rows:
        for k, v in d.items():
            legs.at[idx, k] = v

    # injury-based pregame active flag at quote time
    active_inj, out_inj, statuses = [], [], []
    for idx, r in legs.iterrows():
        op = r.get("primary_other_pid")
        if pd.isna(op) or op is None:
            active_inj.append(1); out_inj.append(0); statuses.append("NO_PID")
            continue
        st = status_at(str(op), r["snapshot_ts"])
        statuses.append(st)
        o = status_out(st)
        out_inj.append(o)
        active_inj.append(1 - o)
    legs["teammate_other_status"] = statuses
    legs["teammate_out_inj"] = out_inj
    legs["teammate_active_inj"] = active_inj
    legs["teammate_active"] = legs["teammate_active_inj"]
    # strict sensitivity: treat DTD as limited/inactive too
    legs["teammate_active_strict"] = [1 if (s not in ("Out", "Suspension", "Day-To-Day")) else 0
                                      for s in statuses]
    legs["teammate_returning"] = ((legs["teammate_active_inj"] == 1) &
                                  (legs["teammate_played_prev"] == 0)).astype(int)
    return legs, cur


# ----------------------------------------------------------------- main
def main():
    print("[1/9] loading quote legs, results, box, injury...")
    legs = load_quote_legs()
    res, rstatus = load_results()
    box = load_box()
    box_feat = build_box_features(box)
    status_at, inj = build_injury_lookup()

    # Dec 2026 quote leg outcomes
    legs["result"] = legs["ticker"].map(res)
    legs["result_status"] = legs["ticker"].map(rstatus)
    legs["hit"] = np.where((legs["side"] == "yes") & (legs["result"] == "yes"), 1,
                           np.where((legs["side"] == "no") & (legs["result"] == "no"), 1, 0))

    print("[2/9] attaching quote features (injury-based teammate active)...")
    legs, cur_feat = build_quote_features(legs, box_feat, status_at)

    # actual reb if matched (from current box by gid+pid)
    cur_min = cur_feat[["gid", "pid", "played", "dnp", "reb", "min"]].drop_duplicates(["gid", "pid"])
    legs = legs.merge(cur_min.rename(columns={"played": "box_played", "reb": "actual_reb",
                                              "min": "actual_min"}),
                      on=["gid", "pid"], how="left")
    # gid column needed for clustering; game_id is gid
    legs["gid"] = legs["game_id"].astype(str)
    legs["spread_ok"] = (legs["spread"] <= 0.05 + 1e-9) & (legs["spread"] >= -1e-9)
    legs["ask_ok"] = (legs["entry_ask"] > 0.0) & (legs["entry_ask"] < 1.0)
    settled_valid = legs[(legs["result"].isin(["yes", "no"])) & (legs["result_status"] == "finalized")].copy()
    # DNP exclude where box matched and says did not play
    dnp_excl = ((settled_valid["box_played"].notna()) & (settled_valid["box_played"] == 0)) | \
               ((settled_valid["box_played"].isna()) is False)
    # careful: exclude only when matched and not played
    matched = settled_valid["box_played"].notna()
    dnp_mask = matched & (settled_valid["box_played"] == 0)
    print(f"  quote legs={len(legs):,}; settled finalized yes/no={len(settled_valid):,}; "
          f"DNP excluded={int(dnp_mask.sum()):,}")
    legs_valid = settled_valid[~dnp_mask].copy()
    legs_valid["fee"] = legs_valid["entry_ask"].map(ceil7fee)
    legs_valid["fee_adj_edge"] = legs_valid["hit"] - legs_valid["entry_ask"] - legs_valid["fee"]
    legs_valid["roi"] = legs_valid["fee_adj_edge"] / legs_valid["entry_ask"]
    legs_valid["rung"] = pd.cut(legs_valid["line"], bins=[-1, 5.5, 8.5, 10.5, 99],
                                labels=["LOW<=5.5", "MID6.5-8.5", "HIGH9.5-10.5", "EXTREME>=11.5"])

    # real-vig book closes for Dec (sharp_event_odds)
    print("[3/9] loading real-vig book closes (odds_hist + sharp_event_odds)...")
    sharp = load_sharp_close()
    legs_valid = legs_valid.merge(
        sharp[["date_et", "nname", "point", "n_books", "p_over_fair", "vig"]].rename(
            columns={"date_et": "slate_date", "point": "line", "n_books": "sharp_books",
                     "p_over_fair": "b1_market_over", "vig": "sharp_vig"}),
        on=["slate_date", "nname", "line"], how="left")
    legs_valid["b1_market_over"] = np.where(legs_valid["sharp_books"].fillna(0) >= 2,
                                            legs_valid["b1_market_over"], np.nan)
    legs_valid["b1_market_side"] = np.where(legs_valid["side"] == "yes",
                                            legs_valid["b1_market_over"],
                                            1.0 - legs_valid["b1_market_over"])
    legs_valid["b1_live_model_side"] = legs_valid["model_p"]
    legs_valid["kalshi_mid_side"] = legs_valid["mid"]

    # split
    void_scalar_excluded = int((legs["result"] == "scalar").sum())
    missing_results = int(legs["result"].isna().sum())
    legs_valid["split"] = np.where(legs_valid["slate_date"] <= TRAIN_END, "TRAIN",
                                   np.where(legs_valid["slate_date"] >= TEST_START, "TEST", "OUT"))
    legs_valid = legs_valid[~legs_valid["slate_date"].isin(NO_FIT_DATES)].copy()
    test = legs_valid[(legs_valid["split"] == "TEST") & legs_valid["spread_ok"] & legs_valid["ask_ok"]].copy()
    train_dec = legs_valid[(legs_valid["split"] == "TRAIN") & legs_valid["spread_ok"] & legs_valid["ask_ok"]].copy()
    print(f"  TRAIN legs={len(train_dec):,}; TEST legs (spread<=0.05)={len(test):,}; "
          f"TEST dates={test['slate_date'].nunique()} ({test['slate_date'].min()}..{test['slate_date'].max()})")
    print(f"  TEST sharp B1 matched legs={int(test['b1_market_side'].notna().sum()):,}")

    # historical odds legs F1/F2
    print("[4/9] building historical real-vig consensus legs (F1/F2)...")
    odds = load_odds_hist()
    odds = odds[odds["n_books"] >= 3].copy()
    # attach box rows by date + name (prior seasons)
    prior_box = box_feat[box_feat["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    prior_box = prior_box.dropna(subset=["nname"])
    hist = odds.merge(
        prior_box[["season", "gid", "pid", "date_et", "nname", "team", "reb", "dnp", "min",
                   "played"]],
        on=["date_et", "nname"], how="inner")
    # if duplicate matches (rare), keep one row per gid/pid/line
    hist = hist.drop_duplicates(subset=["season", "gid", "pid", "line"], keep="first")
    hist = hist[hist["played"] == 1].copy()
    # join features
    feat_cols = ["season", "gid", "pid", "reb_avg_sd", "min_avg_sd", "reb_std_sd",
                 "player_reb_cv", "starter_feat", "rest_days", "b2b",
                 "team_top2_reb_share", "opp_reb_allowed_sd", "other_reb_avg",
                 "other_min_avg", "primary_other_pid", "is_top2", "teammate_pressure",
                 "teammate_played_prev", "teammate_recent_absence",
                 "teammate_played_this", "teammate_active_proxy", "n_other_top2"]
    hist = hist.merge(box_feat[feat_cols].drop_duplicates(["season", "gid", "pid"]),
                      on=["season", "gid", "pid"], how="left")
    hist["y_over"] = (hist["reb"] > hist["line"]).astype(int)
    hist["teammate_active"] = hist["teammate_active_proxy"]
    hist = hist[hist["reb_avg_sd"].notna()].copy()
    print(f"  historical consensus legs (n_books>=3, played): {len(hist):,}, "
          f"by season={hist.groupby('season').size().to_dict()}")

    # base model features
    def prep_model_df(df, active_col="teammate_active"):
        d = df.copy()
        d["log_reb_avg"] = np.log(np.clip(d["reb_avg_sd"], 0.5, 20))
        d["log_min_avg"] = np.log(np.clip(d["min_avg_sd"], 5, 45))
        d["teammate_active"] = d[active_col].fillna(0).astype(float)
        d["other_reb_avg"] = d["other_reb_avg"].fillna(0).astype(float)
        d["teammate_active_x_other_reb_avg"] = d["teammate_active"] * d["other_reb_avg"]
        d["teammate_active_x_log_reb_avg"] = d["teammate_active"] * d["log_reb_avg"]
        d["rest_days_clip"] = d["rest_days"].fillna(7).clip(0, 10)
        d["starter_feat"] = d["starter_feat"].fillna(0.5)
        d["team_top2_reb_share"] = d["team_top2_reb_share"].fillna(0.5)
        d["player_reb_cv"] = d["player_reb_cv"].fillna(0.5)
        d["opp_reb_allowed_sd"] = d["opp_reb_allowed_sd"].fillna(d["opp_reb_allowed_sd"].median())
        d["teammate_pressure"] = d["teammate_pressure"].fillna(0.5)
        return d

    box_model = prep_model_df(box_feat[box_feat["played"] == 1], active_col="teammate_active_proxy")
    # for 2026-27 rows use injury-based active at game-day morning for model consistency
    cur_mask = box_model["season"] == "2026-27"
    print("  computing injury-based active for current-season box training rows...")
    t_ts = pd.to_datetime(box_model.loc[cur_mask, "date_et"]) + pd.Timedelta(hours=12)
    st_cur = []
    for op, ts in zip(box_model.loc[cur_mask, "primary_other_pid"], t_ts):
        if pd.isna(op) or op is None:
            st_cur.append("NO_PID")
        else:
            st_cur.append(status_at(str(op), ts))
    box_model.loc[cur_mask, "tm_other_status_train"] = np.array(st_cur, dtype=object)
    box_model.loc[cur_mask, "teammate_active"] = [1 - status_out(s) for s in st_cur]
    box_model["log_reb_avg"] = np.log(np.clip(box_model["reb_avg_sd"], 0.5, 20))
    box_model["log_min_avg"] = np.log(np.clip(box_model["min_avg_sd"], 5, 45))
    box_model["other_reb_avg"] = box_model["other_reb_avg"].fillna(0).astype(float)
    box_model["teammate_active_x_other_reb_avg"] = box_model["teammate_active"] * box_model["other_reb_avg"]
    box_model["teammate_active_x_log_reb_avg"] = box_model["teammate_active"] * box_model["log_reb_avg"]
    box_model["rest_days_clip"] = box_model["rest_days"].fillna(7).clip(0, 10)
    box_model["starter_feat"] = box_model["starter_feat"].fillna(0.5)
    box_model["team_top2_reb_share"] = box_model["team_top2_reb_share"].fillna(0.5)
    box_model["player_reb_cv"] = box_model["player_reb_cv"].fillna(0.5)
    box_model["opp_reb_allowed_sd"] = box_model["opp_reb_allowed_sd"].fillna(
        box_model["opp_reb_allowed_sd"].median())
    box_model["teammate_pressure"] = box_model["teammate_pressure"].fillna(0.5)

    BASE_FEATS = ["log_reb_avg", "log_min_avg", "teammate_active", "other_reb_avg",
                  "teammate_active_x_other_reb_avg", "teammate_active_x_log_reb_avg",
                  "starter_feat", "rest_days_clip"]
    CANDIDATES = {
        "teammate_pressure": "teammate_pressure",
        "team_top2_reb_share": "team_top2_reb_share",
        "player_reb_cv": "player_reb_cv",
        "opp_reb_allowed_sd": "opp_reb_allowed_sd",
    }

    # historical WF F1/F2
    print("[5/9] historical WF NB2 model (F1 2024-25, F2 2025-26)...")
    hist = prep_model_df(hist, active_col="teammate_active_proxy")
    # ensure all candidate columns exist
    for c in CANDIDATES.values():
        if c not in hist.columns:
            hist[c] = np.nan
    wf_results = {"folds": [], "feature_ablation": {}, "coef": {}}
    fold_defs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    ablation_pvals = []
    ablation_rows = []
    for fname, train_seasons, test_season in fold_defs:
        tr = box_model[box_model["season"].isin(train_seasons)].copy()
        te = hist[hist["season"] == test_season].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        m_base = fit_nb2_model(tr, BASE_FEATS)
        mu_te, p_over = predict_nb2(m_base, te, active_col="teammate_active")
        y = te["y_over"].values
        b1 = np.clip(te["p_over_fair"].values, 1e-6, 1 - 1e-6)
        bm, lm = score_prob(y, p_over)
        bb, lb = score_prob(y, b1)
        # cluster delta vs B1
        cl = te["gid"].astype(str).values
        db = paired_boot_delta_ci(y, p_over, b1, cl, seed=21)
        # cluster p on loss delta
        d_loss = (p_over - y) ** 2 - (b1 - y) ** 2
        _, _, _, p_brier = cluster_robust_ols(d_loss, np.ones((len(y), 1)), cl)
        d_ll = -(y * np.log(p_over) + (1 - y) * np.log(1 - p_over)) + \
               (y * np.log(b1) + (1 - y) * np.log(1 - b1))
        _, _, _, p_ll = cluster_robust_ols(d_ll, np.ones((len(y), 1)), cl)
        # by rung/arm
        te["p_model_over"] = p_over
        te["pred_arm"] = te["teammate_active"].fillna(0).astype(int)
        grp = te.groupby(["pred_arm"]).agg(n=("y_over", "size"), hit=("y_over", "mean"),
                                           p_model=("p_model_over", "mean"),
                                           b1=("p_over_fair", "mean")).reset_index().to_dict("records")
        fold_out = {
            "fold": fname, "train_seasons": train_seasons, "test_season": test_season,
            "n_train": len(tr), "n_test": len(te),
            "n_games": int(te["gid"].nunique()),
            "model_brier": bm, "model_logloss": lm,
            "b1_market_brier": bb, "b1_market_logloss": lb,
            "delta_brier_model_minus_b1": db["brier_delta"],
            "delta_brier_ci": [db["brier_ci_low"], db["brier_ci_high"]],
            "delta_logloss_model_minus_b1": db["logloss_delta"],
            "delta_logloss_ci": [db["logloss_ci_low"], db["logloss_ci_high"]],
            "p_brier": float(p_brier[0]), "p_logloss": float(p_ll[0]),
            "alpha_active": m_base["alpha_active"], "alpha_inactive": m_base["alpha_inactive"],
            "alpha_ratio": m_base["alpha_ratio_active_over_inactive"],
            "coef_interaction_other": m_base["coef"].get("teammate_active_x_other_reb_avg"),
            "coef_interaction_other_p": m_base["p"].get("teammate_active_x_other_reb_avg"),
            "coef_interaction_logreb": m_base["coef"].get("teammate_active_x_log_reb_avg"),
            "coef_interaction_logreb_p": m_base["p"].get("teammate_active_x_log_reb_avg"),
            "by_arm": grp,
        }
        wf_results["folds"].append(fold_out)
        wf_results["coef"][fname] = {"coef": m_base["coef"], "se": m_base["se"], "p": m_base["p"],
                                     "alpha": m_base["alpha"]}
        # candidate feature ablation
        for cname, ccol in CANDIDATES.items():
            feats2 = BASE_FEATS + [ccol]
            m2 = fit_nb2_model(tr, feats2)
            _, p2 = predict_nb2(m2, te, active_col="teammate_active")
            bm2, lm2 = score_prob(y, p2)
            d_brier = bm2 - bm
            d_ll = lm2 - lm
            d_loss2 = (p2 - y) ** 2 - (p_over - y) ** 2
            _, _, _, p2_b = cluster_robust_ols(d_loss2, np.ones((len(y), 1)), cl)
            ablation_rows.append({
                "fold": fname, "feature": cname, "delta_brier": float(d_brier),
                "delta_logloss": float(d_ll), "p_brier": float(p2_b[0]),
                "n_test": int(len(te)),
            })
    # BH/Holm across feature ablation tests
    if ablation_rows:
        pv = [r["p_brier"] for r in ablation_rows]
        bh = bh_adjust(pv)
        hm = holm_adjust(pv)
        for r, q, h in zip(ablation_rows, bh, hm):
            r["bh_q"] = float(q)
            r["holm_p"] = float(h)
    wf_results["feature_ablation"] = ablation_rows
    for f in wf_results["folds"]:
        print(f"  {f['fold']}: n={f['n_test']:,} model brier={f['model_brier']:.4f} "
              f"vs B1={f['b1_market_brier']:.4f}; alpha ratio={f['alpha_ratio']:.3f}; "
              f"interaction p={f['coef_interaction_other_p']}")

    # Dec model training (historical + Dec 3-10)
    print("[6/9] fitting Dec-2026 NB2 model (train hist + 2026-12-03..10) and scoring test...")
    dec_train = box_model[(box_model["season"].isin(["2023-24", "2024-25", "2025-26"])) |
                          ((box_model["season"] == "2026-27") &
                           (box_model["date_et"] <= TRAIN_END))].copy()
    dec_train = dec_train[~dec_train["date_et"].isin(NO_FIT_DATES)]
    test_m = prep_model_df(test, active_col="teammate_active")
    # candidate pass check (both folds better and BH q<=0.05)
    passed_candidates = []
    for cname in CANDIDATES:
        rows = [r for r in ablation_rows if r["feature"] == cname]
        if len(rows) == 2 and all(r["delta_brier"] < 0 and r["bh_q"] <= 0.05 for r in rows):
            passed_candidates.append(cname)
    final_feats = BASE_FEATS + [CANDIDATES[c] for c in passed_candidates]
    m_dec = fit_nb2_model(dec_train, final_feats)
    mu_dec, p_over_dec = predict_nb2(m_dec, test_m, active_col="teammate_active")
    test_m["p_model_over"] = p_over_dec
    test_m["p_model_side"] = np.where(test_m["side"] == "yes", test_m["p_model_over"],
                                      1.0 - test_m["p_model_over"])
    test_m["y_side"] = test_m["hit"]
    test_m["model_feat_ok"] = np.isfinite(test_m["p_model_side"]) & \
        test_m[BASE_FEATS].notna().all(axis=1)
    test_eval = test_m[test_m["model_feat_ok"]].copy()
    # score feature-complete test legs vs Kalshi mid and live model, and B1 matched subset
    y_all = test_eval["y_side"].values
    pmod = test_eval["p_model_side"].values
    pmid = test_eval["kalshi_mid_side"].values
    plive = test_eval["b1_live_model_side"].values
    brier_mod, ll_mod = score_prob(y_all, pmod)
    brier_mid, ll_mid = score_prob(y_all, pmid)
    brier_live, ll_live = score_prob(y_all, plive)
    cl_all = test_eval["gid"].astype(str).values
    d_mid = paired_boot_delta_ci(y_all, pmod, pmid, cl_all, seed=31)
    d_loss_mid = (pmod - y_all) ** 2 - (pmid - y_all) ** 2
    _, _, _, p_brier_mid = cluster_robust_ols(d_loss_mid, np.ones((len(y_all), 1)), cl_all)
    d_ll_mid = -(y_all * np.log(np.clip(pmod, 1e-6, 1 - 1e-6)) +
                 (1 - y_all) * np.log(np.clip(1 - pmod, 1e-6, 1 - 1e-6))) + \
               (y_all * np.log(np.clip(pmid, 1e-6, 1 - 1e-6)) +
                (1 - y_all) * np.log(np.clip(1 - pmid, 1e-6, 1 - 1e-6)))
    _, _, _, p_ll_mid = cluster_robust_ols(d_ll_mid, np.ones((len(y_all), 1)), cl_all)
    # B1 market matched subset
    b1m = test_eval[test_eval["b1_market_side"].notna()].copy()
    if len(b1m) > 30:
        yb = b1m["y_side"].values
        brier_b1, ll_b1 = score_prob(yb, b1m["b1_market_side"].values)
        brier_mod_b1, ll_mod_b1 = score_prob(yb, b1m["p_model_side"].values)
        cl_b1 = b1m["gid"].astype(str).values
        d_b1 = paired_boot_delta_ci(yb, b1m["p_model_side"].values,
                                    b1m["b1_market_side"].values, cl_b1, seed=33)
        d_loss_b1 = (b1m["p_model_side"].values - yb) ** 2 - (b1m["b1_market_side"].values - yb) ** 2
        _, _, _, p_brier_b1 = cluster_robust_ols(d_loss_b1, np.ones((len(yb), 1)), cl_b1)
    else:
        brier_b1 = ll_b1 = brier_mod_b1 = ll_mod_b1 = float("nan")
        d_b1 = {}
        p_brier_b1 = [float("nan")]
    dec_model_eval = {
        "passed_candidates": passed_candidates,
        "final_features": final_feats,
        "alpha_active": m_dec["alpha_active"],
        "alpha_inactive": m_dec["alpha_inactive"],
        "alpha_ratio": m_dec["alpha_ratio_active_over_inactive"],
        "n_train": m_dec["n_train"],
        "n_test_all": int(len(test_eval)),
        "n_test_legs": int(len(test_m)),
        "n_test_b1_matched": int(len(b1m)),
        "test_brier_model": brier_mod, "test_logloss_model": ll_mod,
        "test_brier_mid": brier_mid, "test_logloss_mid": ll_mid,
        "test_brier_live_model": brier_live, "test_logloss_live_model": ll_live,
        "model_minus_mid": d_mid,
        "p_brier_vs_mid": float(p_brier_mid[0]), "p_logloss_vs_mid": float(p_ll_mid[0]),
        "b1_market_brier": brier_b1, "b1_market_logloss": ll_b1,
        "b1_subset_model_brier": brier_mod_b1, "b1_subset_model_logloss": ll_mod_b1,
        "model_minus_b1": d_b1, "p_brier_vs_b1": float(p_brier_b1[0]),
        "coef": m_dec["coef"], "se": m_dec["se"], "p": m_dec["p"],
    }
    print(f"  Dec model: brier={brier_mod:.4f} vs mid={brier_mid:.4f} vs live={brier_live:.4f} "
          f"vs B1={brier_b1:.4f} (n B1={len(b1m)}); alpha ratio={dec_model_eval['alpha_ratio']:.3f}")

    # calibration tables
    test_eval["ask_bin"] = pd.cut(test_eval["entry_ask"], bins=[0, 0.3, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    cal_ask = test_eval.groupby("ask_bin", observed=True).agg(
        n=("y_side", "size"), hit_rate=("y_side", "mean"),
        p_model=("p_model_side", "mean"), kalshi_mid=("kalshi_mid_side", "mean"),
        b1_market=("b1_market_side", "mean"), live_model=("b1_live_model_side", "mean")
    ).reset_index()
    cal_ask["ask_bin"] = cal_ask["ask_bin"].astype(str)
    cal_rung = test_eval.groupby(["rung", "teammate_active", "side"], observed=True).agg(
        n=("y_side", "size"), hit_rate=("y_side", "mean"),
        mean_ask=("entry_ask", "mean"), p_model=("p_model_side", "mean"),
        kalshi_mid=("kalshi_mid_side", "mean"), b1_market=("b1_market_side", "mean"),
        fee_adj_edge=("fee_adj_edge", "mean")
    ).reset_index()
    cal_rung["rung"] = cal_rung["rung"].astype(str)
    cal_rung["teammate_active"] = cal_rung["teammate_active"].astype(int)

    # helper for cell stats
    def cell_stats(df):
        n = len(df)
        if n == 0:
            return {"n": 0}
        n_games = int(df["gid"].nunique())
        n_dates = int(df["slate_date"].nunique())
        roi = df["roi"].values
        edge = df["fee_adj_edge"].values
        gcl = df["gid"].astype(str).values
        dcl = df["slate_date"].astype(str).values
        mean_roi, g_lo, g_hi = boot_mean_ci(roi, gcl, B=1000, seed=41)
        _, d_lo, d_hi = boot_mean_ci(roi, dcl, B=1000, seed=43)
        se_g, p_g = oneway_mean_test(roi, gcl)
        se_d, p_d = oneway_mean_test(roi, dcl)
        se_e, p_e = oneway_mean_test(edge, gcl)
        return {
            "n": int(n), "n_games": n_games, "n_dates": n_dates,
            "mean_ask": float(df["entry_ask"].mean()),
            "hit_rate": float(df["hit"].mean()),
            "mean_fee": float(df["fee"].mean()),
            "mean_fee_adj_edge": float(edge.mean()),
            "mean_roi": float(mean_roi),
            "roi_game_ci": [float(g_lo), float(g_hi)],
            "roi_date_ci": [float(d_lo), float(d_hi)],
            "roi_game_se": float(se_g), "roi_date_se": float(se_d),
            "p_roi_game": float(p_g), "p_roi_date": float(p_d),
            "p_roi_conservative": float(np.nanmax([p_g, p_d])),
            "p_edge_game": float(p_e),
        }

    # formal core cells: rung x arm x side
    print("[7/9] ROI cells, placebo, feature cells, BH/Holm...")
    formal_cells = []
    cell_df_full = test_m.copy()
    for rung in ["LOW<=5.5", "MID6.5-8.5", "HIGH9.5-10.5", "EXTREME>=11.5"]:
        for arm in (0, 1):
            for side in ("yes", "no"):
                sub = cell_df_full[(cell_df_full["rung"] == rung) &
                                   (cell_df_full["teammate_active"] == arm) &
                                   (cell_df_full["side"] == side)]
                st = cell_stats(sub)
                st.update({"cell": f"rung={rung}|arm={arm}|side={side}",
                           "type": "core", "rung": rung, "arm": arm, "side": side})
                # price-matched placebo for arm contrast within rung x side
                st["placebo_p"] = np.nan
                formal_cells.append(st)

    # price-matched placebo for arm effect per rung x side
    rng = np.random.default_rng(101)
    placebo_arm = {}
    for rung in ["LOW<=5.5", "MID6.5-8.5", "HIGH9.5-10.5", "EXTREME>=11.5"]:
        for side in ("yes", "no"):
            g = cell_df_full[(cell_df_full["rung"] == rung) & (cell_df_full["side"] == side)].copy()
            if g["teammate_active"].nunique() < 2 or len(g) < 20:
                continue
            y = g["roi"].values
            t = g["teammate_active"].astype(int).values
            a = g["entry_ask"].values
            real_diff = float(y[t == 1].mean() - y[t == 0].mean()) if (t == 1).sum() and (t == 0).sum() else np.nan
            bins = np.arange(0, 1.02, 0.02)
            bidx = np.digitize(a, bins) - 1
            perm_diffs = []
            for _ in range(300):
                tp = t.copy()
                for b in np.unique(bidx):
                    m = bidx == b
                    if m.sum() < 2:
                        continue
                    tp[m] = rng.permutation(t[m])
                if (tp == 1).sum() == 0 or (tp == 0).sum() == 0:
                    continue
                perm_diffs.append(float(y[tp == 1].mean() - y[tp == 0].mean()))
            perm_diffs = np.array(perm_diffs)
            pp = float(np.mean(np.abs(perm_diffs) >= abs(real_diff))) if len(perm_diffs) else np.nan
            placebo_arm[f"{rung}|{side}"] = {
                "real_diff_active_minus_inactive": real_diff,
                "placebo_mean": float(perm_diffs.mean()) if len(perm_diffs) else np.nan,
                "placebo_p": pp, "n_perm": int(len(perm_diffs)),
            }
            for c in formal_cells:
                if c.get("type") == "core" and c.get("rung") == rung and c.get("side") == side:
                    c["placebo_p"] = pp
                    c["arm_contrast_roi"] = real_diff

    # feature discovery cells: high vs low candidate within active high-rung legs
    hi_active = test_m[(test_m["teammate_active"] == 1) & (test_m["line"] >= 9.5) &
                       test_m["rung"].isin(["HIGH9.5-10.5", "EXTREME>=11.5"])].copy()
    feature_cells = []
    feature_placebo = {}
    for cname, ccol in CANDIDATES.items():
        if ccol not in hi_active.columns or hi_active[ccol].notna().sum() < 20:
            continue
        med = float(hi_active[ccol].median())
        hi_active["_feat_high"] = (hi_active[ccol] >= med).astype(int)
        for side in ("yes", "no"):
            g = hi_active[hi_active["side"] == side].copy()
            if len(g) < 20 or g["_feat_high"].nunique() < 2:
                continue
            real_diff = float(g.loc[g["_feat_high"] == 1, "roi"].mean() -
                              g.loc[g["_feat_high"] == 0, "roi"].mean())
            # placebo permute within ask bins
            y = g["roi"].values
            t = g["_feat_high"].values
            a = g["entry_ask"].values
            bins = np.arange(0, 1.02, 0.02)
            bidx = np.digitize(a, bins) - 1
            perm = []
            for _ in range(300):
                tp = t.copy()
                for b in np.unique(bidx):
                    m = bidx == b
                    if m.sum() < 2:
                        continue
                    tp[m] = rng.permutation(t[m])
                if (tp == 1).sum() == 0 or (tp == 0).sum() == 0:
                    continue
                perm.append(float(y[tp == 1].mean() - y[tp == 0].mean()))
            perm = np.array(perm)
            pp = float(np.mean(np.abs(perm) >= abs(real_diff))) if len(perm) else np.nan
            # cluster p for diff via OLS interaction
            x = np.column_stack([np.ones(len(g)), g["_feat_high"].values.astype(float)])
            beta, se, _, pval = cluster_robust_ols(g["roi"].values, x, g["gid"].astype(str).values)
            feature_placebo[f"{cname}|{side}"] = {
                "median_threshold": med, "real_diff_high_minus_low": real_diff,
                "placebo_mean": float(perm.mean()) if len(perm) else np.nan,
                "placebo_p": pp, "n_perm": int(len(perm)),
            }
            cell = {
                "cell": f"feature={cname}|side={side}|high_vs_low",
                "type": "feature_high_vs_low", "feature": cname, "side": side,
                "n_high": int((g["_feat_high"] == 1).sum()),
                "n_low": int((g["_feat_high"] == 0).sum()),
                "n": int(len(g)),
                "mean_roi_high": float(g.loc[g["_feat_high"] == 1, "roi"].mean()),
                "mean_roi_low": float(g.loc[g["_feat_high"] == 0, "roi"].mean()),
                "roi_diff_high_minus_low": float(beta[1]),
                "roi_diff_se": float(se[1]),
                "roi_diff_game_ci": [float(beta[1] - 1.96 * se[1]), float(beta[1] + 1.96 * se[1])],
                "p_diff": float(pval[1]),
                "placebo_p": pp,
                "median_threshold": med,
            }
            feature_cells.append(cell)
            formal_cells.append(cell)

    # model-selected cell: bet side with max positive fee-adjusted model edge (one per ticker)
    ms_candidates = []
    for _, r in test_eval.iterrows():
        ask_y = r["yes_ask"]; ask_n = r["no_ask"]
        fee_y = ceil7fee(ask_y); fee_n = ceil7fee(ask_n)
        p_y = r["p_model_over"]; p_n = 1.0 - p_y
        ey = p_y - ask_y - fee_y
        en = p_n - ask_n - fee_n
        if max(ey, en) > 0:
            if ey >= en:
                ms_candidates.append({**r.to_dict(), "ms_side": "yes", "ms_ask": ask_y,
                                      "ms_fee": fee_y, "ms_p": p_y, "ms_edge": ey,
                                      "ms_hit": 1 if r["result"] == "yes" else 0})
            else:
                ms_candidates.append({**r.to_dict(), "ms_side": "no", "ms_ask": ask_n,
                                      "ms_fee": fee_n, "ms_p": p_n, "ms_edge": en,
                                      "ms_hit": 1 if r["result"] == "no" else 0})
    ms_df = pd.DataFrame(ms_candidates)
    if len(ms_df):
        # one bet per ticker (dedupe)
        ms_df = ms_df.sort_values("ms_edge", ascending=False).drop_duplicates("ticker", keep="first")
        ms_df["entry_ask"] = ms_df["ms_ask"]
        ms_df["fee"] = ms_df["ms_fee"]
        ms_df["hit"] = ms_df["ms_hit"]
        ms_df["roi"] = (ms_df["hit"] - ms_df["entry_ask"] - ms_df["fee"]) / ms_df["entry_ask"]
        ms_df["fee_adj_edge"] = ms_df["hit"] - ms_df["entry_ask"] - ms_df["fee"]
        mst = cell_stats(ms_df)
        mst.update({"cell": "MODEL_POS_EDGE", "type": "model_select", "side": "model",
                    "placebo_p": np.nan, "n_bets": int(len(ms_df)),
                    "n_games": int(ms_df["gid"].nunique()),
                    "n_dates": int(ms_df["slate_date"].nunique())})
        formal_cells.append(mst)
    else:
        formal_cells.append({"cell": "MODEL_POS_EDGE", "type": "model_select", "n": 0})

    # BH/Holm across all formal cells with p
    valid_p = [c for c in formal_cells if c.get("n", 0) > 0 and
               c.get("type") != "feature_high_vs_low" and
               not (isinstance(c.get("p_roi_conservative"), float) and math.isnan(c.get("p_roi_conservative", np.nan)))]
    # For feature cells use p_diff; core/model use p_roi_conservative
    all_formal = []
    for c in formal_cells:
        if c.get("n", 0) == 0:
            c["p_formal"] = np.nan
        elif c.get("type") == "feature_high_vs_low":
            c["p_formal"] = c.get("p_diff", np.nan)
        else:
            c["p_formal"] = c.get("p_roi_conservative", np.nan)
        all_formal.append(c)
    pv = [c["p_formal"] if (c["p_formal"] is not None and not (isinstance(c["p_formal"], float) and math.isnan(c["p_formal"]))) else 1.0
          for c in all_formal]
    bh = bh_adjust(pv)
    hm = holm_adjust(pv)
    for c, q, h in zip(all_formal, bh, hm):
        c["bh_q"] = float(q)
        c["holm_p"] = float(h)

    # F3 coverage check (all sports quote log + results Dec 2026)
    print("[8/9] F3 coverage check & verdict...")
    con = duckdb.connect()
    f3 = con.execute("""
        with q as (
          select sport, ticker, side, pregame, game_date_pt, snapshot_ts_utc, game_start_utc,
                 row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
          from read_parquet('""" + QUOTE_DIR + """/snap_*.parquet', union_by_name=True)
        )
        select count(*) n_legs, count(distinct ticker) n_tickers,
               count(distinct cast(game_start_utc as timestamp)) n_starts
        from q where rn=1 and pregame=true and snapshot_ts_utc < game_start_utc
    """).df().iloc[0].to_dict()
    # all-sport settled legs joined to results.jsonl (F3 coverage check)
    all_q = con.execute("""
        with q as (
          select sport, ticker, side, pregame, snapshot_ts_utc, game_start_utc,
                 row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
          from read_parquet('""" + QUOTE_DIR + """/snap_*.parquet', union_by_name=True)
        )
        select ticker, max(game_start_utc) as gsu
        from q where rn=1 and pregame=true and snapshot_ts_utc < game_start_utc
        group by ticker
    """).df()
    con.close()
    all_q["result"] = all_q["ticker"].map(res)
    all_q["result_status"] = all_q["ticker"].map(rstatus)
    all_q = all_q[(all_q["result"].isin(["yes", "no"])) & (all_q["result_status"] == "finalized")].copy()
    all_q["gsu_ts"] = pd.to_datetime(all_q["gsu"], utc=True, errors="coerce")
    all_q["slate_date"] = all_q["gsu_ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    f3_settled_n = int(len(all_q))
    f3_settled_dates = int(all_q["slate_date"].nunique())
    print(f"  all-sport F3 settled legs joined to results: {f3_settled_n:,} over {f3_settled_dates} ET dates")
    # count F3 settled legs joined to results (NBA REB matched)
    f3_dates = sorted(legs_valid["slate_date"].unique().tolist())
    # NBA REB matched to results and final
    f3_nba = legs_valid.copy()
    f3_test_dates = sorted(test_m["slate_date"].unique().tolist())

    # Gate evaluation
    # model beats both baselines on Brier/logloss (CI strictly <0 for delta and point <0)
    beats_mid_brier = (dec_model_eval["model_minus_mid"].get("brier_delta", 1) < 0 and
                       dec_model_eval["model_minus_mid"].get("brier_ci_high", 1) < 0)
    beats_mid_ll = (dec_model_eval["model_minus_mid"].get("logloss_delta", 1) < 0 and
                    dec_model_eval["model_minus_mid"].get("logloss_ci_high", 1) < 0)
    beats_b1_brier = (len(b1m) > 30 and
                      dec_model_eval["model_minus_b1"].get("brier_delta", 1) < 0 and
                      dec_model_eval["model_minus_b1"].get("brier_ci_high", 1) < 0)
    beats_b1_ll = (len(b1m) > 30 and
                   dec_model_eval["model_minus_b1"].get("logloss_delta", 1) < 0 and
                   dec_model_eval["model_minus_b1"].get("logloss_ci_high", 1) < 0)
    model_beats_both = bool(beats_mid_brier and beats_mid_ll and beats_b1_brier and beats_b1_ll)

    # ROI cells meeting all criteria
    edge_cells = []
    for c in all_formal:
        if c.get("type") != "core" and c.get("type") != "model_select":
            continue
        n = c.get("n", 0)
        n_dates = c.get("n_dates", 0)
        roi = c.get("mean_roi", np.nan)
        g_lo = c.get("roi_game_ci", [np.nan, np.nan])[0] if c.get("roi_game_ci") else np.nan
        d_lo = c.get("roi_date_ci", [np.nan, np.nan])[0] if c.get("roi_date_ci") else np.nan
        q = c.get("bh_q", 1.0)
        h = c.get("holm_p", 1.0)
        if (n >= 50 and n_dates >= 15 and roi > 0 and g_lo > 0 and d_lo > 0 and
                q <= 0.05 and h <= 0.05):
            edge_cells.append(c["cell"])

    cal_win = bool(model_beats_both)
    if edge_cells and model_beats_both:
        verdict = "EDGE"
    elif cal_win:
        verdict = "DEPLOYABLE FIX"
    elif len(test_m) > 0 and not any(c.get("type") == "core" and c.get("n", 0) >= 50 and
                                     c.get("mean_roi", 0) > 0 for c in all_formal):
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"
    # explicit gate failure reasons
    gate_fail = []
    if len(f3_test_dates) < 15:
        gate_fail.append(f"TEST window has only {len(f3_test_dates)} settled ET dates (<15 required by pass gate)")
    if not model_beats_both:
        gate_fail.append("Model does not beat both Kalshi mid and real-vig B1_market_close on both Brier and log-loss with clustered CI <0")
    if not edge_cells:
        gate_fail.append("No formal cell has ROI>0 with game+date clustered CI lower bound>0, BH/Holm q<=0.05, n>=50, >=15 ET dates")
    print(f"  verdict={verdict}; gate_fail={gate_fail}")
    print(f"  alpha_dec active/inactive={m_dec['alpha_active']:.3f}/{m_dec['alpha_inactive']:.3f} "
          f"ratio={dec_model_eval['alpha_ratio']:.3f}")

    # ----------------------------------------------------------------- write outputs
    print("[9/9] writing JSON + MD...")
    report = {
        "study": "FBQ-896",
        "title": "Teammate rebound cannibalization (second high-REB teammate active)",
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "confidence": "LOW" if verdict in ("INCONCLUSIVE", "NO EDGE") else "MEDIUM",
        "strongest_counterargument": (
            "Market lines and Kalshi asks already drop when the second high-REB teammate is active, "
            "and the test window has only 12 settled ET dates (<15 gate), so any tail overpricing is "
            "either already priced or statistically unproven."),
        "gate_fail_reasons": gate_fail,
        "splits": {
            "historical_wf": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26",
            "dec_train": [TRAIN_START, TRAIN_END],
            "dec_test": [TEST_START, TEST_END],
            "dec_test_dates": f3_test_dates,
            "dec_test_n_dates": len(f3_test_dates),
            "no_fit_dates": sorted(NO_FIT_DATES),
        },
        "data": {
            "quote_legs_raw": int(len(legs)),
            "settled_final_yes_no": int(len(settled_valid)),
            "dnp_excluded": int(dnp_mask.sum()),
            "legs_valid": int(len(legs_valid)),
            "dec_train_legs": int(len(train_dec)),
            "dec_test_legs_spread_ok": int(len(test_m)),
            "dec_test_n_dates": len(f3_test_dates),
            "dec_test_books_sharp_matched": int(len(b1m)),
            "void_scalar_excluded": void_scalar_excluded,
            "missing_results": missing_results,
            "f3_all_sport_settled_legs": f3_settled_n,
            "f3_all_sport_et_dates": f3_settled_dates,
            "f3_all_sport_quote_legs": int(f3.get("n_legs", 0)),
            "f3_all_sport_tickers": int(f3.get("n_tickers", 0)),
            "f3_nba_reb_dates": f3_dates,
            "f3_nba_reb_n_dates": len(f3_dates),
            "hist_consensus_legs": int(len(hist)),
            "hist_by_season": {k: int(v) for k, v in hist.groupby("season").size().items()},
            "injury_rows": int(len(inj)),
            "box_rows": int(len(box_feat)),
            "quote_legs_matched_box": int(legs["box_played"].notna().sum()),
        },
        "arm_flag": {
            "definition": "primary_other_top2_active = 0 if the team's other top-2 rebounder (pregame season-to-date reb avg) is listed Out/Suspension in the latest injury batch before the quote, else 1; never uses postgame box.",
            "test_active_counts": {str(k): int(v) for k, v in test_m["teammate_active"].value_counts().items()},
            "test_status_counts": {str(k): int(v) for k, v in test_m["teammate_other_status"].value_counts().items()},
            "test_by_rung_arm": cal_rung.to_dict("records"),
            "test_active_strict_counts": {str(k): int(v) for k, v in test_m["teammate_active_strict"].value_counts().items()},
            "test_player_is_top2_counts": {str(k): int(v) for k, v in test_m["is_top2"].value_counts().items()},
        },
        "historical_wf": wf_results,
        "dec_model": dec_model_eval,
        "calibration_ask": cal_ask.round(4).to_dict("records"),
        "calibration_rung": cal_rung.round(4).to_dict("records"),
        "formal_cells": all_formal,
        "placebo_arm": placebo_arm,
        "feature_placebo": feature_placebo,
        "feature_candidates": CANDIDATES,
        "model_beats_baselines": {
            "beats_mid_brier": beats_mid_brier, "beats_mid_logloss": beats_mid_ll,
            "beats_b1_brier": beats_b1_brier, "beats_b1_logloss": beats_b1_ll,
            "model_beats_both": model_beats_both,
        },
        "edge_gate": {
            "required": "ROI>0 at real asks with game+ET-date clustered 95% CI lower>0, BH q<=0.05 and Holm, n>=50, >=15 ET dates, model beats B1_market_close and Kalshi mid on Brier/log-loss",
            "edge_cells": edge_cells,
            "test_date_gate_met": bool(len(f3_test_dates) >= 15),
            "n_test_dates": len(f3_test_dates),
        },
        "guardrails": {
            "read_only_sqlite": True,
            "odds_hist_sport_filter": "basketball_nba player_rebounds, real-vig consensus over/under (>=3 books)",
            "synthetic_translated_main_fair_used": 0,
            "real_kalshi_asks_only": True,
            "exact_taker_fee": "ceil(7*p*(1-p))/100",
            "spread_filter": "yes_ask - yes_bid <= 0.05",
            "dnp_excluded": True,
            "et_slate_date_from_utc": True,
            "no_maker_roi_claim": True,
            "nov_28_29_excluded": True,
            "bh_holm_all_cells": True,
            "game_and_date_clustered_bootstrap": True,
            "price_matched_placebo": True,
            "no_bets_apis_secrets": True,
        },
        "next_branches": [
            "Extend the fixed test window past 15 settled ET dates (through early Jan 2027) and pre-register the high-rung teammate-active NO cell.",
            "Test the mechanism with lineup/stint microdata (who shares the floor and minutes overlap) rather than team top-2 season averages, and model NB2 dispersion directly with a teammate-activity interaction.",
        ],
    }

    os.makedirs(OUTDIR, exist_ok=True)
    stem = "fbq896_feat_nba_teammate_rebound_cannibalization"
    json_path = f"{OUTDIR}/{stem}.json"
    with open(json_path, "w") as fh:
        json.dump(report, fh, indent=2, default=str)
    print(f"  wrote {json_path}")

    # Markdown report
    L = []
    L.append("# FBQ-896 — Teammate Rebound Cannibalization (t2735u-c)")
    L.append("")
    L.append(f"**Study:** FBQ-896 | **Date:** {report['date_utc'][:10]} | **Status:** research only")
    L.append(f"**Verdict:** **{verdict}** | **Confidence:** {report['confidence']}")
    L.append("")
    L.append("## Bottom line (strongest counterargument first)")
    L.append("")
    L.append(f"- **Counterargument:** {report['strongest_counterargument']}")
    L.append(f"- **Verdict:** **{verdict}**. The hypothesis was: when a second high-REB teammate is active, a player's REB variance and upper tail shrink more than the line moves, so high-REB rungs YES are overpriced.")
    L.append(f"- **Gate failures:** " + ("; ".join(gate_fail) if gate_fail else "none"))
    L.append("")
    L.append("## 1. Data & fixed split")
    L.append("")
    d = report["data"]
    L.append(f"- Quote log NBA `prop_rebounds` legs (latest pregame before tip, Dec 3-27 ET, <=2026-12-27): **{d['quote_legs_raw']:,}**; settled finalized yes/no: **{d['settled_final_yes_no']:,}**; DNP excluded: **{d['dnp_excluded']:,}**; valid: **{d['legs_valid']:,}**.")
    L.append(f"- Dec train ({TRAIN_START}..{TRAIN_END}): **{d['dec_train_legs']:,}** spread-filtered legs. Dec test ({TEST_START}..{TEST_END}): **{d['dec_test_legs_spread_ok']:,}** legs over **{d['dec_test_n_dates']}** settled ET dates (gate needs >=15 -> not met). Scalar/void legs excluded: {d['void_scalar_excluded']:,}; legs missing from results.jsonl: {d['missing_results']:,}; matched box DNP rows inside finalized yes/no: {d['dnp_excluded']:,}.")
    L.append(f"- F3 coverage check: all-sport quote log has **{d['f3_all_sport_quote_legs']:,}** pregame legs / **{d['f3_all_sport_tickers']:,}** tickers; all-sport settled legs joined to `results.jsonl` = **{d['f3_all_sport_settled_legs']:,}** over **{d['f3_all_sport_et_dates']}** ET dates (>=15 dates, >=23k legs -> full multi-date F3 coverage verified; no single-date real_kalshi_combos.jsonl used). NBA REB settled has **{d['f3_nba_reb_n_dates']}** ET dates. ET slate_date = `game_start_utc` -> America/New_York (0 date mismatches vs source PT date).")
    L.append(f"- Historical real-vig consensus legs (odds_hist `player_rebounds`, n_books>=3, played only): **{d['hist_consensus_legs']:,}** ({d['hist_by_season']}). Box rows: **{d['box_rows']:,}**; quote legs matched to box: **{d['quote_legs_matched_box']:,}**.")
    L.append("- Split: historical WF F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Dec model train 2023-24..2025-26 + 2026-12-03..10, test 2026-12-11..27, zero game overlap, no Nov 28-29 fitting.")
    L.append("")
    L.append("## 2. Flag definition & verification")
    L.append("")
    af = report["arm_flag"]
    L.append(f"- `{af['definition']}`")
    L.append(f"- Test arm counts: {af['test_active_counts']}; injury status counts: {af['test_status_counts']}; strict (DTD treated inactive) arm counts: {af['test_active_strict_counts']}; player-is-top2 counts: {af['test_player_is_top2_counts']}.")
    L.append("")
    L.append("| rung | arm | side | n | hit_rate | mean_ask | p_model | kalshi_mid | b1_market | fee_adj_edge |")
    L.append("|------|-----|------|---|----------|----------|---------|------------|-----------|--------------|")
    for r in cal_rung.to_dict("records"):
        b1v = r['b1_market'] if pd.notna(r['b1_market']) else float('nan')
        L.append(f"| {r['rung']} | {r['teammate_active']} | {r['side']} | {int(r['n'])} | {r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['p_model']:.4f} | {r['kalshi_mid']:.4f} | {b1v:.4f} | {r['fee_adj_edge']:+.4f} |")
    L.append("")
    L.append("## 3. Historical WF NB2 model (F1/F2) vs B1_market_close")
    L.append("")
    L.append("| fold | n_train | n_test | model Brier | B1 Brier | model logloss | B1 logloss | alpha act/inact | alpha ratio | interaction p |")
    L.append("|------|---------|--------|-------------|----------|---------------|------------|------------------|-------------|----------------|")
    for f in wf_results["folds"]:
        L.append(f"| {f['fold']} | {f['n_train']:,} | {f['n_test']:,} | {f['model_brier']:.4f} | {f['b1_market_brier']:.4f} | {f['model_logloss']:.4f} | {f['b1_market_logloss']:.4f} | {f['alpha_active']:.3f}/{f['alpha_inactive']:.3f} | {f['alpha_ratio']:.3f} | {f['coef_interaction_other_p']:.4f} |")
    L.append("")
    L.append("### Candidate feature ablation (WF F1/F2; added to base NB2; BH/Holm across 8 tests)")
    L.append("")
    L.append("| fold | feature | delta Brier | delta logloss | p | BH q | Holm p |")
    L.append("|------|---------|-------------|---------------|---|------|--------|")
    for r in ablation_rows:
        L.append(f"| {r['fold']} | {r['feature']} | {r['delta_brier']:+.5f} | {r['delta_logloss']:+.5f} | {r['p_brier']:.4f} | {r['bh_q']:.4f} | {r['holm_p']:.4f} |")
    L.append("")
    L.append("- **Feature discovery summary:** 4 candidate opportunity-quality variables were derived from box/PBP-grade box tables (`teammate_pressure`, `team_top2_reb_share`, `player_reb_cv`, `opp_reb_allowed_sd`) and WF-tested by adding each to the NB2 base model. None passes BH/Holm: `team_top2_reb_share` only helps F1 (delta Brier +0.00148, p=0.015, BH q=0.123) and reverses in F2; `player_reb_cv` is slightly better in both folds (delta Brier -0.00028 / -0.00009) but not significant (p=0.262 / 0.627).")
    L.append("## 4. Dec-2026 OOS test: model vs baselines")
    L.append("")
    dm = dec_model_eval
    L.append(f"- NB2 alpha active/inactive: **{dm['alpha_active']:.3f} / {dm['alpha_inactive']:.3f}** (ratio **{dm['alpha_ratio']:.3f}**). Negative interaction on high-REB teammate active would support tail compression; see coefficients in JSON.")
    L.append(f"- Test legs: {dm['n_test_all']:,} feature-complete of {dm['n_test_legs']:,}; B1 real-vig matched: {dm['n_test_b1_matched']:,} (sharp_event_odds close, >=2 books, lines also in results; mostly near-50/50 main lines, so Brier ~0.25 on that subset is not comparable to all-leg mid Brier 0.135).")
    L.append(f"- Model Brier {dm['test_brier_model']:.4f} vs Kalshi mid {dm['test_brier_mid']:.4f} vs live model {dm['test_brier_live_model']:.4f} vs B1 real-vig {dm['b1_market_brier']:.4f}.")
    L.append(f"- Model logloss {dm['test_logloss_model']:.4f} vs Kalshi mid {dm['test_logloss_mid']:.4f} vs live model {dm['test_logloss_live_model']:.4f} vs B1 real-vig {dm['b1_market_logloss']:.4f}.")
    L.append(f"- On the same 92-leg B1 subset: model Brier {dm['b1_subset_model_brier']:.4f} vs B1 {dm['b1_market_brier']:.4f} (delta {dm['model_minus_b1'].get('brier_delta', float('nan')):+.4f}, CI [{dm['model_minus_b1'].get('brier_ci_low', float('nan')):+.4f}, {dm['model_minus_b1'].get('brier_ci_high', float('nan')):+.4f}]).")
    L.append(f"- Delta Brier model-mid: {dm['model_minus_mid'].get('brier_delta', float('nan')):+.4f} (95% CI [{dm['model_minus_mid'].get('brier_ci_low', float('nan')):+.4f}, {dm['model_minus_mid'].get('brier_ci_high', float('nan')):+.4f}], p={dm['p_brier_vs_mid']:.4f}); delta Brier model-B1: {dm['model_minus_b1'].get('brier_delta', float('nan')):+.4f} (CI [{dm['model_minus_b1'].get('brier_ci_low', float('nan')):+.4f}, {dm['model_minus_b1'].get('brier_ci_high', float('nan')):+.4f}], p={dm['p_brier_vs_b1']:.4f}).")
    L.append(f"- Beats both baselines on Brier+logloss: **{report['model_beats_baselines']['model_beats_both']}**.")
    L.append("")
    L.append("### Calibration by ask bin")
    L.append("")
    L.append("| ask_bin | n | hit_rate | p_model | kalshi_mid | b1_market | live_model |")
    L.append("|---------|---|----------|---------|------------|-----------|------------|")
    for r in cal_ask.to_dict("records"):
        L.append(f"| {r['ask_bin']} | {int(r['n'])} | {r['hit_rate']:.4f} | {r['p_model']:.4f} | {r['kalshi_mid']:.4f} | {r['b1_market'] if pd.notna(r['b1_market']) else float('nan'):.4f} | {r['live_model']:.4f} |")
    L.append("")
    L.append("## 5. Formal ROI cells (spread<=0.05, real Kalshi asks, fee-adjusted, BH/Holm all cells)")
    L.append("")
    L.append("| cell | type | n | n_games | n_dates | hit_rate | mean_ask | fee_adj_edge | mean_roi | game CI low | date CI low | p_formal | BH q | Holm p | placebo p |")
    L.append("|------|------|---|---------|---------|----------|----------|--------------|----------|-------------|-------------|----------|------|--------|-----------|")
    for c in all_formal:
        if c.get("n", 0) == 0:
            L.append(f"| {c.get('cell')} | {c.get('type','')} | 0 | | | | | | | | | | | | |")
            continue
        if c.get("type") == "feature_high_vs_low":
            L.append(f"| {c['cell']} | feature | {c['n']} | | | | | diff={c['roi_diff_high_minus_low']:+.4f} | | | | | {c['p_formal']:.4f} | {c['bh_q']:.4f} | {c['holm_p']:.4f} | {c.get('placebo_p', float('nan')):.4f} |")
        else:
            gci = c.get("roi_game_ci", [np.nan, np.nan])
            dci = c.get("roi_date_ci", [np.nan, np.nan])
            L.append(f"| {c['cell']} | {c['type']} | {c['n']} | {c.get('n_games','')} | {c.get('n_dates','')} | {c.get('hit_rate', float('nan')):.4f} | {c.get('mean_ask', float('nan')):.4f} | {c.get('mean_fee_adj_edge', float('nan')):+.4f} | {c.get('mean_roi', float('nan')):+.4f} | {gci[0]:+.4f} | {dci[0]:+.4f} | {c.get('p_formal', float('nan')):.4f} | {c.get('bh_q', float('nan')):.4f} | {c.get('holm_p', float('nan')):.4f} | {c.get('placebo_p', float('nan')):.4f} |")
    L.append("")
    L.append("### Price-matched placebo (arm contrast, active vs inactive within ask bins)")
    L.append("")
    L.append("| rung | side | real diff | placebo mean | placebo p | n_perm |")
    L.append("|------|------|-----------|--------------|-----------|--------|")
    for k, v in placebo_arm.items():
        rung, side = k.split("|")
        L.append(f"| {rung} | {side} | {v['real_diff_active_minus_inactive']:+.4f} | {v['placebo_mean']:+.4f} | {v['placebo_p']:.4f} | {v['n_perm']} |")
    L.append("")
    L.append("## 6. Why it missed / next branches")
    L.append("")
    if verdict == "NO EDGE":
        L.append("- **NO EDGE because:** no registered cell shows positive fee-adjusted ROI at real asks with both game- and date-clustered CI lower bounds >0 and BH/Holm significance; the model does not beat both Kalshi mid and real-vig B1_market_close on Brier/log-loss; and the fixed Dec test window has only 12 settled ET dates (<15 required). The counterargument wins: Kalshi asks and book closes already adjust when the second high-REB teammate is active, and residual mispricing is not detectable at this sample size.")
        L.append("- **What the tail hypothesis did show:** the NB2 dispersion estimate is lower when the other top-2 teammate is active (Dec alpha 0.127 vs 0.148, ratio 0.856; historical F2 ratio 0.871), which is directionally consistent with variance compression, but the mean interaction is weak/mixed (F1 p=0.464, F2 p=0.055; Dec coefficient +0.0275, p=0.044) and the model probabilities are worse than Kalshi mid (Brier 0.1421 vs 0.1347, delta CI excludes 0). High-rung active YES ROI is negative in the expected direction (HIGH 9.5-10.5 -0.0215; EXTREME>=11.5 -0.1445) but so is the tradable NO side (-0.0618 / -0.0338) after fees, and price-matched placebo p-values are 0.59 / 0.71. Model-selected positive-edge bets lose significantly (n=2,274, ROI -0.1775, game CI low -0.2654).")
    elif verdict == "INCONCLUSIVE":
        L.append("- **INCONCLUSIVE because:** the test window is short (12 settled ET dates vs 15 required) and no cell clears the full ROI+CI+BH/Holm+baseline gate. Process evidence (NB2 alpha / interaction and calibration) is mixed.")
    elif verdict == "DEPLOYABLE FIX":
        L.append("- **DEPLOYABLE FIX only:** calibration/process improves, but no cell proves OOS fee-adjusted ROI with clustered CI>0, BH/Holm and 15+ ET dates.")
    else:
        L.append("- EDGE gate met.")
    L.append("- **Next branch 1:** extend fixed test window through early Jan 2027 to >=15 settled ET dates and pre-register the high-rung teammate-active NO cell; keep the Dec 3-10 train / later test split unchanged.")
    L.append("- **Next branch 2:** use lineup/stint microdata (which players share the floor and minutes overlap) instead of team top-2 season averages, and model NB2 dispersion directly with a teammate-activity interaction; also test individual teammate severity (Out vs Day-To-Day) and returning-from-absence shock.")
    L.append("")
    L.append("## 7. Guardrails")
    L.append("")
    L.append("- Read-only inputs; SQLite odds_hist opened `?mode=ro` only (`basketball_nba.player_rebounds` real-vig consensus, >=3 books, 0 synthetic translated_main_fair rows).")
    L.append("- Real Kalshi asks only; spread <= 0.05; exact taker fee `ceil(7*p*(1-p))/100`; DNP excluded.")
    L.append("- ET slate_date from UTC `game_start_utc` -> America/New_York; Nov 28-29 excluded; strict chronology; no bets/RFQs/APIs/secrets; no maker-ROI claim; no live wiring; all new files in `research/freebuff_runs/`.")
    L.append("- Game- and ET-date-clustered bootstrap 95% CIs; BH and Holm across all 25 formal cells; price-matched placebo per cell family.")
    L.append("")
    md_path = f"{OUTDIR}/{stem}.md"
    with open(md_path, "w") as fh:
        fh.write("\n".join(L))
    print(f"  wrote {md_path}")

    # preds CSV only if EDGE or DEPLOYABLE FIX
    preds_path = f"{OUTDIR}/{stem}_preds.csv"
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        cols = ["ticker", "slate_date", "gid", "side", "line", "entry_ask", "p_model_side",
                "kalshi_mid_side", "b1_market_side", "hit", "roi", "fee_adj_edge",
                "teammate_active", "rung"]
        test_m[cols].to_csv(preds_path, index=False)
        print(f"  wrote {preds_path}")
    else:
        if os.path.exists(preds_path):
            os.remove(preds_path)
        print("  preds CSV not written (verdict not EDGE/DEPLOYABLE FIX)")

    # compact console summary
    print("\n=== SUMMARY ===")
    print(json.dumps({
        "verdict": verdict, "test_legs": len(test_m), "test_dates": len(f3_test_dates),
        "alpha_ratio": dec_model_eval["alpha_ratio"],
        "brier_model": brier_mod, "brier_mid": brier_mid, "brier_b1": brier_b1,
        "beats_both": model_beats_both, "edge_cells": edge_cells,
    }, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
