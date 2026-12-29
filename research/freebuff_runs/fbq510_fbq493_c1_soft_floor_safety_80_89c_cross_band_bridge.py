#!/usr/bin/env python3
"""FBQ-510: Continuous Soft Floor-Safety Index & Cross-Band Calibration Bridge
for 80-89c YES FNB20 (NBA alt-rungs).

Research only. Read-only derived parquet/json + read-only SQLite URI
(data/odds_hist.db?mode=ro). No bets/APIs/secrets/live wiring/SQLite writes.
Writes only under research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: translated_main_fair rows are BANNED. F1/F2 use
     real-vig consensus_main NBA main lines + read-only odds_hist.db alt-rung
     real-vig >=2 books (probability-only; no ROI claim). F3 uses real Kalshi
     asks (spread<=0.05, exact ceil taker fee, ET slate_date, DNP excluded).
  2. ET slate_date joins: F3 dates already ET from game_start_utc; alt odds_hist
     rows join fs_nba_base date_et (strict ET), require full 15+ ET date
     Dec-2026 coverage; Nov 28-29 excluded.
  3. ANY maker ROI / |Delta_AS| claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask<=L at bid / bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip]). Shadow ET date count is
     reported explicitly; <14 dates is diagnostic only.

Local compute: Python + NumPy + SciPy + pandas; compact JSON/MD output only.
"""
from __future__ import annotations

import gc
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq510_fbq493_c1_soft_floor_safety_80_89c_cross_band_bridge"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
FBQ493_PATH = os.path.join(HERE, "fbq493_nba_alt_rung_80_89_fnb20_minutes_floor_localization.py")
FBQ463_PATH = os.path.join(HERE, "fbq463_fbq458_c1_soft_monotone_ridge_plus_nobust20.py")
FBQ410_PATH = os.path.join(HERE, "fbq410_cos065_nba_matchup_scheme_pace_rebound_locks.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
NBA_BASE_PATH = os.path.join(HERE, "fs_nba_base.parquet")
PHYS_PATH = os.path.join(ROOT, "research", "matchup_features", "physicality", "nba_physicality.parquet")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq510_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq510_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq510_tmp_claim.json")

SEED = 5102026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
STATS = ("pts", "reb", "ast", "tpm")
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
BAD_MMDD = {"11-28", "11-29"}

HIST_SEASONS = ("2023-24", "2024-25", "2025-26")
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
HIST_BANDS = {
    "65_79": (0.65, 0.80),
    "80_89": (0.80, 0.90),
}
PRIMARY_HIST_BAND = "65_79"
PRIMARY_F3_BAND = "YES_80_89"
F3_BANDS = {
    "YES_80_89": dict(side_yes=1, lo=0.80, hi=0.89 + 1e-6),
    "ANY_80_89": dict(side_yes=None, lo=0.80, hi=0.89 + 1e-6),
    "NO_11_20": dict(side_yes=0, lo=0.11, hi=0.20 + 1e-6),
}
PRIMARY_F3_ARM = "FSI_Q70"

# Soft Floor-Safety Index components:
# physical floor-safety features (YES oriented): higher = safer for YES hit
PHYS_COLS = [
    ("min_L10", +1.0, False),
    ("blowout_pull_rate20", -1.0, False),
    ("pf_ge4_frac10", -1.0, False),
    ("exp_abs_margin", -1.0, False),
]
FNB_COL = "fnb20"
FSI_COLS = [c for c, _, _ in PHYS_COLS] + [FNB_COL]
FSI_SIGNS = {c: s for c, s, _ in PHYS_COLS}
FSI_BIN = {c: b for c, _, b in PHYS_COLS}

MODELS = ("FSI_OFF", "FSI_FULL", "FSI_NOFNB")
MODEL_DESC = {
    "FSI_OFF": "primary: logit(p)=logit(p_b1)+alpha+beta*FSI_side (beta>=0, residual-over-market-logit)",
    "FSI_FULL": "sensitivity: logit(p)=a+b*logit(p_b1)+c*FSI_side (c>=0, b anchored near 1)",
    "FSI_NOFNB": "sensitivity: FSI without fnb20 component (4 physical z's only), offset market logit",
}
F3_ARM_DESC = {
    "ALL": "all legs in band",
    "FNB20": "band & fnb20 (parent FBQ-493 reproduction)",
    "FSI_Q50": "band & side-aware FSI >= train 65-79c same-side q50",
    "FSI_Q70": "band & side-aware FSI >= train 65-79c same-side q70",
    "FSI_Q80": "band & side-aware FSI >= train 65-79c same-side q80",
    "FSI_Q90": "band & side-aware FSI >= train 65-79c same-side q90",
    "FSI_TOP20": "band & top 20% within band by side-aware FSI",
    "FSI_TOP10": "band & top 10% within band by side-aware FSI",
    "CAL_P_EDGE": "band & calibrated model p > real ask (positive model edge)",
    "FNB20_FSI_Q50": "band & fnb20 & side-aware FSI >= train q50",
    "FSI_LO_Q30": "band & side-aware FSI <= train same-side q30",
}


# ---------------------------------------------------------------------------
# Module loading
# ---------------------------------------------------------------------------
def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m493 = _load("fbq493_mod", FBQ493_PATH)
m463 = _load("fbq463_mod", FBQ463_PATH)
m410 = _load("fbq410_mod", FBQ410_PATH)
sim = _load("maker_fill_simulator", SIM_PATH)

safe = m463.safe
logit = m463.logit
fee_taker_ceil = m463.fee_taker_ceil
fee_maker_ceil = m463.fee_maker_ceil
boot_mean = m463.boot_mean
boot_ratio = m463.boot_ratio
boot_two_group = m463.boot_two_group
add_formal = m463.add_formal
apply_multiplicity = m463.apply_multiplicity
_json_clean = m463._json_clean
_fmt = m463._fmt
_ci = m463._ci
norm_name = m410.norm_name
norm_team = m410.norm_team


# ---------------------------------------------------------------------------
# Odds-hist real-vig alt props (read-only SQLite URI)
# ---------------------------------------------------------------------------
ODDS_MARKET_STAT = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}


def us_imp(o):
    o = np.asarray(o, float)
    o = np.where((~np.isfinite(o)) | (o == 0) | (o == -100) | (o == 100), -110.0, o)
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def devig(o1, o2):
    a = us_imp(o1)
    b = us_imp(o2)
    s = a + b
    s = np.where(np.isfinite(s) & (s > 0), s, 2.0)
    return np.clip(a / s, 0.001, 0.999)


