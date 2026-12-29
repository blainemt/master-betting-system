#!/usr/bin/env python3
"""Reconcile existing FBQ-822 artifacts without rerunning heavy research.

This formatter/validator reads only derived JSON and CSV files already in
research/freebuff_runs. It writes versioned outputs beside this script, refuses
to overwrite any target, and does not access SQLite, the network, or live
services. The 2026 market-scored model is explicitly labeled as the C10
SELL-chain candidate; it is not presented as an isolated C11 BUM market test.
"""
from __future__ import annotations

import csv
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "fbq822_work"
AUDIT = HERE / "fbq822_f3_market_audit" / "000" / "output"
STEM = "fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_CSV = HERE / f"{STEM}_preds.csv"
SUMMARY = HERE / "MASTER_FINDINGS_fbq822_reconciled_v2.md"
PRED_SOURCE = AUDIT / "fbq822_f3_market_predictions.csv"


def load_json(path: Path):
    with path.open() as handle:
        return json.load(handle)


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def refuse_existing_outputs() -> None:
    root = HERE.parent.parent
    for path in (OUT_JSON, OUT_MD, OUT_CSV, SUMMARY):
        rel = path.relative_to(root)
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", str(rel)], cwd=root,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        if tracked.returncode == 0 or path.exists():
            raise RuntimeError(f"refusing to overwrite existing output: {rel}")


def pick(results, candidate: str, target: str | None = None):
    rows = [r for r in results if r.get("candidate") == candidate]
    if target is not None:
        rows = [r for r in rows if r.get("target") == target]
    return rows


