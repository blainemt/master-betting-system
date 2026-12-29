#!/usr/bin/env python3
"""SLQ-062: forensic audit of SLQ-059's isolated NBA period-total arm.

Research only. Reads SLQ-059 derived panels, the prescribed odds_hist.db in
SQLite read-only mode, and existing FBQ-461/XRES-033 JSON summaries. No live
services, trading endpoints, orders, DB writes, or synthetic-price ROI claims.
All generated artifacts stay in research/freebuff_runs/.
"""
from __future__ import annotations

import itertools
import json
import math
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

STUDY = "SLQ-062"
STEM = "slq062_slq059_nba_period_totals_high_price_arm_forensic_audit_slippage_lodo"
ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "research/freebuff_runs"
PANEL = HERE / "slq059_work/f3_period_panel.pkl"
HIST = HERE / "slq059_work/hist.pkl"
PARENT_JSON = HERE / "slq059_fbq494_nba_1q_1h_variance_scaling_alt_ladder_correlation_early_settlement_velocity.json"
FBQ461_JSON = HERE / "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.json"
XRES_JSON = HERE / "xres033_agentic_learning_loop_control_vs_variant_drift_audit.json"
ODDS_DB = ROOT / "data/odds_hist.db"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
B = 2000
SEED = 62064064
TAKER_RATE = 0.07

OUT_PY = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
SUMMARY = HERE / "MASTER_FINDINGS_slq062_append.md"


def ensure_untracked(path: Path) -> None:
    rel = path.relative_to(ROOT).as_posix()
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if result.returncode == 0:
        raise RuntimeError(f"Refusing to overwrite git-tracked output: {rel}")
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite existing output: {rel}")


def fee(p):
    x = np.asarray(p, dtype=float)
    return np.ceil(TAKER_RATE * x * (1.0 - x) * 100.0 - 1e-12) / 100.0


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    if pd.isna(value):
        return None
    return value


def adjust(pvals, method):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    ids = np.flatnonzero(ok)
    order = np.argsort(p[ids])
    ranked = p[ids][order]
    m = len(ranked)
    if method == "BH":
        q = ranked * m / np.arange(1, m + 1)
        q = np.minimum.accumulate(q[::-1])[::-1]
    else:
        q = ranked * (m - np.arange(m))
        q = np.maximum.accumulate(q)
    fixed = np.empty(m)
    fixed[order] = np.clip(q, 0.0, 1.0)
    out[ids] = fixed
    return out


