# Betting status update — 2026-12-30

Generated 2026-12-30 18:15 PT.

## Recent research findings

- **Edge Research Cycle — 2026-12-30 1515 PT** (research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261230-1515.md): **No edge is promoted or labelled `EDGE=True` from this cycle.** The leaderboard still has **0 theories that passed OOS**, and the all-time audit still has **0 certified deployable winners**. **One new research-only gate-pass candidate appeared since the last cycle:** `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low` (FBQ-FS-20261229-1856-0150). It passes frozen evaluation + blind recompute on 89 legs / 21 dates / 74 games (hit 95.51% vs mean ask 87.17… **Every other study written since 2026-12-29 15:15 closes NO EDGE / INCONCLUSIVE / NOT CERTIFIED.** That includes the daily board refills (V3–V5 goalie fatigue, positive-correlation stacks IV–V, game-lines v8–v9, 1Q/1H context variants, prop alt lines), all f…
- ****DRAFT** — Dabble 16-leg prep, 2026-12-30 (1445 PT job; actual run ~4:50–5:10 PM PT)** (research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-dabble16_prep-20261230-1445.md): 1. **This is a board-and-model draft, not a certified edge slip.** The 3:52–3:57 PM PT list builds have **zero certified model probabilities**: the calibration registry rejected every eligible leg (all100/props50/unders list builds; reasons `registry_expired_… 2. **Board freshness limit:** the fresh 3:52–3:57 PM PT derived lists show Dabble pick'em rows for only 4 games (BUF @ FLA, EDM @ BOS, NO @ DET, WSH @ TOR) because each list truncates at 60 market-sides; all four were live/final by run end. Later-game legs co… 3. **NHL goalie/injury check (latest derived files, ESPN 4:07 PM PT + near-tip sidecar 4:38 PM PT):** **SEA @ VAN** has VAN Leevi Merilainen **Confirmed** but SEA Joey Daccord **Expected** (unconfirmed); **TOR @ LA** has LA Anton Forsberg **Confirmed** but TO…
- **Daily agent round table — 2026-12-30 10:30 PT slot (failover)** (research/ops/llm_routine_dispatcher/reports/00_LLMR-daily_round_table-20261230-1030.md): The full leak-free design, role, success criterion and kill rule for each are in section 3. All five keep the sport's data and model separate, use real Kalshi asks (or real-vig consensus) with the exact taker fee, use ET slate dates, and require pre-registrat… **Not promoted today:** no new edge, no new live gate change, no new ticket rule. The only live-relevant recommendation is the NCAAB calibration fix as a **DEPLOYABLE FIX candidate** to test in shadow and replay (E1); it goes live only with Blaine's yes.
- **Chief of Staff sweep — Wednesday, December 30, 2026, 1300 PT slot (failover)** (research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-chief_of_staff_sweep-20261230-1300.md): 1. **The day's risk is in the model, not just the plumbing.** Blindspots pass 187 (15:32 PT) found that NCAAB calibrated probabilities sat above the 35-book no-vig consensus on **18 of 19** Dec 30 NCAAB legs (median **+3.82pp**, geo-mean 1.039 per leg, sign t… 2. **CoS-112 missed its 3:25 PM PT ladder deadline.** No commit touches `mandatory_model_gate.py` after 09:48; the file has an **uncommitted +30/−3 edit at 16:51 PT**, so a fix is in progress but was not in the 3:25 PM ladder. The 4 PM ladder legs are live wi… 3. **Tickets are getting smaller multiples, not bigger ones.** Dec 30 slate: 17 fills, **$42.47 staked**, median fill/fair **0.838** (6/17 at or above the 0.85 target), **$7.73** of expected value given up vs posted (`2026-12-30_afternoon_note.md`). The grid…
- **Blindspots log** (research/blindspots/BLINDSPOTS.md): Adversarial audit of the Kalshi betting model and strategy. Dated sections, newest first. Per-finding files live beside this log. Numbers in this pass were re-derived from copies under `/workspace/scratch/blindspots_2026-12-01/` (jsonl, Risk `typed_tickets.js…
- **NCAAB model sits +3.8pp above the 35-book no-vig on 18/19 D30 legs; the 7pp sharp gate and the new sharp-trim catch none of it** (research/blindspots/2026-12-30_ncaab-cal-above-sharp-one-sided-bias-gate-blind.md): Pass 187 · 2026-12-30, 3:45 PM PT · Blindspots
- **Execution audit note, Dec 30 2026 afternoon pass (2:54 PM PT)** (research/execution_audit/2026-12-30_afternoon_note.md): Re-ran research/execution_audit/execution_audit.py --date 2026-12-30 (read-only). 4 new fills since the 9:50 AM PT pass, all from research/live_snipe/fast_parlay_placer.py, all $2.50 stake, all 100% of quoted size filled, zero slippage vs the chosen quote, fe…
- **Execution audit: cumulative** (research/execution_audit/CUMULATIVE.md): Generated Dec 30 2026 02:54 PM PT by research/execution_audit/execution_audit.py (read-only). fill/fair = all-in multiple / posted multiple (fair (a) = product of side-specific leg asks). Target 0.85. Rule start Dec 09 01:10 AM PT. CI = 95% bootstrap of the m…

## Results and tickets

- 2026-12-29: 47 placed Kalshi tickets recorded, $132.30.
- 2026-12-30 so far: 23 placed Kalshi tickets recorded, $59.97.
- Side-first check: 222 aligned legs, 238 legs removed for going against the model's main-line lean.

## Today's work

- Place both automatic Kalshi ladders before other work at about 4:30 AM PT and 3:25 PM PT: 50x, 100x, 250x, 500x and 1000x, at $2.50 per ticket.
- Every leg goes through the model; daily ladder legs need at least 85% model probability and ask, and must follow the model's side.
- Continue separate sport-by-sport research toward 75%+ main-line accuracy, including granular matchup factors and right-tail alt lines across all six core sports.
- Daily agent round table at 10:30 AM PT reviews cross-team findings and proposes the next experiments.
- Today's slate plan: research/slate_planner/2026-12-30.md.
- Latest round-table report: research/ops/llm_routine_dispatcher/reports/00_LLMR-daily_round_table-20261230-1030.md.

Prepared for: Daily Picks, Results & CLV Log (https://www.jetpost.com/notes/owhabzz5e9).
