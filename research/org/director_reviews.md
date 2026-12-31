# Director reviews

## 2026-12-30 23:49 PT — Research
- Director: Strategy Lab (nightly worker acting in this role)
- Verdict: PASS WITH FIXES
- Coverage: 141 documents; 0 had an existing manager review. Review: research/review/REVIEW_2026-12-30_nightly_research.md. Verdicts: {"PASS WITH FIXES": 31, "SENT BACK": 110}.
- Checklist: reviewed data integrity, holdout/leakage, statistics and correlation, sports causes, taken and skipped outcomes, niche factors, cross-sport applicability, widening, current rules, ownership, and shadow versus live.
- Findings: Three transferred research routines produced no reports; they were requeued to Freebuff, where they were still waiting at 23:46 PT. The loss-autopsy loader now reads 405 tickets, up from crashing entirely, but still misses many winning and cash-out tickets. Existing causal findings remain failed for promotion. Priority next: independent deep review of sent-back analyses and confirmation that requeued reports arrive.
- Action: N-20261230-09, N-20261230-10 in research/ops/nightly_fix_queue.md.

## 2026-12-30 23:49 PT — Modeling
- Director: Model Researcher (nightly worker acting in this role)
- Verdict: PASS WITH FIXES
- Coverage: 63 documents; 6 had an existing manager review. Review: research/review/REVIEW_2026-12-30_nightly_modeling.md. Verdicts: {"PASS WITH FIXES": 35, "SENT BACK": 28}.
- Checklist: reviewed data integrity, holdout/leakage, statistics and correlation, sports causes, taken and skipped outcomes, niche factors, cross-sport applicability, widening, current rules, ownership, and shadow versus live.
- Findings: The main bottleneck is accuracy on true main lines and coverage of modeled markets. Auburn projected at 22 points scored 61. Sixty-two of 97 placed legs had a logged leg probability below the ask even though the separate acceptance gate passed. Both paths must preserve one canonical model probability. Reject any claim that 75% has been achieved across every sport based on selected moneyline results.
- Action: N-20261230-01, N-20261230-02, N-20261230-03 in research/ops/nightly_fix_queue.md.

## 2026-12-30 23:49 PT — Trading/Execution
- Director: Slate Planner (nightly worker acting in this role)
- Verdict: PASS WITH FIXES
- Coverage: 17 documents; 0 had an existing manager review. Review: research/review/REVIEW_2026-12-30_nightly_trading.md. Verdicts: {"PASS WITH FIXES": 17}.
- Checklist: reviewed data integrity, holdout/leakage, statistics and correlation, sports causes, taken and skipped outcomes, niche factors, cross-sport applicability, widening, current rules, ownership, and shadow versus live.
- Findings: Only 37 distinct markets passed the reconstructed gate near 9:30 AM PT and again near 3:25 PM PT. All 23 fills were below their original multiplier targets; the highest was 23.43x. Execution audit was regenerated for all 23 fills. Morning schedule and $5 stake drift were corrected. Next: replace individual legs that fail final checks and add modeled markets.
- Action: N-20261230-04, N-20261230-08 in research/ops/nightly_fix_queue.md.

## 2026-12-30 23:49 PT — Data & Ops
- Director: Data Guardian (nightly worker acting in this role)
- Verdict: PASS WITH FIXES
- Coverage: 42 documents; 0 had an existing manager review. Review: research/review/REVIEW_2026-12-30_nightly_data.md. Verdicts: {"PASS WITH FIXES": 15, "SENT BACK": 27}.
- Checklist: reviewed data integrity, holdout/leakage, statistics and correlation, sports causes, taken and skipped outcomes, niche factors, cross-sport applicability, widening, current rules, ownership, and shadow versus live.
- Findings: NCAAB forecasts were restored: 60 games for Dec 31 and Jan 1. Fleet supervisor now detects the live Freebuff daemon without duplicate restart attempts. At 23:44 PT all 36 daemons were reported green, but several heartbeats were old and DAEX had errors. Next: verify empty injury feeds and refresh lagging feature tables before 9:30 AM PT.
- Action: N-20261230-06, N-20261230-07 in research/ops/nightly_fix_queue.md.

## 2026-12-30 23:49 PT — Risk
- Director: Risk & Bankroll (nightly worker acting in this role)
- Verdict: PASS WITH FIXES
- Coverage: 15 documents; 1 had an existing manager review. Review: research/review/REVIEW_2026-12-30_nightly_risk.md. Verdicts: {"PASS WITH FIXES": 9, "SENT BACK": 6}.
- Checklist: reviewed data integrity, holdout/leakage, statistics and correlation, sports causes, taken and skipped outcomes, niche factors, cross-sport applicability, widening, current rules, ownership, and shadow versus live.
- Findings: Realized Dec 30 profit was $418.29 on $57.47 staked. The profit came with concentrated exposure: three morning tickets lost $7.49 on the same Auburn game, and nine placed tickets had duplicate-exposure BLOCK audits. Stake schedule now starts at $5 on Dec 31. H9 remains shadow and live auto-cash-out remains off.
- Action: N-20261230-05, N-20261230-11, N-20261230-12 in research/ops/nightly_fix_queue.md.
