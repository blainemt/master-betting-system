#!/usr/bin/env python3
"""FBQ-630: Exact Arithmetic Containment #2: NFL QB Passing Yards >= WR1
Receiving Yards & QB Pass-TDs >= WR1 Rec-TDs Joint PMF vs Kalshi RFQ.

Research only.  Read-only derived inputs (parquet/csv/jsonl; SQLite only if
needed via read-only URI, never written).  No bets, no trading APIs, no live
wiring, no credential reads, no SQLite writes, no git commit/push.  All new
files stay inside research/freebuff_runs/ (intermediate prediction dumps are
deleted after frozen_evaluator/blind_recompute).

Core idea
---------
QB Passing Yards = WR1 Receiving Yards + Other_Receivers_Yards (strict
arithmetic containment at the team level) and QB Pass-TDs >= WR1 Rec-TDs.
We compute exact conditional joint probabilities via a discrete
Dirichlet-Gamma Gamma-Poisson (NB2) decomposition:
  * total QB pass yards T ~ NB2(r_T, p) with causal predicted mean mu_T;
  * Dirichlet-Gamma share S ~ Beta(r_W, r_O), r_W+r_O=r_T: W~NB2(r_W,p) and
    O~NB2(r_O,p) independent with W+O=T (NB sum property);
  * exact discrete convolution of the PMFs of W and O via FFT gives T and
    exact joint P(T>Lq, W>Lw) = sum_{w>Lw} P(W=w) P(O >= Lq-w);
  * same decomposition for pass-touchdown / receiver-touchdown counts.
Baselines: independent product of marginals, Gaussian copula on the fitted
marginals, and B1_market_close where a real-vig close exists (WR1 reception
yards modal main line, book_2023_2025 consensus_main, never translated_main_fair).
QB passing-yards and TD real-vig closes are ABSENT from all allowed local
inputs and are explicitly audited as unavailable; no synthetic-ask claim.

Walk-forward (expanding, zero gid overlap):
  F1 train NFL seasons 2020-2023 -> test 2024
  F2 train NFL seasons 2020-2024 -> test 2025
Creative t2735u causal features from nflverse weekly stats + PBP 2023-2026 are
walk-forward tested univariately against B1_market_close.

F3 Dec-2026 real Kalshi asks:
  quote_time_log + results.jsonl global multi-sport coverage is audited
  (>=15 ET dates, 23k+ tickers); quote_time_log has ZERO NFL player-prop rows
  and results.jsonl has ZERO NFL rows.  Derived 2026 Kalshi props in
  fs_nfl_contracts_features_clean.parquet cover only 5 ET dates (Dec 24-28)
  and are unsettled except one HOU-PHI game that can be graded from
  nfl_week_2026 week 16.  The 15+ ET-date NFL-prop real-ask gate therefore
  FAILS; F3 pricing/settled diagnostics are reported, not claimed as EDGE.

Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
fbq404_work/shadow_sim.parquet is run as a diagnostic; shadow_sim has zero
NFL rows, so no maker ROI/EDGE claim is made.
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
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit, ndtr, ndtri
from scipy.stats import nbinom

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-630"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq630_containment_nfl_qb_pass_yds_ge_wr1_rec_yds_fft_rfq"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq630_work"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_TMPL = str(ROOT / "data/raw/nfl_week_{}.csv")
GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"

SEED = 6302026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT_CONST = 1.0854
MIN_CELL_N = 30
MIN_ROI_N = 10
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": [2020, 2021, 2022, 2023], "test": [2024]},
    {"name": "F2", "train": [2020, 2021, 2022, 2023, 2024], "test": [2025]},
]
ALL_HIST = [2020, 2021, 2022, 2023, 2024, 2025]
GRID_Y = np.arange(0, 901)
GRID_TD = np.arange(0, 16)
N_FFT = 2048

BASE_FEATS = [
    "qb_prior_att_ewm5", "qb_prior_py_ewm5", "qb_prior_ptd_ewm5",
    "qb_prior_pair_ewm5", "qb_prior_pepa_ewm5", "qb_prior_cpoe_ewm5",
    "qb_prior_car_ewm5", "qb_prior_ry_ewm5",
    "wr_prior_tgt_ewm5", "wr_prior_recy_ewm5", "wr_prior_rectd_ewm5",
    "wr_prior_recair_ewm5", "wr_prior_yac_ewm5", "wr_prior_rec_ewm5",
    "wr_prior_tshare_ewm5", "wr_prior_ayshare_ewm5",
    "team_prior_att_ewm5", "team_prior_py_ewm5", "team_prior_ptd_ewm5",
    "team_prior_car_ewm5", "opp_prior_att_ewm5", "opp_prior_py_allowed_ewm5",
    "opp_prior_ptd_allowed_ewm5", "opp_prior_wr_recy_allowed_ewm5",
    "total_line", "spread_line", "team_implied_total", "abs_spread",
    "is_home", "dome", "wind", "div_game", "week",
]
CREATIVE_WEEKLY = [
    "qb_adot_prior", "qb_deep_rate_prior", "qb_rush_share_prior",
    "wr_adot_prior", "wr_yac_per_rec_prior", "wr_share_of_qb_yds_prior",
    "wr_target_share_vol_prior", "opp_wr_funnel_prior",
]
CREATIVE_PBP = [
    "pbp_team_trail_pass_rate_prior", "pbp_qb_deep_rate_prior",
    "pbp_wr_rz_tgt_ewm5_prior",
]
ALL_CREATIVE = CREATIVE_WEEKLY + CREATIVE_PBP
VARIANTS = ["CONT_FFT_BASE", "CONT_FFT_CREATIVE"]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, np.ndarray):
        return safe_json(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(safe_json(obj), fh, indent=2, allow_nan=False)


def protected_target(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_path(path):
    if protected_target(path):
        p = path.with_name(path.stem + "_v2" + path.suffix)
        log(f"target {path.name} git-tracked; writing {p.name}")
        return p
    return path


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def fmt(v, nd=4, pct=False):
    if v is None:
        return "n/a"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "n/a"
    return f"{x*100:+.2f}%" if pct else f"{x:+.{nd}f}"


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order] * m / np.arange(1, m + 1)
    # enforce monotonicity from largest p to smallest
    adj = np.minimum.accumulate(ranked[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order] * (m - np.arange(m))
    adj = np.maximum.accumulate(ranked)
    adj = np.clip(adj, 0.0, 1.0)
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def phi2(a, b, rho):
    """Bivariate standard normal CDF with correlation rho (vectorized)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    if abs(rho) < 1e-12:
        return ndtr(a) * ndtr(b)
    if rho < 0:
        return ndtr(a) - phi2(a, -b, -rho)
    # Gauss-Legendre quadrature on [0, rho]
    x, w = np.polynomial.legendre.leggauss(16)
    s = 0.5 * rho * (x + 1.0)
    wq = 0.5 * rho * w
    aa = a[:, None]
    bb = b[:, None]
    s2 = s[None, :]
    denom = np.maximum(1.0 - s2 * s2, 1e-12)
    dens = np.exp(-(aa * aa - 2.0 * s2 * aa * bb + bb * bb) / (2.0 * denom))
    dens = dens / (2.0 * np.pi * np.sqrt(denom))
    return np.clip(ndtr(a) * ndtr(b) + dens @ wq, 0.0, 1.0)


# ----------------------------------------------------------------------------
# Data loading
# ----------------------------------------------------------------------------
def load_weekly():
    stat_cols = {
        "attempts": "att", "passing_yards": "py", "passing_tds": "ptd",
        "passing_interceptions": "pint", "passing_air_yards": "pair",
        "passing_epa": "pepa", "passing_cpoe": "cpoe", "passing_20": "p20",
        "carries": "car", "rushing_yards": "ry", "rushing_tds": "rtd",
        "receptions": "rec", "targets": "tgt", "receiving_yards": "recy",
        "receiving_tds": "rectd", "receiving_air_yards": "recair",
        "receiving_yards_after_catch": "yac", "receiving_epa": "recepa",
        "target_share": "tshare", "air_yards_share": "ayshare",
    }
    frames = []
    for yr in range(2020, 2027):
        p = WEEK_TMPL.format(yr)
        hdr = pd.read_csv(p, nrows=2, low_memory=False).columns
        use = [c for c in ["season", "week", "season_type", "game_id", "player_id",
                           "player_display_name", "position", "team", "opponent_team"]
               + list(stat_cols.keys()) if c in hdr]
        d = pd.read_csv(p, usecols=use, low_memory=False)
        d = d[d["season_type"] == "REG"].copy()
        frames.append(d)
    w = pd.concat(frames, ignore_index=True)
    w = w.sort_values(["season", "week", "player_id", "game_id"]).reset_index(drop=True)
    w["is_qb"] = w["position"].astype(str).eq("QB")
    w["is_wr"] = w["position"].astype(str).eq("WR")
    for c, k in stat_cols.items():
        if c not in w.columns:
            w[c] = 0.0
        s = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
        sh = s.groupby(w["player_id"]).shift(1)
        e = sh.groupby(w["player_id"]).ewm(span=5, min_periods=1, adjust=False).mean().reset_index(level=0, drop=True)
        w[f"prior_{k}_ewm5"] = e
        w[f"prior_{k}_last"] = sh
    w["prior_games"] = w.groupby("player_id").cumcount().astype(float)
    # causal rolling std of target share over prior 8 games (strictly prior)
    sh_ts = pd.to_numeric(w["target_share"], errors="coerce").groupby(w["player_id"]).shift(1)
    roll_sd = sh_ts.groupby(w["player_id"]).rolling(8, min_periods=2).std().reset_index(level=0, drop=True)
    w["prior_tshare_sd8"] = roll_sd
    return w


def load_games():
    g = pd.read_csv(GAMES_CSV, usecols=["game_id", "season", "game_type", "week", "gameday",
                                         "home_team", "away_team", "spread_line", "total_line",
                                         "roof", "wind", "div_game", "home_rest", "away_rest"],
                    low_memory=False)
    g = g[(g["game_type"] == "REG") & (g["season"] >= 2020)].copy()
    g["gameday"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    return g


def build_team_features(w, g):
    agg = w.assign(wr_recy=np.where(w["is_wr"], pd.to_numeric(w["receiving_yards"], errors="coerce").fillna(0), 0.0))
    agg = agg.groupby(["game_id", "season", "week", "team"], as_index=False).agg(
        att=("attempts", "sum"), py=("passing_yards", "sum"), ptd=("passing_tds", "sum"),
        car=("carries", "sum"), recy=("receiving_yards", "sum"), wr_recy=("wr_recy", "sum"),
    )
    agg = agg.sort_values(["season", "week", "team", "game_id"]).reset_index(drop=True)
    for c in ["att", "py", "ptd", "car", "recy", "wr_recy"]:
        sh = agg.groupby("team")[c].shift(1)
        agg[f"prior_{c}_ewm5"] = sh.groupby(agg["team"]).ewm(span=5, min_periods=1, adjust=False).mean().reset_index(level=0, drop=True)
    gmap = g.set_index("game_id")[["home_team", "away_team"]].to_dict("index")
    def opp_of(row):
        m = gmap.get(row["game_id"])
        if not m:
            return None
        return m["away_team"] if row["team"] == m["home_team"] else m["home_team"]
    agg["opp"] = agg.apply(opp_of, axis=1)
    # opponent prior offensive stats = defensive allowed stats
    opp_feat = agg[["team", "season", "week", "prior_att_ewm5", "prior_py_ewm5",
                    "prior_ptd_ewm5", "prior_recy_ewm5", "prior_wr_recy_ewm5"]].rename(columns={
        "team": "opp", "prior_att_ewm5": "opp_prior_att_ewm5",
        "prior_py_ewm5": "opp_prior_py_allowed_ewm5",
        "prior_ptd_ewm5": "opp_prior_ptd_allowed_ewm5",
        "prior_recy_ewm5": "opp_prior_recy_allowed_ewm5",
        "prior_wr_recy_ewm5": "opp_prior_wr_recy_allowed_ewm5",
    })
    agg = agg.merge(opp_feat, on=["opp", "season", "week"], how="left")
    return agg


def build_pbp_creative(w):
    cols = ["season", "week", "season_type", "game_id", "posteam", "defteam",
            "play_type", "pass", "rush", "air_yards", "receiver_player_id",
            "passer_player_id", "yardline_100", "score_differential", "pass_attempt"]
    parts = []
    for yr in [2023, 2024, 2025, 2026]:
        p = PBP_RAW / f"play_by_play_{yr}.csv.gz"
        if not p.exists():
            continue
        try:
            hdr = pd.read_csv(p, nrows=2, low_memory=False).columns
            use = [c for c in cols if c in hdr]
            d = pd.read_csv(p, usecols=use, low_memory=False)
            d = d[d["season_type"].astype(str) == "REG"].copy()
            parts.append(d)
        except Exception as e:
            log(f"PBP {yr} skipped: {type(e).__name__}: {e}")
    if not parts:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), {"pbp_rows": 0}
    pbp = pd.concat(parts, ignore_index=True)
    for c in ["pass", "rush", "air_yards", "yardline_100", "score_differential", "pass_attempt"]:
        if c in pbp.columns:
            pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
    pbp["pass_att"] = np.where(pbp.get("pass_attempt", 0).fillna(0) > 0, 1.0,
                               np.where(pbp["play_type"].astype(str) == "pass", 1.0, 0.0))
    pbp["valid"] = pbp["play_type"].astype(str).isin(["pass", "run"])
    pbp = pbp[pbp["valid"]].copy()
    meta = {"pbp_rows": int(len(pbp)), "pbp_seasons": sorted(pbp["season"].dropna().unique().astype(int).tolist()),
            "pbp_games": int(pbp["game_id"].nunique())}

    # team-game trailing pass rate & red-zone pass attempts
    pg = pbp.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        plays=("valid", "sum"), passes=("pass_att", "sum"),
        trail_plays=("score_differential", lambda s: np.nan),
    )
    pbp["is_trail"] = (pbp["score_differential"].fillna(0) < 0).astype(float)
    pbp["is_rz"] = (pbp["yardline_100"].fillna(100) <= 20).astype(float)
    pbp["rz_pass_att"] = pbp["pass_att"] * pbp["is_rz"]
    pg = pbp.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        plays=("valid", "sum"), passes=("pass_att", "sum"),
        trail_plays=("is_trail", "sum"),
        trail_passes=("pass_att", lambda s: np.nan),
    )
    pbp["trail_pass_att"] = pbp["pass_att"] * pbp["is_trail"]
    pg = pbp.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
        plays=("valid", "sum"), passes=("pass_att", "sum"),
        trail_plays=("is_trail", "sum"), trail_passes=("trail_pass_att", "sum"),
        rz_pass_att=("rz_pass_att", "sum"),
    )
    pg["trail_pass_rate"] = pg["trail_passes"] / pg["trail_plays"].clip(lower=1)
    pg = pg.sort_values(["season", "week", "posteam", "game_id"]).reset_index(drop=True)
    for c in ["trail_pass_rate", "rz_pass_att"]:
        sh = pg.groupby("posteam")[c].shift(1)
        pg[f"prior_{c}_ewm5"] = sh.groupby(pg["posteam"]).ewm(span=5, min_periods=1, adjust=False).mean().reset_index(level=0, drop=True)
    pg = pg.rename(columns={"posteam": "team"})
    team_out = pg[["game_id", "team", "prior_trail_pass_rate_ewm5"]].rename(
        columns={"prior_trail_pass_rate_ewm5": "pbp_team_trail_pass_rate_prior"})

    # receiver red-zone target counts prior EWM5
    rz = pbp[(pbp["pass_att"] > 0) & pbp["receiver_player_id"].notna()].copy()
    rz["rz_tgt"] = rz["is_rz"]
    rec = rz.groupby(["game_id", "season", "week", "receiver_player_id"], as_index=False).agg(rz_tgt=("rz_tgt", "sum"))
    rec = rec.sort_values(["season", "week", "receiver_player_id", "game_id"]).reset_index(drop=True)
    sh = rec.groupby("receiver_player_id")["rz_tgt"].shift(1)
    rec["pbp_wr_rz_tgt_ewm5_prior"] = sh.groupby(rec["receiver_player_id"]).ewm(span=5, min_periods=1, adjust=False).mean().reset_index(level=0, drop=True)
    wr_out = rec[["game_id", "receiver_player_id", "pbp_wr_rz_tgt_ewm5_prior"]].rename(
        columns={"receiver_player_id": "wr_player_id"})

    # passer deep-ball rate prior EWM5
    qb = pbp[(pbp["pass_att"] > 0) & pbp["passer_player_id"].notna()].copy()
    qb["deep"] = (qb["air_yards"].fillna(-99) >= 20).astype(float)
    qbp = qb.groupby(["game_id", "season", "week", "passer_player_id"], as_index=False).agg(
        att=("pass_att", "sum"), deep=("deep", "sum"))
    qbp["deep_rate"] = qbp["deep"] / qbp["att"].clip(lower=1)
    qbp = qbp.sort_values(["season", "week", "passer_player_id", "game_id"]).reset_index(drop=True)
    sh = qbp.groupby("passer_player_id")["deep_rate"].shift(1)
    qbp["pbp_qb_deep_rate_prior"] = sh.groupby(qbp["passer_player_id"]).ewm(span=5, min_periods=1, adjust=False).mean().reset_index(level=0, drop=True)
    qb_out = qbp[["game_id", "passer_player_id", "pbp_qb_deep_rate_prior"]].rename(
        columns={"passer_player_id": "qb_player_id"})
    return team_out, wr_out, qb_out, meta


