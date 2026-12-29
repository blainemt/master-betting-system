#!/usr/bin/env python3
"""FBQ-493: NBA Alt-Rungs (80-89c Cap): YES F_no_bust20 + Strict Minutes-Floor
(min_L10>=28) & Low-Blowout-Risk Localization.

Research only. Read-only derived parquet/json + existing modules. No bets, no APIs,
no secrets, no live wiring, no SQLite writes. Writes only under research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair (fair==ask) rows are BANNED.
     F1/F2 use real-vig consensus_main NBA only; F3 uses real Kalshi asks
     (spread<=0.05, exact ceil taker fee, ET slate_date, DNP/scalar excluded).
  2. ET slate_date joins: F3 dates from game_start_utc -> America/New_York;
     requires full 15+ ET date Dec-2026 quote_time_log + results.jsonl coverage.
     Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip]).

Local compute: Python + NumPy + SciPy + pandas, compact JSON/MD output only.
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import os
import resource
import subprocess
import sys
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time()-T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
OUT_STEM = "fbq493_nba_alt_rung_80_89_fnb20_minutes_floor_localization"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ410_PATH = os.path.join(HERE, "fbq410_cos065_nba_matchup_scheme_pace_rebound_locks.py")
FBQ463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TMP_PREDS = os.path.join(HERE, "_fbq493_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq493_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq493_tmp_claim.json")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
PLAYER_FEATURES_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")

SEED = 4932026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
STATS = ("pts", "reb", "ast", "tpm")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}
MIN_FLOOR = 28.0
LOW_BLOWOUT_EXP_MAX = 9.0
LOW_BLOWOUT_PULL_MAX = 0.25
LOW_FOUL_GE4_MAX = 0.10

MODELS = ("v1", "v2", "v493")
# Strict 80-89c cap is the PRIMARY band; 80_90 reproduces FBQ-463; rung90 isolates
# the exact 0.90 rung excluded by the strict cap; 90_99 is the contrast rung.
BANDS = [
    ("80_89", 0.80, 0.8900001),
    ("80_90", 0.80, 0.9000001),
    ("rung90", 0.90, 0.9000001),
    ("90_99", 0.9000001, 0.9900001),
    ("65_79", 0.65, 0.80),
]
PRIMARY_BAND = "80_89"
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}


# ---------------------------------------------------------------------------
# Module loading
# ---------------------------------------------------------------------------
def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m463 = _load("fbq463_mod", FBQ463_PATH)
m410 = _load("fbq410_mod", FBQ410_PATH)
sim = _load("maker_fill_simulator", os.path.join(HERE, "maker_fill_simulator.py"))

safe = m463.safe
logit = m463.logit
fee_taker_ceil = m463.fee_taker_ceil
fee_maker_ceil = m463.fee_maker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
boot_two_group = m463.boot_two_group
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
standardize_fit = m463.standardize_fit
transform_X = m463.transform_X
fit_soft_models = m463.fit_soft_models
score_soft = m463.score_soft
_json_clean = m463._json_clean
_fmt = m463._fmt
_ci = m463._ci


# ---------------------------------------------------------------------------
# Extra causal features (strictly pre-tip)
# ---------------------------------------------------------------------------
def build_player_extra(box_p, box_team):
    """Per-pid combined played-game history (pkl + box) with margin."""
    bt = box_team.copy()
    bt["margin_box"] = pd.to_numeric(bt["pts"], errors="coerce") - pd.to_numeric(bt["o_pts"], errors="coerce")
    mmap = {(str(r.gid), str(r.team)): float(r.margin_box) for r in bt.itertuples(index=False)}
    bp = box_p.copy()
    bp["margin"] = [mmap.get((str(g), str(tm)), np.nan) for g, tm in zip(bp["gid"], bp["team"])]
    bp["starter"] = 0

    pf = pd.read_pickle(PLAYER_FEATURES_PATH)
    cols = ["gid", "pid", "date", "team", "starter", "min", "pf", "margin", "pts", "reb", "ast", "tpm"]
    pfc = pf[cols].copy()
    bpc = bp[cols].copy()
    for d in (pfc, bpc):
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        d["date"] = d["date"].astype(str).str[:10]
        for c in ["min", "pf", "margin"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    hp = pd.concat([pfc, bpc], ignore_index=True)
    hp = hp[np.isfinite(hp["min"]) & (hp["min"] > 0)].copy()
    hp = hp.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    ords = pd.to_datetime(hp["date"]).map(datetime.toordinal).to_numpy(np.int32)
    pids = hp["pid"].to_numpy()
    bounds = np.flatnonzero(np.concatenate(([True], pids[1:] != pids[:-1], [True])))
    per = {}
    for bi in range(len(bounds) - 1):
        s, e = int(bounds[bi]), int(bounds[bi + 1])
        pid = str(pids[s])
        per[pid] = {
            "ords": ords[s:e],
            "min": hp["min"].to_numpy(float)[s:e],
            "pf": hp["pf"].to_numpy(float)[s:e],
            "margin": hp["margin"].to_numpy(float)[s:e],
        }
    return per, hp


def build_team_extra(box_team):
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tgx = pd.DataFrame({
        "date": pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d"),
        "team": tg["team"].map(m410.norm_team),
        "margin": pd.to_numeric(tg["margin"], errors="coerce"),
    })
    btx = pd.DataFrame({
        "date": box_team["date"].astype(str).str[:10],
        "team": box_team["team"].map(m410.norm_team),
        "margin": pd.to_numeric(box_team["pts"], errors="coerce") - pd.to_numeric(box_team["o_pts"], errors="coerce"),
    })
    tall = pd.concat([tgx, btx], ignore_index=True)
    tall = tall[np.isfinite(tall["margin"])].drop_duplicates(["team", "date"]).sort_values(
        ["team", "date"]).reset_index(drop=True)
    tot = tall["team"].to_numpy()
    tords = pd.to_datetime(tall["date"]).map(datetime.toordinal).to_numpy(np.int32)
    tb = np.flatnonzero(np.concatenate(([True], tot[1:] != tot[:-1], [True])))
    tper = {}
    for bi in range(len(tb) - 1):
        s, e = int(tb[bi]), int(tb[bi + 1])
        tper[str(tot[s])] = {"ords": tords[s:e], "margin": tall["margin"].to_numpy(float)[s:e]}
    return tper


def _dord(dstr):
    try:
        return datetime.fromisoformat(str(dstr)[:10]).toordinal()
    except Exception:
        return None


def player_feat(per, pid, dstr):
    h = per.get(str(pid))
    if h is None:
        return None
    dord = _dord(dstr)
    if dord is None:
        return None
    idx = int(np.searchsorted(h["ords"], dord, side="left"))
    if idx < 5:
        return None
    n = idx
    last10 = slice(max(0, n - 10), n)
    last20 = slice(max(0, n - 20), n)
    mn = h["min"]
    pfv = h["pf"][last10]
    min_L10 = float(np.min(mn[last10])) if (n - max(0, n - 10)) >= 5 else np.nan
    min_L5 = float(np.min(mn[max(0, n - 5):n])) if min(5, n) >= 3 else np.nan
    min_mean10 = float(np.mean(mn[last10]))
    min_sd10 = float(np.std(mn[last10], ddof=1)) if (n - max(0, n - 10)) > 1 else np.nan
    min_med10 = float(np.median(mn[last10]))
    pf_mean10 = float(np.mean(pfv))
    pf_ge4_frac10 = float(np.mean(pfv >= 4)) if len(pfv) else np.nan
    pf_ge5_frac10 = float(np.mean(pfv >= 5)) if len(pfv) else np.nan
    foul_p36_10 = float(36.0 * np.nansum(pfv) / max(np.nansum(mn[last10]), 1e-6))
    mg = h["margin"][last20]
    mn20 = mn[last20]
    ok = np.isfinite(mg) & np.isfinite(mn20)
    mg, mn20 = mg[ok], mn20[ok]
    blow = np.abs(mg) >= 12
    close = np.abs(mg) < 8
    if blow.sum() >= 2 and close.sum() >= 2:
        blow_min_drop = float(np.mean(mn20[blow]) - np.mean(mn20[close]))
        blow_pull_rate = float(np.mean(mn20[blow] <= 0.8 * np.mean(mn20)))
    else:
        blow_min_drop = np.nan
        blow_pull_rate = np.nan
    return dict(min_L10=min_L10, min_L5=min_L5, min_mean10=min_mean10, min_sd10=min_sd10,
                min_med10=min_med10, pf_mean10=pf_mean10, pf_ge4_frac10=pf_ge4_frac10,
                pf_ge5_frac10=pf_ge5_frac10, foul_p36_10=foul_p36_10,
                blowout_min_drop=blow_min_drop, blowout_pull_rate20=blow_pull_rate,
                n_hist_played=float(n))


def team_feat(tper, team, dstr):
    h = tper.get(str(team))
    if h is None:
        return None
    dord = _dord(dstr)
    if dord is None:
        return None
    idx = int(np.searchsorted(h["ords"], dord, side="left"))
    if idx < 3:
        return None
    m = h["margin"][max(0, idx - 10):idx]
    return dict(net10=float(np.mean(m)), brate10=float(np.mean(np.abs(m) >= 12)))


PCOLS = ["min_L10", "min_L5", "min_mean10", "min_sd10", "min_med10", "pf_mean10",
         "pf_ge4_frac10", "pf_ge5_frac10", "foul_p36_10", "blowout_min_drop",
         "blowout_pull_rate20", "n_hist_played"]


def attach_extra_features(d, per, tper):
    d = d.copy()
    keys = list(dict.fromkeys(zip(d["pid"].astype(str), d["date"].astype(str).str[:10])))
    cache = {k: player_feat(per, *k) for k in keys}
    for c in PCOLS:
        d[c] = [cache[(str(p), str(dt)[:10])][c] if cache.get((str(p), str(dt)[:10])) else np.nan
                for p, dt in zip(d["pid"], d["date"])]
    tkeys = set()
    for col in ("team", "opp"):
        tkeys |= set(zip(d[col].astype(str), d["date"].astype(str).str[:10]))
    tcache = {k: team_feat(tper, *k) for k in tkeys}
    own = [tcache.get((str(t), str(dt)[:10])) for t, dt in zip(d["team"], d["date"])]
    opp = [tcache.get((str(o), str(dt)[:10])) for o, dt in zip(d["opp"], d["date"])]
    d["team_net10"] = [x["net10"] if x else np.nan for x in own]
    d["opp_net10"] = [x["net10"] if x else np.nan for x in opp]
    d["team_brate10"] = [x["brate10"] if x else np.nan for x in own]
    d["opp_brate10"] = [x["brate10"] if x else np.nan for x in opp]
    d["exp_abs_margin"] = np.abs(
        pd.to_numeric(d["team_net10"], errors="coerce") - pd.to_numeric(d["opp_net10"], errors="coerce"))
    return d


# New creative t2735u features (all strictly pre-tip, full F3 coverage)
NEW_FEATS = [
    "f493_min_L10", "f493_min_L10_margin", "f493_min_L5", "f493_min_sd10",
    "f493_min_med10", "f493_pf_ge4_frac10", "f493_foul_p36_10",
    "f493_blowout_pull_rate20", "f493_blowout_min_drop", "f493_exp_abs_margin",
    "f493_team_brate10", "f493_minL10_x_cushion", "f493_minL10_x_fnb",
    "f493_lowblow_x_cushion", "f493_lowfoul_x_cushion", "f493_lowblow_x_minL10",
    "f493_rest_min_x_floor", "f493_minL10_x_pace",
]


def _num(df, name, default=np.nan):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").to_numpy(dtype=float)
    return np.full(len(df), default, dtype=float)


def add_493_features(d):
    """Add boolean masks + continuous t2735u creative features."""
    d = d.copy()
    n = len(d)
    minL10 = _num(d, "min_L10")
    minL5 = _num(d, "min_L5")
    min_sd = _num(d, "min_sd10")
    min_med = _num(d, "min_med10")
    pf_ge4 = _num(d, "pf_ge4_frac10")
    foul_p36 = _num(d, "foul_p36_10")
    blow_pull = _num(d, "blowout_pull_rate20")
    blow_drop = _num(d, "blowout_min_drop")
    exp_margin = _num(d, "exp_abs_margin")
    brate = _num(d, "team_brate10")
    side = pd.to_numeric(d.get("side_yes", 0), errors="coerce").fillna(0).to_numpy() == 1
    sgn = np.where(side, 1.0, -1.0)
    fnb = d["fnb20"].astype(bool).to_numpy()
    cush = np.nan_to_num(_num(d, "f_cushion"), nan=0.0) if "f_cushion" in d.columns else np.zeros(n)
    pace = np.nan_to_num(_num(d, "pace_match"), nan=100.0)
    rate = np.nan_to_num(_num(d, "prior_rate"), nan=0.0)
    b2b = np.nan_to_num(_num(d, "b2b"), nan=0.0)
    if not np.isfinite(pd.to_numeric(d.get("b2b", pd.Series(dtype=float)), errors="coerce")).any():
        b2b = np.nan_to_num(_num(d, "b_b2b"), nan=0.0)

    d["mask_minL10"] = np.isfinite(minL10) & (minL10 >= MIN_FLOOR)
    d["mask_low_blowout"] = (
        np.isfinite(exp_margin) & (exp_margin <= LOW_BLOWOUT_EXP_MAX) &
        np.isfinite(blow_pull) & (blow_pull <= LOW_BLOWOUT_PULL_MAX)
    )
    d["mask_low_foul"] = np.isfinite(pf_ge4) & (pf_ge4 <= LOW_FOUL_GE4_MAX)
    d["mask_fnB20"] = fnb

    feats = {
        "f493_min_L10": np.clip(minL10, 0, 48) / 10.0,
        "f493_min_L10_margin": np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0,
        "f493_min_L5": np.clip(minL5, 0, 48) / 10.0,
        "f493_min_sd10": -np.clip(min_sd, 0, 15) / 5.0,
        "f493_min_med10": np.clip(min_med, 0, 48) / 10.0,
        "f493_pf_ge4_frac10": -np.clip(pf_ge4, 0, 1),
        "f493_foul_p36_10": -np.clip(foul_p36, 0, 8) / 5.0,
        "f493_blowout_pull_rate20": -np.clip(blow_pull, 0, 1),
        "f493_blowout_min_drop": np.clip(blow_drop, -10, 10) / 5.0,
        "f493_exp_abs_margin": -np.clip(exp_margin, 0, 20) / 10.0,
        "f493_team_brate10": -np.clip(brate, 0, 1),
        "f493_minL10_x_cushion": np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0 * np.clip(cush, -5, 8),
        "f493_minL10_x_fnb": np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0 * fnb.astype(float),
        "f493_lowblow_x_cushion": d["mask_low_blowout"].to_numpy(float) * np.clip(cush, 0, 8),
        "f493_lowfoul_x_cushion": d["mask_low_foul"].to_numpy(float) * np.clip(cush, 0, 8),
        "f493_lowblow_x_minL10": d["mask_low_blowout"].to_numpy(float) * np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0,
        "f493_rest_min_x_floor": (-b2b) * np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0,
        "f493_minL10_x_pace": np.clip(minL10 - MIN_FLOOR, -15, 15) / 10.0 * (np.clip(pace, 80, 130) - 100.0) / 10.0,
    }
    for k, v in feats.items():
        d[k] = np.nan_to_num(np.asarray(v, dtype=float), nan=0.0)
    return d


FEATS_BY_MODEL = {
    "v1": m463.SOFT_FEATS,
    "v2": m463.SOFT_FEATS + m463.EXTRA_FEATS,
    "v493": m463.SOFT_FEATS + m463.EXTRA_FEATS + NEW_FEATS,
}


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------
BASE_COLS = [
    "gid", "pid", "stat", "dvp_stat", "dvp_posg_pts", "dvp_posg_reb",
    "dvp_posg_ast", "dvp_posg_tpm", "pace_game", "blowout_proxy", "blowout_rate_prior",
    "altitude_visitor", "rest_days", "b2b", "three_in_four", "four_in_six",
    "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36",
    "z_mean", "prior_over_main", "spread_proxy_home",
]


def build_panels_493():
    log("Parsing nba_box + building causal histories / real-vig panels...")
    box_p, box_team = m410.parse_nba_box_et()
    per, _hp = build_player_extra(box_p, box_team)
    tper = build_team_extra(box_team)
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    hist = m410.load_hist_legs(maps, lookup)  # real-vig consensus_main ONLY
    res_map, n_scalar, n_other, global_audit = m410.load_results_map()
    f3, f3_meta = m410.build_f3_legs(box_p, maps, lookup, res_map)
    del maps, lookup, box_p, box_team, res_map
    gc.collect()

    base = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"), columns=BASE_COLS).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base = base.drop_duplicates(["gid", "pid", "stat"])
    base = base.add_prefix("b_").rename(columns={"b_gid": "gid", "b_pid": "pid", "b_stat": "stat"})
    phy_path = os.path.join(ROOT, "research", "matchup_features", "physicality", "nba_physicality.parquet")
    phy = pd.read_parquet(phy_path).copy()
    phy["gid"] = phy["gid"].astype(str)
    phy["pid"] = phy["pid"].astype(str)
    pcols = ["gid", "pid"] + [c for c in [
        "nba_phys_size_vs_opp_fc", "nba_phys_rim_x_soft_rim",
        "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior",
        "nba_p_rim_share_prior", "nba_p_fta36_prior",
        "nba_p_pf36_prior", "nba_phys_foul_trouble_risk", "nba_p_ftr_prior"] if c in phy.columns]
    phy = phy[pcols].drop_duplicates(["gid", "pid"])

    hist = m463.enrich_panel(hist, base, phy)
    f3 = m463.enrich_panel(f3, base, phy)
    del base, phy
    gc.collect()

    hist = hist[hist["stat"].isin(STATS)].copy()
    f3 = f3[f3["stat"].isin(STATS)].copy()
    for d in (hist, f3):
        d["stat"] = d["stat"].astype(str)
        d["side_yes"] = pd.to_numeric(d["side_yes"], errors="coerce").fillna(0).astype(int)
        for c in ["y", "fair_b1", "ask", "bid", "spread", "line"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d["date"] = d["date"].astype(str).str[:10]
        d["gid"] = d["gid"].astype(str)
        d["fnb20"] = d["fnb20"].fillna(False).astype(bool)
    hist = hist[np.isfinite(hist["y"]) & hist["ask"].notna() & hist["fair_b1"].notna()].copy()
    f3 = f3[np.isfinite(f3["y"]) & np.isfinite(f3["ask"]) & np.isfinite(f3["bid"])].copy()
    f3 = f3[(f3["spread"] <= SPREAD_MAX + 1e-9) & (f3["ask"] > 0) & (f3["ask"] < 1)].copy()
    f3["side_l"] = f3["side"].astype(str).str.lower()

    hist = attach_extra_features(hist, per, tper)
    f3 = attach_extra_features(f3, per, tper)
    hist = m463.build_soft_features(hist)
    f3 = m463.build_soft_features(f3)
    hist = add_493_features(hist)
    f3 = add_493_features(f3)

    keep = [
        "gid", "date", "season", "stat", "side_yes", "y", "fair_b1", "ask", "bid", "spread",
        "line", "fnb20", "ticker", "side", "side_l", "dnp", "prior_n", "prior_mean", "prior_sd",
        "prior_min_mean", "prior_min_sd", "min_L10", "min_L5", "min_mean10", "min_sd10",
        "min_med10", "pf_mean10", "pf_ge4_frac10", "pf_ge5_frac10", "foul_p36_10",
        "blowout_min_drop", "blowout_pull_rate20", "exp_abs_margin", "team_brate10",
        "team_net10", "opp_net10", "mask_minL10", "mask_low_blowout", "mask_low_foul",
        "mask_fnB20",
    ] + m463.SOFT_FEATS + m463.EXTRA_FEATS + NEW_FEATS
    hist = hist[[c for c in keep if c in hist.columns]].copy()
    keep_f3 = keep + ["spread", "bid"]
    f3 = f3[[c for c in keep_f3 if c in f3.columns]].copy()
    hist = hist.loc[:, ~hist.columns.duplicated()].copy()
    f3 = f3.loc[:, ~f3.columns.duplicated()].copy()

    meta = {
        "m410_f3_meta": f3_meta,
        "global_f3_audit": global_audit,
        "n_results_scalar": int(n_scalar),
        "n_results_other": int(n_other),
        "hist_rows_consensus_main": int(len(hist)),
        "hist_seasons": {str(k): int(v) for k, v in hist["season"].astype(str).value_counts().sort_index().items()},
        "f3_rows": int(len(f3)),
        "f3_dates": int(f3["date"].nunique()),
        "f3_date_min": str(f3["date"].min()),
        "f3_date_max": str(f3["date"].max()),
        "f3_games": int(f3["gid"].nunique()),
        "f3_dnp_rows_panel": int((pd.to_numeric(f3.get("dnp", 0), errors="coerce").fillna(0) == 1).sum()) if "dnp" in f3.columns else 0,
        "f3_coverage_gate": bool(
            len(f3) >= 23000 and f3["date"].nunique() >= 15 and
            global_audit.get("global_dates", 0) >= 15 and
            global_audit.get("global_binary_tickers", 0) >= 23000),
        "translated_main_fair_rows_used": 0,
        "f3_feature_coverage": {
            c: safe(float(np.isfinite(pd.to_numeric(f3[c], errors="coerce")).mean()), 3)
            for c in ["f_logit_b1", "f_cushion", "f_fnb20", "min_L10", "pf_ge4_frac10",
                      "blowout_pull_rate20", "exp_abs_margin", "f493_min_L10",
                      "f493_lowblow_x_cushion", "f493_lowfoul_x_cushion"]
            if c in f3.columns
        },
        "hist_feature_coverage": {
            c: safe(float(np.isfinite(pd.to_numeric(hist[c], errors="coerce")).mean()), 3)
            for c in ["min_L10", "pf_ge4_frac10", "blowout_pull_rate20", "exp_abs_margin"]
            if c in hist.columns
        },
    }
    return hist, f3, meta


# ---------------------------------------------------------------------------
# Arms
# ---------------------------------------------------------------------------
ARM_DESCS = {
    "BAND_ALL": "all legs in ask band",
    "YES_ALL": "YES side only in band",
    "YES_FNB20": "YES side & F_no_bust20 (side-aware last-20 no-bust)",
    "YES_MINL10": "YES side & min_L10>=28",
    "YES_FNB20_MINL10": "YES & FNB20 & min_L10>=28",
    "YES_FNB20_MINL10_LB": "YES & FNB20 & min_L10>=28 & low blowout-pull risk",
    "YES_FNB20_MINL10_LF": "YES & FNB20 & min_L10>=28 & low foul-trouble rate",
    "YES_FNB20_MINL10_LB_LF": "YES & FNB20 & min_L10>=28 & low blowout & low foul (FULL STRICT)",
    "YES_FNB20_LB_LF": "YES & FNB20 & low blowout & low foul (no minutes floor)",
    "YES_MINL10_LB_LF": "YES & min_L10>=28 & low blowout & low foul (no FNB20)",
    "YES_FNB20_MINL10_LO": "YES & FNB20 & min_L10<28 (localization complement)",
    "SIDE_FNB20": "any side & FNB20",
    "SIDE_FNB20_MINL10": "any side & FNB20 & min_L10>=28",
    "SIDE_FNB20_MINL10_LB_LF": "any side & FNB20 & min_L10>=28 & low blowout & low foul",
    "SIDE_MINL10_LB_LF": "any side & min_L10>=28 & low blowout & low foul",
    "RIDGE_TOP20": "top 20% model score within band",
    "RIDGE_TOP10": "top 10% model score within band",
}
MODEL_ARMS = {"RIDGE_TOP20", "RIDGE_TOP10", "BAND_ALL"}
ALL_ARMS = list(ARM_DESCS.keys())
NONMODEL_ARMS = [a for a in ALL_ARMS if a not in ("RIDGE_TOP20", "RIDGE_TOP10")]


def _top_frac(mask, p_soft, frac):
    idx = np.where(mask)[0]
    out = np.zeros(len(mask), dtype=bool)
    if len(idx) == 0:
        return out
    k = max(1, int(round(len(idx) * frac)))
    order = idx[np.argsort(-p_soft[idx], kind="mergesort")]
    out[order[:k]] = True
    return out


def compute_arm_masks_493(d, p_soft):
    n = len(d)
    yes = d["side_yes"].to_numpy() == 1
    fnb = d["fnb20"].astype(bool).to_numpy()
    ml = d["mask_minL10"].to_numpy(bool)
    lb = d["mask_low_blowout"].to_numpy(bool)
    lf = d["mask_low_foul"].to_numpy(bool)
    masks = {
        "BAND_ALL": np.ones(n, dtype=bool),
        "YES_ALL": yes,
        "YES_FNB20": yes & fnb,
        "YES_MINL10": yes & ml,
        "YES_FNB20_MINL10": yes & fnb & ml,
        "YES_FNB20_MINL10_LB": yes & fnb & ml & lb,
        "YES_FNB20_MINL10_LF": yes & fnb & ml & lf,
        "YES_FNB20_MINL10_LB_LF": yes & fnb & ml & lb & lf,
        "YES_FNB20_LB_LF": yes & fnb & lb & lf,
        "YES_MINL10_LB_LF": yes & ml & lb & lf,
        "YES_FNB20_MINL10_LO": yes & fnb & (~ml),
        "SIDE_FNB20": fnb,
        "SIDE_FNB20_MINL10": fnb & ml,
        "SIDE_FNB20_MINL10_LB_LF": fnb & ml & lb & lf,
        "SIDE_MINL10_LB_LF": ml & lb & lf,
        "RIDGE_TOP20": _top_frac(np.ones(n, dtype=bool), p_soft, 0.20),
        "RIDGE_TOP10": _top_frac(np.ones(n, dtype=bool), p_soft, 0.10),
    }
    return masks


# ---------------------------------------------------------------------------
# Bootstrap helpers
# ---------------------------------------------------------------------------
def boot_as_reduction_abs(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for |adverse gap| reduction vs unfiltered band.

    gap = E[y|fill] - E[y|all]. Reduction = |gap_band| - |gap_arm| (>0 = arm has
    smaller fill-conditional adverse selection than the band).
    """
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool).astype(float)
    ok = np.isfinite(y)
    y, f, arm = y[ok], f[ok], arm[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = m463._cluster_codes(cl)
    if C < 2:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}

    def gap(yv, fv, av):
        nb = len(yv)
        nbf = fv.sum()
        naf = (av * fv).sum()
        na = av.sum()
        gb = (np.dot(yv, fv) / nbf - yv.mean()) if nbf > 0 and nb > 0 else np.nan
        ga = (np.dot(yv, av * fv) / naf - (np.dot(yv, av) / na)) if naf > 0 and na > 0 else np.nan
        return gb, ga

    gb0, ga0 = gap(y, f, arm)
    if not (np.isfinite(gb0) and np.isfinite(ga0)):
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    est = float(abs(gb0) - abs(ga0))
    agg = {
        "n": np.bincount(codes, minlength=C).astype(float),
        "f": np.bincount(codes, weights=f, minlength=C),
        "af": np.bincount(codes, weights=arm * f, minlength=C),
        "a": np.bincount(codes, weights=arm, minlength=C),
        "y": np.bincount(codes, weights=y, minlength=C),
        "yf": np.bincount(codes, weights=y * f, minlength=C),
        "yaf": np.bincount(codes, weights=y * arm * f, minlength=C),
        "ya": np.bincount(codes, weights=y * arm, minlength=C),
    }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = agg["n"][idx].sum(1)
    fsum = agg["f"][idx].sum(1)
    afsum = agg["af"][idx].sum(1)
    asum = agg["a"][idx].sum(1)
    ysum = agg["y"][idx].sum(1)
    yfsum = agg["yf"][idx].sum(1)
    yafsum = agg["yaf"][idx].sum(1)
    yasum = agg["ya"][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        gb = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        ga = np.where(afsum > 0, yafsum / afsum, np.nan) - np.where(asum > 0, yasum / asum, np.nan)
    draws = np.abs(gb) - np.abs(ga)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"est": est, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_roi_diff(prof_a, cost_a, cl_a, prof_b, cost_b, cl_b, B=B_BOOT, seed=SEED):
    """Cluster bootstrap for ROI_A - ROI_B (>0 means A higher)."""
    pa = np.asarray(prof_a, float); ca = np.asarray(cost_a, float)
    pb = np.asarray(prof_b, float); cb = np.asarray(cost_b, float)
    cla = np.asarray(cl_a, object); clb = np.asarray(cl_b, object)
    oka = np.isfinite(pa) & np.isfinite(ca)
    okb = np.isfinite(pb) & np.isfinite(cb)
    pa, ca, cla = pa[oka], ca[oka], cla[oka]
    pb, cb, clb = pb[okb], cb[okb], clb[okb]
    if len(pa) == 0 or len(pb) == 0:
        return {"n_a": len(pa), "n_b": len(pb), "diff": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([cla, clb]).astype(str)
    _, inv_all = np.unique(all_c, return_inverse=True)
    C = int(inv_all.max()) + 1
    inv_a = inv_all[:len(cla)]
    inv_b = inv_all[len(cla):]
    sa = np.bincount(inv_a, weights=pa, minlength=C)
    da = np.bincount(inv_a, weights=ca, minlength=C)
    sb = np.bincount(inv_b, weights=pb, minlength=C)
    db = np.bincount(inv_b, weights=cb, minlength=C)
    roia = float(pa.sum() / ca.sum()) if ca.sum() > 0 else np.nan
    roib = float(pb.sum() / cb.sum()) if cb.sum() > 0 else np.nan
    est = float(roia - roib) if np.isfinite(roia) and np.isfinite(roib) else None
    if C < 2 or est is None:
        return {"n_a": len(pa), "n_b": len(pb), "diff": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = np.where(da[idx].sum(1) > 0, sa[idx].sum(1) / da[idx].sum(1), np.nan)
        rb = np.where(db[idx].sum(1) > 0, sb[idx].sum(1) / db[idx].sum(1), np.nan)
    draws = ra - rb
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n_a": len(pa), "n_b": len(pb), "diff": est, "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n_a": len(pa), "n_b": len(pb), "diff": est, "ci95": [float(lo), float(hi)], "p": p}


# ---------------------------------------------------------------------------
# Historical F1/F2 evaluation
# ---------------------------------------------------------------------------
def eval_hist_cell_493(d, mask, band, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "n_games": 0, "n_dates": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d[f"p_soft_{tag}"].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    br_b1 = (p_b1 - y) ** 2
    br_s = (p_s - y) ** 2
    l1 = -(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
    ls = -(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))
    db = br_b1 - br_s
    dl = l1 - ls
    hit = float(y.mean())
    bust = 1.0 - hit
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(hit), "bust": safe(bust),
        "mean_b1": safe(p_b1.mean()), "mean_soft": safe(p_s.mean()),
        "brier_b1": safe(br_b1.mean()), "brier_soft": safe(br_s.mean()),
        "logloss_b1": safe(l1.mean()), "logloss_soft": safe(ls.mean()),
        "dBrier": safe(db.mean()), "dLogLoss": safe(dl.mean()),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dLogLoss_gid": safe(lg.get("p")),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_fnb20": int(d["fnb20"].astype(bool).to_numpy()[mask].sum()),
        "n_minL10": int(d["mask_minL10"].to_numpy(bool)[mask].sum()),
    }
    pref = f"{tag}|{fold}|{band}|{arm}"
    if formal and band != "FULL":
        y_all = d["y"].to_numpy(float)
        gid_all = d["gid"].astype(str).to_numpy()
        date_all = d["date"].astype(str).to_numpy()
        rb_g = boot_two_group(1 - y_all, gid_all, 1 - y, gid, B_BOOT, SEED + 5000 + n % 97, "gt0")
        rb_d = boot_two_group(1 - y_all, date_all, 1 - y, date, B_BOOT, SEED + 6000 + n % 97, "gt0")
        base_bust = float(1.0 - y_all.mean())
        rec["band_bust"] = safe(base_bust)
        rec["bust_reduction_vs_band"] = safe(rb_g.get("diff"))
        rec["bust_reduction_ci_gid"] = rb_g.get("ci95")
        rec["bust_reduction_ci_date"] = rb_d.get("ci95")
        if n >= 20:
            add_formal(tests, pref + "|bust_reduction_vs_band", "FBQ493_HIST_BUST_RED", fold,
                       "bust_reduction_vs_band", rb_g.get("diff"), rb_g.get("ci95"), rb_d.get("ci95"),
                       rb_g.get("p"), rb_d.get("p"), n, len(y_all),
                       {"band": band, "arm": arm, "model": tag})
    if formal and n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ493_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ493_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_hist_models_493(hist, tests):
    out = {"data": {}, "folds": {}, "models": {}, "band_counts": {}}
    for tag in MODELS:
        out["folds"][tag] = {}
        out["models"][tag] = {}
    for band, lo, hi in BANDS:
        sub = hist[(hist["ask"] >= lo) & (hist["ask"] < hi)]
        out["band_counts"][band] = {
            "n": int(len(sub)),
            "by_season": {str(k): int(v) for k, v in sub["season"].astype(str).value_counts().sort_index().items()},
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "yes_minL10": int(((sub["side_yes"] == 1) & sub["mask_minL10"].astype(bool)).sum()),
            "yes_fnb20_minL10": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                      sub["mask_minL10"].astype(bool)).sum()),
            "yes_fnb20_minL10_lblf": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                           sub["mask_minL10"].astype(bool) &
                                           sub["mask_low_blowout"].astype(bool) &
                                           sub["mask_low_foul"].astype(bool)).sum()),
            "max_yes_ask": safe(sub.loc[sub["side_yes"] == 1, "ask"].max()) if (sub["side_yes"] == 1).any() else None,
        }
    for fold, fdef in FOLDS.items():
        train = hist[hist["season"].astype(str).isin(fdef["train"])].copy().reset_index(drop=True)
        test = hist[hist["season"].astype(str).isin(fdef["test"])].copy().reset_index(drop=True)
        out["data"][fold] = {
            "train_n": int(len(train)), "test_n": int(len(test)),
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
            "date_overlap": int(len(set(train["date"]) & set(test["date"]))),
        }
        for tag in MODELS:
            feats = FEATS_BY_MODEL[tag]
            models, pooled = fit_soft_models(train, feats, tag)
            test[f"p_soft_{tag}"] = score_soft(test, models, pooled, feats)
            train[f"p_soft_{tag}"] = score_soft(train, models, pooled, feats)
            out["models"][tag][fold] = {
                "feats": len(feats),
                "stats": {st: (models[st]["info"] if models.get(st) else None) for st in STATS},
                "pooled": pooled["info"],
            }
            fold_res = {"FULL": {}}
            m_full = np.ones(len(test), dtype=bool)
            fold_res["FULL"]["BAND_ALL"] = eval_hist_cell_493(
                test, m_full, "FULL", "BAND_ALL", tag, fold, tests)
            if tag == "v493":
                p_full = test[f"p_soft_{tag}"].to_numpy(float)
                masks_full = compute_arm_masks_493(test, p_full)
                for arm in NONMODEL_ARMS:
                    if arm == "BAND_ALL":
                        continue
                    r = eval_hist_cell_493(test, masks_full[arm], "FULL", arm, tag, fold, tests)
                    if r.get("n", 0) > 0:
                        fold_res["FULL"][arm] = r
            for band, lo, hi in BANDS:
                bd = test[(test["ask"] >= lo) & (test["ask"] < hi)].copy().reset_index(drop=True)
                fold_res[band] = {}
                if len(bd) == 0:
                    fold_res[band]["_empty"] = {"n": 0}
                    continue
                p_s = bd[f"p_soft_{tag}"].to_numpy(float)
                masks = compute_arm_masks_493(bd, p_s)
                arms_here = ALL_ARMS if tag == "v493" else list(MODEL_ARMS)
                for arm in arms_here:
                    formal = True
                    if arm not in MODEL_ARMS or arm == "BAND_ALL":
                        formal = (tag == "v493")
                    fold_res[band][arm] = eval_hist_cell_493(
                        bd, masks[arm], band, arm, tag, fold, tests, formal=formal)
                fold_res[band]["_band_n"] = int(len(bd))
            out["folds"][tag][fold] = fold_res
            log(f"  hist {tag} {fold}: test={len(test):,}, FULL dBrier={fold_res['FULL']['BAND_ALL'].get('dBrier')}, "
                f"80_89 n={fold_res['80_89'].get('_band_n', 0)}")
    return out


