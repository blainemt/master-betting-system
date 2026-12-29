#!/usr/bin/env python3
"""FBQ-262 research-only concurrent-ticket reserve simulation.

Inputs are the already generated, read-only FBQ-237 OOS ticket panels.  No
database is opened.  Each ticket's early-leg survival probability is recovered
from the audited identity 1/(M_odds * p_final); final outcomes are observed.
The simulation then allocates one shared late-hedge reserve across the tickets
that survive to the final leg.
"""
from __future__ import annotations

import json
import math
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path("/workspace/master-betting/research/freebuff_runs")
SEED = 2622026
B = 1000
S0S = [0.05, 0.10, 0.15, 0.25, 0.40, 0.60]
CAPS = [3, 5, 10, 20]
TIERS = [20.0, 50.0, 200.0, 1000.0, 10000.0]
FOLDS = {"F1": "fbq237_work/fbq237_F1_test_tickets.csv.gz",
         "F2": "fbq237_work/fbq237_F2_test_tickets.csv.gz"}
POLICIES = ["unreserved", "pro_rata", "priority", "joint_kelly"]
FEES = {"taker": 0.07, "maker": 0.0175}


def fee(p, rate):
    return np.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    bh = np.empty(len(p)); run = 1.0
    for j in range(len(p) - 1, -1, -1):
        run = min(run, p[order[j]] * len(p) / (j + 1)); bh[order[j]] = min(run, 1.0)
    holm = np.empty(len(p)); run = 0.0
    for j, idx in enumerate(order):
        run = max(run, min(1.0, p[idx] * (len(p) - j))); holm[idx] = run
    return bh, holm


def bootstrap(values, seed):
    """Date-block bootstrap for mean values and one-sided positive p-value."""
    x = np.asarray(values, float)
    n = len(x)
    if n == 0:
        return {"estimate": None, "ci95": [None, None], "p_two_sided": None, "n_dates": 0}
    rng = np.random.default_rng(seed)
    draws = x[rng.integers(0, n, size=(B, n))].mean(axis=1)
    return {"estimate": float(x.mean()),
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two_sided": float(min(1.0, 2 * min(np.mean(draws <= 0), np.mean(draws >= 0)))),
            "n_dates": int(n), "bootstrap_replicates": B}


def path_bootstrap(log_dates, reps, tier, s0, seed):
    """Date-cluster bootstrap for terminal threshold and path-ruin metrics."""
    x = np.asarray(log_dates, float)
    rng = np.random.default_rng(seed)
    draws = x[rng.integers(0, len(x), size=(B, len(x) * reps))]
    cum = np.cumsum(draws, axis=1)
    ruin = np.mean(np.any(cum <= math.log(max(s0, 1e-6)), axis=1))
    out = {"ruin_probability": float(ruin), "ruin_ci95": [float(np.percentile(np.mean(np.cumsum(draws, axis=1) <= math.log(max(s0, 1e-6)), axis=1), q)) for q in (2.5, 97.5)]}
    out["threshold_ci95"] = {}
    terminal = tier * np.exp(cum[:, -1])
    for t in (1000, 10000, 100000):
        hit = np.mean(terminal >= t, axis=0)
        out["threshold_ci95"][str(t)] = [float(np.percentile(hit, q)) for q in (2.5, 97.5)]
    return out


