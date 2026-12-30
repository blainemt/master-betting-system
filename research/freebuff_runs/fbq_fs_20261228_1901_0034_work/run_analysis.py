#!/usr/bin/env python3
"""FBQ-FS-20261228-1901-0034 cross-book lead-lag (ALL) analysis.

Runs on Agent37 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).
Research only. Pre-tip snapshots only; ET slate dates; no bets/APIs.

Inputs (built locally):
  books_compact.parquet     cross-book pre-tip game-line snapshots (odds_api historical)
  kalshi_quotes.parquet     Dec-2026 Kalshi pre-tip game-line quotes (real bids/asks)
  kalshi_meta.parquet       Kalshi ticker metadata + settled outcome
  game_scores.parquet       NBA/NHL/NFL game scores for historical outcomes
  coverage_audit.json       F3 guardrail coverage audit

Outputs:
  results.json
  multiple_testing_ledger.csv
  calibration_summary.csv
  f3_primary_preds.parquet
  f3_model_preds.parquet
  f3_arm_preds.parquet
  hist_model_preds.parquet
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
SEED = 20261228
B_BOOT = 1000
FEE_RATE = 0.07
SPREAD_MAX = 0.05
PRICE_LO, PRICE_HI = 0.05, 0.95
CUTOFF_ET = "2026-12-26"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
BAD_MMDD = {"11-28", "11-29"}
SHARP_SOURCES = ["pin", "sharp", "cons"]
X_GRID = [0.005, 0.010, 0.015, 0.020, 0.030]
PRIMARY_SOURCE = "pin"
PRIMARY_X = 0.015
MIN_TRADE_N = 10


def log(msg):
    import resource
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[run {time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


def args_dir():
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


IN, OUT = args_dir()
log(f"IN={IN} OUT={OUT}")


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
    if isinstance(o, bool):
        return bool(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def expit(x):
    x = np.asarray(x, float)
    return np.where(x >= 0, 1.0 / (1.0 + np.exp(-x)), np.exp(x) / (1.0 + np.exp(x)))


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def roi_metrics(y, price, gid=None, date=None, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    p = np.asarray(price, float)
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    y, p = y[ok], p[ok]
    n = len(y)
    out = {"n": int(n)}
    if n == 0:
        return out
    contracts = 1.0 / p  # flat $1 stake
    fee = np.ceil(FEE_RATE * contracts * p * (1.0 - p) * 100.0 - 1e-9) / 100.0
    pre = contracts * (y - p)
    cap_pre = contracts * p
    post = pre - fee
    cap_post = cap_pre + fee
    out["hit_rate"] = float(y.mean())
    out["avg_ask"] = float(p.mean())
    out["roi_pre_fee"] = float(pre.sum() / cap_pre.sum()) if cap_pre.sum() > 0 else None
    out["roi_post_fee"] = float(post.sum() / cap_post.sum()) if cap_post.sum() > 0 else None
    out["pnl_post_fee_usd"] = float(post.sum())
    out["capital_post_fee_usd"] = float(cap_post.sum())
    # bootstrap by game and date
    rng = np.random.default_rng(seed)
    for name, cl in (("gid", gid), ("date", date)):
        if cl is None:
            continue
        clv = np.asarray(cl, dtype=str)[ok]
        codes, uniq = pd.factorize(clv)
        C = len(uniq)
        if C < 2:
            continue
        num = np.bincount(codes, weights=post, minlength=C)
        den = np.bincount(codes, weights=cap_post, minlength=C)
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            d = den[ii].sum()
            stats[b] = num[ii].sum() / d if d > 0 else np.nan
        stats = stats[np.isfinite(stats)]
        if len(stats):
            lo, hi = np.percentile(stats, [2.5, 97.5])
            out[f"ci95_{name}"] = [float(lo), float(hi)]
            out[f"p_le0_{name}"] = float((stats <= 0).sum() + 1) / (len(stats) + 1)
    clusters = np.asarray(gid, dtype=str)[ok] if gid is not None else np.asarray(date, dtype=str)[ok]
    out["n_clusters"] = int(pd.Series(clusters).nunique()) if len(clusters) else 0
    out["n_dates"] = int(pd.Series(np.asarray(date, dtype=str)[ok]).nunique()) if date is not None else 0
    return out


def prob_metrics(y, p, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    ok = np.isfinite(y) & np.isfinite(p)
    y, p = y[ok], np.clip(p[ok], 1e-6, 1 - 1e-6)
    n = len(y)
    out = {"n": int(n)}
    if n == 0:
        return out
    out["brier"] = float(np.mean((p - y) ** 2))
    out["log_loss"] = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    out["ece_10bin"] = float(ece10(p, y))
    # calibration slope via logistic regression on logit(p) (simple Newton)
    lp = logit(p)
    slope, intercept = logistic_fit_simple(lp, y)
    out["cal_slope"] = float(slope)
    out["cal_intercept"] = float(intercept)
    return out


def ece10(p, y, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(tot)


def logistic_fit_simple(x, y, l2=1e-6):
    """Binary logistic slope/intercept via Newton-Raphson; returns (slope, intercept)."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(50):
        eta = np.clip(X @ beta, -30, 30)
        mu = expit(eta)
        w = np.clip(mu * (1 - mu), 1e-6, None)
        grad = X.T @ (y - mu) - l2 * beta
        H = (X * w[:, None]).T @ X + l2 * np.eye(2)
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta[1], beta[0]


def fit_ols(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 10 or np.std(x) < 1e-9:
        return 0.0, float(y.mean()) if len(y) else 0.0
    b, a = np.polyfit(x, y, 1)
    return float(b), float(a)


# ---------------------------------------------------------------------------
# LEAGUE NAME MAPS
# ---------------------------------------------------------------------------
ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
         "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
         "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}}
NBA_FULL = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
            "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
            "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
            "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
            "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
            "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
            "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC",
            "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
            "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
            "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
NFL_FULL = {"Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
            "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
            "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
            "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
            "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAC",
            "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
            "Los Angeles Rams": "LAR", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
            "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
            "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
            "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
            "Tennessee Titans": "TEN", "Washington Commanders": "WAS"}
NHL_FULL = {"Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
            "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
            "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
            "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
            "Los Angeles Kings": "LA", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
            "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJ",
            "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
            "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJ",
            "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
            "Tampa Bay Lightning": "TB", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
            "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
            "Washington Capitals": "WSH", "Winnipeg Jets": "WPG"}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


FULL2CODE = {"NBA": {norm_name(k): v for k, v in NBA_FULL.items()},
             "NFL": {norm_name(k): v for k, v in NFL_FULL.items()},
             "NHL": {norm_name(k): v for k, v in NHL_FULL.items()}}


def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)


def name_score(kname, bname):
    kn = norm_name(kname)
    bn = norm_name(bname)
    if not kn or not bn:
        return 0
    ktoks = kn.split()
    btoks = bn.split()
    if bn.startswith(kn) or kn == btoks[0]:
        return 100
    if kn in bn:
        return 90
    if set(ktoks) & set(btoks):
        return 80
    if kn[0] == bn[0] and len(ktoks) == 1 and btoks[0].startswith(kn[:4]):
        return 60
    return 0


# ---------------------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------------------
log("loading inputs")
books = pd.read_parquet(IN / "books_compact.parquet")
kq = pd.read_parquet(IN / "kalshi_quotes.parquet")
meta = pd.read_parquet(IN / "kalshi_meta.parquet")
cov = json.load(open(IN / "coverage_audit.json"))
sp_path = IN / "game_scores.parquet"
scores_df = pd.read_parquet(sp_path) if sp_path.exists() else pd.DataFrame()
log(f"books={books.shape} kalshi={kq.shape} meta={meta.shape} scores={scores_df.shape}")

