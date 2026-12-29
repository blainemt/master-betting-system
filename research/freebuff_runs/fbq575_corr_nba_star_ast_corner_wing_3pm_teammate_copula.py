#!/usr/bin/env python3
"""FBQ-575: Branching FBQ-550 (r=0.551 PBP coupling):
NBA Star Drive-and-Kick AST YES x Corner-Wing 3PM YES Same-Game Teammate Copula
vs Kalshi RFQ Combo Tax & Dabble Stacks.

Research only. Read-only derived parquet/pickle + read-only DuckDB scan of
quote_time_log/results.jsonl + read-only raw box/summary JSON. No SQLite opened,
no bets, no live APIs, no secrets, no live wiring. Writes only under
research/freebuff_runs/. Temp prediction dumps are deleted after evaluation.

Design
------
Historical F1/F2 (real-vig `consensus_main` ONLY; translated_main_fair banned):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Pairs: same-game same-team Star AST YES leg x teammate (wing) 3PM YES leg,
  one leg per player/stat closest to prior mean; star = prior-10 rotation top
  usage; wing = role player (prior min>=12, usg<0.13, 3PA>=1.5/g, G/F).
  Marginals = real-vig fair; B1_market_close joint baseline = product of market
  marginals (independent). Copula families: Gaussian, Student-t (df=5), Clayton
  fit as residual dependence over fixed market marginals on the 4-cell joint
  likelihood; features are causal prior-only PBP pair assist-share weights
  (fallback box proxy for pre-PBP seasons) and opponent drop-coverage proxies.

F3 (Dec-2026 real Kalshi asks):
  quote_time_log (all snapshots) + results.jsonl; ET slate_date from
  game_start_utc -> America/New_York; nearest T-60m entry; pregame, ask_valid,
  spread<=0.05, 0<bid<ask<1, 0<minutes_to_tip; zero gid overlap; Nov 28-29
  excluded; DNP excluded via 2026-27 raw box files. Main-line KXNBAAST star x
  KXNBA3PT wing pairs. Combo RFQ cost = ask_ast*ask_tpm*empirical <25x RFQ cut
  (SLQ-028/FBQ-404 median cut 1.0854) + exact ceil taker fee. 2-leg primary,
  3-leg supplementary. Dabble Hedge 6-16 stack EV vs payout JSON.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L
  at bid and bid+1c), B=2000 game- and ET-date-clustered bootstrap,
  fill-conditional E[y | ask_crosses_bid_pretip] and adverse selection.

Bootstrap: B=2000 gid- and ET-date-clustered paired delta Brier/log-loss and
ROI CIs; BH and Holm across all formal tests. Frozen evaluator + blind
recompute on primary F3 OOS pair predictions; temp dumps deleted.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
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
from scipy.special import expit, logit
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-575"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
FAST = os.environ.get("FBQ575_FAST", "0") == "1"
STEM = "fbq575_corr_nba_star_ast_corner_wing_3pm_teammate_copula"
if FAST:
    STEM += "_smoke"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
BASE_PATH = HERE / "fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
DABBLE_JSON = ROOT / "data/dabble_payouts.json"
SLIM_SUMMARY_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUMMARY_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
TMP_PREDS = HERE / f"_{STUDY.replace('-', '')}_tmp_preds.csv"
TMP_CLAIM = HERE / f"_{STUDY.replace('-', '')}_tmp_claim.json"
TMP_EVAL = HERE / f"_{STUDY.replace('-', '')}_tmp_eval.json"

SEED = 5752026
B_BOOT = 100 if FAST else 2000
MAXITER = 50 if FAST else 140
DABBLE_NSTACK = 20 if FAST else 200
TAKER = 0.07
MAKER = 0.0175
COMBO_MAKER = 0.035
SPREAD_MAX = 0.05
MIN_CELL_N = 50
MIN_ROI_N = 20
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_LT25 = 1.0854  # SLQ-028/FBQ-404 empirical <25x median RFQ cost cut
THR_Q = 0.60
DF_T = 5.0

HIST_CELLS = [
    "ALL_PAIRS", "WING_PAIRS", "ALL_ASK_25_75", "WING_ASK_25_75",
    "ALL_ASK_35_70", "WING_ASK_35_70", "DROP_COV", "HIGH_COUPLING_BOX",
    "DROP_X_COUPLING",
]
F3_CELLS = HIST_CELLS + ["PBP_HIGH_COUPLING"]
PBP_CELLS = ["ALL_PAIRS", "WING_PAIRS", "PBP_HIGH_COUPLING"]

COUPLING_BOX_FEATS = [
    "pair_box_coupling", "drop_cov", "drop_x_coupling_box",
    "star_ast_rate", "star_ast_share", "star_usg",
    "wing_tpa_rate", "wing_tpm_rate", "wing_usg_share", "team_3pa_rate10",
]
PBP_FEATS = [
    "pair_pbp_ast_share10", "pair_pbp_ast3_share10", "wing_3pm_by_star_share10",
    "pair_pbp_ast_per_g10", "pair_pbp_n10", "opp_pbp_c3_share_allowed10",
    "pbp_drop_x_coupling", "star_ast_rate", "wing_tpa_rate", "drop_cov",
]
VARIANT = "FBQ575_PAIR_GAUSSIAN_BOX_PRIMARY_F3_OOS"
FAMILY = "FBQ575_NBA_STAR_AST_WING_3PM_COPULA"

# ------------------------------------------------------------------ import FBQ-550 infra
_spec = importlib.util.spec_from_file_location("f550", str(F550_PATH))
F550 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F550)
F550.STUDY = STUDY

norm_name = F550.norm_name
norm_team = F550.norm_team
pos_group = F550.pos_group
sigmoid = F550.sigmoid
fee_ceil = F550.fee_ceil
taker_fee = F550.taker_fee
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
parse_raw_boxes = F550.parse_raw_boxes
load_combined_box = F550.load_combined_box
build_features = F550.build_features
load_results_map = F550.load_results_map
PBP_DIST_RE = F550.PBP_DIST_RE
_map_slim = F550._map_slim
_map_raw = F550._map_raw


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _norm_series(s):
    return str(s or "").strip().upper()


# ------------------------------------------------------------------ PBP pair parse
def parse_pbp_pairs():
    """Parse NBA play-by-play for causal star->teammate assist weights.

    Returns (pair_counts DataFrame, team_counts DataFrame).
    """
    pair_counts = {}
    team_counts = {}
    gmeta = {}
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUMMARY_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUMMARY_GLOB))]
    n_ok = 0
    seen_gid = set()
    for p, kind in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            raw_date = str(d.get("date", ""))
            season = "2025-26"
            tmap = _map_slim(d)
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            season = "2026-27"
            tmap = _map_raw(d)
            plays = d.get("plays") or []
        if not gid or not tmap or not plays or gid in seen_gid:
            continue
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        if not date_et:
            continue
        seen_gid.add(gid)
        n_ok += 1
        gmeta[gid] = dict(date_et=date_et, season=season)
        for pl in plays:
            if kind == "slim":
                txt = str(pl.get("t", "")) + " " + str(pl.get("x", ""))
                tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                shooter = str(ath[0]) if ath else ""
                assister = str(ath[1]) if len(ath) > 1 else ""
            else:
                txt = str(pl.get("text", ""))
                tid = str((pl.get("team") or {}).get("id", ""))
                parts = pl.get("participants") or []
                shooter = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                assister = str(((parts[1] or {}).get("athlete") or {}).get("id", "")) if len(parts) > 1 else ""
            team = tmap.get(tid, "")
            if not team:
                continue
            low = txt.lower()
            is_ft = "free throw" in low
            is_3 = "three point" in low
            made = ("makes" in low) and ("misses" not in low)
            if is_3 and not is_ft:
                tc = team_counts.setdefault((gid, team), [0, 0, 0, 0])
                tc[0] += 1
                if made:
                    tc[1] += 1
                m = PBP_DIST_RE.search(low)
                dist = int(m.group(1)) if m else None
                corner = bool(dist is not None and dist <= 23)
                if corner:
                    tc[2] += 1
                    if made:
                        tc[3] += 1
            if made and ("assists" in low) and (not is_ft) and shooter and assister:
                pk = (gid, team, assister, shooter)
                rec = pair_counts.setdefault(pk, [0, 0, 0])
                rec[0] += 1
                if is_3:
                    rec[1] += 1
                    m = PBP_DIST_RE.search(low)
                    dist = int(m.group(1)) if m else None
                    if dist is not None and dist <= 23:
                        rec[2] += 1
    rows = []
    for (gid, team, passer, shooter), rec in pair_counts.items():
        gm = gmeta.get(gid, {})
        rows.append(dict(gid=gid, team=norm_team(team), passer_pid=str(passer),
                         shooter_pid=str(shooter), ast_fg=rec[0], ast3=rec[1], ast_c3=rec[2],
                         date_et=gm.get("date_et", ""), season=gm.get("season", "")))
    pair_df = pd.DataFrame(rows)
    trows = []
    for (gid, team), rec in team_counts.items():
        gm = gmeta.get(gid, {})
        trows.append(dict(gid=gid, team=norm_team(team), date_et=gm.get("date_et", ""),
                          season=gm.get("season", ""), t3_pa=rec[0], t3_pm=rec[1],
                          c3_pa=rec[2], c3_pm=rec[3]))
    team_df = pd.DataFrame(trows)
    log(f"PBP pair parse: files_ok={n_ok}, pair_rows={len(pair_df):,}, team_games={len(team_df):,}, "
        f"assisted_fg={int(pair_df['ast_fg'].sum()) if len(pair_df) else 0:,}, "
        f"assisted_3pm={int(pair_df['ast3'].sum()) if len(pair_df) else 0:,}, "
        f"team_3pa={int(team_df['t3_pa'].sum()) if len(team_df) else 0:,}, "
        f"corner_3pa={int(team_df['c3_pa'].sum()) if len(team_df) else 0:,}")
    return pair_df, team_df


def build_pbp_pair_features(pair_df, pbp_team, feat_df, pg_all):
    """Prior-10 causal rolling star->wing pair assist-share weights (strict shift-1)."""
    if len(pair_df) == 0 or len(feat_df) == 0:
        return pd.DataFrame(columns=["gid", "team", "pid_ast", "pid_tpm",
                                     "pair_pbp_ast_share10", "pair_pbp_ast3_share10",
                                     "wing_3pm_by_star_share10", "pair_pbp_ast_per_g10",
                                     "pair_pbp_n10"]), pd.DataFrame(columns=["gid", "team", "opp_pbp_c3_share_allowed10"])
    # causal defense: per-team-game opponent corner-3 share allowed, rolling prior-10
    if len(pbp_team):
        pt = pbp_team.copy()
        pt["gid"] = pt["gid"].astype(str)
        pt["team"] = pt["team"].map(norm_team)
        pt["date_et"] = pt["date_et"].astype(str).str[:10]
        pt["date_ord"] = pd.to_datetime(pt["date_et"], errors="coerce").map(
            lambda d: d.toordinal() if pd.notna(d) else np.nan)
        pt = pt[pt["date_ord"].notna()].copy()
        pt["date_ord"] = pt["date_ord"].astype(int)
        pt["own_c3_share_g"] = (pt["c3_pa"] / pt["t3_pa"].replace(0, np.nan)).fillna(0.0)
        pt["opp"] = ""
        for gid, grp in pt.groupby("gid", sort=False):
            teams = grp["team"].tolist()
            if len(teams) == 2:
                m = {teams[0]: teams[1], teams[1]: teams[0]}
                pt.loc[grp.index, "opp"] = grp["team"].map(m)
        opp = pt[["gid", "team", "own_c3_share_g"]].rename(columns={
            "team": "opp", "own_c3_share_g": "o_c3_share_g"})
        pt = pt.merge(opp, on=["gid", "opp"], how="left")
        pt["def_c3_share_g"] = pd.to_numeric(pt["o_c3_share_g"], errors="coerce").fillna(0.0)
        pt = pt.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
        gp = pt.groupby("team", sort=False)
        pt["def_c3_allowed10"] = gp["def_c3_share_g"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
        own = pt[["gid", "team", "def_c3_allowed10"]].copy()
        opp_def = pt[["gid", "team", "opp"]].copy()
        opp_def = opp_def.merge(own.rename(columns={"team": "opp", "def_c3_allowed10": "opp_def_val"}),
                                on=["gid", "opp"], how="left")
        pbp_def = opp_def[["gid", "team", "opp_def_val"]].rename(
            columns={"opp_def_val": "opp_pbp_c3_share_allowed10"}).drop_duplicates(["gid", "team"])
    else:
        pbp_def = pd.DataFrame(columns=["gid", "team", "opp_pbp_c3_share_allowed10"])

    # grid of star->teammate pairs for PBP games where box star is known
    pbp_gids = set(pair_df["gid"].astype(str).unique()) | set(
        pbp_team["gid"].astype(str).unique() if len(pbp_team) else [])
    if not pbp_gids:
        return pd.DataFrame(), pbp_def
    fd = feat_df.copy()
    fd["gid"] = fd["gid"].astype(str)
    fd["team"] = fd["team"].map(norm_team)
    fd["date_et"] = fd["date_et"].astype(str).str[:10]
    fd["date_ord"] = pd.to_datetime(fd["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    star_map = fd[["gid", "team", "star_pid", "date_et", "date_ord"]].drop_duplicates(["gid", "team"]).copy()
    star_map["star_pid"] = star_map["star_pid"].astype(str)
    star_map = star_map[star_map["star_pid"].notna() & (star_map["star_pid"] != "nan")]

    played = pg_all[pg_all["played"] == 1].copy()
    played["gid"] = played["gid"].astype(str)
    played["pid"] = played["pid"].astype(str)
    played["team"] = played["team"].map(norm_team)
    played = played[played["gid"].isin(pbp_gids)]
    for c in ["ast", "tpm", "tpa"]:
        played[c] = pd.to_numeric(played[c], errors="coerce").fillna(0.0)
    keep = ["gid", "team", "pid", "ast", "tpm", "tpa"]
    grid = played[keep].merge(star_map[["gid", "team", "star_pid", "date_et", "date_ord"]],
                              on=["gid", "team"], how="inner")
    grid = grid[grid["pid"] != grid["star_pid"]].copy()
    grid = grid.rename(columns={"star_pid": "passer_pid", "pid": "shooter_pid",
                                "ast": "passer_ast_g", "tpm": "shooter_tpm_g",
                                "tpa": "shooter_tpa_g"})
    grid["date_ord"] = pd.to_numeric(grid["date_ord"], errors="coerce")
    grid = grid[grid["date_ord"].notna()].copy()
    grid["date_ord"] = grid["date_ord"].astype(int)
    pc = pair_df.copy()
    if len(pc):
        pc["gid"] = pc["gid"].astype(str)
        pc["team"] = pc["team"].map(norm_team)
        pc["passer_pid"] = pc["passer_pid"].astype(str)
        pc["shooter_pid"] = pc["shooter_pid"].astype(str)
        for c in ["ast_fg", "ast3", "ast_c3"]:
            pc[c] = pd.to_numeric(pc[c], errors="coerce").fillna(0.0)
        grid = grid.merge(pc[["gid", "team", "passer_pid", "shooter_pid", "ast_fg", "ast3", "ast_c3"]],
                          on=["gid", "team", "passer_pid", "shooter_pid"], how="left")
    for c in ["ast_fg", "ast3", "ast_c3"]:
        if c not in grid.columns:
            grid[c] = 0.0
        grid[c] = pd.to_numeric(grid[c], errors="coerce").fillna(0.0)
    grid = grid.sort_values(["team", "passer_pid", "shooter_pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = grid.groupby(["team", "passer_pid", "shooter_pid"], sort=False)
    roll = {}
    for src in ["ast_fg", "ast3", "ast_c3", "passer_ast_g", "shooter_tpm_g", "shooter_tpa_g"]:
        roll[src + "_s10"] = gp[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=2).sum())
    grid["pair_pbp_n10"] = gp["ast_fg"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count())
    denom_ast = roll["passer_ast_g_s10"] + 2.0
    grid["pair_pbp_ast_share10"] = (roll["ast_fg_s10"] + 0.5) / denom_ast
    grid["pair_pbp_ast3_share10"] = (roll["ast3_s10"] + 0.25) / denom_ast
    grid["wing_3pm_by_star_share10"] = (roll["ast3_s10"] + 0.25) / (roll["shooter_tpm_g_s10"] + 1.0)
    grid["pair_pbp_ast_per_g10"] = roll["ast_fg_s10"] / np.maximum(grid["pair_pbp_n10"], 1.0)
    # mask early rows with <2 prior PBP games (min_periods=2 gives NaN)
    for c in ["pair_pbp_ast_share10", "pair_pbp_ast3_share10", "wing_3pm_by_star_share10",
              "pair_pbp_ast_per_g10"]:
        grid[c] = pd.to_numeric(grid[c], errors="coerce")
    grid.loc[grid["pair_pbp_n10"] < 2, ["pair_pbp_ast_share10", "pair_pbp_ast3_share10",
                                         "wing_3pm_by_star_share10", "pair_pbp_ast_per_g10"]] = np.nan
    out = grid[["gid", "team", "passer_pid", "shooter_pid", "pair_pbp_ast_share10",
                "pair_pbp_ast3_share10", "wing_3pm_by_star_share10",
                "pair_pbp_ast_per_g10", "pair_pbp_n10"]].copy()
    out = out.rename(columns={"passer_pid": "pid_ast", "shooter_pid": "pid_tpm"})
    out = out.drop_duplicates(["gid", "team", "pid_ast", "pid_tpm"])
    log(f"PBP pair features: grid={len(out):,}, finite_pair_share={out['pair_pbp_ast_share10'].notna().sum():,}, "
        f"team_games={out['gid'].nunique():,}")
    return out, pbp_def


def _gcol(d, names, fill=0.0):
    for n in names:
        if n in d.columns:
            s = pd.to_numeric(d[n], errors="coerce")
            return s.fillna(fill) if fill is not None else s
    return pd.Series(fill if fill is not None else np.nan, index=d.index, dtype=float)


def add_pair_features(df):
    """Add pair-level causal box coupling + drop-coverage features."""
    d = df.copy()
    d["star_ast_rate"] = _gcol(d, ["star_ast_rate_ast", "star_ast_rate"])
    d["star_ast_share"] = _gcol(d, ["star_ast_share_ast", "star_ast_share"])
    d["star_usg"] = _gcol(d, ["star_usg_ast", "star_usg"])
    d["wing_tpa_rate"] = _gcol(d, ["prior_tpa_rate_tpm", "wing_tpa_rate"])
    d["wing_tpm_rate"] = _gcol(d, ["prior_tpm_rate_tpm", "wing_tpm_rate"])
    d["wing_usg_share"] = _gcol(d, ["prior_usg_share_tpm", "wing_usg_share"])
    d["wing_tpa_mean"] = _gcol(d, ["prior_tpa_mean_tpm", "wing_tpa_mean"])
    d["wing_tpm_mean"] = _gcol(d, ["prior_tpm_mean_tpm", "wing_tpm_mean"])
    d["wing_3p_pct"] = _gcol(d, ["prior_3p_pct_tpm", "wing_3p_pct"], fill=0.36)
    d["team_3pa_rate10"] = _gcol(d, ["team_3pa_rate10_ast", "team_3pa_rate10"])
    d["team_3pm_rate10"] = _gcol(d, ["team_3pm_rate10_ast", "team_3pm_rate10"])
    d["team_3pa_share10"] = _gcol(d, ["team_3pa_share10_ast", "team_3pa_share10"])
    d["drop_cov"] = _gcol(d, ["opp_pack_paint_index_ast", "opp_pack_paint_index_tpm", "opp_pack_paint_index"])
    d["pair_box_coupling"] = d["star_ast_share"] * d["wing_tpa_rate"] / 10.0
    d["drop_x_coupling_box"] = d["drop_cov"] * d["pair_box_coupling"]
    if "wing_role" in d.columns:
        wrole = pd.to_numeric(d["wing_role"], errors="coerce").fillna(0)
    elif "wing_role_tpm" in d.columns:
        wrole = pd.to_numeric(d["wing_role_tpm"], errors="coerce").fillna(0)
    else:
        wrole = (
            (_gcol(d, ["prior_min_tpm"]) >= 12.0) &
            (_gcol(d, ["prior_usg_share_tpm"]) < 0.13) &
            (_gcol(d, ["prior_tpa_mean_tpm"]) >= 1.5) &
            ((_gcol(d, ["is_guard_tpm"]) >= 1) | (_gcol(d, ["is_wing_tpm"]) >= 1))
        ).astype(int)
    d["wing_role"] = wrole.astype(int)
    for c in COUPLING_BOX_FEATS:
        if c not in d.columns:
            d[c] = 0.0
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    return d


# ------------------------------------------------------------------ historical pairs
def load_hist_pairs(feat_df, pbp_pair_feats, pbp_def):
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
          (l["market"].isin(["ast", "tpm"])) &
          (l["side"].astype(str).str.upper().isin(["YES", "NO"]))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) &
          l["line"].notna() & l["hit"].notna()].copy()
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean()) if len(l) else None
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat"])[["gid", "nn", "stat", "pid", "team", "opp", "line", "posg_pf"]]
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x["pid"] = x["pid"].astype(str)
    x["team"] = x["team"].map(norm_team)
    x["opp"] = x["opp"].map(norm_team)
    x["posg"] = x["posg_pf"].where(x["posg_pf"].isin(["G", "F", "C"]), "F")
    fcols = [c for c in feat_df.columns if c not in ("date_et", "season", "team", "opp", "posg", "name", "nn")]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].copy()
    feat2["gid"] = feat2["gid"].astype(str)
    feat2["pid"] = feat2["pid"].astype(str)
    feat2 = feat2.drop_duplicates(["gid", "pid"])
    x = x.merge(feat2, on=["gid", "pid"], how="left")
    x = x[x["prior_n"].notna() & (x["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    x["is_guard"] = (x["posg"] == "G").astype(int)
    x["is_wing"] = (x["posg"] == "F").astype(int)
    x["is_big"] = (x["posg"] == "C").astype(int)
    # one leg per (gid, pid, market): line closest to causal prior mean
    x["prior_mean"] = np.where(x["market"] == "ast", x["prior_ast_mean"], x["prior_tpm_mean"])
    x["ldist"] = (x["line_x"] - x["prior_mean"]).abs()
    x = x.sort_values(["gid", "pid", "market", "ldist", "line_x"])
    x["rk"] = x.groupby(["gid", "pid", "market"]).cumcount() + 1
    x1 = x[x["rk"] == 1].copy().rename(columns={"line_x": "line", "fair": "fair", "hit": "y"})
    audit["one_leg_rows"] = int(len(x1))
    audit["one_leg_yes_rows"] = int((x1["side"].str.upper() == "YES").sum())
    yes = x1[x1["side"].str.upper() == "YES"].copy()
    ast = yes[(yes["market"] == "ast") & (yes["pid"] == yes["star_pid"].astype(str))].copy()
    tpm = yes[(yes["market"] == "tpm") & (yes["pid"] != yes["star_pid"].astype(str))].copy()
    audit["star_ast_legs"] = int(len(ast))
    audit["tpm_legs"] = int(len(tpm))
    pairs = ast.merge(tpm, on=["gid", "team"], suffixes=("_ast", "_tpm"))
    pairs = pairs[pairs["pid_ast"] != pairs["pid_tpm"]].copy()
    pairs = pairs[pairs["date_ast"] == pairs["date_tpm"]].copy()
    pairs["p_ast_mkt"] = np.clip(pd.to_numeric(pairs["fair_ast"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_tpm_mkt"] = np.clip(pd.to_numeric(pairs["fair_tpm"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_B1"] = np.clip(pairs["p_ast_mkt"] * pairs["p_tpm_mkt"], 1e-6, 1 - 1e-6)
    pairs["y_ast"] = pd.to_numeric(pairs["y_ast"], errors="coerce").fillna(0).astype(int)
    pairs["y_tpm"] = pd.to_numeric(pairs["y_tpm"], errors="coerce").fillna(0).astype(int)
    pairs["y"] = (pairs["y_ast"] * pairs["y_tpm"]).astype(int)
    pairs["date"] = pairs["date_ast"].astype(str)
    pairs["season"] = pairs["season_ast"].astype(str)
    pairs["ask_ast"] = pd.to_numeric(pairs["ask_ast"], errors="coerce")
    pairs["ask_tpm"] = pd.to_numeric(pairs["ask_tpm"], errors="coerce")
    pairs = add_pair_features(pairs)
    # PBP pair features + PBP defense merge
    if pbp_pair_feats is not None and len(pbp_pair_feats):
        pf = pbp_pair_feats.copy()
        pf["gid"] = pf["gid"].astype(str)
        pf["team"] = pf["team"].map(norm_team)
        pf["pid_ast"] = pf["pid_ast"].astype(str)
        pf["pid_tpm"] = pf["pid_tpm"].astype(str)
        pairs["pid_ast"] = pairs["pid_ast"].astype(str)
        pairs["pid_tpm"] = pairs["pid_tpm"].astype(str)
        pairs["team"] = pairs["team"].map(norm_team)
        pairs = pairs.merge(pf, on=["gid", "team", "pid_ast", "pid_tpm"], how="left")
    else:
        for c in ["pair_pbp_ast_share10", "pair_pbp_ast3_share10", "wing_3pm_by_star_share10",
                  "pair_pbp_ast_per_g10", "pair_pbp_n10"]:
            pairs[c] = np.nan
    if pbp_def is not None and len(pbp_def):
        dd = pbp_def.copy()
        dd["gid"] = dd["gid"].astype(str)
        dd["team"] = dd["team"].map(norm_team)
        pairs = pairs.merge(dd, on=["gid", "team"], how="left")
    else:
        pairs["opp_pbp_c3_share_allowed10"] = np.nan
    pairs["opp_pbp_c3_share_allowed10"] = pd.to_numeric(pairs.get("opp_pbp_c3_share_allowed10"), errors="coerce")
    for c in PBP_FEATS:
        if c not in pairs.columns:
            pairs[c] = np.nan
        pairs[c] = pd.to_numeric(pairs[c], errors="coerce")
    pairs["pbp_drop_x_coupling"] = pairs["opp_pbp_c3_share_allowed10"] * pairs["pair_pbp_ast_share10"]
    audit["pairs_total"] = int(len(pairs))
    audit["pairs_by_season"] = {str(k): int(v) for k, v in pairs.groupby("season").size().items()}
    audit["wing_pairs_by_season"] = {str(k): int(v) for k, v in
                                     pairs[pairs["wing_role"] >= 1].groupby("season").size().items()}
    audit["pair_games"] = int(pairs["gid"].nunique())
    audit["pair_dates"] = int(pairs["date"].nunique())
    audit["pbp_pair_share_finite"] = int(pairs["pair_pbp_ast_share10"].notna().sum())
    audit["y_ast_mean"] = float(pairs["y_ast"].mean())
    audit["y_tpm_mean"] = float(pairs["y_tpm"].mean())
    audit["joint_hit_rate"] = float(pairs["y"].mean())
    audit["mean_fair_ast"] = float(pairs["p_ast_mkt"].mean())
    audit["mean_fair_tpm"] = float(pairs["p_tpm_mkt"].mean())
    audit["mean_p_B1_joint"] = float(pairs["p_B1"].mean())
    log(f"Hist pairs: total={audit['pairs_total']:,}, by_season={audit['pairs_by_season']}, "
        f"wing={audit['wing_pairs_by_season']}, games={audit['pair_games']:,}, "
        f"PBP finite={audit['pbp_pair_share_finite']:,}, joint_hit={fmt(audit['joint_hit_rate'],4)} "
        f"vs B1_ind={fmt(audit['mean_p_B1_joint'],4)}")
    return pairs, audit


def prereg_thresholds(hist):
    tr = hist[(hist["season"] == "2023-24") & (hist["wing_role"] >= 1)].copy()
    if len(tr) < 30:
        tr = hist[hist["season"] == "2023-24"].copy()
    q = THR_Q
    thr = {
        "quantile": q, "f1_train_n": int(len(tr)),
        "drop_cov": float(np.nanquantile(tr["drop_cov"], q)),
        "coupling_box": float(np.nanquantile(tr["pair_box_coupling"], q)),
    }
    pbp_tr = hist[(hist["season"] == "2025-26") & (hist["wing_role"] >= 1) &
                  hist["pair_pbp_ast_share10"].notna()].copy()
    if len(pbp_tr) >= 30:
        thr["pbp_coupling"] = float(np.nanquantile(pbp_tr["pair_pbp_ast_share10"], q))
        thr["pbp_train_n"] = int(len(pbp_tr))
    else:
        thr["pbp_coupling"] = 0.0
        thr["pbp_train_n"] = int(len(pbp_tr))
    log(f"Prereg thresholds (F1 train n={thr['f1_train_n']:,}): {thr}")
    return thr


def pair_cell_masks(df, thr, include_pbp=False):
    wing = pd.to_numeric(df.get("wing_role"), errors="coerce").fillna(0) >= 1
    drop = pd.to_numeric(df.get("drop_cov"), errors="coerce").fillna(-9) >= thr["drop_cov"]
    coup = pd.to_numeric(df.get("pair_box_coupling"), errors="coerce").fillna(-9) >= thr["coupling_box"]
    ask_a = pd.to_numeric(df.get("ask_ast"), errors="coerce")
    ask_t = pd.to_numeric(df.get("ask_tpm"), errors="coerce")
    ask2575 = ask_a.between(0.25, 0.75) & ask_t.between(0.25, 0.75)
    ask3570 = ask_a.between(0.35, 0.70) & ask_t.between(0.35, 0.70)
    masks = {
        "ALL_PAIRS": pd.Series(True, index=df.index),
        "WING_PAIRS": wing,
        "ALL_ASK_25_75": ask2575,
        "WING_ASK_25_75": wing & ask2575,
        "ALL_ASK_35_70": ask3570,
        "WING_ASK_35_70": wing & ask3570,
        "DROP_COV": wing & drop,
        "HIGH_COUPLING_BOX": wing & coup,
        "DROP_X_COUPLING": wing & drop & coup,
    }
    if include_pbp:
        pbp = pd.to_numeric(df.get("pair_pbp_ast_share10"), errors="coerce").fillna(-9)
        masks["PBP_HIGH_COUPLING"] = wing & (pbp >= thr.get("pbp_coupling", 0.0))
    return masks


# ------------------------------------------------------------------ copulas
GL20_X, GL20_W = np.polynomial.legendre.leggauss(20)
GL_T = 0.5 * (GL20_X + 1.0)
GL_W = 0.5 * GL20_W
GL32_X, GL32_W = np.polynomial.legendre.leggauss(32)
GL32_T = 0.5 * (GL32_X + 1.0)
GL32_WT = 0.5 * GL32_W
GH20_X, GH20_W = np.polynomial.hermite.hermgauss(20)
GH_F = GH20_X * math.sqrt(2.0)
GH_WN = GH20_W / math.sqrt(math.pi)


def _clip_copula(C, u1, u2):
    lo = np.maximum(0.0, u1 + u2 - 1.0)
    hi = np.minimum(u1, u2)
    return np.clip(C, lo + 1e-10, hi - 1e-10)


def bvn_cdf(u1, u2, rho):
    u1 = np.asarray(u1, float).ravel()
    u2 = np.asarray(u2, float).ravel()
    rho = np.broadcast_to(np.asarray(rho, float), u1.shape).copy()
    rho = np.clip(rho, -0.98, 0.98)
    h = norm.ppf(np.clip(u1, 1e-7, 1 - 1e-7))[:, None]
    k = norm.ppf(np.clip(u2, 1e-7, 1 - 1e-7))[:, None]
    r = rho[:, None] * GL_T[None, :]
    d = 1.0 - r * r
    e = -(h * h - 2.0 * r * h * k + k * k) / (2.0 * d)
    phi2 = np.exp(e) / (2.0 * np.pi * np.sqrt(d))
    integ = rho * np.sum(GL_W[None, :] * phi2, axis=1)
    return _clip_copula(u1 * u2 + integ, u1, u2)


def bvt_cdf(u1, u2, rho, df=DF_T):
    u1 = np.asarray(u1, float).ravel()
    u2 = np.asarray(u2, float).ravel()
    rho = np.broadcast_to(np.asarray(rho, float), u1.shape).copy()
    rho = np.clip(rho, -0.98, 0.98)
    h = tdist.ppf(np.clip(u1, 1e-7, 1 - 1e-7), df)[:, None]
    k = tdist.ppf(np.clip(u2, 1e-7, 1 - 1e-7), df)[:, None]
    lo_x = -12.0
    width = h - lo_x
    x = lo_x + width * GL32_T[None, :]
    fx = tdist.pdf(x, df)
    scale = np.sqrt((df + x * x) * (1.0 - rho[:, None] ** 2) / (df + 1.0))
    arg = (k - rho[:, None] * x) / np.maximum(scale, 1e-9)
    cond = tdist.cdf(arg, df + 1.0)
    C = np.sum(GL32_WT[None, :] * fx * cond, axis=1) * width[:, 0]
    return _clip_copula(C, u1, u2)


def clayton_cdf(u1, u2, theta):
    u1 = np.asarray(u1, float).ravel()
    u2 = np.asarray(u2, float).ravel()
    th = np.broadcast_to(np.asarray(theta, float), u1.shape).copy()
    th = np.clip(th, 0.0025, 50.0)
    a = np.power(np.clip(u1, 1e-7, 1.0), -th) + np.power(np.clip(u2, 1e-7, 1.0), -th) - 1.0
    C = np.power(np.maximum(a, 1e-12), -1.0 / th)
    return _clip_copula(C, u1, u2)


def _family_joint(family, u1, u2, eta, df_t=DF_T):
    if family == "gaussian":
        rho = 0.95 * np.tanh(eta)
        return bvn_cdf(u1, u2, rho), rho
    if family == "student_t":
        rho = 0.95 * np.tanh(eta)
        return bvt_cdf(u1, u2, rho, df_t), rho
    if family == "clayton":
        th = np.exp(np.clip(eta, -6.0, 4.0))
        return clayton_cdf(u1, u2, th), th
    raise ValueError(family)


def fit_copula_model(df, feats, family="gaussian", static=False, C_reg=0.05,
                     df_t=DF_T, maxiter=MAXITER):
    n = len(df)
    if feats:
        X = df[feats].to_numpy(float)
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
    u1 = np.clip(df["p_ast_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(df["p_tpm_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    ya = df["y_ast"].to_numpy(float)
    yb = df["y_tpm"].to_numpy(float)
    reg = 0.5 / max(2.0 * C_reg, 1e-6)

    def obj(theta):
        if static or Xs.shape[1] == 0:
            eta = np.full(n, float(theta[0]))
            pen = 0.0
        else:
            eta = theta[0] + Xs @ theta[1:]
            pen = float(np.sum(theta[1:] ** 2))
        p11, _ = _family_joint(family, u1, u2, eta, df_t)
        p11c = np.clip(p11, 1e-9, 1 - 1e-9)
        p10 = np.clip(u1 - p11, 1e-9, 1.0)
        p01 = np.clip(u2 - p11, 1e-9, 1.0)
        p00 = np.clip(1.0 - u1 - u2 + p11, 1e-9, 1.0)
        ll = (ya * yb * np.log(p11c) + ya * (1 - yb) * np.log(p10) +
              (1 - ya) * yb * np.log(p01) + (1 - ya) * (1 - yb) * np.log(p00))
        return float(-np.mean(ll) + reg * pen)

    npar = 1 if (static or Xs.shape[1] == 0) else 1 + Xs.shape[1]
    init = np.zeros(npar)
    res = minimize(obj, init, method="L-BFGS-B", options={"maxiter": maxiter})
    return dict(family=family, static=bool(static or Xs.shape[1] == 0),
                feats=list(feats) if not static else [], med=med, mu=mu, sd=sd,
                theta=np.asarray(res.x, float), df_t=df_t,
                nll=float(res.fun), success=bool(res.success), n_train=int(n))


def predict_copula(mdl, df):
    feats = mdl["feats"]
    if feats and len(df):
        X = df[feats].to_numpy(float)
        Xi = np.where(np.isfinite(X), X, mdl["med"][None, :])
        Xs = (Xi - mdl["mu"]) / mdl["sd"]
    else:
        Xs = np.zeros((len(df), 0))
    theta = np.asarray(mdl["theta"], float)
    if mdl["static"] or Xs.shape[1] == 0:
        eta = np.full(len(df), float(theta[0]))
    else:
        eta = theta[0] + Xs @ theta[1:]
    u1 = np.clip(df["p_ast_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(df["p_tpm_mkt"].to_numpy(float), 1e-4, 1 - 1e-4)
    p11, aux = _family_joint(mdl["family"], u1, u2, eta, mdl["df_t"])
    return p11, aux


# ------------------------------------------------------------------ F1/F2 evaluation
FAMILIES = [("GAUSSIAN", "gaussian"), ("STUDENTT", "student_t"), ("CLAYTON", "clayton")]


def run_hist_folds(hist, thr):
    formal = []
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        preds = {}
        fit_info = {}
        for tag, fam in FAMILIES:
            mdl = fit_copula_model(tr, COUPLING_BOX_FEATS, family=fam)
            p, aux = predict_copula(mdl, te)
            preds["BOX_" + tag] = p
            fit_info[tag] = {"theta": [float(x) for x in mdl["theta"]], "nll": mdl["nll"],
                             "success": mdl["success"]}
        mdl_s = fit_copula_model(tr, [], family="gaussian", static=True)
        preds["STATIC_GAUSSIAN"] = predict_copula(mdl_s, te)[0]
        fit_info["STATIC_GAUSSIAN"] = {"theta": [float(x) for x in mdl_s["theta"]],
                                       "nll": mdl_s["nll"], "success": mdl_s["success"]}
        te = te.copy()
        for k, v in preds.items():
            te["p_" + k] = v
        fold_info = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "fit": fit_info, "cells": {},
        }
        masks = pair_cell_masks(te, thr)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0,
                                            "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()),
                     "hit_rate": float(sub["y"].mean()),
                     "mean_p_B1": float(sub["p_B1"].mean()),
                     "dates": [str(sub["date"].min()), str(sub["date"].max())]}
            for mname in ["BOX_GAUSSIAN", "BOX_STUDENTT", "BOX_CLAYTON", "STATIC_GAUSSIAN"]:
                pcol = "p_" + mname
                if not sub[pcol].notna().all():
                    continue
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub[pcol], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 1000 + seed_i, B=B_BOOT)
                c_out[mname] = st
                if mname == "BOX_GAUSSIAN":
                    for metric in ["d_brier", "d_ll"]:
                        formal.append({
                            "id": f"{fold['name']}|{cell}|BOX_GAUSSIAN|{metric}",
                            "family": "HIST_PROB", "fold": fold["name"], "cell": cell,
                            "model": "BOX_GAUSSIAN", "metric": metric,
                            "n": int(st["n"]), "delta": st[metric],
                            "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                            "p_raw": st["p_cons"][metric],
                        })
            fold_info["cells"][cell] = c_out
        fold_out[fold["name"]] = fold_info
        log(f"Fold {fold['name']}: train={len(tr):,}, test={len(te):,}, overlap={overlap}, chrono={chrono}, "
            f"gaussian_theta={fit_info['GAUSSIAN']['theta'][:2]}")
    return fold_out, formal


def fit_final_models(hist):
    models = {}
    for tag, fam in FAMILIES:
        models["BOX_" + tag] = fit_copula_model(hist, COUPLING_BOX_FEATS, family=fam)
    models["STATIC_GAUSSIAN"] = fit_copula_model(hist, [], family="gaussian", static=True)
    h_pbp = hist[hist["pair_pbp_ast_share10"].notna()].copy()
    models["PBP_GAUSSIAN"] = None
    if len(h_pbp) >= 100:
        try:
            models["PBP_GAUSSIAN"] = fit_copula_model(h_pbp, PBP_FEATS, family="gaussian")
        except Exception as e:
            log(f"PBP final model fit warning: {e}")
    return models, len(h_pbp)


def run_pbp_arm(hist, thr):
    """Within-2025-26 chronological PBP arm (train early 60% -> test late 40%)."""
    out = {"formal": [], "split": None, "pbp_train_rows": 0}
    formal = []
    h = hist[(hist["season"] == "2025-26") & hist["pair_pbp_ast_share10"].notna()].copy()
    out["pbp_train_rows"] = int(len(h))
    if len(h) < 150:
        return out, formal
    dates = sorted(h["date"].astype(str).unique())
    cut = dates[int(len(dates) * 0.6)] if len(dates) >= 5 else dates[len(dates) // 2]
    tr = h[h["date"] < cut].copy()
    te = h[h["date"] >= cut].copy()
    if len(tr) < 80 or len(te) < 80:
        return out, formal
    mdl = fit_copula_model(tr, PBP_FEATS, family="gaussian")
    te["p_PBP_GAUSSIAN"] = predict_copula(mdl, te)[0]
    had_pbp = te["pair_pbp_ast_share10"].notna()
    split_info = {"cut_date": str(cut), "train_n": int(len(tr)), "test_n": int(len(te)),
                  "test_pbp_finite": int(had_pbp.sum()),
                  "theta": [float(x) for x in mdl["theta"]], "cells": {}}
    masks = pair_cell_masks(te, thr, include_pbp=True)
    seed_i = 0
    for cell in PBP_CELLS:
        mask = masks.get(cell)
        if mask is None or int(mask.sum()) < MIN_CELL_N:
            split_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0,
                                         "insufficient": True}
            continue
        sub = te[mask].copy()
        if not sub["p_PBP_GAUSSIAN"].notna().all():
            split_info["cells"][cell] = {"n": int(len(sub)), "insufficient": True}
            continue
        seed_i += 1
        st = boot_two_metrics(sub["y"], sub["p_PBP_GAUSSIAN"], sub["p_B1"],
                              sub["gid"].astype(str).to_numpy(),
                              sub["date"].astype(str).to_numpy(),
                              seed=SEED + 4000 + seed_i, B=B_BOOT)
        split_info["cells"][cell] = st
        for metric in ["d_brier", "d_ll"]:
            formal.append({
                "id": f"PBP_HIST|{cell}|PBP_GAUSSIAN|{metric}",
                "family": "PBP_HIST", "fold": "F2b", "cell": cell,
                "model": "PBP_GAUSSIAN", "metric": metric,
                "n": int(st["n"]), "delta": st[metric],
                "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                "p_raw": st["p_cons"][metric],
            })
    out["split"] = split_info
    out["formal"] = formal
    log(f"PBP arm: cut={cut}, train={len(tr):,}, test={len(te):,}, finite={int(had_pbp.sum()):,}")
    return out, formal


# ------------------------------------------------------------------ F3 loader
def load_f3_pairs(feat_df, pg_raw, res_map, pbp_pair_feats, pbp_def):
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
    nba_meta = dec_meta[(dec_meta["sport"] == "NBA") & (dec_meta["series"].isin(["KXNBAAST", "KXNBA3PT"]))].copy()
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
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAAST','KXNBA3PT')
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
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    for c in ["ask", "bid", "line"]:
        entry[c] = pd.to_numeric(entry[c], errors="coerce")
    entry["y_side"] = np.where(entry["side_l"] == "yes", entry["y"].astype(float),
                               1.0 - entry["y"].astype(float))
    entry["team"] = entry["team"].map(norm_team)
    entry["series"] = entry["series"].map(_norm_series)
    ydf = entry[entry["side_l"] == "yes"].copy()
    ydf["yes_mid"] = (ydf["bid"] + ydf["ask"]) / 2.0
    ydf["d50"] = (ydf["yes_mid"] - 0.5).abs()
    ydf = ydf.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    ydf["rk"] = ydf.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    ml = ydf[ydf["rk"] == 1][["date", "game_key", "series", "player", "team", "line"]].rename(
        columns={"line": "main_line"})
    entry = entry.merge(ml, on=["date", "game_key", "series", "player", "team"], how="left")
    entry = entry[entry["main_line"].notna()].copy()
    entry["is_main"] = (entry["line"] == entry["main_line"]).astype(int)
    yes_main = entry[(entry["side_l"] == "yes") & (entry["is_main"] == 1)].copy()

    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = norm_name(getattr(r, "name", ""))
        raw_map.setdefault((str(r.date_et), nn), r)
        raw_dup[(str(r.date_et), nn, norm_team(r.team))] = r
    recs = []
    n_unmatched = n_dnp = 0
    for r in yes_main.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        recs.append(dict(
            ticker=str(r.ticker), date=str(r.date), series=str(r.series),
            player=str(r.player), team=norm_team(r.team), gid=str(r.game_id),
            game_key=str(r.game_key), line=float(r.line), ask=float(r.ask), bid=float(r.bid),
            mid=float((r.bid + r.ask) / 2.0), y=int(r.y), pid=str(br.pid),
            posg=br.posg, opp=norm_team(getattr(br, "opp", "")), min=float(br.min),
        ))
    base = pd.DataFrame(recs)
    if len(base) == 0:
        cov = {"quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
               "settled_et_dates_dec": int(dec_meta["date"].nunique()),
               "settled_valid_ticker_sides_dec": int(len(valid_dec)),
               "featured_dates": 0}
        return base, pd.DataFrame(), cov
    fcols = [c for c in feat_df.columns if c not in ("date_et", "season", "team", "opp", "posg", "name", "nn")]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].copy()
    feat2["gid"] = feat2["gid"].astype(str)
    feat2["pid"] = feat2["pid"].astype(str)
    feat2 = feat2.drop_duplicates(["gid", "pid"])
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    n_before = int(len(base))
    base = base.merge(feat2, on=["gid", "pid"], how="left")
    base = base[base["prior_n"].notna() & (base["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base["is_guard"] = (base["posg"] == "G").astype(int)
    base["is_wing"] = (base["posg"] == "F").astype(int)
    base["is_big"] = (base["posg"] == "C").astype(int)
    base["star_pid"] = base["star_pid"].astype(str)
    base["p_ast_mkt"] = np.nan
    base["p_tpm_mkt"] = np.nan
    fwd_all_legs = fwd_all_dates = fwd_nba_legs = fwd_nba_dates = 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31") &
                    ~fw["date"].str.slice(5, 10).isin(NOV_EXCL)]
        fwd_all_legs = int(len(fw_dec))
        fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba))
        fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"forward legs coverage warning: {e}")
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "nba_ast_3pt_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_ast_3pt_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "entry_dates": int(entry["date"].nunique()),
        "main_line_sides": int(entry["is_main"].sum()),
        "yes_main_sides": int(len(yes_main)),
        "matched_box_raw": int(n_before), "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(base)), "featured_dates": int(base["date"].nunique()),
        "featured_games": int(base["gid"].nunique()),
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "translated_main_fair_rows_used": 0, "nov28_29_excluded": 1,
    }
    # star AST main-line YES rows and wing TPM main-line YES rows
    ast = base[(base["series"] == "KXNBAAST") & (base["pid"] == base["star_pid"])].copy()
    tpm = base[(base["series"] == "KXNBA3PT") & (base["pid"] != base["star_pid"])].copy()
    tpm["wing_role"] = (
        (pd.to_numeric(tpm["prior_min"], errors="coerce").fillna(0.0) >= 12.0) &
        (pd.to_numeric(tpm["prior_usg_share"], errors="coerce").fillna(0.0) < 0.13) &
        (pd.to_numeric(tpm["prior_tpa_mean"], errors="coerce").fillna(0.0) >= 1.5) &
        ((tpm["is_guard"] >= 1) | (tpm["is_wing"] >= 1))
    ).astype(int)
    pairs = ast.merge(tpm, on=["gid", "team"], suffixes=("_ast", "_tpm"))
    pairs = pairs[(pairs["pid_ast"] != pairs["pid_tpm"]) & (pairs["date_ast"] == pairs["date_tpm"])].copy()
    pairs["p_ast_mkt"] = np.clip(pd.to_numeric(pairs["mid_ast"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_tpm_mkt"] = np.clip(pd.to_numeric(pairs["mid_tpm"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_B1"] = np.clip(pairs["p_ast_mkt"] * pairs["p_tpm_mkt"], 1e-6, 1 - 1e-6)
    pairs["y_ast"] = pd.to_numeric(pairs["y_ast"], errors="coerce").fillna(0).astype(int)
    pairs["y_tpm"] = pd.to_numeric(pairs["y_tpm"], errors="coerce").fillna(0).astype(int)
    pairs["y"] = (pairs["y_ast"] * pairs["y_tpm"]).astype(int)
    pairs["date"] = pairs["date_ast"].astype(str)
    pairs["ask_ast"] = pd.to_numeric(pairs["ask_ast"], errors="coerce")
    pairs["ask_tpm"] = pd.to_numeric(pairs["ask_tpm"], errors="coerce")
    pairs = add_pair_features(pairs)
    if pbp_pair_feats is not None and len(pbp_pair_feats):
        pf = pbp_pair_feats.copy()
        pf["gid"] = pf["gid"].astype(str)
        pf["team"] = pf["team"].map(norm_team)
        pf["pid_ast"] = pf["pid_ast"].astype(str)
        pf["pid_tpm"] = pf["pid_tpm"].astype(str)
        pairs["pid_ast"] = pairs["pid_ast"].astype(str)
        pairs["pid_tpm"] = pairs["pid_tpm"].astype(str)
        pairs["team"] = pairs["team"].map(norm_team)
        pairs = pairs.merge(pf, on=["gid", "team", "pid_ast", "pid_tpm"], how="left")
    else:
        for c in ["pair_pbp_ast_share10", "pair_pbp_ast3_share10", "wing_3pm_by_star_share10",
                  "pair_pbp_ast_per_g10", "pair_pbp_n10"]:
            pairs[c] = np.nan
    if pbp_def is not None and len(pbp_def):
        dd = pbp_def.copy()
        dd["gid"] = dd["gid"].astype(str)
        dd["team"] = dd["team"].map(norm_team)
        pairs = pairs.merge(dd, on=["gid", "team"], how="left")
    else:
        pairs["opp_pbp_c3_share_allowed10"] = np.nan
    pairs["opp_pbp_c3_share_allowed10"] = pd.to_numeric(pairs.get("opp_pbp_c3_share_allowed10"), errors="coerce")
    for c in PBP_FEATS:
        if c not in pairs.columns:
            pairs[c] = np.nan
        pairs[c] = pd.to_numeric(pairs[c], errors="coerce")
    pairs["pbp_drop_x_coupling"] = pairs["opp_pbp_c3_share_allowed10"] * pairs["pair_pbp_ast_share10"]
    cov["pair_rows"] = int(len(pairs))
    cov["pair_games"] = int(pairs["gid"].nunique()) if len(pairs) else 0
    cov["pair_dates"] = int(pairs["date"].nunique()) if len(pairs) else 0
    cov["pair_wing_rows"] = int((pairs["wing_role"] >= 1).sum()) if len(pairs) else 0
    cov["pair_pbp_finite"] = int(pairs["pair_pbp_ast_share10"].notna().sum()) if len(pairs) else 0
    log(f"F3 pairs: all_main_yes={len(base):,}, star_ast={len(ast)}, wing_tpm={len(tpm)}, pairs={len(pairs):,} "
        f"over {cov['pair_dates']} ET dates/{cov['pair_games']} games, unmatched={n_unmatched}, dnp={n_dnp}, "
        f"PBP finite={cov['pair_pbp_finite']:,}")
    return base, pairs, cov


def predict_f3(f3_pairs, models):
    d = f3_pairs.copy()
    for name, mdl in models.items():
        if mdl is None:
            d["p_" + name] = np.nan
            continue
        if name == "PBP_GAUSSIAN":
            ok = d["pair_pbp_ast_share10"].notna()
            p = np.full(len(d), np.nan)
            r = np.full(len(d), np.nan)
            if ok.any():
                pp, aa = predict_copula(mdl, d.loc[ok])
                p[ok.to_numpy()] = pp
                r[ok.to_numpy()] = aa
            d["p_" + name] = p
            d["rho_" + name] = r
        else:
            pp, aa = predict_copula(mdl, d)
            d["p_" + name] = pp
            d["rho_" + name] = aa
    return d


# ------------------------------------------------------------------ F3 eval
def eval_f3_pairs(f3, cov, thr):
    out = {"cells": {}}
    formal = []
    masks = pair_cell_masks(f3, thr, include_pbp=True)
    seed_i = 0
    f3 = f3.copy()
    f3["combo_ask_raw"] = np.clip(f3["ask_ast"] * f3["ask_tpm"], 1e-4, 0.999)
    f3["combo_ask"] = np.clip(f3["combo_ask_raw"] * RFQ_CUT_LT25, 1e-4, 0.999)
    f3["cost"] = f3["combo_ask"] + fee_ceil(f3["combo_ask"].to_numpy(float), TAKER)
    f3["profit"] = f3["y"].astype(float) - f3["cost"]
    f3["combo_ask_precut_cost"] = f3["combo_ask_raw"] + fee_ceil(f3["combo_ask_raw"].to_numpy(float), TAKER)
    for cell in F3_CELLS:
        mask = masks.get(cell)
        if mask is None or int(mask.sum()) == 0:
            out["cells"][cell] = {"n": 0, "insufficient": True}
            continue
        sub = f3[mask].copy()
        c_out = {
            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "dates": [str(sub["date"].min()), str(sub["date"].max())],
            "hit_rate": float(sub["y"].mean()),
            "mean_p_B1_mid": float(sub["p_B1"].mean()),
            "mean_p_model": float(sub["p_BOX_GAUSSIAN"].mean()),
            "mean_combo_ask": float(sub["combo_ask"].mean()),
            "mean_cost": float(sub["cost"].mean()),
            "mean_combo_ask_precut": float(sub["combo_ask_raw"].mean()),
        }
        if len(sub) >= MIN_CELL_N:
            st = boot_two_metrics(sub["y"], sub["p_BOX_GAUSSIAN"], sub["p_B1"],
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 2025 + (seed_i := seed_i + 1), B=B_BOOT)
            c_out["prob_vs_B1_mid"] = st
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"F3_PROB|{cell}|BOX_GAUSSIAN|{metric}", "family": "F3_PROB",
                    "fold": "F3", "cell": cell, "model": "BOX_GAUSSIAN", "metric": metric,
                    "n": int(st["n"]), "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                    "p_raw": st["p_cons"][metric], "n_dates": int(c_out["n_dates"]),
                })
        for arm in ["ROI_ALL", "ROI_EDGE"]:
            s2 = sub if arm == "ROI_ALL" else sub[sub["p_BOX_GAUSSIAN"] > sub["cost"]].copy()
            if len(s2) == 0:
                c_out[arm] = {"n": 0, "insufficient": True}
                continue
            seed_i += 1
            roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                           s2["gid"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                           seed=SEED + 2500 + seed_i, B=B_BOOT)
            roi["hit_rate"] = float(s2["y"].mean())
            roi["mean_combo_ask"] = float(s2["combo_ask"].mean())
            roi["mean_cost"] = float(s2["cost"].mean())
            roi["mean_p_model"] = float(s2["p_BOX_GAUSSIAN"].mean())
            roi["n_games"] = int(s2["gid"].nunique())
            roi["n_dates"] = int(s2["date"].nunique())
            # pre-cut diagnostic
            prof_pre = s2["y"].astype(float) - s2["combo_ask_precut_cost"]
            roi["roi_precut"] = float(np.sum(prof_pre) / np.sum(s2["combo_ask_precut_cost"])) if len(s2) else None
            c_out[arm] = roi
            if len(s2) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|{cell}|{arm}|roi", "family": "F3_ROI", "fold": "F3",
                    "cell": cell, "model": "BOX_GAUSSIAN", "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["main_base_n"] = int(masks["ALL_PAIRS"].sum())
    out["primary_panel"] = f3[masks["WING_PAIRS"]].copy() if int(masks["WING_PAIRS"].sum()) >= MIN_CELL_N else f3.copy()
    log(f"F3 eval: pairs={len(f3):,}, main_base={out['main_base_n']:,}, cells={F3_CELLS}")
    return out, formal


# ------------------------------------------------------------------ 3-leg diagnostic
def gaussian3_equicorr(u1, u2, u3, rho):
    u1 = np.asarray(u1, float).ravel()
    u2 = np.asarray(u2, float).ravel()
    u3 = np.asarray(u3, float).ravel()
    rr = np.clip(np.broadcast_to(np.asarray(rho, float), u1.shape), -0.45, 0.90)
    h1 = norm.ppf(np.clip(u1, 1e-6, 1 - 1e-6))[:, None]
    h2 = norm.ppf(np.clip(u2, 1e-6, 1 - 1e-6))[:, None]
    h3 = norm.ppf(np.clip(u3, 1e-6, 1 - 1e-6))[:, None]
    sr = np.sqrt(rr)[:, None]
    sc = np.sqrt(1.0 - rr)[:, None]
    f = GH_F[None, :]
    q1 = norm.cdf((h1 - sr * f) / sc)
    q2 = norm.cdf((h2 - sr * f) / sc)
    q3 = norm.cdf((h3 - sr * f) / sc)
    C = np.sum(GH_WN[None, :] * q1 * q2 * q3, axis=1)
    lo = np.maximum(0.0, u1 + u2 + u3 - 2.0)
    hi = np.minimum(np.minimum(u1, u2), u3)
    return np.clip(C, lo + 1e-10, hi - 1e-10)


def eval_f3_triples(f3_pairs, base, models):
    """3-leg RFQ combo diagnostic: Star AST + two teammate wing TPM same game/team."""
    out = {"cells": {}, "formal": []}
    formal = []
    if f3_pairs is None or len(f3_pairs) == 0:
        return out, formal
    tr = base[(base["series"] == "KXNBA3PT") & (base["pid"] != base["star_pid"])].copy()
    if len(tr) == 0:
        return out, formal
    tr["wing_role"] = (
        (pd.to_numeric(tr["prior_min"], errors="coerce").fillna(0.0) >= 12.0) &
        (pd.to_numeric(tr["prior_usg_share"], errors="coerce").fillna(0.0) < 0.13) &
        (pd.to_numeric(tr["prior_tpa_mean"], errors="coerce").fillna(0.0) >= 1.5) &
        ((tr["is_guard"] >= 1) | (tr["is_wing"] >= 1))
    ).astype(int)
    keys = ["gid", "team", "date"]
    rn = {c: c + "_w2" for c in tr.columns if c not in keys}
    w2 = tr.rename(columns=rn)
    w2["team"] = w2["team"].map(norm_team)
    w2["gid"] = w2["gid"].astype(str)
    pairs = f3_pairs.copy()
    pairs["gid"] = pairs["gid"].astype(str)
    pairs["team"] = pairs["team"].map(norm_team)
    pairs = pairs.merge(w2, on=keys, how="inner")
    pairs = pairs[(pairs["pid_w2"] != pairs["pid_ast"]) & (pairs["pid_w2"] != pairs["pid_tpm"]) &
                  (pairs["ticker_w2"] != pairs["ticker_tpm"])].copy()
    if len(pairs) == 0:
        return out, formal
    pairs = pairs.drop_duplicates(["ticker_ast", "ticker_tpm", "ticker_w2"]).copy()
    # second pair (star AST x wing2) using renamed wing2 leg as the _tpm slot
    d2 = pairs.copy()
    for col in list(pairs.columns):
        if col.endswith("_tpm"):
            base_col = col[:-4]
            w2col = base_col + "_w2"
            if w2col in pairs.columns:
                d2[col] = pairs[w2col]
    d2["pid_tpm"] = pairs["pid_w2"].astype(str)
    d2["p_ast_mkt"] = np.clip(pd.to_numeric(pairs["mid_ast"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    d2["p_tpm_mkt"] = np.clip(pd.to_numeric(pairs["mid_w2"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    d2["y_ast"] = pd.to_numeric(pairs["y_ast"], errors="coerce").fillna(0).astype(int)
    d2["y_tpm"] = pd.to_numeric(pairs["y_w2"], errors="coerce").fillna(0).astype(int)
    d2["p_B1"] = np.clip(d2["p_ast_mkt"] * d2["p_tpm_mkt"], 1e-6, 1 - 1e-6)
    d2 = add_pair_features(d2)
    mdl = models.get("BOX_GAUSSIAN")
    rho1 = pd.to_numeric(pairs.get("rho_BOX_GAUSSIAN"), errors="coerce").fillna(0.0).to_numpy(float) if "rho_BOX_GAUSSIAN" in pairs.columns else np.zeros(len(pairs))
    if mdl is not None:
        _, rho2 = predict_copula(mdl, d2)
    else:
        rho2 = np.zeros(len(pairs))
    rho = np.clip((rho1 + rho2) / 2.0, -0.4, 0.9)
    u1 = np.clip(pd.to_numeric(pairs["mid_ast"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    u2 = np.clip(pd.to_numeric(pairs["mid_tpm"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    u3 = np.clip(pd.to_numeric(pairs["mid_w2"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    pairs["p_triple_model"] = gaussian3_equicorr(u1, u2, u3, rho)
    pairs["p_triple_B1"] = np.clip(u1 * u2 * u3, 1e-6, 1 - 1e-6)
    pairs["y_triple"] = (pd.to_numeric(pairs["y_ast"], errors="coerce").fillna(0).astype(int) *
                         pd.to_numeric(pairs["y_tpm"], errors="coerce").fillna(0).astype(int) *
                         pd.to_numeric(pairs["y_w2"], errors="coerce").fillna(0).astype(int)).astype(int)
    pairs["combo_ask_raw"] = np.clip(pd.to_numeric(pairs["ask_ast"], errors="coerce") *
                                     pd.to_numeric(pairs["ask_tpm"], errors="coerce") *
                                     pd.to_numeric(pairs["ask_w2"], errors="coerce"), 1e-4, 0.999)
    pairs["combo_ask"] = np.clip(pairs["combo_ask_raw"] * RFQ_CUT_LT25, 1e-4, 0.999)
    pairs["cost"] = pairs["combo_ask"] + fee_ceil(pairs["combo_ask"].to_numpy(float), TAKER)
    pairs["profit"] = pairs["y_triple"].astype(float) - pairs["cost"]
    pairs["wing_role"] = pd.to_numeric(pairs["wing_role"], errors="coerce").fillna(0)
    pairs["wing_role_w2"] = pd.to_numeric(pairs["wing_role_w2"], errors="coerce").fillna(0)
    cells = {
        "TRIPLE_ALL": pd.Series(True, index=pairs.index),
        "TRIPLE_WING": (pairs["wing_role"] >= 1) & (pairs["wing_role_w2"] >= 1),
    }
    seed_i = 0
    for cell, mask in cells.items():
        sub = pairs[mask].copy()
        if len(sub) == 0:
            out["cells"][cell] = {"n": 0, "insufficient": True}
            continue
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                 "n_dates": int(sub["date"].nunique()), "hit_rate": float(sub["y_triple"].mean()),
                 "mean_p_model": float(sub["p_triple_model"].mean()),
                 "mean_p_B1": float(sub["p_triple_B1"].mean()),
                 "mean_cost": float(sub["cost"].mean())}
        if len(sub) >= MIN_CELL_N:
            seed_i += 1
            st = boot_two_metrics(sub["y_triple"], sub["p_triple_model"], sub["p_triple_B1"],
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 3100 + seed_i, B=B_BOOT)
            c_out["prob_vs_B1"] = st
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"TRIPLE_PROB|{cell}|GAUSSIAN3|{metric}", "family": "TRIPLE_PROB",
                    "fold": "F3", "cell": cell, "model": "GAUSSIAN3", "metric": metric,
                    "n": int(st["n"]), "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                    "p_raw": st["p_cons"][metric], "n_dates": int(c_out["n_dates"]),
                })
        for arm in ["ROI_ALL", "ROI_EDGE"]:
            s2 = sub if arm == "ROI_ALL" else sub[sub["p_triple_model"] > sub["cost"]].copy()
            if len(s2) == 0:
                c_out[arm] = {"n": 0, "insufficient": True}
                continue
            seed_i += 1
            roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                           s2["gid"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                           seed=SEED + 3300 + seed_i, B=B_BOOT)
            roi["hit_rate"] = float(s2["y_triple"].mean())
            roi["n_dates"] = int(s2["date"].nunique())
            roi["n_games"] = int(s2["gid"].nunique())
            c_out[arm] = roi
            if len(s2) >= MIN_ROI_N:
                formal.append({
                    "id": f"TRIPLE|{cell}|{arm}|roi", "family": "TRIPLE_ROI", "fold": "F3",
                    "cell": cell, "model": "GAUSSIAN3", "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["formal"] = formal
    log(f"3-leg triples: rows={len(pairs):,}, cells={list(cells.keys())}")
    return out, formal


# ------------------------------------------------------------------ shadow maker
def run_shadow_maker(f3_base, thr, models):
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    sh_all = MS.standardize_shadow_cache(str(SHADOW_SIM))
    raw_rows = int(len(sh_all))
    sh = sh_all.copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAAST", "KXNBA3PT"])) &
            (sh["side_l"] == "yes") & (sh["spread"] <= SPREAD_MAX + 1e-6) &
            (sh["minutes_to_tip"] > 0) & (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    # merge static f3 main-line panel by ticker (f3_base is YES main rows)
    cols = ["ticker", "gid", "date", "series", "player", "team", "pid", "line", "opp",
            "star_pid", "wing_role", "is_guard", "is_wing", "prior_min", "prior_usg_share",
            "prior_tpa_mean", "prior_tpm_mean", "prior_tpm_rate", "prior_tpa_rate",
            "prior_ast_rate", "prior_ast_share", "star_ast_rate", "star_ast_share", "star_usg",
            "team_3pa_rate10", "opp_pack_paint_index", "y", "mid", "bid", "ask"]
    for c in COUPLING_BOX_FEATS:
        if c in f3_base.columns:
            cols.append(c)
    cols = list(dict.fromkeys([c for c in cols if c in f3_base.columns]))
    fb = f3_base[cols].drop_duplicates("ticker").copy()
    fb["ticker"] = fb["ticker"].astype(str)
    sh["ticker"] = sh["ticker"].astype(str)
    base = sh.merge(fb, on="ticker", how="inner", suffixes=("", "_f"))
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": 0,
                "cells": {}, "formal": [], "insufficient": True}
    base["pid"] = base["pid"].astype(str)
    base["star_pid"] = base["star_pid"].astype(str)
    base["team"] = base["team"].map(norm_team)
    ast = base[(base["series"] == "KXNBAAST") & (base["pid"] == base["star_pid"])].copy()
    tpm = base[(base["series"] == "KXNBA3PT") & (base["pid"] != base["star_pid"])].copy()
    if "wing_role_f" in tpm.columns and "wing_role" not in tpm.columns:
        tpm["wing_role"] = tpm["wing_role_f"]
    pairs = ast.merge(tpm, on=["gid", "team"], suffixes=("_ast", "_tpm"))
    pairs = pairs[(pairs["pid_ast"] != pairs["pid_tpm"]) & (pairs["slate_date_ast"] == pairs["slate_date_tpm"])].copy()
    if len(pairs) == 0:
        return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
                "shadow_dates": dates, "cells": {}, "formal": [], "insufficient": True}
    pairs["p_ast_mkt"] = np.clip(pd.to_numeric(pairs["mid_ast"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_tpm_mkt"] = np.clip(pd.to_numeric(pairs["mid_tpm"], errors="coerce"), 1e-4, 1 - 1e-4)
    pairs["p_B1"] = np.clip(pairs["p_ast_mkt"] * pairs["p_tpm_mkt"], 1e-6, 1 - 1e-6)
    pairs["y_ast"] = pd.to_numeric(pairs["y_ast"], errors="coerce").fillna(0).astype(int)
    pairs["y_tpm"] = pd.to_numeric(pairs["y_tpm"], errors="coerce").fillna(0).astype(int)
    pairs["y"] = (pairs["y_ast"] * pairs["y_tpm"]).astype(int)
    pairs["slate_date"] = pairs["slate_date_ast"].astype(str)
    pairs["date"] = pairs["slate_date"]
    pairs["hit"] = pairs["y"].astype(float)
    pairs["wing_role"] = (
        (pd.to_numeric(pairs["prior_min_tpm"], errors="coerce").fillna(0.0) >= 12.0) &
        (pd.to_numeric(pairs["prior_usg_share_tpm"], errors="coerce").fillna(0.0) < 0.13) &
        (pd.to_numeric(pairs["prior_tpa_mean_tpm"], errors="coerce").fillna(0.0) >= 1.5)
    ).astype(int)
    pairs = add_pair_features(pairs)
    mdl = models.get("BOX_GAUSSIAN")
    if mdl is not None:
        pairs["model_p"] = predict_copula(mdl, pairs)[0]
    else:
        pairs["model_p"] = pairs["p_B1"]
    # pair combo maker limits: both legs fill required; L_combo = product of per-leg passive limits
    pairs["L_combo_bid"] = np.clip(pairs["L_bid_ast"] * pairs["L_bid_tpm"], 1e-4, 0.999)
    pairs["L_combo_1c"] = np.clip(pairs["L_1c_ast"] * pairs["L_1c_tpm"], 1e-4, 0.999)
    pairs["fill_combo_bid"] = ((pd.to_numeric(pairs["fill_at_L_ast"], errors="coerce").fillna(0) > 0) &
                               (pd.to_numeric(pairs["fill_at_L_tpm"], errors="coerce").fillna(0) > 0))
    pairs["fill_combo_1c"] = ((pd.to_numeric(pairs["fill_at_L_plus_1c_ast"], errors="coerce").fillna(0) > 0) &
                              (pd.to_numeric(pairs["fill_at_L_plus_1c_tpm"], errors="coerce").fillna(0) > 0))
    pairs["ask"] = np.clip(pairs["ask_ast"] * pairs["ask_tpm"], 1e-4, 0.999)
    pairs["gid"] = pairs["gid"].astype(str)
    pairs["wing_role"] = pd.to_numeric(pairs["wing_role"], errors="coerce").fillna(0)
    out_cells = {}
    formal = []
    cell_masks = {
        "SH_ALL_PAIRS": pd.Series(True, index=pairs.index),
        "SH_WING_PAIRS": pairs["wing_role"] >= 1,
    }
    seed_i = 0
    for name, mask in cell_masks.items():
        sub = pairs[mask].copy()
        if len(sub) == 0:
            out_cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique())}
        for tag, lim, fill in [("bid", "L_combo_bid", "fill_combo_bid"),
                               ("bid1c", "L_combo_1c", "fill_combo_1c")]:
            seed_i += 1
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i,
                                   rate=COMBO_MAKER, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask", "realized_minus_ask",
                    "roi_fill_ceil", "roi_fill_fee0", "n_games", "n_dates"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_gid"], co[tag]["p_roi_date"]] if x is not None]
                formal.append({
                    "id": f"MAKER|{name}|{tag}|roi_fill", "family": "MAKER", "fold": "F3",
                    "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill", 0)), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid"].get("roi_fill_ceil"),
                    "ci_date": co[tag]["ci_date"].get("roi_fill_ceil"),
                    "p_raw": float(max(pvals)) if pvals else None,
                    "n_dates": int(pt.get("n_dates", 0)),
                })
        out_cells[name] = co
    log(f"Shadow maker pairs: NBA rows={len(base):,}, pairs={len(pairs):,}, dates={len(dates)}, "
        f"cells={list(out_cells.keys())}")
    return {"shadow_cache_rows": raw_rows, "shadow_filtered_rows": int(len(sh)),
            "shadow_nba_rows": int(len(base)),
            "shadow_pair_rows": int(len(pairs)), "shadow_dates": dates,
            "cells": out_cells, "formal": formal}


# ------------------------------------------------------------------ Dabble Hedge stacks
def _hedge_table():
    d = json.load(open(DABBLE_JSON))
    return d.get("hedge", {}), d.get("all_in", {})


def _stack_dist(payout_table, groups):
    """groups: list of (p_list, p11_copula_or_None, rho). Returns miss distribution."""
    max_n = sum(len(g[0]) for g in groups)
    total = np.zeros(max_n + 1)
    total[0] = 1.0
    for ps, p11, rho in groups:
        m = len(ps)
        if m == 1:
            gd = np.array([ps[0], 1.0 - ps[0]])
        elif m == 2 and p11 is not None and np.isfinite(p11):
            p1, p2 = ps
            p11 = min(max(p11, max(0.0, p1 + p2 - 1.0)), min(p1, p2))
            p00 = 1.0 - p1 - p2 + p11
            gd = np.array([p11, max(0.0, p1 + p2 - 2.0 * p11), p00])
        else:
            r = float(np.clip(rho if np.isfinite(rho) else 0.0, 0.0, 0.9))
            zs = norm.ppf(np.clip(np.asarray(ps, float), 1e-5, 1 - 1e-5))
            gd = np.zeros(m + 1)
            sr = math.sqrt(r)
            sc = math.sqrt(1.0 - r)
            for f, w in zip(GH_F, GH_WN):
                q = norm.cdf((zs - sr * f) / max(sc, 1e-9))  # hits
                # Poisson-binomial misses
                dd = np.array([1.0])
                for qi in q:
                    dd = np.convolve(dd, np.array([1.0 - qi, qi]))  # 0 miss = hit
                # dd index k = hits? we constructed [miss, hit] -> index 1 = hit; convert: misses = m - hits
                gdm = dd[::-1]  # index 0 miss=0 = all hits
                gd += w * gdm
        total = np.convolve(total, gd)
    return total


def run_dabble_stacks(base, models, f3_pairs):
    out = {"stacks": {}, "summary": {}}
    try:
        hedge, all_in = _hedge_table()
    except Exception as e:
        out["error"] = str(e)
        return out
    pool = base.copy()
    pool["pid"] = pool["pid"].astype(str)
    pool["star_pid"] = pool["star_pid"].astype(str)
    pool["team"] = pool["team"].map(norm_team)
    pool = pool[pool["y"].notna()].copy()
    if len(pool) < 20:
        out["error"] = "insufficient_f3_legs"
        return out
    # lookup of paired copula p11 / rho from F3 pair model
    pair_lookup = {}
    if len(f3_pairs):
        mdl = models.get("BOX_GAUSSIAN")
        if mdl is not None:
            pr = f3_pairs.copy()
            pr["p_joint_model"] = predict_copula(mdl, pr)[0]
            pr["rho_model"] = predict_copula(mdl, pr)[1]
            for r in pr.itertuples(index=False):
                pair_lookup[(str(getattr(r, "ticker_ast")), str(getattr(r, "ticker_tpm")))] = (
                    float(r.p_joint_model), float(r.rho_model))
    rng = np.random.default_rng(SEED + 575)
    ns = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]
    legs_pool = pool.to_dict("records")
    n_pool = len(legs_pool)
    by_ticker = {str(l["ticker"]): l for l in legs_pool}
    pair_units = []
    if len(f3_pairs):
        for r in f3_pairs.itertuples(index=False):
            ta = str(getattr(r, "ticker_ast", ""))
            tw = str(getattr(r, "ticker_tpm", ""))
            if ta in by_ticker and tw in by_ticker:
                la, lw = by_ticker[ta], by_ticker[tw]
                if str(la["pid"]) != str(lw["pid"]):
                    pair_units.append((la, lw))
    by_n = {}
    for n in ns:
        if n > n_pool or hedge.get(str(n)) is None:
            continue
        table = {int(k): float(v) for k, v in hedge[str(n)].items()}
        nstack = DABBLE_NSTACK
        realized_net = []
        ev_ind_list = []
        ev_cop_list = []
        miss_rates = []
        dates_stack = []
        n_target_pairs = min(n // 2, len(pair_units))
        for si in range(nstack):
            # sample paired teammate legs (copula-relevant) + singles; unique players, >=2 teams
            legs = []
            for attempt in range(80):
                legs = []
                used_pid = set()
                if n_target_pairs > 0 and pair_units:
                    picked = 0
                    for j in rng.permutation(len(pair_units)):
                        la, lw = pair_units[int(j)]
                        pa, pw = str(la["pid"]), str(lw["pid"])
                        if pa in used_pid or pw in used_pid:
                            continue
                        used_pid.add(pa)
                        used_pid.add(pw)
                        legs.extend([la, lw])
                        picked += 1
                        if picked >= n_target_pairs:
                            break
                if len(used_pid) < len(legs) or len(legs) > n:
                    continue
                rem = n - len(legs)
                if rem > 0:
                    cand = rng.choice(n_pool, size=min(n_pool, max(rem * 3, rem)), replace=False)
                    for ci in cand:
                        l = legs_pool[int(ci)]
                        p = str(l["pid"])
                        if p in used_pid:
                            continue
                        used_pid.add(p)
                        legs.append(l)
                        if len(legs) == n:
                            break
                if len(legs) == n:
                    teams = set(str(l["team"]) for l in legs)
                    if len(teams) >= 2:
                        break
            pids = [str(l["pid"]) for l in legs]
            if len(set(pids)) < n or len(legs) < n:
                continue
            # realized misses
            ys = [int(l["y"]) for l in legs]
            misses = sum(1 - y for y in ys)
            pay_real = table.get(misses, 0.0)
            realized_net.append(pay_real - 1.0)
            dates_stack.append(str(legs[0].get("date", "")))
            # group by (gid, team) to model teammate copula pairs
            groups_map = {}
            for l in legs:
                key = (str(l["gid"]), str(l["team"]))
                groups_map.setdefault(key, []).append(l)
            groups_ind = []
            groups_cop = []
            for key, glegs in groups_map.items():
                ps = [float(np.clip(l["mid"], 1e-4, 1 - 1e-4)) for l in glegs]
                if len(glegs) == 1:
                    groups_ind.append((ps, None, 0.0))
                    groups_cop.append((ps, None, 0.0))
                else:
                    # find star ast + wing leg tickers if present
                    ast_legs = [l for l in glegs if str(l["series"]) == "KXNBAAST"]
                    wing_legs = [l for l in glegs if str(l["series"]) == "KXNBA3PT"]
                    if len(glegs) == 2 and len(ast_legs) == 1 and len(wing_legs) == 1:
                        tk = (str(ast_legs[0]["ticker"]), str(wing_legs[0]["ticker"]))
                        pj, rho_m = pair_lookup.get(tk, (None, 0.0))
                        if pj is None:
                            pj = ps[0] * ps[1]
                        groups_ind.append((ps, ps[0] * ps[1], 0.0))
                        groups_cop.append((ps, pj, rho_m))
                    else:
                        # independent fallback for multi-wing group; approximate rho=0
                        groups_ind.append(([p for p in ps], None, 0.0))
                        groups_cop.append(([p for p in ps], None, 0.0))
            d_ind = _stack_dist(table, groups_ind)
            d_cop = _stack_dist(table, groups_cop)
            ks = np.arange(len(d_ind))
            pay = np.array([table.get(int(k), 0.0) for k in ks])
            ev_ind_list.append(float(np.sum(d_ind * pay) - 1.0))
            ev_cop_list.append(float(np.sum(d_cop * pay) - 1.0))
            miss_rates.append(misses / n)
        if not realized_net:
            continue
        by_n[str(n)] = {
            "n_stacks": int(len(realized_net)),
            "payout_zero_miss_table": float(table.get(0, 0.0)),
            "mean_realized_net": float(np.mean(realized_net)),
            "median_realized_net": float(np.median(realized_net)),
            "mean_ev_independent": float(np.mean(ev_ind_list)),
            "mean_ev_copula": float(np.mean(ev_cop_list)),
            "mean_delta_ev_copula_minus_ind": float(np.mean(np.array(ev_cop_list) - np.array(ev_ind_list))),
            "frac_ev_copula_pos": float(np.mean(np.array(ev_cop_list) > 0)),
            "frac_ev_independent_pos": float(np.mean(np.array(ev_ind_list) > 0)),
            "mean_miss_rate": float(np.mean(miss_rates)),
            "n_dates": int(len(set(dates_stack))),
        }
    out["stacks"] = by_n
    if by_n:
        out["summary"] = {
            "n_legs_pool": int(len(pool)),
            "n_stack_sizes": int(len(by_n)),
            "mean_realized_net_all": float(np.mean([v["mean_realized_net"] for v in by_n.values()])),
            "mean_ev_ind_all": float(np.mean([v["mean_ev_independent"] for v in by_n.values()])),
            "mean_ev_cop_all": float(np.mean([v["mean_ev_copula"] for v in by_n.values()])),
            "mean_delta_ev_all": float(np.mean([v["mean_delta_ev_copula_minus_ind"] for v in by_n.values()])),
            "payout_tables": {k: [float(x) for x in all_in.get(k, [])] if isinstance(all_in, dict) else None
                              for k in []},
        }
    log(f"Dabble Hedge stacks: pool={len(pool):,}, sizes={list(by_n.keys())}")
    return out


# ------------------------------------------------------------------ empirical PBP validation
def pbp_validation(hist, feat_df, pbp_pair_df, pbp_team):
    emp = {
        "pbp_pair_rows": int(len(pbp_pair_df)),
        "pbp_team_games": int(len(pbp_team)),
        "pbp_assisted_fg": int(pbp_pair_df["ast_fg"].sum()) if len(pbp_pair_df) else 0,
        "pbp_assisted_3pm": int(pbp_pair_df["ast3"].sum()) if len(pbp_pair_df) else 0,
    }
    h = hist[(hist["season"] == "2025-26") & (hist["wing_role"] >= 1)].copy()
    if len(h) > 30:
        ok1 = h["pair_box_coupling"].notna() & h["pair_pbp_ast_share10"].notna()
        if ok1.sum() > 30:
            emp["corr_box_vs_pbp_pair_share"] = float(np.corrcoef(
                h.loc[ok1, "pair_box_coupling"], h.loc[ok1, "pair_pbp_ast_share10"])[0, 1])
            emp["n_corr1"] = int(ok1.sum())
        ok2 = h["pair_pbp_ast_share10"].notna() & h["wing_3pm_by_star_share10"].notna()
        if ok2.sum() > 30:
            emp["corr_pbp_share_vs_pbp_wing_share"] = float(np.corrcoef(
                h.loc[ok2, "pair_pbp_ast_share10"], h.loc[ok2, "wing_3pm_by_star_share10"])[0, 1])
        ok3 = h["drop_cov"].notna() & h["opp_pbp_c3_share_allowed10"].notna()
        if ok3.sum() > 30:
            emp["corr_box_drop_vs_pbp_opp_c3_allowed"] = float(np.corrcoef(
                h.loc[ok3, "drop_cov"], h.loc[ok3, "opp_pbp_c3_share_allowed10"])[0, 1])
        ok4 = h["pair_pbp_ast_share10"].notna()
        if ok4.sum() > 60:
            med = float(np.nanmedian(h.loc[ok4, "pair_pbp_ast_share10"]))
            flag = (h.loc[ok4, "pair_pbp_ast_share10"] >= med).astype(float)
            st = boot_diff_means(h.loc[ok4, "y"], flag, h.loc[ok4, "gid"].astype(str),
                                 h.loc[ok4, "date"].astype(str), seed=SEED + 9000, B=B_BOOT)
            st["median_split"] = med
            emp["joint_hit_high_vs_low_pbp_coupling"] = st
    log(f"PBP empirical validation: { {k: emp[k] for k in ['corr_box_vs_pbp_pair_share','corr_box_drop_vs_pbp_opp_c3_allowed'] if k in emp} }")
    return emp


# ------------------------------------------------------------------ gates
def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, f3_formal, maker_formal, pbp_formal, triples_formal,
                  cov, f3_out, shadow, thr):
    all_formal = hist_formal + pbp_formal + f3_formal + maker_formal + triples_formal
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("pair_dates", 0) >= 15)
    by_id = {r["id"]: r for r in all_formal}

    def prob_pass(fold, cell, metric, model="BOX_GAUSSIAN"):
        r = by_id.get(f"{fold}|{cell}|{model}|{metric}") or by_id.get(f"{fold}|{cell}|BOX_GAUSSIAN|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    r.get("n", 0) >= MIN_CELL_N)

    def f3_roi_pass(cell):
        c = f3_out["cells"].get(cell, {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        for tag in ["ROI_ALL", "ROI_EDGE"]:
            r = by_id.get(f"F3|{cell}|{tag}|roi")
            if r is None:
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("n_dates", 0) >= 15 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                return True
        return False

    deploy_cells, edge_cells, cell_detail = [], [], {}
    for cell in HIST_CELLS:
        ok_f1_b = prob_pass("F1", cell, "d_brier")
        ok_f1_l = prob_pass("F1", cell, "d_ll")
        ok_f2_b = prob_pass("F2", cell, "d_brier")
        ok_f2_l = prob_pass("F2", cell, "d_ll")
        ok_prob = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
        ok_f3 = f3_roi_pass(cell) if cov_gate else False
        if ok_prob:
            deploy_cells.append(cell)
        if ok_prob and ok_f3:
            edge_cells.append(cell)
        cell_detail[cell] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                             "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                             "prob_pass": ok_prob, "F3_roi_pass": ok_f3}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    maker_reduction_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if pt.get("n_dates", 0) >= 15 and pt.get("adverse_vs_all") is not None:
                pass
    deployable_fix = bool(len(deploy_cells) > 0 or len(maker_reduction_cells) > 0)
    as_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            pt = (c.get(tag) or {}).get("point") or {}
            if pt.get("n_fill", 0) >= MIN_ROI_N:
                as_cells.append({"cell": k, "tag": tag, "n_fill": pt.get("n_fill"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "roi_fill_ceil": pt.get("roi_fill_ceil")})
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": deployable_fix,
        "verdict": verdict, "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "cell_detail": cell_detail, "maker_reduction_cells": maker_reduction_cells,
        "maker_as_cells_note": as_cells,
        "n_formal_tests": int(len(all_formal)),
        "bh_le_005": int(sum(1 for r in all_formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in all_formal if (r.get("q_holm") or 1) <= 0.05)),
    }


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 50:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_BOX_GAUSSIAN"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT, "--family", FAMILY,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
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


# ------------------------------------------------------------------ report
def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    thr = results["thresholds"]
    L = []
    A = L.append
    A("# FBQ-575: NBA Star Drive-and-Kick AST YES x Corner-Wing 3PM YES Same-Game Teammate Copula vs Kalshi RFQ Combo Tax & Dabble Stacks")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Branching FBQ-550 (r=0.551 PBP coupling): test whether a PBP-weighted teammate copula (Star AST YES + Corner-Wing 3PM YES same-game teammate, conditioned on drop-coverage opponent) beats independent/static-correlation B1_market_close on joint hit probability and creates positive EV on 2-3 leg Kalshi RFQ combos and Dabble 6-16 leg Hedge stacks.")
    A("- Counter-hypothesis: any teammate-assist coupling and opponent drop-coverage conditioning are already priced in real-vig close/Kalshi ask marginals; exact fees, RFQ cutoff, clustered uncertainty and multiplicity control remove the edge; NO EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; one-leg rows={ha['one_leg_rows']:,}; star AST legs={ha['star_ast_legs']:,}; TPM legs={ha['tpm_legs']:,}; pair rows={ha['pairs_total']:,} by season={ha['pairs_by_season']}; wing pairs={ha['wing_pairs_by_season']}; games={ha['pair_games']:,}, dates={ha['pair_dates']:,}; base join match={fmt(ha['base_join_match_rate'],4)}, line match={fmt(ha['line_match_rate'],4)}.")
    A(f"- Historical joint diagnostics: y_ast mean={fmt(ha['y_ast_mean'],4)}, y_tpm mean={fmt(ha['y_tpm_mean'],4)}, joint hit={fmt(ha['joint_hit_rate'],4)} vs mean B1 independent joint={fmt(ha['mean_p_B1_joint'],4)}; PBP finite pairs={ha['pbp_pair_share_finite']:,}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAAST+KXNBA3PT): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA AST/3PT tickers={cov['nba_ast_3pt_tickers_dec']:,} across {cov['nba_ast_3pt_dates_dec']} ET dates; entry sides={cov['entry_ticker_sides']:,}; main-line sides={cov['main_line_sides']:,}; matched box={cov['matched_box_raw']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates; star AST x wing TPM pairs={cov['pair_rows']:,} over {cov['pair_dates']} ET dates and {cov['pair_games']} games (wing pairs={cov['pair_wing_rows']:,}, PBP finite={cov['pair_pbp_finite']:,}).")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; multi-date gate (15+ dates, 23k+ valid sides, 15+ pair dates)={results['gates']['coverage_gate']}.")
    A("- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main pairs. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A(f"- Pre-registered F1-train thresholds (q={thr['quantile']}, n={thr['f1_train_n']:,}): drop_cov>={fmt(thr['drop_cov'],4)}; pair_box_coupling>={fmt(thr['coupling_box'],4)}; PBP pair share (2025-26 train n={thr['pbp_train_n']:,})>={fmt(thr['pbp_coupling'],4)}.")
    A("")
    A("## Feature Engineering (Strictly Prior-Causal)")
    A("- Star = prior-10 rotation top-usage player on team; wing = role player with prior min>=12, prior usg share<0.13, prior 3PA>=1.5/g, G/F; one leg per player/stat closest to causal prior mean.")
    A("- PBP star-to-teammate assist-share weights: NBA PBP plays (2025-26 summary_slim + 2026-27 raw summaries) parsed into passer->shooter assisted FG/3PM/corner-3PM counts; causal prior-10 rolling pair assist share of star assists, star->wing 3PM share, share of wing 3PM assisted by star, pair assists per game (strict shift-1 by team/pair date).")
    A(f"- PBP pair coverage: pair rows={results['pbp']['empirical']['pbp_pair_rows']:,}; team-games={results['pbp']['empirical']['pbp_team_games']:,}; assisted FG={results['pbp']['empirical']['pbp_assisted_fg']:,}; assisted 3PM={results['pbp']['empirical']['pbp_assisted_3pm']:,}.")
    emp = results["pbp"]["empirical"]
    A(f"- Box-proxy vs PBP validation (2025-26 wing pairs): corr(box pair coupling vs PBP pair assist share)={fmt(emp.get('corr_box_vs_pbp_pair_share'),3)} (n={emp.get('n_corr1',0)}); corr(box drop coverage vs PBP opponent corner-3 allowed share)={fmt(emp.get('corr_box_drop_vs_pbp_opp_c3_allowed'),3)}; corr(PBP pair share vs wing 3PM assisted share)={fmt(emp.get('corr_pbp_share_vs_pbp_wing_share'),3)}.")
    hd = emp.get("joint_hit_high_vs_low_pbp_coupling") or {}
    if hd:
        A(f"- 2025-26 wing-pair joint hit by median PBP star->wing assist share: high={fmt(hd.get('mean_high'),3)} (n={hd.get('n_high')}) vs low={fmt(hd.get('mean_low'),3)} (n={hd.get('n_low')}); delta={fmt(hd.get('delta'),4)} CI_gid={fmt_ci(hd.get('ci_gid'),4)} CI_date={fmt_ci(hd.get('ci_date'),4)}.")
    A("- Opponent drop coverage: box opp_pack_paint_index (prior-10 3PA share allowed - 2PA share allowed); PBP opponent prior-10 corner-3 allowed share (2025-26/2026-27).")
    A("- Copula families: Gaussian, Student-t (df=5), Clayton (theta=exp(eta)); each copula is fit on the 4-cell joint likelihood with fixed real-vig/Kalshi marginals (residual dependence over market marginals); B1_market_close joint baseline = product of market marginals (independent).")
    A("")
    A("## F1/F2 OOS Joint Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary BOX_GAUSSIAN)")
    A("| Fold | Cell | n | Hit | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            st = c.get("BOX_GAUSSIAN") or {}
            if not st:
                continue
            rb = byid.get(f"{fold}|{cell}|BOX_GAUSSIAN|d_brier", {})
            rl = byid.get(f"{fold}|{cell}|BOX_GAUSSIAN|d_ll", {})
            A(f"| {fold} | {cell} | {c['n']} | {fmt(c['hit_rate'],3)} | {fmt(st['brier_market'],4)} | {fmt(st['brier_model'],4)} | "
              f"{fmt(st['d_brier'],4)} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | "
              f"{fmt(st['d_ll'],4)} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(rb.get('q_bh'),4)} | {fmt(rb.get('q_holm'),4)} |")
    A("")
    A("Family robustness (F1/F2 dBrier by cell; negative beats B1 independent market joint):")
    A("| Fold | Cell | Gaussian dBrier | StudentT dBrier | Clayton dBrier | Static Gaussian dBrier |")
    A("|---|---|---:|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            vals = []
            for m in ["BOX_GAUSSIAN", "BOX_STUDENTT", "BOX_CLAYTON", "STATIC_GAUSSIAN"]:
                vals.append(fmt((c.get(m) or {}).get("d_brier"),4))
            A(f"| {fold} | {cell} | " + " | ".join(vals) + " |")
    A("")
    pa = results.get("pbp_arm", {})
    if pa.get("split"):
        sp = pa["split"]
        A(f"## Supplementary PBP In-Season Arm (2025-26 chronological cut={sp['cut_date']}; train={sp['train_n']:,}, test={sp['test_n']:,})")
        A("| Cell | n | Hit | dBrier vs B1 | CI_gid | CI_date | dLL | CI_gid dLL |")
        A("|---|---:|---:|---:|---|---|---:|---|")
        for cell in PBP_CELLS:
            c = sp["cells"].get(cell)
            if not c or c.get("insufficient"):
                continue
            A(f"| {cell} | {c['n']} | {fmt(c['hit_rate'],3)} | {fmt(c['d_brier'],4)} | {fmt_ci(c['ci_gid']['d_brier'])} | {fmt_ci(c['ci_date']['d_brier'])} | {fmt(c['d_ll'],4)} | {fmt_ci(c['ci_gid']['d_ll'])} |")
        A("")
    A("## F3 Dec-2026 Real Kalshi Pair Results (2-leg RFQ combo cost = ask_ast*ask_tpm*1.0854 + exact ceil taker fee; B1 mid marginals)")
    A("| Cell | n | Games | Dates | Hit | Mean model p | Mean B1 p | Mean combo ask | Mean cost | ROI_ALL | CI_gid ROI | CI_date ROI | ROI_EDGE | n_edge | ROI_EDGE CI_gid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|")
    for cell in F3_CELLS:
        c = results["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        a = c.get("ROI_ALL") or {}
        e = c.get("ROI_EDGE") or {}
        A(f"| {cell} | {c['n']} | {c['n_games']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_p_model'],4)} | "
          f"{fmt(c['mean_p_B1_mid'],4)} | {fmt(c['mean_combo_ask'],4)} | {fmt(c['mean_cost'],4)} | {pct(a.get('roi'))} | "
          f"{pct_ci(a.get('ci_gid'))} | {pct_ci(a.get('ci_date'))} | {pct(e.get('roi'))} | {e.get('n',0)} | {pct_ci(e.get('ci_gid'))} |")
    A(f"- RFQ empirical cut applied: SLQ-028/FBQ-404 <25x median cost multiplier={RFQ_CUT_LT25}; pre-cut ROI reported in JSON for every cell; realized 2-leg joint hit={fmt(results['f3'].get('realized_joint_hit'),4)} over n={results['f3'].get('n_total',0):,} pairs / {results['f3'].get('pair_dates',0)} ET dates.")
    tr = results.get("triples", {})
    if tr.get("cells"):
        A("")
        A("### 3-leg RFQ combo diagnostic (Star AST + two teammate wing TPM; Gaussian equicorrelation copula)")
        A("| Cell | n | Dates | Hit | Model p | B1 p | Mean cost | ROI_ALL | CI_gid | ROI_EDGE |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
        for cell, c in tr["cells"].items():
            if not c or c.get("insufficient"):
                continue
            a = c.get("ROI_ALL") or {}
            e = c.get("ROI_EDGE") or {}
            A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c.get('mean_p_model'),4)} | {fmt(c.get('mean_p_B1'),4)} | {fmt(c.get('mean_cost'),4)} | {pct(a.get('roi'))} | {pct_ci(a.get('ci_gid'))} | {pct(e.get('roi'))} |")
    A("")
    sh = results.get("shadow_maker", {})
    A("## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)")
    A(f"- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: total shadow rows={sh.get('shadow_cache_rows',0):,}, filtered NBA AST/3PT YES rows={sh.get('shadow_filtered_rows',0):,}, matched main-line rows={sh.get('shadow_nba_rows',0):,}, pair rows={sh.get('shadow_pair_rows',0):,}, dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates; cannot qualify EDGE); strict min ask<=L at bid and bid+1c; combo maker fee rate={COMBO_MAKER}.")
    for k, c in (sh.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"- {k} | {tag}: n={pt.get('n',0)}, fills={pt.get('n_fill',0)}, fill_rate={fmt(pt.get('fill_rate'),3)}, y_fill={fmt(pt.get('y_fill'),3)}, y_all={fmt(pt.get('y_all'),3)}, AS={fmt(pt.get('adverse_vs_all'),4)} CI_gid={fmt_ci(cc.get('ci_gid',{}).get('adverse_vs_all'))}, ROI_fill={pct(pt.get('roi_fill_ceil'))} CI_gid={pct_ci(cc.get('ci_gid',{}).get('roi_fill_ceil'))} CI_date={pct_ci(cc.get('ci_date',{}).get('roi_fill_ceil'))}.")
    A("")
    db = results.get("dabble", {})
    A("## Dabble 6-16 Leg Hedge Stack Pricing (payout curve from data/dabble_payouts.json; independent vs pair-copula EV)")
    if db.get("stacks"):
        A("| Legs | Stacks | Realized net | EV independent | EV copula | Delta EV (cop - ind) | Frac EV cop>0 | Frac EV ind>0 |")
        A("|---:|---:|---:|---:|---:|---:|---:|---:|")
        for n, v in db["stacks"].items():
            A(f"| {n} | {v['n_stacks']} | {fmt(v['mean_realized_net'],4)} | {fmt(v['mean_ev_independent'],4)} | {fmt(v['mean_ev_copula'],4)} | {fmt(v['mean_delta_ev_copula_minus_ind'],4)} | {fmt(v['frac_ev_copula_pos'],2)} | {fmt(v['frac_ev_independent_pos'],2)} |")
        sm = db.get("summary") or {}
        A(f"- Pooled F3 settled legs={sm.get('n_legs_pool',0):,}; mean realized net={fmt(sm.get('mean_realized_net_all'),4)} vs independent EV={fmt(sm.get('mean_ev_ind_all'),4)} vs copula EV={fmt(sm.get('mean_ev_cop_all'),4)}; mean delta EV={fmt(sm.get('mean_delta_ev_all'),4)}. Diagnostic only (sampled stacks, standard hedge table, no boosted/shielded/same-game adjustment).")
    else:
        A(f"- Dabble stacks not estimable: {db.get('error','no rows')}.")
    A("")
    A("## Gates & Ruling")
    g = results["gates"]
    A(f"- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ pair dates)={g['coverage_gate']}; formal tests={g['n_formal_tests']}; BH<=0.05={g['bh_le_005']}; Holm<=0.05={g['holm_le_005']}; EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; deploy cells={g['deploy_cells']}; edge cells={g['edge_cells']}.")
    A(f"- Cell gate detail: {g['cell_detail']}.")
    A(f"- Verdict: **{verdict}**.")
    A("")
    A("## Frozen Evaluator & Blind Recompute")
    fe = results.get("frozen_evaluator", {})
    br = results.get("blind_recompute") or {}
    A(f"- Frozen evaluator preds rows={fe.get('preds_rows',0)}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics',{}), sort_keys=True)}; blind recompute result={br.get('result')}, n_recomputed={br.get('n_recomputed')}.")
    A("")
    A("## Limitations")
    A("- PBP pair assist data exists only for 2025-26 and 2026-27; F1 2023-24/2024-25 and most F2 training rely on box-score coupling proxies validated against PBP in 2025-26.")
    A("- Historical consensus_main marginals carry sportsbook vig; copula dependence estimated on fixed market marginals can absorb joint-level vig miscalibration. Static Gaussian copula is reported as a comparator.")
    A("- F3 2-leg pair sample with both legs 35-70c is thin; the broader 25-75c and all-pair cells are the powered cells. 3-leg combos use an equicorrelation Gaussian approximation.")
    A("- Shadow maker cache covers 10 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate; pair simultaneous fill is proxied by both legs' strict pre-tip ask crossing their bids.")
    A("- Dabble Hedge stack EV uses the saved US payout JSON, sampled stacks, and standard picks only (no boosts/shields/same-game payout adjustment); diagnostic, not a gate.")
    A("")
    A("## Artifacts")
    A(f"- Script `{STEM}.py`; metrics `{STEM}.json`; report `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-575 verified summary (2026-12-25)"
    ha = results["historical_audit"]
    cov = results["coverage"]
    g = results["gates"]
    f1c = results["historical_folds"]["F1"]["cells"]
    f2c = results["historical_folds"]["F2"]["cells"]

    def cs(cells, cell):
        c = cells.get(cell, {})
        st = c.get("BOX_GAUSSIAN") or {}
        if not st:
            return "insufficient"
        return (f"n={c.get('n',0)}, dBrier={fmt(st.get('d_brier'),4)} CI_gid={fmt_ci(st.get('ci_gid',{}).get('d_brier'))} "
                f"dLL={fmt(st.get('d_ll'),4)} CI_gid={fmt_ci(st.get('ci_gid',{}).get('d_ll'))}")

    f3w = results["f3"]["cells"].get("WING_PAIRS", {})
    f3a = results["f3"]["cells"].get("ALL_PAIRS", {})
    f3w_roi = (f3w.get("ROI_ALL") or {})
    f3a_roi = (f3a.get("ROI_ALL") or {})
    sh = results.get("shadow_maker", {})
    fe = results.get("frozen_evaluator", {})
    br = results.get("blind_recompute") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); formal tests={g['n_formal_tests']}, "
          f"BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B={results['bootstrap_B']} gid/ET-date clustered.")
    s2 = (f"2. **Data/guardrails:** historical real-vig consensus_main pairs={ha['pairs_total']:,} (2023-24..2025-26; translated_main_fair used=0), "
          f"star AST legs={ha['star_ast_legs']:,}, TPM legs={ha['tpm_legs']:,}; PBP pair rows={results['pbp']['empirical']['pbp_pair_rows']:,}, "
          f"box-vs-PBP coupling corr={fmt(results['pbp']['empirical'].get('corr_box_vs_pbp_pair_share'),3)}; ET slate_date joins, Nov 28-29 excluded, DNP excluded.")
    s3 = (f"3. **F1/F2 OOS joint prob vs B1_market_close (BOX_GAUSSIAN):** F1 WING_PAIRS {cs(f1c,'WING_PAIRS')}; F2 WING_PAIRS {cs(f2c,'WING_PAIRS')}; "
          f"F1 ALL_PAIRS {cs(f1c,'ALL_PAIRS')}; F2 ALL_PAIRS {cs(f2c,'ALL_PAIRS')}; deploy cells={g['deploy_cells']}; edge cells={g['edge_cells']}.")
    s4 = (f"4. **F3 Dec-2026 real-ask RFQ combos + maker + Dabble:** coverage gate={g['coverage_gate']} (settled ET dates={cov['settled_et_dates_dec']}, "
          f"valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, pair dates={cov['pair_dates']}); WING_PAIRS n={f3w.get('n',0)} dates={f3w.get('n_dates',0)} "
          f"ROI_ALL={pct(f3w_roi.get('roi'))} CI_gid={pct_ci(f3w_roi.get('ci_gid'))}; ALL_PAIRS n={f3a.get('n',0)} ROI_ALL={pct(f3a_roi.get('roi'))} "
          f"CI_gid={pct_ci(f3a_roi.get('ci_gid'))}; shadow maker pair rows={sh.get('shadow_pair_rows',0)} dates={len(sh.get('shadow_dates',[]))} (diagnostic <15).")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; frozen_evaluator rows={fe.get('preds_rows',0)} "
          f"blind_recompute={br.get('result')}; temp preds deleted; zero translated_main_fair/synthetic ROI claims; real-vig consensus_main/real Kalshi asks only; "
          f"RFQ cut {RFQ_CUT_LT25}+exact ceil taker fees; maker_fill_simulator fill-conditional; no SQLite opened, no live wiring/API/secrets/bets/git push.")
    txt = open(MASTER, encoding="utf-8").read() if os.path.exists(MASTER) else ""
    prefix = txt.rstrip("\n") + "\n" if txt else ""
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join([marker] + [s1, s2, s3, s4, s5]) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ------------------------------------------------------------------ main
def main():
    log(f"start {STUDY} fast={FAST}")
    for pth in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if pth.exists():
            if FAST:
                pth.unlink()
            else:
                raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")
    res_map, res_counts = load_results_map()
    pg_all, tg_all, pg_raw = load_combined_box()
    feat_df, team_df = build_features(pg_all, tg_all)
    pbp_pair_df, pbp_team = parse_pbp_pairs()
    pbp_pair_feats, pbp_def = build_pbp_pair_features(pbp_pair_df, pbp_team, feat_df, pg_all)
    hist_pairs, hist_audit = load_hist_pairs(feat_df, pbp_pair_feats, pbp_def)
    thr = prereg_thresholds(hist_pairs)
    hist_folds, hist_formal = run_hist_folds(hist_pairs, thr)
    models_final, n_pbp_fit = fit_final_models(hist_pairs)
    pbp_out, pbp_formal = run_pbp_arm(hist_pairs, thr)
    f3_base, f3_pairs, cov = load_f3_pairs(feat_df, pg_raw, res_map, pbp_pair_feats, pbp_def)
    f3_pairs = predict_f3(f3_pairs, models_final) if len(f3_pairs) else f3_pairs
    f3_out, f3_formal = eval_f3_pairs(f3_pairs, cov, thr) if len(f3_pairs) else ({"cells": {}, "primary_panel": None, "main_base_n": 0}, [])
    f3_out["realized_joint_hit"] = float(f3_pairs["y"].mean()) if len(f3_pairs) else None
    f3_out["n_total"] = int(len(f3_pairs))
    f3_out["pair_dates"] = int(f3_pairs["date"].nunique()) if len(f3_pairs) else 0
    triples_out, triples_formal = eval_f3_triples(f3_pairs, f3_base, models_final) if len(f3_base) and len(f3_pairs) else ({"cells": {}, "formal": []}, [])
    shadow = run_shadow_maker(f3_base, thr, models_final) if len(f3_base) else {"cells": {}, "formal": [], "shadow_pair_rows": 0, "shadow_dates": []}
    maker_formal = shadow.pop("formal", [])
    dabble = run_dabble_stacks(f3_base, models_final, f3_pairs) if len(f3_base) else {"error": "no_f3"}
    emp = pbp_validation(hist_pairs, feat_df, pbp_pair_df, pbp_team)
    pbp_out["empirical"] = emp
    all_formal = finalize_formal(hist_formal + pbp_formal + f3_formal + maker_formal + triples_formal)
    gates = compute_gates(hist_formal, f3_formal, maker_formal, pbp_formal, triples_formal,
                          cov, f3_out, shadow, thr)
    primary_panel = f3_out.pop("primary_panel", None) if isinstance(f3_out, dict) else None
    fe, blind = run_frozen_eval(primary_panel)
    results = {
        "study": STUDY,
        "title": "NBA Star Drive-and-Kick AST YES x Corner-Wing 3PM YES Same-Game Teammate Copula vs Kalshi RFQ Combo Tax & Dabble Stacks",
        "generated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "historical_audit": hist_audit, "thresholds": thr,
        "results_counts": res_counts, "historical_folds": hist_folds,
        "pbp": {"empirical": emp, "arm": pbp_out.get("split"), "n_final_pbp_train": int(n_pbp_fit)},
        "pbp_arm": pbp_out,
        "f3": {"cells": f3_out.get("cells", {}), "realized_joint_hit": f3_out.get("realized_joint_hit"),
               "n_total": f3_out.get("n_total", 0), "pair_dates": f3_out.get("pair_dates", 0)},
        "triples": triples_out, "shadow_maker": shadow, "dabble": dabble,
        "formal_tests": all_formal, "gates": gates,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "spread_max": SPREAD_MAX,
                   "taker_fee": TAKER, "maker_fee": MAKER, "combo_maker_fee": COMBO_MAKER,
                   "rfq_cut_lt25": RFQ_CUT_LT25, "thr_q": THR_Q, "df_t": DF_T,
                   "coupling_box_feats": COUPLING_BOX_FEATS, "pbp_feats": PBP_FEATS,
                   "families": ["gaussian", "student_t", "clayton"],
                   "models_final_theta": {k: ([float(x) for x in v["theta"]] if v is not None else None)
                                          for k, v in models_final.items()}},
    }
    safe = sanitize(results)
    txt_json = json.dumps(safe, indent=2, allow_nan=False)
    if re.search(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|-?INF|Infinity|-Infinity)(?![A-Za-z0-9_])", txt_json):
        raise SystemExit("non-finite token in JSON")
    OUT_JSON.write_text(txt_json + "\n", encoding="utf-8")
    md = write_report(safe, gates["verdict"])
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")
    v = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2000:], flush=True)
    if v.returncode == 0 and not FAST:
        append_master(safe, gates["verdict"])
    elif FAST:
        log("FAST smoke run: MASTER append skipped")
    else:
        log("MASTER append SKIPPED because verifier failed")
    print(json.dumps({
        "verdict": gates["verdict"], "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"], "coverage_gate": gates["coverage_gate"],
        "formal_tests": gates["n_formal_tests"], "bh_le_005": gates["bh_le_005"],
        "holm_le_005": gates["holm_le_005"], "deploy_cells": gates["deploy_cells"],
        "edge_cells": gates["edge_cells"], "hist_pairs": hist_audit["pairs_total"],
        "f3_pairs": cov.get("pair_rows", 0), "f3_pair_dates": cov.get("pair_dates", 0),
        "verify_rc": v.returncode, "frozen_metrics": fe.get("metrics"),
        "blind_result": (blind or {}).get("result"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
