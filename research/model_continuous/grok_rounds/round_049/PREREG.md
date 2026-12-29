# Round 049 preregistration (paper only)
Written Dec 16 2026 ~4:15 AM PT before any round 049 build or scoring. Seventh round under EXPONENTIAL_LOOP.md; ledger read first (as of 46db40bfd). No messages.
No live quote, preview, order or sell. Exposed slates Oct 22 – Dec 14 only. No frozen rule scored.

## Common
Pool, tiers, 200 draws/date on 6+ game slates, 30 build attempts. Fresh seeds 49 + 4901–4905. R_adj = hits / Σ(1/pay), 2000-rep date bootstrap. ANCH10 primary, ANCH10H adverse. Second half = Nov 19 – Dec 14.
Battery: pricing (ANCH10 + ANCH10H), LOSO, top date ≤ 50% of hits, without top 2 dates > 1 (pass 158), seeds > 1, halves / second half, build ≥ 10% and ≥ 3 hit dates, looks count. All slates are exposed (scored many hundreds of times).

## T1 — L07 + L24 weekly split of the second half (reuse round 048 tickets, no rebuild)
For 2-game 100x and 50x on 6+ game slates, second half: per ISO week (Mon–Sun) hits, implied, R_adj; share of second-half hits from the best 2 second-half dates; R_adj without those 2 dates. "Spread out" = best-2 share ≤ 60% and without-top-2 R_adj > 1. Otherwise "sits on a few nights".

## T2 — L08/L18 upper bands, second half, per-date cap
Fresh seeds. 3-game 500x and 4-game 1000x tier-1-first on 6+ game slates, second half only, under ANCH10 and ANCH10H. Per-date cap: at most 20 built tickets per date per arm (first 20 draws that built). Report uncapped too. If R_adj CI includes 1, or without top 2 dates ≤ 1, the upper-band point estimates are recorded as a few-night effect.

## T3 — L26 NHL concentration markup
Look in the in-repo fill files (round_032/fills_struct.csv, round_033/fills_sides.csv; leg-level series are not stored there) for NHL totals or alt-goal combo fills. If none can be identified, mark the NHL concentration markup unknown and keep ANCH10H as the adverse case.

## T4 — L06 2-game vs 3-game at 100x and 250x, second half, 6+ game slates
Paired $1 diff (2-game − 3-game) on the same draw, tier-1-first, ANCH10 primary, ANCH10H and FIT-style smooth+kink (ZERO) reported; plus each R_adj. Concentration predicts 2-game ahead. Battery + pass 158.

## Exposure note
Report that these slates have been scored many hundreds of times; an independent check needs held-out slates from Dec 15 on with placement asks outside protected databases.
