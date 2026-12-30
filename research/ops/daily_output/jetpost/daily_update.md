# Morning learning and work brief — 2026-12-29

Generated 2026-12-29 23:01 PT.

## What we learned (2026-12-28)

- **Web Research Synthesis — 2026-12-28 2030 PT** (research/ops/llm_routine_dispatcher/reports/00_LLMR-web_research-20261228-2030.md): **No new certified leg edge and 0 promotions.** The newest material is mostly negative or structural: published evidence that Kalshi sports moneylines are well calibrated mid-life and that long cross-game parlays carry a leg-count markup; strong public eviden… **One useful new screen (construction-level, not a leg edge):** the cross-game parlay leg-count markup (arXiv 2607.14430). Test on the existing real-ask combo/ticket archive; do not claim a leg edge. Existing SLQ-007 (360 settled realized tickets, all-in ROI… **One hard guardrail reconfirmed by outside research:** any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (local known fill-conditional adverse selection −0.81p…
- **Execution audit note, Dec 28 2026 evening pass (~8:00 PM PT)** (research/execution_audit/2026-12-28_evening_note.md): Source: data/real_kalshi_combos.jsonl rows 2295-2364 (+20 combo_fill rows from research/live_snipe/fast_parlay_placer.py, slate 2026-12-28). Re-ran research/execution_audit/execution_audit.py --date 2026-12-28 (slate now n=30: median fill/fair 0.38, 2/30 >= 0…
- **Edge Research Cycle — 2026-12-28 1515 PT** (research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261228-1515.md): **No new candidate earns a promotion or an `EDGE=True` label from this cycle.** The evidence base still has **0 theories that passed OOS** (Edge Scout leaderboard, Dec 9 snapshot: 50 rows — 0 Passed OOS, 7 Promising-needs OOS, 15 In test, 9 Idea, 15 Failed, 4 Retired; Dec 26 refresh found no pass). The all-time audit (`PAPER_TEST_READY.md`, Dec 28 06:37 UTC) has **0 PAPER_TEST_READY** candidates: 2,546 deduplicated idea records, 1,733 tested dead ends, 813 untested/high-leverage, **0 certified winners**.
- **fast_parlay_placer accepts RFQ quotes against the rung target, never against posted fair; D28_OPEN_500X paid 8.8x the ask basis** (research/blindspots/2026-12-28_fast-placer-quote-floor-keyed-to-target-not-fair.md): Date: 2026-12-28, Pass 183 (3:28 PM PT)
- ****DRAFT** — Dabble 16-leg prep, 2026-12-28 (1445 PT)** (research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-dabble16_prep-20261228-1445.md): 1. **This is a board-led draft, not a certified edge slip.** Today's top-list builds have **zero certified model probabilities**: the calibration registry rejected every eligible model leg (all100: 40 NBA + 50 NHL + 10 NFL; props50: 24 NBA + 30 NHL + 6 NFL; r… 2. **Standing-order conflict:** 9 of the 16 drafted legs are NHL goals/assists Less (blocked by the Nov 25 NHL goals Less order and the Dec 3 NHL assists Less 0.5 order), 2 are NFL props (off under CoS-028), and all 16 are `NO_MODEL_P` market-only rows. Under… 3. **Visible-board limitation:** the derived markdown lists expose Dabble pick'em rows for only **6 games** (NHL DET@BUF, EDM@WSH, NSH@FLA; NBA NOP@TOR, CLE@BOS; NFL NYG@DET) because the lists truncate at 50/100 market-sides. The slate has more games (NBA: GS…
- **Execution audit note, Dec 28 2026 (2:55 PM PT pass)** (research/execution_audit/2026-12-28_note.md): Source: research/execution_audit/execution_audit.py (rerun Dec 28 2:51 PM PT), grade_legs.py 2026-12-27 (Kalshi public markets API, read-only). All figures from data/real_kalshi_combos.jsonl rows; nothing estimated.
- **Execution audit, slate 2026-12-27** (research/execution_audit/2026-12-27.md): Generated Dec 28 2026 02:51 PM PT by research/execution_audit/execution_audit.py (read-only). Definitions: script docstring. Fair (a) = 1/posted_mult (product of side-specific leg asks at RFQ time). Target fill/fair(a) >= 0.85 (requote rule, starts Dec 09 01:…
- **CLA-807 — Implementation prototype: follow-through on CLA-765 (live and sharp-market integration of the CLA-738 failure modes), pass 3** (research/claude_architect/reports/cla-807_implementation_prototype_follow_through_on_report_cla_765_li.md): 1. **The co-miss survives de-dup and walk-forward calibration** (§2). Contract-first, one leg per family (the safest rung), player-games with two or more families: **37 co-misses against 17.3 expected (WF), 352 player-games, 74 games.** By pair: 52 joint misses against 19.8 (ratio 2.6, z 2.8).

## Results and tickets

- 2026-12-28: 30 placed Kalshi tickets recorded, $149.09.
- 2026-12-29 so far: 47 placed Kalshi tickets recorded, $132.30.

## Today's work

- Place both automatic Kalshi ladders before other work at about 4:30 AM PT and 3:25 PM PT: 50x, 100x, 250x, 500x and 1000x, at $2.50 per ticket.
- Every leg goes through the model; daily ladder legs need at least 85% model probability and ask, and must follow the model's side.
- Continue separate sport-by-sport research toward 75%+ main-line accuracy, including granular matchup factors and right-tail alt lines across all six core sports.
- Daily agent round table at 10:30 AM PT reviews cross-team findings and proposes the next experiments.
- Today's slate plan: research/slate_planner/2026-12-29.md.

Prepared for: Daily Picks, Results & CLV Log (https://www.jetpost.com/notes/owhabzz5e9).
