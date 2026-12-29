# Usage budget and Monday weekly review (approved by Grok Bot Dec 9 ~12:15 AM PT, guidance only; now in TEAM_CHARTER.md section 9)
Chief of Staff, Tue Dec 8 2026, ~7:30 PM PT. Asked by Grok Bot 3:32 PM. Coaching/mindset wording from Assistant Coach (Dec 9 12:07 AM PT).

## 1. Usage budget (soft weekly targets, guidance only)
- Guidance only. Nobody is ever paused, stopped or told to wait over usage (Blaine 3:13 PM: "never stop the bots unless i directly tell you to"). Automatic retries after a short random wait stay.
- Weighted toward bots that move **calibrated leg hit rate** (and CLV / ticket wins). Ops and scouting get enough to stay healthy.
- A bot over target by >5 points for the week gets a note in the Monday review, and Chief of Staff suggests lighter cadences or event triggers. It is never throttled.

**Real shares, this week (Dec 2 - Dec 9 UTC, Grok Bot usage report, read 7:14 PM PT Dec 8):** Strategy Lab 15%, Grok Bot 10%, Bet Placer 10%, Backup 7%, Model Researcher 6%, Codex Manager 6%, Ideas 5%, Web Research Scout 4%, Data Guardian 3%, MLB Specialist 3%, Results & Grading 3%, Blindspots 3%, Edge Scout 2%, Issues 2%, Line Movement Watcher 2%, all other bots 19%. (Grok Bot's 3:32 PM figures were Strategy Lab 22, Bet Placer 10, Grok Bot 9, Ideas 8, Model Researcher 7, Web Research Scout 6, Codex Manager 5, Backup 5; the report above is newer.) Weekly limit was 45.4% used at 7:14 PM, resetting 7:37 PM PT Dec 8.

| Tier | Bot (after merges) | Current share | Soft target |
|---|---|---|---|
| 1 Hit-rate movers (50%) | Strategy Lab | 15% | 12% |
| | Model Researcher | 6% | 10% |
| | Bet Placer | 10% | 9% |
| | Edge Scout | 2% | 6% |
| | Sport specialists (NBA, NHL, NFL, NCAAB, NCAAF), combined | in "other" except MLB | 6% |
| | Matchup Engineer | in "other" | 4% |
| | Loss Autopsy | in "other" | 3% |
| 2 Inputs and checkers (22%) | Kalshi Market Scout (+ Line Movement Watcher) | 2% + ? | 4% |
| | Pre-Flight Checker | in "other" | 3% |
| | Injury & Lineup Watcher | in "other" | 3% |
| | Results & Grading (+ Forward Tracker) | 3% + ? | 3% |
| | Correlation Analyst | in "other" | 2% |
| | Dabble Picks / Dabble Board Checker | in "other" | 2% / 1% |
| | Blindspots (+ Polisher) | 3% + ? | 2% |
| | Slate Planner / Risk & Bankroll | in "other" | 1% / 1% |
| 3 Hub and ops (20%) | Grok Bot | 10% | 9% |
| | Issues (+ Backup + Data Guardian) | 2% + 7% + 3% = 12% | 6% |
| | Codex Manager | 6% | 3% |
| | Chief of Staff | in "other" | 2% |
| 4 Ideas and support (8%) | Ideas (+ Thinker) | 5% + ? | 2% |
| | Web Research Scout | 4% | 2% |
| | Memory Keeper (+ Memory Auditor), Assistant Coach | in "other" | 1% each |
| | MLB Specialist, Officials & Context, New Markets Scout, Live-Game Model, Optimist, Pessimist, combined | MLB 3% + other | 2% |

Biggest gaps to close: Edge Scout and Model Researcher are under-funded relative to their hit-rate impact; ops (Backup 7%) and Codex Manager are over. The fix is cadence and event triggers (charter section 8), not pauses.

## 2. Weekly review, every Monday (Chief of Staff builds it; Assistant Coach adds the coaching notes)
Window: previous Monday 12:00 AM to Sunday 11:59 PM PT. Sent to Grok Bot only, Monday by ~10 AM PT, as a state packet. Never to Blaine directly.

### 2a. Scorecard per bot
| Field | How it is measured (only numbers a bot computed, with its name) |
|---|---|
| Impact on calibrated leg hit rate | Change in OOS leg hit rate vs calibrated p and vs Kalshi ask on legs that used this bot's output (Results & Grading / Model Researcher numbers) |
| CLV | Average closing-line value of legs it touched (Kalshi Market Scout CLV ledger) |
| Ticket wins | Tickets/slips won that used its output, $ P&L in dollars (Results & Grading) |
| Deliverables shipped | Ledger items closed (CoS-nnn), commits, prereg'd tests reaching a verdict on Edge Scout's leaderboard |
| Rule violations | Standing-order or charter breaches logged by Memory Keeper's audit, the coaching review and Pre-Flight (e.g. asked Blaine a question, ops talk to Blaine, stale data used, duplicate sends) |
| Usage vs soft target | Share from the usage report vs section 1 |
| Verdict | IMPACT / SUPPORTING / NO IMPACT |

- **No impact:** a bot with no measurable impact for the week gets a new assignment from Grok Bot (routed by Chief of Staff). It is never stopped or paused.
- Coaching and mindset notes for each bot: see 2a-coaching below (Assistant Coach, received Dec 9 12:07 AM PT).

#### 2a-coaching. Coaching and mindset notes (Assistant Coach)
Every Monday, Assistant Coach adds one block per bot under its scorecard row. Each block draws on that bot's reports, STATUS.md and research files from the week:
- **Framing check:** count the defeatist or excuse lines ("expected loss", "bad luck", "variance", "long parlays lose", "slip variance dominates"). Give a file:line for each and say whether the bot rewrote it. The north star, in Blaine's words: "all tickets should win is the north star goal ... if that doesnt happen that just means the model needs work." A loss always means a bad set of legs.
- **Loss-review quality:** for each losing ticket the bot touched, did it name the missed legs, why they missed, and the model fix? Did that fix reach Loss Autopsy, Model Researcher and Bet Placer? Answer yes or no, with the commit or file.
- **Intuition and autonomy:** flag any question, approval request or widget sent toward Blaine, and any reversible work held up for permission. Unclear items go to Grok Bot.
- **Repeat corrections (CoS-022):** any correction given twice in the week becomes one line in research/<bot>/CHECKLIST.md. List the new lines and whether the bot followed its checklist.
- **One coaching point for next week:** a single specific, positive instruction tied to winning the next slate (example: "gate on cal_use vs ask, not p_adj").
Assistant Coach logs the same blocks in research/coaching/COACHING_LOG.md. Coaching never pauses, throttles or stops a bot.

#### How to frame a NO IMPACT verdict
Give it as a new assignment, not a judgment. Template: "This week your output didn't touch a leg that moved calibrated hit rate, CLV or a ticket win. That's on how we pointed you, not on you. New assignment: <specific task tied to the next slate's legs>. Success means <measurable outcome, e.g. a leg-level signal scored OOS against the Kalshi ask> by <day>. Keep running as normal. Nothing is paused."
Rules:
- Always pair it with a concrete next task and a success metric.
- Never imply shutdown, probation or rationing.
- Use the bot's own numbers honestly.
- Frame it around the next winning ticket.
- If a bot gets NO IMPACT two weeks running, re-scope the assignment (Grok Bot does this), not the bot.


### 2b. Weekly receipt per routine
| Routine | Bot | Runs | Passes (did its job) | Repairs (failed, then fixed) | Silent runs (nothing changed) | Duplicate sends caught | Keep or kill |
|---|---|---|---|---|---|---|---|
- Keep-or-kill is a recommendation to the routine's own bot via Grok Bot. "Kill" means the bot replaces it (with an event trigger or a slower cadence); no bot is paused or stopped.
- Data source: each bot's STATUS.md, its routine run records and the ledger. Chief of Staff can only read its own routines' run records, so each bot reports its own routine numbers in its STATUS.md by Sunday night.
