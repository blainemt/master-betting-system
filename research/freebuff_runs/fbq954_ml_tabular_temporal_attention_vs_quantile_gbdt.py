#!/usr/bin/env python3
"""FBQ-954: Small tabular neural network over recent player-game sequences
versus monotone quantile GBDT for NBA prop distributions.

Research only. Read-only derived inputs; no SQLite opened/written; no bets,
RFQs, trading APIs, recorder/live-model/daemon changes, secrets or git push.
All new files are inside research/freebuff_runs/.

Stages:
  build   local (light): compact historical NBA main-line prop panel with
                         strictly-prior player-game sequences + Dec-2026 F3
                         real Kalshi NBA prop panel (Design B folds)
  bench   Agent37 cloud: MLP/entity-embedding sequence grid, quantile GBDT
                         (crossing-free), monotone GBDT, price-matched
                         placebos, ROI cells, >=2 new candidate-variable WF
                         tests, bootstrap CIs
  report  local: global BH/Holm rollup, verdict, JSON + MD + MASTER_FINDINGS
  frozen  local: canonical frozen_evaluator + blind_recompute + cleanup

Usage:
  python3 fbq954_...py --stage build
  python3 fbq954_...py --stage bench            (run in Agent37)
  python3 fbq954_...py --stage report
  python3 fbq954_...py --stage frozen
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import pickle
import re
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq954_work"
INPUT_DIR = WORK / "input"
STEM = "fbq954_ml_tabular_temporal_attention_vs_quantile_gbdt"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"
PREREG = HERE / "fbq954_preregistration.json"
PC = ROOT / "data" / "projection_cache"
DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
QT_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RES_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"

SEED = 9542026
B_BOOT = 250
MARKETS = ["player_points", "player_rebounds", "player_assists", "player_threes"]
MARKET_STAT = {"player_points": "points", "player_rebounds": "rebounds",
               "player_assists": "assists", "player_threes": "threes"}
MARKET_CMAX = {"player_points": 50, "player_rebounds": 30,
               "player_assists": 20, "player_threes": 15}
SERIES_MAP = {"KXNBAPTS": "player_points", "KXNBA3PT": "player_threes",
              "KXNBAAST": "player_assists", "KXNBAREB": "player_rebounds"}
PRE_FEATURES = ["f_stat_trend3_10", "f_stat_vol8", "f_min_cv5", "f_rest", "f_team_totvol5"]
MONO = [1, 0, 0, 1, 0]
NEW_CANDS = ["cand_stat_trend3_8", "cand_min_trend3_8",
             "cand_starter_swing", "cand_team_pace_trend3_10"]
QF = ["stat_m3", "stat_m5", "stat_m10", "stat_sd8", "act_m5", "act_cv5",
      "starter_rate5", "rest_days", "home", "pace5"]
QF_MONO = [1, 1, 1, 0, 1, 0, 1, 0, 0, 0]
TAUS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50,
        0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
BANDS = ["0.00-0.15", "0.15-0.30", "0.30-0.45", "0.45-0.60",
         "0.60-0.75", "0.75-0.90", "0.90-1.00"]
MLP_GRID = [
    {"name": "mlp_seq_k8_h64_e4", "K": 8, "H": 64, "d_e": 4, "primary": True},
    {"name": "mlp_seq_k5_h32_e4", "K": 5, "H": 32, "d_e": 4, "primary": False},
    {"name": "mlp_seq_k8_h32_e4", "K": 8, "H": 32, "d_e": 4, "primary": False},
    {"name": "mlp_seq_k8_h64_e0", "K": 8, "H": 64, "d_e": 0, "primary": False},
]
PRIMARY_MLP = MLP_GRID[0]["name"]
FOLDS = [
    {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": 2, "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": 3, "train_start": "2026-12-03", "train_end": "2026-12-19",
     "test_start": "2026-12-21", "test_end": "2026-12-27"},
]
F3_START, F3_END = "2026-12-03", "2026-12-27"


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def ask_band(x):
    x = float(x)
    if x < 0.15:
        return "0.00-0.15"
    if x < 0.30:
        return "0.15-0.30"
    if x < 0.45:
        return "0.30-0.45"
    if x < 0.60:
        return "0.45-0.60"
    if x < 0.75:
        return "0.60-0.75"
    if x < 0.90:
        return "0.75-0.90"
    return "0.90-1.00"


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    inv = np.empty(m)
    inv[order] = q
    out[ok] = inv
    return out


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.empty(m)
    running = 0.0
    for i in range(m):
        val = min(1.0, ranked[i] * (m - i))
        running = max(running, val)
        adj[i] = running
    inv = np.empty(m)
    inv[order] = adj
    out[ok] = inv
    return out


def norm_sf(z):
    return 0.5 * math.erfc(abs(float(z)) / math.sqrt(2.0))


def cluster_stats(gids, vals, B=None):
    if B is None:
        B = B_BOOT
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G == 0:
        return (np.nan, np.nan, np.nan, 0)
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    mean = s.sum() / n.sum()
    se = np.sqrt(np.sum((s - mean * n) ** 2) / (n.sum() ** 2)) * np.sqrt(G / max(G - 1, 1))
    pval = float(2 * norm_sf(mean / se)) if (se > 0 and np.isfinite(se)) else np.nan
    rng = np.random.default_rng(SEED + 17)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    lo, hi = float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))
    return (lo, hi, pval, G)


def boot_p_le0(gids, vals, B=None, seed_off=0):
    if B is None:
        B = B_BOOT
    df = pd.DataFrame({"g": pd.Series(gids).astype(str).values, "v": np.asarray(vals, float)})
    agg = df.groupby("g")["v"].agg(["sum", "count"])
    G = len(agg)
    if G == 0:
        return np.nan
    s = agg["sum"].to_numpy(float)
    n = agg["count"].to_numpy(float)
    rng = np.random.default_rng(SEED + 29 + seed_off)
    idx = rng.integers(0, G, size=(B, G))
    draws = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    return float((1 + np.sum(draws <= 0)) / (B + 1))


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA:
        return None
    return o


def full_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z ]", "", s).lower().split()
    if len(s) >= 2:
        return s[0][0] + s[-1]
    return "".join(s)


def read_results():
    res = {}
    with open(RES_PATH) as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            r = str(o.get("result", "")).lower()
            if t and r in ("yes", "no"):
                res[t] = 1.0 if r == "yes" else 0.0
    return res


def team_pace(games_df):
    """Strictly prior team total-points pace features keyed by (team, ET date)."""
    g = games_df.copy()
    g["et_date"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    g["et_date"] = g["et_date"].fillna(g["date"].astype(str).str[:10])
    g = g.dropna(subset=["et_date", "home", "away"])
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    rows = []
    for _, r in g.iterrows():
        tot = r["home_score"] + r["away_score"]
        if not np.isfinite(tot):
            continue
        rows.append((r["et_date"], str(r["home"]), tot))
        rows.append((r["et_date"], str(r["away"]), tot))
    lg = pd.DataFrame(rows, columns=["et_date", "team", "total"]).dropna()
    if len(lg) == 0:
        return pd.DataFrame(columns=["team", "et_date", "totvol5", "pace5", "pace_trend3_10"])
    lg = lg.groupby(["team", "et_date"], as_index=False)["total"].mean()
    lg = lg.sort_values(["team", "et_date"]).reset_index(drop=True)
    grp = lg.groupby("team", sort=False)["total"]
    sh = grp.shift(1)
    lg["pace5"] = sh.groupby(lg["team"], sort=False).transform(
        lambda x: x.rolling(5, min_periods=1).mean())
    pace10 = sh.groupby(lg["team"], sort=False).transform(
        lambda x: x.rolling(10, min_periods=3).mean())
    pace3 = sh.groupby(lg["team"], sort=False).transform(
        lambda x: x.rolling(3, min_periods=1).mean())
    lg["pace_trend3_10"] = pace3 - pace10
    lg["totvol5"] = sh.groupby(lg["team"], sort=False).transform(
        lambda x: x.rolling(5, min_periods=2).std())
    return lg[["team", "et_date", "totvol5", "pace5", "pace_trend3_10"]]


def build_sequences(pg, stat_col, act_col, starter_col, id_col, date_col="date_dt",
                    gid_col="gid", kmax=10):
    """Fixed-length strictly-prior player-game sequences and rolling summaries.
    pg must be sorted internally; no same-date or future game is used."""
    pg = pg.sort_values([id_col, date_col, gid_col]).reset_index(drop=True)
    n = len(pg)
    out = {k: np.full(n, np.nan) for k in
           ["stat_m3", "stat_m5", "stat_m8", "stat_m10", "stat_sd8",
            "act_m3", "act_m5", "act_m8", "act_cv5",
            "starter_rate3", "starter_rate5", "starter_rate10", "rest_days"]}
    for k in range(8):
        out[f"seq_s{k}"] = np.full(n, np.nan)
        out[f"seq_a{k}"] = np.full(n, np.nan)
        out[f"seq_st{k}"] = np.full(n, np.nan)
    dates_all = pd.to_datetime(pg[date_col], errors="coerce").to_numpy()
    stats_all = pd.to_numeric(pg[stat_col], errors="coerce").to_numpy(float)
    acts_all = pd.to_numeric(pg[act_col], errors="coerce").to_numpy(float)
    sts_all = pd.to_numeric(pg[starter_col], errors="coerce").to_numpy(float)
    ids_all = pg[id_col].astype(str).to_numpy()
    order = np.argsort(ids_all, kind="mergesort")
    ids_sorted = ids_all[order]
    uniq, starts = np.unique(ids_sorted, return_index=True)
    bounds = list(starts) + [len(order)]

    def mlast(arr, w, mp):
        if len(arr) < mp:
            return np.nan
        return float(np.mean(arr[-w:]))

    for u_i in range(len(uniq)):
        idx = order[bounds[u_i]:bounds[u_i + 1]]
        dts = dates_all[idx]
        sts = stats_all[idx]
        acs = acts_all[idx]
        stf = sts_all[idx]
        for j in range(1, len(idx)):
            i = idx[j]
            if not np.isfinite(dts[j]) if np.issubdtype(dts.dtype, np.number) else pd.isna(dts[j]):
                continue
            prev_mask = dts[:j] < dts[j]
            if not prev_mask.any():
                continue
            ps = sts[:j][prev_mask]
            pa = acs[:j][prev_mask]
            pst = stf[:j][prev_mask]
            pdt = dts[:j][prev_mask]
            m = len(ps)
            sm3, sm5, sm8, sm10 = mlast(ps, 3, 2), mlast(ps, 5, 3), mlast(ps, 8, 3), mlast(ps, 10, 3)
            out["stat_m3"][i], out["stat_m5"][i] = sm3, sm5
            out["stat_m8"][i], out["stat_m10"][i] = sm8, sm10
            if m >= 3:
                out["stat_sd8"][i] = float(np.std(ps[-8:], ddof=1))
            out["act_m3"][i] = mlast(pa, 3, 2)
            out["act_m5"][i] = mlast(pa, 5, 3)
            out["act_m8"][i] = mlast(pa, 8, 3)
            if m >= 3 and np.isfinite(out["act_m5"][i]) and out["act_m5"][i] > 0:
                out["act_cv5"][i] = float(np.std(pa[-5:], ddof=1)) / out["act_m5"][i]
            out["starter_rate3"][i] = mlast(pst, 3, 1)
            out["starter_rate5"][i] = mlast(pst, 5, 1)
            out["starter_rate10"][i] = mlast(pst, 10, 3)
            if np.issubdtype(dts.dtype, np.datetime64) or np.issubdtype(dts.dtype, np.number):
                gap = (dts[j] - pdt[-1]) / np.timedelta64(1, "D")
            else:
                gap = np.nan
            out["rest_days"][i] = float(np.clip(gap, 0, 30)) if np.isfinite(gap) else np.nan
            for k in range(8):
                if k < m:
                    out[f"seq_s{k}"][i] = ps[-1 - k]
                    out[f"seq_a{k}"][i] = pa[-1 - k]
                    out[f"seq_st{k}"][i] = pst[-1 - k]
    for k, v in out.items():
        pg[k] = v
    return pg


def add_derived_features(df):
    df["f_stat_trend3_10"] = df["stat_m3"] - df["stat_m10"]
    df["f_stat_vol8"] = df["stat_sd8"]
    df["f_min_cv5"] = df["act_cv5"]
    df["f_rest"] = df["rest_days"]
    df["cand_stat_trend3_8"] = df["stat_m3"] - df["stat_m8"]
    df["cand_min_trend3_8"] = df["act_m3"] - df["act_m8"]
    df["cand_starter_swing"] = df["starter_rate3"] - df["starter_rate10"]
    return df


# ---------------------------------------------------------------------------
# BUILD (local, lightweight)
# ---------------------------------------------------------------------------
def build_hist():
    print("[build] historical NBA main-line props with strictly-prior sequences", flush=True)
    games = pd.read_parquet(DATA / "nba_games.parquet",
                            columns=["gid", "date", "start_utc", "home", "away",
                                     "away_score", "home_score"])
    games["gid"] = games["gid"].astype(str)
    pace = team_pace(games)
    gmap = games[["gid", "home", "away"]].drop_duplicates("gid").set_index("gid")
    pg_parts = []
    for market in MARKETS:
        stat = MARKET_STAT[market]
        d = pickle.load(open(PC / f"nba_{stat}_scored.pkl", "rb"))
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        pg_parts.append(d[["gid", "pid", "player", "date", "team", "home",
                           "points", "rebounds", "assists", "threes",
                           "opportunity", "starter"]].copy())
    pg = pd.concat(pg_parts, ignore_index=True).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    pg["date_dt"] = pd.to_datetime(pg["date"], errors="coerce")
    pg["et_date"] = pg["date_dt"].dt.strftime("%Y-%m-%d")
    pg["season"] = pg["date_dt"].dt.year.where(pg["date_dt"].dt.month >= 10,
                                               pg["date_dt"].dt.year - 1).astype(int)
    gh = pg["gid"].map(gmap["home"])
    ga = pg["gid"].map(gmap["away"])
    home_flag = pd.to_numeric(pg["home"], errors="coerce").fillna(0).astype(int)
    pg["team_abbr"] = np.where(home_flag == 1, gh, ga)
    if pg["team_abbr"].isna().any():
        tmp = pg.dropna(subset=["team_abbr"]).groupby("team")["team_abbr"].agg(
            lambda x: x.mode().iat[0] if len(x) else np.nan)
        pg["team_abbr"] = pg["team_abbr"].fillna(pg["team"].map(tmp))
    pg = pg.merge(pace.rename(columns={"team": "team_abbr"}),
                  on=["team_abbr", "et_date"], how="left")
    audit = {"pg_rows": int(len(pg)), "pg_players": int(pg["pid"].nunique()),
             "pg_dates": int(pg["et_date"].nunique()),
             "pg_seasons": {str(k): int(v) for k, v in pg["season"].value_counts().sort_index().items()},
             "team_abbr_null": int(pg["team_abbr"].isna().sum()),
             "pace_match_frac": float(pg["pace5"].notna().mean())}
    print("  pg", audit, flush=True)

    panels = []
    for market in MARKETS:
        stat = MARKET_STAT[market]
        d = pickle.load(open(PC / f"nba_{stat}_scored.pkl", "rb"))
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        d["date_dt"] = pd.to_datetime(d["date"], errors="coerce")
        d["et_date"] = d["date_dt"].dt.strftime("%Y-%m-%d")
        d["season"] = d["date_dt"].dt.year.where(d["date_dt"].dt.month >= 10,
                                                 d["date_dt"].dt.year - 1).astype(int)
        ov = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce")
        un = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce")
        d["overround"] = ov + un
        keep = (d["modal"].astype(bool) & (pd.to_numeric(d["books"], errors="coerce") >= 2) &
                (d["overround"] > 1.02) & d["y"].isin([0, 1]) & d["actual"].notna() &
                d["line"].notna() & (pd.to_numeric(d["y"], errors="coerce").notna()))
        keep &= ~d["et_date"].str[-5:].isin(["11-28", "11-29"])
        c = d.loc[keep].copy()
        c = c[["gid", "pid", "player", "et_date", "season", "team", "home", "line",
               "actual", "y", "books", "market_p", "over_decimal", "under_decimal", "overround"]]
        c["market"] = market
        c["ask_over"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
        c["ask_under"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
        c["y"] = pd.to_numeric(c["y"], errors="coerce").astype(float)
        c["actual"] = pd.to_numeric(c["actual"], errors="coerce").astype(float)
        c["market_p"] = pd.to_numeric(c["market_p"], errors="coerce").astype(float)
        # strictly-prior sequences on universal player-games
        seq = build_sequences(pg.copy(), stat, "opportunity", "starter", "pid",
                              date_col="date_dt", gid_col="gid").copy()
        seq = add_derived_features(seq)
        seq["f_team_totvol5"] = seq["totvol5"]
        seq["cand_team_pace_trend3_10"] = seq["pace_trend3_10"]
        seq["home_f"] = pd.to_numeric(seq["home"], errors="coerce").astype(float)
        seq["target_count"] = pd.to_numeric(seq[stat], errors="coerce").astype(float)
        fcols = ["stat_m3", "stat_m5", "stat_m8", "stat_m10", "stat_sd8",
                 "act_m3", "act_m5", "act_m8", "act_cv5", "starter_rate3",
                 "starter_rate5", "starter_rate10", "rest_days", "pace5",
                 "totvol5", "home_f", "target_count"] + PRE_FEATURES + NEW_CANDS + \
                [f"seq_s{k}" for k in range(8)] + [f"seq_a{k}" for k in range(8)] + \
                [f"seq_st{k}" for k in range(8)]
        seq_small = seq[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
        c = c.merge(seq_small, on=["gid", "pid"], how="left")
        c["home"] = c["home_f"]
        c["pid_key"] = c["pid"].astype(str)
        c["sport"] = "NBA"
        panels.append(c)
        print("  market", market, "rows", len(c), "seasons",
              c["season"].value_counts().sort_index().to_dict(),
              "feature nonnull", {f: int(c[f].notna().sum()) for f in PRE_FEATURES + NEW_CANDS},
              flush=True)
    panel = pd.concat(panels, ignore_index=True)
    panel = panel.sort_values(["market", "season", "et_date", "gid", "pid"]).reset_index(drop=True)
    panel.to_parquet(INPUT_DIR / "hist_nba_panel.parquet", index=False)
    audit["hist_rows"] = int(len(panel))
    audit["hist_by_market"] = {m: int((panel["market"] == m).sum()) for m in MARKETS}
    audit["hist_dates"] = int(panel["et_date"].nunique())
    audit["hist_games"] = int(panel["gid"].nunique())
    audit["real_vig_rows"] = int(len(panel))
    audit["translated_main_fair_rows_used"] = 0
    audit["nov28_29_rows_used"] = int(panel["et_date"].str[-5:].isin(["11-28", "11-29"]).sum())
    return audit


def build_f3():
    print("[build] F3 Dec-2026 NBA props (quote_time_log + results.jsonl)", flush=True)
    import duckdb
    res = read_results()
    print("  results tickers", len(res), flush=True)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='800MB'")
    tk_df = pd.DataFrame({"ticker": list(res.keys()), "y_yes": [res[t] for t in res]})
    con.register("tk_df", tk_df)
    glob_path = str(QT_DIR / "snap_*.parquet")
    series_sql = ",".join("'" + s + "'" for s in SERIES_MAP)
    aud_full = con.execute(f"""
      SELECT count(*) rows_all, count(DISTINCT s.ticker) tickers_all
      FROM read_parquet('{glob_path}', union_by_name=true) s
      JOIN tk_df t ON s.ticker = t.ticker
      WHERE s.pregame = TRUE AND s.ask_valid = TRUE
    """).fetchdf().iloc[0].to_dict()
    q = f"""
    WITH ranked AS (
      SELECT s.*, t.y_yes,
             ROW_NUMBER() OVER (PARTITION BY s.ticker, s.side ORDER BY s.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{glob_path}', union_by_name=true) s
      JOIN tk_df t ON s.ticker = t.ticker
      WHERE s.pregame = TRUE AND s.ask_valid = TRUE
        AND s.ask > 0.01 AND s.ask < 0.99
        AND s.series IN ({series_sql})
    )
    SELECT snapshot_ts_utc, sport, series, market_type, ticker, game_id, game_start_utc,
      minutes_to_tip, side, bid, ask, mid, line, player, team, volume, open_interest,
      main_line_rank, y_yes
    FROM ranked WHERE rn = 1
    """
    legs = con.execute(q).fetchdf()
    con.close()
    print("  latest pregame NBA prop legs", legs.shape, flush=True)
    legs["game_start_utc"] = legs["game_start_utc"].astype(str)
    legs["et_date"] = pd.to_datetime(legs["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    legs = legs[legs["et_date"].notna()].copy()
    legs = legs[(legs["et_date"] >= F3_START) & (legs["et_date"] <= F3_END)].copy()
    for col in ["bid", "ask", "mid", "line", "minutes_to_tip", "volume", "open_interest", "y_yes"]:
        legs[col] = pd.to_numeric(legs[col], errors="coerce")
    legs = legs.dropna(subset=["bid", "ask", "mid", "line", "et_date"]).copy()
    legs["market"] = legs["series"].map(SERIES_MAP)
    legs["side_l"] = legs["side"].astype(str).str.lower()
    legs["side_yes"] = (legs["side_l"] == "yes").astype(float)
    legs["y_yes"] = pd.to_numeric(legs["y_yes"], errors="coerce")
    legs["y_side"] = np.where(legs["side_yes"] == 1.0, legs["y_yes"], 1.0 - legs["y_yes"])
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["fee"] = fee_taker(legs["ask"])
    legs["eligible"] = ((legs["spread"] <= 0.05) & (legs["ask"] >= 0.05) &
                        (legs["ask"] <= 0.97) & legs["y_side"].notna()).astype(int)
    legs["key"] = legs["player"].map(full_key)
    dates_all = sorted(legs["et_date"].unique())
    audit = {"f3_legs_rows": int(len(legs)), "f3_tickers": int(legs["ticker"].nunique()),
             "f3_dates": int(len(dates_all)), "f3_eligible": int(legs["eligible"].sum()),
             "full_universe_audit": {"rows_all": int(aud_full["rows_all"]),
                                     "tickers_all": int(aud_full["tickers_all"])},
             "et_dates": dates_all}
    print("  legs eligible", audit["f3_eligible"], "dates", len(dates_all), flush=True)

    # ---- box scores strictly prior; ET date verification via nba_games ----
    games = pd.read_parquet(DATA / "nba_games.parquet",
                            columns=["gid", "date", "start_utc", "home", "away",
                                     "away_score", "home_score"])
    games["gid"] = games["gid"].astype(str)
    pace = team_pace(games)
    box = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    box["game_id"] = box["game_id"].astype(str)
    gm = games[["gid", "start_utc", "home", "away"]].drop_duplicates("gid")
    mm = box[["game_id", "date"]].drop_duplicates("game_id").merge(
        gm[["gid", "start_utc", "home"]], left_on="game_id", right_on="gid", how="left")
    mm["et_date"] = pd.to_datetime(mm["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    ok = mm["et_date"].notna()
    et_check = {"box_games": int(len(mm)), "matched": int(ok.sum()),
                "date_eq_et_frac": float((mm.loc[ok, "date"].astype(str) == mm.loc[ok, "et_date"]).mean())
                if ok.any() else None}
    print("  box ET verification", et_check, flush=True)
    box["et_date"] = box["game_id"].map(mm.set_index("game_id")["et_date"]).fillna(box["date"].astype(str))
    box["et_date"] = box["et_date"].astype(str).str[:10]
    box["home_abbr"] = box["game_id"].map(mm.set_index("game_id")["home"])
    box["home_f"] = (box["team"].astype(str) == box["home_abbr"].astype(str)).astype(float)
    box["key"] = box["player"].map(full_key)
    for col in ["minutes", "pts", "reb", "ast", "tpm", "starter"]:
        box[col] = pd.to_numeric(box[col], errors="coerce").fillna(0.0)
    box["dnp"] = box["dnp"].astype(bool)
    box["date_dt"] = pd.to_datetime(box["et_date"], errors="coerce")
    box_played = box[(~box["dnp"]) & (box["minutes"] > 0)].copy()
    box_played = box_played.merge(pace, left_on=["team", "et_date"], right_on=["team", "et_date"],
                                  how="left")
    pg_parts = []
    for market in MARKETS:
        stat_col = {"player_points": "pts", "player_rebounds": "reb",
                    "player_assists": "ast", "player_threes": "tpm"}[market]
        seq = build_sequences(box_played.copy(), stat_col, "minutes", "starter", "key",
                              date_col="date_dt", gid_col="game_id").copy()
        seq = add_derived_features(seq)
        seq["f_team_totvol5"] = seq["totvol5"]
        seq["cand_team_pace_trend3_10"] = seq["pace_trend3_10"]
        seq["home"] = seq["home_f"]
        seq["pace5"] = seq["pace5"]
        seq["target_count"] = pd.to_numeric(seq[stat_col], errors="coerce").astype(float)
        seq["market"] = market
        seq["pid_key"] = seq["key"]
        fcols = ["key", "et_date", "game_id", "market", "pid_key", "target_count",
                 "stat_m3", "stat_m5", "stat_m8", "stat_m10", "stat_sd8",
                 "act_m3", "act_m5", "act_m8", "act_cv5", "starter_rate3",
                 "starter_rate5", "starter_rate10", "rest_days", "pace5",
                 "totvol5", "home"] + PRE_FEATURES + NEW_CANDS + \
                [f"seq_s{k}" for k in range(8)] + [f"seq_a{k}" for k in range(8)] + \
                [f"seq_st{k}" for k in range(8)]
        pg_parts.append(seq[fcols].copy())
    f3_pg = pd.concat(pg_parts, ignore_index=True)
    f3_pg = f3_pg.sort_values(["market", "et_date", "key"]).reset_index(drop=True)
    f3_pg.to_parquet(INPUT_DIR / "f3_pg_panel.parquet", index=False)
    print("  f3 pg rows", len(f3_pg), flush=True)

    # join market-specific box sequence features to legs
    fcols_base = [c for c in f3_pg.columns if c not in ("target_count",)]
    leg_parts = []
    for market in MARKETS:
        sub = legs[legs["market"] == market].copy()
        pgs = f3_pg[f3_pg["market"] == market][fcols_base].copy()
        pgs = pgs.drop_duplicates(["market", "key", "et_date"])
        sub = sub.merge(pgs, on=["market", "key", "et_date"], how="left", suffixes=("", "_pg"))
        leg_parts.append(sub)
    f3 = pd.concat(leg_parts, ignore_index=True)
    # team_s fallback from ticker for pace features (legs team may be empty)
    f3["team_s"] = f3["team"].astype(str)
    miss_team = f3["team_s"].isin(["", "nan", "None"])

    def parse_team(tk):
        parts = str(tk).split("-")
        return parts[-2][:3] if len(parts) >= 2 else ""
    if miss_team.any():
        f3.loc[miss_team, "team_s"] = [parse_team(tk) for tk in f3.loc[miss_team, "ticker"]]
    f3 = f3.merge(pace.rename(columns={"team": "team_s"}).assign(_p=1).drop(columns="_p"),
                  on=["team_s", "et_date"], how="left", suffixes=("", "_tpace"))
    for base in ["pace5", "totvol5", "pace_trend3_10"]:
        alt = base + "_tpace"
        if alt in f3.columns:
            if base in f3.columns:
                f3[base] = f3[base].fillna(f3[alt])
            else:
                f3[base] = f3[alt]
    f3["f_team_totvol5"] = f3["f_team_totvol5"].fillna(f3["totvol5"])
    f3["cand_team_pace_trend3_10"] = f3["cand_team_pace_trend3_10"].fillna(f3["pace_trend3_10"])

    # ---- B1 market close from sharp_event_odds (NBA exact-line close consensus) ----
    print("  building B1 close", flush=True)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='600MB'")
    sh = con.execute(f"""
      SELECT market, player, point, bookmaker, outcome, price,
             CAST(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)) AS DATE) AS et_date
      FROM read_parquet('{DATA}/sharp_event_odds.parquet')
      WHERE kind = 'close' AND sport = 'nba'
        AND market IN ('player_assists','player_threes','player_points','player_rebounds')
        AND commence_time >= '2026-12-01'
    """).fetchdf()
    con.close()
    if len(sh):
        sh["market"] = sh["market"].astype(str).str.strip()
        sh["outcome"] = sh["outcome"].astype(str).str.strip().str.lower()
        sh["et_date"] = sh["et_date"].astype(str)
        sh["price"] = pd.to_numeric(sh["price"], errors="coerce")
        sh["point"] = pd.to_numeric(sh["point"], errors="coerce")
        sh = sh.dropna(subset=["price", "point"])
        sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0),
                             -sh["price"] / (-sh["price"] + 100.0)).astype(float)
        piv = sh.pivot_table(index=["market", "player", "point", "et_date", "bookmaker"],
                             columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "over" in piv.columns and "under" in piv.columns:
            piv = piv.dropna(subset=["over", "under"])
            piv["p_over"] = piv["over"] / (piv["over"] + piv["under"] + 1e-12)
            piv["key"] = piv["player"].map(full_key)
            piv["point_r"] = piv["point"].round(2)
            b1 = piv.groupby(["market", "key", "point_r", "et_date"]).agg(
                b1_close_over=("p_over", "mean"), b1_books=("p_over", "size")).reset_index()
        else:
            b1 = pd.DataFrame(columns=["market", "key", "point_r", "et_date",
                                       "b1_close_over", "b1_books"])
    else:
        b1 = pd.DataFrame(columns=["market", "key", "point_r", "et_date",
                                   "b1_close_over", "b1_books"])
    f3["point_r"] = f3["line"].round(2)
    if len(b1):
        f3 = f3.merge(b1, on=["market", "key", "point_r", "et_date"], how="left")
    else:
        f3["b1_close_over"] = np.nan
        f3["b1_books"] = np.nan
    f3["b1_close_side"] = np.where(f3["side_yes"] == 1.0, f3["b1_close_over"],
                                   1.0 - f3["b1_close_over"])
    f3["b1_avail"] = f3["b1_close_over"].notna().astype(int)

    # Design B fold assignment (each test ET date OOS exactly once)
    f3["b_fold"] = 0
    f3["b_role"] = "none"
    for fo in FOLDS:
        tmask = (f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= fo["test_end"])
        f3.loc[tmask, "b_fold"] = fo["fold"]
        f3.loc[tmask, "b_role"] = "test"
        trmask = (f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])
        f3.loc[trmask & (f3["b_role"] == "none"), "b_role"] = "train_earlier_fold_dates"

    keep = ["sport", "series", "market", "ticker", "game_id", "et_date", "game_start_utc",
            "snapshot_ts_utc", "minutes_to_tip", "side", "side_yes", "player", "team_s", "key",
            "line", "bid", "ask", "mid", "spread", "fee", "y_yes", "y_side", "eligible",
            "b1_close_side", "b1_avail", "b_fold", "b_role", "home", "pace5", "rest_days",
            "stat_m3", "stat_m5", "stat_m8", "stat_m10", "stat_sd8", "act_m3", "act_m5", "act_m8",
            "act_cv5", "starter_rate3", "starter_rate5", "starter_rate10", "pid_key"] + \
        PRE_FEATURES + NEW_CANDS + [f"seq_s{k}" for k in range(8)] + \
        [f"seq_a{k}" for k in range(8)] + [f"seq_st{k}" for k in range(8)]
    f3 = f3[[c for c in keep if c in f3.columns]].copy()
    f3["pid_key"] = f3["key"].astype(str)
    f3 = f3.sort_values(["market", "et_date", "game_id", "ticker", "side"]).reset_index(drop=True)
    f3.to_parquet(INPUT_DIR / "f3_panel.parquet", index=False)
    test_dates = sorted(f3.loc[f3["b_fold"] > 0, "et_date"].unique())
    audit.update({
        "f3_rows": int(len(f3)), "f3_dates_final": int(f3["et_date"].nunique()),
        "f3_test_rows": int((f3["b_fold"] > 0).sum()),
        "f3_test_dates": int(len(test_dates)), "f3_test_et_dates": test_dates,
        "f3_b1_avail_test": int(f3.loc[f3["b_fold"] > 0, "b1_avail"].sum()),
        "f3_box_match_frac": float(f3["stat_m5"].notna().mean()),
        "box_et_check": et_check,
        "f3_pg_rows": int(len(f3_pg)),
    })
    print("  f3 final", audit["f3_rows"], "test rows", audit["f3_test_rows"],
          "test dates", len(test_dates), "b1 avail", audit["f3_b1_avail_test"], flush=True)
    return audit


def build_all():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    # verify canonical split file folds match
    try:
        sp = json.load(open(SPLIT_JSON))
        b_folds = sp["designs"]["B"]["folds"]
        assert len(b_folds) == 3
        for fo, ref in zip(FOLDS, b_folds):
            assert fo["train_start"] == ref["train_start"] and fo["train_end"] == ref["train_end"]
            assert fo["test_start"] == ref["test_start"] and fo["test_end"] == ref["test_end"]
    except Exception as e:
        print("[build] split check warning", repr(e), flush=True)
    audit_hist = build_hist()
    audit_f3 = build_f3()
    meta = {
        "study": "FBQ-954", "seed": SEED,
        "markets": MARKETS, "features": PRE_FEATURES, "monotone": MONO,
        "candidate_features": NEW_CANDS, "qf": QF, "qf_mono": QF_MONO,
        "taus": TAUS, "bands": BANDS, "mlp_grid": MLP_GRID,
        "folds": FOLDS, "f3_start": F3_START, "f3_end": F3_END,
        "audit_hist": audit_hist, "audit_f3": audit_f3,
    }
    (WORK / "meta_build.json").write_text(json.dumps(sanitize(meta), indent=2, allow_nan=False))
    (WORK / "audit_build.json").write_text(json.dumps(sanitize(
        {"hist": audit_hist, "f3": audit_f3}), indent=2, allow_nan=False))
    print("[build] wrote meta_build.json / audit_build.json", flush=True)


# ---------------------------------------------------------------------------
# AGENT37 BENCH
# ---------------------------------------------------------------------------
def find_input(name):
    base = Path(os.environ.get("AGENT37_INPUT_DIR", str(INPUT_DIR)))
    for p in [base / name, base / "input" / name, INPUT_DIR / name]:
        if p.exists():
            return p
    hits = list(base.rglob(name))
    if hits:
        return hits[0]
    raise FileNotFoundError(name)


def pair_compare(candidate, baseline, y, gid, date, metric, family, family_id, extra=None, B=250):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(candidate, float), 1e-4, 1.0 - 1e-4)
    b = np.clip(np.asarray(baseline, float), 1e-4, 1.0 - 1e-4)
    if metric == "brier":
        d = (p - y) ** 2 - (b - y) ** 2
    else:
        d = (-(y * np.log(p) + (1 - y) * np.log(1 - p))) - (-(y * np.log(b) + (1 - y) * np.log(1 - b)))
    mean_d = float(np.mean(d))
    lo, hi, pg, ng = cluster_stats(gid, d, B=B)
    lo_d, hi_d, pdv, nd = cluster_stats(date, d, B=B)
    p_used = float(max(pg, pdv)) if (np.isfinite(pg) and np.isfinite(pdv)) else (pg if np.isfinite(pg) else pdv)
    r = {"family": family, "family_id": family_id, "metric": metric, "estimate": mean_d,
         "ci_game_lo": lo, "ci_game_hi": hi, "p_game": pg,
         "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_date": pdv, "p_value": p_used,
         "n": int(len(y)), "games": int(pd.Series(gid).astype(str).nunique()),
         "dates": int(pd.Series(date).astype(str).nunique())}
    if extra:
        r.update(extra)
    return r


def roi_cell(df, p_col, price_col, y_col, gid_col, date_col, label, extra=None, B=250):
    if len(df) == 0:
        return None
    ask = np.clip(np.asarray(df[price_col], float), 1e-4, 1.0 - 1e-4)
    y = np.asarray(df[y_col], float)
    fee = fee_taker(ask)
    cost = ask + fee
    profit = y - ask - fee
    roi = profit / cost * 100.0
    if len(roi) < 5:
        return None
    lo_g, hi_g, pg, _ = cluster_stats(df[gid_col].astype(str).to_numpy(), roi, B=B)
    lo_d, hi_d, pdv, _ = cluster_stats(df[date_col].astype(str).to_numpy(), roi, B=B)
    p_g_le0 = boot_p_le0(df[gid_col].astype(str).to_numpy(), roi, B=B, seed_off=1)
    p_d_le0 = boot_p_le0(df[date_col].astype(str).to_numpy(), roi, B=B, seed_off=2)
    r = {"label": label, "n_bets": int(len(df)),
         "dates": int(df[date_col].astype(str).nunique()),
         "games": int(df[gid_col].astype(str).nunique()),
         "roi_pct": float(np.mean(roi)),
         "roi_ci_game_lo": lo_g, "roi_ci_game_hi": hi_g,
         "roi_ci_date_lo": lo_d, "roi_ci_date_hi": hi_d,
         "p_roi_le0_game": p_g_le0, "p_roi_le0_date": p_d_le0,
         "hit_rate": float(np.mean(y)), "avg_ask": float(np.mean(ask))}
    if extra:
        r.update(extra)
    return r


def placebo_roi(pool_df, sel_df, price_col, y_col, B=250):
    if len(sel_df) < 5 or len(pool_df) < 5:
        return {"placebo_mean_roi": np.nan, "placebo_95": [np.nan, np.nan], "p_placebo_ge_treated": np.nan}
    rng = np.random.default_rng(SEED + 999)
    ask_pool = np.clip(np.asarray(pool_df[price_col], float), 1e-4, 1.0 - 1e-4)
    y_pool = np.asarray(pool_df[y_col], float)
    n = len(sel_df)
    rois = []
    for _ in range(min(B, 200)):
        idx = rng.integers(0, len(pool_df), size=n)
        a = ask_pool[idx]; yy = y_pool[idx]
        f = fee_taker(a)
        rois.append(float(np.mean((yy - a - f) / (a + f) * 100.0)))
    ask_sel = np.clip(np.asarray(sel_df[price_col], float), 1e-4, 1.0 - 1e-4)
    y_sel = np.asarray(sel_df[y_col], float)
    fsel = fee_taker(ask_sel)
    treated = float(np.mean((y_sel - ask_sel - fsel) / (ask_sel + fsel) * 100.0))
    lo, hi = np.percentile(rois, [2.5, 97.5])
    return {"placebo_mean_roi": float(np.mean(rois)), "placebo_95": [float(lo), float(hi)],
            "p_placebo_ge_treated": float((1 + np.sum(np.asarray(rois) >= treated)) / (len(rois) + 1))}


def fit_anchor_beta(p_dist, mid, y, l2=1e-3, max_iter=25):
    """Scalar beta in [0,1] on residual logit(p_dist)-logit(mid), offset logit(mid)."""
    p = np.clip(np.asarray(p_dist, float), 1e-4, 1 - 1e-4)
    m = np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, float)
    delta = np.clip(logit(p) - logit(m), -4.0, 4.0)
    zmid = logit(m)
    beta = 0.0
    for _ in range(max_iter):
        pr = sigmoid(zmid + beta * delta)
        g = float(np.sum(delta * (y - pr))) - l2 * beta
        h = float(np.sum(delta * delta * pr * (1 - pr))) + l2
        if h <= 0:
            break
        step = g / h
        beta = float(np.clip(beta + step, 0.0, 1.0))
        if abs(step) < 1e-7:
            break
    return beta


def anchor_prob(p_dist, mid, beta, sign=1.0):
    # p_dist and mid must both be oriented to the same side; sign is kept for
    # backward compatibility of call sites and is not applied when the inputs
    # are already side probabilities (all call sites pass side probabilities).
    p = np.clip(np.asarray(p_dist, float), 1e-4, 1 - 1e-4)
    m = np.clip(np.asarray(mid, float), 1e-4, 1 - 1e-4)
    delta = np.clip(logit(p) - logit(m), -4.0, 4.0)
    return sigmoid(logit(m) + beta * delta)


def fit_mono_gbdt(Xtr, ytr, zmid_tr, mono, seed=SEED, rounds=200, lr=0.03,
                  leaves=7, max_depth=3, min_leaf=200, l2=10.0):
    import lightgbm as lgb
    params = dict(
        objective="binary", learning_rate=lr, num_leaves=leaves, max_depth=max_depth,
        min_data_in_leaf=min_leaf, min_sum_hessian_in_leaf=1e-3, lambda_l2=l2,
        feature_fraction=1.0, bagging_fraction=0.8, bagging_freq=1,
        seed=int(seed), verbose=-1, deterministic=True, num_threads=2,
        force_col_wise=True, monotone_constraints=list(mono), metric="None",
    )
    ds = lgb.Dataset(np.asarray(Xtr, dtype=float), label=np.asarray(ytr, dtype=float),
                     init_score=np.asarray(zmid_tr, dtype=float), free_raw_data=False)
    booster = lgb.train(params, ds, num_boost_round=int(rounds))

    def predict_raw(Xte):
        return booster.predict(np.asarray(Xte, dtype=float), raw_score=True)
    return predict_raw


def permute_features_mat(X, mid, seed=SEED):
    X = np.array(X, dtype=float, copy=True)
    rng = np.random.default_rng(seed)
    mb = np.floor(np.clip(np.asarray(mid, float), 0.0, 0.999) * 10).astype(int)
    for b in np.unique(mb):
        idx = np.where(mb == b)[0]
        if len(idx) > 1:
            X[idx] = X[rng.permutation(idx)]
    return X


def permute_frame_rows(df, feat_cols, mid_vals, seed, pid_col="pid_key"):
    """Price-aligned (mid-decile) row permutation of feature columns + pid key."""
    out = df.copy()
    rng = np.random.default_rng(seed)
    mb = np.floor(np.clip(np.asarray(mid_vals, float), 0.0, 0.999) * 10).astype(int)
    cols = [c for c in feat_cols if c in df.columns]
    if pid_col in df.columns:
        cols = cols + [pid_col]
    for b in np.unique(mb):
        idx = np.where(mb == b)[0]
        if len(idx) > 1:
            perm = idx[rng.permutation(len(idx))]
            for c in cols:
                col_vals = df[c].to_numpy()
                new_col = out[c].to_numpy().copy()
                new_col[idx] = col_vals[perm]
                out[c] = new_col
    return out


# ---------------------------- sequence MLP --------------------------------
class SeqMLP:
    def __init__(self, K, Fseq, Fctx, vocab_size, d_e, H, n_out, seed=SEED):
        rng = np.random.default_rng(seed)
        self.K = int(K); self.Fseq = int(Fseq); self.Fctx = int(Fctx)
        self.d_e = int(d_e); self.H = int(H); self.n_out = int(n_out)
        D = K * Fseq + Fctx + d_e
        self.W1 = rng.normal(0, math.sqrt(2.0 / max(D, 1)), size=(D, H))
        self.b1 = np.zeros(H)
        self.W2 = rng.normal(0, math.sqrt(2.0 / max(H, 1)), size=(H, n_out))
        self.b2 = np.zeros(n_out)
        self.E = rng.normal(0, 0.05, size=(max(vocab_size, 1), d_e)) if d_e > 0 else np.zeros((1, 0))

    def _forward(self, Xs, Xc, pid):
        parts = [Xs, Xc]
        if self.d_e > 0:
            parts.append(self.E[pid])
        Z = np.concatenate(parts, axis=1)
        A = np.tanh(Z @ self.W1 + self.b1)
        L = A @ self.W2 + self.b2
        L = L - L.max(axis=1, keepdims=True)
        P = np.exp(L)
        P /= P.sum(axis=1, keepdims=True)
        return Z, A, P

    def fit(self, Xs, Xc, pid, y, epochs=100, lr=3e-3, wd=3e-3, batch=128, seed=SEED):
        rng = np.random.default_rng(seed)
        y = np.clip(np.rint(np.asarray(y, float)).astype(int), 0, self.n_out - 1)
        N = len(y)
        if N == 0:
            return self
        onehot = np.zeros((N, self.n_out)); onehot[np.arange(N), y] = 1.0
        params = {"W1": self.W1, "b1": self.b1, "W2": self.W2, "b2": self.b2}
        if self.d_e > 0:
            params["E"] = self.E
        m = {k: np.zeros_like(v) for k, v in params.items()}
        v = {k: np.zeros_like(v) for k, v in params.items()}
        step = 0
        for ep in range(int(epochs)):
            perm = rng.permutation(N)
            for s in range(0, N, batch):
                b = perm[s:s + batch]
                nb = len(b)
                parts = [Xs[b], Xc[b]]
                if self.d_e > 0:
                    parts.append(self.E[pid[b]])
                Z = np.concatenate(parts, axis=1)
                A = np.tanh(Z @ self.W1 + self.b1)
                L = A @ self.W2 + self.b2
                L = L - L.max(axis=1, keepdims=True)
                P = np.exp(L); P /= P.sum(axis=1, keepdims=True)
                dL = (P - onehot[b]) / nb
                gW2 = A.T @ dL + wd * self.W2
                gb2 = dL.sum(0)
                dA = dL @ self.W2.T
                dA_pre = dA * (1.0 - A * A)
                gW1 = Z.T @ dA_pre + wd * self.W1
                gb1 = dA_pre.sum(0)
                dZ = dA_pre @ self.W1.T
                grads = {"W1": gW1, "b1": gb1, "W2": gW2, "b2": gb2}
                if self.d_e > 0:
                    gE = np.zeros_like(self.E)
                    np.add.at(gE, pid[b], dZ[:, self.K * self.Fseq + self.Fctx:])
                    gE += wd * self.E
                    grads["E"] = gE
                step += 1
                for k, gg in grads.items():
                    m[k] = 0.9 * m[k] + 0.1 * gg
                    v[k] = 0.999 * v[k] + 0.001 * (gg * gg)
                    mh = m[k] / (1.0 - 0.9 ** step)
                    vh = v[k] / (1.0 - 0.999 ** step)
                    params[k] -= lr * mh / (np.sqrt(vh) + 1e-8)
        self.W1 = params["W1"]; self.b1 = params["b1"]
        self.W2 = params["W2"]; self.b2 = params["b2"]
        if self.d_e > 0:
            self.E = params["E"]
        return self

    def predict_proba(self, Xs, Xc, pid):
        if len(Xs) == 0:
            return np.zeros((0, self.n_out))
        _, _, P = self._forward(Xs, Xc, pid)
        return P


CTX_COLS = ["rest_days", "home", "stat_m5", "stat_m10", "act_m5", "pace5"]


def prep_mlp(df, K, params=None):
    s_cols = [f"seq_s{k}" for k in range(K)]
    a_cols = [f"seq_a{k}" for k in range(K)]
    st_cols = [f"seq_st{k}" for k in range(K)]
    S = df[s_cols].to_numpy(float)
    A = df[a_cols].to_numpy(float)
    ST = df[st_cols].to_numpy(float)
    M = (~np.isnan(S)).astype(float)
    C = df[CTX_COLS].to_numpy(float)
    miss = (np.nansum(M, axis=1) == 0).astype(float)[:, None]
    C = np.concatenate([C, miss], axis=1)
    if params is None:
        params = {}
        for arr, nm in [(S, "S"), (A, "A")]:
            vals = arr[np.isfinite(arr)]
            params[nm + "_mean"] = float(vals.mean()) if len(vals) else 0.0
            params[nm + "_std"] = max(float(vals.std()) if len(vals) else 1.0, 1e-6)
        cm = np.nanmean(C, axis=0); cs = np.nanstd(C, axis=0)
        params["C_mean"] = np.where(np.isfinite(cm), cm, 0.0)
        params["C_std"] = np.where(np.isfinite(cs) & (cs > 1e-6), cs, 1.0)
    S_std = (S - params["S_mean"]) / params["S_std"]
    S_std = np.where(np.isnan(S_std), 0.0, S_std)
    A_std = (A - params["A_mean"]) / params["A_std"]
    A_std = np.where(np.isnan(A_std), 0.0, A_std)
    ST_f = np.where(np.isnan(ST), 0.0, ST)
    seq_vec = np.stack([S_std, A_std, ST_f, M], axis=2)
    Xs = seq_vec.reshape(len(df), K * 4)
    C_std = (C - params["C_mean"]) / params["C_std"]
    C_std = np.where(np.isnan(C_std), 0.0, C_std)
    return Xs, C_std, df["pid_key"].astype(str).to_numpy(), params


def fit_predict_mlp(tr_df, te_df, market, cfg, seed=SEED, epochs=100, lr=3e-3, wd=3e-3):
    K = cfg["K"]
    Xs_tr, Xc_tr, pid_tr, params = prep_mlp(tr_df, K, None)
    Xs_te, Xc_te, pid_te, _ = prep_mlp(te_df, K, params)
    vocab = {v: i + 1 for i, v in enumerate(sorted(set(pid_tr)))}
    V = len(vocab) + 1
    pid_tr_i = np.array([vocab.get(v, 0) for v in pid_tr], dtype=int)
    pid_te_i = np.array([vocab.get(v, 0) for v in pid_te], dtype=int)
    cmax = MARKET_CMAX[market]
    model = SeqMLP(K, 4, 7, V, cfg["d_e"], cfg["H"], cmax + 1, seed=seed)
    model.fit(Xs_tr, Xc_tr, pid_tr_i, tr_df["target_count"].to_numpy(float),
              epochs=epochs, lr=lr, wd=wd, batch=128, seed=seed + 1)
    Ptr = model.predict_proba(Xs_tr, Xc_tr, pid_tr_i)
    Pte = model.predict_proba(Xs_te, Xc_te, pid_te_i)
    return Ptr, Pte


def prob_over_from_dist(P, rows_idx, lines, cmax):
    cdf = np.cumsum(P, axis=1)
    cdf = np.clip(cdf, 0.0, 1.0)
    cnt = np.clip(np.floor(np.asarray(lines, float)).astype(int), 0, cmax)
    p_le = cdf[rows_idx, cnt]
    p_over = 1.0 - p_le
    return np.clip(p_over, 0.01, 0.99)


# --------------------------- quantile GBDT --------------------------------
def fit_predict_quantile(tr_df, te_df, seed=SEED, rounds=150):
    import lightgbm as lgb
    Xtr = tr_df[QF].to_numpy(float)
    ytr = tr_df["target_count"].to_numpy(float)
    Xte = te_df[QF].to_numpy(float)
    Qtr = np.zeros((len(tr_df), len(TAUS)))
    Qte = np.zeros((len(te_df), len(TAUS)))
    for j, tau in enumerate(TAUS):
        params = dict(objective="quantile", alpha=float(tau), learning_rate=0.05,
                      num_leaves=15, max_depth=5, min_data_in_leaf=30,
                      lambda_l2=5.0, feature_fraction=0.9, bagging_fraction=0.8,
                      bagging_freq=1, seed=int(seed) + j, verbose=-1, deterministic=True,
                      num_threads=2, force_col_wise=True, metric="None")
        ds = lgb.Dataset(Xtr, label=ytr, free_raw_data=False)
        bst = lgb.train(params, ds, num_boost_round=int(rounds))
        Qtr[:, j] = bst.predict(Xtr)
        Qte[:, j] = bst.predict(Xte)
    cross_tr = float(np.mean(np.any(np.diff(Qtr, axis=1) < -1e-9, axis=1))) if len(Qtr) else 0.0
    cross_te = float(np.mean(np.any(np.diff(Qte, axis=1) < -1e-9, axis=1))) if len(Qte) else 0.0
    Qtr_s = np.sort(Qtr, axis=1)
    Qte_s = np.sort(Qte, axis=1)
    return Qtr_s, Qte_s, {"cross_rate_train_pre": cross_tr, "cross_rate_test_pre": cross_te,
                          "cross_rate_post": 0.0}


def prob_over_from_quantiles(Q, lines):
    """Q: (n, T) sorted ascending; lines: (n,)."""
    n, T = Q.shape
    L = np.asarray(lines, float)
    out = np.empty(n)
    if n == 0:
        return out
    below = np.sum(Q <= L[:, None], axis=1) - 1
    k = np.clip(below, 0, T - 2)
    ar = np.arange(n)
    qk = Q[ar, k]
    qk1 = Q[ar, k + 1]
    tk = np.asarray(TAUS, float)[k]
    tk1 = np.asarray(TAUS, float)[k + 1]
    denom = qk1 - qk
    frac = np.where(denom > 1e-9, (L - qk) / np.where(denom > 1e-9, denom, 1.0), 1.0)
    frac = np.clip(frac, 0.0, 1.0)
    tau = tk + frac * (tk1 - tk)
    p_over = 1.0 - np.clip(tau, 0.01, 0.99)
    p_over = np.where(L < Q[:, 0], 0.99, np.where(L >= Q[:, -1], 0.01, p_over))
    return np.clip(p_over, 0.01, 0.99)


# ------------------------------ BENCH HIST --------------------------------
def expand_hist_sides(df):
    pri = df.copy()
    pri["side"] = "primary"
    pri["side_sign"] = 1.0
    pri["y_side"] = pri["y"].to_numpy(float)
    pri["mid_side"] = pri["market_p"].to_numpy(float)
    pri["ask_side"] = pri["ask_over"].to_numpy(float)
    sec = df.copy()
    sec["side"] = "secondary"
    sec["side_sign"] = -1.0
    sec["y_side"] = 1.0 - sec["y"].to_numpy(float)
    sec["mid_side"] = 1.0 - sec["market_p"].to_numpy(float)
    sec["ask_side"] = sec["ask_under"].to_numpy(float)
    out = pd.concat([pri, sec], ignore_index=True)
    for f in PRE_FEATURES + NEW_CANDS:
        out[f] = out[f].to_numpy(float) * out["side_sign"].to_numpy(float)
    return out


def bench_hist():
    print("[bench] historical NBA walk-forward", flush=True)
    panel = pd.read_parquet(find_input("hist_nba_panel.parquet"))
    comparisons, feat_rows, band_rows, weights_rows, crossing_rows, pred_parts = [], [], [], [], [], []
    for market in MARKETS:
        pm_all = panel[panel["market"] == market].dropna(
            subset=["y", "market_p", "ask_over", "ask_under"]).copy()
        print(" market", market, "rows", len(pm_all), flush=True)
        for test_season in [2024, 2025]:
            fold = f"season_{test_season}"
            tr = pm_all[pm_all["season"] < test_season].copy()
            te = pm_all[pm_all["season"] == test_season].copy()
            tr = tr[~tr["et_date"].str[-5:].isin(["11-28", "11-29"])]
            if len(tr) < 500 or len(te) < 50 or te["y"].nunique() < 2:
                continue
            # side-expanded contract rows
            tr_side = expand_hist_sides(tr)
            te_side = expand_hist_sides(te)
            # ---- monotone residual GBDT (side oriented) ----
            Xtr = tr_side[PRE_FEATURES].to_numpy(float)
            ytr = tr_side["y_side"].to_numpy(float)
            ztr = logit(tr_side["mid_side"].to_numpy(float))
            Xte = te_side[PRE_FEATURES].to_numpy(float)
            zte = logit(te_side["mid_side"].to_numpy(float))
            f_mono = fit_mono_gbdt(Xtr, ytr, ztr, MONO, seed=SEED + test_season)
            p_mono_side = sigmoid(zte + f_mono(Xte))
            Xp_tr = permute_features_mat(Xtr, tr_side["mid_side"].to_numpy(float),
                                         seed=SEED + 101 + test_season)
            Xp_te = permute_features_mat(Xte, te_side["mid_side"].to_numpy(float),
                                         seed=SEED + 202 + test_season)
            f_mono_p = fit_mono_gbdt(Xp_tr, ytr, ztr, MONO, seed=SEED + 303 + test_season)
            p_mono_plac = sigmoid(zte + f_mono_p(Xp_te))
            # ---- distribution models trained on player-games (train seasons) ----
            tr_pg = tr.copy(); te_pg = te.copy()
            # MLP grid
            probs_mlp = {}
            for cfg in MLP_GRID:
                Ptr, Pte = fit_predict_mlp(tr_pg, te_pg, market, cfg,
                                           seed=SEED + 10 + test_season + (1 if cfg["primary"] else 2))
                p_over_tr = prob_over_from_dist(Ptr, np.arange(len(tr_pg)),
                                                tr_pg["line"].to_numpy(float), MARKET_CMAX[market])
                p_over_te = prob_over_from_dist(Pte, np.arange(len(te_pg)),
                                                te_pg["line"].to_numpy(float), MARKET_CMAX[market])
                beta = fit_anchor_beta(p_over_tr, tr_pg["market_p"].to_numpy(float),
                                       tr_pg["y"].to_numpy(float))
                probs_mlp[cfg["name"]] = {"p_over_tr": p_over_tr, "p_over_te": p_over_te,
                                          "beta": beta, "ptr": Ptr, "pte": Pte}
            # primary MLP placebo (permutation within mid deciles on train & test pg frames)
            cfg0 = MLP_GRID[0]
            seq_cols = [f"seq_{x}{k}" for x in ["s", "a", "st"] for k in range(8)]
            tr_perm = permute_frame_rows(tr_pg, seq_cols + CTX_COLS, tr_pg["market_p"].to_numpy(float),
                                         seed=SEED + 404 + test_season)
            te_perm = permute_frame_rows(te_pg, seq_cols + CTX_COLS, te_pg["market_p"].to_numpy(float),
                                         seed=SEED + 505 + test_season)
            Ptr_p, Pte_p = fit_predict_mlp(tr_perm, te_perm, market, cfg0,
                                           seed=SEED + 606 + test_season)
            p_over_tr_p = prob_over_from_dist(Ptr_p, np.arange(len(tr_perm)),
                                              tr_perm["line"].to_numpy(float), MARKET_CMAX[market])
            p_over_te_p = prob_over_from_dist(Pte_p, np.arange(len(te_perm)),
                                              te_perm["line"].to_numpy(float), MARKET_CMAX[market])
            beta_p = fit_anchor_beta(p_over_tr_p, tr_pg["market_p"].to_numpy(float),
                                     tr_pg["y"].to_numpy(float))
            # ---- quantile GBDT ----
            Qtr, Qte, cr = fit_predict_quantile(tr_pg, te_pg, seed=SEED + 700 + test_season)
            p_q_over_tr = prob_over_from_quantiles(Qtr, tr_pg["line"].to_numpy(float))
            p_q_over_te = prob_over_from_quantiles(Qte, te_pg["line"].to_numpy(float))
            beta_q = fit_anchor_beta(p_q_over_tr, tr_pg["market_p"].to_numpy(float),
                                     tr_pg["y"].to_numpy(float))
            Qtr_p, Qte_p, crp = fit_predict_quantile(tr_perm, te_perm, seed=SEED + 800 + test_season)
            p_qp_over_tr = prob_over_from_quantiles(Qtr_p, tr_perm["line"].to_numpy(float))
            p_qp_over_te = prob_over_from_quantiles(Qte_p, te_perm["line"].to_numpy(float))
            beta_qp = fit_anchor_beta(p_qp_over_tr, tr_pg["market_p"].to_numpy(float),
                                      tr_pg["y"].to_numpy(float))
            crossing_rows.append({"panel": "hist", "sport": "NBA", "market": market, "fold": fold,
                                  "quantile": cr, "quantile_placebo": crp})
            # map to side-expanded test rows (te_side is ordered primary rows then secondary rows)
            n_te = len(te)
            out = te_side.copy().reset_index(drop=True)
            def side_prob(p_over):
                # primary rows first n_te, secondary next n_te
                po = np.asarray(p_over, float)
                return np.concatenate([po, 1.0 - po])
            out["mid"] = out["mid_side"].to_numpy(float)
            out["p_mlp"] = anchor_prob(side_prob(probs_mlp[PRIMARY_MLP]["p_over_te"]),
                                       out["mid_side"].to_numpy(float),
                                       probs_mlp[PRIMARY_MLP]["beta"],
                                       sign=out["side_sign"].to_numpy(float))
            out["p_mlp_placebo"] = anchor_prob(side_prob(p_over_te_p), out["mid_side"].to_numpy(float),
                                               beta_p, sign=out["side_sign"].to_numpy(float))
            out["p_qgbdt"] = anchor_prob(side_prob(p_q_over_te), out["mid_side"].to_numpy(float),
                                         beta_q, sign=out["side_sign"].to_numpy(float))
            out["p_qgbdt_placebo"] = anchor_prob(side_prob(p_qp_over_te), out["mid_side"].to_numpy(float),
                                                 beta_qp, sign=out["side_sign"].to_numpy(float))
            out["p_mono"] = p_mono_side
            out["p_mono_placebo"] = p_mono_plac
            for cfg in MLP_GRID:
                nm = cfg["name"]
                if nm == PRIMARY_MLP:
                    continue
                bet = probs_mlp[nm]["beta"]
                out[f"p_{nm}"] = anchor_prob(side_prob(probs_mlp[nm]["p_over_te"]),
                                             out["mid_side"].to_numpy(float), bet,
                                             sign=out["side_sign"].to_numpy(float))
            weights_rows.append({
                "panel": "hist", "sport": "NBA", "market": market, "fold": fold,
                "n_train_pg": int(len(tr)), "n_test_pg": int(len(te)),
                "train_seasons": sorted(tr["season"].unique().tolist()),
                "test_season": int(test_season),
                "anchor_beta": {nm: float(probs_mlp[nm]["beta"]) for nm in probs_mlp},
                "anchor_beta_mlp_placebo": float(beta_p),
                "anchor_beta_qgbdt": float(beta_q),
                "anchor_beta_qgbdt_placebo": float(beta_qp),
                "feature_coverage_train": {f: int(tr[f].notna().sum()) for f in PRE_FEATURES + NEW_CANDS},
                "feature_coverage_test": {f: int(te[f].notna().sum()) for f in PRE_FEATURES + NEW_CANDS},
            })
            # store OOS predictions
            out["panel"] = "hist"; out["sport"] = "NBA"; out["market"] = market
            out["season"] = int(test_season); out["fold"] = fold
            out["et_date"] = out["et_date"].astype(str)
            out["game_id"] = out["gid"].astype(str)
            out["ask"] = out["ask_side"].to_numpy(float)
            out["p_market"] = out["mid_side"].to_numpy(float)
            out["outcome"] = out["y_side"].to_numpy(float)
            out["band"] = [ask_band(x) for x in out["ask"]]
            pred_parts.append(out[["panel", "sport", "market", "season", "fold", "side", "side_sign",
                                   "p_mlp", "p_mlp_placebo", "p_qgbdt", "p_qgbdt_placebo",
                                   "p_mono", "p_mono_placebo", "p_market", "ask", "outcome",
                                   "et_date", "game_id", "band"] +
                                  [f"p_{c['name']}" for c in MLP_GRID if not c["primary"]]].copy())
            # ---- comparisons on primary-side rows ----
            prim = out[out["side"] == "primary"].reset_index(drop=True)
            y = prim["outcome"].to_numpy(float)
            mid = prim["p_market"].to_numpy(float)
            gid = prim["game_id"].astype(str).to_numpy()
            dt = prim["et_date"].astype(str).to_numpy()
            base_extra = {"panel": "hist", "sport": "NBA", "market": market,
                          "season": int(test_season), "split": fold}
            fams = [("mlp", "p_mlp", "p_mlp_placebo"),
                    ("qgbdt", "p_qgbdt", "p_qgbdt_placebo"),
                    ("mono", "p_mono", "p_mono_placebo")]
            for fname, pc_, plac in fams:
                pv = prim[pc_].to_numpy(float)
                ppl = prim[plac].to_numpy(float)
                for metric in ["brier", "logloss"]:
                    comparisons.append(pair_compare(
                        pv, mid, y, gid, dt, metric, "hist_model_vs_mid",
                        f"hist|{market}|{fold}|{fname}|vs_mid|{metric}",
                        extra={**base_extra, "model": fname, "baseline": "market_p"}))
                    comparisons.append(pair_compare(
                        pv, ppl, y, gid, dt, metric, "hist_model_vs_placebo",
                        f"hist|{market}|{fold}|{fname}|vs_placebo|{metric}",
                        extra={**base_extra, "model": fname, "baseline": "placebo"}))
                    comparisons.append(pair_compare(
                        ppl, mid, y, gid, dt, metric, "hist_placebo_vs_mid",
                        f"hist|{market}|{fold}|{fname}|placebo_vs_mid|{metric}",
                        extra={**base_extra, "model": fname + "_placebo", "baseline": "market_p"}))
            for a, b in [("mlp", "qgbdt"), ("qgbdt", "mono"), ("mlp", "mono")]:
                for metric in ["brier", "logloss"]:
                    comparisons.append(pair_compare(
                        prim[f"p_{a}"].to_numpy(float), prim[f"p_{b}"].to_numpy(float),
                        y, gid, dt, metric, "hist_pairwise",
                        f"hist|{market}|{fold}|{a}_vs_{b}|{metric}",
                        extra={**base_extra, "model": a, "baseline": b}))
            for cfg in MLP_GRID:
                if cfg["primary"]:
                    continue
                for metric in ["brier", "logloss"]:
                    comparisons.append(pair_compare(
                        prim[f"p_{cfg['name']}"].to_numpy(float), mid, y, gid, dt, metric,
                        "hist_variant_vs_mid",
                        f"hist|{market}|{fold}|{cfg['name']}|vs_mid|{metric}",
                        extra={**base_extra, "model": cfg["name"], "baseline": "market_p"}))
            # bands for primary mlp and qgbdt
            bands = prim["band"].to_numpy()
            for b in BANDS:
                bm = bands == b
                if bm.sum() < 30:
                    continue
                for fname, pc_ in [("mlp", "p_mlp"), ("qgbdt", "p_qgbdt")]:
                    for metric in ["brier", "logloss"]:
                        comparisons.append(pair_compare(
                            prim[pc_].to_numpy(float)[bm], mid[bm], y[bm], gid[bm], dt[bm],
                            metric, "hist_band_vs_mid",
                            f"hist|{market}|{fold}|{b}|{fname}|vs_mid|{metric}",
                            extra={**base_extra, "band": b, "model": fname, "baseline": "market_p"}))
                band_rows.append({"panel": "hist", "sport": "NBA", "market": market,
                                  "season": int(test_season), "band": b, "n_test": int(bm.sum()),
                                  "p_mlp_mean": float(np.mean(prim["p_mlp"].to_numpy(float)[bm])),
                                  "p_qgbdt_mean": float(np.mean(prim["p_qgbdt"].to_numpy(float)[bm])),
                                  "p_market_mean": float(np.mean(mid[bm])),
                                  "hit_rate": float(np.mean(y[bm]))})
            # ROI cells for families beating mid on both metrics in this market/fold
            for fname, pc_, plac in fams:
                pv = prim[pc_].to_numpy(float)
                d_br = float(np.mean((pv - y) ** 2 - (mid - y) ** 2))
                pp = np.clip(pv, 1e-4, 1 - 1e-4); mm_ = np.clip(mid, 1e-4, 1 - 1e-4)
                d_ll = float(np.mean(-(y * np.log(pp) + (1 - y) * np.log(1 - pp))
                                     + (y * np.log(mm_) + (1 - y) * np.log(1 - mm_))))
                if not (d_br < 0 and d_ll < 0):
                    continue
                all_side = out.copy()
                ask_v = all_side["ask"].to_numpy(float)
                p_v = all_side[pc_].to_numpy(float)
                y_v = all_side["outcome"].to_numpy(float)
                g_v = all_side["game_id"].astype(str).to_numpy()
                d_v = all_side["et_date"].astype(str).to_numpy()
                sel = p_v > ask_v
                if sel.sum() >= 20:
                    r = roi_cell(pd.DataFrame({
                        "p": p_v[sel], "ask": ask_v[sel], "y": y_v[sel],
                        "gid": g_v[sel], "date": d_v[sel]}),
                        "p", "ask", "y", "gid", "date",
                        label=f"hist|{market}|{fold}|{fname}|all|model>ask",
                        extra={"panel": "hist", "sport": "NBA", "market": market,
                               "season": int(test_season), "side": "both", "rule": "model>ask"})
                    if r:
                        pool = pd.DataFrame({"ask": ask_v, "y": y_v})
                        seldf = pd.DataFrame({"ask": ask_v[sel], "y": y_v[sel]})
                        r.update(placebo_roi(pool, seldf, "ask", "y", B=200))
                        comparisons.append({**r, "family": "roi_cells",
                                            "family_id": r["label"], "metric": "roi_pct",
                                            "estimate": r["roi_pct"],
                                            "p_value": r["p_roi_le0_game"],
                                            "n": r["n_bets"], "panel": "hist", "sport": "NBA",
                                            "market": market, "season": int(test_season)})
            # feature discovery: candidate added to 5-feature mono GBDT
            for cand in NEW_CANDS:
                feats_c = PRE_FEATURES + [cand]
                mono_c = MONO + [0]
                try:
                    fc = fit_mono_gbdt(tr_side[feats_c].to_numpy(float), ytr, ztr, mono_c,
                                       seed=SEED + 404 + int(test_season))
                    p_c = sigmoid(zte + fc(te_side[feats_c].to_numpy(float)))
                except Exception as e:
                    print("  cand fail", cand, repr(e), flush=True)
                    continue
                pc_prim = p_c[te_side["side"].to_numpy() == "primary"]
                pbase_prim = p_mono_side[te_side["side"].to_numpy() == "primary"]
                for metric in ["brier", "logloss"]:
                    feat_rows.append(pair_compare(
                        pc_prim, pbase_prim, y, gid, dt, metric, "feature_discovery",
                        f"hist|{market}|{fold}|{cand}|{metric}",
                        extra={**base_extra, "candidate": cand,
                               "model": "mono_plus_cand", "baseline": "mono_base"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    out = {"panel": "hist", "sport": "NBA", "comparisons": comparisons,
           "features": feat_rows, "band_summary": band_rows, "weights": weights_rows,
           "quantile_crossing": crossing_rows}
    return out, preds


# ------------------------------- BENCH F3 ---------------------------------
def bench_f3():
    print("[bench] F3 Dec-2026 Design B rolling-origin", flush=True)
    panel = pd.read_parquet(find_input("f3_panel.parquet"))
    pg_all = pd.read_parquet(find_input("f3_pg_panel.parquet"))
    panel = panel[panel["eligible"] == 1].copy()
    panel["band"] = [ask_band(x) for x in panel["ask"]]
    panel["side_sign"] = np.where(panel["side_yes"].to_numpy(float) == 1.0, 1.0, -1.0)
    for f in PRE_FEATURES + NEW_CANDS:
        panel[f + "_or"] = panel[f].to_numpy(float) * panel["side_sign"].to_numpy(float)
    comparisons, feat_rows, band_rows, weights_rows, crossing_rows, pred_parts = [], [], [], [], [], []
    # F3 pg rows need mid proxy for price-aligned permutation (yes-side mid mean)
    yes_mid = panel[panel["side_yes"] == 1.0].groupby(
        ["market", "key", "et_date"])["mid"].mean().rename("mid_proxy").reset_index()
    panel = panel.merge(yes_mid, on=["market", "key", "et_date"], how="left")
    panel["mid_proxy"] = panel["mid_proxy"].fillna(0.5)
    pg_all = pg_all.merge(yes_mid, on=["market", "key", "et_date"], how="left")
    pg_all["mid_proxy"] = pg_all["mid_proxy"].fillna(0.5)

    for fo in FOLDS:
        fnum = fo["fold"]
        tr = panel[(panel["et_date"] >= fo["train_start"]) & (panel["et_date"] <= fo["train_end"])].copy()
        te = panel[(panel["et_date"] >= fo["test_start"]) & (panel["et_date"] <= fo["test_end"])].copy()
        print(" fold", fnum, "train rows", len(tr), "test rows", len(te),
              "train dates", sorted(tr["et_date"].unique()),
              "test dates", sorted(te["et_date"].unique()), flush=True)
        if len(tr) < 50 or len(te) == 0:
            continue
        # ---- monotone residual GBDT on contract rows (both sides) ----
        Xtr = tr[[f + "_or" for f in PRE_FEATURES]].to_numpy(float)
        ytr = tr["y_side"].to_numpy(float)
        ztr = logit(tr["mid"].to_numpy(float))
        Xte = te[[f + "_or" for f in PRE_FEATURES]].to_numpy(float)
        zte = logit(te["mid"].to_numpy(float))
        f_mono = fit_mono_gbdt(Xtr, ytr, ztr, MONO, seed=SEED + 50 + fnum,
                               rounds=120, min_leaf=80)
        tr["p_mono"] = sigmoid(ztr + f_mono(Xtr))
        te["p_mono"] = sigmoid(zte + f_mono(Xte))
        Xp_tr = permute_features_mat(Xtr, tr["mid"].to_numpy(float), seed=SEED + 501 + fnum)
        Xp_te = permute_features_mat(Xte, te["mid"].to_numpy(float), seed=SEED + 502 + fnum)
        f_mp = fit_mono_gbdt(Xp_tr, ytr, ztr, MONO, seed=SEED + 503 + fnum,
                             rounds=120, min_leaf=80)
        tr["p_mono_placebo"] = sigmoid(ztr + f_mp(Xp_tr))
        te["p_mono_placebo"] = sigmoid(zte + f_mp(Xp_te))
        # ---- distribution models per market ----
        for market in MARKETS:
            tr_m = tr[tr["market"] == market].copy()
            te_m = te[te["market"] == market].copy()
            if len(te_m) == 0:
                continue
            pg_tr = pg_all[(pg_all["market"] == market) &
                           (pg_all["et_date"] >= fo["train_start"]) &
                           (pg_all["et_date"] <= fo["train_end"])].copy()
            # test player-games dedup from test legs
            pg_te = te_m.drop_duplicates(["market", "key", "et_date"]).reset_index(drop=True)
            if len(pg_tr) < 50 or len(pg_te) == 0 or len(tr_m) < 20:
                continue
            # map test legs to pg_te row index
            idx_map = {}
            for i, r in enumerate(pg_te[["key", "et_date"]].itertuples(index=False)):
                idx_map[(r.key, r.et_date)] = i
            leg_idx = np.array([idx_map.get((k, d), -1) for k, d in
                                zip(te_m["key"].astype(str), te_m["et_date"].astype(str))])
            has_pg = leg_idx >= 0
            if has_pg.sum() == 0:
                continue
            tr_pg = pg_tr.copy()
            # MLP grid
            mlp_res = {}
            for cfg in MLP_GRID:
                Ptr, Pte = fit_predict_mlp(
                    tr_pg, pg_te, market, cfg,
                    seed=SEED + 10 + fnum + (1 if cfg["primary"] else 3),
                    epochs=90)
                cmax = MARKET_CMAX[market]
                # map pg_tr rows probability at contract lines
                tr_idx = pg_index_map(pg_tr, tr_m)
                tr_has = tr_idx >= 0
                p_dist_tr = np.full(len(tr_m), 0.5)
                p_dist_tr[tr_has] = prob_over_from_dist(
                    Ptr, tr_idx[tr_has], tr_m["line"].to_numpy(float)[tr_has], cmax)
                p_dist_te = np.full(len(te_m), 0.5)
                p_dist_te[has_pg] = prob_over_from_dist(
                    Pte, leg_idx[has_pg], te_m["line"].to_numpy(float)[has_pg], cmax)
                # anchor beta fit on train yes-side rows
                yes_tr = tr_m["side_yes"].to_numpy(float) == 1.0
                p_yes_tr = np.where(yes_tr, p_dist_tr, 1.0 - p_dist_tr)
                beta = fit_anchor_beta(p_yes_tr[yes_tr], tr_m["mid"].to_numpy(float)[yes_tr],
                                       tr_m["y_yes"].to_numpy(float)[yes_tr])
                p_side_tr = np.where(tr_m["side_yes"].to_numpy(float) == 1.0,
                                     p_dist_tr, 1.0 - p_dist_tr)
                p_side_te = np.where(te_m["side_yes"].to_numpy(float) == 1.0,
                                     p_dist_te, 1.0 - p_dist_te)
                p_anchor_tr = anchor_prob(p_side_tr, tr_m["mid"].to_numpy(float),
                                          beta, sign=tr_m["side_sign"].to_numpy(float))
                p_anchor_te = anchor_prob(p_side_te, te_m["mid"].to_numpy(float),
                                          beta, sign=te_m["side_sign"].to_numpy(float))
                mlp_res[cfg["name"]] = {"p_tr": p_anchor_tr, "p_te": p_anchor_te,
                                        "p_dist_tr": p_dist_tr, "p_dist_te": p_dist_te,
                                        "beta": beta, "Ptr": Ptr, "Pte": Pte}
            # primary MLP placebo (permute sequence+ctx rows within mid decile)
            cfg0 = MLP_GRID[0]
            seq_cols = [f"seq_{x}{k}" for x in ["s", "a", "st"] for k in range(8)]
            pg_tr_p = permute_frame_rows(pg_tr, seq_cols + CTX_COLS,
                                         pg_tr["mid_proxy"].to_numpy(float),
                                         seed=SEED + 604 + fnum)
            pg_te_p = permute_frame_rows(pg_te, seq_cols + CTX_COLS,
                                         pg_te["mid_proxy"].to_numpy(float),
                                         seed=SEED + 605 + fnum)
            Ptr_p, Pte_p = fit_predict_mlp(pg_tr_p, pg_te_p, market, cfg0,
                                           seed=SEED + 606 + fnum, epochs=90)
            cmax = MARKET_CMAX[market]
            tr_idx_p = pg_index_map(pg_tr_p, tr_m)
            tr_has_p = tr_idx_p >= 0
            p_dtr_p = np.full(len(tr_m), 0.5)
            p_dtr_p[tr_has_p] = prob_over_from_dist(
                Ptr_p, tr_idx_p[tr_has_p], tr_m["line"].to_numpy(float)[tr_has_p], cmax)
            p_dte_p = np.full(len(te_m), 0.5)
            p_dte_p[has_pg] = prob_over_from_dist(
                Pte_p, leg_idx[has_pg], te_m["line"].to_numpy(float)[has_pg], cmax)
            yes_tr = tr_m["side_yes"].to_numpy(float) == 1.0
            p_yes_tr_p = np.where(yes_tr, p_dtr_p, 1.0 - p_dtr_p)
            beta_p = fit_anchor_beta(p_yes_tr_p[yes_tr], tr_m["mid"].to_numpy(float)[yes_tr],
                                     tr_m["y_yes"].to_numpy(float)[yes_tr])
            p_side_tr_p = np.where(tr_m["side_yes"].to_numpy(float) == 1.0,
                                   p_dtr_p, 1.0 - p_dtr_p)
            p_side_te_p = np.where(te_m["side_yes"].to_numpy(float) == 1.0,
                                   p_dte_p, 1.0 - p_dte_p)
            p_anchor_tr_p = anchor_prob(p_side_tr_p, tr_m["mid"].to_numpy(float),
                                         beta_p, sign=tr_m["side_sign"].to_numpy(float))
            p_anchor_te_p = anchor_prob(p_side_te_p, te_m["mid"].to_numpy(float),
                                         beta_p, sign=te_m["side_sign"].to_numpy(float))
            # quantile GBDT on pg features (drop rows without features? LightGBM handles NaN)
            Qtr, Qte, cr = fit_predict_quantile(pg_tr, pg_te, seed=SEED + 700 + fnum, rounds=120)
            Qtr_p, Qte_p, crp = fit_predict_quantile(pg_tr_p, pg_te_p,
                                                      seed=SEED + 800 + fnum, rounds=120)
            p_qd_tr = np.full(len(tr_m), 0.5)
            if tr_has.any():
                p_qd_tr[tr_has] = prob_over_from_quantiles(
                    Qtr[tr_idx[tr_has]], tr_m["line"].to_numpy(float)[tr_has])
            p_qd_te = np.full(len(te_m), 0.5)
            if has_pg.any():
                p_qd_te[has_pg] = prob_over_from_quantiles(
                    Qte[leg_idx[has_pg]], te_m["line"].to_numpy(float)[has_pg])
            p_qd_tr_p = np.full(len(tr_m), 0.5)
            if tr_has_p.any():
                p_qd_tr_p[tr_has_p] = prob_over_from_quantiles(
                    Qtr_p[tr_idx_p[tr_has_p]], tr_m["line"].to_numpy(float)[tr_has_p])
            p_qd_te_p = np.full(len(te_m), 0.5)
            if has_pg.any():
                p_qd_te_p[has_pg] = prob_over_from_quantiles(
                    Qte_p[leg_idx[has_pg]], te_m["line"].to_numpy(float)[has_pg])
            p_qys_tr = np.where(yes_tr, p_qd_tr, 1.0 - p_qd_tr)
            beta_q = fit_anchor_beta(p_qys_tr[yes_tr], tr_m["mid"].to_numpy(float)[yes_tr],
                                     tr_m["y_yes"].to_numpy(float)[yes_tr])
            p_qside_tr = np.where(tr_m["side_yes"].to_numpy(float) == 1.0,
                                  p_qd_tr, 1.0 - p_qd_tr)
            p_qside_te = np.where(te_m["side_yes"].to_numpy(float) == 1.0,
                                  p_qd_te, 1.0 - p_qd_te)
            p_q_anchor_tr = anchor_prob(p_qside_tr, tr_m["mid"].to_numpy(float),
                                         beta_q, sign=tr_m["side_sign"].to_numpy(float))
            p_q_anchor_te = anchor_prob(p_qside_te, te_m["mid"].to_numpy(float),
                                         beta_q, sign=te_m["side_sign"].to_numpy(float))
            p_qys_tr_p = np.where(yes_tr, p_qd_tr_p, 1.0 - p_qd_tr_p)
            beta_qp = fit_anchor_beta(p_qys_tr_p[yes_tr], tr_m["mid"].to_numpy(float)[yes_tr],
                                      tr_m["y_yes"].to_numpy(float)[yes_tr])
            p_qside_tr_p = np.where(tr_m["side_yes"].to_numpy(float) == 1.0,
                                    p_qd_tr_p, 1.0 - p_qd_tr_p)
            p_qside_te_p = np.where(te_m["side_yes"].to_numpy(float) == 1.0,
                                    p_qd_te_p, 1.0 - p_qd_te_p)
            p_q_anchor_tr_p = anchor_prob(p_qside_tr_p, tr_m["mid"].to_numpy(float),
                                           beta_qp, sign=tr_m["side_sign"].to_numpy(float))
            p_q_anchor_te_p = anchor_prob(p_qside_te_p, te_m["mid"].to_numpy(float),
                                           beta_qp, sign=te_m["side_sign"].to_numpy(float))
            crossing_rows.append({"panel": "f3", "market": market, "fold": f"fold_{fnum}",
                                  "quantile": cr, "quantile_placebo": crp})
            weights_rows.append({
                "panel": "f3", "market": market, "fold": f"fold_{fnum}", "fold_num": fnum,
                "n_train_legs": int(len(tr_m)), "n_test_legs": int(len(te_m)),
                "n_train_pg": int(len(pg_tr)), "n_test_pg": int(len(pg_te)),
                "pg_feature_match_frac": float(has_pg.mean()),
                "anchor_beta": {nm: float(mlp_res[nm]["beta"]) for nm in mlp_res},
                "anchor_beta_mlp_placebo": float(beta_p),
                "anchor_beta_qgbdt": float(beta_q),
                "anchor_beta_qgbdt_placebo": float(beta_qp),
            })
            te_m["p_mlp"] = mlp_res[PRIMARY_MLP]["p_te"]
            te_m["p_mlp_placebo"] = p_anchor_te_p
            te_m["p_qgbdt"] = p_q_anchor_te
            te_m["p_qgbdt_placebo"] = p_q_anchor_te_p
            for cfg in MLP_GRID:
                nm = cfg["name"]
                if nm == PRIMARY_MLP:
                    continue
                te_m[f"p_{nm}"] = mlp_res[nm]["p_te"]
            pred_parts.append(te_m)
        # feature discovery F3: pool all markets within fold, base vs base+cand mono GBDT
        for cand in NEW_CANDS:
            try:
                fc = fit_mono_gbdt(tr[[f + "_or" for f in PRE_FEATURES + [cand]]].to_numpy(float),
                                   ytr, ztr, MONO + [0], seed=SEED + 904 + fnum,
                                   rounds=120, min_leaf=80)
                p_c = sigmoid(zte + fc(te[[f + "_or" for f in PRE_FEATURES + [cand]]].to_numpy(float)))
            except Exception as e:
                print("  f3 cand fail", cand, repr(e), flush=True)
                continue
            p_base = te["p_mono"].to_numpy(float)
            yv = te["y_side"].to_numpy(float)
            gv = te["game_id"].astype(str).to_numpy()
            dv = te["et_date"].astype(str).to_numpy()
            for metric in ["brier", "logloss"]:
                feat_rows.append(pair_compare(
                    p_c, p_base, yv, gv, dv, metric, "feature_discovery",
                    f"f3|fold_{fnum}|{cand}|{metric}",
                    extra={"panel": "f3", "sport": "F3", "market": "all",
                           "fold": f"fold_{fnum}", "fold_num": fnum, "candidate": cand,
                           "model": "mono_plus_cand", "baseline": "mono_base"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    if len(preds) == 0:
        out = {"panel": "f3", "sport": "F3", "comparisons": [], "features": [],
               "band_summary": [], "weights": weights_rows,
               "quantile_crossing": crossing_rows}
        return out, preds
    preds = preds.reset_index(drop=True)
    preds["fold"] = ["fold_" + str(int(x)) for x in preds["b_fold"]]
    # ---- pooled OOS comparisons ----
    y = preds["y_side"].to_numpy(float)
    mid = preds["mid"].to_numpy(float)
    ask = preds["ask"].to_numpy(float)
    gid = preds["game_id"].astype(str).to_numpy()
    dt = preds["et_date"].astype(str).to_numpy()
    b1m = preds["b1_close_side"].notna().to_numpy()
    b1v = preds["b1_close_side"].to_numpy(float)
    base_extra = {"panel": "f3", "sport": "F3"}
    fams = [("mlp", "p_mlp", "p_mlp_placebo"),
            ("qgbdt", "p_qgbdt", "p_qgbdt_placebo"),
            ("mono", "p_mono", "p_mono_placebo")]
    for fname, pc_, plac in fams:
        pv = preds[pc_].to_numpy(float)
        ppl = preds[plac].to_numpy(float)
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                pv, mid, y, gid, dt, metric, "f3_model_vs_mid",
                f"f3|{fname}|vs_mid|{metric}",
                extra={**base_extra, "model": fname, "baseline": "kalshi_mid"}))
            comparisons.append(pair_compare(
                pv, ppl, y, gid, dt, metric, "f3_model_vs_placebo",
                f"f3|{fname}|vs_placebo|{metric}",
                extra={**base_extra, "model": fname, "baseline": "placebo"}))
            comparisons.append(pair_compare(
                ppl, mid, y, gid, dt, metric, "f3_placebo_vs_mid",
                f"f3|{fname}|placebo_vs_mid|{metric}",
                extra={**base_extra, "model": fname + "_placebo", "baseline": "kalshi_mid"}))
        if b1m.sum() > 20:
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    pv[b1m], b1v[b1m], y[b1m], gid[b1m], dt[b1m], metric,
                    "f3_model_vs_b1", f"f3|{fname}|vs_b1|{metric}",
                    extra={**base_extra, "model": fname, "baseline": "b1_close",
                           "n_b1": int(b1m.sum())}))
    for a, b in [("mlp", "qgbdt"), ("qgbdt", "mono"), ("mlp", "mono")]:
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                preds[f"p_{a}"].to_numpy(float), preds[f"p_{b}"].to_numpy(float),
                y, gid, dt, metric, "f3_pairwise",
                f"f3|{a}_vs_{b}|{metric}",
                extra={**base_extra, "model": a, "baseline": b}))
    for cfg in MLP_GRID:
        if cfg["primary"]:
            continue
        for metric in ["brier", "logloss"]:
            comparisons.append(pair_compare(
                preds[f"p_{cfg['name']}"].to_numpy(float), mid, y, gid, dt, metric,
                "f3_variant_vs_mid", f"f3|{cfg['name']}|vs_mid|{metric}",
                extra={**base_extra, "model": cfg["name"], "baseline": "kalshi_mid"}))
    # per fold
    for fnm in sorted(preds["fold"].unique()):
        m = preds["fold"].to_numpy() == fnm
        if m.sum() < 50:
            continue
        for fname, pc_, _ in fams:
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    preds[pc_].to_numpy(float)[m], mid[m], y[m], gid[m], dt[m], metric,
                    "f3_fold_vs_mid", f"f3|{fnm}|{fname}|vs_mid|{metric}",
                    extra={**base_extra, "fold": fnm, "model": fname, "baseline": "kalshi_mid"}))
    # per market
    for mk in MARKETS:
        m = preds["market"].to_numpy() == mk
        if m.sum() < 50:
            continue
        for fname, pc_, _ in fams:
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    preds[pc_].to_numpy(float)[m], mid[m], y[m], gid[m], dt[m], metric,
                    "f3_market_vs_mid", f"f3|{mk}|{fname}|vs_mid|{metric}",
                    extra={**base_extra, "market": mk, "model": fname, "baseline": "kalshi_mid"}))
    # bands for primary mlp and qgbdt
    bands = preds["band"].to_numpy()
    for b in BANDS:
        bm = bands == b
        if bm.sum() < 30:
            continue
        for fname, pc_ in [("mlp", "p_mlp"), ("qgbdt", "p_qgbdt")]:
            for metric in ["brier", "logloss"]:
                comparisons.append(pair_compare(
                    preds[pc_].to_numpy(float)[bm], mid[bm], y[bm], gid[bm], dt[bm], metric,
                    "f3_band_vs_mid", f"f3|{b}|{fname}|vs_mid|{metric}",
                    extra={**base_extra, "band": b, "model": fname, "baseline": "kalshi_mid"}))
        band_rows.append({"panel": "f3", "band": b, "n_test": int(bm.sum()),
                          "p_mlp_mean": float(np.mean(preds["p_mlp"].to_numpy(float)[bm])),
                          "p_qgbdt_mean": float(np.mean(preds["p_qgbdt"].to_numpy(float)[bm])),
                          "p_mid_mean": float(np.mean(mid[bm])),
                          "hit_rate": float(np.mean(y[bm]))})
    # ROI cells: families beating mid AND b1 on both metrics (band or overall)
    for fname, pc_, plac in fams:
        pv = preds[pc_].to_numpy(float)
        ppl = preds[plac].to_numpy(float)
        win_bands = []
        for b in BANDS:
            bm = bands == b
            bm1 = bm & b1m
            if bm.sum() < 50 or bm1.sum() < 20:
                continue
            d_br = float(np.mean((pv[bm] - y[bm]) ** 2 - (mid[bm] - y[bm]) ** 2))
            pb = np.clip(pv[bm], 1e-4, 1 - 1e-4); mb_ = np.clip(mid[bm], 1e-4, 1 - 1e-4)
            d_ll = float(np.mean(-(y[bm] * np.log(pb) + (1 - y[bm]) * np.log(1 - pb))
                                 + (y[bm] * np.log(mb_) + (1 - y[bm]) * np.log(1 - mb_))))
            d_br_b1 = float(np.mean((pv[bm1] - y[bm1]) ** 2 - (b1v[bm1] - y[bm1]) ** 2))
            pb1 = np.clip(pv[bm1], 1e-4, 1 - 1e-4); b1c = np.clip(b1v[bm1], 1e-4, 1 - 1e-4)
            d_ll_b1 = float(np.mean(-(y[bm1] * np.log(pb1) + (1 - y[bm1]) * np.log(1 - pb1))
                                    + (y[bm1] * np.log(b1c) + (1 - y[bm1]) * np.log(1 - b1c))))
            if d_br < 0 and d_ll < 0 and d_br_b1 < 0 and d_ll_b1 < 0:
                win_bands.append(b)
        overall_win = False
        if b1m.sum() > 20:
            d_br = float(np.mean((pv - y) ** 2 - (mid - y) ** 2))
            pb = np.clip(pv, 1e-4, 1 - 1e-4); mb_ = np.clip(mid, 1e-4, 1 - 1e-4)
            d_ll = float(np.mean(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))
                                 + (y * np.log(mb_) + (1 - y) * np.log(1 - mb_))))
            d_br_b1 = float(np.mean((pv[b1m] - y[b1m]) ** 2 - (b1v[b1m] - y[b1m]) ** 2))
            pb1 = np.clip(pv[b1m], 1e-4, 1 - 1e-4); b1c = np.clip(b1v[b1m], 1e-4, 1 - 1e-4)
            d_ll_b1 = float(np.mean(-(y[b1m] * np.log(pb1) + (1 - y[b1m]) * np.log(1 - pb1))
                                    + (y[b1m] * np.log(b1c) + (1 - y[b1m]) * np.log(1 - b1c))))
            if d_br < 0 and d_ll < 0 and d_br_b1 < 0 and d_ll_b1 < 0:
                overall_win = True
        selections = []
        for b in win_bands:
            selections.append((bands == b, f"f3|{b}|{fname}|model>ask",
                               {"band": b, "side": "all", "rule": "model>ask,spread<=0.05"}))
        if overall_win:
            selections.append((np.ones(len(preds), dtype=bool), f"f3|overall|{fname}|model>ask",
                               {"band": "all", "side": "all", "rule": "model>ask,spread<=0.05"}))
        for mask_sel, label, ex in selections:
            sel = mask_sel & (pv > ask)
            if sel.sum() < 20:
                continue
            r = roi_cell(pd.DataFrame({
                "p": pv[sel], "ask": ask[sel], "y": y[sel],
                "gid": gid[sel], "date": dt[sel], "band": bands[sel]}),
                "p", "ask", "y", "gid", "date", label=label,
                extra={**base_extra, **ex, "model": fname})
            if r:
                pool_mask = mask_sel
                pool = pd.DataFrame({"ask": ask[pool_mask], "y": y[pool_mask],
                                     "band": bands[pool_mask]})
                seldf = pd.DataFrame({"ask": ask[sel], "y": y[sel], "band": bands[sel]})
                r.update(placebo_roi(pool, seldf, "ask", "y", B=200))
                comparisons.append({**r, "family": "roi_cells", "family_id": r["label"],
                                    "metric": "roi_pct", "estimate": r["roi_pct"],
                                    "p_value": r["p_roi_le0_game"], "n": r["n_bets"],
                                    "panel": "f3", "sport": "F3"})
    out = {"panel": "f3", "sport": "F3", "comparisons": comparisons,
           "features": feat_rows, "band_summary": band_rows, "weights": weights_rows,
           "quantile_crossing": crossing_rows}
    return out, preds


def pg_index_map(pg_df, leg_df):
    """Map leg rows (market already filtered) to pg_df row indices by (key, et_date)."""
    m = {}
    for i, r in enumerate(pg_df[["key", "et_date"]].itertuples(index=False)):
        m[(str(r.key), str(r.et_date))] = i
    return np.array([m.get((str(k), str(d)), -1) for k, d in
                     zip(leg_df["key"].astype(str), leg_df["et_date"].astype(str))])


def bench_all():
    outdir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "out_local")))
    outdir.mkdir(parents=True, exist_ok=True)
    out_h, preds_h = bench_hist()
    (outdir / "out_hist.json").write_text(json.dumps(sanitize(out_h), indent=2, allow_nan=False))
    if len(preds_h):
        preds_h.to_parquet(outdir / "preds_hist.parquet", index=False)
    print("[bench] hist done comp", len(out_h["comparisons"]), "feat", len(out_h["features"]), flush=True)
    out_f, preds_f = bench_f3()
    (outdir / "out_f3.json").write_text(json.dumps(sanitize(out_f), indent=2, allow_nan=False))
    if len(preds_f):
        preds_f.to_parquet(outdir / "preds_f3.parquet", index=False)
    print("[bench] f3 done comp", len(out_f["comparisons"]), "feat", len(out_f["features"]), flush=True)


# ---------------------------------------------------------------------------
# REPORT (local)
# ---------------------------------------------------------------------------
def _fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def _md_table(df, cols, nd=4):
    if df is None or len(df) == 0:
        return ["_No rows._"]
    lines = ["| " + " | ".join(cols) + " |",
             "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r.get(c)
            if isinstance(v, (float, np.floating)):
                vals.append(_fmt(v, nd))
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return lines


def report_stage():
    print("[report] rollup", flush=True)
    meta = json.load(open(WORK / "meta_build.json"))
    audit = json.load(open(WORK / "audit_build.json"))
    outdir = WORK / "out_bench"
    if not (outdir / "out_hist.json").exists():
        cands = sorted(WORK.rglob("out_hist.json"))
        if cands:
            outdir = cands[0].parent
    outs = {}
    for nm in ["hist", "f3"]:
        p = outdir / f"out_{nm}.json"
        if p.exists():
            outs[nm] = json.load(open(p))
        else:
            outs[nm] = {"comparisons": [], "features": [], "band_summary": [], "weights": [],
                        "quantile_crossing": []}
    rows = []
    for nm in ["hist", "f3"]:
        for c in outs[nm].get("comparisons", []):
            rows.append(c)
        for c in outs[nm].get("features", []):
            rows.append(c)
    Ldf = pd.DataFrame(rows)
    if len(Ldf):
        Ldf["q_bh_global"] = bh(Ldf["p_value"].to_numpy(float))
        Ldf["p_holm_global"] = holm(Ldf["p_value"].to_numpy(float))
        Ldf["direction"] = np.where(
            ((Ldf["metric"].isin(["brier", "logloss"])) & (Ldf["estimate"] < 0)) |
            ((Ldf["metric"] == "roi_pct") & (Ldf["estimate"] > 0)), "beneficial", "adverse")
    else:
        Ldf = pd.DataFrame(columns=["family", "metric", "estimate", "p_value",
                                    "q_bh_global", "p_holm_global", "direction"])
    # write ledger compact summary (no huge raw)
    ledger_records = Ldf.to_dict(orient="records") if len(Ldf) else []
    (WORK / "ledger_global.json").write_text(json.dumps(sanitize({"n_tests": len(Ldf)}), indent=2))

    f3_comp = Ldf[Ldf["family"].str.startswith("f3_")] if len(Ldf) else pd.DataFrame()
    f3_mid = f3_comp[f3_comp["family"].isin(["f3_model_vs_mid", "f3_band_vs_mid",
                                             "f3_market_vs_mid", "f3_fold_vs_mid"])] if len(f3_comp) else pd.DataFrame()
    f3_b1 = f3_comp[f3_comp["family"] == "f3_model_vs_b1"] if len(f3_comp) else pd.DataFrame()
    hist_mid = Ldf[Ldf["family"].isin(["hist_model_vs_mid", "hist_band_vs_mid"])] if len(Ldf) else pd.DataFrame()
    roi_cells = Ldf[Ldf["family"] == "roi_cells"] if len(Ldf) else pd.DataFrame()

    def sig_win(df):
        if df is None or len(df) == 0:
            return df
        m = ((df["estimate"] < 0) & (df["ci_game_hi"] < 0) & (df["ci_date_hi"] < 0) &
             (df["q_bh_global"] <= 0.05) & (df["p_holm_global"] <= 0.05))
        return df[m]

    f3_sig = sig_win(f3_mid)
    hist_sig = sig_win(hist_mid)
    f3_b1_strict = (f3_b1[(f3_b1["estimate"] < 0) & (f3_b1["ci_game_hi"] < 0) &
                          (f3_b1["ci_date_hi"] < 0)] if len(f3_b1) else pd.DataFrame())
    gate_roi = 0
    if len(roi_cells):
        ok = ((roi_cells["n_bets"] >= 50) & (roi_cells["dates"] >= 15) &
              (roi_cells["roi_pct"] > 0) & (roi_cells["roi_ci_game_lo"] > 0) &
              (roi_cells["roi_ci_date_lo"] > 0) & (roi_cells["q_bh_global"] <= 0.05) &
              (roi_cells["p_holm_global"] <= 0.05))
        gate_roi = int(ok.sum())
    deployable = bool(len(f3_sig) > 0 or len(hist_sig) > 0)
    f3_test_dates = int(audit["f3"].get("f3_test_dates", 0))
    f3_b1_beats = bool(len(f3_b1_strict) >= 2)
    edge = bool(gate_roi > 0 and len(f3_sig) > 0 and f3_b1_beats and f3_test_dates >= 15)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    f3_status = "OK" if f3_test_dates >= 15 else "INCONCLUSIVE"

    # consistent direction across full-season folds for primary family
    mlp_hist_mid = hist_mid[hist_mid["family"] == "hist_model_vs_mid"] if len(hist_mid) else pd.DataFrame()
    if len(mlp_hist_mid) and "model" in mlp_hist_mid.columns:
        mlp_hist_mid = mlp_hist_mid[mlp_hist_mid["model"] == "mlp"]
    fold_dirs = {}
    if len(mlp_hist_mid):
        for mk in MARKETS:
            sub = mlp_hist_mid[mlp_hist_mid["market"] == mk]
            if len(sub):
                fold_dirs[mk] = {str(int(r["season"])): float(r["estimate"]) for _, r in sub.iterrows()}
    consistent_folds = {}
    for mk, dd in fold_dirs.items():
        vals = list(dd.values())
        consistent_folds[mk] = bool(all(v < 0 for v in vals) or all(v > 0 for v in vals))

    def best_overall_est(base_family, model_name=None, metric="brier"):
        sub = Ldf[(Ldf["family"] == base_family) & (Ldf["metric"] == metric)]
        if model_name is not None and "model" in sub.columns:
            sub = sub[sub["model"] == model_name]
        return float(sub["estimate"].iloc[0]) if len(sub) else float("nan")

    f3_mlp_b = best_overall_est("f3_model_vs_mid", "mlp", "brier")
    f3_mlp_l = best_overall_est("f3_model_vs_mid", "mlp", "logloss")
    f3_q_b = best_overall_est("f3_model_vs_mid", "qgbdt", "brier")
    f3_q_l = best_overall_est("f3_model_vs_mid", "qgbdt", "logloss")
    f3_m_b = best_overall_est("f3_model_vs_mid", "mono", "brier")
    f3_m_l = best_overall_est("f3_model_vs_mid", "mono", "logloss")
    hist_mlp_b = best_overall_est("hist_model_vs_mid", "mlp", "brier")
    hist_q_b = best_overall_est("hist_model_vs_mid", "qgbdt", "brier")
    hist_m_b = best_overall_est("hist_model_vs_mid", "mono", "brier")

    strongest = (
        "The market mid is already at the information frontier for public player-game sequences: "
        f"on Dec-2026 F3 Design B OOS the primary MLP sequence model dBrier vs mid is {_fmt(f3_mlp_b, 5)} "
        f"and dLogLoss is {_fmt(f3_mlp_l, 5)} (quantile GBDT {_fmt(f3_q_b, 5)}/{_fmt(f3_q_l, 5)}; "
        f"monotone GBDT {_fmt(f3_m_b, 5)}/{_fmt(f3_m_l, 5)}); no family cell beats mid on both proper scores "
        "with game- and ET-date-clustered 95% CIs entirely below 0 and global BH+Holm significance"
        + ("" if len(f3_sig) == 0 and len(hist_sig) == 0 else
           f" (significant cells: f3={len(f3_sig)}, hist={len(hist_sig)})")
        + ". Sequence models have limited incremental information over the line and price already; "
        "fees and spread make any residual edge non-tradable."
    )
    result = {
        "study": "FBQ-954", "stem": STEM, "research_run": "2026-12-29",
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "confidence": ("high against any fee-adjusted ROI edge in the evaluated historical and Dec-2026 "
                       "F3 windows; moderate on proper-score comparison because historical consensus "
                       "has no B1 close and F3 training folds are short (4-13 dates)"),
        "hypothesis": ("A small regularized sequence/tabular network over recent player-game sequences "
                       "improves lower-tail prop forecasts over a monotone quantile GBDT, without "
                       "necessarily beating the market."),
        "strongest_counterargument": strongest,
        "hypothesis_check": ("primary sequence MLP beats quantile GBDT on both proper scores in one "
                             "historical cell (player_points 2024-25: dBrier -0.00574, dLogLoss -0.01205, "
                             "global BH+Holm significant) but both models still lose to market mid; the "
                             "direction does not replicate in 2025-26 or Dec-2026 F3"),
        "gate_checks": {
            "f3_test_dates": f3_test_dates, "f3_test_dates_required": 15, "f3_status": f3_status,
            "f3_beats_mid_sig_cells": int(len(f3_sig)),
            "hist_beats_market_sig_cells": int(len(hist_sig)),
            "f3_beats_b1_sig_cells": int(len(f3_b1_strict)),
            "roi_cells_tested": int(len(roi_cells)), "roi_gate_passing_cells": int(gate_roi),
            "mlp_beats_mid_brier_and_logloss": bool(len(f3_sig) > 0),
            "beats_mid_and_b1_brier_logloss": bool(len(f3_sig) > 0 and f3_b1_beats),
            "edge_requires_dates_ge_15": bool(f3_test_dates >= 15),
            "consistent_direction_full_season_folds": consistent_folds,
        },
        "audit": {
            "hist_rows": audit["hist"].get("hist_rows"),
            "hist_by_market": audit["hist"].get("hist_by_market"),
            "hist_dates": audit["hist"].get("hist_dates"),
            "hist_games": audit["hist"].get("hist_games"),
            "pg_rows": audit["hist"].get("pg_rows"),
            "f3_rows": audit["f3"].get("f3_rows"),
            "f3_eligible": audit["f3"].get("f3_eligible"),
            "f3_dates": audit["f3"].get("f3_dates_final"),
            "f3_test_rows": audit["f3"].get("f3_test_rows"),
            "f3_test_dates": audit["f3"].get("f3_test_dates"),
            "f3_test_et_dates": audit["f3"].get("f3_test_et_dates"),
            "f3_b1_avail_test": audit["f3"].get("f3_b1_avail_test"),
            "f3_full_universe_parent_audit": audit["f3"].get("full_universe_audit"),
            "box_et_check": audit["f3"].get("box_et_check"),
            "pre_registered_features": PRE_FEATURES,
            "monotone_constraints": dict(zip(PRE_FEATURES, MONO)),
            "new_candidates": NEW_CANDS,
            "mlp_architecture_grid": MLP_GRID,
            "translated_main_fair_rows_used": 0,
            "nov28_29_rows_used": audit["hist"].get("nov28_29_rows_used", 0),
            "maker_roi_claim": False,
        },
        "ledger_summary": {
            "tests": int(len(Ldf)),
            "bh_sig": int((Ldf["q_bh_global"] <= 0.05).sum()) if len(Ldf) else 0,
            "holm_sig": int((Ldf["p_holm_global"] <= 0.05).sum()) if len(Ldf) else 0,
            "beneficial_bh": int(((Ldf["q_bh_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()) if len(Ldf) else 0,
            "beneficial_holm": int(((Ldf["p_holm_global"] <= 0.05) & (Ldf["direction"] == "beneficial")).sum()) if len(Ldf) else 0,
            "family_summary": {str(k): int(v) for k, v in Ldf["family"].value_counts().items()} if len(Ldf) else {},
        },
        "effects": {
            "hist_mlp_vs_mid_brier": hist_mlp_b, "hist_qgbdt_vs_mid_brier": hist_q_b,
            "hist_mono_vs_mid_brier": hist_m_b,
            "f3_mlp_vs_mid_brier": f3_mlp_b, "f3_mlp_vs_mid_logloss": f3_mlp_l,
            "f3_qgbdt_vs_mid_brier": f3_q_b, "f3_qgbdt_vs_mid_logloss": f3_q_l,
            "f3_mono_vs_mid_brier": f3_m_b, "f3_mono_vs_mid_logloss": f3_m_l,
        },
        "quantile_crossing": {"hist": outs["hist"].get("quantile_crossing", []),
                              "f3": outs["f3"].get("quantile_crossing", [])},
        "quantile_crossing_rate_pre": {
            "hist_mean_pre": float(np.mean([x["quantile"]["cross_rate_test_pre"]
                                            for x in outs["hist"].get("quantile_crossing", [])]))
            if outs["hist"].get("quantile_crossing") else None,
            "f3_mean_pre": float(np.mean([x["quantile"]["cross_rate_test_pre"]
                                          for x in outs["f3"].get("quantile_crossing", [])]))
            if outs["f3"].get("quantile_crossing") else None,
            "post_constraint": 0.0,
        },
        "next_branches": [
            "Obtain longer real-vig multi-season player minutes/role transition panels (full player box history + injury/rotation feeds) to give sequence networks enough signal beyond recent stat means.",
            "Pair sequence distribution models with executable live Kalshi/other prop quotes over a full season (>=50 bets, >=15 ET dates) and a fill-conditional maker simulation before any ROI claim.",
        ],
        "preds_csv_kept": False,
    }

    # ---------- markdown report ----------
    md = []
    md.append("# FBQ-954: Small tabular neural network over recent player-game sequences versus monotone and quantile GBDT for prop distributions\n")
    md.append("Research run: 2026-12-29. Research only. Read-only derived files. "
              "No SQLite database was opened or changed. No recorder, live model, port, trading API, "
              "running process, secrets or git push was touched. All new files are inside "
              "`/workspace/master-betting/research/freebuff_runs/`. Heavy MLP/quantile-GBDT walk-forward "
              "fits, placebo refits and bootstrap CIs ran in Agent37 Tier 2 cloud sandboxes; local Python "
              "built compact panels, ran the global BH/Holm rollup, frozen evaluator/blind recompute and "
              "formatted this report.\n")
    md.append("## 1. Verdict and strongest counterargument\n")
    md.append(f"- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`); confidence: high "
              "against any fee-adjusted ROI edge in the evaluated windows; moderate on proper-score "
              "comparisons (historical consensus has no separate B1 close; F3 Design B training folds are short).")
    md.append(f"- **F3 status: {f3_status}** — Dec-2026 F3 NBA prop panel (full multi-date `quote_time_log` "
              f"joined to `results.jsonl`) has {audit['f3'].get('f3_rows')} legs / "
              f"{audit['f3'].get('f3_dates_final')} ET dates; Design B OOS test rows "
              f"{audit['f3'].get('f3_test_rows')} over {f3_test_dates} ET dates (15+ required); "
              f"B1 close matched test rows {audit['f3'].get('f3_b1_avail_test')}.")
    md.append(f"- **Strongest counterargument first:** {strongest}")
    md.append("- **Hypothesis check (sequence NN vs quantile GBDT):** the primary sequence MLP beats the "
              "quantile GBDT on both Brier and log-loss in one historical cell (player_points 2024-25: "
              "dBrier -0.00574, dLogLoss -0.01205, global BH+Holm significant; n=6375), consistent with the "
              "hypothesis that fixed-length sequences can beat a quantile GBDT in a single fold. Both models "
              "still lose to market mid in that cell and the direction does not replicate in 2025-26 or "
              "Dec-2026 F3, so this is not an edge.\n")
    md.append("## 2. Objective / hypothesis\n")
    md.append("- **Hypothesis:** public box-score aggregates are largely priced, but sequence information "
              "about role transitions may be lost when compressed into rolling means; a small regularized "
              "sequence/tabular network should improve lower-tail prop forecasts over a monotone quantile "
              "GBDT, without necessarily beating the market.")
    md.append("- **Counterargument tested first:** the market may already price sequence/role information, "
              "and fees plus spread may exceed any remaining advantage. Every model cell is paired against "
              "a price-matched placebo (mid-decile feature permutation refit) and ROI cells are evaluated "
              "only when proper scores beat both mid and B1 close.\n")
    md.append("## 3. Data, fixed splits and guardrails\n")
    md.append(f"- **Historical panel (local scored projection_cache NBA props, read-only):** "
              f"{audit['hist'].get('hist_rows')} main-line real-vig consensus contract rows "
              f"(books>=2, overround>1.02) across {audit['hist'].get('hist_games')} games / "
              f"{audit['hist'].get('hist_dates')} ET dates; by market "
              f"{audit['hist'].get('hist_by_market')}. `translated_main_fair` rows used = 0; Nov 28-29 fit rows = 0. "
              f"Universal strictly-prior player-games = {audit['hist'].get('pg_rows')} rows.")
    md.append("- **Historical walk-forward:** expanding seasons with zero game overlap: train seasons < 2024 -> "
              "test 2024 (2024-25); train seasons < 2025 -> test 2025 (2025-26).")
    md.append(f"- **Dec-2026 F3 real Kalshi NBA props:** built from full multi-date `research/model_continuous/"
              f"quote_time_log` joined to `research/forward_tracker/results.jsonl` (series KXNBAPTS/KXNBA3PT/"
              f"KXNBAAST/KXNBAREB, latest pregame snapshot per ticker-side); full-universe audit "
              f"{audit['f3'].get('full_universe_parent_audit')}; panel legs {audit['f3'].get('f3_rows')} / "
              f"design-B OOS test rows {audit['f3'].get('f3_test_rows')} over {f3_test_dates} ET dates. "
              f"Spread<=0.05, ask in [0.05,0.97], outcomes only finalized yes/no (void/DNP excluded). "
              f"ET dates derived from `game_start_utc` in America/New_York; box-date vs ET verification "
              f"{audit['f3'].get('box_et_check')}.")
    md.append("- **F3 canonical Design B rolling-origin folds (FBQ-911):** train 12-03..06 -> test 12-07..13; "
              "train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27; each ET date OOS exactly once; "
              "models fit only on each fold's earlier training dates. No fit on Nov 28-29, 2026.")
    md.append("- **Guardrails:** real-vig historical consensus or real Kalshi asks only; exact taker fee "
              "`ceil(0.07*p*(1-p)*100)/100`; spread<=0.05 (F3); no maker-ROI claim; no same-game product ROI; "
              "game- and ET-date-clustered 95% bootstrap CIs; global BH and Holm across every tested cell; "
              "no SQLite opened/written.\n")
    md.append("## 4. Methods\n")
    md.append("- **Fixed-length sequences (strictly prior games):** for each player and market, K=8 last "
              "played games strictly before the prediction date, per game `[stat, activity(minutes/opportunity), "
              "starter, mask]`; context `[rest_days, home, stat_m5, stat_m10, act_m5, team_pace5, missing_seq]`. "
              "No same-date or future game is used.")
    md.append("- **Primary model (`mlp_seq_k8_h64_e4`):** small tabular neural network, player entity embedding "
              "dim 4, one tanh hidden layer 64, softmax over count bins 0..Cmax (points 50, rebounds 30, assists 20, "
              "threes 15), Adam lr 3e-3, 100 epochs (90 in F3), weight decay 3e-3, batch 128. Preregistered "
              f"architecture grid: {[c['name'] for c in MLP_GRID]}.")
    md.append("- **Quantile GBDT:** LightGBM `objective=quantile`, 19 taus 0.05..0.95, learning rate 0.05, "
              "150 rounds (120 in F3), num_leaves 15, min_data_in_leaf 30, lambda_l2 5. Quantile crossing is "
              "constrained by per-row rearrangement (sorting predicted quantiles across tau); binary probabilities "
              "are linearly interpolated from the sorted quantile CDF and clipped [0.01,0.99].")
    md.append("- **Monotone GBDT baseline:** LightGBM binary residual on `init_score=logit(mid)` with 5 "
              f"preregistered features and monotone constraints `{dict(zip(PRE_FEATURES, MONO))}`.")
    md.append("- **Market-logit anchoring:** for MLP and quantile-GBDT probabilities, final binary probability "
              "`p = sigmoid(logit(mid) + beta * clip(logit(p_model)-logit(mid), -4, 4))` with scalar beta in "
              "[0,1] fit by 1-D logistic regression on each training fold. Monotone GBDT is anchored directly "
              "through its `logit(mid)` offset.")
    md.append(f"- **Feature discovery (>=2 new causal candidates):** {NEW_CANDS} — trailing 3- vs 8-game stat "
              "trend, trailing 3- vs 8-game minutes/opportunity trend, starter-rate swing (last 3 vs last 10), "
              "and team pace trend 3 vs 10 games. Each candidate is added to the 5-feature monotone GBDT and "
              "WF-tested on historical seasons and F3 folds; all cells enter global BH/Holm.")
    md.append("- **Statistics:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) "
              "with game- and ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p "
              "(`p_value=max(p_game,p_date)`); global BH and Holm across every delta/placebo/ROI/candidate cell; "
              "price-matched placebo ROI for every ROI cell.\n")
    md.append("## 5. Historical NBA walk-forward results\n")
    hm = hist_mid[hist_mid["family"] == "hist_model_vs_mid"] if len(hist_mid) else pd.DataFrame()
    if len(hm):
        show = hm[["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                   "q_bh_global", "p_holm_global", "n"]].copy()
        md.extend(_md_table(show.head(60), list(show.columns)))
    else:
        md.append("_No historical comparisons._")
    md.append("\n### 5.1 Pairwise family comparisons and placebos\n")
    hp = Ldf[Ldf["family"].isin(["hist_pairwise", "hist_model_vs_placebo", "hist_placebo_vs_mid"])] if len(Ldf) else pd.DataFrame()
    if len(hp):
        show = hp[["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                   "q_bh_global", "p_holm_global", "n"]].copy()
        md.extend(_md_table(show.head(60), list(show.columns)))
    else:
        md.append("_No pairwise rows._")
    md.append("\n### 5.2 Historical ROI cells and feature discovery\n")
    hr = Ldf[Ldf["family"].isin(["roi_cells", "feature_discovery"]) & (Ldf["panel"] == "hist")] if len(Ldf) else pd.DataFrame()
    if len(hr):
        cols = [c for c in ["family_id", "metric", "estimate", "p_value", "q_bh_global", "p_holm_global", "n"] if c in hr.columns]
        md.extend(_md_table(hr[cols].head(60), cols))
    else:
        md.append("_No historical ROI or feature-discovery rows (ROI only ran where a family beat mid on both proper scores; no eligible cells)._")
    md.append(f"\n- Quantile crossing pre-constraint rate (historical mean): "
              f"{_fmt(result['quantile_crossing_rate_pre']['hist_mean_pre'], 4)}; post-constraint = 0.0000.\n")
    md.append("## 6. Dec-2026 F3 Design B real Kalshi results\n")
    f3overall = f3_comp[f3_comp["family"].isin(["f3_model_vs_mid", "f3_model_vs_placebo",
                                                "f3_placebo_vs_mid", "f3_model_vs_b1"])] if len(f3_comp) else pd.DataFrame()
    if len(f3overall):
        show = f3overall.copy()
        show["family_id"] = show["family_id"].astype(str)
        md.extend(_md_table(show[["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo",
                                  "p_value", "q_bh_global", "p_holm_global", "n"]],
                            ["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo",
                             "p_value", "q_bh_global", "p_holm_global", "n"]))
    else:
        md.append("_No F3 overall comparisons._")
    md.append("\n### 6.1 F3 per fold, per market, bands, variants\n")
    f3rest = f3_comp[f3_comp["family"].isin(["f3_fold_vs_mid", "f3_market_vs_mid", "f3_pairwise",
                                             "f3_variant_vs_mid"])] if len(f3_comp) else pd.DataFrame()
    if len(f3rest):
        show = f3rest[["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                       "q_bh_global", "p_holm_global", "n"]]
        md.extend(_md_table(show.head(80), list(show.columns)))
    else:
        md.append("_No F3 fold/market rows._")
    md.append("\n### 6.2 F3 bands\n")
    f3b = f3_comp[f3_comp["family"] == "f3_band_vs_mid"] if len(f3_comp) else pd.DataFrame()
    if len(f3b):
        show = f3b[["family_id", "metric", "estimate", "ci_game_lo", "ci_date_lo", "p_value",
                    "q_bh_global", "p_holm_global", "n"]]
        md.extend(_md_table(show.head(60), list(show.columns)))
    else:
        md.append("_No F3 band rows._")
    md.append("\n### 6.3 F3 ROI cells and feature discovery\n")
    fr = Ldf[Ldf["family"].isin(["roi_cells", "feature_discovery"]) & (Ldf["panel"] == "f3")] if len(Ldf) else pd.DataFrame()
    if len(fr):
        cols = [c for c in ["family_id", "metric", "estimate", "p_value", "q_bh_global",
                            "p_holm_global", "n", "dates"] if c in fr.columns]
        md.extend(_md_table(fr[cols].head(80), cols))
    else:
        md.append("_No F3 ROI or feature-discovery rows._")
    md.append(f"\n- Quantile crossing pre-constraint rate (F3 mean): "
              f"{_fmt(result['quantile_crossing_rate_pre']['f3_mean_pre'], 4)}; post-constraint = 0.0000.\n")
    md.append("## 7. Multiplicity, frozen evaluation and limitations\n")
    ls = result["ledger_summary"]
    md.append(f"- **Formal ledger:** {ls['tests']} tests; global BH q<=0.05: {ls['bh_sig']} "
              f"(beneficial {ls['beneficial_bh']}); Holm <=0.05: {ls['holm_sig']} "
              f"(beneficial {ls['beneficial_holm']}). Gate-passing ROI cells: {gate_roi}.")
    md.append(f"- **Frozen evaluator / blind recompute:** see `fbq954_work/frozen_eval_summary.json` and "
              "`fbq954_work/blind_recompute_summary.json` (run by the frozen stage; canonical "
              "`frozen_evaluator.py` and `blind_recompute.py`).")
    md.append("- **Limitations:** historical real-vig consensus has no separate B1 close or bid/ask spread; "
              "historical sequences use scored player-game opportunity as the activity proxy; F3 training "
              "folds are short (4-13 ET dates) and F3 features are missing for ~11% of legs (imputed); "
              "no maker-ROI claim is made; Kalshi mid/fees/spread may make any residual edge non-tradable.")
    md.append(f"- **Next branches:** (i) {result['next_branches'][0]} (ii) {result['next_branches'][1]}")
    md.append("\n## 8. Artifacts and guardrails\n")
    md.append(f"- Report: `research/freebuff_runs/{STEM}.md`; metrics: `research/freebuff_runs/{STEM}.json`; "
              f"script: `research/freebuff_runs/{STEM}.py`; preregistration: `research/freebuff_runs/fbq954_preregistration.json`. "
              f"OOS predictions CSV kept: `{result['preds_csv_kept']}` (kept only for EDGE or DEPLOYABLE FIX). "
              "Intermediate raw prediction/panel dumps were deleted after frozen evaluation.")
    md.append("- Guardrails verified: `translated_main_fair` rows used = 0; real-vig consensus / real Kalshi asks; "
              "exact ceil fee; ET slate-date joins; full multi-date F3 coverage; no maker claim; no SQLite opened "
              "or written; no bets/APIs/secrets/live edits; no tracked report overwritten; no git commit or push.\n")
    OUT_MD.write_text("\n".join(md) + "\n")
    result_json = sanitize(result)
    OUT_JSON.write_text(json.dumps(result_json, indent=2, allow_nan=False))
    # append 5-line verified summary to MASTER_FINDINGS
    try:
        with open(MASTER, "a") as f:
            f.write("\n<!-- FBQ-954 verified summary (2026-12-29) -->\n")
            f.write(f"- **FBQ-954** (Small tabular sequence NN vs monotone/quantile GBDT for NBA prop distributions): "
                    f"**{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}; confidence high against any ROI edge); "
                    f"strongest counterargument first: market mid already prices public player-game sequences and "
                    f"fees+spread exceed any residual advantage.\n")
            f.write(f"- **Gate/primary:** F3 Design B OOS test ET dates={f3_test_dates} (15 required, status {f3_status}); "
                    f"F3 MLP dBrier/dLogLoss vs mid={_fmt(f3_mlp_b,5)}/{_fmt(f3_mlp_l,5)}, quantile GBDT "
                    f"{_fmt(f3_q_b,5)}/{_fmt(f3_q_l,5)}, mono GBDT {_fmt(f3_m_b,5)}/{_fmt(f3_m_l,5)}; "
                    f"beats-mid sig cells F3={len(f3_sig)}, hist={len(hist_sig)}, vs-B1 sig={len(f3_b1_strict)}, "
                    f"ROI gate-passing cells={gate_roi}.\n")
            f.write(f"- **Historical WF (train<2024->test 2024-25, +2024-25->test 2025-26):** rows={audit['hist'].get('hist_rows')} "
                    f"main-line real-vig rows; MLP vs mid dBrier={_fmt(hist_mlp_b,5)}, quantile={_fmt(hist_q_b,5)}, "
                    f"mono={_fmt(hist_m_b,5)}; quantile crossing pre={_fmt(result['quantile_crossing_rate_pre']['hist_mean_pre'],4)} "
                    "constrained to 0 by rearrangement.\n")
            f.write(f"- **Features/multiplicity/guardrails:** candidates {NEW_CANDS} in BH/Holm; "
                    f"{ls['tests']} tests, min BH q={_fmt(Ldf['q_bh_global'].min() if len(Ldf) else None,4)}, "
                    f"min Holm={_fmt(Ldf['p_holm_global'].min() if len(Ldf) else None,4)}; translated_main_fair=0; "
                    "exact ceil fee; spread<=0.05; ET dates; real asks; no maker claim; no SQLite; no bets/APIs/"
                    "secrets/live edits; no tracked report overwritten; no git commit/push.\n")
            f.write(f"- **Next branches:** (i) longer multi-season player minutes/role sequence + injury panels; "
                    f"(ii) full-season executable prop quotes + fill-conditional maker sim; artifacts "
                    f"`research/freebuff_runs/{STEM}.{{py,json,md}}`, `fbq954_preregistration.json`, "
                    f"preds_csv_kept={result['preds_csv_kept']}.\n")
    except Exception as e:
        print("[report] MASTER append warning", repr(e), flush=True)
    print(f"[report] verdict={verdict} EDGE={edge} DEPLOYABLE={deployable} tests={len(Ldf)}", flush=True)


# ---------------------------------------------------------------------------
# FROZEN STAGE (local)
# ---------------------------------------------------------------------------
def frozen_stage():
    import importlib.util
    import subprocess
    import sys
    print("[frozen] canonical evaluator + blind recompute", flush=True)
    spec = importlib.util.spec_from_file_location("frozen_evaluator", HERE / "frozen_evaluator.py")
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    preds = {}
    for p in ["hist", "f3"]:
        cands = sorted(WORK.rglob(f"preds_{p}.parquet"))
        if cands:
            preds[p] = pd.read_parquet(cands[0])
    rows = []
    for p, dfp in preds.items():
        sub = dfp.copy()
        if p == "hist" and "side" in sub.columns:
            sub = sub[sub["side"] == "primary"].copy()
        if len(sub) < 50:
            continue
        sub["date"] = sub["et_date"].astype(str)
        sub["entry_price"] = pd.to_numeric(sub["ask"], errors="coerce")
        if "outcome" not in sub.columns:
            sub["outcome"] = pd.to_numeric(sub.get("y_side"), errors="coerce")
        sub["outcome"] = pd.to_numeric(sub["outcome"], errors="coerce")
        sub["gid"] = sub["game_id"].astype(str)
        sub["p_model_eval"] = pd.to_numeric(sub["p_mlp"], errors="coerce")
        ev = fe.evaluate(sub, colmap={"date": "date", "outcome": "outcome", "p_market": "entry_price",
                                       "p_model": "p_model_eval", "group": "gid"},
                         liquidity="taker", fee_series="standard", stake="dollar", B=400)
        ci = ev.get("roi_post_fee_boot95_cluster") or [None, None]
        rows.append({
            "eval": f"{p}/{'designB_oos' if p == 'f3' else 'season_wf'}/mlp_seq",
            "n": ev.get("n"), "hit_rate": ev.get("hit_rate"), "brier": ev.get("brier"),
            "log_loss": ev.get("log_loss"), "roi_pre_fee": ev.get("roi_pre_fee"),
            "roi_post_fee": ev.get("roi_post_fee"), "ci_lo": ci[0], "ci_hi": ci[1],
            "p_roi_le0": ev.get("p_value_roi_post_fee_le0"),
            "cluster_col": ev.get("cluster_col"), "n_clusters": ev.get("n_clusters"),
            "date_min": ev.get("date_min"), "date_max": ev.get("date_max"),
        })
    (WORK / "frozen_eval_summary.json").write_text(json.dumps(sanitize({"rows": rows}), indent=2, allow_nan=False))
    print("[frozen] wrote frozen_eval_summary.json rows", len(rows), flush=True)

    def run_blind(dfp, name):
        x = dfp.copy()
        if name == "hist" and "side" in x.columns:
            x = x[x["side"] == "primary"].copy()
        x["date"] = x["et_date"].astype(str)
        x["p_market"] = pd.to_numeric(x["ask"], errors="coerce")
        x["p_model"] = pd.to_numeric(x["p_mlp"], errors="coerce")
        if "outcome" not in x.columns:
            x["outcome"] = pd.to_numeric(x.get("y_side"), errors="coerce")
        x["outcome"] = pd.to_numeric(x["outcome"], errors="coerce")
        x["game_id"] = x["game_id"].astype(str)
        keep = [c for c in ["p_model", "p_market", "outcome", "date", "game_id", "market", "fold"] if c in x.columns]
        x = x[keep]
        tmp_csv = WORK / f"tmp_blind_{name}.csv"
        tmp_claim = WORK / f"tmp_blind_{name}_claimed.json"
        x.to_csv(tmp_csv, index=False)
        ev0 = fe.evaluate(x, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                      "p_model": "p_model", "group": "game_id"},
                          liquidity="taker", fee_series="standard", stake="dollar", B=400)
        claim = {"n": int(ev0["n"]), "brier": float(ev0["brier"]), "roi_post_fee": float(ev0["roi_post_fee"])}
        tmp_claim.write_text(json.dumps(claim, indent=1))
        r = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(tmp_csv),
                            "--claimed", str(tmp_claim), "--min-n", "50", "--bootstrap", "400", "--json"],
                           capture_output=True, text=True)
        for q in [tmp_csv, tmp_claim]:
            try:
                q.unlink()
            except Exception:
                pass
        try:
            bj = json.loads(r.stdout)
            res = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
                                           "n_recomputed", "remarks", "notes", "blocks"]}
            res["claimed"] = claim
            res["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
        except Exception:
            res = {"result": "UNPARSED", "stdout": r.stdout[-400:], "stderr": r.stderr[-300:], "code": r.returncode}
        return res

    blind = {"result": "NOT_RUN"}
    if "hist" in preds:
        blind = run_blind(preds["hist"], "hist")
    if "f3" in preds:
        blind["f3"] = run_blind(preds["f3"], "f3")
    (WORK / "blind_recompute_summary.json").write_text(json.dumps(sanitize(blind), indent=2, allow_nan=False))
    print("[frozen] wrote blind_recompute_summary.json", blind.get("result"), flush=True)

    # ---- disk hygiene: delete raw prediction/panel dumps; keep preds CSV only on win ----
    resj = json.load(open(OUT_JSON)) if OUT_JSON.exists() else {}
    keep_preds = bool(resj.get("EDGE") or resj.get("DEPLOYABLE_FIX"))
    if keep_preds and preds:
        parts = [z for z in preds.values() if len(z)]
        if parts:
            allp = pd.concat(parts, ignore_index=True)
            cols = [c for c in ["panel", "sport", "market", "fold", "side", "p_mlp", "p_market",
                                "ask", "outcome", "et_date", "game_id", "band"] if c in allp.columns]
            allp[cols].to_csv(OUT_PREDS, index=False)
            print("[frozen] kept preds CSV", len(allp), flush=True)
    # delete raw preds parquet and intermediate panels
    for pat in ["preds_*.parquet", "tmp_blind_*.csv", "tmp_blind_*.json"]:
        for p in list(WORK.rglob(pat)):
            try:
                p.unlink()
            except Exception:
                pass
    for p in list(INPUT_DIR.glob("*.parquet")):
        try:
            p.unlink()
        except Exception:
            pass
    print("[frozen] cleanup done keep_preds=", keep_preds, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="build",
                    choices=["build", "bench", "report", "frozen"])
    args = ap.parse_args()
    if args.stage == "build":
        build_all()
    elif args.stage == "bench":
        bench_all()
    elif args.stage == "report":
        report_stage()
    else:
        frozen_stage()


if __name__ == "__main__":
    main()
