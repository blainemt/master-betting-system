# Round 038 — 500x shapes at the smooth+kink markup; trim arm at 3-game 500x and 4-game 1000x; tier-1-only pairs at 2-game 250x; freeze of the 2-game 50x/100x pairs rules and 50x rollover
Paper only. Prereg and freeze: PREREG.md and FREEZE_R037_PAIR_50_100.md, committed c34e08cba (Dec 16 2:02 AM PT) before any round-038 build or score. Code: run_r038.py (built from run_r037.py; results.txt, results.json, run.log); explore038.py (explore038.txt, post-hoc look at where trim hits came from). tickets.csv and seed_tickets.csv are local only (size). Markup: SMOOTH+KINK, refit identically. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; frozen round-028 and round-036 rules not scored.

## Counterargument first
- **The big trim number is one slate.** 3-game 500x trim tickets hit 165 times on Nov 18 (82.5% of that night's 200 tickets) and 5 times on every other date combined (0.33% of 1,497). Leave-one-date-out flips the sign when Nov 18 is dropped. By the preregistered rule (fewer than 3 hit dates across both arms) the trim − BASE comparison is EMPTY, and trim − PAIR is INCONCLUSIVE.
- **The 3-game 500x pairs gain leans on Nov 9** (84% of the summed difference, 83 of PAIR's 148 hits). It stays positive without Nov 9 (leave-one-date-out min +$0.83) and in 5/5 seeds, but it is the same heavy date that carried rounds 037's 50x/100x pairs gains.
- **The tier-1-only pairs result at 250x contradicts itself:** main seed −$0.21 [−0.52, −0.002] (REFUTED), but all 5 extra seeds are positive (+0.05 to +0.31). PAIRT1 tickets are nearly the same as tier-1-first (same 20.1 pairs per ticket), because few players have both legs in tier 1. Read it as no effect.
- Exposed data only, 43 dates.

## 500x shape search (preregistered bar: BASE builds on >= 50% of draws)
| shape | arm | built | legs | pairs | hit rate (hits, dates) | median pay | R_adj [CI] | $1 P&L |
|---|---|---|---|---|---|---|---|---|
| **3-game 500x** | tier-1-first | **0.96** | 56.6 | 13.5 | 0.61% (50, 6) | 408 | 2.48 [0.50, 4.92] | +1.49 |
| **3-game 500x** | **pairs first** | 0.96 | 60.0 | 28.5 | **1.79% (148, 11)** | 414 | **7.50 [1.45, 16.97]** | +6.52 |
| 3-game 500x | pairs + trim | 0.20 | 76.6 | 28.4 | 10.0% (170, 2) | 407 | 40.96 [0.00, 116.68] | — (one slate) |
| 4-game 500x | tier-1-first | 1.00 | 43.5 | 4.4 | 0.18% (13, 4) | 417 | 0.74 [0.05, 1.98] | −0.25 |
- **3-game is the 500x shape.** It builds on 96% of draws (2-game built on 5% in round 037). 4-game also builds but cashes far less (R 0.74).

## 4-game 1000x and the trim arm
| arm | built | legs | hit rate (hits, dates) | median pay | R_adj [CI] |
|---|---|---|---|---|---|
| tier-1-first | 1.00 | 63.5 | 0.16% (12, 3) | 815 | 1.33 [0.00, 3.77] |
| pairs first | 1.00 | 68.6 | 0.30% (22, 4) | 819 | 2.45 [0.11, 6.51] |
| pairs + trim | 0.54 | 92.9 | 0.10% (4, 2) | 813 | 0.82 [0.00, 2.25] |
- Trimming hurts at 4-game 1000x: it needs ~93 legs, so it fills up with .88–.93 legs that bust instead (Montour, Toews, Matthews, Matthew Wood).
- For comparison, 3-game 1000x tier-1-first was R 4.24 and pairs 4.85 in round 037, so 3 games stays the better 1000x shape.

## Primary comparisons (paired $1 P&L, both built, date-clustered 95%)
| comparison | n | diff | call | seeds 3801–3805 | leave-one-date-out | top date |
|---|---|---|---|---|---|---|
| 3-game 500x trim − tier-1 | 1,697 | +$37.27 [−6.99, +116.05] | **EMPTY** (2 hit dates) | +34 to +38 | [−2.73, +42.42], flips (Nov 18) | Nov 18 |
| 3-game 500x trim − pairs | 1,697 | +$35.01 [−11.11, +114.48] | INCONCLUSIVE | +32 to +36 | flips (Nov 18) | Nov 18 |
| 4-game 1000x trim − tier-1 | 3,988 | −$1.44 [−4.16, +0.00] | EMPTY (2 hit dates) | −0.20 to −0.81 | [−1.52, −0.21] | Dec 12 86% |
| 4-game 1000x trim − pairs | 3,988 | −$2.89 [−8.20, +0.00] | INCONCLUSIVE (leans worse) | −1.66 to −2.06, 5/5 | [−3.05, −0.43] | Dec 12 86% |
| 2-game 250x tier-1 pairs − tier-1 | 3,430 | −$0.21 [−0.52, −0.002] | REFUTED (main seed) | +0.05 to +0.31, UNSTABLE | [−0.23, −0.09] | Dec 12 62% |

Secondary:
- **3-game 500x pairs − tier-1: +$5.04 [+0.43, +13.93] SUPPORTED**; hit rate +1.2 pts [+0.1, +3.3]; seeds +5.05 to +5.92 (5/5); leave-one-date-out [+0.83, +5.22], no flips; Nov 9 84%.
- 4-game 1000x pairs − tier-1: +$1.12 [−0.11, +2.80] INCONCLUSIVE; seeds +0.68 to +1.24 (5/5).
- 2-game 250x pairs − tier-1: −$0.56 [−1.35, −0.01] REFUTED; seeds all negative. This replicates round 037.

## Who missed
Same repeat killers everywhere: Marner 2+ PTS at .84, Celebrini 2+ at .84, Robert Thomas 2+ at .80, LaCombe 2+ at .87, Gostisbehere 2+ at .86. Pairs builds add high-ask star rungs (Leo Carlsson 3+ at .93, Geekie 2+ at .93) that bust on loud nights. Those cost at 250x but are outweighed at 500x and below by the pairs cashing together.

## Verdict
- **500x now has a shape that builds: 3 games.** Tier-1-first R 2.48 [0.50, 4.92]; pairs first R 7.50 [1.45, 16.97], beating tier-1-first by +$5.04 [+0.43, +13.93] per $1, stable across 5 seeds. Nov 9 carries most of it.
- **The trim idea is untested in any clean way.** At 3-game 500x it built on only 20% of draws and all but 5 hits came from Nov 18. At 4-game 1000x it leans worse (−$2.89 vs pairs, 5/5 seeds negative). Dropping the repeat-killer roles pushes builds into higher-ask legs that bust instead.
- **At 250x, pairs don't help in either form.** All pairs −$0.56 [−1.35, −0.01]. Tier-1-only pairs are essentially tier-1-first (−$0.21 main seed, positive on the other seeds). Tier-1-first stays the 250x build.
- **Pairs-first is now supported at 50x, 100x (round 037) and 3-game 500x.** It leans positive at 1000x (3-game and 4-game), and loses at 250x. Nov 9 and Dec 12 carry much of these gains.
- **Frozen for held-out (not scored):** 2-game 50x and 100x pairs-first, and the 50x two-day rollover.
- Confidence: moderate on the 3-game 500x shape and pairs lead (seed- and LOSO-stable, one heavy date); low on trim.

## Ticket building
No live change. Paper guidance: 500x as 3-game pairs-first; 250x tier-1-first; no trim.

## Held-out
Held-out scored: 0 slates. Promotions: 0. Frozen and waiting: round-028 SEL, round-036 3-game 1000x pairs, round-037 2-game 50x/100x pairs + 50x rollover.

## Next test
Round 039: freeze 3-game 500x pairs-first for held-out slates. In-sample, find out why pairs lose at 250x but win at 50x/100x/500x: split pairs by ask level (both legs ≤ .90 vs any leg > .90) and by role at 250x and 500x. Also find what made Nov 9 and Dec 12 such heavy pair-cashing nights (low-scoring slates, specific teams), and whether a pregame signal predicts them.

VERDICT_SUMMARY: 3-game is the 500x shape (builds 96%; tier-1-first R 2.48 [0.50, 4.92]); 3-game 500x pairs-first R 7.50 [1.45, 16.97], +$5.04 [+0.43, +13.93] vs tier-1-first, 5/5 seeds, LOSO-stable, Nov 9 84%; trim at 3-game 500x EMPTY (165 of 170 hits on Nov 18), at 4-game 1000x leans worse −$2.89 [−8.20, +0.00] vs pairs; 250x pairs −$0.56 [−1.35, −0.01] REFUTED, tier-1-only pairs −$0.21 [−0.52, −0.002] main seed but seeds positive (no effect); 4-game 1000x pairs − tier-1 +$1.12 [−0.11, +2.80] INC; 50x/100x pairs and 50x rollover frozen for Dec 16+; exposed only; no ticket change; confidence: moderate (3-game 500x pairs), low (trim)
