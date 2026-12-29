#!/usr/bin/env python3
"""FBQ-348: Unified Hidden Lock Detector & Empirical Hit-Rate Ceiling Audit
in the 35-65c Ask Band.

Research only. Read-only SQLite on data/odds_hist.db via URI mode=ro.
No bets, no trading APIs, no live processes, no secrets.
All outputs under research/freebuff_runs/.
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
import pyarrow.parquet as pq
from scipy.stats import beta as beta_dist
import lightgbm as lgb
from sklearn.isotonic import IsotonicRegression
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
DATA = "/workspace/master-betting/data"
OUT_JSON = os.path.join(HERE, "fbq348_unified_hidden_lock_ceiling_audit.json")
OUT_MD = os.path.join(HERE, "fbq348_unified_hidden_lock_ceiling_audit.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
ODDS_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
SEED = 3482026
B_BOOT = 1000
VA_ROUND = 4
BAND = (0.35, 0.65)
NAIVE_TS = [0.80, 0.85, 0.90, 0.95]
DET_TS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]
BAD_MD = {"11-28", "11-29"}
MIN_CELL_N = 30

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
# Venn-Abers (same PAV construction as FBQ-304)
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
# Fees / metrics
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
    # agg: dict of arrays indexed by cluster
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
    for nm, arr, is_roi in [("hit", hit, False), ("edge_ask", edge_a, False),
                            ("edge_model", edge_m, False),
                            ("roi_taker", roi_t, True), ("roi_maker", roi_m, True)]:
        lo, hi = np.percentile(arr, [2.5, 97.5])
        # one-sided bootstrap p for value <= 0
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
    pl = d["p_low"].values.astype(float)
    k = int(round(hit.sum()))
    dates = pd.to_datetime(d["date"]).dt.normalize()
    weeks = max((dates.max() - dates.min()).days / 7.0, 1.0 / 7.0)
    rec.update({
        "n": n, "n_dates": int(dates.nunique()), "n_games": int(d["gid"].astype(str).nunique()),
        "weeks": round(float(weeks), 3), "volume_per_week": round(float(n / weeks), 2),
        "mean_ask": float(ask.mean()), "mean_model_p": float(mp.mean()),
        "mean_p_low": float(pl.mean()),
        "realized_hit_rate": float(hit.mean()),
        "realized_minus_ask_pp": float(100.0 * (hit - ask).mean()),
        "realized_minus_model_pp": float(100.0 * (hit - mp).mean()),
        "cp95_hit": cp_ci(k, n),
        "brier_ask": float(np.mean((hit - ask) ** 2)),
        "brier_model": float(np.mean((hit - mp) ** 2)),
        "brier_skill_model_vs_ask": float(np.mean((hit - ask) ** 2) - np.mean((hit - mp) ** 2)),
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
            rec["roi_taker_date_ci"] = [100.0 * bd["roi_taker"]["lo"], 100.0 * bd["roi_taker"]["hi"]]
            rec["roi_taker_p_gt0"] = bd["roi_taker"]["p_gt0"]
        if "edge_ask" in bd:
            rec["edge_ask_date_ci_pp"] = [100.0 * bd["edge_ask"]["lo"], 100.0 * bd["edge_ask"]["hi"]]
            rec["edge_ask_p_gt0"] = bd["edge_ask"]["p_gt0"]
        if "hit" in bd:
            rec["hit_date_ci"] = bd["hit"]["lo"], bd["hit"]["hi"]
        if "roi_taker" in bg:
            rec["roi_taker_game_ci"] = [100.0 * bg["roi_taker"]["lo"], 100.0 * bg["roi_taker"]["hi"]]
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
# Model training: pure statistical HGB + cross-fitted Venn-Abers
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
    # train fit for calibration quality reporting (OOF)
    return {"blocks": blocks, "p0": p0, "p1": p1, "pv": pv,
            "raw_te": raw_te, "oof_raw": oof}


# ---------------------------------------------------------------------------
# Load panels
# ---------------------------------------------------------------------------
FORBID_COMMON = {
    "y", "actual", "outcome", "hit", "over", "market_p", "po", "pu", "nv_over",
    "best_po", "best_pu", "has_move", "move", "open_med", "max_span", "open_lead",
    "over_decimal", "under_decimal", "actual_over_decimal", "actual_under_decimal",
    "odds", "fee", "profit_t", "cap_t", "profit_m", "cap_m",
    "ask", "ask_over", "ask_under", "model_p", "model_p_over", "model_raw",
    "p_low", "p_low_over", "p_high_over", "raw_over", "side", "fold",
    "steam_dir", "steam_change", "steam_line_change", "trig_any", "trig_steam",
    "trig_lineup_goalie", "trig_broken_ladder", "trig_injury_usage",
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
             "player", "player_name", "name", "team", "home_team", "away_team",
             "market", "stat", "alt_dir", "modal_line", "modal", "roof", "surface",
             "weekday", "position", "pos", "source", "player_norm"}
    if sport == "NFL":
        # same-game stats are outcomes, not pregame features.
        # route_proxy_prior is byte-identical to current-game route_proxy in this file.
        skip |= {"targets", "carries", "receptions", "receiving_yards", "rushing_yards",
                 "snap_pct", "offense_snaps", "target_share", "air_yards_share",
                 "wopr", "receiving_air_yards", "route_proxy", "route_proxy_prior",
                 "team", "opponent"}
    keep = []
    for c in df.columns:
        if c in skip or c.startswith("p_implied") or c.startswith("alt_line") or c.startswith("hit_") or c.startswith("y_") or c.startswith("p_implied"):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            keep.append(c)
    return keep


def build_panel():
    panels = {}
    # ---- NBA ----
    log("loading NBA base...")
    cols = pq.ParquetFile(os.path.join(HERE, "fs_nba_base.parquet")).schema_arrow.names
    nba = pq.read_table(os.path.join(HERE, "fs_nba_base.parquet"),
                        columns=[c for c in cols]).to_pandas()
    nba["date"] = pd.to_datetime(nba["date_et"]).dt.normalize()
    nba = nba[~nba["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nba["season"] = nba["season"].astype(str)
    nba["over"] = (nba["actual"] > nba["line"]).astype(int)
    nba = nba[nba["actual"] != nba["line"]].copy()
    nba["ask_over"] = nba["po"].astype(float)
    nba["ask_under"] = nba["pu"].astype(float)
    nba["market"] = nba["market"].astype(str)
    panels["NBA"] = nba
    log("NBA rows", len(nba), "seasons", nba.season.value_counts().to_dict())

    # ---- NHL ----
    log("loading NHL contracts...")
    nhl = pq.read_table(os.path.join(HERE, "fs_nhl_contracts_features.parquet")).to_pandas()
    nhl["date"] = pd.to_datetime(nhl["date"]).dt.normalize()
    nhl = nhl[~nhl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nhl["season"] = nhl["season"].astype(str)
    nhl["over"] = nhl["y"].astype(float).astype(int)
    nhl["ask_over"] = 1.0 / nhl["over_decimal"].astype(float)
    nhl["ask_under"] = 1.0 / nhl["under_decimal"].astype(float)
    nhl["market"] = nhl["market"].astype(str)
    nhl = nhl[(nhl["ask_over"] > 0) & (nhl["ask_under"] > 0)].copy()
    panels["NHL"] = nhl
    log("NHL rows", len(nhl), "seasons", nhl.season.value_counts().to_dict())

    # ---- NFL ----
    log("loading NFL contracts...")
    nfl = pq.read_table(os.path.join(HERE, "fs_nfl_contracts_features.parquet")).to_pandas()
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.normalize()
    nfl = nfl[~nfl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nfl["season"] = nfl["season"].astype(str)
    nfl["over"] = nfl["y"].astype(float).astype(int)
    nfl["ask_over"] = 1.0 / nfl["over_decimal"].astype(float)
    nfl["ask_under"] = 1.0 / nfl["under_decimal"].astype(float)
    nfl["market"] = nfl["market"].astype(str)
    nfl = nfl[(nfl["ask_over"] > 0) & (nfl["ask_under"] > 0)].copy()
    panels["NFL"] = nfl
    log("NFL rows", len(nfl), "seasons", nfl.season.value_counts().to_dict())
    return panels


# ---------------------------------------------------------------------------
# Triggers
# ---------------------------------------------------------------------------
def implied_from_american(price):
    price = np.asarray(price, float)
    out = np.where(price < 0, -price / (-price + 100.0), 100.0 / (price + 100.0))
    out = np.where(np.isfinite(price) & (price != 0), out, np.nan)
    return out


def build_steam_table():
    log("building sharp-book steam table from odds_hist (read-only)...")
    con = sqlite3.connect(ODDS_URI, uri=True)
    q = """select sport, event_id, player, market, snapshot_ts, line, over_price, under_price
           from prop_lines
           where book='betonlineag' and sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')"""
    df = pd.read_sql(q, con)
    con.close()
    log("odds_hist sharp rows", len(df))
    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True)
    op = implied_from_american(df["over_price"].values)
    up = implied_from_american(df["under_price"].values)
    df["novig_over"] = op / (op + up)
    df = df.sort_values("snapshot_ts")
    rows = []
    for (sp, ev, pl, mk), g in df.groupby(["sport", "event_id", "player", "market"], sort=False):
        if g["snapshot_ts"].nunique() < 2:
            continue
        first = g[g["snapshot_ts"] == g["snapshot_ts"].min()]
        last = g[g["snapshot_ts"] == g["snapshot_ts"].max()]
        p_first = float(first["novig_over"].mean())
        p_last = float(last["novig_over"].mean())
        l_first = float(first["line"].mean())
        l_last = float(last["line"].mean())
        ch = p_last - p_first
        if ch >= 0.03:
            sd = 1
        elif ch <= -0.03:
            sd = -1
        else:
            sd = 0
        rows.append({"sport_key": sp, "event_id": ev, "player": pl, "market": mk,
                     "steam_dir": sd, "steam_change": ch, "steam_line_change": l_last - l_first})
    st = pd.DataFrame(rows)
    log("steam table legs", len(st), "dir counts", st.steam_dir.value_counts().to_dict() if len(st) else {})
    return st


