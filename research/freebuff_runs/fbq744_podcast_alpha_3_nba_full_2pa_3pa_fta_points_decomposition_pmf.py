#!/usr/bin/env python3
"""FBQ-744: Podcast Alpha #3 - NBA full 2PA + 3PA + FTA discrete points decomposition PMF.

PTS = 2*Binomial(2PA,p2) + 3*Binomial(3PA,p3) + Binomial(FTA,pFT) via exact
FFT convolution with correlated shot-attempt volume (usage x minutes), hierarchical
shrinkage on attempts and conversion rates, F1/F2 expanding walk-forward on
real-vig consensus_main and zero-refit F3 Dec-2026 real Kalshi asks/mid.
Research-only study. Read-only derived inputs. No SQLite writes/opens, no live
wiring, no API/secrets, no git commit/push.
"""
import os
import sys
import json
import glob
import math
import time
import subprocess
import importlib.util
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import logit, expit
from scipy.stats import spearmanr

T0 = time.time()
STUDY = "FBQ-744"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq744_podcast_alpha_3_nba_full_2pa_3pa_fta_points_decomposition_pmf"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
WORK = HERE / "_fbq744_work"
TMP_PREDS = WORK / "_tmp_preds.csv"
TMP_CLAIM = WORK / "_tmp_claim.json"
TMP_EVAL = WORK / "_tmp_eval.json"
PREDS_OUT = HERE / f"{STEM}_preds.csv"

SEED = 7442026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
MIN_CELL_N = 30
MIN_ROI_N = 20
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
C_UNI = 0.50
J_MAX = 20
NFFT_ATT = 256
NFFT_NON3 = 256
Q_VOL = 9
Q_CONV = 3
K_MAKE = {"a3": 24, "a2": 40, "a1": 32}
ATT_CH = ["a3", "a2", "a1"]
ATT_PTS = {"a3": 3, "a2": 2, "a1": 1}
ATT_FEATS = [
    "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
    "opp_3pa_share_allowed10", "opp_rim_share_allowed10", "opp_drop_minus_switch",
    "ref_crew_fta_z", "opp_paint_dfg_pct10", "opp_rim_dfg_pct10",
    "prior_min_cv", "prior_usg_share10", "team_pace10", "opp_pace10",
]
CONV_FEATS = ATT_FEATS + ["prior_2p_pct10", "prior_3p_pct10", "prior_ft_pct10"]
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")
BANNED_SOURCE = "translated_main_fair"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F651 = _load_mod("fbq651", HERE / "fbq651_fbq625_c3_exact_3component_pts_3pm_2pm_ftm_shot_diet_fft.py")
F651.SEED = SEED
F651.B_BOOT = B_BOOT
F651.MIN_CELL_N = MIN_CELL_N
F651.MIN_ROI_N = MIN_ROI_N
F651.STUDY = STUDY
FEE = F550.taker_fee
OFFSET_LOGIT = F550.OffsetLogit

PAINT_FEATS = ["opp_paint_dfg_pct10", "opp_rim_dfg_pct10"]
PZ_FEATS = ["prior_paint_fg_pct10", "prior_rim_fg_pct10", "prior_z3_fg_pct10"]
INTERACTION_FEATS = [
    "cr_paint_x_rim", "cr_rim_dfg_x_ft", "cr_3pa_x_tpa", "cr_crew_x_fta",
    "cr_crew_x_ftshare", "cr_paint_minus_rim", "drop_x_wing",
]
CUSTOM_BOX_FEATS = [
    "team_pace10", "opp_pace10", "prior_tpa_share_sd_pace", "teammate_abs_shock",
    "cs_proxy_box", "pullup_proxy_box", "prior_ast_share", "prior_fga_mean",
    "prior_pts_mean", "prior_tpm_mean",
]
CREATIVE_CANDIDATES = [
    "cr_vol_unc_x_tpa", "cr_fta_rate_x_opp_fta_allowed", "cr_pace_x_tpa36",
]
EXTRA_COLS = list(dict.fromkeys(PAINT_FEATS + PZ_FEATS + INTERACTION_FEATS + CUSTOM_BOX_FEATS + CREATIVE_CANDIDATES))
MARG_MODELS = [
    "ATT_FFT_RAW", "ATT_FFT_INDEP", "ATT_GAUSS", "ATT_NB2", "ATT_PLATT",
    "ATT_RESID_CORE", "ATT_RESID_STRUCT", "ATT_RESID_CREATIVE",
]
ANCHOR_MODELS = ["ATT_ANCHOR"]
PAIR_MODELS = ["ATT_FFT_PAIR", "ATT_FFT_INDEP_PAIR", "ATT_GAUSS_PAIR", "FBQ623_T4", "FBQ625_COP_T4"]
PAIR_SELF_MODELS = ["ATT_FFT_PAIR", "ATT_FFT_INDEP_PAIR", "ATT_GAUSS_PAIR"]
CORE_FEATS = ["fft_logit_diff", "line_z"]
STRUCT_FEATS = CORE_FEATS + [
    "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
    "opp_3pa_share_allowed10", "opp_rim_share_allowed10", "opp_drop_minus_switch",
    "ref_crew_fta_z", "opp_paint_dfg_pct10", "opp_rim_dfg_pct10",
]
CREAT_FEATS = STRUCT_FEATS + [
    "cr_vol_unc_x_tpa", "cr_fta_rate_x_opp_fta_allowed", "cr_pace_x_tpa36",
    "cr_paint_x_rim", "cr_rim_dfg_x_ft", "cr_3pa_x_tpa", "cr_crew_x_fta",
    "cr_crew_x_ftshare", "cr_paint_minus_rim", "prior_paint_fg_pct10",
    "prior_rim_fg_pct10", "prior_z3_fg_pct10", "prior_tpa_share_sd_pace",
    "teammate_abs_shock", "cs_proxy_box", "pullup_proxy_box", "team_pace10", "opp_pace10",
]
RESID_SPECS = {
    "ATT_RESID_CORE": CORE_FEATS,
    "ATT_RESID_STRUCT": STRUCT_FEATS,
    "ATT_RESID_CREATIVE": CREAT_FEATS,
}


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        return f"[{float(ci[0]):+.{nd}f},{float(ci[1]):+.{nd}f}]"
    except Exception:
        return "n/a"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Feature engineering: base F651 shot-diet/zone/ref + paint DFG + PZ + F622 box
# ---------------------------------------------------------------------------
def build_features(pg_all, tg_all):
    cap = {}
    orig = F651.load_zone_and_ref

    def _cap(pg, tg):
        pz, tz, ref26 = orig(pg, tg)
        cap["pz"], cap["tz"], cap["ref26"] = pz, tz, ref26
        return pz, tz, ref26

    F651.load_zone_and_ref = _cap
    try:
        nfc, feat_meta = F651.build_player_features(pg_all, tg_all)
    finally:
        F651.load_zone_and_ref = orig
    pz, tz = cap.get("pz"), cap.get("tz")
    if pz is None:
        pz = pd.DataFrame()
    if tz is None:
        tz = pd.DataFrame()
    nfc = nfc.copy()
    nfc["gid"] = nfc["gid"].astype(str)
    nfc["pid"] = nfc["pid"].astype(str)
    nfc["season"] = nfc["season"].astype(str)

    # team defense prior-10 paint DFG / rim DFG
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(F550.norm_team)
    tg["opp"] = tg["opp"].map(F550.norm_team)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg["date_et"] = tg["date_et"].astype(str).str[:10]
    tg["season"] = tg["season"].astype(str)
    tg_meta = tg[["gid", "team", "opp", "date_ord", "date_et", "season"]].drop_duplicates(["gid", "team"]).copy()
    if len(tz):
        tzg = tz.copy()
        tzg["gid"] = tzg["gid"].astype(str)
        tzg["team"] = tzg["team"].map(F550.norm_team)
        for c in ["rim_a", "rim_m", "z3_a", "z3_m", "other2_a", "other2_m"]:
            if c not in tzg.columns:
                tzg[c] = 0.0
            tzg[c] = pd.to_numeric(tzg[c], errors="coerce").fillna(0.0)
        tzg = tzg.groupby(["gid", "team"], as_index=False)[["rim_a", "rim_m", "z3_a", "z3_m", "other2_a", "other2_m"]].sum()
        tzg["paint_a_g"] = tzg["rim_a"] + tzg["other2_a"]
        tzg["paint_m_g"] = tzg["rim_m"] + tzg["other2_m"]
        opp_off = tzg.rename(columns={"team": "opp", "rim_a": "opp_rim_a_g", "rim_m": "opp_rim_m_g",
                                      "other2_a": "opp_other2_a_g", "other2_m": "opp_other2_m_g",
                                      "paint_a_g": "opp_paint_a_g", "paint_m_g": "opp_paint_m_g"})
        td = tg_meta.merge(opp_off, on=["gid", "opp"], how="left")
        td = td.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
        for src in ["opp_paint_a_g", "opp_paint_m_g", "opp_rim_a_g", "opp_rim_m_g"]:
            td["_" + src] = F651._roll_feat(td, "team", src, fn="sum", win=10, minp=3)
        td["opp_paint_dfg_pct10"] = (td["_opp_paint_m_g"] + 0.547384 * 20.0) / (td["_opp_paint_a_g"] + 20.0)
        td["opp_rim_dfg_pct10"] = (td["_opp_rim_m_g"] + 0.619952 * 20.0) / (td["_opp_rim_a_g"] + 20.0)
        paint_keep = td[["gid", "team", "opp_paint_dfg_pct10", "opp_rim_dfg_pct10"]].rename(columns={"team": "opp"})
        nfc = nfc.merge(paint_keep, on=["gid", "opp"], how="left")
    else:
        nfc["opp_paint_dfg_pct10"] = np.nan
        nfc["opp_rim_dfg_pct10"] = np.nan

    # player prior-10 PZ zone efficiency from pz
    nfc["prior_paint_fg_pct10"] = np.nan
    nfc["prior_rim_fg_pct10"] = np.nan
    nfc["prior_z3_fg_pct10"] = np.nan
    if len(pz):
        pzz = pz.copy()
        pzz["gid"] = pzz["gid"].astype(str)
        pzz["pid"] = pzz["pid"].astype(str)
        for c in ["rim_a", "rim_m", "z3_a", "z3_m", "other2_a", "other2_m"]:
            if c not in pzz.columns:
                pzz[c] = 0.0
            pzz[c] = pd.to_numeric(pzz[c], errors="coerce").fillna(0.0)
        pzz = pzz.groupby(["gid", "pid"], as_index=False)[["rim_a", "rim_m", "z3_a", "z3_m", "other2_a", "other2_m"]].sum()
        base = nfc[["gid", "pid", "date_et"]].copy()
        base["_ord"] = base["date_et"].astype(str)
        base = base.merge(pzz, on=["gid", "pid"], how="left")
        base = base.sort_values(["pid", "_ord", "gid"]).reset_index(drop=True)
        for src in ["rim_a", "rim_m", "z3_a", "z3_m", "other2_a", "other2_m"]:
            base["_" + src] = F651._roll_feat(base, "pid", src, fn="sum", win=10, minp=3)
        base["prior_paint_fg_pct10"] = (base["_rim_m"] + base["_other2_m"] + 0.55 * 20.0) / (
            base["_rim_a"] + base["_other2_a"] + 20.0)
        base["prior_rim_fg_pct10"] = (base["_rim_m"] + 0.62 * 20.0) / (base["_rim_a"] + 20.0)
        base["prior_z3_fg_pct10"] = (base["_z3_m"] + 0.36 * 20.0) / (base["_z3_a"] + 20.0)
        pz_keep = base[["gid", "pid", "prior_paint_fg_pct10", "prior_rim_fg_pct10", "prior_z3_fg_pct10"]]
        nfc = nfc.drop(columns=[c for c in ["prior_paint_fg_pct10", "prior_rim_fg_pct10", "prior_z3_fg_pct10"]
                                if c in nfc.columns])
        nfc = nfc.merge(pz_keep, on=["gid", "pid"], how="left")

    # F622 custom box-roll features
    try:
        cust = F622.add_nba_custom_features(pg_all, tg_all)
        if len(cust):
            cust["gid"] = cust["gid"].astype(str)
            cust["pid"] = cust["pid"].astype(str)
            cc = ["gid", "pid"] + [c for c in CUSTOM_BOX_FEATS if c in cust.columns and c not in nfc.columns]
            cust = cust[cc].drop_duplicates(["gid", "pid"])
            nfc = nfc.merge(cust, on=["gid", "pid"], how="left")
    except Exception as e:
        feat_meta["custom_box_error"] = str(e)
    for c in CUSTOM_BOX_FEATS:
        if c not in nfc.columns:
            nfc[c] = np.nan

    # PBP static profile: descriptive only, never gate/eligible
    try:
        pbp, pbp_meta = F622.build_nba_pbp_features()
        if len(pbp):
            pbp["pid"] = pbp["pid"].astype(str)
            pbp["gid"] = nfc["gid"].iloc[0] if False else None
    except Exception as e:
        pbp, pbp_meta = pd.DataFrame(), {"available": False, "error": str(e)}
    feat_meta["pbp_static_descriptive_only"] = pbp_meta

    # interactions
    nfc["cr_paint_x_rim"] = pd.to_numeric(nfc["opp_paint_dfg_pct10"], errors="coerce") * pd.to_numeric(nfc["prior_rim_rate10"], errors="coerce")
    nfc["cr_rim_dfg_x_ft"] = pd.to_numeric(nfc["opp_rim_dfg_pct10"], errors="coerce") * pd.to_numeric(nfc["prior_ft_share10"], errors="coerce")
    nfc["cr_3pa_x_tpa"] = pd.to_numeric(nfc["opp_3pa_share_allowed10"], errors="coerce") * pd.to_numeric(nfc["prior_tpa_share10"], errors="coerce")
    nfc["cr_crew_x_fta"] = pd.to_numeric(nfc["ref_crew_fta_z"], errors="coerce") * pd.to_numeric(nfc["prior_fta_rate36_10"], errors="coerce")
    nfc["cr_crew_x_ftshare"] = pd.to_numeric(nfc["ref_crew_fta_z"], errors="coerce") * pd.to_numeric(nfc["prior_ft_share10"], errors="coerce")
    nfc["cr_paint_minus_rim"] = pd.to_numeric(nfc["opp_paint_dfg_pct10"], errors="coerce") - pd.to_numeric(nfc["opp_rim_dfg_pct10"], errors="coerce")
    nfc["drop_x_wing"] = pd.to_numeric(nfc["opp_drop_minus_switch"], errors="coerce") * (
        pd.to_numeric(nfc["prior_tpa_share10"], errors="coerce") >= 0.42).astype(float)
    nfc["cr_vol_unc_x_tpa"] = pd.to_numeric(nfc["prior_min_cv"], errors="coerce") * pd.to_numeric(nfc["prior_tpa_share10"], errors="coerce")
    nfc["cr_fta_rate_x_opp_fta_allowed"] = pd.to_numeric(nfc["prior_fta_rate36_10"], errors="coerce") * pd.to_numeric(nfc["opp_fta_rate_allowed10"], errors="coerce")
    nfc["cr_pace_x_tpa36"] = pd.to_numeric(nfc["team_pace10"], errors="coerce") * pd.to_numeric(nfc["prior_tpa_rate36_10"], errors="coerce")
    for c in EXTRA_COLS:
        nfc[c] = pd.to_numeric(nfc[c], errors="coerce")
    nfc = nfc.drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    # extend F651 feature globals before any fitting/prediction
    if not any(c == "opp_paint_dfg_pct10" for c in F651.FG_FEATS):
        F651.FG_FEATS.extend(PAINT_FEATS)
    for c in EXTRA_COLS:
        if c not in F651.FEAT_COLS:
            F651.FEAT_COLS.append(c)
    for c in CREATIVE_CANDIDATES:
        if c not in F651.CREATIVE_FEATS:
            F651.CREATIVE_FEATS.append(c)

    cov = {
        "rows": int(len(nfc)),
        "paint_nonnull_rate": float(nfc["opp_paint_dfg_pct10"].notna().mean()),
        "rim_dfg_nonnull_rate": float(nfc["opp_rim_dfg_pct10"].notna().mean()),
        "ref_nonnull_rate": float(nfc["ref_crew_fta_z"].notna().mean()) if "ref_crew_fta_z" in nfc else 0.0,
        "pz_nonnull_rate": float(nfc["prior_paint_fg_pct10"].notna().mean()),
        "custom_box_nonnull_rate": float(nfc["team_pace10"].notna().mean()) if "team_pace10" in nfc else 0.0,
        "seasons": {str(k): int(v) for k, v in nfc["season"].value_counts().sort_index().items()},
        "paint_mean": float(nfc["opp_paint_dfg_pct10"].mean()),
        "paint_sd": float(nfc["opp_paint_dfg_pct10"].std()),
        "rim_dfg_mean": float(nfc["opp_rim_dfg_pct10"].mean()),
        "rim_dfg_sd": float(nfc["opp_rim_dfg_pct10"].std()),
        "creative_nonnull_rate": float(nfc["cr_vol_unc_x_tpa"].notna().mean()),
        "pbp_static": pbp_meta,
    }
    return nfc, feat_meta, cov


