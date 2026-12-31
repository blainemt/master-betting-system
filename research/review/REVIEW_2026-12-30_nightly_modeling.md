# Manager review — Modeling — Dec 30, 2026

Reviewer: Nightly Reviewer, acting as manager under director Model Researcher
Date: 2026-12-30 23:49 PT
Target: research/review/REVIEW_2026-12-30_nightly_modeling.md

Checklist: research/review/ANALYSIS_REVIEW_CHECKLIST.md, sections 1-11.
Verdict: PASS WITH FIXES

Scope and limits: priority analyses below were checked against their contents and, where stated, source records. Every other listed document received a per-document documentation review. Agent37 ran keyword screening on 235 documents across departments; locally, the remaining documents were scanned for the same kinds of evidence. A missing keyword is only a documentation flag, not proof that a check was omitted, and not every checklist item applies to an operational note. The broad document-level entries are provisional: they do not recompute each result and do not approve live promotion. This nightly worker performed several review roles, so these are not fully independent human or separate-agent reviews.

## Checklist findings across this department
- Data and leakage: 40 of 97 placed legs recorded sharp probabilities at the leg level, while the separate gate supplied game-line model values. Auburn projection of 22 points is a model-integrity problem.
- Statistics: main-line success is concentrated in moneylines and confidence-selected subsets. Full coverage must be shown beside accuracy.
- Widening, rules and shadow status: expanding model coverage is preferred to new vetoes. R1 and R4 are shadow; R7 *PROT remains live. NCAAB forecast generation is restored.

Each department must also meet sections 4-11 before promotion: sports causes for both taken and skipped outcomes, niche factors labeled as hypotheses, extrapolation to NBA, NFL, NHL, NCAAB, NCAAF and MLB, pool coverage, current leg rules, owned recommendations, and preregistered shadow-to-live criteria.

## Priority analyses

### research/accel/ladder/REPLAY_ITEM6.md
- Verdict: SENT BACK
- Review: Uses Dec 28-30 holdout slates in a replay that proposes a promotion rule; label those results descriptive and do not select promotion from them. Widened 250x tickets reach roughly 272-300x estimated fills, but ticket-level hit rate remains rare. Extended Dec 30 morning legs hit only 24/29 (82.8%).
- Owner: Model Researcher; fix: N-20261230-03

### research/calibration/2026-12-30.md
- Verdict: PASS WITH FIXES
- Review: Morning report covers Dec 29: 668/757 = 88.2%, and 36 tickets reconcile to -$148.9960. It is not a final Dec 30 report; the nightly post-mortem supplies that.
- Owner: Model Researcher; fix: N-20261230-11

### research/main_line_75/FINDINGS.md
- Verdict: SENT BACK
- Review: 75% is reached mainly on full-coverage NCAAF moneylines and selected top-confidence subsets. NCAAF 77.4% versus market favorite 76.2% is only +1.2 pp. Do not report every sport and main line as meeting 75%; publish full-coverage near-50/50 spreads, totals and props for all six sports.
- Owner: Model Researcher; fix: N-20261230-01

## Document-by-document coverage

