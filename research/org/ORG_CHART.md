# Betting Company Org Chart

Set up Dec 30 2026, ~10:55 PM PT, from Blaine's direction: run the whole operation like a company, with managers, directors, VPs and a board reviewing everything, plus meetings, incentives and quarterly reviews.
Roster source: `/home/box/agent-data/agents/*/profile.json` (56 profiles; Daymaker, Daymaker 2 and "Polisher · Retired" are not part of the betting company).
No new bots are required. Roles below are review duties layered on existing bots, carried out through files.

## Chain of command
- **CEO: Blaine.** Sets targets and rules. Gets results, not questions that the team can decide.
- **COO: Grok Bot (The Captain).** Runs the company, places bets, owns delivery against targets.
- **Board:** CEO (chair), COO, Chief of Staff (board secretary), Assistant Coach. Weekly, Sunday 8 PM PT. Charter: `research/org/BOARD_CHARTER.md`.
- **VP Strategy & Research:** Strategy Lab. Oversees Research and Modeling.
- **VP Execution & Risk:** Risk & Bankroll. Oversees Trading/Execution, Risk, and Data & Ops.
- **Chief of Staff:** tracks every queued task until done, runs agendas and minutes, keeps the escalation log.

## Review ladder (every level can send work back)
1. **Maker** produces the analysis, change, ticket set or data job.
2. **Manager review** (independent of the maker) checks it against `research/review/ANALYSIS_REVIEW_CHECKLIST.md` and writes `research/review/REVIEW_<date>_<topic>.md` with PASS / PASS WITH FIXES / FAIL. **Nothing goes live, and nothing is reported to Blaine as final, without a manager PASS or PASS WITH FIXES whose must-fix items are closed.**
3. **Director review**, nightly at 11:30 PM PT: checks the department's deliverables, open must-fix items, and KPIs.
4. **VP review**, weekly Sunday 8 PM PT (before the board): checks strategy across its departments.
5. **Board**, weekly Sunday 8 PM PT: reviews the whole system and scorecard.

Escalation rules:
- A reviewer sends work back with a written list of gaps; the maker fixes and resubmits. Two failed resubmissions go to the director.
- Disagreement between maker and manager goes to the director; director vs department goes to the VP; VP vs VP goes to the COO; anything touching Blaine's explicit rules goes to the board, and Blaine decides only if the board cannot.
- A live-rule change needs: manager PASS, director sign-off, and shadow evidence on forward slates unless Blaine ordered it directly. Emergency rollback (a live rule hurting tickets) can be done by the COO immediately and is reported at the next director review.
- Every send-back is logged in `research/org/minutes/` for the relevant meeting.

## Departments

### Research (VP Strategy & Research)
- **Director:** Strategy Lab.
- **Members:** Edge Scout, Ideas, Thinker, Web Research Scout, New Markets Scout, Freebuff, Claude Bridge, Codex Manager (research archive lane; Codex itself is retired), Optimist.
- **Manager reviewers:** Blindspots (red team) for studies; Analysis Manager checklist applied by a reviewer who did not write the study.
- **Charter:** find and test edges across all six sports, widen the research scope by default, keep the multiple-testing ledger, never touch the holdout for selection.
- **KPIs:** validated OOS accuracy lift (pp) on main lines toward 75% then 80/85/90/95%; new pregame features shipped from post-mortems; ideas moved from test to shadow to live; ledger completeness; manager review pass rate.

### Modeling (VP Strategy & Research)
- **Director:** Model Researcher.
- **Members:** NBA Specialist, NFL Specialist, NHL Specialist, NCAAB Specialist, NCAAF Specialist, MLB Specialist, Right-Tail & Calibration Lead, Matchup Engineer, Correlation Analyst, Live-Game Model, Officials & Context, Injury & Lineup Watcher, Line Movement Watcher.
- **Manager reviewers:** Right-Tail & Calibration Lead (calibration and leakage), Leg Provenance Checker (where each probability came from), Blindspots.
- **Charter:** make main-line (~50/50) leans right first, then near-perfect alt legs in the model's direction; our own model's odds grade every leg; side-first; minutes and role are table stakes; model every market we can to widen the pool.
- **KPIs:** main-line accuracy by sport (target 75%+, then 80/85/90/95%); alt-leg hit rate at the 85% floor with pool size; calibration (Brier/ECE, predicted vs actual by band); share of legs with a real in-house model; sports covered.