def add_triggers(sport, d, steam):
    spmap = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}
    d = d.copy()
    # steam
    s = steam[steam["sport_key"] == spmap[sport]][["event_id", "player", "market", "steam_dir", "steam_change"]]
    d = d.merge(s, on=["event_id", "player", "market"], how="left")
    d["steam_dir"] = d["steam_dir"].fillna(0).astype(int)
    # lineup / goalie / usage shock
    lineup = np.zeros(len(d), dtype=bool)
    if sport == "NHL":
        backup = pd.to_numeric(d.get("backup"), errors="coerce").fillna(0).values
        gb2b = pd.to_numeric(d.get("goalie_b2b"), errors="coerce").fillna(0).values
        toi_tr = np.abs(pd.to_numeric(d.get("toi_trend"), errors="coerce").fillna(0).values)
        pp_tr = np.abs(pd.to_numeric(d.get("pp_share_trend"), errors="coerce").fillna(0).values)
        lineup = (backup >= 1) | (gb2b >= 1) | (toi_tr >= 3.0) | (pp_tr >= 0.10)
    d["trig_lineup_goalie"] = lineup
    # broken alt ladder (needs >=3 rungs per event/player/market)
    broken = np.zeros(len(d), dtype=bool)
    if d.groupby(["event_id", "player", "market"]).line.transform("nunique").max() >= 3:
        grp = d.groupby(["event_id", "player", "market"])
        for (ev, pl, mk), g in grp:
            if g["line"].nunique() < 3:
                continue
            agg = g.groupby("line", as_index=False)["market_p"].mean().sort_values("line")
            if len(agg) < 3:
                continue
            iso = IsotonicRegression(increasing=False, out_of_bounds="clip")
            iso.fit(agg["line"].values, agg["market_p"].values)
            fit_map = dict(zip(agg["line"].values, iso.predict(agg["line"].values)))
            res = g["line"].map(fit_map).values - g["market_p"].values  # iso - market_p
            # if over market_p is BELOW ladder fair (iso - p > 0.05) -> over cheap
            br = ((g["side"].values == "over") & (res >= 0.05)) | \
                 ((g["side"].values == "under") & (res <= -0.05))
            broken[g.index.values] = br
    d["trig_broken_ladder"] = broken
    d["trig_injury_usage"] = False  # historical injury files cover only Dec 2026
    d["trig_steam"] = ((d["side"] == "over") & (d["steam_dir"] == 1)) | \
                      ((d["side"] == "under") & (d["steam_dir"] == -1))
    d["trig_any"] = d["trig_steam"] | d["trig_lineup_goalie"] | d["trig_broken_ladder"] | d["trig_injury_usage"]
    return d


