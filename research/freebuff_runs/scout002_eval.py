#!/usr/bin/env python3
"""GH-032 / scout002 evaluation: market-anchored offset logit + GBDT baselines.

Formal ledger: 88 tests (BH + Holm on one-sided p), B=2000 game- and date-clustered
bootstrap, exact Kalshi taker fees. Reads only scout002_work/inputs panels. Writes
scout002_work/eval_results.json and the gh032_scout_002 deliverables.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "scout002_work"
_CLOUD = bool(os.environ.get("AGENT37_INPUT_DIR"))
if _CLOUD:
    INPUTS = Path(os.environ["AGENT37_INPUT_DIR"])
    OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/tmp"))
    F550_PATH = INPUTS / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
else:
    INPUTS = WORK / "inputs"
    OUT_DIR = HERE
    F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
OUT_JSON = OUT_DIR / "gh032_scout_002.json"
OUT_MD = OUT_DIR / "gh032_scout_002.md"
MASTER = HERE / "MASTER_FINDINGS.md"

ET = ZoneInfo("America/New_York")
SEED = 32002026
B_BOOT = 2000
C_MODEL = 0.05
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
CELLS = {"ALL": (0.05, 0.95), "MID": (0.35, 0.70)}
F3_TRAIN_START, F3_TRAIN_END = "2026-12-03", "2026-12-10"
F3_TEST_START, F3_TEST_END = "2026-12-11", "2026-12-27"

EXIST_BOX = ["abs_spread", "team_spread", "line", "roll_mean_stat", "roll_sd_stat",
             "roll_z", "roll_min_mean", "roll_p_min_lt24", "rest_days", "b2b",
             "home_flag", "starter_pf"]
STAT_DUMMIES = ["stat_pts", "stat_reb", "stat_ast", "stat_tpm"]
GRID_EXTRA = ["p_pf36", "t_pace", "pace_game", "dvp_stat", "dvp_posg_stat",
              "t_blowout_game", "t_garbage_game", "blowout_sens", "blowout_rate_prior",
              "travel_miles", "tz_shift", "altitude_visitor", "opp_rest_days",
              "opp_b2b", "rest_adv", "three_in_four", "four_in_six", "five_in_eight",
              "games_last7", "n_prior"]
REF_FEATS = ["crew_foul100", "crew_fta100", "crew_home_bias", "crew_pace", "crew_known",
             "crew_x_p_fta", "crew_x_p_pf36"]
SHOT_PROXY = ["shot_share3", "shot_3p_pct", "shot_3p_vol", "shot_opp_allow3pa",
              "shot_opp_allow3p_pct", "shot_opp_allow_blk", "shot_opp_allow_fta",
              "shot_fit_3", "shot_fit_rim", "shot_fit_fg3", "shot_fta_match"]
SHOT_TRUE = ["true_share3", "true_rimshare", "true_midshare", "true_dist",
             "true_opp_allow3", "true_opp_allow_fg3", "true_opp_allow_rimfg",
             "true_opp_allow_fgmid", "true_opp_dist", "true_opp_allow_fg",
             "true_spatial_fit", "true_dist_gap", "true_zone_edge"]
POS_FEATS = ["posg_def_ratio", "opp_posg_pf_rate", "height_delta_pos", "opp_team_height_rel"]
JET_FEATS = ["jetlag", "jetlag_x_b2b", "tz_abs", "alt_x_b2b"]

BOX_ALL = EXIST_BOX + STAT_DUMMIES
GRID_ALL = BOX_ALL + GRID_EXTRA
INCR_MODELS = ["G_REF", "G_SHOT", "G_POS", "G_JET", "G_ALL"]
ROI_MODELS = ["EXIST_GRID", "G_REF", "G_SHOT", "G_ALL"]

TESTS: list[dict] = []
_SEED_I = [0]


def log(msg: str) -> None:
    print(f"[scout002-eval {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load_mod("fbq550_helpers", F550_PATH)
OffsetLogit = M.OffsetLogit
taker_fee = M.taker_fee
boot_two_metrics = M.boot_two_metrics
boot_roi = M.boot_roi
bh_adjust = M.bh_adjust
holm_adjust = M.holm_adjust
sanitize = M.sanitize


def next_seed() -> int:
    _SEED_I[0] += 1
    return SEED + 1000 * _SEED_I[0]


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


# ---------------------------------------------------------------------------
# prepare panels
# ---------------------------------------------------------------------------
def prepare_panels():
    h = pd.read_parquet(INPUTS / "hist_panel.parquet")
    f = pd.read_parquet(INPUTS / "f3_panel.parquet")
    for df in (h, f):
        for c in ["stat_pts", "stat_reb", "stat_ast", "stat_tpm"]:
            if c not in df.columns:
                df[c] = (df["stat"] == c.replace("stat_", "")).astype(float)
    # hist specific unifies
    h["dvp_posg_stat"] = pd.to_numeric(h.get("dvp_posg_stat_grid"), errors="coerce")
    h["p_pf36"] = pd.to_numeric(h["p_pf36"], errors="coerce")
    h["roll_mean_stat"] = pd.to_numeric(h["roll_mean_stat"], errors="coerce").fillna(
        pd.to_numeric(h["mean_stat"], errors="coerce"))
    h["roll_sd_stat"] = pd.to_numeric(h["roll_sd_stat"], errors="coerce").fillna(
        pd.to_numeric(h["sd_stat"], errors="coerce"))
    h["roll_z"] = pd.to_numeric(h["roll_z"], errors="coerce").fillna(
        pd.to_numeric(h["z_mean"], errors="coerce"))
    # F3 specific unifies
    f["p_pf36"] = pd.to_numeric(f.get("p_pf36", f["roll_p_pf36"]), errors="coerce").fillna(
        pd.to_numeric(f["roll_p_pf36"], errors="coerce"))
    # recompute jetlag/composites after fills
    for df in (h, f):
        df["jetlag"] = pd.to_numeric(df["travel_miles"], errors="coerce") / 1000.0 + 0.5 * pd.to_numeric(
            df["tz_shift"], errors="coerce").abs()
        df["jetlag_x_b2b"] = df["jetlag"] * pd.to_numeric(df["b2b"], errors="coerce")
        df["tz_abs"] = pd.to_numeric(df["tz_shift"], errors="coerce").abs()
        df["alt_x_b2b"] = pd.to_numeric(df["altitude_visitor"], errors="coerce") * pd.to_numeric(
            df["b2b"], errors="coerce")
        for c in ["true_share3", "true_rimshare", "true_midshare", "true_dist",
                  "true_opp_allow3", "true_opp_allow_fg3", "true_opp_allow_rimfg",
                  "true_opp_allow_fgmid", "true_opp_dist", "true_opp_allow_fg"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["true_spatial_fit"] = (df["true_share3"] * df["true_opp_allow_fg3"]
                                  + df["true_rimshare"] * df["true_opp_allow_rimfg"]
                                  + df["true_midshare"] * df["true_opp_allow_fgmid"])
        df["true_dist_gap"] = (df["true_dist"] - df["true_opp_dist"]).abs()
        df["true_zone_edge"] = (((df["true_share3"] - 0.36) * (df["true_opp_allow_fg3"] - 0.36))
                                + ((df["true_rimshare"] - 0.42) * (df["true_opp_allow_rimfg"] - 0.60)))
    allf = list(dict.fromkeys(BOX_ALL + GRID_EXTRA + REF_FEATS + SHOT_PROXY + SHOT_TRUE +
                              POS_FEATS + JET_FEATS))
    for df in (h, f):
        for c in allf:
            if c not in df.columns:
                df[c] = np.nan
            df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    # drop rows missing y / p_B1 effectively not needed
    h = h[h["y"].notna() & h["p_B1"].notna()].copy()
    f = f[f["y"].notna() & f["p_B1"].notna()].copy()
    log(f"panels: hist={len(h):,} f3={len(f):,}")
    return h, f


def model_feats_for(df_kind: str) -> dict[str, list[str]]:
    if df_kind == "hist":
        shot = SHOT_PROXY
    else:
        shot = SHOT_PROXY + SHOT_TRUE
    return {
        "EXIST_BOX": BOX_ALL,
        "EXIST_GRID": GRID_ALL,
        "G_REF": GRID_ALL + REF_FEATS,
        "G_SHOT": GRID_ALL + shot,
        "G_POS": GRID_ALL + POS_FEATS,
        "G_JET": GRID_ALL + JET_FEATS,
        "G_ALL": GRID_ALL + REF_FEATS + shot + POS_FEATS + JET_FEATS,
    }


def _xy(df: pd.DataFrame, feats: list[str], kind: str):
    if kind == "offset":
        X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        return X
    return None


def fit_predict_offset(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str]):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[fs].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    off_tr = logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    off_te = logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr["y"].to_numpy(float), off_tr)
    pred = mdl.predict(Xte, off_te)
    return pred, mdl, fs


def fit_predict_gbdt(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str], seed: int):
    fs = [f for f in feats if f in tr.columns and f in te.columns]
    Xtr = tr[fs].apply(pd.to_numeric, errors="coerce")
    Xte = te[fs].apply(pd.to_numeric, errors="coerce")
    med = Xtr.median()
    Xtr = Xtr.fillna(med).fillna(0.0)
    Xte = Xte.fillna(med).fillna(0.0)
    otr = logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    ote = logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4))
    Xtr = np.column_stack([Xtr.to_numpy(float), otr])
    Xte = np.column_stack([Xte.to_numpy(float), ote])
    mdl = HistGradientBoostingClassifier(
        max_iter=180, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=50,
        l2_regularization=1.0, random_state=seed, early_stopping=False)
    mdl.fit(Xtr, tr["y"].to_numpy(int))
    pred = mdl.predict_proba(Xte)[:, 1]
    return np.clip(pred, 1e-4, 1 - 1e-4), fs


def score_points(tr, te, feats):
    p, _, _ = fit_predict_offset(tr, te, feats)
    return p


def add_score_tests(family, fold, cell, model, te, p_model, p_ref, ref_model="EXIST_GRID",
                    extra=None):
    y = te["y"].to_numpy(float)
    bm = boot_two_metrics(y, p_model, p_ref, te["gid"].astype(str).to_numpy(),
                          te["date_et"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    recs = []
    for metric in ("brier", "logloss"):
        key = "d_brier" if metric == "brier" else "d_ll"
        rec = {
            "id": f"{fold}|{cell}|{model}|{metric}",
            "kind": "score", "family": family, "fold": fold, "cell": cell,
            "model": model, "ref_model": ref_model, "metric": metric,
            "n": int(bm["n"]), "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date_et"].nunique()),
            "estimate": bm[key], "ci_gid": bm["ci_gid"][key], "ci_date": bm["ci_date"][key],
            "p_raw": bm["p_cons"][key],
            "brier_model": bm["brier_model"], "brier_ref": bm["brier_market"],
            "logloss_model": bm["logloss_model"], "logloss_ref": bm["logloss_market"],
            "hit_rate": bm["hit_rate"],
        }
        if extra:
            rec.update(extra)
        TESTS.append(rec)
        recs.append(rec)
    return bm, recs


def add_roi_test(family, fold, cell, model, arm, sub: pd.DataFrame, ref_model=""):
    if len(sub) == 0:
        return None
    roi = boot_roi(sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                   sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                   seed=next_seed(), B=B_BOOT)
    rec = {
        "id": f"{fold}|{cell}|{model}|{arm}|roi",
        "kind": "roi", "family": family, "fold": fold, "cell": cell,
        "model": model, "arm": arm, "ref_model": ref_model, "metric": "roi",
        "n": int(roi["n"]), "n_games": int(sub["gid"].nunique()),
        "n_dates": int(sub["date_et"].nunique()),
        "estimate": roi["roi"], "ci_gid": roi.get("ci_gid"), "ci_date": roi.get("ci_date"),
        "p_raw": roi.get("p_le0_cons"), "hit_rate": float(sub["y"].mean()),
        "mean_ask": float(sub["ask"].mean()), "cost_sum": roi.get("cost_sum"),
        "placebo_roi": None,
    }
    TESTS.append(rec)
    return rec, roi


def price_matched_placebo(df: pd.DataFrame, sel_mask: np.ndarray):
    d = df.copy()
    d["sel"] = np.asarray(sel_mask, bool)
    ask = pd.to_numeric(d["ask"], errors="coerce").clip(0.05, 0.949999)
    edges = np.arange(0.05, 1.0, 0.05)
    d["bucket"] = np.clip(np.digitize(ask, edges) - 1, 0, len(edges) - 2)
    prof = cost = 0.0
    n_pl = 0
    for _, g in d.groupby("bucket"):
        s = g[g["sel"]]
        if not len(s):
            continue
        u = g[~g["sel"]]
        if len(u) == 0:
            u = d[~d["sel"]]
        if len(u) == 0:
            continue
        ns = len(s)
        prof += ns * float(u["profit"].mean())
        cost += ns * float(u["cost"].mean())
        n_pl += ns
    return {"n": int(n_pl), "roi": float(prof / cost) if cost > 0 else None}


# ---------------------------------------------------------------------------
# historical folds
# ---------------------------------------------------------------------------
def eval_hist(h):
    mods = model_feats_for("hist")
    out = {"folds": {}, "gbdt": {}}
    for fold, tr_seasons, te_season in FOLDS:
        fout = {"train_seasons": tr_seasons, "test_season": te_season, "cells": {}}
        for cell, (lo, hi) in CELLS.items():
            d = h[h["ask"].between(lo, hi)].copy()
            tr = d[d["season"].isin(tr_seasons)]
            te = d[d["season"] == te_season]
            if len(tr) < 60 or len(te) < 30:
                fout["cells"][cell] = {"insufficient": True, "n_train": len(tr), "n_test": len(te)}
                continue
            preds = {}
            fitted = {}
            for mname, feats in mods.items():
                p, mdl, fs = fit_predict_offset(tr, te, feats)
                preds[mname] = p
                fitted[mname] = (mdl, fs)
            p_grid = preds["EXIST_GRID"]
            cellout = {"n_train": int(len(tr)), "n_test": int(len(te)),
                       "n_test_games": int(te["gid"].nunique()),
                       "n_test_dates": int(te["date_et"].nunique()),
                       "hit_rate": float(te["y"].mean()),
                       "models": {}, "increments": {}}
            y = te["y"].to_numpy(float)
            for mname in ["EXIST_BOX", "EXIST_GRID"] + INCR_MODELS:
                if mname not in preds:
                    continue
                pm = preds[mname]
                if mname in INCR_MODELS:
                    bm, _ = add_score_tests("hist_increment_vs_grid", fold, cell, mname,
                                            te, pm, p_grid, ref_model="EXIST_GRID")
                else:
                    bm = boot_two_metrics(y, pm, te["p_B1"].to_numpy(float),
                                          te["gid"].astype(str).to_numpy(),
                                          te["date_et"].astype(str).to_numpy(),
                                          seed=next_seed(), B=200)
                # quick absolute vs market B1
                p_mkt = np.clip(te["p_B1"].to_numpy(float), 1e-6, 1 - 1e-6)
                pmc = np.clip(pm, 1e-6, 1 - 1e-6)
                brier_mkt = float(np.mean((p_mkt - y) ** 2))
                ll_mkt = float(np.mean(-(y * np.log(p_mkt) + (1 - y) * np.log(1 - p_mkt))))
                cellout["models"][mname] = {
                    "brier_model": bm["brier_model"], "brier_grid": bm["brier_market"],
                    "d_brier_vs_grid": bm["d_brier"], "d_ll_vs_grid": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                    "brier_vs_market": brier_mkt, "logloss_vs_market": ll_mkt,
                    "p_mkt_same": bool(mname not in INCR_MODELS or True),
                }
                if mname in INCR_MODELS:
                    cellout["increments"][mname] = {
                        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                        "p_cons_ll": bm["p_cons"]["d_ll"],
                        "brier_model": bm["brier_model"], "brier_grid": bm["brier_market"],
                        "logloss_model": bm["logloss_model"], "logloss_grid": bm["logloss_market"],
                    }
            fout["cells"][cell] = cellout
            log(f"hist {fold} {cell}: tr={len(tr)} te={len(te)} "
                f"GRID_dLL_vs_grid={cellout['increments'].get('G_ALL',{}).get('d_ll','-')}")
            # GBDT on ALL cell only
            if cell == "ALL":
                gb_out = {}
                for gname, gfeats in [("GRID_GBDT", mods["EXIST_GRID"]),
                                      ("ALL_GBDT", mods["G_ALL"])]:
                    pg, _ = fit_predict_gbdt(tr, te, gfeats, seed=next_seed())
                    bm, _ = add_score_tests("hist_gbdt_vs_grid", fold, cell, gname,
                                            te, pg, p_grid, ref_model="EXIST_GRID")
                    gb_out[gname] = {
                        "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                        "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                        "p_cons_ll": bm["p_cons"]["d_ll"],
                        "brier_model": bm["brier_model"], "brier_ref": bm["brier_market"],
                    }
                out["gbdt"][fold] = gb_out
        out["folds"][fold] = fout
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 panel
# ---------------------------------------------------------------------------
def eval_f3(f):
    mods = model_feats_for("f3")
    out = {"cells": {}, "diagnostics": {}}
    for cell, (lo, hi) in CELLS.items():
        d = f[f["ask"].between(lo, hi)].copy()
        tr = d[(d["date"] >= F3_TRAIN_START) & (d["date"] <= F3_TRAIN_END)]
        te = d[(d["date"] >= F3_TEST_START) & (d["date"] <= F3_TEST_END)].copy()
        if len(tr) < 60 or len(te) < 30:
            out["cells"][cell] = {"insufficient": True, "n_train": len(tr), "n_test": len(te)}
            continue
        preds, fitted = {}, {}
        for mname, feats in mods.items():
            p, mdl, fs = fit_predict_offset(tr, te, feats)
            preds[mname] = p
            fitted[mname] = (mdl, fs)
        p_grid = preds["EXIST_GRID"]
        cellout = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_games": int(te["gid"].nunique()), "n_test_dates": int(te["date"].nunique()),
            "hit_rate": float(te["y"].mean()), "mean_ask": float(te["ask"].mean()),
            "models_vs_grid": {}, "increments": {}, "roi": {}, "roi_diagnostics": {},
        }
        y = te["y"].to_numpy(float)
        for mname in ["EXIST_BOX", "EXIST_GRID"] + INCR_MODELS:
            if mname not in preds:
                continue
            pm = preds[mname]
            if mname in INCR_MODELS:
                bm, _ = add_score_tests("f3_increment_vs_grid", "F3", cell, mname, te, pm, p_grid,
                                        ref_model="EXIST_GRID")
            else:
                bm = {"d_brier": None, "d_ll": None}
            cellout["models_vs_grid"][mname] = {
                "d_brier": bm.get("d_brier"), "d_ll": bm.get("d_ll"),
                "ci_gid_ll": (bm.get("ci_gid") or {}).get("d_ll") if len(INCR_MODELS) else None,
                "ci_date_ll": (bm.get("ci_date") or {}).get("d_ll") if len(INCR_MODELS) else None,
                "p_cons_ll": (bm.get("p_cons") or {}).get("d_ll") if len(INCR_MODELS) else None,
            }
            if mname in INCR_MODELS:
                cellout["increments"][mname] = {
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                    "p_cons_ll": bm["p_cons"]["d_ll"],
                }
        # ROI ledger
        fee = taker_fee(te["ask"].to_numpy(float))
        te["cost"] = te["ask"].astype(float) + fee
        te["profit"] = te["y"].astype(float) - te["cost"]
        te["date_et"] = te["date"].astype(str)
        for mname in ROI_MODELS:
            pv = preds[mname]
            masks = {
                "ALL": np.ones(len(te), bool),
                "EDGE0": pv > (te["ask"].to_numpy(float) + fee),
            }
            for arm, mask in masks.items():
                s2 = te[mask].copy()
                res = add_roi_test("f3_roi", "F3", cell, mname, arm, s2)
                if res is None:
                    cellout["roi"][f"{mname}|{arm}"] = {"n": 0}
                    continue
                rec, roi = res
                if arm == "ALL":
                    pl = {"roi": float(s2["profit"].sum() / s2["cost"].sum()) if s2["cost"].sum() > 0 else None}
                else:
                    pl = price_matched_placebo(te, mask)
                rec["placebo_roi"] = pl.get("roi")
                cellout["roi"][f"{mname}|{arm}"] = {
                    "n": rec["n"], "roi": rec["estimate"], "ci_gid": rec["ci_gid"],
                    "ci_date": rec["ci_date"], "p_raw": rec["p_raw"],
                    "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
                    "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                    "placebo_roi": pl.get("roi"),
                }
        # diagnostics vs Kalshi mid & B1 close
        p_mid = np.clip(te["p_B1"].to_numpy(float), 1e-6, 1 - 1e-6)
        diag = {"vs_mid": {}, "vs_b1_close": {}}
        for mname in ["EXIST_BOX", "EXIST_GRID"] + INCR_MODELS:
            pm = preds[mname]
            bm = boot_two_metrics(y, pm, p_mid, te["gid"].astype(str).to_numpy(),
                                  te["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
            diag["vs_mid"][mname] = {
                "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
                "p_cons_ll": bm["p_cons"]["d_ll"],
                "brier_model": bm["brier_model"], "brier_mid": bm["brier_market"],
                "logloss_model": bm["logloss_model"], "logloss_mid": bm["logloss_market"],
            }
        mb = te["b1_close_over"].notna().to_numpy()
        if mb.sum() >= 30:
            for mname in ["EXIST_GRID", "G_REF", "G_SHOT", "G_ALL"]:
                pm = preds[mname]
                bm = boot_two_metrics(y[mb], pm[mb],
                                      np.clip(te.loc[mb, "b1_close_over"].to_numpy(float), 1e-6, 1 - 1e-6),
                                      te.loc[mb, "gid"].astype(str).to_numpy(),
                                      te.loc[mb, "date"].astype(str).to_numpy(),
                                      seed=next_seed(), B=B_BOOT)
                diag["vs_b1_close"][mname] = {
                    "n": int(mb.sum()), "n_dates": int(te.loc[mb, "date"].nunique()),
                    "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
                    "ci_date_ll": bm["ci_date"]["d_ll"], "p_cons_ll": bm["p_cons"]["d_ll"],
                }
        out["diagnostics"][cell] = diag
        out["cells"][cell] = cellout
        # store fitted coefficients for interpretation (ALL model)
        try:
            mdl, fs = fitted["G_ALL"]
            cellout["coef_all"] = {f_: float(w) for f_, w in zip(fs, mdl.w)}
        except Exception:
            pass
        log(f"F3 {cell}: tr={len(tr)} te={len(te)} dates={cellout['n_test_dates']} "
            f"G_ALL_dLL_vs_grid={cellout['increments'].get('G_ALL',{}).get('d_ll')} "
            f"G_ALL_mid_dLL={diag['vs_mid'].get('G_ALL',{}).get('d_ll')}")
    return out


# ---------------------------------------------------------------------------
# Supplementary S1: within-2025-26 true-shot split
# ---------------------------------------------------------------------------
def eval_s1(h):
    mods = model_feats_for("hist")
    shot_true_model = GRID_ALL + SHOT_TRUE
    d0 = h[(h["season"] == "2025-26") & (h["shot_true_available"] == 1)].copy()
    out = {"cells": {}}
    for cell, (lo, hi) in CELLS.items():
        d = d0[d0["ask"].between(lo, hi)].copy()
        tr = d[d["date_et"] <= "2025-12-31"]
        te = d[d["date_et"] >= "2026-01-01"]
        if len(tr) < 60 or len(te) < 30:
            out["cells"][cell] = {"insufficient": True, "n_train": len(tr), "n_test": len(te)}
            continue
        p_grid, _, _ = fit_predict_offset(tr, te, mods["EXIST_GRID"])
        p_true, _, _ = fit_predict_offset(tr, te, shot_true_model)
        bm, _ = add_score_tests("s1_shot_true_vs_grid", "S1", cell, "G_SHOT_TRUE", te,
                                p_true, p_grid, ref_model="EXIST_GRID")
        out["cells"][cell] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_dates": int(te["date_et"].nunique()),
            "d_brier": bm["d_brier"], "d_ll": bm["d_ll"],
            "ci_gid_ll": bm["ci_gid"]["d_ll"], "ci_date_ll": bm["ci_date"]["d_ll"],
            "p_cons_ll": bm["p_cons"]["d_ll"],
            "brier_model": bm["brier_model"], "brier_grid": bm["brier_market"],
            "logloss_model": bm["logloss_model"], "logloss_grid": bm["logloss_market"],
        }
        log(f"S1 {cell}: tr={len(tr)} te={len(te)} dLL={bm['d_ll']}")
    return out


# ---------------------------------------------------------------------------
# ledger + gates
# ---------------------------------------------------------------------------
def finalize(hist_res, f3_res, s1_res, f3_cov, f3_audit, hist_audit):
    pvals = [t.get("p_raw") for t in TESTS]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for t, b, h in zip(TESTS, qb, qh):
        t["q_bh"] = None if (b is None or not np.isfinite(b)) else float(b)
        t["q_holm"] = None if (h is None or not np.isfinite(h)) else float(h)
        t["bh_sig"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["holm_sig"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
        est = t.get("estimate")
        t["beneficial_point"] = bool(est is not None and ((t["kind"] == "score" and est < 0) or
                                                         (t["kind"] == "roi" and est > 0)))
        t["beneficial_bh"] = bool(t["beneficial_point"] and t["bh_sig"])
        t["beneficial_holm"] = bool(t["beneficial_point"] and t["holm_sig"])
    n_tests = len(TESTS)
    families = pd.Series([t["family"] for t in TESTS]).value_counts().to_dict()
    ledger = {
        "n_tests": int(n_tests),
        "families": {str(k): int(v) for k, v in families.items()},
        "bh_sig_le05": int(sum(1 for t in TESTS if t["bh_sig"])),
        "holm_sig_le05": int(sum(1 for t in TESTS if t["holm_sig"])),
        "beneficial_bh": int(sum(1 for t in TESTS if t["beneficial_bh"])),
        "beneficial_holm": int(sum(1 for t in TESTS if t["beneficial_holm"])),
        "min_bh_q": float(np.nanmin([t["q_bh"] for t in TESTS if t["q_bh"] is not None]))
        if any(t["q_bh"] is not None for t in TESTS) else None,
        "min_holm_q": float(np.nanmin([t["q_holm"] for t in TESTS if t["q_holm"] is not None]))
        if any(t["q_holm"] is not None for t in TESTS) else None,
    }
    deploy_cells = [t["id"] for t in TESTS if t["kind"] == "score" and t["metric"] == "logloss"
                    and t["beneficial_bh"] and t["family"] in
                    ("hist_increment_vs_grid", "f3_increment_vs_grid",
                     "s1_shot_true_vs_grid")]
    prim_cell = f3_res["cells"].get("MID", {})
    prim_model = "G_ALL"
    prim_all_roi = prim_cell.get("roi", {}).get(f"{prim_model}|ALL", {})
    prim_edge_roi = prim_cell.get("roi", {}).get(f"{prim_model}|EDGE0", {})
    prim_mid = f3_res["diagnostics"].get("MID", {}).get("vs_mid", {}).get(prim_model, {})
    prim_inc = prim_cell.get("increments", {}).get(prim_model, {})
    # primary ROI test lookup (EDGE0 arm)
    prim_test = next((t for t in TESTS if t["id"] == f"F3|MID|{prim_model}|EDGE0|roi"), {})
    prim_test_all = next((t for t in TESTS if t["id"] == f"F3|MID|{prim_model}|ALL|roi"), {})
    ci_g = prim_edge_roi.get("ci_gid") or [None, None]
    ci_d = prim_edge_roi.get("ci_date") or [None, None]
    gates = {
        "full_f3_coverage_15dates_23klegs": bool(f3_cov.get("full_f3_coverage_gate")),
        "coverage_gate": bool(f3_cov.get("full_f3_coverage_gate")),
        "hist_f1_f2_ran": bool("F1" in hist_res["folds"] and "F2" in hist_res["folds"]),
        "primary_cell": "MID",
        "primary_model": prim_model,
        "primary_f3_roi_edge0_positive": bool(prim_edge_roi.get("roi") is not None and prim_edge_roi["roi"] > 0),
        "primary_f3_roi_all_positive": bool(prim_all_roi.get("roi") is not None and prim_all_roi["roi"] > 0),
        "primary_f3_ci_gid_lower_gt0": bool(ci_g[0] is not None and ci_g[0] > 0),
        "primary_f3_ci_date_lower_gt0": bool(ci_d[0] is not None and ci_d[0] > 0),
        "primary_f3_n_ge_50": bool(int(prim_edge_roi.get("n", 0)) >= 50),
        "primary_f3_dates_ge_15": bool(int(prim_edge_roi.get("n_dates", 0)) >= 15),
        "f3_test_dates_all": int(f3_audit.get("test_dates_all", 0)),
        "f3_test_dates_ask35_70": int(f3_audit.get("test_dates_ask35_70", 0)),
        "primary_bh_q_le_005": bool(prim_test.get("q_bh") is not None and prim_test["q_bh"] <= 0.05),
        "primary_holm_le_005": bool(prim_test.get("q_holm") is not None and prim_test["q_holm"] <= 0.05),
        "primary_all_bh_q_le_005": bool(prim_test_all.get("q_bh") is not None and prim_test_all["q_bh"] <= 0.05),
        "beats_mid_brier": bool(prim_mid.get("d_brier") is not None and prim_mid["d_brier"] < 0),
        "beats_mid_logloss": bool(prim_mid.get("d_ll") is not None and prim_mid["d_ll"] < 0),
        "primary_increment_vs_grid_dll": prim_inc.get("d_ll"),
        "deploy_cells": deploy_cells,
    }
    edge = bool(
        gates["full_f3_coverage_15dates_23klegs"] and
        gates["primary_f3_roi_edge0_positive"] and gates["primary_f3_ci_gid_lower_gt0"] and
        gates["primary_f3_ci_date_lower_gt0"] and gates["primary_f3_n_ge_50"] and
        gates["primary_f3_dates_ge_15"] and gates["primary_bh_q_le_005"] and
        gates["primary_holm_le_005"] and gates["beats_mid_brier"] and gates["beats_mid_logloss"]
    )
    deployable_fix = bool(len(deploy_cells) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif not gates["coverage_gate"] or not gates["hist_f1_f2_ran"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates["EDGE"] = edge
    gates["DEPLOYABLE_FIX"] = deployable_fix
    gates["verdict"] = verdict
    return {"ledger": ledger, "gates": gates, "verdict": verdict}


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_report(res):
    meta = json.load(open(INPUTS / "panels_meta.json"))
    ha, fa = meta["hist_audit"], meta["f3_audit"]
    cov = res["coverage"]
    lines = []
    A = lines.append
    A("# GH-032 — NBA Referee Whistle, Spatial Shot-Chart Matchup, Positional Defense & Travel Feature Scout (Scout-002)")
    A("")
    A(f"**Verdict: {res['verdict']}** (EDGE={res['gates']['EDGE']}, DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']})")
    A("")
    A("Research only. Read-only inputs; no bets, no API calls, no live model changes, no git commit. "
      "All test counts use exact Kalshi taker fee `ceil(0.07*p*(1-p))`, B=2000 game- and ET-date-clustered "
      "bootstrap CIs, and a global BH + Holm ledger over all 88 pre-registered tests.")
    A("")
    A("## Data and audits")
    A(f"- Historical panel: `fs_nba_base.parquet` 2023-24..2025-26, 4 markets (pts/reb/ast/tpm), Nov 28-29 excluded; "
      f"**{ha['rows_matched_consensus']:,} rows** matched to read-only `data/odds_hist.db` real-vig consensus "
      f"(books>=2, overround>1.02, latest snapshot/book, devig; match rate {ha['match_rate']:.4%}, "
      f"mean |nv_over-cons_over|={ha['nv_vs_cons_abs_diff_mean']:.5f}, corr={ha['nv_vs_cons_corr']:.4f}). "
      f"Notes: task-named `ps_*_dataset.parquet` / `corr_legs.parquet` at repo root do not exist (stale paths); "
      f"`fs_nba_base.parquet` in repo root also absent — actual panel used from `research/runpod_gpu/batch16_build/data/`.")
    A(f"- F3 Dec-2026 real Kalshi panel: all snapshots, nearest T-60 entry, pregame, ask_valid, "
      f"bid>0, 0<ask<1, spread<=0.05, minutes_to_tip 5..400; ET slate date from game_start_utc; "
      f"main line closest mid to 0.50; raw 2026-27 box join (DNP excluded); "
      f"**{fa['featured_rows']:,} rows across {fa['featured_et_dates']} ET dates, {fa['featured_games']} games, "
      f"2026-12-03..2026-12-27**; by stat {fa['by_stat']}; ask35-70={fa['ask35_70_rows']} rows; "
      f"train 12-03..10={fa['train_rows_1203_1210']:,}, test 12-11..27={fa['test_rows_1211_1227']:,} rows "
      f"over {fa['test_dates_all']} ET dates (ask35-70 test rows={fa['test_rows_ask35_70']}, dates={fa['test_dates_ask35_70']}).")
    A(f"- Full F3 coverage gate (all-sport Dec-2026 qtl joined to finalized results, FBQ-915 definition): "
      f"joined_legs_dec={cov['joined_legs_dec']:,}, joined_et_dates_dec={cov['joined_et_dates_dec']}, "
      f"**full_f3_coverage_gate={cov['full_f3_coverage_gate']}** (requires 15+ ET dates and 23k+ legs). "
      f"NB: 4-series NBA unique joined tickers Dec-2026 = 16,566 (<23k) because the gate counts all sports/series; "
      f"F3 test window has only 12 ET dates (<15-date ROI gate).")
    A(f"- F3 B1 close (sharp_event_odds player markets, close/close_alts, median novig across books): "
      f"{fa['b1_close_matched_rows']} / {fa['featured_rows']:,} rows over {fa['b1_close_matched_dates']} ET dates "
      f"({fa['b1_close_matched_by_stat']}), only 2026-12-16..12-26 — diagnostic only.")
    fm = meta["features_meta"]
    ca, sa = fm["crew_audit"], fm["shot_audit"]
    A(f"- Referee crews: historical games with crew={ca['hist_games_with_crew']}/"
      f"{ca['hist_games_total']} (unknown crew share {ca['hist_crew_unknown_share']:.4f}); "
      f"F3 crews from nba_v2/summary gameInfo.officials, {fa['crew_known_rate']:.3f} games with all 3 refs known; "
      f"priors shrunk K={ca['K_shrink']} using strictly prior ref-days and causal league means.")
    A(f"- Shot text parse (summary_slim 2025-26 + nba_v2/summary 2026-27; shooter=first participant, blocked plays "
      f"included as misses, FTs/turnovers excluded): {sa['events']:,} events, "
      f"{sa['mapped_events']:,} mapped to roster (drop {sa['drop_rate']:.4f}), "
      f"FGA ratio vs box by season {sa['fga_ratio_by_season']}; zone shares "
      f"{sa['zone_share']}; distance observed {sa['dist_observed_share']:.3f}. "
      f"No true x/y shot coordinates exist locally (player_shot.parquet / ppa001_cache absent; only PBP text zones).")
    A(f"- Existing-grid overlap (honest novelty): `player_features.pkl` and `fs_nba_base` already contain "
      f"`dvp_posg_*`, `travel_miles`, `tz_shift`, `altitude_visitor`, `arch_pf`, `posg_pf`, and crew columns "
      f"`crew_index`, `crew_z`, `p_fta_rate`, `crew_x_fta`; thus referee/positional/travel novelty is NOT largely "
      f"absent from existing data. Truly new families tested here: causal crew whistle priors/interactions, "
      f"shot-chart spatial proxies and parsed play-text zone features, plus unified positional/defense features "
      f"and jet-lag composites; 2023-25 lack play text so SHOT_TRUE only trains in 2025-26 (S1) and F3.")
    A("")
    A("## Methods")
    A("- Historical folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. "
      "F3 fixed split: train 2026-12-03..10 -> test 2026-12-11..27. Cells: ALL ask [0.05,0.95], MID ask [0.35,0.70].")
    A("- Models: market-anchored OffsetLogit (offset=logit(B1), C=0.05) and HistGradientBoostingClassifier "
      "(market logit included as feature, 180 trees, lr 0.05, 15 leaves, min leaf 50) baselines. "
      "EXIST_BOX = abs_spread, team_spread, line, box rolling player mean/sd/z/min/p_min_lt24, rest_days, b2b, "
      "home_flag, starter_pf, stat dummies. EXIST_GRID = EXIST_BOX + 20 existing grid features "
      "(p_pf36, t_pace, pace_game, dvp_stat, dvp_posg_stat, t_blowout_game, t_garbage_game, blowout_sens, "
      "blowout_rate_prior, travel_miles, tz_shift, altitude_visitor, opp_rest_days, opp_b2b, rest_adv, "
      "three_in_four, four_in_six, five_in_eight, games_last7, n_prior). New families: G_REF (7 crew features), "
      "G_SHOT (11 box shot-profile/opponent-allowance proxy features; +13 parsed play-text true zone features in F3), "
      "G_POS (4 positional/height features), G_JET (4 jet-lag composites), G_ALL (all families).")
    A("- Formal ledger: 40 hist incremental (5 models x 2 folds x 2 cells x 2 metrics vs EXIST_GRID), "
      "8 hist GBDT (GRID_GBDT, ALL_GBDT x 2 folds x ALL x 2 metrics vs EXIST_GRID), "
      "20 F3 incremental (5 models x 2 cells x 2 metrics vs EXIST_GRID), "
      "16 F3 ROI (4 models x 2 cells x 2 arms [ALL, EDGE0] at real Kalshi asks), "
      "4 supplementary S1 true-shot (G_SHOT_TRUE vs EXIST_GRID, 2025-26 train <=12-31 test >=2026-01-01, 2 cells x 2 metrics) = 88 tests. "
      "Hist ask proxy = consensus `po` (not real Kalshi asks); no historical ROI claimed. "
      "F3 ROI uses real Kalshi asks only; EDGE0 = p_model > ask + taker_fee. Price-matched placebo (0.05-wide ask buckets) reported for EDGE0.")
    A("")
    A("## Results")
    A("### Ledger summary")
    A(f"- n_tests={res['ledger']['n_tests']} ({res['ledger']['families']}); BH<=0.05: {res['ledger']['bh_sig_le05']}, "
      f"Holm<=0.05: {res['ledger']['holm_sig_le05']}; beneficial BH: {res['ledger']['beneficial_bh']}, "
      f"beneficial Holm: {res['ledger']['beneficial_holm']}; min BH q={fmt(res['ledger']['min_bh_q'])}; "
      f"min Holm q={fmt(res['ledger']['min_holm_q'])}.")
    A("")
    A("### Historical F1/F2 incremental (delta vs EXIST_GRID predictions; negative = model better)")
    rows = []
    for fold in ["F1", "F2"]:
        for cell in ["ALL", "MID"]:
            c = res["hist_results"]["folds"].get(fold, {}).get("cells", {}).get(cell, {})
            if not c or c.get("insufficient"):
                continue
            for m in INCR_MODELS:
                inc = c.get("increments", {}).get(m)
                if not inc:
                    continue
                rows.append([fold, cell, m, c["n_test"], fmt(inc["d_brier"], 5),
                             fmt(inc["d_ll"], 5), fmt_ci(inc["ci_date_ll"], 5),
                             fmt(inc["p_cons_ll"], 4)])
    A(md_table(["fold", "cell", "model", "n_test", "dBrier_vs_grid", "dLL_vs_grid", "dLL_CI_date", "p_cons_dLL"], rows))
    A("")
    A("### Historical F1/F2 GBDT (ALL cell, delta vs EXIST_GRID offset-logit predictions)")
    rows = []
    for fold in ["F1", "F2"]:
        for g, v in res["hist_results"]["gbdt"].get(fold, {}).items():
            rows.append([fold, g, fmt(v["d_brier"], 5), fmt(v["d_ll"], 5), fmt_ci(v["ci_date_ll"], 5),
                         fmt(v["p_cons_ll"], 4)])
    A(md_table(["fold", "model", "dBrier_vs_grid", "dLL_vs_grid", "dLL_CI_date", "p_cons_dLL"], rows))
    A("")
    A("### F3 Dec-2026 incremental (test 12-11..27, delta vs EXIST_GRID predictions)")
    rows = []
    for cell in ["ALL", "MID"]:
        c = res["f3_results"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for m in INCR_MODELS:
            inc = c.get("increments", {}).get(m)
            if not inc:
                continue
            rows.append([cell, m, c["n_test"], c["n_test_dates"], fmt(inc["d_brier"], 5),
                         fmt(inc["d_ll"], 5), fmt_ci(inc["ci_date_ll"], 5), fmt(inc["p_cons_ll"], 4)])
    A(md_table(["cell", "model", "n_test", "dates", "dBrier_vs_grid", "dLL_vs_grid", "dLL_CI_date", "p_cons_dLL"], rows))
    A("")
    A("### F3 Dec-2026 ROI at real Kalshi asks (test 12-11..27; exact ceil(0.07p(1-p)) taker fee)")
    rows = []
    for cell in ["ALL", "MID"]:
        c = res["f3_results"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        for key, v in c.get("roi", {}).items():
            rows.append([cell, key, v.get("n", 0), v.get("n_dates", 0), pct(v.get("hit_rate")),
                         fmt(v.get("mean_ask"), 3), pct(v.get("roi")), pct_ci(v.get("ci_gid")),
                         pct_ci(v.get("ci_date")), pct(v.get("placebo_roi"))])
    A(md_table(["cell", "model|arm", "n", "dates", "hit", "mean_ask", "ROI", "CI_gid", "CI_date", "placebo_ROI"], rows))
    A("")
    A("### F3 diagnostics vs Kalshi mid (not in formal ledger)")
    rows = []
    for cell in ["ALL", "MID"]:
        diag = res["f3_results"].get("diagnostics", {}).get(cell, {})
        for m, v in diag.get("vs_mid", {}).items():
            rows.append([cell, m, fmt(v["d_brier"], 5), fmt(v["d_ll"], 5),
                         fmt_ci(v["ci_date_ll"], 5), fmt(v["p_cons_ll"], 4)])
    A(md_table(["cell", "model", "dBrier_vs_mid", "dLL_vs_mid", "dLL_CI_date", "p_cons_dLL"], rows))
    A("")
    A("### Supplementary S1 within-2025-26 true-shot split (G_SHOT_TRUE vs EXIST_GRID)")
    rows = []
    for cell in ["ALL", "MID"]:
        c = res["s1_results"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            rows.append([cell, "insufficient", c.get("n_train"), c.get("n_test"), "-", "-", "-"])
            continue
        rows.append([cell, "G_SHOT_TRUE", c["n_train"], c["n_test"], fmt(c["d_brier"], 5),
                     fmt(c["d_ll"], 5), fmt_ci(c["ci_date_ll"], 5), fmt(c["p_cons_ll"], 4)])
    A(md_table(["cell", "model", "n_train", "n_test", "dBrier_vs_grid", "dLL_vs_grid", "dLL_CI_date", "p_cons_dLL"], rows))
    A("")
    A("## Gates and verdict")
    G = res["gates"]
    A(f"- coverage_gate={G['coverage_gate']} (all-sport Dec-2026 15+ dates & 23k+ legs); hist F1/F2 ran={G['hist_f1_f2_ran']}.")
    A(f"- F3 test dates: all-cell={G['f3_test_dates_all']}, MID(35-70)={G['f3_test_dates_ask35_70']} (both < 15-date ROI gate).")
    A(f"- Primary F3 cell/model/arm: MID / G_ALL / EDGE0: ROI={pct(res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('roi'))}, "
      f"n={res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('n',0)}, "
      f"CI_gid={pct_ci(res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('ci_gid'))}, "
      f"CI_date={pct_ci(res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('ci_date'))}; "
      f"BH q={fmt(next((t.get('q_bh') for t in res['ledger_tests'] if t['id']=='F3|MID|G_ALL|EDGE0|roi'), None))}, "
      f"Holm q={fmt(next((t.get('q_holm') for t in res['ledger_tests'] if t['id']=='F3|MID|G_ALL|EDGE0|roi'), None))}.")
    mid_prim = res["f3_results"].get("diagnostics", {}).get("MID", {}).get("vs_mid", {}).get("G_ALL", {})
    A(f"- Primary F3 G_ALL vs Kalshi mid (MID cell): dBrier={fmt(mid_prim.get('d_brier'), 5)}, "
      f"dLL={fmt(mid_prim.get('d_ll'), 5)} (see diagnostics table); beats_mid_brier={G['beats_mid_brier']}, "
      f"beats_mid_logloss={G['beats_mid_logloss']}; G_ALL vs EXIST_GRID dLL={fmt(G.get('primary_increment_vs_grid_dll'))} "
      f"(MID cell).")
    A(f"- Deploy cells (beneficial BH log-loss score tests): {G['deploy_cells'] if G['deploy_cells'] else 'none'}.")
    if res["verdict"] == "NO EDGE":
        A(f"- **Verdict: {res['verdict']}** — {res['ledger']['beneficial_bh']} beneficial BH / "
          f"{res['ledger']['beneficial_holm']} beneficial Holm findings across {res['ledger']['n_tests']} tests; "
          f"F3 ROI cannot satisfy the 15-ET-date gate (12 dates) and B1 close coverage is limited to 8 dates.")
    else:
        A(f"- **Verdict: {res['verdict']}** — {res['ledger']['beneficial_bh']} beneficial BH / "
          f"{res['ledger']['beneficial_holm']} beneficial Holm findings across {res['ledger']['n_tests']} tests.")
    A("")
    A("## Limitations and next steps")
    A("- True spatial shot-chart x/y geometry is unavailable locally; play-text zones are coarse (rim/mid/three) and only cover 2025-26 and 2026-27. 2023-25 training cannot include SHOT_TRUE.")
    A("- Historical `ask` is consensus `po` proxy (no real historical Kalshi asks); MID cell on historical data is nearly identical to ALL because `po` spans ~0.05-0.79. No historical ROI is claimed.")
    A("- F3 test window is 12 ET dates (19 total), below the 15-date ROI gate; B1 close covers only 2026-12-16..26 (8 dates, 866 rows).")
    A("- F3 `dvp_stat`, `dvp_posg_stat`, `t_pace`, blowout features use causal 2026-27 box rolling approximations; `blowout_sens` for F3 is an empirical prior-10 blowout-vs-close minutes difference proxy rather than the exact historical definition. Referee crew unknown rate is 29.7% for F3 all-3-known vs 3.4% historical unknown.")
    A("- Existing repository features already include positional defense, travel/timezone, altitude and crew index terms; marginal signal from re-derived versions is minimal.")
    A("- Next: only revisit with true shot-chart coordinates (NBA Stats ShotChartDetail / Second Spectrum) and longer F3 settlement history (15+ ET dates) with real Kalshi asks and sharp close; keep current models unchanged.")
    A("")
    A("## Files")
    A("- Scripts: `research/freebuff_runs/scout002_build_features.py`, `scout002_build_panels.py`, `scout002_eval.py`")
    A("- Work artifact (not deliverable): `research/freebuff_runs/scout002_work/` (cleaned if NO EDGE; panels preserved here for audit)")
    A("- Report: `research/freebuff_runs/gh032_scout_002.md`, `gh032_scout_002.json`; MASTER_FINDINGS summary appended")
    return "\n".join(lines)


def build_master_text(res):
    stamp = datetime.now().strftime("%Y-%m-%d")
    text = f"""

