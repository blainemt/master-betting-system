## >>> CURRENT ACTIVE RULES — READ FIRST (last synced Dec 29 2026, 10:40 PM PT). These supersede anything older below. <<<
**Context graph & full archive:** `research/memory/CONTEXT_GRAPH.md` | `research/memory/context_graph.json` | `research/memory/FORGOTTEN.md` | `research/memory/BLAINE_INSTRUCTIONS.md` (54/54 agents scanned, 3,340 Blaine messages, Oct 20–Dec 29 2026).

### CORE RULES (repeated most — read first)
- **Dec 29 10:28:20 PM PT (repeatedly stated — ×35 full-history):** "Ok so don’t ask me stuff that you know the answer too remember I trust you to make the right decision"
- **Dec 29 10:28:40 PM PT (repeatedly stated — ×3 full-history):** "Be really really smart about EVERYTHING"
- **Dec 29 10:29:00 PM PT (repeatedly stated — ×25 full-history):** "See I’ve told you that a million times you just never remember so pleaseee fix that"
- **Dec 29 10:26:30 PM PT (repeatedly stated — ×25 full-history):** "I meant to say keep context to remember everything"
- **Never ask / autonomous execution (×35):** Never ask Blaine questions, choice menus, or permission prompts (except genuine sign-in/OTP gates, deposits/withdrawals, or unasked external sends); pick the best safe default and execute.
- **Never forget / keep full context (×25):** Maintain full-history scan (`scan_raw/*.jsonl`), `BLAINE_INSTRUCTIONS.md`, `CONTEXT_GRAPH.md`, and `FORGOTTEN.md`; spot-check recall and iterate every night.
- **Always be running (×22):** Keep going nonstop with continuous self-prompting and 24/7 research loops; never pause or stall.

### NOT YET ENFORCED (checked Dec 29 2026, 10:40 PM PT)
First enforcement check (Memory Keeper). "Not live" = recorded but the code, schedule, profile or output does not do it. "Unverified" = cannot be checked from the box. Routine prompts of the Grok Bot app routines are not readable from the box (no routine listing on disk), so schedule checks use crontab, research/freebuff_runs/opencode_cron.py and files on disk.