# ---------------------------------------------------------------------------
# F3 real Kalshi evaluation
# ---------------------------------------------------------------------------
def eval_f3_cell_493(d, mask, band, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d[f"p_soft_{tag}"].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 9200 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 9300 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 9400 + n % 97, "gt0")
    ag = boot_mean(y - ask, gid, B_BOOT, SEED + 9500 + n % 97, "gt0")
    ad = boot_mean(y - ask, date, B_BOOT, SEED + 9600 + n % 97, "gt0")
    db = (fair - y) ** 2 - (p_s - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair))
          + (y * np.log(p_s) + (1 - y) * np.log(1 - p_s)))
    bg = boot_mean(db, gid, B_BOOT, SEED + 9700 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 9800 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 9900 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 10000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(y.mean()), "bust": safe(1 - y.mean()),
        "mean_ask": safe(ask.mean()), "mean_fair_b1": safe(fair.mean()), "mean_soft": safe(p_s.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")),
        "hit_minus_b1": safe((y - fair).mean()),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(((fair - y) ** 2).mean()), "brier_soft": safe(((p_s - y) ** 2).mean()),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
        "n_fnb20": int(d["fnb20"].astype(bool).to_numpy()[mask].sum()),
        "n_minL10": int(d["mask_minL10"].to_numpy(bool)[mask].sum()),
    }
    pref = f"{tag}|F3|{band}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ493_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band": band, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ493_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|hit_minus_b1", "FBQ493_F3_HIT_MINUS_B1", "F3",
                   "hit_minus_b1", float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"),
                   hg.get("p"), hd.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ493_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ493_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
    return rec


def eval_f3_models_493(f3, hist, tests):
    out = {"data": {}, "bands": {}, "models": {}}
    for band, lo, hi in BANDS:
        sub = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)]
        out["data"][band] = {
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()), "n_games": int(sub["gid"].nunique()),
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "yes_fnb20": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool)).sum()),
            "yes_minL10": int(((sub["side_yes"] == 1) & sub["mask_minL10"].astype(bool)).sum()),
            "yes_fnb20_minL10": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                      sub["mask_minL10"].astype(bool)).sum()),
            "yes_fnb20_minL10_lb": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                         sub["mask_minL10"].astype(bool) &
                                         sub["mask_low_blowout"].astype(bool)).sum()),
            "yes_fnb20_minL10_lf": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                         sub["mask_minL10"].astype(bool) &
                                         sub["mask_low_foul"].astype(bool)).sum()),
            "yes_fnb20_minL10_lblf": int(((sub["side_yes"] == 1) & sub["fnb20"].astype(bool) &
                                           sub["mask_minL10"].astype(bool) &
                                           sub["mask_low_blowout"].astype(bool) &
                                           sub["mask_low_foul"].astype(bool)).sum()),
        }
    f3 = f3.copy()
    for tag in MODELS:
        feats = FEATS_BY_MODEL[tag]
        models, pooled = fit_soft_models(hist, feats, tag)
        f3[f"p_soft_{tag}"] = score_soft(f3, models, pooled, feats)
        out["models"][tag] = {
            "feats": len(feats),
            "stats": {st: (models[st]["info"] if models.get(st) else None) for st in STATS},
            "pooled": pooled["info"],
        }
        tag_res = {"FULL": {}}
        masks_full = compute_arm_masks_493(f3, f3[f"p_soft_{tag}"].to_numpy(float))
        tag_res["FULL"]["BAND_ALL"] = eval_f3_cell_493(
            f3, np.ones(len(f3), dtype=bool), "FULL", "BAND_ALL", tag, tests)
        if tag == "v493":
            for arm in NONMODEL_ARMS:
                if arm == "BAND_ALL":
                    continue
                r = eval_f3_cell_493(f3, masks_full[arm], "FULL", arm, tag, tests)
                if r.get("n", 0) > 0:
                    tag_res["FULL"][arm] = r
        for band, lo, hi in BANDS:
            bd = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)].copy().reset_index(drop=True)
            tag_res[band] = {}
            if len(bd) == 0:
                tag_res[band]["_empty"] = {"n": 0}
                continue
            p_s = bd[f"p_soft_{tag}"].to_numpy(float)
            masks = compute_arm_masks_493(bd, p_s)
            arms_here = ALL_ARMS if tag == "v493" else list(MODEL_ARMS)
            for arm in arms_here:
                tag_res[band][arm] = eval_f3_cell_493(bd, masks[arm], band, arm, tag, tests)
            tag_res[band]["_band_n"] = int(len(bd))
        out["bands"][tag] = tag_res
        log(f"  F3 {tag}: full={len(f3):,} 80_89={out['data']['80_89']['n']}, "
            f"80_90={out['data']['80_90']['n']}, rung90={out['data']['rung90']['n']}, "
            f"90_99={out['data']['90_99']['n']}")
    return out, f3


