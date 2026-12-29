# Round 044 preregistration (paper only)
Written Dec 16 2026 ~3:25 AM PT, before any round 044 build. Second round under EXPONENTIAL_LOOP.md; ledger read first (L04, L07, L18–L22 as of b1ca1b395).
No live quote, preview, order or sell. No paid fetch. Exposed slates Oct 22 – Dec 14 only (code filters date <= 2026-12-14). No frozen rule is scored.

## Common design (as round 043)
Pool, tiers, bands, smooth+kink fit on the 236 fills (round_033/fills_sides.csv). Pairs-term settings FIT/ZERO/CORRH as before. 200 draws per date, arms share games within a draw, 30 build attempts, main seed 44 plus 4401–4405. Paired $1 P&L difference with equal weight per date and a 2000-rep date bootstrap. R_adj = hits / Σ(1/pay) with a date bootstrap.
Battery on every comparison: pricing (the settings listed per test), leave-one-date-out (LOSO) keeps the sign, top date ≤ 50% of the gain, 4+ game slates, 5 extra seeds keep the sign, halves (≤ Nov 18 / after) same sign, build rate (EMPTY if < 10% or < 3 hit dates), plus a looks count.
Call: SUPPORTED (in-sample) only if the co-primary CIs exclude 0 (or 1 for R_adj) AND every battery item passes; positive primary with any battery failure = FRAGILE (named); opposite-direction CI = REFUTED; else INCONCLUSIVE.

## T1 — L07 pricing support
Anchored markup: ln M = ln 2.65 + b_n·(n − 33) + b_mg·(maxgame − 3), where 33 and 3 are the mean legs and mean max legs per game of the 4 real NHL prop fills (Nov 28, 25–42 legs, 13 games), and b_n = −0.0024 and b_mg = +0.0392 are the fitted smooth+kink slopes. ANCH = primary. ANCHQ adds the fitted price-level slopes, anchored at the fills' mean −ln q and kink. ANCH125 = ANCH × 1.25 (adverse).
(a) 2-game 250x tier-1-first, rebuilt and paid under ANCH. SUPPORTED above implied only if the R_adj CI is > 1 under ANCH and ANCHQ and the battery passes. ANCH125 is part of the pricing item: its CI must also be > 1 for SUPPORTED.
(b) Supported shape: S3 = tier-1-first with at most 3 legs per game across 10 games (slates with ≥ 10 games), at 50x, 100x and 250x under ANCH (support: n and maxgame inside the fills' range). Same R_adj rule. Smooth+kink FIT is reported for reference.

## T2 — L21 falsification
2-game 50x. PAIRHI = same-player pairs first, but only players with any leg above .90, then tier-1-first. PAIRLO as round 043. Co-primary: PAIRLO − PAIRHI under ZERO and CORRH, both CIs > 0. Also PAIRLO − BASE and PAIRHI − BASE. Also PAIRLO − BASE without Nov 9, and on 4+ game slates only. FIT is reported for reference. The lead stands only if PAIRLO beats PAIRHI.

## T3 — L20 CAP's own price
CAP (one leg per player) R_adj against 1 at 5-game 500x and 6-game 1000x. CAP has no repeated players, so its price is the same under every pairs setting; scored under ZERO. SUPPORTED above implied only if the CI is > 1 and the battery passes. BASE R_adj (ZERO) is reported for reference.

## T4 — L22 leg-and-rung drop
Group = assists 2+ legs (KXNHLAST, 2+) asked .84–.90 on top-line forwards (TOP) or power-play defensemen (D_PP). Rule fixed on Oct 22 – Nov 18: drop the group in the second half if its first-half bust rate minus implied exceeds the whole pool's first-half bust minus implied; otherwise T4 is NOT RUN. DROP (tier-1-first without the group) vs BASE, scored on Nov 19 – Dec 14 at 2-game 50x and 250x. Co-primary FIT and ZERO.

## T5 — PAIRLO 50x two-day rollover
Same draw index on consecutive slate dates, $1 rolled. PAIRLO rollover − BASE rollover, equal weight per date pair, bootstrap over date pairs. ZERO primary; CORRH and FIT reported. Per-date-pair table of the pairs where either arm cashes. SUPPORTED only if ZERO and CORRH CIs are > 0, all seeds are positive, and the top pair is ≤ 50%.

## Who missed
The most damaging busted legs across round 044 tickets, why they busted, and any pregame bucket that separates them; else "none found yet". Pregame quiet-night signals stay parked (L09).