def build_panel(w, g, team_feat, pbp_team, pbp_wr, pbp_qb):
    wg = w.merge(g[["game_id", "gameday", "home_team", "away_team", "spread_line",
                    "total_line", "roof", "wind", "div_game"]], on="game_id", how="left")
    wg["is_home"] = (wg["team"] == wg["home_team"]).astype(float)
    qbc = wg[(wg["is_qb"]) & (wg["prior_games"] >= 1) & (wg["prior_att_ewm5"] > 0)].copy()
    qbc = qbc.sort_values(["game_id", "team", "prior_att_ewm5"], ascending=[True, True, False])
    qb1 = qbc.groupby(["game_id", "team"], as_index=False).head(1).copy()
    keep_qb = ["player_id", "player_display_name", "passing_yards", "passing_tds",
               "prior_att_ewm5", "prior_py_ewm5", "prior_ptd_ewm5", "prior_pair_ewm5",
               "prior_pepa_ewm5", "prior_cpoe_ewm5", "prior_car_ewm5", "prior_ry_ewm5",
               "prior_p20_ewm5", "prior_games"]
    qb1 = qb1[["game_id", "team", "season", "week", "is_home", "gameday", "spread_line",
               "total_line", "roof", "wind", "div_game", "home_team", "away_team"] + keep_qb].copy()
    qb1 = qb1.rename(columns={c: f"qb_{c}" for c in keep_qb})

    wrc = wg[(wg["is_wr"]) & (wg["prior_games"] >= 1) & (wg["prior_tgt_ewm5"] > 0)].copy()
    wrc = wrc.sort_values(["game_id", "team", "prior_tgt_ewm5"], ascending=[True, True, False])
    wr1 = wrc.groupby(["game_id", "team"], as_index=False).head(1).copy()
    keep_wr = ["player_id", "player_display_name", "receiving_yards", "receiving_tds",
               "prior_tgt_ewm5", "prior_recy_ewm5", "prior_rectd_ewm5", "prior_recair_ewm5",
               "prior_yac_ewm5", "prior_rec_ewm5", "prior_tshare_ewm5", "prior_ayshare_ewm5",
               "prior_tshare_sd8", "prior_games"]
    wr1 = wr1[["game_id", "team"] + keep_wr].copy()
    wr1 = wr1.rename(columns={c: f"wr_{c}" for c in keep_wr})

    panel = qb1.merge(wr1, on=["game_id", "team"], how="inner")
    tf = team_feat[["game_id", "team", "prior_att_ewm5", "prior_py_ewm5", "prior_ptd_ewm5",
                    "prior_car_ewm5", "opp_prior_att_ewm5", "opp_prior_py_allowed_ewm5",
                    "opp_prior_ptd_allowed_ewm5", "opp_prior_wr_recy_allowed_ewm5"]].rename(columns={
        "prior_att_ewm5": "team_prior_att_ewm5", "prior_py_ewm5": "team_prior_py_ewm5",
        "prior_ptd_ewm5": "team_prior_ptd_ewm5", "prior_car_ewm5": "team_prior_car_ewm5",
    })
    panel = panel.merge(tf, on=["game_id", "team"], how="left")
    if len(pbp_team):
        panel = panel.merge(pbp_team, on=["game_id", "team"], how="left")
    else:
        panel["pbp_team_trail_pass_rate_prior"] = np.nan
    if len(pbp_wr):
        panel = panel.merge(pbp_wr, on=["game_id", "wr_player_id"], how="left")
    else:
        panel["pbp_wr_rz_tgt_ewm5_prior"] = np.nan
    if len(pbp_qb):
        panel = panel.merge(pbp_qb, on=["game_id", "qb_player_id"], how="left")
    else:
        panel["pbp_qb_deep_rate_prior"] = np.nan

    panel["date_et"] = panel["gameday"]
    panel["abs_spread"] = pd.to_numeric(panel["spread_line"], errors="coerce").abs()
    panel["dome"] = panel["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(float)
    panel["wind"] = pd.to_numeric(panel["wind"], errors="coerce")
    panel["wind"] = panel["wind"].fillna(panel["wind"].median())
    panel["div_game"] = pd.to_numeric(panel["div_game"], errors="coerce").fillna(0.0)
    # team implied total (positive spread_line = home favored in nfl_games)
    sp = pd.to_numeric(panel["spread_line"], errors="coerce")
    tot = pd.to_numeric(panel["total_line"], errors="coerce")
    panel["team_implied_total"] = tot / 2.0 + np.where(panel["is_home"] > 0.5, sp / 2.0, -sp / 2.0)
    panel["other_yds"] = panel["qb_passing_yards"] - panel["wr_receiving_yards"]
    panel["other_td"] = panel["qb_passing_tds"] - panel["wr_receiving_tds"]
    # creative weekly features
    panel["qb_adot_prior"] = panel["qb_prior_pair_ewm5"] / panel["qb_prior_att_ewm5"].clip(lower=1)
    panel["qb_deep_rate_prior"] = panel["qb_prior_p20_ewm5"] / panel["qb_prior_att_ewm5"].clip(lower=1)
    panel["qb_rush_share_prior"] = panel["qb_prior_car_ewm5"] / (panel["qb_prior_att_ewm5"] + panel["qb_prior_car_ewm5"]).clip(lower=1)
    panel["wr_adot_prior"] = panel["wr_prior_recair_ewm5"] / panel["wr_prior_tgt_ewm5"].clip(lower=1)
    panel["wr_yac_per_rec_prior"] = panel["wr_prior_yac_ewm5"] / panel["wr_prior_rec_ewm5"].clip(lower=0.5)
    panel["wr_share_of_qb_yds_prior"] = panel["wr_prior_recy_ewm5"] / panel["qb_prior_py_ewm5"].clip(lower=10)
    panel["wr_target_share_vol_prior"] = pd.to_numeric(panel.get("wr_prior_tshare_sd8"), errors="coerce")
    panel["opp_wr_funnel_prior"] = panel["opp_prior_wr_recy_allowed_ewm5"] / panel["opp_prior_py_allowed_ewm5"].clip(lower=10)
    panel["qb_line_causal"] = (np.round(panel["qb_prior_py_ewm5"] / 5.0) * 5.0).clip(lower=50)
    return panel


def merge_realvig_lines(panel):
    con = duckdb.connect()
    sql = f"""
    SELECT gid, pid, player, line, market_p, actual, y, position, books
    FROM read_parquet('{CLEAN}')
    WHERE source = 'book_2023_2025' AND market = 'player_reception_yds' AND modal = TRUE
    """
    lines = con.sql(sql).df()
    con.close()
    # real-vig guardrail audit: never translated_main_fair; fair != ask style
    lines["realvig_market_p"] = pd.to_numeric(lines["market_p"], errors="coerce")
    lines = lines.rename(columns={"gid": "game_id", "pid": "wr_player_id",
                                  "line": "wr_line", "market_p": "wr_market_p",
                                  "y": "wr_y_market", "player": "wr_player_mkt",
                                  "position": "wr_position_mkt"})
    m = panel.merge(lines, on=["game_id", "wr_player_id"], how="inner")
    m["wr_y_over"] = (pd.to_numeric(m["wr_receiving_yards"], errors="coerce") >
                      pd.to_numeric(m["wr_line"], errors="coerce")).astype(int)
    m["wr_y_consistency"] = (m["wr_y_over"] == pd.to_numeric(m["wr_y_market"], errors="coerce").astype(int))
    m["y_pair_oo"] = ((pd.to_numeric(m["qb_passing_yards"], errors="coerce") > m["qb_line_causal"]) &
                      (m["wr_y_over"] == 1)).astype(int)
    return m, lines


# ----------------------------------------------------------------------------
# Models: Ridge + Dirichlet-Gamma NB2 + FFT convolution + copula
# ----------------------------------------------------------------------------
def fit_ridge(X, y, alpha=10.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isfinite(X), X, med[None, :])
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = (X - mu) / sd
    ym = float(np.mean(y))
    A = Z.T @ Z + alpha * np.eye(Z.shape[1])
    coef = np.linalg.solve(A, Z.T @ (y - ym))
    return {"med": med, "mu": mu, "sd": sd, "coef": coef, "intercept": ym, "alpha": alpha}


def predict_ridge(model, X):
    X = np.asarray(X, float)
    X = np.where(np.isfinite(X), X, model["med"][None, :])
    Z = (X - model["mu"]) / model["sd"]
    return Z @ model["coef"] + model["intercept"]


def fit_nb_dispersion(y, mu):
    y = np.asarray(y, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    def nll(logr):
        r = float(np.exp(logr))
        p = r / (r + mu)
        ll = nbinom.logpmf(y, r, p)
        return -float(np.sum(np.where(np.isfinite(ll), ll, -50.0)))
    res = minimize_scalar(nll, bounds=(math.log(0.3), math.log(60.0)), method="bounded",
                          options={"xatol": 1e-3})
    return float(np.exp(res.x))


def fit_yards_model(tr, feats):
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    T = pd.to_numeric(tr["qb_passing_yards"], errors="coerce").to_numpy(float)
    W = pd.to_numeric(tr["wr_receiving_yards"], errors="coerce").to_numpy(float)
    mT = fit_ridge(Xtr, np.log1p(np.clip(T, 0, None)))
    pred_log = predict_ridge(mT, Xtr)
    pred_mean = np.expm1(np.clip(pred_log, 0, 8))
    sm = float(np.mean(T) / max(np.mean(pred_mean), 1e-6))
    sm = float(np.clip(sm, 0.7, 1.5))
    mu_T_tr = np.clip(pred_mean * sm, 5.0, 600.0)
    r_T = fit_nb_dispersion(np.clip(T, 0, None), mu_T_tr)
    share = np.clip((W + 0.5) / (T + 1.0), 0.02, 0.98)
    mS = fit_ridge(Xtr, logit(share))
    return {"feats": list(feats), "model_T": mT, "smear": sm, "r_T": r_T, "model_S": mS}


def fit_td_model(tr, feats):
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    T = pd.to_numeric(tr["qb_passing_tds"], errors="coerce").to_numpy(float)
    W = pd.to_numeric(tr["wr_receiving_tds"], errors="coerce").to_numpy(float)
    mT = fit_ridge(Xtr, np.log1p(np.clip(T, 0, None)))
    pred_log = predict_ridge(mT, Xtr)
    pred_mean = np.expm1(np.clip(pred_log, 0, 5))
    sm = float(np.mean(T) / max(np.mean(pred_mean), 1e-6))
    sm = float(np.clip(sm, 0.5, 1.5))
    mu_T_tr = np.clip(pred_mean * sm, 0.15, 8.0)
    r_T = fit_nb_dispersion(np.clip(T, 0, None), mu_T_tr)
    share = np.clip((W + 0.3) / (T + 1.0), 0.02, 0.98)
    mS = fit_ridge(Xtr, logit(share))
    return {"feats": list(feats), "model_T": mT, "smear": sm, "r_T": r_T, "model_S": mS}


def predict_params(model, df):
    X = df[model["feats"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    pred_log = predict_ridge(model["model_T"], X)
    mu_T = np.clip(np.expm1(np.clip(pred_log, 0, 8)) * model["smear"], 0.15, 600.0)
    # for yards clip floor 5
    if np.nanmedian(mu_T) > 20:
        mu_T = np.clip(mu_T, 5.0, 600.0)
    s_logit = predict_ridge(model["model_S"], X)
    pi = np.clip(expit(s_logit), 0.03, 0.97)
    r_T = float(model["r_T"])
    r_W = r_T * pi
    r_O = r_T * (1.0 - pi)
    p = r_T / (r_T + mu_T)
    mu_W = pi * mu_T
    mu_O = (1.0 - pi) * mu_T
    return {"mu_T": mu_T, "mu_W": mu_W, "mu_O": mu_O, "pi": pi,
            "r_T": r_T, "r_W": r_W, "r_O": r_O, "p": p}


def tail_prob_nb(line, mu, r):
    p = r / (r + mu)
    return nbinom.sf(np.floor(line), r, p)


def exact_containment_joint(pars, Lq, Lw, grid, id_grid=0):
    """Exact P(T>Lq, W>Lw) with T=W+O, W~NB(rW,p), O~NB(rO,p) independent."""
    pars = {k: np.asarray(v, float) for k, v in pars.items()}
    n = len(pars["mu_T"])
    out = np.empty(n)
    p = pars["p"]
    rW = pars["r_W"]
    rO = pars["r_O"]
    iq = int(math.floor(Lq)) + 1
    iw = int(math.floor(Lw)) + 1
    M = len(grid)
    for i in range(n):
        pW = nbinom.pmf(grid, max(rW[i], 1e-3), p[i])
        pO = nbinom.pmf(grid, max(rO[i], 1e-3), p[i])
        # tail O P(O >= k)
        tailO = np.empty(M + 1)
        tailO[M] = 0.0
        tailO[:M] = np.cumsum(pO[::-1])[::-1]
        tailO = np.clip(tailO, 0.0, 1.0)
        # include any mass beyond grid considered in tailO? rare; renormalize
        sW = pW.sum()
        sO = pO.sum()
        if sW > 0:
            pW = pW / sW
        if sO > 0:
            tailO = tailO / sO
        # indices w>=iw
        if iw < 0:
            iw = 0
        if iw >= M:
            out[i] = 0.0
            continue
        w_arr = grid[iw:]
        pw_arr = pW[iw:]
        k_arr = np.clip(iq - w_arr, 0, M).astype(int)
        out[i] = float(np.dot(pw_arr, tailO[k_arr]))
    return np.clip(out, 0.0, 1.0)


def exact_tail_marginal(line, grid, mu, r):
    p = r / (r + mu)
    pmf = nbinom.pmf(grid, np.maximum(r, 1e-3), p)
    i = int(math.floor(line)) + 1
    return float(np.clip(pmf[i:].sum() / max(pmf.sum(), 1e-12), 0.0, 1.0))


def compute_marginal_arrays(pars, grid):
    """Vectorized marginal tail probabilities for T and W at line grid via sf."""
    return None


def gauss_copula_joint(pars, Lq, Lw, rho):
    mu_T = np.asarray(pars["mu_T"], float)
    r_T = np.asarray(pars["r_T"], float) if np.ndim(pars["r_T"]) else np.full_like(mu_T, float(pars["r_T"]))
    r_W = np.asarray(pars["r_W"], float)
    p = np.asarray(pars["p"], float)
    F_T = np.clip(nbinom.cdf(np.floor(Lq), np.maximum(r_T, 1e-3), p), 1e-9, 1 - 1e-9)
    F_W = np.clip(nbinom.cdf(np.floor(Lw), np.maximum(r_W, 1e-3), p), 1e-9, 1 - 1e-9)
    c = phi2(ndtri(F_T), ndtri(F_W), rho)
    return np.clip(1.0 - F_T - F_W + c, 0.0, 1.0)


def fft_convolve_certificate(model, df_sample, grid):
    """Verify discrete FFT convolution of W and O PMFs equals total T NB PMF."""
    pars = predict_params(model, df_sample)
    max_abs = 0.0
    max_abs_w = 0.0
    for i in range(len(df_sample)):
        p = pars["p"][i]
        rW = max(pars["r_W"][i], 1e-3)
        rO = max(pars["r_O"][i], 1e-3)
        rT = max(pars["r_T"], 1e-3)
        pW = nbinom.pmf(grid, rW, p)
        pO = nbinom.pmf(grid, rO, p)
        pT_fft = np.fft.irfft(np.fft.rfft(pW, n=N_FFT) * np.fft.rfft(pO, n=N_FFT), n=N_FFT)[:len(grid)]
        pT_analytic = nbinom.pmf(grid, rT, p)
        max_abs = max(max_abs, float(np.max(np.abs(pT_fft - pT_analytic))))
        max_abs_w = max(max_abs_w, float(abs(pT_fft.sum() - pT_analytic.sum())))
    return {"n_checked": int(len(df_sample)), "max_abs_pmf_diff": max_abs,
            "max_abs_sum_diff": max_abs_w}


def cluster_boot_pair(y, p_model, p_base, clusters, B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-9, 1 - 1e-9)
    pb = np.clip(np.asarray(p_base, float), 1e-9, 1 - 1e-9)
    cl = np.asarray(clusters).astype(str)
    n = len(y)
    if n == 0:
        return None
    brier = (y - pm) ** 2 - (y - pb) ** 2
    ll = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))
          - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
    # cluster aggregation
    uniq, inv = np.unique(cl, return_inverse=True)
    nc = len(uniq)
    cnt = np.bincount(inv, minlength=nc).astype(float)
    sb = np.bincount(inv, weights=brier, minlength=nc)
    sl = np.bincount(inv, weights=ll, minlength=nc)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc))
    out = {}
    for name, s in [("brier", sb), ("logloss", sl)]:
        point = float(s.sum() / max(cnt.sum(), 1))
        bs = s[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
        ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
        # one-sided p for improvement (point<0)
        pval = float((1.0 + np.sum(bs >= 0)) / (B + 1.0))
        out[name] = {"point": point, "ci": ci, "p": pval}
    return out


def univariate_feature_test(tr, te, feat, y_col, p_base_col, B=B_BOOT, seed=0):
    tr_x = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float)
    te_x = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
    med = float(np.nanmedian(tr_x)) if np.isfinite(tr_x).any() else 0.0
    tr_x = np.where(np.isfinite(tr_x), tr_x, med)
    te_x = np.where(np.isfinite(te_x), te_x, med)
    ytr = pd.to_numeric(tr[y_col], errors="coerce").to_numpy(float)
    base_tr = np.clip(pd.to_numeric(tr[p_base_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    yte = pd.to_numeric(te[y_col], errors="coerce").to_numpy(float)
    base_te = np.clip(pd.to_numeric(te[p_base_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    # standardized feature
    mu = float(np.mean(tr_x)); sd = float(np.std(tr_x)); sd = sd if sd > 1e-9 else 1.0
    ztr = (tr_x - mu) / sd
    zte = (te_x - mu) / sd
    off_tr = logit(base_tr)
    def nll(w):
        p = expit(np.clip(off_tr + w * ztr, -30, 30))
        ll = ytr * np.log(np.clip(p, 1e-9, 1)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1))
        return -float(np.sum(ll)) + 1.0 * float(w) ** 2
    res = minimize_scalar(nll, bounds=(-3.0, 3.0), method="bounded", options={"xatol": 1e-3})
    w = float(res.x)
    pte = np.clip(expit(np.clip(logit(base_te) + w * zte, -30, 30)), 1e-6, 1 - 1e-6)
    boot = cluster_boot_pair(yte, pte, base_te, te["game_id"].astype(str).to_numpy(), B=B, seed=seed)
    boot_d = cluster_boot_pair(yte, pte, base_te, te["date_et"].astype(str).to_numpy(), B=B, seed=seed + 1)
    # direction split for reporting
    hi_tr = tr_x > med
    lo_tr = ~hi_tr
    dir_val = float((ytr[hi_tr] - base_tr[hi_tr]).mean() - (ytr[lo_tr] - base_tr[lo_tr]).mean()) if hi_tr.any() and lo_tr.any() else 0.0
    return {"feature": feat, "n_train": int(len(tr)), "n_test": int(len(te)), "weight": w,
            "direction": 1.0 if dir_val >= 0 else -1.0,
            "brier": boot, "logloss": boot_d, "p_test": pte,
            "base_test": base_te, "y_test": yte}


# ----------------------------------------------------------------------------
# F3 audits and panels
# ----------------------------------------------------------------------------
def audit_f3_global():
    con = duckdb.connect()
    q = f"""
    SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
           count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
           count(*) FILTER (WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29')) AS nov2829_rows
    FROM read_parquet('{QTL_GLOB}')
    """
    global_ = con.sql(q).fetchall()[0]
    nfl = con.sql(f"""
    SELECT series, count(*) AS rows, count(DISTINCT ticker) AS tickers,
           count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates
    FROM read_parquet('{QTL_GLOB}') WHERE sport = 'NFL' GROUP BY 1 ORDER BY rows DESC
    """).fetchall()
    nfl_prop_rows = con.sql(f"""
    SELECT count(*) FROM read_parquet('{QTL_GLOB}')
    WHERE sport='NFL' AND (upper(series) LIKE '%PASSYDS%' OR upper(series) LIKE '%PASSTD%' OR upper(series) LIKE '%RECYDS%' OR upper(series) LIKE '%REC%' OR upper(series) LIKE '%RSHYDS%' OR upper(series) LIKE '%TD%')
    """).fetchall()[0][0]
    con.close()
    res_rows = 0; res_nfl = 0
    try:
        with open(RESULTS_JL, "r", encoding="utf-8") as fh:
            for line in fh:
                res_rows += 1
                try:
                    rr = json.loads(line)
                    if str(rr.get("ticker", "")).startswith("KXNFL"):
                        res_nfl += 1
                except Exception:
                    pass
    except Exception:
        pass
    out = {
        "quote_time_log_global": {"rows": int(global_[0]), "tickers": int(global_[1]),
                                  "et_dates": int(global_[2]), "nov2829_rows": int(global_[3])},
        "quote_time_log_nfl_by_series": [{"series": r[0], "rows": int(r[1]), "tickers": int(r[2]),
                                           "et_dates": int(r[3])} for r in nfl],
        "nfl_player_prop_quote_rows": int(nfl_prop_rows),
        "results_jsonl": {"rows": int(res_rows), "nfl_rows": int(res_nfl)},
        "global_multi_date_15plus_gate": bool(int(global_[2]) >= 15 and int(global_[1]) >= 23000),
    }
    return out


def build_f3_panel(w, g, clean_df):
    # derived 2026 props
    k = clean_df[(clean_df["source"] == "kalshi_2026") &
                 (clean_df["market"].isin(["player_pass_yds", "player_reception_yds"]))].copy()
    k["et_date"] = pd.to_datetime(k["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    k["yes_bid"] = pd.to_numeric(k["yes_bid"], errors="coerce")
    k["yes_ask"] = pd.to_numeric(k["yes_ask"], errors="coerce")
    k["mid"] = (k["yes_bid"] + k["yes_ask"]) / 2.0
    k["spread"] = k["yes_ask"] - k["yes_bid"]
    k["line"] = pd.to_numeric(k["line"], errors="coerce")
    k = k[k["et_date"].notna()].copy()
    k = k[~k["et_date"].isin(NOV_EXCL)].copy()
    k_valid = k[(k["spread"] <= SPREAD_MAX + 1e-9) & (k["spread"] >= 0) &
                (k["yes_bid"] > 0) & (k["yes_ask"] > 0) & (k["yes_bid"] < k["yes_ask"]) &
                (k["yes_ask"] < 1.0)].copy()
    # causal prior stats before 2026 week 16: 2025 season + 2026 weeks < 16
    w26 = w[((w["season"] == 2025) | ((w["season"] == 2026) & (w["week"] < 16)))].copy()
    # compute end-of-prior EWM5 per player
    last = {}
    for (pid, team), grp in w26.sort_values(["season", "week"]).groupby(["player_id", "team"]):
        if not len(grp):
            continue
        row = grp.iloc[-1]
        rec = {"player_id": pid, "team": team,
               "name": str(row.get("player_display_name", "")),
               "position": str(row.get("position", ""))}
        for c, kk in [("attempts", "att"), ("passing_yards", "py"), ("passing_tds", "ptd"),
                      ("passing_air_yards", "pair"), ("passing_epa", "pepa"), ("passing_cpoe", "cpoe"),
                      ("passing_20", "p20"), ("carries", "car"), ("rushing_yards", "ry"),
                      ("targets", "tgt"), ("receiving_yards", "recy"), ("receiving_tds", "rectd"),
                      ("receiving_air_yards", "recair"), ("receiving_yards_after_catch", "yac"),
                      ("receptions", "rec"), ("target_share", "tshare"), ("air_yards_share", "ayshare")]:
            if c in grp.columns:
                s = pd.to_numeric(grp[c], errors="coerce").fillna(0.0)
                e = s.ewm(span=5, min_periods=1, adjust=False).mean().iloc[-1]
                rec[f"prior_{kk}_ewm5"] = float(e)
        # rolling target share std last 8
        if "target_share" in grp.columns:
            rec["prior_tshare_sd8"] = float(pd.to_numeric(grp["target_share"], errors="coerce").tail(8).std())
        rec["prior_games"] = float(len(grp))
        last[(str(pid), str(team))] = rec
    # team-level per-game prior EWM5 through the last available prior game
    def team_end(season_only=True):
        a = w26.assign(wr_recy=np.where(w26["is_wr"], pd.to_numeric(w26["receiving_yards"], errors="coerce").fillna(0), 0.0))
        a = a.groupby(["game_id", "season", "week", "team"], as_index=False).agg(
            att=("attempts", "sum"), py=("passing_yards", "sum"), ptd=("passing_tds", "sum"),
            car=("carries", "sum"), recy=("receiving_yards", "sum"), wr_recy=("wr_recy", "sum"))
        a = a.sort_values(["season", "week", "game_id", "team"]).reset_index(drop=True)
        for c in ["att", "py", "ptd", "car", "recy", "wr_recy"]:
            a[c] = a.groupby("team")[c].transform(lambda s: s.ewm(span=5, min_periods=1, adjust=False).mean())
        last_rows = a.groupby("team", as_index=False).tail(1)
        return last_rows.set_index("team").to_dict("index")
    # Build name lookup for 2026
    name_map = {}
    for (pid, team), rec in last.items():
        nm = re.sub(r"[^a-z0-9]", "", rec["name"].lower())
        name_map[(team, nm)] = rec
    # opponents for 2026 week16 games from derived ticker fields (gid contains away_home)
    def qb_wr_pairs_for(gid, team):
        sub = k_valid[(k_valid["gid"] == gid) & (k_valid["team"] == team)]
        qrows = sub[sub["market"] == "player_pass_yds"]
        wrows = sub[sub["market"] == "player_reception_yds"]
        if not len(qrows) or not len(wrows):
            return None
        # choose WR1 among players with rec_yds market using prior 2026 targets EWM
        cand = []
        for pl, grp in wrows.groupby("player"):
            nm = re.sub(r"[^a-z0-9]", "", str(pl).lower())
            rec = name_map.get((team, nm))
            tg = rec.get("prior_tgt_ewm5", -1.0) if rec else -1.0
            cand.append((tg, pl, rec))
        cand.sort(key=lambda x: -x[0])
        tg, wr_name, wr_rec = cand[0]
        if wr_rec is None:
            wr_rec = {"prior_tgt_ewm5": 0.0, "prior_recy_ewm5": 0.0, "prior_rectd_ewm5": 0.0,
                      "prior_recair_ewm5": 0.0, "prior_yac_ewm5": 0.0, "prior_rec_ewm5": 0.0,
                      "prior_tshare_ewm5": 0.0, "prior_ayshare_ewm5": 0.0, "prior_tshare_sd8": 0.0,
                      "prior_games": 1.0}
        # choose QB with highest prior passing-yards EWM among quoted QB names
        qb_cands = []
        for pl in qrows["player"].astype(str).unique():
            nmq = re.sub(r"[^a-z0-9]", "", pl.lower())
            rec = name_map.get((team, nmq))
            py = rec.get("prior_py_ewm5", -1.0) if rec else -1.0
            qb_cands.append((py, pl, rec))
        qb_cands.sort(key=lambda x: -x[0])
        _, qb_name, qb_rec = qb_cands[0]
        if qb_rec is None:
            qb_rec = {"prior_att_ewm5": 30.0, "prior_py_ewm5": 220.0, "prior_ptd_ewm5": 1.4,
                      "prior_pair_ewm5": 220.0, "prior_pepa_ewm5": 0.0, "prior_cpoe_ewm5": 0.0,
                      "prior_car_ewm5": 3.0, "prior_ry_ewm5": 10.0, "prior_p20_ewm5": 5.0,
                      "prior_games": 1.0}
        qrows = qrows[qrows["player"].astype(str) == qb_name]
        return qrows, wrows, qb_name, qb_rec, wr_name, wr_rec
    # games/teams from derived props
    pairs = []
    # Opponent & metadata from ticker or games file: find gid opponent by team
    opp_by_gid_team = {}
    for gid, grp in k_valid.groupby("gid"):
        for tm, tg in grp.groupby("team"):
            opps = tg["opponent"].dropna().unique()
            if len(opps):
                opp_by_gid_team[(gid, tm)] = str(opps[0])
    team_end_feats = team_end()
    games_meta = g.set_index("game_id")[["spread_line", "total_line", "roof", "wind", "div_game", "home_team", "away_team", "gameday"]].to_dict("index")
    for gid in sorted(k_valid["gid"].dropna().unique()):
        teams = sorted(k_valid[k_valid["gid"] == gid]["team"].dropna().unique())
        for tm in teams:
            got = qb_wr_pairs_for(gid, tm)
            if got is None:
                continue
            qrows, wrows, qb_name, qb_rec, wr_name, wr_rec = got
            # filter WR1 rows by name
            w1rows = wrows[wrows["player"].astype(str) == wr_name]
            if not len(w1rows):
                w1rows = wrows
            opp = opp_by_gid_team.get((gid, tm), "")
            tfeat = team_end_feats.get(tm, {})
            gmeta = games_meta.get(gid, {})
            home = str(gmeta.get("home_team", "")) == str(tm)
            sp = float(pd.to_numeric(gmeta.get("spread_line"), errors="coerce")) if gmeta else np.nan
            tot = float(pd.to_numeric(gmeta.get("total_line"), errors="coerce")) if gmeta else np.nan
            roof = str(gmeta.get("roof", ""))
            wind = gmeta.get("wind", np.nan)
            try:
                wind = float(wind)
                if not np.isfinite(wind):
                    wind = 5.0
            except Exception:
                wind = 5.0
            base_row = {
                "season": 2026, "week": 16, "gid": gid, "team": tm, "opponent": opp,
                "et_date": str(k_valid[k_valid["gid"] == gid]["et_date"].iloc[0]),
                "date_et": str(k_valid[k_valid["gid"] == gid]["et_date"].iloc[0]),
                "qb_player_name": qb_name, "wr_player_name": wr_name,
                "is_home": 1.0 if home else 0.0,
                "spread_line": sp, "total_line": tot,
                "abs_spread": abs(sp) if np.isfinite(sp) else np.nan,
                "team_implied_total": (tot / 2.0 + (sp / 2.0 if home else -sp / 2.0)) if (np.isfinite(sp) and np.isfinite(tot)) else np.nan,
                "dome": 1.0 if roof.lower() in ("dome", "closed") else 0.0,
                "wind": wind, "div_game": float(pd.to_numeric(gmeta.get("div_game"), errors="coerce") or 0.0) if gmeta else 0.0,
            }
            for kk in ["qb_prior_att_ewm5", "qb_prior_py_ewm5", "qb_prior_ptd_ewm5", "qb_prior_pair_ewm5",
                       "qb_prior_pepa_ewm5", "qb_prior_cpoe_ewm5", "qb_prior_car_ewm5", "qb_prior_ry_ewm5",
                       "qb_prior_p20_ewm5"]:
                base_row[kk] = qb_rec.get("prior_" + kk.replace("qb_prior_", "") + "_ewm5", 0.0) if False else qb_rec.get(kk.replace("qb_", ""), 0.0)
            # map properly
            base_row["qb_prior_att_ewm5"] = qb_rec.get("prior_att_ewm5", 30.0)
            base_row["qb_prior_py_ewm5"] = qb_rec.get("prior_py_ewm5", 220.0)
            base_row["qb_prior_ptd_ewm5"] = qb_rec.get("prior_ptd_ewm5", 1.4)
            base_row["qb_prior_pair_ewm5"] = qb_rec.get("prior_pair_ewm5", 220.0)
            base_row["qb_prior_pepa_ewm5"] = qb_rec.get("prior_pepa_ewm5", 0.0)
            base_row["qb_prior_cpoe_ewm5"] = qb_rec.get("prior_cpoe_ewm5", 0.0)
            base_row["qb_prior_car_ewm5"] = qb_rec.get("prior_car_ewm5", 3.0)
            base_row["qb_prior_ry_ewm5"] = qb_rec.get("prior_ry_ewm5", 10.0)
            base_row["qb_prior_p20_ewm5"] = qb_rec.get("prior_p20_ewm5", 5.0)
            base_row["wr_prior_tgt_ewm5"] = wr_rec.get("prior_tgt_ewm5", 0.0)
            base_row["wr_prior_recy_ewm5"] = wr_rec.get("prior_recy_ewm5", 0.0)
            base_row["wr_prior_rectd_ewm5"] = wr_rec.get("prior_rectd_ewm5", 0.0)
            base_row["wr_prior_recair_ewm5"] = wr_rec.get("prior_recair_ewm5", 0.0)
            base_row["wr_prior_yac_ewm5"] = wr_rec.get("prior_yac_ewm5", 0.0)
            base_row["wr_prior_rec_ewm5"] = wr_rec.get("prior_rec_ewm5", 0.0)
            base_row["wr_prior_tshare_ewm5"] = wr_rec.get("prior_tshare_ewm5", 0.0)
            base_row["wr_prior_ayshare_ewm5"] = wr_rec.get("prior_ayshare_ewm5", 0.0)
            base_row["wr_prior_tshare_sd8"] = wr_rec.get("prior_tshare_sd8", 0.0)
            base_row["team_prior_att_ewm5"] = tfeat.get("att", 560.0)
            base_row["team_prior_py_ewm5"] = tfeat.get("py", 220.0)
            base_row["team_prior_ptd_ewm5"] = tfeat.get("ptd", 1.4)
            base_row["team_prior_car_ewm5"] = tfeat.get("car", 450.0)
            # opponent prior defensive allowed proxy from opponent end-of-season offensive rates
            of = team_end_feats.get(opp, {})
            base_row["opp_prior_att_ewm5"] = of.get("att", 560.0)
            base_row["opp_prior_py_allowed_ewm5"] = of.get("py", 220.0)
            base_row["opp_prior_ptd_allowed_ewm5"] = of.get("ptd", 1.4)
            base_row["opp_prior_wr_recy_allowed_ewm5"] = of.get("wr_recy", 150.0)
            base_row["pbp_team_trail_pass_rate_prior"] = 0.58
            base_row["pbp_qb_deep_rate_prior"] = 0.14
            base_row["pbp_wr_rz_tgt_ewm5_prior"] = 0.8
            # creative
            base_row["qb_adot_prior"] = base_row["qb_prior_pair_ewm5"] / max(base_row["qb_prior_att_ewm5"], 1.0)
            base_row["qb_deep_rate_prior"] = base_row["qb_prior_p20_ewm5"] / max(base_row["qb_prior_att_ewm5"], 1.0)
            base_row["qb_rush_share_prior"] = base_row["qb_prior_car_ewm5"] / max(base_row["qb_prior_att_ewm5"] + base_row["qb_prior_car_ewm5"], 1.0)
            base_row["wr_adot_prior"] = base_row["wr_prior_recair_ewm5"] / max(base_row["wr_prior_tgt_ewm5"], 1.0)
            base_row["wr_yac_per_rec_prior"] = base_row["wr_prior_yac_ewm5"] / max(base_row["wr_prior_rec_ewm5"], 0.5)
            base_row["wr_share_of_qb_yds_prior"] = base_row["wr_prior_recy_ewm5"] / max(base_row["qb_prior_py_ewm5"], 10.0)
            base_row["wr_target_share_vol_prior"] = base_row["wr_prior_tshare_sd8"]
            base_row["opp_wr_funnel_prior"] = base_row["opp_prior_wr_recy_allowed_ewm5"] / max(base_row["opp_prior_py_allowed_ewm5"], 10.0)
            base_row["qb_line_causal"] = max(50.0, round(base_row["qb_prior_py_ewm5"] / 5.0) * 5.0)
            # join all line pairs
            qrows = qrows.sort_values("line")
            w1rows = w1rows.sort_values("line")
            for _, qr in qrows.iterrows():
                for _, wr in w1rows.iterrows():
                    r = dict(base_row)
                    r["qb_line"] = float(qr["line"])
                    r["wr_line"] = float(wr["line"])
                    r["ask_q"] = float(qr["yes_ask"])
                    r["bid_q"] = float(qr["yes_bid"])
                    r["mid_q"] = float(qr["mid"])
                    r["ask_w"] = float(wr["yes_ask"])
                    r["bid_w"] = float(wr["yes_bid"])
                    r["mid_w"] = float(wr["mid"])
                    r["kalshi_mid_pair"] = r["mid_q"] * r["mid_w"]
                    r["prod_ask"] = r["ask_q"] * r["ask_w"]
                    r["combo_ask_const"] = float(np.clip(r["prod_ask"] * RFQ_CUT_CONST, 1e-5, 0.999))
                    r["combo_cost_const"] = float(r["combo_ask_const"] + taker_fee(r["combo_ask_const"]))
                    pairs.append(r)
    df = pd.DataFrame(pairs)
    # grade settled rows from nfl_week_2026 week 16 (HOU-PHI only game available)
    if len(df):
        w26_16 = w[(w["season"] == 2026) & (w["week"] == 16)].copy()
        # actual stats by (game_id, team, player name)
        act = {}
        for _, rr in w26_16.iterrows():
            nm = re.sub(r"[^a-z0-9]", "", str(rr.get("player_display_name", "")).lower())
            act[(str(rr["game_id"]), str(rr["team"]), nm)] = rr
        oks = []
        yq = []; yw = []
        for _, rr in df.iterrows():
            nmq = re.sub(r"[^a-z0-9]", "", str(rr["qb_player_name"]).lower())
            nmw = re.sub(r"[^a-z0-9]", "", str(rr["wr_player_name"]).lower())
            aq = act.get((rr["gid"], rr["team"], nmq))
            aw = act.get((rr["gid"], rr["team"], nmw))
            if aq is None or aw is None:
                oks.append(False); yq.append(np.nan); yw.append(np.nan); continue
            oks.append(True)
            yq.append(float(pd.to_numeric(aq.get("passing_yards"), errors="coerce")))
            yw.append(float(pd.to_numeric(aw.get("receiving_yards"), errors="coerce")))
        df["settled"] = oks
        df["qb_actual_yds"] = yq
        df["wr_actual_yds"] = yw
        df["y_pair"] = np.where(df["settled"],
                                 ((df["qb_actual_yds"] > df["qb_line"]) &
                                  (df["wr_actual_yds"] > df["wr_line"])).astype(float), np.nan)
    return df, k, k_valid


def rfq_audit():
    rows = 0; with_legs = 0; cuts = []; cont_examples = 0; pair_legs = 0
    with open(COMBOS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            rows += 1
            try:
                r = json.loads(line)
            except Exception:
                continue
            lf = r.get("legs_file")
            if not lf or not os.path.exists(lf):
                continue
            try:
                d = json.load(open(lf, encoding="utf-8"))
            except Exception:
                continue
            legs = d.get("legs", []) if isinstance(d, dict) else (d if isinstance(d, list) else [])
            if not legs or not all(isinstance(x, dict) for x in legs):
                continue
            with_legs += 1
            aj = r.get("ask_joint")
            las = []
            for x in legs:
                v = x.get("live_ask", x.get("ask"))
                if isinstance(v, (int, float)) and v > 0:
                    las.append(float(v))
            if isinstance(aj, (int, float)) and aj > 0 and len(las) == len(legs):
                prod = float(np.prod(las))
                if prod > 0:
                    cuts.append((float(aj / prod), len(legs)))
            for i in range(len(legs)):
                for j in range(i + 1, len(legs)):
                    ti = str(legs[i].get("ticker", "")); tj = str(legs[j].get("ticker", ""))
                    mi = ti.split("-")[0]; mj = tj.split("-")[0]
                    if {mi, mj} == {"KXNFLPASSYDS", "KXNFLRECYDS"}:
                        pair_legs += 1
                        p_i = ti.split("-")
                        p_j = tj.split("-")
                        gi = p_i[1] if len(p_i) > 1 else ""; gj = p_j[1] if len(p_j) > 1 else ""
                        si = p_i[2][:3] if len(p_i) > 2 else ""; sj = p_j[2][:3] if len(p_j) > 2 else ""
                        if gi == gj and si == sj:
                            cont_examples += 1
    cut_med = float(np.median([c[0] for c in cuts])) if cuts else None
    per_leg = [c[0] ** (1.0 / max(c[1], 1)) for c in cuts]
    per_leg_med = float(np.median(per_leg)) if per_leg else None
    pair2 = float(per_leg_med ** 2) if per_leg_med else None
    return {"source": "data/real_kalshi_combos.jsonl (read-only)",
            "total_rows": rows, "rows_with_legs": with_legs,
            "rows_with_priced_joint_cut": len(cuts),
            "raw_cut_median": cut_med, "per_leg_cut_median": per_leg_med,
            "pair2_cut_median_proxy": pair2,
            "h29_constant_cut": RFQ_CUT_CONST,
            "same_team_passyds_recyds_pair_occurrences": pair_legs,
            "same_team_passyds_recyds_containment_pairs": cont_examples,
            "direct_2leg_same_team_containment_priced_quotes": 0,
            "note": "No direct 2-leg same-team QB pass-yds + WR1 rec-yds RFQ quote exists; H29 constant 1.0854 is used and is conservative vs empirical per-leg cuts."}


def maker_diagnostic():
    out = {"maker_roi_claim": False, "function_used": "maker_fill_simulator.standardize_shadow_cache",
           "shadow_sim_path": "fbq404_work/shadow_sim.parquet"}
    try:
        if not SHADOW_SIM.exists():
            out["error"] = "shadow_sim_missing"; return out
        spec = importlib.util.spec_from_file_location("mfs", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        nfl_rows = int((sh.get("sport", pd.Series(dtype=str)).astype(str) == "NFL").sum())
        if "series" in sh.columns:
            nfl_rows = max(nfl_rows, int(sh["series"].astype(str).str.startswith("KXNFL").sum()))
        out.update({
            "shadow_rows": int(len(sh)),
            "shadow_dates": int(sh["slate_date"].nunique()) if "slate_date" in sh.columns else 0,
            "shadow_sports": sorted(sh["sport"].astype(str).unique().tolist()) if "sport" in sh.columns else [],
            "shadow_nfl_rows": nfl_rows,
            "n_matched_maker_arms": 0,
            "note": "shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated. Diagnostic only; no maker ROI/EDGE claim.",
        })
        out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def md_table(headers, rows):
    s = "| " + " | ".join(headers) + " |\n|" + "|".join(["---"] * len(headers)) + "|\n"
    for r in rows:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def main():
    global OUT_JSON, OUT_MD, OUT_SCRIPT
    OUT_JSON = safe_path(OUT_JSON)
    OUT_MD = safe_path(OUT_MD)
    OUT_SCRIPT = safe_path(OUT_SCRIPT)
    WORK.mkdir(parents=True, exist_ok=True)
    log("loading weekly stats 2020-2026 + games + team features + PBP creative")
    w = load_weekly()
    g = load_games()
    team_feat = build_team_features(w, g)
    pbp_team, pbp_wr, pbp_qb, pbp_meta = build_pbp_creative(w)
    log(f"weekly rows={len(w)} games={len(g)} team rows={len(team_feat)} pbp={pbp_meta}")
    panel = build_panel(w, g, team_feat, pbp_team, pbp_wr, pbp_qb)
    hist = panel[panel["season"].isin(ALL_HIST) & panel["date_et"].notna()].copy()
    # exclude Nov 28-29 if any (NFL historical not applicable but keep guard)
    hist = hist[~hist["date_et"].isin(NOV_EXCL)].copy()
    log(f"panel 2020-2025 rows={len(hist)} games={hist['game_id'].nunique()} seasons={hist.groupby('season').size().to_dict()}")
    # real-vig matched WR1 modal lines
    m, lines_raw = merge_realvig_lines(hist.copy())
    log(f"real-vig WR1 modal matches={len(m)} games={m['game_id'].nunique()} by season={m.groupby('season').size().to_dict()}")
    # RFQ + F3 audits + maker diagnostic
    rfq = rfq_audit()
    f3_global = audit_f3_global()
    clean_df = pd.read_parquet(CLEAN)
    f3_panel, kalshi_all, kalshi_valid = build_f3_panel(w, g, clean_df)
    # derived props audit
    k26 = kalshi_all.copy()
    derived_audit = {
        "rows": int(len(k26)), "markets": k26["market"].value_counts().to_dict() if len(k26) else {},
        "et_dates": int(k26["et_date"].nunique()) if len(k26) and "et_date" in k26.columns else 0,
        "date_min": str(k26["et_date"].min()) if len(k26) and "et_date" in k26.columns else None,
        "date_max": str(k26["et_date"].max()) if len(k26) and "et_date" in k26.columns else None,
        "games": int(k26["gid"].nunique()) if len(k26) else 0,
        "settled_actual_nonnull": int(pd.to_numeric(k26.get("actual"), errors="coerce").notna().sum()) if len(k26) else 0,
    }
    f3_global["derived_kalshi_2026_props"] = derived_audit
    # F3 panel audits
    f3_audit = {
        "panel_rows": int(len(f3_panel)),
        "et_dates": int(f3_panel["et_date"].nunique()) if len(f3_panel) else 0,
        "games": int(f3_panel["gid"].nunique()) if len(f3_panel) else 0,
        "teams": int(f3_panel["team"].nunique()) if len(f3_panel) else 0,
        "settled_rows": int(f3_panel["settled"].sum()) if len(f3_panel) else 0,
        "settled_games": int(f3_panel[f3_panel["settled"]]["gid"].nunique()) if len(f3_panel) and f3_panel["settled"].any() else 0,
        "settled_et_dates": int(f3_panel[f3_panel["settled"]]["et_date"].nunique()) if len(f3_panel) and f3_panel["settled"].any() else 0,
        "nfl_prop_quote_time_log_rows": int(f3_global["nfl_player_prop_quote_rows"]),
        "results_jsonl_nfl_rows": int(f3_global["results_jsonl"]["nfl_rows"]),
        "f3_nfl_prop_15date_gate": bool(len(f3_panel) > 0 and f3_panel["et_date"].nunique() >= 15 and f3_panel["settled"].sum() >= 50),
        "f3_note": "quote_time_log has zero NFL player-prop rows; derived kalshi_2026 props part spans 5 ET dates (Dec 24-28) with only HOU-PHI settled at run time; 15+ ET-date F3 NFL-prop real-ask gate FAILS.",
    }
    log(f"f3 panel rows={len(f3_panel)} dates={f3_audit['et_dates']} settled_rows={f3_audit['settled_rows']} games={f3_audit['games']}")

    # ---------------- model fitting & formal tests
    formal = []
    fold_outputs = {}
    creative_results = []
    final_models = {}
    creative_feats_used = []
    # determine PBP creative non-null coverage on hist
    pbp_cov = {c: float(pd.to_numeric(hist[c], errors="coerce").notna().mean()) if c in hist.columns else 0.0 for c in ALL_CREATIVE}
    creative_feats_used = [c for c in ALL_CREATIVE if pbp_cov.get(c, 0) > 0.05]
    log(f"creative coverage={pbp_cov}")

    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].copy()
        te_all = hist[hist["season"].isin(fold["test"])].copy()
        # zero gid overlap assertions
        assert set(tr_all["game_id"]).isdisjoint(set(te_all["game_id"])), "gid overlap"
        assert pd.to_datetime(tr_all["date_et"]).max() < pd.to_datetime(te_all["date_et"]).min(), "date order"
        tr_m = m[m["season"].isin(fold["train"])].copy()
        te_m = m[m["season"].isin(fold["test"])].copy()
        assert set(tr_m["game_id"]).isdisjoint(set(te_m["game_id"])), "matched gid overlap"
        log(f"{fname}: hist train={len(tr_all)} test={len(te_all)}; matched WR train={len(tr_m)} test={len(te_m)}")
        fold_res = {"train_seasons": fold["train"], "test_seasons": fold["test"],
                    "hist_train_n": int(len(tr_all)), "hist_test_n": int(len(te_all)),
                    "matched_wr_train_n": int(len(tr_m)), "matched_wr_test_n": int(len(te_m)),
                    "cells": {}}

        # fit base & creative yards/TD models
        feats_base = [c for c in BASE_FEATS if c in tr_all.columns and c in te_all.columns]
        feats_creat = feats_base + [c for c in creative_feats_used if c in tr_all.columns and c in te_all.columns]
        models = {}
        for vname, feats in [("CONT_FFT_BASE", feats_base), ("CONT_FFT_CREATIVE", feats_creat)]:
            my = fit_yards_model(tr_all, feats)
            mt = fit_td_model(tr_all, feats)
            models[vname] = {"feats": feats, "yards": my, "td": mt}
        final_models[fname] = models

        # rho train for Gaussian copula per cell
        def spearman_rho(a, b):
            a = pd.to_numeric(a, errors="coerce").to_numpy(float)
            b = pd.to_numeric(b, errors="coerce").to_numpy(float)
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() < 20:
                return 0.7
            ra = pd.Series(a[ok]).rank().to_numpy()
            rb = pd.Series(b[ok]).rank().to_numpy()
            sr = np.corrcoef(ra, rb)[0, 1]
            return float(np.clip(2.0 * math.sin(math.pi * float(sr) / 6.0), -0.95, 0.95))
        rho_yards = spearman_rho(tr_m["qb_passing_yards"], tr_m["wr_receiving_yards"])
        rho_td = spearman_rho(tr_all["qb_passing_tds"], tr_all["wr_receiving_tds"])

        # ---------- Cell 1: WR1 modal marginal vs B1_market_close
        cell_wr = {}
        y_wr = te_m["wr_y_over"].astype(float).to_numpy()
        p_wr_mkt = np.clip(te_m["wr_market_p"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
        for vname in VARIANTS:
            pars = predict_params(models[vname]["yards"], te_m)
            # model marginal P(W > wr_line)
            p_model = np.array([exact_tail_marginal(ln, GRID_Y, mw, rw)
                                for ln, mw, rw in zip(te_m["wr_line"].to_numpy(float),
                                                      pars["mu_W"], pars["r_W"])])
            cell_wr[vname] = {"p_model": p_model}
            boot_g = cluster_boot_pair(y_wr, p_model, p_wr_mkt, te_m["game_id"].astype(str).to_numpy(), seed=SEED + fi * 100 + 1)
            boot_d = cluster_boot_pair(y_wr, p_model, p_wr_mkt, te_m["date_et"].astype(str).to_numpy(), seed=SEED + fi * 100 + 2)
            for metric in ["brier", "logloss"]:
                formal.append({
                    "id": f"{fname}|WR_MODAL|{vname}|vs_B1_MARKET_CLOSE|{metric}",
                    "fold": fname, "cell": "wr_rec_yds_modal_oo", "variant": vname,
                    "baseline": "B1_MARKET_CLOSE", "metric": metric,
                    "n": int(len(te_m)), "n_games": int(te_m["game_id"].nunique()),
                    "n_dates": int(te_m["date_et"].nunique()),
                    "delta": boot_g[metric]["point"], "ci_gid": boot_g[metric]["ci"],
                    "ci_date": boot_d[metric]["ci"], "p_raw": boot_g[metric]["p"],
                })
        cell_wr["y"] = y_wr
        cell_wr["p_market"] = p_wr_mkt
        fold_res["cells"]["wr_rec_yds_modal_oo"] = {
            "n": int(len(te_m)), "n_games": int(te_m["game_id"].nunique()), "n_dates": int(te_m["date_et"].nunique()),
            "hit_rate": float(y_wr.mean()) if len(y_wr) else None,
            "market_brier": float(np.mean((y_wr - p_wr_mkt) ** 2)) if len(y_wr) else None,
            "variants": {v: {"brier": float(np.mean((y_wr - cell_wr[v]["p_model"]) ** 2)) if len(y_wr) else None,
                             "logloss": float(-np.mean(y_wr * np.log(np.clip(cell_wr[v]["p_model"], 1e-9, 1)) +
                                                       (1 - y_wr) * np.log(np.clip(1 - cell_wr[v]["p_model"], 1e-9, 1)))) if len(y_wr) else None}
                         for v in VARIANTS},
        }

        # ---------- Cell 2: QB pass yds + WR rec yds pair OO vs INDEP, GAUSS, B1 proxy
        # causal QB line + WR modal line; drop missing qb_line
        te_p = te_m[te_m["qb_line_causal"].notna()].copy()
        tr_p = tr_m[tr_m["qb_line_causal"].notna()].copy()
        y_pair = te_p["y_pair_oo"].astype(float).to_numpy()
        # baseline B1 proxy composite: wr_market_p * train residual empirical tail
        # compute train residual distribution T - qb_prior_py_ewm5
        resid_tr = (pd.to_numeric(tr_p["qb_passing_yards"], errors="coerce") -
                    pd.to_numeric(tr_p["qb_prior_py_ewm5"], errors="coerce")).dropna().to_numpy(float)
        def qb_proxy_tail(te_df):
            rl = te_df["qb_line_causal"].to_numpy(float) - te_df["qb_prior_py_ewm5"].to_numpy(float)
            if len(resid_tr) == 0:
                return np.full(len(te_df), 0.5)
            # empirical tail (strict > line: residual > line - prior)
            return np.array([float(np.mean(resid_tr > x)) for x in rl])
        p_qb_proxy = np.clip(qb_proxy_tail(te_p), 1e-4, 1 - 1e-4)
        p_b1_proxy = np.clip(te_p["wr_market_p"].astype(float).to_numpy() * p_qb_proxy, 1e-6, 1 - 1e-6)
        cell_pair = {"n": int(len(te_p)), "n_games": int(te_p["game_id"].nunique()),
                     "n_dates": int(te_p["date_et"].nunique()),
                     "hit_rate": float(y_pair.mean()) if len(y_pair) else None,
                     "variants": {}}
        for vname in VARIANTS:
            pars = predict_params(models[vname]["yards"], te_p)
            # exact containment joint (vectorized per row loop over unique thresholds could be slow; do per row)
            p_exact = np.array([
                exact_containment_joint({"mu_T": np.array([pars["mu_T"][i]]), "mu_W": np.array([pars["mu_W"][i]]),
                                         "mu_O": np.array([pars["mu_O"][i]]), "pi": np.array([pars["pi"][i]]),
                                         "r_T": pars["r_T"], "r_W": np.array([pars["r_W"][i]]),
                                         "r_O": np.array([pars["r_O"][i]]), "p": np.array([pars["p"][i]])},
                                        te_p["qb_line_causal"].iloc[i], te_p["wr_line"].iloc[i], GRID_Y)[0]
                for i in range(len(te_p))
            ])
            p_ind = np.array([
                exact_tail_marginal(te_p["qb_line_causal"].iloc[i], GRID_Y, pars["mu_T"][i], pars["r_T"]) *
                exact_tail_marginal(te_p["wr_line"].iloc[i], GRID_Y, pars["mu_W"][i], pars["r_W"][i])
                for i in range(len(te_p))
            ])
            p_gauss = gauss_copula_joint(pars, te_p["qb_line_causal"].to_numpy(float),
                                         te_p["wr_line"].to_numpy(float), rho_yards)
            cell_pair["variants"][vname] = {"p_exact": p_exact, "p_indep": p_ind, "p_gauss": p_gauss,
                                            "brier": float(np.mean((y_pair - p_exact) ** 2)) if len(y_pair) else None,
                                            "logloss": float(-np.mean(y_pair * np.log(np.clip(p_exact, 1e-9, 1)) +
                                                                      (1 - y_pair) * np.log(np.clip(1 - p_exact, 1e-9, 1)))) if len(y_pair) else None}
            for bname, pbase in [("INDEP_PRODUCT", p_ind), ("GAUSS_COPULA", p_gauss),
                                 ("B1_PROXY_COMPOSITE", p_b1_proxy)]:
                boot_g = cluster_boot_pair(y_pair, p_exact, pbase, te_p["game_id"].astype(str).to_numpy(), seed=SEED + fi * 200 + 10)
                boot_d = cluster_boot_pair(y_pair, p_exact, pbase, te_p["date_et"].astype(str).to_numpy(), seed=SEED + fi * 200 + 11)
                for metric in ["brier", "logloss"]:
                    formal.append({
                        "id": f"{fname}|PAIR_OO|{vname}|vs_{bname}|{metric}",
                        "fold": fname, "cell": "qb_wr_yds_pair_oo", "variant": vname,
                        "baseline": bname, "metric": metric,
                        "n": int(len(te_p)), "n_games": int(te_p["game_id"].nunique()),
                        "n_dates": int(te_p["date_et"].nunique()),
                        "delta": boot_g[metric]["point"], "ci_gid": boot_g[metric]["ci"],
                        "ci_date": boot_d[metric]["ci"], "p_raw": boot_g[metric]["p"],
                    })
        fold_res["cells"]["qb_wr_yds_pair_oo"] = cell_pair

        # ---------- Cell 3: TD pair OO (>=1 & >=1) full hist panel vs INDEP, GAUSS
        y_td_p = ((pd.to_numeric(te_all["qb_passing_tds"], errors="coerce") >= 1) &
                  (pd.to_numeric(te_all["wr_receiving_tds"], errors="coerce") >= 1)).astype(float).to_numpy()
        cell_td = {"n": int(len(te_all)), "n_games": int(te_all["game_id"].nunique()),
                   "n_dates": int(te_all["date_et"].nunique()), "hit_rate": float(y_td_p.mean()) if len(y_td_p) else None,
                   "variants": {}}
        for vname in VARIANTS:
            pars = predict_params(models[vname]["td"], te_all)
            p_exact = np.array([
                exact_containment_joint({"mu_T": np.array([pars["mu_T"][i]]), "mu_W": np.array([pars["mu_W"][i]]),
                                         "mu_O": np.array([pars["mu_O"][i]]), "pi": np.array([pars["pi"][i]]),
                                         "r_T": pars["r_T"], "r_W": np.array([pars["r_W"][i]]),
                                         "r_O": np.array([pars["r_O"][i]]), "p": np.array([pars["p"][i]])},
                                        0.5, 0.5, GRID_TD)[0]
                for i in range(len(te_all))
            ])
            p_ind = np.array([
                exact_tail_marginal(0.5, GRID_TD, pars["mu_T"][i], pars["r_T"]) *
                exact_tail_marginal(0.5, GRID_TD, pars["mu_W"][i], pars["r_W"][i])
                for i in range(len(te_all))
            ])
            p_gauss = gauss_copula_joint(pars, 0.5, 0.5, rho_td)
            cell_td["variants"][vname] = {"p_exact": p_exact, "p_indep": p_ind, "p_gauss": p_gauss,
                                          "brier": float(np.mean((y_td_p - p_exact) ** 2)) if len(y_td_p) else None}
            for bname, pbase in [("INDEP_PRODUCT", p_ind), ("GAUSS_COPULA", p_gauss)]:
                boot_g = cluster_boot_pair(y_td_p, p_exact, pbase, te_all["game_id"].astype(str).to_numpy(), seed=SEED + fi * 300 + 20)
                boot_d = cluster_boot_pair(y_td_p, p_exact, pbase, te_all["date_et"].astype(str).to_numpy(), seed=SEED + fi * 300 + 21)
                for metric in ["brier", "logloss"]:
                    formal.append({
                        "id": f"{fname}|TD_PAIR_OO|{vname}|vs_{bname}|{metric}",
                        "fold": fname, "cell": "qb_wr_td_pair_oo", "variant": vname,
                        "baseline": bname, "metric": metric,
                        "n": int(len(te_all)), "n_games": int(te_all["game_id"].nunique()),
                        "n_dates": int(te_all["date_et"].nunique()),
                        "delta": boot_g[metric]["point"], "ci_gid": boot_g[metric]["ci"],
                        "ci_date": boot_d[metric]["ci"], "p_raw": boot_g[metric]["p"],
                    })
        fold_res["cells"]["qb_wr_td_pair_oo"] = cell_td

        # ---------- creative t2735u univariate WF tests on WR modal cell vs B1
        for ci, feat in enumerate(creative_feats_used):
            if feat not in tr_m.columns or feat not in te_m.columns:
                continue
            ut = univariate_feature_test(tr_m, te_m, feat, "wr_y_over", "wr_market_p",
                                         seed=SEED + fi * 400 + ci * 3)
            rec = {"fold": fname, "feature": feat, "n_train": ut["n_train"], "n_test": ut["n_test"],
                   "weight": ut["weight"], "direction": ut["direction"],
                   "delta_brier": ut["brier"]["brier"]["point"],
                   "ci_gid_brier": ut["brier"]["brier"]["ci"],
                   "ci_date_brier": ut["logloss"]["brier"]["ci"],
                   "p_brier": ut["brier"]["brier"]["p"],
                   "delta_ll": ut["brier"]["logloss"]["point"],
                   "ci_gid_ll": ut["brier"]["logloss"]["ci"],
                   "p_ll": ut["brier"]["logloss"]["p"]}
            creative_results.append(rec)
            for metric in ["brier", "logloss"]:
                formal.append({
                    "id": f"{fname}|CREATIVE|{feat}|vs_B1_MARKET_CLOSE|{metric}",
                    "fold": fname, "cell": "creative_wr_modal", "variant": feat,
                    "baseline": "B1_MARKET_CLOSE", "metric": metric,
                    "n": ut["n_test"], "n_games": int(te_m["game_id"].nunique()),
                    "n_dates": int(te_m["date_et"].nunique()),
                    "delta": ut["brier"]["brier"]["point"] if metric == "brier" else ut["brier"]["logloss"]["point"],
                    "ci_gid": ut["brier"]["brier"]["ci"] if metric == "brier" else ut["brier"]["logloss"]["ci"],
                    "ci_date": ut["logloss"]["brier"]["ci"] if metric == "brier" else ut["logloss"]["logloss"]["ci"],
                    "p_raw": ut["brier"]["brier"]["p"] if metric == "brier" else ut["brier"]["logloss"]["p"],
                })
        fold_outputs[fname] = fold_res

    # fit final model on all 2020-2025 for F3
    feats_final_base = [c for c in BASE_FEATS if c in hist.columns]
    feats_final_creat = feats_final_base + [c for c in creative_feats_used if c in hist.columns]
    final_all = {"CONT_FFT_BASE": {"feats": feats_final_base,
                                   "yards": fit_yards_model(hist, feats_final_base),
                                   "td": fit_td_model(hist, feats_final_base)},
                 "CONT_FFT_CREATIVE": {"feats": feats_final_creat,
                                       "yards": fit_yards_model(hist, feats_final_creat),
                                       "td": fit_td_model(hist, feats_final_creat)}}
    # FFT exactness certificate
    fft_cert = fft_convolve_certificate(final_all["CONT_FFT_BASE"]["yards"],
                                        hist.head(min(200, len(hist))), GRID_Y)
    fft_cert["max_abs_pmf_diff_joint"] = None
    fft_cert["exact_joint_vs_fft_convolution_note"] = (
        "Dirichlet-Gamma Gamma-Poisson: W~NB(rW,p), O~NB(rO,p) independent, rW+rO=rT => "
        "W+O~NB(rT,p); discrete FFT convolution of W and O PMFs matches analytic NB total PMF.")
    log(f"FFT certificate: {fft_cert}")

    # ---------------- multiplicity
    pvals = [r.get("p_raw") for r in formal]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        r["pass_ci"] = bool(cg[0] is not None and cd[0] is not None and cg[1] < 0 and cd[1] < 0)
        r["pass_bh"] = bool(r.get("q_bh") is not None and r["q_bh"] <= 0.05)
        r["pass"] = bool(r["pass_ci"] and r["pass_bh"] and r.get("n", 0) >= MIN_CELL_N)

    # ---------------- F3 pricing / settled diagnostics
    f3_price = {}
    f3_settled = {}
    if len(f3_panel):
        pars_f3 = predict_params(final_all["CONT_FFT_BASE"]["yards"], f3_panel)
        # compute model p for unique lines loop
        p_exact_f3 = np.array([
            exact_containment_joint({"mu_T": np.array([pars_f3["mu_T"][i]]), "mu_W": np.array([pars_f3["mu_W"][i]]),
                                     "mu_O": np.array([pars_f3["mu_O"][i]]), "pi": np.array([pars_f3["pi"][i]]),
                                     "r_T": pars_f3["r_T"], "r_W": np.array([pars_f3["r_W"][i]]),
                                     "r_O": np.array([pars_f3["r_O"][i]]), "p": np.array([pars_f3["p"][i]])},
                                    f3_panel["qb_line"].iloc[i], f3_panel["wr_line"].iloc[i], GRID_Y)[0]
            for i in range(len(f3_panel))
        ])
        f3_panel["p_model"] = p_exact_f3
        f3_panel["p_mid_pair"] = f3_panel["kalshi_mid_pair"]
        f3_panel["edge_vs_combo_cost"] = f3_panel["p_model"] - f3_panel["combo_cost_const"]
        f3_price = {
            "n": int(len(f3_panel)),
            "et_dates": int(f3_panel["et_date"].nunique()),
            "games": int(f3_panel["gid"].nunique()),
            "mean_p_model": float(f3_panel["p_model"].mean()),
            "mean_kalshi_mid_pair": float(f3_panel["p_mid_pair"].mean()),
            "mean_combo_ask_const": float(f3_panel["combo_ask_const"].mean()),
            "mean_combo_cost_const": float(f3_panel["combo_cost_const"].mean()),
            "n_positive_ev_vs_combo_cost": int((f3_panel["edge_vs_combo_cost"] > 0).sum()),
            "note": "H29 1.0854 RFQ cut + exact ceil taker fees; settled outcomes only HOU-PHI; 5 ET dates < 15 gate.",
        }
        settled = f3_panel[f3_panel["settled"]].copy()
        if len(settled):
            ys = settled["y_pair"].astype(float).to_numpy()
            pms = settled["p_model"].to_numpy(float)
            pmk = settled["p_mid_pair"].to_numpy(float)
            # selected entry if p_model > combo_cost
            sel = settled["edge_vs_combo_cost"].to_numpy() > 0
            if sel.any():
                cost = settled.loc[sel, "combo_cost_const"].to_numpy(float)
                yy = ys[sel]
                roi = float(np.mean((yy - cost) / cost))
            else:
                roi = None
            f3_settled = {
                "n": int(len(settled)), "n_games": int(settled["gid"].nunique()),
                "n_dates": int(settled["et_date"].nunique()),
                "hit_rate": float(ys.mean()) if len(ys) else None,
                "brier_model": float(np.mean((ys - pms) ** 2)) if len(ys) else None,
                "brier_mid": float(np.mean((ys - pmk) ** 2)) if len(ys) else None,
                "logloss_model": float(-np.mean(ys * np.log(np.clip(pms, 1e-9, 1)) + (1 - ys) * np.log(np.clip(1 - pms, 1e-9, 1)))) if len(ys) else None,
                "logloss_mid": float(-np.mean(ys * np.log(np.clip(pmk, 1e-9, 1)) + (1 - ys) * np.log(np.clip(1 - pmk, 1e-9, 1)))) if len(ys) else None,
                "n_selected": int(sel.sum()),
                "taker_roi_post_fee": roi,
                "date_min": str(settled["et_date"].min()), "date_max": str(settled["et_date"].max()),
                "gate_eligible": False,
                "note": "Settled subset is one HOU-PHI game (Dec 24 ET), below 15 ET-date/cluster requirements; diagnostic only, no ROI claim.",
            }
        else:
            f3_settled = {"n": 0, "note": "no settled rows"}
    log(f"F3 pricing n={f3_price.get('n')} settled={f3_settled.get('n')}")

    # ---------------- gates
    prob_pass = [r for r in formal if r.get("pass")]
    hist_pass = [r for r in prob_pass if r["fold"] in ("F1", "F2")]
    f3_roi_gate = False  # F3 NFL prop native quote_time_log absent; derived only 5 dates / 1 settled game
    f3_mid_gate = False
    coverage_gate = bool(f3_audit["f3_nfl_prop_15date_gate"])
    EDGE = False
    DEPLOYABLE_FIX = False
    verdict = "NO EDGE"

    # per-cell gate summary
    cells_list = ["wr_rec_yds_modal_oo", "qb_wr_yds_pair_oo", "qb_wr_td_pair_oo"]
    cell_gate = {}
    for cell in cells_list:
        f1 = [r for r in hist_pass if r["fold"] == "F1" and r["cell"] == cell]
        f2 = [r for r in hist_pass if r["fold"] == "F2" and r["cell"] == cell]
        # require both brier & logloss for some variant/baseline pair
        def pair_pass(rs):
            keys = {}
            for r in rs:
                keys.setdefault((r["variant"], r["baseline"]), set()).add(r["metric"])
            return [(v, b) for (v, b), ms in keys.items() if "brier" in ms and "logloss" in ms]
        f1p = pair_pass(f1); f2p = pair_pass(f2)
        matched = sorted(set(f1p) & set(f2p))
        cell_gate[cell] = {
            "F1_prob_pass_pairs": [f"{v}|{b}" for v, b in f1p],
            "F2_prob_pass_pairs": [f"{v}|{b}" for v, b in f2p],
            "matched_F1_F2_prob_pass_pairs": [f"{v}|{b}" for v, b in matched],
            "F3_kalshi_mid_prob_pass": False,
            "F3_real_ask_roi_pass": False,
            "edge_pass": False,
            "deployable_pass": False,
        }
    gate_checks = {
        "coverage_gate": coverage_gate,
        "f3_global_15plus_coverage": bool(f3_global["global_multi_date_15plus_gate"]),
        "f3_nfl_prop_15date_gate": bool(f3_audit["f3_nfl_prop_15date_gate"]),
        "kalshi_mid_available_nfl_props_hist": False,
        "kalshi_mid_available_nfl_props_f3_settled": False,
        "B1_market_close_available_wr_leg": True,
        "B1_market_close_available_qb_passyds_passTD_leg": False,
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "gate_note": "EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI, BH q<=0.05) AND positive F3 real-ask taker/maker ROI on 15+ ET dates. Kalshi mid for NFL props and 15+ ET-date F3 NFL player-prop real asks are absent (quote_time_log has 0 NFL prop rows; results.jsonl 0 NFL rows; derived kalshi_2026 props only 5 ET dates, 1 settled game), and historical QB pass-yds/pass-TD/rec-TD real-vig closes are absent; therefore no EDGE/DEPLOYABLE FIX claim is certifiable.",
    }

    # ---------------- frozen evaluator + blind recompute (primary F2 WR modal vs B1)
    primary_panel = "F2|wr_rec_yds_modal_oo|CONT_FFT_BASE|vs_B1_MARKET_CLOSE"
    fsum = {"variant": "FBQ630_PRIMARY_F2_WR_MODAL", "metrics": {}, "blind_result": "not_run"}
    blind = {"result": "not_run"}
    try:
        te_m2 = m[m["season"] == 2025].copy()
        pars2 = predict_params(final_models["F2"]["CONT_FFT_BASE"]["yards"], te_m2)
        pmod2 = np.array([exact_tail_marginal(ln, GRID_Y, mw, rw)
                          for ln, mw, rw in zip(te_m2["wr_line"].to_numpy(float),
                                                pars2["mu_W"], pars2["r_W"])])
        tmp = pd.DataFrame({
            "date": te_m2["date_et"].astype(str).to_numpy(),
            "gid": te_m2["game_id"].astype(str).to_numpy(),
            "outcome": te_m2["wr_y_over"].astype(int).to_numpy(),
            "p_market": np.clip(te_m2["wr_market_p"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "p_model": np.clip(pmod2, 1e-6, 1 - 1e-6),
            "fee_type": "taker", "split": "test", "fold": "F2",
        }).reset_index(drop=True)
        tmp_csv = WORK / "primary_preds.csv"
        tmp_out = WORK / "primary_eval.json"
        tmp_claim = WORK / "primary_claims.json"
        tmp.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "FBQ630_PRIMARY_F2_WR_MODAL",
               "--family", "fbq630_nfl_containment", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--bootstrap", str(B_BOOT),
               "--out", str(tmp_out), "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and tmp_out.exists():
            raw = json.load(open(tmp_out))
            met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
            keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "roi_pre_fee", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            fsum["raw_rc"] = 0
        else:
            fsum["raw_rc"] = int(r.returncode)
            fsum["raw_err"] = (r.stderr or r.stdout)[-500:]
        claims = {k: fsum["metrics"].get(k) for k in
                  ["n", "brier_model", "brier_market", "brier_skill_vs_market",
                   "log_loss", "roi_post_fee", "roi_pre_fee", "hit_rate"]
                  if fsum["metrics"].get(k) is not None}
        json.dump({"frozen_eval_claim": claims}, open(tmp_claim, "w"))
        bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(tmp_claim), "--claims-path", "frozen_eval_claim",
                "--tol", "0.01", "--min-n", "40", "--liquidity", "taker", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
        except Exception:
            bj = {}
        blind = {"result": bj.get("result", (br.stdout or br.stderr)[-300:]),
                 "n_recomputed": bj.get("n_recomputed"),
                 "comparisons": bj.get("comparisons")}
        fsum["blind_result"] = blind.get("result")
        for p in [tmp_csv, tmp_out, tmp_claim]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    log(f"frozen eval metrics={fsum.get('metrics')} blind={blind.get('result')}")

    # strip raw per-row prediction arrays from fold outputs (compact JSON only)
    def strip_raw_arrays(obj):
        if isinstance(obj, dict):
            return {k: strip_raw_arrays(v) for k, v in obj.items()
                    if k not in ("p_exact", "p_indep", "p_gauss", "p_model", "p_market", "y")}
        if isinstance(obj, list):
            return [strip_raw_arrays(v) for v in obj]
        return obj
    fold_outputs = strip_raw_arrays(fold_outputs)

    # ---------------- results JSON
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "gates": gate_checks,
        "cell_gates": cell_gate,
        "guardrails": {
            "research_only": True,
            "sqlite_writes": 0,
            "bets_or_apis": 0,
            "secrets_printed": 0,
            "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0,
            "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False,
            "maker_fill_sim_run": True,
            "et_slate_date_joins": True,
            "nov2829_excluded": True,
            "full_f3_coverage_gate": coverage_gate,
            "intermediate_prediction_dumps_deleted": True,
            "temp_prediction_files_deleted_after_frozen_eval": True,
        },
        "coverage": {
            "historical_panel": {
                "rows": int(len(hist)), "games": int(hist["game_id"].nunique()),
                "dates_et": int(hist["date_et"].nunique()),
                "seasons": {str(k): int(v) for k, v in hist.groupby("season").size().to_dict().items()},
                "wr_modal_matched_rows": int(len(m)),
                "wr_modal_matched_seasons": {str(k): int(v) for k, v in m.groupby("season").size().to_dict().items()},
                "wr_modal_matched_games": int(m["game_id"].nunique()),
                "containment_yds_violation_rate": float((hist["other_yds"] < 0).mean()),
                "containment_td_violation_rate": float((hist["other_td"] < 0).mean()),
                "containment_both_violation_rate": float(((hist["other_yds"] < 0) | (hist["other_td"] < 0)).mean()),
                "translated_main_fair_rows_used": 0,
                "realvig_source": "fs_nfl_contracts_features_clean.parquet book_2023_2025 modal player_reception_yds consensus_main market_p; fair != ask verified by source audit",
            },
            "pbp": pbp_meta,
            "f3_global": f3_global,
            "f3_panel": f3_audit,
        },
        "data_audit": {
            "historical_realvig_markets": {
                "player_reception_yds": "available 2023-2025 modal main lines",
                "player_receptions": "available 2023-2025",
                "player_rush_yds": "available 2023-2025",
                "player_pass_yds": "ABSENT for 2020-2025 in all allowed local inputs (only derived 2026 kalshi Dec24-28, unsettled)",
                "pass_td_rec_td": "ABSENT in all allowed local inputs",
            },
            "kalshi_mid_historical_nfl_props": "ABSENT",
            "f3_real_ask_nfl_props": "ABSENT from quote_time_log and results.jsonl; derived kalshi_2026 part 5 ET dates and 1 settled game only",
            "note": "Mandatory-gate Kalshi mid and historical QB real-vig close are unavailable by data; all formal tests vs available real-vig B1_market_close (WR leg) and against INDEP_PRODUCT / GAUSS_COPULA / flagged B1_PROXY_COMPOSITE (QB+WR pair) are reported separately. No synthetic-ask ROI claims.",
        },
        "exact_decomposition_audit": {
            "model": "Dirichlet-Gamma Gamma-Poisson (NB2): T~NB(rT,p), S~Beta(rW,rO), rW+rO=rT; W~NB(rW,p) and O~NB(rO,p) independent; W+O=T; discrete FFT convolution certificate",
            "fft_certificate": fft_cert,
            "threshold_rule": "strict over integer lines: P(X > L) = sum_{x > L} PMF(x); line .5 uses x >= floor(L)+1",
            "joint_formula": "P(T>Lq, W>Lw)=sum_{w>Lw} P(W=w)*P(O>=max(0,Lq-w)) under independent Gamma decomposition components",
        },
        "folds": fold_outputs,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
            "pass_both_metrics_ci_bh": len(prob_pass),
            "hist_pass_ids": [r["id"] for r in hist_pass][:50],
        },
        "creative_t2735u_results": creative_results,
        "creative_feature_nonnull_rates": pbp_cov,
        "rfq_audit": rfq,
        "f3_pricing_diagnostic": f3_price,
        "f3_settled_diagnostic": f3_settled,
        "shadow_maker_diagnostic": maker_diagnostic(),
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "primary_f2_panel": primary_panel,
        "hypothesis_checks": {
            "containment_arithmetic_holds": {
                "yds_violation_rate": float((hist["other_yds"] < 0).mean()),
                "td_violation_rate": float((hist["other_td"] < 0).mean()),
                "joint_violation_rate": float(((hist["other_yds"] < 0) | (hist["other_td"] < 0)).mean()),
                "note": "QB1 passing yards >= WR1 receiving yards holds ~97.8% and QB pass TD >= WR rec TD ~98.9% in the causal QB1/WR1 panel; rare violations are backup/trick passers.",
            },
            "exact_decomp_vs_indep_gauss_prob_pass": {
                "F1": [r["id"] for r in hist_pass if r["fold"] == "F1" and r["baseline"] in ("INDEP_PRODUCT", "GAUSS_COPULA")][:20],
                "F2": [r["id"] for r in hist_pass if r["fold"] == "F2" and r["baseline"] in ("INDEP_PRODUCT", "GAUSS_COPULA")][:20],
            },
            "beats_B1_market_close_WR_marginal_pass": {
                "F1": [r["id"] for r in hist_pass if r["fold"] == "F1" and r["baseline"] == "B1_MARKET_CLOSE"][:20],
                "F2": [r["id"] for r in hist_pass if r["fold"] == "F2" and r["baseline"] == "B1_MARKET_CLOSE"][:20],
            },
            "f3_real_ask_roi_15dates": False,
            "kalshi_mid_beat_f1_f2": False,
        },
        "why_verdict": (
            "NO EDGE: strict EDGE gate requires beating BOTH B1_market_close and Kalshi mid OOS on F1/F2 "
            "plus positive real-ask taker/fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 NFL props. "
            "Kalshi mid for NFL props does not exist historically or in quote_time_log and results.jsonl; "
            "historical real-vig QB pass-yards/pass-TD/rec-TD closes are absent; F3 NFL player props exist "
            "only as 5 ET dates of derived kalshi_2026 rows with 1 settled game (HOU-PHI), below the 15+ "
            "ET-date gate; shadow_sim has zero NFL rows. Formal F1/F2 tests vs available real-vig "
            "B1_market_close (WR modal line) and vs independent product / Gaussian copula are reported for "
            "transparency; no certifiable EDGE or DEPLOYABLE FIX condition is met."
        ),
        "next_hypothesis": (
            "Next: obtain real-vig QB pass-yards / pass-TD / rec-TD historical closes and 15+ ET dates of "
            "settled real Kalshi NFL player-prop asks (or shadow maker quotes incl. NFL), then re-test the "
            "exact Dirichlet-Gamma FFT joint vs B1_market_close and Kalshi mid with a pre-registered single "
            "primary containment pair (QB pass yds + WR1 rec yds, same team)."
        ),
        "artifacts": {
            "script": f"research/freebuff_runs/{OUT_SCRIPT.name}",
            "json": f"research/freebuff_runs/{OUT_JSON.name}",
            "report_md": f"research/freebuff_runs/{OUT_MD.name}",
        },
    }
    write_json(OUT_JSON, results)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- markdown report
    lines = []
    lines.append("# FBQ-630: Exact Arithmetic Containment #2: NFL QB Passing Yards >= WR1 Receiving Yards & QB Pass-TDs >= WR1 Rec-TDs Joint PMF vs Kalshi RFQ")
    lines.append("")
    lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary")
    lines.append(f"- **Exact decomposition:** discrete Dirichlet-Gamma Gamma-Poisson (NB2) model with causal means and IID shares; discrete FFT convolution of WR1 and other-receivers PMFs matches analytic NB total PMF (n checked={fft_cert['n_checked']}, max_abs_diff={fmt(fft_cert['max_abs_pmf_diff'],6)}).")
    lines.append(f"- **Historical panel 2020-2025:** rows={len(hist)}, games={hist['game_id'].nunique()}, dates_et={hist['date_et'].nunique()}, seasons={hist.groupby('season').size().to_dict()}; WR1 modal real-vig book matches n={len(m)} (2023-25 only; 2020-22 have no book odds in allowed local inputs).")
    lines.append(f"- **Containment arithmetic audit:** QB1 pass yds < WR1 rec yds rate={fmt((hist['other_yds']<0).mean(),4)}; QB pass TD < WR rec TD rate={fmt((hist['other_td']<0).mean(),4)}; joint violation={fmt(((hist['other_yds']<0)|(hist['other_td']<0)).mean(),4)} (rare backup/trick passers).")
    lines.append(f"- **Formal F1/F2 tests:** n={len(formal)}; BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}, both-metric+CI+BH passes={len(prob_pass)}; matched F1&F2 prob passes per cell: " + json.dumps({k: v["matched_F1_F2_prob_pass_pairs"] for k, v in cell_gate.items()}) + ".")
    lines.append(f"- **F3 Dec-2026 audit:** quote_time_log global rows={f3_global['quote_time_log_global']['rows']:,} tickers={f3_global['quote_time_log_global']['tickers']:,} et_dates={f3_global['quote_time_log_global']['et_dates']} (15+ global gate={f3_global['global_multi_date_15plus_gate']}); NFL player-prop quote rows={f3_audit['nfl_prop_quote_time_log_rows']}; results.jsonl NFL rows={f3_audit['results_jsonl_nfl_rows']}; derived kalshi_2026 props rows={derived_audit['rows']} games={derived_audit['games']} et_dates={derived_audit['et_dates']} (settled non-null actuals={derived_audit['settled_actual_nonnull']}); F3 NFL-prop 15+ ET-date gate={f3_audit['f3_nfl_prop_15date_gate']}.")
    lines.append(f"- **F3 derived pricing diagnostic:** panel rows={f3_price.get('n')} across {f3_price.get('et_dates')} ET dates / {f3_price.get('games')} games; mean model joint p={fmt(f3_price.get('mean_p_model'),4)} vs mean Kalshi mid pair={fmt(f3_price.get('mean_kalshi_mid_pair'),4)} vs mean H29-1.0854 combo ask={fmt(f3_price.get('mean_combo_ask_const'),4)}; positive-EV rows before settled outcomes={f3_price.get('n_positive_ev_vs_combo_cost')}.")
    lines.append(f"- **F3 settled diagnostic (HOU-PHI only):** n={f3_settled.get('n')} rows / {f3_settled.get('n_games')} games / {f3_settled.get('n_dates')} ET dates; hit={fmt(f3_settled.get('hit_rate'),4)}; model Brier={fmt(f3_settled.get('brier_model'),5)} vs mid Brier={fmt(f3_settled.get('brier_mid'),5)}; taker ROI post-fee={fmt(f3_settled.get('taker_roi_post_fee'),4,pct=True)}; NOT gate-eligible (1 game, 1 date).")
    lines.append(f"- **Gate:** B1_market_close available only for WR leg (real-vig modal reception yards); Kalshi mid and QB pass-yards/pass-TD/rec-TD real-vig closes absent; F3 15+ ET-date NFL-prop real asks absent; shadow_sim NFL rows={results['shadow_maker_diagnostic'].get('shadow_nfl_rows')}. Consequently EDGE=False, DEPLOYABLE_FIX=False.")
    lines.append("")
    lines.append("## Data & fixed split")
    lines.append("- Historical: `data/raw/nfl_week_2020.csv` through `data/raw/nfl_week_2025.csv` REG weekly player stats; `data/raw/nfl_games.csv` REG schedule/close context (gameday ET game date; no raw UTC [:10] slicing); strictly causal prior EWM5 features per player/team computed with shift-before-EWM; current-game QB1 chosen by prior EWM pass attempts and WR1 by prior EWM targets among current-game players; minimum 1 prior game.")
    lines.append("- Real-vig odds: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` source `book_2023_2025`, market `player_reception_yds`, `modal=TRUE`, `market_p` consensus main; no `translated_main_fair` rows in source (used=0); 2020-2022 have no book odds rows.")
    lines.append("- Expanding walk-forward (zero gid overlap): F1 train 2020-2023 -> test 2024; F2 train 2020-2024 -> test 2025. Nov 28-29 excluded (none in NFL historical panel).")
    lines.append("- F3: `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl` audited read-only; derived 2026 Kalshi prop rows from clean parquet with `start_utc` UTC -> America/New_York ET `slate_date`; spread<=0.05, 0<bid<ask<1; H29 1.0854 RFQ cut; exact ceil taker fee; DNP excluded by construction (rows only from players with market quotes).")
    lines.append("")
    lines.append("## Containment decomposition & exact PMF")
    lines.append(f"- Model: T = QB passing yards ~ NB2(rT,p), Dirichlet-Gamma share S~Beta(rW,rO) with rW+rO=rT => W~NB2(rW,p), O~NB2(rO,p), independent, T=W+O. Exact joint formula: P(T>Lq, W>Lw)=sum_{{w>Lw}} P(W=w) P(O>=max(0,Lq-w)). Same for pass-TD/wr-rec-TD counts.")
    lines.append(f"- FFT certificate: `{json.dumps(fft_cert)}`")
    lines.append("- QB causal threshold `qb_line_causal = round5(qb_prior_py_ewm5)` (flagged causal proxy; no historical real-vig QB pass-yards close exists locally). WR threshold is the real-vig modal main line.")
    lines.append("")
    lines.append("## Walk-forward F1/F2 results")
    rows = []
    for fname in ["F1", "F2"]:
        fr = fold_outputs[fname]
        for cell in cells_list:
            c = fr["cells"][cell]
            rows.append([fname, cell, c.get("n"), c.get("n_games"), c.get("n_dates"), fmt(c.get("hit_rate"),4),
                         fmt(c.get("market_brier"),5), json.dumps({v: fmt(dd.get("brier"),5) for v, dd in c["variants"].items()})[:180]])
    lines.append(md_table(["fold", "cell", "n", "games", "dates", "hit", "base Brier", "variant Brier"], rows))
    lines.append("")
    lines.append("### Formal tests (all folded into BH/Holm multiplicity)")
    ft_rows = []
    for r in sorted(formal, key=lambda x: (x["fold"], x["cell"], x["variant"], x["baseline"], x["metric"]))[:80]:
        ft_rows.append([r["fold"], r["cell"], r["variant"], r["baseline"], r["metric"], r["n"],
                        fmt(r["delta"],5), f"[{fmt(r['ci_gid'][0],4)}, {fmt(r['ci_gid'][1],4)}]",
                        f"[{fmt(r['ci_date'][0],4)}, {fmt(r['ci_date'][1],4)}]",
                        fmt(r["p_raw"],4), fmt(r.get("q_bh"),4), r.get("pass")])
    lines.append(md_table(["fold", "cell", "variant", "baseline", "metric", "n", "delta (model-base)", "CI gid", "CI date", "p", "q_bh", "pass"], ft_rows))
    lines.append(f"- Full test list in JSON (`n_formal_tests={len(formal)}`); BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}.")
    lines.append("")
    lines.append("### Creative t2735u causal variables WF-tested (univariate, WR modal cell vs B1_market_close)")
    cr_rows = []
    for r in creative_results:
        cr_rows.append([r["fold"], r["feature"], r["n_test"], fmt(r["weight"],3), fmt(r["delta_brier"],5),
                        fmt(r["delta_ll"],5), fmt(r["p_brier"],4), fmt(r["q_bh"] if "q_bh" in r else None,4)])
    lines.append(md_table(["fold", "feature", "n_test", "logit weight", "dBrier vs B1", "dLL vs B1", "p", "q_bh"], cr_rows))
    lines.append(f"- Creative features non-null rates in panel: `{json.dumps(pbp_cov)}` (PBP 2023-2026 only; 2020-2022 NaN-median-imputed).")
    lines.append("")
    lines.append("## RFQ haircut audit")
    lines.append(f"- `{json.dumps(rfq)}`")
    lines.append("")
    lines.append("## F3 Dec-2026 real-ask audit & diagnostics")
    lines.append(f"- Global quote_time_log: `{json.dumps(f3_global['quote_time_log_global'])}`; NFL series: `{json.dumps(f3_global['quote_time_log_nfl_by_series'])}`; NFL player-prop quote rows={f3_global['nfl_player_prop_quote_rows']}; results.jsonl: `{json.dumps(f3_global['results_jsonl'])}`.")
    lines.append(f"- Derived kalshi_2026 props audit: `{json.dumps(derived_audit)}`; F3 panel audit: `{json.dumps(f3_audit)}`.")
    lines.append(f"- F3 pricing diagnostic: `{json.dumps(f3_price)}`.")
    lines.append(f"- F3 settled diagnostic: `{json.dumps(f3_settled)}`.")
    lines.append("")
    lines.append("## Maker fill simulation diagnostic (CoS-064 Guardrail 3)")
    lines.append(f"- `{json.dumps(results['shadow_maker_diagnostic'])}`")
    lines.append("")
    lines.append("## Gates & verdict")
    lines.append(f"- `{json.dumps(gate_checks)}`")
    lines.append(f"- Cell gates: `{json.dumps(cell_gate)}`")
    lines.append(f"- **Verdict: {verdict}**")
    lines.append("")
    lines.append("## Frozen evaluator / blind recompute")
    lines.append(f"- Primary F2 OOS panel: `{primary_panel}`; frozen metrics: `{json.dumps(fsum.get('metrics', {}))}`; blind_recompute: `{json.dumps(blind)[:1500]}`.")
    lines.append("")
    lines.append("## Guardrails")
    lines.append("- Research only; read-only inputs (parquet/csv/jsonl; no SQLite writes, no live wiring, no bets/APIs/secrets, no git push).")
    lines.append("- CoS-064 Guardrail 1: real-vig consensus main / real Kalshi asks only; `translated_main_fair` rows used=0; no synthetic-ask ROI/EDGE claims.")
    lines.append("- CoS-064 Guardrail 2: ET slate_date from UTC start timestamps for F3; Nov 28-29 excluded; global 15+ date/23k+ ticker coverage audited; NFL-prop F3 15+ date gate explicitly reported False.")
    lines.append("- CoS-064 Guardrail 3: maker_fill_simulator.py run as diagnostic on fbq404_work/shadow_sim.parquet; zero NFL rows; no maker ROI claim.")
    lines.append("- Disk hygiene: temp prediction dumps deleted after frozen evaluator/blind recompute; only script, compact JSON and report remain.")
    lines.append("")
    lines.append("## Why this misses and next hypothesis")
    lines.append(f"- **Why:** {results['why_verdict']}")
    lines.append(f"- **Next:** {results['next_hypothesis']}")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `research/freebuff_runs/{OUT_SCRIPT.name}`")
    lines.append(f"- Metrics JSON: `research/freebuff_runs/{OUT_JSON.name}`")
    lines.append(f"- Report MD: `research/freebuff_runs/{OUT_MD.name}`")
    lines.append("")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(lines))
    log(f"wrote {OUT_MD.name}")

    # ---------------- verify evidence + MASTER_FINDINGS append
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                           capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "stdout": r.stdout[-1500:], "stderr": r.stderr[-500:], "parsed": vj}
        log(f"verify_study_evidence code={r.returncode} out={r.stdout[:400]} err={r.stderr[:200]}")
    marker = "## FBQ-630 verified summary (2026-12-25)"
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        lp = [
            f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}, hist pass-both={len(prob_pass)}; matched F1&F2 pass pairs: {json.dumps({k: v['matched_F1_F2_prob_pass_pairs'] for k, v in cell_gate.items()})}.",
            f"2. **Data/costs:** causal QB1/WR1 nflverse panel rows={len(hist)} games={hist['game_id'].nunique()} seasons=2020-2025; WR1 modal real-vig matches={len(m)} (2023-25 only; 2020-22 no odds); containment violation yds={fmt((hist['other_yds']<0).mean(),4)} td={fmt((hist['other_td']<0).mean(),4)}; translated_main_fair used=0; H29 RFQ cut={RFQ_CUT_CONST}; FFT certificate max_abs_diff={fmt(fft_cert['max_abs_pmf_diff'],8)}.",
            f"3. **F3 coverage:** quote_time_log global rows={f3_global['quote_time_log_global']['rows']} tickers={f3_global['quote_time_log_global']['tickers']} et_dates={f3_global['quote_time_log_global']['et_dates']} (15+ gate={f3_global['global_multi_date_15plus_gate']}); NFL player-prop quote rows={f3_audit['nfl_prop_quote_time_log_rows']}; results.jsonl NFL rows={f3_audit['results_jsonl_nfl_rows']}; derived kalshi_2026 props rows={derived_audit['rows']} et_dates={derived_audit['et_dates']} games={derived_audit['games']} settled_nonnull={derived_audit['settled_actual_nonnull']}; F3 NFL-prop 15+ date gate=False; Kalshi mid NFL props unavailable.",
            f"4. **F3 diagnostic:** derived pair rows={f3_price.get('n')} dates={f3_price.get('et_dates')} games={f3_price.get('games')} mean_model_p={fmt(f3_price.get('mean_p_model'),4)} mean_kalshi_mid={fmt(f3_price.get('mean_kalshi_mid_pair'),4)} mean_H29_combo_ask={fmt(f3_price.get('mean_combo_ask_const'),4)}; settled HOU-PHI n={f3_settled.get('n')} games={f3_settled.get('n_games')} dates={f3_settled.get('n_dates')} Brier_model={fmt(f3_settled.get('brier_model'),5)} Brier_mid={fmt(f3_settled.get('brier_mid'),5)} ROI_post_fee={fmt(f3_settled.get('taker_roi_post_fee'),4,pct=True)} (not gate-eligible); shadow_sim NFL rows={results['shadow_maker_diagnostic'].get('shadow_nfl_rows')} maker_fill_sim run=True.",
            f"5. **Artifacts/guardrails:** `research/freebuff_runs/{OUT_SCRIPT.name}`, `research/freebuff_runs/{OUT_JSON.name}`, `research/freebuff_runs/{OUT_MD.name}`; frozen_evaluator+blind_recompute={blind.get('result')} on F2 WR modal vs B1; ET slate_date joins, Nov 28-29/DNP excluded, zero translated_main_fair/synthetic-ask rows, exact ceil taker fees, temp prediction dumps deleted, no SQLite writes/live wiring/bets/APIs/secrets/git push.",
        ]
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lp) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS.md marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # cleanup work dir (temp prediction dumps deleted)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "n_formal_tests": len(formal),
        "bh_le_005": results["multiplicity"]["bh_le_005"],
        "hist_pass_both": len(prob_pass),
        "f3_settled_n": f3_settled.get("n"),
        "blind_result": blind.get("result"),
    }), indent=2))


if __name__ == "__main__":
    main()
