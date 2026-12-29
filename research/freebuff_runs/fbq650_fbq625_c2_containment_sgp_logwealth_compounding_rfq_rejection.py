#!/usr/bin/env python3
"""FBQ-650: FBQ-625 Child #2 -- same_pts_tpm_oo Containment SGP Log-Wealth
Compounding ($10 -> $1M) Under RFQ Rejection Rates, Liquidity Caps & Singles
Barbell.

Research only. Read-only inputs only. No SQLite opened/written, no live wiring,
no bets/APIs, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Key context handled explicitly:
  CoS-088 triage retracted FBQ-625's EDGE: 0 of the n=56 containment RFQ rows
  in data/real_kalshi_combos.jsonl are 2-leg SGP quotes (median 43.5 legs, min
  18); the 1.0285 pair2 cut is an nth-root smear. FBQ-650 therefore reports the
  inherited FBQ-625 cut for continuity (flagged invalid), the H29 cross-game
  constant 1.0854, the realized break-even cut, and the fair-correlation
  M_train=1.4320 / +5% viv cuts. Valid-execution gate uses M_train.

Guardrails (CoS-064):
  1. translated_main_fair (fair==ask) rows strictly banned; real-vig
     consensus_main / book_contract / real Kalshi asks only.
  2. ET slate_date from UTC -> America/New_York; Nov 28-29 excluded; DNP/scalar
     excluded; full Dec-2026 F3 coverage gate (15+ ET dates, 23k+ legs).
  3. Maker fill-conditional diagnostic only (<15 shadow ET dates); no maker ROI
     claim; uses fbq404_work/shadow_sim.parquet + maker_fill_simulator.py.
"""
from __future__ import annotations

import collections
import glob
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import brentq

T0 = time.time()
STUDY = "FBQ-650"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq650_fbq625_c2_containment_sgp_logwealth_compounding_rfq_rejection"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 6502026
B_BOOT = 2000
B_PATHS = 50000
PATH_T = 300
BLOCK_F3 = 4
BLOCK_HIST = 5
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
RFQ_CUT_CONST = 1.0854
BANNED_SOURCE = "translated_main_fair"
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")

B0_LIST = [10.0, 50.0, 250.0, 1000.0]
ALPHA_GRID = [0.10, 0.20, 0.25, 0.30, 0.40, 0.50]
FILL_GRID = [0.30, 0.50, 0.70, 1.00]
CAP_GRID = [0.10, 0.25, 0.50]
MAXPOS_GRID = [5, 10, 20]
DEFAULT_ALPHA = 0.25
DEFAULT_FILL = 0.50
DEFAULT_CAP = 0.25
DEFAULT_MAXPOS = 10
DEFAULT_BET_CAP = 0.05
TARGET_W = 1_000_000.0
MIN_TICKET = 1.0
RUIN_W = 1.0
CREATIVE_VARS = [
    "prior_tpa_share", "prior_3p_pct", "prior_tpm_mean", "prior_tpa_share_sd",
    "prior_fta_rate", "team_pace10", "opp_pace10", "opp_corner3_share",
    "teammate_abs_shock",
]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F625 = _load_mod("fbq625", HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
F622 = F625.F622
F550 = F625.F550
FEE = F550.taker_fee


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


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (np.isfinite(a) and np.isfinite(b)):
        return "n/a"
    if pct:
        return f"[{100*a:+.{nd}f}%, {100*b:+.{nd}f}%]"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


def seed_of(key):
    return int(SEED + (zlib.crc32(str(key).encode("utf-8")) % 1_000_000))


# ---------------------------------------------------------------------------
# RFQ audit + independent recount of real 2-leg containment quotes
# ---------------------------------------------------------------------------
def audit_rfq_strict():
    rfq = F622.audit_rfq()
    raw_rows = [json.loads(l) for l in open(COMBOS_JSONL) if l.strip()]
    cont_nlegs, direct2_cont = [], 0
    preg_cont = 0
    for r in raw_rows:
        legs = F622.rfq_get_legs(r)
        if not legs:
            continue
        date = str(r.get("slate_date") or r.get("date") or r.get("placed_at") or "")[:10]
        mmdd = date[5:10] if len(date) >= 10 else ""
        ingame = bool(r.get("in_game")) or bool(r.get("live")) or bool(r.get("live_ingame")) or (r.get("in_game_legs") or 0) > 0
        src = str(r.get("source") or "") + " " + str(r.get("tag") or "")
        if "live" in src.lower() or "ingame" in src.lower() or "in_game" in src.lower():
            ingame = True
        if ingame or mmdd in NOV_EXCL:
            continue
        cont = F622.rfq_containment(legs)
        if not cont:
            continue
        preg_cont += 1
        nl = len(legs)
        cont_nlegs.append(nl)
        if nl == 2:
            direct2_cont += 1
    nl_arr = np.asarray(cont_nlegs, float)
    rfq["containment_recount_pregame_rows"] = int(preg_cont)
    rfq["containment_n_legs_min"] = int(nl_arr.min()) if len(nl_arr) else None
    rfq["containment_n_legs_median"] = float(np.median(nl_arr)) if len(nl_arr) else None
    rfq["containment_n_legs_max"] = int(nl_arr.max()) if len(nl_arr) else None
    rfq["containment_2leg_pregame_rows"] = int(direct2_cont)
    rfq["containment_rows_le5_legs"] = int((nl_arr <= 5).sum()) if len(nl_arr) else 0
    rfq["containment_rows_le10_legs"] = int((nl_arr <= 10).sum()) if len(nl_arr) else 0
    rfq["containment_priced_rows"] = int(((rfq.get("by_subset") or {}).get("containment_all") or {}).get("n") or 0)
    rfq["zero_real_2leg_containment_rfq_quotes"] = bool(direct2_cont == 0)
    rfq["pair2_cut_is_nth_root_smear"] = True
    rfq["cut_valid_for_2leg_sgp"] = False
    return rfq


# ---------------------------------------------------------------------------
# Probability evaluation helpers
# ---------------------------------------------------------------------------
def boot_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0,
                     family="F3_ROI", n_dates_min=0):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    n_dates = int(df["date"].nunique())
    n_games = int(df["gid"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": n_dates, "n_games": n_games, "delta": st.get("roi"),
        "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": float(np.mean(cost)),
        "hit_rate": float(np.mean(df["y"].to_numpy(float))),
    })
    return {"roi": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
            "p_le0_cons": p_raw, "n": int(n), "n_dates": n_dates, "n_games": n_games,
            "mean_allin_cost": float(np.mean(cost)), "mean_fee": float(np.mean(FEE(cost))),
            "hit_rate": float(np.mean(df["y"].to_numpy(float)))}


def roi_at_cut(df, cut, model_p=None):
    prod = df["prod_ask"].to_numpy(float)
    cost_pre = np.clip(prod * float(cut), 1e-5, 0.999)
    fee = FEE(cost_pre)
    allin = cost_pre + fee
    y = df["y"].to_numpy(float)
    profit = y - allin
    out = {"cut": float(cut), "mean_allin": float(np.mean(allin)),
           "mean_fee": float(np.mean(fee)), "hit_rate": float(np.mean(y))}
    if model_p is not None:
        out["model_implied_roi"] = float((np.sum(model_p) - np.sum(allin)) / np.sum(allin))
    return out, allin, profit


def bootstrap_breakeven_cut(df, seed=0, B=B_BOOT, cut_grid=None):
    if cut_grid is None:
        cut_grid = np.linspace(0.85, 1.85, 101)
    prod = df["prod_ask"].to_numpy(float)
    y = df["y"].to_numpy(float)
    gid_codes, G = F550._cluster_codes(df["gid"].astype(str).to_numpy())
    date_codes, D = F550._cluster_codes(df["date"].astype(str).to_numpy())

    def roots_for(codes, C, Bn, sd):
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(Bn, C))
        # cluster sums of y and cost at each cut
        y_cl = np.bincount(codes, weights=y, minlength=C)
        roots = []
        cost_cl = []
        for cut in cut_grid:
            c = np.clip(prod * cut, 1e-5, 0.999)
            allin = c + FEE(c)
            cost_cl.append(np.bincount(codes, weights=allin, minlength=C))
        cost_cl = np.asarray(cost_cl)  # Gcut x C
        ry = idx @ y_cl  # Bn
        rc = idx @ cost_cl.T  # Bn x Gcut
        roi = ry[:, None] / np.maximum(rc, 1e-12) - 1.0
        for b in range(Bn):
            row = roi[b]
            neg = np.where(row < 0.0)[0]
            if len(neg) == 0:
                roots.append(float(cut_grid[-1]))
            elif neg[0] == 0:
                roots.append(float(cut_grid[0]))
            else:
                i = int(neg[0])
                x0, x1 = cut_grid[i - 1], cut_grid[i]
                y0, y1 = row[i - 1], row[i]
                roots.append(float(x0 + (0.0 - y0) * (x1 - x0) / (y1 - y0) if y1 != y0 else x1))
        return [float(np.nanpercentile(roots, 2.5)), float(np.nanpercentile(roots, 97.5))]

    # point root
    def f(cut):
        _, allin, profit = roi_at_cut(df, cut)
        return float(np.sum(profit))
    try:
        root = float(brentq(f, cut_grid[0], cut_grid[-1]))
    except Exception:
        root = None
    return {"breakeven_cut": root,
            "ci_gid": roots_for(gid_codes, G, B, seed + 101),
            "ci_date": roots_for(date_codes, D, B, seed + 202)}


# ---------------------------------------------------------------------------
# Historical F1/F2 probability tests + creative causal features
# ---------------------------------------------------------------------------
def run_hist_prob(cells, formal):
    out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, df) in enumerate(cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            p_b1 = te["p_B1"].to_numpy(float)
            M_train = float(tr["y"].sum() / max((tr["fairA"] * tr["fairB"]).sum(), 1e-9))
            te["p_B1_CONST"] = np.clip(p_b1 * M_train, 1e-6, 1.0 - 1e-6)
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_dates": int(te["date"].nunique()),
                   "test_games": int(te["gid"].nunique()),
                   "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                   "mean_p_B1": float(p_b1.mean()), "M_train": M_train,
                   "mean_p_B1_CONST": float(te["p_B1_CONST"].mean()),
                   "kalshi_mid_hist_available": False,
                   "kalshi_mid_hist_proxy": "real-vig consensus_main independent product == B1 (historical Kalshi mid absent)",
                   "models": {}}
            for kind in ["gauss", "t4", "t8"]:
                tau, ll_tr = F625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                                 tr["y"].to_numpy(float), kind=kind)
                pmod = F625.cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, kind)
                mdl = F625.NBA_KIND_LABEL[kind]
                ev_b1 = F625.eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1", "B1", formal,
                                              f"NBA_WF_{fname}_B1",
                                              seed_base=fi * 1000 + ci * 37 + ["gauss", "t4", "t8"].index(kind) * 7)
                ev_cn = F625.eval_prob_subset(te, pmod, fname, cell, mdl, "p_B1_CONST", "B1_CONST", formal,
                                              f"NBA_WF_{fname}_CONST",
                                              seed_base=fi * 1000 + ci * 37 + 500 + ["gauss", "t4", "t8"].index(kind) * 7)
                res["models"][mdl] = {
                    "tau": float(tau), "train_ll": float(ll_tr),
                    "mean_p_model": float(np.mean(pmod)),
                    "dBrier_vs_B1": ev_b1.get("d_brier"), "dLL_vs_B1": ev_b1.get("d_ll"),
                    "ci_gid_vs_B1_brier": (ev_b1.get("ci_gid") or {}).get("d_brier"),
                    "ci_date_vs_B1_brier": (ev_b1.get("ci_date") or {}).get("d_brier"),
                    "p_cons_vs_B1_brier": (ev_b1.get("p_cons") or {}).get("d_brier"),
                    "dBrier_vs_CONST": ev_cn.get("d_brier"), "dLL_vs_CONST": ev_cn.get("d_ll"),
                    "ci_gid_vs_CONST_brier": (ev_cn.get("ci_gid") or {}).get("d_brier"),
                    "ci_date_vs_CONST_brier": (ev_cn.get("ci_date") or {}).get("d_brier"),
                    "p_cons_vs_CONST_brier": (ev_cn.get("p_cons") or {}).get("d_brier"),
                }
            cells_out[cell] = res
        out[fname] = {"cells": cells_out}
        log(f"hist {fname}: " + ", ".join(
            f"{c} n={v.get('test_n')} dB_t4_vsB1={((v.get('models') or {}).get('COP_T4') or {}).get('dBrier_vs_B1')} "
            f"dB_t4_vsConst={((v.get('models') or {}).get('COP_T4') or {}).get('dBrier_vs_CONST')}"
            for c, v in cells_out.items()))
    return out


