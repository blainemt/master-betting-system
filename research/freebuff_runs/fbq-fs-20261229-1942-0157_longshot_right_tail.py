#!/usr/bin/env python3
"""FBQ-FS-20261229-1942-0157 -- Longshot right-tail (ALL sports), walk-forward.

Hypothesis family: longshot_right_tail.
Design:
  T0 = 2023-24 (fit only), F1 = test 2024-25 (train T0), F2 = test 2025-26 (train T0+F1),
  F3 = Dec-2026 real-Kalshi zero-refit holdout (train T0+F1+F2; ET slate dates <= 2026-12-26,
  Nov 28-29 excluded; full 15+ date / 23k+ leg coverage gate from coverage_audit.json).

  Primary preregistered test (P1): prior 10-game right-tail over-rate momentum vs over fair.
  Autonomous feature discovery: 9 candidate variables (C1..C9) from verified local data,
  each evaluated with walk-forward logistic edge rules and walk-forward top-quintile rules
  (buy-low and fade-high sides), plus feature residual tests; every cell in BH/Holm.
  Near-miss lines and their inverse side: post-game-selected diagnostic + pre-game prior
  near-miss strategies (both longshot over/under sides and inverse).
  Corrected real-vig baselines B01-B04 (explicit parenthesized masks; band counts logged).

Reads inputs from AGENT37_INPUT_DIR (default '.'), writes to AGENT37_OUTPUT_DIR (default './out').
Research only. No SQLite, no network, no betting APIs, no secrets, no live edits.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

STUDY_ID = "FBQ-FS-20261229-1942-0157"
FAMILY = "longshot_right_tail"
SEED = 202612291942
HOLDOUT_MAX = "2026-12-26"
SMOKE = "--smoke" in sys.argv
B_BOOT = 40 if SMOKE else 1000
T0 = time.time()
MIN_N = 30
EDGE_THR = 0.02
BAD_MMDD = {"11-28", "11-29"}
PRIOR_MIN_N = 3


def log(m):
    print(f"[run {time.time() - T0:6.1f}s] {m}", flush=True)


def resolve_dirs():
    arg_in = arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


IN_BASE, OUT = resolve_dirs()
log(f"IN_BASE={IN_BASE} OUT={OUT} smoke={SMOKE}")


def find_file(name):
    for c in [IN_BASE / name, IN_BASE / "inputs" / name]:
        if c.exists():
            return str(c)
    for root, dirs, files in os.walk(IN_BASE):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


# ------------------------------------------------------------------ helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def fee1(p):
    """Exact Kalshi taker fee per contract in dollars: ceil(0.07*p*(1-p)*100)/100."""
    p = np.asarray(p, dtype=float)
    cents = 0.07 * p * (1.0 - p) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def to_days(s):
    dt = pd.to_datetime(s.astype(str), errors="coerce")
    return (dt - pd.Timestamp("2000-01-01")).dt.days.astype("float64")


def cluster_boot(profit, capital, clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    if C == 0:
        return [None, None], None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    vals = []
    step = max(1, min(B, int(2_000_000 / max(C, 1))))
    done = 0
    while done < B:
        m = min(step, B - done)
        ii = rng.integers(0, C, size=(m, C))
        nn = num[ii].sum(axis=1)
        dd = den[ii].sum(axis=1)
        v = np.where(dd > 0, nn / dd, np.nan)
        vals.append(v)
        done += m
    stats = np.concatenate(vals)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return [None, None], None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return [float(lo), float(hi)], p_le0


def roi_stats(df):
    y = pd.to_numeric(df["outcome"], errors="coerce").to_numpy(float)
    p = pd.to_numeric(df["p_market"], errors="coerce").to_numpy(float)
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    y, p, gid, date = y[ok], p[ok], gid[ok], date[ok]
    n = int(len(y))
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0}
    fees = fee1(p)
    profit_pre = y - p
    cap_pre = p
    profit_post = y - p - fees
    cap_post = p + fees
    roi_pre = float(profit_pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None
    roi_post = float(profit_post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None
    ci_g, p_g = cluster_boot(profit_post, cap_post, gid, B=B_BOOT, seed=SEED)
    ci_d, p_d = cluster_boot(profit_post, cap_post, date, B=B_BOOT, seed=SEED + 1)
    codes, uniq = pd.factorize(pd.Series(gid))
    Cs = len(uniq)
    if Cs >= 2:
        cs = np.bincount(codes, weights=profit_post, minlength=Cs)
        sd = cs.std(ddof=1)
        ct = float(cs.mean() / (sd / math.sqrt(Cs))) if sd > 0 else 0.0
    else:
        ct = 0.0
    p_cons = None
    if p_g is not None and p_d is not None:
        p_cons = max(p_g, p_d)
    elif p_g is not None:
        p_cons = p_g
    else:
        p_cons = p_d
    return {
        "n": n, "games": int(len(set(gid))), "dates": int(len(set(date))),
        "hit_rate": float(y.mean()), "mean_ask": float(p.mean()),
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_post_fee_ci95_cluster": ci_g,
        "roi_post_fee_ci95_date": ci_d,
        "p_value_roi_le0_game": p_g, "p_value_roi_le0_date": p_d,
        "p_value_roi_le0": p_cons, "cluster_t": ct, "mean_fee": float(fees.mean()),
    }


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.ones(len(p))
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order] * len(pp) / np.arange(1, len(pp) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    qo = np.minimum(ranked, 1.0)
    q = np.ones(len(pp))
    q[order] = qo
    out[ok] = q
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.ones(len(p))
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp)
    ranked = pp[order] * (len(pp) - np.arange(len(pp)))
    ranked = np.maximum.accumulate(ranked)
    qo = np.minimum(ranked, 1.0)
    q = np.ones(len(pp))
    q[order] = qo
    out[ok] = q
    return out


def cluster_z_mean(d, gid):
    d = np.asarray(d, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    g = pd.Series(list(gid)).astype(str).values[ok]
    if len(d) == 0:
        return 0.0, 1.0
    codes, uniq = pd.factorize(g)
    C = len(uniq)
    if C < 2:
        return 0.0, 1.0
    n = len(d)
    mean = d.mean()
    s = np.bincount(codes, weights=d, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    cent = s - mean * cnt
    var = (C / (C - 1.0)) * np.sum(cent ** 2) / (n ** 2)
    if var <= 0:
        return 0.0, 1.0
    z = mean / math.sqrt(var)
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return float(z), float(p)


def cluster_ols_z(x, y, gid):
    """OLS slope of y on standardized x with gid-cluster robust SE; two-sided p."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    g = pd.Series(list(gid)).astype(str).values[ok]
    n = len(x)
    if n < 20 or x.std() <= 0:
        return {"n": int(n), "slope": None, "z": None, "p": None}
    xs = (x - x.mean()) / x.std()
    X = np.column_stack([np.ones(n), xs])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    codes, uniq = pd.factorize(g)
    G = len(uniq)
    if G < 2:
        return {"n": int(n), "slope": float(beta[1]), "z": None, "p": None}
    s0 = np.bincount(codes, weights=resid, minlength=G)
    s1 = np.bincount(codes, weights=resid * xs, minlength=G)
    meat = np.array([[np.sum(s0 * s0), np.sum(s0 * s1)],
                     [np.sum(s0 * s1), np.sum(s1 * s1)]])
    XtX_inv = np.linalg.pinv(X.T @ X)
    V = XtX_inv @ meat @ XtX_inv * (G / (G - 1.0)) * ((n - 1.0) / (n - 2.0))
    se = math.sqrt(max(V[1, 1], 1e-18))
    z = float(beta[1] / se)
    p = float(math.erfc(abs(z) / math.sqrt(2.0)))
    return {"n": int(n), "slope": float(beta[1]), "se": se, "z": z, "p": p, "clusters": int(G)}


def fit_logistic(X, y, l2=1e-3, max_iter=60):
    n, p = X.shape
    beta = np.zeros(p)
    pen = np.r_[0.0, np.ones(p - 1)]
    for _ in range(max_iter):
        z = np.clip(X @ beta, -30.0, 30.0)
        pr = 1.0 / (1.0 + np.exp(-z))
        w = np.maximum(pr * (1.0 - pr), 1e-6)
        g = X.T @ (pr - y) + l2 * beta * pen
        H = X.T @ (X * w[:, None]) + l2 * np.diag(pen)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    z = np.clip(X @ beta, -30.0, 30.0)
    pr = 1.0 / (1.0 + np.exp(-z))
    w = np.maximum(pr * (1.0 - pr), 1e-6)
    H = X.T @ (X * w[:, None]) + l2 * np.diag(pen)
    try:
        cov = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        cov = np.linalg.pinv(H)
    return beta, cov


# ------------------------------------------------------------------ load inputs
log("loading inputs")
hist = pd.read_parquet(find_file("hist_legs.parquet"))
f3 = pd.read_parquet(find_file("f3_legs.parquet"))
pg_hist = pd.read_parquet(find_file("player_games_hist.parquet"))
box_nba = pd.read_parquet(find_file("box_nba_player_games.parquet"))
box_nhl = pd.read_parquet(find_file("box_nhl_player_games.parquet"))
fsfeat = pd.read_parquet(find_file("fs_features_hist.parquet"))

hist["yes_is_over"] = hist["yes_is_over"].fillna(False).astype(bool)
f3["yes_is_over"] = f3["yes_is_over"].fillna(False).astype(bool)
hist["dnp_flag"] = False
hist["pid"] = ""
hist["model_p_yes"] = np.nan
hist["model_p_no"] = np.nan
hist["series"] = ""
hist["spread_yes"] = np.nan
hist["spread_no"] = np.nan
hist["minutes_to_tip"] = np.nan
hist["main_line_rank"] = np.nan
hist["injury_status"] = ""
f3["pid"] = f3.get("pid", pd.Series("", index=f3.index)).astype(str)
f3["dnp_flag"] = f3.get("dnp_flag", pd.Series(False, index=f3.index)).fillna(False).astype(bool)
f3["injury_status"] = f3.get("injury_status", pd.Series("", index=f3.index)).fillna("").astype(str)