# ---------------------------------------------------------------------------
# Forward real-ask panel (F3 / Dec 2026 zero-refit sanity check)
# ---------------------------------------------------------------------------
def build_injury_game_keys():
    keys = set()
    try:
        off = pd.read_csv(os.path.join(HERE, "injury_official_events.csv"), low_memory=False)
        off["game_date"] = pd.to_datetime(off["game_date"]).dt.strftime("%Y-%m-%d")
        bad = {"upgrade_to_available_or_probable", "newly_listed_available", "other_to_available"}
        off = off[(off["status_new"] == "Out") & (~off["transition"].isin(bad))]
        for _, r in off.dropna(subset=["matchup"]).iterrows():
            t = str(r["matchup"]).split("@")
            if len(t) == 2:
                keys.add((r["game_date"], frozenset([t[0], t[1]])))
    except Exception as e:
        log("injury_official err", e)
    try:
        esp = pd.read_csv(os.path.join(HERE, "injury_espn_events.csv"), low_memory=False)
        esp = esp[(esp["status_new"] == "Out") & (esp["transition"] == "newly_listed_out")]
        # ESPN has no matchup; try game date from tip_utc
        # cannot map to teams without matchup -> only used as coverage note
    except Exception as e:
        log("injury_espn err", e)
    return keys


