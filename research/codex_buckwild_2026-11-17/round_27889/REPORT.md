# Round 27889 — opposing rushing and passing joint probability

## Head-coach review

R27888 improved exposed receiver-pair log loss, but its forecasts, participation selection and missing prices did not establish an edge. The wider program has repeatedly used exposed seasons, weak comparisons and status loops without proving market profitability. This round tests one distinct joint equation and records its limitations; substantive individual critiques of every prior round remain unfinished. The [preregistration](PREREG.md) lists five potential drills and freezes the selected one.

## Result

For each team, the event pairs a recorded running back's 15+ carries with an opposing recorded quarterback's fewer than 30 attempts. Player selection and marginal forecasts use only earlier recorded appearances, but actual participation is known retrospectively. The candidate applies a fixed negative Farlie–Gumbel–Morgenstern dependence to the product of the smoothed marginal forecasts. It is a mathematical assumption, not a fitted effect, game-script measurement or causal explanation. This adapts idea-bank round 113 item 35, without claiming to identify favorites.

| Metric | Independence | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.149581 | 0.148154 | −0.001428 | [−0.002501, −0.000320] | 0.0164 |
| Log loss | 0.476305 | 0.477133 | +0.000828 | [−0.003509, +0.005312] | 0.7181 |

Lower is better. Brier meets the fixed two-comparison Holm criterion; log loss does not. The 1,033 directional team-pairs cover 544 games (519 pairs in 2024, 514 in 2025), with 175 joint hits (16.94%); independence predicted 20.63%, the candidate 18.44%. Marginal RB forecasts averaged 45.42% versus 44.14% observed, and QB forecasts averaged 45.41% versus 43.27% observed. Both marginal errors can affect the joint result, so the result does not identify dependence. Four candidate probabilities fell in the 70–90% band, averaging 71.28% with zero hits; this is far too sparse for a reliability claim.

The last-eight-appearance histories were shifted before each game week. The 2024–25 forecasts use only earlier appearances, but the seasons are already exposed to extensive prior research and are not an untouched holdout. The two-sided bootstrap resamples complete games, with 5,000 draws; it does not separately handle repeated players, weeks or the broader adaptive search. No authenticated pregame lineups, actual Kalshi asks, fee, fills, settlement mappings or paper ROI were available. The test does not show a profitable combo or justify promotion. Gross breakeven for 750x and 1000x is approximately 0.1333% and 0.1000% before costs; no such paper ticket was priced or graded here.

## Custody and checks

The protocol and planned [ledger entry](/workspace/master-betting/research/codex_manager/look_ledger/NFL_R27889_OPPOSING_RB_QB_LOOK.jsonl) were committed as `6ce920791` before outcome access. The scorer and four synthetic tests were committed as `838fbc776` before the single run. Tests cover target-week leakage, FGM bounds, reciprocal opponent mappings and scoring/adjustment output. The [results](results.json) and separate scored ledger entry preserve the look. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code, or protected process was accessed; no bet or order was placed. The as-of A1/A3/A4 coefficient study remains unfit and unscored under its unchanged 30-slate and coverage gates; this round does not waive or retire them.

The live-clock, NHL v2/v3, and player-line reliability items already have reports in R27761, R27760, and alt-line lane R74. Broad regrading and individual prior-round reviews were not performed in this one-item round. Free disk was approximately 21 GiB, below the 25 GiB trigger; this round created no bulky derived files to compress and deleted nothing. The shared scoreboard had unrelated existing edits; the entry is appended in the working tree and recorded separately in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) to avoid committing those unrelated changes.
