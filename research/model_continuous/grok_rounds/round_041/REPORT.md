# Round 041 — do the pairs-first edges survive without the unsupported same-player pairs discount?
Paper only. Prereg: PREREG.md, committed 11a9063e6 (Dec 16 2:31 AM PT) before any build or score. Prompted by the Blindspots audit research/blindspots/2026-12-16_pairs-first-edge-rides-unsupported-pairs-markup.md (a7646c6ac). Code: run_r041.py (one build run per markup; run_FIT/ZERO/CORR/CORRH.log), combine041.py (scoring; results.txt, results.json, combine.log; an empty-comparison guard was added after the first scoring run crashed on a markup where nothing built, no analysis change). tickets_*.csv and seed_tickets_*.csv local only. The audit's live-quote step was NOT done. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored.

Every markup was used for both banding and payout, so tickets were rebuilt under each (not just re-priced). FIT = smooth+kink with the pairs term as fitted (−0.0137 per repeated-player leg); ZERO = same with the pairs term 0; CORR = makers charge the full measured co-cash lift (+0.0677 per pair); CORRH = the audit's partial charge (+0.031).

## Counterargument first
- **The pairs term moves BASE too.** Tier-1-first tickets also carry many same-player pairs (13.9 per ticket at 3-game 500x, 26.8 at 3-game 1000x), so every all-NO NHL stack's price depends on this untested term, not just pairs-first.
- **If makers charge for the correlation, the big 3-game stacks barely exist.** Under CORR, 3-game 500x built 234 tier-1-first tickets and 0 pairs-first; 3-game 1000x built nothing under CORR or CORRH. Those scenarios can't be compared, but they say the whole 500x/1000x NHL all-NO line rests on how Kalshi prices same-player overlap.
- **The 50x pass is narrow under ZERO** (CI lower +$0.04) and leans on 2-game draws; with any correlation charge it disappears.
- Seed 41 doesn't reproduce round 040's 1000x pass even under FIT (+$0.27 [−0.003, +0.67] vs +$0.49 [+0.001, +1.35]): that result was knife-edge.

## Results (PAIR − tier-1-first, $1 P&L, both built; date-equal weight, date bootstrap 95%)
| shape | FIT (pairs −0.0137) | ZERO (pairs 0) | CORRH (+0.031) | CORR (+0.0677) | **call (FIT and ZERO must both pass)** |
|---|---|---|---|---|---|
| **3-game 500x** (≥ 4-game slates) | +$0.86 [+0.21, +1.69], seeds 5/5 + | **+$0.03 [−0.43, +0.41]**, seeds 4/5 + (−0.33 to +0.35) | 87 matched, 0 hits | pairs-first never builds | **NOT SUPPORTED (fails under ZERO)** |
| **3-game 1000x** (≥ 4-game slates) | +$0.27 [−0.003, +0.67], seeds 5/5 + | −$0.44 [−1.31, +0.00], 1 hit date, seeds 5/5 − | nothing builds | nothing builds | **EMPTY / NOT SUPPORTED** |
| 2-game 50x (≥ 3-game slates) | +$0.94 [+0.08, +2.21], seeds 5/5 + | **+$0.68 [+0.04, +1.60]**, seeds 5/5 + (+0.66 to +0.84) | +$0.07 [−0.28, +0.47] | −$0.03 [−0.07, 0.00] (few builds) | **SUPPORTED (both)** |
| 2-game 100x (≥ 3-game slates) | +$0.64 [−0.18, +1.70], seeds 5/5 + | +$0.33 [−0.01, +0.72], seeds 5/5 + | −$0.45 [−0.95, −0.02] | 5 tickets | **NOT SUPPORTED (fails under both)** |

