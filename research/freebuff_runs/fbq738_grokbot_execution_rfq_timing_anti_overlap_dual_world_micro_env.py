#!/usr/bin/env python3
"""FBQ-738: Execution & Portfolio Microstructure Suite.

Modules:
  1. Kalshi RFQ timing & pregame liquidity windows (quote_time_log + shadow_sim).
  2. Portfolio anti-overlap across daily slips (10/15/20/25-leg slips).
  3. Pre-tip questionable-player dual-world lineup sim (on/off beneficiaries).
  4. Physical micro-environment layer (NFL weather, NBA/NHL altitude/B2B, rink/home).

Research only. Read-only derived parquet/pkl/jsonl inputs. Zero SQLite opened,
zero live wiring, zero bets/orders/APIs/secrets. Writes only under research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-738"
STEM = "fbq738_grokbot_execution_rfq_timing_anti_overlap_dual_world_micro_env"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq738_work"

LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
NBA_PF = ROOT / "data/nba_factors/player_features.pkl"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
NCAAB_DS = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
INJ_SNAP = HERE / "gh011_work/gh011_injury_snapshots.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7382026
SMOKE = os.environ.get("FBQ738_SMOKE", "0") == "1"
B_BOOT = 200 if SMOKE else 2000
B_P = 400 if SMOKE else 10000
MC_R = 12 if SMOKE else 200
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"11-28", "11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NBA_MKTS = ["pts", "reb", "ast", "tpm"]
NHL_MKTS = ["player_points", "player_shots_on_goal"]
NFL_MKTS = ["player_receptions", "player_reception_yds", "player_rush_yds"]
NCAAB_MKTS = ["moneyline", "spread", "total"]
SPORT_MARKETS = {"NBA": NBA_MKTS, "NHL": NHL_MKTS, "NFL": NFL_MKTS, "NCAAB": NCAAB_MKTS}
F3_SERIES_MKT = {
    "NBA": {"KXNBAPTS": "pts", "KXNBAAST": "ast", "KXNBAREB": "reb", "KXNBA3PT": "tpm"},
    "NHL": {"KXNHLPTS": "player_points", "KXNHLSOG": "player_shots_on_goal"},
}
TEAM_FULL = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR", "Utah Jazz": "UTA",
    "Washington Wizards": "WAS",
}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[FBQ-738 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.ndarray,)):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_injury_name(s):
    if not isinstance(s, str) or "," not in s:
        return norm_name(s)
    a, b = s.split(",", 1)
    return norm_name(f"{b.strip()} {a.strip()}")


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "TB": "TBL", "SJ": "SJS", "NJ": "NJD", "LV": "VGK"}
    return alias.get(s, s)


def untracked_path(p: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            for suffix in ["_v2", "_v3", "_v4"]:
                q = p.with_name(p.stem + suffix + p.suffix)
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     str(q.relative_to(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return p.with_name(p.stem + "_vnew" + p.suffix)
    except Exception:
        pass
    return p


for _p, _n in [(OUT_JSON, "json"), (OUT_MD, "md"), (OUT_PREDS, "preds")]:
    _q = untracked_path(_p)
    if _q != _p:
        if _n == "json":
            OUT_JSON = _q
        elif _n == "md":
            OUT_MD = _q
        else:
            OUT_PREDS = _q

if SMOKE:
    OUT_JSON = HERE / f"{STEM}_smoke.json"
    OUT_MD = HERE / f"{STEM}_smoke.md"
    OUT_PREDS = HERE / f"{STEM}_smoke_preds.csv"



def _codes(vals):
    u, inv = np.unique(np.asarray(vals).astype(str), return_inverse=True)
    return inv, len(u)


def _ci95(x):
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def cluster_boot(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return [None, None], None
    delta = delta[m]
    codes, C = _codes(np.asarray(clusters)[m])
    if C < 5:
        return [None, None], None
    sums = np.bincount(codes, weights=delta, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    h = int.from_bytes(hashlib.md5(label.encode()).digest()[:8], "little") % (2 ** 31 - 1)
    rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(delta.mean())
    p = float((np.sum(bs <= 0) + 1) / (B + 1)) if d0 >= 0 else float((np.sum(bs >= 0) + 1) / (B + 1))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None,
                "ci_gid": [None, None], "ci_date": [None, None], "p_cons": None,
                "ci_pos": False}
    profit = profit[m]
    cost = cost[m]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "n_gid": int(len(set(gid.tolist()))),
           "n_dates": int(len(set(date.tolist())))}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        P = np.bincount(codes, weights=profit, minlength=C)
        K = np.bincount(codes, weights=cost, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        p = float((np.sum(rb <= 0) + 1) / (B + 1))
        out[f"p_{tag}"] = p
        ps.append(p)
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def cluster_boot_roi_diff(pa, ca, pb, cb, gid, date, B=B_BOOT, label="rdf"):
    """Bootstrap ROI_B - ROI_A paired by cluster (positive = B better)."""
    arrays = [np.asarray(x, float) for x in (pa, ca, pb, cb)]
    m = np.ones(len(arrays[0]), bool)
    for x in arrays:
        m &= np.isfinite(x)
    m &= (arrays[1] > 0) & (arrays[3] > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi_diff": None,
                "p_cons": None, "ci_pos": False}
    pa, ca, pb, cb = [x[m] for x in arrays]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    out = {"n": int(len(pa)), "roi_a": float(pa.sum() / ca.sum()),
           "roi_b": float(pb.sum() / cb.sum()),
           "roi_diff": float(pb.sum() / cb.sum() - pa.sum() / ca.sum())}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        PA = np.bincount(codes, weights=pa, minlength=C)
        CA = np.bincount(codes, weights=ca, minlength=C)
        PB = np.bincount(codes, weights=pb, minlength=C)
        CB = np.bincount(codes, weights=cb, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        ra = PA[idx].sum(1) / np.maximum(CA[idx].sum(1), 1e-12)
        rb = PB[idx].sum(1) / np.maximum(CB[idx].sum(1), 1e-12)
        diff = rb - ra
        out[f"ci_{tag}"] = _ci95(diff)
        p = float((np.sum(diff <= 0) + 1) / (B + 1))  # one-sided improvement > 0
        out[f"p_{tag}"] = p
        ps.append(p)
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return np.clip(q, 0.0, 1.0)


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        out[i] = val
        prev = val
    return np.clip(out, 0.0, 1.0)


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_clip(p, eps=1e-5):
    return logit(np.clip(np.asarray(p, float), eps, 1 - eps))


def fit_offset_logistic(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, float)
    y = np.asarray(ytr, float)
    o = np.asarray(off, float)
    if Xtr.ndim == 1:
        Xtr = Xtr[:, None]
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    n, k = Z.shape

    def fobj(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        return float(np.mean(np.logaddexp(0, z) - y * z)
                     + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(n, 1))

    def grad(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        p = expit(z)
        e = (p - y) / max(n, 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(n, 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(k + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 250})
    return r.x, mu, sd


def predict_offset_logistic(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, float), -50, 50)),
                   1e-5, 1 - 1e-5)


def pq_list(paths):
    return "[" + ",".join("'" + str(p).replace("'", "''") + "'" for p in paths) + "]"


def market_from_series(sport, series):
    return F3_SERIES_MKT.get(sport, {}).get(str(series))


# ---------------------------------------------------------------- data loading
def load_hist_legs():
    log("loading historical real-vig YES legs (translated_main_fair banned)")
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=1")
    cols = """sport, season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair, hit,
      price_source, actual, f_mean, f_sd, f_z, f_rest_days, f_b2b, f_travel, f_tz, f_pace, f_dvp,
      f_n_prior, f_toi, f_pp_toi, f_pp_share, f_rest, f_wind, f_temp, f_ewm5_stat, f_ewm5_usage,
      f_target_share, f_wopr, f_snap, f_spread, f_total, f_implied, f_abs_spread, f_is_qb, f_is_rb,
      f_is_wr, f_is_te, f_early, f_min_games, f_tempo, f_pred_tempo, f_neutral, f_is_conf,
      f_home_games, f_away_games, f_home_cont, f_away_cont, f_blowout, f_p_pf36, f_pct_min24, f_pct_min20"""
    raw = con.execute(f"""
      SELECT {cols} FROM '{LEGS}'
      WHERE price_source IN ({",".join(["'" + s + "'" for s in REAL_SOURCES])})
        AND UPPER(side)='YES' AND date IS NOT NULL
    """).fetchdf()
    n_total = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}'").fetchall()[0][0])
    n_trans = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE price_source='translated_main_fair'").fetchall()[0][0])
    con.close()
    audit = {"total_legs_rows": n_total, "translated_main_fair_rows_available": n_trans,
             "translated_main_fair_rows_used": 0}
    df = raw.copy()
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["date"].astype(str).str[:10]
    df["gid"] = df["gid"].astype(str)
    df["entity"] = df["entity"].astype(str)
    df["nk"] = df["entity"].map(norm_name)
    n_before = len(df)
    df = df[df["fair"].between(1e-4, 1 - 1e-4) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["hit"].isin([0, 1])].copy()
    df = df[(df["fair"] - df["ask"]).abs() > 1e-9].copy()
    df["spread_proxy"] = (df["ask"] - df["fair"]).abs()
    n_spread = int((df["spread_proxy"] > SPREAD_MAX).sum())
    df = df[df["spread_proxy"] <= SPREAD_MAX].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    for c in [c for c in df.columns if c.startswith("f_")]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    audit.update({"realvig_yes_rows": int(len(df)), "dropped_nonfinite": int(n_before - len(df)),
                  "spread_proxy_dropped": n_spread,
                  "by_sport": {str(k): int(v) for k, v in df["sport"].value_counts().items()},
                  "by_sport_season": {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "season"]).size().items()},
                  "sources_used": sorted(df["price_source"].unique().tolist())})
    for fold in FOLDS:
        tr = set(df[df["season"].isin(fold["train"])]["gid"])
        te = set(df[df["season"] == fold["test"]]["gid"])
        audit[f"gid_overlap_{fold['name']}"] = int(len(tr & te))
    log(f"hist real-vig YES rows={len(df):,} by_sport={audit['by_sport']}")
    return df.reset_index(drop=True), audit


def parse_raw_nba_2026_teams():
    files = []
    for pat in ["data/raw/nba_v2/box/*.json", "data/raw/nba_box/*.json"]:
        files.extend(sorted(glob.glob(str(ROOT / pat))))
    seen, rows = set(), []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        try:
            dt = pd.Timestamp(str(d.get("date", ""))).tz_convert(ET)
        except Exception:
            continue
        date_et = dt.strftime("%Y-%m-%d")
        seen.add(gid)
        teams = []
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if ab and ab not in teams:
                teams.append(ab)
        for ab in teams:
            rows.append({"gid": gid, "date": date_et, "team": ab})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates(["gid", "team"])
    df["date_dt"] = pd.to_datetime(df["date"])
    df = df.sort_values(["team", "date_dt", "gid"])
    prev = df.groupby("team")["date_dt"].shift()
    df["env_rest"] = (df["date_dt"] - prev).dt.days
    df["env_b2b"] = (df["env_rest"] <= 1).astype(float)
    return df


def parse_raw_nhl_2026_teams():
    files = sorted(glob.glob(str(ROOT / "data/raw/nhl_box/*.json")))
    seen, rows = set(), []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        try:
            dt = pd.Timestamp(str(d.get("startTimeUTC", ""))).tz_convert(ET)
        except Exception:
            continue
        date_et = dt.strftime("%Y-%m-%d")
        seen.add(gid)
        away = norm_team((d.get("awayTeam") or {}).get("abbrev", ""))
        home = norm_team((d.get("homeTeam") or {}).get("abbrev", ""))
        if away:
            rows.append({"gid": gid, "date": date_et, "team": away, "opp": home, "home": 0.0})
        if home:
            rows.append({"gid": gid, "date": date_et, "team": home, "opp": away, "home": 1.0})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates(["gid", "team"])
    df["date_dt"] = pd.to_datetime(df["date"])
    df = df.sort_values(["team", "date_dt", "gid"])
    prev = df.groupby("team")["date_dt"].shift()
    df["env_rest"] = (df["date_dt"] - prev).dt.days
    df["env_b2b"] = (df["env_rest"] <= 1).astype(float)
    return df


def init_env_cols(df):
    for c in ["env_wind", "env_wind_ge15", "env_cold_le32", "env_outdoor", "env_bad_weather",
              "env_pass_rate", "env_temp", "env_altitude_visitor", "env_b2b", "env_rest",
              "env_travel_k", "env_tz", "env_rink_sog", "env_home", "env_opp_rink_sog",
              "env_alt_second_night", "c_alt_b2b", "c_wind_pass_stack", "c_rink_home",
              "dw_delta_z", "dw_has_q", "dw_n_q"]:
        if c not in df.columns:
            df[c] = np.nan
    return df


def attach_hist_env(hist):
    log("attaching causal micro-env features to historical legs")
    hist = init_env_cols(hist.copy())
    audits = {}
    # NBA
    nb = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player", "team", "opp", "h",
                                            "altitude_visitor", "b2b", "rest_days",
                                            "tz_shift", "travel_miles", "pace_game"])
    nb["gid"] = nb["gid"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb["nk"] = nb["player"].map(norm_name)
    nb["team_n"] = nb["team"].map(norm_team)
    nb["opp_n"] = nb["opp"].map(norm_team)
    nb["h_n"] = nb["h"].map(norm_team)
    nb = nb.drop_duplicates(["gid", "nk"])
    keep = ["gid", "nk", "pid", "team_n", "opp_n", "h_n", "altitude_visitor", "b2b",
            "rest_days", "tz_shift", "travel_miles", "pace_game"]
    nb = nb[keep].rename(columns={
        "team_n": "team_n", "opp_n": "opp_n", "h_n": "h_n", "pid": "pid",
        "altitude_visitor": "env_altitude_visitor", "b2b": "env_b2b",
        "rest_days": "env_rest", "tz_shift": "env_tz", "travel_miles": "env_travel_k",
        "pace_game": "env_pace"}).drop_duplicates(["gid", "nk"])
    m = hist["sport"] == "NBA"
    base_cols = [c for c in hist.columns if not c.startswith(("env_", "c_", "dw_"))]
    a = hist.loc[m, base_cols].merge(nb, on=["gid", "nk"], how="left")
    a["env_home"] = (a["h_n"] == a["team_n"]).astype(float)
    audits["NBA"] = {"rows": int(len(a)), "team_match_rate": float(a["team_n"].notna().mean()),
                     "altact": int(a["env_altitude_visitor"].fillna(0).sum()),
                     "b2b_rate": float(a["env_b2b"].fillna(0).mean())}
    hist = pd.concat([a, hist[~m]], ignore_index=True)
    # NHL
    cf = pd.read_parquet(NHL_CF, columns=["gid", "player", "pid"])
    cf["gid"] = cf["gid"].astype(str)
    cf["nk"] = cf["player"].map(norm_name)
    cf = cf.drop_duplicates(["gid", "nk"])
    nh = pd.read_parquet(NHL_DS, columns=["gid", "pid", "team", "b2b", "rest", "travel_km",
                                         "rink_sog", "home", "opp", "opp_rink_sog", "opp_b2b"])
    nh["gid"] = nh["gid"].astype(str)
    nh["pid"] = nh["pid"].astype(str)
    nh["team_n"] = nh["team"].map(norm_team)
    nh["opp_n"] = nh["opp"].map(norm_team)
    nh = nh.drop_duplicates(["gid", "pid"]).rename(columns={
        "b2b": "env_b2b", "rest": "env_rest", "travel_km": "env_travel_k",
        "rink_sog": "env_rink_sog", "home": "env_home", "opp_rink_sog": "env_opp_rink_sog",
        "opp_b2b": "env_opp_b2b", "team_n": "team_n", "opp_n": "opp_n"})
    m = hist["sport"] == "NHL"
    nleg = hist.loc[m, base_cols].merge(cf, on=["gid", "nk"], how="left")
    nleg = nleg.merge(nh, on=["gid", "pid"], how="left")
    nleg["env_altitude_visitor"] = ((nleg["env_home"] == 0) & (nleg["opp_n"].isin(["COL", "UTA"]))).astype(float)
    nleg = init_env_cols(nleg)
    audits["NHL"] = {"rows": int(len(nleg)), "pid_match_rate": float(nleg["pid"].notna().mean()),
                     "feature_match_rate": float(nleg["env_b2b"].notna().mean())}
    cols_nhl = list(dict.fromkeys(hist.columns.tolist() + [c for c in nleg.columns if c not in hist.columns]))
    for c in cols_nhl:
        if c not in nleg.columns:
            nleg[c] = np.nan
        if c not in hist.columns:
            hist[c] = np.nan
    hist = pd.concat([nleg[cols_nhl], hist[~m][cols_nhl]], ignore_index=True)
    # NFL
    nf = pd.read_parquet(NFL_DS, columns=["gid", "player_name", "dome", "temp_f", "wind_mph",
                                         "roof_outdoors", "roof_open", "wind_ge10", "wind_ge15",
                                         "cold_le32", "bad_weather", "team_pass_rate_ewm5",
                                         "home_flag"])
    nf["gid"] = nf["gid"].astype(str)
    nf["nk"] = nf["player_name"].map(norm_name)
    nf = nf.drop_duplicates(["gid", "nk"]).rename(columns={
        "temp_f": "env_temp", "wind_mph": "env_wind", "roof_outdoors": "env_outdoor",
        "wind_ge15": "env_wind_ge15", "cold_le32": "env_cold_le32",
        "bad_weather": "env_bad_weather", "team_pass_rate_ewm5": "env_pass_rate",
        "home_flag": "env_home"})
    m = hist["sport"] == "NFL"
    fleg = hist.loc[m, base_cols].merge(nf, on=["gid", "nk"], how="left")
    fleg["env_wind"] = fleg["env_wind"].fillna(pd.to_numeric(fleg["f_wind"], errors="coerce"))
    fleg["env_temp"] = fleg["env_temp"].fillna(pd.to_numeric(fleg["f_temp"], errors="coerce"))
    fleg = init_env_cols(fleg)
    audits["NFL"] = {"rows": int(len(fleg)), "match_rate": float(fleg["env_outdoor"].notna().mean()),
                     "wind_ge15_rate": float(fleg["env_wind_ge15"].fillna(0).mean()),
                     "outdoor_rate": float(fleg["env_outdoor"].fillna(0).mean())}
    cols_nfl = list(dict.fromkeys(hist.columns.tolist() + [c for c in fleg.columns if c not in hist.columns]))
    for c in cols_nfl:
        if c not in fleg.columns:
            fleg[c] = np.nan
        if c not in hist.columns:
            hist[c] = np.nan
    hist = pd.concat([fleg[cols_nfl], hist[~m][cols_nfl]], ignore_index=True)
    hist = init_env_cols(hist)
    for c in ["env_wind", "env_wind_ge15", "env_cold_le32", "env_outdoor", "env_bad_weather",
              "env_pass_rate", "env_temp", "env_altitude_visitor", "env_b2b", "env_rest",
              "env_travel_k", "env_tz", "env_rink_sog", "env_home", "env_opp_rink_sog",
              "env_alt_second_night", "env_pace"]:
        hist[c] = pd.to_numeric(hist.get(c), errors="coerce")
    hist["c_alt_b2b"] = hist["env_altitude_visitor"].fillna(0) * hist["env_b2b"].fillna(0)
    hist["c_wind_pass_stack"] = (hist["env_outdoor"].fillna(0) * hist["env_wind_ge15"].fillna(0)
                                 * hist["env_pass_rate"].fillna(0))
    hist["c_rink_home"] = hist["env_rink_sog"].fillna(0) * hist["env_home"].fillna(0)
    log(f"hist env audits: {audits}")
    return hist.reset_index(drop=True), audits


def load_f3_quotes():
    log("loading F3 Dec-2026 real Kalshi quotes + results (ET slate dates)")
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=1")
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchall()[0][0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JL)]).fetchall()[0][0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             event_ticker, CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             CAST(model_p AS DOUBLE) model_p, CAST(main_line_rank AS DOUBLE) mlr,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({pq_list(fs)}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({pq_list(fs)}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchall()[0][0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({pq_list(fs)}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchall()[0][0])
    n_pregame_ingame = int(con.execute(f"""SELECT COUNT(*) FROM read_parquet({pq_list(fs)}, union_by_name=true)
        WHERE NOT pregame""").fetchall()[0][0])
    con.close()
    df = df[~df["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["own_mid"] = (df["bid"] + df["ask"]) / 2.0
    df["mid"] = df["own_mid"]
    df["spread"] = df["ask"] - df["bid"]
    df["is_main"] = 0
    yes = df[df["side"] == "yes"].copy()
    yes["dist50"] = (yes["own_mid"] - 0.5).abs()
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    yes = yes.merge(main, on=["game_id", "player", "series"], how="left")
    yes["is_main"] = (np.abs(yes["line"] - yes["main_line"]).fillna(99) <= 0.01).astype(int)
    df = df.merge(main, on=["game_id", "player", "series"], how="left")
    df["is_main"] = (np.abs(df["line"] - df["main_line"]).fillna(99) <= 0.01).astype(int)
    yes["market"] = [market_from_series(sp, se) for sp, se in zip(yes["sport"], yes["series"])]
    df["market"] = [market_from_series(sp, se) for sp, se in zip(df["sport"], df["series"])]
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "quote_time_log_ingame_rows": n_pregame_ingame,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(df)), "all_sides_dates": int(df["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "by_series_yes": {str(k): int(v) for k, v in yes["series"].value_counts().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
        "ingame_windows_available": bool(n_pregame_ingame > 0),
    }
    log(f"F3 valid sides={len(df):,} YES legs={len(yes):,} dates={yes['date'].nunique()} gate={cov['coverage_gate_23k'] if False else cov['coverage_gate_15dates_23klegs']}")
    return yes.reset_index(drop=True), df.reset_index(drop=True), cov


def gamekey_home_away(game_key):
    try:
        s = str(game_key).split("|")[1]
        teams = s[7:]
        if len(teams) >= 6:
            away = norm_team(teams[:3])
            home = norm_team(teams[-3:])
            return away, home
    except Exception:
        pass
    return None, None


def attach_f3_env(f3_yes, hist):
    log("attaching F3 micro-env + market-anchored controls")
    df = init_env_cols(f3_yes.copy())
    df["team_n"] = df["team"].map(norm_team)
    df["nk"] = df["player"].map(norm_name)
    audits = {}
    # NBA
    m = df["sport"] == "NBA"
    if m.any():
        a = df[m].copy()
        nba_hist = hist[(hist["sport"] == "NBA") & hist["market"].isin(NBA_MKTS)].copy()
        pstats = (nba_hist.groupby(["nk", "market"], as_index=False)
                  .agg(f_mean_ref=("f_mean", "mean"), f_sd_ref=("f_sd", "mean")))
        pace = (nba_hist.dropna(subset=["team_n"]).groupby("team_n", as_index=False)
                .agg(team_pace=("f_pace", "mean")))
        a = a.merge(pstats, on=["nk", "market"], how="left")
        a = a.merge(pace, on="team_n", how="left")
        a["f_mean"] = a["f_mean_ref"]
        a["f_sd"] = a["f_sd_ref"]
        a["f_z"] = (a["line"] - a["f_mean"]) / a["f_sd"].replace(0, np.nan)
        a["f_pace"] = a["team_pace"]
        sched = parse_raw_nba_2026_teams()
        if len(sched):
            sched = sched.rename(columns={"gid": "game_id", "team": "team_s", "env_rest": "sched_rest",
                                          "env_b2b": "sched_b2b"}).drop_duplicates(["game_id", "team_s", "date"])
            a = a.merge(sched[["game_id", "team_s", "date", "sched_rest", "sched_b2b"]],
                        left_on=["game_id", "team_n", "date"],
                        right_on=["game_id", "team_s", "date"], how="left")
            a["env_rest"] = a["sched_rest"]
            a["env_b2b"] = a["sched_b2b"]
            a = a.drop(columns=["team_s", "sched_rest", "sched_b2b"])
        ha = a["game_key"].map(lambda s: gamekey_home_away(s)[1])
        aa = a["game_key"].map(lambda s: gamekey_home_away(s)[0])
        a["home_team"] = ha
        a["away_team"] = aa
        a["env_home"] = (a["team_n"] == a["home_team"]).astype(float)
        a["env_altitude_visitor"] = ((a["team_n"] != a["home_team"])
                                      & a["home_team"].isin(["DEN", "UTA"])).astype(float)
        a["f_rest_days"] = a["env_rest"]
        a["f_b2b"] = a["env_b2b"]
        audits["NBA"] = {"rows": int(len(a)), "dates": int(a["date"].nunique()),
                         "team_pace_match": float(a["f_pace"].notna().mean()),
                         "prior_stats_match": float(a["f_mean"].notna().mean()),
                         "schedule_match": float(a["env_b2b"].notna().mean()),
                         "altitude_visitor_rows": int(a["env_altitude_visitor"].fillna(0).sum())}
        df = pd.concat([a[df.columns.tolist() + [c for c in a.columns if c not in df.columns]],
                        df[~m]], ignore_index=True)
    # NHL
    m = df["sport"] == "NHL"
    if m.any():
        a = df[m].copy()
        cf = pd.read_parquet(NHL_CF, columns=["player", "pid"])
        cf["nk"] = cf["player"].map(norm_name)
        name2pid = cf.drop_duplicates("nk").set_index("nk")["pid"].astype(str).to_dict()
        a["pid"] = a["nk"].map(name2pid)
        nh = pd.read_parquet(NHL_DS, columns=["gid", "pid", "team", "date", "season",
                                             "y_points", "y_sog", "cur_toi", "cur_pp_toi",
                                             "pp_share", "rink_sog", "home"])
        nh["pid"] = nh["pid"].astype(str)
        nh["date"] = nh["date"].astype(str).str[:10]
        hist_nh = nh[nh["season"].isin(["2023-24", "2024-25", "2025-26"])]
        prior = (hist_nh.groupby("pid", as_index=False)
                 .agg(pt_mean=("y_points", "mean"), pt_sd=("y_points", "std"),
                      sog_mean=("y_sog", "mean"), sog_sd=("y_sog", "std"),
                      toi_mean=("cur_toi", "mean"), ppto_mean=("cur_pp_toi", "mean"),
                      pps_mean=("pp_share", "mean")))
        arena_rink = (hist_nh[hist_nh["home"] == 1]
                      .assign(team_n=lambda x: x["team"].map(norm_team))
                      .groupby("team_n", as_index=False).agg(arena_rink=("rink_sog", "mean")))
        a = a.merge(prior, on="pid", how="left")
        is_pts = a["market"] == "player_points"
        a["f_mean"] = np.where(is_pts, a["pt_mean"], a["sog_mean"])
        a["f_sd"] = np.where(is_pts, a["pt_sd"], a["sog_sd"])
        a["f_z"] = (a["line"] - a["f_mean"]) / a["f_sd"].replace(0, np.nan)
        a["f_toi"] = a["toi_mean"]
        a["f_pp_toi"] = a["ppto_mean"]
        a["f_pp_share"] = a["pps_mean"]
        sched = parse_raw_nhl_2026_teams()
        if len(sched):
            sch = sched[["date", "team", "opp", "home", "env_rest", "env_b2b"]].copy()
            sch = sch.rename(columns={"team": "team_s", "opp": "opp_s", "home": "home_s",
                                      "env_rest": "sched_rest", "env_b2b": "sched_b2b"})
            sch = sch.drop_duplicates(["date", "team_s"])
            a = a.merge(sch, left_on=["date", "team_n"], right_on=["date", "team_s"], how="left")
            a["env_rest"] = a["sched_rest"]
            a["env_b2b"] = a["sched_b2b"]
            a["opp_n"] = a["opp_s"].map(norm_team)
            a["home_team_n"] = np.where(a["home_s"] == 1, a["team_n"], a["opp_n"])
            a = a.merge(arena_rink.rename(columns={"team_n": "home_team_n"}),
                        on="home_team_n", how="left")
        else:
            a["opp_s"] = np.nan; a["home_s"] = np.nan; a["env_b2b"] = np.nan
            a["env_rest"] = np.nan; a["arena_rink"] = np.nan
        a["env_home"] = a["home_s"]
        a["env_rink_sog"] = a["arena_rink"]
        a["env_altitude_visitor"] = ((a["env_home"] == 0)
                                      & (a["opp_s"].map(norm_team).isin(["COL", "UTA"]))).astype(float)
        a["f_b2b"] = a["env_b2b"]
        a["f_rest"] = a["env_rest"]
        a = a.drop(columns=[c for c in ["team_s", "sched_rest", "sched_b2b"] if c in a.columns])
        audits["NHL"] = {"rows": int(len(a)), "dates": int(a["date"].nunique()),
                         "pid_match": float(a["pid"].notna().mean()),
                         "feature_match": float(a["env_b2b"].notna().mean()),
                         "dates_featured": int(a.loc[a["env_b2b"].notna(), "date"].nunique()),
                         "prior_stats_match": float(a["f_mean"].notna().mean())}
        df = pd.concat([a[df.columns.tolist() + [c for c in a.columns if c not in df.columns]],
                        df[~m]], ignore_index=True)
    # NFL (if any settled)
    m = df["sport"] == "NFL"
    if m.any():
        a = df[m].copy()
        audits["NFL"] = {"rows": int(len(a)), "dates": int(a["date"].nunique()),
                         "note": "no settled F3 NFL Kalshi results available"}
        df = pd.concat([a, df[~m]], ignore_index=True)
    df = init_env_cols(df)
    for c in ["env_wind", "env_wind_ge15", "env_cold_le32", "env_outdoor", "env_bad_weather",
              "env_pass_rate", "env_temp", "env_altitude_visitor", "env_b2b", "env_rest",
              "env_travel_k", "env_tz", "env_rink_sog", "env_home", "env_opp_rink_sog",
              "env_alt_second_night", "f_mean", "f_sd", "f_z", "f_rest_days", "f_b2b",
              "f_pace", "f_dvp", "f_travel", "f_tz", "f_n_prior", "f_toi", "f_pp_toi",
              "f_pp_share", "f_rest"]:
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    df["c_alt_b2b"] = df["env_altitude_visitor"].fillna(0) * df["env_b2b"].fillna(0)
    df["c_wind_pass_stack"] = (df["env_outdoor"].fillna(0) * df["env_wind_ge15"].fillna(0)
                                * df["env_pass_rate"].fillna(0))
    df["c_rink_home"] = df["env_rink_sog"].fillna(0) * df["env_home"].fillna(0)
    log(f"F3 env audits: {audits}")
    return df.reset_index(drop=True), audits


def build_nba_name_pid_map():
    m = {}
    for p in sorted(glob.glob(str(ROOT / "data/nba_factors/athletes/*.json"))):
        try:
            d = json.load(open(p))
            nm = d.get("displayName")
            pid = d.get("id")
            if nm and pid is not None:
                m[norm_name(nm)] = str(pid)
        except Exception:
            continue
    nb = pd.read_parquet(NBA_BASE, columns=["pid", "player"]).drop_duplicates()
    for pid, player in zip(nb["pid"], nb["player"]):
        if isinstance(player, str) and pid is not None:
            m.setdefault(norm_name(player), str(pid))
    return m


def load_nba_pf():
    pf = pd.read_pickle(NBA_PF)[["gid", "pid", "team", "date", "season", "min",
                                     "pts", "reb", "ast", "tpm"]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team_n"] = pf["team"].map(norm_team)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season_s"] = pd.to_numeric(pf["season"], errors="coerce").map(smap)
    pf = pf[pf["season_s"].notna()].copy()
    for st in ["min", "pts", "reb", "ast", "tpm"]:
        pf[st] = pd.to_numeric(pf[st], errors="coerce").fillna(0.0)
    return pf


def build_season_pair_table(pf, season_key, q_need, date_lt=None):
    sub = pf[pf["season_s"] == season_key].copy()
    if date_lt is not None:
        sub = sub[sub["date"] < date_lt].copy()
    rows = []
    if len(sub) == 0:
        return pd.DataFrame(columns=["Q_pid", "T_pid", "stat", "mean_on", "mean_off",
                                     "n_on", "n_off", "share_play"])
    for (season, team), g in sub.groupby(["season_s", "team_n"]):
        games = g[["gid", "date"]].drop_duplicates().sort_values(["date", "gid"])
        gids = games["gid"].tolist()
        if len(gids) < 6:
            continue
        piv = {}
        for st in ["min", "pts", "reb", "ast", "tpm"]:
            piv[st] = (g.pivot_table(index="gid", columns="pid", values=st, aggfunc="sum")
                       .reindex(gids))
        if "min" not in piv or piv["min"].empty:
            continue
        minm = piv["min"]
        pids = list(minm.columns)
        qs = [q for q in pids if q in q_need]
        if not qs:
            continue
        for Q in qs:
            on = minm[Q].fillna(0.0).to_numpy(float) > 0
            n_on_total = int(on.sum())
            n_off_total = int((~on).sum())
            if n_on_total < 3 or n_off_total < 2:
                continue
            share = float(on.mean())
            for st in ["pts", "reb", "ast", "tpm"]:
                mat = piv[st].to_numpy(float)
                for j, T in enumerate(pids):
                    if T == Q:
                        continue
                    tv = mat[:, j]
                    present = np.isfinite(tv)
                    onm = on & present
                    offm = (~on) & present
                    n_on = int(onm.sum())
                    n_off = int(offm.sum())
                    if n_on < 3 or n_off < 2:
                        continue
                    rows.append((Q, T, st, float(tv[onm].mean()), float(tv[offm].mean()),
                                 n_on, n_off, share))
    return pd.DataFrame(rows, columns=["Q_pid", "T_pid", "stat", "mean_on", "mean_off",
                                        "n_on", "n_off", "share_play"])


def combine_pair_tables(tables):
    tabs = [t for t in tables if t is not None and len(t)]
    if not tabs:
        return pd.DataFrame(columns=["Q_pid", "T_pid", "stat", "mean_on", "mean_off",
                                     "n_on", "n_off", "share_play"])
    x = pd.concat(tabs, ignore_index=True)
    x["w_on"] = x["mean_on"] * x["n_on"]
    x["w_off"] = x["mean_off"] * x["n_off"]
    g = x.groupby(["Q_pid", "T_pid", "stat"], as_index=False).agg(
        n_on=("n_on", "sum"), n_off=("n_off", "sum"), w_on=("w_on", "sum"),
        w_off=("w_off", "sum"), share_play=("share_play", "mean"))
    g["mean_on"] = g["w_on"] / np.maximum(g["n_on"], 1)
    g["mean_off"] = g["w_off"] / np.maximum(g["n_off"], 1)
    return g[["Q_pid", "T_pid", "stat", "mean_on", "mean_off", "n_on", "n_off", "share_play"]]


def load_injury_uncertain(name2pid, pf):
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=1")
    inj = con.execute("""WITH x AS (
        SELECT game_date, matchup, team, player, status,
               row_number() OVER (PARTITION BY game_date, matchup, team, player
                                  ORDER BY report_utc DESC) rn
        FROM read_parquet(?) WHERE epoch(report_utc::TIMESTAMPTZ) <= epoch(tip_utc::TIMESTAMPTZ) - 3600
          AND status IN ('Questionable','Doubtful','Probable'))
        SELECT game_date, matchup, team, player, status FROM x WHERE rn=1""", [str(INJ_SNAP)]).fetchdf()
    con.close()
    inj["team_abbr"] = inj["team"].map(lambda s: TEAM_FULL.get(str(s), ""))
    miss = inj["team_abbr"].eq("")
    if miss.any():
        inj.loc[miss, "team_abbr"] = [str(m).split("@")[0] if str(t) == str(m).split("@")[0] else str(m).split("@")[-1]
                                      for t, m in zip(inj.loc[miss, "team"], inj.loc[miss, "matchup"])]
    inj["team_n"] = inj["team_abbr"].map(norm_team)
    inj["nk"] = inj["player"].map(norm_injury_name)
    inj["Q_pid"] = inj["nk"].map(name2pid)
    tg = pf[["gid", "date", "team_n", "season_s"]].drop_duplicates(["date", "team_n"])
    played = set(zip(pf["gid"], pf["team_n"], pf["pid"]))
    tg2 = tg.rename(columns={"gid": "game_gid"})
    inj = inj.merge(tg2, left_on=["game_date", "team_n"], right_on=["date", "team_n"], how="left")
    inj["played"] = [1.0 if (g, t, q) in played else 0.0
                     for g, t, q in zip(inj["game_gid"].astype(str), inj["team_n"], inj["Q_pid"].astype(str))]
    inj["played"] = np.where(inj["game_gid"].notna() & inj["Q_pid"].notna(), inj["played"], np.nan)
    inj = inj[inj["Q_pid"].notna()].copy()
    return inj


def rates_for_seasons(inj, seasons):
    sub = inj[inj["season_s"].isin(seasons) & inj["played"].notna()]
    if len(sub) == 0:
        return {"Questionable": 0.5, "Doubtful": 0.2, "Probable": 0.9}
    r = sub.groupby("status")["played"].mean().to_dict()
    out = {"Questionable": float(r.get("Questionable", 0.5)),
           "Doubtful": float(r.get("Doubtful", 0.2)),
           "Probable": float(r.get("Probable", 0.9))}
    return out


def compute_dw_features(panel, pair, qdf, key1, key2, rates, stat_map):
    p = panel.copy().reset_index(drop=True)
    for c in ["dw_delta_z", "dw_has_q", "dw_n_q"]:
        if c in p.columns:
            p = p.drop(columns=[c])
    p["_leg_idx"] = np.arange(len(p))
    p["_stat"] = p["market"].map(stat_map)
    p["T_pid"] = p["T_pid"].astype(str)
    p["f_sd_safe"] = pd.to_numeric(p.get("f_sd"), errors="coerce").abs()
    p["f_sd_safe"] = p["f_sd_safe"].where(p["f_sd_safe"] > 1e-6, 1.0)
    if len(qdf) == 0 or len(pair) == 0:
        p["dw_delta_z"] = 0.0
        p["dw_has_q"] = 0.0
        p["dw_n_q"] = 0.0
        return p.drop(columns=["_leg_idx", "_stat", "f_sd_safe"])
    q = qdf.copy()
    q["p_plays"] = q["status"].map(
        lambda s: rates.get("Questionable", 0.5) if s == "Day-To-Day" else rates.get(s, 0.5))
    q = q[[key1, key2, "Q_pid", "p_plays"]].dropna(subset=["Q_pid"]).drop_duplicates([key1, key2, "Q_pid"])
    q["key1"] = q[key1].astype(str); q["key2"] = q[key2].astype(str)
    left = p[["_leg_idx", key1, key2, "T_pid", "_stat", "f_sd_safe"]].copy()
    left["key1"] = left[key1].astype(str); left["key2"] = left[key2].astype(str)
    m = left.merge(q[["key1", "key2", "Q_pid", "p_plays"]], on=["key1", "key2"], how="inner")
    m = m[m["Q_pid"].astype(str) != m["T_pid"].astype(str)].copy()
    if len(m) == 0:
        p["dw_delta_z"] = 0.0; p["dw_has_q"] = 0.0; p["dw_n_q"] = 0.0
        return p.drop(columns=["_leg_idx", "_stat", "f_sd_safe"])
    m["Q_pid"] = m["Q_pid"].astype(str); m["T_pid"] = m["T_pid"].astype(str)
    pair2 = pair.copy()
    pair2["Q_pid"] = pair2["Q_pid"].astype(str); pair2["T_pid"] = pair2["T_pid"].astype(str)
    m = m.merge(pair2, left_on=["Q_pid", "T_pid", "_stat"],
                right_on=["Q_pid", "T_pid", "stat"], how="inner")
    m = m[(m["n_on"] >= 5) & (m["n_off"] >= 3)].copy()
    if len(m):
        m["delta"] = ((m["share_play"] - m["p_plays"])
                       * (m["mean_off"] - m["mean_on"]) / m["f_sd_safe"])
        agg = m.groupby("_leg_idx", as_index=False).agg(dw_delta_z=("delta", "sum"),
                                                        dw_n_q=("Q_pid", "nunique"))
        p = p.merge(agg, on="_leg_idx", how="left")
        p["dw_has_q"] = p["dw_n_q"].notna().astype(float)
    else:
        p["dw_delta_z"] = 0.0; p["dw_has_q"] = 0.0; p["dw_n_q"] = 0.0
    p["dw_delta_z"] = pd.to_numeric(p["dw_delta_z"], errors="coerce").fillna(0.0)
    p["dw_n_q"] = pd.to_numeric(p["dw_n_q"], errors="coerce").fillna(0.0)
    p["dw_has_q"] = pd.to_numeric(p["dw_has_q"], errors="coerce").fillna(0.0)
    return p.drop(columns=["_leg_idx", "_stat", "f_sd_safe"])


def attach_dual_world(hist, f3_yes):
    log("building dual-world uncertain-teammate on/off features (causal prior seasons)")
    name2pid = build_nba_name_pid_map()
    pf = load_nba_pf()
    inj = load_injury_uncertain(name2pid, pf)
    # F3 uncertain teammates from pregame quote_time_log injury_status
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=1")
    fs = sorted(glob.glob(QUOTE_GLOB))
    q3 = con.execute(f"""WITH x AS (
        SELECT game_id, team, player, injury_status, snapshot_ts_utc,
               row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
        FROM read_parquet({pq_list(fs)}, union_by_name=true)
        WHERE sport='NBA' AND pregame AND LOWER(side)='yes' AND ask_valid
          AND player IS NOT NULL AND game_id IS NOT NULL)
        SELECT DISTINCT game_id, team, player, injury_status FROM x
        WHERE rn=1 AND injury_status IN ('Questionable','Day-To-Day')""").fetchdf()
    con.close()
    q3 = q3[q3["game_id"].notna()].copy()
    q3["team_n"] = q3["team"].map(norm_team)
    q3["Q_pid"] = q3["player"].map(lambda s: name2pid.get(norm_name(s)))
    q3 = q3[q3["Q_pid"].notna()].copy()
    q_need = set(inj["Q_pid"].astype(str)) | set(q3["Q_pid"].astype(str))
    log(f"dual-world uncertain Qs: hist={inj['Q_pid'].nunique()} F3={q3['Q_pid'].nunique()} need={len(q_need)}")
    # pair tables per season + 2023-24 H1
    seas_tabs = {}
    seasons = ["2023-24", "2024-25", "2025-26"]
    for sk in seasons:
        seas_tabs[sk] = build_season_pair_table(pf, sk, q_need)
    cutoff_2324 = "2024-02-01"
    tab_h1 = build_season_pair_table(pf, "2023-24", q_need, date_lt=cutoff_2324)
    pair_2324 = combine_pair_tables([seas_tabs["2023-24"]])
    pair_2324_2425 = combine_pair_tables([seas_tabs["2023-24"], seas_tabs["2024-25"]])
    pair_all = combine_pair_tables([seas_tabs["2023-24"], seas_tabs["2024-25"], seas_tabs["2025-26"]])
    rates_2324 = rates_for_seasons(inj, ["2023-24"])
    rates_2324_2425 = rates_for_seasons(inj, ["2023-24", "2024-25"])
    rates_all = rates_for_seasons(inj, seasons)
    stat_map = {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"}
    hist = init_env_cols(hist.copy())
    hist["dw_delta_z"] = 0.0; hist["dw_has_q"] = 0.0; hist["dw_n_q"] = 0.0
    # Hist NBA rows by season
    nba_mask = hist["sport"] == "NBA"
    if nba_mask.any():
        # map pid/team_n already from fs_nba_base; ensure exist
        h_nba = hist[nba_mask].copy()
        h_nba["T_pid"] = h_nba.get("pid", pd.Series(index=h_nba.index, dtype=object)).astype(str)
        if "team_n" not in h_nba.columns:
            h_nba["team_n"] = np.nan
        qdf_hist = inj[inj["season_s"].isin(seasons)][["game_date", "team_n", "Q_pid", "status", "season_s"]].copy()
        qdf_hist = qdf_hist.rename(columns={"game_date": "date"})
        out_parts = []
        for sk, pair in [("2023-24", tab_h1), ("2024-25", pair_2324), ("2025-26", pair_2324_2425)]:
            sub = h_nba[h_nba["season"] == sk].copy()
            if len(sub) == 0:
                continue
            qdf_s = qdf_hist[qdf_hist["season_s"] == sk]
            rates_s = rates_2324 if sk == "2023-24" else (rates_2324 if sk == "2024-25" else rates_2324_2425)
            if sk == "2023-24":
                out_parts.append(sub.assign(dw_delta_z=0.0, dw_has_q=0.0, dw_n_q=0.0))
                late = sub[sub["date"] > cutoff_2324].copy()
                if len(late):
                    late = compute_dw_features(late, pair, qdf_s, "date", "team_n", rates_s, stat_map)
                    early = sub[sub["date"] <= cutoff_2324].assign(dw_delta_z=0.0, dw_has_q=0.0, dw_n_q=0.0)
                    out_parts[-1] = pd.concat([early, late], ignore_index=True)
            else:
                out_parts.append(compute_dw_features(sub, pair, qdf_s, "date", "team_n", rates_s, stat_map))
        h_nba2 = pd.concat(out_parts, ignore_index=True) if out_parts else h_nba
        hist = pd.concat([h_nba2[hist.columns.tolist() + [c for c in h_nba2.columns if c not in hist.columns]],
                          hist[~nba_mask]], ignore_index=True)
    # F3 NBA rows
    f3 = init_env_cols(f3_yes.copy())
    f3["dw_delta_z"] = 0.0; f3["dw_has_q"] = 0.0; f3["dw_n_q"] = 0.0
    m3 = f3["sport"] == "NBA"
    if m3.any():
        a = f3[m3].copy()
        if "team_n" not in a.columns:
            a["team_n"] = a["team"].map(norm_team)
        a["T_pid"] = a["player"].map(lambda s: name2pid.get(norm_name(s)))
        qdf3 = q3[["game_id", "team_n", "Q_pid", "injury_status"]].copy()
        qdf3 = qdf3.rename(columns={"injury_status": "status"})
        a = compute_dw_features(a, pair_all, qdf3, "game_id", "team_n", rates_all, stat_map)
        f3 = pd.concat([a[f3.columns.tolist() + [c for c in a.columns if c not in f3.columns]],
                        f3[~m3]], ignore_index=True)
    audit = {
        "p_plays_by_status": {
            "all_3seasons": rates_all,
            "2023-24": rates_2324,
            "2023-24..2024-25": rates_2324_2425,
        },
        "injury_uncertain_rows_hist": int(len(inj)),
        "injury_uncertain_players": int(inj["Q_pid"].nunique()),
        "pair_table_rows_all": int(len(pair_all)),
        "pair_table_rows_2324": int(len(pair_2324)),
        "pair_table_rows_h1": int(len(tab_h1)),
        "pair_table_rows_2324_2425": int(len(pair_2324_2425)),
        "hist_nba_rows": int((hist["sport"] == "NBA").sum()),
        "hist_nba_dw_active_rows": int(((hist["sport"] == "NBA") & (hist["dw_has_q"] > 0)).sum()),
        "hist_nba_dw_active_dates": int(hist[(hist["sport"] == "NBA") & (hist["dw_has_q"] > 0)]["date"].nunique()),
        "f3_uncertain_q_rows": int(len(q3)),
        "f3_uncertain_q_players": int(q3["Q_pid"].nunique()),
        "f3_nba_rows": int((f3["sport"] == "NBA").sum()),
        "f3_nba_dw_active_rows": int(((f3["sport"] == "NBA") & (f3["dw_has_q"] > 0)).sum()),
        "f3_nba_dw_active_dates": int(f3[(f3["sport"] == "NBA") & (f3["dw_has_q"] > 0)]["date"].nunique()),
    }
    log(f"dual-world audit: hist_active={audit['hist_nba_dw_active_rows']:,} "
        f"F3_active={audit['f3_nba_dw_active_rows']:,} F3_dates={audit['f3_nba_dw_active_dates']} "
        f"p_plays={rates_all}")
    return hist.reset_index(drop=True), f3.reset_index(drop=True), audit


def boot_mean_ci(x, B=B_BOOT, seed=0, label="m"):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 3:
        return [None, None], None
    rng = np.random.default_rng(seed + int.from_bytes(hashlib.md5(label.encode()).digest()[:4], "little"))
    idx = rng.integers(0, len(x), size=(B, len(x)))
    bs = x[idx].mean(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = min(1.0, 2.0 * min(float(np.mean(bs <= 0)), float(np.mean(bs >= 0))))
    return [float(lo), float(hi)], float(p)


def boot_mean_pos_ci(x, B=B_BOOT, seed=0, label="mp"):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) < 3:
        return [None, None], None
    rng = np.random.default_rng(seed + int.from_bytes(hashlib.md5(label.encode()).digest()[:4], "little"))
    idx = rng.integers(0, len(x), size=(B, len(x)))
    bs = x[idx].mean(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = float((np.sum(bs <= 0) + 1) / (B + 1))
    return [float(lo), float(hi)], float(p)


def module1_rfq_timing():
    log("Module 1: RFQ timing / liquidity windows + taker execution timing + maker diagnostic")
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=1")
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH base AS (
      SELECT sport, series, ticker, CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_ask_size AS DOUBLE) size, CAST(volume AS DOUBLE) vol,
             CAST(open_interest AS DOUBLE) oi, CAST(minutes_to_tip AS DOUBLE) mtt,
             snapshot_ts_utc, game_start_utc
      FROM read_parquet({pq_list(fs)}, union_by_name=true)
      WHERE pregame AND ask_valid AND LOWER(side)='yes' AND ask>0 AND ask<1 AND bid>0
        AND minutes_to_tip>0 AND game_start_utc IS NOT NULL
    ), ranked AS (
      SELECT *, CASE WHEN mtt>150 THEN 'OPEN' WHEN mtt>90 THEN 'T120'
                     WHEN mtt>45 THEN 'T60' WHEN mtt>15 THEN 'T30' ELSE 'T15' END win
      FROM base
    ), w AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, win
        ORDER BY CASE WHEN win='OPEN' THEN 0 ELSE abs(mtt - CASE win
          WHEN 'T120' THEN 120 WHEN 'T60' THEN 60 WHEN 'T30' THEN 30 ELSE 15 END) END ASC,
          snapshot_ts_utc ASC) rn
      FROM ranked
    )
    SELECT sport, win, count(*) n, median(ask-bid)*100 spread_c,
           avg(ask-bid)*100 mean_spread,
           avg(CASE WHEN ask-bid<=0.011 THEN 1 ELSE 0 END) pct_1c,
           avg(CASE WHEN ask-bid<=0.051 THEN 1 ELSE 0 END) pct_5c,
           median(size) med_size, median(vol) med_vol, median(oi) med_oi
    FROM w WHERE rn=1 GROUP BY 1,2 ORDER BY 1,2
    """
    curve = con.execute(q).fetchdf()
    # timing panel: settled YES legs at each window
    qt = f"""
    WITH res AS (SELECT ticker, any_value(result) result FROM read_json_auto('{RESULTS_JL}')
                 WHERE result IN ('yes','no') GROUP BY ticker),
    base AS (
      SELECT t.ticker, t.sport, CAST(t.game_key AS VARCHAR) gid, CAST(t.line AS DOUBLE) line,
             CAST(t.bid AS DOUBLE) bid, CAST(t.ask AS DOUBLE) ask,
             CAST(t.minutes_to_tip AS DOUBLE) mtt, t.snapshot_ts_utc,
             strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             r.result
      FROM read_parquet({pq_list(fs)}, union_by_name=true) t JOIN res r USING(ticker)
      WHERE t.pregame AND t.ask_valid AND LOWER(t.side)='yes' AND t.ask>0 AND t.ask<1
        AND t.bid>0 AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
    ), ranked AS (
      SELECT *, CASE WHEN mtt>150 THEN 'OPEN' WHEN mtt>90 THEN 'T120'
                     WHEN mtt>45 THEN 'T60' WHEN mtt>15 THEN 'T30' ELSE 'T15' END win
      FROM base
    ), w AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, win
        ORDER BY CASE WHEN win='OPEN' THEN 0 ELSE abs(mtt - CASE win
          WHEN 'T120' THEN 120 WHEN 'T60' THEN 60 WHEN 'T30' THEN 30 ELSE 15 END) END ASC,
          snapshot_ts_utc ASC) rn
      FROM ranked
    )
    SELECT ticker, sport, gid, line, ask, bid, (ask-bid) spread, win, et_date,
           (result='yes')::INTEGER hit
    FROM w WHERE rn=1
    """
    tim = con.execute(qt).fetchdf()
    con.close()
    tim = tim[~tim["et_date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    tim = tim[tim["spread"].between(0, SPREAD_MAX) & tim["ask"].between(1e-4, 1 - 1e-4)].copy()
    tim["cost"] = tim["ask"] + taker_fee_ceil_vec(tim["ask"].to_numpy(float))
    tim["profit"] = tim["hit"] - tim["cost"]
    roi_cells, tests = [], []
    for w in ["OPEN", "T120", "T60", "T30", "T15"]:
        sub = tim[tim["win"] == w]
        if len(sub) < MIN_CELL_N:
            continue
        ro = cluster_boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                              sub["gid"].astype(str).to_numpy(), sub["et_date"].astype(str).to_numpy(),
                              label=f"m1_{w}")
        ro.update({"cell": f"M1_TIMING_{w}_ROI", "family": "m1_exec_timing", "fold": "F3",
                   "sport": "ALL", "variant": "TIMING", "arm": w,
                   "mean_ask": float(sub["ask"].mean()), "mean_hit": float(sub["hit"].mean()),
                   "mean_spread_c": float(sub["spread"].mean() * 100),
                   "price_source": "real Kalshi ask + exact ceil taker fee"})
        roi_cells.append(ro)
        if ro.get("p_cons") is not None:
            tests.append({"test": f"M1_TIMING_{w}_ROI|roi", "p": ro["p_cons"], "ref": ro})
    # paired execution-window ROI differences vs OPEN
    diffs = []
    piv_s = tim.pivot_table(index="ticker", columns="win", values="spread", aggfunc="first")
    if "OPEN" in piv_s.columns and "T30" in piv_s.columns:
        md = piv_s.dropna(subset=["OPEN", "T30"])
        d_spread = (md["OPEN"] - md["T30"]).to_numpy(float) * 100.0
        d_dates = tim.drop_duplicates("ticker").set_index("ticker").loc[md.index, "et_date"].astype(str).to_numpy()
        codes, C = _codes(d_dates)
        sums = np.bincount(codes, weights=d_spread, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(SEED + 7381)
        idx = rng.integers(0, C, size=(B_BOOT, C))
        bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
        ci = _ci95(bs)
        p = float((np.sum(bs <= 0) + 1) / (B_BOOT + 1))
        entry = {"cell": "M1_SPREAD_TIGHTEN_T30_vs_OPEN", "family": "m1_exec_timing",
                 "fold": "F3", "sport": "ALL", "variant": "TIMING", "arm": "T30_OPEN_SPREAD",
                 "n": int(len(d_spread)), "n_dates": int(C),
                 "spread_tighten_c": float(d_spread.mean()), "ci_date": ci, "p_date": p,
                 "p_cons": p, "ci_pos": bool(ci[0] is not None and ci[0] > 0)}
        diffs.append(entry)
        tests.append({"test": entry["cell"], "p": p, "ref": entry})
    paired_roi = []
    for w in ["T120", "T60", "T30", "T15"]:
        a = tim[tim["win"] == "OPEN"].set_index("ticker")
        b = tim[tim["win"] == w].set_index("ticker")
        common = a.index.intersection(b.index)
        if len(common) < MIN_CELL_N:
            continue
        aa, bb = a.loc[common], b.loc[common]
        rd = cluster_boot_roi_diff(aa["profit"].to_numpy(float), aa["cost"].to_numpy(float),
                                   bb["profit"].to_numpy(float), bb["cost"].to_numpy(float),
                                   aa["gid"].astype(str).to_numpy(), bb["et_date"].astype(str).to_numpy(),
                                   label=f"m1_pair_{w}")
        rd.update({"cell": f"M1_TIMING_DIFF_{w}_vs_OPEN", "family": "m1_exec_timing",
                   "fold": "F3", "sport": "ALL", "variant": "TIMING", "arm": f"{w}_vs_OPEN",
                   "price_source": "real Kalshi ask + exact ceil taker fee (paired tickers)"})
        paired_roi.append(rd)
        if rd.get("p_cons") is not None:
            tests.append({"test": rd["cell"] + "|roi_diff", "p": rd["p_cons"], "ref": rd})
    # maker diagnostic via FBQ-400 simulator on shadow_sim (10 ET dates < 15 -> no maker claim)
    maker = {"ran": False}
    try:
        sys.path.insert(0, str(HERE))
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        dates_sh = int(sh["slate_date"].nunique())
        cell = mfs.cell_stats(sh, "L_bid", "fill_bid", B=B_BOOT, seed=SEED)
        ac = sh[sh["ask_crosses_bid_pretip"] == 1]
        cell1 = mfs.cell_stats(sh, "L_1c", "fill_1c", B=B_BOOT, seed=SEED + 7)
        maker = {
            "ran": True, "simulator": "maker_fill_simulator.py", "source": "fbq404_work/shadow_sim.parquet",
            "et_dates": dates_sh, "rows": int(len(sh)),
            "maker_claim_allowed": bool(dates_sh >= MIN_F3_DATES),
            "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
            "E_y_all": float(sh["hit"].mean()),
            "n_ask_crosses_bid": int(len(ac)),
            "fill_rate_at_L": float(sh["fill_bid"].mean()),
            "cell_L_bid": cell, "cell_L_1c": cell1,
            "spread_by_bucket": {k: {"n": int(len(g)), "mean_spread_c": float(g["spread"].mean() * 100),
                                     "fill_rate": float(g["fill_bid"].mean()),
                                     "E_y_fill": float(g.loc[g["fill_bid"] == 1, "hit"].mean()) if g["fill_bid"].any() else None}
                                for k, g in sh.groupby(pd.cut(sh["spread"], [-0.001, 0.011, 0.021, 0.0501],
                                                             labels=["1c", "2c", "3-5c"]))},
            "note": f"shadow_sim covers {dates_sh} ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim",
        }
    except Exception as exc:
        maker["error"] = str(exc)[:300]
    log(f"Module 1 done: timing windows={len(roi_cells)} maker_dates={maker.get('et_dates')} "
        f"E[y|ask_crosses_bid]={maker.get('E_y_given_ask_crosses_bid_pretip')}")
    return {"liquidity_curve": curve.to_dict(orient="records"),
            "timing_roi": roi_cells, "spread_tighten": diffs, "paired_roi_diff": paired_roi,
            "maker": maker, "tests": tests,
            "ingame_note": "quote_time_log contains 0 in-game rows (pregame filter); halftime/TV-timeout windows unavailable -> fail-closed for in-game claims"}


def simulate_anti_overlap_panel(df, panel, Ns=(10, 15, 20, 25), R=MC_R, seed=SEED):
    log(f"Module 2: anti-overlap simulation {panel} rows={len(df):,} R={R}")
    d = df.copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d = d[d["ask"].between(0.10, 0.90) & d["hit"].isin([0, 1]) & d["date"].notna()].copy()
    d["cost"] = d["ask"] + taker_fee_ceil_vec(d["ask"].to_numpy(float))
    d["profit"] = d["hit"] - d["cost"]
    if "pkey" not in d.columns:
        d["pkey"] = d.get("player", pd.Series(index=d.index, dtype=object)).fillna(d.get("ticker", d.get("entity", d["gid"])))
    d["pkey"] = d["pkey"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)

    def _shared_player(sel_list, pkeys):
        if not sel_list or any(len(s) == 0 for s in sel_list):
            return 0.0
        sets = [set(pkeys[np.asarray(s, dtype=int)].tolist()) for s in sel_list]
        vals = []
        for a in range(len(sel_list)):
            arr = pkeys[np.asarray(sel_list[a], dtype=int)]
            for b in range(a + 1, len(sets)):
                vals.append(float(sum(1 for pk in arr if pk in sets[b])) / max(len(arr), 1))
        return float(np.mean(vals)) if vals else 0.0

    groups = {dt: g for dt, g in d.groupby("date")}
    all_dates = sorted(groups.keys())
    out = []
    for N in Ns:
        valid_dates = [dt for dt in all_dates if len(groups[dt]) >= 4 * N]
        D = len(valid_dates)
        if D < 5:
            out.append({"panel": panel, "N": N, "n_dates": D, "insufficient": True})
            continue
        arrays = {}
        for dt in valid_dates:
            g = groups[dt]
            arrays[dt] = (g["profit"].to_numpy(float), g["hit"].to_numpy(float),
                          g["gid"].to_numpy(), g["pkey"].to_numpy(),
                          g["cost"].to_numpy(float))
        daily_n = np.zeros((R, D)); daily_a = np.zeros((R, D))
        cov_n = np.zeros((R, D)); cov_a = np.zeros((R, D))
        maxg_n = np.zeros((R, D)); maxg_a = np.zeros((R, D))
        for r in range(R):
            rng = np.random.default_rng(seed + 100000 * N + r * 97)
            for di, dt in enumerate(valid_dates):
                profit, hit, gids, pkeys, costs = arrays[dt]
                n = len(profit)
                slip_n = []
                maxg = 0
                for t in range(4):
                    sel = rng.choice(n, size=N, replace=False)
                    slip_n.append(profit[sel].sum() / N)
                    daily_n[r, di] += profit[sel].sum()
                    c = Counter(gids[sel].tolist())
                    maxg = max(maxg, max(c.values()))
                maxg_n[r, di] = maxg
                sn = np.array(slip_n)
                diff = sn[:, None] - sn[None, :]
                cov_n[r, di] = np.mean(diff[np.triu_indices(4, 1)] ** 2) if False else float(np.cov(sn)[np.triu_indices(4, 1)].mean()) if np.std(sn) > 0 else 0.0
                order = rng.permutation(n)
                used_p = set(); game_count = {}
                slip_a = []
                maxga = 0; gcount = Counter()
                for t in range(4):
                    chosen = []; games_t = set(); cset = set()
                    for i in order:
                        if len(chosen) == N:
                            break
                        gi = gids[i]; pk = pkeys[i]
                        if gi in games_t or pk in used_p or game_count.get(gi, 0) >= 3:
                            continue
                        chosen.append(i); cset.add(i); games_t.add(gi); game_count[gi] = game_count.get(gi, 0) + 1
                    if len(chosen) < N:
                        for i in order:
                            if len(chosen) == N:
                                break
                            if i in cset:
                                continue
                            gi = gids[i]
                            if gi in games_t or game_count.get(gi, 0) >= 3:
                                continue
                            chosen.append(i); cset.add(i); games_t.add(gi); game_count[gi] = game_count.get(gi, 0) + 1
                    if len(chosen) < N:
                        for i in order:
                            if len(chosen) == N:
                                break
                            if i in cset:
                                continue
                            chosen.append(i); cset.add(i)
                    for i in chosen:
                        used_p.add(pkeys[i]); gcount[gids[i]] += 1
                    slip_a.append(profit[chosen].sum() / N)
                    daily_a[r, di] += profit[chosen].sum()
                    maxga = max(maxga, max(Counter(gids[chosen].tolist()).values()))
                maxg_a[r, di] = maxga
                sa = np.array(slip_a)
                cov_a[r, di] = float(np.cov(sa)[np.triu_indices(4, 1)].mean()) if np.std(sa) > 0 else 0.0
        # smooth means over R for ROI/drawdown; covariance tests on per-date mean over R
        pn = daily_n.mean(0); pa = daily_a.mean(0)
        stake_day = 4.0 * N
        roi_n = float(pn.sum() / (stake_day * D))
        roi_a = float(pa.sum() / (stake_day * D))
        diff_roi_day = (pa - pn) / stake_day
        ci_roi, p_roi = boot_mean_ci(diff_roi_day, label=f"{panel}_{N}_roi")
        # drawdown on smoothed path
        def maxdd(x):
            cum = np.cumsum(x)
            peak = np.maximum.accumulate(cum)
            return float(np.max(peak - cum)) if len(cum) else 0.0
        dd_n = maxdd(pn); dd_a = maxdd(pa)
        rng = np.random.default_rng(seed + 9000 + N + (0 if panel == "F3" else 500))
        dd_draws = []
        for b in range(B_BOOT):
            idx = rng.integers(0, D, size=D)
            dd_draws.append(maxdd(pn[idx]) - maxdd(pa[idx]))
        dd_draws = np.asarray(dd_draws)
        ci_dd = _ci95(dd_draws)
        p_dd = float((np.sum(dd_draws <= 0) + 1) / (B_BOOT + 1))
        cov_diff_day = cov_n.mean(0) - cov_a.mean(0)
        ci_cov, p_cov = boot_mean_pos_ci(cov_diff_day, label=f"{panel}_{N}_cov")
        # MC per-replicate maxdd difference spread
        rep_dd = np.array([maxdd(daily_n[r]) - maxdd(daily_a[r]) for r in range(R)])
        res = {
            "panel": panel, "N": int(N), "n_dates": int(D), "n_rows_pool": int(len(d)),
            "mean_legs_per_date": float(d[d["date"].isin(valid_dates)].groupby("date").size().mean()),
            "stake_per_day": stake_day,
            "roi_naive": roi_n, "roi_anti": roi_a,
            "roi_diff_anti_minus_naive": float(roi_a - roi_n),
            "roi_diff_ci_date": ci_roi, "p_roi_diff": p_roi,
            "daily_pnl_mean_naive": float(pn.mean()), "daily_pnl_mean_anti": float(pa.mean()),
            "daily_pnl_std_naive": float(pn.std()), "daily_pnl_std_anti": float(pa.std()),
            "sharpe_naive": float(pn.mean() / max(pn.std(), 1e-12) * math.sqrt(D)),
            "sharpe_anti": float(pa.mean() / max(pa.std(), 1e-12) * math.sqrt(D)),
            "max_drawdown_naive": dd_n, "max_drawdown_anti": dd_a,
            "drawdown_improvement_naive_minus_anti": float(dd_n - dd_a),
            "drawdown_improve_ci_boot": ci_dd, "p_drawdown_improve": p_dd,
            "max_drawdown_improve_mc_rep_mean": float(rep_dd.mean()),
            "max_drawdown_improve_mc_rep_p05_p95": [float(np.percentile(rep_dd, 5)), float(np.percentile(rep_dd, 95))],
            "worst_day_naive": float(pn.min()), "worst_day_anti": float(pa.min()),
            "slip_cov_naive": float(cov_n.mean()), "slip_cov_anti": float(cov_a.mean()),
            "slip_cov_reduction": float(cov_diff_day.mean()),
            "slip_cov_reduce_ci_date": ci_cov, "p_slip_cov_reduce": p_cov,
            "max_game_legs_naive": float(maxg_n.mean()), "max_game_legs_anti": float(maxg_a.mean()),
            "B_pvalue_draws": int(B_P),
            "tests": [
                {"test": f"M2_{panel}_N{N}_drawdown_improve", "p": p_dd,
                 "ref": {"_kind": "m2", "field": "p_drawdown_improve", "q_pref": "q_dd"}},
                {"test": f"M2_{panel}_N{N}_cov_reduce", "p": p_cov,
                 "ref": {"_kind": "m2", "field": "p_slip_cov_reduce", "q_pref": "q_cov"}},
                {"test": f"M2_{panel}_N{N}_roi_diff", "p": p_roi,
                 "ref": {"_kind": "m2", "field": "p_roi_diff", "q_pref": "q_roi"}},
            ],
        }
        out.append(res)
        log(f"  {panel} N={N} dates={D} ROI n/a={roi_n:+.4f}/{roi_a:+.4f} "
            f"dd {dd_n:.2f}/{dd_a:.2f} (p={p_dd:.4f}) cov {cov_n.mean():.4f}/{cov_a.mean():.4f} (p={p_cov:.4f})")
    return out


def simulate_anti_overlap_panel(df, panel, Ns=(10, 15, 20, 25), R=MC_R, seed=SEED):
    """Fast joint anti-overlap sim: same player <=1 across 4 slips; <=2 legs/game/slip;
    <=4 legs/game across all slips; greedy balanced assignment with relaxation fallbacks."""
    log(f"Module 2: anti-overlap simulation {panel} rows={len(df):,} R={R}")
    d = df.copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d = d[d["ask"].between(0.10, 0.90) & d["hit"].isin([0, 1]) & d["date"].notna()].copy()
    d["cost"] = d["ask"] + taker_fee_ceil_vec(d["ask"].to_numpy(float))
    d["profit"] = d["hit"] - d["cost"]
    if "pkey" not in d.columns:
        d["pkey"] = d.get("player", pd.Series(index=d.index, dtype=object))
        d["pkey"] = d["pkey"].fillna(d.get("ticker", d.get("entity", d["gid"])))
    d["pkey"] = d["pkey"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)

    def _shared_player(sel_list, pkeys):
        if not sel_list or any(len(s) == 0 for s in sel_list):
            return 0.0
        sets = [set(pkeys[np.asarray(s, dtype=int)].tolist()) for s in sel_list]
        vals = []
        for a in range(len(sel_list)):
            arr = pkeys[np.asarray(sel_list[a], dtype=int)]
            for b in range(a + 1, len(sets)):
                vals.append(float(sum(1 for pk in arr if pk in sets[b])) / max(len(arr), 1))
        return float(np.mean(vals)) if vals else 0.0

    groups = {dt: g for dt, g in d.groupby("date")}
    all_dates = sorted(groups.keys())
    out = []
    for N in Ns:
        valid_dates = [dt for dt in all_dates if len(groups[dt]) >= max(4 * N, N + 10)]
        D = len(valid_dates)
        if D < 5:
            out.append({"panel": panel, "N": N, "n_dates": D, "insufficient": True})
            continue
        arrays = {}
        for dt in valid_dates:
            g = groups[dt]
            arrays[dt] = (g["profit"].to_numpy(float), g["hit"].to_numpy(float),
                          g["gid"].to_numpy(), g["pkey"].to_numpy(), g["cost"].to_numpy(float))
        daily_n = np.zeros((R, D)); daily_a = np.zeros((R, D))
        cov_n = np.zeros((R, D)); cov_a = np.zeros((R, D))
        maxg_n = np.zeros((R, D)); maxg_a = np.zeros((R, D))
        maxp_n = np.zeros((R, D)); maxp_a = np.zeros((R, D))
        fallback = 0
        cap_game_slip = 2
        cap_game_total = 4
        for r in range(R):
            rng = np.random.default_rng(seed + 100000 * N + r * 97)
            for di, dt in enumerate(valid_dates):
                profit, hit, gids, pkeys, costs = arrays[dt]
                n = len(profit)
                slip_n = np.empty(4)
                gmax_n = 0; pmax_n = 0
                sel_n_list = []
                for t in range(4):
                    sel = rng.choice(n, size=N, replace=False)
                    sel_n_list.append(sel)
                    sl = profit[sel]
                    slip_n[t] = sl.mean()
                    daily_n[r, di] += sl.sum()
                    cg = Counter(gids[sel].tolist())
                    if cg:
                        gmax_n = max(gmax_n, max(cg.values()))
                    cp = Counter(pkeys[sel].tolist())
                    if cp:
                        pmax_n = max(pmax_n, max(cp.values()))
                maxg_n[r, di] = gmax_n
                maxp_n[r, di] = pmax_n
                cov_n[r, di] = _shared_player(sel_n_list, pkeys)
                order = rng.permutation(n)
                slips = [[] for _ in range(4)]
                slen = [0, 0, 0, 0]
                slip_players = [set() for _ in range(4)]
                used_p = set()
                game_total = Counter()
                game_in_slip = [Counter() for _ in range(4)]
                used_idx = set()
                for i in order:
                    if min(slen) >= N:
                        break
                    pk = pkeys[i]; gi = gids[i]
                    if pk in used_p or game_total[gi] >= cap_game_total:
                        continue
                    best = -1; bl = N + 1
                    for t in range(4):
                        if slen[t] >= N or game_in_slip[t][gi] >= cap_game_slip:
                            continue
                        if slen[t] < bl:
                            bl = slen[t]; best = t
                    if best < 0:
                        continue
                    slips[best].append(i); slen[best] += 1
                    slip_players[best].add(pk)
                    used_p.add(pk); used_idx.add(i)
                    game_total[gi] += 1; game_in_slip[best][gi] += 1
                if min(slen) < N:
                    for i in order:
                        if min(slen) >= N:
                            break
                        if i in used_idx:
                            continue
                        pk = pkeys[i]; gi = gids[i]
                        if pk in used_p:
                            continue
                        best = -1; bl = N + 1
                        for t in range(4):
                            if slen[t] >= N or game_in_slip[t][gi] >= cap_game_slip:
                                continue
                            if slen[t] < bl:
                                bl = slen[t]; best = t
                        if best < 0:
                            continue
                        slips[best].append(i); slen[best] += 1
                        slip_players[best].add(pk); used_p.add(pk); used_idx.add(i)
                        game_total[gi] += 1; game_in_slip[best][gi] += 1
                if min(slen) < N:
                    for i in order:
                        if min(slen) >= N:
                            break
                        if i in used_idx:
                            continue
                        pk = pkeys[i]; gi = gids[i]
                        cand = [t for t in range(4) if slen[t] < N and pk not in slip_players[t]]
                        if not cand:
                            continue
                        best = min(cand, key=lambda t: (game_in_slip[t][gi], slen[t]))
                        slips[best].append(i); slen[best] += 1
                        slip_players[best].add(pk); used_idx.add(i)
                        game_total[gi] += 1; game_in_slip[best][gi] += 1
                if min(slen) < N:
                    fallback += 1
                    for t in range(4):
                        while slen[t] < N:
                            i = int(rng.integers(0, n))
                            slips[t].append(i); slen[t] += 1
                slip_a = np.empty(4)
                gmax_a = 0; pmax_a = 0
                sel_a_list = []
                for t in range(4):
                    sel = np.asarray(slips[t], dtype=int)
                    sel_a_list.append(sel)
                    sl = profit[sel]
                    slip_a[t] = sl.mean()
                    daily_a[r, di] += sl.sum()
                    cg = Counter(gids[sel].tolist())
                    if cg:
                        gmax_a = max(gmax_a, max(cg.values()))
                    cp = Counter(pkeys[sel].tolist())
                    if cp:
                        pmax_a = max(pmax_a, max(cp.values()))
                maxg_a[r, di] = gmax_a
                maxp_a[r, di] = pmax_a
                cov_a[r, di] = _shared_player(sel_a_list, pkeys)
        pn = daily_n.mean(0); pa = daily_a.mean(0)
        stake_day = 4.0 * N
        roi_n = float(pn.sum() / (stake_day * D))
        roi_a = float(pa.sum() / (stake_day * D))
        diff_roi_day = (pa - pn) / stake_day
        ci_roi, _ = boot_mean_ci(diff_roi_day, label=f"{panel}_{N}_roi")
        _, p_roi = boot_mean_ci(diff_roi_day, B=B_P, label=f"{panel}_{N}_roi_p")

        def maxdd(x):
            cum = np.cumsum(x)
            peak = np.maximum.accumulate(cum)
            return float(np.max(peak - cum)) if len(cum) else 0.0
        dd_n = maxdd(pn); dd_a = maxdd(pa)
        rng = np.random.default_rng(seed + 9000 + N + (0 if panel == "F3" else 500))
        dd_draws = np.empty(B_P)
        for b in range(B_P):
            idx = rng.integers(0, D, size=D)
            dd_draws[b] = maxdd(pn[idx]) - maxdd(pa[idx])
        ci_dd = _ci95(dd_draws[:B_BOOT])
        p_dd = float((np.sum(dd_draws <= 0) + 1) / (B_P + 1))
        cov_diff_day = cov_n.mean(0) - cov_a.mean(0)
        ci_cov, _ = boot_mean_pos_ci(cov_diff_day, label=f"{panel}_{N}_cov")
        _, p_cov = boot_mean_pos_ci(cov_diff_day, B=B_P, label=f"{panel}_{N}_cov_p")
        rep_dd = np.array([maxdd(daily_n[r]) - maxdd(daily_a[r]) for r in range(R)])
        res = {
            "panel": panel, "N": int(N), "n_dates": int(D), "n_rows_pool": int(len(d)),
            "mean_legs_per_date": float(d[d["date"].isin(valid_dates)].groupby("date").size().mean()),
            "stake_per_day": stake_day, "fallback_rate": float(fallback / max(R * D, 1)),
            "roi_naive": roi_n, "roi_anti": roi_a,
            "roi_diff_anti_minus_naive": float(roi_a - roi_n),
            "roi_diff_ci_date": ci_roi, "p_roi_diff": p_roi,
            "daily_pnl_mean_naive": float(pn.mean()), "daily_pnl_mean_anti": float(pa.mean()),
            "daily_pnl_std_naive": float(pn.std()), "daily_pnl_std_anti": float(pa.std()),
            "sharpe_naive": float(pn.mean() / max(pn.std(), 1e-12) * math.sqrt(D)),
            "sharpe_anti": float(pa.mean() / max(pa.std(), 1e-12) * math.sqrt(D)),
            "max_drawdown_naive": dd_n, "max_drawdown_anti": dd_a,
            "drawdown_improvement_naive_minus_anti": float(dd_n - dd_a),
            "drawdown_improve_ci_boot": ci_dd, "p_drawdown_improve": p_dd,
            "max_drawdown_improve_mc_rep_mean": float(rep_dd.mean()),
            "max_drawdown_improve_mc_rep_p05_p95": [float(np.percentile(rep_dd, 5)), float(np.percentile(rep_dd, 95))],
            "worst_day_naive": float(pn.min()), "worst_day_anti": float(pa.min()),
            "slip_cov_naive": float(cov_n.mean()), "slip_cov_anti": float(cov_a.mean()),
            "slip_cov_reduction": float(cov_diff_day.mean()),
            "slip_cov_reduce_ci_date": ci_cov, "p_slip_cov_reduce": p_cov,
            "max_game_legs_naive": float(maxg_n.mean()), "max_game_legs_anti": float(maxg_a.mean()),
            "max_player_legs_naive": float(maxp_n.mean()), "max_player_legs_anti": float(maxp_a.mean()),
        }
        out.append(res)
        log(f"  {panel} N={N} dates={D} ROI n/a={roi_n:+.4f}/{roi_a:+.4f} "
            f"dd {dd_n:.2f}/{dd_a:.2f} (p={p_dd:.4f}) cov {cov_n.mean():.4f}/{cov_a.mean():.4f} "
            f"(p={p_cov:.4f}) fb={res['fallback_rate']:.3f}")
    return out


def module2_anti_overlap(f3_all, hist):
    log("Module 2: running anti-overlap across F3 + historical F1/F2 test seasons")
    # F3 uses both sides real asks
    f3 = f3_all.copy()
    f3["pkey"] = f3["player"].where(f3["player"].notna() & (f3["player"].astype(str) != "None"), f3["ticker"])
    res_f3 = simulate_anti_overlap_panel(f3, "F3", Ns=(10, 15, 20, 25), R=max(60, MC_R), seed=SEED)
    # historical real-vig test seasons
    h = hist.copy()
    h["pkey"] = h["entity"].where(h["entity"].notna() & (h["entity"].astype(str) != ""), h["gid"])
    res_hist = []
    for fold in FOLDS:
        te = h[h["season"] == fold["test"]]
        res_hist.extend(simulate_anti_overlap_panel(te, fold["name"], Ns=(10, 15, 20, 25),
                                                    R=max(30, MC_R // 2), seed=SEED + 77))
    return res_f3, res_hist


# ============================== creative vars + predictive eval ==============================
def add_creative_vars(df):
    df = init_env_cols(df.copy())

    def num(c):
        return pd.to_numeric(df.get(c, pd.Series(np.nan, index=df.index)), errors="coerce")
    df["cv_wind_cold_outdoor"] = (num("env_outdoor").fillna(0) * num("env_wind_ge15").fillna(0)
                                   * num("env_cold_le32").fillna(0))
    df["cv_road_b2b_tz"] = ((num("env_home") == 0).astype(float) * num("env_b2b").fillna(0)
                             * num("env_tz").abs().fillna(0))
    df["cv_rink_home_rest"] = (num("env_rink_sog").fillna(0) * (num("env_home") == 1).astype(float)
                               * (1.0 - num("env_b2b").fillna(0)))
    df["dw_delta_z_x_nq"] = num("dw_delta_z").fillna(0) * num("dw_n_q").fillna(0)
    df["cv_cont_diff"] = num("f_home_cont").fillna(0) - num("f_away_cont").fillna(0)
    df["cv_neutral_conf"] = num("f_neutral").fillna(0) * num("f_is_conf").fillna(0)
    return df


PRIMARY_SPEC = {
    "NBA": (NBA_MKTS, ["dw_delta_z", "dw_has_q", "dw_n_q", "env_altitude_visitor", "env_b2b",
                       "c_alt_b2b", "cv_road_b2b_tz"]),
    "NHL": (NHL_MKTS, ["env_altitude_visitor", "env_b2b", "env_home", "c_rink_home",
                       "cv_road_b2b_tz", "cv_rink_home_rest"]),
}
F3_EVAL_SPORTS = {"NBA", "NHL"}
ARM_SPECS = [
    {"family": "m3_dual_world", "sport": "NBA", "markets": NBA_MKTS, "features": [
        ("dw_delta_z", "M3_DW_DELTA"), ("dw_has_q", "M3_DW_HASQ"),
        ("dw_n_q", "M3_DW_NQ"), ("dw_delta_z_x_nq", "M3_DW_DELTA_X_NQ")]},
    {"family": "m4_micro_env", "sport": "NBA", "markets": NBA_MKTS, "features": [
        ("env_altitude_visitor", "M4_NBA_ALT_VISITOR"), ("env_b2b", "M4_NBA_B2B"),
        ("c_alt_b2b", "M4_NBA_ALT_B2B"), ("cv_road_b2b_tz", "M4_CV_ROAD_B2B_TZ")]},
    {"family": "m4_micro_env", "sport": "NHL", "markets": NHL_MKTS, "features": [
        ("env_altitude_visitor", "M4_NHL_ALT_VISITOR"), ("env_b2b", "M4_NHL_B2B"),
        ("env_home", "M4_NHL_HOME"), ("c_rink_home", "M4_NHL_RINK_HOME"),
        ("cv_rink_home_rest", "M4_CV_RINK_HOME_REST"), ("cv_road_b2b_tz", "M4_CV_ROAD_B2B_TZ")]},
    {"family": "m4_micro_env", "sport": "NFL", "markets": NFL_MKTS, "features": [
        ("env_wind_ge15", "M4_NFL_WIND15"), ("env_outdoor", "M4_NFL_OUTDOOR"),
        ("env_bad_weather", "M4_NFL_BAD_WEATHER"), ("c_wind_pass_stack", "M4_NFL_WIND_PASS_STACK"),
        ("cv_wind_cold_outdoor", "M4_CV_WIND_COLD_OUTDOOR")]},
    {"family": "m4_micro_env", "sport": "NCAAB", "markets": NCAAB_MKTS, "features": [
        ("f_neutral", "M4_NCAAB_NEUTRAL"), ("f_is_conf", "M4_NCAAB_CONF"),
        ("f_early", "M4_NCAAB_EARLY"), ("cv_cont_diff", "M4_CV_CONT_DIFF"),
        ("cv_neutral_conf", "M4_CV_NEUTRAL_CONF")]},
]


def f3_sport_coverage(sport, f3, cov):
    sub = f3[f3["sport"] == sport]
    dates = int(sub["date"].nunique())
    rows = int(len(sub))
    gate = bool(cov.get("coverage_gate_15dates_23klegs", False)
                and dates >= MIN_F3_DATES and rows >= MIN_CELL_N)
    return {"sport": sport, "rows": rows, "dates": dates, "gate": gate}


def _arm_data(df, sport, markets):
    d = df[df["sport"] == sport].copy()
    if markets:
        d = d[d["market"].isin(markets)].copy()
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    return d


def eval_hist_arm(hist, fold, family, sport, markets, feature, arm_id):
    tr = _arm_data(hist[hist["season"].isin(fold["train"])], sport, markets)
    te = _arm_data(hist[hist["season"] == fold["test"]], sport, markets)
    for d in (tr, te):
        d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["feat"] = pd.to_numeric(d.get(feature), errors="coerce")
    tr = tr[np.isfinite(tr["feat"]) & np.isfinite(tr["fair"]) & tr["hit"].isin([0, 1])
            & tr["fair"].between(1e-4, 1 - 1e-4)].copy()
    te = te[np.isfinite(te["feat"]) & np.isfinite(te["fair"]) & te["hit"].isin([0, 1])
            & te["fair"].between(1e-4, 1 - 1e-4)].copy()
    if len(tr) < 200 or len(te) < MIN_CELL_N or float(tr["feat"].std()) < 1e-12:
        return None, []
    model = fit_offset_logistic(tr[["feat"]].to_numpy(float), tr["hit"].to_numpy(float),
                                logit_clip(tr["fair"]), l2=20.0)
    p_model = predict_offset_logistic(model, te[["feat"]].to_numpy(float), logit_clip(te["fair"]))
    p_mkt = np.clip(te["fair"].to_numpy(float), 1e-5, 1 - 1e-5)
    y = te["hit"].to_numpy(float)
    dbrier = (p_mkt - y) ** 2 - (p_model - y) ** 2
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    cell_id = f"{arm_id}_HIST_{fold['name']}"
    ci_g, p_g = cluster_boot(dbrier, gid, label=f"{cell_id}_db_g")
    ci_d, p_d = cluster_boot(dbrier, date, label=f"{cell_id}_db_d")
    ps = [p for p in (p_g, p_d) if p is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    ask = np.clip(te["ask"].to_numpy(float), 1e-4, 1 - 1e-4)
    cost = ask + taker_fee_ceil_vec(ask)
    profit = y - cost
    mask = p_model > cost
    roi_all = cluster_boot_roi(profit, cost, gid, date, label=f"{cell_id}_roi_all")
    roi_edge = cluster_boot_roi(profit[mask], cost[mask], gid[mask], date[mask],
                                label=f"{cell_id}_roi_edge")
    roi_sel = roi_edge if roi_edge.get("n", 0) >= 50 else roi_all
    cell = {"id": cell_id, "family": family, "module": "m3" if family == "m3_dual_world" else "m4",
            "fold": fold["name"], "sport": sport, "arm": arm_id, "feature": feature,
            "baseline": "B1_market_close", "n": int(len(te)), "n_gid": int(te["gid"].nunique()),
            "n_dates": int(te["date"].nunique()), "n_train": int(len(tr)),
            "mean_feat": float(te["feat"].mean()), "mean_ask": float(ask.mean()),
            "mean_hit": float(y.mean()), "mean_p_model": float(p_model.mean()),
            "dBrier": float(dbrier.mean()), "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p_cons": p_cons, "ci_pos": ci_pos,
            "roi_all": roi_all, "roi_edge": roi_edge,
            "roi_sel_name": "roi_edge" if roi_edge.get("n", 0) >= 50 else "roi_all"}
    tests = [
        {"test": f"{cell_id}|dBrier", "p": p_cons, "ci_pos": ci_pos, "family": family,
         "module": cell["module"], "cell_id": cell_id},
        {"test": f"{cell_id}|ROI_ask", "p": roi_sel.get("p_cons"),
         "ci_pos": bool(roi_sel.get("ci_pos", False)), "family": family,
         "module": cell["module"], "cell_id": cell_id},
    ]
    return cell, tests


def eval_f3_arm(hist, f3, cov, family, sport, markets, feature, arm_id):
    tr = _arm_data(hist, sport, markets)
    te = _arm_data(f3, sport, markets)
    for d in (tr, te):
        d["fair"] = pd.to_numeric(d.get("fair"), errors="coerce")
        d["ask"] = pd.to_numeric(d.get("ask"), errors="coerce")
        d["mid"] = pd.to_numeric(d.get("own_mid"), errors="coerce")
        d["feat"] = pd.to_numeric(d.get(feature), errors="coerce")
    tr = tr[np.isfinite(tr["feat"]) & np.isfinite(tr["fair"]) & tr["hit"].isin([0, 1])
            & tr["fair"].between(1e-4, 1 - 1e-4)].copy()
    te = te[np.isfinite(te["feat"]) & np.isfinite(te["ask"]) & np.isfinite(te["mid"])
            & te["hit"].isin([0, 1]) & te["ask"].between(1e-4, 1 - 1e-4)
            & te["mid"].between(1e-4, 1 - 1e-4)].copy()
    if len(tr) < 200 or len(te) < MIN_CELL_N or float(tr["feat"].std()) < 1e-12:
        return None, []
    model = fit_offset_logistic(tr[["feat"]].to_numpy(float), tr["hit"].to_numpy(float),
                                logit_clip(tr["fair"]), l2=20.0)
    p_model = predict_offset_logistic(model, te[["feat"]].to_numpy(float), logit_clip(te["mid"]))
    p_mid = np.clip(te["mid"].to_numpy(float), 1e-5, 1 - 1e-5)
    p_ask = np.clip(te["ask"].to_numpy(float), 1e-5, 1 - 1e-5)
    y = te["hit"].to_numpy(float)
    dmid = (p_mid - y) ** 2 - (p_model - y) ** 2
    dask = (p_ask - y) ** 2 - (p_model - y) ** 2
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    cell_id = f"{arm_id}_F3"
    ci_gm, p_gm = cluster_boot(dmid, gid, label=f"{cell_id}_dm_g")
    ci_dm, p_dm = cluster_boot(dmid, date, label=f"{cell_id}_dm_d")
    ps = [p for p in (p_gm, p_dm) if p is not None]
    p_cons_m = float(max(ps)) if ps else None
    ci_pos_m = bool(ci_gm[0] is not None and ci_gm[0] > 0 and ci_dm[0] is not None and ci_dm[0] > 0)
    ci_ga, p_ga = cluster_boot(dask, gid, label=f"{cell_id}_da_g")
    ci_da, p_da = cluster_boot(dask, date, label=f"{cell_id}_da_d")
    psa = [p for p in (p_ga, p_da) if p is not None]
    p_cons_a = float(max(psa)) if psa else None
    ci_pos_a = bool(ci_ga[0] is not None and ci_ga[0] > 0 and ci_da[0] is not None and ci_da[0] > 0)
    cost = p_ask + taker_fee_ceil_vec(p_ask)
    profit = y - cost
    mask = p_model > cost
    roi_all = cluster_boot_roi(profit, cost, gid, date, label=f"{cell_id}_roi_all")
    roi_edge = cluster_boot_roi(profit[mask], cost[mask], gid[mask], date[mask],
                                label=f"{cell_id}_roi_edge")
    roi_sel = roi_edge if roi_edge.get("n", 0) >= 50 else roi_all
    gate = f3_sport_coverage(sport, f3, cov)
    cell = {"id": cell_id, "family": family, "module": "m3" if family == "m3_dual_world" else "m4",
            "fold": "F3", "sport": sport, "arm": arm_id, "feature": feature,
            "baseline": "Kalshi mid/ask (real asks, exact ceil fee)", "n": int(len(te)),
            "n_gid": int(te["gid"].nunique()), "n_dates": int(te["date"].nunique()),
            "n_train": int(len(tr)), "f3_sport_dates": gate["dates"], "f3_sport_gate": gate["gate"],
            "mean_feat": float(te["feat"].mean()), "mean_ask": float(p_ask.mean()),
            "mean_hit": float(y.mean()), "mean_p_model": float(p_model.mean()),
            "dBrier_mid": float(dmid.mean()), "ci_gid_mid": ci_gm, "ci_date_mid": ci_dm,
            "p_gid_mid": p_gm, "p_date_mid": p_dm, "p_cons_mid": p_cons_m, "ci_pos_mid": ci_pos_m,
            "dBrier_ask": float(dask.mean()), "ci_gid_ask": ci_ga, "ci_date_ask": ci_da,
            "p_gid_ask": p_ga, "p_date_ask": p_da, "p_cons_ask": p_cons_a, "ci_pos_ask": ci_pos_a,
            "roi_all": roi_all, "roi_edge": roi_edge,
            "roi_sel_name": "roi_edge" if roi_edge.get("n", 0) >= 50 else "roi_all"}
    tests = [
        {"test": f"{cell_id}|dBrier_mid", "p": p_cons_m, "ci_pos": ci_pos_m, "family": family,
         "module": cell["module"], "cell_id": cell_id},
        {"test": f"{cell_id}|dBrier_ask", "p": p_cons_a, "ci_pos": ci_pos_a, "family": family,
         "module": cell["module"], "cell_id": cell_id},
        {"test": f"{cell_id}|ROI_ask", "p": roi_sel.get("p_cons"),
         "ci_pos": bool(roi_sel.get("ci_pos", False)), "family": family,
         "module": cell["module"], "cell_id": cell_id},
    ]
    return cell, tests


def module_predictive(hist, f3, cov, family):
    cells, tests = [], []
    for spec in ARM_SPECS:
        if spec["family"] != family:
            continue
        sport, markets = spec["sport"], spec["markets"]
        for feature, arm_id in spec["features"]:
            for fold in FOLDS:
                c, t = eval_hist_arm(hist, fold, family, sport, markets, feature, arm_id)
                if c:
                    cells.append(c)
                    tests.extend(t)
            if sport in F3_EVAL_SPORTS:
                c, t = eval_f3_arm(hist, f3, cov, family, sport, markets, feature, arm_id)
                if c:
                    cells.append(c)
                    tests.extend(t)
    log(f"{family}: cells={len(cells)} tests={len(tests)}")
    return {"family": family, "cells": cells, "tests": tests}


# ============================== multiplicity / verdict / outputs ==============================
def collect_all_tests(m1, m2_f3, m2_hist, m3, m4):
    all_tests = []
    for t in m1.get("tests", []):
        ref = t.get("ref") or {}
        t["family"] = "m1_exec_timing"
        t["module"] = "m1"
        t["cell_id"] = ref.get("cell")
        t["ci_pos"] = bool(ref.get("ci_pos", False))
        all_tests.append(t)
    for res in list(m2_f3) + list(m2_hist):
        if res.get("insufficient"):
            continue
        cid = f"M2_{res['panel']}_N{res['N']}"
        dd_ci = res.get("drawdown_improve_ci_boot") or [None, None]
        cov_ci = res.get("slip_cov_reduce_ci_date") or [None, None]
        roi_ci = res.get("roi_diff_ci_date") or [None, None]
        all_tests += [
            {"test": f"{cid}_drawdown_improve", "p": res.get("p_drawdown_improve"),
             "ci_pos": bool(dd_ci[0] is not None and dd_ci[0] > 0), "family": "m2_portfolio",
             "module": "m2", "cell_id": cid},
            {"test": f"{cid}_cov_reduce", "p": res.get("p_slip_cov_reduce"),
             "ci_pos": bool(cov_ci[0] is not None and cov_ci[0] > 0), "family": "m2_portfolio",
             "module": "m2", "cell_id": cid},
            {"test": f"{cid}_roi_diff", "p": res.get("p_roi_diff"),
             "ci_pos": bool(roi_ci[0] is not None and roi_ci[0] > 0), "family": "m2_portfolio",
             "module": "m2", "cell_id": cid},
        ]
    for t in m3.get("tests", []) + m4.get("tests", []):
        all_tests.append(t)
    return all_tests


def apply_multiplicity(all_tests):
    valid = [t for t in all_tests if t.get("p") is not None and np.isfinite(float(t["p"]))]
    if not valid:
        return all_tests, {"n_tests": 0, "bh_le_05": 0, "holm_le_05": 0}
    pvals = [float(t["p"]) for t in valid]
    qbh = bh_adjust(pvals)
    ph = holm_adjust(pvals)
    for t, q, h in zip(valid, qbh, ph):
        t["q_bh"] = float(q)
        t["p_holm"] = float(h)
        t["global_pass"] = bool(q <= 0.05 and h <= 0.05 and bool(t.get("ci_pos")))
    summary = {"n_tests": len(valid),
               "bh_le_05": int(sum(1 for t in valid if t["q_bh"] <= 0.05)),
               "holm_le_05": int(sum(1 for t in valid if t["p_holm"] <= 0.05)),
               "ci_pos_and_bh_holm_pass": int(sum(1 for t in valid if t["global_pass"]))}
    return all_tests, summary


def build_primary_f3(hist, f3):
    parts = []
    for sport, (markets, feats) in PRIMARY_SPEC.items():
        tr = _arm_data(hist, sport, markets)
        te = _arm_data(f3, sport, markets)
        for d in (tr, te):
            d["fair"] = pd.to_numeric(d.get("fair"), errors="coerce")
            d["ask"] = pd.to_numeric(d.get("ask"), errors="coerce")
            d["mid"] = pd.to_numeric(d.get("own_mid"), errors="coerce")
            for c in feats:
                d[c] = pd.to_numeric(d.get(c), errors="coerce").fillna(0.0)
        tr = tr[np.isfinite(tr["fair"]) & tr["hit"].isin([0, 1])
                & tr["fair"].between(1e-4, 1 - 1e-4)].copy()
        te = te[np.isfinite(te["ask"]) & np.isfinite(te["mid"]) & te["hit"].isin([0, 1])
                & te["ask"].between(1e-4, 1 - 1e-4)].copy()
        if len(tr) < 200 or len(te) < MIN_CELL_N:
            continue
        model = fit_offset_logistic(tr[feats].to_numpy(float), tr["hit"].to_numpy(float),
                                    logit_clip(tr["fair"]), l2=20.0)
        p = predict_offset_logistic(model, te[feats].to_numpy(float), logit_clip(te["mid"]))
        parts.append(pd.DataFrame({
            "p_model": p, "p_market": te["ask"].to_numpy(float),
            "p_mid": te["mid"].to_numpy(float), "outcome": te["hit"].astype(int).to_numpy(),
            "date": te["date"].astype(str).to_numpy(), "gid": te["gid"].astype(str).to_numpy(),
            "ticker": te["ticker"].astype(str).to_numpy(), "sport": sport,
            "series": te["series"].astype(str).to_numpy(),
        }))
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def run_frozen_eval(primary):
    log("running frozen_evaluator + blind_recompute on primary F3 composite OOS panel ...")
    out = {"ran": False, "guidance": "F3 Dec-2026 real Kalshi asks; p_market=ask; taker fee; composite NBA+NHL pre-tip"}
    tmp_csv = WORK / "tmp_preds_F3.csv"
    outj = WORK / "tmp_eval_F3.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        if len(primary):
            z = primary[np.isfinite(primary["p_model"]) & (primary["p_model"] > 0)
                        & (primary["p_model"] < 1) & np.isfinite(primary["p_market"])
                        & (primary["p_market"] > 0) & (primary["p_market"] < 1)].copy()
            pdf = pd.DataFrame({
                "outcome": z["outcome"].astype(int).to_numpy(),
                "p_market": pd.to_numeric(z["p_market"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z["p_model"], errors="coerce").to_numpy(float),
                "date": z["date"].astype(str).to_numpy(),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "F3",
                "ticker": z["ticker"].astype(str).to_numpy(),
                "series": z["series"].astype(str).to_numpy(),
            })
            out["preds_rows"] = int(len(pdf))
            if len(pdf) >= 50:
                pdf.to_csv(tmp_csv, index=False)
                variant = "F3_COMPOSITE_OOS_ALL"
                cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                       "--study-id", "FBQ-738", "--variant-id", variant,
                       "--family", "fbq738_exec_micro", "--status", "discard",
                       "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                       "--out", str(outj)]
                r = subprocess.run(cmd, capture_output=True, text=True)
                out["ran"] = True
                if outj.exists():
                    raw = json.load(open(outj))
                    met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                    keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                            "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                            "p_value_roi_post_fee_le0"]
                    out["variant"] = variant
                    out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                    claimed = {k: out["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                               if out["metrics"].get(k) is not None}
                    json.dump(claimed, open(cpath, "w"))
                    bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv),
                            "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
                    br = subprocess.run(bcmd, capture_output=True, text=True)
                    try:
                        bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                            "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                            "code": br.returncode}
                    except Exception:
                        bj = {"result": "UNPARSED", "code": br.returncode}
                    if isinstance(bj, dict):
                        for k in list(bj.keys()):
                            if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                                bj.pop(k, None)
                    out["blind_recompute"] = bj
                else:
                    out["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        out["error"] = str(e)[:500]
    finally:
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    log(f"  frozen_evaluator ran={out.get('ran')} blind={out.get('blind_recompute', {}).get('result') if isinstance(out.get('blind_recompute'), dict) else None}")
    return out


def _f(x, d=4):
    if x is None:
        return "None"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "None"
    return f"{v:.{d}f}"


def _ci(ci, d=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "[None, None]"
    return f"[{_f(ci[0], d)}, {_f(ci[1], d)}]"


def _roi_str(roi):
    if not roi or roi.get("roi") is None:
        return f"n={roi.get('n') if roi else 0} insufficient"
    return (f"n={roi.get('n')} roi={_f(roi.get('roi'))} "
            f"ci_gid={_ci(roi.get('ci_gid'))} ci_date={_ci(roi.get('ci_date'))}")


def main():
    print("=" * 76)
    print("FBQ-738: Execution & Portfolio Microstructure Suite")
    print("=" * 76)
    hist, hist_audit = load_hist_legs()
    hist, env_audit = attach_hist_env(hist)
    f3_yes, f3_all, f3_cov = load_f3_quotes()
    f3, f3_env_audit = attach_f3_env(f3_yes, hist)
    hist, f3, dw_audit = attach_dual_world(hist, f3)
    hist = add_creative_vars(hist)
    f3 = add_creative_vars(f3)
    f3_sport_cov = {s: f3_sport_coverage(s, f3, f3_cov) for s in ["NBA", "NHL", "NCAAB"]}
    log(f"F3 per-sport coverage: {f3_sport_cov}")

    m1 = module1_rfq_timing()
    m2_f3, m2_hist = module2_anti_overlap(f3_all, hist)
    m3 = module_predictive(hist, f3, f3_cov, "m3_dual_world")
    m4 = module_predictive(hist, f3, f3_cov, "m4_micro_env")

    all_tests = collect_all_tests(m1, m2_f3, m2_hist, m3, m4)
    all_tests, mult_summary = apply_multiplicity(all_tests)
    tmap = {t["test"]: t for t in all_tests}
    log(f"multiplicity: {mult_summary}")

    # ---- verdict logic ----
    pred_detail, pred_pass_arms = {}, []
    sport_by_arm = {}
    for c in m3["cells"] + m4["cells"]:
        sport_by_arm[c["arm"]] = c["sport"]
    for arm in sorted(sport_by_arm):
        sport = sport_by_arm[arm]
        keys = ["HIST_F1|dBrier", "HIST_F2|dBrier", "F3|dBrier_mid", "F3|ROI_ask"]
        ts = [tmap.get(f"{arm}_{k}") for k in keys]
        gate = f3_sport_cov.get(sport, {}).get("gate", False) if sport in F3_EVAL_SPORTS else False
        ok = bool(gate and all(t is not None and t.get("global_pass") for t in ts))
        pred_detail[arm] = {
            "arm": arm, "sport": sport, "f3_sport_gate": gate, "pass": ok,
            "tests": {k: (None if t is None else {"p": t.get("p"), "q_bh": t.get("q_bh"),
                                                   "p_holm": t.get("p_holm"),
                                                   "global_pass": t.get("global_pass")})
                      for k, t in zip(keys, ts)}}
        if ok:
            pred_pass_arms.append(arm)
    m1_roi_pass = [t["test"] for t in all_tests
                   if t.get("module") == "m1" and "ROI" in t["test"] and t.get("global_pass")]
    m1_spread_pass = [t["test"] for t in all_tests
                      if t.get("module") == "m1" and "SPREAD" in t["test"] and t.get("global_pass")]
    m1_deployable = bool(m1_roi_pass)
    m2_by_panel = {"F3": list(m2_f3)}
    for res in m2_hist:
        m2_by_panel.setdefault(res["panel"], []).append(res)
    m2_detail, m2_panel_ok = {}, {}
    for panel, rlist in m2_by_panel.items():
        ok_N, info = [], []
        for res in rlist:
            if res.get("insufficient"):
                continue
            N = res["N"]
            cid = f"M2_{panel}_N{N}"
            dd_t = tmap.get(cid + "_drawdown_improve")
            cov_t = tmap.get(cid + "_cov_reduce")
            roi_ci = res.get("roi_diff_ci_date") or [None, None]
            roi_est = res.get("roi_diff_anti_minus_naive")
            noninf = bool(roi_ci[0] is not None and roi_ci[0] >= -0.015
                          and roi_est is not None and roi_est >= -0.005)
            ok = bool(dd_t and dd_t.get("global_pass") and cov_t and cov_t.get("global_pass") and noninf)
            info.append({"N": N, "dd_global_pass": bool(dd_t and dd_t.get("global_pass")),
                         "cov_global_pass": bool(cov_t and cov_t.get("global_pass")),
                         "roi_ci_date": roi_ci, "roi_noninf": noninf, "pass": ok})
            if ok:
                ok_N.append(N)
        m2_panel_ok[panel] = ok_N
        m2_detail[panel] = info
    m2_deployable = bool(m2_panel_ok.get("F3") and m2_panel_ok.get("F1")
                         and m2_panel_ok.get("F2") and f3_cov.get("coverage_gate_15dates_23klegs"))
    edge = bool(pred_pass_arms)
    deployable_fix = bool(m1_deployable or m2_deployable)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    log(f"verdict={verdict} edge={edge} deployable_fix={deployable_fix} "
        f"pred_pass_arms={pred_pass_arms} m1_roi_pass={m1_roi_pass} m2_ok={m2_panel_ok}")

    primary_f3 = build_primary_f3(hist, f3)
    frozen = run_frozen_eval(primary_f3)

    # ---- primary summaries ----
    pred_cells = m3["cells"] + m4["cells"]
    hist_cells = [c for c in pred_cells if c.get("fold") != "F3"]
    f3_cells = [c for c in pred_cells if c.get("fold") == "F3"]
    best_hist = max(hist_cells, key=lambda c: c.get("dBrier", -9)) if hist_cells else None
    best_f3 = max(f3_cells, key=lambda c: c.get("dBrier_mid", -9)) if f3_cells else None
    m2_f3_valid = [r for r in m2_f3 if not r.get("insufficient")]
    m2_f3_best = max(m2_f3_valid, key=lambda r: r.get("drawdown_improvement_naive_minus_anti", -9),
                     default=None)
    m1_spread_entry = next((d for d in m1.get("spread_tighten", [])), None)
    m1_roi_best = max([r for r in m1.get("timing_roi", []) if r.get("roi") is not None],
                      key=lambda r: r.get("roi", -9), default=None)
    verdict_notes = []
    if not edge:
        if best_hist is not None:
            verdict_notes.append(f"best historical dBrier={_f(best_hist.get('dBrier'))} "
                                 f"({best_hist.get('arm')} {best_hist.get('fold')})")
        if best_f3 is not None:
            verdict_notes.append(f"best F3 dBrier_mid={_f(best_f3.get('dBrier_mid'))} "
                                 f"({best_f3.get('arm')} n={best_f3.get('n')} dates={best_f3.get('n_dates')})")
        verdict_notes.append(f"predictive arms passing full dual-baseline gate={len(pred_pass_arms)}")
    if not deployable_fix:
        verdict_notes.append("no execution-timing ROI or portfolio risk-improvement arm passes "
                             "CI>0 + global BH/Holm + dual-baseline gates")

    for c in pred_cells:
        if c["fold"] == "F3":
            tt = tmap.get(c["id"] + "|dBrier_mid")
            rt = tmap.get(c["id"] + "|ROI_ask")
            c["dBrier_primary"] = c.get("dBrier_mid")
            c["ci_gid_primary"] = c.get("ci_gid_mid")
            c["ci_date_primary"] = c.get("ci_date_mid")
            c["p_primary"] = c.get("p_cons_mid")
        else:
            tt = tmap.get(c["id"] + "|dBrier")
            rt = tmap.get(c["id"] + "|ROI_ask")
            c["dBrier_primary"] = c.get("dBrier")
            c["ci_gid_primary"] = c.get("ci_gid")
            c["ci_date_primary"] = c.get("ci_date")
            c["p_primary"] = c.get("p_cons")
        c["q_bh_dbrier"] = tt.get("q_bh") if tt else None
        c["p_holm_dbrier"] = tt.get("p_holm") if tt else None
        c["pass_dbrier_primary"] = bool(tt.get("global_pass")) if tt else False
        c["q_bh_roi"] = rt.get("q_bh") if rt else None
        c["p_holm_roi"] = rt.get("p_holm") if rt else None
        c["pass_roi_primary"] = bool(rt.get("global_pass")) if rt else False
    for res in m2_f3 + m2_hist:
        if res.get("insufficient"):
            continue
        cid = f"M2_{res['panel']}_N{res['N']}"
        for suffix, key in [("drawdown_improve", "q_bh_dd"), ("cov_reduce", "q_bh_cov"),
                            ("roi_diff", "q_bh_roi")]:
            tt = tmap.get(cid + "_" + suffix)
            res[key] = tt.get("q_bh") if tt else None
            res[key.replace("q_bh", "p_holm")] = tt.get("p_holm") if tt else None
            res[key.replace("q_bh", "global_pass")] = bool(tt.get("global_pass")) if tt else False

    preds_retained = False
    if edge or deployable_fix:
        primary_f3[["date", "gid", "outcome", "p_market", "p_model", "p_mid", "sport",
                    "ticker", "series"]].to_csv(OUT_PREDS, index=False)
        preds_retained = True
        log(f"wrote retained preds CSV {OUT_PREDS}")

    json_payload = dict(
        meta=dict(study=STUDY, title="Execution & Portfolio Microstructure Suite",
                  run_at_pt=datetime.now(ET).isoformat(), elapsed_s=float(time.time() - T0),
                  B_bootstrap=B_BOOT, MC_replicates=MC_R, seed=SEED,
                  fee_formula="ceil(0.07*p*(1-p)*100)/100", spread_max=SPREAD_MAX,
                  nov_28_29_excluded=True, translated_main_fair_used=0,
                  live_wiring=False, api_calls=0, sqlite_opened=False),
        data_audit=dict(hist=hist_audit, hist_env=env_audit, f3_coverage=f3_cov,
                        f3_env=f3_env_audit, dual_world=dw_audit,
                        f3_sport_coverage=f3_sport_cov),
        module1_rfq_timing=m1,
        module2_portfolio=dict(f3=m2_f3, hist=m2_hist, panel_ok=m2_panel_ok,
                               detail=m2_detail, deployable_fix=m2_deployable),
        module3_dual_world=m3,
        module4_micro_env=m4,
        creative_variables={
            "cv_wind_cold_outdoor": "outdoor x wind>=15mph x cold<=32F (NFL)",
            "cv_road_b2b_tz": "road x B2B x |tz_shift| (NBA/NHL)",
            "cv_rink_home_rest": "home x not-B2B x arena rink SOG (NHL)",
            "dw_delta_z_x_nq": "dual-world delta z x number of uncertain teammates (NBA)",
            "cv_cont_diff": "home continuity - away continuity (NCAAB)",
            "cv_neutral_conf": "neutral site x conference game (NCAAB)",
        },
        multiplicity={"global": mult_summary, "n_tests_total": len(all_tests),
                      "passed_tests": [t["test"] for t in all_tests if t.get("global_pass")],
                      "tests": [{k: t.get(k) for k in ["test", "family", "module", "cell_id",
                                                       "p", "ci_pos", "q_bh", "p_holm", "global_pass"]}
                                for t in all_tests]},
        verdict=dict(verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable_fix,
                     pred_pass_arms=pred_pass_arms, pred_detail=pred_detail,
                     m1_roi_pass=m1_roi_pass, m1_spread_pass=m1_spread_pass,
                     m2_panel_ok=m2_panel_ok, verdict_notes=verdict_notes),
        frozen_evaluator=frozen, preds_retained=preds_retained,
    )
    with open(OUT_JSON, "w") as f:
        json.dump(clean(json_payload), f, indent=1)
    log(f"wrote JSON {OUT_JSON}")

    # ---- Markdown report ----
    L = [f"# FBQ-738 — Execution & Portfolio Microstructure Suite", "",
         f"Run: {datetime.now(ET).isoformat()} | elapsed {time.time() - T0:.1f}s | "
         f"B={B_BOOT} | MC_R={MC_R} | seed={SEED}", "",
         f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})", "",
         "- Read-only derived parquet/jsonl inputs (DuckDB in-memory); zero SQLite opened or written; "
         "zero API calls/bets/live wiring/secrets; `translated_main_fair` used=0; Nov 28-29 excluded; "
         "DNP/scalar excluded; exact Kalshi ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; spread<=0.05.",
         "- ET `slate_date` alignment for F3: quote_time_log game_start_utc -> America/New_York date; "
         "box-score JSON timestamps converted to ET before any join.",
         f"- F3 coverage gate (>=15 ET dates, >=23k YES legs): {f3_cov.get('coverage_gate_15dates_23klegs')} "
         f"(YES legs={f3_cov.get('yes_legs')}, YES dates={f3_cov.get('yes_dates')}, "
         f"pregame ET dates={f3_cov.get('quote_time_log_pregame_et_dates')}, "
         f"ingame rows={f3_cov.get('quote_time_log_ingame_rows')})",
         f"- F3 per-sport coverage: {f3_sport_cov}", "",
         "## 1. Kalshi RFQ timing & liquidity windows", "",
         f"- In-game windows: {m1.get('ingame_note')}",
         "- Liquidity curve by minutes-to-tip window (pregame):", "",
         "| sport | window | n | median_spread_c | mean_spread_c | pct_1c | pct_5c | med_size |",
         "|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in m1.get("liquidity_curve", []):
        L.append(f"| {r.get('sport')} | {r.get('win')} | {r.get('n')} | {_f(r.get('spread_c'), 2)} | "
                 f"{_f(r.get('mean_spread'), 2)} | {_f(r.get('pct_1c'), 3)} | {_f(r.get('pct_5c'), 3)} | "
                 f"{_f(r.get('med_size'), 1)} |")
    L += ["", "| timing cell | n | n_dates | roi | ci_gid | ci_date | p_cons | q_bh | p_holm | global_pass |",
          "|---|---:|---:|---:|---|---|---:|---:|---:|---|"]
    for r in m1.get("timing_roi", []) + m1.get("paired_roi_diff", []):
        cid = r.get("cell")
        tt = next((t for t in m1.get("tests", []) if (t.get("ref") or {}).get("cell") == cid), None)
        roi = r.get("roi_diff") if "roi_diff" in str(cid) else r.get("roi")
        L.append(f"| {cid} | {r.get('n')} | {r.get('n_dates')} | {_f(roi)} | "
                 f"{_ci(r.get('ci_gid'))} | {_ci(r.get('ci_date'))} | {_f(r.get('p_cons'))} | "
                 f"{_f(tt.get('q_bh') if tt else None)} | {_f(tt.get('p_holm') if tt else None)} | "
                 f"{bool(tt.get('global_pass')) if tt else False} |")
    if m1_spread_entry:
        tt = next((t for t in m1.get("tests", []) if (t.get("ref") or {}).get("cell") == m1_spread_entry.get("cell")), None)
        L += ["", f"- Spread tighten T30-OPEN: {_f(m1_spread_entry.get('spread_tighten_c'), 3)}c "
                   f"n={m1_spread_entry.get('n')} dates={m1_spread_entry.get('n_dates')} "
                   f"ci_date={_ci(m1_spread_entry.get('ci_date'))} p={_f(m1_spread_entry.get('p_cons'))} "
                   f"q_bh={_f(tt.get('q_bh') if tt else None)} p_holm={_f(tt.get('p_holm') if tt else None)}"]
    mk = m1.get("maker", {})
    L += [f"- Maker diagnostic: ran={mk.get('ran')} source={mk.get('source')} ET_dates={mk.get('et_dates')} "
          f"maker_claim_allowed={mk.get('maker_claim_allowed')} "
          f"E[y|ask_crosses_bid_pretip]={_f(mk.get('E_y_given_ask_crosses_bid_pretip'))} "
          f"n={mk.get('n_ask_crosses_bid')} fill_rate_at_L={_f(mk.get('fill_rate_at_L'))} | {mk.get('note')}", "",
          "## 2. Portfolio anti-overlap across daily slips", "",
          "| panel | N | dates | ROI naive | ROI anti | ROI diff | CI_date ROI diff | "
          "DD naive | DD anti | DD impr | CI_boot DD | p_dd | q_dd | cov naive | cov anti | "
          "cov red | CI_date cov | q_cov | fallback |",
          "|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|"]
    for r in m2_f3 + m2_hist:
        if r.get("insufficient"):
            L.append(f"| {r.get('panel')} | {r.get('N')} | {r.get('n_dates')} | insufficient |")
            continue
        L.append(f"| {r.get('panel')} | {r.get('N')} | {r.get('n_dates')} | {_f(r.get('roi_naive'))} | "
                 f"{_f(r.get('roi_anti'))} | {_f(r.get('roi_diff_anti_minus_naive'))} | "
                 f"{_ci(r.get('roi_diff_ci_date'))} | {_f(r.get('max_drawdown_naive'), 2)} | "
                 f"{_f(r.get('max_drawdown_anti'), 2)} | "
                 f"{_f(r.get('drawdown_improvement_naive_minus_anti'), 2)} | "
                 f"{_ci(r.get('drawdown_improve_ci_boot'), 2)} | {_f(r.get('p_drawdown_improve'))} | "
                 f"{_f(r.get('q_bh_dd'))} | {_f(r.get('slip_cov_naive'))} | {_f(r.get('slip_cov_anti'))} | "
                 f"{_f(r.get('slip_cov_reduction'))} | {_ci(r.get('slip_cov_reduce_ci_date'))} | "
                 f"{_f(r.get('q_bh_cov'))} | {_f(r.get('fallback_rate'), 3)} |")
    L += ["", f"- Anti-overlap panel passes (DD+cov global BH/Holm & ROI non-inferior): {m2_panel_ok}", "",
          "## 3. Dual-world questionable-player beneficiary module", "",
          f"- {json.dumps(clean(dw_audit))}", "",
          "## 4. Physical micro-environment layer & creative variables", "",
          "| cell | sport | n | dates | dBrier | CI_gid | CI_date | p | q_bh | p_holm | "
          "pass_dbrier | ROI_sel | q_bh_roi | pass_roi |",
          "|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|"]
    for c in pred_cells:
        roi = c.get("roi_edge" if c.get("roi_sel_name") == "roi_edge" else "roi_all") or {}
        L.append(f"| {c.get('id')} | {c.get('sport')} | {c.get('n')} | {c.get('n_dates')} | "
                 f"{_f(c.get('dBrier_primary'), 6)} | {_ci(c.get('ci_gid_primary'), 6)} | "
                 f"{_ci(c.get('ci_date_primary'), 6)} | {_f(c.get('p_primary'))} | "
                 f"{_f(c.get('q_bh_dbrier'))} | {_f(c.get('p_holm_dbrier'))} | "
                 f"{c.get('pass_dbrier_primary')} | {_f(roi.get('roi'))} (n={roi.get('n')}) | "
                 f"{_f(c.get('q_bh_roi'))} | {c.get('pass_roi_primary')} |")
    L += ["",
          "- Creative vars: `cv_wind_cold_outdoor` (outdoor x wind>=15 x cold<=32), "
          "`cv_road_b2b_tz` (road x B2B x |tz|), `cv_rink_home_rest` (home x not-B2B x rink SOG), "
          "`dw_delta_z_x_nq` (dual-world delta z x uncertain teammate count), "
          "`cv_cont_diff` (home-away continuity), `cv_neutral_conf` (neutral x conference).", "",
          "## 5. Multiplicity, frozen evaluation & verdict", "",
          f"- Global tests={mult_summary.get('n_tests')} BH<=0.05={mult_summary.get('bh_le_05')} "
          f"Holm<=0.05={mult_summary.get('holm_le_05')} "
          f"CI>0+global pass={mult_summary.get('ci_pos_and_bh_holm_pass')}",
          f"- Predictive arms passing full dual-baseline gate: {pred_pass_arms}",
          f"- Module 1 ROI pass tests: {m1_roi_pass}; spread pass: {m1_spread_pass}",
          f"- Module 2 deployable={m2_deployable}; panel_ok={m2_panel_ok}",
          f"- Verdict notes: {verdict_notes}",
          f"- Strongest counterargument: risk/execution improvements do not create predictive EV over the "
          f"market; EDGE requires an arm to beat BOTH B1_market_close (F1/F2) and Kalshi mid/ask (F3) with "
          f"game/date-clustered CI>0 and global BH/Holm<=0.05. Predictive pass arms={len(pred_pass_arms)}; "
          f"F3 NHL dates={f3_sport_cov.get('NHL', {}).get('dates')} (<15 fail-closed for NHL F3).",
          f"- frozen_evaluator: ran={frozen.get('ran')} rows={frozen.get('preds_rows')} "
          f"metrics={json.dumps(clean(frozen.get('metrics', {})))} "
          f"blind_recompute={json.dumps(clean(frozen.get('blind_recompute')))[:400]}",
          f"- Temp frozen files deleted=True; retained preds CSV={preds_retained}; work dir deleted=True.",
          f"- Artifacts: `{OUT_MD.name}`, `{OUT_JSON.name}`, `{Path(__file__).name}`, 5-line append to `MASTER_FINDINGS.md`.", ""]
    OUT_MD.write_text("\n".join(L))
    log(f"wrote markdown {OUT_MD}")

    five = [
        "<!-- FBQ-738 verified summary -->",
        "## FBQ-738 verified summary (2026-12-26) — Execution & Portfolio Microstructure Suite",
        f"1. **OOS metric & clustered 95% CI:** verdict={verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); "
        f"best hist dBrier={_f(best_hist.get('dBrier') if best_hist else None)} "
        f"({best_hist.get('arm') if best_hist else None} {best_hist.get('fold') if best_hist else None}) "
        f"CI_gid={_ci(best_hist.get('ci_gid') if best_hist else None)} "
        f"CI_date={_ci(best_hist.get('ci_date') if best_hist else None)}; best F3 dBrier_mid="
        f"{_f(best_f3.get('dBrier_mid') if best_f3 else None)} ({best_f3.get('arm') if best_f3 else None}) "
        f"CI_gid={_ci(best_f3.get('ci_gid_mid') if best_f3 else None)} "
        f"CI_date={_ci(best_f3.get('ci_date_mid') if best_f3 else None)}; M2 F3 N={m2_f3_best.get('N') if m2_f3_best else None} "
        f"DD improve={_f(m2_f3_best.get('drawdown_improvement_naive_minus_anti') if m2_f3_best else None, 2)} "
        f"CI={_ci(m2_f3_best.get('drawdown_improve_ci_boot') if m2_f3_best else None, 2)} "
        f"cov reduce={_f(m2_f3_best.get('slip_cov_reduction') if m2_f3_best else None)} "
        f"CI={_ci(m2_f3_best.get('slip_cov_reduce_ci_date') if m2_f3_best else None)}; "
        f"M1 timing best ROI={_f(m1_roi_best.get('roi') if m1_roi_best else None)} "
        f"spread tighten={_f(m1_spread_entry.get('spread_tighten_c') if m1_spread_entry else None, 3)}c; "
        f"global tests={mult_summary.get('n_tests')} BH<=0.05={mult_summary.get('bh_le_05')} "
        f"Holm<=0.05={mult_summary.get('holm_le_05')}.",
        f"2. **Coverage/guardrails:** F3 gate={f3_cov.get('coverage_gate_15dates_23klegs')} "
        f"(YES legs={f3_cov.get('yes_legs')}, ET dates={f3_cov.get('yes_dates')}); per-sport={f3_sport_cov}; "
        f"translated_main_fair used=0; spread<=0.05; exact ceil taker fees; ET slate_date joins; Nov28-29 excluded; "
        f"zero SQLite opened; maker shadow_sim diagnostic ET_dates={mk.get('et_dates')} "
        f"E[y|ask_crosses_bid_pretip]={_f(mk.get('E_y_given_ask_crosses_bid_pretip'))} maker_claim_allowed={mk.get('maker_claim_allowed')}.",
        f"3. **Mechanism:** pregame RFQ timing windows + paired spread/ROI execution timing; joint cross-slip "
        f"anti-overlap caps (same-player<=1 across 4 slips, <=2 legs/game/slip, <=4/game total) vs naive "
        f"independent slips; causal prior-season on/off dual-world uncertain-teammate beneficiaries for NBA; "
        f"outdoor wind/cold, altitude-B2B, road-B2B-tz, rink-home-rest micro-env features with global BH/Holm; "
        f"dual-world audit hist_active={dw_audit.get('hist_nba_dw_active_rows')} F3_active={dw_audit.get('f3_nba_dw_active_rows')}.",
        f"4. **Verdict detail:** {verdict}; predictive pass arms={len(pred_pass_arms)}; m1_roi_pass={len(m1_roi_pass)}; "
        f"m2 panel_ok={m2_panel_ok} deployable={m2_deployable}; fail-closed when CIs cross 0 or gates fail.",
        f"5. **Artifacts:** `research/freebuff_runs/{OUT_JSON.name}`, "
        f"`research/freebuff_runs/{OUT_MD.name}`, "
        f"`research/freebuff_runs/{Path(__file__).name}`, this 5-line append; "
        f"frozen_evaluator ran={frozen.get('ran')} n={frozen.get('preds_rows')} "
        f"blind={(frozen.get('blind_recompute') or {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}; "
        f"temp preds deleted=True; preds retained={preds_retained}; no live wiring/bets/APIs/secrets; no git commit/push.",
    ]
    if SMOKE:
        log("  SMOKE: skipping MASTER_FINDINGS append")
    elif MASTER.exists():
        existing = MASTER.read_text()
        if "FBQ-738 verified summary" in existing:
            log("  FBQ-738 summary already present in MASTER_FINDINGS.md; skipping duplicate append")
        else:
            with open(MASTER, "a") as f:
                f.write("\n\n" + "\n".join(five) + "\n")
            log("  appended 5-line summary to MASTER_FINDINGS.md")
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    print("=" * 76)
    print(f"FBQ-738 complete. Verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix}")
    print(f"  global tests={mult_summary.get('n_tests')} BH<=0.05={mult_summary.get('bh_le_05')} "
          f"Holm<=0.05={mult_summary.get('holm_le_05')}")
    print(f"  F3 gate={f3_cov.get('coverage_gate_15dates_23klegs')} preds_retained={preds_retained} "
          f"frozen_ran={frozen.get('ran')} blind={(frozen.get('blind_recompute') or {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}")
    print("=" * 76)


if __name__ == "__main__":
    main()

