#!/usr/bin/env python3
"""FBQ-647: Correlation-Penalized Submodular Parlay Optimizer.

Ticket-assembly breakthrough: formalize multi-leg ticket construction as a
correlation-penalized optimization over a slate's candidate legs, penalizing
shared-game downside co-busts while rewarding exact arithmetic containment
(PTS >= L_pts implied by 3PM >= L_tpm when L_pts <= 3*L_tpm) and positive
correlation under the H29 RFQ cut (1.0854), benchmarking OOS log-wealth and
catastrophic wipeout rate on F1/F2/F3 against naive independent selection and
the mandatory dual baseline (B1 real-vig market close; Kalshi mid on F3).

Research only. Read-only inputs. Zero live wiring, zero SQLite writes, no bets,
no trading APIs, no secrets, no git commit/push. All outputs stay under
research/freebuff_runs/.

Guardrails (CoS-064 / CoS-088):
- translated_main_fair (fair == ask) rows are banned from every claim.
- ET slate_date = UTC -> America/New_York; full 15+ date Dec-2026 F3 gate.
- Any maker arm uses maker_fill_simulator.py fill-conditional simulation and
  is diagnostic only (shadow cache has <15 ET dates).
- Every correlation-aware claim also reports the constant-correlation OOS
  baseline and fair-correlation-priced ROI (CoS-088).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr, ndtri

T0 = time.time()
STUDY = "FBQ-647"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq647_strat_submodular_correlation_penalized_parlay_optimizer"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
TMP_PREDS = HERE / "_fbq647_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq647_tmp_claim.json"
TMP_EVAL = HERE / "_fbq647_tmp_eval.json"

SEED = 6472026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
RFQ_CUT_CONST = 1.0854
F_STAKE = 0.02
C_FULL = 0.05
CAND_CAP = 16
M_TICKETS = 4
LAMBDA_PRIMARY = 1.0
SENS_LAMBDAS = [0.0, 2.0]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")

FORMAL_CELLS = [
    "OPT_K2_YES", "OPT_K2_NO", "OPT_K3_YES", "OPT_K3_NO", "OPT_K3_MIX",
    "NAIVE_K2_YES", "NAIVE_K2_NO", "NAIVE_K3_YES", "NAIVE_K3_NO",
    "CONTAIN_K2_YES", "CONTAIN_K2_NO",
]
SENS_CELLS = []
for _k in (2, 3):
    for _s in ("YES", "NO"):
        for _lam in SENS_LAMBDAS:
            SENS_CELLS.append(f"OPT_K{_k}_{_s}_L{int(round(_lam * 10)):02d}")
ALL_TICKET_CELLS = FORMAL_CELLS + SENS_CELLS

# pair geometry codes
GEOM_SAME_PLAYER = 0
GEOM_SAME_TEAM = 1
GEOM_SAME_GAME_OPP = 2
GEOM_SAME_GAME_OTHER = 3
GEOM_CROSS_GAME = 4
GEOM_NAMES = {0: "same_player", 1: "same_team", 2: "same_game_opp",
              3: "same_game_other", 4: "cross_game"}
RHO_GRID = np.round(np.arange(-0.50, 0.81, 0.05), 4)

# Gauss-Legendre nodes for bivariate/trivariate Gaussian copula quadrature
GL_T, GL_W = np.polynomial.legendre.leggauss(24)
GL_T = 0.5 * (GL_T + 1.0)
GL_W = 0.5 * GL_W
GL_N = len(GL_T)
GL_L = 10.0


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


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
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, np.ndarray):
        return [safe_json(v) for v in o.tolist()]
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
FEE = F550.taker_fee
OffsetLogitInt = F622.OffsetLogitInt


# --------------------------------------------------------------------------- #
# Gaussian copula probabilities (exact bivariate; accurate trivariate)
# --------------------------------------------------------------------------- #
def bvn_surv(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-7, 1.0 - 1e-7)
    v = np.clip(np.asarray(v, float), 1e-7, 1.0 - 1e-7)
    u, v = np.broadcast_arrays(u, v)
    shape = u.shape
    rho_a = np.asarray(rho, float)
    if rho_a.ndim == 0:
        rho_a = np.full(shape, float(rho_a))
    else:
        rho_a = np.broadcast_to(rho_a, shape)
    u = u.ravel()
    v = v.ravel()
    rho_a = np.clip(rho_a.ravel(), -0.85, 0.85)
    a = ndtri(u)
    b = ndtri(v)
    s = np.sqrt(np.maximum(1.0 - rho_a * rho_a, 1e-8))
    z = a[:, None] + GL_L * GL_T[None, :]
    integ = (np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
             * ndtr((rho_a[:, None] * z - b[:, None]) / s[:, None]))
    D = GL_L * (integ @ GL_W)
    return np.clip(D.reshape(shape), 0.0, 1.0)


def gauss3_vec(p1, p2, p3, r12, r13, r23):
    p1 = np.clip(np.asarray(p1, float), 1e-7, 1.0 - 1e-7)
    p2 = np.clip(np.asarray(p2, float), 1e-7, 1.0 - 1e-7)
    p3 = np.clip(np.asarray(p3, float), 1e-7, 1.0 - 1e-7)
    p1, p2, p3, r12, r13, r23 = np.broadcast_arrays(
        p1, p2, p3,
        np.clip(np.asarray(r12, float), -0.85, 0.85),
        np.clip(np.asarray(r13, float), -0.85, 0.85),
        np.clip(np.asarray(r23, float), -0.85, 0.85))
    shape = p1.shape
    p1, p2, p3 = p1.ravel(), p2.ravel(), p3.ravel()
    r12, r13, r23 = r12.ravel(), r13.ravel(), r23.ravel()
    a1 = ndtri(1.0 - p1)
    a2 = ndtri(1.0 - p2)
    a3 = ndtri(1.0 - p3)
    z = a1[:, None] + GL_L * GL_T[None, :]
    s12 = np.sqrt(np.maximum(1.0 - r12 * r12, 1e-8))
    s13 = np.sqrt(np.maximum(1.0 - r13 * r13, 1e-8))
    b2 = (a2[:, None] - r12[:, None] * z) / s12[:, None]
    b3 = (a3[:, None] - r13[:, None] * z) / s13[:, None]
    rho_c = np.clip((r23 - r12 * r13) / np.maximum(s12 * s13, 1e-8), -0.85, 0.85)
    phi = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    bv = bvn_surv(ndtr(b2).ravel(), ndtr(b3).ravel(),
                  np.repeat(rho_c, GL_N)).reshape(z.shape)
    out = GL_L * ((phi * bv) @ GL_W)
    return np.clip(out.reshape(shape), 1e-6, 1.0 - 1e-6)


def fit_copula_rho_grid(pA, pB, y, grid=RHO_GRID):
    pA = np.clip(np.asarray(pA, float), 1e-5, 1.0 - 1e-5)
    pB = np.clip(np.asarray(pB, float), 1e-5, 1.0 - 1e-5)
    y = np.asarray(y, float)
    u = 1.0 - pA
    v = 1.0 - pB
    best = (1e18, 0.0)
    for rho in grid:
        p = np.clip(bvn_surv(u, v, float(rho)), 1e-6, 1.0 - 1e-6)
        ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
        if ll < best[0]:
            best = (ll, float(rho))
    return best[1], best[0]


def fit_calib(q, y):
    q = np.clip(np.asarray(q, float), 0.01, 0.99)
    y = np.asarray(y, float)
    z = logit(q)
    ok = np.isfinite(z) & np.isfinite(y)
    z, y = z[ok], y[ok]
    if len(y) < 50:
        return {"a": 0.0, "b": 1.0, "n": int(len(y))}

    def obj(theta):
        a, b = theta[0], theta[1]
        eta = a + b * z
        loss = (np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * 1e-3 * (a * a + (b - 1.0) ** 2))
        sig = expit(eta)
        g0 = float(np.sum(sig - y) + 1e-3 * a)
        g1 = float(np.sum((sig - y) * z) + 1e-3 * (b - 1.0))
        return float(loss), np.array([g0, g1])

    res = minimize(obj, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B")
    return {"a": float(res.x[0]), "b": float(res.x[1]), "n": int(len(y))}


def apply_calib(q, cal):
    q = np.clip(np.asarray(q, float), 0.01, 0.99)
    return np.clip(expit(cal["a"] + cal["b"] * logit(q)), 1e-4, 1.0 - 1e-4)


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
def load_hist_legs():
    con = duckdb.connect()
    legs = []
    # NBA real-vig consensus_main (all 4 main-line prop markets)
    q_nba = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, CAST(line AS DOUBLE) line, pid, team, opp,
                   posg_pf AS posg, CAST(date_et AS VARCHAR) date_et, CAST(season AS VARCHAR) season
            FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season,
               substr(CAST(l.date AS VARCHAR), 1, 10) date, l.entity player,
               l.market, CAST(l.line AS DOUBLE) line, upper(CAST(l.side AS VARCHAR)) side,
               CAST(l.fair AS DOUBLE) market_p, CAST(l.ask AS DOUBLE) ask,
               CAST(l.hit AS DOUBLE) hit, b.pid, b.team, b.opp, b.posg,
               'NBA' sport, l.price_source
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat
              AND CAST(l.line AS DOUBLE)=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm','reb','ast')
    """
    d = con.execute(q_nba).fetchdf()
    if len(d):
        legs.append(d)

    # NFL real-vig book_contract (receptions + receiving yards)
    q_nfl = f"""
        WITH c AS (
            SELECT gid, pid, market, CAST(line AS DOUBLE) line, player,
                   CAST(date AS VARCHAR) date, CAST(season AS VARCHAR) season
            FROM read_parquet('{HERE / 'fs_nfl_contracts_features.parquet'}')
        ),
        t AS (
            SELECT gid, pid, any_value(team) team, any_value(opponent) opp
            FROM read_parquet('{HERE / 'fs_nfl_dataset.parquet'}')
            GROUP BY gid, pid
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season,
               substr(CAST(l.date AS VARCHAR), 1, 10) date, l.entity player,
               l.market, CAST(l.line AS DOUBLE) line, upper(CAST(l.side AS VARCHAR)) side,
               CAST(l.fair AS DOUBLE) market_p, CAST(l.ask AS DOUBLE) ask,
               CAST(l.hit AS DOUBLE) hit, c.pid, t.team, t.opp, '' posg,
               'NFL' sport, l.price_source
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        LEFT JOIN c ON l.gid=c.gid AND lower(trim(l.entity))=lower(trim(c.player))
                   AND l.market=c.market AND CAST(l.line AS DOUBLE)=c.line
        LEFT JOIN t ON l.gid=t.gid AND c.pid=t.pid
        WHERE l.sport='NFL' AND l.price_source='book_contract'
          AND l.market IN ('player_receptions','player_reception_yds') AND l.alt_dist=0.0
    """
    d = con.execute(q_nfl).fetchdf()
    if len(d):
        legs.append(d)

    # NHL real-vig book_contract (points + shots on goal)
    q_nhl = f"""
        WITH c AS (
            SELECT gid, pid, market, CAST(line AS DOUBLE) line, player,
                   CAST(date AS VARCHAR) date, CAST(season AS VARCHAR) season
            FROM read_parquet('{HERE / 'fs_nhl_contracts_features.parquet'}')
        ),
        t AS (
            SELECT gid, pid, any_value(team) team, any_value(opp) opp
            FROM read_parquet('{HERE / 'fs_nhl_dataset.parquet'}')
            GROUP BY gid, pid
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season,
               substr(CAST(l.date AS VARCHAR), 1, 10) date, l.entity player,
               l.market, CAST(l.line AS DOUBLE) line, upper(CAST(l.side AS VARCHAR)) side,
               CAST(l.fair AS DOUBLE) market_p, CAST(l.ask AS DOUBLE) ask,
               CAST(l.hit AS DOUBLE) hit, c.pid, t.team, t.opp, '' posg,
               'NHL' sport, l.price_source
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        LEFT JOIN c ON l.gid=c.gid AND lower(trim(l.entity))=lower(trim(c.player))
                   AND l.market=c.market AND CAST(l.line AS DOUBLE)=c.line
        LEFT JOIN t ON l.gid=t.gid AND c.pid=t.pid
        WHERE l.sport='NHL' AND l.price_source='book_contract'
          AND l.market IN ('player_points','player_shots_on_goal') AND l.alt_dist=0.0
    """
    d = con.execute(q_nhl).fetchdf()
    if len(d):
        legs.append(d)

    # NCAAB real-vig book_game_contract (moneyline/spread/total)
    q_ncaab = f"""
        SELECT DISTINCT gid, CAST(season AS VARCHAR) season,
               substr(CAST(date AS VARCHAR), 1, 10) date, entity player,
               market, CAST(line AS DOUBLE) line, upper(CAST(side AS VARCHAR)) side,
               CAST(fair AS DOUBLE) market_p, CAST(ask AS DOUBLE) ask,
               CAST(hit AS DOUBLE) hit, entity pid, '' team, '' opp, '' posg,
               'NCAAB' sport, price_source
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}')
        WHERE sport='NCAAB' AND price_source='book_game_contract'
          AND market IN ('moneyline','spread','total')
    """
    d = con.execute(q_ncaab).fetchdf()
    if len(d):
        legs.append(d)
    con.close()

    df = pd.concat(legs, ignore_index=True)
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["side"] = df["side"].astype(str).str.upper()
    for c in ["line", "market_p", "ask", "hit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["side"].isin(["YES", "NO"])].copy()
    df = df[df["pid"].notna()].copy()
    df["pid"] = df["pid"].astype(str)
    df["player"] = df["player"].astype(str)
    df["team"] = df["team"].fillna("").astype(str)
    df["opp"] = df["opp"].fillna("").astype(str)
    df["posg"] = df["posg"].fillna("").astype(str)
    df = df[df["date"].str[5:10].isin(NOV_EXCL) == False].copy()
    df = df[df["market_p"].between(0.01, 0.99) & df["ask"].between(0.01, 0.99)
            & df["hit"].isin([0.0, 1.0])].copy()
    df = df.drop_duplicates(["sport", "season", "gid", "pid", "market", "side"]).reset_index(drop=True)
    df["hit"] = df["hit"].astype(float)
    return df


def load_f3_legs():
    log("loading F3 real Kalshi asks (quote_time_log + results.jsonl, ET slate_date)")
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    entry = F622.load_f3_nba_legs(con)
    con.close()
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    long, cov = F622.match_f3_to_box(entry, raw_pg)
    cov = dict(cov or {})
    cov["settled_et_dates_dec"] = int(dec_meta["date"].nunique())
    cov["settled_valid_ticker_sides_dec"] = int(len(valid_dec))
    cov["settled_valid_tickers_dec"] = int(valid_dec["ticker"].nunique())
    cov["settled_tickers"] = int(meta["ticker"].nunique())
    cov["quote_files"] = int(len(glob.glob(QUOTE_GLOB)))
    cov["entry_ticker_sides"] = int(len(entry))
    cov["entry_dates"] = int(entry["date"].nunique()) if len(entry) else 0
    cov["full_f3_coverage_gate"] = bool(
        cov["settled_et_dates_dec"] >= 15 and
        cov["settled_valid_tickers_dec"] >= 23000 and
        len(long) >= 23000 and long["date"].nunique() >= 15)
    if len(long) == 0:
        return long, cov
    long = long[long["is_main"].astype(bool)].copy()
    df = pd.DataFrame({
        "sport": "NBA",
        "season": "2026-27",
        "date": long["date"].astype(str).str[:10],
        "gid": long["gid"].astype(str),
        "pid": long["pid"].astype(str),
        "player": long["player"].astype(str),
        "team": long["team"].fillna("").astype(str),
        "opp": long["opp"].fillna("").astype(str),
        "posg": long["posg"].fillna("").astype(str),
        "market": long["market"].astype(str),
        "side": long["side"].astype(str).str.upper(),
        "line": pd.to_numeric(long["line"], errors="coerce"),
        "market_p": pd.to_numeric(long["devig_fair"], errors="coerce"),
        "ask": pd.to_numeric(long["ask"], errors="coerce"),
        "mid": pd.to_numeric(long["mid"], errors="coerce"),
        "hit": pd.to_numeric(long["y"], errors="coerce"),
        "price_source": "kalshi_real_ask_mid",
        "ticker": long["ticker"].astype(str),
    })
    df = df[df["side"].isin(["YES", "NO"])].copy()
    df = df[df["market_p"].between(0.01, 0.99) & df["ask"].between(0.02, 0.98)
            & df["mid"].between(0.01, 0.99) & df["hit"].isin([0.0, 1.0])].copy()
    df = df[df["date"].str[5:10].isin(NOV_EXCL) == False].copy()
    df = df.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    df["hit"] = df["hit"].astype(float)
    cov["legs_matched_total"] = int(cov.get("long_side_rows", len(long)))
    cov["legs_analyzed_main"] = int(len(df))
    cov["legs"] = int(cov.get("long_side_rows", len(long)))
    return df, cov


# --------------------------------------------------------------------------- #
# Pair geometry / containment helpers
# --------------------------------------------------------------------------- #
def pair_geom_codes(gid_a, pid_a, team_a, gid_b, pid_b, team_b):
    same_gid = (gid_b == gid_a)
    same_pid = same_gid & (pid_b == pid_a)
    ta = str(team_a or "")
    tb = np.asarray(team_b, dtype=object)
    same_team = same_gid & (~same_pid) & (ta != "") & (tb == ta)
    opp = same_gid & (~same_pid) & (~same_team) & (ta != "") & (tb != "") & (tb != ta)
    geom = np.where(~same_gid, GEOM_CROSS_GAME,
                    np.where(same_pid, GEOM_SAME_PLAYER,
                             np.where(same_team, GEOM_SAME_TEAM,
                                      np.where(opp, GEOM_SAME_GAME_OPP, GEOM_SAME_GAME_OTHER))))
    return geom.astype(int)


def containment_anchor(a, cand_gid, cand_pid, cand_team, cand_market, cand_side,
                       cand_line, cand_p, a_p, a_sport):
    n = len(cand_gid)
    if str(a_sport) != "NBA":
        z = np.zeros(n, dtype=bool)
        return z, np.full(n, a_p)
    base = ((cand_gid == a["gid"]) & (cand_pid == a["pid"]) &
            (cand_side == a["side"]) & (np.asarray([str(a_sport)]) == "NBA"))
    mkt_pair = (((a["market"] == "pts") & (cand_market == "tpm")) |
                ((a["market"] == "tpm") & (cand_market == "pts")))
    a_pts = (a["market"] == "pts")
    lpts = np.where(a_pts, float(a["line"]), cand_line)
    ltpm = np.where(a["market"] == "tpm", float(a["line"]), cand_line)
    cond = lpts <= 3.0 * ltpm + 1e-9
    mask = base & mkt_pair & cond
    if a["side"] == "YES":
        # 3PM >= ltpm implies PTS >= lpts -> joint = P(TPM leg)
        exact = np.where(a["market"] == "tpm", a_p, cand_p)
    else:
        # PTS < lpts implies 3PM < ltpm -> joint = P(PTS leg loses)
        exact = np.where(a["market"] == "pts", a_p, cand_p)
    return mask, np.clip(exact, 1e-6, 1.0 - 1e-6)


def pair_joint_anchor(a_idx, cand_idx, A, rho_tbl, sport, mode="opt"):
    """Vectorized joint hit prob + co-bust excess for fixed anchor vs candidates."""
    p_a = A["p"][a_idx]
    p_c = A["p"][cand_idx]
    if mode == "naive":
        pj = np.clip(p_a * p_c, 1e-6, 1.0 - 1e-6)
        ex = np.zeros(len(cand_idx), dtype=float)
        mask = np.zeros(len(cand_idx), dtype=bool)
        rho = np.zeros(len(cand_idx), dtype=float)
        return pj, ex, mask, pj, rho, np.zeros(len(cand_idx), dtype=bool)
    geom = pair_geom_codes(A["gid"][a_idx], A["pid"][a_idx], A["team"][a_idx],
                           A["gid"][cand_idx], A["pid"][cand_idx], A["team"][cand_idx])
    same_side = (A["side"][cand_idx] == A["side"][a_idx]).astype(int)
    rho = rho_tbl[geom, same_side] if isinstance(rho_tbl, np.ndarray) else np.zeros(len(cand_idx))
    mask, exact = containment_anchor(
        a={"gid": A["gid"][a_idx], "pid": A["pid"][a_idx], "market": A["market"][a_idx],
           "side": A["side"][a_idx], "line": A["line"][a_idx]},
        cand_gid=A["gid"][cand_idx], cand_pid=A["pid"][cand_idx], cand_team=A["team"][cand_idx],
        cand_market=A["market"][cand_idx], cand_side=A["side"][cand_idx],
        cand_line=A["line"][cand_idx], cand_p=p_c, a_p=p_a, a_sport=sport)
    cop = bvn_surv(1.0 - p_a, 1.0 - p_c, rho)
    pj = np.where(mask, exact, cop)
    pj = np.clip(pj, 1e-6, 1.0 - 1e-6)
    both_lose = np.clip(1.0 - p_a - p_c + pj, 0.0, 1.0)
    excess = np.maximum(both_lose - (1.0 - p_a) * (1.0 - p_c), 0.0)
    stricter_is_a = np.zeros(len(cand_idx), dtype=bool)
    return pj, excess, mask, exact, rho, stricter_is_a


def triple_joint_fixed(i, j, cand_idx, A, rho_tbl, sport, mode="opt"):
    p_i = A["p"][i]
    p_j = A["p"][j]
    p_c = A["p"][cand_idx]
    if mode == "naive":
        return np.clip(p_i * p_j * p_c, 1e-6, 1.0 - 1e-6), np.zeros(len(cand_idx), dtype=float)
    # fixed pair i,j
    pij = pair_joint_anchor(i, np.array([j], dtype=int), A, rho_tbl, sport, mode)
    p_ij_s = float(pij[0][0])
    ex_ij_s = float(pij[1][0])
    mask_ij_s = bool(pij[2][0])
    rho_ij_s = float(pij[4][0])
    # pairs i-cand and j-cand
    p_ik, ex_ik, mask_ik, exact_ik, rho_ik, _ = pair_joint_anchor(i, cand_idx, A, rho_tbl, sport, mode)
    p_jk, ex_jk, mask_jk, exact_jk, rho_jk, _ = pair_joint_anchor(j, cand_idx, A, rho_tbl, sport, mode)
    if mask_ij_s:
        if A["side"][i] == "YES":
            stricter_i = (A["market"][i] == "tpm")
        else:
            stricter_i = (A["market"][i] == "pts")
        p_trip = p_ik if stricter_i else p_jk
    else:
        p_trip = gauss3_vec(p_i, p_j, p_c, rho_ij_s, rho_ik, rho_jk)
        if mask_ik.any():
            if A["side"][i] == "YES":
                stricter_i = (A["market"][i] == "tpm")
            else:
                stricter_i = (A["market"][i] == "pts")
            rep = p_ij_s if stricter_i else p_jk
            p_trip = np.where(mask_ik, rep, p_trip)
        if mask_jk.any():
            if A["side"][j] == "YES":
                stricter_j = (A["market"][j] == "tpm")
            else:
                stricter_j = (A["market"][j] == "pts")
            rep = p_ij_s if stricter_j else p_ik
            p_trip = np.where(mask_jk, rep, p_trip)
    p_trip = np.clip(p_trip, 1e-6, 1.0 - 1e-6)
    penalty = ex_ij_s + ex_ik + ex_jk
    return p_trip, penalty


# --------------------------------------------------------------------------- #
# Pair sample builder (for correlation fitting + creative WF tests)
# --------------------------------------------------------------------------- #
def build_pair_samples(legs, rng, cap_gid=10, cap_date=30, max_out=30000):
    if len(legs) == 0:
        return pd.DataFrame()
    rows = []
    legs = legs.reset_index(drop=True)
    gid_arr = legs["gid"].astype(str).to_numpy()
    pid_arr = legs["pid"].astype(str).to_numpy()
    team_arr = legs["team"].astype(str).to_numpy()
    date_arr = legs["date"].astype(str).to_numpy()
    sport_arr = legs["sport"].astype(str).to_numpy()
    season_arr = legs["season"].astype(str).to_numpy()
    market_arr = legs["market"].astype(str).to_numpy()
    side_arr = legs["side"].astype(str).to_numpy()
    line_arr = legs["line"].to_numpy(float)
    q_arr = legs["market_p"].to_numpy(float)
    ask_arr = legs["ask"].to_numpy(float)
    hit_arr = legs["hit"].to_numpy(float)

    def add_pair(ia, ib, pair_kind):
        rows.append((int(ia), int(ib)))

    # 1) same player (different markets, both sides allowed)
    df_idx = legs.groupby(["gid", "pid"], sort=False).indices
    for key, idxs in df_idx.items():
        if len(idxs) < 2:
            continue
        combos = []
        for x in range(len(idxs)):
            for y in range(x + 1, len(idxs)):
                ia, ib = idxs[x], idxs[y]
                if market_arr[ia] == market_arr[ib]:
                    continue
                combos.append((ia, ib))
        if not combos:
            continue
        if len(combos) > 6:
            take = rng.choice(len(combos), size=6, replace=False)
            combos = [combos[k] for k in take]
        for ia, ib in combos:
            add_pair(int(ia), int(ib), "same_player")

    # 2) same game (different players)
    gid_idx = legs.groupby("gid", sort=False).indices
    for key, idxs in gid_idx.items():
        if len(idxs) < 2:
            continue
        seen = 0
        for _ in range(cap_gid * 3):
            if seen >= cap_gid:
                break
            ia = int(idxs[rng.integers(0, len(idxs))])
            ib = int(idxs[rng.integers(0, len(idxs))])
            if ia == ib or pid_arr[ia] == pid_arr[ib]:
                continue
            add_pair(ia, ib, "same_game")
            seen += 1

    # 3) cross game same slate date
    date_idx = legs.groupby("date", sort=False).indices
    for key, idxs in date_idx.items():
        if len(idxs) < 2:
            continue
        seen = 0
        for _ in range(cap_date * 3):
            if seen >= cap_date:
                break
            ia = int(idxs[rng.integers(0, len(idxs))])
            ib = int(idxs[rng.integers(0, len(idxs))])
            if ia == ib or gid_arr[ia] == gid_arr[ib]:
                continue
            add_pair(ia, ib, "cross_game")
            seen += 1

    if not rows:
        return pd.DataFrame()
    arr = np.asarray(rows, dtype=int)
    ia = arr[:, 0]
    ib = arr[:, 1]
    out = pd.DataFrame({
        "sport": sport_arr[ia], "season": season_arr[ia], "date": date_arr[ia],
        "gid": gid_arr[ia], "gidB": gid_arr[ib],
        "pidA": pid_arr[ia], "pidB": pid_arr[ib],
        "teamA": team_arr[ia], "teamB": team_arr[ib],
        "marketA": market_arr[ia], "marketB": market_arr[ib],
        "sideA": side_arr[ia], "sideB": side_arr[ib],
        "lineA": line_arr[ia], "lineB": line_arr[ib],
        "qA": q_arr[ia], "qB": q_arr[ib],
        "askA": ask_arr[ia], "askB": ask_arr[ib],
        "hitA": hit_arr[ia], "hitB": hit_arr[ib],
    })
    if len(out) > max_out:
        take = rng.choice(len(out), size=max_out, replace=False)
        out = out.iloc[np.sort(take)].reset_index(drop=True)
    out["same_side"] = (out["sideA"] == out["sideB"])
    out["same_gid"] = (out["gid"] == out["gidB"])
    out["same_pid"] = out["same_gid"] & (out["pidA"] == out["pidB"])
    out["same_team"] = (out["same_gid"] & (~out["same_pid"]) &
                        (out["teamA"] != "") & (out["teamA"] == out["teamB"]))
    out["opp_team"] = (out["same_gid"] & (~out["same_pid"]) & (~out["same_team"]) &
                       (out["teamA"] != "") & (out["teamB"] != "") &
                       (out["teamA"] != out["teamB"]))
    out["geom"] = np.where(~out["same_gid"], GEOM_CROSS_GAME,
                           np.where(out["same_pid"], GEOM_SAME_PLAYER,
                                    np.where(out["same_team"], GEOM_SAME_TEAM,
                                             np.where(out["opp_team"], GEOM_SAME_GAME_OPP,
                                                      GEOM_SAME_GAME_OTHER)))).astype(int)
    out["y"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    out["p_B1"] = np.clip(out["qA"] * out["qB"], 1e-6, 1 - 1e-6)
    out["prod_ask"] = np.clip(out["askA"] * out["askB"], 1e-6, 1 - 1e-6)
    # exact arithmetic containment flag (NBA pts+tpm same player/same side)
    is_pt = out["sport"].eq("NBA") & out["same_pid"] & out["same_side"] & (
        ((out["marketA"] == "pts") & (out["marketB"] == "tpm")) |
        ((out["marketA"] == "tpm") & (out["marketB"] == "pts")))
    lpts = np.where(out["marketA"] == "pts", out["lineA"], out["lineB"])
    ltpm = np.where(out["marketA"] == "tpm", out["lineA"], out["lineB"])
    out["contain_exact"] = (is_pt & (lpts <= 3.0 * ltpm + 1e-9)).astype(float)
    out["gap_cover"] = np.where(is_pt, lpts - 3.0 * ltpm, 0.0)
    out["same_game_any"] = out["same_gid"].astype(float)
    out["min_leg_prob"] = np.minimum(out["qA"], out["qB"])
    out["prob_gap"] = np.abs(logit(np.clip(out["qA"], 0.01, 0.99)) -
                             logit(np.clip(out["qB"], 0.01, 0.99)))
    out["price_overround"] = np.clip(out["prod_ask"] / out["p_B1"], 0.0, 5.0) - 1.0
    return out.reset_index(drop=True)


def fit_rho_tables(train_pairs, calib_map, sport_list):
    """Fit per-sport rho by (geom, same_side) with pooled fallbacks."""
    rng = np.random.default_rng(SEED + 77)
    # compute calibrated probabilities
    tp = train_pairs.copy()
    pA = np.zeros(len(tp))
    pB = np.zeros(len(tp))
    for sp in sport_list:
        m = (tp["sport"] == sp).to_numpy()
        if m.any():
            cal = calib_map.get(sp, {"a": 0.0, "b": 1.0})
            pA[m] = apply_calib(tp.loc[m, "qA"].to_numpy(float), cal)
            pB[m] = apply_calib(tp.loc[m, "qB"].to_numpy(float), cal)
    tp["pA"] = pA
    tp["pB"] = pB
    tp["key"] = tp["geom"].astype(int) * 2 + tp["same_side"].astype(int)
    fit_summary = {}
    pooled = {}
    # pooled per key across all sports
    for key, g in tp.groupby("key"):
        if len(g) < 200:
            pooled[key] = (0.0, int(len(g)), 0.0)
            continue
        if len(g) > 2000:
            g = g.iloc[rng.choice(len(g), size=2000, replace=False)]
        rho, ll = fit_copula_rho_grid(g["pA"], g["pB"], g["y"])
        pooled[key] = (float(rho), int(len(g)), float(ll))
    rho_lookup = {}
    for sp in sport_list:
        tbl = np.zeros((5, 2), dtype=float)
        sp_tbl = {}
        for geom in range(5):
            for ss in (0, 1):
                key = geom * 2 + ss
                g = tp[(tp["sport"] == sp) & (tp["key"] == key)]
                if len(g) >= 200:
                    gg = g.iloc[rng.choice(len(g), size=min(2000, len(g)), replace=False)] if len(g) > 2000 else g
                    rho, ll = fit_copula_rho_grid(gg["pA"], gg["pB"], gg["y"])
                    src = f"{sp}_own"
                    n_use = int(len(g))
                else:
                    rho, _, ll = pooled.get(key, (0.0, 0, 0.0))
                    src = "pooled" if len(g) < 200 else f"{sp}_own"
                    n_use = int(len(g))
                    ll = None
                if geom == GEOM_CROSS_GAME and (len(g) < 200 or src == "pooled"):
                    rho = 0.0
                tbl[geom, ss] = float(np.clip(rho, -0.85, 0.85))
                sp_tbl[f"{GEOM_NAMES[geom]}|{'same_side' if ss else 'mixed_side'}"] = {
                    "rho": float(tbl[geom, ss]), "n": n_use, "source": src,
                    "train_ll": float(ll) if ll is not None else None,
                }
        rho_lookup[sp] = tbl
        fit_summary[sp] = sp_tbl
    # constant single-rho baseline per sport (pooled all pair types)
    const_rho = {}
    for sp in sport_list:
        g = tp[tp["sport"] == sp]
        if len(g) >= 200:
            gg = g.iloc[rng.choice(len(g), size=min(2500, len(g)), replace=False)] if len(g) > 2500 else g
            rho, ll = fit_copula_rho_grid(gg["pA"], gg["pB"], gg["y"])
            const_rho[sp] = float(np.clip(rho, -0.85, 0.85))
        else:
            const_rho[sp] = 0.0
    return rho_lookup, const_rho, fit_summary


# --------------------------------------------------------------------------- #
# Ticket selection (correlation-penalized submodular greedy / naive independent)
# --------------------------------------------------------------------------- #
def _obj_from_p(p, allin):
    win = 1.0 + F_STAKE * (1.0 / allin - 1.0)
    lose = 1.0 - F_STAKE
    elw = p * np.log(np.maximum(win, 1e-9)) + (1.0 - p) * np.log(lose)
    return np.where(allin < 0.999, elw, -1e9)


def select_pool_tickets(pool, lam, mode, rho_tbl, sport, M=M_TICKETS, Ks=(2, 3)):
    """Greedy forward selection from one slate/side candidate pool.

    mode='opt'   : correlation-aware joint probability + shared-game co-bust penalty
    mode='naive' : independent product probability, no co-bust penalty
    """
    n = len(pool)
    if n < 2:
        return []
    A = {
        "gid": pool["gid"].astype(str).to_numpy(),
        "pid": pool["pid"].astype(str).to_numpy(),
        "team": pool["team"].astype(str).to_numpy(),
        "market": pool["market"].astype(str).to_numpy(),
        "side": pool["side"].astype(str).to_numpy(),
        "line": pool["line"].to_numpy(float),
        "q": pool["market_p"].to_numpy(float),
        "p": pool["p_cal"].to_numpy(float),
        "ask": pool["ask"].to_numpy(float),
        "hit": pool["hit"].to_numpy(float),
    }
    rem = np.arange(n, dtype=int)
    maxK = max(Ks)
    tickets = []
    for _rep in range(M):
        if len(rem) < 2:
            break
        # step 1: best single leg
        allin1 = np.clip(A["ask"][rem] * RFQ_CUT_CONST, 1e-5, 0.999)
        allin1 = allin1 + FEE(allin1)
        o1 = _obj_from_p(A["p"][rem], allin1)
        if np.max(o1) <= -1e8:
            break
        i = int(rem[int(np.argmax(o1))])
        chosen = [i]
        # step 2
        j = None
        if len(rem) >= 2:
            cand = rem[rem != i]
            pj, exj, maskj, exactj, rhoj, _ = pair_joint_anchor(i, cand, A, rho_tbl, sport, mode)
            asks = A["ask"][i] * A["ask"][cand]
            base = np.clip(asks * RFQ_CUT_CONST, 1e-5, 0.999)
            allin = base + FEE(base)
            elw = _obj_from_p(pj, allin)
            obj = elw - (lam * exj if mode == "opt" else 0.0)
            # conflict: complementary side of same binary market
            conflict = ((A["gid"][cand] == A["gid"][i]) & (A["pid"][cand] == A["pid"][i]) &
                        (A["market"][cand] == A["market"][i]) &
                        (A["side"][cand] != A["side"][i]))
            obj = np.where(conflict, -1e9, obj)
            if len(obj) and np.max(obj) > -1e8:
                pos = int(np.argmax(obj))
                j = int(cand[pos])
                chosen.append(j)
        # step 3
        if maxK >= 3 and j is not None and len(rem) >= 3:
            cand = rem[(rem != i) & (rem != j)]
            if len(cand) > 0:
                pt, pen = triple_joint_fixed(i, j, cand, A, rho_tbl, sport, mode)
                asks = A["ask"][i] * A["ask"][j] * A["ask"][cand]
                base = np.clip(asks * RFQ_CUT_CONST, 1e-5, 0.999)
                allin = base + FEE(base)
                elw = _obj_from_p(pt, allin)
                obj = elw - (lam * pen if mode == "opt" else 0.0)
                conflict_i = ((A["gid"][cand] == A["gid"][i]) & (A["pid"][cand] == A["pid"][i]) &
                              (A["market"][cand] == A["market"][i]) &
                              (A["side"][cand] != A["side"][i]))
                conflict_j = ((A["gid"][cand] == A["gid"][j]) & (A["pid"][cand] == A["pid"][j]) &
                              (A["market"][cand] == A["market"][j]) &
                              (A["side"][cand] != A["side"][j]))
                obj = np.where(conflict_i | conflict_j, -1e9, obj)
                if np.max(obj) > -1e8:
                    k = int(cand[int(np.argmax(obj))])
                    chosen.append(k)
        if 2 in Ks and len(chosen) >= 2:
            tickets.append({"members": chosen[:2], "ksize": 2, "mode": mode, "lam": lam})
        if 3 in Ks and len(chosen) >= 3:
            tickets.append({"members": chosen[:3], "ksize": 3, "mode": mode, "lam": lam})
        used = set(chosen)
        rem = np.asarray([r for r in rem if int(r) not in used], dtype=int)

    # attach pool row positions
    out = []
    for t in tickets:
        t2 = dict(t)
        t2["rows"] = pool.iloc[t["members"]].copy().reset_index(drop=True)
        out.append(t2)
    return out


def evaluate_ticket(rows, mode, rho_tbl, const_rho, sport, cell, fold, lam=0.0,
                    exact_contain=False):
    """Compute model/baseline probabilities and costs for one selected ticket."""
    k = len(rows)
    q = rows["market_p"].to_numpy(float)
    p = rows["p_cal"].to_numpy(float)
    ask = rows["ask"].to_numpy(float)
    hit = rows["hit"].to_numpy(float)
    mids = rows["mid"].to_numpy(float) if "mid" in rows.columns else np.full(k, np.nan)
    y = int(np.prod((hit > 0.5).astype(float)))
    gids = rows["gid"].astype(str).tolist()
    A = {
        "gid": rows["gid"].astype(str).to_numpy(),
        "pid": rows["pid"].astype(str).to_numpy(),
        "team": rows["team"].astype(str).to_numpy(),
        "market": rows["market"].astype(str).to_numpy(),
        "side": rows["side"].astype(str).to_numpy(),
        "line": rows["line"].to_numpy(float),
        "p": p, "q": q, "ask": ask, "hit": hit,
    }

    def joint_with_probs(probs, rho_mode="table", rho_val=None, force_exact=False):
        # probs: vector of marginals for the ticket legs
        # exact containment reduction if applicable
        if k == 2:
            a = {"gid": A["gid"][0], "pid": A["pid"][0], "market": A["market"][0],
                 "side": A["side"][0], "line": A["line"][0]}
            mask, exact = containment_anchor(
                a=a, cand_gid=A["gid"][1:2], cand_pid=A["pid"][1:2], cand_team=A["team"][1:2],
                cand_market=A["market"][1:2], cand_side=A["side"][1:2],
                cand_line=A["line"][1:2], cand_p=probs[1:2], a_p=probs[0], a_sport=sport)
            geom = pair_geom_codes(A["gid"][0], A["pid"][0], A["team"][0],
                                   A["gid"][1:2], A["pid"][1:2], A["team"][1:2])[0]
            ss = int(A["side"][1] == A["side"][0])
            if force_exact and mask[0]:
                return float(exact[0])
            if rho_mode == "const":
                rho = float(rho_val)
            elif isinstance(rho_tbl, np.ndarray):
                rho = float(rho_tbl[geom, ss])
            else:
                rho = 0.0
            cop = float(np.asarray(bvn_surv(1.0 - probs[0], 1.0 - probs[1], rho)).reshape(-1)[0])
            return cop
        # k == 3
        # fixed pair 0,1 containment?
        a0 = {"gid": A["gid"][0], "pid": A["pid"][0], "market": A["market"][0],
              "side": A["side"][0], "line": A["line"][0]}
        mask01, exact01 = containment_anchor(
            a=a0, cand_gid=A["gid"][1:2], cand_pid=A["pid"][1:2], cand_team=A["team"][1:2],
            cand_market=A["market"][1:2], cand_side=A["side"][1:2],
            cand_line=A["line"][1:2], cand_p=probs[1:2], a_p=probs[0], a_sport=sport)
        # containment 0,2 and 1,2
        mask02, exact02 = containment_anchor(
            a=a0, cand_gid=A["gid"][2:3], cand_pid=A["pid"][2:3], cand_team=A["team"][2:3],
            cand_market=A["market"][2:3], cand_side=A["side"][2:3],
            cand_line=A["line"][2:3], cand_p=probs[2:3], a_p=probs[0], a_sport=sport)
        a1 = {"gid": A["gid"][1], "pid": A["pid"][1], "market": A["market"][1],
              "side": A["side"][1], "line": A["line"][1]}
        mask12, exact12 = containment_anchor(
            a=a1, cand_gid=A["gid"][2:3], cand_pid=A["pid"][2:3], cand_team=A["team"][2:3],
            cand_market=A["market"][2:3], cand_side=A["side"][2:3],
            cand_line=A["line"][2:3], cand_p=probs[2:3], a_p=probs[1], a_sport=sport)

        def rho_pair(a_i, b_i):
            geom = int(pair_geom_codes(A["gid"][a_i], A["pid"][a_i], A["team"][a_i],
                                       A["gid"][b_i:b_i + 1], A["pid"][b_i:b_i + 1],
                                       A["team"][b_i:b_i + 1])[0])
            ss = int(A["side"][b_i] == A["side"][a_i])
            if rho_mode == "const":
                return float(rho_val)
            if isinstance(rho_tbl, np.ndarray):
                return float(rho_tbl[geom, ss])
            return 0.0

        if force_exact and mask01[0]:
            if A["side"][0] == "YES":
                stricter_0 = (A["market"][0] == "tpm")
            else:
                stricter_0 = (A["market"][0] == "pts")
            if stricter_0:
                # joint(0,2)
                r02 = rho_pair(0, 2)
                if rho_mode == "const":
                    r02 = float(rho_val)
                return float(bvn_surv(1.0 - probs[0], 1.0 - probs[2], r02))
            else:
                r12 = rho_pair(1, 2)
                return float(bvn_surv(1.0 - probs[1], 1.0 - probs[2], r12))
        if force_exact and mask02[0]:
            # containment between 0 and 2; joint(0,2)=exact02; ticket includes 1
            if A["side"][0] == "YES":
                stricter_0 = (A["market"][0] == "tpm")
            else:
                stricter_0 = (A["market"][0] == "pts")
            if stricter_0:
                r01 = rho_pair(0, 1)
                return float(bvn_surv(1.0 - probs[0], 1.0 - probs[1], r01))
            else:
                r12 = rho_pair(1, 2)
                return float(bvn_surv(1.0 - probs[1], 1.0 - probs[2], r12))
        if force_exact and mask12[0]:
            if A["side"][1] == "YES":
                stricter_1 = (A["market"][1] == "tpm")
            else:
                stricter_1 = (A["market"][1] == "pts")
            if stricter_1:
                r01 = rho_pair(0, 1)
                return float(bvn_surv(1.0 - probs[0], 1.0 - probs[1], r01))
            else:
                r02 = rho_pair(0, 2)
                return float(bvn_surv(1.0 - probs[0], 1.0 - probs[2], r02))
        r01 = rho_pair(0, 1)
        r02 = rho_pair(0, 2)
        r12 = rho_pair(1, 2)
        return float(gauss3_vec(probs[0], probs[1], probs[2], r01, r02, r12))

    if mode == "naive":
        p_model = float(np.prod(p))
        p_ind_cal = float(np.prod(p))
    elif exact_contain:
        p_model = float(joint_with_probs(p, force_exact=True))
        p_ind_cal = float(np.prod(p))
    else:
        # correlation-aware model rewards exact arithmetic containment too
        p_model = float(joint_with_probs(p, force_exact=True))
        p_ind_cal = float(np.prod(p))
    p_B1 = float(np.clip(np.prod(q), 1e-6, 1 - 1e-6))
    p_mid = float(np.clip(np.prod(mids), 1e-6, 1 - 1e-6)) if np.all(np.isfinite(mids)) else np.nan
    # constant-correlation baselines
    p_const_fair = float(joint_with_probs(np.clip(q, 1e-5, 1 - 1e-5), rho_mode="const",
                                          rho_val=const_rho, force_exact=False))
    p_const_mid = (float(joint_with_probs(np.clip(mids, 1e-5, 1 - 1e-5), rho_mode="const",
                                          rho_val=const_rho, force_exact=False))
                   if np.all(np.isfinite(mids)) else np.nan)
    prod_ask = float(np.clip(np.prod(ask), 1e-6, 1 - 1e-6))
    base = float(np.clip(prod_ask * RFQ_CUT_CONST, 1e-5, 0.999))
    fee = float(FEE(base))
    allin = base + fee
    profit = float(y - allin)
    base_nf = float(np.clip(prod_ask, 1e-5, 0.999))
    fee_nf = float(FEE(base_nf))
    allin_nf = base_nf + fee_nf
    profit_nf = float(y - allin_nf)
    # fair-corr priced ROI (CoS-088): constant-corr fair price on mid/fair
    fc_price = float(np.clip(p_const_mid if np.isfinite(p_const_mid) else p_const_fair, 1e-5, 0.999))
    fee_fc = float(FEE(fc_price))
    allin_fc = fc_price + fee_fc
    profit_fc = float(y - allin_fc)
    return {
        "cell": cell, "fold": fold, "sport": sport, "date": str(rows["date"].iloc[0]),
        "gid_cluster": sorted(gids)[0], "n_gids": len(set(gids)),
        "ksize": k, "lam": lam, "mode": mode,
        "y": y, "p_model": float(np.clip(p_model, 1e-6, 1 - 1e-6)),
        "p_ind_cal": float(np.clip(p_ind_cal, 1e-6, 1 - 1e-6)),
        "p_B1": p_B1, "p_mid": p_mid,
        "p_const_fair": float(np.clip(p_const_fair, 1e-6, 1 - 1e-6)),
        "p_const_mid": (float(np.clip(p_const_mid, 1e-6, 1 - 1e-6))
                        if np.isfinite(p_const_mid) else np.nan),
        "prod_ask": prod_ask, "base": base, "fee": fee, "allin": allin, "profit": profit,
        "base_nf": base_nf, "allin_nf": allin_nf, "profit_nf": profit_nf,
        "allin_fc": allin_fc, "profit_fc": profit_fc,
        "members": "|".join(f"{r.gid}:{r.pid}:{r.market}:{r.side}:{r.line}"
                            for r in rows.itertuples(index=False)),
        "n_same_gid_pairs": int(sum(1 for x in range(k) for y2 in range(x + 1, k)
                                     if gids[x] == gids[y2])),
    }


def generate_fold_tickets(legs_test, calib_map, rho_lookup, const_rho_map, fold_name,
                          mid_available, is_f3=False):
    """Build optimizer/naive/containment tickets per (ET date, sport) slate."""
    rng = np.random.default_rng(SEED + (901 if is_f3 else 0) + (len(legs_test) % 997))
    recs = []
    if len(legs_test) == 0:
        return pd.DataFrame()
    legs_test = legs_test.copy()
    if "mid" not in legs_test.columns:
        legs_test["mid"] = np.nan
    legs_test["p_cal"] = np.nan
    for sp, gidx in legs_test.groupby("sport").groups.items():
        if sp not in calib_map:
            continue
        cal = calib_map[sp]
        legs_test.loc[gidx, "p_cal"] = apply_calib(legs_test.loc[gidx, "market_p"].to_numpy(float), cal)
    legs_test = legs_test[legs_test["p_cal"].notna()].copy()
    for (date, sport), sub in legs_test.groupby(["date", "sport"], sort=True):
        if sport not in rho_lookup or sport not in calib_map:
            continue
        rho_tbl = rho_lookup[sport]
        const_rho = float(const_rho_map.get(sport, 0.0))
        sub = sub.copy()
        sub = sub[sub["market_p"].between(0.08, 0.92) & sub["ask"].between(0.04, 0.96)].copy()
        if len(sub) < 2:
            continue

        def make_slate_tickets(tickets, cell_for_ticket):
            for t in tickets:
                rows = t["rows"]
                cell = cell_for_ticket(t)
                rec = evaluate_ticket(rows, t["mode"], rho_tbl, const_rho, sport, cell,
                                      fold_name, lam=t["lam"], exact_contain=(cell.startswith("CONTAIN_")))
                recs.append(rec)

        # YES / NO side-specific pools
        for side in ("YES", "NO"):
            pool0 = sub[sub["side"] == side].copy()
            if len(pool0) < 2:
                continue
            pool0["bal"] = pool0["market_p"] * (1.0 - pool0["market_p"])
            pool = pool0.sort_values(["bal", "gid", "pid", "market"], ascending=[False, True, True, True]).head(CAND_CAP).reset_index(drop=True)
            if len(pool) < 2:
                continue
            for lam in [LAMBDA_PRIMARY] + SENS_LAMBDAS:
                tickets = select_pool_tickets(pool, lam, "opt", rho_tbl, sport,
                                              M=M_TICKETS, Ks=(2, 3))
                def cell_opt(t, side=side, lam=lam):
                    if abs(lam - LAMBDA_PRIMARY) < 1e-9:
                        return f"OPT_K{t['ksize']}_{side}"
                    return f"OPT_K{t['ksize']}_{side}_L{int(round(lam * 10)):02d}"
                make_slate_tickets(tickets, cell_opt)
            tickets_n = select_pool_tickets(pool, 0.0, "naive", rho_tbl, sport,
                                            M=M_TICKETS, Ks=(2, 3))
            make_slate_tickets(tickets_n, lambda t, side=side: f"NAIVE_K{t['ksize']}_{side}")

        # MIX pool (primary lambda only, K=3)
        pool_all = sub.copy()
        pool_all["bal"] = pool_all["market_p"] * (1.0 - pool_all["market_p"])
        pool_mix = pool_all.sort_values(["bal", "gid", "pid", "market", "side"],
                                        ascending=[False, True, True, True, True]).head(CAND_CAP).reset_index(drop=True)
        if len(pool_mix) >= 3:
            tickets_m = select_pool_tickets(pool_mix, LAMBDA_PRIMARY, "opt", rho_tbl, sport,
                                            M=M_TICKETS, Ks=(3,))
            make_slate_tickets(tickets_m, lambda t: "OPT_K3_MIX")

        # Exact arithmetic containment pairs (NBA pts+tpm, same player, same side, Lpts <= 3*Ltpm)
        if sport == "NBA":
            for side in ("YES", "NO"):
                pside = sub[sub["side"] == side]
                pts = pside[pside["market"] == "pts"].drop_duplicates(["gid", "pid"])
                tpm = pside[pside["market"] == "tpm"].drop_duplicates(["gid", "pid"])
                if len(pts) == 0 or len(tpm) == 0:
                    continue
                mrg = pts.merge(tpm, on=["gid", "pid", "side"], suffixes=("_pts", "_tpm"))
                mrg = mrg[mrg["line_pts"] <= 3.0 * mrg["line_tpm"] + 1e-9].copy()
                if len(mrg) == 0:
                    continue
                cand_rows = []
                for r in mrg.itertuples(index=False):
                    # reconstruct pool-like leg rows
                    if side == "YES":
                        # event 3PM>=ltpm implies PTS>=lpts -> stricter = tpm
                        pass
                    rp = {"sport": sport, "season": r.season_pts, "date": r.date_pts,
                          "gid": r.gid, "pid": r.pid, "player": r.player_pts,
                          "team": getattr(r, "team_pts", ""), "opp": getattr(r, "opp_pts", ""),
                          "posg": getattr(r, "posg_pts", ""), "market": "pts", "side": side,
                          "line": r.line_pts, "market_p": r.market_p_pts, "ask": r.ask_pts,
                          "hit": r.hit_pts, "mid": getattr(r, "mid_pts", np.nan),
                          "price_source": getattr(r, "price_source_pts", ""),
                          "p_cal": r.p_cal_pts}
                    rt = {"sport": sport, "season": r.season_tpm, "date": r.date_tpm,
                          "gid": r.gid, "pid": r.pid, "player": r.player_tpm,
                          "team": getattr(r, "team_tpm", ""), "opp": getattr(r, "opp_tpm", ""),
                          "posg": getattr(r, "posg_tpm", ""), "market": "tpm", "side": side,
                          "line": r.line_tpm, "market_p": r.market_p_tpm, "ask": r.ask_tpm,
                          "hit": r.hit_tpm, "mid": getattr(r, "mid_tpm", np.nan),
                          "price_source": getattr(r, "price_source_tpm", ""),
                          "p_cal": r.p_cal_tpm}
                    rr = pd.DataFrame([rp, rt])
                    # objective: exact containment joint probability vs cost
                    exact_p = float(rr.loc[rr["market"] == ("tpm" if side == "YES" else "pts"), "p_cal"].iloc[0])
                    prod_ask = float(np.prod(rr["ask"].to_numpy(float)))
                    base = float(np.clip(prod_ask * RFQ_CUT_CONST, 1e-5, 0.999))
                    allin = base + float(FEE(base))
                    obj = float(_obj_from_p(np.array([exact_p]), np.array([allin]))[0]) - LAMBDA_PRIMARY * 0.0
                    cand_rows.append((obj, rr))
                if not cand_rows:
                    continue
                cand_rows.sort(key=lambda x: -x[0])
                used_keys = set()
                count = 0
                for obj, rr in cand_rows:
                    key = (rr["gid"].iloc[0], rr["pid"].iloc[0])
                    if key in used_keys:
                        continue
                    used_keys.add(key)
                    rec = evaluate_ticket(rr.reset_index(drop=True), "opt", rho_tbl, const_rho,
                                          sport, f"CONTAIN_K2_{side}", fold_name,
                                          lam=LAMBDA_PRIMARY, exact_contain=True)
                    recs.append(rec)
                    count += 1
                    if count >= M_TICKETS:
                        break
    df = pd.DataFrame(recs)
    if len(df) == 0:
        return df
    df["date"] = df["date"].astype(str)
    df["fold"] = fold_name
    return df


# --------------------------------------------------------------------------- #
# Formal test helpers + bankroll metrics
# --------------------------------------------------------------------------- #
def add_prob_formal(formal, ev, fold, cell, model, baseline, metric_family, seed_base=0):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ("d_brier", "d_ll"):
        val = ev.get(metric)
        if val is None or not np.isfinite(val):
            continue
        cg = (ev.get("ci_gid") or {}).get(metric, [None, None])
        cd = (ev.get("ci_date") or {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": metric_family, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(val), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])],
            "p_raw": ev.get("p_cons", {}).get(metric),
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "hit_rate": ev.get("hit_rate"),
        })


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid_cluster"].astype(str).to_numpy(),
                       df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost))
    st["hit_rate"] = float(df["y"].mean())
    st["n_games"] = int(df["gid_cluster"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": st.get("p_le0_cons"), "mean_cost": st.get("mean_cost"),
        "hit_rate": st.get("hit_rate"),
    })
    return st


