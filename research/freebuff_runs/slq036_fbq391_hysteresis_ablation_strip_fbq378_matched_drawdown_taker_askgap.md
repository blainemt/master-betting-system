# SLQ-036 — FBQ-391 Hysteresis Ablation & Matched-Drawdown Audit

> **Strongest counterargument:** A2's asymmetric hysteresis does beat A0 in the headline slice, but its Sharpe is below the nearest drawdown-matched ConstKelly in both folds; meanwhile A3 adds family-significant Sharpe in many cells, so the tail module is not uniformly dead weight. The pooled F1/F2 price cache is mixed-provenance and cannot support an aggregate real-vig ROI/EDGE claim.

## Verdict

**NOT A DEPLOYABLE FIX (high confidence on the paired F1/F2 gate).** No A2 cell beats both A0 and its matched-drawdown ConstKelly(k*) with positive paired CIs and full-family BH q<=0.05 in both folds. The full Dec-2026 quote-time/results panel is available and passes coverage (53,206 settled binary legs across 18 ET slate dates); that is a coverage audit, not a policy-specific F3 return test.

## Study design

- S1-S4 cache: 35,900 F1 tickets over 189 ET slate dates; 52,543 F2 tickets over 186 ET slate dates.
- 3,000 paired circular 5-date paths; 1,000 path-bootstrap draws; horizons 365/730 days. Exact taker/maker cent-rounded fee formulae; $1 minimum and integer contracts.
- Factorial: A0 independent Kelly; A1 tail-only; A2 UP40/DN20 + ConstKelly scaling, no tail module; A3 same as A2 plus tail module. A2/A3 share the same 3-win combo-rollover mechanics. ConstKelly(k*) is selected by closest p95 max drawdown from the registered k sweep.
- H29 cut stress applies SLQ-028 empirical H_M1_emp median cuts by posted payout-multiple bucket to rollover combos. This is a declared pricing sensitivity proxy, not a reconstruction of posted RFQ fills.
- Price provenance is mixed: S1 uses the constructed p_entry+3.95c ask proxy; S3/S4 use constructed product-ask RFQ proxies; S2 inherits the parent ask field without independent source-level re-audit. Aggregate historical ledger outputs are therefore not real-vig ROI or EDGE claims. The real-Kalshi F3 coverage audit is reported separately.
- Strata include date_min/date_max/n_days/n in JSON; strata below 14 dates are flagged TOO SHORT.

## Real-Kalshi F3 coverage (separate audit)

- Joined quote-time snapshots to settled `results.jsonl` by ticker; the derived audit stores ET `slate_date` after converting `game_start_utc` from UTC to America/New_York. Coverage: 53,206 settled binary leg-sides, 26,678 tickers, 18 ET dates (2026-12-03..2026-12-22); thresholds 15 dates / 23,000 legs: PASS.
- Source audit inputs: 464 snapshot parquet files and `research/freebuff_runs/fbq404_work/f3_audit.parquet`; `results.jsonl` present=True; joined counts agree with the parent audit=True.
- The narrower FBQ-391 forward artifact has 7,609 legs across 13 dates; SLQ-036 uses the separate full-panel coverage audit above and does not treat the narrow subset as full F3.
- No F3 policy-specific zero-refit return is used to promote A2. The F3 panel validates coverage and exposes real asks separately; it is not pooled into historical proxy-ledger estimates.

## Headline paired contrast slice (taker/base, B0=$10, cap=$1,000, 730d)