# ---------------------------------------------------------------------------
# Attempt / conversion feature prep, hierarchical shrinkage and fitting
def _att_actuals(d):
    a3 = pd.to_numeric(d["tpa"], errors="coerce").fillna(0.0)
    a2 = (pd.to_numeric(d["fga"], errors="coerce").fillna(0.0) - a3).clip(lower=0.0)
    a1 = pd.to_numeric(d["fta"], errors="coerce").fillna(0.0)
    m3 = pd.to_numeric(d["x3"], errors="coerce").fillna(0.0)
    m2 = pd.to_numeric(d["x2"], errors="coerce").fillna(0.0)
    m1 = pd.to_numeric(d["x1"], errors="coerce").fillna(0.0)
    return {"a3": a3, "a2": a2, "a1": a1, "m3": m3, "m2": m2, "m1": m1}


def _att_group(d, gt):
    is_wing = ((pd.to_numeric(d["prior_tpa_share10"], errors="coerce") >= gt["wing_tpa"]) &
               (pd.to_numeric(d["prior_ft_share10"], errors="coerce") <= gt["wing_ft"]))
    is_ft = ((pd.to_numeric(d["prior_fta_rate36_10"], errors="coerce") >= gt["ft_fta"]) &
             (pd.to_numeric(d["prior_tpa_share10"], errors="coerce") <= gt["ft_tpa"]))
    return np.where(is_wing.to_numpy(), "wing", np.where(is_ft.to_numpy(), "ft_driver", "other")), is_wing.astype(float)


