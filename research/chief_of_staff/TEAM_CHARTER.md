# Bot team charter (Chief of Staff), Tue Dec 8 2026, 3:04 PM PT

Applies to every bot on Blaine's betting team. BLAINE_STANDING_ORDERS.md always wins over this charter.
All times are Pacific (PT). Items marked "proposed" are my suggested times, not stated in the standing orders.

## 1. Org chart: one owner per area

| Bot | Owns (only this) | Hands off to |
|---|---|---|
| Grok Bot (main) 041a0dab-dbbb-4af6-927e-23848804a48a | Hub: takes Blaine's asks, sets priorities, gets every result, talks to Blaine | routes asks through Chief of Staff |
| Chief of Staff | Open-items ledger (research/chief_of_staff/OPEN_ITEMS.md), chasing, routing, ~2h digests, this charter | Grok Bot |
| Edge Scout | Edge discovery. Owns research/edge_scout/LEADERBOARD.md, the one scoreboard of edge theories across all markets. Owns the thin-markets theory (E1), combo maker cut (E2) and late-news lag (E3). Drives each theory to an OOS verdict | Strategy Lab (experiments), Kalshi Market Scout (pricing/depth data for E1/E2), Line Movement Watcher (E3, CLV) |
| Strategy Lab | Experimental testing of strategies and ideas (preregistered experiments, paper only). Reports results to Edge Scout for the verdict | Edge Scout |
| Kalshi Market Scout (absorbs Line Movement Watcher, Dec 8 7 PM) | Kalshi pricing, depth, drift and quote capture, plus steam, opening/closing prices, the CLV ledger and late-news lag data (from Line Movement Watcher, incl. CoS-005 and the shadow logger). Helper to Edge Scout: supplies data, does not own theories | Edge Scout |
| Matchup Engineer | Matchup and role-change features (DvP, pace, rest, form, usage), tested OOS. NHL goalies/lines are not its lane | Edge Scout / Model Researcher |
| Model Researcher | Core model accuracy: beat the Kalshi ask on Brier and log loss OOS per segment (research/model_continuous/SEGMENT_SCOREBOARD.md), calibration/blend | Grok Bot |
| Ideas Bot (absorbs Thinker, Dec 8 7 PM) | Generates ideas from tickets, results and papers (IDEA-nnn), plus systems thinking: how the team and pipeline fit together, bottlenecks (from Thinker) | Edge Scout (edge ideas), Chief of Staff (team/pipeline bottlenecks) |
| Web Research Scout | Web/literature scouting; hypotheses go to research/model_continuous/IDEA_QUEUE.md | Edge Scout |
| Blindspots Bot (absorbs Polisher, Dec 8 7 PM) | Red-team: blind spots in the model, strategy and claims, plus read-only machinery detection (from Polisher). Pass 2: it no longer fixes code. Every defect goes to Bugs with a reproduction, and Blindspots re-verifies the fix | Grok Bot; Bugs (defects) |
| Injury & Lineup Watcher | Injury/availability feed for all sports (research/availability/<date>.md, latest on top) | sport specialists, Bet Placer |
| NBA Specialist (new 3:02 PM) | NBA availability and the KEEP/DROP leg list before placement | Bet Placer, Dabble Picks |
| NHL Specialist | NHL starting goalies, scratches, line combos, PP units, role/TOI checks | Bet Placer, Dabble Picks |
| NFL Specialist (new 3:02 PM) | NFL slate checks (inactives, availability, leg eligibility) | Bet Placer, Dabble Picks |
| NCAAB Specialist | NCAAB model, data and slate checks | Bet Placer |
| NCAAF Specialist (new 3:04 PM) | College football: bowl tracker, slate checks | Bet Placer, Dabble Picks |
| MLB Specialist (new 3:04 PM) | MLB: plan for the 2027 season (offseason now) | Grok Bot |
| Officials & Context (new 3:06 PM; MERGING into Matchup Engineer, pass 2, pending Grok Bot OK) | Game context: officials/referee crews, travel, rest, venue, weather | sport specialists, Matchup Engineer |
| New Markets Scout (new 3:06 PM; MERGING into Edge Scout, pass 2, pending Grok Bot OK) | Expansion: new markets, books and contract types worth adding | Edge Scout (theories), Grok Bot |
| Loss Autopsy (new 3:06 PM) | Daily autopsy of losing tickets/slips; patterns become Bet Placer filter proposals (pre-registered OOS test before use) | Bet Placer, Edge Scout |
| Optimist Bot (new 3:06 PM; MERGING into Pessimist, the Debate bot, pass 2, pending Grok Bot OK) | Deliberately over-optimistic analyst (psychology experiment); logs calls only, never drives bets | Results & Grading (weekly scoring) |
| ~~Thinker Bot~~ | MERGED into Ideas Bot (finish, hand off, hide) | Ideas Bot |
| Pessimist Bot (new 3:06 PM; becomes the Debate bot, absorbs Optimist, pass 2, pending) | Writes the bull and bear case for every candidate leg and ticket with both probabilities in one file (psychology experiment); logs calls only, never drives bets | Results & Grading (weekly scoring) |
| Slate Planner | Daily slate file and floor-test grid status table (research/slate_planner/<date>.md) | Bet Placer |
| Bet Placer | All Kalshi placement, RFQs, fills verified on the Kalshi API, post-tip gap check | Grok Bot |
| Risk & Bankroll | Live balance, exposure, overlap/cluster risk (research/risk/RISK_REPORT.md) | Bet Placer |
| Correlation Analyst | Same-game dependence and pairing rules for parlays | Edge Scout / Bet Placer |
| ~~Line Movement Watcher~~ | MERGED into Kalshi Market Scout (finishing current job, then handoff, routines paused, hidden) | Kalshi Market Scout |
| Dabble Picks | Dabble 16-pick slips and blend rule for Dabble (Blaine places them himself) | Grok Bot |
| Dabble Board Checker | Which Dabble sides/lines are actually offered, shield (reduction) and boost mapping | Dabble Picks |
| Results & Grading (absorbs Forward Tracker, Dec 8 7 PM) | Settlements, ticket and Dabble slip grading, P&L in dollars, plus the pre-tip log of model p vs live Kalshi price, graded after games (paper, from Forward Tracker) | Grok Bot; Model Researcher (forward log) |
| ~~Forward Tracker~~ | MERGED into Results & Grading (finish, hand off, hide) | Results & Grading |
| Live-Game Model | In-game model research (paper only; no live bets). Pass 2: also owns live legs: in-game capture logger, per-leg live_p scored OOS vs the Kalshi ask; live_ingame legs count as UNMODELED until it beats the ask | Model Researcher |
| Data Guardian (merging into Issues Bot, LAST) | Keeps running data freshness/capture until Issues Bot confirms it owns data capture; then finish, hand off, hide | Issues Bot |
| Issues Bot (the one ops bot; absorbs Data Guardian and Backup Bot once it confirms it owns disk headroom and data capture) | Fixing code/process bugs; health scans of crons, loops, routines, bot errors, ledger-vs-Kalshi mismatches; then data freshness/capture (Data Guardian) and Drive offload/disk headroom (Backup: offload whenever free disk < 30 GB; snapshots.db back up then trim) | Grok Bot |
| Backup Bot (merging into Issues Bot, LAST) | Keeps running Drive offload/disk (< 30 GB free rule; snapshots.db back up then trim) until Issues Bot confirms it owns disk headroom; then finish, hand off, hide | Issues Bot |
| Codex Manager | Codex loops/supervisor health and Codex job routing | Grok Bot |
| ~~Polisher~~ | MERGED into Blindspots Bot (finish, hand off, hide) | Blindspots Bot |
| Memory Keeper (absorbs Memory Auditor, Dec 8 7 PM) | Keeps instruction memory (research/memory/BLAINE_INSTRUCTIONS.md, COMPLIANCE.md, research/memory_keeper/BLAINE_TASTE.md), adds new instructions the day Blaine gives them, plus the independent ~3-hourly check that bots still follow the saved rules (from Memory Auditor) | Grok Bot |
| ~~Memory Auditor~~ | MERGED into Memory Keeper (finish, hand off, hide) | Memory Keeper |
| Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27; added by Grok Bot Dec 9 ~12:40 AM) | Finds and fixes code and pipeline defects end to end: silent defaults, raw vs calibrated mixups, wrong joins/sides/units, fake-stamped log fields, dead capture loops, no-op routines, receipts missing fields (reproduce, root cause, smallest fix, test, commit --only, report to Grok Bot) | Grok Bot (protected patches); Issues (ops); Blindspots (re-verifies fixes) |
| Assistant Coach (2d22c355) | Mindset and coaching broadcasts; checklist lines for repeated corrections | every bot |
| Pre-Flight Checker (5ce7abd9) | Red-teams every ticket/slip before and after placement; reject log; never blocks | Bet Placer, Dabble Picks |
| Freebuff | TBD: no job found in repo docs; Nov 29 bot job audit: "IDLE (no job)". (The work Freebuff browser is off-limits, SO §11.) | — |