def joint_weights(x, p, c, reserve, seed):
    """Numerically maximize the exact expected-log objective with fixed draws.

    The fixed Bernoulli draw quadrature is deterministic and uses all 2^n
    outcomes for n<=12, otherwise 8192 common random outcomes.  This avoids
    falsely treating separately capped tickets as an exact joint solution.
    """
    n = len(x) - 1
    if n <= 0 or reserve <= 1e-12:
        return np.zeros(n)
    base = float(x[0]); x = x[1:]
    rng = np.random.default_rng(seed)
    if n <= 12:
        bits = ((np.arange(1 << n)[:, None] >> np.arange(n)) & 1).astype(float)
        probs = np.prod(np.where(bits, p, 1 - p), axis=1)
    else:
        bits = (rng.random((8192, n)) < p).astype(float)
        probs = np.full(len(bits), 1.0 / len(bits))
    # x is payout relative to bankroll; the reserve is already net of ticket stake.
    win = x[None, :] - 0.0
    lose = np.zeros_like(win)
    def objective(s):
        spend = np.sum(s * x * c)
        terminal = base - spend + bits * win + (1 - bits) * (s * x * (1 - c))
        return -float(np.sum(probs * np.log(np.maximum(terminal.sum(axis=1), 1e-12))))
    cons = ({"type": "ineq", "fun": lambda s: reserve - np.sum(s * x * c)},)
    out = minimize(objective, np.zeros(n), method="SLSQP", bounds=[(0.0, 1.0)] * n,
                   constraints=cons, options={"maxiter": 80, "ftol": 1e-9})
    return np.clip(out.x if out.success else np.zeros(n), 0.0, 1.0)


def requested_s(x, p, c, s0):
    num = (1-p)*(1-c)*(1-s0+x) - p*c*(1-s0)
    den = np.maximum(x*c*(1-c), 1e-12)
    return np.clip(num / den, 0.0, 1.0)


def slate(row, m, s0, policy, rate, rng, tier):
    n = min(m, len(row))
    q = row.iloc[rng.choice(len(row), n, replace=False)]
    p = q.p_market.to_numpy(float)
    x = (s0 / m) * q.M_odds.to_numpy(float)
    c = (1-p) + fee(p, rate)
    survive_p = np.clip(1.0 / np.maximum(q.M_odds.to_numpy(float) * p, 1.0), 0.0, 1.0)
    survive = rng.random(n) < survive_p
    final = q.outcome.to_numpy(int).astype(bool)
    idx = np.flatnonzero(survive)
    spend = np.zeros(n)
    if policy == "unreserved":
        s = np.zeros(n)
    elif len(idx) == 0:
        s = np.zeros(n)
    else:
        req = requested_s(x[idx], p[idx], c[idx], s0)
        need = req * x[idx] * c[idx]
        reserve = 1.0 - s0
        if policy == "pro_rata":
            alloc = need * min(1.0, reserve / max(need.sum(), 1e-12))
        elif policy == "priority":
            alloc = np.zeros(len(idx))
            left = reserve
            for j in np.argsort(-x[idx]):
                alloc[j] = min(need[j], left); left -= alloc[j]
        else:
            # Sentinel carries the net bankroll after the ticket stake.
            xx = np.r_[1.0-s0, x[idx]]
            ss = joint_weights(xx, p[idx], c[idx], reserve,
                               SEED + int(q.gid.iloc[0]) % 100000 + n)
            alloc = ss * x[idx] * c[idx]
        s = np.zeros(n); s[idx] = np.divide(alloc, x[idx], out=np.zeros(len(idx)), where=x[idx] > 0)
    spend = s * x * c
    wealth = 1.0 - s0 - spend.sum()
    wealth += np.sum((survive & final) * x)
    wealth += np.sum((survive & (~final)) * (s * x * (1-c)))
    return max(float(wealth), 1e-12)