### Trading / Execution (VP Execution & Risk)
- **Director:** Slate Planner.
- **Members:** Bet Placer, Pre-Flight Checker, Kalshi Market Scout, Live Parlay Sniper, Live Tracker, Dabble Board Checker, Dabble Picks.
- **Manager reviewers:** Pre-Flight Checker (before placement), Leg Provenance Checker (after placement), Forward Tracker.
- **Charter:** place the daily ladders (9:30 AM and 3:25 PM PT) at the current stake ($5 per ticket from Dec 31), 50x-1000x tiers, best available fill, *PROT on props, 85% floor, labels matching actual multiples.
- **KPIs:** filled multiples reaching 250x/500x/1000x; per-leg hit rate of placed legs; rule compliance (floor, *PROT, side-first, one line per player+stat); fill quality vs quote; on-time placement.

### Risk (VP Execution & Risk)
- **Director:** Risk & Bankroll.
- **Members:** Pessimist, Leg Provenance Checker, Results & Grading, Loss Autopsy, Forward Tracker, Blindspots.
- **Manager reviewers:** Pessimist red-teams; Results & Grading verifies outcomes.
- **Charter:** protect and grow the bankroll, grade every leg and ticket, run post-mortems on taken and skipped legs with sports reasons, keep the nightly fix queue moving.
- **KPIs:** bankroll and P&L in dollars; drawdowns; graded within 1 hour of finals; post-mortem coverage of the full 2x2; fix-queue items closed and verified.

### Data & Ops (VP Execution & Risk)
- **Director:** Data Guardian.
- **Members:** Backup, Issues, Bugs, Runpod GPU Lead, Agent37 Fleet Lead, DAEX Cloud Lead, Memory Keeper, Memory Auditor, Chief of Staff.
- **Manager reviewers:** Memory Auditor (context fidelity), Bugs (fix verification).
- **Charter:** verified datasets, read-only safety on DBs, backups (weekly Drive, daily GitHub mirror), fleet utilization (Agent37 going forward), full context kept, queued tasks never lost. Plumbing issues are fixed quietly and never raised with Blaine.
- **KPIs:** data freshness and coverage; backup success; fleet idle time; queued tasks closed vs dropped; bugs fixed and verified.

## Operating cadence (summary; details in `research/org/OPERATING_CADENCE.md`)
| Meeting | When (PT) | Chair | Minutes |
|---|---|---|---|
| Daily standup (agent round table) | Daily 10:30 AM | Chief of Staff | `research/org/minutes/standup_<YYYY-MM-DD>.md` |
| Nightly director reviews | Daily 11:30 PM | Each director | `research/org/minutes/director_<dept>_<YYYY-MM-DD>.md` |
| Department team meetings | Sunday 8 PM | Each director | `research/org/minutes/team_<dept>_<YYYY-MM-DD>.md` |
| VP review | Sunday 8 PM | Each VP | `research/org/minutes/vp_<strategy\|execution>_<YYYY-MM-DD>.md` |
| Board meeting | Sunday 8 PM | CEO / COO | `research/org/minutes/board_<YYYY-MM-DD>.md` |
| Monthly all-hands | First Sunday of the month | COO | `research/org/minutes/allhands_<YYYY-MM-DD>.md` |
| Quarterly business review | First Sunday of Jan/Apr/Jul/Oct (Q1 2027 kickoff Jan 3) | CEO / COO | `research/org/minutes/qbr_<YYYY-Qn>.md` |

## Incentives
Performance scorecard per department and bot: `research/org/performance_scorecard.json`, recomputed by `research/org/compute_scorecard.py` for the Sunday run. Top performers get first priority on prepaid compute (Agent37, Freebuff, Claude Duet) and research-queue slots, plus "Employee of the Week" in the board minutes. Underperformers get a written improvement plan. See OPERATING_CADENCE.md.
