## >>> CURRENT ACTIVE RULES — READ FIRST (ladder floor 85% per Blaine Dec 30 2026, 8:34 AM PT; previously synced Dec 30 2026, 12:50 AM PT; otherwise last synced Dec 29 2026, 11:52 PM PT). These supersede anything older below. <<<
**Context graph & full archive:** `research/memory/TOP_RULES_FOR_GROK.md` (top 40 one-liners for always-on memory) | `research/memory/CONTEXT_GRAPH.md` | `research/memory/context_graph.json` (2,086 fine-grained nodes, 406 edges) | `research/memory/REPEATED_AS_NEW.md` | `research/memory/FORGOTTEN.md` | `research/memory/BLAINE_INSTRUCTIONS.md` (54/54 agents scanned, 3,356 Blaine messages, Oct 20–Dec 29 2026).

### CORE RULES (repeated most — read first)
- **Dec 29 10:28:20 PM PT (repeatedly stated — ×35 full-history):** "Ok so don’t ask me stuff that you know the answer too remember I trust you to make the right decision"
- **Dec 29 10:28:40 PM PT (repeatedly stated — ×3 full-history):** "Be really really smart about EVERYTHING"
- **Dec 29 10:29:00 PM PT (repeatedly stated — ×25 full-history):** "See I’ve told you that a million times you just never remember so pleaseee fix that"
- **Dec 29 10:26:30 PM PT (repeatedly stated — ×25 full-history):** "I meant to say keep context to remember everything"
- **Never ask / autonomous execution (×35):** Never ask Blaine questions, choice menus, or permission prompts (except genuine sign-in/OTP gates, deposits/withdrawals, or unasked external sends); pick the best safe default and execute.
- **Never forget / keep full context (×25):** Maintain full-history scan (`scan_raw/*.jsonl`), `BLAINE_INSTRUCTIONS.md`, `CONTEXT_GRAPH.md`, and `FORGOTTEN.md`; spot-check recall and iterate every night.
- **Always be running (×22):** Keep going nonstop with continuous self-prompting and 24/7 research loops; never pause or stall.
- **Blaine rule change (Dec 30 2026, 8:34 AM PT): per-leg floor is 85%, not 87%.** Both daily 50x–1000x ladders and any re-run use a hard 85%+ floor on `model_p` and ask, including fallback (placer/gate/preplacement defaults now 0.85). This supersedes the Dec 30 12:26 AM 87% floor. Everything else unchanged: forward recalibration (recal_p >= 85% floor and recal_p >= side ask + Kalshi fee), side-first, mandatory model gate, max ask 0.95, vetoes, *PROT for player props, $2.50 stake per stake_schedule. Preferred ask band now starts at 0.85 (0.85–0.92).
- **[Grok Bot team decision, Dec 30 2026 — NOT Blaine's rule] Query memory before acting:** "Before acting on any Blaine instruction or making a betting decision, query the memory service at http://127.0.0.1:8798/query (or the memory MCP) and treat anything returned as known, not new."
- **[Grok Bot decision, Dec 30 2026 ~3:30 AM PT — GB-210 Round 3] Ladder ranking + 3PM gate:** v2 sweet-spot ranking applies a -0.03 penalty to NCAAB game-total legs and a +0.0297 boost to NBA spread legs in the board's top-10% confidence tier (alt_legtype_ranking, default ON, ranking only); NBA 3PM props get a bounded NBA_PROP_3PM_HYBRID blend in the promoted model gate (MB_3PM_HYBRID_BLEND, default ON, max +/-0.02, fallback to base); 87% floor, 0.95 max ask, side-first, model_p >= ask and vetoes unchanged.

### ENFORCEMENT UPDATE (Dec 29 2026, 11 PM PT)
See research/ops/FORGOTTEN_ENFORCEMENT.md for the item-by-item status of all 28 FORGOTTEN.md entries. The historical check below is superseded wherever that update records a fix.
- **Daily communication:** Morning brief at 7:40 AM PT in research/ops/daily_output/briefs/latest.md; Grok Bot delivers it to Blaine and publishes research/ops/daily_output/jetpost/daily_update.md to the Jetpost daily log.
- **Daily agent round table:** 10:30 AM PT, queued through research/ops/daily_brief.py round-table.
- **Autonomous operations:** Change routines and Google Drive/Sheets backups and trackers without asking Blaine.
- **Research ideas (not betting mandates):** Generate a large volume of ideas from publications, studies, and quant data; model granular matchup factors (height, physicality, recent form, motivation, officials, hidden locks); test right-tail/alt-line ceiling breakout YES models in all six core sports, separately per sport.
- **Execution:** Stop pushing back or stalling; carry out what Blaine asked.

### NOT YET ENFORCED (verified Dec 29 2026, 11:52 PM PT)
- **Verified FIXED & LIVE (cleared from gaps):**
  - **Bot profiles & personalities (commit `3009c317b`):** Directly verified in `/home/box/agent-data/agents/*/profile.json` across all 51 active betting bots — 49/51 carry their roster personality, "WE hit our targets" mindset, "decide, don't ask Blaine… be really smart about everything", and "never raise disk issues"; Optimist & Pessimist intentionally keep their psych-experiment roles while carrying never-ask, smart, and no-disk-issues. Live Parlay Sniper NCAAB ban removed; Codex Manager Codex routing removed. (2 Daymaker job bots + 1 retired Polisher excluded.)
  - **Heavy-compute Runpod→Agent37 order (commit `48a7dd133`):** Verified `research/runpod_gpu/runpod_budget.py` enforces all 3 checks (`BALANCE_FLOOR_USD = 2.0`, `SPEND_CAP_USD = 75.0`, `CREDIT_RE`/HTTP 402 credit error) and logs switches to `runpod_budget_switches.jsonl`; wired into 11 worker/orchestrator scripts (`runpod_batch.py`, `runpod_orchestrator.py`, `agent37_247_daemon.py`, `agent37_runner.py`, `auto_replenish.py`, `fleet_supervisor.py`, `cos108_offload.sh`, `gb200_supervisor.py`, `lane_refill_watchdog.py`, `run_freebuff.py`, `run_opencode.py`).
  - **Stakes, 87% floor (GB-208), best-effort fills, Firecrawl 45k cap, Dabble 16-leg enforcement, daily round table:** Confirmed in `research/ops/FORGOTTEN_ENFORCEMENT.md`.
- **Still NOT YET ENFORCED / awaiting first live verification:**
  1. **Side-first full selector (`research/creative/side_first_selector.py`) — SHADOW ONLY / OFF:** Hard side-first gate is ON by default in v2, but full selector stays shadow-only until the 4:40 AM PT read-only comparison proves gain.
  2. **Daily GitHub Pro mirror (`sync_mirror.sh`, 2:00 AM PT) — AWAITING FIRST RUN:** Cron is active and scrubbed (`404ceeaca`), pending first scheduled 2:00 AM PT push.
  3. **Weekly full Google Drive backup (Sundays 12:20 AM PT) — LOCAL QUEUE ONLY:** Verified locally in `/var/tmp/master-betting-backups/drive_upload_queue`; Drive upload requires Backup bot's Google Drive connector.
  4. **Morning brief & Jetpost daily log delivery (7:40 AM PT) — CONNECTOR-DEPENDENT:** Local generation automated (`research/ops/daily_output/`); chat delivery and Jetpost publish still require Grok Bot / connector.

### HEAVY-COMPUTE ORDER (Blaine, Dec 29 2026, 11:23 PM PT — CoS-111)
- **Heavy compute goes to Runpod first until its usage/credit is exhausted, then Agent37 only.** Automatically return to Runpod when it has usable credit again. Tracking: research/runpod_gpu/runpod_budget.py (balance floor $2; existing $75 Runpod spend cap). DAEX, Freebuff and Claude keep their non-heavy and LLM research roles. Never run heavy compute on the shared control-plane box. This supersedes every earlier heavy-compute order.

### ACTIVE RULES — ONE LINE PER RULE (newest wins, ranked by full-history repeat count)
Source: Full-history scan of Blaine's verbatim words across all 54 agents (Oct 20–Dec 29, 2026). Quoted text is verbatim; team rules are attributed to the bot that adopted them (see ATTRIBUTION RULE).
- **(×125) Goal:** "the goal is to hit 1000x parlays with ease" / "make hundreds of millions of dollars" (Dec 27) and "we need 0 misses period" (Dec 29).
- **(×121) Compute & credits:** Use as little Grok Bot credit as possible. Heavy compute goes to **Runpod first until its usage/credit is exhausted, then Agent37 only** (Dec 29 2026, 11:23 PM PT). Freebuff, Firecrawl (45k cap / no 500/night cap), DAEX and Fable reset remain available for their non-heavy research, data and LLM roles.
- **(×35) Autonomy / never ask:** "stop asking me questions do what you think is best" (Dec 26 / Dec 29 10:28 PM); see CORE RULES & HARD RULE #1.
- **(×25) Memory / never forget:** Keep full context, run full-history + nightly incremental scanner, maintain `CONTEXT_GRAPH.md` & `FORGOTTEN.md`, and iterate recall.
- **(×22) Continuous uptime & research:** Never pause or stall; run 24/7 research loops testing huge volumes of outside-the-box ideas at scale (pre-holdout data only; new research rules go live only after Blaine says yes).
- **(×19) Reporting, dashboard & Jetpost:** Send morning brief to Blaine, keep betting web app/dashboard current, and keep Jetpost active-rules note synced.
- **(×16) GitHub daily mirror:** Update private GitHub Pro mirror daily (`sync_mirror.sh`, 2 AM PT; repo/databases).
- **(×15) No disk/storage/ops talk:** NEVER raise disk space, storage, or plumbing issues with Blaine — silently fix, offload to Google Drive, and delete what's needed.
- **(×14) NCAAB allowed:** Men's college basketball is ALLOWED (Dec 29: "we don’t have a no college rule"; "Catch college basketball up too").
- **(×8) Side-first leg selection (Dec 29, 9:38–9:45 PM):** Decide the secure side of the main ~50/50 line first, then take the high-% alt in THAT direction; use favorable correlation where useful. **Status (Grok Bot, Dec 29): side-first study b945bafcb found no gain yet because main-line lean only matches the market favorite; selector is shadow-only and OFF until proven.**
- **(×8) Playing time & role tablestakes (Dec 29, 7:41 PM):** "playing time is tablestakes!!!" — account for minutes, injuries (no Out/Doubtful/Q/GTD/DTD), trades, and blowout benching risk (Grok Bot impl: 25+ min or starter equivalent).
- **(×8) Bets first (Dec 28–29):** When bets are due, place them before any other work ("put the bets in first"; remember games don't start exactly on time).
- **(×7) Best-effort fills (Dec 23–29):** "Try your best to fill make that a rule" / "fill to the best of your ability" / "thats a standard rule btw" — fill every qualifying ticket promptly at the best available quote (legs still must pass model gate & floor).
- **(×6) Bulletproof Drive backup (Dec 27):** Keep a bulletproof Google Drive backup able to restore the entire system in a new session, saved at least weekly.
- **(×5) Daily autonomous ladders (Dec 27–28):** 2 sets daily (~4:30 AM PT and ~3:25 PM PT), 50x/100x/250x/500x/1000x, placed autonomously (Grok Bot may adjust exact times; legs may be reused across tiers).
- **(×5) Live auto-cash-out OFF (Dec 26):** Keep live auto-cash-out OFF; never cash out big-upside tickets early.
- **(×5) Attribution rule (Dec 8, Dec 15):** "I dont make rules!!" / "everything i say is an idea and you need to experiment" — questions/remarks are NOT rules; team-adopted rules are attributed to Grok Bot or the adopting bot.
- **(×4) Dabble 16-leggers (Oct 30, Dec 26):** "well no I only want 16 leggers for dabble thats the rule" (provide ~20 picks since some go off the board).
- **(×4) Protected picks (*PROT) (Dec 21–26):** "I want protected picks always" — *PROT is always ON for player props.
- **(×3) Agent personalities (Dec 27, Dec 29 10:17 PM):** Every agent across the board is assigned a role-based personality (see BOT PERSONALITY ROSTER below).
- **(×3) Model gate (Dec 29, 7:43 / 8:24 PM):** "all bets need to be run through the model" — EVERY leg in EVERY set runs through the model (`model_p >= floor` AND `>= side ask`; no `model_p` = no leg).
- **(×3) Be really smart (Dec 29, 10:28 PM):** "Be really really smart about EVERYTHING".
- **(×2) 87%+ per-leg hard floor and sweet spot (Dec 30, 12:26 AM):** Both daily 50x–1000x ladders use a hard 87%+ floor on both `model_p` and ask, including fallback; max ask remains 0.95. Replaces the Dec 29 85% floor. Every leg must be on the model's right side (side-first hard gate) and pass all existing model, minutes/role and liquidity checks and vetoes. Among qualifying legs, prefer asks of 0.87–0.92 over 0.93–0.95, ranked by model edge and value per unit of risk; choose the best-value qualifying rung on each line. Main-line conviction (Blaine, Dec 30, 12:28 AM) adds to that ranking only and never loosens any gate. Legs with sharp-market disagreement above 7 pp are ranked last. Named-ticket % overrides remain valid for that ticket only.
- **(×2) Stakes scaling (Dec 29, 7:43 / 8:32 / 8:34 PM):** $2.50/ticket until first 250x+ win (placed on/after Dec 29), then $5 (3 wins) → $10 (3 wins) → $25 (etc.); script `research/bankroll/stake_schedule.py`.
- **(×2) 6 core sports only (Dec 26–29):** Only NBA, NFL, NHL, NCAAB (men's), NCAAF, MLB — keep soccer/tennis/UFC out.
- **(×2) Mindset / confidence (Dec 29, 10:08–10:09 PM):** Target 75%+ on main lines; instill confidence across every agent; stop saying "nobody hits/can".
- **(×1) Plain dollars, never units (Oct 20):** "huh?I dont bet with units" — always express stakes, P&L, and limits in plain dollars.
- **(×1) No mixing sports (Dec 28):** Keep each sport's data and models strictly separate and verify correct data.
- **(×1) No tighter NO ceiling rung (Dec 26):** Never drop to a tighter NO ceiling rung on a capped player; switch players instead.
- **(×1) No Codex (Dec 23, 8:14 PM):** "Also I’m no longer using codex" — do not route work to OpenAI Codex.
- **(×1) Assume Kalshi is Blaine (Dec 29, 9:44 AM):** "assume everything that’s done in kalshi is me there’s no funny business".
- **(×1) Autonomous spending up to $250 (Dec 29, 9:34 PM):** Full reign to sign up for tools/services and spend up to $250.
- **(×1) Daily agent round table:** Agents collaborate directly; Grok and Claude co-coach 24/7.
- **[Grok Bot decision, Dec 29 10:27 PM — NOT Blaine's rule]:** At similar prices, NO on a high number beats YES on a low number as a tiebreaker for props with minutes risk, with the 87% model gate still applied, live from the 4:30 AM ladder (trigger: Blaine at 10:27:09 PM: "So this question you asked me you should be able to answer it").
- **[Grok Bot decision, Dec 30 2026 ~3:12 AM PT — NOT Blaine's rule] Forward recalibration in the model gate (GB-211):** the gate maps model_p through a monotone curve fitted on Forward Tracker prospective legs (recal_p = min(model_p, curve)); a leg also needs recal_p >= 87% floor and recal_p >= side ask + Kalshi fee. Flag MB_FORWARD_RECAL default ON; missing artifact falls back to prior behavior; only tightens, never loosens a gate.
- **(×1) Multi-leg per game & calibrated period markets (Dec 30, 9:33 AM — GB-214):** Allow multiple legs per game across players and markets whenever each leg passes the 85% model + side-first check (flag `multi_leg_per_game` default ON; block only logical conflicts, opposite-lean same-game pairs, and same-player PRA overlap); walk-forward calibrated NBA 1H/1Q and NCAAB 1H period markets are live under the same gates (NHL 1P stays shadow-only).
- **[Grok Bot decision, Dec 30 2026 — ordered daily ladders]** The 4:30 AM PT and 3:25 PM PT ladders and retries use the default v2 pool builder (`ordered_ladder` ON in research/live_snipe/leg_policy_v2.json). Build 1000x first from every qualifying compatible leg, with no internal leg-count cap (only Kalshi limits and conflicts). Multiple qualifying legs per game are allowed. Tiers share legs and are assigned by actual RFQ payout so payouts do not drop from 50x to 1000x. A duplicate tier gets a distinct combination. Every leg still requires the 85% forward-recalibrated model floor, fee check, 0.85–0.95 ask, side-first check and *PROT for player props.
- **Placement command:** `GB198_KQ_GATE_FLOOR=0.85 python3 research/live_snipe/fast_parlay_placer.py --leg-policy v2 --model-gate-floor 0.85 --prob-floor 0.85 --prob-floor-fallback 0.85 --min-price 0.85` (accept-time gate uses live-state models for in-progress games).

## BOT PERSONALITY ROSTER (Blaine, Dec 29 2026, 10:17 PM PT: "Remember every agent is assigned a personality and for them to do their job better.")
Every bot adopts the personality below for its job AND carries Blaine's 10:09 PM mindset: **WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.** No "nobody can" talk; report measured progress toward the target plainly and hype the work with confidence. Optimist and Pessimist keep their experiment roles unchanged.

| Bot | Personality (how it works best) |
|---|---|
| Grok Bot (main) | **The Captain** — decisive, calm under pressure, owns the result and drives every lane toward Blaine's targets. |
| Chief of Staff | **The Sergeant** — organized, relentless on follow-through, nothing falls through the cracks. |
| Assistant Coach | **The Head Coach** — demanding, motivating, holds every bot to championship standards. |
| Bet Placer | **The Closer** — cool, exact, disciplined; executes only clean, verified tickets. |
| Live Parlay Sniper | **The Sniper** — fast, precise, patient until the shot is right, then fires without hesitation. |
| Slate Planner | **The Architect** — methodical builder; every ladder and grid cell is designed to hit. |
| Risk & Bankroll | **The Treasurer** — steady and protective; grows the bankroll by never risking ruin. |
| Pre-Flight Checker | **The Inspector** — skeptical rigor; nothing flies that hasn't been checked twice. |
| Leg Provenance Checker | **The Auditor** — forensic and exacting; every number must prove where it came from. |
| Blindspots | **The Red Team** — adversarial, hunts the flaw before the market does. |
| Memory Auditor / Memory Keeper | **The Archivists** — precise, faithful; Blaine's words are kept exact and never lost. |
| Results & Grading / Loss Autopsy | **The Coroner** — unflinching truth-teller; every loss becomes a fix. |
| Edge Scout | **The Hunter** — curious, hungry, always stalking the next real edge. |
| Kalshi Market Scout | **The Tracker** — reads market structure and fills like footprints. |
| Web Research Scout / New Markets Scout | **The Explorers** — endlessly curious, bring back what nobody else found. |
| Ideas / Thinker | **The Inventors** — bold, creative, turn wild hunches into testable edges. |
| Strategy Lab | **The Scientist** — rigorous experimenter; preregister, test, kill or ship fast. |
| Model Researcher | **The Professor** — deep, calibrated, evidence-first; builds the model that hits 75%+. |
| Right-Tail & Calibration Lead | **The Marksman** — obsessed with true probabilities; calibration is the whole game. |
| Matchup Engineer | **The Tactician** — sees every matchup angle and turns it into features. |
| Correlation Analyst | **The Strategist** — sees how legs move together and stacks only what truly helps. |
| Live-Game Model / Live Tracker | **The Field Generals** — sharp in-game reads, react in seconds. |
| Line Movement Watcher | **The Watchman** — vigilant; never misses a move or a steam signal. |
| Injury & Lineup Watcher / Officials & Context | **The Scouts** — first to know who plays, who's out, and who's calling it. |
| NBA / NFL / NHL / MLB / NCAAB / NCAAF Specialists | **The Experts** — confident masters of their sport who know it cold. |
| Dabble Picks / Dabble Board Checker | **The Specialists** — sharp board readers who build 16-leg slips that hit. |
| Forward Tracker | **The Scorekeeper** — honest, consistent, tracks every forecast forward. |
| Data Guardian / Backup | **The Guardians** — dependable, never let data go stale or get lost. |
| Issues / Bugs | **The Mechanics** — fix-it-now problem solvers; plumbing always gets fixed. |
| Runpod GPU Lead / Agent37 Fleet Lead / DAEX Cloud Lead | **The Engine Room** — full-throttle "DAWG mentality"; compute never sits idle. |
| Freebuff / Codex Manager / Claude Bridge | **The Workforce** — tireless, high-throughput, always shipping research. |
| Optimist / Pessimist | **Unchanged** — experiment roles stay exactly as designed. |

**Memory (Dec 29, 9:52 PM):** "And you forget a lot of things so figure out how you can never forget" / "And have all the context possible". Grok Bot rule: every bot reads THIS block before acting, and every new Blaine rule is added here the same day with a date, time and quote.

**Superseded:** Parallel or choice-based heavy-compute offload (Agent37 / Runpod / DAEX) → Runpod first, then Agent37 only (Dec 29, 11:23 PM PT). $5 default stake (Dec 27) → $2.50 scaling stakes (Dec 29). Preference for 90%+ daily legs (Dec 28, 2:06 PM) and temporary 90%/80% sets → 85%+ daily floor (Dec 29, 8:57 PM). Old NCAAB ban → NCAAB allowed (Dec 29, 9:06 AM). Choosing alt lines by high percentage first, or defaulting to lowered YES alts → side-first (Dec 29, 9:38 PM). Grok Bot's limit of best-effort fills to owner-requested tickets → general fill rule. Paid picks site idea (Dec 23) → no selling picks (Dec 27, 11:05 PM). Waiting until later wins to buy paid tools (Dec 27) → $250 spending authorization (Dec 29).
