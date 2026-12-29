# Round 042 — one leg per player (CAP, no same-player pairs) vs tier-1-first at 2-game 50x/100x/250x and 3-game 500x/1000x under four pairs-markup assumptions
Paper only. Prereg: PREREG.md, committed c24e7551a (Dec 16 2:44 AM PT) before any build or score. Code: run_r042.py (built from run_r041.py; one run per markup, run_FIT/ZERO/CORRH/CORR.log), combine042.py (from combine041.py; results.txt, results.json, combine.log; its "no matched tickets" line says "PAIR built" where it means CAP built, a leftover label). tickets_*.csv, feas_*.csv and seed_tickets_*.csv local only. No live quote requested or taken; no fetches, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored.

Markups as round 041, used for banding and payout: pairs term FIT (−0.0137), ZERO (0), CORRH (+0.031, half the measured co-cash lift), CORR (+0.0677, full lift). CAP tickets carry no same-player pairs, so their price is the same under all four; BASE (tier-1-first) tickets carry 8–34 pairs and their price moves with the term.

## Counterargument first
- **CAP can't reach the big bands from 2–3 games.** One leg per player roughly halves the usable pool, so CAP builds on 51% of 2-game 50x draws, 14% at 100x, 2% at 250x, 27% at 3-game 500x and 0% at 3-game 1000x. Most comparisons are thin or EMPTY, so this round can't say much about 250x–1000x.
- **The CAP − BASE comparison is only over draws where CAP builds,** which are the slates with the most players, so it is a selected subset.
- Two co-primary markups (FIT and ZERO) were required to pass; only 50x and 100x had enough tickets to test.

## Build rates and returns (seed 42)
| shape | markup | BASE built | CAP built | BASE R_adj [CI] | CAP R_adj [CI] |
|---|---|---|---|---|---|
| 2-game 50x | FIT | 0.96 | 0.51 | 1.42 [0.69, 2.23] | 1.53 [0.52, 2.75] |
| 2-game 50x | ZERO | 0.93 | 0.50 | 1.42 [0.73, 2.19] | 1.65 [0.59, 2.93] |
| 2-game 50x | CORRH | 0.74 | 0.51 | 1.35 [0.62, 2.19] | 1.50 [0.52, 2.69] |
| 2-game 50x | CORR | 0.34 | 0.51 | 1.23 [0.30, 2.40] | 1.72 [0.70, 2.92] |
| 2-game 100x | FIT | 0.82 | 0.14 | 2.24 [0.88, 3.87] | 1.58 [0.00, 4.20] |
| 2-game 100x | ZERO | 0.70 | 0.14 | 2.28 [0.93, 3.89] | 1.53 [0.00, 3.91] |
| 2-game 100x | CORRH | 0.29 | 0.14 | 1.64 [0.28, 3.66] | 1.17 [0.00, 3.04] |
| 2-game 100x | CORR | 0.08 | 0.14 | 0.81 [0.00, 3.16] | 2.13 [0.00, 5.34] |
| 2-game 250x | FIT / ZERO | 0.41 / 0.21 | 0.02 | 3.43 / 3.30 | 0 hits |
| 2-game 250x | CORRH / CORR | 0.02 / 0.01 | 0.02 | 0 hits | 0 hits |
| 3-game 500x | FIT | 0.95 | 0.27 | 2.26 [0.62, 4.26] | 1.66 [0.00, 5.48] (1 hit date) |
| 3-game 500x | ZERO | 0.84 | 0.27 | 2.03 [0.39, 4.44] | 2.02 [0.00, 6.71] |
| 3-game 500x | CORRH | 0.11 | 0.26 | 2.03 [0.00, 7.44] | 2.92 [0.00, 8.85] (2 hit dates) |
| 3-game 500x | CORR | 0.03 | 0.27 | 0 hits | 2.69 [0.00, 8.48] (2 hit dates) |
| 3-game 1000x | FIT / ZERO | 0.64 / 0.29 | 0.00 | 4.46 / 2.26 | — |
| 3-game 1000x | CORRH / CORR | 0.00 | 0.00 | — | — |

