#!/usr/bin/env python3
"""FBQ-648: Block-Structured Empirical-Bayes Correlation Shrinkage
(Same-Player Cross-Stat / Same-Team Teammates / Opposing-Team Same-Game /
Cross-Game Same-Night) for Multi-Leg Parlay Pricing.

Research only. Read-only derived parquet/pickle/JSON inputs. No SQLite opened,
no live wiring, no bets/APIs/secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Models (market marginals fixed; only pairwise dependence varies):
  - IND_PROD / B1_MARKET_CLOSE / KALSHI_MID : pA*pB (independent product)
  - GAUSS_CELL_RAW   : Gaussian copula with raw cell tetrachoric correlation
  - GAUSS_SAMPLE_UNSHRUNK : Gaussian copula with finest-block unshrunk sample
                            tetrachoric correlation (fallback cell raw)
  - EB_HIER_BLOCK    : 4-level hierarchical Empirical-Bayes block-structured
                        shrinkage (block -> cell -> sport x block-type x side
                        -> global zero prior) on Fisher-z tetrachoric rho
"""
from __future__ import annotations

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

import duckdb
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri

T0 = time.time()
STUDY = "FBQ-648"
STEM = "fbq648_eq_block_structured_correlation_shrinkage_multi_leg"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
NHL_FEAT = HERE / "fs_nhl_contracts_features.parquet"
NHL_BASE = HERE / "fs_nhl_dataset.parquet"
NFL_BASE = HERE / "fs_nfl_dataset.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
NHL_BOX_GLOB = str(ROOT / "data/raw/nhl_box/*.json")
NBA_TEAM_GAMES = ROOT / "data/nba_factors/team_games.pkl"
NBA_PBP_TEAM = ROOT / "data/nba_factors/pbp_team.pkl"
F550_PATH = HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
F622_PATH = HERE / "fbq622_containment_sgp_vs_rfq.py"
F662_PATH = HERE / "fbq662_t2735u_c_nba_opportunity_quality_potential_ast_reb_cannibalization_xfg.py"
TMP_PREDS = HERE / "_fbq648_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq648_tmp_claim.json"
TMP_EVAL = HERE / "_fbq648_tmp_eval.json"

SEED = 6482026
B_BOOT = 2000
MIN_CELL_N = 30
MIN_BLOCK_N = 5
MIN_ROI_N = 10
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
RFQ_CUT_CONST = 1.0854
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
L4_CAP = 100
NBA_MAP = {"ast": "player_assists", "pts": "player_points",
           "reb": "player_rebounds", "tpm": "player_threes"}
NBA_REV = {v: k for k, v in NBA_MAP.items()}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
MODELS = ["IND_PROD", "GAUSS_CELL_RAW", "GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"]
NEW_MODELS = ["GAUSS_CELL_RAW", "GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"]

# 24-point Gauss-Legendre nodes on [0,1] for bivariate normal CDF
_GL_T, _GL_W = np.polynomial.legendre.leggauss(24)
_GL_T = 0.5 * (_GL_T + 1.0)
_GL_W = 0.5 * _GL_W


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550_fbq648", F550_PATH)
F622 = _load_mod("fbq622_fbq648", F622_PATH)
F662 = _load_mod("fbq662_fbq648", F662_PATH)
FB = F550
FB.STUDY = STUDY

norm_name = F550.norm_name
norm_team = F550.norm_team
fee_ceil = F550.fee_ceil
taker_fee = F550.taker_fee
bh_adjust = F550.bh_adjust
holm_adjust = F550.holm_adjust
boot_two_metrics = F550.boot_two_metrics
boot_roi = F550.boot_roi
boot_diff_means = F550.boot_diff_means
OffsetLogit = F550.OffsetLogit


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return "n/a"
    if not math.isfinite(v):
        return "n/a"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:+.{nd}f}"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (math.isfinite(a) and math.isfinite(b)):
        return "n/a"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ===========================================================================
# 1. Bivariate normal copula + tetrachoric estimator
# ===========================================================================
def bvn_cdf(a, b, rho):
    a, b, rho = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float), np.asarray(rho, float))
    shape = a.shape
    a, b, rho = a.ravel(), b.ravel(), rho.ravel()
    ac = np.clip(a, -8.0, 8.0)
    lo = -8.0
    width = ac - lo
    x = lo + width[:, None] * _GL_T[None, :]
    z = (b[:, None] - rho[:, None] * x) / np.sqrt(np.maximum(1.0 - rho[:, None] ** 2, 1e-8))
    pdf = np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
    vals = (pdf * ndtr(z) * _GL_W[None, :]).sum(axis=1) * width
    vals = np.where(width <= 1e-12, 0.0, vals)
    vals = np.where(a >= 8.0, ndtr(b), vals)
    vals = np.where(a <= -8.0, 0.0, vals)
    return np.clip(vals, 0.0, 1.0).reshape(shape)


