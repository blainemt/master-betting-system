# W4 — Evidence dashboards and pending classification

Completed 2026-10-28. Local changes only; no orders, secrets, paid API requests, grading writes, or mass voids.

- `/calibration`: saved model reliability supports both iteration artifact schemas; buckets, sport, and market details show N, prediction, hit rate, Wilson interval and explicit insufficient-data states. Existing 89% source/timing cohorts remain separate. Unders now includes sport/market breakdown and eligibility progress. No hit rates invented; no artifacts regenerated.
- `/paper`: each angle shows remaining settled entries to 200, directional CLV sample size, ties, missing closes, CLV confidence interval, ROI interval and review status. Exact existing GO gates and cluster requirements are explained; script/module commands identify the implementation. Existing saved CLV scorecard remains separate from angle-specific evidence.
- `/status`: added offline next-step commands for model reliability, 89% buckets, CLV and pending review.
- [Pending classification](../../grading/PENDING_CLASSIFY_2026-10-28.md): read-only 17:01:29 UTC snapshot, 8,934 logged pending rows. Future: MLB 131, NBA 6,351, NFL 145, NHL 2,269 (8,896 total). Existing NFL Oct 23 audit accounts for 38 more and was not re-investigated. No additional stuck final rows, no confirmed DNP/void evidence. Counts can grow with concurrent recording.

Validation: `SCHEDULER=0 python3 -m pytest -q tests/test_ui_evidence_dashboard.py tests/test_status_page.py tests/test_evidence_pages.py tests/test_unders_tracking.py tests/test_paper_leads.py` — **26 passed**. Includes evidence routes with network/spend functions blocked and missing-data behavior. Scoped diff whitespace check passed.

Operator scripts: [model reliability](../../../scripts/model_reliability.py), [CLV report](../../../scripts/clv_report.py), [89% refresh](../../cal89/refresh.py). These were referenced, not run; pages remain read-only. The currently saved official-model iteration artifact has zero graded legs and therefore displays insufficient data. Historical 89% and forward unders samples use their own existing evidence sources; these cohorts are not interchangeable or additive.

Commit limitation: attempted scoped `git add` and local commit, but both failed with `Unable to create .git/index.lock: Read-only file system`. The environment grants read-only access to `.git`; no commit was created and nothing was pushed. Source and report files remain available for the coordinating worker to commit.