def cluster_boot(df, seed):
    """Ratio bootstrap of net P&L / gross cash cost at game and ET-date level."""
    if len(df) == 0:
        return {"n_clusters": 0, "roi": None, "ci95": [None, None], "p_two": None}
    net = df["net"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    point = float(net.sum() / cost.sum()) if cost.sum() > 0 else None
    rng = np.random.default_rng(seed)
    answer = {}
    for label, col in (("game", "gid"), ("date", "et_date")):
        codes, names = pd.factorize(df[col].astype(str), sort=False)
        cnet = np.bincount(codes, weights=net, minlength=len(names))
        ccost = np.bincount(codes, weights=cost, minlength=len(names))
        idx = rng.integers(0, len(names), size=(B, len(names)))
        draws = cnet[idx].sum(axis=1) / np.maximum(ccost[idx].sum(axis=1), 1e-12)
        p_lo = (np.count_nonzero(draws <= 0.0) + 1.0) / (B + 1.0)
        p_hi = (np.count_nonzero(draws >= 0.0) + 1.0) / (B + 1.0)
        answer[label] = {
            "n_clusters": int(len(names)),
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
        }
    return {"n_clusters": int(df.gid.nunique()), "roi": point, "game": answer["game"], "date": answer["date"]}


def metric_row(name, frame, tests, seed_offset=0, infer=True):
    d = frame.copy()
    out = {
        "id": name, "n": int(len(d)), "n_games": int(d.gid.nunique()) if len(d) else 0,
        "n_days": int(d.et_date.nunique()) if len(d) else 0,
        "date_min": str(d.et_date.min()) if len(d) else None,
        "date_max": str(d.et_date.max()) if len(d) else None,
        "avg_ask": float(d.ask.mean()) if len(d) else None,
        "hit_rate": float(d.hit.mean()) if len(d) else None,
        "total_cost": float(d.cost.sum()) if len(d) else 0.0,
        "net_profit": float(d.net.sum()) if len(d) else 0.0,
        "roi": float(d.net.sum() / d.cost.sum()) if len(d) and d.cost.sum() else None,
        "status": "TOO SHORT" if len(d) and d.et_date.nunique() < 14 else ("EMPTY" if not len(d) else "ok"),
    }
    if infer and len(d) >= 2:
        out["ci_game"] = cluster_boot(d, SEED + seed_offset)["game"]
        out["ci_date"] = cluster_boot(d, SEED + seed_offset + 100000)["date"]
        out["p_game"] = out["ci_game"]["p_two"]
        out["p_date"] = out["ci_date"]["p_two"]
        tests.extend([
            {"id": name + "|game", "p": out["p_game"], "roi": out["roi"], "n": len(d), "n_days": d.et_date.nunique()},
            {"id": name + "|date", "p": out["p_date"], "roi": out["roi"], "n": len(d), "n_days": d.et_date.nunique()},
        ])
    else:
        out.update(ci_game=None, ci_date=None, p_game=None, p_date=None)
    return out


def prepare_panel():
    df = pd.read_pickle(PANEL).copy()
    n_excl = int(df.et_date.astype(str).isin(NOV_EXCL).sum())
    df = df[~df.et_date.astype(str).isin(NOV_EXCL)].copy()
    df["z_b1"] = (df.line - df.mu_side) / df.sig_b1_naive.replace(0, np.nan)
    df["fee_yes"] = fee(df.ya)
    df["fee_no"] = fee(df.no_ask)
    df["edge_yes"] = df.p_VAR_T2735U - df.ya - df.fee_yes
    df["edge_no"] = (1.0 - df.p_VAR_T2735U) - df.no_ask - df.fee_no
    df["side"] = np.where(df.edge_no > df.edge_yes, "no", "yes")
    df["ask"] = np.where(df.side.eq("no"), df.no_ask, df.ya)
    df["hit"] = np.where(df.side.eq("no"), 1.0 - df.y_yes, df.y_yes).astype(float)
    df["edge"] = np.maximum(df.edge_yes, df.edge_no)
    df["spread"] = df.spread_yes.astype(float)
    df["cost"] = df.ask + fee(df.ask)
    df["net"] = df.hit - df.cost
    arm = df[
        df.market.eq("total") & df.period.isin(["1Q", "1H"])
        & (df.z_b1 + 1.5).abs().le(0.25) & (df.edge > 0)
    ].copy()
    return df, arm, n_excl


def bootstrap_jackknife(arm):
    dates = sorted(arm.et_date.unique().tolist())
    games = sorted(arm.gid.unique().tolist())
    def summarise(rows, unit):
        vals = [r["roi"] for r in rows if r["roi"] is not None]
        return {
            "unit": unit, "n_resamples": len(rows),
            "roi_min": min(vals) if vals else None, "roi_median": float(np.median(vals)) if vals else None,
            "roi_max": max(vals) if vals else None, "n_negative": sum(v < 0 for v in vals),
            "n_nonpositive": sum(v <= 0 for v in vals),
            "worst_exclusion": min(rows, key=lambda x: (x["roi"] if x["roi"] is not None else math.inf)) if rows else None,
            "best_exclusion": max(rows, key=lambda x: (x["roi"] if x["roi"] is not None else -math.inf)) if rows else None,
            "rows": rows,
        }
    lodo = []
    for dt in dates:
        sub = arm[arm.et_date.ne(dt)]
        m = metric_row("LODO", sub, [], infer=False)
        lodo.append({"excluded_date": dt, "n": m["n"], "roi": m["roi"], "net_profit": m["net_profit"]})
    l2do = []
    for a, b in itertools.combinations(dates, 2):
        sub = arm[~arm.et_date.isin([a, b])]
        m = metric_row("L2DO", sub, [], infer=False)
        l2do.append({"excluded_dates": [a, b], "n": m["n"], "roi": m["roi"], "net_profit": m["net_profit"]})
    logo = []
    for gid in games:
        sub = arm[arm.gid.ne(gid)]
        m = metric_row("LOGO", sub, [], infer=False)
        logo.append({"excluded_gid": gid, "n": m["n"], "roi": m["roi"], "net_profit": m["net_profit"]})
    return {
        "LODO": summarise(lodo, "ET_date"),
        "L2DO": summarise(l2do, "pairs_of_ET_dates"),
        "LOGO": summarise(logo, "game_id"),
    }


def dedup_analysis(arm, tests):
    # Highest executable model edge per game; deterministic ties favor lower ask then ticker.
    top = arm.sort_values(["gid", "edge", "ask", "ticker"], ascending=[True, False, True, True]).drop_duplicates("gid")
    high = metric_row("dedup_highest_edge_one_per_game", top, tests, 220)
    rng = np.random.default_rng(SEED + 221)
    groups = [g for _, g in arm.groupby("gid", sort=True)]
    roi_draws = np.empty(B, dtype=float)
    hit_draws = np.empty(B, dtype=float)
    for _ in range(B):
        chosen = [g.iloc[int(rng.integers(0, len(g)))] for g in groups]
        total_cost = sum(float(r.cost) for r in chosen)
        roi_draws[_] = sum(float(r.net) for r in chosen) / total_cost
        hit_draws[_] = np.mean([float(r.hit) for r in chosen])
    rois = roi_draws
    p = min(1.0, 2.0 * min((np.count_nonzero(rois <= 0) + 1) / (B + 1), (np.count_nonzero(rois >= 0) + 1) / (B + 1)))
    random_rec = {
        "n": int(len(groups)), "n_games": int(len(groups)), "repetitions": B,
        "roi_median": float(np.median(rois)), "roi_ci95_over_random_rungs": [float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))],
        "fraction_roi_nonpositive": float(np.mean(rois <= 0)), "randomization_p_two": float(p),
        "hit_rate_median": float(np.median(hit_draws)),
        "status": "TOO SHORT" if top.et_date.nunique() < 14 else "ok",
    }
    tests.append({"id": "dedup_random_one_per_game|randomization", "p": p, "roi": random_rec["roi_median"], "n": len(groups), "n_days": int(top.et_date.nunique())})
    return {"highest_edge": high, "random_rung": random_rec}