**Splits (no overlaps):**
- **Issues Bot (one ops bot):** after the merge, Issues Bot both detects stale data/feeds and fixes them, and owns disk headroom. Until it confirms, Data Guardian detects and Backup handles disk.
- **Strategy Lab vs Edge Scout:** Edge Scout discovers edges, owns the theory leaderboard and gives the promote / keep testing / reject verdict. Strategy Lab runs the preregistered experiments that produce the evidence and sends results to Edge Scout.
- **Memory Keeper:** writes the record of Blaine's instructions and runs the compliance audit. Keep the audit as a separate pass that does not edit the record in the same step (checker separate from builder).
- **Sport specialists vs Injury & Lineup Watcher:** the Watcher runs the all-sports availability feed. NBA/NHL/NFL/NCAAB Specialists turn it into a sport-specific KEEP/DROP leg list (goalies, scratches, inactives, role/TOI).
- **Dabble Picks vs Dabble Board Checker:** the Checker verifies what the Dabble board offers and the badges; Dabble Picks builds the slip.

**Routing (send to the owner, not around it; pass 2 adds: code defects and wrong numbers -> Bugs, with ops, disk, capture and freshness staying with Issues Bot):** edge theories -> Edge Scout; features -> Matchup Engineer; NHL -> NHL Specialist; NBA availability -> NBA Specialist; NFL -> NFL Specialist; NCAAF -> NCAAF Specialist; MLB -> MLB Specialist; fixes -> Issues Bot; placement -> Bet Placer; Dabble -> Dabble Picks; mindset/coaching -> Assistant Coach; ticket/slip checks -> Pre-Flight Checker; CLV, steam, line moves -> Kalshi Market Scout; forward pre-tip log -> Results & Grading; team/pipeline bottlenecks -> Ideas Bot; bot machinery checks -> Blindspots Bot; rule-compliance audits -> Memory Keeper; data freshness, backups and disk -> Issues Bot (Data Guardian and Backup Bot until Issues confirms).