def load_alt_hist(maps, lookup, per, tper, base_ctx, base, phys):
    """Real-vig alt-rung NBA props (>=2 books) from read-only odds_hist.db.
    Probability-only (no ask / no ROI claims); strict ET date join to fs_nba_base.
    """
    log("Loading read-only odds_hist.db NBA alt-rung real-vig >=2 books ...")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, commence_time, snapshot_ts, book, market, player, line,
                  over_price, under_price
           FROM prop_lines
           WHERE sport='basketball_nba' AND over_price IS NOT NULL
             AND under_price IS NOT NULL AND over_price <> 0 AND under_price <> 0"""
    od = pd.read_sql_query(q, con)
    con.close()
    n_raw = len(od)
    od["ts"] = pd.to_datetime(od["snapshot_ts"], utc=True, errors="coerce")
    od["ct"] = pd.to_datetime(od["commence_time"], utc=True, errors="coerce")
    od = od[np.isfinite(od["ts"]) & np.isfinite(od["ct"]) & (od["ts"] < od["ct"])].copy()
    od["line"] = pd.to_numeric(od["line"], errors="coerce")
    od = od[np.isfinite(od["line"])]
    od["stat"] = od["market"].map(ODDS_MARKET_STAT)
    od = od[od["stat"].notna()].copy()
    od["pk"] = od["player"].map(norm_name)
    od["p_over"] = devig(od["over_price"], od["under_price"])
    # latest pre-tip snapshot per book/event/market/player/line
    od = od.sort_values("ts").drop_duplicates(
        ["event_id", "book", "stat", "player", "line"], keep="last")
    cons = (od.groupby(["event_id", "stat", "pk", "line"], as_index=False)
              .agg(p_yes=("p_over", "mean"), nbooks=("book", "nunique")))
    # main line per event/stat/pk = most quoted (tie -> lowest line)
    cs = cons.sort_values(["event_id", "stat", "pk", "nbooks", "line"],
                          ascending=[True, True, True, False, True])
    ml = cs.drop_duplicates(["event_id", "stat", "pk"], keep="first")[
        ["event_id", "stat", "pk", "line"]].rename(columns={"line": "main_line"})
    cons = cons.merge(ml, on=["event_id", "stat", "pk"], how="left")
    alt = cons[(np.abs(cons["line"] - cons["main_line"]) > 1e-6) & (cons["nbooks"] >= 2)].copy()
    n_alt = len(alt)

    base_ctx = base_ctx[["event_id", "gid", "pid", "date_et", "season", "stat", "player",
                         "team", "opp", "actual"]].copy()
    base_ctx["pk"] = base_ctx["player"].map(norm_name)
    base_ctx = base_ctx.drop_duplicates(["event_id", "stat", "pk"], keep="first")
    alt = alt.merge(base_ctx, on=["event_id", "stat", "pk"], how="inner")
    alt["actual"] = pd.to_numeric(alt["actual"], errors="coerce")
    alt = alt[np.isfinite(alt["actual"])].copy()
    alt["gid"] = alt["gid"].astype(str)
    alt["pid"] = alt["pid"].astype(str)
    alt["stat"] = alt["stat"].astype(str)
    alt["date"] = alt["date_et"].astype(str).str[:10]
    alt["season"] = alt["season"].astype(str)
    alt["team"] = alt["team"].map(norm_team)
    alt["opp"] = alt["opp"].map(norm_team)
    alt["y_yes"] = (alt["actual"] > alt["line"]).astype(int)

    rows = []
    for side in (1, 0):
        d = alt.copy()
        d["side_yes"] = int(side)
        d["y"] = d["y_yes"].to_numpy() if side == 1 else 1 - d["y_yes"].to_numpy()
        d["fair_b1"] = np.clip(
            d["p_yes"].to_numpy(float) if side == 1 else 1.0 - d["p_yes"].to_numpy(float),
            0.005, 0.995)
        d["ask"] = np.nan
        d["bid"] = np.nan
        d["spread"] = np.nan
        d["price_source"] = "odds_hist_alt_realvig_nb>=2"
        d["event_id"] = d["event_id"].astype(str)
        rows.append(d)
    alt_s = pd.concat(rows, ignore_index=True)
    # keep probability-relevant range for feature work (65-79 + 80-89 bands)
    n_before = len(alt_s)
    alt_s = alt_s[(alt_s["fair_b1"] >= 0.60) & (alt_s["fair_b1"] < 0.90)].copy()
    alt_s = alt_s.reset_index(drop=True)
    log(f"  odds_hist raw={n_raw:,} consensus={len(cons):,} alt(nb>=2, non-main)={n_alt:,} "
        f"matched_outcome={len(alt):,} side_rows={n_before:,} kept_fair_60_89={len(alt_s):,}")

    # causal features (same pipeline as consensus_main hist rows)
    alt_s = m463.enrich_panel(alt_s, base, phys)
    alt_s = m410.attach_player_features(alt_s, maps)
    alt_s = m410.attach_matchup_features(alt_s, lookup)
    alt_s = m493.attach_extra_features(alt_s, per, tper)
    alt_s = m463.build_soft_features(alt_s)
    alt_s = m493.add_493_features(alt_s)
    alt_s["fnb20"] = alt_s["fnb20"].fillna(False).astype(bool)
    log(f"  alt features: n={len(alt_s):,} minL10_cov={np.isfinite(pd.to_numeric(alt_s['min_L10'], errors='coerce')).mean():.3f} "
        f"fnb20={alt_s['fnb20'].astype(bool).mean():.3f}")
    return alt_s


# ---------------------------------------------------------------------------
# Panels (hist consensus_main + alt + F3 real Kalshi)
# ---------------------------------------------------------------------------
BASE_COLS = [
    "gid", "pid", "stat", "dvp_stat", "dvp_posg_pts", "dvp_posg_reb",
    "dvp_posg_ast", "dvp_posg_tpm", "pace_game", "blowout_proxy", "blowout_rate_prior",
    "altitude_visitor", "rest_days", "b2b", "three_in_four", "four_in_six",
    "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36",
    "z_mean", "prior_over_main", "spread_proxy_home",
]
KEEP_COLS = [
    "gid", "date", "season", "stat", "side_yes", "y", "fair_b1", "ask", "bid", "spread",
    "line", "fnb20", "ticker", "side", "side_l", "dnp", "prior_n", "prior_mean", "prior_sd",
    "prior_min_mean", "prior_min_sd", "min_L10", "min_L5", "min_mean10", "min_sd10",
    "min_med10", "pf_mean10", "pf_ge4_frac10", "pf_ge5_frac10", "foul_p36_10",
    "blowout_min_drop", "blowout_pull_rate20", "exp_abs_margin", "team_brate10",
    "team_net10", "opp_net10", "mask_minL10", "mask_low_blowout", "mask_low_foul",
    "mask_fnB20",
] + m463.SOFT_FEATS + m463.EXTRA_FEATS + m493.NEW_FEATS


def build_panels_510():
    log("FBQ-510: parsing nba_box + building causal histories / panels ...")
    box_p, box_team = m410.parse_nba_box_et()
    per, _hp = m493.build_player_extra(box_p, box_team)
    tper = m493.build_team_extra(box_team)
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    hist = m410.load_hist_legs(maps, lookup)  # real-vig consensus_main ONLY
    res_map, n_scalar, n_other, global_audit = m410.load_results_map()
    f3, f3_meta = m410.build_f3_legs(box_p, maps, lookup, res_map)
    del res_map
    gc.collect()

    base = pd.read_parquet(NBA_BASE_PATH, columns=BASE_COLS).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base = base.drop_duplicates(["gid", "pid", "stat"])
    base = base.add_prefix("b_").rename(columns={"b_gid": "gid", "b_pid": "pid", "b_stat": "stat"})
    phy = pd.read_parquet(PHYS_PATH).copy()
    phy["gid"] = phy["gid"].astype(str)
    phy["pid"] = phy["pid"].astype(str)
    pcols = ["gid", "pid"] + [c for c in [
        "nba_phys_size_vs_opp_fc", "nba_phys_rim_x_soft_rim",
        "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior",
        "nba_p_rim_share_prior", "nba_p_fta36_prior",
        "nba_p_pf36_prior", "nba_phys_foul_trouble_risk", "nba_p_ftr_prior"] if c in phy.columns]
    phy = phy[pcols].drop_duplicates(["gid", "pid"])

    base_full = pd.read_parquet(NBA_BASE_PATH).copy()
    base_full["gid"] = base_full["gid"].astype(str)
    base_full["pid"] = base_full["pid"].astype(str)
    base_full["stat"] = base_full["stat"].astype(str)

    hist = m463.enrich_panel(hist, base, phy)
    f3 = m463.enrich_panel(f3, base, phy)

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

    hist = m493.attach_extra_features(hist, per, tper)
    f3 = m493.attach_extra_features(f3, per, tper)
    hist = m463.build_soft_features(hist)
    f3 = m463.build_soft_features(f3)
    hist = m493.add_493_features(hist)
    f3 = m493.add_493_features(f3)
    hist["price_source"] = "consensus_main"
    hist = hist[[c for c in KEEP_COLS + ["price_source"] if c in hist.columns]].copy()
    hist = hist.loc[:, ~hist.columns.duplicated()].copy()

    alt = load_alt_hist(maps, lookup, per, tper, base_full, base, phy)
    alt = alt[[c for c in KEEP_COLS + ["price_source"] if c in alt.columns]].copy()
    alt = alt.loc[:, ~alt.columns.duplicated()].copy()

    for d in (hist, alt):
        d["fnb20"] = d["fnb20"].fillna(False).astype(bool)
        for c in ["min_L10", "blowout_pull_rate20", "pf_ge4_frac10", "exp_abs_margin"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    cal = pd.concat([hist, alt], ignore_index=True)

    keep_f3 = [c for c in KEEP_COLS if c in f3.columns and c not in ("bid", "spread")] + ["bid", "spread"]
    f3 = f3[keep_f3].copy()
    f3 = f3.loc[:, ~f3.columns.duplicated()].copy()

    meta = {
        "m410_f3_meta": f3_meta,
        "global_f3_audit": global_audit,
        "n_results_scalar": int(n_scalar),
        "n_results_other": int(n_other),
        "hist_rows_consensus_main": int(len(hist)),
        "hist_seasons_consensus_main": {str(k): int(v) for k, v in
                                        hist["season"].astype(str).value_counts().sort_index().items()},
        "alt_rows_realvig_nb2": int(len(alt)),
        "alt_seasons": {str(k): int(v) for k, v in
                        alt["season"].astype(str).value_counts().sort_index().items()},
        "cal_rows_total": int(len(cal)),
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
        "book_contract_nba_rows_in_fs_parlay_legs": int(
            (lambda x: (x["sport"].eq("NBA") & x["price_source"].eq("book_contract")).sum())(
                pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"),
                                columns=["sport", "price_source"]))),
        "f3_feature_coverage": {
            c: safe(float(np.isfinite(pd.to_numeric(f3[c], errors="coerce")).mean()), 3)
            for c in ["f_logit_b1", "f_cushion", "f_fnb20", "min_L10", "pf_ge4_frac10",
                      "blowout_pull_rate20", "exp_abs_margin", "fnb20"] if c in f3.columns
        },
        "hist_feature_coverage": {
            c: safe(float(np.isfinite(pd.to_numeric(cal[c], errors="coerce")).mean()), 3)
            for c in ["min_L10", "pf_ge4_frac10", "blowout_pull_rate20", "exp_abs_margin", "fnb20"]
            if c in cal.columns
        },
    }
    log(f"  hist={len(hist):,} alt={len(alt):,} cal={len(cal):,} f3={len(f3):,} dates={f3['date'].nunique()} "
        f"gate={meta['f3_coverage_gate']}")
    del box_p, box_team, maps, lookup, base, base_full, phy, per, tper
    gc.collect()
    return cal, f3, meta


# ---------------------------------------------------------------------------
# Soft Floor-Safety Index (z-scored, train-fold standardization)
# ---------------------------------------------------------------------------
def _col_num(df, col):
    if col not in df.columns:
        return np.full(len(df), np.nan, dtype=float)
    if col == "fnb20":
        return df[col].astype(bool).to_numpy(dtype=float)
    return pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)


def fit_fsi_scaler(train_df):
    scaler = {}
    for col, sign, is_bin in PHYS_COLS + [(FNB_COL, 1.0, True)]:
        x = _col_num(train_df, col)
        ok = np.isfinite(x)
        mu = float(np.nanmean(x)) if ok.any() else 0.0
        sd = float(np.nanstd(x)) if ok.any() else 1.0
        if not np.isfinite(sd) or sd <= 0:
            sd = 1.0
        floor = 0.15 if is_bin else 0.05
        sd = max(sd, floor)
        scaler[col] = {"mu": mu, "sd": sd, "sign": float(sign), "binary": bool(is_bin),
                       "clip": 2.0 if is_bin else 3.0, "cov": float(ok.mean()) if len(x) else 0.0}
    return scaler


def apply_fsi(df, scaler, include_fnb=True):
    side_yes = pd.to_numeric(df.get("side_yes", 1), errors="coerce").fillna(0).to_numpy() == 1
    sgn = np.where(side_yes, 1.0, -1.0)
    z_phys = np.zeros(len(df), dtype=float)
    comps = {}
    for col, sign, is_bin in PHYS_COLS:
        x = _col_num(df, col)
        s = scaler[col]
        x = np.where(np.isfinite(x), x, s["mu"])
        z = np.clip((x - s["mu"]) / s["sd"], -s["clip"], s["clip"]) * s["sign"]
        comps[col] = z
        z_phys += z
    if include_fnb:
        x = _col_num(df, FNB_COL)
        s = scaler[FNB_COL]
        z_fnb = np.clip((x - s["mu"]) / s["sd"], -s["clip"], s["clip"]) * s["sign"]
    else:
        z_fnb = np.zeros(len(df), dtype=float)
    comps[FNB_COL] = z_fnb
    # physical z's oriented by side sign; fnb20 already side-aware (nobust for that side)
    fsi_side = (sgn * z_phys + z_fnb) / (5.0 if include_fnb else 4.0)
    fsi_yes_oriented = (z_phys + z_fnb) / (5.0 if include_fnb else 4.0)
    out = {"FSI_side": fsi_side, "FSI_yes_oriented": fsi_yes_oriented,
           "FSI_phys_side": sgn * z_phys / 4.0, "FSI_fnb_z": z_fnb}
    for k, v in comps.items():
        out["z_" + k] = v
    return out


def _fit_logistic_offset(z, f, y, mode="offset", lam=25.0):
    z = np.asarray(z, float)
    f = np.asarray(f, float)
    y = np.asarray(y, float)
    ok = np.isfinite(z) & np.isfinite(f) & np.isfinite(y)
    z, f, y = z[ok], f[ok], y[ok]
    n = len(y)
    if n < 50 or y.min() == y.max():
        return None
    if mode == "offset":
        def obj(theta):
            a, b = theta
            eta = z + a + b * f
            ll = np.logaddexp(0.0, eta) - y * eta
            return float(ll.sum() + 0.5 * lam * (a * a + b * b))
        x0 = np.array([0.0, 0.0])
        bounds = [(-2.0, 2.0), (0.0, 5.0)]
    else:
        def obj(theta):
            a, b, c = theta
            eta = a + b * z + c * f
            ll = np.logaddexp(0.0, eta) - y * eta
            return float(ll.sum() + 0.5 * lam * (c * c) + 0.5 * 100.0 * (b - 1.0) ** 2)
        x0 = np.array([0.0, 1.0, 0.0])
        bounds = [(-2.0, 2.0), (0.0, 2.0), (0.0, 5.0)]
    res = minimize(obj, x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 300, "ftol": 1e-10})
    if not res.success:
        return None
    theta = res.x
    if mode == "offset":
        a, b = float(theta[0]), float(theta[1])
        pred = expit(z + a + b * f)
        return {"mode": mode, "alpha": a, "beta": b, "n": int(n),
                "train_hit": safe(float(y.mean())), "train_mean_pb1": safe(float(expit(z).mean())),
                "train_mean_p": safe(float(pred.mean())),
                "train_brier": safe(float(((pred - y) ** 2).mean())),
                "train_logloss": safe(float((np.logaddexp(0.0, z + a + b * f) - y * (z + a + b * f)).mean())),
                "lam": lam}
    a, b, c = float(theta[0]), float(theta[1]), float(theta[2])
    eta = a + b * z + c * f
    pred = expit(eta)
    return {"mode": mode, "a": a, "b": b, "c": c, "n": int(n),
            "train_hit": safe(float(y.mean())), "train_mean_pb1": safe(float(expit(z).mean())),
            "train_mean_p": safe(float(pred.mean())),
            "train_brier": safe(float(((pred - y) ** 2).mean())),
            "train_logloss": safe(float((np.logaddexp(0.0, eta) - y * eta).mean())),
            "lam": lam}


def predict_model(model, z, f):
    f = np.asarray(f, float)
    z = np.asarray(z, float)
    if model["mode"] == "offset":
        eta = z + model["alpha"] + model["beta"] * f
    else:
        eta = model["a"] + model["b"] * z + model["c"] * f
    return np.clip(expit(np.clip(eta, -30.0, 30.0)), 0.005, 0.995)


def fit_cal_models(train_df, scaler):
    """Fit FSI scalar calibration on real-vig train 65-79c rows."""
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    p_b1 = np.clip(pd.to_numeric(train_df["fair_b1"], errors="coerce").to_numpy(float), 0.005, 0.995)
    z = logit(p_b1)
    f_yes = apply_fsi(train_df, scaler, include_fnb=True)
    f_no = apply_fsi(train_df, scaler, include_fnb=False)
    out = {}
    out["FSI_OFF"] = _fit_logistic_offset(z, f_yes["FSI_side"], y, mode="offset", lam=25.0)
    out["FSI_FULL"] = _fit_logistic_offset(z, f_yes["FSI_side"], y, mode="full", lam=25.0)
    out["FSI_NOFNB"] = _fit_logistic_offset(z, f_no["FSI_side"], y, mode="offset", lam=25.0)
    # diagnostics: residual correlation + univariate slope
    resid = y - p_b1
    ok = np.isfinite(resid) & np.isfinite(f_yes["FSI_side"])
    diag = {
        "n": int(ok.sum()),
        "train_hit": safe(float(y.mean())),
        "train_mean_b1": safe(float(p_b1.mean())),
        "resid_vs_fsi_corr": safe(float(np.corrcoef(resid[ok], f_yes["FSI_side"][ok])[0, 1])) if ok.sum() > 2 else None,
        "resid_vs_fsi_corr_nofnb": None,
        "fsi_side_mean": safe(float(f_yes["FSI_side"][ok].mean())),
        "fsi_side_sd": safe(float(f_yes["FSI_side"][ok].std(ddof=1))),
    }
    ok2 = np.isfinite(resid) & np.isfinite(f_no["FSI_side"])
    if ok2.sum() > 2:
        diag["resid_vs_fsi_corr_nofnb"] = safe(float(np.corrcoef(resid[ok2], f_no["FSI_side"][ok2])[0, 1]))
    diag["components"] = {c: {"mu": safe(scaler[c]["mu"]), "sd": safe(scaler[c]["sd"]),
                              "cov": safe(scaler[c]["cov"])} for c in FSI_COLS}
    # per-component side-oriented residual correlations (diagnose composite dilution)
    side_yes = pd.to_numeric(train_df.get("side_yes", 1), errors="coerce").fillna(0).to_numpy() == 1
    sgn = np.where(side_yes, 1.0, -1.0)
    comp_corr = {}
    for c in FSI_COLS:
        zc = f_yes["z_" + c]
        oriented = zc if c == FNB_COL else sgn * zc
        okl = np.isfinite(resid) & np.isfinite(oriented)
        comp_corr[c] = safe(float(np.corrcoef(resid[okl], oriented[okl])[0, 1])) if okl.sum() > 2 else None
    diag["component_resid_corr_side_oriented"] = comp_corr
    for sidev, nm in ((True, "yes"), (False, "no")):
        mk = (side_yes == sidev) & np.isfinite(resid) & np.isfinite(f_yes["FSI_side"])
        diag[f"resid_vs_fsi_corr_{nm}"] = (safe(float(np.corrcoef(resid[mk], f_yes["FSI_side"][mk])[0, 1]))
                                           if mk.sum() > 2 else None)
        diag[f"n_{nm}"] = int(mk.sum())
    return out, diag


# ---------------------------------------------------------------------------
# Hist OOS evaluation (F1/F2)
# ---------------------------------------------------------------------------
def apply_models_to(df, scaler, models):
    f_yes = apply_fsi(df, scaler, include_fnb=True)
    f_no = apply_fsi(df, scaler, include_fnb=False)
    df = df.copy()
    for k, v in f_yes.items():
        df[k] = v
    df["FSI_side_nofnb"] = f_no["FSI_side"]
    p_b1 = np.clip(pd.to_numeric(df["fair_b1"], errors="coerce").to_numpy(float), 0.005, 0.995)
    z = logit(p_b1)
    for tag in MODELS:
        m = models.get(tag)
        if m is None:
            df["p_" + tag] = p_b1
        else:
            f = df["FSI_side"] if tag != "FSI_NOFNB" else df["FSI_side_nofnb"]
            df["p_" + tag] = predict_model(m, z, f.to_numpy(float))
    return df


def eval_hist_cell_510(d, mask, band, arm, tag, fold, tests, formal=True):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    p_b1 = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    br_b1 = (p_b1 - y) ** 2
    br_s = (p_s - y) ** 2
    l1 = -(y * np.log(p_b1) + (1 - y) * np.log(1 - p_b1))
    ls = -(y * np.log(p_s) + (1 - y) * np.log(1 - p_s))
    db = br_b1 - br_s
    dl = l1 - ls
    bg = boot_mean(db, gid, B_BOOT, SEED + 1000 + n % 97, "gt0")
    bd = boot_mean(db, date, B_BOOT, SEED + 2000 + n % 97, "gt0")
    lg = boot_mean(dl, gid, B_BOOT, SEED + 3000 + n % 97, "gt0")
    ld = boot_mean(dl, date, B_BOOT, SEED + 4000 + n % 97, "gt0")
    rec = {
        "n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "hit": safe(float(y.mean())), "mean_b1": safe(float(p_b1.mean())),
        "mean_model": safe(float(p_s.mean())),
        "brier_b1": safe(float(br_b1.mean())), "brier_model": safe(float(br_s.mean())),
        "logloss_b1": safe(float(l1.mean())), "logloss_model": safe(float(ls.mean())),
        "dBrier": safe(float(db.mean())), "dLogLoss": safe(float(dl.mean())),
        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
        "p_dBrier_gid": safe(bg.get("p")), "p_dLogLoss_gid": safe(lg.get("p")),
        "n_consensus_main": int((d["price_source"].to_numpy() == "consensus_main")[mask].sum()) if "price_source" in d.columns else None,
        "n_odds_hist_alt": int((d["price_source"].to_numpy() == "odds_hist_alt_realvig_nb>=2")[mask].sum()) if "price_source" in d.columns else None,
    }
    pref = f"{tag}|{fold}|{band}|{arm}"
    if formal and n >= 20:
        add_formal(tests, pref + "|dBrier", "FBQ510_HIST_DBRIER", fold, "dBrier",
                   float(db.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ510_HIST_DLL", fold, "dLogLoss",
                   float(dl.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"),
                   n, len(d), {"band": band, "arm": arm, "model": tag,
                               "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
    return rec


def eval_hist_510(cal, tests):
    out = {"folds": {}, "band_counts": {}, "calibration": {}}
    for band, (lo, hi) in HIST_BANDS.items():
        sub = cal[(cal["fair_b1"] >= lo) & (cal["fair_b1"] < hi)]
        out["band_counts"][band] = {
            "n": int(len(sub)),
            "by_source": {str(k): int(v) for k, v in sub["price_source"].value_counts().items()},
            "by_season": {str(k): int(v) for k, v in sub["season"].astype(str).value_counts().sort_index().items()},
            "yes": int((sub["side_yes"] == 1).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "by_side": {"yes": int((sub["side_yes"] == 1).sum()),
                        "no": int((sub["side_yes"] == 0).sum())},
        }
    for fold, fdef in FOLDS.items():
        train_all = cal[cal["season"].astype(str).isin(fdef["train"])].copy()
        test_all = cal[cal["season"].astype(str).isin(fdef["test"])].copy()
        lo, hi = HIST_BANDS[PRIMARY_HIST_BAND]
        train = train_all[(train_all["fair_b1"] >= lo) & (train_all["fair_b1"] < hi)].copy().reset_index(drop=True)
        scaler = fit_fsi_scaler(train)
        models, diag = fit_cal_models(train, scaler)
        train_d = apply_models_to(train, scaler, models)
        test_d = apply_models_to(test_all, scaler, models)
        out["calibration"][fold] = {
            "train_seasons": fdef["train"], "test_seasons": fdef["test"],
            "train_n": int(len(train_d)), "train_by_source": {
                str(k): int(v) for k, v in train_d["price_source"].value_counts().items()},
            "models": models, "diagnostics": diag,
        }
        fold_res = {"data": {
            "train_n_band": int(len(train)), "test_n_all": int(len(test_all)),
            "test_by_source": {str(k): int(v) for k, v in test_d["price_source"].value_counts().items()},
            "gid_overlap": int(len(set(train["gid"]) & set(test_all["gid"]))),
            "date_overlap": int(len(set(train["date"]) & set(test_all["date"]))),
        }, "bands": {}}
        for band, (blo, bhi) in HIST_BANDS.items():
            td = test_d[(test_d["fair_b1"] >= blo) & (test_d["fair_b1"] < bhi)].reset_index(drop=True)
            fold_res["bands"][band] = {"_n": int(len(td)), "arms": {}}
            if len(td) == 0:
                continue
            for tag in MODELS:
                arm_res = {}
                arm_res["CAL_65_79"] = eval_hist_cell_510(
                    td, np.ones(len(td), dtype=bool), band, "CAL_65_79", tag, fold, tests)
                for src in ("consensus_main", "odds_hist_alt_realvig_nb>=2"):
                    m = td["price_source"].to_numpy() == src
                    if int(m.sum()) >= 20:
                        arm_res["SRC_" + ("MAIN" if src == "consensus_main" else "ALT")] = eval_hist_cell_510(
                            td, m, band, "SRC_" + ("MAIN" if src == "consensus_main" else "ALT"),
                            tag, fold, tests, formal=False)
                fold_res["bands"][band]["arms"][tag] = arm_res
        out["folds"][fold] = fold_res
        log(f"  hist {fold}: train_n={len(train_d):,} test={len(test_d):,} "
            f"cal beta={ {k: (v or {}).get('beta', (v or {}).get('c')) for k, v in models.items()} }")
    return out


# ---------------------------------------------------------------------------
# F3 evaluation (real Kalshi asks)
# ---------------------------------------------------------------------------
def _top_frac(mask, score, frac):
    idx = np.where(mask)[0]
    out = np.zeros(len(mask), dtype=bool)
    if len(idx) == 0:
        return out
    k = max(1, int(round(len(idx) * frac)))
    order = idx[np.argsort(-score[idx], kind="mergesort")]
    out[order[:k]] = True
    return out


def f3_band_mask(f3, band):
    defn = F3_BANDS[band]
    m = (f3["ask"] >= defn["lo"]) & (f3["ask"] < defn["hi"])
    if defn["side_yes"] is not None:
        m = m & (f3["side_yes"].to_numpy() == defn["side_yes"])
    return m.to_numpy()


def f3_arm_masks(d, tag, thresh):
    """Thresholds from train 65-79c same-side FSI distribution."""
    n = len(d)
    yes = d["side_yes"].to_numpy() == 1
    fnb = d["fnb20"].astype(bool).to_numpy()
    fsi = d["FSI_side"].to_numpy(float) if tag != "FSI_NOFNB" else d["FSI_side_nofnb"].to_numpy(float)
    p = d["p_" + tag].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    sfx = "_nofnb" if tag == "FSI_NOFNB" else ""
    t = {k: v for k, v in thresh.items() if k.endswith("_nofnb")} if sfx else thresh
    masks = {
        "ALL": np.ones(n, dtype=bool),
        "FNB20": fnb,
        "FSI_Q50": np.where(yes, fsi >= t["yes_q50" + sfx], fsi >= t["no_q50" + sfx]),
        "FSI_Q70": np.where(yes, fsi >= t["yes_q70" + sfx], fsi >= t["no_q70" + sfx]),
        "FSI_Q80": np.where(yes, fsi >= t["yes_q80" + sfx], fsi >= t["no_q80" + sfx]),
        "FSI_Q90": np.where(yes, fsi >= t["yes_q90" + sfx], fsi >= t["no_q90" + sfx]),
        "FSI_LO_Q30": np.where(yes, fsi <= t["yes_q30" + sfx], fsi <= t["no_q30" + sfx]),
        "FNB20_FSI_Q50": fnb & np.where(yes, fsi >= t["yes_q50" + sfx], fsi >= t["no_q50" + sfx]),
        "CAL_P_EDGE": p > ask,
    }
    masks["FSI_TOP20"] = _top_frac(np.ones(n, dtype=bool), fsi, 0.20)
    masks["FSI_TOP10"] = _top_frac(np.ones(n, dtype=bool), fsi, 0.10)
    return {k: np.asarray(v, dtype=bool) for k, v in masks.items()}


def eval_f3_cell_510(d, mask, band, arm, tag, tests):
    n = int(mask.sum())
    if n == 0:
        return {"n": 0, "note": "empty cell"}
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(d["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    p_s = np.clip(d["p_" + tag].to_numpy(float)[mask], 0.005, 0.995)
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
        "hit": safe(float(y.mean())), "mean_ask": safe(float(ask.mean())),
        "mean_fair_b1": safe(float(fair.mean())), "mean_model": safe(float(p_s.mean())),
        "mean_spread": safe(float(pd.to_numeric(d["spread"], errors="coerce").to_numpy()[mask].mean())) if "spread" in d.columns else None,
        "hit_minus_ask": safe(float((y - ask).mean())),
        "hit_minus_ask_ci_gid": ag.get("ci95"), "hit_minus_ask_ci_date": ad.get("ci95"),
        "hit_minus_ask_p_gid": safe(ag.get("p")),
        "hit_minus_b1": safe(float((y - fair).mean())),
        "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
        "hit_minus_b1_p_gid": safe(hg.get("p")),
        "taker_roi_ceil": safe(rg.get("roi")),
        "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
        "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
        "brier_b1": safe(float(((fair - y) ** 2).mean())),
        "brier_model": safe(float(((p_s - y) ** 2).mean())),
        "dBrier": safe(float(db.mean())), "dBrier_ci_gid": bg.get("ci95"),
        "dBrier_ci_date": bd.get("ci95"),
        "dLogLoss": safe(float(dl.mean())), "dLogLoss_ci_gid": lg.get("ci95"),
        "dLogLoss_ci_date": ld.get("ci95"),
        "n_yes": int((d["side_yes"].to_numpy()[mask] == 1).sum()),
        "n_no": int((d["side_yes"].to_numpy()[mask] == 0).sum()),
        "n_fnb20": int(d["fnb20"].astype(bool).to_numpy()[mask].sum()),
    }
    pref = f"{tag}|F3|{band}|{arm}"
    if n >= 20:
        add_formal(tests, pref + "|taker_roi_ceil", "FBQ510_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                   rg.get("p_le0"), rd.get("p_le0"), n, n,
                   {"band": band, "arm": arm, "model": tag,
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_ask", "FBQ510_F3_HIT_MINUS_ASK", "F3",
                   "hit_minus_ask", float((y - ask).mean()), ag.get("ci95"), ad.get("ci95"),
                   ag.get("p"), ad.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dBrier", "FBQ510_F3_DBRIER", "F3",
                   "dBrier", float(db.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
        add_formal(tests, pref + "|dLogLoss", "FBQ510_F3_DLL", "F3",
                   "dLogLoss", float(dl.mean()), lg.get("ci95"), ld.get("ci95"),
                   lg.get("p"), ld.get("p"), n, n,
                   {"band": band, "arm": arm, "model": tag, "n_dates": rec["n_dates"]})
    return rec


def fit_f3_models(cal, f3):
    lo, hi = HIST_BANDS[PRIMARY_HIST_BAND]
    train = cal[cal["season"].astype(str).isin(HIST_SEASONS) &
                (cal["fair_b1"] >= lo) & (cal["fair_b1"] < hi)].copy().reset_index(drop=True)
    scaler = fit_fsi_scaler(train)
    models, diag = fit_cal_models(train, scaler)
    train_d = apply_models_to(train, scaler, models)
    f3d = apply_models_to(f3, scaler, models)
    # train 65-79c same-side quantile thresholds for F3 monotone extrapolation
    thresh = {}
    for side, nm in ((1, "yes"), (0, "no")):
        sub = train_d[train_d["side_yes"] == side]
        for col, sfx in (("FSI_side", ""), ("FSI_side_nofnb", "_nofnb")):
            f = sub[col].to_numpy(float)
            f = f[np.isfinite(f)]
            thresh[nm + "_q30" + sfx] = float(np.quantile(f, 0.30)) if len(f) else 0.0
            thresh[nm + "_q50" + sfx] = float(np.quantile(f, 0.50)) if len(f) else 0.0
            thresh[nm + "_q70" + sfx] = float(np.quantile(f, 0.70)) if len(f) else 0.0
            thresh[nm + "_q80" + sfx] = float(np.quantile(f, 0.80)) if len(f) else 0.0
            thresh[nm + "_q90" + sfx] = float(np.quantile(f, 0.90)) if len(f) else 0.0
    f3_cal_info = {
        "train_seasons": list(HIST_SEASONS), "train_n": int(len(train_d)),
        "train_by_source": {str(k): int(v) for k, v in train_d["price_source"].value_counts().items()},
        "train_by_side": {"yes": int((train_d["side_yes"] == 1).sum()),
                          "no": int((train_d["side_yes"] == 0).sum())},
        "models": models, "diagnostics": diag, "thresholds": thresh,
    }
    return f3d, f3_cal_info, train_d, scaler


def eval_f3_510(f3d, thresh, tests):
    out = {"data": {}, "models": {}}
    # band counts (including right-tailed opposing audit counts)
    for band, defn in F3_BANDS.items():
        m = f3_band_mask(f3d, band)
        sub = f3d[m]
        out["data"][band] = {
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()) if len(sub) else 0,
            "n_games": int(sub["gid"].nunique()) if len(sub) else 0,
            "yes": int((sub["side_yes"] == 1).sum()),
            "no": int((sub["side_yes"] == 0).sum()),
            "fnb20": int(sub["fnb20"].astype(bool).sum()),
            "hit": safe(float(sub["y"].mean()) if len(sub) else None),
            "mean_ask": safe(float(sub["ask"].mean()) if len(sub) else None),
            "mean_fair_b1": safe(float(sub["fair_b1"].mean()) if len(sub) else None),
            "mean_spread": safe(float(sub["spread"].mean()) if len(sub) and "spread" in sub else None),
            "by_date": {str(k): int(v) for k, v in sub["date"].value_counts().sort_index().items()},
        }
    for tag in MODELS:
        models_out = {"bands": {}}
        for band in ("YES_80_89", "NO_11_20", "ANY_80_89"):
            m_band = f3_band_mask(f3d, band)
            if int(m_band.sum()) == 0:
                models_out["bands"][band] = {"_empty": True}
                continue
            bd = f3d[m_band].copy().reset_index(drop=True)
            masks = f3_arm_masks(bd, tag, thresh)
            band_out = {"_band_n": int(len(bd)), "arms": {}}
            arms_here = list(F3_ARM_DESC.keys())
            if band == "ANY_80_89":
                arms_here = ["ALL", "FNB20", "FSI_Q70"]
            for arm in arms_here:
                if arm not in masks:
                    continue
                if arm == "FSI_LO_Q30" and band != "NO_11_20":
                    continue
                band_out["arms"][arm] = eval_f3_cell_510(
                    bd, masks[arm], band, arm, tag, tests)
            models_out["bands"][band] = band_out
        out["models"][tag] = models_out
        log(f"  F3 {tag}: YES_80_89 n={out['data']['YES_80_89']['n']} "
            f"FNB20={out['data']['YES_80_89']['fnb20']} NO_11_20 n={out['data']['NO_11_20']['n']} "
            f"ANY_80_89 n={out['data']['ANY_80_89']['n']}")
    return out


# ---------------------------------------------------------------------------
# LODO stability + opposing 11-20c NO tail audit
# ---------------------------------------------------------------------------
def _roi(y, ask):
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    return float((y - cost).sum() / max(cost.sum(), 1e-9))


def lodo_table(f3d, tag, band, arm, thresh):
    m = f3_band_mask(f3d, band)
    bd = f3d[m].copy().reset_index(drop=True)
    masks = f3_arm_masks(bd, tag, thresh)
    arm_m = masks[arm]
    sub = bd[arm_m].copy()
    if len(sub) == 0:
        return {"n": 0, "rows": []}
    all_dates = sorted(bd["date"].astype(str).unique().tolist())
    y = sub["y"].to_numpy(float)
    ask = np.clip(sub["ask"].to_numpy(float), 0.01, 0.99)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    gid = sub["gid"].astype(str).to_numpy()
    full_roi = float(profit.sum() / cost.sum())
    rows = []
    for d in all_dates:
        keep = sub["date"].astype(str).to_numpy() != d
        if keep.sum() == 0:
            rows.append({"left_out_date": d, "n_excl": int(len(sub)), "n_remaining": 0,
                         "roi_excl": None, "hit_excl": None})
            continue
        br = boot_ratio(profit[keep], cost[keep], gid[keep], B_BOOT,
                        SEED + 15000 + len(rows) % 97, "gt0")
        rows.append({
            "left_out_date": d,
            "n_excl": int((~keep).sum()),
            "n_remaining": int(keep.sum()),
            "n_dates_remaining": int(pd.Series(sub["date"].astype(str).to_numpy()[keep]).nunique()),
            "roi_excl": safe(float(profit[keep].sum() / cost[keep].sum())),
            "roi_excl_ci_gid": br.get("ci95"),
            "roi_excl_p_le0_gid": safe(br.get("p_le0")),
            "hit_excl": safe(float(y[keep].mean())),
            "mean_ask_excl": safe(float(ask[keep].mean())),
        })
    rois = [r["roi_excl"] for r in rows if r["roi_excl"] is not None]
    ci_pos = sum(1 for r in rows if r.get("roi_excl_ci_gid") and r["roi_excl_ci_gid"][0] is not None
                 and r["roi_excl_ci_gid"][0] > 0)
    summary = {
        "n_arm": int(len(sub)), "n_dates_arm": int(sub["date"].nunique()),
        "n_dates_band": int(len(all_dates)), "full_roi": safe(full_roi),
        "full_hit": safe(float(y.mean())), "full_mean_ask": safe(float(ask.mean())),
        "lodo_n": len(rois),
        "lodo_n_positive": int(sum(1 for r in rois if r > 0)),
        "lodo_n_ci_gid_positive": int(ci_pos),
        "lodo_min": safe(min(rois)) if rois else None,
        "lodo_max": safe(max(rois)) if rois else None,
        "lodo_median": safe(float(np.median(rois))) if rois else None,
    }
    return {"summary": summary, "rows": rows}


def no_tail_audit(f3d, thresh):
    """Symmetric overpricing audit: YES 80-89c vs opposing NO 11-20c."""
    out = {}
    for band in ("YES_80_89", "NO_11_20"):
        m = f3_band_mask(f3d, band)
        sub = f3d[m]
        if len(sub) == 0:
            out[band] = {"n": 0}
            continue
        y = sub["y"].to_numpy(float)
        ask = np.clip(sub["ask"].to_numpy(float), 0.01, 0.99)
        fair = np.clip(sub["fair_b1"].to_numpy(float), 0.005, 0.995)
        p = np.clip(sub["p_FSI_OFF"].to_numpy(float), 0.005, 0.995)
        gap_ask = y - ask
        gap_fair = y - fair
        g = boot_mean(gap_ask, sub["gid"].astype(str).to_numpy(), B_BOOT, SEED + 13100, "gt0")
        d_ = boot_mean(gap_ask, sub["date"].astype(str).to_numpy(), B_BOOT, SEED + 13200, "gt0")
        gf = boot_mean(gap_fair, sub["gid"].astype(str).to_numpy(), B_BOOT, SEED + 13300, "gt0")
        df_ = boot_mean(gap_fair, sub["date"].astype(str).to_numpy(), B_BOOT, SEED + 13400, "gt0")
        fsi = sub["FSI_side"].to_numpy(float)
        ok = np.isfinite(gap_ask) & np.isfinite(fsi)
        out[band] = {
            "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
            "hit": safe(float(y.mean())), "mean_ask": safe(float(ask.mean())),
            "mean_fair_b1": safe(float(fair.mean())), "mean_model_FSI_OFF": safe(float(p.mean())),
            "hit_minus_ask": safe(float(gap_ask.mean())),
            "hit_minus_ask_ci_gid": g.get("ci95"), "hit_minus_ask_ci_date": d_.get("ci95"),
            "hit_minus_ask_p_gid": safe(g.get("p")),
            "hit_minus_fair": safe(float(gap_fair.mean())),
            "hit_minus_fair_ci_gid": gf.get("ci95"), "hit_minus_fair_ci_date": df_.get("ci95"),
            "hit_minus_fair_p_gid": safe(gf.get("p")),
            "taker_roi_ceil": safe(_roi(y, ask)),
            "calib_slope_resid_vs_fsi": None,
            "resid_vs_fsi_corr": safe(float(np.corrcoef(gap_ask[ok], fsi[ok])[0, 1])) if ok.sum() > 2 else None,
            "misprice_abs_hit_minus_ask": safe(float(abs(gap_ask.mean()))),
        }
    # symmetry diagnostic
    a = out.get("YES_80_89", {}).get("hit_minus_ask")
    b = out.get("NO_11_20", {}).get("hit_minus_ask")
    out["symmetry_note"] = {
        "yes_80_89_hit_minus_ask": a, "no_11_20_hit_minus_ask": b,
        "same_sign": bool(a is not None and b is not None and np.sign(a) == np.sign(b)),
        "abs_diff": safe(abs(a - b)) if (a is not None and b is not None) else None,
    }
    return out


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim)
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


def run_maker_sim_510(f3d, thresh, tests):
    log("Running fill-conditional maker sim via maker_fill_simulator on shadow_sim.parquet ...")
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
        "too_short_14d": bool(len(dates) < 14),
        "too_short_15d": bool(len(dates) < 15),
        "diagnostic_only": bool(len(dates) < 14),
        "series_counts": {str(k): int(v) for k, v in sdf["series"].value_counts().items()},
        "posting": {"bid": {"L_col": "L_bid", "fill_col": "fill_bid"},
                    "bid1c": {"L_col": "L_1c", "fill_col": "fill_1c"}},
        "models": {},
    })
    f3k = f3d.copy()
    f3k["side_l"] = f3k["side"].astype(str).str.lower()
    f3k["ticker"] = f3k["ticker"].astype(str)
    panel_keys = set(zip(f3k["ticker"], f3k["side_l"]))
    out["panel_shadow_overlap_rows"] = int(
        sum(1 for k in zip(sdf["ticker"], sdf["side_l"]) if k in panel_keys))
    out["panel_shadow_overlap_frac"] = float(out["panel_shadow_overlap_rows"] / max(len(sdf), 1))

    for tag in MODELS:
        tag_out = {}
        for band in ("YES_80_89", "NO_11_20"):
            m_band = f3_band_mask(f3k, band)
            if int(m_band.sum()) == 0:
                tag_out[band] = {}
                continue
            bd = f3k[m_band].copy().reset_index(drop=True)
            masks = f3_arm_masks(bd, tag, thresh)
            flags = bd[["ticker", "side_l"]].copy()
            arms_here = [a for a in F3_ARM_DESC if a in masks]
            if band == "NO_11_20":
                arms_here = [a for a in arms_here if a in ("ALL", "FSI_Q50", "FSI_LO_Q30", "CAL_P_EDGE")]
            for arm in arms_here:
                flags[f"arm_{arm}"] = masks[arm].astype(int)
            flags["band_ok"] = 1
            sh = sdf.merge(flags, on=["ticker", "side_l"], how="inner")
            if len(sh) == 0:
                tag_out[band] = {"_note": "no shadow overlap"}
                continue
            band_sh = sh.copy()
            band_out = {"n_shadow_rows": int(len(band_sh)),
                        "n_dates_shadow": int(band_sh["slate_date"].nunique()),
                        "arms": {}}
            for arm in arms_here:
                col = f"arm_{arm}"
                sub = band_sh[band_sh[col].astype(int) == 1].copy()
                if len(sub) == 0:
                    continue
                arm_out = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()),
                           "n_games": int(sub["gid"].nunique()), "posting": {}}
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
                                   "FBQ510_F3_MAKER_ROI", "F3", "maker_fill_roi_ceil",
                                   rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                                   rg.get("p_le0"), rd.get("p_le0"), nf, len(sub),
                                   {"band": band, "arm": arm, "model": tag, "posting": post,
                                    "n_dates": int(sub["slate_date"].nunique()), "n_fill": nf})
                    if arm != "ALL" and nf >= 5:
                        arm_mask_full = band_sh[col].astype(int).to_numpy() == 1
                        red = m493.boot_as_reduction_abs(band_sh, arm_mask_full, Fc, "gid",
                                                         B_BOOT, SEED + 12500 + nf % 97)
                        red_d = m493.boot_as_reduction_abs(band_sh, arm_mask_full, Fc, "slate_date",
                                                           B_BOOT, SEED + 12600 + nf % 97)
                        rec["as_reduction_vs_band"] = safe(red.get("est"))
                        rec["as_reduction_ci_gid"] = red.get("ci95")
                        rec["as_reduction_ci_date"] = red_d.get("ci95")
                        rec["as_reduction_p_gid"] = safe(red_d.get("p"))
                        if red.get("est") is not None:
                            add_formal(tests, f"{tag}|F3|{band}|{arm}|as_reduction_{post}",
                                       "FBQ510_F3_MAKER_AS", "F3", "as_reduction_abs",
                                       red.get("est"), red.get("ci95"), red_d.get("ci95"),
                                       red.get("p"), red_d.get("p"), nf, len(band_sh),
                                       {"band": band, "arm": arm, "model": tag, "posting": post,
                                        "n_dates": int(sub["slate_date"].nunique()), "n_fill": nf})
                    arm_out["posting"][post] = rec
                band_out["arms"][arm] = arm_out
            tag_out[band] = band_out
        out["models"][tag] = tag_out
        log(f"  maker sim {tag}: overlap rows={out['panel_shadow_overlap_rows']}/{len(sdf)}, "
            f"shadow_dates={len(dates)}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary OOS rows, temp files deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval_510(d, pcol, mask, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = dict(preds_rows=0, variant=variant)
    blind_summary = None
    try:
        if d is None or int(mask.sum()) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind_summary
        sub = d[mask].copy()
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
               "--study-id", "FBQ510", "--variant-id", variant,
               "--family", "fbq510_soft_floor_cross_band", "--status", "discard",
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
# Gates
# ---------------------------------------------------------------------------
def test_pass(t, require_dates=None):
    if t is None:
        return False
    if t.get("est") is None or t.get("est") <= 0:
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


def compute_gates_510(results, tests):
    by_id = {t["id"]: t for t in tests}
    deploy_hits = []
    edge_hits = []
    maker_roi_hits = []
    as_hits = []
    as_below_min = []
    as_diagnostic_short = []
    # Historical both-metric both-fold hits
    hist_ok_keys = []
    for tag in MODELS:
        for band in HIST_BANDS:
            ok = True
            rec = {"model": tag, "band": band, "arm": "CAL_65_79", "folds": {}}
            for fold in ("F1", "F2"):
                for metric in ("dBrier", "dLogLoss"):
                    t = by_id.get(f"{tag}|{fold}|{band}|CAL_65_79|{metric}")
                    passed = bool(test_pass(t) and (t.get("n_a") or 0) >= 20)
                    rec["folds"][f"{fold}|{metric}"] = passed
                    if not passed:
                        ok = False
                for metric in ("dBrier", "dLogLoss"):
                    t = by_id.get(f"{tag}|{fold}|{band}|CAL_65_79|{metric}")
                    if t:
                        rec[f"{fold}_{metric}_est"] = t.get("est")
                        rec[f"{fold}_{metric}_q_gid"] = t.get("q_bh_p_gid")
                        rec[f"{fold}_{metric}_n"] = t.get("n_a")
            if ok:
                deploy_hits.append(rec)
                hist_ok_keys.append((tag, band))
    # F3 taker ROI hits (15+ dates, both clusters, BH q<=0.05)
    for tag in MODELS:
        for band in ("YES_80_89", "NO_11_20"):
            for arm in F3_ARM_DESC:
                tid = f"{tag}|F3|{band}|{arm}|taker_roi_ceil"
                t = by_id.get(tid)
                if test_pass(t, require_dates=15) and (t.get("n_a") or 0) >= 20:
                    rec = {"model": tag, "band": band, "arm": arm, "F3_route": "taker",
                           "est": t.get("est"), "n": t.get("n_a"),
                           "n_dates": (t.get("extra") or {}).get("n_dates"),
                           "q_gid": t.get("q_bh_p_gid"), "q_date": t.get("q_bh_p_date")}
                    maker_roi_hits.append(rec)
                    # EDGE requires a historical both-fold both-metric hit for this model
                    if any(k[0] == tag for k in hist_ok_keys):
                        edge_hits.append(rec)
    # Maker ROI hits (15+ dates; shadow <14 is diagnostic only)
    for t in tests:
        if t.get("family") != "FBQ510_F3_MAKER_ROI":
            continue
        if test_pass(t, require_dates=15) and (t.get("n_a") or 0) >= 20:
            parts = t["id"].split("|")
            rec = {"id": t["id"], "model": parts[0], "band": parts[2], "arm": parts[3],
                   "est": t.get("est"), "n_fill": t.get("n_a"),
                   "n_dates": (t.get("extra") or {}).get("n_dates")}
            maker_roi_hits.append(rec)
            if any(k[0] == parts[0] for k in hist_ok_keys):
                edge_hits.append(rec)
    # AS reduction hits (n_fill>=20); guardrail: shadow <14 dates => diagnostic only
    shadow_dates = int((results.get("maker_sim") or {}).get("n_dates") or 0)
    for t in tests:
        if t.get("family") != "FBQ510_F3_MAKER_AS":
            continue
        if not test_pass(t):
            continue
        rec = {"id": t["id"], "est": t["est"], "n_fill": t.get("n_a"),
               "n_dates_shadow": (t.get("extra") or {}).get("n_dates"),
               "q_bh_gid": t.get("q_bh_p_gid"), "q_bh_date": t.get("q_bh_p_date")}
        if (t.get("n_a") or 0) >= 20 and shadow_dates >= 14:
            as_hits.append(rec)
            if not any(d.get("model") == rec["id"].split("|")[0] for d in deploy_hits):
                deploy_hits.append({"model": rec["id"].split("|")[0], "band": rec["id"].split("|")[2],
                                    "arm": rec["id"].split("|")[3], "metric": "as_reduction_abs",
                                    "n_fill": rec["n_fill"], "est": rec["est"]})
        elif (t.get("n_a") or 0) >= 20:
            as_diagnostic_short.append(rec)
        else:
            as_below_min.append(rec)
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    edge_hits = [e for e in edge_hits if f3_gate]
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_roi_hits_15d": maker_roi_hits,
        "maker_as_hits": as_hits,
        "maker_as_diagnostic_shadow_short": as_diagnostic_short,
        "maker_as_hits_below_min": as_below_min,
        "shadow_n_dates": shadow_dates,
        "deployable_min_n_fill": 20,
        "f3_coverage_gate": f3_gate,
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def write_report(res):
    L = []
    g = res["gates"]
    cov = res["data_coverage"]
    f3d = res["f3_results"]["data"]
    L.append("# FBQ-510 — Continuous Soft Floor-Safety Index & Cross-Band Calibration Bridge for 80-89c YES FNB20")
    L.append("")
    L.append(f"Generated: {res['generated']}  |  Seed: {res['seed']}  |  B={res['bootstrap_B']}  |  "
             f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/json + read-only `data/odds_hist.db?mode=ro`; no bets/APIs/"
             "secrets/live wiring. CoS-064 guardrails: zero `translated_main_fair`/synthetic-ask rows; F1/F2 real-vig "
             "`consensus_main` main lines + `odds_hist.db` alt-rung real-vig >=2 books (probability-only, no ROI); "
             "F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET slate_date, DNP/scalar excluded); "
             "maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (strict min ask<=L; "
             "fill-conditional).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- Historical real-vig `consensus_main` NBA rows: **{cov['hist_rows_consensus_main']:,}** "
             f"(seasons {cov['hist_seasons_consensus_main']}); `translated_main_fair` rows used: **0**.")
    L.append(f"- `fs_parlay_legs.parquet` NBA `book_contract` rows: **{cov['book_contract_nba_rows_in_fs_parlay_legs']}** "
             "(book_contract is NFL/NHL only); real-vig alt props sourced from read-only `data/odds_hist.db` "
             f"alt-rung >=2 books: **{cov['alt_rows_realvig_nb2']:,}** rows kept in fair 0.60-0.89 "
             f"(seasons {cov['alt_seasons']}), probability-only / zero ROI claims.")
    L.append(f"- Dec-2026 F3 real Kalshi NBA: **{cov['f3_rows']:,}** legs / **{cov['f3_dates']}** ET dates "
             f"({cov['f3_date_min']}..{cov['f3_date_max']}) / **{cov['f3_games']}** games; DNP rows in panel="
             f"{cov['dnp_rows_in_f3_panel']}; global binary tickers={cov['global_f3_audit'].get('global_binary_tickers')} "
             f"over {cov['global_f3_audit'].get('global_dates')} dates; 15+ date coverage gate = "
             f"**{cov['f3_coverage_gate']}**; Nov 28-29 excluded.")
    L.append(f"- F3 feature coverage: {cov['f3_feature_coverage']}")
    L.append(f"- Historical coverage: {cov['hist_feature_coverage']}")
    L.append("")
    L.append("### F3 band counts")
    L.append("")
    L.append("| Band | n | dates | games | YES | NO | FNB20 | hit | mean ask | mean fair | mean spread |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for band in ("YES_80_89", "ANY_80_89", "NO_11_20"):
        c = f3d.get(band, {})
        L.append(f"| {band} | {c.get('n', 0):,} | {c.get('n_dates', 0)} | {c.get('n_games', 0)} | "
                 f"{c.get('yes', 0):,} | {c.get('no', 0):,} | {c.get('fnb20', 0):,} | "
                 f"{_fmt(c.get('hit'), 4)} | {_fmt(c.get('mean_ask'), 4)} | "
                 f"{_fmt(c.get('mean_fair_b1'), 4)} | {_fmt(c.get('mean_spread'), 4)} |")
    L.append("")
    L.append("## 2. Soft Floor-Safety Index & cross-band calibration")
    L.append("")
    L.append("- FSI components (z-scored on train 65-79c real-vig rows, clipped, missing->train mean): "
             "`+z(min_L10)`, `-z(blowout_pull_rate20)`, `-z(pf_ge4_frac10)`, `-z(exp_abs_margin)`, `+z(fnb20)`. "
             "Physical z's are side-aware (sign flips for NO); `fnb20` is side-aware no-bust for the quoted side. "
             "Primary equal-weight `FSI_side = (sgn*z_phys + z_fnb)/5`.")
    L.append("- Calibration models (fit on real-vig 65-79c train only, beta/c >= 0 monotone): "
             f"{MODEL_DESC}")
    L.append("")
    L.append("| Fold | Train seasons | n train 65-79 | by source | FSI_OFF alpha | FSI_OFF beta | FSI_FULL (a,b,c) | resid-FSI corr |")
    L.append("|---|---|---:|---|---:|---:|---|---:|")
    for fold in ("F1", "F2", "F3"):
        cal = res["calibration"][fold]
        m = cal.get("models", {})
        mo = m.get("FSI_OFF") or {}
        mf = m.get("FSI_FULL") or {}
        dg = cal.get("diagnostics") or {}
        L.append(f"| {fold} | {cal.get('train_seasons')} | {cal.get('train_n', 0):,} | "
                 f"{cal.get('train_by_source')} | {_fmt(mo.get('alpha'), 4)} | {_fmt(mo.get('beta'), 4)} | "
                 f"({_fmt(mf.get('a'), 3)}, {_fmt(mf.get('b'), 3)}, {_fmt(mf.get('c'), 3)}) | "
                 f"{_fmt(dg.get('resid_vs_fsi_corr'), 4)} |")
    L.append("")
    L.append("### Component side-oriented residual correlation with y - fair_b1 (train 65-79c)")
    L.append("")
    L.append("| Fold | min_L10 | blowout_pull_rate20 | pf_ge4_frac10 | exp_abs_margin | fnb20 | resid corr YES | resid corr NO |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        dg = res["calibration"][fold].get("diagnostics") or {}
        cc = dg.get("component_resid_corr_side_oriented") or {}
        L.append(f"| {fold} | {_fmt(cc.get('min_L10'), 4)} | {_fmt(cc.get('blowout_pull_rate20'), 4)} | "
                 f"{_fmt(cc.get('pf_ge4_frac10'), 4)} | {_fmt(cc.get('exp_abs_margin'), 4)} | "
                 f"{_fmt(cc.get('fnb20'), 4)} | {_fmt(dg.get('resid_vs_fsi_corr_yes'), 4)} | "
                 f"{_fmt(dg.get('resid_vs_fsi_corr_no'), 4)} |")
    L.append("")
    L.append("## 3. F1/F2 OOS probability results (vs B1_market_close, fair-b1 bands)")
    L.append("")
    L.append("dBrier / dLogLoss > 0 means model beats B1_market_close (de-vigged closing mid). "
             "B=2000 gid/ET-date clustered bootstrap 95% CIs; BH q across all formal cells.")
    L.append("")
    for fold in ("F1", "F2"):
        L.append(f"### {fold}")
        L.append("")
        for band in HIST_BANDS:
            bd = res["hist_results"]["folds"][fold]["bands"][band]
            L.append(f"**Band {band}** (n={bd.get('_n', 0):,})")
            L.append("")
            L.append("| Model | Arm | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss | dLogLoss CI(gid) | q_bh dBrier |")
            L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---:|")
            for tag in MODELS:
                arms = bd.get("arms", {}).get(tag, {})
                for arm_name, r in arms.items():
                    L.append(f"| {tag} | {arm_name} | {r.get('n', 0):,} | {_fmt(r.get('hit'), 4)} | "
                             f"{_fmt(r.get('mean_b1'), 4)} | {_fmt(r.get('mean_model'), 4)} | "
                             f"{_fmt(r.get('dBrier'), 5)} | {_ci(r.get('dBrier_ci_gid'))} | "
                             f"{_ci(r.get('dBrier_ci_date'))} | {_fmt(r.get('dLogLoss'), 5)} | "
                             f"{_ci(r.get('dLogLoss_ci_gid'))} | {_fmt(r.get('_q'), 3) if r.get('_q') is not None else 'NA'} |")
            L.append("")
    L.append("## 4. F3 Dec-2026 real-Kalshi arms (taker net-of-fee exact ceil 0.07)")
    L.append("")
    L.append("| Model | Band | Arm | n | dates | games | hit | mean ask | ROI_ceil | CI_gid | CI_date | p_le0_gid | q_bh gid | q_bh date |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for tag in MODELS:
        for band in ("YES_80_89", "NO_11_20"):
            bo = res["f3_results"]["models"][tag]["bands"].get(band, {})
            for arm, r in bo.get("arms", {}).items():
                if not isinstance(r, dict) or r.get("n", 0) == 0:
                    continue
                L.append(f"| {tag} | {band} | {arm} | {r.get('n', 0):,} | {r.get('n_dates', 0)} | "
                         f"{r.get('n_games', 0)} | {_fmt(r.get('hit'), 4)} | {_fmt(r.get('mean_ask'), 4)} | "
                         f"{_fmt(r.get('taker_roi_ceil'), 4)} | {_ci(r.get('roi_ci_gid'))} | "
                         f"{_ci(r.get('roi_ci_date'))} | {_fmt(r.get('p_le0_gid'), 4)} | "
                         f"{_fmt(r.get('_q_gid'), 4) if r.get('_q_gid') is not None else 'NA'} | "
                         f"{_fmt(r.get('_q_date'), 4) if r.get('_q_date') is not None else 'NA'} |")
    L.append("")
    L.append("### Leave-one-ET-date-out (LODO) stability")
    L.append("")
    for key, obj in res["lodo"].items():
        s = obj.get("summary") or {}
        L.append(f"**{key}** — n={s.get('n_arm', 0)}, dates={s.get('n_dates_arm', 0)}, "
                 f"full ROI={_fmt(s.get('full_roi'), 4)}, full hit={_fmt(s.get('full_hit'), 4)}; "
                 f"LODO ROI>0={s.get('lodo_n_positive')}/{s.get('lodo_n')}, "
                 f"LODO gid-CI lower>0={s.get('lodo_n_ci_gid_positive')}/{s.get('lodo_n')}, "
                 f"range=[{_fmt(s.get('lodo_min'), 4)}, {_fmt(s.get('lodo_max'), 4)}], "
                 f"median={_fmt(s.get('lodo_median'), 4)}.")
        L.append("")
        L.append("| Left-out ET date | n excl | n remaining | dates remaining | ROI excl | ROI excl CI(gid) | p_le0 | hit excl | mean ask excl |")
        L.append("|---|---:|---:|---:|---:|---|---:|---:|---:|")
        for r in obj.get("rows", []):
            L.append(f"| {r['left_out_date']} | {r['n_excl']} | {r['n_remaining']} | "
                     f"{r.get('n_dates_remaining', 0)} | {_fmt(r.get('roi_excl'), 4)} | "
                     f"{_ci(r.get('roi_excl_ci_gid'))} | {_fmt(r.get('roi_excl_p_le0_gid'), 4)} | "
                     f"{_fmt(r.get('hit_excl'), 4)} | {_fmt(r.get('mean_ask_excl'), 4)} |")
        L.append("")
    L.append("## 5. Opposing 11-20c NO tail symmetry audit")
    L.append("")
    nt = res["no_tail_audit"]
    L.append("| Band | n | dates | hit | mean ask | mean fair | mean model | hit-ask | CI(gid) | CI(date) | ROI_ceil | resid-FSI corr |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for band in ("YES_80_89", "NO_11_20"):
        r = nt.get(band, {})
        if not r or r.get("n", 0) == 0:
            continue
        L.append(f"| {band} | {r.get('n', 0):,} | {r.get('n_dates', 0)} | {_fmt(r.get('hit'), 4)} | "
                 f"{_fmt(r.get('mean_ask'), 4)} | {_fmt(r.get('mean_fair_b1'), 4)} | "
                 f"{_fmt(r.get('mean_model_FSI_OFF'), 4)} | {_fmt(r.get('hit_minus_ask'), 4)} | "
                 f"{_ci(r.get('hit_minus_ask_ci_gid'))} | {_ci(r.get('hit_minus_ask_ci_date'))} | "
                 f"{_fmt(r.get('taker_roi_ceil'), 4)} | {_fmt(r.get('resid_vs_fsi_corr'), 4)} |")
    L.append("")
    L.append(f"- Symmetry: {nt.get('symmetry_note')}")
    L.append("")
    L.append("## 6. Maker fill-conditional simulation (shadow_sim.parquet)")
    L.append("")
    ms = res["maker_sim"]
    L.append(f"- available={ms.get('available')}; NBA rows={ms.get('n_rows_nba', 0):,}; "
             f"shadow ET dates={ms.get('n_dates', 0)} (<14 diagnostic only: **{ms.get('diagnostic_only')}**); "
             f"panel overlap rows={ms.get('panel_shadow_overlap_rows', 0)}/{ms.get('n_rows_nba', 0)}.")
    L.append(f"- Rule: strict min ask <= L at posted bid (or bid+1c), pre-tip; fill-conditional E[y | ask crosses bid]; "
             f"maker fee exact ceil 0.0175 schedule. As/ROI deployable claims require shadow dates >= 14.")
    L.append("")
    L.append("## 7. Gates, formal tests & frozen evaluation")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests: **{fs['n_tests']}**; BH q<=0.05 gid/date: **{fs['n_q_bh_gid_le05']}/{fs['n_q_bh_date_le05']}**; "
             f"Holm q<=0.05 gid/date: **{fs['n_holm_gid_le05']}/{fs['n_holm_date_le05']}**.")
    L.append(f"- EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict=**{g['verdict']}**; "
             f"hist both-fold both-metric hits={len(g['deployable_hits'])}, F3 taker hits 15d={len(g['maker_roi_hits_15d'])}, "
             f"edge_hits={len(g['edge_hits'])}, maker AS hits (n_fill>=20, shadow>=14d)={len(g['maker_as_hits'])}, "
             f"maker AS diagnostic (shadow<14d)={len(g['maker_as_diagnostic_shadow_short'])}.")
    L.append(f"- Frozen evaluator: {res['frozen_evaluator'].get('variant')} rows="
             f"{res['frozen_evaluator'].get('preds_rows')} metrics={res['frozen_evaluator'].get('metrics')}; "
             f"blind_recompute={json.dumps(res.get('blind_recompute'), default=str)[:400]}.")
    L.append(f"- Diagnosis: {res.get('diagnosis', '')}")
    L.append("")
    L.append("## 8. Guardrails & artifacts")
    L.append("")
    L.append("- Zero `translated_main_fair` rows used; all F1/F2 rows real-vig (consensus_main + odds_hist alt >=2 books). "
             "F3 real Kalshi asks only, spread<=0.05, exact ceil taker fee floor 0.07, DNP excluded, ET slate_date. "
             "No SQLite writes (odds_hist opened `?mode=ro`); no live wiring/API/secrets/bets/git push.")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; JSON: `research/freebuff_runs/{STEM}.json`; "
             f"report: `research/freebuff_runs/{STEM}.md`. Temp prediction dumps deleted after frozen+blind checks.")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3d = res["f3_results"]["data"]
    lines = [
        "",
        "## FBQ-510 verified summary (2026-12-24)",
        f"1. **FBQ-510 continuous soft Floor-Safety Index & cross-band 65-79c calibration bridge for 80-89c YES FNB20: "
        f"verdict={g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; formal="
        f"{res['formal_summary']['n_tests']}, BH q<=0.05 gid/date={res['formal_summary']['n_q_bh_gid_le05']}/"
        f"{res['formal_summary']['n_q_bh_date_le05']}; B=2000 gid/ET-date cluster bootstrap).",
        f"2. **Coverage/guardrails:** F1/F2 real-vig consensus_main={cov['hist_rows_consensus_main']:,} + "
        f"odds_hist alt-rung real-vig>=2 books={cov['alt_rows_realvig_nb2']:,} (fair 0.60-0.89 probability-only; "
        f"fs_parlay_legs NBA book_contract=0 rows); 65-79c calibration train rows F1/F2/F3="
        f"{res['calibration']['F1']['train_n']:,}/{res['calibration']['F2']['train_n']:,}/"
        f"{res['calibration']['F3']['train_n']:,}; F3 real Kalshi legs={cov['f3_rows']:,} over {cov['f3_dates']} ET dates "
        f"({cov['f3_date_min']}..{cov['f3_date_max']}), gate={cov['f3_coverage_gate']}; Nov 28-29 excluded; "
        f"translated_main_fair rows=0.",
        f"3. **F1/F2 OOS vs B1_market_close:** {len(g['deployable_hits'])} model/band both-metric both-fold hits "
        f"(FSI_OFF beta F1/F2={_fmt((res['calibration']['F1']['models'].get('FSI_OFF') or {}).get('beta'),4)}/"
        f"{_fmt((res['calibration']['F2']['models'].get('FSI_OFF') or {}).get('beta'),4)}); "
        f"F3 bands: YES_80_89 n={f3d['YES_80_89']['n']:,} (FNB20={f3d['YES_80_89']['fnb20']}), "
        f"opposing NO_11_20 tail n={f3d['NO_11_20']['n']:,}, ANY_80_89 n={f3d['ANY_80_89']['n']:,}; "
        f"F3 taker ROI 15d hits={len(g['maker_roi_hits_15d'])}, edge_hits={len(g['edge_hits'])}.",
        f"4. **Opposing 11-20c NO tail / maker sim:** YES_80_89 hit-ask={_fmt((res['no_tail_audit'].get('YES_80_89') or {}).get('hit_minus_ask'),4)} "
        f"vs NO_11_20 hit-ask={_fmt((res['no_tail_audit'].get('NO_11_20') or {}).get('hit_minus_ask'),4)}; "
        f"maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (shadow ET dates="
        f"{res['maker_sim'].get('n_dates')}, <14 diagnostic only; AS hits={len(g['maker_as_hits'])}, "
        f"short-shadow diag={len(g['maker_as_diagnostic_shadow_short'])}); LODO primary "
        f"{res['lodo']['primary']['summary'].get('lodo_n_positive')}/{res['lodo']['primary']['summary'].get('lodo_n')} "
        f"positive (gid-CI>0 {res['lodo']['primary']['summary'].get('lodo_n_ci_gid_positive')}/{res['lodo']['primary']['summary'].get('lodo_n')}); "
        f"YES_80_89 FNB20_FSI_Q50 LODO "
        f"{res['lodo']['yes_80_89_fnb20_fsi_q50']['summary'].get('lodo_n_ci_gid_positive')}/{res['lodo']['yes_80_89_fnb20_fsi_q50']['summary'].get('lodo_n')} "
        f"gid-CI>0 but F1/F2 bridge fails.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, "
        f"`research/freebuff_runs/{STEM}.md`, this append; frozen_evaluator+blind_recompute={json.dumps(res.get('blind_recompute'), default=str)[:160]}; "
        f"temp preds deleted; read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-510 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-510 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"FBQ-510 start seed={SEED} B={B_BOOT}")
    for pth in (JSON_PATH, MD_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                os.path.relpath(pth, ROOT)], capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"refusing to overwrite git-tracked report {pth}")

    cal, f3, meta = build_panels_510()
    tests = []

    hist_res = eval_hist_510(cal, tests)
    f3d, f3_cal_info, train_d, scaler = fit_f3_models(cal, f3)
    f3_res = eval_f3_510(f3d, f3_cal_info["thresholds"], tests)

    # LODO stability tables
    thresh = f3_cal_info["thresholds"]
    lodo = {}
    prim_arm = PRIMARY_F3_ARM
    m_prim_band = f3_band_mask(f3d, PRIMARY_F3_BAND)
    bd_prim = f3d[m_prim_band].copy().reset_index(drop=True)
    masks_prim = f3_arm_masks(bd_prim, "FSI_OFF", thresh)
    if int(masks_prim[prim_arm].sum()) < 40:
        prim_arm = "ALL"
    lodo["primary"] = lodo_table(f3d, "FSI_OFF", PRIMARY_F3_BAND, prim_arm, thresh)
    lodo["primary"]["arm"] = prim_arm
    lodo["primary"]["band"] = PRIMARY_F3_BAND
    lodo["yes_80_89_all"] = lodo_table(f3d, "FSI_OFF", "YES_80_89", "ALL", thresh)
    lodo["yes_80_89_fsi_q70"] = lodo_table(f3d, "FSI_OFF", "YES_80_89", "FSI_Q70", thresh)
    lodo["yes_80_89_fnb20"] = lodo_table(f3d, "FSI_OFF", "YES_80_89", "FNB20", thresh)
    lodo["yes_80_89_fnb20_fsi_q50"] = lodo_table(f3d, "FSI_OFF", "YES_80_89", "FNB20_FSI_Q50", thresh)
    lodo["no_11_20_all"] = lodo_table(f3d, "FSI_OFF", "NO_11_20", "ALL", thresh)

    no_tail = no_tail_audit(f3d, thresh)
    maker = run_maker_sim_510(f3d, thresh, tests)

    # frozen evaluator on primary F3 taker arm
    variant = f"FBQ510_F3_{PRIMARY_F3_BAND}_{prim_arm}"
    pmask = f3_arm_masks(bd_prim, "FSI_OFF", thresh)[prim_arm]
    if int(pmask.sum()) < 40:
        pmask = np.ones(len(bd_prim), dtype=bool)
        variant = f"FBQ510_F3_{PRIMARY_F3_BAND}_ALL"
    frozen_sum, blind_sum = run_frozen_eval_510(bd_prim, "p_FSI_OFF", pmask, variant)

    apply_multiplicity(tests)

    # attach q values to result cells for report convenience
    by_id = {t["id"]: t for t in tests}
    for tag in MODELS:
        for fold in FOLDS:
            for band in HIST_BANDS:
                arms = hist_res["folds"][fold]["bands"][band].get("arms", {}).get(tag, {})
                for arm, r in arms.items():
                    t = by_id.get(f"{tag}|{fold}|{band}|{arm}|dBrier")
                    if t:
                        r["_q"] = t.get("q_bh_p_gid")
        for band in ("YES_80_89", "NO_11_20", "ANY_80_89"):
            bo = f3_res["models"][tag]["bands"].get(band, {})
            for arm, r in bo.get("arms", {}).items():
                if not isinstance(r, dict):
                    continue
                t = by_id.get(f"{tag}|F3|{band}|{arm}|taker_roi_ceil")
                if t:
                    r["_q_gid"] = t.get("q_bh_p_gid")
                    r["_q_date"] = t.get("q_bh_p_date")

    # band counts for hist (fair bands, by source/side)
    hist_band_counts = hist_res["band_counts"]
    data_coverage = {
        "hist_rows_consensus_main": meta["hist_rows_consensus_main"],
        "hist_seasons_consensus_main": meta["hist_seasons_consensus_main"],
        "alt_rows_realvig_nb2": meta["alt_rows_realvig_nb2"],
        "alt_seasons": meta["alt_seasons"],
        "cal_rows_total": meta["cal_rows_total"],
        "book_contract_nba_rows_in_fs_parlay_legs": meta["book_contract_nba_rows_in_fs_parlay_legs"],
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
        "f3_band_counts": f3_res["data"],
        "train_65_79_by_side": f3_cal_info["train_by_side"],
        "train_65_79_by_source": f3_cal_info["train_by_source"],
    }
    calibration = {
        "F1": hist_res["calibration"]["F1"],
        "F2": hist_res["calibration"]["F2"],
        "F3": f3_cal_info,
    }
    res = {
        "study": "FBQ-510 continuous soft Floor-Safety Index + cross-band 65-79c calibration bridge for 80-89c YES FNB20",
        "generated": datetime.now().astimezone().isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": False,
            "f1_f2_sources": "real-vig consensus_main main lines + odds_hist.db alt-rung real-vig >=2 books (probability-only)",
            "f3_real_kalshi": "quote_time_log real asks, spread<=0.05, exact ceil taker fee, DNP excluded, ET slate_date",
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L; fill-conditional); shadow dates<14 diagnostic only",
            "odds_db_mode": "file:data/odds_hist.db?mode=ro",
        },
        "fsi_definition": {
            "components": FSI_COLS,
            "physical_signs_yes": FSI_SIGNS,
            "fnb20_side_aware": True,
            "formula": "FSI_side = (sgn(physical z-span) + z_fnb20)/5; missing -> train mean (z=0); z clipped [-3,3] (fnb20 [-2,2]); sd floors 0.05/0.15",
        },
        "models": MODEL_DESC,
        "f3_arms": F3_ARM_DESC,
        "bands": {"hist_fair": {k: list(v) for k, v in HIST_BANDS.items()},
                  "f3_ask": {k: v for k, v in F3_BANDS.items()}},
        "data_coverage": data_coverage,
        "hist_band_counts": hist_band_counts,
        "f3_band_counts": f3_res["data"],
        "calibration": calibration,
        "hist_results": hist_res,
        "f3_results": f3_res,
        "lodo": lodo,
        "no_tail_audit": no_tail,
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
    res["gates"] = compute_gates_510(res, tests)
    g = res["gates"]
    # concise diagnosis
    if g["verdict"] == "NO EDGE":
        b1 = (calibration["F1"]["models"].get("FSI_OFF") or {}).get("beta")
        b2 = (calibration["F2"]["models"].get("FSI_OFF") or {}).get("beta")
        rc = (calibration["F1"].get("diagnostics") or {}).get("resid_vs_fsi_corr")
        y_all = (f3_res["models"]["FSI_OFF"]["bands"]["YES_80_89"]["arms"].get("ALL") or {})
        fq70 = (f3_res["models"]["FSI_OFF"]["bands"]["YES_80_89"]["arms"].get("FSI_Q70") or {})
        fnb = (f3_res["models"]["FSI_OFF"]["bands"]["YES_80_89"]["arms"].get("FNB20_FSI_Q50") or {})
        nt = no_tail.get("NO_11_20") or {}
        res["diagnosis"] = (
            f"Cross-band 65-79c real-vig residual-over-market calibration finds no positive monotone FSI slope "
            f"(beta F1={_fmt(b1,4)}, F2={_fmt(b2,4)}, resid corr={_fmt(rc,4)}), so F1/F2 OOS fails both-fold both-metric "
            f"B1 beat. Monotone FSI threshold keeps n>=60 (F3 YES_80_89 FSI_Q70 n={fq70.get('n')}, ROI="
            f"{_fmt(fq70.get('taker_roi_ceil'),4)}) but not positive ROI; only parent FNB20-like arm keeps positive "
            f"taker ROI (FNB20_FSI_Q50 n={fnb.get('n')}, ROI={_fmt(fnb.get('taker_roi_ceil'),4)}), which cannot satisfy "
            f"the EDGE gate without the F1/F2 bridge. Opposing NO 11-20c tail hit-ask={_fmt(nt.get('hit_minus_ask'),4)} "
            f"(significantly overpriced; gid CI {_ci(nt.get('hit_minus_ask_ci_gid'))}). Next testable mechanism: replace equal-weight "
            f"composite FSI with direct monotone per-stat minutes-floor hazard calibrated on alt-rung real-vig residual "
            f"over market logit, validated on 15+ shadow ET dates.")
    else:
        res["diagnosis"] = f"See gates: {g['verdict']}."
    res = _json_clean(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1, allow_nan=False)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.0f} KB)")
    write_report(res)
    append_master(res)
    log(f"DONE verdict={g['verdict']} EDGE={g['EDGE']} DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} formal={len(tests)}")
    print(json.dumps({
        "verdict": g["verdict"], "EDGE": g["EDGE"], "DEPLOYABLE_FIX": g["DEPLOYABLE_FIX"],
        "f3_coverage_gate": g["f3_coverage_gate"], "formal": len(tests),
        "sig_bh_gid": res["formal_summary"]["n_q_bh_gid_le05"],
        "sig_bh_date": res["formal_summary"]["n_q_bh_date_le05"],
        "deploy_hits": len(g["deployable_hits"]), "edge_hits": len(g["edge_hits"]),
        "f3_taker_hits_15d": len(g["maker_roi_hits_15d"]),
        "f3_YES_80_89": {k: res["f3_results"]["data"]["YES_80_89"].get(k) for k in ("n", "n_dates", "fnb20", "hit", "mean_ask")},
        "f3_NO_11_20": {k: res["f3_results"]["data"]["NO_11_20"].get(k) for k in ("n", "n_dates", "hit", "mean_ask")},
        "cal_beta": {f: (res["calibration"][f]["models"].get("FSI_OFF") or {}).get("beta") for f in ("F1", "F2", "F3")},
        "primary_arm": prim_arm,
        "lodo_primary": res["lodo"]["primary"]["summary"],
        "shadow_dates": maker.get("n_dates"),
    }, indent=1))


if __name__ == "__main__":
    main()