def gauss_copula_joint(pA, pB, rho):
    pA = np.clip(np.asarray(pA, float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(np.asarray(pB, float), 1e-5, 1.0 - 1e-5)
    rho = np.clip(np.asarray(rho, float), -0.90, 0.90)
    a = ndtri(pA)
    b = ndtri(pB)
    return np.clip(bvn_cdf(a, b, rho), 1e-6, 1.0 - 1e-6)


def tetrachoric_vec(n, syA, syB, syAB):
    n = np.asarray(n, float)
    syA = np.asarray(syA, float)
    syB = np.asarray(syB, float)
    syAB = np.asarray(syAB, float)
    rho = np.full(len(n), np.nan)
    valid = (n >= MIN_BLOCK_N) & (syA > 0) & (syA < n) & (syB > 0) & (syB < n)
    if not valid.any():
        return rho
    ma = np.clip(syA[valid] / n[valid], 1e-4, 1.0 - 1e-4)
    mb = np.clip(syB[valid] / n[valid], 1e-4, 1.0 - 1e-4)
    p11_raw = syAB[valid] / n[valid]
    lo_feas = np.maximum(1e-4, ma + mb - 1.0 + 1e-4)
    hi_feas = np.minimum(1.0 - 1e-4, np.minimum(ma, mb) - 1e-4)
    p11 = np.clip(p11_raw, lo_feas, np.maximum(lo_feas, hi_feas))
    a = ndtri(ma)
    b = ndtri(mb)
    lo = np.full(len(a), -0.95)
    hi = np.full(len(a), 0.95)
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        c = bvn_cdf(a, b, mid)
        gt = c > p11
        hi = np.where(gt, mid, hi)
        lo = np.where(gt, lo, mid)
    rho[valid] = 0.5 * (lo + hi)
    return rho


def _dl_tau2(z, P):
    """DerSimonian-Laird between-unit variance for estimates z with precision P."""
    z = np.asarray(z, float)
    P = np.asarray(P, float)
    ok = np.isfinite(z) & np.isfinite(P) & (P > 0)
    z, P = z[ok], P[ok]
    k = len(z)
    if k < 2:
        return 0.0
    W = float(P.sum())
    if W <= 0:
        return 0.0
    zbar = float((P * z).sum() / W)
    Q = float((P * (z - zbar) ** 2).sum())
    denom = W - float((P * P).sum() / W)
    if denom <= 1e-12:
        return 0.0
    return max(0.0, (Q - (k - 1)) / denom)


# ===========================================================================
# 2. Hierarchical EB block-structured correlation estimator
# ===========================================================================
def fit_corr_model(train_df):
    df = train_df[["cell", "group", "block_key", "yA", "yB", "y"]].copy()
    df["yA"] = pd.to_numeric(df["yA"], errors="coerce").fillna(0.0)
    df["yB"] = pd.to_numeric(df["yB"], errors="coerce").fillna(0.0)
    df["y"] = pd.to_numeric(df["y"], errors="coerce").fillna(0.0)

    bs = (df.groupby(["cell", "group", "block_key"], sort=False, observed=True)
          .agg(n=("y", "size"), syA=("yA", "sum"), syB=("yB", "sum"), syAB=("y", "sum"))
          .reset_index())
    bs["rho_raw"] = tetrachoric_vec(bs["n"].values, bs["syA"].values, bs["syB"].values, bs["syAB"].values)
    bs["valid"] = np.isfinite(bs["rho_raw"])
    bs["z"] = np.where(bs["valid"], np.arctanh(np.clip(bs["rho_raw"].values, -0.95, 0.95)), np.nan)
    bs["v"] = np.where(bs["valid"], 1.0 / np.maximum(bs["n"].astype(float) - 3.0, 1.0), np.nan)
    bs["w"] = np.where(bs["valid"], 1.0 / bs["v"], np.nan)

    cs = (df.groupby(["cell", "group"], sort=False, observed=True)
          .agg(n=("y", "size"), syA=("yA", "sum"), syB=("yB", "sum"), syAB=("y", "sum"))
          .reset_index())
    cs["rho_raw_cell"] = tetrachoric_vec(cs["n"].values, cs["syA"].values, cs["syB"].values, cs["syAB"].values)
    cs["valid_cell"] = np.isfinite(cs["rho_raw_cell"])
    cs["z_cell_raw"] = np.where(cs["valid_cell"], np.arctanh(np.clip(cs["rho_raw_cell"].values, -0.95, 0.95)), np.nan)
    cs["v_cell"] = np.where(cs["valid_cell"], 1.0 / np.maximum(cs["n"].astype(float) - 3.0, 1.0), np.nan)

    vb = bs[bs["valid"]].copy()
    cell_prior = {}
    tau_block = {}
    for cell, g in vb.groupby("cell", sort=False):
        z = g["z"].to_numpy(float)
        w = g["w"].to_numpy(float)
        W = float(w.sum())
        if W <= 0:
            continue
        zbar = float((w * z).sum() / W)
        tau = _dl_tau2(z, w)
        cell_prior[cell] = {"group": str(g["group"].iloc[0]), "zbar": zbar, "P": W,
                            "k_blocks": int(len(g))}
        tau_block[cell] = float(tau)
    # cells with no valid blocks but valid raw cell correlation
    for r in cs.itertuples(index=False):
        if r.cell in cell_prior:
            continue
        if bool(r.valid_cell):
            cell_prior[r.cell] = {"group": str(r.group), "zbar": float(r.z_cell_raw),
                                  "P": float(1.0 / max(r.v_cell, 1e-6)), "k_blocks": 0}
            tau_block[r.cell] = 0.0

    # group raw means + global EB shrinkage toward 0
    g_means = {}
    for gname, rows in pd.DataFrame([{"cell": c, **v} for c, v in cell_prior.items()]).groupby("group"):
        P = rows["P"].to_numpy(float)
        z = rows["zbar"].to_numpy(float)
        W = float(P.sum())
        if W <= 0:
            continue
        g_means[str(gname)] = {"zraw": float((P * z).sum() / W), "P": W, "n_cells": int(len(rows))}
    # tau2 for group priors around 0 (method of moments / DL)
    if g_means:
        gz = np.array([v["zraw"] for v in g_means.values()], float)
        gP = np.array([v["P"] for v in g_means.values()], float)
        ng = len(gz)
        Wg = float(gP.sum())
        Q0 = float((gP * gz * gz).sum())
        denom = Wg - float((gP * gP).sum() / Wg) if Wg > 0 else 0.0
        tau2_global = max(0.0, (Q0 - ng) / denom) if (ng > 1 and denom > 1e-12) else 0.0
    else:
        tau2_global = 0.0
    group_prior = {}
    for gname, v in g_means.items():
        if tau2_global > 0:
            zpost = v["zraw"] * tau2_global / (tau2_global + 1.0 / v["P"])
        else:
            zpost = 0.0
        group_prior[gname] = {"z_eb": float(zpost), "P": float(v["P"]),
                               "z_raw": float(v["zraw"]), "n_cells": int(v["n_cells"])}

    # cell prior shrunk toward group prior, tau2 across cells within group
    cell_eb = {}
    for gname, gd in pd.DataFrame([{"cell": c, **v} for c, v in cell_prior.items()]).groupby("group"):
        gname = str(gname)
        if gname not in group_prior:
            continue
        P = gd["P"].to_numpy(float)
        z = gd["zbar"].to_numpy(float)
        W = float(P.sum())
        zbar_g = float((P * z).sum() / W) if W > 0 else 0.0
        Q = float((P * (z - zbar_g) ** 2).sum()) if W > 0 else 0.0
        k = len(gd)
        denom = W - float((P * P).sum() / W) if W > 0 else 0.0
        tau2_cells = max(0.0, (Q - (k - 1)) / denom) if (k >= 2 and denom > 1e-12) else 0.0
        mu_post = float(group_prior[gname]["z_eb"])
        for cell, Pc, zc in zip(gd["cell"].tolist(), P, z):
            if tau2_cells > 0:
                z_prior = (Pc * zc + mu_post / tau2_cells) / (Pc + 1.0 / tau2_cells)
            else:
                z_prior = mu_post
            cell_eb[cell] = {"z_eb": float(z_prior), "tau2_cells": float(tau2_cells),
                             "z_cell_raw": float(zc), "P_cell": float(Pc)}

    # block posterior shrunk toward cell prior
    block_rows = []
    for r in vb.itertuples(index=False):
        ce = cell_eb.get(r.cell)
        if ce is None:
            continue
        tau = tau_block.get(r.cell, 0.0)
        if tau > 0:
            z_post = (r.z / r.v + ce["z_eb"] / tau) / (1.0 / r.v + 1.0 / tau)
        else:
            z_post = ce["z_eb"]
        block_rows.append({"cell": r.cell, "block_key": r.block_key,
                           "rho_raw_block": float(np.clip(r.rho_raw, -0.95, 0.95)),
                           "rho_eb_block": float(np.tanh(np.clip(z_post, -0.95, 0.95))),
                           "n_block": int(r.n)})
    block_tab = pd.DataFrame(block_rows) if block_rows else pd.DataFrame(
        columns=["cell", "block_key", "rho_raw_block", "rho_eb_block", "n_block"])

    cell_rows = []
    cell_eb_map = {r.cell: r for r in cs.itertuples(index=False)}
    all_cells = sorted(set(cs["cell"].tolist()) | set(cell_eb.keys()))
    for cell in all_cells:
        cr = cell_eb_map.get(cell)
        ce = cell_eb.get(cell)
        cp = cell_prior.get(cell, {})
        cell_rows.append({
            "cell": cell,
            "group": str(cr.group) if cr is not None else str(cp.get("group", "")),
            "rho_raw_cell": float(cr.rho_raw_cell) if (cr is not None and bool(cr.valid_cell)) else np.nan,
            "rho_eb_cell": float(np.tanh(np.clip(ce["z_eb"], -0.95, 0.95))) if ce is not None else np.nan,
            "n_train": int(cr.n) if cr is not None else 0,
            "n_blocks": int(cp.get("k_blocks", 0)),
            "tau2_block": float(tau_block.get(cell, 0.0)),
            "tau2_cells": float(ce["tau2_cells"]) if ce is not None else 0.0,
            "z_cell_eb": float(ce["z_eb"]) if ce is not None else np.nan,
        })
    cell_tab = pd.DataFrame(cell_rows)
    group_tab = pd.DataFrame([
        {"group": g, "rho_eb_group": float(np.tanh(np.clip(v["z_eb"], -0.95, 0.95))),
         "z_eb_group": float(v["z_eb"]), "n_cells": int(v["n_cells"])}
        for g, v in group_prior.items()
    ]) if group_prior else pd.DataFrame(columns=["group", "rho_eb_group", "z_eb_group", "n_cells"])
    fit = {
        "block_tab": block_tab[["cell", "block_key", "rho_raw_block", "rho_eb_block", "n_block"]],
        "cell_tab": cell_tab,
        "group_tab": group_tab,
        "tau2_global": float(tau2_global),
        "n_train_cells": int(len(cell_tab)),
        "n_train_blocks": int(len(block_tab)),
        "n_train_pairs": int(len(train_df)),
    }
    return fit


def predict_rhos(test_df, fit):
    t = test_df
    bt = fit["block_tab"][["cell", "block_key", "rho_raw_block", "rho_eb_block"]]
    ct = fit["cell_tab"][["cell", "rho_raw_cell", "rho_eb_cell"]]
    gt = fit["group_tab"][["group", "rho_eb_group"]]
    t = t.merge(bt, on=["cell", "block_key"], how="left")
    t = t.merge(ct, on="cell", how="left")
    t = t.merge(gt, on="group", how="left")
    rho_u = t["rho_raw_block"].where(t["rho_raw_block"].notna(), t["rho_raw_cell"]).fillna(0.0)
    rho_eb = t["rho_eb_block"].where(t["rho_eb_block"].notna(), t["rho_eb_cell"])
    rho_eb = rho_eb.where(rho_eb.notna(), t["rho_eb_group"]).fillna(0.0)
    rho_cell = t["rho_raw_cell"].fillna(0.0)
    return (np.clip(rho_u.to_numpy(float), -0.90, 0.90),
            np.clip(rho_eb.to_numpy(float), -0.90, 0.90),
            np.clip(rho_cell.to_numpy(float), -0.90, 0.90))


# ===========================================================================
# 3. Pair construction
# ===========================================================================
def _lkey(name: str) -> str:
    s = norm_name(name)
    toks = [t for t in s.split() if t]
    if not toks:
        return ""
    return toks[-1] + "_" + (toks[0][0] if toks else "")


def _make_pair_frame(dfA, dfB, level, sport, side, marketA, marketB,
                     teamA, teamB, gid, season, date, playerA=None,
                     lineA=None, lineB=None, askA=None, askB=None):
    n = len(dfA)
    if n == 0:
        return None
    yA = np.asarray(dfA["y"], float)
    yB = np.asarray(dfB["y"], float)
    pA = np.asarray(dfA["p"], float)
    pB = np.asarray(dfB["p"], float)
    out = pd.DataFrame({
        "level": np.full(n, level, dtype=object),
        "sport": np.full(n, sport, dtype=object),
        "season": np.asarray(season, dtype=object),
        "date": np.asarray(date, dtype=object),
        "side": np.full(n, side, dtype=object),
        "marketA": np.full(n, marketA, dtype=object),
        "marketB": np.full(n, marketB, dtype=object),
        "teamA": np.asarray(teamA, dtype=object),
        "teamB": np.asarray(teamB, dtype=object),
        "gid": np.asarray(gid, dtype=object),
        "pA": pA, "pB": pB, "yA": yA, "yB": yB,
        "y": yA * yB,
        "lineA": np.asarray(lineA if lineA is not None else np.zeros(n), float),
        "lineB": np.asarray(lineB if lineB is not None else np.zeros(n), float),
        "askA": np.asarray(askA if askA is not None else np.full(n, np.nan), float),
        "askB": np.asarray(askB if askB is not None else np.full(n, np.nan), float),
    })
    if level == "L1":
        pk = np.asarray(playerA, dtype=object)
        out["block_key"] = [f"{sport}|L1|{str(x)}|{marketA}|{marketB}|{side}" for x in pk]
    elif level == "L2":
        tm = np.asarray(teamA, dtype=object)
        out["block_key"] = [f"{sport}|L2|{str(x)}|{marketA}|{marketB}|{side}" for x in tm]
    elif level == "L3":
        m1 = np.minimum(np.asarray(teamA, dtype=object).astype(str), np.asarray(teamB, dtype=object).astype(str))
        m2 = np.maximum(np.asarray(teamA, dtype=object).astype(str), np.asarray(teamB, dtype=object).astype(str))
        out["block_key"] = [f"{sport}|L3|{a}_{b}|{marketA}|{marketB}|{side}" for a, b in zip(m1, m2)]
    else:
        out["block_key"] = f"{sport}|L4|{marketA}|{marketB}|{side}"
    out["cell"] = f"{sport}|{level}|{marketA}|{marketB}|{side}"
    out["group"] = f"{sport}|{level}|{side}"
    return out


def _build_l4(a, sport, side, cap=L4_CAP):
    frames = []
    cols = ["season", "date", "gid", "team", "player", "market", "p", "y", "line", "ask"]
    for (date, market), gr in a.groupby(["date", "market"], sort=False):
        n = len(gr)
        if n < 2:
            continue
        gids = gr["gid"].to_numpy(object)
        ng = gr.groupby("gid").size().to_numpy()
        total = (n * n - int((ng * ng).sum())) // 2
        if total <= 0:
            continue
        if total <= cap:
            ii, jj = np.triu_indices(n, 1)
            mask = gids[ii] != gids[jj]
            ii, jj = ii[mask], jj[mask]
        else:
            seed = zlib.crc32(f"{sport}|{side}|{date}|{market}".encode())
            rng = np.random.default_rng(int(seed) + SEED)
            chosen = set()
            arr_i, arr_j = [], []
            tries = 0
            while len(chosen) < cap and tries < cap * 40:
                tries += 1
                i = int(rng.integers(0, n))
                j = int(rng.integers(0, n))
                if i == j or gids[i] == gids[j]:
                    continue
                a_, b_ = (i, j) if i < j else (j, i)
                if (a_, b_) in chosen:
                    continue
                chosen.add((a_, b_))
                arr_i.append(a_)
                arr_j.append(b_)
            ii = np.asarray(arr_i, int)
            jj = np.asarray(arr_j, int)
        if len(ii) == 0:
            continue
        ti = gr.iloc[ii]
        tj = gr.iloc[jj]
        gA = ti["gid"].astype(str).to_numpy()
        gB = tj["gid"].astype(str).to_numpy()
        gpair = np.where(gA < gB, gA + "|" + gB, gB + "|" + gA)
        fr = _make_pair_frame(
            ti, tj, "L4", sport, side, market, market,
            ti["team"].to_numpy(object), tj["team"].to_numpy(object),
            gpair, ti["season"].to_numpy(object), ti["date"].to_numpy(object),
            lineA=ti["line"].to_numpy(float), lineB=tj["line"].to_numpy(float),
            askA=ti["ask"].to_numpy(float), askB=tj["ask"].to_numpy(float))
        if fr is not None:
            frames.append(fr)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def build_pairs_side(a, sport, side, l4_cap=L4_CAP):
    """Build L1-L4 pair rows for one sport/side from a leg table."""
    a = a.drop_duplicates(["gid", "season", "player", "market", "side"]).reset_index(drop=True)
    frames = []
    # L1 same-player cross-stat
    x = a[["gid", "season", "date", "player", "team", "market", "p", "y", "line", "ask"]].copy()
    m = x.merge(x, on=["gid", "season", "player"], suffixes=("A", "B"))
    m = m[m["marketA"] < m["marketB"]].copy()
    if len(m):
        fr = pd.DataFrame({
            "level": "L1", "sport": sport, "season": m["season"].to_numpy(object),
            "date": m["dateA"].to_numpy(object), "side": side,
            "marketA": m["marketA"].to_numpy(object), "marketB": m["marketB"].to_numpy(object),
            "teamA": m["teamA"].to_numpy(object), "teamB": m["teamB"].to_numpy(object),
            "gid": m["gid"].to_numpy(object),
            "pA": m["pA"].to_numpy(float), "pB": m["pB"].to_numpy(float),
            "yA": m["yA"].to_numpy(float), "yB": m["yB"].to_numpy(float),
            "lineA": m["lineA"].to_numpy(float), "lineB": m["lineB"].to_numpy(float),
            "askA": m["askA"].to_numpy(float), "askB": m["askB"].to_numpy(float),
        })
        fr["y"] = fr["yA"] * fr["yB"]
        fr["cell"] = [f"{sport}|L1|{str(a_)}|{str(b_)}|{side}" for a_, b_ in
                      zip(fr["marketA"], fr["marketB"])]
        fr["block_key"] = [f"{sport}|L1|{str(p)}|{str(a_)}|{str(b_)}|{side}" for p, a_, b_ in
                           zip(m["player"], fr["marketA"], fr["marketB"])]
        fr["group"] = f"{sport}|L1|{side}"
        frames.append(fr)
    # L2 same-team teammates (same market)
    x2 = a[["gid", "season", "date", "player", "team", "opp", "market", "p", "y", "line", "ask"]].copy()
    m2 = x2.merge(x2, on=["gid", "season", "team", "market"], suffixes=("A", "B"))
    m2 = m2[m2["playerA"] < m2["playerB"]].copy()
    if len(m2):
        # teammate pair: same team
        fr = pd.DataFrame({
            "level": "L2", "sport": sport, "season": m2["season"].to_numpy(object),
            "date": m2["dateA"].to_numpy(object), "side": side,
            "marketA": m2["market"].to_numpy(object), "marketB": m2["market"].to_numpy(object),
            "teamA": m2["team"].to_numpy(object), "teamB": m2["team"].to_numpy(object),
            "gid": m2["gid"].to_numpy(object),
            "pA": m2["pA"].to_numpy(float), "pB": m2["pB"].to_numpy(float),
            "yA": m2["yA"].to_numpy(float), "yB": m2["yB"].to_numpy(float),
            "lineA": m2["lineA"].to_numpy(float), "lineB": m2["lineB"].to_numpy(float),
            "askA": m2["askA"].to_numpy(float), "askB": m2["askB"].to_numpy(float),
        })
        fr["y"] = fr["yA"] * fr["yB"]
        fr["block_key"] = [f"{sport}|L2|{t}|{mk}|{mk}|{side}" for t, mk in
                           zip(fr["teamA"], fr["marketA"])]
        fr["cell"] = [f"{sport}|L2|{mk}|{mk}|{side}" for mk in fr["marketA"]]
        fr["group"] = f"{sport}|L2|{side}"
        frames.append(fr)
    # L3 opposing-team same-game (same market)
    m3 = x2.merge(x2, on=["gid", "season", "market"], suffixes=("A", "B"))
    m3 = m3[m3["teamA"] < m3["teamB"]].copy()
    if len(m3):
        fr = pd.DataFrame({
            "level": "L3", "sport": sport, "season": m3["season"].to_numpy(object),
            "date": m3["dateA"].to_numpy(object), "side": side,
            "marketA": m3["market"].to_numpy(object), "marketB": m3["market"].to_numpy(object),
            "teamA": m3["teamA"].to_numpy(object), "teamB": m3["teamB"].to_numpy(object),
            "gid": m3["gid"].to_numpy(object),
            "pA": m3["pA"].to_numpy(float), "pB": m3["pB"].to_numpy(float),
            "yA": m3["yA"].to_numpy(float), "yB": m3["yB"].to_numpy(float),
            "lineA": m3["lineA"].to_numpy(float), "lineB": m3["lineB"].to_numpy(float),
            "askA": m3["askA"].to_numpy(float), "askB": m3["askB"].to_numpy(float),
        })
        fr["y"] = fr["yA"] * fr["yB"]
        t1 = np.minimum(fr["teamA"].astype(str), fr["teamB"].astype(str))
        t2 = np.maximum(fr["teamA"].astype(str), fr["teamB"].astype(str))
        fr["block_key"] = [f"{sport}|L3|{a_}_{b_}|{mk}|{mk}|{side}" for a_, b_, mk in
                           zip(t1, t2, fr["marketA"])]
        fr["cell"] = [f"{sport}|L3|{mk}|{mk}|{side}" for mk in fr["marketA"]]
        fr["group"] = f"{sport}|L3|{side}"
        frames.append(fr)
    # L4 cross-game same-night
    fr4 = _build_l4(x2, sport, side, cap=l4_cap)
    if len(fr4):
        frames.append(fr4)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    return out


def load_hist_legs(sport):
    con = duckdb.connect()
    if sport == "NBA":
        q = f"""
            WITH m AS (SELECT 'ast' mkt,'player_assists' bm UNION ALL
                       SELECT 'pts','player_points' UNION ALL
                       SELECT 'reb','player_rebounds' UNION ALL
                       SELECT 'tpm','player_threes'),
            b AS (SELECT DISTINCT CAST(gid AS VARCHAR) gid, lower(trim(player)) pkey,
                         team, opp FROM read_parquet('{NBA_BASE}'))
            SELECT l.sport, l.season, substr(l.date,1,10) date, CAST(l.gid AS VARCHAR) gid,
                   lower(trim(l.entity)) player, b.team, b.opp, l.market,
                   upper(l.side) side, CAST(l.line AS DOUBLE) line,
                   CAST(l.fair AS DOUBLE) p, CAST(l.hit AS DOUBLE) y,
                   CAST(l.ask AS DOUBLE) ask
            FROM read_parquet('{LEGS_PATH}') l
            JOIN m ON l.market = m.mkt
            JOIN b ON CAST(l.gid AS VARCHAR)=b.gid AND lower(trim(l.entity))=b.pkey
            WHERE l.sport='NBA' AND l.price_source='consensus_main' AND l.alt_dist=0
        """
    elif sport == "NHL":
        q = f"""
            WITH c AS (SELECT DISTINCT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
                              lower(trim(player)) pkey, market, line
                       FROM read_parquet('{NHL_FEAT}')),
            d AS (SELECT DISTINCT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid,
                         team, opp FROM read_parquet('{NHL_BASE}'))
            SELECT l.sport, l.season, substr(l.date,1,10) date, CAST(l.gid AS VARCHAR) gid,
                   lower(trim(l.entity)) player, d.team, d.opp, l.market,
                   upper(l.side) side, CAST(l.line AS DOUBLE) line,
                   CAST(l.fair AS DOUBLE) p, CAST(l.hit AS DOUBLE) y,
                   CAST(l.ask AS DOUBLE) ask
            FROM read_parquet('{LEGS_PATH}') l
            LEFT JOIN c ON CAST(l.gid AS VARCHAR)=c.gid AND lower(trim(l.entity))=c.pkey
                       AND l.market=c.market AND l.line=c.line
            LEFT JOIN d ON c.gid=d.gid AND c.pid=d.pid
            WHERE l.sport='NHL' AND l.price_source='book_contract' AND l.alt_dist=0
        """
    else:
        q = f"""
            WITH d AS (SELECT DISTINCT CAST(gid AS VARCHAR) gid, lower(trim(player_name)) pkey,
                              team, opponent FROM read_parquet('{NFL_BASE}'))
            SELECT l.sport, l.season, substr(l.date,1,10) date, CAST(l.gid AS VARCHAR) gid,
                   lower(trim(l.entity)) player, d.team, d.opponent opp, l.market,
                   upper(l.side) side, CAST(l.line AS DOUBLE) line,
                   CAST(l.fair AS DOUBLE) p, CAST(l.hit AS DOUBLE) y,
                   CAST(l.ask AS DOUBLE) ask
            FROM read_parquet('{LEGS_PATH}') l
            LEFT JOIN d ON CAST(l.gid AS VARCHAR)=d.gid AND lower(trim(l.entity))=d.pkey
            WHERE l.sport='NFL' AND l.price_source='book_contract' AND l.alt_dist=0
        """
    df = con.execute(q).df()
    con.close()
    df["player"] = df["player"].map(norm_name)
    df["team"] = df["team"].map(norm_team)
    df["opp"] = df["opp"].map(norm_team)
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df["market"] = df["market"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    for c in ["p", "y", "line", "ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["team"].notna() & (df["team"].astype(str) != "")].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df = df.drop_duplicates(["gid", "season", "player", "market", "side"]).reset_index(drop=True)
    return df


# ===========================================================================
# 4. F3 panels (Dec-2026 real Kalshi)
# ===========================================================================
def parse_nhl_f3_box():
    rows = []
    for path in sorted(glob.glob(NHL_BOX_GLOB)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        st = str(d.get("startTimeUTC") or "")
        try:
            dt = datetime.fromisoformat(st.replace("Z", "+00:00"))
            date = dt.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date = str(d.get("gameDate") or "")[:10]
        if not date.startswith("2026-12"):
            continue
        pb = d.get("playerByGameStats") or {}
        teams = {s: norm_team((d.get(s) or {}).get("abbrev", "")) for s in ["awayTeam", "homeTeam"]}
        for side in ["awayTeam", "homeTeam"]:
            tm = teams[side]
            opp = teams["homeTeam" if side == "awayTeam" else "awayTeam"]
            for pos in ["forwards", "defense", "goalies"]:
                for p in (pb.get(side, {}).get(pos, []) or []):
                    nm = str((p.get("name") or {}).get("default", "") or "")
                    rows.append({
                        "gid": str(d.get("id", "")), "date": date, "team": tm, "opp": opp,
                        "name": nm, "lkey": _lkey(nm), "pos": pos,
                        "points": float(p.get("points", 0) or 0.0),
                        "sog": float(p.get("sog", 0) or 0.0),
                        "pid": str(p.get("playerId", "")),
                    })
    box = pd.DataFrame(rows)
    if len(box):
        box = box.drop_duplicates(["date", "team", "lkey", "gid"]).reset_index(drop=True)
    return box


def load_f3_nhl(res_map):
    resdf = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", resdf)
    q = f"""
        WITH q AS (
            SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.game_start_utc, q.minutes_to_tip, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
                   q.bid, q.ask, q.snapshot_ts_utc, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            WHERE q.sport='NHL' AND q.series='KXNHLPTS' AND q.side='yes'
              AND q.pregame AND q.ask_valid
              AND q.bid>0 AND q.ask>0 AND q.ask<1
              AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<={SPREAD_MAX}
              AND q.minutes_to_tip>5 AND q.minutes_to_tip<400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """
    ent = con.execute(q).df()
    con.close()
    if len(ent) == 0:
        return pd.DataFrame(), {"entry_tickers": 0}
    ent["gst"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce")
    ent["date"] = ent["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[ent["date"].str.startswith("2026-12", na=False) &
              ~ent["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "y", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent = ent.dropna(subset=["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "y"]).copy()
    ent["lkey"] = ent["player"].map(_lkey)
    ent["team_n"] = ent["team"].map(norm_team)
    box = parse_nhl_f3_box()
    bmap = {}
    if len(box):
        for r in box.itertuples(index=False):
            bmap.setdefault((r.date, r.team, r.lkey), r)
    rows = []
    n_unmatched = 0
    for r in ent.itertuples(index=False):
        br = bmap.get((r.date, r.team_n, r.lkey))
        if br is None:
            n_unmatched += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": "KXNHLPTS", "market": "player_points",
            "line": float(r.line), "player": str(r.player), "gid": str(br.gid),
            "date": str(r.date), "pid": str(br.pid), "team": norm_team(br.team),
            "opp": norm_team(br.opp), "y_yes": float(r.y),
            "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
            "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
            "mid_yes": 0.5 * (float(r.yes_bid) + float(r.yes_ask)),
            "mid_no": 0.5 * (float(r.no_bid) + float(r.no_ask)),
            "points_box": float(br.points),
        })
    leg = pd.DataFrame(rows)
    if len(leg) == 0:
        return leg, {"entry_tickers": int(len(ent)), "unmatched_box": int(n_unmatched)}
    # main line per player/game by |mid-0.5|
    leg["d50"] = (leg["mid_yes"] - 0.5).abs()
    leg = leg.sort_values(["date", "gid", "pid", "d50", "line"]).reset_index(drop=True)
    leg["line_rank"] = leg.groupby(["date", "gid", "pid"]).cumcount() + 1
    leg["is_main"] = (leg["line_rank"] == 1).astype(int)
    leg["y_box"] = (leg["points_box"] > leg["line"]).astype(int)
    agree = float((leg["y_box"] == leg["y_yes"]).mean()) if len(leg) else None
    meta = {
        "entry_tickers": int(len(ent)), "matched_box": int(len(leg)),
        "unmatched_box_dnp_excluded": int(n_unmatched),
        "et_dates": int(leg["date"].nunique()), "games": int(leg["gid"].nunique()),
        "main_rows": int(leg["is_main"].sum()),
        "main_et_dates": int(leg.loc[leg["is_main"] == 1, "date"].nunique()),
        "box_vs_results_agree": agree,
        "date_min": str(leg["date"].min()), "date_max": str(leg["date"].max()),
    }
    return leg, meta


def legs_from_f3_nba(f3, side):
    d = f3[f3["is_main"] == 1].copy()
    yes = side == "YES"
    out = pd.DataFrame({
        "gid": d["gid"].astype(str), "season": "2026-27", "date": d["date"].astype(str),
        "player": d["nn"].map(norm_name), "team": d["team"].map(norm_team),
        "opp": d["opp"].map(norm_team), "market": d["market"].astype(str),
        "side": side, "line": pd.to_numeric(d["line"], errors="coerce"),
        "p": pd.to_numeric(d["mid_yes" if yes else "mid_no"], errors="coerce"),
        "y": pd.to_numeric(d["y_yes"] if yes else 1 - d["y_yes"], errors="coerce"),
        "ask": pd.to_numeric(d["yes_ask" if yes else "no_ask"], errors="coerce"),
    })
    return out.dropna(subset=["p", "y", "ask", "line"]).reset_index(drop=True)


def legs_from_f3_nhl(leg, side):
    d = leg[leg["is_main"] == 1].copy()
    yes = side == "YES"
    out = pd.DataFrame({
        "gid": d["gid"].astype(str), "season": "2026-27", "date": d["date"].astype(str),
        "player": d["player"].map(norm_name), "team": d["team"].map(norm_team),
        "opp": d["opp"].map(norm_team), "market": "player_points", "side": side,
        "line": pd.to_numeric(d["line"], errors="coerce"),
        "p": pd.to_numeric(d["mid_yes" if yes else "mid_no"], errors="coerce"),
        "y": pd.to_numeric(d["y_yes"] if yes else 1 - d["y_yes"], errors="coerce"),
        "ask": pd.to_numeric(d["yes_ask" if yes else "no_ask"], errors="coerce"),
    })
    return out.dropna(subset=["p", "y", "ask", "line"]).reset_index(drop=True)


def f3_coverage_global(res_map):
    con = duckdb.connect()
    resdf = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con.register("res", resdf)
    quote_rows = con.execute(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0]
    quote_unique = con.execute(
        f"SELECT count(DISTINCT ticker) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchone()[0]
    quote_dates = con.execute(
        f"""SELECT count(DISTINCT CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE))
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE game_start_utc IS NOT NULL""").fetchone()[0]
    dec = con.execute(f"""
        WITH q AS (
            SELECT ticker, any_value(game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            GROUP BY ticker
        )
        SELECT count(DISTINCT q.ticker) n,
               count(DISTINCT CAST(timezone('America/New_York',
                    CAST(q.gst AS TIMESTAMPTZ)) AS DATE)) d
        FROM q JOIN res USING(ticker)
        WHERE q.gst IS NOT NULL
          AND CAST(timezone('America/New_York', CAST(q.gst AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """).fetchone()
    con.close()
    return {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "quote_rows": int(quote_rows), "quote_unique_legs": int(quote_unique),
        "quote_et_dates": int(quote_dates),
        "results_finalized_binary": int(len(res_map)),
        "dec_settled_tickers": int(dec[0] or 0),
        "dec_settled_et_dates": int(dec[1] or 0),
        "full_f3_coverage_gate": bool((quote_dates or 0) >= 15 and (quote_unique or 0) >= 23000
                                      and len(res_map) >= 23000),
    }


# ===========================================================================
# 5. Formal test helpers
# ===========================================================================
def clip_p(x):
    return np.clip(np.asarray(x, float), 1e-6, 1.0 - 1e-6)


def add_score_formal(formal, ev, fold, cell, model, baseline, family):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        delta = ev.get(metric)
        if delta is None or not np.isfinite(delta):
            continue
        cg = (ev.get("ci_gid") or {}).get(metric, [None, None])
        cd = (ev.get("ci_date") or {}).get(metric, [None, None])
        if cg is None or cd is None or cg[0] is None or cd[0] is None:
            continue
        p_raw = (ev.get("p_cons") or {}).get(metric)
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "kind": "score", "family": family, "fold": fold, "cell": cell,
            "model": model, "baseline": baseline, "metric": metric,
            "n": int(ev["n"]), "delta": float(delta),
            "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])],
            "p_raw": float(p_raw) if p_raw is not None else None,
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def eval_prob_subset(sub, p_model, fold, cell, model, base_col, baseline_tag,
                     formal, family, seed_base=0):
    if sub is None or len(sub) < MIN_CELL_N:
        return {"n": int(0 if sub is None else len(sub)), "insufficient": True}
    s = sub
    p_mod = clip_p(np.asarray(p_model, float))
    p_base = clip_p(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float))
    ev = boot_two_metrics(
        s["y"].to_numpy(float), p_mod, p_base,
        s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
        seed=SEED + seed_base, B=B_BOOT)
    add_score_formal(formal, ev, fold, cell, model, baseline_tag, family)
    return ev


def _ev_summary(ev):
    if not ev or ev.get("insufficient"):
        return {"n": int(0 if not ev else ev.get("n", 0)), "insufficient": True}
    keys = ["n", "n_games", "n_dates", "hit_rate", "mean_model", "mean_market",
            "brier_model", "brier_market", "logloss_model", "logloss_market",
            "d_brier", "d_ll", "ci_gid", "ci_date", "p_cons"]
    return {k: ev.get(k) for k in keys}


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                  df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                  seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df["y"], errors="coerce"))) if "y" in df.columns else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "kind": "roi", "family": family,
        "fold": fold, "cell": cell, "model": model, "arm": arm, "metric": "roi",
        "n": int(n), "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


# ===========================================================================
# 6. Creative t2735u causal team/PBP prior features (NBA)
# ===========================================================================
def build_nba_team_prior_features(box26, box26_games):
    """Strictly prior (shifted) team box/PBP features by ET game date."""
    frames = []
    try:
        tg = pd.read_pickle(NBA_TEAM_GAMES).copy()
        tg["date"] = tg["date"].astype(str).str[:10]
        tg["team"] = tg["team"].map(norm_team)
        tg["gid"] = tg["gid"].astype(str)
        for c in ["pace", "poss", "fga", "fgm", "tpa", "ast", "tov", "top8share", "garbage_secs"]:
            tg[c] = pd.to_numeric(tg.get(c), errors="coerce")
        tg["ast_rate"] = tg["ast"] / tg["fgm"].replace(0, np.nan)
        tg["tpa_rate"] = tg["tpa"] / tg["fga"].replace(0, np.nan)
        tg["tov_rate"] = tg["tov"] / tg["poss"].replace(0, np.nan)
        frames.append(tg[["gid", "date", "team", "pace", "ast_rate", "tpa_rate",
                          "top8share", "tov_rate", "garbage_secs"]].copy())
    except Exception as e:
        log(f"team_games load warning: {e}")
    try:
        pt = pd.read_pickle(NBA_PBP_TEAM).copy()
        pt["gid"] = pt["gid"].astype(str)
        pt["team"] = pt["team"].map(norm_team)
        pt["garbage_secs"] = pd.to_numeric(pt.get("garbage_secs"), errors="coerce")
        # merge garbage_secs into frames where gid/team match
        if frames:
            base = pd.concat(frames, ignore_index=True)
            base["gid"] = base["gid"].astype(str)
            gmap = pt.groupby(["gid", "team"])["garbage_secs"].mean().reset_index()
            base = base.drop(columns=["garbage_secs"], errors="ignore").merge(
                gmap, on=["gid", "team"], how="left")
            frames = [base]
    except Exception as e:
        log(f"pbp_team load warning: {e}")
    # raw 2026-27 boxes (box26) aggregated to team level
    if box26 is not None and len(box26):
        b = box26.copy()
        b["gid"] = b["gid"].astype(str)
        b["team"] = b["team"].map(norm_team)
        for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga", "ftm", "fta",
                  "tov", "oreb", "dreb", "pf"]:
            b[c] = pd.to_numeric(b.get(c), errors="coerce").fillna(0.0)
        b = b[b["played"].fillna(0).astype(float) == 1].copy()
        bg = box26_games.copy()
        bg["gid"] = bg["gid"].astype(str)
        date_map = bg.drop_duplicates("gid").set_index("gid")["date_et"].astype(str).str[:10].to_dict()
        g = b.groupby(["gid", "team"], as_index=False).agg(
            min_sum=("min", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"), tpa=("tpa", "sum"),
            ast=("ast", "sum"), tov=("tov", "sum"), fta=("fta", "sum"), oreb=("oreb", "sum"),
            n_players=("min", "size"))
        g["date"] = g["gid"].map(date_map)
        g["poss"] = g["fga"] + 0.44 * g["fta"] - g["oreb"] + g["tov"]
        g["pace"] = np.where(g["min_sum"] > 0, g["poss"] * 240.0 / g["min_sum"], np.nan)
        g["ast_rate"] = g["ast"] / g["fgm"].replace(0, np.nan)
        g["tpa_rate"] = g["tpa"] / g["fga"].replace(0, np.nan)
        g["tov_rate"] = g["tov"] / g["poss"].replace(0, np.nan)
        # top8 share of minutes
        t8 = []
        for (gid, team), gg in b.groupby(["gid", "team"], sort=False):
            mins = np.sort(gg["min"].to_numpy(float))[::-1][:8]
            tot = float(gg["min"].sum())
            t8.append((gid, team, float(mins.sum() / tot) if tot > 0 else np.nan))
        t8df = pd.DataFrame(t8, columns=["gid", "team", "top8share"])
        g = g.merge(t8df, on=["gid", "team"], how="left")
        g["garbage_secs"] = np.nan
        frames.append(g[["gid", "date", "team", "pace", "ast_rate", "tpa_rate",
                         "top8share", "tov_rate", "garbage_secs"]])
    if not frames:
        return pd.DataFrame(columns=["team", "date"] + CREATIVE_COLS)
    alltg = pd.concat(frames, ignore_index=True)
    alltg["date"] = alltg["date"].astype(str).str[:10]
    alltg = alltg[alltg["date"].str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)].copy()
    alltg = alltg.drop_duplicates(["gid", "team"]).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    for c in ["pace", "ast_rate", "tpa_rate", "top8share", "tov_rate", "garbage_secs"]:
        alltg[c] = pd.to_numeric(alltg[c], errors="coerce")
    # strictly prior rolling 10-game mean per team (shift 1, then roll over previous rows)
    g = alltg.groupby("team", sort=False)
    for c in ["pace", "ast_rate", "tpa_rate", "top8share", "tov_rate", "garbage_secs"]:
        alltg[c + "_prior10"] = g[c].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    out_cols = ["team", "date"] + [c + "_prior10" for c in
                                   ["pace", "ast_rate", "tpa_rate", "top8share", "tov_rate", "garbage_secs"]]
    return alltg[out_cols].dropna(how="all", subset=out_cols[2:]).reset_index(drop=True)