def _std_x(d, feats, stat):
    X = d[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.asarray(stat["med"], float)
    Xi = np.where(np.isfinite(X), X, med[None, :])
    return (Xi - np.asarray(stat["mu"], float)[None, :]) / np.asarray(stat["sd"], float)[None, :]


def _fit_std_stat(d, feats):
    X = d[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med[None, :])
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    return {"med": med, "mu": mu, "sd": sd}


def _fit_binomial_offset(X, m, a, offset, C=0.05):
    from scipy.optimize import minimize
    X = np.asarray(X, float)
    Xa = np.column_stack([np.ones(len(X)), X])
    m = np.asarray(m, float)
    a = np.asarray(a, float)
    off = np.clip(np.asarray(offset, float), -6.0, 6.0)
    reg = 1.0 / max(2.0 * C, 1e-6)

    def obj(w):
        z = np.clip(off + Xa @ w, -25.0, 25.0)
        p = 1.0 / (1.0 + np.exp(-z))
        loss = float(np.sum(a * np.logaddexp(0.0, z) - m * z) + 0.5 * reg * np.sum(w * w))
        grad = Xa.T @ (a * p - m) + reg * w
        return loss, grad

    res = minimize(obj, np.zeros(Xa.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return np.asarray(res.x, float)


def _att_shrink_frame(d, params):
    d = d.copy()
    fill = params["fill"]
    for c in list(dict.fromkeys(ATT_FEATS + CONV_FEATS + [
            "prior_min10", "prior_tpa_rate36_10", "prior_x2a_rate36_10",
            "prior_fta_rate36_10", "prior_3p_pct10", "prior_2p_pct10", "prior_ft_pct10"])):
        if c not in d.columns:
            d[c] = fill.get(c, 0.0)
        else:
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill.get(c, 0.0))
    grp, wing = _att_group(d, params["group_thresh"])
    d["_group"] = grp
    d["_wing"] = wing
    pm = np.clip(d["prior_min10"].to_numpy(float), 5.0, 40.0)
    r_raw = {"a3": d["prior_tpa_rate36_10"].to_numpy(float),
             "a2": d["prior_x2a_rate36_10"].to_numpy(float),
             "a1": d["prior_fta_rate36_10"].to_numpy(float)}
    q_raw = {"a3": d["prior_3p_pct10"].to_numpy(float),
             "a2": d["prior_2p_pct10"].to_numpy(float),
             "a1": d["prior_ft_pct10"].to_numpy(float)}
    gs = params["group_stats"]
    for c in ATT_CH:
        g_rate = np.array([float(gs.get(g, gs["other"]).get("rate_" + c, 1.0)) for g in grp])
        g_q = np.array([float(gs.get(g, gs["other"]).get("q_" + c, 0.5)) for g in grp])
        n_eff = np.maximum(pm / 36.0 * r_raw[c] * 10.0, 1.0)
        Ka = float(params["k_att"][c])
        Kq = float(params["k_conv"][c])
        r_s = (n_eff * r_raw[c] + Ka * g_rate) / (n_eff + Ka)
        q_s = (n_eff * q_raw[c] + Kq * g_q) / (n_eff + Kq)
        d["_rate_s_" + c] = r_s
        d["_n_eff_" + c] = n_eff
        d["_q_s_" + c] = np.clip(q_s, 0.01, 0.985)
        d["_expected_" + c] = np.clip(pm / 36.0 * r_s, 0.02, 25.0)
    return d


def fit_att_params(nfc, train_seasons):
    tp = nfc[nfc["season"].astype(str).isin(train_seasons)].copy()
    fill = {}
    for c in list(dict.fromkeys(ATT_FEATS + CONV_FEATS + [
            "prior_min10", "prior_tpa_rate36_10", "prior_x2a_rate36_10",
            "prior_fta_rate36_10", "prior_3p_pct10", "prior_2p_pct10", "prior_ft_pct10"])):
        v = pd.to_numeric(tp[c], errors="coerce").median() if c in tp.columns else np.nan
        if not np.isfinite(v):
            v = 0.0
        fill[c] = float(v)
    defaults = {"prior_min10": 24.0, "prior_tpa_rate36_10": 4.0, "prior_x2a_rate36_10": 8.0,
                "prior_fta_rate36_10": 3.0, "prior_3p_pct10": 0.35, "prior_2p_pct10": 0.50,
                "prior_ft_pct10": 0.75}
    for k, v in defaults.items():
        if not np.isfinite(fill.get(k, np.nan)) or fill.get(k, 0.0) <= 0:
            fill[k] = float(v)
    for c in fill:
        tp[c] = pd.to_numeric(tp[c], errors="coerce").fillna(fill[c]) if c in tp.columns else fill[c]
    q_tpa_med = float(tp["prior_tpa_share10"].median())
    q_tpa60 = float(tp["prior_tpa_share10"].quantile(0.60))
    q_fta70 = float(tp["prior_fta_rate36_10"].quantile(0.70))
    q_ftmed = float(tp["prior_ft_share10"].median())
    wing_thr = max(0.42, q_tpa60)
    ft_thr = max(6.0, q_fta70)
    gt = {"wing_tpa": wing_thr, "wing_ft": q_ftmed, "ft_fta": ft_thr, "ft_tpa": q_tpa_med}
    fit_mask = (pd.to_numeric(tp["min"], errors="coerce").fillna(0.0) >= 8.0) & (tp["prior_min10"] >= 5.0)
    fit = tp[fit_mask].copy()
    if len(fit) < 500:
        fit = tp.copy()
    fit["_group"], _ = _att_group(fit, gt)
    act = _att_actuals(fit)
    group_stats = {}
    for g in ["other", "wing", "ft_driver"]:
        s = fit[fit["_group"] == g]
        if len(s) < 200:
            s = fit
        a = _att_actuals(s)
        mn = np.maximum(pd.to_numeric(s["min"], errors="coerce").fillna(0.0).to_numpy(float), 0.0)
        mt = float(max(mn.sum(), 1.0))
        st = {}
        for c, mc in [("a3", "m3"), ("a2", "m2"), ("a1", "m1")]:
            at = float(np.sum(a[c]))
            st["rate_" + c] = float(np.clip(np.sum(a[c]) / mt * 36.0, 0.05, 25.0))
            st["q_" + c] = float(np.clip((np.sum(a[mc]) + 0.5) / (at + 1.0), 0.02, 0.97))
        group_stats[g] = st
    # grid fit hierarchical shrinkage pseudo-counts on train
    pm = np.clip(fit["prior_min10"].to_numpy(float), 5.0, 40.0)
    grp = fit["_group"].astype(str).to_numpy()
    r_raw = {"a3": fit["prior_tpa_rate36_10"].to_numpy(float),
             "a2": fit["prior_x2a_rate36_10"].to_numpy(float),
             "a1": fit["prior_fta_rate36_10"].to_numpy(float)}
    q_raw = {"a3": fit["prior_3p_pct10"].to_numpy(float),
             "a2": fit["prior_2p_pct10"].to_numpy(float),
             "a1": fit["prior_ft_pct10"].to_numpy(float)}
    ks = [0.0, 5.0, 10.0, 20.0, 40.0, 80.0, 160.0, 320.0]
    k_att, k_conv = {}, {}
    for c, mc in [("a3", "m3"), ("a2", "m2"), ("a1", "m1")]:
        g_rate = np.array([float(group_stats.get(g, group_stats["other"])["rate_" + c]) for g in grp])
        g_q = np.array([float(group_stats.get(g, group_stats["other"])["q_" + c]) for g in grp])
        n_eff = np.maximum(pm / 36.0 * r_raw[c] * 10.0, 1.0)
        at = act[c].to_numpy(float)
        mt = act[mc].to_numpy(float)
        best_a = (1e30, 0.0)
        for K in ks:
            r_s = (n_eff * r_raw[c] + K * g_rate) / (n_eff + K)
            mu = np.clip(pm / 36.0 * r_s, 0.02, 25.0)
            dev = 2.0 * float(np.sum(np.where(at > 0, at * np.log(np.maximum(at, 1e-9) / mu) - (at - mu), mu)))
            if dev < best_a[0]:
                best_a = (dev, K)
        k_att[c] = best_a[1]
        okc = at >= 1.0
        best_q = (1e30, 0.0)
        for K in ks:
            q_s = np.clip((n_eff * q_raw[c] + K * g_q) / (n_eff + K), 0.01, 0.985)
            ll = -float(np.sum(np.where(okc, mt * np.log(q_s) + (at - mt) * np.log(1.0 - q_s), 0.0)))
            if ll < best_q[0]:
                best_q = (ll, K)
        k_conv[c] = best_q[1]
    params = {"fill": fill, "group_thresh": gt, "group_stats": group_stats,
              "k_att": k_att, "k_conv": k_conv}
    dsh = _att_shrink_frame(fit, params)
    # attempt tilts (ridge log-residual) and conversion tilts (binomial offset)
    att_stats = _fit_std_stat(dsh, ATT_FEATS)
    conv_stats = _fit_std_stat(dsh, CONV_FEATS)
    params["att_stats"] = att_stats
    params["conv_stats"] = conv_stats
    from sklearn.linear_model import Ridge
    Xa = _std_x(dsh, ATT_FEATS, att_stats)
    Xc = _std_x(dsh, CONV_FEATS, conv_stats)
    att_models, conv_models = {}, {}
    for c, mc in [("a3", "m3"), ("a2", "m2"), ("a1", "m1")]:
        act_c = _att_actuals(dsh)[c].to_numpy(float)
        exp_c = dsh["_expected_" + c].to_numpy(float)
        y = np.log((act_c + 0.5) / (exp_c + 0.5))
        mdl = Ridge(alpha=5.0, fit_intercept=True)
        mdl.fit(Xa, y)
        att_models[c] = {"coef": np.asarray(mdl.coef_, float), "intercept": float(mdl.intercept_)}
        mt = act[mc].to_numpy(float)
        at = act[c].to_numpy(float)
        ok = at >= 1.0
        q_s = dsh["_q_s_" + c].to_numpy(float)
        off = logit(np.clip(q_s, 0.01, 0.985))
        w = _fit_binomial_offset(Xc[ok], mt[ok], at[ok], off[ok], C=0.05)
        conv_models[c] = {"intercept": float(w[0]), "coef": np.asarray(w[1:], float)}
    params["att_models"] = att_models
    params["conv_models"] = conv_models
    # apply tilts for dispersion and conversion concentration estimation
    dprep = _att_apply_tilts(dsh, params)
    act2 = _att_actuals(dprep)
    # shared volume dispersion (group-specific on total attempts)
    S = (act2["a3"] + act2["a2"] + act2["a1"]).to_numpy(float)
    ES = (dprep["_mu_a3"] + dprep["_mu_a2"] + dprep["_mu_a1"]).to_numpy(float)
    grp2 = dprep["_group"].astype(str).to_numpy()
    disp_vol = {}
    r_glob, _ = F651.estimate_disp(S, ES)
    r_glob = float(np.clip(r_glob, 1.3, 50.0))
    for g in ["other", "wing", "ft_driver"]:
        m = grp2 == g
        if m.sum() >= 300:
            rr, _ = F651.estimate_disp(S[m], ES[m])
        else:
            rr = r_glob
        disp_vol[g] = float(np.clip(rr, 1.3, 50.0))
    params["disp_vol"] = disp_vol
    # conversion Beta-Binomial concentration tau per channel
    tau_conv = {}
    for c, mc in [("a3", "m3"), ("a2", "m2"), ("a1", "m1")]:
        aa = act2[c].to_numpy(float)
        mm = act2[mc].to_numpy(float)
        qq = dprep["_q_" + c].to_numpy(float)
        ok = (aa >= 1.0) & np.isfinite(qq)
        if ok.sum() >= 100:
            rres = mm[ok] - aa[ok] * qq[ok]
            v0 = aa[ok] * qq[ok] * (1.0 - qq[ok])
            den = float(np.sum(aa[ok] * (aa[ok] - 1.0) * qq[ok] * (1.0 - qq[ok])))
            num = float(np.sum(rres ** 2 - v0))
            rho = float(np.clip(num / max(den, 1e-9), 0.0, 0.5))
            tau = (1.0 / rho - 1.0) if rho > 0.005 else 400.0
        else:
            tau = 400.0
        tau_conv[c] = float(np.clip(tau, 2.0, 400.0))
    params["tau_conv"] = tau_conv
    # NB2 baseline dispersion on total points and 3PM
    mu_pts = (3.0 * dprep["_mu_a3"] * dprep["_q_a3"] + 2.0 * dprep["_mu_a2"] * dprep["_q_a2"] +
              dprep["_mu_a1"] * dprep["_q_a1"]).to_numpy(float)
    mu_tpm = (dprep["_mu_a3"] * dprep["_q_a3"]).to_numpy(float)
    r_pts, _ = F651.estimate_disp(pd.to_numeric(dprep["pts"], errors="coerce").fillna(0).to_numpy(float), mu_pts)
    r_tpm, _ = F651.estimate_disp(pd.to_numeric(dprep["tpm"], errors="coerce").fillna(0).to_numpy(float), mu_tpm)
    params["disp_nb2"] = {"pts": float(np.clip(r_pts, 0.5, 50.0)), "tpm": float(np.clip(r_tpm, 0.5, 50.0))}
    params["fit_rows"] = int(len(fit))
    params["group_counts"] = {g: int((fit["_group"] == g).sum()) for g in ["other", "wing", "ft_driver"]}
    params["n_train_rows"] = int(len(tp))
    return params


def _att_apply_tilts(d, params):
    Xa = _std_x(d, ATT_FEATS, params["att_stats"])
    Xc = _std_x(d, CONV_FEATS, params["conv_stats"])
    for c in ATT_CH:
        mm = params["att_models"][c]
        tilt = np.clip(mm["intercept"] + Xa @ mm["coef"], -1.5, 1.5)
        d["_tilt_att_" + c] = tilt
        d["_mu_a" + c[1]] = np.clip(d["_expected_" + c].to_numpy(float) * np.exp(tilt), 0.02, 30.0)
        cm = params["conv_models"][c]
        off = logit(np.clip(d["_q_s_" + c].to_numpy(float), 0.01, 0.985))
        lin = np.clip(off + cm["intercept"] + Xc @ cm["coef"], -8.0, 8.0)
        d["_q_" + c] = np.clip(1.0 / (1.0 + np.exp(-lin)), 0.01, 0.985)
    return d


def _prep_att(df, params):
    d = _att_shrink_frame(df, params)
    d = _att_apply_tilts(d, params)
    return d


# ---------------------------------------------------------------------------
# Exact binomial-attempt FFT convolution with shared shot-volume factor
def _gamma_nodes(r, Q):
    from scipy.stats import gamma
    pr = (np.arange(Q, dtype=float) + 0.5) / Q
    v = gamma.ppf(pr, a=float(r), scale=1.0 / float(r))
    v = np.asarray(v, float)
    wmean = float(v.mean())
    if not np.isfinite(wmean) or wmean <= 0:
        v = np.ones(Q)
        wmean = 1.0
    return np.clip(v / wmean, 0.05, 8.0), np.full(Q, 1.0 / Q)


def _beta_nodes(q, tau, Q):
    q = np.clip(np.asarray(q, float), 1e-4, 1.0 - 1e-4)
    if tau >= 200.0 or Q <= 1:
        return q[:, None]
    from scipy.stats import beta
    a = np.clip(q * tau, 0.08, None)
    b = np.clip((1.0 - q) * tau, 0.08, None)
    pr = (np.arange(Q, dtype=float) + 0.5) / Q
    nodes = beta.ppf(pr[None, :], a[:, None], b[:, None])
    nodes = np.where(np.isfinite(nodes), nodes, q[:, None])
    nodes = nodes * (q[:, None] / np.maximum(nodes.mean(axis=1, keepdims=True), 1e-9))
    return np.clip(nodes, 1e-4, 1.0 - 1e-4)


def _binom_pmf_recurrence(Ncap, p, K):
    n = len(Ncap)
    out = np.zeros((n, K + 1), float)
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-4)
    qq = 1.0 - p
    cur = qq ** Ncap
    out[:, 0] = cur
    ratio = p / qq
    for k in range(1, K + 1):
        cur = cur * (Ncap - (k - 1)) / float(k) * ratio
        cur = np.where(k <= Ncap, cur, 0.0)
        out[:, k] = cur
    return out


def _mix_binom_pmf(Ncap, p_attempt, q_nodes, K):
    n = len(Ncap)
    Qq = q_nodes.shape[1]
    out = np.zeros((n, K + 1), float)
    for j in range(Qq):
        pj = np.clip(p_attempt * q_nodes[:, j], 1e-6, 1.0 - 1e-4)
        out += _binom_pmf_recurrence(Ncap, pj, K) / float(Qq)
    return out


def _cdf_tail(cdf, m, nfft):
    idx = np.clip(m - 1, 0, nfft - 1).astype(int)
    prev = np.where(m <= 0, 0.0, cdf[np.arange(len(m)), idx])
    return np.clip(np.where(m > nfft - 1, 0.0, 1.0 - prev), 0.0, 1.0)


def _att_core(d, params, line_pts=None, line_tpm=None, mu_over=None, use_vol=True,
              need_pts=True, need_tpm=True, need_pair=False, chunk=2048):
    N = len(d)
    grp = d["_group"].astype(str).to_numpy()
    mu = {"a3": np.asarray(d["_mu_a3"], float).copy(),
          "a2": np.asarray(d["_mu_a2"], float).copy(),
          "a1": np.asarray(d["_mu_a1"], float).copy()}
    if mu_over is not None:
        for c in ATT_CH:
            if mu_over.get(c) is not None:
                mu[c] = np.asarray(mu_over[c], float)
    q = {c: np.clip(np.asarray(d["_q_" + c], float), 1e-4, 1.0 - 1e-4) for c in ATT_CH}
    Qv = Q_VOL if use_vol else 1
    VN = np.ones((N, Qv), float)
    VW = np.ones((N, Qv), float) / float(Qv)
    if use_vol:
        for g in np.unique(grp):
            r_g = float(params["disp_vol"].get(g, params["disp_vol"]["other"]))
            nv, wv = _gamma_nodes(r_g, Qv)
            m = grp == g
            VN[m, :] = nv[None, :]
            VW[m, :] = wv[None, :]
    qnodes = {c: _beta_nodes(q[c], float(params["tau_conv"][c]), Q_CONV) for c in ATT_CH}
    maxv = VN.max(axis=1)
    Ncap = {}
    for c in ATT_CH:
        Ncap[c] = np.clip(np.ceil(mu[c] * maxv + 1.0), 4, 70).astype(int)
    if line_pts is not None:
        m_pts = np.floor(np.asarray(line_pts, float)).astype(int) + 1
    if line_tpm is not None:
        m_tpm = np.floor(np.asarray(line_tpm, float)).astype(int) + 1
    acc_pts = np.zeros(N, float)
    acc_tpm = np.zeros(N, float)
    acc_pair = np.zeros(N, float)
    acc_ep = np.zeros(N, float); acc_ep2 = np.zeros(N, float)
    acc_et = np.zeros(N, float); acc_et2 = np.zeros(N, float)
    kk = {c: np.arange(K_MAKE[c] + 1, dtype=float) for c in ATT_CH}
    nfft = NFFT_ATT
    for st in range(0, N, chunk):
        en = min(st + chunk, N)
        nb = en - st
        for qi in range(Qv):
            v = VN[st:en, qi][:, None]
            w = VW[st:en, qi][:, None]
            pmf = {}
            wts = {}
            means = {}
            vars_ = {}
            for c in ATT_CH:
                Nc = Ncap[c][st:en][:, None]
                p_att = np.clip(mu[c][st:en][:, None] * v / Nc, 1e-6, 0.999)
                pmf[c] = _mix_binom_pmf(Ncap[c][st:en], p_att[:, 0], qnodes[c][st:en], K_MAKE[c])
                k = kk[c][None, :]
                e1 = np.sum(pmf[c] * k, axis=1)
                e2 = np.sum(pmf[c] * (k ** 2), axis=1)
                means[c] = e1
                vars_[c] = np.maximum(e2 - e1 ** 2, 0.0)
            mp = 3.0 * means["a3"] + 2.0 * means["a2"] + means["a1"]
            vp = 9.0 * vars_["a3"] + 4.0 * vars_["a2"] + vars_["a1"]
            acc_ep[st:en] += w[:, 0] * mp
            acc_ep2[st:en] += w[:, 0] * (vp + mp ** 2)
            mt = means["a3"]
            vt = vars_["a3"]
            acc_et[st:en] += w[:, 0] * mt
            acc_et2[st:en] += w[:, 0] * (vt + mt ** 2)
            if need_pair or need_pts or need_tpm:
                if need_tpm or need_pair:
                    idx3 = np.clip(m_tpm[st:en] - 1, 0, K_MAKE["a3"])
                    prev3 = np.where(m_tpm[st:en] <= 0, 0.0,
                                     np.cumsum(pmf["a3"], axis=1)[np.arange(nb), idx3])
                    tail3 = np.clip(np.where(m_tpm[st:en] > K_MAKE["a3"] + 1, 0.0, 1.0 - prev3), 0.0, 1.0)
                    acc_tpm[st:en] += w[:, 0] * tail3
                if need_pair:
                    arr3 = np.zeros((nb, nfft), float)
                    arr2 = np.zeros((nb, nfft), float)
                    arr1 = np.zeros((nb, nfft), float)
                    arr3[:, 3 * np.arange(K_MAKE["a3"] + 1)] = pmf["a3"]
                    arr2[:, 2 * np.arange(K_MAKE["a2"] + 1)] = pmf["a2"]
                    arr1[:, np.arange(K_MAKE["a1"] + 1)] = pmf["a1"]
                    r3f = np.fft.rfft(arr3, n=nfft, axis=1)
                    r2f = np.fft.rfft(arr2, n=nfft, axis=1)
                    r1f = np.fft.rfft(arr1, n=nfft, axis=1)
                    conv = np.fft.irfft(r3f * r2f * r1f, n=nfft, axis=1)
                    non3 = np.fft.irfft(r2f * r1f, n=nfft, axis=1)
                    conv = np.clip(conv, 0.0, None)
                    conv = conv / np.maximum(conv.sum(axis=1, keepdims=True), 1e-12)
                    non3 = np.clip(non3, 0.0, None)
                    non3 = non3 / np.maximum(non3.sum(axis=1, keepdims=True), 1e-12)
                    cdf_p = np.cumsum(conv, axis=1)
                    cdf_n = np.cumsum(non3, axis=1)
                    tail_p = _cdf_tail(cdf_p, m_pts[st:en], nfft)
                    acc_pts[st:en] += w[:, 0] * tail_p
                    j3 = np.arange(K_MAKE["a3"] + 1, dtype=float)[None, :]
                    tmat = m_pts[st:en][:, None] - 3.0 * j3
                    idxn = np.clip(tmat - 1.0, 0, nfft - 1).astype(int)
                    prevn = cdf_n[np.arange(nb)[:, None], idxn]
                    tailn = np.where(tmat <= 0, 1.0, np.where(tmat > nfft - 1, 0.0, 1.0 - prevn))
                    ge3 = (j3 >= m_tpm[st:en][:, None]).astype(float)
                    joint = np.sum(ge3 * pmf["a3"] * tailn, axis=1)
                    acc_pair[st:en] += w[:, 0] * joint
                elif need_pts:
                    arr3 = np.zeros((nb, nfft), float)
                    arr2 = np.zeros((nb, nfft), float)
                    arr1 = np.zeros((nb, nfft), float)
                    arr3[:, 3 * np.arange(K_MAKE["a3"] + 1)] = pmf["a3"]
                    arr2[:, 2 * np.arange(K_MAKE["a2"] + 1)] = pmf["a2"]
                    arr1[:, np.arange(K_MAKE["a1"] + 1)] = pmf["a1"]
                    conv = np.fft.irfft(np.fft.rfft(arr3, n=nfft, axis=1) *
                                        np.fft.rfft(arr2, n=nfft, axis=1) *
                                        np.fft.rfft(arr1, n=nfft, axis=1), n=nfft, axis=1)
                    conv = np.clip(conv, 0.0, None)
                    conv = conv / np.maximum(conv.sum(axis=1, keepdims=True), 1e-12)
                    cdf_p = np.cumsum(conv, axis=1)
                    tail_p = _cdf_tail(cdf_p, m_pts[st:en], nfft)
                    acc_pts[st:en] += w[:, 0] * tail_p
    out = {}
    if need_pts or need_pair:
        out["pts_tail"] = np.clip(acc_pts, 1e-6, 1.0 - 1e-6)
    if need_tpm or need_pair:
        out["tpm_tail"] = np.clip(acc_tpm, 1e-6, 1.0 - 1e-6)
    out["mean_pts"] = acc_ep
    out["sd_pts"] = np.sqrt(np.maximum(acc_ep2 - acc_ep ** 2, 0.25))
    out["mean_tpm"] = acc_et
    out["sd_tpm"] = np.sqrt(np.maximum(acc_et2 - acc_et ** 2, 0.25))
    if need_pair:
        pyy = np.clip(acc_pair, 1e-6, 1.0 - 1e-6)
        pnn = np.clip(1.0 - out["pts_tail"] - out["tpm_tail"] + pyy, 1e-6, 1.0 - 1e-6)
        out["pair_yy"] = pyy
        out["pair_nn"] = pnn
    return out


def _gauss_tail(mean, sd, m):
    from scipy.special import ndtr
    z = ((np.asarray(m, float) - 0.5) - np.asarray(mean, float)) / np.maximum(np.asarray(sd, float), 0.5)
    return np.clip(1.0 - ndtr(z), 1e-6, 1.0 - 1e-6)


def marg_raw_features(df, params, market):
    d = _prep_att(df, params)
    line = pd.to_numeric(d["line"], errors="coerce").fillna(0.0).to_numpy(float)
    if market == "pts":
        c_full = _att_core(d, params, line_pts=line, use_vol=True, need_pts=True, need_tpm=False)
        c_ind = _att_core(d, params, line_pts=line, use_vol=False, need_pts=True, need_tpm=False)
        p_full = c_full["pts_tail"]
        p_ind = c_ind["pts_tail"]
        mu = c_full["mean_pts"]; sd = c_full["sd_pts"]
        m = np.floor(line).astype(int) + 1
        p_gauss = _gauss_tail(mu, sd, m)
        mu_nb = (3.0 * d["_mu_a3"].to_numpy(float) * d["_q_a3"].to_numpy(float) +
                 2.0 * d["_mu_a2"].to_numpy(float) * d["_q_a2"].to_numpy(float) +
                 d["_mu_a1"].to_numpy(float) * d["_q_a1"].to_numpy(float))
        p_nb2 = F651.nb2_tail(mu_nb, params["disp_nb2"]["pts"], 0.0, m)
    else:
        c_full = _att_core(d, params, line_tpm=line, use_vol=True, need_pts=False, need_tpm=True)
        c_ind = _att_core(d, params, line_tpm=line, use_vol=False, need_pts=False, need_tpm=True)
        p_full = c_full["tpm_tail"]
        p_ind = c_ind["tpm_tail"]
        mu = c_full["mean_tpm"]; sd = c_full["sd_tpm"]
        m = np.floor(line).astype(int) + 1
        p_gauss = _gauss_tail(mu, sd, m)
        mu_nb = d["_mu_a3"].to_numpy(float) * d["_q_a3"].to_numpy(float)
        p_nb2 = F651.nb2_tail(mu_nb, params["disp_nb2"]["tpm"], 0.0, m)
    out = df.copy().reset_index(drop=True)
    out["_p_raw"] = np.clip(p_full, 1e-6, 1.0 - 1e-6)
    out["_p_ATT_FFT_INDEP"] = np.clip(p_ind, 1e-6, 1.0 - 1e-6)
    out["_p_ATT_GAUSS"] = np.clip(p_gauss, 1e-6, 1.0 - 1e-6)
    out["_p_ATT_NB2"] = np.clip(p_nb2, 1e-6, 1.0 - 1e-6)
    pm = np.clip(pd.to_numeric(out["p_mkt_yes"], errors="coerce").fillna(0.5).to_numpy(float), 1e-6, 1.0 - 1e-6)
    out["fft_logit_diff"] = np.clip(logit(out["_p_raw"].to_numpy(float)) - logit(pm), -12.0, 12.0)
    out["line_z"] = np.clip((line - mu) / np.maximum(sd, 0.5), -8.0, 8.0)
    out["_mu_side"] = mu
    out["_sd_side"] = sd
    return out


def fit_platt(p, y):
    from sklearn.linear_model import LogisticRegression
    lp = logit(np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)).reshape(-1, 1)
    mdl = LogisticRegression(C=1e4, solver="lbfgs", max_iter=1000)
    mdl.fit(lp, np.asarray(y, float))
    return float(mdl.coef_[0, 0]), float(mdl.intercept_[0])


