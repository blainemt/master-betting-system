# Round 27835 — shared offensive-line snap uncertainty

## Head-coach review

R27834 improved an individual snap-share forecast against a simple baseline, but its exposed archive, missing generic `OL` positions and conditional-on-participation sample make that a poor basis for an actionable edge. Repeated unpriced historical comparisons and prior status-only rounds have not demonstrated a market advantage. Individual substantive critiques of every previous round remain unfinished. The [preregistered protocol](PREREG.md) considered six ideas and selected only an equation for shared offensive-snap uncertainty.

## Chronological historical comparison

For every unordered pair of eligible same-team offensive linemen, the event is that **both** play at least 90% of offensive snaps. Each marginal uses a smoothed success rate from up to ten strictly earlier recorded appearances. The baseline multiplies the two probabilities; the candidate adds a fixed 0.25 Farlie-Gumbel-Morgenstern dependence term. No coefficients were fit or tuned. Earlier evaluation-season appearances can update later forecasts. These are previously exposed seasons, so the chronology prevents fitting on each evaluated appearance but does **not** create a blind holdout.

The sample contained **11,857 pairs across 988 team-games and 534 games**: 7,398 pairs in 272 games in 2024 and 4,459 pairs in 262 games in 2025. Many pairs share players, teams and outcomes. They come from the exact 5,211-player-appearance cohort of R27834; some games lacked two eligible same-team players. Pairs receive equal weight, and bootstrap resampling keeps complete games together.

| Metric | Independence baseline | Dependence candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.193698 | 0.193231 | −0.000467 | [−0.000704, −0.000245] | 0.000400 |
| Log loss | 0.576664 | 0.575109 | −0.001555 | [−0.002200, −0.000947] | 0.000400 |

Both comparisons meet the registered negative-difference and two-test Holm 5% rule. The 95% percentile intervals are unadjusted and use 5,000 whole-game bootstrap draws; they do not account separately for repeated players, teams, dates, parameter uncertainty, source corrections or the broader adaptive research search. The baseline averaged **48.65%**, the candidate **49.22%**, and the observed pair rate was **53.23%**. Thus the improvement may partly reflect raising already underconfident joint predictions; this comparison does **not** identify the true dependence coefficient or establish that dependence caused the improvement. The candidate's descriptive 70–90% band contained 2,501 correlated pairs, averaging **79.60%** against **81.57%** observed; it is not a validated haircut.

Both players are selected retrospectively for positive participation, so neither forecast predicts inactive or zero-snap players. The fixed historical position scope excludes generic `OL` labels, including 1,386 regular-season rows in 2025 identified after R27834, limiting coverage and season comparability. Source receipt and correction times are not authenticated. No contemporaneous Kalshi prices, settlement terms, depth, fees or fills were joined; market loss, executable value, ask-based ROI and ticket economics are unknown. No promotion or live wiring follows.

## Custody and verification

The [preregistration](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/NFL_R27835_OL_PAIR_LOOK.jsonl) were committed as `ddd525c6e` before the selected outcomes were loaded. The [implementation](study.py) and synthetic checks were committed as `ef09f8c14` before scoring; two tests passed for pair construction, the equation, game clustering, Holm bounds and duplicate rejection. Registered source and preparation-helper hashes matched before and after the score. The [results](results.json) and [scored ledger entry](../../codex_manager/look_ledger/NFL_R27835_OL_PAIR_SCORED.jsonl) record the first identified family look and second overlapping sample look; older unindexed work cannot be ruled out. The runner refuses a second score.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records these unpriced model-only numbers. No new priced 750x+ ticket, joint chance at a fill, paper hit, or ask-based ROI was produced. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Broad regrading of all settled real and paper legs was not performed in this single-item round.

The prior clock, NHL and player-line reliability studies already have reports. The existing A1/A3/A4 as-of coefficient preregistration remains formally unfit and unscored under its unchanged 30-slate and coverage gates; it is not waived or retired. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed, and no bets or orders were placed. Free disk was below 25 GB; this round generated no bulky derived file to compress and deleted nothing.