def build_forward(hist_f2_rows):
    log("loading forward real-ask panel...")
    main = pd.read_csv(os.path.join(HERE, "ess003_forward_realask_S1_under_all_props.csv"), low_memory=False)
    main["date"] = pd.to_datetime(main["date"]).dt.normalize()
    main["ask"] = main["p_market"].astype(float)
    main["model_p"] = main["p_model"].astype(float)
    main["outcome"] = main["outcome"].astype(float).astype(int)
    main["gid"] = main["gid"].astype(str)
    main["sport"] = main["sport"].astype(str)
    # frozen Venn-Abers map per sport from historical F2 test (model_p,outcome)
    blocks_by_sport = {}
    for sp, g in hist_f2_rows.groupby("sport"):
        if len(g) >= 50:
            blocks_by_sport[sp] = fit_va(g["model_p"].values, g["outcome"].values)
    if not blocks_by_sport:
        allr = pd.concat(list(hist_f2_rows.values()), ignore_index=True) if isinstance(hist_f2_rows, dict) else hist_f2_rows
        blocks_by_sport["DEFAULT"] = fit_va(allr["model_p"].values, allr["outcome"].values)
    p_low = np.full(len(main), np.nan)
    for sp, blk in blocks_by_sport.items():
        m = main["sport"].values == sp
        if m.any():
            p0, _, _ = venn_interval(blk, main.loc[m, "model_p"].values)
            p_low[m] = p0
    miss = ~np.isfinite(p_low)
    if miss.any():
        blk = next(iter(blocks_by_sport.values()))
        p0, _, _ = venn_interval(blk, main.loc[miss, "model_p"].values)
        p_low[miss] = p0
    main["p_low"] = p_low
    # injury game shock trigger
    keys = build_injury_game_keys()
    def has_injury(row):
        g = row["gid"]
        if len(g) < 13:
            return False
        ds = row["date"].strftime("%Y-%m-%d")
        t1, t2 = g[7:10], g[10:13]
        return (ds, frozenset([t1, t2])) in keys
    main["trig_injury_usage"] = main.apply(has_injury, axis=1)
    main["trig_steam"] = False
    main["trig_broken_ladder"] = False
    main["trig_lineup_goalie"] = False
    main["trig_any"] = main["trig_injury_usage"]
    main = main[(main["ask"] >= BAND[0]) & (main["ask"] <= BAND[1])].copy()
    log("forward band rows", len(main), "injury trig", int(main["trig_injury_usage"].sum()))
    return main, keys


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
    # Holm adjusted p: max_{j<=rank} (n-j+1)*p_(j)
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n); ho[order] = vals
    holm[ok] = ho
    return q, holm


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": "FBQ-348", "generated_at": datetime.now().isoformat(timespec="seconds"),
           "band": list(BAND), "folds": {}, "seed": SEED, "B_boot": B_BOOT,
           "notes": []}
    panels = build_panel()
    steam = build_steam_table()
    res["steam_table_rows"] = int(len(steam))

    fold_defs = {
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
        "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
    }

    all_panel_rows = []
    all_test_rows = []
    selector_cells = []
    decile_cells = []
    trigger_cells = []
    panel_summary = {}
    hist_f2_rows = []

    for sport in ["NBA", "NHL", "NFL"]:
        df = panels[sport]
        log(f"=== {sport} features/model ===")
        if sport == "NBA":
            feats = nba_feature_cols(df)
        else:
            feats = generic_feature_cols(df, sport)
        # add stat dummies
        stat_col = "stat" if "stat" in df.columns else "market"
        stat_dum = pd.get_dummies(df[stat_col].astype(str), prefix="stat")
        for c in stat_dum.columns:
            df[c] = stat_dum[c].astype(float)
        feats = feats + list(stat_dum.columns)
        feats = sorted(set(c for c in feats if pd.api.types.is_numeric_dtype(df[c])))
        feats = [c for c in feats if not pd.api.types.is_bool_dtype(df[c])]
        log(sport, "n_features", len(feats))
        df = df.replace([np.inf, -np.inf], np.nan)
        panel_summary[sport] = {
            "n_lines": int(len(df)),
            "seasons": df["season"].value_counts().to_dict(),
            "feature_count": len(feats),
            "date_min": str(df["date"].min().date()), "date_max": str(df["date"].max().date()),
        }

        for fname, tr_seasons, te_season in fold_defs[sport]:
            log(f"{sport} {fname}: train {tr_seasons} -> test {te_season}")
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            overlap = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
            if overlap:
                log("WARNING gid overlap", len(overlap))
            if len(te) == 0:
                log("empty test fold"); continue
            Xtr = tr[feats]
            ytr = tr["over"].values.astype(int)
            gtr = tr["gid"].astype(str).values
            Xte = te[feats]
            fit = train_eval_fold(Xtr, ytr, gtr, Xte)
            te["p_low_over"] = fit["p0"]
            te["p_high_over"] = fit["p1"]
            te["model_p_over"] = fit["pv"]
            te["raw_over"] = fit["raw_te"]
            if fname == "F2":
                tmp = te[["date", "gid"]].copy()
                tmp["sport"] = sport
                tmp["model_p"] = te["model_p_over"].values
                tmp["outcome"] = te["over"].values.astype(int)
                hist_f2_rows.append(tmp)

            # expand to two sides
            over = te.copy()
            over["side"] = "over"
            over["ask"] = over["ask_over"]
            over["model_p"] = over["model_p_over"]
            over["model_raw"] = over["raw_over"]
            over["p_low"] = over["p_low_over"]
            over["outcome"] = over["over"].astype(float)
            under = te.copy()
            under["side"] = "under"
            under["ask"] = under["ask_under"]
            under["model_p"] = 1.0 - under["model_p_over"]
            under["model_raw"] = 1.0 - under["raw_over"]
            under["p_low"] = 1.0 - under["p_high_over"]
            under["outcome"] = 1.0 - under["over"].astype(float)
            sides = pd.concat([over, under], ignore_index=True)
            sides["sport"] = sport
            sides["fold"] = fname
            sides = sides[(sides["ask"] >= BAND[0]) & (sides["ask"] <= BAND[1])].copy()
            sides = add_triggers(sport, sides, steam)
            sides = add_fees(sides)
            sides = sides[np.isfinite(sides["model_p"]) & np.isfinite(sides["p_low"])].copy()
            log(f"  {sport} {fname} band side rows {len(sides)} "
                f"(dates {sides.date.nunique()}, games {sides.gid.nunique()})")
            res["folds"].setdefault(f"{sport}_{fname}", {
                "sport": sport, "fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
                "gid_overlap": int(len(overlap)), "n_lines_test_season": int(len(te)),
                "n_band_side_rows": int(len(sides)),
                "n_dates": int(sides["date"].nunique()),
                "trigger_rates": {
                    "steam": float(sides["trig_steam"].mean()) if len(sides) else None,
                    "lineup_goalie": float(sides["trig_lineup_goalie"].mean()) if len(sides) else None,
                    "broken_ladder": float(sides["trig_broken_ladder"].mean()) if len(sides) else None,
                    "injury_usage": float(sides["trig_injury_usage"].mean()) if len(sides) else None,
                    "any": float(sides["trig_any"].mean()) if len(sides) else None,
                },
                "within_band": {
                    "mean_ask": float(sides["ask"].mean()) if len(sides) else None,
                    "mean_model_p": float(sides["model_p"].mean()) if len(sides) else None,
                    "realized_hit_rate": float(sides["outcome"].mean()) if len(sides) else None,
                },
            })
            all_test_rows.append(sides)
            meta = {"sport": sport, "fold": fname, "selector": "baseline_all_band"}
            # baseline all band
            selector_cells.append(eval_cell(sides, f"{sport}_{fname}_all_band", meta))

            # naive high-gap selector (calibrated model_p and uncalibrated raw sensitivity)
            for t in NAIVE_TS:
                d = sides[sides["model_p"] >= t]
                selector_cells.append(eval_cell(d, f"{sport}_{fname}_naive_mp>={t}", {
                    "sport": sport, "fold": fname, "selector": "naive_high_gap",
                    "threshold": t}))
                dr = sides[sides["model_raw"] >= t]
                selector_cells.append(eval_cell(dr, f"{sport}_{fname}_naive_raw>={t}", {
                    "sport": sport, "fold": fname, "selector": "naive_high_gap_raw",
                    "threshold": t}))
            # info-triggered detector
            for t in DET_TS:
                d = sides[(sides["trig_any"]) & (sides["p_low"] >= t)]
                selector_cells.append(eval_cell(d, f"{sport}_{fname}_trigger_plow>={t}", {
                    "sport": sport, "fold": fname, "selector": "info_triggered",
                    "threshold": t}))
            # trigger-specific cells
            for tname, tcol in [("steam", "trig_steam"), ("lineup_goalie", "trig_lineup_goalie"),
                                ("broken_ladder", "trig_broken_ladder")]:
                d0 = sides[sides[tcol]]
                trigger_cells.append(eval_cell(d0, f"{sport}_{fname}_{tname}_all", {
                    "sport": sport, "fold": fname, "selector": f"trigger_{tname}"}))
                d1 = sides[(sides[tcol]) & (sides["p_low"] >= 0.60)]
                trigger_cells.append(eval_cell(d1, f"{sport}_{fname}_{tname}_plow>=0.60", {
                    "sport": sport, "fold": fname, "selector": f"trigger_{tname}",
                    "threshold": 0.60}))
            # p_low deciles on this fold's band
            try:
                sides["plow_decile"] = pd.qcut(sides["p_low"], 10, labels=False, duplicates="drop")
                for dec, g in sides.groupby("plow_decile"):
                    decile_cells.append(eval_cell(g, f"{sport}_{fname}_plow_decile_{int(dec)+1}", {
                        "sport": sport, "fold": fname, "selector": "p_low_decile",
                        "decile": int(dec) + 1,
                        "p_low_min": float(g["p_low"].min()), "p_low_max": float(g["p_low"].max())}))
            except Exception as e:
                log("decile err", e)

    # ---------------- pooled OOS ceiling tables (F1+F2 only, all sports) ----------------
    all_df = pd.concat(all_test_rows, ignore_index=True)
    oos12 = all_df[all_df["fold"].isin(["F1", "F2"])].copy()
    log("pooled F1+F2 band rows", len(oos12), "F3 rows", int((all_df.fold == "F3").sum()))

    def decile_table(df, col, label):
        out = []
        try:
            df["_dec"] = pd.qcut(df[col], 10, labels=False, duplicates="drop")
        except Exception:
            return out
        for dec, g in df.groupby("_dec"):
            r = eval_cell(g, f"{label}_decile_{int(dec)+1}", {
                "table": label, "decile": int(dec) + 1,
                "bin_min": float(g[col].min()), "bin_max": float(g[col].max())})
            out.append(r)
        return out

    ceiling_plow = decile_table(oos12, "p_low", "pooled_F1F2_p_low")
    ceiling_model = decile_table(oos12, "model_p", "pooled_F1F2_model_p")
    ceiling_by_sport_plow = []
    for sp, g in oos12.groupby("sport"):
        ceiling_by_sport_plow += decile_table(g, "p_low", f"pooled_F1F2_{sp}_p_low")
    all_band_pooled = eval_cell(oos12, "pooled_F1F2_all_band", {"selector": "baseline_all_band"})

    # best realized-hit cells across all evaluated cells with n>=MIN_CELL_N
    all_eval_cells = selector_cells + trigger_cells + decile_cells + ceiling_plow + ceiling_model + ceiling_by_sport_plow
    qualified = [c for c in all_eval_cells if c.get("n", 0) >= MIN_CELL_N and c.get("realized_hit_rate") is not None
                 and c.get("selector") not in ("baseline_all_band",)]
    # dedupe by cell name
    seen = set(); uniq_q = []
    for c in qualified:
        if c["cell"] in seen:
            continue
        seen.add(c["cell"]); uniq_q.append(c)
    qualified = uniq_q
    best_hit = sorted(qualified, key=lambda c: -c["realized_hit_rate"])[:15]
    ge80 = [c for c in qualified if c["realized_hit_rate"] >= 0.80]
    ge90 = [c for c in qualified if c["realized_hit_rate"] >= 0.90]
    ge80_ci = [c for c in ge80 if c.get("cp95_hit") and c["cp95_hit"][0] is not None and c["cp95_hit"][0] >= 0.80]
    ge90_ci = [c for c in ge90 if c.get("cp95_hit") and c["cp95_hit"][0] is not None and c["cp95_hit"][0] >= 0.90]
    best_cp_lb = sorted([c for c in qualified if c.get("cp95_hit") and c["cp95_hit"][0] is not None],
                        key=lambda c: -c["cp95_hit"][0])[:15]

    # ---------------- multiplicity over all tested selector/trigger/decile cells ----------------
    fam = [c for c in all_eval_cells
           if c.get("n", 0) >= MIN_CELL_N and c.get("selector") not in (None, "baseline_all_band")
           and c.get("roi_taker_p_gt0") is not None]
    # unique by cell
    seen = set(); fam2 = []
    for c in fam:
        if c["cell"] in seen:
            continue
        seen.add(c["cell"]); fam2.append(c)
    fam = fam2
    p_roi = np.array([c["roi_taker_p_gt0"] for c in fam], float)
    p_edge = np.array([c.get("edge_ask_p_gt0", np.nan) for c in fam], float)
    q_roi, h_roi = bh_holm(p_roi)
    q_edge, h_edge = bh_holm(p_edge)
    for i, c in enumerate(fam):
        c["roi_taker_bh_q"] = float(q_roi[i])
        c["roi_taker_holm_p"] = float(h_roi[i])
        c["edge_ask_bh_q"] = float(q_edge[i]) if np.isfinite(q_edge[i]) else None
        c["edge_ask_holm_p"] = float(h_edge[i]) if np.isfinite(h_edge[i]) else None
    roi_survivors = [c for c in fam if c["roi_taker_bh_q"] <= 0.05 and c.get("roi_taker_pct", -1) > 0]
    edge_survivors = [c for c in fam if c.get("edge_ask_bh_q") is not None and c["edge_ask_bh_q"] <= 0.05
                      and c.get("realized_minus_ask_pp", -1) > 0]

    # separation detector vs naive (at matched threshold 0.80) per fold/sport
    sep = []
    for sp in ["NBA", "NHL", "NFL"]:
        for fn in [f for f in fold_defs[sp] if f[0] in ("F1", "F2")]:
            fname = fn[0]
            look = {c["cell"]: c for c in selector_cells}
            det = look.get(f"{sp}_{fname}_trigger_plow>=0.8")
            nai = look.get(f"{sp}_{fname}_naive_mp>=0.8")
            if det and nai:
                sep.append({
                    "sport": sp, "fold": fname,
                    "detector_n": det.get("n", 0), "naive_n": nai.get("n", 0),
                    "detector_hit": det.get("realized_hit_rate"), "naive_hit": nai.get("realized_hit_rate"),
                    "detector_edge_ask_pp": det.get("realized_minus_ask_pp"),
                    "naive_edge_ask_pp": nai.get("realized_minus_ask_pp"),
                    "detector_roi_pct": det.get("roi_taker_pct"), "naive_roi_pct": nai.get("roi_taker_pct"),
                    "detector_model_minus_hit_pp": (None if det.get("mean_model_p") is None or det.get("realized_hit_rate") is None
                                                     else 100 * (det["mean_model_p"] - det["realized_hit_rate"])),
                    "naive_model_minus_hit_pp": (None if nai.get("mean_model_p") is None or nai.get("realized_hit_rate") is None
                                                  else 100 * (nai["mean_model_p"] - nai["realized_hit_rate"])),
                })

    # ---------------- forward Dec 2026 real-ask check ----------------
    hist_f2 = pd.concat(hist_f2_rows, ignore_index=True) if hist_f2_rows else pd.DataFrame()
    fwd, inj_keys = build_forward(hist_f2)
    fwd = add_fees(fwd)
    fwd_cells = []
    fwd_cells.append(eval_cell(fwd, "fwd_dec2026_all_band", {"selector": "baseline_all_band"}))
    for t in NAIVE_TS:
        fwd_cells.append(eval_cell(fwd[fwd["model_p"] >= t], f"fwd_dec2026_naive_mp>={t}",
                                   {"selector": "naive_high_gap", "threshold": t}))
    for t in DET_TS:
        fwd_cells.append(eval_cell(fwd[(fwd["trig_any"]) & (fwd["p_low"] >= t)],
                                   f"fwd_dec2026_trigger_plow>={t}",
                                   {"selector": "info_triggered", "threshold": t}))
    fwd_cells.append(eval_cell(fwd[fwd["trig_any"]], "fwd_dec2026_injury_trigger_all",
                               {"selector": "trigger_injury_usage"}))
    # per-stat corroboration from fbq053 forward files
    fbq053_files = {
        "NBA_pts": "fbq053_evalfwd_dec_NBA_pts_all.csv",
        "NBA_ast": "fbq053_evalfwd_dec_NBA_ast_all.csv",
        "NBA_reb": "fbq053_evalfwd_dec_NBA_reb_all.csv",
        "NBA_tpm": "fbq053_evalfwd_dec_NBA_tpm_all.csv",
        "NHL_points": "fbq053_evalfwd_dec_NHL_points_all.csv",
    }
    fbq053_summary = []
    for nm, fn in fbq053_files.items():
        try:
            d = pd.read_csv(os.path.join(HERE, fn))
            d = d[(d["p_market"] >= BAND[0]) & (d["p_market"] <= BAND[1])].copy()
            fbq053_summary.append({
                "file": fn, "n_band": int(len(d)),
                "mean_ask": float(d["p_market"].mean()) if len(d) else None,
                "mean_model_p": float(d["p_model"].mean()) if len(d) else None,
                "realized_hit_rate": float(d["outcome"].mean()) if len(d) else None,
                "realized_minus_ask_pp": float(100 * (d["outcome"] - d["p_market"]).mean()) if len(d) else None,
                "realized_minus_model_pp": float(100 * (d["outcome"] - d["p_model"]).mean()) if len(d) else None,
            })
        except Exception as e:
            log("fbq053 err", nm, e)

    # ---------------- verdict ----------------
    # EDGE check: detector cell in BOTH F1 and F2 with positive ROI date cluster lower > 0,
    # BH q <=0.05, and forward non-negative.
    edge_hits = []
    for sp in ["NBA", "NHL", "NFL"]:
        for t in DET_TS:
            cells = {c["cell"]: c for c in selector_cells}
            f1 = cells.get(f"{sp}_F1_trigger_plow>={t}")
            f2 = cells.get(f"{sp}_F2_trigger_plow>={t}")
            if not f1 or not f2:
                continue
            ok1 = (f1.get("n", 0) >= MIN_CELL_N and f1.get("roi_taker_date_ci") and f1["roi_taker_date_ci"][0] > 0
                   and f1.get("roi_taker_bh_q", 1) <= 0.05)
            ok2 = (f2.get("n", 0) >= MIN_CELL_N and f2.get("roi_taker_date_ci") and f2["roi_taker_date_ci"][0] > 0
                   and f2.get("roi_taker_bh_q", 1) <= 0.05)
            if ok1 and ok2:
                edge_hits.append({"sport": sp, "threshold": t})
    fwd_det_nonneg = any(
        (c.get("n", 0) > 0 and c.get("roi_taker_pct") is not None and c["roi_taker_pct"] >= 0)
        for c in fwd_cells if c.get("selector") == "info_triggered")
    edge_verdict = bool(edge_hits and fwd_det_nonneg)
    if edge_verdict:
        verdict = "EDGE"
    elif separation_significant_cells := [c for c in edge_survivors if c.get("selector") == "info_triggered"]:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ceiling facts
    n_ge80 = len(ge80); n_ge80_ci = len(ge80_ci)
    n_ge90 = len(ge90); n_ge90_ci = len(ge90_ci)
    best_hit_cell = best_hit[0] if best_hit else None
    best_lb_cell = best_cp_lb[0] if best_cp_lb else None

    # compounding analysis on best verified-style cell with largest CP lower bound
    comp = {"question": "$1 -> $1M compounding rule on the best >=80% / >=90% 35-65c cell",
            "verified_ge80_cells": n_ge80_ci, "verified_ge90_cells": n_ge90_ci,
            "best_cp_lower_bound_cell": best_lb_cell}
    if best_lb_cell:
        lb = best_lb_cell["cp95_hit"][0]
        ask = best_lb_cell["mean_ask"]
        fee = best_lb_cell.get("mean_fee_taker", 0)
        be = ask + fee
        comp.update({"best_lb_hit": lb, "best_cell_mean_ask": ask, "best_cell_mean_taker_fee": fee,
                     "breakeven_price_plus_fee": be,
                     "lower_bound_beats_breakeven": bool(lb > be)})
        if lb > be:
            # fractional Kelly on a binary contract at price ask, full loss on miss
            # net odds b = (1 - ask - fee)/ask (profit per $ staked)
            b = (1.0 - ask - fee) / ask
            f_star = (lb * (1 + b) - 1.0) / b
            f_quarter = max(0.0, 0.25 * f_star)
            g = lb * math.log(1 + f_star * b) + (1 - lb) * math.log(max(1 - f_star, 1e-12))
            comp.update({"kelly_fraction_full": float(f_star), "kelly_fraction_quarter": float(f_quarter),
                         "expected_log_growth_per_bet_full_kelly": float(g),
                         "note": "positive growth only if lower bound is a true probability; check raw CI and replication"})
        else:
            comp.update({"kelly_fraction_full": 0.0, "kelly_fraction_quarter": 0.0,
                         "note": "Lower CP bound does not clear price+fee, so optimal stake is $0; no compounding rule exists."})
    else:
        comp.update({"kelly_fraction_full": 0.0, "note": "No cell with n>=30; no compounding rule exists."})

    # choose representative cells to embed in JSON
    def slim(c):
        return c
    res.update({
        "panel_summary": panel_summary,
        "dataset_limitations": [
            "Historical prices are sportsbook implied probabilities (ask proxies), not Kalshi asks; only the Dec 2026 forward panel has real Kalshi asks.",
            "injury_official_events.csv and injury_espn_events.csv cover only 2026-12-08..2026-12-17, so injury/usage shock trigger is unavailable in F1/F2 historical folds.",
            "Historical NBA/ NHL/NFL book data have one rung per player-market line row; broken alt-ladder trigger is only computable where >=3 rungs exist (some NFL/NHL groups), not for NBA main lines.",
            "Sharp-book steam uses betonlineag snapshots in odds_hist; only events with >=2 snapshots have a non-null trigger.",
            "NCAAB has no historical player-prop prices/outcomes in the supplied files; excluded from the historical panel and noted as unavailable.",
        ],
        "trigger_summary": {
            "steam_rows": int(len(steam)),
            "fold_trigger_rates": {k: v["trigger_rates"] for k, v in res["folds"].items()},
        },
        "selector_cells": selector_cells,
        "trigger_cells": trigger_cells,
        "decile_cells": decile_cells,
        "ceiling": {
            "pooled_F1F2_all_band": all_band_pooled,
            "pooled_F1F2_p_low_deciles": ceiling_plow,
            "pooled_F1F2_model_p_deciles": ceiling_model,
            "pooled_F1F2_by_sport_p_low_deciles": ceiling_by_sport_plow,
            "cells_ge80_hit_n": n_ge80, "cells_ge80_cp_lb_ge80_n": n_ge80_ci,
            "cells_ge90_hit_n": n_ge90, "cells_ge90_cp_lb_ge90_n": n_ge90_ci,
            "best_realized_hit_cells_n_ge30": best_hit[:15],
            "best_cp_lower_bound_cells_n_ge30": best_cp_lb[:15],
        },
        "multiplicity": {
            "family_size": int(len(fam)), "min_bh_q_roi": float(np.nanmin(q_roi)) if len(q_roi) else None,
            "min_holm_p_roi": float(np.nanmin(h_roi)) if len(h_roi) else None,
            "positive_roi_bh_survivors": [c["cell"] for c in roi_survivors],
            "positive_edge_ask_bh_survivors": [c["cell"] for c in edge_survivors],
            "tests": [{k: c.get(k) for k in ("cell", "sport", "fold", "selector", "threshold", "decile", "n",
                                             "realized_hit_rate", "realized_minus_ask_pp", "realized_minus_model_pp",
                                             "roi_taker_pct", "roi_taker_p_gt0", "roi_taker_bh_q",
                                             "roi_taker_holm_p", "edge_ask_bh_q", "edge_ask_holm_p")}
                      for c in fam],
        },
        "separation_detector_vs_naive": sep,
        "forward_dec2026_real_ask": {
            "primary_file": "ess003_forward_realask_S1_under_all_props.csv",
            "n_band": int(len(fwd)), "cells": fwd_cells, "per_stat_fbq053": fbq053_summary,
            "injury_game_keys": int(len(inj_keys)),
            "injury_trigger_rows_band": int(fwd["trig_injury_usage"].sum()),
            "note": "Zero-refit secondary check. p_low is a frozen historical F2 Venn-Abers map applied to forward model_p.",
        },
        "core_question": {
            "exists_verified_ge80_cell": bool(n_ge80_ci > 0),
            "exists_verified_ge90_cell": bool(n_ge90_ci > 0),
            "best_realized_hit_cell": best_hit_cell,
            "best_cp_lower_bound_cell": best_lb_cell,
            "compounding": comp,
        },
        "verdict": verdict,
        "edge_hits": edge_hits,
        "forward_detector_nonneg": bool(fwd_det_nonneg),
    })
    write_json(res, OUT_JSON)
    log("wrote", OUT_JSON)
    return res


if __name__ == "__main__":
    main()
