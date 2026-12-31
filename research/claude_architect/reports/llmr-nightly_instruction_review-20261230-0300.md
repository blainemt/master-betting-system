# Nightly instruction review: 2026-12-30 03:00 PT slot (written 03:01–03:30 PT)

**Worker:** Claude Architect, Worker 6. **Brief:** LLMR-nightly_instruction_review-20261230-0300 (offload of a paused routine).
**Persona:** The Archivist. Every instruction below is quoted exactly as it stands in its file, with the line number, so that nothing is lost or paraphrased into a different rule.
**Window reviewed:** Dec 29 03:00 PT to Dec 30 03:00 PT (24 hours).
**Output type:** proposals only. I did not edit any instruction file, production file, daemon or queue. I placed no orders and sent no RFQs or messages. I opened no SQLite database.
**Previous review:** `research/claude_architect/reports/llmr-nightly_instruction_review-20261228-0300.md` (41 proposals). No Dec 29 review exists. §9 tracks which Dec 28 proposals were adopted.

---

## 0. Summary

**What changed since Dec 28.** `BLAINE_STANDING_ORDERS.md` was rewritten on Dec 29 and Dec 30. It now opens with a "CURRENT ACTIVE RULES — READ FIRST" block (lines 3–74), last synced Dec 30 at 12:50 AM, and that block supersedes everything older. This closes the Dec 28 sync gap (proposal S9).

The runbook and `CLAUDE.md` were not updated to match. Below that block, 540 lines of superseded rules are still printed as live text. **The new block and the old layers now disagree on six live-betting questions:**
- who may bet;
- whether NCAAB legs are allowed;
- the price band;
- whether research may go live without Blaine's yes;
- where the holdout starts;
- what a short fill should do.

**What the fleet did in the window** (each line gives my source):

| Lane | What it did | Source |
|---|---|---|
| Live Kalshi | **47 orders placed, $132.30 staked** across 11 waves (OPEN, RINSER ×8 variants, RETRY, PM, NBANHL, LIVE, LIVE80, NIGHT_2); 12 of the 47 are top-ups of an earlier combo. 34 carry a reason field quoting a Blaine request; 5 (D29_OPEN, 07:28) are the default ladder. | `data/real_bets/2026-12-29_D29_*.json` |
| Pre-bet audit | Only **6 audit receipts, all for D29_OPEN, all `UNVERIFIED`**, mostly because there was no saved injury report, player status list or goalie data. **33 of 47 orders have no audit receipt at all.** They went through **nine one-off scripts** (`dec29_live/place.py`, `dec29_live80/runlive.py`, `dec29_pm/place.py`, `dec29_nbanhl/place.py`, `dec29_retry/quote.py`, three `dec29_rinser/*`, `dec29_night2`). 9 say `skipped_user_directed_oneoff`. | `research/preflight/receipts/2026-12-29/`; receipts `placer`, `prebet_audit_verdict` |
| NCAAB | **1,258 of 2,316 placed legs (54.3%) were NCAAB (`KXNCAAMB*`), on 35 of 47 orders**; another 13 were NCAAF. The runbook still says "No CBB/NCAAB legs on live tickets". | receipts, ticker match |
| Protected Picks | 14 orders ($35.48) have `protected_picks: false`, all of them team-line-only RINSER/NIGHT_2 tickets. 19 orders carry 0 `*PROT` legs. | receipts |
| In-play | 10 orders ($22.48) were entirely in-play legs. Their labels said 50X–1000X; they filled at **1.8x–10.1x** (D29_LIVE_1000X filled **2.23x**). | `D29_LIVE_*`, `D29_LIVE80_*` |
| Results (from already-written grading commits only) | Dec 28: **1W/30L, −$148.13** (`937c3e784`). Dec 29: 24 settled LOST −$125.48 plus one cash-out +$0.96 (`6152d4bfa`), 10 live tickets LOST −$22.48 (`04fe02d73`), D29_NIGHT_2 LOST −$2.00 (`0f3d86329`). Cash went from <redacted> to <redacted>, with 0 open. | git log |
| Live-path code changes | **Four research changes went into the live placement path with no recorded Blaine yes:** GB-206 (`10e679182`: `max_ask 0.95`, two vetoes, "LIVE" at BH q = 0.18–0.24); GB-209 R2 (`6961a257d`: two promoted models, `MB_PROMOTED_MAINLINE_GATE=1` default ON); the NO-high tiebreaker (`5517e7d84`, "Grok Bot decision — NOT Blaine's rule"); and the liquidity preference (`e4aa2a84c`, default ON). `PAPER_TEST_READY.md` still says "0 candidates". | git show; `research/main_line_75/SCOREBOARD.md`; clone log cycles 9–15 |
| Claude workers | **`in_prog=0` on 844 of 1,033 watchdog checks (81.7%)**, while every line said `health ok` and 16–37 briefs were claimable. **0 reports were written from Dec 29 03:00 to Dec 30 01:13**; 25 were written from 01:13 to 03:04, after the 1:00 AM reset. The serial drain loop logged 4 starts, 4 `rate_limited` ends and 2,715 holds. | `zero_idle_watchdog.log`, `runs.jsonl`, report mtimes |
| Box RAM | 430 of 1,033 checks were below 3,072 MiB, 101 below 1,024 MiB (low 711 MiB at 02:xx Dec 30). `ram_held` was never set. The watchdog logged no lines from 03:00 to 05:01 Dec 29. | `zero_idle_watchdog.log` |
| Odds backfill | Relaunched on **707** checks, each ending "phase2 cap 1000000 reached". This is unchanged since Dec 28 (T4). | same |
| Freebuff | Dec 29 ran well (4.6 of 6 research slots on average). **00:01–00:48 Dec 30: the main loop crashed about every 10 s with `NameError("name 'pane' is not defined")`**, from the midnight-reset patch `1b330d009`. It was fixed at 00:53 (`621f9bbf7`). Afterwards about 1.9 of 6 research slots were active, with 68–79 briefs pending, and 5 research sessions between 00:01 and 02:21 ended "Your session ended before this request started" with 0 writes. | `nonstop_daemon.log` |
| Agent37 / DAEX / Runpod | Agent37: queue 0, active 0–6, rolling spend $4.06–$4.69 a day. **The clone script logged "> $3.0/day discipline ceiling: throttle paid compute" in 7 of 7 cycles**, against Blaine's Dec 26 "no timid… $3–$5 micro-caps". DAEX: 1–5 of 5 lanes. Runpod: producing (GB-209/210). Its balance is *projected* ("No account-level Runpod API key on box"). | `BLAINE_CLONE_LOG.md` cycles 9–15; OPEN_ITEMS Dec 29 11:36 PM |
| Out of scope | Edge Scout **tennis** heavyfav ran twice (05:01 and 17:04 Dec 29). | `02301e85d`, `e9511abda` |
| Ledgers | `EXPLORATION_LOG.md` 0 B (created Dec 27 21:54, 53 h ago); `research/dreamer/REVIEWS/` empty; `BOARD_MEETING_MINUTES.md` 0 B for 51 h; `UPTIME_LOG.md` first appeared at 02:47 Dec 30. | `ls -l`; clone log cycle 15 |

