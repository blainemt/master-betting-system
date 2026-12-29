#!/usr/bin/env python3
"""FBQ-608: Cross-Sport Bankroll Growth Engine — Joint Multi-Sport Fractional-Kelly
& Exposure-Cap Optimization Under Empirical Slate Correlation.

Research only. Read-only derived parquet/JSON inputs; odds_hist.db (only if used) is
opened with ?mode=ro; maker sim uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py (reused through the FBQ-607 library import). No DB writes,
no live wiring, no bets/APIs/secrets, no git push. All new files stay under
research/freebuff_runs/.

Heavy compute (DuckDB joins, walk-forward fits, 2000-replicate clustered bootstrap,
960-cell policy grid) runs locally in Python + NumPy/SciPy/DuckDB; only compact
JSON/Markdown summaries are printed.

Panel builders, bootstrap primitives, multiplicity, frozen_evaluator and maker-sim
plumbing are reused from the already-verified FBQ-607 cross-sport script by dynamic
import (read-only; that file is never modified).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-608"
STEM = "fbq608_strat_cross_sport_log_wealth_portfolio_allocation"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq608_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
FBQ607 = HERE / "fbq607_exec_cross_sport_83c_one_cent_fee_cliff_no_vs_yes.py"

SEED = 6082026
B_BOOT = 2000
W0 = 10.0
TARGET_1K = 1000.0
TARGET_1M = 1_000_000.0
RUIN_LEVEL = 1.0
MIN_DATES_GATE = 15
MIN_LEGS_GATE = 23000

FS_NFL_PBP = HERE / "ext007_work/nfl_feat.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
ODDS_HIST = ROOT / "data/odds_hist.db"

# ---------------------------------------------------------------------------
# Reuse the FBQ-607 cross-sport panel/bootstrap library (read-only import)
# ---------------------------------------------------------------------------
_spec = importlib.util.spec_from_file_location("fbq607_lib", str(FBQ607))
fb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fb)
fb.STUDY = STUDY
fb.T0 = T0
fb.TESTS = []
fb.WORK = WORK
fb._SEED_CTR = [0]
TESTS = fb.TESTS
log = fb.log
TAKER = fb.TAKER
SPREAD_MAX = fb.SPREAD_MAX
NOV_EXCL = fb.NOV_EXCL
ALL_SPORTS = fb.ALL_SPORTS
FOLD_DEFS = fb.FOLD_DEFS
MIN_CELL_N = fb.MIN_CELL_N

NEW_FEATURES = {
    "NBA": ["t2735u_form_line_gap (f_mean - line)", "t2735u_form_z_line ((f_mean-line)/(f_sd+0.5))",
            "t2735u_usage_snap_gap (f_ewm5_usage - f_snap)", "t2735u_b2b_rest (f_b2b * rest<=1)",
            "t2735u_prior_miss_x_form (f_prior_miss * (f_mean-line))"],
    "NFL": ["t2735u_snap_gap (snap_pct_ewm5 - th_nfl_snap_mean10)",
            "t2735u_role_tgt_car (targets_ewm5 - carries_ewm5)",
            "t2735u_dud_x_snap (th_nfl_rec_dud50_12 * th_nfl_snap_mean10)",
            "t2735u_phys_trench_run (phys_nfl_phys_trench_run_mismatch)",
            "t2735u_role_flip10 (ta_nfl_role_flip_rate10)",
            "t2735u_pbp_tshare_ma5_prior / ays_ma5_prior / snap_ma5_prior / route_ma5_prior "
            "(nflverse fs_nfl_dataset 2020-2026, strict shift(1) rolling)",
            "t2735u_pbp_tshare_trend (ma5_prior - ma10_prior)"],
    "NHL": ["t2735u_toi_gap3 (toi_prior - toi_prior3)",
            "t2735u_ppshare_gap3 (pp_share_prior - pp_share_prior3)",
            "t2735u_rate_accel (point_rate60_prior - point_rate60_prior3)",
            "t2735u_b2b_toi (b2b * toi_prior)", "t2735u_pp_share_x_toi (pp_share_prior * toi_prior)"],
    "NCAAB": ["t2735u_implied_gap (f_implied - f_p_market)",
              "t2735u_tempo_gap (f_pred_tempo - f_pace)",
              "t2735u_b2b_rest (f_b2b * rest<=1)",
              "t2735u_close_ml_tot (f_close_ml/(f_close_tot+1))",
              "t2735u_abs_spread_tot (f_abs_spread/(f_close_tot+1))"],
    "F3_ex_ante": ["t2735u_line_gap (rolling mean_stat10/points_mean10/mean10 - line)",
                   "t2735u_form_z ((line - rolling mean)/(rolling sd + 0.5))",
                   "t2735u_rest_days / t2735u_b2b from ET box-score prior-game dates "
                   "(UTC->America/New_York slate_date, strictly prior games only)"],
}


# ---------------------------------------------------------------------------
# small formatting helpers (local, avoid re-implementing in fb)
# ---------------------------------------------------------------------------
def sanitize(o):
    return fb.sanitize(o)


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{100.0 * x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def next_seed():
    return fb.next_seed()


# ---------------------------------------------------------------------------
# Guardrail 1 support: is a historical (F1/F2) Kalshi mid baseline available?
# ---------------------------------------------------------------------------
def check_historical_kalshi_mid():
    out = dict(available=False, odds_hist_kalshi_rows=0, shadow_sim_date_min=None,
               shadow_sim_date_max=None, shadow_sim_dates=0, notes=[])
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        n = con.execute(
            "select count(*) from prop_lines where lower(book) like '%kalshi%'").fetchone()[0]
        books = [r[0] for r in con.execute("select distinct book from prop_lines").fetchall()]
        con.close()
        out["odds_hist_kalshi_rows"] = int(n)
        out["odds_hist_books"] = sorted(books)[:20]
    except Exception as e:
        out["notes"].append(f"odds_hist_ro:{e}")
    try:
        sh = pd.read_parquet(SHADOW_SIM, columns=["slate_date"])
        out["shadow_sim_date_min"] = str(sh["slate_date"].min())
        out["shadow_sim_date_max"] = str(sh["slate_date"].max())
        out["shadow_sim_dates"] = int(sh["slate_date"].nunique())
    except Exception as e:
        out["notes"].append(f"shadow_sim:{e}")
    early = out["shadow_sim_date_min"] is not None and str(out["shadow_sim_date_min"]) < "2025-07-01"
    out["available"] = bool(out["odds_hist_kalshi_rows"] > 0 and early)
    out["notes"].append(
        "A historical Kalshi mid baseline for F1/F2 (2023-24..2025-26) requires settled "
        "Kalshi bid/ask history covering those seasons. odds_hist.db holds only US sportsbook "
        "prices (no Kalshi book) and the only Kalshi quote cache (shadow_sim.parquet) starts "
        "in Dec-2026, so historical Kalshi mid is unavailable for F1/F2.")
    return out


# ---------------------------------------------------------------------------
# t2735u: additional creative causal candidate variables (historical panels)
# ---------------------------------------------------------------------------
def _num(s):
    return pd.to_numeric(s, errors="coerce")


def add_nba_creative(panel):
    L = panel["lines"]
    if not len(L):
        return panel
    L["t2735u_form_line_gap"] = _num(L.get("f_mean")) - _num(L.get("line"))
    sd = _num(L.get("f_sd")).clip(lower=0.05)
    L["t2735u_form_z_line"] = (_num(L.get("f_mean")) - _num(L.get("line"))) / (sd + 0.5)
    L["t2735u_usage_snap_gap"] = _num(L.get("f_ewm5_usage")) - _num(L.get("f_snap"))
    L["t2735u_b2b_rest"] = _num(L.get("f_b2b")) * (_num(L.get("f_rest_days")) <= 1).astype(float)
    L["t2735u_prior_miss_x_form"] = _num(L.get("f_prior_miss")) * L["t2735u_form_line_gap"]
    panel["feat_creative"] = list(panel.get("feat_creative") or []) + [
        "t2735u_form_line_gap", "t2735u_form_z_line", "t2735u_usage_snap_gap",
        "t2735u_b2b_rest", "t2735u_prior_miss_x_form"]
    return panel


def add_nhl_creative(panel):
    L = panel["lines"]
    if not len(L):
        return panel
    L["t2735u_toi_gap3"] = _num(L.get("toi_prior")) - _num(L.get("toi_prior3"))
    L["t2735u_ppshare_gap3"] = _num(L.get("pp_share_prior")) - _num(L.get("pp_share_prior3"))
    L["t2735u_rate_accel"] = (_num(L.get("point_rate60_prior")) -
                              _num(L.get("point_rate60_prior3")))
    L["t2735u_b2b_toi"] = _num(L.get("b2b")) * _num(L.get("toi_prior"))
    L["t2735u_pp_share_x_toi"] = _num(L.get("pp_share_prior")) * _num(L.get("toi_prior"))
    panel["feat_creative"] = list(panel.get("feat_creative") or []) + [
        "t2735u_toi_gap3", "t2735u_ppshare_gap3", "t2735u_rate_accel",
        "t2735u_b2b_toi", "t2735u_pp_share_x_toi"]
    return panel


def add_nfl_pbp_creative(panel):
    """Merge extra book columns + strict prior-only nflverse rolling features."""
    L = panel["lines"]
    if not len(L):
        return panel
    NFL_CLEAN = fb.NFL_CLEAN
    extra_cols = ["gid", "date", "player", "market", "line", "source", "pid",
                  "phys_nfl_phys_trench_run_mismatch", "ta_nfl_role_flip_rate10",
                  "ta_nfl_snap_std5", "tb_nfl_p_adot_prior", "th_nfl_l3_snap_min",
                  "th_nfl_team_pace_prior6"]
    try:
        exist = pd.read_parquet(NFL_CLEAN).columns.tolist()
        ex = pd.read_parquet(NFL_CLEAN, columns=[c for c in extra_cols if c in exist])
        ex = ex[ex["source"] == "book_2023_2025"].copy()
        ex["date"] = ex["date"].astype(str).str[:10]
        ex["line_id"] = (ex["gid"].astype(str) + "|" + ex["date"] + "|" +
                         ex["player"].astype(str) + "|" + ex["market"].astype(str) + "|" +
                         ex["line"].astype(str))
        keep = ["line_id"] + [c for c in extra_cols
                              if c not in ("gid", "date", "player", "market", "line", "source")
                              and c in ex.columns]
        ex = ex.drop_duplicates("line_id")[keep]
        L = L.merge(ex, on="line_id", how="left")
    except Exception as e:
        log(f"  nfl extra book cols merge failed: {e}")
    # nflverse 2020-2026 player features, strictly prior-game rolling
    try:
        pbp = pd.read_parquet(FS_NFL_PBP)
        names = pbp.columns.tolist()
        src_map = [("base_target_share_last", "tshare"),
                   ("base_air_yards_share_last", "ays"),
                   ("base_snap_pct_last", "snap"),
                   ("base_route_proxy_last", "route")]
        if "date_et" not in names or "pid" not in names:
            raise ValueError(f"nfl_feat missing key cols; have={names[:6]}")
        pbp = pbp[["gid", "pid", "date_et"] + [c for c, _ in src_map if c in names]].copy()
        pbp["date"] = pd.to_datetime(pbp["date_et"], errors="coerce")
        pbp = pbp.dropna(subset=["pid", "date"]).sort_values(["pid", "date"]).reset_index(drop=True)
        g = pbp.groupby("pid", sort=False)
        for src, tag in src_map:
            if src not in pbp.columns:
                continue
            prev = g[src].shift(1)
            pbp[f"t2735u_pbp_{tag}_ma5_prior"] = (prev.groupby(pbp["pid"])
                                                  .transform(lambda x: x.rolling(5, min_periods=2).mean()))
            pbp[f"t2735u_pbp_{tag}_ma10_prior"] = (prev.groupby(pbp["pid"])
                                                   .transform(lambda x: x.rolling(10, min_periods=3).mean()))
        pbp["t2735u_pbp_tshare_trend"] = (pbp["t2735u_pbp_tshare_ma5_prior"] -
                                          pbp["t2735u_pbp_tshare_ma10_prior"])
        pbp["key"] = pbp["gid"].astype(str) + "|" + pbp["pid"].astype(str)
        pbp = pbp.drop_duplicates("key")
        if "pid" in L.columns and L["pid"].notna().any():
            L["key"] = L["gid"].astype(str) + "|" + L["pid"].astype(str)
            feat_cols = [c for c in pbp.columns if c.startswith("t2735u_pbp_")]
            L = L.merge(pbp[["key"] + feat_cols], on="key", how="left").drop(
                columns=["key"], errors="ignore")
            n_hit = int(L[feat_cols].notna().any(axis=1).sum()) if feat_cols else 0
            log(f"  nfl pbp creative merged: rows={len(L):,} with_pbp_feat={n_hit:,}")
        else:
            log("  nfl pid unavailable; skipping nflverse pbp merge")
    except Exception as e:
        log(f"  nfl pbp creative merge failed: {e}")
    panel["lines"] = L
    panel["feat_creative"] = list(panel.get("feat_creative") or []) + [
        "t2735u_snap_gap", "t2735u_role_tgt_car", "t2735u_dud_x_snap",
        "phys_nfl_phys_trench_run_mismatch", "ta_nfl_role_flip_rate10",
        "t2735u_pbp_tshare_ma5_prior", "t2735u_pbp_ays_ma5_prior",
        "t2735u_pbp_snap_ma5_prior", "t2735u_pbp_route_ma5_prior",
        "t2735u_pbp_tshare_trend"]
    return panel


def add_nfl_book_creative(panel):
    L = panel["lines"]
    if not len(L):
        return panel
    L["t2735u_snap_gap"] = _num(L.get("snap_pct_ewm5")) - _num(L.get("th_nfl_snap_mean10"))
    L["t2735u_role_tgt_car"] = _num(L.get("targets_ewm5")) - _num(L.get("carries_ewm5"))
    L["t2735u_dud_x_snap"] = (_num(L.get("th_nfl_rec_dud50_12")) *
                              _num(L.get("th_nfl_snap_mean10")))
    return panel


def add_ncaab_creative(panel):
    L = panel["lines"]
    if not len(L):
        return panel
    L["t2735u_implied_gap"] = _num(L.get("f_implied")) - _num(L.get("f_p_market"))
    L["t2735u_tempo_gap"] = _num(L.get("f_pred_tempo")) - _num(L.get("f_pace"))
    L["t2735u_b2b_rest"] = _num(L.get("f_b2b")) * (_num(L.get("f_rest_days")) <= 1).astype(float)
    tot = _num(L.get("f_close_tot"))
    L["t2735u_close_ml_tot"] = _num(L.get("f_close_ml")) / (tot + 1.0)
    L["t2735u_abs_spread_tot"] = _num(L.get("f_abs_spread")) / (tot + 1.0)
    panel["feat_creative"] = list(panel.get("feat_creative") or []) + [
        "t2735u_implied_gap", "t2735u_tempo_gap", "t2735u_b2b_rest",
        "t2735u_close_ml_tot", "t2735u_abs_spread_tot"]
    return panel


def prep_ncaab_for_fit(panel):
    """Turn the NCAAB side-level real-vig panel into line-level + side-level frames
    so the residual-logit walk-forward branch (base vs creative features) can run."""
    s = panel["sides"].copy()
    s["line_id"] = (s["gid"].astype(str) + "|" + s["date"].astype(str) + "|" +
                    s["entity"].astype(str) + "|" + s["market"].astype(str) + "|" +
                    s["line"].astype(str))
    s["sd"] = s["date"].astype(str).str[:10]
    yes = s[s["side"].astype(str).str.upper() == "YES"].drop_duplicates("line_id", keep="last")
    no = s[s["side"].astype(str).str.upper() == "NO"].drop_duplicates("line_id", keep="last")
    base = yes.drop(columns=["ask", "fair", "y", "hit"], errors="ignore")
    ny = yes[["line_id", "ask", "fair", "y"]].rename(
        columns={"ask": "ask_yes", "fair": "fair_yes", "y": "y_yes"})
    nn = no[["line_id", "ask", "fair"]].rename(
        columns={"ask": "ask_no", "fair": "fair_no"})
    lines = base.merge(ny, on="line_id", how="inner").merge(nn, on="line_id", how="left")
    lines = lines[lines["ask_no"].notna()].copy()
    panel["lines"] = lines
    panel["served"] = False
    panel["feat_base"] = ["f_p_market", "f_abs_spread", "f_rest_days", "f_b2b", "f_pace"]
    add_ncaab_creative(panel)
    panel["feat_base"] = ["f_p_market", "f_abs_spread", "f_rest_days", "f_b2b", "f_pace",
                          "f_close_ml", "f_close_tot", "f_min_games"]
    return panel


# ---------------------------------------------------------------------------
# Empirical cross-game / cross-sport slate covariance (leak-free: F1/F2 era)
# ---------------------------------------------------------------------------
def _line_frame_from_panel(panel, sport):
    """One row per betting line (YES side only) with (sd, sport, gid, p, y)."""
    if sport == "NCAAB":
        s = panel["sides"]
        if "side" in s.columns:
            s = s[s["side"].astype(str).str.upper() == "YES"].copy()
        s["line_id"] = (s["gid"].astype(str) + "|" + s["date"].astype(str) + "|" +
                        s["entity"].astype(str) + "|" + s["market"].astype(str) + "|" +
                        s["line"].astype(str))
        s = s.drop_duplicates("line_id", keep="last")
        d = pd.DataFrame(dict(
            sd=s["date"].astype(str).str[:10], sport=sport,
            gid=s["gid"].astype(str), p=_num(s["fair"]), y=_num(s["y"])))
    else:
        L = panel["lines"]
        d = pd.DataFrame(dict(
            sd=L["date"].astype(str).str[:10], sport=sport,
            gid=L["gid"].astype(str), p=_num(L["fair_yes"]), y=_num(L["y_yes"])))
    d = d[np.isfinite(d["p"]) & np.isfinite(d["y"])].copy()
    d = d[~d["sd"].str[5:10].isin(list(NOV_EXCL))]
    d = d[(d["p"] > 0.01) & (d["p"] < 0.99)]
    return d.reset_index(drop=True)


def slate_covariance(df, label="hist"):
    """Leg-level variance inflation + game-level within/cross-sport correlation."""
    out = dict(label=label, n_legs=int(len(df)), n_dates=int(df["sd"].nunique()),
               n_games=int(df["gid"].nunique()),
               by_sport={str(k): int(v) for k, v in df.groupby("sport").size().items()})
    if len(df) < 500 or df["sd"].nunique() < 10:
        out["error"] = "insufficient_rows"
        return out
    d = df.copy()
    d["resid"] = d["y"] - d["p"]
    d["vin"] = d["p"] * (1.0 - d["p"])
    per_date = d.groupby("sd").agg(total=("resid", "sum"), indep=("vin", "sum"),
                                   n=("resid", "size"))
    # variance inflation (date-level common risk vs independent Bernoulli risk)
    var_total = float(per_date["total"].var(ddof=1))
    mean_indep = float(per_date["indep"].mean())
    n_mean = float(per_date["n"].mean())
    kappa = var_total / mean_indep if mean_indep > 0 else np.nan
    rho_eff = (kappa - 1.0) / max(n_mean - 1.0, 1.0) if np.isfinite(kappa) else np.nan
    # centered variant (removes date-level bias drift, isolates co-movement)
    tc = per_date["total"] - per_date["total"].mean()
    kappa_centered = float(tc.var(ddof=1)) / mean_indep if mean_indep > 0 else np.nan
    rho_eff_centered = (kappa_centered - 1.0) / max(n_mean - 1.0, 1.0) \
        if np.isfinite(kappa_centered) else np.nan
    out.update(dict(kappa_leg=kappa, rho_eff_leg=rho_eff,
                    kappa_leg_centered=kappa_centered, rho_eff_leg_centered=rho_eff_centered,
                    mean_legs_per_date=n_mean,
                    mean_indep_var_per_date=mean_indep,
                    mean_total_pnl_per_date=float(per_date["total"].mean())))
    # game-level: per (date, sport, game) mean residual
    g = d.groupby(["sd", "sport", "gid"], as_index=False).agg(r=("resid", "mean"),
                                                              k=("resid", "size"))
    # within-sport cross-game correlation (centered within date)
    within = {}
    for sp, sub in g.groupby("sport"):
        nums, dens, n_pairs = [], [], 0
        for _, ssub in sub.groupby("sd"):
            v = ssub["r"].to_numpy(float)
            if len(v) < 3:
                continue
            v = v - v.mean()
            M = len(v) * (len(v) - 1) / 2.0
            P = ((v.sum() ** 2) - (v ** 2).sum()) / 2.0
            nums.append(P / M)
            dens.append(float((v ** 2).mean()))
            n_pairs += int(M)
        if nums and np.mean(dens) > 1e-12:
            within[sp] = float(np.mean(nums) / np.mean(dens))
    out["rho_within_by_sport"] = {k: round(v, 6) for k, v in within.items()}
    out["rho_within_pooled"] = float(np.mean(list(within.values()))) if within else None
    # cross-sport correlation of daily sport-level game-mean P&L
    s = g.groupby(["sd", "sport"], as_index=False)["r"].sum()
    piv = s.pivot(index="sd", columns="sport", values="r")
    corr = piv.corr(min_periods=8)
    out["cross_sport_corr"] = {f"{a}|{b}": round(float(corr.loc[a, b]), 6)
                               for a in corr.index for b in corr.columns
                               if a < b and np.isfinite(corr.loc[a, b])}
    off = [corr.loc[a, b] for a in corr.index for b in corr.columns
           if a < b and np.isfinite(corr.loc[a, b])]
    out["rho_cross_pooled"] = float(np.mean(off)) if off else None
    out["n_sport_dates"] = int(piv.dropna().shape[0])
    # composite rho used for the correlation haircut on a mixed slate
    rw = out.get("rho_within_pooled")
    rc = out.get("rho_cross_pooled")
    comp = []
    if rw is not None and np.isfinite(rw):
        comp.append(rw)
    if rc is not None and np.isfinite(rc):
        comp.append(rc)
    rho_bar = float(np.mean(comp)) if comp else 0.0
    out["rho_bar"] = float(np.clip(rho_bar, -0.05, 0.50))
    out["n_eff_at_20"] = 20.0 / (1.0 + 19.0 * max(out["rho_bar"], 0.0))
    out["note"] = ("leg-level kappa = Var_d(sum_legs (y-p)) / mean_d(sum_legs p(1-p)); "
                   "rho_eff = (kappa-1)/(n_mean-1). within/cross-sport rhos are game-level "
                   "mean-residual correlations on shared ET dates. Estimates use strictly "
                   "pre-F3 (F1/F2-era) book panels for the haircut and are re-estimated on "
                   "F3 only as a descriptive forward check.")
    return out


# ---------------------------------------------------------------------------
# F3 ex-ante creative features (box-derived rest/B2B + line-vs-form)
# ---------------------------------------------------------------------------
def _rest_b2b_frame(date_col, key_col):
    df = pd.DataFrame({"d": date_col.astype(str), "k": key_col.astype(str)}).drop_duplicates()
    df = df.sort_values(["k", "d"]).reset_index(drop=True)
    df["prev"] = df.groupby("k")["d"].shift(1)
    df["rest"] = (pd.to_datetime(df["d"], errors="coerce") -
                  pd.to_datetime(df["prev"], errors="coerce")).dt.days
    df["b2b"] = (df["rest"] <= 1).astype(float)
    return df


def add_f3_creative(f3_long, nba_box, nhl_box, nfl_f3_long):
    df = f3_long
    # NFL player rest from the derived ladder panel
    if nfl_f3_long is not None and len(nfl_f3_long) and "player_rest_days" in nfl_f3_long.columns:
        m = nfl_f3_long[["ticker", "player_rest_days"]].drop_duplicates("ticker")
        df = df.merge(m, on="ticker", how="left")
    else:
        df["player_rest_days"] = np.nan
    df["t2735u_rest_days"] = pd.to_numeric(df.get("player_rest_days"), errors="coerce")
    df["t2735u_b2b"] = np.where(df["t2735u_rest_days"].notna(),
                                (df["t2735u_rest_days"] <= 1).astype(float), np.nan)
    # NBA box rest/B2B (ET slate_date, strictly prior games only)
    if nba_box is not None and len(nba_box):
        rb = _rest_b2b_frame(nba_box["date"], nba_box["nk"])
        rb = rb.rename(columns={"d": "sd", "k": "nk", "rest": "nba_rest", "b2b": "nba_b2b"})
        m = df["sport"] == "NBA"
        sub = df.loc[m, ["sd", "nk"]].merge(rb[["sd", "nk", "nba_rest", "nba_b2b"]],
                                            on=["sd", "nk"], how="left")
        df.loc[m, "t2735u_rest_days"] = sub["nba_rest"].to_numpy(float)
        df.loc[m, "t2735u_b2b"] = sub["nba_b2b"].to_numpy(float)
    # NHL box rest/B2B
    if nhl_box is not None and len(nhl_box):
        nhl_box = nhl_box.copy()
        nhl_box["nkey"] = nhl_box["key"].astype(str)
        rb = _rest_b2b_frame(nhl_box["date"], nhl_box["nkey"])
        rb = rb.rename(columns={"d": "sd", "k": "nk", "rest": "nhl_rest", "b2b": "nhl_b2b"})
        m = df["sport"] == "NHL"
        keys = df.loc[m, "player"].map(fb.nhl_key).astype(str)
        tmp = pd.DataFrame({"sd": df.loc[m, "sd"].astype(str).to_numpy(), "nk": keys.to_numpy()})
        sub = tmp.merge(rb[["sd", "nk", "nhl_rest", "nhl_b2b"]], on=["sd", "nk"], how="left")
        df.loc[m, "t2735u_rest_days"] = sub["nhl_rest"].to_numpy(float)
        df.loc[m, "t2735u_b2b"] = sub["nhl_b2b"].to_numpy(float)
    # line vs rolling form
    gap = np.full(len(df), np.nan)
    m = df["sport"] == "NBA"
    if "mean_stat10" in df.columns:
        gap[m.to_numpy()] = (_num(df.loc[m, "mean_stat10"]) - _num(df.loc[m, "line"])).to_numpy(float)
    m = df["sport"] == "NHL"
    if "points_mean10" in df.columns:
        gap[m.to_numpy()] = (_num(df.loc[m, "points_mean10"]) - _num(df.loc[m, "line"])).to_numpy(float)
    m = df["sport"] == "NFL"
    if "mean10" in df.columns:
        gap[m.to_numpy()] = (_num(df.loc[m, "mean10"]) - _num(df.loc[m, "line"])).to_numpy(float)
    df["t2735u_line_gap"] = gap
    z = np.full(len(df), np.nan)
    m = df["sport"] == "NBA"
    if "sd_stat10" in df.columns:
        z[m.to_numpy()] = ((_num(df.loc[m, "line"]) - _num(df.loc[m, "mean_stat10"])) /
                           (_num(df.loc[m, "sd_stat10"]).clip(lower=0.05) + 0.5)).to_numpy(float)
    m = df["sport"] == "NHL"
    if "points_mean10" in df.columns:
        sdcol = "points_sd10" if "points_sd10" in df.columns else None
        if sdcol:
            z[m.to_numpy()] = ((_num(df.loc[m, "line"]) - _num(df.loc[m, "points_mean10"])) /
                               (_num(df.loc[m, sdcol]).clip(lower=0.05) + 0.5)).to_numpy(float)
    m = df["sport"] == "NFL"
    if "sd10" in df.columns:
        z[m.to_numpy()] = ((_num(df.loc[m, "line"]) - _num(df.loc[m, "mean10"])) /
                           (_num(df.loc[m, "sd10"]).clip(lower=0.05) + 0.5)).to_numpy(float)
    df["t2735u_form_z"] = z
    return df


# ---------------------------------------------------------------------------
# Cross-sport bankroll growth engine
# ---------------------------------------------------------------------------
def policy_id(p):
    if p["mode"] == "flat":
        return (f"FLAT_{int(round(100 * p['flat']))}pct_{p['mix']}_slate{p['cap_slate']}"
                f"_ml{p['max_legs']}")
    return (f"K_lam{p['lam']}_cb{p['cap_bet']}_cs{p['cap_slate']}_"
            f"{p['mix']}_hc{int(p['haircut'])}_ml{p['max_legs']}")


def make_grid():
    grid = []
    for cap_bet in [0.02, 0.05, 0.10, 0.25, 1.00]:
        for cap_slate in [0.10, 0.25, 0.50, 1.00]:
            for lam in [0.10, 0.25, 0.50, 1.00]:
                for mix in ["singles", "rollover", "mixed"]:
                    for hc in [False, True]:
                        for ml in [10, 40]:
                            grid.append(dict(mode="kelly", p_source="model", lam=lam,
                                             cap_bet=cap_bet, cap_slate=cap_slate,
                                             mix=mix, haircut=hc, max_legs=ml))
    return grid


def reference_candidates():
    """Pre-specified (structurally motivated, NOT outcome-selected) candidate cells."""
    ref = dict(mode="kelly", p_source="model", lam=0.25, cap_bet=0.10, cap_slate=0.50,
               mix="singles", haircut=False, max_legs=40)
    cands = []
    for mix in ["singles", "rollover", "mixed"]:
        for hc in [False, True]:
            p = dict(ref); p["mix"] = mix; p["haircut"] = hc
            cands.append(p)
    for over in [dict(cap_bet=0.02), dict(cap_bet=0.25), dict(cap_slate=0.10),
                 dict(lam=1.00), dict(cap_slate=1.00, max_legs=100000)]:
        p = dict(ref); p.update(over); cands.append(p)
    bases = [
        dict(mode="flat", p_source="mid", flat=0.02, lam=0.0, cap_bet=0.02,
             cap_slate=0.50, mix="singles", haircut=False, max_legs=40, baseline=True,
             name="B_FLAT_MKT_2PCT"),
        dict(mode="kelly", p_source="mid", lam=0.50, cap_bet=0.10, cap_slate=0.50,
             mix="singles", haircut=False, max_legs=40, baseline=True,
             name="B_KELLY_MKT_MID"),
        dict(mode="kelly", p_source="model", lam=1.00, cap_bet=1.00, cap_slate=1.00,
             mix="singles", haircut=False, max_legs=100000, baseline=True,
             name="B_FULLKELLY_UNCAPPED"),
    ]
    return cands, bases


def build_engine_frame(f3_long, p_source="model"):
    pc = "model_p_side" if p_source == "model" else "mid_side"
    d = f3_long.copy()
    for c in ("ask", "mid_side", "y", pc, "fee_taker"):
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d[pc].notna() & d["mid_side"].notna() & d["y"].notna() & d["ask"].notna()].copy()
    d["c"] = d["ask"] + d["fee_taker"]
    d = d[(d["c"] > 0.005) & (d["c"] < 0.999) & (d["ask"] > 0) & (d["ask"] < 1)].copy()
    d["p"] = d[pc].astype(float)
    d["sd"] = d["sd"].astype(str)
    d = d[~d["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    # flat-baseline pick: market-favoured side (higher mid) per ticker
    d = d.sort_values(["ticker", "side"])
    best = d.groupby("ticker")["mid_side"].transform("max")
    d["_flat_pick"] = (d["mid_side"] >= best - 1e-12)
    d = d.reset_index(drop=True)
    return d


def prepare_dates(d):
    dates = sorted(d["sd"].unique().tolist())
    Lmap = {}
    for dt in dates:
        sub = d[d["sd"] == dt]
        Lmap[dt] = dict(
            p=sub["p"].to_numpy(float), c=sub["c"].to_numpy(float),
            y=sub["y"].to_numpy(float), gid=sub["gid"].astype(str).to_numpy(),
            sport=sub["sport"].astype(str).to_numpy(),
            ticker=sub["ticker"].astype(str).to_numpy(),
            side=sub["side"].astype(str).to_numpy(),
            ask=sub["ask"].to_numpy(float),
            flat=sub["_flat_pick"].to_numpy(bool),
            line_id=(sub["ticker"].astype(str) + "|" + sub["side"].astype(str)).to_numpy(),
        )
    return dates, Lmap


def date_phi_fixed(L, pol, rho):
    """Correct implementation of the sizing rule (kept separate for clarity)."""
    p, c = L["p"], L["c"]
    denom = np.maximum(1.0 - c, 1e-6)
    kelly = (p - c) / denom
    if pol["mode"] == "flat":
        phi = np.where(L["flat"], float(pol["flat"]), 0.0)
    else:
        phi = np.where(kelly > 0, float(pol["lam"]) * kelly, 0.0)
        phi = np.minimum(phi, float(pol["cap_bet"]))
    n_act = int((phi > 0).sum())
    if n_act == 0:
        return phi
    if pol.get("haircut") and n_act > 1:
        phi = phi / (1.0 + (n_act - 1) * max(rho, -0.05))
    if pol["mix"] == "rollover":
        i = int(np.argmax(phi))
        m = np.zeros_like(phi)
        m[i] = phi[i]
        phi = m
    elif pol["mix"] == "mixed":
        i = int(np.argmax(phi))
        budget = float(pol["cap_slate"])
        top = min(float(phi[i]), 0.5 * budget)
        rest = phi.copy()
        rest[i] = 0.0
        s = rest.sum()
        if s > 0.5 * budget:
            rest = rest * (0.5 * budget / s)
        phi = rest
        phi[i] = top
    ml = int(pol.get("max_legs", 10 ** 6))
    if int((phi > 0).sum()) > ml:
        idx = np.argsort(-phi)[:ml]
        m = np.zeros_like(phi)
        m[idx] = phi[idx]
        phi = m
    s = float(phi.sum())
    if s > float(pol["cap_slate"]) + 1e-12:
        phi = phi * (float(pol["cap_slate"]) / s)
    return phi


def precompute_phis(dates, Lmap, pol, rho):
    return {dt: date_phi_fixed(Lmap[dt], pol, rho) for dt in dates}


def run_path(dates, Lmap, phis, w0=W0, keep_records=True):
    W = float(w0)
    peak = W
    maxdd = 0.0
    path = np.empty(len(dates) + 1, dtype=float)
    path[0] = W
    profits, costs, gids, sdates, tkrs, sports, asks, ys = [], [], [], [], [], [], [], []
    n_bets = 0
    stalled_from = None
    for i, dt in enumerate(dates):
        if W <= 0:
            if stalled_from is None:
                stalled_from = i
            path[i + 1] = W
            continue
        L = Lmap[dt]
        phi = phis[dt]
        n = np.floor(W * phi / L["c"] + 1e-9)
        m = n > 0
        if m.any():
            nm = n[m]
            cost = float((nm * L["c"][m]).sum())
            pnl = float((nm * (L["y"][m] - L["c"][m])).sum())
            W = W + pnl
            n_bets += int(m.sum())
            if keep_records:
                profits.extend((nm * (L["y"][m] - L["c"][m])).tolist())
                costs.extend((nm * L["c"][m]).tolist())
                gids.extend(L["gid"][m].tolist())
                sdates.extend([dt] * int(m.sum()))
                tkrs.extend(L["ticker"][m].tolist())
                sports.extend(L["sport"][m].tolist())
                asks.extend(L["ask"][m].tolist())
                ys.extend(L["y"][m].tolist())
        if W < 0:
            W = 0.0
        if W > peak:
            peak = W
        if peak > 0:
            maxdd = max(maxdd, (peak - W) / peak)
        path[i + 1] = W
    rec = None
    if keep_records:
        rec = pd.DataFrame(dict(profit=profits, cost=costs, gid=gids, date=sdates,
                                ticker=tkrs, sport=sports, ask=asks, y=ys))
    return dict(path=path, terminal=float(path[-1]), max_path=float(path.max()),
                min_path=float(path.min()), log_w=float(np.log(max(path[-1], 1e-12) / w0)),
                per_date_g=float(np.log(max(path[-1], 1e-12) / w0) / max(len(dates), 1)),
                max_dd=float(maxdd), n_bets=int(n_bets),
                reach_1k=bool(path.max() >= TARGET_1K),
                reach_1m=bool(path.max() >= TARGET_1M),
                ruin=bool(path[-1] < RUIN_LEVEL or path.min() <= 0.0),
                stalled=bool(stalled_from is not None), rec=rec)


def bootstrap_paths(dates, Lmap, pols, B=B_BOOT, w0=W0, seed=SEED):
    """Date-clustered (B=2000) bootstrap of compounding paths for a set of policies,
    sharing the same resample indices so policy contrasts are paired."""
    rng = np.random.default_rng(seed)
    D = len(dates)
    idx = rng.integers(0, D, size=(B, D))
    idx.sort(axis=1)
    date_arr = np.asarray(dates, dtype=object)
    phis = {k: precompute_phis(dates, Lmap, p, p.get("_rho", 0.0)) for k, p in pols.items()}
    keys = list(pols.keys())
    out = {k: dict(log_w=np.empty(B), max_path=np.empty(B), terminal=np.empty(B),
                   ruin=np.zeros(B, dtype=bool)) for k in keys}
    Ls = [Lmap[dt] for dt in dates]
    Ph = {k: [phis[k][dt] for dt in dates] for k in keys}
    for b in range(B):
        seq = idx[b]
        Ws = {k: float(w0) for k in keys}
        mx = {k: float(w0) for k in keys}
        for j in seq:
            L = Ls[j]
            c = L["c"]
            ymc = L["y"] - c
            for k in keys:
                W = Ws[k]
                if W <= 0:
                    continue
                phi = Ph[k][j]
                n = np.floor(W * phi / c + 1e-9)
                W = W + float(n.dot(ymc))
                if W < 0:
                    W = 0.0
                Ws[k] = W
                if W > mx[k]:
                    mx[k] = W
        for k in keys:
            out[k]["terminal"][b] = Ws[k]
            out[k]["max_path"][b] = mx[k]
            out[k]["log_w"][b] = math.log(max(Ws[k], 1e-12) / w0)
            out[k]["ruin"][b] = bool(Ws[k] < RUIN_LEVEL)
    return out


def boot_ci(draws, observed, direction="pos"):
    draws = np.asarray(draws, float)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, p_neg=1.0, n_draws=0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_pos = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_neg = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    return dict(ci=[float(lo), float(hi)], p_two=float(min(1.0, 2 * min(p_pos, p_neg))),
                p_pos=p_pos, p_neg=p_neg, n_draws=int(len(draws)),
                observed=float(observed) if observed is not None else None)


def add_growth_test(pid, kind_label, observed, draws, cluster_note, extra=None):
    st = boot_ci(draws, observed)
    rec = dict(id=f"GROWTH|{pid}|{kind_label}", part="F3", kind="growth",
               family="f3_growth", fold="F3", model=pid, metric="log_terminal_wealth",
               band="all", baseline=kind_label, cluster="ET_date_bootstrap",
               n=int(np.sum(np.isfinite(draws))), delta=float(observed),
               ci=st["ci"], p_value=st["p_two"], p_pos=st["p_pos"],
               n_clusters=st["n_draws"], status="ok", note=cluster_note)
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


def add_weighted_roi_test(pid, rec_df, part="F3", family="f3_policy_roi", sport="ALL",
                          side="mixed", min_dates=MIN_DATES_GATE):
    if rec_df is None or len(rec_df) < MIN_CELL_N:
        return None
    rec_df = rec_df.copy()
    if "date" not in rec_df.columns and "sd" in rec_df.columns:
        rec_df["date"] = rec_df["sd"].astype(str)
    if "date" not in rec_df.columns or "gid" not in rec_df.columns:
        return None
    ask = rec_df["ask"].to_numpy(float)
    y = rec_df["y"].to_numpy(float)
    n = rec_df.get("n", pd.Series(np.ones(len(rec_df)), index=rec_df.index)).to_numpy(float)
    fee = fb.kalshi_fee(ask, TAKER)
    profit = n * (y - ask - fee)
    cost = n * (ask + fee)
    if cost.sum() <= 0:
        return None
    roi = float(profit.sum() / cost.sum())
    out = {}
    for cl in ("gid", "date"):
        if cl not in rec_df.columns:
            continue
        br = fb.boot_roi(profit, cost, rec_df[cl].astype(str).to_numpy(), seed=next_seed())
        out[cl] = br
        rec = dict(id=f"ROI|{family}|{part}|{pid}|{cl}", part=part, kind="roi",
                   family=family, fold="F3", sport=sport, arm=pid, side=side, cluster=cl,
                   n=int(len(rec_df)), n_games=int(rec_df["gid"].nunique()),
                   n_dates=int(rec_df["date"].nunique()),
                   avg_ask=float(np.average(ask, weights=np.maximum(cost, 1e-9))),
                   avg_fee=float(np.average(fee, weights=np.maximum(cost, 1e-9))),
                   hit_rate=float(np.average(y, weights=np.maximum(cost, 1e-9))),
                   roi=roi, ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec)
    return dict(pid=pid, roi=roi, n=int(len(rec_df)),
                n_dates=int(rec_df["date"].nunique()), ci_gid=out.get("gid", {}).get("ci"),
                ci_date=out.get("date", {}).get("ci"),
                p_gid=out.get("gid", {}).get("p_two"),
                p_date=out.get("date", {}).get("p_two"))


# ---------------------------------------------------------------------------
# F3 selection arms from the new ex-ante features
# ---------------------------------------------------------------------------
def run_f3_feature_arms(f3_long):
    rows = []
    base = f3_long.copy()
    # engine-consistent cost: real Kalshi ask + exact ceil taker fee (NOT the
    # mid-based `c` carried by combine_f3_panels)
    ask = pd.to_numeric(base["ask"], errors="coerce")
    if "fee_taker" in base.columns:
        fee = pd.to_numeric(base["fee_taker"], errors="coerce")
    else:
        fee = pd.Series(fb.kalshi_fee(ask.to_numpy(float), TAKER), index=base.index)
    base["c"] = ask + fee
    base["kelly_edge"] = ((pd.to_numeric(base["model_p_side"], errors="coerce") - base["c"]) /
                          np.maximum(1.0 - base["c"], 1e-6))
    base["positive_edge"] = base["kelly_edge"] > 0
    arms = {
        "A_model_edge_pos": base["positive_edge"].fillna(False),
        "A_edge_and_linegap": base["positive_edge"].fillna(False) &
                               (pd.to_numeric(base["t2735u_line_gap"], errors="coerce") > 0),
        "A_edge_and_rest_ok": base["positive_edge"].fillna(False) &
                              (pd.to_numeric(base["t2735u_rest_days"], errors="coerce") >= 2),
        "A_edge_and_no_b2b": base["positive_edge"].fillna(False) &
                             (pd.to_numeric(base["t2735u_b2b"], errors="coerce") == 0),
        "A_edge_and_form_z_neg": base["positive_edge"].fillna(False) &
                                 (pd.to_numeric(base["t2735u_form_z"], errors="coerce") < 0),
    }
    for name, mask in arms.items():
        sub = base[mask.fillna(False)].copy()
        row = dict(arm=name, n=int(len(sub)), n_dates=int(sub["sd"].nunique()),
                   n_games=int(sub["gid"].nunique()),
                   n_by_sport={str(k): int(v) for k, v in sub.groupby("sport").size().items()})
        if len(sub) >= MIN_CELL_N:
            pr = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float) - \
                pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float) - \
                fb.kalshi_fee(pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float), TAKER)
            co = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float) + \
                fb.kalshi_fee(pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float), TAKER)
            row["roi"] = float(pr.sum() / co.sum()) if co.sum() > 0 else None
            row["hit_rate"] = float(pd.to_numeric(sub["y"], errors="coerce").mean())
            row["avg_ask"] = float(pd.to_numeric(sub["ask"], errors="coerce").mean())
            out = add_weighted_roi_test(name, sub, family="f3_arm_roi", side="mixed")
            if out:
                row.update({f"ci_{k}": v for k, v in out.items() if k.startswith("ci_")})
                row["p_gid"] = out.get("p_gid"); row["p_date"] = out.get("p_date")
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Multiplicity / gates
# ---------------------------------------------------------------------------
def finalize_tests():
    mult = fb.finalize_multiplicity()
    for t in TESTS:
        kind = t.get("kind")
        ci = t.get("ci") or [None, None]
        if kind == "growth":
            ok = (t.get("delta") is not None and t["delta"] > 0 and
                  ci[0] is not None and ci[0] > 0)
            t["dir_pass_bh"] = bool(ok and t.get("bh_pass"))
            t["dir_pass_holm"] = bool(ok and t.get("holm_pass"))
        elif kind == "maker":
            ok = (t.get("roi") is not None and t["roi"] > 0 and
                  ci[0] is not None and ci[0] > 0)
            t["dir_pass_bh"] = bool(ok and t.get("bh_pass"))
            t["dir_pass_holm"] = bool(ok and t.get("holm_pass"))
    with_p = sum(1 for t in TESTS if t.get("p_value") is not None and
                 np.isfinite(t.get("p_value", np.nan)))
    mult = dict(mult)
    mult["n_tests"] = int(len(TESTS))
    mult["n_with_p"] = int(with_p)
    mult["n_bh_0_05"] = int(sum(1 for t in TESTS if t.get("bh_pass")))
    mult["n_holm_0_05"] = int(sum(1 for t in TESTS if t.get("holm_pass")))
    mult["n_dir_pass_bh"] = int(sum(1 for t in TESTS if t.get("dir_pass_bh")))
    return mult


def compute_gates(f3q, cov_hist, kalshi_hist, maker, mult):
    hist_score = [t for t in TESTS if t.get("kind") == "score" and
                  str(t.get("family", "")).startswith("hist_score_")]

    def hist_pass(fold):
        return any(t.get("dir_pass_bh") for t in hist_score if t.get("fold") == fold)

    hist_pass_F1 = bool(hist_pass("F1"))
    hist_pass_F2 = bool(hist_pass("F2"))
    hist_specs = sorted(set(
        f"{t.get('family')}|{t.get('model')}|{t.get('metric')}|{t.get('band')}|{t.get('cluster')}"
        for t in hist_score if t.get("dir_pass_bh")))
    kalshi_mid_avail = bool(kalshi_hist.get("available"))
    hist_both = bool(kalshi_mid_avail and hist_pass_F1 and hist_pass_F2)

    f3_score = [t for t in TESTS if t.get("kind") == "score" and
                str(t.get("family", "")).startswith("f3_score_")]
    f3_score_pass = [t for t in f3_score if t.get("dir_pass_bh")]
    f3_score_ok = bool(len(f3_score_pass) > 0)

    f3_roi = [t for t in TESTS if t.get("kind") == "roi" and t.get("part") == "F3"]
    by_cell = {}
    for t in f3_roi:
        key = (t.get("family"), t.get("sport"), t.get("arm"), t.get("side"))
        by_cell.setdefault(key, {})[t.get("cluster")] = t
    roi_both = []
    for key, dd in by_cell.items():
        g = dd.get("gid"); dt = dd.get("date")
        if g and dt and g.get("dir_pass_bh") and dt.get("dir_pass_bh"):
            nd = max(g.get("n_dates") or 0, dt.get("n_dates") or 0)
            if nd >= MIN_DATES_GATE:
                roi_both.append(dict(cell=str(key), n=g.get("n"), n_dates=nd,
                                     roi=g.get("roi"), q_bh=g.get("q_bh")))
    f3_roi_ok = bool(len(roi_both) > 0)
    roi_pass_single = [t for t in f3_roi if t.get("dir_pass_bh")]

    shadow_dates = maker.get("shadow_dates", [])
    maker_tests = [t for t in TESTS if t.get("kind") == "maker"]
    maker_pass = [t for t in maker_tests if t.get("dir_pass_bh") and len(shadow_dates) >= 15]
    as_tests = [t for t in TESTS if t.get("kind") == "as"]
    as_pass = [t for t in as_tests if t.get("dir_pass_bh") and len(shadow_dates) >= 15]

    growth = [t for t in TESTS if t.get("kind") == "growth"]
    growth_pass = [t for t in growth if t.get("dir_pass_bh")]

    full_gate = bool(f3q["full_gate"])
    EDGE = bool(full_gate and hist_both and (f3_roi_ok or len(maker_pass) > 0))
    DEPLOYABLE_FIX = bool(hist_both and (f3_score_ok or len(as_pass) > 0))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        f3_full_coverage_gate=full_gate,
        historical_kalshi_mid_available=kalshi_mid_avail,
        kalshi_mid_audit=kalshi_hist,
        hist_pass_F1_B1=hist_pass_F1, hist_pass_F2_B1=hist_pass_F2,
        hist_pass_matched_both_baselines=hist_both,
        hist_pass_specs=hist_specs[:40],
        n_hist_pass_tests=sum(1 for t in hist_score if t.get("dir_pass_bh")),
        n_hist_score_tests=len(hist_score),
        f3_kalshi_mid_score_pass=f3_score_ok,
        n_f3_kalshi_mid_pass_tests=len(f3_score_pass),
        f3_roi_pass_both=f3_roi_ok,
        n_f3_roi_pass_taker=len(roi_pass_single),
        n_f3_roi_pass_both_15d=len(roi_both),
        f3_roi_pass_examples=roi_both[:15],
        f3_roi_pass_maker=bool(len(maker_pass) > 0),
        n_f3_roi_pass_maker=len(maker_pass),
        adverse_sel_reduction_pass=bool(len(as_pass) > 0),
        n_as_pass=len(as_pass),
        shadow_n_dates=int(len(shadow_dates)),
        n_growth_cells_tested=len(growth),
        n_growth_cells_pass=len(growth_pass),
        slate_rho_bar=cov_hist.get("rho_bar"),
        note=("EDGE = F3 full coverage gate AND strict F1&F2 OOS Brier/log-loss beats BOTH "
              "B1_market_close AND Kalshi mid (clustered 95% CI, BH q<=0.05) AND positive "
              "net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid- and "
              "date-clustered CI > 0, BH q<=0.05) or fill-conditional maker ROI. "
              "DEPLOYABLE_FIX = strict both-baseline F1&F2 pass AND (F3 Kalshi-mid score pass "
              "OR fill-conditional |Delta_AS| reduction pass, BH q<=0.05)."))
    return gates, verdict


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]
    cov = result["f3_coverage"]; eng = result["engine"]; covh = result["slate_cov_hist"]
    opt = eng.get("grid_best") or {}
    return [
        f"1. **FBQ-608 cross-sport bankroll growth engine (fractional-Kelly + per-bet/slate "
        f"caps under empirical slate correlation): verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate="
        f"{g['f3_full_coverage_gate']}; tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, "
        f"Holm<=0.05={m['n_holm_0_05']}; B=2000 ET-date clustered).",
        f"2. **Dual-baseline gate:** F1 vs B1_market_close pass={g['hist_pass_F1_B1']}, "
        f"F2 pass={g['hist_pass_F2_B1']} ({g['n_hist_pass_tests']}/{g['n_hist_score_tests']} "
        f"hist score tests); historical Kalshi mid available="
        f"{g['historical_kalshi_mid_available']} -> strict both-baseline F1&F2 pass="
        f"{g['hist_pass_matched_both_baselines']}; F3 Kalshi-mid score pass="
        f"{g['f3_kalshi_mid_score_pass']} ({g['n_f3_kalshi_mid_pass_tests']} tests).",
        f"3. **Slate correlation & engine:** rho_bar={fnum(covh.get('rho_bar'), 4)} "
        f"(within={fnum(covh.get('rho_within_pooled'), 4)}, cross={fnum(covh.get('rho_cross_pooled'), 4)}, "
        f"kappa_leg={fnum(covh.get('kappa_leg'), 3)}, n_eff@20={fnum(covh.get('n_eff_at_20'), 1)}); "
        f"grid cells={eng.get('n_grid')}, best={opt.get('id')} logW={fnum(opt.get('log_w'), 4)} "
        f"W_T=${fnum(opt.get('terminal'), 2)} reach1k={opt.get('reach_1k')} "
        f"reach1m={opt.get('reach_1m')} ruin={opt.get('ruin')}; growth cells passed "
        f"{g['n_growth_cells_pass']}/{g['n_growth_cells_tested']}.",
        f"4. **F3 real-ask taker ROI (15+ ET dates, exact ceil fees, spread<=0.05, DNP out):** "
        f"quote_time_log legs={cov['quote_time_log']['unique_legs']:,} ET dates="
        f"{cov['quote_time_log']['et_dates']}; results rows={cov['results_jsonl']['n_rows']:,}; "
        f"ROI cells passing both clusters 15d={g['n_f3_roi_pass_both_15d']} "
        f"(single-cluster passes={g['n_f3_roi_pass_taker']}); maker pass="
        f"{g['f3_roi_pass_maker']} (shadow ET dates={g['shadow_n_dates']}<15 -> diagnostic); "
        f"|Delta_AS| pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic fair==ask ROI rows; ET slate_date UTC->America/"
        f"New_York joins; Nov 28-29 excluded; full 15+ date/23k+ leg Dec-2026 F3; maker sim via "
        f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; read-only odds_hist "
        f"?mode=ro; frozen_evaluator+blind_recompute with temp preds deleted; no live wiring/"
        f"API/secrets/bets/git push.",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")

    r = result; g = r["gates"]; m = r["multiplicity"]
    cov = r["f3_coverage"]; eng = r["engine"]; covh = r["slate_cov_hist"]
    cov3 = r.get("slate_cov_f3", {})
    L = []; A = L.append
    A("# FBQ-608: Cross-Sport Bankroll Growth Engine — Joint Multi-Sport Fractional-Kelly "
      "& Exposure-Cap Optimization Under Empirical Slate Correlation")
    A("")
    A(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX="
      f"{g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    A(f"- **Dual-baseline OOS gate:** F1 vs B1_market_close={g['hist_pass_F1_B1']}, "
      f"F2={g['hist_pass_F2_B1']} ({g['n_hist_pass_tests']}/{g['n_hist_score_tests']} hist "
      f"score tests BH-pass); historical Kalshi mid available="
      f"{g['historical_kalshi_mid_available']} -> strict both-baseline F1&F2="
      f"{g['hist_pass_matched_both_baselines']}; F3 Kalshi-mid score pass="
      f"{g['f3_kalshi_mid_score_pass']} ({g['n_f3_kalshi_mid_pass_tests']}); F3 taker ROI "
      f"both-cluster 15d={g['f3_roi_pass_both']} ({g['n_f3_roi_pass_both_15d']}); maker="
      f"{g['f3_roi_pass_maker']}; |Delta_AS|={g['adverse_sel_reduction_pass']} "
      f"(n={g['n_as_pass']}).")
    A(f"- **Multiplicity:** formal tests={m['n_tests']} (with p={m['n_with_p']}); "
      f"BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; dir-pass BH="
      f"{m.get('n_dir_pass_bh')}; families={m.get('families')}")
    A(f"- **F3 coverage:** quote_time_log legs={cov['quote_time_log']['unique_legs']:,}, "
      f"ET dates={cov['quote_time_log']['et_dates']} "
      f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
      f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled dates="
      f"{cov['results_jsonl']['unique_settled_dates']}; panel legs="
      f"{r['roi_summary']['total_target_legs']:,} over {r['roi_summary']['target_dates']} ET "
      f"dates; ET slate_date joins, Nov 28-29 excluded, DNP excluded, spread<=0.05, exact "
      f"ceil taker fees.")
    A("- **Guardrails:** zero translated_main_fair / synthetic `fair == ask` ROI rows; "
      "real-vig `consensus_main`/`book_*` for F1/F2 and real Kalshi asks for F3; maker sim via "
      "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic, shadow dates<15); "
      "read-only SQLite/derived only; no live wiring/API/secrets/bets/git push.")
    A("")
    A("## 1. Data, Fixed Split, Coverage & Audits")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test "
      "2025-26; F3 = full 15+ ET `slate_date` Dec-2026 real Kalshi asks (quote_time_log "
      "NBA/NHL/NCAAB + derived NFL Kalshi ladder weeks 8-13). Zero gid overlap enforced; "
      "Nov 28-29 excluded.")
    A(f"- Real-vig audits (zero translated_main_fair): {json.dumps(sanitize(r['realvig_audits']))}")
    A(f"- Historical Kalshi-mid availability audit: {json.dumps(sanitize(g['kalshi_mid_audit']))}")
    A(f"- F3 DNP audit: {json.dumps(sanitize(r['f3_dnp_audit']))}")
    A(f"- F3 NFL ladder audit: {json.dumps(sanitize(r['f3_nfl_audit']))}")
    A(f"- t2735u creative variables WF-tested: {json.dumps(sanitize(NEW_FEATURES))}")
    A("")
    A("## 2. Historical OOS F1/F2 (vs B1_market_close = real-vig devigged close)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s.get("sport"), s.get("fold"), s.get("model"), s.get("status"),
                     s.get("n_train"), s.get("n_test"), s.get("n_features_used"),
                     fnum(s.get("hit_rate_test"), 3), fnum(s.get("market_brier")),
                     fnum(s.get("model_brier")), fnum(s.get("market_logloss")),
                     fnum(s.get("model_logloss"))])
    A(md_table(["sport", "fold", "model", "status", "n_train", "n_test", "n_feat", "hit",
                "mkt_brier", "model_brier", "mkt_ll", "model_ll"], rows))
    A("")
    A("### Historical OOS pass specs vs B1_market_close (clustered CI, BH q<=0.05)")
    A("- " + ("; ".join(g["hist_pass_specs"]) if g["hist_pass_specs"] else
              "No historical OOS score test passed vs B1_market_close after BH control."))
    near = sorted([t for t in r["tests"] if t.get("kind") == "score" and
                   str(t.get("family", "")).startswith("hist_score_") and
                   t.get("q_bh") is not None],
                  key=lambda t: (t["q_bh"], abs(t.get("delta") or 0)))[:12]
    if near:
        A("Top near-pass historical score tests (lowest q_BH):")
        A(md_table(["sport", "fold", "model", "metric", "band", "cluster", "n", "delta",
                    "CI95", "q_BH"],
                   [[t.get("sport"), t.get("fold"), t.get("model"), t.get("metric"),
                     t.get("band"), t.get("cluster"), t.get("n"), fnum(t.get("delta"), 6),
                     f"[{fnum((t.get('ci') or [None, None])[0], 6)}, "
                     f"{fnum((t.get('ci') or [None, None])[1], 6)}]",
                     fnum(t.get("q_bh"), 4)] for t in near]))
    A("")
    A("## 3. Empirical Slate Correlation (cross-game & cross-sport covariance)")
    covh_keys = ["n_legs", "n_dates", "n_games", "by_sport", "kappa_leg",
                 "kappa_leg_centered", "rho_eff_leg", "rho_eff_leg_centered",
                 "rho_within_by_sport", "rho_within_pooled", "rho_cross_pooled",
                 "cross_sport_corr", "rho_bar", "n_eff_at_20", "mean_legs_per_date"]
    cov3_keys = ["n_legs", "n_dates", "kappa_leg", "rho_eff_leg",
                 "rho_within_by_sport", "rho_within_pooled", "rho_cross_pooled", "rho_bar"]
    A(f"- **Pre-F3 (F1/F2-era book panels)** used for the correlation haircut: "
      f"{json.dumps(sanitize({k: covh.get(k) for k in covh_keys}))}")
    A(f"- **F3 Dec-2026 realized check (descriptive, not used for sizing):** "
      f"{json.dumps(sanitize({k: cov3.get(k) for k in cov3_keys}))}")
    A("- The correlation haircut divides each leg's fractional-Kelly stake by "
      "`1 + (n_act - 1) * rho_bar` where `n_act` is the number of simultaneously active legs "
      "on that ET slate; this is the joint multi-sport exposure control.")
    A("")
    A("## 4. Bankroll Growth Engine: $10 -> $1k -> $1M Discrete-Dollar Compounding")
    A(f"- Grid: {eng.get('n_grid')} policy cells "
      f"(cap_bet x cap_slate x kelly_fraction x mix x correlation-haircut x max-legs), exact "
      f"integer-contract settlement with Kalshi ceil taker fees, bankroll start $10, "
      f"chronological ET-date order.")
    A(f"- Grid objective (in-sample frontier, descriptive): {json.dumps(sanitize(eng.get('grid_best')))}")
    A(f"- Grid worst cell: {json.dumps(sanitize(eng.get('grid_worst')))}")
    A("")
    A("### Pre-specified candidate policies (formal cells; B=2000 ET-date clustered bootstrap)")
    A(md_table(["policy", "role", "logW_T", "W_T($)", "per-date g", "maxDD", "n_bets",
                "reach $1k", "reach $1M", "ruin", "logW CI95", "P(reach1k)",
                "P(reach1M)", "P(ruin)"],
               [[c.get("id"), c.get("role"), fnum(c.get("log_w"), 4),
                 fnum(c.get("terminal"), 2), fnum(c.get("per_date_g"), 5),
                 fnum(c.get("max_dd"), 3), c.get("n_bets"),
                 c.get("reach_1k"), c.get("reach_1m"), c.get("ruin"),
                 f"[{fnum((c.get('ci_log_w') or [None, None])[0], 4)}, "
                 f"{fnum((c.get('ci_log_w') or [None, None])[1], 4)}]",
                 fnum(c.get("p_reach_1k"), 4), fnum(c.get("p_reach_1m"), 4),
                 fnum(c.get("p_ruin"), 4)] for c in eng.get("candidates", [])]))
    A("")
    A("### Growth contrasts vs blind-market baseline (paired date bootstrap, BH across cells)")
    grows = [t for t in r["tests"] if t.get("kind") == "growth"]
    A(md_table(["policy", "contrast", "delta logW", "CI95", "p", "q_BH", "pass"],
               [[t.get("model"), t.get("baseline"), fnum(t.get("delta"), 4),
                 f"[{fnum((t.get('ci') or [None, None])[0], 4)}, "
                 f"{fnum((t.get('ci') or [None, None])[1], 4)}]",
                 fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4),
                 t.get("dir_pass_bh")] for t in grows]))
    A("")
    A("### Optimal-policy answer (from the pre-specified formal cells)")
    A(f"- {json.dumps(sanitize(eng.get('optimal')))}")
    A(f"- Implied calendar needed to reach targets at the selected policy's per-date growth: "
      f"{json.dumps(sanitize(eng.get('implied_dates')))}")
    A("")
    A("## 5. F3 Real-Kalshi Band ROI Audit (reused FBQ-607 band/gap/cliff cells)")
    frows = []
    for x in r["f3_roi_summary"]:
        if "band" in x and "roi" in x and x.get("roi") is not None:
            frows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("n"),
                          x.get("n_dates"), fnum(x.get("hit_rate"), 4),
                          fnum(x.get("avg_ask"), 4), fpct(x.get("roi")),
                          f"[{fpct((x.get('ci_gid') or [None, None])[0])}, "
                          f"{fpct((x.get('ci_gid') or [None, None])[1])}]",
                          f"[{fpct((x.get('ci_date') or [None, None])[0])}, "
                          f"{fpct((x.get('ci_date') or [None, None])[1])}]"])
    A(md_table(["sport", "side", "band", "n", "dates", "hit", "avg_ask", "ROI",
                "gid CI95", "date CI95"], frows))
    A("")
    A("### Policy / feature-arm real-ask taker ROI (exact ceil fees, weighted by contracts)")
    A(md_table(["cell", "family", "n", "dates", "hit", "avg_ask", "ROI", "gid CI95",
                "date CI95", "q_BH(gid)", "q_BH(date)"],
               [[t.get("arm"), t.get("family"), t.get("n"), t.get("n_dates"),
                 fnum(t.get("hit_rate"), 4), fnum(t.get("avg_ask"), 4), fpct(t.get("roi")),
                 f"[{fpct((t.get('ci') or [None, None])[0])}, "
                 f"{fpct((t.get('ci') or [None, None])[1])}]" if t.get("cluster") == "gid"
                 else "", fnum(t.get("q_bh"), 4)]
                for t in r["tests"] if t.get("kind") == "roi" and t.get("part") == "F3"
                and t.get("cluster") == "gid"]))
    A("")
    A("### F3 feature-arm audit (t2735u ex-ante features)")
    A(md_table(["arm", "n", "dates", "games", "hit", "avg_ask", "ROI", "gid CI95",
                "date CI95"],
               [[a.get("arm"), a.get("n"), a.get("n_dates"), a.get("n_games"),
                 fnum(a.get("hit_rate"), 4), fnum(a.get("avg_ask"), 4), fpct(a.get("roi")),
                 f"[{fpct((a.get('ci_gid') or [None, None])[0])}, "
                 f"{fpct((a.get('ci_gid') or [None, None])[1])}]",
                 f"[{fpct((a.get('ci_date') or [None, None])[0])}, "
                 f"{fpct((a.get('ci_date') or [None, None])[1])}]"]
                for a in r.get("f3_arms", [])]))
    A("")
    A("## 6. F3 Score Tests vs Kalshi Mid (Brier / log-loss)")
    srows = []
    for x in r["f3_score_summary"]:
        srows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("model"),
                      x.get("n"), x.get("n_dates"), fnum(x.get("hit_rate"), 4),
                      fnum(x.get("brier_mid"), 5), fnum(x.get("brier_model"), 5),
                      fnum(x.get("logloss_mid"), 5), fnum(x.get("logloss_model"), 5)])
    A(md_table(["sport", "side", "band", "model", "n", "dates", "hit", "brier_mid",
                "brier_model", "ll_mid", "ll_model"], srows))
    A("")
    A("## 7. Maker Fill-Conditional Simulation & Adverse Selection (diagnostic only)")
    A(f"- shadow_sim.parquet rows={r['roi_summary']['shadow_rows']}, ET dates="
      f"{r['roi_summary']['shadow_n_dates']} (<15 -> cannot support a maker EDGE claim); "
      f"raw shadow_quotes.db not touched; maker_fill_simulator strict min ask<=L at bid and "
      f"bid+1c; maker fee 0.0175 ceil.")
    mrows = []
    for x in r["maker"].get("cells", [])[:60]:
        mrows.append([x.get("sport"), x.get("side"), x.get("band"), x.get("variant"),
                      x.get("n"), x.get("n_fill"), fnum(x.get("fill_rate"), 3),
                      fnum(x.get("y_all"), 4), fnum(x.get("y_fill"), 4),
                      fnum(x.get("adverse_vs_all"), 4), fpct(x.get("roi_fill")),
                      f"[{fpct((x.get('ci_gid') or [None, None])[0])}, "
                      f"{fpct((x.get('ci_gid') or [None, None])[1])}]"])
    A(md_table(["sport", "side", "band", "variant", "n", "n_fill", "fill_rate", "y_all",
                "y_fill", "AS=adv_vs_all", "ROI_fill", "gid CI95"], mrows))
    A("")
    A("## 8. Frozen Evaluator / Blind Recompute")
    for var, v in (r["frozen_evaluator"].get("variants", {}) or {}).items():
        if isinstance(v, dict) and v.get("error"):
            A(f"- {var}: error={str(v.get('error'))[:200]}")
        else:
            mm = v.get("metrics", v) if isinstance(v, dict) else {}
            A(f"- {var}: n={mm.get('n')}, brier={fnum(mm.get('brier'), 5)}, "
              f"logloss={fnum(mm.get('log_loss'), 5)}, "
              f"roi_post_fee={fpct(mm.get('roi_post_fee'))}")
    if r.get("blind_recompute"):
        bs = r["blind_recompute"]
        comps = bs.get("comparisons", []) if isinstance(bs, dict) else []
        A(f"- blind_recompute variant={bs.get('variant') if isinstance(bs, dict) else None}, "
          f"status={bs.get('status') if isinstance(bs, dict) else None}, "
          f"comparisons={[(c.get('metric'), c.get('status'), c.get('diff')) for c in comps]}")
    A("")
    A("## 9. Why It Missed / Next Hypothesis / Limitations")
    for w in r["why_it_missed"]:
        A(f"- {w}")
    A(f"- Next hypothesis: {r['next_hypothesis']}")
    for lim in r["limitations"]:
        A(f"- Limitation: {lim}")
    A("")
    A("## Guardrails & Artifacts")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, appended summary in "
      "`MASTER_FINDINGS.md`; no raw prediction dumps kept; all new files under "
      "research/freebuff_runs/.")
    A("- Read-only derived parquet/JSON + quote_time_log + results.jsonl + "
      "fbq404_work/shadow_sim.parquet; no DB writes; no live processes/recorders/models "
      "touched; no bets/APIs/secrets/git push.")
    A("- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; "
      "translated_main_fair used=0; spread<=0.05; exact ceil fees; DNP excluded; "
      "historical Kalshi mid availability audited and reported.")
    md_text = "\n".join(L).rstrip() + "\n"
    OUT_MD.write_text(md_text, encoding="utf-8")
    log(f"wrote {OUT_MD.name} ({OUT_MD.stat().st_size:,}B)")
    log("running verify_study_evidence.py ...")
    vr = subprocess.run([sys.executable, str(VERIFY), str(OUT_JSON), "--json"],
                        capture_output=True, text=True)
    try:
        vj = json.loads(vr.stdout)
    except Exception:
        vj = {"result": "UNPARSED", "stdout": vr.stdout[-500:], "stderr": vr.stderr[-500:]}
    log(f"verify rc={vr.returncode} result={vj.get('result')} fails={vj.get('failures')}")
    if vr.returncode == 0:
        lines = [f"## {STUDY} verified summary (2026-12-25)"] + build_master_append(result)
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n*## " + re.escape(STUDY) +
                         r" verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        existing = pat.sub("", existing).rstrip()
        tmp_master = str(MASTER) + ".fbq608.tmp"
        with open(tmp_master, "w", encoding="utf-8") as fh:
            fh.write(existing + "\n\n" + "\n".join(lines) + "\n")
        os.replace(tmp_master, MASTER)
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (verify did not pass)")
    return vj


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-608 start: cross-sport bankroll growth engine")
    kalshi_hist = check_historical_kalshi_mid()
    log(f"historical Kalshi mid available={kalshi_hist['available']} "
        f"(odds_hist kalshi rows={kalshi_hist['odds_hist_kalshi_rows']}, "
        f"shadow {kalshi_hist['shadow_sim_date_min']}..{kalshi_hist['shadow_sim_date_max']})")

    res_map, n_res, res_dates = fb.load_results_map()
    log(f"results.jsonl={n_res:,} finalized={len(res_map):,} settled_et_dates={len(res_dates)}")

    # cache box parses so build_f3_quote_panel and rest/B2B features share one pass
    nba_box, nba_dnp, nba_audit = fb.parse_nba_box_2026()
    nhl_box, nhl_pteam, nhl_pkey, nhl_audit = fb.parse_nhl_box_2026()
    fb.parse_nba_box_2026 = lambda: (nba_box, nba_dnp, nba_audit)
    fb.parse_nhl_box_2026 = lambda: (nhl_box, nhl_pteam, nhl_pkey, nhl_audit)
    log(f"box caches: nba_player_games={len(nba_box):,} nhl_player_games={len(nhl_box):,}")

    f3q = fb.build_f3_quote_panel(res_map, n_res, res_dates)
    f3n = fb.build_f3_nfl_panel()

    nba = add_nba_creative(fb.build_nba_hist())
    nfl = add_nfl_book_creative(fb.build_nfl_hist())
    nfl = add_nfl_pbp_creative(nfl)
    nhl = add_nhl_creative(fb.build_nhl_hist())
    ncaab = prep_ncaab_for_fit(fb.build_ncaab_hist())
    hist_panels = [nba, nfl, nhl, ncaab]

    hist_eval = {}
    for p in hist_panels:
        hist_eval[p["sport"]] = fb.eval_hist_models(p)
    hist_summaries = [x for s in ALL_SPORTS for x in hist_eval[s]["summaries"]]
    hist_roi_rows = [x for s in ALL_SPORTS for x in hist_eval[s]["roi_rows"]]
    log(f"hist summaries={len(hist_summaries)} roi_rows={len(hist_roi_rows)} "
        f"tests={len(TESTS)}")

    # empirical slate covariance on strictly pre-F3 panels
    line_frames = [_line_frame_from_panel(p, s) for p, s in
                   zip(hist_panels, ALL_SPORTS)]
    hist_lines = pd.concat(line_frames, ignore_index=True)
    cov_hist = slate_covariance(hist_lines, "F1F2_era_book_panels")
    log(f"slate cov hist: kappa={cov_hist.get('kappa_leg')} rho_bar={cov_hist.get('rho_bar')} "
        f"within={cov_hist.get('rho_within_pooled')} cross={cov_hist.get('rho_cross_pooled')}")

    nfl_fit = fb.fit_nfl_hist_for_f3(nfl, f3n)
    log(f"NFL F3 model n_train={nfl_fit['n_train']:,} feats={nfl_fit['n_features_used']} "
        f"scored={nfl_fit['n_scored']:,}")
    f3_long = fb.combine_f3_panels(f3q, f3n, nfl_fit)
    f3_long = add_f3_creative(f3_long, nba_box, nhl_box, f3n["long"])
    log(f"F3 combined rows={len(f3_long):,} legs={f3_long['ticker'].nunique():,} "
        f"dates={f3_long['sd'].nunique()} by_sport={f3_long.groupby('sport').size().to_dict()}")

    # F3 realized correlation (descriptive forward check)
    f3_yes = f3_long[f3_long["side"].astype(str) == "yes"].copy()
    f3_line_df = pd.DataFrame(dict(sd=f3_yes["sd"].astype(str), sport=f3_yes["sport"],
                                   gid=f3_yes["gid"].astype(str),
                                   p=pd.to_numeric(f3_yes["mid_side"], errors="coerce"),
                                   y=pd.to_numeric(f3_yes["y"], errors="coerce")))
    f3_line_df = f3_line_df[np.isfinite(f3_line_df["p"]) & np.isfinite(f3_line_df["y"])]
    cov_f3 = slate_covariance(f3_line_df, "F3_dec2026_kalshi_mid")
    log(f"slate cov F3: kappa={cov_f3.get('kappa_leg')} rho_bar={cov_f3.get('rho_bar')}")

    # ---- F3 score / band ROI (reused FBQ-607 cells) ----
    f3_roi = fb.run_f3_roi_audit(f3_long)
    f3_score = fb.run_f3_score_tests(f3_long)

    # ---- feature arms (t2735u ex-ante) ----
    f3_arms = run_f3_feature_arms(f3_long)
    log(f"feature arms={len(f3_arms)} tests={len(TESTS)}")

    # ---- bankroll growth engine ----
    rho = float(cov_hist.get("rho_bar") or 0.0)
    rho = float(np.clip(rho, -0.05, 0.50))
    log(f"engine: rho_bar={rho:.4f}")
    eng_frame_model = build_engine_frame(f3_long, "model")
    eng_frame_mid = build_engine_frame(f3_long, "mid")
    dates, Lmap = prepare_dates(eng_frame_model)
    dates_mid, Lmap_mid = prepare_dates(eng_frame_mid)
    log(f"engine frames: model legs={len(eng_frame_model):,} dates={len(dates)} | "
        f"mid legs={len(eng_frame_mid):,} dates={len(dates_mid)}")

    grid = make_grid()
    grid_res = []
    for i, pol in enumerate(grid):
        pr = dict(pol); pr["_rho"] = rho
        phis = precompute_phis(dates, Lmap, pr, rho)
        st = run_path(dates, Lmap, phis, W0, keep_records=False)
        st["id"] = policy_id(pol)
        grid_res.append(st)
    valid = [x for x in grid_res if x["n_bets"] >= 30 and not x["ruin"]]
    pool = valid if valid else grid_res
    best = max(pool, key=lambda x: x["log_w"])
    worst = min(grid_res, key=lambda x: x["log_w"])
    log(f"grid done: {len(grid_res)} cells, best={best['id']} logW={best['log_w']:.4f} "
        f"W_T={best['terminal']:.2f} n_bets={best['n_bets']}")

    # pre-specified formal candidates + baselines (paired date bootstrap, B=2000)
    cands, bases = reference_candidates()
    named_cands = []
    for i, p in enumerate(cands):
        q = dict(p); q["id"] = f"C{i+1:02d}_{policy_id(p)}"; named_cands.append(q)
    named_bases = []
    for p in bases:
        q = dict(p); q["id"] = p["name"]; named_bases.append(q)
    # genuinely paired contrast baseline: the same blind-market flat-2% policy
    # evaluated on the MODEL frame (identical dates/legs and identical bootstrap
    # resample indices as the candidates), so candidate-vs-flat draws are paired.
    flat_ref = next(p for p in bases if p.get("name") == "B_FLAT_MKT_2PCT")
    paired_flat = dict(flat_ref)
    paired_flat["name"] = "B_FLAT_MKT_2PCT_MODELFRAME"
    paired_flat["p_source"] = "model"
    paired_flat["paired_contrast_base"] = True
    named_bases.append(dict(paired_flat, id=paired_flat["name"]))
    all_formal = named_cands + named_bases
    formal_pols = {}
    for q in all_formal:
        qq = dict(q); qq["_rho"] = rho
        if q.get("p_source") == "mid":
            formal_pols[q["id"]] = (qq, dates_mid, Lmap_mid)
        else:
            formal_pols[q["id"]] = (qq, dates, Lmap)

    # deterministic paths first (cheap), then one shared B=2000 bootstrap
    det = {}
    for pid, (qq, dd, lm) in formal_pols.items():
        phis = precompute_phis(dd, lm, qq, rho)
        det[pid] = run_path(dd, lm, phis, W0, keep_records=True)
        det[pid]["id"] = pid
        det[pid]["role"] = "baseline" if qq.get("baseline") else "candidate"

    boot = bootstrap_paths(dates, Lmap,
                           {pid: formal_pols[pid][0] for pid, v in formal_pols.items()
                            if v[0].get("p_source") == "model"},
                           B=B_BOOT, w0=W0, seed=SEED)
    # baselines with p_source=mid use their own frame; bootstrap them on their frame
    boot_mid = bootstrap_paths(dates_mid, Lmap_mid,
                               {pid: formal_pols[pid][0] for pid, v in formal_pols.items()
                                if v[0].get("p_source") == "mid"},
                               B=B_BOOT, w0=W0, seed=SEED + 1)
    boot.update(boot_mid)

    candidates_out = []
    for q in all_formal:
        pid = q["id"]
        d0 = det[pid]
        b = boot.get(pid)
        row = dict(id=pid, role=d0["role"], policy=q,
                   log_w=d0["log_w"], terminal=d0["terminal"], per_date_g=d0["per_date_g"],
                   max_dd=d0["max_dd"], n_bets=d0["n_bets"], reach_1k=d0["reach_1k"],
                   reach_1m=d0["reach_1m"], ruin=d0["ruin"],
                   n_dates=int(len(formal_pols[pid][1])))
        if b is not None:
            st = boot_ci(b["log_w"], d0["log_w"])
            row["ci_log_w"] = st["ci"]
            row["p_reach_1k"] = float((b["max_path"] >= TARGET_1K).mean())
            row["p_reach_1m"] = float((b["max_path"] >= TARGET_1M).mean())
            row["p_ruin"] = float(b["ruin"].mean())
            # formal growth tests: absolute growth > 0
            add_growth_test(pid, "vs_zero", d0["log_w"], b["log_w"],
                            "B=2000 ET-date cluster bootstrap of compounding path",
                            extra=dict(role=d0["role"]))
        candidates_out.append(row)

    # paired growth contrasts: candidates vs the blind-market flat-2% baseline
    # evaluated on the SAME model frame with the SAME resample index matrix
    base_id = "B_FLAT_MKT_2PCT_MODELFRAME"
    if base_id in boot and base_id in det:
        for q in named_cands:
            pid = q["id"]
            if pid not in boot or pid not in det:
                continue
            delta = det[pid]["log_w"] - det[base_id]["log_w"]
            draws = boot[pid]["log_w"] - boot[base_id]["log_w"]
            add_growth_test(pid, f"vs_{base_id}", delta, draws,
                            "paired B=2000 ET-date cluster bootstrap "
                            "(shared resample indices, same model frame)",
                            extra=dict(role=det[pid]["role"]))

    # ROI tests (exact integer contracts) for every formal cell
    roi_rows = []
    for pid, d0 in det.items():
        rec = d0.get("rec")
        if rec is not None and len(rec) >= MIN_CELL_N:
            out = add_weighted_roi_test(pid, rec, family="f3_policy_roi")
            if out:
                out["role"] = d0["role"]
                roi_rows.append(out)

    # optimal answer from formal cells (candidates only, must not be ruined, n>=100 bets)
    cand_rows = [c for c in candidates_out if c["role"] == "candidate" and
                 c["n_bets"] >= 100 and not c["ruin"]]
    if not cand_rows:
        cand_rows = [c for c in candidates_out if c["role"] == "candidate"]
    optimal = max(cand_rows, key=lambda x: (x["log_w"], -x["max_dd"])) if cand_rows else {}
    opt_g = optimal.get("per_date_g") or 0.0
    implied = dict(
        per_date_log_growth=opt_g,
        dates_to_1k=(math.log(TARGET_1K / W0) / opt_g) if opt_g > 0 else None,
        dates_to_1m=(math.log(TARGET_1M / W0) / opt_g) if opt_g > 0 else None,
        required_per_date_g_for_1k_over_24=math.log(TARGET_1K / W0) / 24.0,
        required_per_date_g_for_1m_over_24=math.log(TARGET_1M / W0) / 24.0,
        note=("None => non-positive observed log growth; $10->$1k->$1M is unreachable at the "
              "observed net-of-fee growth rate."))
    engine = dict(
        n_grid=len(grid_res), grid_best=best, grid_worst=worst,
        grid_top10=sorted(pool, key=lambda x: -x["log_w"])[:10],
        rho_used=rho, w0=W0, B=B_BOOT,
        candidates=candidates_out, optimal=optimal, implied_dates=implied,
        policy_roi=roi_rows,
        grid_spec=dict(cap_bet=[0.02, 0.05, 0.10, 0.25, 1.00],
                       cap_slate=[0.10, 0.25, 0.50, 1.00],
                       lam=[0.10, 0.25, 0.50, 1.00],
                       mix=["singles", "rollover", "mixed"],
                       haircut=[False, True], max_legs=[10, 40],
                       settlement="integer contracts, floor(W*phi/(ask+fee)), "
                                   "exact Kalshi ceil taker fee, ET-date chronological"))
    log(f"engine candidates={len(candidates_out)} optimal={optimal.get('id')} "
        f"logW={optimal.get('log_w')}")

    # ---- maker sim (diagnostic) + frozen evaluator ----
    maker = fb.run_maker_sim(f3_long)
    frozen, blind = fb.run_frozen_eval(f3_long)

    mult = finalize_tests()
    gates, verdict = compute_gates(f3q, cov_hist, kalshi_hist, maker, mult)
    log(f"verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"hist_both={gates['hist_pass_matched_both_baselines']} "
        f"f3_score={gates['f3_kalshi_mid_score_pass']} "
        f"f3_roi_both={gates['f3_roi_pass_both']} growth_pass="
        f"{gates['n_growth_cells_pass']}/{gates['n_growth_cells_tested']}")

    # ---- why it missed / next / limitations ----
    why = []
    why.append(
        "Verdict NO EDGE because the mandatory dual-baseline gate requires beating BOTH "
        "B1_market_close AND Kalshi mid on F1 & F2 OOS Brier/log-loss; historical Kalshi mid "
        f"is unavailable (audited: odds_hist Kalshi rows="
        f"{kalshi_hist['odds_hist_kalshi_rows']}, shadow_sim starts "
        f"{kalshi_hist['shadow_sim_date_min']}), so strict both-baseline F1&F2 pass cannot be "
        f"certified (historical_kalshi_mid_available=False, hist_both="
        f"{gates['hist_pass_matched_both_baselines']}).")
    why.append(f"Historical F1/F2 vs B1_market_close: F1 pass={gates['hist_pass_F1_B1']}, "
               f"F2 pass={gates['hist_pass_F2_B1']} ({gates['n_hist_pass_tests']}/"
               f"{gates['n_hist_score_tests']} tests BH-pass); top specs="
               f"{gates['hist_pass_specs'][:6]}.")
    why.append(f"Empirical slate correlation rho_bar={fnum(cov_hist.get('rho_bar'), 4)} "
               f"(within={fnum(cov_hist.get('rho_within_pooled'), 4)}, cross="
               f"{fnum(cov_hist.get('rho_cross_pooled'), 4)}, kappa_leg="
               f"{fnum(cov_hist.get('kappa_leg'), 3)}) => a 20-leg simultaneous slate has "
               f"~{fnum(cov_hist.get('n_eff_at_20'), 1)} independent bets; the correlation "
               f"haircut and the simultaneous-slate cap are the binding controls, not the "
               f"per-bet Kelly fraction.")
    if optimal:
        why.append(
            f"Best pre-specified policy {optimal.get('id')} on F3 real asks: logW="
            f"{fnum(optimal.get('log_w'), 4)} (W_T=${fnum(optimal.get('terminal'), 2)} from "
            f"$10), per-date g={fnum(optimal.get('per_date_g'), 5)}, maxDD="
            f"{fnum(optimal.get('max_dd'), 3)}, n_bets={optimal.get('n_bets')}, "
            f"P(reach $1k)={fnum(optimal.get('p_reach_1k'), 4)}, P(reach $1M)="
            f"{fnum(optimal.get('p_reach_1m'), 4)}, P(ruin)="
            f"{fnum(optimal.get('p_ruin'), 4)}; growth cells BH-pass "
            f"{gates['n_growth_cells_pass']}/{gates['n_growth_cells_tested']}.")
    why.append(f"F3 real-ask taker ROI: cells passing both gid+date clustered BH on >=15 ET "
               f"dates={gates['n_f3_roi_pass_both_15d']} (single-cluster passes="
               f"{gates['n_f3_roi_pass_taker']}); F3 Kalshi-mid score pass="
               f"{gates['f3_kalshi_mid_score_pass']} ({gates['n_f3_kalshi_mid_pass_tests']}); "
               f"maker pass={gates['f3_roi_pass_maker']} (shadow ET dates="
               f"{gates['shadow_n_dates']}<15 -> diagnostic only).")
    next_h = (
        "Collect settled Kalshi bid/ask history for 2023-24..2025-26 (or a >=15 ET-date "
        "cross-sport maker shadow cache that includes NFL props) so the F1/F2 dual-baseline "
        "gate can actually be evaluated against Kalshi mid; in parallel test whether the "
        "empirical-slate-correlation haircut (rho_bar) transfers to a longer F3 window — the "
        "engine's binding constraint is net-of-fee edge per date, so the next signal hunt "
        "should target legs where model-vs-mid residual is large enough to clear the exact "
        "ceil taker fee at 80-95c, executed under the winning (cap_bet, cap_slate, mix) cell.")
    limitations = [
        "Historical Kalshi mid does not exist for F1/F2 in any allowed read-only source, so "
        "the strict both-baseline F1&F2 gate cannot be certified; F1/F2 are scored vs "
        "B1_market_close only and F3 vs real Kalshi mid_side.",
        "The 960-cell cap/sizing grid is reported as an in-sample policy frontier; only the "
        f"{len(named_cands)} candidates + {len(named_bases)} baselines "
        f"({len(all_formal)} cells total) are structurally pre-specified BH-controlled tests, "
        "so the grid argmax must not be read as a verified optimal policy.",
        "NFL multi-season expanding folds beyond 2023 are limited by price availability: "
        "nflverse PBP/feature history spans 2020-2026 (used for strict prior-only rolling "
        "features) but real book prices only exist for 2023-09-07..2026-01-04, so folds "
        "2020/2021/2022 cannot be formed without market prices.",
        "The empirical slate correlation is estimated on book-panel residuals (real-vig devig "
        "close) and applied to Kalshi asks; the F3 realized correlation is reported only as a "
        "descriptive forward check.",
        "maker shadow_sim.parquet covers only 10 ET dates (NBA/NCAAB/NHL, no NFL), so maker "
        "fill-conditional results are diagnostic and cannot satisfy the 15+ ET-date maker gate.",
        "F3 NBA/NHL DNP exclusion and rest/B2B features rely on raw box JSON name matching; "
        "unmatched players were excluded conservatively.",
        "Starting bankroll <redacted> with integer-contract settlement means the floor(W*phi/c)=0 "
        "regime binds early; policies are therefore compared on log terminal wealth with an "
        "explicit stall/ruin flag rather than on mean wealth alone.",
    ]

    roi_summary = dict(
        total_target_legs=int(f3_long["ticker"].nunique()),
        panel_rows=int(len(f3_long)),
        target_dates=int(f3_long["sd"].nunique()),
        by_sport={str(k): int(v) for k, v in f3_long.groupby("sport").size().items()},
        band80_95_rows=int(f3_long["in_80_95"].sum()),
        shadow_rows=int(maker.get("shadow_rows", 0)),
        shadow_n_dates=int(len(maker.get("shadow_dates", []))),
        maker_cells=int(len(maker.get("cells", []))),
        n_taker_tests=int(sum(1 for t in TESTS if t.get("kind") == "roi")),
        n_f3_tests=int(sum(1 for t in TESTS if t.get("part") == "F3")),
        n_growth_tests=int(sum(1 for t in TESTS if t.get("kind") == "growth")),
    )

    result = dict(
        study=STUDY,
        spec=("FBQ-608 cross-sport bankroll growth engine: joint multi-sport fractional-Kelly "
              "& exposure-cap optimization under empirical slate correlation "
              "($10->$1k->$1M discrete-dollar compounding, B=2000 ET-date clustered)"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3q["coverage"], f3_series_coverage=f3q["cov_series"],
        f3_dnp_audit=f3q["dnp_audit"], f3_nfl_audit=f3n["audit"],
        realvig_audits={p["sport"]: p["audit"] for p in hist_panels},
        hist_summaries=hist_summaries, hist_roi_rows=hist_roi_rows,
        slate_cov_hist=cov_hist, slate_cov_f3=cov_f3,
        engine=engine, f3_roi_summary=f3_roi, f3_score_summary=f3_score,
        f3_arms=f3_arms, maker=maker, roi_summary=roi_summary, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        t2735u_features=NEW_FEATURES,
        why_it_missed=why, next_hypothesis=next_h, limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    # tidy: remove our work dir and the (empty) fbq607 import work dir
    try:
        if WORK.exists():
            import shutil
            shutil.rmtree(WORK)
            log("removed fbq608_work temp dir")
    except Exception as e:
        log(f"cleanup warning: {e}")
    try:
        w7 = HERE / "fbq607_work"
        if w7.exists() and not any(w7.iterdir()):
            w7.rmdir()
    except Exception:
        pass


if __name__ == "__main__":
    main()