1. **Agent personalities (Dec 27, 10:15–10:33 PM; roster Dec 29, 10:17 PM) — NOT LIVE in bot profiles.** None of the 49 roster bots that get a personality (Optimist and Pessimist stay unchanged) has a `/home/box/agent-data/agents/<id>/profile.json` description that names its roster personality (The Captain, The Sergeant, The Closer, ...). No profile.json has changed since Dec 26 (`find ... -newermt 2026-12-27` returns nothing; most are Dec 15). Chief of Staff logged: "CoS cannot edit other bots' profiles directly; each bot picks it up from standing orders" (research/chief_of_staff/OPEN_ITEMS.md line 1948). Partial: commit e882050e9 (Dec 29 10:26 PM) added personality + mindset text to AI worker prompts (CLAUDE.md, run_freebuff.py, run_opencode.py, run_claude_architect.py, run_claude_parallel.py, daex_247_daemon.py, opencode_cron.py, model_continuous/supervisor.sh, GROK_ROUND_PROMPT.md). Long-running workers started before that (claude_parallel workers from Dec 28 04:20, daex_247_daemon Dec 29 00:05, opencode_cron Dec 25) keep the old code until restarted. Behavior of each bot against its personality: unverified (roster is minutes old; every commit is authored "Grok Bot", so commits do not identify the bot). Daymaker and Daymaker 2 have profiles and no roster entry. Owner: Chief of Staff (roster), each bot, Grok Bot.
2. **Stakes $2.50 scaling (Dec 29, 7:43 / 8:32 / 8:34 PM) — NOT LIVE.** `research/live_snipe/fast_parlay_placer.py` line 1567: `--stake` default 5.0. `research/bankroll/stake_schedule.py` is untracked (`?? research/bankroll/`) and no script calls it (it prints 2.5 now: 0 wins since Dec 29). Receipts after 7:43 PM: D29_LIVE_* requested $2.50 (7:55–8:18 PM), but D29_LIVE80_* requested $2.00 (8:03–8:24 PM; runlive.py line 7 `STAKE=2.00`) and D29_NIGHT_2 requested $2.00 (9:28 PM; rfq.py `create_rfq(..., 2.0)`). Also `research/live_snipe/preplacement_gate.py` line 82 `DEFAULT_MAX_STAKE = 1.00` fails receipts above $1 without blaine_request_id (line 3207). Owner: Bet Placer.
3. **Side-first leg selection (Dec 29, 9:38–9:45 PM) — NOT LIVE (shadow only, OFF).** `research/creative/side_first_selector.py` lines 2–4: "RESEARCH / SHADOW ONLY. Default OFF ... Nothing in the live placement path imports this module"; line 28 `ENABLED = os.environ.get('SIDE_FIRST_ALT', '0') == '1'`. Study b945bafcb found no gain. Owner: Grok Bot / Model Researcher.
4. **87%+ per-leg floor (Dec 30, 12:26 AM) — LOCAL COMMIT GB-208, awaiting first live run.** Defaults and documented command now use 0.87 for model probability and ask; max ask 0.95; prefer 0.87–0.92 by edge and value. Owner: Bet Placer / Live Parlay Sniper.
5. **Best-effort fills (Dec 23; "thats a standard rule btw" Dec 29) — PARTLY LIVE.** Fast placer v2 has `min_fill_fair` 0 (leg_policy_v2.json), but `scripts/place_combo.py` line 113 `ABSOLUTE_MIN_FILL_FAIR = 0.60  # CoS-101: never relaxed by owner_requested or best_effort_fill`, enforced at lines 2486–2490. Owner: Bet Placer.
6. **Daily ladders, 2 sets a day, placed autonomously (Dec 27–28) — UNVERIFIED automation.** Both Dec 29 sets were placed (D29_OPEN_* 7:28 AM, D29_PM_* 3:30 PM), and run scripts use tiers 50/100/250/500/1000. No ladder job is in `crontab -l` (only the 2 AM GitHub mirror) or in opencode_cron.py JOBS (lines 732–743). App routine prompts can't be read from the box. Placer default `--ladder` is "100,250,500,1000" (line 1565), no 50x. Owner: Grok Bot / Bet Placer.
7. **GitHub mirror updated daily (Dec 28, 6:48 PM; Dec 29, 8:46 AM) — SCHEDULED, NOT YET RUN.** crontab: `0 2 * * * ... sync_mirror.sh`; cron daemon running. `/home/box/master-betting-mirror/sync.log` does not exist, so no sync has run yet. Last mirror commit e6584cb28 Dec 29 8:56 AM PT. The working repo has no git remote; the mirror repo remote is github.com/blainemt/master-betting-system. First scheduled run Dec 30 2:00 AM PT. Owner: Grok Bot.
8. **Backups: bulletproof Drive backup that can restore the whole system, saved at least weekly (Dec 27, 10:50 PM) — PARTLY LIVE / UNVERIFIED restore.** Drive offloads run and are verified (latest offload_20261229T2022, commit ffd7c4936, 8:40 PM; BACKUP_LOG.md line 1611: "floor breach NOT fully fixed"). No full-system restore backup after the Nov 29 full manifest in /workspace/backups/run was found in BACKUP_LOG.md; the Drive contents themselves were not listed. Owner: Backup.
9. **Sports: NCAAB allowed, catch college basketball up (Dec 29) — stale profile.** Live Parlay Sniper profile.json still says "core 6 sports excluding NCAAB on Kalshi". Code allows it: preplacement_gate.py line 2192 `allow_ncaab: bool = True`; leg_policy_v2.json allowed_sports includes NCAAB. Owner: Live Parlay Sniper.
10. **No Codex (Dec 23) — stale profile.** Codex Manager profile.json still says "Blaine wants heavy research work run through Codex." Owner: Codex Manager / Chief of Staff.
11. **Mindset, no "nobody can" talk (Dec 29, 10:09 PM) — UNVERIFIED in bot behavior;** mindset text is in the worker prompts from e882050e9 only. Owner: Assistant Coach.
12. **Unverified from the box:** bets first; daily agent round table; morning brief to Blaine; web app kept current; spending up to $250; credit rules (use little Grok credit, prepaid lanes, Fable reset, Runpod); research-to-live approval; continuous research at scale (many research loops are running, but volume vs "1 million" is not measurable here); sport separation (gate loads per-sport prediction files `data/predictions/<sport>_<day>*.json`, mandatory_model_gate.py line 137, but full separation not audited); "assume everything that's done in kalshi is me".
13. **Never-ask Hard Rule #1 in bot profiles (×35) — PARTLY LIVE.** Only 10/51 betting bot `profile.json` files include never-ask/autonomy language (41/51 omit it). Owner: Chief of Staff / each bot.
14. **"Be really really smart about EVERYTHING" (Dec 29, 10:28 PM; ×3) — NOT LIVE.** Not yet in worker prompts or bot `profile.json` files. Owner: Chief of Staff / Grok Bot.
15. **Firecrawl 45k credit cap / no tiny 500/night cap (Nov 30; Dec 8) & Dabble 20-pick buffer (Oct 30) — UNVERIFIED.** Not verified in active scripts. Owner: Edge Scout / Dabble Picks.

### ACTIVE RULES — ONE LINE PER RULE (newest wins, ranked by full-history repeat count)
Source: Full-history scan of Blaine's verbatim words across all 54 agents (Oct 20–Dec 29, 2026). Quoted text is verbatim; team rules are attributed to the bot that adopted them (see ATTRIBUTION RULE).
- **(×125) Goal:** "the goal is to hit 1000x parlays with ease" / "make hundreds of millions of dollars" (Dec 27) and "we need 0 misses period" (Dec 29).
- **(×121) Compute & credits:** Use as little Grok Bot credit as possible; route heavy work to prepaid lanes (Freebuff, Firecrawl 45k cap / no 500/night cap, Runpod, DAEX, Fable reset).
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
- **Placement command:** `GB198_KQ_GATE_FLOOR=0.87 python3 research/live_snipe/fast_parlay_placer.py --leg-policy v2 --model-gate-floor 0.87 --prob-floor 0.87 --prob-floor-fallback 0.87 --min-price 0.87` (accept-time gate uses live-state models for in-progress games).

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

**Superseded:** $5 default stake (Dec 27) → $2.50 scaling stakes (Dec 29). Preference for 90%+ daily legs (Dec 28, 2:06 PM) and temporary 90%/80% sets → 85%+ daily floor (Dec 29, 8:57 PM) → 87%+ daily floor (Dec 30, 12:26 AM). Old NCAAB ban → NCAAB allowed (Dec 29, 9:06 AM). Choosing alt lines by high percentage first, or defaulting to lowered YES alts → side-first (Dec 29, 9:38 PM). Grok Bot's limit of best-effort fills to owner-requested tickets → general fill rule. Paid picks site idea (Dec 23) → no selling picks (Dec 27, 11:05 PM). Waiting until later wins to buy paid tools (Dec 27) → $250 spending authorization (Dec 29).