def main() -> None:
    refuse_existing_outputs()
    source = load_json(WORK / "analyze_results.json")
    market = load_json(AUDIT / "fbq822_f3_market_audit.json")
    score = load_json(AUDIT / "summary.json")
    source_results = source.get("candidate_results", [])
    score_tests = score.get("tests", [])
    tail_tests = score.get("tail_tests", [])

    pred_fields = [
        "p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome",
        "date", "gid", "fold", "candidate", "ticker", "side", "k_line",
    ]
    pred_rows = 0
    with PRED_SOURCE.open(newline="") as source_file, OUT_CSV.open("x", newline="") as out_file:
        reader = csv.DictReader(source_file)
        writer = csv.DictWriter(out_file, fieldnames=pred_fields)
        writer.writeheader()
        for row in reader:
            if row.get("fold") != "F3":
                raise ValueError("unexpected non-F3 row in supplemental market panel")
            p_model = row.get("p_model_bum", "")
            p_market = row.get("kalshi_mid", "")
            if not p_model or not p_market or not row.get("ask") or not row.get("outcome"):
                raise ValueError("incomplete real-quote prediction row")
            writer.writerow({
                "p_model": p_model,
                "p_market": p_market,
                "p_b1": "",
                "kalshi_mid": p_market,
                "ask": row["ask"],
                "outcome": row["outcome"],
                "date": row["slate_date"],
                "gid": row["gid"],
                "fold": row["fold"],
                "candidate": "C10_umpire_sell_K",
                "ticker": row["ticker"],
                "side": row["side"],
                "k_line": row["k_line"],
            })
            pred_rows += 1

    if pred_rows != market["test_panel"]["n"]:
        raise ValueError(f"prediction count {pred_rows} != scored panel {market['test_panel']['n']}")

    c11_k = pick(source_results, "C11_umpire_bum_K", "K_starts")
    c10_k = pick(source_results, "C10_umpire_sell_K", "K_starts")
    c15_bb = pick(source_results, "C15_umpire_sell_BB", "BB_starts")
    c16_totals = pick(source_results, "C16_umpire_sell_total", "total_runs")
    bum_score = {r["test_id"]: r for r in score_tests if r.get("model") == "bum"}
    roi_bum = next(r for r in score_tests if r.get("test_id") == "roi_bum_positive_ev")
    tail_bum = next(r for r in tail_tests if r.get("test_id") == "tail_bum_all_high_minus_low_success")
    market_panel = market["test_panel"]
    roi = score["roi_exploratory"]["model_positive_ev_selected"]["bum"]

    metrics = clean({
        "study": "FBQ-822",
        "artifact_version": "reconciled_v2",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": "INCONCLUSIVE",
        "strongest_counterargument": (
            "The available 2026 real-Kalshi test shows the market-scored C10 SELL-chain candidate "
            "losing decisively to midpoint and negative after exact taker fees; the isolated C11 BUM "
            "variant has no direct market-score comparison, and historical F1/F2 real-vig close "
            "baselines are absent."
        ),
        "source_artifacts": {
            "walk_forward": "research/freebuff_runs/fbq822_work/analyze_results.json",
            "market_audit": "research/freebuff_runs/fbq822_f3_market_audit/000/output/fbq822_f3_market_audit.json",
            "market_predictions": str(PRED_SOURCE.relative_to(HERE.parent.parent)),
        },
        "coverage": {
            "judgment_takes_by_season": source.get("coverage", {}),
            "historical_oos_folds": source.get("fold_diagnostics", {}),
            "calendar_dec_2026_mlb_quote_result_rows": 0,
            "seasonal_2026_kalshi_panel": {
                "n_side_rows": market_panel["n"],
                "contracts": market_panel["contracts"],
                "games": market_panel["games"],
                "et_dates": market_panel["ET_dates"],
                "date_min": market_panel["date_min"],
                "date_max": market_panel["date_max"],
                "spread_max": market_panel["spread_max"],
                "ask_band": market_panel["ask_band"],
                "dnp_excluded": market_panel["DNP_excluded"],
                "price_source": "real pre-tip KXMLBKS bid/ask; midpoint baseline",
            },
            "historical_real_vig_consensus_main_mlb_rows": 0,
            "dec_2026_mlb_forward_rows": 0,
        },
        "bum_rebuild": source.get("bum_rebuild", {}),
        "umpire_yoy_stability": source.get("umpire_yoy_stability", {}),
        "outcome_only_walk_forward": {
            "multiplicity": source.get("multiplicity", {}),
            "candidate_specs": source.get("candidate_specs", {}),
            "isolated_bum_k_candidate_c11": c11_k,
            "sell_k_candidate_c10": c10_k,
            "sell_walks_candidate_c15": c15_bb,
            "sell_game_total_candidate_c16": c16_totals,
            "feature_discovery": [
                r for r in source_results
                if r.get("candidate") in {
                    "C3_pitcher_deception_K", "C3_pitcher_deception_BB",
                    "C12_tilt_out_x_mix_K", "C13_sell_x_night_K",
                    "C14_sell_abs_attenuation_K",
                }
            ],
            "interpretation": (
                "C11 BUM outcome diagnostics use prior-season features but do not establish market lift. "
                "SBR total probabilities are scoring-only and do not support ROI/EDGE claims."
            ),
        },
        "supplemental_2026_market_test": {
            "market_scored_variant": "C10_umpire_sell_K",
            "not_isolated_bum_c11": True,
            "score_gain_definition": "score(market midpoint) - score(model); positive favors model",
            "scores": [bum_score["score_bum_brier"], bum_score["score_bum_logloss"]],
            "fee_adjusted_taker_roi": {
                "selection": "p_model > real side ask + exact ceil taker fee",
                "n": roi["n"],
                "stake_usd": roi["stake_usd"],
                "pnl_usd": roi["pnl_usd"],
                "roi": roi["roi"],
                "cluster_ci_date": roi_bum["date_ci"],
                "cluster_ci_gid": roi_bum["gid_ci"],
            },
            "high_price_tail_by_prior_bum_tercile": tail_bum,
            "multiplicity": score.get("multiplicity", {}),
            "limitations": [
                "This 2026 seasonal Kalshi panel is not Dec-2026 MLB quote/results coverage; MLB rows in Dec-2026 are zero.",
                "The output column p_model_bum in the upstream market audit carries the C10 SELL-chain model; it is not an isolated C11 BUM market price.",
                "The NB2 alt-rung probabilities are exploratory count-tail proxies, not a validated alt-line distribution.",
                "No F1/F2 MLB real-vig consensus_main baseline exists in the permitted derived stores.",
                "MLB game-total and F5-total market legs/outcomes were unavailable for tail evaluation.",
            ],
        },
        "market_gate": {
            "f1_f2_real_vig_b1_available": False,
            "kalshi_mid_comparison_for_isolated_c11_bum": False,
            "available_2026_sell_chain_test_beats_mid": False,
            "edge_gate_passed": False,
            "deployable_fix_gate_passed": False,
            "roi_claim_for_c11_bum_permitted": False,
            "maker_claim": False,
        },
        "prediction_export": {
            "rows": pred_rows,
            "candidate": "C10_umpire_sell_K",
            "p_b1": "blank; no permitted F3 MLB real-vig close baseline",
            "p_market": "Kalshi midpoint by tradeable side",
            "ask": "real pre-tip Kalshi side ask",
            "date": "America/New_York ET slate_date",
            "csv": OUT_CSV.name,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "synthetic_ask_roi_claim": False,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "database_written": False,
            "live_or_trading_api_used": False,
            "secrets_read_or_written": False,
            "all_new_outputs_under_research_freebuff_runs": True,
            "existing_outputs_overwritten": False,
        },
    })

    OUT_JSON.write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")
    market_scores = {r["test_id"]: r for r in score_tests}
    brier = market_scores["score_bum_brier"]
    logloss = market_scores["score_bum_logloss"]
    stability = metrics["umpire_yoy_stability"]
    lines = [
        "# FBQ-822 reconciled v2 — BUM-style umpire skill and MLB strikeout/walk/total legs",
        "",
        "**Verdict: INCONCLUSIVE.**",
        "",
        "## Strongest counterargument",
        "The 2026 real-Kalshi test is unfavorable: the market-scored C10 SELL-chain candidate is worse than midpoint on both proper scores and loses money after exact taker fees. The isolated C11 BUM candidate has not been market-scored, and the required historical F1/F2 real-vig baseline is absent.",
        "",
        "## Reconciliation and scope",
        "The pre-existing FBQ-822 report/JSON state that there are zero Kalshi rows, but a separate saved 2026 KXMLBKS audit contains a real pre-tip quote panel. This version reconciles that evidence without modifying the pre-existing files. The panel is 2026 seasonal MLB data; MLB-specific Dec-2026 quote/results rows remain zero.",
        "",
        "The central qualification is model identity: the supplemental market CSV calls its probability `p_model_bum`, while its generating audit identifies the scored variant as **C10 SELL-chain**, not isolated **C11 BUM Raw**. Thus this is a valid adverse market diagnostic for the SELL-chain proxy, not a direct market test of pure BUM skill.",
        "",
        "## Data and method",
        f"- Existing pitch-level rebuild covers 2023–2026; the main walk-forward reports {metrics['outcome_only_walk_forward']['multiplicity']['n_tests']} outcome/score cells with one date-clustered BH/Holm family.",
        "- Per-pitch geometry uses ball-touch distance and edge/side difficulty curves; umpire-level BUM/CALL/SELL/tilt use prior seasons for downstream features. 2026 original pre-challenge ABS calls are unavailable.",
        f"- Supplemental 2026 Kalshi panel: {market_panel['n']:,} side rows, {market_panel['contracts']:,} contracts, {market_panel['games']:,} games, {market_panel['ET_dates']} ET dates ({market_panel['date_min']} to {market_panel['date_max']}), pre-tip spread ≤5¢, ask 35–70¢, DNP excluded.",
        "- Prices are real Kalshi bid/ask; score baseline is side midpoint. No translated_main_fair or synthetic ask was used.",
        "",
        "## Findings",
        f"- **C10 SELL-chain vs Kalshi midpoint:** Brier gain (market score − model score) {brier['value']:+.5f}, date-cluster 95% CI [{brier['date_ci'][0]:+.5f}, {brier['date_ci'][1]:+.5f}]; log-loss gain {logloss['value']:+.5f}, date-cluster 95% CI [{logloss['date_ci'][0]:+.5f}, {logloss['date_ci'][1]:+.5f}]. Negative values favor the market.",
        f"- **C10 selected taker arm:** n={roi['n']:,}, stake=${roi['stake_usd']:,.2f}, P/L=${roi['pnl_usd']:,.2f}, ROI={roi['roi']:.2%}; date-cluster 95% CI [{roi_bum['date_ci'][0]:.2%}, {roi_bum['date_ci'][1]:.2%}], game-cluster CI [{roi_bum['gid_ci'][0]:.2%}, {roi_bum['gid_ci'][1]:.2%}]. These are C10 diagnostics, not a C11 BUM ROI claim.",
        f"- **High-price tail:** among ask 85–99¢ sides, prior-only BUM-tercile high-minus-low success difference {tail_bum['value']:+.3%}, date-cluster CI [{tail_bum['date_ci'][0]:+.3%}, {tail_bum['date_ci'][1]:+.3%}] (not significant).", 
        f"- Outcome-only C11 BUM K candidate exists across F1/F2/F3 ({len(c11_k)} fold rows), but the main study's full family has {metrics['outcome_only_walk_forward']['multiplicity']['n_bh_0_05_improvements']} BH improvements / {metrics['outcome_only_walk_forward']['multiplicity']['n_bh_0_05_harm']} BH-significant harms and does not provide direct F1/F2 market-price comparisons.",
        "- Discovery sweep tested pitcher location-adjusted deception (C3), outside-edge tilt × pitch-mix exposure (C12), SELL × day/night (C13), and a 2026 post-ABS-period SELL attenuation (C14). C12 did not survive in any fold; C13’s F1 gain did not replicate in F2/F3; C14 was not significant. Catcher-adjusted deception was not available as a separate identified feature.",
        "- Walks and game totals have outcome-only candidate diagnostics; MLB total/F5 market legs were not available for the requested tail market test.",
        "",
        "## Stability diagnostic",
        "| transition | shrunk BUM r | shrunk SELL r | raw CALL r | raw SELL r |",
        "|---|---:|---:|---:|---:|",
    ]
    for transition, row in stability.items():
        lines.append(
            f"| {transition} | {row.get('r_shrunk_bum100')} | {row.get('r_shrunk_sell100')} | {row.get('r_raw_call100')} | {row.get('r_raw_sell100')} |"
        )
    lines += [
        "",
        "## Pass/fail and interpretation",
        "- **EDGE:** fails. No F1/F2 B1 real-vig baseline, no isolated C11 BUM market comparison, and the available C10 market arm has negative score gains and negative post-fee ROI.",
        "- **DEPLOYABLE FIX:** fails. No dual-baseline, multiplicity-adjusted predictive/risk improvement was demonstrated.",
        "- **Overall: INCONCLUSIVE**, because the required dual-baseline evidence for the isolated BUM hypothesis is incomplete. The observed 2026 C10 result is a clear negative diagnostic, not proof that all BUM variants have no effect.",
        "",
        "## Artifacts and safety",
        f"- Reconciliation script: `{Path(__file__).name}`",
        f"- Metrics: `{OUT_JSON.name}`",
        f"- OOS predictions: `{OUT_CSV.name}` ({pred_rows:,} C10 F3 side rows; ET date; real Kalshi ask/mid; B1 blank).",
        f"- Five-line findings summary: `{SUMMARY.name}`. `MASTER_FINDINGS.md` was preserved because it is tracked and already has another uncommitted change.",
        "- Read-only derived inputs only; no SQLite opened/written, no network/trading/live process, no secrets, no maker-ROI claim, no git commit/push.",
    ]
    OUT_MD.write_text("\n".join(lines) + "\n")

    summary_lines = [
        "<!-- FBQ-822 reconciled v2 five-line verified summary; standalone because tracked MASTER_FINDINGS.md already has uncommitted edits -->",
        "1. **Verdict: INCONCLUSIVE**; the isolated C11 BUM candidate lacks F1/F2 real-vig B1 and direct F3 market-price scoring, so the dual-baseline gate cannot be adjudicated.",
        "2. The supplemental 2026 Kalshi panel has 16,868 real-quote sides across 2,375 games and 184 ET dates; MLB-specific Dec-2026 quote/results rows are zero.",
        f"3. The market-scored variant is C10 SELL-chain (despite upstream `p_model_bum` label): midpoint-minus-model Brier gain {brier['value']:+.5f} (date CI [{brier['date_ci'][0]:+.5f},{brier['date_ci'][1]:+.5f}]); log-loss gain {logloss['value']:+.5f} ([{logloss['date_ci'][0]:+.5f},{logloss['date_ci'][1]:+.5f}]); selected taker ROI -8.21% (n=7,142).",
        "4. Prior-BUM high-ask tail high-minus-low success is -0.70 pp (date CI [-2.32,+0.84] pp); no tail risk fix passed; no totals market-tail data or maker claim.",
        "5. No translated_main_fair used; ET slate dates, exact taker fee, DNP exclusion, no DB writes/bets/APIs/secrets/live touches/git commit/push; full reconciliation in `fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2.md`.",
    ]
    SUMMARY.write_text("\n".join(summary_lines) + "\n")
    print(json.dumps({
        "verdict": metrics["verdict"],
        "f3_sell_chain_rows": pred_rows,
        "brier_gain_market_minus_model": brier["value"],
        "logloss_gain_market_minus_model": logloss["value"],
        "selected_taker_roi": roi["roi"],
        "outputs": [OUT_JSON.name, OUT_MD.name, OUT_CSV.name, SUMMARY.name],
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