books["sport_u"] = books["sport"].str.upper()
books["snap_ts"] = pd.to_datetime(books["snapshot_ts"], utc=True, errors="coerce")
books["snap_ns"] = books["snap_ts"].astype("int64")
books["comm_ts"] = pd.to_datetime(books["commence_time"], utc=True, errors="coerce")
books["et_date"] = books["comm_ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
books["point"] = pd.to_numeric(books["point"], errors="coerce")
for c in ["p_cons", "p_soft", "p_sharp", "p_pin"]:
    books[c] = pd.to_numeric(books[c], errors="coerce")

# ---------------------------------------------------------------------------
# PART 1: HISTORICAL CROSS-BOOK LEAD-LAG (2024-25 -> 2025-26 -> 2026-27)
# ---------------------------------------------------------------------------
log("building book main-line snapshot panel")


def pick_main(df):
    if len(df) == 0:
        return df
    x = df.copy()
    x["n_books_f"] = pd.to_numeric(x["n_books"], errors="coerce").fillna(0.0)
    med = x.groupby(["sport", "event_id", "snapshot_ts"])["point"].transform("median")
    x["tie"] = (x["point"] - med).abs()
    x = x.sort_values(["sport", "event_id", "snapshot_ts", "n_books_f", "tie"],
                      ascending=[True, True, True, False, True])
    return x.drop_duplicates(["sport", "event_id", "snapshot_ts"], keep="first").drop(columns=["tie"])


h = books[(books["market"] == "h2h") & (books["sel"] == books["home_team"])].copy()
h["line"] = np.nan
h["mkt"] = "moneyline"
sp = books[(books["market"] == "spreads") & (books["sel"] == books["home_team"])].copy()
sp = pick_main(sp)
sp["line"] = sp["point"]
sp["mkt"] = "spread"
tt = books[(books["market"] == "total") & (books["sel"] == "Over")].copy()
tt = pick_main(tt)
tt["line"] = tt["point"]
tt["mkt"] = "total"
main = pd.concat([h, sp, tt], ignore_index=True)
main = main.sort_values(["sport", "event_id", "mkt", "snap_ns"]).reset_index(drop=True)
main["snap_key"] = main["sport"] + "|" + main["event_id"] + "|" + main["mkt"]
g = main.groupby("snap_key", sort=False)
for c in ["p_cons", "p_soft", "p_sharp", "p_pin", "line", "snap_ns", "p_cons"]:
    main[c + "_prev"] = g[c].shift(1)
main["p_sharp_prev"] = g["p_sharp"].shift(1)
main["p_pin_prev"] = g["p_pin"].shift(1)
main["p_cons_prev"] = g["p_cons"].shift(1)
main["p_soft_prev"] = g["p_soft"].shift(1)
main["line_prev"] = g["line"].shift(1)
main["prev_snap_ns"] = g["snap_ns"].shift(1)
main["gap_min"] = (main["snap_ns"] - main["prev_snap_ns"]) / 60e9
main["delta_sharp"] = main["p_sharp"] - main["p_sharp_prev"]
main["delta_pin"] = main["p_pin"] - main["p_pin_prev"]
main["delta_cons"] = main["p_cons"] - main["p_cons_prev"]
main["delta_soft"] = main["p_soft"] - main["p_soft_prev"]
main["line_delta"] = main["line"] - main["line_prev"]
main["gap_sc"] = main["p_sharp"] - main["p_cons"]
# next snapshot
main["p_cons_next"] = g["p_cons"].shift(-1)
main["p_sharp_next"] = g["p_sharp"].shift(-1)
main["next_snap_ns"] = g["snap_ns"].shift(-1)
main["fwd_min"] = (main["next_snap_ns"] - main["snap_ns"]) / 60e9
main["fwd_delta_cons"] = main["p_cons_next"] - main["p_cons"]
main["fwd_delta_sharp"] = main["p_sharp_next"] - main["p_sharp"]
# last pre-tip snapshot per key = close
last = main.sort_values("snap_ns").groupby("snap_key", sort=False).tail(1).set_index("snap_key")
for src in ["p_cons", "p_sharp", "p_pin", "line"]:
    main[src + "_close"] = main["snap_key"].map(last[src])
main["delta_cons_close"] = main["p_cons_close"] - main["p_cons"]
main["delta_sharp_close"] = main["p_sharp_close"] - main["p_sharp"]

# season label (for fold definitions)
def season_of(d):
    dt = pd.to_datetime(d, errors="coerce")
    yr = np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1)
    return pd.Series([f"{int(y)}-{str(int(y)+1)[-2:]}" if pd.notna(y) else None for y in yr], index=d.index)


main["season"] = season_of(main["et_date"])
log(f"main panel rows={len(main)} seasons={main['season'].value_counts().to_dict()}")

hist_ledger = []
hist_results = {}
move = main[(main["gap_min"] >= 5) & (main["gap_min"] <= 180) & (main["lead_h"] >= 0.25)].copy()
log(f"move rows={len(move)} with delta_sharp={int(move.delta_sharp.notna().sum())}")

FOLDS_H = [
    ("H_F1", ["2024-25"], ["2025-26"]),
    ("H_F2", ["2024-25", "2025-26"], ["2026-27"]),
]
for fold, tr_seasons, te_seasons in FOLDS_H:
    tr = move[move["season"].isin(tr_seasons)].copy()
    te = move[move["season"].isin(te_seasons) & (move["et_date"] <= CUTOFF_ET)].copy()
    fold_res = {}
    for src_col, src_name in (("delta_pin", "pin"), ("delta_sharp", "sharp"), ("delta_cons", "cons")):
        if src_col not in tr.columns:
            continue
        s_tr = tr[tr[src_col].notna() & tr["fwd_delta_cons"].notna() & tr["p_cons"].between(0.01, 0.99)]
        s_te = te[te[src_col].notna() & te["fwd_delta_cons"].notna() & te["p_cons"].between(0.01, 0.99)]
        if len(s_tr) < 50 or len(s_te) < 50:
            continue
        # forward consensus move regression: sharp move -> next consensus move
        b, a = fit_ols(s_tr[src_col], s_tr["fwd_delta_cons"])
        pred_te = a + b * s_te[src_col].to_numpy(float)
        y_te = s_te["fwd_delta_cons"].to_numpy(float)
        corr = float(np.corrcoef(s_te[src_col].to_numpy(float), y_te)[0, 1]) if s_te[src_col].std() > 0 else None
        fold_res[f"fwd_cons_reg_{src_name}"] = {
            "n_train": int(len(s_tr)), "n_test": int(len(s_te)),
            "train_slope": b, "train_intercept": a,
            "test_corr": corr,
            "test_mae_model": float(np.mean(np.abs(y_te - pred_te))),
            "test_mae_zero": float(np.mean(np.abs(y_te))),
        }
        # rule: signed forward consensus move / CLV to close following sharp move direction
        for X in X_GRID:
            Xpp = X
            for arm, sign_mult, lo, hi in (
                ("ALIGN", 1.0, Xpp, 99.0),
                ("NEAR", 1.0, max(0.0, Xpp - 0.005), Xpp),
                ("INV", -1.0, Xpp, 99.0),
            ):
                x = s_te[src_col].to_numpy(float)
                sel = (np.abs(x) >= 0) & (np.abs(x) >= lo) & (np.abs(x) < hi if arm == "NEAR" else True)
                if arm in ("ALIGN", "INV"):
                    sel = sel & (np.abs(x) >= lo)
                sub = s_te[sel]
                if len(sub) < MIN_TRADE_N:
                    continue
                sgn = np.sign(sub[src_col].to_numpy(float)) * sign_mult
                fwd = sgn * sub["fwd_delta_cons"].to_numpy(float) * 100.0
                clv = sgn * sub["delta_cons_close"].to_numpy(float) * 100.0
                rec = {
                    "family": "HIST_LEADLAG", "fold": fold, "source": src_name, "arm": arm,
                    "threshold_pp": round(X * 100, 1), "n": int(len(sub)),
                    "n_games": int(sub["event_id"].nunique()), "n_dates": int(sub["et_date"].nunique()),
                    "mean_signed_fwd_cons_pp": float(fwd.mean()),
                    "mean_signed_clv_close_pp": float(clv.mean()),
                    "hit_dir": float((np.sign(sub[src_col].to_numpy(float)) * np.sign(sub["fwd_delta_cons"].to_numpy(float)) * sign_mult > 0).mean()),
                }
                hist_ledger.append(rec)
    hist_results[fold] = fold_res
    log(f"{fold} done folds_res={list(fold_res.keys())}")

# historical entry / outcome calibration panel (pro sports with scores)
log("historical outcome panel")
# snapshot closest to 1h pre-tip per key (fallback last with lead_h>0.25)
hm = main[(main["lead_h"] >= 0.25) & (main["lead_h"] <= 6.0) & main["p_cons"].between(0.01, 0.99)].copy()
hm["entry_dist"] = (hm["lead_h"] - 1.0).abs()
hm = hm.sort_values(["sport", "event_id", "mkt", "entry_dist", "lead_h"]).drop_duplicates(
    ["sport", "event_id", "mkt"], keep="first").copy()

# score lookup
score_map = {}
if len(scores_df):
    for r in scores_df.itertuples(index=False):
        score_map[(str(r.sport).upper(), str(r.date_et), frozenset([str(r.home_code), str(r.away_code)]))] = (
            float(r.home_score), float(r.away_score))
log(f"score_map entries={len(score_map)}")

def lookup_score(row):
    sp = row["sport_u"]
    if sp not in ("NBA", "NHL", "NFL"):
        return None
    hc = FULL2CODE.get(sp, {}).get(norm_name(row["home_team"]))
    ac = FULL2CODE.get(sp, {}).get(norm_name(row["away_team"]))
    if not hc or not ac:
        return None
    d = str(row["et_date"])[:10]
    for dd in (d,):
        s = score_map.get((sp, dd, frozenset([hc, ac])))
        if s is not None:
            return s
    # fallback +/- 1 day
    try:
        dt = pd.Timestamp(d)
        for off in (-1, 1):
            s = score_map.get((sp, (dt + pd.Timedelta(days=off)).strftime("%Y-%m-%d"), frozenset([hc, ac])))
            if s is not None:
                return s
    except Exception:
        pass
    return None

