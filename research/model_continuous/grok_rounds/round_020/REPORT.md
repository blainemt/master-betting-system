# Round 020 — bigger bands (50x–1000x) for game-stacked high-alt NO tickets, plus 50x rollover chains
Paper only. Prereg: PREREG.md, committed 82cb1624f before any ticket was built. Code: run_r020.py (results.txt, run.log, tickets.csv). Data: round_017/rows_exposed.csv, on disk, no fetch. Ideas from Blaine at 12:15 AM PT ("I want to be hitting 100x, 250x, 500x 1000x"; "also 50x and maybe roll that over"), tested as ideas, not rules.

## Counterargument first
- **All EXPOSED** (Oct 9 – Dec 14, 66 slates). Held-out Dec 15 onward not in the file, not scored.
- **Hits are few and clustered.** SA has 12 hits at 500x (8 slates) and 2 at 1000x (2 slates). Because the 200 draws per slate reuse the same games, one game where everybody stays under can produce many paper hits. Effective sample is the slates-with-a-hit column, not the ticket count.
- **Combo markup and fees ignored.** Every beat of the ask product below is same-game correlation priced at independent legs. Kalshi's combo price may already charge for it (round 015 reference ~1.17x on OT736F). At 1000x, a markup of 1.2x per 3-game stack would cut a 1.7x paper edge to about 1.4x, and a bigger markup could erase it.
- **SM1/SX look better partly because they reach the bands where SA can't.** On the same draws, SA and SM1 hit at the same rate (paired diffs ≈ 0 in every band). The unpaired SM1 edge comes from draws (mostly NHL-heavy game sets) where SA had too few legs to build.
- Rollover dollars at large rolled stakes ignore Kalshi liquidity and limits.

## Can 1–3 game stacks reach the band? (share of draws; legs per ticket)
| band | SA feasible: 1g / 2g / 3g | SA legs | SM1 feasible 1g / 2g / 3g | SM1 legs |
|---|---|---|---|---|
| 50x | 0 / .66 / .99 | 33.7 | .08 / .98 / 1.00 | 34.8 |
| 100x | 0 / .25 / .95 | 39.5 | .02 / .86 / 1.00 | 41.2 |
| 250x | 0 / .02 / .77 | 47.4 | 0 / .55 / .99 | 49.9 |
| 500x | 0 / 0 / .52 | 52.6 | 0 / .31 / .97 | 56.2 |
| 1000x | 0 / 0 / .24 | 56.9 | 0 / .12 / .89 | 62.3 |
High-alt NO legs alone cannot reach 50x+ in one game. They reach 500x only with 3 games (52% of 3-game sets), and 1000x in only 24% of 3-game sets, needing about 57 legs. Adding NHL assists NO makes 500x and 1000x reachable in about 90%+ of 3-game sets, at 56–62 legs.

## Tickets (hit/implied and $1 paper P&L with slate-clustered 95% CI)
| build | band | tickets | hits (slates w/ hit) | hit | implied | hit/implied [CI] | $1 P&L [CI] |
|---|---|---|---|---|---|---|---|
| SA | 50x | 7,171 | 189 (42) | 2.64% | 2.34% | 1.124 [0.713, 1.634] | +$0.12 [−0.27, +0.67] |
| SA | 100x | 5,154 | 71 (27) | 1.38% | 1.17% | 1.175 [0.718, 1.662] | +$0.18 [−0.27, +0.70] |
| SA | 250x | 3,364 | 22 (13) | 0.65% | 0.47% | 1.395 [0.677, 2.253] | +$0.39 [−0.31, +1.23] |
| SA | 500x | 2,204 | 12 (8) | 0.54% | 0.23% | 2.324 [0.779, 4.283] | +$1.28 [−0.21, +3.25] |
| SA | 1000x | 1,006 | 2 (2) | 0.20% | 0.12% | 1.700 [0.000, 4.355] | +$0.78 [−1.00, +3.55] |
| SM1 | 50x | 9,023 | 403 (54) | 4.47% | 2.34% | 1.906 [1.057, 3.315] | +$0.90 [+0.07, +2.29] |
| SM1 | 100x | 8,188 | 150 (41) | 1.83% | 1.17% | 1.564 [1.060, 2.193] | +$0.56 [+0.03, +1.21] |
| SM1 | 250x | 6,694 | 69 (23) | 1.03% | 0.47% | 2.199 [1.227, 3.292] | +$1.19 [+0.23, +2.33] |
| SM1 | 500x | 5,498 | 35 (12) | 0.64% | 0.23% | 2.715 [1.193, 4.489] | +$1.74 [+0.19, +3.57] |
| SM1 | 1000x | 4,321 | 20 (7) | 0.46% | 0.12% | 3.947 [1.127, 7.403] | +$2.97 [+0.14, +6.35] |
| SX | 50x | 9,287 | 373 (50) | 4.02% | 2.34% | 1.716 [0.888, 3.071] | +$0.71 [−0.12, +2.15] |
| SX | 100x | 8,654 | 130 (37) | 1.50% | 1.17% | 1.283 [0.788, 1.886] | +$0.29 [−0.20, +0.87] |
| SX | 250x | 7,900 | 66 (22) | 0.84% | 0.47% | 1.783 [1.011, 2.724] | +$0.78 [−0.02, +1.79] |
| SX | 500x | 6,715 | 45 (13) | 0.67% | 0.23% | 2.865 [1.239, 4.669] | +$1.85 [+0.34, +3.70] |
| SX | 1000x | 5,252 | 20 (11) | 0.38% | 0.12% | 3.252 [1.265, 5.663] | +$2.25 [+0.28, +4.68] |
| SL2 | 50x | 6,903 | 114 (37) | 1.65% | 2.34% | 0.705 [0.485, 0.958] | −$0.29 [−0.51, −0.05] |
| SL2 | 100x | 6,037 | 53 (21) | 0.88% | 1.17% | 0.748 [0.419, 1.138] | −$0.25 [−0.58, +0.13] |
| SL2 | 250x | 4,434 | 19 (12) | 0.43% | 0.47% | 0.914 [0.402, 1.553] | −$0.09 [−0.59, +0.52] |
| SL2 | 500x | 3,509 | 9 (8) | 0.26% | 0.23% | 1.094 [0.393, 1.886] | +$0.14 [−0.58, +1.02] |
| SL2 | 1000x | 2,481 | 0 (0) | 0% | 0.12% | 0 | −$1.00 |