# ---------------------------------------------------------------------------
# Mechanism / localization formal tests (F3)
# ---------------------------------------------------------------------------
def add_mechanism_tests(f3, tests):
    """ROI cap localization and minutes-floor decomposition on F3 real asks."""
    def prep(band):
        if band == "ALLBANDS":
            return f3.copy().reset_index(drop=True)
        lo, hi = next((a, b) for nm, a, b in BANDS if nm == band)
        return f3[(f3["ask"] >= lo) & (f3["ask"] < hi)].copy().reset_index(drop=True)

    def roi_arrays(d, mask):
        y = d["y"].to_numpy(float)[mask]
        ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
        fee = fee_taker_ceil(ask)
        cost = ask + fee
        profit = y - cost
        gid = d["gid"].astype(str).to_numpy()[mask]
        return profit, cost, gid

    # (a) strict 80_89 cap vs legacy 80_90 for YES_FNB20 (and YES_ALL)
    recs = {}
    for arm, arm_fn in [
        ("YES_FNB20", lambda d: (d["side_yes"] == 1) & d["fnb20"].astype(bool)),
        ("YES_ALL", lambda d: d["side_yes"] == 1),
    ]:
        d89 = prep("80_89")
        d90 = prep("80_90")
        ra = roi_arrays(d89, arm_fn(d89).to_numpy(bool))
        rb = roi_arrays(d90, arm_fn(d90).to_numpy(bool))
        if len(ra[0]) >= 20 and len(rb[0]) >= 20:
            res = boot_roi_diff(ra[0], ra[1], ra[2], rb[0], rb[1], rb[2],
                                B_BOOT, SEED + 15000 + len(ra[0]) % 97)
            recs[f"cap_{arm}"] = res
            add_formal(tests, f"v493|F3|80_89_vs_80_90|{arm}|roi_diff",
                       "FBQ493_F3_MECH", "F3", "roi_diff_cap", res.get("diff"),
                       res.get("ci95"), [None, None], res.get("p"), None,
                       res.get("n_a"), res.get("n_b"),
                       {"note": "ROI(80_89) - ROI(80_90)", "n_dates": int(d89["date"].nunique())})
    # (b) minutes-floor decomposition within YES_FNB20 in 80_89
    d89 = prep("80_89")
    base = (d89["side_yes"] == 1) & d89["fnb20"].astype(bool)
    hi = base & d89["mask_minL10"].astype(bool)
    lo = base & (~d89["mask_minL10"].astype(bool))
    if hi.sum() >= 10 and lo.sum() >= 10:
        ra = roi_arrays(d89, hi.to_numpy(bool))
        rb = roi_arrays(d89, lo.to_numpy(bool))
        res = boot_roi_diff(ra[0], ra[1], ra[2], rb[0], rb[1], rb[2],
                            B_BOOT, SEED + 15100 + len(ra[0]) % 97)
        recs["minl10_hi_vs_lo"] = res
        add_formal(tests, "v493|F3|80_89|YES_FNB20|roi_diff_minL10_hi_lo",
                   "FBQ493_F3_MECH", "F3", "roi_diff_minL10",
                   res.get("diff"), res.get("ci95"), [None, None], res.get("p"), None,
                   res.get("n_a"), res.get("n_b"),
                   {"note": "ROI(minL10>=28) - ROI(minL10<28)", "n_dates": int(d89["date"].nunique())})
    return recs