**Progress toward the targets, stated plainly.** Blaine's target is "0 misses period" (Dec 29 8:25 PM). Ticket-level results were 1 win in 31 on Dec 28 and 0 settled wins on Dec 29. The research scoreboard has one main-line cell at or above 75%: NHL Kalshi main props at 77.9% pre-holdout (`research/main_line_75/SCOREBOARD.md:32`). NFL props sit at 59.5%. The gap is real and measurable. The instruction fixes below remove the places where rules disagree or cannot be carried out, so that measured results reflect the model rather than procedure.

**The four most expensive problems:**
1. **A one-off script bypasses every gate** (§E G1). The Dec 17 and Dec 23 lessons already ban this. On Dec 29, 33 of 47 orders still went through per-wave scripts with no audit receipt.
2. **Research went live without the yes the runbook requires** (§A C4). Four live-path changes were wired default-ON, at BH q 0.18–0.24, while the promotion register says 0 candidates.
3. **The NCAAB rule flipped in the standing orders but not in the runbook** (§A C2). It flipped on the strength of a quote the archive itself tags `[REMARK]`. 54% of Dec 29 legs were NCAAB.
4. **The price band contradicts the only *PROT YES class research found to hold** (§A C3). `max_ask 0.95` drops every 96c+ `*PROT` leg, and "prefer 0.87–0.92" steers selection into the band that graded −4.6 pp against the ask.

**Counts:** contradictions 10, stale 9, duplicated 5, stall-causing 6, missing guardrails 8. That makes **38 proposals**, plus §9's status table for the 41 Dec 28 proposals. None of the proposed wording is in force. Each needs Blaine or Grok Bot to accept it.

---

## 1. Scope, method and limits

- **Instruction files read:**
  - `BLAINE_STANDING_ORDERS.md`: 661 lines, mtime Dec 30 01:09. I read lines 1–140 in full and 555–661 in full, and grepped the middle.
  - `CLAUDE.md` (20 lines, mtime Dec 29 22:25) and `CLAUDE_TWIN_RUNBOOK.md` (248 lines, mtime Dec 28 00:05).
  - `CLAUDE_HANDOFF_DEC27_TO_DEC29.md` (mtime Dec 27 21:46).
  - `research/memory/BLAINE_INSTRUCTIONS.md` (3,634 lines; last full scan Dec 30 12:02 AM), grepped for the Dec 29–30 quotes.
  - `research/memory/TOP_RULES_FOR_GROK.md` line 20.
  - The tail of `research/chief_of_staff/OPEN_ITEMS.md`, and `research/dreamer/BLAINE_CLONE_LOG.md` cycles 9–15.
  - `research/ops/INSTRUCTION_AUDIT_2026-11-25.md` (mtime Dec 15). It has not been updated since, so it gives no Dec 29 evidence.
- **Fleet evidence read:**
  - All 47 `data/real_bets/2026-12-29_D29_*.json` receipts, placement-time fields only, and all 6 Dec 29 pre-flight receipts.
  - `zero_idle_watchdog.log`, `runs.jsonl`, `state.json`, `queue.json`, the Freebuff `nonstop_daemon.log`, and report mtimes.
  - `git log --since 2026-12-29T03:00` (about 100 commits), plus `git show --stat` on the four live-path commits.
  - `research/main_line_75/{FINDINGS,SCOREBOARD}.md`, `research/creative/2026-12-30_win_loss_tier_attribution.md` and `research/live_snipe/leg_policy_v2.json`.
- **Tools:** `python3` asked for approval in this runner. Every count comes from inline `jq` and `grep` (programs in §10).
- **Holdout:** I read no settlement or leg result for Dec 27 or later. The results quoted come from already-committed grading messages. The GB-206 and GB-209 holdout figures are quoted from their own written reports, as evidence of an instruction conflict, not as research evidence.
- **Not verified:**
  - Blaine's chat transcripts (not on disk). I relied on the archive's quotes.
  - Which agent ran each one-off script.
  - Whether the cash-out `QKKXJ3XET` was Blaine's own. `research/live_tracker/cashout_monitor/LIVE_ENABLED` is absent, so the automated monitor did not do it.
  - The in-game state of each leg at fill.
  - Dabble slips for Dec 29.
- **Attribution limit:** every commit is authored "Grok Bot". In addition, `BLAINE_INSTRUCTIONS.md` labels Blaine's own messages with the speaker "Grok Bot (pos N)", for example line 1334 "**Grok Bot** (pos 11446): 'You didn't place it and we don't have a no college rule wtf??'". I treat those as Blaine's words because the archive does. The speaker field itself is a defect (G2).

---

## A. Contradictions (instructions that cannot all be obeyed at once)

### C1. Who may place live bets (carried over from Dec 28 C1, now sharper)
- **Quoted:**
  - `CLAUDE.md:1`: "**HARD OVERRIDE (Dec 27, 2026 12:36 PM PT):** RESEARCH ONLY. Do NOT place live Kalshi bets and do NOT change live model/production code until Blaine explicitly says otherwise."
  - `CLAUDE.md:8`: "Blaine directed on December 27, 2026 that Claude Code act as an operational twin of Grok Bot: place bets when Blaine asks".
  - `CLAUDE_TWIN_RUNBOOK.md:13`: "An interactive session acting for Blaine has full authority to place bets when Blaine asks".
  - `CLAUDE_TWIN_RUNBOOK.md:22`: "Place live bets only when Blaine requests them".
  - `BLAINE_STANDING_ORDERS.md:54`: "**(×5) Daily autonomous ladders (Dec 27–28):** 2 sets daily (~4:30 AM PT and ~3:25 PM PT)… placed autonomously".
  - `:136` Rule 3: "PLACE BETS ON YOUR OWN JUDGMENT, EVERY SLATE, WITHOUT REMINDERS".
  - `:70`: "**(×1) Assume Kalshi is Blaine (Dec 29, 9:44 AM):** 'assume everything that's done in kalshi is me there's no funny business'".
- **Evidence:**
  - D29_OPEN_* (07:28) is an autonomous ladder, which the runbook's "only when Blaine requests" forbids and line 54 requires.
  - `CLAUDE.md` gives the same agent class a lock and a betting role, eight lines apart.
  - No receipt names the placing agent.
