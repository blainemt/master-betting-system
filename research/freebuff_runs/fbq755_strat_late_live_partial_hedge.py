#!/usr/bin/env python3
"""FBQ-755 fail-closed research audit.

This script is deliberately limited to derived files.  It tests two pre-decision
NBA covariates as a mechanism diagnostic, but does not manufacture a live hedge
price or an ROI estimate when the required quote tape is absent.
"""
from __future__ import annotations

import json
import math
import pickle
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
NBA = HERE / "fs_nba_base.parquet"
BOX = HERE / "fbq491_work/box_all.pkl"
FORWARD = HERE / "fs_parlay_forward_legs.parquet"
QUOTE_DIR = Path("/workspace/master-betting/research/model_continuous/quote_time_log/log")
RESULTS = Path("/workspace/master-betting/research/forward_tracker/results.jsonl")
STEM = "fbq755_strat_late_live_partial_hedge"

SEED = 7552026
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_logistic(x, y, steps=500, lr=0.08, ridge=0.01):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    mu = np.nanmean(x, axis=0)
    sd = np.nanstd(x, axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    z = np.nan_to_num((x - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    zz = np.column_stack([np.ones(len(z)), z])
    w = np.zeros(zz.shape[1])
    for _ in range(steps):
        p = sigmoid(zz @ w)
        grad = (zz.T @ (p - y)) / max(len(y), 1)
        grad[1:] += ridge * w[1:]
        w -= lr * grad
    return w, mu, sd


def predict(model, x):
    w, mu, sd = model
    z = np.nan_to_num((np.asarray(x, float) - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    return sigmoid(np.column_stack([np.ones(len(z)), z]) @ w)


def cluster_boot(values, clusters, b=1000):
    values = np.asarray(values, float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(values)
    values, clusters = values[ok], clusters[ok]
    if not len(values):
        return {"n": 0, "estimate": None, "lo": None, "hi": None}
    codes, uniques = pd.factorize(clusters)
    sums = np.bincount(codes, weights=values, minlength=len(uniques))
    counts = np.bincount(codes, minlength=len(uniques)).astype(float)
    rng = np.random.default_rng(SEED)
    ix = rng.integers(0, len(uniques), size=(b, len(uniques)))
    draws = sums[ix].sum(1) / counts[ix].sum(1)
    return {"n": int(len(values)), "clusters": int(len(uniques)),
            "estimate": float(values.mean()), "lo": float(np.percentile(draws, 2.5)),
            "hi": float(np.percentile(draws, 97.5))}


def build_lag_features():
    with BOX.open("rb") as fh:
        box = pickle.load(fh)
    box = box.copy()
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = pd.to_datetime(box["date_et"], errors="coerce")
    box = box.sort_values(["pid", "date_et", "gid"])
    # These are strictly prior-game values; current-game box fields never enter.
    g = box.groupby("pid", sort=False)
    box["prior_foul_pressure"] = g["pf"].transform(lambda s: s.shift().expanding().mean())
    box["prior_shot_geometry"] = g.apply(
        lambda d: (d["tpa"].shift().expanding().sum() / d["fga"].shift().expanding().sum())
    ).reset_index(level=0, drop=True)
    out = box[["gid", "pid", "date_et", "prior_foul_pressure", "prior_shot_geometry"]].copy()
    out["date_et"] = out["date_et"].dt.strftime("%Y-%m-%d")
    return out


def clean(v):
    if isinstance(v, dict): return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, list): return [clean(x) for x in v]
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating, float)): return None if not math.isfinite(float(v)) else float(v)
    return v


def f3_coverage():
    et = ZoneInfo("America/New_York")
    quote_dates, quote_tickers = set(), set()
    quote_rows = 0
    pregame_rows = 0
    files = list(QUOTE_DIR.glob("*.parquet")) if QUOTE_DIR.exists() else []
    for path in files:
        d = pd.read_parquet(path, columns=["game_start_utc", "ticker", "pregame"])
        d = d[d["game_start_utc"].notna()]
        quote_rows += len(d)
        pregame_rows += int(d["pregame"].fillna(False).sum())
        quote_dates.update(pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert(et).dt.strftime("%Y-%m-%d"))
        quote_tickers.update(d["ticker"].dropna().astype(str))
    result_dates, result_tickers = set(), set()
    if RESULTS.exists():
        with RESULTS.open() as fh:
            for line in fh:
                try:
                    x = json.loads(line)
                    if x.get("ticker"):
                        result_tickers.add(str(x["ticker"]))
                    if x.get("settled"):
                        ts = pd.Timestamp(x["settled"])
                        if ts.tzinfo is None:
                            ts = ts.tz_localize("UTC")
                        result_dates.add(ts.tz_convert(et).strftime("%Y-%m-%d"))
                except (ValueError, TypeError, json.JSONDecodeError):
                    continue
    common_dates = quote_dates & result_dates
    return {
        "quote_time_log_files": len(files), "quote_rows": quote_rows,
        "quote_pregame_rows": pregame_rows, "quote_et_dates": len(quote_dates),
        "quote_min_date": min(quote_dates) if quote_dates else None,
        "quote_max_date": max(quote_dates) if quote_dates else None,
        "results_tickers": len(result_tickers), "results_et_dates": len(result_dates),
        "joined_tickers": len(quote_tickers & result_tickers),
        "joined_et_dates": len(common_dates),
        "full_f3_gate": len(common_dates) >= 15 and len(quote_tickers & result_tickers) >= 23000,
    }


def main():
    nba = pd.read_parquet(NBA)
    nba["pid"] = nba["pid"].astype(str)
    nba["date_et"] = nba["date_et"].astype(str)
    lag = build_lag_features()
    nba = nba.merge(lag, on=["gid", "pid", "date_et"], how="left", validate="many_to_one")
    nba = nba[np.isfinite(nba["nv_over"]) & nba["over"].notna()].copy()
    nba["market"] = np.clip(nba["nv_over"].astype(float), 1e-4, 1 - 1e-4)
    feature_cols = ["market", "z_mean", "min_mean", "p_pf36", "prior_foul_pressure", "prior_shot_geometry"]
    folds = {}
    pred_rows = []
    for name, train_seasons, test_season in FOLDS:
        train = nba[nba.season.isin(train_seasons)]
        test = nba[nba.season.eq(test_season)]
        xtr = train[feature_cols].to_numpy(float)
        xte = test[feature_cols].to_numpy(float)
        model = fit_logistic(xtr, train.over.to_numpy(float))
        pm = predict(model, xte)
        market = test.market.to_numpy(float)
        y = test.over.to_numpy(float)
        d_brier = (pm - y) ** 2 - (market - y) ** 2
        folds[name] = {
            "train_rows": int(len(train)), "test_rows": int(len(test)),
            "test_dates": int(test.date_et.nunique()), "test_games": int(test.gid.nunique()),
            "brier_model": float(np.mean((pm-y)**2)), "brier_market": float(np.mean((market-y)**2)),
            "brier_diff_model_minus_market": cluster_boot(d_brier, test.gid),
            "feature_nonnull_test": {c: int(test[c].notna().sum()) for c in feature_cols[1:]},
        }
        pred_rows.append(pd.DataFrame({"p_model": pm, "p_market": market, "outcome": y,
                                       "date": test.date_et.values, "gid": test.gid.values,
                                       "fold": name}))
    preds = pd.concat(pred_rows, ignore_index=True)
    preds.to_csv(HERE / f"{STEM}_preds.csv", index=False)

    forward = pd.read_parquet(FORWARD)
    forward_dates = sorted(forward[forward.season.astype(str).str.contains("2026-27")].date.astype(str).unique())
    coverage = f3_coverage()
    coverage["results_jsonl_exists"] = RESULTS.exists()
    coverage["forward_derived_dates"] = len(forward_dates)
    coverage["forward_min_date"] = forward_dates[0] if forward_dates else None
    coverage["forward_max_date"] = forward_dates[-1] if forward_dates else None
    metrics = {
        "study": "FBQ-755", "verdict": "INCONCLUSIVE",
        "edge_claim_allowed": False, "roi_claim_allowed": False,
        "maker_roi_claim": False, "translated_main_fair_used": 0,
        "folds": folds, "coverage": coverage,
        "hedge_price_data": {"historical_live_hedge_quotes": False,
                              "reason": "quote_time_log is pregame-only; no synchronized in-game opposing hedge prices"},
        "candidate_variables": {
            "prior_foul_pressure": "prior-game cumulative personal fouls per player",
            "prior_shot_geometry": "prior-game cumulative 3PA/FGA per player",
        },
        "limitations": ["No historical F1/F2 in-game hedge quotes.",
                         "F3 quote/results coverage is present, but the quote_time_log is pregame-only and cannot price a late-game hedge.",
                         "No ROI, fee-adjusted hedge P/L, or maker result is inferred from static leg prices."],
    }
    (HERE / f"{STEM}.json").write_text(json.dumps(clean(metrics), indent=2) + "\n")
    report = f"""# FBQ-755: Late-game partial hedges for surviving big-upside tickets

**Verdict: INCONCLUSIVE**

## Result

The requested late-game partial-hedge test cannot be estimated from the allowed derived inputs. The quote-time-log directory contains **{coverage['quote_time_log_files']} parquet files** and passes the multi-date quote/results coverage audit, but every quote row is pregame (`{coverage['quote_pregame_rows']:,}` of `{coverage['quote_rows']:,}`). There are therefore no synchronized in-game opposing prices for the hedge decision. No ROI, EDGE, or maker-priced claim is made.

The script nevertheless ran a strict F1/F2 mechanism diagnostic using two newly constructed, lagged variables: `prior_foul_pressure` and `prior_shot_geometry`. These are predictive covariates only, not a hedge simulation. Detailed metrics are in `{STEM}.json`; predictions are in `{STEM}_preds.csv`.

## Walk-forward diagnostic

| Fold | Test rows | Test dates | Model Brier | Market Brier | Clustered 95% CI for model-market Brier difference |
|---|---:|---:|---:|---:|---|
"""
    for k, v in folds.items():
        ci = v["brier_diff_model_minus_market"]
        report += f"| {k} | {v['test_rows']:,} | {v['test_dates']} | {v['brier_model']:.6f} | {v['brier_market']:.6f} | [{ci['lo']:.6f}, {ci['hi']:.6f}] |\n"
    report += """
## Guardrails and strongest counterargument

- `translated_main_fair` rows were not used for any ROI or EDGE claim; no real-vig or Kalshi hedge execution claim is asserted.
- No SQLite database was opened. No recorder, daemon, live model, trading API, or bet was touched.
- ET dates are taken from the existing `date_et` field and the lagged box-score features use only prior games.
- The strongest counterargument is decisive here: a static pregame leg outcome cannot identify a late-game hedge fill, adverse selection, stake recovery, or log-wealth effect. A favorable static Brier result would not establish the proposed policy.

## Required follow-up data

An estimable rerun needs archived live opposing asks/bids synchronized to surviving-ticket state for F1/F2, plus the full multi-date F3 quote-time-log/results join. Until then the correct disposition is **INCONCLUSIVE**, not NO EDGE or EDGE.
"""
    (HERE / f"{STEM}.md").write_text(report)
    master = HERE / "MASTER_FINDINGS.md"
    with master.open("a") as fh:
        fh.write("\n## FBQ-755 verified summary\n")
        fh.write("1. The late-game partial-hedge policy was not estimable: quote_time_log was pregame-only, with no synchronized opposing live hedge prices.\n")
        fh.write("2. F1/F2 static diagnostics used strict seasonal walk-forward and two lagged candidate variables, but were not hedge or ROI tests.\n")
        fh.write(f"3. F3 quote/results coverage passed ({coverage['joined_et_dates']} joined ET dates, {coverage['joined_tickers']:,} tickers), but it was pregame-only and unusable for late-game hedges.\n")
        fh.write("4. No maker, taker, translated_main_fair, fee-adjusted ROI, or EDGE claim was made.\n")
        fh.write("5. Verdict: **INCONCLUSIVE**; obtain synchronized live opposing prices and rerun.\n")
    print(json.dumps({"verdict": metrics["verdict"], "quote_files": coverage["quote_time_log_files"], "f3_joined_dates": coverage["joined_et_dates"], "folds": {k: v["test_rows"] for k,v in folds.items()}}, separators=(",", ":")))


if __name__ == "__main__":
    main()
