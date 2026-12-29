# Kalshi market identity correction — paper only

Both named December 1 games passed the complete grader, including ESPN identity and final scores, start and frozen timing, Kalshi subtitle and rule, terminal binary settlement, settlement time and agreement with ESPN. Colorado State and Seattle both settled YES. This is a corrective, outcome-exposed analysis, not a prospective test.

| December 1 priced sample | n | Model Brier | Ask Brier | Model log loss | Ask log loss |
|---|---:|---:|---:|---:|---:|
| Original cumulative baseline | 31 | 0.17679 | 0.18805 | 0.51727 | 0.53884 |
| Previously recovered, ESPN-only | 8 | 0.15026 | 0.13186 | 0.46493 | 0.41458 |
| New settlement-verified games | 2 | 0.03519 | 0.00520 | 0.16243 | 0.06278 |
| Combined | 41 | 0.16470 | 0.16817 | 0.48975 | 0.49137 |

Combined model minus ask is −0.00347 Brier, 95% interval [−0.03090, 0.02279], and −0.00162 natural-log loss, interval [−0.06184, 0.05731]. Intervals resample games 2,000 times with seed 20261201, using the existing grader. Both include zero. The eight previously recovered games remain ESPN-only, so the combined sample is not wholly settlement-verified; asks are captured prices, not fills. This is not a sealed cumulative score or promotion decision.

The December 2 frozen priced rows for Michigan State, Indiana State, Morehead State, Texas State and Mississippi State were checked against public ESPN headers and current Kalshi market subtitles and rules: **5 verify, 0 fail** the identity checks. All five markets were active at the check. This is an identity-only dry run; finality, game start and settlement checks still apply when scoring.

[New score and source receipts](score_market_identity.json) contain the frozen rows, API evidence for the two regrades, the five dry-run checks, inputs' SHA-256 hashes, and all combined rows. [Addendum](ALIAS_PREREG_ADDENDUM.md) was committed before regrading. The first addendum was amended and committed again before regrading when the live Seattle header required a guarded ticker-verified prefix. No existing score or grade file was overwritten.