Arm detail (seed 41):
| markup | shape | tier-1-first R_adj [CI] | pairs-first R_adj [CI] | hit rate tier-1 vs pairs |
|---|---|---|---|---|
| FIT | 3-game 500x | 3.36 [0.67, 7.44] | 4.20 [1.34, 8.78] | 0.82% vs 1.01% |
| ZERO | 3-game 500x | 2.62 [0.51, 5.55] | 2.64 [0.63, 5.33] | 0.64% vs 0.65% |
| ZERO | 3-game 1000x | 3.76 [0.00, 12.72] | 2.69 [0.00, 9.25] | 1 hit date each |
| FIT | 2-game 50x | 1.50 [0.72, 2.39] | 2.47 [1.17, 4.09] | 3.6% vs 5.9% |
| ZERO | 2-game 50x | 1.44 [0.66, 2.31] | 2.18 [1.03, 3.48] | 3.5% vs 5.2% |
| ZERO | 2-game 100x | 2.04 [0.75, 3.55] | 2.44 [1.07, 3.98] | 2.5% vs 2.9% |
| CORRH | 2-game 50x | 1.33 [0.62, 2.14] | 1.46 [0.68, 2.39] | 3.2% vs 3.5% |

- With the pairs term at 0, pairs-first tickets need more legs to reach the band (3-game 500x: +7.3 legs vs tier-1-first, against +3.2 under FIT). That wipes out the hit-rate gain at 500x and 1000x.
- At 2-game 50x, pairs-first still cashes much more often without the discount (5.2% vs 3.5%), because the same-player co-cash lift (1.070) is large relative to a 40-leg ticket. A correlation charge of +0.031 per pair, about half the measured lift, removes it.

## Verdict
- **The 3-game 500x and 1000x pairs-first edges were the pricing assumption.** With the pairs term at 0: 500x +$0.03 [−0.43, +0.41], 1000x −$0.44 [−1.31, +0.00] (1 hit date). Neither passes both markups. The frozen round-036 (3-game 1000x) and round-038 (3-game 500x) pairs rules should be read as unsupported in-sample.
- **2-game 50x pairs-first survives the zero-discount check:** +$0.68 [+0.04, +1.60] with the term at 0 and +$0.94 [+0.08, +2.21] as fitted, stable across 5 seeds each. It does not survive makers charging even half the measured correlation (+$0.07 [−0.28, +0.47]).
- **2-game 100x pairs-first is not supported:** +$0.33 [−0.01, +0.72] at 0 and +$0.64 [−0.18, +1.70] as fitted.
- **Bigger point:** every NHL all-NO stack carries many same-player pairs, so the real price of same-player PTS+AST overlap decides whether 500x and 1000x NHL stacks can be built at all. That is a pricing question only a real quote can settle, and it needs Blaine's go-ahead.
- Confidence: high that the 3-game pairs edges depend on the discount; moderate on the 50x result (narrow under ZERO, gone under a correlation charge).

## Ticket building
No live change. Paper guidance: don't use pairs-first at 500x/1000x; 2-game 50x pairs-first is the only pairs result that survives a zero discount, and it is still pricing-sensitive.

## Held-out
Held-out scored: 0 slates. Promotions: 0. Frozen rules (round-028 SEL, round-036 3-game 1000x pairs, round-037 2-game 50x/100x pairs + 50x rollover, round-038 3-game 500x pairs) unchanged; their in-sample basis is now weakened as above.

## Next test
Round 042: make big NHL stacks robust to how makers price same-player overlap. Test a one-leg-per-player arm (CAP: no same-player pairs at all) against tier-1-first at 2-game 50x/100x/250x and 3-game 500x/1000x under all four markups. CAP tickets don't depend on the pairs term, so a CAP edge would hold whatever Kalshi does. Separately, the decisive check is a real read-only quote on matched NHL builds with and without same-player pairs; that needs Blaine's explicit go-ahead and has not been requested.

VERDICT_SUMMARY: with the same-player pairs markup term at 0, 3-game 500x pairs-first − tier-1-first +$0.03 [−0.43, +0.41] (FIT +$0.86 [+0.21, +1.69]) NOT SUPPORTED; 3-game 1000x ZERO −$0.44 [−1.31, +0.00] (1 hit date), FIT +$0.27 [−0.003, +0.67] NOT SUPPORTED; 2-game 50x ZERO +$0.68 [+0.04, +1.60], FIT +$0.94 [+0.08, +2.21] SUPPORTED both (5/5 seeds) but CORRH +$0.07 [−0.28, +0.47]; 2-game 100x ZERO +$0.33 [−0.01, +0.72] NOT SUPPORTED; if makers charge the co-cash lift, 3-game 500x/1000x all-NO stacks barely build; no live quote taken; exposed only; no ticket change; confidence: high (3-game pairs edge = pricing assumption), moderate (50x)