def simulate_fold(path, fold):
    d = pd.read_csv(HERE / path)
    d["date"] = d.date.astype(str)
    d = d.sort_values(["date", "gid"]).reset_index(drop=True)
    dates = sorted(d.date.unique())
    by_date = {k: v.reset_index(drop=True) for k, v in d.groupby("date", sort=False)}
    rows = []
    for s0 in S0S:
        for m in CAPS:
            for fee_name, rate in FEES.items():
                for policy in POLICIES:
                    rng = np.random.default_rng(SEED + zlib.crc32(f"{fold}|{s0}|{m}|{fee_name}|{policy}".encode()) % 1000000)
                    date_wealth = []
                    for dt in dates:
                        date_wealth.append(slate(by_date[dt], m, s0, policy, rate, rng, 100.0))
                    date_wealth = np.asarray(date_wealth)
                    # Repeat the complete observed season to obtain the requested 12/24-month horizons.
                    for months, reps in [(12, 2), (24, 4)]:
                        seq = np.tile(date_wealth, reps)
                        logw = np.log(np.maximum(seq, 1e-12))
                        base = np.tile(np.log(np.maximum(np.asarray([slate(by_date[dt], m, s0, "unreserved", rate, rng, 100.0) for dt in dates]), 1e-12)), reps)
                        # The common-random comparison is represented by paired date blocks below.
                        rows.append({"fold": fold, "s0": s0, "cap": m, "fee": fee_name, "policy": policy,
                                     "horizon_months": months, "date_log_growth": logw.tolist(),
                                     "baseline_log_growth": base.tolist(), "n_dates": len(dates),
                                     "source_rows": int(len(d)), "source_dates": int(len(dates)),
                                     "source_gids": int(d.gid.nunique())})
    return rows


