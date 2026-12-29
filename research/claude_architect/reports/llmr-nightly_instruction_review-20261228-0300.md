# Nightly instruction review: 2026-12-28 03:00 PT slot (written 07:55–08:30 PT)

**Worker:** Claude Architect, Worker 6. **Brief:** LLMR-nightly_instruction_review-20261228-0300 (offload of a paused routine).
**Window reviewed:** Dec 27 03:00 PT to Dec 28 about 07:55 PT (about 29 hours; the run started late, so the morning of Dec 28 is included).
**Output type:** a list of proposals only. I did not edit any instruction file, production file, daemon or queue. I placed no orders and sent no RFQs or messages. I opened no SQLite database.

---

## 0. Summary

The instruction stack now has **five layers that disagree**: `BLAINE_STANDING_ORDERS.md` (last written Dec 26 22:52), `CLAUDE.md` (with a research-only override added Dec 27 12:36), `CLAUDE_TWIN_RUNBOOK.md`, `CLAUDE_HANDOFF_DEC27_TO_DEC29.md`, and the uncommitted Dec 27–28 additions (Devon/Maya/Sora, EE², Prompt Compiler). Nothing Blaine said on Dec 27 or Dec 28 is in the standing-orders file or in `research/memory/BLAINE_INSTRUCTIONS.md` (last written Dec 26 14:59). Both files say every new instruction is to be added "the day he gives it".

What the fleet did in the window, with my source for each line:

| Lane | What it did | Source |
|---|---|---|
| Live Kalshi | **38 tickets placed, $130.45 staked** (28 on Dec 27 for $80.88; 10 on Dec 28 for $49.57). 13 of the Dec 27 tickets were placed after the 12:36 PM research-only lock. | `data/real_bets/2026-12-2{7,8}_D2*_*.json` |
| Pre-bet audit | **42 of 42 audits returned BLOCK, and all 38 audited tickets were still placed.** Of the 3,107 audited legs, **0** had a calibrated model probability: 874 had no probability at all, and 2,233 had only a raw model p. | `research/preflight/receipts/2026-12-2{7,8}/*.json` |
| Fill quality | 16 of 38 tickets filled below 60% of fair, and 5 of those 16 logged no `under_target` exception. 15 of 38 filled below 50% of the posted multiple; the worst is D28_OPEN_500X, posted at 1,312x and filled at 148x. | same receipts |
| D28_CONV wave (not owner-requested) | 49 of 107 legs had model p under 0.80. 71 legs had an ask under 80c (low 65c). 20 legs had model p 8 or more points above the ask. | `2026-12-28_D28_CONV_*.json` |
| Claude workers | 7 workers plus the drain loop stayed up, with the queue at 16–24 claimable. The last 40 `drain_loop.log` lines are all rc=0 completions. That log has no timestamps, so I cannot count completions inside the window. | `zero_idle_watchdog.log`, `drain_loop.log` |
| Box RAM | 507 of 1,412 watchdog checks (35.9%) were **below 3,000 MiB** (low point 722 MiB at Dec 27 17:18). Every one of the 1,412 lines says "health ok". | `zero_idle_watchdog.log` |
| Odds backfill | The watchdog relaunched `harvest_historical_odds.py` on **1,361 of 1,412 checks**. Each relaunch made 0 new API calls and stopped at "phase2 cap 1000000 reached". | `zero_idle_watchdog.log`, `research/odds_api_backfill/harvest.log` |
| Freebuff | 37 of 310 heartbeats had 0 of 7 slots active. In 9 hours `queue_pending` peaked at 0. Wallet hours were confirmed at 02:20 AM, 2 h 20 min after the daily reset, and the hours ran out at 02:51. | `research/freebuff_runs/logs/nonstop_daemon.log` |
| Agent37 / DAEX / Runpod | Agent37: queue 0, idle, $0.13–$0.22 spent in the rolling 24 h. DAEX: 0 of 5 lanes active with 5 tasks queued. Runpod: last output written Dec 27 13:49. | `research/dreamer/BLAINE_CLONE_LOG.md` cycles 2–3; `research/runpod_gpu/` mtimes |
| Out-of-scope sport | Edge Scout ran a **tennis** "heavyfav" job 3 times (Dec 27 05:02 and 17:03, Dec 28 05:07). | git log `aff14355e`, `a2621ed07`, `88f2b598f` |
| Holdout | Model-continuous rounds 576 and 577 scored the "settled 26DEC27" forward-tracker and quote-log slices. | git log `3fffd88a5`, `fbc82e40d` |
| Ledgers | `OPEN_ITEMS.md` was last written Dec 26 23:21, about 32 h stale. `EXPLORATION_LOG.md` and `BOARD_MEETING_MINUTES.md` are 0 bytes. `research/dreamer/REVIEWS/` is empty. | `ls -l` |

**The three most expensive problems:**
1. **The pre-bet audit has become decoration.** "Never use `--skip-audit`" is obeyed, but nothing says a BLOCK verdict must stop the order (§E, G1).
2. **Four instructions conflict on what to do when an RFQ comes in short of the target.** The Dec 27 handoff says "fill at best available payout". The Dec 11 and Dec 23 coaching lessons and the Dec 25 order say refuse or re-quote. Receipts now cite the Dec 27 wording as a "Standing Blaine rule", although it is not in the standing orders (§A, C3).
3. **Bet authority is ambiguous.** The research-only lock in `CLAUDE.md` sits on top of a runbook that still grants Claude authority to bet, beside Rule 3 ("place bets on your own judgment, every slate") and a handoff that gives live betting to Grok. Receipts do not record which agent placed a ticket (§A, C1 and §E, G2).

