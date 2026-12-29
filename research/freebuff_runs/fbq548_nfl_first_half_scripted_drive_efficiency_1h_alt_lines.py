#!/usr/bin/env python3
"""FBQ-548: NFL Coaching First-15 Scripted-Drive EPA Dispersion -> 1Q & 1H
Alt-Spread / Alt-Total & Early-Score Mispricing.

Research only. Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite opened.
All new files stay inside research/freebuff_runs/. Inputs (read-only derived files):
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2026.csv.gz
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
      (source=book_2023_2025 real-vig consensus_main; kalshi_2026 quotes no outcomes)
  - data/raw/nfl_games.csv (2023-2026 final scores and closing lines)
  - research/model_continuous/quote_time_log/log/*.parquet (DuckDB read-only)
  - research/forward_tracker/results.jsonl (audit only; 0 NFL rows)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py

Hypothesis:
  Elite offensive play-callers show persistent first-15 scripted-play EPA gaps over
  their full-game EPA, creating 1Q/1H vs full-game pricing divergence.

What is built:
  1. Strictly pre-game causal team/coach priors of first-15 scripted offensive EPA,
     scripted-vs-full EPA gap, scripted passing gap, within-script EPA dispersion,
     opening-drive EPA/TD tendency and success-rate gap from nflverse PBP 2023-2026.
  2. Persistence / ICC / tercile mechanism diagnostics on 1Q and 1H scoring, scoring
     margin and early-score rates (high-low coach scripted gap, game-clustered CIs).
  3. Historical F1/F2 walk-forward strictly vs real-vig B1_market_close (consensus_main,
     zero translated_main_fair rows): logit recalibration only (M_OFFSET), scripted
     features (M_SCRIPT), creative t2735u composites (M_T2735U), anchored LightGBM.
     B=2000 gid and ET-date clustered bootstrap, exact ceil taker fee, BH + Holm.
  4. PBP 1H/1Q full-game closing-line proxy WF (B1 from full-game spread/total close
     only) to test 1H/1Q residual mispricing directly where direct 1H quotes do not
     exist locally. Labeled as market-line proxy, not a direct 1H quote.
  5. Dec-2026 F3 real Kalshi audit and diagnostic full-game alt spread/total ladder
     (real asks, spread<=0.05, exact ceil fee, DNP excluded, ET slate_date, Nov 28-29
     excluded). No NFL 1Q/1H Kalshi markets exist locally -> F3 gate cannot certify.
  6. maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (0 NFL rows).
  7. frozen_evaluator.py + blind_recompute.py on M_T2735U pooled F1+F2 OOS band rows.

Local data limitations (reported, not hidden):
  - Local nflverse PBP covers 2023-2026 only (2018-2022 PBP not present locally).
  - Historical real-vig panel holds player props only; no historical 1H/1Q team prices.
  - F3 QTL NFL slice holds full-game spread/total/moneyline only on 11 ET dates and
    research/forward_tracker/results.jsonl has 0 NFL rows.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, LinearRegression

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq548_nfl_first_half_scripted_drive_efficiency_1h_alt_lines"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
TMP_PREDS = HERE / "_fbq548_tmp_oos_preds.parquet"

PBP_DIR = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 5482026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.35, 0.70
MIN_CELL_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = "America/New_York"
T0 = time.time()
LOG = []

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]

PRIOR_METRICS = [
    "script_gap", "script_gap_rest", "epa15_mean", "pass_gap", "epa_disp15",
    "opening_drive_td", "first_drive_epa", "success_gap", "pass15", "explosive15",
]
CORE_SCRIPT_METRICS = [
    "script_gap", "script_gap_rest", "epa15_mean", "pass_gap", "epa_disp15",
    "opening_drive_td", "first_drive_epa", "success_gap",
]
HIST_BASE_COLS = [
    "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
    "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "snap_pct_ewm5", "target_share_ewm5", "wopr_ewm5", "team_implied_total",
    "total_line", "spread_line", "team_spread", "abs_spread", "home_flag",
    "is_qb", "is_rb", "is_wr", "is_te", "dome", "roof_outdoors",
    "weekday_night", "team_rest", "games_played_prior", "line", "log_line",
]
# purely pre-game market line context for PBP 1H proxy (no 1H quotes exist)
PBP_B1_COLS = ["total_line", "spread_line", "abs_spread"]
PBP_SCRIPT_COLS = []
for _m in CORE_SCRIPT_METRICS:
    for _p in ("tm", "co"):
        PBP_SCRIPT_COLS += [f"diff_{_p}_{_m}", f"sum_{_p}_{_m}"]
PBP_SCRIPT_COLS += ["diff_avg_gap", "sum_avg_gap", "coach_minus_team_diff"]
PBP_CREAT_COLS = [
    "disp_sum_co", "disp_x_gap_diff", "gap_x_total", "gap_x_spread", "gap_sq",
    "open_td_diff", "pass_gap_diff", "success_gap_diff", "coach_team_disagree_gap",
    "gap_x_abs_spread",
]
HIST_TARGETS = [f"{mk}_{rung}" for mk in MARKETS for rung in ("main", "alt")]
VARIANT_ORDER = ["M_OFFSET", "M_SCRIPT", "M_T2735U", "M_LGBM"]
SCRIPT_VARIANTS = ["M_SCRIPT", "M_T2735U", "M_LGBM"]


def log(msg):
    m = f"[FBQ-548 {time.time()-T0:7.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


# No-overwrite guard: target reports must not be git-tracked.
for target in (OUT_JSON, OUT_MD):
    if target.exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(target)],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def tns(s):
    if not isinstance(s, str):
        return s
    s = s.strip().upper()
    return ALIAS.get(s, s)


def as_num(s):
    return pd.to_numeric(s, errors="coerce")


def ceil_fee_1c(ask, rate=TAKER):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-np.clip(z[pos], -60, 60)))
    ez = np.exp(np.clip(z[~pos], -60, 60))
    out[~pos] = ez / (1.0 + ez)
    return out


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((y - p) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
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


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(d)
    d, clusters = d[ok], clusters[ok]
    point = float(np.mean(d)) if len(d) else None
    if len(d) == 0:
        return point, [None, None], 1.0
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    csum = np.bincount(codes, weights=d, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1)
    den = ccnt[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, clusters = num[ok], den[ok], clusters[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_diff_groups(vals, group, clusters, B=B_BOOT, seed=SEED):
    """Difference mean(vals[group==1]) - mean(vals[group==0]) with cluster bootstrap."""
    vals = np.asarray(vals, float)
    grp = np.asarray(group, int)
    clusters = np.asarray(clusters)
    ok = np.isfinite(vals)
    vals, grp, clusters = vals[ok], grp[ok], clusters[ok]
    if len(vals) == 0 or grp.sum() == 0 or (1 - grp).sum() == 0:
        return None, [None, None], 1.0
    point = float(vals[grp == 1].mean() - vals[grp == 0].mean())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    n1 = np.bincount(codes, weights=(grp == 1).astype(float), minlength=C)
    s1 = np.bincount(codes, weights=vals * (grp == 1), minlength=C)
    n0 = np.bincount(codes, weights=(grp == 0).astype(float), minlength=C)
    s0 = np.bincount(codes, weights=vals * (grp == 0), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    N1 = n1[idx].sum(axis=1)
    N0 = n0[idx].sum(axis=1)
    m1 = np.where(N1 > 0, s1[idx].sum(axis=1) / np.maximum(N1, 1), np.nan)
    m0 = np.where(N0 > 0, s0[idx].sum(axis=1) / np.maximum(N0, 1), np.nan)
    draws = m1 - m0
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return x if math.isfinite(x) else None
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def write_json(obj):
    with open(OUT_JSON, "w") as fh:
        json.dump(jsonable(obj), fh, indent=2, allow_nan=False)


def fnum(x, nd=5):
    try:
        if x is None or not np.isfinite(float(x)):
            return "n/a"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "n/a"


def fpct(x):
    try:
        if x is None or not np.isfinite(float(x)):
            return "n/a"
        return f"{100.0 * float(x):+.2f}%"
    except Exception:
        return "n/a"


def ci_str(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fnum(ci[0])}, {fnum(ci[1])}]"


# ---------------------------------------------------------------------------
# 1. Load PBP 2023-2026 REG and build team-game scripted-drive features
# ---------------------------------------------------------------------------
con = duckdb.connect()
pbp_parts = []
for y in (2023, 2024, 2025, 2026):
    p = PBP_DIR / f"play_by_play_{y}.csv.gz"
    q = f"""
    SELECT game_id, play_id, game_date, season, week, season_type, qtr, game_half,
           posteam, defteam, posteam_type, play_type, epa, down, ydstogo, yardline_100,
           yards_gained, qb_kneel, qb_spike, pass_attempt, rush_attempt, interception,
           fumble_lost, touchdown, pass_length, air_yards, home_coach, away_coach,
           total_home_score, total_away_score, spread_line, total_line, home_score,
           away_score, drive, fixed_drive_result, drive_inside20, drive_ended_with_score,
           drive_play_count
    FROM read_csv_auto('{p}')
    WHERE season_type='REG' AND season={y}
    """
    d = con.execute(q).df()
    d["season"] = y
    pbp_parts.append(d)
con.close()
pbp = pd.concat(pbp_parts, ignore_index=True)
for c in ["season", "week", "qtr", "epa", "down", "ydstogo", "yardline_100",
          "yards_gained", "qb_kneel", "qb_spike", "pass_attempt", "rush_attempt",
          "interception", "fumble_lost", "touchdown", "air_yards", "total_home_score",
          "total_away_score", "spread_line", "total_line", "home_score", "away_score",
          "drive", "drive_inside20", "drive_ended_with_score", "drive_play_count"]:
    pbp[c] = as_num(pbp[c]) if c in pbp.columns else np.nan
pbp["posteam"] = pbp["posteam"].map(tns)
pbp["defteam"] = pbp["defteam"].map(tns)
pbp["game_id"] = pbp["game_id"].astype(str)
pbp["date"] = pd.to_datetime(pbp["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")
for c in ["qb_kneel", "qb_spike"]:
    pbp[c] = pbp[c].fillna(0.0)
log(f"PBP loaded: rows={len(pbp)} games={pbp.game_id.nunique()} seasons={sorted(pbp.season.unique().tolist())}")

# Game-level home/away/coach map
gt = pbp[pbp["posteam"].notna() & pbp["posteam_type"].isin(["home", "away"])][
    ["game_id", "posteam_type", "posteam", "home_coach", "away_coach", "game_date",
     "season", "week", "spread_line", "total_line", "home_score", "away_score"]
].copy()
home_map = gt[gt["posteam_type"] == "home"].drop_duplicates("game_id").set_index("game_id")["posteam"]
away_map = gt[gt["posteam_type"] == "away"].drop_duplicates("game_id").set_index("game_id")["posteam"]
gbase = gt.drop_duplicates("game_id").set_index("game_id")[
    ["game_date", "season", "week", "spread_line", "total_line", "home_score",
     "away_score", "home_coach", "away_coach"]].copy()
gbase["home"] = home_map.reindex(gbase.index)
gbase["away"] = away_map.reindex(gbase.index)
gbase["date"] = pd.to_datetime(gbase["game_date"], errors="coerce").dt.strftime("%Y-%m-%d")

# Quarter / half scoring from cumulative max scores
qq = pbp.groupby(["game_id", "qtr"], sort=False).agg(
    th=("total_home_score", "max"), ta=("total_away_score", "max")).reset_index()
qmap = {}
for gid, grp in qq.groupby("game_id", sort=False):
    grp = grp.sort_values("qtr")
    vals = {int(r.qtr): (r.th, r.ta) for r in grp.itertuples() if pd.notna(r.qtr)}
    if not vals:
        continue
    # cumulative scores at end of each quarter (carry forward)
    cum = {1: (0.0, 0.0)}
    last = (0.0, 0.0)
    for q in (1, 2, 3, 4):
        if q in vals and pd.notna(vals[q][0]) and pd.notna(vals[q][1]):
            last = vals[q]
        cum[q] = last
    q1h, q1a = cum[1]
    h1h, h1a = cum[2]
    qmap[gid] = (q1h, q1a, h1h, h1a)
qdf = pd.DataFrame([{"game_id": k, "q1_home": v[0], "q1_away": v[1],
                     "h1_home": v[2], "h1_away": v[3]} for k, v in qmap.items()])
gbase = gbase.reset_index().merge(qdf, on="game_id", how="left")
gbase["q1_total"] = gbase["q1_home"] + gbase["q1_away"]
gbase["h1_total"] = gbase["h1_home"] + gbase["h1_away"]
gbase["q1_margin"] = gbase["q1_home"] - gbase["q1_away"]
gbase["h1_margin"] = gbase["h1_home"] - gbase["h1_away"]
gbase["game_total"] = gbase["home_score"] + gbase["away_score"]
gbase["home_margin"] = gbase["home_score"] - gbase["away_score"]
gbase["q1_any_score"] = (gbase["q1_total"] > 0).astype(float)
gbase["home_q1_score"] = (gbase["q1_home"] > 0).astype(float)

# first team to score (by play sequence)
fsc = pbp.sort_values(["game_id", "play_id"]).copy()
fsc["tot"] = fsc["total_home_score"].fillna(0) + fsc["total_away_score"].fillna(0)
fsc = fsc[fsc["tot"] > 0].drop_duplicates("game_id").set_index("game_id")
gbase["first_score_home"] = np.where(
    gbase["game_id"].map(fsc["total_home_score"].fillna(0)) >
    gbase["game_id"].map(fsc["total_away_score"].fillna(0)), 1.0, 0.0)
gbase["first_score_home"] = gbase["first_score_home"].where(
    gbase["game_id"].isin(fsc.index), np.nan)

# Offensive scrimmage plays (exclude kneels/spikes), ordered by play_id
off = pbp[pbp["play_type"].isin(["pass", "run"]) & pbp["posteam"].notna()].copy()
off = off[~((off["qb_kneel"] == 1) | (off["qb_spike"] == 1))].copy()
off = off.sort_values(["game_id", "play_id"]).reset_index(drop=True)
off["play_seq"] = off.groupby(["game_id", "posteam"], sort=False).cumcount()
off["in15"] = (off["play_seq"] < 15).astype(float)
off["is_pass"] = (off["play_type"] == "pass").astype(float)
off["is_success"] = (off["epa"] > 0).astype(float)
off["is_explosive"] = (off["epa"] >= 1.0).astype(float)
off["drive_num"] = as_num(off["drive"])
off["drive_rank"] = off.groupby(["game_id", "posteam"], sort=False)["drive_num"].rank(method="dense")
off["is_first_drive"] = (off["drive_rank"] == 1).astype(float)
off["is_first3"] = (off["drive_rank"] <= 3).astype(float)
off["epa15"] = off["epa"] * off["in15"]
off["epa15_sq"] = off["epa15"] ** 2
off["pass15"] = off["is_pass"] * off["in15"]
off["pass15_sq"] = off["pass15"]
off["succ15"] = off["is_success"] * off["in15"]
off["expl15"] = off["is_explosive"] * off["in15"]
off["first_drive_epa"] = off["epa"] * off["is_first_drive"]
off["first3_epa"] = off["epa"] * off["is_first3"]
off["td15"] = off["touchdown"].fillna(0) * off["in15"]

agg = off.groupby(["game_id", "posteam"], sort=False).agg(
    n_plays=("epa", "size"), epa_sum=("epa", "sum"),
    n15=("in15", "sum"), epa15_sum=("epa15", "sum"), epa15_sq_sum=("epa15_sq", "sum"),
    pass_sum=("is_pass", "sum"), pass15_sum=("pass15", "sum"),
    succ_sum=("is_success", "sum"), succ15_sum=("succ15", "sum"),
    expl15_sum=("expl15", "sum"),
    first_drive_epa_sum=("first_drive_epa", "sum"),
    first_drive_n=("is_first_drive", "sum"),
    first3_epa_sum=("first3_epa", "sum"), first3_n=("is_first3", "sum"),
    td15_sum=("td15", "sum"),
    defteam=("defteam", "first"),
).reset_index()
agg["epa15_mean"] = np.where(agg["n15"] >= 8, agg["epa15_sum"] / agg["n15"].clip(lower=1), np.nan)
agg["epa_full_mean"] = agg["epa_sum"] / agg["n_plays"].clip(lower=1)
rest_n = agg["n_plays"] - agg["n15"]
agg["epa_rest_mean"] = np.where(rest_n > 0, (agg["epa_sum"] - agg["epa15_sum"]) / rest_n.clip(lower=1), np.nan)
agg["script_gap"] = agg["epa15_mean"] - agg["epa_full_mean"]
agg["script_gap_rest"] = agg["epa15_mean"] - agg["epa_rest_mean"]
agg["pass15"] = np.where(agg["n15"] > 0, agg["pass15_sum"] / agg["n15"].clip(lower=1), np.nan)
agg["pass_full"] = agg["pass_sum"] / agg["n_plays"].clip(lower=1)
agg["pass_gap"] = agg["pass15"] - agg["pass_full"]
agg["success15"] = np.where(agg["n15"] > 0, agg["succ15_sum"] / agg["n15"].clip(lower=1), np.nan)
agg["success_gap"] = agg["success15"] - agg["succ_sum"] / agg["n_plays"].clip(lower=1)
agg["explosive15"] = np.where(agg["n15"] > 0, agg["expl15_sum"] / agg["n15"].clip(lower=1), np.nan)
agg["epa_disp15"] = np.sqrt(np.maximum(
    np.where(agg["n15"] >= 8, agg["epa15_sq_sum"] / agg["n15"].clip(lower=1) - agg["epa15_mean"] ** 2, np.nan), 0.0))
agg["first_drive_epa"] = np.where(agg["first_drive_n"] > 0,
                                  agg["first_drive_epa_sum"] / agg["first_drive_n"].clip(lower=1), np.nan)
agg["first3_epa"] = np.where(agg["first3_n"] > 0,
                             agg["first3_epa_sum"] / agg["first3_n"].clip(lower=1), np.nan)
agg["early_td15"] = np.where(agg["n15"] > 0, agg["td15_sum"] / agg["n15"].clip(lower=1), np.nan)
# opening drive TD flag from first drive's fixed_drive_result
fd = off[off["is_first_drive"] == 1].copy()
fd["is_td"] = (fd["fixed_drive_result"].astype(str).str.strip() == "Touchdown").astype(float)
fd_td = fd.groupby(["game_id", "posteam"], sort=False)["is_td"].max().reset_index()
fd_td = fd_td.rename(columns={"is_td": "opening_drive_td"})
agg = agg.merge(fd_td, on=["game_id", "posteam"], how="left")
agg["opening_drive_td"] = agg["opening_drive_td"].fillna(0.0)
tg = agg.rename(columns={"posteam": "team"}).copy()
tg = tg.merge(gbase[["game_id", "date", "season", "week", "home", "away", "home_coach",
                     "away_coach", "spread_line", "total_line", "home_score", "away_score",
                     "home_margin", "game_total", "q1_home", "q1_away", "h1_home", "h1_away",
                     "q1_total", "h1_total", "q1_margin", "h1_margin", "q1_any_score",
                     "home_q1_score", "first_score_home"]],
              on="game_id", how="left")
tg["opponent"] = np.where(tg["team"] == tg["home"], tg["away"], tg["home"])
tg["is_home"] = (tg["team"] == tg["home"]).astype(float)
tg["coach"] = np.where(tg["is_home"] == 1, tg["home_coach"], tg["away_coach"])
tg["team_q1_pts"] = np.where(tg["is_home"] == 1, tg["q1_home"], tg["q1_away"])
tg["team_h1_pts"] = np.where(tg["is_home"] == 1, tg["h1_home"], tg["h1_away"])
tg["opp_h1_pts"] = np.where(tg["is_home"] == 1, tg["h1_away"], tg["h1_home"])
tg["team_h1_margin"] = np.where(tg["is_home"] == 1, tg["h1_margin"], -tg["h1_margin"])
tg["team_q1_scored"] = (tg["team_q1_pts"] > 0).astype(float)
tg["team_spread"] = np.where(tg["is_home"] == 1, tg["spread_line"], -tg["spread_line"])
tg["team_implied_total"] = tg["total_line"] / 2.0 - tg["team_spread"] / 2.0
log(f"team-game table rows={len(tg)} games={tg.game_id.nunique()} "
    f"script_gap_mean={np.nanmean(tg.script_gap):.4f} n15_med={np.nanmedian(tg.n15):.0f}")


# ---------------------------------------------------------------------------
# 2. Strictly pre-game causal priors (team & coach, date < current date only)
# ---------------------------------------------------------------------------
def add_causal_priors(df, key_col, metrics, prefix, K=6.0):
    d = df.copy()
    d["_rowid"] = np.arange(len(d))
    d = d.sort_values([key_col, "date", "game_id"]).reset_index(drop=True)
    # league running prior over strictly earlier dates
    date_means = d.groupby("date", sort=True)[metrics].mean()
    lg = date_means.shift(1).expanding(min_periods=1).mean()
    lg = lg.reindex(d["date"].to_numpy()).reset_index(drop=True)
    out = d[["_rowid", key_col, "date", "game_id"]].copy()
    grp = d.groupby(key_col, sort=False)
    n_prev = grp.cumcount().astype(float)
    out[f"{prefix}_n_prev"] = n_prev.to_numpy()
    cols = {}
    for m in metrics:
        s = d[m]
        cs = grp[m].cumsum()
        prev_sum = (cs - s.fillna(0.0)).to_numpy(float)
        n_valid = (grp[m].transform(lambda x: x.notna().cumsum()) - s.notna().astype(int)).to_numpy(float)
        lgm = lg[m].to_numpy(float) if m in lg.columns else np.zeros(len(d))
        lgm = np.where(np.isfinite(lgm), lgm, 0.0)
        cols[f"{prefix}_{m}"] = (prev_sum + K * lgm) / (n_valid + K)
        # prior dispersion of script_gap
        if m == "script_gap":
            sq = s ** 2
            csq = grp[m].transform(lambda x: (x ** 2).cumsum()).to_numpy(float)
            prev_sq = csq - sq.fillna(0.0).to_numpy(float)
            mean_m = cols[f"{prefix}_{m}"]
            var = np.maximum((prev_sq + K * 0.50) / (n_valid + K) - mean_m ** 2, 0.04)
            cols[f"{prefix}_script_sd"] = np.sqrt(var)
    for k, v in cols.items():
        out[k] = v
    return out.set_index("_rowid").sort_index()


tm_prior = add_causal_priors(tg, "team", PRIOR_METRICS, "tm", K=6.0)
co_prior = add_causal_priors(tg.assign(coach=tg["coach"].fillna("UNK")), "coach",
                             PRIOR_METRICS, "co", K=6.0)
team_prior = tg[["game_id", "date", "season", "team", "opponent", "coach", "is_home",
                 "home", "away", "team_spread", "team_implied_total", "spread_line",
                 "total_line"]].copy()
for c in tm_prior.columns:
    if c not in ("date", "game_id"):
        team_prior[c] = tm_prior[c].to_numpy()
for c in co_prior.columns:
    if c not in ("date", "game_id"):
        team_prior[c] = co_prior[c].to_numpy()
team_prior["tm_script_gap"] = as_num(team_prior["tm_script_gap"])
team_prior["co_script_gap"] = as_num(team_prior["co_script_gap"])
team_prior["avg_script_gap"] = 0.5 * (team_prior["tm_script_gap"].fillna(0.0) +
                                      team_prior["co_script_gap"].fillna(0.0))
team_prior["avg_epa15"] = 0.5 * (as_num(team_prior["tm_epa15_mean"]).fillna(0.0) +
                                 as_num(team_prior["co_epa15_mean"]).fillna(0.0))
team_prior["coach_minus_team_gap"] = team_prior["co_script_gap"] - team_prior["tm_script_gap"]
log(f"priors built: rows={len(team_prior)} avg_gap_mean={team_prior.avg_script_gap.mean():.4f}")


# ---------------------------------------------------------------------------
# 3. Mechanism diagnostics: persistence, dispersion/ICC, early-score terciles
# ---------------------------------------------------------------------------
def pearson(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 5:
        return None
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


mech = {}
seas_team = tg.groupby(["season", "team"], sort=False).agg(
    script_gap=("script_gap", "mean"), epa15=("epa15_mean", "mean"),
    pass_gap=("pass_gap", "mean"), epa_disp15=("epa_disp15", "mean"),
    opening_drive_td=("opening_drive_td", "mean"), n=("script_gap", "count")).reset_index()
seas_coach = tg.assign(coach=tg["coach"].fillna("UNK")).groupby(["season", "coach", "team"], sort=False).agg(
    script_gap=("script_gap", "mean"), n=("script_gap", "count")).reset_index()

corrs_team, corrs_coach = [], []
for s1, s2 in [(2023, 2024), (2024, 2025), (2025, 2026)]:
    a = seas_team[seas_team.season == s1].set_index("team")["script_gap"]
    b = seas_team[seas_team.season == s2].set_index("team")["script_gap"]
    j = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    corrs_team.append({"s1": s1, "s2": s2, "n_teams": int(len(j)),
                       "pearson": pearson(j["a"], j["b"])})
    ac = seas_coach[seas_coach.season == s1].set_index(["coach", "team"])["script_gap"]
    bc = seas_coach[seas_coach.season == s2].set_index(["coach", "team"])["script_gap"]
    jc = pd.concat([ac, bc], axis=1, keys=["a", "b"]).dropna()
    corrs_coach.append({"s1": s1, "s2": s2, "n_coach_team": int(len(jc)),
                        "pearson": pearson(jc["a"], jc["b"])})

# game-to-game persistence: prior vs current (n_prev>=4)
pers = team_prior[as_num(team_prior["tm_n_prev"]) >= 4].copy()
pers_oos = pers[pers["season"].isin([2024, 2025, 2026])]
persist_games = {
    "n": int(len(pers_oos)),
    "corr_prior_vs_current_team_gap": pearson(
        pers_oos["tm_script_gap"], tg.set_index(["game_id", "team"]).reindex(
            pd.MultiIndex.from_frame(pers_oos[["game_id", "team"]]))["script_gap"].to_numpy()),
    "corr_prior_vs_current_coach_gap": pearson(
        pers_oos["co_script_gap"], tg.set_index(["game_id", "team"]).reindex(
            pd.MultiIndex.from_frame(pers_oos[["game_id", "team"]]))["script_gap"].to_numpy()),
}
# variance decomposition / ICC of script_gap by coach-season and team-season
def icc(df, key):
    d = df.dropna(subset=["script_gap"]).copy()
    gm = d["script_gap"].mean()
    grp = d.groupby(key)["script_gap"]
    n_i = grp.size()
    means = grp.mean()
    ssb = float((n_i * (means - gm) ** 2).sum())
    ssw = float(((d["script_gap"] - d[key].map(means)) ** 2).sum())
    dfb = float(len(means) - 1)
    dfw = float(len(d) - len(means))
    if dfb <= 0 or dfw <= 0:
        return None
    msb, msw = ssb / dfb, ssw / dfw
    n0 = float((len(d) - (n_i ** 2).sum() / len(d)) / max(len(means) - 1, 1))
    return float((msb - msw) / (msb + (n0 - 1) * msw)) if (msb + (n0 - 1) * msw) > 0 else None

tg["coach_season"] = tg["coach"].astype(str) + "_" + tg["season"].astype(str)
tg["team_season"] = tg["team"].astype(str) + "_" + tg["season"].astype(str)
mech["persistence"] = {
    "team_season_corr": corrs_team,
    "coach_team_season_corr": corrs_coach,
    "game_prior_vs_current": persist_games,
    "icc_coach_season": icc(tg, "coach_season"),
    "icc_team_season": icc(tg, "team_season"),
    "within_game_epa_disp15_mean": float(np.nanmean(tg["epa_disp15"])),
    "coach_season_gap_sd": float(seas_coach.groupby("season")["script_gap"].std().mean()),
    "n_coaches": int(tg["coach"].nunique()),
}

# Tercile mechanism on OOS games with history (2024-2026): coach & team prior gap
gp = gbase.merge(team_prior[team_prior["is_home"] == 1].set_index("game_id")[
    ["co_script_gap", "tm_script_gap", "avg_script_gap", "co_epa_disp15", "co_pass_gap"]],
                 left_on="game_id", right_index=True, how="left")
gp = gp.rename(columns={"co_script_gap": "h_co_gap", "tm_script_gap": "h_tm_gap",
                        "avg_script_gap": "h_avg_gap", "co_epa_disp15": "h_disp",
                        "co_pass_gap": "h_pass_gap"})
ap = team_prior[team_prior["is_home"] == 0].set_index("game_id")[
    ["co_script_gap", "tm_script_gap", "avg_script_gap", "co_epa_disp15", "co_pass_gap"]]
ap = ap.rename(columns={"co_script_gap": "a_co_gap", "tm_script_gap": "a_tm_gap",
                        "avg_script_gap": "a_avg_gap", "co_epa_disp15": "a_disp",
                        "co_pass_gap": "a_pass_gap"})
gp = gp.merge(ap, left_on="game_id", right_index=True, how="left")
gp["gap_diff_coach"] = gp["h_co_gap"] - gp["a_co_gap"]
gp["gap_sum_coach"] = gp["h_co_gap"] + gp["a_co_gap"]
gp["gap_diff_avg"] = gp["h_avg_gap"] - gp["a_avg_gap"]
gp["gap_sum_avg"] = gp["h_avg_gap"] + gp["a_avg_gap"]
gp["h1_total_resid_vs_full_line"] = gp["h1_total"] - 0.5 * gp["total_line"]
gp["h1_margin_resid_vs_half_spread"] = gp["h1_margin"] - 0.5 * gp["spread_line"]
gp_oos = gp[(gp["season"].isin([2024, 2025, 2026])) & gp["gap_diff_avg"].notna()].copy()
if len(gp_oos) >= 30:
    lo_q, hi_q = gp_oos["gap_diff_avg"].quantile([1 / 3, 2 / 3])
    gp_oos["gap_group"] = np.where(gp_oos["gap_diff_avg"] >= hi_q, 1,
                                   np.where(gp_oos["gap_diff_avg"] <= lo_q, 0, -1))
    sub = gp_oos[gp_oos["gap_group"] >= 0]
    terc = {}
    for col in ["q1_total", "h1_total", "h1_margin", "home_margin", "game_total",
                "h1_total_resid_vs_full_line", "h1_margin_resid_vs_half_spread",
                "home_q1_score", "q1_any_score"]:
        vals = as_num(sub[col]).to_numpy(float)
        grp = (sub["gap_group"] == 1).to_numpy(int)
        eff, ci, ple0 = boot_diff_groups(vals, grp, sub["game_id"].astype(str).to_numpy(),
                                         B=B_BOOT, seed=SEED + 100 + len(terc))
        terc[col] = {"high_mean": float(np.nanmean(vals[grp == 1])) if (grp == 1).any() else None,
                     "low_mean": float(np.nanmean(vals[grp == 0])) if (grp == 0).any() else None,
                     "diff_high_minus_low": eff, "ci95_game": ci, "p_le0": ple0}
    # team-game early scoring by own coach script gap prior
    tgo = tg[(tg["season"].isin([2024, 2025, 2026]))].merge(
        team_prior[["game_id", "team", "co_script_gap", "tm_script_gap", "avg_script_gap"]],
        on=["game_id", "team"], how="left", suffixes=("", "_p"))
    if tgo["co_script_gap"].notna().sum() >= 30:
        q1, q2 = tgo["co_script_gap"].quantile([1 / 3, 2 / 3])
        tgo["grp"] = np.where(tgo["co_script_gap"] >= q2, 1, np.where(tgo["co_script_gap"] <= q1, 0, -1))
        ts = tgo[tgo["grp"] >= 0]
        terc_team = {}
        for col in ["team_q1_pts", "team_h1_pts", "team_h1_margin", "team_q1_scored"]:
            vals = as_num(ts[col]).to_numpy(float)
            grp = (ts["grp"] == 1).to_numpy(int)
            eff, ci, ple0 = boot_diff_groups(vals, grp, ts["game_id"].astype(str).to_numpy(),
                                             B=B_BOOT, seed=SEED + 200 + len(terc_team))
            terc_team[col] = {"high_mean": float(np.nanmean(vals[grp == 1])),
                              "low_mean": float(np.nanmean(vals[grp == 0])),
                              "diff_high_minus_low": eff, "ci95_game": ci, "p_le0": ple0}
        mech["tercile_team_coach_gap"] = {"n": int(len(ts)), **terc_team}
    mech["tercile_game_gap_diff"] = {"n": int(len(sub)), "n_high": int((sub.gap_group == 1).sum()),
                                     "n_low": int((sub.gap_group == 0).sum()), **terc}


# ---------------------------------------------------------------------------
# 4. Historical real-vig panel (book_2023_2025 consensus_main, real vig only)
# ---------------------------------------------------------------------------
schema_cols = set(pd.read_parquet(CLEAN).columns) if False else set()
con = duckdb.connect()
schema_cols = set(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{CLEAN}')").df()["column_name"].tolist())
clean_cols = ["event_id", "market", "player", "line", "gid", "date", "actual", "y", "books",
              "market_p", "over_decimal", "under_decimal", "nfl_season", "target_week",
              "modal", "alt_dir", "source", "team", "opponent", "home_flag", "home_team",
              "away_team", "spread_line", "total_line", "roof", "surface", "temp", "wind",
              "div_game", "home_rest", "away_rest", "weekday", "team_rest",
              "team_implied_total", "abs_spread", "is_favorite", "abs_spread_ge7",
              "abs_spread_ge10", "dome", "roof_outdoors", "weekday_night",
              "games_played_prior", "position", "is_qb", "is_rb", "is_wr", "is_te",
              "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
              "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
              "snap_pct_ewm5", "target_share_ewm5", "wopr_ewm5"]
clean_cols = [c for c in clean_cols if c in schema_cols]
clean = pd.read_parquet(CLEAN, columns=clean_cols)
con.close()
panel = clean[clean["source"].astype(str) == "book_2023_2025"].copy()
log(f"clean parquet rows={len(clean)} hist real-vig rows={len(panel)}")
for c in ["line", "actual", "y", "market_p", "over_decimal", "under_decimal", "temp", "wind",
          "total_line", "spread_line", "team_implied_total", "team_spread", "abs_spread",
          "home_flag", "div_game", "weekday_night", "team_rest", "dome", "roof_outdoors",
          "nfl_season", "is_qb", "is_rb", "is_wr", "is_te", "games_played_prior",
          "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
          "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
          "snap_pct_ewm5", "target_share_ewm5", "wopr_ewm5"]:
    if c in panel.columns:
        panel[c] = as_num(panel[c])
panel["gid"] = panel["gid"].astype(str)
panel["team"] = panel["team"].map(tns)
panel["opponent"] = panel["opponent"].map(tns)
panel["date_et"] = pd.to_datetime(panel["date"], errors="coerce").dt.strftime("%Y-%m-%d")
panel["market"] = panel["market"].astype(str)
panel["ask"] = 1.0 / as_num(panel["over_decimal"])
panel["market_p"] = as_num(panel["market_p"])
panel["y"] = as_num(panel["y"])
panel["vig"] = panel["ask"] - panel["market_p"]
panel["rung_group"] = np.where(panel["modal"].fillna(0).astype(bool), "main", "alt")
panel["is_pass_market"] = panel["market"].isin(["player_receptions", "player_reception_yds"]).astype(float)
panel["log_line"] = np.log1p(np.clip(as_num(panel["line"]).fillna(0), 0, None))
panel = panel[panel["y"].notna() & panel["ask"].gt(0) & panel["ask"].lt(1) &
              panel["market_p"].between(1e-3, 1 - 1e-3) &
              panel["line"].notna() & panel["vig"].le(0.05)].copy()
log(f"hist panel rows={len(panel)} seasons={panel.nfl_season.value_counts().sort_index().to_dict()} "
    f"markets={panel.market.value_counts().to_dict()} rungs={panel.rung_group.value_counts().to_dict()} "
    f"translated_main_fair_used=0")

# merge team/coach scripted priors (own and opponent)
tp_cols = ["game_id", "team", "opponent"] + \
          [c for c in team_prior.columns if c.startswith(("tm_", "co_", "avg_", "coach_minus"))]
tp_own = team_prior[tp_cols].copy()
own_rename = {c: f"own_{c}" for c in tp_cols if c not in ("game_id", "team")}
own_rename["game_id"] = "gid"
own_rename["team"] = "team"
panel = panel.merge(tp_own.rename(columns=own_rename), on=["gid", "team"], how="left")
tp_opp = team_prior[tp_cols].copy()
opp_rename = {c: f"opp_{c}" for c in tp_cols if c not in ("game_id", "team")}
opp_rename["game_id"] = "gid"
opp_rename["team"] = "opponent"
panel = panel.merge(tp_opp.rename(columns=opp_rename), on=["gid", "opponent"], how="left")

SCRIPT_FEATS = []
for m in PRIOR_METRICS:
    SCRIPT_FEATS += [f"own_tm_{m}", f"own_co_{m}", f"opp_tm_{m}", f"opp_co_{m}"]
SCRIPT_FEATS += ["own_tm_script_sd", "own_co_script_sd", "own_coach_minus_team_gap"]
SCRIPT_FEATS = [c for c in SCRIPT_FEATS if c in panel.columns]
# add emitter sd feature names if absent (ensure present)
for extra in ["own_tm_script_sd", "own_co_script_sd", "own_coach_minus_team_gap"]:
    if extra not in panel.columns:
        panel[extra] = 0.0
if "own_tm_script_sd" not in SCRIPT_FEATS:
    SCRIPT_FEATS += ["own_tm_script_sd", "own_co_script_sd", "own_coach_minus_team_gap"]
for c in SCRIPT_FEATS:
    panel[c] = as_num(panel[c])
# base columns present
HIST_BASE = [c for c in HIST_BASE_COLS if c in panel.columns]
for c in HIST_BASE:
    panel[c] = as_num(panel[c])
log(f"hist panel merged priors: matched own_tm_script_gap={panel['own_tm_script_gap'].notna().mean():.3f}")

HIST_CREAT = [
    "script_gap_x_line", "script_gap_x_total", "script_gap_x_pass_market",
    "script_gap_x_targets", "script_gap_x_carries", "script_gap_x_rest",
    "disp_x_gap", "coach_disp_x_gap", "script_edge_x_abs_spread",
    "script_gap_x_implied", "pass_gap_x_pass_market", "open_td_x_gap",
    "script_gap_x_home", "coach_team_disagree_x_disp", "script_gap_resid_lg",
]


def prep_hist_features(df, train_df):
    d = df.copy()
    med_line = float(as_num(train_df["line"]).median()) if as_num(train_df["line"]).notna().any() else 30.0
    med_tot = float(as_num(train_df["total_line"]).median()) if as_num(train_df["total_line"]).notna().any() else 45.0
    med_rest = float(as_num(train_df["team_rest"]).median()) if as_num(train_df["team_rest"]).notna().any() else 7.0
    line = as_num(d["line"]).fillna(med_line)
    tot = as_num(d["total_line"]).fillna(med_tot)
    rest = as_num(d["team_rest"]).fillna(med_rest)
    tg = as_num(d["own_tm_script_gap"]).fillna(0.0)
    cg = as_num(d["own_co_script_gap"]).fillna(0.0)
    og = as_num(d["opp_tm_script_gap"]).fillna(0.0)
    disp = as_num(d["own_co_epa_disp15"]).fillna(np.nanmedian(as_num(train_df["own_co_epa_disp15"]))) if "own_co_epa_disp15" in d.columns else pd.Series(0.0, index=d.index)
    disp = as_num(disp).fillna(0.0)
    d["script_gap_x_line"] = tg * (line - med_line)
    d["script_gap_x_total"] = tg * (tot - med_tot)
    d["script_gap_x_pass_market"] = tg * as_num(d["is_pass_market"]).fillna(0.0)
    d["script_gap_x_targets"] = tg * as_num(d.get("targets_ewm5", 0)).fillna(0.0).clip(0, 20)
    d["script_gap_x_carries"] = tg * as_num(d.get("carries_ewm5", 0)).fillna(0.0).clip(0, 30)
    d["script_gap_x_rest"] = tg * (rest - med_rest)
    d["disp_x_gap"] = disp * tg
    d["coach_disp_x_gap"] = cg * disp
    d["script_edge_x_abs_spread"] = (tg - og) * as_num(d["abs_spread"]).fillna(3.0)
    d["script_gap_x_implied"] = tg * (as_num(d["team_implied_total"]).fillna(tot / 2) - tot / 2.0)
    d["pass_gap_x_pass_market"] = as_num(d["own_tm_pass_gap"]).fillna(0.0) * as_num(d["is_pass_market"]).fillna(0.0)
    d["open_td_x_gap"] = as_num(d["own_co_opening_drive_td"]).fillna(0.0) * cg
    d["script_gap_x_home"] = tg * as_num(d["home_flag"]).fillna(0.0)
    d["coach_team_disagree_x_disp"] = as_num(d["own_coach_minus_team_gap"]).fillna(0.0) * disp
    d["script_gap_resid_lg"] = cg - 0.0
    for c in HIST_BASE + SCRIPT_FEATS + HIST_CREAT:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = as_num(d[c]).fillna(0.0)
    d["logit_market"] = logit(d["market_p"].to_numpy(float))
    return d


FEAT_SETS_HIST = {
    "M_OFFSET": ["logit_market"],
    "M_SCRIPT": ["logit_market"] + HIST_BASE + SCRIPT_FEATS,
    "M_T2735U": ["logit_market"] + HIST_BASE + SCRIPT_FEATS + HIST_CREAT,
}

# ---- model helpers ----
try:
    import lightgbm as lgb
    HAS_LGBM = True
except Exception:
    HAS_LGBM = False
LGBM_PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=15, min_data_in_leaf=40,
                   feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
                   verbosity=-1, seed=SEED, deterministic=True, num_threads=2)


def fit_logit(tr, cols, C=0.1, equalize=True, ycol="y"):
    X = tr[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    keep = np.where(~np.all(np.isnan(X), axis=0) & (np.nanstd(X, axis=0) > 1e-12))[0]
    if len(keep) == 0:
        keep = np.array([0])
    med = np.nanmedian(X[:, keep], axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xk = np.where(np.isnan(X[:, keep]), med, X[:, keep])
    mu = Xk.mean(axis=0)
    sd = Xk.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xk - mu) / sd, -8.0, 8.0)
    sw = None
    if equalize and "gid" in tr.columns:
        cnt = tr.groupby("gid")[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, tr[ycol].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "keep": keep, "med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    Xk = X[:, model["keep"]]
    Xk = np.where(np.isnan(Xk), model["med"], Xk)
    Z = np.clip((Xk - model["mu"]) / model["sd"], -8.0, 8.0)
    return np.clip(model["lr"].predict_proba(Z)[:, 1], 1e-4, 1.0 - 1e-4)


def fit_lgbm_anchored(tr, cols):
    X = tr[cols].apply(as_num).to_numpy(float)
    y = tr["y"].to_numpy(float)
    anchor = tr["logit_market"].to_numpy(float)
    ds = lgb.Dataset(X, label=y, init_score=anchor,
                     feature_name=[re.sub(r"[^a-zA-Z0-9_]", "_", c) for c in cols],
                     free_raw_data=False)
    booster = lgb.train(LGBM_PARAMS, ds, num_boost_round=200)
    return {"cols": cols, "booster": booster}


def pred_lgbm_anchored(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float)
    anchor = df["logit_market"].to_numpy(float)
    return sigmoid(anchor + model["booster"].predict(X))


# ---------------------------------------------------------------------------
# 5. F1/F2 historical walk-forward vs real-vig B1_market_close
# ---------------------------------------------------------------------------
formal_cells = []
oos_primary = []
hist_targets_meta = {}
hist_cells = []

fold_specs = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
for fold, train_seasons, test_season in fold_specs:
    gids_tr = set(panel[panel["nfl_season"].isin(train_seasons)]["gid"])
    gids_te = set(panel[panel["nfl_season"] == test_season]["gid"])
    overlap = len(gids_tr & gids_te)
    log(f"hist {fold}: train={train_seasons} test={test_season} gid_overlap={overlap}")
    for mk in MARKETS:
        for rung in ("main", "alt"):
            target = f"{mk}_{rung}"
            base = panel[(panel["market"] == mk) & (panel["rung_group"] == rung)].copy()
            tr0 = base[base["nfl_season"].isin(train_seasons)].copy()
            te0 = base[base["nfl_season"] == test_season].copy()
            if len(tr0) < 50 or len(te0) < MIN_CELL_N:
                continue
            tr = prep_hist_features(tr0, tr0)
            te = prep_hist_features(te0, tr0)
            y_tr = tr["y"].to_numpy(float)
            y_te = te["y"].to_numpy(float)
            pm_te = np.clip(te["market_p"].to_numpy(float), 1e-6, 1 - 1e-6)
            gid_cl = te["gid"].astype(str).to_numpy()
            date_cl = te["date_et"].astype(str).to_numpy()
            ask_all = as_num(te["ask"]).to_numpy(float)
            fee_all = ceil_fee_1c(ask_all)
            band_mask = (ask_all >= BAND_LO - 1e-9) & (ask_all <= BAND_HI + 1e-9)
            hist_targets_meta[target] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                                         "n_band": int(band_mask.sum())}
            for vname in VARIANT_ORDER:
                if vname == "M_LGBM" and not HAS_LGBM:
                    continue
                cols = FEAT_SETS_HIST.get(vname) or FEAT_SETS_HIST["M_T2735U"]
                if vname == "M_LGBM":
                    mdl = fit_lgbm_anchored(tr, cols)
                    p_all = np.clip(pred_lgbm_anchored(mdl, te), 1e-4, 1 - 1e-4)
                else:
                    mdl = fit_logit(tr, cols, C=0.1, equalize=True, ycol="y")
                    p_all = pred_logit(mdl, te)
                bm, bmod = brier(pm_te, y_te), brier(p_all, y_te)
                lm, lmod = logloss(pm_te, y_te), logloss(p_all, y_te)
                d_brier = (y_te - pm_te) ** 2 - (y_te - p_all) ** 2
                pmm = np.clip(pm_te, 1e-6, 1 - 1e-6)
                pmod = np.clip(p_all, 1e-6, 1 - 1e-6)
                d_ll = (-(y_te * np.log(pmm) + (1 - y_te) * np.log(1 - pmm))) - \
                       (-(y_te * np.log(pmod) + (1 - y_te) * np.log(1 - pmod)))
                for metric, d_, base_m, mod_m in [("brier", d_brier, bm, bmod),
                                                   ("logloss", d_ll, lm, lmod)]:
                    for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                        eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT,
                                                        seed=SEED + 500 + len(formal_cells))
                        cell = {"family": "hist_b1", "fold": fold, "target": target,
                                "variant": vname, "metric": metric, "cluster": clname,
                                "n": int(len(y_te)), "market_metric": float(base_m),
                                "model_metric": float(mod_m), "effect": float(eff),
                                "ci95": ci, "p_one_sided": float(ple0)}
                        formal_cells.append(cell)
                        hist_cells.append(cell)
                # selection ROI in 35-70c band
                te_b = te[band_mask].copy()
                if len(te_b) == 0:
                    continue
                p_b = p_all[band_mask]
                y_b = y_te[band_mask]
                ask_b = ask_all[band_mask]
                fee_b = fee_all[band_mask]
                sel = p_b >= (ask_b + fee_b)
                num_sel = y_b[sel] - ask_b[sel] - fee_b[sel]
                den_sel = ask_b[sel] + fee_b[sel]
                gid_b = gid_cl[band_mask]
                date_b = date_cl[band_mask]
                for clname, clvals in [("gid", gid_b), ("date_et", date_b)]:
                    roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT,
                                               seed=SEED + 1500 + len(formal_cells))
                    formal_cells.append({
                        "family": "selection_roi", "fold": fold, "target": target,
                        "variant": vname, "metric": "roi_post_fee_1contract",
                        "cluster": clname, "n": int(len(y_b)), "n_selected": int(sel.sum()),
                        "hit_rate_selected": float(y_b[sel].mean()) if sel.sum() else None,
                        "effect": roi, "ci95": ci,
                        "p_one_sided": float(ple0) if roi is not None else 1.0,
                    })
                if vname == "M_T2735U":
                    oos_primary.append(pd.DataFrame({
                        "fold": fold, "target": target, "gid": gid_b,
                        "date_et": date_b, "y": y_b, "market_p": pm_te[band_mask],
                        "p_model": p_b, "ask": ask_b, "fee": fee_b, "selected": sel,
                        "line": as_num(te_b["line"]).to_numpy(float),
                    }))
log(f"hist eval done: formal cells so far={len(formal_cells)} oos primary rows={sum(len(x) for x in oos_primary)}")


# ---------------------------------------------------------------------------
# 6. PBP 1H/1Q full-game-closing-line proxy WF (B1 from full-game lines only)
# ---------------------------------------------------------------------------
gp = gbase.copy()
home_tp = team_prior[team_prior["is_home"] == 1].set_index("game_id")
away_tp = team_prior[team_prior["is_home"] == 0].set_index("game_id")
for p in ("tm", "co"):
    for m in CORE_SCRIPT_METRICS:
        gp[f"h_{p}_{m}"] = home_tp[f"{p}_{m}"].reindex(gp["game_id"]).to_numpy()
        gp[f"a_{p}_{m}"] = away_tp[f"{p}_{m}"].reindex(gp["game_id"]).to_numpy()
        gp[f"diff_{p}_{m}"] = gp[f"h_{p}_{m}"] - gp[f"a_{p}_{m}"]
        gp[f"sum_{p}_{m}"] = gp[f"h_{p}_{m}"] + gp[f"a_{p}_{m}"]
gp["h_avg_gap"] = 0.5 * (gp["h_tm_script_gap"].fillna(0) + gp["h_co_script_gap"].fillna(0))
gp["a_avg_gap"] = 0.5 * (gp["a_tm_script_gap"].fillna(0) + gp["a_co_script_gap"].fillna(0))
gp["diff_avg_gap"] = gp["h_avg_gap"] - gp["a_avg_gap"]
gp["sum_avg_gap"] = gp["h_avg_gap"] + gp["a_avg_gap"]
gp["coach_minus_team_diff"] = (gp["h_co_script_gap"] - gp["h_tm_script_gap"]) - \
                              (gp["a_co_script_gap"] - gp["a_tm_script_gap"])
gp["disp_sum_co"] = gp["h_co_epa_disp15"].fillna(0) + gp["a_co_epa_disp15"].fillna(0)
gp["disp_x_gap_diff"] = gp["diff_avg_gap"] * gp["disp_sum_co"]
med_tot = float(as_num(gp["total_line"]).median())
med_spr = float(as_num(gp["spread_line"]).median())
gp["gap_x_total"] = gp["diff_avg_gap"] * (as_num(gp["total_line"]).fillna(med_tot) - med_tot)
gp["gap_x_spread"] = gp["diff_avg_gap"] * (as_num(gp["spread_line"]).fillna(med_spr) - med_spr)
gp["gap_sq"] = gp["diff_avg_gap"] ** 2
gp["open_td_diff"] = gp["h_co_opening_drive_td"].fillna(0) - gp["a_co_opening_drive_td"].fillna(0)
gp["pass_gap_diff"] = gp["diff_co_pass_gap"].fillna(0)
gp["success_gap_diff"] = gp["diff_co_success_gap"].fillna(0)
gp["coach_team_disagree_gap"] = gp["coach_minus_team_diff"].fillna(0)
gp["abs_spread"] = np.maximum(as_num(gp["spread_line"]).abs(), 0.0)
gp["gap_x_abs_spread"] = gp["diff_avg_gap"] * gp["abs_spread"].fillna(3.0)

# binary 1Q/1H targets at fixed market-line fractions
gp["y_H1_OVER"] = np.where(gp["total_line"].notna() & gp["h1_total"].notna(),
                           (gp["h1_total"] > 0.5 * gp["total_line"]).astype(float), np.nan)
gp["y_Q1_OVER"] = np.where(gp["total_line"].notna() & gp["q1_total"].notna(),
                           (gp["q1_total"] > 0.25 * gp["total_line"]).astype(float), np.nan)
gp["y_H1_HOME_COVER"] = np.where(gp["spread_line"].notna() & gp["h1_margin"].notna(),
                                 (gp["h1_margin"] > 0.5 * gp["spread_line"]).astype(float), np.nan)
gp["y_H1_HOME_LEAD"] = np.where(gp["h1_margin"].notna(), (gp["h1_margin"] > 0).astype(float), np.nan)
gp["y_HOME_Q1_SCORE"] = np.where(gp["q1_home"].notna(), (gp["q1_home"] > 0).astype(float), np.nan)
gp["y_EARLY_HOME_SCORE_FIRST"] = as_num(gp["first_score_home"])
PBP_TARGETS = ["H1_OVER", "Q1_OVER", "H1_HOME_COVER", "H1_HOME_LEAD",
               "HOME_Q1_SCORE", "EARLY_HOME_SCORE_FIRST"]
PBP_FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025), ("F3P", [2023, 2024, 2025], 2026)]
pbp_summary = {}
for target in PBP_TARGETS:
    ycol = f"y_{target}"
    d = gp[gp[ycol].notna() & gp["total_line"].notna() & gp["spread_line"].notna()].copy()
    for fold, train_seasons, test_season in PBP_FOLDS:
        tr = d[d["season"].isin(train_seasons)].copy()
        te = d[d["season"] == test_season].copy()
        if len(tr) < 80 or len(te) < 20:
            continue
        for c in PBP_B1_COLS + PBP_SCRIPT_COLS + PBP_CREAT_COLS:
            if c not in tr.columns:
                tr[c] = 0.0
            if c not in te.columns:
                te[c] = 0.0
            tr[c] = as_num(tr[c]).fillna(0.0)
            te[c] = as_num(te[c]).fillna(0.0)
        y_tr = as_num(tr[ycol]).to_numpy(float)
        y_te = as_num(te[ycol]).to_numpy(float)
        b1 = fit_logit(tr, PBP_B1_COLS, C=0.5, equalize=False, ycol=ycol)
        p_b1 = pred_logit(b1, te)
        variants = {
            "M_SCRIPT": fit_logit(tr, PBP_B1_COLS + PBP_SCRIPT_COLS, C=0.1, equalize=False, ycol=ycol),
            "M_T2735U": fit_logit(tr, PBP_B1_COLS + PBP_SCRIPT_COLS + PBP_CREAT_COLS,
                                  C=0.1, equalize=False, ycol=ycol),
        }
        rec = {"n_train": int(len(tr)), "n_test": int(len(te)),
               "base_rate_test": float(y_te.mean()),
               "brier_b1": brier(p_b1, y_te), "logloss_b1": logloss(p_b1, y_te),
               "variants": {}}
        gid_cl = te["game_id"].astype(str).to_numpy()
        date_cl = te["date"].astype(str).to_numpy()
        for vname, mdl in variants.items():
            p_mod = pred_logit(mdl, te)
            bm, bmod = brier(p_b1, y_te), brier(p_mod, y_te)
            lm, lmod = logloss(p_b1, y_te), logloss(p_mod, y_te)
            d_brier = (y_te - p_b1) ** 2 - (y_te - p_mod) ** 2
            pmm = np.clip(p_b1, 1e-6, 1 - 1e-6)
            pmod = np.clip(p_mod, 1e-6, 1 - 1e-6)
            d_ll = (-(y_te * np.log(pmm) + (1 - y_te) * np.log(1 - pmm))) - \
                   (-(y_te * np.log(pmod) + (1 - y_te) * np.log(1 - pmod)))
            rec["variants"][vname] = {"brier_model": bmod, "logloss_model": lmod,
                                      "delta_brier": bm - bmod, "delta_logloss": lm - lmod}
            for metric, d_, base_m, mod_m in [("brier", d_brier, bm, bmod),
                                               ("logloss", d_ll, lm, lmod)]:
                for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT,
                                                    seed=SEED + 2500 + len(formal_cells))
                    cell = {"family": "pbp_1h_b1" if fold in ("F1", "F2") else "pbp_1h_b1_2026diag",
                            "fold": fold, "target": target, "variant": vname,
                            "metric": metric, "cluster": clname, "n": int(len(y_te)),
                            "market_metric": float(base_m), "model_metric": float(mod_m),
                            "effect": float(eff), "ci95": ci, "p_one_sided": float(ple0)}
                    formal_cells.append(cell)
        pbp_summary[f"{fold}|{target}"] = rec
log(f"PBP 1H/1Q proxy eval done: folds={len(pbp_summary)} formal cells so far={len(formal_cells)}")


# ---------------------------------------------------------------------------
# 7. F3 Dec-2026 real Kalshi audit + diagnostic full-game alt ladder
# ---------------------------------------------------------------------------
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS snapshot_et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_excl = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}', '%m-%d') IN ('11-28','11-29')"""
qa_excl = con.execute(q_excl).fetchdf().iloc[0].to_dict()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT game_id) AS games,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE '{ET}')::DATE) AS et_dates
 FROM read_parquet('{QTL_GLOB}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()
q_nfl_1h = f"""SELECT count(*) n FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE sport='NFL' AND (upper(series) LIKE '%1H%' OR upper(series) LIKE '%Q1%'
   OR upper(series) LIKE '%HALF%' OR upper(series) LIKE '%QUARTER%'
   OR upper(kalshi_title) LIKE '%1ST HALF%' OR upper(kalshi_title) LIKE '%FIRST HALF%'
   OR upper(kalshi_title) LIKE '%1ST QUARTER%' OR upper(kalshi_title) LIKE '%FIRST QUARTER%')"""
nfl_1h_market_rows = int(con.execute(q_nfl_1h).fetchone()[0])
q_f3 = f"""
 SELECT ticker, series, market_type, game_key, game_id, line, side,
        bid, ask, yes_bid, yes_ask, no_bid, no_ask,
        snapshot_id, snapshot_ts_utc, game_start_utc, minutes_to_tip,
        kalshi_title, yes_sub_title,
        CAST(timezone('{ET}', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
 FROM read_parquet('{QTL_GLOB}', union_by_name=true)
 WHERE sport='NFL' AND series IN ('KXNFLSPREAD','KXNFLTOTAL')
   AND pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
   AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
   AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
   AND side IN ('yes','no')
"""
f3q = con.execute(q_f3).fetchdf()
con.close()
f3q["sd"] = pd.to_datetime(f3q["sd"]).dt.strftime("%Y-%m-%d")
f3q = f3q[~f3q["sd"].str[5:].isin(list(NOV_EXCL))].copy()
for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
    f3q[c] = as_num(f3q[c])
f3q["side_l"] = f3q["side"].astype(str).str.lower()
f3q["mid_side"] = (f3q["bid"] + f3q["ask"]) / 2.0
piv = f3q.pivot_table(index=["ticker", "snapshot_id"], columns="side_l",
                      values="mid_side", aggfunc="mean").reset_index()
if "yes" in piv.columns and "no" in piv.columns:
    tot = piv["yes"] + piv["no"]
    piv["p_yes_devig"] = np.where(tot > 0, piv["yes"] / tot, np.nan)
else:
    piv["p_yes_devig"] = np.nan
f3q = f3q.merge(piv[["ticker", "snapshot_id", "p_yes_devig"]], on=["ticker", "snapshot_id"], how="left")
f3q["p_mkt_snap"] = np.where(f3q["side_l"] == "yes", f3q["p_yes_devig"], 1.0 - f3q["p_yes_devig"])
f3q["p_mkt_snap"] = f3q["p_mkt_snap"].where(f3q["p_mkt_snap"].notna(), f3q["mid_side"]).clip(0.01, 0.99)


def pick_snapshot(df, target_min=30.0):
    inw = df[(df["minutes_to_tip"] > 10) & (df["minutes_to_tip"] <= 120)].copy()
    if len(inw):
        inw["dev"] = (inw["minutes_to_tip"] - target_min).abs()
        ent = inw.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
    else:
        ent = df.iloc[0:0].copy()
    have = set(zip(ent["ticker"], ent["side_l"]))
    rest = df[~df.apply(lambda r: (r["ticker"], r["side_l"]) in have, axis=1)].copy() if len(df) else df
    if len(rest):
        rest["dev"] = (rest["minutes_to_tip"] - target_min).abs()
        rest = rest.sort_values(["ticker", "side_l", "dev", "snapshot_ts_utc"]).drop_duplicates(
            ["ticker", "side_l"], keep="first")
        ent = pd.concat([ent, rest], ignore_index=True)
    return ent.drop_duplicates(["ticker", "side_l"]).reset_index(drop=True)


f3_entry = pick_snapshot(f3q, 30.0)
f3_entry["ask"] = f3_entry["ask"].astype(float)
f3_entry["bid"] = f3_entry["bid"].astype(float)
f3_entry["spread"] = f3_entry["ask"] - f3_entry["bid"]
f3_entry = f3_entry[(f3_entry["ask"] >= BAND_LO - 1e-9) & (f3_entry["ask"] <= BAND_HI + 1e-9)].copy()
f3_entry["p_mkt"] = f3_entry["p_mkt_snap"].clip(0.01, 0.99)
f3_entry["p_yes_mkt"] = np.where(f3_entry["side_l"] == "yes", f3_entry["p_mkt"], 1.0 - f3_entry["p_mkt"])
f3_entry["fee"] = ceil_fee_1c(f3_entry["ask"])
f3_entry["gid"] = "NFL|" + f3_entry["game_key"].astype(str)
f3_entry["date"] = f3_entry["sd"].astype(str)

# outcomes from nfl_games 2026 completed games keyed by espn id
g_all = pd.read_csv(NFL_GAMES, low_memory=False)
g_all["season"] = as_num(g_all["season"])
g_all["home_score"] = as_num(g_all["home_score"])
g_all["away_score"] = as_num(g_all["away_score"])
g_all["total_line"] = as_num(g_all["total_line"])
g_all["spread_line"] = as_num(g_all["spread_line"])
g_all["home_team"] = g_all["home_team"].map(tns)
g_all["away_team"] = g_all["away_team"].map(tns)
g26 = g_all[(g_all["season"] == 2026) & (g_all["game_type"].astype(str) == "REG")].copy()
g26["espn_s"] = g26["espn"].astype(str).str.replace(".0", "", regex=False)
out_map = {}
for _, r in g26.iterrows():
    if str(r["espn_s"]) in ("", "nan"):
        continue
    played = bool(pd.notna(r["home_score"]) and pd.notna(r["away_score"]))
    out_map[str(r["espn_s"])] = {
        "gid": str(r["game_id"]), "played": played,
        "home_score": float(r["home_score"]) if played else None,
        "away_score": float(r["away_score"]) if played else None,
        "total": float(r["home_score"] + r["away_score"]) if played else None,
        "total_line": float(r["total_line"]) if pd.notna(r["total_line"]) else None,
        "spread_line": float(r["spread_line"]) if pd.notna(r["spread_line"]) else None,
        "home": str(r["home_team"]), "away": str(r["away_team"]),
    }
f3_entry["game_id_s"] = f3_entry["game_id"].astype(str).str.replace(".0", "", regex=False)
f3_entry["played"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("played", False))
f3_entry["nfl_gid"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("gid"))
f3_entry["home_team"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("home"))
f3_entry["away_team"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("away"))
f3_entry["home_score"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("home_score"))
f3_entry["away_score"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("away_score"))
f3_entry["game_total"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("total"))
f3_entry["game_total_line"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("total_line"))
f3_entry["game_spread_line"] = f3_entry["game_id_s"].map(lambda x: out_map.get(x, {}).get("spread_line"))


def parse_spread_team(ticker):
    try:
        suf = str(ticker).split("-")[-1]
        suf = re.sub(r"[0-9]+$", "", suf)
        return tns(suf)
    except Exception:
        return None


f3_entry["team_abbr"] = np.where(f3_entry["series"] == "KXNFLSPREAD",
                                 f3_entry["ticker"].map(parse_spread_team), None)
f3_entry["team_abbr"] = f3_entry["team_abbr"].map(tns)
# outcomes
f3_entry["y_yes"] = np.nan
m_tot = f3_entry["series"] == "KXNFLTOTAL"
m_spr = f3_entry["series"] == "KXNFLSPREAD"
f3_entry.loc[m_tot, "y_yes"] = (
    as_num(f3_entry.loc[m_tot, "game_total"]) > as_num(f3_entry.loc[m_tot, "line"])).astype(float)
f3_entry.loc[m_tot & f3_entry["game_total"].isna(), "y_yes"] = np.nan
home_margin = as_num(f3_entry["home_score"]) - as_num(f3_entry["away_score"])
team_margin = np.where(f3_entry["team_abbr"] == f3_entry["home_team"], home_margin, -home_margin)
valid_team = f3_entry["team_abbr"].isin(f3_entry["home_team"].dropna().unique().tolist()) | \
             f3_entry["team_abbr"].isin(f3_entry["away_team"].dropna().unique().tolist())
f3_entry.loc[m_spr, "y_yes"] = (
    as_num(pd.Series(team_margin, index=f3_entry.index)[m_spr]) >
    as_num(f3_entry.loc[m_spr, "line"])).astype(float)
f3_entry.loc[m_spr & (~valid_team | f3_entry["home_score"].isna()), "y_yes"] = np.nan
f3_entry["y"] = np.where(f3_entry["side_l"] == "yes", f3_entry["y_yes"], 1.0 - f3_entry["y_yes"])
f3_entry.loc[~f3_entry["played"], "y"] = np.nan
f3_entry_settled = f3_entry[f3_entry["y"].notna()].copy()

# merge 2026 pre-game priors (home/away avg script gap)
team_prior["avg_script_gap"] = team_prior["avg_script_gap"].fillna(0.0)
h_prior = team_prior[team_prior["is_home"] == 1].set_index("game_id")[
    ["avg_script_gap", "co_script_gap", "tm_script_gap", "co_pass_gap", "co_epa_disp15"]]
a_prior = team_prior[team_prior["is_home"] == 0].set_index("game_id")[
    ["avg_script_gap", "co_script_gap", "tm_script_gap", "co_pass_gap", "co_epa_disp15"]]
for df_ in (f3_entry, f3_entry_settled):
    df_["h_avg_gap"] = h_prior["avg_script_gap"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    df_["a_avg_gap"] = a_prior["avg_script_gap"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    df_["h_co_gap"] = h_prior["co_script_gap"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    df_["a_co_gap"] = a_prior["co_script_gap"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    df_["h_disp"] = h_prior["co_epa_disp15"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    df_["a_disp"] = a_prior["co_epa_disp15"].reindex(df_["nfl_gid"]).fillna(0.0).to_numpy()
    if "team_abbr" in df_.columns:
        df_["yes_avg_gap"] = np.where(df_["team_abbr"] == df_["home_team"],
                                      df_["h_avg_gap"], df_["a_avg_gap"])
        df_["opp_avg_gap"] = np.where(df_["team_abbr"] == df_["home_team"],
                                      df_["a_avg_gap"], df_["h_avg_gap"])
        df_["yes_co_gap"] = np.where(df_["team_abbr"] == df_["home_team"],
                                     df_["h_co_gap"], df_["a_co_gap"])
        df_["opp_co_gap"] = np.where(df_["team_abbr"] == df_["home_team"],
                                     df_["a_co_gap"], df_["h_co_gap"])
    else:
        df_["yes_avg_gap"] = 0.0
        df_["opp_avg_gap"] = 0.0
        df_["yes_co_gap"] = 0.0
        df_["opp_co_gap"] = 0.0

# fit historical PBP full-game adjustment coefficients (2023-2025 seasons, causal priors)
hist_g = gp[gp["season"].isin([2023, 2024, 2025])].copy()
coef_hist = {}
# totals: y total over close ~ centered sum of coach/team avg script gaps
d_t = hist_g[hist_g["game_total"].notna() & hist_g["total_line"].notna()].copy()
d_t["feat_sum"] = d_t["sum_avg_gap"].fillna(0.0)
d_t["y_over"] = (d_t["game_total"] > d_t["total_line"]).astype(float)
mu_sum = float(d_t["feat_sum"].mean())
lr_t = LogisticRegression(C=1.0, max_iter=2000).fit(
    (d_t[["feat_sum"]].to_numpy(float) - mu_sum), d_t["y_over"].to_numpy(float))
coef_hist["total"] = {"coef_sum": float(lr_t.coef_[0, 0]), "mean_sum": mu_sum,
                      "intercept": float(lr_t.intercept_[0]), "n": int(len(d_t))}
# spreads: y home covers close ~ centered diff
d_s = hist_g[hist_g["home_margin"].notna() & hist_g["spread_line"].notna()].copy()
d_s["feat_diff"] = d_s["diff_avg_gap"].fillna(0.0)
d_s["y_home_cover"] = (d_s["home_margin"] > d_s["spread_line"]).astype(float)
mu_diff = float(d_s["feat_diff"].mean())
lr_s = LogisticRegression(C=1.0, max_iter=2000).fit(
    (d_s[["feat_diff"]].to_numpy(float) - mu_diff), d_s["y_home_cover"].to_numpy(float))
coef_hist["spread"] = {"coef_diff": float(lr_s.coef_[0, 0]), "mean_diff": mu_diff,
                       "intercept": float(lr_s.intercept_[0]), "n": int(len(d_s))}


def f3_model_prob(df):
    d = df.copy()
    logit_mkt_yes = logit(d["p_yes_mkt"].to_numpy(float))
    adj = np.zeros(len(d), dtype=float)
    m_t = (d["series"] == "KXNFLTOTAL").to_numpy()
    m_s = (d["series"] == "KXNFLSPREAD").to_numpy()
    feat_sum = (d["h_avg_gap"] + d["a_avg_gap"]).fillna(0.0).to_numpy(float)
    feat_diff = (d["yes_avg_gap"] - d["opp_avg_gap"]).fillna(0.0).to_numpy(float)
    adj[m_t] = coef_hist["total"]["coef_sum"] * (feat_sum[m_t] - coef_hist["total"]["mean_sum"])
    adj[m_s] = coef_hist["spread"]["coef_diff"] * (feat_diff[m_s] - coef_hist["spread"]["mean_diff"])
    p_yes_model = sigmoid(logit_mkt_yes + adj)
    p_side_model = np.where(d["side_l"].to_numpy() == "yes", p_yes_model, 1.0 - p_yes_model)
    return np.clip(p_side_model, 1e-4, 1.0 - 1e-4)

f3_entry["p_model"] = f3_model_prob(f3_entry)
f3_entry_settled["p_model"] = f3_model_prob(f3_entry_settled)
f3_cells = []
f3_summary = {"arms": []}


def eval_f3_arm(name, df, target):
    d = df.copy()
    if len(d) == 0:
        return
    profit = d["y"].to_numpy(float) - d["ask"].to_numpy(float) - d["fee"].to_numpy(float)
    cost = d["ask"].to_numpy(float) + d["fee"].to_numpy(float)
    rec = {"arm": name, "target": target, "n": int(len(d)),
           "games": int(d["nfl_gid"].nunique()), "dates": int(d["date"].nunique()),
           "hit_rate": float(d["y"].mean()), "mean_ask": float(d["ask"].mean()),
           "roi_post_fee": float(profit.sum() / cost.sum())}
    for clname, clvals in [("gid", d["nfl_gid"].astype(str).to_numpy()),
                           ("date_et", d["date"].astype(str).to_numpy())]:
        roi, ci, ple0 = boot_ratio(profit, cost, clvals, B=B_BOOT, seed=SEED + 4500 + len(formal_cells))
        cell = {"family": "f3_roi", "fold": "F3", "target": target, "arm": name,
                "variant": name, "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(d)), "n_selected": int(len(d)),
                "hit_rate_selected": float(d["y"].mean()),
                "effect": roi, "ci95": ci,
                "p_one_sided": float(ple0) if roi is not None else 1.0,
                "diagnostic_only": True}
        formal_cells.append(cell)
        f3_cells.append(cell)
        rec[f"ci95_{clname}"] = ci
        rec[f"p_le0_{clname}"] = float(ple0)
    f3_summary["arms"].append(rec)


for series, target in [("KXNFLSPREAD", "NFL_FG_SPREAD_DIAG"), ("KXNFLTOTAL", "NFL_FG_TOTAL_DIAG")]:
    d_all = f3_entry_settled[f3_entry_settled["series"] == series].copy()
    eval_f3_arm(f"F3_ALL_{target}_TAKER", d_all, target)
    d_edge = d_all[d_all["p_model"] >= d_all["ask"] + d_all["fee"]].copy()
    eval_f3_arm(f"F3_MODEL_{target}_EDGE", d_edge, target)
    if len(d_all) >= MIN_CELL_N:
        y_v = d_all["y"].to_numpy(float)
        pm_v = np.clip(d_all["p_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
        pmod_v = np.clip(d_all["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        for metric, d_, base_m, mod_m in [
            ("brier", (y_v - pm_v) ** 2 - (y_v - pmod_v) ** 2, brier(pm_v, y_v), brier(pmod_v, y_v)),
            ("logloss",
             (-(y_v * np.log(pm_v) + (1 - y_v) * np.log(1 - pm_v))) -
             (-(y_v * np.log(pmod_v) + (1 - y_v) * np.log(1 - pmod_v))),
             logloss(pm_v, y_v), logloss(pmod_v, y_v)),
        ]:
            for clname, clvals in [("gid", d_all["nfl_gid"].astype(str).to_numpy()),
                                   ("date_et", d_all["date"].astype(str).to_numpy())]:
                eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 4700 + len(formal_cells))
                cell = {"family": "f3_b1", "fold": "F3", "target": target,
                        "variant": "F3_MODEL", "metric": metric, "cluster": clname,
                        "n": int(len(d_all)), "market_metric": float(base_m),
                        "model_metric": float(mod_m), "effect": float(eff), "ci95": ci,
                        "p_one_sided": float(ple0), "diagnostic_only": True}
                formal_cells.append(cell)
                f3_cells.append(cell)

# results.jsonl audit (0 NFL rows expected)
n_res = 0
n_res_nfl = 0
with open(RESULTS_JL) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if "NFL" in str(r.get("ticker", "")).upper():
            n_res_nfl += 1

f3_games_all = f3_entry["nfl_gid"].nunique() if "nfl_gid" in f3_entry.columns else 0
f3_games_played = f3_entry_settled["nfl_gid"].nunique() if len(f3_entry_settled) else 0
f3_dates_all = f3_entry["date"].nunique() if len(f3_entry) else 0
f3_dates_settled = f3_entry_settled["date"].nunique() if len(f3_entry_settled) else 0
f3_audit = {
    "quote_time_log_global": {k: (int(v) if not pd.isna(v) else None) for k, v in qa.items()},
    "quote_time_log_nov2829_rows": int(qa_excl.get("rows", 0)),
    "results_jsonl": {"rows": int(n_res), "nfl_rows": int(n_res_nfl)},
    "nfl_series": nfl_series_df.to_dict(orient="records"),
    "nfl_1h_1q_market_rows": int(nfl_1h_market_rows),
    "nfl_1h_1q_markets_present": bool(nfl_1h_market_rows > 0),
    "f3_band_rows_all": int(len(f3_entry)),
    "f3_band_rows_settled": int(len(f3_entry_settled)),
    "f3_games_band": int(f3_games_all),
    "f3_games_settled": int(f3_games_played),
    "f3_et_dates_band": int(f3_dates_all),
    "f3_et_dates_settled": int(f3_dates_settled),
    "f3_gate_certifiable": False,
    "f3_gate_reasons": [
        "quote_time_log NFL slice has only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME (no 1Q/1H markets; nfl_1h_1q_market_rows=0).",
        f"quote_time_log NFL ET dates={int(f3_dates_all)} (<15 required for F3 target markets; settled dates={int(f3_dates_settled)}).",
        f"research/forward_tracker/results.jsonl has {int(n_res_nfl)} NFL rows; NFL outcomes settled from completed data/raw/nfl_games.csv only.",
        "F3 full-game alt spread/total diagnostics are labeled diagnostic_only and do not certify 1H/1Q EDGE.",
    ],
}
log(f"F3 audit: global rows={qa.get('rows')} nfl_1h_rows={nfl_1h_market_rows} "
    f"f3_band={len(f3_entry)} settled={len(f3_entry_settled)} dates={f3_dates_all}/{f3_dates_settled} "
    f"results_nfl={n_res_nfl}")


# ---------------------------------------------------------------------------
# 8. Maker simulation (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs
sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(f3_entry["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_f3_nfl_tickers": int(matched_tickers),
    "simulator_function_run": "maker_fill_simulator.standardize_shadow_cache",
    "maker_roi_claim_possible": False,
    "note": ("research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows and 0 matching "
             "F3 NFL tickers; no fill-conditional maker ROI/adverse-selection claim is possible. "
             "Raw shadow_quotes.db not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")


# ---------------------------------------------------------------------------
# 9. Multiplicity + gates
# ---------------------------------------------------------------------------
pvals = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    _sel_ok = True
    if c["family"] == "selection_roi":
        _sel_ok = bool(c.get("n_selected", 0) >= MIN_CELL_N)
    c["gate_valid"] = _sel_ok
    c["positive_ci_and_q05_bh"] = bool(_sel_ok and c["effect"] is not None and c["effect"] > 0 and
                                        c["ci95"][0] is not None and c["ci95"][0] > 0 and qb <= 0.05)
hist_sig = [c for c in formal_cells if c["family"] == "hist_b1" and c["positive_ci_and_q05_bh"]]
pbp_sig = [c for c in formal_cells if c["family"] == "pbp_1h_b1" and c["positive_ci_and_q05_bh"]]
sel_sig = [c for c in formal_cells if c["family"] == "selection_roi" and c["positive_ci_and_q05_bh"]]
f3_sig = [c for c in formal_cells if c["family"] in ("f3_b1", "f3_roi") and c["positive_ci_and_q05_bh"]]


def strict_fold_pass(family, variants, targets):
    out = {}
    for v in variants:
        ok_any = False
        for target in targets:
            need = []
            for fold in ("F1", "F2"):
                for metric in ("brier", "logloss"):
                    for cl in ("gid", "date_et"):
                        cells = [c for c in formal_cells if c["family"] == family and
                                 c["fold"] == fold and c["target"] == target and
                                 c["variant"] == v and c["metric"] == metric and
                                 c["cluster"] == cl]
                        if not cells:
                            need.append(False)
                        else:
                            c = cells[0]
                            need.append(bool(c["effect"] is not None and c["effect"] > 0 and
                                             c["ci95"][0] is not None and c["ci95"][0] > 0 and
                                             c["q_bh"] <= 0.05))
            if all(need) and need:
                ok_any = True
                break
        out[v] = ok_any
    return out

hist_strict = strict_fold_pass("hist_b1", VARIANT_ORDER, HIST_TARGETS)
pbp_strict = strict_fold_pass("pbp_1h_b1", ["M_SCRIPT", "M_T2735U"], PBP_TARGETS)
hist_b1_beats_f1_f2 = bool(any(hist_strict[v] for v in SCRIPT_VARIANTS))
pbp_1h_beats_f1_f2 = bool(any(pbp_strict.values()))
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
f3_roi_pass = [c for c in f3_cells if c["family"] == "f3_roi" and c["positive_ci_and_q05_bh"]]
f3_roi_positive_gate = bool(f3_gate_certifiable and len(f3_roi_pass) > 0)
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
log(f"gates: hist_strict={hist_strict} pbp_strict={pbp_strict} f3_cert={f3_gate_certifiable} "
    f"verdict={verdict}")
log(f"formal cells={len(formal_cells)} BH q<=0.05={int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05={int(np.sum(q_holm<=0.05))} hist_sig={len(hist_sig)} pbp_sig={len(pbp_sig)} "
    f"sel_sig={len(sel_sig)} f3_sig={len(f3_sig)}")

# ---------------------------------------------------------------------------
# 10. Frozen evaluator + blind recompute (primary M_T2735U OOS band)
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True) if oos_primary else pd.DataFrame()
sel_rows = oos_band[oos_band["selected"]].copy() if len(oos_band) else oos_band
fe_used_fallback_all = False
if len(sel_rows) < 50:
    sel_rows = oos_band.copy()
    fe_used_fallback_all = True
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
if len(sel_rows) > 0:
    pred = pd.DataFrame({
        "y": sel_rows["y"].astype(float).to_numpy(),
        "date": sel_rows["date_et"].astype(str).to_numpy(),
        "p_market": sel_rows["ask"].astype(float).to_numpy(),
        "p_model": sel_rows["p_model"].astype(float).to_numpy(),
        "gid": sel_rows["gid"].astype(str).to_numpy(),
        "split": "test",
    })
    try:
        pred.to_parquet(TMP_PREDS, index=False)
        colmap_fe = fe.resolve_columns(pred)
        fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard",
                             stake="contract", B=2000)
        fe_summary = {
            "n": int(fe_raw.get("n", 0)),
            "hit_rate": fe_raw.get("hit_rate"),
            "brier_model": fe_raw.get("brier_model"),
            "log_loss": fe_raw.get("log_loss"),
            "brier_ask_price_not_B1": fe_raw.get("brier_market"),
            "ece_10bin": fe_raw.get("ece_10bin"),
            "roi_pre_fee": fe_raw.get("roi_pre_fee"),
            "roi_post_fee": fe_raw.get("roi_post_fee"),
            "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
            "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
            "cluster_col": fe_raw.get("cluster_col"),
            "n_clusters": fe_raw.get("n_clusters"),
            "stake": fe_raw.get("stake"),
            "fallback_all_band_rows": bool(fe_used_fallback_all),
            "note": ("p_market passed to frozen_evaluator is executable ask for ROI; "
                     "brier_ask_price_not_B1 is NOT the B1_market_close benchmark. "
                     "Formal B1 comparisons are the walk-forward cells."),
        }
        blind_claims = {
            "n": int(fe_raw["n"]),
            "hit_rate": float(fe_raw["hit_rate"]),
            "brier_model": float(fe_raw["brier_model"]),
            "log_loss": float(fe_raw["log_loss"]),
            "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
            "roi_post_fee": float(fe_raw["roi_post_fee"]),
        }
    except Exception:
        if TMP_PREDS.exists():
            os.remove(TMP_PREDS)
        raise
    log(f"frozen_evaluator n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
        f"roi_post_fee={fe_summary.get('roi_post_fee')}")
else:
    log("frozen_evaluator: 0 rows to evaluate")

# ---------------------------------------------------------------------------
# 11. Assemble JSON
# ---------------------------------------------------------------------------
best_b = None
if hist_cells:
    cand = [c for c in hist_cells if c["metric"] == "brier" and c["effect"] is not None]
    if cand:
        best_b = max(cand, key=lambda c: c["effect"])
best_pbp = None
pbp_cells_all = [c for c in formal_cells if c["family"] == "pbp_1h_b1" and c["metric"] == "brier"]
if pbp_cells_all:
    best_pbp = max(pbp_cells_all, key=lambda c: c["effect"] if c["effect"] is not None else -1e9)
best_roi = None
sel_cells_all = [c for c in formal_cells if c["family"] == "selection_roi" and c["effect"] is not None]
if sel_cells_all:
    best_roi = max(sel_cells_all, key=lambda c: c["effect"])
best_f3 = None
f3_b1_cells = [c for c in f3_cells if c["family"] == "f3_b1" and c["metric"] == "brier"]
if f3_b1_cells:
    best_f3 = max(f3_b1_cells, key=lambda c: c["effect"] if c["effect"] is not None else -1e9)

result = {
    "study": "FBQ-548",
    "title": "NFL Coaching First-15 Scripted-Drive EPA Dispersion -> 1Q & 1H Alt-Spread / Alt-Total & Early-Score Mispricing",
    "verdict": verdict,
    "edge": edge,
    "deployable_fix": deployable_fix,
    "gates": {
        "hist_b1_beats_f1_f2": hist_b1_beats_f1_f2,
        "hist_strict_variant_pass": hist_strict,
        "pbp_1h_proxy_beats_f1_f2": pbp_1h_beats_f1_f2,
        "pbp_proxy_strict_variant_pass": pbp_strict,
        "f3_gate_certifiable": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "mult_test_count": int(len(formal_cells)),
        "bh_q_le_0.05": int(np.sum(q_bh <= 0.05)),
        "holm_q_le_0.05": int(np.sum(q_holm <= 0.05)),
    },
    "coverage": {
        "pbp_seasons": sorted(pbp.season.unique().tolist()),
        "pbp_games": int(pbp.game_id.nunique()),
        "pbp_plays": int(len(pbp)),
        "team_game_rows": int(len(tg)),
        "hist_real_vig_rows": int(len(panel)),
        "hist_seasons": {str(int(k)): int(v) for k, v in panel.nfl_season.value_counts().sort_index().items()},
        "hist_gids": int(panel.gid.nunique()),
        "hist_dates_et": int(panel.date_et.nunique()),
        "hist_targets_meta": hist_targets_meta,
        "translated_main_fair_used": 0,
        "scripted_first15_n_median": float(np.nanmedian(tg["n15"])),
        "scripted_first15_n_mean": float(np.nanmean(tg["n15"])),
        "nov_28_29_excluded": True,
        "et_slate_date_used": True,
    },
    "mechanism": mech,
    "hist_eval": {
        "folds": ["F1 train 2023->test 2024", "F2 train 2023-24->test 2025"],
        "b1_market_close": "real-vig consensus_main market_p; ask=1/over_decimal; exact ceil taker fee",
        "best_brier_cell": best_b,
        "best_selection_roi_cell": best_roi,
        "n_formal_hist_cells": len(hist_cells),
        "n_sig_hist_b1": len(hist_sig),
        "n_sig_selection_roi": len(sel_sig),
    },
    "pbp_1h_proxy": {
        "note": ("Direct 1H/1Q real market quotes are absent locally; B1 is a full-game closing "
                 "spread/total line model fit on train folds only (market-line proxy, not a direct "
                 "1H quote). F1/F2 are formal pbp_1h_b1 cells; F3P (2026) is diagnostic."),
        "targets": PBP_TARGETS,
        "folds": ["F1 2023->2024", "F2 2023-24->2025", "F3P 2023-25->2026 diagnostic"],
        "summary": pbp_summary,
        "best_brier_cell": best_pbp,
        "n_sig_pbp_1h_b1": len(pbp_sig),
    },
    "f3": {**f3_audit, "evaluation": f3_summary, "best_f3_brier_cell": best_f3},
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "formal_cells": formal_cells,
    "limitations": [
        "Local nflverse PBP covers 2023-2026 only; requested 2018-2025 PBP history is not present locally.",
        "Historical real-vig book panel contains player props only; no historical 1H/1Q team totals or alt spreads exist locally.",
        "F3 quote_time_log NFL slice has only full-game spread/total/moneyline on 12 ET dates and 0 NFL rows in results.jsonl; no 1Q/1H markets exist -> F3 gate cannot certify.",
        "research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows; no maker-ROI/adverse-selection claim is possible.",
        "PBP 1H/1Q proxy uses full-game closing lines as market baseline; it is mechanism evidence, not a direct 1H tradeable quote.",
    ],
    "artifacts": {
        "script": f"research/freebuff_runs/{STEM}.py",
        "report": f"research/freebuff_runs/{STEM}.md",
        "metrics": f"research/freebuff_runs/{STEM}.json",
    },
}
write_json(result)
if len(sel_rows) > 0 and TMP_PREDS.exists():
    try:
        proc = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
                               "--preds", str(TMP_PREDS), "--claimed", str(OUT_JSON),
                               "--claims-path", "blind_recompute_claims",
                               "--stake", "contract", "--json"],
                              cwd=str(ROOT), capture_output=True, text=True)
        try:
            br = json.loads(proc.stdout)
        except Exception:
            br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
                  "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
        blind_summary = {
            "result": br.get("result"), "returncode": proc.returncode,
            "n_recomputed": br.get("n_recomputed"), "split": br.get("split"),
            "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                            for c in br.get("comparisons", [])],
            "blocks": br.get("blocks", []), "notes": br.get("notes", []),
        }
    finally:
        if TMP_PREDS.exists():
            os.remove(TMP_PREDS)
result["blind_recompute"] = blind_summary
write_json(result)
log(f"blind_recompute result={blind_summary.get('result')} blocks={blind_summary.get('blocks')}")

# ---------------------------------------------------------------------------
# 12. Markdown report
# ---------------------------------------------------------------------------
L = []
L.append("# FBQ-548: NFL Coaching First-15 Scripted-Drive EPA Dispersion -> 1Q & 1H Alt-Spread / Alt-Total & Early-Score Mispricing")
L.append("")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring, zero SQLite opened)")
L.append("")
L.append("## Pass/Fail Gate")
L.append("")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {hist_strict}; hist sig cells={len(hist_sig)}/{len(hist_cells)} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; NFL 1Q/1H market rows=0; NFL ET dates={f3_dates_all}; settled dates={f3_dates_settled}; NFL results rows={n_res_nfl} |")
L.append("| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched F3 NFL tickers=0 |")
L.append(f"| PBP 1H/1Q closing-line proxy beats B1 F1 & F2 (diagnostic) | **{pbp_1h_beats_f1_f2}** | strict variants {pbp_strict}; sig cells={len(pbp_sig)} |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |")
L.append("")
L.append("## Coverage & Guardrails")
L.append("")
L.append(f"- PBP 2023-2026 REG: {len(pbp):,} plays, {pbp.game_id.nunique()} games; team-game rows={len(tg)}; first-15 scripted plays median={np.nanmedian(tg['n15']):.0f} (mean {np.nanmean(tg['n15']):.1f}).")
L.append(f"- Historical real-vig panel: {len(panel):,} rows, seasons { {int(k): int(v) for k, v in panel.nfl_season.value_counts().sort_index().items()} }; {panel.gid.nunique()} games; {panel.date_et.nunique()} ET dates; translated_main_fair used=0.")
L.append("- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap in both folds; historical ask=real-vig `1/over_decimal`, B1=`consensus_main market_p`, exact ceil taker fee.")
L.append("- ET slate_date from UTC->America/New_York; Nov 28-29 excluded in F3; F3 outcomes from completed data/raw/nfl_games.csv (DNP/unplayed excluded).")
L.append("- Local PBP covers 2023-2026 only (no 2018-2022 PBP locally); historical real-vig panel holds player props only (no historical 1H/1Q team prices).")
L.append("")
L.append("## Mechanism Diagnostics")
L.append("")
L.append(f"- First-15 scripted EPA gap mean={np.nanmean(tg['script_gap']):+.4f} EPA/play (sd={np.nanstd(tg['script_gap']):.4f}); within-script EPA dispersion mean={np.nanmean(tg['epa_disp15']):.4f}.")
L.append(f"- Persistence: team-season consecutive Pearson {[ (c['s1'], c['s2'], fnum(c['pearson'],3), c['n_teams']) for c in corrs_team ]}; coach-team-season {[ (c['s1'], c['s2'], fnum(c['pearson'],3), c['n_coach_team']) for c in corrs_coach ]}.")
L.append(f"- Prior-vs-current game correlation (n_prev>=4, 2024-2026): team={fnum(persist_games['corr_prior_vs_current_team_gap'],3)}, coach={fnum(persist_games['corr_prior_vs_current_coach_gap'],3)}, n={persist_games['n']}.")
L.append(f"- ICC coach-season={fnum(mech['persistence']['icc_coach_season'],3)}, team-season={fnum(mech['persistence']['icc_team_season'],3)}; coach-season gap sd={fnum(mech['persistence']['coach_season_gap_sd'],4)}.")
if "tercile_game_gap_diff" in mech:
    t = mech["tercile_game_gap_diff"]
    L.append(f"- High-minus-low coach/team script gap prior tercile (game-level OOS 2024-2026, n={t['n']} high={t['n_high']} low={t['n_low']}):")
    L.append("")
    L.append("| Outcome | High mean | Low mean | Diff | 95% CI (game) | p(<=0) |")
    L.append("|---|---:|---:|---:|---|---:|")
    for col in ["q1_total", "h1_total", "h1_margin", "h1_total_resid_vs_full_line", "h1_margin_resid_vs_half_spread", "home_q1_score", "q1_any_score"]:
        if col in t:
            r = t[col]
            L.append(f"| {col} | {fnum(r['high_mean'],3)} | {fnum(r['low_mean'],3)} | {fnum(r['diff_high_minus_low'],4)} | {ci_str(r['ci95_game'])} | {fnum(r['p_le0'],4)} |")
    L.append("")
if "tercile_team_coach_gap" in mech:
    t = mech["tercile_team_coach_gap"]
    L.append(f"- Team-game early scoring by own coach script gap prior tercile (2024-2026, n={t['n']}): "+", ".join(
        f"{k}: diff={fnum(t[k]['diff_high_minus_low'],4)} CI={ci_str(t[k]['ci95_game'])} p={fnum(t[k]['p_le0'],4)}"
        for k in ["team_q1_pts", "team_h1_pts", "team_h1_margin", "team_q1_scored"] if k in t))
    L.append("")
L.append("## F1 / F2 Out-of-Sample vs `B1_market_close` (real-vig consensus_main, 35-70c ROI band)")
L.append("")
L.append("- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; M_SCRIPT: + base priors + causal first-15 scripted team/coach features; M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U features.")
L.append("")
L.append("| Fold | Target | Variant | n | dBrier | CI(gid) | CI(date) | q_BH(gid) | dLogLoss(gid) | q_BH(LL,gid) | ROI sel n/ROI |")
L.append("|---|---|---|---:|---:|---|---|---:|---:|---:|---|")
for fold in ("F1", "F2"):
    for target in HIST_TARGETS:
        for vname in VARIANT_ORDER:
            cs = [c for c in formal_cells if c["family"] == "hist_b1" and c["fold"] == fold and
                  c["target"] == target and c["variant"] == vname]
            if not cs:
                continue
            cb_g = next((c for c in cs if c["metric"] == "brier" and c["cluster"] == "gid"), None)
            cb_d = next((c for c in cs if c["metric"] == "brier" and c["cluster"] == "date_et"), None)
            cl_g = next((c for c in cs if c["metric"] == "logloss" and c["cluster"] == "gid"), None)
            roi = next((c for c in formal_cells if c["family"] == "selection_roi" and
                        c["fold"] == fold and c["target"] == target and c["variant"] == vname and
                        c["cluster"] == "gid"), None)
            roistr = (f"{roi['n_selected']}/{fpct(roi['effect'])}" if roi and roi["effect"] is not None else "n/a")
            L.append(f"| {fold} | {target} | {vname} | {cb_g['n'] if cb_g else 0} | "
                     f"{fnum(cb_g['effect'] if cb_g else None)} | {ci_str(cb_g['ci95'] if cb_g else None)} | "
                     f"{ci_str(cb_d['ci95'] if cb_d else None)} | {fnum(cb_g['q_bh'] if cb_g else None,4)} | "
                     f"{fnum(cl_g['effect'] if cl_g else None)} | {fnum(cl_g['q_bh'] if cl_g else None,4)} | {roistr} |")
L.append("")
if best_b:
    L.append(f"- Best Brier delta cell: {best_b['fold']}|{best_b['target']}|{best_b['variant']}|{best_b['cluster']} effect={fnum(best_b['effect'])} q_BH={fnum(best_b['q_bh'],4)}.")
L.append(f"- Formal cells: {len(formal_cells)} total; BH q<=0.05={int(np.sum(q_bh<=0.05))}; Holm q<=0.05={int(np.sum(q_holm<=0.05))}; hist B1 sig={len(hist_sig)}; selection ROI sig (n_selected>={MIN_CELL_N})={len(sel_sig)}.")
_degen = [c for c in formal_cells if c["family"] == "selection_roi" and c.get("effect") is not None and
          c["effect"] > 0 and c["ci95"][0] is not None and c["ci95"][0] > 0 and c["q_bh"] <= 0.05 and
          c.get("n_selected", 0) < MIN_CELL_N]
if _degen:
    L.append(f"- Degenerate BH-significant selection cells excluded from gate validity (n_selected<{MIN_CELL_N}): {[(c['fold'], c['target'], c['variant'], c['n_selected'], fnum(c['effect'],4)) for c in _degen]}.")
L.append("")
L.append("## PBP 1H/1Q Closing-Line Proxy WF (diagnostic market-line baseline, not direct 1H quote)")
L.append("")
L.append("| Fold | Target | Variant | n | dBrier | CI(gid) | q_BH(gid) | dLogLoss(gid) |")
L.append("|---|---|---|---:|---:|---|---:|---:|")
for key, rec in pbp_summary.items():
    fold, target = key.split("|", 1)
    for vname in ("M_SCRIPT", "M_T2735U"):
        cs = [c for c in formal_cells if c["family"] in ("pbp_1h_b1", "pbp_1h_b1_2026diag") and
              c["fold"] == fold and c["target"] == target and c["variant"] == vname]
        cb_g = next((c for c in cs if c["metric"] == "brier" and c["cluster"] == "gid"), None)
        cl_g = next((c for c in cs if c["metric"] == "logloss" and c["cluster"] == "gid"), None)
        if cb_g:
            L.append(f"| {fold} | {target} | {vname} | {cb_g['n']} | {fnum(cb_g['effect'])} | {ci_str(cb_g['ci95'])} | {fnum(cb_g['q_bh'],4)} | {fnum(cl_g['effect'] if cl_g else None)} |")
L.append("")
L.append("## F3 Dec-2026 Real Kalshi (diagnostic full-game alt ladder)")
L.append("")
L.append(f"- Coverage audit: quote_time_log global rows={int(qa.get('rows', 0)):,}, tickers={int(qa.get('tickers', 0)):,}, ET dates={int(qa.get('et_dates', 0))}; Nov 28-29 rows excluded={int(qa_excl.get('rows', 0))}; results.jsonl rows={n_res:,} NFL rows={n_res_nfl}.")
L.append(f"- NFL series in quote_time_log: {[(r['series'], int(r['rows']), int(r['tickers']), int(r['games']), int(r['et_dates'])) for r in nfl_series_df.to_dict(orient='records')]}; 1Q/1H market rows={nfl_1h_market_rows}.")
L.append(f"- F3 band rows={len(f3_entry)} settled={len(f3_entry_settled)} games={f3_games_played} dates={f3_dates_settled}; F3 gate certifiable=False (no 1Q/1H NFL markets, {f3_dates_all} ET dates < 15, 0 NFL results rows).")
if f3_summary["arms"]:
    L.append("")
    L.append("| Arm | Target | n | games | dates | hit | mean ask | ROI | CI(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for a in f3_summary["arms"]:
        L.append(f"| {a['arm']} | {a['target']} | {a['n']} | {a['games']} | {a['dates']} | {fnum(a['hit_rate'],4)} | {fnum(a['mean_ask'],4)} | {fpct(a['roi_post_fee'])} | {ci_str(a.get('ci95_gid'))} |")
L.append("")
L.append("## Maker Simulation & Frozen Evaluator")
L.append("")
L.append(f"- `maker_fill_simulator.py` (`standardize_shadow_cache`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {len(sh):,} rows, sports {sport_counts}, NFL rows={len(nfl_sh)}, matched F3 NFL tickers={matched_tickers}. No maker claim possible; raw shadow_quotes.db not opened (offloaded).")
if fe_summary:
    L.append(f"- `frozen_evaluator.py` on M_T2735U pooled F1+F2 OOS band rows: n={fe_summary.get('n')}, hit={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'),5)}, log_loss={fnum(fe_summary.get('log_loss'),5)}, ece={fnum(fe_summary.get('ece_10bin'),5)}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster_gid_CI={fe_summary.get('roi_post_fee_boot95_cluster_gid')}.")
    L.append(f"- `blind_recompute.py`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}.")
else:
    L.append("- `frozen_evaluator.py`: 0 rows to evaluate.")
L.append("")
L.append("## Limitations & Notes")
for s in result["limitations"]:
    L.append(f"- {s}")
L.append("- No translated_main_fair rows used; clean book_2023_2025 real-vig consensus_main only. No live wiring/API/secrets/bets; no SQLite opened.")
L.append("")
L.append("## Artifacts & Guardrails")
L.append(f"- Script, metrics JSON and this report live in `research/freebuff_runs/`; temporary prediction dumps deleted after frozen evaluator; appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`; no git commit/push.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L) + "\n")
log(f"report written {OUT_MD}")

# 5-line verified summary append (idempotent: do not duplicate if already present)
summary_lines = [
    "",
    "## FBQ-548 verified summary (2026-12-25)",
    f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); NFL coach first-15 scripted-drive EPA -> 1Q/1H alt-spread/total & early score; PBP 2023-2026 {pbp.game_id.nunique()} games, hist real-vig {len(panel):,} rows (translated_main_fair used=0), formal cells={len(formal_cells)}, BH<=0.05={int(np.sum(q_bh<=0.05))}, Holm<=0.05={int(np.sum(q_holm<=0.05))}, B=2000 gid/ET-date clustered.",
    f"2. **Mechanism:** first-15 scripted EPA gap mean={np.nanmean(tg['script_gap']):+.4f}, team-season persistence={[fnum(c['pearson'],3) for c in corrs_team]}, coach-team-season persistence={[fnum(c['pearson'],3) for c in corrs_coach]}, ICC coach-season={fnum(mech['persistence']['icc_coach_season'],3)}, team-season={fnum(mech['persistence']['icc_team_season'],3)}; OOS high-low tercile 1H total diff={fnum(mech.get('tercile_game_gap_diff',{}).get('h1_total',{}).get('diff_high_minus_low'),4)} CI={ci_str(mech.get('tercile_game_gap_diff',{}).get('h1_total',{}).get('ci95_game'))}, 1H margin diff={fnum(mech.get('tercile_game_gap_diff',{}).get('h1_margin',{}).get('diff_high_minus_low'),4)}.",
    f"3. **F1/F2 OOS vs B1_market_close:** hist strict variants {hist_strict}; PBP 1H/1Q closing-line proxy strict variants {pbp_strict}; hist sig cells={len(hist_sig)}, strongest Brier cell={best_b['fold']+'|'+best_b['target']+'|'+best_b['variant'] if best_b else 'none'} effect={fnum(best_b['effect'] if best_b else None)} q_BH={fnum(best_b['q_bh'] if best_b else None,4)}; selection ROI sig={len(sel_sig)}.",
    f"4. **F3 Dec-2026 real Kalshi:** quote_time_log global rows={int(qa.get('rows',0)):,} ET dates={int(qa.get('et_dates',0))}; NFL slice 1Q/1H market rows=0, NFL ET dates={f3_dates_all} (<15), results.jsonl NFL rows={n_res_nfl}; gate certifiable=False; F3 full-game diagnostic band settled rows={len(f3_entry_settled)}; maker sim shadow_sim NFL rows=0; frozen_evaluator n={fe_summary.get('n','0')} brier={fnum(fe_summary.get('brier_model'))} roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, blind_recompute={blind_summary.get('result')}.",
    f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0); shadow_sim fill-conditional maker sim; frozen_evaluator+blind_recompute with temp dumps deleted; zero SQLite opened, no live wiring/API/secrets/bets/git commit/push.",
    "",
]
existing = ""
if MASTER.exists():
    existing = MASTER.read_text()
if "## FBQ-548 verified summary" not in existing:
    with open(MASTER, "a") as fh:
        fh.write("\n".join(summary_lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
else:
    log("MASTER_FINDINGS.md already has FBQ-548 summary; skip append")

log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
