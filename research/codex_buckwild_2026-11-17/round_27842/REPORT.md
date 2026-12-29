# Round 27842 — EPL total-goal dispersion

## Head-coach review

R27841's WNBA score was invalid because a provider's season label included nonstandard games. It was also unpriced, so its arithmetic never established an edge. Many preceding rounds repeated gate checks or mined exposed historical data against weak baselines; none of that proves a profitable parlay system. Individual substantive critiques of every prior round remain unfinished. The drill here was a source-checked, preregistered count-distribution comparison with a definite stopping rule; six candidate ideas and the chosen equation are in [PREREG.md](PREREG.md).

## Result

On **740 Premier League matches**, a fixed negative-binomial goal-count distribution did not improve on a Poisson distribution using the same pre-match historical goal mean. The event was total goals **at least 3**. Both use the two teams' previous five to ten matches, strictly before the match's UTC date; the negative binomial assumes variance μ + 0.15μ². The dispersion was fixed, not fitted. The 2023–24 and 2024–25 seasons contribute 365 and 375 scoreable matches respectively, after requiring the prior histories. Earlier matches in those seasons update later predictions. The seasons are held out from choosing or fitting this fixed equation, but were already exposed historical data, not independently blind validation.

| Metric | Poisson | Negative binomial | Difference | 95% match-bootstrap interval | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.241383 | 0.242804 | +0.001422 | [−0.001993, +0.004778] | 0.7890 |
| Log loss | 0.676136 | 0.678601 | +0.002465 | [−0.005009, +0.009751] | 0.7890 |

Lower is better; differences are candidate minus baseline. Neither comparison survives the two-test Holm correction. Candidate mean probability was **55.29%**, baseline **59.77%**, and the outcome occurred **60.81%**. The candidate's descriptive 70–90% band had only **8** matches, mean prediction **71.29%** and observed **75.00%**; it cannot support a reliability conclusion.

Both complete evaluation seasons passed the registered schedule checks: 380 distinct final matches, 20 teams each playing 19 home and 19 away, and each ordered home/away pairing exactly once. The 2022–23 initialization season was also present in the retrieved calendar files; 383 events from other seasons were excluded without scoring. The 5,000-draw intervals resample matches and are unadjusted percentile intervals. Holm adjusts the two p-values; neither procedure separately captures repeated teams, shared dates, source revisions, selection across prior studies, or uncertainty in using past match averages. The historical archive's publication times were not authenticated; the simple goal average omits lineups and xG.

No contemporaneous Kalshi asks, fees, depth, fills or verified settlement mapping were joined. Market log loss, ask ROI and executable edge are unavailable. A superior historical score would not itself establish a betting edge. No promotion or live wiring.

## Custody and validation

The [protocol](PREREG.md), [planned look](../../codex_manager/look_ledger/EPL_R27842_LOOK.jsonl) and development-year source were committed as `416be4c53` before the evaluation seasons were retrieved. The compressed source archives and hashes were committed as `7a71a331d`; the [implementation](study.py) and [synthetic tests](test_study.py) as `3b8a3e582`. All three tests passed for probability calculations, same-date isolation and schedule integrity. All archive hashes matched after scoring. [Results](results.json) preserve the score and source hashes; the [scored record](../../codex_manager/look_ledger/EPL_R27842_SCORED.jsonl) counts the first identified family and sample look. Searches found no corresponding shared-ledger family, but older unindexed work may exist. The runner refuses another score once the result or scored record exists.

The earlier clock comparison, NHL v2/v3 work and player-line reliability proposal are recorded in R27761, R27760 and alt-line R74. The as-of coefficient protocol remains unfit and unscored under its unchanged 30-slate and coverage gates; no waiver or retirement is implied. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed, and no bet or order was placed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records this unpriced comparison. The shared scoreboard already contained unrelated uncommitted edits, so its new entry is left in the working tree rather than staging others' changes. No priced 750x+ paper ticket, fill-adjusted joint EV or new paper hit was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before fees. Broad regrading was not performed in this one-item round. Free space was approximately 16 GiB, under the 25 GiB trigger; this round's source archives were compressed on creation and no bulky round-owned files or other processes' files were deleted.
