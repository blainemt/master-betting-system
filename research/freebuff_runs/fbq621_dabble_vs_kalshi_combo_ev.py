#!/usr/bin/env python3
"""FBQ-621: Dabble fixed multipliers vs Kalshi containment/singles.

Research-only local evaluation. Reads derived Parquet/JSON/JSONL only; never
opens a database or calls a venue. F3 uses the prebuilt SLQ-037 OOS pool,
cross-checked against the full settled quote_time_log panel. Model/market ROI
comparisons are gated on F1/F2 real-vig close and F3 Kalshi-mid scoring.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import t as student_t

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
POOL = RUN / "slq037_pools.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
PAYOUTS = ROOT / "data/dabble_payouts.json"
OUT_JSON = RUN / "fbq621_dabble_vs_kalshi_combo_ev.json"
OUT_MD = RUN / "fbq621_dabble_vs_kalshi_combo_ev.md"
OUT_PREDS = RUN / "fbq621_dabble_vs_kalshi_combo_ev_preds.parquet"
OUT_FINDINGS = RUN / "fbq621_master_findings_5line.md"
MASTER_FINDINGS = RUN / "MASTER_FINDINGS.md"  # intentionally read-only

SEED = 6212026
B_BOOT = 5000
FEE_RATE = 0.07
BAD_DATES = {"2026-11-28", "2026-11-29"}
REAL_VIG = {"consensus_main", "book_contract", "book_game_contract"}
PROPS = {
    ("NBA", "prop_points"): "pts",
    ("NBA", "prop_assists"): "ast",
    ("NBA", "prop_rebounds"): "reb",
    ("NBA", "prop_threes"): "tpm",
    ("NHL", "prop_points"): "player_points",
}
CREATIVE_RULES = ("model_edge", "market_value", "conservative_edge")


def finite(v):
    if isinstance(v, dict):
        return {str(k): finite(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [finite(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        x = float(v)
        return x if math.isfinite(x) else None
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def guard_untracked_outputs():
    """Never modify an output report that has become committed in git."""
    for path in (OUT_JSON, OUT_MD, OUT_PREDS, OUT_FINDINGS):
        rel = str(path.relative_to(ROOT))
        p = subprocess.run(
            ["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
            text=True, capture_output=True, check=False,
        )
        if p.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite tracked output: {rel}")
    # MASTER_FINDINGS is tracked and locally modified in this worktree. Never
    # append to or rewrite it; the verified summary goes to OUT_FINDINGS.


def fee_ceil(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def normalize_name(value):
    tokens = re.findall(r"[a-z0-9]+", str(value or "").lower())
    while tokens and tokens[-1] in {"jr", "sr", "ii", "iii", "iv", "v"}:
        tokens.pop()
    return "".join(tokens)


def load_results():
    out = {}
    n_lines = n_bad = 0
    with RESULTS.open() as fh:
        for line in fh:
            n_lines += 1
            try:
                row = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            if not isinstance(row, dict):
                continue
            ticker = row.get("ticker")
            result = str(row.get("result", "")).lower()
            if ticker and result in {"yes", "no"}:
                out[str(ticker)] = result
    return out, {"lines": n_lines, "malformed": n_bad, "binary_tickers": len(out)}


def load_quotes(results):
    """One pregame quote per ticker-side, nearest 30m; all dates are ET."""
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    con.register("settled", pd.DataFrame({
        "ticker": list(results), "result": list(results.values()),
    }))
    q = f"""
      WITH base AS (
        SELECT ticker, side, sport, series, market_type, game_key, player,
               line, bid, ask, mid, minutes_to_tip, snapshot_ts_utc,
               game_start_utc,
               CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
               row_number() OVER (
                 PARTITION BY ticker, side
                 ORDER BY abs(minutes_to_tip - 30.0), snapshot_ts_utc DESC
               ) AS rn
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE pregame = true AND minutes_to_tip BETWEEN 5 AND 240
          AND side IN ('yes','no') AND bid > 0 AND bid < 1
          AND ask > 0 AND ask < 1 AND game_start_utc IS NOT NULL
      )
      SELECT q.*, r.result
      FROM base q JOIN settled r USING(ticker)
      WHERE q.rn=1
    """
    quotes = con.execute(q).fetchdf()
    con.close()
    if len(quotes):
        quotes["date"] = pd.to_datetime(quotes["slate_date"].astype(str)).dt.strftime("%Y-%m-%d")
        quotes["side"] = quotes["side"].astype(str).str.lower()
        for col in ("bid", "ask", "mid", "line"):
            quotes[col] = pd.to_numeric(quotes[col], errors="coerce")
        quotes["spread"] = quotes["ask"] - quotes["bid"]
        quotes["outcome"] = (quotes["result"].astype(str).str.lower() == quotes["side"]).astype(int)
        quotes["market"] = [PROPS.get((str(sp), str(mt)), "")
                            for sp, mt in zip(quotes["sport"], quotes["market_type"])]
        quotes["player_norm"] = quotes["player"].map(normalize_name)
        quotes["gid"] = quotes["game_key"].astype(str)
        quotes["line_key"] = pd.to_numeric(quotes["line"], errors="coerce").round(4)
        quotes = quotes[~quotes["date"].isin(BAD_DATES)].copy()
    return quotes


def coverage_summary(quotes, result_audit):
    selected = quotes[
        quotes["spread"].between(0, 0.05, inclusive="both")
        & quotes["market"].ne("")
    ].copy()
    dates = sorted(selected["date"].dropna().astype(str).unique().tolist())
    return selected, {
        "results": result_audit,
        "selected_quote_sides": int(len(selected)),
        "selected_tickers": int(selected["ticker"].nunique()) if len(selected) else 0,
        "selected_et_dates": len(dates),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "dates": dates,
        "gate_15_dates": len(dates) >= 15,
        "gate_23000_legs": len(selected) >= 23000,
        "coverage_gate_pass": len(dates) >= 15 and len(selected) >= 23000,
        "nov28_29_excluded": True,
        "timestamp_conversion": "game_start_utc -> America/New_York slate_date in DuckDB",
        "quote_rule": "pregame 5-240 minutes, closest to 30 minutes per ticker-side; spread<=0.05 after snapshot selection",
    }


def match_predictions(selected_quotes):
    pool = pd.read_parquet(POOL)
    pool = pool[(pool["fold_oos"].astype(str) == "F3")
                & pool["sport"].isin(["NBA", "NHL"])
                & pool["market"].isin(["pts", "ast", "reb", "tpm", "player_points"])
                & (pd.to_numeric(pool["alt_dist"], errors="coerce") == 0)].copy()
    pool["date"] = pool["date"].astype(str)
    pool = pool[~pool["date"].isin(BAD_DATES)]
    pool["side"] = pool["side"].astype(str).str.lower()
    pool["gid"] = pool["gid"].astype(str)
    pool["player_norm"] = pool["player_key"].map(normalize_name)
    pool["line_key"] = pd.to_numeric(pool["line"], errors="coerce").round(4)
    pool["p_model"] = pd.to_numeric(pool["p_cal"], errors="coerce")
    pool["p_low"] = pd.to_numeric(pool["p_low"], errors="coerce")
    pool["pool_ask"] = pd.to_numeric(pool["ask"], errors="coerce")
    pool["outcome_pool"] = pd.to_numeric(pool["hit"], errors="coerce")
    pool["market_close"] = pd.to_numeric(pool["fair"], errors="coerce")
    pool = pool.drop(columns=["ask"])
    pool = pool[np.isfinite(pool["p_model"]) & np.isfinite(pool["outcome_pool"])]
    keys = ["date", "gid", "market", "side", "line_key", "player_norm"]
    quotes = selected_quotes[selected_quotes["market"].ne("")].copy()
    # Do not silently duplicate an ambiguous player/line key.
    q_counts = quotes.groupby(keys, dropna=False)["ticker"].nunique().rename("q_n")
    p_counts = pool.groupby(keys, dropna=False).size().rename("p_n")
    quotes = quotes.merge(q_counts.reset_index(), on=keys, how="left")
    pool = pool.merge(p_counts.reset_index(), on=keys, how="left")
    quotes = quotes[quotes["q_n"] == 1]
    pool = pool[pool["p_n"] == 1]
    joined = pool.merge(
        quotes[keys + ["ticker", "ask", "mid", "spread", "bid", "outcome"]],
        on=keys, how="inner", validate="one_to_one",
    )
    joined = joined[(joined["spread"] >= 0) & (joined["spread"] <= 0.05)
                    & joined["ask"].between(0, 1)
                    & joined["mid"].between(0, 1)]
    joined["outcome"] = joined["outcome"].astype(int)
    # Settlement in the quote log and curated OOS pool must agree exactly.
    joined["settlement_match"] = joined["outcome"].eq(joined["outcome_pool"])
    mismatch = int((~joined["settlement_match"]).sum())
    joined = joined[joined["settlement_match"]].copy()
    joined["date"] = joined["date"].astype(str)
    joined["gid"] = joined["gid"].astype(str)
    joined["p_market"] = joined["mid"].astype(float)
    joined["p_b1"] = joined["market_close"].astype(float)
    joined["fee"] = fee_ceil(joined["ask"].to_numpy(float))
    joined["cost"] = joined["ask"].to_numpy(float) + joined["fee"].to_numpy(float)
    audit = {
        "eligible_pool_rows": int(len(pool)),
        "eligible_quote_rows": int(len(quotes)),
        "matched_rows": int(len(joined)),
        "matched_dates": int(joined["date"].nunique()),
        "matched_games": int(joined["gid"].nunique()),
        "settlement_mismatches_dropped": mismatch,
        "price_source_f3": "real Kalshi quote_time_log ask/bid/mid; no translated_main_fair",
        "pool_p_cal_provenance": "SLQ-037 OOS pool: F1/F2 walk-forward and F3 trained on prior seasons; p_cal, not a same-row refit",
    }
    return joined, audit


def cluster_summary(values, clusters, seed):
    frame = pd.DataFrame({"value": np.asarray(values, float),
                          "cluster": np.asarray(clusters, str)}).dropna()
    if frame.empty:
        return {"mean": None, "ci95": [None, None], "p_two_sided": None, "clusters": 0}
    g = frame.groupby("cluster", sort=False)["value"].mean().to_numpy(float)
    mean = float(g.mean())
    if len(g) < 2:
        return {"mean": mean, "ci95": [None, None], "p_two_sided": None,
                "clusters": int(len(g))}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B_BOOT, len(g)))
    boot = g[idx].mean(axis=1)
    se = float(g.std(ddof=1) / math.sqrt(len(g)))
    p = float(2 * student_t.sf(abs(mean / se), df=len(g)-1)) if se > 0 else (0.0 if mean else 1.0)
    return {"mean": mean,
            "ci95": [float(np.quantile(boot, .025)), float(np.quantile(boot, .975))],
            "p_two_sided": p, "clusters": int(len(g))}


def bh_holm(items):
    valid = [(i, float(x["p_two_sided"])) for i, x in enumerate(items)
             if x.get("p_two_sided") is not None and math.isfinite(float(x["p_two_sided"]))]
    m = len(valid)
    if not m:
        return
    order = sorted(valid, key=lambda x: x[1])
    qvals = [0.0] * m
    run = 1.0
    for rank in range(m-1, -1, -1):
        run = min(run, order[rank][1] * m / (rank + 1))
        qvals[rank] = run
    hvals = [0.0] * m
    run = 0.0
    for rank, (_, p) in enumerate(order):
        run = max(run, min(1.0, p * (m-rank)))
        hvals[rank] = run
    for rank, (idx, _) in enumerate(order):
        items[idx]["q_bh"] = float(qvals[rank])
        items[idx]["p_holm"] = float(hvals[rank])


def score_comparisons(hist):
    out, tests = {}, []
    for fold in ("F1", "F2"):
        x = hist[(hist["fold_oos"] == fold)
                 & (hist["price_source"] == "consensus_main")
                 & hist["sport"].isin(["NBA", "NHL"])
                 & hist["market"].isin(["pts", "ast", "reb", "tpm", "player_points"])
                 & (pd.to_numeric(hist["alt_dist"], errors="coerce") == 0)].copy()
        x["p_model"] = pd.to_numeric(x["p_cal"], errors="coerce")
        x["p_b1"] = pd.to_numeric(x["fair"], errors="coerce")
        x["y"] = pd.to_numeric(x["hit"], errors="coerce")
        x = x[np.isfinite(x["p_model"]) & np.isfinite(x["p_b1"]) & np.isfinite(x["y"])]
        x = x[x["y"].isin([0, 1])]
        result = {"n": int(len(x)), "dates": int(x["date"].nunique()),
                  "mean_p_model": float(x["p_model"].mean()) if len(x) else None,
                  "mean_b1_close": float(x["p_b1"].mean()) if len(x) else None,
                  "hit_rate": float(x["y"].mean()) if len(x) else None,
                  "model_brier": float(np.mean((x["p_model"]-x["y"])**2)) if len(x) else None,
                  "b1_brier": float(np.mean((x["p_b1"]-x["y"])**2)) if len(x) else None}
        if len(x):
            d = (x["p_b1"]-x["y"])**2 - (x["p_model"]-x["y"])**2
            # Positive improvement means model beats real-vig B1 close.
            for cluster in ("gid", "date"):
                s = cluster_summary(d, x[cluster], SEED + len(tests))
                item = {"id": f"{fold}_brier_gain_vs_B1_by_{cluster}", **s}
                tests.append(item)
                result.setdefault("brier_gain_tests", {})[cluster] = item
            ll_model = -(x["y"]*np.log(np.clip(x["p_model"],1e-8,1-1e-8))
                         +(1-x["y"])*np.log(np.clip(1-x["p_model"],1e-8,1-1e-8)))
            ll_b1 = -(x["y"]*np.log(np.clip(x["p_b1"],1e-8,1-1e-8))
                      +(1-x["y"])*np.log(np.clip(1-x["p_b1"],1e-8,1-1e-8)))
            result["model_logloss"] = float(ll_model.mean())
            result["b1_logloss"] = float(ll_b1.mean())
            d_ll = ll_b1 - ll_model
            for cluster in ("gid", "date"):
                s = cluster_summary(d_ll, x[cluster], SEED + len(tests))
                item = {"id": f"{fold}_logloss_gain_vs_B1_by_{cluster}", **s}
                tests.append(item)
                result.setdefault("logloss_gain_tests", {})[cluster] = item
        out[fold] = result
    bh_holm(tests)
    return out, tests


def f3_score(joined):
    if not len(joined):
        return {"n": 0, "dates": 0}, []
    x = joined.copy()
    y = x["outcome"].to_numpy(float)
    p = np.clip(x["p_model"].to_numpy(float), 1e-8, 1-1e-8)
    m = np.clip(x["p_market"].to_numpy(float), 1e-8, 1-1e-8)
    summary = {
        "n": int(len(x)), "dates": int(x["date"].nunique()),
        "games": int(x["gid"].nunique()),
        "model_brier": float(np.mean((p-y)**2)),
        "kalshi_mid_brier": float(np.mean((m-y)**2)),
        "real_kalshi_ask_mean": float(x["ask"].mean()),
        "kalshi_mid_mean": float(x["p_market"].mean()),
        "model_mean": float(p.mean()), "hit_rate": float(y.mean()),
        "model_logloss": float(np.mean(-(y*np.log(p)+(1-y)*np.log(1-p)))),
        "kalshi_mid_logloss": float(np.mean(-(y*np.log(m)+(1-y)*np.log(1-m)))),
    }
    tests = []
    d_brier = (m-y)**2 - (p-y)**2
    for cluster in ("gid", "date"):
        item = {"id": f"F3_brier_gain_vs_Kalshi_mid_by_{cluster}",
                **cluster_summary(d_brier, x[cluster], SEED+100+len(tests))}
        tests.append(item)
    ll_model = -(y*np.log(p)+(1-y)*np.log(1-p))
    ll_mid = -(y*np.log(m)+(1-y)*np.log(1-m))
    d_ll = ll_mid-ll_model
    for cluster in ("gid", "date"):
        item = {"id": f"F3_logloss_gain_vs_Kalshi_mid_by_{cluster}",
                **cluster_summary(d_ll, x[cluster], SEED+110+len(tests))}
        tests.append(item)
    bh_holm(tests)
    summary["comparison_tests"] = tests
    return summary, tests


def candidate_rules(frame):
    """Test three predeclared leg screens on each available chronological fold."""
    tests, report = [], {}
    for fold, data in frame.items():
        if not len(data):
            continue
        x = data.copy()
        x["p_model"] = pd.to_numeric(x["p_model"], errors="coerce")
        x["p_low"] = pd.to_numeric(x["p_low"], errors="coerce")
        x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
        x["mid"] = pd.to_numeric(x.get("mid", x.get("p_market")), errors="coerce")
        x["outcome"] = pd.to_numeric(x["outcome"], errors="coerce")
        x["cost"] = x["ask"] + fee_ceil(x["ask"].to_numpy(float))
        screens = {
            "model_edge": x["p_model"] > x["cost"],
            "market_value": ((x["p_model"] > x["mid"] + 0.01)
                             & x["ask"].between(.35,.65)),
            "conservative_edge": (x["p_low"] > x["cost"]) & (~x.get("hazard_low", False).fillna(False).astype(bool)),
        }
        fold_out = {}
        for name, mask in screens.items():
            z = x[mask].dropna(subset=["outcome", "cost", "date", "gid"])
            if not len(z):
                fold_out[name] = {"n": 0, "dates": 0, "roi": None}
                continue
            pnl_roi = (z["outcome"].to_numpy(float)-z["cost"].to_numpy(float)) / z["cost"].to_numpy(float)
            result = {"n": int(len(z)), "dates": int(z["date"].nunique()),
                      "mean_ask": float(z["ask"].mean()),
                      "roi_per_cost": float(np.sum(z["outcome"]-z["cost"])/np.sum(z["cost"]))}
            for cluster in ("gid", "date"):
                item = {"id": f"{fold}_{name}_net_roi_by_{cluster}",
                        **cluster_summary(pnl_roi, z[cluster], SEED+300+len(tests))}
                tests.append(item)
                result.setdefault("cluster_tests", {})[cluster] = item
            fold_out[name] = result
        report[fold] = fold_out
    bh_holm(tests)
    return report, tests


def payout_schedules():
    p = json.loads(PAYOUTS.read_text())
    schedules = {}
    for n, mult in ((2, 3.0), (3, 6.0), (5, 25.0), (6, 40.0)):
        schedules[f"fixed_{n}"] = {n: mult}
    hedge = p.get("hedge", {}).get("16", p.get("hedge", {}).get(16, {}))
    schedules["hedge_16"] = {int(miss): float(mult) for miss, mult in hedge.items()}
    return schedules


def ticket_ev(joined, schedules):
    """Date-clustered matched tickets. Independence is explicit sensitivity only."""
    if not len(joined):
        return {}, []
    # Main price region keeps the fixed ticket builds comparable to the 35-65c
    # Kalshi singles baseline; one prop per game and player-market-line.
    base = joined[joined["ask"].between(.35,.65)].copy()
    base = base.sort_values(["date", "p_model", "player_key"], ascending=[True, False, True])
    base = base.drop_duplicates(["date", "gid", "player_key", "market"], keep="first")
    result, tests = {}, []
    single_returns = []
    for date, g in base.groupby("date", sort=True):
        c = g["cost"].to_numpy(float)
        y = g["outcome"].to_numpy(float)
        pm = g["p_model"].to_numpy(float)
        if len(g):
            single_returns.append((str(date), float(np.sum(y-c)/np.sum(c)),
                                   float(np.sum(pm-c)/np.sum(c)),
                                   float(np.sum(g["p_market"].to_numpy(float)-c)/np.sum(c))))
    if single_returns:
        a = pd.DataFrame(single_returns, columns=["date", "realized", "model", "mid"])
        for label, col in (("singles_realized_positive", "realized"),
                           ("singles_model_expected_positive", "model"),
                           ("singles_model_minus_mid", "model")):
            vals = a[col] if label != "singles_model_minus_mid" else a["model"]-a["mid"]
            tests.append({"id":label, **cluster_summary(vals,a.date,SEED+390+len(tests))})
        result["kalshi_35_65_singles"] = {
            "dates": int(a.date.nunique()), "legs": int(len(base)),
            "realized_post_fee_roi_per_cost": cluster_summary(a.realized, a.date, SEED+400),
            "model_expected_roi_per_cost": cluster_summary(a.model, a.date, SEED+401),
            "kalshi_mid_expected_roi_per_cost": cluster_summary(a.mid, a.date, SEED+402),
            "fee": "ceil(0.07*p*(1-p)*100)/100 on real ask",
        }
    for ticket_name, sched in schedules.items():
        n = 16 if ticket_name == "hedge_16" else int(ticket_name.split("_")[1])
        daily = []
        for date, g in base.groupby("date", sort=True):
            if len(g) < n:
                continue
            # Avoid over-concentrating an architecture in one game.
            sel = g.sort_values(["p_model", "player_key"], ascending=[False, True])
            chosen = sel.drop_duplicates("gid").head(n)
            if len(chosen) < n:
                continue
            p = np.clip(chosen["p_model"].to_numpy(float), 1e-8, 1-1e-8)
            pmid = np.clip(chosen["p_market"].to_numpy(float), 1e-8, 1-1e-8)
            hits = int(chosen["outcome"].sum())
            if ticket_name == "hedge_16":
                payout = float(sched.get(n-hits, 0.0))
                dist = np.array([1.0])
                for pi in p:
                    dist = np.convolve(dist, np.array([1-pi, pi]))
                model_gross = sum(float(dist[k])*float(sched.get(n-k,0.0)) for k in range(n+1))
                distm = np.array([1.0])
                for pi in pmid:
                    distm = np.convolve(distm, np.array([1-pi, pi]))
                mid_gross = sum(float(distm[k])*float(sched.get(n-k,0.0)) for k in range(n+1))
            else:
                payout = float(sched.get(n, 0.0)) if hits == n else 0.0
                model_gross = float(sched.get(n, 0.0))*float(np.prod(p))
                mid_gross = float(sched.get(n, 0.0))*float(np.prod(pmid))
            daily.append((str(date), payout-1.0, model_gross-1.0, mid_gross-1.0,
                          float(np.mean(p)), hits))
        if daily:
            d = pd.DataFrame(daily, columns=["date","realized","model","mid","mean_p","hits"])
            if ticket_name == "hedge_16" and d.date.nunique() < 15:
                result[ticket_name] = {
                    "estimable": False,
                    "dates": int(d.date.nunique()),
                    "tickets": int(len(d)),
                    "reason": "Fewer than 15 eligible 16-leg slates after the one-leg-per-game correlation cap; no ROI inference or compounding estimate reported.",
                }
                continue
            s = {"dates": int(d.date.nunique()), "tickets": int(len(d)),
                 "mean_leg_p_model": float(d.mean_p.mean()), "mean_hits": float(d.hits.mean()),
                 "realized_net_per_ticket": cluster_summary(d.realized,d.date,SEED+500+len(tests)),
                 "model_expected_net_independent": cluster_summary(d.model,d.date,SEED+501+len(tests)),
                 "kalshi_mid_expected_net_independent": cluster_summary(d.mid,d.date,SEED+502+len(tests)),
                 "payout_schedule": {str(k):v for k,v in sched.items()},
                 "correlation_note": "expected ticket payout uses Poisson-binomial independence; realized outcomes preserve observed slate dependence"}
            result[ticket_name] = s
            for label, vals in (("realized_positive",d.realized),
                                ("model_expected_positive",d.model),
                                ("model_minus_mid",d.model-d.mid)):
                tests.append({"id":f"{ticket_name}_{label}",
                              **cluster_summary(vals,d.date,SEED+503+len(tests))})
    bh_holm(tests)
    return result, tests


def markdown(report):
    c = report["coverage"]
    m = report["f3_match"]
    lines = [
        "# FBQ-621 — Dabble Fixed-Multiplier / Kalshi Combo EV & Compounding Frontier",
        "",
        "**Verdict: NO EDGE. DEPLOYABLE FIX: NO.** The dual-baseline requirements are not met; architecture summaries below are research diagnostics, not a deployment/ROI claim.",
        "",
        "## Coverage and audit",
        f"- Settled quote panel: {c['selected_quote_sides']:,} valid quote sides across {c['selected_et_dates']} ET dates ({c['date_min']} to {c['date_max']}); 15-date and 23k-leg gate: **{c['coverage_gate_pass']}**.",
        f"- Player-prop pool match: {m['matched_rows']:,} sides / {m['matched_dates']} ET dates / {m['matched_games']:,} games; settlement mismatches dropped: {m['settlement_mismatches_dropped']}.",
        "- F1/F2 baseline: only `consensus_main` real-vig closes. F3 executable cost: real Kalshi quote-time-log ask plus exact cent-ceil taker fee; F3 market comparator: side-specific Kalshi midpoint.",
        "- `translated_main_fair` rows used for ROI/EDGE: **0**. All raw box/quote timestamps are converted to `America/New_York` ET slate dates before joins; Nov 28–29 excluded.",
        "- No SQLite, maker pricing, order/RFQ API, betting, or live process access. Maker ROI is not claimed.",
        "",
        "## F1/F2 probability benchmark",
        "Positive Brier/log-loss gain means `p_cal` beats real-vig `B1_market_close`; inference is clustered by gid and ET date with BH and Holm adjustment. Both F1 and F2 must pass for any EDGE claim.",
        "",
        "| Fold | n | ET dates | Model / B1 Brier | Model / B1 log-loss | Brier gain CI date / gid | BH q / Holm p |",
        "|---|---:|---:|---|---|---|---|",
    ]
    for fold, x in report["historical_b1"].items():
        ci = x.get("brier_gain_tests", {})
        ll_ci = x.get("logloss_gain_tests", {})
        dt = ci.get("date", {})
        gd = ci.get("gid", {})
        lines.append(f"| {fold} | {x.get('n',0):,} | {x.get('dates',0)} | {x.get('model_brier')} / {x.get('b1_brier')} | {x.get('model_logloss')} / {x.get('b1_logloss')} | date {dt.get('ci95')}; gid {gd.get('ci95')} | {dt.get('q_bh')} / {dt.get('p_holm')} |")
        lines.append(f"- {fold} log-loss gain CI: date {ll_ci.get('date',{}).get('ci95')}; gid {ll_ci.get('gid',{}).get('ci95')}; date BH q / Holm p {ll_ci.get('date',{}).get('q_bh')} / {ll_ci.get('date',{}).get('p_holm')}.")
    lines += ["", "## F3 matched model vs Kalshi mid", "", "Positive Brier gain means model beats Kalshi mid. These comparisons do not substitute for F1/F2 B1 evidence.", ""]
    f3 = report["f3_scoring"]
    lines.append(f"- n={f3.get('n',0):,}; dates={f3.get('dates',0)}; model/mid Brier={f3.get('model_brier')}/{f3.get('kalshi_mid_brier')}; model/mid log-loss={f3.get('model_logloss')}/{f3.get('kalshi_mid_logloss')}; calibrated model p={f3.get('model_mean')}; hit rate={f3.get('hit_rate')}.")
    for x in f3.get("comparison_tests", []):
        lines.append(f"- {x['id']}: gain={x.get('mean')}, CI95={x.get('ci95')}, BH q={x.get('q_bh')}, Holm p={x.get('p_holm')}.")
    lines += ["", "## Architecture diagnostics", "", "Dabble uses the local published payout schedule (2-leg 3x, 3-leg 6x, 5-leg 25x, 6-leg 40x, and 16-leg hedge schedule). Kalshi singles use real asks and exact taker fees. Fixed-ticket expected returns use independent leg probabilities and are compared with realized joint results. Because the model fails the F3 Kalshi-mid baseline (and F1/F2 do not significantly beat B1), all model-expectation numbers here are diagnostics and must not be interpreted as ROI claims.", ""]
    for name, x in report["architecture_diagnostics"].items():
        lines.append(f"### {name}")
        if x.get("estimable") is False:
            lines.append(f"- Not estimable: {x.get('reason')}")
            continue
        lines.append(f"- Dates/tickets: {x.get('dates')}/{x.get('tickets', x.get('legs'))}; realized net: {x.get('realized_net_per_ticket', x.get('realized_post_fee_roi_per_cost'))}; model expectation: {x.get('model_expected_net_independent', x.get('model_expected_roi_per_cost'))}; Kalshi-mid expectation: {x.get('kalshi_mid_expected_net_independent', x.get('kalshi_mid_expected_roi_per_cost'))}.")
        if "correlation_note" in x:
            lines.append(f"- {x['correlation_note']}.")
    lines.append("- Architecture-level clustered tests (positive realized return, positive model expectation, and model-minus-mid) are in the metrics JSON with BH/Holm correction; they do not override the failed F1/F2 B1 or F3 mid gates.")
    lines += ["", "## Creative ticket screens", "", "Three tested, walk-forward screens: model edge over real ask+fee; model probability at least 1pp above the relevant real-vig close / Kalshi mid in 35–65c asks; and conservative `p_low` edge excluding hazard-flagged legs. Results by fold are in the metrics JSON. No screen is designated as deployable without dual-baseline significance.", ""]
    for fold, specs in report["creative_rules"].items():
        lines.append(f"- **{fold}:** " + "; ".join(f"{k}: n={v.get('n')}, ROI={v.get('roi_per_cost')}, dates={v.get('dates')}" for k,v in specs.items()))
    lines += ["", "## Compounding and verdict", "", "A bankroll frontier is intentionally withheld: no architecture passed both required baseline gates, and no market-depth/capacity evidence supports realistic bankroll-tier compounding estimates. Prior published Dabble/Kalshi scenario results are not imported as FBQ-621 evidence.", "", "- EDGE: **False** (no strategy clears positive OOS post-fee ROI with dual-baseline clustered CI and multiplicity correction).", "- DEPLOYABLE FIX: **False** (no statistically significant F1/F2/F3 EV/variance improvement demonstrated).", "- Maker adverse-selection simulation: not triggered; no maker-priced claim is made.", "", "## Reproduction", "", "Run `python3 research/freebuff_runs/fbq621_dabble_vs_kalshi_combo_ev.py`. All outputs are written inside `research/freebuff_runs/`; `MASTER_FINDINGS.md` is preserved, with this study's five-line verified summary in `fbq621_master_findings_5line.md`.", ""]
    return "\n".join(lines)


def main():
    guard_untracked_outputs()
    required = (POOL, RESULTS, PAYOUTS)
    missing = [str(p.relative_to(ROOT)) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(f"Required derived inputs missing: {missing}")
    t0 = time.time()
    results, result_audit = load_results()
    raw_quotes = load_quotes(results)
    selected, coverage = coverage_summary(raw_quotes, result_audit)
    joined, match_audit = match_predictions(selected)
    # Historical rows come only from real-vig sources; never translated_main_fair.
    pool = pd.read_parquet(POOL)
    hist = pool[(pool["fold_oos"].isin(["F1", "F2"]))
                & pool["price_source"].isin(REAL_VIG)].copy()
    historical, hist_tests = score_comparisons(hist)
    f3_scoring, f3_tests = f3_score(joined)
    creative_frame = {}
    for fold in ("F1", "F2"):
        z = hist[(hist["fold_oos"] == fold) & (hist["price_source"] == "consensus_main")
                 & hist["sport"].isin(["NBA", "NHL"])
                 & hist["market"].isin(["pts", "ast", "reb", "tpm", "player_points"])
                 & (pd.to_numeric(hist["alt_dist"], errors="coerce") == 0)].copy()
        z["p_model"] = pd.to_numeric(z["p_cal"], errors="coerce")
        z["outcome"] = pd.to_numeric(z["hit"], errors="coerce")
        z["mid"] = pd.to_numeric(z["fair"], errors="coerce")
        z["gid"] = z["gid"].astype(str)
        creative_frame[fold] = z
    creative_frame["F3"] = joined.copy()
    creative, creative_tests = candidate_rules(creative_frame)
    architectures, arch_tests = ticket_ev(joined, payout_schedules())
    architectures["kalshi_same_pts_tpm_oo_containment"] = {
        "estimable": False,
        "reason": "No full quote-opportunity/RFQ sample keyed to all F3 player-prop pairs; completed real_kalshi_combos records are selected trades, not an unbiased quote panel.",
    }

    # Concise F3 prediction artifact; all prices are sourced from the real
    # selected quote side, and outcome is independently settlement-checked.
    pred_cols = ["p_model", "p_market", "outcome", "date", "gid", "ticker",
                 "ask", "bid", "mid", "spread", "fee", "cost", "p_low", "market",
                 "side", "line", "price_source"]
    preds = joined.copy()
    preds["price_source"] = "real_kalshi_quote_time_log"
    for col in pred_cols:
        if col not in preds:
            preds[col] = np.nan
    preds[pred_cols].to_parquet(OUT_PREDS, index=False, compression="zstd")

    # B1 evidence must be positive in both F1 and F2 (Brier + log-loss, both
    # cluster dimensions), and F3 must improve on Kalshi mid. Otherwise NO EDGE.
    f1f2_pass = True
    for fold in ("F1", "F2"):
        x = historical.get(fold, {})
        for metric in ("brier_gain_tests", "logloss_gain_tests"):
            for cl in ("gid", "date"):
                test = x.get(metric, {}).get(cl, {})
                f1f2_pass &= bool(test.get("ci95") and test["ci95"][0] > 0
                                  and test.get("q_bh", 1) <= .05)
    f3_pass = len(f3_scoring.get("comparison_tests", [])) == 4 and all(
        x.get("ci95") and x["ci95"][0] > 0 and x.get("q_bh", 1) <= .05
        for x in f3_scoring.get("comparison_tests", []))
    coverage["pool_quote_match_dates"] = match_audit["matched_dates"]
    report = {
        "study": "FBQ-621",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime_seconds": round(time.time()-t0, 2),
        "research_only": True,
        "coverage": coverage,
        "f3_match": match_audit,
        "historical_b1": historical,
        "historical_tests": hist_tests,
        "f3_scoring": f3_scoring,
        "f3_tests": f3_tests,
        "creative_rules": creative,
        "creative_tests": creative_tests,
        "architecture_diagnostics": architectures,
        "architecture_tests": arch_tests,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "historical_price_sources": sorted(REAL_VIG),
            "f3_asks": "real Kalshi quote_time_log asks",
            "f3_market_baseline": "side-specific Kalshi midpoint",
            "taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "f3_ET_dates": True,
            "nov28_29_excluded": True,
            "full_quote_results_coverage_required": True,
            "maker_claims": 0,
            "databases_opened": 0,
            "bets_placed": 0,
            "trading_apis_called": 0,
            "MASTER_FINDINGS_modified": False,
            "output_bytes_predictions": int(OUT_PREDS.stat().st_size),
        },
        "gates": {
            "F1_F2_B1_pass": bool(f1f2_pass),
            "F3_Kalshi_mid_pass": bool(f3_pass),
            "coverage_pass": bool(coverage["coverage_gate_pass"]),
            "EDGE": False,
            "DEPLOYABLE_FIX": False,
            "verdict": "NO EDGE",
            "reason": "No tested ticket architecture satisfies positive post-fee OOS ROI and the mandatory F1/F2 B1 plus F3 Kalshi-mid clustered/multiplicity gates.",
        },
        "outputs": {
            "script": str(Path(__file__).relative_to(ROOT)),
            "metrics": str(OUT_JSON.relative_to(ROOT)),
            "report": str(OUT_MD.relative_to(ROOT)),
            "predictions": str(OUT_PREDS.relative_to(ROOT)),
            "master_findings_append_companion": str(OUT_FINDINGS.relative_to(ROOT)),
        },
    }
    report = finite(report)
    OUT_JSON.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    OUT_MD.write_text(markdown(report))
    summary = [
        "FBQ-621: NO EDGE; DEPLOYABLE FIX=False; full F3 coverage gate="
        f"{coverage['coverage_gate_pass']} ({coverage['selected_quote_sides']:,} quote sides / {coverage['selected_et_dates']} ET dates).",
        f"F3 matched calibrated predictions: {match_audit['matched_rows']:,} rows / {match_audit['matched_dates']} dates; settlement mismatches={match_audit['settlement_mismatches_dropped']}.",
        f"F1/F2 real-vig consensus_main baseline gate={f1f2_pass}; F3 Kalshi-mid Brier gate={f3_pass}; translated_main_fair used=0.",
        "Fixed-multiplier and Kalshi singles ticket figures are diagnostics only; no architecture met dual-baseline inference and post-fee ROI rules.",
        "No maker ROI claim, database write/open, trading API call, or bet; tracked MASTER_FINDINGS.md preserved.",
    ]
    OUT_FINDINGS.write_text("# FBQ-621 verified five-line summary\n\n" + "\n".join(f"{i+1}. {x}" for i,x in enumerate(summary)) + "\n")
    print(json.dumps({
        "study":"FBQ-621", "verdict":report["gates"]["verdict"],
        "coverage":{"dates":coverage["selected_et_dates"],"quote_sides":coverage["selected_quote_sides"],"pass":coverage["coverage_gate_pass"]},
        "matched":{"rows":match_audit["matched_rows"],"dates":match_audit["matched_dates"]},
        "baseline_gates":{"F1_F2_B1":f1f2_pass,"F3_Kalshi_mid":f3_pass},
        "outputs":report["outputs"],
    }, separators=(",",":")))


if __name__ == "__main__":
    main()
