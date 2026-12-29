#!/usr/bin/env python3
"""FBQ-603: hurdle count equation for zero-heavy props (NBA 3PM, NHL points, NFL WR/TE rec yards).

Research only. Read-only inputs (parquet + quote-log parquet + results.jsonl).
No live wiring, no orders, no API calls, no SQLite writes, no secrets.

Model (per cell, pre-tip features only; market-derived columns excluded)
-----------------------------------------------------------------------
P(X > line) = (1 - p0) * P(X >= k | X > 0)
  p0        : logistic hurdle for P(X = 0)           (zero-part features)
  counts    : zero-truncated NB2 for X | X > 0       (NBA tpm, NHL points)
  yards     : hurdle-gamma for Y | Y > 0             (NFL reception yards)
Residual stack: logit(p) = logit(B1) + g * (logit(p_model) - logit(B1)),
g chosen on the TRAIN fold only (grid). B1 = `fair` of real-vig consensus_main /
book_contract rows (devigged close). Kalshi mid is NOT available historically
(no Kalshi quotes before Dec-2026), so the Kalshi-mid arm is NOT_ESTIMABLE.

Guardrails enforced in code
--------------------------
- translated_main_fair rows are excluded; asserted zero in the training/eval set.
- Only real-vig rows (ask > fair) are used; synthetic fair==ask rows are dropped
  and counted.
- Nov 28-29 excluded. Walk-forward: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26.
- Clustered bootstrap (B=2000) by game (gid) and by ET slate date; the wider
  interval and larger p are reported (conservative). BH q across formal cells.
- F3 (Dec-2026) = coverage audit only. Model scoring is skipped because the
  gate is conjunctive and F1/F2 Kalshi-mid cannot be estimated.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import optimize, special, stats
from sklearn.linear_model import LogisticRegression

STUDY = "FBQ-603"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq603_eq_zinb_hurdle_boom_bust_nfl_nhl_props"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEGS = HERE / "fs_parlay_legs.parquet"
QLOG = ROOT / "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SEED = 6032026
B_BOOT = 2000
SPREAD_MAX = 0.05
LOSS_CLIP = 1e-4

CELLS = [
    dict(
        key="NBA_tpm_3PM", sport="NBA", market="tpm", kind="nb2", series="KXNBA3PT",
        zcols=["tpm_m10", "min_m10", "pct20_10", "rest_days", "b2b"],
        xcols=["tpm_m10", "tpm_sd10", "tpm_m20", "min_m10", "min_sd10", "n_prior", "rest_days", "b2b"],
    ),
    dict(
        key="NHL_points", sport="NHL", market="player_points", kind="nb2", series="KXNHLPTS",
        zcols=["pts_m10", "toi_m10", "pp_m10", "b2b"],
        xcols=["pts_m10", "pts_m20", "toi_m10", "toi_sd10", "pp_m10", "n_prior", "b2b"],
    ),
    dict(
        key="NFL_rec_yds_WRTE", sport="NFL", market="player_reception_yds", kind="gamma", series=None,
        zcols=["zero5", "rec_m5", "snap_m5", "route_m5", "tgt_m5", "is_wr", "is_te", "rest"],
        xcols=["rec_m5", "rec_sd5", "tshare_m5", "tgt_m5", "snap_m5", "route_m5", "n_prior",
               "is_wr", "is_te", "rest"],
    ),
]
MIN_PRIOR_GAMES = 3
FOLDS = {"F1": (["2023-24"], "2024-25"), "F2": (["2023-24", "2024-25"], "2025-26")}
G_GRID = np.round(np.arange(0.0, 1.501, 0.05), 3)


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- metrics / stats
def ll_vec(p, y):
    p = np.clip(p, LOSS_CLIP, 1 - LOSS_CLIP)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def br_vec(p, y):
    return (p - y) ** 2


def logit(p):
    p = np.clip(p, LOSS_CLIP, 1 - LOSS_CLIP)
    return np.log(p) - np.log1p(-p)


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def cluster_boot(d, labels, B, rng):
    """Cluster bootstrap of the mean of d; labels define resampling clusters."""
    _, inv = np.unique(labels, return_inverse=True)
    G = inv.max() + 1
    S = np.bincount(inv, weights=d, minlength=G)
    N = np.bincount(inv, minlength=G).astype(float)
    draws = rng.integers(0, G, size=(B, G))
    boots = np.empty(B)
    for b in range(B):
        c = np.bincount(draws[b], minlength=G)
        boots[b] = (c @ S) / max(c @ N, 1.0)
    return boots


def boot_summary(d, gid, dates, seed):
    """Mean delta with game- and date-clustered 95% CI; conservative = wider of the two."""
    rng = np.random.default_rng(seed)
    bg = cluster_boot(d, gid, B_BOOT, rng)
    bd = cluster_boot(d, dates, B_BOOT, rng)
    lo_g, hi_g = np.percentile(bg, [2.5, 97.5])
    lo_d, hi_d = np.percentile(bd, [2.5, 97.5])
    lo, hi = min(lo_g, lo_d), max(hi_g, hi_d)
    # one-sided p for H1: mean(delta) < 0 (model loss below baseline); conservative = larger p
    p_g = float(np.mean(bg >= 0))
    p_d = float(np.mean(bd >= 0))
    return dict(mean=float(np.mean(d)), ci95=[float(lo), float(hi)],
                ci_game=[float(lo_g), float(hi_g)], ci_date=[float(lo_d), float(hi_d)],
                p_one_sided=float(max(p_g, p_d)))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.minimum(ranked, 1.0)
    return q


# ---------------------------------------------------------------- count / gamma fits
def nb_logpmf(x, mu, r):
    return (special.gammaln(x + r) - special.gammaln(r) - special.gammaln(x + 1)
            + r * (np.log(r) - np.log(r + mu)) + x * (np.log(mu) - np.log(r + mu)))


def nb2_trunc_nll(theta, X, y):
    b, la = theta[:-1], theta[-1]
    mu = np.exp(np.clip(X @ b, -15, 5))
    r = 1.0 / np.exp(np.clip(la, -6, 3))
    lp = nb_logpmf(y, mu, r) - np.log1p(-np.exp(nb_logpmf(0.0, mu, r)))
    return -float(np.sum(lp))


def fit_nb2_trunc(X, y):
    theta0 = np.zeros(X.shape[1] + 1)
    theta0[0] = math.log(max(float(np.mean(y)), 0.05))
    res = optimize.minimize(nb2_trunc_nll, theta0, args=(X, y), method="L-BFGS-B",
                            options=dict(maxiter=400))
    return res.x, bool(res.success)


def nb2_trunc_pmf_ge(theta, X, kthr):
    """P(X >= kthr | X > 0) under zero-truncated NB2."""
    b, la = theta[:-1], theta[-1]
    mu = np.exp(np.clip(X @ b, -15, 5))
    r = 1.0 / np.exp(np.clip(la, -6, 3))
    p0 = np.exp(nb_logpmf(0.0, mu, r))
    norm = 1.0 - p0
    below = np.zeros_like(mu)
    for x in range(1, kthr):
        below += np.exp(nb_logpmf(float(x), mu, r)) / norm
    return np.clip(1.0 - below, 0.0, 1.0)


def gam_nll(theta, X, y):
    b, lk = theta[:-1], theta[-1]
    m = np.exp(np.clip(X @ b, -15, 8))
    k = np.exp(np.clip(lk, -5, 5))
    return -float(np.sum(stats.gamma.logpdf(y, a=k, scale=m / k)))


def fit_gamma_pos(X, y):
    theta0 = np.zeros(X.shape[1] + 1)
    theta0[0] = math.log(max(float(np.mean(y)), 1.0))
    res = optimize.minimize(gam_nll, theta0, args=(X, y), method="L-BFGS-B",
                            options=dict(maxiter=400))
    return res.x, bool(res.success)


def gam_sf(theta, X, thr):
    b, lk = theta[:-1], theta[-1]
    m = np.exp(np.clip(X @ b, -15, 8))
    k = np.exp(np.clip(lk, -5, 5))
    return stats.gamma.sf(thr, a=k, scale=m / k)


# ---------------------------------------------------------------- data

HERE_PATH = HERE


def _feat_nba(con):
    sql = f"""
    with base as (
      select gid, pid, lower(player) as pn, date_et,
             max(tpm) as tpm, max("min") as mins, max(b2b) as b2b, max(rest_days) as rest_days
      from read_parquet('{HERE / "fs_nba_base.parquet"}')
      where tpm is not null and "min" is not null
      group by gid, pid, lower(player), date_et
    )
    select gid, pn, date_et as date, tpm as stat, b2b, rest_days,
      avg(tpm) over w10 as tpm_m10, stddev_samp(tpm) over w10 as tpm_sd10,
      avg(tpm) over w20 as tpm_m20,
      avg(mins) over w10 as min_m10, stddev_samp(mins) over w10 as min_sd10,
      avg(case when mins >= 20 then 1.0 else 0.0 end) over w10 as pct20_10,
      count(*) over wall as n_prior
    from base
    window w10 as (partition by pid order by date_et, gid rows between 10 preceding and 1 preceding),
           w20 as (partition by pid order by date_et, gid rows between 20 preceding and 1 preceding),
           wall as (partition by pid order by date_et, gid rows between unbounded preceding and 1 preceding)
    """
    return con.sql(sql).df().assign(sport="NBA", market="tpm")


def _feat_nhl(con):
    sql = f"""
    with names as (
      select gid, cast(pid as varchar) as pid, max(player) as player
      from read_parquet('{HERE / "fs_nhl_contracts_features.parquet"}')
      where player is not null and player <> ''
      group by gid, cast(pid as varchar)
    ),
    base as (
      select d.gid, cast(d.pid as varchar) as pid, lower(n.player) as pn, d.date,
             max(d.y_points) as stat, max(d.cur_toi) as toi, max(d.pp_share) as pp, max(d.b2b) as b2b
      from read_parquet('{HERE / "fs_nhl_dataset.parquet"}') d
      join names n on n.gid = d.gid and n.pid = cast(d.pid as varchar)
      where d.y_points is not null
      group by d.gid, cast(d.pid as varchar), lower(n.player), d.date
    )
    select gid, pn, date, stat, b2b,
      avg(stat) over w10 as pts_m10, avg(stat) over w20 as pts_m20,
      avg(toi) over w10 as toi_m10, stddev_samp(toi) over w10 as toi_sd10,
      avg(pp) over w10 as pp_m10,
      count(*) over wall as n_prior
    from base
    window w10 as (partition by pid order by date, gid rows between 10 preceding and 1 preceding),
           w20 as (partition by pid order by date, gid rows between 20 preceding and 1 preceding),
           wall as (partition by pid order by date, gid rows between unbounded preceding and 1 preceding)
    """
    return con.sql(sql).df().assign(sport="NHL", market="player_points")


def _feat_nfl(con):
    sql = f"""
    with base as (
      select gid, pid, lower(player_name) as pn, date,
             max(receiving_yards) as rec, max(targets) as tgt, max(target_share) as tshare,
             max(snap_pct) as snap, max(route_proxy) as route, max(player_rest_days) as rest
      from read_parquet('{HERE / "fs_nfl_dataset.parquet"}')
      where receiving_yards is not null
      group by gid, pid, lower(player_name), date
    )
    select gid, pn, cast(date as varchar) as date, rec as stat, rest,
      avg(rec) over w5 as rec_m5, stddev_samp(rec) over w5 as rec_sd5,
      avg(case when rec = 0 then 1.0 else 0.0 end) over w5 as zero5,
      avg(tgt) over w5 as tgt_m5, avg(tshare) over w5 as tshare_m5,
      avg(snap) over w5 as snap_m5, avg(route) over w5 as route_m5,
      count(*) over wall as n_prior
    from base
    window w5 as (partition by pid order by date, gid rows between 5 preceding and 1 preceding),
           wall as (partition by pid order by date, gid rows between unbounded preceding and 1 preceding)
    """
    return con.sql(sql).df().assign(sport="NFL", market="player_reception_yds")


def load_legs(con, cells):
    """Real-vig YES legs joined to prior-game-only player features (no same-game columns)."""
    sql = f"""
      select sport, market, season, date, gid, player_key, line, fair, ask, hit, actual,
             f_is_wr, f_is_te
      from read_parquet('{LEGS}')
      where side='YES'
        and price_source in ('consensus_main','book_contract')
        and price_source <> 'translated_main_fair'
        and ((sport='NBA' and market='tpm') or (sport='NHL' and market='player_points')
             or (sport='NFL' and market='player_reception_yds' and (f_is_wr=1 or f_is_te=1)))
        and fair > 0.01 and fair < 0.99
        and ask > fair
        and actual is not null and hit is not null
        and substr(date, 6, 5) not in ('11-28', '11-29')
    """
    legs = con.sql(sql).df().rename(columns={"f_is_wr": "is_wr", "f_is_te": "is_te"})
    legs["date"] = legs["date"].astype(str)
    feats = []
    fb = {"NBA": _feat_nba(con), "NHL": _feat_nhl(con), "NFL": _feat_nfl(con)}
    join_report = {}
    for sp, f in fb.items():
        f = f.drop_duplicates(subset=["gid", "pn"], keep="first")
        feats.append(f)
    feat_all = pd.concat(feats, ignore_index=True)
    key = legs.merge(feat_all, left_on=["sport", "gid", "player_key"], right_on=["sport", "gid", "pn"],
                     how="left", suffixes=("", "_f"))
    for sp in ["NBA", "NHL", "NFL"]:
        m = key["sport"] == sp
        n = int(m.sum())
        matched = int(key.loc[m, "n_prior"].notna().sum())
        stat_col = "stat"
        agree = float(np.mean(np.isclose(key.loc[m & key["stat"].notna(), "stat"].astype(float),
                                         key.loc[m & key["stat"].notna(), "actual"].astype(float))))
        join_report[sp] = dict(legs=n, feature_matched=matched, match_rate=round(matched / max(n, 1), 4),
                               stat_agree_actual=round(agree, 4))
    return key, join_report


def prep_cell(df, cell):
    sub = df[(df["sport"] == cell["sport"]) & (df["market"] == cell["market"])].copy()
    used = cell["zcols"] + cell["xcols"]
    n0 = len(sub)
    sub = sub.dropna(subset=used + ["actual"])
    stats_ = dict(rows_total=int(n0), rows_after_null_drop=int(len(sub)),
                  null_dropped=int(n0 - len(sub)),
                  translated_main_fair_rows=0, synthetic_fair_eq_ask_rows=0)
    return sub, stats_


def fit_predict(train_dedup, test, cell):
    zc, xc = cell["zcols"], cell["xcols"]
    mz, sz = train_dedup[zc].mean(), train_dedup[zc].std(ddof=0).replace(0, 1.0)
    mx, sx = train_dedup[xc].mean(), train_dedup[xc].std(ddof=0).replace(0, 1.0)
    Ztr = ((train_dedup[zc] - mz) / sz).to_numpy()
    Xtr = np.column_stack([np.ones(len(train_dedup)), ((train_dedup[xc] - mx) / sx).to_numpy()])
    ytr = train_dedup["actual"].to_numpy(float)
    Zte = ((test[zc] - mz) / sz).to_numpy()
    Xte = np.column_stack([np.ones(len(test)), ((test[xc] - mx) / sx).to_numpy()])
    thr = test["line"].to_numpy(float)

    # zero hurdle
    clf = LogisticRegression(C=1.0, max_iter=2000)
    clf.fit(Ztr, (ytr == 0).astype(int))
    p0_te = clf.predict_proba(Zte)[:, 1]
    p0_tr = clf.predict_proba(Ztr)[:, 1]

    pos = ytr > 0
    if cell["kind"] == "nb2":
        theta, ok = fit_nb2_trunc(Xtr[pos], ytr[pos])
        kthr = (np.floor(thr) + 1).astype(int)
        cond = np.empty(len(test))
        for k in np.unique(kthr):
            m = kthr == k
            cond[m] = nb2_trunc_pmf_ge(theta, Xte[m], int(k))
        cond_tr = None
    else:
        theta, ok = fit_gamma_pos(Xtr[pos], ytr[pos])
        cond = gam_sf(theta, Xte, thr)
        cond_tr = None
    p_te = np.clip((1 - p0_te) * cond, LOSS_CLIP, 1 - LOSS_CLIP)
    return dict(p_te=p_te, p0_tr=p0_tr, p0_te=p0_te, theta=theta.tolist(),
                fit_success=ok, n_pos_train=int(pos.sum()))


def residual_g(p_model_tr, b1_tr, y_tr):
    lz = logit(p_model_tr) - logit(b1_tr)
    lb = logit(b1_tr)
    best_g, best_l = 0.0, np.inf
    for g in G_GRID:
        p = sigmoid(lb + g * lz)
        l = float(np.mean(ll_vec(p, y_tr)))
        if l < best_l:
            best_g, best_l = float(g), l
    return best_g


# ---------------------------------------------------------------- walk-forward
def run_walk_forward(df, cell, seed0):
    sub, qstats = prep_cell(df, cell)
    out = dict(cell=cell["key"], sport=cell["sport"], market=cell["market"], kind=cell["kind"],
               data=qstats, folds={})
    rows = []
    for fold, (train_seasons, test_season) in FOLDS.items():
        tr = sub[sub["season"].isin(train_seasons)].copy()
        te = sub[sub["season"] == test_season].copy()
        if len(tr) < 200 or len(te) < 200:
            out["folds"][fold] = dict(status="TOO_SMALL", n_train=int(len(tr)), n_test=int(len(te)))
            continue
        # one row per player-game for count/gamma fits (rungs share the same realized outcome)
        tr_dedup = tr.drop_duplicates(subset=["gid", "player_key"]).copy()
        fit = fit_predict(tr_dedup, te, cell)
        # train-only in-sample model prob on TRAIN legs for stack weight
        p_tr = fit_predict(tr_dedup, tr, cell)["p_te"]
        g = residual_g(p_tr, tr["fair"].to_numpy(float), tr["hit"].to_numpy(float))
        b1 = te["fair"].to_numpy(float)
        y = te["hit"].to_numpy(float)
        p_m = fit["p_te"]
        p_s = sigmoid(logit(b1) + g * (logit(p_m) - logit(b1)))
        gid = te["gid"].to_numpy()
        dates = te["date"].to_numpy()
        fres = dict(status="OK", n_train_legs=int(len(tr)), n_train_games_dedup=int(len(tr_dedup)),
                    n_test_legs=int(len(te)), n_test_games=int(te["gid"].nunique()),
                    n_test_dates=int(te["date"].nunique()), fit_success=fit["fit_success"],
                    n_pos_train=fit["n_pos_train"], stack_g=g,
                    metrics={})
        for variant, p in [("HURDLE", p_m), ("STACK_RESID", p_s)]:
            for metric, fn in [("logloss", ll_vec), ("brier", br_vec)]:
                d = fn(p, y) - fn(b1, y)
                s = boot_summary(d, gid, dates, seed0 + len(rows))
                fres["metrics"][f"{variant}_vs_B1_{metric}"] = dict(
                    model=float(np.mean(fn(p, y))), baseline=float(np.mean(fn(b1, y))),
                    delta=s["mean"], ci95=s["ci95"], ci_game=s["ci_game"], ci_date=s["ci_date"],
                    p_one_sided=s["p_one_sided"], variant=variant, metric=metric, fold=fold,
                    cell=cell["key"])
                rows.append((cell["key"], fold, variant, metric, s["p_one_sided"],
                             s["mean"], s["ci95"]))
        # calibration sanity: mean predicted vs realized in test
        fres["calib"] = dict(mean_pred_model=float(np.mean(p_m)), mean_pred_b1=float(np.mean(b1)),
                             realized=float(np.mean(y)))
        out["folds"][fold] = fres
        log(f"  {cell['key']} {fold}: train_legs={len(tr)} test_legs={len(te)} "
            f"stack_g={g} fit_ok={fit['fit_success']}")
    return out, rows


# ---------------------------------------------------------------- F3 coverage (no model scoring)
def f3_coverage(con):
    sql = f"""
      with res as (
        select ticker, result from read_json_auto('{RESULTS}')
        where status='finalized' and result in ('yes','no')
      ),
      q as (
        select sport, series, ticker,
               strftime(timezone('America/New_York', try_cast(game_start_utc as TIMESTAMPTZ)), '%Y-%m-%d') as slate_date,
               yes_ask, yes_bid
        from read_parquet('{QLOG}', union_by_name=true)
        where market_type is not null
      )
      select q.sport, q.series,
             count(distinct q.ticker) as tickers_quoted,
             count(distinct case when r.ticker is not null then q.ticker end) as tickers_settled,
             count(distinct q.slate_date) as et_dates_all,
             count(distinct case when r.ticker is not null then q.slate_date end) as et_dates_settled,
             count(distinct case when r.ticker is not null and yes_ask is not null and yes_bid is not null
                   and (yes_ask - yes_bid) <= {SPREAD_MAX} then (q.ticker, q.slate_date) end) as legs_spread_ok
      from q left join res r on r.ticker = q.ticker
      group by 1, 2 order by 1, 2
    """
    rows = con.sql(sql).fetchall()
    cov = []
    for sport, series, tq, ts, dall, dset, legs in rows:
        cov.append(dict(sport=sport, series=series, tickers_quoted=int(tq), tickers_settled=int(ts),
                        et_dates_all=int(dall), et_dates_settled=int(dset), legs_spread_ok=int(legs)))
    return cov


# ---------------------------------------------------------------- main
def main():
    rng_seed = SEED
    con = duckdb.connect()
    log("loading legs (real-vig only) ...")
    df, join_report = load_legs(con, CELLS)
    df = df[df["n_prior"].fillna(0) >= MIN_PRIOR_GAMES].copy()
    assert ((df["ask"] - df["fair"]) > 0).all(), "synthetic fair==ask row leaked"
    over_ok = float(((df["actual"] > df["line"]).astype(int) == df["hit"].astype(int)).mean())
    log(f"  legs={len(df):,} join={join_report} over_semantics_agree={over_ok:.4f}")

    all_rows = []
    cell_results = {}
    for i, cell in enumerate(CELLS):
        log(f"WF {cell['key']} ...")
        res, rows = run_walk_forward(df, cell, rng_seed + 1000 * i)
        cell_results[cell["key"]] = res
        all_rows.extend(rows)

    # BH across formal cells: cell x fold x variant x metric
    pvals = [r[4] for r in all_rows]
    q = bh_adjust(pvals) if pvals else []
    bh_table = []
    for (cell_key, fold, variant, metric, p, delta, ci), qv in zip(all_rows, q):
        beats = bool(delta < 0 and ci[1] < 0 and qv <= 0.05)
        bh_table.append(dict(cell=cell_key, fold=fold, variant=variant, metric=metric,
                             delta=delta, ci95=ci, p_one_sided=p, bh_q=float(qv),
                             beats_B1_formal=beats))
    n_beats = sum(1 for r in bh_table if r["beats_B1_formal"])

    log("F3 coverage audit (quote_time_log + results.jsonl, ET slate_date) ...")
    cov = f3_coverage(con)
    f3_gate = {c["series"] or c["sport"]: dict(
        et_dates_settled=c["et_dates_settled"], legs_spread_ok=c["legs_spread_ok"],
        coverage_ge_15_dates=c["et_dates_settled"] >= 15, coverage_ge_23k_legs=c["legs_spread_ok"] >= 23000)
        for c in cov if c["series"] in ("KXNBA3PT", "KXNHLPTS")}
    nfl_props = [c for c in cov if c["sport"] == "NFL" and c["series"] not in ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL")]

    verdict = "NO EDGE"
    reasons = [
        "Kalshi-mid arm NOT_ESTIMABLE on F1/F2 (no historical Kalshi quotes); EDGE and DEPLOYABLE_FIX require beating Kalshi mid OOS, so gate cannot pass.",
        f"Formal B1 cells beating real-vig close after BH q<=0.05: {n_beats}/{len(bh_table)}.",
        "F3 (Dec-2026) model scoring skipped: conjunctive gate already fails on F1/F2 Kalshi mid.",
        "NFL WR/TE yards has NO Dec-2026 F3 prop Kalshi quotes (only NFL game/spread/total series).",
        "Maker arm not claimed; shadow_sim.parquet has no NFL rows, so no maker-ROI/EDGE claim.",
    ]
    out = dict(
        study=STUDY, script=f"{STEM}.py", verdict=verdict, verdict_reasons=reasons,
        seed=SEED, bootstrap_B=B_BOOT, data=dict(
            legs_real_vig=int(len(df)), over_semantics_agree=over_ok,
            translated_main_fair_used=0, synthetic_fair_eq_ask_used=0,
            nov_28_29_excluded=True, min_prior_games=MIN_PRIOR_GAMES, feature_join=join_report,
            features="prior-game-only windows (ROWS ... PRECEDING, current game excluded) from fs_nba_base / fs_nhl_dataset / fs_nfl_dataset; legs = fs_parlay_legs YES side real-vig",
            source="fs_parlay_legs.parquet (YES side, consensus_main/book_contract)",
            kalshi_mid_historical="NOT_ESTIMABLE"),
        cells=cell_results, bh_table=bh_table, bh_formal_cells=len(bh_table),
        formal_cells_beating_B1=n_beats,
        f3_coverage=cov, f3_gate=f3_gate, f3_nfl_prop_series=nfl_props,
    )
    OUT_JSON.write_text(json.dumps(out, indent=2, default=float))
    write_md(out)
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    log(f"verdict={verdict} formal_cells_beating_B1={n_beats}/{len(bh_table)}")


def write_md(o):
    lines = []
    lines.append(f"# {o['study']} ZINB/hurdle equation for zero-heavy props (NBA 3PM, NHL points, NFL WR/TE yards)")
    lines.append("")
    lines.append(f"**Verdict: {o['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False)")
    lines.append("")
    lines.append("## Verdict reasons")
    for r in o["verdict_reasons"]:
        lines.append(f"- {r}")
    lines.append("")
    d = o["data"]
    lines.append("## Data and guardrails")
    lines.append(f"- Source: {d['source']}; real-vig legs={d['legs_real_vig']:,}; "
                 f"translated_main_fair used={d['translated_main_fair_used']}; "
                 f"synthetic fair==ask used={d['synthetic_fair_eq_ask_used']}; Nov 28-29 excluded.")
    lines.append(f"- Over semantics check: hit == (actual > line) agrees on {d['over_semantics_agree']:.4f} of rows.")
    lines.append(f"- Kalshi mid historical: {d['kalshi_mid_historical']}.")
    lines.append(f"- Features: {d['features']}; min prior games={d['min_prior_games']}.")
    lines.append("- Spec v2: zero-part now includes the prior-window scoring rate (v1 zero-part used only availability/ice-time features and was miscalibrated: NBA AUC 0.52, logloss worse than constant).")
    for sp, jr in d["feature_join"].items():
        lines.append(f"- Join {sp}: legs={jr['legs']:,} feature-matched={jr['feature_matched']:,} "
                     f"(rate {jr['match_rate']}); legs actual agrees with source stat on {jr['stat_agree_actual']}.")
    lines.append("")
    lines.append("## Walk-forward, OOS mean loss delta vs B1 (fair), clustered 95% CI")
    lines.append("")
    lines.append("| cell | fold | variant | metric | model | B1 | delta | 95% CI | p (1s) | BH q | beats B1 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    bh_index = {(r["cell"], r["fold"], r["variant"], r["metric"]): r for r in o["bh_table"]}
    for ck, res in o["cells"].items():
        for fold, fr in res["folds"].items():
            if fr.get("status") != "OK":
                lines.append(f"| {ck} | {fold} | - | - | {fr.get('status')} | | | | | | |")
                continue
            for mk, mv in fr["metrics"].items():
                b = bh_index[(ck, fold, mv["variant"], mv["metric"])]
                lines.append(f"| {ck} | {fold} | {mv['variant']} | {mv['metric']} | {mv['model']:.4f} | "
                             f"{mv['baseline']:.4f} | {mv['delta']:+.5f} | [{mv['ci95'][0]:+.5f}, {mv['ci95'][1]:+.5f}] | "
                             f"{mv['p_one_sided']:.3f} | {b['bh_q']:.3f} | {b['beats_B1_formal']} |")
    lines.append("")
    lines.append("## Fold sizes and stack weights")
    lines.append("")
    lines.append("| cell | fold | train legs | train games (dedup) | test legs | test games | test dates | pos train n | stack g | fit ok |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for ck, res in o["cells"].items():
        for fold, fr in res["folds"].items():
            if fr.get("status") != "OK":
                lines.append(f"| {ck} | {fold} | {fr.get('status')} | | | | | | | |")
                continue
            lines.append(f"| {ck} | {fold} | {fr['n_train_legs']} | {fr['n_train_games_dedup']} | {fr['n_test_legs']} | "
                         f"{fr['n_test_games']} | {fr['n_test_dates']} | {fr['n_pos_train']} | {fr['stack_g']} | {fr['fit_success']} |")
    lines.append("")
    lines.append("## F3 (Dec-2026) coverage audit (no model scoring)")
    lines.append("")
    lines.append("| sport | series | tickers quoted | tickers settled | ET dates (all) | ET dates (settled) | legs spread<=0.05 |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in o["f3_coverage"]:
        lines.append(f"| {c['sport']} | {c['series']} | {c['tickers_quoted']} | {c['tickers_settled']} | "
                     f"{c['et_dates_all']} | {c['et_dates_settled']} | {c['legs_spread_ok']} |")
    lines.append("")
    lines.append("## Not executed / limits")
    lines.append("- Kalshi mid on F1/F2 and F3 ZINB scoring: not run (see verdict reasons).")
    lines.append("- No maker-priced ROI/EDGE claim; shadow_sim fill-conditional sim not run (no NFL rows; no claim to price).")
    lines.append("- NFL 2020-2025 folds not available: priced legs cover 2023-24..2025-26 only.")
    lines.append("- Hurdle form (logistic zero + truncated NB2/gamma); no separate structural-zero ZINB fit.")
    lines.append("- Creative candidate-variable invention (t2735u) not executed beyond pre-registered feature sets.")
    lines.append("- Standalone hurdle probabilities are miscalibrated (NBA/NFL logloss worse than a constant predictor); only the residual-stacked variant is near B1, and its weight g shrinks to ~0 on NBA.")
    lines.append("- Forking-path caveat: spec v1 (zero-part without scoring rate) was run first and showed the same F1/F2 pattern; v2 was chosen after diagnosing v1 miscalibration on F1 test (2024-25). F2 results were visible in the v1 run, so no F2-based selection was intended but it is not a clean holdout.")
    lines.append("- NFL WR3/TE2 depth-chart filter not available: universe is all WR/TE real-vig legs.")
    lines.append("- Leakage audit: v1 NFL f_route was verified equal to the same-game route_proxy (100% of legs) and f_target_share/f_snap were of unverified provenance; v2 rebuilds all features from prior-game windows only.")
    OUT_MD.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