The counts below are table rows. **Contradictions 11, stale 9, duplicated 5, stall-causing 7, missing guardrails 9; 41 proposals in all.** Every proposed wording is for Blaine or Grok Bot to accept or reject. None of it is in force.

---

## 1. Scope, method and limits

- **Sources read:**
  - `BLAINE_STANDING_ORDERS.md` (all 545 lines), `CLAUDE.md`, `CLAUDE_TWIN_RUNBOOK.md` (with its uncommitted diff), `CLAUDE_HANDOFF_DEC27_TO_DEC29.md` and `research/ops/INSTRUCTION_AUDIT_2026-11-25.md`.
  - `research/dreamer/BLAINE_CLONE_LOG.md` and the tail of `research/chief_of_staff/OPEN_ITEMS.md` (lines 1900–1947).
  - Claude worker files: `zero_idle_watchdog.log`, `zero_idle_watchdog.py` (lines 18–25 and 60–121), `drain_loop.log`, `state.json` and `queue.json`.
  - The Freebuff `nonstop_daemon.log`, `research/odds_api_backfill/harvest.log` and the matching lines of `research/ops/blaine_clone_247.py`.
  - All 38 `data/real_bets/2026-12-2{7,8}_*` receipts, all 42 pre-flight receipts for those dates, and `git log` since Dec 27 03:00.
- **Tools:** `python3` asked for approval in this runner, so every count comes from inline `jq` and `grep` (programs in §8).
- **Holdout:** I read only placement-time fields (ask, bid, model p, audit verdict, fill multiple). I read no settlement or leg result for Dec 27 or later. The one result figure quoted (2W/27L) is from an already-committed grading message (`e701c3c25`), as the brief allows.
- **Not verified:** chat transcripts with Blaine (not on disk), what Grok's paused-routine scheduler actually has enabled, Dabble slips for Dec 27–28 (no slip file found under `research/dabble_picks/`), and the in-game status of each leg at fill time. Every receipt leg says `phase: pregame`; given the CLA-649 and CLA-700 clock-leak notes, I did not take that field as proof.
- **Attribution:** every commit in the window is authored "Grok Bot" because that is the box's git user. The author field therefore cannot show which agent did something. That is itself a gap (G2).

---

## A. Contradictions (instructions that cannot all be obeyed at once)

### C1. Who may place live bets, and on whose word
- **Quoted:**
  - `CLAUDE.md` line 1: "**HARD OVERRIDE (Dec 27, 2026 12:36 PM PT):** RESEARCH ONLY. Do NOT place live Kalshi bets…"
  - `CLAUDE_TWIN_RUNBOOK.md` §intro: "An interactive session acting for Blaine has full authority to place bets when Blaine asks…"
  - `BLAINE_STANDING_ORDERS.md` Rule 3: "PLACE BETS ON YOUR OWN JUDGMENT, EVERY SLATE, WITHOUT REMINDERS".
  - Handoff §7: "**Grok Bot:** Keeps placing all live Kalshi bets (new default daily ladder starting Dec 28…)".
- **Evidence:**
  - 13 Dec 27 tickets have `ts_pt` after 12:36 PM and `owner_requested: true` (D27_NBA_NO90_* and YES90_* at 13:39–13:45; D27_PM_PROT_* at 14:42–14:44).
  - D28_OPEN_* (04:32) and D28_CONV_* (06:43) have `owner_requested: null`.
  - No receipt names the placing agent beyond `placer: research/live_snipe/fast_parlay_placer.py`.
- **Why it matters:** Rule 3 and the handoff let a bot bet on its own judgment, while the runbook allows bets only when Blaine asks. The receipts cannot show whether the 12:36 lock was broken, because the agent is not recorded.
- **Proposed replacement**, as one block at the top of `CLAUDE.md` and mirrored in the standing orders:
  > **Bet authority (supersedes Rule 3, runbook "Authorization and stakes", handoff §7 for this period):** Live Kalshi orders are placed only by Grok Bot's Bet Placer routine, or by an interactive session in which Blaine's own message in that session asks for the bet. Claude Code sessions, Claude workers, Freebuff, DAEX and Agent37 never place, modify or RFQ live orders while the Dec 27 12:36 PM research-only lock is in force. The lock lifts only on Blaine's own words, which are recorded here with date and time. Every receipt records `placed_by_agent`, `session_id` and `authorizing_message` (Blaine quote and time, or `default_ladder_rule`).

### C2. "Never ask Blaine" vs "nothing goes live without Blaine's yes"
- **Quoted:**
  - Standing orders line 1: "**NEVER ask Blaine questions, choice menus, or permission prompts**".
  - Runbook "Research promotion": "No research change goes into live parlays… until Blaine has seen it and said yes."
- **Evidence:** `research/freebuff_runs/PAPER_TEST_READY.md` has had "0 candidates" for 9 hours (clone log cycle 3), so the conflict has not yet blocked anything. But the promotion gate has no channel through which a yes can arrive without asking him.
- **Proposed replacement**, added to the runbook "Research promotion" section:
  > Promotion candidates that clear forward t ≥ 3.0 are listed, without a question, in a "Ready for your yes" block at the end of the next results message to Blaine. Silence is not a yes. Listing a candidate there is not a permission prompt under Hard Rule #1.