## Primary comparisons (CAP − BASE, $1 P&L, both built, date-equal weight, date bootstrap 95%)
| shape | FIT | ZERO | CORRH | CORR | call |
|---|---|---|---|---|---|
| 2-game 50x | −$0.16 [−0.36, +0.02], seeds 5/5 − | −$0.16 [−0.41, +0.07], seeds 5/5 − | +$0.01 [−0.14, +0.23] | +$0.13 [−0.06, +0.37] | **NOT SUPPORTED** |
| 2-game 100x | −$0.96 [−2.17, −0.08] | −$0.49 [−1.27, +0.01] | +$0.07 [−0.12, +0.35] | EMPTY | **NOT SUPPORTED** (leans worse) |
| 2-game 250x | EMPTY (0 hits) | EMPTY | EMPTY | EMPTY | **EMPTY** |
| 3-game 500x | −$0.29 [−0.86, 0.00], 1 hit date | −$0.26 [−0.76, 0.00], 1 hit date | 1 hit date | EMPTY | **EMPTY** |
| 3-game 1000x | 17 matched | 13 matched | none | none | **EMPTY** |

- Under the markups that favor overlap (FIT, ZERO), CAP is slightly worse than tier-1-first at 50x and clearly worse at 100x. Dropping a player's second leg means reaching the band with more different players, which spreads risk across more stars who can each bust.
- Under the correlation-charge markups, BASE gets expensive and rarely builds above 50x, while CAP builds the same as before. CAP 50x is then about even or slightly ahead (+$0.13 [−0.06, +0.37] under CORR).

## Verdict
- **One leg per player does not beat tier-1-first.** 2-game 50x −$0.16 [−0.36, +0.02] (FIT) and −$0.16 [−0.41, +0.07] (ZERO), negative in all 10 extra seeds; 2-game 100x −$0.96 [−2.17, −0.08] (FIT) and −$0.49 [−1.27, +0.01] (ZERO).
- **But CAP is the only build whose price doesn't depend on how Kalshi prices same-player overlap.** CAP 2-game 50x returns R_adj ≈ 1.5–1.7 under every markup (CIs reach about 0.5–0.7). If makers charge for the correlation, CAP is the build that still exists at 50x–500x (3-game 500x CAP builds on 27% of draws under every markup; tier-1-first builds on 3–11% under the correlation charges).
- **CAP can't reach 250x or 1000x from 2–3 games** (2% and 0% of draws). Robust big payouts need a bigger pool per ticket.
- Confidence: moderate that CAP doesn't beat tier-1-first when overlap isn't charged; low on everything at 250x–1000x (too few builds).

## Ticket building
No live change. Paper guidance: the 50x–100x tier-1-first stack is fine if overlap isn't charged; if Kalshi turns out to charge for same-player overlap, switch to one leg per player. The real price of overlap still decides which build to use, and it can only be learned from a quote, which needs Blaine's go-ahead.

## Held-out
Held-out scored: 0 slates. Promotions: 0. Frozen rules unchanged.

## Next test
Round 043: give CAP enough players to reach the big bands. One leg per player with more games per ticket: 3-game 100x, 4-game 250x, 5-game 500x, 6-game 1000x, against tier-1-first on the same games, under all four markups, on slates with enough games, date-equal weight. Earlier rounds found spreading across games hurts tier-1-first, so this tests whether pricing-robust spread builds can still clear R_adj 1. Also, in the CAP pool, prefer the player's lower-ask leg or the AST leg and see which single leg per player cashes more.

VERDICT_SUMMARY: one-leg-per-player (CAP) vs tier-1-first: 2-game 50x −$0.16 [−0.36, +0.02] FIT / −$0.16 [−0.41, +0.07] ZERO (10/10 seeds negative) NOT SUPPORTED; 2-game 100x −$0.96 [−2.17, −0.08] FIT / −$0.49 [−1.27, +0.01] ZERO NOT SUPPORTED; 250x, 3-game 500x and 1000x EMPTY (CAP builds 2%, 27%, 0%); CAP price is markup-independent (50x R_adj 1.5–1.7 under all four markups) and is the only build that still exists at 50x–500x if makers charge the co-cash correlation (tier-1-first builds 3–11% at 3-game 500x then); no live quote; exposed only; no ticket change; confidence: moderate (no CAP edge at 50x/100x), low (250x–1000x)
