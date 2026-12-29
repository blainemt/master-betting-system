# Paper-trial leg grading stopped after Nov 28; no model-covered leg outcomes since, while real tickets go out

Date: 2026-12-01 5:30 PM PT. Auditor: Blindspots Bot. Responsible: Codex Manager (resume or replace the leg grader), Results & Grading.

## Claim
The only stream that grades every model-covered leg against its ask is data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz. It has produced nothing after Nov 28 (last file leg_grades_20261129T1100PT.json.gz, covering 11-28). The 2026-11-29 day dir has candidates, tickets and grades.json (ticket-level) but no leg grades. 11-30 and 12-01 have no day dirs. Exp 89 (e7f06b08f) confirms the paper trial was "paused on purpose Nov 29". Meanwhile three real NBA parlays went out Dec 1 at 3:41 PM PT on cal_p from a calibration last re-fit on older data. Every forward test that needs leg-level hit vs ask is now unscoreable, including Exp 89's OOS look (needs ≥14 days, so at least Dec 13 if resumed today), the 70–90% bucket check in CURRENT 14, and per-market shrink for receipts.

## Evidence
- Directory listing (named path, no recursion): latest build script _build_day_v15.py (Nov 28 11:00), latest ledger update _ledger_update_20261129.py (Nov 29 11:00). No v16 build and no Nov 30/Dec 1 day dirs.
- Exp 89 inventory: "2026-11-29 has a day dir (grades.json ticket-level…) but no leg_grades_*.json.gz. 2026-11-30 and 2026-12-01 have no day dirs."

## Money at stake
Indirect. Each day without grades delays any evidence that the leg shrink (−2.1 pp, pass 15) or the cal blend is right, while real stakes go out daily. Confidence: **high** on the gap. The reason for the pause wasn't found in the repo.

## Concrete test / fix
1. Codex Manager: run a grade-only job, with no ticket building and no live writes, that writes leg_grades for 11-29, 11-30 and 12-01+. Use the existing _grade_day.py schema (ticker, side, ask, model_p, grade, actual) on frozen candidates. Missing frozen candidates for 11-30/12-01 is itself a finding: switch to the Exp 43 public S−2h candle substitute and label it as a different population.
2. Results & Grading: add a daily check that fails loudly when the newest leg_grades date is more than 1 day behind the latest settled slate.