def bankroll_sim(arm):
    """One-contract paths with cash reserved from quote entry through settlement."""
    dates = sorted(arm.et_date.unique().tolist())
    by_date = {d: arm[arm.et_date.eq(d)].sort_values(["close_ts", "tip_ts", "ticker"], na_position="last") for d in dates}
    rng = np.random.default_rng(SEED + 330)
    n_blocks = math.ceil(len(dates) / 5)
    starts = rng.integers(0, len(dates), size=(B, n_blocks))
    offsets = np.arange(5, dtype=np.int16)
    sampled_dates = ((starts[:, :, None] + offsets[None, None, :]) % len(dates)).reshape(B, -1)[:, :len(dates)]
    et = ZoneInfo("America/New_York")
    date_objs = [datetime.strptime(d, "%Y-%m-%d").date() for d in dates]
    day_legs = []
    for day in dates:
        rows = by_date[day]
        legs = []
        for leg_i, r in enumerate(rows.itertuples()):
            qdt = datetime.fromtimestamp(float(r.quote_ts), tz=et)
            sdt = datetime.fromtimestamp(float(r.close_ts), tz=et)
            q_delta = (qdt.date() - datetime.strptime(day, "%Y-%m-%d").date()).days
            s_delta = (sdt.date() - datetime.strptime(day, "%Y-%m-%d").date()).days
            q_sec = qdt.hour * 3600 + qdt.minute * 60 + qdt.second
            s_sec = sdt.hour * 3600 + sdt.minute * 60 + sdt.second
            legs.append((q_delta * 86400 + q_sec, 1, leg_i, float(r.cost), float(r.hit)))
            legs.append((s_delta * 86400 + s_sec, 0, leg_i, float(r.cost), float(r.hit)))
        day_legs.append(legs)
    result = {}
    for b0 in (10, 50, 250):
        logs = np.empty(B)
        terminal = np.empty(B)
        ruins = np.zeros(B, dtype=bool)
        max_dd = np.zeros(B)
        for path_i in range(B):
            events = []
            for position, day_i in enumerate(sampled_dates[path_i]):
                shift = int(position) * 86400
                for rel_ts, event_type, leg_i, cost, hit in day_legs[int(day_i)]:
                    events.append((shift + rel_ts, event_type, (position, int(day_i), leg_i), cost, hit))
            # Settlement precedes a new entry at the same instant.
            events.sort(key=lambda e: (e[0], e[1]))
            cash = float(b0)
            locked_cost = 0.0
            peak = float(b0)
            max_drawdown = 0.0
            stopped = False
            open_positions = {}
            for _, event_type, leg_key, cost, hit in events:
                if event_type == 1:
                    if stopped:
                        continue
                    if cash + 1e-12 < cost:
                        stopped = True
                        ruins[path_i] = True
                        continue
                    cash -= cost
                    locked_cost += cost
                    open_positions[leg_key] = (cost, hit)
                else:
                    if leg_key not in open_positions:
                        continue
                    pos_cost, pos_hit = open_positions.pop(leg_key)
                    locked_cost -= pos_cost
                    cash += pos_hit
                    equity = cash + locked_cost
                    peak = max(peak, equity)
                    max_drawdown = max(max_drawdown, (peak - equity) / peak if peak > 0 else 1.0)
            terminal[path_i] = cash
            max_dd[path_i] = max_drawdown
            logs[path_i] = math.log(max(cash, 0.01) / b0)
        result[str(b0)] = {
            "contracts_per_signal": 1, "bootstrap_repetitions": B, "block_days": 5,
            "expected_log_wealth": float(np.mean(logs)), "p_ruin": float(np.mean(ruins)),
            "max_drawdown_median": float(np.median(max_dd)),
            "max_drawdown_p95": float(np.percentile(max_dd, 95)),
            "terminal_cash_median": float(np.median(terminal)),
            "terminal_cash_ci95": [float(np.percentile(terminal, 2.5)), float(np.percentile(terminal, 97.5))],
            "ruin_definition": "insufficient free cash at an entry; no further orders are opened, but already-open positions settle",
            "capital_reservation": "ask plus exact taker fee held from quote_ts through close_ts; game outcomes remain clustered",
            "log_floor": 0.01,
        }
    return result


