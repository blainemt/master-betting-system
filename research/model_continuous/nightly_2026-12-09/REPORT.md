# Nightly deep model-improvement pass — Wed Dec 9 2026
Written 2026-12-09 01:34 PST (box clock, PT). Heavy work ran through Codex CLI (codex exec, 1:03-1:22 AM PT); full detail in CODEX_REPORT.md, HEALTH.md, RELIABILITY.md, PREREG_STATUS.md, NEGATIVE_RESULTS.md in this folder. Negative model-minus-ask = better. CIs are 95% date-cluster bootstrap unless stated.

## (a) PROMOTED
None. No production model, calibrator or kill-switch default changed.

## (b) ROLLED BACK / FLAGGED
- Rolled back: none. The Dec 8 CBB market anchor (research/cbb/market_anchor.py, commit 1545a8b78, NCAAB_MKT_ANCHOR=0) has 0 located post-promotion issued predictions among the 16 Dec 8 ticket receipts, so it cannot be tested for degradation yet.
- FLAG (monitoring, not family-significant): CBB moneyline tracker legs, 149 sides / 148 games / 6 dates (Dec 3-8): model-minus-ask Brier +0.01879 [+0.00890, +0.03263], log loss +0.05833 [+0.01884, +0.09083]; Holm p across 32 tests 0.074 (Brier) / 0.320 (LL), so it misses the .05 gate. Selected, already-exposed cohort; tracker p is the pre-anchor calibration, not the anchor.
- FLAG (builder hook gap, not edited): no Dec 9 builder dir exists yet (research/live_snipe has dec01-dec08 only, checked ~1:25 AM PT). But inside dec08_hp the anchor is applied **in memory in build5.py only**; fwpool.py (and pp4.py, which uses its pool) read p_cal straight from cbbpool.json, which cbbpool.py writes without the anchor. So CBB legs picked by the fwpool/pp4 path skip the anchor. Whoever writes the Dec 9 builder should call market_anchor.apply() on the CBB pool in every path (or make cbbpool.py write anchored p_cal).
- NBA/NHL game-line reconstruction vs recorded T-60 asks (latest 7 dates Dec 2-8): no deterioration test clears Holm (all family-adjusted p = 1.0). NBA spread +0.01433 Brier [-0.00176, +0.03834] and NBA total +0.01639 [-0.01205, +0.04630] vs ask; production for these is ask-identical (weight 0), so nothing live is affected.

## (c) LEARNED
- Experiment (new factor): **CBB schedule density / fatigue** (rest days, rest diff, games in last 4/7 days, neutral-site event round, road streaks; ridge fit on 2023-24..2025-26, 16,941 games; frozen and preregistered in 3ce2f6d84 at 1:06 AM PT before scoring at 1:08 AM PT; 2026-27 held out; Holm over 6 tests). Result: **no edge, slightly harmful.**
  - Held-out vs closing total: squared error worse by +2.77 pts^2 [+0.59, +5.18], 1,663 games / 38 dates, Holm p = 0.035 (the factor hurts totals).
  - Held-out vs closing margin: -0.11 [-0.47, +0.27], Holm p = 1.0.
  - Vs real recorded Kalshi ladders (anchor shifted by factor vs plain anchor): totals Brier +0.00004 [-0.00034, +0.00038], 5,468 sides / 328 games / 8 dates; spreads +0.00001 [-0.00011, +0.00010], 8,117 sides / 319 games. Holm p = 1.0 both. Travel distance/time zone not tested (no usable venue coordinates).
  - Not promoted; logged in NEGATIVE_RESULTS.md and the idea backlog (568d54d16).
- Side finding from the same replay (caveat: reconstructed anchor using regular-season buckets and same-run implied lines, not exact production output): the market-anchored CBB p was still **worse than the Kalshi ask** on 2026-27 ladders. Spreads Brier 0.17319 vs ask 0.13873; totals 0.16248 vs ask 0.15780. Against that, the CBB tracker's own pre-anchor total p beat ask (-0.01138 Brier [-0.01865, -0.00729], 2,559 sides / 243 games), but those legs are selected. Confidence that CBB model p carries real edge over Kalshi: low.
- NBA/NHL props tracker (Dec 3-8, 6 dates): model beat ask on NBA assists (-0.00257 [-0.00412, -0.00150]), NBA rebounds (-0.00230 [-0.00491, -0.00052]) and NHL points (-0.00101 [-0.00236, -0.00027]). These are selected, exposed records, so they don't certify edge.
- Calibration refits frozen for later scoring (in-sample fits through Dec 8, not promotions): V1 be384a302, with NBA spread w=0.00, NBA total 0.00, NHL spread 0.00, NHL total 0.76; V2 CBB ddd785e90, with spread w=0.33 (308 sides / 107 games) and total 1.00 (1,206 sides / 219 games). NBA raw >=.95: no qualifying new data (the serve cap excludes it). NFL .80-.90: no new paper data after Nov 29. CFB: no matched current rows. Earlier Dec 1-4 preregs: none has qualifying issued-candidate receipts or 30 dates yet.

## (d) Dec 8 graded results
16 Kalshi tickets, 0 won, -$21.6837 (ledger, all legs final at 10:25 PM PT). Across 284 finalized legs on the 13 earlier tickets, legs hit 0.835 against a mean ask of 0.869 (hit minus ask -0.035 [-0.087, +0.011]). The main loss source was NCAAB total overs: 75 legs hit 0.653 against ask 0.847 and model p 0.863. Those 40 games finished a mean 5.7 points under the book total, and the overs caused 43 of the 71 missed leg-instances. NCAAB favorite-by-X NO held up (0.919 hit vs 0.890 ask). The three FW tickets each died on 1-2 market_fallback legs that had no model p.

## (e) Anything notable?
YES. The fatigue factor failed out of sample, and it measurably hurt totals. The CBB anchor is not wired into the fwpool/pp4 builder path. The CBB moneyline monitor alert is up but not family-significant. Nothing was promoted or rolled back.

Commits this pass: 3ce2f6d84, be384a302, ddd785e90, 568d54d16, e965e5823, 128b73f6b, plus this report.
Not committed: the shared LOOK_LEDGER.jsonl (Codex appended 92 entries, but the file has other agents' uncommitted edits; a copy is in look_append.jsonl here) and codex.log.