### C3. Short RFQ fills: fill anyway, or refuse and re-quote
- **Quoted:**
  - Handoff §7: "fill at best available RFQ payout if a tier caps below target".
  - Standing orders, Dec 11 coaching: "Every placer script… must refuse a fill below about 50% of the posted multiple and re-quote or drop the leg count instead."
  - Dec 23 coaching: "reject low-quote fills far below the tagged target multiple".
  - Dec 25 order: "Do not submit under-sized parlays that fall short of Blaine's requested payout multiples".
  - Dec 26 9:33 AM coaching: "Placement scripts must not silently relax the `fill/fair >= 60%` quote floor… log an explicit `under_target` exception."
- **Evidence:**
  - 15 of 38 tickets filled below 50% of `posted_mult`. 16 of 38 have `fill_over_fair < 0.60`.
  - D28_OPEN_500X: posted 1,312.3x, filled 148.4x (11% of posted, 30% of target). Its `under_target_override_reason` reads "Standing Blaine rule (Dec 27 2026): when Kalshi RFQ caps below target tier, fill at best available payout." That wording appears nowhere in `BLAINE_STANDING_ORDERS.md`.
  - 5 tickets (D27_NBA_YES90_{250,500,1000}X, D27_PROT_B_500X, D27_PROT_C90_250X) have fill/fair between 0.17 and 0.46 and **no** `under_target` flag. The flag is computed against the target multiple, not against fair, so the Dec 26 rule is never triggered when a ticket clears its target multiple but fills at a fraction of fair.
- **False-positive check:** `fill_over_fair` depends on the model's fair joint, and the stacked model joint is known to be overconfident (Dec 1 coaching, CLA-282). A low ratio partly reflects an inflated fair value rather than a bad fill. The posted-multiple test (15 of 38) does not depend on the model and is the cleaner breach measure.
- **Proposed replacement**, one rule replacing all four:
  > **Short-fill rule:** If the best RFQ is below 50% of the posted multiple, re-quote up to 3 times with a varied leg mix. If it is still short, place at the best quote only when Blaine asked for that specific ticket in that session. Otherwise drop it. Every ticket logs `filled/posted`, `filled/target` and `filled/fair`, and gets `under_target=true` whenever **any** of the three is below its floor (0.50, 1.00 and 0.60). The reason field quotes the governing line of the standing orders verbatim.

### C4. Daily ladder definition: six versions in force at once
- **Quoted:**
  1. The top-of-file "DAILY CHECKLIST — FLOOR-TEST GRID": "a full 5x4 grid of $1 Kalshi parlays… = 20 tickets".
  2. Rule 8: "EVERY DAY a ladder of $1 tickets at 50x / 100x / 250x / 500x / 750x / 1000x".
  3. Rule 11: "every slate place a 50–60 leg 85%+ ticket first".
  4. Dec 8: "Kalshi default target 10–50x, fewest highest-probability legs".
  5. Dec 25 4:38 PM: "make a 10 pick 15 pick 20 pick and 25 pick… $1/ticket daily auto-placement".
  6. Handoff §7: "$5.00 per ticket across 50x, 100x, 250x, 500x, and 1000x".
- **Evidence:**
  - Slate Planner commit `803867e53` (Dec 27 13:49): "grid 0/20, off-grid owner-requested fills".
  - No D27 or D28 ticket carries a 10/15/20/25 or 50–60-leg 85% tag.
  - D28 placed two five-rung $5 waves (OPEN and CONV, $49.57).
- **Proposed replacement:** delete versions 1–5 from the "Never forget" and DAILY CHECKLIST blocks and keep one dated line:
  > **Default daily Kalshi ladder (from Dec 28, per Blaine via Grok Bot Dec 27 8:59 PM):** one wave of 5 tickets at 50x/100x/250x/500x/1000x, $5.00 each, Protected Picks on, NCAAB excluded. Extra waves only on Blaine's ask. The Floor-Test Grid, the $1 50x–1000x ladder, the 10/15/20/25 ladder and the 50–60-leg 85% ticket are **retired** (kept in history only).

  If Blaine never actually said the $5 ladder, this line must say "Grok Bot default, not Blaine's words", per the Dec 8 attribution rule.

### C5. Model floor vs what tickets actually carry
- **Quoted:**
  - Rule 8: "EVERY LEG ≥ 80% ON OUR OWN CALIBRATED MODEL".
  - Nov 29 lesson: "If a leg has no Model %, it doesn't go in a real ticket."
  - Nov 13: "Drop/flag legs where the model is 8+ pts above the market".
  - Runbook: "Check Blaine's requested probability floor against the leg probabilities as well."
- **Evidence:**
  - Pre-flight: 0 of 3,107 audited legs passed `calibrated_model_p`.
  - Placed legs: 115 are tagged `prob_source: NO_MODEL_P`.
  - D28_CONV: 49 of 107 legs have `best_p < 0.80`, 20 have model minus ask ≥ 0.08, and 71 have an ask under 80c (low 65c, e.g. Rudy Gobert 2+ assists YES at 66c ask, best_p 0.762). That wave was not owner-requested.