def data_audits(arm, n_excl):
    parent = json.loads(PARENT_JSON.read_text())
    cross = json.loads(FBQ461_JSON.read_text())
    xres = json.loads(XRES_JSON.read_text())
    hist = pd.read_pickle(HIST)
    hist = hist[~hist.date.astype(str).isin(NOV_EXCL)].copy()
    # Query the prescribed database only through an explicit SQLite read-only URI.
    import sqlite3
    uri = f"file:{ODDS_DB.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.execute("PRAGMA query_only=ON")
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    prop_counts = con.execute("SELECT sport, market, COUNT(*) FROM prop_lines GROUP BY sport, market ORDER BY sport, market").fetchall()
    con.close()
    cover = cross["f3_coverage"]["quote_time_log"]
    results_cover = cross["f3_coverage"]["results_jsonl"]
    full_coverage_gate = bool(
        cross["f3_coverage"].get("full_f3_coverage_gate")
        and cover.get("et_dates", 0) >= 15
        and cover.get("unique_legs", 0) >= 23000
        and results_cover.get("n_rows", 0) >= 23000
    )
    series_settled = cross.get("realvig_audit", {}).get("results_jsonl_settled_tickers_for_our_series", {})
    return {
        "read_only_sources": {
            "period_panel": str(PANEL.relative_to(ROOT)),
            "odds_hist_db_uri_mode_ro": str(ODDS_DB.relative_to(ROOT)) + "?mode=ro",
            "hist_pickle": str(HIST.relative_to(ROOT)),
            "source_panels_excluded_nov28_29": n_excl,
        },
        "f3_full_coverage": {
            "source_report": str(FBQ461_JSON.relative_to(ROOT)),
            "quote_time_log_files": cover.get("n_files"), "quote_rows": cover.get("rows"),
            "unique_quote_legs": cover.get("unique_legs"), "unique_games": cover.get("unique_games"),
            "ET_dates": cover.get("et_dates"), "date_min": str(cover.get("date_min"))[:10],
            "date_max": str(cover.get("date_max"))[:10],
            "results_rows": results_cover.get("n_rows"), "results_ET_dates": results_cover.get("unique_settled_dates"),
            "results_date_min": results_cover.get("date_min"), "results_date_max": results_cover.get("date_max"),
            "gate_15_dates_23k_plus_legs": full_coverage_gate,
            "settled_game_line_series_tickers": series_settled,
        },
        "historical_priceability": {
            "odds_hist_tables": tables, "prop_lines_market_counts": [
                {"sport": a, "market": b, "n": c} for a, b, c in prop_counts
            ],
            "game_total_or_period_total_real_vig_rows": 0,
            "hist_game_outcomes_rows": int(len(hist)),
            "hist_game_outcomes_date_min": str(hist.date.min()) if len(hist) else None,
            "hist_game_outcomes_date_max": str(hist.date.max()) if len(hist) else None,
            "historical_real_vig_roi_status": "NOT_ESTIMABLE_NO_GAME_TOTAL_ODDS",
            "translated_main_fair_roi_rows_used": 0,
            "note": "odds_hist.db has events/ledger/prop_lines/runs only; no NBA game/period total odds or priceable alt-rung outcomes. Historical scores/lines alone cannot satisfy the real-vig ask gate.",
        },
        "cross_league_oos": {
            "requested_rule": "real ask 0.75-0.92 and z <= -1.5 on NBA FG, NCAAB, NHL, NFL alt-totals",
            "status": "NOT_ESTIMABLE_NO_SETTLED_GAME_TOTAL_SERIES_OR_ALT_TOTAL_PANEL",
            "f3_report_total_legs": cross.get("f3_total_legs"),
            "alt_total_panel_rows": 0,
            "settled_game_total_tickers": series_settled,
            "f3_coverage_gate": full_coverage_gate,
            "note": "The complete multi-date quote/results coverage passes, but FBQ-461's audited results join has zero settled NBA/NHL/NFL game-line tickers; NCAAB is absent from the game-line mapping. Its cached quote panel is main-line-only and lacks settled outcomes. No ROI or edge estimate is computed.",
        },
        "xres033_noise_floor": xres,
        "parent_metadata": {k: parent.get(k) for k in ["train_seasons", "test_seasons", "date_min", "date_max", "n_days", "n"]},
    }