| Document | SHA-256 | Verdict | Evidence or missing documentation | Owner / action |
|---|---|---|---|---|
| research/accel/ACCEL_FINDINGS_2026-12-30.md | 4b15082994 | PASS WITH FIXES | Existing review: research/review/REVIEW_2026-12-30_accel.md | Retain existing review requirements. |
| research/accel/ladder/REPLAY_ITEM6.md | bd58c72bad | SENT BACK | See priority review above. | N-20261230-03 |
| research/accel/scoreboard/2026-12-26.md | f3863d007d | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/accel/scoreboard/2026-12-27.md | 72f091d335 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/accel/scoreboard/2026-12-28.md | cef5f721e0 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/accel/scoreboard/2026-12-29.md | 2eab7300d6 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/accel/scoreboard/2026-12-30.md | bdc28a5636 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/accel/scoreboard/2026-12-31.md | 15ed28774a | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/calibration/2026-12-30.md | 616536c761 | PASS WITH FIXES | See priority review above. | N-20261230-11 |
| research/calibration/2026-12-30_tables.md | 01a6d76132 | PASS WITH FIXES | Not found by text scan: pacific_time, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/leg_veto/CAUSAL_POSTMORTEM_2026-12-30.md | e3b4548d81 | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_causal.md | Retain existing review requirements. |
| research/leg_veto/FINDINGS_2026-12-30.md | 3d54baf77c | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_leg_veto.md | Retain existing review requirements. |
| research/live_game/NOTES_2026-12-30.md | ab56b21587 | PASS WITH FIXES | Not found by text scan: dedup, holdout, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/main_line_75/BETTOR_SOCIETY_SCOREBOARD.md | 51497c5485 | SENT BACK | Not found by text scan: source_rows, dedup, pacific_time, confidence_interval, sports_causes, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/main_line_75/FINDINGS.md | 1c58a20456 | SENT BACK | See priority review above. | N-20261230-01 |
| research/main_line_75/NEWS_LATENCY_TRIGGER_PROPOSAL.md | ae6518a935 | SENT BACK | Not found by text scan: source_rows, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/main_line_75/NEWS_SHADOW_PROMOTION_RULE.md | 6fddaf3284 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/main_line_75/SCOREBOARD.md | 3543f49751 | SENT BACK | Not found by text scan: dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/matchup_features/STATUS.md | 1c328e596e | PASS WITH FIXES | Not found by text scan: pacific_time, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/matchup_features/cos100_paid_feeds/RUN_2026-12-29.md | a323f8c9d9 | PASS WITH FIXES | Not found by text scan: dedup, holdout, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/matchup_features/cos100_paid_feeds/RUN_2026-12-30.md | 354bc6246f | PASS WITH FIXES | Not found by text scan: dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_605/PROMPT.md | 9368373b18 | SENT BACK | Not found by text scan: dedup, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_605/REPORT.md | f5ffa155d2 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_606/PROMPT.md | 35eed9539f | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_606/REPORT.md | 94716a4d01 | SENT BACK | Not found by text scan: sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_607/PROMPT.md | 5b166bca0d | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_607/REPORT.md | b682adb1b4 | PASS WITH FIXES | Not found by text scan: dedup, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_608/PROMPT.md | bb270d2e71 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_608/REPORT.md | e2f1c7c7f6 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_609/PROMPT.md | acf6dd7764 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_609/REPORT.md | 948ef93c13 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_610/PROMPT.md | 280e5bf894 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_610/REPORT.md | 7cd74f50b5 | SENT BACK | Not found by text scan: dedup, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_611/PROMPT.md | 852d182cde | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_611/REPORT.md | 304426fb6c | SENT BACK | Not found by text scan: dedup, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_612/PROMPT.md | bf2cc30196 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_612/REPORT.md | e5e9250830 | PASS WITH FIXES | Not found by text scan: owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_613/PROMPT.md | b625c66942 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_613/REPORT.md | 21a7d6157c | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_614/PROMPT.md | 615de7e046 | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_614/REPORT.md | e865a6051b | PASS WITH FIXES | Not found by text scan: owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_615/PROMPT.md | f9e2d43eab | SENT BACK | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_615/REPORT.md | 36db331ee3 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_616/PROMPT.md | 77476f045a | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_616/REPORT.md | f146f4b8e5 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_617/PROMPT.md | b4c9bf6729 | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_617/REPORT.md | 3d94be16dc | PASS WITH FIXES | Not found by text scan: dedup, sports_causes, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_618/PROMPT.md | 9a7d291d3b | PASS WITH FIXES | Not found by text scan: sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_618/REPORT.md | f6e5ea87c4 | PASS WITH FIXES | Not found by text scan: dedup, sports_causes, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_619/PROMPT.md | 09d61f3523 | PASS WITH FIXES | Not found by text scan: confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_continuous/round_619/REPORT.md | 74be5b242d | PASS WITH FIXES | Not found by text scan: dedup, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/model_release/RELEASES.md | 26429c59b0 | PASS WITH FIXES | Documentation terms present; numerical claims not recomputed. | N-20261230-09; no new live promotion without independent recomputation. |
| research/nba_specialist/2026-12-30_preslate_audit.md | 2efc105c94 | PASS WITH FIXES | Not found by text scan: holdout, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/nba_specialist/audit_2026-12-30/appendix_legs.md | c464914e1f | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/nba_specialist/forward_logger/POST_SLATE_2026-12-29.md | 01006cf470 | SENT BACK | Not found by text scan: dedup, holdout, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/nba_specialist/forward_logger/summary.md | af8dd8a022 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ncaaf_specialist/stale_line_checks.md | 93c8ed404d | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/nhl/daily_audit_2026-12-30.md | cac0ae1510 | PASS WITH FIXES | Not found by text scan: dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/shadow_hypotheses/HYPOTHESIS_TESTS_2026-12-30.md | e188e9de82 | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_shadow_models.md | Retain existing review requirements. |
| research/shadow_markets/SHADOW_MODELS_2026-12-30.md | 3e80bdf649 | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_shadow_models.md | Retain existing review requirements. |
| research/shadow_markets/SHADOW_MODELS_V2_2026-12-30.md | 63ef3f6e5f | SENT BACK | Existing review: research/review/REVIEW_2026-12-30_shadow_models.md | Retain existing review requirements. |
| research/telemetry/daily_tracker_2026-12-29.md | 610759b942 | SENT BACK | Not found by text scan: source_rows, holdout, confidence_interval, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/telemetry/daily_tracker_2026-12-30.md | 0b1ec99960 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |

## Fix priority
Must fix before live: any sent-back analysis proposed for promotion, inconsistent probability fields, and unresolved existing FAIL reviews. Documentation-only fixes can follow, but remain recorded.
