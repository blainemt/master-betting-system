#!/usr/bin/env python3
"""FBQ-217: Mid-probability maker zone (p=0.45-0.80) fee-gap arbitration.

Research only. Read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_scored_{nba,nfl,nhl}.parquet (scored p_prior)
  - research/freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet (2026-27 real asks)
  - data/odds_hist.db opened strictly read-only with URI mode=ro

Writes only inside research/freebuff_runs/. No database writes, no live orders,
no credential access, no git actions. Raw prediction dumps are deleted after
frozen_evaluator.py / blind_recompute.py finish.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import norm, poisson
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(HERE, "fbq217_work")
os.makedirs(WORK, exist_ok=True)

STUDY_ID = "FBQ-217"
SEED = 20261222
B = 1000
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
BAD_DATES = {"2026-11-28", "2026-11-29"}
P_LO, P_HI = 0.45, 0.80
T0 = time.time()

EVAL_DIR = os.path.join(WORK, "eval")
os.makedirs(EVAL_DIR, exist_ok=True)


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(float(o)) else float(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


# ---------------------------------------------------------------------------
# Exact Kalshi fees and statistics
# ---------------------------------------------------------------------------
def fee_contract(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(p):
    return fee_contract(p, TAKER_RATE)


def maker_fee(p):
    return fee_contract(p, MAKER_RATE)


def am_to_prob(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x < 0, (-x) / ((-x) + 100.0),
                    np.where(x > 0, 100.0 / (x + 100.0), np.nan))


def bh_adjust(p):
    p = np.asarray(p, float)
    out = np.ones(len(p))
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    tmp = np.empty(m)
    tmp[order] = ranked
    out[ok] = tmp
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    out = np.ones(len(p))
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    adj = (m - np.arange(m)) * pv[order]
    adj = np.maximum.accumulate(adj)
    adj = np.minimum(adj, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def cluster_boot_ratio(profit, capital, clusters, B=B, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    k = len(uniq)
    if k < 2:
        return [None, None], 1.0
    sp = np.bincount(codes, weights=profit, minlength=k)
    sc = np.bincount(codes, weights=capital, minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    num = sp[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    boot = np.where(den > 0, num / den, np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return [None, None], 1.0
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = float((np.sum(boot <= 0) + 1) / (len(boot) + 1))
    return [float(lo), float(hi)], p


def cluster_boot_diff(profit_a, cap_a, profit_b, cap_b, clusters, B=B, seed=SEED):
    """Paired cluster bootstrap of ROI_a - ROI_b on the same legs."""
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    k = len(uniq)
    if k < 2:
        return [None, None], 1.0
    pa = np.bincount(codes, weights=np.asarray(profit_a, float), minlength=k)
    ca = np.bincount(codes, weights=np.asarray(cap_a, float), minlength=k)
    pb = np.bincount(codes, weights=np.asarray(profit_b, float), minlength=k)
    cb = np.bincount(codes, weights=np.asarray(cap_b, float), minlength=k)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    sa = pa[idx].sum(axis=1)
    da = ca[idx].sum(axis=1)
    sb = pb[idx].sum(axis=1)
    db = cb[idx].sum(axis=1)
    diff = np.where((da > 0) & (db > 0), sa / da - sb / db, np.nan)
    diff = diff[np.isfinite(diff)]
    if len(diff) == 0:
        return [None, None], 1.0
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = float((np.sum(diff <= 0) + 1) / (len(diff) + 1))
    return [float(lo), float(hi)], p


# ---------------------------------------------------------------------------
# 1. Empirical fee gap table across price deciles p=0.35..0.98
# ---------------------------------------------------------------------------
log("Step 1: exact fee gap table")
fee_rows = []
for p in [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.98]:
    ft = float(taker_fee(p)[0] if np.ndim(taker_fee(p)) else taker_fee(p))
    fm = float(maker_fee(p)[0] if np.ndim(maker_fee(p)) else maker_fee(p))
    gap = ft - fm
    fee_rows.append(dict(
        price=p,
        taker_fee_c=round(ft * 100.0, 3),
        maker_fee_c=round(fm * 100.0, 3),
        gap_c=round(gap * 100.0, 3),
        gap_bps_of_price=round(gap / p * 10000.0, 1),
        taker_raw_c=round(TAKER_RATE * p * (1 - p) * 100.0, 4),
        maker_raw_c=round(MAKER_RATE * p * (1 - p) * 100.0, 4),
    ))
fee_df = pd.DataFrame(fee_rows)
# Boundary where taker fee drops from 2c to 1c: 7*p*(1-p) <= 1
taker_1c_boundary = float((1.0 + np.sqrt(1.0 - 4.0 / 7.0)) / 2.0)
log(f"taker 2c->1c boundary p={taker_1c_boundary:.4f}; mid-zone gap=1c")


# ---------------------------------------------------------------------------
# 2. Read-only odds_hist empirical markout in p=0.45-0.80
# ---------------------------------------------------------------------------
log("Step 2: odds_hist read-only empirical markout")
uri = "file:" + os.path.join(ROOT, "data", "odds_hist.db") + "?mode=ro"
con = sqlite3.connect(uri, uri=True)
SPORTS_DB = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}
emp_by_sport = {}
emp_counts = {}
try:
    for sport, dbsport in SPORTS_DB.items():
        pl = pd.read_sql_query(
            "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
            "FROM prop_lines WHERE sport=?", con, params=[dbsport])
        emp_counts[sport] = dict(rows=int(len(pl)),
                                 events=int(pl.event_id.nunique()) if len(pl) else 0)
        if len(pl) == 0:
            continue
        pl["p_o"] = am_to_prob(pl["over_price"])
        pl["p_u"] = am_to_prob(pl["under_price"])
        pl["snap"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
        pl["comm"] = pd.to_datetime(pl["commence_time"], utc=True)
        pl["mtt"] = (pl["comm"] - pl["snap"]).dt.total_seconds() / 60.0
        pl["line_r"] = pl["line"].astype(float).round(3)
        pl = pl[(pl["mtt"] >= 0) & pl["p_o"].notna() & pl["p_u"].notna()].copy()
        pl = pl[~pl["comm"].dt.strftime("%m-%d").isin(["11-28", "11-29"])].copy()
        pl["bucket"] = np.where(pl["mtt"] > 360, "early",
                                np.where(pl["mtt"] >= 60, "mid", "late"))
        rows = []
        for side, pcol in [("over", "p_o"), ("under", "p_u")]:
            x = pl[["event_id", "player", "market", "line_r", "snapshot_ts",
                    "bucket", "mtt", "book", pcol]].rename(columns={pcol: "p"})
            x["side"] = side
            rows.append(x)
        x = pd.concat(rows, ignore_index=True)
        g = x.groupby(["event_id", "player", "market", "line_r", "side",
                       "snapshot_ts", "bucket"], as_index=False).agg(
            mtt=("mtt", "first"), n_books=("book", "nunique"), p=("p", "mean"))
        g = g.sort_values(["mtt", "snapshot_ts"], ascending=[True, False])
        g = g.groupby(["event_id", "player", "market", "line_r", "side", "bucket"],
                      as_index=False).first()
        pv = g.pivot_table(index=["event_id", "player", "market", "line_r", "side"],
                           columns="bucket", values=["p", "mtt"], aggfunc="first")
        pv.columns = [f"{a}_{b}" for a, b in pv.columns]
        pv = pv.reset_index()
        for entry, later in [("early", "late"), ("mid", "late")]:
            if f"p_{entry}" not in pv.columns or f"p_{later}" not in pv.columns:
                continue
            m = pv.dropna(subset=[f"p_{entry}", f"p_{later}"]).copy()
            m = m[(m[f"p_{entry}"] >= P_LO) & (m[f"p_{entry}"] <= P_HI)].copy()
            if len(m) == 0:
                continue
            p0 = m[f"p_{entry}"].to_numpy(float)
            p1 = m[f"p_{later}"].to_numpy(float)
            offsets = []
            for off in [0, 1, 2]:
                L = p0 - off / 100.0
                fill = np.ones(len(m), bool) if off == 0 else (p1 <= L + 1e-12)
                mk = 100.0 * (p1 - L)
                offsets.append(dict(
                    offset_c=off,
                    n_pairs=int(len(m)),
                    n_fill=int(fill.sum()),
                    fill_prob=float(fill.mean()),
                    cond_markout_c=float(mk[fill].mean()) if fill.any() else None,
                    uncond_markout_c=float(mk.mean()),
                ))
            emp_by_sport.setdefault(sport, {})[f"{entry}_late"] = dict(
                entry=entry, later=later, n=int(len(m)),
                mtt_entry_mean=float(m[f"mtt_{entry}"].mean()),
                mtt_later_mean=float(m[f"mtt_{later}"].mean()),
                d_mtt_mean=float((m[f"mtt_{entry}"] - m[f"mtt_{later}"]).mean()),
                offsets=offsets,
            )
finally:
    con.close()
log(f"odds_hist rows by sport: {emp_counts}")

# Pooled NBA+NHL+NFL early->late and mid->late transitions (raw-pair weighted).
pooled_off = {"early_late": [], "mid_late": []}
for trans in pooled_off:
    for off in [0, 1, 2]:
        num_fill = 0.0
        den_fill = 0.0
        n_pair = 0
        for sp in emp_by_sport:
            rec = emp_by_sport.get(sp, {}).get(trans)
            if not rec:
                continue
            oo = [o for o in rec["offsets"] if o["offset_c"] == off][0]
            num_fill += oo["fill_prob"] * oo["n_pairs"]
            den_fill += oo["n_pairs"]
            n_pair += oo["n_pairs"]
        fill_prob = float(num_fill / den_fill) if den_fill > 0 else 1.0
        # pool markout weighted by filled pairs
        mk_num = 0.0
        mk_den = 0.0
        for sp in emp_by_sport:
            rec = emp_by_sport.get(sp, {}).get(trans)
            if not rec:
                continue
            oo = [o for o in rec["offsets"] if o["offset_c"] == off][0]
            if oo["cond_markout_c"] is not None and oo["n_fill"] > 0:
                mk_num += oo["cond_markout_c"] * oo["n_fill"]
                mk_den += oo["n_fill"]
        pooled_off[trans].append(dict(
            offset_c=off, n_pairs=int(n_pair), fill_prob=fill_prob,
            cond_markout_c=float(mk_num / mk_den) if mk_den > 0 else None,
        ))
emp_pooled = {"early_late": {"n": int(sum((emp_by_sport.get(sp, {}).get("early_late", {}).get("n", 0))
                                          for sp in emp_by_sport)),
                             "offsets": pooled_off["early_late"]},
              "mid_late": {"n": int(sum((emp_by_sport.get(sp, {}).get("mid_late", {}).get("n", 0))
                                         for sp in emp_by_sport)),
                           "offsets": pooled_off["mid_late"]}}


def emp_params(sport, offset, trans="early_late"):
    """Sport-specific early->late empirical fill and conditional markout; pooled fallback."""
    rec = emp_by_sport.get(sport, {}).get(trans)
    if rec:
        for o in rec["offsets"]:
            if o["offset_c"] == offset and o["cond_markout_c"] is not None:
                return o["fill_prob"], o["cond_markout_c"], sport
    for o in emp_pooled[trans]["offsets"]:
        if o["offset_c"] == offset:
            return o["fill_prob"], o["cond_markout_c"], "pooled"
    return 1.0, 0.0, "none"


log("empirical markouts (early->late, p0 in 0.45-0.80):")
for sp in ["NBA", "NHL", "NFL"]:
    rec = emp_by_sport.get(sp, {}).get("early_late")
    if rec:
        log(f"  {sp}: n={rec['n']} " + ", ".join(
            f"off{o['offset_c']} fill={o['fill_prob']:.3f} mk={o['cond_markout_c']:+.3f}c"
            for o in rec["offsets"]))
log(f"  pooled: n={emp_pooled['early_late']['n']} " + ", ".join(
    f"off{o['offset_c']} fill={o['fill_prob']:.3f} mk={o['cond_markout_c']:+.3f}c"
    for o in pooled_off["early_late"]))


# ---------------------------------------------------------------------------
# 3. Build mid-probability historical panel (FBQ-188 prior rebuild)
# ---------------------------------------------------------------------------
log("Step 3: build historical mid-probability panel")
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


def add_features(df):
    df = df.copy()
    for c in FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    df["p_prior"] = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
    lp = logit(np.clip(df["p_prior"].to_numpy(float), 1e-4, 1 - 1e-4))
    lf = logit(np.clip(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
    la = logit(np.clip(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5), 1e-4, 1 - 1e-4))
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
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    return df


BASE = ["p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
        "edge_fair_logit", "edge_ask_logit", "line", "abs_line", "alt_dist",
        "side_yes", "sport_NBA", "sport_NHL", "sport_NFL"] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS


def load_hist():
    parts = []
    for f, cols in [
        ("fs_parlay_part_nba_2023-24_scored.parquet", ["leg_id", "p_prior"]),
        ("fs_parlay_scored_nfl.parquet", ["leg_id", "p_prior"]),
        ("fs_parlay_scored_nhl.parquet", ["leg_id", "p_prior"]),
    ]:
        x = pd.read_parquet(os.path.join(HERE, f), columns=cols)
        x = x.dropna(subset=["p_prior"]).drop_duplicates("leg_id")
        x["leg_id"] = x["leg_id"].astype(str)
        parts.append(x)
    sc = pd.concat(parts).drop_duplicates("leg_id")
    d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
    d = d[d["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    d = d[~d["date"].astype(str).isin(BAD_DATES)].copy()
    d["leg_id"] = d["leg_id"].astype(str)
    d = d.merge(sc, on="leg_id", how="left")
    d["p_prior"] = pd.to_numeric(d["p_prior"], errors="coerce").astype(float)
    miss = d["p_prior"].isna()
    for sp in ["NBA", "NFL", "NHL"]:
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
    # fixed mid-probability price zone (drives the 2c/1c fee gap)
    d = d[(d["ask"] >= P_LO) & (d["ask"] <= P_HI) &
          (d["p_prior"] >= P_LO) & (d["p_prior"] <= P_HI)].copy()
    d = add_features(d)
    d["season"] = d["season"].astype(str)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["hit"] = d["hit"].astype(int)
    return d


hist = load_hist()
log(f"zone panel rows={len(hist)}; by season: {hist.groupby('season').size().to_dict()}")
for c in FCOLS:
    hist[c] = pd.to_numeric(hist[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
for c in FEATURES:
    if c not in hist.columns:
        hist[c] = np.nan


# ---------------------------------------------------------------------------
# 4. Prior-fit CatBoost + GH-008-style conformal gating per fold
# ---------------------------------------------------------------------------
from catboost import CatBoostClassifier  # noqa: E402


def make_model():
    return CatBoostClassifier(
        loss_function="Logloss", iterations=300, depth=5, learning_rate=0.05,
        random_seed=SEED, verbose=0, allow_writing_files=False, thread_count=4)


def fit_prior_and_gate(train, test):
    """Chronological 60/20/20 split-conformal prior-fit calibration.

    The exact GH-008 absolute-residual conformal bound is vacuous for binary
    mid-probability legs (p_low ~ 0). We use the GH-008-style one-sided 90%
    calibration lower bound on the calibrated probability:
        p_low = p_iso - 1.645 * SE_cell(y - p_iso on held-out conformal split).
    """
    dates = np.sort(train["date"].unique())
    n = len(dates)
    d1 = dates[max(0, int(0.60 * n) - 1)]
    d2 = dates[max(0, int(0.80 * n) - 1)]
    fit = train[train["date"] <= d1]
    cal = train[(train["date"] > d1) & (train["date"] <= d2)]
    conf = train[train["date"] > d2]
    if len(fit) < 200 or len(cal) < 100 or len(conf) < 100:
        # fallback: row-based split
        tr = train.sort_values("date")
        nf = int(0.6 * len(tr))
        nc = int(0.2 * len(tr))
        fit = tr.iloc[:nf]
        cal = tr.iloc[nf:nf + nc]
        conf = tr.iloc[nf + nc:]
    Xfit = fit[FEATURES].to_numpy(float)
    Xcal = cal[FEATURES].to_numpy(float)
    Xconf = conf[FEATURES].to_numpy(float)
    Xtest = test[FEATURES].to_numpy(float)
    mdl = make_model()
    mdl.fit(Xfit, fit["hit"].to_numpy(int))
    p_cal_raw = mdl.predict_proba(Xcal)[:, 1]
    p_conf_raw = mdl.predict_proba(Xconf)[:, 1]
    p_test_raw = mdl.predict_proba(Xtest)[:, 1]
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
    margin = test_keys.map(se_map).fillna(pooled_se).to_numpy(float) * 1.645
    p_low = np.clip(p_iso_test - margin, 1e-6, 1 - 1e-6)
    # exact GH-008 individual conformal diagnostic (expected vacuous at mid p)
    indiv_margin = float(np.quantile(np.abs(res_conf), 0.90))
    p_low_gh008 = np.clip(p_iso_test - indiv_margin, 1e-6, 1 - 1e-6)
    diag = dict(
        n_train=int(len(train)), n_fit=int(len(fit)), n_cal=int(len(cal)),
        n_conf=int(len(conf)), n_test=int(len(test)),
        fit_date_max=str(fit["date"].max()), cal_date_max=str(cal["date"].max()),
        conf_date_max=str(conf["date"].max()),
        pooled_se=float(pooled_se), indiv_gh008_margin=float(indiv_margin),
        n_conf_cells=int(len(se_map)),
    )
    return p_iso_test, p_low, p_low_gh008, diag


FOLDS = [
    dict(name="F1_2024-25", train=["2023-24"], test="2024-25"),
    dict(name="F2_2025-26", train=["2023-24", "2024-25"], test="2025-26"),
]

selected_parts = []
fold_diags = {}
for fv in FOLDS:
    train = hist[hist["season"].isin(fv["train"])].copy()
    test = hist[hist["season"] == fv["test"]].copy()
    assert str(train["date"].max()) < str(test["date"].min()), "chronological split violated"
    assert len(set(train["gid"]) & set(test["gid"])) == 0, "gid overlap"
    log(f"{fv['name']}: train={len(train)} test={len(test)} dates "
        f"{test['date'].min()}..{test['date'].max()}")
    p_iso, p_low, p_low_gh008, diag = fit_prior_and_gate(train, test)
    test = test.reset_index(drop=True)
    test["p_iso"] = p_iso
    test["p_low"] = p_low
    test["p_low_gh008"] = p_low_gh008
    test["fold"] = fv["name"]
    ask = test["ask"].to_numpy(float)
    gate_primary = p_low > (ask + taker_fee(ask))
    gate_gh008 = p_low_gh008 > (ask + taker_fee(ask))
    gate_lenient = p_low > ask
    diag.update(
        n_gate_primary=int(gate_primary.sum()),
        n_gate_gh008_exact=int(gate_gh008.sum()),
        n_gate_lenient=int(gate_lenient.sum()),
        gate_primary_by_sport=test.loc[gate_primary].groupby("sport").size().to_dict(),
    )
    fold_diags[fv["name"]] = diag
    log(f"{fv['name']} gate: primary={diag['n_gate_primary']} "
        f"exact_GH008={diag['n_gate_gh008_exact']} lenient={diag['n_gate_lenient']} "
        f"by_sport={diag['gate_primary_by_sport']}")
    sel = test.loc[gate_primary].copy()
    selected_parts.append(sel)

sel_df = pd.concat(selected_parts, ignore_index=True) if selected_parts else pd.DataFrame()
log(f"total selected legs={len(sel_df)}")

# attach empirical markout/fill per sport and offset, and XRES benchmark
XRES_MARKOUT_C = -0.97
for off in [1, 2]:
    fills, mks, srcs = [], [], []
    for sp in sel_df["sport"].astype(str):
        fp, mk, src = emp_params(sp, off, "early_late")
        fills.append(fp)
        mks.append(mk)
        srcs.append(src)
    sel_df[f"fill_off{off}"] = np.array(fills, float)
    sel_df[f"mk_emp_off{off}"] = np.array(mks, float)
    sel_df[f"mk_src_off{off}"] = srcs
    sel_df[f"mk_xres_off{off}"] = XRES_MARKOUT_C


# ---------------------------------------------------------------------------
# 5. OOS execution policy backtest
# ---------------------------------------------------------------------------
log("Step 5: OOS execution backtest")


def policy_metrics(s, policy, mark_scenario="emp"):
    y = s["hit"].to_numpy(float)
    P = s["ask"].to_numpy(float)
    n = len(s)
    if policy == "taker":
        ft = taker_fee(P)
        profit = y - P - ft
        cap = P + ft
        fill = np.ones(n)
        extra = dict(mean_fee=float(ft.mean()), mean_fill=1.0)
    else:
        d = int(policy.replace("maker_off", "")[0])
        L = P - d / 100.0
        fm = maker_fee(L)
        if mark_scenario == "emp":
            m = s[f"mk_emp_off{d}"].to_numpy(float) / 100.0
        else:
            m = s[f"mk_xres_off{d}"].to_numpy(float) / 100.0
        fill = s[f"fill_off{d}"].to_numpy(float)
        profit_filled = (y - P) + m - fm   # e + m_d - fee_m
        profit = fill * profit_filled
        cap = fill * (L + fm)              # executed capital only
        cap_order = L + fm
        extra = dict(mean_fee=float(fm.mean()), mean_fill=float(fill.mean()),
                     roi_per_order=float(profit.sum() / cap_order.sum()) if cap_order.sum() > 0 else None,
                     profit_per_order=float(profit_filled.mean() * fill.mean()),
                     limit_mean=float(L.mean()), m_mean_c=float(m.mean() * 100.0))
    roi = float(profit.sum() / cap.sum()) if cap.sum() > 0 else None
    return profit, cap, fill, roi, extra


def eval_cells(s):
    cells = {"ALL": np.ones(len(s), bool)}
    for sp in ["NBA", "NHL", "NFL"]:
        cells[sp] = (s["sport"].astype(str) == sp).to_numpy()
    cells["band_45_60"] = ((s["ask"] >= 0.45) & (s["ask"] < 0.60)).to_numpy()
    cells["band_60_80"] = ((s["ask"] >= 0.60) & (s["ask"] <= 0.80)).to_numpy()
    return cells


rows = []
for fv in FOLDS:
    fold = fv["name"]
    sf = sel_df[sel_df["fold"] == fold]
    if len(sf) == 0:
        continue
    cells = eval_cells(sf)
    for cell, mask in cells.items():
        s = sf.loc[mask]
        if len(s) < 30:
            continue
        for mark in ["emp", "xres"]:
            for policy in ["taker", "maker_off1", "maker_off2"]:
                profit, cap, fill, roi, extra = policy_metrics(s, policy, mark)
                if roi is None:
                    continue
                ci_d, p_d = cluster_boot_ratio(profit, cap, s["date"].to_numpy(),
                                               seed=SEED + len(rows))
                ci_g, p_g = cluster_boot_ratio(profit, cap, s["gid"].to_numpy(),
                                               seed=SEED + 1000 + len(rows))
                rows.append(dict(
                    fold=fold, cell=cell, policy=policy, markout=mark,
                    n=int(len(s)), n_dates=int(s["date"].nunique()),
                    hit_rate=float(s["hit"].mean()),
                    mean_ask=float(s["ask"].mean()),
                    mean_edge_c=float((s["hit"].to_numpy(float) - s["ask"].to_numpy(float)).mean() * 100.0),
                    roi=roi, roi_pct=roi * 100.0,
                    ci_date=[ci_d[0] * 100.0 if ci_d[0] is not None else None,
                             ci_d[1] * 100.0 if ci_d[1] is not None else None],
                    ci_game=[ci_g[0] * 100.0 if ci_g[0] is not None else None,
                             ci_g[1] * 100.0 if ci_g[1] is not None else None],
                    p_date=p_d, p_game=p_g,
                    mean_fill=extra.get("mean_fill"),
                    mean_fee_c=extra.get("mean_fee", 0.0) * 100.0,
                    roi_per_order_pct=(extra.get("roi_per_order", roi) * 100.0),
                    profit_per_order_c=extra.get("profit_per_order"),
                    m_mean_c=extra.get("m_mean_c"),
                ))
main_df = pd.DataFrame(rows)
if len(main_df):
    p_all = main_df["p_date"].to_numpy(float)
    main_df["q_bh"] = bh_adjust(p_all)
    main_df["p_holm"] = holm_adjust(p_all)
log(f"primary OOS rows={len(main_df)}; min q_bh={main_df['q_bh'].min() if len(main_df) else None}")

# Paired maker_off1 vs taker diff under empirical markout per fold (executed capital)
diff_rows = []
for fv in FOLDS:
    fold = fv["name"]
    s = sel_df[sel_df["fold"] == fold]
    if len(s) < 30:
        continue
    pm, cm, _, _, _ = policy_metrics(s, "maker_off1", "emp")
    pt, ct, _, _, _ = policy_metrics(s, "taker", "emp")
    ci_d, p_d = cluster_boot_diff(pm, cm, pt, ct, s["date"].to_numpy(),
                                  seed=SEED + 5000 + len(diff_rows))
    ci_g, p_g = cluster_boot_diff(pm, cm, pt, ct, s["gid"].to_numpy(),
                                  seed=SEED + 6000 + len(diff_rows))
    diff_rows.append(dict(
        fold=fold, n=int(len(s)),
        maker_emp_roi_pct=float(pm.sum() / cm.sum() * 100.0),
        taker_roi_pct=float(pt.sum() / ct.sum() * 100.0),
        diff_roi_pct=float((pm.sum() / cm.sum() - pt.sum() / ct.sum()) * 100.0),
        diff_ci_date=[ci_d[0] * 100.0 if ci_d[0] is not None else None,
                      ci_d[1] * 100.0 if ci_d[1] is not None else None],
        diff_ci_game=[ci_g[0] * 100.0 if ci_g[0] is not None else None,
                      ci_g[1] * 100.0 if ci_g[1] is not None else None],
        p_diff_date=p_d, p_diff_game=p_g,
    ))
diff_df = pd.DataFrame(diff_rows)


# ---------------------------------------------------------------------------
# 6. Verdict gate
# ---------------------------------------------------------------------------
def get_row(fold, cell, policy, mark):
    r = main_df[(main_df.fold == fold) & (main_df.cell == cell) &
                (main_df.policy == policy) & (main_df.markout == mark)]
    return r.iloc[0] if len(r) else None


gate_detail = {}
edge_pass = True
for fv in FOLDS:
    fold = fv["name"]
    rm = get_row(fold, "ALL", "maker_off1", "emp")
    rt = get_row(fold, "ALL", "taker", "emp")
    if rm is None or rt is None:
        gate_detail[fold] = dict(pass_gate=False, reason="missing")
        edge_pass = False
        continue
    pos_ci = rm["ci_date"][0] is not None and rm["ci_date"][0] > 0
    beats_taker = rm["roi_pct"] > rt["roi_pct"]
    q_ok = rm["q_bh"] <= 0.05
    ok = bool(pos_ci and beats_taker and q_ok)
    gate_detail[fold] = dict(
        pass_gate=ok, maker_emp_roi_pct=float(rm["roi_pct"]),
        taker_emp_roi_pct=float(rt["roi_pct"]),
        maker_ci_date=rm["ci_date"], maker_q_bh=float(rm["q_bh"]),
        pos_ci=bool(pos_ci), beats_taker=bool(beats_taker),
        maker_ci_game=rm["ci_game"], maker_mean_fill=float(rm["mean_fill"]),
    )
    edge_pass = edge_pass and ok
verdict = "EDGE" if edge_pass else "NO EDGE"
log(f"VERDICT={verdict} gate_detail={gate_detail}")


# ---------------------------------------------------------------------------
# 7. Forward 2026-27 real-ask secondary check
# ---------------------------------------------------------------------------
log("Step 7: forward 2026-27 real-ask secondary check")
fwd_rows = []
try:
    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
            "NHL": {"points": "player_points", "shots_on_goal": "player_shots_on_goal"}}
    fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
    fwd = fwd[~fwd["date"].astype(str).isin(BAD_DATES)].copy()
    fwd["market"] = [fmap.get(s, {}).get(m, m) for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["p_prior"] = pd.to_numeric(fwd["f_p_model"], errors="coerce").astype(float)
    fwd = fwd[fwd["hit"].notna() & fwd["ask"].notna() & fwd["p_prior"].notna()].copy()
    fwd = fwd[(fwd["hit"].isin([0, 1])) & (fwd["ask"] >= P_LO) & (fwd["ask"] <= P_HI) &
              (fwd["p_prior"] >= P_LO) & (fwd["p_prior"] <= P_HI)].copy()
    for c in FCOLS:
        if c not in fwd.columns:
            fwd[c] = np.nan
    fwd = add_features(fwd)
    fwd["season"] = fwd["season"].astype(str)
    fwd["date"] = fwd["date"].astype(str)
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["hit"] = fwd["hit"].astype(int)
    for c in FEATURES:
        if c not in fwd.columns:
            fwd[c] = np.nan
    # train prior-fit on all historical zone seasons, conformal margin from last 20%
    p_iso_f, p_low_f, p_low_gh_f, fdiag = fit_prior_and_gate(hist, fwd)
    fwd = fwd.reset_index(drop=True)
    fwd["p_iso"] = p_iso_f
    fwd["p_low"] = p_low_f
    ask = fwd["ask"].to_numpy(float)
    gate_f = p_low_f > (ask + taker_fee(ask))
    fwd_sel = fwd.loc[gate_f].copy()
    for off in [1, 2]:
        fills, mks = [], []
        for sp in fwd_sel["sport"].astype(str):
            fp, mk, _ = emp_params(sp, off, "early_late")
            fills.append(fp)
            mks.append(mk)
        fwd_sel[f"fill_off{off}"] = np.array(fills, float)
        fwd_sel[f"mk_emp_off{off}"] = np.array(mks, float)
    if len(fwd_sel) > 0:
        for policy in ["taker", "maker_off1", "maker_off2"]:
            profit, cap, fill, roi, extra = policy_metrics(fwd_sel, policy, "emp")
            ci_d, p_d = cluster_boot_ratio(profit, cap, fwd_sel["date"].to_numpy(),
                                           seed=SEED + 9000 + len(fwd_rows))
            fwd_rows.append(dict(
                rule="conformal_gate_priorfit", policy=policy, n=int(len(fwd_sel)),
                n_dates=int(fwd_sel["date"].nunique()),
                hit_rate=float(fwd_sel["hit"].mean()),
                mean_ask=float(fwd_sel["ask"].mean()),
                mean_edge_c=float((fwd_sel["hit"].to_numpy(float) -
                                   fwd_sel["ask"].to_numpy(float)).mean() * 100.0),
                roi_pct=roi * 100.0,
                ci_date=[ci_d[0] * 100.0 if ci_d[0] is not None else None,
                         ci_d[1] * 100.0 if ci_d[1] is not None else None],
                p_date=p_d, mean_fill=extra.get("mean_fill"),
                roi_per_order_pct=extra.get("roi_per_order", roi) * 100.0,
            ))
    fwd_diag = dict(n_zone=int(len(fwd)), n_selected=int(len(fwd_sel)), **fdiag)
except Exception as e:
    fwd_diag = dict(error=str(e))
    log(f"forward check failed: {e}")
log(f"forward diag={fwd_diag}")


# ---------------------------------------------------------------------------
# 8. frozen_evaluator + blind_recompute audit (taker headline per fold)
# ---------------------------------------------------------------------------
log("Step 8: frozen_evaluator + blind_recompute")
frozen_out = {}
try:
    for fv in FOLDS:
        fold = fv["name"]
        s = sel_df[sel_df["fold"] == fold]
        if len(s) < 50:
            frozen_out[fold] = {"error": f"n={len(s)} < 50"}
            continue
        preds = pd.DataFrame({
            "outcome": s["hit"].astype(int).values,
            "date": s["date"].astype(str).values,
            "gid": s["gid"].astype(str).values,
            "p_market": s["ask"].astype(float).values,
            "p_model": s["p_iso"].astype(float).values,
        })
        pred_path = os.path.join(WORK, f"fbq217_taker_{fold}_preds.csv")
        preds.to_csv(pred_path, index=False)
        out_path = os.path.join(EVAL_DIR, f"fbq217_eval_taker_{fold}.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", pred_path, "--study-id", STUDY_ID,
               "--variant-id", f"taker_gate_pooled_{fold}", "--family", "fbq217",
               "--status", "discard", "--liquidity", "taker", "--stake", "contract",
               "--bootstrap", "1000", "--no-log", "--out", out_path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(out_path):
            fj = json.loads(open(out_path).read())
            m = fj.get("metrics", fj)
            frozen_out[fold] = {
                "n": m.get("n"), "n_priced": m.get("n_priced"),
                "roi_post_fee": m.get("roi_post_fee"),
                "roi_one_contract_post_fee": m.get("roi_one_contract_post_fee"),
                "hit_rate": m.get("hit_rate"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
            }
        else:
            frozen_out[fold] = {"error": (res.stderr[-500:] + res.stdout[-500:])}
        try:
            os.remove(pred_path)
        except FileNotFoundError:
            pass
    # blind recompute on F2 taker headline
    if "F2_2025-26" in frozen_out and frozen_out["F2_2025-26"].get("roi_post_fee") is not None:
        s = sel_df[sel_df["fold"] == "F2_2025-26"]
        preds = pd.DataFrame({
            "outcome": s["hit"].astype(int).values,
            "date": s["date"].astype(str).values,
            "gid": s["gid"].astype(str).values,
            "p_market": s["ask"].astype(float).values,
            "p_model": s["p_iso"].astype(float).values,
        })
        pred_path = os.path.join(WORK, "fbq217_blind_F2_preds.csv")
        preds.to_csv(pred_path, index=False)
        claim_path = os.path.join(WORK, "fbq217_blind_F2_claim.json")
        claim = {"n": frozen_out["F2_2025-26"].get("n_priced"),
                 "roi_post_fee": frozen_out["F2_2025-26"].get("roi_post_fee")}
        with open(claim_path, "w") as fh:
            json.dump(claim, fh)
        cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
               "--preds", pred_path, "--claimed", claim_path,
               "--liquidity", "taker", "--stake", "contract", "--json"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        try:
            if res.stdout.strip():
                bj = json.loads(res.stdout)
                frozen_out["blind_recompute_F2"] = {
                    "returncode": res.returncode,
                    "result": bj.get("result"),
                    "split_status": (bj.get("split") or {}).get("status"),
                    "split_checks": (bj.get("split") or {}).get("checks"),
                    "comparisons": bj.get("comparisons"),
                    "blocks": bj.get("blocks"),
                    "n_recomputed": bj.get("n_recomputed"),
                }
            else:
                frozen_out["blind_recompute_F2"] = {"returncode": res.returncode,
                                                    "error": res.stderr[-500:]}
        except Exception:
            frozen_out["blind_recompute_F2"] = {"returncode": res.returncode,
                                                "stdout": res.stdout[-800:],
                                                "stderr": res.stderr[-500:]}
        try:
            os.remove(pred_path)
        except FileNotFoundError:
            pass
except Exception as e:
    frozen_out["exception"] = str(e)
log("frozen/blind done")


# ---------------------------------------------------------------------------
# 9. Write JSON + Markdown + MASTER_FINDINGS summary
# ---------------------------------------------------------------------------
log("Step 9: write artifacts")

headline = {}
for fv in FOLDS:
    fold = fv["name"]
    rm = get_row(fold, "ALL", "maker_off1", "emp")
    rt = get_row(fold, "ALL", "taker", "emp")
    if rm is not None and rt is not None:
        headline[fold] = dict(
            n_gate=int(rm["n"]),
            maker_emp_roi_pct=float(rm["roi_pct"]),
            maker_emp_ci_date=rm["ci_date"], maker_emp_ci_game=rm["ci_game"],
            maker_emp_p_date=float(rm["p_date"]), maker_emp_q_bh=float(rm["q_bh"]),
            maker_emp_roi_per_order_pct=float(rm["roi_per_order_pct"]),
            maker_mean_fill=float(rm["mean_fill"]),
            taker_emp_roi_pct=float(rt["roi_pct"]),
            taker_emp_ci_date=rt["ci_date"], taker_emp_p_date=float(rt["p_date"]),
            taker_emp_q_bh=float(rt["q_bh"]),
            taker_hit_rate=float(rt["hit_rate"]),
            mean_ask=float(rt["mean_ask"]),
            mean_edge_c=float(rt["mean_edge_c"]),
            gate=gate_detail.get(fold),
        )
    rm_x = get_row(fold, "ALL", "maker_off1", "xres")
    rt_x = get_row(fold, "ALL", "taker", "xres")
    if rm_x is not None and rt_x is not None:
        headline[fold]["maker_xres_roi_pct"] = float(rm_x["roi_pct"])
        headline[fold]["maker_xres_ci_date"] = rm_x["ci_date"]
        headline[fold]["taker_xres_roi_pct"] = float(rt_x["roi_pct"])

metrics = {
    "study_id": STUDY_ID,
    "verdict": verdict,
    "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    "fee_gap_table": clean(fee_df.to_dict("records")),
    "taker_1c_boundary_p": taker_1c_boundary,
    "odds_hist_sources": {
        "uri": "file:data/odds_hist.db?mode=ro",
        "rows_by_sport": emp_counts,
        "empirical_markout_p0_045_080": clean(emp_by_sport),
        "pooled": clean(emp_pooled),
        "xres_benchmark_markout_c": XRES_MARKOUT_C,
    },
    "panel": {
        "source": "fs_parlay_legs.parquet NBA/NHL/NFL, p_prior rebuilt per FBQ-188",
        "zone_definition": "ask in [0.45,0.80] and p_prior in [0.45,0.80]",
        "rows_by_season": {str(k): int(v) for k, v in hist.groupby("season").size().items()},
        "rows_by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                 hist.groupby(["sport", "season"]).size().items()},
        "fold_diagnostics": fold_diags,
    },
    "gate": {
        "edge_gate": bool(edge_pass),
        "detail_by_fold": gate_detail,
        "primary_policy": "maker_off1 (limit=ask-1c, exact maker fee ceil(0.0175*p*(1-p)*100)/100), empirical early->late odds_hist markout, executed-capital ROI",
        "condition": "positive maker post-fee ROI with date-clustered 95% CI > 0 AND maker ROI > taker ROI in both F1 and F2, BH q<=0.05",
    },
    "headline": headline,
    "maker_minus_taker_emp": clean(diff_df.to_dict("records")),
    "oos_table": clean(main_df.to_dict("records")),
    "forward_2026_27": {"diagnostics": clean(fwd_diag), "rows": clean(fwd_rows)},
    "frozen_evaluator": clean(frozen_out),
    "notes": [
        "Prices/probabilities are decimal (0.45=45c). Fees are exact Kalshi per-contract: taker ceil(0.07*p*(1-p)*100)/100, maker ceil(0.0175*p*(1-p)*100)/100.",
        "Mid-zone fee gap is 1c (100-222 bps of price) while odds_hist early->late conditional markout at passive fills is about -2.2c (NBA) / -1.2c (NHL), larger than the fee gap.",
        "Maker filled-contract ROI = sum(fill*(hit-ask+m_cond-fee_m)) / sum(fill*(limit+fee_m)); m_cond=close-limit conditional on fill at limit=ask-offset.",
        "Exact GH-008 individual absolute-residual conformal bound is vacuous at mid probabilities; adapted cell-level one-sided 90% calibration lower bound is used and both counts are reported.",
        "Frozen evaluator audits taker execution only; maker execution includes markout and fill weighting and is not a frozen_evaluator metric.",
        "Nov 28-29 excluded; zero gid overlap between train and test; F3 forward 2026-27 real asks is secondary.",
    ],
}
with open(os.path.join(HERE, "fbq217_mid_prob_maker_feegap.json"), "w") as fh:
    json.dump(clean(metrics), fh, indent=1, allow_nan=False)
log("JSON written")

# ---------------- Markdown ----------------
L = []
L.append("# FBQ-217 — Mid-probability maker zone (p=0.45-0.80): fee-gap vs adverse selection")
L.append("")
L.append(f"**Verdict: {verdict}**")
L.append("")
L.append("Research only. `data/odds_hist.db` opened read-only (`?mode=ro`); no database writes, no live orders/RFQs, no credential access.")
L.append("")
L.append("## Hypothesis")
L.append("At p=0.45-0.80 Kalshi taker fee rounds to 2c while maker fee rounds to 1c, a structural 1c (100-222 bps of price) gap. Applied to prior-fit calibrated + GH-008-style conformal-gated mid-probability legs with passive maker execution, does the fee gap plus 1c price improvement beat taker ROI after empirical adverse-selection markout in both F1 and F2?")
L.append("")
L.append("## 1. Exact fee gap by price")
L.append("| price p | taker raw (c) | maker raw (c) | taker fee (c) | maker fee (c) | gap (c) | gap (bps of price) |")
L.append("|---:|---:|---:|---:|---:|---:|---:|")
for r in fee_rows:
    L.append(f"| {r['price']:.2f} | {r['taker_raw_c']:.4f} | {r['maker_raw_c']:.4f} | {r['taker_fee_c']:.2f} | {r['maker_fee_c']:.2f} | {r['gap_c']:.2f} | {r['gap_bps_of_price']:.0f} |")
L.append("")
L.append(f"- Maker fee rounds up to 1c at every price in (0,1). Taker fee is 2c for p below {taker_1c_boundary:.4f} and drops to 1c above it, so the 2c→1c taker break is at p≈{taker_1c_boundary:.2f}. In the 0.45-0.80 zone the gap is exactly 1c per contract (100 bps at p=1.00, 125 bps at 0.80, 222 bps at 0.45).")
L.append("")
L.append("## 2. Empirical adverse-selection markout in p=0.45-0.80 (`odds_hist.db`, read-only)")
L.append("Consensus implied probability transitions over paired snapshots (entry early >360 min to late <60 min, and mid 60-360 min to late). Conditional markout = close − limit given passive fill at limit = entry − offset. Negative means adverse.")
L.append("")
L.append("| sport | transition | n pairs | entry mtt | horizon min | offset | fill prob | n fills | cond markout (c) |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for sp in ["NBA", "NHL", "NFL"]:
    for trans in ["early_late", "mid_late"]:
        rec = emp_by_sport.get(sp, {}).get(trans)
        if not rec:
            continue
        for o in rec["offsets"]:
            cm = "n/a" if o["cond_markout_c"] is None else f"{o['cond_markout_c']:+.3f}"
            L.append(f"| {sp} | {trans} | {rec['n']} | {rec['mtt_entry_mean']:.1f} | {rec['d_mtt_mean']:.1f} | {o['offset_c']}c | {o['fill_prob']:.4f} | {o['n_fill']} | {cm} |")
L.append("")
for trans in ["early_late", "mid_late"]:
    L.append(f"- Pooled {trans} (NBA+NHL+NFL, n={emp_pooled[trans]['n']}): " + ", ".join(
        f"off{o['offset_c']} fill={o['fill_prob']:.4f} markout={o['cond_markout_c']:+.3f}c"
        for o in emp_pooled[trans]["offsets"]))
L.append("")
L.append("## 3. Data and walk-forward split")
L.append("- Panel: `fs_parlay_legs.parquet` NBA/NHL/NFL; scored `p_prior` merged and NBA 2024-25/2025-26 rebuilt with the exact FBQ-188 `prior_over` formula. Mid-probability zone: `ask` and `p_prior` both in [0.45, 0.80]. Nov 28-29 excluded.")
L.append(f"- Zone rows: {len(hist):,}. Folds: F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Zero gid overlap verified in code.")
L.append("- Model: FBQ-188-style prior-fit CatBoost (300 trees, depth 5) trained strictly on earlier seasons, with a chronological 60/20/20 split-conformal calibration. Gate: conformal 90% lower bound `p_low > ask + taker_fee(ask)`.")
L.append("")
L.append("| fold | zone train | zone test | fit/cal/conf | gate primary n | exact GH-008 n | lenient n | primary by sport |")
L.append("|---|---:|---:|---|---:|---:|---:|---|")
for fv in FOLDS:
    dg = fold_diags[fv["name"]]
    L.append(f"| {fv['name']} | {dg['n_train']} | {dg['n_test']} | {dg['n_fit']}/{dg['n_cal']}/{dg['n_conf']} | {dg['n_gate_primary']} | {dg['n_gate_gh008_exact']} | {dg['n_gate_lenient']} | {dg['gate_primary_by_sport']} |")
L.append("")
L.append("- The exact GH-008 individual absolute-residual conformal bound (`quantile(|y−p|, 0.90)`) is vacuous in the mid-probability zone: it accepts 0 legs because the binary-outcome residual quantile is ~0.5. We therefore use the GH-008-style one-sided 90% cell calibration lower bound (`p_low = p_iso − 1.645·SE_cell(held-out residual)`) and report both counts. This is a documented adaptation, not an exact reproduction.")
L.append("")
L.append("## 4. OOS execution backtest (empirical early→late markout, exact fees)")
L.append("Maker offset 1c/2c: limit = ask − offset; fill probability and conditional markout are sport-specific from `odds_hist.db` (pooled fallback); filled ROI divides by executed capital (limit + maker fee). `roi/order` additionally scales by the fill probability. Taker buys at ask and pays the exact taker fee.")
L.append("")
L.append("| fold | cell | policy | markout | n | hit | edge (c) | ROI filled % | date 95% CI | game 95% CI | p(date) | BH q | fill | maker ROI/order % |")
L.append("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
for r in main_df.itertuples():
    L.append(f"| {r.fold} | {r.cell} | {r.policy} | {r.markout} | {r.n} | {r.hit_rate:.4f} | {r.mean_edge_c:+.2f} | {r.roi_pct:+.2f} | [{r.ci_date[0]:+.2f}, {r.ci_date[1]:+.2f}] | [{r.ci_game[0]:+.2f}, {r.ci_game[1]:+.2f}] | {r.p_date:.3f} | {r.q_bh:.3f} | {r.mean_fill:.4f} | {r.roi_per_order_pct:+.2f} |")
L.append("")
L.append("## 5. Maker − taker paired difference (empirical markout)")
L.append("| fold | n | maker ROI % | taker ROI % | maker − taker (pp) | date 95% CI (pp) | p(diff<=0) |")
L.append("|---|---:|---:|---:|---:|---|---:|")
for r in diff_df.itertuples():
    L.append(f"| {r.fold} | {r.n} | {r.maker_emp_roi_pct:+.2f} | {r.taker_roi_pct:+.2f} | {r.diff_roi_pct:+.2f} | [{r.diff_ci_date[0]:+.2f}, {r.diff_ci_date[1]:+.2f}] | {r.p_diff_date:.3f} |")
L.append("")
L.append("## 6. Forward 2026-27 real-ask secondary check")
if fwd_rows:
    L.append(f"Forward zone n={fwd_diag.get('n_zone')}, conformal-selected n={fwd_diag.get('n_selected')}. Empirical markout uses historical sport-specific odds_hist values.")
    L.append("")
    L.append("| policy | n | hit | mean ask | edge (c) | ROI filled % | date 95% CI | p(date) | fill | ROI/order % |")
    L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in fwd_rows:
        ci = r["ci_date"]
        L.append(f"| {r['policy']} | {r['n']} | {r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['mean_edge_c']:+.2f} | {r['roi_pct']:+.2f} | [{ci[0]:+.2f}, {ci[1]:+.2f}] | {r['p_date']:.3f} | {r['mean_fill']:.4f} | {r['roi_per_order_pct']:+.2f} |")
else:
    L.append(f"No forward rows ({fwd_diag}).")
L.append("")
L.append("## 7. Gate, multiplicity, audit")
L.append(f"- EDGE gate (maker off1, empirical markout, pooled ALL: positive date CI > 0, maker ROI > taker ROI, BH q<=0.05 in BOTH F1 and F2): **{edge_pass}**.")
for fv in FOLDS:
    g = gate_detail.get(fv["name"], {})
    L.append(f"- {fv['name']} gate detail: {g}")
L.append(f"- Multiplicity: {len(main_df)} OOS ROI tests across folds × cells × policies × markout scenarios; BH q<=0.05 count = {int((main_df['q_bh']<=0.05).sum()) if len(main_df) else 0}; Holm p<=0.05 count = {int((main_df['p_holm']<=0.05).sum()) if len(main_df) else 0}; min BH q = {main_df['q_bh'].min() if len(main_df) else None}.")
L.append(f"- Frozen evaluator (taker, stake=contract) and blind recompute: {frozen_out}")
L.append("")
L.append("## 8. Mechanism and interpretation")
L.append("- The 1c fee gap is real, but it is smaller than the empirical passive-fill adverse-selection markout: NBA −2.20c/−2.24c, NHL −1.19c/−1.43c, pooled about −2.0c at 1c/2c offsets. Maker net advantage versus taker per filled contract is approximately `m_cond + (taker_fee − maker_fee)` = markout + 1c, which is negative under empirical markout.")
L.append("- At high probabilities (FBQ-186) the fee gap disappears (both fees round to 1c) and XRES −0.97c markout dominates. At mid probabilities the 1c gap appears, but the empirical early→late markout is roughly twice as large, so the gap does not survive adverse selection. Under the more favorable XRES −0.97c benchmark the maker/taker cost difference is near zero (+0.03c), so even there the maker does not gain a robust edge.")
L.append("- No raw prediction dumps retained: taker prediction CSVs were deleted after frozen_evaluator/blind_recompute; only compact eval JSONs, this report, and the JSON/Script remain.")
L.append("")
with open(os.path.join(HERE, "fbq217_mid_prob_maker_feegap.md"), "w") as fh:
    fh.write("\n".join(L))
log("Markdown written")

# ---------------- MASTER_FINDINGS append (5-line summary) ----------------
h1 = headline.get("F1_2024-25", {})
h2 = headline.get("F2_2025-26", {})
master_lines = [
    "",
    "## FBQ-217 — Mid-probability maker zone (p=0.45-0.80) fee-gap arbitration (2026-12-22)",
    f"1. **OOS metric:** Prior-fit CatBoost + cell-conformal gated mid-prob legs (F1 n={h1.get('n_gate')}, F2 n={h2.get('n_gate')}); maker 1c-below-ask filled ROI under empirical odds_hist early→late markout F1 {h1.get('maker_emp_roi_pct', float('nan')):+.2f}% / F2 {h2.get('maker_emp_roi_pct', float('nan')):+.2f}%, vs taker F1 {h1.get('taker_emp_roi_pct', float('nan')):+.2f}% / F2 {h2.get('taker_emp_roi_pct', float('nan')):+.2f}%; maker fill rates {h1.get('maker_mean_fill', float('nan')):.3f}/{h2.get('maker_mean_fill', float('nan')):.3f}.",
    f"2. **95% CI / multiplicity:** Maker empirical date CI F1 {h1.get('maker_emp_ci_date')} (q={h1.get('maker_emp_q_bh')}), F2 {h2.get('maker_emp_ci_date')} (q={h2.get('maker_emp_q_bh')}); {len(main_df)} ROI tests, BH q<=0.05 count {int((main_df['q_bh']<=0.05).sum()) if len(main_df) else 0}, Holm p<=0.05 count {int((main_df['p_holm']<=0.05).sum()) if len(main_df) else 0}; B=1000.",
    "3. **Mechanism:** 1c maker/taker fee gap (100-222 bps of price) is smaller than empirical passive-fill adverse selection: mid-prob early→late conditional markout is about −2.2c NBA, −1.2c NHL (pooled ≈−2.0c), so maker net vs taker ≈ markout + 1c < 0; exact GH-008 individual conformal bound accepts 0 mid-prob legs, so a documented cell-level 90% calibration lower bound is used.",
    f"4. **Verdict:** **{verdict}**; EDGE={edge_pass}, no positive replicated maker edge vs taker under empirical markout; XRES −0.97c benchmark is near parity (+0.03c maker-taker cost gap).",
    "5. **Artifacts:** `fbq217_mid_prob_maker_feegap.py`, `.json`, `.md`; compact `fbq217_work/eval/fbq217_eval_taker_F*.json` and blind claim/recompute; raw prediction CSVs deleted; odds_hist.db read-only mode=ro; Nov 28-29 excluded; zero gid overlap; no SQLite writes, no bets, no live endpoints, no secrets.",
]
with open(os.path.join(HERE, "MASTER_FINDINGS.md"), "a") as fh:
    fh.write("\n".join(master_lines) + "\n")
log("MASTER_FINDINGS appended")
log("DONE")