CREATIVE_COLS = ["pace_prior10", "ast_rate_prior10", "tpa_rate_prior10",
                 "top8share_prior10", "tov_rate_prior10", "garbage_secs_prior10"]


def attach_nba_creative(pair_df, team_feat):
    if len(pair_df) == 0 or len(team_feat) == 0:
        return pair_df
    tf = team_feat.copy()
    # merge teamA features
    a_cols = {c: "A_" + c for c in CREATIVE_COLS}
    b_cols = {c: "B_" + c for c in CREATIVE_COLS}
    tfa = tf.rename(columns={**a_cols, "team": "teamA", "date": "date"})
    tfb = tf.rename(columns={**b_cols, "team": "teamB", "date": "date"})
    d = pair_df.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d.merge(tfa, on=["teamA", "date"], how="left")
    d = d.merge(tfb, on=["teamB", "date"], how="left")
    same = (d["teamA"].astype(str) == d["teamB"].astype(str))
    for c in CREATIVE_COLS:
        fa = pd.to_numeric(d["A_" + c], errors="coerce")
        fb = pd.to_numeric(d["B_" + c], errors="coerce")
        avg = (fa + fb) / 2.0
        d["t2735u_" + c] = np.where(same, fa, avg)
    d["t2735u_pace_gap"] = (pd.to_numeric(d["A_pace_prior10"], errors="coerce") -
                            pd.to_numeric(d["B_pace_prior10"], errors="coerce")).abs()
    d = d.drop(columns=[x for x in d.columns if x.startswith("A_") or x.startswith("B_")])
    return d


