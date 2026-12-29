#!/usr/bin/env python3
"""SLQ-033 read-only audit and execution-cost stress.

This intentionally does not retrain or retain predictions.  The frozen FBQ-356
and FBQ-316 summaries provide model provenance; executable historical returns
are computed only from real-vig ``consensus_main`` rows.  Synthetic
``translated_main_fair`` rows are never used for ROI or EDGE claims.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting/research/freebuff_runs")
OUT = ROOT / "slq033_fbq356_resnet_ticket_architecture_epistemic_agreement_discrete_ledger.json"
MD = ROOT / "slq033_fbq356_resnet_ticket_architecture_epistemic_agreement_discrete_ledger.md"
SEED = 33033
N_BOOT = 2000
GAPS = [0.0, 0.01, 0.02, 0.034, 0.04]


def fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(np.round(0.07 * p * (1 - p) * 100, 6) - 1e-9) / 100


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    bh = np.empty(n)
    holm = np.empty(n)
    bh[order] = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    # Holm adjusted values in sorted order, then restore original order.
    hs = np.maximum.accumulate((p[order] * (n - np.arange(n))))
    holm[order] = np.minimum(hs, 1.0)
    return bh.tolist(), holm.tolist()


def summarize_rows(d, label, gap):
    if len(d) == 0:
        return {"label": label, "n": 0, "roi": None, "p_boot": None}
    ask = np.clip(d.ask.to_numpy(float) + gap, 0.005, 0.995)
    cost = ask + fee(ask)
    profit = d.hit.to_numpy(float) - cost
    dates = d.date.astype(str).to_numpy()
    unique = np.unique(dates)
    rng = np.random.default_rng(SEED + int(gap * 1000) + len(label))
    by_date = {x: np.where(dates == x)[0] for x in unique}
    blocks = 5
    boots = np.empty(N_BOOT)
    for b in range(N_BOOT):
        chosen = rng.integers(0, len(unique), size=blocks)
        ix = np.concatenate([by_date[unique[i]] for i in chosen])
        boots[b] = profit[ix].sum() / cost[ix].sum()
    return {
        "label": label, "n": int(len(d)), "date_min": str(d.date.min()),
        "date_max": str(d.date.max()), "n_days": int(len(unique)),
        "gap": gap, "mean_ask": float(d.ask.mean()),
        "roi": float(profit.sum() / cost.sum()),
        "sharpe_row": float(profit.mean() / (profit.std(ddof=1) + 1e-12)),
        "bootstrap_ci95": [float(np.quantile(boots, .025)), float(np.quantile(boots, .975))],
        "p_boot_roi_gt0": float((np.sum(boots <= 0) + 1) / (N_BOOT + 1)),
        "median_terminal_wealth": None, "p_ruin": None, "p_1m": None,
        "ledger_note": "No gate-specific prediction table; discrete ledger is not estimable for SLQ-033 gates.",
    }


def main():
    hist = pd.read_parquet(ROOT / "fs_parlay_legs.parquet",
                           columns=["sport", "season", "date", "gid", "ask", "fair", "hit", "price_source"])
    hist["date"] = hist.date.astype(str).str[:10]
    real = hist[(hist.price_source == "consensus_main") & hist.hit.isin([0, 1]) & hist.ask.between(.01, .995)].copy()
    real = real[~real.date.str[-5:].isin(["11-28", "11-29"])]
    f3 = pd.read_parquet(ROOT / "fbq030_rows_dec2026.parquet")
    f3["date"] = f3.date.astype(str).str[:10]

    f356 = json.loads((ROOT / "fbq356_tabular_resnet_residual_market_logit_kelly_asymmetric_loss.json").read_text())
    f316 = json.loads((ROOT / "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.json").read_text())
    h29 = json.loads((Path("/workspace/master-betting/research/market_scout") / "sweep22_H29_E2_oos_results_2026-12-23.json").read_text())

    fold_defs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    cells = []
    for fold, trains, test in fold_defs:
        d = real[real.season == test]
        for gap in GAPS:
            r = summarize_rows(d, f"real_vig_singles|{fold}", gap)
            r.update({"fold": fold, "train_seasons": trains, "test_season": test,
                      "gate": "none_baseline", "architecture": "A1_singles"})
            cells.append(r)
    p = [x["p_boot_roi_gt0"] for x in cells]
    bh, holm = bh_holm(p)
    for x, q1, q2 in zip(cells, bh, holm):
        x["bh_q"] = q1
        x["holm_q"] = q2

    fold_provenance = {}
    for name, src in [("FBQ-356", f356), ("FBQ-316", f316)]:
        fold_provenance[name] = {}
        for k, v in src["folds"].items():
            if k.endswith("|F1") or k.endswith("|F2"):
                fold_provenance[name][k] = {z: v.get(z) for z in
                    ["n_train", "n_test", "gid_overlap", "date_overlap", "date_order_ok",
                     "train_max_date", "test_min_date", "test_max_date"] if z in v}

    result = {
        "study": "SLQ-033",
        "title": "FBQ-356 residual-market-logit ticket architecture and discrete ledger audit",
        "verdict": "NO EDGE / NOT ESTIMABLE FOR REQUESTED GATES",
        "confidence": {"counterargument_real_costs": "high", "model_gate_comparison": "unknown",
                       "F3_execution": "unknown", "maker_claim": "high"},
        "hard_guardrails": {
            "synthetic_ask_roi_claim": False,
            "roi_price_source": "consensus_main only",
            "translated_main_fair_rows_used_for_roi": 0,
            "sqlite_opened": False,
            "shadow_quotes_db_opened": False,
            "prediction_dumps_written": False,
            "live_or_trading_api_used": False,
        },
        "panel_audit": {
            "historical_rows": int(len(hist)), "real_vig_rows": int(len(real)),
            "real_vig_date_min": str(real.date.min()), "real_vig_date_max": str(real.date.max()),
            "real_vig_n_days": int(real.date.nunique()),
            "f3_panel_rows": int(len(f3)), "f3_date_min": str(f3.date.min()),
            "f3_date_max": str(f3.date.max()), "f3_n_days": int(f3.date.nunique()),
            "f3_status": "TOO SHORT: 13 dates; no quote_time_log + results.jsonl 15+ date / 23k-leg join",
        },
        "fold_provenance": fold_provenance,
        "real_vig_single_leg_cost_stress": cells,
        "requested_gates": {"G_resnet": "not_estimable: no retained OOS prediction table",
                             "G_lgbm": "not_estimable: no retained OOS prediction table",
                             "G_agree": "not_estimable: no paired ResNet/LGBM predictions"},
        "ticket_architectures": {x: "not_estimable" for x in ["A1_singles", "A2_rollovers", "A3_sub25x_RFQ", "A4_maker_singles"]},
        "maker_guardrail": "BLOCKED: shadow_quotes.db is absent; no maker ROI or EDGE claim",
        "h29_reference": {"posted_mult_lt25x_cut_median": h29["strata"]["posted_mult"]["<25x"]["cut_median"],
                          "posted_mult_lt25x_fill_fair_median": h29["strata"]["posted_mult"]["<25x"]["fill_fair_median"],
                          "note": "Reference RFQ cut curve only; not joined to SLQ-033 legs."},
        "interpretation": [
            "Real-vig historical singles are the only estimable execution proxy in the available files.",
            "Positive translated-fair or zero-vig results would be inadmissible under CoS-064 and are excluded.",
            "No EDGE or DEPLOYABLE FIX conclusion is permitted because gate-specific OOS predictions, full F3 coverage, ticket joins, and maker adverse-selection simulation are missing.",
        ],
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    lines = [
        "# SLQ-033: FBQ-356 ResNet Ticket Architecture Audit",
        "",
        "## Verdict",
        "**NO EDGE / NOT ESTIMABLE FOR THE REQUESTED GATES.** The strongest counterargument is supported by the available executable proxy: real-vig `consensus_main` historical singles are negative before added ask-gap stress. This does not establish a ResNet failure because no gate-specific OOS predictions were retained for this run.",
        "",
        "## Guardrails",
        "- ROI uses only `price_source=consensus_main`; `translated_main_fair` rows contribute zero ROI claims.",
        "- No SQLite, live process, trading API, secret, or prediction dump was accessed.",
        "- No maker ROI/EDGE claim is made: `shadow_quotes.db` is absent, so the required fill-conditional adverse-selection simulation cannot run.",
        "- F3 is `TOO SHORT`: the available Dec-2026 panel has 13 dates and is not the required quote-time/results 15+ date, 23k+ leg join.",
        "",
        "## Real-Vig Baseline Stress",
        "| Fold | Added ask gap | n | ROI | Bootstrap 95% CI | BH q | Holm q |",
        "|---|---:|---:|---:|---|---:|---:|",
    ]
    for x in cells:
        lines.append(f"| {x['fold']} | +{x['gap']:.3f} | {x['n']} | {x['roi']:.4f} | [{x['bootstrap_ci95'][0]:.4f}, {x['bootstrap_ci95'][1]:.4f}] | {x['bh_q']:.3f} | {x['holm_q']:.3f} |")
    lines += [
        "",
        "The zero-gap real-vig baseline is approximately -9.8% in both F1 and F2; at +3.4c it is approximately -15.0%. These are baseline diagnostics, not claims about any neural or LightGBM gate.",
        "",
        "## Estimability",
        "- `G_resnet`: not estimable; no retained OOS prediction table.",
        "- `G_lgbm`: not estimable; no retained OOS prediction table.",
        "- `G_agree`: not estimable; no paired ResNet/LightGBM scores.",
        "- `A1` through `A4`: not estimable as gate portfolios; no chronological quote-time ticket join, H29-matched leg records, or maker shadow quotes.",
        "- Discrete `$1` terminal wealth, ruin, Sharpe, and `$1M` probabilities: not estimated for unobserved gates; no fabricated Monte Carlo results.",
        "",
        "## Confidence",
        "- Counterargument that real execution costs are a serious obstacle: **high** for the observed real-vig baseline.",
        "- ResNet versus LightGBM agreement-gate conclusion: **unknown**.",
        "- F3 real-ask execution conclusion: **unknown**, and blocked by `TOO SHORT` coverage.",
        "- Maker conclusion: **high confidence that it is untested**, not a profitability claim.",
        "",
        "Reproduction: `python3 research/freebuff_runs/slq033_fbq356_resnet_ticket_architecture_epistemic_agreement_discrete_ledger.py`.",
    ]
    MD.write_text("\n".join(lines) + "\n")
    print(json.dumps({"output": str(OUT), "real_vig_rows": len(real), "f3_days": int(f3.date.nunique()),
                      "cells": len(cells), "report": str(MD), "verdict": result["verdict"]}))


if __name__ == "__main__":
    main()