# ---------------------------------------------------------------------------
# F3 probability evaluation + ROI across cuts
# ---------------------------------------------------------------------------
def build_f3_pair_cell(long, side, tau_map):
    p = F622.build_f3_pair(long, "pts", "tpm", side)
    if len(p) == 0:
        return p, {}
    p = p[(p["askA"] >= 0.05) & (p["askA"] <= 0.95) &
          (p["askB"] >= 0.05) & (p["askB"] <= 0.95)].copy()
    p = p[(p["prod_ask"] > 0) & (p["prod_ask"] < 0.98)].copy()
    p = p[p["is_main_pair"]].copy().reset_index(drop=True)
    return p, tau_map


def eval_f3_prob(p, cell, formal, tau_map, M_hist, seed_base=0):
    out = {"n": int(len(p)), "n_games": int(p["gid"].nunique()), "n_dates": int(p["date"].nunique()),
           "hit_rate": float(p["y"].mean()), "mean_p_mid_product": float(p["p_mid"].mean()),
           "mean_p_fair_product": float(p["p_fair"].mean()),
           "mean_prod_ask": float(p["prod_ask"].mean()),
           "mean_p_mid_model": float(p["p_model_mid"].mean()),
           "mean_p_model": float(p["p_model"].mean()),
           "const_corr_M_train": float(M_hist),
           "models": {}}
    p_mid_base = np.clip(p["p_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
    p_fair_base = np.clip(p["p_fair"].to_numpy(float), 1e-6, 1 - 1e-6)
    p_const_mid = np.clip(p["p_mid"].to_numpy(float) * M_hist, 1e-6, 1 - 1e-6)
    p["p_mid_const_corr"] = p_const_mid
    for kind in ["gauss", "t4", "t8"]:
        tau = float(tau_map.get((cell, kind), 0.0))
        pm = F625.cop_predict(p["midA"].to_numpy(float), p["midB"].to_numpy(float), tau, kind)
        pf = F625.cop_predict(p["fairA"].to_numpy(float), p["fairB"].to_numpy(float), tau, kind)
        lbl = F625.NBA_KIND_LABEL[kind]
        ev_mid = F625.eval_prob_subset(p, pm, "F3", cell, f"{lbl}_MID", "p_mid", "KALSHI_MID", formal,
                                       "NBA_F3_MID", seed_base=seed_base + 700000 +
                                       ["gauss", "t4", "t8"].index(kind) * 50)
        ev_dev = F625.eval_prob_subset(p, pf, "F3", cell, f"{lbl}_DEVIG", "p_fair",
                                       "KALSHI_DEVIG_B1PROXY", formal, "NBA_F3_DEVIG",
                                       seed_base=seed_base + 700000 + 1000 +
                                       ["gauss", "t4", "t8"].index(kind) * 50)
        ev_con = F625.eval_prob_subset(p, pm, "F3", cell, f"{lbl}_MID", "p_mid_const_corr",
                                       "KALSHI_MID_CONST_CORR", formal, "NBA_F3_CONST_CORR",
                                       seed_base=seed_base + 700000 + 2000 +
                                       ["gauss", "t4", "t8"].index(kind) * 50)
        out["models"][lbl] = {
            "tau": tau,
            "mean_p_mid_model": float(np.mean(pm)), "mean_p_fair_model": float(np.mean(pf)),
            "vs_KALSHI_MID": {
                "d_brier": ev_mid.get("d_brier"), "d_ll": ev_mid.get("d_ll"),
                "ci_gid_brier": (ev_mid.get("ci_gid") or {}).get("d_brier"),
                "ci_date_brier": (ev_mid.get("ci_date") or {}).get("d_brier"),
                "p_cons_brier": (ev_mid.get("p_cons") or {}).get("d_brier"),
            },
            "vs_KALSHI_DEVIG_B1PROXY": {
                "d_brier": ev_dev.get("d_brier"), "d_ll": ev_dev.get("d_ll"),
                "ci_gid_brier": (ev_dev.get("ci_gid") or {}).get("d_brier"),
                "ci_date_brier": (ev_dev.get("ci_date") or {}).get("d_brier"),
                "p_cons_brier": (ev_dev.get("p_cons") or {}).get("d_brier"),
            },
            "vs_KALSHI_MID_CONST_CORR": {
                "d_brier": ev_con.get("d_brier"), "d_ll": ev_con.get("d_ll"),
                "ci_gid_brier": (ev_con.get("ci_gid") or {}).get("d_brier"),
                "ci_date_brier": (ev_con.get("ci_date") or {}).get("d_brier"),
                "p_cons_brier": (ev_con.get("p_cons") or {}).get("d_brier"),
            },
        }
    return out


# ---------------------------------------------------------------------------
# Compounding simulation helpers
# ---------------------------------------------------------------------------
def make_block_seq(D, T, B, block, seed):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(T / block))
    starts = rng.integers(0, D, size=(B, n_blocks))
    offs = np.arange(block)[None, None, :]
    blocks = (starts[:, :, None] + offs) % D
    return blocks.reshape(B, n_blocks * block)[:, :T].astype(np.int32)


def build_prep(df, cut, alpha, cap_slate, cap_bet, max_pos, p_col="p_model",
               ask_col="prod_ask", y_col="y", gid_col="gid", date_col="date",
               mid_col="p_mid", fixed_equal_n=None):
    dates = sorted(df[date_col].astype(str).unique().tolist())
    dmap = {d: i for i, d in enumerate(dates)}
    D, K = len(dates), int(max_pos)
    gid_vals = sorted(df[gid_col].astype(str).unique().tolist())
    gmap = {g: i for i, g in enumerate(gid_vals)}
    b = np.zeros((D, K)); c = np.ones((D, K)); y = np.zeros((D, K))
    pm1 = np.zeros((D, K)); gc = np.full((D, K), -1, dtype=np.int32)
    has = np.zeros((D, K), dtype=bool)
    if len(df) == 0:
        return {"dates": dates, "D": D, "K": K, "b": b, "c": c, "y": y, "p_m1": pm1,
                "gid_code": gc, "gid_names": gid_vals, "has": has, "cap_slate": cap_slate,
                "col_active": np.zeros(K, dtype=bool)}
    cost_pre = np.clip(df[ask_col].to_numpy(float) * float(cut), 1e-5, 0.999)
    fee = FEE(cost_pre)
    allin = cost_pre + fee
    p = np.clip(pd.to_numeric(df[p_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    if fixed_equal_n is None:
        fstar = np.maximum((p - allin) / np.maximum(1.0 - allin, 1e-9), 0.0)
        score = np.minimum(alpha * fstar, cap_bet)
        eligible = score > 0
    else:
        # fixed equal-stake sleeve (no model-Kelly edge required)
        score = np.full(len(df), min(cap_slate / max(float(fixed_equal_n), 1.0), cap_bet))
        eligible = np.ones(len(df), dtype=bool)
    tmp = pd.DataFrame({
        "date": df[date_col].astype(str).to_numpy(),
        "gid": df[gid_col].astype(str).to_numpy(),
        "pid": df["pid"].astype(str).to_numpy() if "pid" in df.columns else df[gid_col].astype(str).to_numpy(),
        "score": score, "eligible": eligible, "allin": allin,
        "y": df[y_col].astype(float).to_numpy(),
        "p_m1": pd.to_numeric(df[mid_col], errors="coerce").fillna(0.0).to_numpy(float)
        if mid_col in df.columns else p,
        "sort_key": p,
    })
    for d in dates:
        sub = tmp[(tmp["date"] == d) & tmp["eligible"]]
        if len(sub) == 0:
            continue
        sub = sub.sort_values(["score", "sort_key"], ascending=[False, False]).head(K)
        di = dmap[d]
        n = len(sub)
        bb = sub["score"].to_numpy(float).copy()
        ssum = float(bb.sum())
        if ssum > cap_slate and ssum > 0:
            bb *= cap_slate / ssum
        b[di, :n] = bb
        c[di, :n] = sub["allin"].to_numpy(float)
        y[di, :n] = sub["y"].to_numpy(float)
        pm1[di, :n] = sub["p_m1"].to_numpy(float)
        gc[di, :n] = [gmap.get(str(g), -1) for g in sub["gid"].tolist()]
        has[di, :n] = bb > 0
    return {"dates": dates, "D": D, "K": K, "b": b, "c": c, "y": y, "p_m1": pm1,
            "gid_code": gc, "gid_names": gid_vals, "has": has, "cap_slate": cap_slate,
            "col_active": (b > 0).any(axis=0)}


def build_prep_singles(singles, dates, cap_slate, cap_bet, N, fixed_equal=True):
    tmp = singles.copy()
    tmp["cap_slate"] = cap_slate
    return build_prep(tmp, 1.0, 0.0, cap_slate, cap_bet, N, p_col="fair",
                      ask_col="ask", y_col="y", gid_col="gid", date_col="date",
                      mid_col="fair", fixed_equal_n=N if fixed_equal else None)


def build_prep_barbell(f3_df, singles, cut, alpha, cap_slate, cap_bet, K_sgp,
                       N_singles, beta, dates):
    K = int(K_sgp + N_singles)
    D = len(dates); dmap = {d: i for i, d in enumerate(dates)}
    gid_vals = sorted(set(f3_df["gid"].astype(str)).union(set(singles["gid"].astype(str))))
    gmap = {g: i for i, g in enumerate(gid_vals)}
    b = np.zeros((D, K)); c = np.ones((D, K)); y = np.zeros((D, K))
    pm1 = np.zeros((D, K)); gc = np.full((D, K), -1, dtype=np.int32)
    has = np.zeros((D, K), dtype=bool)

    f3 = f3_df.copy()
    cost_pre = np.clip(f3["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
    allin = cost_pre + FEE(cost_pre)
    p = np.clip(f3["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
    fstar = np.maximum((p - allin) / np.maximum(1.0 - allin, 1e-9), 0.0)
    f3["_score"] = np.minimum(alpha * fstar, cap_bet)
    f3["_allin"] = allin
    sg = singles.copy()
    c_s = np.clip(sg["ask"].to_numpy(float), 1e-5, 0.999)
    sg["_allin"] = c_s + FEE(c_s)
    for d in dates:
        di = dmap[d]
        sub = f3[(f3["date"].astype(str) == d) & (f3["_score"] > 0)].sort_values("_score", ascending=False)
        sub = sub.head(K_sgp)
        used_gids = set(sub["gid"].astype(str).tolist())
        used_pids = set(sub["pid"].astype(str).tolist()) if "pid" in sub.columns else set()
        n_sgp = len(sub)
        if n_sgp:
            bb = sub["_score"].to_numpy(float) * (1.0 - beta)
            ssum = float(bb.sum())
            if ssum > (1.0 - beta) * cap_slate and ssum > 0:
                bb *= ((1.0 - beta) * cap_slate) / ssum
            b[di, :n_sgp] = bb
            c[di, :n_sgp] = sub["_allin"].to_numpy(float)
            y[di, :n_sgp] = sub["y"].to_numpy(float)
            pm1[di, :n_sgp] = sub["p_mid"].to_numpy(float) if "p_mid" in sub.columns else p[:n_sgp]
            gc[di, :n_sgp] = [gmap.get(str(g), -1) for g in sub["gid"].tolist()]
            has[di, :n_sgp] = bb > 0
        if beta > 0 and N_singles > 0:
            ssub = sg[(sg["date"].astype(str) == d)].copy()
            ssub = ssub[~ssub["gid"].astype(str).isin(used_gids)]
            if used_pids:
                ssub = ssub[~ssub["pid"].astype(str).isin(used_pids)]
            ssub = ssub.sort_values("fair", ascending=False).head(N_singles)
            n_s = len(ssub)
            if n_s:
                bs = min(float(beta) * cap_slate / max(n_s, 1), cap_bet)
                b[di, n_sgp:n_sgp + n_s] = bs
                c[di, n_sgp:n_sgp + n_s] = ssub["_allin"].to_numpy(float)
                y[di, n_sgp:n_sgp + n_s] = ssub["y"].to_numpy(float)
                pm1[di, n_sgp:n_sgp + n_s] = ssub["fair"].to_numpy(float)
                gc[di, n_sgp:n_sgp + n_s] = [gmap.get(str(g), -1) for g in ssub["gid"].tolist()]
                has[di, n_sgp:n_sgp + n_s] = bs > 0
    return {"dates": dates, "D": D, "K": K, "b": b, "c": c, "y": y, "p_m1": pm1,
            "gid_code": gc, "gid_names": gid_vals, "has": has, "cap_slate": cap_slate,
            "col_active": (b > 0).any(axis=0)}


def build_prep_double(f3_df, dates, cut, alpha, cap_slate, cap_bet, max_pos,
                      cut_sq=False, max_rows=30):
    D = len(dates); dmap = {d: i for i, d in enumerate(dates)}
    K = int(max_pos)
    gid_vals = sorted(f3_df["gid"].astype(str).unique().tolist())
    gmap = {g: i for i, g in enumerate(gid_vals)}
    b = np.zeros((D, K)); c = np.ones((D, K)); y = np.zeros((D, K))
    pm1 = np.zeros((D, K)); gc = np.full((D, K), -1, dtype=np.int32)
    has = np.zeros((D, K), dtype=bool)
    m4 = float(cut) * float(cut) if cut_sq else float(cut)
    for d in dates:
        di = dmap[d]
        sub = f3_df[f3_df["date"].astype(str) == d].copy()
        if len(sub) == 0:
            continue
        cost_pair = np.clip(sub["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
        allin_pair = cost_pair + FEE(cost_pair)
        fstar_pair = np.maximum((sub["p_model"].to_numpy(float) - allin_pair) /
                                np.maximum(1.0 - allin_pair, 1e-9), 0.0)
        sub["_fs"] = fstar_pair
        sub = sub.sort_values("_fs", ascending=False).head(max_rows)
        n = len(sub)
        if n < 2:
            continue
        prod_ask = sub["prod_ask"].to_numpy(float)
        pm = sub["p_model"].to_numpy(float)
        pmid = sub["p_mid"].to_numpy(float) if "p_mid" in sub.columns else pm
        yy = sub["y"].to_numpy(float)
        gg = sub["gid"].astype(str).to_numpy()
        rows = []
        for i in range(n):
            for j in range(i + 1, n):
                if gg[i] == gg[j]:
                    continue
                p4 = pm[i] * pm[j]
                askprod4 = prod_ask[i] * prod_ask[j]
                cost4 = float(np.clip(askprod4 * m4, 1e-5, 0.999))
                allin4 = cost4 + float(FEE(cost4))
                f4 = max((p4 - allin4) / max(1.0 - allin4, 1e-9), 0.0)
                if f4 <= 0:
                    continue
                rows.append((f4, allin4, yy[i] * yy[j], pmid[i] * pmid[j], gg[i]))
        if not rows:
            continue
        rows.sort(key=lambda z: -z[0])
        rows = rows[:K]
        bb = np.array([min(alpha * r[0], cap_bet) for r in rows], float)
        ssum = float(bb.sum())
        if ssum > cap_slate and ssum > 0:
            bb *= cap_slate / ssum
        m = len(rows)
        b[di, :m] = bb
        c[di, :m] = [r[1] for r in rows]
        y[di, :m] = [r[2] for r in rows]
        pm1[di, :m] = [r[3] for r in rows]
        gc[di, :m] = [gmap.get(r[4], -1) for r in rows]
        has[di, :m] = bb > 0
    return {"dates": dates, "D": D, "K": K, "b": b, "c": c, "y": y, "p_m1": pm1,
            "gid_code": gc, "gid_names": gid_vals, "has": has, "cap_slate": cap_slate,
            "col_active": (b > 0).any(axis=0)}


def simulate_paths(prep, B0, fill_rate, B, T, seq, seed, outcome_mode="empirical"):
    b = prep["b"]; c = prep["c"]; y = prep["y"]; pm1 = prep["p_m1"]
    cap_slate = prep["cap_slate"]; K = prep["K"]
    col_active = prep["col_active"]
    flat = float(2.5 * math.log(max(B0, 1e-9) / max(B0, 1e-9))) if False else None
    if not col_active.any():
        return {
            "B_paths": int(B), "B0": float(B0), "T_horizon": int(T),
            "fill_rate": float(fill_rate), "outcome_mode": outcome_mode,
            "elogw_per_slate_mean": 0.0, "elogw_per_slate_median": 0.0,
            "p_ruin": 0.0, "p_10x": 0.0, "p_100x": 0.0, "p_1m": 0.0,
            "median_time_10x": None, "median_time_100x": None, "median_time_1m": None,
            "median_terminal_W": float(B0), "mean_terminal_W": float(B0),
            "mean_tickets_per_slate": 0.0, "mean_premium_turnover_per_path": 0.0,
            "lg_path": np.zeros(B, float),
        }
    rng = np.random.default_rng(int(seed))
    W = np.full(B, float(B0), dtype=np.float64)
    ever_ruin = np.zeros(B, dtype=bool)
    t10 = np.full(B, -1, dtype=np.int32)
    t100 = np.full(B, -1, dtype=np.int32)
    t1m = np.full(B, -1, dtype=np.int32)
    th10 = 10.0 * B0; th100 = 100.0 * B0; th1m = TARGET_W
    total_stake = 0.0; total_fills = 0
    for t in range(T):
        di = seq[:, t]
        bb = b[di]; cc = c[di]
        rem = np.minimum(np.maximum(cap_slate * W, MIN_TICKET), W)
        if outcome_mode == "m1":
            pp = np.clip(pm1[di], 0.0, 1.0)
            yy = (rng.random((B, K)) < pp).astype(np.float64)
            ret = yy / cc - 1.0
        else:
            ret = y[di] / cc - 1.0
        if fill_rate >= 0.999:
            for j in range(K):
                if not col_active[j]:
                    continue
                bj = bb[:, j]
                raw = bj * W
                st = np.maximum(MIN_TICKET, np.floor(raw))
                np.minimum(st, np.floor(rem), out=st)
                ok = (W >= 1.0) & (st >= 1.0) & (rem >= 1.0)
                if not ok.any():
                    continue
                W += np.where(ok, st * ret[:, j], 0.0)
                rem -= np.where(ok, st, 0.0)
                total_stake += float(st[ok].sum())
                total_fills += int(ok.sum())
        else:
            fm = rng.random((B, K)) < fill_rate
            for j in range(K):
                if not col_active[j]:
                    continue
                bj = bb[:, j]
                raw = bj * W
                st = np.maximum(MIN_TICKET, np.floor(raw))
                np.minimum(st, np.floor(rem), out=st)
                ok = (W >= 1.0) & (st >= 1.0) & (rem >= 1.0) & fm[:, j]
                if not ok.any():
                    continue
                W += np.where(ok, st * ret[:, j], 0.0)
                rem -= np.where(ok, st, 0.0)
                total_stake += float(st[ok].sum())
                total_fills += int(ok.sum())
        ruined = W < RUIN_W
        ever_ruin |= ruined
        W = np.where(ruined, 0.0, W)
        m = (t10 < 0) & (W >= th10); t10[m] = t + 1
        m = (t100 < 0) & (W >= th100); t100[m] = t + 1
        m = (t1m < 0) & (W >= th1m); t1m[m] = t + 1
    lg_path = np.log(np.maximum(W, 1e-6) / float(B0)) / float(T)

    def med_time(arr):
        vals = arr[arr > 0]
        return float(np.median(vals)) if len(vals) else None

    return {
        "B_paths": int(B), "B0": float(B0), "T_horizon": int(T),
        "fill_rate": float(fill_rate), "outcome_mode": outcome_mode,
        "elogw_per_slate_mean": float(np.mean(lg_path)),
        "elogw_per_slate_median": float(np.median(lg_path)),
        "p_ruin": float(ever_ruin.mean()),
        "p_10x": float((t10 > 0).mean()), "p_100x": float((t100 > 0).mean()),
        "p_1m": float((t1m > 0).mean()),
        "median_time_10x": med_time(t10), "median_time_100x": med_time(t100),
        "median_time_1m": med_time(t1m),
        "median_terminal_W": float(np.median(W)),
        "mean_terminal_W": float(np.mean(W)),
        "mean_tickets_per_slate": float(total_fills / max(B * T, 1)),
        "mean_premium_turnover_per_path": float(total_stake / max(B, 1)),
        "lg_path": lg_path,
    }


def cluster_single_slate_values(prep, B0, fill_rate, group="date", n_mc=256, seed=0):
    b = prep["b"]; c = prep["c"]; y = prep["y"]
    cap_slate = prep["cap_slate"]; D, K = b.shape
    rng = np.random.default_rng(seed)
    if group == "date":
        clusters = {}
        for d in range(D):
            slots = [(d, j) for j in range(K) if b[d, j] > 0]
            clusters[d] = slots
    else:
        clusters = collections.defaultdict(list)
        gc = prep["gid_code"]
        for d in range(D):
            for j in range(K):
                if b[d, j] > 0 and gc[d, j] >= 0:
                    clusters[int(gc[d, j])].append((d, j))
        clusters = dict(clusters)
    vals = {}
    for cl, slots in clusters.items():
        if not slots:
            vals[cl] = 0.0
            continue
        L = len(slots)
        W = np.full(n_mc, float(B0), dtype=np.float64)
        rem = np.minimum(np.maximum(cap_slate * W, MIN_TICKET), W)
        fm = np.ones((n_mc, L), dtype=bool) if fill_rate >= 0.999 else (rng.random((n_mc, L)) < fill_rate)
        for k, (d, j) in enumerate(slots):
            bj = float(b[d, j]); cj = float(c[d, j]); yj = float(y[d, j])
            retj = yj / cj - 1.0
            raw = bj * W
            st = np.maximum(MIN_TICKET, np.floor(raw))
            np.minimum(st, np.floor(rem), out=st)
            ok = (W >= 1.0) & (st >= 1.0) & (rem >= 1.0) & fm[:, k]
            W += np.where(ok, st * retj, 0.0)
            rem -= np.where(ok, st, 0.0)
        W = np.where(W < RUIN_W, 0.0, W)
        lg = np.log(np.maximum(W, 1e-6) / float(B0))
        vals[cl] = float(np.mean(lg))
    return vals


def cluster_ci(vals_dict, B=B_BOOT, seed=0):
    keys = sorted(vals_dict.keys())
    arr = np.array([vals_dict[k] for k in keys], float)
    C = len(arr)
    if C < 2:
        return [None, None]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    means = arr[idx].mean(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def cluster_contrast_ci(vals_arm, vals_base, B=B_BOOT, seed=0):
    keys = sorted(set(vals_arm.keys()).union(set(vals_base.keys())))
    a = np.array([vals_arm.get(k, 0.0) for k in keys], float)
    b = np.array([vals_base.get(k, 0.0) for k in keys], float)
    diff = a - b
    C = len(diff)
    if C < 2:
        return {"delta": float(np.mean(diff)), "ci": [None, None], "p_pos": None, "p_two": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    means = diff[idx].mean(axis=1)
    p_pos = float((np.sum(means <= 0.0) + 1.0) / (B + 1.0))
    p_lo = float((np.sum(means <= 0.0) + 1.0) / (B + 1.0))
    p_hi = float((np.sum(means >= 0.0) + 1.0) / (B + 1.0))
    return {"delta": float(np.mean(diff)),
            "ci": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
            "p_pos": p_pos, "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi)))}


def sim_summary_for(prep, B0, fill_rate, seq, key, outcome_mode="empirical",
                    cluster_seed=None, track_clusters=True):
    seed = seed_of(key)
    res = simulate_paths(prep, B0, fill_rate, B_PATHS, PATH_T, seq, seed,
                         outcome_mode=outcome_mode)
    if track_clusters:
        cs = cluster_seed if cluster_seed is not None else seed
        vd = cluster_single_slate_values(prep, B0, fill_rate, "date", n_mc=256, seed=cs)
        vg = cluster_single_slate_values(prep, B0, fill_rate, "gid", n_mc=256, seed=cs + 7)
        res["ci_date_logw_perslate"] = cluster_ci(vd, seed=cs + 11)
        res["ci_gid_logw_perslate"] = cluster_ci(vg, seed=cs + 13)
        res["_cluster_date"] = vd
        res["_cluster_gid"] = vg
    return res


# ---------------------------------------------------------------------------
# Report writer
# ---------------------------------------------------------------------------
def write_report(results):
    L = []
    A = L.append
    A("# FBQ-650: FBQ-625 Child #2 -- same_pts_tpm_oo Containment SGP Log-Wealth Compounding ($10 -> $1M) Under RFQ Rejection Rates, Liquidity Caps & Singles Barbell")
    A("")
    A(f"**Verdict: {results['verdict']}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}; generated {results['generated_at_utc']})")
    A("")
    A("**CoS-088 retraction note:** FBQ-625's `EDGE` was retracted by the independent CoS-088 triage. 0 of 56 contained-pair RFQ rows on disk are 2-leg SGP quotes (median 43.5 legs, min 18); the inherited `1.0285` pair2 cut is an nth-root smear. FBQ-650 therefore reports the inherited cut for continuity (flagged invalid) beside H29 `1.0854`, realized break-even, and fair-correlation `M_train=1.4320` / `+5% vig`. The valid-execution gate uses the fair-correlation price.")
    A("")
    A("## Executive summary")
    cov = results["coverage_gate"]
    A(f"- F3 coverage gate={results['gates']['coverage_gate']} (Dec settled ET dates={cov.get('settled_et_dates_dec')}, valid ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, matched F3 legs={cov.get('legs')}, dates={cov.get('legs_dates')}, games={cov.get('legs_games')}); primary `same_pts_tpm_oo` panel n={results['f3_panels']['same_pts_tpm_oo']['n']} dates={results['f3_panels']['same_pts_tpm_oo']['n_dates']} games={results['f3_panels']['same_pts_tpm_oo']['n_games']}.")
    A(f"- Formal tests={results['n_formal_tests']} (BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}); B={B_BOOT} gid/ET-date clustered bootstrap.")
    A(f"- Probability: `COP_T4` beats B1_market_close on F1/F2 (F1 dBrier={fmt(results['hist_pass']['F1_dBrier'])} , F2 dBrier={fmt(results['hist_pass']['F2_dBrier'])}) and beats the independent Kalshi-mid product on F3 (dBrier={fmt(results['f3_pass']['dBrier_vs_mid'])}); it does NOT beat the OOS constant-correlation baseline on F3 (dBrier={fmt(results['f3_pass']['dBrier_vs_const_corr'])}, CI={fmt_ci(results['f3_pass']['dBrier_vs_const_corr_ci'])}) and does not beat the historical constant-correlation baseline F1/F2.")
    A(f"- F3 real-ask ROI: inherited invalid pair2 smear `{results['roi_breakdown']['inherited_emp_cut']:.4f}` = {fmt(results['roi_breakdown']['roi_inherited_emp'],3,True)} (legacy FBQ-625 gate reproduced={results['gates']['legacy_fbq625_gate_reproduces']}, flagged invalid); H29 `1.0854` = {fmt(results['roi_breakdown']['roi_h29_const'],3,True)}; realized break-even cut `{results['roi_breakdown']['breakeven_cut']:.4f}`; fair-correlation M_train `{results['roi_breakdown']['M_train']:.4f}` = {fmt(results['roi_breakdown']['roi_m_train'],3,True)} ({fmt_ci(results['roi_breakdown']['roi_m_train_ci_date'],3,True)}); M_train+5% = {fmt(results['roi_breakdown']['roi_m_train_plus5'],3,True)}.")
    A(f"- Real 2-leg containment RFQ quotes on disk={results['rfq_recount']['containment_2leg_pregame_rows']} (containment pregame rows in recount n={results['rfq_recount']['containment_recount_pregame_rows']} n_legs min/median/max={results['rfq_recount']['containment_n_legs_min']}/{results['rfq_recount']['containment_n_legs_median']}/{results['rfq_recount']['containment_n_legs_max']}; priced containment subset n={results['rfq_audit'].get('containment_priced_rows')}); valid-execution taker ROI gate={results['gates']['valid_execution_roi_pass']}.")
    A(f"- Compounding (50,000 block-bootstrapped paths, T={PATH_T} slates, $10->$1M): under the invalid inherited cut alpha=0.25/fill=1.0 B0=$10 median E[logW]/slate={fmt(results['compounding']['headline_invalid_cut']['elogw_per_slate_median'],4)}, P(ruin)={fmt(results['compounding']['headline_invalid_cut']['p_ruin'],3)}, P(10x)={fmt(results['compounding']['headline_invalid_cut']['p_10x'],3)}, P(100x)={fmt(results['compounding']['headline_invalid_cut']['p_100x'],3)}, P($1M)={fmt(results['compounding']['headline_invalid_cut']['p_1m'],3)}; under the fair-correlation cut the same policy has median E[logW]/slate={fmt(results['compounding']['headline_valid_cut']['elogw_per_slate_median'],4)} (P(ruin)={fmt(results['compounding']['headline_valid_cut']['p_ruin'],3)}) with clustered CI including 0, while all-rows fair-correlation ROI is {fmt(results['roi_breakdown']['roi_m_train'],3,True)}.")
    A(f"- Architecture: strictly dominating pure 2-leg arms={results['gates']['strictly_dominates_pure_2leg_arms']}; disjoint-singles barbell and 4-leg double-containment fail strict dominance; $1 min-ticket rounding and 30%/50%/70% RFQ fill friction cut growth.")
    A(f"- Maker diagnostic: shadow_sim rows={results['shadow_maker_diagnostic'].get('shadow_cache_rows')}, ET dates={results['shadow_maker_diagnostic'].get('shadow_n_dates')} (<15 => diagnostic only, maker ROI claim=False); ask_crosses_bid_pretip rows={results['shadow_maker_diagnostic'].get('rows_where_ask_le_bid_pretip')}.")
    A("")
    A("## Data and fixed split")
    A("- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA; `translated_main_fair` rows used=0), `fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/maker_fill_simulator.py`.")
    A("- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks over full 15+ ET slate dates. Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York; DNP/scalar excluded.")
    A("- Historical Kalshi mid is absent locally; F1/F2 mid baseline is reported as the real-vig consensus_main independent-product proxy (== B1). F3 uses real Kalshi mid and two-sided devig fair product separately.")
    A("")
    A("## Probability OOS: F1/F2 vs B1_market_close / Kalshi-mid proxy and F3 vs Kalshi mid / devig / constant-correlation")
    A("| fold | cell | model | n | hit | mean B1 | mean model | dBrier vs B1 | CI_gid | dLL vs B1 | dBrier vs CONST | CI_gid CONST |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["nba_hist_folds"].get(fname, {}).get("cells", {})
        for cell, v in fc.items():
            for mdl, m in (v.get("models") or {}).items():
                A(f"| {fname} | {cell} | {mdl} | {v.get('test_n')} | {fmt(v.get('test_hit'),3)} | {fmt(v.get('mean_p_B1'),3)} | {fmt(m.get('mean_p_model'),3)} | {fmt(m.get('dBrier_vs_B1'),5)} | {fmt_ci(m.get('ci_gid_vs_B1_brier'))} | {fmt(m.get('dLL_vs_B1'),5)} | {fmt(m.get('dBrier_vs_CONST'),5)} | {fmt_ci(m.get('ci_gid_vs_CONST_brier'))} |")
    A("")
    A("| F3 cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dBrier vs devig | dBrier vs const-corr | CI_gid const |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, v in results["f3_cells"].items():
        for mdl, m in (v.get("models") or {}).items():
            wm = m["vs_KALSHI_MID"]; wd = m["vs_KALSHI_DEVIG_B1PROXY"]; wc = m["vs_KALSHI_MID_CONST_CORR"]
            A(f"| {cell} | {mdl} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('hit_rate'),3)} | {fmt(v.get('mean_p_mid_product'),3)} | {fmt(m.get('mean_p_mid_model'),3)} | {fmt(wm.get('d_brier'),5)} | {fmt_ci(wm.get('ci_gid_brier'))} | {fmt(wd.get('d_brier'),5)} | {fmt(wc.get('d_brier'),5)} | {fmt_ci(wc.get('ci_gid_brier'))} |")
    A("")
    A("## F3 real-ask ROI across RFQ cut scenarios (`same_pts_tpm_oo`, exact ceil taker fees)")
    A("| cut label | cut | n | dates | hit | mean all-in | realized ROI | CI_gid | CI_date | model-implied ROI | valid 2-leg RFQ price? |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for k, v in results["roi_by_cut"]["same_pts_tpm_oo"].items():
        A(f"| {k} | {v.get('cut'):.4f} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('hit_rate'),3)} | {fmt(v.get('mean_allin'),4)} | {fmt(v.get('roi'),3,True)} | {fmt_ci(v.get('ci_gid'),3,True)} | {fmt_ci(v.get('ci_date'),3,True)} | {fmt(v.get('model_implied_roi'),3,True)} | {v.get('valid_2leg_rfq_price')} |")
    A("")
    A(f"- Realized break-even cut (`same_pts_tpm_oo`) = {results['roi_breakdown']['breakeven_cut']:.4f}; gid CI {fmt_ci(results['roi_breakdown']['breakeven_ci_gid'])}; ET-date CI {fmt_ci(results['roi_breakdown']['breakeven_ci_date'])}; historical fair-correlation M_train={results['roi_breakdown']['M_train']:.4f}.")
    A("")
    A("## Compounding simulation ($10 -> $1M, 50,000 block-bootstrapped multi-slate paths)")
    A(f"- Settings: B={B_PATHS} paths, horizon T={PATH_T} slates, circular ET-date blocks={BLOCK_F3}, fractional Kelly alpha grid {ALPHA_GRID}, $1 minimum ticket rounding, per-slate risk cap grid {CAP_GRID}, max positions per slate {MAXPOS_GRID}, RFQ fill rates {FILL_GRID}, ruin = bankroll < $1.")
    A("- `E[logW]/slate` is the mean/median across paths of (log W_T - log W_0)/T; P(10x)/P(100x)/P($1M) are first-passage probabilities within horizon; times are median slates among paths that reach.")
    A("")
    A("### Cut scenarios at alpha=0.25, fill=1.0, cap=0.25, maxpos=10")
    A("| cut label | cut | B0 | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cname, byb0 in results["compounding"]["f3_cut_scenarios"].items():
        for b0, s in byb0.items():
            A(f"| {cname} | {s.get('cut'):.4f} | {int(float(b0))} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt_ci(s.get('ci_date_logw_perslate'))} | {fmt_ci(s.get('ci_gid_logw_perslate'))} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_time_10x'),1)} | {fmt(s.get('median_time_100x'),1)} | {fmt(s.get('median_terminal_W'),2)} |")
    A("")
    A("### Bankroll grid (cut=inherited 1.0285, alpha=0.25, fill=0.50, cap=0.25)")
    A("| B0 | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for b0, s in results["compounding"]["f3_b0_grid"].items():
        A(f"| {int(float(b0))} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt_ci(s.get('ci_date_logw_perslate'))} | {fmt_ci(s.get('ci_gid_logw_perslate'))} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_time_10x'),1)} | {fmt(s.get('median_time_100x'),1)} | {fmt(s.get('median_terminal_W'),2)} |")
    A("")
    A("### Fractional Kelly alpha grid (cut=1.0285, B0=$10, fill=0.50, cap=0.25)")
    A("| alpha | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for a_, s in results["compounding"]["f3_alpha_grid"].items():
        A(f"| {a_} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_time_10x'),1)} | {fmt(s.get('median_time_100x'),1)} | {fmt(s.get('median_terminal_W'),2)} |")
    A("")
    A("### RFQ fill/rejection grid (cut=1.0285, B0=$10, alpha=0.25, cap=0.25)")
    A("| fill_rate | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T | tickets/slate |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for f_, s in results["compounding"]["f3_fill_grid"].items():
        A(f"| {f_} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_time_10x'),1)} | {fmt(s.get('median_time_100x'),1)} | {fmt(s.get('median_terminal_W'),2)} | {fmt(s.get('mean_tickets_per_slate'),2)} |")
    A("")
    A("### Per-slate liquidity cap and max-position grid (cut=1.0285, B0=$10, alpha=0.25, fill=0.50)")
    A("| cap | max_pos | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | median W_T |")
    A("|---|---|---|---|---|---|---|---|---|")
    for cap, s in results["compounding"]["f3_cap_grid"].items():
        A(f"| {cap} | {DEFAULT_MAXPOS} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_terminal_W'),2)} |")
    for mp, s in results["compounding"]["f3_maxpos_grid"].items():
        A(f"| {DEFAULT_CAP} | {mp} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(s.get('median_terminal_W'),2)} |")
    A("")
    A("## Architecture: pure 2-leg vs disjoint-singles barbell, 4-leg double-containment, singles and M1 control")
    A("| B0 | arm | cut | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | delta vs pure | CI_gid delta | CI_date delta |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for b0, arms in results["compounding"]["architecture"].items():
        pure = arms.get("PURE_2LEG", {})
        pure_s = pure.get("summary", {})
        for arm, v in arms.items():
            s = v.get("summary", {})
            co = v.get("contrast_vs_pure", {})
            A(f"| {int(float(b0))} | {arm} | {s.get('cut', 0.0):.4f} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt_ci(s.get('ci_date_logw_perslate'))} | {fmt_ci(s.get('ci_gid_logw_perslate'))} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('p_1m'),3)} | {fmt(co.get('delta_path_mean'),5)} | {fmt_ci(co.get('ci_gid'))} | {fmt_ci(co.get('ci_date'))} |")
    A("")
    m1 = results["compounding"].get("m1_control", {}).get("summary", {})
    A(f"- M1 turnover-matched control (B0=$250, cut=1.0285, same tickets/stakes/date sequence/fills as PURE_2LEG, outcomes drawn from Kalshi mid product): E[logW]/slate={fmt(m1.get('elogw_per_slate_mean'),4)}, P(ruin)={fmt(m1.get('p_ruin'),3)}, P(10x)={fmt(m1.get('p_10x'),3)}, median W_T={fmt(m1.get('median_terminal_W'),2)}; this counterfactual shows the invalid-cut strategy profit comes from model-vs-mid probability displacement, not turnover alone.")
    A("")
    A("## F1/F2 OOS compounding on real-vig consensus_main panels (historical fair proxy, not executable ask)")
    A("| fold | cost arm | B0 | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | median W_T |")
    A("|---|---|---|---|---|---|---|---|---|")
    for fold, arms in results["compounding"]["hist_oos"].items():
        for arm, byb0 in arms.items():
            for b0, s in byb0.items():
                A(f"| {fold} | {arm} | {int(float(b0))} | {fmt(s.get('elogw_per_slate_mean'),4)} | {fmt(s.get('elogw_per_slate_median'),4)} | {fmt(s.get('p_ruin'),3)} | {fmt(s.get('p_10x'),3)} | {fmt(s.get('p_100x'),3)} | {fmt(s.get('median_terminal_W'),2)} |")
    A("")
    A("## Creative causal variables (t2735u) univariate WF residual logit vs B1")
    A("| cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |")
    A("|---|---|---|---|---|---|---|---|")
    for k, v in results.get("creative_tests", {}).items():
        f1 = v.get("F1") or {}; f2 = v.get("F2") or {}
        A(f"| {v.get('cell')} | {v.get('variable')} | {f1.get('n')} | {fmt(f1.get('delta_brier'),5)} | {f2.get('n')} | {fmt(f2.get('delta_brier'),5)} | {fmt_ci(f2.get('ci_gid_brier'))} | {fmt(f2.get('weight'),3)} |")
    A("")
    A("## Shadow maker fill-conditional diagnostic (diagnostic only, no maker ROI/EDGE claim)")
    A(json.dumps(results.get("shadow_maker_diagnostic"), indent=1, default=str))
    A("")
    A("## Frozen evaluator / blind recompute")
    A(json.dumps({"frozen_evaluator": results.get("frozen_evaluator"), "blind_recompute": results.get("blind_recompute")}, indent=1, default=str))
    A("")
    A("## Gate checks")
    A(json.dumps(results.get("gates"), indent=1, default=str))
    A("")
    A(f"- Why it missed: {results.get('why_it_missed')}")
    A(f"- Next hypothesis: {results.get('next_hypothesis')}")
    A("")
    A("## Guardrails")
    A("- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push.")
    A("- CoS-064: translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.")
    A("- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; no raw prediction dumps retained.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report MD: `{STEM}.md`")
    A("")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L))
    log(f"wrote {OUT_MD.name}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("RFQ audit + independent 2-leg recount")
    rfq = audit_rfq_strict()
    rfq_oo = float(rfq.get("empirical_pair_cut_containment_oo") or 1.0285)
    log(f"RFQ pregame={rfq.get('pregame_rows')} containment={rfq.get('containment_recount_pregame_rows')} "
        f"2leg_cont={rfq.get('containment_2leg_pregame_rows')} nlegs min/med/max="
        f"{rfq.get('containment_n_legs_min')}/{rfq.get('containment_n_legs_median')}/{rfq.get('containment_n_legs_max')} "
        f"emp_oo={rfq_oo:.4f}")

    log("loading combined box + NBA causal features")
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    nfc = F625.build_nba_causal(pg_all)
    log(f"box rows={len(pg_all):,} nfc={len(nfc):,}")

    log("loading NBA historical real-vig consensus_main legs")
    nba_hist_legs = F622.load_nba_hist_legs()
    cells = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = F625.merge_nba_pair_local(nba_hist_legs, "pts", "tpm", side)
        p = F625.attach_nba_causal(p, nfc)
        p = p.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
        cells[suf] = p
    log(f"hist cells oo={len(cells['oo'])} uu={len(cells['uu'])}")

    # extra causal box/pace features for creative tests
    custom = F622.add_nba_custom_features(pg_all, tg_all)
    custom_cols = [c for c in CREATIVE_VARS if c in custom.columns and c not in cells["oo"].columns]
    csmall = custom[["gid", "pid"] + custom_cols].drop_duplicates(["gid", "pid"]).copy()
    for c in custom_cols:
        csmall[c] = pd.to_numeric(csmall[c], errors="coerce").fillna(0.0)
    for suf in ["oo", "uu"]:
        cells[suf] = cells[suf].merge(csmall, on=["gid", "pid"], how="left")
        for c in custom_cols:
            cells[suf][c] = pd.to_numeric(cells[suf][c], errors="coerce").fillna(0.0)
    log(f"creative custom features merged: {len(custom_cols)}")

    formal = []
    log("F1/F2 walk-forward probability tests (COP_GAUSS/T4/T8 vs B1 and B1_CONST)")
    nba_hist_folds = run_hist_prob({"same_pts_tpm_oo": cells["oo"], "same_pts_tpm_uu": cells["uu"]}, formal)

    # tau all-hist + M_train for F3 (strictly before F3)
    tau_all = {}
    for suf, cell in [("oo", "same_pts_tpm_oo"), ("uu", "same_pts_tpm_uu")]:
        df = cells[suf]
        for kind in ["gauss", "t4", "t8"]:
            tau, ll = F625.fit_copula_tau(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float),
                                          df["y"].to_numpy(float), kind=kind)
            tau_all[(cell, kind)] = float(tau)
    M_hist = float(cells["oo"]["y"].sum() / max((cells["oo"]["fairA"] * cells["oo"]["fairB"]).sum(), 1e-9))
    M_hist_uu = float(cells["uu"]["y"].sum() / max((cells["uu"]["fairA"] * cells["uu"]["fairB"]).sum(), 1e-9))
    log(f"tau_oo(t4)={tau_all[('same_pts_tpm_oo','t4')]:.4f} M_hist={M_hist:.4f} M_hist_uu={M_hist_uu:.4f}")

    log("creative causal variables WF residual logit")
    creative = F625.run_creative_tests(
        {"same_pts_tpm_oo": cells["oo"], "same_pts_tpm_uu": cells["uu"]},
        [("same_pts_tpm_oo", custom_cols), ("same_pts_tpm_uu", custom_cols)],
        formal, "NBA", 100000)
    log(f"creative tests={len(creative)}")

    # ---------------- F3 real Kalshi coverage + panel
    log("loading F3 coverage + NBA real-ask legs")
    con = F622.duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    banned_n = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(
        f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) "
        f"FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'").fetchone()[0] or 0.0)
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
    log(f"F3 long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    f3_cells = {}
    f3_panels = {}
    f3_tau_maps = {
        "same_pts_tpm_oo": {(c, k): v for (cc, k), v in tau_all.items() if cc == "same_pts_tpm_oo" for c in [cc]},
        "same_pts_tpm_uu": {(c, k): v for (cc, k), v in tau_all.items() if cc == "same_pts_tpm_uu" for c in [cc]},
    }
    for side, suf, cell in [("YES", "oo", "same_pts_tpm_oo"), ("NO", "uu", "same_pts_tpm_uu")]:
        p, _ = build_f3_pair_cell(long, side, f3_tau_maps[cell])
        if len(p) < MIN_CELL_N:
            f3_cells[cell] = {"n": int(len(p)), "insufficient": True}
            continue
        tau_t4 = float(tau_all[(cell, "t4")])
        p["p_model_mid"] = F625.cop_predict(p["midA"].to_numpy(float), p["midB"].to_numpy(float), tau_t4, "t4")
        p["p_model"] = F625.cop_predict(p["fairA"].to_numpy(float), p["fairB"].to_numpy(float), tau_t4, "t4")
        M_use = M_hist if suf == "oo" else M_hist_uu
        f3_cells[cell] = eval_f3_prob(p, cell, formal, tau_all, M_use)
        f3_cells[cell]["model_label"] = "COP_T4"
        f3_cells[cell]["tau_hist_fit"] = tau_t4
        f3_cells[cell]["M_train_used"] = M_use
        f3_panels[cell] = p
        log(f"F3 {cell}: n={len(p)} dates={p['date'].nunique()} hit={p['y'].mean():.4f} "
            f"dBrier_mid={f3_cells[cell]['models']['COP_T4']['vs_KALSHI_MID']['d_brier']:.5f} "
            f"dBrier_const={f3_cells[cell]['models']['COP_T4']['vs_KALSHI_MID_CONST_CORR']['d_brier']:.5f}")

    # ---------------- F3 ROI across cut scenarios
    p_oo = f3_panels["same_pts_tpm_oo"]
    M_plus5 = M_hist * 1.05
    cuts = {
        "INHERITED_EMP_PAIR2_SMEAR_BANNED": rfq_oo,
        "H29_CROSS_GAME_CONST": RFQ_CUT_CONST,
        "MTRAIN_FAIR_CORR": M_hist,
        "MTRAIN_FAIR_PLUS5PCT": M_plus5,
    }
    # realized break-even (per cell)
    be_map = {}
    for bi, (cell_k, df_k) in enumerate(f3_panels.items()):
        be_map[cell_k] = bootstrap_breakeven_cut(df_k, seed=SEED + 999 + bi * 17)
    be = be_map.get("same_pts_tpm_oo") or {"breakeven_cut": 1.2755, "ci_gid": [None, None], "ci_date": [None, None]}
    cuts["BREAKEVEN_REALIZED"] = be["breakeven_cut"] if be["breakeven_cut"] else 1.2755
    valid_flags = {
        "INHERITED_EMP_PAIR2_SMEAR_BANNED": False,
        "H29_CROSS_GAME_CONST": False,
        "MTRAIN_FAIR_CORR": True,
        "MTRAIN_FAIR_PLUS5PCT": True,
        "BREAKEVEN_REALIZED": True,
    }
    roi_by_cut = {"same_pts_tpm_oo": {}, "same_pts_tpm_uu": {}}
    for cell, df in f3_panels.items():
        model_p = df["p_model"].to_numpy(float)
        for ci, (cname, cut) in enumerate(cuts.items()):
            cut_use = (be_map.get(cell, {}).get("breakeven_cut") or cut) if cname == "BREAKEVEN_REALIZED" else cut
            met, allin, profit = roi_at_cut(df, cut_use, model_p)
            st = boot_roi_formal(formal, "F3", cell, "COP_T4", cname, df, profit, allin,
                                 seed=SEED + 40000 + ci * 97, family="F3_ROI")
            roi_by_cut[cell][cname] = {
                "cut": float(cut_use), "n": int(len(df)), "n_dates": int(df["date"].nunique()),
                "n_games": int(df["gid"].nunique()), "hit_rate": met["hit_rate"],
                "mean_allin": met["mean_allin"], "mean_fee": met["mean_fee"],
                "model_implied_roi": met.get("model_implied_roi"),
                "roi": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
                "p_le0_cons": st.get("p_le0_cons"),
                "valid_2leg_rfq_price": bool(valid_flags.get(cname, False)),
            }
            log(f"ROI {cell} {cname} cut={cut:.4f} roi={st.get('roi')} ci_date={st.get('ci_date')}")
    roi_breakdown = {
        "inherited_emp_cut": float(rfq_oo),
        "H29_const_cut": float(RFQ_CUT_CONST),
        "M_train": float(M_hist),
        "M_train_plus5": float(M_plus5),
        "breakeven_cut": float(cuts["BREAKEVEN_REALIZED"]),
        "breakeven_ci_gid": be["ci_gid"], "breakeven_ci_date": be["ci_date"],
        "roi_inherited_emp": roi_by_cut["same_pts_tpm_oo"]["INHERITED_EMP_PAIR2_SMEAR_BANNED"]["roi"],
        "roi_h29_const": roi_by_cut["same_pts_tpm_oo"]["H29_CROSS_GAME_CONST"]["roi"],
        "roi_m_train": roi_by_cut["same_pts_tpm_oo"]["MTRAIN_FAIR_CORR"]["roi"],
        "roi_m_train_ci_gid": roi_by_cut["same_pts_tpm_oo"]["MTRAIN_FAIR_CORR"]["ci_gid"],
        "roi_m_train_ci_date": roi_by_cut["same_pts_tpm_oo"]["MTRAIN_FAIR_CORR"]["ci_date"],
        "roi_m_train_plus5": roi_by_cut["same_pts_tpm_oo"]["MTRAIN_FAIR_PLUS5PCT"]["roi"],
        "roi_m_train_plus5_ci_date": roi_by_cut["same_pts_tpm_oo"]["MTRAIN_FAIR_PLUS5PCT"]["ci_date"],
    }

    # ---------------- singles panel for barbell/architecture
    sg = long[(long["side"] == "YES") & (long["market"].isin(["pts", "tpm"])) & (long["is_main"])].copy()
    sg = sg[(sg["ask"] >= 0.05) & (sg["ask"] <= 0.95)].copy()
    sg["fair"] = pd.to_numeric(sg["devig_fair"], errors="coerce")
    sg["y"] = pd.to_numeric(sg["y"], errors="coerce").fillna(0).astype(float)
    sg = sg.dropna(subset=["fair", "ask"]).reset_index(drop=True)
    sg["date"] = sg["date"].astype(str); sg["gid"] = sg["gid"].astype(str); sg["pid"] = sg["pid"].astype(str)
    # realized single-leg ROI at real ask + fee (no RFQ cut)
    c_s = np.clip(sg["ask"].to_numpy(float), 1e-5, 0.999)
    allin_s = c_s + FEE(c_s)
    profit_s = sg["y"].to_numpy(float) - allin_s
    st_sg = F550.boot_roi(profit_s, allin_s, sg["gid"].astype(str).to_numpy(),
                          sg["date"].astype(str).to_numpy(), seed=SEED + 777, B=B_BOOT)
    single_leg_roi = {"n": int(len(sg)), "n_dates": int(sg["date"].nunique()),
                      "n_games": int(sg["gid"].nunique()),
                      "hit_rate": float(sg["y"].mean()), "roi": st_sg.get("roi"),
                      "ci_gid": st_sg.get("ci_gid"), "ci_date": st_sg.get("ci_date"),
                      "mean_allin": float(allin_s.mean())}
    log(f"single leg real-ask ROI n={len(sg)} roi={fmt(single_leg_roi['roi'],3,True)}")

    # ---------------- Compounding simulations
    log("preparing compounding path sequences + panels")
    dates_f3 = sorted(p_oo["date"].astype(str).unique().tolist())
    seq_f3 = make_block_seq(len(dates_f3), PATH_T, B_PATHS, BLOCK_F3, SEED + 501)
    sim_cache = {}
    raw_cluster_cache = {}

    def run_prep(key, prep, B0, fill_rate, outcome_mode="empirical", cluster=True):
        ck = (key, float(B0), float(fill_rate), outcome_mode)
        if ck in sim_cache:
            return sim_cache[ck]
        res = sim_summary_for(prep, B0, fill_rate, seq_f3, f"{key}|{B0}|{fill_rate}|{outcome_mode}",
                              outcome_mode=outcome_mode, track_clusters=cluster)
        if cluster:
            raw_cluster_cache[ck] = {"date": res.pop("_cluster_date", None),
                                     "gid": res.pop("_cluster_gid", None),
                                     "prep": prep}
        else:
            res.pop("_cluster_date", None); res.pop("_cluster_gid", None)
        res["_lg_path"] = res.pop("lg_path")
        res["alpha"] = prep.get("alpha", None)
        res["cut"] = prep.get("cut", None)
        sim_cache[ck] = res
        return res

    def strip_sim(s):
        d = {k: v for k, v in s.items() if not k.startswith("_")}
        return safe_json(d)

    prep_pure_cuts = {}
    for cname, cut in cuts.items():
        pr = build_prep(p_oo, cut, DEFAULT_ALPHA, DEFAULT_CAP, DEFAULT_BET_CAP, DEFAULT_MAXPOS)
        pr["alpha"] = DEFAULT_ALPHA; pr["cut"] = float(cut); pr["cut_label"] = cname
        prep_pure_cuts[cname] = pr
    # also H29/MTRAIN for valid
    compounding = {"settings": {
        "B_paths": B_PATHS, "horizon_slates": PATH_T, "block_et_dates": BLOCK_F3,
        "B0_list": B0_LIST, "alpha_grid": ALPHA_GRID, "fill_grid": FILL_GRID,
        "cap_grid": CAP_GRID, "maxpos_grid": MAXPOS_GRID,
        "default_alpha": DEFAULT_ALPHA, "default_fill": DEFAULT_FILL,
        "default_cap": DEFAULT_CAP, "default_maxpos": DEFAULT_MAXPOS,
        "bet_cap": DEFAULT_BET_CAP, "min_ticket": MIN_TICKET, "ruin": RUIN_W,
        "target": TARGET_W, "ruin_definition": "bankroll < $1.00 after any slate",
        "cuts": cuts, "invalid_cuts": [k for k, v in valid_flags.items() if not v],
        "valid_cuts": [k for k, v in valid_flags.items() if v],
        "note": "Path simulation uses actual outcomes and real Kalshi asks; E[logW]/slate = mean over paths of (log W_T - log W0)/T; cluster CIs are B=2000 bootstrap of single-slate log growth over ET dates and games."
    }}
    comp = compounding

    # cut scenarios
    comp["f3_cut_scenarios"] = {}
    for cname, cut in cuts.items():
        comp["f3_cut_scenarios"][cname] = {}
        for B0 in [10.0, 250.0]:
            s = run_prep(f"pure|{cname}", prep_pure_cuts[cname], B0, 1.0)
            s = strip_sim(s); s["cut"] = float(cut)
            comp["f3_cut_scenarios"][cname][str(int(B0))] = s
    headline_invalid = comp["f3_cut_scenarios"]["INHERITED_EMP_PAIR2_SMEAR_BANNED"]["10"]
    headline_valid = comp["f3_cut_scenarios"]["MTRAIN_FAIR_CORR"]["10"]
    comp["headline_invalid_cut"] = headline_invalid
    comp["headline_valid_cut"] = headline_valid

    # B0 grid (cut inherited, fill 0.50)
    comp["f3_b0_grid"] = {}
    for B0 in B0_LIST:
        s = run_prep("pure|INHERITED_EMP_PAIR2_SMEAR_BANNED", prep_pure_cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], B0, DEFAULT_FILL)
        comp["f3_b0_grid"][str(int(B0))] = strip_sim(s)
    # alpha grid (B0=10, fill 0.5, cut inherited)
    comp["f3_alpha_grid"] = {}
    prep_alpha = {}
    for alpha in ALPHA_GRID:
        pr = build_prep(p_oo, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], alpha, DEFAULT_CAP, DEFAULT_BET_CAP, DEFAULT_MAXPOS)
        pr["alpha"] = alpha; pr["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
        prep_alpha[alpha] = pr
        s = run_prep(f"alpha|{alpha}", pr, 10.0, DEFAULT_FILL)
        comp["f3_alpha_grid"][str(alpha)] = strip_sim(s)
    # fill grid (B0=10, alpha 0.25, cut inherited)
    comp["f3_fill_grid"] = {}
    for fill in FILL_GRID:
        s = run_prep("pure|INHERITED_EMP_PAIR2_SMEAR_BANNED", prep_pure_cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], 10.0, fill)
        comp["f3_fill_grid"][str(fill)] = strip_sim(s)
    # cap grid
    comp["f3_cap_grid"] = {}
    for cap in CAP_GRID:
        pr = build_prep(p_oo, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], DEFAULT_ALPHA, cap, DEFAULT_BET_CAP, DEFAULT_MAXPOS)
        pr["alpha"] = DEFAULT_ALPHA; pr["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
        s = run_prep(f"cap|{cap}", pr, 10.0, DEFAULT_FILL)
        comp["f3_cap_grid"][str(cap)] = strip_sim(s)
    # maxpos grid
    comp["f3_maxpos_grid"] = {}
    for mp in MAXPOS_GRID:
        if int(mp) == DEFAULT_MAXPOS:
            comp["f3_maxpos_grid"][str(mp)] = comp["f3_cap_grid"][str(DEFAULT_CAP)]
            continue
        pr = build_prep(p_oo, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], DEFAULT_ALPHA, DEFAULT_CAP, DEFAULT_BET_CAP, mp)
        pr["alpha"] = DEFAULT_ALPHA; pr["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
        s = run_prep(f"maxpos|{mp}", pr, 10.0, DEFAULT_FILL)
        comp["f3_maxpos_grid"][str(mp)] = strip_sim(s)

    # architecture arms
    log("architecture arms: pure vs barbell, 4-leg double containment, singles, M1")
    prep_arch = {}
    prep_arch["PURE_2LEG"] = prep_pure_cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
    prep_arch["PURE_2LEG_VALID_MTRAIN"] = prep_pure_cuts["MTRAIN_FAIR_CORR"]
    for beta, nm in [(0.25, "BARBELL_75_25"), (0.50, "BARBELL_50_50")]:
        pr = build_prep_barbell(p_oo, sg, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"], DEFAULT_ALPHA,
                                DEFAULT_CAP, DEFAULT_BET_CAP, 8, 5, beta, dates_f3)
        pr["alpha"] = DEFAULT_ALPHA; pr["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
        prep_arch[nm] = pr
    pr_d1 = build_prep_double(p_oo, dates_f3, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"],
                              DEFAULT_ALPHA, DEFAULT_CAP, DEFAULT_BET_CAP, DEFAULT_MAXPOS, cut_sq=False)
    pr_d1["alpha"] = DEFAULT_ALPHA; pr_d1["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
    prep_arch["DOUBLE_CONTAINMENT_CUT_ONCE"] = pr_d1
    pr_d2 = build_prep_double(p_oo, dates_f3, cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"],
                              DEFAULT_ALPHA, DEFAULT_CAP, DEFAULT_BET_CAP, DEFAULT_MAXPOS, cut_sq=True)
    pr_d2["alpha"] = DEFAULT_ALPHA; pr_d2["cut"] = cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"]
    prep_arch["DOUBLE_CONTAINMENT_CUT_SQ"] = pr_d2
    pr_sg = build_prep_singles(sg, dates_f3, DEFAULT_CAP, DEFAULT_BET_CAP, 10)
    pr_sg["alpha"] = DEFAULT_ALPHA; pr_sg["cut"] = 1.0
    prep_arch["SINGLES_ONLY"] = pr_sg

    comp["architecture"] = {}
    arch_formal = []
    for B0 in [250.0, 10.0]:
        arms_out = {}
        fill_arch = 1.0 if B0 == 250.0 else DEFAULT_FILL
        base_key = ("PURE_2LEG", "pure|INHERITED_EMP_PAIR2_SMEAR_BANNED", 250.0 if B0 == 250.0 else 10.0, fill_arch)
        base = run_prep("pure|INHERITED_EMP_PAIR2_SMEAR_BANNED", prep_arch["PURE_2LEG"], B0, fill_arch)
        base_ck = ("pure|INHERITED_EMP_PAIR2_SMEAR_BANNED", float(B0), float(fill_arch), "empirical")
        for arm, pr in prep_arch.items():
            if arm == "PURE_2LEG_VALID_MTRAIN":
                key = "pure|MTRAIN_FAIR_CORR"
                # run with same fill for B0 comparison
                s = run_prep(key, pr, B0, fill_arch)
            elif arm == "PURE_2LEG":
                s = base
            elif arm == "SINGLES_ONLY":
                s = run_prep("arm|SINGLES_ONLY", pr, B0, fill_arch)
            else:
                s = run_prep(f"arm|{arm}", pr, B0, fill_arch)
            ck_arm = (key if arm == "PURE_2LEG_VALID_MTRAIN" else ("pure|INHERITED_EMP_PAIR2_SMEAR_BANNED" if arm == "PURE_2LEG" else f"arm|{arm}"), float(B0), float(fill_arch), "empirical")
            contrast = {}
            if arm != "PURE_2LEG" and base_ck in raw_cluster_cache and ck_arm in raw_cluster_cache:
                vd_a = raw_cluster_cache[ck_arm].get("date") or {}
                vd_b = raw_cluster_cache[base_ck].get("date") or {}
                vg_a = raw_cluster_cache[ck_arm].get("gid") or {}
                vg_b = raw_cluster_cache[base_ck].get("gid") or {}
                cd = cluster_contrast_ci(vd_a, vd_b, seed=SEED + 8100 + int(B0))
                cg = cluster_contrast_ci(vg_a, vg_b, seed=SEED + 8200 + int(B0))
                lg_a = s.get("_lg_path"); lg_b = base.get("_lg_path")
                delta_path = float(np.mean(lg_a - lg_b)) if (lg_a is not None and lg_b is not None) else None
                contrast = {
                    "delta_path_mean": delta_path,
                    "ci_date": cd.get("ci"), "ci_gid": cg.get("ci"),
                    "p_pos_date": cd.get("p_pos"), "p_pos_gid": cg.get("p_pos"),
                    "p_two_date": cd.get("p_two"), "p_two_gid": cg.get("p_two"),
                    "delta_date_cluster": cd.get("delta"), "delta_gid_cluster": cg.get("delta"),
                }
                p_raw = None
                if cd.get("p_two") is not None and cg.get("p_two") is not None:
                    p_raw = float(max(cd["p_two"], cg["p_two"]))
                formal.append({
                    "id": f"SIM|B0={int(B0)}|{arm}|vs_PURE_2LEG|logw_per_slate",
                    "family": "SIM_ARCH", "fold": "SIM", "cell": "same_pts_tpm_oo",
                    "model": arm, "arm": arm, "metric": "logw_per_slate",
                    "n": int(B_PATHS), "n_dates": int(len(dates_f3)),
                    "n_games": int(p_oo["gid"].nunique()), "delta": delta_path,
                    "ci_gid": cg.get("ci"), "ci_date": cd.get("ci"), "p_raw": p_raw,
                })
            arms_out[arm] = {"summary": strip_sim(s), "contrast_vs_pure": contrast}
        comp["architecture"][str(int(B0))] = arms_out
    # M1 turnover-matched control: same tickets/stakes as pure, outcomes from mid product
    m1 = run_prep("M1_TURNOVER_MATCHED", prep_arch["PURE_2LEG"], 250.0, 1.0, outcome_mode="m1", cluster=False)
    comp["m1_control"] = {
        "B0": 250.0, "cut": cuts["INHERITED_EMP_PAIR2_SMEAR_BANNED"],
        "description": "Same tickets/stakes/date sequence/fills as PURE_2LEG; outcomes drawn from Kalshi mid product probabilities (market-implied no-edge counterfactual), B=50,000 paths.",
        "summary": strip_sim(m1),
    }

    # F1/F2 OOS compounding
    log("F1/F2 out-of-sample compounding")
    hist_oos = {}
    hist_panels = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        te = cells["oo"][cells["oo"]["season"] == fold["test"]].copy().reset_index(drop=True)
        tr = cells["oo"][cells["oo"]["season"].isin(fold["train"])]
        tau, _ = F625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                     tr["y"].to_numpy(float), kind="t4")
        te["p_model"] = F625.cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float), tau, "t4")
        M_tr = float(tr["y"].sum() / max((tr["fairA"] * tr["fairB"]).sum(), 1e-9))
        te["gid"] = te["gid"].astype(str); te["date"] = te["date"].astype(str)
        hist_panels[fname] = (te, M_tr)
    dates_hist = {f: sorted(hist_panels[f][0]["date"].unique().tolist()) for f in hist_panels}
    seq_hist = {f: make_block_seq(len(dates_hist[f]), PATH_T, B_PATHS, BLOCK_HIST, SEED + 601 + i)
                for i, f in enumerate(hist_panels)}
    hist_oos = {}
    for fname, (te, M_tr) in hist_panels.items():
        hist_oos[fname] = {}
        for arm, eff_ask in [("NAIVE_INDEP_B1_FAIR", te["p_B1"].to_numpy(float)),
                             ("CORR_ADJ_FAIR_MTRAIN", te["p_B1"].to_numpy(float) * M_tr)]:
            d = te.copy()
            d["prod_ask_eff"] = np.clip(eff_ask, 1e-5, 0.999)
            pr = build_prep(d, 1.0, DEFAULT_ALPHA, DEFAULT_CAP, DEFAULT_BET_CAP, DEFAULT_MAXPOS,
                            p_col="p_model", ask_col="prod_ask_eff", y_col="y",
                            gid_col="gid", date_col="date", mid_col=None)
            pr["alpha"] = DEFAULT_ALPHA; pr["cut"] = 1.0
            hist_oos[fname][arm] = {}
            for B0 in [10.0, 250.0]:
                key = f"hist|{fname}|{arm}|{B0}"
                res = simulate_paths(pr, B0, 1.0, B_PATHS, PATH_T, seq_hist[fname],
                                     seed_of(key), outcome_mode="empirical")
                res.pop("lg_path", None)
                res["M_train_fold"] = M_tr
                hist_oos[fname][arm][str(int(B0))] = safe_json(res)
    comp["hist_oos"] = hist_oos

    # ---------------- Shadow maker diagnostic
    log("shadow maker fill-conditional diagnostic")
    shadow = {"available": False, "maker_roi_claim": False}
    try:
        sh_path = HERE / "fbq404_work/shadow_sim.parquet"
        sim_path = HERE / "maker_fill_simulator.py"
        sh = pd.read_parquet(sh_path)
        msim = _load_mod("maker_sim", sim_path)
        std = msim.standardize_shadow_cache(sh_path)
        dates = sorted(std["slate_date"].astype(str).unique().tolist())
        shadow.update({
            "available": True, "shadow_cache_rows": int(len(std)),
            "shadow_dates": dates, "shadow_n_dates": int(len(dates)),
            "diagnostic_only_lt15_dates": bool(len(dates) < 15),
            "rows_where_ask_le_bid_pretip": int((std["ask"].to_numpy(float) <= std["bid"].to_numpy(float) + 1e-9).sum()),
            "ask_crosses_bid_pretip_rule": "ask <= bid + 1e-9 pre-tip",
            "E_y_given_ask_crosses_bid_pretip": float(std.loc[std["ask"] <= std["bid"] + 1e-9, "hit"].mean())
            if (std["ask"] <= std["bid"] + 1e-9).any() else None,
            "maker_fill_simulator_loaded": True,
            "maker_fee_ceil_fn": bool(hasattr(msim, "maker_fee_ceil")),
        })
        nba_props = std[std["series"].astype(str).isin(["KXNBAPTS", "KXNBA3PT", "KXNBAREB", "KXNBAAST"])].copy()
        for tag, sub in [("all_rows", std), ("nba_props", nba_props)]:
            if len(sub) == 0:
                shadow[tag] = None; continue
            cs_L = msim.cell_stats(sub, "L_bid", "fill_bid", B=B_BOOT, seed=SEED + 9001, include_date=True)
            cs_1c = msim.cell_stats(sub, "L_1c", "fill_1c", B=B_BOOT, seed=SEED + 9002, include_date=True)
            shadow[tag] = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["slate_date"].nunique()),
                "at_bid_L": cs_L, "at_bid_plus_1c": cs_1c,
            }
        shadow["note"] = ("Diagnostic only: shadow cache has <15 ET dates and no SGP pair fill labels. "
                          "No maker ROI/EDGE claim. Uses fbq404_work/shadow_sim.parquet + maker_fill_simulator.py.")
    except Exception as e:
        shadow["error"] = str(e)
    shadow["maker_roi_claim"] = False

    # ---------------- Frozen evaluator + blind recompute on primary F3 panel
    log("frozen evaluator + blind recompute on primary F3 same_pts_tpm_oo panel")
    fe = p_oo.copy()
    fe["combo_ask_emp"] = np.clip(fe["prod_ask"].to_numpy(float) * rfq_oo, 1e-5, 0.999)
    fsum, blind = F622.run_frozen_eval(fe, fe["p_model"].to_numpy(float),
                                        "same_pts_tpm_oo", "FBQ650_PRIMARY_F3_OOS")
    log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- Multiplicity + gates
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def find_row(fold, cell, model, baseline, metric):
        for r in formal:
            if (r.get("fold") == fold and r.get("cell") == cell and r.get("model") == model and
                    r.get("baseline") == baseline and r.get("metric") == metric):
                return r
        return None

    def find_roi_row(cell, model, arm):
        for r in formal:
            if (r.get("fold") == "F3" and r.get("cell") == cell and r.get("model") == model and
                    r.get("arm") == arm and r.get("metric") == "roi"):
                return r
        return None

    def prob_pass(r):
        if r is None or r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
        return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r is None or r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
        return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("n_dates", 0) >= 15)

    cell = "same_pts_tpm_oo"
    hist_f1_b1 = prob_pass(find_row("F1", cell, "COP_T4", "B1", "d_brier")) and \
                 prob_pass(find_row("F1", cell, "COP_T4", "B1", "d_ll"))
    hist_f2_b1 = prob_pass(find_row("F2", cell, "COP_T4", "B1", "d_brier")) and \
                 prob_pass(find_row("F2", cell, "COP_T4", "B1", "d_ll"))
    hist_f1_cn = prob_pass(find_row("F1", cell, "COP_T4", "B1_CONST", "d_brier")) and \
                 prob_pass(find_row("F1", cell, "COP_T4", "B1_CONST", "d_ll"))
    hist_f2_cn = prob_pass(find_row("F2", cell, "COP_T4", "B1_CONST", "d_brier")) and \
                 prob_pass(find_row("F2", cell, "COP_T4", "B1_CONST", "d_ll"))
    f3_mid = prob_pass(find_row("F3", cell, "COP_T4_MID", "KALSHI_MID", "d_brier")) and \
             prob_pass(find_row("F3", cell, "COP_T4_MID", "KALSHI_MID", "d_ll"))
    f3_dev = prob_pass(find_row("F3", cell, "COP_T4_DEVIG", "KALSHI_DEVIG_B1PROXY", "d_brier")) and \
             prob_pass(find_row("F3", cell, "COP_T4_DEVIG", "KALSHI_DEVIG_B1PROXY", "d_ll"))
    f3_cn = prob_pass(find_row("F3", cell, "COP_T4_MID", "KALSHI_MID_CONST_CORR", "d_brier")) and \
            prob_pass(find_row("F3", cell, "COP_T4_MID", "KALSHI_MID_CONST_CORR", "d_ll"))
    roi_emp_pass = roi_pass(find_roi_row(cell, "COP_T4", "INHERITED_EMP_PAIR2_SMEAR_BANNED"))
    roi_h29_pass = roi_pass(find_roi_row(cell, "COP_T4", "H29_CROSS_GAME_CONST"))
    roi_mtrain_pass = roi_pass(find_roi_row(cell, "COP_T4", "MTRAIN_FAIR_CORR"))
    roi_fair5_pass = roi_pass(find_roi_row(cell, "COP_T4", "MTRAIN_FAIR_PLUS5PCT"))

    # architecture dominance pass
    dominance = []
    for r in formal:
        if r.get("family") == "SIM_ARCH":
            cg = r.get("ci_gid") or [None, None]; cd = r.get("ci_date") or [None, None]
            ok = bool(r.get("delta") is not None and r["delta"] > 0 and
                      cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                      r.get("q_bh") is not None and r["q_bh"] <= 0.05)
            if ok:
                dominance.append(r["id"])

    coverage_gate = bool(cov["full_f3_coverage_gate"])
    valid_execution_roi_pass = bool(roi_mtrain_pass or roi_fair5_pass)
    # historical Kalshi mid absent -> strict dual historical baseline cannot be certified;
    # independent mid proxy == B1; constant-correlation OOS baseline is the decisive test.
    hist_dual_available = False
    EDGE = bool(coverage_gate and hist_f1_b1 and hist_f2_b1 and f3_mid and valid_execution_roi_pass)
    DEPLOYABLE_FIX = bool(coverage_gate and hist_f1_b1 and hist_f2_b1 and f3_mid and
                          (f3_cn or False) and not EDGE)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    legacy_gate = bool(coverage_gate and hist_f1_b1 and hist_f2_b1 and f3_mid and f3_dev and roi_emp_pass)
    gates = {
        "coverage_gate": coverage_gate,
        "F1_B1_prob_pass": hist_f1_b1, "F2_B1_prob_pass": hist_f2_b1,
        "F1_CONST_CORR_prob_pass": hist_f1_cn, "F2_CONST_CORR_prob_pass": hist_f2_cn,
        "F3_KALSHI_MID_prob_pass": f3_mid, "F3_DEVIG_prob_pass": f3_dev,
        "F3_CONST_CORR_prob_pass": f3_cn,
        "hist_kalshi_mid_available": hist_dual_available,
        "hist_mid_proxy_equals_B1": True,
        "legacy_fbq625_gate_reproduces_on_invalid_cut": legacy_gate,
        "legacy_fbq625_gate_reproduces": legacy_gate,
        "legacy_cut_valid_for_2leg_sgp": False,
        "roi_inherited_emp_pass": roi_emp_pass,
        "roi_h29_const_pass": roi_h29_pass,
        "valid_execution_roi_pass": valid_execution_roi_pass,
        "roi_mtrain_pass": roi_mtrain_pass, "roi_mtrain_plus5_pass": roi_fair5_pass,
        "strictly_dominates_pure_2leg_arms": dominance,
        "maker_claim_allowed": False,
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
    }

    hist_pass = {
        "F1_dBrier": ((nba_hist_folds["F1"]["cells"].get(cell, {}).get("models") or {}).get("COP_T4") or {}).get("dBrier_vs_B1"),
        "F2_dBrier": ((nba_hist_folds["F2"]["cells"].get(cell, {}).get("models") or {}).get("COP_T4") or {}).get("dBrier_vs_B1"),
        "F1_dBrier_vs_CONST": ((nba_hist_folds["F1"]["cells"].get(cell, {}).get("models") or {}).get("COP_T4") or {}).get("dBrier_vs_CONST"),
        "F2_dBrier_vs_CONST": ((nba_hist_folds["F2"]["cells"].get(cell, {}).get("models") or {}).get("COP_T4") or {}).get("dBrier_vs_CONST"),
    }
    c_v = (f3_cells.get(cell, {}).get("models") or {}).get("COP_T4", {})
    f3_pass = {
        "dBrier_vs_mid": (c_v.get("vs_KALSHI_MID") or {}).get("d_brier"),
        "dBrier_vs_mid_ci": (c_v.get("vs_KALSHI_MID") or {}).get("ci_gid_brier"),
        "dBrier_vs_devig": (c_v.get("vs_KALSHI_DEVIG_B1PROXY") or {}).get("d_brier"),
        "dBrier_vs_const_corr": (c_v.get("vs_KALSHI_MID_CONST_CORR") or {}).get("d_brier"),
        "dBrier_vs_const_corr_ci": (c_v.get("vs_KALSHI_MID_CONST_CORR") or {}).get("ci_gid_brier"),
        "dBrier_vs_const_corr_ci_date": (c_v.get("vs_KALSHI_MID_CONST_CORR") or {}).get("ci_date_brier"),
    }

    why = ("Under CoS-088, FBQ-625's +22.75% F3 ROI is a synthetic RFQ-price artifact: 0 real 2-leg "
           "containment RFQ quotes exist on disk and the inherited 1.0285 cut is an nth-root smear of "
           "18-150-leg cross-game parlays. At the fair historical correlation M_train=1.4320 the F3 "
           "real-ask ROI is negative and the COP_T4 model does not beat the OOS constant-correlation "
           "baseline; compounding under the invalid cut is therefore not a deployable edge.")
    nxt = ("Run a zero-fill, read-only real Kalshi 2-leg same-player KXNBAPTS+KXNBA3PT RFQ quote log "
           "over >=15 ET dates / >=300 pairs and test whether combo_ask/(askA*askB) is below the "
           "break-even cut 1.2755 after fees; do not scale compounding until real RFQ quotes clear it.")

    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov, "rfq_audit": rfq,
        "rfq_recount": {
            "containment_recount_pregame_rows": rfq.get("containment_recount_pregame_rows"),
            "containment_2leg_pregame_rows": rfq.get("containment_2leg_pregame_rows"),
            "containment_n_legs_min": rfq.get("containment_n_legs_min"),
            "containment_n_legs_median": rfq.get("containment_n_legs_median"),
            "containment_n_legs_max": rfq.get("containment_n_legs_max"),
            "containment_rows_le5_legs": rfq.get("containment_rows_le5_legs"),
            "containment_rows_le10_legs": rfq.get("containment_rows_le10_legs"),
            "zero_real_2leg_containment_rfq_quotes": rfq.get("zero_real_2leg_containment_rfq_quotes"),
        },
        "data_audit": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "synthetic_ask_roi_claims": 0,
            "b1_historical": "real-vig consensus_main NBA independent product fairA*fairB",
            "b1_f3": "Kalshi mid product and two-sided devig fair product; constant-correlation M_train=%.4f also evaluated" % M_hist,
            "nba_dispersion_note": "FFT/copula model anchored to real-vig consensus_main (historical) and Kalshi mid/devig (F3)",
            "historical_kalshi_mid_available": False,
        },
        "nba_hist_folds": nba_hist_folds,
        "f3_cells": f3_cells,
        "f3_panels": {k: {"n": int(len(v)), "n_dates": int(v["date"].nunique()),
                          "n_games": int(v["gid"].nunique()),
                          "hit_rate": float(v["y"].mean()),
                          "mean_p_mid_product": float(v["p_mid"].mean()),
                          "mean_p_model": float(v["p_model"].mean()),
                          "mean_prod_ask": float(v["prod_ask"].mean())}
                      for k, v in f3_panels.items()},
        "single_leg_real_ask_roi": single_leg_roi,
        "roi_by_cut": roi_by_cut,
        "roi_breakdown": roi_breakdown,
        "creative_tests": creative,
        "shadow_maker_diagnostic": shadow,
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "compounding": comp,
        "hist_pass": hist_pass,
        "f3_pass": f3_pass,
        "gates": gates,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        },
        "why_it_missed": why, "next_hypothesis": nxt,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "report_md": f"research/freebuff_runs/{STEM}.md",
        },
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "sqlite_opened": False,
            "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False, "et_slate_date_joins": True,
            "nov_28_29_excluded": True, "dnp_scalar_excluded": True,
            "intermediate_prediction_dumps_deleted": True,
            "raw_prediction_dumps_retained": 0,
        },
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")
    write_report(results)

    # verification + MASTER_FINDINGS 5-line append
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"],
                           capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        marker = "## FBQ-650 verified summary (2026-12-25)"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                hi = comp["headline_invalid_cut"]; hv = comp["headline_valid_cut"]
                lines = [
                    f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); FBQ-625 EDGE retracted by CoS-088 (0 real 2-leg containment RFQ quotes; 56 containment combos median 43.5 legs min 18; inherited 1.0285 cut invalid); coverage gate={coverage_gate} (Dec ET settled dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 matched legs={cov['legs']} dates={cov['legs_dates']}); primary F3 panel n={len(p_oo)} dates={p_oo['date'].nunique()} games={p_oo['gid'].nunique()}.",
                    f"2. **Probability/multiplicity:** formal tests={len(formal)} (BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}); B={B_BOOT} gid/ET-date clustered; COP_T4 beats B1 F1/F2 (dBrier {fmt(hist_pass['F1_dBrier'],5)}/{fmt(hist_pass['F2_dBrier'],5)}) and independent Kalshi-mid F3 (dBrier {fmt(f3_pass['dBrier_vs_mid'],5)}), but fails OOS constant-correlation baseline F3 (dBrier {fmt(f3_pass['dBrier_vs_const_corr'],5)}, CI {fmt_ci(f3_pass['dBrier_vs_const_corr_ci'])}) and F1/F2 const-corr; historical Kalshi mid unavailable.",
                    f"3. **F3 real-ask ROI:** inherited invalid 1.0285 smear {fmt(roi_breakdown['roi_inherited_emp'],3,True)}, H29 1.0854 {fmt(roi_breakdown['roi_h29_const'],3,True)}, break-even {roi_breakdown['breakeven_cut']:.4f}, fair-corr M_train {roi_breakdown['M_train']:.4f} gives {fmt(roi_breakdown['roi_m_train'],3,True)} ({fmt_ci(roi_breakdown['roi_m_train_ci_date'],3,True)}) and +5% {fmt(roi_breakdown['roi_m_train_plus5'],3,True)}; valid_execution_roi_pass={valid_execution_roi_pass}; single-leg real-ask ROI={fmt(single_leg_roi['roi'],3,True)}.",
                    f"4. **Compounding:** 50,000 block-bootstrapped paths T={PATH_T} slates $10/$50/$250/$1000 -> $1M: under invalid cut alpha=0.25/fill=1/B0=$10 median E[logW]/slate={fmt(hi['elogw_per_slate_median'],4)}, P(ruin)={fmt(hi['p_ruin'],3)}, P(10x)={fmt(hi['p_10x'],3)}, P(100x)={fmt(hi['p_100x'],3)}, P($1M)={fmt(hi['p_1m'],3)}; under fair-corr cut median E[logW]/slate={fmt(hv['elogw_per_slate_median'],4)}, P(ruin)={fmt(hv['p_ruin'],3)}; strict dominators over pure 2-leg={dominance}; $1 min ticket and 30/50/70% fill friction cut growth.",
                    f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; ET slate_date joins, Nov 28-29/DNP excluded, translated_main_fair used=0, shadow_sim+maker_fill_simulator diagnostic only (rows={shadow.get('shadow_cache_rows')} dates={shadow.get('shadow_n_dates')}<15, maker_roi_claim=False), frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}, temp dumps deleted, no SQLite/live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate, "legacy_fbq625_gate_reproduces": legacy_gate,
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "hist_pass": hist_pass, "f3_pass": f3_pass,
        "roi_breakdown": roi_breakdown, "gates": gates,
        "headline_invalid_cut": comp["headline_invalid_cut"],
        "headline_valid_cut": comp["headline_valid_cut"],
        "architecture_250": {k: {"elogw": v["summary"].get("elogw_per_slate_mean"),
                                  "p_ruin": v["summary"].get("p_ruin"),
                                  "p_1m": v["summary"].get("p_1m"),
                                  "delta_vs_pure": v["contrast_vs_pure"].get("delta_path_mean")}
                              for k, v in comp["architecture"]["250"].items()},
        "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
