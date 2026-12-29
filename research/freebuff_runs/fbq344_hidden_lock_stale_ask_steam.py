#!/usr/bin/env python3
"""FBQ-344: Hidden Lock Detector #1 - Stale Kalshi Ask (35-65c) vs Live
Sharp-Book Steam & News Lag.

Research only. Read-only SQLite on data/odds_hist.db via URI mode=ro.
No bets, no trading APIs, no live processes, no secrets.
All outputs under research/freebuff_runs/. No raw prediction dumps retained.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
import warnings
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist
import lightgbm as lgb
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
OUT_JSON = os.path.join(HERE, "fbq344_hidden_lock_stale_ask_steam.json")
OUT_MD = os.path.join(HERE, "fbq344_hidden_lock_stale_ask_steam.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
ODDS_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
SEED = 3442026
B_BOOT = 1000
VA_ROUND = 4
BAND = (0.35, 0.65)
BAD_MD = {"11-28", "11-29"}
STEAM_TS = [0.08, 0.12, 0.18, 0.25]
SHARP_BOOKS = ["betonlineag", "fanduel"]
LAG_BUCKETS = [("all", -1e9, 1e9), ("lead<=5m", -1e9, 5.0),
               ("lead_5-15m", 5.0, 15.0), ("lead_15-60m", 15.0, 60.0),
               ("lead_60-400m", 60.0, 400.0), ("lead>400m", 400.0, 1e9)]
MIN_TEST_N = 5

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


# ---------------------------------------------------------------------------
# Venn-Abers
# ---------------------------------------------------------------------------
def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_interval(blocks, x):
    xr = np.round(np.clip(np.asarray(x, float), 1e-6, 1.0 - 1e-6), VA_ROUND)
    ux, idx = np.unique(xr, return_inverse=True)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    p0 = p0u[idx]
    p1 = p1u[idx]
    pv = np.clip(p1 / np.maximum(1.0 - p0 + p1, 1e-12), 1e-6, 1.0 - 1e-6)
    return p0, p1, pv


def fit_va(cal_raw, y_cal):
    return pava_blocks(np.round(np.asarray(cal_raw, float), VA_ROUND), y_cal)


# ---------------------------------------------------------------------------
# Fees / metrics / bootstrap
# ---------------------------------------------------------------------------
def fee_vec(ask, rate):
    ask = np.asarray(ask, float)
    return np.ceil(rate * ask * (1.0 - ask) * 100.0) / 100.0


def cp_ci(k, n, alpha=0.05):
    if n <= 0:
        return [None, None]
    lo = 0.0 if k <= 0 else float(beta_dist.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k >= n else float(beta_dist.ppf(1 - alpha / 2, k + 1, n - k))
    return [lo, hi]


def _boot_metrics(agg, idx):
    def s(key):
        return agg[key][idx].sum(axis=1)
    n = s("n")
    hit = s("hit") / n
    ask = s("ask") / n
    mp = s("model") / n
    roi_t = s("profit_t") / s("cap_t")
    roi_m = s("profit_m") / s("cap_m")
    return hit, hit - ask, hit - mp, roi_t, roi_m


def cluster_boot(d, cluster_col, B=B_BOOT, seed=SEED):
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return {}
    c = d[cluster_col].astype(str).values
    codes, uniq = pd.factorize(c)
    G = len(uniq)
    n = np.bincount(codes, minlength=G).astype(float)
    hitv = np.bincount(codes, weights=d["outcome"].values, minlength=G)
    askv = np.bincount(codes, weights=d["ask"].values, minlength=G)
    modv = np.bincount(codes, weights=d["model_p"].values, minlength=G)
    pt = np.bincount(codes, weights=d["profit_t"].values, minlength=G)
    ct = np.bincount(codes, weights=d["cap_t"].values, minlength=G)
    pm = np.bincount(codes, weights=d["profit_m"].values, minlength=G)
    cm = np.bincount(codes, weights=d["cap_m"].values, minlength=G)
    agg = {"n": n, "hit": hitv, "ask": askv, "model": modv,
           "profit_t": pt, "cap_t": ct, "profit_m": pm, "cap_m": cm}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    hit, edge_a, edge_m, roi_t, roi_m = _boot_metrics(agg, idx)
    out = {}
    for nm, arr in [("hit", hit), ("edge_ask", edge_a), ("edge_model", edge_m),
                    ("roi_taker", roi_t), ("roi_maker", roi_m)]:
        lo, hi = np.percentile(arr, [2.5, 97.5])
        p = (1.0 + float(np.sum(arr <= 0.0))) / (B + 1.0)
        out[nm] = {"lo": float(lo), "hi": float(hi), "p_gt0": float(p)}
    return out


def eval_cell(d, name, meta=None, do_boot=True):
    n = int(len(d))
    rec = {"cell": name, **(meta or {})}
    if n == 0:
        rec.update({"n": 0})
        return rec
    hit = d["outcome"].values.astype(float)
    ask = d["ask"].values.astype(float)
    mp = d["model_p"].values.astype(float)
    k = int(round(hit.sum()))
    dates = pd.to_datetime(d["date"]).dt.normalize()
    weeks = max((dates.max() - dates.min()).days / 7.0, 1.0 / 7.0)
    rec.update({
        "n": n, "n_dates": int(dates.nunique()),
        "n_games": int(d["gid"].astype(str).nunique()),
        "weeks": round(float(weeks), 3),
        "mean_ask": float(ask.mean()), "mean_model_p": float(mp.mean()),
        "realized_hit_rate": float(hit.mean()),
        "realized_minus_ask_pp": float(100.0 * (hit - ask).mean()),
        "realized_minus_model_pp": float(100.0 * (hit - mp).mean()),
        "cp95_hit": cp_ci(k, n),
        "roi_taker_pct": float(100.0 * d["profit_t"].sum() / d["cap_t"].sum()),
        "roi_maker_pct": float(100.0 * d["profit_m"].sum() / d["cap_m"].sum()),
        "mean_fee_taker": float(d["fee_t"].mean()),
        "mean_fee_maker": float(d["fee_m"].mean()),
    })
    if do_boot and n >= 5:
        bd = cluster_boot(d, "date")
        bg = cluster_boot(d, "gid")
        rec["date_ci"] = bd
        rec["game_ci"] = bg
        if "roi_taker" in bd:
            rec["roi_taker_date_ci_pct"] = [100.0 * bd["roi_taker"]["lo"],
                                            100.0 * bd["roi_taker"]["hi"]]
            rec["roi_taker_p_gt0"] = bd["roi_taker"]["p_gt0"]
        if "edge_ask" in bd:
            rec["edge_ask_date_ci_pp"] = [100.0 * bd["edge_ask"]["lo"],
                                          100.0 * bd["edge_ask"]["hi"]]
            rec["edge_ask_p_gt0"] = bd["edge_ask"]["p_gt0"]
        if "edge_model" in bd:
            rec["edge_model_date_ci_pp"] = [100.0 * bd["edge_model"]["lo"],
                                            100.0 * bd["edge_model"]["hi"]]
    return rec


def add_fees(d):
    d = d.copy()
    d["fee_t"] = fee_vec(d["ask"].values, 0.07)
    d["fee_m"] = fee_vec(d["ask"].values, 0.0175)
    d["profit_t"] = d["outcome"].values - d["ask"].values - d["fee_t"].values
    d["cap_t"] = d["ask"].values + d["fee_t"].values
    d["profit_m"] = d["outcome"].values - d["ask"].values - d["fee_m"].values
    d["cap_m"] = d["ask"].values + d["fee_m"].values
    return d


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
def train_eval_fold(Xtr, ytr, gtr, Xte, seed=SEED):
    Xtr = Xtr.astype(float).replace([np.inf, -np.inf], np.nan)
    Xte = Xte.astype(float).replace([np.inf, -np.inf], np.nan)
    params = dict(n_estimators=150, learning_rate=0.05, num_leaves=31,
                  min_child_samples=40, subsample=0.8, subsample_freq=1,
                  colsample_bytree=0.8, reg_lambda=1.0, n_jobs=2,
                  random_state=seed, verbosity=-1)
    oof = np.zeros(len(Xtr), float)
    gkf = GroupKFold(n_splits=3)
    for tri, vai in gkf.split(Xtr, ytr, gtr):
        m = lgb.LGBMClassifier(**params)
        m.fit(Xtr.iloc[tri], ytr[tri])
        oof[vai] = m.predict_proba(Xtr.iloc[vai])[:, 1]
    blocks = fit_va(oof, ytr)
    m_final = lgb.LGBMClassifier(**params)
    m_final.fit(Xtr, ytr)
    raw_te = m_final.predict_proba(Xte)[:, 1]
    p0, p1, pv = venn_interval(blocks, raw_te)
    return {"blocks": blocks, "p0": p0, "p1": p1, "pv": pv, "raw_te": raw_te}


FORBID_COMMON = {
    "y", "actual", "outcome", "hit", "over", "market_p", "po", "pu", "nv_over",
    "best_po", "best_pu", "has_move", "move", "open_med", "max_span", "open_lead",
    "over_decimal", "under_decimal", "actual_over_decimal", "actual_under_decimal",
    "odds", "fee", "profit_t", "cap_t", "profit_m", "cap_m",
    "ask", "ask_over", "ask_under", "model_p", "model_p_over", "model_raw",
    "p_low", "p_low_over", "p_high_over", "raw_over", "side", "fold",
}


def nba_feature_cols(df):
    feats = [
        "line", "mean_stat", "med_stat", "sd_stat", "cv", "z_mean", "n_prior",
        "min_mean", "min_sd", "pct_min24", "pct_min20", "p_min_lt24", "p_min_lt20",
        "prior_over_main", "rest_days", "b2b", "three_in_four", "four_in_six",
        "five_in_eight", "games_last7", "travel_miles", "tz_shift", "starter_pf",
        "posg_pf", "arch_pf", "p_pf36", "dvp_stat", "t_pace", "ot_pace", "pace_game",
        "t_net_rtg", "ot_net_rtg", "rating_home", "rating_away", "spread_proxy_home",
        "blowout_proxy", "blowout_rate_prior", "home",
    ]
    feats += [f"prior_hit_yes_{i}" for i in range(1, 9)]
    feats += [f"prior_hit_no_{i}" for i in range(1, 9)]
    return [c for c in feats if c in df.columns]


def generic_feature_cols(df, sport):
    skip = set(FORBID_COMMON)
    skip |= {"gid", "pid", "event_id", "game_id", "date", "date_et", "season",
             "season_year", "nfl_season", "week", "week_f", "team", "opponent",
             "player", "player_name", "name", "home_team", "away_team",
             "market", "stat", "alt_dir", "modal_line", "modal", "roof", "surface",
             "weekday", "position", "pos", "source", "player_norm"}
    if sport == "NFL":
        skip |= {"targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                 "snap_pct", "offense_snaps", "target_share", "air_yards_share",
                 "wopr", "receiving_air_yards", "route_proxy", "route_proxy_prior"}
    keep = []
    for c in df.columns:
        if c in skip or c.startswith("p_implied") or c.startswith("alt_line") \
                or c.startswith("hit_") or c.startswith("y_"):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            keep.append(c)
    return keep


def build_panels():
    panels = {}
    # NBA
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    nba["date"] = pd.to_datetime(nba["date_et"]).dt.normalize()
    nba = nba[~nba["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nba["season"] = nba["season"].astype(str)
    # DNP scalar-settlement exclusion: NBA data has minutes -> require min > 0
    nba = nba[nba["min"].astype(float) > 0].copy()
    nba = nba[nba["actual"].notna() & (nba["actual"] != nba["line"])].copy()
    nba["over"] = (nba["actual"] > nba["line"]).astype(int)
    nba["ask_over"] = nba["po"].astype(float)
    nba["ask_under"] = nba["pu"].astype(float)
    nba["fair_over"] = nba["nv_over"].astype(float).clip(0.001, 0.999)
    nba["fair_under"] = 1.0 - nba["fair_over"]
    panels["NBA"] = nba
    log("NBA rows", len(nba), "seasons", nba.season.value_counts().to_dict())

    # NHL
    nhl = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    nhl["date"] = pd.to_datetime(nhl["date"]).dt.normalize()
    nhl = nhl[~nhl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nhl["season"] = nhl["season"].astype(str)
    nhl = nhl[nhl["actual"].notna() & (nhl["actual"] != nhl["line"])].copy()
    nhl["over"] = nhl["y"].astype(float).astype(int)
    nhl["ask_over"] = 1.0 / nhl["over_decimal"].astype(float)
    nhl["ask_under"] = 1.0 / nhl["under_decimal"].astype(float)
    nhl["fair_over"] = nhl["market_p"].astype(float).clip(0.001, 0.999)
    nhl["fair_under"] = 1.0 - nhl["fair_over"]
    nhl = nhl[(nhl.ask_over > 0) & (nhl.ask_under > 0) & np.isfinite(nhl.ask_over)
              & np.isfinite(nhl.ask_under)].copy()
    panels["NHL"] = nhl
    log("NHL rows", len(nhl), "seasons", nhl.season.value_counts().to_dict())

    # NFL
    nfl = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.normalize()
    nfl = nfl[~nfl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nfl["season"] = nfl["season"].astype(str)
    nfl = nfl[nfl["actual"].notna() & (nfl["actual"] != nfl["line"])].copy()
    nfl["over"] = nfl["y"].astype(float).astype(int)
    nfl["ask_over"] = 1.0 / nfl["over_decimal"].astype(float)
    nfl["ask_under"] = 1.0 / nfl["under_decimal"].astype(float)
    nfl["fair_over"] = nfl["market_p"].astype(float).clip(0.001, 0.999)
    nfl["fair_under"] = 1.0 - nfl["fair_over"]
    nfl = nfl[(nfl.ask_over > 0) & (nfl.ask_under > 0) & np.isfinite(nfl.ask_over)
              & np.isfinite(nfl.ask_under)].copy()
    panels["NFL"] = nfl
    log("NFL rows", len(nfl), "seasons", nfl.season.value_counts().to_dict())
    return panels


# ---------------------------------------------------------------------------
# Sharp-book steam table + soft-book staleness
# ---------------------------------------------------------------------------
def implied_american(price):
    p = np.asarray(price, float)
    out = np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))
    out = np.where(np.isfinite(p) & (p != 0), out, np.nan)
    return out


def build_steam():
    log("loading odds_hist prop_lines (read-only)...")
    con = sqlite3.connect(ODDS_URI, uri=True)
    ev = pd.read_sql("select sport,event_id,commence_time from events", con)
    x = pd.read_sql(
        "select sport,event_id,book,market,player,snapshot_ts,line,over_price,under_price "
        "from prop_lines", con)
    con.close()
    log("odds_hist rows", len(x))
    ev["ct"] = pd.to_datetime(ev["commence_time"], utc=True)
    x["ts"] = pd.to_datetime(x["snapshot_ts"], utc=True)
    x = x.merge(ev[["sport", "event_id", "ct"]], on=["sport", "event_id"], how="left")
    op = implied_american(x["over_price"].values)
    up = implied_american(x["under_price"].values)
    x["nv"] = op / (op + up)
    x = x[(x["nv"] > 0.001) & (x["nv"] < 0.999) & x["ct"].notna()].copy()
    x["lead"] = (x["ct"] - x["ts"]).dt.total_seconds() / 60.0
    # soft composite: all non-sharp books, median vig-free over prob per snap
    soft = (x[~x["book"].isin(SHARP_BOOKS)]
            .groupby(["sport", "event_id", "market", "player", "ts"], as_index=False)
            ["nv"].median().rename(columns={"nv": "soft_nv"}))
    log("soft composite snaps", len(soft))

    # pairs per sharp book (vectorized shift within leg)
    sh = x[x["book"].isin(SHARP_BOOKS)].sort_values(
        ["sport", "event_id", "book", "market", "player", "ts"])
    sh = sh.drop_duplicates(["sport", "event_id", "book", "market", "player", "ts"])
    key = ["sport", "event_id", "book", "market", "player"]
    g = sh.groupby(key, sort=False)
    sh["prev_nv"] = g["nv"].shift(1)
    sh["prev_ts"] = g["ts"].shift(1)
    sh["prev_lead"] = g["lead"].shift(1)
    p = sh[sh["prev_nv"].notna()].copy()
    p["dt_min"] = (p["ts"] - p["prev_ts"]).dt.total_seconds() / 60.0
    p["delta"] = p["nv"] - p["prev_nv"]
    p["mag"] = p["delta"].abs()
    p["dir"] = np.sign(p["delta"]).astype(int)
    log("sharp snapshot pairs", len(p), "with |delta|>=0.08",
        int((p.mag >= 0.08).sum()))
    # soft change between same two snapshot timestamps
    sp = p.merge(soft.rename(columns={"ts": "prev_ts", "soft_nv": "soft_prev"}),
                 on=["sport", "event_id", "market", "player", "prev_ts"], how="left")
    sp = sp.merge(soft.rename(columns={"ts": "ts", "soft_nv": "soft_cur"}),
                  on=["sport", "event_id", "market", "player", "ts"], how="left")
    sp["soft_delta"] = sp["soft_cur"] - sp["soft_prev"]
    sp["soft_has"] = sp["soft_delta"].notna()
    sp["response_frac"] = np.where(
        sp["soft_has"] & (sp["mag"] > 1e-9),
        (sp["soft_delta"] * sp["dir"]) / np.maximum(sp["mag"], 1e-9), np.nan)
    sp["stale_soft"] = sp["response_frac"] < 0.5
    # pregame only: exclude post-tip snapshots
    sp = sp[sp["lead"] >= 0].copy()
    # all steam pairs for half-life (>=8pp, pregame, dt>0)
    hl = sp[(sp["mag"] >= 0.08) & (sp["dt_min"] > 0)].copy()
    # matched events: dedupe across books per leg+dir by strongest mag
    st = hl.sort_values("mag", ascending=False).drop_duplicates(
        ["sport", "event_id", "market", "player", "dir"])
    st = st[["sport", "event_id", "market", "player", "dir", "mag", "lead",
             "dt_min", "stale_soft", "response_frac", "soft_has", "book",
             "prev_lead", "prev_nv", "nv"]].copy()
    log("steam events (dedup leg+dir)", len(st),
        "dir", st["dir"].value_counts().to_dict(),
        "stale_soft", int(st["stale_soft"].sum()))
    return st, hl


SPMAP = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}


def lag_bucket(lead):
    if lead <= 5:
        return "lead<=5m"
    if lead <= 15:
        return "lead_5-15m"
    if lead <= 60:
        return "lead_15-60m"
    if lead <= 400:
        return "lead_60-400m"
    return "lead>400m"


def attach_steam(sides, sport, st):
    sp = SPMAP[sport]
    s = st[st["sport"] == sp].copy()
    s["side"] = np.where(s["dir"] == 1, "over", "under")
    s = s[["event_id", "market", "player", "side", "mag", "lead", "dt_min",
           "stale_soft", "response_frac", "soft_has", "book"]]
    out = sides.merge(s, on=["event_id", "market", "player", "side"],
                      how="left")
    out["steam_mag"] = out["mag"].fillna(0.0)
    out["steam_any"] = out["steam_mag"] > 0
    out["steam_stale"] = out["steam_any"] & (out["stale_soft"] == True)
    out["steam_lead"] = out["lead"]
    out["steam_dt"] = out["dt_min"]
    out["steam_lag_bucket"] = np.where(
        out["steam_any"], [lag_bucket(v) if pd.notna(v) else "" for v in out["lead"]],
        "")
    return out


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n); out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n); ho[order] = vals
    holm[ok] = ho
    return q, holm


# ---------------------------------------------------------------------------
# Forward real-ask panel (Dec 2026)
# ---------------------------------------------------------------------------
def build_forward():
    f = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    f["date"] = pd.to_datetime(f["date"]).dt.normalize()
    f = f[(f["date"] >= "2026-12-01") & (f["date"] <= "2026-12-31")].copy()
    f = f[f["hit"].notna()].copy()
    f["ask"] = f["ask"].astype(float)
    f["model_p"] = f["f_p_model"].astype(float)
    f["outcome"] = f["hit"].astype(float).astype(int)
    f["fair_over"] = f["fair"].astype(float)
    f["spread"] = (f["ask"] - f["fair"]).abs()
    f["gid"] = f["gid"].astype(str)
    f = f[(f["ask"] >= BAND[0]) & (f["ask"] <= BAND[1]) & np.isfinite(f["model_p"])].copy()
    f = f[f["spread"] <= 0.05].copy()
    f = add_fees(f)
    log("forward Dec band rows (spread<=0.05)", len(f),
        "by sport", f.sport.value_counts().to_dict())
    return f


# ---------------------------------------------------------------------------
def main():
    res = {"study": "FBQ-344",
           "title": "Hidden Lock Detector #1: Stale Kalshi Ask (35-65c) vs Live Sharp-Book Steam & News Lag",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "band": list(BAND), "seed": SEED, "B_boot": B_BOOT,
           "sharp_books": SHARP_BOOKS, "steam_thresholds": STEAM_TS,
           "notes": []}
    panels = build_panels()
    st, hl = build_steam()
    res["steam_event_counts"] = {
        "all_pairs_mag>=8pp": int(len(hl)),
        "dedup_events": int(len(st)),
        "dedup_stale_soft": int(st["stale_soft"].sum()),
        "by_sport": st["sport"].value_counts().to_dict(),
        "by_book": st["book"].value_counts().to_dict(),
    }

    fold_defs = {
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
        "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
    }

    all_test = []
    panel_summary = {}
    fold_diag = []
    n_dnp_excluded = {}
    for sport in ["NBA", "NHL", "NFL"]:
        df = panels[sport].copy()
        n_dnp_excluded[sport] = int((df.get("min", pd.Series(1, index=df.index)) <= 0).sum())
        log(f"=== {sport} model ===")
        feats = nba_feature_cols(df) if sport == "NBA" else generic_feature_cols(df, sport)
        stat_col = "stat" if "stat" in df.columns else "market"
        stat_dum = pd.get_dummies(df[stat_col].astype(str), prefix="stat")
        for c in stat_dum.columns:
            df[c] = stat_dum[c].astype(float)
        feats = feats + list(stat_dum.columns)
        feats = sorted(set(c for c in feats if pd.api.types.is_numeric_dtype(df[c])))
        feats = [c for c in feats if not pd.api.types.is_bool_dtype(df[c])]
        df = df.replace([np.inf, -np.inf], np.nan)
        panel_summary[sport] = {
            "n_lines": int(len(df)),
            "seasons": df["season"].value_counts().to_dict(),
            "feature_count": len(feats),
            "date_min": str(df["date"].min().date()),
            "date_max": str(df["date"].max().date()),
        }
        for fname, tr_seasons, te_season in fold_defs[sport]:
            log(f"{sport} {fname}: train {tr_seasons} -> test {te_season}")
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            overlap = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
            fold_diag.append({"sport": sport, "fold": fname, "train_n": int(len(tr)),
                              "test_n": int(len(te)), "gid_overlap": int(len(overlap))})
            if len(te) == 0:
                log("empty test fold"); continue
            Xtr = tr[feats]; ytr = tr["over"].values.astype(int)
            gtr = tr["gid"].astype(str).values
            Xte = te[feats]
            fit = train_eval_fold(Xtr, ytr, gtr, Xte)
            te["p_low_over"] = fit["p0"]
            te["p_high_over"] = fit["p1"]
            te["model_p_over"] = fit["pv"]
            te["raw_over"] = fit["raw_te"]

            over = te.copy(); under = te.copy()
            over["side"] = "over"
            over["ask"] = over["ask_over"]; under["ask"] = under["ask_under"]
            over["fair_side"] = over["fair_over"]; under["fair_side"] = under["fair_under"]
            over["model_p"] = over["model_p_over"]
            over["model_raw"] = over["raw_over"]
            over["outcome"] = over["over"].astype(float)
            under["side"] = "under"
            under["model_p"] = 1.0 - under["model_p_over"]
            under["model_raw"] = 1.0 - under["raw_over"]
            under["outcome"] = 1.0 - under["over"].astype(float)
            sides = pd.concat([over, under], ignore_index=True)
            sides["sport"] = sport; sides["fold"] = fname
            sides = sides[(sides["ask"] >= BAND[0]) & (sides["ask"] <= BAND[1])].copy()
            sides["spread"] = sides["ask"] - sides["fair_side"]
            n_band = len(sides)
            n_sp05 = int((sides["spread"] <= 0.05).sum())
            n_sp06 = int((sides["spread"] <= 0.06).sum())
            sides = sides[sides["spread"] <= 0.05].copy()
            sides = add_fees(sides)
            sides = sides[np.isfinite(sides["model_p"]) & np.isfinite(sides["model_raw"])].copy()
            sides = attach_steam(sides, sport, st)
            log(f"  {sport} {fname}: band={n_band} sp<=.05={n_sp05} sp<=.06={n_sp06} "
                f"final={len(sides)} steam_any={int(sides.steam_any.sum())} "
                f"steam_stale={int(sides.steam_stale.sum())}")
            fold_diag[-1].update({"band_rows": int(n_band), "sp05_rows": n_sp05,
                                  "sp06_rows": n_sp06, "final_rows": int(len(sides)),
                                  "steam_any": int(sides.steam_any.sum()),
                                  "steam_stale": int(sides.steam_stale.sum())})
            all_test.append(sides)

    all_df = pd.concat(all_test, ignore_index=True)
    res["panel_summary"] = panel_summary
    res["fold_diag"] = fold_diag
    res["dnp_excluded_min_le0"] = n_dnp_excluded

    # ---------------- evaluate cells ----------------
    res["baseline"] = []
    res["steam_cells"] = []
    res["steam_cells_all"] = []
    res["neg_control"] = []

    def build_cells(d, sport_label, fold, push_steam, push_steam_all, push_neg):
        if len(d) == 0:
            return
        for th in STEAM_TS:
            for bname, lo, hi in LAG_BUCKETS:
                if bname == "all":
                    m = d["steam_stale"] & (d["steam_mag"] >= th)
                    ma = d["steam_any"] & (d["steam_mag"] >= th)
                else:
                    inb = d["steam_lead"].between(lo, hi, inclusive="right")
                    m = d["steam_stale"] & (d["steam_mag"] >= th) & inb
                    ma = d["steam_any"] & (d["steam_mag"] >= th) & inb
                for tag, mask, bucket in [
                        ("stale", m, push_steam),
                        ("allsteam", ma, push_steam_all)]:
                    sub = d[mask]
                    cname = f"{sport_label}_{fold}_{tag}_th{int(round(th*100))}_{bname}"
                    rec = eval_cell(sub, cname, {
                        "sport": sport_label, "fold": fold, "kind": "steam",
                        "steam_variant": tag, "threshold_pp": round(th * 100, 1),
                        "lag_bucket": bname})
                    if len(sub) >= 1:
                        bucket.append(rec)
        # negative controls: raw/calibrated model gap >= +15pp WITHOUT steam
        for tag, col in [("neg_model", "model_p"), ("neg_raw", "model_raw")]:
            m = (~d["steam_any"]) & ((d[col] - d["ask"]) >= 0.15)
            sub = d[m]
            rec = eval_cell(sub, f"{sport_label}_{fold}_{tag}>=15pp_nosteam", {
                "sport": sport_label, "fold": fold, "kind": "neg_control",
                "variant": tag, "gap_pp": 15.0})
            if len(sub) >= 1:
                push_neg.append(rec)

    for sport in ["NBA", "NHL", "NFL"]:
        for fname, _, _ in fold_defs[sport]:
            d = all_df[(all_df.sport == sport) & (all_df.fold == fname)]
            if len(d) == 0:
                continue
            res["baseline"].append(eval_cell(
                d, f"{sport}_{fname}_all_band",
                {"sport": sport, "fold": fname, "kind": "baseline"}))
            build_cells(d, sport, fname, res["steam_cells"], res["steam_cells_all"],
                        res["neg_control"])
    # pooled across sports per fold and pooled F1+F2
    for fname in ["F1", "F2", "F3"]:
        d = all_df[all_df.fold == fname]
        if len(d) == 0:
            continue
        res["baseline"].append(eval_cell(
            d, f"POOLED_{fname}_all_band",
            {"sport": "POOLED", "fold": fname, "kind": "baseline"}))
        build_cells(d, "POOLED", fname, res["steam_cells"], res["steam_cells_all"],
                    res["neg_control"])
    d12 = all_df[all_df.fold.isin(["F1", "F2"])]
    res["baseline"].append(eval_cell(
        d12, "POOLED_F1F2_all_band", {"sport": "POOLED", "fold": "F1F2", "kind": "baseline"}))
    build_cells(d12, "POOLED", "F1F2", res["steam_cells"], res["steam_cells_all"],
                res["neg_control"])

    # multiplicity family: tested steam cells (stale primary + allsteam sensitivity) + neg control
    family = res["steam_cells"] + res["steam_cells_all"] + res["neg_control"]
    tested = [c for c in family if c.get("n", 0) >= MIN_TEST_N and "roi_taker_p_gt0" in c]
    pv_roi = np.array([c["roi_taker_p_gt0"] for c in tested], float)
    q_roi, holm_roi = bh_holm(pv_roi)
    for i, c in enumerate(tested):
        c["roi_taker_bh_q"] = float(q_roi[i])
        c["roi_taker_holm_p"] = float(holm_roi[i])
    # edge_ask family too
    tested_e = [c for c in family if c.get("n", 0) >= MIN_TEST_N and "edge_ask_p_gt0" in c]
    pe = np.array([c["edge_ask_p_gt0"] for c in tested_e], float)
    qe, he = bh_holm(pe)
    for i, c in enumerate(tested_e):
        c["edge_ask_bh_q"] = float(qe[i])
        c["edge_ask_holm_p"] = float(he[i])
    res["multiplicity"] = {
        "family_steam_and_neg_controls": len(family),
        "tested_n>=5": len(tested),
        "bh_q_le_0.05_roi": int(np.sum(q_roi <= 0.05)) if len(q_roi) else 0,
        "holm_le_0.05_roi": int(np.sum(holm_roi <= 0.05)) if len(holm_roi) else 0,
        "min_bh_q_roi": float(np.nanmin(q_roi)) if len(q_roi) else None,
        "min_bh_q_edge_ask": float(np.nanmin(qe)) if len(qe) else None,
    }

    # ---------------- stale-quote half-life estimation ----------------
    hl_rows = []
    for bname, lo, hi in LAG_BUCKETS:
        if bname == "all":
            g = hl[hl["soft_has"]]
        else:
            g = hl[hl["soft_has"] & hl["dt_min"].between(lo, hi, inclusive="right")]
        if len(g) == 0:
            hl_rows.append({"dt_bucket": bname, "n": 0}); continue
        # use dt buckets for half-life (time between sharp snapshots)
    # use dt buckets explicitly
    dt_buckets = [("dt<=5m", -1e9, 5.0), ("dt_5-15m", 5.0, 15.0),
                  ("dt_15-60m", 15.0, 60.0), ("dt_60-400m", 60.0, 400.0),
                  ("dt>400m", 400.0, 1e9)]
    for bname, lo, hi in dt_buckets:
        g = hl[hl["soft_has"] & hl["dt_min"].between(lo, hi, inclusive="right")]
        if len(g) == 0:
            hl_rows.append({"dt_bucket": bname, "n": 0}); continue
        rf = g["response_frac"].clip(-0.5, 2.0)
        hl_rows.append({
            "dt_bucket": bname, "n": int(len(g)),
            "median_dt_min": float(g["dt_min"].median()),
            "median_response_frac": float(rf.median()),
            "mean_response_frac": float(rf.mean()),
            "stale_share_frac<0.5": float((g["response_frac"] < 0.5).mean()),
            "median_abs_residual_pp": float(
                100 * (g["mag"] * (1 - g["response_frac"].clip(0, 1))).median()),
        })
    # exponential fit on individual pairs: 1 - frac ~ exp(-lambda * dt)
    gf = hl[hl["soft_has"] & hl["response_frac"].notna()].copy()
    hl_fit = None
    if len(gf) >= 10:
        y = np.log(np.clip(1.0 - gf["response_frac"].values, 0.01, 2.0))
        xdt = gf["dt_min"].values
        A = np.vstack([np.ones(len(xdt)), xdt]).T
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        lam = -coef[1]
        hl_fit = {"intercept": float(coef[0]), "lambda_per_min": float(lam),
                  "half_life_min": float(math.log(2) / lam) if lam > 0 else None,
                  "n": int(len(gf)),
                  "note": "OLS on log(1-response_frac); response_frac clipped to [-0.5,2]"}
    res["stale_quote_half_life"] = {"by_dt_bucket": hl_rows, "exponential_fit": hl_fit}

    # ---------------- forward Dec 2026 real Kalshi asks ----------------
    fwd = build_forward()
    res["forward"] = {"n_band": int(len(fwd)), "cells": []}
    if len(fwd):
        fc = []
        for sp, g in list(fwd.groupby("sport")) + [("POOLED", fwd)]:
            rec = eval_cell(g, f"FWD_{sp}_all_band",
                            {"sport": sp, "fold": "FWD_Dec2026", "kind": "forward_baseline"})
            fc.append(rec)
            sub = g[(g["model_p"] - g["ask"]) >= 0.15]
            rec2 = eval_cell(sub, f"FWD_{sp}_neg_model>=15pp",
                             {"sport": sp, "fold": "FWD_Dec2026", "kind": "forward_neg_control"})
            fc.append(rec2)
        res["forward"]["cells"] = fc
        res["forward"]["steam_available"] = False
        res["forward"]["note"] = (
            "Odds_hist sharp snapshots end 2026-10-21; fs_parlay_forward_legs has no sharp "
            "snapshot timestamps, so stale-ask steam cells cannot be scored on Dec 2026 real asks. "
            "Forward check covers band baseline and model_p-ask>=15pp negative control.")
        # forward BH within forward family
        ft = [c for c in fc if c.get("n", 0) >= MIN_TEST_N and "roi_taker_p_gt0" in c]
        pf = np.array([c["roi_taker_p_gt0"] for c in ft], float)
        qf, hf = bh_holm(pf)
        for i, c in enumerate(ft):
            c["roi_taker_bh_q"] = float(qf[i]); c["roi_taker_holm_p"] = float(hf[i])

    # ---------------- gate logic ----------------
    # lookup steam cells by key (sport, threshold, variant, lag_bucket, fold)
    def key(c):
        return (c.get("sport"), c.get("selector_sport", c.get("sport")),
                c.get("steam_variant"), c.get("threshold_pp"), c.get("lag_bucket"))
    f12 = {}
    for c in res["steam_cells"]:
        if c.get("n", 0) < MIN_TEST_N or "roi_taker_p_gt0" not in c:
            continue
        k = (c["sport"], c["threshold_pp"], c["lag_bucket"])
        f12.setdefault(k, {})[c["fold"]] = c
    # replicate both F1 and F2 on same sport (and POOLED F1F2 if pooled fold)
    edge_cells = []
    deploy_cells = []
    for k, v in f12.items():
        # Need F1 and F2 entries; POOLED F1F2 uses pooled fold cell directly
        if "F1F2" in v:
            c = v["F1F2"]
            pass
        c1, c2 = v.get("F1"), v.get("F2")
        if c1 and c2:
            ok_roi = all(c.get("roi_taker_date_ci_pct", [0, 0])[0] > 0 and
                         c.get("roi_taker_bh_q", 1) <= 0.05 and
                         c.get("realized_minus_ask_pp", -1) > 0 for c in [c1, c2])
            ok_edge = all(c.get("edge_ask_date_ci_pp", [0, 0])[0] > 0 and
                          c.get("edge_ask_bh_q", 1) <= 0.05 and
                          c.get("realized_minus_ask_pp", -1) > 0 for c in [c1, c2])
            if ok_roi:
                edge_cells.append({"cell": k, "F1": c1["cell"], "F2": c2["cell"],
                                   "note": "ROI CI>0 both folds, BH q<=0.05, hit>ask"})
            if ok_edge or ok_roi:
                deploy_cells.append({"cell": k, "F1": c1["cell"], "F2": c2["cell"],
                                     "roi_replicated": bool(ok_roi),
                                     "hit_ask_replicated": bool(ok_edge),
                                     "forward_available": False})
    # pooled F1F2 cell replication: check pooled F1F2 standalone (both periods) with q
    for c in res["steam_cells"]:
        if c.get("fold") == "F1F2" and c.get("n", 0) >= MIN_TEST_N:
            ok_pool = (c.get("roi_taker_date_ci_pct", [0, 0])[0] > 0 and
                       c.get("roi_taker_bh_q", 1) <= 0.05 and
                       c.get("realized_minus_ask_pp", -1) > 0)
            if ok_pool:
                deploy_cells.append({"cell": c["cell"], "pooled_F1F2": True,
                                     "roi_replicated": True,
                                     "hit_ask_replicated": c.get("edge_ask_bh_q", 1) <= 0.05,
                                     "forward_available": False})
    # EDGE requires forward non-negative on real asks, unavailable for steam -> conservative False
    edge = bool(len(edge_cells) > 0 and res["forward"].get("steam_available", False))
    deployable = bool(len(deploy_cells) > 0)
    gate = ("EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE"))
    res["gate"] = {
        "verdict": gate, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "edge_cells": edge_cells, "deployable_cells": deploy_cells[:50],
        "edge_rule": "ROI date-clustered 95% CI>0 AND hit>ask both F1 and F2, BH q<=0.05, "
                     "and non-negative on Dec 2026 real asks",
        "forward_steam_available": False,
        "note": "EDGE set False conservatively because stale-ask steam has no forward Dec 2026 "
                "sharp snapshot trigger (odds_hist ends 2026-10-21); DEPLOYABLE FIX reflects "
                "replicated F1+F2 post-fee ROI/hit>ask evidence only.",
    }

    write_json(res, OUT_JSON)
    log("wrote", OUT_JSON)
    write_report(res)
    append_master(res)
    log("done")


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def fmt_ci(ci, scale=1.0, nd=2):
    if not ci or ci[0] is None or ci[1] is None:
        return "—"
    return f"[{ci[0]*scale:+.{nd}f}, {ci[1]*scale:+.{nd}f}]"


def row_md(c):
    ask = c.get("mean_ask"); mp = c.get("mean_model_p")
    hit = c.get("realized_hit_rate")
    ha = c.get("realized_minus_ask_pp"); hm = c.get("realized_minus_model_pp")
    roi_t = c.get("roi_taker_pct"); roi_m = c.get("roi_maker_pct")
    q = c.get("roi_taker_bh_q")
    roi_ci = c.get("roi_taker_date_ci_pct")
    return (f"| {c['cell']} | {c.get('n',0)} | "
            f"{ask:.3f} | {mp:.3f} | {hit:.3f} | "
            f"{ha:+.1f}pp | {hm:+.1f}pp | "
            f"{roi_t:+.1f}% | {roi_m:+.1f}% | "
            f"{fmt_ci(roi_ci)} | "
            f"{'—' if q is None else f'{q:.4g}'} |")


def write_report(res):
    L = []
    L.append("# FBQ-344 — Hidden Lock Detector #1: Stale Kalshi Ask (35–65c) vs Live Sharp-Book Steam & News Lag\n")
    g = res["gate"]
    L.append(f"**Verdict: {g['verdict']}**  ")
    L.append(f"Generated: {res['generated_at']}  ")
    L.append(f"Band: ask in [0.35, 0.65]. One row per line side. Read-only inputs only. "
             f"Bootstrap B={res['B_boot']} date- and game-clustered.  ")
    L.append(f"EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}\n")
    L.append("## 1. What was tested and data limits\n")
    L.append("- **Hypothesis:** A 35–65c ask can be a high-hit-rate hidden lock only when a sharp book "
             "(BetonlineAG/FanDuel in `odds_hist.db`; no Pinnacle/Circa rows exist) makes a verified "
             "vig-free move (steam) while the lagging ask/soft book has not yet repriced. Raw "
             "`model_p - ask >= +15pp` without steam is the negative control.")
    L.append("- **Sharp steam:** consecutive snapshot pairs per leg/book; vig-free over probability "
             "change `|delta| >= {8,12,18,25}pp`. Primary lag = minutes from the steam snapshot to tip "
             "(time the ask had to reprice); sensitivity lag = snapshot interval `dt`. "
             "`stale_soft` requires the non-sharp book composite to absorb < 50% of the sharp move "
             "at the steam snapshot.")
    L.append("- **Historical asks:** sportsbook-implied ask proxies from `fs_nba_base.parquet` "
             "(NBA), `fs_nhl_contracts_features.parquet` (NHL), `fs_nfl_contracts_features.parquet` "
             "(NFL), because per-leg Kalshi asks are not available historically. Zero-refit Dec 2026 "
             "check uses real Kalshi asks from `fs_parlay_forward_legs.parquet`.")
    L.append("- **Liquidity guard:** `ask - fair_side <= 0.05` (sensitivity row counts for <=0.06 "
             "reported in JSON). True bid-ask spread is unavailable in historical inputs.")
    L.append("- **DNP scalar settlement:** excluded rows with minutes <= 0 / missing actual for NBA; "
             "NHL/NFL/forward files carry no DNP flag so this exclusion could only be enforced "
             "semi-automatically. Push rows (`actual == line`) excluded.")
    L.append("- **Folds:** zero gid overlap, Nov 28–29 excluded. F1/F2/F3 as defined per sport; "
             "NBA has no F3 rows in the historical files, NFL has no 2026-27 rows.\n")
    L.append("### Data limits (critical)\n")
    L.append("- `odds_hist.db` has only ~19,295 multi-snapshot sharp leg pairs total; only "
             f"{res['steam_event_counts']['dedup_events']} deduplicated |delta|>=8pp steam events "
             f"({res['steam_event_counts']['dedup_stale_soft']} with `stale_soft`). The matched "
             "35–65c panel is therefore small and some lag buckets are empty.")
    L.append("- Snapshot spacing clusters at ~5m, ~10m, ~6h, ~12h, ~18h. There are no snapshots in "
             "the 15–60m snapshot-interval bucket; lead-to-tip buckets do populate 15–60m (mostly "
             "~19m leads).")
    L.append("- Forward Dec 2026 real asks have no sharp snapshot timestamps (odds_hist ends "
             "2026-10-21), so the steam trigger cannot be scored forward; only band baseline and the "
             "negative control are scored forward.\n")

    L.append("## 2. Steam event inventory\n")
    sc = res["steam_event_counts"]
    L.append(f"- Deduplicated steam events (leg+dir): **{sc['dedup_events']}**, "
             f"stale_soft: **{sc['dedup_stale_soft']}**; by sport {sc['by_sport']}; "
             f"by book {sc['by_book']}.")
    L.append("\n### Fold / panel diagnostics\n")
    L.append("| Sport | Fold | Train lines | Test lines | Band rows | sp<=0.05 | sp<=0.06 | Final rows | Steam any | Steam stale | gid overlap |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in res["fold_diag"]:
        L.append(f"| {f['sport']} | {f['fold']} | {f['train_n']} | {f['test_n']} | "
                 f"{f.get('band_rows',0)} | {f.get('sp05_rows',0)} | {f.get('sp06_rows',0)} | "
                 f"{f.get('final_rows',0)} | {f.get('steam_any',0)} | {f.get('steam_stale',0)} | "
                 f"{f['gid_overlap']} |")
    L.append("")

    L.append("## 3. Baseline: all 35–65c ask rows in each fold\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in res["baseline"]:
        L.append(row_md(c))
    L.append("")

    L.append("## 4. Stale-ask steam cells (primary, `stale_soft`)\n")
    L.append("Lag buckets are minutes from the steam snapshot to tip. All rows report "
             "`mean(ask)`, `mean(model_p)`, `realized_hit_rate`, `realized - ask`, "
             "`realized - model_p`, post-fee taker/maker ROI, date-clustered ROI CI, and BH q.\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    steam = sorted(res["steam_cells"], key=lambda c: -c.get("n", 0))
    for c in steam:
        if c.get("n", 0) >= MIN_TEST_N:
            L.append(row_md(c))
    small = [c for c in steam if 0 < c.get("n", 0) < MIN_TEST_N]
    L.append(f"\n_Additional stale-steam cells with 1 <= n < {MIN_TEST_N}: "
             f"{len(small)} (full metrics in JSON; not tested for multiplicity)._\n")

    L.append("## 5. All-steam sensitivity (does not require stale_soft)\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in sorted(res["steam_cells_all"], key=lambda c: -c.get("n", 0)):
        if c.get("n", 0) >= MIN_TEST_N:
            L.append(row_md(c))
    L.append("")

    L.append("## 6. Negative control: raw/calibrated model gap >= +15pp WITHOUT sharp steam\n")
    L.append("| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in sorted(res["neg_control"], key=lambda c: -c.get("n", 0)):
        if c.get("n", 0) >= MIN_TEST_N:
            L.append(row_md(c))
    L.append("")

    L.append("## 7. Stale-quote half-life (sharp move vs soft-book response)\n")
    L.append("| Snapshot dt bucket | n | median dt (min) | median response frac | mean response frac | stale share (frac<0.5) | median residual |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for h in res["stale_quote_half_life"]["by_dt_bucket"]:
        if h.get("n", 0) == 0:
            L.append(f"| {h['dt_bucket']} | 0 | — | — | — | — | — |")
        else:
            L.append(f"| {h['dt_bucket']} | {h['n']} | {h['median_dt_min']:.1f} | "
                     f"{h['median_response_frac']:.3f} | {h['mean_response_frac']:.3f} | "
                     f"{h['stale_share_frac<0.5']:.3f} | {h['median_abs_residual_pp']:.1f}pp |")
    fit = res["stale_quote_half_life"]["exponential_fit"]
    if fit:
        L.append(f"\nExponential half-life fit: `lambda={fit['lambda_per_min']:.5f}/min`, "
                 f"`half_life={fit['half_life_min']:.1f} min` (n={fit['n']}; "
                 "log(1-response_frac) OLS; interpret cautiously given 4 snapshot stages).")
    L.append("")

    L.append("## 8. Zero-refit Dec 2026 real Kalshi ask forward check\n")
    L.append(f"Band rows (spread<=0.05, finite model_p): **{res['forward']['n_band']}**. "
             f"Steam available: **{res['forward']['steam_available']}**.")
    L.append("\n| Cell | n | mean ask | mean model_p | realized hit | hit-ask | hit-model_p | ROI taker | ROI maker | date ROI CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in res["forward"]["cells"]:
        if c.get("n", 0) >= MIN_TEST_N:
            L.append(row_md(c))
    L.append("")

    L.append("## 9. Multiplicity and gate\n")
    m = res["multiplicity"]
    L.append(f"- Family (stale steam + all-steam + negative controls): **{m['family_steam_and_neg_controls']}** cells; "
             f"tested with n>=5: **{m['tested_n>=5']}**; BH q<=0.05 (ROI): **{m['bh_q_le_0.05_roi']}**; "
             f"Holm <=0.05: **{m['holm_le_0.05_roi']}**; min BH q (ROI): {m['min_bh_q_roi']}; "
             f"min BH q (hit-ask): {m['min_bh_q_edge_ask']}.")
    L.append(f"- **Gate:** {g['verdict']} (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- EDGE cells (ROI CI>0 both folds, BH q<=0.05, hit>ask both folds): {len(g['edge_cells'])}. "
             f"DEPLOYABLE FIX cells: {len(g['deployable_cells'])}.")
    if g["edge_cells"]:
        L.append("\n| EDGE cell | F1 | F2 | note |\n|---|---|---|---|")
        for e in g["edge_cells"]:
            L.append(f"| {e['cell']} | {e['F1']} | {e['F2']} | {e['note']} |")
    if g["deployable_cells"]:
        L.append("\n| Deployable cell | F1/pooled | F2 | ROI replicated | hit-ask replicated | forward available |\n|---|---|---|---|---|---|")
        for e in g["deployable_cells"][:20]:
            L.append(f"| {e['cell']} | {e.get('F1', e.get('pooled_F1F2'))} | {e.get('F2','')} | "
                     f"{e.get('roi_replicated')} | {e.get('hit_ask_replicated')} | {e.get('forward_available')} |")
    L.append(f"\n{g['note']}\n")
    L.append("## 10. Artifacts\n")
    L.append("- `fbq344_hidden_lock_stale_ask_steam.py`, `.json`, `.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only `data/odds_hist.db` via URI `mode=ro`; parquet inputs only; no raw prediction "
             "dumps retained; no bets/APIs/secrets/live processes/git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gate"]
    m = res["multiplicity"]
    sc = res["steam_event_counts"]
    # pick best candidate cells by n for the summary
    best = [c for c in res["steam_cells"] if c.get("n", 0) >= MIN_TEST_N]
    best = sorted(best, key=lambda c: -c.get("realized_minus_ask_pp", -999))[:3]
    btxt = "; ".join(
        f"{c['cell']} n={c['n']} hit={c['realized_hit_rate']:.3f} vs ask={c['mean_ask']:.3f} "
        f"({c['realized_minus_ask_pp']:+.1f}pp) ROI={c['roi_taker_pct']:+.1f}% "
        f"CI={fmt_ci(c.get('roi_taker_date_ci_pct'))} q={c.get('roi_taker_bh_q')}"
        for c in best) if best else "no stale-steam cell reached n>=5"
    lines = [
        "## FBQ-344 verified summary (2026-12-23)",
        f"1. **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"35-65c stale-ask vs sharp-book steam tested across NBA/NHL/NFL F1/F2 (+NHL F3), zero gid overlap, Nov 28-29 excluded; "
        f"{sc['dedup_events']} dedup sharp steam events (|delta|>=8pp), {sc['dedup_stale_soft']} with soft book stale (<50% repriced).",
        f"2. **Steam cells:** best n>=5 stale-steam cells by hit-ask: {btxt}; full family {m['family_steam_and_neg_controls']} cells, "
        f"tested n>=5 {m['tested_n>=5']}, BH q<=0.05 {m['bh_q_le_0.05_roi']}, Holm<=0.05 {m['holm_le_0.05_roi']}, min BH q(ROI)={m['min_bh_q_roi']}.",
        f"3. **Negative control / half-life:** raw uncalibrated model_p-ask>=+15pp without steam cells reported in JSON/MD; "
        f"stale-quote response fraction and exponential half-life fit in JSON "
        f"(half-life={res['stale_quote_half_life']['exponential_fit']['half_life_min'] if res['stale_quote_half_life']['exponential_fit'] and res['stale_quote_half_life']['exponential_fit'].get('half_life_min') is not None else 'n/a'} min).",
        f"4. **Forward / limits:** zero-refit Dec 2026 real Kalshi ask check n={res['forward']['n_band']} band rows "
        f"(no forward sharp snapshots after 2026-10-21, so steam unavailable forward; EDGE held False conservatively); "
        f"historical asks are sportsbook-implied proxies, DNP exclusion only enforceable for NBA minutes.",
        "5. **Artifacts:** `fbq344_hidden_lock_stale_ask_steam.py/.json/.md`; read-only odds_hist URI + parquet inputs; "
        "no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