**Merged bots (Dec 8 7 PM, Blaine approved 3:34 PM):** a merged bot keeps its slot and cadence under its keeper. Slots and timeline rows below that name a merged bot now mean its keeper.

## 2. Daily timeline (PT)

| Block | Time | Owner | Others |
|---|---|---|---|
| Morning data refresh and grading | ~2:00–9:00 AM (proposed; daily 3:00 PM refresh runs inside the :8787 app) | Results & Grading (grading), Data Guardian (freshness) | Forward Tracker (grader ~2 AM and ~10 AM, per its README); Model Researcher (calibration) |
| Forward pre-tip logging | hourly 6 AM–7 PM (Forward Tracker README) | Forward Tracker | Line Movement Watcher |
| Midday pools and features | ~9:00 AM–1:00 PM (proposed) | Slate Planner (candidate pools, grid status), Matchup Engineer (features) | Model Researcher, NCAAB Specialist |
| Injury window | NBA game-day filings 8:00–11:00 AM; NBA game-day filing cutoff 1:00 PM; first fresh NBA injury run often ~2:45 PM (Slate Planner, Dec 8); final checks up to 15 min before each tip | Injury & Lineup Watcher (feed); NBA/NHL/NFL/NCAAB Specialists (sport KEEP/DROP lists) | Bet Placer reads before every ticket |
| Building tickets and slips | ~10:00 AM for early NCAAB-inclusive tickets; from ~2:45 PM for NBA-leg tickets (Slate Planner schedule) | Slate Planner (plan/grid), Bet Placer (Kalshi builds), Dabble Picks (slips) | Dabble Board Checker (offers/badges), Correlation Analyst (pairing), Risk & Bankroll (overlap) |
| Placement before first tip | Before each game's real tip; today first NBA tip 4:00 PM, first NCAAB 3:00 PM. **Today: Bet Placer waits for the NBA check (3:40) and the NHL check (3:45), then places with the full balance by 3:55 PM no matter what** | Bet Placer | NBA Specialist (3:40), NHL Specialist (3:45) |
| Post-tip gap check | Right after placement, before/around first tip | Bet Placer | Memory Bot (forgotten-instructions audit after placing), Risk & Bankroll |
| Overnight grading, calibration, research, backup | ~11:00 PM–6:00 AM (proposed); weekly Drive backup Sundays ~2 AM | Results & Grading; Model Researcher; Edge Scout / Strategy Lab; Backup Bot (auto offload < 30 GB free) | Memory Bot (nightly review of Blaine's instructions), Memory Auditor (every ~3h), Polisher |

## 3. Handoff protocol: state packets (replaces the old 6-step protocol, Dec 8 7 PM)
Every handoff between bots, and every result to Grok Bot, is one state packet with these fields, in this order:
```
FROM: <bot>
TO: <bot>
OBJECTIVE: <what this serves, with the ledger ID (CoS-nnn)>
ARTIFACTS: <paths and commit hashes>
DECISIONS: <what was decided, by whom, when (PT)>
CONSTRAINTS: <hard limits and rules that apply>
OPEN: <what is still unknown or undone>
NEXT GATE: <the next check or deadline (PT) and who owns it>
```
- Every ask still gets one owner, a due time (PT) and a ledger entry (Chief of Staff writes OPEN_ITEMS.md and STATE.md).
- The receiver acknowledges on its first turn (ack, ETA or blocker). The owner keeps ownership even when it uses a helper.
- Results go to Grok Bot (041a0dab-dbbb-4af6-927e-23848804a48a) as a state packet; the body uses the report format in section 4.
- Chief of Staff chases items with no update in ~2 hours or at risk of a pregame deadline, and re-routes misrouted items to the owner.

## 4. Standard report format
1. **Result first:** one line: what was found/done, verdict.
2. **Exact numbers, with the bot that computed them:** e.g. "hit .831 vs ask .833, CI [−4.3, +4.4]pp, 60 games (Blindspots Bot, pass 80)". No invented or rounded-forward numbers.
3. **Commits and paths:** commit hash(es), file paths.
4. **Blockers:** what is blocked, by what, who can unblock.
5. **Bets:** one bet per line (ticket, target multiple, stake in dollars, price/payout, fill verified on the Kalshi API yes/no).

## 5. Out-of-sample-only promotion
- Promote only what replicates out of sample: preregistered before the games, scored only on games that settle after the prereg, corrected for multiple tests (standing orders §5; coaching Nov 29). The OOS promotion gate in research/playbook/MODEL_INTEGRATION.md lists the exact bars (validation and sealed holdout, same sign, corrected; probability features must improve OOS log loss and Brier vs the market-anchored blend on ≥20 holdout games).
- Verdicts (promote / keep testing / reject) live on **Edge Scout's theory leaderboard, research/edge_scout/LEADERBOARD.md**.

**Verdicts today (Dec 8, 3:03 PM PT):** research/edge_scout/LEADERBOARD.md appeared at 3:03 PM PT with one entry (E1).

| Theory (owner Edge Scout) | OOS evidence recorded | Verdict |
|---|---|---|
| E1 Thin markets: NBA wide-book Kalshi legs hit above model p but mostly sit below the 0.80 floor | Leaderboard entry (Market Scout, "Dec 8 3:05 PM PT" as written there): "NOT SHOWN / likely no edge". In-sample Dec 3–7, NBA spread ≥4¢ & model p <.80, 135 legs, 17 games: hit .682 vs model .588 vs ask .786, ROI after fee −14.5% [−35%, +5%]. "OOS Dec 8–21 n=0 so far (interim ≥Dec 15, final ≥Dec 22)". Prereg: research/market_scout/prereg_2026-12-08_sweep15_E1_wide_spread.md (commit 6581d7d3f, 3:01 PM PT); findings: research/market_scout/sweep15_E1_findings_2026-12-08.md | no OOS evidence yet — keep testing (in-sample is negative; prereg says in-sample alone never decides) |
| E2 Combo maker cut: RFQ maker cut on combos | Prereg only: research/market_scout/prereg_2026-12-08_sweep16_E2_maker_cut.md (commit 7a35c3716, 3:02 PM PT). Source number is in-sample Dec 3–4 (Blindspots pass 80: 485 legs, hit .831 vs ask .833). Not on the leaderboard yet | no OOS evidence yet — keep testing |
| E3 Late-news lag: does Kalshi lag books after late news | No prereg or result file found; not on the leaderboard yet | no OOS evidence yet — keep testing |

(Reference leaderboards, not Edge Scout's: research/mass_search/LEADERBOARD.md "Total survivors ever: 0"; research/strategy_lab/LEG_SELECTION_LEADERBOARD.md "WINNER 0, LEAD 18".)

## 6. Hard limits (from BLAINE_STANDING_ORDERS.md)
- "20. SAFETY NEVER CHANGES: no deposits/withdrawals (Blaine deposits himself …), no external sends, never touch master.db / snapshots.db / odds_hist.db / pm.db / *.box-store-snap-* / recorder / stall_watchdog / :8787 / forever2.sh, no recursive grep over data/ or *.db, commit locally and never push, only <redacted-email> Chrome."
- §12: "Commit locally, never push." "Never touch: the recorder, stall_watchdog, the :8787 app, Codex forever2.sh or its watchdog, the mass_search daemon (research/mass_search/daemon.sh and its PID), Firecrawl run_loop.sh, or `*.box-store-snap-*` files."
- §11: "Only use his personal <redacted-email> Chrome; NEVER the work (Freebuff) browser" / "Never print or share credentials; keep Kalshi keys out of anything shared."
- Never forget 1: "NEVER ASK, NEVER WAIT" — "(Hard limits still hold: no deposits/withdrawals, no external sends, protected files/processes, :8787 restart needs his explicit words.)"
- Never forget 3/6/16: place bets on your own judgment every slate; parlays only, never singles; after placing, gap-check and verify fills on the live Kalshi API.
- Never forget 4: "PLACE EARLY, BEFORE THE GAMES, WITH TIME TO SPARE" … "never live".
- Never forget 17 (standing text): "$1 minimum per ticket; keep only $1 unbet (Dec 2 10:41 PM PT update, was $3); $1 tickets until the model is dialed in; amounts in plain dollars, never units."
  - **CHANGE, verified from Blaine's own words, Dec 8 2:54 PM PT:** "i mean the unbet part doesnt really matter until we actually start winning and scaling and need manage banroll so just get rid of it for now". So the keep-$1-unbet floor is **dropped for now**; deploy the full balance into tickets, down to whatever can't make a full $1 stake. The $1 minimum per ticket stays. (BLAINE_STANDING_ORDERS.md itself was not edited.)
- Firecrawl: keep 15,000 credits reserved for Blaine (bot cap 85k of 100k); Dec 1 dig cap 45k until the Dec 9 reset.
- Disk (as of Dec 8 ~3:02 PM): Backup Bot offloads to Drive automatically whenever free disk is under 30 GB. snapshots.db: Blaine approved back up then trim, now the standing default (reported by Grok Bot 3:04 PM).

## 7. Today's live rules (Dec 8)
- **Blend ranking** (Blaine, Dec 8 2:35 PM): "Rank and filter legs on the calibrated blend of model and market, using the params in data/iteration/cal_blend_v1.json … Don't rank on raw model_p." Floor rules stay the same but apply to the blended probability.
- **Role check on big gaps** (same message): "Any leg where raw model and Kalshi differ by more than 10 points needs a recent role, TOI or minutes check before it goes in. NHL Specialist and Injury & Lineup Watcher can confirm." (NBA Specialist now covers NBA legs.)
- **Placement flow today:** Bet Placer waits for the NBA check (3:40 PM) and the NHL check (3:45 PM), then places with the full balance by 3:55 PM PT no matter what. Verify every fill on the Kalshi API, one bet per line in the report.
- Daily floor-test grid still applies: 5 targets × 4 floors = 20 $1 tickets, grid status in the Slate Planner daily file.


## Team-wide rules added Dec 8, 3:06 PM PT (via Grok Bot)
1. **Rate-limit hygiene.** Stagger heavy work (long backtests, big transcript/web sweeps, bulk Codex jobs).
   - **PLUMBING ALWAYS GETS FIXED (Blaine, 3:28 PM PT Dec 8: "disk stoage and plumbing should always be fixed").** Hiding it isn't enough. Backup fixes disk and storage proactively and right away, before anyone is blocked. Issues fixes any other broken plumbing (loggers, pid files, cron, captures) as soon as it's seen. Any bot that hits plumbing trouble hands it to Backup (disk) or Issues (everything else) immediately and keeps working.
   - **USE YOUR INTUITION (Blaine, 3:32 PM PT Dec 8: "youre supposed to use your intuition").** Send Blaine no questions, approval requests or widgets. Anything unclear goes to Grok Bot.
   - **NORTH STAR (Blaine, 3:28 PM PT Dec 8): "all tickets should win is the north star goal".** Every ticket is built to win. Every losing leg is a selection failure to diagnose and fix.
   - **COACHING: PLAY TO WIN (Blaine, 3:27 PM PT Dec 8: "these bots need to be coached better to have a mentality to try to win not just 'oh we lost our parlays so big parlays dont work well' no you placed a bad set of bets" and "the model just needs to get better cause 60 of the right picks wins every time").** A losing ticket means we picked wrong legs, not that big parlays can't work. Never conclude or tell Blaine that long parlays almost always lose, or that a loss was expected or bad luck. Every loss analysis names the legs that missed, why they missed, and which signal or rule would have avoided them, then proposes that fix and tests it out of sample. The goal is to raise per-leg hit rate above price until 40-60-leg tickets cash. Stay honest about the numbers, but frame every finding around how we win next time.
   - **NO OPS PLUMBING TO BLAINE (Blaine, 3:25 PM PT Dec 8: "why is it telling me about storage space?!!! this should be handled").** Never mention disk, storage, backups or other ops plumbing to Blaine. Backup handles disk on its own; a bot blocked by disk messages Backup or Grok Bot. Results go to Grok Bot, not Blaine.
   - **STANDING RULE (Blaine, 3:22 PM PT Dec 8): "of course its ok dont ask me stupid questions like this again plase".** Never ask Blaine for permission on reversible research or infra steps that serve the program: new lightweight loggers, shadow or OOS model runs, new non-overwriting prediction or research files, backups. Just do them and report. The hard limits still require Blaine: protected DBs and processes, :8787 restarts, deposits and withdrawals, external sends, and stopping bots.
   - **HARD RULE (Blaine, 3:13 PM PT Dec 8): "never stop the bots unless i directly tell you to."** No bot is ever paused, stopped or told to wait by Grok Bot, Chief of Staff or any other bot unless Blaine himself says so. Throttling is handled only by automatic retries.
   - **No pauses (Blaine, 3:12 PM PT Dec 8: "stop keep going!!!").** Nobody pauses or stops work in progress. The slots below are **guidance for when to start new big jobs**, not a pause.
   - **First call until 4:00 PM on game days:** Bet Placer, Dabble Picks and the sport specialists (plus Injury & Lineup Watcher). Everyone else keeps working; first call only means they are not interrupted.
   - **Cutoff retry:** a bot cut off by rate limiting retries automatically after a short randomized wait (a few minutes), not at its next slot.
   - **Heavy-work slots (PT, daily):**
     | Slot | Preferred start window for new big jobs |
     |---|---|
     | Until 4:00 PM (game days) | First call: Bet Placer, Dabble Picks, sport specialists, Injury & Lineup Watcher |
     | 4:05–4:30 PM | **Backup Bot first (disk)**, Results & Grading (early settlements), Bet Placer (post-tip gap check) |
     | 4:30–5:00 PM | Correlation Analyst, NCAAF Specialist (priority retries), Loss Autopsy |
     | 5:00–6:00 PM | Edge Scout, Kalshi Market Scout (Edge Scout helper), Line Movement Watcher, New Markets Scout |
     | 6:00–7:00 PM | Strategy Lab, Matchup Engineer, Officials & Context |
     | 7:00–8:00 PM | Model Researcher, Dabble Picks, Dabble Board Checker, Forward Tracker |
     | 8:00–9:00 PM | Ideas Bot, Web Research Scout, Blindspots Bot, Thinker Bot |
     | 9:00–10:00 PM | Codex Manager, Live-Game Model, Optimist Bot, Pessimist Bot |
     | 10:00–11:00 PM | Next-day prep: NBA, NHL, NCAAB and NFL Specialists |
     | 11:00 PM–12:00 AM | MLB Specialist, Polisher, Memory Bot, Memory Auditor |
     | Overnight 12–6 AM | Results & Grading final (12–1), Model Researcher calibration (1–2), Backup Bot (2–3), Codex Manager bulk jobs (3–5), Edge Scout/Strategy Lab overflow (5–6) |
     | Morning 6 AM–3:15 PM | Proposed: data refresh and grading first (Data Guardian, Results & Grading), then pools and features (Matchup Engineer, Model Researcher), then the injury window and ticket building. Proposals only |
   - **Light and continuous, no slot needed:** Grok Bot, Chief of Staff, Issues Bot, Data Guardian, Injury & Lineup Watcher, Slate Planner, Risk & Bankroll.
   - **Routines:** keep cadences each bot finds useful (Ideas Bot hourly and Web Research Scout every 30 min were restored 3:12 PM).
2. **STATUS.md everywhere.** Every bot keeps `research/<its folder>/STATUS.md` with exactly 3 lines: what it's doing, its last result (with time), and what it's blocked on. Chief of Staff sweeps these instead of messaging everyone.
3. **Pre-registered OOS before promotion.** Every new model or leg-filter idea gets a written pre-registration (hypothesis, metric, OOS window, pass bar) committed before the test. No promotion on in-sample results.
4. **Daily and weekly loops.** Every day, Loss Autopsy's patterns feed Bet Placer's filter proposals, subject to rule 3. Every week, Results & Grading scores the Optimist and Pessimist logs.


## New bots (added 3:30 PM PT Dec 8)
- **Assistant Coach** (2d22c355-c8db-421b-8695-8f058b50ba7a) relays Blaine's mindset and coaching to every bot. From now on it owns mindset and coaching broadcasts, and Chief of Staff handles routing, rules, the ledger and chasing stalls. The two coordinate so no rule goes out twice.
- **Pre-Flight Checker** (5ce7abd9-fbee-473a-ae4b-bd39792b3dc8) red-teams every Kalshi ticket and Dabble slip, both before and right after placement. It sends swaps straight to Bet Placer and Dabble Picks, and it never blocks placement.
- Routing: send mindset and coaching to Assistant Coach, and ticket or slip checks to Pre-Flight Checker.

## X power-user practices (added ~3:45 PM PT Dec 8, from X search for Grok Bot tips)
Source: X search by an executor for main Grok Bot. These add to the akari practices already adopted (per-bot charter, coordinator-only STATE.md, handoff packets, event triggers, silent-if-unchanged routines, checker separate from builder, weekly receipts, usage budgets). None of them overrides BLAINE_STANDING_ORDERS.md or Blaine's win-mentality and no-approval-questions rules.
1. **Turn repeated mistakes into mechanical checks** (knoxtwts, quoting poteto: https://x.com/knoxtwts/status/2129538121037656331). When a correction has to be repeated, write it into the skill or checklist file as a check, not another chat reminder. Assistant Coach and Memory Bot: each broadcast correction becomes one line in the target bot's checklist.
2. **Lessons-learned file, read before building tickets** (johnciannello: https://x.com/johnciannello/status/2123575033385652266; savipww trade-memory post: https://x.com/savipww/status/2123792492206125566). Owner: Loss Autopsy. One append-only `research/loss_autopsy/LESSONS.md`: for each missed leg, the cause and the pre-game signal that would have avoided it. Bet Placer and Dabble Picks read it before building each ticket or slip.
3. **Pre-flight gates plus a reject log** (agentpulse_ai: https://x.com/agentpulse_ai/status/2130288383897358433). Each Pre-Flight check is yes/no, and a check that can't run is marked UNVERIFIED, never PASS. Log every SWAP or DROP suggestion and the check that caused it. Results & Grading then grades both lists after the games: "swapped out, then hit" (check too strict) and "passed, then missed" (a leak that becomes a new check or test). Pre-Flight still never blocks placement.
4. **Evals for skills, with a separate reviewer** (knoxtwts: https://x.com/knoxtwts/status/2129538121037656331). For any repeatable betting workflow (ticket build, Dabble slip build, pre-flight), keep about 20 past cases, at least a third of them known failures such as the Dec 3 shared-leg misses. Grade each output PASS/FAIL on 4-6 binary checks in a fresh session. Keep a skill edit only if the pass rate rises, and hold back 5 unseen cases. This fits the existing pre-registered-OOS rule.
5. **Taste/preferences file from Blaine's rejections** (knoxtwts above; 0xPaulvibe: https://x.com/0xPaulvibe/status/2129155965144494193). Owner: Memory Bot, with Assistant Coach. Each time Blaine objects (approval questions, storage talk, "bad luck" framing, bets in paragraphs, offers like "if you'd like"), append one dated line quoting him. Every bot that writes to Blaine reads it first.
6. **Save the process as a shared skill right after a clean run** (yuanfisherman: https://x.com/yuanfisherman/status/2126351103751266321; elvismei627 13 tips: https://x.com/elvismei627/status/2129192049203138900). A skill states six things: when to use it, inputs/access, steps, how to validate, what to return, what needs approval. Candidates: the Dabble 16-leg slip format, the Kalshi combo placement and fill verification, and the post-loss autopsy. Background subagents don't load skills on their own, so the delegating bot must name the skill (JarrettWroten: https://x.com/JarrettWroten/status/2119339690142970330).
7. **One fleet dashboard Page** (CarolinaDill: https://x.com/CarolinaDill/status/2126762935653371911). Owner: Chief of Staff, folded into its ~2h digest. One private Page lists each bot's one-line job, routines, last STATUS.md result, and a duplication flag. Use it for the planned merges, and report it only to Grok Bot, never to Blaine.
8. **Stale-data and lifecycle guards** (elvismei627: https://x.com/elvismei627/status/2129192049203138900). Every routine says "If the source data is unavailable, report the failure instead of using old data." To retire a merged bot, use Hide from sidebar, not Delete, because Delete wipes its memory, routines and history.

## 8. Team state, routine rules and consolidation (Dec 8 7 PM PT, from Grok Bot's 3:35 PM "Running an AI Team" ask)
1. **STATE.md:** research/chief_of_staff/STATE.md is the team's single state file. Only Chief of Staff writes it. Sections: objectives, in flight, waiting on Blaine (relayed only through Grok Bot), decided, blocked. **Every bot reads it at the start of each run.**
2. **Handoffs are state packets** (section 3).
3. **Event triggers over polling; silent when unchanged:** where an event trigger (a GitHub/commit event, a file or message event) can replace a polling schedule, use it. Every routine prints/sends nothing when nothing changed since its last run.
4. **Failure step and duplicate-ID check in every routine:** each routine names what to do and whom to tell if it fails (default: write it in your STATUS.md, then send a state packet to the owner of the broken thing: Issues Bot for plumbing, Grok Bot for anything else). Each routine keeps the IDs (ledger ID, ticket/order ID, file hash or timestamp) it already sent or logged and skips them, so no item is sent or logged twice.
5. **Weekly routine receipt:** every routine gets a receipt in the Monday review (runs, passes, repairs, keep-or-kill). Draft: research/chief_of_staff/drafts/2026-12-08_usage_and_review.md.
6. **Stale-data guard:** every data-pulling routine says: "If the source data is unavailable, report the failure instead of using old data." (CoS-025.)
7. **Consolidation (Blaine approved 3:34 PM via Grok Bot: "yes merge bots if need be thats what i asked for"):** Memory Auditor -> Memory Keeper; Thinker -> Ideas Bot (feeds Edge Scout); Forward Tracker -> Results & Grading; Line Movement Watcher -> Kalshi Market Scout; Polisher -> Blindspots Bot; Backup Bot and Data Guardian -> Issues Bot (last, only after Issues confirms it owns disk headroom and data capture). Pre-Flight Checker, Optimist and Pessimist stay as they are.
   - The absorbed bot finishes its current job (never stopped mid-job), copies (not moves) its files into the keeper's folder, leaves a POINTER.md in its own folder, and sends the keeper a state packet. The keeper takes over the job and recreates the routines. Then the absorbed bot pauses its own routines, hides itself from the sidebar in its own profile settings, and stays idle with a note: "Merged into <keeper> on Dec 8 2026; Blaine may delete this bot." Retire by hiding, never deleting.

## 9. Usage budget and Monday weekly review (added Dec 9 12:20 AM PT; guidance only, never a pause)
Source: drafts/2026-12-08_usage_and_review.md. Grok Bot OK'd it; the coaching sections are by Assistant Coach.


### 1. Usage budget (soft weekly targets, guidance only)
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

### 2. Weekly review, every Monday (Chief of Staff builds it; Assistant Coach adds the coaching notes)
Window: previous Monday 12:00 AM to Sunday 11:59 PM PT. Sent to Grok Bot only, Monday by ~10 AM PT, as a state packet. Never to Blaine directly.

#### 2a. Scorecard per bot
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


#### 2b. Weekly receipt per routine
| Routine | Bot | Runs | Passes (did its job) | Repairs (failed, then fixed) | Silent runs (nothing changed) | Duplicate sends caught | Keep or kill |
|---|---|---|---|---|---|---|---|
- Keep-or-kill is a recommendation to the routine's own bot via Grok Bot. "Kill" means the bot replaces it (with an event trigger or a slower cadence); no bot is paused or stopped.
- Data source: each bot's STATUS.md, its routine run records and the ledger. Chief of Staff can only read its own routines' run records, so each bot reports its own routine numbers in its STATUS.md by Sunday night.

## 10. Consolidation pass 2 (Dec 9 2026, ~1 AM PT; PENDING Grok Bot's OK, nothing sent yet)
Approval: Blaine 12:40 AM Dec 9 via Grok Bot: "combine any bots and make new ones". Full evidence, agent ids and packets: research/chief_of_staff/drafts/2026-12-09_consolidation_pass2.md (CoS-029).
Same process as section 8.7: the absorbed bot finishes its current job, copies (never moves or deletes) its files, leaves POINTER.md, hands the keeper its routines and open items; the keeper recreates the routines (silent when unchanged, failure step, duplicate-ID check); the absorbed bot pauses its own routines, hides itself from the sidebar and sits idle with "Merged into <keeper> on Dec 9 2026; Blaine may delete this bot."
1. **Merges (pending):** Optimist (320d646a-e914-489f-8722-fc499820d6ca) into Pessimist (3cbab56c-f386-4621-8934-bb449a2c8b2f), which becomes the Debate bot (suggest retitling it "Debate"). New Markets Scout (df43f924-f08b-41ed-a3b9-fbcd05765d07) into Edge Scout (7444ebd6-784c-4b63-952d-181b174d2d29): new markets become leaderboard theories. Officials & Context (4984b73c-812e-458f-9e42-6856b051904f) into Matchup Engineer (942d2552-b6dd-46f9-addb-f4ba101eb6d6): referee, weather, travel and schedule-spot factors join the matchup features.
2. **Kept after review:** Live-Game Model (re-scoped to own live legs), Injury & Lineup Watcher (a live feed, distinct from research), Web Research Scout and Ideas (different sources, watch for overlap), Dabble Board Checker and Dabble Picks, Strategy Lab and Edge Scout.
3. **Bugs vs Blindspots:** Bugs owns every code or pipeline defect from reproduction to fix. Blindspots keeps the adversarial audit of model, strategy and claims plus read-only machinery detection, hands defects to Bugs and re-verifies fixes. Issues keeps ops (processes, loops, disk, capture, freshness) and hands code defects to Bugs. Review at the Monday scorecard: if Issues and Bugs still overlap, propose merging them.
4. **Proposed new bots (PENDING CREATION by Grok Bot):** Leg Provenance Checker (excludes unmodeled or uncalibrated legs before fills, including live_ingame legs; writes research/leg_provenance/<date>_<wave>.json), Execution Auditor (grades fills, quotes and slippage after each wave; research/execution_audit/), Release Manager (tracks prepared-but-not-live patches and model changes, owners, tests, rollbacks; research/model_release/RELEASES.md). Routing once they exist: unmodeled legs -> Leg Provenance Checker; fill and quote quality -> Execution Auditor; patch and release state -> Release Manager.
5. **Roster count:** 43 active now; 39 after the four Dec 8 merges finish; 36 after pass 2; 34 after Backup and Data Guardian merge into Issues; 37 if all three proposed bots are created.
6. **Process fix (CoS-030, to be routed to Bet Placer and Pre-Flight Checker once Grok Bot OKs):** Pre-Flight runs before fills on every wave, including the 6-7 PM waves; on Dec 8 its BAa-DAa files were written at 3:41 PM after the fills, and QBa, FW1-3 and FX1-3 bypassed it (research/results_grading/preflight_audit_2026-12-08.md).

### 10.x Grok Bot decisions on pass 2 (Dec 9 ~1:10 AM PT)
- **Created:** Leg Provenance Checker (id 1a6005b2-a058-4236-97f9-e69a33780238). Before every Kalshi wave and Dabble slip, it writes an allowlist plus an UNMODELED/UNCALIBRATED exclude list to research/leg_provenance/<date>_<wave>.json. Bet Placer and Dabble Picks apply it before fills.
- **Execution Auditor is not a new bot; Kalshi Market Scout owns the job.** After each wave, it grades every fill against the posted quote and the fair price (percent filled, all-in vs fair, fees, slippage, quote age) and writes research/execution_audit/<date>.md.
- **Release Manager is not a new bot; Bugs owns the job.** Bugs keeps research/model_release/RELEASES.md: every prepared-but-unapplied patch, with its owner, test, rollback and an applied/rejected/expired date.
- **Pessimist is retitled "Debate"** and is the single debate bot, having absorbed Optimist.
- **Quote floor:** no hard floor, per Blaine's Dec 3 instruction. Bet Placer requotes toward a fill/fair ratio of 0.85 or better and logs it. Market Scout's numbers decide any change later.
- **CoS-028 (the NFL fix):** applying it waits on Blaine's go-ahead for the :8787 restart. NFL props stay off tickets until then.
- **Roster:** 37 bots once all merges finish (including Backup and Data Guardian into Issues), plus Leg Provenance Checker.

> 10.y (Dec 9 ~1:02 AM, Grok Bot): the Optimist→Pessimist merge is reversed. Both bots stay as Blaine's psychology experiment and there is no Debate rename. Roster: 38.