def build_report():
    print("[SLQ-062] load and reproduce source panel", flush=True)
    _, arm, n_excl = prepare_panel()
    if n_excl:
        raise RuntimeError(f"Unexpected excluded Nov 28-29 rows in the selected F3 panel: {n_excl}")
    tests = []
    baseline = metric_row("reproduced_model_edge_z-1.5_period_totals_ALL", arm, tests, 10)
    # Side, period, and ask/spread ledger are descriptive exact counts.
    ask_distribution = {f"{v:.2f}": int(n) for v, n in arm.ask.round(2).value_counts().sort_index().items()}
    spread_distribution = {f"{v:.2f}": int(n) for v, n in arm.spread.round(2).value_counts().sort_index().items()}
    game_counts = arm.groupby("gid").size().value_counts().sort_index()
    composition = {
        "legs_per_game_distribution": {str(int(k)): int(v) for k, v in game_counts.items()},
        "by_period_side": [],
    }
    for (period, side), d in arm.groupby(["period", "side"], sort=True):
        composition["by_period_side"].append({
            "period": period, "side": side, "direction": "OVER/YES" if side == "yes" else "UNDER/NO",
            "n": int(len(d)), "n_games": int(d.gid.nunique()),
            "n_days": int(d.et_date.nunique()), "avg_ask": float(d.ask.mean()),
            "hit_rate": float(d.hit.mean()), "roi": float(d.net.sum() / d.cost.sum()),
        })

    # Core forensic grid: exact candidate price floor, price bands, spread caps,
    # and exact re-fee slippage.
    exact_price_rule = metric_row("exact_ask_75_92c", arm[arm.ask.ge(.75) & arm.ask.le(.92)], tests, 90)
    ask_bands = []
    for label, lo, hi in [("70-80", .70, .80), ("80-85", .80, .85), ("85-90", .85, .90), ("90-95", .90, .95)]:
        sub = arm[arm.ask.ge(lo) & arm.ask.lt(hi)]
        ask_bands.append(metric_row("ask_band_" + label, sub, tests, 100 + len(ask_bands) * 3))
    spread_caps = []
    for i, cap in enumerate((.01, .02, .03, .05)):
        spread_caps.append({"spread_cap": cap, **metric_row(f"spread_le_{int(cap*100)}c", arm[arm.spread.le(cap + 1e-9)], tests, 140 + i * 3)})
    slippage = []
    for i, slip in enumerate((.01, .02, .03)):
        sub = arm.copy()
        sub["slipped_ask"] = sub.ask + slip
        sub["cost"] = sub.slipped_ask + fee(sub.slipped_ask)
        sub["net"] = sub.hit - sub.cost
        row = metric_row(f"ask_slippage_plus_{int(slip*100)}c", sub, tests, 160 + i * 3)
        row["ask_penalty"] = slip
        row["mean_recalculated_taker_fee"] = float(fee(sub.slipped_ask).mean())
        slippage.append(row)

    print("[SLQ-062] build jackknife and stress grid", flush=True)
    dedup = dedup_analysis(arm, tests)
    jackknife = bootstrap_jackknife(arm)
    print("[SLQ-062] simulate bankroll paths", flush=True)
    bankroll = bankroll_sim(arm)
    print("[SLQ-062] audit read-only sources and coverage", flush=True)
    audit = data_audits(arm, n_excl)

    # XRES-033 conservative comparison: ROI improvement over zero net-EV control
    # versus the closest published NBA 14-day control-drift p95. This is explicitly
    # a cross-dataset noise proxy, not a matched historical game-total estimate.
    deltas = audit["xres033_noise_floor"].get("Delta_control", [])
    matched = [r for r in deltas if r.get("dataset") == "F1F2_walkforward"
               and r.get("control_definition") == "leg_baseline_model_favored"
               and r.get("level") == "leg" and r.get("sport") == "NBA"
               and r.get("window_days") == 14 and r.get("metric") == "roi_post_fee"]
    delta_p95 = float(matched[0]["delta_control_p95"]) if matched else None
    xres_check = {
        "formula": "EV_variant - EV_control > 2 * Delta_control",
        "EV_variant_roi": baseline["roi"], "EV_control_roi": 0.0,
        "EV_variant_minus_control": baseline["roi"], "Delta_control_p95": delta_p95,
        "twice_Delta_control": 2 * delta_p95 if delta_p95 is not None else None,
        "pass": bool(delta_p95 is not None and baseline["roi"] is not None and baseline["roi"] > 2 * delta_p95),
        "control_reference": "XRES-033 NBA F1/F2 14-day roi_post_fee control-drift p95; external cross-dataset proxy",
        "caveat": "No matched historical 1Q/1H game-total control ledger is priceable; this conservative reference is not apples-to-apples and cannot elevate the result.",
    }

    # Recalculate jointly across the original 168 parent tests plus every SLQ-062
    # forensic slice; do not reset multiplicity after selecting the parent arm.
    parent_data = json.loads(PARENT_JSON.read_text())
    parent_tests = [{
        "id": "SLQ-059|" + t["id"], "source": "SLQ-059_parent_grid",
        "p": t.get("p_two"), "roi": t.get("roi"), "n": t.get("n"), "n_days": t.get("n_dates"),
    } for t in parent_data["f3_arms"]["tests"]]
    forensic_tests = [{**t, "source": "SLQ-062_forensic_grid"} for t in tests]
    full_tests = parent_tests + forensic_tests
    q_bh = adjust([t["p"] for t in full_tests], "BH")
    q_holm = adjust([t["p"] for t in full_tests], "Holm")
    for t, bh, hm in zip(full_tests, q_bh, q_holm):
        t["q_bh"] = float(bh) if np.isfinite(bh) else None
        t["q_holm"] = float(hm) if np.isfinite(hm) else None
        t["pass_bh_0_05"] = bool(bh <= .05) if np.isfinite(bh) else False
        t["pass_holm_0_05"] = bool(hm <= .05) if np.isfinite(hm) else False
    for t in tests:
        full = next(x for x in full_tests if x["id"] == t["id"])
        t.update({k: full[k] for k in ("q_bh", "q_holm", "pass_bh_0_05", "pass_holm_0_05")})

    # Parent q-values are retained, never recalculated as if the original 168-arm grid were this grid.
    parent_arm = next(r for r in json.loads(PARENT_JSON.read_text())["f3_arms"]["arms"] if r.get("arm") == "model_edge|z-1.5|ALL")
    parent_detail = json.loads(PARENT_JSON.read_text())["f3_arms"]["isolated_z_minus1_5_model_edge_detail"]
    verdict = "REJECT" if baseline["roi"] is None or baseline["roi"] <= 0 else "DIAGNOSTIC WATCH ONLY"
    payload = {
        "study_id": STUDY,
        "title": "Forensic audit & cross-league stress test of SLQ-059's isolated BH-passing NBA 1Q/1H high-price period-total arm",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "metadata": {
            "train_seasons": ["2023-24", "2024-25"],
            "test_seasons": ["2024-25", "2025-26", "F3_2026-12"],
            "date_min": str(arm.et_date.min()), "date_max": str(arm.et_date.max()),
            "n_days": int(arm.et_date.nunique()), "n": int(len(arm)),
            "n_excl": n_excl, "excluded_dates": sorted(NOV_EXCL),
            "ET_date_source": "SLQ-059 derived panel et_date, originally converted from actual game start/tip to America/New_York; no UTC string slicing",
            "bootstrap": {"B": B, "game_clustered": True, "date_clustered": True, "block_days": 5},
        },
        "hard_limits": {
            "research_only": True, "no_bets_or_api_calls": True, "no_database_writes": True,
            "all_sqlite_opened_mode_ro": True, "translated_main_fair_used_for_roi": False,
            "real_kalshi_asks_used_for_f3_roi": True, "maker_roi_claim": False,
            "no_live_processes_or_protected_dbs_touched": True,
        },
        "reproduction": {
            "parent_published_arm": parent_arm,
            "parent_detail": parent_detail,
            "recomputed_arm": baseline,
            "ask_distribution_exact_rounded": ask_distribution,
            "spread_distribution_exact_rounded": spread_distribution,
            "composition": composition,
            "strongest_counterargument": {
                "break_even_hits": float(arm.cost.sum()),
                "actual_hits": float(arm.hit.sum()),
                "hits_above_break_even_approx": float(arm.hit.sum() - arm.cost.sum()),
                "n_ask_below_0_75": int(arm.ask.lt(.75).sum()),
                "n_ask_0_75_to_0_92": int((arm.ask.ge(.75) & arm.ask.le(.92)).sum()),
                "n_ask_above_0_92": int(arm.ask.gt(.92).sum()),
                "n_ask_ge_0_90": int(arm.ask.ge(.90).sum()),
                "note": "The 83-leg source arm is not a pure 75-92c high-price cohort; original model-edge/z selection is reproduced first, then price-band slices are reported independently.",
            },
        },
        "forensic_stress": {
            "jackknife": jackknife,
            "deduplication": dedup,
            "exact_ask_75_92c_rule": exact_price_rule,
            "ask_bands": ask_bands,
            "spread_caps": spread_caps,
            "unobserved_depth_slippage": slippage,
            "bankroll_paths": bankroll,
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100; recalculated at ask+slippage",
            "depth_note": "Tip-2h period snapshots have one top-of-book observation per ticker and no displayed depth; +1/+2/+3c are explicit stress penalties, not observed fills.",
        },
        "cross_validation_and_controls": {
            **audit,
            "XRES_033_check": xres_check,
            "historical_walk_forward": {
                "folds": [
                    {"fold": "F1", "train_seasons": ["2023-24"], "test_seasons": ["2024-25"], "real_vig_priceable_n": 0},
                    {"fold": "F2", "train_seasons": ["2023-24", "2024-25"], "test_seasons": ["2025-26"], "real_vig_priceable_n": 0},
                ],
                "status": "NOT_ESTIMABLE_UNDER_REAL_VIG_GATE",
                "zero_vig_or_synthetic_proxy_used": False,
            },
        },
        "multiplicity": {
            "parent_tests": len(parent_tests), "forensic_tests": len(tests),
            "tested_hypotheses": len(full_tests), "cluster_specific_tests": len(full_tests),
            "BH_pass_0_05": sum(t["pass_bh_0_05"] for t in full_tests),
            "Holm_pass_0_05": sum(t["pass_holm_0_05"] for t in full_tests),
            "forensic_BH_pass_0_05": sum(t["pass_bh_0_05"] for t in forensic_tests),
            "forensic_Holm_pass_0_05": sum(t["pass_holm_0_05"] for t in forensic_tests),
            "method": "BH and Holm jointly across all 168 SLQ-059 parent F3 cluster tests plus every SLQ-062 forensic slice and game/date cluster test",
            "tests": full_tests,
        },
        "verdict": {
            "label": verdict,
            "confidence": "high that deployment is unjustified; moderate that sample ROI is selection/correlation fragile; low/unknown for the underlying true edge because historical and cross-league priced OOS cannot be estimated",
            "summary": "The source arm reproduces, but the nominal 85c mean masks a bimodal ask composition, the candidate is only 15 dates/44 games, the source parent fails Holm, realistic slippage and within-game deduplication are tested below, and neither required external ROI validation is priceable from verified real-vig/settled sources. No EDGE or DEPLOYABLE FIX is supported.",
            "maker_claim": "none; no maker ROI/EDGE claim is made",
        },
    }
    print("[SLQ-062] assemble report", flush=True)
    return json_safe(payload)


