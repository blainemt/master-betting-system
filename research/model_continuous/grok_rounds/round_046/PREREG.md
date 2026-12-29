# Round 046 preregistration (paper only)
Written Dec 16 2026 ~3:55 AM PT before any round 046 build or leg-level scoring. Fourth round under EXPONENTIAL_LOOP.md; ledger read first (as of 1ff02536c).
No live quote, preview, order or sell. No paid fetch. Exposed slates Oct 22 – Dec 14 only (date <= 2026-12-14). No frozen rule scored. No messages.
Already seen before this prereg (descriptive only, used to pick bins): capture lead (tip − capture time) is mostly < 6 h on the first half and ~20–23 h on the second half.

## T1 — L24: is the first/second-half shift capture timing?
Leg level, all eligible legs. Excess = bust − (1 − ask). Lead bins (hours tip − capture): ≤2, 2–6, 6–12, 12–24, 24–48, >48. Week bins (Mon–Sun).
- Raw shift = H2 excess − H1 excess (H1 ≤ Nov 18). Lead-adjusted shift = Σ_bins w_b·(H2_b − H1_b), w_b = share of all legs in bin b, over bins present in both halves. 2000-rep bootstrap resampling dates within each half.
- Call: CAPTURE-TIMING ARTIFACT if the adjusted shift CI includes 0 AND |adjusted| ≤ 50% of |raw|. NOT TIMING if the adjusted CI excludes 0 and keeps ≥ 50% of the raw shift. Otherwise MIXED.
- Trims within matched bins: for groups 2+ rungs, 3+ rungs, 1+ rungs, asks > .93, PP defensemen, AST 2+ .84–.90 on TOP/D_PP: lead-adjusted (group − pool) excess per half with CIs. A trim "transfers" if the group's adjusted relative excess has the same sign in both halves with the H2 CI excluding 0.

## T2 — L16: co-cash lift of the pairs the 2-game 50x tickets use
Rebuild PAIR (all same-player pairs first) at 2-game 50x under ZERO, seeds 46 + 4601–4605, and record the same-player groups each ticket uses. For player-games with exactly one PTS and one AST leg in the pool: lift = P(both cash) / (P(PTS cashes)·P(AST cashes)), with the marginals estimated within the bucket. Usage-weighted (by tickets) and unweighted; buckets by rung (both 2+, any 1+, any 3+) and max ask (≤ .90 / > .90). ln(lift) with a date bootstrap.
Compare usage-weighted ln(lift) with the breakeven e* = +0.032 (all dates) and +0.015 (without Nov 9 and Dec 2). A maker charging half the lift kills the edge if ln(lift)/2 > e*. Descriptive; no SUPPORTED call.

## T3 — L07/L06 band ladder
2-game tier-1-first under ANCH10 (round 045: 2.65 at the 4 real NHL fills, legs +0.0081, max legs per game +0.0281) at 20x (16–26), 50x (40–64), 100x (80–128), 150x (120–192), 200x (160–256). Seeds 46 + 4601–4605. R_adj per band with the full battery + pass 158.
"Keeps rising" = point R_adj rises monotonically 50 → 100 → 150/200 on ≥ 4 of 6 seeds AND the joint date-bootstrap CI of R_adj(150 or 200, whichever builds ≥ 10%) − R_adj(50) excludes 0. Otherwise "does not keep rising". Any band with R_adj CI > 1 that passes the battery would be SUPPORTED above implied (in-sample).

## T4 — L06 single game vs 2 games
Under ANCH10 at 5x (4–6.5) and 10x (8–13): 1-game tier-1-first (the first game of the draw's 2-game set) vs 2-game tier-1-first. Paired $1 diff (1g − 2g) with the full battery + pass 158; R_adj each. Concentration predicts 1-game ≥ 2-game. EMPTY if either arm builds < 10% or < 3 hit dates.

## T5 — park L19/L20
One leg per player is parked (two rounds at or below its own price; no new pricing input). No test.

## Battery (as 045)
Pricing (ANCH10 primary; no adverse rerun this round, reported as a known gap), LOSO, top date ≤ 50%, without top 2 dates keeps sign (CI reported), 4+ game slates CI, 5 seeds, halves, build ≥ 10% and ≥ 3 hit dates, looks count.

## Who missed
Most damaging busted legs across round 046 tickets, why, and whether lead time, week, rung or ask separate them; else "none found yet". Quiet-night signals stay parked.