Paired on the same draws: SA − SL2 is positive in every band (50x +0.89pp [+0.00, +2.22]; 100x +0.67pp [+0.25, +1.15]; 250x +0.26pp [−0.10, +0.67]; 500x +0.23pp [+0.00, +0.54]; 1000x +0.20pp [+0.00, +0.51]). SA − SM1 is about 0 in every band (50x −0.04pp [−0.77, +1.02]; 100x −0.08pp [−0.40, +0.24]; 500x +0.23pp [−0.05, +0.60]).

## Rollover (build SA; ticket-choice percentiles over 2,000 sims, median [2.5%, 97.5%], dollars, ~65 slates)
| strategy | out of pocket | ending $ | net | max drawdown |
|---|---|---|---|---|
| FLAT 50x | $65 | $83 [0, 209] | +$18 [−65, +144] | $48 [24, 65] |
| FLAT 100x | $63 | $83 [0, 258] | +$20 [−63, +195] | $58 [29, 63] |
| FLAT 250x | $59 | $0 [0, 425] | −$59 [−59, +366] | $59 [29, 59] |
| FLAT 500x | $55 | $0 [0, 832] | −$55 [−55, +777] | $55 [28, 55] |
| FLAT 1000x | $49 | $0 [0, 913] | −$49 [−49, +864] | $49 [29, 49] |
| ROLL 50x→50x | $65 | $0 [0, 1,804] | −$65 [−65, +1,739] | $65 [61, 65] |
| ROLL 50x→100x | $65 | $0 [0, 44] | −$65 [−65, −21] | $65 |
| ROLL 50x→250x / 500x / 1000x | $65 | $0 | −$65 | $65 |
Roll until bust (50x into 50x): 2.9% of chains hit the first ticket, 0.12% hit two in a row, about 1 in 125,000 hit three; median ending $0 on $65 out of pocket. SM1 check: FLAT 50x net +$60 [−25, +189], drawdown $39 [20, 56]; until-bust survival 4.5% / 0.16%; every roll strategy median −$66.

## Verdict
- **Bigger bands (SA high-alt only): INCONCLUSIVE at every band.** Point estimates beat the ask product (1.12x at 50x up to 2.3x at 500x), but every CI includes 1.0, and 500x/1000x rest on 8 and 2 hitting slates. High-alt-only stacks cannot reach 500x in 1–2 games and reach 1000x in only 24% of 3-game sets.
- **Low rungs stay bad at every band** (SL2 below implied at 50x–250x, 0 hits at 1000x; paired SA − SL2 ≥ 0 everywhere). This replicates round 019.
- **NHL assists NO are not the problem.** Paired with SA on the same draws, mixed tickets hit the same. Mixing them in is what makes 500x/1000x buildable from 3 games, and SM1's CIs sit above 1.0 at every band on paper. That edge is exposed, ignores combo markup, and is concentrated in a few games.
- **Rolling over loses to flat $1.** Chains need two ~2.5% hits in a row; median ending dollars is $0 for every roll variant. Flat $1 50x and 100x are the only strategies with a positive median net, and their CIs include losing all of it.

## Ticket building
No live ticket change from an exposed result. Candidates for the frozen Dec 15–21 held-out: (1) no low-rung NO legs at any band; (2) for 250x+ use 3-game stacks and allow NHL assists NO so the band is reachable; (3) flat $1, no rollover. Promotions: 0.

## Exposed vs held-out
Exposed: 13,200 game-set draws, 129,000+ paper tickets across 4 builds × 5 bands, 66 slates. Held-out: 0.

VERDICT_SUMMARY: game-stacked high-alt NO at 50–1000x (exposed, 66 slates): SA hit/implied 50x 1.124 [0.713, 1.634], 100x 1.175 [0.718, 1.662], 250x 1.395 [0.677, 2.253], 500x 2.324 [0.779, 4.283] (8 hitting slates), 1000x 1.700 [0, 4.355] (2) — all INCONCLUSIVE; SA can't reach 500x in 1–2 games, 1000x only in 24% of 3-game sets (~57 legs); low rungs worse at every band; assists mix = SA on paired draws, makes 500x+/1000x buildable (SM1 1000x 3.95 [1.13, 7.40], 7 slates, before combo markup); rollover loses to flat $1 (roll medians $0; 2.9% / 0.12% chain survival; flat 50x net +$18 [−65, +144], drawdown $48); no ticket change; confidence: low
