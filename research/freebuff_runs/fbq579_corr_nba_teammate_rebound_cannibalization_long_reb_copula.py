#!/usr/bin/env python3
"""FBQ-579: Branching FBQ-552 & FBQ-549:
NBA Teammate Rebound Cannibalization (Center vs PF/G Negative Correlation) &
High-3PA Long-Rebound Guard Correlation Copula for Combos & Stacks.

Research only. Read-only derived parquet/pickle/JSON inputs; odds_hist.db and
shadow_quotes.db are NOT opened at all. No bets, no live APIs, no secrets, no
live wiring. Writes only under research/freebuff_runs/. Temp prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2
     market baseline uses fs_parlay_legs.parquet real-vig consensus_main only.
     F3 uses real Kalshi bids/asks (spread <= 0.05, exact ceil taker fees,
     DNP excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; box dates ET;
     full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage; Nov
     28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c),
     fill-conditional adverse-selection simulation.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-579"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
FAST = os.environ.get("FBQ579_FAST", "0") == "1"
STEM = "fbq579_corr_nba_teammate_rebound_cannibalization_long_reb_copula"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
BOX_CACHE = HERE / "fbq491_work/box_all.pkl"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
DABBLE_JSON = ROOT / "data/dabble_payouts.json"
TMP_PREDS = HERE / "_fbq579_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq579_tmp_claim.json"
TMP_EVAL = HERE / "_fbq579_tmp_eval.json"

SEED = 5792026
B_BOOT = 100 if FAST else 2000
MAXITER = 60 if FAST else 120
TAKER = 0.07
MAKER = 0.0175
COMBO_MAKER = 0.035
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 20
MIN_PRIOR_GAMES = 2
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT = 1.0854  # SLQ-028/FBQ-404 empirical <25x median RFQ cost cut
DF_T = 5.0

# --- import FBQ-550 shared bootstrap/multiplicity/format helpers
_spec = importlib.util.spec_from_file_location("f550", str(F550_PATH))
F550 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F550)
F550.STUDY = STUDY
norm_name = F550.norm_name
norm_team = F550.norm_team
sigmoid = F550.sigmoid
bh_adjust = F550.bh_adjust
holm_adjust = F550.holm_adjust
sanitize = F550.sanitize
fmt = F550.fmt
pct = F550.pct
fmt_ci = F550.fmt_ci
pct_ci = F550.pct_ci
boot_two_metrics = F550.boot_two_metrics
boot_roi = F550.boot_roi
boot_diff_means = F550.boot_diff_means

FAMILIES = [("GAUSSIAN", "gaussian"), ("STUDENTT", "student_t")]
MODEL_NAMES = ["BOX_GAUSSIAN", "BOX_STUDENTT", "STATIC_GAUSSIAN", "RESID_LOGIT"]
SINGLE_MODELS = ["RESID_LOGIT"]

CANN_FEATS = ["opp3pa_prior", "game_missed_fg", "own_center_share", "own_wing_share",
              "pace_match", "A_cushion", "B_cushion"]
LONG_FEATS = ["opp3pa_prior", "opp_miss3_rate", "game_missed_fg", "own_guard_reb_share",
              "pace_match", "A_cushion", "B_cushion"]
CANN_LOGIT_FEATS = CANN_FEATS + ["opp3pa_x_center", "missfg_x_center"]
LONG_LOGIT_FEATS = LONG_FEATS + ["opp_miss3_x_guard", "missfg_x_guard"]
SINGLE_FEATS_BASE = ["cushion", "prior_reb_rate", "prior_min", "opp3pa_prior",
                     "opp_miss3_rate", "game_missed_fg", "own_center_share",
                     "own_wing_share", "own_guard_reb_share", "pace_match"]
ROLE_SHARE = {"C": "own_center_share", "F": "own_wing_share", "G": "own_guard_reb_share"}

HIST_CANN_TOP_CELLS = [
    "CANN_TOP_YN_ALL", "CANN_TOP_YN_HIGH_CENTER_SHARE", "CANN_TOP_YN_HIGH_MISSFG",
    "CANN_TOP_YN_HIGH_OPP3PA", "CANN_TOP_YN_HIGH_BOTH",
    "CANN_TOP_YY_ALL", "CANN_TOP_YY_HIGH_CENTER_SHARE",
]
HIST_CANN_ALL_CELLS = [
    "CANN_ALL_YN_ALL", "CANN_ALL_YN_HIGH_CENTER_SHARE", "CANN_ALL_YN_HIGH_MISSFG",
    "CANN_ALL_YY_ALL",
]
HIST_LONG_GUARD_CELLS = [
    "LONG_GUARD_YY_ALL", "LONG_GUARD_YY_HIGH_OPP3PA", "LONG_GUARD_YY_HIGH_MISSFG",
    "LONG_GUARD_YY_HIGH_BOTH",
]
SINGLE_CELLS = [
    "GUARD_REB_YES_ALL", "GUARD_REB_YES_HIGH_OPP3PA", "GUARD_REB_YES_HIGH_MISSFG",
    "GUARD_REB_YES_HIGH_BOTH",
    "CENTER_REB_YES_ALL", "CENTER_REB_YES_HIGH_OPP3PA", "CENTER_REB_YES_HIGH_MISSFG",
    "CENTER_REB_YES_HIGH_CENTER_SHARE",
    "WING_REB_YES_ALL", "WING_REB_YES_HIGH_OPP3PA", "WING_REB_YES_HIGH_MISSFG",
]

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg: str) -> None:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time() - T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def maker_fee(price, rate=MAKER):
    return fee_ceil(price, rate)


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Fill-conditional adverse-selection reduction: |AS_arm| - |AS_base|."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    as_a = as_of(An, Ay, Af, Ayf)
    as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


# ---------------------------------------------------------------------------
# Box-score histories & team priors (all ET dates from box_all.pkl)
# ---------------------------------------------------------------------------
STAT_COLS = ["min", "pts", "reb", "oreb", "dreb", "ast", "tpm", "tpa", "fga", "fgm",
             "fta", "ftm", "tov", "stl", "blk"]


def load_box_hist():
    b = pd.read_pickle(BOX_CACHE).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season_label"] = b["season_label"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["posg"] = b["posg"].fillna("F").astype(str).str.upper().str[:1]
    b.loc[~b["posg"].isin(["G", "F", "C"]), "posg"] = "F"
    if "name" not in b.columns:
        b["name"] = b["pid"]
    b["nk"] = b["name"].map(norm_name)
    for c in STAT_COLS:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["dnp"] = pd.to_numeric(b["dnp"], errors="coerce").fillna(0).astype(int)
    b.loc[b["min"] <= 0, "dnp"] = 1
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b = b.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    b["date_ord"] = pd.to_datetime(b["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    b = b[b["date_ord"].notna()].copy()

    pl = b[b["played"] == 1].copy()
    # Team-game totals
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_min=("min", "sum"), t_pts=("pts", "sum"), t_reb=("reb", "sum"),
        t_oreb=("oreb", "sum"), t_dreb=("dreb", "sum"), t_ast=("ast", "sum"),
        t_tpm=("tpm", "sum"), t_tpa=("tpa", "sum"), t_fga=("fga", "sum"),
        t_fgm=("fgm", "sum"), t_fta=("fta", "sum"), t_ftm=("ftm", "sum"),
        t_tov=("tov", "sum"))
    grp_sums = pl.groupby(["season_label", "gid", "date_et", "team"], as_index=False).apply(
        lambda g: pd.Series({
            "wing_reb": float(g.loc[g["posg"].isin(["G", "F"]), "reb"].sum()),
            "center_reb": float(g.loc[g["posg"] == "C", "reb"].sum()),
            "guard_reb": float(g.loc[g["posg"] == "G", "reb"].sum()),
        }), include_groups=False).reset_index()
    tg = tg.merge(grp_sums, on=["season_label", "gid", "date_et", "team"], how="left")
    tg["poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["miss_fg"] = tg["t_fga"] - tg["t_fgm"]
    tg["tpa_rate"] = tg["t_tpa"] / tg["t_fga"].clip(lower=1.0)
    tg["tpm_rate"] = tg["t_tpm"] / tg["t_tpa"].clip(lower=1.0)
    tg["miss3_rate"] = np.maximum(tg["t_tpa"] - tg["t_tpm"], 0.0) / tg["t_fga"].clip(lower=1.0)
    tg["wing_share"] = tg["wing_reb"] / np.maximum(tg["wing_reb"] + tg["center_reb"], 1.0)
    tg["center_share"] = tg["center_reb"] / np.maximum(tg["wing_reb"] + tg["center_reb"], 1.0)
    tg["guard_reb_share"] = tg["guard_reb"] / np.maximum(tg["t_reb"], 1.0)
    tg["date_ord"] = pd.to_datetime(tg["date_et"]).map(datetime.toordinal)
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    prior_metrics = ["tpa_rate", "tpm_rate", "miss3_rate", "poss", "miss_fg",
                     "wing_share", "center_share", "guard_reb_share"]
    for c in prior_metrics:
        tg["prior_" + c] = tg.groupby("team")[c].transform(
            lambda s, c=c: s.shift(1).rolling(8, min_periods=1).mean())
    # team-date lookup for prior state (as of that date's game)
    td = tg[["date_et", "team", "date_ord"] + ["prior_" + c for c in prior_metrics]].copy()
    TD = {}
    for team, g in td.groupby("team"):
        g = g.sort_values("date_ord").reset_index(drop=True)
        TD[team] = g

    # Player histories (played rows)
    HIST = {}
    for pid, g in pl.sort_values("date_ord").groupby("pid"):
        o = g["date_ord"].to_numpy(np.int64)
        d = {"ord": o}
        for c in STAT_COLS:
            v = pd.to_numeric(g[c], errors="coerce").to_numpy(float)
            v = np.where(np.isfinite(v), v, 0.0)
            d[c] = np.concatenate(([0.0], np.cumsum(v)))
        HIST[str(pid)] = d

    # Opponent realized stats for empirical team-game coupling
    opp_rows = tg[["gid", "team", "t_tpa", "t_fga", "miss_fg"]].rename(
        columns={"team": "opp", "t_tpa": "opp_tpa", "t_fga": "opp_fga", "miss_fg": "opp_miss_fg"})
    tg_emp = tg.merge(opp_rows, on=["gid", "opp"], how="left")
    tg_emp["opp_real_tpa_rate"] = tg_emp["opp_tpa"] / tg_emp["opp_fga"].clip(lower=1.0)
    tg_emp["total_miss_fg_real"] = tg_emp["miss_fg"] + tg_emp["opp_miss_fg"]
    log(f"Box hist: rows={len(b):,}, played={len(pl):,}, team_games={len(tg):,}, "
        f"games={tg['gid'].nunique():,}, dates={tg['date_et'].min()}..{tg['date_et'].max()}, "
        f"seasons={tg.groupby('season_label').size().to_dict()}")
    return {"box": b, "played": pl, "tg": tg, "tg_emp": tg_emp, "HIST": HIST, "TD": TD}


def player_feats(pid, date_str, hist_map, window=20):
    h = hist_map.get(str(pid))
    if h is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    i = int(np.searchsorted(h["ord"], do, side="left"))
    if i <= 0:
        return None
    a = max(0, i - window)
    n = i - a
    if n <= 0:
        return None
    out = {c: float((h[c][i] - h[c][a]) / n) for c in STAT_COLS}
    out["prior_n"] = float(n)
    out["prior_reb_rate"] = 36.0 * out["reb"] / max(out["min"], 1.0)
    return out


def team_feats(team, date_str, td_map):
    team = norm_team(team)
    g = td_map.get(team)
    if g is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    sub = g[g["date_ord"] < do]
    if len(sub) == 0:
        return None
    r = sub.iloc[-1]
    out = {}
    for c in ["tpa_rate", "tpm_rate", "miss3_rate", "poss", "miss_fg",
              "wing_share", "center_share", "guard_reb_share"]:
        out[c] = float(r["prior_" + c])
    return out


def attach_leg_features(pid, team, opp, date_str, line, hist_map, td_map, cache):
    key = (str(pid), str(date_str))
    if key in cache["pf"]:
        pf = cache["pf"][key]
    else:
        pf = player_feats(pid, date_str, hist_map)
        cache["pf"][key] = pf
    tf = team_feats(team, date_str, td_map)
    of = team_feats(opp, date_str, td_map)
    if pf is None or tf is None or of is None or pf["prior_n"] < MIN_PRIOR_GAMES:
        return None
    d = {
        "prior_n": pf["prior_n"], "prior_min": pf["min"], "prior_reb": pf["reb"],
        "prior_oreb": pf["oreb"], "prior_dreb": pf["dreb"], "prior_ast": pf["ast"],
        "prior_tpa": pf["tpa"], "prior_tpm": pf["tpm"], "prior_fga": pf["fga"],
        "prior_reb_rate": pf["prior_reb_rate"],
        "own_tpa_rate": tf["tpa_rate"], "own_tpm_rate": tf["tpm_rate"],
        "own_miss3_rate": tf["miss3_rate"], "own_miss_fg": tf["miss_fg"],
        "own_poss": tf["poss"], "own_wing_share": tf["wing_share"],
        "own_center_share": tf["center_share"], "own_guard_reb_share": tf["guard_reb_share"],
        "opp_tpa_rate": of["tpa_rate"], "opp_tpm_rate": of["tpm_rate"],
        "opp_miss3_rate": of["miss3_rate"], "opp_miss_fg": of["miss_fg"],
        "opp_poss": of["poss"], "opp_wing_share": of["wing_share"],
        "opp_center_share": of["center_share"], "opp_guard_reb_share": of["guard_reb_share"],
    }
    d["cushion"] = float(pf["reb"] - line)
    d["opp3pa_prior"] = d["opp_tpa_rate"]
    d["opp_miss3_pressure"] = d["opp_miss3_rate"]
    d["game_missed_fg"] = d["own_miss_fg"] + d["opp_miss_fg"]
    d["pace_match"] = 0.5 * (d["own_poss"] + d["opp_poss"])
    d["opp3pa_x_center"] = d["opp_tpa_rate"] * d["own_center_share"]
    d["opp3pa_x_guard"] = d["opp_tpa_rate"] * d["own_guard_reb_share"]
    d["missfg_x_center"] = d["game_missed_fg"] * d["own_center_share"]
    d["missfg_x_guard"] = d["game_missed_fg"] * d["own_guard_reb_share"]
    d["opp_miss3_x_guard"] = d["opp_miss3_rate"] * d["own_guard_reb_share"]
    return d


# ---------------------------------------------------------------------------
# Historical real-vig consensus_main single legs
# ---------------------------------------------------------------------------
def load_hist_legs(hist_map, td_map):
    l = pd.read_parquet(LEGS_PATH)
    audit = {
        "total_rows": int(len(l)),
        "nba_rows": int((l["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((l["sport"] == "NBA") &
                                               (l["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((l["sport"] == "NBA") &
                                        (l["price_source"] == "consensus_main")).sum()),
    }
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["market"] == "reb") & (l["side"].astype(str).str.upper() == "YES")].copy()
    for c in ["fair", "ask", "line", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["line"].notna() & l["hit"].notna()].copy()
    audit["consensus_main_fair_eq_ask_rate"] = float(
        (l["fair"] - l["ask"]).abs().le(1e-9).mean()) if len(l) else None
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    b = pd.read_parquet(BASE_PATH, columns=["gid", "pid", "stat", "player", "team", "opp",
                                            "line", "posg_pf"])
    b = b[b["stat"] == "reb"].copy()
    b["gid"] = b["gid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn"]).copy()
    x = l.merge(bb[["gid", "nn", "pid", "team", "opp", "line", "posg_pf"]],
                on=["gid", "nn"], how="left", suffixes=("", "_b"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    audit["line_match_rate"] = float((pd.to_numeric(x["line"], errors="coerce") ==
                                      pd.to_numeric(x["line_b"], errors="coerce")).mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["pid"] = x["pid"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["posg"] = x["posg_pf"].where(x["posg_pf"].isin(["G", "F", "C"]), "F")
    x["grp"] = np.where(x["posg"] == "C", "C", "W")
    audit["legs_raw_match"] = int(len(x))
    audit["posg_counts"] = {str(k): int(v) for k, v in x["posg"].value_counts().items()}

    cache = {"pf": {}}
    rows = []
    n_drop = 0
    for r in x.itertuples(index=False):
        f = attach_leg_features(r.pid, r.team, r.opp, r.date, float(r.line),
                                hist_map, td_map, cache)
        if f is None:
            n_drop += 1
            continue
        rec = {
            "gid": str(r.gid), "date": str(r.date), "season": str(r.season),
            "pid": str(r.pid), "player": str(r.entity), "team": r.team, "opp": r.opp,
            "posg": r.posg, "grp": r.grp, "line": float(r.line),
            "p_mkt_yes": float(r.fair), "y_yes": float(r.hit),
            "ask_yes": float(r.ask) if np.isfinite(r.ask) else float(r.fair),
            "ticker": "",
        }
        rec["p_mkt_no"] = float(np.clip(1.0 - r.fair, 1e-4, 1 - 1e-4))
        rec["y_no"] = 1.0 - float(r.hit)
        rec["ask_no"] = float(np.clip(1.0 - rec["ask_yes"], 1e-4, 1 - 1e-4))
        rec.update(f)
        rec["is_center"] = int(rec["posg"] == "C")
        rec["is_guard"] = int(rec["posg"] == "G")
        rec["is_wing"] = int(rec["posg"] == "F")
        rows.append(rec)
    legs = pd.DataFrame(rows)
    audit["legs_featured"] = int(len(legs))
    audit["legs_dropped_no_prior_or_team"] = int(n_drop)
    audit["by_season"] = {str(k): int(v) for k, v in legs.groupby("season").size().items()}
    audit["by_grp"] = {str(k): int(v) for k, v in legs.groupby("grp").size().items()}
    log(f"Hist consensus_main REB YES: featured={len(legs):,}, dropped_no_feat={n_drop:,}, "
        f"by_season={audit['by_season']}, by_grp={audit['by_grp']}")
    return legs, audit


# ---------------------------------------------------------------------------
# F3 real Kalshi KXNBAREB main-line legs (ET slate_date, real asks)
# ---------------------------------------------------------------------------
def load_f3_legs(hist_map, td_map, box):
    res_counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    res_map = {}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                res_counts[rr] += 1
                res_map[str(r["ticker"])] = 1 if rr == "yes" else 0
            elif rr == "scalar":
                res_counts["scalar"] += 1
            elif rr == "void":
                res_counts["void"] += 1
            else:
                res_counts["other"] += 1
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(QUOTE_GLOB))
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    nba_meta = dec_meta[(dec_meta["sport"] == "NBA") & (dec_meta["series"] == "KXNBAREB")].copy()
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series = 'KXNBAREB'
              AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["ask", "bid", "line"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry["team"] = entry["team"].map(norm_team)
    yes = entry[entry["side_l"] == "yes"].copy()
    no = entry[entry["side_l"] == "no"].copy()
    yes["yes_mid"] = 0.5 * (yes["bid"] + yes["ask"])
    yes["d50"] = (yes["yes_mid"] - 0.5).abs()
    # main line per player/game (closest to 0.5)
    yes = yes.sort_values(["date", "game_key", "player", "team", "d50", "line", "ticker"])
    yes["rk"] = yes.groupby(["date", "game_key", "player", "team"]).cumcount() + 1
    main = yes[yes["rk"] == 1].copy()
    # attach NO side quote for same ticker
    nob = no[["ticker", "bid", "ask", "y", "minutes_to_tip"]].rename(
        columns={"bid": "bid_no", "ask": "ask_no", "y": "y_no_res", "minutes_to_tip": "mtt_no"})
    main = main.merge(nob, on="ticker", how="left")
    main = main[main["ask_no"].notna()].copy()
    main["no_mid"] = 0.5 * (main["bid_no"] + main["ask_no"])
    main["y_no"] = 1.0 - main["y"].astype(float)
    main["yes_mid"] = pd.to_numeric(main["yes_mid"], errors="coerce")
    main["ask_yes"] = pd.to_numeric(main["ask"], errors="coerce")
    main["y_yes"] = main["y"].astype(float)

    # Box 2026-27 played lookup
    b26 = box[(box["season_label"] == "2026-27") & (box["played"] == 1)].copy()
    bmap, bdup = {}, {}
    for r in b26.itertuples(index=False):
        bmap.setdefault((str(r.date_et), str(r.nk)), r)
        bdup[(str(r.date_et), str(r.nk), norm_team(r.team))] = r
    cache = {"pf": {}}
    recs = []
    n_unmatched = n_dnp = n_nofeat = 0
    for r in main.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = bmap.get((str(r.date), nn))
        if br is None:
            br = bdup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.dnp) != 0 or float(br.min) <= 0:
            n_dnp += 1
            continue
        team = norm_team(br.team)
        opp = norm_team(br.opp)
        f = attach_leg_features(br.pid, team, opp, str(r.date), float(r.line),
                                hist_map, td_map, cache)
        if f is None:
            n_nofeat += 1
            continue
        posg = str(br.posg).upper()[:1]
        if posg not in ("G", "F", "C"):
            posg = "F"
        rec = {
            "gid": str(r.game_id) if str(r.game_id) not in ("", "None", "nan") else str(r.game_key),
            "date": str(r.date), "season": "2026-27", "pid": str(br.pid),
            "player": str(r.player), "team": team, "opp": opp, "posg": posg,
            "grp": "C" if posg == "C" else "W", "line": float(r.line),
            "p_mkt_yes": float(r.yes_mid), "p_mkt_no": float(r.no_mid),
            "y_yes": float(r.y_yes), "y_no": float(r.y_no),
            "ask_yes": float(r.ask_yes), "ask_no": float(r.ask_no),
            "bid_yes": float(r.bid), "bid_no": float(r.bid_no),
            "ticker": str(r.ticker), "game_key": str(r.game_key),
            "minutes_to_tip": float(r.minutes_to_tip), "box_min": float(br.min),
        }
        rec.update(f)
        rec["is_center"] = int(rec["posg"] == "C")
        rec["is_guard"] = int(rec["posg"] == "G")
        rec["is_wing"] = int(rec["posg"] == "F")
        recs.append(rec)
    legs = pd.DataFrame(recs)
    # forward legs coverage
    fwd_all_legs = fwd_all_dates = fwd_nba_legs = fwd_nba_dates = 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date", "market", "side"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31")]
        fwd_all_legs = int(len(fw_dec)); fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba)); fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"forward legs audit warning: {e}")
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "results_counts": res_counts,
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "nba_reb_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_reb_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "main_line_tickers": int(len(main)),
        "main_line_unmatched_box": int(n_unmatched),
        "main_line_dnp_excluded": int(n_dnp),
        "main_line_dropped_nofeat": int(n_nofeat),
        "f3_reb_legs": int(len(legs)),
        "f3_legs_dates": int(legs["date"].nunique()) if len(legs) else 0,
        "f3_legs_games": int(legs["gid"].nunique()) if len(legs) else 0,
        "f3_legs_date_min": str(legs["date"].min()) if len(legs) else None,
        "f3_legs_date_max": str(legs["date"].max()) if len(legs) else None,
        "f3_legs_posg": {str(k): int(v) for k, v in legs["posg"].value_counts().items()} if len(legs) else {},
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and
                                       valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(legs["date"].nunique() >= 15) if len(legs) else False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    log(f"F3 KXNBAREB: quote_rows={total_rows:,}, settled Dec dates={cov['settled_et_dates_dec']}, "
        f"valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, "
        f"REB main tickers={len(main):,}, kept legs={len(legs):,}, dates={cov['f3_legs_dates']}, "
        f"games={cov['f3_legs_games']}, dnp_excl={n_dnp}, unmatched={n_unmatched}, nofeat={n_nofeat}")
    return legs, cov


# ---------------------------------------------------------------------------
# Teammate pair frame construction
# ---------------------------------------------------------------------------
def _leg_side_cols(leg, side):
    if side == "yes":
        return (pd.to_numeric(leg["p_mkt_yes"], errors="coerce"),
                pd.to_numeric(leg["y_yes"], errors="coerce"),
                pd.to_numeric(leg["ask_yes"], errors="coerce"))
    return (pd.to_numeric(leg["p_mkt_no"], errors="coerce"),
            pd.to_numeric(leg["y_no"], errors="coerce"),
            pd.to_numeric(leg["ask_no"], errors="coerce"))


def make_pair_frame(A, B, side_b, family):
    if len(A) == 0 or len(B) == 0:
        return pd.DataFrame()
    A = A.copy(); B = B.copy()
    A["_p"] = pd.to_numeric(A["p_mkt_yes"], errors="coerce")
    A["_y"] = pd.to_numeric(A["y_yes"], errors="coerce")
    A["_ask"] = pd.to_numeric(A["ask_yes"], errors="coerce")
    pb, yb, ab = _leg_side_cols(B, side_b)
    B["_p"] = pb; B["_y"] = yb; B["_ask"] = ab
    keys = ["gid", "date", "season", "team"]
    A["_key"] = A[keys].astype(str).agg("|".join, axis=1)
    B["_key"] = B[keys].astype(str).agg("|".join, axis=1)
    # all C-W pairs / canonical top pairs are already filtered; merge on key
    m = A.merge(B, on="_key", how="inner", suffixes=("_A", "_B"))
    if len(m) == 0:
        return pd.DataFrame()
    m = m[m["pid_A"].astype(str) != m["pid_B"].astype(str)].copy()
    if len(m) == 0:
        return pd.DataFrame()
    out = pd.DataFrame(index=range(len(m)))
    out["family"] = family
    out["gid"] = m["gid_A"].astype(str).to_numpy()
    out["date"] = m["date_A"].astype(str).to_numpy()
    out["season"] = m["season_A"].astype(str).to_numpy()
    out["team"] = m["team_A"].astype(str).to_numpy()
    out["opp"] = m["opp_A"].astype(str).to_numpy()
    out["A_pid"] = m["pid_A"].astype(str).to_numpy()
    out["B_pid"] = m["pid_B"].astype(str).to_numpy()
    out["A_player"] = m["player_A"].astype(str).to_numpy()
    out["B_player"] = m["player_B"].astype(str).to_numpy()
    out["A_posg"] = m["posg_A"].astype(str).to_numpy()
    out["B_posg"] = m["posg_B"].astype(str).to_numpy()
    out["A_ticker"] = m["ticker_A"].astype(str).to_numpy()
    out["B_ticker"] = m["ticker_B"].astype(str).to_numpy()
    out["A_side"] = "yes"
    out["B_side"] = side_b
    out["A_line"] = pd.to_numeric(m["line_A"], errors="coerce").to_numpy(float)
    out["B_line"] = pd.to_numeric(m["line_B"], errors="coerce").to_numpy(float)
    out["pA_mkt"] = pd.to_numeric(m["_p_A"], errors="coerce").to_numpy(float)
    out["pB_mkt"] = pd.to_numeric(m["_p_B"], errors="coerce").to_numpy(float)
    out["yA"] = pd.to_numeric(m["_y_A"], errors="coerce").to_numpy(float)
    out["yB"] = pd.to_numeric(m["_y_B"], errors="coerce").to_numpy(float)
    out["askA"] = pd.to_numeric(m["_ask_A"], errors="coerce").to_numpy(float)
    out["askB"] = pd.to_numeric(m["_ask_B"], errors="coerce").to_numpy(float)
    out["y"] = out["yA"] * out["yB"]
    out["p_B1"] = out["pA_mkt"] * out["pB_mkt"]
    for col in ["prior_reb", "prior_min", "prior_reb_rate", "prior_tpa", "prior_tpm", "prior_fga", "prior_n"]:
        for side in ["A", "B"]:
            out[f"{side}_{col}"] = pd.to_numeric(m[f"{col}_{side}"], errors="coerce").to_numpy(float)
    out["A_cushion"] = out["A_prior_reb"] - out["A_line"]
    out["B_cushion"] = out["B_prior_reb"] - out["B_line"]
    out["A_reb_rate"] = out["A_prior_reb"] / np.maximum(out["A_prior_min"], 1.0) * 36.0
    out["B_reb_rate"] = out["B_prior_reb"] / np.maximum(out["B_prior_min"], 1.0) * 36.0
    team_cols = ["opp_tpa_rate", "opp_tpm_rate", "opp_miss3_rate", "opp_miss_fg",
                 "own_tpa_rate", "own_tpm_rate", "own_miss3_rate", "own_miss_fg",
                 "own_poss", "opp_poss", "own_wing_share", "own_center_share",
                 "own_guard_reb_share", "opp_wing_share", "opp_center_share"]
    for c in team_cols:
        out["A_" + c] = pd.to_numeric(m[c + "_A"], errors="coerce").to_numpy(float)
    out["opp3pa_prior"] = out["A_opp_tpa_rate"]
    out["opp_miss3_rate"] = out["A_opp_miss3_rate"]
    out["opp_miss3_pressure"] = out["A_opp_miss3_rate"]
    out["game_missed_fg"] = out["A_own_miss_fg"] + out["A_opp_miss_fg"]
    out["own_center_share"] = out["A_own_center_share"]
    out["own_wing_share"] = out["A_own_wing_share"]
    out["own_guard_reb_share"] = out["A_own_guard_reb_share"]
    out["pace_match"] = 0.5 * (out["A_own_poss"] + out["A_opp_poss"])
    out["opp3pa_x_center"] = out["opp3pa_prior"] * out["own_center_share"]
    out["opp3pa_x_guard"] = out["opp3pa_prior"] * out["own_guard_reb_share"]
    out["missfg_x_center"] = out["game_missed_fg"] * out["own_center_share"]
    out["missfg_x_guard"] = out["game_missed_fg"] * out["own_guard_reb_share"]
    out["opp_miss3_x_guard"] = out["opp_miss3_rate"] * out["own_guard_reb_share"]
    out["reb_line_sum"] = out["A_line"] + out["B_line"]
    ok = (np.isfinite(out["pA_mkt"]) & np.isfinite(out["pB_mkt"]) &
          np.isfinite(out["yA"]) & np.isfinite(out["yB"]) &
          (out["pA_mkt"] > 0) & (out["pA_mkt"] < 1) &
          (out["pB_mkt"] > 0) & (out["pB_mkt"] < 1))
    out = out[ok].reset_index(drop=True)
    return out


def build_pairs(legs, side_b, family, mode):
    if len(legs) == 0:
        return pd.DataFrame()
    if mode == "CANN_TOP":
        a = legs[legs["posg"] == "C"].copy()
        b = legs[legs["grp"] == "W"].copy()
        if len(a) == 0 or len(b) == 0:
            return pd.DataFrame()
        a = a.sort_values(["gid", "date", "team", "prior_reb", "pid"], ascending=[True, True, True, False, True])
        a["rk"] = a.groupby(["gid", "date", "team"]).cumcount() + 1
        b = b.sort_values(["gid", "date", "team", "prior_reb", "pid"], ascending=[True, True, True, False, True])
        b["rk"] = b.groupby(["gid", "date", "team"]).cumcount() + 1
        return make_pair_frame(a[a["rk"] == 1], b[b["rk"] == 1], side_b, family)
    if mode == "CANN_ALL":
        a = legs[legs["posg"] == "C"].copy()
        b = legs[legs["grp"] == "W"].copy()
        return make_pair_frame(a, b, side_b, family)
    if mode == "LONG_GUARD":
        g = legs[legs["posg"] == "G"].copy()
        if len(g) == 0:
            return pd.DataFrame()
        g = g.sort_values(["gid", "date", "team", "prior_reb", "pid"], ascending=[True, True, True, False, True])
        g["rk"] = g.groupby(["gid", "date", "team"]).cumcount() + 1
        a = g[g["rk"] == 1].drop(columns=["rk"])
        b = g[g["rk"] == 2].drop(columns=["rk"])
        return make_pair_frame(a, b, side_b, family)
    return pd.DataFrame()


# ---------------------------------------------------------------------------
# Copulas & residual logit models
# ---------------------------------------------------------------------------
GL20_X, GL20_W = np.polynomial.legendre.leggauss(20)
GL_T = 0.5 * (GL20_X + 1.0); GL_W = 0.5 * GL20_W
GL32_X, GL32_W = np.polynomial.legendre.leggauss(32)
GL32_T = 0.5 * (GL32_X + 1.0); GL32_WT = 0.5 * GL32_W


def _clip_copula(C, u1, u2):
    lo = np.maximum(0.0, u1 + u2 - 1.0)
    hi = np.minimum(u1, u2)
    return np.clip(C, lo + 1e-10, hi - 1e-10)


def bvn_cdf(u1, u2, rho):
    u1 = np.asarray(u1, float).ravel(); u2 = np.asarray(u2, float).ravel()
    rho = np.clip(np.broadcast_to(np.asarray(rho, float), u1.shape).copy(), -0.98, 0.98)
    h = norm.ppf(np.clip(u1, 1e-7, 1 - 1e-7))[:, None]
    k = norm.ppf(np.clip(u2, 1e-7, 1 - 1e-7))[:, None]
    r = rho[:, None] * GL_T[None, :]
    d = 1.0 - r * r
    e = -(h * h - 2.0 * r * h * k + k * k) / (2.0 * d)
    phi2 = np.exp(e) / (2.0 * np.pi * np.sqrt(d))
    integ = rho * np.sum(GL_W[None, :] * phi2, axis=1)
    return _clip_copula(u1 * u2 + integ, u1, u2)


def bvt_cdf(u1, u2, rho, df=DF_T):
    u1 = np.asarray(u1, float).ravel(); u2 = np.asarray(u2, float).ravel()
    rho = np.clip(np.broadcast_to(np.asarray(rho, float), u1.shape).copy(), -0.98, 0.98)
    h = tdist.ppf(np.clip(u1, 1e-7, 1 - 1e-7), df)[:, None]
    k = tdist.ppf(np.clip(u2, 1e-7, 1 - 1e-7), df)[:, None]
    lo_x = -12.0
    width = h - lo_x
    x = lo_x + width * GL32_T[None, :]
    fx = tdist.pdf(x, df)
    scale = np.sqrt((df + x * x) * (1.0 - rho[:, None] ** 2) / (df + 1.0))
    arg = (k - rho[:, None] * x) / np.maximum(scale, 1e-3)
    cond = tdist.cdf(arg, df + 1.0)
    C = np.sum(GL32_WT[None, :] * fx * cond, axis=1) * width[:, 0]
    return _clip_copula(C, u1, u2)


def _family_joint(family, u1, u2, eta):
    if family == "gaussian":
        rho = 0.95 * np.tanh(np.clip(eta, -6.0, 6.0))
        return bvn_cdf(u1, u2, rho), rho
    if family == "student_t":
        rho = 0.95 * np.tanh(np.clip(eta, -6.0, 6.0))
        return bvt_cdf(u1, u2, rho), rho
    raise ValueError(family)


def fit_copula(df, feats, family="gaussian", static=False):
    n = len(df)
    if feats and not static:
        X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        med = np.nanmedian(X, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xi = np.where(np.isfinite(X), X, med[None, :])
        mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - mu) / sd
    else:
        med = mu = sd = np.array([])
        Xs = np.zeros((n, 0))
    u1 = np.clip(df["pA_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(df["pB_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    ya = df["yA"].to_numpy(float)
    yb = df["yB"].to_numpy(float)
    reg = 0.5

    def obj(theta):
        if static or Xs.shape[1] == 0:
            eta = np.full(n, float(theta[0]))
            pen = 0.0
        else:
            eta = theta[0] + Xs @ theta[1:]
            pen = float(np.sum(theta[1:] ** 2))
        p11, _ = _family_joint(family, u1, u2, eta)
        p11c = np.clip(p11, 1e-9, 1 - 1e-9)
        p10 = np.clip(u1 - p11, 1e-9, 1.0)
        p01 = np.clip(u2 - p11, 1e-9, 1.0)
        p00 = np.clip(1.0 - u1 - u2 + p11, 1e-9, 1.0)
        ll = (ya * yb * np.log(p11c) + ya * (1 - yb) * np.log(p10) +
              (1 - ya) * yb * np.log(p01) + (1 - ya) * (1 - yb) * np.log(p00))
        return float(-np.mean(ll) + reg * pen)

    npar = 1 if (static or Xs.shape[1] == 0) else 1 + Xs.shape[1]
    res = minimize(obj, np.zeros(npar), method="L-BFGS-B", options={"maxiter": MAXITER})
    return dict(family=family, static=bool(static or Xs.shape[1] == 0),
                feats=list(feats) if not static else [], med=med, mu=mu, sd=sd,
                theta=np.asarray(res.x, float), nll=float(res.fun),
                success=bool(res.success), n_train=int(n))


def predict_copula(mdl, df):
    if len(df) == 0:
        return np.array([]), np.array([])
    feats = mdl["feats"]
    if feats and not mdl["static"]:
        X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xi = np.where(np.isfinite(X), X, mdl["med"][None, :])
        Xs = (Xi - mdl["mu"]) / mdl["sd"]
    else:
        Xs = np.zeros((len(df), 0))
    theta = np.asarray(mdl["theta"], float)
    if mdl["static"] or Xs.shape[1] == 0:
        eta = np.full(len(df), float(theta[0]))
    else:
        eta = theta[0] + Xs @ theta[1:]
    u1 = np.clip(df["pA_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(df["pB_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    p11, rho = _family_joint(mdl["family"], u1, u2, eta)
    return p11, rho


def _fit_logit_offset(X, y, offset, l2=1.0):
    X = np.asarray(X, float); y = np.asarray(y, float); offset = np.asarray(offset, float)
    n, k = X.shape
    med = np.nanmedian(X, axis=0) if k else np.array([])
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med[None, :]) if k else X
    mu = Xi.mean(axis=0) if k else np.array([])
    sd = Xi.std(axis=0) if k else np.array([])
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (Xi - mu) / sd if k else Xi

    def obj_grad(theta):
        b = theta[0] + (Xs @ theta[1:] if k else 0.0)
        z = np.clip(offset + b, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        ll = y * np.log(np.clip(p, 1e-12, 1.0)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1.0))
        loss = -np.mean(ll) + l2 * (np.sum(theta[1:] ** 2) if k else 0.0)
        r = (p - y) / max(n, 1)
        g = np.zeros(k + 1)
        g[0] = np.sum(r)
        if k:
            g[1:] = Xs.T @ r + 2.0 * l2 * theta[1:]
        return float(loss), g

    res = minimize(obj_grad, np.zeros(k + 1), jac=True, method="L-BFGS-B", options={"maxiter": 200})
    return dict(theta=np.asarray(res.x, float), med=med, mu=mu, sd=sd, k=k)


def _predict_logit_offset(mdl, X, offset):
    X = np.asarray(X, float); offset = np.asarray(offset, float)
    k = mdl["k"]
    if k:
        Xi = np.where(np.isfinite(X), X, mdl["med"][None, :])
        Xs = (Xi - mdl["mu"]) / mdl["sd"]
        b = mdl["theta"][0] + Xs @ mdl["theta"][1:]
    else:
        b = np.full(len(X), mdl["theta"][0])
    z = np.clip(offset + b, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def _resid_logit_offset_from_p(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1.0 - p))


def fit_resid_pair(df, feats):
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    y = df["y"].to_numpy(float)
    off = _resid_logit_offset_from_p(df["p_B1"].to_numpy(float))
    mdl = _fit_logit_offset(X, y, off, l2=1.0)
    mdl["feats"] = list(feats)
    return mdl


def predict_resid_pair(mdl, df):
    if len(df) == 0:
        return np.array([])
    feats = mdl["feats"]
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    off = _resid_logit_offset_from_p(df["p_B1"].to_numpy(float))
    return np.clip(_predict_logit_offset(mdl, X, off), 1e-4, 1 - 1e-4)


def fit_resid_single(df, feats):
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    y = df["y_yes"].to_numpy(float)
    off = _resid_logit_offset_from_p(df["p_mkt_yes"].to_numpy(float))
    mdl = _fit_logit_offset(X, y, off, l2=1.0)
    mdl["feats"] = list(feats)
    return mdl


def predict_resid_single(mdl, df):
    if len(df) == 0:
        return np.array([])
    feats = mdl["feats"]
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    off = _resid_logit_offset_from_p(df["p_mkt_yes"].to_numpy(float))
    return np.clip(_predict_logit_offset(mdl, X, off), 1e-4, 1 - 1e-4)


def single_feats_for_role(role):
    share = ROLE_SHARE[role]
    return ["cushion", "prior_reb_rate", "prior_min", "opp3pa_prior", "opp_miss3_rate",
            "game_missed_fg", "own_center_share", "own_wing_share",
            "own_guard_reb_share", "pace_match", "opp_miss3_x_role"]


def prep_single_role(legs, role, share_col):
    d = legs[legs["posg"] == role].copy()
    d["opp_miss3_x_role"] = pd.to_numeric(d["opp_miss3_rate"], errors="coerce") * pd.to_numeric(d[share_col], errors="coerce")
    return d


# ---------------------------------------------------------------------------
# Empirical teammate rebound correlation matrix (box score)
# ---------------------------------------------------------------------------
def corr_boot(x, y, clusters, seed=0, B=B_BOOT):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    if len(x) < 10:
        return {"n": int(len(x)), "corr": None, "ci95": [None, None]}
    codes, C = _cluster_codes(cl)
    r0 = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else None
    if C < 2:
        return {"n": int(len(x)), "corr": r0, "ci95": [None, None]}
    sx = np.bincount(codes, weights=x - x.mean(), minlength=C)
    sy = np.bincount(codes, weights=y - y.mean(), minlength=C)
    sxx = np.bincount(codes, weights=(x - x.mean()) ** 2, minlength=C)
    syy = np.bincount(codes, weights=(y - y.mean()) ** 2, minlength=C)
    sxy = np.bincount(codes, weights=(x - x.mean()) * (y - y.mean()), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    cxy = sxy[idx].sum(1); cxx = sxx[idx].sum(1); cyy = syy[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = cxy / np.sqrt(np.maximum(cxx * cyy, 1e-18))
    rb = rb[np.isfinite(rb)]
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))] if len(rb) > 10 else [None, None]
    return {"n": int(len(x)), "corr": r0, "ci95": ci}


def empirical_pair_corr(box_hist):
    pl = box_hist["played"].copy()
    tg_emp = box_hist["tg_emp"].copy()
    td_map = box_hist["TD"]
    # team/date environment lookups (prior state)
    prior_map = {}
    for team, g in tg_emp.groupby("team"):
        for r in g.itertuples(index=False):
            prior_map[(team, str(r.date_et))] = r
    env_prior = {}
    for team, g in td_map.items():
        for r in g.itertuples(index=False):
            env_prior[(team, str(r.date_et))] = r

    rows = []
    for (gid, date, team), g in pl.groupby(["gid", "date_et", "team"], sort=False):
        g = g[g["min"] >= 10]
        if len(g) < 2:
            continue
        opp = str(g["opp"].iloc[0])
        te = prior_map.get((team, date))
        pe = env_prior.get((team, date))
        po = env_prior.get((opp, date))
        if te is None:
            continue
        real_tpa = float(getattr(te, "opp_real_tpa_rate", np.nan))
        real_missfg = float(getattr(te, "total_miss_fg_real", np.nan))
        prior_tpa = float(getattr(po, "prior_tpa_rate", np.nan)) if po is not None else np.nan
        prior_missfg = np.nan
        if pe is not None and po is not None:
            prior_missfg = float(getattr(pe, "prior_miss_fg", np.nan)) + float(getattr(po, "prior_miss_fg", np.nan))
        by_pos = {"C": [], "F": [], "G": []}
        for r in g.itertuples(index=False):
            pp = str(r.posg) if str(r.posg) in by_pos else "F"
            by_pos[pp].append((float(r.reb), float(r.min), str(r.season_label)))
        base_env = {"gid": str(gid), "date": str(date), "team": team,
                    "opp_real_tpa_rate": real_tpa, "total_miss_fg_real": real_missfg,
                    "opp_prior_tpa_rate": prior_tpa, "total_miss_fg_prior": prior_missfg}
        def add_cross(a_list, b_list, kind):
            for a in a_list:
                for b in b_list:
                    rec = dict(base_env)
                    rec.update({"kind": kind, "season": a[2], "rebA": a[0], "rebB": b[0],
                                "minA": a[1], "minB": b[1]})
                    rows.append(rec)
        def add_same(lst, kind):
            for i in range(len(lst)):
                for j in range(i + 1, len(lst)):
                    a, b = lst[i], lst[j]
                    rec = dict(base_env)
                    rec.update({"kind": kind, "season": a[2], "rebA": a[0], "rebB": b[0],
                                "minA": a[1], "minB": b[1]})
                    rows.append(rec)
        add_same(by_pos["C"], "C_C")
        add_cross(by_pos["C"], by_pos["F"], "C_F")
        add_cross(by_pos["C"], by_pos["G"], "C_G")
        add_cross(by_pos["C"], by_pos["F"] + by_pos["G"], "C_W")
        add_same(by_pos["F"], "F_F")
        add_cross(by_pos["F"], by_pos["G"], "F_G")
        add_same(by_pos["G"], "G_G")
    d = pd.DataFrame(rows)
    if len(d) == 0:
        return {"note": "no pairs", "eras": {}}
    out = {"note": ("Teammate rebound count Pearson correlations across all C-W and G-G "
                    "teammate pair-games (min>=10); ET game dates; cluster bootstrap by gid. "
                    "Realized opp 3PA rate / total missed-FG are same-game box totals; prior "
                    "terms are strictly earlier ET dates (rolling last 8 team games)."), "eras": {}}
    eras = {
        "historical_2023_24_to_2025_26": d[d["season"].isin(ALL_HIST)].copy(),
        "box_2026_27_Oct20_Dec23": d[d["season"] == "2026-27"].copy(),
    }
    seed_i = 0
    for era, sub in eras.items():
        res = {"n_pair_games": int(len(sub)), "n_games": int(sub["gid"].nunique()),
               "n_dates": int(sub["date"].nunique()), "tests": {}}
        for kind in ["C_C", "C_F", "C_G", "C_W", "F_F", "F_G", "G_G"]:
            z = sub[sub["kind"] == kind]
            if len(z) == 0:
                continue
            for env_col in ["opp_real_tpa_rate", "total_miss_fg_real",
                            "opp_prior_tpa_rate", "total_miss_fg_prior"]:
                if z[env_col].notna().sum() < 30:
                    continue
                q33, q67 = z[env_col].quantile(1 / 3), z[env_col].quantile(2 / 3)
                nm = f"{kind}_{env_col}"
                if env_col in ("opp_real_tpa_rate", "opp_prior_tpa_rate"):
                    seed_i += 1
                    res["tests"][nm + "_ALL"] = corr_boot(z["rebA"], z["rebB"], z["gid"], seed=SEED + 900 + seed_i)
                seed_i += 1
                hi = z[z[env_col] >= q67]
                res["tests"][nm + "_HIGH"] = corr_boot(hi["rebA"], hi["rebB"], hi["gid"], seed=SEED + 900 + seed_i)
                seed_i += 1
                lo = z[z[env_col] <= q33]
                res["tests"][nm + "_LOW"] = corr_boot(lo["rebA"], lo["rebB"], lo["gid"], seed=SEED + 900 + seed_i)
        out["eras"][era] = res
    log(f"Empirical pair correlations: pair-games={len(d):,}, games={d['gid'].nunique():,}")
    return out


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def eval_model_preds(df, preds, seed=0, is_pair=True):
    """Boot metrics vs B1 for each model key."""
    ycol = "y" if is_pair else "y_yes"
    y = pd.to_numeric(df[ycol], errors="coerce").to_numpy(float)
    pB1 = pd.to_numeric(df["p_B1"] if is_pair else df["p_mkt_yes"], errors="coerce").to_numpy(float)
    gid = df["gid"].astype(str).to_numpy()
    date = df["date"].astype(str).to_numpy()
    out = {"n": int(len(df)), "n_games": int(pd.Series(gid).nunique()),
           "n_dates": int(pd.Series(date).nunique()),
           "hit_rate": float(np.nanmean(y)) if len(y) else None,
           "mean_p_B1": float(np.nanmean(pB1)) if len(pB1) else None, "models": {}}
    for m, p in preds.items():
        if p is None or len(p) != len(df):
            continue
        st = boot_two_metrics(y, p, pB1, gid, date, seed=seed, B=B_BOOT)
        out["models"][m] = st
    return out


def add_prob_formal(formal, ev, fold, cell, family_label, models_keep):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for m in models_keep:
        st = ev["models"].get(m)
        if st is None:
            continue
        for metric in ["d_brier", "d_ll"]:
            if st.get(metric) is None or not np.isfinite(st.get(metric)):
                continue
            if st["ci_gid"][metric][0] is None or st["ci_date"][metric][0] is None:
                continue
            formal.append({
                "id": f"{fold}|{cell}|{m}|{metric}",
                "family": family_label, "fold": fold, "cell": cell, "model": m,
                "metric": metric, "n": int(st["n"]), "delta": st[metric],
                "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                "p_raw": st["p_cons"][metric],
                "brier_B1": st["brier_market"], "brier_model": st["brier_model"],
                "logloss_B1": st["logloss_market"], "logloss_model": st["logloss_model"],
            })


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                  df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    ycol = "y" if "y" in df.columns else ("y_yes" if "y_yes" in df.columns else None)
    st["hit_rate"] = float(np.mean(pd.to_numeric(df[ycol], errors="coerce"))) if ycol else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi",
        "family": family, "fold": fold, "cell": cell, "model": model, "arm": arm,
        "metric": "roi", "n": int(n), "n_dates": int(st["n_dates"]),
        "n_games": int(st["n_games"]), "delta": st["roi"],
        "ci_gid": st["ci_gid"], "ci_date": st["ci_date"], "p_raw": p_raw,
        "mean_cost": st["mean_cost"], "hit_rate": st["hit_rate"],
    })
    return st


# ---------------------------------------------------------------------------
# Cell masks
# ---------------------------------------------------------------------------
def compute_cuts(legs_train):
    out = {}
    for nm, col in [("opp3pa", "opp3pa_prior"), ("missfg", "game_missed_fg"),
                    ("center_share", "own_center_share")]:
        x = pd.to_numeric(legs_train[col], errors="coerce").dropna()
        out[nm] = float(x.quantile(2 / 3)) if len(x) >= 30 else float("nan")
    return out


def single_cell_masks(df, cuts):
    opp3 = pd.to_numeric(df["opp3pa_prior"], errors="coerce") >= cuts["opp3pa"]
    miss = pd.to_numeric(df["game_missed_fg"], errors="coerce") >= cuts["missfg"]
    csh = pd.to_numeric(df["own_center_share"], errors="coerce") >= cuts["center_share"]
    g = df["posg"] == "G"
    c = df["posg"] == "C"
    w = df["posg"] == "F"
    return {
        "GUARD_REB_YES_ALL": g,
        "GUARD_REB_YES_HIGH_OPP3PA": g & opp3,
        "GUARD_REB_YES_HIGH_MISSFG": g & miss,
        "GUARD_REB_YES_HIGH_BOTH": g & opp3 & miss,
        "CENTER_REB_YES_ALL": c,
        "CENTER_REB_YES_HIGH_OPP3PA": c & opp3,
        "CENTER_REB_YES_HIGH_MISSFG": c & miss,
        "CENTER_REB_YES_HIGH_CENTER_SHARE": c & csh,
        "WING_REB_YES_ALL": w,
        "WING_REB_YES_HIGH_OPP3PA": w & opp3,
        "WING_REB_YES_HIGH_MISSFG": w & miss,
    }


def pair_cell_masks(df, cuts, frame_key):
    opp3 = pd.to_numeric(df["opp3pa_prior"], errors="coerce") >= cuts["opp3pa"]
    miss = pd.to_numeric(df["game_missed_fg"], errors="coerce") >= cuts["missfg"]
    csh = pd.to_numeric(df["own_center_share"], errors="coerce") >= cuts["center_share"]
    one = pd.Series(True, index=df.index)
    if frame_key == "CANN_TOP_YN":
        return {
            "CANN_TOP_YN_ALL": one,
            "CANN_TOP_YN_HIGH_CENTER_SHARE": csh,
            "CANN_TOP_YN_HIGH_MISSFG": miss,
            "CANN_TOP_YN_HIGH_OPP3PA": opp3,
            "CANN_TOP_YN_HIGH_BOTH": csh & miss,
        }
    if frame_key == "CANN_TOP_YY":
        return {
            "CANN_TOP_YY_ALL": one,
            "CANN_TOP_YY_HIGH_CENTER_SHARE": csh,
        }
    if frame_key == "CANN_ALL_YN":
        return {
            "CANN_ALL_YN_ALL": one,
            "CANN_ALL_YN_HIGH_CENTER_SHARE": csh,
            "CANN_ALL_YN_HIGH_MISSFG": miss,
        }
    if frame_key == "CANN_ALL_YY":
        return {"CANN_ALL_YY_ALL": one}
    if frame_key == "LONG_GUARD_YY":
        return {
            "LONG_GUARD_YY_ALL": one,
            "LONG_GUARD_YY_HIGH_OPP3PA": opp3,
            "LONG_GUARD_YY_HIGH_MISSFG": miss,
            "LONG_GUARD_YY_HIGH_BOTH": opp3 & miss,
        }
    return {}


# ---------------------------------------------------------------------------
# Maker shadow simulation
# ---------------------------------------------------------------------------
def run_shadow_maker(f3_legs, f3_pair_frames, cuts):
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    sh_all = MS.standardize_shadow_cache(str(SHADOW_SIM))
    raw_rows = int(len(sh_all))
    sh = sh_all.copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["date"] = sh["slate_date"]
    for c in ["spread", "minutes_to_tip", "L_bid", "L_1c", "bid", "ask", "hit"]:
        sh[c] = pd.to_numeric(sh[c], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"] == "KXNBAREB") &
            (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0) &
            (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    # merge static f3 leg metadata by ticker
    meta = f3_legs.copy()
    meta["ticker"] = meta["ticker"].astype(str)
    meta_cols = ["ticker", "gid", "date", "player", "team", "pid", "posg", "grp", "opp",
                 "line", "p_mkt_yes", "y_yes", "opp3pa_prior", "game_missed_fg",
                 "own_center_share", "own_guard_reb_share", "is_guard", "is_center", "is_wing"]
    meta = meta[[c for c in meta_cols if c in meta.columns]].drop_duplicates("ticker")
    base = sh.merge(meta, on="ticker", how="inner", suffixes=("", "_f"))
    if len(base) == 0:
        return {"shadow_cache_rows": raw_rows, "shadow_nba_rows": 0, "cells": {},
                "formal": [], "shadow_dates": dates, "insufficient": True}
    # for shadow rows use shadow gid/slate_date
    base["gid"] = base["gid_x"].astype(str) if "gid_x" in base.columns else base["gid"].astype(str)
    base["date"] = base["slate_date"].astype(str)
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce").fillna(0).astype(float)
    base["side_l"] = base["side_l"].astype(str).str.lower()
    cells_def = {
        "SH_ALL_REB_YES": base[(base["side_l"] == "yes")].copy(),
        "SH_CENTER_REB_YES": base[(base["side_l"] == "yes") & (base["is_center"] == 1)].copy(),
        "SH_GUARD_REB_YES": base[(base["side_l"] == "yes") & (base["is_guard"] == 1)].copy(),
        "SH_WING_REB_YES": base[(base["side_l"] == "yes") & (base["is_wing"] == 1)].copy(),
    }
    base_pool = base.copy()
    out_cells = {}
    formal = []
    seed_i = 0
    for name, sub in cells_def.items():
        if len(sub) == 0:
            out_cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            seed_i += 1
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i,
                                   rate=MAKER, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                    "roi_fill_ceil", "tail_bust_rate", "p_roi_fill_pos", "n_dates", "n_games"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "p_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_gid"], co[tag]["p_date"]] if x is not None]
                formal.append({
                    "id": f"F3|{name}|{tag}|MAKER|roi_fill", "family": "MAKER_ROI",
                    "fold": "F3", "cell": name, "model": "MAKER", "arm": tag,
                    "metric": "roi_fill", "n": int(pt.get("n_fill", 0)),
                    "n_dates": int(pt.get("n_dates", 0) or 0), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": st.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date": st.get("ci_date", {}).get("roi_fill_ceil"),
                    "p_raw": float(min(1.0, 2 * max(pvals))) if pvals else None,
                })
            # AS reduction vs all NBA REB shadow pool
            try:
                sd = boot_as_diff(sub, base_pool, fill, "gid", seed=SEED + 3500 + seed_i, B=B_BOOT)
                sd_d = boot_as_diff(sub, base_pool, fill, "slate_date", seed=SEED + 3600 + seed_i, B=B_BOOT)
                co[tag]["as_diff_vs_all"] = {"point": sd.get("point"), "ci_gid": sd.get("ci"),
                                             "p_gid": sd.get("p_two"),
                                             "ci_date": sd_d.get("ci"), "p_date": sd_d.get("p_two"),
                                             "arm_as": sd.get("arm_as"), "base_as": sd.get("base_as")}
                if pt.get("n_fill", 0) >= MIN_ROI_N and sd.get("point") is not None:
                    pvals = [x for x in [sd.get("p_two"), sd_d.get("p_two")] if x is not None]
                    formal.append({
                        "id": f"F3|{name}|{tag}|MAKER|as_reduction", "family": "MAKER_AS",
                        "fold": "F3", "cell": name, "model": "MAKER", "arm": tag,
                        "metric": "as_reduction", "n": int(pt.get("n_fill", 0)),
                        "n_dates": int(pt.get("n_dates", 0) or 0), "delta": sd.get("point"),
                        "ci_gid": sd.get("ci"), "ci_date": sd_d.get("ci"),
                        "p_raw": float(min(1.0, 2 * max(pvals))) if pvals else None,
                    })
            except Exception as e:
                co[tag]["as_diff_vs_all"] = {"error": str(e)}
        out_cells[name] = co
    # pair maker simulation
    sh_key = {}
    for r in base.itertuples(index=False):
        sh_key[(str(r.ticker), str(r.side_l))] = r

    def match_pair_maker(pair_df, name):
        if len(pair_df) == 0 or "A_ticker" not in pair_df.columns:
            return {"n_pairs": 0, "n_matched": 0}
        recs = []
        for r in pair_df.itertuples(index=False):
            a = sh_key.get((str(r.A_ticker), "yes"))
            b = sh_key.get((str(r.B_ticker), str(r.B_side)))
            if a is None or b is None:
                continue
            if str(a.slate_date) != str(r.date) or str(b.slate_date) != str(r.date):
                continue
            LbA = float(a.L_bid); LbB = float(b.L_bid)
            L1A = float(a.L_1c); L1B = float(b.L_1c)
            recs.append({
                "gid": str(r.gid), "slate_date": str(r.date), "date": str(r.date),
                "L_combo_bid": float(np.clip(LbA * LbB, 0.005, 0.98)),
                "L_combo_1c": float(np.clip(L1A * L1B, 0.005, 0.98)),
                "fill_combo_bid": bool(float(a.fill_bid) > 0 and float(b.fill_bid) > 0),
                "fill_combo_1c": bool(float(a.fill_1c) > 0 and float(b.fill_1c) > 0),
                "ask": float(np.clip(float(a.ask) * float(b.ask) * RFQ_CUT, 0.01, 0.98)),
                "hit": float(a.hit) * float(b.hit),
            })
        if not recs:
            return {"n_pairs": int(len(pair_df)), "n_matched": 0}
        m = pd.DataFrame(recs)
        co = {"n_pairs": int(len(pair_df)), "n_matched": int(len(m)),
              "n_dates": int(m["slate_date"].nunique()), "n_games": int(m["gid"].nunique())}
        for tag, lim, fill in [("bid", "L_combo_bid", "fill_combo_bid"),
                               ("bid1c", "L_combo_1c", "fill_combo_1c")]:
            try:
                st = MS.cell_stats(m, lim, fill, B=B_BOOT, seed=SEED + 4000 + len(out_cells) * 10,
                                   rate=COMBO_MAKER, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
                    "roi_fill_ceil", "p_roi_fill_pos", "n_dates", "n_games"]},
                "ci_gid": st.get("ci_gid", {}).get("roi_fill_ceil"),
                "ci_date": st.get("ci_date", {}).get("roi_fill_ceil"),
                "p_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_gid"], co[tag]["p_date"]] if x is not None]
                formal.append({
                    "id": f"F3|{name}|{tag}|MAKER|roi_fill", "family": "MAKER_ROI",
                    "fold": "F3", "cell": name, "model": "MAKER", "arm": tag,
                    "metric": "roi_fill", "n": int(pt.get("n_fill", 0)),
                    "n_dates": int(pt.get("n_dates", 0) or 0), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid"], "ci_date": co[tag]["ci_date"],
                    "p_raw": float(min(1.0, 2 * max(pvals))) if pvals else None,
                })
            try:
                sd = boot_as_diff(m, base_pool, fill, "gid", seed=SEED + 4500, B=B_BOOT)
                sdd = boot_as_diff(m, base_pool, fill, "date", seed=SEED + 4600, B=B_BOOT)
                co[tag]["as_diff_vs_all"] = {"point": sd.get("point"), "ci_gid": sd.get("ci"),
                                             "p_gid": sd.get("p_two"), "ci_date": sdd.get("ci"),
                                             "p_date": sdd.get("p_two"), "arm_as": sd.get("arm_as"),
                                             "base_as": sd.get("base_as")}
                if pt.get("n_fill", 0) >= MIN_ROI_N and sd.get("point") is not None:
                    pvals = [x for x in [sd.get("p_two"), sdd.get("p_two")] if x is not None]
                    formal.append({
                        "id": f"F3|{name}|{tag}|MAKER|as_reduction", "family": "MAKER_AS",
                        "fold": "F3", "cell": name, "model": "MAKER", "arm": tag,
                        "metric": "as_reduction", "n": int(pt.get("n_fill", 0)),
                        "n_dates": int(pt.get("n_dates", 0) or 0), "delta": sd.get("point"),
                        "ci_gid": sd.get("ci"), "ci_date": sdd.get("ci"),
                        "p_raw": float(min(1.0, 2 * max(pvals))) if pvals else None,
                    })
            except Exception as e:
                co[tag]["as_diff_vs_all"] = {"error": str(e)}
        out_cells[name] = co
        return co
    for key, frame in f3_pair_frames.items():
        if len(frame):
            match_pair_maker(frame, "SH_" + key)
    log(f"Shadow maker: cache={raw_rows:,}, NBA REB rows={len(base):,}, dates={len(dates)}, "
        f"cells={list(out_cells.keys())}")
    return {"shadow_cache_rows": raw_rows, "shadow_nba_rows": int(len(base)),
            "shadow_dates": dates, "cells": out_cells, "formal": formal}


# ---------------------------------------------------------------------------
# Dabble hedge stack diagnostic
# ---------------------------------------------------------------------------
def _hedge_table():
    d = json.load(open(DABBLE_JSON))
    return d.get("hedge", {})


def _stack_dist(payout_table, groups):
    total = np.zeros(1)
    total[0] = 1.0
    for ps, p11 in groups:
        m = len(ps)
        if m == 1:
            gd = np.array([1.0 - ps[0], ps[0]])
        elif m == 2 and p11 is not None and np.isfinite(p11):
            p1, p2 = ps
            p11c = min(max(p11, max(0.0, p1 + p2 - 1.0)), min(p1, p2))
            p00 = 1.0 - p1 - p2 + p11c
            # index 0 miss=0 = both hit; index1 one miss; index2 two misses
            gd = np.array([p11c, max(0.0, p1 + p2 - 2.0 * p11c), p00])
        else:
            gd = np.array([1.0])
            for p in ps:
                gd = np.convolve(gd, np.array([1.0 - p, p]))[::-1]
            gd = gd[:m + 1]
        total = np.convolve(total, gd)
    return total


def run_dabble_stacks(f3_legs, f3_pair_frames, models_full):
    out = {"stacks": {}, "summary": {}}
    try:
        hedge = _hedge_table()
    except Exception as e:
        return {"error": str(e)}
    pool = f3_legs.copy().reset_index(drop=True)
    if len(pool) < 30:
        return {"error": "insufficient_f3_legs", "n_pool": int(len(pool))}
    pair_lookup = {}
    for key, frame in f3_pair_frames.items():
        if len(frame) == 0:
            continue
        mdl_all = models_full["pair_models"].get(key)
        if mdl_all is None:
            continue
        mdl = mdl_all.get("BOX_GAUSSIAN") if isinstance(mdl_all, dict) else mdl_all
        if mdl is None:
            continue
        pr = frame.copy()
        pr["p_joint_model"] = predict_copula(mdl, pr)[0]
        pr["rho_model"] = predict_copula(mdl, pr)[1]
        for r in pr.itertuples(index=False):
            pair_lookup[(str(getattr(r, "A_ticker")), str(getattr(r, "B_ticker")), str(getattr(r, "B_side")))] = (
                float(r.p_joint_model), float(r.rho_model))
    by_ticker = {str(r.ticker): r for r in pool.itertuples(index=False)}
    pool_recs = []
    for r in pool.itertuples(index=False):
        pool_recs.append({
            "ticker": str(r.ticker), "gid": str(r.gid), "team": str(r.team),
            "pid": str(r.pid), "p": float(np.clip(r.p_mkt_yes, 1e-4, 1 - 1e-4)),
            "y": float(r.y_yes), "date": str(r.date),
        })
    rng = np.random.default_rng(SEED + 579)
    ns = [6, 8, 10, 12, 16]
    n_stacks = 30 if FAST else 120
    for n in ns:
        table = hedge.get(str(n))
        if not isinstance(table, dict) or len(pool_recs) < n:
            continue
        pay = {int(k): float(v) for k, v in table.items()}
        realized, ev_ind, ev_cop, miss_rates = [], [], [], []
        for _ in range(n_stacks):
            idx = rng.choice(len(pool_recs), size=n, replace=False)
            legs = [pool_recs[i] for i in idx]
            if len({l["team"] for l in legs}) < 2:
                continue
            # group by (gid, team) to apply pair copula when matching known teammate pair
            by_group = {}
            for l in legs:
                by_group.setdefault((l["gid"], l["team"]), []).append(l)
            groups_ind, groups_cop = [], []
            for gk, gl in by_group.items():
                ps = [l["p"] for l in gl]
                if len(gl) == 2:
                    tk = (gl[0]["ticker"], gl[1]["ticker"])
                    hit_lk = pair_lookup.get((tk[0], tk[1], "yes")) or pair_lookup.get((tk[1], tk[0], "yes"))
                    if hit_lk is not None:
                        pj = hit_lk[0]
                    else:
                        pj = ps[0] * ps[1]
                    groups_ind.append((ps, ps[0] * ps[1]))
                    groups_cop.append((ps, pj))
                else:
                    groups_ind.append((ps, None))
                    groups_cop.append((ps, None))
            d_ind = _stack_dist(pay, groups_ind)
            d_cop = _stack_dist(pay, groups_cop)
            ks = np.arange(len(d_ind))
            payout = np.array([pay.get(int(k), 0.0) for k in ks])
            ev_ind.append(float(np.sum(d_ind * payout) - 1.0))
            ev_cop.append(float(np.sum(d_cop * payout) - 1.0))
            misses = sum(1 for l in legs if l["y"] < 0.5)
            realized.append(float(pay.get(misses, 0.0) - 1.0))
            miss_rates.append(misses / n)
        if realized:
            out["stacks"][str(n)] = {
                "n_stacks": int(len(realized)),
                "mean_realized_net": float(np.mean(realized)),
                "mean_ev_independent": float(np.mean(ev_ind)),
                "mean_ev_copula": float(np.mean(ev_cop)),
                "mean_delta_ev_copula_minus_ind": float(np.mean(np.array(ev_cop) - np.array(ev_ind))),
                "frac_ev_copula_pos": float(np.mean(np.array(ev_cop) > 0)),
                "mean_miss_rate": float(np.mean(miss_rates)),
            }
    if out["stacks"]:
        out["summary"] = {
            "n_legs_pool": int(len(pool)),
            "n_stack_sizes": int(len(out["stacks"])),
            "mean_realized_net_all": float(np.mean([v["mean_realized_net"] for v in out["stacks"].values()])),
            "mean_ev_ind_all": float(np.mean([v["mean_ev_independent"] for v in out["stacks"].values()])),
            "mean_ev_cop_all": float(np.mean([v["mean_ev_copula"] for v in out["stacks"].values()])),
            "mean_delta_ev_all": float(np.mean([v["mean_delta_ev_copula_minus_ind"] for v in out["stacks"].values()])),
        }
    log(f"Dabble hedge stacks: pool={len(pool):,}, sizes={list(out['stacks'].keys())}")
    return out


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------
def main_core():
    box_hist = load_box_hist()
    box, played, hist_map, td_map = box_hist["box"], box_hist["played"], box_hist["HIST"], box_hist["TD"]

    emp_corr = empirical_pair_corr(box_hist)
    hist_legs, hist_audit = load_hist_legs(hist_map, td_map)
    f3_legs, f3_cov = load_f3_legs(hist_map, td_map, box)

    # Build pair frames
    hist_frames = {
        "CANN_TOP_YN": build_pairs(hist_legs, "no", "CANN", "CANN_TOP"),
        "CANN_TOP_YY": build_pairs(hist_legs, "yes", "CANN", "CANN_TOP"),
        "CANN_ALL_YN": build_pairs(hist_legs, "no", "CANN", "CANN_ALL"),
        "CANN_ALL_YY": build_pairs(hist_legs, "yes", "CANN", "CANN_ALL"),
        "LONG_GUARD_YY": build_pairs(hist_legs, "yes", "LONG", "LONG_GUARD"),
    }
    f3_frames = {
        "CANN_TOP_YN": build_pairs(f3_legs, "no", "CANN", "CANN_TOP"),
        "CANN_TOP_YY": build_pairs(f3_legs, "yes", "CANN", "CANN_TOP"),
        "CANN_ALL_YN": build_pairs(f3_legs, "no", "CANN", "CANN_ALL"),
        "CANN_ALL_YY": build_pairs(f3_legs, "yes", "CANN", "CANN_ALL"),
        "LONG_GUARD_YY": build_pairs(f3_legs, "yes", "LONG", "LONG_GUARD"),
    }
    hist_audit["pair_counts"] = {k: int(len(v)) for k, v in hist_frames.items()}
    f3_cov["f3_pair_counts"] = {k: int(len(v)) for k, v in f3_frames.items()}
    f3_cov["pair_dates"] = int(f3_frames["CANN_TOP_YN"]["date"].nunique()) if len(f3_frames["CANN_TOP_YN"]) else 0
    log(f"Hist pairs: {hist_audit['pair_counts']}")
    log(f"F3 pairs: {f3_cov['f3_pair_counts']}, pair_dates={f3_cov['pair_dates']}")

    # Empirical pair lift diagnostics (joint hit vs B1 product) on historical and F3
    def pair_lift(df):
        if len(df) == 0:
            return {"n": 0}
        y = df["y"].to_numpy(float); p = df["p_B1"].to_numpy(float)
        return {"n": int(len(df)), "joint_hit": float(y.mean()), "mean_B1": float(p.mean()),
                "lift": float(y.mean() / p.mean()) if p.mean() > 0 else None,
                "hit_A": float(df["yA"].mean()), "hit_B": float(df["yB"].mean())}
    pair_lift_summary = {k: pair_lift(v) for k, v in hist_frames.items()}
    pair_lift_summary.update({"F3_" + k: pair_lift(v) for k, v in f3_frames.items()})

    formal = []
    hist_folds = {}
    fold_models = {}
    fold_cuts = {}

    for fold in FOLDS:
        fn, tr_s, te_s = fold["name"], fold["train"], fold["test"]
        tr_legs = hist_legs[hist_legs["season"].isin(tr_s)].copy()
        te_legs = hist_legs[hist_legs["season"] == te_s].copy()
        ov = len(set(tr_legs["gid"]) & set(te_legs["gid"]))
        assert ov == 0, f"{fn} gid overlap {ov}"
        cuts = compute_cuts(tr_legs)
        fold_cuts[fn] = cuts
        # single-leg models per role
        single_models = {}
        for role, share in ROLE_SHARE.items():
            tr_r = prep_single_role(tr_legs, role, share)
            Xtr = tr_r[single_feats_for_role(role)]
            if len(tr_r) >= 50:
                single_models[role] = fit_resid_single(tr_r, single_feats_for_role(role))
        # pair models by frame key
        pair_models_fold = {}
        frame_fit_specs = {
            "CANN_TOP_YN": (CANN_FEATS, CANN_LOGIT_FEATS),
            "CANN_TOP_YY": (CANN_FEATS, CANN_LOGIT_FEATS),
            "CANN_ALL_YN": (CANN_FEATS, CANN_LOGIT_FEATS),
            "CANN_ALL_YY": (CANN_FEATS, CANN_LOGIT_FEATS),
            "LONG_GUARD_YY": (LONG_FEATS, LONG_LOGIT_FEATS),
        }
        for key, (cfeats, lfeats) in frame_fit_specs.items():
            tr_p = hist_frames[key][hist_frames[key]["season"].isin(tr_s)].copy()
            if len(tr_p) < MIN_CELL_N:
                pair_models_fold[key] = None
                continue
            mdls = {}
            for tag, fam in FAMILIES:
                mdls["BOX_" + tag] = fit_copula(tr_p, cfeats, family=fam)
            mdls["STATIC_GAUSSIAN"] = fit_copula(tr_p, [], family="gaussian", static=True)
            mdls["RESID_LOGIT"] = fit_resid_pair(tr_p, lfeats)
            pair_models_fold[key] = mdls
        fold_models[fn] = {"single": single_models, "pair": pair_models_fold}

        fold_out = {"train_seasons": tr_s, "test_season": te_s, "gid_overlap": int(ov),
                    "cuts": cuts, "single_cells": {}, "pair_cells": {}}
        # Evaluate single-leg test cells
        te_legs = te_legs.copy()
        te_legs["p_RESID_LOGIT"] = np.nan
        for role, share in ROLE_SHARE.items():
            mask = te_legs["posg"] == role
            if mask.any() and role in single_models:
                sub_r = te_legs.loc[mask].copy()
                sub_r["opp_miss3_x_role"] = pd.to_numeric(sub_r["opp_miss3_rate"], errors="coerce") * pd.to_numeric(sub_r[share], errors="coerce")
                te_legs.loc[mask, "p_RESID_LOGIT"] = predict_resid_single(single_models[role], sub_r)
        te_legs["p_RESID_LOGIT"] = pd.to_numeric(te_legs["p_RESID_LOGIT"], errors="coerce").fillna(te_legs["p_mkt_yes"])
        te_legs["p_B1"] = te_legs["p_mkt_yes"]
        # keep single legs in their role cells; also write pair frames with predictions
        single_preds = {m: te_legs["p_RESID_LOGIT"].to_numpy(float) for m in SINGLE_MODELS}
        masks = single_cell_masks(te_legs, cuts)
        for cell in SINGLE_CELLS:
            mk = masks[cell]
            if int(mk.sum()) < MIN_CELL_N:
                fold_out["single_cells"][cell] = {"n": int(mk.sum()), "insufficient": True}
                continue
            sub = te_legs.loc[mk].reset_index(drop=True)
            psub = {m: single_preds[m][mk.to_numpy()] for m in SINGLE_MODELS}
            ev = eval_model_preds(sub, psub, seed=SEED + 1000 + len(fold_out["single_cells"]), is_pair=False)
            add_prob_formal(formal, ev, fn, cell, "HIST_SINGLE", SINGLE_MODELS)
            fold_out["single_cells"][cell] = ev
        # Evaluate pair test cells
        for key, (cfeats, lfeats) in frame_fit_specs.items():
            te_p = hist_frames[key][hist_frames[key]["season"] == te_s].copy()
            mdls = pair_models_fold.get(key)
            if len(te_p) == 0 or mdls is None:
                fold_out["pair_cells"][key] = {"n": 0, "insufficient": True}
                continue
            preds = {}
            for m in ["BOX_GAUSSIAN", "BOX_STUDENTT", "STATIC_GAUSSIAN"]:
                preds[m] = predict_copula(mdls[m], te_p)[0]
            preds["RESID_LOGIT"] = predict_resid_pair(mdls["RESID_LOGIT"], te_p)
            run_masks = pair_cell_masks(te_p, cuts, key)
            cell_evs = {}
            for cell, mk in run_masks.items():
                if int(mk.sum()) < MIN_CELL_N:
                    cell_evs[cell] = {"n": int(mk.sum()), "insufficient": True}
                    continue
                sub = te_p.loc[mk].reset_index(drop=True)
                psub = {m: np.asarray(preds[m])[mk.to_numpy()] for m in preds}
                ev = eval_model_preds(sub, psub, seed=SEED + 2000 + len(cell_evs), is_pair=True)
                add_prob_formal(formal, ev, fn, cell, "HIST_PAIR", MODEL_NAMES)
                cell_evs[cell] = ev
            fold_out["pair_cells"][key] = cell_evs
        hist_folds[fn] = fold_out
        log(f"Fold {fn}: train_legs={len(tr_legs):,}, test_legs={len(te_legs):,}, cuts={cuts}")

    # Full-train models for F3
    cuts_full = compute_cuts(hist_legs)
    full_single = {}
    for role, share in ROLE_SHARE.items():
        tr_r = prep_single_role(hist_legs, role, share)
        if len(tr_r) >= 50:
            full_single[role] = fit_resid_single(tr_r, single_feats_for_role(role))
    full_pair = {}
    frame_fit_specs = {
        "CANN_TOP_YN": (CANN_FEATS, CANN_LOGIT_FEATS),
        "CANN_TOP_YY": (CANN_FEATS, CANN_LOGIT_FEATS),
        "CANN_ALL_YN": (CANN_FEATS, CANN_LOGIT_FEATS),
        "CANN_ALL_YY": (CANN_FEATS, CANN_LOGIT_FEATS),
        "LONG_GUARD_YY": (LONG_FEATS, LONG_LOGIT_FEATS),
    }
    for key, (cfeats, lfeats) in frame_fit_specs.items():
        tr_p = hist_frames[key]
        if len(tr_p) < MIN_CELL_N:
            full_pair[key] = None
            continue
        mdls = {}
        for tag, fam in FAMILIES:
            mdls["BOX_" + tag] = fit_copula(tr_p, cfeats, family=fam)
        mdls["STATIC_GAUSSIAN"] = fit_copula(tr_p, [], family="gaussian", static=True)
        mdls["RESID_LOGIT"] = fit_resid_pair(tr_p, lfeats)
        full_pair[key] = mdls
    models_full = {"single": full_single, "pair_models": full_pair}

    # F3 evaluation
    f3_out = {"cuts": cuts_full, "single_cells": {}, "pair_cells": {}}
    f3_legs = f3_legs.copy()
    f3_legs["p_RESID_LOGIT"] = np.nan
    for role, share in ROLE_SHARE.items():
        mask = f3_legs["posg"] == role
        if mask.any() and role in full_single:
            sub_r = f3_legs.loc[mask].copy()
            sub_r["opp_miss3_x_role"] = pd.to_numeric(sub_r["opp_miss3_rate"], errors="coerce") * pd.to_numeric(sub_r[share], errors="coerce")
            f3_legs.loc[mask, "p_RESID_LOGIT"] = predict_resid_single(full_single[role], sub_r)
    f3_legs["p_RESID_LOGIT"] = pd.to_numeric(f3_legs["p_RESID_LOGIT"], errors="coerce").fillna(f3_legs["p_mkt_yes"])
    f3_legs["p_B1"] = f3_legs["p_mkt_yes"]
    f3_single_primary_df = None
    f3_primary_p_model = None
    # F3 single cells
    masks = single_cell_masks(f3_legs, cuts_full)
    for cell in SINGLE_CELLS:
        mk = masks[cell]
        if int(mk.sum()) < MIN_CELL_N:
            f3_out["single_cells"][cell] = {"n": int(mk.sum()), "insufficient": True}
            continue
        sub = f3_legs.loc[mk].reset_index(drop=True)
        p_mod = sub["p_RESID_LOGIT"].to_numpy(float)
        p_mkt = sub["p_B1"].to_numpy(float)
        ev = boot_two_metrics(sub["y_yes"].to_numpy(float), p_mod, p_mkt,
                              sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                              seed=SEED + 5000 + len(f3_out["single_cells"]), B=B_BOOT)
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                 "n_dates": int(sub["date"].nunique()), "hit_rate": float(sub["y_yes"].mean()),
                 "mean_p_B1": float(p_mkt.mean()), "prob_vs_B1_mid": ev}
        for metric in ["d_brier", "d_ll"]:
            formal.append({
                "id": f"F3|{cell}|RESID_LOGIT|{metric}", "family": "F3_SINGLE_PROB",
                "fold": "F3", "cell": cell, "model": "RESID_LOGIT", "metric": metric,
                "n": int(ev["n"]), "delta": ev[metric], "ci_gid": ev["ci_gid"][metric],
                "ci_date": ev["ci_date"][metric], "p_raw": ev["p_cons"][metric],
                "n_dates": int(sub["date"].nunique()),
            })
        # taker ROI arms
        ask = sub["ask_yes"].to_numpy(float)
        fee = taker_fee(ask)
        cost = ask + fee
        prof = sub["y_yes"].to_numpy(float) - cost
        st_all = add_roi_formal(formal, "F3", cell, "RESID_LOGIT", "PURE_YES", sub, prof, cost,
                                seed=SEED + 5100 + len(f3_out["single_cells"]), family="F3_SINGLE_ROI")
        edge = p_mod > cost
        if int(edge.sum()) >= MIN_ROI_N:
            sub_e = sub.loc[edge].reset_index(drop=True)
            st_edge = add_roi_formal(formal, "F3", cell, "RESID_LOGIT", "MODEL_EDGE", sub_e,
                                     prof[edge], cost[edge], seed=SEED + 5200 + len(f3_out["single_cells"]),
                                     family="F3_SINGLE_ROI")
        else:
            st_edge = {"n": int(edge.sum()), "insufficient": True}
        c_out["ROI_PURE_YES"] = st_all
        c_out["ROI_MODEL_EDGE"] = st_edge
        f3_out["single_cells"][cell] = c_out
        if f3_single_primary_df is None or len(sub) > len(f3_single_primary_df):
            f3_single_primary_df = sub.copy()
            f3_primary_p_model = p_mod.copy()
    # F3 pair cells
    f3_pair_frames_pred = {}
    for key, (cfeats, lfeats) in frame_fit_specs.items():
        te_p = f3_frames[key].copy()
        mdls = full_pair.get(key)
        if len(te_p) == 0 or mdls is None:
            f3_out["pair_cells"][key] = {"n": 0, "insufficient": True}
            continue
        preds = {}
        for m in ["BOX_GAUSSIAN", "BOX_STUDENTT", "STATIC_GAUSSIAN"]:
            preds[m] = predict_copula(mdls[m], te_p)[0]
        preds["RESID_LOGIT"] = predict_resid_pair(mdls["RESID_LOGIT"], te_p)
        f3_pair_frames_pred[key] = (te_p, preds)
        run_masks = pair_cell_masks(te_p, cuts_full, key)
        cell_out = {}
        for cell, mk in run_masks.items():
            if int(mk.sum()) < MIN_CELL_N:
                cell_out[cell] = {"n": int(mk.sum()), "insufficient": True}
                continue
            sub = te_p.loc[mk].reset_index(drop=True)
            p_model = np.asarray(preds["BOX_GAUSSIAN"])[mk.to_numpy()]
            pB1 = sub["p_B1"].to_numpy(float)
            ev = boot_two_metrics(sub["y"].to_numpy(float), p_model, pB1,
                                  sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 6000 + len(cell_out), B=B_BOOT)
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()), "joint_hit": float(sub["y"].mean()),
                     "mean_p_B1": float(pB1.mean()), "prob_vs_B1_mid": ev}
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"F3|{cell}|BOX_GAUSSIAN|{metric}", "family": "F3_PAIR_PROB",
                    "fold": "F3", "cell": cell, "model": "BOX_GAUSSIAN", "metric": metric,
                    "n": int(ev["n"]), "delta": ev[metric], "ci_gid": ev["ci_gid"][metric],
                    "ci_date": ev["ci_date"][metric], "p_raw": ev["p_cons"][metric],
                    "n_dates": int(sub["date"].nunique()),
                })
            askA = pd.to_numeric(sub["askA"], errors="coerce").to_numpy(float)
            askB = pd.to_numeric(sub["askB"], errors="coerce").to_numpy(float)
            ask_combo = np.clip(askA * askB * RFQ_CUT, 0.01, 0.98)
            cost_combo = ask_combo + taker_fee(ask_combo)
            profit = sub["y"].to_numpy(float) - cost_combo
            st_all = add_roi_formal(formal, "F3", cell, "BOX_GAUSSIAN", "RFQ_ALL", sub, profit, cost_combo,
                                    seed=SEED + 6100 + len(cell_out), family="F3_PAIR_ROI")
            edge = p_model > cost_combo
            if int(edge.sum()) >= MIN_ROI_N:
                sub_e = sub.loc[edge].reset_index(drop=True)
                st_edge = add_roi_formal(formal, "F3", cell, "BOX_GAUSSIAN", "RFQ_MODEL_EDGE", sub_e,
                                         profit[edge], cost_combo[edge],
                                         seed=SEED + 6200 + len(cell_out), family="F3_PAIR_ROI")
            else:
                st_edge = {"n": int(edge.sum()), "insufficient": True}
            # uncoupled single-leg stack W2
            costA = askA + taker_fee(askA); costB = askB + taker_fee(askB)
            cost_w2 = costA + costB
            payoff_w2 = sub["yA"].to_numpy(float) + sub["yB"].to_numpy(float)
            profit_w2 = payoff_w2 - cost_w2
            st_w2 = add_roi_formal(formal, "F3", cell, "BOX_GAUSSIAN", "W2_STACK_ALL",
                                   sub, profit_w2, cost_w2,
                                   seed=SEED + 6300 + len(cell_out), family="F3_PAIR_ROI")
            c_out["ROI_RFQ_ALL"] = st_all
            c_out["ROI_RFQ_MODEL_EDGE"] = st_edge
            c_out["ROI_W2_STACK_ALL"] = st_w2
            # pre-cut diagnostic
            ask_raw = np.clip(askA * askB, 0.01, 0.98)
            cost_raw = ask_raw + taker_fee(ask_raw)
            c_out["roi_rfq_precut"] = float(np.sum(sub["y"].to_numpy(float) - cost_raw) / np.sum(cost_raw)) if len(sub) else None
            cell_out[cell] = c_out
        f3_out["pair_cells"][key] = cell_out

    # maker shadow sim
    f3_legs_for_shadow = f3_legs.copy()
    shadow = run_shadow_maker(f3_legs_for_shadow, {k: v[0] for k, v in f3_pair_frames_pred.items()}, cuts_full)
    maker_formal = shadow.pop("formal", [])
    formal.extend(maker_formal)

    # Dabble hedge stacks
    dabble = run_dabble_stacks(f3_legs, {k: v[0] for k, v in f3_pair_frames_pred.items()}, models_full)

    # multiplicity
    pvals = [r.get("p_raw") for r in formal]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)

    # Gates
    cov_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    by_key = {}
    for r in formal:
        by_key[(r.get("fold"), r.get("cell"), r.get("model"), r.get("metric"), r.get("arm", ""))] = r

    def prob_pass(fold, cell, model, metric):
        r = by_key.get((fold, cell, model, metric, ""))
        if r is None or r.get("n", 0) < MIN_CELL_N:
            return False
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    cg[1] is not None and cg[1] < 0 and cd[1] is not None and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    f3_roi_pass_cells = {}
    for r in formal:
        if r.get("fold") != "F3" or r.get("metric") != "roi":
            continue
        cell = r.get("cell"); arm = r.get("arm")
        if r.get("n", 0) < MIN_ROI_N or r.get("n_dates", 0) < 15:
            continue
        cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
        ok = bool(r.get("delta") is not None and r["delta"] > 0 and
                  cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0 and
                  r.get("q_bh") is not None and r["q_bh"] <= 0.05)
        if ok:
            f3_roi_pass_cells.setdefault(cell, []).append(arm)
    maker_pass_cells = {}
    maker_as_pass_cells = {}
    shadow_dates_n = len(shadow.get("shadow_dates", []))
    for r in formal:
        if r.get("family") == "MAKER_ROI":
            cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
            if (r.get("n", 0) >= MIN_ROI_N and r.get("delta") is not None and r["delta"] > 0 and
                    cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and shadow_dates_n >= 15):
                maker_pass_cells.setdefault(r.get("cell"), []).append(r.get("arm"))
        if r.get("family") == "MAKER_AS":
            cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
            if (r.get("n", 0) >= MIN_ROI_N and r.get("delta") is not None and r["delta"] > 0 and
                    cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                maker_as_pass_cells.setdefault(r.get("cell"), []).append(r.get("arm"))

    hist_cells_all = list(SINGLE_CELLS) + HIST_CANN_TOP_CELLS + HIST_CANN_ALL_CELLS + HIST_LONG_GUARD_CELLS
    model_choices = {"HIST_SINGLE": SINGLE_MODELS, "HIST_PAIR": MODEL_NAMES}
    deploy_cells, edge_cells, gate_detail = [], [], {}
    for cell in hist_cells_all:
        ok_hist = []
        for fam, mdls in model_choices.items():
            for m in mdls:
                if (prob_pass("F1", cell, m, "d_brier") and prob_pass("F1", cell, m, "d_ll") and
                        prob_pass("F2", cell, m, "d_brier") and prob_pass("F2", cell, m, "d_ll")):
                    ok_hist.append(m)
        ok_f3 = bool(f3_roi_pass_cells.get(cell))
        if ok_hist:
            deploy_cells.append({"cell": cell, "models": ok_hist})
        if ok_hist and ok_f3:
            edge_cells.append({"cell": cell, "models": ok_hist, "arms": f3_roi_pass_cells[cell]})
        gate_detail[cell] = {"hist_prob_models": ok_hist, "f3_roi_arms": f3_roi_pass_cells.get(cell, [])}
    # maker mapping: allow maker pass to count if any hist cell prob pass (hypothesis-level)
    any_hist_pass = bool(deploy_cells)
    maker_15d_pass = bool(maker_pass_cells) and shadow_dates_n >= 15
    as_reduction_pass = bool(maker_as_pass_cells)
    EDGE = bool(cov_gate and any_hist_pass and (bool(f3_roi_pass_cells) or maker_15d_pass))
    DEPLOYABLE_FIX = bool(any_hist_pass or as_reduction_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "coverage_gate": cov_gate,
        "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "f3_roi_pass_cells": f3_roi_pass_cells,
        "maker_pass_cells": maker_pass_cells, "maker_as_pass_cells": maker_as_pass_cells,
        "as_reduction_pass": as_reduction_pass,
        "shadow_n_dates": shadow_dates_n,
        "n_formal_tests": len(formal),
        "bh_le_005": int(sum(1 for r in formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if (r.get("q_holm") or 1) <= 0.05)),
        "detail": {"hist_prob_pass_models_min": MIN_CELL_N,
                   "f3_roi_requires": "n>=20, n_dates>=15, ROI>0, both gid/date 95% CI>0, BH q<=0.05",
                   "maker_requires": "n_fill>=20, ROI_fill>0, both CI>0, BH q<=0.05, shadow dates>=15",
                   "verdict_rule": "EDGE = hist F1&F2 d_brier & d_ll < 0 (both clusters CI<0, BH<=0.05) AND F3 real-ask taker ROI or maker ROI pass; DEPLOYABLE FIX = hist pass OR fill-conditional |Delta_AS| reduction pass (both clusters CI>0, BH<=0.05)."},
    }
    log(f"Formal={len(formal)}, BH<=0.05={gates['bh_le_005']}, Holm<=0.05={gates['holm_le_005']}, "
        f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX}")

    # Frozen evaluator primary F3 panel
    primary_df, primary_p, primary_label = None, None, None
    # prefer largest F3 pair cell with >=50 rows else single primary panel
    cand = f3_pair_frames_pred.get("CANN_TOP_YN")
    if cand is not None and len(cand[0]) >= 50:
        primary_df = cand[0].copy()
        primary_p = np.asarray(cand[1]["BOX_GAUSSIAN"])
        primary_label = "F3_CANN_TOP_YN_BOX_GAUSSIAN"
    elif f3_single_primary_df is not None and len(f3_single_primary_df) >= 50:
        primary_df = f3_single_primary_df.copy()
        primary_p = f3_primary_p_model
        primary_label = "F3_SINGLE_REB_RESID_LOGIT"
    fe, blind = run_frozen_eval(primary_df, primary_p, primary_label)

    results = {
        "study": STUDY,
        "title": "NBA Teammate Rebound Cannibalization (Center vs PF/G) & High-3PA Long-Rebound Guard Correlation Copula for Combos & Stacks",
        "generated_at": datetime.now(ET).isoformat(timespec="seconds"),
        "seed": SEED, "bootstrap_B": B_BOOT, "fast": bool(FAST),
        "verdict": verdict, "gates": gates,
        "coverage": f3_cov, "historical_audit": hist_audit,
        "cuts_full": cuts_full, "fold_cuts": fold_cuts,
        "empirical_pair_correlation": emp_corr,
        "pair_lift_diagnostics": pair_lift_summary,
        "historical_folds": hist_folds, "f3": f3_out,
        "shadow_maker": shadow, "dabble": dabble,
        "formal_tests": formal,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "primary_f3_panel": primary_label,
        "config": {"rfq_cut_lt25": RFQ_CUT, "spread_max": SPREAD_MAX, "taker_fee": TAKER,
                   "maker_fee": MAKER, "combo_maker_fee": COMBO_MAKER, "min_cell_n": MIN_CELL_N,
                   "min_roi_n": MIN_ROI_N, "df_t": DF_T,
                   "cann_feats": CANN_FEATS, "long_feats": LONG_FEATS,
                   "cann_logit_feats": CANN_LOGIT_FEATS, "long_logit_feats": LONG_LOGIT_FEATS},
        "limitations": [
            "F1/F2 are probability-only OOS on real-vig consensus_main NBA main-line REB legs; F3 is Dec-2026 real Kalshi KXNBAREB main lines (real asks, spread<=0.05, exact ceil fees, DNP excluded).",
            "Historical consensus_main lines are one main line per player/game; pair joint outcomes use teammate legs in the same game/team.",
            "RFQ combo pricing uses the SLQ-028/FBQ-404 empirical <25x median cost multiplier 1.0854 on askA*askB plus exact ceil taker fee; per-pair RFQ quotes are not available in the multi-date F3 quote log.",
            "Dabble Hedge stack EV is a compact diagnostic over sampled F3 REB legs with payout tables from data/dabble_payouts.json, not a tradeable gate.",
            "Shadow maker cache covers 10 ET dates (<15), so maker fill-conditional ROI/AS results are diagnostic only.",
        ],
        "guardrails": [
            "zero translated_main_fair rows used; real-vig consensus_main only for F1/F2",
            "F3 real Kalshi bids/asks only; spread<=0.05; exact ceil taker fees; DNP excluded",
            "ET slate_date joins everywhere; Nov 28-29 excluded; full Dec-2026 F3 coverage gate",
            "maker simulation uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L at bid and bid+1c)",
            "no SQLite opened; no live wiring/API/secrets/bets/git commit/push; temp prediction dumps deleted",
        ],
        "artifacts": {"script": f"{STEM}.py", "report": f"{STEM}.md", "metrics": f"{STEM}.json",
                      "master_findings": "MASTER_FINDINGS.md"},
    }
    return results


def write_report(res):
    cov = res["coverage"]; ha = res["historical_audit"]; g = res["gates"]
    L = []; A = L.append
    A("# FBQ-579: NBA Teammate Rebound Cannibalization (Center vs PF/G) & High-3PA Long-Rebound Guard Correlation Copula for Combos & Stacks")
    A("")
    A(f"- **Verdict:** `{res['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['coverage_gate']}")
    A(f"- **Gates:** formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, "
      f"hist prob-pass cells={len(g['deploy_cells'])}, F3 ROI pass cells={list(g['f3_roi_pass_cells'].keys())}, "
      f"maker pass cells={list(g['maker_pass_cells'].keys())}, |Delta_AS| reduction pass={g['as_reduction_pass']}; B={res['bootstrap_B']} gid/ET-date clustered bootstrap.")
    A("")
    A("## 1. Hypothesis & Guardrails")
    A("- Test the unpriced second-order structure branching FBQ-552 & FBQ-549: (a) negative teammate rebound cannibalization in bounded team DREB pools (Center REB YES x PF/G REB NO), and (b) positive high-3PA missed-shot -> guard long-rebound correlation (guard REB YES pairs + single-leg guard REB residual).")
    A("- Benchmark strictly against B1_market_close: historical F1/F2 real-vig `consensus_main` marginals (product for pairs) and F3 real Kalshi `KXNBAREB` quotes (mid-implied B1 product / single mid); zero `translated_main_fair`.")
    A("- CoS-064: ET slate_date joins (UTC->America/New_York), full Dec-2026 F3 coverage gate, real Kalshi asks spread<=0.05, exact ceil taker fees, DNP excluded, Nov 28-29 excluded; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; no SQLite opened.")
    A("")
    A("## 2. Data & Fixed Split")
    A(f"- Historical real-vig `consensus_main` audit: total fs_parlay rows={ha['total_rows']:,}; NBA rows={ha['nba_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; "
      f"consensus_main rows={ha['nba_consensus_main_rows']:,}; featured REB YES legs={ha['legs_featured']:,}; base join match={fmt(ha['base_join_match_rate'],4)}; line match={fmt(ha['line_match_rate'],4)}; fair==ask rate={fmt(ha['consensus_main_fair_eq_ask_rate'],6)}.")
    A(f"- Historical pair frame counts: {ha['pair_counts']}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAREB): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; "
      f"settled Dec ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA REB tickers={cov['nba_reb_tickers_dec']:,} across {cov['nba_reb_dates_dec']} ET dates; "
      f"T-60 entry sides={cov['entry_ticker_sides']:,}; main-line tickers={cov['main_line_tickers']:,}; kept legs={cov['f3_reb_legs']:,} over {cov['f3_legs_dates']} ET dates / {cov['f3_legs_games']} games; DNP excluded={cov['main_line_dnp_excluded']}, unmatched={cov['main_line_unmatched_box']}.")
    A(f"- F3 pair frame counts: {cov['f3_pair_counts']}, pair dates={cov['pair_dates']}; forward-leg coverage: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,}/{cov['forward_dec_all_dates']} ET dates, NBA={cov['forward_dec_nba_legs']:,}/{cov['forward_dec_nba_dates']} dates; multi-date gate={cov['multi_date_gate_15plus']}.")
    A(f"- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit full-hist models; zero gid overlap asserted; Nov 28-29 excluded.")
    A("")
    A("## 3. Empirical Teammate Rebound Correlation Matrix (Box Score)")
    A("| era | test | n | corr | CI_gid |")
    A("|---|---|---:|---:|---|")
    for era, ev in res["empirical_pair_correlation"].get("eras", {}).items():
        for nm, st in ev.get("tests", {}).items():
            keep = (nm.endswith("_ALL") and ("opp_prior_tpa_rate" in nm)) or (nm.endswith("_HIGH") or nm.endswith("_LOW"))
            if keep:
                A(f"| {era} | {nm} | {st['n']} | {fmt(st['corr'],4)} | [{fmt(st['ci95'][0],4)}, {fmt(st['ci95'][1],4)}] |")
    A("")
    A("Conditional high/low tercile cuts are listed in JSON `empirical_pair_correlation.eras.*.tests`.")
    A("")
    A("## 4. Historical OOS F1/F2 vs B1_market_close (real-vig consensus_main)")
    A("### 4.1 Teammate Pair Joint Probability (primary copula / residual logit)")
    A("| fold | cell | model | n | hit | B1 Brier | model Brier | dBrier | CI_gid | CI_date | dLL | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    rows = []
    for fn, fv in res["historical_folds"].items():
        for key, cells in fv.get("pair_cells", {}).items():
            if not isinstance(cells, dict):
                continue
            if "n" in cells and "models" not in cells and not any(isinstance(v, dict) and "models" in v for v in cells.values()):
                continue
            for cell, ev in cells.items():
                if not isinstance(ev, dict) or "models" not in ev:
                    continue
                for m in ["BOX_GAUSSIAN", "BOX_STUDENTT", "RESID_LOGIT"]:
                    st = ev["models"].get(m)
                    if st is None:
                        continue
                    q = None
                    for r in res["formal_tests"]:
                        if r.get("fold") == fn and r.get("cell") == cell and r.get("model") == m and r.get("metric") == "d_brier":
                            q = r.get("q_bh"); break
                    rows.append((fn, cell, m, st["n"], st["hit_rate"], st["brier_market"], st["brier_model"],
                                 st["d_brier"], st["ci_gid"]["d_brier"], st["ci_date"]["d_brier"], st["d_ll"], q))
    for r in rows[:80]:
        A(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {fmt(r[4],3)} | {fmt(r[5],4)} | {fmt(r[6],4)} | {fmt(r[7],5)} | "
          f"[{fmt(r[8][0],5)}, {fmt(r[8][1],5)}] | [{fmt(r[9][0],5)}, {fmt(r[9][1],5)}] | {fmt(r[10],5)} | {fmt(r[11],4)} |")
    A("")
    A("### 4.2 Single-Leg REB YES Residual Models (guard/center/wing cells)")
    A("| fold | cell | model | n | hit | B1 Brier | model Brier | dBrier | CI_gid | CI_date | dLL | q_BH |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for fn, fv in res["historical_folds"].items():
        for cell, ev in fv.get("single_cells", {}).items():
            if not isinstance(ev, dict) or "models" not in ev:
                continue
            st = ev["models"].get("RESID_LOGIT")
            if st is None:
                continue
            q = None
            for r in res["formal_tests"]:
                if r.get("fold") == fn and r.get("cell") == cell and r.get("model") == "RESID_LOGIT" and r.get("metric") == "d_brier":
                    q = r.get("q_bh"); break
            A(f"| {fn} | {cell} | RESID_LOGIT | {st['n']} | {fmt(st['hit_rate'],3)} | {fmt(st['brier_market'],4)} | "
              f"{fmt(st['brier_model'],4)} | {fmt(st['d_brier'],5)} | [{fmt(st['ci_gid']['d_brier'][0],5)}, {fmt(st['ci_gid']['d_brier'][1],5)}] | "
              f"[{fmt(st['ci_date']['d_brier'][0],5)}, {fmt(st['ci_date']['d_brier'][1],5)}] | {fmt(st['d_ll'],5)} | {fmt(q,4)} |")
    A("")
    A("### 4.3 Pair Joint-Hit Lift Diagnostics (joint hit / product of market marginals)")
    A("| frame | n | joint hit | mean B1 | lift | hit A | hit B |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for k, v in res["pair_lift_diagnostics"].items():
        if v.get("n", 0):
            A(f"| {k} | {v['n']} | {fmt(v.get('joint_hit'),4)} | {fmt(v.get('mean_B1'),4)} | {fmt(v.get('lift'),4)} | {fmt(v.get('hit_A'),4)} | {fmt(v.get('hit_B'),4)} |")
    A("")
    A("## 5. F3 Dec-2026 Real Kalshi (KXNBAREB main lines, real asks)")
    A("### 5.1 Pair Cells: Joint Probability & RFQ / W2 Taker Arms")
    A("| cell | n | dates | joint hit | B1 Brier | model Brier | dBrier | RFQ_ALL ROI [CI_gid] [CI_date] | RFQ_EDGE n/ROI | W2_STACK ROI |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for key, cells in res["f3"].get("pair_cells", {}).items():
        if not isinstance(cells, dict):
            continue
        for cell, c in cells.items():
            if not isinstance(c, dict) or "prob_vs_B1_mid" not in c:
                continue
            ev = c["prob_vs_B1_mid"]
            ra = c.get("ROI_RFQ_ALL", {}); re = c.get("ROI_RFQ_MODEL_EDGE", {}); w2 = c.get("ROI_W2_STACK_ALL", {})
            A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['joint_hit'],4)} | {fmt(ev['brier_market'],4)} | {fmt(ev['brier_model'],4)} | "
              f"{fmt(ev['d_brier'],5)} | {pct(ra.get('roi'))} {pct_ci(ra.get('ci_gid'))} {pct_ci(ra.get('ci_date'))} | "
              f"{re.get('n',0)}/{pct(re.get('roi'))} | {pct(w2.get('roi'))} |")
    A("")
    A("### 5.2 Single-Leg REB YES Cells: Probability & Taker Arms")
    A("| cell | n | dates | hit | B1 Brier | model Brier | dBrier | PURE_YES ROI [CI_gid] [CI_date] | MODEL_EDGE n/ROI |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for cell, c in res["f3"].get("single_cells", {}).items():
        if not isinstance(c, dict) or "prob_vs_B1_mid" not in c:
            continue
        ev = c["prob_vs_B1_mid"]; ra = c.get("ROI_PURE_YES", {}); re = c.get("ROI_MODEL_EDGE", {})
        A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],4)} | {fmt(ev['brier_market'],4)} | {fmt(ev['brier_model'],4)} | "
          f"{fmt(ev['d_brier'],5)} | {pct(ra.get('roi'))} {pct_ci(ra.get('ci_gid'))} {pct_ci(ra.get('ci_date'))} | "
          f"{re.get('n',0)}/{pct(re.get('roi'))} |")
    A("")
    A("## 6. Maker Fill-Conditional Simulation & Adverse Selection (CoS-064 Guardrail 3)")
    sh = res["shadow_maker"]
    A(f"- Shadow cache rows={sh.get('shadow_cache_rows',0):,}, NBA KXNBAREB rows={sh.get('shadow_nba_rows',0):,}, ET dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates).")
    A("| cell | n | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill_bid | AS_diff_vs_all (point / CI_gid / CI_date) |")
    A("|---|---:|---:|---:|---:|---:|---:|---|")
    for cell, c in sh.get("cells", {}).items():
        if not isinstance(c, dict):
            continue
        for tag in ["bid"]:
            tv = c.get(tag)
            if not isinstance(tv, dict):
                continue
            pt = tv.get("point", {})
            ad = tv.get("as_diff_vs_all", {})
            A(f"| {cell} | {c.get('n',0)} | {pt.get('n_fill',0)} | {fmt(pt.get('fill_rate'),3)} | {fmt(pt.get('y_fill'),4)} | "
              f"{fmt(pt.get('adverse_vs_all'),4)} | {pct(pt.get('roi_fill_ceil'))} | {fmt(ad.get('point'),4)} {fmt_ci(ad.get('ci_gid'))} {fmt_ci(ad.get('ci_date'))} |")
    A("")
    A("## 7. Dabble Hedge Stack Diagnostic")
    db = res["dabble"]
    if db.get("stacks"):
        A("| stack size | n_stacks | realized net | EV independent | EV copula | delta EV (cop-ind) |")
        A("|---:|---:|---:|---:|---:|---:|")
        for n, v in db["stacks"].items():
            A(f"| {n} | {v['n_stacks']} | {fmt(v['mean_realized_net'],4)} | {fmt(v['mean_ev_independent'],4)} | {fmt(v['mean_ev_copula'],4)} | {fmt(v['mean_delta_ev_copula_minus_ind'],5)} |")
    else:
        A(f"- Dabble diagnostic unavailable: {db.get('error','no stacks')}")
    A("")
    A("## 8. Frozen Evaluator / Blind Recompute")
    A(f"- Primary F3 panel: {res.get('primary_f3_panel')}; frozen_evaluator={json.dumps(res.get('frozen_evaluator',{}), default=str)[:900]}")
    A(f"- blind_recompute result={(res.get('blind_recompute') or {}).get('result')} comparisons={(res.get('blind_recompute') or {}).get('comparisons')}")
    A("- Temp prediction files deleted after harness; only compact JSON/MD/script remain.")
    A("")
    A("## 9. Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics: `{STEM}.json`")
    A(f"- Report: `{STEM}.md`")
    A(f"- MASTER_FINDINGS: `MASTER_FINDINGS.md`")
    return "\n".join(L) + "\n"


def run_frozen_eval(df, p_model, label):
    fsum = {"preds_rows": 0, "variant": None, "panel": label}
    blind_summary = None
    try:
        if df is None or p_model is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy()
        ycol = "y" if "y" in z.columns else "y_yes"
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z[ycol], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        variant = "FBQ579_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ579_TEAMMATE_REB_CANNIBAL_LONG_REB",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def append_master(results):
    marker = "## FBQ-579 verified summary (2026-12-25)"
    cov = results["coverage"]; ha = results["historical_audit"]; g = results["gates"]
    sh = results["shadow_maker"]
    f3_pair_pass = list(g.get("f3_roi_pass_cells", {}).keys())
    summary = [
        f"1. **Verdict: {results['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); branching FBQ-552 & FBQ-549: NBA teammate rebound cannibalization (Center vs PF/G) & high-3PA missed-shot long-rebound guard correlation copula vs B1_market_close and real Kalshi asks; formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B={results['bootstrap_B']} gid/ET-date clustered.",
        f"2. **Data/coverage:** historical real-vig consensus_main REB YES legs={ha['legs_featured']:,} (banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}, fair==ask={fmt(ha['consensus_main_fair_eq_ask_rate'],6)}), pair frames={ha['pair_counts']}; F3 quote_time_log rows={cov['quote_total_rows']:,}, settled ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, KXNBAREB main legs={cov['f3_reb_legs']:,} over {cov['f3_legs_dates']} ET dates/{cov['f3_legs_games']} games, F3 pair frames={cov['f3_pair_counts']}; full F3 coverage gate={g['coverage_gate']}.",
        f"3. **F1/F2 OOS vs B1_market_close:** hist prob-pass cells={len(g['deploy_cells'])} ({g['deploy_cells'][:6]}); empirical C-W/G-G teammate rebound correlations and fold cells in JSON; zero hist cells beat B1 on BOTH F1 & F2 Brier AND log-loss with clustered CI/BH." if not g["deploy_cells"] else f"3. **F1/F2 OOS vs B1_market_close:** hist prob-pass cells={g['deploy_cells']}; empirical C-W/G-G teammate rebound correlations in JSON.",
        f"4. **F3 Dec-2026 real-ask combos/maker/Dabble:** F3 taker ROI pass cells={f3_pair_pass}; maker_fill_simulator.py on fbq404_work/shadow_sim.parquet rows={sh.get('shadow_cache_rows',0):,}, NBA KXNBAREB rows={sh.get('shadow_nba_rows',0):,}, shadow dates={len(sh.get('shadow_dates',[]))} (<15 diagnostic), |Delta_AS| reduction pass={g['as_reduction_pass']}; Dabble stack EV delta={fmt((results.get('dabble') or {}).get('summary',{}).get('mean_delta_ev_all'),5)}; RFQ cut {RFQ_CUT} + exact ceil taker fees.",
        f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; zero translated_main_fair/synthetic-ask rows; real-vig consensus_main / real Kalshi asks only; maker sim fill-conditional; frozen_evaluator+blind_recompute on F3 primary OOS panel (temp preds deleted); no SQLite opened, no live wiring/API/secrets/bets/git push.",
    ]
    txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
        block = "\n".join([marker] + summary)
        with open(MASTER, "w", encoding="utf-8") as fh:
            fh.write(prefix + "\n" + block + "\n")
    else:
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + "\n".join([marker] + summary) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log(f"start {STUDY} fast={FAST}")
    for pth in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
    results = main_core()
    safe = sanitize(results)
    txt_json = json.dumps(safe, indent=2, allow_nan=False)
    if re.search(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|-?INF|Infinity|-Infinity)(?![A-Za-z0-9_])", txt_json):
        raise SystemExit("non-finite token in JSON")
    OUT_JSON.write_text(txt_json + "\n", encoding="utf-8")
    OUT_MD.write_text(write_report(safe), encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")
    v = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2500:], flush=True)
    if v.returncode == 0 and not FAST:
        append_master(safe)
    elif FAST:
        log("FAST smoke run: MASTER append skipped")
    else:
        log("MASTER append SKIPPED because verifier failed")
    print(json.dumps({
        "verdict": safe["verdict"], "EDGE": safe["gates"]["EDGE"],
        "DEPLOYABLE_FIX": safe["gates"]["DEPLOYABLE_FIX"],
        "coverage_gate": safe["gates"]["coverage_gate"],
        "formal_tests": safe["gates"]["n_formal_tests"],
        "bh_le_005": safe["gates"]["bh_le_005"], "holm_le_005": safe["gates"]["holm_le_005"],
        "deploy_cells": safe["gates"]["deploy_cells"], "edge_cells": safe["gates"]["edge_cells"],
        "f3_roi_pass_cells": safe["gates"]["f3_roi_pass_cells"],
        "shadow_dates": safe["gates"]["shadow_n_dates"],
        "hist_pair_counts": safe["historical_audit"]["pair_counts"],
        "f3_pair_counts": safe["coverage"]["f3_pair_counts"],
        "f3_legs": safe["coverage"]["f3_reb_legs"],
        "verify_rc": v.returncode,
        "frozen_metrics": safe["frozen_evaluator"].get("metrics"),
        "blind_result": (safe["blind_recompute"] or {}).get("result"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
