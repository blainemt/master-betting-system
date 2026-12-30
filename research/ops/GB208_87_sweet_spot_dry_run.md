# GB-208: 87% ladder floor and sweet-spot selection

Dry run for the Dec 30, 2026 4:30 AM PT ladder, using the Dec 30 all-rungs pool generated at 12:30 AM PT and the same cached public market quotes. GET-only; no bets placed.

## Comparison with the 85% build

| Tier | Legs, 85% → 87% | Posted multiplier, 85% → 87% | Estimated fill, 85% → 87% | 87% model_p min / avg | 87% in-house gate min / avg | 87% ask range | 87% legs at 0.87–0.92 | Target reached |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 50X | 33 → 37 | 51.22x → 51.23x | 41.1x → 41.1x | 0.8790 / 0.9258 | 0.8928 / 0.9329 | 0.87–0.92 | 37/37 | yes |
| 100X | 32 → 30 | 26.20x → 14.81x | 22.8x → 13.6x | 0.8790 / 0.9251 | 0.8815 / 0.9358 | 0.88–0.95 | 20/30 | no |
| 250X | 18 → 17 | 5.89x → 4.01x | 5.7x → 3.9x | 0.8790 / 0.9281 | 0.8910 / 0.9434 | 0.89–0.95 | 10/17 | no |
| 500X | 10 → 9 | 2.63x → 1.97x | 2.6x → 1.9x | 0.8885 / 0.9217 | 0.9058 / 0.9421 | 0.90–0.95 | 4/9 | no |
| 1000X | 8 → 5 | 2.06x → 1.48x | 2.0x → 1.5x | 0.9075 / 0.9124 | 0.9218 / 0.9389 | 0.92–0.93 | 3/5 | no |

Every tier produced a dry-run ticket, but only 50x reached its target, as in the 85% baseline. The early board was thin; the ladder retains its best-effort behavior without dropping below 87%.
The 50x ticket uses more legs because the 85% baseline included seven legs priced at 0.85–0.86. With sweet-spot ranking, the default prewarm pool now retains the other 0.87–0.95 rungs on each line: the generated default pool had 448 legs, 194 priced 0.87–0.92, versus 242 and 59 in the earlier default snapshot.

Checks on all 87% ticket legs: 0 floor, cap, model-gate, or side-first violations; no ask above 0.95. Side-first annotations across ticket legs: aligned 92, unannotated 6. Existing side-first behavior leaves some alt lines unannotated when a main line or projection is missing; this change preserves that behavior.

Some calibrated model_p values remain below the ask while the in-house model gate passes and is at least the ask; this existing distinction was also present in the 85% build.

Prebet audit: 50X UNVERIFIED, 100X BLOCK (sharp_disagreement_gt_7pp), 250X BLOCK (sharp_disagreement_gt_7pp), 500X UNVERIFIED, 1000X UNVERIFIED.

The Louisville low team-total YES leg (calibrated 0.9800, sharp 0.8619) initially ranked near the top by edge. Legs with recorded sharp disagreement above 7 pp are now ranked last, which removed it from the 50x ticket. The 100x and 250x tickets still use it as a last resort on this thin board.

## Ranking comparisons on the same 87% candidates

| Tier | 87% floor without sweet-spot ranking | 87% with sweet-spot ranking | Sweet-spot without conviction | Conviction on vs off: changed legs | Average main-line conviction, off → on |
|---|---:|---:|---:|---:|---:|
| 50X | 38 legs, 51.65x | 37 legs, 51.23x | 37 legs, 51.23x | 0 | 0.1442 → 0.1442 |
| 100X | 27 legs, 11.39x | 30 legs, 14.81x | 30 legs, 14.81x | 0 | 0.1355 → 0.1355 |
| 250X | 16 legs, 3.94x | 17 legs, 4.01x | 17 legs, 4.01x | 0 | 0.1124 → 0.1124 |
| 500X | 9 legs, 2.01x | 9 legs, 1.97x | 9 legs, 1.97x | 0 | 0.1096 → 0.1096 |
| 1000X | 6 legs, 1.63x | 5 legs, 1.48x | 5 legs, 1.48x | 0 | 0.0640 → 0.0640 |

Main-line conviction is the model's probability that the chosen direction wins on the main line, minus 0.5. It is added to the ranking score with weight 0.2 and only affects ordering.
On the 50x ticket, average main-line conviction among the first ten selected legs changed from 0.1858 without the term to 0.2075 with it. With a larger offline test weight of 0.6, the number of changed legs per tier was 0, 0, 0, 0, 0.

## Historical check, before the Dec 28 holdout

Source: research/creative/work/gb206/stage2_kalshi_legs.parquet, Dec 3–25, 2026. Separate by sport; side-first aligned legs; ask 0.87–0.95; model_p ≥0.87 and ≥ ask; one rung per line and side. Groups are conviction tertiles within each sport.

| Sport | Lowest conviction | Middle conviction | Highest conviction | Highest minus lowest, 95% CI clustered by game |
|---|---:|---:|---:|---:|
| NBA | 93.55% (174/186) | 88.11% (163/185) | 90.27% (167/185) | -8.7 to +2.1 pp |
| NCAAB | 90.05% (199/221) | 89.59% (198/221) | 87.78% (194/221) | -7.7 to +3.5 pp |
| NHL | 95.92% (47/49) | 81.63% (40/49) | 91.67% (44/48) | -14.1 to +5.7 pp |

Higher absolute conviction on the main line did not produce a higher hit rate on these qualifying alt legs.

Splitting instead by the model's main-line edge over the market:
- NBA: lower half 90.65% (n=278), upper half 90.65% (n=278).
- NCAAB: lower half 87.65% (n=332), upper half 90.63% (n=331).
- NHL: lower half 90.41% (n=73), upper half 89.04% (n=73).

Decision: keep Blaine's conviction term enabled, but as a secondary ranking factor (0.2 rather than the initially tried 0.6). It cannot admit a leg that fails the 87% floor, side-first gate, or model gate.