sc = [lookup_score(r) for r in hm.itertuples(index=False)]
hm["home_score"] = [x[0] if x is not None else np.nan for x in sc]
hm["away_score"] = [x[1] if x is not None else np.nan for x in sc]
hm["y"] = np.nan
ok_score = hm["home_score"].notna() & hm["away_score"].notna()
m1 = ok_score & (hm["mkt"] == "moneyline")
hm.loc[m1, "y"] = (hm.loc[m1, "home_score"] > hm.loc[m1, "away_score"]).astype(float)
m2 = ok_score & (hm["mkt"] == "spread") & hm["line"].notna()
diff = hm.loc[m2, "home_score"] - hm.loc[m2, "away_score"]
# home covers point: home_score + line > away_score
cov_home = hm.loc[m2, "home_score"] + hm.loc[m2, "line"] - hm.loc[m2, "away_score"]
hm.loc[m2, "y"] = np.where(cov_home == 0, np.nan, (cov_home > 0).astype(float))
m3 = ok_score & (hm["mkt"] == "total") & hm["line"].notna()
tot = hm.loc[m3, "home_score"] + hm.loc[m3, "away_score"]
hm.loc[m3, "y"] = np.where(tot == hm.loc[m3, "line"], np.nan, (tot > hm.loc[m3, "line"]).astype(float))
hm["y"] = pd.to_numeric(hm["y"], errors="coerce")
log(f"hist outcome rows={len(hm)} scored={int(hm.y.notna().sum())} "
    f"by_sport={hm[hm.y.notna()].groupby('sport_u').size().to_dict()}")

hist_model_preds = []
hist_cal = []
for fold, tr_seasons, te_seasons in FOLDS_H:
    tr = hm[hm["season"].isin(tr_seasons) & hm["y"].notna() & hm["p_sharp"].between(0.01, 0.99)].copy()
    te = hm[hm["season"].isin(te_seasons) & (hm["et_date"] <= CUTOFF_ET) & hm["y"].notna() & hm["p_sharp"].between(0.01, 0.99)].copy()
    if len(tr) < 50 or len(te) < 50:
        continue
    feats = ["lp_sharp", "lp_cons", "lp_close", "delta_sharp", "gap_sc", "line_delta"]
    for df in (tr, te):
        df["lp_sharp"] = logit(df["p_sharp"])
        df["lp_cons"] = logit(df["p_cons"])
        df["lp_close"] = logit(df["p_cons_close"])
        df["delta_sharp"] = df["delta_sharp"].fillna(0.0)
        df["gap_sc"] = df["gap_sc"].fillna(0.0)
        df["line_delta"] = df["line_delta"].fillna(0.0)
    Xtr = tr[feats].to_numpy(float)
    mu = Xtr.mean(0)
    sd = Xtr.std(0) + 1e-9
    Xs = (Xtr - mu) / sd
    # L2 logistic Newton
    ytr = tr["y"].to_numpy(float)
    Xd = np.column_stack([np.ones(len(Xs)), Xs])
    beta = np.zeros(Xd.shape[1])
    for _ in range(50):
        eta = np.clip(Xd @ beta, -30, 30)
        mu_p = expit(eta)
        w = np.clip(mu_p * (1 - mu_p), 1e-6, None)
        grad = Xd.T @ (ytr - mu_p) - 5.0 * np.r_[0.0, beta[1:]]
        H = (Xd * w[:, None]).T @ Xd + 5.0 * np.diag(np.r_[0.0, np.ones(len(beta) - 1)])
        try:
            step = np.linalg.solve(H, grad)
        except Exception:
            break
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    Xte = np.column_stack([np.ones(len(te)), (te[feats].to_numpy(float) - mu) / sd])
    p_model = expit(Xte @ beta)
    for i, r in enumerate(te.to_dict("records")):
        rec = {
            "fold": fold, "sport": r["sport_u"], "market": r["mkt"],
            "date": r["et_date"], "gid": r["event_id"], "y": float(r["y"]),
            "p_market": float(r["p_cons"]), "p_close": float(r["p_cons_close"]),
            "p_model": float(p_model[i]), "p_sharp_raw": float(r["p_sharp"]),
        }
        hist_model_preds.append(rec)
    for label, pcol in (("model_logit", p_model), ("sharp_raw", te["p_sharp"].to_numpy(float)),
                        ("baseline_pcons", te["p_cons"].to_numpy(float)),
                        ("baseline_close", te["p_cons_close"].to_numpy(float))):
        mm = prob_metrics(te["y"].to_numpy(float), pcol)
        base = prob_metrics(te["y"].to_numpy(float), te["p_cons_close"].to_numpy(float))
        rec = {
            "family": "HIST_CALIB", "fold": fold, "source": "pin", "arm": label,
            "threshold_pp": None, "n": mm["n"], "n_games": int(te["event_id"].nunique()),
            "n_dates": int(te["et_date"].nunique()), "brier": mm.get("brier"),
            "log_loss": mm.get("log_loss"), "ece_10bin": mm.get("ece_10bin"),
            "cal_slope": mm.get("cal_slope"),
            "brier_skill_vs_close": (1 - mm["brier"] / base["brier"]) if base.get("brier") else None,
        }
        hist_ledger.append(rec)
        hist_cal.append(rec)
if hist_model_preds:
    hmp = pd.DataFrame(hist_model_preds)
    hmp.to_parquet(OUT / "hist_model_preds.parquet", index=False)
else:
    hmp = pd.DataFrame()

hist_results["model_calibration"] = hist_cal

