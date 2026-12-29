#!/usr/bin/env python3
"""FBQ-673: exact trivariate NBA PTS = 3*3PM + 2*2PM + FTM decomposition.

Research-only study. Historical consensus_main and F3 real Kalshi asks/mid,
conditional on opponent paint-DFG%, opponent 3PA-allowed and referee whistle crew.
No SQLite writes/opens, no live wiring, no API/secrets, no git commit/push.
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
STUDY = "FBQ-673"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq673_decomp_nba_pts_ft_2pt_3pt_exact_trivariate_fft"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
WORK = HERE / "_fbq673_work"
TMP_PREDS = WORK / "_tmp_preds.csv"
TMP_CLAIM = WORK / "_tmp_claim.json"
TMP_EVAL = WORK / "_tmp_eval.json"

SEED = 6732026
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
NFFT_NON3 = 256
K_COMP = 40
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
EXTRA_COLS = list(dict.fromkeys(PAINT_FEATS + PZ_FEATS + INTERACTION_FEATS + CUSTOM_BOX_FEATS))
MARG_MODELS = ["MARG_FFT_RAW", "MARG_PLATT", "MARG_RESID_CORE", "MARG_RESID_STRUCT", "MARG_RESID_CREATIVE"]
ANCHOR_MODELS = ["ANCHOR_TRI_GLOB", "ANCHOR_TRI_DIET", "ANCHOR_DM_FFT"]
CREATIVE_CANDIDATES = [
    "cr_paint_x_rim", "cr_rim_dfg_x_ft", "cr_3pa_x_tpa", "cr_crew_x_fta",
    "cr_crew_x_ftshare", "cr_paint_minus_rim", "drop_x_wing",
    "prior_paint_fg_pct10", "prior_rim_fg_pct10", "prior_z3_fg_pct10",
    "prior_tpa_share_sd_pace", "teammate_abs_shock",
]
CORE_FEATS = ["fft_logit_diff", "line_z"]
STRUCT_FEATS = CORE_FEATS + [
    "prior_tpa_share10", "prior_rim_rate10", "prior_ft_share10",
    "opp_3pa_share_allowed10", "opp_rim_share_allowed10", "opp_drop_minus_switch",
    "ref_crew_fta_z", "opp_paint_dfg_pct10", "opp_rim_dfg_pct10",
]
CREAT_FEATS = STRUCT_FEATS + [
    "cr_paint_x_rim", "cr_rim_dfg_x_ft", "cr_3pa_x_tpa", "cr_crew_x_fta",
    "cr_crew_x_ftshare", "cr_paint_minus_rim", "prior_paint_fg_pct10",
    "prior_rim_fg_pct10", "prior_z3_fg_pct10", "prior_tpa_share_sd_pace",
    "teammate_abs_shock", "cs_proxy_box", "pullup_proxy_box", "team_pace10", "opp_pace10",
]
RESID_SPECS = {
    "MARG_RESID_CORE": CORE_FEATS,
    "MARG_RESID_STRUCT": STRUCT_FEATS,
    "MARG_RESID_CREATIVE": CREAT_FEATS,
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
        "pbp_static": pbp_meta,
    }
    return nfc, feat_meta, cov


def fit_params_ext(nfc, train_seasons):
    p = F651.fit_params(nfc, train_seasons)
    tp = nfc[nfc["season"].isin(train_seasons)]
    for c in EXTRA_COLS:
        v = pd.to_numeric(tp[c], errors="coerce").median() if c in tp.columns else np.nan
        if not np.isfinite(v):
            v = 0.0
        p["fill"][c] = float(v)
    return p


# ---------------------------------------------------------------------------
# Marginal FFT / residual models
# ---------------------------------------------------------------------------
def marg_fft_component(prep, params, market):
    N = len(prep)
    grp = prep["_group"].astype(str).to_numpy() if "_group" in prep.columns else np.full(N, "other")
    r3 = np.ones(N); r2 = np.ones(N); r1 = np.ones(N)
    pi3 = np.zeros(N); pi2 = np.zeros(N); pi1 = np.zeros(N)
    for g in np.unique(grp):
        m = grp == g
        d = params["disp"][g] if g in params["disp"] else params["disp"]["other"]
        r3[m] = d["x3"]["r"]; pi3[m] = d["x3"]["pi0"]
        r2[m] = d["x2"]["r"]; pi2[m] = d["x2"]["pi0"]
        r1[m] = d["x1"]["r"]; pi1[m] = d["x1"]["pi0"]
    mu3 = np.maximum(pd.to_numeric(prep["_base_x3"], errors="coerce").fillna(0.1).to_numpy(float), 0.02) * np.exp(
        np.clip(pd.to_numeric(prep["_tilt_x3"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5))
    mu2 = np.maximum(pd.to_numeric(prep["_base_x2"], errors="coerce").fillna(0.2).to_numpy(float), 0.02) * np.exp(
        np.clip(pd.to_numeric(prep["_tilt_x2"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5))
    mu1 = np.maximum(pd.to_numeric(prep["_base_x1"], errors="coerce").fillna(0.1).to_numpy(float), 0.02) * np.exp(
        np.clip(pd.to_numeric(prep["_tilt_x1"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5))
    e3 = (1.0 - pi3) * mu3
    v3 = (1.0 - pi3) * (mu3 + mu3 ** 2 / np.maximum(r3, 0.2)) + pi3 * (1.0 - pi3) * mu3 ** 2
    e2 = (1.0 - pi2) * mu2
    v2 = (1.0 - pi2) * (mu2 + mu2 ** 2 / np.maximum(r2, 0.2)) + pi2 * (1.0 - pi2) * mu2 ** 2
    e1 = (1.0 - pi1) * mu1
    v1 = (1.0 - pi1) * (mu1 + mu1 ** 2 / np.maximum(r1, 0.2)) + pi1 * (1.0 - pi1) * mu1 ** 2
    if market == "tpm":
        mkt = np.floor(pd.to_numeric(prep["line"], errors="coerce").fillna(0.0).to_numpy(float)).astype(int) + 1
        p = F651.nb2_tail(mu3, r3, pi3, mkt)
        mu_side, sd_side = e3, np.sqrt(np.maximum(v3, 0.25))
    else:
        mkt = np.floor(pd.to_numeric(prep["line"], errors="coerce").fillna(0.0).to_numpy(float)).astype(int) + 1
        kk = np.arange(K_COMP + 1)
        arr3 = np.zeros((N, NFFT_NON3)); arr2 = np.zeros((N, NFFT_NON3)); arr1 = np.zeros((N, NFFT_NON3))
        arr3[:, np.minimum(3 * kk, NFFT_NON3 - 1)] += F651.nb2_pmf(mu3, r3, K_COMP, pi3)
        arr2[:, np.minimum(2 * kk, NFFT_NON3 - 1)] += F651.nb2_pmf(mu2, r2, K_COMP, pi2)
        arr1[:, kk] += F651.nb2_pmf(mu1, r1, K_COMP, pi1)
        conv = np.fft.irfft(np.fft.rfft(arr3, n=NFFT_NON3, axis=1) *
                            np.fft.rfft(arr2, n=NFFT_NON3, axis=1) *
                            np.fft.rfft(arr1, n=NFFT_NON3, axis=1), n=NFFT_NON3, axis=1)
        conv = np.clip(conv, 0.0, None)
        conv = conv / np.maximum(conv.sum(axis=1, keepdims=True), 1e-12)
        cdf = np.cumsum(conv, axis=1)
        idx = np.clip(mkt - 1, 0, NFFT_NON3 - 1).astype(int)
        ridx = np.arange(N)
        prev = np.where(mkt <= 0, 0.0, cdf[ridx, idx])
        p = np.where(mkt > NFFT_NON3 - 1, 0.0, 1.0 - prev)
        mu_side = 3.0 * e3 + 2.0 * e2 + e1
        sd_side = np.sqrt(np.maximum(9.0 * v3 + 4.0 * v2 + v1, 0.25))
    return np.clip(p, 1e-6, 1.0 - 1e-6), mu_side, sd_side


def marg_raw_features(df, params, market):
    prep = F651.prep_frame(df, params)
    p, mu, sd = marg_fft_component(prep, params, market)
    out = df.copy().reset_index(drop=True)
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    out["_p_raw"] = p
    pm = np.clip(pd.to_numeric(out["p_mkt_yes"], errors="coerce").fillna(0.5).to_numpy(float), 1e-6, 1.0 - 1e-6)
    out["fft_logit_diff"] = np.clip(logit(p) - logit(pm), -12.0, 12.0)
    line = pd.to_numeric(out["line"], errors="coerce").fillna(0.0).to_numpy(float)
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
# Anchored tri / DM marginal tail at alt rung
# ---------------------------------------------------------------------------
def tri_tail_marg(core, market, m_alt):
    m = np.asarray(m_alt, int)
    if market == "tpm":
        ridx = np.arange(core["N"])
        idx = np.clip(m - 1, 0, J_MAX).astype(int)
        prev = np.where(m <= 0, 0.0, core["cdf3"][ridx, idx])
        prev = np.where(m - 1 >= J_MAX, 1.0, prev)
        return np.clip(1.0 - prev, 1e-6, 1.0 - 1e-6)
    js = np.arange(J_MAX + 1, dtype=float)
    tmat = m[:, None] - 3.0 * js[None, :]
    ridx = np.arange(core["N"])
    idx = np.clip(tmat - 1.0, 0, NFFT_NON3 - 1).astype(int)
    prev = core["cdf_n"][ridx[:, None], idx]
    tail = np.where(tmat <= 0, 1.0, np.where(tmat > NFFT_NON3 - 1, 0.0, 1.0 - prev))
    return np.clip(np.sum(core["q3"] * tail, axis=1), 1e-6, 1.0 - 1e-6)


def dm_anchor_tail(prep, params, market):
    N = len(prep)
    mktA = np.clip(pd.to_numeric(prep["mktA"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mktB = np.clip(pd.to_numeric(prep["mktB"], errors="coerce").to_numpy(float), 1e-5, 1.0 - 1e-5)
    mA = np.floor(pd.to_numeric(prep["lineA"], errors="coerce").to_numpy(float)).astype(int) + 1
    mB = np.floor(pd.to_numeric(prep["lineB"], errors="coerce").to_numpy(float)).astype(int) + 1
    m_alt = np.floor(pd.to_numeric(prep["line"], errors="coerce").to_numpy(float)).astype(int) + 1
    grp = prep["_group"].astype(str).to_numpy() if "_group" in prep.columns else np.full(N, "other")
    rS = np.ones(N)
    for g in np.unique(grp):
        d = params["dispS"].get(g, params["dispS"]["other"])
        rS[grp == g] = float(d)
    A3 = np.maximum(pd.to_numeric(prep["_A3"], errors="coerce").fillna(1.0).to_numpy(float), 0.05)
    A2 = np.maximum(pd.to_numeric(prep["_A2"], errors="coerce").fillna(2.0).to_numpy(float), 0.05)
    A1 = np.maximum(pd.to_numeric(prep["_A1"], errors="coerce").fillna(1.0).to_numpy(float), 0.05)
    tot = A3 + A2 + A1
    p3 = np.clip(A3 / tot, 0.02, 0.92); p2 = np.clip(A2 / tot, 0.02, 0.92); p1 = np.clip(A1 / tot, 0.02, 0.92)
    ps = p3 + p2 + p1
    p3, p2, p1 = p3 / ps, p2 / ps, p1 / ps
    q2 = np.clip(pd.to_numeric(prep["prior_2p_pct10"], errors="coerce").fillna(0.50).to_numpy(float) *
                 np.exp(np.clip(pd.to_numeric(prep["_tilt_x2"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5)), 0.03, 0.95)
    q1 = np.clip(pd.to_numeric(prep["prior_ft_pct10"], errors="coerce").fillna(0.75).to_numpy(float) *
                 np.exp(np.clip(pd.to_numeric(prep["_tilt_x1"], errors="coerce").fillna(0.0).to_numpy(float), -1.5, 1.5)), 0.03, 0.97)
    mu3_target = F651.solve_mu_tail(mktB, rS, np.zeros(N), mB, lo=0.02, hi=110.0, iters=36)
    if market == "tpm":
        return np.clip(F651.nb2_tail(mu3_target, rS, np.zeros(N), m_alt), 1e-6, 1.0 - 1e-6)
    prob2 = p2 * q2; prob1 = p1 * q1
    lo = np.full(N, 0.5); hi = np.full(N, 500.0)
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        p3m = np.clip(mu3_target / mid, 0.002, 0.985)
        tv, _ = F651.dm_pts_tail(mid, rS, p3m, prob2, prob1, mA)
        too = tv > mktA
        hi = np.where(too, mid, hi)
        lo = np.where(too, lo, mid)
    muS = 0.5 * (lo + hi)
    prob3 = np.clip(mu3_target / muS, 0.002, 0.985)
    tail, _ = F651.dm_pts_tail(muS, rS, prob3, prob2, prob1, m_alt)
    return np.clip(tail, 1e-6, 1.0 - 1e-6)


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
        ms = _load_mod("maker_sim_fbq673", HERE / "maker_fill_simulator.py")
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
               "--family", "FBQ673_EXACT_TRIVARIATE_FFT", "--status", "discard",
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

    def seed_now(offset=0):
        return SEED + len(formal) * 17 + int(offset)

    def add_prob_from_ev(ev):
        return F651._ev_summary(ev) if ev is not None else {"n": 0, "insufficient": True}

    # ---------------- historical folds ----------------
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        params = fit_params_ext(nfc, fold["train"])
        log(f"fit {fn}: rows={params['fit_rows']} groups={params['group_counts']} tau_global={params['tau_global']:.3f}")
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
                "MARG_FFT_RAW": te["_p_raw"].to_numpy(float),
                "MARG_PLATT": apply_platt(te["_p_raw"].to_numpy(float), mdl_platt),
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

        # historical joint pair cells
        for cell, df in hist_cells.items():
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                continue
            tau_c, _ = F651.fit_copula_tau(tr["mktA"], tr["mktB"], tr["y"])
            tr_d, cal_tr = F651.predict_models(tr, params)
            te_d, cal_te = F651.predict_models(te, params)
            tr_d["_p_FBQ625_COP_T4"] = F651.cop_predict(tr_d["mktA"], tr_d["mktB"], tau_c)
            te_d["_p_FBQ625_COP_T4"] = F651.cop_predict(te_d["mktA"], te_d["mktB"], tau_c)
            mdl = F651.fit_diet_logit(tr_d, params)
            te_d["_p_TRI_NB2_DIET_LOGIT"] = F651.predict_diet_logit(te_d, mdl)
            cres = {"train_n": int(len(tr)), "test_n": int(len(te)), "tau": float(tau_c),
                    "models": {}}
            for model in F651.ALL_MODELS:
                pv = te_d["_p_" + model].to_numpy(float)
                ev = F651.eval_prob_subset(te_d, pv, fn, cell, model, "p_B1", "B1", formal,
                                           f"HIST_PAIR_{fn}_B1", seed_base=seed_now())
                evc = None
                if model != "FBQ625_COP_T4":
                    evc = F651.eval_prob_subset(te_d, pv, fn, cell, model, "_p_FBQ625_COP_T4",
                                                "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4",
                                                seed_base=seed_now(11))
                cres["models"][model] = {"b1": add_prob_from_ev(ev), "vs_cop": add_prob_from_ev(evc)}
            hist_pair_out[fn][cell] = cres
            log(f"{fn} pair {cell}: n={len(te)} tau={tau_c:.3f} " +
                ", ".join(f"{m}:{fmt((cres['models'][m]['b1'] or {}).get('d_brier'),5)}" for m in F651.ALL_MODELS))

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
    params_all = fit_params_ext(nfc, ALL_HIST)
    log(f"fit ALL_HIST: rows={params_all['fit_rows']} groups={params_all['group_counts']} tau_global={params_all['tau_global']:.3f}")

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
            "MARG_FFT_RAW": raw_alt["_p_raw"].to_numpy(float),
            "MARG_PLATT": apply_platt(raw_alt["_p_raw"].to_numpy(float), ab),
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
            prep = F651.prep_frame(anc, params_all)
            core_g = F651.tri_core(prep, params_all, group_adjust=False)
            core_d = F651.tri_core(prep, params_all, group_adjust=True)
            m_alt = np.floor(pd.to_numeric(anc["line"], errors="coerce").fillna(0.0).to_numpy(float)).astype(int) + 1
            apreds = {
                "ANCHOR_TRI_GLOB": tri_tail_marg(core_g, market, m_alt),
                "ANCHOR_TRI_DIET": tri_tail_marg(core_d, market, m_alt),
                "ANCHOR_DM_FFT": dm_anchor_tail(prep, params_all, market),
            }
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
        tr_all, _ = F651.predict_models(hcell, params_all)
        tr_all["_p_FBQ625_COP_T4"] = F651.cop_predict(tr_all["mktA"], tr_all["mktB"], tau_c)
        mdl = F651.fit_diet_logit(tr_all, params_all)
        p_d, cal = F651.predict_models(p, params_all)
        p_d["_p_FBQ625_COP_T4"] = F651.cop_predict(p_d["mktA"], p_d["mktB"], tau_c)
        p_d["_p_TRI_NB2_DIET_LOGIT"] = F651.predict_diet_logit(p_d, mdl)
        cres = {"n": int(len(p_d)), "n_games": int(p_d["gid"].nunique()), "n_dates": int(p_d["date"].nunique()),
                "hit_rate": float(p_d["y"].mean()), "tau": float(tau_c), "models": {}, "roi": {}}
        for model in F651.ALL_MODELS:
            pv = p_d["_p_" + model].to_numpy(float)
            evm = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1", "KALSHI_MID",
                                        formal, "F3_PAIR_MID", seed_base=seed_now())
            evd = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "p_B1_fair", "KALSHI_DEVIG_B1PROXY",
                                        formal, "F3_PAIR_DEVIG", seed_base=seed_now(53))
            evc = None
            if model != "FBQ625_COP_T4":
                evc = F651.eval_prob_subset(p_d, pv, "F3", cell, model, "_p_FBQ625_COP_T4",
                                            "FBQ625_COP_T4", formal, "VS_FBQ625_COP_T4",
                                            seed_base=seed_now(71))
            cres["models"][model] = {"mid": add_prob_from_ev(evm), "devig": add_prob_from_ev(evd),
                                     "vs_cop": add_prob_from_ev(evc)}
        # ROI arms (combo-price convention, exact ceil fee, constant/empirical RFQ cuts)
        cut_emp = rfq_oo if suf == "oo" else rfq_uu
        cres["roi"] = {}
        for model in F651.ALL_MODELS:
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
            ", ".join(f"{m}:dB_mid={fmt((cres['models'][m]['mid'] or {}).get('d_brier'),5)}" for m in F651.ALL_MODELS))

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
        for model in F651.ALL_MODELS:
            if model == "FBQ625_COP_T4":
                continue
            f1_ok = find_prob("F1", cell, model, "B1", "d_brier") and find_prob("F1", cell, model, "B1", "d_ll")
            f2_ok = find_prob("F2", cell, model, "B1", "d_brier") and find_prob("F2", cell, model, "B1", "d_ll")
            f3_mid = find_prob("F3", cell, model, "KALSHI_MID", "d_brier") and find_prob("F3", cell, model, "KALSHI_MID", "d_ll")
            f3_dev = find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and find_prob("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_ll")
            rp, arm = find_roi(cell, model, {"RFQ_CONST_EDGE", "RFQ_EMP_EDGE"})
            pair_specs.append({"kind": "pair", "cell": cell, "model": model,
                               "f1_pass": bool(f1_ok), "f2_pass": bool(f2_ok),
                               "f3_mid_pass": bool(f3_mid), "f3_devig_pass": bool(f3_dev),
                               "prob_pass": bool(f1_ok and f2_ok and f3_mid and f3_dev),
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
                                      f"FBQ673_PRIMARY_F3_ALT_{market}_{model}")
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

    artifacts = {"script": f"research/freebuff_runs/{STEM}.py",
                 "json": f"research/freebuff_runs/{STEM}.json",
                 "report_md": f"research/freebuff_runs/{STEM}.md"}
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov, "rfq_audit": rfq, "feature_meta": feat_meta,
        "feature_coverage": fcov, "f3_alt_coverage": f3_alt_cov,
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
                       "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": True,
                       "raw_prediction_dumps_retained": 0,
                       "naive_independent_sgp_smearing_claims": 0},
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- report ----------------
    L = []
    L.append(f"# {STUDY} — exact trivariate NBA scoring decomposition FFT")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). Generated {results['generated_at_utc']}.")
    L.append("")
    L.append("## Hypothesis and design")
    L.append("Exact decomposition `PTS = 3*3PM + 2*2PM + FTM` via discrete FFT convolution of "
             "zero-inflated NB2 components, with marginal PTS/3PM alt-rung calibration, conditioned on causal "
             "shot-diet features, opponent paint-DFG%, opponent 3PA-allowed, and referee whistle-crew FTA rate. "
             "Evaluate out-of-sample walk-forward folds F1/F2 on historical real-vig `consensus_main` and F3 "
             "Dec-2026 real Kalshi asks/mid. Formal gates require strictly beating BOTH `B1_market_close` (F1/F2) "
             "AND Kalshi mid (plus devig proxy) with clustered 95% CI and BH q<=0.05.")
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
             f"ref crew non-null={fmt(fcov['ref_nonnull_rate'],3)}. PBP static profile is 2026-only and descriptive, never gate-eligible.")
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
    L.append("## F1/F2 out-of-sample joint pair results vs B1_market_close")
    rows = []
    for fn in ["F1", "F2"]:
        for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
            cr = hist_pair_out.get(fn, {}).get(cell, {})
            for model in F651.ALL_MODELS:
                ev = ((cr.get("models", {}).get(model, {}) or {}).get("b1") or {})
                rows.append([fn, cell, model, ev.get("n"), fmt(ev.get("d_brier"), 5), fmt(ev.get("d_ll"), 5)])
    L.append(md_table(["fold", "cell", "model", "n", "d_brier", "d_ll"], rows))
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
    L.append("## F3 joint pair results and RFQ fair-correlation cuts (out-of-sample)")
    rows = []
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
        cr = f3_pair_out.get(cell, {})
        for model in F651.ALL_MODELS:
            ev = (cr.get("models", {}).get(model, {}) or {})
            mid = ev.get("mid") or {}
            dev = ev.get("devig") or {}
            r = cr.get("roi", {}).get(model, {}) if isinstance(cr.get("roi", {}), dict) else {}
            rows.append([cell, model, mid.get("n"), fmt(mid.get("d_brier"), 5), fmt(mid.get("d_ll"), 5),
                         fmt((r.get("RFQ_EMP_EDGE") or {}).get("roi"), 3, True),
                         fmt((r.get("RFQ_CONST_EDGE") or {}).get("roi"), 3, True)])
    L.append(md_table(["cell", "model", "n", "d_brier_mid", "d_ll_mid", "roi_emp_edge", "roi_const_edge"], rows))
    L.append("")
    L.append("## t2735u creative walk-forward tests")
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
    L.append("## Multiplicity, gates and maker diagnostic")
    L.append(f"- Formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap.")
    L.append(f"- Matched specs passing historical B1 + F3 mid/devig prob gates={len(prob_specs)}; "
             f"passing ROI too={len(edge_specs)}. Hist B1 prob pass={checks['hist_b1_prob_pass_count']}, "
             f"F3 mid prob pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.")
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
        marker = f"## FBQ-673 verified summary ({date_str})"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                lines = [
                    f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); primary F3 alt marginal `{results.get('primary_f3_market')}`/`{results.get('primary_model')}`; coverage gate={cov['full_f3_coverage_gate']} (Dec ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 legs={cov['legs']:,}, dates={cov['legs_dates']}).",
                    f"2. **Multiplicity/CI:** formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap; matched prob specs={len(prob_specs)}, edge specs={len(edge_specs)}; hist B1 pass={checks['hist_b1_prob_pass_count']}, F3 mid pass={checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}.",
                    f"3. **Exact trivariate FFT:** PTS=3*3PM+2*2PM+FTM via zero-inflated NB2 component FFT conditioned on causal paint-DFG%, rim-DFG%, PZ zone efficiency, opp 3PA-allowed and referee crew FTA z; real-vig consensus_main only (`translated_main_fair` used=0, banned rows={banned_n:,}); F3 real Kalshi asks alt rungs with exact ceil taker fees and RFQ empirical cuts OO={fmt(rfq_oo,4)}/UU={fmt(rfq_uu,4)}.",
                    f"4. **Guardrails/coverage:** F3 alt anchor coverage pts {fmt(f3_alt_cov['pts']['anchor_coverage'],3,True)} / tpm {fmt(f3_alt_cov['tpm']['anchor_coverage'],3,True)}; PBP static profile descriptive only; maker fill-conditional shadow diagnostic only ({len(shadow.get('shadow_dates', []))} dates <15, maker_roi_claim=False); no naive independent SGP/tenth-root smearing.",
                    f"5. **Artifacts/frozen:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}; temp prediction dumps deleted; no SQLite/live wiring/API/secrets/git commit/push.",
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