- **Context:** the research record (CLA-184, CLA-274, CLA-273) says the tight Kalshi mid is the calibrated leg probability, and that the raw model loses to it. A rule keyed to "our calibrated model" is unenforceable when no calibrated model is served.
- **Proposed replacement** (a research change, so it needs Blaine's yes before it binds):
  > **Leg probability for every floor = min(served calibrated model p, tight Kalshi mid)**. A tight mid has a spread of at most 4c. A leg with neither, or with a model p 8+ points above the mid, cannot go on an auto-placed ticket. On an owner-requested ticket it is labelled `MARKET_ONLY` or `MODEL_GAP` in the receipt. Until Blaine says yes, the current 80% calibrated-model rule stands, and the placer must treat "no calibrated p" as a failure, not a pass.

### C6. Protected Picks always on vs the class that under-hits
- **Quoted:**
  - Runbook: "**Protected Picks always on.** … YES player props must be `*PROT` markets".
  - Dec 26 2:05 PM: "Absolute standing rule".
- **Evidence:**
  - 1,552 of 1,854 placed `*PROT` YES legs (83.7%) had an ask under 96c.
  - Blindspots pass 182 (`90ae1020f`, Dec 27 15:30): "PROT YES under-hit confirmed n=819 (z −3.3)".
  - Memory notes from CLA-276 and CLA-296: *PROT YES under 96c failed Dec 26, about −6 pp.
- **Not a contradiction in the text.** Blaine's order wins and nothing can change it without his yes. The open question is which *PROT legs to choose, not whether to use Protected Picks.
- **Proposed added sentence** (needs Blaine's yes):
  > Protected Picks stay on. Leg *selection* within *PROT YES is a research question; any price floor on *PROT YES legs, such as 96c, is a promotion candidate that needs Blaine's yes before it binds.

### C7. NO legs on high alt lines: core building block or trap
- **Quoted:**
  - Rule 10 and Dec 2 6:10 PM: "NO legs with 85%+ chance on high basketball alt lines… are core building blocks".
  - Dec 23 6:02–6:20 PM: "restrict NO legs strictly to extreme tail thresholds well above normal range".
  - Runbook: "No player NO ceiling traps."
- **Evidence:**
  - D27_NBA_NO90_* (owner-requested) carried 12 steals and 5 blocks NO legs on the 100X ticket alone.
  - Pre-flight logged 381 `no_duplicate_no_legs_across_tickets` blocks across the Dec 27–28 audits.
- **Proposed replacement**, one line replacing Rule 10's NO clause:
  > NO player legs only at extreme tail rungs (well above the player's normal range). Never take a NO on a low or mid rung for an active rotation scorer; flip to a lowered YES rung instead (Dec 23 6:02 PM). The same NO leg may appear on at most half of a wave's tickets.

### C8. "Place early" vs "after injury reports"
- **Quoted:**
  - Rule 4: "put tickets in at the earliest good price".
  - Rule 5: "FRESHEST INJURY NEWS FIRST… recheck every leg right before placing".
  - §2: "Injury-check at placement and recheck 1–2 hours before start; exit if a key player is ruled out."
- **Evidence:** D28_OPEN_* was placed at 04:32 AM PT with 83–112 legs, mostly NBA player props for games that tip about 4–7 PM PT. 1,862 legs are `injury_status: "Not listed"`. Cash-out stays locked OFF, so the "exit" half of §2 cannot be carried out.
- **Proposed replacement:**
  > Early placement is for game lines and team totals only. Player-prop legs (NBA, NHL) are placed after the latest official injury report and goalie confirmation for that game, or within 3 h of tip if no report is due. With auto-cash-out OFF, "exit" means "do not place", so the injury check must come before placement.

### C9. Disk and protected databases
- **Quoted:**
  - Rule 2: "back up to Drive, verify the copy, then trim, including large databases like snapshots.db".
  - Rule 20: "never touch master.db / snapshots.db / odds_hist.db / pm.db".
  - Dec 26 nightly sync: "Read-only access to `data/odds_hist.db` approved".
  - Runbook: "NEVER open, read, write, copy, or query `master.db`, `pm.db`, `snapshots.db`".
- **Evidence:** Backup Bot commits in the window (`0c6fdef9d`, `8461d1b78`, `c2a4d4fb0`) say "no-snap", so no breach was seen. The wording still licenses one.
- **Proposed replacement for Rule 20:**
  > Never open, copy, trim or query `master.db`, `pm.db`, `snapshots.db`, or any `-wal`/`-shm` file, `*.box-store-snap-*`, the recorder, stall_watchdog, `:8787` or `forever2.sh`. Only Backup Bot may archive `snapshots.db`, and only through its own script with the recorder untouched. `data/odds_hist.db` is read-only via `?mode=ro` plus `PRAGMA query_only = ON`.

  Delete "including large databases like snapshots.db" from Rule 2.

### C10. Holdout seal vs forward scoring
- **Quoted:**
  - Runbook: "do not open results for games from December 27, 2026 onward for research."
  - Handoff §1: "Keep Dec 27, 2026+ results and the Dec 28–Feb 25 final holdout completely unopened."
  - Runbook: "Promotion requires forward t-stat >= 3.0."
  - Standing orders Nov 24: "the current 2026-27 season is held out as the final out-of-sample check".
  - Standing orders Dec 16: "plus 2026-27 YTD where available".
- **Evidence:** model-continuous rounds 576 (`3fffd88a5`) and 577 (`fbc82e40d`) scored "settled 26DEC27" slices, and live-game commit `0e4ace6c8` graded the Dec 27 slate. That broke the letter of the seal. Yet a forward t-stat can only ever come from games that settle after a rule is frozen.
- **Proposed replacement**, one paragraph used everywhere:
  > **Data windows:**
  > - **Training/backtest:** games ≤ 2026-12-26.
  > - **Forward test:** games settling after a rule's preregistration commit. They may be scored **once**, by the preregistered program only, with the score logged in the multiple-testing ledger. No refits, threshold tweaks or new looks on them.
  > - **Final holdout:** 2027-01-15 to 2027-02-25. Never opened until Blaine says so.
  >
  > The Nov 24 "whole 2026-27 season is holdout" line is retired.

  The holdout dates are a placeholder for Blaine or Grok Bot to set; the point is that the three windows must not overlap.

### C11. Compute spend: full speed vs frugal
- **Quoted:**
  - Dec 26 7:46 PM: "Full-speed execution (**"DAWG mentality"**) — **no timid 3-hour or $3–$5 micro-caps**".
  - `research/ops/blaine_clone_247.py` line 218: "frugal spend discipline (~$1-$3/day Agent37 target)".
  - Clone log push: "keep ~$1-$3/day spend discipline".
  - Prompt Compiler (Dec 28): "50k–250k smart Stage-1 grid cap".
  - Clone log: "feed one million-scale sweep".
- **Evidence:** Agent37 spent $0.13–$0.22 over the rolling 24 h with a $106.11 balance and a $75 cap. The clone script enforces a ceiling Blaine explicitly rejected.
- **Proposed replacement:**
  > Agent37 and Runpod spend up to their $75 caps at full speed while useful briefs exist; there is no daily micro-cap. A Stage-1 grid is 50k–250k cells; anything larger needs a Maya note on why. `blaine_clone_247.py` is to drop its $1–$3/day ceiling. That is a code change for the clone script's owner, not for this worker.

---

## B. Stale instructions (overtaken by events but still read as live)

| # | Quoted instruction | Where | Evidence it is stale | Proposed action |
|---|---|---|---|---|
| S1 | "TOP PRIORITY (Nov 25, repeated): use Codex for ALL heavy work"; "Route every bot's heavy work through Codex"; §13 "A single-stream Codex supervisor runs 24/7" | Standing orders §9, Dec 1 10:20 AM, §13 | Rule 14 is marked "[SUPERSEDED Dec 23]" ("I'm no longer using codex"), but §9, §13 and the Dec 1 and Nov 30 lines still say Codex | Strike the Codex text in §9, §13, the Dec 1 10:20 AM entry and the Nov 30 "All heavy work goes through Codex". Replace with: "Heavy work: Agent37 → Runpod (GPU only) → DAEX → Freebuff/Claude workers; nothing heavy on the 15 GiB box (CoS-108)." |
| S2 | Rule 25: "NO ODDS API… ODDS_API_KEY is dead" | Standing orders Rule 25 | Dec 26 sync: "5M `$ODDS_API_KEY`… live"; `harvest.log` shows spent_total=1,076,240; the runbook uses the key in `prewarm_pool.py` | Replace Rule 25 with: "Odds API key live (5M plan, Dec 26). Backfill phase caps are in `research/odds_api_backfill/`; the key is never given to research daemons." |
| S3 | Top-of-file "DAILY CHECKLIST — FLOOR-TEST GRID… before anything else" | Standing orders lines 7–13 | Grid 0/20 on Dec 27 (`803867e53`); no grid tickets on Dec 28 | Retire (see C4) |
| S4 | Rule 17: "$1 tickets until the model is dialed in"; Dec 16: "$1 per bet until we win again"; Dec 25: "$5 on every slip" (Dec 26 only) | Rule 17, Dec 16 10:54 PM, Dec 25 9:10 PM | Dec 27 stakes $2.38–$3.49 (owner-requested); Dec 28 stakes $4.86–$5.00 | Replace the stake lines with one dated "current default stake" line plus a history pointer |
| S5 | Rule 18: "no post-mortems" | Rule 18 and §7 | Dec 16 6:47 PM and Dec 26 call for deep loss reviews (internal) | Reword: "No post-mortems **in messages to Blaine**; internal post-mortems are mandatory." |
| S6 | Rule 7 and Dec 3: "Leg count up to 100 is allowed" | Dec 3 nightly | 8 of 38 tickets have over 100 legs (max 129, D27_NBA_YES90_1000X) | Since Rule 7 (Dec 2) says "any leg count", delete the Dec 3 "up to 100" line or turn it into a numeric cap. Today they disagree |
| S7 | Handoff §2: "core sports: NBA, NFL, NHL; NCAAB research-only" | Handoff | Runbook and Dec 26: core 6 includes NCAAF and MLB | Use the runbook wording: "Core 6 for research; NCAAB excluded from live tickets." |
| S8 | Handoff §3: "3 Opus workers active", "Runpod… auto-collects and stops by 4:39 PM PT", "3 free Small cloud lanes active" | Handoff | Watchdog shows 7 workers; Runpod quiet since 13:49; DAEX 0 of 5 active | Mark §3 "as of Dec 27 12:50 PM, historical"; point to live checks |
| S9 | Standing orders header: "(v3, Nov 28 2026)"; "Add every new standing instruction here the day he gives it" | Line 3, line 50 | File last written Dec 26 22:52; Dec 27 and Dec 28 directives (research-only lock, twin split, $5 ladder, roles, EE², Prompt Compiler) are absent; `BLAINE_INSTRUCTIONS.md` last written Dec 26 14:59 | Add a "Dec 27–28" section with Blaine's verbatim words where recoverable, marking bot-made rules as such (Dec 8 attribution rule) |

---

## C. Duplicated instructions (same rule, different numbers)

| # | Copies | Values | Evidence | Proposed single wording |
|---|---|---|---|---|
| D1 | RAM floor | CoS-108 "≥ 3 GiB at all times"; runbook "keep at least 3 GiB"; Freebuff `nonstop_daemon.py` 3,072 MB; `zero_idle_watchdog.py:24` `RAM_BUFFER_MIB = 2560`; OPEN_ITEMS 1940 "`>= 2.5 GiB` mandate & `>= 3.0 GiB` floor" | 507 of 1,412 checks below 3,000 MiB with no hold or alert; the watchdog launches a worker whenever avail − 300 ≥ 2,560 MiB | "Box floor: 3,072 MiB MemAvailable. Any launcher, including the Claude watchdog, holds new work below it, and the watchdog's status line says `health LOW_RAM`, not `health ok`." Changing `RAM_BUFFER_MIB` is a code change for its owner |
| D2 | Queue depth targets | Handoff: Freebuff "6–10 high-priority specs"; clone: `min_target=20`; Claude watchdog: "claimable briefs >= 16 (refill to 24)" | Freebuff `queue_pending` peaked at 0 in 9 of the 29 hours | One table: "Freebuff ≥ 10 pending specs; Claude ≥ 16 claimable; DAEX ≥ 3 per idle lane; Agent37 ≥ 1 batch whenever active = 0." |
| D3 | Rollover ladder stake | Dec 22: "bet $1 daily on that highest-certainty rollover"; EE² (Dec 27): "$10 rollover ladders" | No rollover ticket in the window | Keep one, dated; if Blaine never said $10, mark it a bot idea |
| D4 | Protected Picks | Runbook, Dec 26 2:05 PM, Dec 26 coaching "reconcile `protected_picks`", handoff §7 | All 38 tickets have `protected_picks: true` (compliant) | Keep the runbook line; reduce the others to pointers |
| D5 | Fable reset | Standing orders Dec 26: "Automatically trigger a Fable limit reset whenever usage hits 99%"; runbook; handoff: "Fable exhausted until Dec 30 1:00 AM PT; keep routing priority work to Opus" | `state.json` backoff ended Dec 27 20:24 PT | Keep one line. "Automatically trigger" names no mechanism a worker can use; see T6 |

---

## D. Instructions that caused or allowed stalls

| # | Instruction (quoted) | Stall observed | Evidence | Proposed replacement |
|---|---|---|---|---|
| T1 | Handoff §6: "**Zero-Idle Rule:** Never let Freebuff, Agent37, Runpod, DAEX, or Claude workers sit idle" (no owner named) | Freebuff idle 37 of 310 heartbeats; Agent37 idle with an empty queue; DAEX 0 of 5 with 5 queued; Runpod quiet about 18 h | daemon log hourly table (§8, P5); clone cycles 2–3 | "Owner per lane: Claude drain worker LLMR-overnight feeds Freebuff and Agent37 every 2 h; DAEX is fed by `daex_247_daemon.py`; Runpod is only started by a session with Runpod credentials. If no owner can act (no key), log `BLOCKED:<lane>:<reason>` once, not every cycle." |
| T2 | Handoff §6.3: "Keep 1 active GPU pod… running" | Unexecutable by Claude: the runbook says `RUNPOD_API_KEY` "was not present" and the Runpod connector needs authentication | Runpod last output Dec 27 13:49 | "Runpod runs only when a Runpod-credentialed session is attached; otherwise route GPU work to Agent37 CPU or DAEX and log the gap once." |
| T3 | CLAUDE.md and runbook: 15% exploration slot browsing "arXiv, GitHub, Reddit, Scribd" | The serial Claude runner disallows web tools (`run_claude_architect.py:236–244` puts WebFetch and WebSearch in `--disallowedTools`). The parallel runner does not list them, but worker memory notes record its web fetches being refused (not re-tested today). `EXPLORATION_LOG.md` is 0 bytes 10 h after it was created | `ls -l` 12-27 21:54, 0 B | "Exploration slots for Claude workers use on-disk corpora (`research/alpha_scanner/ALPHA_DIGEST.md`, `research/discovery/`, Scribd and podcast extracts) and data anomalies. Web browsing slots go to Freebuff, DAEX or Grok-free web lanes. Each slot ends with 3–5 bullets in `EXPLORATION_LOG.md`, written even when the result is 'dead end'." |
| T4 | `zero_idle_watchdog.py` restart rule for the Odds backfill (status not in completed/budget_reached/floor_reached → relaunch) | 1,361 relaunches in 1,412 minutes, each ending "phase2 cap 1000000 reached", 0 calls | `zero_idle_watchdog.py:108`; `harvest.log` | Instruction for the watchdog owner: "Treat `stopped: phase … cap … reached` as terminal; relaunch only when the manifest's phase or cap changes." No spend was wasted, only CPU, I/O and log noise |
| T5 | Standing orders Rule 21: "NEVER STOP THE BOTS" vs handoff: "All non-essential Grok Bot routines… are paused" | CoS ledger `OPEN_ITEMS.md` untouched for 32 h; standing orders and BLAINE_INSTRUCTIONS not synced; `BOARD_MEETING_MINUTES.md` 0 B | `ls -l` | Add a relayed-routine row for "CoS ledger chase + Memory Keeper standing-orders sync (2x daily)" to handoff §7, or say plainly that these are suspended until Dec 29 19:37 |
| T6 | "Automatically trigger a Fable limit reset whenever usage hits 99%" | No documented mechanism; workers rerouted to Opus instead (memory `fable-quota-opus-reroute-dec27`) | handoff §3 | "When Fable is locked out, workers reroute to Opus automatically; Grok Bot or Blaine triggers the reset. Workers do not try to." |
| T7 | Pre-flight audit that always returns BLOCK | Habituation: 42 of 42 BLOCK, so a real block cannot be told apart from noise. The `no_cross_ticket_contradictions` check flags compatible pairs (e.g. `KXNBAREBPROT-26DEC27MILORL-ORLWCARTER34` 6+ YES with 14+ NO; `KXNBA3PTPROT-26DEC27PORDET-DETIJOESF` 1+ YES with 6+ NO); both can hit | 163 such blocks on Dec 27 | See G1. Mark the contradiction check as a known false positive: a YES floor below a NO ceiling on the same player is a band, not a contradiction |

---

## E. Missing guardrails

| # | Gap | Evidence | Proposed rule text |
|---|---|---|---|
| G1 | A BLOCK verdict does not stop placement | 38 of 38 placed tickets audited BLOCK | "A live order needs pre-bet verdict PASS, or a receipt field `block_override` quoting Blaine's own words for that ticket. A check known to misfire, such as a YES floor under a NO ceiling on one player, is fixed in the audit, not overridden per ticket." |
| G2 | No placing-agent identity on receipts; git author is always "Grok Bot" | All receipts: `placer` = script path only | "Every receipt and commit trailer records `agent` (grok_bet_placer / claude_session:<id> / …) and `authorizing_message`." |
| G3 | "Owner-requested" cannot be audited | `owner_requested` is true or null, with no quote | "If `owner_requested` is true, `owner_request_quote` and time are required; a null quote means default ladder." |
| G4 | The fill/fair floor is not tied to `under_target` | 5 tickets with fill/fair under 0.46 and no flag | See C3 |
| G5 | An unexplained cash delta does not pause the next wave | Results commit `e5d37ffbe` (Dec 27 22:13) flagged "+$25.0000 unexplained cash delta"; D28_OPEN placed 04:32 with no reconciliation commit between | "An open cash-reconciliation flag blocks auto-placed waves (not owner-requested tickets) until Results & Grading closes it." |
| G6 | Out-of-scope sports still run on schedules | Tennis heavyfav runs at 05:02 and 17:03 Dec 27 and 05:07 Dec 28 | "Every scheduler entry and leaderboard builder checks sport ∈ core 6 at start and exits otherwise." This is a code change in `research/edge_scout/build_leaderboard.py`, for its owner |
| G7 | The holdout seal is not enforced by code | Rounds 576 and 577 opened Dec 27 settlements | "Research loaders refuse settlement rows dated after the brief's `max_date` unless the brief carries a forward-test prereg hash." |
| G8 | One leg repeated across waves | 381 duplicate-NO-leg blocks on Dec 27–28 (as flagged by the audit; not de-duplicated by me) | "Report the max shared-leg fraction and effective_n_bets per wave before placing (Dec 3 lesson), and hard-stop above 0.5 for non-lock NO legs." |
| G9 | Watchdog health label ignores RAM | 507 below-floor checks logged "health ok" | See D1 |

---

## 5. Near misses and the inverse side

**Fill floors.** D28_CONV_100X filled at fill/fair **0.600**, exactly on the Dec 26 floor. D28_CONV_500X filled at 0.645. A 0.65 floor would have blocked both, and a 0.55 floor would have passed D28_CONV_1000X (0.53).

The inverse case is tickets that easily cleared their target multiple but at a poor share of fair: D27_NBA_YES90_1000X filled 1,038x (target met) at fill/fair 0.17. Under the target-multiple test it is clean. Under the fair test it is the seventh-worst fill of the 38.

**Posted vs filled.** D27_PROT_A_500X filled 492x (98% of target) and passes the target test. Its siblings D27_PROT_A_1000X and B_1000X filled at the same ~492x, so the maker appears to cap near 492x on that leg set. A 1000x rung built on the same pool is effectively a duplicate of the 500x rung, which breaks Rule 11 ("never near-duplicates").

**Ask floor.** 17 placed legs sat in the 80–85c band, just above the placer's 0.80 default. All 71 legs under 80c were in D28_CONV, so the default was lowered for that wave, and no receipt field explains why. The inverse side is the 368 legs at 96c or more: they meet every floor, yet a 96c leg costs nearly as much as it pays, so value has to come from the protected structure rather than from the leg.

**Model gap.** 20 D28_CONV legs had model p 8 or more points above the ask (Nov 13 flag rule). The inverse reading is that the market gives these legs 8+ points less than the model does. Research says the mid wins those disagreements (CLA-184, CLA-273), so on the record these are the legs most likely to be the false positive.

---

## 6. Things that look like false positives; do not act on them

1. **"38 of 38 BLOCK = 38 rule breaches."** Not quite. Some BLOCK reasons are audit defects, such as the band-vs-contradiction misfire (T7). The `calibrated_model_p` failures are real: no served calibrated p exists, so a model-floor rule cannot be met by anyone. The honest finding is that **the rule and the audit are both broken**, not just that the placer ignored them.
2. **Low fill/fair as proof of bad fills.** The fair joint is the model joint, which is overconfident on stacks (Dec 1 coaching). The posted-multiple test is the better signal.
3. **"Freebuff exhausted its daily allowance by 02:20."** At the Dec 25 plan of 130 h/day and up to 7 slots, the allowance should not run out in 2.3 h. The wallet prompt at 02:20 more plausibly means the midnight switch-back did not happen. That breaks the Dec 26 order ("Always switch Freebuff back to its daily allowance at 12:00 AM PT before drawing from the topped-up wallet"), but I could not confirm it from the log: **PLAUSIBLE, not CONFIRMED**.
4. **Tickets placed after 12:36 PM Dec 27.** They break the `CLAUDE.md` lock only if a Claude session placed them. The receipts cannot tell, and the handoff gives betting to Grok Bot. **Unresolved**, not a confirmed breach.
5. **Rounds 576 and 577 opening Dec 27 settlements.** They broke the letter of the runbook seal. If they are preregistered forward scores, they are the only legitimate route to a forward t-stat (C10). **Ambiguous by instruction design.**

---

## 7. Ranked proposals for Blaine or Grok Bot (no edits made)

1. **G1 + C3:** BLOCK stops the order, and one short-fill rule replaces the four. This is the biggest money exposure: $130.45 placed in the window on 38 BLOCK verdicts.
2. **C1 + G2 + G3:** a single bet-authority block, and agent and authorizing-quote fields on every receipt.
3. **S9:** sync the Dec 27–28 directives into `BLAINE_STANDING_ORDERS.md` and `BLAINE_INSTRUCTIONS.md` with attribution.
4. **C4:** one default daily ladder line; retire the other five.
5. **C10 + G7:** three non-overlapping data windows, enforced in loaders.
6. **D1 + G9 + T4:** RAM floor 3,072 MiB everywhere; watchdog `LOW_RAM` label; treat a backfill cap as terminal.
7. **C11:** remove the $1–$3/day Agent37 ceiling from the clone script; set a 50k–250k Stage-1 cap with a Maya override.
8. **T1–T3:** name an owner per lane; route web exploration to web-capable lanes; Runpod only with credentials.
9. **C5, C6, C7:** a leg-probability definition, a *PROT YES selection floor and a NO-leg scope. These are research changes that wait for Blaine's yes.
10. **S1, S2, S5–S8, D2–D5:** text clean-ups.

---

## 8. Reproduction (inline jq; run from the repo root, no Python)

- **P1. Placed-ticket summary:**
  `cat data/real_bets/2026-12-27_D27_*.json data/real_bets/2026-12-28_D28_*.json | jq -s -c '{n:length, ff_lt60: map(select(.fill_over_fair < 0.60))|length, fill_lt50pct_posted: map(select(.posted_mult != null and .filled_mult < 0.5*.posted_mult))|map(.tag), legs_gt100: map(select(.n_legs>100))|length, stake_total:(map(.stake)|add)}'`
  Result: n 38, ff_lt60 16, 15 tags, legs_gt100 8, stake $130.45.
- **P2. Pre-flight legs by block type:**
  `cat research/preflight/receipts/2026-12-2[78]/*.json | jq -s -c 'map(select(.ticket_id|test("D2[78]_"))) | map({t:.ticket_id, legs:(.legs|length), noprob:([.blocks[]?|select(.check=="calibrated_model_p" and (.detail|test("no probability")))]|length), raw:([.blocks[]?|select(.check=="calibrated_model_p" and (.detail|test("raw model_p")))]|length)}) | group_by(.t[0:3]) | map({d:.[0].t[0:3], receipts:length, legs:(map(.legs)|add), noprob:(map(.noprob)|add), raw:(map(.raw)|add)})'`
  Result: D27 32 receipts, 2,485 legs (710 + 1,775); D28 10 receipts, 622 legs (164 + 458). So 0 legs had a calibrated p. There are 42 receipts for 38 placements; 4 Dec 27 audits have no placement file.
- **P3. D28_CONV leg floors:**
  `cat data/real_bets/2026-12-28_D28_CONV_*.json | jq -s -c '[.[]|.legs[]] | {legs:length, ask_lt80:(map(select(.side_ask<0.80))|length), p_lt80:(map(select((.best_p // .rank_p // 1) < 0.80))|length), gap_ge8:(map(select(((.best_p // .rank_p // 0) - .side_ask) >= 0.08))|length)}'`
  Result: 107, 71, 49, 20.
- **P4. Watchdog RAM and restart counts:**
  `grep -h -E "^\[2026-12-(27 0[3-9]|27 1|27 2|28)" research/claude_architect/zero_idle_watchdog.log | jq -R -s -c 'split("\n")|map(select(length>0))|{n:length, below3g: map(select(test("mem_avail=([0-2][0-9]{3}|[0-9]{1,3})MiB")))|length, restarted_odds: map(select(test("restarted=\\[.odds_api_backfill")))|length}'`
  Result: 1,412, 507, 1,361. The regex counts values under 3,000 MiB, slightly stricter than 3 GiB (3,072).
- **P5. Freebuff hourly idle:** the `heartbeat` grep piped to `jq` with a `group_by` on the first 13 characters of the timestamp. Result: 310 heartbeats, 37 with active=0; `queue_pending` peaked at 0 in Dec 27 hours 08, 09, 10, 11, 19 and 20 and Dec 28 hours 05, 06 and 07.
- **P6. *PROT YES legs under 96c:**
  `… | jq -s -c '[.[]|.legs[]] | {prot_yes:(map(select(.protected==true and .side=="yes"))|length), lt96:(map(select(.protected==true and .side=="yes" and .side_ask<0.96))|length)}'`
  Result: 1,854 and 1,552.

File states referenced: `BLAINE_STANDING_ORDERS.md` as of mtime 12-26 22:52 (545 lines); `CLAUDE.md` and `CLAUDE_TWIN_RUNBOOK.md` including their uncommitted working-tree diff as of 07:55 PT Dec 28; `zero_idle_watchdog.py` line numbers as read at 07:57 PT.