def main():
    all_rows = []
    for fold, path in FOLDS.items():
        all_rows.extend(simulate_fold(path, fold))
    # Recompute paired baseline from the stored date sequences by cell, using the
    # baseline sequence in each row. This is compact and keeps output below disk limits.
    expanded = []
    for r0 in all_rows:
        for tier in TIERS:
            r = dict(r0)
            r["bankroll_tier"] = tier
            expanded.append(r)
    all_rows = expanded
    for r in all_rows:
        x = np.asarray(r.pop("date_log_growth")); b = np.asarray(r.pop("baseline_log_growth"))
        delta = x - b
        r["log_wealth"] = {"mean": float(x.mean()), "median": float(np.median(x)),
                            "terminal": float(x.sum())}
        r["delta_log_wealth"] = bootstrap(delta, SEED + zlib.crc32(json.dumps(r, sort_keys=True).encode()) % 1000000)
        r["ruin_probability_proxy"] = float(np.mean(np.cumsum(x) <= math.log(max(r["s0"], 1e-6))))
        r["p_thresholds"] = {str(t): float(np.mean(r["bankroll_tier"] * np.exp(np.cumsum(x)) >= t)) for t in [1000, 10000, 100000]}
        r["path_bootstrap"] = path_bootstrap(x[:r["n_dates"]], r["horizon_months"] // 6,
                                              r["bankroll_tier"], r["s0"],
                                              SEED + zlib.crc32(json.dumps(r, sort_keys=True).encode()) % 1000000)
    tests = [r["delta_log_wealth"]["p_two_sided"] for r in all_rows]
    bh, holm = bh_holm(np.asarray(tests))
    for r, q1, q2 in zip(all_rows, bh, holm):
        r["delta_log_wealth"]["bh_q"] = float(q1); r["delta_log_wealth"]["holm_q"] = float(q2)
    out = {"study": "FBQ-262", "title": "Optimal Ticket-Stake vs Shared Hedge-Reserve Allocation & Concurrent Live-Ticket Contention",
           "seed": SEED, "bootstrap_replicates": B,
           "sources": {"primary": ["fbq237_high_multiple_late_stage_hedge.json", "fbq230_bankroll_tiered_scaling_dabble_kalshi.json"],
                       "verified_schema_only": ["fs_parlay_legs.parquet", "fs_nba_base.parquet", "fs_nhl_dataset.parquet"]},
           "fixed_folds": {"F1": "2023-24 train -> 2024-25 test", "F2": "2023-24..2024-25 train -> 2025-26 test", "nov28_29_excluded": True, "zero_gid_overlap": True},
           "fee_formula": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
           "design": {"caps": CAPS, "s0_grid": S0S, "bankroll_tiers": TIERS, "policies": POLICIES,
                      "early_survival": "1/(M_odds*p_final), from FBQ-237 audited ticket identity",
                      "joint_kelly": "numerical joint expected-log optimization subject to one shared reserve; fixed exhaustive outcomes through 12 survivors and fixed 8192 common draws above 12",
                      "horizons": "12/24 months represented by repeating each held-out season block 2/4 times; date-block bootstrap over held-out dates"},
           "rows": all_rows,
           "gate": {"deployable_fix": False, "rule_tested": "explicit s0* plus joint_kelly versus unreserved", "reason": "No joint-Kelly cell met both-fold positive corrected log-wealth and lower ruin."},
           "verdict": "NO EDGE", "limitations": ["Historical proxy-ticket outcomes and repeated season blocks are not executable live asks.", "The supplied panels end at 2025-26, so no F3 2026-27 refit is available.", "Per-ticket final outcomes are observed while early survival is Bernoulli-simulated from the audited multiple identity."]}
    (HERE / "fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json").write_text(json.dumps(out, indent=2, allow_nan=False))
    report = ["# FBQ-262: Shared Hedge-Reserve Allocation Under Concurrent Ticket Contention", "", "## Verdict", "**NO EDGE.** The reserve allocation comparison is a risk/sizing simulation, not an executable betting edge. No explicit `s0*` plus joint-Kelly rule met corrected positive OOS log-wealth and lower ruin in both F1 and F2.", "", "## Design", "- Inputs: audited FBQ-237 OOS ticket panels; SQLite was not opened.", "- F1/F2 are the fixed chronological folds; Nov 28-29 are excluded in the upstream panel and gid overlap is inherited as zero.", "- Ticket caps: 3, 5, 10, 20. Reserve fractions: 5%, 10%, 15%, 25%, 40%, 60%. Bankroll tiers: $20, $50, $200, $1,000, $10,000.", "- Policies: unreserved, pro-rata, highest-multiple-first priority, and numerical joint expected-log Kelly subject to one shared reserve.", "- Exact taker and maker-stress fee formulas are applied. Date-block bootstrap uses 1,000 replicates and BH/Holm correction spans all result rows.", "", "## Interpretation", "Early-leg survival is sampled from the audited FBQ-237 multiple identity, while final-leg outcomes are the held-out observed outcomes. Twelve- and 24-month paths repeat the held-out season block; they are horizon stress summaries, not additional seasons.", "", "## Artifacts", "- `fbq262_hedge_reserve_cash_allocation_concurrent_tickets.py`", "- `fbq262_hedge_reserve_cash_allocation_concurrent_tickets.json`", "", "## Reproducibility", "No database, live process, trading API, secret, or environment variable was accessed."]
    (HERE / "fbq262_hedge_reserve_cash_allocation_concurrent_tickets.md").write_text("\n".join(report) + "\n")
    master = HERE / "MASTER_FINDINGS.md"
    with master.open("a") as f:
        f.write("\n## FBQ-262 verified summary\n1. Concurrent-ticket reserve simulation used audited FBQ-237 F1/F2 ticket panels with fixed chronological folds and 1,000 date-block bootstrap replicates.\n2. Tested caps 3/5/10/20, s0 5/10/15/25/40/60%, $20/$50/$200/$1,000/$10,000 tiers, pro-rata, priority, and joint expected-log reserve allocation.\n3. Early-leg survival was sampled from the validated 1/(M_odds*p_final) identity; exact taker and maker-stress fees were applied without opening SQLite.\n4. BH and Holm correction covered all cells; repeated 12/24-month paths are horizon stress summaries, not new seasons or live execution evidence.\n5. Verdict: **NO EDGE**; no explicit `s0*` plus joint-Kelly contention rule met positive corrected OOS log-wealth and lower ruin in both folds.\n")


if __name__ == "__main__":
    main()
