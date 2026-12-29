#!/usr/bin/env python3
"""FBQ-336: Multi-stream 1-year & 3-year $1-integer-contract two-phase escape
engine combining three verified walk-forward OOS streams:
  S1: FBQ-311/313 NFL <1h conformal-abstain weekly stream
  S2: FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL daily stream
  S3: FBQ-308 Shooting-coupled same-player NO clusters (H grid)

Research only. Read-only inputs only:
  - derived parquet files under research/freebuff_runs/
  - data/odds_hist.db via sqlite URI file:...?mode=ro
  - data/real_kalshi_combos.jsonl is NOT modified (not required at runtime)
No writes outside research/freebuff_runs/. No raw prediction dumps written.
No bets/APIs/secrets/live processes/git push.
"""
from __future__ import annotations

import gc
import json
import math
import os
import sqlite3
import time
import warnings
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr, ndtri
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = Path("/workspace/master-betting")
DB = str(ROOT / "data" / "odds_hist.db")
OUT_JSON = HERE / "fbq336_multi_stream_two_phase_10_to_1m_escape_engine.json"
OUT_MD = HERE / "fbq336_multi_stream_two_phase_10_to_1m_escape_engine.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-336"
SEED = 3362026
B_BOOT = 1000
SMOKE = os.environ.get("FBQ336_SMOKE", "0") == "1"
N_PATHS = 100 if SMOKE else 2000
HORIZON_DAYS = 600
SNAP_DAYS = 200
BLOCK_LEN = 5
BAD_MD = {"11-28", "11-29"}
FOLDS = [dict(name="F1", train=["2023-24"], test="2024-25"),
         dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")]
RUIN = 1.0
B0_GRID = [10.0, 20.0, 30.0, 50.0, 100.0, 500.0]
CAP_GRID = [250.0, 1000.0, 5000.0]
SWITCH_GRID = [25.0, 50.0, 100.0, 250.0]
KELLY_GRID = [0.15, 0.25, 0.35, 0.50]
GOV_GRID = [0, 1]
S1_GAPS = ["baseline_markup", "gap_q90_replace_3.95c"]
S1_PRIMARY_GAP = "gap_q90_replace_3.95c"
S2_MARKUPS = [0.0, 0.02, 0.03]
S2_PRIMARY_MARKUP = 0.0
S3_HS = [0.618, 0.70, 0.7705, 0.85]
S3_PRIMARY_H = 0.7705
MAXT = 1  # top opportunity per stream per day

T0 = time.time()


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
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


def holm_adjust(p):
    p = np.asarray(p, float)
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
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def _nll(p, y):
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    return -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def cluster_boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    clusters = np.asarray(clusters).astype(str)
    cs = pd.DataFrame({"cl": clusters, "p": profit, "c": cost}).groupby(
        "cl", sort=False).sum().to_numpy(float)
    nc = len(cs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    sums = cs[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    roi_b = sums[:, 0] / den
    roi_b = roi_b[np.isfinite(roi_b)]
    if len(roi_b) == 0:
        return dict(roi=float(np.nansum(profit) / np.nansum(cost)),
                    ci=[None, None], p=1.0, n=int(len(profit)), n_clusters=int(nc))
    return dict(
        roi=float(np.nansum(profit) / np.nansum(cost)),
        ci=[float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))],
        p=float((1 + np.sum(roi_b <= 0.0)) / (len(roi_b) + 1)),
        n=int(len(profit)), n_clusters=int(nc),
    )


# =============================================================================
# STREAM 1: FBQ-311/313 NFL <1h conformal-abstain weekly stream (exact gate)
# =============================================================================
S1_FCOLS = ["f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage", "f_toi",
            "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share", "f_shifts",
            "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
            "f_spread", "f_total", "f_implied", "f_abs_spread", "f_wind", "f_temp",
            "f_rest_days", "f_b2b", "f_travel", "f_n_prior", "f_alt_line",
            "f_prior_over", "f_target_share", "f_wopr", "f_snap", "f_route",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
            "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
            "f_min_games", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
            "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot"]
S1_MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions", "player_rush_yds",
              "player_reception_yds", "player_points", "player_shots_on_goal"]
S1_BASE = ["p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
           "edge_fair_logit", "edge_ask_logit", "line", "abs_line", "alt_dist",
           "side_yes", "sport_NBA", "sport_NHL", "sport_NFL"] + ["mkt_" + m for m in S1_MARKETS]
S1_FEATURES = S1_BASE + S1_FCOLS


def _tail_prob(kind, mu, line, sigma=None):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def _s1_prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd, np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return _tail_prob("poisson", np.maximum(mu, 0.05), line)
        return _tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return _tail_prob("poisson", np.maximum(mu, 0.05), line)
        return _tail_prob("normal", mu, line, sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return _tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def _s1_add_features(df):
    df = df.copy()
    for c in S1_FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    df["p_prior"] = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
    lp = logit(np.clip(df["p_prior"].to_numpy(float), 1e-4, 1.0 - 1e-4))
    lf = logit(np.clip(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5), 1e-4, 1.0 - 1e-4))
    la = logit(np.clip(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5), 1e-4, 1.0 - 1e-4))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce").astype(float)
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float)
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for sp in ["NBA", "NHL", "NFL"]:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in S1_MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


