#!/usr/bin/env python3
"""Canonical Market-Cracking Evaluation Harness (research/crack/harness.py).

Scores ANY pregame signal STRICTLY against the market price:
  - Kalshi: entry_cost = ask + ceil(0.07 * ask * (1 - ask) * 100) / 100
  - Sportsbook: vigged executable decimal/American odds AND no-vig fair probability

Hard guarantees:
  1. Holdout guard: rejects any row with game_date >= 2026-12-28.
  2. Never scores against player median or naive 50% base rate.
  3. Game-clustered bootstrap 95% CIs (by game_id / event_id) for edge, ROI, and delta_logloss.
  4. Benjamini-Hochberg FDR (q-values) across every batch.
  5. Appends every evaluation to research/crack/multiple_testing_ledger.jsonl.
  6. Emits a research_test event via research.telemetry.emit.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CRACK_DIR = Path(__file__).resolve().parent
LEDGER_PATH = CRACK_DIR / "multiple_testing_ledger.jsonl"
SCOREBOARD_MD = CRACK_DIR / "SCOREBOARD.md"
SCOREBOARD_JSON = CRACK_DIR / "scoreboard.json"
HOLDOUT_START = "2026-12-28"
EPS = 1e-6


def kalshi_taker_fee(ask: np.ndarray | float) -> np.ndarray | float:
    """Exact Kalshi taker fee per $1 contract: ceil(0.07 * p * (1 - p) * 100) / 100."""
    arr = np.asarray(ask, dtype=np.float64)
    p = np.clip(arr, 0.0, 1.0)
    fee = np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    return float(fee) if np.ndim(ask) == 0 else fee


def american_to_decimal(american: np.ndarray | float) -> np.ndarray | float:
    """Convert American odds (-110, +150) to decimal odds (1.909, 2.50)."""
    arr = np.asarray(american, dtype=np.float64)
    dec = np.where(arr >= 0.0, 1.0 + arr / 100.0, 1.0 + 100.0 / np.maximum(np.abs(arr), 1e-9))
    return float(dec) if np.ndim(american) == 0 else dec


def american_to_implied(american: np.ndarray | float) -> np.ndarray | float:
    """Implied vigged probability 1 / decimal_odds."""
    dec = american_to_decimal(american)
    return 1.0 / dec


def two_way_novig(p1_vig: np.ndarray | float, p2_vig: np.ndarray | float) -> tuple[np.ndarray, np.ndarray]:
    """Proportional vig removal for a two-way market."""
    a = np.asarray(p1_vig, dtype=np.float64)
    b = np.asarray(p2_vig, dtype=np.float64)
    s = np.maximum(a + b, 1e-9)
    return a / s, b / s


def binary_logloss(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, EPS, 1.0 - EPS)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def binary_brier(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 0.0, 1.0)
    return (y - pc) ** 2


def bh_fdr(p_values: Sequence[float]) -> list[float]:
    """Benjamini-Hochberg FDR adjusted q-values preserving input order."""
    m = len(p_values)
    if m == 0:
        return []
    pv = np.asarray([1.0 if (p is None or math.isnan(p)) else float(p) for p in p_values], dtype=np.float64)
    order = np.argsort(pv)
    ranked = pv[order]
    q_ranked = np.empty(m, dtype=np.float64)
    running = 1.0
    for i in range(m - 1, -1, -1):
        rank = i + 1
        val = ranked[i] * m / rank
        running = min(running, val)
        q_ranked[i] = min(1.0, max(0.0, running))
    out = np.empty(m, dtype=np.float64)
    out[order] = q_ranked
    return [round(float(x), 6) for x in out]


def _check_holdout(game_dates: Sequence[str]) -> tuple[str, str]:
    clean = [str(d)[:10] for d in game_dates if d is not None and str(d).strip()]
    if not clean:
        return ("unknown", "unknown")
    bad = [d for d in clean if d >= HOLDOUT_START]
    if bad:
        raise ValueError(
            f"HOLDOUT VIOLATION: {len(bad)} rows have game_date >= {HOLDOUT_START} "
            f"(first offending date: {min(bad)}). Filter strictly < {HOLDOUT_START}."
        )
    return (min(clean), max(clean))


def _normal_one_sided_p(z: float) -> float:
    """One-sided p-value P(Z >= z) for standard normal."""
    if math.isnan(z):
        return 1.0
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def _cluster_bootstrap(
    game_ids: np.ndarray,
    edge_net: np.ndarray,
    pnl: np.ndarray,
    cost: np.ndarray,
    d_ll: np.ndarray,
    n_boot: int = 2000,
    seed: int = 20261231,
) -> dict[str, Any]:
    """Game-clustered bootstrap CIs and cluster-robust SE / p-value."""
    uniq, inv = np.unique(game_ids, return_inverse=True)
    G = len(uniq)
    n = len(edge_net)
    if n == 0 or G == 0:
        return {
            "n_games": 0,
            "edge_ci": [float("nan"), float("nan")],
            "roi_ci": [float("nan"), float("nan")],
            "dll_ci": [float("nan"), float("nan")],
            "cluster_se_edge": float("nan"),
            "p_value": 1.0,
            "boot_p_value": 1.0,
        }

    # Aggregate sums per game cluster for O(G * n_boot) vectorized bootstrap
    g_cnt = np.bincount(inv, minlength=G).astype(np.float64)
    g_edge = np.bincount(inv, weights=edge_net, minlength=G)
    g_pnl = np.bincount(inv, weights=pnl, minlength=G)
    g_cost = np.bincount(inv, weights=cost, minlength=G)
    g_dll = np.bincount(inv, weights=d_ll, minlength=G)

    mean_edge = float(g_edge.sum() / max(g_cnt.sum(), 1.0))

    # Cluster-robust SE for ratio estimator sum(edge_i) / sum(1)
    if G > 1:
        resid = g_edge - mean_edge * g_cnt
        se_edge = float(math.sqrt((G / (G - 1.0)) * float(np.sum(resid ** 2))) / max(g_cnt.sum(), 1.0))
    else:
        se_edge = float("nan")

    z = mean_edge / se_edge if (se_edge and not math.isnan(se_edge) and se_edge > 0) else 0.0
    p_norm = _normal_one_sided_p(z)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(n_boot, G))
    b_cnt = g_cnt[idx].sum(axis=1)
    b_edge = g_edge[idx].sum(axis=1) / np.maximum(b_cnt, 1.0)
    b_cost = g_cost[idx].sum(axis=1)
    b_roi = g_pnl[idx].sum(axis=1) / np.maximum(b_cost, 1e-9)
    b_dll = g_dll[idx].sum(axis=1) / np.maximum(b_cnt, 1.0)

    edge_ci = [float(np.quantile(b_edge, 0.025)), float(np.quantile(b_edge, 0.975))]
    roi_ci = [float(np.quantile(b_roi, 0.025)), float(np.quantile(b_roi, 0.975))]
    dll_ci = [float(np.quantile(b_dll, 0.025)), float(np.quantile(b_dll, 0.975))]
    boot_p = float((np.sum(b_edge <= 0.0) + 1.0) / (n_boot + 1.0))

    return {
        "n_games": int(G),
        "edge_ci": [round(edge_ci[0], 6), round(edge_ci[1], 6)],
        "roi_ci": [round(roi_ci[0], 6), round(roi_ci[1], 6)],
        "dll_ci": [round(dll_ci[0], 6), round(dll_ci[1], 6)],
        "cluster_se_edge": round(se_edge, 6) if not math.isnan(se_edge) else None,
        "z_stat": round(z, 4),
        "p_value": round(float(max(p_norm, boot_p)), 6),  # conservative of cluster-normal & bootstrap
        "p_value_normal": round(float(p_norm), 6),
        "p_value_boot": round(float(boot_p), 6),
    }


def evaluate_signal(
    *,
    hypothesis_id: str,
    title: str,
    sport: str,
    market: str,
    y: Sequence[int | float],
    market_p: Sequence[float],
    game_ids: Sequence[str],
    game_dates: Sequence[str],
    price_kind: str = "kalshi",
    model_p: Sequence[float] | None = None,
    novig_p: Sequence[float] | None = None,
    decimal_odds: Sequence[float] | None = None,
    sports_cause: str = "",
    notes: str = "",
    n_boot: int = 2000,
    seed: int = 20261231,
    log_ledger: bool = True,
    emit_telemetry: bool = True,
    batch_name: str = "ad_hoc",
) -> dict[str, Any]:
    """Evaluate a pregame signal strictly against market price.

    Parameters
    ----------
    y : binary outcomes (1 = bet won / hit, 0 = lost)
    market_p : executable implied price (Kalshi ask in (0,1), or sportsbook vigged implied prob)
    price_kind : "kalshi" (applies exact Kalshi taker fee) or "sportsbook" (uses decimal_odds or 1/market_p)
    model_p : optional signal probability for log-loss / Brier vs market; if None, uses empirical
              leave-one-out shrunken signal or market_p for diagnostic comparison.
    novig_p : optional fair no-vig probability for sportsbook log-loss/Brier baseline (defaults to market_p).
    decimal_odds : optional sportsbook decimal odds (defaults to 1 / market_p for sportsbook).
    """
    date_min, date_max = _check_holdout(game_dates)

    y_arr = np.asarray(y, dtype=np.float64)
    mp_arr = np.asarray(market_p, dtype=np.float64)
    gid_arr = np.asarray([str(g) for g in game_ids], dtype=object)

    valid = np.isfinite(y_arr) & np.isfinite(mp_arr) & (mp_arr > 0.005) & (mp_arr < 0.995)
    if decimal_odds is not None:
        dec_arr_all = np.asarray(decimal_odds, dtype=np.float64)
        valid &= np.isfinite(dec_arr_all) & (dec_arr_all > 1.0)
    else:
        dec_arr_all = None

    y_arr = y_arr[valid]
    mp_arr = mp_arr[valid]
    gid_arr = gid_arr[valid]
    n = int(len(y_arr))

    if n == 0:
        res = {
            "hypothesis_id": hypothesis_id,
            "title": title,
            "sport": sport,
            "market": market,
            "price_kind": price_kind,
            "batch_name": batch_name,
            "n": 0,
            "n_games": 0,
            "date_range": [date_min, date_max],
            "hit_rate": None,
            "mean_market_p": None,
            "mean_fee": None,
            "edge_vs_price_raw": None,
            "edge_vs_price_after_fee": None,
            "edge_ci_95": [None, None],
            "roi_after_fee": None,
            "roi_ci_95": [None, None],
            "market_logloss": None,
            "model_logloss": None,
            "delta_logloss": None,
            "dll_ci_95": [None, None],
            "market_brier": None,
            "model_brier": None,
            "delta_brier": None,
            "p_value": 1.0,
            "q_value": None,
            "review_verdict": "PENDING",
            "status": "NO_DATA",
            "sports_cause": sports_cause,
            "notes": notes,
            "evaluated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        return res

    if price_kind == "kalshi":
        fee = kalshi_taker_fee(mp_arr)
        cost = mp_arr + fee
        pnl = y_arr - cost
        edge_raw = y_arr - mp_arr
        edge_net = y_arr - cost
        base_p = mp_arr
    elif price_kind == "sportsbook":
        dec = dec_arr_all[valid] if dec_arr_all is not None else (1.0 / mp_arr)
        # Normalize to $1 payout contract equivalent so edge_net is directly comparable to Kalshi pp
        # Cost per $1 payout = 1 / dec = vigged implied prob; profit = y - 1/dec
        cost = 1.0 / dec
        fee = np.zeros_like(cost)
        pnl = y_arr - cost
        base_p = np.asarray(novig_p, dtype=np.float64)[valid] if novig_p is not None else cost
        edge_raw = y_arr - base_p
        edge_net = y_arr - cost
    else:
        raise ValueError(f"Unsupported price_kind={price_kind!r}; expected 'kalshi' or 'sportsbook'")

    if model_p is not None:
        mod_p = np.clip(np.asarray(model_p, dtype=np.float64)[valid], EPS, 1.0 - EPS)
    else:
        # When evaluating a pure market-subset selection rule without a separate probability model,
        # compute a simple market-anchored shift using out-of-fold mean residual would leak;
        # so default model_p = base_p (delta_logloss = 0.0) and report edge_vs_price_after_fee honestly.
        mod_p = base_p

    m_ll = binary_logloss(y_arr, base_p)
    s_ll = binary_logloss(y_arr, mod_p)
    d_ll = s_ll - m_ll  # negative = model beats market

    m_br = binary_brier(y_arr, base_p)
    s_br = binary_brier(y_arr, mod_p)

    boot = _cluster_bootstrap(gid_arr, edge_net, pnl, cost, d_ll, n_boot=n_boot, seed=seed)

    res = {
        "hypothesis_id": hypothesis_id,
        "title": title,
        "sport": sport,
        "market": market,
        "price_kind": price_kind,
        "batch_name": batch_name,
        "n": n,
        "n_games": boot["n_games"],
        "date_range": [date_min, date_max],
        "hit_rate": round(float(np.mean(y_arr)), 6),
        "mean_market_p": round(float(np.mean(mp_arr)), 6),
        "mean_fee": round(float(np.mean(fee)), 6),
        "edge_vs_price_raw": round(float(np.mean(edge_raw)), 6),
        "edge_vs_price_after_fee": round(float(np.mean(edge_net)), 6),
        "edge_ci_95": boot["edge_ci"],
        "roi_after_fee": round(float(np.sum(pnl) / max(float(np.sum(cost)), 1e-9)), 6),
        "roi_ci_95": boot["roi_ci"],
        "market_logloss": round(float(np.mean(m_ll)), 6),
        "model_logloss": round(float(np.mean(s_ll)), 6),
        "delta_logloss": round(float(np.mean(d_ll)), 6),
        "dll_ci_95": boot["dll_ci"],
        "market_brier": round(float(np.mean(m_br)), 6),
        "model_brier": round(float(np.mean(s_br)), 6),
        "delta_brier": round(float(np.mean(s_br - m_br)), 6),
        "cluster_se_edge": boot["cluster_se_edge"],
        "z_stat": boot["z_stat"],
        "p_value": boot["p_value"],
        "p_value_normal": boot["p_value_normal"],
        "p_value_boot": boot["p_value_boot"],
        "q_value": None,
        "review_verdict": "PENDING",
        "status": "EVALUATED",
        "sports_cause": sports_cause,
        "notes": notes,
        "evaluated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    if log_ledger:
        _append_ledger(res)
    if emit_telemetry:
        _emit_telemetry(res)
    return res


def run_batch(
    results: list[dict[str, Any]],
    *,
    batch_name: str,
    log_ledger: bool = True,
    emit_telemetry: bool = True,
) -> list[dict[str, Any]]:
    """Apply BH-FDR across a batch of evaluate_signal() results and log batch summary."""
    pvals = [r.get("p_value", 1.0) for r in results]
    qvals = bh_fdr(pvals)
    for r, q in zip(results, qvals):
        r["q_value"] = q
        r["batch_name"] = batch_name
        edge = r.get("edge_vs_price_after_fee")
        ci = r.get("edge_ci_95") or [None, None]
        n = r.get("n", 0)
        if n == 0 or edge is None:
            r["status"] = "NO_DATA"
        elif edge > 0 and ci[0] is not None and ci[0] > 0 and q <= 0.05 and n >= 100:
            r["status"] = "CANDIDATE_EDGE"
        elif edge <= 0 and ci[1] is not None and ci[1] < 0:
            r["status"] = "FAIL_NEGATIVE"
        else:
            r["status"] = "FAIL_NULL"

    if log_ledger:
        _append_ledger({
            "event": "batch_fdr_summary",
            "batch_name": batch_name,
            "m_tests": len(results),
            "n_candidates": sum(1 for r in results if r["status"] == "CANDIDATE_EDGE"),
            "evaluated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "q_by_id": {r["hypothesis_id"]: r["q_value"] for r in results},
        })
    if emit_telemetry:
        _emit_telemetry({
            "event": "crack_batch_summary",
            "batch_name": batch_name,
            "m_tests": len(results),
            "n_candidates": sum(1 for r in results if r["status"] == "CANDIDATE_EDGE"),
        })
    return results


def _append_ledger(record: dict[str, Any]) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=False) + "\n")


def _emit_telemetry(record: dict[str, Any]) -> None:
    try:
        from research.telemetry import emit
        emit("research_test", {
            "program": "crack",
            "hypothesis_id": record.get("hypothesis_id"),
            "batch_name": record.get("batch_name"),
            "sport": record.get("sport"),
            "market": record.get("market"),
            "n": record.get("n"),
            "edge_vs_price_after_fee": record.get("edge_vs_price_after_fee"),
            "roi_after_fee": record.get("roi_after_fee"),
            "delta_logloss": record.get("delta_logloss"),
            "p_value": record.get("p_value"),
            "q_value": record.get("q_value"),
            "status": record.get("status"),
            "review_verdict": record.get("review_verdict"),
        }, agent="crack_harness")
    except Exception:
        # Telemetry must never break evaluation
        pass


def update_scoreboard(results: list[dict[str, Any]]) -> None:
    """Write research/crack/scoreboard.json and research/crack/SCOREBOARD.md."""
    SCOREBOARD_JSON.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "holdout_guard": f"game_date < {HOLDOUT_START}",
        "count": len(results),
        "rows": results,
    }
    SCOREBOARD_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Market-Cracking Scoreboard (`research/crack/SCOREBOARD.md`)",
        "",
        f"**Updated (UTC):** {payload['updated_utc']} | **Holdout Guard:** strictly `game_date < {HOLDOUT_START}`",
        "**Rule:** Nothing counts as `CRACKED` unless `edge vs price after fees > 0`, game-clustered 95% CI > 0, BH `q <= 0.05`, `n >= 100`, and independent manager review = `PASS`.",
        "",
        "| Hypothesis | Sport | Market | n (games) | Edge vs Price (after fee) | 95% Clustered CI | ROI (after fee) | Δ LogLoss | BH q | Review Verdict | Status |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for r in results:
        hid = f"{r['hypothesis_id']} {r['title']}"
        n_str = f"{r['n']} ({r['n_games']})"
        edge = r.get("edge_vs_price_after_fee")
        edge_s = f"{edge*100:+.2f}pp" if edge is not None else "—"
        ci = r.get("edge_ci_95") or [None, None]
        ci_s = f"[{ci[0]*100:+.2f}, {ci[1]*100:+.2f}]pp" if ci[0] is not None else "—"
        roi = r.get("roi_after_fee")
        roi_s = f"{roi*100:+.2f}%" if roi is not None else "—"
        dll = r.get("delta_logloss")
        dll_s = f"{dll:+.5f}" if dll is not None else "—"
        q = r.get("q_value")
        q_s = f"{q:.4f}" if q is not None else "—"
        lines.append(
            f"| {hid} | {r['sport']} | {r['market']} | {n_str} | {edge_s} | {ci_s} | {roi_s} | {dll_s} | {q_s} | {r.get('review_verdict', 'PENDING')} | {r.get('status', 'EVALUATED')} |"
        )
    if not results:
        lines.append("| *(awaiting Batch 1)* | — | — | 0 | — | — | — | — | — | — | — |")
    lines.append("")
    SCOREBOARD_MD.write_text("\n".join(lines), encoding="utf-8")


def _selftest() -> None:
    rng = np.random.default_rng(42)
    N = 1200
    gids = [f"G{i // 4}" for i in range(N)]
    dates = ["2026-12-15"] * N
    asks = rng.uniform(0.55, 0.90, size=N)
    # Null signal: y ~ Bernoulli(asks) -> after Kalshi fee, edge should be negative
    y_null = (rng.random(N) < asks).astype(int)
    r_null = evaluate_signal(
        hypothesis_id="SELFTEST-NULL",
        title="Null market check",
        sport="NBA",
        market="SPREAD",
        y=y_null,
        market_p=asks,
        game_ids=gids,
        game_dates=dates,
        price_kind="kalshi",
        n_boot=400,
        log_ledger=False,
        emit_telemetry=False,
    )
    assert r_null["edge_vs_price_after_fee"] < 0.03, r_null
    # Strong synthetic edge: y ~ Bernoulli(min(0.98, asks + 0.10))
    y_edge = (rng.random(N) < np.minimum(0.98, asks + 0.10)).astype(int)
    r_edge = evaluate_signal(
        hypothesis_id="SELFTEST-EDGE",
        title="Synthetic +8pp edge check",
        sport="NBA",
        market="SPREAD",
        y=y_edge,
        market_p=asks,
        model_p=np.minimum(0.98, asks + 0.08),
        game_ids=gids,
        game_dates=dates,
        price_kind="kalshi",
        n_boot=400,
        log_ledger=False,
        emit_telemetry=False,
    )
    assert r_edge["edge_vs_price_after_fee"] > 0.03 and r_edge["delta_logloss"] < 0, r_edge
    # Holdout guard must raise
    raised = False
    try:
        evaluate_signal(
            hypothesis_id="SELFTEST-HOLDOUT",
            title="Holdout guard",
            sport="NBA",
            market="SPREAD",
            y=[1, 0],
            market_p=[0.5, 0.5],
            game_ids=["G1", "G2"],
            game_dates=["2026-12-27", "2026-12-28"],
            log_ledger=False,
            emit_telemetry=False,
        )
    except ValueError:
        raised = True
    assert raised, "Holdout guard failed to raise on 2026-12-28!"
    batch = run_batch([r_null, r_edge], batch_name="selftest", log_ledger=False, emit_telemetry=False)
    assert batch[1]["status"] == "CANDIDATE_EDGE", batch[1]
    print("harness.py selftest PASSED:", {
        "null_edge_pp": round(r_null["edge_vs_price_after_fee"] * 100, 2),
        "edge_pp": round(r_edge["edge_vs_price_after_fee"] * 100, 2),
        "edge_q": batch[1]["q_value"],
        "holdout_guard": "OK",
    })


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        _selftest()