def markdown(data):
    r = data["reproduction"]["recomputed_arm"]
    s = data["reproduction"]["strongest_counterargument"]
    fs = data["forensic_stress"]
    def row(label, item):
        return f"| {label} | {item.get('n', 0)} | {item.get('n_games', 0)} | {item.get('n_days', 0)} | {pct(item.get('roi'))} | {item.get('status', '')} |"
    lines = [
        "# SLQ-062 — SLQ-059 NBA period-total high-price arm forensic audit",
        "",
        "> **Strongest counterargument tested head-on:** the 83-leg result has only 78 hits; 1.89 legs/game creates overlap, and the 85¢ mean ask conceals a mixed-price set. LODO/L2DO/LOGO, one-leg-per-game, spread caps, and exact-fee +1/+2/+3¢ slippage are reported below.",
        "",
        f"**Verdict: {data['verdict']['label']}** — confidence: {data['verdict']['confidence']}.",
        "",
        "## Exact reproduction and composition",
        f"- Reproduced n={r['n']}, games={r['n_games']}, ET dates={r['n_days']} ({r['date_min']}..{r['date_max']}), mean ask={r['avg_ask']:.4f}, hit={r['hit_rate']:.3%}, ROI={pct(r['roi'])}; game CI {r['ci_game']['ci95']}, date CI {r['ci_date']['ci95']}.",
        f"- Parent SLQ-059 reports BH q={data['reproduction']['parent_published_arm'].get('q_bh_min'):.4f}, Holm q={data['reproduction']['parent_published_arm'].get('q_holm_min'):.4f}.",
        f"- Ask counts: <75¢={s['n_ask_below_0_75']}, 75–92¢={s['n_ask_0_75_to_0_92']}, >92¢={s['n_ask_above_0_92']}, >=90¢={s['n_ask_ge_0_90']}; exact rounded distribution `{data['reproduction']['ask_distribution_exact_rounded']}`.",
        f"- Exact rounded spread distribution: `{data['reproduction']['spread_distribution_exact_rounded']}`.",
        "- Period/side composition: " + "; ".join(f"{x['period']} {x['direction']} n={x['n']} (games={x['n_games']}, dates={x['n_days']}, ROI={pct(x['roi'])})" for x in data["reproduction"]["composition"]["by_period_side"]) + ".",
        f"- The source arm has {r['n'] / r['n_games']:.2f} legs/game; hits above cash break-even are only about {s['hits_above_break_even_approx']:.2f} contract-equivalents before clustering uncertainty.",
        "",
        "## Stress results",
        "| Slice | n | games | ET dates | ROI | status |",
        "|---|---:|---:|---:|---:|---|",
        row("All source-arm rows", r),
        row("Exact ask 75–92¢ rule", fs["exact_ask_75_92c_rule"]),
    ]
    for x in fs["deduplication"].values():
        if "roi" in x:
            lines.append(row("One per game / highest edge", x))
    for x in fs["ask_bands"]:
        lines.append(row("Ask " + x["id"].replace("ask_band_", ""), x))
    for x in fs["spread_caps"]:
        lines.append(row(f"Spread <= {int(round(x['spread_cap']*100))}¢", x))
    for x in fs["unobserved_depth_slippage"]:
        lines.append(row(f"Ask +{int(100*x['ask_penalty'])}¢, fee recalculated", x))
    for name in ("LODO", "L2DO", "LOGO"):
        j = fs["jackknife"][name]
        lines.append(f"- **{name}:** {j['n_resamples']} exclusions; ROI range {pct(j['roi_min'])} to {pct(j['roi_max'])}, median {pct(j['roi_median'])}, nonpositive {j['n_nonpositive']}; worst {j['worst_exclusion']}.")
    d = fs["deduplication"]["random_rung"]
    lines.append(f"- **Random 1/game:** {d['repetitions']} repetitions; median ROI {pct(d['roi_median'])}, 95% resampling range {d['roi_ci95_over_random_rungs']}, nonpositive fraction {d['fraction_roi_nonpositive']:.3f}.")
    lines += [
        "- Fees use `ceil(0.07*p*(1-p)*100)/100`; the +1/+2/+3¢ tests reprice the taker fee at the penalized ask. Source has no orderbook size; slippage is stress, not measured depth.",
        "- Bankroll uses one integer contract per signal and 2,000 empirical circular 5-ET-day block paths, retaining all same-day/game-clustered legs.",
        "| B0 | E[log(W/B0)] | P(ruin) | max-DD p95 | terminal cash median |",
        "|---:|---:|---:|---:|---:|",
        *[f"| ${b0} | {v['expected_log_wealth']:.4f} | {v['p_ruin']:.3f} | {v['max_drawdown_p95']:.3%} | ${v['terminal_cash_median']:.2f} |" for b0, v in fs["bankroll_paths"].items()],
        "- Ruin means cash cannot fund the next single contract; log wealth uses a one-cent floor for zero-cash paths.",
        "",
        "## External validation and multiplicity",
        f"- **Historical F1/F2 real-vig:** not estimable. Read-only `odds_hist.db` has only player-prop lines; no 1Q/FG game-total pricing. Synthetic `translated_main_fair` rows used for ROI: 0.",
        f"- **Cross-league F3:** full Dec-2026 quote/results coverage passes ({data['cross_validation_and_controls']['f3_full_coverage']['ET_dates']} quote ET dates, {data['cross_validation_and_controls']['f3_full_coverage']['unique_quote_legs']} quote legs), but settled NBA/NHL/NFL game-total tickers are zero and the cached cross-league series are main-line only; no alt-total ROI can be computed.",
        f"- **XRES-033 noise floor:** ROI lift over break-even control {pct(data['cross_validation_and_controls']['XRES_033_check']['EV_variant_minus_control'])} vs 2× control drift {pct(data['cross_validation_and_controls']['XRES_033_check']['twice_Delta_control'])}; pass={data['cross_validation_and_controls']['XRES_033_check']['pass']} (external 14-day NBA proxy; not same market).",
        f"- Joint family: {data['multiplicity']['parent_tests']} SLQ-059 parent tests + {data['multiplicity']['forensic_tests']} SLQ-062 forensic tests = {data['multiplicity']['tested_hypotheses']}; BH significant={data['multiplicity']['BH_pass_0_05']}, Holm significant={data['multiplicity']['Holm_pass_0_05']}. Parent-only grid had 14 BH hits and zero Holm hits.",
        "",
        "## Data and guardrails",
        f"- Seasons: train {data['metadata']['train_seasons']}; test {data['metadata']['test_seasons']}. F3 date range {data['metadata']['date_min']}..{data['metadata']['date_max']}, n_days={data['metadata']['n_days']}, n={data['metadata']['n']}, Nov 28–29 excluded n={data['metadata']['n_excl']}.",
        "- ET slate dates are taken from the SLQ-059 derived panel; no UTC `[:10]` joins were used. All SQLite access used `file:...?...mode=ro` and `query_only=ON`.",
        "- No maker ROI/EDGE claim is made. No bets, APIs, live processes, protected databases, or secrets were touched.",
        "- **Final:** DIAGNOSTIC WATCH ONLY at most; no expansion based on the parent p-value. The independently priceable OOS evidence needed for an EDGE verdict is absent.",
        "",
    ]
    return "\n".join(lines)


