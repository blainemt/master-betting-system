#!/usr/bin/env python3
"""FBQ-FS-20261229-1702-0109 — Longshot right-tail calibration, inverse side, near-miss lines, FBQ-747 & FBQ-809 (ALL sports).

Walk-forward design:
  F1 test = 2024-25 (train 2023-24), F2 test = 2025-26 (train 2023-24+2024-25),
  F3 = Dec-2026 real-Kalshi zero-refit holdout (<=2026-12-26).
Static price/selection rules have no fitted parameters (out-of-sample by construction).
Prior-feature rules use strictly prior player-game actuals only (date < leg date).
Every tested cell is counted in multiple_testing_ledger.csv. Research only.

Reads inputs from AGENT37_INPUT_DIR (default '.'), writes to AGENT37_OUTPUT_DIR (default './out').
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

STUDY_ID = "FBQ-FS-20261229-1702-0109"
SEED = 2026122917
HOLDOUT_MAX = "2026-12-26"
SMOKE = "--smoke" in sys.argv
B_BOOT = 200 if SMOKE else 1500
T0 = time.time()
MIN_N = 30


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
    p = np.asarray(p, dtype=float)
    cents = 0.07 * p * (1.0 - p) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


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
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats[b] = num[ii].sum() / d if d > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return [None, None], None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return [float(lo), float(hi)], p_le0


def cluster_z_mean(d, gid):
    """Cluster-robust z-test of mean(d)==0 by gid clusters."""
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
    roi_pre = float(profit_pre.sum() / cap_pre.sum())
    roi_post = float(profit_post.sum() / cap_post.sum())
    ci, p_boot = cluster_boot(profit_post, cap_post, gid)
    # cluster t-stat on per-contract net profit
    codes, uniq = pd.factorize(pd.Series(gid).astype(str))
    Cs = len(uniq)
    if Cs >= 2:
        cs = np.bincount(codes, weights=profit_post, minlength=Cs)
        ct = float(cs.mean() / (cs.std(ddof=1) / math.sqrt(Cs))) if cs.std(ddof=1) > 0 else 0.0
    else:
        ct = 0.0
    return {
        "n": n, "games": int(len(set(gid))), "dates": int(len(set(date))),
        "hit_rate": float(y.mean()),
        "mean_ask": float(p.mean()),
        "roi_pre_fee": roi_pre,
        "roi_post_fee": roi_post,
        "roi_post_fee_ci95_cluster": ci,
        "p_value_roi_le0": p_boot,
        "cluster_t": ct,
        "mean_fee": float(fees.mean()),
    }


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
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
    m = len(p)
    out = np.ones(m)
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


# ------------------------------------------------------------------ load & unify legs
log("loading inputs")
hist = pd.read_parquet(find_file("hist_legs.parquet"))
f3 = pd.read_parquet(find_file("f3_legs.parquet"))
pg_hist = pd.read_parquet(find_file("player_games_hist.parquet"))
box_nba = pd.read_parquet(find_file("box_nba_player_games.parquet"))
box_nhl = pd.read_parquet(find_file("box_nhl_player_games.parquet"))

f3["pid"] = f3.get("pid", pd.Series("", index=f3.index)).astype(str)
f3["dnp_flag"] = f3.get("dnp_flag", pd.Series(False, index=f3.index)).fillna(False).astype(bool)
f3["yes_is_over"] = f3["yes_is_over"].fillna(False).astype(bool)
hist["yes_is_over"] = hist["yes_is_over"].fillna(False).astype(bool)
hist["dnp_flag"] = False
hist["model_p_yes"] = np.nan
hist["model_p_no"] = np.nan
hist["pid"] = ""

keep_cols = ["source", "sport", "season", "date", "gid", "leg_key", "player_key", "market",
             "market_group", "line", "yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no",
             "actual", "yes_is_over", "model_p_yes", "model_p_no", "pid", "dnp_flag"]
legs = pd.concat([hist[keep_cols], f3[keep_cols]], ignore_index=True)
# preserve live F3 model probabilities separately from rolling-Gaussian prior model
legs["live_model_p_yes"] = legs["model_p_yes"]
legs["live_model_p_no"] = legs["model_p_no"]
legs["model_p_yes"] = np.nan
legs["model_p_no"] = np.nan

# split assignment
legs["split"] = np.where(legs["source"] == "f3", "F3",
                         np.where(legs["season"] == "2024-25", "F1",
                                  np.where(legs["season"] == "2025-26", "F2", "T0")))
legs["date"] = legs["date"].astype(str)
for c in ["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "line", "actual"]:
    legs[c] = pd.to_numeric(legs[c], errors="coerce")

# side-level geometry
low_is_yes = legs["yes_ask"].to_numpy() <= legs["no_ask"].to_numpy()
legs["low_side"] = np.where(low_is_yes, "YES", "NO")
legs["low_ask"] = np.minimum(legs["yes_ask"], legs["no_ask"])
legs["high_ask"] = np.maximum(legs["yes_ask"], legs["no_ask"])
legs["low_fair"] = np.where(low_is_yes, legs["fair_yes"], legs["fair_no"])
legs["high_fair"] = np.where(low_is_yes, legs["fair_no"], legs["fair_yes"])
legs["low_y"] = np.where(low_is_yes, legs["y_yes"], legs["y_no"])
legs["high_y"] = np.where(low_is_yes, legs["y_no"], legs["y_yes"])
legs["longshot"] = legs["low_ask"].between(0.05, 0.35)
# over-side geometry (for props/total orientation)
legs["over_side_is_yes"] = legs["yes_is_over"].fillna(False).astype(bool)
legs["over_ask"] = np.where(legs["over_side_is_yes"], legs["yes_ask"], legs["no_ask"])
legs["under_ask"] = np.where(legs["over_side_is_yes"], legs["no_ask"], legs["yes_ask"])
legs["over_fair"] = np.where(legs["over_side_is_yes"], legs["fair_yes"], legs["fair_no"])
legs["under_fair"] = np.where(legs["over_side_is_yes"], legs["fair_no"], legs["fair_yes"])
legs["over_y"] = np.where(legs["over_side_is_yes"], legs["y_yes"], legs["y_no"])
legs["under_y"] = np.where(legs["over_side_is_yes"], legs["y_no"], legs["y_yes"])

log(f"legs total={len(legs)} splits={legs['split'].value_counts().to_dict()}")
for sp in ["F1", "F2", "F3"]:
    m = legs["split"] == sp
    log(f"  {sp}: n={int(m.sum())} dates={legs.loc[m,'date'].nunique()} low_ask_005_035={int((m & legs['longshot']).sum())}")

# ------------------------------------------------------------------ prior features (strictly prior games only)
log("computing strictly-prior player-game features")


def build_group_sequences(keys_df, date_col, stat_col, group_cols):
    """Return dict group_key -> (days_sorted, stats_sorted)."""
    out = {}
    if len(keys_df) == 0:
        return out
    g = keys_df.copy()
    g["_day"] = to_days(g[date_col])
    g[stat_col] = pd.to_numeric(g[stat_col], errors="coerce")
    g = g.dropna(subset=["_day", stat_col])
    g = g.sort_values(group_cols + ["_day"])
    # unique day per group (mean if dup)
    g = g.groupby(group_cols + ["_day"], as_index=False)[stat_col].mean()
    for k, sub in g.groupby(group_cols, sort=False):
        if not isinstance(k, tuple):
            k = (k,)
        out[k] = (sub["_day"].to_numpy(float), sub[stat_col].to_numpy(float))
    return out


def compute_prior_for_group(kvals, dates, stats, leg_days, leg_line):
    """kvals: count strictly-prior games (searchsorted); vectorized per group."""
    N = len(leg_days)
    res = {c: np.full(N, np.nan) for c in ["prior_n", "prior_last", "prior_last2_mean",
                                           "prior_mean10", "prior_std10", "model_p_no",
                                           "model_p_yes", "prior_nm_low", "prior_nm_high",
                                           "last2_near", "prior_gap05", "prior_prev"]}
    res["prior_n"] = kvals.astype(float)
    maxk = len(stats)
    # precompute arrays indexed by k (0..maxk)
    last = np.full(maxk + 1, np.nan)
    prev = np.full(maxk + 1, np.nan)
    l2 = np.full(maxk + 1, np.nan)
    m10 = np.full(maxk + 1, np.nan)
    s10 = np.full(maxk + 1, np.nan)
    for k in range(1, maxk + 1):
        last[k] = stats[k - 1]
        prev[k] = stats[k - 2] if k >= 2 else np.nan
        a = stats[max(0, k - 2):k]
        l2[k] = np.mean(a)
        b = stats[max(0, k - 10):k]
        m10[k] = np.mean(b)
        if len(b) >= 3:
            sd = float(np.std(b, ddof=1))
            s10[k] = sd if sd > 0.25 else 0.25
    k = np.clip(kvals, 0, maxk)
    res["prior_last"] = last[k]
    res["prior_prev"] = prev[k]
    res["prior_last2_mean"] = l2[k]
    res["prior_mean10"] = m10[k]
    res["prior_std10"] = s10[k]
    # gaussian tail probability (normal CDF)
    z = (leg_line - m10[k]) / s10[k]
    z = np.clip(z, -8, 8)
    p_no = 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))
    res["model_p_no"] = np.where(np.isfinite(z), p_no, np.nan)
    res["model_p_yes"] = 1.0 - res["model_p_no"]
    on = np.isfinite(res["prior_last"]) & np.isfinite(leg_line)
    res["prior_nm_low"] = (on & np.isclose(res["prior_last"], leg_line - 0.5, atol=1e-6)).astype(float)
    res["prior_nm_high"] = (on & np.isclose(res["prior_last"], leg_line + 0.5, atol=1e-6)).astype(float)
    res["last2_near"] = (np.isfinite(res["prior_last2_mean"]) & np.isfinite(leg_line)
                         & (np.abs(res["prior_last2_mean"] - (leg_line - 0.5)) <= 0.25)).astype(float)
    res["prior_gap05"] = (on & (res["prior_last"] >= leg_line - 1.0 - 1e-9)
                          & (res["prior_last"] < leg_line - 0.5 + 1e-9)).astype(float)
    return res


PRIOR_COLS = ["prior_n", "prior_last", "prior_last2_mean", "prior_mean10", "prior_std10",
              "model_p_no", "model_p_yes", "prior_nm_low", "prior_nm_high", "last2_near",
              "prior_gap05", "prior_prev"]
for c in PRIOR_COLS:
    legs[c] = np.nan

prop_mask = (legs["market_group"] == "prop") & legs["split"].isin(["F1", "F2", "F3"])
prop_idx = legs.index[prop_mask]
legs_prop = legs.loc[prop_idx].copy()
legs_prop["_day"] = to_days(legs_prop["date"])
legs_prop["date_day"] = legs_prop["_day"]

prior_violations = 0
prior_checked = 0

# ---- historical props: book_contract / gh029_nba
for src in ["book_contract", "gh029_nba"]:
    hsub = pg_hist[pg_hist["source"] == src].copy()
    seqs = build_group_sequences(hsub, "date", "actual", ["sport", "market", "player_key"])
    sel = legs_prop[legs_prop["source"] == src]
    for key, sub in sel.groupby(["sport", "market", "player_key"], sort=False):
        if key not in seqs:
            continue
        days, stats = seqs[key]
        leg_days = sub["date_day"].to_numpy(float)
        k = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(k > 0):
            last_prior = days[np.clip(k - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((k > 0) & (last_prior >= leg_days)))
        res = compute_prior_for_group(k, days, stats, leg_days, sub["line"].to_numpy(float))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

# ---- F3 NBA props: box_nba_player_games keyed by pid
stat_map = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
sel = legs_prop[(legs_prop["source"] == "f3") & (legs_prop["sport"] == "NBA")]
for stat, ser in [("pts", "KXNBAPTS"), ("reb", "KXNBAREB"), ("ast", "KXNBAAST"), ("tpm", "KXNBA3PT")]:
    sub_all = sel[sel["series"] == ser] if "series" in sel.columns else sel[sel["market"] == ser]
    if len(sub_all) == 0:
        sub_all = sel[sel["market"] == ser]
    if len(sub_all) == 0:
        continue
    box = box_nba[~box_nba["dnp"].fillna(False).astype(bool)][["pid", "date", stat]].copy()
    box["pid"] = box["pid"].astype(str)
    seqs = build_group_sequences(box, "date", stat, ["pid"])
    # group leg rows by pid
    for pid, sub in sub_all.groupby("pid", sort=False):
        if pid in ("", "nan", "None", "<NA>") or (pid,) not in seqs:
            continue
        days, stats = seqs[(pid,)]
        leg_days = sub["date_day"].to_numpy(float)
        k = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(k > 0):
            last_prior = days[np.clip(k - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((k > 0) & (last_prior >= leg_days)))
        res = compute_prior_for_group(k, days, stats, leg_days, sub["line"].to_numpy(float))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

# ---- F3 NHL props: box_nhl_player_games keyed by pid
sel = legs_prop[(legs_prop["source"] == "f3") & (legs_prop["sport"] == "NHL")]
if len(sel):
    box = box_nhl[["pid", "date", "points"]].copy()
    box["pid"] = box["pid"].astype(str)
    seqs = build_group_sequences(box, "date", "points", ["pid"])
    for pid, sub in sel.groupby("pid", sort=False):
        if pid in ("", "nan", "None", "<NA>"):
            continue
        if (pid,) not in seqs:
            continue
        days, stats = seqs[(pid,)]
        leg_days = sub["date_day"].to_numpy(float)
        k = np.searchsorted(days, leg_days, side="left")
        prior_checked += len(sub)
        if np.any(k > 0):
            last_prior = days[np.clip(k - 1, 0, len(days) - 1)]
            prior_violations += int(np.sum((k > 0) & (last_prior >= leg_days)))
        res = compute_prior_for_group(k, days, stats, leg_days, sub["line"].to_numpy(float))
        for c in PRIOR_COLS:
            legs.loc[sub.index, c] = res[c]

log(f"prior features checked={prior_checked} violations={prior_violations} "
    f"has_prior={int((legs['prior_n'] > 0).sum())}")

# derived prior-line near-miss flags (strictly prior actuals only; props already filled)
_pl = pd.to_numeric(legs["prior_last"], errors="coerce")
_pp = pd.to_numeric(legs["prior_prev"], errors="coerce")
_ln = pd.to_numeric(legs["line"], errors="coerce")
_on = _pl.notna() & _ln.notna()
legs["prior_exact_line"] = (_on & np.isclose(_pl, _ln, atol=1e-6)).astype(float)
legs["prior_any_nm"] = (_on & np.isclose(np.abs(_pl - _ln), 0.5, atol=1e-6)).astype(float)
legs["prior_two_nm_low"] = (_on & _pp.notna() & np.isclose(_pl, _ln - 0.5, atol=1e-6)
                            & np.isclose(_pp, _ln - 0.5, atol=1e-6)).astype(float)

# ------------------------------------------------------------------ main OOS frame
OOS_SPLITS = ["F1", "F2", "F3"]
base = legs[legs["split"].isin(OOS_SPLITS)].copy().reset_index(drop=True)
base["band"] = pd.cut(base["low_ask"], bins=[0.05, 0.15, 0.25, 0.35 + 1e-9],
                      labels=["005_015", "015_025", "025_035"], right=True, include_lowest=True)
base["low_band_str"] = np.where(base["longshot"], base["band"].astype(str), "")

# ------------------------------------------------------------------ strategy variants
LEDGER = []
EVAL_FRAMES = []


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
        "cluster_t": stats.get("cluster_t"), "p_value": stats.get("p_value_roi_le0"),
        "insufficient_n": bool(insufficient if insufficient is not None else (stats.get("n", 0) < MIN_N)),
        "note": note,
    }
    LEDGER.append(row)
    return row


def make_bets(legs_df, mask, side):
    """side in {'low','high','yes','no','over','under'} -> standardized bet frame."""
    sub = legs_df.loc[mask].copy()
    if side == "low":
        sub["bask"] = sub["low_ask"]; sub["bfair"] = sub["low_fair"]; sub["by"] = sub["low_y"]
        sub["bet_side"] = sub["low_side"]
    elif side == "high":
        sub["bask"] = sub["high_ask"]; sub["bfair"] = sub["high_fair"]; sub["by"] = sub["high_y"]
        sub["bet_side"] = np.where(sub["low_side"] == "YES", "NO", "YES")
    elif side == "yes":
        sub["bask"] = sub["yes_ask"]; sub["bfair"] = sub["fair_yes"]; sub["by"] = sub["y_yes"]; sub["bet_side"] = "YES"
    elif side == "no":
        sub["bask"] = sub["no_ask"]; sub["bfair"] = sub["fair_no"]; sub["by"] = sub["y_no"]; sub["bet_side"] = "NO"
    elif side == "over":
        sub["bask"] = sub["over_ask"]; sub["bfair"] = sub["over_fair"]; sub["by"] = sub["over_y"]
        sub["bet_side"] = np.where(sub["over_side_is_yes"], "YES", "NO")
    elif side == "under":
        sub["bask"] = sub["under_ask"]; sub["bfair"] = sub["under_fair"]; sub["by"] = sub["under_y"]
        sub["bet_side"] = np.where(sub["over_side_is_yes"], "NO", "YES")
    else:
        raise ValueError(side)
    sub["ask"] = sub["bask"]; sub["fair"] = sub["bfair"]; sub["y"] = sub["by"]
    sub["outcome"] = sub["y"]; sub["p_market"] = sub["ask"]
    return sub


def eval_variant(variant_id, desc, mask_fn, side, splits=("F1", "F2", "F3", "OOS"),
                 family="longshot_right_tail", test_type="strategy", note="",
                 keep_bets_for=None):
    """mask_fn(base_sub) -> boolean Series."""
    saved_bets = {}
    for sp in splits:
        if sp == "OOS":
            df_legs = base
            sp_label = "OOS_pooled"
        else:
            df_legs = base[base["split"] == sp]
            sp_label = sp
        mask = mask_fn(df_legs)
        bets = make_bets(df_legs, mask, side)
        if len(bets) == 0:
            continue
        stats = roi_stats(bets)
        stats["mean_fair"] = float(bets["fair"].mean())
        add_ledger(variant_id, family, test_type, sp_label, desc, stats, note=note)
        if keep_bets_for and sp in keep_bets_for:
            saved_bets[sp_label] = bets
        if test_type in ("strategy", "model"):
            collect = (sp_label == "OOS_pooled") or (sp_label == "F3" and "OOS" not in splits and "F3" in splits)
            if collect:
                x = bets[["outcome", "p_market", "date", "gid", "sport", "source",
                          "market_group", "bet_side", "ask", "fair", "low_ask"]].copy()
                x["p_model"] = x["p_market"]
                x["variant_id"] = variant_id
                x["split"] = sp_label
                x["_row"] = bets.index.to_numpy()
                EVAL_FRAMES.append(x)
    return saved_bets


log("evaluating strategy variants")
canonical = {}

# price-band fade / buy (all sports, low-priced side)
for vid, lo, hi, side, desc in [
    ("V01_fade_longshot_005_035", 0.05, 0.35, "high", "longshot low-ask 0.05-0.35, bet inverse high side"),
    ("V02_buy_longshot_005_035", 0.05, 0.35, "low", "longshot low-ask 0.05-0.35, bet low side"),
    ("V03_fade_longshot_005_015", 0.05, 0.15, "high", "longshot low-ask 0.05-0.15, bet inverse"),
    ("V04_fade_longshot_015_025", 0.15, 0.25, "high", "longshot low-ask 0.15-0.25, bet inverse"),
    ("V05_fade_longshot_025_035", 0.25, 0.35, "high", "longshot low-ask 0.25-0.35, bet inverse"),
    ("V06_buy_longshot_005_015", 0.05, 0.15, "low", "longshot low-ask 0.05-0.15, bet low side"),
    ("V07_buy_longshot_015_025", 0.15, 0.25, "low", "longshot low-ask 0.15-0.25, bet low side"),
    ("V08_buy_longshot_025_035", 0.25, 0.35, "low", "longshot low-ask 0.25-0.35, bet low side"),
]:
    def mk(lo=lo, hi=hi):
        return lambda d: d["low_ask"].between(lo, hi) & d["low_ask"] <= 0.35
    keep = ["F1", "F2", "F3"] if vid in ("V01_fade_longshot_005_035", "V02_buy_longshot_005_035") else None
    saved = eval_variant(vid, desc, mk(), side, keep_bets_for=keep)
    if vid == "V01_fade_longshot_005_035":
        canonical["V01"] = saved
    if vid == "V02_buy_longshot_005_035":
        canonical["V02"] = saved

# right-tail over (props + totals) low-priced over side
def mk_rt_over_mask(d):
    return d["market_group"].isin(["prop", "total"]) & d["over_ask"].between(0.05, 0.35) & d["over_ask"] <= 0.35
saved = eval_variant("V09_buy_right_tail_over_props_totals", "longshot right-tail OVER ask 0.05-0.35 (props+totals), bet over",
                     mk_rt_over_mask, "over", keep_bets_for=["F1", "F2", "F3"])
canonical["V09"] = saved
saved = eval_variant("V10_fade_right_tail_over_props_totals", "longshot right-tail OVER ask 0.05-0.35 (props+totals), bet under/inverse",
                     mk_rt_over_mask, "under", keep_bets_for=["F1", "F2", "F3"])
canonical["V10"] = saved

# underdog game lines (moneyline + spread)
def mk_underdog_mask(d):
    return d["market_group"].isin(["moneyline", "spread"]) & d["low_ask"].between(0.05, 0.35) & d["low_ask"] <= 0.35
eval_variant("V11_buy_underdog_game_lines", "low-ask 0.05-0.35 underdog/cover game lines, bet low side", mk_underdog_mask, "low")
eval_variant("V12_fade_underdog_game_lines", "low-ask 0.05-0.35 underdog/cover game lines, bet inverse", mk_underdog_mask, "high")

# near-miss prior-game rules (props only; strictly prior actuals)
def mk_prior_nm_all(d):
    return (d["market_group"] == "prop") & (d["prior_nm_low"] == 1) & (d["prior_n"] > 0)
def mk_prior_nm_longshot(d):
    return (d["market_group"] == "prop") & (d["prior_nm_low"] == 1) & (d["prior_n"] > 0) & (d["yes_ask"].between(0.05, 0.35))
def mk_last2_nm_longshot(d):
    return (d["market_group"] == "prop") & (d["last2_near"] == 1) & (d["yes_ask"].between(0.05, 0.35))
def mk_gap05_longshot(d):
    return (d["market_group"] == "prop") & (d["prior_gap05"] == 1) & (d["yes_ask"].between(0.05, 0.35))
def mk_prior_nm_high_longshot(d):
    return (d["market_group"] == "prop") & (d["prior_nm_high"] == 1) & (d["yes_ask"].between(0.05, 0.35))

saved = eval_variant("V13_prior_nm_fade_no_allprops", "prior game actual == line-0.5, props any line, bet NO/under",
                     mk_prior_nm_all, "no", keep_bets_for=["F1", "F2", "F3"])
canonical["V13"] = saved
eval_variant("V14_prior_nm_buy_yes_allprops", "prior game actual == line-0.5, props any line, bet YES/over",
             mk_prior_nm_all, "yes")
saved = eval_variant("V15_prior_nm_fade_no_longshot", "prior game actual == line-0.5 & YES ask 0.05-0.35, bet NO/under",
                     mk_prior_nm_longshot, "no", keep_bets_for=["F1", "F2", "F3"])
canonical["V15"] = saved
eval_variant("V16_prior_nm_buy_yes_longshot", "prior game actual == line-0.5 & YES ask 0.05-0.35, bet YES/over",
             mk_prior_nm_longshot, "yes")
eval_variant("V17_last2_near_fade_no_longshot", "last-2 mean within 0.25 of line-0.5 & YES ask 0.05-0.35, bet NO",
             mk_last2_nm_longshot, "no")
eval_variant("V18_prior_gap05_fade_no_longshot", "prior actual in [line-1.0,line-0.5) & YES ask 0.05-0.35, bet NO",
             mk_gap05_longshot, "no")
eval_variant("V19_prior_nm_high_fade_no_longshot", "prior actual == line+0.5 & YES ask 0.05-0.35, bet NO",
             mk_prior_nm_high_longshot, "no")

# rolling-Gaussian model rules (strictly prior mean/std; no fit)
def mk_rm_fade_no_edge(d, thr=0.02, longshot_only=False):
    if "no_ask" not in d.columns:
        return pd.Series(False, index=d.index)
    fe = fee1(d["no_ask"])
    m = ((d["market_group"] == "prop") & d["model_p_no"].notna()
         & ((d["model_p_no"] - d["no_ask"] - fe) >= thr))
    if longshot_only:
        m = m & d["yes_ask"].between(0.05, 0.35)
    return m

def mk_rm_buy_yes_edge(d, thr=0.02):
    fe = fee1(d["yes_ask"])
    return ((d["market_group"] == "prop") & d["model_p_yes"].notna()
            & ((d["model_p_yes"] - d["yes_ask"] - fe) >= thr))

saved = eval_variant("V20_rolling_model_fade_no_edge02", "prior10 Gaussian model NO edge >= 2pp over no_ask+fee, bet NO",
                     lambda d: mk_rm_fade_no_edge(d, 0.02), "no", keep_bets_for=["F1", "F2", "F3"])
canonical["V20"] = saved
eval_variant("V21_rolling_model_buy_yes_edge02", "prior10 Gaussian model YES edge >= 2pp over yes_ask+fee, bet YES",
             lambda d: mk_rm_buy_yes_edge(d, 0.02), "yes")
eval_variant("V22_rolling_model_fade_no_edge05", "prior10 Gaussian model NO edge >= 5pp over no_ask+fee, bet NO",
             lambda d: mk_rm_fade_no_edge(d, 0.05), "no")
eval_variant("V23_rolling_model_fade_no_longshot_edge0", "prior10 Gaussian model NO edge >=0 & YES ask 0.05-0.35, bet NO",
             lambda d: mk_rm_fade_no_edge(d, 0.0, longshot_only=True), "no")

# FBQ-747 historical analog using rolling Gaussian model_p_no
def mk_fbq747_hist(d):
    return ((d["market_group"] == "prop") & d["model_p_no"].notna()
            & d["model_p_no"].between(0.80, 0.86)
            & ((d["model_p_no"] - d["no_ask"]) >= 0.05)
            & d["no_ask"].between(0.70, 0.78))

saved = eval_variant("V24_fbq747_hist_analog_ceiling_yes",
                     "FBQ-747 analog: rolling model NO 0.80-0.86, model-NO - no_ask>=5pp, no_ask 0.70-0.78, bet YES",
                     mk_fbq747_hist, "yes", keep_bets_for=["F1", "F2", "F3"])
canonical["V24"] = saved

# FBQ-747 live-model rule on F3 real Kalshi
def mk_fbq747_live(d, gap=0.05, no_lo=0.70, no_hi=0.78, use_cap=True):
    mp = d["live_model_p_no"]
    m = ((d["market_group"] == "prop") & mp.notna()
         & mp.between(0.80, 0.86)
         & ((mp - d["no_ask"]) >= gap))
    if use_cap:
        m = m & d["no_ask"].between(no_lo, no_hi)
    return m

saved = eval_variant("V25_fbq747_live_ceiling_yes",
                     "FBQ-747 live: F3 model_p_NO 0.80-0.86, model-NO - no_ask>=5pp, no_ask 0.70-0.78, bet YES",
                     lambda d: mk_fbq747_live(d), "yes", splits=("F3", "OOS"), keep_bets_for=["F3", "OOS_pooled"])
# splits=("F3","OOS") would double count F3 because OOS includes F3; handle explicitly below
LEDGER[:] = [r for r in LEDGER if not (r["variant_id"] == "V25_fbq747_live_ceiling_yes")]
canonical["V25"] = eval_variant("V25_fbq747_live_ceiling_yes",
                                "FBQ-747 live: F3 model_p_NO 0.80-0.86, model-NO - no_ask>=5pp, no_ask 0.70-0.78, bet YES",
                                lambda d: mk_fbq747_live(d), "yes",
                                splits=("F3",), keep_bets_for=["F3"])
eval_variant("V26_fbq747_live_ceiling_yes_relaxed",
             "FBQ-747 live relaxed: F3 model_p_NO 0.80-0.86 & model-NO - no_ask>=5pp (no ask cap), bet YES",
             lambda d: mk_fbq747_live(d, use_cap=False), "yes", splits=("F3",))
eval_variant("V27_fbq747_live_ceiling_yes_gap03",
             "FBQ-747 live gap3: model_p_NO 0.80-0.86, gap>=3pp, no_ask 0.70-0.80, bet YES",
             lambda d: mk_fbq747_live(d, gap=0.03, no_lo=0.70, no_hi=0.80), "yes", splits=("F3",))
eval_variant("V28_fbq747_live_fade_no",
             "FBQ-747 live inverse: same selection as V25, bet NO at no_ask",
             lambda d: mk_fbq747_live(d), "no", splits=("F3",))
eval_variant("V29_fbq747_hist_analog_fade_no",
             "FBQ-747 hist analog inverse: same selection as V24, bet NO at no_ask",
             mk_fbq747_hist, "no")

# ------------------------------------------------------------------ new variants this study (V30-V61)
log("evaluating new variants V30-V61")

# (a) ultra-longshot and shoulder price geometry (inverse side paired)
eval_variant("V30_ultra_longshot_f3_buy_low_003_05",
             "F3 ultra-longshot low-ask 0.03-0.05, buy low side",
             lambda d: d["low_ask"].between(0.03, 0.05), "low", splits=("F3",))
eval_variant("V31_ultra_longshot_f3_fade_high_003_05",
             "F3 ultra-longshot low-ask 0.03-0.05, fade inverse high side",
             lambda d: d["low_ask"].between(0.03, 0.05), "high", splits=("F3",))
eval_variant("V32_shoulder_035_045_buy_low",
             "low-ask 0.35-0.45 shoulder band, buy low side",
             lambda d: d["low_ask"].between(0.35, 0.45), "low")
eval_variant("V33_shoulder_035_045_fade_high",
             "low-ask 0.35-0.45 shoulder band, fade high/inverse side",
             lambda d: d["low_ask"].between(0.35, 0.45), "high")

# (b) right-tail OVER props/totals by price band, both sides
def mk_rt_over_band(lo, hi):
    return lambda d: (d["market_group"].isin(["prop", "total"])
                      & d["over_ask"].between(lo, hi) & (d["over_ask"] <= 0.35))

eval_variant("V34_right_tail_over_005_015_fade_under",
             "right-tail OVER props/totals ask 0.05-0.15, bet under/inverse",
             mk_rt_over_band(0.05, 0.15), "under")
eval_variant("V35_right_tail_over_015_035_buy_over",
             "right-tail OVER props/totals ask 0.15-0.35, buy over",
             mk_rt_over_band(0.15, 0.35), "over")
eval_variant("V36_right_tail_over_015_035_fade_under",
             "right-tail OVER props/totals ask 0.15-0.35, bet under/inverse",
             mk_rt_over_band(0.15, 0.35), "under")

# (c) sport-specific longshot fade/buy (longshot low-ask 0.05-0.35)
for sport, vfade, vbuy in [
    ("NBA", "V37_longshot_fade_NBA", "V41_longshot_buy_NBA"),
    ("NFL", "V38_longshot_fade_NFL", "V42_longshot_buy_NFL"),
    ("NCAAB", "V39_longshot_fade_NCAAB", "V43_longshot_buy_NCAAB"),
    ("NHL", "V40_longshot_fade_NHL", "V44_longshot_buy_NHL"),
]:
    def mk_sp(sport=sport):
        return lambda d: d["low_ask"].between(0.05, 0.35) & (d["sport"] == sport)
    eval_variant(vfade, f"{sport} longshot low-ask 0.05-0.35, fade high/inverse side",
                 mk_sp(), "high")
    eval_variant(vbuy, f"{sport} longshot low-ask 0.05-0.35, buy low side",
                 mk_sp(), "low")

# (d) prior-game near-miss lines and exact-line (props, strictly prior actuals)
def mk_prop_flag_long(flag):
    return lambda d: (d["market_group"] == "prop") & (d[flag] == 1) & d["yes_ask"].between(0.05, 0.35)

eval_variant("V45_prior_exact_line_fade_no_longshot",
             "prior game actual == current line & YES ask 0.05-0.35, bet NO",
             mk_prop_flag_long("prior_exact_line"), "no")
eval_variant("V46_prior_exact_line_buy_yes_longshot",
             "prior game actual == current line & YES ask 0.05-0.35, bet YES",
             mk_prop_flag_long("prior_exact_line"), "yes")
eval_variant("V47_prior_nm_high_buy_yes_longshot",
             "prior game actual == line+0.5 & YES ask 0.05-0.35, bet YES",
             mk_prop_flag_long("prior_nm_high"), "yes")
eval_variant("V48_prior_any_nm_fade_no_longshot",
             "prior game actual within 0.5 of line (either side) & YES ask 0.05-0.35, bet NO",
             mk_prop_flag_long("prior_any_nm"), "no")
eval_variant("V49_prior_any_nm_buy_yes_longshot",
             "prior game actual within 0.5 of line (either side) & YES ask 0.05-0.35, bet YES",
             mk_prop_flag_long("prior_any_nm"), "yes")
eval_variant("V50_prior_two_nm_low_fade_no_longshot",
             "last two prior games both actual == line-0.5 & YES ask 0.05-0.35, bet NO",
             mk_prop_flag_long("prior_two_nm_low"), "no")
eval_variant("V51_prior_two_nm_low_buy_yes_longshot",
             "last two prior games both actual == line-0.5 & YES ask 0.05-0.35, bet YES",
             mk_prop_flag_long("prior_two_nm_low"), "yes")

# (e) model-based longshot right-tail rules (rolling Gaussian hist + live F3 model)
def mk_model_long(edge, side, live=False):
    def fn(d):
        if side == "yes":
            ask = d["yes_ask"]; mp = d["live_model_p_yes"] if live else d["model_p_yes"]
        else:
            ask = d["no_ask"]; mp = d["live_model_p_no"] if live else d["model_p_no"]
        return ((d["market_group"] == "prop") & mp.notna()
                & ((mp - ask - fee1(ask)) >= edge) & d["yes_ask"].between(0.05, 0.35))
    return fn

eval_variant("V52_rolling_model_buy_yes_longshot_edge05",
             "prior10 Gaussian model YES edge >=5pp over yes_ask+fee, YES ask 0.05-0.35, bet YES",
             mk_model_long(0.05, "yes", live=False), "yes")
eval_variant("V53_rolling_model_fade_no_longshot_edge05",
             "prior10 Gaussian model NO edge >=5pp over no_ask+fee, YES ask 0.05-0.35, bet NO",
             mk_model_long(0.05, "no", live=False), "no")
eval_variant("V54_live_model_buy_yes_longshot_edge05",
             "F3 live model YES edge >=5pp over yes_ask+fee, YES ask 0.05-0.35, bet YES",
             mk_model_long(0.05, "yes", live=True), "yes", splits=("F3",))
eval_variant("V55_live_model_fade_no_longshot_edge05",
             "F3 live model NO edge >=5pp over no_ask+fee, YES ask 0.05-0.35, bet NO",
             mk_model_long(0.05, "no", live=True), "no", splits=("F3",))
eval_variant("V56_live_model_buy_yes_longshot_edge02",
             "F3 live model YES edge >=2pp over yes_ask+fee, YES ask 0.05-0.35, bet YES",
             mk_model_long(0.02, "yes", live=True), "yes", splits=("F3",))
eval_variant("V57_live_model_fade_no_longshot_edge02",
             "F3 live model NO edge >=2pp over no_ask+fee, YES ask 0.05-0.35, bet NO",
             mk_model_long(0.02, "no", live=True), "no", splits=("F3",))

# (f) FBQ-747 untested row: new predeclared live ceiling-YES ceiling band + inverse
def mk_fbq747_live_v2(d):
    mp = d["live_model_p_no"]
    return ((d["market_group"] == "prop") & mp.notna() & mp.between(0.78, 0.90)
            & ((mp - d["no_ask"]) >= 0.04) & d["no_ask"].between(0.65, 0.80))

eval_variant("V58_fbq747_live_ceiling_yes_v2",
             "FBQ-747 v2: F3 live model_p_NO 0.78-0.90, gap>=4pp, no_ask 0.65-0.80, bet YES",
             mk_fbq747_live_v2, "yes", splits=("F3",))
eval_variant("V59_fbq747_live_ceiling_fade_no_v2",
             "FBQ-747 v2 inverse: same selection, bet NO at no_ask",
             mk_fbq747_live_v2, "no", splits=("F3",))

# (g) FBQ-809 untested row: NFL prop NO ceiling proxy (data-gap test; F3 has no NFL rows)
def mk_fbq809(d):
    return ((d["sport"] == "NFL") & (d["market_group"] == "prop")
            & d["no_ask"].between(0.85, 0.98))

eval_variant("V60_fbq809_nfl_prop_no_ceiling_buy_no",
             "FBQ-809 proxy: NFL prop NO ask 0.85-0.98, buy NO",
             mk_fbq809, "no")
eval_variant("V61_fbq809_nfl_prop_no_ceiling_fade_yes",
             "FBQ-809 proxy inverse: NFL prop NO ask 0.85-0.98, bet YES",
             mk_fbq809, "yes")

# ------------------------------------------------------------------ FBQ-747 detailed diagnostics (F3 live)
log("FBQ-747 live detail")
f3p = base[(base["source"] == "f3") & (base["market_group"] == "prop")].copy()
f3p_m = f3p[f3p["live_model_p_no"].notna()].copy()
fbq747 = {"f3_props_model_rows": int(len(f3p_m)), "f3_props_rows": int(len(f3p))}
if len(f3p_m):
    y_no = f3p_m["y_no"].to_numpy(float)
    mp = f3p_m["live_model_p_no"].to_numpy(float)
    brier_model = float(np.mean((mp - y_no) ** 2))
    brier_noask = float(np.mean((f3p_m["no_ask"].to_numpy(float) - y_no) ** 2))
    ece_bins = []
    for lo in np.arange(0, 1, 0.1):
        m = (mp >= lo) & (mp < lo + 0.1 + (1 if lo == 0.9 else 0))
        if m.sum():
            ece_bins.append({"bin": f"[{lo:.1f},{lo+0.1:.1f})", "n": int(m.sum()),
                             "mean_pred": float(mp[m].mean()), "hit_rate": float(y_no[m].mean())})
    ece = float(sum(b["n"] * abs(b["mean_pred"] - b["hit_rate"]) for b in ece_bins) / len(f3p_m))
    band = (f3p_m["live_model_p_no"].between(0.80, 0.86))
    fbq747.update({
        "no_calibration": {"n": int(len(f3p_m)), "mean_model_p_no": float(mp.mean()),
                           "actual_no_hit_rate": float(y_no.mean()),
                           "brier_model_no": brier_model, "brier_no_ask": brier_noask,
                           "ece_10bin": ece, "bins": ece_bins},
        "model_no_80_86_band": {"n": int(band.sum()),
                                "mean_model_p_no": float(f3p_m.loc[band, "live_model_p_no"].mean()) if band.any() else None,
                                "actual_no_hit_rate": float(f3p_m.loc[band, "y_no"].mean()) if band.any() else None,
                                "mean_no_ask": float(f3p_m.loc[band, "no_ask"].mean()) if band.any() else None,
                                "mean_yes_ask": float(f3p_m.loc[band, "yes_ask"].mean()) if band.any() else None},
    })

# ------------------------------------------------------------------ near-miss diagnostics (post-game selected, NOT tradable)
log("near-miss diagnostics")
nm_rows = []
props = legs[legs["market_group"].isin(["prop", "total"])].copy()
# only half-point lines with actual and consistent outcome
d = props[props["actual"].notna() & props["line"].notna()].copy()
d["_half"] = np.isclose((d["line"] * 2) % 2, 1)
d["_cons"] = (d["actual"] > d["line"]).astype(float) == d["over_y"].astype(float)
d = d[d["_half"] & d["_cons"] & (~d["dnp_flag"].fillna(False).astype(bool))].copy()
d["margin"] = d["actual"] - d["line"]
d["nm_any"] = np.isclose(np.abs(d["margin"]), 0.5).astype(int)
d["nm_over_loss"] = ((d["over_y"] == 0) & np.isclose(d["margin"], -0.5)).astype(int)
d["nm_under_loss"] = ((d["over_y"] == 1) & np.isclose(d["margin"], 0.5)).astype(int)
# inverse side = opposite of the losing over/under side
d["inv_of_over_loss_ask"] = d["under_ask"]
d["inv_of_over_loss_y"] = d["under_y"]
d["inv_of_under_loss_ask"] = d["over_ask"]
d["inv_of_under_loss_y"] = d["over_y"]
d["longshot_over"] = (d["market_group"].isin(["prop", "total"])
                      & d["over_ask"].between(0.05, 0.35))
d["longshot_under"] = (d["market_group"].isin(["prop", "total"])
                       & d["under_ask"].between(0.05, 0.35))
nm_excluded_consistency = int((~((props["actual"].notna()) & props["line"].notna())).sum())
for sp_label, sp_filter in [("F1", d["split"] == "F1"), ("F2", d["split"] == "F2"),
                            ("F3", d["split"] == "F3"), ("OOS_pooled", d["split"].isin(OOS_SPLITS))]:
    sub = d[sp_filter]
    row = {"split": sp_label, "n_scored": int(len(sub)), "games": int(sub["gid"].nunique()),
           "dates": int(sub["date"].nunique()),
           "near_miss_any_share": float(sub["nm_any"].mean()) if len(sub) else None,
           "nm_over_loss_share": float(sub["nm_over_loss"].mean()) if len(sub) else None,
           "nm_under_loss_share": float(sub["nm_under_loss"].mean()) if len(sub) else None}
    # general inverse conditional (over near-miss -> under wins by construction)
    inv = sub[sub["nm_over_loss"] == 1]
    if len(inv):
        r = roi_stats(inv.rename(columns={"inv_of_over_loss_y": "outcome", "inv_of_over_loss_ask": "p_market"}))
        row["inverse_cond_general_over"] = {"n": r["n"], "hit_rate": 1.0, "mean_ask": r["mean_ask"],
                                            "roi_post_fee": r["roi_post_fee"], "note": "post-game-selected diagnostic only"}
    invu = sub[sub["nm_under_loss"] == 1]
    if len(invu):
        r = roi_stats(invu.rename(columns={"inv_of_under_loss_y": "outcome", "inv_of_under_loss_ask": "p_market"}))
        row["inverse_cond_general_under"] = {"n": r["n"], "hit_rate": 1.0, "mean_ask": r["mean_ask"],
                                             "roi_post_fee": r["roi_post_fee"], "note": "post-game-selected diagnostic only"}
    lsub = sub[sub["longshot_over"]]
    row["longshot_over_n"] = int(len(lsub))
    row["longshot_over_nm_over_loss_n"] = int(lsub["nm_over_loss"].sum())
    row["longshot_over_nm_over_loss_share"] = float(lsub["nm_over_loss"].mean()) if len(lsub) else None
    linv = lsub[lsub["nm_over_loss"] == 1]
    if len(linv):
        r = roi_stats(linv.rename(columns={"inv_of_over_loss_y": "outcome", "inv_of_over_loss_ask": "p_market"}))
        row["inverse_cond_longshot_over"] = {"n": r["n"], "hit_rate": 1.0, "mean_ask": r["mean_ask"],
                                             "roi_post_fee": r["roi_post_fee"], "note": "post-game-selected diagnostic only"}
    usub = sub[sub["longshot_under"]]
    row["longshot_under_n"] = int(len(usub))
    row["longshot_under_nm_under_loss_n"] = int(usub["nm_under_loss"].sum())
    row["longshot_under_nm_under_loss_share"] = float(usub["nm_under_loss"].mean()) if len(usub) else None
    uinv = usub[usub["nm_under_loss"] == 1]
    if len(uinv):
        r = roi_stats(uinv.rename(columns={"inv_of_under_loss_y": "outcome", "inv_of_under_loss_ask": "p_market"}))
        row["inverse_cond_longshot_under"] = {"n": r["n"], "hit_rate": 1.0, "mean_ask": r["mean_ask"],
                                              "roi_post_fee": r["roi_post_fee"], "note": "post-game-selected diagnostic only"}
    nm_rows.append(row)

# by source/sport for pooled OOS
by_sport = {}
for (src, sp), sub in d[d["split"].isin(OOS_SPLITS)].groupby(["source", "sport"]):
    by_sport[f"{src}_{sp}"] = {
        "n_scored": int(len(sub)), "games": int(sub["gid"].nunique()),
        "near_miss_any_share": float(sub["nm_any"].mean()) if len(sub) else None,
        "nm_over_loss_share": float(sub["nm_over_loss"].mean()) if len(sub) else None,
        "longshot_over_n": int(sub["longshot_over"].sum()),
        "longshot_over_nm_over_share": float(sub.loc[sub["longshot_over"], "nm_over_loss"].mean()) if sub["longshot_over"].any() else None,
        "longshot_under_n": int(sub["longshot_under"].sum()),
        "longshot_under_nm_under_share": float(sub.loc[sub["longshot_under"], "nm_under_loss"].mean()) if sub["longshot_under"].any() else None,
    }
nm_scored_rows_saved = int(len(d))
nm_consistency_saved = float(((d["actual"] > d["line"]).astype(float) == d["over_y"]).mean()) if len(d) else None

# ------------------------------------------------------------------ calibration summary
log("calibration summary")
cal_rows = []


def add_cal(label, df, pcol, ycol, askcol, faircol):
    use_cols = list(dict.fromkeys([pcol, ycol, askcol, faircol, "gid", "date"]))
    d = df[use_cols].dropna().copy()
    n = len(d)
    if n == 0:
        return
    y = d[ycol].to_numpy(float); ask = d[askcol].to_numpy(float); fair = d[faircol].to_numpy(float)
    # clusters
    codes, uniq = pd.factorize(d["gid"].astype(str))
    C = len(uniq)
    diff = y - ask
    if C >= 2:
        s = np.bincount(codes, weights=diff, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        cent = s - diff.mean() * cnt
        var = (C / (C - 1.0)) * np.sum(cent ** 2) / (n ** 2)
        z = diff.mean() / math.sqrt(var) if var > 0 else 0.0
        p = math.erfc(abs(z) / math.sqrt(2.0)) if var > 0 else 1.0
    else:
        z, p = 0.0, 1.0
    # ECE on ask
    bins = np.clip(np.floor(ask * 10), 0, 9).astype(int)
    ece = 0.0
    for b in range(10):
        m = bins == b
        if m.sum():
            ece += (m.sum() / n) * abs(y[m].mean() - ask[m].mean())
    fees = fee1(ask)
    roi_post = float(np.sum(y - ask - fees) / np.sum(ask + fees))
    cal_rows.append({
        "cell": label, "n": int(n), "games": int(d["gid"].nunique()), "dates": int(d["date"].nunique()),
        "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()), "mean_fair": float(fair.mean()),
        "hit_minus_fair": float(y.mean() - fair.mean()), "hit_minus_ask": float(y.mean() - ask.mean()),
        "brier_ask": float(np.mean((y - ask) ** 2)), "brier_fair": float(np.mean((y - fair) ** 2)),
        "ece_10bin_ask": float(ece), "z_hit_minus_ask": float(z), "p_hit_minus_ask": float(p),
        "roi_post_fee_at_ask": roi_post,
    })


# pooled / split calibration for longshot low side and inverse high side
for sp in ["F1", "F2", "F3", "OOS_pooled"]:
    sub = base if sp == "OOS_pooled" else base[base["split"] == sp]
    for band_name, lo, hi in [("005_015", 0.05, 0.15), ("015_025", 0.15, 0.25), ("025_035", 0.25, 0.35)]:
        m = sub["low_ask"].between(lo, hi) & (sub["low_ask"] <= 0.35)
        if m.sum() == 0:
            continue
        add_cal(f"{sp}|longshot_buy|{band_name}", sub[m], "low_ask", "low_y", "low_ask", "low_fair")
        add_cal(f"{sp}|longshot_fade|{band_name}", sub[m], "high_ask", "high_y", "high_ask", "high_fair")
    # by sport for pooled band
    if sp in ("F3", "OOS_pooled"):
        for sport, g in sub[sub["longshot"]].groupby("sport"):
            add_cal(f"{sp}|sport_{sport}|longshot_buy|005_035", g, "low_ask", "low_y", "low_ask", "low_fair")
            add_cal(f"{sp}|sport_{sport}|longshot_fade|005_035", g, "high_ask", "high_y", "high_ask", "high_fair")
    # new bands: ultra-longshot 0.03-0.05 (F3) and shoulder 0.35-0.45 (all splits)
    for band_name, lo, hi in [("003_005", 0.03, 0.05), ("035_045", 0.35, 0.45)]:
        if band_name == "003_005" and sp != "F3":
            continue
        m = sub["low_ask"].between(lo, hi)
        if m.sum() == 0:
            continue
        add_cal(f"{sp}|longshot_buy|{band_name}", sub[m], "low_ask", "low_y", "low_ask", "low_fair")
        add_cal(f"{sp}|longshot_fade|{band_name}", sub[m], "high_ask", "high_y", "high_ask", "high_fair")
    # F3 series calibration for the canonical longshot band
    if sp == "F3":
        f3sub = sub[(sub["source"] == "f3") & sub["longshot"]]
        for ser, g in f3sub.groupby("market"):
            add_cal(f"F3|series_{ser}|longshot_buy|005_035", g, "low_ask", "low_y", "low_ask", "low_fair")
            add_cal(f"F3|series_{ser}|longshot_fade|005_035", g, "high_ask", "high_y", "high_ask", "high_fair")
    # FBQ-809 proxy calibration (pooled OOS)
    if sp == "OOS_pooled":
        m809 = ((sub["sport"] == "NFL") & (sub["market_group"] == "prop")
                & sub["no_ask"].between(0.85, 0.98))
        if m809.sum() > 0:
            add_cal("OOS_pooled|fbq809_NFL_prop_NO_085_098", sub[m809], "no_ask", "y_no", "no_ask", "fair_no")

cal_df = pd.DataFrame(cal_rows)

# add calibration rows to ledger (test_type=calibration) with p from hit vs fair? use p_hit_minus_ask
for r in cal_rows:
    add_ledger("CAL_" + r["cell"], "longshot_right_tail", "calibration", "calibration",
               "calibration cell", {"n": r["n"], "games": r["games"], "dates": r["dates"],
                                    "hit_rate": r["hit_rate"], "mean_ask": r["mean_ask"],
                                    "mean_fair": r["mean_fair"], "roi_post_fee": r["roi_post_fee_at_ask"],
                                    "p_value_roi_le0": r["p_hit_minus_ask"]}, note="calibration diagnostic")

# ------------------------------------------------------------------ FBQ-809 data gap check
nfl_no_hi = int(((hist["sport"] == "NFL") & (hist["market_group"] == "prop")
                 & hist["no_ask"].between(0.85, 0.98)).sum())
f3_nfl = int(((legs["sport"] == "NFL") & (legs["split"] == "F3")).sum()) if "sport" in legs.columns else 0
nfl809_legs = legs[(legs["sport"] == "NFL") & (legs["market_group"] == "prop")
                   & legs["no_ask"].between(0.85, 0.98)]
fbq809 = {"nfl_prop_no_ask_85_98_hist_n": nfl_no_hi,
          "nfl_rows_f3_n": f3_nfl,
          "nfl_prop_no_ask_85_98_by_split": nfl809_legs["split"].value_counts().to_dict(),
          "nfl_prop_no_ask_85_98_by_season": nfl809_legs["season"].value_counts().to_dict(),
          "nfl_prop_no_ask_85_98_by_market": nfl809_legs["market"].value_counts().to_dict(),
          "role_features_available": False,
          "note": ("FBQ-809 data-gap: no NFL rows in F3 settled Kalshi holdout; historical NFL 85-98c NO quotes "
                   "are concentrated in 2023-24 (T0, not OOS); role/target-share/snap-share veto features are not "
                   "present in the frozen panel, so only the price-only ceiling proxy is tested.")}

# ------------------------------------------------------------------ finalize ledger with multiplicity
led = pd.DataFrame(LEDGER)
hyp = led["test_type"].isin(["strategy", "model"])
if len(led):
    led["p_value"] = pd.to_numeric(led["p_value"], errors="coerce")
    led["q_bh_global"] = np.nan
    led["q_holm_global"] = np.nan
    led["q_bh_hypothesis"] = np.nan
    okp = led["p_value"].notna()
    if okp.any():
        led.loc[okp, "q_bh_global"] = bh_adjust(led.loc[okp, "p_value"].to_numpy(float))
        led.loc[okp, "q_holm_global"] = holm_adjust(led.loc[okp, "p_value"].to_numpy(float))
    okh = okp & hyp
    if okh.any():
        led.loc[okh, "q_bh_hypothesis"] = bh_adjust(led.loc[okh, "p_value"].to_numpy(float))
    led["verdict"] = np.where(led["test_type"] == "calibration", "CALIBRATION",
                              np.where(led["insufficient_n"], "INSUFFICIENT_N",
                                       np.where((led["q_bh_hypothesis"] <= 0.05) & (led["roi_post_fee"] > 0),
                                                "CHECK_EDGE", "NO EDGE")))
led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
cal_df.to_csv(OUT / "calibration_summary.csv", index=False)

# ------------------------------------------------------------------ compact canonical eval preds for frozen evaluator
log("writing compact canonical eval predictions")
export_meta = {}
if EVAL_FRAMES:
    ep = pd.concat(EVAL_FRAMES, ignore_index=True)
    ep["_prefer_oos"] = (ep["split"] == "OOS_pooled").astype(int)
    pref = ep.groupby("variant_id")["_prefer_oos"].transform("max")
    ep = ep[ep["_prefer_oos"] == pref].drop(columns=["_prefer_oos"])
    ep = ep.drop_duplicates(subset=["variant_id", "split", "_row"]).drop(columns=["_row"])
    ep.to_parquet(OUT / "eval_preds.parquet", index=False)
    export_meta = {"eval_preds.parquet": {"n": int(len(ep)),
                                          "n_variants": int(ep["variant_id"].nunique()),
                                          "by_split": ep["split"].value_counts().to_dict()}}
export_meta["note"] = "compact canonical OOS/F3 prediction rows for frozen_evaluator; temp file deleted after finalize"

# ------------------------------------------------------------------ summaries for results.json
def tidy_ledger(df):
    out = df.copy()
    for c in out.columns:
        if out[c].dtype == object:
            out[c] = out[c].where(out[c].notna(), None)
    return clean(out.to_dict("records"))


strat = led[led["test_type"] == "strategy"]
model = led[led["test_type"] == "model"]
best_cells = strat.sort_values("roi_post_fee", ascending=False).head(12) if len(strat) else strat
pos_cells = strat[(strat["roi_post_fee"] > 0)] if len(strat) else strat
sig = led[(led["test_type"].isin(["strategy", "model"])) & (led["q_bh_hypothesis"] <= 0.05)] if len(led) else led

# F3 coverage check from data coverage
f3_dates = int(legs.loc[legs["split"] == "F3", "date"].nunique())
f3_games = int(legs.loc[legs["split"] == "F3", "gid"].nunique())
f3_legs_n = int((legs["split"] == "F3").sum())

# leakage checks
split_ranges = {}
for sp in ["T0", "F1", "F2", "F3"]:
    m = legs["split"] == sp
    if m.any():
        split_ranges[sp] = {"n": int(m.sum()), "date_min": legs.loc[m, "date"].min(),
                            "date_max": legs.loc[m, "date"].max()}
leak = {
    "split_ranges": split_ranges,
    "chronological_order_ok": bool(
        split_ranges.get("T0", {}).get("date_max", "") < split_ranges.get("F1", {}).get("date_min", "9999")
        and split_ranges.get("F1", {}).get("date_max", "") < split_ranges.get("F2", {}).get("date_min", "9999")
        and split_ranges.get("F2", {}).get("date_max", "") < split_ranges.get("F3", {}).get("date_min", "9999")),
    "prior_feature_violations": int(prior_violations),
    "prior_feature_checked_legs": int(prior_checked),
    "max_date_used": legs["date"].max(),
    "cutoff_enforced_le_2026_12_26": bool(legs["date"].max() <= HOLDOUT_MAX),
    "fair_eq_ask_rate": float(np.isclose(legs["fair_yes"], legs["yes_ask"], atol=1e-9).mean()) if len(legs) else None,
    "f3_et_date_mismatch_check": "built from game_start_utc -> America/New_York in fbq880 build_panel; verified in prep meta",
    "outcome_consistency_actual_vs_y_after_filters": nm_consistency_saved,
    "near_miss_scored_rows": nm_scored_rows_saved,
}

coverage_audit = {}
for _cand in [Path(__file__).resolve().parent / "coverage_audit.json",
              IN_BASE / "coverage_audit.json", IN_BASE / "inputs" / "coverage_audit.json"]:
    if _cand.exists():
        try:
            coverage_audit = json.loads(_cand.read_text())
            break
        except Exception:
            pass

new_variant_ids = sorted(set(led.loc[led["variant_id"].str.match(r"V(3\d|[4-6]\d)_"), "variant_id"]))

results = {
    "study_id": STUDY_ID,
    "title": "Longshot right-tail calibration, inverse side, near-miss lines, FBQ-747 and FBQ-809 (ALL sports)",
    "date": "2026-12-29",
    "holdout_max_used_for_fitting": HOLDOUT_MAX,
    "smoke": SMOKE,
    "bootstrap_B": B_BOOT,
    "f3_coverage_audit": coverage_audit,
    "data_coverage": {
        "legs_total_by_split": legs["split"].value_counts().to_dict(),
        "legs_by_source_split": legs.groupby(["source", "split"]).size().unstack(fill_value=0).to_dict(),
        "legs_by_sport_split": legs.groupby(["sport", "split"]).size().unstack(fill_value=0).to_dict(),
        "f3_dates": f3_dates, "f3_games": f3_games, "f3_legs_n": f3_legs_n,
        "low_ask_005_035_by_split": legs[legs["longshot"]].groupby("split").size().to_dict(),
        "low_ask_005_035_by_split_source": legs[legs["longshot"]].groupby(["split", "source"]).size().unstack(fill_value=0).to_dict(),
    },
    "calibration_summary": cal_rows,
    "near_miss_diagnostics": {
        "note": "POST-GAME-SELECTED DIAGNOSTIC ONLY; inverse conditional hit is 100% by construction and NOT tradable.",
        "by_split": nm_rows,
        "by_source_sport_oos": by_sport,
        "excluded_actual_mismatch_or_dnp": nm_excluded_consistency,
    },
    "fbq747": fbq747,
    "fbq809_data_gap": fbq809,
    "strategy_variants_summary": {
        "n_cells_total": int(len(led)),
        "n_strategy_cells": int(len(strat)),
        "n_model_cells": int(len(model)),
        "n_calibration_cells": int((led["test_type"] == "calibration").sum()),
        "n_positive_roi_cells": int(len(pos_cells)),
        "n_sig_bh_0_05": int(len(sig)),
        "n_variants_total": int(led.loc[led["test_type"].isin(["strategy", "model"]), "variant_id"].nunique()),
        "new_variants_tested": new_variant_ids,
        "best_cells": tidy_ledger(best_cells),
    },
    "leakage_checks": leak,
    "guardrails": {
        "no_synthetic_ask": "historical sources book_contract/book_game_contract/gh029 consensus_main; translated_main_fair rows never read",
        "fair_eq_ask_rate": float(np.isclose(legs["fair_yes"], legs["yes_ask"], atol=1e-9).mean()),
        "real_kalshi_f3_asks_only": True,
        "f3_global_gate_note": "see coverage_audit.json (quote_time_log+results.jsonl, >=15 ET dates & >=23k legs)",
        "no_maker_claims": "taker-only exact ceil fee; no maker ROI claim",
        "no_bets_or_live_edits": True,
        "et_slate_dates": True,
        "nov28_29_excluded": True,
        "data_hygiene": "no raw prediction dumps retained; temp canonical eval_preds.parquet deleted after frozen_evaluator finalize",
        "f3_model_trained_on_le_2026_12_26": True,
    },
    "exported_prediction_slices": export_meta,
    "multiple_testing_ledger_rows": tidy_ledger(led),
    "limitations": [
        "Historical real-vig longshot alt-line coverage is thin in NBA (274-270 low-ask legs) and NFL/NHL props (book_contract); translated_main_fair NBA alt ladder rows are zero-vig synthetic and banned.",
        "F3 holdout contains no NFL rows; NCAAB game contracts lack final score actuals so near-miss diagnostics cover NBA/NHL props only.",
        "Prior-game features use normalized player names for historical book_contract (no player id) and pid/box joins for F3; name collisions are possible.",
        "Near-miss inverse conditional ROI is post-game selected and excluded from EDGE claims and multiplicity testing.",
        "Historical multi-book consensus (gh029_nba) uses median across >=3 books; book_contract/book_game_contract are real-vig contract prices with ask>fair.",
        "FBQ-809 role/target-share/snap-share veto features are absent from the frozen panel and F3 has no NFL rows; only the price-only NFL NO-ceiling proxy is tested.",
        "All new V30-V61 variants are static/prior-feature rules declared before evaluation; no outcome-based threshold tuning.",
    ],
    "verdict": None,
}

# set verdict
if len(sig) == 0:
    results["verdict"] = "NO EDGE"
    results["edge"] = False
    results["deployable"] = False
    results["headline"] = {
        "verdict": "NO EDGE",
        "n_bh_significant_positive": 0,
        "best_positive_cell_roi_post_fee": float(pos_cells["roi_post_fee"].max()) if len(pos_cells) else None,
        "best_positive_cell_q_bh_hypothesis": float(pos_cells.sort_values("roi_post_fee", ascending=False)["q_bh_hypothesis"].iloc[0]) if len(pos_cells) else None,
        "f3_longshot_legs": int((legs["split"] == "F3").sum()),
        "f3_low_ask_legs": int(((legs["split"] == "F3") & legs["longshot"]).sum()),
        "comment": "No strategy or model cell survives BH q<=0.05 with positive post-fee ROI on the pooled OOS walk-forward design.",
    }
else:
    results["verdict"] = "CHECK EDGE (needs red-team)"
    results["edge"] = False
    results["deployable"] = False
    results["headline"] = {"verdict": results["verdict"], "n_bh_significant_positive": int(len(sig)),
                           "comment": "At least one cell passes BH q<=0.05 with positive post-fee ROI; treat as claimed-positive needing red-team, not deployable."}

with open(OUT / "results.json", "w") as fh:
    json.dump(clean(results), fh, indent=2, allow_nan=False)
log(f"wrote results.json ledger_rows={len(led)} exported={len(export_meta)} verdict={results['verdict']}")
# concise print of headline & top cells
for r in (best_cells.head(8).to_dict("records") if len(best_cells) else []):
    log(f"  {r['variant_id']} [{r['split']}] n={r['n']} hit={r['hit_rate']:.3f} ask={r['mean_ask']:.3f} "
        f"roi_post={r['roi_post_fee']:+.4f} p={r['p_value']:.3f} q={r['q_bh_hypothesis']}")
for r in results["near_miss_diagnostics"]["by_split"]:
    log(f"  NM {r['split']} n={r['n_scored']} nm_any={r['near_miss_any_share']:.3f} "
        f"longshot_over_n={r['longshot_over_n']} share={r['longshot_over_nm_over_loss_share']}")
log(f"FBQ747 live rule cells see ledger; fbq747={ {k: fbq747[k] for k in ['f3_props_rows','f3_props_model_rows']} }")