- **Proposed replacement**, one block placed in `CLAUDE.md` line 1 and runbook §Authorization:
  > **Bet authority (Dec 30 sync).**
  > - Grok Bot's Bet Placer places the two daily autonomous ladders (standing orders line 54) and any ticket Blaine asks for.
  > - A Claude Code session may place a ticket only when Blaine's own message in that session asks for it, and only after the Dec 27 12:36 PM research-only lock is lifted in Blaine's words, recorded here with date and time. Until then Claude sessions prepare dry runs only.
  > - Claude workers, Freebuff, DAEX and Agent37 never place, modify or RFQ live orders.
  > - "Assume Kalshi is Blaine" (Dec 29 9:44 AM) covers orders that have no receipt in `data/real_bets/`. It does not excuse a missing receipt for any order a bot placed.

### C2. NCAAB on live tickets
- **Quoted:**
  - `CLAUDE_TWIN_RUNBOOK.md:20`: "**No CBB/NCAAB legs on live tickets:** the existing betting exclusion and both `fast_parlay_placer.py` and `prewarm_pool.py` exclude NCAAB by default. Do not use `--include-ncaab` for live tickets unless Blaine directly changes this."
  - `BLAINE_STANDING_ORDERS.md:48`: "**(×14) NCAAB allowed:** Men's college basketball is ALLOWED (Dec 29: 'we don't have a no college rule'; 'Catch college basketball up too')."
  - `:121` ATTRIBUTION RULE: "never record Blaine's questions or remarks as his rules or orders".
  - `BLAINE_INSTRUCTIONS.md:1334`: "[REMARK][ACTIVE] `Dec 29, 2026, 9:06 AM PST` … 'You didn't place it and we don't have a no college rule wtf??'"
  - `:482` (Dec 21 3:01 PM): "You seem to be doing bad at college basketball so just do nba or nhl/nba".
  - `:444` lesson: "uncalibrated NCAAB paper-model legs… killed every settled ticket both nights".
- **Evidence:**
  - Commit `399c8881c` (21:25 Dec 29) opened the placer to NCAAB "per Blaine's NCAAB-allowed rule".
  - 1,258 of 2,316 Dec 29 legs were NCAAB (RETRY 59–62 of 78–81 legs; PM 32–55 of 42–81 legs). The per-ticket counts come from a college-wide ticker match, so they may include a few of the 13 NCAAF legs.
  - D29_RINSER_CBB's own `oneoff_note` at 8:59 AM calls it a "one-off exception to no-CBB rule". So the flip came 7 minutes later, from the 9:06 AM message.
  - GB-206's report (line 22) finds "NCAAB TOTAL YES: 500 legs, 82.4% hit at 86.0% ask (−3.6pp)".