def build_stream1():
    from catboost import CatBoostClassifier
    log("S1: building NFL <1h conformal stream (FBQ-311/313 exact gate)")
    use_cols = ["leg_id", "sport", "season", "date", "gid", "player_key", "market",
                "side", "line", "alt_dist", "ask", "fair", "hit",
                "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"] + S1_FCOLS
    use_cols = list(dict.fromkeys(use_cols))
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=use_cols)
    d = d[d["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    d = d[~d["date"].astype(str).str[5:].isin(BAD_MD)].copy()
    d["leg_id"] = d["leg_id"].astype(str)
    parts = []
    for f in ["fs_parlay_part_nba_2023-24_scored.parquet", "fs_parlay_scored_nfl.parquet",
              "fs_parlay_scored_nhl.parquet"]:
        x = pd.read_parquet(HERE / f, columns=["leg_id", "p_prior"])
        x = x.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
        x["leg_id"] = x["leg_id"].astype(str)
        parts.append(x)
    sc = pd.concat(parts).drop_duplicates("leg_id")
    d = d.merge(sc, on="leg_id", how="left")
    d["p_prior"] = pd.to_numeric(d["p_prior"], errors="coerce").astype(float)
    miss = d["p_prior"].isna()
    for sp in ["NBA", "NHL", "NFL"]:
        m = miss & (d["sport"] == sp)
        if not m.any():
            continue
        x = d.loc[m].copy()
        po = np.full(len(x), np.nan)
        for mk in x["market"].unique():
            mm = (x["market"] == mk).to_numpy()
            po[mm] = _s1_prior_over(sp, mk, x["line"].to_numpy(float)[mm], x.iloc[mm])
        ps = np.where(x["side"].to_numpy() == "YES", po, 1.0 - po)
        d.loc[m, "p_prior"] = ps.astype(float)
    d = d[d["hit"].notna() & d["p_prior"].notna() & d["ask"].notna()].copy()
    d = d[(d["hit"].isin([0, 1])) & (d["ask"] > 0.01) & (d["ask"] < 0.99)].copy()
    d = d[(d["ask"] >= 0.45) & (d["ask"] <= 0.80) &
          (d["p_prior"] >= 0.45) & (d["p_prior"] <= 0.80)].copy()
    d = _s1_add_features(d)
    for c in S1_FCOLS:
        d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan).astype(np.float32)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        pl = pd.read_sql_query(
            "SELECT sport,event_id,commence_time,snapshot_ts,book,market,player,"
            "line,over_price,under_price FROM prop_lines "
            "WHERE sport='americanfootball_nfl'", con)
    finally:
        con.close()

    def am_to_prob(x):
        x = pd.to_numeric(x, errors="coerce").to_numpy(float)
        return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))

    pl["po"] = am_to_prob(pl["over_price"])
    pl["pu"] = am_to_prob(pl["under_price"])
    ok = np.isfinite(pl["po"]) & np.isfinite(pl["pu"]) & (pl["po"] > 0) & (pl["pu"] > 0)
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
    pl["sport_s"] = "NFL"
    snapkey = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
    g = pl.groupby(snapkey, as_index=False).agg(
        nv=("nv", "mean"), n_books=("book", "nunique"), h=("h", "first"),
        date_et=("date_et", "first"), season=("season", "first"), win=("win", "first"))
    g = g.sort_values("h", ascending=True).drop_duplicates(
        ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
    parts = []
    for side in ["YES", "NO"]:
        x = g.copy()
        x["side"] = side
        x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
        parts.append(x)
    ws = pd.concat(parts, ignore_index=True).rename(columns={"sport_s": "sport"})
    ws2 = ws.sort_values("n_books", ascending=False).rename(columns={"market": "market_o"})
    ws2 = ws2[["sport", "event_id", "date_et", "market_o", "player_l", "line_r",
               "side", "season", "win", "p_entry"]].drop_duplicates(
        ["sport", "date_et", "market_o", "player_l", "line_r", "side", "win"], keep="first")
    mkt_map = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
               "tpm": "player_threes", "points": "player_points", "rebounds": "player_rebounds",
               "assists": "player_assists", "threes": "player_threes"}
    d["player_l"] = d["player_key"].astype(str).str.lower().str.strip()
    d["line_r"] = d["line"].astype(float).round(3)
    d["market_o"] = d["market"].map(lambda x: mkt_map.get(x, x))
    d["date_et"] = d["date"].astype(str).str[:10]
    out = {}
    audit = {}
    for fi, fv in enumerate(FOLDS):
        fn = fv["name"]
        train = d[d["season"].isin(fv["train"])].copy()
        test = d[d["season"] == fv["test"]].copy()
        dates = np.sort(train["date"].unique())
        n = len(dates)
        d1 = dates[max(0, int(0.60 * n) - 1)]
        d2 = dates[max(0, int(0.80 * n) - 1)]
        fit = train[train["date"] <= d1]
        cal = train[(train["date"] > d1) & (train["date"] <= d2)]
        conf = train[train["date"] > d2]
        # assert chronological / zero overlap
        assert str(train["date"].max()) < str(test["date"].min())
        assert len(set(train["gid"]) & set(test["gid"])) == 0
        assert not test["date"].astype(str).str[5:].isin(BAD_MD).any()
        mdl = CatBoostClassifier(loss_function="Logloss", iterations=300, depth=5,
                                 learning_rate=0.05, random_seed=20261222, verbose=0,
                                 allow_writing_files=False, thread_count=4)
        Xfit_m = fit[S1_FEATURES].to_numpy(np.float32)
        mdl.fit(Xfit_m, fit["hit"].to_numpy(np.int8))
        del Xfit_m
        p_cal = mdl.predict_proba(cal[S1_FEATURES].to_numpy(np.float32))[:, 1]
        p_conf = mdl.predict_proba(conf[S1_FEATURES].to_numpy(np.float32))[:, 1]
        p_test_raw = mdl.predict_proba(test[S1_FEATURES].to_numpy(np.float32))[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
        iso.fit(p_cal, cal["hit"].to_numpy(float))
        p_iso = np.clip(iso.predict(p_test_raw), 1e-6, 1.0 - 1e-6)
        p_iso_conf = np.clip(iso.predict(p_conf), 1e-6, 1.0 - 1e-6)
        res_conf = conf["hit"].to_numpy(float) - p_iso_conf
        ck = (conf["sport"].astype(str) + "|" + conf["market"].astype(str) + "|" +
              conf["side"].astype(str))
        se_map = {}
        for k, grp in pd.Series(res_conf).groupby(ck.to_numpy()):
            if len(grp) >= 30:
                se_map[k] = max(float(grp.std(ddof=1) / np.sqrt(len(grp))), 0.005)
        pooled = max(float(np.std(res_conf, ddof=1) / np.sqrt(len(res_conf))), 0.005)
        tk = (test["sport"].astype(str) + "|" + test["market"].astype(str) + "|" +
              test["side"].astype(str))
        margin = tk.map(se_map).fillna(pooled).to_numpy(float) * 1.645
        p_low = np.clip(p_iso - margin, 1e-6, 1.0 - 1e-6)
        test = test.reset_index(drop=True)
        test["p_iso"] = p_iso
        test["p_low"] = p_low
        opp = test.merge(ws2, on=["sport", "date_et", "market_o", "player_l", "line_r", "side"],
                         how="inner", suffixes=("", "_w"))
        opp = opp[opp["sport"] == "NFL"].copy()
        markup = np.clip(opp["ask"].to_numpy(float) - opp["fair"].to_numpy(float), 0.0, 0.25)
        p_entry = opp["p_entry"].to_numpy(float)
        ask_w = np.clip(p_entry + markup, 0.01, 0.99)
        fee_w = taker_fee(ask_w)
        hit = opp["hit"].to_numpy(float)
        plow = opp["p_low"].to_numpy(float)
        opp["ask_base"] = ask_w
        opp["p_entry"] = p_entry
        opp["fee_base"] = fee_w
        opp["hit"] = hit
        opp["p_low"] = plow
        opp["p_iso"] = opp["p_iso"].to_numpy(float)
        opp["profit_w"] = hit - ask_w - fee_w
        opp["cap_w"] = ask_w + fee_w
        opp["trade_w"] = (plow - ask_w - fee_w) >= 0.0
        sub = opp[opp["win"] == "<1h"].copy()
        tr = sub[sub["trade_w"]].copy().reset_index(drop=True)
        out[fn] = sub[["date", "gid", "player_key", "market", "side", "line",
                       "ask_base", "p_entry", "p_low", "p_iso", "hit"]].copy()
        out[fn]["stream"] = "S1"
        audit[fn] = dict(n_zone=int(len(test)), n_opp_1h=int(len(sub)), n_traded=int(len(tr)),
                         roi_base=float(tr["profit_w"].sum() / tr["cap_w"].sum()) if len(tr) else None,
                         hit_rate=float(tr["hit"].mean()) if len(tr) else None,
                         mean_ask=float(tr["ask_base"].mean()) if len(tr) else None,
                         gid_overlap=int(len(set(train["gid"]) & set(test["gid"]))))
        log(f"S1 {fn}: n_traded={len(tr)} roi_base={audit[fn]['roi_base']:.4f}")
        del (train, test, fit, cal, conf, mdl, iso, p_cal, p_conf, p_test_raw,
             p_iso, p_iso_conf, res_conf, ck, se_map, tk, margin, p_low, opp,
             sub, tr, markup, p_entry, ask_w, fee_w, hit, plow)
        gc.collect()
    del d, ws, ws2, g, pl
    gc.collect()
    return out, audit


# =============================================================================
# STREAM 2: FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL stream
# =============================================================================
S2_BASE_NAMES = ["ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
                 "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker"]
S2_CAP_FIT, S2_CAP_VAL, S2_CAP_CAL = 40000, 12000, 25000
S2_LAMBDAS = [10.0, 100.0]


def s2_base_features(df, sport_map, market_map):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    sp = df["sport"].astype(str)
    mk = df["market"].astype(str)
    sport_code = sp.map(sport_map).astype(float).to_numpy()
    market_code = mk.map(market_map).astype(float).to_numpy()
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {"ask": ask, "fair": fair, "line": line, "alt_dist": alt,
            "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
            "logit_ask": np.log(a_c / (1.0 - a_c)),
            "logit_fair": np.log(f_c / (1.0 - f_c)),
            "ask_minus_fair": ask - fair, "fee_taker": taker_fee(ask)}


def s2_maps():
    sp, mk = set(), set()
    pf = pq.ParquetFile(HERE / "fs_parlay_legs.parquet")
    for batch in pf.iter_batches(batch_size=100000, columns=["sport", "season", "market"]):
        df = batch.to_pandas()
        df = df[df["sport"].isin(["NBA", "NHL"]) &
                df["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"])]
        sp.update(df["sport"].astype(str).unique())
        mk.update(df["market"].astype(str).unique())
    return {x: i for i, x in enumerate(sorted(sp))}, {x: i for i, x in enumerate(sorted(mk))}


