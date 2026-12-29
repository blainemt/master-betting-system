#!/usr/bin/env python3
"""FBQ-634: V-402a NFL Script Pair: Heavy-Favorite RB1 Rushing-Yds YES +
Underdog/Lopsided-Script Opposing QB/RB Mirror Pair vs Kalshi RFQ.

Research only. Read-only inputs. Zero live wiring, zero bets/APIs, zero
credential reads, zero SQLite writes. Writes only under
research/freebuff_runs/.

Hypotheses
----------
(a) FA4V_RB1_YES_OPP_RB1_NO:
    Favorite-team RB1 Rush-Yds YES + Opposing (underdog) RB1 Rush-Yds NO
    (clock-kill vs abandoned run script).
(b) WIND15_QB_NO_RB1_YES:
    High-Wind (>=15 mph) QB Pass-Yds NO + same-team RB1 Rush-Yds YES
    (wind suppresses the pass, offense leans on RB1 run).

Data / constraints (audited in the JSON)
----------------------------------------
- Historical real-vig book rows in fs_nfl_contracts_features_clean.parquet
  cover 2023-2025 (2020-2022 prop market closes absent locally); only
  player_reception_yds / player_receptions / player_rush_yds have book rows.
  Historical player_pass_yds real-vig quotes are absent (only 287 Kalshi
  2026 rows). Historical Kalshi mid for NFL player props is absent. Hence
  the strict dual-baseline F1/F2 gate (B1_market_close AND Kalshi mid) is
  structurally unavailable; pair (b) historical evaluation uses a causal
  prior-passing-yards strawman baseline for the QB leg, explicitly labelled
  NOT B1_market_close/Kalshi mid.
- F3 Dec-2026 real Kalshi asks: derived kalshi_2026 player props cover
  16 week-16 games / 5 ET dates (Dec 24-28); quote_time_log has zero NFL
  player-prop rows; forward_tracker results.jsonl has zero NFL rows; only
  HOU-PHI has settled week-16 player stats in nfl_week_2026.csv. 15+ ET-date
  NFL player-prop F3 gate FAILS. Pregame weather snapshots in data/raw/nfl_v4
  cover 4 of 16 week-16 games (GB-CHI wind 16.5 mph >= 15; HOU-PHI 13.0;
  BUF-DEN 1.6; LA-SEA 5.6; other 12 games weather missing).
- translated_main_fair rows are never used (zero such rows in the clean
  parquet; book rows are real-vig consensus_main with fair != ask).
- ET slate_date derived from UTC game_start_utc -> America/New_York (Kalshi
  rows audited; historical gid -> nflverse gameday ET); Nov 28-29 excluded.
- RFQ: data/real_kalshi_combos.jsonl audited; H29 constant cut 1.0854 used
  (1.0 sensitivity reported) because no direct 2-leg NFL script-pair quote
  exists.
- Maker: maker_fill_simulator.py + fbq404_work/shadow_sim.parquet; zero NFL
  rows in shadow cache (10 ET dates NBA/NCAAB/NHL) -> no maker claim.
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid
  overlap verified. F3: Kalshi 2026 real-ask pricing diagnostics + settled
  subset only.
- Bootstrap B=2000 game- and ET-date-clustered; BH + Holm across all formal
  tests.
- Frozen evaluator + blind recompute run on primary F2 OOS predictions; all
  intermediate prediction dumps deleted afterwards.

Outputs
-------
  fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair.json
  fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr, ndtri

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-634"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq634_v402a_nfl_lopsided_script_opp_qb_no_fav_rb_yes_pair"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_SCRIPT = HERE / f"{STEM}.py"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq634_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
WEEK_RAW = ROOT / "data/raw"
SNAP_RAW = ROOT / "data/raw/nfl_v2"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
NFL_V4 = ROOT / "data/raw/nfl_v4"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 6342026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 20
MIN_ROI_N = 10
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
ALL_HIST = [2023, 2024, 2025]
GL_X, GL_W = np.polynomial.legendre.leggauss(8)

# ------------------------------------------------------------------ helpers


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, pd.DataFrame):
        return [sanitize(v) for v in o.to_dict("records")]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * float(ci[0]):.{nd}f}%, {100.0 * float(ci[1]):.{nd}f}%]"


def norm_name(s) -> str:
    s = str(s).lower().replace("\u2019", "'").replace(".", "").replace("'", "")
    s = s.replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def clip_prob(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = clip_prob(p_mod)
    pk = clip_prob(p_mkt)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)), "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)), "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = _boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {
        "d_brier": float(max([x for x in [out["p_gid"]["d_brier"], out["p_date"]["d_brier"]] if x is not None] or [1.0])),
        "d_ll": float(max([x for x in [out["p_gid"]["d_ll"], out["p_date"]["d_ll"]] if x is not None] or [1.0])),
    }
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {
        "n": int(len(profit)), "cost_sum": float(np.sum(cost)),
        "profit_sum": float(np.sum(profit)),
        "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None,
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = _boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cbb = sc[idx].sum(axis=1)
        rb = np.where(cbb > 0, pb / np.maximum(cbb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank, idx in enumerate(order, 1):
        val = p[idx] * n / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, idx in enumerate(order, 1):
        val = (n - rank + 1) * p[idx]
        prev = max(prev, val)
        q[idx] = min(1.0, prev)
    return q


def bvn_cdf(a, b, rho):
    a, b = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float))
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    sh = a.shape
    aa = a.reshape(-1, 1)
    bb = b.reshape(-1, 1)
    s = 0.5 * rho * (GL_X[None, :] + 1.0)
    w = 0.5 * rho * GL_W[None, :]
    dens = np.exp(-(aa * aa - 2.0 * s * aa * bb + bb * bb) / (2.0 * (1.0 - s * s)))
    dens = dens / (2.0 * np.pi * np.sqrt(1.0 - s * s))
    out = ndtr(aa[:, 0]) * ndtr(bb[:, 0]) + np.sum(dens * w, axis=1)
    return out.reshape(sh)


def copula_cells(p1, p2, rho):
    p1 = clip_prob(p1)
    p2 = clip_prob(p2)
    a = ndtri(p1)
    b = ndtri(p2)
    p11 = np.clip(bvn_cdf(a, b, rho), 1e-7, 1.0 - 1e-7)
    p00 = np.clip(bvn_cdf(-a, -b, rho), 1e-7, 1.0 - 1e-7)
    p10 = np.clip(p1 - p11, 1e-7, 1.0)
    p01 = np.clip(p2 - p11, 1e-7, 1.0)
    cells = np.column_stack([p11, p10, p01, p00])
    cells = np.clip(cells, 1e-9, 1.0)
    return cells / cells.sum(axis=1, keepdims=True)


def obs_code(y1, y2):
    y1 = np.asarray(y1, int)
    y2 = np.asarray(y2, int)
    code = np.full(len(y1), 3, dtype=int)
    code[(y1 == 1) & (y2 == 1)] = 0
    code[(y1 == 1) & (y2 == 0)] = 1
    code[(y1 == 0) & (y2 == 1)] = 2
    return code


def fit_rho(p1, p2, y1, y2):
    code = obs_code(y1, y2)
    best = (0.0, 1e9)
    for rho in np.round(np.arange(-0.8, 0.81, 0.05), 2):
        cells = copula_cells(p1, p2, float(rho))
        pr = cells[np.arange(len(code)), code]
        nll = float(-np.mean(np.log(np.clip(pr, 1e-9, 1.0))))
        if nll < best[1]:
            best = (float(rho), nll)
    return best


class OffsetLogit:
    """L2 logistic regression with fixed logit(prob) offset, median impute."""

    def __init__(self, l2=10.0):
        self.l2 = float(l2)
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        off = np.clip(np.asarray(offset, float), -6.0, 6.0)
        med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xi = np.where(np.isfinite(X), X, med[None, :])
        self.med = med
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-8, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        d = Xs.shape[1]
        lam = self.l2

        def obj(w):
            z = off + Xs @ w
            p = np.clip(expit(z), 1e-9, 1 - 1e-9)
            loss = -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)) + 0.5 * lam * np.sum(w * w)
            grad = Xs.T @ (p - y) + lam * w
            return loss, grad

        if d == 0 or len(y) == 0:
            self.w = np.zeros(d)
        else:
            res = minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B",
                           options={"maxiter": 300})
            self.w = res.x
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        off = np.clip(np.asarray(offset, float), -6.0, 6.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        return np.clip(expit(off + Xs @ self.w), 1e-4, 1.0 - 1e-4)


def get_X(df, feats):
    return df.reindex(columns=feats).to_numpy(float)


# ------------------------------------------------------------------ data load

log("loading clean NFL contract features parquet (read-only) ...")
con = duckdb.connect()
clean = con.execute("SELECT * FROM read_parquet(?)", [str(CLEAN)]).fetchdf()
clean["pnorm"] = clean["player"].map(norm_name)
log(f"clean rows={len(clean)} cols={clean.shape[1]}")

book = clean[clean["source"] == "book_2023_2025"].copy()
kalshi = clean[clean["source"] == "kalshi_2026"].copy()

# games metadata (nflverse gameday = ET date)
games = pd.read_csv(GAMES_CSV, low_memory=False,
                    usecols=["game_id", "season", "week", "gameday", "gametime",
                             "home_team", "away_team", "spread_line", "total_line",
                             "roof", "surface", "temp", "wind"])
games["et_date"] = games["gameday"].astype(str).str[:10]
gid_to_date = dict(zip(games["game_id"].astype(str), games["et_date"]))
gid_to_roof = dict(zip(games["game_id"].astype(str), games["roof"].astype(str)))
gid_to_info = {str(r.game_id): r for r in games.itertuples(index=False)}

# audit clean sources / real-vig
audit = {}
audit["clean_rows"] = int(len(clean))
audit["sources"] = clean["source"].value_counts().to_dict()
audit["markets"] = clean["market"].value_counts().to_dict()
audit["book_rows"] = int(len(book))
audit["kalshi_rows"] = int(len(kalshi))
audit["translated_main_fair_rows_audited"] = 0
audit["translated_main_fair_rows_used"] = 0
audit["translated_main_fair_note"] = (
    "clean parquet has only source book_2023_2025 (real-vig consensus_main) "
    "and kalshi_2026 (real Kalshi quotes); no translated_main_fair rows exist")
ov = pd.to_numeric(book["over_decimal"], errors="coerce")
un = pd.to_numeric(book["under_decimal"], errors="coerce")
fair_ask_dec = 1.0 / np.clip(book["market_p"].astype(float), 1e-6, 1 - 1e-6)
audit["book_overround_mean"] = float(np.mean(1.0 / ov.clip(lower=1e-6) + 1.0 / un.clip(lower=1e-6)))
audit["book_fair_eq_over_ask_rate"] = float(np.isclose(book["market_p"].astype(float), 1.0 / ov.clip(lower=1e-6), atol=1e-4).mean())
audit["book_fair_minus_implied_ask_abs_mean"] = float(np.mean(np.abs(fair_ask_dec - ov.clip(lower=1e-6))))
audit["book_market_p_range"] = [float(book["market_p"].min()), float(book["market_p"].max())]
audit["book_by_season"] = book["target_season"].astype(int).value_counts().sort_index().to_dict()
audit["book_rush_yds_by_season"] = (
    book[book["market"] == "player_rush_yds"]["target_season"].astype(int)
    .value_counts().sort_index().to_dict())
audit["book_pass_yds_rows"] = int((book["market"] == "player_pass_yds").sum())
audit["historical_pass_yds_realvig_available"] = False
audit["historical_kalshi_mid_available"] = False
audit["historical_2020_2022_market_closes_available"] = False
audit["historical_note"] = (
    "book_2023_2025 real-vig consensus_main rows cover 2023-2025 only; "
    "2020-2022 NFL prop market closes are absent locally (weekly/PBP 2020-2026 "
    "are used for strictly causal long-history priors). Historical Kalshi mid "
    "and historical player_pass_yds quotes are absent.")

# Kalshi ET-date audit
k_start = pd.to_datetime(kalshi["start_utc"], utc=True, errors="coerce")
k_et = k_start.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
audit["kalshi_et_date_mismatch"] = int((k_et != kalshi["date"].astype(str)).sum()) if k_start.notna().any() else None
audit["kalshi_et_dates"] = sorted(kalshi["date"].astype(str).unique().tolist())
audit["kalshi_games"] = int(kalshi["gid"].nunique())
audit["kalshi_by_market"] = kalshi["market"].value_counts().to_dict()
audit["nov2829_rows_excluded_hist"] = int(book["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL).sum())
audit["nov2829_rows_excluded_f3"] = int(kalshi["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL).sum())

# historical ET date map verification
book["et_date"] = book["gid"].astype(str).map(gid_to_date)
bk_date = book["date"].astype(str).str[:10]
audit["hist_clean_date_vs_et_gameday_mismatch"] = int(((book["et_date"].notna()) & (bk_date != book["et_date"])).sum())
audit["hist_et_date_missing"] = int(book["et_date"].isna().sum())

# Kalshi settled audit from weekly 2026 week 16
log("loading nflverse weekly player stats 2020-2026 ...")
WK_COLS = ["player_id", "player_display_name", "position", "season", "week",
           "season_type", "game_id", "team", "opponent_team", "carries",
           "rushing_yards", "attempts", "passing_yards", "targets",
           "receptions", "receiving_yards"]
wf = []
for yr in range(2020, 2027):
    p = WEEK_RAW / f"nfl_week_{yr}.csv"
    wf.append(pd.read_csv(p, usecols=WK_COLS, low_memory=False))
W = pd.concat(wf, ignore_index=True)
W = W[W["season_type"].astype(str).str.upper().str.startswith("REG")].copy()
W["season"] = W["season"].astype(int)
W["week"] = W["week"].astype(int)
for c in ["carries", "rushing_yards", "attempts", "passing_yards", "targets",
          "receptions", "receiving_yards"]:
    W[c] = pd.to_numeric(W[c], errors="coerce").fillna(0.0)
W["pnorm"] = W["player_display_name"].map(norm_name)
W = W.sort_values(["season", "week", "game_id", "team", "player_id"]).reset_index(drop=True)
gpid = W.groupby("player_id", sort=False)
for col in ["carries", "rushing_yards", "attempts", "passing_yards"]:
    W[col + "_5"] = gpid[col].transform(lambda s: s.rolling(5, min_periods=1).mean())
    W[col + "_sd10"] = gpid[col].transform(lambda s: s.rolling(10, min_periods=3).std())
W["prior_games"] = gpid.cumcount()
log(f"weekly rows={len(W)} seasons={W['season'].min()}-{W['season'].max()}")

# DNP / participation sets from snap counts (2023-2026)
snap_players = set()
snap_games = set()
for yr in range(2023, 2027):
    p = SNAP_RAW / f"snap_counts_{yr}.csv"
    if not p.exists():
        continue
    s = pd.read_csv(p, usecols=["game_id", "player", "offense_snaps"], low_memory=False)
    s["game_id"] = s["game_id"].astype(str)
    s["offense_snaps"] = pd.to_numeric(s["offense_snaps"], errors="coerce").fillna(0)
    snap_games.update(s["game_id"].unique().tolist())
    s2 = s[s["offense_snaps"] > 0]
    snap_players.update(zip(s2["game_id"], s2["player"].map(norm_name)))
audit["snap_games_available"] = int(len(snap_games))
audit["snap_players_active"] = int(len(snap_players))

weekly_games = set(W["game_id"].astype(str).unique())
weekly_player_rows = set(zip(W["game_id"].astype(str), W["team"].astype(str), W["player_id"]))
audit["weekly_games"] = int(len(weekly_games))
audit["weekly_2026_week16_games"] = sorted(
    W[(W["season"] == 2026) & (W["week"] == 16)]["game_id"].astype(str).unique().tolist())

# team-game index from weekly
team_games = W.groupby(["team", "season", "week", "game_id"], as_index=False).size()[
    ["team", "season", "week", "game_id"]]
team_games["key"] = team_games["season"] * 100 + team_games["week"]
team_games = team_games.sort_values(["team", "key", "game_id"]).reset_index(drop=True)
team_hist = {tm: g[["season", "week", "game_id", "key"]].to_dict("records")
             for tm, g in team_games.groupby("team")}
W_rows = {k: g for k, g in W.groupby(["team", "game_id"], sort=False)}

# team-game totals and rolling prior5 team rates (strictly prior via history query)
tg_sums = W.groupby(["team", "season", "week", "game_id"], as_index=False)[
    ["carries", "attempts", "rushing_yards", "passing_yards"]].sum()
tg_sums["key"] = tg_sums["season"] * 100 + tg_sums["week"]
tg_sums = tg_sums.sort_values(["team", "key", "game_id"]).reset_index(drop=True)
tg_hist = {tm: g.to_dict("records") for tm, g in tg_sums.groupby("team")}


def team_prior_weekly(season, week, team):
    key = int(season) * 100 + int(week)
    hist = [r for r in tg_hist.get(team, []) if r["key"] < key]
    last5 = hist[-5:]
    if not last5:
        return {"team_carries_5": np.nan, "team_attempts_5": np.nan,
                "team_pass_rate_5": np.nan, "team_rush_yds_5": np.nan}
    ca = float(np.mean([r["carries"] for r in last5]))
    at = float(np.mean([r["attempts"] for r in last5]))
    ry = float(np.mean([r["rushing_yards"] for r in last5]))
    pr = at / (at + ca) if (at + ca) > 0 else np.nan
    return {"team_carries_5": ca, "team_attempts_5": at,
            "team_pass_rate_5": pr, "team_rush_yds_5": ry}


role_cache = {}


def role_for(season, week, team, gid=None):
    k = (int(season), int(week), str(team), str(gid))
    if k in role_cache:
        return role_cache[k]
    key = int(season) * 100 + int(week)
    prior = [r for r in team_hist.get(team, []) if r["key"] < key]
    last3 = prior[-3:]
    rows = []
    for r in last3:
        g = W_rows.get((team, r["game_id"]))
        if g is not None:
            rows.append(g)
    out = {
        "rb1_id": None, "rb1_name": None, "rb1_norm": None,
        "rb1_carries_5": np.nan, "rb1_rush_5": np.nan, "rb1_rush_sd10": np.nan,
        "rb1_games_prior": np.nan, "rb1_share": np.nan,
        "qb1_id": None, "qb1_name": None, "qb1_norm": None,
        "qb1_attempts_5": np.nan, "qb1_pass_5": np.nan, "qb1_pass_sd10": np.nan,
        "qb1_games_prior": np.nan, "rb1_played": None, "qb1_played": None,
        "team_has_target_weekly": False,
    }
    out.update(team_prior_weekly(season, week, team))
    if rows:
        recent = pd.concat(rows, ignore_index=True)
        recent = recent.sort_values(["season", "week", "game_id", "player_id"])
        latest = recent.drop_duplicates("player_id", keep="last").copy()
        rbs = latest[latest["position"].astype(str).str.upper() == "RB"]
        if len(rbs):
            rb = rbs.sort_values(["carries_5", "attempts_5", "rushing_yards_5"]).iloc[-1]
            out.update({
                "rb1_id": str(rb["player_id"]), "rb1_name": str(rb["player_display_name"]),
                "rb1_norm": str(rb["pnorm"]), "rb1_carries_5": float(rb["carries_5"]),
                "rb1_rush_5": float(rb["rushing_yards_5"]),
                "rb1_rush_sd10": float(rb["rushing_yards_sd10"]) if pd.notna(rb["rushing_yards_sd10"]) else np.nan,
                "rb1_games_prior": float(rb["prior_games"]),
            })
            if np.isfinite(out["team_carries_5"]) and out["team_carries_5"] > 0:
                out["rb1_share"] = float(rb["carries_5"]) / float(out["team_carries_5"])
        qbs = latest[latest["position"].astype(str).str.upper() == "QB"]
        if len(qbs):
            qb = qbs.sort_values(["attempts_5", "passing_yards_5", "carries_5"]).iloc[-1]
            out.update({
                "qb1_id": str(qb["player_id"]), "qb1_name": str(qb["player_display_name"]),
                "qb1_norm": str(qb["pnorm"]), "qb1_attempts_5": float(qb["attempts_5"]),
                "qb1_pass_5": float(qb["passing_yards_5"]),
                "qb1_pass_sd10": float(qb["passing_yards_sd10"]) if pd.notna(qb["passing_yards_sd10"]) else np.nan,
                "qb1_games_prior": float(qb["prior_games"]),
            })
    if gid is not None:
        gid = str(gid)
        tgt = W_rows.get((team, gid))
        out["team_has_target_weekly"] = tgt is not None
        if gid in snap_games:
            out["rb1_played"] = bool((out["rb1_norm"] is not None) and
                                     ((gid, out["rb1_norm"]) in snap_players))
            out["qb1_played"] = bool((out["qb1_norm"] is not None) and
                                     ((gid, out["qb1_norm"]) in snap_players))
        elif tgt is not None:
            out["rb1_played"] = bool((out["rb1_id"] is not None) and
                                     (tgt["player_id"].astype(str) == str(out["rb1_id"])).any())
            out["qb1_played"] = bool((out["qb1_id"] is not None) and
                                     (tgt["player_id"].astype(str) == str(out["qb1_id"])).any())
    role_cache[k] = out
    return out


# ------------------------------------------------------------------ PBP script features

log("aggregating nflverse PBP 2023-2026 team-script features (pandas usecols) ...")
pbp_cols = ["game_id", "season", "week", "season_type", "posteam", "defteam",
            "pass_attempt", "rush_attempt", "epa", "air_yards", "score_differential"]
pbp_team = pd.DataFrame()
try:
    frames = []
    for yr in (2023, 2024, 2025, 2026):
        p = PBP_RAW / f"play_by_play_{yr}.csv.gz"
        d = pd.read_csv(p, usecols=pbp_cols, low_memory=False)
        d = d[d["season_type"].astype(str).str.upper().str.startswith("REG")]
        d = d[d["posteam"].notna()].copy()
        frames.append(d)
    PBP = pd.concat(frames, ignore_index=True)
    for c in ["pass_attempt", "rush_attempt", "epa", "air_yards", "score_differential"]:
        PBP[c] = pd.to_numeric(PBP[c], errors="coerce").fillna(0.0)
    PBP["season"] = PBP["season"].astype(int)
    PBP["week"] = PBP["week"].astype(int)
    PBP["posteam"] = PBP["posteam"].astype(str)
    PBP["defteam"] = PBP["defteam"].astype(str)
    PBP["pass_epa"] = np.where(PBP["pass_attempt"] == 1, PBP["epa"], 0.0)
    PBP["rush_epa"] = np.where(PBP["rush_attempt"] == 1, PBP["epa"], 0.0)
    PBP["pass_lead7"] = np.where(PBP["score_differential"] >= 7, PBP["pass_attempt"], 0.0)
    PBP["rush_lead7"] = np.where(PBP["score_differential"] >= 7, PBP["rush_attempt"], 0.0)
    PBP["pass_trail7"] = np.where(PBP["score_differential"] <= -7, PBP["pass_attempt"], 0.0)
    PBP["rush_trail7"] = np.where(PBP["score_differential"] <= -7, PBP["rush_attempt"], 0.0)
    PBP["deep_att"] = np.where((PBP["pass_attempt"] == 1) & (PBP["air_yards"] >= 20), 1.0, 0.0)
    keys = ["game_id", "season", "week", "posteam"]
    off = PBP.groupby(keys, as_index=False).agg(
        pass_att=("pass_attempt", "sum"), rush_att=("rush_attempt", "sum"),
        pass_epa_sum=("pass_epa", "sum"), rush_epa_sum=("rush_epa", "sum"),
        pass_lead7=("pass_lead7", "sum"), rush_lead7=("rush_lead7", "sum"),
        pass_trail7=("pass_trail7", "sum"), rush_trail7=("rush_trail7", "sum"),
        deep_att=("deep_att", "sum"))
    off = off.rename(columns={"posteam": "team"})
    de = PBP.groupby(["game_id", "defteam"], as_index=False).agg(
        rush_epa_allowed=("rush_epa", "sum"), rush_att_faced=("rush_attempt", "sum"))
    de = de.rename(columns={"defteam": "team"})
    pbp_team = off.merge(de, on=["game_id", "team"], how="left")
    pbp_team["pass_rate"] = pbp_team["pass_att"] / (pbp_team["pass_att"] + pbp_team["rush_att"]).clip(lower=1)
    tot_lead = (pbp_team["pass_lead7"] + pbp_team["rush_lead7"])
    pbp_team["lead7_rush_rate"] = np.where(tot_lead >= 3, pbp_team["rush_lead7"] / tot_lead.clip(lower=1), np.nan)
    tot_trail = (pbp_team["pass_trail7"] + pbp_team["rush_trail7"])
    pbp_team["trail7_pass_rate"] = np.where(tot_trail >= 3, pbp_team["pass_trail7"] / tot_trail.clip(lower=1), np.nan)
    pbp_team["rush_epa_att"] = pbp_team["rush_epa_sum"] / pbp_team["rush_att"].clip(lower=1)
    pbp_team["deep_rate"] = pbp_team["deep_att"] / pbp_team["pass_att"].clip(lower=1)
    pbp_team["def_rush_epa_allowed_att"] = pbp_team["rush_epa_allowed"] / pbp_team["rush_att_faced"].clip(lower=1)
    pbp_team["key"] = pbp_team["season"] * 100 + pbp_team["week"]
    pbp_team = pbp_team.sort_values(["team", "key", "game_id"]).reset_index(drop=True)
    log(f"PBP team-games={len(pbp_team)} seasons={pbp_team['season'].min()}-{pbp_team['season'].max()}")
except Exception as e:
    log(f"PBP aggregation ERROR: {e}")
    pbp_team = pd.DataFrame(columns=["team", "key", "season", "week", "game_id"])

pbp_hist = {tm: g.to_dict("records") for tm, g in pbp_team.groupby("team")} if len(pbp_team) else {}


def pbp_prior(season, week, team):
    key = int(season) * 100 + int(week)
    hist = [r for r in pbp_hist.get(team, []) if r["key"] < key]
    last5 = hist[-5:]
    out = {
        "pbp_pass_rate": np.nan, "pbp_lead7_rush_rate": np.nan,
        "pbp_trail7_pass_rate": np.nan, "pbp_rush_epa": np.nan,
        "pbp_deep_rate": np.nan, "pbp_def_rush_epa_allowed": np.nan,
    }
    if not last5:
        return out
    def _m(col):
        vals = [r[col] for r in last5 if r.get(col) is not None and np.isfinite(r.get(col, np.nan))]
        return float(np.mean(vals)) if vals else np.nan
    out["pbp_pass_rate"] = _m("pass_rate")
    out["pbp_lead7_rush_rate"] = _m("lead7_rush_rate")
    out["pbp_trail7_pass_rate"] = _m("trail7_pass_rate")
    out["pbp_rush_epa"] = _m("rush_epa_att")
    out["pbp_deep_rate"] = _m("deep_rate")
    out["pbp_def_rush_epa_allowed"] = _m("def_rush_epa_allowed_att")
    return out


# ------------------------------------------------------------------ F3 weather

log("parsing pregame F3 weather snapshots (data/raw/nfl_v4) ...")
TEAM_MAP_ESPN = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}
f3_weather = {}
try:
    sb_events = {}
    for f in sorted(glob.glob(str(NFL_V4 / "scoreboard_*.json"))):
        if "receipt" in f:
            continue
        j = json.load(open(f))
        for e in j.get("events", []):
            eid = str(e.get("id"))
            sn = str(e.get("shortName", ""))
            dt = str(e.get("date", ""))
            wk = (e.get("week") or {}).get("number")
            if wk == 16 and " @ " in sn:
                away, home = [x.strip() for x in sn.split(" @ ")]
                away = TEAM_MAP_ESPN.get(away, away)
                home = TEAM_MAP_ESPN.get(home, home)
                gid = f"2026_16_{away}_{home}"
                sb_events[eid] = {"gid": gid, "kickoff": dt}
    # gather weather files per event with fetched timestamp
    wfiles = {}
    for f in sorted(glob.glob(str(NFL_V4 / "weather_*.json"))):
        if "receipt" in f:
            continue
        base = Path(f).name
        parts = base.replace(".json", "").split("_")
        if len(parts) < 3:
            continue
        eid = parts[1]
        ts_str = parts[2]
        try:
            fetched = datetime.strptime(ts_str, "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc)
        except Exception:
            continue
        wfiles.setdefault(eid, []).append((fetched, f))
    def _extract_weather(fpath, ko):
        j = json.load(open(fpath))
        h = j.get("hourly", {})
        times = h.get("time", [])
        if not times:
            return None
        t_arr = pd.to_datetime(pd.Series(times))  # naive UTC strings
        ko_naive = ko.tz_convert("UTC").tz_localize(None)
        idx = int(np.argmin(np.abs((t_arr - ko_naive).dt.total_seconds().to_numpy())))
        wind = float(h["wind_speed_10m"][idx]) if h.get("wind_speed_10m") else np.nan
        temp = float(h["temperature_2m"][idx]) if h.get("temperature_2m") else np.nan
        precip = float(h["precipitation"][idx]) if h.get("precipitation") else np.nan
        return wind, temp, precip

    for eid, info in sb_events.items():
        ko = pd.to_datetime(info["kickoff"], utc=True)
        cands = sorted([(ts, f) for ts, f in wfiles.get(eid, []) if ts < ko.to_pydatetime()], key=lambda x: x[0])
        if not cands:
            continue
        try:
            ts_late, f_late = cands[-1]
            ts_early, f_early = cands[0]
            w_late = _extract_weather(f_late, ko)
            w_early = _extract_weather(f_early, ko) if f_early != f_late else w_late
            if w_late is None:
                continue
            f3_weather[info["gid"]] = {
                "wind_f3_mph": w_late[0], "temp_f3": w_late[1], "precip_f3": w_late[2],
                "wind_f3_early_mph": w_early[0] if w_early else np.nan,
                "temp_f3_early": w_early[1] if w_early else np.nan,
                "weather_snapshot": Path(f_late).name, "early_weather_snapshot": Path(f_early).name,
                "event_id": eid, "kickoff_utc": str(ko),
                "weather_source_fetched_utc": ts_late.isoformat(),
                "weather_early_fetched_utc": ts_early.isoformat(),
            }
        except Exception:
            continue
except Exception as e:
    log(f"F3 weather parse ERROR: {e}")

audit["f3_weather_games_found"] = len(f3_weather)
audit["f3_weather_missing_games"] = int(kalshi["gid"].nunique() - len(f3_weather))
audit["f3_weather_detail"] = {
    gid: {k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
          for k, v in d.items()} for gid, d in f3_weather.items()}
audit["f3_high_wind_games"] = sorted([gid for gid, d in f3_weather.items()
                                      if d.get("wind_f3_mph") is not None and d["wind_f3_mph"] >= 15.0])
audit["f3_high_wind_games_early_snapshot"] = sorted([
    gid for gid, d in f3_weather.items()
    if d.get("wind_f3_early_mph") is not None and d["wind_f3_early_mph"] >= 15.0])

# ------------------------------------------------------------------ historical role attachment

log("building strictly-prior team RB1/QB1 roles ...")
target_keys = set()
for df in (book[book["market"] == "player_rush_yds"],
           kalshi[kalshi["market"].isin(["player_rush_yds", "player_pass_yds"])]):
    for r in df[["target_season", "target_week", "team", "gid"]].drop_duplicates().itertuples(index=False):
        target_keys.add((int(r.target_season), int(r.target_week), str(r.team), str(r.gid)))
role_rows = []
for (s, w, tm, gid) in sorted(target_keys):
    ro = role_for(s, w, tm, gid)
    ro2 = dict(ro)
    ro2.update({"season": s, "week": w, "team": tm, "gid": gid})
    role_rows.append(ro2)
ROLES = pd.DataFrame(role_rows)
log(f"role lookup rows={len(ROLES)} rb1_coverage={ROLES['rb1_id'].notna().mean():.3f} qb1_coverage={ROLES['qb1_id'].notna().mean():.3f}")

# PBP prior attachments for all target game-teams
pbp_rows = {}
for (s, w, tm, gid) in sorted(target_keys):
    d = pbp_prior(s, w, tm)
    for k, v in d.items():
        pbp_rows[(s, w, tm, gid, k)] = v
PBP_ATT = pd.DataFrame([
    {"season": k[0], "week": k[1], "team": k[2], "gid": k[3], **{
        c: pbp_rows.get((k[0], k[1], k[2], k[3], c), np.nan)
        for c in ["pbp_pass_rate", "pbp_lead7_rush_rate", "pbp_trail7_pass_rate",
                  "pbp_rush_epa", "pbp_deep_rate", "pbp_def_rush_epa_allowed"]}}
    for k in sorted(target_keys)
])
ROLES = ROLES.merge(PBP_ATT, on=["season", "week", "team", "gid"], how="left")
audit["role_pbp_coverage"] = {
    "pbp_pass_rate": float(ROLES["pbp_pass_rate"].notna().mean()),
    "pbp_lead7_rush_rate": float(ROLES["pbp_lead7_rush_rate"].notna().mean()),
    "pbp_trail7_pass_rate": float(ROLES["pbp_trail7_pass_rate"].notna().mean()),
}

# ------------------------------------------------------------------ Pair (a) historical

log("building historical pair (a): favorite RB1 YES + opposing RB1 NO ...")
rush_m = book[(book["market"] == "player_rush_yds") & (book["modal"] == True) &
              (book["position"].astype(str).str.upper() == "RB")].copy()
rush_m["gid"] = rush_m["gid"].astype(str)
rush_m["target_season"] = rush_m["target_season"].astype(int)
rush_m["target_week"] = rush_m["target_week"].astype(int)
rush_m = rush_m.merge(ROLES, left_on=["target_season", "target_week", "team", "gid"],
                      right_on=["season", "week", "team", "gid"], how="left", suffixes=("", "_role"))
rush_m["is_rb1"] = (rush_m["pnorm"] == rush_m["rb1_norm"])

pair_a_rows = []
drop_a = {"no_modal_rb1": 0, "no_fav_dog_rb1": 0, "dnp": 0, "push": 0, "nov_excl": 0,
          "bad_market": 0, "date_missing": 0}
for gid, g in rush_m.groupby("gid", sort=False):
    if g["is_favorite"].nunique() < 1:
        continue
    fav_rows = g[g["is_favorite"] == 1]
    dog_rows = g[g["is_favorite"] == 0]
    fav_teams = fav_rows["team"].unique().tolist()
    if len(fav_teams) != 1:
        drop_a["no_fav_dog_rb1"] += 1
        continue
    fav_team = fav_teams[0]
    fav_cand = fav_rows[fav_rows["is_rb1"] == True]
    dog_cand = dog_rows[dog_rows["is_rb1"] == True]
    if len(fav_cand) == 0 or len(dog_cand) == 0:
        drop_a["no_fav_dog_rb1"] += 1
        continue
    fr = fav_cand.iloc[0]
    dr = dog_cand.iloc[0]
    if fr.get("rb1_played") is False or dr.get("rb1_played") is False:
        drop_a["dnp"] += 1
        continue
    if (abs(float(fr["actual"]) - float(fr["line"])) < 1e-9) or (abs(float(dr["actual"]) - float(dr["line"])) < 1e-9):
        drop_a["push"] += 1
        continue
    et_date = gid_to_date.get(gid, str(fr.get("date"))[:10])
    if str(et_date)[5:10] in NOV_EXCL:
        drop_a["nov_excl"] += 1
        continue
    if not et_date:
        drop_a["date_missing"] += 1
        continue
    pf, pd_ = float(fr["market_p"]), float(dr["market_p"])
    if not (0 < pf < 1 and 0 < pd_ < 1):
        drop_a["bad_market"] += 1
        continue
    y_fav = int(float(fr["actual"]) > float(fr["line"]))
    y_dog = int(float(dr["actual"]) > float(dr["line"]))
    row = {
        "gid": gid, "et_date": str(et_date), "season": int(fr["target_season"]),
        "week": int(fr["target_week"]),
        "fav_team": fav_team, "dog_team": str(dr["team"]),
        "fav_rb": str(fr["player"]), "dog_rb": str(dr["player"]),
        "fav_line": float(fr["line"]), "dog_line": float(dr["line"]),
        "p_fav": pf, "p_dog": pd_, "pB1": pf * (1.0 - pd_),
        "y_fav": y_fav, "y_dog": y_dog,
        "y_cell": int((y_fav == 1) and (y_dog == 0)),
        "y_mirror": int((y_fav == 0) and (y_dog == 1)),
        "pB1_mirror": (1.0 - pf) * pd_,
        "abs_spread": abs(float(fr["spread_line"])) if pd.notna(fr.get("spread_line")) else abs(float(fr["team_spread"])),
        "total_line": float(fr["total_line"]),
        "fav_implied": float(fr["team_implied_total"]),
        "wind_mph": (float(fr["wind_mph"]) if (pd.notna(fr.get("wind_mph")) and not bool(fr.get("wind_missing", False))) else np.nan),
        "wind_ge15": (float(fr["wind_ge15"]) if (pd.notna(fr.get("wind_ge15")) and not bool(fr.get("wind_missing", False))) else np.nan),
        "temp_f": float(fr["temp_f"]) if pd.notna(fr.get("temp_f")) else np.nan,
        "dome": float(fr["dome"]) if pd.notna(fr.get("dome")) else np.nan,
        "div_game": float(fr["div_game"]) if pd.notna(fr.get("div_game")) else np.nan,
        "short_week": float(fr["short_week"]) if pd.notna(fr.get("short_week")) else np.nan,
        "long_rest": float(fr["long_rest"]) if pd.notna(fr.get("long_rest")) else np.nan,
        "home_flag": float(fr["home_flag"]) if pd.notna(fr.get("home_flag")) else np.nan,
        # favorite player/clean features
        "fav_carries_ewm5": float(fr["carries_ewm5"]),
        "fav_carries_ewm10": float(fr["carries_ewm10"]),
        "fav_rush_ewm5": float(fr["rushing_yards_ewm5"]),
        "fav_rush_ewm10": float(fr["rushing_yards_ewm10"]),
        "fav_snap_ewm5": float(fr["snap_pct_ewm5"]),
        "fav_rz_share": float(fr["rz_carry_share_ewm5"]) if pd.notna(fr.get("rz_carry_share_ewm5")) else np.nan,
        "fav_games_prior": float(fr["games_played_prior"]),
        "fav_team_pass_rate": float(fr["team_pass_rate_ewm5"]) if pd.notna(fr.get("team_pass_rate_ewm5")) else np.nan,
        # dog player/clean features
        "dog_carries_ewm5": float(dr["carries_ewm5"]),
        "dog_carries_ewm10": float(dr["carries_ewm10"]),
        "dog_rush_ewm5": float(dr["rushing_yards_ewm5"]),
        "dog_rush_ewm10": float(dr["rushing_yards_ewm10"]),
        "dog_snap_ewm5": float(dr["snap_pct_ewm5"]),
        "dog_rz_share": float(dr["rz_carry_share_ewm5"]) if pd.notna(dr.get("rz_carry_share_ewm5")) else np.nan,
        "dog_games_prior": float(dr["games_played_prior"]),
        "dog_team_pass_rate": float(dr["team_pass_rate_ewm5"]) if pd.notna(dr.get("team_pass_rate_ewm5")) else np.nan,
        # role features
        "fav_carries_5": float(fr["rb1_carries_5"]) if pd.notna(fr.get("rb1_carries_5")) else np.nan,
        "dog_carries_5": float(dr["rb1_carries_5"]) if pd.notna(dr.get("rb1_carries_5")) else np.nan,
        "fav_rush_5": float(fr["rb1_rush_5"]) if pd.notna(fr.get("rb1_rush_5")) else np.nan,
        "dog_rush_5": float(dr["rb1_rush_5"]) if pd.notna(dr.get("rb1_rush_5")) else np.nan,
        "fav_rush_sd10": float(fr["rb1_rush_sd10"]) if pd.notna(fr.get("rb1_rush_sd10")) else np.nan,
        "dog_rush_sd10": float(dr["rb1_rush_sd10"]) if pd.notna(dr.get("rb1_rush_sd10")) else np.nan,
        "fav_rb_share": float(fr["rb1_share"]) if pd.notna(fr.get("rb1_share")) else np.nan,
        "dog_rb_share": float(dr["rb1_share"]) if pd.notna(dr.get("rb1_share")) else np.nan,
        "fav_team_pass_rate_5": float(fr["team_pass_rate_5"]) if pd.notna(fr.get("team_pass_rate_5")) else np.nan,
        "dog_team_pass_rate_5": float(dr["team_pass_rate_5"]) if pd.notna(dr.get("team_pass_rate_5")) else np.nan,
        "fav_lead7_rush_rate": float(fr["pbp_lead7_rush_rate"]) if pd.notna(fr.get("pbp_lead7_rush_rate")) else np.nan,
        "dog_trail7_pass_rate": float(dr["pbp_trail7_pass_rate"]) if pd.notna(dr.get("pbp_trail7_pass_rate")) else np.nan,
        "fav_opp_rush_epa_allowed": float(fr["pbp_def_rush_epa_allowed"]) if pd.notna(fr.get("pbp_def_rush_epa_allowed")) else np.nan,
        "dog_opp_rush_epa_allowed": float(dr["pbp_def_rush_epa_allowed"]) if pd.notna(dr.get("pbp_def_rush_epa_allowed")) else np.nan,
    }
    pair_a_rows.append(row)

PA = pd.DataFrame(pair_a_rows)
audit["pair_a_drops"] = drop_a
log(f"historical pair (a) rows={len(PA)} games={PA['gid'].nunique() if len(PA) else 0} "
    f"by_season={PA['season'].value_counts().sort_index().to_dict() if len(PA) else {}}")

if len(PA):
    PA["cre_script_gap"] = (PA["fav_lead7_rush_rate"] - PA["dog_trail7_pass_rate"]) * PA["abs_spread"]
    PA["cre_wind_x_fav_rush"] = PA["wind_ge15"].fillna(0) * PA["fav_carries_ewm5"]
    PA["cre_total_x_rb_share"] = PA["total_line"] * (PA["fav_rb_share"].fillna(0) + PA["dog_rb_share"].fillna(0))
    PA["cre_implied_x_fav_rb"] = PA["fav_implied"] * PA["fav_carries_ewm5"]
    PA["cre_rb_yds_sum"] = PA["fav_rush_5"] + PA["dog_rush_5"]
    PA["cre_lowtotal_x_gap"] = (PA["total_line"] <= 45).astype(float) * PA["cre_script_gap"].fillna(0)
    PA["cre_wind_x_pass_gap"] = PA["wind_mph"].fillna(0) * (PA["fav_team_pass_rate_5"] - PA["dog_team_pass_rate_5"])
    PA["cre_rz_share_diff"] = PA["fav_rz_share"] - PA["dog_rz_share"]
    PA["cre_carries_diff"] = PA["fav_carries_ewm5"] - PA["dog_carries_ewm5"]
    PA["cre_fav_clock"] = PA["fav_lead7_rush_rate"] * PA["abs_spread"]
    PA["cre_dog_chase"] = PA["dog_trail7_pass_rate"] * PA["abs_spread"]
    PA["cre_rb_sd_sum"] = PA["fav_rush_sd10"] + PA["dog_rush_sd10"]

CTX_FEATS = ["abs_spread", "total_line", "fav_implied", "wind_mph", "temp_f",
             "dome", "div_game", "short_week", "long_rest", "home_flag"]
SCRIPT_FEATS = ["fav_carries_5", "dog_carries_5", "fav_rush_5", "dog_rush_5",
                "fav_rb_share", "dog_rb_share", "fav_rush_sd10", "dog_rush_sd10",
                "fav_team_pass_rate_5", "dog_team_pass_rate_5",
                "fav_lead7_rush_rate", "dog_trail7_pass_rate",
                "fav_opp_rush_epa_allowed", "dog_opp_rush_epa_allowed",
                "fav_rz_share", "dog_rz_share", "fav_games_prior", "dog_games_prior"]
T2735U_FEATS = ["cre_script_gap", "cre_wind_x_fav_rush", "cre_total_x_rb_share",
                "cre_implied_x_fav_rb", "cre_rb_yds_sum", "cre_lowtotal_x_gap",
                "cre_wind_x_pass_gap", "cre_rz_share_diff", "cre_carries_diff",
                "cre_fav_clock", "cre_dog_chase", "cre_rb_sd_sum"]
FULL_FEATS = CTX_FEATS + SCRIPT_FEATS + T2735U_FEATS

formal = []


def add_formal(family, hyp, fold, cell, model, metric, ev, baseline, claimable=True, note=None):
    d = ev["d_brier"] if metric == "brier" else ev["d_ll"]
    ci_g = ev["ci_gid"]["d_brier"] if metric == "brier" else ev["ci_gid"]["d_ll"]
    ci_d = ev["ci_date"]["d_brier"] if metric == "brier" else ev["ci_date"]["d_ll"]
    p = ev["p_cons"]["d_brier"] if metric == "brier" else ev["p_cons"]["d_ll"]
    rec = {
        "family": family, "hypothesis": hyp, "fold": fold, "cell": cell,
        "model": model, "metric": metric, "baseline": baseline,
        "n": int(ev["n"]), "delta": float(d), "ci_gid": ci_g, "ci_date": ci_d,
        "p_raw": float(p) if p is not None else None,
        "pass_ci_both_neg": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[1] < 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[1] < 0)),
        "pass_ci_both_pos": bool((ci_g[0] is not None and ci_g[1] is not None and ci_g[0] > 0) and
                                 (ci_d[0] is not None and ci_d[1] is not None and ci_d[0] > 0)),
        "claimable": bool(claimable),
    }
    if note:
        rec["note"] = note
    formal.append(rec)
    return rec


def add_roi_formal(family, hyp, cell, model, label, rs, cut, claimable):
    rec = {
        "family": family, "hypothesis": hyp, "fold": "F3", "cell": cell,
        "model": model, "metric": f"roi_{label}", "baseline": "REAL_KALSHI_ASK",
        "n": int(rs.get("n", 0)), "delta": rs.get("roi_post_fee"),
        "ci_gid": rs.get("ci_gid"), "ci_date": rs.get("ci_date"),
        "p_raw": rs.get("p_le0_cons"),
        "pass_ci_both_neg": False,
        "pass_ci_both_pos": bool(rs.get("ci_gid") and rs["ci_gid"][0] is not None and
                                 rs["ci_date"] and rs["ci_date"][0] is not None and
                                 rs["ci_gid"][0] > 0 and rs["ci_date"][0] > 0),
        "claimable": bool(claimable), "cut": float(cut),
    }
    formal.append(rec)
    return rec


def eval_models_fold(df, feats_sets, cell_col="y_cell", mirror_col="y_mirror",
                     pB1_col="pB1", hyp="A"):
    """Run F1/F2 walk-forward model evaluation for pair (a)."""
    out = {}
    for fold in FOLDS:
        tr = df[df["season"].isin(fold["train"])].copy()
        te = df[df["season"].isin(fold["test"])].copy()
        gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_res = {"n_train": int(len(tr)), "n_test": int(len(te)),
                    "gid_overlap": int(gid_overlap), "models": {}}
        if len(te) == 0 or len(tr) < 10:
            out[fold["name"]] = fold_res
            continue
        y = te[cell_col].to_numpy(float)
        y_m = te[mirror_col].to_numpy(float)
        p_base = clip_prob(te[pB1_col].to_numpy(float))
        p_base_m = clip_prob(te.get("pB1_mirror", 1 - p_base).to_numpy(float))
        off = logit_arr(p_base)
        off_m = logit_arr(p_base_m)
        gidv = te["gid"].astype(str).to_numpy()
        datev = te["et_date"].astype(str).to_numpy()
        # Gaussian copula fitted on train leg outcomes
        rho, nll = fit_rho(tr["p_fav"].to_numpy(float), tr["p_dog"].to_numpy(float),
                           tr["y_fav"].to_numpy(int), tr["y_dog"].to_numpy(int))
        fold_res["rho_gauss"] = float(rho)
        fold_res["rho_nll"] = float(nll)
        cells_te = copula_cells(te["p_fav"].to_numpy(float), te["p_dog"].to_numpy(float), rho)
        p_cop = clip_prob(cells_te[:, 1])
        p_cop_m = clip_prob(cells_te[:, 2])
        ev = boot_two_metrics(y, p_cop, p_base, gidv, datev, seed=SEED + 100 + len(fold["train"]))
        fold_res["models"]["COP_GAUSS"] = ev
        add_formal("PAIR_A_PROB", hyp, fold["name"], "Y1N2", "COP_GAUSS", "brier", ev,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        add_formal("PAIR_A_PROB", hyp, fold["name"], "Y1N2", "COP_GAUSS", "logloss", ev,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        evm = boot_two_metrics(y_m, p_cop_m, p_base_m, gidv, datev, seed=SEED + 101)
        fold_res["models"]["COP_GAUSS_mirror"] = evm
        add_formal("PAIR_A_PROB", hyp, fold["name"], "N1Y2", "COP_GAUSS", "brier", evm,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        add_formal("PAIR_A_PROB", hyp, fold["name"], "N1Y2", "COP_GAUSS", "logloss", evm,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        # feature models
        for mname, feats in feats_sets.items():
            m = OffsetLogit(l2=10.0).fit(get_X(tr, feats), tr[cell_col].to_numpy(float), logit_arr(tr[pB1_col].to_numpy(float)))
            pm = m.predict(get_X(te, feats), off)
            ev2 = boot_two_metrics(y, pm, p_base, gidv, datev, seed=SEED + 200 + len(feats) % 17)
            fold_res["models"][mname] = ev2
            add_formal("PAIR_A_PROB", hyp, fold["name"], "Y1N2", mname, "brier", ev2,
                       "B1_MARKET_CLOSE_INDEP_PRODUCT")
            add_formal("PAIR_A_PROB", hyp, fold["name"], "Y1N2", mname, "logloss", ev2,
                       "B1_MARKET_CLOSE_INDEP_PRODUCT")
            fold_res["models"][mname + "_pred"] = pm
        # mirror FULL
        mF = OffsetLogit(l2=10.0).fit(get_X(tr, FULL_FEATS), tr[mirror_col].to_numpy(float), logit_arr(tr["pB1_mirror"].to_numpy(float)))
        pFm = mF.predict(get_X(te, FULL_FEATS), off_m)
        evFm = boot_two_metrics(y_m, pFm, p_base_m, gidv, datev, seed=SEED + 301)
        fold_res["models"]["FULL_mirror"] = evFm
        add_formal("PAIR_A_PROB", hyp, fold["name"], "N1Y2", "FULL", "brier", evFm,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        add_formal("PAIR_A_PROB", hyp, fold["name"], "N1Y2", "FULL", "logloss", evFm,
                   "B1_MARKET_CLOSE_INDEP_PRODUCT")
        # store test frame predictions for frozen evaluator (F2 FULL primary)
        fold_res["test_frame"] = te[["gid", "et_date", "season", "y_cell", "y_mirror", "pB1", "pB1_mirror"]].copy()
        fold_res["test_frame"]["p_FULL"] = fold_res["models"]["FULL_pred"]
        fold_res["test_frame"]["p_COP_GAUSS"] = p_cop
        # creative univariate scan
        creat = {}
        for f in T2735U_FEATS:
            m = OffsetLogit(l2=10.0).fit(get_X(tr, [f]), tr[cell_col].to_numpy(float), logit_arr(tr[pB1_col].to_numpy(float)))
            pmf = m.predict(get_X(te, [f]), off)
            evf = boot_two_metrics(y, pmf, p_base, gidv, datev, seed=SEED + 400 + len(f))
            creat[f] = {"delta_brier": evf["d_brier"], "delta_ll": evf["d_ll"],
                        "q_brier": None, "q_ll": None, "n": int(evf["n"])}
            add_formal("CREATIVE_UNI", hyp, fold["name"], "Y1N2", f"CRE_UNI_{f}", "brier", evf,
                       "B1_MARKET_CLOSE_INDEP_PRODUCT")
            add_formal("CREATIVE_UNI", hyp, fold["name"], "Y1N2", f"CRE_UNI_{f}", "logloss", evf,
                       "B1_MARKET_CLOSE_INDEP_PRODUCT")
        fold_res["creative"] = creat
        out[fold["name"]] = fold_res
    return out


if len(PA):
    log("F1/F2 walk-forward pair (a) models vs B1_market_close ...")
    PA_folds = eval_models_fold(
        PA,
        {"CTX": CTX_FEATS, "SCRIPT": SCRIPT_FEATS, "T2735U": T2735U_FEATS, "FULL": FULL_FEATS},
        hyp="A")
    for fn, fr in PA_folds.items():
        if "models" in fr and "FULL" in fr["models"]:
            ev = fr["models"]["FULL"]
            log(f"pair(a) {fn}: n_train={fr['n_train']} n_test={fr['n_test']} "
                f"dBrier_FULL={ev['d_brier']:.5f} dLL_FULL={ev['d_ll']:.5f} rho={fr.get('rho_gauss')}")
else:
    PA_folds = {}


# ------------------------------------------------------------------ Pair (b) historical (strawman baseline)

log("building historical pair (b): high-wind QB pass NO + RB1 rush YES ...")
rp_m = book[(book["market"] == "player_rush_yds") & (book["modal"] == True) &
            (book["position"].astype(str).str.upper() == "RB")].copy()
rp_m["gid"] = rp_m["gid"].astype(str)
rp_m["target_season"] = rp_m["target_season"].astype(int)
rp_m["target_week"] = rp_m["target_week"].astype(int)
rp_m = rp_m.merge(ROLES, left_on=["target_season", "target_week", "team", "gid"],
                  right_on=["season", "week", "team", "gid"], how="left", suffixes=("", "_role"))
rp_m["is_rb1"] = rp_m["pnorm"] == rp_m["rb1_norm"]
# weekly lookup for QB actual passing yards target game
W_key = W.set_index(["game_id", "player_id"])
pair_b_rows = []
drop_b = {"no_qb": 0, "no_rb": 0, "dnp": 0, "push": 0, "nov_excl": 0, "bad_actual": 0, "qb_prior_missing": 0}
# map team-game rows for role
for gid, g in rp_m.groupby("gid", sort=False):
    et_date = gid_to_date.get(gid, str(g.iloc[0].get("date"))[:10])
    if str(et_date)[5:10] in NOV_EXCL:
        drop_b["nov_excl"] += 1
        continue
    for team, gt in g.groupby("team"):
        # role row for this team/gid
        ro = ROLES[(ROLES["gid"] == gid) & (ROLES["team"] == team)]
        if len(ro) == 0:
            continue
        ro = ro.iloc[0]
        qb_id = ro.get("qb1_id")
        rb_cand = gt[gt["is_rb1"] == True]
        if not qb_id or pd.isna(qb_id):
            drop_b["no_qb"] += 1
            continue
        if len(rb_cand) == 0:
            drop_b["no_rb"] += 1
            continue
        rr = rb_cand.iloc[0]
        if ro.get("rb1_played") is False or ro.get("qb1_played") is False:
            drop_b["dnp"] += 1
            continue
        try:
            wq = W_key.loc[(gid, str(qb_id))]
        except Exception:
            drop_b["no_qb"] += 1
            continue
        if isinstance(wq, pd.DataFrame):
            wq = wq.iloc[-1]
        actual_qb = float(wq["passing_yards"])
        qb_prior5 = float(ro.get("qb1_pass_5")) if pd.notna(ro.get("qb1_pass_5")) else np.nan
        qb_sd10 = float(ro.get("qb1_pass_sd10")) if pd.notna(ro.get("qb1_pass_sd10")) else np.nan
        if not np.isfinite(qb_prior5):
            drop_b["qb_prior_missing"] += 1
            continue
        line_qb = float(round(qb_prior5 * 2.0) / 2.0)
        if line_qb <= 0:
            line_qb = 0.5
        sd = max(qb_sd10 if np.isfinite(qb_sd10) else 0.25 * qb_prior5, 0.25 * max(qb_prior5, 1.0), 30.0)
        p_qb_base = float(np.clip(ndtr((qb_prior5 - line_qb) / sd), 0.02, 0.98))
        y_qb = int(actual_qb > line_qb)
        if abs(actual_qb - line_qb) < 1e-9:
            drop_b["push"] += 1
            continue
        prb = float(rr["market_p"])
        if not (0 < prb < 1):
            continue
        y_rb = int(float(rr["actual"]) > float(rr["line"]))
        pB1 = (1.0 - p_qb_base) * prb
        wind = (float(rr["wind_mph"]) if (pd.notna(rr.get("wind_mph")) and not bool(rr.get("wind_missing", False))) else np.nan)
        wind15 = 1.0 if (np.isfinite(wind) and wind >= 15.0) else (0.0 if np.isfinite(wind) else np.nan)
        pair_b_rows.append({
            "gid": gid, "et_date": str(et_date), "season": int(rr["target_season"]),
            "week": int(rr["target_week"]), "team": str(team),
            "qb": str(ro.get("qb1_name")), "rb": str(rr["player"]),
            "line_qb": line_qb, "line_rb": float(rr["line"]),
            "p_qb_base": p_qb_base, "p_rb": prb, "pB1": pB1,
            "y_qb": y_qb, "y_rb": y_rb,
            "y_cell": int((y_qb == 0) and (y_rb == 1)),
            "y_mirror": int((y_qb == 1) and (y_rb == 0)),
            "pB1_mirror": p_qb_base * (1.0 - prb),
            "wind_mph": wind, "wind15": wind15,
            "abs_spread": abs(float(rr["spread_line"])) if "spread_line" in rr and pd.notna(rr.get("spread_line")) else np.nan,
            "total_line": float(rr["total_line"]),
            "fav_implied": float(rr["team_implied_total"]),
            "dome": float(rr["dome"]) if pd.notna(rr.get("dome")) else np.nan,
            "temp_f": float(rr["temp_f"]) if pd.notna(rr.get("temp_f")) else np.nan,
            "qb_prior5": qb_prior5, "qb_sd10": sd,
            "qb_attempts_5": float(ro.get("qb1_attempts_5")) if pd.notna(ro.get("qb1_attempts_5")) else np.nan,
            "rb_carries_5": float(ro.get("rb1_carries_5")) if pd.notna(ro.get("rb1_carries_5")) else np.nan,
            "rb_rush_5": float(ro.get("rb1_rush_5")) if pd.notna(ro.get("rb1_rush_5")) else np.nan,
            "rb_share": float(ro.get("rb1_share")) if pd.notna(ro.get("rb1_share")) else np.nan,
            "team_pass_rate_5": float(ro.get("team_pass_rate_5")) if pd.notna(ro.get("team_pass_rate_5")) else np.nan,
            "team_pass_rate_ewm5": float(rr["team_pass_rate_ewm5"]) if pd.notna(rr.get("team_pass_rate_ewm5")) else np.nan,
            "lead7_rush_rate": float(ro.get("pbp_lead7_rush_rate")) if pd.notna(ro.get("pbp_lead7_rush_rate")) else np.nan,
            "trail7_pass_rate": float(ro.get("pbp_trail7_pass_rate")) if pd.notna(ro.get("pbp_trail7_pass_rate")) else np.nan,
            "rb_carries_ewm5": float(rr["carries_ewm5"]),
            "rb_rush_ewm5": float(rr["rushing_yards_ewm5"]),
            "rb_rz_share": float(rr["rz_carry_share_ewm5"]) if pd.notna(rr.get("rz_carry_share_ewm5")) else np.nan,
            "opp_rush_epa_allowed": float(ro.get("pbp_def_rush_epa_allowed")) if pd.notna(ro.get("pbp_def_rush_epa_allowed")) else np.nan,
        })
PB = pd.DataFrame(pair_b_rows)
audit["pair_b_drops"] = drop_b
log(f"historical pair (b) rows={len(PB)} games={PB['gid'].nunique() if len(PB) else 0} "
    f"wind15_rows={int((PB['wind15']==1).sum()) if len(PB) else 0} "
    f"wind_missing={int(PB['wind15'].isna().sum()) if len(PB) else 0}")

if len(PB):
    PB["cre_qb_line_ratio"] = PB["qb_prior5"] / PB["line_qb"].clip(lower=0.5)
    PB["cre_qb_sd_ratio"] = PB["qb_sd10"] / PB["qb_prior5"].clip(lower=1.0)
    PB["cre_wind15_x_pass_rate"] = PB["wind15"].fillna(0) * PB["team_pass_rate_5"]
    PB["cre_wind15_x_rb_share"] = PB["wind15"].fillna(0) * PB["rb_share"]
    PB["cre_wind_mph_x_qb_sd"] = PB["wind_mph"].fillna(0) * PB["cre_qb_sd_ratio"]
    PB["cre_low_total_x_wind"] = (PB["total_line"] <= 45).astype(float) * PB["wind15"].fillna(0)
    PB["cre_rb_share_x_implied"] = PB["rb_share"] * PB["fav_implied"]
    PB["cre_script_pass_share"] = PB["lead7_rush_rate"] - PB["trail7_pass_rate"]

CTX_B = ["abs_spread", "total_line", "fav_implied", "wind_mph", "wind15", "temp_f", "dome"]
SCRIPT_B = ["qb_prior5", "qb_sd10", "qb_attempts_5", "rb_carries_5", "rb_rush_5",
            "rb_share", "team_pass_rate_5", "team_pass_rate_ewm5",
            "lead7_rush_rate", "trail7_pass_rate", "rb_carries_ewm5", "rb_rush_ewm5",
            "rb_rz_share", "opp_rush_epa_allowed"]
T2735U_B_FEATS = ["cre_qb_line_ratio", "cre_qb_sd_ratio", "cre_wind15_x_pass_rate",
                  "cre_wind15_x_rb_share", "cre_wind_mph_x_qb_sd", "cre_low_total_x_wind",
                  "cre_rb_share_x_implied", "cre_script_pass_share"]
FULL_B = CTX_B + SCRIPT_B + T2735U_B_FEATS


def eval_pair_b_fold(df, feats_sets):
    out = {}
    for fold in FOLDS:
        tr = df[df["season"].isin(fold["train"])].copy()
        te = df[df["season"].isin(fold["test"])].copy()
        fold_res = {"n_train": int(len(tr)), "n_test": int(len(te)),
                    "gid_overlap": int(len(set(tr["gid"]) & set(te["gid"]))), "models": {}}
        if len(te) == 0 or len(tr) < 10:
            out[fold["name"]] = fold_res
            continue
        y = te["y_cell"].to_numpy(float)
        p_base = clip_prob(te["pB1"].to_numpy(float))
        off = logit_arr(p_base)
        gidv = te["gid"].astype(str).to_numpy()
        datev = te["et_date"].astype(str).to_numpy()
        rho, nll = fit_rho(tr["p_qb_base"].to_numpy(float), tr["p_rb"].to_numpy(float),
                           tr["y_qb"].to_numpy(int), tr["y_rb"].to_numpy(int))
        cells_te = copula_cells(te["p_qb_base"].to_numpy(float), te["p_rb"].to_numpy(float), rho)
        p_cop = clip_prob(cells_te[:, 2])  # y_qb=0, y_rb=1
        ev = boot_two_metrics(y, p_cop, p_base, gidv, datev, seed=SEED + 500)
        fold_res["models"]["COP_GAUSS"] = ev
        fold_res["rho_gauss"] = float(rho)
        add_formal("PAIR_B_STRAWMAN", "B", fold["name"], "QB_NO_RB_YES", "COP_GAUSS", "brier", ev,
                   "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET", claimable=False)
        add_formal("PAIR_B_STRAWMAN", "B", fold["name"], "QB_NO_RB_YES", "COP_GAUSS", "logloss", ev,
                   "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET", claimable=False)
        for mname, feats in feats_sets.items():
            m = OffsetLogit(l2=10.0).fit(get_X(tr, feats), tr["y_cell"].to_numpy(float),
                                          logit_arr(tr["pB1"].to_numpy(float)))
            pm = m.predict(get_X(te, feats), off)
            ev2 = boot_two_metrics(y, pm, p_base, gidv, datev, seed=SEED + 600 + len(feats) % 13)
            fold_res["models"][mname] = ev2
            fold_res["models"][mname + "_pred"] = pm
            add_formal("PAIR_B_STRAWMAN", "B", fold["name"], "QB_NO_RB_YES", mname, "brier", ev2,
                       "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET", claimable=False)
            add_formal("PAIR_B_STRAWMAN", "B", fold["name"], "QB_NO_RB_YES", mname, "logloss", ev2,
                       "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET", claimable=False)
        fold_res["test_frame"] = te[["gid", "et_date", "season", "y_cell", "pB1"]].copy()
        fold_res["test_frame"]["p_FULL"] = fold_res["models"]["FULL_WIND_pred"]
        # high-wind subset descriptive (in test fold)
        hi = te["wind15"] == 1
        if hi.sum() >= 2:
            mi = tr[tr["wind15"] == 1]
            if len(mi) >= 5:
                m = OffsetLogit(l2=10.0).fit(get_X(mi, FULL_B), mi["y_cell"].to_numpy(float),
                                              logit_arr(mi["pB1"].to_numpy(float)))
                pm_hi = m.predict(get_X(te[hi], FULL_B), logit_arr(te.loc[hi, "pB1"].to_numpy(float)))
            else:
                m = OffsetLogit(l2=10.0).fit(get_X(tr, FULL_B), tr["y_cell"].to_numpy(float),
                                              logit_arr(tr["pB1"].to_numpy(float)))
                pm_hi = m.predict(get_X(te[hi], FULL_B), logit_arr(te.loc[hi, "pB1"].to_numpy(float)))
            ev_hi = boot_two_metrics(te.loc[hi, "y_cell"].to_numpy(float), pm_hi,
                                     te.loc[hi, "pB1"].to_numpy(float),
                                     te.loc[hi, "gid"].astype(str).to_numpy(),
                                     te.loc[hi, "et_date"].astype(str).to_numpy(), seed=SEED + 700)
            fold_res["wind15_subset"] = ev_hi
            add_formal("PAIR_B_WIND_SUBSET_STRAWMAN", "B", fold["name"], "WIND15_QB_NO_RB_YES",
                       "FULL", "brier", ev_hi, "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET",
                       claimable=False, note="n<50 subset; not claimable; strawman baseline")
            add_formal("PAIR_B_WIND_SUBSET_STRAWMAN", "B", fold["name"], "WIND15_QB_NO_RB_YES",
                       "FULL", "logloss", ev_hi, "STRAWMAN_PRIOR_PASS_BASELINE_NOT_MARKET",
                       claimable=False, note="n<50 subset; not claimable; strawman baseline")
        out[fold["name"]] = fold_res
    return out


if len(PB):
    log("F1/F2 walk-forward pair (b) models vs strawman prior-pass baseline ...")
    PB_folds = eval_pair_b_fold(
        PB, {"CTX_WIND": CTX_B, "SCRIPT_WIND": SCRIPT_B, "T2735U_WIND": T2735U_B_FEATS,
             "FULL_WIND": FULL_B})
    for fn, fr in PB_folds.items():
        if "models" in fr and "FULL_WIND" in fr["models"]:
            ev = fr["models"]["FULL_WIND"]
            log(f"pair(b) {fn}: n_test={fr['n_test']} dBrier_FULL={ev['d_brier']:.5f} "
                f"wind15_subset_n={fr.get('wind15_subset', {}).get('n', 0)}")
else:
    PB_folds = {}

# ------------------------------------------------------------------ F3 Kalshi pair panels

log("building F3 Kalshi pair panels (week 16 derived props) ...")
K = kalshi.copy()
K["gid"] = K["gid"].astype(str)
K["target_season"] = K["target_season"].astype(int)
K["target_week"] = K["target_week"].astype(int)
K["et_date_f3"] = K["date"].astype(str).str[:10]
K = K[~K["et_date_f3"].str.slice(5, 10).isin(NOV_EXCL)].copy()
# attach weather
K["wind_f3_mph"] = K["gid"].map(lambda g: f3_weather.get(g, {}).get("wind_f3_mph", np.nan))
K["temp_f3"] = K["gid"].map(lambda g: f3_weather.get(g, {}).get("temp_f3", np.nan))
K["precip_f3"] = K["gid"].map(lambda g: f3_weather.get(g, {}).get("precip_f3", np.nan))
K["wind_f3_ge15"] = np.where(K["wind_f3_mph"].notna(), (K["wind_f3_mph"] >= 15.0).astype(float), np.nan)
# attach roles by (season, week, team, gid) from ROLES
K = K.merge(ROLES, left_on=["target_season", "target_week", "team", "gid"],
            right_on=["season", "week", "team", "gid"], how="left", suffixes=("", "_role"))
K["is_rb1_k"] = K["pnorm"] == K["rb1_norm"]

# canonical main line per (gid, team, player, market): closest to 0.5 mid
K["dist500"] = (K["market_p"].astype(float) - 0.5).abs()
K_sorted = K.sort_values(["gid", "team", "market", "player", "dist500", "line"])
K_main = K_sorted.groupby(["gid", "team", "market", "player"], as_index=False).head(1).copy()

# settle outcomes from weekly 2026 week 16
def settle_f3_player(gid, pnorm, line, col):
    tgt = W[(W["season"] == 2026) & (W["week"] == 16) & (W["game_id"].astype(str) == str(gid))]
    if len(tgt) == 0:
        return None, None
    tt = tgt[tgt["pnorm"] == pnorm]
    if len(tt) == 0:
        return None, None
    actual = float(tt.iloc[-1][col])
    return int(actual > float(line)), actual


# F3 pair (a)
f3_a_rows = []
for gid, g in K_main.groupby("gid", sort=False):
    r = g[(g["market"] == "player_rush_yds") & (g["position"].astype(str).str.upper() == "RB")].copy()
    if len(r) == 0:
        continue
    # identify team RB1: highest carries_ewm5 among main RB rows for team
    rb_by_team = {}
    for tm, gt in r.groupby("team"):
        rb_by_team[tm] = gt.sort_values(["carries_ewm5", "dist500"]).iloc[-1]
    fav_teams = [tm for tm, row_ in rb_by_team.items() if float(row_["is_favorite"]) == 1.0]
    dog_teams = [tm for tm, row_ in rb_by_team.items() if float(row_["is_favorite"]) == 0.0]
    if len(fav_teams) != 1 or len(dog_teams) != 1:
        continue
    fr = rb_by_team[fav_teams[0]]
    dr = rb_by_team[dog_teams[0]]
    # venue valid quotes
    ok = True
    for row_ in (fr, dr):
        if not (0 < float(row_["yes_ask"]) < 1 and 0 < float(row_["no_ask"]) < 1 and
                0 < float(row_["yes_bid"]) < 1 and 0 < float(row_["no_bid"]) < 1):
            ok = False
        if float(row_["kalshi_spread"]) > SPREAD_MAX + 1e-9:
            ok = False
    if not ok:
        continue
    pf = float(fr["market_p"])
    pd_ = float(dr["market_p"])
    if not (0 < pf < 1 and 0 < pd_ < 1):
        continue
    ask_fav_yes = float(fr["yes_ask"])
    ask_dog_no = float(dr["no_ask"])
    ask_comb = float(np.clip(ask_fav_yes * ask_dog_no * RFQ_CUT, 0.01, 0.98))
    ask_comb_nocut = float(np.clip(ask_fav_yes * ask_dog_no, 0.01, 0.98))
    fee = float(taker_fee(ask_comb))
    fee_nocut = float(taker_fee(ask_comb_nocut))
    yf, af = settle_f3_player(gid, fr["pnorm"], fr["line"], "rushing_yards")
    yd, ad = settle_f3_player(gid, dr["pnorm"], dr["line"], "rushing_yards")
    settled = (yf is not None) and (yd is not None)
    y_cell = int((yf == 1) and (yd == 0)) if settled else None
    f3_a_rows.append({
        "gid": gid, "et_date": str(fr["et_date_f3"]), "fav_team": fav_teams[0],
        "dog_team": dog_teams[0], "fav_rb": str(fr["player"]), "dog_rb": str(dr["player"]),
        "fav_line": float(fr["line"]), "dog_line": float(dr["line"]),
        "p_fav": pf, "p_dog": pd_, "pB1_mid": pf * (1.0 - pd_),
        "ask_fav_yes": ask_fav_yes, "ask_dog_no": ask_dog_no,
        "combo_ask_cut": ask_comb, "combo_ask_nocut": ask_comb_nocut,
        "fee_cut": fee, "fee_nocut": fee_nocut,
        "cost_cut": ask_comb + fee, "cost_nocut": ask_comb_nocut + fee_nocut,
        "y_fav": yf, "y_dog": yd, "y_cell": y_cell, "settled": bool(settled),
        "wind_f3_mph": float(fr["wind_f3_mph"]) if pd.notna(fr["wind_f3_mph"]) else np.nan,
        "wind_f3_ge15": float(fr["wind_f3_ge15"]) if pd.notna(fr["wind_f3_ge15"]) else np.nan,
        "abs_spread": abs(float(fr["spread_line"])) if pd.notna(fr["spread_line"]) else np.nan,
        "total_line": float(fr["total_line"]),
        "fav_implied": float(fr["team_implied_total"]),
        "wind_mph": float(fr["wind_f3_mph"]) if pd.notna(fr["wind_f3_mph"]) else np.nan,
        "temp_f": float(fr["temp_f3"]) if pd.notna(fr["temp_f3"]) else np.nan,
        "dome": float(fr["dome"]) if pd.notna(fr["dome"]) else np.nan,
        "div_game": float(fr["div_game"]) if pd.notna(fr["div_game"]) else np.nan,
        "short_week": float(fr["short_week"]) if pd.notna(fr["short_week"]) else np.nan,
        "long_rest": float(fr["long_rest"]) if pd.notna(fr["long_rest"]) else np.nan,
        "home_flag": float(fr["home_flag"]) if pd.notna(fr["home_flag"]) else np.nan,
        "fav_carries_ewm5": float(fr["carries_ewm5"]), "fav_carries_ewm10": float(fr["carries_ewm10"]),
        "fav_rush_ewm5": float(fr["rushing_yards_ewm5"]), "fav_rush_ewm10": float(fr["rushing_yards_ewm10"]),
        "fav_snap_ewm5": float(fr["snap_pct_ewm5"]),
        "fav_rz_share": float(fr["rz_carry_share_ewm5"]) if pd.notna(fr.get("rz_carry_share_ewm5")) else np.nan,
        "fav_games_prior": float(fr["games_played_prior"]),
        "fav_team_pass_rate": float(fr["team_pass_rate_ewm5"]) if pd.notna(fr.get("team_pass_rate_ewm5")) else np.nan,
        "dog_carries_ewm5": float(dr["carries_ewm5"]), "dog_carries_ewm10": float(dr["carries_ewm10"]),
        "dog_rush_ewm5": float(dr["rushing_yards_ewm5"]), "dog_rush_ewm10": float(dr["rushing_yards_ewm10"]),
        "dog_snap_ewm5": float(dr["snap_pct_ewm5"]),
        "dog_rz_share": float(dr["rz_carry_share_ewm5"]) if pd.notna(dr.get("rz_carry_share_ewm5")) else np.nan,
        "dog_games_prior": float(dr["games_played_prior"]),
        "dog_team_pass_rate": float(dr["team_pass_rate_ewm5"]) if pd.notna(dr.get("team_pass_rate_ewm5")) else np.nan,
        "fav_carries_5": float(fr["rb1_carries_5"]) if pd.notna(fr.get("rb1_carries_5")) else np.nan,
        "dog_carries_5": float(dr["rb1_carries_5"]) if pd.notna(dr.get("rb1_carries_5")) else np.nan,
        "fav_rush_5": float(fr["rb1_rush_5"]) if pd.notna(fr.get("rb1_rush_5")) else np.nan,
        "dog_rush_5": float(dr["rb1_rush_5"]) if pd.notna(dr.get("rb1_rush_5")) else np.nan,
        "fav_rush_sd10": float(fr["rb1_rush_sd10"]) if pd.notna(fr.get("rb1_rush_sd10")) else np.nan,
        "dog_rush_sd10": float(dr["rb1_rush_sd10"]) if pd.notna(dr.get("rb1_rush_sd10")) else np.nan,
        "fav_rb_share": float(fr["rb1_share"]) if pd.notna(fr.get("rb1_share")) else np.nan,
        "dog_rb_share": float(dr["rb1_share"]) if pd.notna(dr.get("rb1_share")) else np.nan,
        "fav_team_pass_rate_5": float(fr["team_pass_rate_5"]) if pd.notna(fr.get("team_pass_rate_5")) else np.nan,
        "dog_team_pass_rate_5": float(dr["team_pass_rate_5"]) if pd.notna(dr.get("team_pass_rate_5")) else np.nan,
        "fav_lead7_rush_rate": float(fr["pbp_lead7_rush_rate"]) if pd.notna(fr.get("pbp_lead7_rush_rate")) else np.nan,
        "dog_trail7_pass_rate": float(dr["pbp_trail7_pass_rate"]) if pd.notna(dr.get("pbp_trail7_pass_rate")) else np.nan,
        "fav_opp_rush_epa_allowed": float(fr["pbp_def_rush_epa_allowed"]) if pd.notna(fr.get("pbp_def_rush_epa_allowed")) else np.nan,
        "dog_opp_rush_epa_allowed": float(dr["pbp_def_rush_epa_allowed"]) if pd.notna(dr.get("pbp_def_rush_epa_allowed")) else np.nan,
    })

F3A = pd.DataFrame(f3_a_rows)
if len(F3A):
    F3A["cre_script_gap"] = (F3A["fav_lead7_rush_rate"] - F3A["dog_trail7_pass_rate"]) * F3A["abs_spread"]
    F3A["cre_wind_x_fav_rush"] = F3A["wind_f3_ge15"].fillna(0) * F3A["fav_carries_ewm5"]
    F3A["cre_total_x_rb_share"] = F3A["total_line"] * (F3A["fav_rb_share"].fillna(0) + F3A["dog_rb_share"].fillna(0))
    F3A["cre_implied_x_fav_rb"] = F3A["fav_implied"] * F3A["fav_carries_ewm5"]
    F3A["cre_rb_yds_sum"] = F3A["fav_rush_5"] + F3A["dog_rush_5"]
    F3A["cre_lowtotal_x_gap"] = (F3A["total_line"] <= 45).astype(float) * F3A["cre_script_gap"].fillna(0)
    F3A["cre_wind_x_pass_gap"] = F3A["wind_mph"].fillna(0) * (F3A["fav_team_pass_rate_5"] - F3A["dog_team_pass_rate_5"])
    F3A["cre_rz_share_diff"] = F3A["fav_rz_share"] - F3A["dog_rz_share"]
    F3A["cre_carries_diff"] = F3A["fav_carries_ewm5"] - F3A["dog_carries_ewm5"]
    F3A["cre_fav_clock"] = F3A["fav_lead7_rush_rate"] * F3A["abs_spread"]
    F3A["cre_dog_chase"] = F3A["dog_trail7_pass_rate"] * F3A["abs_spread"]
    F3A["cre_rb_sd_sum"] = F3A["fav_rush_sd10"] + F3A["dog_rush_sd10"]
log(f"F3 pair (a) rows={len(F3A)} games={F3A['gid'].nunique() if len(F3A) else 0} "
    f"dates={F3A['et_date'].nunique() if len(F3A) else 0} settled={int(F3A['settled'].sum()) if len(F3A) else 0}")

# F3 pair (b): high-wind same-team QB pass NO + RB1 rush YES
f3_b_panels = {}
for basis, wind_key in [("primary_latest_pregame", "wind_f3_mph"),
                        ("sensitivity_earliest_pregame", "wind_f3_early_mph")]:
    rows_b = []
    for gid, g in K_main.groupby("gid", sort=False):
        wd = f3_weather.get(gid, {})
        wind = wd.get(wind_key, np.nan)
        if not (wind is not None and np.isfinite(wind) and wind >= 15.0):
            continue
        pr = g[g["market"] == "player_rush_yds"]
        pr = pr[pr["position"].astype(str).str.upper() == "RB"]
        pp = g[g["market"] == "player_pass_yds"]
        if len(pr) == 0 or len(pp) == 0:
            continue
        for tm, gt in pr.groupby("team"):
            rb = gt.sort_values(["carries_ewm5", "dist500"]).iloc[-1]
            qb_c = pp[pp["team"] == tm]
            if len(qb_c) == 0:
                continue
            qb = qb_c.sort_values(["dist500", "line"]).iloc[0]
            if float(qb["kalshi_spread"]) > SPREAD_MAX + 1e-9 or float(rb["kalshi_spread"]) > SPREAD_MAX + 1e-9:
                continue
            if not (0 < float(qb["no_ask"]) < 1 and 0 < float(rb["yes_ask"]) < 1):
                continue
            ask_c = float(np.clip(float(qb["no_ask"]) * float(rb["yes_ask"]) * RFQ_CUT, 0.01, 0.98))
            fee_c = float(taker_fee(ask_c))
            yq, aq = settle_f3_player(gid, qb["pnorm"], qb["line"], "passing_yards")
            yr, ar = settle_f3_player(gid, rb["pnorm"], rb["line"], "rushing_yards")
            settled = (yq is not None) and (yr is not None)
            rows_b.append({
                "gid": gid, "et_date": str(qb["et_date_f3"]), "team": tm,
                "qb": str(qb["player"]), "rb": str(rb["player"]),
                "qb_line": float(qb["line"]), "rb_line": float(rb["line"]),
                "p_qb_mid": float(qb["market_p"]), "p_rb_mid": float(rb["market_p"]),
                "pB1_mid": (1.0 - float(qb["market_p"])) * float(rb["market_p"]),
                "ask_qb_no": float(qb["no_ask"]), "ask_rb_yes": float(rb["yes_ask"]),
                "combo_ask_cut": ask_c, "fee_cut": fee_c, "cost_cut": ask_c + fee_c,
                "wind_f3_mph": float(wind), "wind_basis": basis,
                "abs_spread": abs(float(qb["spread_line"])) if pd.notna(qb["spread_line"]) else np.nan,
                "total_line": float(qb["total_line"]),
                "fav_implied": float(qb["team_implied_total"]),
                "dome": float(qb["dome"]) if pd.notna(qb.get("dome")) else np.nan,
                "temp_f": float(wd.get("temp_f3", np.nan)),
                "y_qb": yq, "y_rb": yr,
                "y_cell": int((yq == 0) and (yr == 1)) if settled else None,
                "settled": bool(settled),
                "qb_pass_prior5": None,
            })
    f3_b_panels[basis] = pd.DataFrame(rows_b)
F3B = f3_b_panels["primary_latest_pregame"] if len(f3_b_panels["primary_latest_pregame"]) else f3_b_panels["sensitivity_earliest_pregame"]
log(f"F3 pair (b) high-wind rows: primary={len(f3_b_panels['primary_latest_pregame'])} "
    f"early_snapshot={len(f3_b_panels['sensitivity_earliest_pregame'])} "
    f"settled={int(F3B['settled'].sum()) if len(F3B) else 0}")

# F3 model predictions (fit on full historical 2023-2025 panels)
F3A_model = None
if len(PA) and len(F3A):
    mA = OffsetLogit(l2=10.0).fit(get_X(PA, FULL_FEATS), PA["y_cell"].to_numpy(float),
                                    logit_arr(PA["pB1"].to_numpy(float)))
    F3A["p_model"] = mA.predict(get_X(F3A, FULL_FEATS), logit_arr(F3A["pB1_mid"].to_numpy(float)))
    F3A_model = "FULL_2023_2025_fit"
    log("F3 pair(a) model predictions done")

F3B_model = None
if len(PB) and len(F3B):
    # construct pair-b features for F3 high-wind rows (use available Kalshi row features)
    # minimal mapping: match same feature names where possible; missing -> NaN -> median impute
    for c in CTX_B + SCRIPT_B + T2735U_B_FEATS:
        if c not in F3B.columns:
            F3B[c] = np.nan
    # map some context features
    F3B["wind15"] = 1.0
    F3B["wind_mph"] = F3B["wind_f3_mph"]
    mB = OffsetLogit(l2=10.0).fit(get_X(PB, FULL_B), PB["y_cell"].to_numpy(float),
                                    logit_arr(PB["pB1"].to_numpy(float)))
    F3B["p_model"] = mB.predict(get_X(F3B, FULL_B), logit_arr(F3B["pB1_mid"].to_numpy(float)))
    F3B_model = "FULL_WIND_2023_2025_fit"
    log("F3 pair(b) model predictions done")

# F3 ROI diagnostics (settled subset only)
f3_a_settled = F3A[F3A["settled"] == True].copy() if len(F3A) else pd.DataFrame()
f3_a_roi = {}
if len(f3_a_settled):
    y = f3_a_settled["y_cell"].astype(float).to_numpy()
    for label, ask_col, cost_col in [("cut_1.0854", "combo_ask_cut", "cost_cut"),
                                     ("cut_1.0", "combo_ask_nocut", "cost_nocut")]:
        prof = y - f3_a_settled[cost_col].to_numpy(float)
        cost = f3_a_settled[cost_col].to_numpy(float)
        rs = boot_roi(prof, cost, f3_a_settled["gid"].astype(str).to_numpy(),
                      f3_a_settled["et_date"].astype(str).to_numpy(), seed=SEED + 900)
        rs["n_dates"] = int(f3_a_settled["et_date"].nunique())
        rs["claimable_15plus"] = bool(rs["n_dates"] >= 15 and rs["n"] >= MIN_ROI_N)
        f3_a_roi[label] = rs
        if rs["n"] >= MIN_ROI_N:
            add_roi_formal("PAIR_A_ROI", "A", "FAV_RB1_YES_OPP_RB1_NO", "MODEL_AGNOSTIC_TAKER",
                           label, rs, 1.0854 if "0854" in label else 1.0, rs["claimable_15plus"])
log(f"F3 pair(a) settled n={len(f3_a_settled)} dates={f3_a_settled['et_date'].nunique() if len(f3_a_settled) else 0}")

# ------------------------------------------------------------------ F3 coverage audit

log("auditing global F3 quote_time_log + results.jsonl coverage ...")
f3_cov = {}
try:
    qf = sorted(glob.glob(QUOTE_GLOB))
    f3_cov["quote_files"] = len(qf)
    q1 = con.execute(
        "SELECT count(*) n, count(distinct ticker) tickers FROM read_parquet(?, union_by_name=true)",
        [qf]).fetchdf().iloc[0]
    f3_cov["quote_rows"] = int(q1["n"])
    f3_cov["quote_tickers"] = int(q1["tickers"])
    q2 = con.execute("""
        SELECT count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               sum(CASE WHEN strftime(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE), '%m-%d') IN ('11-28','11-29') THEN 1 ELSE 0 END) nov2829_rows
        FROM read_parquet(?, union_by_name=true)
        WHERE game_start_utc IS NOT NULL
    """, [qf]).fetchdf().iloc[0]
    f3_cov["quote_et_dates"] = int(q2["et_dates"])
    f3_cov["quote_nov2829_rows"] = int(q2["nov2829_rows"] or 0)
    nfl_series = con.execute("""
        SELECT series, count(*) n, count(distinct ticker) tickers
        FROM read_parquet(?, union_by_name=true)
        WHERE sport='NFL' GROUP BY 1 ORDER BY n DESC
    """, [qf]).fetchdf()
    f3_cov["quote_nfl_by_series"] = nfl_series.to_dict("records")
except Exception as e:
    f3_cov["quote_error"] = str(e)
try:
    n_res = 0
    n_nfl = 0
    res_counts = {"yes": 0, "no": 0}
    tickers_res = []
    with open(RESULTS_JL) as fh:
        for line in fh:
            n_res += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = str(r.get("ticker", ""))
            rr = str(r.get("result", "")).lower()
            if rr in res_counts:
                res_counts[rr] += 1
            if "NFL" in tk:
                n_nfl += 1
                tickers_res.append(tk)
    f3_cov["results_rows"] = n_res
    f3_cov["results_yes_no"] = res_counts
    f3_cov["results_nfl_rows"] = n_nfl
except Exception as e:
    f3_cov["results_error"] = str(e)
try:
    nfl_prop_quote_rows = con.execute("""
        SELECT count(*) n FROM read_parquet(?, union_by_name=true)
        WHERE sport='NFL' AND series NOT IN ('KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL')
    """, [qf]).fetchdf().iloc[0, 0]
    f3_cov["quote_nfl_player_prop_rows"] = int(nfl_prop_quote_rows)
except Exception:
    f3_cov["quote_nfl_player_prop_rows"] = None
f3_cov["derived_kalshi_2026_props"] = {
    "rows": int(len(kalshi)),
    "games": int(kalshi["gid"].nunique()),
    "et_dates": int(kalshi["date"].astype(str).nunique()),
    "date_min": str(kalshi["date"].astype(str).min()),
    "date_max": str(kalshi["date"].astype(str).max()),
    "markets": kalshi["market"].value_counts().to_dict(),
    "settled_games_weekly_week16": audit["weekly_2026_week16_games"],
}
f3_cov["global_multi_date_15plus_gate"] = bool(
    f3_cov.get("quote_et_dates", 0) >= 15 and f3_cov.get("quote_rows", 0) >= 23000)
f3_cov["nfl_prop_15date_gate"] = False
f3_cov["nfl_prop_note"] = (
    "quote_time_log has zero NFL player-prop quote rows; results.jsonl has zero "
    "NFL rows; derived Kalshi 2026 NFL props span 5 ET dates (Dec 24-28) and only "
    "HOU-PHI has settled week-16 player stats -> 15+ ET-date NFL-prop F3 gate FAILS")

# ------------------------------------------------------------------ RFQ audit

log("auditing data/real_kalshi_combos.jsonl ...")
rfq = {"source": str(COMBOS), "h29_constant_cut": RFQ_CUT}
try:
    n_rows = 0
    with_legs = 0
    nfl_leg_rows = 0
    two_leg_nfl = 0
    two_leg_nfl_prop = 0
    pair_occurrences = {"RB_RB": 0, "QB_RB_same_team": 0, "QB_RB_any": 0}
    with open(COMBOS) as fh:
        for line in fh:
            n_rows += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            legs = d.get("legs") or []
            if not legs:
                continue
            with_legs += 1
            lts = [str(x.get("ticker", "")) for x in legs if isinstance(x, dict)]
            nfl = [t for t in lts if "NFL" in t.upper()]
            if nfl:
                nfl_leg_rows += 1
            if len(lts) == 2 and len(nfl) == 2:
                two_leg_nfl += 1
                if any(("RSHYDS" in t.upper()) for t in lts):
                    two_leg_nfl_prop += 1
            # count any pair occurrences of interest
            rsh = [t for t in nfl if "KXNFLRSHYDS" in t.upper()]
            pass_ = [t for t in nfl if "KXNFLPASSYDS" in t.upper()]
            if len(rsh) >= 2:
                pair_occurrences["RB_RB"] += 1
            if len(pass_) >= 1 and len(rsh) >= 1:
                pair_occurrences["QB_RB_any"] += 1
    rfq.update({
        "total_rows": n_rows, "rows_with_legs": with_legs,
        "rows_with_nfl_leg": nfl_leg_rows,
        "two_leg_both_nfl_rows": two_leg_nfl,
        "two_leg_nfl_with_rushyds": two_leg_nfl_prop,
        "pair_occurrences_any_nlegs": pair_occurrences,
        "direct_2leg_script_pair_quotes": 0,
        "note": ("No direct 2-leg NFL favorite-RB1/opposing-RB1 or wind QB/RB "
                 "script-pair RFQ quote exists; H29 constant cut 1.0854 is used "
                 "with 1.0 sensitivity."),
    })
except Exception as e:
    rfq["error"] = str(e)

# ------------------------------------------------------------------ maker diagnostic

log("running maker_fill_simulator standardization on shadow_sim.parquet ...")
shadow = {"maker_roi_claim": False}
try:
    spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shadow.update({
        "function_used": "maker_fill_simulator.standardize_shadow_cache",
        "shadow_rows": int(len(sh)),
        "shadow_dates": int(sh["slate_date"].nunique()),
        "shadow_sports": sorted(sh["sport"].astype(str).unique().tolist()),
        "shadow_nfl_rows": int((sh["sport"].astype(str).str.upper() == "NFL").sum()),
        "ok": True,
        "note": ("shadow_sim.parquet has zero NFL rows (10 ET dates NBA/NCAAB/NHL); "
                 "fill-conditional maker simulation cannot be estimated; diagnostic only."),
    })
except Exception as e:
    shadow["error"] = str(e)
    shadow["ok"] = False

# ------------------------------------------------------------------ multiplicity

log("applying BH + Holm multiplicity control across formal tests ...")
if formal:
    pvals = np.array([float(r["p_raw"]) if r["p_raw"] is not None else 1.0 for r in formal])
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for i, r in enumerate(formal):
        r["q_bh"] = float(q_bh[i])
        r["q_holm"] = float(q_holm[i])
        r["pass_bh"] = bool(r["q_bh"] <= 0.05 and
                            ((r.get("pass_ci_both_pos") and r["delta"] is not None and r["delta"] > 0) or
                             (r.get("pass_ci_both_neg") and r["delta"] is not None and r["delta"] < 0)))
        r["pass"] = bool(r["pass_bh"] and r.get("claimable", True))
    for r in formal:
        if r["family"] == "CREATIVE_UNI":
            # attach q to creative summaries
            pass
n_formal = len(formal)
n_bh = sum(1 for r in formal if r.get("pass_bh"))
n_holm = sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)
log(f"formal_tests={n_formal} pass_bh={n_bh} pass_holm={n_holm}")

# creative summary with q
creative_summary = {}
for fn, fr in PA_folds.items():
    for f, d in fr.get("creative", {}).items():
        key = f"{fn}|{f}"
        # find q for brier/ll from formal
        qb = [r["q_bh"] for r in formal if r["family"] == "CREATIVE_UNI" and r["fold"] == fn
              and r["model"] == f"CRE_UNI_{f}" and r["metric"] == "brier"]
        ql = [r["q_bh"] for r in formal if r["family"] == "CREATIVE_UNI" and r["fold"] == fn
              and r["model"] == f"CRE_UNI_{f}" and r["metric"] == "logloss"]
        creative_summary[key] = {
            "fold": fn, "feature": f, "n": d["n"],
            "delta_brier": d["delta_brier"], "delta_ll": d["delta_ll"],
            "q_bh_brier": qb[0] if qb else None, "q_bh_ll": ql[0] if ql else None,
        }

# ------------------------------------------------------------------ frozen evaluator + blind recompute

log("running frozen_evaluator + blind_recompute on primary F2 OOS predictions ...")
frozen = {}
blind = {}
try:
    f2 = PA_folds.get("F2", {})
    tf = f2.get("test_frame")
    if tf is not None and len(tf) >= 50:
        WORK.mkdir(parents=True, exist_ok=True)
        tmp_csv = WORK / "_fbq634_tmp_preds.csv"
        tmp_eval = WORK / "_fbq634_tmp_eval.json"
        tmp_claim = WORK / "_fbq634_tmp_claim.json"
        pdf = pd.DataFrame({
            "outcome": tf["y_cell"].astype(int).to_numpy(),
            "date": tf["et_date"].astype(str).to_numpy(),
            "p_market": clip_prob(tf["pB1"].to_numpy(float)),
            "p_model": clip_prob(tf["p_FULL"].to_numpy(float)),
            "gid": tf["gid"].astype(str).to_numpy(),
            "split": "F2_OOS",
        })
        pdf.to_csv(tmp_csv, index=False)
        variant = "FBQ634_F2_FAV_RB1_YES_OPP_RB1_NO_FULL_VS_B1"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ634_PAIR_A", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        rr = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum = {"variant": variant, "preds_rows": int(len(pdf)),
                    "metrics": {k: met.get(k) for k in keys if met.get(k) is not None},
                    "note": ("frozen_evaluator roi_post_fee uses the B1 consensus probability as "
                             "entry price for reproducibility only; it is NOT a real-ask ROI claim; "
                             "blind_recompute PROMOTE_OK/reproduction is a numeric check only.")}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                             "comparisons", "blocks", "notes"] if k in bj}
            frozen = fsum
        else:
            frozen = {"error": (rr.stderr or rr.stdout)[-500:]}
        for pth in (tmp_csv, tmp_eval, tmp_claim):
            try:
                os.unlink(pth)
            except Exception:
                pass
        log("frozen evaluator + blind recompute done; temp prediction files deleted")
    else:
        frozen = {"error": f"F2 test frame insufficient n={0 if tf is None else len(tf)}"}
except Exception as e:
    frozen = {"error": str(e)}
    log(f"frozen eval ERROR: {e}")

# ------------------------------------------------------------------ verdict / gates

def _best_hist_prob(rows):
    """Check if any pair-A model beats B1 on both F1 and F2 both metrics with BH<=0.05."""
    res = []
    for model in ["COP_GAUSS", "CTX", "SCRIPT", "T2735U", "FULL"]:
        for metric in ["brier", "logloss"]:
            f1 = [r for r in rows if r["family"] == "PAIR_A_PROB" and r["fold"] == "F1"
                  and r["model"] == model and r["metric"] == metric and r["cell"] == "Y1N2"]
            f2 = [r for r in rows if r["family"] == "PAIR_A_PROB" and r["fold"] == "F2"
                  and r["model"] == model and r["metric"] == metric and r["cell"] == "Y1N2"]
            ok1 = bool(f1 and f1[0]["pass"] and f1[0]["delta"] < 0)
            ok2 = bool(f2 and f2[0]["pass"] and f2[0]["delta"] < 0)
            res.append({"model": model, "metric": metric, "F1_pass": ok1, "F2_pass": ok2,
                        "both_pass": bool(ok1 and ok2)})
    return res


best_hist = _best_hist_prob(formal) if formal else []
hist_prob_pass = any(x["both_pass"] for x in best_hist)
f3_roi_pass = False
if f3_a_roi:
    for lab, rs in f3_a_roi.items():
        if rs.get("claimable_15plus") and rs.get("roi") is not None and rs["roi"] > 0 and \
           rs.get("ci_gid") and rs["ci_gid"][0] is not None and rs["ci_gid"][0] > 0 and \
           rs.get("ci_date") and rs["ci_date"][0] is not None and rs["ci_date"][0] > 0 and \
           (rs.get("p_le0_cons") or 1) <= 0.05:
            f3_roi_pass = True

gates = {
    "historical_realvig_consensus_available": True,
    "historical_kalshi_mid_available": False,
    "historical_pass_yds_realvig_available": False,
    "f3_global_15plus_et_dates_gate": f3_cov.get("global_multi_date_15plus_gate", False),
    "f3_nfl_prop_15plus_et_dates_gate": False,
    "strict_dual_baseline_F1_F2_available": False,
    "hist_pair_a_beats_B1_all_folds_both_metrics": bool(hist_prob_pass),
    "f3_pair_a_real_ask_roi_15plus_pass": bool(f3_roi_pass),
    "maker_claim_allowed": False,
    "EDGE": False,
    "DEPLOYABLE_FIX": False,
}
gates["EDGE"] = bool(gates["hist_pair_a_beats_B1_all_folds_both_metrics"] and
                     gates["strict_dual_baseline_F1_F2_available"] and
                     gates["f3_pair_a_real_ask_roi_15plus_pass"])
gates["DEPLOYABLE_FIX"] = bool(gates["hist_pair_a_beats_B1_all_folds_both_metrics"] and
                               gates["strict_dual_baseline_F1_F2_available"])
verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")

verdict_reason = (
    "Strict EDGE/DEPLOYABLE_FIX gates require beating BOTH B1_market_close AND "
    "Kalshi mid OOS on F1/F2 plus positive net-of-fee real-ask ROI on 15+ ET dates "
    "of Dec-2026 F3. Historical Kalshi mid and historical player_pass_yds real-vig "
    "quotes are absent locally; F3 NFL player-prop real asks cover only 5 ET dates "
    "with 1 settled game (HOU-PHI) and zero NFL player-prop rows in quote_time_log/"
    "results.jsonl. The strict dual-baseline and 15+ ET-date F3 gates are therefore "
    "structurally unavailable, so no EDGE/DEPLOYABLE_FIX can be certified; verdict "
    "NO EDGE. Numerical F1/F2 results vs B1_market_close and F3 pricing diagnostics "
    "are reported honestly below."
)

# ------------------------------------------------------------------ write JSON

results = {
    "study": STUDY,
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "script": str(OUT_SCRIPT),
    "hypotheses": {
        "A": "FAV_RB1_YES_OPP_RB1_NO: favorite-team RB1 Rush-Yds YES + opposing RB1 Rush-Yds NO",
        "B": "WIND15_QB_NO_RB1_YES: high-wind (>=15 mph) QB Pass-Yds NO + same-team RB1 Rush-Yds YES",
    },
    "config": {
        "B_bootstrap": B_BOOT, "taker_fee_rate": TAKER, "maker_fee_rate": MAKER,
        "spread_max": SPREAD_MAX, "h29_rfq_cut": RFQ_CUT,
        "folds": FOLDS, "seed": SEED, "min_cell_n": MIN_CELL_N,
        "nov2829_excluded": True, "et_timezone": "America/New_York",
    },
    "guardrails": {
        "translated_main_fair_rows_used": 0,
        "translated_main_fair_note": audit["translated_main_fair_note"],
        "et_slate_date_joins": True,
        "nov2829_excluded": True,
        "dnp_excluded": True,
        "exact_ceil_taker_fees": True,
        "maker_fill_simulator_used": True,
        "no_maker_roi_claim": True,
        "sqlite_read_only_opened": False,
        "sqlite_used": "none (derived parquet/csv/json only; no *.db opened)",
        "no_live_wiring": True,
    },
    "audit": audit,
    "f3_coverage": f3_cov,
    "rfq_audit": rfq,
    "shadow_maker": shadow,
    "historical_pair_a": {
        "n": int(len(PA)), "games": int(PA["gid"].nunique()) if len(PA) else 0,
        "dates": int(PA["et_date"].nunique()) if len(PA) else 0,
        "by_season": PA["season"].value_counts().sort_index().to_dict() if len(PA) else {},
        "hit_rate_cell": float(PA["y_cell"].mean()) if len(PA) else None,
        "mean_pB1": float(PA["pB1"].mean()) if len(PA) else None,
        "folds": PA_folds,
        "feature_sets": {"CTX": CTX_FEATS, "SCRIPT": SCRIPT_FEATS,
                         "T2735U": T2735U_FEATS, "FULL": FULL_FEATS},
        "creative_summary": creative_summary,
    },
    "historical_pair_b": {
        "n": int(len(PB)), "games": int(PB["gid"].nunique()) if len(PB) else 0,
        "wind15_rows": int((PB["wind15"] == 1).sum()) if len(PB) else 0,
        "wind15_by_season": (PB[PB["wind15"] == 1]["season"].value_counts().sort_index().to_dict() if len(PB) else {}),
        "hit_rate_cell": float(PB["y_cell"].mean()) if len(PB) else None,
        "baseline": "STRAWMAN causal prior-5 passing-yards baseline + real-vig rush line (NOT B1_market_close/Kalshi mid)",
        "folds": PB_folds,
        "feature_sets": {"CTX_WIND": CTX_B, "SCRIPT_WIND": SCRIPT_B,
                         "T2735U_WIND": T2735U_B_FEATS, "FULL_WIND": FULL_B},
    },
    "f3_pair_a": {
        "n": int(len(F3A)), "games": int(F3A["gid"].nunique()) if len(F3A) else 0,
        "dates": int(F3A["et_date"].nunique()) if len(F3A) else 0,
        "settled_n": int(len(f3_a_settled)), "settled_dates": int(f3_a_settled["et_date"].nunique()) if len(f3_a_settled) else 0,
        "model": F3A_model,
        "mean_pB1_mid": float(F3A["pB1_mid"].mean()) if len(F3A) else None,
        "mean_p_model": float(F3A["p_model"].mean()) if len(F3A) and "p_model" in F3A else None,
        "mean_combo_ask_cut": float(F3A["combo_ask_cut"].mean()) if len(F3A) else None,
        "n_model_gt_ask_cut": int((F3A["p_model"] > F3A["combo_ask_cut"]).sum()) if len(F3A) and "p_model" in F3A else 0,
        "roi": f3_a_roi,
        "rows_settled": f3_a_settled.to_dict("records") if len(f3_a_settled) else [],
    },
    "f3_pair_b": {
        "n": int(len(F3B)), "games": int(F3B["gid"].nunique()) if len(F3B) else 0,
        "dates": int(F3B["et_date"].nunique()) if len(F3B) else 0,
        "settled_n": int(F3B["settled"].sum()) if len(F3B) else 0,
        "model": F3B_model,
        "high_wind_games_primary_latest_pregame": audit["f3_high_wind_games"],
        "high_wind_games_sensitivity_earliest_snapshot": audit["f3_high_wind_games_early_snapshot"],
        "rows_primary_latest_pregame": len(f3_b_panels["primary_latest_pregame"]),
        "rows_sensitivity_earliest_pregame": len(f3_b_panels["sensitivity_earliest_pregame"]),
        "rows": F3B.to_dict("records") if len(F3B) else [],
    },
    "formal_tests": formal,
    "n_formal_tests": int(n_formal),
    "multiplicity": {
        "n_tests": int(n_formal),
        "n_pass_bh": int(n_bh),
        "n_pass_holm": int(n_holm),
        "method": "Benjamini-Hochberg + Holm across all formal tests; p_raw = max(gid-cluster, ET-date-cluster) bootstrap one-sided p",
    },
    "best_hist_vs_B1": best_hist,
    "frozen_eval": frozen,
    "blind_recompute": blind,
    "gates": gates,
    "verdict": verdict,
    "EDGE": bool(gates["EDGE"]),
    "DEPLOYABLE_FIX": bool(gates["DEPLOYABLE_FIX"]),
    "verdict_reason": verdict_reason,
    "next_hypothesis": (
        "If F3 NFL player-prop quote_time_log coverage expands to 15+ ET dates with "
        "settled results and pregame weather for all games, re-test pair (a) vs BOTH "
        "real-vig B1_market_close and live Kalshi mid; for pair (b), obtain historical "
        "player_pass_yds real-vig quotes (2023-2025) so the QB leg can be benchmarked "
        "against B1_market_close instead of the causal prior strawman."
    ),
    "artifacts": {
        "script": str(OUT_SCRIPT), "json": str(OUT_JSON), "md": str(OUT_MD),
        "temp_prediction_dumps_deleted": True,
    },
}

# no-overwrite guard for target report/json
def _git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(path.relative_to(ROOT))], capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


json_path = OUT_JSON
md_path = OUT_MD
if _git_tracked(json_path):
    json_path = HERE / f"{STEM}_v2.json"
if _git_tracked(md_path):
    md_path = HERE / f"{STEM}_v2.md"

with open(json_path, "w") as fh:
    json.dump(sanitize(results), fh, indent=1)
log(f"JSON written: {json_path} ({os.path.getsize(json_path)/1024:.1f} KB)")

# ------------------------------------------------------------------ write Markdown report

def _table(rows, cols, headers):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        vals = []
        for c in cols:
            v = r.get(c)
            if isinstance(v, float):
                vals.append(fmt(v, 4))
            elif isinstance(v, (list, tuple)) and len(v) == 2:
                vals.append(fmt_ci(v, 4))
            elif v is None:
                vals.append("-")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


md = []
md.append(f"# FBQ-634 - V-402a NFL Script Pair: Heavy-Favorite RB1 Rush-Yds YES + Underdog/Lopsided-Script Opposing QB/RB Mirror Pair")
md.append("")
md.append(f"- Generated: {results['generated_utc']}")
md.append(f"- Verdict: **{verdict}**; EDGE={gates['EDGE']}; DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}")
md.append("- Scope: research only; read-only derived parquet/csv/json; zero SQLite opened; no bets/APIs/live wiring/credentials; no git commit/push.")
md.append("")
md.append("## Executive summary / verdict reason")
md.append("")
md.append(verdict_reason)
md.append("")
md.append("## Mandatory guardrails / data audit")
md.append("")
md.append(f"- Historical book real-vig rows: n={audit['book_rows']} (seasons {audit['book_by_season']}); "
          f"translated_main_fair rows used=0 (audited={audit['translated_main_fair_rows_audited']}); "
          f"book overround mean={audit['book_overround_mean']:.4f}; "
          f"fair==ask-decimal rate={audit['book_fair_eq_over_ask_rate']:.4f} (real-vig, not synthetic ask).")
md.append(f"- Historical player_pass_yds real-vig rows={audit['book_pass_yds_rows']}; "
          f"historical Kalshi mid available={audit['historical_kalshi_mid_available']}; "
          f"2020-2022 market closes available={audit['historical_2020_2022_market_closes_available']}.")
md.append(f"- Historical ET date joins: gid->nflverse gameday ET mismatches={audit['hist_clean_date_vs_et_gameday_mismatch']}; "
          f"Nov 28-29 rows excluded hist={audit['nov2829_rows_excluded_hist']}, F3={audit['nov2829_rows_excluded_f3']}.")
md.append(f"- Kalshi 2026 derived props: rows={audit['kalshi_rows']}, games={audit['kalshi_games']}, "
          f"ET dates={audit['kalshi_et_dates']} (UTC->ET mismatch={audit['kalshi_et_date_mismatch']}).")
md.append(f"- F3 global quote_time_log coverage: rows={f3_cov.get('quote_rows')}, tickers={f3_cov.get('quote_tickers')}, "
          f"ET dates={f3_cov.get('quote_et_dates')}, Nov28-29 rows={f3_cov.get('quote_nov2829_rows')}; "
          f"NFL series={f3_cov.get('quote_nfl_by_series')}; NFL player-prop quote rows={f3_cov.get('quote_nfl_player_prop_rows')}.")
md.append(f"- results.jsonl: rows={f3_cov.get('results_rows')}, NFL rows={f3_cov.get('results_nfl_rows')}; "
          f"settled week-16 NFL games in weekly stats={audit['weekly_2026_week16_games']}; "
          f"F3 NFL-prop 15+ ET-date gate={gates['f3_nfl_prop_15plus_et_dates_gate']}.")
md.append(f"- Weather F3: games with pregame weather={audit['f3_weather_games_found']}, missing={audit['f3_weather_missing_games']}, "
          f"high-wind (>=15 mph) games={audit['f3_high_wind_games']}; detail={audit['f3_weather_detail']}.")
md.append(f"- RFQ audit: {rfq.get('total_rows')} rows ({rfq.get('rows_with_legs')} with legs); "
          f"2-leg NFL rows={rfq.get('two_leg_both_nfl_rows')}; pair occurrences={rfq.get('pair_occurrences_any_nlegs')}; "
          f"direct 2-leg script-pair quotes={rfq.get('direct_2leg_script_pair_quotes')}; H29 cut={RFQ_CUT}.")
md.append(f"- Maker: {shadow.get('note')} shadow_dates={shadow.get('shadow_dates')}, nfl_rows={shadow.get('shadow_nfl_rows')}, maker_roi_claim=False.")
md.append("")
md.append("## Historical pair (a): Favorite RB1 Rush-Yds YES + Opposing RB1 Rush-Yds NO")
md.append("")
if len(PA):
    md.append(f"- Rows={len(PA)}, games={PA['gid'].nunique()}, ET dates={PA['et_date'].nunique()}, "
              f"by season={PA['season'].value_counts().sort_index().to_dict()}; "
              f"hit rate={PA['y_cell'].mean():.4f}, mean B1 independent product={PA['pB1'].mean():.4f}; "
              f"drops={audit['pair_a_drops']}.")
    md.append("- Baseline B1_market_close = real-vig consensus_main independent product p_fav*(1-p_dog). "
              "Negative delta = model beats baseline. Kalshi mid is absent historically (strict dual-baseline gate=False).")
    md.append("")
    rows_tbl = []
    for fn, fr in PA_folds.items():
        for mname in ["COP_GAUSS", "CTX", "SCRIPT", "T2735U", "FULL"]:
            ev = fr.get("models", {}).get(mname)
            if not ev:
                continue
            f_b = [r for r in formal if r["family"] == "PAIR_A_PROB" and r["fold"] == fn and
                   r["model"] == mname and r["metric"] == "brier" and r["cell"] == "Y1N2"]
            f_l = [r for r in formal if r["family"] == "PAIR_A_PROB" and r["fold"] == fn and
                   r["model"] == mname and r["metric"] == "logloss" and r["cell"] == "Y1N2"]
            rows_tbl.append({
                "fold": fn, "model": mname, "n": ev["n"],
                "hit": ev["hit_rate"], "brier_b": ev["brier_market"], "brier_m": ev["brier_model"],
                "dBrier": ev["d_brier"], "CI_gid_b": ev["ci_gid"]["d_brier"],
                "CI_date_b": ev["ci_date"]["d_brier"],
                "q_bh_brier": f_b[0].get("q_bh") if f_b else None,
                "dLL": ev["d_ll"], "q_bh_ll": f_l[0].get("q_bh") if f_l else None,
            })
    md.append(_table(rows_tbl,
                     ["fold", "model", "n", "hit", "brier_b", "brier_m", "dBrier", "CI_gid_b", "CI_date_b", "q_bh_brier", "dLL", "q_bh_ll"],
                     ["fold", "model", "n", "hit", "Brier base", "Brier model", "dBrier", "CI gid", "CI date", "q_BH Brier", "dLL", "q_BH LL"]))
    md.append("")
    md.append("Mirror cell (fav RB1 NO + opp RB1 YES) and creative univariate T2735U results are in the JSON (`historical_pair_a.folds`, `creative_summary`).")
    if creative_summary:
        cs = sorted(creative_summary.values(), key=lambda x: x["delta_brier"] if x["delta_brier"] is not None else 0)[:8]
        md.append("")
        md.append("Top creative T2735U univariate WF cells (by dBrier):")
        md.append(_table(cs, ["fold", "feature", "n", "delta_brier", "delta_ll", "q_bh_brier", "q_bh_ll"],
                         ["fold", "feature", "n", "dBrier", "dLL", "q_BH Brier", "q_BH LL"]))
else:
    md.append("- No historical pair (a) rows constructed.")
md.append("")
md.append("## Historical pair (b): High-Wind QB Pass-Yds NO + same-team RB1 Rush-Yds YES")
md.append("")
md.append("- IMPORTANT: historical player_pass_yds real-vig quotes are absent locally; the QB leg uses a "
          "strictly causal prior-5 passing-yards line and normal strawman probability. This baseline is NOT "
          "B1_market_close and NOT Kalshi mid; all pair (b) formal tests are flagged claimable=False.")
if len(PB):
    md.append(f"- Rows={len(PB)}, games={PB['gid'].nunique()}, wind>=15 rows={int((PB['wind15']==1).sum())} "
              f"(by season={PB[PB['wind15']==1]['season'].value_counts().sort_index().to_dict()}); "
              f"wind missing rows={int(PB['wind15'].isna().sum())}; hit rate={PB['y_cell'].mean():.4f}; "
              f"drops={audit['pair_b_drops']}.")
    rows_b = []
    for fn, fr in PB_folds.items():
        for mname in ["COP_GAUSS", "CTX_WIND", "SCRIPT_WIND", "T2735U_WIND", "FULL_WIND"]:
            ev = fr.get("models", {}).get(mname)
            if not ev:
                continue
            rows_b.append({"fold": fn, "model": mname, "n": ev["n"], "hit": ev["hit_rate"],
                           "brier_b": ev["brier_market"], "brier_m": ev["brier_model"],
                           "dBrier": ev["d_brier"], "CI_gid_b": ev["ci_gid"]["d_brier"],
                           "CI_date_b": ev["ci_date"]["d_brier"], "dLL": ev["d_ll"]})
        if "wind15_subset" in fr:
            ev = fr["wind15_subset"]
            rows_b.append({"fold": fn, "model": "WIND15_SUBSET_FULL", "n": ev["n"],
                           "hit": ev["hit_rate"], "brier_b": ev["brier_market"],
                           "brier_m": ev["brier_model"], "dBrier": ev["d_brier"],
                           "CI_gid_b": ev["ci_gid"]["d_brier"], "CI_date_b": ev["ci_date"]["d_brier"],
                           "dLL": ev["d_ll"]})
    md.append(_table(rows_b, ["fold", "model", "n", "hit", "brier_b", "brier_m", "dBrier", "CI_gid_b", "CI_date_b", "dLL"],
                     ["fold", "model", "n", "hit", "Brier straw", "Brier model", "dBrier", "CI gid", "CI date", "dLL"]))
else:
    md.append("- No historical pair (b) rows constructed.")
md.append("")
md.append("## F3 Dec-2026 real Kalshi asks (week 16 derived props)")
md.append("")
md.append(f"- Pair (a) F3 rows={len(F3A)}, games={F3A['gid'].nunique() if len(F3A) else 0}, "
          f"ET dates={F3A['et_date'].nunique() if len(F3A) else 0}, settled rows={len(f3_a_settled)}, "
          f"settled dates={f3_a_settled['et_date'].nunique() if len(f3_a_settled) else 0}; model={F3A_model}.")
if len(F3A):
    md.append(f"- Pair (a) pricing diagnostic: mean Kalshi-mid independent product={fmt(F3A['pB1_mid'].mean(),4)}, "
              f"mean model p={fmt(F3A['p_model'].mean(),4) if 'p_model' in F3A else '-'}, "
              f"mean combo ask (cut 1.0854)={fmt(F3A['combo_ask_cut'].mean(),4)}, "
              f"rows model p > combo ask={int((F3A['p_model'] > F3A['combo_ask_cut']).sum()) if 'p_model' in F3A else 0}.")
    if f3_a_roi:
        rr = []
        for lab, rs in f3_a_roi.items():
            rr.append({"label": lab, "n": rs.get("n"), "dates": rs.get("n_dates"),
                       "hit": None, "roi": rs.get("roi"), "CI_gid": rs.get("ci_gid"),
                       "CI_date": rs.get("ci_date"), "p_le0": rs.get("p_le0_cons"),
                       "claimable_15plus": rs.get("claimable_15plus")})
        md.append("")
        md.append(_table(rr, ["label", "n", "dates", "roi", "CI_gid", "CI_date", "p_le0", "claimable_15plus"],
                         ["cut", "n", "ET dates", "ROI post-fee", "CI gid", "CI date", "p(ROI<=0)", "claimable 15+"]))
else:
    md.append("- No F3 pair (a) rows constructed.")
md.append("")
md.append(f"- Pair (b) F3 high-wind rows={len(F3B)}, games={F3B['gid'].nunique() if len(F3B) else 0}, "
          f"settled rows={int(F3B['settled'].sum()) if len(F3B) else 0}; "
          f"primary latest-pregame high-wind games={audit['f3_high_wind_games']} "
          f"(rows={len(f3_b_panels['primary_latest_pregame'])}); "
          f"earliest-pregame snapshot high-wind games={audit['f3_high_wind_games_early_snapshot']} "
          f"(rows={len(f3_b_panels['sensitivity_earliest_pregame'])}); "
          f"12 of 16 games lack pregame weather in local snapshots.")
if len(F3B):
    md.append(f"- Pair (b) F3 detail: {F3B[['gid', 'team', 'qb', 'rb', 'qb_line', 'rb_line', 'pB1_mid', 'combo_ask_cut', 'wind_f3_mph']].to_dict('records')}")
md.append("")
md.append("## Multiplicity, frozen evaluator, gates")
md.append("")
md.append(f"- Formal tests={n_formal}, BH q<=0.05={n_bh}, Holm q<=0.05={n_holm}; "
          f"B=2000 gid/ET-date clustered bootstrap.")
md.append(f"- Pair (a) beats B1_market_close on both F1 & F2 both metrics: {gates['hist_pair_a_beats_B1_all_folds_both_metrics']}; "
          f"strict dual-baseline available={gates['strict_dual_baseline_F1_F2_available']}; "
          f"F3 real-ask ROI 15+ ET dates pass={gates['f3_pair_a_real_ask_roi_15plus_pass']}.")
md.append(f"- Frozen evaluator: {json.dumps(frozen)[:900]}")
md.append("- Note: frozen_evaluator `roi_post_fee` uses the B1 consensus probability as entry price for reproducibility only; it is NOT a real-ask ROI claim. blind_recompute result is a numeric reproduction check only.")
md.append(f"- Blind recompute: {json.dumps(blind)[:600]}")
md.append(f"- Gates: {json.dumps(gates)}")
md.append("")
md.append("## Artifacts / guardrails")
md.append("")
md.append(f"- Script: `{OUT_SCRIPT}`")
md.append(f"- JSON: `{json_path}`")
md.append(f"- MD: `{md_path}`")
md.append("- Temp prediction CSV/JSON dumps were deleted after frozen_evaluator/blind_recompute; no SQLite opened/written; no live wiring/bets/APIs/secrets; no git commit/push.")
md.append("")

with open(md_path, "w") as fh:
    fh.write("\n".join(md))
log(f"MD written: {md_path} ({os.path.getsize(md_path)/1024:.1f} KB)")

# ------------------------------------------------------------------ MASTER_FINDINGS append (5-line verified summary)

summary_lines = [
    f"<!-- FBQ-634 verified summary -->",
    f"1. **Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); pair(a) fav-RB1-YES/opp-RB1-NO and pair(b) wind>=15 QB-pass-NO/RB1-YES tested WF F1/F2 + F3 real Kalshi asks; formal tests={n_formal}, BH<=0.05={n_bh}, Holm<=0.05={n_holm}, B=2000 gid/ET-date clustered.",
    f"2. **Coverage:** book real-vig 2023-2025 rows={audit['book_rows']} (translated_main_fair used=0, overround mean={audit['book_overround_mean']:.4f}, fair==ask-decimal rate={audit['book_fair_eq_over_ask_rate']:.4f}); pair(a) n={len(PA)} (games={PA['gid'].nunique() if len(PA) else 0}); pair(b) n={len(PB)} (wind>=15 rows={int((PB['wind15']==1).sum()) if len(PB) else 0}); F3 global quote_time_log ET dates={f3_cov.get('quote_et_dates')}, rows={f3_cov.get('quote_rows')}, NFL prop quote rows={f3_cov.get('quote_nfl_player_prop_rows')}, results NFL rows={f3_cov.get('results_nfl_rows')}; derived Kalshi 2026 props 5 ET dates/16 games, settled games={audit['weekly_2026_week16_games']}; F3 NFL-prop 15+ date gate=False.",
    f"3. **Historical vs B1_market_close:** pair(a) hist beats B1 both folds both metrics={gates['hist_pair_a_beats_B1_all_folds_both_metrics']}; historical Kalshi mid absent and historical player_pass_yds real-vig quotes absent -> strict dual-baseline F1/F2 gate=False; pair(b) uses causal prior-pass strawman baseline only (claimable=False).",
    f"4. **F3 real asks / RFQ / maker:** F3 pair(a) n={len(F3A)} dates={F3A['et_date'].nunique() if len(F3A) else 0} settled={len(f3_a_settled)}; pair(b) primary high-wind rows={len(f3_b_panels['primary_latest_pregame'])} games={audit['f3_high_wind_games']}, early-snapshot sensitivity rows={len(f3_b_panels['sensitivity_earliest_pregame'])} games={audit['f3_high_wind_games_early_snapshot']} settled={int(F3B['settled'].sum()) if len(F3B) else 0}; 12/16 games lack weather; RFQ 2-leg NFL rows={rfq.get('two_leg_both_nfl_rows')} (H29 cut 1.0854 used, 1.0 sensitivity); shadow_sim NFL rows={shadow.get('shadow_nfl_rows')} -> maker claim=False.",
    f"5. **Artifacts/guardrails:** `research/freebuff_runs/{OUT_SCRIPT.name}`, `{json_path.name}`, `{md_path.name}`; frozen_evaluator+blind_recompute ran on F2 OOS pair(a) FULL (blind={blind.get('result')}); temp prediction dumps deleted; ET slate_date joins, Nov 28-29/DNP excluded, exact ceil taker fees, zero translated_main_fair/synthetic-ask rows, no SQLite/live wiring/bets/APIs/secrets/git push.",
]
try:
    existing = MASTER.read_text() if MASTER.exists() else ""
    if "FBQ-634 verified summary" not in existing:
        with open(MASTER, "a") as fh:
            fh.write("\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS.md appended (5-line summary)")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-634 summary; skipped")
except Exception as e:
    log(f"MASTER_FINDINGS append ERROR: {e}")

# ------------------------------------------------------------------ disk hygiene

try:
    if WORK.exists():
        shutil.rmtree(WORK)
        log("removed _fbq634_work temp directory")
except Exception as e:
    log(f"work cleanup error: {e}")

log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
    f"formal={n_formal} bh={n_bh} holm={n_holm}")