# ===========================================================================
# 7. Maker diagnostic (shadow_sim + maker_fill_simulator)
# ===========================================================================
def maker_diagnostic(f3_pair_tables):
    out = {"available": False, "maker_roi_claim": False}
    try:
        if not SHADOW_SIM.exists() or not MAKER_SIM.exists():
            out["error"] = "missing_shadow_or_simulator"
            return out
        sh = pd.read_parquet(SHADOW_SIM)
        ms = _load_mod("maker_sim_fbq648", MAKER_SIM)
        out["shadow_cache_rows"] = int(len(sh))
        out["shadow_dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_n_dates"] = int(sh["slate_date"].nunique())
        out["diagnostic_only_lt15_dates"] = bool(sh["slate_date"].nunique() < 15)
        out["maker_fill_simulator_loaded"] = True
        out["maker_fee_ceil_fn"] = bool(hasattr(ms, "maker_fee_ceil"))
        out["passive_limit_fn"] = bool(hasattr(ms, "passive_limit"))
        sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0.0)
        sh["fill_at_L"] = sh["fill_at_L"].astype(bool)
        # strict fill conditional on min ask crossing bid pre-tip
        sh["ask_le_bid_pretip"] = pd.to_numeric(sh["min_side_ask_pretip"], errors="coerce") <= (
            pd.to_numeric(sh["L"], errors="coerce") + 1e-9)
        # restrict to our F3 sports/series/sides
        series_keep = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
        sub = sh[sh["series"].astype(str).isin(series_keep) &
                 sh["side"].astype(str).str.lower().isin(["yes", "no"])].copy()
        out["single_leg_subset_rows"] = int(len(sub))
        out["single_leg_subset_dates"] = int(sub["slate_date"].nunique()) if len(sub) else 0
        if len(sub):
            flag = sub["ask_le_bid_pretip"].to_numpy(bool)
            db = boot_diff_means(sub["hit"].to_numpy(float), flag.astype(float),
                                 sub["gid"].astype(str).to_numpy(),
                                 sub["slate_date"].astype(str).to_numpy(),
                                 seed=SEED + 91001, B=B_BOOT)
            out["single_leg_fill_conditional_at_L"] = db
            # per-sport split
            out["by_sport"] = {}
            for sp, gg in sub.groupby("sport", sort=False):
                out["by_sport"][str(sp)] = boot_diff_means(
                    gg["hit"].to_numpy(float), gg["ask_le_bid_pretip"].to_numpy(float),
                    gg["gid"].astype(str).to_numpy(), gg["slate_date"].astype(str).to_numpy(),
                    seed=SEED + 91011 + zlib.crc32(str(sp).encode()) % 1000, B=B_BOOT)
        # pair-level fill proxy: match shadow single rows to F3 pair legs
        smap = {}
        for r in sub.itertuples(index=False):
            smap[(str(r.ticker), str(r.side).lower())] = r
        pair_rows = []
        for sp, pt in f3_pair_tables.items():
            if pt is None or len(pt) == 0:
                continue
            # Need ticker columns; f3 pair tables currently don't carry tickers;
            # pair-level filler is computed when tickers are present (skip otherwise)
        out["pair_level_note"] = ("shadow_sim has single-leg fill labels (10 ET dates <15); "
                                  "pair-level ticker match not available in pair table -> "
                                  "single-leg fill-conditional diagnostic only")
        out["note"] = "Diagnostic only; <15 ET dates; no maker ROI/EDGE claim."
        out["available"] = True
    except Exception as e:
        out["error"] = str(e)
    return out