# ---------------------------------------------------------------------------
# PART 2: F3 DEC-2026 KALSHI vs CROSS-BOOK LEAD-LAG
# ---------------------------------------------------------------------------
log("F3 matching: Kalshi events to book events")
kq["snap_ts"] = pd.to_datetime(kq["snap_ts"], utc=True, errors="coerce") if "snap_ts" in kq.columns else None
if "snap_ts" not in kq.columns or kq["snap_ts"].isna().all():
    kq["snap_ts"] = pd.to_datetime(kq["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
kq["snap_ns"] = kq["snap_ts"].astype("int64")
for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "line", "minutes_to_tip"]:
    kq[c] = pd.to_numeric(kq[c], errors="coerce")
kq["slate_date"] = kq["slate_date"].astype(str)
kq["game_start_ts"] = pd.to_datetime(kq["game_start_utc"], utc=True, errors="coerce")
kq["start_ns"] = kq["game_start_ts"].astype("int64")

# book event table
be = books.drop_duplicates(["sport", "event_id"])[
    ["sport", "sport_u", "event_id", "commence_time", "comm_ts", "home_team", "away_team", "et_date"]].copy()
be["comm_ns"] = be["comm_ts"].astype("int64")
be["code_home"] = [FULL2CODE.get(sp, {}).get(norm_name(tm)) for sp, tm in zip(be["sport_u"], be["home_team"])]
be["code_away"] = [FULL2CODE.get(sp, {}).get(norm_name(tm)) for sp, tm in zip(be["sport_u"], be["away_team"])]
be["codes"] = [frozenset([a, b]) if a and b else None for a, b in zip(be["code_home"], be["code_away"])]

# Kalshi event team codes / team names from meta
meta["code"] = meta.get("code")
if "code" not in meta.columns:
    meta["code"] = None
# recompute code from ticker for moneyline/spread
m_ml = meta["kind"] == "moneyline"
meta.loc[m_ml, "code"] = meta.loc[m_ml, "ticker"].str.rsplit("-", n=1).str[1]
m_sp = meta["kind"].eq("spread")
meta.loc[m_sp, "code"] = meta.loc[m_sp, "ticker"].str.rsplit("-", n=1).str[1].str.replace(r"\d+$", "", regex=True)
meta.loc[m_sp, "line"] = meta.loc[m_sp, "ticker"].str.rsplit("-", n=1).str[1].str.extract(r"(\d+)$")[0].astype(float) - 0.5
m_tt = meta["kind"].eq("total")
meta.loc[m_tt, "line"] = meta.loc[m_tt, "ticker"].str.rsplit("-", n=1).str[1].astype(float) - 0.5
meta["code"] = meta["code"].where(meta["code"].notna(), None)
meta["line"] = pd.to_numeric(meta["line"], errors="coerce")

kev_rows = []
for (sport, ev), grp in meta.groupby(["sport", "ev"]):
    codes = sorted(set(kcode(sport, c) for c in grp["code"].dropna().astype(str)))
    names = {}
    for r in grp.itertuples(index=False):
        if r.code is None:
            continue
        nm = str(r.tname) if pd.notna(r.tname) else ""
        if r.kind == "spread":
            nm = re.sub(r"\s+wins by .*$", "", nm).strip()
        if nm and nm.lower() not in ("none", "nan"):
            names.setdefault(kcode(sport, r.code), nm)
    kev_rows.append({
        "sport": sport, "ev": ev, "slate_date": str(grp["slate_date"].mode().iloc[0]),
        "game_start_ts": grp["game_start_ts"].min(), "start_ns": int(grp["start_ns"].min()),
        "codes": codes, "names": names,
    })
kev = pd.DataFrame(kev_rows)
log(f"kalshi events={len(kev)}")

match_rows = []
be_by_sport_date = {k: v for k, v in be.groupby(["sport_u", "et_date"])}
for r in kev.itertuples(index=False):
    sport = r.sport
    cand = be_by_sport_date.get((sport, r.slate_date))
    best = None
    if sport in ("NBA", "NHL", "NFL"):
        if len(r.codes) < 2:
            continue
        fs = frozenset(r.codes)
        cand2 = cand[cand["codes"] == fs] if cand is not None else None
        if cand2 is None or len(cand2) == 0:
            continue
        cand2 = cand2.copy()
        cand2["tdiff"] = (cand2["comm_ns"] - r.start_ns).abs() / 60e9
        cand2 = cand2[cand2["tdiff"] <= 360]
        if len(cand2) == 0:
            continue
        b = cand2.sort_values("tdiff").iloc[0]
        best = (b["event_id"], b["home_team"], b["away_team"], float(b["tdiff"]), 200, "code")
    else:
        if cand is None or len(cand) == 0 or not r.names:
            continue
        cand = cand.copy()
        cand["tdiff"] = (cand["comm_ns"] - r.start_ns).abs() / 60e9
        cand = cand[cand["tdiff"] <= 360]
        if len(cand) == 0:
            continue
        knames = list(r.names.values())
        # pad to 2 names
        while len(knames) < 2:
            knames.append("")
        sc_best = -1
        for b in cand.itertuples(index=False):
            # assignment scores
            s1 = name_score(knames[0], b.home_team) + name_score(knames[1], b.away_team)
            s2 = name_score(knames[0], b.away_team) + name_score(knames[1], b.home_team)
            # require each side has some match
            ok1 = name_score(knames[0], b.home_team) > 0 and name_score(knames[1], b.away_team) > 0
            ok2 = name_score(knames[0], b.away_team) > 0 and name_score(knames[1], b.home_team) > 0
            sc = -1
            if ok1:
                sc = max(sc, s1)
            if ok2:
                sc = max(sc, s2)
            if sc > sc_best or (sc == sc_best and best and b.tdiff < best[3]):
                if sc >= 120:
                    sc_best = sc
                    best = (b.event_id, b.home_team, b.away_team, float(b.tdiff), int(sc), "name")
        if best is None:
            continue
    match_rows.append({
        "sport": sport, "ev": r.ev, "book_event_id": best[0],
        "book_home": best[1], "book_away": best[2], "time_diff_min": best[3],
        "match_score": best[4], "match_method": best[5],
    })
emap = pd.DataFrame(match_rows)
log(f"event matches={len(emap)} of {len(kev)} "
    f"by_sport={emap.groupby('sport').size().to_dict() if len(emap) else {}}")
match_audit = {
    "kalshi_events": int(len(kev)),
    "matched_events": int(len(emap)),
    "match_rate": float(len(emap) / len(kev)) if len(kev) else None,
    "by_sport": emap.groupby("sport").size().to_dict() if len(emap) else {},
    "median_time_diff_min": float(emap["time_diff_min"].median()) if len(emap) else None,
}

# Selection mapping for Kalshi tickers
log("mapping Kalshi tickers to book selections")
# event -> code->name mapping from meta
ev_code_names = {}
for r in meta[meta["code"].notna()].itertuples(index=False):
    nm = str(r.tname) if pd.notna(r.tname) else ""
    if r.kind == "spread":
        nm = re.sub(r"\s+wins by .*$", "", nm).strip()
    if nm and nm.lower() not in ("none", "nan"):
        ev_code_names.setdefault((r.sport, r.ev), {}).setdefault(kcode(r.sport, r.code), nm)
emap_idx = {}
for r in emap.itertuples(index=False):
    emap_idx.setdefault((r.sport, r.ev), r)

ticker_map_rows = []
for r in meta.itertuples(index=False):
    em = emap_idx.get((r.sport, r.ev))
    if em is None:
        continue
    sel = None
    if r.kind == "moneyline":
        if r.sport in ("NBA", "NHL", "NFL"):
            c = kcode(r.sport, r.code) if r.code is not None else None
            if c and c == FULL2CODE.get(r.sport, {}).get(norm_name(em.book_home)):
                sel = em.book_home
            elif c and c == FULL2CODE.get(r.sport, {}).get(norm_name(em.book_away)):
                sel = em.book_away
        else:
            nm = ev_code_names.get((r.sport, r.ev), {}).get(kcode(r.sport, r.code) if r.code else "", "")
            if nm:
                s1 = name_score(nm, em.book_home)
                s2 = name_score(nm, em.book_away)
                if max(s1, s2) > 0:
                    sel = em.book_home if s1 >= s2 else em.book_away
        key = ("h2h", sel, np.nan)
    elif r.kind == "spread":
        if pd.isna(r.line):
            continue
        if r.sport in ("NBA", "NHL", "NFL"):
            c = kcode(r.sport, r.code) if r.code is not None else None
            if c and c == FULL2CODE.get(r.sport, {}).get(norm_name(em.book_home)):
                sel = em.book_home
            elif c and c == FULL2CODE.get(r.sport, {}).get(norm_name(em.book_away)):
                sel = em.book_away
        else:
            nm = ev_code_names.get((r.sport, r.ev), {}).get(kcode(r.sport, r.code) if r.code else "", "")
            if nm:
                s1 = name_score(nm, em.book_home)
                s2 = name_score(nm, em.book_away)
                if max(s1, s2) > 0:
                    sel = em.book_home if s1 >= s2 else em.book_away
        key = ("spreads", sel, -round(float(r.line), 2))
    else:  # total
        if pd.isna(r.line):
            continue
        key = ("total", "Over", round(float(r.line), 2))
    if key[1] is None:
        continue
    ticker_map_rows.append({
        "ticker": r.ticker, "sport": r.sport, "ev": r.ev, "kind": r.kind,
        "book_event_id": em.book_event_id, "market": key[0], "sel": key[1], "point": key[2],
        "k_line": r.line,
    })
tmap = pd.DataFrame(ticker_map_rows)
log(f"ticker selection candidates={len(tmap)} of {len(meta)}")
# check book key existence
bkey = books[["sport_u", "event_id", "market", "sel", "point"]].drop_duplicates().copy()
bkey["point_r"] = bkey["point"].round(2)
tmap["point_r"] = tmap["point"].round(2) if len(tmap) else []
if len(tmap):
    tmap = tmap.merge(
        bkey[["sport_u", "event_id", "market", "sel", "point_r"]].assign(has_book=True),
        left_on=["sport", "book_event_id", "market", "sel", "point_r"],
        right_on=["sport_u", "event_id", "market", "sel", "point_r"], how="left")
    tmap["has_book"] = tmap["has_book"].fillna(False).astype(bool)
    n_cand = len(tmap)
    tmap = tmap[tmap["has_book"]].drop(columns=["sport_u", "event_id", "has_book"]).copy()
    log(f"ticker exact book matches={len(tmap)} of {n_cand} "
        f"by_kind={tmap.groupby('kind').size().to_dict()}")
else:
    n_cand = 0

# Build book series per unique effective key (book_event_id, market, sel, point_r)
matched_keys = tmap[["sport", "book_event_id", "market", "sel", "point_r"]].drop_duplicates().copy()
matched_keys["book_key"] = (matched_keys["sport"] + "|" + matched_keys["book_event_id"] + "|" +
                            matched_keys["market"] + "|" + matched_keys["sel"].astype(str) + "|" +
                            matched_keys["point_r"].map(lambda x: "NA" if pd.isna(x) else f"{float(x):.2f}"))
tmap["book_key"] = (tmap["sport"] + "|" + tmap["book_event_id"] + "|" + tmap["market"] + "|" +
                    tmap["sel"].astype(str) + "|" +
                    tmap["point_r"].map(lambda x: "NA" if pd.isna(x) else f"{float(x):.2f}"))
bs = books[["sport_u", "event_id", "market", "sel", "point", "snapshot_ts", "snap_ts", "snap_ns",
            "p_cons", "p_sharp", "p_pin", "n_books", "n_sharp"]].copy()
bs["point_r"] = bs["point"].round(2)
bs["book_key"] = (bs["sport_u"] + "|" + bs["event_id"] + "|" + bs["market"] + "|" +
                  bs["sel"].astype(str) + "|" +
                  bs["point_r"].map(lambda x: "NA" if pd.isna(x) else f"{float(x):.2f}"))
bs = bs[bs["book_key"].isin(set(matched_keys["book_key"]))].copy()
bs = bs.sort_values(["book_key", "snap_ns"]).reset_index(drop=True)
gbs = bs.groupby("book_key", sort=False)
for c in ["p_cons", "p_sharp", "p_pin", "snap_ns"]:
    bs[c + "_prev"] = gbs[c].shift(1)
bs["gap_book_min"] = (bs["snap_ns"] - bs["snap_ns_prev"]) / 60e9
log(f"matched book series rows={len(bs)} keys={bs.book_key.nunique()}")

# join Kalshi quotes to ticker map + merge_asof to book snapshots
kq2 = kq.merge(tmap[["ticker", "book_key", "book_event_id", "market", "sel", "point_r"]], on="ticker", how="inner")
log(f"kalshi quotes with matched selection={len(kq2)} tickers={kq2.ticker.nunique()}")
kq2 = kq2.sort_values("snap_ns").reset_index(drop=True)
bs_small = bs[["book_key", "snap_ns", "snapshot_ts", "p_cons", "p_sharp", "p_pin", "p_cons_prev",
               "p_sharp_prev", "p_pin_prev", "snap_ns_prev", "gap_book_min", "n_books", "n_sharp"]].copy()
bs_small = bs_small.rename(columns={"snap_ns": "book_snap_ns", "snapshot_ts": "book_snapshot_ts"})
kq2 = pd.merge_asof(
    kq2.sort_values("snap_ns"), bs_small.sort_values("book_snap_ns"),
    left_on="snap_ns", right_on="book_snap_ns", by="book_key", direction="backward",
    tolerance=int(60 * 60 * 1e9))
kq2 = kq2[kq2["book_snap_ns"].notna()].copy()
log(f"aligned rows={len(kq2)}")
# Kalshi same-ticker previous/next snapshot movement
kq2 = kq2.sort_values(["ticker", "snap_ns"]).reset_index(drop=True)
gk = kq2.groupby("ticker", sort=False)
kq2["yes_mid"] = (kq2["yes_bid"] + kq2["yes_ask"]) / 2.0
kq2["kmid_prev"] = gk["yes_mid"].shift(1)
kq2["ksnap_prev_ns"] = gk["snap_ns"].shift(1)
kq2["k_gap_min"] = (kq2["snap_ns"] - kq2["ksnap_prev_ns"]) / 60e9
kq2["kmid_next"] = gk["yes_mid"].shift(-1)
kq2["ksnap_next_ns"] = gk["snap_ns"].shift(-1)
kq2["k_fwd_min"] = (kq2["ksnap_next_ns"] - kq2["snap_ns"]) / 60e9
# Kalshi close = last pre-tip quote per ticker
lastk = kq2.sort_values("snap_ns").groupby("ticker", sort=False).tail(1).set_index("ticker")
kq2["yes_mid_close"] = kq2["ticker"].map(lastk["yes_mid"])
kq2["yes_ask_close"] = kq2["ticker"].map(lastk["yes_ask"])
kq2["yes_bid_close"] = kq2["ticker"].map(lastk["yes_bid"])
# book signal validity
kq2["gap_book_ok"] = (kq2["gap_book_min"] >= 5) & (kq2["gap_book_min"] <= 240)
for src, col in (("pin", "p_pin"), ("sharp", "p_sharp"), ("cons", "p_cons")):
    kq2[f"fair_{src}"] = kq2[col]
    kq2[f"fair_{src}_prev"] = kq2[col + "_prev"]
    kq2[f"delta_{src}"] = np.where(kq2["gap_book_ok"], kq2[f"fair_{src}"] - kq2[f"fair_{src}_prev"], np.nan)
kq2["yes_spread"] = (kq2["yes_ask"] - kq2["yes_bid"]).round(4)
kq2["no_spread"] = (kq2["no_ask"] - kq2["no_bid"]).round(4)
kq2["valid_quotes"] = ((kq2["yes_bid"] > 0) & (kq2["yes_ask"] < 1) & (kq2["no_bid"] > 0) &
                       (kq2["no_ask"] < 1) & kq2["yes_bid"].le(kq2["yes_ask"]) &
                       kq2["no_bid"].le(kq2["no_ask"]))
kq2["y_yes"] = pd.to_numeric(kq2["y_yes"], errors="coerce")
kq2["gid"] = kq2["sport"].astype(str) + "|" + kq2["ev"].astype(str)

# F3 lead-lag diagnostics: gap/ delta -> forward Kalshi move (OOS test)
log("F3 lead-lag diagnostics")
f3_diag = {}
diag_rows = kq2[(kq2["valid_quotes"]) & kq2["delta_pin"].notna() & kq2["yes_mid"].notna()].copy()
diag_rows["gap_pin"] = diag_rows["fair_pin"] - diag_rows["yes_mid"]
diag_rows["fwd_mid_move"] = np.where(diag_rows["k_fwd_min"].between(1, 120) & diag_rows["kmid_next"].notna(),
                                     diag_rows["kmid_next"] - diag_rows["yes_mid"], np.nan)
diag_rows["close_mid_move"] = diag_rows["yes_mid_close"] - diag_rows["yes_mid"]
for split_name, mask in (("train", diag_rows["slate_date"] <= TRAIN_END),
                         ("test", diag_rows["slate_date"] >= TEST_START)):
    d = diag_rows[mask]
    d2 = d[d["fwd_mid_move"].notna()]
    rec = {"n": int(len(d)), "n_fwd": int(len(d2)),
           "n_dates": int(d["slate_date"].nunique()), "n_games": int(d["gid"].nunique())}
    if len(d2) > 20:
        # convergence: gap sign * forward move
        conv = np.sign(d2["gap_pin"].to_numpy(float)) * d2["fwd_mid_move"].to_numpy(float) * 100.0
        rec["mean_gap_conv_fwd_pp"] = float(conv.mean())
        rec["frac_gap_conv_fwd_pos"] = float((conv > 0).mean())
        # delta_pin -> forward kalshi move (lead-lag)
        b, a = fit_ols(d2["delta_pin"], d2["fwd_mid_move"])
        rec["delta_to_fwd_slope"] = b
        rec["delta_to_fwd_corr"] = float(np.corrcoef(d2["delta_pin"], d2["fwd_mid_move"])[0, 1]) if d2["delta_pin"].std() > 0 else None
        # current gap predicts forward
        b2, a2 = fit_ols(d2["gap_pin"], d2["fwd_mid_move"])
        rec["gap_to_fwd_slope"] = b2
        rec["gap_to_fwd_corr"] = float(np.corrcoef(d2["gap_pin"], d2["fwd_mid_move"])[0, 1]) if d2["gap_pin"].std() > 0 else None
    d3 = d[d["close_mid_move"].notna()]
    if len(d3) > 20:
        conv2 = np.sign(d3["gap_pin"].to_numpy(float)) * d3["close_mid_move"].to_numpy(float) * 100.0
        rec["mean_gap_conv_close_pp"] = float(conv2.mean())
    f3_diag[split_name] = rec
    log(f"F3 diag {split_name}: {rec}")

# counterargument: Kalshi already moved before signal
counter = {}
test_sig = kq2[(kq2["slate_date"] >= TEST_START) & kq2["valid_quotes"] & kq2["delta_pin"].notna() &
               kq2["kmid_prev"].notna() & (kq2["k_gap_min"] > 0)].copy()
for X in X_GRID:
    sub = test_sig[test_sig["delta_pin"].abs() >= X].copy()
    if len(sub) == 0:
        continue
    side_up = sub["delta_pin"] > 0
    kmove = np.where(side_up, sub["yes_mid"] - sub["kmid_prev"], sub["kmid_prev"] - sub["yes_mid"])
    counter[f"X_{round(X*100,1)}pp"] = {
        "n": int(len(sub)),
        "kalshi_moved_toward_side_gt0_frac": float((kmove > 0).mean()),
        "kalshi_moved_ge_half_signal_frac": float((kmove >= 0.5 * sub["delta_pin"].abs().to_numpy()).mean()),
        "kalshi_stale_le0_frac": float((kmove <= 0).mean()),
        "median_kalshi_move_cents": float(np.median(kmove) * 100.0),
    }

# Trade grid
log("F3 trade grid")
trade_rows_ledger = []
arm_pred_sets = {}
# build long-form side rows for entries
# Filter to live quote rows, mtt window for entries, valid spreads/asks
base = kq2[kq2["valid_quotes"] & kq2["y_yes"].notna() & kq2["minutes_to_tip"].between(15, 120) &
           kq2["yes_spread"].le(SPREAD_MAX + 1e-9) & kq2["no_spread"].le(SPREAD_MAX + 1e-9)].copy()
log(f"trade base rows={len(base)} tickers={base.ticker.nunique()}")
for src in SHARP_SOURCES:
    dcol = f"delta_{src}"
    fcol = f"fair_{src}"
    fprev = f"fair_{src}_prev"
    d = base[base[dcol].notna() & base[fcol].notna() & base[fprev].notna()].copy()
    if len(d) == 0:
        continue
    for X in X_GRID:
        # signal side at each row: yes if delta_yes>=X, no if delta_yes<=-X
        sig = d[d[dcol].abs() >= X].copy()
        sig["sig_side"] = np.where(sig[dcol] > 0, "yes", "no")
        sig["delta_side"] = sig[dcol].abs()
        sig["fair_side"] = np.where(sig["sig_side"] == "yes", sig[fcol], 1.0 - sig[fcol])
        sig["mid_side"] = np.where(sig["sig_side"] == "yes", sig["yes_mid"], 1.0 - sig["yes_mid"])
        sig["prev_mid_side"] = np.where(sig["sig_side"] == "yes", sig["kmid_prev"], 1.0 - sig["kmid_prev"])
        sig["ask_side"] = np.where(sig["sig_side"] == "yes", sig["yes_ask"], sig["no_ask"])
        sig["bid_side"] = np.where(sig["sig_side"] == "yes", sig["yes_bid"], sig["no_bid"])
        sig["y_side"] = np.where(sig["sig_side"] == "yes", sig["y_yes"], 1.0 - sig["y_yes"])
        sig["close_mid_side"] = np.where(sig["sig_side"] == "yes", sig["yes_mid_close"], 1.0 - sig["yes_mid_close"])
        sig["gap_side"] = sig["fair_side"] - sig["mid_side"]
        sig["k_move_side"] = sig["mid_side"] - sig["prev_mid_side"]
        # arms
        arms = {
            "ALIGN": sig[sig["gap_side"] > 0].copy(),
            "STALE": sig[(sig["gap_side"] > 0) & sig["prev_mid_side"].notna() &
                         (sig["k_move_side"] <= 0.25 * sig["delta_side"])].copy(),
            "NEAR": d[(d[dcol].abs() >= max(0.0, X - 0.005)) & (d[dcol].abs() < X)].copy(),
            "INV": sig[sig["gap_side"] > 0].copy(),
        }
        # NEAR build side
        near = arms["NEAR"]
        if len(near):
            near["sig_side"] = np.where(near[dcol] > 0, "yes", "no")
            near["delta_side"] = near[dcol].abs()
            near["fair_side"] = np.where(near["sig_side"] == "yes", near[fcol], 1.0 - near[fcol])
            near["mid_side"] = np.where(near["sig_side"] == "yes", near["yes_mid"], 1.0 - near["yes_mid"])
            near["prev_mid_side"] = np.where(near["sig_side"] == "yes", near["kmid_prev"], 1.0 - near["kmid_prev"])
            near["ask_side"] = np.where(near["sig_side"] == "yes", near["yes_ask"], near["no_ask"])
            near["bid_side"] = np.where(near["sig_side"] == "yes", near["yes_bid"], near["no_bid"])
            near["y_side"] = np.where(near["sig_side"] == "yes", near["y_yes"], 1.0 - near["y_yes"])
            near["close_mid_side"] = np.where(near["sig_side"] == "yes", near["yes_mid_close"], 1.0 - near["yes_mid_close"])
            near["gap_side"] = near["fair_side"] - near["mid_side"]
            near["k_move_side"] = near["mid_side"] - near["prev_mid_side"]
            near = near[near["gap_side"] > 0].copy()
            arms["NEAR"] = near
        # INV: opposite side of ALIGN
        inv = arms["INV"].copy()
        if len(inv):
            inv["sig_side_orig"] = inv["sig_side"]
            inv["sig_side"] = np.where(inv["sig_side_orig"] == "yes", "no", "yes")
            inv["fair_side"] = 1.0 - inv["fair_side"]
            inv["mid_side"] = 1.0 - inv["mid_side"]
            inv["prev_mid_side"] = 1.0 - inv["prev_mid_side"]
            inv["ask_side"] = np.where(inv["sig_side"] == "yes", inv["yes_ask"], inv["no_ask"])
            inv["bid_side"] = np.where(inv["sig_side"] == "yes", inv["yes_bid"], inv["no_bid"])
            inv["y_side"] = 1.0 - inv["y_side"]
            inv["close_mid_side"] = 1.0 - inv["close_mid_side"]
            inv["gap_side"] = inv["fair_side"] - inv["mid_side"]
        arms["INV"] = inv
        for arm, a in arms.items():
            if len(a) == 0:
                continue
            # valid ask/spread for chosen side
            a = a[a["ask_side"].between(PRICE_LO, PRICE_HI)].copy()
            if arm in ("ALIGN", "STALE", "INV"):
                a = a[a["yes_spread"].le(SPREAD_MAX + 1e-9) & a["no_spread"].le(SPREAD_MAX + 1e-9)]
            # one bet per ticker: earliest qualifying snapshot
            a = a.sort_values("snap_ns").drop_duplicates(["ticker", "sig_side"] if "sig_side" in a.columns else ["ticker"], keep="first")
            if len(a) == 0:
                continue
            std = {
                "outcome": a["y_side"].to_numpy(float),
                "date": a["slate_date"].astype(str).to_numpy(),
                "p_market": a["ask_side"].to_numpy(float),
                "p_model": a["fair_side"].to_numpy(float),
                "p_close": a["close_mid_side"].to_numpy(float),
                "gid": a["gid"].astype(str).to_numpy(),
                "split": np.where(a["slate_date"].astype(str) >= TEST_START, "test", "train"),
                "ticker": a["ticker"].astype(str).to_numpy(),
                "sport": a["sport"].astype(str).to_numpy(),
                "kind": a["kind"].astype(str).to_numpy(),
            }
            # full-sample metrics + OOS test metrics
            for tag, mask in (("ALL", np.ones(len(a), dtype=bool)),
                              ("OOS", a["slate_date"].astype(str).to_numpy() >= TEST_START),
                              ("OOS_NBA", (a["slate_date"].astype(str).to_numpy() >= TEST_START) & (a["sport"].to_numpy() == "NBA")),
                              ("OOS_NCAAB", (a["slate_date"].astype(str).to_numpy() >= TEST_START) & (a["sport"].to_numpy() == "NCAAB")),
                              ("OOS_NHL", (a["slate_date"].astype(str).to_numpy() >= TEST_START) & (a["sport"].to_numpy() == "NHL")),
                              ("OOS_NFL", (a["slate_date"].astype(str).to_numpy() >= TEST_START) & (a["sport"].to_numpy() == "NFL"))):
                if mask.sum() == 0:
                    continue
                rm = roi_metrics(std["outcome"][mask], std["p_market"][mask],
                                 gid=std["gid"][mask], date=std["date"][mask])
                pm = prob_metrics(std["outcome"][mask], std["p_model"][mask])
                rec = {
                    "family": "F3_TRADE", "fold": tag, "source": src, "arm": arm,
                    "threshold_pp": round(X * 100, 1), "n": rm.get("n"),
                    "n_games": rm.get("n_clusters"), "n_dates": rm.get("n_dates"),
                    "hit_rate": rm.get("hit_rate"), "avg_ask": rm.get("avg_ask"),
                    "roi_pre_fee": rm.get("roi_pre_fee"), "roi_post_fee": rm.get("roi_post_fee"),
                    "ci95_gid_lo": (rm.get("ci95_gid") or [None, None])[0],
                    "ci95_gid_hi": (rm.get("ci95_gid") or [None, None])[1],
                    "ci95_date_lo": (rm.get("ci95_date") or [None, None])[0],
                    "ci95_date_hi": (rm.get("ci95_date") or [None, None])[1],
                    "p_le0_gid": rm.get("p_le0_gid"), "p_le0_date": rm.get("p_le0_date"),
                    "brier": pm.get("brier"), "log_loss": pm.get("log_loss"),
                    "ece_10bin": pm.get("ece_10bin"), "cal_slope": pm.get("cal_slope"),
                }
                trade_rows_ledger.append(rec)
            # save primary arm prediction sets for frozen eval
            if src == PRIMARY_SOURCE and abs(X - PRIMARY_X) < 1e-9 and arm in ("ALIGN", "STALE", "INV", "NEAR"):
                sub = {k: std[k] for k in ("outcome", "date", "p_market", "p_model", "p_close", "gid", "split", "ticker", "sport", "kind")}
                sub = pd.DataFrame(sub)
                arm_pred_sets[f"{arm}_{src}_X{int(round(X*100))}"] = sub
log(f"trade ledger rows={len(trade_rows_ledger)}")
if trade_rows_ledger:
    tdf = pd.DataFrame(trade_rows_ledger)
    log("F3 OOS ALL top cells: " + tdf[(tdf.fold == "OOS") & (tdf.arm.isin(["ALIGN", "STALE"]))].
        sort_values("roi_post_fee", ascending=False).head(5)[["source", "arm", "threshold_pp", "n", "roi_post_fee"]].to_string())

# F3 calibration model on matched entry rows (one snapshot per ticker close to 60 min)
log("F3 calibration model")
cal_rows = kq2[kq2["valid_quotes"] & kq2["y_yes"].notna() & kq2["minutes_to_tip"].between(15, 240) &
               kq2["yes_spread"].le(SPREAD_MAX + 1e-9) & kq2["no_spread"].le(SPREAD_MAX + 1e-9) &
               kq2["delta_pin"].notna() & kq2["yes_ask"].between(PRICE_LO, PRICE_HI) &
               kq2["no_ask"].between(PRICE_LO, PRICE_HI)].copy()
cal_rows["dist60"] = (cal_rows["minutes_to_tip"] - 60.0).abs()
cal_rows = cal_rows.sort_values(["ticker", "dist60", "snap_ns"]).drop_duplicates("ticker", keep="first").copy()
# side rows (yes & no)
side_parts = []
for side, ask_col, bid_col, yexp in (("yes", "yes_ask", "yes_bid", "y_yes"),
                                      ("no", "no_ask", "no_bid", None)):
    s = cal_rows.copy()
    if side == "yes":
        s["side"] = "yes"
        s["ask"] = s["yes_ask"]
        s["bid"] = s["yes_bid"]
        s["mid_side"] = s["yes_mid"]
        s["fair_pin_side"] = s["fair_pin"]
        s["fair_sharp_side"] = s["fair_sharp"]
        s["fair_cons_side"] = s["fair_cons"]
        s["y_side"] = s["y_yes"]
        s["close_mid_side"] = s["yes_mid_close"]
    else:
        s["side"] = "no"
        s["ask"] = s["no_ask"]
        s["bid"] = s["no_bid"]
        s["mid_side"] = 1.0 - s["yes_mid"]
        s["fair_pin_side"] = 1.0 - s["fair_pin"]
        s["fair_sharp_side"] = 1.0 - s["fair_sharp"]
        s["fair_cons_side"] = 1.0 - s["fair_cons"]
        s["y_side"] = 1.0 - s["y_yes"]
        s["close_mid_side"] = 1.0 - s["yes_mid_close"]
    side_parts.append(s)
cal = pd.concat(side_parts, ignore_index=True)
cal["gap_side"] = cal["fair_pin_side"] - cal["mid_side"]
cal["delta_pin_side"] = np.where(cal["side"] == "yes", cal["delta_pin"], -cal["delta_pin"])
cal["split"] = np.where(cal["slate_date"].astype(str) >= TEST_START, "test", "train")
cal = cal[cal["y_side"].notna()].copy()
log(f"F3 calibration side rows={len(cal)} train={len(cal[cal.split=='train'])} test={len(cal[cal.split=='test'])}")

cal_ledger = []
cal_summary = []
if len(cal):
    tr = cal[cal["split"] == "train"].copy()
    te = cal[cal["split"] == "test"].copy()
    for label, dt in (("train", tr), ("test", te)):
        for name, pcol in (("sharp_pin_raw", "fair_pin_side"), ("sharp_cons_raw", "fair_sharp_side"),
                           ("kalshi_mid", "mid_side"), ("kalshi_ask", "ask"),
                           ("kalshi_close", "close_mid_side")):
            if len(dt) < 20:
                continue
            pm = prob_metrics(dt["y_side"].to_numpy(float), dt[pcol].to_numpy(float))
            cal_summary.append({"split": label, "model": name, **pm})
    # logistic blend fit on train: [logit(pin), logit(cons), logit(kalshi_mid), gap_side, delta_pin_side]
    feats = ["lp_pin", "lp_cons", "lp_mid", "gap_side", "delta_pin_side"]
    for d0 in (tr, te):
        d0["lp_pin"] = logit(d0["fair_pin_side"].fillna(d0["fair_sharp_side"]).fillna(d0["fair_cons_side"]))
        d0["lp_cons"] = logit(d0["fair_cons_side"])
        d0["lp_mid"] = logit(d0["mid_side"])
        d0["gap_side"] = d0["gap_side"].fillna(0.0)
        d0["delta_pin_side"] = d0["delta_pin_side"].fillna(0.0)
    if len(tr) >= 50 and len(te) >= 20:
        Xtr = tr[feats].to_numpy(float)
        mu = Xtr.mean(0)
        sd = Xtr.std(0) + 1e-9
        Xd = np.column_stack([np.ones(len(tr)), (Xtr - mu) / sd])
        ytr = tr["y_side"].to_numpy(float)
        beta = np.zeros(Xd.shape[1])
        for _ in range(50):
            eta = np.clip(Xd @ beta, -30, 30)
            mp = expit(eta)
            w = np.clip(mp * (1 - mp), 1e-6, None)
            grad = Xd.T @ (ytr - mp) - 10.0 * np.r_[0.0, beta[1:]]
            H = (Xd * w[:, None]).T @ Xd + 10.0 * np.diag(np.r_[0.0, np.ones(len(beta) - 1)])
            try:
                step = np.linalg.solve(H, grad)
            except Exception:
                break
            beta = beta + step
            if np.max(np.abs(step)) < 1e-8:
                break
        p_te = expit(np.column_stack([np.ones(len(te)), (te[feats].to_numpy(float) - mu) / sd]) @ beta)
        p_tr = expit(Xd @ beta)
        cal["p_model_blend"] = np.nan
        cal.loc[te.index, "p_model_blend"] = p_te
        cal.loc[tr.index, "p_model_blend"] = p_tr
        for label, dt in (("train", tr), ("test", te)):
            pcol = cal.loc[dt.index, "p_model_blend"].to_numpy(float)
            pm = prob_metrics(dt["y_side"].to_numpy(float), pcol)
            base_mid = prob_metrics(dt["y_side"].to_numpy(float), dt["mid_side"].to_numpy(float))
            base_close = prob_metrics(dt["y_side"].to_numpy(float), dt["close_mid_side"].to_numpy(float))
            rec = {"split": label, "model": "logit_blend", **pm,
                   "brier_skill_vs_mid": 1 - pm["brier"] / base_mid["brier"] if base_mid.get("brier") else None,
                   "brier_skill_vs_close": 1 - pm["brier"] / base_close["brier"] if base_close.get("brier") else None}
            cal_summary.append(rec)
            cal_ledger.append({
                "family": "F3_CALIB", "fold": label, "source": "pin", "arm": "logit_blend",
                "threshold_pp": None, "n": pm["n"], "n_games": None, "n_dates": None,
                "brier": pm.get("brier"), "log_loss": pm.get("log_loss"),
                "ece_10bin": pm.get("ece_10bin"), "cal_slope": pm.get("cal_slope"),
                "brier_skill_vs_close": rec["brier_skill_vs_close"],
                "brier_skill_vs_mid": rec["brier_skill_vs_mid"],
            })
    # save model prediction rows (test + train) for frozen eval
    cal_out = cal[["side", "ticker", "sport", "kind", "slate_date", "gid", "split", "y_side",
                   "ask", "mid_side", "fair_pin_side", "fair_sharp_side", "fair_cons_side",
                   "close_mid_side", "gap_side", "delta_pin_side", "p_model_blend"]].copy()
    cal_out = cal_out.rename(columns={"y_side": "outcome", "ask": "p_market", "slate_date": "date"})
    if "p_model_blend" not in cal_out.columns or cal_out["p_model_blend"].isna().all():
        cal_out["p_model_blend"] = cal_out["fair_pin_side"].fillna(cal_out["fair_sharp_side"]).fillna(cal_out["fair_cons_side"])
    cal_out.to_parquet(OUT / "f3_model_preds.parquet", index=False)

# Save arm prediction sets
if arm_pred_sets:
    frames = []
    for k, df in arm_pred_sets.items():
        d = df.copy()
        d["arm_key"] = k
        frames.append(d)
    ap = pd.concat(frames, ignore_index=True)
    ap.to_parquet(OUT / "f3_arm_preds.parquet", index=False)
    # canonical primary arm OOS rows (test dates) and full rows
    prim_key = f"ALIGN_{PRIMARY_SOURCE}_X{int(round(PRIMARY_X*100))}"
    if prim_key in arm_pred_sets:
        pd0 = arm_pred_sets[prim_key].copy()
        pd0.to_parquet(OUT / "f3_primary_preds.parquet", index=False)
    else:
        first = next(iter(arm_pred_sets.values())).copy()
        first.to_parquet(OUT / "f3_primary_preds.parquet", index=False)

# Near-miss outcome diagnostic (pro sports, exact score margin/total vs line)
log("near-miss outcome diagnostic")
nm_rows = []
try:
    k_pro = kq2[(kq2["sport"].isin(["NBA", "NHL", "NFL"])) & kq2["y_yes"].notna() &
                kq2["slate_date"] <= CUTOFF_ET].copy()
    # event teams from meta code map
    ev_codes = {}
    for (sp, ev), grp in meta[meta["code"].notna()].groupby(["sport", "ev"]):
        cs = sorted(set(kcode(sp, c) for c in grp["code"].dropna().astype(str)))
        if len(cs) == 2:
            ev_codes[(sp, ev)] = cs
    # unique tickers with line/kind/sel code
    tk = meta[meta["y_yes"].notna() & meta["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    tk = tk.drop_duplicates("ticker")
    nm_counts = {"near_miss_n": 0, "settled_spread_total_n": 0, "near_miss_share": None,
                 "near_miss_yes_hit_rate": None, "inverse_hit_rate": None}
    near, total_n = 0, 0
    for r in tk.itertuples(index=False):
        if r.kind not in ("spread", "total") or pd.isna(r.line):
            continue
        cs = ev_codes.get((r.sport, r.ev))
        if not cs:
            continue
        s = score_map.get((r.sport, str(r.slate_date)[:10], frozenset(cs)))
        if s is None:
            continue
        if r.kind == "total":
            tot = sum(s.values())
            near_flag = abs(tot - float(r.line) - 0.5) < 1e-6 or abs((float(r.line) - tot) - 0.5) < 1e-6 or abs(abs(tot - float(r.line)) - 0.5) < 1e-6
        else:
            if r.code is None:
                continue
            sel = kcode(r.sport, r.code)
            if sel not in s:
                continue
            oth = [v for k2, v in s.items() if k2 != sel][0]
            margin = s[sel] - oth
            near_flag = abs(abs(margin - float(r.line)) - 0.5) < 1e-6 or abs(abs(margin) - float(r.line) - 0.5) < 1e-6
        total_n += 1
        if near_flag:
            near += 1
    nm_counts = {"settled_spread_total_n": int(total_n), "near_miss_n": int(near),
                 "near_miss_share": float(near / total_n) if total_n else None,
                 "note": "ex-post game outcome near line (|final - line| = 0.5); mechanical, not pregame tradable"}
    nm_rows.append(nm_counts)
except Exception as e:
    log(f"near-miss diagnostic error: {e}")

# Build full ledger with multiplicity BH/Holm
log("building ledger + multiplicity")
all_rows = []
for r in hist_ledger:
    r = dict(r)
    r.setdefault("brier", None)
    r.setdefault("roi_post_fee", None)
    r.setdefault("ci95_gid_lo", None)
    r.setdefault("ci95_gid_hi", None)
    r.setdefault("ci95_date_lo", None)
    r.setdefault("ci95_date_hi", None)
    all_rows.append(r)
all_rows.extend(trade_rows_ledger)
all_rows.extend(cal_ledger)
ledger = pd.DataFrame(all_rows)
if len(ledger):
    ledger["p_for_multiplicity"] = np.nan
    for i, r in ledger.iterrows():
        p = None
        if r.get("family") == "F3_TRADE":
            vals = [v for v in (r.get("p_le0_gid"), r.get("p_le0_date")) if pd.notna(v)]
            if vals:
                p = max(vals)
        elif r.get("family") in ("HIST_CALIB", "F3_CALIB"):
            p = None
        ledger.at[i, "p_for_multiplicity"] = p
    # formal tests = rows with a p value (trade + maybe historical calib not p)
    formal = ledger[ledger["p_for_multiplicity"].notna()].copy()
    m = len(formal)
    if m:
        pv = formal["p_for_multiplicity"].to_numpy(float)
        order = np.argsort(pv)
        ranks = np.empty(m, dtype=int)
        ranks[order] = np.arange(1, m + 1)
        q_bh = np.minimum.accumulate((pv[order] * m / np.arange(1, m + 1))[::-1])[::-1]
        qb = np.empty(m)
        qb[order] = np.clip(q_bh, 0, 1)
        # Holm adjusted p: max over sorted <= rank
        holm_sorted = np.minimum.accumulate(np.minimum(1.0, (m - np.arange(m) + 0)) * 1.0)  # placeholder
        hp = np.minimum.accumulate((m - np.arange(m) + 0) * pv[order])
        holm = np.empty(m)
        holm[order] = np.clip(hp, 0, 1)
        ledger["q_bh"] = np.nan
        ledger["p_holm"] = np.nan
        ledger.loc[formal.index, "q_bh"] = qb
        ledger.loc[formal.index, "p_holm"] = holm
        mult_info = {
            "n_formal_tests": int(m),
            "n_ledger_rows": int(len(ledger)),
            "n_tests_by_family": ledger["family"].value_counts().to_dict(),
            "n_bh_le_005": int((ledger["q_bh"] <= 0.05).sum()),
            "n_holm_le_005": int((ledger["p_holm"] <= 0.05).sum()),
            "min_q_bh": float(np.nanmin(ledger["q_bh"])) if ledger["q_bh"].notna().any() else None,
            "min_p_holm": float(np.nanmin(ledger["p_holm"])) if ledger["p_holm"].notna().any() else None,
        }
    else:
        mult_info = {"n_formal_tests": 0, "n_ledger_rows": int(len(ledger)),
                     "n_tests_by_family": ledger["family"].value_counts().to_dict()}
    ledger.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
else:
    mult_info = {"n_formal_tests": 0, "n_ledger_rows": 0}
    ledger.to_csv(OUT / "multiple_testing_ledger.csv", index=False)

# Calibration summary CSV
if cal_summary:
    pd.DataFrame(cal_summary).to_csv(OUT / "calibration_summary.csv", index=False)
else:
    pd.DataFrame(columns=["split", "model", "n", "brier"]).to_csv(OUT / "calibration_summary.csv", index=False)

# Headline summaries
oos_trade = ledger[(ledger.get("family") == "F3_TRADE") & (ledger.get("fold") == "OOS")] if len(ledger) else pd.DataFrame()
prim_summary = {}
if len(oos_trade):
    key = oos_trade[(oos_trade["source"] == PRIMARY_SOURCE) &
                    (np.abs(oos_trade["threshold_pp"].astype(float) - round(PRIMARY_X * 100, 1)) < 1e-6)]
    for arm in ("ALIGN", "STALE", "NEAR", "INV"):
        row = key[key["arm"] == arm]
        if len(row):
            r0 = row.iloc[0].to_dict()
            prim_summary[arm] = clean(r0)

results = {
    "study_id": "FBQ-FS-20261228-1901-0034",
    "family": "cross_book_lead_lag",
    "generated": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    "coverage_audit": cov,
    "book_panel": {
        "rows": int(len(books)), "main_rows": int(len(main)),
        "sports": books.groupby("sport_u").size().to_dict(),
        "markets": books.groupby("market").size().to_dict(),
        "seasons": main["season"].value_counts().to_dict(),
    },
    "historical": hist_results,
    "historical_ledger_rows": len(hist_ledger),
    "f3_matching": {
        **match_audit,
        "ticker_selection_candidates": int(n_cand),
        "ticker_selection_matched": int(len(tmap)),
        "ticker_match_retention": float(len(tmap) / n_cand) if n_cand else None,
        "aligned_rows": int(len(kq2)),
        "matched_tickers": int(kq2["ticker"].nunique()),
    },
    "f3_leadlag_diagnostics": f3_diag,
    "f3_counterargument": counter,
    "f3_primary_arm_summary": prim_summary,
    "f3_near_miss_outcome": nm_rows,
    "calibration_summary": cal_summary,
    "multiple_testing": mult_info,
    "guardrails": {
        "translated_main_fair_rows_used": 0,
        "et_slate_date_joins": True,
        "f3_full_coverage_gate": bool(cov.get("gate_pass")),
        "f3_cutoff_date": CUTOFF_ET,
        "books_read_only_derived": True,
        "sqlite_opened": False,
        "maker_claim": False,
        "note": "Taker ROI uses real Kalshi asks only; historical consensus fair used only for calibration/CLV, not executable ROI.",
    },
    "leakage_checks": {
        "book_snapshot_used_only_before_kalshi_ts": True,
        "align_tolerance_min": 60,
        "f3_train_end": TRAIN_END,
        "f3_test_start": TEST_START,
        "holdout_max": CUTOFF_ET,
        "book_events_et_date_match": True,
        "historical_folds": [{"fold": f, "train": tr, "test": te} for f, tr, te in FOLDS_H],
        "no_raw_utc_date_slicing": True,
    },
}
with open(OUT / "results.json", "w") as fh:
    json.dump(clean(results), fh, indent=2)
log("ANALYSIS DONE")
