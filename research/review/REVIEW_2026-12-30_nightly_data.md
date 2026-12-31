# Manager review — Data & Ops — Dec 30, 2026

Reviewer: Nightly Reviewer, acting as manager under director Data Guardian
Date: 2026-12-30 23:49 PT
Target: research/review/REVIEW_2026-12-30_nightly_data.md

Checklist: research/review/ANALYSIS_REVIEW_CHECKLIST.md, sections 1-11.
Verdict: PASS WITH FIXES

Scope and limits: priority analyses below were checked against their contents and, where stated, source records. Every other listed document received a per-document documentation review. Agent37 ran keyword screening on 235 documents across departments; locally, the remaining documents were scanned for the same kinds of evidence. A missing keyword is only a documentation flag, not proof that a check was omitted, and not every checklist item applies to an operational note. The broad document-level entries are provisional: they do not recompute each result and do not approve live promotion. This nightly worker performed several review roles, so these are not fully independent human or separate-agent reviews.

## Checklist findings across this department
- Data integrity: NCAAB forecast failed from 12:30 AM PT onward until the hard-link fix; fresh output contains 60 games. Source files were unchanged.
- Freshness: empty NCAAB injury data was reported as ok; gold-table PASS labels omit lag. Process-green status does not guarantee useful output.
- leakage: all new feature tables need pregame timestamps. Holdout outcomes may be stored for description but must not feed tuning.

Each department must also meet sections 4-11 before promotion: sports causes for both taken and skipped outcomes, niche factors labeled as hypotheses, extrapolation to NBA, NFL, NHL, NCAAB, NCAAF and MLB, pool coverage, current leg rules, owned recommendations, and preregistered shadow-to-live criteria.

## Priority analyses

### research/availability/2026-12-31.md
- Verdict: PASS WITH FIXES
- Review: Useful named absences and official NBA source, but latest update is 6:03 PM PT Dec 30. Refresh before both Dec 31 ladders; an unavailable source must remain unknown.
- Owner: Data Guardian; fix: N-20261230-06

## Document-by-document coverage

| Document | SHA-256 | Verdict | Evidence or missing documentation | Owner / action |
|---|---|---|---|---|
| research/availability/2026-12-30.md | 7ecf719b74 | PASS WITH FIXES | Not found by text scan: dedup, holdout, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/availability/2026-12-31.md | 4065aecdeb | PASS WITH FIXES | See priority review above. | N-20261230-06 |
| research/bugs/local_bug_hunt_20261230.md | 323604ab11 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, pacific_time, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/LANES.md | 1e5a7cd298 | PASS WITH FIXES | Not found by text scan: dedup, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-833.md | d24741db41 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-834.md | 86268d991a | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-835.md | d469873bad | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-836.md | abdbf4280d | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-969.md | c2be26af31 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-971.md | defcf522fa | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-972.md | 49148c7b75 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-973.md | 97656f6dda | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-974.md | 1872d3343a | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-975.md | 10fe58e56f | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-976.md | 69bb313878 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-977.md | 92de4bc948 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-978.md | a09333f578 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-979.md | 26ec05c969 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-980.md | 76b9094400 | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-981.md | a539c0803d | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-CLA-985.md | c2746f323a | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-bet_check_10am-20261230-1000.md | 84f76beb80 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-daily_round_table-20261230-1030.md | 0f348e7e46 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-edge_research-20261230-0615.md | 04d4341ec1 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-strategy_lab-20261230-1130.md | ab35271ae0 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-top_bets_prep-20261230-0900.md | f1740b0d84 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/daex_cloud/dispatched/00_LLMR-web_research-20261230-0830.md | 66554109f4 | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/data_arch/reports/nba_shot_science_and_trends.md | bbea655572 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, confidence_interval, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/BLAINE_INSTRUCTIONS.md | ae45907446 | SENT BACK | Not found by text scan: holdout | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/CONTEXT_GRAPH.md | 91e706b426 | PASS WITH FIXES | Not found by text scan: source_rows, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/FORGOTTEN.md | 048b16cbc2 | PASS WITH FIXES | Not found by text scan: source_rows, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/MEMORY_SERVICE.md | 359e40d7ab | SENT BACK | Not found by text scan: source_rows, dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/REPEATED_AS_NEW.md | 03dfdb629e | SENT BACK | Not found by text scan: source_rows, dedup, holdout, confidence_interval, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/TOP_RULES_FOR_GROK.md | c450e85d53 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/memory/memory_bench_results.md | fcca155162 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, confidence_interval, sports_causes, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/DRIVE_OFFLOAD.md | 8ad3a59d3e | PASS WITH FIXES | Not found by text scan: source_rows, dedup, pacific_time, holdout, confidence_interval, sports_causes, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/FORGOTTEN_ENFORCEMENT.md | 7ecb05c79e | PASS WITH FIXES | Not found by text scan: source_rows, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/GB208_87_sweet_spot_dry_run.md | ac8ff3f30d | SENT BACK | Not found by text scan: source_rows, dedup, sports_causes, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/PROGRESS_VELOCITY.md | e7bd1a299d | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, sports_causes, taken_and_skipped, shadow_live, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/redteam/RUNBOOK.md | 6d2c61ba89 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, taken_and_skipped | N-20261230-09; no new live promotion without independent recomputation. |
| research/ops/usage_pacing.md | 326f5c5266 | PASS WITH FIXES | Not found by text scan: source_rows, dedup, holdout, confidence_interval, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |
| research/runpod_gpu/batch22_nba_prop_model_report.md | c4c5de24c3 | PASS WITH FIXES | Not found by text scan: dedup, pacific_time, taken_and_skipped, owner | N-20261230-09; no new live promotion without independent recomputation. |

## Fix priority
Must fix before live: any sent-back analysis proposed for promotion, inconsistent probability fields, and unresolved existing FAIL reviews. Documentation-only fixes can follow, but remain recorded.

## Additional priority review: research/data_arch/alerts/dq_status.md
- Verdict: SENT BACK
- Review: All six gold tables are marked PASS, but NBA, NCAAB, NFL, NHL and NCAAF end on Dec 28 as of Dec 30 17:50 PT. MLB ending in September 2025 is off-season. Separate structural validity from freshness.
- Owner: Data Guardian; fix: N-20261230-06.
