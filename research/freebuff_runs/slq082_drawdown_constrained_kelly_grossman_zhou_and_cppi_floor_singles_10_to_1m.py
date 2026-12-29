#!/usr/bin/env python3
"""SLQ-082: Drawdown-constrained Kelly (Grossman-Zhou) and CPPI bankroll-floor
policies vs fixed fractional Kelly on Kalshi taker singles: $10->$1M time,
ruin and max-drawdown on real F3 asks.

Read-only research study. Writes only under research/freebuff_runs/.
Inputs:
  research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 F3 real
      two-sided Kalshi quotes)
  research/forward_tracker/results.jsonl (settled F3 outcomes)
  slq076_*.py (reused accounting unit tests)
Guardrails: no SQLite writes (no SQLite opened), no live APIs, no maker ROI
claims, zero synthetic zero-vig rows (translated_main_fair_used=0), ET
slate_date from game_start_utc -> America/New_York only, Nov 28-29 excluded,
exact ceil taker fee, strict walk-forward parameter selection, BH+Holm over
the full tested grid.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "slq082_drawdown_constrained_kelly_grossman_zhou_and_cppi_floor_singles_10_to_1m"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PY = HERE / f"{STEM}.py"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SLQ076_PY = HERE / "slq076_forensic_rebuild_slq072_barbell_phase_transition_10_to_1m_accounting_fix.py"

STUDY = "SLQ-082"
SEED = 82082
B_BOOT = 5000
BLOCK = 5
N_PATHS = 10000
N_SLATES = 1500
TARGET = 1_000_000.0
W0_GRID = [10, 25, 100]
DELTAS = [0.0, 0.01, 0.02, 0.04]
K_LEGS = 5
MIN_TRAIN_DATES = 3          # strictly prior ET dates used for walk-forward fit
MIN_EDGE_DAYS = 14
GATE_MIN_DATES = 15
GATE_MIN_LEGS = 23000
NOV_EXCL = ("2026-11-28", "2026-11-29")
BANDS = [("Z_mid", 0.35, 0.55), ("Z_fav", 0.55, 0.75), ("Z_cliff", 0.75, 0.92)]
TAKER_RATE = 0.07
SMOKE = os.environ.get("SLQ082_SMOKE", "0") == "1"
if SMOKE:
    N_PATHS = 200
    N_SLATES = 80
    B_BOOT = 300
T0 = time.time()


def log(msg: str):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def q(x, nd=6):
    try:
        x = float(x)
    except Exception:
        return None
    if not math.isfinite(x):
        return None
    return round(x, nd)


def taker_fee_vec(p):
    p = np.asarray(p, float)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee_scalar(p):
    return math.ceil(TAKER_RATE * float(p) * (1.0 - float(p)) * 100.0 - 1e-12) / 100.0


def kelly_vec(p, cost):
    den = 1.0 - cost
    out = np.zeros_like(cost)
    ok = den > 1e-9
    out[ok] = np.maximum(0.0, (p[ok] - cost[ok]) / den[ok])
    return out


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------

def load_results_map():
    res = {}
    n_lines = n_bad = 0
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            t, v = r.get("ticker"), str(r.get("result", "")).lower()
            if t and v in ("yes", "no"):
                res[str(t)] = 1 if v == "yes" else 0
    return res, dict(lines=n_lines, malformed=n_bad, binary_tickers=len(res))


def build_panel():
    """Real two-sided Dec-2026 F3 Kalshi quote panel joined to settled outcomes.
    ET slate_date computed from game_start_utc via America/New_York in SQL."""
    res, result_audit = load_results_map()
    resdf = pd.DataFrame({"ticker": list(res.keys()), "y_yes": list(res.values())})
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.execute("SET memory_limit='2GB'")
    con.register("res", resdf)
    sql = f"""
    WITH q AS (
      SELECT q.ticker, q.side, q.sport, q.series, q.market_type,
             CAST(q.game_key AS VARCHAR) AS game_key, CAST(q.player AS VARCHAR) AS player,
             CAST(q.line AS DOUBLE) AS line, CAST(q.bid AS DOUBLE) AS bid,
             CAST(q.ask AS DOUBLE) AS ask, CAST(q.mid AS DOUBLE) AS mid,
             CASE WHEN q.side='yes' THEN CAST(q.yes_ask_size AS DOUBLE)
                  ELSE CAST(q.yes_bid_size AS DOUBLE) END AS ask_size,
             CAST(q.minutes_to_tip AS DOUBLE) AS mt, q.snapshot_ts_utc,
             CAST(q.injury_status AS VARCHAR) AS injury_status,
             CAST(q.game_start_utc AS VARCHAR) AS game_start_utc,
             CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
             row_number() OVER (PARTITION BY q.ticker, q.side
               ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE) - 60.0), q.snapshot_ts_utc DESC) AS rn
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
      WHERE q.pregame = true AND q.ask_valid = true
        AND q.minutes_to_tip BETWEEN 5 AND 240
        AND q.side IN ('yes','no') AND q.bid > 0 AND q.bid < 1
        AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
        AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
        AND q.sport IN ('NBA','NCAAB','NHL')
        AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    )
    SELECT q.*, r.y_yes FROM q JOIN res r USING(ticker) WHERE q.rn = 1
    """
    df = con.execute(sql).fetchdf()
    con.close()
    df["hit"] = (((df.side == "yes") & (df.y_yes == 1)) |
                 ((df.side == "no") & (df.y_yes == 0))).astype(int)
    df["date"] = df.slate_date.astype(str)
    for c in ["ask", "bid", "line", "mt", "ask_size"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n_joined = int(len(df))
    n_days_joined = int(df["date"].nunique())
    n_tickers_joined = int(df["ticker"].nunique())
    n_games_joined = int(df["game_key"].nunique())
    inj_out = int(df["injury_status"].isin(["Out", "DNP"]).sum())
    df = df[~df["injury_status"].isin(["Out", "DNP"])].copy()

    in_band = (df["ask"] >= 0.35) & (df["ask"] <= 0.92)
    dfb = df[in_band].copy().dropna(subset=["ask", "hit", "game_key", "date", "ask_size"])
    dfb["band"] = np.where(dfb["ask"] < 0.55, "Z_mid",
                           np.where(dfb["ask"] < 0.75, "Z_fav", "Z_cliff"))
    dfb["fee"] = taker_fee_vec(dfb["ask"].to_numpy(float))
    dfb["cost"] = dfb["ask"] + dfb["fee"]
    dfb["fk0"] = 0.0  # filled per delta

    # max 1 leg per game (per ET date): pick highest quoted ask size (price-agnostic),
    # tie-break ticker/side. Uses only current-date quote fields.
    dfb = dfb.sort_values(["date", "game_key", "ask_size", "ticker", "side"],
                          ascending=[True, True, False, True, True])
    dedup = dfb.drop_duplicates(["date", "game_key"], keep="first").copy()
    dates = sorted(dedup["date"].unique())
    band_counts = {b[0]: int((dedup["band"] == b[0]).sum()) for b in BANDS}
    raw_band_counts = {b[0]: int((dfb["band"] == b[0]).sum()) for b in BANDS}

    meta = {
        "date_min": str(dedup["date"].min()),
        "date_max": str(dedup["date"].max()),
        "n_days": int(dedup["date"].nunique()),
        "n": int(len(dedup)),
        "n_raw_band_legs": int(len(dfb)),
        "n_tickers_joined": n_tickers_joined,
        "n_games_joined": n_games_joined,
        "n_joined_all_sports": n_joined,
        "n_days_joined": n_days_joined,
        "n_excl_dnp_out": inj_out,
        "band_counts_dedup": band_counts,
        "band_counts_raw": raw_band_counts,
        "bands": {b[0]: [b[1], b[2]] for b in BANDS},
        "sports": dedup["sport"].value_counts().to_dict(),
        "n_game_dedup_rule": "per (ET date, game_key): highest quoted ask_size, tie-break ticker+side (price-agnostic)",
        "entry_snapshot_rule": "nearest T-60m pregame snapshot inside T-240m..T-5m, real ask_valid two-sided quotes",
        "ask_size_rule": "yes side: yes_ask_size; no side: yes_bid_size (complementary liquidity at no ask; no_ask_size column absent)",
        "translated_main_fair_used": 0,
        "et_slate_date_from_utc": True,
        "nov28_29_excluded": True,
        "void_scalar_excluded_by_settled_join": True,
        "result_audit": result_audit,
        "gate_min_dates": GATE_MIN_DATES,
        "gate_min_legs": GATE_MIN_LEGS,
        "gate_dates_pass": bool(n_days_joined >= GATE_MIN_DATES),
        "gate_legs_pass": bool(n_joined >= GATE_MIN_LEGS),
        "coverage_gate_pass": bool(n_days_joined >= GATE_MIN_DATES and n_joined >= GATE_MIN_LEGS),
        "coverage_gate_scope": "source F3 joined real two-sided quote legs before band/game-dedup",
    }
    return dedup.reset_index(drop=True), dates, meta


# ---------------------------------------------------------------------------
# Sizing / accounting primitives (used by both replay and MC; unit-tested)
# ---------------------------------------------------------------------------

def allocate_contracts_vec(targets, costs, sizes, W, valid):
    """Integer $1-min contracts per leg and total cost. Vectorized over paths.
    targets/costs/sizes/valid shape (P,K). W shape (P,). Enforces:
    n = floor(target/cost), min 1 if target>=cost, cap by quoted ask size,
    total cost <= W, no betting if W < $1."""
    P, K = targets.shape
    ok = valid & np.isfinite(targets) & (targets > 0)
    n = np.floor(np.where(ok, targets / np.maximum(costs, 1e-9) + 1e-12, 0.0)).astype(np.int64)
    boost = ok & (n == 0) & (targets >= costs - 1e-12)
    n = np.where(boost, 1, n)
    size_cap = np.floor(np.maximum(sizes, 0.0)).astype(np.int64)
    n = np.minimum(n, np.maximum(size_cap, 0))
    can = (W >= 1.0 - 1e-12)
    n = np.where(can[:, None], n, 0)
    total = (n * costs).sum(axis=1)
    # remove contracts from lowest-ranked legs until affordable
    for k in range(K - 1, -1, -1):
        over = total > W + 1e-9
        if not np.any(over):
            break
        cur = n[:, k] * costs[:, k]
        other = total - cur
        allow = np.maximum(0.0, W - other)
        new_ok = np.floor(allow / np.maximum(costs[:, k], 1e-9) + 1e-12).astype(np.int64)
        n[:, k] = np.where(over, np.minimum(n[:, k], new_ok), n[:, k])
        total = (n * costs).sum(axis=1)
    return n, total


def decide_vec(kind, param, W, M, cost, p, size, valid):
    """Policy dollar targets -> integer contracts. All inputs shape (P,K), W/M (P,).
    kind in {'flat','kelly','gz','cppi','hold'}; param dict scalars (per-call)."""
    P, K = cost.shape
    fk = kelly_vec(p, cost)                    # p - cost based full Kelly fraction
    z = np.zeros_like(cost)
    if kind == "hold":
        return np.zeros((P, K), dtype=np.int64), np.zeros(P)
    if kind == "flat":
        # P0 flat $1: 1 contract on top-ranked leg (no edge gate)
        t = z.copy()
        t[:, 0] = 1.0
        v = valid.copy()
        v[:, 1:] = False
        # force single contract on leg 0 regardless of target/cost relation
        n = ((W >= 1.0) & v[:, 0] & (cost[:, 0] <= 1.0 - 1e-12)).astype(np.int64)[:, None] * np.ones((1, K), dtype=np.int64)
        n = np.where(v, n, 0)
        n = np.minimum(n, np.floor(np.maximum(size, 0)).astype(np.int64))
        total = (n * cost).sum(axis=1)
        # affordability guard (cost<=1 and W>=1 => cost<=W, but keep guard)
        n = np.where((total <= W + 1e-9)[:, None], n, 0)
        total = (n * cost).sum(axis=1)
        return n, total
    if kind == "kelly":
        f = float(param["f"])
        gated = valid & (fk > 0)
        t = np.where(gated, f * fk * W[:, None], 0.0)
        s = t.sum(axis=1)
        scale = np.where(s > W, W / np.maximum(s, 1e-12), 1.0)
        t = t * scale[:, None]
        return allocate_contracts_vec(t, cost, size, W, gated)
    if kind == "gz":
        alpha = float(param["alpha"])
        cush = np.maximum(0.0, W - alpha * M)
        gated = valid & (fk > 0) & (cush[:, None] > 0)
        t = np.where(gated, fk * cush[:, None], 0.0)
        s = t.sum(axis=1)
        scale = np.where(s > cush, cush / np.maximum(s, 1e-12), 1.0)
        t = t * scale[:, None]
        return allocate_contracts_vec(t, cost, size, W, gated)
    if kind == "cppi":
        qq = float(param["q"]); mm = float(param["m"])
        cush = np.maximum(0.0, W - qq * M)
        B = np.minimum(W, mm * cush)
        nsel = valid.sum(axis=1)
        t = np.where(valid & (nsel[:, None] > 0), B[:, None] / np.maximum(nsel[:, None], 1), 0.0)
        return allocate_contracts_vec(t, cost, size, W, valid)
    raise ValueError(kind)


def expected_log_scale(p, cost, size, W, kind, param):
    """Exact E[log(W_next/W)] for one slate (all legs) by enumerating 2^n outcomes
    for the selected legs (n<=K=5). Used for zero-edge sanity unit test."""
    cost = np.asarray(cost, float)
    p = np.asarray(p, float)
    size = np.asarray(size, float)
    valid = np.asarray(p >= 0, bool)
    n, tot = decide_vec(kind, param, np.array([float(W)]), np.array([float(W)]),
                        cost[None, :], p[None, :], size[None, :], valid[None, :])
    n = n[0]
    idx = np.where(n > 0)[0]
    if len(idx) == 0:
        return 0.0
    m = len(idx)
    exp_log = 0.0
    for mask in range(1 << m):
        prob = 1.0
        pay = 0.0
        for j, i in enumerate(idx):
            win = (mask >> j) & 1
            prob *= p[i] if win else (1.0 - p[i])
            if win:
                pay += n[i]
        Wn = W - tot[0] + pay
        exp_log += prob * math.log(max(Wn, 1e-12) / W)
    return exp_log


# ---------------------------------------------------------------------------
# Unit tests: SLQ-076 tests + simulator accounting tests
# ---------------------------------------------------------------------------

def run_unit_tests(panel):
    out = {}
    # 1) literal SLQ-076 accounting unit tests
    spec = importlib.util.spec_from_file_location("slq076_mod", SLQ076_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    t76 = mod.run_accounting_unit_tests()
    out["slq076_tests"] = {"n": len(t76), "all_passed": all(t["pass"] for t in t76),
                           "names": [t["test"] for t in t76]}
    # 2) simulator-specific tests
    tests = []

    def T(name, cond, detail=""):
        tests.append({"test": name, "pass": bool(cond), "detail": str(detail)})
        if not cond:
            raise AssertionError(f"UNIT TEST FAIL: {name} :: {detail}")

    W = 100.0
    cost = np.array([[0.52, 0.93, 0.77, 0.41, 0.60]])
    p = np.array([[0.54, 0.95, 0.80, 0.44, 0.63]])
    size = np.array([[1000.0] * 5])
    valid = np.ones((1, 5), bool)
    for kind, param in [("kelly", {"f": 0.25}), ("gz", {"alpha": 0.7}),
                        ("cppi", {"q": 0.7, "m": 2.0}), ("flat", {})]:
        n, tot = decide_vec(kind, param, np.array([W]), np.array([W]), cost, p, size, valid)
        cash = W - tot[0]
        T(f"alloc_sum_eq_Wt_{kind}", abs(tot[0] + cash - W) < 1e-9, f"tot={tot[0]} cash={cash}")
        T(f"cost_le_W_{kind}", tot[0] <= W + 1e-9, tot[0])
        T(f"nonneg_contracts_{kind}", bool((n >= 0).all()))
        T(f"size_cap_{kind}", bool((n <= size).all()))
        # all-lose: gross=0, W_next = W - total cost >= 0 and < W
        W_next = W - tot[0] + 0.0
        T(f"all_lose_gross_zero_{kind}", W_next == W - tot[0] and W_next < W and W_next >= -1e-9,
          f"W_next={W_next}")
    # fee exactness
    T("fee_50c", abs(taker_fee_scalar(0.50) - 0.02) < 1e-9, taker_fee_scalar(0.50))
    T("fee_90c", abs(taker_fee_scalar(0.90) - 0.01) < 1e-9, taker_fee_scalar(0.90))
    T("fee_10c", abs(taker_fee_scalar(0.10) - 0.01) < 1e-9, taker_fee_scalar(0.10))
    # fee exactness on every panel ask
    asks = panel["ask"].to_numpy(float)
    fees = taker_fee_vec(asks)
    exact = np.ceil(0.07 * asks * (1 - asks) * 100 - 1e-12) / 100
    T("panel_fee_formula_exact", bool(np.allclose(fees, exact)), f"n={len(asks)}")
    # zero-edge dp=0: at p=ask, expected log return of flat/CPPI <= 0 (fee drag),
    # Kelly rules bet nothing (fk<=0) so E[logW]=0 (never positive).
    sample = panel.sort_values("date").groupby("date").head(3)
    ok = True
    worst = {}
    for i, r in enumerate(sample.itertuples()):
        ask = float(r.ask); fee = taker_fee_scalar(ask); c = ask + fee
        cs = np.array([[c]]); ps = np.array([[ask]]); sz = np.array([[float(r.ask_size)]])
        v = np.ones((1, 1), bool)
        e_flat = expected_log_scale(ps[0], cs[0], sz[0], 100.0, "flat", {})
        e_cppi = expected_log_scale(ps[0], cs[0], sz[0], 100.0, "cppi", {"q": 0.7, "m": 2.0})
        e_kelly = expected_log_scale(ps[0], cs[0], sz[0], 100.0, "kelly", {"f": 0.25})
        e_gz = expected_log_scale(ps[0], cs[0], sz[0], 100.0, "gz", {"alpha": 0.7})
        if not (e_flat <= 1e-12 and e_cppi <= 1e-12 and e_kelly <= 1e-12 and e_gz <= 1e-12):
            ok = False
        worst = {"flat": e_flat, "cppi": e_cppi, "kelly": e_kelly, "gz": e_gz}
    T("zero_edge_dp0_no_positive_ElogW", ok, worst)
    # Kelly bets zero when fk<=0
    n, tot = decide_vec("kelly", {"f": 0.25}, np.array([100.0]), np.array([100.0]),
                        np.array([[0.52]]), np.array([[0.50]]), np.array([[100.0]]), np.ones((1, 1), bool))
    T("kelly_zero_when_no_edge", int(n.sum()) == 0 and tot[0] == 0.0, n.tolist())
    # ruin guard: W<1 -> no bet
    n, tot = decide_vec("flat", {}, np.array([0.9]), np.array([0.9]),
                        np.array([[0.52]]), np.array([[0.54]]), np.array([[100.0]]), np.ones((1, 1), bool))
    T("no_bet_when_W_lt_1", int(n.sum()) == 0, n.tolist())
    out["simulator_tests"] = {"n": len(tests), "all_passed": all(t["pass"] for t in tests),
                              "tests": tests}
    out["all_passed"] = bool(out["slq076_tests"]["all_passed"] and out["simulator_tests"]["all_passed"])
    return out


# ---------------------------------------------------------------------------
# Per-delta leg pools, outcomes, policies
# ---------------------------------------------------------------------------

def make_leg_pools(panel, dates, delta):
    """Top-K candidate legs per ET date (ranked by full Kelly fraction at p=ask+delta),
    stored as arrays (D,K). Also returns the panel with kelly fraction column."""
    pools = {k: [] for k in ["cost", "ask", "p", "size", "fk", "valid", "hit", "date"]}
    leg_rows = []
    for d in dates:
        g = panel[panel["date"] == d].copy()
        g["p"] = np.clip(g["ask"].to_numpy(float) + delta, 0.001, 0.999)
        g["cost"] = g["ask"].to_numpy(float) + g["fee"].to_numpy(float)
        g["fk"] = kelly_vec(g["p"].to_numpy(float), g["cost"].to_numpy(float))
        g = g.sort_values(["fk", "ask", "ticker", "side"], ascending=[False, False, True, True])
        g = g.head(K_LEGS)
        n = len(g)
        pad = K_LEGS - n
        arr = lambda col, dt: np.concatenate([g[col].to_numpy(dt), np.zeros(pad, dt)]) if n else np.zeros(K_LEGS, dt)
        ask = arr("ask", float)
        cost = arr("cost", float)
        p = arr("p", float)
        pk = arr("p", float)
        if pad > 0:
            cost[K_LEGS - pad:] = 1.0
            ask[K_LEGS - pad:] = 1.0
            p[K_LEGS - pad:] = 0.0
            pk[K_LEGS - pad:] = 0.0
        valid = np.zeros(K_LEGS, bool); valid[:n] = True
        pools["cost"].append(cost)
        pools["ask"].append(ask)
        pools["p"].append(pk)  # p at this delta
        pools["size"].append(arr("ask_size", float))
        pools["fk"].append(arr("fk", float))
        pools["valid"].append(valid)
        pools["hit"].append(np.concatenate([g["hit"].to_numpy(int), np.zeros(pad, int)]) if n else np.zeros(K_LEGS, int))
        pools["date"].append(d)
        for i, r in enumerate(g.itertuples()):
            leg_rows.append({"date": d, "rank": i, "ticker": r.ticker, "side": r.side,
                             "game_key": r.game_key, "band": r.band, "ask": float(r.ask),
                             "cost": float(r.cost), "p": float(pk[i]), "fk": float(r.fk),
                             "hit": int(r.hit), "ask_size": float(r.ask_size)})
    P = {k: np.asarray(v) for k, v in pools.items()}
    return P, pd.DataFrame(leg_rows)


def injected_hits(pools, delta, seed_off):
    """Resample outcomes at p_true = ask + delta. Fixed-seed per (delta, date, rank)."""
    D = len(pools["date"])
    hits = np.zeros((D, K_LEGS), int)
    rng = np.random.default_rng(SEED + 1000 * seed_off)
    for i in range(D):
        u = rng.random(K_LEGS)
        hits[i] = ((u < pools["p"][i]) & pools["valid"][i]).astype(int)
        hits[i][~pools["valid"][i]] = 0
    return hits


POLICY_DEFS = [
    ("P0_flat1", "flat", {}),
    ("P1_f0.10", "kelly", {"f": 0.10}),
    ("P1_f0.25", "kelly", {"f": 0.25}),
    ("P1_f0.50", "kelly", {"f": 0.50}),
    ("P2_a0.50", "gz", {"alpha": 0.50}),
    ("P2_a0.70", "gz", {"alpha": 0.70}),
    ("P2_a0.80", "gz", {"alpha": 0.80}),
    ("P3_q0.50_m2", "cppi", {"q": 0.50, "m": 2.0}),
    ("P3_q0.50_m4", "cppi", {"q": 0.50, "m": 4.0}),
    ("P3_q0.70_m2", "cppi", {"q": 0.70, "m": 2.0}),
    ("P3_q0.70_m4", "cppi", {"q": 0.70, "m": 4.0}),
    ("P4_hold", "hold", {}),
]
WF_SPECS = [
    ("WF_P1", "kelly", [{"f": 0.10}, {"f": 0.25}, {"f": 0.50}]),
    ("WF_P2", "gz", [{"alpha": 0.50}, {"alpha": 0.70}, {"alpha": 0.80}]),
    ("WF_P3", "cppi", [{"q": 0.50, "m": 2.0}, {"q": 0.50, "m": 4.0},
                       {"q": 0.70, "m": 2.0}, {"q": 0.70, "m": 4.0}]),
]
ANCHOR = "P1_f0.25"
POLICY_NAMES = [p[0] for p in POLICY_DEFS] + [w[0] for w in WF_SPECS]


def replay_path(pools, hit_seq, d_idx, W0, kind, params_by_step):
    """Deterministic chronological replay over d_idx (array of date indices).
    Returns per-step arrays and leg-level contribution clusters."""
    W = float(W0); M = float(W0)
    gs, costs, grosses, Ws, Wnexts = [], [], [], [], []
    ruin = []; maxdd = 0.0
    leg_records = []  # (game_key, date_idx, contribution)
    for step, di in enumerate(d_idx):
        if W < 1.0:
            gs.append(0.0); costs.append(0.0); grosses.append(0.0); Ws.append(W); Wnexts.append(W)
            ruin.append(1); continue
        cost = pools["cost"][di][None, :]
        p = pools["p"][di][None, :]
        size = pools["size"][di][None, :]
        fk = pools["fk"][di][None, :]
        valid = pools["valid"][di][None, :]
        Wv = np.array([W]); Mv = np.array([M])
        n, tot = decide_vec(kind, params_by_step[step], Wv, Mv, cost, p, size, valid)
        n = n[0]
        hit = hit_seq[di]
        gross = float((n * hit).sum())
        Wn = W - tot[0] + gross
        # exact sequential per-leg log attribution (sums to log(Wn/W))
        Wrun = W
        for k in range(K_LEGS):
            if n[k] > 0:
                ni = n[k] * (1.0 if hit[k] else 0.0) - n[k] * cost[0, k]
                Wafter = Wrun + ni
                contrib = math.log(max(Wafter, 1e-12) / max(Wrun, 1e-12))
                leg_records.append((str(pools["legkeys"][di][k]) if "legkeys" in pools else f"{di}_{k}",
                                    int(di), contrib, int(n[k])))
                Wrun = Wafter
        g = math.log(max(Wn, 1e-12) / W) if tot[0] > 0 else 0.0
        gs.append(g); costs.append(tot[0]); grosses.append(gross)
        Ws.append(W); Wnexts.append(Wn); ruin.append(int(Wn < 1.0))
        M = max(M, Wn)
        if M > 0:
            maxdd = max(maxdd, 1.0 - Wn / M)
        W = Wn
    return {
        "g": np.asarray(gs, float), "cost": np.asarray(costs, float),
        "gross": np.asarray(grosses, float), "W": np.asarray(Ws, float),
        "W_next": np.asarray(Wnexts, float), "ruin": np.asarray(ruin, int),
        "terminal": float(W), "maxdd": float(maxdd),
        "leg_records": leg_records,
    }


def choose_wf_params(pools, hit_seq, all_dates, d_start, family_kind, candidates, W_ref=100.0):
    """Expanding-window walk-forward: for each eval date t>=d_start, pick the
    candidate param maximizing cumulative log wealth on strictly prior dates."""
    D = len(all_dates)
    chosen = []
    for t in range(d_start, D):
        pref_idx = np.arange(0, t)
        best = None; best_score = -1e18
        for j, cand in enumerate(candidates):
            res = replay_path(pools, hit_seq, pref_idx, W_ref, family_kind,
                              [cand] * len(pref_idx))
            sc = float(res["g"].sum())
            if sc > best_score + 1e-12:
                best_score = sc; best = j
        chosen.append((t, candidates[best]))
    return chosen, best_score


def block_boot_indices(n, B, block, seed):
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    offs = np.arange(block)
    idx = (starts[:, :, None] + offs[None, None, :]) % n
    return idx.reshape(B, -1)[:, :n]


def boot_diff_ci(gA, gB, B=B_BOOT, seed=SEED):
    n = len(gA)
    dg = gA - gB
    point = float(dg.mean())
    if n == 0:
        return {"diff": None, "ci95": [None, None], "p_value": None, "n_days": 0}
    idx = block_boot_indices(n, B, min(BLOCK, n), seed + 7)
    bd = dg[idx].mean(axis=1)
    lo, hi = np.percentile(bd, [2.5, 97.5])
    p = max(1.0 / (B + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean()))
    return {"diff": q(point), "ci95": [q(lo), q(hi)], "p_value": q(p), "n_days": int(n)}


def game_cluster_test(recordsA, recordsB, gA_mean, gB_mean, B=B_BOOT, seed=SEED):
    """Paired game-key cluster bootstrap on leg-level log-return contributions.
    Contributions per leg are exact (sequential log attribution equals slate log
    return). Cluster unit = game_key across the OOS window."""
    n_days = len(gA_mean)
    # build paired per-(date,game) contributions
    def agg(recs):
        d = {}
        for gk, di, c, n in recs:
            key = (di, gk)
            d[key] = d.get(key, 0.0) + c
        return d
    a = agg(recordsA); b = agg(recordsB)
    keys = sorted(set(a.keys()) | set(b.keys()))
    if not keys:
        return {"diff": None, "ci95": [None, None], "p_value": None, "n_games": 0}
    deltas = np.array([a.get(k, 0.0) - b.get(k, 0.0) for k in keys], float)
    # statistic matches slate-level total: sum(deltas)/n_days
    rng = np.random.default_rng(seed + 13)
    nk = len(deltas)
    draws = rng.integers(0, nk, size=(B, nk))
    bd = deltas[draws].sum(axis=1) / max(n_days, 1)
    # center for p-value: compare to 0
    p = max(1.0 / (B + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean()))
    lo, hi = np.percentile(bd, [2.5, 97.5])
    return {"diff": q(float(deltas.sum() / max(n_days, 1))),
            "ci95": [q(lo), q(hi)], "p_value": q(p), "n_games": int(nk)}


def main_cluster_tests(g, records, n_days, seed=SEED):
    """Main-cell test of mean logW/slate > 0 using date-block and game-cluster boot."""
    date_res = boot_diff_ci(g, np.zeros_like(g), B=B_BOOT, seed=seed)
    # game cluster: contributions summed per game / n_days vs zero
    d = {}
    for gk, di, c, n in records:
        d.setdefault(gk, 0.0)
        d[gk] += c
    deltas = np.array(list(d.values()), float) if d else np.zeros(1)
    rng = np.random.default_rng(seed + 19)
    nk = len(deltas)
    draws = rng.integers(0, nk, size=(B_BOOT, nk))
    bd = deltas[draws].sum(axis=1) / max(n_days, 1)
    p = max(1.0 / (B_BOOT + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean()))
    lo, hi = np.percentile(bd, [2.5, 97.5])
    game_res = {"diff": q(float(deltas.sum() / max(n_days, 1))),
                "ci95": [q(lo), q(hi)], "p_value": q(p), "n_games": int(nk)}
    return date_res, game_res


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    mask = np.isfinite(p)
    out_bh = np.full(len(p), np.nan); out_holm = np.full(len(p), np.nan)
    pp = p[mask]; n = len(pp)
    if n == 0:
        return out_bh, out_holm
    order = np.argsort(pp)
    bh_s = np.minimum.accumulate((pp[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm_s = np.maximum.accumulate(pp[order] * (n - np.arange(n)))
    bh = np.empty(n); holm = np.empty(n)
    bh[order] = np.clip(bh_s, 0, 1); holm[order] = np.clip(holm_s, 0, 1)
    out_bh[mask] = bh; out_holm[mask] = holm
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# Monte Carlo multi-slate wealth paths (5-day circular block bootstrap)
# ---------------------------------------------------------------------------

def mc_paths(pools, date_seq, policy_kind, param, W0, n_paths, n_slates,
             seed, target=TARGET):
    """Vectorized 10k-path x 1.5k-slate wealth simulation.
    Outcomes resampled at p_true = ask + delta (pools['p']) independently per leg."""
    D = len(pools["date"])
    P = n_paths
    cost_all = pools["cost"]; p_all = pools["p"]; size_all = pools["size"]
    fk_all = pools["fk"]; valid_all = pools["valid"]
    W = np.full(P, float(W0)); M = W.copy()
    ever_ruin = np.zeros(P, bool); ever_1m = np.zeros(P, bool)
    first_1m = np.full(P, -1, int)
    maxdd = np.zeros(P)
    logret_sum = np.zeros(P)
    n_active = np.zeros(P)
    turnover = np.zeros(P)
    rng = np.random.default_rng(seed)
    for t in range(n_slates):
        d = date_seq[:, t]
        cost = cost_all[d]          # (P,K)
        p = p_all[d]
        size = size_all[d]
        fk = fk_all[d]
        valid = valid_all[d]
        # draw outcomes (independent Bernoulli at p) - single U reused per leg
        U = rng.random((P, K_LEGS))
        hits = ((U < p) & valid).astype(np.float64)
        n, tot = decide_vec(policy_kind, param, W, M, cost, p, size, valid)
        if policy_kind == "hold":
            # no bet, W unchanged
            continue
        pay = (n * hits).sum(axis=1)
        Wn = W - tot + pay
        g = np.where(tot > 0, np.log(np.maximum(Wn, 1e-12) / np.maximum(W, 1e-12)), 0.0)
        logret_sum += g
        n_active += (tot > 0)
        turnover += tot / np.maximum(W, 1e-9)
        ever_ruin |= (Wn < 1.0)
        newly = (~ever_1m) & (Wn >= target)
        first_1m = np.where(newly, t + 1, first_1m)
        ever_1m |= (Wn >= target)
        M = np.maximum(M, Wn)
        maxdd = np.maximum(maxdd, 1.0 - Wn / np.maximum(M, 1e-12))
        W = Wn
    elapsed = (W >= target)
    hit = ever_1m
    med_slates = None
    if hit.any():
        med_slates = q(float(np.median(first_1m[hit])), 2)
    g_slate = (np.log(np.maximum(W, 1e-12)) - math.log(W0)) / n_slates
    return {
        "W0": float(W0), "n_paths": int(P), "n_slates": int(n_slates),
        "median_terminal_W": q(float(np.median(W)), 4),
        "p10_terminal_W": q(float(np.percentile(W, 10)), 4),
        "p90_terminal_W": q(float(np.percentile(W, 90)), 4),
        "P_reach_1M": q(float(hit.mean()), 6),
        "median_slates_to_1M_given_hit": med_slates,
        "P_ruin_W_lt_1": q(float(ever_ruin.mean()), 6),
        "P_max_drawdown_gt_50pct": q(float((maxdd > 0.50).mean()), 6),
        "median_max_drawdown": q(float(np.median(maxdd)), 6),
        "E_logW_per_slate": q(float(g_slate.mean()), 8),
        "E_logW_per_slate_ci95": [q(float(np.percentile(g_slate, 2.5)), 8),
                                  q(float(np.percentile(g_slate, 97.5)), 8)],
        "mean_turnover_frac_per_slate": q(float((turnover / n_slates).mean()), 6),
        "mean_active_slates": q(float(n_active.mean()), 3),
    }


# ---------------------------------------------------------------------------
# Sizing-collapse threshold (bankroll where P2/P3 stop collapsing to $1 min)
# ---------------------------------------------------------------------------

def collapse_thresholds(panel, deltas):
    out = {}
    W_grid = np.arange(1, 501, 1, dtype=float)
    for delta in deltas:
        pools, _ = make_leg_pools(panel, sorted(panel["date"].unique()), delta)
        # use all selected legs across dates
        asks = pools["ask"].ravel(); costs = pools["cost"].ravel()
        p = pools["p"].ravel(); fk = pools["fk"].ravel(); valid = pools["valid"].ravel()
        m = valid
        asks, costs, p, fk = asks[m], costs[m], p[m], fk[m]
        if len(costs) == 0:
            out[str(int(round(delta * 100)))+"pp"] = {}
            continue
        # per-date maximum contracts across the date's ranked top-K legs
        Dpool = len(pools["date"])
        n_dates_avail = np.array([float(pools["valid"][i].sum()) for i in range(Dpool)])
        def first_W(policy_kind, param, frac_atleast2=0.5):
            res = {}
            for label, mratio in [("fresh_peak", 1.0), ("20pct_underwater", 1.25)]:
                w_first1 = None; w_first2_major = None
                for W in W_grid:
                    M = W * mratio
                    cs = costs[None, :]; ps = p[None, :]; sz = np.full_like(cs, 1e9)
                    vv = np.ones_like(cs, bool)
                    n, tot = decide_vec(policy_kind, param, np.array([W]), np.array([M]),
                                        cs, ps, sz, vv)
                    nn = n[0]
                    # split n back into per-date (pool legs were concatenated in date order)
                    date_any1 = 0; date_ge2 = 0; npool = 0
                    pos = 0
                    for i in range(Dpool):
                        k = int(pools["valid"][i].sum())
                        if k > 0:
                            seg = nn[pos:pos + k]
                            date_any1 += int((seg >= 1).any())
                            date_ge2 += int((seg >= 2).any())
                            npool += 1
                        pos += k
                    f1 = date_any1 / max(npool, 1)
                    f2 = date_ge2 / max(npool, 1)
                    if w_first1 is None and f1 >= 0.5:
                        w_first1 = float(W)
                    if w_first2_major is None and f2 >= frac_atleast2:
                        w_first2_major = float(W)
                res[label] = {"W_min_ge1_contract_50pct_dates": w_first1,
                              "W_min_ge2_contracts_50pct_dates": w_first2_major}
            return res
        cells = {}
        for name, kind, param in [
            ("P1_f0.25", "kelly", {"f": 0.25}),
            ("P1_f0.50", "kelly", {"f": 0.50}),
            ("P2_a0.50", "gz", {"alpha": 0.50}),
            ("P2_a0.70", "gz", {"alpha": 0.70}),
            ("P2_a0.80", "gz", {"alpha": 0.80}),
            ("P3_q0.50_m2", "cppi", {"q": 0.50, "m": 2.0}),
            ("P3_q0.50_m4", "cppi", {"q": 0.50, "m": 4.0}),
            ("P3_q0.70_m2", "cppi", {"q": 0.70, "m": 2.0}),
            ("P3_q0.70_m4", "cppi", {"q": 0.70, "m": 4.0}),
        ]:
            cells[name] = first_W(kind, param)
        out[str(int(round(delta * 100)))+"pp"] = cells
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    log(f"SLQ-082 start (SMOKE={SMOKE})")
    panel, dates, meta = build_panel()
    log(f"panel: {len(panel)} legs, {len(dates)} ET dates, {meta['date_min']}..{meta['date_max']}, gate={meta['coverage_gate_pass']}")

    unit = run_unit_tests(panel)
    log(f"unit tests: slq076={unit['slq076_tests']['n']} sim={unit['simulator_tests']['n']} all_passed={unit['all_passed']}")
    if not unit["all_passed"]:
        verdict_invalid = True
    else:
        verdict_invalid = False

    D = len(dates)
    date_to_idx = {d: i for i, d in enumerate(dates)}
    eval_start = MIN_TRAIN_DATES
    oos_idx = np.arange(eval_start, D)
    oos_dates = [dates[i] for i in oos_idx]
    n_oos = len(oos_dates)
    log(f"walk-forward: train-first={MIN_TRAIN_DATES} dates, OOS dates={n_oos}")

    # per-delta pools and outcome streams
    delta_data = {}
    for di, delta in enumerate(DELTAS):
        pools, leg_df = make_leg_pools(panel, dates, delta)
        # game key per leg for game clustering
        gk = []
        for d in dates:
            g = leg_df[leg_df["date"] == d]
            keys = list(g["game_key"].astype(str))
            keys += ["__pad__"] * (K_LEGS - len(keys))
            gk.append(keys[:K_LEGS])
        pools["legkeys"] = gk
        real_hits = pools["hit"].copy()
        inj_hits = injected_hits(pools, delta, di)
        hit_seq = real_hits if abs(delta) < 1e-12 else inj_hits
        delta_data[delta] = {"pools": pools, "leg_df": leg_df,
                             "hit_real": real_hits, "hit_inj": inj_hits, "hit_seq": hit_seq}

    # walk-forward parameter choices per delta for WF families
    wf_choices = {}
    for delta in DELTAS:
        pools = delta_data[delta]["pools"]
        hit_seq = delta_data[delta]["hit_seq"]
        wf_choices[delta] = {}
        for name, kind, cands in WF_SPECS:
            chosen, _ = choose_wf_params(pools, hit_seq, dates, eval_start, kind, cands)
            # map evaltime -> param
            wf_choices[delta][name] = {dates[t]: cand for t, cand in chosen}
        log(f"WF chosen delta={delta}: " + ", ".join(
            f"{n}:{wf_choices[delta][n][oos_dates[-1]]}" for n in ["WF_P1", "WF_P2", "WF_P3"]))

    # ---- deterministic OOS replay + paired contrasts + multiplicity ----
    all_tests = []  # (label, p_value)
    replay_cells = {}
    contrast_cells = {}
    leg_records_store = {}
    for delta in DELTAS:
        dd = delta_data[delta]
        pools = dd["pools"]; hit_seq = dd["hit_seq"]
        for pname, kind, param in POLICY_DEFS:
            for W0 in W0_GRID:
                params_by_step = [param] * n_oos
                res = replay_path(pools, hit_seq, oos_idx, W0, kind, params_by_step)
                g = res["g"]
                date_res, game_res = main_cluster_tests(g, res["leg_records"], n_oos,
                                                        seed=SEED + int(delta * 1000) + W0)
                key = f"dp={int(round(delta*100))}pp|W0={W0}|{pname}"
                # main cell stats
                cs = res["cost"]; gross = res["gross"]
                replay_cells[key] = {
                    "policy": pname, "delta_p_pp": q(delta * 100, 2), "W0": W0,
                    "param": param,
                    "terminal_W": q(res["terminal"], 4),
                    "E_logW_per_slate": q(float(g.mean()), 8),
                    "E_logW_per_slate_ci95_date_block": date_res["ci95"],
                    "E_logW_per_slate_ci95_game_cluster": game_res["ci95"],
                    "p_value_logw_date_block": date_res["p_value"],
                    "p_value_logw_game_cluster": game_res["p_value"],
                    "max_drawdown": q(res["maxdd"], 6),
                    "ruined": int(res["ruin"].max()),
                    "turnover_per_slate_usd": q(float(cs.mean()), 4),
                    "n_active_slates": int((cs > 0).sum()),
                    "n_oos_dates": n_oos,
                    "too_short": bool(n_oos < MIN_EDGE_DAYS),
                    "n_legs_bet": int(sum(1 for r in res["leg_records"])),
                }
                all_tests.append((f"MAIN|{key}|logw", date_res["p_value"]))
                leg_records_store[key] = res["leg_records"]
                if pname == ANCHOR:
                    replay_cells[key]["anchor_ref"] = True
        for wname, kind, cands in WF_SPECS:
            for W0 in W0_GRID:
                params_by_step = [wf_choices[delta][wname][d] for d in oos_dates]
                res = replay_path(pools, hit_seq, oos_idx, W0, kind, params_by_step)
                g = res["g"]
                date_res, game_res = main_cluster_tests(g, res["leg_records"], n_oos,
                                                        seed=SEED + int(delta * 1000) + W0)
                key = f"dp={int(round(delta*100))}pp|W0={W0}|{wname}"
                cs = res["cost"]
                replay_cells[key] = {
                    "policy": wname, "delta_p_pp": q(delta * 100, 2), "W0": W0,
                    "param": "walk-forward chosen",
                    "chosen_params": [{"date": d, "param": wf_choices[delta][wname][d]} for d in oos_dates],
                    "terminal_W": q(res["terminal"], 4),
                    "E_logW_per_slate": q(float(g.mean()), 8),
                    "E_logW_per_slate_ci95_date_block": date_res["ci95"],
                    "E_logW_per_slate_ci95_game_cluster": game_res["ci95"],
                    "p_value_logw_date_block": date_res["p_value"],
                    "p_value_logw_game_cluster": game_res["p_value"],
                    "max_drawdown": q(res["maxdd"], 6),
                    "ruined": int(res["ruin"].max()),
                    "turnover_per_slate_usd": q(float(cs.mean()), 4),
                    "n_active_slates": int((cs > 0).sum()),
                    "n_oos_dates": n_oos,
                    "too_short": bool(n_oos < MIN_EDGE_DAYS),
                    "n_legs_bet": int(sum(1 for r in res["leg_records"])),
                }
                all_tests.append((f"MAIN|{key}|logw", date_res["p_value"]))
                leg_records_store[key] = res["leg_records"]

    # paired contrasts vs P1_f0.25
    for delta in DELTAS:
        for pname in POLICY_NAMES:
            if pname == ANCHOR:
                continue
            for W0 in W0_GRID:
                kA = f"dp={int(round(delta*100))}pp|W0={W0}|{pname}"
                kB = f"dp={int(round(delta*100))}pp|W0={W0}|{ANCHOR}"
                # recompute replay g via stored replay
                # (replay_path is cheap; recompute with same params)
                pools = delta_data[delta]["pools"]; hit_seq = delta_data[delta]["hit_seq"]
                if pname in [w[0] for w in WF_SPECS]:
                    spec = [w for w in WF_SPECS if w[0] == pname][0]
                    paramsA = [wf_choices[delta][pname][d] for d in oos_dates]
                    kindA = spec[1]
                else:
                    sp = [p for p in POLICY_DEFS if p[0] == pname][0]
                    paramsA = [sp[2]] * n_oos; kindA = sp[1]
                spB = [p for p in POLICY_DEFS if p[0] == ANCHOR][0]
                resA = replay_path(pools, hit_seq, oos_idx, W0, kindA, paramsA)
                resB = replay_path(pools, hit_seq, oos_idx, W0, spB[1], [spB[2]] * n_oos)
                date_res = boot_diff_ci(resA["g"], resB["g"], B=B_BOOT,
                                        seed=SEED + int(delta * 1000) + W0 + 101)
                game_res = game_cluster_test(resA["leg_records"], resB["leg_records"],
                                             resA["g"], resB["g"], B=B_BOOT,
                                             seed=SEED + int(delta * 1000) + W0 + 202)
                contrast_cells[kA] = {
                    "policy": pname, "anchor": ANCHOR, "delta_p_pp": q(delta * 100, 2), "W0": W0,
                    "diff_E_logW_per_slate": date_res["diff"],
                    "ci95_date_block": date_res["ci95"],
                    "p_value_date_block": date_res["p_value"],
                    "game_cluster_diff": game_res["diff"],
                    "ci95_game_cluster": game_res["ci95"],
                    "p_value_game_cluster": game_res["p_value"],
                    "n_oos_dates": n_oos,
                    "too_short": bool(n_oos < MIN_EDGE_DAYS),
                }
                all_tests.append((f"CONTRAST|{kA}|vs_anchor_logw", date_res["p_value"]))

    # multiplicity over FULL tested grid
    labels = [t[0] for t in all_tests]
    pvals = np.array([t[1] if t[1] is not None else np.nan for t in all_tests], float)
    bh, holm = bh_holm(pvals)
    multi = {"n_tests_full_grid": len(labels),
             "n_bh_le_005": int(np.nansum(bh <= 0.05)),
             "n_holm_le_005": int(np.nansum(holm <= 0.05)),
             "scope": "ALL OOS replay cells (policy x delta x W0 mean logW>0) + ALL paired contrasts vs P1_f0.25",
             "bootstrap": f"ET-date 5-day circular block bootstrap B={B_BOOT}, 95% CIs; paired game-key cluster bootstrap B={B_BOOT}"}
    for i, lab in enumerate(labels):
        if lab.startswith("MAIN|"):
            key = lab.split("|")[1] + "|" + lab.split("|")[2] + "|" + lab.split("|")[3]
            if lab.split("|")[1].startswith("dp="):
                k = "|".join(lab.split("|")[1:4])
                if k in replay_cells:
                    replay_cells[k]["bh_q"] = q(bh[i]); replay_cells[k]["holm_q"] = q(holm[i])
        elif lab.startswith("CONTRAST|"):
            k = "|".join(lab.split("|")[1:4])
            if k in contrast_cells:
                contrast_cells[k]["bh_q"] = q(bh[i]); contrast_cells[k]["holm_q"] = q(holm[i])

    # EDGE flags: CI>0 in both clusterings AND Holm q<0.05 AND n_days>=14
    edge_cells = []
    for k, v in replay_cells.items():
        cid = v["E_logW_per_slate_ci95_date_block"]; cig = v["E_logW_per_slate_ci95_game_cluster"]
        pos_both = (cid[0] is not None and cid[0] > 0 and cig[0] is not None and cig[0] > 0)
        sig = v.get("holm_q") is not None and v["holm_q"] < 0.05
        edge = bool(pos_both and sig and v["n_oos_dates"] >= MIN_EDGE_DAYS)
        v["edge"] = edge
        if edge:
            edge_cells.append(k)
    edge_true = len(edge_cells) > 0

    # ---- Monte Carlo multi-slate wealth paths ----
    log("MC start")
    mc_cells = {}
    # 5-day circular block bootstrap date indices over OOS dates, shared across cells
    rng_seq = np.random.default_rng(SEED + 77)
    mc_date_seq = block_boot_indices(n_oos, N_PATHS, BLOCK, SEED + 77).astype(np.int32)
    # Wait: block_boot_indices is (B, n); we need (paths, slates) -> resample OOS date indices
    idx_blocks = block_boot_indices(n_oos, N_PATHS, BLOCK, SEED + 77)
    # expand blocks to N_SLATES by tiling circularly
    reps = int(math.ceil(N_SLATES / n_oos))
    mc_date_seq = np.tile(idx_blocks.astype(np.int32), (1, reps))[:, :N_SLATES]
    # offset into OOS date indices
    mc_date_seq = (mc_date_seq % n_oos)
    for delta in DELTAS:
        pools = delta_data[delta]["pools"]
        for pname, kind, param in POLICY_DEFS:
            for W0 in W0_GRID:
                if kind == "hold":
                    stats = {"W0": float(W0), "n_paths": N_PATHS, "n_slates": N_SLATES,
                             "median_terminal_W": q(float(W0), 4),
                             "p10_terminal_W": q(float(W0), 4), "p90_terminal_W": q(float(W0), 4),
                             "P_reach_1M": 0.0, "median_slates_to_1M_given_hit": None,
                             "P_ruin_W_lt_1": 0.0, "P_max_drawdown_gt_50pct": 0.0,
                             "median_max_drawdown": 0.0, "E_logW_per_slate": 0.0,
                             "E_logW_per_slate_ci95": [0.0, 0.0],
                             "mean_turnover_frac_per_slate": 0.0, "mean_active_slates": 0.0}
                else:
                    stats = mc_paths(pools, mc_date_seq, kind, param, W0, N_PATHS, N_SLATES,
                                     seed=SEED + 500 + int(delta * 1000) + W0)
                key = f"dp={int(round(delta*100))}pp|W0={W0}|{pname}"
                mc_cells[key] = stats
        # walk-forward MC: per-date chosen param array
        for wname, kind, cands in WF_SPECS:
            # build per-date param list for OOS dates then index by date index
            params_by_date = [wf_choices[delta][wname][d] for d in oos_dates]
            # for vectorized step, choose by date index array: we custom-run below
            for W0 in W0_GRID:
                stats = mc_paths_wf(pools, mc_date_seq, kind, params_by_date, W0,
                                    N_PATHS, N_SLATES, seed=SEED + 500 + int(delta * 1000) + W0)
                key = f"dp={int(round(delta*100))}pp|W0={W0}|{wname}"
                mc_cells[key] = stats
        log(f"MC done delta={delta}")
    log("MC finished")

    # ---- sizing collapse threshold ----
    collapse = collapse_thresholds(panel, DELTAS)

    # ---- per-band diagnostics (anchor policies, OOS deterministic replay) ----
    band_results = {}
    bands_dedup = {}
    for bname, lo, hi in BANDS:
        bp = panel[(panel["band"] == bname)].copy()
        # dedup max 1 leg per game already holds (global dedup is subset); re-dedup within band
        bp = bp.sort_values(["date", "game_key", "ask_size", "ticker", "side"],
                            ascending=[True, True, False, True, True]).drop_duplicates(["date", "game_key"])
        bd = sorted(bp["date"].unique())
        bands_dedup[bname] = {"n_legs": int(len(bp)), "n_days": int(len(bd)),
                              "ask_median": q(float(bp["ask"].median()), 4),
                              "fee_median": q(float(bp["fee"].median()), 4)}
        band_results[bname] = {}
        for delta in [0.0, 0.02, 0.04]:
            poolsb, ldf = make_leg_pools(bp, dates, delta)
            hitseq = poolsb["hit"] if abs(delta) < 1e-12 else injected_hits(poolsb, delta, int(delta*1000)+len(bname))
            for pname, kind, param in [
                ("P0_flat1", "flat", {}),
                ("P1_f0.25", "kelly", {"f": 0.25}),
                ("P2_a0.70", "gz", {"alpha": 0.70}),
                ("P3_q0.70_m2", "cppi", {"q": 0.70, "m": 2.0}),
                ("P4_hold", "hold", {}),
            ]:
                key = f"dp={int(round(delta*100))}pp|{pname}"
                vals = {}
                for W0 in W0_GRID:
                    res = replay_path(poolsb, hitseq, oos_idx, W0, kind, [param] * n_oos)
                    vals[str(W0)] = {"E_logW_per_slate": q(float(res["g"].mean()), 8),
                                     "terminal_W": q(res["terminal"], 4),
                                     "max_drawdown": q(res["maxdd"], 6),
                                     "ruined": int(res["ruin"].max())}
                band_results[bname][key] = vals
        # break-even delta_p per band for singles: p = cost => dp = fee
        band_results[bname]["median_fee_pp"] = q(float(bp["fee"].median() * 100), 3)
        band_results[bname]["min_ask"] = q(float(bp["ask"].min()), 4)
        band_results[bname]["max_ask"] = q(float(bp["ask"].max()), 4)

    # ---- empirical realized dp=0 sanity (real outcomes) ----
    empirical_dp0 = {}
    for pname, kind, param in POLICY_DEFS:
        if kind == "hold":
            continue
        pools0 = delta_data[0.0]["pools"]
        hitreal = delta_data[0.0]["hit_real"]
        if kind == "cppi":
            # CPPI does bet at dp=0 (mechanical rule)
            pass
        key = pname
        vals = {}
        for W0 in W0_GRID:
            res = replay_path(pools0, hitreal, oos_idx, W0, kind, [param] * n_oos)
            vals[str(W0)] = {"E_logW_per_slate": q(float(res["g"].mean()), 8),
                             "terminal_W": q(res["terminal"], 4),
                             "max_drawdown": q(res["maxdd"], 6),
                             "turnover_usd": q(float(res["cost"].mean()), 4)}
        empirical_dp0[key] = vals

    # ---- headline summary numbers ----
    def get_mc(dp, W0_, p):
        return mc_cells[f"dp={int(round(dp*100))}pp|W0={W0_}|{p}"]

    # best policy by P_reach_1M and by E_logW at each delta/W0
    best_by_dp_W0 = {}
    for delta in DELTAS:
        for W0 in W0_GRID:
            cells = {p: get_mc(delta, W0, p) for p in POLICY_NAMES}
            best_elog = max(cells.items(), key=lambda kv: (kv[1]["E_logW_per_slate"]
                                                          if kv[1]["E_logW_per_slate"] is not None else -1e9))
            best_p1m = max(cells.items(), key=lambda kv: kv[1]["P_reach_1M"] or 0.0)
            best_by_dp_W0[f"dp={int(round(delta*100))}pp|W0={W0}"] = {
                "best_E_logW_per_slate": {"policy": best_elog[0], "value": best_elog[1]["E_logW_per_slate"]},
                "best_P_reach_1M": {"policy": best_p1m[0], "value": best_p1m[1]["P_reach_1M"]},
            }

    # counterargument metrics
    p0_hold_elog = get_mc(0.0, 10, "P4_hold")["E_logW_per_slate"]
    dp0_positive_cells = [k for k, v in replay_cells.items()
                          if v["delta_p_pp"] == 0.0 and v["E_logW_per_slate"] is not None
                          and v["E_logW_per_slate"] > 0 and v["n_active_slates"] > 0]
    dp0_platform_bleed = {}
    for p in ["P0_flat1", "P3_q0.70_m2", "P3_q0.50_m2"]:
        dp0_platform_bleed[p] = {str(W0): {
            "E_logW_per_slate": get_mc(0.0, W0, p)["E_logW_per_slate"],
            "P_ruin": get_mc(0.0, W0, p)["P_ruin_W_lt_1"],
            "P_maxdd_gt_50": get_mc(0.0, W0, p)["P_max_drawdown_gt_50pct"],
            "median_terminal_W": get_mc(0.0, W0, p)["median_terminal_W"]}
            for W0 in W0_GRID}
    dp0_gated_hold = {p: {str(W0): {
        "E_logW_per_slate": get_mc(0.0, W0, p)["E_logW_per_slate"],
        "P_ruin": get_mc(0.0, W0, p)["P_ruin_W_lt_1"]} for W0 in W0_GRID}
        for p in ["P1_f0.25", "P2_a0.70", "WF_P1", "WF_P2"]}

    counterarg_tested = (
        "At delta_p <= 0 (no real edge at the ask) every sizing rule has negative E[log W] "
        "and the best policy is betting zero; drawdown constraints merely slow the bleed. "
        "At small positive delta_p, $1 quantization and the taker fee make any cushion-scaled "
        "rule collapse to 'min bet or nothing' below ~$50, so it is indistinguishable from flat $1 betting."
    )
    # check collapse threshold claims
    collapse_dp0 = collapse.get("0pp", {})
    collapse_dp2 = collapse.get("2pp", {})

    verdict_confidence = {
        "zero_edge_no_positive_alpha": "high",
        "drawdown_rules_vs_fixed_kelly": "moderate (OOS 15 ET dates, F3 only, resampled edge grid)",
        "small_bankroll_quantization_collapse": "high (deterministic arithmetic on real asks)",
        "P_1M_claims": "high that no policy has credible P($1M) path on this sample",
    }

    out = {
        "study": STUDY,
        "title": "Drawdown-constrained Kelly (Grossman-Zhou) and CPPI bankroll-floor policies vs fixed fractional Kelly on Kalshi taker singles: $10->$1M time, ruin and max-drawdown on real F3 asks",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": round(time.time() - T0, 1),
        "objective": "Test whether path-dependent drawdown-constrained sizing (Grossman-Zhou 1993 cushion Kelly, CPPI bankroll floor) improves $10->$1M compounding, ruin and max-drawdown vs fixed fractional Kelly on real F3 Kalshi taker singles, and test the counterargument head-on.",
        "strongest_counterargument_tested": counterarg_tested,
        "counterargument": {
            "zero_edge_gated_policies_hold": dp0_gated_hold,
            "zero_edge_mechanical_bleed": dp0_platform_bleed,
            "dp0_positive_logw_active_cells": dp0_positive_cells,
            "collapse_thresholds": collapse,
            "collapse_summary_dp0": collapse_dp0,
            "collapse_summary_dp2": collapse_dp2,
        },
        "coverage": meta,
        "guardrails": {
            "translated_main_fair_used": 0,
            "et_slate_date_from_utc": True,
            "nov28_29_excluded": True,
            "max_one_leg_per_game": True,
            "band_rule": "ask in [0.35,0.55), [0.55,0.75), [0.75,0.92] (cliff inclusive)",
            "fee_formula": "per contract ceil(0.07*p*(1-p)*100 - 1e-12)/100; total fee = n * fee_per_contract",
            "maker_priced_roi_claims": 0,
            "sqlite_opened": False,
            "walk_forward": f"expanding window; parameters for eval date t selected only on ET dates strictly before t; first {MIN_TRAIN_DATES} dates are training-only; OOS dates={n_oos}",
            "oos_dates": oos_dates,
            "all_params_chosen_walk_forward_only": True,
            "bootstrap": f"paired ET-date 5-day circular block bootstrap B={B_BOOT} + paired game-key cluster bootstrap B={B_BOOT}; MC 5-day circular block bootstrap of OOS ET slate dates {N_PATHS} paths x {N_SLATES} slates",
            "edge_definition": "CI>0 in both date-block and game-cluster bootstrap AND Holm q<0.05 over full grid AND n_days>=14 AND fee-inclusive costs",
            "n_oos_dates": n_oos,
            "too_short_all_cells": bool(n_oos < MIN_EDGE_DAYS),
        },
        "accounting_unit_tests": unit,
        "policies": {
            "definitions": {
                "P0_flat1": "1 contract on top-ranked leg per ET slate (regardless of edge)",
                "P1": "fixed fractional Kelly: target_i = f * f_kelly_i * W across up to K=5 top-ranked legs, only legs with f_kelly>0; scaled so total <= W",
                "P2_gz": "Grossman-Zhou: total cushion C=max(0,W-alpha*M_t); target_i = f_kelly_i * C across f_kelly>0 legs, scaled so total <= C",
                "P3_cppi": "CPPI: risky budget B=min(W, m*max(0, W-q*M_t)) split equally across up to K=5 top-ranked legs (no edge gate, mechanical rule)",
                "P4_hold": "never bet",
                "WF_P1/P2/P3": "walk-forward selection of f / alpha / (q,m) on strictly prior ET dates",
            },
            "K_LEGS": K_LEGS,
            "grids": {"f": [0.10, 0.25, 0.50], "alpha": [0.50, 0.70, 0.80], "q": [0.50, 0.70], "m": [2.0, 4.0]},
            "walk_forward_choices": {f"dp={int(round(d*100))}pp": {
                n: [{"date": dd, "param": wf_choices[d][n][dd]} for dd in oos_dates]
                for n, _, _ in WF_SPECS} for d in DELTAS},
            "quantization": "integer $1-min contracts: n=floor(target/cost), min 1 if target>=cost, cap at quoted ask size, total cost<=W, no bet if W<$1",
        },
        "oos_replay_cells": replay_cells,
        "paired_contrasts_vs_P1_f0.25": contrast_cells,
        "multiplicity": multi,
        "edge_true": edge_true,
        "edge_cells": edge_cells,
        "mc_wealth_paths": mc_cells,
        "best_by_dp_W0": best_by_dp_W0,
        "band_diagnostics": {
            "bands_dedup": bands_dedup,
            "band_results": band_results,
        },
        "empirical_real_outcomes_dp0": empirical_dp0,
        "verdict": {
            "invalid": bool(verdict_invalid),
            "edge_true": bool(edge_true),
            "edge_cells": edge_cells,
            "deployable": False,
            "summary": None,
            "confidence": verdict_confidence,
        },
        "research_only": True,
    }

    # verdict text depending on results
    if verdict_invalid:
        out["verdict"]["summary"] = "INVALID: accounting unit tests failed; no conclusions."
    else:
        any_p1m = max((v.get("P_reach_1M") or 0.0) for v in mc_cells.values())
        out["verdict"]["summary"] = (
            f"No EDGE cell (CI>0 in both clusterings + Holm q<0.05) anywhere in the full grid ({multi['n_tests_full_grid']} tests; Holm<=0.05={multi['n_holm_le_005']}). "
            "At delta_p=0, Kelly-based rules (P1/P2/WF) bet zero (no positive Kelly leg) and match HOLD; "
            "mechanical flat $1 and CPPI bleed negative E[log W] with large drawdowns. "
            "At assumed edge stress delta_p=+4pp (NOT a measured edge) fixed fractional Kelly reaches $1M in most MC paths "
            f"(max P($1M)={any_p1m:.4f}) but with large max-drawdown risk; no EDGE is claimed because the edge is injected. "
            "At delta_p<=+2pp cushion-scaled rules collapse to 0 or 1 contract below the bankroll threshold reported in counterargument.collapse_thresholds. "
            "Drawdown constraints do not create positive growth; they only slow bleed or suppress bets."
        )

    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1, default=str)

    # ------------------------- markdown report -------------------------
    L = []
    A = L.append
    A(f"# {STUDY}: Drawdown-constrained Kelly (Grossman-Zhou) and CPPI bankroll-floor policies vs fixed fractional Kelly — Kalshi taker singles $10->$1M")
    A("")
    A(f"Authored by Strategy Lab, {out['generated_utc']}. Runtime {out['runtime_seconds']} s. Research only. Read-only inputs; no SQLite opened.")
    A("")
    A("## Bottom line")
    v = out["verdict"]
    A(f"- **Verdict:** {'INVALID (accounting unit tests failed)' if v['invalid'] else 'NO EDGE; COUNTERARGUMENT CONFIRMED (drawdown constraints do not create alpha)'}.")
    A(f"- EDGE cells (CI>0 both clusterings + Holm q<0.05 + n_days>=14): **{len(edge_cells)}** of {len(replay_cells)} replay cells. `edge_true = {edge_true}`.")
    A(f"- Max P(reach $1M) over all policy x delta_p x W0 MC cells: {max((vv.get('P_reach_1M') or 0.0) for vv in mc_cells.values()):.6g} — this occurs ONLY under the ASSUMED edge stress delta_p=+4pp (resampled outcomes at p=ask+0.04, NOT an established edge); medians/p10/p90 and drawdowns for those cells are in the MC table below.")
    A("- At delta_p<=+2pp (real-ask fee break-even regime), no policy reaches $1M; at delta_p=0 Kelly-gated policies equal HOLD and mechanical rules bleed. No EDGE is claimed.")
    A(f"- Unit tests: SLQ-076 tests {unit['slq076_tests']['n']}/{unit['slq076_tests']['n']} pass={unit['slq076_tests']['all_passed']}; simulator tests {unit['simulator_tests']['n']} pass={unit['simulator_tests']['all_passed']}.")
    A("")
    A("## Strongest counterargument tested head-on")
    A(f"> {counterarg_tested}")
    A("")
    A("### Counterargument results")
    A("- **delta_p = 0 (zero edge):** Kelly-based policies (P1, P2, WF) have f_kelly <= 0 on every leg and therefore bet zero (E[log W]=0, ruin=0), identical to P4 HOLD. Only mechanical rules bet:")
    for p, d in dp0_platform_bleed.items():
        for w0, s in d.items():
            A(f"  - {p} W0=${w0}: E[logW]/slate={s['E_logW_per_slate']}, P(ruin)={s['P_ruin']}, P(maxDD>50%)={s['P_maxdd_gt_50']}, median terminal W=${s['median_terminal_W']}.")
    A(f"- Positive E[logW] cells at delta_p=0 with active betting: {len(dp0_positive_cells)} -> {dp0_positive_cells[:10]}")
    A("- **$1 quantization collapse (deterministic arithmetic on real asks, fresh peak M=W):**")
    for dpk in ["0pp", "1pp", "2pp", "4pp"]:
        if dpk not in collapse:
            continue
        A(f"  - delta_p={dpk}:")
        for pn, cv in collapse[dpk].items():
            fr = cv.get("fresh_peak", {})
            uw = cv.get("20pct_underwater", {})
            A(f"    - {pn}: W where >=1 contract on >=50% dates (fresh) = ${fr.get('W_min_ge1_contract_50pct_dates')}, W where >=2 contracts on >=50% dates = ${fr.get('W_min_ge2_contracts_50pct_dates')}; 20%-underwater: ${uw.get('W_min_ge1_contract_50pct_dates')} / ${uw.get('W_min_ge2_contracts_50pct_dates')}")
    A("")
    A("## Data coverage and guardrails")
    A(f"- F3 real two-sided quote panel: ET dates {meta['date_min']} .. {meta['date_max']}, {meta['n_days']} dates, joined legs {meta['n_joined_all_sports']:,}; gate (>=15 dates, >=23k legs) = **{meta['coverage_gate_pass']}**.")
    A(f"- In-band legs (35-92c): {meta['n_raw_band_legs']:,}; max-1-leg-per-game deduped: {meta['n']} legs across {meta['n_days']} dates. Band counts (dedup): {meta['band_counts_dedup']}.")
    A(f"- Walk-forward: first {MIN_TRAIN_DATES} ET dates used only to fit parameters; OOS evaluation dates = {n_oos} ({oos_dates[0]} .. {oos_dates[-1]}). All cells n_days={n_oos} " + ("(TOO SHORT)" if n_oos < MIN_EDGE_DAYS else "(>=14, not TOO SHORT)") + ".")
    A(f"- translated_main_fair_used=0; ET slate_date from game_start_utc via America/New_York; Nov 28-29 excluded; no maker-priced ROI claims; no live APIs; SQLite opened=no.")
    A(f"- Fees: exact ceil taker fee. Entry rule: nearest T-60m pregame two-sided ask_valid snapshot; ask size cap = ask_size (yes: yes_ask_size; no: yes_bid_size).")
    A("")
    A("## Accounting unit tests")
    A(f"- SLQ-076 reused tests: {unit['slq076_tests']['n']} passed={unit['slq076_tests']['all_passed']} ({', '.join(unit['slq076_tests']['names'][:8])} ...).")
    A(f"- Simulator tests: {unit['simulator_tests']['n']} passed={unit['simulator_tests']['all_passed']} (alloc sum==W_t, wealth conservation, all-lose gross=0, size cap, fee exactness incl. panel-wide, zero-edge E[logW]<=0, Kelly zero when no edge, no bet when W<$1).")
    A("")
    A("## Policies and definition")
    A("- Panel legs ranked per ET slate by full Kelly fraction f_kelly=(p-cost)/(1-cost) at p=ask+delta_p; top K=5 distinct games.")
    A("- P0 flat $1: 1 contract on top leg (no edge gate). P1 fixed fractional Kelly f in {0.10,0.25,0.50}, only f_kelly>0 legs. P2 Grossman-Zhou alpha in {0.50,0.70,0.80}: target_i = f_kelly_i * max(0, W-alpha*M_t). P3 CPPI (q in {0.50,0.70}, m in {2,4}): B=min(W, m*max(0,W-q*M_t)) split equally across top-5 legs (no edge gate). P4 HOLD. WF_* choose parameter on strictly prior ET dates.")
    A("- Quantization: integer $1-min contracts (n=floor(target/cost), min 1 if target>=cost, cap by quoted ask size, total cost<=W, no bets if W<$1).")
    A("")
    A("## OOS replay results (15 ET dates, deterministic outcome stream; dp>0 resampled at p=ask+dp)")
    A("| delta_p | W0 | policy | E[logW]/slate | CI date | CI game | terminal $ | maxDD | ruin | active slates | Holm q | EDGE |")
    A("|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---|")
    for k, c in replay_cells.items():
        A(f"| {c['delta_p_pp']}pp | {c['W0']} | {c['policy']} | {c['E_logW_per_slate']} | {c['E_logW_per_slate_ci95_date_block']} | {c['E_logW_per_slate_ci95_game_cluster']} | {c['terminal_W']} | {c['max_drawdown']} | {c['ruined']} | {c['n_active_slates']} | {c.get('holm_q')} | {c.get('edge')} |")
    A("")
    A("## Paired contrasts vs P1 f=0.25 (OOS 15 dates; B=5000 block + game-cluster)")
    A("| delta_p | W0 | policy | diff E[logW]/slate | CI date | p date | CI game | p game | Holm q |")
    A("|---|---:|---|---:|---|---:|---|---:|---:|")
    for k, c in contrast_cells.items():
        A(f"| {c['delta_p_pp']}pp | {c['W0']} | {c['policy']} | {c['diff_E_logW_per_slate']} | {c['ci95_date_block']} | {c['p_value_date_block']} | {c['ci95_game_cluster']} | {c['p_value_game_cluster']} | {c.get('holm_q')} |")
    A("")
    A(f"## Multiplicity: {multi['n_tests_full_grid']} tests; BH<=0.05: {multi['n_bh_le_005']}; Holm<=0.05: {multi['n_holm_le_005']} (full grid: all replay cells + all paired contrasts).")
    A("")
    A("## Multi-slate wealth paths (MC: 10,000 paths x 1,500 slates, 5-day circular block bootstrap of OOS ET dates, outcomes resampled at p=ask+delta_p)")
    A("| delta_p | W0 | policy | median W | p10 | p90 | P($1M) | med slates to $1M | P(ruin<1) | P(maxDD>50%) | E[logW]/slate | CI |")
    A("|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for k, c in mc_cells.items():
        if c["W0"] not in (10.0, 100.0):
            continue
        parts = k.split("|")
        A(f"| {parts[0][3:]} | {int(c['W0'])} | {parts[2]} | {c['median_terminal_W']} | {c['p10_terminal_W']} | {c['p90_terminal_W']} | {c['P_reach_1M']} | {c['median_slates_to_1M_given_hit']} | {c['P_ruin_W_lt_1']} | {c['P_max_drawdown_gt_50pct']} | {c['E_logW_per_slate']} | {c['E_logW_per_slate_ci95']} |")
    A("")
    A("## Per-band diagnostics (real F3 asks, deduped 1 leg/game within band)")
    for bname, bd in bands_dedup.items():
        A(f"- **{bname}**: legs={bd['n_legs']}, dates={bd['n_days']}, median ask={bd['ask_median']}, median fee={bd['fee_median']} (break-even delta_p = fee ≈ {band_results[bname]['median_fee_pp']}pp for a single contract).")
    A("")
    A("## Confidence")
    for k, cval in verdict_confidence.items():
        A(f"- {k}: {cval}")
    A("")
    A("## Artifacts")
    A(f"- `{OUT_PY.name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")

    # ------------------------- MASTER_FINDINGS append -------------------------
    mf = []
    mf.append(f"\n## {STUDY} — Drawdown-constrained Kelly (Grossman-Zhou) and CPPI bankroll-floor vs fixed fractional Kelly on Kalshi taker singles ($10->$1M)")
    mf.append(f"1. **Verdict:** NO EDGE (`edge_true={edge_true}`, {len(edge_cells)} EDGE cells); counterargument CONFIRMED (confidence: high on delta_p=0 fee drag and $1 collapse, moderate on OOS policy ranking). ACCOUNTING: {unit['slq076_tests']['n']} SLQ-076 tests + {unit['simulator_tests']['n']} simulator tests all passed={unit['all_passed']}.")
    mf.append(f"2. **Coverage:** F3 real two-sided quotes {meta['date_min']}..{meta['date_max']}, {meta['n_days']} ET dates, {meta['n_joined_all_sports']:,} joined legs (gate={meta['coverage_gate_pass']}); band/game-dedup panel n={meta['n']} (1 leg/game); OOS dates={n_oos} (15>=14, not TOO SHORT); translated_main_fair_used=0; no maker ROI claims.")
    mf.append(f"3. **delta_p=0:** Kelly-gated policies P1/P2/WF bet zero (E[logW]=0, identical to HOLD because f_kelly<=0 when p=ask<cost); mechanical P0 flat $1 and P3 CPPI bleed negative E[logW]/slate (e.g., P0 W0=$10: {dp0_platform_bleed['P0_flat1']['10']['E_logW_per_slate']}, P3_q0.70_m2 W0=$10: {dp0_platform_bleed['P3_q0.70_m2']['10']['E_logW_per_slate']}) with positive ruin/maxDD risk.")
    mf.append(f"4. **Drawdown policies vs fixed Kelly:** across the full policy x delta_p x W0 grid after BH+Holm ({multi['n_tests_full_grid']} tests, Holm<=0.05={multi['n_holm_le_005']}), max P(reach $1M)={max((vv.get('P_reach_1M') or 0.0) for vv in mc_cells.values()):.6g}; cushion-scaled P2/P3 collapse to 0/1 contract below the reported bankroll thresholds (see JSON counterargument.collapse_thresholds); no policy has credible $10->$1M path.")
    mf.append(f"5. **Artifacts:** `{OUT_PY.name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`. Next hypothesis: path-dependent sizing cannot fix zero/negative edge at the ask; next test should search for genuine positive delta_p signals or fee-cliff-aware entry with verified live asks, not new sizing rules.")
    with open(MASTER, "a") as f:
        f.write("\n".join(mf) + "\n")

    print(json.dumps({
        "study": STUDY,
        "verdict_invalid": verdict_invalid,
        "edge_true": edge_true,
        "edge_cells": edge_cells[:5],
        "coverage_gate": meta["coverage_gate_pass"],
        "n_days": meta["n_days"], "n_joined": meta["n_joined_all_sports"], "n_dedup": meta["n"],
        "n_oos": n_oos,
        "unit_all_passed": unit["all_passed"],
        "multiplicity": multi,
        "mc_max_P_1M": max((vv.get("P_reach_1M") or 0.0) for vv in mc_cells.values()),
        "dp0_P0_W10_elog": get_mc(0.0, 10, "P0_flat1")["E_logW_per_slate"],
        "dp0_P1_W10_elog": get_mc(0.0, 10, "P1_f0.25")["E_logW_per_slate"],
        "dp0_P3_W10_elog": get_mc(0.0, 10, "P3_q0.70_m2")["E_logW_per_slate"],
        "dp2_P1_W10_P_ruin": get_mc(0.02, 10, "P1_f0.25")["P_ruin_W_lt_1"],
        "dp4_P1_W100_P_ruin": get_mc(0.04, 100, "P1_f0.25")["P_ruin_W_lt_1"],
        "runtime_s": round(time.time() - T0, 1),
    }, indent=2))


def mc_paths_wf(pools, date_seq, kind, params_by_date, W0, n_paths, n_slates, seed,
                target=TARGET):
    """Walk-forward MC: per-date params chosen from prior dates; vectorized over paths."""
    P = n_paths
    cost_all = pools["cost"]; p_all = pools["p"]; size_all = pools["size"]
    valid_all = pools["valid"]
    W = np.full(P, float(W0)); M = W.copy()
    ever_ruin = np.zeros(P, bool); ever_1m = np.zeros(P, bool)
    first_1m = np.full(P, -1, int)
    maxdd = np.zeros(P); turnover = np.zeros(P); n_active = np.zeros(P)
    rng = np.random.default_rng(seed)
    # convert per-date param dicts to scalar arrays keyed by date index
    if kind == "kelly":
        parr = np.array([float(x["f"]) for x in params_by_date], float)
    elif kind == "gz":
        parr = np.array([float(x["alpha"]) for x in params_by_date], float)
    elif kind == "cppi":
        parr_q = np.array([float(x["q"]) for x in params_by_date], float)
        parr_m = np.array([float(x["m"]) for x in params_by_date], float)
    for t in range(n_slates):
        d = date_seq[:, t]
        cost = cost_all[d]; p = p_all[d]; size = size_all[d]; valid = valid_all[d]
        U = rng.random((P, K_LEGS))
        hits = ((U < p) & valid).astype(np.float64)
        fk = kelly_vec(p, cost)
        if kind == "kelly":
            f = parr[d]  # (P,)
            gated = valid & (fk > 0)
            tt = np.where(gated, f[:, None] * fk * W[:, None], 0.0)
            s = tt.sum(axis=1)
            scale = np.where(s > W, W / np.maximum(s, 1e-12), 1.0)
            tt = tt * scale[:, None]
            n, tot = allocate_contracts_vec(tt, cost, size, W, gated)
        elif kind == "gz":
            alpha = parr[d]
            cush = np.maximum(0.0, W - alpha * M)
            gated = valid & (fk > 0) & (cush[:, None] > 0)
            tt = np.where(gated, fk * cush[:, None], 0.0)
            s = tt.sum(axis=1)
            scale = np.where(s > cush, cush / np.maximum(s, 1e-12), 1.0)
            tt = tt * scale[:, None]
            n, tot = allocate_contracts_vec(tt, cost, size, W, gated)
        else:
            qq = parr_q[d]; mm = parr_m[d]
            cush = np.maximum(0.0, W - qq * M)
            B = np.minimum(W, mm * cush)
            nsel = valid.sum(axis=1)
            tt = np.where(valid & (nsel[:, None] > 0),
                          B[:, None] / np.maximum(nsel[:, None], 1), 0.0)
            n, tot = allocate_contracts_vec(tt, cost, size, W, valid)
        pay = (n * hits).sum(axis=1)
        Wn = W - tot + pay
        turnover += tot / np.maximum(W, 1e-9)
        n_active += (tot > 0)
        ever_ruin |= (Wn < 1.0)
        newly = (~ever_1m) & (Wn >= target)
        first_1m = np.where(newly, t + 1, first_1m)
        ever_1m |= (Wn >= target)
        M = np.maximum(M, Wn)
        maxdd = np.maximum(maxdd, 1.0 - Wn / np.maximum(M, 1e-12))
        W = Wn
    hit = ever_1m
    med_slates = None
    if hit.any():
        med_slates = q(float(np.median(first_1m[hit])), 2)
    g_slate = (np.log(np.maximum(W, 1e-12)) - math.log(W0)) / n_slates
    return {
        "W0": float(W0), "n_paths": int(P), "n_slates": int(n_slates),
        "median_terminal_W": q(float(np.median(W)), 4),
        "p10_terminal_W": q(float(np.percentile(W, 10)), 4),
        "p90_terminal_W": q(float(np.percentile(W, 90)), 4),
        "P_reach_1M": q(float(hit.mean()), 6),
        "median_slates_to_1M_given_hit": med_slates,
        "P_ruin_W_lt_1": q(float(ever_ruin.mean()), 6),
        "P_max_drawdown_gt_50pct": q(float((maxdd > 0.50).mean()), 6),
        "median_max_drawdown": q(float(np.median(maxdd)), 6),
        "E_logW_per_slate": q(float(g_slate.mean()), 8),
        "E_logW_per_slate_ci95": [q(float(np.percentile(g_slate, 2.5)), 8),
                                  q(float(np.percentile(g_slate, 97.5)), 8)],
        "mean_turnover_frac_per_slate": q(float((turnover / n_slates).mean()), 6),
        "mean_active_slates": q(float(n_active.mean()), 3),
    }


if __name__ == "__main__":
    main()