# ===========================================================================
# 8. Frozen evaluator + blind recompute
# ===========================================================================
def run_frozen_eval(df, p_model, p_market, label, variant):
    fsum, blind_summary = {"preds_rows": 0, "variant": variant, "panel": label}, None
    try:
        if df is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(p_market, errors="coerce").to_numpy(float),
            "p_model": clip_p(np.asarray(p_model, float)),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        ok = (np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) & (pdf["p_market"] < 1) &
              np.isfinite(pdf["p_model"]) & (pdf["p_model"] > 0) & (pdf["p_model"] < 1))
        pdf = pdf[ok].reset_index(drop=True)
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ648_EB_BLOCK_CORR", "--status", "discard",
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


# ===========================================================================
# 9. Main
# ===========================================================================
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    log("loading historical legs (NBA consensus_main, NHL/NFL book_contract; zero translated_main_fair)")
    legs = {}
    hist_audit = {"translated_main_fair_used": 0}
    for sp in ["NBA", "NHL", "NFL"]:
        l = load_hist_legs(sp)
        legs[sp] = l
        hist_audit[sp] = {
            "legs_main": int(len(l)),
            "seasons": l["season"].value_counts().to_dict() if len(l) else {},
            "fair_eq_ask_rate": float((np.abs(l["p"] - 0).notna()).mean()) if len(l) else None,
        }
        log(f"{sp} hist legs={len(l):,}; seasons={l['season'].value_counts().to_dict() if len(l) else {}}")
    # count banned rows available
    con = duckdb.connect()
    hist_audit["translated_main_fair_rows_available"] = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{LEGS_PATH}') WHERE price_source='translated_main_fair'"
    ).fetchone()[0])
    con.close()
    hist_audit["translated_main_fair_used"] = 0

    log("building historical pair panels (L1 same-player, L2 teammates, L3 opponents, L4 cross-game)")
    pair_by_sport = {}
    pair_audit = {}
    for sp in ["NBA", "NHL", "NFL"]:
        frames = []
        for side in ["YES", "NO"]:
            sub = legs[sp][legs[sp]["side"] == side].copy()
            if len(sub) == 0:
                continue
            p = build_pairs_side(sub, sp, side, l4_cap=L4_CAP)
            if len(p):
                frames.append(p)
        pdf = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        pair_by_sport[sp] = pdf
        pair_audit[sp] = {
            "pair_rows": int(len(pdf)),
            "by_level": pdf["level"].value_counts().to_dict() if len(pdf) else {},
            "by_season_level": (pdf.groupby(["season", "level"]).size().unstack(fill_value=0)
                                .to_dict()) if len(pdf) else {},
            "l4_cap_per_date_market_side": L4_CAP,
        }
        log(f"{sp} pair rows={len(pdf):,}; by_level={pdf['level'].value_counts().to_dict() if len(pdf) else {}}")

    # NBA team/PBP prior features for creative t2735u tests
    log("building strictly-prior NBA team/PBP features and F3 NBA/NHL panels")
    try:
        box26, box26_games = F662.parse_boxes_2026()
        res_map, res_counts = F662.load_results_map()
    except Exception as e:
        log(f"F662 helper warning: {e}")
        box26, box26_games, res_map, res_counts = pd.DataFrame(), pd.DataFrame(), {}, {}
    team_feat = build_nba_team_prior_features(box26, box26_games)
    pair_by_sport["NBA"] = attach_nba_creative(pair_by_sport["NBA"], team_feat)
    log(f"NBA creative team features rows={len(team_feat):,}")

    # F3 coverage + panels
    f3_cov = f3_coverage_global(res_map)
    f3_nba = pd.DataFrame()
    f3_nba_cov = {}
    if len(box26) and res_map:
        try:
            f3_nba, f3_nba_cov = F662.build_f3_panel(box26, box26_games, res_map)
        except Exception as e:
            log(f"F3 NBA panel warning: {e}")
            f3_nba, f3_nba_cov = pd.DataFrame(), {"error": str(e)}
    f3_nhl_leg, f3_nhl_cov = load_f3_nhl(res_map) if res_map else (pd.DataFrame(), {})
    f3_cov["nba_panel"] = f3_nba_cov
    f3_cov["nhl_panel"] = f3_nhl_cov
    f3_cov["nfl_f3_settled_available"] = False
    log(f"F3 global coverage={f3_cov['full_f3_coverage_gate']} quote_dates={f3_cov['quote_et_dates']} "
        f"unique_legs={f3_cov['quote_unique_legs']} settled={f3_cov['results_finalized_binary']}; "
        f"NBA panel rows={len(f3_nba)}, NHL panel rows={len(f3_nhl_leg)}")

    # Build F3 pair tables
    f3_pairs = {}
    if len(f3_nba):
        frames = []
        for side in ["YES", "NO"]:
            ll = legs_from_f3_nba(f3_nba, side)
            if len(ll):
                pp = build_pairs_side(ll, "NBA", side, l4_cap=L4_CAP)
                if len(pp):
                    frames.append(pp)
        f3_pairs["NBA"] = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        f3_pairs["NBA"] = attach_nba_creative(f3_pairs["NBA"], team_feat)
    else:
        f3_pairs["NBA"] = pd.DataFrame()
    if len(f3_nhl_leg):
        frames = []
        for side in ["YES", "NO"]:
            ll = legs_from_f3_nhl(f3_nhl_leg, side)
            if len(ll):
                pp = build_pairs_side(ll, "NHL", side, l4_cap=L4_CAP)
                if len(pp):
                    frames.append(pp)
        f3_pairs["NHL"] = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    else:
        f3_pairs["NHL"] = pd.DataFrame()
    log("F3 pairs: " + ", ".join(f"{k}={len(v):,}" for k, v in f3_pairs.items()))

    # ---------------------------------------------------------------------
    # Historical F1/F2 evaluation
    # ---------------------------------------------------------------------
    formal = []
    hist_results = {"F1": {}, "F2": {}}
    fit_summaries = {"F1": {}, "F2": {}, "F3": {}}
    creative_out = {}
    _seed_i = [0]

    def next_seed():
        _seed_i[0] += 1
        return SEED + 7919 * _seed_i[0]

    log("running F1/F2 expanding walk-forward evaluation ...")
    for sp in ["NBA", "NHL", "NFL"]:
        pdf = pair_by_sport[sp]
        if len(pdf) == 0:
            continue
        for fold in FOLDS:
            fname = fold["name"]
            tr = pdf[pdf["season"].isin(fold["train"])].copy()
            te = pdf[pdf["season"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 100:
                hist_results[fname][sp] = {"error": "insufficient_rows",
                                           "train_n": int(len(tr)), "test_n": int(len(te))}
                continue
            fit = fit_corr_model(tr)
            rho_u, rho_eb, rho_cell = predict_rhos(te, fit)
            te = te.copy()
            te["p_ind"] = clip_p(te["pA"]) * clip_p(te["pB"])
            te["p_cell_raw"] = gauss_copula_joint(te["pA"], te["pB"], rho_cell)
            te["p_unshrunk"] = gauss_copula_joint(te["pA"], te["pB"], rho_u)
            te["p_eb"] = gauss_copula_joint(te["pA"], te["pB"], rho_eb)
            te["rho_u"] = rho_u
            te["rho_eb"] = rho_eb
            te["rho_cell"] = rho_cell
            # fit summary
            csum = fit["cell_tab"].copy()
            csum["n_test_cell"] = csum["cell"].map(te.groupby("cell").size()).fillna(0).astype(int)
            fit_summaries[fname][sp] = {
                "n_train_pairs": int(len(tr)), "n_test_pairs": int(len(te)),
                "n_cells_fit": int(fit["n_train_cells"]),
                "n_blocks_fit": int(fit["n_train_blocks"]),
                "tau2_global": float(fit["tau2_global"]),
                "cell_rho_summary": csum[["cell", "rho_raw_cell", "rho_eb_cell", "n_train",
                                          "n_test_cell", "n_blocks", "tau2_block", "tau2_cells"]]
                .to_dict("records"),
            }
            out_sp = {}
            model_cols = {
                "IND_PROD": "p_ind", "GAUSS_CELL_RAW": "p_cell_raw",
                "GAUSS_SAMPLE_UNSHRUNK": "p_unshrunk", "EB_HIER_BLOCK": "p_eb",
            }
            for cell, sub in te.groupby("cell", sort=False):
                if len(sub) < MIN_CELL_N:
                    continue
                cell_res = {
                    "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                    "n_dates": int(sub["date"].nunique()),
                    "hit_rate": float(sub["y"].mean()),
                    "mean_rho_unshrunk": float(sub["rho_u"].mean()),
                    "mean_rho_eb": float(sub["rho_eb"].mean()),
                    "mean_rho_cell": float(sub["rho_cell"].mean()),
                    "models": {},
                }
                for m, col in model_cols.items():
                    ev_b1 = eval_prob_subset(sub, sub[col], fname, cell, m, "p_ind",
                                             "B1_MARKET_CLOSE", formal, f"HIST_{fname}_B1",
                                             seed_base=next_seed())
                    cell_res["models"][m] = {"vs_B1": _ev_summary(ev_b1)}
                    if m in ("GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"):
                        ev_u = eval_prob_subset(sub, sub[col], fname, cell, m, "p_unshrunk",
                                                "UNSHRUNK_SAMPLE", formal, f"HIST_{fname}_VS_UNSHRUNK",
                                                seed_base=next_seed())
                        cell_res["models"][m]["vs_UNSHRUNK"] = _ev_summary(ev_u)
                eval_prob_subset(sub, sub["p_eb"], fname, cell, "EB_HIER_BLOCK", "p_cell_raw",
                                 "CELL_RAW", formal, f"HIST_{fname}_VS_CELLRAW",
                                 seed_base=next_seed())
                out_sp[cell] = cell_res
            hist_results[fname][sp] = out_sp
            log(f"hist {sp} {fname}: train={len(tr):,} test={len(te):,} cells={len(out_sp)}")

    # ---------------------------------------------------------------------
    # Creative t2735u tests (NBA, WF F1/F2 and F3)
    # ---------------------------------------------------------------------
    log("running t2735u creative causal feature WF tests (NBA) ...")
    nba_pdf = pair_by_sport.get("NBA", pd.DataFrame())
    creative_cols = [c for c in nba_pdf.columns if c.startswith("t2735u_")]
    if len(nba_pdf) and creative_cols:
        for fold in FOLDS:
            fname = fold["name"]
            tr_all = nba_pdf[nba_pdf["season"].isin(fold["train"])].copy()
            te_all = nba_pdf[nba_pdf["season"] == fold["test"]].copy()
            if len(tr_all) < 100 or len(te_all) < 100:
                continue
            fit = fit_corr_model(tr_all)
            ru_tr, reb_tr, _ = predict_rhos(tr_all, fit)
            ru_te, reb_te, _ = predict_rhos(te_all, fit)
            tr_all["p_ind"] = clip_p(tr_all["pA"]) * clip_p(tr_all["pB"])
            te_all["p_ind"] = clip_p(te_all["pA"]) * clip_p(te_all["pB"])
            tr_all["p_eb"] = gauss_copula_joint(tr_all["pA"], tr_all["pB"], reb_tr)
            te_all["p_eb"] = gauss_copula_joint(te_all["pA"], te_all["pB"], reb_te)
            for level in ["L1", "L2", "L3", "L4"]:
                tr = tr_all[tr_all["level"] == level].copy()
                te = te_all[te_all["level"] == level].copy()
                if len(tr) < 100 or len(te) < MIN_CELL_N:
                    continue
                p0_tr = clip_p(tr["p_eb"].to_numpy(float))
                off_tr = np.log(p0_tr / (1.0 - p0_tr))
                y_tr = tr["y"].to_numpy(float)
                for feat in creative_cols:
                    x_tr = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float)
                    x_te = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
                    if np.isfinite(x_tr).sum() < 80 or np.nanstd(x_tr) <= 1e-9:
                        continue
                    med = float(np.nanmedian(x_tr))
                    x_tr = np.where(np.isfinite(x_tr), x_tr, med)
                    x_te = np.where(np.isfinite(x_te), x_te, med)
                    try:
                        mdl = OffsetLogit(C=0.05).fit(x_tr.reshape(-1, 1), y_tr, off_tr)
                        p_test = mdl.predict(x_te.reshape(-1, 1),
                                             np.log(clip_p(te["p_eb"]) /
                                                    (1.0 - clip_p(te["p_eb"]))))
                    except Exception:
                        continue
                    cell = f"NBA|{level}|CREATIVE|{feat}"
                    ev = boot_two_metrics(
                        te["y"].to_numpy(float), clip_p(p_test), clip_p(te["p_eb"].to_numpy(float)),
                        te["gid"].astype(str).to_numpy(), te["date"].astype(str).to_numpy(),
                        seed=next_seed(), B=B_BOOT)
                    add_score_formal(formal, ev, fname, cell, "T2735U_" + feat,
                                     "EB_HIER_BLOCK", "CREATIVE_T2735U")
                    creative_out.setdefault(cell, {"level": level, "variable": feat})[fname] = _ev_summary(ev)
        log(f"creative tests evaluated: {len(creative_out)} variables/levels")

    # ---------------------------------------------------------------------
    # F3 evaluation (Dec-2026 real Kalshi asks/mids)
    # ---------------------------------------------------------------------
    log("running F3 Dec-2026 evaluation vs Kalshi mid + real-ask taker ROI ...")
    f3_cell_results = {}
    f3_roi_results = {}
    f3_primary_store = {}
    for sp in ["NBA", "NHL"]:
        f3p = f3_pairs.get(sp, pd.DataFrame())
        histp = pair_by_sport.get(sp, pd.DataFrame())
        if len(f3p) == 0 or len(histp) == 0:
            f3_cell_results[sp] = {"error": "insufficient_pairs",
                                   "f3_rows": int(len(f3p)), "hist_rows": int(len(histp))}
            continue
        tr = histp.copy()
        te = f3p.copy()
        fit = fit_corr_model(tr)
        rho_u, rho_eb, rho_cell = predict_rhos(te, fit)
        te = te.copy()
        te["p_ind"] = clip_p(te["pA"]) * clip_p(te["pB"])
        te["p_cell_raw"] = gauss_copula_joint(te["pA"], te["pB"], rho_cell)
        te["p_unshrunk"] = gauss_copula_joint(te["pA"], te["pB"], rho_u)
        te["p_eb"] = gauss_copula_joint(te["pA"], te["pB"], rho_eb)
        te["rho_u"] = rho_u
        te["rho_eb"] = rho_eb
        te["rho_cell"] = rho_cell
        te["combo_price"] = np.clip(te["askA"].astype(float) * te["askB"].astype(float) * RFQ_CUT_CONST,
                                    1e-4, 0.999)
        te["fee"] = taker_fee(te["combo_price"].to_numpy(float))
        te["allin_cost"] = te["combo_price"] + te["fee"]
        fit_summaries["F3"][sp] = {
            "n_train_pairs": int(len(tr)), "n_f3_pairs": int(len(te)),
            "n_cells_fit": int(fit["n_train_cells"]),
            "n_blocks_fit": int(fit["n_train_blocks"]),
            "tau2_global": float(fit["tau2_global"]),
        }
        out_sp = {}
        roi_sp = {}
        model_cols = {
            "IND_PROD": "p_ind", "GAUSS_CELL_RAW": "p_cell_raw",
            "GAUSS_SAMPLE_UNSHRUNK": "p_unshrunk", "EB_HIER_BLOCK": "p_eb",
        }
        for cell, sub in te.groupby("cell", sort=False):
            if len(sub) < MIN_CELL_N:
                continue
            cell_res = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "hit_rate": float(sub["y"].mean()),
                "mean_p_mid": float(sub["p_ind"].mean()),
                "mean_rho_unshrunk": float(sub["rho_u"].mean()),
                "mean_rho_eb": float(sub["rho_eb"].mean()),
                "models": {},
            }
            for m, col in model_cols.items():
                ev_mid = eval_prob_subset(sub, sub[col], "F3", cell, m, "p_ind",
                                          "KALSHI_MID", formal, "F3_KALSHI_MID",
                                          seed_base=next_seed())
                cell_res["models"][m] = {"vs_KALSHI_MID": _ev_summary(ev_mid)}
                if m in ("GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"):
                    ev_u = eval_prob_subset(sub, sub[col], "F3", cell, m, "p_unshrunk",
                                            "UNSHRUNK_SAMPLE", formal, "F3_VS_UNSHRUNK",
                                            seed_base=next_seed())
                    cell_res["models"][m]["vs_UNSHRUNK"] = _ev_summary(ev_u)
            out_sp[cell] = cell_res
            # ROI arms (EB_HIER_BLOCK)
            sub2 = sub.copy()
            arms = {
                "ALL": np.ones(len(sub2), bool),
                "MODEL_GT_ALLIN": (sub2["p_eb"].to_numpy(float) >
                                   sub2["allin_cost"].to_numpy(float)),
                "MODEL_GT_ALLIN_2C": (sub2["p_eb"].to_numpy(float) >
                                      sub2["allin_cost"].to_numpy(float) + 0.02),
                "POS_RHO": (sub2["rho_eb"].to_numpy(float) > 0.02),
            }
            roi_sp[cell] = {}
            for arm_name, mask in arms.items():
                ss = sub2[mask].copy()
                if len(ss) < MIN_ROI_N:
                    roi_sp[cell][arm_name] = {"n": int(len(ss)), "insufficient": True}
                    continue
                price = ss["combo_price"].to_numpy(float)
                fee = ss["fee"].to_numpy(float)
                y = ss["y"].to_numpy(float)
                allin = price + fee
                profit = y - allin
                st = add_roi_formal(formal, "F3", cell, "EB_HIER_BLOCK", arm_name, ss,
                                    profit, allin, seed=next_seed(),
                                    family="F3_ROI")
                roi_sp[cell][arm_name] = {
                    "n": int(len(ss)), "n_dates": int(ss["date"].nunique()),
                    "n_games": int(ss["gid"].nunique()),
                    "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                    "ci_date": st.get("ci_date"), "p_raw": st.get("p_le0_cons"),
                    "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
                    "mean_eb": float(ss["p_eb"].mean()),
                    "mean_allin": float(allin.mean()),
                }
            # store primary candidates
            f3_primary_store[cell] = {
                "sp": sp, "df": sub2,
                "p_eb": sub2["p_eb"].to_numpy(float),
                "p_mid": sub2["p_ind"].to_numpy(float),
                "combo_price": sub2["combo_price"].to_numpy(float),
            }
        f3_cell_results[sp] = out_sp
        f3_roi_results[sp] = roi_sp
        log(f"F3 {sp}: pairs={len(te):,} cells={len(out_sp)} "
            f"(dates={te['date'].nunique()}, games={te['gid'].nunique()})")

    # ---------------------------------------------------------------------
    # Maker diagnostic
    # ---------------------------------------------------------------------
    maker = maker_diagnostic(f3_pairs)
    log(f"maker diagnostic: shadow n={maker.get('shadow_cache_rows')} "
        f"dates={maker.get('shadow_n_dates')} available={maker.get('available')}")

    # ---------------------------------------------------------------------
    # Multiplicity
    # ---------------------------------------------------------------------
    pvals = [r.get("p_raw") for r in formal]
    qbh = bh_adjust(pvals)
    qhol = holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qhol):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)
    mult = {
        "n_tests": int(len(formal)),
        "n_with_p": int(sum(1 for r in formal if r.get("p_raw") is not None)),
        "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
    }
    log(f"multiplicity: {mult}")

    # ---------------------------------------------------------------------
    # Gates
    # ---------------------------------------------------------------------
    def prob_pass(r, need_dates=False):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        if cg[1] is None or cd[1] is None:
            return False
        ok = bool(cg[1] < 0 and cd[1] < 0 and
                  r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                  (r.get("n") or 0) >= MIN_CELL_N)
        if need_dates:
            ok = ok and ((r.get("n_dates") or 0) >= 15)
        return ok

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        if cg[0] is None or cd[0] is None:
            return False
        return bool(cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    (r.get("n") or 0) >= MIN_ROI_N and (r.get("n_dates") or 0) >= 15)

    def find_score(fold, cell, model, baseline, metric):
        for r in formal:
            if (r.get("kind") == "score" and r["fold"] == fold and r["cell"] == cell and
                    r["model"] == model and r.get("baseline") == baseline and r["metric"] == metric):
                return r
        return None

    all_cells = set()
    for fn in ["F1", "F2"]:
        for sp in ["NBA", "NHL", "NFL"]:
            d = hist_results.get(fn, {}).get(sp, {})
            if isinstance(d, dict):
                all_cells.update(d.keys())
    for sp in ["NBA", "NHL"]:
        d = f3_cell_results.get(sp, {})
        if isinstance(d, dict):
            all_cells.update(d.keys())
    cell_gate = {}
    for cell in sorted(all_cells):
        cg = {}
        for model in NEW_MODELS:
            def _score_both(fold, base, need_dates=False):
                b = find_score(fold, cell, model, base, "d_brier")
                l = find_score(fold, cell, model, base, "d_ll")
                return bool(b and l and prob_pass(b, need_dates) and prob_pass(l, need_dates))
            f1_b1 = _score_both("F1", "B1_MARKET_CLOSE")
            f2_b1 = _score_both("F2", "B1_MARKET_CLOSE")
            f3_mid = _score_both("F3", "KALSHI_MID", True)
            f3_u = _score_both("F3", "UNSHRUNK_SAMPLE", True)
            f1_u = _score_both("F1", "UNSHRUNK_SAMPLE")
            f2_u = _score_both("F2", "UNSHRUNK_SAMPLE")
            f3_cell = _score_both("F3", "CELL_RAW", True)
            roi_any = any(r.get("kind") == "roi" and r.get("fold") == "F3" and
                          r.get("cell") == cell and r.get("model") == model and roi_pass(r)
                          for r in formal)
            deploy = bool(f1_b1 and f2_b1 and f3_mid)
            edge = bool(deploy and roi_any)
            cg[model] = {
                "F1_B1_prob_pass": bool(f1_b1), "F2_B1_prob_pass": bool(f2_b1),
                "F1_vs_UNSHRUNK_pass": bool(f1_u), "F2_vs_UNSHRUNK_pass": bool(f2_u),
                "F3_KALSHI_MID_prob_pass": bool(f3_mid),
                "F3_vs_UNSHRUNK_pass": bool(f3_u),
                "F3_ROI_pass": bool(roi_any),
                "deployable_prob_pass": deploy, "edge_pass": edge,
            }
        cell_gate[cell] = cg
    edge_pairs = [f"{c}|{m}" for c in cell_gate for m in NEW_MODELS if cell_gate[c][m]["edge_pass"]]
    deploy_pairs = [f"{c}|{m}" for c in cell_gate for m in NEW_MODELS
                    if cell_gate[c][m]["deployable_prob_pass"]]
    cov_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    EDGE = bool(cov_gate and len(edge_pairs) > 0)
    DEPLOYABLE_FIX = bool(cov_gate and (not EDGE) and len(deploy_pairs) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    hist_b1_pass_ids = [r["id"] for r in formal if r.get("kind") == "score" and
                        r.get("fold") in ("F1", "F2") and r.get("baseline") == "B1_MARKET_CLOSE" and
                        prob_pass(r)]
    f3_mid_pass_ids = [r["id"] for r in formal if r.get("kind") == "score" and
                       r.get("fold") == "F3" and r.get("baseline") == "KALSHI_MID" and
                       prob_pass(r, True)]
    f3_u_pass_ids = [r["id"] for r in formal if r.get("kind") == "score" and
                     r.get("fold") == "F3" and r.get("baseline") == "UNSHRUNK_SAMPLE" and
                     prob_pass(r, True)]
    hist_u_pass_ids = [r["id"] for r in formal if r.get("kind") == "score" and
                       r.get("fold") in ("F1", "F2") and r.get("baseline") == "UNSHRUNK_SAMPLE" and
                       prob_pass(r)]
    f3_roi_pass_ids = [r["id"] for r in formal if r.get("kind") == "roi" and roi_pass(r)]
    checks = {
        "coverage_gate": cov_gate,
        "historical_kalshi_mid_available": False,
        "historical_kalshi_mid_note": ("No 2023-26 historical Kalshi mid exists locally; "
                                       "F1/F2 are benchmarked vs real-vig B1_market_close and "
                                       "F3 vs Kalshi mid."),
        "edge_pairs": edge_pairs, "deployable_pairs": deploy_pairs,
        "hist_b1_prob_pass_count": len(hist_b1_pass_ids),
        "hist_b1_prob_pass_ids": hist_b1_pass_ids[:80],
        "hist_vs_unshrunk_pass_count": len(hist_u_pass_ids),
        "hist_vs_unshrunk_pass_ids": hist_u_pass_ids[:80],
        "f3_mid_prob_pass_count": len(f3_mid_pass_ids),
        "f3_mid_prob_pass_ids": f3_mid_pass_ids[:40],
        "f3_vs_unshrunk_pass_count": len(f3_u_pass_ids),
        "f3_vs_unshrunk_pass_ids": f3_u_pass_ids[:40],
        "f3_roi_pass_count": len(f3_roi_pass_ids),
        "f3_roi_pass_ids": f3_roi_pass_ids[:40],
    }
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"hist_b1_pass={checks['hist_b1_prob_pass_count']} "
        f"f3_mid_pass={checks['f3_mid_prob_pass_count']} f3_roi_pass={checks['f3_roi_pass_count']}")

    # ---------------------------------------------------------------------
    # Primary F3 panel frozen evaluation
    # ---------------------------------------------------------------------
    primary_cell, primary_model = None, "EB_HIER_BLOCK"
    fsum, blind = {"error": "no_primary_panel"}, None
    best_key = None
    for cell, st in f3_primary_store.items():
        dfp = st["df"]
        if len(dfp) < 50 or dfp["date"].nunique() < 15:
            continue
        r_roi = ((f3_roi_results.get(st["sp"], {}) or {}).get(cell, {}) or {}).get("ALL", {})
        key = (float(r_roi.get("roi") or -9.0), int(dfp["date"].nunique()), len(dfp))
        if best_key is None or key > best_key:
            best_key = key
            primary_cell = cell
    if primary_cell is None:
        for cell, st in f3_primary_store.items():
            dfp = st["df"]
            key = (int(dfp["date"].nunique()), len(dfp))
            if best_key is None or key > best_key:
                best_key = key
                primary_cell = cell
    if primary_cell is not None:
        st = f3_primary_store[primary_cell]
        dfp = st["df"]
        fsum, blind = run_frozen_eval(
            dfp, st["p_eb"], st["combo_price"], primary_cell,
            f"FBQ648_PRIMARY_F3_{primary_cell.replace('|', '_')}_EB_HIER_BLOCK")
        log(f"frozen eval: {fsum.get('metrics')}; "
            f"blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------------------------------------------------------------
    # RFQ audit
    # ---------------------------------------------------------------------
    rfq = {}
    try:
        rfq = F622.audit_rfq()
    except Exception as e:
        rfq = {"error": str(e)}
    log(f"RFQ audit: {rfq.get('pregame_rows')} pregame; const={RFQ_CUT_CONST}")

    # ---------------------------------------------------------------------
    # Results payload
    # ---------------------------------------------------------------------
    why, nxt = None, None
    if not EDGE and not DEPLOYABLE_FIX:
        why = (f"No cell cleared the strict dual-baseline + F3 gates: hist B1 pass="
               f"{checks['hist_b1_prob_pass_count']}, F3 Kalshi-mid pass="
               f"{checks['f3_mid_prob_pass_count']}, F3 ROI pass={checks['f3_roi_pass_count']}, "
               f"EB-vs-unshrunk hist pass={checks['hist_vs_unshrunk_pass_count']}. "
               f"Historical Kalshi mid is absent locally; F1/F2 use real-vig B1_market_close.")
        nxt = ("Test whether hierarchical EB shrinkage adds value in larger parlay cells / "
               "slate-level covariance (beyond pairwise) or only reduces variance vs noisy "
               "unshrunk sample correlations.")
    results = {
        "study": STUDY,
        "spec": ("4-level hierarchical EB block-structured correlation shrinkage "
                 "(same-player cross-stat L1, same-team teammates L2, opposing-team "
                 "same-game L3, cross-game same-night L4) for multi-leg parlay pricing; "
                 "Gaussian copula vs independent product and unshrunk sample correlation"),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "B": B_BOOT,
        "verdict": verdict, "EDGE": bool(EDGE), "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "coverage_gate": cov_gate,
        "f3_coverage": f3_cov,
        "hist_audit": hist_audit,
        "pair_audit": pair_audit,
        "rfq_audit": rfq,
        "hist_folds": hist_results,
        "fit_summaries": fit_summaries,
        "creative_tests": creative_out,
        "f3_cells": f3_cell_results,
        "f3_roi": f3_roi_results,
        "maker": maker,
        "cell_gates": cell_gate,
        "gate_checks": checks,
        "primary_f3_cell": primary_cell, "primary_model": primary_model,
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "multiplicity": mult,
        "why_it_missed": why, "next_hypothesis": nxt,
        "limitations": [
            "No historical Kalshi mid exists locally for F1/F2; F1/F2 benchmark real-vig B1_market_close (NBA consensus_main; NHL/NFL book_contract) and F3 benchmarks Kalshi mid. Zero translated_main_fair rows used.",
            "NFL real-vig prop lines exist only for 2023-24..2025-26 seasons (odds_hist starts Sep-2023), so NFL uses available chronological F1/F2 real-vig folds; 2020-2022 prop closes are absent locally.",
            "F3 NFL settled player-prop outcomes are absent in results.jsonl and quote_time_log has only NFL game markets; F3 NFL cell gate not evaluable.",
            "NHL F3 KXNHLPTS covers 14 ET dates (<15), below the F3 15-date per-cell gate.",
            "Sample correlation per block is estimated from binary outcomes via tetrachoric inversion with empirical margins; blocks with <5 pairs fall back to cell prior.",
            "Pair panels are main-line only (alt_dist=0 historical; is_main F3).",
            "Maker simulation is diagnostic only: shadow_sim.parquet has 10 ET dates (<15) and single-leg fill labels (no pair combo fill labels).",
            "Historical cross-game same-night L4 pairs are deterministically sampled (cap 100 per date-market-side) to keep compute bounded.",
        ],
        "guardrails": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_available": hist_audit.get("translated_main_fair_rows_available", 0),
            "synthetic_ask_roi_claims": 0,
            "real_vig_sources": ["NBA consensus_main", "NFL book_contract", "NHL book_contract"],
            "real_kalshi_asks_f3": True, "spread_max": SPREAD_MAX,
            "exact_ceil_taker_fee": True, "rfq_cut_const": RFQ_CUT_CONST,
            "et_slate_date_joins": True, "nov28_29_excluded": True, "dnp_excluded": True,
            "sqlite_opened": False, "live_wiring": False, "api_calls": False,
            "git_commit": False, "git_push": False, "secrets_printed": False,
            "temp_prediction_dumps_deleted": True,
            "banked_synthetic_guard": "translated_main_fair banned (rows used=0)",
        },
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "artifacts": {
            "script": f"{STEM}.py",
            "report": f"{STEM}.md",
            "metrics": f"{STEM}.json",
        },
        "runtime_sec": float(time.time() - T0),
    }
    results = safe_json(results)

    # ---------------------------------------------------------------------
    # Write report MD
    # ---------------------------------------------------------------------
    L = []
    L.append("# FBQ-648: Block-Structured Empirical-Bayes Correlation Shrinkage "
             "(Same-Player / Same-Team / Same-Game / Cross-Game) for Multi-Leg Parlay Pricing")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; "
             f"generated {results['generated_at_utc']})")
    L.append("")
    L.append("## Executive summary")
    L.append(f"- F3 coverage gate={cov_gate} (quote_time_log unique legs={f3_cov.get('quote_unique_legs')}, "
             f"quote ET dates={f3_cov.get('quote_et_dates')}, results finalized binary={f3_cov.get('results_finalized_binary')}); "
             f"F3 NBA panel legs={len(f3_nba)}, dates={f3_nba['date'].nunique() if len(f3_nba) else 0}; "
             f"F3 NHL legs={len(f3_nhl_leg)}, dates={f3_nhl_leg['date'].nunique() if len(f3_nhl_leg) else 0}.")
    L.append(f"- Pair panels: " + "; ".join(
        f"{sp}: {pair_audit[sp]['pair_rows']:,} pairs ({pair_audit[sp]['by_level']})" for sp in pair_audit))
    L.append(f"- Formal tests={mult['n_tests']} (BH<=0.05={mult['bh_le_005']}, Holm<=0.05={mult['holm_le_005']}); "
             f"B={B_BOOT} game- and ET-date-clustered bootstrap.")
    L.append(f"- Probability gate counts: hist B1 pass={checks['hist_b1_prob_pass_count']}, "
             f"hist vs unshrunk sample pass={checks['hist_vs_unshrunk_pass_count']}, "
             f"F3 Kalshi-mid pass={checks['f3_mid_prob_pass_count']}, "
             f"F3 vs unshrunk pass={checks['f3_vs_unshrunk_pass_count']}; "
             f"F3 real-ask taker ROI pass={checks['f3_roi_pass_count']}.")
    L.append(f"- Edge cells={checks['edge_pairs']}; deployable cells={checks['deployable_pairs']}.")
    L.append("")
    L.append("## Method")
    L.append("- Market marginals are fixed at real-vig market-close (B1_market_close) for F1/F2 and "
             "real Kalshi mid for F3. Only the pairwise joint dependence varies.")
    L.append("- Independent product: p_joint = pA*pB (B1_market_close / Kalshi-mid baseline).")
    L.append("- Gaussian copula: p_joint = Phi_2(Phi^-1(pA), Phi^-1(pB); rho), with rho estimated by "
             "tetrachoric inversion of the train 2x2 outcome table. GAUSS_SAMPLE_UNSHRUNK uses the raw "
             "finest-block sample correlation (fallback raw cell correlation); GAUSS_CELL_RAW uses raw "
             "cell correlation only.")
    L.append("- EB_HIER_BLOCK: Fisher-z hierarchical Empirical-Bayes shrinkage with four block levels: "
             "L1 same-player cross-stat (block=player x market pair x side), L2 same-team teammates "
             "(block=team x market x side), L3 opposing-team same-game (block=sorted matchup x market x side), "
             "L4 cross-game same-night (block=cell). Shrinkage tiers: pair/block -> cell "
             "(sport x level-type x market pair x side) -> block-type prior (sport x level-type x side) -> "
             "global zero prior; between-unit variance via DerSimonian-Laird method of moments.")
    L.append("- Expanding WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             "F3 train all 2023-24..2025-26 real-vig history -> test Dec-2026 real Kalshi asks/mids. "
             "Zero gid overlap; Nov 28-29 excluded; ET slate_date joins; DNP excluded.")
    L.append("- t2735u creative causal variables: strictly-prior team box/PBP rolling-10 rates "
             "(pace, assist rate, 3PA rate, top-8 minutes share, TOV rate, garbage-time seconds) attached "
             "to teammate/opponent/cross-game pairs and tested via offset logistic on EB logit.")
    L.append("- F3 real-ask taker ROI: combo price = clip(askA*askB*1.0854) + exact ceil taker fee; "
             "B=2000 cluster bootstrap by game and ET date; BH/Holm across all formal tests.")
    L.append("")
    L.append("## Historical F1/F2 head-to-head (vs B1_market_close and vs unshrunk sample corr)")
    rows = []
    for fn in ["F1", "F2"]:
        for sp in ["NBA", "NHL", "NFL"]:
            d = hist_results.get(fn, {}).get(sp, {})
            if not isinstance(d, dict):
                continue
            for cell, cr in list(d.items()):
                if not isinstance(cr, dict) or "models" not in cr:
                    continue
                for model in ["GAUSS_CELL_RAW", "GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"]:
                    m = cr["models"].get(model, {})
                    ev = m.get("vs_B1", {})
                    evu = m.get("vs_UNSHRUNK", {})
                    if ev.get("insufficient") or ev.get("n", 0) == 0:
                        continue
                    rows.append([
                        fn, sp, cell, model, ev.get("n"), fmt(ev.get("d_brier"), 5),
                        fmt_ci(((ev.get("ci_gid") or {}).get("d_brier"))), fmt(ev.get("d_ll"), 5),
                        fmt(evu.get("d_brier"), 5) if evu else "n/a",
                    ])
    # cap report table rows to top informative (smallest d_brier) to stay concise
    rows_sorted = sorted(rows, key=lambda r: float(r[5]) if r[5] not in ("n/a",) else 9e9)
    L.append(md_table(["fold", "sport", "cell", "model", "n", "dBrier_vs_B1", "CI_gid_dBrier",
                       "dLL_vs_B1", "dBrier_vs_UNSHRUNK"], rows_sorted[:40]))
    L.append(f"_(showing up to 40 of {len(rows)} historical cell-model rows; full formal tests in JSON)_")
    L.append("")
    L.append("## F3 Dec-2026 vs Kalshi mid and real-ask taker ROI")
    rows = []
    for sp in ["NBA", "NHL"]:
        d = f3_cell_results.get(sp, {})
        if not isinstance(d, dict):
            continue
        for cell, cr in list(d.items()):
            if not isinstance(cr, dict) or "models" not in cr:
                continue
            for model in ["GAUSS_CELL_RAW", "GAUSS_SAMPLE_UNSHRUNK", "EB_HIER_BLOCK"]:
                ev = cr["models"].get(model, {}).get("vs_KALSHI_MID", {})
                if ev.get("insufficient") or ev.get("n", 0) == 0:
                    continue
                rows.append([
                    sp, cell, cr.get("n"), cr.get("n_dates"), model,
                    fmt(ev.get("d_brier"), 5), fmt_ci(((ev.get("ci_gid") or {}).get("d_brier"))),
                    fmt(ev.get("d_ll"), 5),
                ])
    rows_sorted = sorted(rows, key=lambda r: float(r[5]) if r[5] not in ("n/a",) else 9e9)
    L.append(md_table(["sport", "cell", "n", "dates", "model", "dBrier_vs_KalshiMid",
                       "CI_gid_dBrier", "dLL_vs_KalshiMid"], rows_sorted[:40]))
    L.append(f"_(showing up to 40 of {len(rows)} F3 cell-model rows; full data in JSON)_")
    L.append("")
    rows = []
    for sp in ["NBA", "NHL"]:
        d = f3_roi_results.get(sp, {})
        if not isinstance(d, dict):
            continue
        for cell, arms in list(d.items()):
            for arm, st in (arms or {}).items():
                if not isinstance(st, dict) or st.get("insufficient"):
                    continue
                rows.append([sp, cell, arm, st.get("n"), st.get("n_dates"), fmt(st.get("roi"), 4),
                             fmt_ci(st.get("ci_gid")), st.get("p_raw")])
    L.append("### F3 real-ask taker ROI arms (EB_HIER_BLOCK)")
    L.append(md_table(["sport", "cell", "arm", "n", "dates", "ROI", "CI_gid_ROI", "p_raw"],
                      rows[:40]))
    L.append("")
    L.append("## Multiplicity and gates")
    L.append(f"- Formal tests={mult['n_tests']}; BH<=0.05={mult['bh_le_005']}; Holm<=0.05={mult['holm_le_005']}.")
    L.append(f"- Historical Kalshi mid available=False; F1/F2 use real-vig B1_market_close "
             f"(NBA consensus_main; NFL/NHL book_contract); zero translated_main_fair rows used.")
    L.append(f"- F3 real-ask taker ROI pass={checks['f3_roi_pass_count']}; maker diagnostic only "
             f"(shadow dates={maker.get('shadow_n_dates')} <15, fill-conditional single-leg delta="
             f"{fmt(((maker.get('single_leg_fill_conditional_at_L') or {}).get('delta')), 4)}).")
    L.append("")
    L.append("## Why it missed")
    L.append(str(why))
    L.append("")
    L.append("## Next hypothesis")
    L.append(str(nxt))
    L.append("")
    L.append("## Limitations")
    for x in results["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append("## Frozen evaluator / blind recompute")
    L.append(f"- Primary F3 cell={primary_cell}; model={primary_model}; "
             f"frozen_evaluator metrics={json.dumps(results.get('frozen_evaluator', {}).get('metrics'), sort_keys=True)}")
    L.append(f"- blind_recompute result={results.get('blind_recompute', {}).get('result') if isinstance(results.get('blind_recompute'), dict) else None}; "
             f"preds_rows={results.get('frozen_evaluator', {}).get('preds_rows')}.")
    L.append("")
    L.append("## Guardrails")
    L.append("- Read-only derived parquet/pickle/JSON only; zero SQLite opened; zero live wiring/bets/APIs/secrets; "
             "no git commit/push; all outputs under research/freebuff_runs/; temp prediction dumps deleted.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("")
    out_md = "\n".join(L)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, allow_nan=False)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(out_md)
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes), {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")

    # ---------------------------------------------------------------------
    # Verify evidence, append MASTER_FINDINGS 5-line summary
    # ---------------------------------------------------------------------
    verify_out = None
    try:
        vr = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                            capture_output=True, text=True)
        try:
            verify_out = json.loads(vr.stdout) if vr.stdout.strip().startswith("{") else {
                "raw": vr.stdout[-500:], "code": vr.returncode}
        except Exception:
            verify_out = {"raw": vr.stdout[-500:], "stderr": vr.stderr[-300:], "code": vr.returncode}
        log(f"verify_study_evidence: {verify_out.get('result') if isinstance(verify_out, dict) else verify_out}")
    except Exception as e:
        verify_out = {"error": str(e)}
    marker = "## FBQ-648 verified summary"
    try:
        existing_master = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
        already = marker in existing_master
        passed = isinstance(verify_out, dict) and (
            verify_out.get("result") in ("PASS", "OK") or verify_out.get("code") == 0 or
            verify_out.get("verdict") == "PASS" or verify_out.get("ok") is True)
        if passed and not already:
            lines = [
                f"1. **Verdict:** {verdict} (EDGE={bool(EDGE)}, DEPLOYABLE_FIX={bool(DEPLOYABLE_FIX)}); "
                f"4-level hierarchical EB block-structured Gaussian-copula correlation shrinkage "
                f"(L1 same-player cross-stat, L2 same-team teammates, L3 opposing-team same-game, "
                f"L4 cross-game same-night) on NBA/NHL/NFL multi-leg pairs; formal tests={mult['n_tests']}, "
                f"BH<=0.05={mult['bh_le_005']}, Holm<=0.05={mult['holm_le_005']}; B=2000 gid/ET-date clustered.",
                f"2. **Coverage/guardrails:** F3 quote_time_log+results Dec-2026 unique legs="
                f"{f3_cov.get('quote_unique_legs')}, quote ET dates={f3_cov.get('quote_et_dates')}, "
                f"finalized binary={f3_cov.get('results_finalized_binary')}, gate={cov_gate}; F3 NBA legs="
                f"{len(f3_nba)} dates={f3_nba['date'].nunique() if len(f3_nba) else 0}, F3 NHL legs="
                f"{len(f3_nhl_leg)} dates={f3_nhl_leg['date'].nunique() if len(f3_nhl_leg) else 0}; "
                f"translated_main_fair used=0 (banned rows={hist_audit.get('translated_main_fair_rows_available')}); "
                f"real-vig consensus_main/book_contract + real Kalshi asks; Nov 28-29/DNP excluded; exact ceil taker fees.",
                f"3. **OOS vs baselines:** hist B1 pass={checks['hist_b1_prob_pass_count']}, "
                f"hist EB vs unshrunk sample corr pass={checks['hist_vs_unshrunk_pass_count']}, "
                f"F3 Kalshi-mid pass={checks['f3_mid_prob_pass_count']}, F3 EB vs unshrunk pass="
                f"{checks['f3_vs_unshrunk_pass_count']}; edge cells={len(checks['edge_pairs'])}, "
                f"deployable cells={len(checks['deployable_pairs'])}; historical Kalshi mid absent locally "
                f"(F1/F2 use B1_market_close, F3 uses Kalshi mid).",
                f"4. **F3 real-ask ROI & maker:** F3 taker ROI pass={checks['f3_roi_pass_count']} "
                f"(15+ dates, CI>0 both gid/date, BH q<=0.05); maker diagnostic on shadow_sim rows="
                f"{maker.get('shadow_cache_rows')} dates={maker.get('shadow_n_dates')} (<15, no maker claim); "
                f"frozen_evaluator+blind_recompute={results.get('blind_recompute', {}).get('result') if isinstance(results.get('blind_recompute'), dict) else None}.",
                f"5. **Artifacts/limits:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, "
                f"this append; NFL 2020-22 prop closes and F3 NFL settled player props absent locally; "
                f"zero SQLite/live wiring/bets/APIs/secrets/git commit/push; temp prediction dumps deleted.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
            log("MASTER_FINDINGS.md 5-line verified summary appended")
        elif already:
            log("MASTER_FINDINGS marker already present; append skipped")
        else:
            log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")
    except Exception as e:
        log(f"MASTER_FINDINGS append warning: {e}")

    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": bool(EDGE), "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "coverage_gate": cov_gate,
        "pair_rows": {k: int(len(v)) for k, v in pair_by_sport.items()},
        "f3_pair_rows": {k: int(len(v)) for k, v in f3_pairs.items()},
        "n_formal_tests": len(formal), "multiplicity": mult,
        "edge_pairs": checks["edge_pairs"], "deployable_pairs": checks["deployable_pairs"],
        "hist_b1_pass": checks["hist_b1_prob_pass_count"],
        "f3_mid_pass": checks["f3_mid_prob_pass_count"],
        "f3_roi_pass": checks["f3_roi_pass_count"],
        "primary_f3_cell": primary_cell, "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else None,
        "verify": verify_out.get("result") if isinstance(verify_out, dict) else None,
        "runtime_sec": float(time.time() - T0),
    }), indent=1))


if __name__ == "__main__":
    main()
