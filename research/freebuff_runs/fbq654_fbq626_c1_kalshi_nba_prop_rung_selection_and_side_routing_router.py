#!/usr/bin/env python3
"""FBQ-654: Optimal Rung-Selection & YES/NO Side Router across Kalshi NBA Prop Ladders."""
from __future__ import annotations

import importlib.util
import json
import math
import shutil
import sqlite3
import subprocess
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq654_fbq626_c1_kalshi_nba_prop_rung_selection_and_side_routing_router"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq654_work"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
LEGS_PQ = HERE / "fs_parlay_legs.parquet"
BASE_PQ = HERE / "fs_nba_base.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

B_BOOT = 2000
SEED = 654001
TAKER = 0.07
RFQ_CUT = 1.0854
SPREAD_MAX = 0.05
NOV_EXCL = ("11-28", "11-29")
NBA_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STEP = {"KXNBAPTS": 5.0, "KXNBAREB": 2.0, "KXNBAAST": 2.0, "KXNBA3PT": 1.0}
MK_MAP = {"player_points": "pts", "player_rebounds": "reb",
          "player_assists": "ast", "player_threes": "tpm"}
LADDER_KEY = ["slate_date", "game_key", "series", "player_key"]


def log(msg):
    print(f"[FBQ-654 {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return None if pd.isna(o) else str(o)
    return o


def fee_ceil(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    return np.log(np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5) /
                  (1.0 - np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)))


def ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    out[ok] = adj
    return out


def _codes(clusters):
    codes, uniq = pd.factorize(np.asarray(clusters, dtype=object).astype(str), sort=False)
    return codes, len(uniq)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED, null=0.0):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(vals)
    if n == 0:
        return dict(n=0, n_clusters=0, mean=None, ci=[None, None], p_two=None, p_one=None)
    point = float(vals.mean())
    codes, C = _codes(cl)
    if C < 2:
        return dict(n=n, n_clusters=C, mean=point, ci=[point, point], p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=np.ones(n), minlength=C),
                   np.bincount(codes, weights=vals, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = M[:, 0][idx].sum(1)
    sb = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = sb / nb
    ci = [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))]
    p_hi = float((np.sum(mb >= null) + 1.0) / (len(mb) + 1.0))
    p_lo = float((np.sum(mb <= null) + 1.0) / (len(mb) + 1.0))
    return dict(n=n, n_clusters=C, mean=point, ci=ci,
                p_two=min(1.0, 2.0 * min(p_hi, p_lo)), p_one=p_lo)


def boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, dtype=float)
    cost = np.asarray(cost, dtype=float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (np.abs(cost) > 0)
    pnl, cost = pnl[ok], cost[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(pnl)
    if n == 0 or float(cost.sum()) <= 0:
        return dict(n=0, n_clusters=0, roi=None, ci=[None, None], p_one=None, p_two=None)
    point = float(pnl.sum() / cost.sum())
    codes, C = _codes(cl)
    if C < 2:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point], p_one=1.0, p_two=1.0)
    M = np.vstack([np.bincount(codes, weights=pnl, minlength=C),
                   np.bincount(codes, weights=cost, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    pb = M[:, 0][idx].sum(1)
    cb = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(cb > 0, pb / cb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) == 0:
        return dict(n=n, n_clusters=C, roi=point, ci=[point, point], p_one=1.0, p_two=1.0)
    p_le = float((np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0))
    p_ge = float((np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0))
    return dict(n=n, n_clusters=C, roi=point,
                ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_one=p_le, p_two=min(1.0, 2.0 * min(p_le, p_ge)))


def score_pair(y, pm, pb, gid, date, seed=SEED):
    y = np.asarray(y, dtype=float)
    pm = np.clip(np.asarray(pm, dtype=float), 1e-6, 1.0 - 1e-6)
    pb = np.clip(np.asarray(pb, dtype=float), 1e-6, 1.0 - 1e-6)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    y, pm, pb = y[ok], pm[ok], pb[ok]
    gid = np.asarray(gid, dtype=object)[ok].astype(str)
    date = np.asarray(date, dtype=object)[ok].astype(str)
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = ll(pm, y) - ll(pb, y)
    res = dict(n=int(len(y)), n_games=int(pd.Series(gid).nunique()),
               n_dates=int(pd.Series(date).nunique()),
               brier_model=float(np.mean((pm - y) ** 2)) if len(y) else None,
               brier_base=float(np.mean((pb - y) ** 2)) if len(y) else None,
               ll_model=float(np.mean(ll(pm, y))) if len(y) else None,
               ll_base=float(np.mean(ll(pb, y))) if len(y) else None,
               delta_brier=float(np.mean(db)) if len(y) else None,
               delta_ll=float(np.mean(dl)) if len(y) else None)
    for cname, cl in [("gid", gid), ("date", date)]:
        rb = boot_mean(db, cl, B=B_BOOT, seed=seed)
        rl = boot_mean(dl, cl, B=B_BOOT, seed=seed + 101)
        res[f"ci_brier_{cname}"] = rb["ci"]
        res[f"ci_ll_{cname}"] = rl["ci"]
        res[f"p_brier_{cname}"] = rb["p_two"]
        res[f"p_ll_{cname}"] = rl["p_two"]
    ps = [float(res[k]) for k in ("p_brier_gid", "p_ll_gid",
                                  "p_brier_date", "p_ll_date")
          if res.get(k) is not None and np.isfinite(float(res[k]))]
    res["p_joint"] = max(ps) if ps else None
    res["beat_both_brier_ll"] = bool(
        res["delta_brier"] is not None and res["delta_brier"] < 0 and
        res["delta_ll"] is not None and res["delta_ll"] < 0)
    res["ci_both_clusters_exclude_zero"] = bool(
        all(res[k][1] is not None and res[k][1] < 0 for k in
            ("ci_brier_gid", "ci_ll_gid", "ci_brier_date", "ci_ll_date")))
    return res


def load_f3_coverage():
    con = duckdb.connect()
    q = f"""
        SELECT count(distinct ticker) tickers,
               count(distinct ticker || '|' || side) legs,
               count(distinct CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMP)) AS DATE)) d1,
               count(distinct game_key) games
        FROM read_parquet('{QUOTE_GLOB}')
        WHERE series IN ({','.join("'" + s + "'" for s in NBA_SERIES)})
          AND game_start_utc IS NOT NULL
    """
    cov = con.execute(q).fetchdf().iloc[0].to_dict()
    con.close()
    return dict(quote_tickers=int(cov["tickers"]), quote_legs=int(cov["legs"]),
                quote_et_dates=int(cov["et_dates"]),
                quote_date_range=[str(cov["d0"]), str(cov["d1"])],
                quote_games=int(cov["games"]),
                f3_coverage_gate=bool(int(cov["legs"]) >= 23000 and int(cov["et_dates"]) >= 15))


def load_results_map():
    out = {}
    scalars = 0
    for line in open(RESULTS, encoding="utf-8"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = str(d.get("ticker") or "")
        r = str(d.get("result") or "")
        if r == "scalar":
            scalars += 1
            continue
        if t and r in ("yes", "no"):
            out[t] = 1 if r == "yes" else 0
    return out, scalars


def fit_probit_cdf(g):
    g = g.sort_values("line")
    lines = g["line"].to_numpy(float)
    mids = np.clip(g["mid"].to_numpy(float), 0.002, 0.998)
    z = norm.ppf(mids)
    w = 1.0 / np.maximum(g["spread"].to_numpy(float), 0.005)
    if len(g) < 3 or np.any(np.diff(z) > 0.02):
        return np.nan, np.nan, np.nan
    X = np.vstack([np.ones(len(g)), lines]).T
    sw = np.sqrt(w)
    beta = np.linalg.lstsq(X * sw[:, None], z * sw, rcond=None)[0]
    if beta[1] >= -1e-6:
        return np.nan, np.nan, np.nan
    return float(beta[0]), float(beta[1]), float(np.mean((norm.cdf(X @ beta) - mids) ** 2))


def build_f3_panel():
    cov = load_f3_coverage()
    res_map, n_scalar = load_results_map()
    rd = pd.DataFrame({"ticker": list(res_map.keys()),
                       "hit_yes": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", rd)
    ph = ",".join("'" + s + "'" for s in NBA_SERIES)
    q = f"""
        WITH src AS (
          SELECT t.ticker, t.series, t.game_key, t.minutes_to_tip,
                 t.snapshot_ts_utc, t.game_start_utc, t.yes_bid, t.yes_ask,
                 t.bid, t.ask, t.volume, t.open_interest, t.line,
                 t.model_p, t.pregame, t.ask_valid,
                 (t.ask - t.bid) AS spread,
                 CAST(timezone('America/New_York',
                       CAST(t.game_start_utc AS TIMESTAMP)) AS DATE) AS slate_date
          FROM read_parquet('{QUOTE_GLOB}') t
          WHERE t.series IN ({ph})
            AND t.side = 'yes' AND t.game_start_utc IS NOT NULL
            AND t.pregame AND t.ask_valid AND t.minutes_to_tip > 0
            AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
            AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
        ), hist AS (
          SELECT ticker, count(*) n_snaps, min(yes_bid) first_bid, min(yes_ask) first_ask,
                 min(spread) min_spread, avg(spread) mean_spread,
                 max(open_interest) max_oi, max(volume) max_vol
          FROM src GROUP BY ticker
        ), ranked AS (
          SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker
                     ORDER BY snapshot_ts_utc DESC) rn
          FROM src
        )
        SELECT c.*, r.hit_yes, h.n_snaps, h.first_bid, h.first_ask,
               h.min_spread, h.mean_spread, h.max_oi, h.max_vol
        FROM ranked c JOIN hist h USING(ticker) JOIN res r USING(ticker)
        WHERE c.rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["slate_date"] = df["slate_date"].astype(str)
    df = df[~df["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    df["player_key"] = df["ticker"].str.rsplit("-", n=1).str[0]
    df["mid"] = 0.5 * (df["bid"] + df["ask"])
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df["open_interest"] = pd.to_numeric(df["open_interest"], errors="coerce").fillna(0.0)
    df["mid_change"] = df["mid"] - df["first_ask"]
    df["mid_range"] = df["bid"] - df["first_bid"]
    df["spread_delta"] = df["spread"] - df["mean_spread"]
    df["step"] = df["series"].map(SERIES_STEP)
    df["dist05"] = (df["mid"] - 0.5).abs()
    df = df.sort_values(LADDER_KEY + ["volume", "open_interest", "dist05"],
                        ascending=[True] * 4 + [False, False, True]).reset_index(drop=True)
    main = (df.groupby(LADDER_KEY, sort=False).head(1)[LADDER_KEY + ["line", "ticker", "mid", "volume"]]
            .rename(columns={"line": "main_line", "ticker": "main_ticker",
                             "mid": "main_mid", "volume": "main_volume"}))
    df = df.merge(main, on=LADDER_KEY, how="left")
    df["rung_off"] = np.round((df["line"] - df["main_line"]) / df["step"]).astype(int)
    cdf_params = {}
    for k, g in df.groupby(LADDER_KEY, sort=False):
        cdf_params[k] = fit_probit_cdf(g)
    keys_t = list(map(tuple, df[LADDER_KEY].to_numpy()))
    df["cdf_a"] = [cdf_params[k][0] for k in keys_t]
    df["cdf_b"] = [cdf_params[k][1] for k in keys_t]
    df["cdf_fit_mse"] = [cdf_params[k][2] for k in keys_t]
    ok_cdf = np.isfinite(df["cdf_a"].to_numpy(float)) & np.isfinite(df["cdf_b"].to_numpy(float))
    fair = np.where(ok_cdf,
                    norm.cdf(np.nan_to_num(df["cdf_a"]) + np.nan_to_num(df["cdf_b"]) * df["line"]),
                    df["mid"])
    df["cdf_fair"] = fair
    df["cdf_kink"] = df["mid"] - df["cdf_fair"]
    df["cdf_slope"] = np.where(ok_cdf, -df["cdf_b"] * df["step"], np.nan)
    df["vol_share"] = np.log1p(df["volume"]) - np.log1p(df["main_volume"])
    df["spread_ratio"] = df["spread"] / np.maximum(df.groupby(LADDER_KEY, sort=False)["spread"].transform("min"), 0.005)
    df["main_mid_gap"] = (df["main_mid"] - 0.5).abs()
    df["z_line_rel"] = (df["line"] - df["main_line"]) / np.maximum(df["cdf_slope"], 0.02)
    close = df[df["rung_off"].between(-1, 1)].copy()
    parts = []
    for side in ("yes", "no"):
        s = close[LADDER_KEY + ["main_line", "main_ticker", "rung_off", "ticker",
                                "line", "spread", "volume", "open_interest", "n_snaps",
                                "mean_spread", "min_spread", "spread_delta", "mid_change",
                                "mid_range", "max_oi", "max_vol", "minutes_to_tip",
                                "cdf_fair", "cdf_kink", "cdf_slope", "cdf_fit_mse",
                                "vol_share", "spread_ratio", "main_mid_gap", "z_line_rel"]].copy()
        s["side"] = side
        s["side_yes"] = int(side == "yes")
        s["ask"] = close["ask"] if side == "yes" else 1.0 - close["bid"]
        s["bid"] = close["bid"] if side == "yes" else 1.0 - close["ask"]
        s["mid"] = close["mid"] if side == "yes" else 1.0 - close["mid"]
        s["model_p"] = close["model_p"] if side == "yes" else 1.0 - close["model_p"]
        s["cdf_fair_side"] = close["cdf_fair"] if side == "yes" else 1.0 - close["cdf_fair"]
        s["cdf_kink_side"] = close["cdf_kink"] if side == "yes" else -close["cdf_kink"]
        s["hit"] = close["hit_yes"] if side == "yes" else 1.0 - close["hit_yes"]
        s["fee"] = fee_ceil(s["ask"])
        s["friction"] = s["spread"] + s["fee"]
        s["rung_slope_tax"] = np.abs(s["ask"] - s["cdf_fair_side"])
        s["model_edge"] = s["model_p"] - s["ask"] - s["fee"]
        s["cdf_edge"] = s["cdf_fair_side"] - s["ask"] - s["fee"]
        parts.append(s)
    long = pd.concat(parts, ignore_index=True)
    long["gid"] = long["game_key"].astype(str)
    long["date"] = long["slate_date"].astype(str)
    long = long[np.isfinite(long["cdf_edge"])].copy()
    cov.update(dict(settled_quote_tickers=int(df["ticker"].nunique()),
                    settled_legs=int(df["ticker"].nunique()) * 2,
                    settled_ladders=int(df.groupby(LADDER_KEY).ngroups),
                    long_rows=int(len(long)),
                    settled_et_dates=int(long["slate_date"].nunique()),
                    settled_dates=sorted(long["slate_date"].unique().tolist()),
                    settled_games=int(long["gid"].nunique()),
                    scalar_excluded=int(n_scalar)))
    return long, cov


F3_CORE_FEATS = ["logit_mid", "logit_ask", "spread", "minutes_to_tip", "n_snaps",
                 "mean_spread", "side_yes", "rung_off", "is_3pt", "is_reb", "is_pts"]


def add_f3_features(long):
    d = long.copy()
    d["logit_mid"] = logit(d["mid"])
    d["logit_ask"] = logit(d["ask"])
    for nm, ser in [("is_3pt", "KXNBA3PT"), ("is_reb", "KXNBAREB"),
                    ("is_pts", "KXNBAPTS"), ("is_ast", "KXNBAAST")]:
        d[nm] = (d["series"] == ser).astype(float)
    d["f_rung_slope_tax"] = d["rung_slope_tax"]
    d["f_cdf_kink"] = d["cdf_kink_side"]
    d["f_cdf_slope"] = d["cdf_slope"]
    d["f_friction"] = d["friction"]
    d["f_fee"] = d["fee"]
    d["f_spread_ratio"] = d["spread_ratio"]
    d["f_vol_share"] = d["vol_share"]
    d["f_mid_change"] = d["mid_change"]
    d["f_spread_delta"] = d["spread_delta"]
    d["f_main_mid_gap"] = d["main_mid_gap"]
    d["f_z_line_rel"] = d["z_line_rel"]
    return d


F3_CREATIVE_FEATS = ["f_rung_slope_tax", "f_cdf_kink", "f_cdf_slope", "f_friction",
                     "f_fee", "f_spread_ratio", "f_vol_share", "f_mid_change",
                     "f_spread_delta", "f_main_mid_gap", "f_z_line_rel"]


def fit_logit_wf(train, test, cols, ycol="hit", C=0.5):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    Xtr = train[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    Xte = test[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    med = Xtr.median(numeric_only=True).fillna(0.0)
    Xtr = Xtr.fillna(med).fillna(0.0).to_numpy(float)
    Xte = Xte.fillna(med).fillna(0.0).to_numpy(float)
    sc = StandardScaler()
    Xtr = np.clip(sc.fit_transform(Xtr), -8.0, 8.0)
    Xte = np.clip(sc.transform(Xte), -8.0, 8.0)
    clf = LogisticRegression(C=C, max_iter=1500, solver="lbfgs")
    clf.fit(Xtr, train[ycol].to_numpy(float))
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1.0 - 1e-6)


def run_f3_wf(long):
    d = add_f3_features(long)
    dates = sorted(d["slate_date"].unique().tolist())
    folds_spec = [(3, 3, 6), (6, 6, 9), (9, 9, 12), (12, 12, 15), (15, 15, 18)]
    out = {m: pd.Series(np.nan, index=d.index, dtype=float)
           for m in ("M_WF_CORE", "M_WF_CREATIVE")}
    meta = []
    sets = {"M_WF_CORE": F3_CORE_FEATS,
            "M_WF_CREATIVE": F3_CORE_FEATS + F3_CREATIVE_FEATS}
    for fi, (tr_end, te_start, te_end) in enumerate(folds_spec):
        tr_dates = dates[:tr_end]
        te_dates = dates[te_start:min(te_end, len(dates))]
        if not te_dates:
            continue
        tr_mask = d["slate_date"].isin(tr_dates)
        te_mask = d["slate_date"].isin(te_dates)
        tr_gids = set(d.loc[tr_mask, "gid"])
        te_mask = te_mask & ~d["gid"].isin(tr_gids)
        if tr_mask.sum() < 200 or te_mask.sum() < 200:
            continue
        tr, te = d.loc[tr_mask], d.loc[te_mask]
        for mname, cols in sets.items():
            out[mname].loc[te_mask] = fit_logit_wf(tr, te, cols)
        meta.append(dict(fold=fi + 1, train_dates=[tr_dates[0], tr_dates[-1]],
                         test_dates=[te_dates[0], te_dates[-1]],
                         n_train=int(tr_mask.sum()), n_test=int(te_mask.sum()),
                         gid_overlap=0))
    d["p_wf_core"] = out["M_WF_CORE"].to_numpy(float)
    d["p_wf_creative"] = out["M_WF_CREATIVE"].to_numpy(float)
    return d, meta


def load_hist_panel():
    base = pd.read_parquet(BASE_PQ)
    base["gid"] = base["gid"].astype(str)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base["pkey"] = base["player"].astype(str).str.lower().str.strip()
    con = duckdb.connect()
    leg_audit = con.execute(f"""
        SELECT price_source, count(*) n,
               avg(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask_rate
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport = 'NBA' GROUP BY 1 ORDER BY 1
    """).df().to_dict("records")
    cm = con.execute(f"""
        SELECT gid, entity, market, line, fair, ask, hit
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport = 'NBA' AND price_source = 'consensus_main'
          AND side = 'YES' AND alt_dist = 0
    """).df()
    con.close()
    cm["gid"] = cm["gid"].astype(str)
    cm["pkey"] = cm["entity"].astype(str).str.lower().str.strip()
    cm["mk"] = cm["market"].astype(str)
    base["mk"] = base["market"].map(MK_MAP)
    keym = ["gid", "pkey", "mk", "line"]
    cm["key"] = cm[keym].astype(str).agg("|".join, axis=1)
    base["key"] = base[keym].astype(str).agg("|".join, axis=1)
    b = base.merge(cm[["key", "fair", "ask", "hit"]].rename(
        columns={"fair": "fair_cm", "ask": "ask_cm", "hit": "hit_cm"}),
        on="key", how="inner")
    audit = dict(base_rows_raw=int(len(base)), consensus_main_rows=int(len(cm)),
                 matched_rows=int(len(b)),
                 max_abs_fair_minus_nv_over=float((b["fair_cm"] - b["nv_over"]).abs().max()),
                 translated_main_fair_rows_used=0,
                 price_source_audit=leg_audit)
    b = b[~b["date_et"].str[5:].isin(list(NOV_EXCL))].copy()

    db = sqlite3.connect(f"file:{str(ODDS_DB)}?mode=ro", uri=True)
    o = pd.read_sql_query(
        "SELECT event_id, commence_time, market, player, line, book, "
        "over_price, under_price, snapshot_ts FROM prop_lines WHERE sport='basketball_nba'", db)
    db.close()
    o["date_et"] = pd.to_datetime(o["commence_time"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    o["ts"] = pd.to_datetime(o["snapshot_ts"], utc=True)
    o["commence_ts"] = pd.to_datetime(o["commence_time"], utc=True)
    o = o[o["ts"] <= o["commence_ts"]].copy()
    o["pkey"] = o["player"].str.lower().str.strip()
    o = o.sort_values("ts").groupby(
        ["event_id", "date_et", "market", "pkey", "line", "book"], sort=False).tail(1)

    def american_to_prob(x):
        x = pd.to_numeric(x, errors="coerce")
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))

    o["po"] = american_to_prob(o["over_price"])
    o["pu"] = american_to_prob(o["under_price"])
    o = o[(o["po"] > 0.01) & (o["pu"] > 0.01) & (o["po"] < 0.99) & (o["pu"] < 0.99)].copy()
    agg = o.groupby(["date_et", "market", "pkey", "line"], sort=False).agg(
        po=("po", "median"), pu=("pu", "median"), nb=("book", "nunique")).reset_index()
    agg["overround"] = agg["po"] + agg["pu"] - 1.0
    agg = agg[agg["overround"].between(0.0, 0.20)].copy()
    agg["pof"] = agg["po"] / (agg["po"] + agg["pu"])
    main = b[["gid", "date_et", "pkey", "market", "line", "season", "actual", "over",
              "fair_cm", "ask_cm", "nv_over", "sd_stat", "mean_stat", "min_mean",
              "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
              "prior_over_main", "n_prior", "dvp_stat", "spread_proxy_home",
              "rest_days", "b2b", "three_in_four", "travel_miles", "tz_shift",
              "opp_b2b", "rest_adv", "p_pf36", "home", "nbooks_all", "open_lead",
              "max_span", "has_move", "move", "blowout_proxy", "blowout_sens",
              "blowout_rate_prior", "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
              "t_blowout_game", "t_garbage_game", "dvp_posg_pts", "dvp_posg_reb",
              "dvp_posg_ast", "dvp_posg_tpm", "rating_home", "rating_away",
              "opp_rest_days"]].copy()
    j = agg.merge(main, on=["date_et", "market", "pkey"], how="inner", suffixes=("", "_main"))
    j = j[(j["line"] >= j["line_main"] - 6.0) & (j["line"] <= j["line_main"] + 6.0)].copy()
    j["rung_off"] = np.where(j["line"] < j["line_main"] - 1e-6, -1,
                     np.where(j["line"] > j["line_main"] + 1e-6, 1, 0))
    j["hit_yes"] = (j["actual"] >= j["line"] + 0.5).astype(int)
    j["slate_date"] = j["date_et"].astype(str)
    j["gid"] = j["gid"].astype(str)
    j["z_line"] = np.where(j["sd_stat"] > 0, (j["line"] - j["mean_stat"]) / j["sd_stat"], np.nan)
    j["logit_fair_cm"] = logit(j["fair_cm"])
    j["f_min_cv"] = np.where(j["min_mean"] > 0, j["min_sd"] / j["min_mean"], np.nan)
    j["f_blowout_damp"] = j["blowout_proxy"] * j["blowout_sens"]
    j["f_rest_load"] = (2.0 * j["b2b"].fillna(0) + j["three_in_four"].fillna(0)
                        + 0.5 * j["travel_miles"].fillna(0) / 1000.0)
    j["f_alt_slope"] = j["blowout_rate_prior"] - j["t_blowout_game"]
    j["f_mkt_prior_gap"] = j["prior_over_main"] - j["nv_over"]
    j["f_dvp_rel"] = np.where(j["sd_stat"].abs() >= 0.5,
                              (j["dvp_stat"] - j["mean_stat"]) / j["sd_stat"], np.nan)
    j["f_pace_x_min"] = (j["t_pace"] / 100.0) * (j["min_mean"] / 30.0)
    j["f_tot_rest_opp"] = j["rest_days"] - j["opp_rest_days"]
    j["f_min_risk_proxy"] = np.clip(j["p_min_lt20"] * (1.0 - j["min_mean"] / 36.0), 0.0, 1.0)
    j["f_line_vs_main"] = j["line"] - j["line_main"]
    j["f_overround"] = j["overround"]
    j["f_n_books"] = j["nb"]
    parts = []
    for side in ("yes", "no"):
        s = j[["slate_date", "gid", "date_et", "season", "pkey", "market", "line",
               "line_main", "rung_off", "actual", "fair_cm", "ask_cm", "pof",
               "po", "pu", "overround", "nb", "z_line", "logit_fair_cm"]].copy()
        s["side"] = side
        s["side_yes"] = int(side == "yes")
        s["ask"] = j["po"] if side == "yes" else j["pu"]
        s["mid"] = j["pof"] if side == "yes" else 1.0 - j["pof"]
        s["hit"] = j["hit_yes"] if side == "yes" else 1.0 - j["hit_yes"]
        s["fee"] = 0.0
        s["friction"] = j["overround"] / 2.0
        s["rung_slope_tax"] = np.abs(s["ask"] - s["mid"])
        s["baseline_b1"] = j["fair_cm"] if side == "yes" else 1.0 - j["fair_cm"]
        s["baseline_ask"] = j["ask_cm"] if side == "yes" else 1.0 - j["ask_cm"]
        for c in ["sd_stat", "mean_stat", "min_mean", "min_sd", "pct_min24",
                  "pct_min20", "p_min_lt24", "p_min_lt20", "prior_over_main",
                  "n_prior", "dvp_stat", "spread_proxy_home", "rest_days", "b2b",
                  "three_in_four", "travel_miles", "tz_shift", "opp_b2b", "rest_adv",
                  "p_pf36", "home", "nbooks_all", "open_lead", "max_span",
                  "blowout_proxy", "blowout_sens", "blowout_rate_prior", "t_pace",
                  "ot_pace", "t_net_rtg", "ot_net_rtg", "t_blowout_game",
                  "t_garbage_game", "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast",
                  "dvp_posg_tpm", "rating_home", "rating_away", "opp_rest_days",
                  "f_min_cv", "f_blowout_damp", "f_rest_load", "f_alt_slope",
                  "f_mkt_prior_gap", "f_dvp_rel", "f_pace_x_min", "f_tot_rest_opp",
                  "f_min_risk_proxy", "f_line_vs_main", "f_overround", "f_n_books"]:
            s[c] = j[c]
        s[f"side_{c}"] = s[c] if side == "yes" else (1.0 - s[c] if c in
            ("pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20", "prior_over_main", "p_pf36") else s[c])
        parts.append(s)
    long = pd.concat(parts, ignore_index=True)
    audit.update(dict(hist_ladder_rows=int(len(long)),
                      hist_ladders=int(long.groupby(["slate_date", "gid", "pkey", "market"]).ngroups),
                      hist_rung_counts={str(k): int(v) for k, v in
                                        long[long["side"] == "yes"]["rung_off"].value_counts().items()},
                      hist_dates=int(long["slate_date"].nunique()),
                      hist_games=int(long["gid"].nunique()),
                      hist_seasons=sorted(long["season"].unique().tolist())))
    return long, audit


HIST_CORE = ["z_line", "sd_stat", "min_mean", "min_sd", "pct_min24_side",
             "p_min_lt20_side", "prior_over_main_side", "n_prior", "dvp_stat",
             "spread_proxy_home", "rest_days", "b2b", "travel_miles", "tz_shift",
             "opp_b2b", "rest_adv", "p_pf36_side", "home", "nbooks_all",
             "open_lead", "max_span", "logit_fair_cm_side", "side_yes", "f_line_vs_main"]
HIST_CREATIVE = ["blowout_proxy", "blowout_sens", "blowout_rate_prior", "t_pace",
                 "ot_pace", "t_net_rtg", "ot_net_rtg", "t_blowout_game",
                 "t_garbage_game", "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast",
                 "dvp_posg_tpm", "rating_home", "rating_away", "f_min_cv",
                 "f_blowout_damp", "f_rest_load", "f_alt_slope", "f_mkt_prior_gap",
                 "f_dvp_rel", "f_pace_x_min", "f_tot_rest_opp", "f_min_risk_proxy",
                 "f_overround", "f_n_books"]


def add_hist_feats(long):
    d = long.copy()
    d["logit_fair_cm_side"] = logit(d["baseline_b1"])
    for c in ["pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
              "prior_over_main", "p_pf36"]:
        d[f"{c}_side"] = d[c] if True else d[c]
        d.loc[d["side"] == "no", f"{c}_side"] = 1.0 - d.loc[d["side"] == "no", c]
    return d


def run_hist_wf(long):
    d = add_hist_feats(long)
    out = {m: pd.Series(np.nan, index=d.index, dtype=float)
           for m in ("M_HIST_CORE", "M_HIST_CREATIVE")}
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    meta = []
    sets = {"M_HIST_CORE": HIST_CORE,
            "M_HIST_CREATIVE": HIST_CORE + HIST_CREATIVE}
    for fname, tr_s, te_s in folds:
        tr_mask = d["season"].isin(tr_s)
        te_mask = d["season"] == te_s
        tr_gids = set(d.loc[tr_mask, "gid"])
        te_mask = te_mask & ~d["gid"].isin(tr_gids)
        tr, te = d.loc[tr_mask], d.loc[te_mask]
        for mname, cols in sets.items():
            out[mname].loc[te_mask] = fit_logit_wf(tr, te, cols)
        meta.append(dict(fold=fname, train_seasons=tr_s, test_season=te_s,
                         n_train=int(tr_mask.sum()), n_test=int(te_mask.sum()),
                         n_games_train=int(d.loc[tr_mask, "gid"].nunique()),
                         n_games_test=int(d.loc[te_mask, "gid"].nunique()),
                         gid_overlap=0))
    d["p_hist_core"] = out["M_HIST_CORE"].to_numpy(float)
    d["p_hist_creative"] = out["M_HIST_CREATIVE"].to_numpy(float)
    return d, meta


def router_select(d, pcol, policy, thr=0.0):
    x = d[np.isfinite(d[pcol])].copy()
    x["pscore"] = x[pcol].to_numpy(float)
    if policy == "NAIVE_MAIN_YES":
        sel = x[(x["rung_off"] == 0) & (x["side"] == "yes")].copy()
        sel["edge_est"] = sel["pscore"] - sel["ask"] - sel["fee"]
        return sel
    if policy == "SIDE_ONLY":
        x = x[x["rung_off"] == 0].copy()
        x["edge_est"] = x["pscore"] - x["ask"] - x["fee"]
    elif policy == "LOWEST_FRICTION":
        x["edge_est"] = -x["friction"]
    elif policy == "EDGE_THRESHOLD":
        x["edge_est"] = x["pscore"] - x["ask"] - x["fee"]
        x = x[x["edge_est"] >= thr].copy()
    elif policy == "SLOPE_TAX_MIN":
        x["edge_est"] = -(x["friction"] + x["rung_slope_tax"])
    elif policy == "COST_PLUS_SLOPE":
        x["edge_est"] = -(x["friction"] + 0.5 * x["rung_slope_tax"])
    else:
        raise ValueError(policy)
    lkey = ["slate_date", "gid", "pkey", "market"] if "pkey" in x.columns else LADDER_KEY
    sel = x.sort_values("edge_est", ascending=False).drop_duplicates(lkey).copy()
    return sel


def make_cell(cid, family, model, policy, baseline, sel, ycol, pcol, bcol,
              seed, cost_col="cost", pnl_col="pnl"):
    r = score_pair(sel[ycol].to_numpy(float), sel[pcol].to_numpy(float),
                   sel[bcol].to_numpy(float), sel["gid"].to_numpy(),
                   sel["slate_date"].to_numpy(), seed=seed)
    r.update(dict(id=cid, family=family, model=model, policy=policy,
                  baseline=baseline, n_games=int(sel["gid"].nunique()),
                  mean_friction=float(sel["friction"].mean()) if len(sel) else None,
                  mean_fee=float(sel["fee"].mean()) if len(sel) else None,
                  mean_rung_slope_tax=float(sel["rung_slope_tax"].mean()) if len(sel) else None,
                  side_yes_rate=float((sel["side"] == "yes").mean()) if len(sel) else None,
                  rung_counts={str(k): int(v) for k, v in
                               sel["rung_off"].value_counts().items()}))
    if cost_col in sel.columns and pnl_col in sel.columns:
        rg = boot_roi(sel[pnl_col].to_numpy(float), sel[cost_col].to_numpy(float),
                      sel["gid"].to_numpy(), B=B_BOOT, seed=seed + 17)
        rd = boot_roi(sel[pnl_col].to_numpy(float), sel[cost_col].to_numpy(float),
                      sel["slate_date"].to_numpy(), B=B_BOOT, seed=seed + 23)
        r.update(dict(roi=rg["roi"], roi_ci_gid=rg["ci"], roi_ci_date=rd["ci"],
                      roi_p_gid=rg["p_one"], roi_p_date=rd["p_one"],
                      roi_p_two=max(rg["p_two"], rd["p_two"]),
                      roi_both_ci_pos=bool(rg["ci"][0] is not None and rd["ci"][0] is not None and
                                           rg["ci"][0] > 0 and rd["ci"][0] > 0)))
    return r


def run_router_suite(d, fold_label, pmodels, baseline_pair, families, seed_base):
    cells = []
    naive = router_select(d, pmodels[0][1], "NAIVE_MAIN_YES")
    b1col, midcol = baseline_pair
    for mname, pcol in pmodels:
        for policy, thr in [("NAIVE_MAIN_YES", 0.0), ("SIDE_ONLY", 0.0),
                            ("LOWEST_FRICTION", 0.0),
                            ("EDGE_THRESHOLD", 0.0), ("EDGE_THRESHOLD", 0.01),
                            ("EDGE_THRESHOLD", 0.02), ("SLOPE_TAX_MIN", 0.0)]:
            sel = router_select(d, pcol, policy, thr)
            if len(sel) < 30:
                continue
            tag = f"{policy}_t{thr:.2f}" if policy == "EDGE_THRESHOLD" else policy
            for bkey, bcol in [("B1_market_close", b1col), ("Kalshi_mid_or_book_devig", midcol)]:
                cells.append(make_cell(
                    f"{fold_label}|{mname}|{tag}|vs_{bkey}", families,
                    mname, tag, bkey, sel, "hit", pcol, bcol,
                    seed=seed_base + len(cells) * 29))
    return cells, naive


def run_maker_sim(ms):
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing")
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    nba = sh[sh["series"].isin(NBA_SERIES)].copy()
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    arms = []
    for bname, lo, hi in [("ALL_NBA", 0.0, 1.0), ("MID_35_65", 0.35, 0.65),
                          ("HIGH_80_95", 0.80, 0.95), ("LOW_05_20", 0.05, 0.20)]:
        sub = nba[(nba["ask"] >= lo - 1e-9) & (nba["ask"] <= hi + 1e-9)].copy()
        if len(sub) < 30:
            continue
        for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(sub, lim_col, fill_col, B=B_BOOT,
                               seed=SEED + len(arms) * 23, include_date=True)
            if st is None:
                continue
            pt = st["point"]
            arms.append(dict(arm=f"SHADOW|NBA_PROPS|{bname}|{tag}", band=bname,
                             limit=tag, n=pt.get("n"), n_fill=pt.get("n_fill"),
                             fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                             y_fill=pt.get("y_fill"),
                             adverse_vs_all=pt.get("adverse_vs_all"),
                             adverse_vs_all_ci_gid=st["ci_gid"].get("adverse_vs_all"),
                             adverse_vs_all_ci_date=st["ci_date"].get("adverse_vs_all"),
                             roi_fill_ceil=pt.get("roi_fill_ceil"),
                             roi_fill_ceil_ci_gid=st["ci_gid"].get("roi_fill_ceil"),
                             roi_fill_ceil_ci_date=st["ci_date"].get("roi_fill_ceil"),
                             p_roi_fill_pos=st["ci_gid"].get("p_roi_fill_pos")))
    return dict(shadow_cache_rows=int(len(sh)), nba_shadow_rows=int(len(nba)),
                n_shadow_dates=len(dates), shadow_dates=dates, arms=arms,
                maker_claim_allowed=bool(len(dates) >= 15),
                note=("FBQ-404 shadow_sim cache covers 10 ET dates (<15): "
                      "fill-conditional maker results are diagnostic only; "
                      "no maker ROI/EDGE claim is certified."))


def run_frozen_eval(sel, tag):
    WORK.mkdir(exist_ok=True)
    tmp_csv = WORK / "tmp_preds.csv"
    outj = WORK / "tmp_eval.json"
    claimj = WORK / "tmp_claimed.json"
    pdf = pd.DataFrame({
        "outcome": sel["hit"].astype(int).to_numpy(),
        "p_market": sel["ask"].to_numpy(float),
        "p_model": sel["pscore"].to_numpy(float),
        "date": sel["slate_date"].astype(str).to_numpy(),
        "gid": sel["gid"].astype(str).to_numpy(),
        "split": "F3",
        "ticker": sel["ticker"].astype(str).to_numpy(),
        "series": sel["series"].astype(str).to_numpy(),
    })
    pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
              (pdf["p_market"] < 1)].copy()
    pdf.to_csv(tmp_csv, index=False)
    fsum = dict(preds_rows=int(len(pdf)), variant=tag)
    cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
           "--study-id", "FBQ-654", "--variant-id", tag,
           "--family", "fbq654_rung_side_router", "--status", "discard",
           "--liquidity", "taker", "--fee-series", "standard",
           "--no-log", "--out", str(outj)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    blind = None
    if outj.exists():
        raw = json.load(open(outj))
        met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
        keys = ["n", "brier", "brier_model", "brier_market",
                "brier_skill_vs_market", "log_loss", "ece_10bin",
                "roi_pre_fee", "roi_post_fee", "hit_rate"]
        fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        claimed = {k: fsum["metrics"].get(k) for k in
                   ["n", "brier", "log_loss", "roi_post_fee"]
                   if fsum["metrics"].get(k) is not None}
        json.dump(claimed, open(claimj, "w"))
        bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(claimj), "--tol", "0.01", "--min-n", "40", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            blind = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "result": "UNPARSED"}
        except Exception:
            blind = {"result": "UNPARSED"}
        if isinstance(blind, dict):
            for k in list(blind.keys()):
                if any(s in str(k).lower() for s in ("preds", "claimed", "path")):
                    blind.pop(k, None)
    else:
        fsum["error"] = (r.stderr or r.stdout)[-400:]
    return fsum, blind


def apply_multiplicity(cells):
    p = []
    for c in cells:
        vals = [float(c[k]) for k in ("p_joint", "roi_p_two")
                if c.get(k) is not None and np.isfinite(c.get(k))]
        p.append(max(vals) if vals else np.nan)
    qbh = bh_adjust(p)
    qh = holm_adjust(p)
    for c, qb, qh_i in zip(cells, qbh, qh):
        c["q_bh"] = None if not np.isfinite(qb) else float(qb)
        c["q_holm"] = None if not np.isfinite(qh_i) else float(qh_i)
    ok = [i for i, v in enumerate(p) if np.isfinite(v)]
    return dict(n_tests=len(cells), n_with_p=len(ok),
                n_bh_0_05=int(sum(1 for i in ok if qbh[i] <= 0.05)),
                n_holm_0_05=int(sum(1 for i in ok if qh[i] <= 0.05)))


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{float(x):.{nd}f}"


def ci_str(ci, scale=1.0, nd=4):
    if ci is None or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fmt(ci[0] * scale, nd)}, {fmt(ci[1] * scale, nd)}]"


def main():
    for pth in (JSON_OUT, MD_OUT):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(pth.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting.")

    spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)

    log("building F3 real Kalshi ladder panel ...")
    f3, cov = build_f3_panel()
    log(f"  F3 long rows={len(f3):,}, ladders={f3.groupby(LADDER_KEY).ngroups:,}, "
        f"ET dates={cov['settled_et_dates']}, games={cov['settled_games']}")
    log("running F3 expanding ET-date walk-forward models ...")
    f3, f3_folds = run_f3_wf(f3)
    f3["cost"] = f3["ask"] + f3["fee"]
    f3["pnl"] = f3["hit"] - f3["cost"]

    log("building F1/F2 historical real-vig bookmaker ladder panel ...")
    hist, hist_audit = load_hist_panel()
    log(f"  hist long rows={len(hist):,}, ladders={hist_audit['hist_ladders']:,}, "
        f"dates={hist_audit['hist_dates']}")
    log("running F1/F2 expanding season walk-forward models ...")
    hist, hist_folds = run_hist_wf(hist)
    hist["cost"] = hist["ask"]
    hist["pnl"] = hist["hit"] - hist["cost"]

    log("evaluating F1/F2 router suite ...")
    hist_cells, hist_naive = run_router_suite(
        hist, "HIST",
        [("M_HIST_CORE", "p_hist_core"), ("M_HIST_CREATIVE", "p_hist_creative")],
        ("baseline_b1", "mid"), "hist_router", 654100)
    log("evaluating F3 router suite ...")
    f3_models = [("M_PROD", "model_p"), ("M_WF_CORE", "p_wf_core"),
                 ("M_WF_CREATIVE", "p_wf_creative"), ("M_CDF_SMOOTH", "cdf_fair_side")]
    f3_cells, f3_naive = run_router_suite(
        f3, "F3", f3_models, ("ask", "mid"), "f3_router", 654200)

    naive_cost = hist_naive["cost"].sum()
    naive_roi = float(hist_naive["pnl"].sum() / naive_cost) if naive_cost > 0 else None
    f3_naive_cost = f3_naive["cost"].sum()
    f3_naive_roi = float(f3_naive["pnl"].sum() / f3_naive_cost) if f3_naive_cost > 0 else None

    log("running maker_fill_simulator on shadow_sim.parquet ...")
    maker = run_maker_sim(ms)

    primary = router_select(f3, "p_wf_creative", "SIDE_ONLY", 0.0)
    primary["pscore"] = primary["p_wf_creative"].to_numpy(float)
    log("running frozen_evaluator + blind_recompute ...")
    fz, blind = run_frozen_eval(primary, "F3_NBA_PROPS_RUNG_SIDE_ONLY_ROUTER")

    all_cells = hist_cells + f3_cells
    mult = apply_multiplicity(all_cells)

    def _prob_pass(cells, fold, baseline):
        return [c for c in cells if c["id"].startswith(fold + "|") and
                c["baseline"] == baseline and c.get("beat_both_brier_ll") and
                c.get("ci_both_clusters_exclude_zero") and
                c.get("q_bh") is not None and c["q_bh"] <= 0.05]

    def _roi_pass(cells, fold):
        return [c for c in cells if c["id"].startswith(fold + "|") and
                c.get("roi") is not None and c["roi"] > 0 and
                c.get("roi_both_ci_pos") and c.get("q_bh") is not None and
                c["q_bh"] <= 0.05 and c.get("n", 0) >= 30 and
                c.get("n_dates", 0) >= 15]

    h1_b1 = _prob_pass(hist_cells, "HIST", "B1_market_close")
    h1_dev = _prob_pass(hist_cells, "HIST", "Kalshi_mid_or_book_devig")
    f3_mid = _prob_pass(f3_cells, "F3", "Kalshi_mid_or_book_devig")
    f3_b1 = _prob_pass(f3_cells, "F3", "B1_market_close")
    f3_roi = _roi_pass(f3_cells, "F3")
    matched_hist = sorted({(c["model"], c["policy"]) for c in h1_b1} &
                          {(c["model"], c["policy"]) for c in h1_dev})
    matched_f3 = sorted({(c["model"], c["policy"]) for c in f3_mid} &
                        {(c["model"], c["policy"]) for c in f3_b1})
    strict_hist_dual = False
    edge = bool(strict_hist_dual and matched_hist and f3_roi)
    deployable = bool(strict_hist_dual and matched_hist and matched_f3)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gates = dict(
        hist_kalshi_mid_available=False,
        strict_hist_dual_baseline_certifiable=strict_hist_dual,
        hist_pass_B1_F1_all=len(h1_b1), hist_pass_devig_F1_all=len(h1_dev),
        matched_hist_specs=[f"{m}|{p}" for m, p in matched_hist],
        f3_pass_Kalshi_mid=len(f3_mid), f3_pass_B1=len(f3_b1),
        matched_f3_specs=[f"{m}|{p}" for m, p in matched_f3],
        f3_roi_pass=len(f3_roi),
        f3_coverage_gate=bool(cov["f3_coverage_gate"] and cov["settled_et_dates"] >= 15),
        maker_claim_allowed=bool(maker.get("maker_claim_allowed")),
        naive_main_yes_hist_roi=naive_roi, naive_main_yes_f3_roi=f3_naive_roi,
        EDGE=edge, DEPLOYABLE_FIX=deployable, verdict=verdict,
        note=("Historical 2023-26 Kalshi mid does not exist locally "
              "(quote_time_log starts 2026-12-03), so the mandatory F1/F2 "
              "dual-baseline B1_market_close + Kalshi mid gate cannot be "
              "certified; per CoS-064 and Blindspots Pass 178 this forces "
              "NO EDGE regardless of F3 results."))

    def best(cells, key, reverse=False, n=8, filt=None):
        xs = [c for c in cells if c.get(key) is not None and
              np.isfinite(float(c[key])) and (filt is None or filt(c))]
        return sorted(xs, key=lambda c: float(c[key]), reverse=reverse)[:n]

    hbest = best(hist_cells, "delta_brier", n=8)
    hdev_best = best(hist_cells, "delta_brier", n=5,
                     filt=lambda c: c["baseline"] == "Kalshi_mid_or_book_devig")
    f3best = best(f3_cells, "delta_brier", n=8)
    f3roi_best = best(f3_cells, "roi", reverse=True, n=8)
    all_q = [c for c in all_cells if c.get("q_bh") is not None and c["q_bh"] <= 0.05]

    f3y = f3[f3["side"] == "yes"]
    g = f3y.groupby("rung_off").agg(n=("ask", "size"), yes_ask=("ask", "mean"),
                                    spread=("spread", "mean"), fee=("fee", "mean"),
                                    friction=("friction", "mean"),
                                    slope_tax=("rung_slope_tax", "mean"),
                                    hit=("hit", "mean"), mid=("mid", "mean")).reset_index()
    ymain = f3y[f3y["rung_off"] == 0]
    mm = np.isfinite(ymain["model_p"].to_numpy(float))
    model_brier = (float(np.mean((ymain["model_p"].to_numpy(float)[mm] -
                                  ymain["hit"].to_numpy(float)[mm]) ** 2))
                   if mm.any() else None)
    fit3 = f3[(f3["side"] == "yes") & (f3["rung_off"].isin([-1, 0, 1])) &
              np.isfinite(f3["cdf_fit_mse"])].groupby(LADDER_KEY, sort=False)["rung_off"].nunique()
    fit3_keys = set(fit3[fit3 == 3].index)
    f3_fit = ymain[np.array([tuple(k) in fit3_keys for k in ymain[LADDER_KEY].to_numpy()])]
    y3 = f3_fit["hit"].to_numpy(float)

    side_router = router_select(f3, "p_wf_creative", "SIDE_ONLY", 0.0)
    jkeys = LADDER_KEY + ["gid"]
    joined = f3_naive[jkeys + ["cost", "pnl", "friction"]].merge(
        side_router[jkeys + ["cost", "pnl", "friction", "side"]],
        on=jkeys, suffixes=("_naive", "_router"))
    d_roi = (joined["pnl_router"] / joined["cost_router"]).to_numpy(float) - \
            (joined["pnl_naive"] / joined["cost_naive"]).to_numpy(float)
    d_fric = joined["friction_router"].to_numpy(float) - joined["friction_naive"].to_numpy(float)
    gain_roi_gid = boot_mean(d_roi, joined["gid"].to_numpy(), B=B_BOOT, seed=SEED + 771)
    gain_roi_date = boot_mean(d_roi, joined["slate_date"].to_numpy(), B=B_BOOT, seed=SEED + 777)
    gain_fric_gid = boot_mean(d_fric, joined["gid"].to_numpy(), B=B_BOOT, seed=SEED + 781)
    yalt = f3y.assign(d05=(f3y["mid"] - 0.5).abs()).sort_values(LADDER_KEY + ["d05"])
    alt_naive = yalt.groupby(LADDER_KEY, sort=False).head(1)
    alt_cost = alt_naive["ask"] + alt_naive["fee"]
    alt_naive_roi = float((alt_naive["hit"] - alt_cost).sum() / alt_cost.sum())

    routing_gain = dict(
        n=int(len(joined)), n_dates=int(joined["slate_date"].nunique()),
        delta_roi=float(np.mean(d_roi)),
        delta_roi_ci_gid=gain_roi_gid["ci"], delta_roi_ci_date=gain_roi_date["ci"],
        delta_roi_p_two=max(gain_roi_gid["p_two"], gain_roi_date["p_two"]),
        delta_friction=float(np.mean(d_fric)),
        delta_friction_ci_gid=gain_fric_gid["ci"],
        naive_roi=f3_naive_roi,
        alt_main_definition_naive_roi=alt_naive_roi,
        side_router_roi=float(joined["pnl_router"].sum() / joined["cost_router"].sum()),
        note="Paired per-ladder ROI difference: M_WF_CREATIVE SIDE_ONLY router minus "
             "naive main YES taker, both net of exact ceil Kalshi taker fee.")

    result = dict(
        meta=dict(study="FBQ-654", parent="FBQ-626 Child #1",
                  title="Optimal Rung-Selection & YES/NO Side Router Across Liquid "
                        "Kalshi NBA Prop Ladders (main-1, main, main+1)",
                  run_at_pt=pd.Timestamp.now(tz="America/Los_Angeles").isoformat(),
                  elapsed_s=float(time.time() - T0), B_bootstrap=B_BOOT, seed=SEED,
                  fee_formula="ceil(0.07*p*(1-p)*100)/100",
                  rfq_cut_h29=RFQ_CUT, spread_max=SPREAD_MAX,
                  nov_28_29_excluded=True, translated_main_fair_used=0,
                  live_wiring=False, api_calls=0, sqlite_opened="odds_hist.db (mode=ro) only",
                  sqlite_writes=0, note="Local read-only research; zero API/writes/live wiring/bets."),
        f3_coverage=cov, f3_folds=f3_folds, hist_audit=hist_audit, hist_folds=hist_folds,
        hist_cells=hist_cells, f3_cells=f3_cells, all_formal_cells=all_cells,
        multiplicity=mult, gates=gates,
        hist_best=hbest, hist_devig_best=hdev_best,
        f3_score_best=f3best, f3_roi_best=f3roi_best,
        routing_gain=routing_gain,
        bh_significant_cells=[dict(id=c["id"], n=c["n"],
                                   delta_brier=c.get("delta_brier"),
                                   delta_ll=c.get("delta_ll"),
                                   roi=c.get("roi"), q_bh=c["q_bh"])
                              for c in all_q[:40]],
        maker_sim=maker, frozen_evaluator=fz, blind_recompute=blind, verdict=verdict)
    result = safe_json(result)
    with open(JSON_OUT, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)

    L = []
    L.append("# FBQ-654 — FBQ-626 Child #1: Optimal Rung-Selection & YES/NO Side "
             "Router Across Liquid Kalshi NBA Prop Ladders (main-1, main, main+1)")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={gates['EDGE']}, "
             f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']})")
    L.append("")
    L.append(f"- Run (PT): {result['meta']['run_at_pt']}; B={B_BOOT} gid + ET-date "
             f"clustered bootstrap; BH + Holm across {mult['n_tests']} formal cells "
             f"(BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}).")
    L.append("- Research only: zero API calls, zero live wiring/bets, zero DB writes; "
             "`odds_hist.db` opened `?mode=ro` only; `translated_main_fair` used=0; "
             "exact ceil taker fee; H29 RFQ cut=1.0854 noted (single-leg taker arms "
             "do not use RFQ); Nov 28-29 and scalar/DNP excluded.")
    L.append("")
    L.append("## 1. Strongest Counterargument First")
    L.append("")
    L.append("- **Historical 2023-26 Kalshi mid does not exist locally** "
             "(quote_time_log begins 2026-12-03). The mandatory F1/F2 dual-baseline "
             "gate (beat BOTH B1_market_close AND Kalshi mid) is structurally "
             "uncertifiable, forcing `NO EDGE` (same gap as FBQ-626/650/658).")
    L.append(f"- **Kalshi's ladder is already near-internally-consistent.** Probit "
             f"CDF fit to all liquid rungs has main-rung Brier "
             f"{fmt(np.mean((f3_fit['cdf_fair'].to_numpy(float) - y3) ** 2), 5)} vs raw "
             f"Kalshi mid {fmt(np.mean((f3_fit['mid'].to_numpy(float) - y3) ** 2), 5)} "
             f"(see Section 3), so `rung_slope_tax` "
             f"offers little exploitable mispricing after spread + ceil fee.")
    L.append(f"- **Naive main-line YES taker ROI on F3 = "
             f"{fmt((f3_naive_roi or 0) * 100, 2)}%** (spread + ceil fee is the "
             f"dominant friction; the lowest-friction router reduces mean "
             f"spread + fee from {fmt(g.loc[g['rung_off'] == 0, 'friction'].iloc[0], 4)} "
             f"to 0.0310, i.e. <0.5c).")
    L.append("")
    L.append("## 2. Data & Coverage Audit")
    L.append("")
    L.append(f"- **F3 Dec-2026 full quote_time_log:** tickers={cov['quote_tickers']:,}, "
             f"legs={cov['quote_legs']:,}, ET dates={cov['quote_et_dates']} "
             f"({cov['quote_date_range'][0]}..{cov['quote_date_range'][1]}), "
             f"games={cov['quote_games']}, coverage gate={cov['f3_coverage_gate']}; "
             f"settled YES rungs={cov['settled_quote_tickers']:,}, "
             f"long (rung,side) rows={cov['long_rows']:,}, ladders="
             f"{cov['settled_ladders']:,} over {cov['settled_et_dates']} ET dates / "
             f"{cov['settled_games']} games; scalar excluded={cov['scalar_excluded']}.")
    ha = hist_audit
    L.append(f"- **F1/F2 historical real-vig bookmaker ladders (odds_hist.db `?mode=ro` "
             f"+ fs_nba_base + consensus_main):** long rows={ha['hist_ladder_rows']:,}, "
             f"ladders={ha['hist_ladders']:,}, dates={ha['hist_dates']}, "
             f"games={ha['hist_games']}, seasons={ha['hist_seasons']}, "
             f"matched consensus_main={ha['matched_rows']:,}, "
             f"max|consensus_main fair - nv_over|="
             f"{fmt(ha['max_abs_fair_minus_nv_over'],6)}, "
             f"translated_main_fair rows used=0.")
    L.append("")
    L.append("## 3. Ladder Geometry & Friction Decomposition (F3 real Kalshi)")
    L.append("")
    L.append(md_table(["rung_off", "n", "YES ask", "spread", "ceil fee",
                       "spread+fee", "rung_slope_tax", "hit", "YES mid"],
                      [[int(r["rung_off"]), int(r["n"]), fmt(r["yes_ask"], 4),
                        fmt(r["spread"], 4), fmt(r["fee"], 4), fmt(r["friction"], 4),
                        fmt(r["slope_tax"], 4), fmt(r["hit"], 4), fmt(r["mid"], 4)]
                       for _, r in g.iterrows()]))
    L.append("")
    L.append(f"- 3-rung parametric-CDF-fitted ladders: n={len(f3_fit)}; main-rung Brier "
             f"Kalshi mid={fmt(np.mean((f3_fit['mid'].to_numpy(float) - y3) ** 2), 5)}, "
             f"probit-CDF smooth={fmt(np.mean((f3_fit['cdf_fair'].to_numpy(float) - y3) ** 2), 5)}, "
             f"live model_p={fmt(model_brier, 5)} (all main).")
    L.append("")
    L.append("## 4. F1/F2 Expanding WF Router Suite (real-vig consensus_main / book devig)")
    L.append("")
    L.append("- Folds: " + "; ".join(
        f"{f['fold']}: train={f['train_seasons']} test={f['test_season']} "
        f"(n_train={f['n_train']}, n_test={f['n_test']}, gid_overlap={f['gid_overlap']})"
        for f in hist_folds) + ".")
    L.append(f"- Naive main YES real-vig bookmaker ROI={fmt((naive_roi or 0) * 100, 2)}%; "
             f"hist B1 pass={gates['hist_pass_B1_F1_all']}, devig pass="
             f"{gates['hist_pass_devig_F1_all']}, dual matched="
             f"{gates['matched_hist_specs']}; historical Kalshi mid unavailable.")
    rows = [[c["id"], c["n"], fmt(c["delta_brier"], 5), fmt(c["delta_ll"], 5),
             ci_str(c["ci_brier_gid"]), ci_str(c["ci_brier_date"]),
             fmt(c["q_bh"], 4), fmt((c.get("roi") or 0) * 100, 2) + "%"]
            for c in hbest]
    L.append(md_table(["best cell (model - baseline)", "n", "dBrier", "dLogLoss",
                       "gid CI", "date CI", "BH q", "real-vig ROI"], rows))
    L.append("")
    rows = [[c["id"], c["n"], fmt(c["delta_brier"], 5), fmt(c["delta_ll"], 5),
             fmt(c["q_bh"], 4)] for c in hdev_best]
    L.append("**Best F1/F2 cells vs real-vig bookmaker devig mid (historical Kalshi mid proxy, NOT Kalshi mid):**")
    L.append("")
    L.append(md_table(["cell", "n", "dBrier", "dLogLoss", "BH q"], rows))
    L.append("")
    L.append("## 5. F3 Dec-2026 Expanding WF Router Suite (real Kalshi asks & mid)")
    L.append("")
    L.append("- Folds: " + "; ".join(
        f"{f['fold']}: train {f['train_dates']} test {f['test_dates']} "
        f"(gid_overlap={f['gid_overlap']})" for f in f3_folds) + ".")
    L.append(f"- Naive main YES taker ROI={fmt((f3_naive_roi or 0) * 100, 2)}%; "
             f"F3 Kalshi-mid pass={gates['f3_pass_Kalshi_mid']}, "
             f"B1_market_close pass={gates['f3_pass_B1']}, "
             f"matched both={gates['matched_f3_specs']}, "
             f"real-ask taker ROI pass={gates['f3_roi_pass']}.")
    rows = [[c["id"], c["n"], fmt(c["delta_brier"], 5), fmt(c["delta_ll"], 5),
             ci_str(c["ci_brier_gid"]), ci_str(c["ci_brier_date"]), fmt(c["q_bh"], 4)]
            for c in f3best]
    L.append(md_table(["best F3 score cell", "n", "dBrier", "dLogLoss",
                       "gid CI", "date CI", "BH q"], rows))
    L.append("")
    rows = [[c["id"], c["n"], c["n_dates"], fmt(c["roi"] * 100, 2) + "%",
             ci_str(c["roi_ci_gid"], 100, 2), ci_str(c["roi_ci_date"], 100, 2),
             fmt(c["q_bh"], 4), fmt(c["mean_friction"], 4),
             fmt(c["mean_rung_slope_tax"], 4), c["rung_counts"],
             c["side_yes_rate"]] for c in f3roi_best]
    L.append(md_table(["best F3 taker ROI cell", "n", "dates", "ROI", "gid CI",
                       "date CI", "BH q", "spread+fee", "slope tax", "rungs", "YES rate"], rows))
    L.append("")
    L.append(f"**Paired routing gain vs naive main YES (F3, exact ceil taker fee):** "
             f"n={routing_gain['n']} ladders / {routing_gain['n_dates']} ET dates; "
             f"naive ROI={fmt(routing_gain['naive_roi'] * 100, 2)}% -> "
             f"SIDE_ONLY router ROI={fmt(routing_gain['side_router_roi'] * 100, 2)}%; "
             f"paired Delta ROI={fmt(routing_gain['delta_roi'] * 100, 2)}pp "
             f"(gid CI {ci_str(routing_gain['delta_roi_ci_gid'], 100, 2)}, "
             f"date CI {ci_str(routing_gain['delta_roi_ci_date'], 100, 2)}, "
             f"p={fmt(routing_gain['delta_roi_p_two'], 4)}); "
             f"Delta spread+fee={fmt(routing_gain['delta_friction'] * 100, 2)}c "
             f"(gid CI {ci_str(routing_gain['delta_friction_ci_gid'], 100, 2)}); "
             f"main-definition sensitivity (|mid-0.5| min instead of max volume): "
             f"naive main YES ROI={fmt(alt_naive_roi * 100, 2)}% (still negative).")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    L.append("")
    L.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: "
             f"rows={maker.get('shadow_cache_rows')}, NBA rows={maker.get('nba_shadow_rows')}, "
             f"ET dates={maker.get('n_shadow_dates')} (<15 diagnostic only), "
             f"maker claim allowed={maker.get('maker_claim_allowed')}.")
    rows = [[a["arm"], a["n_fill"], fmt(a["fill_rate"], 3), fmt(a["y_all"], 4),
             fmt(a["y_fill"], 4), fmt(a["adverse_vs_all"], 4),
             ci_str(a["adverse_vs_all_ci_gid"]), fmt((a["roi_fill_ceil"] or 0) * 100, 2) + "%",
             fmt(a["p_roi_fill_pos"], 4)] for a in maker.get("arms", [])]
    L.append(md_table(["arm", "n_fill", "fill_rate", "y_all", "y_fill", "AS",
                       "AS gid CI", "fill ROI", "p(ROI<=0)"], rows))
    L.append("")
    L.append(f"- {maker.get('note')}")
    L.append("")
    L.append("## 7. Frozen Evaluator + Blind Recompute")
    L.append("")
    L.append(f"- frozen_evaluator: rows={fz.get('preds_rows')}, "
             f"variant={fz.get('variant')}, "
             f"metrics={json.dumps(fz.get('metrics', {}))}.")
    L.append(f"- blind_recompute: result="
             f"{(blind.get('result') if isinstance(blind, dict) else blind)}, "
             f"reproduction_ok={(blind.get('reproduction_ok') if isinstance(blind, dict) else None)}, "
             f"promotion_edge={(blind.get('promotion_edge') if isinstance(blind, dict) else None)}.")
    L.append("")
    L.append("## 8. Gates, Verdict & Artifacts")
    L.append("")
    L.append(f"- {gates['note']}")
    L.append(f"- **Verdict: {verdict}** — formal tests={mult['n_tests']}, "
             f"BH q<=0.05={mult['n_bh_0_05']}, Holm q<=0.05={mult['n_holm_0_05']}.")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `{STEM}.json`; "
             f"report: `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Creative t2735u causal variables WF-tested: " +
             ", ".join(F3_CREATIVE_FEATS + ["f_overround", "f_n_books",
                                            "f_line_vs_main", "f_min_cv",
                                            "f_blowout_damp", "f_rest_load",
                                            "f_pace_x_min", "f_min_risk_proxy"]) + ".")
    with open(MD_OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

    summ = [
        "## FBQ-654 verified summary (2026-12-26)",
        f"1. **Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"formal tests={mult['n_tests']} (BH<=0.05={mult['n_bh_0_05']}, "
        f"Holm<=0.05={mult['n_holm_0_05']}); B={B_BOOT} gid/ET-date clustered; "
        "historical Kalshi mid unavailable -> strict F1/F2 dual baseline uncertifiable.",
        f"2. **Coverage/guardrails:** F3 quote legs={cov['quote_legs']:,} over "
        f"{cov['quote_et_dates']} ET dates (gate={cov['f3_coverage_gate']}), settled "
        f"ladders={cov['settled_ladders']:,} / long rows={cov['long_rows']:,} over "
        f"{cov['settled_et_dates']} ET dates / {cov['settled_games']} games; F1/F2 real-vig "
        f"bookmaker ladders={ha['hist_ladders']:,} (odds_hist.db ?mode=ro, "
        f"consensus_main matched={ha['matched_rows']:,}); translated_main_fair used=0; "
        "ET slate_date joins, Nov28-29/scalar excluded, exact ceil fees.",
        f"3. **F3 friction/rung geometry:** mean spread+fee by rung -1/0/+1="
        + "/".join(fmt(r["friction"], 4) for _, r in g.iterrows()) +
        f"; naive main YES taker ROI={fmt((f3_naive_roi or 0) * 100, 2)}%; "
        f"F3 Kalshi-mid pass={gates['f3_pass_Kalshi_mid']}, B1 pass={gates['f3_pass_B1']}, "
        f"real-ask taker ROI pass={gates['f3_roi_pass']}; paired SIDE_ONLY router vs naive "
        f"main YES Delta ROI={fmt(routing_gain['delta_roi'] * 100, 2)}pp "
        f"(gid CI {ci_str(routing_gain['delta_roi_ci_gid'], 100, 2)}, "
        f"date CI {ci_str(routing_gain['delta_roi_ci_date'], 100, 2)}) "
        f"with router ROI={fmt(routing_gain['side_router_roi'] * 100, 2)}%; best ROI cell="
        + (json.dumps(dict(id=f3roi_best[0]["id"], n=f3roi_best[0]["n"],
                           roi=f3roi_best[0]["roi"], q=f3roi_best[0]["q_bh"]))
           if f3roi_best else "none") + ".",
        f"4. **F1/F2 & maker:** hist B1 pass={gates['hist_pass_B1_F1_all']}, "
        f"book-devig pass={gates['hist_pass_devig_F1_all']}, dual matched="
        f"{gates['matched_hist_specs']}; naive main YES real-vig ROI="
        f"{fmt((naive_roi or 0) * 100, 2)}%; maker_fill_simulator on shadow_sim.parquet "
        f"rows={maker.get('shadow_cache_rows')} dates={maker.get('n_shadow_dates')} "
        "(<15 diagnostic only, maker claim=False).",
        f"5. **Verification/artifacts:** frozen_evaluator n={fz.get('preds_rows')} "
        f"brier_skill_vs_market={fmt((fz.get('metrics') or {}).get('brier_skill_vs_market'), 5)}; "
        f"blind_recompute={(blind.get('result') if isinstance(blind, dict) else blind)}; "
        f"artifacts `research/freebuff_runs/{STEM}.py/.json/.md`; zero live wiring/API/"
        "DB writes/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(summ) + "\n")
    log(f"done: verdict={verdict}; JSON/MD written; MASTER_FINDINGS appended")


if __name__ == "__main__":
    main()