def bankroll_metrics(df, f=F_STAKE):
    if df is None or len(df) == 0:
        return {"n": 0}
    d = df.sort_values(["date", "sport", "members"], kind="mergesort").copy()
    ret = f * (d["y"].to_numpy(float) / d["allin"].to_numpy(float) - 1.0)
    d["ret"] = ret
    logret = np.log(np.clip(1.0 + ret, 1e-9, None))
    daily = d.groupby("date", sort=True)["ret"].apply(lambda r: float(np.prod(1.0 + r.to_numpy()) - 1.0))
    W = np.cumprod(1.0 + daily.to_numpy(float)) if len(daily) else np.array([])
    if len(W):
        peak = np.maximum.accumulate(W)
        dd = 1.0 - W / np.maximum(peak, 1e-12)
        max_dd = float(np.max(dd))
    else:
        max_dd = None
    all_bust = d.groupby("date")["y"].apply(lambda y: int((y.to_numpy() < 0.5).all())).mean() if len(d) else None
    return {
        "n_tickets": int(len(d)), "n_dates": int(d["date"].nunique()),
        "hit_rate": float(d["y"].mean()),
        "mean_allin": float(d["allin"].mean()),
        "log_wealth_total": float(np.sum(logret)),
        "mean_log_return": float(np.mean(logret)),
        "max_drawdown": max_dd,
        "slate_all_bust_rate": float(all_bust) if all_bust is not None else None,
        "catastrophic_daily_rate": float((daily < -0.20).mean()) if len(daily) else None,
        "worst_day_return": float(daily.min()) if len(daily) else None,
    }