| Fold | Contrast | Metric | Diff | Paired CI95 | qBH | qHolm | k* | DD-match gap |
|---|---|---|---:|---|---:|---:|---:|---:|
| F1 | A2-A0 | mean_logw | +2.0507 | [+1.6293, +2.4760] | 4.64e-21 | 9.05e-18 |  |  |
| F1 | A2-A0 | sharpe | +0.1842 | [+0.1352, +0.2358] | 3.52e-13 | 7.37e-10 |  |  |
| F1 | A3-A2 | mean_logw | +0.0809 | [+0.0420, +0.1217] | 7.91e-05 | 0.185 |  |  |
| F1 | A3-A2 | sharpe | +0.0353 | [+0.0288, +0.0422] | 3.29e-27 | 6.11e-24 |  |  |
| F1 | A2-ConstKelly(k*) | mean_logw | +3.2457 | [+2.8435, +3.6756] | 2.41e-54 | 4.01e-51 | 0.2 | 0.06971138886160888 |
| F1 | A2-ConstKelly(k*) | sharpe | -0.8977 | [-0.9639, -0.8325] | 1.02e-145 | 1.34e-142 | 0.2 | 0.06971138886160888 |
| F2 | A2-A0 | mean_logw | +0.2426 | [+0.0762, +0.4249] | 0.0163 | 1 |  |  |
| F2 | A2-A0 | sharpe | +0.2010 | [+0.1708, +0.2314] | 5.43e-36 | 9.7e-33 |  |  |
| F2 | A3-A2 | mean_logw | +0.0061 | [-0.0031, +0.0179] | 0.463 | 1 |  |  |
| F2 | A3-A2 | sharpe | +0.0387 | [+0.0361, +0.0416] | 3.56e-178 | 4.36e-175 |  |  |
| F2 | A2-ConstKelly(k*) | mean_logw | +0.3404 | [+0.1594, +0.5313] | 0.000649 | 1 | 0.75 | 0.0017532653666785247 |
| F2 | A2-ConstKelly(k*) | sharpe | -0.1581 | [-0.1911, -0.1252] | 3.05e-19 | 6.08e-16 | 0.75 | 0.0017532653666785247 |

## Exact reproduction

- Headline reproduction under maker/base/B0=$10/cap=$1,000/730d: PASS against FBQ-391 records using absolute tolerance <0.005 on mean_logw, Sharpe, and P(ruin).
- Headline comparison rows failing tolerance: 0 of 6. Full compact per-fold deltas are in the JSON.
- Reproduction policy check: 0 headline row(s) remain outside tolerance. Out-of-tolerance policy/fold pairs: none.

## Primary gates and interpretation

- A2 candidates satisfying A2>A0 and matched ConstKelly(k*) on paired mean log-wealth and Sharpe with CI lower bound >0 and full-family BH q<=0.05 in F1 and F2: 0 candidate cell(s). The F3 panel-size gate passes, but does not substitute for an F3 policy return test.
- A3-A2 on mean_logw/Sharpe: 655 significant positive, 142 significant non-positive, and 403 unresolved under full-family BH; Holm counts are 567 positive and 121 non-positive. The tail module is not safely deletable across this tested grid.
- Nearest-grid matched-drawdown gaps (p95 maxDD): A2 median=0.0020, p95=1.0000, max=1.0000 (163/600 >1pp); A3 median=0.0025, p95=1.0000 (167/600 >1pp). Large gaps remain explicit and are not described as close matches.
- Every paired family p-value receives both BH and Holm correction. Cell-level estimates and adjusted tests are in the JSON.
- Maker-fee rows are descriptive fee-sensitivity simulations. No maker ROI, maker edge, or maker deployability conclusion is made; SLQ-036 did not run a fill-conditional shadow-quote adverse-selection simulation.

## Confidence

- **High:** no A2 cell satisfies the paired F1/F2 baseline and matched-drawdown gate after full-family BH correction; therefore the preregistered deployable-fix condition fails.
- **Moderate:** F1/F2 relative ablation estimates, conditional on the inherited mixed-price stream cache and stated H29 combo-pricing proxy.
- **Unknown:** A2 policy-specific performance on the full real-Kalshi F3 panel and maker fill selection; this report performs coverage validation but makes no F3 policy-return or maker-fill claim.

## Artifacts

- Script: `freebuff_runs/slq036_fbq391_hysteresis_ablation_strip_fbq378_matched_drawdown_taker_askgap.py`
- JSON: `freebuff_runs/slq036_fbq391_hysteresis_ablation_strip_fbq378_matched_drawdown_taker_askgap.json`
- Report: `freebuff_runs/slq036_fbq391_hysteresis_ablation_strip_fbq378_matched_drawdown_taker_askgap.md`