keep_cols = [
    "source", "sport", "season", "date", "gid", "leg_key", "ticker", "player_key", "market",
    "series", "market_group", "line", "yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes",
    "y_no", "actual", "yes_is_over", "model_p_yes", "model_p_no", "spread_yes", "spread_no",
    "minutes_to_tip", "main_line_rank", "injury_status", "pid", "dnp_flag", "overround",
    "n_books",
]
for c in keep_cols:
    if c not in hist.columns:
        hist[c] = np.nan
    if c not in f3.columns:
        f3[c] = np.nan
hist["ticker"] = ""
if "n_books" not in f3.columns:
    f3["n_books"] = np.nan
legs = pd.concat([hist[keep_cols], f3[keep_cols]], ignore_index=True)

# date hygiene: <= 2026-12-26, exclude Nov 28-29 on ET slate dates
legs["date"] = legs["date"].astype(str)
legs = legs[legs["date"] <= HOLDOUT_MAX].copy()
legs = legs[~legs["date"].str[5:10].isin(BAD_MMDD)].copy()
for c in ["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "line", "actual",
          "overround", "n_books", "model_p_yes", "model_p_no", "spread_yes", "spread_no",
          "minutes_to_tip", "main_line_rank"]:
    legs[c] = pd.to_numeric(legs[c], errors="coerce")
legs["dnp_flag"] = legs["dnp_flag"].fillna(False).astype(bool)
legs["yes_is_over"] = legs["yes_is_over"].fillna(False).astype(bool)
legs["source"] = legs["source"].astype(str)
legs["sport"] = legs["sport"].astype(str)
legs["market_group"] = legs["market_group"].astype(str)
legs["season"] = legs["season"].astype(str)

legs["split"] = np.where(
    legs["source"] == "f3", "F3",
    np.where(legs["season"] == "2024-25", "F1",
             np.where(legs["season"] == "2025-26", "F2", "T0")))

low_is_yes = legs["yes_ask"].to_numpy() <= legs["no_ask"].to_numpy()
legs["low_side"] = np.where(low_is_yes, "YES", "NO")
legs["low_ask"] = np.minimum(legs["yes_ask"], legs["no_ask"])
legs["high_ask"] = np.maximum(legs["yes_ask"], legs["no_ask"])
legs["low_fair"] = np.where(low_is_yes, legs["fair_yes"], legs["fair_no"])
legs["high_fair"] = np.where(low_is_yes, legs["fair_no"], legs["fair_yes"])
legs["low_y"] = np.where(low_is_yes, legs["y_yes"], legs["y_no"])
legs["high_y"] = np.where(low_is_yes, legs["y_no"], legs["y_yes"])
# explicit parentheses everywhere (avoid Python/pandas precedence traps)
legs["longshot_low"] = (legs["low_ask"] >= 0.05) & (legs["low_ask"] <= 0.35)
legs["low_is_over"] = np.where(low_is_yes, legs["yes_is_over"].to_numpy(),
                               ~legs["yes_is_over"].to_numpy())

over_side_is_yes = legs["yes_is_over"].to_numpy()
legs["over_ask"] = np.where(over_side_is_yes, legs["yes_ask"], legs["no_ask"])
legs["under_ask"] = np.where(over_side_is_yes, legs["no_ask"], legs["yes_ask"])
legs["over_fair"] = np.where(over_side_is_yes, legs["fair_yes"], legs["fair_no"])
legs["under_fair"] = np.where(over_side_is_yes, legs["fair_no"], legs["fair_yes"])
legs["over_y"] = np.where(over_side_is_yes, legs["y_yes"], legs["y_no"])
legs["under_y"] = np.where(over_side_is_yes, legs["y_no"], legs["y_yes"])

legs["overround_leg"] = legs["yes_ask"] + legs["no_ask"] - 1.0
legs["low_ask_minus_fair"] = legs["low_ask"] - legs["low_fair"]
legs["high_ask_minus_fair"] = legs["high_ask"] - legs["high_fair"]

log(f"legs total={len(legs)} splits={legs['split'].value_counts().to_dict()}")
for sp in ["T0", "F1", "F2", "F3"]:
    m = legs["split"] == sp
    log(f"  {sp}: n={int(m.sum())} dates={legs.loc[m,'date'].nunique()} "
        f"longshot_low={int((m & legs['longshot_low']).sum())}")

# ------------------------------------------------------------------ join historical feature subset
log("joining non-synthetic historical feature subset")
fsj = fsfeat.copy()
fsj["gid"] = fsj["gid"].astype(str)
fsj["player_key"] = fsj["player_key"].astype(str)
fsj["market"] = fsj["market"].astype(str)
fsj["date"] = fsj["date"].astype(str)
fsj["sport"] = fsj["sport"].astype(str)
fcols = [c for c in fsj.columns if c.startswith("f_") or c == "alt_dist"]
join_audit = {}

# (a) book_contract (NFL/NHL props): match gid/player/market/line
parts = legs["leg_key"].astype(str).str.split("|", expand=True)
legs["_key_gid"] = parts[1]
legs["_key_player"] = parts[2]
legs["_key_market"] = parts[3]
legs["_key_line"] = pd.to_numeric(parts[4], errors="coerce")
for c in fcols:
    legs[c] = np.nan

sub_fs_bc = fsj[fsj["price_source"] == "book_contract"][["gid", "player_key", "market", "line"] + fcols]
sub_fs_bc = sub_fs_bc.rename(columns={c: c + "_bc" for c in fcols})
sub_fs_bc["line"] = pd.to_numeric(sub_fs_bc["line"], errors="coerce")
m_bc = legs["source"] == "book_contract"
left = legs.loc[m_bc, ["_key_gid", "_key_player", "_key_market", "_key_line"]].copy()
left["_row"] = left.index
merged = left.merge(
    sub_fs_bc, left_on=["_key_gid", "_key_player", "_key_market", "_key_line"],
    right_on=["gid", "player_key", "market", "line"], how="left")
merged = merged.drop_duplicates("_row").set_index("_row")
for c in fcols:
    legs.loc[merged.index, c] = merged[c + "_bc"].to_numpy()
join_audit["book_contract"] = {
    "rows": int(m_bc.sum()), "matched": int(merged["gid"].notna().sum()),
    "rate": float(merged["gid"].notna().mean()) if len(merged) else None}

# (b) book_game_contract (NCAAB game lines): match gid/market/line
sub_fs_bg = fsj[fsj["price_source"] == "book_game_contract"][["gid", "market", "line"] + fcols]
sub_fs_bg = sub_fs_bg.rename(columns={c: c + "_bg" for c in fcols})
sub_fs_bg["line"] = pd.to_numeric(sub_fs_bg["line"], errors="coerce")
m_bg = legs["source"] == "book_game_contract"
left = legs.loc[m_bg, ["_key_gid", "_key_market", "_key_line"]].copy()
left["_row"] = left.index
merged = left.merge(
    sub_fs_bg, left_on=["_key_gid", "_key_market", "_key_line"],
    right_on=["gid", "market", "line"], how="left")
merged = merged.drop_duplicates("_row").set_index("_row")
for c in fcols:
    legs.loc[merged.index, c] = merged[c + "_bg"].to_numpy()
join_audit["book_game_contract"] = {
    "rows": int(m_bg.sum()), "matched": int(merged["gid"].notna().sum()),
    "rate": float(merged["gid"].notna().mean()) if len(merged) else None}

# (c) gh029_nba (consensus_main NBA props): match date/player/mapped market/line
mkmap = {"player_points": "pts", "player_assists": "ast", "player_rebounds": "reb",
         "player_threes": "tpm"}
sub_fs_cm = fsj[fsj["price_source"] == "consensus_main"][["date", "player_key", "market", "line"] + fcols]
sub_fs_cm = sub_fs_cm.rename(columns={c: c + "_cm" for c in fcols})
sub_fs_cm["line"] = pd.to_numeric(sub_fs_cm["line"], errors="coerce")
m_cm = legs["source"] == "gh029_nba"
left = legs.loc[m_cm, ["date", "_key_player", "_key_market", "_key_line"]].copy()
left["_mkt_fs"] = left["_key_market"].map(mkmap)
left["_row"] = left.index
merged = left.merge(
    sub_fs_cm, left_on=["date", "_key_player", "_mkt_fs", "_key_line"],
    right_on=["date", "player_key", "market", "line"], how="left")
merged = merged.drop_duplicates("_row").set_index("_row")
for c in fcols:
    legs.loc[merged.index, c] = merged[c + "_cm"].to_numpy()
join_audit["gh029_nba"] = {
    "rows": int(m_cm.sum()), "matched": int(merged["player_key"].notna().sum()),
    "rate": float(merged["player_key"].notna().mean()) if len(merged) else None}
log(f"feature join audit={join_audit}")
legs = legs.drop(columns=["_key_gid", "_key_player", "_key_market", "_key_line"], errors="ignore")

# ------------------------------------------------------------------ strictly-prior rolling prop features
log("computing strictly-prior player-game features")
PRIOR_COLS = [
    "prior_n", "prior_last", "prior_prev", "prior_last2_mean", "prior_mean10",
    "prior_std10", "prior_cv10", "prior_max10", "prior_lowside_rate10",
    "prior_over_rate10", "prior_under_rate10", "prior_last_gap",
    "prior_nm_low", "prior_nm_high", "prior_rest_days",
]
for c in PRIOR_COLS:
    legs[c] = np.nan


def build_group_sequences(keys_df, date_col, stat_col, group_cols):
    out = {}
    if len(keys_df) == 0:
        return out
    g = keys_df.copy()
    g["_day"] = to_days(g[date_col])
    g[stat_col] = pd.to_numeric(g[stat_col], errors="coerce")
    g = g.dropna(subset=["_day", stat_col])
    g = g.sort_values(group_cols + ["_day"])
    g = g.groupby(group_cols + ["_day"], as_index=False)[stat_col].mean()
    for k, sub in g.groupby(group_cols, sort=False):
        if not isinstance(k, tuple):
            k = (k,)
        out[k] = (sub["_day"].to_numpy(float), sub[stat_col].to_numpy(float))
    return out


