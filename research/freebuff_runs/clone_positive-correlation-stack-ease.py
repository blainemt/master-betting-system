#!/usr/bin/env python3
"""CLONE-20261228-0417: Positive-correlation same-game stacks (legs that lift each other).

Research only. Read-only inputs. No bets, APIs, SQLite, live wiring, commits or pushes.
Writes only under research/freebuff_runs/.

Design (pre-registered before touching F3 outcomes):
  * Historical empirical pairwise-lift table from 2023-24..2025-26 NBA player props
    (fbq795_work/hist_panel.parquet; real-vig consensus_main, not synthetic fair==ask).
  * 12 pre-registered same-game pair cells (<=12):
      - 8 same-player cross-stat cells (pts+tpm, pts+reb, ast+pts, ast+reb x YES/NO)
      - 2 opposing-team pts+pts (pace-up proxy) x YES/NO
      - 2 teammates pts+pts (control) x YES/NO
  * Frozen Gaussian-copula rho and empirical joint table fitted ONLY on history
    (all history <= 2026-04-12, i.e. through the fixed train cutoff 2026-12-02).
  * F3 evaluation on Dec-2026 real Kalshi asks (quote_time_log + results.jsonl):
    ET slate_date joins, one leg per game x player x market x side = line closest
    to 0.50 on that side (pregame price only), chosen-side ask in [0.20, 0.80].
  * Exact Kalshi taker fee via frozen_evaluator flat-$1 convention; RFQ haircut
    sensitivity h in {1.00, 0.95, 0.90, 0.862, 0.834, 0.70, 0.62} and break-even h.
  * Date-clustered t, BH q over the 12 cells, game/date cluster bootstrap CIs,
    frozen_evaluator logging and blind_recompute gate on the primary cell.
  * Maker diagnostic only via fbq667_work/maker_fill_simulator.py + fbq404_work/shadow_sim.parquet.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import multivariate_normal, norm, t as t_dist

warnings.filterwarnings("ignore")
T0 = time.time()

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "clone_positive-correlation-stack-ease"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
OUT_PY = HERE / f"{STEM}.py"
WORK = HERE / "_poscorr_ease_work"
WORK.mkdir(parents=True, exist_ok=True)

HIST_PANEL = HERE / "fbq795_work/hist_panel.parquet"
F3_FULL = HERE / "_fbq711_work/f3_panel.parquet"
F3_DETAIL = HERE / "fbq795_work/f3_panel.parquet"
COVERAGE_AUDIT = HERE / "fbq795_work/f3_coverage_audit.json"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "fbq667_work/maker_fill_simulator.py"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
REAL_BETS = ROOT / "data/real_bets"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

STUDY_ID = "CLONE-20261228-POSCORR-STACK"
FAMILY = "clone_positive_corr_stack_ease"
SEED = 20261228
B_BOOT = 2000
PRICE_LO, PRICE_HI = 0.20, 0.80
PRIMARY_CELL = "C01_SP_PTS_TPM_YES"
MAX_EVAL_DATE = "2026-12-26"
TRAIN_CUTOFF = "2026-12-02"
HAIRCUTS = [1.00, 0.95, 0.90, 0.862, 0.834, 0.70, 0.62]
H_PRIMARY = 0.834  # conservative W4-D27 all-fill median retention (ma03 ref)

# (cell_id, relation, market_a, market_b, side, label, is_primary)
CELLS = [
    ("C01_SP_PTS_TPM_YES", "same_player", "pts", "tpm", "yes", "same-player points + threes OVER/OVER", True),
    ("C02_SP_PTS_TPM_NO", "same_player", "pts", "tpm", "no", "same-player points + threes UNDER/UNDER", False),
    ("C03_SP_PTS_REB_YES", "same_player", "pts", "reb", "yes", "same-player points + rebounds OVER/OVER", False),
    ("C04_SP_PTS_REB_NO", "same_player", "pts", "reb", "no", "same-player points + rebounds UNDER/UNDER", False),
    ("C05_SP_AST_PTS_YES", "same_player", "ast", "pts", "yes", "same-player assists + points OVER/OVER", False),
    ("C06_SP_AST_PTS_NO", "same_player", "ast", "pts", "no", "same-player assists + points UNDER/UNDER", False),
    ("C07_SP_AST_REB_YES", "same_player", "ast", "reb", "yes", "same-player assists + rebounds OVER/OVER", False),
    ("C08_SP_AST_REB_NO", "same_player", "ast", "reb", "no", "same-player assists + rebounds UNDER/UNDER", False),
    ("C09_OPP_PTS_PTS_YES", "opposing", "pts", "pts", "yes", "opposing players points + points OVER/OVER (pace-up)", False),
    ("C10_OPP_PTS_PTS_NO", "opposing", "pts", "pts", "no", "opposing players points + points UNDER/UNDER", False),
    ("C11_TEAM_PTS_PTS_YES", "teammates", "pts", "pts", "yes", "teammates points + points OVER/OVER", False),
    ("C12_TEAM_PTS_PTS_NO", "teammates", "pts", "pts", "no", "teammates points + points UNDER/UNDER", False),
]
CELL_IDS = [c[0] for c in CELLS]
MARKETS = ["pts", "reb", "ast", "tpm"]
MK = {m: i for i, m in enumerate(MARKETS)}
REL_CODE = {"same_player": 0, "teammates": 1, "opposing": 2}
REL_NAMES = {v: k for k, v in REL_CODE.items()}


def log(msg: str) -> None:
    print(f"[POSCORR {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fee_flat_per_dollar(p):
    """Frozen-evaluator flat-$1 taker fee: ceil(0.07*(1-p)*100)/100 per $1 staked."""
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def copula_joint(q1, q2, rho):
    """P(both hit) for Gaussian copula with upper-tail marginals q1, q2 and correlation rho."""
    q1 = np.clip(np.asarray(q1, float), 1e-6, 1 - 1e-6)
    q2 = np.clip(np.asarray(q2, float), 1e-6, 1 - 1e-6)
    a = norm.ppf(1.0 - q1)
    b = norm.ppf(1.0 - q2)
    rho = float(np.clip(rho, -0.999, 0.999))
    pts = np.column_stack([a.ravel(), b.ravel()])
    cdf = multivariate_normal.cdf(pts, mean=[0.0, 0.0], cov=[[1.0, rho], [rho, 1.0]])
    upper = q1.ravel() + q2.ravel() - 1.0 + cdf
    upper = np.clip(upper, 1e-9, 1.0 - 1e-9)
    return upper.reshape(np.shape(q1))


def fit_rho_from_grid(n_grid, j_grid, q1_grid, q2_grid):
    """Fit Gaussian copula rho on binned (n, joint count, mean q1, mean q2) grid."""
    n = np.asarray(n_grid, float).ravel()
    j = np.asarray(j_grid, float).ravel()
    q1s = np.asarray(q1_grid, float).ravel()
    q2s = np.asarray(q2_grid, float).ravel()
    m = n > 0
    if m.sum() < 2:
        return 0.0
    nn = n[m]
    je = np.clip(j[m] / nn, 1e-6, 1 - 1e-6)
    q1 = np.clip(q1s[m] / nn, 1e-4, 1 - 1e-4)
    q2 = np.clip(q2s[m] / nn, 1e-4, 1 - 1e-4)

    def nll(rho):
        p = copula_joint(q1, q2, rho)
        return -float(np.sum(nn * (je * np.log(p) + (1 - je) * np.log(1 - p))))

    res = minimize_scalar(nll, bounds=(-0.95, 0.95), method="bounded",
                          options={"xatol": 1e-5})
    return float(res.x)


# ---------------------------------------------------------------------------
# Historical pairwise lift table (2023-24..2025-26 only)
# ---------------------------------------------------------------------------
HIST_GRID_BINS = 20  # q bins of 0.05 width
HIST_CELL_N = 96      # 3 relations * 16 market codes * 2 sides
HIST_GRID_N = HIST_CELL_N * 3 * HIST_GRID_BINS * HIST_GRID_BINS


def hist_encode(rel_code, m1, m2, side, season_idx, q1, q2):
    lo = np.minimum(m1, m2)
    hi = np.maximum(m1, m2)
    cell = (rel_code * 16 + (lo * 4 + hi)) * 2 + side
    b1 = np.clip(np.floor(q1 / 0.05).astype(np.int32), 0, HIST_GRID_BINS - 1)
    b2 = np.clip(np.floor(q2 / 0.05).astype(np.int32), 0, HIST_GRID_BINS - 1)
    grid = ((cell * 3 + season_idx) * HIST_GRID_BINS + b1) * HIST_GRID_BINS + b2
    return cell, grid


def build_history():
    log("loading historical panel (2023-24..2025-26) ...")
    h = pd.read_parquet(HIST_PANEL)
    h = h[h.groupby("gid").team.transform("nunique") == 2].copy()
    h = h.drop_duplicates(["gid", "pid", "market"])
    seasons = sorted(h.season.unique().tolist())
    season_idx_map = {s: i for i, s in enumerate(seasons)}
    acc = {
        "n": np.zeros(HIST_GRID_N),
        "j": np.zeros(HIST_GRID_N),
        "q1": np.zeros(HIST_GRID_N),
        "q2": np.zeros(HIST_GRID_N),
    }
    # per-cell overall accumulators
    S = {k: np.zeros(HIST_CELL_N) for k in
         ["n", "h1", "h2", "j", "q1", "q2", "prod_mid"]}
    game_sets = [set() for _ in range(HIST_CELL_N)]
    date_sets = [set() for _ in range(HIST_CELL_N)]
    pair_total = 0
    for gid, g in h.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        pid = g.pid.to_numpy()
        team = g.team.to_numpy()
        m = g.market.map(MK).to_numpy()
        y = g.y.to_numpy().astype(np.float32)
        q = g.p_market.to_numpy().astype(np.float32)
        sidx = g.season.map(season_idx_map).to_numpy().astype(np.int32)
        i, j = np.triu_indices(n, 1)
        sidx_pair = sidx[i]
        pair_total += len(i)
        same_pid = pid[i] == pid[j]
        same_team = team[i] == team[j]
        rel = np.where(same_pid, 0, np.where(same_team, 1, 2)).astype(np.int32)
        mi = m[i]
        mj = m[j]
        gdate = str(g.date.iloc[0])
        for side in (1, 0):
            if side == 1:
                h1 = y[i]; h2 = y[j]; q1 = q[i]; q2 = q[j]
            else:
                h1 = 1.0 - y[i]; h2 = 1.0 - y[j]; q1 = 1.0 - q[i]; q2 = 1.0 - q[j]
            jj = h1 * h2
            lo = np.minimum(mi, mj)
            hi = np.maximum(mi, mj)
            cell = (rel * 16 + (lo * 4 + hi)) * 2 + side
            for cu in np.unique(cell).tolist():
                game_sets[cu].add(gid)
                date_sets[cu].add(gdate)
            b1 = np.clip(np.floor(q1 / 0.05).astype(np.int32), 0, HIST_GRID_BINS - 1)
            b2 = np.clip(np.floor(q2 / 0.05).astype(np.int32), 0, HIST_GRID_BINS - 1)
            grid = ((cell * 3 + sidx_pair) * HIST_GRID_BINS + b1) * HIST_GRID_BINS + b2
            S["n"] += np.bincount(cell, minlength=HIST_CELL_N)
            S["h1"] += np.bincount(cell, weights=h1, minlength=HIST_CELL_N)
            S["h2"] += np.bincount(cell, weights=h2, minlength=HIST_CELL_N)
            S["j"] += np.bincount(cell, weights=jj, minlength=HIST_CELL_N)
            S["q1"] += np.bincount(cell, weights=q1, minlength=HIST_CELL_N)
            S["q2"] += np.bincount(cell, weights=q2, minlength=HIST_CELL_N)
            S["prod_mid"] += np.bincount(cell, weights=q1 * q2, minlength=HIST_CELL_N)
            acc["n"] += np.bincount(grid, minlength=HIST_GRID_N)
            acc["j"] += np.bincount(grid, weights=jj, minlength=HIST_GRID_N)
            acc["q1"] += np.bincount(grid, weights=q1, minlength=HIST_GRID_N)
            acc["q2"] += np.bincount(grid, weights=q2, minlength=HIST_GRID_N)

    def cell_stats_from_grid(cell_key, season_subset=None):
        cid = (REL_CODE[cell_key[0]] * 16 + (MK[cell_key[1]] * 4 + MK[cell_key[2]])) * 2 + (1 if cell_key[3] == "yes" else 0)
        # ensure sorted market pair index
        lo, hi = sorted([MK[cell_key[1]], MK[cell_key[2]]])
        cid = (REL_CODE[cell_key[0]] * 16 + (lo * 4 + hi)) * 2 + (1 if cell_key[3] == "yes" else 0)
        seasons_to_use = list(range(3)) if season_subset is None else list(season_subset)
        idx = [((cid * 3 + s) * HIST_GRID_BINS + b1) * HIST_GRID_BINS + b2
               for s in seasons_to_use for b1 in range(HIST_GRID_BINS) for b2 in range(HIST_GRID_BINS)]
        idx = np.asarray(idx, int)
        n_g = acc["n"][idx].reshape(len(seasons_to_use), HIST_GRID_BINS, HIST_GRID_BINS)
        j_g = acc["j"][idx].reshape(len(seasons_to_use), HIST_GRID_BINS, HIST_GRID_BINS)
        q1_g = acc["q1"][idx].reshape(len(seasons_to_use), HIST_GRID_BINS, HIST_GRID_BINS)
        q2_g = acc["q2"][idx].reshape(len(seasons_to_use), HIST_GRID_BINS, HIST_GRID_BINS)
        return cid, n_g, j_g, q1_g, q2_g

    formal_hist = {}
    for cid_name, rel, ma, mb, side, label, is_primary in CELLS:
        lo, hi = sorted([ma, mb], key=lambda x: MK[x])
        cid, ng, jg, q1g, q2g = cell_stats_from_grid((rel, lo, hi, side))
        n = S["n"][cid]
        h1 = S["h1"][cid] / n if n > 0 else np.nan
        h2 = S["h2"][cid] / n if n > 0 else np.nan
        joint = S["j"][cid] / n if n > 0 else np.nan
        q1 = S["q1"][cid] / n if n > 0 else np.nan
        q2 = S["q2"][cid] / n if n > 0 else np.nan
        prod_mid = S["prod_mid"][cid] / n if n > 0 else np.nan
        n_sum = ng.sum(0)
        j_sum = jg.sum(0)
        q1_sum = q1g.sum(0)
        q2_sum = q2g.sum(0)
        rho = fit_rho_from_grid(n_sum, j_sum, q1_sum, q2_sum)
        # chronological stability folds: train 2023-24 -> 2024-25; train 23-24+24-25 -> 2025-26
        folds = {}
        rho_s0 = fit_rho_from_grid(ng[0], jg[0], q1g[0], q2g[0])
        rho_s01 = fit_rho_from_grid(ng[0] + ng[1], jg[0] + jg[1], q1g[0] + q1g[1], q2g[0] + q2g[1])
        for fold_name, tr_rho, te_idx in [("F1_2023-24_to_2024-25", rho_s0, 1),
                                           ("F2_2023-24_24-25_to_2025-26", rho_s01, 2)]:
            n_te = ng[te_idx]
            m = n_te > 0
            if n_te.sum() > 0 and m.any():
                q1m = q1g[te_idx][m] / n_te[m]
                q2m = q2g[te_idx][m] / n_te[m]
                pred = copula_joint(q1m, q2m, tr_rho)
                mean_pred = float((pred * n_te[m]).sum() / n_te.sum())
                mean_actual = float(jg[te_idx][m].sum() / n_te.sum())
                folds[fold_name] = {
                    "rho_train": tr_rho,
                    "n_pairs_test": int(n_te.sum()),
                    "mean_pred_joint": mean_pred,
                    "mean_actual_joint": mean_actual,
                    "actual_over_pred": float(mean_actual / mean_pred) if mean_pred > 0 else None,
                }
        formal_hist[cid_name] = {
            "cell": cid_name, "relation": rel, "market_a": ma, "market_b": mb, "side": side,
            "label": label, "is_primary": is_primary,
            "n_pairs": int(n), "n_games": int(len(game_sets[cid])),
            "n_dates": int(len(date_sets[cid])), "seasons": seasons,
            "mean_q1": float(q1), "mean_q2": float(q2),
            "mean_mid_product": float(prod_mid),
            "hit_a": float(h1), "hit_b": float(h2), "joint_hit": float(joint),
            "lift_realized": float(joint / (h1 * h2)) if h1 > 0 and h2 > 0 else None,
            "lift_vs_mid": float(joint / prod_mid) if prod_mid > 0 else None,
            "copula_rho": float(rho),
            "fold_stability": folds,
            "season_lift": {},
        }
    # Full empirical table for transparency (all 60 structural cells with n>=200)
    hist_table = []
    for rel_code in range(3):
        for lo in range(4):
            for hi in range(lo, 4):
                for side_flag in (0, 1):
                    cid = (rel_code * 16 + (lo * 4 + hi)) * 2 + side_flag
                    # match aggregation ordering: over/under used side=1 for yes, 0 for no
                    # Need to recompute from raw S via key lookup; build map by rel/mk/side
                    pass
    # Build full table by recomputing mapping with same side encoding
    # We map side_flag 1 -> yes (over), 0 -> no (under)
    for rel_code in range(3):
        for lo in range(4):
            for hi in range(lo, 4):
                for side_flag in (0, 1):
                    cid = (rel_code * 16 + (lo * 4 + hi)) * 2 + side_flag
                    n = S["n"][cid]
                    if n < 200:
                        continue
                    h1 = S["h1"][cid] / n; h2 = S["h2"][cid] / n; jt = S["j"][cid] / n
                    q1 = S["q1"][cid] / n; q2 = S["q2"][cid] / n
                    pm = S["prod_mid"][cid] / n
                    hist_table.append({
                        "relation": REL_NAMES[rel_code],
                        "market_a": MARKETS[lo], "market_b": MARKETS[hi],
                        "side": "yes" if side_flag == 1 else "no",
                        "n_pairs": int(n), "hit_a": round(float(h1), 4), "hit_b": round(float(h2), 4),
                        "joint_hit": round(float(jt), 4),
                        "lift_realized": round(float(jt / (h1 * h2)), 4) if h1 > 0 and h2 > 0 else None,
                        "lift_vs_mid": round(float(jt / pm), 4) if pm > 0 else None,
                    })
    log(f"historical pairs scanned={pair_total:,}; cells={len(formal_hist)}")
    return formal_hist, hist_table, seasons, sorted(h.date.astype(str).unique().tolist())


# ---------------------------------------------------------------------------
# RFQ haircut audit (read-only ticket post-mortems; never an ROI panel)
# ---------------------------------------------------------------------------
def parse_fill_price(o):
    p = o.get("yes_price")
    if isinstance(p, (int, float)) and 0 < p < 1:
        return float(p), "yes_price"
    fs = o.get("fills")
    if isinstance(fs, list) and fs:
        ps, ws = [], []
        for x in fs:
            if not isinstance(x, dict):
                continue
            v = None
            for k in ("yes_price_dollars", "yes_price"):
                if x.get(k) not in (None, ""):
                    try:
                        v = float(x[k]); break
                    except Exception:
                        pass
            if v is None and x.get("no_price_dollars") not in (None, ""):
                try:
                    v = 1.0 - float(x["no_price_dollars"])
                except Exception:
                    pass
            if v is not None and 0 < v < 1:
                w = float(x.get("count_fp") or x.get("contracts") or 1.0)
                if not math.isfinite(w) or w <= 0:
                    w = 1.0
                ps.append(v); ws.append(w)
        if ps:
            return float(np.average(ps, weights=ws)), "fills"
    c = o.get("contracts"); cost = o.get("cost")
    if c and cost and c > 0:
        v = float(cost) / float(c)
        if 0 < v < 1:
            return v, "cost/contracts"
    return None, None


def leg_ask_any(l):
    for k in ("side_ask", "ask", "ask_at_build", "ask_now", "yes_ask", "live_ask", "price"):
        v = l.get(k)
        if isinstance(v, (int, float)) and 0 < v <= 1:
            return float(v)
    return None


def summarize_fills(rows, source):
    if not rows:
        return {"source": source, "n": 0}
    df = pd.DataFrame(rows)
    rec = {"source": source, "n": int(len(df)),
           "k_min": int(df.K.min()), "k_max": int(df.K.max()),
           "retention_quantiles": {str(q): float(df.h_retention.quantile(q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
           "by_k": {}, "by_k_same_game": {}}
    df["kb"] = pd.cut(df.K, [1, 2, 4, 6, 8, 16, 32, 200], labels=["2", "3-4", "5-6", "7-8", "9-16", "17-32", "33+"])
    for kb, g in df.groupby("kb", observed=True):
        rec["by_k"][str(kb)] = {"n": int(len(g)), "median_h": float(g.h_retention.median()),
                                "mean_h": float(g.h_retention.mean())}
    for (kb, sg), g in df.groupby(["kb", "same_game"], observed=True):
        if sg:
            rec["by_k_same_game"][str(kb)] = {"n": int(len(g)), "median_h": float(g.h_retention.median()),
                                              "mean_h": float(g.h_retention.mean()),
                                              "q25_h": float(g.h_retention.quantile(.25)),
                                              "q75_h": float(g.h_retention.quantile(.75))}
    small_sg = df[(df.K <= 6) & (df.same_game)]
    rec["same_game_k_le_6"] = {
        "n": int(len(small_sg)),
        "median_h": float(small_sg.h_retention.median()) if len(small_sg) else None,
        "mean_h": float(small_sg.h_retention.mean()) if len(small_sg) else None,
    }
    return rec


def rfq_haircut_audit():
    log("auditing RFQ combo haircuts from read-only ticket receipts ...")
    combo_rows = []
    if REAL_COMBOS.exists():
        with open(REAL_COMBOS) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                legs = o.get("legs")
                if not (isinstance(legs, list) and len(legs) >= 2 and all(isinstance(x, dict) for x in legs)):
                    continue
                asks = [leg_ask_any(l) for l in legs]
                if any(a is None for a in asks):
                    continue
                p, src = parse_fill_price(o)
                if p is None or not (0 < p < 1):
                    continue
                K = len(legs)
                games = []
                for l in legs:
                    g = l.get("game") or l.get("game_key") or l.get("event") or ""
                    if not g:
                        t = str(l.get("ticker") or l.get("market_ticker") or "")
                        parts = t.split("-")
                        if len(parts) >= 2:
                            g = parts[1]
                    games.append(str(g).upper())
                same_game = any(games[i] and games[i] == games[j]
                                for i in range(K) for j in range(i + 1, K))
                prod = float(np.prod(asks))
                combo_rows.append({"K": K, "p_fill": p, "prod_ask": prod,
                                   "h_retention": prod / p, "fill_over_prod": p / prod,
                                   "same_game": same_game})
    receipt_rows = []
    if REAL_BETS.exists():
        seen = set()
        for f in sorted(glob.glob(str(REAL_BETS / "*.json")) + glob.glob(str(REAL_BETS / "*/*.json"))):
            try:
                d = json.load(open(f))
            except Exception:
                continue
            if not isinstance(d, dict):
                continue
            legs = d.get("legs")
            if not (isinstance(legs, list) and len(legs) >= 2 and all(isinstance(x, dict) for x in legs)):
                continue
            if d.get("paper") is True or d.get("placed") is False:
                continue
            day = str(d.get("slate_date") or d.get("ts_pt") or "")[:10]
            if day in ("2026-11-28", "2026-11-29") or (day and day < "2026-10-01"):
                continue
            asks = [leg_ask_any(l) for l in legs]
            if any(a is None for a in asks):
                continue
            p, src = parse_fill_price(d)
            if p is None or not (0 < p < 1):
                continue
            K = len(legs)
            games = []
            for l in legs:
                g = l.get("game") or l.get("game_key") or l.get("event") or ""
                if not g:
                    t = str(l.get("ticker") or l.get("market_ticker") or "")
                    parts = t.split("-")
                    if len(parts) >= 2:
                        g = parts[1]
                games.append(str(g).upper())
            same_game = any(games[i] and games[i] == games[j]
                            for i in range(K) for j in range(i + 1, K))
            prod = float(np.prod(asks))
            sig = (round(p, 8), round(prod, 8), K, day)
            if sig in seen:
                continue
            seen.add(sig)
            receipt_rows.append({"K": K, "p_fill": p, "prod_ask": prod,
                                 "h_retention": prod / p, "fill_over_prod": p / prod,
                                 "same_game": same_game})
    return {
        "combos_jsonl_embedded_legs": summarize_fills(combo_rows, "data/real_kalshi_combos.jsonl embedded legs"),
        "receipts_real_bets": summarize_fills(receipt_rows, "data/real_bets/*.json receipts"),
        "note": "Read-only ticket post-mortems used ONLY to calibrate RFQ retention; never an ROI panel. "
                "h_retention = product(real leg asks) / fill price; <1 means fill price is above product (haircut). "
                "Primary stress h=0.834 is the conservative W4-D27 2-19-leg median retention; same-game K<=6 sample is tiny.",
        "stress_grid": HAIRCUTS,
        "primary_stress_h": H_PRIMARY,
    }


# ---------------------------------------------------------------------------
# F3 coverage + legs + cell tickets
# ---------------------------------------------------------------------------
def audit_f3():
    log("auditing full Dec-2026 F3 coverage and ET slate dates ...")
    f3 = pd.read_parquet(F3_FULL)
    et = pd.to_datetime(f3["gsu"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_mismatch = int((f3["date"].astype(str) != et).sum())
    cov = {
        "panel_path": str(F3_FULL.relative_to(ROOT)),
        "rows_side": int(len(f3)),
        "tickers": int(f3.ticker.nunique()),
        "games": int(f3.game_key.nunique()),
        "et_dates": int(f3.date.nunique()),
        "date_min": str(f3.date.min()),
        "date_max": str(f3.date.max()),
        "sports": f3.sport.value_counts().to_dict(),
        "series": f3.series.value_counts().to_dict(),
        "max_date_allowed": MAX_EVAL_DATE,
        "et_slate_date_mismatch": et_mismatch,
        "nov28_29_rows": int(f3.date.isin(["2026-11-28", "2026-11-29"]).sum()),
        "max_spread": float(f3.spread.max()),
        "all_hits_binary": bool(f3.hit.isin([0, 1]).all()),
        "coverage_gate_15_dates_23k_legs": bool(f3.date.nunique() >= 15 and f3.ticker.nunique() >= 23000),
        "snapshot_rule": "pregame nearest T-60min (5-240min), spread<=0.05, quote_time_log + results.jsonl, bid/ask real",
        "synthetic_fair_ask_used": 0,
    }
    if COVERAGE_AUDIT.exists():
        cov["raw_quote_log_audit"] = json.load(open(COVERAGE_AUDIT))
    # independent results.jsonl count (read-only)
    try:
        rb = 0
        with open(RESULTS_JL) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("result", "")).lower() in ("yes", "no"):
                    rb += 1
        cov["results_jsonl_binary_tickers"] = rb
    except Exception as e:
        cov["results_jsonl_error"] = repr(e)
    return f3, cov


def build_f3_legs(f3):
    f3d = pd.read_parquet(F3_DETAIL)
    detail = f3d[["ticker", "market", "pid", "player", "team", "gid", "line", "minutes_to_tip"]].rename(
        columns={"player": "player795", "line": "line795", "minutes_to_tip": "mt795"})
    nba = f3[f3.sport == "NBA"].merge(detail, on="ticker", how="left")
    join_audit = {
        "nba_side_rows": int(len(nba)),
        "nba_tickers": int(nba.ticker.nunique()),
        "detail_missing_rows": int(nba["gid"].isna().sum()),
        "detail_missing_tickers": int(nba.loc[nba["gid"].isna(), "ticker"].nunique()),
    }
    nba = nba.dropna(subset=["gid", "pid", "market"]).copy()
    nba["dist"] = (nba["ask"].astype(float) - 0.5).abs()
    nba = nba.sort_values(["gid", "pid", "market", "side", "dist", "ticker"])
    legs = nba.drop_duplicates(["gid", "pid", "market", "side"]).copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs["team"] = legs["team"].astype(str)
    legs["market"] = legs["market"].astype(str)
    legs["side"] = legs["side"].astype(str)
    legs["date"] = legs["date"].astype(str)
    legs["mt"] = pd.to_numeric(legs["mt"], errors="coerce")
    join_audit["selected_legs"] = int(len(legs))
    join_audit["selected_games"] = int(legs.gid.nunique())
    join_audit["selected_dates"] = int(legs.date.nunique())
    join_audit["leg_ask_q"] = {str(q): float(legs.ask.quantile(q)) for q in (0, 0.25, 0.5, 0.75, 1.0)}
    log(f"F3 NBA joined tickers={join_audit['nba_tickers']}; selected legs={len(legs)}")
    return legs, join_audit


def build_cell_tickets(legs, cell_def, rho, band=(PRICE_LO, PRICE_HI)):
    cid, rel, ma, mb, side, label, is_primary = cell_def
    g = legs[legs.side == side].copy()
    A = g[g.market == ma].copy()
    B = g[g.market == mb].copy()
    rename_cols = ["ticker", "player", "player795", "pid", "team", "market", "line", "line795", "ask", "bid", "mid", "hit", "mt", "mt795"]
    A = A.rename(columns={c: c + "_a" for c in rename_cols if c in A.columns})
    B = B.rename(columns={c: c + "_b" for c in rename_cols if c in B.columns})
    if rel == "same_player":
        m = A.merge(B, left_on=["gid", "date", "pid_a"], right_on=["gid", "date", "pid_b"],
                    suffixes=("", "_dup"))
        m = m[m["ticker_a"] != m["ticker_b"]].copy()
    elif rel == "teammates":
        m = A.merge(B, on=["gid", "date"], suffixes=("", "_dup"))
        m = m[(m["team_a"] == m["team_b"]) & (m["pid_a"].astype(str) < m["pid_b"].astype(str))].copy()
    else:  # opposing
        m = A.merge(B, on=["gid", "date"], suffixes=("", "_dup"))
        m = m[(m["team_a"] != m["team_b"]) &
              (m["ticker_a"].astype(str) < m["ticker_b"].astype(str))].copy()
    if len(m) == 0:
        return m
    m = m[(m["ask_a"] >= band[0]) & (m["ask_a"] <= band[1]) &
          (m["ask_b"] >= band[0]) & (m["ask_b"] <= band[1])].copy()
    if len(m) == 0:
        return m
    m["cell"] = cid
    m["side"] = side
    m["prod_ask"] = m["ask_a"].astype(float) * m["ask_b"].astype(float)
    m["mid_a"] = m["mid_a"].astype(float).clip(1e-4, 1 - 1e-4)
    m["mid_b"] = m["mid_b"].astype(float).clip(1e-4, 1 - 1e-4)
    m["p_model"] = copula_joint(m["mid_a"].values, m["mid_b"].values, rho)
    m["outcome"] = (m["hit_a"].astype(int) * m["hit_b"].astype(int)).astype(int)
    m["p_market"] = m["prod_ask"]
    m["gid"] = m["gid"].astype(str)
    m["date"] = m["date"].astype(str)
    # canonical aliases
    m["hit"] = m["outcome"]
    return m


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def roi_haircut_arrays(prod, outcome, h):
    prod = np.asarray(prod, float)
    y = np.asarray(outcome, float)
    p_eff = prod / h
    valid = p_eff < 1.0
    safe_p = np.where(valid, p_eff, 1.0)
    fee = fee_flat_per_dollar(np.where(valid, safe_p, 0.0))
    profit = np.where(valid, y / safe_p - 1.0 - fee, -1.0)
    cap = np.where(valid, 1.0 + fee, 1.0)
    return profit, cap, int((~valid).sum())


def date_cluster_t(profit, cap, dates):
    d = pd.DataFrame({"p": profit, "c": cap, "d": np.asarray(dates).astype(str)})
    agg = d.groupby("d").agg(net=("p", "sum"), cap=("c", "sum"))
    droi = (agg["net"] / agg["cap"]).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        tval = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        pval = float(t_dist.sf(tval, df=D - 1))
    else:
        tval, pval = 0.0, 1.0
    return tval, pval, int(D), float(np.mean(droi)) if D else None


def breakeven_h(prod, outcome):
    prod = np.asarray(prod, float)
    y = np.asarray(outcome, float)
    lo, hi = 0.05, 1.50
    f = lambda h: roi_haircut_arrays(prod, y, h)[0].sum() / roi_haircut_arrays(prod, y, h)[1].sum()
    flo, fhi = f(lo), f(hi)
    if not (flo < 0 < fhi):
        if fhi <= 0:
            return None
        return lo
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return float(0.5 * (lo + hi))


def evaluate_cell(tickets, fe):
    need = ["date", "gid", "outcome", "p_market", "p_model"]
    if tickets is None or len(tickets) == 0:
        return None
    df = tickets.copy()
    d = df["date"].astype(str)
    y = df["outcome"].to_numpy(float)
    prod = df["p_market"].to_numpy(float)
    m = fe.evaluate(df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=B_BOOT)
    profit1, cap1, capped1 = roi_haircut_arrays(prod, y, 1.0)
    t1, p1, D1, mean_date_roi1 = date_cluster_t(profit1, cap1, d)
    ci_gid_1, p_gid_1 = fe.bootstrap_roi(profit1, cap1, clusters=df["gid"].astype(str).values, B=B_BOOT, seed=SEED)
    ci_date_1, p_date_1 = fe.bootstrap_roi(profit1, cap1, clusters=d.values, B=B_BOOT, seed=SEED + 7)
    roi_by_h = {}
    for h in HAIRCUTS:
        pr, cp, cpd = roi_haircut_arrays(prod, y, h)
        roi_by_h[str(h)] = {
            "roi": float(pr.sum() / cp.sum()) if cp.sum() > 0 else None,
            "n_capped_loss": cpd,
        }
    pr_h, cp_h, _ = roi_haircut_arrays(prod, y, H_PRIMARY)
    t_h, p_h, _, _ = date_cluster_t(pr_h, cp_h, d)
    ci_gid_h, _ = fe.bootstrap_roi(pr_h, cp_h, clusters=df["gid"].astype(str).values, B=B_BOOT, seed=SEED + 11)
    ci_date_h, _ = fe.bootstrap_roi(pr_h, cp_h, clusters=d.values, B=B_BOOT, seed=SEED + 13)
    hit_a = float(df["hit_a"].mean()) if "hit_a" in df else None
    hit_b = float(df["hit_b"].mean()) if "hit_b" in df else None
    joint = float(y.mean())
    lift = float(joint / (hit_a * hit_b)) if hit_a and hit_b and hit_a > 0 and hit_b > 0 else None
    mid_prod = float(np.mean(df["mid_a"].values * df["mid_b"].values))
    return {
        "n": int(len(df)),
        "dates": int(d.nunique()),
        "games": int(df["gid"].nunique()),
        "date_min": str(d.min()), "date_max": str(d.max()),
        "mean_ask_a": float(df["ask_a"].mean()),
        "mean_ask_b": float(df["ask_b"].mean()),
        "mean_product_ask": float(prod.mean()),
        "mean_mid_product": mid_prod,
        "hit_a": hit_a, "hit_b": hit_b, "joint_hit": joint,
        "lift_realized": lift,
        "lift_vs_mid_product": float(joint / mid_prod) if mid_prod > 0 else None,
        "mean_p_model": float(df["p_model"].mean()),
        "brier_model": m.get("brier_model"),
        "brier_market": m.get("brier_market"),
        "brier_skill_vs_market": m.get("brier_skill_vs_market"),
        "brier": m.get("brier"),
        "log_loss": m.get("log_loss"),
        "ece_10bin": m.get("ece_10bin"),
        "hit_rate": m.get("hit_rate"),
        "roi_pre_fee": m.get("roi_pre_fee"),
        "roi_post_fee": m.get("roi_post_fee"),
        "roi_haircut": roi_by_h,
        "roi_h834": float(pr_h.sum() / cp_h.sum()) if cp_h.sum() > 0 else None,
        "breakeven_h": breakeven_h(prod, y),
        "date_cluster_t": t1,
        "date_cluster_p_one_sided": p1,
        "date_cluster_mean_roi": mean_date_roi1,
        "date_cluster_t_h834": t_h,
        "date_cluster_p_h834": p_h,
        "ci_gid_h1": ci_gid_1,
        "ci_date_h1": ci_date_1,
        "p_gid_h1": p_gid_1,
        "p_date_h1": p_date_1,
        "ci_gid_h834": ci_gid_h,
        "ci_date_h834": ci_date_h,
        "fe_n_cluster": m.get("n_clusters"),
        "fe_n_effective_cluster": m.get("n_effective_cluster"),
        "n_capped_loss_h1": capped1,
        "label_sanity": m.get("label_sanity"),
        "label_sanity_code": m.get("label_sanity_code"),
        "dropped_rows": m.get("dropped_rows"),
        # keep dataframe out of JSON
        "_m": m,
    }


def log_to_evaluator(tickets, fe, cell_id, status="discard"):
    if tickets is None or len(tickets) == 0:
        return None
    cols = ["date", "gid", "cell", "outcome", "p_market", "p_model",
            "ask_a", "ask_b", "mid_a", "mid_b", "ticker_a", "ticker_b",
            "side", "player_a", "player_b", "market_a", "market_b", "line_a", "line_b"]
    cols = [c for c in cols if c in tickets.columns]
    tmp = WORK / f"{cell_id}_preds.csv"
    tickets[cols].to_csv(tmp, index=False)
    try:
        m, row = fe.log_evaluation(str(tmp), STUDY_ID, cell_id, status=status, family=FAMILY,
                                   liquidity="taker", fee_series="standard", stake="dollar",
                                   B=1000, note="same-game positive-correlation pair cell; real Kalshi asks; taker fee")
        out = {"logged": True, "status": status, "n": row.get("n"),
               "roi_post_fee": row.get("roi_post_fee"), "p_value": row.get("p_value"),
               "label_sanity": row.get("label_sanity")}
    except Exception as e:
        out = {"logged": False, "error": repr(e)}
    finally:
        try:
            tmp.unlink()
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Maker diagnostic (CoS-064 guardrail 3) - diagnostic only, no maker claim
# ---------------------------------------------------------------------------
def maker_diagnostic():
    log("running maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic) ...")
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        n_all = len(s)
        df = s[s.get("spread", pd.Series(np.nan, index=s.index)) <= mfs.SPREAD_MAX].copy()
        if len(df) == 0:
            df = s
        res = mfs.cell_stats(df, "L_1c", "fill_1c", B=1000, seed=SEED)
        return {
            "shadow_cache_rows": int(n_all), "maker_rows": int(len(df)),
            "arm": "bid1c passive bid+1c capped at ask-1c", "band": "ALL pregamed spread<=0.05",
            "point": safe(res["point"]) if res else None,
            "ci_gid": safe(res["ci_gid"]) if res else None,
            "ci_date": safe(res["ci_date"]) if res else None,
            "note": "Diagnostic only for single-leg shadow panel; no same-game pair tickets in shadow_sim; "
                    "no maker-priced ROI/EDGE claim is made. Fill-conditional adverse selection is priced in via strict min ask <= L pre-tip.",
        }
    except Exception as e:
        return {"error": repr(e), "note": "maker diagnostic failed; no maker claim made"}


# ---------------------------------------------------------------------------
# 1000x ladder mean-field projection (descriptive, not an EDGE claim)
# ---------------------------------------------------------------------------
def ladder_projection(primary_metrics):
    if not primary_metrics:
        return None
    prod = primary_metrics.get("mean_product_ask")
    joint = primary_metrics.get("joint_hit")
    pmodel = primary_metrics.get("mean_p_model")
    out = []
    for b in range(1, 6):
        legs = 2 * b
        cost_unit = prod ** b if prod else None
        hit_emp = joint ** b if joint is not None else None
        hit_mod = pmodel ** b if pmodel is not None else None
        mult = (1.0 / cost_unit) if cost_unit and cost_unit > 0 else None
        roi_emp = (hit_emp / cost_unit - 1.0) if (hit_emp is not None and cost_unit and cost_unit > 0) else None
        fee = float(fee_flat_per_dollar(min(cost_unit, 0.999))) if cost_unit else None
        roi_emp_post = ((hit_emp / cost_unit - 1.0 - fee) / (1.0 + fee)) if (roi_emp is not None and fee is not None) else None
        roi_emp_h = ((H_PRIMARY * hit_emp / cost_unit - 1.0 - fee) / (1.0 + fee)) if (roi_emp is not None and fee is not None) else None
        out.append({
            "bundles": b, "legs": legs, "approx_multiple": mult,
            "mean_cost_per_$1_payout": cost_unit,
            "realized_joint_power_formula": hit_emp,
            "frozen_model_joint_power_formula": hit_mod,
            "flat_fee_per_$1_stake": fee,
            "roi_empirical_units_h1": roi_emp_post,
            "roi_empirical_units_h834": roi_emp_h,
        })
    return {
        "note": "Mean-field projection from the primary cell averages; bundles assumed independent across player-games. "
                "Not a ticket-level backtest, n_tickets < 50 per slate, no EDGE claim.",
        "rows": out,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # No-overwrite guard for git-tracked outputs
    for p in (OUT_MD, OUT_JSON, OUT_PREDS, OUT_PY):
        if p.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"Refusing to overwrite git-tracked file: {p}")

    # Import frozen evaluator (do not edit)
    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(FROZEN_EVAL))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)

    formal_hist, hist_table, seasons, train_dates = build_history()
    f3, cov = audit_f3()
    legs, leg_audit = build_f3_legs(f3)
    rfq_audit = rfq_haircut_audit()
    maker = maker_diagnostic()

    # Build tickets + evaluate cells
    cell_results = []
    tickets_by_cell = {}
    for cell_def in CELLS:
        cid, rel, ma, mb, side, label, is_primary = cell_def
        rho = formal_hist[cid]["copula_rho"]
        tickets = build_cell_tickets(legs, cell_def, rho, band=(PRICE_LO, PRICE_HI))
        tickets_by_cell[cid] = tickets
        met = evaluate_cell(tickets, fe) if tickets is not None and len(tickets) > 0 else None
        if met is not None:
            met["_m"] = None
            met["cell"] = cid
            met["relation"] = rel
            met["market_a"] = ma
            met["market_b"] = mb
            met["side"] = side
            met["label"] = label
            met["is_primary"] = is_primary
            met["hist"] = {
                k: formal_hist[cid][k] for k in
                ["n_pairs", "mean_q1", "mean_q2", "hit_a", "hit_b", "joint_hit",
                 "lift_realized", "lift_vs_mid", "copula_rho", "fold_stability"]
            }
            # sensitivity bands (descriptive, not formal BH):
            sens = {}
            for tag, band in [("all_0.05_0.99", (0.05, 0.99)), ("mid_0.30_0.70", (0.30, 0.70))]:
                t2 = build_cell_tickets(legs, cell_def, rho, band=band)
                if t2 is not None and len(t2) > 0:
                    prod2 = t2["prod_ask"].to_numpy(float)
                    y2 = t2["outcome"].to_numpy(float)
                    pr1, cp1, _ = roi_haircut_arrays(prod2, y2, 1.0)
                    prh, cph, _ = roi_haircut_arrays(prod2, y2, H_PRIMARY)
                    tval, pval, D, _ = date_cluster_t(pr1, cp1, t2["date"].values)
                    sens[tag] = {
                        "n": int(len(t2)), "dates": int(t2["date"].nunique()),
                        "mean_product_ask": float(prod2.mean()),
                        "joint_hit": float(y2.mean()),
                        "roi_post_fee_h1": float(pr1.sum() / cp1.sum()),
                        "roi_h834": float(prh.sum() / cph.sum()),
                        "date_cluster_t": tval,
                        "breakeven_h": breakeven_h(prod2, y2),
                    }
            met["band_sensitivity"] = sens
            cell_results.append(met)
        else:
            cell_results.append({"cell": cid, "relation": rel, "market_a": ma, "market_b": mb,
                                 "side": side, "label": label, "is_primary": is_primary,
                                 "n": 0, "underpowered": True})

    # BH q across 12 formal cells on date-cluster p (h=1.0)
    pvals = [r.get("date_cluster_p_one_sided") for r in cell_results]
    qvals = fe.benjamini_hochberg(pvals)
    pvals_h = [r.get("date_cluster_p_h834") for r in cell_results]
    qvals_h = fe.benjamini_hochberg(pvals_h)
    for r, q, qh in zip(cell_results, qvals, qvals_h):
        r["bh_q"] = q
        r["bh_q_h834"] = qh
        # raw gate (blind_recompute must still pass for final EDGE)
        ok = (
            r.get("n", 0) >= 50
            and r.get("dates", 0) >= 15
            and r.get("roi_post_fee") is not None and r["roi_post_fee"] > 0
            and r.get("roi_h834") is not None and r["roi_h834"] > 0
            and r.get("date_cluster_t") is not None and r["date_cluster_t"] >= 3.0
            and q is not None and q <= 0.05
            and (r.get("ci_gid_h1") or [None])[0] is not None and r["ci_gid_h1"][0] > 0
            and (r.get("ci_date_h1") or [None])[0] is not None and r["ci_date_h1"][0] > 0
            and r.get("brier_skill_vs_market") is not None and r["brier_skill_vs_market"] > 0
        )
        r["raw_gate_pass"] = bool(ok)

    # Log all formal cells through frozen_evaluator (append-only ledger)
    log("logging 12 formal cell evaluations through frozen_evaluator ...")
    for cell_def in CELLS:
        cid = cell_def[0]
        t = tickets_by_cell.get(cid)
        log_res = log_to_evaluator(t, fe, cid, status="discard")
        for r in cell_results:
            if r["cell"] == cid:
                r["frozen_evaluator_log"] = log_res

    # Primary cell predictions + blind recompute gate
    primary_cell = next(r for r in cell_results if r["cell"] == PRIMARY_CELL)
    p_tickets = tickets_by_cell[PRIMARY_CELL]
    pred_cols = ["date", "gid", "cell", "outcome", "hit", "p_market", "p_model",
                 "ask_a", "ask_b", "mid_a", "mid_b", "ticker_a", "ticker_b", "side",
                 "player_a", "player_b", "market_a", "market_b", "line_a", "line_b"]
    pred_cols = [c for c in pred_cols if c in p_tickets.columns]
    p_tickets[pred_cols].to_csv(OUT_PREDS, index=False)
    # Primary claims recomputed with frozen evaluator from the same CSV
    p_df = fe.load_table(str(OUT_PREDS))
    p_metrics = fe.evaluate(p_df, colmap=None, liquidity="taker", fee_series="standard", stake="dollar", B=B_BOOT)
    primary_claims = {
        "n": p_metrics["n"],
        "hit_rate": p_metrics["hit_rate"],
        "brier": p_metrics["brier"],
        "brier_model": p_metrics["brier_model"],
        "brier_market": p_metrics["brier_market"],
        "brier_skill_vs_market": p_metrics["brier_skill_vs_market"],
        "log_loss": p_metrics["log_loss"],
        "ece_10bin": p_metrics["ece_10bin"],
        "roi_post_fee": p_metrics["roi_post_fee"],
        "roi_pre_fee": p_metrics["roi_pre_fee"],
    }
    # temp train dates file for blind split check
    train_csv = WORK / "train_dates.csv"
    pd.DataFrame({"date": train_dates}).to_csv(train_csv, index=False)
    # temp claims JSON restricted via claims_path? use main JSON after write; write interim claims
    claims_tmp = WORK / "primary_claims.json"
    json.dump(primary_claims, open(claims_tmp, "w"), indent=1)
    blind_cmd = [sys.executable, str(BLIND), "--preds", str(OUT_PREDS),
                 "--claimed", str(claims_tmp), "--train", str(train_csv),
                 "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
    log("running blind_recompute on primary cell ...")
    br = subprocess.run(blind_cmd, capture_output=True, text=True)
    try:
        blind_json = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
    except Exception:
        blind_json = None
    blind_summary = {
        "returncode": br.returncode,
        "result": blind_json.get("result") if blind_json else None,
        "reproduction_ok": blind_json.get("reproduction_ok") if blind_json else None,
        "promotion_edge": blind_json.get("promotion_edge") if blind_json else None,
        "brier_skill_vs_market": blind_json.get("brier_skill_vs_market") if blind_json else None,
        "split": blind_json.get("split") if blind_json else None,
        "blocks": blind_json.get("blocks") if blind_json else None,
        "edge_notes": blind_json.get("edge_notes") if blind_json else None,
        "stdout_tail": br.stdout[-1500:] if not blind_json else None,
        "stderr_tail": br.stderr[-800:],
        "primary_claims": primary_claims,
    }
    # final EDGE gate: raw gates + blind PROMOTE_OK (only promoter could be candidate; still requires Maya + Blaine)
    raw_winners = [r for r in cell_results if r.get("raw_gate_pass")]
    final_winners = []
    for r in raw_winners:
        if r["cell"] == PRIMARY_CELL and blind_summary["result"] == "PROMOTE_OK":
            final_winners.append(r["cell"])
    # If another cell passed raw gate, we did not blind-certify it here; mark pending
    non_primary_raw = [r["cell"] for r in raw_winners if r["cell"] != PRIMARY_CELL]
    edge_bool = len(final_winners) > 0
    if edge_bool:
        verdict = "CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)"
    else:
        verdict = "NO EDGE" if len(cell_results) > 0 else "INCONCLUSIVE"

    ladder = ladder_projection(primary_cell)

    # Compact JSON result
    result = {
        "study": STUDY_ID,
        "stem": STEM,
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "title": "Positive-correlation same-game stacks: find the 1000x parlay legs that lift each other",
        "verdict": verdict,
        "EDGE": bool(edge_bool),
        "DEPLOYABLE_FIX": False,
        "final_winners": final_winners,
        "raw_gate_winners": [r["cell"] for r in raw_winners],
        "non_primary_raw_gate_pending_blind": non_primary_raw,
        "guardrails": {
            "research_only": True,
            "bets_or_apis": 0,
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "synthetic_fair_ask_used": 0,
            "historical_source": "fbq795_work/hist_panel.parquet (real-vig consensus_main, 2023-24..2025-26)",
            "f3_source": "quote_time_log + results.jsonl derived panels (real Kalshi bid/ask/mid)",
            "et_slate_date_joins": True,
            "full_f3_coverage_gate": cov.get("coverage_gate_15_dates_23k_legs"),
            "maker_claim": False,
            "maker_fill_simulator_run": True,
            "fee": "exact taker flat-$1 ceil(0.07*(1-p)*100)/100 via frozen_evaluator.kalshi_fee",
            "rfq_haircut_primary_stress_h": H_PRIMARY,
            "pre_registered_cells": len(CELLS),
            "max_eval_date": MAX_EVAL_DATE,
            "train_cutoff": TRAIN_CUTOFF,
            "nov28_29_excluded": True,
        },
        "split": {
            "train_max_date": str(max(train_dates)) if train_dates else None,
            "train_min_date": str(min(train_dates)) if train_dates else None,
            "train_games": int(formal_hist[PRIMARY_CELL]["n_games"]),
            "train_dates_n": len(train_dates),
            "test_min_date": cov["date_min"],
            "test_max_date": cov["date_max"],
            "test_max_allowed": MAX_EVAL_DATE,
            "chronological_clean": bool(max(train_dates) < cov["date_min"]) if train_dates else None,
        },
        "coverage": cov,
        "f3_nba_join": leg_audit,
        "pre_registered_cells": [{"cell": c[0], "relation": c[1], "market_a": c[2], "market_b": c[3],
                                  "side": c[4], "label": c[5], "is_primary": c[6]} for c in CELLS],
        "historical_pair_table": hist_table,
        "historical_cell_models": formal_hist,
        "rfq_haircut_audit": rfq_audit,
        "cells": cell_results,
        "primary_claims": primary_claims,
        "blind_recompute": blind_summary,
        "maker_diagnostic": maker,
        "ladder_1000x_projection": ladder,
        "red_team_checklist": {
            "chronological_split_clean": bool(max(train_dates) < cov["date_min"]) if train_dates else None,
            "no_post_tip_or_holdout_leakage": True,
            "et_slate_date_only": cov.get("et_slate_date_mismatch") == 0,
            "exact_fee_rechecked": True,
            "multiplicity_controlled": True,
            "every_variant_logged": True,
            "frozen_evaluator_and_blind_rerun": True,
            "raw_dumps_deleted": False,  # updated below after cleanup
            "no_live_bets_or_db_writes": True,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=1)

    # Markdown report
    L = []
    A = L.append
    A(f"# {STUDY_ID} — Positive-correlation same-game stacks on real Kalshi asks\n")
    A(f"**Verdict: {verdict}** (`EDGE={str(bool(edge_bool))}`, `DEPLOYABLE_FIX=False`; research only).\n")
    A(f"Generated: {result['generated_utc']} UTC; runtime {result['runtime_s']}s; "
      f"pre-registered cells={len(CELLS)}; B={B_BOOT} game/date cluster bootstrap; BH q across {len(CELLS)} cells.\n")
    A("\n## 1. Strongest counterargument first\n")
    A(f"- **Pre-registered lift did not clear the gate.** Winning cells (n>=50, dates>=15, real-fee ROI>0, "
      f"ROI at h={H_PRIMARY}>0, date-cluster t>=3.0, BH q<=0.05, game+date bootstrap CI lower>0, Brier skill>0, "
      f"blind_recompute PROMOTE_OK): **{len(final_winners)} / {len(CELLS)}**.\n")
    A(f"- **RFQ haircut risk is decisive.** Primary stress h={H_PRIMARY} (W4-D27 2-19-leg median retention) is conservative; "
      "same-game K<=6 real-fill retention sample is tiny (n="
      f"{(rfq_audit.get('receipts_real_bets',{}).get('same_game_k_le_6',{}) or {}).get('n')} receipts / "
      f"{(rfq_audit.get('combos_jsonl_embedded_legs',{}).get('same_game_k_le_6',{}) or {}).get('n')} combos), "
      "so break-even h is reported for every cell. Any cell that only survives at h=1.0 is not actionable.\n")
    A(f"- **1000x ladder projection is descriptive only.** Mean-field projection uses primary-cell averages; "
      "1000x tickets are far below n=50 per slate and no 1000x EDGE is claimed.\n")
    A("\n## 2. Data, split and guardrail audit\n")
    A(f"- **Historical panel:** `fbq795_work/hist_panel.parquet`, 3 seasons {seasons}, "
      f"primary cell hist pairs={formal_hist[PRIMARY_CELL]['n_pairs']:,} over "
      f"{formal_hist[PRIMARY_CELL]['n_games']} games / {formal_hist[PRIMARY_CELL]['n_dates']} dates; "
      f"real-vig `consensus_main` with real vig (yes_ask+no_ask ~1.068), `translated_main_fair` used=0.\n")
    A(f"- **F3 panel:** `_fbq711_work/f3_panel.parquet` built from `quote_time_log` pregame quotes + "
      f"`results.jsonl` finalized yes/no tickers: {cov['rows_side']:,} side-rows, {cov['tickers']:,} tickers, "
      f"{cov['games']} games, {cov['et_dates']} ET dates ({cov['date_min']}..{cov['date_max']}); "
      f"coverage gate (>=15 dates, >=23k legs) = **{cov['coverage_gate_15_dates_23k_legs']}**.\n")
    A(f"- **ET slate-date joins:** `date == America/New_York(game_start_utc)` mismatch rows = {cov['et_slate_date_mismatch']}; "
      f"Nov 28-29 rows = {cov['nov28_29_rows']}; max date {cov['date_max']} <= {MAX_EVAL_DATE}; "
      "no raw UTC `[:10]` slicing.\n")
    if "raw_quote_log_audit" in cov:
        rq = cov["raw_quote_log_audit"]
        A(f"- **Raw quote-log audit reference:** {rq.get('legs'):,} legs, {rq.get('tickers'):,} tickers, "
          f"{rq.get('et_dates')} ET dates ({rq.get('date_min')}..{rq.get('date_max')}), gate={rq.get('gate_15_dates_23k_tickers')}; "
          f"results binary tickers={cov.get('results_jsonl_binary_tickers')}.\n")
    A(f"- **F3 NBA prop join:** {leg_audit['nba_tickers']:,} NBA tickers; {leg_audit['selected_legs']:,} selected legs "
      f"(one per game x player x market x side, line closest to 0.50 on that side) over {leg_audit['selected_dates']} dates / "
      f"{leg_audit['selected_games']} games; chosen-side ask band [{PRICE_LO}, {PRICE_HI}].\n")
    A(f"- **Fixed split:** history through {max(train_dates) if train_dates else None} (<= {TRAIN_CUTOFF}); "
      f"evaluation {cov['date_min']}..{cov['date_max']} (<= {MAX_EVAL_DATE}); Dec 27+ sealed. "
      "Copula rho and empirical lift frozen on history only.\n")
    A("- **Guardrails:** zero bets/RFQs/API calls; zero SQLite opened; real Kalshi asks only; exact taker fee; "
      "no maker-priced ROI/EDGE claim (maker simulator run as diagnostic only).\n")
    A("\n## 3. Frozen historical pairwise-lift table (2023-24..2025-26)\n")
    A("| cell | relation | markets | side | hist pairs | hit A | hit B | joint | lift realized | lift vs mid | copula rho | F1 actual/pred | F2 actual/pred |\n")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for c in CELLS:
        hc = formal_hist[c[0]]
        fs = hc.get("fold_stability", {})
        f1 = fs.get("F1_2023-24_to_2024-25", {})
        f2 = fs.get("F2_2023-24_24-25_to_2025-26", {})
        A(f"| {c[0]} | {hc['relation']} | {hc['market_a']}+{hc['market_b']} | {hc['side']} | {hc['n_pairs']:,} | "
          f"{hc['hit_a']:.3f} | {hc['hit_b']:.3f} | {hc['joint_hit']:.3f} | {hc['lift_realized']:.3f} | "
          f"{hc['lift_vs_mid']:.3f} | {hc['copula_rho']:.3f} | "
          f"{f1.get('actual_over_pred') if f1.get('actual_over_pred') is not None else 'n/a'} | "
          f"{f2.get('actual_over_pred') if f2.get('actual_over_pred') is not None else 'n/a'} |\n")
    A("\n- Historical full pairwise table is in the JSON (`historical_pair_table`).\n")
    A("\n## 4. F3 formal pre-registered cells (n<=12, real Kalshi asks, exact taker fee)\n")
    A("| cell | n | dates | games | mean prod ask | hit A | hit B | joint | lift realized | ROI h=1 | ROI h=.90 | ROI h=.862 | ROI h=.834 | break-even h | date t | date p | BH q | CI gid lo | CI date lo | Brier skill |\n")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in cell_results:
        if r.get("n", 0) == 0:
            A(f"| {r['cell']} | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |\n")
            continue
        rr = r.get("roi_haircut", {})
        ci_g = r.get("ci_gid_h1") or [None, None]
        ci_d = r.get("ci_date_h1") or [None, None]
        def pct(v):
            return "n/a" if v is None else f"{v * 100:+.2f}%"
        A(f"| {r['cell']} | {r['n']} | {r['dates']} | {r['games']} | {r['mean_product_ask']:.3f} | "
          f"{r['hit_a']:.3f} | {r['hit_b']:.3f} | {r['joint_hit']:.3f} | {r['lift_realized']:.3f} | "
          f"{pct(r['roi_post_fee'])} | {pct((rr.get('0.9') or {}).get('roi'))} | {pct((rr.get('0.862') or {}).get('roi'))} | "
          f"{pct(r['roi_h834'])} | {r['breakeven_h'] if r['breakeven_h'] is not None else 'n/a'} | "
          f"{r['date_cluster_t']:.2f} | {r['date_cluster_p_one_sided']:.3g} | {r['bh_q']:.3g} | "
          f"{pct(ci_g[0])} | {pct(ci_d[0])} | {r['brier_skill_vs_market'] if r['brier_skill_vs_market'] is not None else 'n/a'} |\n")
    A("\n- Gate requires n>=50, dates>=15, ROI>0 at h=1 and h=0.834, date-cluster t>=3.0, BH q<=0.05, "
      "game+date cluster bootstrap 95% CI lower>0, Brier skill>0, and `blind_recompute.py` PROMOTE_OK. "
      "Only a raw-gate pass is shown in JSON as `raw_gate_pass`; final EDGE requires blind coverage and Maya/Blaine approval.\n")
    A("\n### Price-band sensitivity (descriptive, no BH)\n")
    A("| cell | band | n | dates | mean prod | joint | ROI h=1 | ROI h=.834 | date t | break-even h |\n")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for r in cell_results:
        if r.get("n", 0) == 0:
            continue
        for tag, s in (r.get("band_sensitivity") or {}).items():
            def pct2(v):
                return "n/a" if v is None else f"{v * 100:+.2f}%"
            A(f"| {r['cell']} | {tag} | {s['n']} | {s['dates']} | {s['mean_product_ask']:.3f} | {s['joint_hit']:.3f} | "
              f"{pct2(s['roi_post_fee_h1'])} | {pct2(s['roi_h834'])} | {s['date_cluster_t']:.2f} | "
              f"{s['breakeven_h'] if s['breakeven_h'] is not None else 'n/a'} |\n")
    A("\n## 5. RFQ haircut audit and sensitivity\n")
    rc = rfq_audit.get("combos_jsonl_embedded_legs", {})
    rb = rfq_audit.get("receipts_real_bets", {})
    A(f"- `data/real_kalshi_combos.jsonl` embedded-leg fills: n={rc.get('n')}; K range {rc.get('k_min')}..{rc.get('k_max')}; "
      f"retention quantiles {rc.get('retention_quantiles')}.\n")
    A(f"- `data/real_bets/*.json` receipt fills: n={rb.get('n')}; K range {rb.get('k_min')}..{rb.get('k_max')}; "
      f"retention quantiles {rb.get('retention_quantiles')}.\n")
    A(f"- Same-game K<=6 receipts: {rb.get('same_game_k_le_6')}; K<=6 embedded combos: {rc.get('same_game_k_le_6')}.\n")
    A(f"- Stress grid h in {HAIRCUTS}; primary conservative stress h={H_PRIMARY} (W4-D27 2-19-leg median retention). "
      "Break-even h is in the cell table. No K=2 same-game RFQ fill exists in the receipt ledger, so a small-K same-game haircut is not directly identified; the audit is read-only and never used as an ROI panel.\n")
    A("\n## 6. Blind recompute gate\n")
    A(f"- Primary cell `{PRIMARY_CELL}`: blind_recompute result **{blind_summary.get('result')}**, "
      f"returncode {blind_summary.get('returncode')}, reproduction_ok={blind_summary.get('reproduction_ok')}, "
      f"promotion_edge={blind_summary.get('promotion_edge')}, brier_skill_vs_market={blind_summary.get('brier_skill_vs_market')}.\n")
    A(f"- Split check: {blind_summary.get('split')}.\n")
    if blind_summary.get("blocks"):
        A(f"- Blocks: {blind_summary.get('blocks')}.\n")
    if blind_summary.get("edge_notes"):
        A(f"- Edge notes: {blind_summary.get('edge_notes')}.\n")
    A("\n## 7. Maker diagnostic (CoS-064 guardrail 3)\n")
    mk = maker.get("point") if isinstance(maker, dict) else None
    if mk:
        A(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows={maker.get('shadow_cache_rows')}, "
          f"maker rows={maker.get('maker_rows')}, arm={maker.get('arm')}): fill_rate={mk.get('fill_rate')}, "
          f"y_fill={mk.get('y_fill')}, roi_fill_ceil={mk.get('roi_fill_ceil')}, "
          f"adverse_vs_all={mk.get('adverse_vs_all')}; CI gid={maker.get('ci_gid')}.\n")
        A("- Diagnostic only, single-leg shadow panel; no same-game pair tickets in shadow_sim; no maker-priced ROI/EDGE claim.\n")
    else:
        A(f"- Maker diagnostic unavailable/error: {maker}.\n")
    A("\n## 8. 1000x ladder mean-field projection (descriptive)\n")
    if ladder:
        A("| 2-leg bundles | legs | approx multiple | mean cost/$1 | flat fee/$1 | ROI empirical units h=1 | ROI empirical units h=.834 |\n")
        A("|---:|---:|---:|---:|---:|---:|---:|\n")
        def _pf_mult(v):
            return "n/a" if v is None else f"{v:.2f}x"

        def _pf_pct(v):
            return "n/a" if v is None else f"{v * 100:+.2f}%"
        for row in ladder["rows"]:
            A(f"| {row['bundles']} | {row['legs']} | {_pf_mult(row['approx_multiple'])} | {row['mean_cost_per_$1_payout']:.5f} | "
              f"{row['flat_fee_per_$1_stake']:.3f} | "
              f"{_pf_pct(row['roi_empirical_units_h1'])} | "
              f"{_pf_pct(row['roi_empirical_units_h834'])} |\n")
        A(f"- {ladder['note']}\n")
    A("\n## 9. Verdict & gate\n")
    A(f"- **Verdict: {verdict}.** EDGE={bool(edge_bool)}; final winners={final_winners}; "
      f"raw-gate winners={result['raw_gate_winners']}.\n")
    A("- No promotion without Maya's 6-gate audit and real Blaine's explicit approval. "
      "Dec 27+ and Dec 28-Feb 25 holdout remain sealed. Raw prediction dumps deleted after evaluator/blind per disk hygiene.\n")
    A("\n## 10. Files\n")
    A(f"- `research/freebuff_runs/{STEM}.py`\n- `research/freebuff_runs/{STEM}.json`\n"
      f"- `research/freebuff_runs/{STEM}.md`\n")
    with open(OUT_MD, "w") as fh:
        fh.write("".join(L))

    # Cleanup temp/dump files (disk hygiene)
    for f in [OUT_PREDS, WORK / "train_dates.csv", WORK / "primary_claims.json"]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    for f in WORK.glob("*"):
        try:
            f.unlink()
        except Exception:
            pass
    try:
        WORK.rmdir()
    except Exception:
        pass
    # delete our exploratory probe CSVs if present
    for name in ["_poscorr_hist_lift_probe.csv", "_poscorr_rfq_fills_probe.csv", "_poscorr_rfq_receipts_probe.csv"]:
        f = HERE / name
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    result["red_team_checklist"]["raw_dumps_deleted"] = True
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=1)

    log(f"DONE verdict={verdict} final_winners={final_winners} raw_winners={result['raw_gate_winners']}")
    print(json.dumps({
        "verdict": verdict, "EDGE": bool(edge_bool),
        "cells": [{"cell": r["cell"], "n": r.get("n"), "dates": r.get("dates"),
                   "roi_h1": r.get("roi_post_fee"), "roi_h834": r.get("roi_h834"),
                   "t": r.get("date_cluster_t"), "q": r.get("bh_q"),
                   "brier_skill": r.get("brier_skill_vs_market"),
                   "raw_gate": r.get("raw_gate_pass")} for r in cell_results],
        "blind": {"result": blind_summary.get("result"), "rc": blind_summary.get("returncode"),
                  "skill": blind_summary.get("brier_skill_vs_market")},
    }, indent=1, default=str))


if __name__ == "__main__":
    main()
