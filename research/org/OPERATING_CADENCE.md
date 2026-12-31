# Operating Cadence

All times PT. File-based; no new bots required. Minutes go in `research/org/minutes/`. If a meeting has nothing new, write a short minutes file anyway so the cadence is auditable.

## Daily standup: agent round table, 10:30 AM
Chair: Chief of Staff. Attendees: department directors.
Agenda:
1. Overnight results and grading status.
2. Morning ladder (9:30 AM) fills and issues.
3. Today's model-improvement work items (required in the morning brief).
4. Blockers and owners; queued tasks at risk of being lost.
5. Reviews pending manager sign-off.
Minutes: `standup_<YYYY-MM-DD>.md`.

## Nightly director reviews, 11:30 PM
Chair: each department director. Runs with the nightly recap and fix routine.
Agenda:
1. Deliverables finished today and their manager review verdicts.
2. Must-fix items open; send-backs issued.
3. Department KPIs vs targets.
4. Fix queue entries for this department: status and verification.
5. Plan for tomorrow.
Minutes: `director_<dept>_<YYYY-MM-DD>.md`.

## Weekly department team meetings, Sunday 8 PM
Chair: each director.
Agenda:
1. Week's results against department KPIs.
2. What worked, what missed, sports reasons.
3. Review verdicts and recurring gaps.
4. Next week's priorities and owners.
5. Recognition and improvement plans.
Minutes: `team_<dept>_<YYYY-MM-DD>.md`.

## VP review, Sunday 8 PM (after team meetings, before the board)
Chairs: VP Strategy & Research; VP Execution & Risk.
Agenda:
1. Strategy check: are we moving toward 75%+ main-line accuracy and near-perfect alt legs while widening the pool?
2. Cross-department dependencies.
3. Promotion decisions for shadow changes.
4. Escalations.
Minutes: `vp_strategy_<YYYY-MM-DD>.md`, `vp_execution_<YYYY-MM-DD>.md`.

## Board meeting, Sunday 8 PM
Agenda and scorecard: `research/org/BOARD_CHARTER.md`. Minutes: `board_<YYYY-MM-DD>.md`. The weekly system-docs refresh also runs Sunday evening.

## Monthly all-hands, first Sunday of the month
Chair: COO.
Agenda:
1. Month in review: accuracy, fills, P&L in dollars, bankroll.
2. Biggest model improvements and what drove them.
3. Company-wide lessons from post-mortems.
4. Recognition: top performers of the month.
5. Next month's goals.
Minutes: `allhands_<YYYY-MM-DD>.md`.

## Quarterly business review (QBR), first Sunday of Jan/Apr/Jul/Oct
Q1 2027 kickoff: Sunday Jan 3, 2027.
Agenda:
1. Quarter scorecard vs OKRs.
2. Holdout / forward results where a one-shot check was authorized.
3. Department OKRs for the next quarter.
4. Resource allocation: prepaid compute and research queues.
5. Risks and escalations.
Minutes: `qbr_<YYYY-Qn>.md`.

### Q1 2027 OKRs (draft for Jan 3)
- **Research:** 100% of studies logged in the multiple-testing ledger; at least 5 post-mortem-derived pregame features validated walk-forward; every study manager-reviewed.
- **Modeling:** main-line accuracy >= 75% in every sport that has enough games, with a plan for 80%; alt legs at the 85% floor >= 92% with the pool wider than Dec 30; every placed leg graded by an in-house model.
- **Trading/Execution:** 250x+ filled tickets on a regular basis, labels matching actual multiples, zero rule violations (floor, *PROT, side-first).
- **Risk:** every slate post-mortemed with the full 2x2 and sports reasons; grading within 1 hour of finals; bankroll growth week over week.
- **Data & Ops:** backups and mirror succeed every week; no lost queued tasks; Agent37 lanes kept busy.

## Minutes template
```
# <meeting type> <date>
Chair:
Attendees:
## Scorecard / KPIs
## Decisions
## Send-backs (item, reviewer, gaps, owner, due)
## Action items (owner, due)
## Escalations
```

## Incentives (performance bonuses for bots)
- Scorecard: `research/org/performance_scorecard.json`, updated Sundays by `python3 research/org/compute_scorecard.py`.
- Measures, per department and per bot: validated OOS accuracy lift, fixes shipped, legs added to the pool, P&L contribution, review pass rate.
- Attribution is by owner/lane names in commit messages, fix-queue owners, ledger study names and review files, because all commits share one git author.
- Rewards: top performers get first priority on prepaid compute (Agent37, Freebuff, Claude Duet) and research-queue slots; "Employee of the Week" is named in the board minutes.
- Underperformers (bottom of scorecard or repeated FAIL reviews) get a written improvement plan: `research/org/improvement_plans/<bot>_<YYYY-MM-DD>.md`.
- Metrics that cannot be measured from repo artifacts are marked null, never guessed.