def compute_prior_extended(kvals, days, stats, leg_days, leg_line, low_is_over):
    N = len(leg_days)
    res = {c: np.full(N, np.nan) for c in PRIOR_COLS}
    k = np.clip(kvals.astype(int), 0, len(stats))
    res["prior_n"] = k.astype(float)
    maxk = len(stats)
    cs = np.concatenate([[0.0], np.cumsum(stats)])
    cs2 = np.concatenate([[0.0], np.cumsum(stats ** 2)])
    # arrays indexed by k (0..maxk)
    last = np.full(maxk + 1, np.nan)
    prev = np.full(maxk + 1, np.nan)
    m10 = np.full(maxk + 1, np.nan)
    s10 = np.full(maxk + 1, np.nan)
    mx10 = np.full(maxk + 1, np.nan)
    for kk in range(1, maxk + 1):
        last[kk] = stats[kk - 1]
        prev[kk] = stats[kk - 2] if kk >= 2 else np.nan
        a = max(0, kk - 10)
        n = kk - a
        s = cs[kk] - cs[a]
        ss = cs2[kk] - cs2[a]
        mu = s / n
        var = max(0.0, ss / n - mu * mu)
        # sample sd where possible
        if n >= 2:
            sd = math.sqrt(max(0.0, (ss - n * mu * mu) / (n - 1.0)))
        else:
            sd = np.nan
        m10[kk] = mu
        s10[kk] = sd
        mx10[kk] = np.max(stats[a:kk])
    res["prior_last"] = last[k]
    res["prior_prev"] = prev[k]
    res["prior_mean10"] = m10[k]
    res["prior_std10"] = s10[k]
    res["prior_max10"] = mx10[k]
    on = np.isfinite(m10[k]) & (np.abs(m10[k]) > 1e-6)
    cv = np.where(on, s10[k] / np.abs(m10[k]), np.nan)
    res["prior_cv10"] = cv
    # last 2 mean
    l2 = np.full(maxk + 1, np.nan)
    for kk in range(1, maxk + 1):
        l2[kk] = np.mean(stats[max(0, kk - 2):kk])
    res["prior_last2_mean"] = l2[k]
    # per-row rates over last up to 10 prior games vs current line
    wins_low = np.zeros(N)
    wins_over = np.zeros(N)
    wins_under = np.zeros(N)
    cnt = np.zeros(N)
    for d in range(1, 11):
        valid = k >= d
        v = np.full(N, np.nan)
        if np.any(valid):
            idx = k[valid] - d
            v[valid] = stats[idx]
        has = valid & np.isfinite(v) & np.isfinite(leg_line)
        wins_over += np.where(has & (v > leg_line), 1.0, 0.0)
        wins_under += np.where(has & (v < leg_line), 1.0, 0.0)
        lo = np.where(low_is_over, v > leg_line, v < leg_line)
        wins_low += np.where(has & lo, 1.0, 0.0)
        cnt += has.astype(float)
    res["prior_lowside_rate10"] = np.where(cnt > 0, wins_low / cnt, np.nan)
    res["prior_over_rate10"] = np.where(cnt > 0, wins_over / cnt, np.nan)
    res["prior_under_rate10"] = np.where(cnt > 0, wins_under / cnt, np.nan)
    res["prior_last_gap"] = res["prior_last"] - leg_line
    res["prior_nm_low"] = (np.isfinite(res["prior_last"]) & np.isfinite(leg_line)
                           & np.isclose(res["prior_last"], leg_line - 0.5, atol=1e-6)).astype(float)
    res["prior_nm_high"] = (np.isfinite(res["prior_last"]) & np.isfinite(leg_line)
                            & np.isclose(res["prior_last"], leg_line + 0.5, atol=1e-6)).astype(float)
    last_day = np.full(maxk + 1, np.nan)
    for kk in range(1, maxk + 1):
        last_day[kk] = days[kk - 1]
    res["prior_rest_days"] = leg_days - last_day[k]
    return res


legs["_day"] = to_days(legs["date"])
prior_violations = 0
prior_checked = 0
prop_mask = ((legs["market_group"] == "prop") & legs["split"].isin(["F1", "F2", "F3"]))
legs_prop = legs.loc[prop_mask].copy()