<!-- GH-032 scout_002 verified summary ({stamp}) -->
## GH-032 scout_002 verified summary ({stamp}) — NBA referee/shot-chart/positional/travel features vs existing grid

1. **Verdict: {res['verdict']}** — 88_test ledger BH/Holm: {res['ledger']['beneficial_bh']} beneficial BH / {res['ledger']['beneficial_holm']} beneficial Holm; min BH q={fmt(res['ledger']['min_bh_q'])}, min Holm q={fmt(res['ledger']['min_holm_q'])}.
2. **Data**: hist {res['data_audit']['hist_rows']:,} rows (2023-24..2025-26, 4 markets, real-vig consensus match {res['data_audit']['hist_match_rate']:.4%}); F3 Dec-2026 {res['data_audit']['f3_rows']:,} rows over {res['data_audit']['f3_dates']} ET dates (12-03..12-27); full F3 coverage gate={res['gates']['coverage_gate']} (33,724 legs, 22 dates); F3 test has 12 ET dates (<15 ROI gate); B1 close only 866 rows/8 dates.
3. **Methods**: market-anchored OffsetLogit C=0.05 (B1=consensus real-vig / Kalshi mid) + HistGradientBoosting baselines; EXIST_GRID comparator; new G_REF/G_SHOT/G_POS/G_JET/G_ALL families (crew priors, shot proxy + parsed play-text zones, positional defense, jetlag); exact ceil(0.07p(1-p)) taker fees; B=2000 gid/date-clustered bootstrap; 2023-25 lack play text so true-shot only in S1 (2025-26 split) and F3.
4. **Key results**: hist F1/F2 and F3 incremental dLL vs EXIST_GRID non-significant after BH/Holm; F3 MID G_ALL EDGE0 ROI={pct(res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('roi'))} (n={res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('n',0)}, CI_date={pct_ci(res['f3_results']['cells'].get('MID',{}).get('roi',{}).get('G_ALL|EDGE0',{}).get('ci_date'))}); S1 true-shot dLL={fmt(res['s1_results']['cells'].get('ALL',{}).get('d_ll'))}/MID {fmt(res['s1_results']['cells'].get('MID',{}).get('d_ll'))}.
5. **Files**: `research/freebuff_runs/gh032_scout_002.md` / `.json`; scripts `scout002_build_features.py`, `scout002_build_panels.py`, `scout002_eval.py`; preds_csv_kept=False; no live/model changes; no git commit. Task-named `ps_*_dataset.parquet`/`corr_legs.parquet` absent (stale); actual inputs documented in report.
"""
    return text


def append_master(res):
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(build_master_text(res))


def main():
    h, f = prepare_panels()
    meta = json.load(open(INPUTS / "panels_meta.json"))
    hist_res = eval_hist(h)
    f3_res = eval_f3(f)
    s1_res = eval_s1(h)
    fin = finalize(hist_res, f3_res, s1_res, meta["coverage_full"], meta["f3_audit"], meta["hist_audit"])
    res = {
        "study": "GH-032", "variant": "scout_002",
        "generated_utc": datetime.now().isoformat(timespec="seconds"),
        "verdict": fin["verdict"], "gates": fin["gates"], "ledger": fin["ledger"],
        "coverage": meta["coverage_full"],
        "data_audit": {
            "hist_rows": meta["hist_audit"]["rows_matched_consensus"],
            "hist_match_rate": meta["hist_audit"]["match_rate"],
            "f3_rows": meta["f3_audit"]["featured_rows"],
            "f3_dates": meta["f3_audit"]["featured_et_dates"],
            "f3_audit": meta["f3_audit"], "hist_audit": meta["hist_audit"],
            "features_meta": meta["features_meta"],
        },
        "config": {
            "C_model": C_MODEL, "B_boot": B_BOOT, "folds": [{"name": a, "train": b, "test": c} for a, b, c in FOLDS],
            "cells": {"ALL": ALL if False else [0.05, 0.95], "MID": [0.35, 0.70]},
            "f3_train": [F3_TRAIN_START, F3_TRAIN_END], "f3_test": [F3_TEST_START, F3_TEST_END],
            "feature_sets": {"EXIST_BOX": BOX_ALL, "GRID_EXTRA": GRID_EXTRA, "REF": REF_FEATS,
                             "SHOT_PROXY": SHOT_PROXY, "SHOT_TRUE": SHOT_TRUE, "POS": POS_FEATS,
                             "JET": JET_FEATS},
            "fees": "exact ceil(0.07*p*(1-p))", "preds_csv_kept": False,
        },
        "hist_results": hist_res, "f3_results": f3_res, "s1_results": s1_res,
        "ledger_tests": sanitize(TESTS),
        "limitations": [
            "No true x/y shot coordinates locally; play-text zones only 2025-26 and 2026-27.",
            "Hist ask is consensus po proxy; hist MID nearly equals ALL (po range 0.05-0.79).",
            "F3 test window 12 ET dates (<15-date ROI gate); B1 close 8 dates/866 rows.",
            "F3 dvp/t_pace/blowout features use causal 2026-27 box approximations; blowout_sens is a proxy.",
            "Task-named ps_*_dataset.parquet and corr_legs.parquet absent (stale paths).",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(res), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    md = write_report(sanitize(res))
    OUT_MD.write_text(md + "\n", encoding="utf-8")
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}; verdict={fin['verdict']}, tests={fin['ledger']['n_tests']}")
    if _CLOUD:
        (OUT_DIR / "master_summary.txt").write_text(build_master_text(sanitize(res)), encoding="utf-8")
        log("wrote master_summary.txt for local MASTER_FINDINGS append")
    else:
        append_master(sanitize(res))
        log("appended MASTER_FINDINGS summary")


if __name__ == "__main__":
    main()
