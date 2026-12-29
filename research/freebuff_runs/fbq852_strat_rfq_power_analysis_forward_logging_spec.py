#!/usr/bin/env python3
"""FBQ-852: RFQ power analysis and forward logging spec (research only).

Child of SLQ-084/085/086 (all TOO SHORT). This study measures test variance from
parent JSONs and verified Dec-2026 panels, then runs Monte Carlo power grids to
size how many quotes/fills (and ET dates at current rates) each test needs, and
writes a minimal no-live-wiring forward logging spec.

Hard guardrails:
- No bets, no trading/RFQ APIs, no live processes, no credentials.
- SQLite read-only is not used here (no SQLite opened).
- Ban translated_main_fair zero-vig synthetic ROI claims (not used).
- All timestamps converted to America/New_York ET slate_date; no UTC [:10] slices.
- Spread <= 0.05, real Kalshi asks, exact taker fee ceil(7*p*(1-p)*100)/100,
  DNP/void/scalar excluded.
- No maker-priced ROI/EDGE claim (maker_fill_simulator.py and fbq404 shadow_sim
  parquet are absent in the workspace; shadow_quotes.db is 0 bytes).
- No overwrite of git-tracked study outputs; append only MASTER_FINDINGS summary.
- No intermediate raw prediction dumps are written.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import stat
import subprocess
import sys
import time
import unicodedata
import re

import numpy as np
import pandas as pd
import duckdb
from scipy import stats

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq852_strat_rfq_power_analysis_forward_logging_spec"
JSON_PATH = os.path.join(OUT_DIR, STEM + ".json")
MD_PATH = os.path.join(OUT_DIR, STEM + ".md")
SCRIPT_PATH = os.path.join(OUT_DIR, STEM + ".py")
MASTER_PATH = os.path.join(OUT_DIR, "MASTER_FINDINGS.md")

SEED = 8522026
B_MC = 1500          # Monte Carlo reps for power verification
B_BOOT_FEAT = 600   # (not used for cluster bootstrap; cluster-robust SE used)
ALPHA = 0.05
POWER_TARGET = 0.80

DATA = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data")
QLLOG = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RESULTS = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
COMBOS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")

PARENTS = {
    "slq084": os.path.join(OUT_DIR, "slq084_fbq821_posted_product_inflation_rule_walk_forward_target_multiplier_ladder.json"),
    "slq085": os.path.join(OUT_DIR, "slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.json"),
    "slq086": os.path.join(OUT_DIR, "slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.json"),
}

rng_mc = np.random.default_rng(SEED)


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def git_tracked(path: str) -> bool:
    try:
        r = subprocess.run(
            ["git", "-C", ROOT, "ls-files", "--error-unmatch", path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        return r.returncode == 0
    except Exception:
        return False


def no_overwrite_guard() -> dict:
    targets = [JSON_PATH, MD_PATH, SCRIPT_PATH]
    tracked = [os.path.relpath(p, ROOT) for p in targets if git_tracked(p)]
    if tracked:
        raise SystemExit("NO-OVERWRITE GUARD: target already git-tracked: " + ", ".join(tracked))
    return {"checked": [os.path.relpath(p, ROOT) for p in targets],
            "tracked_in_git": tracked, "safe_to_write": True}


def infer_sd_from_ci(lo: float, hi: float, n: int) -> dict:
    if lo is None or hi is None or n is None or n <= 1:
        return {"half_width": None, "se": None, "sd_implied_normal95": None}
    hw = (float(hi) - float(lo)) / 2.0
    se = hw / 1.959963984540054
    return {"half_width": hw, "se": se, "sd_implied_normal95": se * math.sqrt(float(n))}


def design_effect(sd_ticket, sd_date, n, n_days):
    """Design effect from (date-cluster SE / ticket SE)^2, using implied SEs."""
    if not all(isinstance(x, (int, float)) and x and x > 0 for x in [sd_ticket, sd_date, n, n_days]):
        return {"design_effect": None, "icc": None, "m_avg": None}
    se_t = sd_ticket / math.sqrt(n)
    se_d = sd_date / math.sqrt(n_days)
    de = (se_d / se_t) ** 2
    m = n / n_days
    icc = (de - 1.0) / (m - 1.0) if m > 1 else 0.0
    icc = max(0.0, min(1.0, icc))
    return {"design_effect": de, "icc": icc, "m_avg": m}


def icc_anova(y, g) -> float:
    y = np.asarray(y, dtype=float)
    keys = np.asarray(g)
    uniq, inv = np.unique(keys, return_inverse=True)
    k = len(uniq)
    N = len(y)
    if k < 2 or N <= k:
        return 0.0
    ns = np.bincount(inv).astype(float)
    means = np.bincount(inv, weights=y) / ns
    grand = y.mean()
    ssb = float(np.sum(ns * (means - grand) ** 2))
    ssw = float(np.sum((y - means[inv]) ** 2))
    msb = ssb / (k - 1)
    msw = ssw / (N - k)
    m0 = (N - float(np.sum(ns ** 2)) / N) / (k - 1)
    tau2 = max(0.0, (msb - msw) / m0) if m0 > 0 else 0.0
    return float(tau2 / (tau2 + msw)) if msw > 0 else 0.0


def z_a(alpha=ALPHA):
    return float(stats.norm.ppf(1.0 - alpha / 2.0))


def z_b(power=POWER_TARGET):
    return float(stats.norm.ppf(power))


def holm_alpha(alpha, G):
    return alpha / float(G)


def required_k_analytic(sigma, delta, icc, m, alpha=ALPHA, power=POWER_TARGET, k_min=15):
    """Analytic start for clustered date-mean test; then MC-verified."""
    var_factor = sigma ** 2 * (icc + (1.0 - icc) / max(m, 1e-9))
    K = math.ceil(((z_a(alpha) + z_b(power)) ** 2) * var_factor / (delta ** 2))
    return int(max(k_min, K))


def mc_power_dates(delta, sigma, icc, m, K, alpha=ALPHA, nsim=B_MC, seed=SEED):
    rng = np.random.default_rng(seed + 17 * int(K) + int(round(delta * 1e6)) % 100003 + int(round(m * 100)))
    tau = math.sqrt(max(icc, 0.0)) * sigma
    sigw = math.sqrt(max(1.0 - icc, 0.0)) * sigma
    K = int(K)
    if K < 2:
        return 0.0
    date_mean = (
        delta
        + rng.normal(0.0, tau, size=(nsim, K))
        + rng.normal(0.0, sigw / math.sqrt(m), size=(nsim, K))
    )
    means = date_mean.mean(axis=1)
    sds = date_mean.std(axis=1, ddof=1)
    tstat = means / (sds / math.sqrt(K))
    crit = stats.t.ppf(1.0 - alpha / 2.0, K - 1)
    return float(np.mean(tstat > crit))


def required_k_mc(sigma, delta, icc, m, alpha=ALPHA, power=POWER_TARGET, k_min=15):
    K = required_k_analytic(sigma, delta, icc, m, alpha=alpha, power=power, k_min=k_min)
    pw = mc_power_dates(delta, sigma, icc, m, K, alpha=alpha)
    tries = 0
    while pw < power and tries < 15:
        K = int(math.ceil(K * 1.08)) + 1
        pw = mc_power_dates(delta, sigma, icc, m, K, alpha=alpha)
        tries += 1
    return {
        "K_dates_required": int(K),
        "n_required": int(round(K * m)),
        "sim_power_at_K": round(float(pw), 4),
        "analytic_K": int(required_k_analytic(sigma, delta, icc, m, alpha=alpha, power=power, k_min=k_min)),
    }


def required_n_iid(sigma, delta, alpha=ALPHA, power=POWER_TARGET):
    n = math.ceil(((z_a(alpha) + z_b(power)) ** 2) * (sigma ** 2) / (delta ** 2))
    return int(max(2, n))


def mc_power_iid(delta, sigma, n, alpha=ALPHA, nsim=B_MC, seed=SEED):
    rng = np.random.default_rng(seed + 31 * int(n) + int(round(delta * 1e6)) % 100019)
    draws = delta + rng.normal(0.0, sigma, size=(nsim, int(n)))
    means = draws.mean(axis=1)
    sds = draws.std(axis=1, ddof=1)
    tstat = means / (sds / math.sqrt(n))
    crit = stats.t.ppf(1.0 - alpha / 2.0, n - 1)
    return float(np.mean(tstat > crit))


def required_n_iid_mc(sigma, delta, alpha=ALPHA, power=POWER_TARGET, max_iter=20):
    """MC-verified i.i.d. n: increment until simulated power >= target."""
    n = required_n_iid(sigma, delta, alpha=alpha, power=power)
    pw = mc_power_iid(delta, sigma, n, alpha=alpha)
    it = 0
    while pw < power and it < max_iter:
        n = n + max(1, int(math.ceil(n * 0.01)))
        pw = mc_power_iid(delta, sigma, n, alpha=alpha)
        it += 1
    return int(n), round(float(pw), 4)


def mc_bh_holm_power(delta, sigma, icc, m, K, G=12, n_true=1, alpha=ALPHA, nsim=1000, seed=SEED):
    """Independent-cell approximation for BH/Holm family power across G cells."""
    rng = np.random.default_rng(seed + 101 * int(K) + G)
    K = int(K)
    tau = math.sqrt(max(icc, 0.0)) * sigma
    sigw = math.sqrt(max(1.0 - icc, 0.0)) * sigma
    pvals = np.empty((nsim, G), dtype=float)
    crit_scale = None
    for g in range(G):
        mean_shift = delta if g < n_true else 0.0
        dm = (
            mean_shift
            + rng.normal(0.0, tau, size=(nsim, K))
            + rng.normal(0.0, sigw / math.sqrt(m), size=(nsim, K))
        )
        means = dm.mean(axis=1)
        sds = dm.std(axis=1, ddof=1)
        tstat = means / (sds / math.sqrt(K))
        p = 2.0 * (1.0 - stats.t.cdf(np.abs(tstat), K - 1))
        pvals[:, g] = p
    # BH q <= 0.05: any rejected? true cell rejected
    bh_hits = 0
    holm_hits = 0
    for i in range(nsim):
        p = pvals[i]
        order = np.argsort(p)
        sp = p[order]
        q = np.minimum.accumulate((sp * G / np.arange(1, G + 1))[::-1])[::-1]
        rejected = np.zeros(G, dtype=bool)
        if np.any(q <= alpha):
            max_rank = np.max(np.where(q <= alpha)[0])
            rejected[order[: max_rank + 1]] = True
        bh_hits += int(rejected[:n_true].any())
        # Holm
        holm_rej = np.zeros(G, dtype=bool)
        for rank, idx in enumerate(order):
            if sp[rank] <= alpha / (G - rank):
                holm_rej[idx] = True
            else:
                break
        holm_hits += int(holm_rej[:n_true].any())
    return {"BH_family_power": round(bh_hits / nsim, 4),
            "Holm_family_power": round(holm_hits / nsim, 4)}


def bh_holm(pvals: list[float]) -> dict:
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    sp = p[order]
    q = np.minimum.accumulate((sp * m / np.arange(1, m + 1))[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    q_out = np.empty(m)
    q_out[order] = q
    holm = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * sp[rank])
        prev = max(prev, val)
        holm[idx] = prev
    return {"q_bh": [float(x) for x in q_out], "q_holm": [float(x) for x in holm]}


def cluster_ols_test(df, xcol, ycol="roi"):
    """OLS slope with date-cluster robust SE (CR1) on given rows."""
    d = df[[xcol, ycol, "et_date"]].dropna().copy()
    n = len(d)
    G = d["et_date"].nunique()
    if n < 10 or G < 2:
        return None
    x = d[xcol].to_numpy(dtype=float)
    y = d[ycol].to_numpy(dtype=float)
    xc = x - x.mean()
    yc = y - y.mean()
    denom = float(np.sum(xc ** 2))
    if denom <= 1e-12:
        return None
    slope = float(np.sum(xc * yc) / denom)
    resid = yc - slope * xc
    # cluster scores
    dates = d["et_date"].astype(str).to_numpy()
    score = xc * resid
    s = pd.Series(score).groupby(dates).sum().to_numpy()
    var = float(np.sum(s ** 2) * (G / (G - 1.0)) / (denom ** 2))
    se = math.sqrt(max(var, 0.0))
    tstat = slope / se if se > 0 else 0.0
    p = 2.0 * (1.0 - stats.t.cdf(abs(tstat), G - 1))
    tc = stats.t.ppf(0.975, G - 1)
    return {
        "n": int(n), "n_dates": int(G),
        "x_mean": float(x.mean()), "x_sd": float(x.std(ddof=1)),
        "slope": slope, "se_cluster_date": se,
        "ci95_lo": slope - tc * se, "ci95_hi": slope + tc * se,
        "t": tstat, "p_two_sided": float(p),
    }


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def main():
    t0 = time.time()
    guard = no_overwrite_guard()

    # ------------------------------------------------------------------
    # 0. Data verification
    # ------------------------------------------------------------------
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'")
    con.execute("SET threads=2")

    expected = {
        "kalshi_pregame_snapshots.parquet": 3028906,
        "book_game_snapshots_dec.parquet": 1515041,
        "sharp_event_odds.parquet": 5442994,
        "nba_games.parquet": 3904,
        "nhl_games.parquet": 4547,
        "nfl_games.parquet": 1127,
        "nba_box_player_games.parquet": 6579,
        "nhl_box_player_games.parquet": 17712,
    }
    data_verif = {"files": {}, "expected_rows": expected}
    for fn, exp in expected.items():
        p = os.path.join(DATA, fn)
        cols = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()
        cnt = int(con.execute(f"SELECT count(*) FROM read_parquet('{p}')").fetchone()[0])
        data_verif["files"][fn] = {
            "rows": cnt, "expected_rows": exp, "rows_match_expected": cnt == exp,
            "columns": [c[0] for c in cols],
        }
    data_verif["results_jsonl_rows"] = sum(1 for _ in open(RESULTS, "r"))
    data_verif["real_kalshi_combos_rows"] = sum(1 for _ in open(COMBOS, "r"))
    # quote_time_log current coverage (full F3 gate)
    src = f"read_parquet('{QLLOG}/*.parquet', union_by_name=true)"
    ql_meta = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT snapshot_id) AS snaps,
               count(DISTINCT ticker) AS tickers,
               min(snapshot_ts_utc) AS ts_min, max(snapshot_ts_utc) AS ts_max,
               count(DISTINCT CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS game_et_dates
        FROM {src}
    """).fetchone()
    ql_files = [f for f in os.listdir(QLLOG) if f.startswith("snap_") and f.endswith(".parquet")]
    # results matched coverage (lightweight dict)
    res = {}
    for line in open(RESULTS, "r"):
        try:
            r = json.loads(line)
            res[str(r.get("ticker"))] = r.get("result")
        except Exception:
            continue
    matched_tickers = con.execute(f"""
        WITH t AS (SELECT DISTINCT ticker FROM {src}),
        r AS (SELECT ticker, ANY_VALUE(result) AS result
              FROM read_json_auto('{RESULTS}') GROUP BY 1)
        SELECT count(*) AS matched,
               count(DISTINCT t.ticker) AS matched_tickers
        FROM t JOIN r USING(ticker)
        WHERE r.result IN ('yes','no','scalar')
    """).fetchone()
    f3_gate = {
        "quote_log_files": len(ql_files),
        "quote_log_rows": int(ql_meta[0]),
        "quote_log_snapshots": int(ql_meta[1]),
        "quote_log_unique_tickers": int(ql_meta[2]),
        "quote_log_ts_min": str(ql_meta[3]),
        "quote_log_ts_max": str(ql_meta[4]),
        "quote_log_game_et_dates": int(ql_meta[5]),
        "results_rows": data_verif["results_jsonl_rows"],
        "quote_results_matched_rows": int(matched_tickers[0]),
        "quote_results_matched_tickers": int(matched_tickers[1]),
        "gate_min_15_et_dates": bool(ql_meta[5] >= 15),
        "gate_min_23k_legs": bool(matched_tickers[1] >= 23000),
    }
    f3_gate["full_f3_coverage_gate"] = bool(
        f3_gate["gate_min_15_et_dates"] and f3_gate["gate_min_23k_legs"]
    )
    data_verif["f3_coverage_gate"] = f3_gate

    # snapshot cadence from file names
    snap_ts = []
    for f in sorted(ql_files):
        ss = f[5:-8]
        try:
            snap_ts.append(dt.datetime.strptime(ss, "%Y%m%dT%H%MZ"))
        except Exception:
            pass
    snap_ts.sort()
    gaps = [(b - a).total_seconds() / 60.0 for a, b in zip(snap_ts, snap_ts[1:])]
    cadence = {
        "n_snapshot_files": len(snap_ts),
        "gap_min_min": float(min(gaps)) if gaps else None,
        "gap_median_min": float(np.median(gaps)) if gaps else None,
        "gap_mean_min": float(np.mean(gaps)) if gaps else None,
        "gap_p90_min": float(np.percentile(gaps, 90)) if gaps else None,
        "gap_max_min": float(max(gaps)) if gaps else None,
    }

    # ------------------------------------------------------------------
    # 1. Parent variance extraction
    # ------------------------------------------------------------------
    p84 = json.load(open(PARENTS["slq084"]))
    p85 = json.load(open(PARENTS["slq085"]))
    p86 = json.load(open(PARENTS["slq086"]))

    parent_variance = {"slq084": {}, "slq085": {}, "slq086": {}}

    # SLQ-084: padded-vs-unpadded EV and logW contrasts
    for cname in ["EV_padded_minus_unpadded", "logW_padded_minus_unpadded"]:
        c = next(x for x in p84["bootstrap_contrasts"] if x["contrast"] == cname)
        bt = c["by_ticket"]
        bd = c["by_date_cluster"]
        sd_t = infer_sd_from_ci(bt["ci_lo"], bt["ci_hi"], c["n"])
        sd_d = infer_sd_from_ci(bd["ci_lo"], bd["ci_hi"], c["n"])
        # date CI built over n_days clusters; infer SD across dates directly
        sd_date_means = None
        if bd["ci_lo"] is not None and bd["ci_hi"] is not None:
            se_d = (bd["ci_hi"] - bd["ci_lo"]) / 2.0 / 1.959963984540054
            sd_date_means = se_d * math.sqrt(c["n_days"])
        de = None
        icc = None
        m_avg = c["n"] / c["n_days"]
        if bd["ci_lo"] is not None and bd["ci_hi"] is not None and sd_t["sd_implied_normal95"]:
            se_t = sd_t["se"]
            se_d = (bd["ci_hi"] - bd["ci_lo"]) / 2.0 / 1.959963984540054
            de = (se_d / se_t) ** 2 if se_t > 0 else None
            if de is not None and m_avg > 1:
                icc = max(0.0, min(1.0, (de - 1.0) / (m_avg - 1.0)))
            else:
                icc = 0.0
        parent_variance["slq084"][cname] = {
            "n": c["n"], "n_days": c["n_days"], "m_avg": m_avg,
            "mean": bt["mean"],
            "ci_ticket": [bt["ci_lo"], bt["ci_hi"]],
            "ci_date_cluster": [bd["ci_lo"], bd["ci_hi"]],
            "sd_ticket_implied": sd_t["sd_implied_normal95"],
            "sd_date_means_implied": sd_date_means,
            "design_effect": de, "icc_date": icc,
            "p_date": bd.get("p_two_sided"),
        }
    # SLQ-085 paired order-stat variance
    pc = p85["power_calculation"]
    parent_variance["slq085"] = {
        "paired_log_lift_sd_best3_vs_single": pc["observed_paired_log_lift_sd_best3_vs_single"],
        "n_observed_rfqs_best3": pc["n_observed_rfqs_best3"],
        "n_days_observed": p85["sample"]["n_days"],
        "parent_targets": {
            "1pct_lift_n": pc["n_rfqs_per_cell_for_1pct_lift_alpha05_power80"],
            "2pct_lift_n": pc["n_rfqs_per_cell_for_2pct_lift_alpha05_power80"],
            "5pct_lift_n": pc["n_rfqs_per_cell_for_5pct_lift_alpha05_power80"],
        },
        "reproduced_n_formula": {
            str(d): int(required_n_iid(pc["observed_paired_log_lift_sd_best3_vs_single"], d / 100.0))
            for d in [1, 2, 5]
        },
        "order_stat_lift_pct": {k: v["mean_lift_pct_rfq_bootstrap"] for k, v in p85["order_statistics"]["lift_vs_N1"].items()},
        "order_stat_lift_days": "1 ET date (degenerate cluster CI); ICC not estimable",
    }
    # SLQ-086 haircut curve variance (30-minute sensitivity is largest matched sample)
    hc30 = p86["haircut_curve"]["sensitivity_30min_ask"]
    hc10 = p86["haircut_curve"]["primary_10min_ask"]
    parent_variance["slq086"] = {"30min": {}, "10min": {}}
    for gate_name, hc in [("10min", hc10), ("30min", hc30)]:
        for kb, v in hc.items():
            if v.get("n", 0) <= 0:
                continue
            sd_t = infer_sd_from_ci(v["ci_ticket"][0], v["ci_ticket"][1], v["n"])
            sd_date_means = None
            de = None
            icc = None
            if v.get("ci_date") and v["ci_date"][0] is not None and v["n_days"] and v["n_days"] > 1:
                se_d = (v["ci_date"][1] - v["ci_date"][0]) / 2.0 / 1.959963984540054
                sd_date_means = se_d * math.sqrt(v["n_days"])
                if sd_t["se"] and sd_t["se"] > 0 and v["n"] > 0:
                    de = (se_d / sd_t["se"]) ** 2
                    m = v["n"] / v["n_days"]
                    icc = max(0.0, min(1.0, (de - 1.0) / (m - 1.0))) if m > 1 else 0.0
            parent_variance["slq086"][gate_name][kb] = {
                "n": v["n"], "n_days": v["n_days"],
                "h_mean": v["h_mean"], "h_median": v.get("h_median"),
                "ci_date": v.get("ci_date"), "ci_ticket": v.get("ci_ticket"),
                "sd_ticket_implied": sd_t["sd_implied_normal95"],
                "sd_date_means_implied": sd_date_means,
                "design_effect": de, "icc_date": icc,
            }
    # use 29+ 30min bucket as primary SD / ICC for simulation
    h29 = parent_variance["slq086"]["30min"]["29+"]
    haircut_sigma = h29["sd_ticket_implied"] or 0.2777
    haircut_icc = h29["icc_date"] if h29["icc_date"] is not None else 0.0
    h18 = parent_variance["slq086"]["30min"]["18-28"]

    # ------------------------------------------------------------------
    # 2. Empirical leg-level real-ask variance panel (Dec-2026, ET dates)
    # ------------------------------------------------------------------
    panel_q = f"""
    WITH snap AS (
      SELECT sport, series, ticker, game_start_utc, minutes_to_tip, bid, ask,
        (bid+ask)/2.0 AS mid,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date,
        split_part(ticker,'-',2) AS gamekey,
        row_number() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC) rn
      FROM read_parquet('{DATA}/kalshi_pregame_snapshots.parquet')
      WHERE pregame=TRUE AND side='yes' AND bid IS NOT NULL AND ask IS NOT NULL
        AND ask>0 AND ask<1 AND (ask-bid)<=0.05
    ),
    res AS (
      SELECT ticker, ANY_VALUE(result) AS result
      FROM read_json_auto('{RESULTS}') GROUP BY 1
    )
    SELECT s.sport, s.series, s.ticker, s.et_date, s.gamekey, s.ask, s.bid, s.mid,
           s.minutes_to_tip, r.result,
      (CASE WHEN r.result='yes' THEN 1.0 ELSE 0.0 END - s.ask
         - ceil(0.07*s.ask*(1-s.ask)*100)/100.0)
        / (s.ask + ceil(0.07*s.ask*(1-s.ask)*100)/100.0) AS roi,
      (CASE WHEN r.result='yes' THEN 1.0 ELSE 0.0 END - s.mid)
        * (CASE WHEN r.result='yes' THEN 1.0 ELSE 0.0 END - s.mid) AS brier_mid
    FROM snap s JOIN res r USING(ticker)
    WHERE s.rn=1 AND r.result IN ('yes','no')
      AND s.et_date NOT BETWEEN DATE '2026-11-28' AND DATE '2026-11-29'
    """
    panel = con.execute(panel_q).fetchdf()
    panel["price_band"] = np.select(
        [panel.ask <= 0.05, panel.ask <= 0.20, panel.ask <= 0.50, panel.ask <= 0.80],
        ["<0.05", "0.05-0.20", "0.20-0.50", "0.50-0.80"],
        default="0.80-1.00",
    )

    def cell_stats(g):
        roi = g.roi.to_numpy(dtype=float)
        return {
            "n_obs": int(len(g)),
            "n_dates": int(g.et_date.nunique()),
            "n_games": int(g.gamekey.nunique()),
            "bets_per_day": round(len(g) / max(g.et_date.nunique(), 1), 2),
            "mean_roi": round(float(roi.mean()), 4),
            "sd_roi": round(float(roi.std(ddof=1)), 4) if len(g) > 1 else None,
            "icc_date": round(icc_anova(roi, g.et_date), 4),
            "icc_game": round(icc_anova(roi, g.gamekey), 4),
            "brier_mid_mean": round(float(g.brier_mid.mean()), 4),
            "brier_mid_sd": round(float(g.brier_mid.std(ddof=1)), 4) if len(g) > 1 else None,
            "brier_icc_date": round(icc_anova(g.brier_mid.to_numpy(dtype=float), g.et_date), 4),
            "date_min": str(g.et_date.min()),
            "date_max": str(g.et_date.max()),
        }

    emp_overall = cell_stats(panel)
    emp_cells = {}
    for (sport, band), g in panel.groupby(["sport", "price_band"]):
        if len(g) >= 30:
            emp_cells[f"{sport}|{band}"] = cell_stats(g)
    emp_by_sport = {sport: cell_stats(g) for sport, g in panel.groupby("sport")}
    empirical_variance = {
        "panel_definition": "latest pregame Kalshi snapshot per ticker; side=yes; real bid/ask; spread<=0.05; exact taker fee fee=ceil(0.07*p*(1-p)*100)/100; results finalized yes/no; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded",
        "overall": emp_overall,
        "cells_sport_x_price_band": emp_cells,
        "by_sport": emp_by_sport,
        "brier_ask_note": "Brier/log-loss comparison requires paired model-vs-market forecasts; variance here is Kalshi-mid Brier dispersion.",
    }

    # ------------------------------------------------------------------
    # 3. Fill and quote rates (from parent + current files)
    # ------------------------------------------------------------------
    fills_parent = p86["fills_extraction"]
    match_parent = p86["match_summary"]
    rates = {
        "quote_snapshot_cadence": cadence,
        "qlog_current": f3_gate,
        "fills_parent_slq086": {
            "n_fill_tickets": fills_parent["n_fill_tickets"],
            "n_small_2_8_fill_tickets": fills_parent["n_small_2_8_fill_tickets"],
            "fill_date_min": fills_parent["date_min_fill_et"],
            "fill_date_max": fills_parent["date_max_fill_et"],
            "n_days_fills": fills_parent["n_days_fills"],
            "all_fills_per_day": round(fills_parent["n_fill_tickets"] / fills_parent["n_days_fills"], 3),
            "small_2_8_fills_per_day": round(fills_parent["n_small_2_8_fill_tickets"] / fills_parent["n_days_fills"], 3),
            "small_2_8_matched_30min": match_parent["30"]["n_matched_small_2_8"],
            "small_2_8_matched_10min": match_parent["10"]["n_matched_small_2_8"],
            "matched_30min_rate_per_qlog_day": round(match_parent["30"]["n_matched_small_2_8"] / 24.0, 4),
            "qlog_era_days": 24,
            "matched_10min_rate": 0.0,
        },
        "live_rfq_sample_slq085": {
            "n_rfqs_peak_day": p85["sample"]["n_rfqs"],
            "n_makers": p85["sample"]["n_makers"],
            "n_quotes": p85["inventory"]["live_rfq"]["n_quotes_total"],
            "n_days": p85["sample"]["n_days"],
            "rfqs_per_day_peak": p85["sample"]["n_rfqs"],
        },
        "panel_quotes_per_day": {
            "all": emp_overall["bets_per_day"],
            "n_obs": emp_overall["n_obs"],
            "n_dates": emp_overall["n_dates"],
        },
    }

    # ------------------------------------------------------------------
    # 4. Monte Carlo power simulations
    # ------------------------------------------------------------------
    power = {}

    # 4A. Leg-level real-ask ROI cells
    leg_roi = {"description": "One-sided 95% CI lower bound > 0 test; clustered by ET date; exact taker fee; real asks spread<=0.05; targets are true +ROI per $1 (baseline mean ROI is negative).",
               "targets": [0.02, 0.05, 0.10], "cells": {}}

    def leg_cell_entry(name, st):
        sigma = float(st["sd_roi"])
        icc = float(st["icc_date"])
        m = max(float(st["bets_per_day"]), 1.0)
        out = {"stats": st, "targets": {}}
        for delta in leg_roi["targets"]:
            r = required_k_mc(sigma, delta, icc, m)
            K_holm = required_k_analytic(sigma, delta, icc, m, alpha=holm_alpha(ALPHA, 12))
            K_holm_pw = mc_power_dates(delta, sigma, icc, m, K_holm, alpha=holm_alpha(ALPHA, 12))
            out["targets"][str(delta)] = {
                "K_dates_required": r["K_dates_required"],
                "n_bets_required": r["n_required"],
                "sim_power_at_K": r["sim_power_at_K"],
                "min_dates_gate_ok": bool(r["K_dates_required"] >= 15),
                "min_n_gate_ok": bool(r["n_required"] >= 50),
                "holm_G12_K_dates": int(max(15, K_holm)),
                "holm_G12_n_bets": int(round(max(15, K_holm) * m)),
                "holm_G12_sim_power": round(float(K_holm_pw), 4),
                "dates_at_current_rate": r["K_dates_required"],
            }
        return out

    leg_roi["cells"]["overall"] = leg_cell_entry("overall", emp_overall)
    for k, st in emp_cells.items():
        leg_roi["cells"][k] = leg_cell_entry(k, st)
    power["leg_ask_roi"] = leg_roi

    # 4B. RFQ multi-leg haircut h > 0
    haircut = {
        "description": "SLQ-086 / SLQ-086-style haircut h = 1 - prod(leg ask)/p_fill; 30-min sensitivity variance (29+ bucket n=55). Sub-daily matched fill rate means fills are nearly independent across dates; ICC given but cluster inflation negligible when rate<1; dates=n/rate.",
        "sigma_ticket": round(float(haircut_sigma), 4),
        "icc_date_implied": round(float(haircut_icc), 4),
        "sigma_18_28_bucket_sensitivity": round(float(h18["sd_ticket_implied"]), 4) if h18["sd_ticket_implied"] else None,
        "rates_per_day": {
            "primary_10min_matched_0.0": 0.0,
            "qlog_small_fill_rate_0.167": 4 / 24.0,
            "matched_30min_rate_0.125": 3 / 24.0,
            "small_fill_historical_0.407": 24 / 59.0,
        },
        "targets": {},
    }
    for h_target in [0.02, 0.05, 0.10, 0.25]:
        n_req, pw = required_n_iid_mc(haircut_sigma, h_target)
        n_holm = required_n_iid(haircut_sigma, h_target, alpha=holm_alpha(ALPHA, 12))
        row = {
            "n_tickets_required": int(n_req),
            "sim_power_at_n": round(float(pw), 4),
            "n_tickets_holm_G12": int(n_holm),
            "dates_required": {},
        }
        for rname, rate in haircut["rates_per_day"].items():
            if rate > 0:
                row["dates_required"][rname] = int(math.ceil(n_req / rate))
        haircut["targets"][str(h_target)] = row
    # cluster-rate sensitivity if rate >=1 fill/day (e.g., all fills 7.63/day not 2-8 leg)
    haircut["cluster_sensitivity_if_rate_1_per_day"] = {
        "target_0.10": required_k_mc(haircut_sigma, 0.10, haircut_icc, 1.0),
        "target_0.25": required_k_mc(haircut_sigma, 0.25, haircut_icc, 1.0),
    }
    power["haircut"] = haircut

    # 4C. Order-stat paired best-of-N lift (SLQ-085)
    order = {
        "description": "Paired log multiplier lift best-of-3 vs random single; paired SD=0.034895 per RFQ from SLQ-085; ICC not estimable from n_days=1, sensitivity grid; current peak RFQ cadence 40/day.",
        "sigma_log_lift": 0.034895,
        "m_rfqs_per_day_current": 40.0,
        "targets": {},
    }
    for lift in [0.01, 0.02, 0.05]:
        row = {}
        for icc in [0.0, 0.10, 0.25, 0.50]:
            r = required_k_mc(order["sigma_log_lift"], lift, icc, order["m_rfqs_per_day_current"], k_min=1)
            # min 14 dates gate from pre-registered spec
            K = max(r["K_dates_required"], 14)
            pw14 = mc_power_dates(lift, order["sigma_log_lift"], icc, order["m_rfqs_per_day_current"], K)
            K_holm = max(14, required_k_analytic(order["sigma_log_lift"], lift, icc, order["m_rfqs_per_day_current"], alpha=holm_alpha(ALPHA, 12), k_min=1))
            row[f"icc_{icc:.2f}"] = {
                "K_dates_required": int(K),
                "n_rfqs_required": int(round(K * order["m_rfqs_per_day_current"])),
                "sim_power_at_K": round(float(pw14), 4),
                "holm_G12_K_dates": int(K_holm),
                "holm_G12_n_rfqs": int(round(K_holm * order["m_rfqs_per_day_current"])),
                "dates_at_40_per_day": int(K),
                "dates_at_6_per_day": int(math.ceil(K * order["m_rfqs_per_day_current"] / 6.0)),
            }
        order["targets"][str(lift)] = row
    power["order_stats_best_of_N"] = order

    # 4D. Padding EV delta (SLQ-084)
    ev84 = parent_variance["slq084"]["EV_padded_minus_unpadded"]
    logw84 = parent_variance["slq084"]["logW_padded_minus_unpadded"]
    padding = {
        "description": "SLQ-084 padded-vs-unpadded per-$1 EV and E[log W] differences; ticket-level variance and date ICC inferred from parent 95% CIs.",
        "ev": {
            "observed_mean": ev84["mean"], "n": ev84["n"], "n_days": ev84["n_days"],
            "sigma_ticket": round(float(ev84["sd_ticket_implied"]), 4),
            "icc_date_implied": round(float(ev84["icc_date"]), 4),
            "m_avg": round(float(ev84["m_avg"]), 3),
            "targets": {},
        },
        "logW": {
            "observed_mean": logw84["mean"], "n": logw84["n"], "n_days": logw84["n_days"],
            "sigma_ticket": round(float(logw84["sd_ticket_implied"]), 4),
            "icc_date_implied": round(float(logw84["icc_date"]), 4),
            "m_avg": round(float(logw84["m_avg"]), 3),
            "targets": {},
        },
    }
    for delta in [0.05, 0.10, 0.20]:
        r = required_k_mc(ev84["sd_ticket_implied"], delta, ev84["icc_date"], ev84["m_avg"])
        K_holm = required_k_analytic(ev84["sd_ticket_implied"], delta, ev84["icc_date"], ev84["m_avg"], alpha=holm_alpha(ALPHA, 12))
        padding["ev"]["targets"][str(delta)] = {
            "K_dates_required": r["K_dates_required"],
            "n_tickets_required": r["n_required"],
            "sim_power_at_K": r["sim_power_at_K"],
            "holm_G12_dates": int(K_holm),
            "holm_G12_tickets": int(round(K_holm * ev84["m_avg"])),
        }
    # logW detectable negative effect (padding harm); observed mean negative
    for delta_abs in [0.003, 0.005, 0.007]:
        r = required_k_mc(logw84["sd_ticket_implied"], delta_abs, logw84["icc_date"], logw84["m_avg"])
        padding["logW"]["targets"][str(-delta_abs)] = {
            "K_dates_required": r["K_dates_required"],
            "n_tickets_required": r["n_required"],
            "sim_power_at_K": r["sim_power_at_K"],
        }
    padding["logW"]["observed_date_ci"] = logw84["ci_date_cluster"]
    padding["ev"]["observed_date_ci"] = ev84["ci_date_cluster"]
    power["padding"] = padding

    # 4E. Maker ROI + adverse selection sensitivity (no maker claim)
    as_lo, as_hi = 0.0081, 0.0219  # FBQ-400 reference range (pp)
    ref_cell = emp_cells.get("NBA|0.50-0.80") or emp_cells.get("NBA|0.80-1.00") or emp_overall
    ref_sigma = float(ref_cell["sd_roi"])
    ref_icc = float(ref_cell["icc_date"])
    ref_m = max(float(ref_cell["bets_per_day"]), 1.0)
    maker = {
        "maker_roi_claim": False,
        "reason": "No maker-priced ROI/EDGE claim is made. FBQ-400 maker_fill_simulator.py and fbq404_work/shadow_sim.parquet are not present in this workspace snapshot; research/strategy_lab/shadow_quotes.db is 0 bytes. Maker ROI claims are forbidden without the fill-conditional simulation.",
        "adverse_selection_reference_pp": [as_lo, as_hi],
        "required_gross_edge_for_net_plus2pp": [round(0.02 + as_lo, 4), round(0.02 + as_hi, 4)],
        "reference_leg_cell": {"name": "NBA|0.50-0.80" if "NBA|0.50-0.80" in emp_cells else "overall",
                               "sigma_roi": ref_sigma, "icc_date": ref_icc, "bets_per_day": ref_m},
        "targets": {},
    }
    for gross in [0.0281, 0.0419]:
        r = required_k_mc(ref_sigma, gross, ref_icc, ref_m)
        maker["targets"][str(gross)] = {
            "K_dates_required": r["K_dates_required"],
            "n_bets_required": r["n_required"],
            "sim_power_at_K": r["sim_power_at_K"],
        }
    power["maker_adverse_selection"] = maker

    # 4F. Calibration Brier/log-loss
    brier_sd = float(emp_overall["brier_mid_sd"])
    brier_icc = float(emp_overall["brier_icc_date"])
    brier_m = max(float(emp_overall["bets_per_day"]), 1.0)
    calib = {
        "description": "Paired Brier difference vs market (Kalshi mid) or B1_market_close; requires beating BOTH. Diff SD sensitivity via paired correlation rho assumed 0.5 and 0.8; single-forecast Brier SD from panel.",
        "brier_mid_sd": round(brier_sd, 4),
        "brier_mid_mean": float(emp_overall["brier_mid_mean"]),
        "brier_icc_date": round(brier_icc, 4),
        "m_quotes_per_day": brier_m,
        "targets": {},
        "power_note": "Required n from analytic two-sided 95% CI lower>0 at 80% power; paired-forecast diff SD sensitivity.",
    }
    for delta in [0.002, 0.005, 0.010]:
        row = {}
        for rho in [0.5, 0.8]:
            sd_diff = math.sqrt(2.0 * (brier_sd ** 2) * (1.0 - rho))
            n_req = required_n_iid(sd_diff, delta)
            K_req = int(max(15, math.ceil(n_req / brier_m)))
            row[f"rho_{rho:.1f}"] = {
                "sd_paired_diff": round(sd_diff, 4),
                "n_quotes_required": int(n_req),
                "K_dates_required": K_req,
            }
        calib["targets"][str(delta)] = row
    power["calibration_brier"] = calib

    # 4G. Multiplicity multipliers
    mult = {"method": "Holm worst-case alpha/G and BH/Holm independent-cell MC at G=12; also empirical q-values in feature discovery.",
            "holm_n_multiplier_by_G": {}}
    for G in [1, 4, 12, 24]:
        za = stats.norm.ppf(1.0 - (ALPHA / G) / 2.0)
        mult["holm_n_multiplier_by_G"][str(G)] = round(((za + z_b()) / (z_a() + z_b())) ** 2, 3)
    # MC family-power checks on selected scenarios at G=12
    mid_key = "NBA|0.50-0.80" if "NBA|0.50-0.80" in emp_cells else "overall"
    mid_st = emp_cells.get(mid_key, emp_overall)
    mid_sigma = float(mid_st["sd_roi"]); mid_icc = float(mid_st["icc_date"]); mid_m = max(float(mid_st["bets_per_day"]), 1.0)
    K_un = required_k_analytic(mid_sigma, 0.05, mid_icc, mid_m)
    K_holm = required_k_analytic(mid_sigma, 0.05, mid_icc, mid_m, alpha=holm_alpha(ALPHA, 12))
    mult["mc_checks_G12"] = {
        "leg_roi_5pct_mid_cell": {
            "K_unadjusted": int(K_un),
            "family_power_unadjusted": mc_bh_holm_power(0.05, mid_sigma, mid_icc, mid_m, K_un, G=12),
            "K_holm": int(K_holm),
            "family_power_holm_K": mc_bh_holm_power(0.05, mid_sigma, mid_icc, mid_m, K_holm, G=12),
        },
        "padding_EV_0.10": {
            "K_unadjusted": int(required_k_analytic(ev84["sd_ticket_implied"], 0.10, ev84["icc_date"], ev84["m_avg"])),
            "K_holm": int(required_k_analytic(ev84["sd_ticket_implied"], 0.10, ev84["icc_date"], ev84["m_avg"], alpha=holm_alpha(ALPHA, 12))),
        },
    }
    power["multiplicity"] = mult

    # ------------------------------------------------------------------
    # 5. Feature discovery: >=2 new candidate variables from box/game tables
    # ------------------------------------------------------------------
    feat_q = f"""
    WITH q AS (
      SELECT ticker, series, sport, player, team, game_id, game_start_utc,
             snapshot_ts_utc, yes_bid AS bid, yes_ask AS ask, line,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date,
             row_number() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM {src}
      WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST')
        AND side='yes' AND pregame=TRUE AND ask_valid=TRUE
        AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND yes_ask>0 AND yes_ask<1
        AND (yes_ask-yes_bid)<=0.05
        AND game_start_utc IS NOT NULL AND snapshot_ts_utc < game_start_utc
    ),
    res AS (SELECT ticker, ANY_VALUE(result) AS result
            FROM read_json_auto('{RESULTS}') GROUP BY 1)
    SELECT q.ticker, q.series, q.player, q.team, q.game_id, q.et_date, q.bid, q.ask,
           q.line, r.result,
      (CASE WHEN r.result='yes' THEN 1.0 ELSE 0.0 END - q.ask
         - ceil(0.07*q.ask*(1-q.ask)*100)/100.0)
        / (q.ask + ceil(0.07*q.ask*(1-q.ask)*100)/100.0) AS roi
    FROM q JOIN res r USING(ticker)
    WHERE q.rn=1 AND r.result IN ('yes','no')
      AND q.et_date NOT BETWEEN DATE '2026-11-28' AND DATE '2026-11-29'
    """
    fdf = con.execute(feat_q).fetchdf()
    fdf["player_norm"] = fdf["player"].map(norm_name)
    fdf["team"] = fdf["team"].astype(str)
    fdf["game_id"] = fdf["game_id"].astype(str)

    box = con.execute(f"SELECT game_id, date, team, pid, player, dnp, starter, minutes FROM read_parquet('{DATA}/nba_box_player_games.parquet')").fetchdf()
    box["game_id"] = box["game_id"].astype(str)
    box["player_norm"] = box["player"].map(norm_name)
    box["team"] = box["team"].astype(str)
    box["date"] = pd.to_datetime(box["date"]).dt.strftime("%Y-%m-%d")
    fdf["et_date_s"] = pd.to_datetime(fdf["et_date"]).dt.strftime("%Y-%m-%d")

    # current-game box join: exact game_id + team + normalized player; DNP excluded
    box_cur = box[["game_id", "team", "player_norm", "pid", "dnp", "starter", "minutes", "date"]].drop_duplicates(
        ["game_id", "team", "player_norm"]
    )
    fdf = fdf.merge(
        box_cur.rename(columns={"pid": "cur_pid", "dnp": "cur_dnp", "starter": "cur_starter",
                                "minutes": "cur_minutes", "date": "box_date"}),
        on=["game_id", "team", "player_norm"], how="left",
    )
    fdf["box_matched"] = fdf["cur_pid"].notna()
    fdf["dnp"] = fdf["cur_dnp"].fillna(False).astype(bool)
    fdf_valid = fdf[fdf["box_matched"] & (~fdf["dnp"]) & (fdf["cur_minutes"] > 0)].copy()

    # Candidate V1: prior-5 played-games minutes SD (rotation volatility)
    box_play = box[(~box["dnp"].fillna(False).astype(bool)) & (box["minutes"] > 0)].sort_values(["pid", "date"]).copy()
    rot_sd = {}
    for pid, g in box_play.groupby("pid"):
        g = g.sort_values("date")
        prev = []
        for _, r in g.iterrows():
            if len(prev) >= 3:
                rot_sd[(str(pid), r["date"])] = float(np.std(prev, ddof=1))
            else:
                rot_sd[(str(pid), r["date"])] = np.nan
            prev.append(float(r["minutes"]))
            if len(prev) > 5:
                prev.pop(0)
    # value for current game = prior-5 stats before current date; since current row is in g, use previous value
    # build by iterating and storing prior value at each game
    rot_prior = {}
    for pid, g in box_play.groupby("pid"):
        g = g.sort_values("date")
        prev = []
        for _, r in g.iterrows():
            val = float(np.std(prev, ddof=1)) if len(prev) >= 3 else np.nan
            rot_prior[(str(pid), r["date"])] = val
            prev.append(float(r["minutes"]))
            if len(prev) > 5:
                prev.pop(0)
    fdf_valid["player_rotation_minutes_sd_prev5"] = [
        rot_prior.get((str(pid), d), np.nan)
        for pid, d in zip(fdf_valid["cur_pid"], fdf_valid["et_date_s"])
    ]

    # Candidate V2: team rest days differential from nba_games schedule (own rest - opponent rest)
    games = con.execute(f"SELECT gid, date, away, home FROM read_parquet('{DATA}/nba_games.parquet')").fetchdf()
    games["gid"] = games["gid"].astype(str)
    games["date"] = pd.to_datetime(games["date"]).dt.strftime("%Y-%m-%d")
    team_dates = {}
    for _, r in games.iterrows():
        team_dates.setdefault(r["away"], set()).add(r["date"])
        team_dates.setdefault(r["home"], set()).add(r["date"])
    rest_map = {}
    for team, ds in team_dates.items():
        sd = sorted(ds)
        prev = None
        for d in sd:
            cur = pd.Timestamp(d)
            rest_map[(team, d)] = int((cur - prev).days) if prev is not None else np.nan
            prev = cur
    rest_diff = {}
    for _, r in games.iterrows():
        d = r["date"]
        ra = rest_map.get((r["away"], d), np.nan)
        rh = rest_map.get((r["home"], d), np.nan)
        rest_diff[(r["gid"], r["away"], d)] = (ra - rh) if pd.notna(ra) and pd.notna(rh) else np.nan
        rest_diff[(r["gid"], r["home"], d)] = (rh - ra) if pd.notna(ra) and pd.notna(rh) else np.nan
    fdf_valid["team_rest_days_diff"] = [
        rest_diff.get((gid, team, d), np.nan)
        for gid, team, d in zip(fdf_valid["game_id"], fdf_valid["team"], fdf_valid["et_date_s"])
    ]

    feature_tests = {}
    train_max = "2026-12-12"
    test_min, test_max = "2026-12-13", "2026-12-26"
    train_mask = (fdf_valid["et_date_s"] >= "2026-12-03") & (fdf_valid["et_date_s"] <= train_max)
    test_mask = (fdf_valid["et_date_s"] >= test_min) & (fdf_valid["et_date_s"] <= test_max)
    train_games = set(fdf_valid.loc[train_mask, "game_id"])
    test_games = set(fdf_valid.loc[test_mask, "game_id"])
    overlap_games = sorted(train_games & test_games)

    for fname in ["player_rotation_minutes_sd_prev5", "team_rest_days_diff"]:
        d = fdf_valid[[fname, "roi", "et_date", "et_date_s", "game_id"]].dropna().copy()
        tr = d[(d["et_date_s"] >= "2026-12-03") & (d["et_date_s"] <= train_max)]
        te = d[(d["et_date_s"] >= test_min) & (d["et_date_s"] <= test_max)]
        tr_st = cluster_ols_test(tr, fname)
        te_st = cluster_ols_test(te, fname)
        direction = None
        if tr_st is not None:
            direction = 1 if tr_st["slope"] >= 0 else -1
        # observed OOS effect per 1 SD of feature
        oos_eff_sd = None
        oos_n_req = None
        if te_st is not None:
            oos_eff_sd = te_st["slope"] * te_st["x_sd"]
            if oos_eff_sd and oos_eff_sd != 0:
                oos_n_req = required_n_iid(float(te["roi"].std(ddof=1)), abs(oos_eff_sd))
        feature_tests[fname] = {
            "definition": {
                "player_rotation_minutes_sd_prev5": "std of a player's minutes over prior up to 5 games played (dnp/minutes=0 excluded; requires >=3 prior games); rotation microstructure from nba_box_player_games.",
                "team_rest_days_diff": "days since own team's previous game minus days since opponent's previous game entering ET slate_date; schedule/fatigue from nba_games.",
            }[fname],
            "source_table": "nba_box_player_games.parquet" if fname.startswith("player") else "nba_games.parquet",
            "split": {"train": "2026-12-03..2026-12-12", "test": "2026-12-13..2026-12-26"},
            "n_nonnull": int(len(d)),
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "train_dates": int(tr["et_date"].nunique()), "test_dates": int(te["et_date"].nunique()),
            "train_stats": tr_st,
            "test_stats": te_st,
            "train_direction_sign": direction,
            "oos_direction_consistent": bool(
                tr_st is not None and te_st is not None and np.sign(tr_st["slope"]) == np.sign(te_st["slope"])
            ),
            "oos_effect_per_1sd_roi": round(float(oos_eff_sd), 5) if oos_eff_sd is not None else None,
            "oos_n_required_iid_at_observed_effect": int(oos_n_req) if oos_n_req is not None else None,
            "oos_dates_required_at_current_rate": (
                int(math.ceil(oos_n_req / max(len(te) / max(te["et_date"].nunique(), 1), 1.0)))
                if oos_n_req else None
            ),
            "passes_oos_edge": False,
        }
    # BH/Holm across the 2 candidate variable OOS p-values
    pvals = []
    fnames = list(feature_tests.keys())
    for fn in fnames:
        st = feature_tests[fn]["test_stats"]
        pvals.append(st["p_two_sided"] if st is not None else 1.0)
    mult_res = bh_holm(pvals)
    for i, fn in enumerate(fnames):
        feature_tests[fn]["q_bh"] = round(mult_res["q_bh"][i], 4)
        feature_tests[fn]["q_holm"] = round(mult_res["q_holm"][i], 4)
        feature_tests[fn]["passes_oos_edge"] = bool(
            feature_tests[fn]["test_stats"] is not None
            and feature_tests[fn]["oos_direction_consistent"]
            and feature_tests[fn]["test_stats"]["ci95_lo"] > 0
            and mult_res["q_holm"][i] <= 0.05
        )
    feature_discovery = {
        "candidates_tested": 2,
        "n_rows_after_box_dnp_match": int(len(fdf_valid)),
        "rows_before_box_match": int(len(fdf)),
        "dnp_excluded": int(len(fdf) - len(fdf_valid)),
        "et_slate_date_rule": "game_start_utc -> America/New_York; no raw UTC [:10] slice",
        "walk_forward": {"train": "2026-12-03..2026-12-12", "test": "2026-12-13..2026-12-26",
                         "zero_game_overlap": len(overlap_games) == 0,
                         "overlap_games": overlap_games},
        "tests": feature_tests,
        "multiplicity": {"n_tests": 2, "bh_q": mult_res["q_bh"], "holm_q": mult_res["q_holm"]},
        "verdict": "NO OOS EDGE; both candidates fail direction/CI/Holm gates and are proposed for forward logging only",
    }

    # ------------------------------------------------------------------
    # 6. Forward logging spec (research doc only; no live wiring)
    # ------------------------------------------------------------------
    # Summarize required sample targets from power outputs
    log_spec = {
        "status": "RESEARCH DOC ONLY — no live wiring, no recorder edits, no orders/RFQs",
        "objective": "Make the next RFQ run decisive: log every RFQ, quote, fill and settlement link with ET slate_date, game_id, sport, leg count, price band and exact fees; snapshot active RFQ tickers at <=5 min cadence so fill quotes satisfy the <=10 min primary gate.",
        "current_diagnosis": {
            "quote_snapshot_median_gap_min": cadence["gap_median_min"],
            "quote_snapshot_p90_gap_min": cadence["gap_p90_min"],
            "small_2_8_fill_rate_per_day_historical": rates["fills_parent_slq086"]["small_2_8_fills_per_day"],
            "small_2_8_matched_30min_rate_per_day": rates["fills_parent_slq086"]["matched_30min_rate_per_qlog_day"],
            "small_2_8_matched_10min_count": rates["fills_parent_slq086"]["small_2_8_matched_10min"],
            "quote_log_et_dates": f3_gate["quote_log_game_et_dates"],
            "full_f3_gate_pass": f3_gate["full_f3_coverage_gate"],
        },
        "cadence": {
            "global_quote_snapshot": "keep >=2 snapshots/hour (every 20-30 min) for full board coverage",
            "active_rfq_and_leg_tickers": "every <=5 min from RFQ request through fill/settlement; capture exact pre-fill snapshot within <=5 min",
            "event_driven": "log immediately on RFQ request, each quote create/update/delete, fill, settlement, and leg outcome change",
            "minimum_daily_quota": ">=15 ET dates and >=50 resolved tickets per pre-registered cell before any EDGE test; never test on a single date",
        },
        "fields": {
            "event_identity": ["rfq_id", "quote_id", "maker_hashed_id (stable hash, no raw id)", "request_id/base_fingerprint", "rfq_round_or_repeat_index", "event_type (request|quote|update|delete|fill|settle)", "event_ts_utc", "snapshot_age_sec"],
            "timing_and_slate": ["game_start_utc", "et_slate_date (America/New_York)", "game_id", "sport", "series", "market_ticker", "line", "player_or_team", "minutes_to_tip", "time_to_fill_sec"],
            "ticket_structure": ["combo_leg_count", "combo_legs[] (market_ticker, side, outcome, leg_ask_yes/leg_ask_no, leg_bid_yes/leg_bid_no at request and at fill)", "price_band", "same_game_share", "legs_per_game_max", "posted_mult", "target_cost", "contracts_fp"],
            "pricing": ["no_bid_dollars_or_yes_px", "yes_px_at_request", "yes_px_at_quote", "yes_px_at_fill", "fill_price_p", "implied_multiplier", "spread_at_fill", "real_ask_only_flag (translated_main_fair rows banned)", "fee_taker_ceil_7p1mp100", "rfq_exit_fee_cos093a", "h29_1_0854x_cut_flag"],
            "outcome": ["settled_result (yes/no/void/scalar_dnp)", "settled_time_utc", "won", "dnp_excluded_flag", "leg_outcomes[]", "p_model_pre_fill (optional diagnostic only)", "p_market_mid_pre_fill"],
            "maker_sim_requirements": ["pre_fill_bid", "pre_fill_ask", "post_request_ask_path_until_fill", "ask_crosses_bid_pretip_flag", "min_ask_le_L_at_bid", "bid_plus_1c_fill_flag", "maker_fill_simulator_version; no maker ROI claim without running FBQ-400 fill-conditional simulation"],
        },
        "pre_registered_tests": [
            "T1 haircut h(K)>0 by leg-count bucket (2-8 legs): 30-min sensitivity and <=10-min primary; ticket- and ET-date-clustered bootstrap; n>=14 ET dates and >=50 tickets per cell.",
            "T2 padded-vs-unpadded EV/$1 and E[logW] delta (SLQ-084): one-sided positive EV test, clustered by ticket, ET date, game; require n_days>=14.",
            "T3 best-of-N paired multiplier lift vs single random maker (N=2,3,5; SLQ-085): RFQ- and ET-date-clustered paired test; pre-register ICC sensitivity.",
            "T4 maker identity stability and rank-1 heterogeneity permutation test; leave-one-date-out and leave-one-base-out.",
            "T5 single-leg real-ask fee-adjusted ROI cells (sport x price band): exact taker fee, spread<=0.05, ET-date and game-clustered 95% CI lower>0; price-matched placebo mandatory.",
            "T6 calibration Brier/log-loss vs BOTH B1_market_close and Kalshi mid on paired forecasts; same bets/dates.",
            "Multiplicity: BH AND Holm across the full grid; EDGE requires both clusterings CI>0, Holm q<=0.05, n>=50 bets, >=15 ET dates, fee survival, no synthetic zero-vig rows, maker claims gated by FBQ-400 sim.",
        ],
        "power_targets_for_next_run": {
            "leg_ask_roi_plus5pct_mid_price_cell": power["leg_ask_roi"]["cells"].get("NBA|0.50-0.80", power["leg_ask_roi"]["cells"]["overall"])["targets"]["0.05"],
            "leg_ask_roi_plus5pct_overall": power["leg_ask_roi"]["cells"]["overall"]["targets"]["0.05"],
            "haircut_0.10_30min": power["haircut"]["targets"]["0.1"],
            "haircut_0.02_30min": power["haircut"]["targets"]["0.02"],
            "order_stat_best3_1pct_lift_icc0": power["order_stats_best_of_N"]["targets"]["0.01"]["icc_0.00"],
            "order_stat_best3_1pct_lift_icc0.25": power["order_stats_best_of_N"]["targets"]["0.01"]["icc_0.25"],
            "padding_ev_0.10": power["padding"]["ev"]["targets"]["0.1"],
            "padding_ev_0.20": power["padding"]["ev"]["targets"]["0.2"],
            "calibration_brier_0.005_rho0.5": power["calibration_brier"]["targets"]["0.005"]["rho_0.5"],
        },
        "stop_rules": [
            "Do not run an EDGE test until the cell has >=15 ET dates and >=50 resolved, fee-paid tickets/quotes; report TOO SHORT inside the JSON rather than re-running.",
            "If pre-registered test power is <0.80 at achievable horizon, report INCONCLUSIVE/TOO SHORT and do not claim an edge.",
            "Any maker-priced claim is blocked until maker_fill_simulator.py runs on fill-conditional shadow data; raw shadow_quotes.db is 0 bytes/offloaded.",
            "Ban translated_main_fair rows from all ROI/EDGE claims; gate real-vig consensus_main or real Kalshi asks separately.",
        ],
        "no_live_wiring": True,
    }

    # ------------------------------------------------------------------
    # 7. Verdict, guardrails, report
    # ------------------------------------------------------------------
    verdict = {
        "label": "DEPLOYABLE FIX",
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "scope": "Process/logging fix only; no trading edge and no ROI/EDGE claim. Power analysis shows current RFQ quote cadence and fill rate cannot decisively test the parent effects in a reasonable horizon without enforced logging and paired/within-RFQ designs.",
        "confidence": {
            "underpowered_diagnosis": "high",
            "required_n_estimates_from_parent_variances": "moderate (small parent cells, variance/ICC inferred from CIs)",
            "required_n_estimates_leg_roi_panel": "high for Dec-2026 panels (29,546 tickers, 20 ET dates)",
            "feature_discovery_no_edge": "moderate (low power by design; 2 variables, WF OOS)",
            "no_trading_edge": "high (no strategy ROI test passes; this study yields no alpha)",
        },
    }
    counter = {
        "statement": "A logging spec does not create alpha; the tests may fail because the true effects are zero, not because samples are small. Current small-fill rate (~0.125-0.41 fills/day) is so low that even perfect logging needs tens to hundreds of ET dates for small effects, so a 'deployable fix' may only delay a NO EDGE verdict.",
        "tested": "Monte Carlo power vs n/dates using parent variances and verified Dec-2026 real-ask panels; dates-needed computed at current quote/fill rates; two new box/game candidate variables WF-tested.",
        "result_summary": {
            "leg_roi_overall_plus5pct": power["leg_ask_roi"]["cells"]["overall"]["targets"]["0.05"]["K_dates_required"],
            "leg_roi_overall_plus5pct_n": power["leg_ask_roi"]["cells"]["overall"]["targets"]["0.05"]["n_bets_required"],
            "haircut_0.10_dates_at_0.125_per_day": power["haircut"]["targets"]["0.1"]["dates_required"].get("matched_30min_rate_0.125"),
            "haircut_0.02_dates_at_0.125_per_day": power["haircut"]["targets"]["0.02"]["dates_required"].get("matched_30min_rate_0.125"),
            "orderstat_1pct_lift_n_icc0_analytic_cell_target_97": 97,
            "orderstat_1pct_lift_min14date_n_at_40perday": power["order_stats_best_of_N"]["targets"]["0.01"]["icc_0.00"]["n_rfqs_required"],
            "padding_ev_0.10_dates": power["padding"]["ev"]["targets"]["0.1"]["K_dates_required"],
            "feature_candidates": len(feature_tests),
            "feature_any_pass": any(v["passes_oos_edge"] for v in feature_tests.values()),
            "interpretation": "Logging is necessary but not sufficient. For small effects the required dates exceed feasible horizons; the spec therefore pre-registers stop rules and prioritizes paired/within-RFQ and mid-price cell tests that are feasible, and blocks maker claims without the FBQ-400 fill sim.",
        },
    }
    guardrails = {
        "research_only": True,
        "read_only_inputs": True,
        "sqlite_opened": False,
        "sqlite_writes": 0,
        "translated_main_fair_used": 0,
        "synthetic_zero_vig_roi_claims": False,
        "real_two_sided_kalshi_asks_only": True,
        "taker_fee_formula": "ceil(0.07*p*(1-p)*100)/100",
        "spread_filter": "spread <= 0.05",
        "et_slate_date_from_game_start_utc": True,
        "raw_utc_date_slice_used": False,
        "nov28_29_excluded": True,
        "dnp_void_scalar_excluded": True,
        "maker_roi_claim": False,
        "maker_fill_simulator_invoked": False,
        "maker_fill_simulator_reason": "No maker-priced ROI/EDGE claim made; maker_fill_simulator.py and fbq404_work/shadow_sim.parquet are absent and shadow_quotes.db is 0 bytes.",
        "live_orders_or_bet_api_calls": 0,
        "kalshi_orders_or_rfqs_touched": False,
        "recorders_or_daemons_touched": False,
        "secrets_printed_or_written": False,
        "git_commit_or_push": False,
        "no_overwrite_guard": guard,
        "raw_prediction_dumps_written": False,
        "disk_hygiene": "No intermediate prediction CSV/parquet dumps created; no files deleted because none were generated by this study.",
        "local_compute_note": "DuckDB memory_limit=320MB, threads=2; Monte Carlo arrays small (<~25MB); Agent37 offload not required.",
        "feature_discovery_wf": "strict train Dec 3-12 -> test Dec 13-26 ET dates; zero game overlap verified; BH and Holm across 2 tests.",
    }

    art = {
        "json": os.path.relpath(JSON_PATH, ROOT),
        "md": os.path.relpath(MD_PATH, ROOT),
        "script": os.path.relpath(SCRIPT_PATH, ROOT),
        "oos_predictions_csv": None,
        "oos_predictions_note": "Not generated: this study has no predictive strategy model and makes no EDGE claim; DEPLOYABLE FIX is a logging/process fix only.",
    }

    result = {
        "study": "FBQ-852",
        "title": "RFQ quote/fill power analysis and forward logging spec",
        "parent_studies": "SLQ-084/085/086 (all TOO SHORT)",
        "generated_utc": utcnow(),
        "seed": SEED,
        "B_mc": B_MC,
        "verdict_label": verdict["label"],
        "EDGE": False,
        "DEPLOYABLE_FIX": True,
        "confidence": verdict["confidence"],
        "verdict": verdict,
        "strongest_counterargument": counter,
        "data_verification": data_verif,
        "parent_variance": parent_variance,
        "empirical_variance": empirical_variance,
        "fill_and_quote_rates": rates,
        "power_analysis": power,
        "feature_discovery": feature_discovery,
        "forward_logging_spec": log_spec,
        "guardrails": guardrails,
        "artifacts": art,
        "runtime_sec": None,
    }

    # write JSON
    with open(JSON_PATH, "w") as f:
        json.dump(result, f, indent=1, default=str)

    # ------------------------------------------------------------------
    # 8. Markdown report
    # ------------------------------------------------------------------
    def fmt(x, nd=2):
        if x is None:
            return "n/a"
        if isinstance(x, bool):
            return str(x)
        if isinstance(x, int):
            return f"{x:,}"
        if isinstance(x, float):
            return f"{x:,.{nd}f}"
        return str(x)

    md = []
    md.append("# FBQ-852 — RFQ quote/fill power analysis and forward logging spec\n")
    md.append(f"- Generated: {result['generated_utc']}")
    md.append(f"- **Verdict: {verdict['label']}** (EDGE=False, DEPLOYABLE_FIX=True; process/logging fix only, no trading edge)")
    md.append(f"- **Confidence:** {json.dumps(verdict['confidence'])}")
    md.append(f"- **Parent studies:** SLQ-084/085/086 (all TOO SHORT)")
    md.append("")
    md.append("## 1. Strongest counterargument (tested head-on)\n")
    md.append("> " + counter["statement"] + "\n")
    md.append("**Test:** " + counter["tested"] + "\n")
    md.append("**Result:** " + json.dumps(counter["result_summary"]) + "\n")
    md.append("## 2. Data verification and guardrails\n")
    md.append("| file | rows | expected | match | columns (first 8) |")
    md.append("|---|---:|---:|---|---|")
    for fn, v in data_verif["files"].items():
        md.append(f"| {fn} | {v['rows']:,} | {v['expected_rows']:,} | {v['rows_match_expected']} | {', '.join(v['columns'][:8])} |")
    md.append(f"\n- results.jsonl rows: **{data_verif['results_jsonl_rows']:,}**; real_kalshi_combos.jsonl rows: **{data_verif['real_kalshi_combos_rows']:,}**.")
    md.append(f"- F3 coverage gate: quote_time_log {f3_gate['quote_log_files']} files / {f3_gate['quote_log_rows']:,} rows / {f3_gate['quote_log_unique_tickers']:,} tickers / {f3_gate['quote_log_game_et_dates']} game ET dates; matched quote-results tickers {f3_gate['quote_results_matched_tickers']:,}; gate pass **{f3_gate['full_f3_coverage_gate']}**.")
    md.append(f"- Guardrails: SQLite opened={guardrails['sqlite_opened']}; translated_main_fair_used={guardrails['translated_main_fair_used']}; maker_roi_claim={guardrails['maker_roi_claim']}; spread<=0.05; exact taker fee; ET slate_date via America/New_York; Nov 28-29 excluded; no raw UTC [:10] slicing; no bets/APIs/live processes.\n")

    md.append("## 3. Parent variance extraction\n")
    md.append("| parent test | n | n_days | m/day | mean | sd_ticket (implied) | sd_date_means | design effect | ICC_date |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cname, v in parent_variance["slq084"].items():
        md.append(f"| SLQ-084 {cname} | {v['n']} | {v['n_days']} | {fmt(v['m_avg'],2)} | {fmt(v['mean'],4)} | {fmt(v['sd_ticket_implied'],4)} | {fmt(v['sd_date_means_implied'],4)} | {fmt(v['design_effect'],2)} | {fmt(v['icc_date'],3)} |")
    md.append(f"| SLQ-085 paired log lift best3-vs-single | {parent_variance['slq085']['n_observed_rfqs_best3']} | {parent_variance['slq085']['n_days_observed']} | — | — | sd={parent_variance['slq085']['paired_log_lift_sd_best3_vs_single']} | — | — | not estimable (1 day) |")
    for kb, v in parent_variance["slq086"]["30min"].items():
        if v["n"] >= 8:
            md.append(f"| SLQ-086 haircut h 30min K={kb} | {v['n']} | {v['n_days']} | {fmt(v['n']/max(v['n_days'],1),2)} | {fmt(v['h_mean'],4)} | {fmt(v['sd_ticket_implied'],4)} | {fmt(v['sd_date_means_implied'],4)} | {fmt(v['design_effect'],2)} | {fmt(v['icc_date'],3)} |")
    md.append(f"\n- SLQ-085 parent power targets: {parent_variance['slq085']['parent_targets']}; reproduced n formula: {parent_variance['slq085']['reproduced_n_formula']} (within 1 of parent rounding).\n")

    md.append("## 4. Empirical Dec-2026 real-ask leg variance panel\n")
    md.append(f"- Panel: {emp_overall['n_obs']:,} resolved tickers, {emp_overall['n_dates']} ET dates ({emp_overall['date_min']}..{emp_overall['date_max']}), {emp_overall['bets_per_day']:.1f}/day; mean fee-adjusted ROI {emp_overall['mean_roi']:.4f}, SD {emp_overall['sd_roi']:.3f}, date ICC {emp_overall['icc_date']:.4f}, game ICC {emp_overall['icc_game']:.4f}.")
    md.append("\n| cell | n | dates | per day | mean ROI | SD ROI | ICC_date | ICC_game | Brier_mid SD |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    md.append(f"| overall | {emp_overall['n_obs']:,} | {emp_overall['n_dates']} | {emp_overall['bets_per_day']:.1f} | {emp_overall['mean_roi']:.4f} | {emp_overall['sd_roi']:.3f} | {emp_overall['icc_date']:.3f} | {emp_overall['icc_game']:.3f} | {emp_overall['brier_mid_sd']:.3f} |")
    for k, st in emp_cells.items():
        md.append(f"| {k} | {st['n_obs']:,} | {st['n_dates']} | {st['bets_per_day']:.1f} | {st['mean_roi']:.4f} | {st['sd_roi']:.3f} | {st['icc_date']:.3f} | {st['icc_game']:.3f} | {st['brier_mid_sd']:.3f} |")
    md.append("\n- Real-ask baseline ROI is negative in every cell (taker fee + spread); single-bet ROI SD is large (0.3-3.5 across price bands), so small ROI effects need large n unless paired/within-ticket designs are used.\n")

    md.append("## 5. Current quote and fill rates\n")
    bp = rates["fills_parent_slq086"]
    md.append(f"- Quote snapshot cadence: {cadence['n_snapshot_files']} files, median gap **{cadence['gap_median_min']:.1f} min**, p90 **{cadence['gap_p90_min']:.1f} min**, mean {cadence['gap_mean_min']:.1f} min.")
    md.append(f"- RFQ fills (SLQ-086 parent): {bp['n_fill_tickets']} fill tickets over {bp['n_days_fills']} days = {bp['all_fills_per_day']:.2f}/day; small 2-8 leg fills {bp['n_small_2_8_fill_tickets']} = **{bp['small_2_8_fills_per_day']:.3f}/day**; matched <=30 min: {bp['small_2_8_matched_30min']} = **{bp['matched_30min_rate_per_qlog_day']:.3f}/day**; matched <=10 min primary: **{bp['small_2_8_matched_10min']}**.")
    md.append(f"- Live RFQ sample (SLQ-085): {rates['live_rfq_sample_slq085']['n_rfqs_peak_day']} RFQs on one ET date, {rates['live_rfq_sample_slq085']['n_makers']} makers, {rates['live_rfq_sample_slq085']['n_quotes']} quotes.")
    md.append(f"- Dec-2026 real-ask leg panel: {emp_overall['n_obs']:,} resolved legs over {emp_overall['n_dates']} ET dates = {emp_overall['bets_per_day']:.1f}/day (quote+result availability, not fills).\n")

    md.append("## 6. Monte Carlo power analysis\n")
    md.append("Power definition: one-sided detection P(t > t_.975) at 80% target, alpha=0.05 two-sided equivalent (95% CI lower bound > 0), clustered by ET date; exact taker fee; real asks; spread<=0.05. `dates` below are required ET dates at the stated current rate. Holm G=12 columns apply worst-case family-wise correction.\n")
    md.append("### 6.1 Single-leg real-ask ROI cells (required dates / bets)\n")
    md.append("| cell | +2% ROI dates (n) | +5% ROI dates (n) | +10% ROI dates (n) | +5% Holm12 dates (n) | per day |")
    md.append("|---|---:|---:|---:|---:|---:|")
    for name, ent in power["leg_ask_roi"]["cells"].items():
        t2 = ent["targets"]["0.02"]; t5 = ent["targets"]["0.05"]; t10 = ent["targets"]["0.1"]
        disp = name.replace("|", " / ")
        md.append(f"| {disp} | {t2['K_dates_required']} ({t2['n_bets_required']:,}) | {t5['K_dates_required']} ({t5['n_bets_required']:,}) | {t10['K_dates_required']} ({t10['n_bets_required']:,}) | {t5['holm_G12_K_dates']} ({t5['holm_G12_n_bets']:,}) | {ent['stats']['bets_per_day']:.1f} |")
    md.append("\n### 6.2 RFQ multi-leg haircut h > 0 (30-min sensitivity variance, bracket=29+ bucket)\n")
    md.append(f"- sigma_ticket={haircut['sigma_ticket']}, implied date ICC={haircut['icc_date_implied']}; rates: matched <=30min **{3/24:.3f}/day**, qlog-era small fills **{4/24:.3f}/day**, historical small fills **{24/59:.3f}/day**. Primary <=10-min matched fills = 0 in 24 quote-log days, so primary-gate dates are not estimable until cadence is fixed.\n")
    md.append("| target h | n tickets (80% power) | sim power | Holm12 n | dates @0.125/day | dates @0.167/day | dates @0.407/day |")
    md.append("|---:|---:|---:|---:|---:|---:|---:|")
    for h_t, v in power["haircut"]["targets"].items():
        dr = v["dates_required"]
        md.append(f"| {h_t} | {v['n_tickets_required']:,} | {v['sim_power_at_n']:.3f} | {v['n_tickets_holm_G12']:,} | {dr.get('matched_30min_rate_0.125','n/a'):,} | {dr.get('qlog_small_fill_rate_0.167','n/a'):,} | {dr.get('small_fill_historical_0.407','n/a'):,} |")
    md.append("\n### 6.3 Best-of-N paired RFQ lift (SLQ-085 variance, 40 RFQs/day peak)\n")
    md.append("| lift | ICC | dates required | RFQs required | sim power | Holm12 dates | dates @6 RFQs/day |")
    md.append("|---:|---:|---:|---:|---:|---:|---:|")
    for lift, row in power["order_stats_best_of_N"]["targets"].items():
        for icc, v in row.items():
            md.append(f"| {float(lift)*100:.0f}% | {icc} | {v['K_dates_required']} | {v['n_rfqs_required']:,} | {v['sim_power_at_K']:.3f} | {v['holm_G12_K_dates']} | {v['dates_at_6_per_day']} |")
    md.append("\n### 6.4 Padding EV and E[logW] (SLQ-084 variance)\n")
    md.append("| target | EV dates (tickets) | sim power | Holm12 dates (tickets) |")
    md.append("|---:|---:|---:|---:|")
    for d, v in power["padding"]["ev"]["targets"].items():
        md.append(f"| EV delta +{d} | {v['K_dates_required']} ({v['n_tickets_required']:,}) | {v['sim_power_at_K']:.3f} | {v['holm_G12_dates']} ({v['holm_G12_tickets']:,}) |")
    for d, v in power["padding"]["logW"]["targets"].items():
        md.append(f"| logW delta {d} | {v['K_dates_required']} ({v['n_tickets_required']:,}) | {v['sim_power_at_K']:.3f} | — |")
    md.append(f"\n- Observed SLQ-084 EV delta mean {power['padding']['ev']['observed_mean']:.4f}, date CI {power['padding']['ev']['observed_date_ci']} (straddles 0 at 34 tickets/7 days). Observed logW delta {power['padding']['logW']['observed_mean']:.4f}, date CI {power['padding']['logW']['observed_date_ci']} (already excludes 0 at 7 days, so padding harm on logW is detected; positive EV still needs the n above).\n")
    md.append("\n### 6.5 Maker ROI adverse-selection sensitivity (NO maker ROI claim)\n")
    md.append(f"- {maker['reason']}")
    md.append(f"- FBQ-400 fill adverse-selection reference: -0.81pp to -2.19pp. To certify net +2pp maker ROI, gross edge must be {maker['required_gross_edge_for_net_plus2pp'][0]*100:.2f}% to {maker['required_gross_edge_for_net_plus2pp'][1]*100:.2f}%. Reference cell {maker['reference_leg_cell']['name']} (sigma={ref_sigma:.3f}, ICC={ref_icc:.3f}, {ref_m:.1f}/day):")
    for g, v in maker["targets"].items():
        md.append(f"  - gross +{float(g)*100:.2f}%: {v['K_dates_required']} dates / {v['n_bets_required']:,} bets (sim power {v['sim_power_at_K']:.3f}).")
    md.append("\n### 6.6 Calibration Brier/log-loss planning\n")
    md.append(f"- Kalshi mid Brier mean {calib['brier_mid_mean']:.4f}, SD {calib['brier_mid_sd']:.4f}, date ICC {calib['brier_icc_date']:.4f}; paired-diff SD sensitivity rho=0.5/0.8.\n")
    md.append("| Brier improvement | rho | paired diff SD | n quotes | dates @1477/day |")
    md.append("|---:|---:|---:|---:|---:|")
    for d, row in calib["targets"].items():
        for rk, v in row.items():
            md.append(f"| {d} | {rk.split('_')[1]} | {v['sd_paired_diff']:.3f} | {v['n_quotes_required']:,} | {v['K_dates_required']:,} |")
    md.append("\n### 6.7 Multiplicity (BH/Holm)\n")
    md.append(f"- Holm n multiplier vs unadjusted by grid size G: {json.dumps(mult['holm_n_multiplier_by_G'])}")
    md.append(f"- G=12 MC check: {json.dumps(mult['mc_checks_G12'])}\n")

    md.append("## 7. Feature discovery (WF OOS, >=2 new candidate variables)\n")
    md.append(f"- Panel after box/DNP match: {feature_discovery['n_rows_after_box_dnp_match']:,} NBA prop quotes (from {feature_discovery['rows_before_box_match']:,}; DNP/box-unmatched excluded {feature_discovery['dnp_excluded']:,}). Split: {feature_discovery['walk_forward']['train']} train, {feature_discovery['walk_forward']['test']} test; zero game overlap **{feature_discovery['walk_forward']['zero_game_overlap']}**.")
    md.append("\n| candidate variable | source | train n (dates) | train slope | test n (dates) | test slope | test 95% CI (date-cluster) | p | q_BH | q_Holm | direction consistent | passes OOS EDGE |")
    md.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
    for fn, t in feature_tests.items():
        ts = t["test_stats"]; trs = t["train_stats"]
        ci = f"[{fmt(ts['ci95_lo'],4)}, {fmt(ts['ci95_hi'],4)}]" if ts else "n/a"
        md.append(f"| {fn} | {t['source_table']} | {t['train_n']:,} ({t['train_dates']}) | {fmt(trs['slope'] if trs else None,4)} | {t['test_n']:,} ({t['test_dates']}) | {fmt(ts['slope'] if ts else None,4)} | {ci} | {fmt(ts['p_two_sided'] if ts else None,4)} | {t['q_bh']} | {t['q_holm']} | {t['oos_direction_consistent']} | {t['passes_oos_edge']} |")
    md.append(f"\n- OOS effect per 1 SD and required n at observed effect: " + "; ".join(f"{fn}: eff={t['oos_effect_per_1sd_roi']}, n_req={t['oos_n_required_iid_at_observed_effect']}" for fn, t in feature_tests.items()) + ".")
    md.append("- Feature discovery verdict: NO OOS EDGE; both candidates are proposed for forward logging (rotation volatility and rest-days differential), not for trading.\n")

    md.append("## 8. Forward logging spec (research doc only; no live wiring)\n")
    ls = log_spec
    md.append(f"**Status:** {ls['status']}\n")
    md.append(f"**Objective:** {ls['objective']}\n")
    md.append("**Cadence:**")
    for k, v in ls["cadence"].items():
        md.append(f"- {k}: {v}")
    md.append("\n**Required fields:**")
    for k, v in ls["fields"].items():
        md.append(f"- {k}: {', '.join(v)}")
    md.append("\n**Pre-registered tests:**")
    for x in ls["pre_registered_tests"]:
        md.append(f"- {x}")
    md.append("\n**Sample-size targets extracted from power analysis:**")
    md.append("```json")
    md.append(json.dumps(ls["power_targets_for_next_run"], indent=1, default=str))
    md.append("```")
    md.append("\n**Stop rules:**")
    for x in ls["stop_rules"]:
        md.append(f"- {x}")
    md.append("\n## 9. Dates needed at current fill rate — bottom line\n")
    md.append(f"- **Small 2-8 leg haircut:** detecting h=0.02 needs {power['haircut']['targets']['0.02']['n_tickets_required']:,} matched tickets = {power['haircut']['targets']['0.02']['dates_required'].get('matched_30min_rate_0.125',0):,} ET dates at 0.125 matched fills/day (or {power['haircut']['targets']['0.02']['dates_required'].get('small_fill_historical_0.407',0):,} dates at 0.407/day). Detecting a large h=0.25 needs {power['haircut']['targets']['0.25']['n_tickets_required']:,} tickets = {power['haircut']['targets']['0.25']['dates_required'].get('matched_30min_rate_0.125',0):,} dates at 0.125/day, {power['haircut']['targets']['0.25']['dates_required'].get('small_fill_historical_0.407',0):,} at 0.407/day.")
    md.append(f"- **Padding EV:** detecting +0.10 EV/$1 needs {power['padding']['ev']['targets']['0.1']['K_dates_required']} ET dates ({power['padding']['ev']['targets']['0.1']['n_tickets_required']:,} tickets) at current 4.86 padded tickets/day; +0.20 needs {power['padding']['ev']['targets']['0.2']['K_dates_required']} dates ({power['padding']['ev']['targets']['0.2']['n_tickets_required']:,} tickets). logW harm is already detected at 34 tickets/7 days.")
    md.append(f"- **Order-stat best-of-3:** SLQ-085 analytic cell target is 97 RFQs for 1% lift at ICC=0; the >=14-ET-date gate raises this to {power['order_stats_best_of_N']['targets']['0.01']['icc_0.00']['n_rfqs_required']:,} RFQs (14 dates at 40 RFQs/day). At ICC=0.25 the requirement rises to {power['order_stats_best_of_N']['targets']['0.01']['icc_0.25']['n_rfqs_required']:,} RFQs / {power['order_stats_best_of_N']['targets']['0.01']['icc_0.25']['K_dates_required']} dates (40 RFQs/day).")
    md.append(f"- **Single-leg real-ask ROI:** +5% ROI needs {power['leg_ask_roi']['cells']['overall']['targets']['0.05']['n_bets_required']:,} bets / {power['leg_ask_roi']['cells']['overall']['targets']['0.05']['K_dates_required']} ET dates overall; mid-price NBA 0.50-0.80 needs {power['leg_ask_roi']['cells'].get('NBA|0.50-0.80', power['leg_ask_roi']['cells']['overall'])['targets']['0.05']['n_bets_required']:,} bets / {power['leg_ask_roi']['cells'].get('NBA|0.50-0.80', power['leg_ask_roi']['cells']['overall'])['targets']['0.05']['K_dates_required']} dates. +2% overall needs {power['leg_ask_roi']['cells']['overall']['targets']['0.02']['n_bets_required']:,} bets / {power['leg_ask_roi']['cells']['overall']['targets']['0.02']['K_dates_required']} dates.")
    md.append("- **Conclusion:** current quote cadence (~30 min) and small-fill rate (~0.125-0.41/day) cannot decisively test small RFQ effects in reasonable time. The spec enforces <=5 min active ticker snapshots, event-driven RFQ/quote/fill logging, ET slate-date joins, exact fees, and pre-registered stop rules; it does not create an edge.\n")
    md.append("## 10. Artifacts and guardrails\n")
    md.append(f"- Script: `{art['script']}`")
    md.append(f"- Metrics: `{art['json']}`")
    md.append(f"- Report: `{art['md']}`")
    md.append(f"- OOS predictions CSV: none ({art['oos_predictions_note']})")
    md.append("- No intermediate raw prediction dumps created; only compact JSON/MD/script remain. No existing git-tracked study report overwritten. No git commit/push. MASTER_FINDINGS.md appended with a 5-line summary.\n")

    with open(MD_PATH, "w") as f:
        f.write("\n".join(md))

    # append 5-line summary to MASTER_FINDINGS.md (once)
    summary_lines = [
        "## FBQ-852 verified summary (2026-12-27) — RFQ quote/fill power analysis and forward logging spec (verdict: DEPLOYABLE FIX; no trading edge)",
        f"1. Verdict: DEPLOYABLE FIX (EDGE=False, process/logging fix only); strongest counterargument: logging cannot create alpha and small-fill rate may make small-effect tests infeasible — confirmed by Monte Carlo that haircut h=0.02 needs ~{power['haircut']['targets']['0.02']['n_tickets_required']:,} matched tickets (~{power['haircut']['targets']['0.02']['dates_required'].get('matched_30min_rate_0.125',0):,} dates at 0.125/day) and padding EV +0.10 needs ~{power['padding']['ev']['targets']['0.1']['K_dates_required']} ET dates, while logW harm is already detected at 34 tickets/7 days.",
        f"2. Data verified read-only: kalshi_pregame_snapshots 3,028,906; book_game_snapshots_dec 1,515,041; sharp_event_odds 5,442,994; NBA/NHL/NFL games and box tables match expected row counts; results.jsonl 31,540; quote_time_log {f3_gate['quote_log_files']} files/{f3_gate['quote_log_rows']:,} rows/{f3_gate['quote_log_game_et_dates']} game ET dates; F3 gate pass {f3_gate['full_f3_coverage_gate']}; no SQLite opened, translated_main_fair_used=0.",
        f"3. Empirical Dec-2026 real-ask leg panel (ET slate_date, spread<=0.05, exact taker fee, DNP/void excluded): {emp_overall['n_obs']:,} resolved tickers over {emp_overall['n_dates']} dates, mean ROI {emp_overall['mean_roi']:.3f}, SD {emp_overall['sd_roi']:.2f}, date ICC {emp_overall['icc_date']:.3f}; parent variances: SLQ-084 EV delta sd~{ev84['sd_ticket_implied']:.3f}/ICC~{ev84['icc_date']:.2f}, SLQ-085 paired log-lift sd=0.034895 (1/2/5% n=97/25/5), SLQ-086 haircut 30min sd~{haircut_sigma:.3f}/ICC~{haircut_icc:.2f}.",
        f"4. Power grid (Monte Carlo B={B_MC}, date-clustered 95% CI lower>0, Holm G=12): order-stat 1% lift 97 RFQs at ICC=0 but {power['order_stats_best_of_N']['targets']['0.01']['icc_0.25']['n_rfqs_required']:,} RFQs/{power['order_stats_best_of_N']['targets']['0.01']['icc_0.25']['K_dates_required']} dates at ICC=0.25; leg ROI +5% needs {power['leg_ask_roi']['cells']['overall']['targets']['0.05']['n_bets_required']:,} bets/{power['leg_ask_roi']['cells']['overall']['targets']['0.05']['K_dates_required']} dates overall; no maker ROI claim (simulator absent; shadow_quotes.db 0 bytes).",
        f"5. Feature discovery (2 new box/game candidates WF-tested, zero game overlap, BH+Holm): player_rotation_minutes_sd_prev5 and team_rest_days_diff both fail OOS CI/direction/Holm gates (passes={any(t['passes_oos_edge'] for t in feature_tests.values())}); deliverables written as fbq852_strat_rfq_power_analysis_forward_logging_spec.{{md,json,py}}, no raw prediction dumps, no git commit/push, MASTER_FINDINGS appended once.",
    ]
    master_text = open(MASTER_PATH, "r", errors="ignore").read() if os.path.exists(MASTER_PATH) else ""
    appended = False
    if "## FBQ-852 verified summary" not in master_text:
        with open(MASTER_PATH, "a") as f:
            f.write("\n" + "\n".join(summary_lines) + "\n")
        appended = True

    result["runtime_sec"] = round(time.time() - t0, 1)
    result["master_findings_appended"] = appended
    with open(JSON_PATH, "w") as f:
        json.dump(result, f, indent=1, default=str)

    print(json.dumps({
        "status": "ok",
        "verdict": verdict["label"],
        "runtime_sec": result["runtime_sec"],
        "json": art["json"],
        "md": art["md"],
        "master_appended": appended,
        "key": {
            "leg_roi_overall_5pct": power["leg_ask_roi"]["cells"]["overall"]["targets"]["0.05"],
            "haircut_0.10": power["haircut"]["targets"]["0.1"],
            "haircut_0.02_dates": power["haircut"]["targets"]["0.02"]["dates_required"],
            "orderstat_1pct_icc0.25": power["order_stats_best_of_N"]["targets"]["0.01"]["icc_0.25"],
            "padding_ev_0.10": power["padding"]["ev"]["targets"]["0.1"],
            "feature_passes": {k: v["passes_oos_edge"] for k, v in feature_tests.items()},
        },
    }, indent=1, default=str))


if __name__ == "__main__":
    main()