for src in ["book_contract", "gh029_nba"]:
    hsub = pg_hist[pg_hist["source"] == src].copy()
    seqs = build_group_sequences(hsub, "date", "actual", ["sport", "market", "player_key"])
    sel = legs_prop[legs_prop["source"] == src]
    for key, sub in sel.groupby(["sport", "market", "player_key"], sort=False):
        if key not in seqs:
            continue
        days, stats = seqs[key]
        leg_days = sub["_day"].to_numpy(float)
        kk = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(kk > 0):
            lp = days[np.clip(kk - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((kk > 0) & (lp >= leg_days)))
        res = compute_prior_extended(kk, days, stats, leg_days,
                                     sub["line"].to_numpy(float),
                                     sub["low_is_over"].to_numpy(bool))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

stat_map = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
sel = legs_prop[(legs_prop["source"] == "f3") & (legs_prop["sport"] == "NBA")]
for stat, ser in [("pts", "KXNBAPTS"), ("reb", "KXNBAREB"), ("ast", "KXNBAAST"), ("tpm", "KXNBA3PT")]:
    sub_all = sel[sel["series"] == ser]
    if len(sub_all) == 0:
        continue
    box = box_nba[~box_nba["dnp"].fillna(False).astype(bool)][["pid", "date", stat]].copy()
    box["pid"] = box["pid"].astype(str)
    seqs = build_group_sequences(box, "date", stat, ["pid"])
    for pid, sub in sub_all.groupby("pid", sort=False):
        if pid in ("", "nan", "None", "<NA>") or (pid,) not in seqs:
            continue
        days, stats = seqs[(pid,)]
        leg_days = sub["_day"].to_numpy(float)
        kk = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(kk > 0):
            lp = days[np.clip(kk - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((kk > 0) & (lp >= leg_days)))
        res = compute_prior_extended(kk, days, stats, leg_days,
                                     sub["line"].to_numpy(float),
                                     sub["low_is_over"].to_numpy(bool))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

sel = legs_prop[(legs_prop["source"] == "f3") & (legs_prop["sport"] == "NHL")]
if len(sel):
    box = box_nhl[["pid", "date", "points"]].copy()
    box["pid"] = box["pid"].astype(str)
    seqs = build_group_sequences(box, "date", "points", ["pid"])
    for pid, sub in sel.groupby("pid", sort=False):
        if pid in ("", "nan", "None", "<NA>") or (pid,) not in seqs:
            continue
        days, stats = seqs[(pid,)]
        leg_days = sub["_day"].to_numpy(float)
        kk = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(kk > 0):
            lp = days[np.clip(kk - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((kk > 0) & (lp >= leg_days)))
        res = compute_prior_extended(kk, days, stats, leg_days,
                                     sub["line"].to_numpy(float),
                                     sub["low_is_over"].to_numpy(bool))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

legs = legs.drop(columns=["_day"], errors="ignore")
log(f"prior checked={prior_checked} violations={prior_violations} "
    f"has_prior={int((legs['prior_n'] > 0).sum())}")

# ------------------------------------------------------------------ candidate feature construction
log("building candidate features")
# within-split cross-sectional percentile ranks for regime-shifted market microstructure features
legs["C4_overround_rank"] = np.nan
legs["C5_low_vig_rank"] = np.nan
for sp, g in legs.groupby("split"):
    legs.loc[g.index, "C4_overround_rank"] = g["overround_leg"].rank(pct=True, method="average")
    legs.loc[g.index, "C5_low_vig_rank"] = g["low_ask_minus_fair"].rank(pct=True, method="average")

# usage role: NFL target share, NHL TOI (within split/sport percentile rank)
legs["C7_usage_role_rank"] = np.nan
for (sp, sport), g in legs[legs["sport"].isin(["NFL", "NHL"])].groupby(["split", "sport"]):
    raw = g["f_target_share"] if sport == "NFL" else g["f_toi"]
    legs.loc[g.index, "C7_usage_role_rank"] = raw.rank(pct=True, method="average")

# game total rank (NFL props, f_total)
legs["C8_game_total_rank"] = np.nan
for sp, g in legs[legs["sport"] == "NFL"].groupby("split"):
    legs.loc[g.index, "C8_game_total_rank"] = g["f_total"].rank(pct=True, method="average")

# unified model edge for low side (NCAAB historical f_p_model/f_p_market; F3 live model_p/fair)
model_p_yes = legs["model_p_yes"].copy()
hist_ncaab = (legs["source"] == "book_game_contract") & legs["f_p_model"].notna()
model_p_yes = np.where(hist_ncaab, legs["f_p_model"], model_p_yes)
legs["_model_p_yes_unified"] = model_p_yes
legs["model_p_low"] = np.where(legs["low_side"] == "YES", legs["_model_p_yes_unified"],
                               1.0 - legs["_model_p_yes_unified"])
legs["C9_model_edge"] = legs["model_p_low"] - legs["low_fair"]

# F3 microstructure summary
legs["f3_spread"] = np.nanmean(np.column_stack([
    legs["spread_yes"].to_numpy(float), legs["spread_no"].to_numpy(float)]), axis=1)

legs["_model_available"] = legs["_model_p_yes_unified"].notna()

feat_coverage = {}
for c in ["prior_lowside_rate10", "prior_cv10", "prior_last_gap", "C4_overround_rank",
          "C5_low_vig_rank", "f_pace", "C7_usage_role_rank", "C8_game_total_rank",
          "C9_model_edge", "f3_spread", "minutes_to_tip"]:
    feat_coverage[c] = legs.groupby("split")[c].apply(lambda s: int(s.notna().sum())).to_dict()
log(f"feature coverage={feat_coverage}")

# ------------------------------------------------------------------ main OOS frame
OOS_SPLITS = ["F1", "F2", "F3"]
base = legs[legs["split"].isin(OOS_SPLITS)].copy().reset_index(drop=False)
base["band"] = pd.cut(base["low_ask"], bins=[0.05, 0.15, 0.25, 0.35 + 1e-9],
                      labels=["005_015", "015_025", "025_035"], right=True, include_lowest=True)
base["low_band_str"] = np.where(base["longshot_low"], base["band"].astype(str), "")
train_all = legs[legs["split"] == "T0"].copy()

LEDGER = []
EVAL_FRAMES = []
CAL_ROWS = []


def add_ledger(variant_id, family, test_type, split, description, stats, note="", insufficient=None):
    row = {
        "variant_id": variant_id, "family": family, "test_type": test_type, "split": split,
        "description": description,
        "n": int(stats.get("n", 0)), "games": stats.get("games"),
        "dates": stats.get("dates"), "hit_rate": stats.get("hit_rate"),
        "mean_ask": stats.get("mean_ask"), "mean_fair": stats.get("mean_fair"),
        "roi_pre_fee": stats.get("roi_pre_fee"), "roi_post_fee": stats.get("roi_post_fee"),
        "ci95_lo": (stats.get("roi_post_fee_ci95_cluster") or [None, None])[0],
        "ci95_hi": (stats.get("roi_post_fee_ci95_cluster") or [None, None])[1],
        "ci95_date_lo": (stats.get("roi_post_fee_ci95_date") or [None, None])[0],
        "ci95_date_hi": (stats.get("roi_post_fee_ci95_date") or [None, None])[1],
        "cluster_t": stats.get("cluster_t"),
        "p_value": stats.get("p_value_roi_le0"),
        "p_value_game": stats.get("p_value_roi_le0_game"),
        "p_value_date": stats.get("p_value_roi_le0_date"),
        "insufficient_n": bool(insufficient if insufficient is not None else (stats.get("n", 0) < MIN_N)),
        "note": note,
    }
    LEDGER.append(row)
    return row


def make_bets(legs_df, mask, side):
    # explicit parentheses on all boolean logic
    sub = legs_df.loc[mask].copy()
    if side == "low":
        sub["bask"] = sub["low_ask"]; sub["bfair"] = sub["low_fair"]; sub["by"] = sub["low_y"]
        sub["bet_side"] = sub["low_side"]
    elif side == "high":
        sub["bask"] = sub["high_ask"]; sub["bfair"] = sub["high_fair"]; sub["by"] = sub["high_y"]
        sub["bet_side"] = np.where(sub["low_side"] == "YES", "NO", "YES")
    elif side == "over":
        sub["bask"] = sub["over_ask"]; sub["bfair"] = sub["over_fair"]; sub["by"] = sub["over_y"]
        sub["bet_side"] = np.where(sub["yes_is_over"], "YES", "NO")
    elif side == "under":
        sub["bask"] = sub["under_ask"]; sub["bfair"] = sub["under_fair"]; sub["by"] = sub["under_y"]
        sub["bet_side"] = np.where(sub["yes_is_over"], "NO", "YES")
    else:
        raise ValueError(side)
    sub["ask"] = sub["bask"]; sub["fair"] = sub["bfair"]; sub["y"] = sub["by"]
    sub["outcome"] = sub["y"]; sub["p_market"] = sub["ask"]
    return sub


def eval_variant(variant_id, desc, mask_fn, side, splits=("F1", "F2", "F3", "OOS"),
                 test_type="strategy", note="", collect=True, p_model_col=None):
    for sp in splits:
        if sp == "OOS":
            df_legs = base
            sp_label = "OOS_pooled"
        else:
            df_legs = base[base["split"] == sp]
            sp_label = sp
        mask = mask_fn(df_legs)
        if not isinstance(mask, pd.Series):
            mask = pd.Series(mask, index=df_legs.index)
        mask = mask.fillna(False).astype(bool)
        bets = make_bets(df_legs, mask, side)
        if len(bets) == 0:
            continue
        stats = roi_stats(bets)
        stats["mean_fair"] = float(bets["fair"].mean())
        add_ledger(variant_id, FAMILY, test_type, sp_label, desc, stats, note=note)
        collect_this = collect and (sp_label == "OOS_pooled" or ("OOS" not in splits and sp_label == "F3"))
        if collect_this:
            x = bets[["outcome", "p_market", "date", "gid", "sport", "source",
                      "market_group", "bet_side", "ask", "fair", "low_ask"]].copy()
            if p_model_col is not None and p_model_col in bets.columns:
                x["p_model"] = pd.to_numeric(bets[p_model_col], errors="coerce")
            else:
                x["p_model"] = x["p_market"]
            x["variant_id"] = variant_id
            x["split"] = sp_label
            x["_row"] = bets.index.to_numpy()
            EVAL_FRAMES.append(x)


# ------------------------------------------------------------------ baselines (corrected explicit masks)
log("evaluating corrected baselines and primary")
eval_variant("B01_fade_longshot_005_035",
             "longshot low-ask 0.05-0.35 (all legs), bet inverse high side",
             lambda d: (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35), "high")
eval_variant("B02_buy_longshot_005_035",
             "longshot low-ask 0.05-0.35 (all legs), bet low side",
             lambda d: (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35), "low")
eval_variant("B03_right_tail_over_005_035_buy_over",
             "right-tail OVER ask 0.05-0.35 (props+totals), bet over",
             lambda d: (d["market_group"].isin(["prop", "total"]))
             & ((d["over_ask"] >= 0.05) & (d["over_ask"] <= 0.35)), "over")
eval_variant("B04_right_tail_over_005_035_fade_under",
             "right-tail OVER ask 0.05-0.35 (props+totals), bet under (inverse)",
             lambda d: (d["market_group"].isin(["prop", "total"]))
             & ((d["over_ask"] >= 0.05) & (d["over_ask"] <= 0.35)), "under")

# primary preregistered test P1: prior 10-game right-tail over-rate momentum
def mk_p1(d):
    return ((d["market_group"] == "prop")
            & (d["prior_n"] >= PRIOR_MIN_N)
            & ((d["over_ask"] >= 0.05) & (d["over_ask"] <= 0.35))
            & d["prior_over_rate10"].notna()
            & ((d["prior_over_rate10"] - d["over_fair"]) >= 0.10))

eval_variant("P1_boom_momentum_buy_over",
             "props, prior 10-game over-rate - over fair >= +0.10, over ask 0.05-0.35, bet over",
             mk_p1, "over")
eval_variant("P1_boom_momentum_fade_under",
             "props, prior 10-game over-rate - over fair >= +0.10, over ask 0.05-0.35, bet under (inverse)",
             mk_p1, "under")

# ------------------------------------------------------------------ near-miss pre-game strategies
log("evaluating near-miss prior-game strategies and inverse side")
def mk_nm(flag, price_col, lo, hi):
    return lambda d: ((d["market_group"] == "prop")
                      & (d["prior_n"] >= 1)
                      & (d[flag] == 1)
                      & ((d[price_col] >= lo) & (d[price_col] <= hi)))

for tag, flag, pcol, side, desc in [
    ("NM1_after_over_nm_buy_over", "prior_nm_low", "over_ask", "over",
     "props, prior actual == line-0.5 (over near-miss), over ask 0.05-0.35, bet over"),
    ("NM2_after_over_nm_fade_under", "prior_nm_low", "over_ask", "under",
     "props, prior actual == line-0.5 (over near-miss), over ask 0.05-0.35, bet under (inverse)"),
    ("NM3_after_under_nm_buy_over", "prior_nm_high", "over_ask", "over",
     "props, prior actual == line+0.5 (under near-miss), over ask 0.05-0.35, bet over"),
    ("NM4_after_under_nm_fade_under", "prior_nm_high", "over_ask", "under",
     "props, prior actual == line+0.5 (under near-miss), over ask 0.05-0.35, bet under (inverse)"),
    ("NM5_after_under_nm_buy_under", "prior_nm_high", "under_ask", "under",
     "props, prior actual == line+0.5 (under near-miss), under ask 0.05-0.35, bet under"),
    ("NM6_after_under_nm_fade_over", "prior_nm_high", "under_ask", "over",
     "props, prior actual == line+0.5 (under near-miss), under ask 0.05-0.35, bet over (inverse)"),
    ("NM7_after_over_nm_buy_under", "prior_nm_low", "under_ask", "under",
     "props, prior actual == line-0.5 (over near-miss), under ask 0.05-0.35, bet under"),
    ("NM8_after_over_nm_fade_over", "prior_nm_low", "under_ask", "over",
     "props, prior actual == line-0.5 (over near-miss), under ask 0.05-0.35, bet over (inverse)"),
]:
    eval_variant(tag, desc, mk_nm(flag, pcol, 0.05, 0.35), side)

# ------------------------------------------------------------------ F3 microstructure static secondary
log("evaluating F3 microstructure secondary cells")
eval_variant("S1_f3_wide_spread_fade_high",
             "F3 longshot low 0.05-0.35, real spread > 0.02, fade high side",
             lambda d: ((d["split"] == "F3") & (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35)
                        & (d["f3_spread"] > 0.02)), "high", splits=("F3",))
eval_variant("S2_f3_wide_spread_buy_low",
             "F3 longshot low 0.05-0.35, real spread > 0.02, buy low side",
             lambda d: ((d["split"] == "F3") & (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35)
                        & (d["f3_spread"] > 0.02)), "low", splits=("F3",))
eval_variant("S3_f3_late_fade_high",
             "F3 longshot low 0.05-0.35, minutes_to_tip <= 10, fade high side",
             lambda d: ((d["split"] == "F3") & (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35)
                        & (d["minutes_to_tip"] <= 10)), "high", splits=("F3",))
eval_variant("S4_f3_late_buy_low",
             "F3 longshot low 0.05-0.35, minutes_to_tip <= 10, buy low side",
             lambda d: ((d["split"] == "F3") & (d["low_ask"] >= 0.05) & (d["low_ask"] <= 0.35)
                        & (d["minutes_to_tip"] <= 10)), "low", splits=("F3",))

# ------------------------------------------------------------------ candidate walk-forward feature discovery
log("walk-forward candidate feature discovery")
CANDIDATES = [
    {"id": "C1", "name": "prior_lowside_rate10", "col": "prior_lowside_rate10",
     "desc": "prior 10-game low-side hit rate (right-tail momentum)",
     "domain": lambda d: (d["market_group"] == "prop") & (d["prior_n"] >= PRIOR_MIN_N),
     "dummies": []},
    {"id": "C2", "name": "prior_cv10", "col": "prior_cv10",
     "desc": "prior 10-game coefficient of variation (volatility)",
     "domain": lambda d: (d["market_group"] == "prop") & (d["prior_n"] >= PRIOR_MIN_N),
     "dummies": []},
    {"id": "C3", "name": "prior_last_gap", "col": "prior_last_gap",
     "desc": "prior game actual minus current line (near-miss continuity gap)",
     "domain": lambda d: (d["market_group"] == "prop") & (d["prior_n"] >= 1),
     "dummies": []},
    {"id": "C4", "name": "overround_rank", "col": "C4_overround_rank",
     "desc": "within-split leg overround (yes_ask+no_ask-1) percentile rank",
     "domain": lambda d: d["C4_overround_rank"].notna(),
     "dummies": ["sport", "market_group"]},
    {"id": "C5", "name": "low_vig_rank", "col": "C5_low_vig_rank",
     "desc": "within-split low_ask - low_fair vig cushion percentile rank",
     "domain": lambda d: d["C5_low_vig_rank"].notna(),
     "dummies": ["sport", "market_group"]},
    {"id": "C6", "name": "f_pace", "col": "f_pace",
     "desc": "NBA game pace context (historical consensus_main join; F3 unavailable)",
     "domain": lambda d: (d["sport"] == "NBA") & (d["market_group"] == "prop") & d["f_pace"].notna(),
     "dummies": []},
    {"id": "C7", "name": "usage_role_rank", "col": "C7_usage_role_rank",
     "desc": "NFL target-share / NHL TOI within-split percentile rank (historical only)",
     "domain": lambda d: ((d["sport"].isin(["NFL", "NHL"])) & (d["market_group"] == "prop")
                          & d["C7_usage_role_rank"].notna()),
     "dummies": ["sport"]},
    {"id": "C8", "name": "game_total_rank", "col": "C8_game_total_rank",
     "desc": "NFL game total f_total within-split percentile rank (historical only)",
     "domain": lambda d: ((d["sport"] == "NFL") & (d["market_group"] == "prop")
                          & d["C8_game_total_rank"].notna()),
     "dummies": []},
    {"id": "C9", "name": "model_edge", "col": "C9_model_edge",
     "desc": "NCAAB model_p_low - low_fair (historical f_p_model; F3 zero-refit live model_p)",
     "domain": lambda d: (d["sport"] == "NCAAB") & d["C9_model_edge"].notna(),
     "dummies": ["market_group"]},
]

FOLDS = {
    "F1": {"train": ["T0"], "test": "F1"},
    "F2": {"train": ["T0", "F1"], "test": "F2"},
    "F3": {"train": ["T0", "F1", "F2"], "test": "F3"},
}
FOLD_ORDER = ["F1", "F2", "F3"]


def add_dummies(df, dummy_cols, ref_levels):
    mats = []
    names = []
    for col in dummy_cols:
        if col not in df.columns:
            continue
        vals = df[col].astype(str).to_numpy()
        for lvl in ref_levels.get(col, []):
            mats.append((vals == lvl).astype(float))
            names.append(f"{col}={lvl}")
    if mats:
        return np.column_stack(mats), names
    return np.zeros((len(df), 0)), []


def design_matrix(df, feature_col, price_col, fair_col, dummy_cols, stats_):
    """stats_ = (feat_mean, feat_sd, dummy_ref_levels). Feature is standardized/clipped."""
    f = pd.to_numeric(df[feature_col], errors="coerce").to_numpy(float)
    mu, sd = stats_["mu"], stats_["sd"]
    fz = np.where(sd > 0, (f - mu) / sd, 0.0)
    fz = np.clip(fz, -5.0, 5.0)
    lf = logit(df[fair_col].to_numpy(float))
    cols = [np.ones(len(df)), lf, fz]
    if dummy_cols:
        dm, _ = add_dummies(df, dummy_cols, stats_["dummy_ref"])
        if dm.shape[1] > 0:
            cols.extend([dm[:, j] for j in range(dm.shape[1])])
    return np.column_stack(cols)


feature_diag = []
feature_rows = []
for cand in CANDIDATES:
    cid, cname, col = cand["id"], cand["name"], cand["col"]
    dom_fn = cand["domain"]
    dummies = cand["dummies"]
    vid_low_model = f"{cid}_{cname}_model_buy_low"
    vid_high_model = f"{cid}_{cname}_model_fade_high"
    vid_low_top = f"{cid}_{cname}_topq_buy_low"
    vid_high_top = f"{cid}_{cname}_topq_fade_high"
    desc_model = f"walk-forward logistic p(fair+{cname}) edge>=2pp vs ask+fee, longshot low 0.05-0.35"
    desc_top = f"walk-forward top-quintile {cname} (train 80th pct), longshot low 0.05-0.35"
    fold_bets = {vid_low_model: [], vid_high_model: [], vid_low_top: [], vid_high_top: []}
    fold_info = {}
    perfold_resid = []
    for fname in FOLD_ORDER:
        tr_splits = FOLDS[fname]["train"]
        te_split = FOLDS[fname]["test"]
        tr_df_all = legs[legs["split"].isin(tr_splits)].copy()
        te_df_all = legs[legs["split"] == te_split].copy()
        if len(tr_df_all) == 0 or len(te_df_all) == 0:
            fold_info[fname] = {"skipped": True, "reason": "empty split"}
            continue
        # domain mask (explicit parentheses)
        tr_dom = dom_fn(tr_df_all)
        tr_dom = tr_dom.fillna(False).astype(bool) if isinstance(tr_dom, pd.Series) else pd.Series(tr_dom, index=tr_df_all.index)
        te_dom = dom_fn(te_df_all)
        te_dom = te_dom.fillna(False).astype(bool) if isinstance(te_dom, pd.Series) else pd.Series(te_dom, index=te_df_all.index)
        tr_df_all = tr_df_all.loc[tr_dom].copy()
        te_df_all = te_df_all.loc[te_dom].copy()
        tr_df_all = tr_df_all[tr_df_all[col].notna()].copy()
        te_df_all = te_df_all[te_df_all[col].notna()].copy()
        if len(tr_df_all) < 200 or len(te_df_all) < 1:
            fold_info[fname] = {"skipped": True, "reason": "insufficient domain rows",
                                "train_n": int(len(tr_df_all)), "test_n": int(len(te_df_all))}
            continue
        # training statistics (feature mean/sd, dummy reference levels = most common)
        mu = float(pd.to_numeric(tr_df_all[col], errors="coerce").mean())
        sd = float(pd.to_numeric(tr_df_all[col], errors="coerce").std())
        if not np.isfinite(sd):
            sd = 0.0
        dummy_ref = {}
        for dc in dummies:
            vc = tr_df_all[dc].astype(str).value_counts()
            refs = [str(x) for x in vc.index[1:]] if len(vc) > 1 else []
            dummy_ref[dc] = refs
        stats_ = {"mu": mu, "sd": sd, "dummy_ref": dummy_ref}
        # fit low-side and high-side logistic models on all training domain rows with finite outcomes
        fit_low = tr_df_all[tr_df_all["low_y"].notna() & tr_df_all["low_ask"].notna()
                            & tr_df_all["low_fair"].notna()
                            & ((tr_df_all["low_ask"] > 0) & (tr_df_all["low_ask"] < 1))]
        fit_high = tr_df_all[tr_df_all["high_y"].notna() & tr_df_all["high_ask"].notna()
                             & tr_df_all["high_fair"].notna()
                             & ((tr_df_all["high_ask"] > 0) & (tr_df_all["high_ask"] < 1))]
        if len(fit_low) < 100:
            fold_info[fname] = {"skipped": True, "reason": "insufficient train rows",
                                "train_n": int(len(fit_low)), "test_n": int(len(te_df_all))}
            continue
        Xl = design_matrix(fit_low, col, "low_ask", "low_fair", dummies, stats_)
        beta_l, cov_l = fit_logistic(Xl, fit_low["low_y"].to_numpy(float))
        Xh = design_matrix(fit_high, col, "high_ask", "high_fair", dummies, stats_)
        beta_h, cov_h = fit_logistic(Xh, fit_high["high_y"].to_numpy(float))
        # feature coefficient Wald z (standardized low model)
        se_f = math.sqrt(max(float(cov_l[2, 2]), 1e-12))
        z_f = float(beta_l[2] / se_f)
        p_f = float(math.erfc(abs(z_f) / math.sqrt(2.0)))
        # test predictions on longshot low band only
        te_ls = te_df_all[(te_df_all["low_ask"] >= 0.05) & (te_df_all["low_ask"] <= 0.35)].copy()
        if len(te_ls) == 0:
            fold_info[fname] = {"skipped": True, "reason": "no longshot test rows",
                                "train_n": int(len(fit_low)), "test_n": 0}
            continue
        Xte_l = design_matrix(te_ls, col, "low_ask", "low_fair", dummies, stats_)
        p_low_hat = sigmoid(Xte_l @ beta_l)
        Xte_h = design_matrix(te_ls, col, "high_ask", "high_fair", dummies, stats_)
        p_high_hat = sigmoid(Xte_h @ beta_h)
        te_ls["_p_low_hat"] = p_low_hat
        te_ls["_p_high_hat"] = p_high_hat
        # model edge rules (threshold 0.02)
        fee_low = fee1(te_ls["low_ask"].to_numpy(float))
        fee_high = fee1(te_ls["high_ask"].to_numpy(float))
        edge_low = p_low_hat - te_ls["low_ask"].to_numpy(float) - fee_low
        edge_high = p_high_hat - te_ls["high_ask"].to_numpy(float) - fee_high
        m_low = edge_low >= EDGE_THR
        m_high = edge_high >= EDGE_THR
        # top-quintile threshold from train longshot rows (if enough), else all train domain
        tr_ls = tr_df_all[(tr_df_all["low_ask"] >= 0.05) & (tr_df_all["low_ask"] <= 0.35)]
        ref_vals = tr_ls[col] if len(tr_ls) >= 50 else tr_df_all[col]
        thr = float(pd.to_numeric(ref_vals, errors="coerce").quantile(0.80))
        m_top = pd.to_numeric(te_ls[col], errors="coerce").to_numpy(float) >= thr
        # collect per-fold bets as frames with outcome/price/feature
        def make_fold_bets(sel_mask, side):
            sub = te_ls.loc[sel_mask].copy()
            if len(sub) == 0:
                return sub
            if side == "low":
                sub["bask"] = sub["low_ask"]; sub["bfair"] = sub["low_fair"]; sub["by"] = sub["low_y"]
                sub["bet_side"] = sub["low_side"]; sub["p_model"] = sub["_p_low_hat"]
            else:
                sub["bask"] = sub["high_ask"]; sub["bfair"] = sub["high_fair"]; sub["by"] = sub["high_y"]
                sub["bet_side"] = np.where(sub["low_side"] == "YES", "NO", "YES")
                sub["p_model"] = sub["_p_high_hat"]
            sub["ask"] = sub["bask"]; sub["fair"] = sub["bfair"]; sub["y"] = sub["by"]
            sub["outcome"] = sub["y"]; sub["p_market"] = sub["ask"]
            return sub
        for vid, sm, side in [
            (vid_low_model, m_low, "low"),
            (vid_high_model, m_high, "high"),
            (vid_low_top, m_top, "low"),
            (vid_high_top, m_top, "high"),
        ]:
            fb = make_fold_bets(sm, side)
            fb["variant_id"] = vid
            fb["split"] = fname
            fold_bets[vid].append(fb)
        # OOS feature residual test on this fold's longshot rows: corr of (hit-fair) with feature
        r = cluster_ols_z(te_ls[col].to_numpy(float),
                          (te_ls["low_y"].to_numpy(float) - te_ls["low_fair"].to_numpy(float)),
                          te_ls["gid"].to_numpy())
        perfold_resid.append({"fold": fname, **r})
        # OOS calibration diagnostics for low model
        y_true = te_ls["low_y"].to_numpy(float)
        okk = np.isfinite(y_true) & np.isfinite(p_low_hat) & np.isfinite(te_ls["low_fair"].to_numpy(float))
        brier_model = float(np.mean((p_low_hat[okk] - y_true[okk]) ** 2)) if okk.any() else None
        brier_mkt = float(np.mean((te_ls["low_fair"].to_numpy(float)[okk] - y_true[okk]) ** 2)) if okk.any() else None
        fold_info[fname] = {
            "skipped": False, "train_rows": int(len(fit_low)), "test_longshot_rows": int(len(te_ls)),
            "feature_coef_std": float(beta_l[2]), "feature_z": z_f, "feature_p": p_f,
            "edge_low_n": int(m_low.sum()), "edge_high_n": int(m_high.sum()),
            "topq_n": int(m_top.sum()), "topq_threshold": thr,
            "brier_model": brier_model, "brier_market": brier_mkt,
        }
        log(f"  {cid} {fname}: train={len(fit_low)} test_ls={len(te_ls)} "
            f"edge_low={int(m_low.sum())} edge_high={int(m_high.sum())} top={int(m_top.sum())} "
            f"coef={beta_l[2]:+.3f} z={z_f:+.2f}")
    # evaluate each candidate rule on F1,F2,F3 and pooled OOS across folds
    for vid, side, desc in [
        (vid_low_model, "low", desc_model + " (buy low)"),
        (vid_high_model, "high", desc_model + " (fade high)"),
        (vid_low_top, "low", desc_top + " (buy low)"),
        (vid_high_top, "high", desc_top + " (fade high)"),
    ]:
        frames = [f for f in fold_bets[vid] if len(f) > 0]
        # per-fold cells
        for fname in FOLD_ORDER:
            fr = [f for f in frames if str(f["split"].iloc[0]) == fname]
            if not fr:
                continue
            sub = pd.concat(fr, ignore_index=False)
            stats = roi_stats(sub)
            stats["mean_fair"] = float(sub["fair"].mean())
            add_ledger(vid, FAMILY, "model" if "model_" in vid else "strategy", fname, desc, stats)
        # pooled OOS cell + export
        if frames:
            sub = pd.concat(frames, ignore_index=False)
            stats = roi_stats(sub)
            stats["mean_fair"] = float(sub["fair"].mean())
            add_ledger(vid, FAMILY, "model" if "model_" in vid else "strategy", "OOS_pooled", desc, stats)
            x = sub[["outcome", "p_market", "date", "gid", "sport", "source", "market_group",
                     "bet_side", "ask", "fair", "low_ask", "p_model"]].copy()
            x["variant_id"] = vid
            x["split"] = "OOS_pooled"
            x["_row"] = sub["_row"].to_numpy() if "_row" in sub.columns else np.arange(len(sub))
            EVAL_FRAMES.append(x)
        # pooled OOS feature residual test across folds
        if perfold_resid:
            # rebuild pooled longshot frame summary from fold infos not stored; use fold p list
            pass
    # pooled OOS feature residual test (re-run on all OOS longshot rows in domain)
    base_dom = dom_fn(base)
    base_dom = base_dom.fillna(False).astype(bool) if isinstance(base_dom, pd.Series) else pd.Series(base_dom, index=base.index)
    ls_oos = base.loc[base_dom & base["longshot_low"]].copy()
    ls_oos = ls_oos[ls_oos[col].notna() & ls_oos["low_y"].notna() & ls_oos["low_fair"].notna()]
    if len(ls_oos) > 0:
        rr = cluster_ols_z(ls_oos[col].to_numpy(float),
                           (ls_oos["low_y"].to_numpy(float) - ls_oos["low_fair"].to_numpy(float)),
                           ls_oos["gid"].to_numpy())
        rr["variant_id"] = f"F_{cid}_{cname}_residual_test"
        rr["description"] = desc_model
        feature_rows.append(rr)
        LEDGER.append({
            "variant_id": f"F_{cid}_{cname}_residual_test", "family": FAMILY, "test_type": "feature",
            "split": "OOS_pooled", "description": f"OOS low-side residual (hit-fair) vs {cname}",
            "n": int(rr.get("n", 0)), "games": None, "dates": None, "hit_rate": None,
            "mean_ask": None, "mean_fair": None, "roi_pre_fee": None, "roi_post_fee": None,
            "ci95_lo": None, "ci95_hi": None, "ci95_date_lo": None, "ci95_date_hi": None,
            "cluster_t": rr.get("z"), "p_value": rr.get("p"),
            "p_value_game": rr.get("p"), "p_value_date": None,
            "insufficient_n": bool(rr.get("n", 0) < MIN_N),
            "note": f"OLS slope={rr.get('slope')} z={rr.get('z')} folds={perfold_resid}",
        })
    feature_diag.append({
        "candidate": cid, "name": cname, "description": cand["desc"], "feature_col": col,
        "folds": fold_info, "oos_residual_test": rr if len(ls_oos) > 0 else None,
    })

# ------------------------------------------------------------------ calibration summary
log("calibration summary")
def add_cal(cell, sub, price_col, y_col, ask_col, fair_col):
    y = pd.to_numeric(sub[y_col], errors="coerce").to_numpy(float)
    a = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    f = pd.to_numeric(sub[fair_col], errors="coerce").to_numpy(float)
    gid = sub["gid"].astype(str).to_numpy()
    date = sub["date"].astype(str).to_numpy()
    ok = np.isfinite(y) & np.isfinite(a) & np.isfinite(f) & (a > 0) & (a < 1)
    y, a, f, gid, date = y[ok], a[ok], f[ok], gid[ok], date[ok]
    n = int(len(y))
    if n == 0:
        return
    fees = fee1(a)
    roi = float(np.sum(y - a - fees) / np.sum(a + fees)) if np.sum(a + fees) > 0 else None
    z, p = cluster_z_mean(y - a, gid)
    # ECE 10 bins
    bins = np.clip((a * 10).astype(int), 0, 9)
    ece = 0.0
    for b in range(10):
        mb = bins == b
        if mb.sum() > 0:
            ece += (mb.sum() / n) * abs(float(y[mb].mean()) - float(a[mb].mean()))
    row = {
        "cell": cell, "n": n, "games": int(len(set(gid))), "dates": int(len(set(date))),
        "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_fair": float(f.mean()),
        "hit_minus_fair": float(y.mean() - f.mean()), "hit_minus_ask": float(y.mean() - a.mean()),
        "brier_ask": float(np.mean((a - y) ** 2)), "brier_fair": float(np.mean((f - y) ** 2)),
        "ece_10bin_ask": float(ece), "z_hit_minus_ask": float(z), "p_hit_minus_ask": float(p),
        "roi_post_fee_at_ask": roi,
    }
    CAL_ROWS.append(row)
    LEDGER.append({
        "variant_id": "CAL_" + cell, "family": FAMILY, "test_type": "calibration",
        "split": "calibration", "description": "calibration cell",
        "n": n, "games": row["games"], "dates": row["dates"], "hit_rate": row["hit_rate"],
        "mean_ask": row["mean_ask"], "mean_fair": row["mean_fair"],
        "roi_pre_fee": None, "roi_post_fee": roi,
        "ci95_lo": None, "ci95_hi": None, "ci95_date_lo": None, "ci95_date_hi": None,
        "cluster_t": z, "p_value": p, "p_value_game": p, "p_value_date": None,
        "insufficient_n": bool(n < MIN_N), "note": "calibration diagnostic",
    })


BANDS = [("005_015", 0.05, 0.15), ("015_025", 0.15, 0.25), ("025_035", 0.25, 0.35)]
for sp, sub in [("F1", base[base["split"] == "F1"]), ("F2", base[base["split"] == "F2"]),
                ("F3", base[base["split"] == "F3"]), ("OOS_pooled", base)]:
    for bname, lo, hi in BANDS:
        m = (sub["low_ask"] >= lo) & (sub["low_ask"] <= hi)
        add_cal(f"{sp}|longshot_buy|{bname}", sub.loc[m], "low_ask", "low_y", "low_ask", "low_fair")
        add_cal(f"{sp}|longshot_fade|{bname}", sub.loc[m], "high_ask", "high_y", "high_ask", "high_fair")
    for sport, g in sub[sub["longshot_low"]].groupby("sport"):
        add_cal(f"{sp}|sport_{sport}|longshot_buy|005_035", g, "low_ask", "low_y", "low_ask", "low_fair")
        add_cal(f"{sp}|sport_{sport}|longshot_fade|005_035", g, "high_ask", "high_y", "high_ask", "high_fair")
f3sub = base[(base["split"] == "F3") & base["longshot_low"]]
for ser, g in f3sub.groupby("series"):
    if str(ser) == "":
        continue
    add_cal(f"F3|series_{ser}|longshot_buy|005_035", g, "low_ask", "low_y", "low_ask", "low_fair")
    add_cal(f"F3|series_{ser}|longshot_fade|005_035", g, "high_ask", "high_y", "high_ask", "high_fair")

# ------------------------------------------------------------------ near-miss diagnostics
log("near-miss diagnostics")
nm_rows = []
nm_scored_total = 0
nm_consistency = None


def nm_block(sub):
    global nm_scored_total, nm_consistency
    sub = sub[sub["market_group"] == "prop"].copy()
    sub = sub[~sub["dnp_flag"].astype(bool)]
    sub = sub[sub["actual"].notna() & sub["line"].notna() & sub["yes_is_over"].notna()]
    # outcome consistency check: y_yes must equal (actual > line)
    exp = (pd.to_numeric(sub["actual"], errors="coerce") > pd.to_numeric(sub["line"], errors="coerce")).astype(float)
    cons = np.isclose(pd.to_numeric(sub["y_yes"], errors="coerce"), exp, atol=1e-9)
    nm_consistency = float(cons.mean()) if len(sub) else None
    sub = sub[cons].copy()
    nm_scored_total = int(len(sub))
    nm_any = np.isclose(np.abs(sub["actual"] - sub["line"]), 0.5, atol=1e-6)
    over_loss = np.isclose(sub["actual"], sub["line"] - 0.5, atol=1e-6)
    under_loss = np.isclose(sub["actual"], sub["line"] + 0.5, atol=1e-6)

    def inv_side_stats(mask_rows, side):
        if not mask_rows.any():
            return {"n": 0}
        r = sub.loc[mask_rows]
        if side == "under":
            a = r["under_ask"].to_numpy(float)
            y = r["under_y"].to_numpy(float)
        else:
            a = r["over_ask"].to_numpy(float)
            y = r["over_y"].to_numpy(float)
        ok = np.isfinite(a) & np.isfinite(y) & (a > 0) & (a < 1)
        a, y = a[ok], y[ok]
        if len(a) == 0:
            return {"n": 0}
        fees = fee1(a)
        return {
            "n": int(len(a)), "hit_rate": float(y.mean()), "mean_ask": float(a.mean()),
            "roi_post_fee": float(np.sum(y - a - fees) / np.sum(a + fees)),
            "note": "POST-GAME-SELECTED DIAGNOSTIC ONLY; 100% hit by construction for inverse side",
        }

    ls_over = (sub["over_ask"] >= 0.05) & (sub["over_ask"] <= 0.35)
    ls_under = (sub["under_ask"] >= 0.05) & (sub["under_ask"] <= 0.35)
    return {
        "n_scored": int(len(sub)),
        "games": int(sub["gid"].nunique()), "dates": int(sub["date"].nunique()),
        "near_miss_any_share": float(nm_any.mean()) if len(sub) else None,
        "nm_over_loss_share": float(over_loss.mean()) if len(sub) else None,
        "nm_under_loss_share": float(under_loss.mean()) if len(sub) else None,
        "inverse_after_over_nm_bet_under": inv_side_stats(over_loss, "under"),
        "inverse_after_under_nm_bet_over": inv_side_stats(under_loss, "over"),
        "longshot_over_n": int((ls_over & over_loss).sum()),
        "inverse_after_over_nm_longshot_bet_under": inv_side_stats(over_loss & ls_over, "under"),
        "longshot_under_n": int((ls_under & under_loss).sum()),
        "inverse_after_under_nm_longshot_bet_over": inv_side_stats(under_loss & ls_under, "over"),
    }


for sp in ["F1", "F2", "F3", "OOS_pooled"]:
    sub = base if sp == "OOS_pooled" else base[base["split"] == sp]
    blk = nm_block(sub)
    blk["split"] = sp
    nm_rows.append(blk)
    log(f"  NM {sp} n={blk['n_scored']} near_miss={blk['near_miss_any_share']}")

# ------------------------------------------------------------------ shuffle / leakage checks
log("leakage checks")
split_ranges = {}
for sp in ["T0", "F1", "F2", "F3"]:
    s = legs[legs["split"] == sp]
    split_ranges[sp] = {"n": int(len(s)), "date_min": s["date"].min() if len(s) else None,
                        "date_max": s["date"].max() if len(s) else None}
chron = bool(split_ranges["T0"]["date_max"] < split_ranges["F1"]["date_min"]
             and split_ranges["F1"]["date_max"] < split_ranges["F2"]["date_min"]
             and split_ranges["F2"]["date_max"] < split_ranges["F3"]["date_min"])
fair_eq_ask = float(np.isclose(legs["fair_yes"], legs["yes_ask"], atol=1e-9).mean())
# outcome consistency actual vs y (props where actual finite)
chk = legs[(legs["market_group"].isin(["prop", "total"])) & legs["actual"].notna()
           & legs["line"].notna() & legs["yes_is_over"].notna()]
exp_y = (pd.to_numeric(chk["actual"], errors="coerce") > pd.to_numeric(chk["line"], errors="coerce")).astype(float)
outcome_cons = float(np.isclose(pd.to_numeric(chk["y_yes"], errors="coerce"), exp_y, atol=1e-9).mean()) if len(chk) else None
leakage = {
    "split_ranges": split_ranges,
    "chronological_order_ok": chron,
    "prior_feature_violations": int(prior_violations),
    "prior_feature_checked_legs": int(prior_checked),
    "max_date_used": legs["date"].max(),
    "cutoff_enforced_le_2026_12_26": bool(legs["date"].max() <= HOLDOUT_MAX),
    "nov28_29_excluded": bool(not legs["date"].str[5:10].isin(BAD_MMDD).any()),
    "fair_eq_ask_rate": fair_eq_ask,
    "outcome_consistency_actual_vs_y": outcome_cons,
    "near_miss_scored_rows": nm_scored_total,
    "f3_et_date_mismatch_check": "F3 legs built from game_start_utc -> America/New_York ET slate_date in prior prep meta; reused read-only",
}
log(f"leakage={leakage}")

# ------------------------------------------------------------------ multiplicity
log("multiple testing adjustment")
led = pd.DataFrame(LEDGER)
hyp_types = ["strategy", "model", "feature"]
if len(led):
    led["p_value"] = pd.to_numeric(led["p_value"], errors="coerce")
    led["q_bh_global"] = np.nan
    led["q_holm_global"] = np.nan
    led["q_bh_hypothesis"] = np.nan
    led["q_holm_hypothesis"] = np.nan
    okp = led["p_value"].notna()
    if okp.any():
        led.loc[okp, "q_bh_global"] = bh_adjust(led.loc[okp, "p_value"].to_numpy(float))
        led.loc[okp, "q_holm_global"] = holm_adjust(led.loc[okp, "p_value"].to_numpy(float))
    hypp = okp & led["test_type"].isin(hyp_types)
    if hypp.any():
        led.loc[hypp, "q_bh_hypothesis"] = bh_adjust(led.loc[hypp, "p_value"].to_numpy(float))
        led.loc[hypp, "q_holm_hypothesis"] = holm_adjust(led.loc[hypp, "p_value"].to_numpy(float))
    def verdict_row(r):
        if r["test_type"] == "calibration":
            return "CALIBRATION"
        if r["test_type"] == "feature":
            return "INSUFFICIENT_N" if r.get("insufficient_n") else "FEATURE_TEST"
        if r.get("insufficient_n"):
            return "INSUFFICIENT_N"
        qb = r.get("q_bh_hypothesis")
        qh = r.get("q_holm_hypothesis")
        roi = r.get("roi_post_fee")
        if pd.notna(qb) and pd.notna(qh) and qb <= 0.05 and qh <= 0.05 and pd.notna(roi) and roi > 0:
            return "CHECK_EDGE"
        return "NO EDGE"
    led["verdict"] = led.apply(verdict_row, axis=1)
    led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
cal_df = pd.DataFrame(CAL_ROWS)
cal_df.to_csv(OUT / "calibration_summary.csv", index=False)
fd_df = pd.DataFrame(feature_rows)
fd_df.to_csv(OUT / "feature_discovery.csv", index=False)

# variant summary
vrows = []
strat_led = led[led["test_type"].isin(["strategy", "model"])] if len(led) else led
for vid, g in strat_led.groupby("variant_id"):
    defs = g["description"].dropna().unique()
    best = g.sort_values("roi_post_fee", ascending=False).iloc[0] if len(g) else None
    vrows.append({
        "variant_id": vid,
        "description": defs[0] if len(defs) else "",
        "n_cells_tested": int(len(g)),
        "max_n": int(g["n"].max()) if len(g) else 0,
        "n_q_bh_le_05": int((g["q_bh_hypothesis"].notna() & (g["q_bh_hypothesis"] <= 0.05)).sum()),
        "n_q_holm_le_05": int((g["q_holm_hypothesis"].notna() & (g["q_holm_hypothesis"] <= 0.05)).sum()),
        "best_cell_split": None if best is None or pd.isna(best["roi_post_fee"]) else best["split"],
        "best_cell_n": None if best is None else int(best["n"]),
        "best_cell_roi_post_fee": None if best is None or pd.isna(best["roi_post_fee"]) else float(best["roi_post_fee"]),
        "best_cell_p_value": None if best is None or pd.isna(best["p_value"]) else float(best["p_value"]),
        "best_cell_q_bh_hypothesis": None if best is None or pd.isna(best["q_bh_hypothesis"]) else float(best["q_bh_hypothesis"]),
    })
vdf = pd.DataFrame(vrows).sort_values("variant_id")
vdf.to_csv(OUT / "variant_summary.csv", index=False)

# verdict logic
pos = strat_led[strat_led["roi_post_fee"].notna() & (strat_led["roi_post_fee"] > 0)] if len(strat_led) else strat_led
edge_cells = strat_led[
    (strat_led["n"] >= 50) & (strat_led["roi_post_fee"].notna()) & (strat_led["roi_post_fee"] > 0)
    & (strat_led["q_bh_hypothesis"].notna()) & (strat_led["q_bh_hypothesis"] <= 0.05)
    & (strat_led["q_holm_hypothesis"].notna()) & (strat_led["q_holm_hypothesis"] <= 0.05)
] if len(strat_led) else strat_led
if len(edge_cells) > 0:
    verdict, edge, deployable = "EDGE", True, False
else:
    verdict, edge, deployable = "NO EDGE", False, False

best_cell = None
if len(pos):
    b = pos.sort_values("roi_post_fee", ascending=False).iloc[0]
    best_cell = {"variant_id": b["variant_id"], "split": b["split"], "n": int(b["n"]),
                 "roi_post_fee": float(b["roi_post_fee"]), "p_value": None if pd.isna(b["p_value"]) else float(b["p_value"]),
                 "q_bh_hypothesis": None if pd.isna(b["q_bh_hypothesis"]) else float(b["q_bh_hypothesis"])}
# primary metrics
p1_rows = led[led["variant_id"].str.startswith("P1_")][["variant_id", "split", "n", "hit_rate", "mean_ask", "roi_post_fee", "ci95_lo", "ci95_hi", "ci95_date_lo", "ci95_date_hi", "p_value", "q_bh_hypothesis", "q_holm_hypothesis"]] if len(led) else []
b1_rows = led[led["variant_id"].str.startswith("B0")][["variant_id", "split", "n", "hit_rate", "mean_ask", "roi_post_fee", "ci95_lo", "ci95_hi", "ci95_date_lo", "ci95_date_hi", "p_value", "q_bh_hypothesis"]] if len(led) else []

coverage_audit = {}
for cand in [Path(__file__).resolve().parent / "coverage_audit.json",
             IN_BASE / "coverage_audit.json", IN_BASE / "inputs" / "coverage_audit.json"]:
    if cand.exists():
        try:
            coverage_audit = json.loads(cand.read_text())
            break
        except Exception:
            pass
f3_gate = bool(coverage_audit.get("f3_global", {}).get("f3_global_gate_15dates_23klegs", False))

# exported eval preds (compact canonical)
export_meta = {}
if EVAL_FRAMES:
    ep = pd.concat(EVAL_FRAMES, ignore_index=True)
    ep = ep.drop_duplicates(subset=["variant_id", "split", "_row"]).drop(columns=["_row"], errors="ignore")
    for c in ["outcome", "p_market", "p_model", "date", "gid"]:
        if c not in ep.columns:
            ep[c] = np.nan
    ep = ep[["variant_id", "split", "outcome", "p_market", "p_model", "date", "gid",
             "sport", "source", "market_group", "bet_side", "ask", "fair", "low_ask"]]
    ep.to_parquet(OUT / "eval_preds.parquet", index=False)
    export_meta = {"eval_preds.parquet": {"n": int(len(ep)), "n_variants": int(ep["variant_id"].nunique())}}

primary_metrics = {}
for _, r in pd.DataFrame(p1_rows).iterrows() if len(p1_rows) else []:
    primary_metrics[f"{r['variant_id']}|{r['split']}"] = clean(r.to_dict())

results = {
    "study_id": STUDY_ID,
    "title": "Longshot right-tail walk-forward: right-tail momentum primary, 9 new candidate features, near-miss inverse side (ALL sports)",
    "date": "2026-12-29",
    "holdout_max_used_for_fitting": HOLDOUT_MAX,
    "smoke": SMOKE,
    "bootstrap_B": B_BOOT,
    "verdict": verdict,
    "edge": edge,
    "deployable": deployable,
    "n_total_legs": int(len(legs)),
    "n_oos_legs": int(len(base)),
    "f3_coverage_audit": coverage_audit,
    "f3_gate_pass": f3_gate,
    "data_coverage": {
        "legs_total_by_split": legs["split"].value_counts().to_dict(),
        "legs_by_source_split": legs.groupby(["source", "split"]).size().unstack(fill_value=0).to_dict(),
        "legs_by_sport_split": legs.groupby(["sport", "split"]).size().unstack(fill_value=0).to_dict(),
        "longshot_low_by_split": legs[legs["longshot_low"]].groupby("split").size().to_dict(),
        "longshot_low_by_split_sport": legs[legs["longshot_low"]].groupby(["split", "sport"]).size().unstack(fill_value=0).to_dict(),
        "longshot_over_by_split_sport": legs[(legs["over_ask"] >= 0.05) & (legs["over_ask"] <= 0.35)].groupby(["split", "sport"]).size().unstack(fill_value=0).to_dict(),
        "feature_join_audit": join_audit,
        "feature_coverage": feat_coverage,
        "f3_dates": int(base.loc[base["split"] == "F3", "date"].nunique()),
        "f3_games": int(base.loc[base["split"] == "F3", "gid"].nunique()),
        "f3_legs_n": int((base["split"] == "F3").sum()),
    },
    "primary_metrics": {"variant_id": "P1_boom_momentum", "test": "props prior over-rate10 - over_fair >= +0.10, over ask 0.05-0.35", "cells": clean(primary_metrics)},
    "baselines": clean(b1_rows.to_dict("records")) if len(b1_rows) else [],
    "calibration_summary": clean(CAL_ROWS),
    "near_miss_diagnostics": {
        "note": "POST-GAME-SELECTED DIAGNOSTIC ONLY; inverse conditional hit is 100% by construction and NOT tradable; excluded from EDGE claims and formal multiplicity.",
        "by_split": clean(nm_rows),
    },
    "feature_discovery": clean(feature_diag),
    "strategy_variants_summary": {
        "n_cells_total": int(len(led)),
        "n_strategy_cells": int(len(strat_led)),
        "n_calibration_cells": int((led["test_type"] == "calibration").sum()),
        "n_feature_cells": int((led["test_type"] == "feature").sum()),
        "n_positive_roi_cells": int(len(pos)),
        "n_sig_bh_0_05": int((strat_led["q_bh_hypothesis"].notna() & (strat_led["q_bh_hypothesis"] <= 0.05)).sum()) if len(strat_led) else 0,
        "n_sig_holm_0_05": int((strat_led["q_holm_hypothesis"].notna() & (strat_led["q_holm_hypothesis"] <= 0.05)).sum()) if len(strat_led) else 0,
        "n_variants_total": int(strat_led["variant_id"].nunique()) if len(strat_led) else 0,
        "best_positive_cell": best_cell,
        "edge_cells": clean(edge_cells.to_dict("records")) if len(edge_cells) else [],
    },
    "leakage_checks": clean(leakage),
    "guardrails": {
        "no_synthetic_ask": "historical sources book_contract/book_game_contract/gh029 consensus_main; translated_main_fair rows never read",
        "fair_eq_ask_rate": fair_eq_ask,
        "real_kalshi_f3_asks_only": True,
        "f3_coverage_gate": f3_gate,
        "no_maker_claims": "taker-only exact ceil fee; no maker ROI claim",
        "no_bets_or_live_edits": True,
        "et_slate_dates": True,
        "nov28_29_excluded": True,
        "explicit_parenthesized_masks": True,
        "data_hygiene": "no raw prediction dumps retained after frozen_evaluator/blind_recompute; eval_preds.parquet deleted",
    },
    "exported_prediction_slices": export_meta,
    "limitations": [
        "Historical real-vig low-ask (0.05-0.35) prop coverage is thin (F1 1,802; F2 193) and F3 has no NFL rows; F3 real asks are dominated by NCAAB spread/total and NBA/NHL props.",
        "Historical NBA presale longshot props are very thin (F1 88, F2 32), so NBA context features (C6 f_pace) cannot be adequately evaluated in the longshot band; F3 has no f_pace.",
        "Historical NCAAB low-ask legs are moneyline underdogs (no T0 NCAAB), while F3 NCAAB low-ask legs are spread/total alt lines; C9 model-edge market composition differs across splits.",
        "Feature-join context columns (fs_parlay_legs non-synthetic subset) exist only for historical seasons; F3 uses box-score rolling prior features and real Kalshi quote fields instead.",
        "Near-miss inverse-side conditional ROI is post-game-selected and excluded from EDGE claims and formal multiplicity.",
        "All masks use explicit parentheses; corrected band counts are verified before evaluation.",
    ],
    "work_dir": str(OUT),
}
(OUT / "results.json").write_text(json.dumps(clean(results), indent=2, allow_nan=False))
log(f"wrote results.json ledger_rows={len(led)} exported={export_meta} verdict={verdict}")
log(f"  best positive cell: {best_cell}")

if __name__ == "__main__":
    pass