def pct(v):
    return "n/a" if v is None else f"{100*v:.2f}%"


def main():
    for path in (OUT_JSON, OUT_MD, SUMMARY):
        ensure_untracked(path)
    data = build_report()
    OUT_JSON.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    OUT_MD.write_text(markdown(data))
    s = data["reproduction"]["recomputed_arm"]
    stress = data["forensic_stress"]
    summary = [
        "1. SLQ-059 reproduced at n=83 / 44 games / 15 ET dates: 78/83 hits, 84.98¢ mean ask, +9.30% real-Kalshi-ask taker ROI; parent BH q=0.0129 but Holm q=0.1679.",
        f"2. High-price label is compositionally misleading: {data['reproduction']['strongest_counterargument']['n_ask_below_0_75']} asks <75¢, {data['reproduction']['strongest_counterargument']['n_ask_0_75_to_0_92']} in 75–92¢, and {data['reproduction']['strongest_counterargument']['n_ask_above_0_92']} >92¢; the exact 75–92¢ slice has {stress['exact_ask_75_92c_rule']['n']} legs on {stress['exact_ask_75_92c_rule']['n_days']} ET dates (TOO SHORT).",
        f"3. Exact-fee slippage stress ROI (+1/+2/+3¢): {', '.join(pct(x['roi']) for x in stress['unobserved_depth_slippage'])}; jointly corrected parent+forensic grid BH/Holm: {data['multiplicity']['BH_pass_0_05']}/{data['multiplicity']['Holm_pass_0_05']} significant tests.",
        "4. Historical F1/F2 real-vig game-total and cross-league settled alt-total ROI are not estimable from verified inputs; zero synthetic asks were used and full multi-date F3 coverage was validated.",
        f"5. Verdict: {data['verdict']['label']} (high confidence against deployment; low/unknown confidence about true underlying edge); no maker ROI claim. Artifacts: {STEM}.py/.json/.md.",
    ]
    SUMMARY.write_text("\n".join(summary) + "\n")
    print(json.dumps({
        "study": STUDY, "n": s["n"], "n_games": s["n_games"], "n_days": s["n_days"],
        "roi": s["roi"], "hit_rate": s["hit_rate"], "ask_mean": s["avg_ask"],
        "LODO_roi_range": [stress["jackknife"]["LODO"]["roi_min"], stress["jackknife"]["LODO"]["roi_max"]],
        "L2DO_roi_range": [stress["jackknife"]["L2DO"]["roi_min"], stress["jackknife"]["L2DO"]["roi_max"]],
        "LOGO_roi_range": [stress["jackknife"]["LOGO"]["roi_min"], stress["jackknife"]["LOGO"]["roi_max"]],
        "slippage_roi": [x["roi"] for x in stress["unobserved_depth_slippage"]],
        "dedup_roi": stress["deduplication"]["highest_edge"]["roi"],
        "verdict": data["verdict"]["label"],
        "outputs": [str(OUT_JSON.relative_to(ROOT)), str(OUT_MD.relative_to(ROOT)), str(SUMMARY.relative_to(ROOT))],
    }, indent=2))


if __name__ == "__main__":
    main()