- **Reading:** "we don't have a no college rule" is a direct statement of Blaine's policy. Blaine's newest direct words override older rules (`CLAUDE.md:10`), so NCAAB is allowed. The runbook is stale on this point. The archive's `[REMARK]` tag and the standing orders' "(×14) rule" tag disagree about the same sentence, which needs fixing either way.
- **Proposed replacement** for runbook line 20:
  > **Sports.** Core 6: NBA, NFL, NHL, NCAAB (men's), NCAAF, MLB. No soccer, tennis, UFC or women's college basketball. NCAAB legs are allowed on live tickets (Blaine, Dec 29 9:06 AM: "we don't have a no college rule"; 8:41 PM: "Catch college basketball up too"). They pass the same model gate and floor as every other leg. GB-206's NCAAB total YES veto is a Grok Bot rule, not Blaine's.

  Also re-tag `BLAINE_INSTRUCTIONS.md:1334` as `[RULE]`, because the standing orders now rely on it.

### C3. Price band vs Protected Picks vs research
- **Quoted:**
  - `BLAINE_STANDING_ORDERS.md:62`: "**(×2) 87%+ per-leg hard floor and sweet spot (Dec 30, 12:26 AM):** Both daily 50x–1000x ladders use a hard 87%+ floor on both `model_p` and ask… max ask remains 0.95… prefer asks of 0.87–0.92 over 0.93–0.95".
  - Blaine's actual words (`TOP_RULES_FOR_GROK.md:20`): "dial in the best 87%+ per leg bets because we don't need as many legs".
  - `:58`: "*PROT is always ON for player props."
  - Runbook line 21: "safe `*PROT YES` player floors".
- **Evidence:**
  - `leg_policy_v2.json` has `min_ask 0.87`, `max_ask 0.95`.
  - The cap comes from GB-206, whose own table marks it "LIVE" at q = 0.18 / 0.24 / 0.24 and z 1.43 / 0.89 / 0.83 (report lines 89–91).
  - Claude research says the opposite for *PROT YES (memory CLA-871): "`max_ask 0.95` (GB-206) excludes 96c+ *PROT YES (36/36…)". On 214 graded *PROT YES legs, hit minus ask is −4.6 pp.
  - Memory CLA-276/296 and the Dec 28 review C6: *PROT YES under 96c failed Dec 26, about −6 pp.
- **Reading:** Blaine set only the 87% floor. The 0.95 cap and the 0.87–0.92 preference are bot rules folded into his line without attribution, which breaks the ATTRIBUTION RULE. The two research streams also measure different sets. GB-206 pools all legs; the Claude work is *PROT-specific. **Neither clears t ≥ 3.0.**
- **Proposed replacement** for line 62:
  > **(×2) 87%+ per-leg floor (Blaine, Dec 30, 12:26 AM: "dial in the best 87%+ per leg bets because we don't need as many legs").** Both daily ladders use model_p ≥ 0.87 and ask ≥ 0.87. *[Grok Bot GB-206/GB-208 decisions — NOT Blaine's rule, research-grade, q ≥ 0.18:]* max ask 0.95; prefer 0.87–0.92. Open conflict: Claude research (CLA-808/871) finds *PROT YES ≥ 96c is the calibrated class, and the 0.95 cap removes it. Resolve with one preregistered *PROT-only test before either rule is called proven.

### C4. Research-to-live gate vs what went live
- **Quoted:**
  - Runbook line 26: "No research change goes into live parlays, Dabble slips, or live model code until Blaine has seen it and said yes… Promotion requires forward t-stat >= 3.0."
  - Standing orders (Dec 26 nightly sync, in the "Grok + Claude co-Head Coach loop" item): "**Nothing from the Grok + Claude research loop enters live parlays, Dabble slips, or live model code until Blaine approves it**".
  - `:44`: "new research rules go live only after Blaine says yes".
  - `:1`: "**NEVER ask Blaine questions…**".
  - `:73`: "[Grok Bot decision… NOT Blaine's rule]: … NO on a high number beats YES on a low number… live from the 4:30 AM ladder".
- **Evidence:**
  - `6961a257d` changed `mandatory_model_gate.py` and `game_line_model.py` and added `promoted_mainline_models.py`. SCOREBOARD.md:110 reads "Promoted Live into `research/live_snipe` Model Gate (`MB_PROMOTED_MAINLINE_GATE=1`, default ON)".
  - `10e679182` changed `leg_policy_v2.{py,json}`.
  - `5517e7d84` changed `fast_parlay_placer.py`, `leg_policy_v2.py` and `prewarm_pool.py`.
  - `e4aa2a84c` changed `leg_policy_v2.{py,json}` and `prewarm_pool.py`.
  - The clone log, cycles 9–15, reads "PAPER_TEST_READY has 0 approved candidates" every cycle.
  - I found no Blaine quote approving any of the four.
- **Why it matters:** "never ask" and "nothing goes live without his yes" can only both hold if a yes arrives unasked. In practice the gate was skipped instead.
- **Proposed replacement**, one paragraph replacing the three gate lines:
  > **Research-to-live gate.** A research change reaches live code only when both hold:
  > 1. Forward t ≥ 3.0 (or BH q < 0.05 on preregistered forward data).
  > 2. A row in `research/ops/LIVE_CHANGES.md` quoting Blaine's yes with date and time.
  >
  > Candidates are listed without a question in a "Ready for your yes" block in the morning brief. Listing a candidate is not a permission prompt under Hard Rule #1, and silence is not a yes. A live-path change without that row ships default OFF. Grok Bot's own tiebreakers and caps may go live only when they are labelled "Grok Bot decision" and logged in the same file. GB-206 R1a–c, the GB-209 promoted gate, the NO-high tiebreaker and the liquidity preference need a row or a default-OFF flip. That is a code action for their owners, not for this worker.

### C5. Three holdout definitions
- **Quoted:**
  - Runbook line 26: "do not open results for games from December 27, 2026 onward for research."
  - SCOREBOARD.md:4: "Strictly pre-holdout (`game_date < 2026-12-28`). Holdout window (`2026-12-28..2027-02-25`) untouched."
  - GB-206 report line 5: "Dec 28+ holdout evaluated **one-shot** on locked rules only".
  - This brief: "Evaluation data must be dated on or before 2026-12-26".
- **Evidence:**
  - GB-209 trains on Dec 27, which the runbook seals.
  - SCOREBOARD.md:32 reports "Holdout Dec 28–29: 83.7% (n=491)" four lines after saying the window is "untouched".
  - GB-206 scored 1,533 NCAAB holdout legs (line 98).
  - The forward tracker graded Dec 29–30 (`61f369dd1`, `669d7bfe3`).
- **Proposed replacement**, one paragraph for the runbook, standing orders and every brief template:
  > **Data windows (single definition):**
  > - **Training/backtest:** games ≤ 2026-12-26.
  > - **Forward:** games from 2026-12-27 until the final holdout starts. Each preregistered rule may score them **once**, logged in the multiple-testing ledger; no refits.
  > - **Final holdout:** 2027-01-15 → 2027-02-25, never opened without Blaine's words.
  >
  > The phrases "Dec 27+ sealed" and "holdout 2026-12-28..2027-02-25" are retired.

  The final-holdout dates are a placeholder for Blaine or Grok Bot to set. The point is that the three windows must not overlap.

### C6. Best-effort fill vs payout-multiple floors
- **Quoted:**
  - `:52`: "**(×7) Best-effort fills (Dec 23–29):** 'Try your best to fill make that a rule' / 'fill to the best of your ability' / 'thats a standard rule btw' — fill every qualifying ticket promptly at the best available quote".
  - `:618` (Dec 25, 11:04 AM): "Do not submit under-sized parlays that fall short of Blaine's requested payout multiples".
  - The Dec 11 coaching ("refuse a fill below about 50% of the posted multiple") and Dec 23 9:30 AM coaching ("reject low-quote fills far below the tagged target multiple"), both still in the file.
- **Evidence:**
  - 13 orders filled below half their target and 14 below half their posted multiple.
  - D29_LIVE_1000X filled 2.23x and D29_LIVE80_1000X filled 5.13x.
  - D29_NBANHL_1000X filled 312.5x, below its own 500X sibling at 588.2x (execution audit `db9a6c1fb`).
- **Reading:** Blaine's newest words win, so best-effort filling is the rule. The older lines now contradict it and should be retired, not obeyed.
- **Proposed replacement:** delete the Dec 11, Dec 23 9:30 AM and Dec 25 11:04 AM floor sentences, and keep:
  > **Fills:** fill every qualifying ticket at the best available quote (Blaine, Dec 23 5:02 PM / Dec 27 12:32 PM / Dec 28 5:31 PM / Dec 29 7:49 PM). Re-quote up to the placer's max rounds first. A ticket that fills below its rung is **re-labelled by its filled tier** (see G4), and the morning brief reports filled/target for every rung.

### C7. "Never live" vs Blaine-requested live ladders
- **Quoted:**
  - `:137` Rule 4: "never live".
  - `:368`: "Bets are placed BEFORE the games start, never live or in progress (Blaine, Dec 1 2026, 3:34 PM PT)."
  - Dec 23 4:49 PM: "for these parlays feel free to add locks from current games if need be".
  - Receipts: "Blaine requested $2.50 live/today Dec 29 ladder".
- **Evidence:** 10 all-in-play orders ($22.48). Memory CLA-884: in-play legs ran −3.6 pp against the ask (t −1.77); *PROT YES under 96c in-play ran −8.5 pp; mixed tickets filled at eff 0.20 against 0.53.
- **Proposed replacement** for Rule 4's "never live":
  > Default ladders are pregame only. In-play legs go on a ticket only when Blaine asks for a live or "today" ticket (Dec 23 4:49 PM; Dec 29). Such tickets are labelled `LIVE`, priced by the live-state model at accept time, and reported by filled multiple, not by the 50X–1000X label.

### C8. Protected Picks scope
- **Quoted:**
  - Runbook line 19: "Every Kalshi parlay ticket must use Protected Picks."
  - Standing orders Dec 26 2:05 PM: "every Kalshi parlay ticket must have Protected Picks enabled, never unprotected".
  - `:58`: "*PROT is always ON for player props."
  - This brief: "Protected Picks stay on for Kalshi parlays".
- **Evidence:**
  - 14 team-line-only orders have `protected_picks: false`, each with `prot_note: "no player props on this ticket"`.
  - 10 LIVE orders have `protected_picks: true` with 0–2 `*PROT` legs. So the flag does not record the leg mix.
- **Proposed replacement:**
  > **Protected Picks:** every player-prop YES leg on a Kalshi parlay is a `*PROT` market. A ticket with no player props records `protected_picks: "n/a (no props)"`, not `false`. Every receipt records `prot_legs` and `prop_legs`; a ticket with `prop_legs > prot_legs` on YES props fails.

### C9. Compute order and spend
- **Quoted:**
  - Runbook line 110: "Prefer free compute first, then the cheapest suitable cloud… offload… to Agent37, Runpod, or DAEX Cloud".
  - `:36` (Blaine, Dec 29 11:23 PM): "**Heavy compute goes to Runpod first until its usage/credit is exhausted, then Agent37 only.** … This supersedes every earlier heavy-compute order."
  - Dec 26 7:46 PM: "**no timid 3-hour or $3–$5 micro-caps**".
  - Clone push (all 7 cycles): "Agent37 rolling 24h spend $4.xx > $3.0/day discipline ceiling: throttle paid compute" and "keep ~$1-$3/day spend discipline".
  - Runbook line 188: "`RUNPOD_API_KEY`, which was not present".
- **Evidence:**
  - The clone script contradicts two of Blaine's orders on every cycle.
  - CoS-111 notes "No account-level Runpod API key on box; connector snapshot is projected by hourly cost and must be refreshed to detect top-ups". So "until exhausted" is measured by projection.
- **Proposed replacement**, runbook line 110:
  > Heavy compute: **Runpod first until its credit is exhausted, then Agent37 only** (Blaine, Dec 29 11:23 PM). Each lane is capped at its $75 cap; there is no daily micro-cap. DAEX, Freebuff and Claude do non-heavy and LLM research. Runpod exhaustion is read from `runpod_budget_state.json`; if the balance is projected rather than read, the router logs `projected` on every switch.

  For the clone script's owner: delete the `$3.0/day` ceiling and the "~$1–$3/day" push text (Dec 28 C11, still open).

### C10. Memory-service rule vs newest-words-win
- **Quoted:**
  - `:14`: "**[Grok Bot team decision, Dec 30 2026 — NOT Blaine's rule] Query memory before acting:** '… query the memory service at http://127.0.0.1:8798/query … and treat anything returned as known, not new.'"
  - `CLAUDE.md:10`: "Blaine's newest direct instructions override older or bot-made rules."
- **Evidence:**
  - Claude workers cannot run `curl` or WebFetch (`run_claude_architect.py` disallows them), so the rule cannot be carried out in this lane.
  - "Treat anything returned as known" lets a retrieved old rule outrank a newer one. The NCAAB flip (C2) is the live example: an Oct–Dec ban and a Dec 29 allowance both sit in memory.
- **Proposed replacement:**
  > Memory-service hits are **context, not orders**. When a hit conflicts with the CURRENT ACTIVE RULES block, the block wins. When two hits conflict, the newer dated Blaine quote wins. Lanes without local HTTP access (Claude workers) read `TOP_RULES_FOR_GROK.md` instead.

---

## B. Stale instructions (overtaken by events but still read as live)

| # | Quoted instruction | Where | Evidence it is stale | Proposed action |
|---|---|---|---|---|
| S1 | "Read `/workspace/master-betting/CLAUDE_HANDOFF_DEC27_TO_DEC29.md` immediately on session start." / "Grok Bot paused its recurring routines on December 27… until the December 29, 7:37 PM PT reset" | `CLAUDE.md:15`; runbook line 212 | The handoff period ended Dec 29 19:37. Grok routines committed all through Dec 29 (Results & Grading, Slate Planner, Blindspots) | Replace with "Handoff Dec 27–29 is historical; read the CURRENT ACTIVE RULES block of the standing orders on session start." |
| S2 | "DAILY CHECKLIST — FLOOR-TEST GRID (… must check this EVERY slate, before anything else)… 20 tickets" | standing orders lines 123–129 | Slate Planner `7e207279e` still logs "Dec 28 grid 0/20". It is superseded by the line 54 ladders and was flagged Dec 28 (S3) | Move it under a "Retired rules" heading: "Retired Dec 27–28; replaced by line 54." |
| S3 | "25. NO ODDS API: … ODDS_API_KEY is dead" | line 158 | The 5M key has been live since Dec 26; `prewarm_pool.py` uses it; GB-209 uses "real 0.87-0.92 OddsAPI alts" (`1968b0e19`). Flagged Dec 28 (S2) | "Odds API key live (5M plan, Dec 26). Never passed to research daemons." |
| S4 | "17. STAKES AND SIZE: $1 minimum per ticket…" / "The placer defaults to $5 per ticket, so always pass `--stake`." | line 150; runbook line 22 | Current rule line 63: "$2.50/ticket until first 250x+ win (placed on/after Dec 29), then $5…". Dec 29 OPEN/PM used $5 (before the 8:32 PM rule) | Runbook: "Stake = `research/bankroll/stake_schedule.py` output unless Blaine names a stake; always pass `--stake`." Retire Rule 17 |
| S5 | "…then trim, including large databases like snapshots.db" | Rule 2, line 135 | Conflicts with the protected-DB rule; flagged Dec 28 (C9), unchanged | Delete the clause; add "Only Backup Bot archives `snapshots.db`, through its own script." |
| S6 | 29 mentions of Codex (e.g. line 343: "NCAAB… rebuild runs via Codex") | standing orders | Line 69: "No Codex (Dec 23, 8:14 PM)"; Codex Manager was rewritten (`3009c317b`) | Strike the Codex routing text, or prefix each with "[retired Dec 23]" |
| S7 | "Leg count up to 100 is allowed…" | line 437 | Rule 7 says any count; Blaine Dec 30: "we don't need as many legs"; Dec 29 tickets ran 2–95 legs | Delete; Rule 7 plus the 87% line govern |
| S8 | "# Blaine's standing orders (v3, Nov 28 2026)" | line 119 | 540 lines below the Dec 30 block are marked "superseded" yet still read first by bots that start at "Never forget" (line 132: "READ THIS FIRST") | Two "READ FIRST" headers compete. Rename line 132 to "History (superseded where the CURRENT ACTIVE RULES block differs)" |
| S9 | Runbook line 21: "Current research priority (December 27): find profitable 85%+ and 90%+ legs" | runbook | Floor is now 87% (Dec 30) | "Current research priority: 87%+ legs on the model's side (Dec 30)." |

---

## C. Duplicated instructions (same rule, different numbers)

| # | Copies | Values | Evidence | Proposed single wording |
|---|---|---|---|---|
| D1 | Box RAM floor | CoS-108 "≥ 3 GiB at all times"; runbook "at least 3 GiB"; `zero_idle_watchdog.py` `RAM_BUFFER_MIB = 2560` (Dec 28) | 430 of 1,033 checks below 3,072 MiB, 101 below 1,024 MiB, all `health ok`, `ram_held` never set; CoS 11:20 PM sweep reports "OOM kills, intermittent :8787 outage/timeouts" | "Floor 3,072 MiB MemAvailable. Launchers hold new work below it; the watchdog prints `health LOW_RAM`." (Code change for the watchdog owner; repeated from Dec 28 D1.) |
| D2 | Leg floor knobs | Line 62 says 87%; superseded line 116 says 85%; D29_OPEN `prob_floor_note` "0.90" and "fallback to 0.85"; LIVE80/NIGHT_2 "80% per Blaine 8:56 PM"; runbook "85%+ and 90%+"; placement command line 74 sets **five** knobs (`GB198_KQ_GATE_FLOOR`, `--model-gate-floor`, `--prob-floor`, `--prob-floor-fallback`, `--min-price`) | `507b08360`: "honor GB198_KQ_GATE_FLOOR so 0.85 ladders aren't refused at 0.90", so the knobs disagreed and blocked a ladder | "One variable, `MB_LEG_FLOOR`, read by every gate. A named-ticket floor from Blaine overrides it for that ticket only and is written on the receipt." |
| D3 | Ladder times | Line 54: "~4:30 AM PT and ~3:25 PM PT"; Dec 28 handoff: one $5 wave; Rule 3: "every slate" | D29_OPEN placed 07:28, D29_PM 15:30 | Keep line 54 and add "actual placement time and any delay reason are logged on the receipt". |
| D4 | Claude personality | `CLAUDE.md:5`: "Claude Architect workers: The Architect/Professor"; roster line 111: "Freebuff / Codex Manager / Claude Bridge — The Workforce"; this brief: "The Archivist" | Harmless; three sources | "The brief's personality wins; otherwise `CLAUDE.md` line 5." (`CLAUDE.md` already says so, so the roster should point there.) |
| D5 | Queue depth targets | Clone `min_target=20` (Freebuff pending files); handoff "6–10"; Claude "≥ 16, refill to 24" | The clone pushed "Freebuff queue thin (9 < 20)" at 12:44 and 19:44 while 5–6 of 6 slots ran. After midnight, pending reached 68–79 with 1–3 running | Measure **slots busy**, not files pending: "Freebuff ≥ 5 of 6 research slots busy; if pending ≥ 20 and slots < 3, alert `FREEBUFF_UNDERFILL`." |

---

## D. Instructions that caused or allowed stalls

| # | Instruction (quoted) | Stall observed | Evidence | Proposed replacement |
|---|---|---|---|---|
| T1 | "Automatically trigger a Fable limit reset whenever usage hits 99%" (Dec 26); handoff "keep routing priority work to Opus"; runbook "Restarting workers does not fix a rate limit. Check `state.json` for backoff." | **About 22 hours with 0 Claude reports**; `in_prog=0` on 844 of 1,033 checks; serial drain 4 starts → 4 `rate_limited`, 2,715 holds; `state.json` `consecutive_rate_limits: 10` | Watchdog log; `runs.jsonl`; report mtimes (first at 01:13 Dec 30); OPEN_ITEMS 11:20 PM: "Claude Bridge (rate-limited; last output Dec 28 12:20 PM PT; 23 queued)" | "When `consecutive_rate_limits ≥ 3`, the replenisher reroutes queued briefs to the next available model (memory note `fable-quota-opus-reroute-dec27`) within 15 min and logs it. The watchdog prints `health CLAUDE_IDLE` when in_prog = 0 for 30 min with claimable ≥ 1. Grok Bot or Blaine triggers the Fable reset; workers do not." |
| T2 | `zero_idle_watchdog.py` relaunches the odds backfill unless its status is completed, budget_reached or floor_reached | 707 relaunches, each ending at the phase-2 cap | Watchdog log | Repeated from Dec 28 T4: "Treat `stopped: phase … cap … reached` as terminal." |
| T3 | "Always switch Freebuff back to its **daily allowance at 12:00 AM PT** before drawing from the topped-up wallet" plus Dec 17 lesson "it gets put into the script itself" | The patch `1b330d009` (23:24) put the switch-back into the loop untested; **47 minutes of `NameError` every ~10 s** at the reset; after restart about 1.9 of 6 research slots were busy with 68–79 briefs pending | `nonstop_daemon.log` 00:01–00:48; fix `621f9bbf7` 00:53 | "Any change to a 24/7 daemon's main loop ships with a dry run of the new branch (`--selftest`) before it is live. A loop error repeated 3 times in 60 s disables the new branch and keeps the old path running." |
| T4 | Rule 5: "FRESHEST INJURY NEWS FIRST… recheck every leg right before placing, drop Q/O/D"; line 50: "playing time is tablestakes!!!" | Every D29_OPEN audit returned `UNVERIFIED`: "no saved nba injury report for 2026-12-29", "no player status list for nba", "no goalie data". The tickets were placed anyway. Memory CLA-871: 3 Out players were still listed at 83–97c after the note; 2 passed the 6 h rule | `research/preflight/receipts/2026-12-29/*.json` | "If the injury snapshot for the slate is missing or older than 90 min before the earliest tip on the ticket, player-prop legs are dropped from autonomous ladders and team-line legs remain. One ESPN GET at submit refreshes the status (CLA-871)." |
| T5 | `CLAUDE.md`: "Reserve ~15% of non-Grok research cycles… log takeaways in `research/alpha_scanner/EXPLORATION_LOG.md`"; "run weekly/monthly/quarterly KPI reviews in `research/dreamer/REVIEWS/`" | `EXPLORATION_LOG.md` 0 B for 53 h; `REVIEWS/` empty; `BOARD_MEETING_MINUTES.md` 0 B for 51 h | `ls -l`; clone log | Repeated from Dec 28 T3, plus: "The ideas feeder (`8b131b9ed`, 23 child briefs) tags 1 in 7 briefs `EXPLORATION` and that brief's runner appends its 3–5 bullets to `EXPLORATION_LOG.md`. The weekly KPI review is a scheduled brief, Sundays 06:00 PT." |
| T6 | Clone push: "Queued directives look too small (no 1000x/EE²/million-scale keywords): push the fleet to think 1000x" | Fired in cycles 9–15 regardless of output; it scores the wording of a brief, not its result. 20 of the 25 Claude reports that landed were successive "Follow-through on report" passes of one family (CLA-868 → 887) | Clone log; report list | "Queue health is judged by completed briefs and new forward tests per day, not by keywords. A follow-through chain stops after pass 3 unless the last pass changed a number." |

---

## E. Missing guardrails

| # | Gap | Evidence | Proposed rule text |
|---|---|---|---|
| G1 | **One-off placement scripts bypass the audit and the shared validator.** This is the third occurrence, after the Dec 17 and Dec 23 lessons, which both say "Route every live Kalshi order through a shared validator". | 33 of 47 Dec 29 orders came from 9 per-wave scripts with no pre-flight receipt; 9 more say `skipped_user_directed_oneoff`; the 5 audited were `UNVERIFIED` and placed | "Only `fast_parlay_placer.py` (or a script importing its `submit()`) may sign Kalshi orders. `kq.req` refuses POST to `/portfolio/orders` and `/communications/rfqs` unless the caller passes a pre-flight receipt id. A Blaine one-off still gets an audit; it is recorded, and an audit failure does not block a ticket Blaine named, but the receipt must exist." (Code change for the `kq.py` owner.) |
| G2 | No agent identity; Blaine's archive speaker field says "Grok Bot" | All receipts; `BLAINE_INSTRUCTIONS.md:1334`, `:544`, `:736` | "Receipts and commits carry `agent` and `session_id`. The archive's speaker field records the author (`Blaine`) separately from the channel (`via Grok Bot`)." |
| G3 | `owner_requested` is not filled | Null on 45 of 47 orders, although 34 quote a Blaine request in `allow_under_target_reason` | "`owner_requested: true` plus `owner_request_quote` and `owner_request_time` whenever a reason field cites Blaine; null means default ladder." |
| G4 | Tickets are labelled by target, not by result | D29_LIVE_1000X filled 2.23x; D29_NBANHL_1000X filled 312.5x | "The receipt `tag` keeps the target, and a `filled_tier` field (nearest rung at or below the fill) is what briefs and dashboards report." |
| G5 | Live-path research changes need a recorded yes and a default | C4 | "`research/ops/LIVE_CHANGES.md` row with Blaine's yes, or the flag defaults OFF; CI test fails a live-path commit whose flag defaults ON with no row." |
| G6 | Out-of-scope sports still run on schedules (repeated from Dec 28) | Tennis heavyfav at 05:01 and 17:04 | "Every scheduler entry checks sport ∈ core 6 at start and exits otherwise." (Code change for `research/edge_scout/` owner.) |
| G7 | Stakes have no step-down | Line 63 steps up after 250x+ wins only; cash <redacted> → $215.47 on Dec 29 | *For Blaine's decision, not a rule:* "After two consecutive slates with 0 ladder wins, autonomous ladders stay at the schedule's base stake ($2.50) until a 250x+ win." Blaine-requested tickets are unaffected. |
| G8 | Watchdog `health ok` ignores both RAM and idle workers | 1,033 of 1,033 lines `health ok` while RAM was under the floor 41.6% of the time and workers idle 81.7% | See D1 and T1: `health` becomes the worst of {RAM, CLAUDE_IDLE, ODDS_LOOP}. |

---

## 5. Near misses and the inverse side

**Floors.**
- D29_OPEN_1000X: "tier not buildable at 0.90 (22 legs at 0.90)", so it fell back to 0.85. Only 22 legs cleared 0.90. At Blaine's new 0.87 floor the pool sits between those two counts. The inverse reading: a 1000X rung built at 0.87 must carry more legs than "we don't need as many legs" implies, or it will under-fill.
- D29_NIGHT_2: "only 2 legs passed both checks" at 0.80. That is the clean case of a floor working as designed: the ticket shrank instead of breaking the gate.

**Band edges.** The 0.95 cap removes 96c+ legs, and 0.87 is the floor. A *PROT YES leg at 95.5c passes; one at 96.0c is dropped. The Claude research line (96c+) and the GB-206 line (≤ 0.95) sit one cent apart, on opposite sides. That is why the conflict must be settled by one preregistered *PROT-only test (C3).

**Fills, near target.**
- D29_NBANHL_500X filled 588x against a 500x target, a pass by 18%. Yet it took only 37% of its posted 1,573x.
- D29_PM_1000X filled 1,111x, passing its target, at 79% of posted.
- The inverse: rungs that clear the target can still leave most of the posted value with the maker.
- D29_NBANHL_1000X (312.5x) paid *less* than its 500X sibling. The 1000X rung was in effect a 250X ticket.

**RAM.** 101 checks were below 1,024 MiB, and the low point was 711 MiB at 02:xx Dec 30, while 7 Claude workers ran. That is within about 0.7 GiB of the Dec 26 incident level (864 MiB free, Chrome crash).

**Claude lane.** The first non-zero `in_prog` after 19:59 came at 20:xx, but the first report landed at 01:13. Workers claimed briefs and hit the provider lockout without producing output, so "in progress" was not proof of work.

---

## 6. Things that look like false positives; do not act on them

1. **"NCAAB legs lost the Dec 29 tickets."** I did not open any Dec 29 leg result, and none may be opened for research. The 54% NCAAB share is an exposure fact, not a cause.
2. **GB-209's NCAAB ML "beats market LL by −0.01414" (SCOREBOARD.md:128).** A log-loss gain of that size over a closing market on 13,738 games is far outside every prior NCAAB result in this repo (memory: NCAAB legs null vs mid). Its feature set adds "+3,705 pregame steam/sharp" rows, which can carry closing information. **PLAUSIBLE leak, not verified.** Also, the same scoreboard reports a holdout number while calling the holdout untouched (C5).
3. **GB-206's "0.96–0.98 ultra-safe rung trap".** The rule is marked LIVE at q = 0.18–0.24 and z 0.83–1.43. That is not significant even before correction. The Claude *PROT ≥ 96c finding is not t ≥ 3 either. **Neither side is confirmed.**
4. **The cash-out `QKKXJ3XET` +$0.96.** It is not a breach of "auto-cash-out OFF". `LIVE_ENABLED` is absent, and "assume everything that's done in kalshi is me" (Dec 29 9:44 AM) covers a manual action. **No action.**
5. **14 `protected_picks: false` orders.** They are not Protected-Picks breaches under the standing-orders scope (props only), because none carries a player prop. They breach only the runbook's wider wording (C8).
6. **The five D29_OPEN `UNVERIFIED` audits.** "UNVERIFIED" is not "BLOCK". The audit could not see injury data, which is the T4 data gap, not a leg defect.

---

## 7. Ranked proposals for Blaine or Grok Bot (no edits made)

1. **G1:** one signing path for Kalshi orders, with an audit receipt required even for one-offs. This is the third repeat of a known lesson, and $132.30 was placed on Dec 29 with 33 orders unaudited.
2. **C4 + G5:** a `LIVE_CHANGES.md` yes-row or default-OFF for GB-206, GB-209, the NO-high tiebreaker and the liquidity preference.
3. **C1:** one bet-authority block, fixing `CLAUDE.md` lines 1 and 8 and runbook lines 13 and 22.
4. **C2 + C3:** fix the runbook NCAAB line, attribute the 0.95 cap and 0.87–0.92 preference to Grok Bot, and run one *PROT-only band test.
5. **C5:** one data-window paragraph in all three files and all brief templates.
6. **T1 + G8 + D1:** an automatic model reroute on repeated lockouts; watchdog `CLAUDE_IDLE` and `LOW_RAM` health labels.
7. **T4:** injury-snapshot freshness gates player props on autonomous ladders.
8. **C6 + G4 + C7:** retire the old fill floors; report the filled tier; label live tickets.
9. **T3:** daemon main-loop changes need a self-test and an automatic fallback.
10. **C9:** remove the clone script's $3/day ceiling.
11. **C8, C10, S1–S9, D2–D5, T2, T5, T6, G2, G3, G6, G7:** text clean-ups and small code items for their owners.

---

## 8. Instruction files: which state the line numbers refer to

- `BLAINE_STANDING_ORDERS.md`: mtime 2026-12-30 01:09:43, 661 lines.
- `CLAUDE.md`: mtime 2026-12-29 22:25:23, 20 lines.
- `CLAUDE_TWIN_RUNBOOK.md`: mtime 2026-12-28 00:05:02, 248 lines.
- `BLAINE_INSTRUCTIONS.md`: mtime 2026-12-30 00:03:27, 3,634 lines.
- `leg_policy_v2.json`: as read at 03:05 PT Dec 30 (it is modified in the working tree).

Other bots edit these files during the night, so re-check the mtimes before quoting the line numbers.

---

## 9. Status of the Dec 28 proposals (41)

| Dec 28 item | Status at Dec 30 03:00 | Evidence |
|---|---|---|
| S9 sync the Dec 27–28 directives | **Adopted** | Standing orders lines 3–74 (Dec 29–30); `29d9ce853`, `45a4ecb69` |
| C4 one ladder line | **Partly**: line 54 added; Floor-Test Grid checklist still at line 123 | `7e207279e` "grid 0/20" |
| S1 Codex | **Partly**: line 69 and roster; 29 mentions remain | grep count |
| C3 short-fill rule | **Superseded** by Blaine's best-effort rule (line 52); old floors still in the file | C6 |
| G3 owner quote | **Partly**: reason fields quote Blaine; `owner_requested` null on 45/47 | G3 |
| C1, G1, G2, G5, G6, G7, D1, T1–T4, C9, C10, C11, S2, S5 | **Not adopted** | §A–E above |
| C5, C6, C7 (research changes) | **Overtaken**: GB-206/208 set a band without Blaine's yes | C3, C4 |
| G4 fill/fair flag | Moot under best-effort fills; replaced by G4 here | — |
| D2–D5, S3, S4, S6–S8, T5–T7, G8, G9 | Not adopted; T5 (CoS ledger) is resolved: OPEN_ITEMS written Dec 29 23:53 | `ls -l` |

Adoption rate: 1 fully adopted, 4 partly, about 30 not adopted, the rest overtaken. The items not adopted are mostly code changes for owners, not instruction text. Three of them recurred on Dec 29 with larger effects: the odds relaunch loop (707), the RAM label (430 checks), and tennis (2 runs).

---

## 10. Reproduction (inline jq; run from the repo root, no Python)

- **P1. Dec 29 orders:**
  `cat data/real_bets/2026-12-29_D29_*.json | jq -s -c '{n:length, stake:(map(.stake)|add), pp_false:(map(select(.protected_picks!=true))|length), aud:(group_by(.prebet_audit_verdict|tostring)|map({k:.[0].prebet_audit_verdict|tostring,n:length})), live_tix:(map(select((.live_legs // 0)>0))|length), legs:(map(.n_legs)|add), cbb_legs:([.[]|.legs[]?|select((.ticker // "")|test("NCAAMB"))]|length), fm_lt_half_target:(map(select(.target_multiple>0 and .filled_mult < 0.5*.target_multiple))|length)}'`
  Result: 47, $132.30, 14, {UNVERIFIED 5, null 33, skipped_user_directed_oneoff 9}, 10, 2,316, 1,258, 13. (A broader `KXNCAA` match returns 1,271, because it also catches 13 NCAAF legs.)
- **P2. Placer paths:** `cat data/real_bets/2026-12-29_D29_*.json | jq -r '.placer' | sort | uniq -c`. Result: 14 `fast_parlay_placer.py`; 33 across 9 one-off scripts.
- **P3. Watchdog:** `grep -h -E "^\[2026-12-(29 0[3-9]|29 1|29 2|30 0[0-2])" research/claude_architect/zero_idle_watchdog.log | jq -R -s -c 'split("\n")|map(select(length>0))|map({m:(capture("mem_avail=(?<m>[0-9]+)MiB").m|tonumber), ip:(capture("in_prog=(?<q>[0-9]+)").q|tonumber), rs:(capture("restarted=(?<r>[^|]*)").r)})|{n:length, below3072:(map(select(.m<3072))|length), below1024:(map(select(.m<1024))|length), min:(map(.m)|min), ip0:(map(select(.ip==0))|length), odds_relaunch:(map(select(.rs|test("odds")))|length)}'`
  Result: 1,033, 430, 101, 711, 844, 707.
- **P4. Serial drain:** `grep -h -E "ts_pt\": \"2026-12-(29T(0[3-9]|1|2)|30T0[0-2])" research/claude_architect/runs.jsonl | jq -s -c 'group_by(.event)|map({k:.[0].event,n:length})'`. Result: end 4 (all `rate_limited`), hold 2,715, start 4.
- **P5. Freebuff:** the heartbeat grep for the window piped to `jq` capturing `research=` and `queue_pending=` and grouping by hour. Result: 223 heartbeats, mean 4.64 research slots; 1.8–2.0 in hours 00–02 Dec 30 with 74–79 pending. Then `grep -c "NameError" … nonstop_daemon.log` limited to `2026-12-30 00:`. Result: one error about every 10 s from 00:01:24 to 00:48:50.
- **P6. Claude report gap:** `find research/claude_architect/reports -maxdepth 1 -name "*.md" -newermt "2026-12-29 03:00" -printf "%TY-%Tm-%Td_%TH:%TM %f\n"`. Result: 25 files, the earliest at 2026-12-30 01:13.