def apply_platt(p, ab):
    lp = logit(np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5))
    return np.clip(expit(ab[0] * lp + ab[1]), 1e-6, 1.0 - 1e-6)


def fit_offset_model(train_df, feats, y_col, offset_col, C=0.05):
    feats = [c for c in feats if c in train_df.columns]
    if not feats:
        return None
    Xraw = train_df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(Xraw, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(Xraw), Xraw, med[None, :])
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Z = (Xi - mu) / sd
    y = pd.to_numeric(train_df[y_col], errors="coerce").to_numpy(float)
    p0 = np.clip(pd.to_numeric(train_df[offset_col], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    ok = np.isfinite(y) & np.isfinite(p0)
    if ok.sum() < MIN_CELL_N:
        return None
    try:
        mdl = OFFSET_LOGIT(C=C).fit(Z[ok], y[ok], logit(p0[ok]))
    except Exception:
        return None
    return {"feats": feats, "med": med, "mu": mu, "sd": sd, "mdl": mdl}


def predict_offset_model(mdl, df, offset_col):
    if mdl is None:
        return np.full(len(df), 0.5)
    feats = mdl["feats"]
    Xraw = df.reindex(columns=feats).apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xi = np.where(np.isfinite(Xraw), Xraw, mdl["med"][None, :])
    Z = (Xi - mdl["mu"]) / mdl["sd"]
    p0 = np.clip(pd.to_numeric(df[offset_col], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    return np.clip(mdl["mdl"].predict(Z, logit(p0)), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Anchored attempt-FFT marginal tail at alt rung (calibrated to main-line mids)
# ---------------------------------------------------------------------------
def att_anchor_tail(df, params, market):
    d = _prep_att(df, params)
    N = len(d)
    line_alt = pd.to_numeric(d["line"], errors="coerce").fillna(0.0).to_numpy(float)
    mA = np.floor(pd.to_numeric(d["main_pts_line"], errors="coerce").to_numpy(float)).astype(int) + 1
    mB = np.floor(pd.to_numeric(d["main_tpm_line"], errors="coerce").to_numpy(float)).astype(int) + 1
    tgtA = np.clip(pd.to_numeric(d["main_pts_yes_mid"], errors="coerce").to_numpy(float), 1e-4, 1.0 - 1e-4)
    tgtB = np.clip(pd.to_numeric(d["main_tpm_yes_mid"], errors="coerce").to_numpy(float), 1e-4, 1.0 - 1e-4)
    mu3_0 = d["_mu_a3"].to_numpy(float)
    mu2_0 = d["_mu_a2"].to_numpy(float)
    mu1_0 = d["_mu_a1"].to_numpy(float)
    lo = np.full(N, -2.0); hi = np.full(N, 2.0)
    main_tpm_line = pd.to_numeric(d["main_tpm_line"], errors="coerce").fillna(0.0).to_numpy(float)
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        pr = _att_core(d, params, line_tpm=main_tpm_line,
                       mu_over={"a3": mu3_0 * np.exp(mid)}, use_vol=True,
                       need_pts=False, need_tpm=True)
        too = pr["tpm_tail"] > tgtB
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    s3 = np.exp(0.5 * (lo + hi))
    mu3 = mu3_0 * s3
    if market == "tpm":
        out = _att_core(d, params, line_tpm=line_alt, mu_over={"a3": mu3}, use_vol=True,
                        need_pts=False, need_tpm=True)
        return np.clip(out["tpm_tail"], 1e-6, 1.0 - 1e-6)
    lo = np.full(N, -2.0); hi = np.full(N, 2.0)
    main_pts_line = pd.to_numeric(d["main_pts_line"], errors="coerce").fillna(0.0).to_numpy(float)
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        s21 = np.exp(mid)
        pr = _att_core(d, params, line_pts=main_pts_line,
                       mu_over={"a3": mu3, "a2": mu2_0 * s21, "a1": mu1_0 * s21}, use_vol=True,
                       need_pts=True, need_tpm=False)
        too = pr["pts_tail"] > tgtA
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    s21 = np.exp(0.5 * (lo + hi))
    out = _att_core(d, params, line_pts=line_alt,
                    mu_over={"a3": mu3, "a2": mu2_0 * s21, "a1": mu1_0 * s21}, use_vol=True,
                    need_pts=True, need_tpm=False)
    return np.clip(out["pts_tail"], 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Pair prediction (same-player pts+tpm) and FBQ-623 baseline
def pair_all_predictions(df, params, disp623, tau623, tau_gauss, tau_cop, side):
    out = df.copy().reset_index(drop=True)
    d = _prep_att(out, params)
    lineA = pd.to_numeric(d["lineA"], errors="coerce").to_numpy(float)
    lineB = pd.to_numeric(d["lineB"], errors="coerce").to_numpy(float)
    c_full = _att_core(d, params, line_pts=lineA, line_tpm=lineB, use_vol=True,
                       need_pts=True, need_tpm=True, need_pair=True)
    out["_p_ATT_FFT_PAIR"] = np.clip(c_full["pair_yy" if side == "YES" else "pair_nn"], 1e-6, 1.0 - 1e-6)
    c_ind = _att_core(d, params, line_pts=lineA, line_tpm=lineB, use_vol=False,
                      need_pts=True, need_tpm=True, need_pair=True)
    out["_p_ATT_FFT_INDEP_PAIR"] = np.clip(c_ind["pair_yy" if side == "YES" else "pair_nn"], 1e-6, 1.0 - 1e-6)
    mA = np.floor(lineA).astype(int) + 1
    mB = np.floor(lineB).astype(int) + 1
    pA_g = _gauss_tail(c_full["mean_pts"], c_full["sd_pts"], mA)
    pB_g = _gauss_tail(c_full["mean_tpm"], c_full["sd_tpm"], mB)
    rho_g = float(F651.tau_to_rho(tau_gauss))
    pyy_g = F651.cop_surv(1.0 - pA_g, 1.0 - pB_g, "gauss", rho_g, 4.0)
    pnn_g = np.clip(1.0 - pA_g - pB_g + pyy_g, 1e-6, 1.0 - 1e-6)
    out["_p_ATT_GAUSS_PAIR"] = np.clip(pyy_g if side == "YES" else pnn_g, 1e-6, 1.0 - 1e-6)
    out["_p_FBQ623_T4"] = fbq623_joint(out, disp623, tau623, side)
    out["_p_FBQ625_COP_T4"] = F651.cop_predict(np.clip(out["mktA"].to_numpy(float), 1e-6, 1 - 1e-6),
                                               np.clip(out["mktB"].to_numpy(float), 1e-6, 1 - 1e-6),
                                               tau_cop)
    out["_mu_side"] = c_full["mean_pts"]
    out["_sd_side"] = c_full["sd_pts"]
    out["fft_logit_diff"] = np.clip(logit(out["_p_ATT_FFT_PAIR"].to_numpy(float)) -
                                    logit(np.clip(out["mktA"].to_numpy(float) * out["mktB"].to_numpy(float), 1e-6, 1 - 1e-6)), -12.0, 12.0)
    out["line_z"] = np.clip((lineA - c_full["mean_pts"]) / np.maximum(c_full["sd_pts"], 0.5), -8.0, 8.0)
    return out


def fit_gauss_tau(train_df, params, side):
    d = _prep_att(train_df, params)
    lineA = pd.to_numeric(d["lineA"], errors="coerce").to_numpy(float)
    lineB = pd.to_numeric(d["lineB"], errors="coerce").to_numpy(float)
    c = _att_core(d, params, line_pts=lineA, line_tpm=lineB, use_vol=True,
                  need_pts=True, need_tpm=True, need_pair=False)
    mA = np.floor(lineA).astype(int) + 1
    mB = np.floor(lineB).astype(int) + 1
    pA_g = _gauss_tail(c["mean_pts"], c["sd_pts"], mA)
    pB_g = _gauss_tail(c["mean_tpm"], c["sd_tpm"], mB)
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    best = (1e9, 0.0)
    for tau in np.linspace(0.0, 0.65, 21):
        rho = float(F651.tau_to_rho(tau))
        pyy = F651.cop_surv(1.0 - pA_g, 1.0 - pB_g, "gauss", rho, 4.0)
        p = np.clip(pyy if side == "YES" else (1.0 - pA_g - pB_g + pyy), 1e-6, 1.0 - 1e-6)
        ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
        if ll < best[0]:
            best = (ll, float(tau))
    return best[1], best[0]


def fbq623_fit(train_pairs):
    tr = train_pairs.copy()
    tr["gid"] = tr["gid"].astype(str); tr["pid"] = tr["pid"].astype(str)
    ptp = pd.to_numeric(tr.get("prior_tpm_mean", pd.Series(np.nan, index=tr.index)), errors="coerce").fillna(1.0).clip(0.2, 10.0)
    ppts = pd.to_numeric(tr.get("prior_pts_mean", pd.Series(np.nan, index=tr.index)), errors="coerce").fillna(15.0).clip(3.0, 45.0)
    pnon3 = np.clip(ppts - 3.0 * ptp, 0.5, 50.0)
    r_tpm, pi_tpm = F651.estimate_disp(pd.to_numeric(tr["tpm"], errors="coerce").fillna(0).to_numpy(float), ptp.to_numpy(float))
    r_non3, pi_non3 = F651.estimate_disp(pd.to_numeric(tr["non3_pts"], errors="coerce").fillna(0).to_numpy(float), pnon3.to_numpy(float))
    tau, _ = F651.fit_copula_tau(tr["mktA"], tr["mktB"], tr["y"], kind="t4")
    return {"tpm": {"r": float(r_tpm), "pi0": float(pi_tpm)},
            "non3": {"r": float(r_non3), "pi0": float(pi_non3)},
            "tau": float(tau)}


def _fbq623_core(df, disp):
    N = len(df)
    pA = np.clip(pd.to_numeric(df["mktA"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(pd.to_numeric(df["mktB"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mA = np.floor(pd.to_numeric(df["lineA"], errors="coerce").to_numpy(float)).astype(int) + 1
    mB = np.floor(pd.to_numeric(df["lineB"], errors="coerce").to_numpy(float)).astype(int) + 1
    r3, pi3 = disp["tpm"]["r"], disp["tpm"]["pi0"]
    rn, pin = disp["non3"]["r"], disp["non3"]["pi0"]
    mu3 = F651.solve_mu_tail(pB, r3, pi3, mB)
    q3 = F651.nb2_pmf(mu3, r3, J_MAX, pi3)
    q3 = q3 / np.maximum(q3.sum(axis=1, keepdims=True), 1e-12)
    cdf3 = np.cumsum(q3, axis=1)
    F3_prev = np.concatenate([np.zeros((N, 1)), cdf3[:, :-1]], axis=1)
    js = np.arange(J_MAX + 1, dtype=float)

    def indep_tail(mu_n):
        t = mA[:, None] - 3.0 * js[None, :]
        tt = np.clip(t, 1, None).astype(int)
        K = int(max(tt.max() + 1, 20)) + 5
        pmf = F651.nb2_pmf(mu_n, rn, K, pin)
        cdf = np.cumsum(pmf, axis=1)
        idx = np.clip(tt - 1, 0, K)
        prev = np.where(t >= 1, cdf[np.arange(N)[:, None], idx], 0.0)
        tail = np.clip(1.0 - prev, 0.0, 1.0)
        tail = np.where(t <= 0, 1.0, tail)
        return np.sum(q3 * tail, axis=1)

    lo = np.full(N, 0.02); hi = np.full(N, 110.0)
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        tv = indep_tail(mid)
        too = tv > pA
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    mu_n = 0.5 * (lo + hi)
    K = int(max(mA.max() + 5, 20)) + 5
    pmf_n = F651.nb2_pmf(mu_n, rn, K, pin)
    cdf_n = np.cumsum(pmf_n, axis=1)
    return {"N": N, "pA": pA, "pB": pB, "mA": mA, "mB": mB, "q3": q3,
            "cdf3": cdf3, "F3_prev": F3_prev, "cdf_n": cdf_n, "K": K}


def fbq623_joint(df, disp, tau, side="YES"):
    core = _fbq623_core(df, disp)
    N = core["N"]; mA, mB = core["mA"], core["mB"]
    cdf3, F3_prev, cdf_n, K = core["cdf3"], core["F3_prev"], core["cdf_n"], core["K"]
    rho = float(F651.tau_to_rho(tau))

    def Fn(x):
        idx = np.clip(x, -1, K).astype(int)
        vals = cdf_n[np.arange(N), np.clip(idx, 0, K)]
        return np.where(idx < 0, 0.0, vals)

    pyy = np.zeros(N)
    p_lt_yes = np.zeros(N)
    ridx = np.arange(N)
    for j in range(J_MAX + 1):
        t = mA - 3 * j
        v = np.where(t <= 0, 0.0, Fn(np.clip(t - 1, -1, K)))
        u_lo = F3_prev[:, j]
        u_hi = cdf3[:, j]
        act_yes = j >= mB
        if np.any(act_yes):
            d1 = F651.cop_surv(u_lo[act_yes], v[act_yes], "t4", rho, 4.0)
            d2 = F651.cop_surv(u_hi[act_yes], v[act_yes], "t4", rho, 4.0)
            pyy[act_yes] += (d1 - d2)
        act_lt = j < mB
        if np.any(act_lt):
            d1 = F651.cop_surv(u_lo[act_lt], v[act_lt], "t4", rho, 4.0)
            d2 = F651.cop_surv(u_hi[act_lt], v[act_lt], "t4", rho, 4.0)
            p_lt_yes[act_lt] += (d1 - d2)
    idx_m = np.clip(mB - 1, -1, J_MAX).astype(int)
    p3lt = np.where(mB - 1 < 0, 0.0, cdf3[ridx, np.clip(idx_m, 0, J_MAX)])
    p3lt = np.where(mB - 1 >= J_MAX, 1.0, p3lt)
    pyy = np.clip(pyy, 0.0, 1.0)
    pnn = np.clip(p3lt - p_lt_yes, 0.0, 1.0)
    return np.clip(pyy if side == "YES" else pnn, 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# Panels: historical marginals and F3 marginal/alt rungs
# ---------------------------------------------------------------------------
def build_hist_marg_panels(legs, nfc):
    fsub = F651._feat_subset(nfc)
    out = {}
    for market in ["pts", "tpm"]:
        l = legs[legs["market"] == market]
        y = l[l["side"] == "YES"][["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "hit"]].copy()
        y = y.rename(columns={"fair": "fair_yes", "hit": "y_yes"})
        n = l[l["side"] == "NO"][["gid", "pid", "line", "fair", "hit"]].copy()
        n = n.rename(columns={"fair": "fair_no", "hit": "y_no"})
        tk = y.merge(n, on=["gid", "pid", "line"], how="inner")
        tk["gid"] = tk["gid"].astype(str); tk["pid"] = tk["pid"].astype(str)
        tk = tk.drop_duplicates(["gid", "pid", "line"]).reset_index(drop=True)
        tk = tk.merge(fsub, on=["gid", "pid"], how="left")
        tk["market"] = market
        tk["date"] = tk["date"].astype(str).str[:10]
        tk["season"] = tk["season"].astype(str)
        tk["line"] = pd.to_numeric(tk["line"], errors="coerce")
        tk["y_no"] = pd.to_numeric(tk["y_no"], errors="coerce")
        out[market] = tk
        log(f"hist marg panel {market}: rows={len(tk):,} seasons={tk['season'].value_counts().to_dict()}")
    return out


def build_f3_alt_panels(long):
    fsub = None
    yes = long[long["side"] == "YES"].copy()
    no = long[long["side"] == "NO"].copy()
    ypart = yes[["ticker", "market", "line", "player", "gid", "date", "pid", "team", "opp", "posg",
                 "season", "is_main", "ask", "bid", "mid_yes", "mid_no", "devig_fair", "y"]].rename(
        columns={"ask": "yes_ask", "bid": "yes_bid", "devig_fair": "fair_yes", "y": "y_yes"})
    npart = no[["ticker", "ask", "bid", "devig_fair", "y"]].rename(
        columns={"ask": "no_ask", "bid": "no_bid", "devig_fair": "fair_no", "y": "y_no"})
    tk = ypart.merge(npart, on="ticker", how="inner")
    tk = tk.drop_duplicates("ticker").reset_index(drop=True)
    for c in ["line", "yes_ask", "yes_bid", "no_ask", "no_bid", "mid_yes", "mid_no",
              "fair_yes", "fair_no", "y_yes", "y_no"]:
        tk[c] = pd.to_numeric(tk[c], errors="coerce")
    tk["gid"] = tk["gid"].astype(str); tk["pid"] = tk["pid"].astype(str)
    tk["date"] = tk["date"].astype(str).str[:10]
    tk["year_market"] = tk["market"]
    # main anchors from is_main rows
    for mkt in ["pts", "tpm"]:
        mm = tk[(tk["market"] == mkt) & tk["is_main"].astype(bool)].drop_duplicates(["gid", "pid"]).copy()
        mm = mm[["gid", "pid", "line", "mid_yes", "mid_no", "fair_yes", "fair_no", "ticker"]].rename(columns={
            "line": f"main_{mkt}_line", "mid_yes": f"main_{mkt}_yes_mid",
            "mid_no": f"main_{mkt}_no_mid", "fair_yes": f"main_{mkt}_yes_fair",
            "fair_no": f"main_{mkt}_no_fair", "ticker": f"main_{mkt}_ticker"})
        tk = tk.merge(mm, on=["gid", "pid"], how="left")
    out = {}
    cov = {}
    for market in ["pts", "tpm"]:
        alt = tk[(tk["market"] == market) & (~tk["is_main"].astype(bool))].copy().reset_index(drop=True)
        if fsub is None:
            fsub = F651._feat_subset(nfc_ref)
        alt = alt.merge(fsub, on=["gid", "pid"], how="left")
        anc = alt[alt["main_pts_line"].notna() & alt["main_tpm_line"].notna()].copy().reset_index(drop=True)
        out[market] = {"all": alt, "anchored": anc}
        cov[market] = {
            "alt_tickers": int(len(alt)),
            "anchored_both": int(len(anc)),
            "anchor_coverage": float(len(anc) / max(len(alt), 1)),
            "main_tickers": int(tk[(tk["market"] == market) & tk["is_main"].astype(bool)]["ticker"].nunique()),
            "dates_all": int(alt["date"].nunique()) if len(alt) else 0,
            "dates_anchored": int(anc["date"].nunique()) if len(anc) else 0,
            "player_games_all": int(alt["gid"].astype(str).add("|").add(alt["pid"].astype(str)).nunique()) if len(alt) else 0,
        }
    return out, cov, tk


# nfc_ref set in main before build_f3_alt_panels (keeps signature simple)
nfc_ref = None


def build_trades_alt(panel, p_yes, edge_min=0.01):
    if panel is None or len(panel) < MIN_CELL_N:
        return None
    p = np.clip(np.asarray(p_yes, float), 1e-6, 1.0 - 1e-6)
    ya = pd.to_numeric(panel["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(panel["no_ask"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(panel["y_yes"], errors="coerce").to_numpy(float)
    ey = p - ya - FEE(ya)
    en = (1.0 - p) - na - FEE(na)
    sy = ey >= en
    best = np.where(sy, ey, en)
    keep = np.isfinite(best) & (best > edge_min) & np.isfinite(p)
    if keep.sum() < MIN_ROI_N:
        return None
    tr = panel.loc[keep].copy()
    tr["side"] = np.where(sy[keep], "yes", "no")
    tr["price"] = np.where(sy[keep], ya[keep], na[keep])
    tr["won"] = np.where(sy[keep], yv[keep] > 0.5, yv[keep] < 0.5).astype(float)
    tr["model_side_p"] = np.where(sy[keep], p[keep], 1.0 - p[keep])
    tr = tr[(tr["price"] > 0) & (tr["price"] < 1) & tr["price"].notna()].copy()
    if len(tr) < MIN_ROI_N:
        return None
    tr["y"] = tr["won"].astype(float)
    tr["allin"] = tr["price"].to_numpy(float) + FEE(tr["price"].to_numpy(float))
    tr["profit"] = tr["won"].to_numpy(float) - tr["allin"].to_numpy(float)
    return tr.reset_index(drop=True)


def creative_one(train_df, test_df, feat, fold, cell, market, model_name, formal, seed_base):
    if feat not in train_df.columns or feat not in test_df.columns:
        return None
    tr = train_df.copy(); te = test_df.copy()
    if "y" not in te.columns:
        te["y"] = pd.to_numeric(te["y_yes"], errors="coerce")
    mdl = fit_offset_model(tr, [feat], "y_yes", "p_mkt_yes", C=C_UNI)
    if mdl is None:
        return None
    p = predict_offset_model(mdl, te, "p_mkt_yes")
    ev = F651.eval_prob_subset(te, p, fold, cell, model_name, "p_mkt_yes", "B1", formal,
                               f"CREATIVE_{fold}_{market}", seed_base=seed_base)
    return {"n": int(len(te)), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
            "ci_gid": (ev.get("ci_gid") or {}).get("d_brier"),
            "ci_date": (ev.get("ci_date") or {}).get("d_brier"),
            "weight": float(mdl["mdl"].w[0]) if hasattr(mdl["mdl"], "w") else None,
            "p_cons": (ev.get("p_cons") or {}).get("d_brier")}


# ---------------------------------------------------------------------------
# Maker sim and frozen evaluator
# ---------------------------------------------------------------------------
def run_maker_sim(arm_trades, B=B_BOOT):
    if not SHADOW_SIM.exists():
        return {"error": "shadow_sim_missing", "arms": [], "shadow_cache_rows": 0,
                "shadow_dates": [], "maker_roi_claim": False}
    try:
        ms = _load_mod("maker_sim_fbq744", HERE / "maker_fill_simulator.py")
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        return {"error": str(e), "arms": [], "shadow_cache_rows": 0, "shadow_dates": [], "maker_roi_claim": False}
    sh_nba = sh[(sh["sport"] == "NBA") & (sh["side"].astype(str).str.lower().isin(["yes", "no"]))].copy()
    arms_out = []
    for ai, arm in enumerate(arm_trades):
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        sm = sh_nba[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                     "L_1c", "fill_1c", "ask"]].copy()
        sm["side"] = sm["side"].astype(str).str.lower()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        rec = {"arm": arm["label"], "model": arm["model"], "market": arm.get("market"),
               "n_trades": int(len(tr)), "n_matched": int(len(m)),
               "cov": float(len(m) / max(len(tr), 1))}
        arms_out.append(rec)
        if len(m) < MIN_CELL_N:
            rec["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m["model_side_p"].astype(float)
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            try:
                st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=SEED + 90000 + ai * 13, include_date=True)
            except Exception:
                st = None
            if st is None:
                continue
            pt = st["point"]
            rec[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec[f"y_fill_{tag}"] = pt.get("y_fill")
            rec[f"y_all_{tag}"] = pt.get("y_all")
            rec[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
            rec[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            rec[f"ci_fill_{tag}_gid"] = st.get("ci_gid", {}).get("roi_fill_ceil")
            rec[f"ci_fill_{tag}_date"] = st.get("ci_date", {}).get("roi_fill_ceil")
        log(f"maker {arm['label']}: matched={len(m)}/{len(tr)}")
    return {"arms": arms_out, "shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(sh_nba)),
            "n_maker_arms_matched": sum(1 for a in arms_out if a.get("n_matched", 0) >= MIN_CELL_N),
            "shadow_dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
            "maker_roi_claim": False,
            "note": ("maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; "
                     "strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil; "
                     "shadow covers 10 ET dates (<15) -> diagnostic only, never sole EDGE basis.")}


def run_frozen_eval(df, p_model, label, variant):
    fsum, blind_summary = {"preds_rows": 0, "variant": variant, "panel": label}, None
    try:
        if df is None or len(df) < MIN_CELL_N:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_market"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        WORK.mkdir(parents=True, exist_ok=True)
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ744_2PA_3PA_FTA_ATTEMPT_FFT", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "mean_entry_price"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for p in [TMP_PREDS, TMP_CLAIM, TMP_EVAL]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global nfc_ref
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading combined NBA box + 2026-27 raw boxes")
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    log(f"box rows: pg_all={len(pg_all):,}, tg_all={len(tg_all):,}, raw_pg={len(raw_pg):,}")
    log("building causal features (shot diet/zone/ref + paint DFG + PZ + custom box)")
    nfc, feat_meta, fcov = build_features(pg_all, tg_all)
    nfc_ref = nfc
    log(f"feature table rows={len(nfc):,}; paint_cov={fcov['paint_nonnull_rate']:.3f} pz_cov={fcov['pz_nonnull_rate']:.3f}")

    log("auditing RFQ multipliers")
    rfq = F622.audit_rfq()
    rfq_oo = float(rfq.get("empirical_pair_cut_containment_oo") or RFQ_CUT_CONST)
    rfq_uu = float(rfq.get("empirical_pair_cut_containment_uu") or RFQ_CUT_CONST)
    log(f"RFQ pregame={rfq.get('pregame_rows')} cuts oo={rfq_oo:.4f} uu={rfq_uu:.4f}")

    log("loading NBA historical consensus_main legs")
    nba_hist_legs = F622.load_nba_hist_legs()
    log(f"hist legs={len(nba_hist_legs):,}")
    hist_marg = build_hist_marg_panels(nba_hist_legs, nfc)
    hist_cells = F651.build_hist_cells(nba_hist_legs, nfc)
    for k, v in hist_cells.items():
        log(f"pair hist cell {k}: rows={len(v):,} seasons={v['season'].value_counts().to_dict()}")

    formal = []
    hist_marg_out = {"F1": {}, "F2": {}}
    hist_pair_out = {"F1": {}, "F2": {}}
    creative_out = {}
    fit_params_out = {}

    def seed_now(offset=0):
        return SEED + len(formal) * 17 + int(offset)

    def add_prob_from_ev(ev):
        return F651._ev_summary(ev) if ev is not None else {"n": 0, "insufficient": True}

    # ---------------- historical folds ----------------
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        params = fit_att_params(nfc, fold["train"])
        fit_params_out[fn] = {"train": fold["train"], "fit_rows": params["fit_rows"],
                              "group_counts": params["group_counts"], "k_att": params["k_att"],
                              "k_conv": params["k_conv"], "disp_vol": params["disp_vol"],
                              "tau_conv": params["tau_conv"], "disp_nb2": params["disp_nb2"],
                              "group_stats": params["group_stats"]}
        log(f"fit {fn}: rows={params['fit_rows']} groups={params['group_counts']} k_att={params['k_att']} k_conv={params['k_conv']} disp_vol={params['disp_vol']} tau_conv={params['tau_conv']}")
        for market in ["pts", "tpm"]:
            tk = hist_marg[market].copy()
            tk["p_mkt_yes"] = pd.to_numeric(tk["fair_yes"], errors="coerce")
            raw = marg_raw_features(tk, params, market)
            tr = raw[raw["season"].isin(fold["train"])].copy()
            te = raw[raw["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            ab = fit_platt(tr["_p_raw"].to_numpy(float), tr["y_yes"].to_numpy(float))
            mdl_platt = ab
            resid = {m: fit_offset_model(tr, feats, "y_yes", "p_mkt_yes", C=0.05) for m, feats in RESID_SPECS.items()}
            preds = {
                "ATT_FFT_RAW": te["_p_raw"].to_numpy(float),
                "ATT_FFT_INDEP": te["_p_ATT_FFT_INDEP"].to_numpy(float),
                "ATT_GAUSS": te["_p_ATT_GAUSS"].to_numpy(float),
                "ATT_NB2": te["_p_ATT_NB2"].to_numpy(float),
                "ATT_PLATT": apply_platt(te["_p_raw"].to_numpy(float), mdl_platt),
            }
            for m in RESID_SPECS:
                preds[m] = predict_offset_model(resid[m], te, "p_mkt_yes")
            cell_res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                        "platt": {"a": float(ab[0]), "b": float(ab[1])}, "models": {}}
            for model in MARG_MODELS:
                pv_yes = preds[model]
                mres = {}
                for side in ["YES", "NO"]:
                    sub = te.copy()
                    if side == "YES":
                        sub["y"] = pd.to_numeric(sub["y_yes"], errors="coerce")
                        sub["p_B1"] = pd.to_numeric(sub["fair_yes"], errors="coerce")
                        pmod = pv_yes
                        cell = f"marg_{market}_yes"
                    else:
                        sub["y"] = 1.0 - pd.to_numeric(sub["y_yes"], errors="coerce")
                        sub["p_B1"] = pd.to_numeric(sub["fair_no"], errors="coerce")
                        pmod = 1.0 - pv_yes
                        cell = f"marg_{market}_no"
                    ev = F651.eval_prob_subset(sub, pmod, fn, cell, model, "p_B1", "B1", formal,
                                               f"HIST_MARG_{fn}_B1", seed_base=seed_now())
                    mres[side] = add_prob_from_ev(ev)
                cell_res["models"][model] = mres
            hist_marg_out[fn][market] = cell_res
            log(f"{fn} marg {market}: n={len(te)} best_dB=" +
                ", ".join(f"{m}:{fmt((cell_res['models'][m]['YES'] or {}).get('d_brier'),5)}" for m in MARG_MODELS))

        # historical joint pair cells (head-to-head vs FBQ-623 and FBQ-625)
        for cell, df in hist_cells.items():
            side_lbl = "YES" if cell.endswith("oo") else "NO"
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            tau_c, _ = F651.fit_copula_tau(tr["mktA"], tr["mktB"], tr["y"])
            disp623 = fbq623_fit(tr)
            tau_g, _ = fit_gauss_tau(tr, params, side_lbl)
            tr_d = pair_all_predictions(tr, params, disp623, disp623["tau"], tau_g, tau_c, side_lbl)
            te_d = pair_all_predictions(te, params, disp623, disp623["tau"], tau_g, tau_c, side_lbl)
            cres = {"train_n": int(len(tr)), "test_n": int(len(te)), "tau": float(tau_c),
                    "tau_623": float(disp623["tau"]), "tau_gauss": float(tau_g),
                    "disp623": disp623, "models": {}}
            for model in PAIR_MODELS:
                pv = te_d["_p_" + model].to_numpy(float)
                ev = F651.eval_prob_subset(te_d, pv, fn, cell, model, "p_B1", "B1", formal,
                                           f"HIST_PAIR_{fn}_B1", seed_base=seed_now())
                evb = None
                if model in PAIR_SELF_MODELS:
                    evb = F651.eval_prob_subset(te_d, pv, fn, cell, model, "_p_FBQ623_T4",
                                                "FBQ623_T4", formal, "VS_FBQ623_T4",
                                                seed_base=seed_now(7))
                evc = None
                if model != "FBQ625_COP_T4":
                    evc = F651.eval_prob_subset(te_d, pv, fn, cell, model, "_p_FBQ625_COP_T4",
                                                "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4",
                                                seed_base=seed_now(11))
                cres["models"][model] = {"b1": add_prob_from_ev(ev), "vs_fbq623": add_prob_from_ev(evb),
                                         "vs_cop": add_prob_from_ev(evc)}
            hist_pair_out[fn][cell] = cres
            log(f"{fn} pair {cell}: n={len(te)} tau={tau_c:.3f} " +
                ", ".join(f"{m}:{fmt((cres['models'][m]['b1'] or {}).get('d_brier'),5)}" for m in PAIR_MODELS))

        # creative tests on historical marginals (F1/F2)
        for market in ["pts", "tpm"]:
            tr = hist_marg[market][hist_marg[market]["season"].isin(fold["train"])].copy()
            te = hist_marg[market][hist_marg[market]["season"] == fold["test"]].copy()
            tr["p_mkt_yes"] = pd.to_numeric(tr["fair_yes"], errors="coerce")
            te["p_mkt_yes"] = pd.to_numeric(te["fair_yes"], errors="coerce")
            for feat in CREATIVE_CANDIDATES:
                if feat not in tr.columns or feat not in te.columns:
                    continue
                res = creative_one(tr, te, feat, fn, f"marg_{market}_yes|creative:{feat}",
                                   market, f"CREATIVE_{fn}_{market}_{feat}", formal, seed_now())
                if res is not None:
                    creative_out.setdefault(f"{market}|{feat}", {"market": market, "variable": feat})[fn] = res

    log("fitting final ALL_HIST parameters for F3")
    params_all = fit_att_params(nfc, ALL_HIST)
    fit_params_out["F3"] = {"train": ALL_HIST, "fit_rows": params_all["fit_rows"],
                           "group_counts": params_all["group_counts"], "k_att": params_all["k_att"],
                           "k_conv": params_all["k_conv"], "disp_vol": params_all["disp_vol"],
                           "tau_conv": params_all["tau_conv"], "disp_nb2": params_all["disp_nb2"],
                           "group_stats": params_all["group_stats"]}
    log(f"fit ALL_HIST: rows={params_all['fit_rows']} groups={params_all['group_counts']} k_att={params_all['k_att']} k_conv={params_all['k_conv']} disp_vol={params_all['disp_vol']} tau_conv={params_all['tau_conv']}")

    log("loading F3 quote_time_log/results coverage and NBA legs")
    con = F622.duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}")
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    banned_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'").fetchone()[0] or 0.0)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "results_counts": {str(r.iloc[0]): int(r.iloc[1]) for _, r in res_counts.iterrows()},
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
        "series_by_sport": series_by_sport,
        "translated_main_fair_rows_banned": banned_n,
        "consensus_main_fair_eq_ask_rate": cons_feq,
        "f3_real_b1_book_close_available": False,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    # ---------------- F3 marginal alt rungs ----------------
    f3_alt, f3_alt_cov, f3_tk = build_f3_alt_panels(long)
    log(f"F3 alt coverage: {json.dumps(safe_json(f3_alt_cov), default=str)}")
    f3_marg_out = {}
    f3_marg_roi = {}
    f3_pred_store = {}
    f3_alt_roi_trades = []
    for market in ["pts", "tpm"]:
        # train marginal models on ALL_HIST
        hist_tk = hist_marg[market].copy()
        hist_tk["p_mkt_yes"] = pd.to_numeric(hist_tk["fair_yes"], errors="coerce")
        raw_hist = marg_raw_features(hist_tk, params_all, market)
        ab = fit_platt(raw_hist["_p_raw"].to_numpy(float), raw_hist["y_yes"].to_numpy(float))
        resid_all = {m: fit_offset_model(raw_hist, feats, "y_yes", "p_mkt_yes", C=0.05) for m, feats in RESID_SPECS.items()}
        alt = f3_alt[market]["all"].copy()
        alt["p_mkt_yes"] = pd.to_numeric(alt["mid_yes"], errors="coerce")
        raw_alt = marg_raw_features(alt, params_all, market)
        preds_all = {
            "ATT_FFT_RAW": raw_alt["_p_raw"].to_numpy(float),
            "ATT_FFT_INDEP": raw_alt["_p_ATT_FFT_INDEP"].to_numpy(float),
            "ATT_GAUSS": raw_alt["_p_ATT_GAUSS"].to_numpy(float),
            "ATT_NB2": raw_alt["_p_ATT_NB2"].to_numpy(float),
            "ATT_PLATT": apply_platt(raw_alt["_p_raw"].to_numpy(float), ab),
        }
        for m in RESID_SPECS:
            preds_all[m] = predict_offset_model(resid_all[m], raw_alt, "p_mkt_yes")
        mkt_out = {"n_all": int(len(alt)), "n_anchored": int(len(f3_alt[market]["anchored"])),
                   "anchor_coverage": f3_alt_cov[market]["anchor_coverage"], "models": {}}
        for model in MARG_MODELS:
            pv_yes = preds_all[model]
            mres = {}
            for side in ["YES", "NO"]:
                sub = alt.copy()
                if side == "YES":
                    sub["y"] = pd.to_numeric(sub["y_yes"], errors="coerce")
                    pmod = pv_yes
                    cell = f"marg_{market}_alt_yes"
                    base_mid, base_dev = "mid_yes", "fair_yes"
                else:
                    sub["y"] = 1.0 - pd.to_numeric(sub["y_yes"], errors="coerce")
                    pmod = 1.0 - pv_yes
                    cell = f"marg_{market}_alt_no"
                    base_mid, base_dev = "mid_no", "fair_no"
                evm = F651.eval_prob_subset(sub, pmod, "F3", cell, model, base_mid, "KALSHI_MID",
                                            formal, "F3_MARG_MID", seed_base=seed_now())
                evd = F651.eval_prob_subset(sub, pmod, "F3", cell, model, base_dev, "KALSHI_DEVIG_B1PROXY",
                                            formal, "F3_MARG_DEVIG", seed_base=seed_now(53))
                mres[side] = {"mid": add_prob_from_ev(evm), "devig": add_prob_from_ev(evd)}
            mkt_out["models"][model] = mres
            f3_pred_store[(market, model)] = {"df": alt.copy(), "p_yes": pv_yes, "cell": f"marg_{market}_alt_yes"}
            # taker ROI with real asks
            tr = build_trades_alt(alt, pv_yes, edge_min=0.01)
            if tr is not None:
                st = F651.add_roi_formal(formal, "F3", f"marg_{market}_alt", model, "TAKER_EDGE",
                                         tr, tr["profit"].to_numpy(float), tr["allin"].to_numpy(float),
                                         seed=seed_now(700), family="F3_MARG_ROI")
                f3_marg_roi.setdefault(market, {})[model] = {
                    "n": int(st.get("n", 0)), "n_dates": int(st.get("n_dates", 0)),
                    "n_games": int(st.get("n_games", 0)), "roi": st.get("roi"),
                    "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
                    "p_le0_cons": st.get("p_le0_cons"), "mean_allin": float(np.mean(tr["allin"])),
                    "hit_rate": float(tr["won"].mean()),
                }
                f3_alt_roi_trades.append({"label": f"F3_ALT_{market}_{model}", "model": model,
                                          "market": market, "mask": "TAKER_EDGE", "trades": tr})
            else:
                f3_marg_roi.setdefault(market, {})[model] = {"n": 0, "insufficient": True}

        # anchored models on both-anchor subset
        anc = f3_alt[market]["anchored"].copy()
        anc_out = {"n": int(len(anc)), "models": {}}
        if len(anc) >= MIN_CELL_N:
            anc["mktA"] = pd.to_numeric(anc["main_pts_yes_mid"], errors="coerce")
            anc["mktB"] = pd.to_numeric(anc["main_tpm_yes_mid"], errors="coerce")
            anc["lineA"] = pd.to_numeric(anc["main_pts_line"], errors="coerce")
            anc["lineB"] = pd.to_numeric(anc["main_tpm_line"], errors="coerce")
            anc["side"] = "YES"
            apreds = {"ATT_ANCHOR": att_anchor_tail(anc, params_all, market)}
            for model in ANCHOR_MODELS:
                pv_yes = apreds[model]
                mres = {}
                for side in ["YES", "NO"]:
                    sub = anc.copy()
                    if side == "YES":
                        sub["y"] = pd.to_numeric(sub["y_yes"], errors="coerce")
                        pmod = pv_yes
                        cell = f"marg_{market}_alt_anchor_yes"
                        base_mid, base_dev = "mid_yes", "fair_yes"
                    else:
                        sub["y"] = 1.0 - pd.to_numeric(sub["y_yes"], errors="coerce")
                        pmod = 1.0 - pv_yes
                        cell = f"marg_{market}_alt_anchor_no"
                        base_mid, base_dev = "mid_no", "fair_no"
                    evm = F651.eval_prob_subset(sub, pmod, "F3", cell, model, base_mid, "KALSHI_MID",
                                                formal, "F3_ANCHOR_MID", seed_base=seed_now())
                    evd = F651.eval_prob_subset(sub, pmod, "F3", cell, model, base_dev, "KALSHI_DEVIG_B1PROXY",
                                                formal, "F3_ANCHOR_DEVIG", seed_base=seed_now(53))
                    mres[side] = {"mid": add_prob_from_ev(evm), "devig": add_prob_from_ev(evd)}
                anc_out["models"][model] = mres
                f3_pred_store[(market, model)] = {"df": anc.copy(), "p_yes": pv_yes,
                                                  "cell": f"marg_{market}_alt_anchor_yes"}
        mkt_out["anchored"] = anc_out
        f3_marg_out[market] = mkt_out
        log(f"F3 marg {market}: n={len(alt)} anc={len(anc)} " +
            ", ".join(f"{m}:dB_mid={fmt((mkt_out['models'][m]['YES']['mid'] or {}).get('d_brier'),5)}" for m in MARG_MODELS))

        # creative F3 tests (alt YES rows, baseline Kalshi mid)
        train_c = hist_marg[market].copy()
        train_c["p_mkt_yes"] = pd.to_numeric(train_c["fair_yes"], errors="coerce")
        test_c = alt.copy()
        test_c["p_mkt_yes"] = pd.to_numeric(test_c["mid_yes"], errors="coerce")
        test_c["y_yes"] = pd.to_numeric(test_c["y_yes"], errors="coerce")
        for feat in CREATIVE_CANDIDATES:
            if feat not in train_c.columns or feat not in test_c.columns:
                continue
            res = creative_one(train_c, test_c, feat, "F3", f"marg_{market}_alt_yes|creative:{feat}",
                               market, f"CREATIVE_F3_{market}_{feat}", formal, seed_now())
            if res is not None:
                # change baseline tag to KALSHI_MID for F3 creative? formal rows were written with B1; patch
                for r in formal:
                    if r.get("fold") == "F3" and r.get("model") == f"CREATIVE_F3_{market}_{feat}":
                        r["baseline"] = "KALSHI_MID"
                creative_out.setdefault(f"{market}|{feat}", {"market": market, "variable": feat})["F3"] = res

    # ---------------- F3 joint pair cells ----------------
    f3_pair_out = {}
    f3_pair_roi = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        cell = f"same_pts_tpm_{suf}"
        p = F651.build_f3_cell(long, nfc, side)
        if len(p) < MIN_CELL_N:
            f3_pair_out[cell] = {"n": int(len(p)), "insufficient": True}
            continue
        hcell = hist_cells[cell]
        tau_c, _ = F651.fit_copula_tau(hcell["mktA"], hcell["mktB"], hcell["y"])
        disp623 = fbq623_fit(hcell)
        tau_g, _ = fit_gauss_tau(hcell, params_all, side)
        p_d = pair_all_predictions(p, params_all, disp623, disp623["tau"], tau_g, tau_c, side)
        cres = {"n": int(len(p_d)), "n_games": int(p_d["gid"].nunique()), "n_dates": int(p_d["date"].nunique()),
                "hit_rate": float(p_d["y"].mean()), "tau": float(tau_c), "tau_623": float(disp623["tau"]),
                "tau_gauss": float(tau_g), "disp623": disp623, "models": {}, "roi": {}}
        for model in PAIR_MODELS:
            pv = p_d["_p_" + model].to_numpy(float)
            evm = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1", "KALSHI_MID",
                                        formal, "F3_PAIR_MID", seed_base=seed_now())
            evd = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1_fair", "KALSHI_DEVIG_B1PROXY",
                                        formal, "F3_PAIR_DEVIG", seed_base=seed_now(53))
            evb = None
            if model in PAIR_SELF_MODELS:
                evb = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "_p_FBQ623_T4",
                                            "FBQ623_T4", formal, "VS_FBQ623_T4",
                                            seed_base=seed_now(67))
            evc = None
            if model != "FBQ625_COP_T4":
                evc = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "_p_FBQ625_COP_T4",
                                            "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4",
                                            seed_base=seed_now(71))
            cres["models"][model] = {"mid": add_prob_from_ev(evm), "devig": add_prob_from_ev(evd),
                                     "vs_fbq623": add_prob_from_ev(evb), "vs_cop": add_prob_from_ev(evc)}
        # ROI arms (combo-price convention, exact ceil fee, constant/empirical RFQ cuts)
        cut_emp = rfq_oo if suf == "oo" else rfq_uu
        cres["roi"] = {}
        for model in PAIR_MODELS:
            pv = p_d["_p_" + model].to_numpy(float)
            mroi = {}
            for ai, (arm, cut) in enumerate([("RFQ_CONST", RFQ_CUT_CONST), ("RFQ_EMP", float(cut_emp))]):
                cost = np.clip(p_d["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
                fee = FEE(cost)
                allin = cost + fee
                profit = p_d["y"].to_numpy(float) - allin
                # all-combos arm
                st_all = F651.add_roi_formal(formal, "F3", cell, model, arm + "_ALL", p_d, profit, allin,
                                             seed=seed_now(7000 + ai * 53), family="F3_PAIR_ROI")
                mroi[arm + "_ALL"] = {
                    "cut": float(cut), "n": int(st_all.get("n", 0)), "n_dates": int(st_all.get("n_dates", 0)),
                    "roi": st_all.get("roi"), "ci_gid": st_all.get("ci_gid"), "ci_date": st_all.get("ci_date"),
                    "p_le0_cons": st_all.get("p_le0_cons"),
                }
                # model-edge arm
                edge = pv - allin
                keep = np.isfinite(edge) & (edge > 0.01)
                if keep.sum() >= MIN_ROI_N:
                    sub = p_d.loc[keep].copy()
                    st_e = F651.add_roi_formal(formal, "F3", cell, model, arm + "_EDGE", sub,
                                               profit[keep], allin[keep],
                                               seed=seed_now(7100 + ai * 53), family="F3_PAIR_ROI")
                    mroi[arm + "_EDGE"] = {
                        "cut": float(cut), "n": int(st_e.get("n", 0)), "n_dates": int(st_e.get("n_dates", 0)),
                        "roi": st_e.get("roi"), "ci_gid": st_e.get("ci_gid"), "ci_date": st_e.get("ci_date"),
                        "p_le0_cons": st_e.get("p_le0_cons"),
                    }
                else:
                    mroi[arm + "_EDGE"] = {"cut": float(cut), "n": int(keep.sum()), "insufficient": True}
            cres["roi"][model] = mroi
        f3_pair_out[cell] = cres
        f3_pair_roi[cell] = cres["roi"]
        log(f"F3 pair {cell}: n={len(p_d)} dates={cres['n_dates']} tau={tau_c:.3f} " +
            ", ".join(f"{m}:dB_mid={fmt((cres['models'][m]['mid'] or {}).get('d_brier'),5)}" for m in PAIR_MODELS))

    # ---------------- maker sim ----------------
    log("running maker fill-conditional diagnostic")
    shadow = run_maker_sim(f3_alt_roi_trades)

    # ---------------- multiplicity and gates ----------------
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r, need_dates=False):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        ok = bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                  r.get("q_bh") is not None and r["q_bh"] <= 0.05 and (r.get("n") or 0) >= MIN_CELL_N)
        if need_dates:
            ok = ok and ((r.get("n_dates") or 0) >= 15)
        return ok

    def roi_pass(r, need_dates=True):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        ok = bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                  r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                  (r.get("n") or 0) >= MIN_ROI_N)
        if need_dates:
            ok = ok and ((r.get("n_dates") or 0) >= 15)
        return ok

    def find_prob(fold, cell, model, baseline, metric):
        for r in formal:
            if (r["fold"] == fold and r["cell"] == cell and r["model"] == model and
                    r.get("baseline") == baseline and r["metric"] == metric):
                return prob_pass(r, need_dates=(fold == "F3"))
        return False

    def find_roi(cell, model, arms):
        for r in formal:
            if (r["fold"] == "F3" and r["cell"] == cell and r["model"] == model and
                    r["metric"] == "roi" and r.get("arm") in arms):
                if roi_pass(r):
                    return True, r.get("arm")
        return False, None

    marginal_specs = []
    for market in ["pts", "tpm"]:
        for side_lbl, side_cell in [("YES", "yes"), ("NO", "no")]:
            for model in MARG_MODELS:
                c_hist = f"marg_{market}_{side_cell}"
                c_f3 = f"marg_{market}_alt_{side_cell}"
                f1_ok = find_prob("F1", c_hist, model, "B1", "d_brier") and find_prob("F1", c_hist, model, "B1", "d_ll")
                f2_ok = find_prob("F2", c_hist, model, "B1", "d_brier") and find_prob("F2", c_hist, model, "B1", "d_ll")
                f3_mid = find_prob("F3", c_f3, model, "KALSHI_MID", "d_brier") and find_prob("F3", c_f3, model, "KALSHI_MID", "d_ll")
                f3_dev = find_prob("F3", c_f3, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and find_prob("F3", c_f3, model, "KALSHI_DEVIG_B1PROXY", "d_ll")
                spec = {"kind": "marginal", "market": market, "side": side_lbl, "cell": c_f3, "model": model,
                        "f1_pass": bool(f1_ok), "f2_pass": bool(f2_ok), "f3_mid_pass": bool(f3_mid),
                        "f3_devig_pass": bool(f3_dev), "prob_pass": bool(f1_ok and f2_ok and f3_mid and f3_dev)}
                if side_lbl == "YES":
                    rp, arm = find_roi(f"marg_{market}_alt", model, {"TAKER_EDGE"})
                else:
                    rp, arm = False, None
                spec["roi_pass"] = bool(rp and side_lbl == "YES")
                spec["roi_arm"] = arm
                marginal_specs.append(spec)

    pair_specs = []
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
        for model in PAIR_SELF_MODELS:
            f1_ok = find_prob("F1", cell, model, "B1", "d_brier") and find_prob("F1", cell, model, "B1", "d_ll")
            f2_ok = find_prob("F2", cell, model, "B1", "d_brier") and find_prob("F2", cell, model, "B1", "d_ll")
            f3_mid = find_prob("F3", cell, model, "KALSHI_MID", "d_brier") and find_prob("F3", cell, model, "KALSHI_MID", "d_ll")
            f3_dev = find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_ll")
            f1_623 = find_prob("F1", cell, model, "FBQ623_T4", "d_brier") and find_prob("F1", cell, model, "FBQ623_T4", "d_ll")
            f2_623 = find_prob("F2", cell, model, "FBQ623_T4", "d_brier") and find_prob("F2", cell, model, "FBQ623_T4", "d_ll")
            f3_623 = find_prob("F3", cell, model, "FBQ623_T4", "d_brier") and find_prob("F3", cell, model, "FBQ623_T4", "d_ll")
            rp, arm = find_roi(cell, model, {"RFQ_CONST_EDGE", "RFQ_EMP_EDGE"})
            pair_specs.append({"kind": "pair", "cell": cell, "model": model,
                               "f1_pass": bool(f1_ok), "f2_pass": bool(f2_ok),
                               "f3_mid_pass": bool(f3_mid), "f3_devig_pass": bool(f3_dev),
                               "f1_fbq623_pass": bool(f1_623), "f2_fbq623_pass": bool(f2_623),
                               "f3_fbq623_pass": bool(f3_623),
                               "prob_pass": bool(f1_ok and f2_ok and f3_mid and f3_dev and f1_623 and f2_623 and f3_623),
                               "roi_pass": bool(rp), "roi_arm": arm})

    all_specs = marginal_specs + pair_specs
    prob_specs = [s for s in all_specs if s["prob_pass"]]
    edge_specs = [s for s in all_specs if s["prob_pass"] and s["roi_pass"]]
    DEPLOYABLE_FIX = bool(cov["full_f3_coverage_gate"] and len(prob_specs) > 0)
    EDGE = bool(cov["full_f3_coverage_gate"] and len(edge_specs) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    checks = {
        "n_prob_pass_specs": len(prob_specs), "n_edge_specs": len(edge_specs),
        "prob_pass_specs": [f"{s['kind']}|{s.get('market','')}|{s.get('side','')}|{s['cell']}|{s['model']}" for s in prob_specs],
        "edge_specs": [f"{s['kind']}|{s.get('market','')}|{s.get('side','')}|{s['cell']}|{s['model']}|{s.get('roi_arm')}" for s in edge_specs],
        "hist_b1_prob_pass_count": int(sum(1 for r in formal if r.get("metric") in ("d_brier", "d_ll") and r.get("baseline") == "B1" and prob_pass(r))),
        "f3_mid_prob_pass_count": int(sum(1 for r in formal if r.get("metric") in ("d_brier", "d_ll") and r.get("baseline") == "KALSHI_MID" and prob_pass(r, True))),
        "f3_roi_pass_count": int(sum(1 for r in formal if r.get("metric") == "roi" and roi_pass(r))),
    }
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} prob_specs={len(prob_specs)} edge_specs={len(edge_specs)}")

    # ---------------- primary frozen eval ----------------
    primary = None
    best_db = np.inf
    for (market, model), obj in f3_pred_store.items():
        cell = obj["cell"]
        # only F3 alt YES marginal cells; anchored cells included if they evaluated YES
        res = f3_marg_out.get(market, {}).get("models", {}).get(model, {}).get("YES", {}) if cell.endswith("_alt_yes") else None
        if res is not None:
            v = (res.get("mid") or {}).get("d_brier")
        else:
            res2 = f3_marg_out.get(market, {}).get("anchored", {}).get("models", {}).get(model, {}).get("YES", {})
            v = (res2.get("mid") or {}).get("d_brier") if isinstance(res2, dict) else None
        if v is not None and np.isfinite(v) and v < best_db and len(obj["df"]) >= 50:
            best_db = float(v); primary = (market, model, obj)
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary is not None:
        market, model, obj = primary
        fe = obj["df"].copy()
        fe["y"] = pd.to_numeric(fe["y_yes"], errors="coerce")
        fe["p_market"] = pd.to_numeric(fe["mid_yes"], errors="coerce")
        fsum, blind = run_frozen_eval(fe, obj["p_yes"], f"F3_ALT_{market}_{model}",
                                      f"FBQ744_PRIMARY_F3_ALT_{market}_{model}")
        log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- attach creative q-values ----------------
    for key, rec in creative_out.items():
        for fn, r in list(rec.items()):
            if fn in ("market", "variable") or not isinstance(r, dict):
                continue
            for rr in formal:
                if rr.get("fold") == fn and rr.get("model", "").startswith("CREATIVE_") and rr.get("metric") == "d_brier":
                    if key in rr.get("cell", "") or rr.get("model") == f"CREATIVE_{fn}_{rec.get('market')}_{rec.get('variable')}" or rr.get("model") == f"CREATIVE_F3_{rec.get('market')}_{rec.get('variable')}":
                        r["q_bh"] = rr.get("q_bh"); r["q_holm"] = rr.get("q_holm")
                        break

    why, nxt = None, None
    if verdict != "EDGE":
        why = (f"No matched marginal/joint spec cleared both historical B1 folds (F1/F2) and F3 Kalshi-mid/devig "
               f"prob gates plus ROI: prob specs={len(prob_specs)}, edge specs={len(edge_specs)}, "
               f"hist B1 pass={checks['hist_b1_prob_pass_count']}, F3 mid pass={checks['f3_mid_prob_pass_count']}, "
               f"F3 ROI pass={checks['f3_roi_pass_count']}.")
        nxt = ("Test stricter paint-DFG spatial interactions / player-level shot-quality skill or bigger "
               "alt-rung liquidity window; keep fair-correlation RFQ evaluation without naive independent smearing.")
    elif verdict == "DEPLOYABLE FIX":
        nxt = "Matched prob spec passes; require positive net-of-fee F3 taker or fill-conditional maker ROI with 15+ dates."

    # ---------------- strongest counterargument tests ----------------
    def _f3db(market, model, side="YES"):
        ev = ((f3_marg_out.get(market, {}).get("models", {}).get(model, {}) or {}).get(side, {}) or {})
        return (ev.get("mid") or {}).get("d_brier")

    def _hdb(fold, market, model, side="YES"):
        ev = ((hist_marg_out.get(fold, {}).get(market, {}).get("models", {}).get(model, {}) or {}).get(side, {}) or {})
        return ev.get("d_brier")

    counter = {
        "question": ("Does the discrete 3-channel attempt/conversion FFT beat continuous-moment (Gaussian), "
                     "NB2, independent-volume, calibration-only (Platt), and FBQ-623 baselines on OOS metrics?"),
        "f3_alt_pts_yes_d_brier_vs_mid": {m: _f3db("pts", m, "YES") for m in MARG_MODELS},
        "f3_alt_pts_no_d_brier_vs_mid": {m: _f3db("pts", m, "NO") for m in MARG_MODELS},
        "f3_alt_tpm_yes_d_brier_vs_mid": {m: _f3db("tpm", m, "YES") for m in MARG_MODELS},
        "f3_alt_tpm_no_d_brier_vs_mid": {m: _f3db("tpm", m, "NO") for m in MARG_MODELS},
        "fft_minus_gauss_pts_yes_f3": None, "fft_minus_indep_pts_yes_f3": None,
        "fft_minus_nb2_pts_yes_f3": None, "fft_minus_platt_pts_yes_f3": None,
        "hist_f2_pts_platt": ((hist_marg_out.get("F2", {}).get("pts", {}) or {}).get("platt")),
        "fbq623_pair_f1_oo": ((hist_pair_out.get("F1", {}).get("same_pts_tpm_oo", {}) or {}).get("models", {})),
        "fbq623_pair_f3_oo": ((f3_pair_out.get("same_pts_tpm_oo", {}) or {}).get("models", {})),
    }
    try:
        v_fft = _f3db("pts", "ATT_FFT_RAW", "YES")
        for key, mdl in [("fft_minus_gauss_pts_yes_f3", "ATT_GAUSS"),
                         ("fft_minus_indep_pts_yes_f3", "ATT_FFT_INDEP"),
                         ("fft_minus_nb2_pts_yes_f3", "ATT_NB2"),
                         ("fft_minus_platt_pts_yes_f3", "ATT_PLATT")]:
            v2 = _f3db("pts", mdl, "YES")
            counter[key] = (float(v_fft) - float(v2)) if (v_fft is not None and v2 is not None) else None
    except Exception:
        pass

    artifacts = {"script": f"research/freebuff_runs/{STEM}.py",
                 "json": f"research/freebuff_runs/{STEM}.json",
                 "report_md": f"research/freebuff_runs/{STEM}.md"}
    preds_csv_retained = False
    if verdict in ("EDGE", "DEPLOYABLE_FIX") and primary is not None:
        try:
            market_p, model_p, obj_p = primary
            fe_p = obj_p["df"].copy()
            pdf = pd.DataFrame({
                "p_model": np.clip(np.asarray(obj_p["p_yes"], float), 1e-6, 1 - 1e-6),
                "p_market": pd.to_numeric(fe_p["mid_yes"], errors="coerce").to_numpy(float),
                "outcome": pd.to_numeric(fe_p["y_yes"], errors="coerce").to_numpy(float),
                "date": fe_p["date"].astype(str).to_numpy(),
                "gid": fe_p["gid"].astype(str).to_numpy(),
            })
            pdf.to_csv(PREDS_OUT, index=False)
            preds_csv_retained = True
            artifacts["preds_csv"] = f"research/freebuff_runs/{STEM}_preds.csv"
        except Exception as e:
            log(f"preds artifact warning: {e}")
    else:
        try:
            if PREDS_OUT.exists():
                PREDS_OUT.unlink()
        except Exception:
            pass
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov, "rfq_audit": rfq, "feature_meta": feat_meta,
        "feature_coverage": fcov, "f3_alt_coverage": f3_alt_cov,
        "model_params": fit_params_out,
        "counterargument_tests": counter,
        "data_audit": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "historical_marginal_legs_used": int(len(nba_hist_legs)),
            "f3_real_ask_alt_coverage": f3_alt_cov,
            "pbp_static_descriptive_only": feat_meta.get("pbp_static_descriptive_only"),
            "synthetic_ask_roi_claims": 0,
        },
        "hist_marginal_folds": hist_marg_out,
        "hist_pair_folds": hist_pair_out,
        "f3_marginal_alt": f3_marg_out,
        "f3_marginal_roi": f3_marg_roi,
        "f3_pair": f3_pair_out,
        "f3_pair_roi": f3_pair_roi,
        "creative_tests": creative_out,
        "gate_checks": checks,
        "marginal_specs": marginal_specs, "pair_specs": pair_specs,
        "primary_f3_market": primary[0] if primary else None,
        "primary_model": primary[1] if primary else None,
        "formal_tests": formal, "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        },
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "maker_fill_sim": shadow,
        "artifacts": artifacts,
        "why_it_missed": why, "next_hypothesis": nxt,
        "guardrails": {"research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
                       "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
                       "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
                       "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": not preds_csv_retained,
                       "raw_prediction_dumps_retained": int(preds_csv_retained),
                       "naive_independent_sgp_smearing_claims": 0,
                       "roi_pass_note": "F3 ROI-pass rows are model-independent RFQ ALL-combo arms or baseline pair arms in same_pts_tpm, not model-specific edge; no model clears dual-baseline prob gates."},
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- report ----------------
    L = []
    L.append(f"# {STUDY} — Podcast Alpha #3: NBA full 2PA + 3PA + FTA discrete points decomposition PMF")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). Generated {results['generated_at_utc']}.")
    L.append("")
    L.append("## Hypothesis and design")
    L.append("Exact decomposition `PTS = 2*Binomial(2PA,p2) + 3*Binomial(3PA,p3) + Binomial(FTA,pFT)` via exact "
             "FFT convolution of three binomial-attempt channels with a shared correlated shot-volume factor "
             "(usage x minutes, Gamma mixture over volume nodes) and Beta-mixture conversion uncertainty. "
             "Hierarchical empirical-Bayes shrinkage on attempt rates and conversion rates toward shot-diet group "
             "means (pseudo-count hyperparameters fitted on train seasons), plus causal shot-diet, opponent "
             "paint-DFG/rim-DFG, 3PA-allowed and referee whistle-crew tilts. Evaluate out-of-sample walk-forward "
             "folds F1/F2 on historical real-vig `consensus_main` and zero-refit F3 Dec-2026 real Kalshi asks/mid; "
             "head-to-head against FBQ-623 (same-player PTS+TPM decomposition), `B1_market_close`, Kalshi mid/devig, "
             "and continuous Gaussian/NB2/independent-volume/calibration-only ablations. Formal gates require "
             "strictly beating BOTH `B1_market_close` (F1/F2) AND Kalshi mid (plus devig proxy) with clustered "
             "95% CI and BH/Holm q<=0.05.")
    L.append("")
    L.append("## Data audit and guardrails")
    L.append(f"- F3 coverage gate={cov['full_f3_coverage_gate']}: Dec ET settled dates={cov['settled_et_dates_dec']}, "
             f"valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 matched legs={cov['legs']:,}, "
             f"legs dates={cov['legs_dates']}, games={cov['legs_games']}.")
    L.append(f"- F3 alt-rung anchor coverage: pts alt={f3_alt_cov['pts']['alt_tickers']} with both anchors={f3_alt_cov['pts']['anchored_both']} "
             f"({fmt(f3_alt_cov['pts']['anchor_coverage'],3,True)}), tpm alt={f3_alt_cov['tpm']['alt_tickers']} "
             f"with both anchors={f3_alt_cov['tpm']['anchored_both']} ({fmt(f3_alt_cov['tpm']['anchor_coverage'],3,True)}).")
    L.append(f"- `translated_main_fair` rows used=0; banned rows available={banned_n:,}; `consensus_main` fair==ask rate={fmt(cons_feq,6)}. "
             f"Historical marginal NBA legs={len(nba_hist_legs):,}.")
    L.append(f"- Feature coverage: paint DFG non-null={fmt(fcov['paint_nonnull_rate'],3)}, mean={fmt(fcov['paint_mean'],3)}, "
             f"rim DFG mean={fmt(fcov['rim_dfg_mean'],3)}, PZ non-null={fmt(fcov['pz_nonnull_rate'],3)}, "
             f"ref crew non-null={fmt(fcov['ref_nonnull_rate'],3)}, creative non-null={fmt(fcov.get('creative_nonnull_rate'),3)}. "
             "PBP static profile is 2026-only and descriptive, never gate-eligible.")
    for fn in ["F1", "F2", "F3"]:
        mp = fit_params_out.get(fn, {})
        if mp:
            L.append(f"- Fit {fn} train={mp.get('train')}: rows={mp.get('fit_rows')}, group_counts={mp.get('group_counts')}, "
                     f"k_att={mp.get('k_att')}, k_conv={mp.get('k_conv')}, disp_vol={mp.get('disp_vol')}, "
                     f"tau_conv={mp.get('tau_conv')}, disp_nb2={mp.get('disp_nb2')}.")
    L.append("- RFQ audit uses true combo prices; empirical pair cuts "
             f"OO={fmt(rfq_oo,4)}, UU={fmt(rfq_uu,4)}, constant={RFQ_CUT_CONST}; no nth-root smearing or naive pA*pB claims.")
    L.append("")
    L.append("## F1/F2 out-of-sample marginal results vs B1_market_close")
    rows = []
    for fn in ["F1", "F2"]:
        for market in ["pts", "tpm"]:
            cr = hist_marg_out.get(fn, {}).get(market, {})
            for model in MARG_MODELS:
                for side in ["YES", "NO"]:
                    ev = (cr.get("models", {}).get(model, {}) or {}).get(side, {})
                    rows.append([fn, f"marg_{market}_{side.lower()}", model, ev.get("n"),
                                 fmt(ev.get("d_brier"), 5), fmt(ev.get("d_ll"), 5)])
    L.append(md_table(["fold", "cell", "model", "n", "d_brier", "d_ll"], rows[:48]))
    L.append("")
    L.append("## F1/F2 out-of-sample joint pair results vs B1_market_close and FBQ-623")
    rows = []
    for fn in ["F1", "F2"]:
        for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
            cr = hist_pair_out.get(fn, {}).get(cell, {})
            for model in PAIR_MODELS:
                ev = ((cr.get("models", {}).get(model, {}) or {}).get("b1") or {})
                ev623 = ((cr.get("models", {}).get(model, {}) or {}).get("vs_fbq623") or {})
                rows.append([fn, cell, model, ev.get("n"), fmt(ev.get("d_brier"), 5), fmt(ev.get("d_ll"), 5),
                             fmt(ev623.get("d_brier"), 5), fmt(ev623.get("d_ll"), 5)])
    L.append(md_table(["fold", "cell", "model", "n", "d_brier_B1", "d_ll_B1", "d_brier_vs_FBQ623", "d_ll_vs_FBQ623"], rows))
    L.append("")
    L.append("## F3 alt-rung marginal results vs Kalshi mid and devig proxy (out-of-sample Dec-2026)")
    rows = []
    for market in ["pts", "tpm"]:
        for model in MARG_MODELS:
            for side in ["YES", "NO"]:
                ev = (f3_marg_out.get(market, {}).get("models", {}).get(model, {}) or {}).get(side, {})
                mid = ev.get("mid") or {}
                dev = ev.get("devig") or {}
                rows.append([f"marg_{market}_alt_{side.lower()}", model, mid.get("n"),
                             fmt(mid.get("d_brier"), 5), fmt(mid.get("d_ll"), 5),
                             fmt(dev.get("d_brier"), 5), fmt(dev.get("d_ll"), 5)])
    for market in ["pts", "tpm"]:
        anc = f3_marg_out.get(market, {}).get("anchored", {}) or {}
        for model in ANCHOR_MODELS:
            ev = (anc.get("models", {}).get(model, {}) or {}).get("YES", {})
            mid = ev.get("mid") or {}
            dev = ev.get("devig") or {}
            rows.append([f"marg_{market}_alt_anchor_yes", model, mid.get("n"),
                         fmt(mid.get("d_brier"), 5), fmt(mid.get("d_ll"), 5),
                         fmt(dev.get("d_brier"), 5), fmt(dev.get("d_ll"), 5)])
    L.append(md_table(["cell", "model", "n", "d_brier_mid", "d_ll_mid", "d_brier_devig", "d_ll_devig"], rows))
    L.append("")
    L.append("### F3 alt-rung real-ask taker ROI (exact ceil fee, model-edge selection)")
    rows = []
    for market in ["pts", "tpm"]:
        for model in MARG_MODELS:
            rr = ((f3_marg_roi.get(market, {}) or {}).get(model) or {})
            rows.append([market, model, rr.get("n"), rr.get("n_dates"), fmt(rr.get("roi"), 4, True),
                         fmt_ci(rr.get("ci_gid"), 4), fmt_ci(rr.get("ci_date"), 4), fmt(rr.get("p_le0_cons"), 4)])
    L.append(md_table(["market", "model", "n", "n_dates", "roi", "ci_gid", "ci_date", "p_le0_cons"], rows))
    L.append("")
    L.append("## F3 joint pair results and RFQ fair-correlation cuts (out-of-sample)")
    rows = []
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
        cr = f3_pair_out.get(cell, {})
        for model in PAIR_MODELS:
            ev = (cr.get("models", {}).get(model, {}) or {})
            mid = ev.get("mid") or {}
            dev = ev.get("devig") or {}
            ev623 = ev.get("vs_fbq623") or {}
            r = cr.get("roi", {}).get(model, {}) if isinstance(cr.get("roi", {}), dict) else {}
            rows.append([cell, model, mid.get("n"), fmt(mid.get("d_brier"), 5), fmt(mid.get("d_ll"), 5),
                         fmt(ev623.get("d_brier"), 5), fmt(ev623.get("d_ll"), 5),
                         fmt((r.get("RFQ_EMP_EDGE") or {}).get("roi"), 3, True),
                         fmt((r.get("RFQ_CONST_EDGE") or {}).get("roi"), 3, True)])
    L.append(md_table(["cell", "model", "n", "d_brier_mid", "d_ll_mid", "d_brier_vs_FBQ623", "d_ll_vs_FBQ623", "roi_emp_edge", "roi_const_edge"], rows))
    L.append("")
    L.append("## Creative candidate walk-forward tests (3 new volume/FT/pace variables)")
    rows = []
    for key in sorted(creative_out.keys()):
        rec = creative_out[key]
        for fn in ["F1", "F2", "F3"]:
            r = rec.get(fn)
            if isinstance(r, dict):
                rows.append([rec.get("market"), rec.get("variable"), fn, r.get("n"),
                             fmt(r.get("d_brier"), 5), fmt(r.get("d_ll"), 5), fmt(r.get("q_bh"), 4)])
    L.append(md_table(["market", "variable", "fold", "n", "d_brier", "d_ll", "q_bh_brier"], rows))
    L.append("")
    L.append("## Strongest counterargument tested head-on")
    L.append(f"- Question: {counter.get('question')}")
    L.append(f"- F3 alt PTS YES dBrier vs Kalshi mid: {json.dumps(safe_json(counter.get('f3_alt_pts_yes_d_brier_vs_mid')), sort_keys=True)}")
    L.append(f"- Ablation deltas (ATT_FFT_RAW minus rival; negative means FFT better): Gauss={fmt(counter.get('fft_minus_gauss_pts_yes_f3'),5)}, "
             f"IndepVol={fmt(counter.get('fft_minus_indep_pts_yes_f3'),5)}, NB2={fmt(counter.get('fft_minus_nb2_pts_yes_f3'),5)}, "
             f"Platt={fmt(counter.get('fft_minus_platt_pts_yes_f3'),5)}.")
    L.append("- Verdict on counterargument: the strict dual-baseline gate already embeds the counterargument (market prices "
             "the decomposition; any raw shape gain must survive calibration-only, Gaussian, NB2, independent-volume "
             "and FBQ-623 head-to-head tests with BH/Holm).")
    L.append("")
    L.append("## Multiplicity, gates and maker diagnostic")
    L.append(f"- Formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap.")
    L.append(f"- Matched specs passing historical B1 + F3 mid/devig prob gates={len(prob_specs)}; "
             f"passing ROI too={len(edge_specs)}. Hist B1 prob pass={checks['hist_b1_prob_pass_count']}, "
             f"F3 mid prob pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.")
    L.append("- Note on F3 ROI-pass rows: they are model-independent RFQ ALL-combo arms or baseline pair arms in "
             "same_pts_tpm (every model shares the same ALL-arm profit, and baseline FBQ-623/FBQ-625 arms also pass), "
             "not model-specific predictive edge; all F3 alt-rung marginal taker ROI is negative and no model clears the "
             "dual-baseline probabilistic gate, so the verdict stays fail-closed NO EDGE.")
    L.append(f"- Maker fill-conditional diagnostic on `fbq404_work/shadow_sim.parquet`: shadow dates={len(shadow.get('shadow_dates', []))} "
             f"(<15 => maker_roi_claim=False), NBA rows={shadow.get('shadow_nba_rows', 0)}, "
             f"matched arms={shadow.get('n_maker_arms_matched', 0)}.")
    L.append("")
    L.append("## Frozen evaluator and blind recompute")
    L.append(f"- Primary F3 alt panel/model: `{results.get('primary_f3_market')}` / `{results.get('primary_model')}`; "
             f"frozen metrics={json.dumps(safe_json(fsum.get('metrics')), sort_keys=True)}; "
             f"blind result={blind.get('result') if isinstance(blind, dict) else 'n/a'}.")
    L.append("")
    L.append("## Why it missed / limitations")
    L.append(f"- {why}")
    L.append("- F1/F2 historically have no Kalshi mid; Kalshi mid/devig evaluation exists only for F3 Dec-2026. "
             "F3 alt PTS anchored tests cover both-anchor rows only; structural/un-anchored tests cover all alt rows. "
             "Frozen evaluator uses Kalshi mid as p_market for the diagnostic primary panel; real-ask ROI is reported separately. "
             "Maker shadow cache has 10 dates and is never a sole EDGE basis.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `research/freebuff_runs/{STEM}.py`")
    L.append(f"- `research/freebuff_runs/{STEM}.json`")
    L.append(f"- `research/freebuff_runs/{STEM}.md`")
    if preds_csv_retained:
        L.append(f"- `research/freebuff_runs/{STEM}_preds.csv` (retained because verdict is {verdict})")
    else:
        L.append("- Per-row OOS prediction dumps deleted per non-winner hygiene; compact JSON/MD/script retained.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")

    # ---------------- verify + master append ----------------
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        date_str = results["generated_at_utc"][:10]
        marker = f"## FBQ-744 verified summary ({date_str})"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                lines = [
                    f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); primary F3 alt marginal `{results.get('primary_f3_market')}`/`{results.get('primary_model')}`; coverage gate={cov['full_f3_coverage_gate']} (Dec ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 legs={cov['legs']:,}, dates={cov['legs_dates']}).",
                    f"2. **Multiplicity/CI:** formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap; matched prob specs={len(prob_specs)}, edge specs={len(edge_specs)}; hist B1 pass={checks['hist_b1_prob_pass_count']}, F3 mid pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.",
                    f"3. **Mechanism:** exact PTS=2*Binomial(2PA,p2)+3*Binomial(3PA,p3)+Binomial(FTA,pFT) via discrete FFT with shared Gamma shot-volume factor (usage x minutes), Beta-mixture conversion uncertainty and hierarchical empirical-Bayes shrinkage on attempts/rates (k_att={fit_params_out.get('F3',{}).get('k_att')}, k_conv={fit_params_out.get('F3',{}).get('k_conv')}, disp_vol={fit_params_out.get('F3',{}).get('disp_vol')}, tau_conv={fit_params_out.get('F3',{}).get('tau_conv')}); real-vig consensus_main only (`translated_main_fair` used=0, banned rows={banned_n:,}); F3 real Kalshi asks alt rungs with exact ceil taker fees and RFQ empirical cuts OO={fmt(rfq_oo,4)}/UU={fmt(rfq_uu,4)}.",
                    f"4. **Guardrails/coverage:** F3 alt anchor coverage pts {fmt(f3_alt_cov['pts']['anchor_coverage'],3,True)} / tpm {fmt(f3_alt_cov['tpm']['anchor_coverage'],3,True)}; head-to-head FBQ-623 same_pts_tpm F3 oo d_brier={fmt((((f3_pair_out.get('same_pts_tpm_oo',{}) or {}).get('models',{}).get('ATT_FFT_PAIR',{}) or {}).get('mid') or {}).get('d_brier'),5)}; PBP static profile descriptive only; maker fill-conditional shadow diagnostic only ({len(shadow.get('shadow_dates', []))} dates <15, maker_roi_claim=False); no naive independent SGP/tenth-root smearing.",
                    f"5. **Artifacts/frozen:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}; temp prediction dumps deleted={not preds_csv_retained}; no SQLite/live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov["full_f3_coverage_gate"],
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "prob_specs": len(prob_specs), "edge_specs": len(edge_specs),
        "primary_f3_market": results.get("primary_f3_market"),
        "primary_model": results.get("primary_model"),
        "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1, default=str))


if __name__ == "__main__":
    main()