# ---------------------------------------------------------------------------
# Fill-conditional maker simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def _compact_sim_cell(cs):
    if cs is None:
        return None
    p = cs.get("point", {}) or {}
    cg = cs.get("ci_gid", {}) or {}
    cd = cs.get("ci_date", {}) or {}
    keys = ["fill_rate", "y_fill", "y_all", "adverse_vs_all", "roi_fill_ceil",
            "roi_uncond_ceil", "p_roi_fill_pos"]
    return {
        "point": {k: (safe(v, 6) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                  for k, v in p.items()},
        "ci_gid": {k: cg.get(k) for k in keys if k in cg},
        "ci_date": {k: cd.get(k) for k in keys if k in cd},
    }


def run_maker_sim_493(f3, tests):
    log("Running fill-conditional maker sim via maker_fill_simulator on shadow_sim.parquet...")
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet", "models": {}}
    try:
        sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf = sdf[sdf["sport"] == "NBA"].copy()
    sdf["series"] = sdf["series"].astype(str)
    sdf = sdf[sdf["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])].copy()
    sdf["side_l"] = sdf["side"].astype(str).str.lower()
    sdf["spread"] = pd.to_numeric(sdf["spread"], errors="coerce")
    sdf = sdf[np.isfinite(sdf["spread"]) & (sdf["spread"] <= SPREAD_MAX + 1e-9)].copy()
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["hit"] = pd.to_numeric(sdf["hit"], errors="coerce").fillna(0).astype(int)
    sdf["gid"] = sdf["gid"].astype(str)
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    dates = sorted(sdf["slate_date"].unique().tolist())
    out.update({
        "available": True,
        "n_rows_nba": int(len(sdf)),
        "n_tickers": int(sdf["ticker"].nunique()),
        "n_games": int(sdf["gid"].nunique()),
        "n_dates": int(len(dates)),
        "dates": dates,
        "too_short_15d": bool(len(dates) < 15),
        "series_counts": {str(k): int(v) for k, v in sdf["series"].value_counts().items()},
        "posting": {
            "bid": {"L_col": "L_bid", "fill_col": "fill_bid"},
            "bid1c": {"L_col": "L_1c", "fill_col": "fill_1c"},
        },
        "models": {},
    })
    f3k = f3.copy()
    f3k["side_l"] = f3k["side"].astype(str).str.lower()
    f3k["ticker"] = f3k["ticker"].astype(str)
    panel_keys = set(zip(f3k["ticker"], f3k["side_l"]))
    out["panel_shadow_overlap_rows"] = int(sum(1 for k in zip(sdf["ticker"], sdf["side_l"]) if k in panel_keys))
    out["panel_shadow_overlap_frac"] = float(out["panel_shadow_overlap_rows"] / max(len(sdf), 1))

    tags_for_sim = ["v493", "v1", "v2"]
    for tag in tags_for_sim:
        tag_out = {}
        for band, lo, hi in BANDS:
            bd = f3k[(f3k["ask"] >= lo) & (f3k["ask"] < hi)].copy().reset_index(drop=True)
            if len(bd) == 0:
                tag_out[band] = {}
                continue
            p_s = bd[f"p_soft_{tag}"].to_numpy(float)
            masks = compute_arm_masks_493(bd, p_s)
            flags = bd[["ticker", "side_l"]].copy()
            arms_here = ALL_ARMS if tag == "v493" else list(MODEL_ARMS)
            for arm in arms_here:
                flags[f"arm_{arm}"] = masks[arm].astype(int)
            flags["band_ok"] = 1
            sh = sdf.merge(flags, on=["ticker", "side_l"], how="inner")
            if len(sh) == 0:
                tag_out[band] = {"_note": "no shadow overlap"}
                continue
            band_sh = sh.copy()
            band_out = {
                "n_shadow_rows": int(len(band_sh)),
                "n_dates_shadow": int(band_sh["slate_date"].nunique()),
                "arms": {},
            }
            for arm in arms_here:
                col = f"arm_{arm}"
                sub = band_sh[band_sh[col].astype(int) == 1].copy()
                if len(sub) == 0:
                    continue
                arm_out = {
                    "n": int(len(sub)),
                    "n_dates": int(sub["slate_date"].nunique()),
                    "n_games": int(sub["gid"].nunique()),
                    "posting": {},
                }
                for post, (Lc, Fc) in [("bid", ("L_bid", "fill_bid")),
                                        ("bid1c", ("L_1c", "fill_1c"))]:
                    sub[Lc] = pd.to_numeric(sub[Lc], errors="coerce")
                    sub[Fc] = sub[Fc].astype(int)
                    nf = int(sub[Fc].sum())
                    y_all = float(sub["hit"].mean())
                    filled = sub[sub[Fc] == 1].copy()
                    rec = {
                        "n": int(len(sub)), "n_fill": nf,
                        "fill_rate": safe(nf / max(len(sub), 1)),
                        "y_all": safe(y_all),
                        "y_fill": safe(float(filled["hit"].mean()) if nf > 0 else None),
                        "adverse_vs_all": safe(float(filled["hit"].mean()) - y_all) if nf > 0 else None,
                    }
                    if nf >= 5:
                        Lf = filled[Lc].to_numpy(float)
                        cf = Lf + fee_maker_ceil(Lf)
                        pf = filled["hit"].to_numpy(float) - cf
                        rg = boot_ratio(pf, cf, filled["gid"].astype(str).to_numpy(), B_BOOT,
                                        SEED + 12000 + nf % 97, "gt0")
                        rd = boot_ratio(pf, cf, filled["slate_date"].astype(str).to_numpy(), B_BOOT,
                                        SEED + 12100 + nf % 97, "gt0")
                        rec["maker_fill_roi_ceil"] = safe(rg.get("roi"))
                        rec["roi_ci_gid"] = rg.get("ci95")
                        rec["roi_ci_date"] = rd.get("ci95")
                        rec["p_le0_gid"] = safe(rg.get("p_le0"))
                        rec["p_le0_date"] = safe(rd.get("p_le0"))
                        rec["mean_L"] = safe(Lf.mean())
                        gap = boot_two_group(
                            filled["hit"].to_numpy(float), filled["gid"].astype(str).to_numpy(),
                            sub["hit"].to_numpy(float), sub["gid"].astype(str).to_numpy(),
                            B_BOOT, SEED + 12200 + nf % 97, "lt0")
                        rec["adverse_gap_ci_gid"] = gap.get("ci95")
                        gap_d = boot_two_group(
                            filled["hit"].to_numpy(float), filled["slate_date"].astype(str).to_numpy(),
                            sub["hit"].to_numpy(float), sub["slate_date"].astype(str).to_numpy(),
                            B_BOOT, SEED + 12300 + nf % 97, "lt0")
                        rec["adverse_gap_ci_date"] = gap_d.get("ci95")
                        cs = sim.cell_stats(sub, Lc, Fc, B=B_BOOT, seed=SEED + 12400 + nf % 97,
                                            rate=FEE_MAKER)
                        rec["sim_cell_stats"] = _compact_sim_cell(cs)
                        add_formal(tests, f"{tag}|F3|{band}|{arm}|maker_{post}_roi_ceil",
                                   "FBQ493_F3_MAKER_ROI", "F3", "maker_fill_roi_ceil",
                                   rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                                   rg.get("p_le0"), rd.get("p_le0"), nf, len(sub),
                                   {"band": band, "arm": arm, "model": tag, "posting": post,
                                    "n_dates": int(sub["slate_date"].nunique()), "n_fill": nf})
                    if arm != "BAND_ALL" and nf >= 5:
                        arm_mask_full = band_sh[col].astype(int).to_numpy() == 1
                        red = boot_as_reduction_abs(band_sh, arm_mask_full, Fc, "gid",
                                                    B_BOOT, SEED + 12500 + nf % 97)
                        red_d = boot_as_reduction_abs(band_sh, arm_mask_full, Fc, "slate_date",
                                                      B_BOOT, SEED + 12600 + nf % 97)
                        rec["as_reduction_vs_band"] = safe(red.get("est"))
                        rec["as_reduction_ci_gid"] = red.get("ci95")
                        rec["as_reduction_ci_date"] = red_d.get("ci95")
                        rec["as_reduction_p_gid"] = safe(red.get("p"))
                        if red.get("est") is not None:
                            add_formal(tests, f"{tag}|F3|{band}|{arm}|as_reduction_{post}",
                                       "FBQ493_F3_MAKER_AS", "F3", "as_reduction_abs",
                                       red.get("est"), red.get("ci95"), red_d.get("ci95"),
                                       red.get("p"), red_d.get("p"), nf, len(band_sh),
                                       {"band": band, "arm": arm, "model": tag, "posting": post,
                                        "n_dates": int(sub["slate_date"].nunique()), "n_fill": nf})
                    arm_out["posting"][post] = rec
                band_out["arms"][arm] = arm_out
            tag_out[band] = band_out
        out["models"][tag] = tag_out
        log(f"  maker sim {tag}: overlap rows={out['panel_shadow_overlap_rows']}/{len(sdf)}, dates={len(dates)}")
    return out


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates_493(results, tests):
    by_id = {t["id"]: t for t in tests}
    edge_hits = []
    deploy_hits = []
    maker_only_hits = []
    as_hits = []
    seen = set()
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, band, arm, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{tag}|F1|{band}|{arm}|{metric}")
            t2 = by_id.get(f"{tag}|F2|{band}|{arm}|{metric}")
            if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= 20 and (t2.get("n_a") or 0) >= 20:
                key = (tag, band, arm, metric)
                if key not in seen:
                    seen.add(key)
                    deploy_hits.append({
                        "model": tag, "band": band, "arm": arm, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        tag, fold, band, arm, metric = parts[:5]
        if fold in ("F1", "F2") or metric not in ("dBrier", "dLogLoss"):
            continue
        hist_ok = any(
            test_pass(by_id.get(f"{tag}|F1|{band}|{arm}|{m}")) and
            test_pass(by_id.get(f"{tag}|F2|{band}|{arm}|{m}")) and
            (by_id.get(f"{tag}|F1|{band}|{arm}|{m}", {}).get("n_a") or 0) >= 20 and
            (by_id.get(f"{tag}|F2|{band}|{arm}|{m}", {}).get("n_a") or 0) >= 20
            for m in ("dBrier", "dLogLoss"))
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{tag}|F3|{band}|{arm}|taker_roi_ceil")
        f3_maker = [by_id[f"{tag}|F3|{band}|{arm}|maker_{p}_roi_ceil"]
                    for p in ("bid", "bid1c")
                    if f"{tag}|F3|{band}|{arm}|maker_{p}_roi_ceil" in by_id]
        taker_ok = test_pass(f3_taker, require_dates=15)
        maker_ok = any(test_pass(tm, require_dates=15) for tm in f3_maker)
        if taker_ok or maker_ok:
            edge_hits.append({
                "model": tag, "band": band, "arm": arm,
                "F3_route": "taker" if taker_ok else "maker",
                "F3_est": (f3_taker or {}).get("est") if taker_ok else
                          next((tm.get("est") for tm in f3_maker if test_pass(tm, require_dates=15)), None),
            })
        for tm in f3_maker:
            if test_pass(tm, require_dates=15):
                maker_only_hits.append({"model": tag, "band": band, "arm": arm, "est": tm["est"]})
    as_below_min = []
    for t in tests:
        if t["family"] == "FBQ493_F3_MAKER_AS" and test_pass(t):
            rec = {"id": t["id"], "est": t["est"], "n_a": t["n_a"],
                   "n_dates": (t.get("extra") or {}).get("n_dates"),
                   "q_bh_gid": t.get("q_bh_p_gid")}
            # Deployment minimum: same n>=20 cell minimum used for formal cells.
            if (t.get("n_a") or 0) >= 20:
                as_hits.append(rec)
            else:
                as_below_min.append(rec)
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 or len(as_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_roi_hits_15d": maker_only_hits, "maker_as_hits": as_hits,
        "maker_as_hits_below_min": as_below_min,
        "deployable_min_n_fill": 20,
        "f3_coverage_gate": f3_gate,
    }


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 taker rows
# ---------------------------------------------------------------------------
def run_frozen_eval(f3, pcol, mask, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = dict(preds_rows=0, variant=variant)
    blind_summary = None
    try:
        if f3 is None or int(mask.sum()) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        sub = f3[mask].copy()
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["fair_b1"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ493", "--variant-id", variant,
               "--family", "fbq493_alt_rung_80_89", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
                                  "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    _by_id = {t["id"]: t for t in res.get("formal_tests", [])}
    cov = res["data_coverage"]
    L.append("# FBQ-493 — NBA Alt-Rungs (80-89c Cap): YES F_no_bust20 + Strict Minutes-Floor & Low-Blowout-Risk Localization")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/json + existing modules; no bets/APIs/secrets/live wiring. "
             "CoS-064 guardrails: real-vig `consensus_main` only on F1/F2 (zero `translated_main_fair`); "
             "F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); "
             "maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
             "(strict min ask<=L; fill-conditional).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical real-vig `consensus_main` NBA rows: **{cov['hist_rows_consensus_main']:,}** "
             f"(seasons {cov['hist_seasons']}); `translated_main_fair` rows used: **0**.")
    L.append(f"- Dec-2026 F3 real Kalshi NBA: **{cov['f3_rows']:,}** legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games; "
             f"DNP rows in panel={cov['dnp_rows_in_f3_panel']}; global binary tickers="
             f"{cov['global_f3_audit'].get('global_binary_tickers')} over {cov['global_f3_audit'].get('global_dates')} dates; "
             f"15+ date / 23k+ leg coverage gate = **{cov['f3_coverage_gate']}**.")
    L.append(f"- New causal feature coverage on F3: {cov.get('f3_feature_coverage')}")
    L.append(f"- New causal feature coverage on HIST: {cov.get('hist_feature_coverage')}")
    L.append("")
    L.append("### Pre-registered ask bands — counts by side/filter")
    L.append("")
    L.append("| Panel | Band | n | YES | FNB20 | YES&FNB20 | YES&minL10>=28 | YES&FNB20&minL10 | YES&strict |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for panel_name, cnt in (("HIST", res["hist_band_counts"]), ("F3", res["f3_band_counts"])):
        for band, _lo, _hi in BANDS:
            c = cnt.get(band, {})
            L.append(f"| {panel_name} | {band} | {c.get('n', 0):,} | {c.get('yes', 0):,} | "
                     f"{c.get('fnb20', 0):,} | {c.get('yes_fnb20', 0):,} | "
                     f"{c.get('yes_minL10', 0):,} | {c.get('yes_fnb20_minL10', 0):,} | "
                     f"{c.get('yes_fnb20_minL10_lblf', 0):,} |")
    L.append("")
    L.append("- **Structural finding (F1/F2):** real-vig `consensus_main` NBA has no YES ask above 0.789, "
             "so the exact YES 80-89c cell has **zero rows** in F1/F2 historical data (the 80-89c band is "
             "populated only by NO-side high-certainty legs). F3 real Kalshi has both sides and is the only "
             "panel that tests the exact YES 80-89c cell.")
    f3d = res["f3_band_counts"]
    L.append(f"- **F3 strict-cap sparsity:** in 80_89c there are {f3d['80_89']['n']:,} total legs, "
             f"{f3d['80_89']['yes_fnb20']} YES&FNB20, but only {f3d['80_89']['yes_fnb20_minL10']} also pass "
             f"min_L10>=28, {f3d['80_89']['yes_fnb20_minL10_lb']} pass +low-blowout, "
             f"{f3d['80_89']['yes_fnb20_minL10_lf']} pass +low-foul, and "
             f"{f3d['80_89']['yes_fnb20_minL10_lblf']} pass the full strict filter.")
    L.append(f"- **Rung 0.90 cap effect:** legacy 80_90 (n={f3d['80_90']['n']:,}) vs strict 80_89 "
             f"(n={f3d['80_89']['n']:,}) differs by rung90 (n={f3d['rung90']['n']:,}) at exactly ask=0.90.")
    L.append("")
    L.append("## 2. Pre-registered thresholds & features")
    L.append("")
    L.append(f"- Strict minutes floor: `min_L10 >= {MIN_FLOOR}` (minimum minutes over the last 10 strictly-prior "
             "played games, from combined 2023-24..Dec-2026 box history).")
    L.append(f"- Low blowout-pull risk: pre-tip expected absolute matchup margin `<= {LOW_BLOWOUT_EXP_MAX}` "
             f"(causal team last-10 net margin differential) AND historical blowout-pull rate `<= {LOW_BLOWOUT_PULL_MAX}` "
             "(fraction of last-20 played games with |margin|>=12 and minutes <= 0.8x mean).")
    L.append(f"- Low foul-trouble rate: fraction of last-10 played games with `pf >= 4` `<= {LOW_FOUL_GE4_MAX}`.")
    L.append(f"- Models: **v1** = FBQ-458 37-feature monotone ridge; **v2** = v1 + 12 t2735u candidates; "
             f"**v493** = v2 + {len(NEW_FEATS)} new causal t2735u features (min_L10/L5/sd/median, foul rate/p36, "
             "blowout pull rate/drop, expected margin, team blowout rate, interactions). Per-stat monotone L2 "
             "logistic ridge (lam=50, non-negative, fitted on train seasons only, zero test refit).")
    L.append("- Two-sided 95% percentile CIs from B=2000 game- and ET-date-clustered bootstrap; BH and Holm applied "
             f"across all formal cells (n={res['formal_summary']['n_tests']}).")
    L.append("")
    L.append("## 3. F1/F2 OOS probability results (real-vig consensus_main NBA, vs B1_market_close)")
    L.append("")
    L.append("B1_market_close = de-vigged closing mid `fair_b1`. dBrier / dLogLoss > 0 means model beats B1.")
    L.append("")
    for fold in ("F1", "F2"):
        L.append(f"### {fold}")
        for tag in MODELS:
            full = res["f3_study"]["folds"][tag][fold]["FULL"]["BAND_ALL"]
            L.append(f"**Model {tag}** — FULL n={full['n']:,}: dBrier={_fmt(full.get('dBrier'),5)} "
                     f"{_ci(full.get('dBrier_ci_gid'))}, dLogLoss={_fmt(full.get('dLogLoss'),5)} "
                     f"{_ci(full.get('dLogLoss_ci_gid'))}, hit={_fmt(full.get('hit'),4)}, "
                     f"mean B1={_fmt(full.get('mean_b1'),4)}, mean model={_fmt(full.get('mean_soft'),4)}.")
            L.append("")
            L.append("| Band | Arm | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | q_bh dBrier |")
            L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
            for band, _lo, _hi in BANDS:
                fr = res["f3_study"]["folds"][tag][fold].get(band, {})
                arms_here = ALL_ARMS if tag == "v493" else list(MODEL_ARMS)
                for arm in arms_here:
                    r = fr.get(arm, {})
                    if not r or r.get("n", 0) == 0:
                        continue
                    q = _by_id.get(f"{tag}|{fold}|{band}|{arm}|dBrier", {}).get("q_bh_p_gid")
                    L.append(f"| {band} | {arm} | {r['n']:,} | {_fmt(r.get('hit'),4)} | "
                             f"{_fmt(r.get('mean_b1'),4)} | {_fmt(r.get('mean_soft'),4)} | "
                             f"{_fmt(r.get('dBrier'),5)} | {_ci(r.get('dBrier_ci_gid'))} | "
                             f"{_fmt(r.get('dLogLoss'),5)} | {_fmt(q,3)} |")
            L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi taker ROI & localization (exact ceil taker fees, spread<=0.05)")
    L.append("")
    L.append("### 4a. Rung cap localization — YES_FNB20 across ask bands (FBQ-463 replication)")
    L.append("")
    L.append("| Band | Arm | n | dates | hit | mean ask | mean B1 | hit-ask | hit-ask CI(gid) | taker ROI ceil | ROI CI(gid) | ROI CI(date) | q_bh ROI |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|---:|")
    loc_arms = ["YES_FNB20", "YES_FNB20_MINL10", "YES_FNB20_MINL10_LB_LF", "YES_FNB20_MINL10_LO", "YES_ALL", "BAND_ALL"]
    for band, _lo, _hi in BANDS:
        fr = res["f3_study"]["bands"]["v493"].get(band, {})
        for arm in loc_arms:
            r = fr.get(arm, {})
            if not r or r.get("n", 0) == 0:
                continue
            q = _by_id.get(f"v493|F3|{band}|{arm}|taker_roi_ceil", {}).get("q_bh_p_gid")
            L.append(f"| {band} | {arm} | {r['n']:,} | {r.get('n_dates', 0)} | {_fmt(r.get('hit'),4)} | "
                     f"{_fmt(r.get('mean_ask'),4)} | {_fmt(r.get('mean_fair_b1'),4)} | "
                     f"{_fmt(r.get('hit_minus_ask'),4)} | {_ci(r.get('hit_minus_ask_ci_gid'))} | "
                     f"{_fmt(r.get('taker_roi_ceil'),4)} | {_ci(r.get('roi_ci_gid'))} | "
                     f"{_ci(r.get('roi_ci_date'))} | {_fmt(q,3)} |")
    L.append("")
    L.append("### 4b. Mechanism localization (F3) — how the minutes floor / filters split the pool")
    L.append("")
    L.append("| Band | Arm | n | hit | mean ask | taker ROI ceil | ROI CI(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---|")
    mech_arms = ["YES_FNB20", "YES_FNB20_MINL10", "YES_FNB20_MINL10_LO", "YES_FNB20_MINL10_LB",
                 "YES_FNB20_MINL10_LF", "YES_FNB20_MINL10_LB_LF", "YES_FNB20_LB_LF",
                 "YES_MINL10", "YES_MINL10_LB_LF", "SIDE_FNB20", "SIDE_FNB20_MINL10",
                 "SIDE_FNB20_MINL10_LB_LF", "SIDE_MINL10_LB_LF"]
    for band in ("80_89", "80_90", "rung90", "90_99"):
        fr = res["f3_study"]["bands"]["v493"].get(band, {})
        for arm in mech_arms:
            r = fr.get(arm, {})
            if not r or r.get("n", 0) == 0:
                continue
            L.append(f"| {band} | {arm} | {r['n']:,} | {_fmt(r.get('hit'),4)} | {_fmt(r.get('mean_ask'),4)} | "
                     f"{_fmt(r.get('taker_roi_ceil'),4)} | {_ci(r.get('roi_ci_gid'))} |")
    L.append("")
    mech = res.get("mechanism_tests", {})
    if mech:
        L.append("**Mechanism formal tests:**")
        L.append("")
        L.append("| Test | est (ROI diff) | CI(gid) | p | q_bh(gid) | n_a | n_b |")
        L.append("|---|---:|---|---:|---:|---:|---:|")
        for tid, t in _by_id.items():
            if t.get("family") == "FBQ493_F3_MECH":
                L.append(f"| {tid} | {_fmt(t.get('est'),4)} | {_ci(t.get('ci_gid'))} | "
                         f"{_fmt(t.get('p_gid'),4)} | {_fmt(t.get('q_bh_p_gid'),4)} | "
                         f"{t.get('n_a')} | {t.get('n_b')} |")
        L.append("")
    L.append("### 4c. Primary band 80_89c — full arm table, model v493 (all tags for RIDGE arms)")
    L.append("")
    L.append("| Tag | Arm | n | dates | hit | mean ask | mean B1 | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | dBrier CI(gid) | q_bh ROI |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---:|")
    fr = res["f3_study"]["bands"]["v493"].get("80_89", {})
    for arm in ALL_ARMS:
        r = fr.get(arm, {})
        if not r or r.get("n", 0) == 0:
            continue
        q = _by_id.get(f"v493|F3|80_89|{arm}|taker_roi_ceil", {}).get("q_bh_p_gid")
        L.append(f"| v493 | {arm} | {r['n']:,} | {r.get('n_dates', 0)} | {_fmt(r.get('hit'),4)} | "
                 f"{_fmt(r.get('mean_ask'),4)} | {_fmt(r.get('mean_fair_b1'),4)} | "
                 f"{_fmt(r.get('taker_roi_ceil'),4)} | {_ci(r.get('roi_ci_gid'))} | "
                 f"{_ci(r.get('roi_ci_date'))} | {_fmt(r.get('dBrier'),5)} | "
                 f"{_ci(r.get('dBrier_ci_gid'))} | {_fmt(q,3)} |")
    L.append("")
    L.append("RIDGE arms across models on 80_89:")
    L.append("")
    L.append("| Tag | Arm | n | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier |")
    L.append("|---|---|---:|---:|---:|---:|---|---:|")
    for tag in MODELS:
        frt = res["f3_study"]["bands"][tag].get("80_89", {})
        for arm in ("BAND_ALL", "RIDGE_TOP20", "RIDGE_TOP10"):
            r = frt.get(arm, {})
            if not r or r.get("n", 0) == 0:
                continue
            L.append(f"| {tag} | {arm} | {r['n']:,} | {_fmt(r.get('hit'),4)} | {_fmt(r.get('mean_ask'),4)} | "
                     f"{_fmt(r.get('taker_roi_ceil'),4)} | {_ci(r.get('roi_ci_gid'))} | {_fmt(r.get('dBrier'),5)} |")
    L.append("")
    L.append("## 5. Fill-conditional maker simulation (shadow_sim.parquet, 9 ET dates — diagnostic)")
    L.append("")
    mk = res.get("maker_sim", {})
    if mk.get("available"):
        L.append(f"- Source: `{mk.get('source')}`, NBA rows={mk.get('n_rows_nba'):,}, dates={mk.get('n_dates')} "
                 f"({', '.join(mk.get('dates', []))}); too_short_15d=**{mk.get('too_short_15d')}**; "
                 f"panel-shadow overlap rows={mk.get('panel_shadow_overlap_rows')} "
                 f"({100.0 * mk.get('panel_shadow_overlap_frac', 0):.1f}%).")
        L.append("- Because the shadow cache covers only 9 ET dates (<15), maker cells are **diagnostic only** and "
                 "cannot satisfy the 15-date EDGE gate; strict min ask<=L fill rule and adverse selection are priced.")
        L.append("")
        L.append("| Band | Arm | posting | n | n_fill | fill rate | y_all | y_fill | AS vs all | maker ROI ceil | ROI CI(gid) | ROI CI(date) | AS reduction | q_bh AS |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
        for band in ("80_89", "80_90", "90_99", "65_79"):
            frb = mk.get("models", {}).get("v493", {}).get(band, {})
            armsm = frb.get("arms", {}) if isinstance(frb, dict) else {}
            for arm in ("BAND_ALL", "YES_FNB20", "YES_FNB20_MINL10", "YES_FNB20_MINL10_LB",
                        "YES_FNB20_MINL10_LF", "YES_FNB20_MINL10_LB_LF", "YES_FNB20_LB_LF",
                        "YES_MINL10", "YES_MINL10_LB_LF", "SIDE_FNB20", "SIDE_FNB20_MINL10",
                        "SIDE_FNB20_MINL10_LB_LF"):
                a = armsm.get(arm, {})
                for post in ("bid", "bid1c"):
                    r = (a.get("posting", {}) or {}).get(post, {})
                    if not r:
                        continue
                    q_as = _by_id.get(f"v493|F3|{band}|{arm}|as_reduction_{post}", {}).get("q_bh_p_gid")
                    L.append(f"| {band} | {arm} | {post} | {r.get('n')} | {r.get('n_fill')} | "
                             f"{_fmt(r.get('fill_rate'),3)} | {_fmt(r.get('y_all'),4)} | "
                             f"{_fmt(r.get('y_fill'),4)} | {_fmt(r.get('adverse_vs_all'),4)} | "
                             f"{_fmt(r.get('maker_fill_roi_ceil'),4)} | {_ci(r.get('roi_ci_gid'))} | "
                             f"{_ci(r.get('roi_ci_date'))} | {_fmt(r.get('as_reduction_vs_band'),4)} | "
                             f"{_fmt(q_as,3)} |")
        L.append("")
    else:
        L.append(f"Maker sim unavailable: {mk}")
        L.append("")
    L.append("## 6. Multiplicity, gates & verdict")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests: **{fs['n_tests']}**; BH q<=0.05 (gid/date): **{fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}**; "
             f"Holm<=0.05 (gid/date): **{fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}**.")
    L.append(f"- Families: {fs['families']}")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: requires beating B1_market_close on F1 & F2 OOS "
             "Brier/log-loss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional "
             "maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered 95% CI > 0, BH q<=0.05).")
    L.append(f"  - edge_hits: {g['edge_hits']}")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: requires beating B1_market_close "
             "on F1 & F2 OOS Brier/log-loss OR significant fill-conditional |Delta_AS| reduction (BH q<=0.05); "
             "tautological bust-reduction alone does NOT qualify.")
    L.append(f"  - deployable_hits: {len(g['deployable_hits'])}; maker_as_hits: {len(g['maker_as_hits'])} "
             f"(deployment minimum n_fill>={g.get('deployable_min_n_fill', 20)})")
    if g["deployable_hits"]:
        L.append(f"  - top deployable hits: {json.dumps(g['deployable_hits'][:6])}")
    if g["maker_as_hits"]:
        L.append(f"  - maker_as_hits: {json.dumps(g['maker_as_hits'][:6])}")
    bm = g.get("maker_as_hits_below_min") or []
    if bm:
        L.append(f"  - **below-minimum AS cells (not counted; n_fill<{g.get('deployable_min_n_fill', 20)}):** "
                 f"{json.dumps(bm)}")
    L.append("")
    L.append("### Significant formal tests (BH q<=0.05 on gid or date)")
    L.append("")
    sig = [t for t in res["formal_tests"] if ((t.get("q_bh_p_gid") or 1) <= 0.05 or (t.get("q_bh_p_date") or 1) <= 0.05)]
    L.append(f"Count: {len(sig)}")
    L.append("")
    if sig:
        L.append("| Test ID | Family | Fold | n_a | est | CI(gid) | CI(date) | q_bh(gid) | q_bh(date) |")
        L.append("|---|---|---|---:|---:|---|---|---:|---:|")
        for t in sig[:80]:
            L.append(f"| {t['id']} | {t['family']} | {t['fold']} | {t['n_a']} | {_fmt(t.get('est'),5)} | "
                     f"{_ci(t.get('ci_gid'))} | {_ci(t.get('ci_date'))} | "
                     f"{_fmt(t.get('q_bh_p_gid'),4)} | {_fmt(t.get('q_bh_p_date'),4)} |")
        if len(sig) > 80:
            L.append(f"| ... ({len(sig) - 80} more in JSON) | | | | | | | | |")
        L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res.get('frozen_evaluator', {}).get('variant')}` "
             f"({res.get('frozen_evaluator', {}).get('preds_rows')} rows, "
             f"{res.get('frozen_evaluator', {}).get('n_dates')} dates)")
    L.append(f"- frozen_evaluator: `{json.dumps(_json_clean(res.get('frozen_evaluator')), default=str)[:1000]}`")
    L.append(f"- blind_recompute: `{json.dumps(_json_clean(res.get('blind_recompute')), default=str)[:1000]}`")
    L.append("- Temp prediction CSV/JSON deleted after evaluation.")
    L.append("")
    L.append("## 8. Guardrail audit")
    L.append("")
    L.append("- Real-vig consensus_main only for F1/F2; translated_main_fair rows used = 0. "
             "No synthetic-ask (fair==ask) ROI claim.")
    L.append("- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET slate_date from game_start_utc, "
             "spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; 15+ ET dates/23k+ legs gate checked.")
    L.append("- Maker claims use maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
             "(raw shadow_quotes.db not needed/offloaded); strict min ask<=L at bid and bid+1c; fill-conditional.")
    L.append("- No SQLite writes, no live wiring, no bets/APIs/secrets, no git push.")
    L.append("")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3d = res["f3_band_counts"]
    cov_txt = "unknown"
    try:
        cov_txt = json.dumps(_json_clean(cov.get("f3_feature_coverage")), default=str)[:240]
    except Exception:
        pass
    lines = [
        "",
        "## FBQ-493 verified summary (2026-12-24)",
        f"1. **FBQ-493 NBA alt-rung 80-89c cap YES FNB20 + strict minutes-floor/low-blowout/low-foul localization: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal={res['formal_summary']['n_tests']}, "
        f"BH q<=0.05 gid/date={res['formal_summary']['n_q_bh_gid_le05']}/{res['formal_summary']['n_q_bh_date_le05']}, "
        f"Holm={res['formal_summary']['n_holm_gid_le05']}; B=2000 gid/date cluster bootstrap).",
        f"2. **Structural sparsity/localization:** F3 80_89c has {f3d['80_89']['n']:,} legs "
        f"({f3d['80_89']['yes_fnb20']} YES&FNB20) but only {f3d['80_89']['yes_fnb20_minL10']} YES&FNB20 pass "
        f"`min_L10>=28`, {f3d['80_89']['yes_fnb20_minL10_lb']} pass +low-blowout, {f3d['80_89']['yes_fnb20_minL10_lf']} "
        f"pass +low-foul and {f3d['80_89']['yes_fnb20_minL10_lblf']} pass full strict; rung90 (exact 0.90) adds "
        f"{f3d['rung90']['n']:,} legs vs strict 80_89 cap. F1/F2 real-vig consensus_main has zero YES asks >=0.80 "
        f"(max YES ask 0.789), so the exact YES 80-89c cell is F3-only.",
        f"3. **F3 taker/maker & B1:** F3 80_89c YES_FNB20 n={res['f3_study']['bands']['v493'].get('80_89', {}).get('YES_FNB20', {}).get('n', 0)}, "
        f"taker ROI={_fmt(res['f3_study']['bands']['v493'].get('80_89', {}).get('YES_FNB20', {}).get('taker_roi_ceil'), 4)} "
        f"{_ci(res['f3_study']['bands']['v493'].get('80_89', {}).get('YES_FNB20', {}).get('roi_ci_gid'))}; "
        f"strict arm n={res['f3_study']['bands']['v493'].get('80_89', {}).get('YES_FNB20_MINL10_LB_LF', {}).get('n', 0)} "
        f"ROI={_fmt(res['f3_study']['bands']['v493'].get('80_89', {}).get('YES_FNB20_MINL10_LB_LF', {}).get('taker_roi_ceil'), 4)}; "
        f"minL10 hi-vs-lo ROI diff={_fmt((res.get('mechanism_tests') or {}).get('minl10_hi_vs_lo', {}).get('diff'), 4)} "
        f"CI={_ci((res.get('mechanism_tests') or {}).get('minl10_hi_vs_lo', {}).get('ci95'))}; "
        f"edge_hits={len(g['edge_hits'])}, deployable_hits={len(g['deployable_hits'])}, "
        f"maker_as_hits(n_fill>=20)={len(g['maker_as_hits'])} "
        f"(below-min={len(g.get('maker_as_hits_below_min') or [])}); F3 coverage gate={cov['f3_coverage_gate']} "
        f"(legs={cov['f3_rows']:,}, dates={cov['f3_dates']}).",
        f"4. **Guardrails:** zero translated_main_fair/synthetic-ask rows; real-vig consensus_main on F1/F2; F3 "
        f"real Kalshi asks spread<=0.05 exact ceil fees ET slate_date DNP/scalar excluded, Nov 28-29 excluded; maker sim via "
        f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (9 ET dates<15 diagnostic only; strict min ask<=L); "
        f"new feature coverage F3={cov_txt}; frozen_evaluator+blind_recompute run on primary F3 taker rows then temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{OUT_STEM}.py`, `research/freebuff_runs/{OUT_STEM}.json`, "
        f"`research/freebuff_runs/{OUT_STEM}.md`, this 5-line append; no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-493 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-493 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-493 start seed={SEED} B={B_BOOT}")
    # No-overwrite guard for untracked target reports
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")

    hist, f3, meta = build_panels_493()
    tests = []

    hist_res = eval_hist_models_493(hist, tests)
    f3_res, f3 = eval_f3_models_493(f3, hist, tests)
    mech_tests = add_mechanism_tests(f3, tests)
    maker = run_maker_sim_493(f3, tests)

    # Primary frozen-eval rows: v493 80_89 YES_FNB20 if >=40 rows; else largest YES arm
    pcol = "p_soft_v493"
    lo, hi = next((a, b) for nm, a, b in BANDS if nm == PRIMARY_BAND)
    bd_prim = f3[(f3["ask"] >= lo) & (f3["ask"] < hi)].copy().reset_index(drop=True)
    masks_prim = compute_arm_masks_493(bd_prim, bd_prim[pcol].to_numpy(float))
    variant = "FBQ493_F3_80_89_YES_FNB20"
    primary_mask = masks_prim["YES_FNB20"]
    if int(primary_mask.sum()) < 40:
        for cand in ["YES_MINL10", "YES_ALL", "BAND_ALL"]:
            if int(masks_prim[cand].sum()) >= 40:
                primary_mask = masks_prim[cand]
                variant = f"FBQ493_F3_80_89_{cand}"
                break
    frozen_sum, blind_sum = run_frozen_eval(bd_prim, pcol, primary_mask, variant)

    apply_multiplicity(tests)

    # band count blocks for report
    hist_band_counts = hist_res["band_counts"]
    f3_band_counts = f3_res["data"]
    data_coverage = {
        "hist_rows_consensus_main": meta["hist_rows_consensus_main"],
        "hist_seasons": meta["hist_seasons"],
        "f3_rows": meta["f3_rows"],
        "f3_dates": meta["f3_dates"],
        "f3_date_min": meta["f3_date_min"],
        "f3_date_max": meta["f3_date_max"],
        "f3_games": meta["f3_games"],
        "dnp_rows_in_f3_panel": meta["f3_dnp_rows_panel"],
        "f3_coverage_gate": meta["f3_coverage_gate"],
        "global_f3_audit": meta["global_f3_audit"],
        "f3_feature_coverage": meta["f3_feature_coverage"],
        "hist_feature_coverage": meta["hist_feature_coverage"],
        "translated_main_fair_rows_used": 0,
        "hist_band_counts": hist_band_counts,
        "f3_band_counts": f3_band_counts,
    }
    res = {
        "study": "FBQ-493 NBA alt-rungs 80-89c cap: YES F_no_bust20 + strict minutes-floor & low-blowout-risk localization",
        "generated": datetime.now().astimezone().isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": False,
            "f1_f2_price_source": "real-vig consensus_main only",
            "f3_real_kalshi": "quote_time_log real asks, spread<=0.05, exact ceil taker fee, DNP/scalar excluded, ET slate_date",
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L; fill-conditional)",
        },
        "thresholds": {
            "MIN_FLOOR": MIN_FLOOR,
            "LOW_BLOWOUT_EXP_MAX": LOW_BLOWOUT_EXP_MAX,
            "LOW_BLOWOUT_PULL_MAX": LOW_BLOWOUT_PULL_MAX,
            "LOW_FOUL_GE4_MAX": LOW_FOUL_GE4_MAX,
        },
        "bands": {nm: [lo, hi] for nm, lo, hi in BANDS},
        "arm_descriptions": ARM_DESCS,
        "new_features": NEW_FEATS,
        "data_coverage": data_coverage,
        "hist_band_counts": hist_band_counts,
        "f3_band_counts": f3_band_counts,
        "f3_study": {
            "data": hist_res["data"],
            "folds": hist_res["folds"],
            "models": hist_res["models"],
            "bands": f3_res["bands"],
        },
        "history_models": hist_res["models"],
        "f3_models": f3_res["models"],
        "mechanism_tests": mech_tests,
        "maker_sim": maker,
        "formal_tests": tests,
        "formal_summary": {
            "n_tests": len(tests),
            "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
            "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
            "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
            "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
            "families": {f: int(sum(1 for t in tests if t["family"] == f))
                         for f in sorted(set(t["family"] for t in tests))},
        },
        "frozen_evaluator": frozen_sum,
        "blind_recompute": blind_sum,
    }
    res["gates"] = compute_gates_493(res, tests)
    res = _json_clean(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1, allow_nan=False)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.0f} KB)")
    write_report(res)
    append_master(res)
    log(f"DONE verdict={res['gates']['verdict']} EDGE={res['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']} formal={len(tests)}")
    print(json.dumps({
        "verdict": res["gates"]["verdict"], "EDGE": res["gates"]["EDGE"],
        "DEPLOYABLE_FIX": res["gates"]["DEPLOYABLE_FIX"],
        "f3_coverage_gate": res["gates"]["f3_coverage_gate"],
        "formal": len(tests), "sig_bh_gid": res["formal_summary"]["n_q_bh_gid_le05"],
        "deploy_hits": len(res["gates"]["deployable_hits"]),
        "edge_hits": len(res["gates"]["edge_hits"]),
        "maker_as_hits": len(res["gates"]["maker_as_hits"]),
        "f3_80_89_YES_FNB20": {
            "n": res["f3_study"]["bands"]["v493"]["80_89"].get("YES_FNB20", {}).get("n"),
            "roi": res["f3_study"]["bands"]["v493"]["80_89"].get("YES_FNB20", {}).get("taker_roi_ceil"),
        },
        "f3_80_89_strict": {
            "n": res["f3_study"]["bands"]["v493"]["80_89"].get("YES_FNB20_MINL10_LB_LF", {}).get("n"),
            "roi": res["f3_study"]["bands"]["v493"]["80_89"].get("YES_FNB20_MINL10_LB_LF", {}).get("taker_roi_ceil"),
        },
    }, indent=1))


if __name__ == "__main__":
    main()
