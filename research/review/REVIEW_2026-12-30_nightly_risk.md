# Manager review — Risk — Dec 30, 2026

Reviewer: Nightly Reviewer, acting as manager under director Risk & Bankroll
Date: 2026-12-30 23:49 PT
Target: research/review/REVIEW_2026-12-30_nightly_risk.md

Checklist: research/review/ANALYSIS_REVIEW_CHECKLIST.md, sections 1-11.
Verdict: PASS WITH FIXES

Scope and limits: priority analyses below were checked against their contents and, where stated, source records. Every other listed document received a per-document documentation review. Agent37 ran keyword screening on 235 documents across departments; locally, the remaining documents were scanned for the same kinds of evidence. A missing keyword is only a documentation flag, not proof that a check was omitted, and not every checklist item applies to an operational note. The broad document-level entries are provisional: they do not recompute each result and do not approve live promotion. This nightly worker performed several review roles, so these are not fully independent human or separate-agent reviews.

## Checklist findings across this department
- Data: cash stake $57.47, return $475.76, realized profit $418.29 after the close correction. Five tickets held to settlement lost $12.48 combined.
- Statistics: 92/96 placed legs hit (95.8%), but four misses occurred in three games and repeated tickets shared exposure. Dec 29 was much worse.
- Rules and shadow: Dec 31 stake is $5. Nine BLOCK audits concerned duplicate NO exposure. Live auto-cash-out remains off; H9 has not met its promotion bar.

Each department must also meet sections 4-11 before promotion: sports causes for both taken and skipped outcomes, niche factors labeled as hypotheses, extrapolation to NBA, NFL, NHL, NCAAB, NCAAF and MLB, pool coverage, current leg rules, owned recommendations, and preregistered shadow-to-live criteria.

## Priority analyses

### research/cashout_thesis/RESULTS.md
- Verdict: PASS WITH FIXES
- Review: H9 is clearly shadow and lost $0.30 and $0.58 versus holding in the two backfills, so the bar is not met. Reused Dec 30 data make this descriptive. Keep live auto-cash-out off and require preregistered forward shadow results.
- Owner: Risk & Bankroll; fix: N-20261230-10

### research/loss_autopsy/autopsies/autopsy_2026-12-30.md
- Verdict: PASS WITH FIXES
- Review: Morning autopsy covers Dec 29 settlements despite its Dec 30 filename. Its reported autopsy-loader crash was fixed in a82a56070; full coverage still needs work.
- Owner: Risk & Bankroll; fix: N-20261230-12

### research/results_grading/preflight_audit_2026-12-30.md
- Verdict: PASS WITH FIXES
- Review: Correct only as an interim 3:20 PM PT report of three settled losses. Final tally is 23 tickets and +$418.29; use the nightly post-mortem for end of day.
- Owner: Risk & Bankroll; fix: N-20261230-11

## Document-by-document coverage

| Document | SHA-256 | Verdict | Evidence or missing documentation | Owner / action |
|---|---|---|---|---|
| research/bankroll_scaling/LEDGER.md | bdcd24c7c0 | PASS WITH FIXES | Documentation terms present; numerical claims not recomputed. | N-20261230-09; no new live promotion without independent recomputation. |
| research/bettor_society/DISTILLED_TRAITS.md | 45dd2f6fa6 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, pacific_time, holdout, confidence_interval, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/bettor_society/GOVERNMENT_RESULTS.md | a07d22108c | SENT BACK | Not found by text scan: source_rows, dedup, pacific_time, confidence_interval, sports_causes, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/bettor_society/PRESIDENTS.md | a617d00355 | SENT BACK | Not found by text scan: dedup, pacific_time, confidence_interval, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/bettor_society/ROUND2_RESULTS.md | 51497c5485 | SENT BACK | Not found by text scan: source_rows, dedup, pacific_time, confidence_interval, sports_causes, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/bettor_society/round3/ROUND3_RESULTS.md | b75c461230 | PASS WITH FIXES | Not found by text scan: dedup, pacific_time, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/cashout_thesis/RESULTS.md | 150ad3f428 | PASS WITH FIXES | See priority review above. | N-20261230-10 |
| research/forward_tracker/report_2026-12-30.md | 612cf4cf84 | SENT BACK | Not found by text scan: dedup, holdout, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/loss_autopsy/LESSONS.md | 73680975ef | SENT BACK | Not found by text scan: source_rows, holdout, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/loss_autopsy/MISS_PATTERNS.md | 14c33f54a2 | PASS WITH FIXES | Not found by text scan: owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/loss_autopsy/autopsies/autopsy_2026-12-30.md | 347eb936cb | PASS WITH FIXES | See priority review above. | N-20261230-12 |
| research/postmortem/CAUSAL_2026-12-30_v2.md | 1cef3523c6 | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_shadow_models.md | Retain existing review requirements. |
| research/results_grading/preflight_audit_2026-12-25.md | 7eee563e5b | PASS WITH FIXES | Not found by text scan: source_rows, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/results_grading/preflight_audit_2026-12-29.md | 43f7f74eb5 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/results_grading/preflight_audit_2026-12-30.md | c1f63ce297 | PASS WITH FIXES | See priority review above. | N-20261230-11 |

## Fix priority
Must fix before live: any sent-back analysis proposed for promotion, inconsistent probability fields, and unresolved existing FAIL reviews. Documentation-only fixes can follow, but remain recorded.