def eval_prob_block(df, p_col, base_col, fold, cell, model, baseline, formal, family, seed):
    if df is None or len(df) < MIN_CELL_N:
        return {"n": int(0 if df is None else len(df)), "insufficient": True}
    y = df["y"].to_numpy(float)
    pm = np.clip(df[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(df[base_col].to_numpy(float), 1e-6, 1 - 1e-6)
    ev = F550.boot_two_metrics(y, pm, pb, df["gid_cluster"].astype(str).to_numpy(),
                               df["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    add_prob_formal(formal, ev, fold, cell, model, baseline, family)
    return {
        "n": int(ev["n"]), "hit_rate": ev.get("hit_rate"),
        "mean_model": ev.get("mean_model"), "mean_market": ev.get("mean_market"),
        "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
        "d_brier": ev.get("d_brier"), "logloss_model": ev.get("logloss_model"),
        "logloss_market": ev.get("logloss_market"), "d_ll": ev.get("d_ll"),
        "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"), "p_cons": ev.get("p_cons"),
    }


# --------------------------------------------------------------------------- #
# Maker diagnostic + RFQ audit + frozen evaluator
# --------------------------------------------------------------------------- #
def shadow_maker_diagnostic():
    out = {"available": False, "maker_roi_claim": False, "diagnostic_only": True}
    try:
        sh_path = HERE / "fbq404_work/shadow_sim.parquet"
        sim_path = HERE / "maker_fill_simulator.py"
        if not sh_path.exists() or not sim_path.exists():
            out["error"] = "missing_shadow_or_simulator"
            return out
        sim = load_mod("maker_sim", sim_path)
        df = sim.standardize_shadow_cache(sh_path)
        dates = sorted(df["slate_date"].astype(str).unique().tolist())
        out.update({
            "shadow_cache_rows": int(len(df)),
            "shadow_dates": dates,
            "shadow_n_dates": int(len(dates)),
            "lt15_dates_diagnostic_only": bool(len(dates) < 15),
            "maker_fill_simulator_loaded": True,
            "maker_fee_ceil_fn": bool(hasattr(sim, "maker_fee_ceil")),
        })
        y = df["hit"].to_numpy(float)
        msa = pd.to_numeric(df["min_side_ask_pretip"], errors="coerce").to_numpy(float)
        for tag, lcol, fcol in [("fill_at_L_bid", "L_bid", "fill_bid"),
                                ("fill_at_L_plus_1c", "L_1c", "fill_1c")]:
            if lcol not in df.columns or fcol not in df.columns:
                continue
            L = df[lcol].to_numpy(float)
            f = df[fcol].astype(bool).to_numpy()
            crossed = msa <= L + 1e-9
            rec = {
                "n": int(len(df)),
                "n_fill": int(f.sum()),
                "n_ask_crosses_bid_pretip": int(crossed.sum()),
                "fill_rule_equals_min_ask_le_L": bool(np.array_equal(crossed, f)),
                "E_y_fill": float(y[f].mean()) if f.any() else None,
                "E_y_nofill": float(y[~f].mean()) if (~f).any() else None,
                "E_y_all": float(y.mean()),
                "adverse_selection_delta_fill_minus_all": float(y[f].mean() - y.mean()) if f.any() else None,
                "adverse_selection_delta_fill_minus_nofill": (float(y[f].mean() - y[~f].mean())
                                                             if f.any() and (~f).any() else None),
            }
            out[tag] = rec
        out["available"] = True
        out["note"] = ("Fill-conditional diagnostic only (<15 ET dates in shadow cache; no maker ROI/EDGE claim); "
                       "strict min-side pre-tip ask <= limit at bid and bid+1c.")
    except Exception as e:
        out["error"] = str(e)
    return out


def rfq_audit_summary():
    try:
        raw = F622.audit_rfq()
        by = raw.get("by_subset") or {}
        cont_oo = by.get("containment_YES_YES") or {}
        cont_uu = by.get("containment_NO_NO") or {}
        cont_all = by.get("containment_all") or {}
        return {
            "pregame_rows": raw.get("pregame_rows"),
            "direct_2leg_pregame_rows": raw.get("direct_2leg_pregame_rows", 0),
            "containment_all_n": cont_all.get("n"),
            "containment_all_n_legs_median": cont_all.get("n_legs_median"),
            "containment_oo_n": cont_oo.get("n"),
            "containment_oo_pair2_cut_median": cont_oo.get("pair2_cut_median"),
            "containment_uu_n": cont_uu.get("n"),
            "containment_uu_pair2_cut_median": cont_uu.get("pair2_cut_median"),
            "h29_constant_cut": RFQ_CUT_CONST,
            "cos088_caveat": ("0 genuine 2-leg SGP quotes on disk; pair2 cuts are nth-root smear "
                              "diagnostic only; EDGE requires conservative constant 1.0854 ROI "
                              "and beating OOS constant-correlation baseline."),
        }
    except Exception as e:
        return {"error": str(e)}


def run_frozen_eval(df, p_model, label, variant):
    fsum = {"preds_rows": 0, "variant": variant, "panel": label}
    blind_summary = None
    try:
        if df is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": np.clip(pd.to_numeric(z["base"], errors="coerce").to_numpy(float), 1e-5, 0.999),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid_cluster"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ647_SUBMODULAR_PARLAY", "--status", "discard",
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
                                  "blocks", "notes", "promotion_edge"] if k in bj}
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


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    formal = []
    rng = np.random.default_rng(SEED)

    # ---------------- data audit ----------------
    log("loading historical real-vig legs (NBA/NFL/NHL/NCAAB)")
    hist = load_hist_legs()
    log(f"hist legs={len(hist):,}; by sport={hist['sport'].value_counts().to_dict()}; "
        f"by season={hist['season'].value_counts().to_dict()}")
    con = duckdb.connect()
    banned_rows = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='translated_main_fair'").fetchone()[0])
    con.close()
    log(f"banned translated_main_fair rows={banned_rows:,} (used=0)")

    log("loading F3 Dec-2026 real Kalshi asks")
    f3_legs, cov = load_f3_legs()
    log(f"F3 matched legs={cov.get('legs_matched_total', 0):,} (main-line analyzed={len(f3_legs):,}) "
        f"dates={f3_legs['date'].nunique() if len(f3_legs) else 0} "
        f"games={f3_legs['gid'].nunique() if len(f3_legs) else 0} "
        f"coverage_gate={cov.get('full_f3_coverage_gate')}")

    # ---------------- pair samples by sport/season (causal, cached) ----------------
    log("building causal pair samples by sport/season for rho fit + creative WF tests")
    pair_cache = {}
    for pi, ((sp, se), g) in enumerate(hist.groupby(["sport", "season"], sort=True)):
        if len(g) < 100:
            continue
        # deterministic per (sport,season) RNG (stable across processes)
        r2 = np.random.default_rng(SEED + 1000 + pi * 97)
        pair_cache[(sp, se)] = build_pair_samples(g, r2, max_out=25000)
    log("pair samples: " + ", ".join(f"{k[0]}:{k[1]}={len(v):,}" for k, v in pair_cache.items()))

    # ---------------- historical fold model fitting & ticket building ----------------
    fold_tickets = {}
    fold_models = {}
    creative_results = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_legs = hist[hist["season"].isin(tr_seasons)].copy()
        te_legs = hist[hist["season"] == te_season].copy()
        sports_train = [s for s in sorted(tr_legs["sport"].unique())
                        if len(tr_legs[tr_legs["sport"] == s]) >= 300]
        # calibrations per sport on train
        calib = {}
        for sp in sports_train:
            g = tr_legs[tr_legs["sport"] == sp]
            calib[sp] = fit_calib(g["market_p"].to_numpy(float), g["hit"].to_numpy(float))
        # pair samples in train / test
        tr_pairs_list = [pair_cache[(sp, se)] for se in tr_seasons for sp in sports_train
                         if (sp, se) in pair_cache and len(pair_cache[(sp, se)])]
        if tr_pairs_list:
            train_pairs = pd.concat(tr_pairs_list, ignore_index=True)
        else:
            train_pairs = pd.DataFrame()
        rho_lookup, const_rho, rho_summary = fit_rho_tables(train_pairs, calib, sports_train)
        fold_models[fname] = {
            "calib": calib, "const_rho": const_rho,
            "rho_lookup": {sp: {GEOM_NAMES[g]: {("same_side" if ss else "mixed_side"):
                {"rho": float(rho_lookup[sp][g, ss])} for ss in (0, 1)} for g in range(5)}
                for sp in rho_lookup},
            "rho_fit_summary": rho_summary,
            "train_seasons": tr_seasons, "test_season": te_season,
            "sports": sports_train,
            "train_n": int(len(tr_legs)), "test_n": int(len(te_legs)),
        }
        log(f"{fname}: sports={sports_train} calib=" +
            ", ".join(f"{sp}:a={c['a']:+.3f},b={c['b']:+.3f}" for sp, c in calib.items()) +
            " const_rho=" + ", ".join(f"{sp}:{const_rho.get(sp,0):+.3f}" for sp in sports_train))

        # creative WF tests on pair panel (invented causal features from local legs/DuckDB)
        te_pairs_list = [pair_cache[(sp, te_season)] for sp in sports_train
                         if (sp, te_season) in pair_cache and len(pair_cache[(sp, te_season)])]
        te_pairs = pd.concat(te_pairs_list, ignore_index=True) if te_pairs_list else pd.DataFrame()
        if len(train_pairs) >= 500 and len(te_pairs) >= 200:
            # add calibrated marginal probability for pair rows
            tp = train_pairs.copy()
            tep = te_pairs.copy()
            for dfp in (tp, tep):
                dfp["p_cal_A"] = 0.5
                dfp["p_cal_B"] = 0.5
                for sp in sports_train:
                    m = (dfp["sport"] == sp).to_numpy()
                    if m.any():
                        cal = calib.get(sp, {"a": 0.0, "b": 1.0})
                        dfp.loc[m, "p_cal_A"] = apply_calib(dfp.loc[m, "qA"].to_numpy(float), cal)
                        dfp.loc[m, "p_cal_B"] = apply_calib(dfp.loc[m, "qB"].to_numpy(float), cal)
            # causal slate-size feature (number of legs on that date/sport)
            date_counts = hist.groupby(["sport", "date"]).size().rename("slate_legs").reset_index()
            for dfp in (tp, tep):
                dfp["slate_legs"] = dfp.merge(date_counts, on=["sport", "date"], how="left")["slate_legs"].fillna(1).to_numpy()
            CREATIVE_VARS = [
                ("contain_exact", "exact arithmetic pts+tpm containment (Lpts <= 3*Ltpm)"),
                ("gap_cover", "line gap Lpts - 3*Ltpm (NBA pts+tpm pairs)"),
                ("same_game_any", "same-game pair indicator (shared-game co-bust exposure)"),
                ("same_player", "same-player pair indicator"),
                ("same_team", "same-team different-player pair indicator"),
                ("min_leg_prob", "weakest-leg probability (weakest-link)"),
                ("prob_gap", "absolute logit probability gap between legs"),
                ("price_overround", "pair ask product overround vs devig fair product"),
                ("slate_legs", "candidate legs on the same sport/date slate (DuckDB count)"),
            ]
            for var, desc in CREATIVE_VARS:
                if var not in tp.columns:
                    continue
                trv = tp[["gid", "date", "y", "p_B1", var]].copy()
                tev = tep[["gid", "date", "y", "p_B1", var]].copy()
                if var == "same_team":
                    trv[var] = trv[var].astype(float)
                    tev[var] = tev[var].astype(float)
                if trv[var].nunique() < 2:
                    continue
                p_tr = np.clip(pd.to_numeric(trv["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
                p_te = np.clip(pd.to_numeric(tev["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
                Xtr = trv[[var]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                Xte = tev[[var]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
                mdl = OffsetLogitInt(C=0.50).fit(Xtr, trv["y"].to_numpy(float), logit(p_tr))
                pm = mdl.predict(Xte, logit(p_te))
                ev = F550.boot_two_metrics(tev["y"].to_numpy(float), pm, p_te,
                                           tev["gid"].astype(str).to_numpy(),
                                           tev["date"].astype(str).to_numpy(),
                                           seed=SEED + 20000 + fi * 500 + len(creative_results) * 37,
                                           B=B_BOOT)
                add_prob_formal(formal, ev, fname, f"PAIR_CREATIVE_{var}", "RESID_LOGIT",
                                "B1_HIST", "CREATIVE_PAIR")
                creative_results.setdefault(var, {"description": desc})
                creative_results[var][fname] = {
                    "n": int(ev["n"]), "delta_brier": ev.get("d_brier"),
                    "delta_ll": ev.get("d_ll"), "weight": float(mdl.w[0]),
                    "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                    "ci_date_brier": (ev.get("ci_date") or {}).get("d_brier"),
                }
        # generate test tickets for this fold
        mid_available = False
        fdf = generate_fold_tickets(te_legs, calib, rho_lookup, const_rho, fname,
                                    mid_available=mid_available, is_f3=False)
        fold_tickets[fname] = fdf
        log(f"{fname}: generated tickets={len(fdf):,}; cells=" +
            ", ".join(f"{c}={int((fdf['cell']==c).sum())}" for c in sorted(fdf["cell"].unique()) if len(fdf)))

    # ---------------- F3 model params (NBA all-hist) ----------------
    log("fitting F3 NBA calibration + correlation table on all historical NBA seasons")
    nba_hist = hist[hist["sport"] == "NBA"].copy()
    calib_f3 = {"NBA": fit_calib(nba_hist["market_p"].to_numpy(float),
                                 nba_hist["hit"].to_numpy(float))}
    f3_train_pairs = pd.concat([pair_cache[("NBA", se)] for se in ALL_HIST
                                if ("NBA", se) in pair_cache and len(pair_cache[("NBA", se)])],
                               ignore_index=True)
    rho_f3, const_rho_f3, rho_sum_f3 = fit_rho_tables(f3_train_pairs, calib_f3, ["NBA"])
    log(f"F3 NBA calib={calib_f3['NBA']} const_rho={const_rho_f3.get('NBA')}")
    f3_tickets = generate_fold_tickets(f3_legs, calib_f3, rho_f3, const_rho_f3, "F3",
                                       mid_available=True, is_f3=True)
    log(f"F3: generated tickets={len(f3_tickets):,}; cells=" +
        ", ".join(f"{c}={int((f3_tickets['cell']==c).sum())}" for c in sorted(f3_tickets["cell"].unique()) if len(f3_tickets)) if len(f3_tickets) else "F3: no tickets")

    # ---------------- evaluation: historical folds ----------------
    cell_summary = {}
    bankroll_summary = {}
    for fname in ["F1", "F2"]:
        fdf = fold_tickets.get(fname, pd.DataFrame())
        for cell in ALL_TICKET_CELLS:
            sub = fdf[fdf["cell"] == cell].copy() if len(fdf) else pd.DataFrame()
            if len(sub) == 0:
                continue
            formal_cell = cell in FORMAL_CELLS
            if formal_cell:
                ev = eval_prob_block(sub, "p_model", "p_B1", fname, cell, "MODEL", "B1_HIST",
                                     formal, f"WF_{fname}_B1",
                                     seed=SEED + 1000 + len(cell_summary) * 41)
            else:
                # diagnostic sensitivity: compute metrics without formal registration
                ev = None
                if len(sub) >= MIN_CELL_N:
                    y = sub["y"].to_numpy(float)
                    pm = np.clip(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pb = np.clip(sub["p_B1"].to_numpy(float), 1e-6, 1 - 1e-6)
                    e0 = F550.boot_two_metrics(y, pm, pb, sub["gid_cluster"].astype(str).to_numpy(),
                                               sub["date"].astype(str).to_numpy(),
                                               seed=SEED + 1500 + len(cell_summary) * 41, B=B_BOOT)
                    ev = {"n": int(e0["n"]), "hit_rate": e0.get("hit_rate"),
                          "mean_model": e0.get("mean_model"), "mean_market": e0.get("mean_market"),
                          "d_brier": e0.get("d_brier"), "d_ll": e0.get("d_ll"),
                          "ci_gid": e0.get("ci_gid"), "ci_date": e0.get("ci_date")}
            bm = bankroll_metrics(sub)
            rec = {"fold": fname, "cell": cell, "n": int(len(sub)),
                   "n_dates": int(sub["date"].nunique()),
                   "n_games": int(sub["gid_cluster"].nunique()),
                   "hit_rate": float(sub["y"].mean()),
                   "mean_p_model": float(sub["p_model"].mean()),
                   "mean_p_B1": float(sub["p_B1"].mean()),
                   "prob_vs_B1": ev, "bankroll": bm}
            cell_summary.setdefault(cell, {})[fname] = rec
            bankroll_summary.setdefault(fname, {})[cell] = bm
            if formal_cell:
                log(f"{fname} {cell}: n={len(sub)} dates={rec['n_dates']} "
                    f"dB={ev.get('d_brier', float('nan')):+.5f} dLL={ev.get('d_ll', float('nan')):+.5f}")

    # ---------------- evaluation: F3 ----------------
    if len(f3_tickets):
        for cell in ALL_TICKET_CELLS:
            sub = f3_tickets[f3_tickets["cell"] == cell].copy()
            if len(sub) == 0:
                continue
            formal_cell = cell in FORMAL_CELLS
            rec = {"fold": "F3", "cell": cell, "n": int(len(sub)),
                   "n_dates": int(sub["date"].nunique()),
                   "n_games": int(sub["gid_cluster"].nunique()),
                   "hit_rate": float(sub["y"].mean()),
                   "mean_p_model": float(sub["p_model"].mean()),
                   "mean_p_B1": float(sub["p_B1"].mean()),
                   "mean_p_mid": float(sub["p_mid"].mean()) if sub["p_mid"].notna().any() else None,
                   "mean_p_const_mid": float(sub["p_const_mid"].mean()) if sub["p_const_mid"].notna().any() else None,
                   "mean_base_cost": float(sub["base"].mean()),
                   "mean_allin": float(sub["allin"].mean()),
                   "prob": {}, "roi": {}}
            baselines = [("KALSHI_MID", "p_mid"), ("KALSHI_DEVIG_B1PROXY", "p_B1"),
                         ("CONST_CORR_MID", "p_const_mid")]
            for bi, (btag, bcol) in enumerate(baselines):
                if len(sub) < MIN_CELL_N:
                    rec["prob"][btag] = {"n": int(len(sub)), "insufficient": True}
                    continue
                if formal_cell:
                    ev = eval_prob_block(sub, "p_model", bcol, "F3", cell, "MODEL", btag,
                                         formal, f"F3_PROB_{btag}",
                                         seed=SEED + 30000 + bi * 1000 + len(cell_summary) * 37)
                else:
                    y = sub["y"].to_numpy(float)
                    pm = np.clip(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pb = np.clip(sub[bcol].to_numpy(float), 1e-6, 1 - 1e-6)
                    e0 = F550.boot_two_metrics(y, pm, pb, sub["gid_cluster"].astype(str).to_numpy(),
                                               sub["date"].astype(str).to_numpy(),
                                               seed=SEED + 33000 + bi * 1000 + len(cell_summary) * 37, B=B_BOOT)
                    ev = {"n": int(e0["n"]), "hit_rate": e0.get("hit_rate"),
                          "mean_model": e0.get("mean_model"), "mean_market": e0.get("mean_market"),
                          "brier_model": e0.get("brier_model"), "brier_market": e0.get("brier_market"),
                          "d_brier": e0.get("d_brier"), "logloss_model": e0.get("logloss_model"),
                          "logloss_market": e0.get("logloss_market"), "d_ll": e0.get("d_ll"),
                          "ci_gid": e0.get("ci_gid"), "ci_date": e0.get("ci_date"),
                          "p_cons": e0.get("p_cons")}
                rec["prob"][btag] = ev
            # ROI arms
            arms = [
                ("RFQ_CONST_ALL", sub["allin"].to_numpy(float), sub["profit"].to_numpy(float)),
                ("TAKER_NO_RFQ", sub["allin_nf"].to_numpy(float), sub["profit_nf"].to_numpy(float)),
                ("FAIRCORR_MID", sub["allin_fc"].to_numpy(float), sub["profit_fc"].to_numpy(float)),
            ]
            for ai, (arm, cost, profit) in enumerate(arms):
                if len(sub) < MIN_ROI_N:
                    rec["roi"][arm] = {"n": int(len(sub)), "insufficient": True}
                    continue
                if formal_cell:
                    st = add_roi_formal(formal, "F3", cell, "MODEL", arm, sub, profit, cost,
                                        seed=SEED + 40000 + ai * 500 + len(cell_summary) * 31,
                                        family="F3_ROI")
                else:
                    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                                       sub["gid_cluster"].astype(str).to_numpy(),
                                       sub["date"].astype(str).to_numpy(),
                                       seed=SEED + 43000 + ai * 500 + len(cell_summary) * 31, B=B_BOOT)
                    st["n_dates"] = int(sub["date"].nunique())
                    st["n_games"] = int(sub["gid_cluster"].nunique())
                    st["hit_rate"] = float(sub["y"].mean())
                rec["roi"][arm] = {
                    "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                    "n_games": int(sub["gid_cluster"].nunique()),
                    "roi": st.get("roi"), "ci_gid": st.get("ci_gid"),
                    "ci_date": st.get("ci_date"), "p_le0_cons": st.get("p_le0_cons"),
                    "mean_cost": float(np.mean(cost)), "hit_rate": float(sub["y"].mean()),
                }
            rec["bankroll"] = bankroll_metrics(sub)
            cell_summary.setdefault(cell, {})["F3"] = rec
            bankroll_summary.setdefault("F3", {})[cell] = rec["bankroll"]
            if formal_cell:
                log(f"F3 {cell}: n={len(sub)} dates={rec['n_dates']} "
                    f"mid_dB={rec['prob'].get('KALSHI_MID',{}).get('d_brier', float('nan')):+.5f} "
                    f"roi_const={rec['roi'].get('RFQ_CONST_ALL',{}).get('roi')}")

    # ---------------- log-wealth / wipeout optimizer vs naive comparison ----------------
    lw_compare = {}
    for fname in ["F1", "F2", "F3"]:
        lw_compare[fname] = {}
        for cell in FORMAL_CELLS:
            if not cell.startswith("OPT_"):
                continue
            naive = cell.replace("OPT_", "NAIVE_", 1)
            if naive not in bankroll_summary.get(fname, {}) or cell not in bankroll_summary.get(fname, {}):
                continue
            o = bankroll_summary[fname][cell]
            nv = bankroll_summary[fname][naive]
            lw_compare[fname][cell] = {
                "opt": o, "naive": nv,
                "delta_log_wealth_per_ticket": (o.get("mean_log_return", 0) - nv.get("mean_log_return", 0))
                if o.get("mean_log_return") is not None and nv.get("mean_log_return") is not None else None,
                "delta_slate_all_bust": (o.get("slate_all_bust_rate", 0) - nv.get("slate_all_bust_rate", 0))
                if o.get("slate_all_bust_rate") is not None and nv.get("slate_all_bust_rate") is not None else None,
                "delta_max_drawdown": (o.get("max_drawdown", 0) - nv.get("max_drawdown", 0))
                if o.get("max_drawdown") is not None and nv.get("max_drawdown") is not None else None,
            }

    # ---------------- multiplicity ----------------
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg = r.get("ci_gid") or [None, None]
        cd = r.get("ci_date") or [None, None]
        return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    r.get("n", 0) >= MIN_ROI_N and r.get("n_dates", 0) >= 15)

    def find_prob(fold, cell, baseline, metric):
        for r in formal:
            if (r.get("fold") == fold and r.get("cell") == cell and r.get("model") == "MODEL" and
                    r.get("baseline") == baseline and r.get("metric") == metric):
                return prob_pass(r)
        return False

    def find_roi(cell, arm):
        for r in formal:
            if (r.get("fold") == "F3" and r.get("cell") == cell and r.get("model") == "MODEL" and
                    r.get("arm") == arm and r.get("metric") == "roi"):
                return roi_pass(r)
        return False

    gate_cells = {}
    for cell in FORMAL_CELLS:
        if cell not in cell_summary or "F3" not in cell_summary.get(cell, {}):
            continue
        f3rec = cell_summary[cell]["F3"]
        cell_dates_ok = bool(f3rec.get("n_dates", 0) >= 15)
        f1 = find_prob("F1", cell, "B1_HIST", "d_brier") and find_prob("F1", cell, "B1_HIST", "d_ll")
        f2 = find_prob("F2", cell, "B1_HIST", "d_brier") and find_prob("F2", cell, "B1_HIST", "d_ll")
        f3_mid = (find_prob("F3", cell, "KALSHI_MID", "d_brier") and
                  find_prob("F3", cell, "KALSHI_MID", "d_ll"))
        f3_dev = (find_prob("F3", cell, "KALSHI_DEVIG_B1PROXY", "d_brier") and
                  find_prob("F3", cell, "KALSHI_DEVIG_B1PROXY", "d_ll"))
        f3_corr = (find_prob("F3", cell, "CONST_CORR_MID", "d_brier") and
                   find_prob("F3", cell, "CONST_CORR_MID", "d_ll"))
        roi_const = find_roi(cell, "RFQ_CONST_ALL")
        roi_norfq = find_roi(cell, "TAKER_NO_RFQ")
        roi_fc = find_roi(cell, "FAIRCORR_MID")
        prompt_edge = bool(cell_dates_ok and f1 and f2 and f3_mid and f3_dev and roi_const)
        deploy = bool(cell_dates_ok and f1 and f2 and f3_mid and f3_dev)
        edge = bool(prompt_edge and f3_corr and roi_fc)
        gate_cells[cell] = {
            "model": "MODEL", "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
            "F3_KALSHI_MID_prob_pass": bool(f3_mid),
            "F3_KALSHI_DEVIG_prob_pass": bool(f3_dev),
            "F3_CONST_CORR_prob_pass": bool(f3_corr),
            "F3_cell_15plus_dates": cell_dates_ok,
            "F3_const_RFQ_ROI_pass": bool(roi_const),
            "F3_norfq_ROI_pass": bool(roi_norfq),
            "F3_faircorr_ROI_pass": bool(roi_fc),
            "deployable_prob_pass": deploy, "prompt_gate_edge": prompt_edge, "edge_pass": edge,
        }
    edge_cells = [c for c, g in gate_cells.items() if g["edge_pass"]]
    prompt_edge_cells = [c for c, g in gate_cells.items() if g["prompt_gate_edge"]]
    deploy_cells = [c for c, g in gate_cells.items() if g["deployable_prob_pass"]]
    coverage_gate = bool(cov.get("full_f3_coverage_gate"))
    hist_kalshi_mid_available = False
    strict_f1f2_dual_available = False  # quote_time_log covers 2026-12 only
    EDGE_ACHIEVABLE = bool(coverage_gate and len(edge_cells) > 0)
    DEPLOYABLE_ACHIEVABLE = bool(coverage_gate and len(deploy_cells) > 0)
    # Hard Limit (89b878857 / Blindspots Pass 178): both B1 and Kalshi mid on F1&F2
    # are mandatory. Historical Kalshi mid does not exist locally, so strict
    # dual-baseline gates cannot be certified -> no strict EDGE/DEPLOYABLE claim.
    EDGE = bool(EDGE_ACHIEVABLE and strict_f1f2_dual_available)
    DEPLOYABLE_FIX = bool((not EDGE) and DEPLOYABLE_ACHIEVABLE and strict_f1f2_dual_available)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"achievable edge={EDGE_ACHIEVABLE} deployable={DEPLOYABLE_ACHIEVABLE} "
        f"edge_cells={edge_cells} deploy_cells={deploy_cells}")

    # ---------------- shadow maker diagnostic + RFQ audit ----------------
    log("shadow maker fill-conditional diagnostic")
    shadow = shadow_maker_diagnostic()
    log(f"shadow dates={shadow.get('shadow_n_dates')} L_fill={fmt((shadow.get('fill_at_L_bid') or {}).get('E_y_fill'))} "
        f"AS_delta={fmt((shadow.get('fill_at_L_bid') or {}).get('adverse_selection_delta_fill_minus_all'))}")
    log("RFQ audit (read-only real_kalshi_combos.jsonl)")
    rfq = rfq_audit_summary()

    # ---------------- frozen evaluator + blind recompute on primary F3 panel ----------------
    primary_candidates = []
    for c in FORMAL_CELLS:
        r = cell_summary.get(c, {}).get("F3")
        if r and r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15:
            primary_candidates.append((r["n"], c))
    if not primary_candidates:
        for c in cell_summary:
            r = cell_summary[c].get("F3")
            if r and r.get("n", 0) >= 50:
                primary_candidates.append((r["n"], c))
    primary_cell = max(primary_candidates)[1] if primary_candidates else None
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary_cell and len(f3_tickets):
        fe = f3_tickets[f3_tickets["cell"] == primary_cell].copy()
        if len(fe) >= 40:
            fsum, blind = run_frozen_eval(fe, fe["p_model"].to_numpy(float),
                                          primary_cell, "FBQ647_PRIMARY_F3_OOS")
    log(f"primary={primary_cell} frozen eval: {fsum.get('metrics')}; "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- results JSON ----------------
    # fold models public (strip lookup to readable)
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "EDGE_ACHIEVABLE_GATES": EDGE_ACHIEVABLE,
        "DEPLOYABLE_ACHIEVABLE_GATES": DEPLOYABLE_ACHIEVABLE,
        "coverage_gate": cov,
        "hist_kalshi_mid_available": hist_kalshi_mid_available,
        "strict_f1f2_dual_baseline_available": strict_f1f2_dual_available,
        "strict_dual_baseline_note": (
            "quote_time_log covers 2026-12 only; historical Kalshi mid does not exist locally. "
            "F1/F2 probability tests use real-vig B1 (consensus_main/book_contract); F3 tests "
            "Kalshi mid, two-sided devig and constant-correlation baselines. Per Hard Limit "
            "(89b878857/Blindspots Pass 178) strict EDGE/DEPLOYABLE claims require both baselines "
            "on F1&F2, so achievable gates are reported but strict verdict is NO EDGE."),
        "data_audit": {
            "inputs": {
                "fs_parlay_legs": "research/freebuff_runs/fs_parlay_legs.parquet",
                "fs_nba_base": "research/freebuff_runs/fs_nba_base.parquet",
                "fs_nfl_dataset": "research/freebuff_runs/fs_nfl_dataset.parquet",
                "fs_nfl_contracts_features": "research/freebuff_runs/fs_nfl_contracts_features.parquet",
                "fs_nhl_dataset": "research/freebuff_runs/fs_nhl_dataset.parquet",
                "fs_nhl_contracts_features": "research/freebuff_runs/fs_nhl_contracts_features.parquet",
                "quote_time_log": QUOTE_GLOB.replace(str(ROOT) + "/", ""),
                "results_jsonl": RESULTS_JSONL.replace(str(ROOT) + "/", ""),
                "real_kalshi_combos": "data/real_kalshi_combos.jsonl",
                "shadow_sim": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
                "maker_fill_simulator": "research/freebuff_runs/maker_fill_simulator.py",
                "odds_hist_db": "data/odds_hist.db (?mode=ro schema audit only; not needed)",
            },
            "translated_main_fair_used": False,
            "translated_main_fair_banned_rows": banned_rows,
            "b1_market_close_definition_historical": "real-vig consensus_main/book_contract fair product (F1/F2)",
            "b1_market_close_definition_f3": "Kalshi two-sided de-vig fair product (KALSHI_DEVIG_B1PROXY)",
            "kalshi_mid_definition_f3": "real side-specific Kalshi mid product",
            "hist_kalshi_mid_note": "quote_time_log covers 2026-12 only; historical Kalshi mid unavailable",
            "et_slate_date_join": "game_start_utc -> America/New_York",
            "nov_28_29_excluded": True,
            "dnp_excluded_f3": int(cov.get("dnp_excluded", 0)),
            "fee_rule": "exact ceil 0.07*p*(1-p)*100/100 via taker_fee",
            "rfq_cut_const": RFQ_CUT_CONST,
            "hist_legs": {sp: int(n) for sp, n in hist["sport"].value_counts().items()},
            "hist_legs_by_sport_season": {
                f"{sp}|{se}": int(n)
                for (sp, se), n in hist.groupby(["sport", "season"]).size().items()},
            "f3_legs_matched": int(len(f3_legs)),
            "f3_legs_dates": int(f3_legs["date"].nunique()) if len(f3_legs) else 0,
            "f3_legs_games": int(f3_legs["gid"].nunique()) if len(f3_legs) else 0,
            "ncaab_f1_note": "NCAAB has no 2023-24 season locally; F1 NCAAB skipped, F2 evaluated",
            "nfl_folds_note": "fs_parlay_legs NFL real-vig book_contract spans 2023-24..2025-26; expanding F1/F2 used (no real-vig NFL prop lines pre-2023 locally)",
        },
        "method": {
            "objective": "submodular-style greedy forward maximization of expected log-wealth "
                         "(fixed 2% bankroll stake) using exact/trivariate Gaussian copula joint "
                         "probabilities minus lambda * shared-game co-bust excess",
            "containment": "NBA same-player PTS+3PM YES/YES or NO/NO exact arithmetic containment "
                           "when L_pts <= 3*L_tpm; joint = P(stricter leg)",
            "shared_game_penalty": "co-bust excess = max(0, P(both lose) - (1-pA)(1-pB)) summed "
                                   "over same-game leg pairs, lambda grid {0,1,2}",
            "candidate_cap": CAND_CAP, "tickets_per_slate": M_TICKETS,
            "stake_fraction": F_STAKE, "lambda_primary": LAMBDA_PRIMARY,
            "lambda_sensitivity": SENS_LAMBDAS,
            "naive_control": "same candidate pool, independent product joint probability, no co-bust penalty",
            "clusters": "game cluster = lexicographically first member gid; ET-date cluster = slate date",
            "bootstrap_B": B_BOOT,
        },
        "fold_models": safe_json(fold_models),
        "f3_model": {
            "calib": calib_f3, "const_rho": const_rho_f3,
            "rho_fit_summary": rho_sum_f3,
            "train_nba_pairs": int(len(f3_train_pairs)),
        },
        "pair_sample_counts": {f"{k[0]}|{k[1]}": int(len(v)) for k, v in pair_cache.items()},
        "creative_pair_tests": safe_json(creative_results),
        "cell_summary": safe_json(cell_summary),
        "logwealth_vs_naive": safe_json(lw_compare),
        "gate_cells": safe_json(gate_cells),
        "gate_checks": {
            "coverage_gate": coverage_gate,
            "edge_cells": edge_cells,
            "prompt_gate_edge_cells": prompt_edge_cells,
            "deployable_cells": deploy_cells,
            "EDGE_ACHIEVABLE_GATES": EDGE_ACHIEVABLE,
            "DEPLOYABLE_ACHIEVABLE_GATES": DEPLOYABLE_ACHIEVABLE,
            "hist_kalshi_mid_available": hist_kalshi_mid_available,
            "strict_f1f2_dual_baseline_available": strict_f1f2_dual_available,
            "n_formal": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
            "cos088_guard": "EDGE also requires F3 CONST_CORR_MID prob pass and FAIRCORR_MID ROI pass.",
        },
        "rfq_audit": safe_json(rfq),
        "shadow_maker_diagnostic": safe_json(shadow),
        "primary_cell": primary_cell,
        "formal_tests": safe_json(formal),
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        },
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "guardrails": {
            "research_only": True, "live_wiring": False,
            "translated_main_fair_used": False, "sqlite_writes": False,
            "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": True,
            "git_commit_or_push": False,
        },
        "files": {
            "script": str(HERE / f"{STEM}.py"),
            "report": str(OUT_MD), "metrics": str(OUT_JSON),
            "master_findings": str(MASTER),
        },
    }

    # ---------------- write report MD + JSON ----------------
    L = []
    A = L.append
    A(f"# {STUDY}: Correlation-Penalized Submodular Parlay Optimizer")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; "
      f"EDGE_ACHIEVABLE={EDGE_ACHIEVABLE}, DEPLOYABLE_ACHIEVABLE={DEPLOYABLE_ACHIEVABLE}; "
      f"generated {results['generated_at_utc']})")
    A("")
    A("## 1. Coverage & guardrails")
    A(f"- F3 coverage gate={cov.get('full_f3_coverage_gate')} (Dec settled ET dates="
      f"{cov.get('settled_et_dates_dec')}, valid settled ticker-sides="
      f"{cov.get('settled_valid_ticker_sides_dec')}, matched F3 legs="
      f"{cov.get('legs_matched_total', 0):,} (main-line analyzed={len(f3_legs):,}), "
      f"dates={f3_legs['date'].nunique() if len(f3_legs) else 0}, "
      f"games={f3_legs['gid'].nunique() if len(f3_legs) else 0}, "
      f"DNP excluded={cov.get('dnp_excluded')}).")
    A(f"- Historical legs: " + ", ".join(f"{sp}={n:,}" for sp, n in hist["sport"].value_counts().items())
      + f"; translated_main_fair banned rows={banned_rows:,}, used=0.")
    A("- ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; exact ceil taker fees; "
      f"H29 RFQ cut={RFQ_CUT_CONST}; zero SQLite writes; read-only inputs only.")
    A("- Baselines: F1/F2 real-vig B1_HIST product (consensus_main / book_contract); F3 Kalshi mid product, "
      "two-sided devig B1 proxy, and CONST_CORR_MID. Historical Kalshi mid is unavailable locally "
      "(quote_time_log covers 2026-12 only), so strict dual-baseline EDGE/DEPLOYABLE claims are withheld.")
    A("")
    A("## 2. Method")
    A("- Ticket assembly per (ET date, sport) slate: submodular-style greedy forward selection maximizing "
      "expected log-wealth at a fixed 2% bankroll stake, using calibrated marginals, exact/trivariate "
      "Gaussian copula joint probabilities, exact arithmetic containment (NBA same-player PTS+3PM with "
      "L_pts <= 3*L_tpm), minus lambda * shared-game co-bust excess.")
    A("- Naive independent control uses the same candidate pool with independent product probabilities "
      "and no shared-game penalty. Lambda sensitivity grid={0,2} (primary 1.0).")
    A("- Clusters: bootstrap B=2000 by member-game cluster and by ET slate date; BH/Holm across all formal tests.")
    A("")
    A("## 3. F1/F2 OOS probability results (vs B1_HIST)")
    A("| cell | fold | n | dates | hit | mean p_model | mean p_B1 | d_brier | d_ll | ci_gid_brier | ci_date_brier |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for cell in ALL_TICKET_CELLS:
        for fname in ("F1", "F2"):
            r = cell_summary.get(cell, {}).get(fname)
            if not r:
                continue
            ev = r.get("prob_vs_B1") or {}
            A(f"| {cell} | {fname} | {r['n']} | {r['n_dates']} | {fmt(r['hit_rate'])} | "
              f"{fmt(r['mean_p_model'])} | {fmt(r['mean_p_B1'])} | {fmt(ev.get('d_brier'),5)} | "
              f"{fmt(ev.get('d_ll'),5)} | {fmt_ci((ev.get('ci_gid') or {}).get('d_brier'),5)} | "
              f"{fmt_ci((ev.get('ci_date') or {}).get('d_brier'),5)} |")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks: probability & ROI")
    A("| cell | n | dates | mid_dB | mid_dLL | devig_dB | corr_dB | ROI const | ROI noRFQ | ROI faircorr |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for cell in ALL_TICKET_CELLS:
        r = cell_summary.get(cell, {}).get("F3")
        if not r:
            continue
        p = r.get("prob", {})
        ro = r.get("roi", {})
        A(f"| {cell} | {r['n']} | {r['n_dates']} | "
          f"{fmt((p.get('KALSHI_MID') or {}).get('d_brier'),5)} | "
          f"{fmt((p.get('KALSHI_MID') or {}).get('d_ll'),5)} | "
          f"{fmt((p.get('KALSHI_DEVIG_B1PROXY') or {}).get('d_brier'),5)} | "
          f"{fmt((p.get('CONST_CORR_MID') or {}).get('d_brier'),5)} | "
          f"{fmt((ro.get('RFQ_CONST_ALL') or {}).get('roi'))} | "
          f"{fmt((ro.get('TAKER_NO_RFQ') or {}).get('roi'))} | "
          f"{fmt((ro.get('FAIRCORR_MID') or {}).get('roi'))} |")
    A("")
    A("## 5. OOS log-wealth & wipeout vs naive independent selection")
    A("| fold | cell | opt logW/ticket | naive logW/ticket | delta | opt all-bust | naive all-bust | opt maxDD | naive maxDD |")
    A("|---|---|---|---|---|---|---|---|---|")
    for fname in ("F1", "F2", "F3"):
        for cell, v in (lw_compare.get(fname) or {}).items():
            o, nv = v["opt"], v["naive"]
            A(f"| {fname} | {cell} | {fmt(o.get('mean_log_return'),5)} | "
              f"{fmt(nv.get('mean_log_return'),5)} | {fmt(v.get('delta_log_wealth_per_ticket'),5)} | "
              f"{fmt(o.get('slate_all_bust_rate'))} | {fmt(nv.get('slate_all_bust_rate'))} | "
              f"{fmt(o.get('max_drawdown'))} | {fmt(nv.get('max_drawdown'))} |")
    A("")
    A("## 6. Gate checks")
    A("| cell | F1 B1 | F2 B1 | F3 mid | F3 devig | F3 const-corr | 15+ dates | F3 const ROI | F3 faircorr ROI | deployable | prompt edge | strict EDGE |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, g in gate_cells.items():
        A(f"| {cell} | {g['F1_B1_prob_pass']} | {g['F2_B1_prob_pass']} | "
          f"{g['F3_KALSHI_MID_prob_pass']} | {g['F3_KALSHI_DEVIG_prob_pass']} | "
          f"{g['F3_CONST_CORR_prob_pass']} | {g['F3_cell_15plus_dates']} | "
          f"{g['F3_const_RFQ_ROI_pass']} | {g['F3_faircorr_ROI_pass']} | "
          f"{g['deployable_prob_pass']} | {g['prompt_gate_edge']} | {g['edge_pass']} |")
    A("")
    A(f"- Formal tests={len(formal)}; BH<=0.05={results['multiplicity']['bh_le_005']}; "
      f"Holm<=0.05={results['multiplicity']['holm_le_005']}.")
    A(f"- Achievable gate cells: prompt-edge={prompt_edge_cells}; strict CoS-088 edge={edge_cells}; "
      f"deployable={deploy_cells}. Strict verdict remains NO EDGE because historical Kalshi mid "
      "is unavailable for the mandatory F1&F2 dual-baseline check.")
    A("")
    A("## 7. Learned pair correlations (OOS fold models)")
    for fname in ("F1", "F2"):
        m = fold_models.get(fname, {})
        A(f"- {fname} const_rho=" + ", ".join(f"{sp}:{v:+.3f}" for sp, v in (m.get('const_rho') or {}).items()))
    A(f"- F3 NBA const_rho={const_rho_f3.get('NBA'):+.3f}; "
      f"same-player same-side rho={rho_f3['NBA'][GEOM_SAME_PLAYER,1]:+.3f}, "
      f"same-team rho={rho_f3['NBA'][GEOM_SAME_TEAM,1]:+.3f}, "
      f"same-game-opp rho={rho_f3['NBA'][GEOM_SAME_GAME_OPP,1]:+.3f}.")
    A("")
    A("## 8. Creative walk-forward pair variables (t2735u)")
    A("| variable | F1 d_brier | F1 d_ll | F2 d_brier | F2 d_ll | description |")
    A("|---|---|---|---|---|---|")
    for var, v in creative_results.items():
        f1v, f2v = v.get("F1", {}), v.get("F2", {})
        A(f"| {var} | {fmt(f1v.get('delta_brier'),5)} | {fmt(f1v.get('delta_ll'),5)} | "
          f"{fmt(f2v.get('delta_brier'),5)} | {fmt(f2v.get('delta_ll'),5)} | {v.get('description','')} |")
    A("")
    A("## 9. Shadow maker fill-conditional diagnostic & RFQ audit")
    A("Maker diagnostic (diagnostic only, no maker ROI claim): " +
      json.dumps({k: v for k, v in shadow.items() if k != "shadow_dates"}, default=str))
    A("RFQ audit: " + json.dumps(rfq, default=str))
    A("")
    A("## 10. Frozen evaluator / blind recompute")
    A(json.dumps({"primary_cell": primary_cell, "frozen_evaluator": fsum,
                  "blind_recompute": blind}, indent=1, default=str))
    A("")
    A("## 11. Artifacts & guardrails")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics: `research/freebuff_runs/{STEM}.json`; "
      f"report: `research/freebuff_runs/{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- CoS-064: translated_main_fair rows banned and used=0; real-vig consensus/book fair and real Kalshi "
      "asks only; ET slate_date from UTC->America/New_York; Nov 28-29/DNP excluded; full 15+ date F3 gate; "
      "maker diagnostic only; temp prediction dumps deleted; zero live wiring/API/secrets/git commit/push.")

    OUT_JSON.write_text(json.dumps(safe_json(results), indent=1))
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    # ---------------- append 5-line summary to MASTER_FINDINGS.md ----------------
    marker = "## FBQ-647 verified summary"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        best_f3 = None
        if primary_cell:
            best_f3 = primary_cell
        lines = [
            "",
            "",
            f"## FBQ-647 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})",
            f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); "
            f"achievable gates: prompt-edge cells={prompt_edge_cells}, strict CoS-088 edge cells={edge_cells}, "
            f"deployable cells={deploy_cells}; primary F3 cell `{best_f3}`; F3 coverage gate={coverage_gate} "
            f"(settled ET dates={cov.get('settled_et_dates_dec')}, valid ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
            f"matched legs={cov.get('legs_matched_total', 0):,} (main-line analyzed={len(f3_legs):,}) "
            f"dates={f3_legs['date'].nunique() if len(f3_legs) else 0}).",
            f"2. **Multiplicity/CI:** formal tests={len(formal)}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
            f"Holm<=0.05={results['multiplicity']['holm_le_005']}; B=2000 game- and ET-date-clustered bootstrap; "
            f"hist Kalshi mid unavailable locally so strict dual-baseline F1/F2 check cannot certify an EDGE claim.",
            f"3. **Ticket assembly:** correlation-penalized submodular optimizer vs naive independent selection "
            f"(lambda grid 0/1/2, exact NBA PTS+3PM containment when L_pts<=3*L_tpm, shared-game co-bust penalty, "
            f"H29 RFQ cut 1.0854, exact ceil taker fees, real-vig B1 on F1/F2, Kalshi mid/devig/const-corr on F3); "
            f"log-wealth/wipeout tables in JSON/MD; creative pair WF variables tested.",
            f"4. **Guardrails:** translated_main_fair used=0 (banned rows={banned_rows:,}); ET slate_date joins; "
            f"Nov 28-29/DNP excluded; shadow maker fill-conditional diagnostic only (<15 ET dates, no maker ROI claim); "
            f"RFQ audit caveat (0 real 2-leg SGP quotes; pair2 cuts nth-root smear diagnostic only).",
            f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`; "
            f"frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}; "
            f"temp prediction dumps deleted; zero live wiring/API/secrets/git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already has FBQ-647 summary; append skipped")


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


if __name__ == "__main__":
    main()