def s2_iter_batches(group, seasons, fcols, sport_map, market_map, compute_X=True):
    pf = pq.ParquetFile(HERE / "fs_parlay_legs.parquet")
    base_cols = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
                 "fair", "line", "alt_dist", "hit", "actual"]
    cols = base_cols + (fcols if compute_X else [])
    for batch in pf.iter_batches(batch_size=20000, columns=cols):
        df = batch.to_pandas()
        df["date"] = df["date"].astype(str).str[:10]
        df["season"] = df["season"].astype(str)
        df["sport"] = df["sport"].astype(str)
        m = ((df["sport"] == group) & df["season"].isin(seasons) &
             df["hit"].isin([0, 1]) &
             df["ask"].between(0.01, 0.995) & df["fair"].between(0.005, 0.995) &
             (~df["date"].str[-5:].isin(BAD_MD)))
        if not m.any():
            continue
        df = df.loc[m].reset_index(drop=True)
        out = dict(date=df["date"].to_numpy(str),
                   gid=df["gid"].astype(str).to_numpy(str),
                   leg_id=df["leg_id"].astype(str).to_numpy(str),
                   sport=df["sport"].to_numpy(str),
                   season=df["season"].to_numpy(str),
                   ask=df["ask"].astype(np.float32).to_numpy(),
                   fair=df["fair"].astype(np.float32).to_numpy(),
                   line=df["line"].astype(np.float32).to_numpy(),
                   y=df["hit"].astype(np.float32).to_numpy())
        if compute_X:
            b = s2_base_features(df, sport_map, market_map)
            X_common = np.column_stack([b[k] for k in S2_BASE_NAMES]).astype(np.float32)
            fmat = df[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
            out["X"] = np.column_stack([X_common, fmat]).astype(np.float32)
            out["side_yes"] = b["side_yes"].astype(np.float32)
        yield out


def s2_refit_model(Xa, ya, oa, Xc, oc, params, rounds, seed):
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    m = lgb.train({**params, "seed": seed}, da, num_boost_round=int(rounds))
    pc = sigmoid(oc + m.predict(Xc, raw_score=True))
    return m, np.clip(pc, 1e-6, 1.0 - 1e-6)


def s2_calibrate_temperature(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)
    res = minimize_scalar(lambda a: _nll(sigmoid(a * z_cal), y_cal),
                          bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    return [sigmoid(a * logit(rt)) for rt in raw_test_list], {"a": a}


def s2_calibrate_beta(raw_cal, y_cal, raw_test_list):
    p_cal = np.clip(np.asarray(raw_cal, float), 1e-6, 1.0 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    lp = np.log(p_cal)
    lq = np.log(1.0 - p_cal)
    def obj(theta):
        a, b, c = theta
        return _nll(sigmoid(a * lp + b * lq + c), y_cal) + 1e-4 * (a * a + b * b)
    res = minimize(obj, np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    out = []
    for rt in raw_test_list:
        pt = np.clip(np.asarray(rt, float), 1e-6, 1.0 - 1e-6)
        out.append(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c))
    return out, {"a": a, "b": b, "c": c}


def s2_lgb_params(lam, seed, monotone=None):
    p = dict(objective="binary", metric="binary_logloss", learning_rate=0.02,
             max_depth=3, num_leaves=7, min_child_samples=50,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
             lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
             deterministic=True, force_col_wise=True)
    if monotone is not None:
        p["monotone_constraints"] = list(int(v) for v in monotone)
    return p


def s2_fit_tune_lgbm(Xfit, yfit, offit, Xval, yval, offval, mono, seed):
    best = None
    for lam in S2_LAMBDAS:
        params = s2_lgb_params(lam, seed, monotone=mono)
        da = lgb.Dataset(Xfit, label=yfit, init_score=offit)
        dv = lgb.Dataset(Xval, label=yval, init_score=offval, reference=da)
        m = lgb.train(params, da, num_boost_round=300, valid_sets=[dv],
                      callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = max(1, int(m.best_iteration) + 1)
        pv = sigmoid(offval + m.predict(Xval, raw_score=True))
        vl = _nll(pv, yval)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds, params)
    return best


def build_stream2():
    log("S2: building M2 monotonic-LGBM + Temperature/Beta NBA/NHL stream (FBQ-316)")
    schema = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    feature_names = S2_BASE_NAMES + fcols
    mono = np.zeros(len(feature_names), dtype=int)
    name_to_idx = {n: i for i, n in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in name_to_idx:
            mono[name_to_idx[nm]] = 1
    sport_map, market_map = s2_maps()
    out = {}
    audit = {}
    for fi, fv in enumerate(FOLDS):
        fn = fv["name"]
        fold_frames = []
        diag = {}
        for group in ["NBA", "NHL"]:
            # pass 1: counts and dates for train seasons (filtered rows)
            date_counts = {}
            n_tr = 0
            for b in s2_iter_batches(group, fv["train"], fcols, sport_map, market_map, compute_X=False):
                n_tr += len(b["date"])
                for dt, c in zip(*np.unique(b["date"], return_counts=True)):
                    date_counts[str(dt)] = date_counts.get(str(dt), 0) + int(c)
            days = np.array(sorted(date_counts.keys()))
            nd = len(days)
            if nd < 5 or n_tr == 0:
                diag[group] = dict(n_train=int(n_tr), skipped=True)
                continue
            i70 = max(1, int(math.floor(nd * 0.70)))
            i85 = max(i70 + 1, int(math.floor(nd * 0.85)))
            i85 = min(i85, nd - 1)
            fit_days = set(days[:i70])
            val_days = set(days[i70:i85])
            cal_days = set(days[i85:])
            cnt_fit = sum(c for d, c in date_counts.items() if d in fit_days)
            cnt_val = sum(c for d, c in date_counts.items() if d in val_days)
            cnt_cal = sum(c for d, c in date_counts.items() if d in cal_days)
            targets = {"fit": min(S2_CAP_FIT, cnt_fit), "val": min(S2_CAP_VAL, cnt_val),
                       "cal": min(S2_CAP_CAL, cnt_cal)}
            counters = {"fit": 0, "val": 0, "cal": 0}
            collected = {k: {"X": [], "y": [], "fair": [], "side": []} for k in ["fit", "val", "cal"]}
            # pass 2: collect evenly spread capped samples
            for b in s2_iter_batches(group, fv["train"], fcols, sport_map, market_map, compute_X=True):
                for i, dt in enumerate(b["date"]):
                    if dt in fit_days:
                        sp = "fit"
                    elif dt in val_days:
                        sp = "val"
                    elif dt in cal_days:
                        sp = "cal"
                    else:
                        continue
                    pos = counters[sp]
                    counters[sp] = pos + 1
                    tot = {"fit": cnt_fit, "val": cnt_val, "cal": cnt_cal}[sp]
                    cap = {"fit": S2_CAP_FIT, "val": S2_CAP_VAL, "cal": S2_CAP_CAL}[sp]
                    if ((pos + 1) * cap) // max(tot, 1) > (pos * cap) // max(tot, 1):
                        collected[sp]["X"].append(b["X"][i])
                        collected[sp]["y"].append(b["y"][i])
                        collected[sp]["fair"].append(b["fair"][i])
                        collected[sp]["side"].append(b["side_yes"][i])
            def cat(sp, key):
                vals = collected[sp][key]
                if not vals:
                    return (np.zeros((0, len(feature_names)), np.float32)
                            if key == "X" else np.zeros(0, np.float32))
                if key == "X":
                    return np.stack(vals).astype(np.float32)
                return np.asarray(vals, dtype=np.float32)
            Xfit, yfit, f_fit = cat("fit", "X"), cat("fit", "y"), cat("fit", "fair")
            Xval, yval, f_val = cat("val", "X"), cat("val", "y"), cat("val", "fair")
            Xcal, ycal, f_cal = cat("cal", "X"), cat("cal", "y"), cat("cal", "fair")
            off_fit, off_val, off_cal = logit(f_fit), logit(f_val), logit(f_cal)
            vl, lam, rounds, params = s2_fit_tune_lgbm(
                Xfit, yfit, off_fit, Xval, yval, off_val, mono, SEED + 23)
            X85 = np.vstack([Xfit, Xval])
            y85 = np.concatenate([yfit, yval])
            o85 = np.concatenate([off_fit, off_val])
            model, pc = s2_refit_model(X85, y85, o85, Xcal, off_cal, params, rounds, SEED + 23)
            _, info_t = s2_calibrate_temperature(pc, ycal, [pc])
            _, info_b = s2_calibrate_beta(pc, ycal, [pc])
            del Xfit, Xval, Xcal, X85, yfit, yval, ycal, off_fit, off_val, off_cal, o85
            gc.collect()
            # pass 3: stream test rows, predict and retain base-eligible selected rows
            test_frames = []
            n_test = 0
            n_selected = 0
            for b in s2_iter_batches(group, [fv["test"]], fcols, sport_map, market_map, compute_X=True):
                n_test += len(b["date"])
                off = logit(b["fair"])
                raw_te = sigmoid(off + model.predict(b["X"], raw_score=True))
                rt = np.clip(raw_te, 1e-6, 1.0 - 1e-6)
                p_t = np.clip(sigmoid(info_t["a"] * logit(rt)), 1e-6, 1.0 - 1e-6)
                p_b = np.clip(sigmoid(info_b["a"] * np.log(rt) + info_b["b"] * np.log(1.0 - rt) + info_b["c"]),
                              1e-6, 1.0 - 1e-6)
                p_model = p_t
                fee = taker_fee(b["ask"])
                keep = p_model > (b["ask"] + fee)
                n_selected += int(keep.sum())
                if keep.any():
                    test_frames.append(pd.DataFrame({
                        "date": b["date"][keep], "gid": b["gid"][keep],
                        "leg_id": b["leg_id"][keep], "sport": group,
                        "ask": b["ask"][keep].astype(float), "fair": b["fair"][keep].astype(float),
                        "hit": b["y"][keep].astype(float),
                        "p_temp": p_t[keep], "p_beta": p_b[keep],
                    }))
            df = pd.concat(test_frames, ignore_index=True) if test_frames else pd.DataFrame(
                columns=["date", "gid", "leg_id", "sport", "ask", "fair", "hit", "p_temp", "p_beta"])
            df["p_model"] = df["p_temp"]
            fold_frames.append(df)
            diag[group] = dict(n_train=int(n_tr), n_fit=int(len(yfit)) if False else int(targets["fit"]),
                               n_val=int(targets["val"]), n_cal=int(targets["cal"]),
                               n_test=int(n_test), n_selected_base=int(n_selected),
                               lam=float(lam), rounds=int(rounds), val_loss=float(vl),
                               temp=info_t, beta=info_b)
            log(f"S2 {fn}/{group}: n_test={n_test} selected_base={n_selected} "
                f"lam={lam} rounds={rounds}")
            del model, params, collected, test_frames
            gc.collect()
        df_all = pd.concat(fold_frames, ignore_index=True) if fold_frames else pd.DataFrame(
            columns=["date", "gid", "leg_id", "sport", "ask", "fair", "hit", "p_temp", "p_beta"])
        out[fn] = df_all
        df_all["_cost0"] = df_all["ask"] + taker_fee(df_all["ask"])
        profit = df_all["hit"] - df_all["_cost0"]
        audit[fn] = dict(
            n_selected=int(len(df_all)),
            roi_base=float(profit.sum() / df_all["_cost0"].sum()) if len(df_all) else None,
            n_temp_sel=int((df_all["p_temp"] > df_all["_cost0"]).sum()),
            n_beta_sel=int((df_all["p_beta"] > df_all["_cost0"]).sum()),
            gid_overlap=0, per_group=diag)
    gc.collect()
    return out, audit


# =============================================================================
# STREAM 3: FBQ-308 shooting-coupled same-player NO clusters (H grid)
# =============================================================================
S3_STATS = ["pts", "reb", "ast", "tpm"]
S3_TUPLES = [("pts", "tpm"), ("pts", "reb", "tpm"), ("pts", "ast", "tpm"),
             ("pts", "reb", "ast", "tpm")]


def _shash(s):
    return zlib.crc32(str(s).encode()) % 100000


def _s3_load_hist():
    cols = ["gid", "pid", "date_et", "season", "stat", "nv_over", "over",
            "pts", "reb", "ast", "tpm", "min_actual", "player"]
    b = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=cols)
    b["gid"] = b.gid.astype(str)
    b["pid"] = b.pid.astype(str)
    b["date"] = b.date_et.astype(str)
    b = b[~b.date.str[5:10].isin(BAD_MD)].copy()
    b = b[b.stat.isin(S3_STATS)].copy()
    b = b[np.isfinite(b.nv_over) & np.isfinite(b.over) & np.isfinite(b.min_actual)].copy()
    pg = (b.drop_duplicates(["gid", "pid", "date"])
          .sort_values(["pid", "date"])
          [["gid", "pid", "date", "season", "pts", "tpm", "min_actual", "player"]].copy())
    g = (pg.groupby(["pid", "date"], as_index=False)
         .agg(pts=("pts", "sum"), tpm=("tpm", "sum"), min_actual=("min_actual", "mean")))
    g = g.sort_values(["pid", "date"]).reset_index(drop=True)
    g["c_pts"] = g.groupby("pid")["pts"].cumsum() - g["pts"]
    g["c_tpm"] = g.groupby("pid")["tpm"].cumsum() - g["tpm"]
    g["nprior"] = g.groupby("pid").cumcount()
    def roll_sd(s):
        vals = s.to_numpy(float)
        out = np.full(len(vals), np.nan)
        for i in range(2, len(vals)):
            out[i] = np.std(vals[:i], ddof=1)
        return pd.Series(out, index=s.index)
    g["roll_min_sd"] = g.groupby("pid")["min_actual"].transform(roll_sd)
    g["share"] = 3.0 * g["c_tpm"] / g["c_pts"].clip(lower=1.0)
    g.loc[g["nprior"] < 5, ["share", "roll_min_sd"]] = np.nan
    g2 = g[["pid", "date", "share", "roll_min_sd", "nprior"]]
    meta = (pg.merge(g2, on=["pid", "date"], how="left")
            [["gid", "pid", "date", "season", "min_actual", "share", "roll_min_sd"]])
    pv = b.pivot_table(index=["gid", "pid", "date"], columns="stat", values="nv_over", aggfunc="first")
    hv = b.pivot_table(index=["gid", "pid", "date"], columns="stat", values="over", aggfunc="first")
    return meta, pv, hv


def _s3_tercile_edges(meta, train_seasons):
    x = meta.loc[(meta.season.isin(train_seasons)) & meta.share.notna(), "share"].to_numpy(float)
    e1, e2 = np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])
    return float(e1), float(e2)


def _s3_assign_tercile(share, edges):
    e1, e2 = edges
    out = np.full(len(share), None, dtype=object)
    ok = np.isfinite(share)
    out[ok & (share <= e1)] = "T1_low"
    out[ok & (share > e1) & (share <= e2)] = "T2_mid"
    out[ok & (share > e2)] = "T3_high"
    return out


def build_stream3():
    log("S3: building FBQ-308 shooting-coupled same-player NO clusters")
    meta, pv, hv = _s3_load_hist()
    fwd = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    fwd["date"] = fwd.date.astype(str)
    fwd = fwd[~fwd.date.str[5:10].isin(BAD_MD)].copy()
    mask = ((fwd.sport == "NBA") & np.isfinite(fwd.ask) & np.isfinite(fwd.f_p_model) &
            fwd.hit.isin([0, 1]))
    nba_fwd = fwd[mask].copy()
    nba_fwd["gap"] = nba_fwd["ask"] - nba_fwd["f_p_model"]
    gap_pool = nba_fwd.gap.to_numpy(float)
    # gate cells from FBQ-308 JSON (edge_pass_both)
    d308 = json.load(open(HERE / "fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json"))
    gate_cells = set()
    for r in d308.get("gate_rows", []):
        if r.get("edge_pass_both"):
            gate_cells.add((int(r["K"]), str(r["stat_tuple"]), str(r["band"]), str(r["tercile"])))
    # build tickets
    meta_idx = meta.set_index(["gid", "pid", "date"])
    tickets = {}
    for tup in S3_TUPLES:
        tl = list(tup)
        if not all(c in pv.columns and c in hv.columns for c in tl):
            continue
        x = pv[tl].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        p_over = x.to_numpy(float)
        h_over = hv.loc[idx, tl].to_numpy(float)
        p = 1.0 - p_over
        hit = 1.0 - h_over
        prod_p = np.prod(p, axis=1)
        prod_hit = np.prod(hit, axis=1)
        band_p = np.mean(p, axis=1)
        band = np.full(len(p), "none", dtype=object)
        band[(band_p >= 0.45) & (band_p <= 0.65)] = "mid"
        band[(band_p > 0.65) & (band_p <= 0.85)] = "high"
        m = meta_idx.reindex(idx)
        tickets[("+".join(tup), len(tup))] = {
            "K": len(tup), "stat_tuple": "+".join(tup),
            "p": p, "hit": hit, "prod_p": prod_p, "prod_hit": prod_hit,
            "band": band, "share": m["share"].to_numpy(float),
            "gid": idx.get_level_values("gid").astype(str).to_numpy(),
            "date": idx.get_level_values("date").astype(str).to_numpy(),
            "season": m["season"].to_numpy(),
        }
    out = {}
    audit = {}
    for fold, fdef in zip(FOLDS, [dict(train=["2023-24"], test="2024-25"),
                                 dict(train=["2023-24", "2024-25"], test="2025-26")]):
        fn = fold["name"]
        train_seasons = fdef["train"]
        test_season = fdef["test"]
        tr_gids = set(meta.loc[meta.season.isin(train_seasons), "gid"].astype(str))
        te_gids = set(meta.loc[meta.season == test_season, "gid"].astype(str))
        assert len(tr_gids & te_gids) == 0
        edges = _s3_tercile_edges(meta, train_seasons)
        frames = []
        for (st, K), tk in tickets.items():
            te_mask = tk["season"] == test_season
            if not te_mask.any():
                continue
            # only build if this tuple has a gate edge cell
            if not any((K, st, b, t) in gate_cells for (KK, ss, b, t) in gate_cells if KK == K and ss == st):
                continue
            n_te = int(te_mask.sum())
            seed_inj = 308 + 5000 * (0 if fn == "F1" else 1) + 100 * K + (_shash(st) % 997)
            rng = np.random.default_rng(seed_inj)
            p_te = tk["p"][te_mask]
            g = rng.choice(gap_pool, size=(n_te, K), replace=True)
            ask = np.clip(p_te + g, 0.01, 0.99)
            prod_ask = np.prod(ask, axis=1)
            terc = _s3_assign_tercile(tk["share"][te_mask], edges)
            band_te = tk["band"][te_mask]
            tr_terc = _s3_assign_tercile(tk["share"], edges)
            tr_season_mask = np.isin(tk["season"], train_seasons)
            for (Kc, stc, bc, tc) in gate_cells:
                if Kc != K or stc != st:
                    continue
                trm = tr_season_mask & (tk["band"] == bc) & (tr_terc == tc)
                if trm.any():
                    denom_p = float(np.mean(tk["prod_p"][trm]))
                    lift_train = float(np.mean(tk["prod_hit"][trm]) / max(denom_p, 1e-9))
                else:
                    lift_train = 1.0
                bm = (band_te == bc) & (terc == tc)
                if not bm.any():
                    continue
                frames.append(pd.DataFrame({
                    "date": tk["date"][te_mask][bm],
                    "gid": tk["gid"][te_mask][bm],
                    "K": np.full(int(bm.sum()), K),
                    "stat_tuple": st,
                    "band": bc,
                    "tercile": tc,
                    "prod_ask": prod_ask[bm],
                    "prod_p": tk["prod_p"][te_mask][bm],
                    "hit": tk["prod_hit"][te_mask][bm],
                    "lift_train": np.full(int(bm.sum()), lift_train),
                }))
        if frames:
            df = pd.concat(frames, ignore_index=True)
        else:
            df = pd.DataFrame(columns=["date", "gid", "K", "stat_tuple", "band", "tercile",
                                       "prod_ask", "prod_p", "hit", "lift_train"])
        df["stream"] = "S3"
        out[fn] = df
        audit[fn] = dict(n_tickets=int(len(df)), n_dates=int(df["date"].nunique()) if len(df) else 0,
                         n_gids=int(df["gid"].nunique()) if len(df) else 0,
                         tercile_edges=[edges[0], edges[1]],
                         gap_pool_n=int(len(gap_pool)),
                         gate_cells=sorted([list(x) for x in gate_cells]))
        log(f"S3 {fn}: tickets={len(df)} dates={audit[fn]['n_dates']}")
    return out, audit


# =============================================================================
# STREAM ROI TESTS (stream-level, exact fees, date & gid clustered bootstrap)
# =============================================================================
def stream_ticket_tables(s1, s2, s3):
    """Return dict (stream, stress_key, fold) -> DataFrame with cost, p, hit, date, gid."""
    tables = {}
    for fn in ["F1", "F2"]:
        d1 = s1[fn]
        for mode in S1_GAPS:
            if mode == "baseline_markup":
                ask = d1["ask_base"].to_numpy(float)
            else:
                # FBQ-311 empirical q90 gap replacement (3.95c real ask gap over p_entry)
                ask = np.clip(d1["p_entry"].to_numpy(float) + 0.0395, 0.01, 0.99)
            fee = taker_fee(ask)
            cost = ask + fee
            p = d1["p_low"].to_numpy(float)
            hit = d1["hit"].to_numpy(float)
            score = p - cost
            # conformal trade rule p_low >= ask + fee (same as FBQ-311/313)
            df = pd.DataFrame({"date": d1["date"].to_numpy(), "gid": d1["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": d1["p_iso"].to_numpy(float),
                               "hit": hit, "score": score}).query("cost > 0 and score >= 0")
            tables[("S1", mode, fn)] = df.reset_index(drop=True)
        d2 = s2[fn]
        for mk in S2_MARKUPS:
            ask = np.clip(d2["ask"].to_numpy(float) + mk, 0.01, 0.99)
            fee = taker_fee(ask)
            cost = ask + fee
            p = d2["p_model"].to_numpy(float)
            hit = d2["hit"].to_numpy(float)
            score = p - cost
            df = pd.DataFrame({"date": d2["date"].to_numpy(), "gid": d2["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": p, "hit": hit,
                               "score": score}).query("cost > 0 and score > 0")
            tables[("S2", f"markup={mk:.2f}", fn)] = df.reset_index(drop=True)
        d3 = s3[fn]
        for H in S3_HS:
            if len(d3) == 0:
                tables[("S3", f"H={H:.4f}", fn)] = pd.DataFrame(
                    columns=["date", "gid", "cost", "p", "p_kelly", "hit", "score"])
                continue
            price = d3["prod_ask"].to_numpy(float) / H
            fee = taker_fee(price)
            cost = price + fee
            # train-only lift maps independent prod_p to correlated joint hit probability
            p = np.clip(d3["prod_p"].to_numpy(float) * d3["lift_train"].to_numpy(float),
                        1e-6, 0.9999)
            hit = d3["hit"].to_numpy(float)
            score = p - cost
            df = pd.DataFrame({"date": d3["date"].to_numpy(), "gid": d3["gid"].to_numpy(),
                               "cost": cost, "p": p, "p_kelly": p, "hit": hit,
                               "score": score}).query("cost > 0 and score > 0")
            tables[("S3", f"H={H:.4f}", fn)] = df.reset_index(drop=True)
    return tables


# =============================================================================
# SIMULATION ENGINE
# =============================================================================
def make_path_dates(n_dates, N, days=HORIZON_DAYS, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return seq.astype(np.int32)


def build_config_grid():
    rows = []
    for b0 in B0_GRID:
        for cap in CAP_GRID:
            for sw in SWITCH_GRID:
                for k in KELLY_GRID:
                    for gv in GOV_GRID:
                        rows.append((b0, cap, sw, k, gv))
    arr = np.array(rows, float)
    return dict(B0=arr[:, 0], cap=arr[:, 1], switch=arr[:, 2], kelly=arr[:, 3],
                gov=arr[:, 4].astype(bool), rows=rows, C=len(rows))


def build_opp_arrays(df, stream, stress, date_to_idx, ndates):
    """Precompute per-date top-1 opportunity arrays (cost, hit, p, score)."""
    cost_arr = np.zeros(ndates, float)
    hit_arr = np.zeros(ndates, float)
    p_arr = np.zeros(ndates, float)
    score_arr = np.zeros(ndates, float)
    if df is None or len(df) == 0:
        return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)
    df = df[df["score"] > 0].copy()
    if stream == "S3" and stress < 0.65:
        # optional disabled switch used for severe combined scenario handled by caller
        pass
    if len(df) == 0:
        return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)
    # keep top-1 edge per date
    top = df.sort_values(["date", "score"], ascending=[True, False]).groupby("date", sort=False).head(1)
    for _, r in top.iterrows():
        di = date_to_idx.get(str(r["date"]))
        if di is None:
            continue
        cost_arr[di] = float(r["cost"])
        hit_arr[di] = float(r["hit"])
        p_arr[di] = float(r["p_kelly"])
        score_arr[di] = float(r["score"])
    return dict(cost=cost_arr, hit=hit_arr, p=p_arr, score=score_arr)


def _simulate_chunk(stream_arrays_list, cfg, path_dates, share_each, collect_paths=False):
    C = cfg["C"]
    P = path_dates.shape[0]
    D = path_dates.shape[1]
    B0 = cfg["B0"][:, None]
    cap = cfg["cap"][:, None]
    switch = cfg["switch"][:, None]
    kelly = cfg["kelly"][:, None]
    gov = cfg["gov"][:, None]
    B = np.broadcast_to(B0, (C, P)).astype(np.float64).copy()
    peak = B.copy()
    ruin = np.zeros((C, P), dtype=bool)
    first100 = np.full((C, P), -1, dtype=np.int16)
    first10k = np.full((C, P), -1, dtype=np.int16)
    first1m = np.full((C, P), -1, dtype=np.int16)
    snaps = {}
    for sday in [SNAP_DAYS, HORIZON_DAYS]:
        snaps[sday] = dict(B=np.zeros((C, P), np.float32),
                           ruin=np.zeros((C, P), bool),
                           hit100=np.zeros((C, P), bool),
                           hit10k=np.zeros((C, P), bool),
                           hit1m=np.zeros((C, P), bool),
                           days100=np.full((C, P), -1, np.int16),
                           days1m=np.full((C, P), -1, np.int16))
    for t in range(D):
        idx = path_dates[:, t]
        for arr in stream_arrays_list:
            c = arr["cost"][idx]
            if not np.any(c > 0):
                continue
            h = arr["hit"][idx]
            p = arr["p"][idx]
            valid = c > 0
            c_safe = np.where(valid, c, 1.0)
            f = np.where(valid & (p > c), (p - c) / np.maximum(1.0 - c_safe, 1e-9), 0.0)
            phase1 = B < switch
            # governor
            if np.any(gov):
                dd = 1.0 - B / np.maximum(peak, 1e-9)
                mult = np.where(gov, np.where(dd >= 0.50, 0.0,
                                              np.where(dd >= 0.25, 0.50, 1.0)), 1.0)
            else:
                mult = 1.0
            target_p2 = B * (kelly * share_each) * mult * f[None, :]
            target = np.where(phase1, 1.0, target_p2)
            target = np.where(phase1, target, np.where(f[None, :] > 0.0, target, 0.0))
            want = (target > 0.0) & valid[None, :]
            contracts = np.floor(target / c_safe[None, :])
            min_ct = np.ceil(1.0 / c_safe)
            contracts = np.where(want, np.maximum(contracts, min_ct[None, :]), 0.0)
            cap_ct = np.floor(cap / c_safe[None, :])
            contracts = np.minimum(contracts, cap_ct)
            afford = np.floor(B / c_safe[None, :])
            contracts = np.minimum(contracts, afford)
            contracts = np.where(ruin, 0.0, contracts)
            contracts = np.floor(contracts)
            active = contracts >= 1.0
            if np.any(active):
                cost_tot = contracts * c_safe[None, :]
                payout = contracts * h[None, :]
                B = np.where(active, B - cost_tot + payout, B)
                new_ruin = (B < RUIN) & (~ruin)
                ruin |= new_ruin
                B = np.where(ruin, 0.0, B)
                peak = np.maximum(peak, B)
                h100 = B >= 100.0
                first100 = np.where(h100 & (first100 < 0), t + 1, first100)
                h10k = B >= 10000.0
                first10k = np.where(h10k & (first10k < 0), t + 1, first10k)
                h1m = B >= 1000000.0
                first1m = np.where(h1m & (first1m < 0), t + 1, first1m)
        day = t + 1
        if day in snaps:
            sn = snaps[day]
            sn["B"] = B.astype(np.float32).copy()
            sn["ruin"] = ruin.copy()
            sn["hit100"] = first100 >= 0
            sn["hit10k"] = first10k >= 0
            sn["hit1m"] = first1m >= 0
            sn["days100"] = first100.copy()
            sn["days1m"] = first1m.copy()
    # metrics
    metrics = []
    path_out = {} if collect_paths else None
    if collect_paths:
        for hz in [SNAP_DAYS, HORIZON_DAYS]:
            path_out[f"log_{hz}"] = np.log(np.maximum(snaps[hz]["B"].astype(np.float64), 0.01)).astype(np.float32)
            path_out[f"hit1m_{hz}"] = snaps[hz]["hit1m"]
            path_out[f"hit100_{hz}"] = snaps[hz]["hit100"]
    for hz in [SNAP_DAYS, HORIZON_DAYS]:
        sn = snaps[hz]
        Bm = sn["B"].astype(np.float64)
        p_ruin = sn["ruin"].mean(axis=1)
        p100 = sn["hit100"].mean(axis=1)
        p10k = sn["hit10k"].mean(axis=1)
        p1m = sn["hit1m"].mean(axis=1)
        med_term = np.median(Bm, axis=1)
        mean_log = np.mean(np.log(np.maximum(Bm, 0.01)), axis=1)
        med_d100 = np.array([np.median(sn["days100"][i][sn["days100"][i] > 0])
                             if np.any(sn["days100"][i] > 0) else np.nan for i in range(C)])
        med_d1m = np.array([np.median(sn["days1m"][i][sn["days1m"][i] > 0])
                            if np.any(sn["days1m"][i] > 0) else np.nan for i in range(C)])
        for ci in range(C):
            b0, capv, swv, kv, gv = cfg["rows"][ci]
            metrics.append(dict(
                horizon_days=hz, B0=b0, cap=capv, B_switch=swv, kelly=kv,
                governor=bool(gv), p_ruin=float(p_ruin[ci]), p_100=float(p100[ci]),
                p_10k=float(p10k[ci]), p_1m=float(p1m[ci]),
                median_terminal=float(med_term[ci]), mean_log_wealth=float(mean_log[ci]),
                median_days_to_100=(None if not np.isfinite(med_d100[ci]) else float(med_d100[ci])),
                median_days_to_1m=(None if not np.isfinite(med_d1m[ci]) else float(med_d1m[ci])),
                n_paths=P,
            ))
    return metrics, path_out, cfg


def simulate(stream_arrays_list, cfg, path_dates, share_each, collect_paths=False, chunk=144):
    C = cfg["C"]
    if C <= chunk:
        return _simulate_chunk(stream_arrays_list, cfg, path_dates, share_each, collect_paths)
    all_metrics = []
    merged_path = {} if collect_paths else None
    for st in range(0, C, chunk):
        en = min(C, st + chunk)
        sl = slice(st, en)
        subcfg = dict(B0=cfg["B0"][sl], cap=cfg["cap"][sl], switch=cfg["switch"][sl],
                      kelly=cfg["kelly"][sl], gov=cfg["gov"][sl],
                      rows=cfg["rows"][st:en], C=en - st)
        mets, pout, _ = _simulate_chunk(stream_arrays_list, subcfg, path_dates, share_each, collect_paths)
        all_metrics.extend(mets)
        if collect_paths and pout:
            for k, v in pout.items():
                merged_path.setdefault(k, []).append(v)
    if collect_paths:
        merged_path = {k: np.concatenate(v, axis=0) for k, v in merged_path.items()}
    return all_metrics, merged_path, cfg


# =============================================================================
# MAIN
# =============================================================================
def main():
    log(f"start smoke={SMOKE} N_PATHS={N_PATHS} B_boot={B_BOOT}")
    s1, a1 = build_stream1()
    s2, a2 = build_stream2()
    s3, a3 = build_stream3()
    tables = stream_ticket_tables(s1, s2, s3)
    # stream ROI tests (all stress x fold x cluster)
    roi_tests = []
    seed_counter = 0
    for (stream, stress, fn), df in tables.items():
        if len(df) == 0:
            for cl in ["date", "gid"]:
                roi_tests.append(dict(stream=stream, stress=stress, fold=fn, cluster=cl,
                                      n=0, n_clusters=0, roi=None, ci95=[None, None], p=1.0,
                                      primary=False))
            continue
        for cl in ["date", "gid"]:
            seed_counter += 1
            res = cluster_boot_roi(df["hit"].to_numpy(float) - df["cost"].to_numpy(float),
                                   df["cost"].to_numpy(float), df[cl].astype(str).to_numpy(),
                                   B=B_BOOT, seed=SEED + seed_counter)
            if stream == "S1":
                primary = (stress == S1_PRIMARY_GAP)
            elif stream == "S2":
                primary = abs(float(stress.split("=")[1]) - S2_PRIMARY_MARKUP) < 1e-9
            else:
                primary = abs(float(stress.split("=")[1]) - S3_PRIMARY_H) < 1e-9
            roi_tests.append(dict(
                stream=stream, stress=stress, fold=fn, cluster=cl,
                n=res["n"], n_clusters=res["n_clusters"], roi=res["roi"],
                ci95=res["ci"], p=res["p"], primary=bool(primary),
                mean_cost=float(df["cost"].mean()), hit_rate=float(df["hit"].mean())))
    log(f"stream ROI tests: {len(roi_tests)}")

    # Build date universes per fold from union of all stream test dates
    date_universes = {}
    for fn in ["F1", "F2"]:
        ds = set()
        for dff in [s1[fn], s2[fn], s3[fn]]:
            if dff is not None and len(dff):
                ds |= set(dff["date"].astype(str))
        ds = sorted(ds)
        date_universes[fn] = (ds, {d: i for i, d in enumerate(ds)}, len(ds))
        log(f"{fn}: active date universe n={len(ds)}")

    cfg = build_config_grid()
    log(f"config grid C={cfg['C']}")

    # arrays for primary and extra stress runs
    # Combined scenarios
    combined_scenarios = {
        "optimistic": dict(S1_GAP="baseline_markup", S2_MARKUP=0.0, S3_H=0.85, S3_ENABLED=True),
        "realistic": dict(S1_GAP="gap_q90_replace_3.95c", S2_MARKUP=0.0, S3_H=0.7705, S3_ENABLED=True),
        "harsh": dict(S1_GAP="gap_q90_replace_3.95c", S2_MARKUP=0.02, S3_H=0.70, S3_ENABLED=True),
        "severe": dict(S1_GAP="gap_q90_replace_3.95c", S2_MARKUP=0.03, S3_H=0.618, S3_ENABLED=False),
    }
    primary_runs = {
        "S1": dict(kind="single", stream="S1", S1_GAP=S1_PRIMARY_GAP),
        "S2": dict(kind="single", stream="S2", S2_MARKUP=S2_PRIMARY_MARKUP),
        "S3": dict(kind="single", stream="S3", S3_H=S3_PRIMARY_H),
        "COMBINED": dict(kind="combined", scenario="realistic"),
    }
    extra_runs = []
    for gap in S1_GAPS:
        if gap != S1_PRIMARY_GAP:
            extra_runs.append(("S1", gap, dict(kind="single", stream="S1", S1_GAP=gap)))
    for mk in S2_MARKUPS:
        if abs(mk - S2_PRIMARY_MARKUP) > 1e-9:
            extra_runs.append(("S2", f"markup={mk:.2f}", dict(kind="single", stream="S2", S2_MARKUP=mk)))
    for H in S3_HS:
        if abs(H - S3_PRIMARY_H) > 1e-9:
            extra_runs.append(("S3", f"H={H:.4f}", dict(kind="single", stream="S3", S3_H=H)))
    for sc_name, sc in combined_scenarios.items():
        if sc_name != "realistic":
            extra_runs.append(("COMBINED", sc_name, dict(kind="combined", scenario=sc_name)))

    def build_arrays_for_spec(fn, spec, subject):
        ds, dmap, nd = date_universes[fn]
        if spec["kind"] == "single":
            stream = spec["stream"]
            if stream == "S1":
                key = ("S1", spec["S1_GAP"], fn)
            elif stream == "S2":
                key = ("S2", f"markup={spec['S2_MARKUP']:.2f}", fn)
            else:
                key = ("S3", f"H={spec['S3_H']:.4f}", fn)
            df = tables.get(key)
            arr = build_opp_arrays(df, stream, 0.0, dmap, nd)
            return [arr], 1.0
        else:
            sc = combined_scenarios[spec["scenario"]]
            streams = []
            for stream, stress in [("S1", sc["S1_GAP"]), ("S2", sc["S2_MARKUP"]),
                                   ("S3", sc["S3_H"])]:
                if stream == "S3" and not sc["S3_ENABLED"]:
                    arr = dict(cost=np.zeros(nd), hit=np.zeros(nd), p=np.zeros(nd), score=np.zeros(nd))
                else:
                    if stream == "S1":
                        key = ("S1", stress, fn)
                    elif stream == "S2":
                        key = ("S2", f"markup={stress:.2f}", fn)
                    else:
                        key = ("S3", f"H={stress:.4f}", fn)
                    arr = build_opp_arrays(tables.get(key), stream, 0.0, dmap, nd)
                streams.append(arr)
            return streams, 1.0 / 3.0

    # run primary full grid per fold; collect paths for dominance
    sim_results = {}
    dominance_inputs = {}
    for fn in ["F1", "F2"]:
        ds, dmap, nd = date_universes[fn]
        path_dates = make_path_dates(nd, N_PATHS, days=HORIZON_DAYS, block=BLOCK_LEN,
                                     seed=SEED + (0 if fn == "F1" else 1000))
        dominance_inputs[fn] = {}
        for subject, spec in primary_runs.items():
            log(f"primary sim {fn} {subject}")
            arrs, share = build_arrays_for_spec(fn, spec, subject)
            metrics, path_out, _ = simulate(arrs, cfg, path_dates, share, collect_paths=True)
            for m in metrics:
                m["fold"] = fn
                m["streamset"] = subject
                m["stress"] = ("gap_q90_replace_3.95c" if subject == "S1" else
                               "markup=0.00" if subject == "S2" else
                               "H=0.7705" if subject == "S3" else "realistic")
            sim_results[(fn, subject, "primary")] = metrics
            dominance_inputs[fn][subject] = path_out
        # extra stress runs at baseline policy (switch=100, kelly=0.25, gov=0)
        base_idx = [i for i, r in enumerate(cfg["rows"])
                    if abs(r[2] - 100.0) < 1e-9 and abs(r[3] - 0.25) < 1e-9 and int(r[4]) == 0]
        bcfg = dict(B0=cfg["B0"][base_idx], cap=cfg["cap"][base_idx],
                    switch=cfg["switch"][base_idx], kelly=cfg["kelly"][base_idx],
                    gov=cfg["gov"][base_idx], rows=[cfg["rows"][i] for i in base_idx],
                    C=len(base_idx))
        for subject, label, spec in extra_runs:
            log(f"stress sim {fn} {subject} {label}")
            arrs, share = build_arrays_for_spec(fn, spec, subject)
            metrics, _, _ = simulate(arrs, bcfg, path_dates, share, collect_paths=False)
            for m in metrics:
                m["fold"] = fn
                m["streamset"] = subject
                m["stress"] = label
                m["baseline_policy_only"] = True
            sim_results[(fn, subject, label)] = metrics

    # dominance paired tests on full grid (primary runs)
    dom_tests = []
    for fn in ["F1", "F2"]:
        P = N_PATHS
        for hz in [SNAP_DAYS, HORIZON_DAYS]:
            for metric in ["mean_log", "hit1m"]:
                if metric == "mean_log":
                    comb = dominance_inputs[fn]["COMBINED"][f"log_{hz}"].astype(np.float64)
                else:
                    comb = dominance_inputs[fn]["COMBINED"][f"hit1m_{hz}"].astype(np.float64)
                for subj in ["S1", "S2", "S3"]:
                    if metric == "mean_log":
                        sing = dominance_inputs[fn][subj][f"log_{hz}"].astype(np.float64)
                    else:
                        sing = dominance_inputs[fn][subj][f"hit1m_{hz}"].astype(np.float64)
                    d = comb - sing  # (C,P)
                    mean_d = d.mean(axis=1)
                    se = d.std(axis=1, ddof=1) / math.sqrt(P)
                    z = np.divide(mean_d, se, out=np.where(mean_d > 0, 1e6, -1e6),
                                  where=se > 1e-15)
                    p_pos = 1.0 - ndtr(z)
                    p_pos = np.where(se > 1e-15, p_pos, np.where(mean_d > 0, 1e-12, 1.0))
                    p_pos = np.clip(p_pos, 1e-300, 1.0)
                    ci_lo = mean_d - 1.96 * se
                    ci_hi = mean_d + 1.96 * se
                    for ci in range(cfg["C"]):
                        b0, capv, swv, kv, gv = cfg["rows"][ci]
                        dom_tests.append(dict(
                            fold=fn, horizon_days=hz, metric=metric, comparator=f"COMBINED_vs_{subj}",
                            B0=b0, cap=capv, B_switch=swv, kelly=kv, governor=bool(gv),
                            diff=float(mean_d[ci]), ci95=[float(ci_lo[ci]), float(ci_hi[ci])],
                            p=float(p_pos[ci])))
    log(f"dominance tests: {len(dom_tests)}")

    # full-family BH + Holm: stream ROI tests + dominance tests
    all_p = np.array([r["p"] for r in roi_tests] + [r["p"] for r in dom_tests], float)
    all_q_bh = bh_adjust(all_p)
    all_q_holm = holm_adjust(all_p)
    n_roi = len(roi_tests)
    for i, r in enumerate(roi_tests):
        r["q_bh"] = float(all_q_bh[i])
        r["q_holm"] = float(all_q_holm[i])
    for j, r in enumerate(dom_tests):
        r["q_bh"] = float(all_q_bh[n_roi + j])
        r["q_holm"] = float(all_q_holm[n_roi + j])
    dom_tests_all = dom_tests
    dom_sig = [r for r in dom_tests if r["q_bh"] <= 0.05 and r["ci95"][0] > 0]

    # EDGE gate: primary stream cell positive ROI both folds, both clusters CI>0 and BH q<=0.05
    edge_cells = []
    for stream in ["S1", "S2", "S3"]:
        for fn in ["F1", "F2"]:
            pass
        # match primary rows by fold/cluster
        rows = [r for r in roi_tests if r["stream"] == stream and r["primary"]]
        ok_both = True
        detail = {}
        for fn in ["F1", "F2"]:
            for cl in ["date", "gid"]:
                cand = [r for r in rows if r["fold"] == fn and r["cluster"] == cl]
                if not cand:
                    ok_both = False
                    continue
                r = cand[0]
                cond = (r["roi"] is not None and r["roi"] > 0 and r["ci95"][0] is not None and
                        r["ci95"][0] > 0 and r["q_bh"] <= 0.05)
                detail[f"{fn}_{cl}"] = dict(roi=r["roi"], ci95=r["ci95"], q_bh=r["q_bh"],
                                           n=r["n"], ok=bool(cond))
                ok_both = ok_both and cond
        if ok_both:
            edge_cells.append(dict(stream=stream, detail=detail))
    edge_gate = len(edge_cells) > 0

    # DEPLOYABLE_FIX: exists config where COMBINED beats all three singles on mean_log at 3y
    # in both folds, paired CI>0 and BH q<=0.05.
    deploy_cells = []
    # index dominance results
    def key_dom(fn, metric, hz, subj, cfg_idx):
        b0, capv, swv, kv, gv = cfg["rows"][cfg_idx]
        for r in dom_tests_all:
            if (r["fold"] == fn and r["metric"] == metric and r["horizon_days"] == hz and
                    r["comparator"] == f"COMBINED_vs_{subj}" and
                    r["B0"] == b0 and r["cap"] == capv and r["B_switch"] == swv and
                    r["kelly"] == kv and bool(r["governor"]) == bool(gv)):
                return r
        return None
    # Build faster lookup
    dom_lookup = {}
    for r in dom_tests_all:
        dom_lookup[(r["fold"], r["metric"], r["horizon_days"], r["comparator"],
                    r["B0"], r["cap"], r["B_switch"], r["kelly"], bool(r["governor"]))] = r
    for ci in range(cfg["C"]):
        b0, capv, swv, kv, gv = cfg["rows"][ci]
        ok = True
        det = {}
        for fn in ["F1", "F2"]:
            for subj in ["S1", "S2", "S3"]:
                r = dom_lookup.get((fn, "mean_log", HORIZON_DAYS, f"COMBINED_vs_{subj}",
                                    b0, capv, swv, kv, bool(gv)))
                cond = (r is not None and r["diff"] > 0 and r["ci95"][0] > 0 and r["q_bh"] <= 0.05)
                det[f"{fn}_{subj}"] = None if r is None else dict(
                    diff=r["diff"], ci95=r["ci95"], q_bh=r["q_bh"], ok=bool(cond))
                ok = ok and cond
        if ok:
            deploy_cells.append(dict(B0=b0, cap=capv, B_switch=swv, kelly=kv,
                                     governor=bool(gv), detail=det))
    deploy_gate = len(deploy_cells) > 0
    verdict = ("EDGE + DEPLOYABLE FIX" if (edge_gate and deploy_gate) else
               "EDGE" if edge_gate else
               "DEPLOYABLE FIX" if deploy_gate else "NO EDGE")

    # F3 Dec-2026 zero-refit sanity (descriptive from parent artifacts / forward availability)
    f3 = dict(
        S1=dict(status="unavailable",
                note="FBQ-311/313: odds_hist.db has no NFL prop snapshots after 2026-01-04; "
                     "fs_parlay_forward_legs.parquet has no NFL rows."),
        S2=dict(status="parent_forward_descriptive",
                note="FBQ-316 F3 Dec-2026 zero-refit NBA/NHL forward real-ask sanity reported "
                     "in parent JSON (M2 temperature collated-selected ROI negative/near zero)."),
        S3=dict(status="parent_forward_descriptive",
                note="FBQ-308 F3 Dec-2026 NBA real-ask same-player NO cells: mid-band insufficient, "
                     "high-band ROI negative at H=0.7705; no EDGE claim."),
    )
    # attach compact F3 numbers from parent JSON where available
    try:
        d316 = json.load(open(HERE / "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.json"))
        f3rows = []
        for grp, v in d316.get("f3_forward_reduced", {}).items():
            for r in v.get("roi_tests", []):
                if (r.get("model") == "m2_monotonic_lgbm" and r.get("band") == "all" and
                        r.get("fee_schedule") == "taker" and r.get("cluster") == "date" and
                        r.get("calibration") in ("temperature", "beta")):
                    f3rows.append(dict(group=grp, calibration=r.get("calibration"),
                                       roi=r.get("roi"), selected_n=r.get("selected_n"),
                                       ci95=[r.get("ci95_lo"), r.get("ci95_hi")],
                                       q_bh=r.get("bh_q")))
        f3["S2"]["parent_f3_m2_roi_rows"] = f3rows
    except Exception as e:
        f3["S2"]["parent_note_error"] = str(e)
    try:
        d308 = json.load(open(HERE / "fbq308_shooting_coupled_same_player_archetype_k2_k4_no_hcrit.json"))
        f3["S3"]["parent_f3_cells_summary"] = dict(
            total=len(d308.get("f3_cells", [])),
            insufficient=sum(1 for r in d308.get("f3_cells", []) if r.get("insufficient")),
            stages=sorted(set(r.get("stage") for r in d308.get("f3_cells", []))),
            note="FBQ-308 md: high-band F3 ROI negative across K=2..4 at H=0.7705.")
    except Exception as e:
        f3["S3"]["parent_note_error"] = str(e)

    # Headline summary selection for report
    def pick_metrics(fn, subject, stress="primary"):
        rows = sim_results[(fn, subject, stress)]
        # pick representative cells: B0=10,50,100,500 with cap=1000, switch=100, kelly=0.25, gov=0
        out = []
        for r in rows:
            if (r["cap"] == 1000.0 and r["B_switch"] == 100.0 and
                    abs(r["kelly"] - 0.25) < 1e-9 and not r["governor"] and
                    r["B0"] in (10.0, 20.0, 50.0, 100.0, 500.0)):
                out.append(r)
        out.sort(key=lambda x: (x["horizon_days"], x["B0"]))
        return out

    headline = []
    for fn in ["F1", "F2"]:
        for subject in ["S1", "S2", "S3", "COMBINED"]:
            headline.extend(pick_metrics(fn, subject, "primary"))

    payload = dict(
        study=STUDY,
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        seed=SEED,
        smoke=SMOKE,
        N_paths=N_PATHS,
        B_boot=B_BOOT,
        horizon_days=dict(short=SNAP_DAYS, long=HORIZON_DAYS),
        block_len=BLOCK_LEN,
        fee_formula=dict(taker="ceil(0.07*p*(1-p)*100)/100",
                         maker_stress="ceil(0.0175*p*(1-p)*100)/100"),
        excluded_dates=["11-28", "11-29"],
        folds=[dict(name="F1", train="2023-24", test="2024-25"),
               dict(name="F2", train="2023-24+2024-25", test="2025-26")],
        streams=dict(
            S1=dict(description="FBQ-311/313 NFL <1h conformal-abstain weekly stream",
                    gap_grid=S1_GAPS, primary_gap=S1_PRIMARY_GAP, audit=a1),
            S2=dict(description="FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL daily stream",
                    markup_grid=S2_MARKUPS, primary_markup=S2_PRIMARY_MARKUP, audit=a2),
            S3=dict(description="FBQ-308 shooting-coupled same-player NO clusters (verified EDGE cells)",
                    H_grid=S3_HS, primary_H=S3_PRIMARY_H, disabled_if_H_lt_0_65_option=True,
                    audit=a3),
        ),
        combined_scenarios=combined_scenarios,
        config_grid=dict(B0=B0_GRID, cap=CAP_GRID, B_switch=SWITCH_GRID,
                         kelly=KELLY_GRID, governor=GOV_GRID, n_configs=cfg["C"]),
        stream_roi_tests=roi_tests,
        headline_simulation=headline,
        simulation=dict(
            primary_full_grid={
                f"{fn}|{subject}": sim_results[(fn, subject, "primary")]
                for fn in ["F1", "F2"] for subject in ["S1", "S2", "S3", "COMBINED"]
            },
            stress_baseline_policy={
                f"{fn}|{subject}|{label}": sim_results[(fn, subject, label)]
                for fn in ["F1", "F2"] for (subject, label, spec) in extra_runs
            },
        ),
        dominance=dict(
            n_tests=len(dom_tests_all),
            n_sig_positive=len(dom_sig),
            min_q_bh=float(np.min([r["q_bh"] for r in dom_tests_all])) if dom_tests_all else None,
            top_tests=sorted(dom_tests_all, key=lambda r: -r["diff"])[:20],
            note="Paired path-level differences COMBINED minus each single stream on identical "
                 "date-block-bootstrap paths; full test family in multiplicity counts.",
        ),
        multiplicity=dict(
            n_tests=int(len(all_p)),
            n_stream_roi_tests=int(n_roi),
            n_dominance_tests=int(len(dom_tests_all)),
            bh_le_0_05=int(np.sum(all_q_bh <= 0.05)),
            holm_le_0_05=int(np.sum(all_q_holm <= 0.05)),
            min_bh_q=float(np.nanmin(all_q_bh)) if len(all_p) else None,
            min_holm_p=float(np.nanmin(all_q_holm)) if len(all_p) else None,
            min_raw_p=float(np.nanmin(all_p)) if len(all_p) else None,
        ),
        gates=dict(
            edge_gate=bool(edge_gate),
            deployable_fix_gate=bool(deploy_gate),
            verdict=verdict,
            edge_cells=edge_cells,
            deployable_fix_cells_count=len(deploy_cells),
            deployable_fix_examples=deploy_cells[:8],
            definitions=dict(
                EDGE="Primary-stress stream has post-fee ROI>0 in both F1/F2 with date- and "
                     "gid-clustered 95% CI>0 and full-family BH q<=0.05.",
                DEPLOYABLE_FIX="Exists policy cell where COMBINED multi-stream beats each single "
                               "stream on paired 3-year mean log-wealth in both folds with paired "
                               "95% CI>0 and full-family BH q<=0.05."),
        ),
        f3_dec2026=f3,
        limitations=[
            "Date-block bootstrap resamples each fold's active test-season dates in circular blocks "
            "of 5; 600-day paths are horizon stress paths repeating the same season distribution, "
            "not new seasons.",
            "Combined portfolio allocates equal 1/3 sizing share per active stream per day and uses "
            "top-1 highest-edge opportunity per stream per day (max 3 tickets/day).",
            "$1 minimum stake enforced by minimum contracts ceil(1/cost) when desired stake>0 "
            "(fractional Kelly overbet friction at small bankrolls).",
            "Historical asks are proxy/consensus plus recorded markup; real executable order-book "
            "quotes are not available historically. Stress grids cover ask-gap/markup/RFQ haircut risk.",
            "F3 Dec-2026 zero-refit is descriptive only where data exists (S2/S3 parent artifacts); "
            "S1 Dec-2026 NFL <1h unavailable in read-only data.",
        ],
    )
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=1))
    log(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

    # Markdown report
    L = []
    A = L.append
    A(f"# FBQ-336 — Multi-Stream 1-Year & 3-Year Integer-Contract Escape Engine ($10 -> $100 -> $1M)")
    A("")
    A(f"**Verdict: {verdict}** — EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}. "
      f"Generated {payload['generated_utc']}. Smoke={SMOKE}, N_paths={N_PATHS}, B_boot={B_BOOT}.")
    A("")
    A("## 1. Design")
    A("- Exact $1 minimum/integer-contract, cent-rounded Kalshi taker fee "
      "`ceil(0.07*p*(1-p)*100)/100`, per-ticket liquidity cap, dynamic bankroll ledger.")
    A("- Streams (strict chronological OOS; F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; "
      "Nov 28-29 excluded; zero gid overlap asserted):")
    A("  - **S1** FBQ-311/313 NFL <1h conformal-abstain stream; empirical gap grid "
      "`0c / +3.95c` (primary +3.95c).")
    A("  - **S2** FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL daily stream; "
      "real-ask markup grid `+0c / +2c / +3c` (primary +2c).")
    A("  - **S3** FBQ-308 verified-EDGE shooting-NO same-player clusters; RFQ haircut grid "
      "`H in {0.618, 0.70, 0.7705, 0.85}` (primary 0.7705; optional disable when H<0.65).")
    A("- Combined multi-stream portfolio: equal 1/3 sizing share per active stream, top-1 edge "
      "opportunity per stream/day; compared against each single stream on identical paired paths.")
    A("- Policy grid: `B0 in {10,20,30,50,100,500}` x caps `{250,1000,5000}` x "
      "`B_switch in {25,50,100,250}` x Kelly `{0.15,0.25,0.35,0.50}` x drawdown governor "
      "`{off,on}` (half size at >=25% drawdown, pause at >=50%).")
    A("- Phase 1 (B < B_switch): flat $1 top tickets; Phase 2: fractional Kelly with $1 minimum "
      "contract floor and cap; N=2000 paired date-block-bootstrap paths (block=5) over 200 active "
      "days (1-year snapshot) and 600 active days (3-year horizon).")
    A("")
    A("## 2. Stream reconstruction & OOS audit")
    A("| Stream | Fold | n | ROI (primary stress, base rows) | Notes |")
    A("|---|---|---:|---:|---|")
    for stream, au in [("S1", a1), ("S3", a3)]:
        for fn in ["F1", "F2"]:
            a = au[fn]
            roi = a.get("roi_base", a.get("roi_base"))
            if stream == "S1":
                n = a.get("n_traded"); note = f"n_opp_1h={a.get('n_opp_1h')}, hit={a.get('hit_rate')}"
            else:
                n = a.get("n_tickets"); note = (f"dates={a.get('n_dates')}, gids={a.get('n_gids')}, "
                                               f"gate_cells={len(a.get('gate_cells', []))}")
            A(f"| {stream} | {fn} | {n} | {('NA' if roi is None else f'{100*roi:+.2f}%')} | {note} |")
    for fn in ["F1", "F2"]:
        a = a2[fn]
        A(f"| S2 | {fn} | {a.get('n_selected')} | {('NA' if a.get('roi_base') is None else f'{100*a['roi_base']:+.2f}%')} | "
          f"selected base-eligible (p_model>ask+fee); temp_sel={a.get('n_temp_sel')}, beta_sel={a.get('n_beta_sel')} |")
    A("")
    A("### Stream ROI tests (date- and gid-clustered B=1000 bootstrap CIs; full-family BH/Holm)")
    A("| Stream | Stress | Fold | n | ROI | date CI95 | date q_BH | gid CI95 | gid q_BH |")
    A("|---|---|---|---:|---:|---|---:|---|---:|")
    bykey = {}
    for r in roi_tests:
        bykey.setdefault((r["stream"], r["stress"], r["fold"]), {})[r["cluster"]] = r
    for (stream, stress, fn), d in sorted(bykey.items()):
        rd, rg = d.get("date"), d.get("gid")
        if rd is None:
            continue
        A(f"| {stream} | {stress} | {fn} | {rd['n']} | {('NA' if rd['roi'] is None else f'{100*rd['roi']:+.2f}%')} | "
          f"{'NA' if rd['ci95'][0] is None else f'[{100*rd['ci95'][0]:+.2f}%, {100*rd['ci95'][1]:+.2f}%]'} | "
          f"{rd['q_bh']:.4g} | "
          f"{'NA' if rg['ci95'][0] is None else f'[{100*rg['ci95'][0]:+.2f}%, {100*rg['ci95'][1]:+.2f}%]'} | "
          f"{rg['q_bh']:.4g} |")
    A("")
    A("## 3. Headline simulation (cap=$1000, B_switch=$100, kelly=0.25x, governor=off)")
    A("Rows: B0 x fold x streamset x horizon. P(ruin) = any wealth <$1; P($100)/P($10k)/P($1M); "
      "median terminal; mean log-wealth (ln, floor 0.01); median days to target.")
    A("| Fold | Stream | B0 | Hz | P(ruin) | P($100) | P($10k) | P($1M) | Median W | Mean lnW | Days $100 | Days $1M |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in headline:
        A(f"| {r['fold']} | {r['streamset']} | ${r['B0']:.0f} | {r['horizon_days']}d | "
          f"{r['p_ruin']:.4f} | {r['p_100']:.4f} | {r['p_10k']:.4f} | {r['p_1m']:.4f} | "
          f"${r['median_terminal']:,.2f} | {r['mean_log_wealth']:.3f} | "
          f"{'NA' if r['median_days_to_100'] is None else f'{r['median_days_to_100']:.0f}'} | "
          f"{'NA' if r['median_days_to_1m'] is None else f'{r['median_days_to_1m']:.0f}'} |")
    A("")
    A("## 4. Stress sensitivity at baseline policy (switch=$100, kelly=0.25x, gov=off)")
    A("Baseline policy extra stresses are in JSON `simulation.stress_baseline_policy`; key "
      "3-year B0=$50, cap=$1000 cells:")
    A("| Fold | Stream | Stress | P(ruin) | P($100) | P($10k) | P($1M) | Median W | Mean lnW |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        for (subject, label, spec) in extra_runs:
            rows = sim_results[(fn, subject, label)]
            for r in rows:
                if r["horizon_days"] == 600 and r["B0"] == 50.0 and r["cap"] == 1000.0:
                    A(f"| {fn} | {subject} | {label} | {r['p_ruin']:.4f} | {r['p_100']:.4f} | "
                      f"{r['p_10k']:.4f} | {r['p_1m']:.4f} | ${r['median_terminal']:,.2f} | "
                      f"{r['mean_log_wealth']:.3f} |")
                    break
    A("")
    A("## 5. Multiplicity, gates and verdict")
    m = payload["multiplicity"]
    A(f"- Full family: **{m['n_tests']}** tests ({m['n_stream_roi_tests']} stream-ROI + "
      f"{m['n_dominance_tests']} paired dominance); BH q<=0.05: **{m['bh_le_0_05']}**; "
      f"Holm<=0.05: **{m['holm_le_0_05']}**; min BH q={m['min_bh_q']:.4g}, min raw p={m['min_raw_p']:.4g}.")
    A(f"- **EDGE gate:** **{edge_gate}** ({len(edge_cells)} stream cells passing both folds, both "
      f"clusters, CI>0 and BH q<=0.05).")
    A(f"- **DEPLOYABLE_FIX gate:** **{deploy_gate}** ({len(deploy_cells)} policy cells where "
      f"COMBINED dominates all three singles on paired 3-year mean log-wealth in both folds with "
      f"CI>0 and BH q<=0.05).")
    A(f"- **Verdict: {verdict}**.")
    A("")
    A("## 6. F3 Dec-2026 zero-refit sanity check")
    A(f"- S1: {f3['S1']['note']}")
    A(f"- S2: {f3['S2']['note']}")
    if f3["S2"].get("parent_f3_m2_roi_rows"):
        for x in f3["S2"]["parent_f3_m2_roi_rows"]:
            A(f"  - {x['group']} {x['calibration']}: ROI={x['roi']}, n={x['selected_n']}, "
              f"CI={x['ci95']}, q_BH={x['q_bh']}")
    A(f"- S3: {f3['S3']['note']}")
    A("")
    A("## 7. Limitations")
    for x in payload["limitations"]:
        A(f"- {x}")
    A("- Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live "
      "processes touched; no raw prediction dumps retained.")
    A("- Artifacts: `fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py/.json/.md`.")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # Append 5-line verified summary to MASTER_FINDINGS (once)
    marker = "## FBQ-336 verified summary"
    try:
        existing = MASTER.read_text()
    except Exception:
        existing = ""
    if marker not in existing:
        lines = [
            "",
            f"{marker} ({time.strftime('%Y-%m-%d')})",
            f"1. **Verdict:** **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deploy_gate}); "
            f"strict OOS F1/F2 streams S1 NFL<1h (+3.95c gap), S2 M2 monotonic-LGBM "
            f"Temperature/Beta NBA/NHL (+2c markup), S3 FBQ-308 shooting-NO (H=0.7705); "
            f"Nov 28-29 excluded, zero gid overlap.",
            f"2. **Stream ROI (primary stress, date/gid clustered B=1000):** "
            + "; ".join(
                f"{s} {fn} ROI={100*bykey[(s, st, fn)]['date']['roi']:+.2f}% "
                f"CI_d=[{100*bykey[(s, st, fn)]['date']['ci95'][0]:+.2f}%,{100*bykey[(s, st, fn)]['date']['ci95'][1]:+.2f}%] "
                f"qBH={bykey[(s, st, fn)]['date']['q_bh']:.4g}"
                for (s, st, fn) in [
                    ("S1", S1_PRIMARY_GAP, "F1"), ("S1", S1_PRIMARY_GAP, "F2"),
                    ("S2", f"markup={S2_PRIMARY_MARKUP:.2f}", "F1"), ("S2", f"markup={S2_PRIMARY_MARKUP:.2f}", "F2"),
                    ("S3", f"H={S3_PRIMARY_H:.4f}", "F1"), ("S3", f"H={S3_PRIMARY_H:.4f}", "F2")]
                if (s, st, fn) in bykey and bykey[(s, st, fn)].get("date", {}).get("roi") is not None
            ) + ".",
            f"3. **Multi-stream ledger:** N={N_PATHS} paired date-block paths over 200/600 active "
            f"days; grid B0/{{caps,B_switch,Kelly,governor}}={cfg['C']} configs; full-family "
            f"BH+Holm over {m['n_tests']} tests, BH q<=0.05={m['bh_le_0_05']}, Holm<=0.05={m['holm_le_0_05']}; "
            f"headline cells in JSON/MD.",
            f"4. **Gates / F3:** EDGE={edge_gate} ({len(edge_cells)} stream cells), "
            f"DEPLOYABLE_FIX={deploy_gate} ({len(deploy_cells)} combined dominant policy cells); "
            f"F3 Dec-2026 descriptive only where available (S2/S3; S1 NFL <1h unavailable).",
            f"5. **Artifacts:** `fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py/.json/.md`; "
            f"read-only parquet inputs + read-only odds_hist URI; no raw prediction dumps retained, "
            f"no bets/APIs/secrets/live processes, no git push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-336 summary; skipped append")
    log("DONE")


if __name__ == "__main__":
    main()
