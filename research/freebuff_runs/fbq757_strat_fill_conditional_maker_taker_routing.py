#!/usr/bin/env python3
"""FBQ-757: fill-conditional maker-versus-taker routing diagnostics.

Research only. Reads quote parquet, settled results, NBA box JSON, and the
cached FBQ-404 shadow simulation. It does not open SQLite databases, place
orders, modify source inputs, or update live systems. New artifacts are limited
to research/freebuff_runs/.

The fixed seasonal router experiment is fail-closed: quote/fill training labels
for F1/F2 are not available in the local quote-time archive, so this script
reports those router folds as not estimable instead of fitting on F3 test dates.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import subprocess
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd


ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq757_strat_fill_conditional_maker_taker_routing"
REPORT = OUT / f"{STEM}.md"
METRICS = OUT / f"{STEM}.json"
PREDS = OUT / f"{STEM}_preds.csv"
SCRIPT = OUT / f"{STEM}.py"
MASTER = OUT / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SCALAR_RESULTS = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
SHADOW = OUT / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = OUT / "maker_fill_simulator.py"
BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
SEED = 7572026
BOOTSTRAPS = 1000


def load_maker_simulator():
    spec = importlib.util.spec_from_file_location("fbq757_maker_fill_simulator", MAKER_SIM)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


MFS = load_maker_simulator()


def git_tracked(path: Path) -> bool:
    rel = str(path.relative_to(ROOT))
    p = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
        capture_output=True,
        text=True,
        check=False,
    )
    return p.returncode == 0


def preflight() -> None:
    for path in (REPORT, METRICS, PREDS):
        if git_tracked(path):
            raise SystemExit(f"REFUSE: output is git-tracked; will not overwrite {path}")
        if path.exists():
            raise SystemExit(f"REFUSE: output already exists; will not overwrite {path}")
    if git_tracked(SCRIPT) and SCRIPT.resolve() != Path(__file__).resolve():
        raise SystemExit(f"REFUSE: script target is git-tracked: {SCRIPT}")


def norm_name(value: object) -> str:
    import re
    import unicodedata

    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z ]", " ", text)
    text = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", text)
    return " ".join(text.split())


def utc_to_et_date(value: object) -> str | None:
    try:
        stamp = pd.Timestamp(value)
        if stamp.tzinfo is None:
            stamp = stamp.tz_localize("UTC")
        return stamp.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return None


def load_settled_results() -> tuple[pd.DataFrame, set[str]]:
    settled: dict[str, str] = {}
    with RESULTS.open() as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            ticker, result = row.get("ticker"), row.get("result")
            status = row.get("status")
            if ticker and result in ("yes", "no") and status in (None, "finalized"):
                settled[str(ticker)] = str(result)

    excluded_scalar: set[str] = set()
    if SCALAR_RESULTS.exists():
        with SCALAR_RESULTS.open() as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("ticker"):
                    excluded_scalar.add(str(row["ticker"]))
    for ticker in excluded_scalar:
        settled.pop(ticker, None)

    result_df = pd.DataFrame({"ticker": list(settled), "result": list(settled.values())})
    return result_df, excluded_scalar


def load_nba_played() -> set[tuple[str, str]]:
    """Return (ET game date, normalized player name) for players with MIN > 0."""
    played: set[tuple[str, str]] = set()
    for folder in BOX_DIRS:
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.json")):
            try:
                row = json.loads(path.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            slate_date = utc_to_et_date(row.get("date"))
            if not slate_date:
                continue
            for team in row.get("players", []) or []:
                for stat in team.get("statistics", []) or []:
                    names = stat.get("names", []) or []
                    if "MIN" not in names:
                        continue
                    min_idx = names.index("MIN")
                    for athlete in stat.get("athletes", []) or []:
                        name = (athlete.get("athlete") or {}).get("displayName") or (athlete.get("athlete") or {}).get("shortName")
                        if not name:
                            continue
                        stats = athlete.get("stats") or []
                        if min_idx >= len(stats):
                            continue
                        try:
                            raw_min = str(stats[min_idx])
                            if ":" in raw_min:
                                mins, secs = raw_min.split(":", 1)
                                minutes = float(mins) + float(secs) / 60.0
                            else:
                                minutes = float(raw_min)
                        except (TypeError, ValueError):
                            minutes = 0.0
                        if minutes > 0:
                            played.add((slate_date, norm_name(name)))
    return played


def bootstrap_mean(values: np.ndarray, clusters: np.ndarray, seed: int) -> tuple[list[float] | None, float | None]:
    values = np.asarray(values, dtype=float)
    codes, labels = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    if len(labels) < 2 or len(values) == 0:
        return None, None
    sums = np.bincount(codes, weights=values, minlength=len(labels))
    counts = np.bincount(codes, minlength=len(labels)).astype(float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(labels), size=(BOOTSTRAPS, len(labels)))
    den = counts[picks].sum(axis=1)
    draws = sums[picks].sum(axis=1) / np.maximum(den, 1.0)
    ci = np.percentile(draws, [2.5, 97.5]).astype(float).tolist()
    p_lo = (np.sum(draws <= 0) + 1.0) / (len(draws) + 1.0)
    p_hi = (np.sum(draws >= 0) + 1.0) / (len(draws) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return ci, p_two


def bootstrap_ratio(numerator: np.ndarray, denominator: np.ndarray, clusters: np.ndarray, seed: int) -> tuple[list[float] | None, float | None]:
    codes, labels = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    if len(labels) < 2 or len(numerator) == 0:
        return None, None
    sn = np.bincount(codes, weights=np.asarray(numerator, float), minlength=len(labels))
    sd = np.bincount(codes, weights=np.asarray(denominator, float), minlength=len(labels))
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(labels), size=(BOOTSTRAPS, len(labels)))
    draws = sn[picks].sum(1) / np.maximum(sd[picks].sum(1), 1e-12)
    ci = np.percentile(draws[np.isfinite(draws)], [2.5, 97.5]).astype(float).tolist()
    p_pos = float((np.sum(draws <= 0) + 1) / (np.isfinite(draws).sum() + 1))
    return ci, p_pos


def bh_holm(p_values: list[float]) -> tuple[list[float], list[float]]:
    p = np.asarray(p_values, dtype=float)
    m = len(p)
    order = np.argsort(p)
    bh = np.empty(m)
    bh_sorted = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    bh[order] = np.clip(bh_sorted, 0.0, 1.0)
    holm = np.empty(m)
    running = 0.0
    for rank, ix in enumerate(order):
        running = max(running, (m - rank) * p[ix])
        holm[ix] = min(1.0, running)
    return bh.tolist(), holm.tolist()


def finite(x: object) -> bool:
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def build_f3(result_df: pd.DataFrame) -> tuple[dict, pd.DataFrame, list[str]]:
    con = duckdb.connect(database=":memory:")
    con.execute("SET threads=1")
    con.execute("SET memory_limit='1200MB'")
    con.register("settled", result_df)
    con.execute(f"""
        CREATE TEMP VIEW f3 AS
        SELECT t.ticker, t.side, t.series, t.sport, t.game_key AS gid, t.player,
               t.snapshot_id, CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
               CAST(t.minutes_to_tip AS DOUBLE) AS minutes_to_tip,
               CAST(t.bid AS DOUBLE) AS bid, CAST(t.ask AS DOUBLE) AS ask,
               (CAST(t.bid AS DOUBLE) + CAST(t.ask AS DOUBLE)) / 2.0 AS mid,
               CAST(t.model_p AS DOUBLE) AS model_p, r.result
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) t
        JOIN settled r USING (ticker)
        WHERE t.pregame AND t.ask_valid AND t.minutes_to_tip > 0
          AND t.side IN ('yes','no') AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND t.game_start_utc IS NOT NULL
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= 0.05
          AND strftime(CAST(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE), '%m-%d') NOT IN ('11-28','11-29')
    """)
    coverage_row = con.execute("""
        SELECT count(*) AS quote_rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT ticker || '|' || side) AS legs,
               count(DISTINCT slate_date) AS et_dates,
               min(CAST(slate_date AS VARCHAR)) AS date_min,
               max(CAST(slate_date AS VARCHAR)) AS date_max,
               count(DISTINCT gid) AS games,
               count(DISTINCT series) AS series_count
        FROM f3
    """).fetchdf().iloc[0].to_dict()
    coverage = {
        "quote_rows": int(coverage_row["quote_rows"]),
        "tickers": int(coverage_row["tickers"]),
        "legs": int(coverage_row["legs"]),
        "et_dates": int(coverage_row["et_dates"]),
        "date_min": str(coverage_row["date_min"]),
        "date_max": str(coverage_row["date_max"]),
        "games": int(coverage_row["games"]),
        "series_count": int(coverage_row["series_count"]),
    }

    # One quote per NBA prop side nearest T-90 within a non-overlapping window.
    # Future minimum ask is strictly after this snapshot and strictly pre-tip.
    sample = con.execute("""
        WITH nba AS (
            SELECT *,
                   LAG(mid, 1) OVER w AS mid_1,
                   LAG(mid, 2) OVER w AS mid_2,
                   LAG(mid, 3) OVER w AS mid_3,
                   MIN(ask) OVER (PARTITION BY ticker, side ORDER BY ts, snapshot_id
                                  ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask
            FROM f3
            WHERE series IN ('KXNBA3PT','KXNBAAST','KXNBAPTS','KXNBAREB')
            WINDOW w AS (PARTITION BY ticker, side ORDER BY ts, snapshot_id)
        ), ranked AS (
            SELECT *, row_number() OVER (
                PARTITION BY ticker, side
                ORDER BY abs(minutes_to_tip - 90.0), ts, snapshot_id
            ) AS rn
            FROM nba
            WHERE minutes_to_tip > 75 AND minutes_to_tip <= 135
              AND future_min_ask IS NOT NULL
        )
        SELECT ticker, side, series, sport, CAST(gid AS VARCHAR) AS gid,
               coalesce(player, '') AS player, CAST(slate_date AS VARCHAR) AS slate_date,
               minutes_to_tip, bid, ask, mid, model_p, result, future_min_ask,
               mid_1, mid_2, mid_3
        FROM ranked WHERE rn=1
    """).fetchdf()
    con.close()
    return coverage, sample, [str(p.name) for p in sorted((ROOT / "research/model_continuous/quote_time_log/log").glob("*.parquet"))]


def add_fill_panel(sample: pd.DataFrame, played: set[tuple[str, str]]) -> pd.DataFrame:
    if sample.empty:
        return sample
    d = sample.copy()
    d["slate_date"] = d["slate_date"].astype(str)
    d["player_norm"] = d["player"].map(norm_name)
    d = d[d.apply(lambda r: (r["slate_date"], r["player_norm"]) in played, axis=1)].copy()
    d["outcome"] = (d["result"] == d["side"]).astype(int)
    d["ask_crosses_bid_pretip"] = (d["future_min_ask"].astype(float) <= d["bid"].astype(float) + 1e-9)
    d["limit_bid1c"] = np.minimum(d["bid"].astype(float) + 0.01, d["ask"].astype(float) - 0.01)
    d["fill_bid1c"] = d["future_min_ask"].astype(float) <= d["limit_bid1c"] + 1e-9
    changes = np.column_stack([
        d["mid"].to_numpy(float) - d["mid_1"].to_numpy(float),
        d["mid_1"].to_numpy(float) - d["mid_2"].to_numpy(float),
        d["mid_2"].to_numpy(float) - d["mid_3"].to_numpy(float),
    ])
    volatility = np.full(len(changes), np.nan, dtype=float)
    for row_ix, changes_row in enumerate(changes):
        observed = changes_row[np.isfinite(changes_row)]
        if len(observed) >= 2:
            volatility[row_ix] = float(np.std(observed, ddof=1))
    d["quote_vol3_prior"] = volatility
    d["p_model"] = pd.to_numeric(d["model_p"], errors="coerce").clip(1e-4, 1 - 1e-4)
    d["p_market"] = pd.to_numeric(d["mid"], errors="coerce").clip(1e-4, 1 - 1e-4)
    d = d[np.isfinite(d["p_model"]) & np.isfinite(d["p_market"])].copy()
    return d.reset_index(drop=True)


def evaluate_f3(d: pd.DataFrame) -> dict:
    if d.empty:
        return {"n": 0, "status": "NO_ELIGIBLE_ROWS"}
    y = d["outcome"].to_numpy(float)
    pm = d["p_model"].to_numpy(float)
    mid = d["p_market"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    fee = MFS.taker_fee_ceil(ask)
    cost = ask + fee
    pnl = y - cost
    brier_model = (pm - y) ** 2
    brier_mid = (mid - y) ** 2
    ask_clip = np.clip(ask, 1e-6, 1 - 1e-6)
    pm_clip = np.clip(pm, 1e-6, 1 - 1e-6)
    mid_clip = np.clip(mid, 1e-6, 1 - 1e-6)
    ll_model = -(y * np.log(pm_clip) + (1 - y) * np.log(1 - pm_clip))
    ll_mid = -(y * np.log(mid_clip) + (1 - y) * np.log(1 - mid_clip))
    ll_ask = -(y * np.log(ask_clip) + (1 - y) * np.log(1 - ask_clip))
    db = brier_model - brier_mid
    dll = ll_model - ll_mid
    gid = d["gid"].astype(str).to_numpy()
    dates = d["slate_date"].astype(str).to_numpy()
    brier_gid, p_brier_gid = bootstrap_mean(db, gid, SEED + 11)
    brier_date, p_brier_date = bootstrap_mean(db, dates, SEED + 13)
    ll_gid, p_ll_gid = bootstrap_mean(dll, gid, SEED + 17)
    ll_date, p_ll_date = bootstrap_mean(dll, dates, SEED + 19)
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
    roi_gid, p_roi_gid = bootstrap_ratio(pnl, cost, gid, SEED + 23)
    roi_date, p_roi_date = bootstrap_ratio(pnl, cost, dates, SEED + 29)
    tests_p = [p for p in (p_brier_gid, p_ll_gid, p_roi_gid) if p is not None]
    bh, holm = bh_holm(tests_p) if tests_p else ([], [])
    return {
        "n": int(len(d)),
        "dates": int(d["slate_date"].nunique()),
        "date_min": str(d["slate_date"].min()),
        "date_max": str(d["slate_date"].max()),
        "games": int(d["gid"].nunique()),
        "brier_logged_model": float(brier_model.mean()),
        "brier_kalshi_mid": float(brier_mid.mean()),
        "brier_real_ask": float(((ask - y) ** 2).mean()),
        "delta_brier_model_minus_mid": float(db.mean()),
        "delta_brier_ci_gid": brier_gid,
        "delta_brier_ci_date": brier_date,
        "p_brier_gid": p_brier_gid,
        "logloss_logged_model": float(ll_model.mean()),
        "logloss_kalshi_mid": float(ll_mid.mean()),
        "logloss_real_ask": float(ll_ask.mean()),
        "delta_logloss_model_minus_mid": float(dll.mean()),
        "delta_logloss_ci_gid": ll_gid,
        "delta_logloss_ci_date": ll_date,
        "p_logloss_gid": p_ll_gid,
        "taker_fee_schedule": "ceil(7*p*(1-p))/100",
        "taker_one_contract_stake_total": float(cost.sum()),
        "taker_one_contract_profit": float(pnl.sum()),
        "taker_roi": roi,
        "taker_roi_ci_gid": roi_gid,
        "taker_roi_ci_date": roi_date,
        "p_taker_roi_gt0_gid": p_roi_gid,
        "bh_q_for_reported_tests": bh,
        "holm_q_for_reported_tests": holm,
        "logged_model_provenance": "model_p copied from historical quote_time_log; FBQ-757 did not fit or update a live model",
    }


def maker_diagnostic() -> dict:
    if not SHADOW.exists():
        return {"available": False, "diagnostic_only": True, "reason": "shadow_sim.parquet missing"}
    sh = MFS.standardize_shadow_cache(str(SHADOW))
    cells: dict[str, dict] = {}
    for limit_col, fill_col in (("L_bid", "fill_bid"), ("L_1c", "fill_1c")):
        fills = sh[fill_col].to_numpy(bool)
        y = sh["hit"].to_numpy(int)
        cond_y = float(y[fills].mean()) if fills.any() else None
        base_y = float(y.mean()) if len(y) else None
        strict = (sh["future_min_ask"].to_numpy(float) <= sh["bid"].to_numpy(float) + 1e-9)
        strict_y = float(y[strict].mean()) if strict.any() else None
        st = MFS.cell_stats(sh, limit_col, fill_col, B=BOOTSTRAPS, seed=SEED, rate=0.0175)
        pt = st["point"] if st else {}
        cells[limit_col] = {
            "n_quotes": int(len(sh)),
            "n_filled": int(fills.sum()),
            "n_ask_crosses_bid_pretip": int(strict.sum()),
            "ey_given_fill": cond_y,
            "ey_given_ask_crosses_bid_pretip": strict_y,
            "ey_all_quotes": base_y,
            "adverse_vs_all": (cond_y - base_y) if cond_y is not None and base_y is not None else None,
            "fill_rate": pt.get("fill_rate"),
            "roi_fill_ceil_diagnostic_only": pt.get("roi_fill_ceil"),
            "roi_fill_ci_gid_diagnostic_only": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
            "roi_fill_ci_date_diagnostic_only": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
        }
    return {
        "available": True,
        "input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        "rows": int(len(sh)),
        "et_dates": int(sh["slate_date"].nunique()),
        "date_min": str(sh["slate_date"].min()),
        "date_max": str(sh["slate_date"].max()),
        "diagnostic_only": True,
        "maker_roi_claim_allowed": False,
        "reason": "Cached shadow simulation is diagnostic only; raw maker quote database was reported offloaded, so this study makes no maker-ROI claim.",
        "fill_rule": "strict future_min_ask <= passive limit, with ask_crosses_bid_pretip = future_min_ask <= bid",
        "fee_schedule": "ceil(1.75*p*(1-p))/100",
        "cells": cells,
    }


def clean(value: object) -> object:
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    return value


def make_report(metrics: dict) -> str:
    cov = metrics["f3_coverage"]
    f3 = metrics["f3_t90_nba"]
    maker = metrics["maker_diagnostic"]
    reasons = metrics["inconclusive_reasons"]
    lines = [
        "# FBQ-757 — Fill-conditional maker versus taker routing",
        "",
        f"**Verdict: {metrics['verdict']}** — no router EDGE or deployment claim is made.",
        "",
        "Research only. No trades, order/RFQ calls, live wiring, or SQLite access. All new artifacts are in `research/freebuff_runs/`.",
        "",
        "## Scope and fixed-split status",
        "",
        "The required router target is a prior-trained choice among maker, taker, or abstain, assessed on strict seasonal F1/F2 folds and a frozen prior-season F3 check. The local quote-time snapshots are Dec-2026 only: there are no comparable 2023-24/2024-25/2025-26 quote/fill labels with which to train and evaluate those routing choices. F1/F2 historical closing-price rows cannot reconstruct sibling quote moves, maker fills, or time-to-tip limits.",
        "",
        f"- Quote-time archive: {metrics['quote_log_files']} parquet snapshots; filename range `{metrics['quote_log_filename_min']}` to `{metrics['quote_log_filename_max']}`.",
        f"- Joined F3 panel: {cov['quote_rows']:,} valid pregame quote rows, {cov['legs']:,} ticker-side legs, {cov['games']:,} games, {cov['et_dates']} America/New_York slate dates ({cov['date_min']}–{cov['date_max']}). Coverage gate (15+ dates and 23k+ legs): **{metrics['f3_coverage_gate']}**.",
        "- F1/F2 route folds: **not estimable**; there is no archived seasonal quote trajectory/fill panel. No Nov 28–29 fitting and no F3-date fitting was used.",
        "",
        "## F3 T-90 NBA execution check",
        "",
        "One nearest pregame quote per settled NBA player-prop ticker-side in (75, 135] minutes to tip; dates are ET-converted from `game_start_utc`; DNPs are excluded by joining box-score participants on ET date and normalized player name. Market baselines are real Kalshi mid and ask, not translated zero-vig prices. `model_p` is the recorded quote-log forecast and was not fitted by FBQ-757.",
        "",
        f"- Evaluation rows: {f3.get('n', 0):,}; dates={f3.get('dates', 0)} ({f3.get('date_min')}–{f3.get('date_max')}), games={f3.get('games', 0)}.",
        f"- Brier: logged model={fmt(f3.get('brier_logged_model'))}, Kalshi mid={fmt(f3.get('brier_kalshi_mid'))}, real ask={fmt(f3.get('brier_real_ask'))}; model-minus-mid={fmt(f3.get('delta_brier_model_minus_mid'))}, game CI={fmt_ci(f3.get('delta_brier_ci_gid'))}, date CI={fmt_ci(f3.get('delta_brier_ci_date'))}.",
        f"- Log loss: logged model={fmt(f3.get('logloss_logged_model'))}, Kalshi mid={fmt(f3.get('logloss_kalshi_mid'))}, real ask={fmt(f3.get('logloss_real_ask'))}; model-minus-mid={fmt(f3.get('delta_logloss_model_minus_mid'))}, game CI={fmt_ci(f3.get('delta_logloss_ci_gid'))}, date CI={fmt_ci(f3.get('delta_logloss_ci_date'))}.",
        f"- Always-taker reference at actual asks with exact ceil fee: contracts={f3.get('n', 0):,}, total cost=${fmt(f3.get('taker_one_contract_stake_total'))}, P/L=${fmt(f3.get('taker_one_contract_profit'))}, ROI={fmt_pct(f3.get('taker_roi'))}, game CI={fmt_ci_pct(f3.get('taker_roi_ci_gid'))}, date CI={fmt_ci_pct(f3.get('taker_roi_ci_date'))}. This is a market execution reference, not a selected-router result.",
        "",
        "## F1/F2 parent benchmark context (not rerun as router folds)",
        "",
        "The parent reports provide real-vig `B1_market_close` model checks, but they do not have time-series quote/fill labels to form a maker/taker router target. Values below are quoted from FBQ-714 and are context only; FBQ-757 does not relabel them as new route results.",
        "",
        "| Parent fold | Δ Brier model−B1 | game CI | date CI | Δ log loss | taker ROI all | model-gated ROI (n) |",
        "|---|---:|---|---|---:|---:|---:|",
        "| F1: 2023-24 → 2024-25 | +0.00001 | [-0.0000232, 0.0000482] | [-0.0000277, 0.0000513] | +0.00002 | -9.30% | -8.61% (62) |",
        "| F2: prior seasons → 2025-26 | -0.00002 | [-0.0000565, 0.0000137] | [-0.0000549, 0.0000099] | -0.00010 | -9.27% | +2.79% (3) |",
        "",
        "## Maker adverse-selection diagnostic (not a maker ROI claim)",
        "",
    ]
    if maker.get("available"):
        lines += [
            f"`maker_fill_simulator.py` ran against `{maker['input']}` with strict future-min-ask crossing. Cache: {maker['rows']:,} rows / {maker['et_dates']} ET dates ({maker['date_min']}–{maker['date_max']}); below the 15-date promotion floor. Cached metrics are diagnostic only; no maker-priced ROI/EDGE claim is made.",
            "",
            "| Passive limit | quotes | strict fills (min ask ≤ L) | E[y | fill at L] | E[y | all] | fill−all delta | fill rate |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for key, label in (("L_bid", "bid"), ("L_1c", "passive bid + 1¢")):
            cell = maker["cells"][key]
            lines.append(
                f"| {label} | {cell['n_quotes']:,} | {cell['n_filled']:,} | {fmt(cell['ey_given_fill'])} | {fmt(cell['ey_all_quotes'])} | {fmt(cell['adverse_vs_all'])} | {fmt(cell['fill_rate'])} |"
            )
        bid_cell = maker["cells"]["L_bid"]
        lines += [
            "",
            f"At the strict ask-crosses-bid condition specifically (`future_min_ask <= bid`), E[y|fill]={fmt(bid_cell['ey_given_ask_crosses_bid_pretip'])} across {bid_cell['n_ask_crosses_bid_pretip']:,} fills; the bid+1¢ arm separately uses `future_min_ask <= passive L_1c`.",
        ]
    else:
        lines += ["Cached `shadow_sim.parquet` was unavailable; maker conclusions are not estimable."]
    lines += [
        "",
        "## Candidate-variable discovery and counterargument",
        "",
        "Two mechanism-relevant candidates identified for a future properly trained comparison are (1) prior own-market three-update price volatility and (2) prior sibling-market quote stability / one-sided move. They were not selected or evaluated as router features because the fixed prior-season maker-fill labels needed for F1/F2 and frozen F3 training are absent locally. The available November 2026 PBP/box snapshots cannot supply season-complete historical predecision features for those folds.",
        "",
        "Strongest counterargument: the parent FBQ-714 report found early-window adverse-selection reduction in some cells but negative fill-conditional maker returns; its shadow cache had only 10 dates. FBQ-729 found no strategy passing all F1/F2/F3 confirmations and no model-selection ROI pass. These findings argue against assuming the proposed route is profitable, but they do not substitute for an FBQ-757 router test.",
        "",
        "## Verdict and limitations",
        "",
        "**INCONCLUSIVE.** F3 quote/results coverage is sufficient for an execution check, but no strict seasonal maker-versus-taker router can be trained/evaluated without historical quote/fill labels for F1/F2 and a frozen prior-season F3 router fit. No maker ROI claim is made from the cached diagnostic. No taker EDGE claim is made from the logged-model baseline. The required candidate-variable WF tests and the policy-vs-parent/market route comparison therefore remain unestimable.",
        "",
        "## Artifacts",
        "",
        f"- Script: `{SCRIPT.name}`",
        f"- Metrics: `{METRICS.name}`",
        f"- OOS execution-check rows: `{PREDS.name}` (columns `p_model,p_market,outcome,date,gid`; F3 logged-model snapshot only).",
        "- Five-line verified summary appended to `MASTER_FINDINGS.md`.",
        "",
        "### Guardrails",
        "",
        "- `translated_main_fair` was not read; F3 prices are actual Kalshi bid/ask/mid. No synthetic-ask ROI.",
        "- UTC game starts were converted to America/New_York `slate_date` before coverage and box-score joins; Nov 28–29 excluded; DNPs excluded from NBA execution rows.",
        "- Maker fill simulator used strict `future_min_ask <= limit`; cached maker results are diagnostic only, never promotion evidence.",
        "- No SQLite databases opened; no secrets/environment variables read; no database, live process, model, recorder, or trading API modified or called.",
        "",
    ]
    return "\n".join(lines)


def fmt(value: object) -> str:
    return "n/a" if not finite(value) else f"{float(value):.5f}"


def fmt_ci(value: object) -> str:
    if not isinstance(value, (list, tuple)) or len(value) != 2 or not all(finite(v) for v in value):
        return "n/a"
    return f"[{float(value[0]):.5f}, {float(value[1]):.5f}]"


def fmt_pct(value: object) -> str:
    return "n/a" if not finite(value) else f"{100 * float(value):.2f}%"


def fmt_ci_pct(value: object) -> str:
    if not isinstance(value, (list, tuple)) or len(value) != 2 or not all(finite(v) for v in value):
        return "n/a"
    return f"[{100 * float(value[0]):.2f}%, {100 * float(value[1]):.2f}%]"


def append_master(metrics: dict) -> None:
    cov = metrics["f3_coverage"]
    diag = metrics["maker_diagnostic"]
    f3 = metrics["f3_t90_nba"]
    summary = [
        "",
        "## FBQ-757 verified summary (2026-12-26)",
        f"1. **Verdict: INCONCLUSIVE**; seasonal maker/taker/abstain routing cannot be trained on the required F1/F2 and frozen-prior-season F3 folds because historical quote/fill labels are absent.",
        f"2. **F3 coverage:** {cov['legs']:,} settled ticker-side legs over {cov['et_dates']} ET dates ({cov['date_min']}–{cov['date_max']}); 15-date / 23k-leg gate={metrics['f3_coverage_gate']}.",
        f"3. **NBA T-90 execution check:** n={f3.get('n', 0):,}; logged-model Brier={fmt(f3.get('brier_logged_model'))}, Kalshi-mid Brier={fmt(f3.get('brier_kalshi_mid'))}; real-ask taker reference ROI={fmt_pct(f3.get('taker_roi'))} with exact ceil fees, not a router claim.",
        f"4. **Maker diagnostic:** cached shadow_sim rows={diag.get('rows', 0):,}, ET dates={diag.get('et_dates', 0)}; strict fill-conditional adverse-selection simulation ran, but cached results are diagnostic only and maker-ROI claim allowed=False.",
        f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv`; no synthetic ask, no SQLite access, no F1/F2 route claim, and no git commit/push.",
        "",
    ]
    with MASTER.open("a") as fh:
        fh.write("\n".join(summary))


def main() -> None:
    preflight()
    results, scalar_excluded = load_settled_results()
    coverage, raw_sample, quote_files = build_f3(results)
    played = load_nba_played()
    preds = add_fill_panel(raw_sample, played)
    f3_eval = evaluate_f3(preds)
    maker = maker_diagnostic()

    names = [name for name in quote_files if name.startswith("snap_")]
    name_dates = [name[5:13] for name in names if len(name) >= 13]
    coverage_gate = bool(coverage["et_dates"] >= 15 and coverage["legs"] >= 23000)
    metrics = {
        "task": "FBQ-757",
        "verdict": "INCONCLUSIVE",
        "edge": False,
        "deployable_fix": False,
        "quote_log_files": len(quote_files),
        "quote_log_filename_min": min(names) if names else None,
        "quote_log_filename_max": max(names) if names else None,
        "f3_coverage": coverage,
        "f3_coverage_gate": coverage_gate,
        "nba_box_played_keys": len(played),
        "scalar_or_nonbinary_tickers_excluded": len(scalar_excluded),
        "f3_t90_nba": f3_eval,
        "maker_diagnostic": maker,
        "historical_folds": {
            "F1": {"status": "NOT_ESTIMABLE_FOR_ROUTING", "reason": "No 2023-24 to 2024-25 quote-time/fill training and test panel."},
            "F2": {"status": "NOT_ESTIMABLE_FOR_ROUTING", "reason": "No 2023-24/2024-25 to 2025-26 quote-time/fill training and test panel."},
            "F3": {"status": "EXECUTION_CHECK_ONLY", "reason": "No frozen prior-season maker/taker router fit; no training on F3 dates."},
        },
        "candidate_features": [
            {"name": "prior_own_quote_volatility_3_updates", "definition": "sample SD of the previous up-to-three own-mid changes before decision", "status": "identified_not_WF_tested", "reason": "Prior-season maker-fill outcome labels absent."},
            {"name": "prior_sibling_quote_stability", "definition": "lagged same-game sibling-market one-sided movement / stability before decision", "status": "identified_not_WF_tested", "reason": "Prior-season quote trajectories and maker-fill labels absent."},
        ],
        "parent_counterarguments": {
            "FBQ-714": "Early-window adverse-selection reductions did not yield positive fill-conditional maker ROI; cached shadow_sim had 10 ET dates and was diagnostic only.",
            "FBQ-729": "No strategy passed all F1/F2/F3 confirmations; model-selection ROI pass count was zero.",
        },
        "reported_prior_benchmarks_not_rerun": {
            "source": "FBQ-714 parent report; real-vig B1_market_close context only",
            "F1": {"delta_brier_model_minus_B1": 0.00001, "delta_brier_ci_gid": [-0.0000231808, 0.0000481912], "delta_brier_ci_date": [-0.0000276525, 0.0000512851], "delta_logloss_model_minus_B1": 0.00002, "all_taker_roi": -0.0930, "model_gated_roi": -0.0861239163, "model_gated_n": 62},
            "F2": {"delta_brier_model_minus_B1": -0.00002, "delta_brier_ci_gid": [-0.0000565182, 0.0000137328], "delta_brier_ci_date": [-0.0000549130, 0.0000099124], "delta_logloss_model_minus_B1": -0.00010, "all_taker_roi": -0.0927, "model_gated_roi": 0.0279230094, "model_gated_n": 3},
            "interpretation": "Historical baseline context is not an FBQ-757 router evaluation; F1/F2 maker/taker quote/fill targets were not archived locally."
        },
        "inconclusive_reasons": [
            "No F1/F2 historical quote-time trajectories or maker fill outcomes for strict seasonal routing evaluation.",
            "No frozen prior-season router-fit artifact for F3; F3 dates were not used for training.",
            "The available cached maker simulation is diagnostic-only under the maker-ROI gate.",
            "The two candidate variables could not be tested under the required prior-trained walk-forward design.",
        ],
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "f3_prices": "real Kalshi bid/ask/mid only",
            "slate_date": "UTC game_start_utc converted to America/New_York",
            "november_28_29_excluded": True,
            "dnp_excluded_from_nba_execution_rows": True,
            "maker_fill_rule": "strict future_min_ask <= passive limit; bid and passive bid+1c",
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "trading_api_called": False,
        },
    }
    metrics = clean(metrics)

    if preds.empty:
        PREDS.write_text("p_model,p_market,outcome,date,gid\n")
    else:
        export = preds[["p_model", "p_market", "outcome", "slate_date", "gid"]].copy()
        export.columns = ["p_model", "p_market", "outcome", "date", "gid"]
        export.to_csv(PREDS, index=False, quoting=csv.QUOTE_MINIMAL, float_format="%.6f")
    METRICS.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")
    REPORT.write_text(make_report(metrics))
    append_master(metrics)
    print(json.dumps({
        "verdict": metrics["verdict"],
        "f3_coverage": coverage,
        "f3_t90_nba": {k: f3_eval.get(k) for k in ("n", "dates", "brier_logged_model", "brier_kalshi_mid", "taker_roi", "taker_roi_ci_gid", "taker_roi_ci_date")},
        "maker_diagnostic": {"rows": maker.get("rows"), "et_dates": maker.get("et_dates"), "maker_roi_claim_allowed": maker.get("maker_roi_claim_allowed")},
        "artifacts": [str(REPORT.relative_to(ROOT)), str(METRICS.relative_to(ROOT)), str(PREDS.relative_to(ROOT))],
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
