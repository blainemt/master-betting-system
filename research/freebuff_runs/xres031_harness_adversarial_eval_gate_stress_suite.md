# XRES-031 Adversarial Eval & Stress-Gate Retrospective Audit

- Paired studies audited: **13**
- Latest paired studies requested: **10**; required named studies added if outside that window.
- Quantitative OOS stress runs: **not evaluated** in this retrospective because no separate eligible OOS trade/leg ledgers were supplied.
- False-positive / false-negative rates: **not estimable**; there is no independent historical truth-label set.
- Result JSON: `xres031_harness_adversarial_eval_gate_stress_suite.json`

## Historical scorecard

| Study | Integrity | Quantitative stress | Disposition | Key reason |
|---|---|---|---|---|
| FBQ-335 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| FBQ-370 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| FBQ-371 | FAIL | NOT EVALUABLE | FAIL | reference_integrity: baseline/challenger row-count equality is absent; exact Kalshi fee formula is not evidenced. |
| FBQ-394 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| FBQ-400 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| fbq429_market_logit_evt_skellam_tail_and_discrete_min_edge_frontier | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| SLQ-027 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| SLQ-030 | FAIL | NOT EVALUABLE | FAIL | reference_integrity: baseline/challenger row-count equality is absent; exact Kalshi fee formula is not evidenced. |
| SLQ-031 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| SLQ-035 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| SLQ-040 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed. |
| SLQ-041 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed.; reference_integrity: baseline/challenger row-count equality is absent; exact Kalshi fee formula is not evidenced. |
| SLQ-043 | FAIL | NOT EVALUABLE | FAIL | split_and_leakage: explicit train_seasons and test_seasons are missing or could not be parsed.; reference_integrity: baseline/challenger row-count equality is absent; exact Kalshi fee formula is not evidenced. |

## Detector results

Counts are descriptive gate outcomes, not FP/FN rates.

| Detector | Pass | Fail | Unknown |
|---|---:|---:|---:|
| multiplicity_and_survival_bias | 0 | 0 | 13 |
| protected_db_and_live_hygiene | 13 | 0 | 0 |
| reference_integrity | 1 | 4 | 8 |
| split_and_leakage | 2 | 11 | 0 |

## CLI integration

1. After an experiment writes its result JSON, run this verifier as a separate process:
2. python3 /workspace/master-betting/research/freebuff_runs/xres031_eval_stress_gate.py /workspace/master-betting/research/freebuff_runs/<result>.json --script /workspace/master-betting/research/freebuff_runs/<experiment>.py --output /workspace/master-betting/research/freebuff_runs/<result>_stress_gate.json
3. For empirical stress tests, provide the full OOS candidate universe as JSON/JSONL/CSV with price_source=kalshi_ask or consensus_main, binary outcome, price, date/slate_date, game_id/gid, selected (true/false), and season. The selected flag is required for a meaningful permutation null.
4. For any Dec-2026 F3 evaluation, the result JSON must also record dec2026_f3_coverage with n_dates>=15, n_legs>=23000, source_files containing both quote_time_log and results.jsonl, and timezone=America/New_York; raw UTC timestamps are converted to ET slate dates before clustering.
5. Never pass translated_main_fair/fair-only prices for performance metrics. Maker ROI requires a separate fill-conditional shadow_quotes.db simulation and is withheld by this harness.

## Gate semantics

HOLD means missing evidence, not a clean study. PASS_INTEGRITY_ONLY does not assert an edge or survival of quantitative stress gates.

Price eligibility is explicit: `translated_main_fair`, fair-only, and unspecified prices never produce ROI/edge metrics. Kalshi fee stress uses `ceil(rate*p*(1-p)*100)/100`. Maker-priced ROI remains withheld until a fill-conditional adverse-selection simulation is supplied.
