# Round 048 preregistration (paper only)
Written Dec 16 2026 ~4:10 AM PT before any round 048 build or scoring. Sixth round under EXPONENTIAL_LOOP.md; ledger read first (as of 778c06fd2). No messages.
No live quote, preview, order or sell. Exposed slates Oct 22 – Dec 14 only. No frozen rule scored.

## Common
Pool, tiers, 200 draws/date, 30 build attempts, fresh seeds 48 + 4801–4805. R_adj = hits / Σ(1/pay), 2000-rep date bootstrap.
Markups: ANCH10 (2.65 at the 4 real NHL fills; legs +0.0081, max legs/game +0.0281) and ANCH10H (+0.0378 per max leg per game). Slate filter: 6+ games.
Battery: pricing (ANCH10 primary, ANCH10H adverse), LOSO, top date ≤ 50% of hits, without top 2 dates > 1 (pass 158), seeds > 1, halves > 1, build ≥ 10% and ≥ 3 hit dates, looks count. 4+ game slates is replaced by the 6+ filter.
Who missed: killing legs plus any pregame signal.

## T1 — L07 full battery
2-game tier-1-first rebuilt on 6+ game slates only at 50x and 100x. SUPPORTED above implied only if R_adj CI > 1 under ANCH10 and ANCH10H and every battery item passes. Second primary check (T2): the same cell on Nov 19 – Dec 14 only.

## T2 — L24 current-price regime
The T1 cells (50x, 100x) restricted to Nov 19 – Dec 14. Report R_adj, CI, without top 2 dates (within the second half), seeds. "Stays above 1" = point R_adj > 1; "supported there" = CI > 1.

## T3 — L08/L18 upper bands
3-game 250x, 3-game 500x, 4-game 1000x tier-1-first under ANCH10 on 6+ game slates. R_adj, build rates, battery + pass 158. Also ANCH10H.

## T4 — L06 pricing input
Before this prereg: fills with max legs/game ≥ 10 split by content. NHL-only (all legs NHL): 0 fills. Mixed (some NHL): 24 fills. No NHL (NBA etc.): 14 fills.
Descriptive plan (no outcome legs used): report the refit slope for mixed vs no-NHL fills with its se. Build ANCHMIX = 2.65 anchor with the mixed-fill slopes, and re-price the T1 100x/50x cells under ANCHMIX. If the mixed fit is too imprecise or the slopes implausible, say so. Also price the round 048 tickets by direct prediction from the mixed fit at their own (legs, max legs/game, price level), if feasible, and report it as descriptive.
