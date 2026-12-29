# Round 27807 — MLB team-run count equation

## Head-coach review

R27806's isotonic model failed to improve its Platt comparator, and its exposed, unpriced sample could not establish a betting edge. Earlier rounds too often recycled outcomes, weak baselines or status checks. This round tests a distinct fixed count equation and keeps the economic claim separate. An individual substantive critique of every prior report remains unfinished. The [preregistration](PREREG.md) considered six hypotheses and selected team-run dispersion.

## Historical comparison

For each MLB team-game, the fixed mean averages the team's previous 20-game scoring mean and the opponent's previous 20-game runs-allowed mean, with at least ten earlier eligible games each. Both forecasts use that same mean. The baseline assumes Poisson counts; the candidate assumes a negative binomial with variance `mu + 0.15 mu²`. Each target date uses only earlier dates, and all sides on a date are forecast before their outcomes update the histories. The test uses **9,472 team-games in 4,736 games**, 30 teams, from the 2024 and 2025 regular seasons; 2022–23 supply initial history. Earlier test-season games feed later forecasts.

| Team runs | Metric | Poisson | Negative binomial | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 3+ | Brier | 0.227171 | 0.215102 | −0.012069 | [−0.013412, −0.010765] | 0.000800 |
| 3+ | Log loss | 0.664527 | 0.623048 | −0.041479 | [−0.045827, −0.037266] | 0.000800 |
| 5+ | Brier | 0.246572 | 0.243020 | −0.003552 | [−0.004278, −0.002862] | 0.000800 |
| 5+ | Log loss | 0.687088 | 0.679407 | −0.007681 | [−0.009217, −0.006210] | 0.000800 |

Lower is better. All four comparisons favor the candidate under the registered Holm correction, but the **Poisson comparator is simple and both models remain overconfident**. For 3+ runs, the candidate predicted 73.20% overall against 69.12% observed; its 70–90% band averaged **76.48% versus 70.84% hits** across 6,765 team-games. For 5+, candidate mean was 42.72% versus 41.94% observed; only two candidate forecasts entered 70–90%. These are descriptive, correlated bands, not evidence for a haircut or a market edge.

The 2024–25 seasons were held out from fitting this fixed equation, but the archive and seasons were previously exposed: this is chronological out-of-fit research, not independently blinded validation. Both sides of a game remain in one bootstrap cluster. The 5,000-resample percentile CIs are unadjusted and do not separately cover repeated teams, shared dates, refitting uncertainty or the wider adaptive research program; Holm covers only the four prespecified tests. Historical source receipt and correction timing were not authenticated. Scheduled nine-inning games include extra innings; both sides of games involving a same-date team conflict were excluded. Of 9,890 source games, 192 failed the preregistered scope or validity checks and 322 eligible games were removed for same-date team conflicts. Counts, hashes, exact metrics and the fixed random seed are in [results.json](results.json).

No timestamp-matched Kalshi asks, contract terms, fees, depth or fills were joined. Market log loss, ask-based paper ROI and executable edge are **unavailable**. No model was promoted or wired live.

## Custody and scoreboard

The [planned look](../../codex_manager/look_ledger/MLB_R27807_TEAM_RUNS_LOOK.jsonl) and protocol were committed before accessing selected outcomes; commit `6797c6358` finalized the doubleheader rule. The [study](study.py) verifies the committed registration, refuses a second score and records source hashes; two synthetic tests passed for prior-only histories, same-date conflicts, scores and Holm adjustment. The [scored ledger entry](../../codex_manager/look_ledger/MLB_R27807_TEAM_RUNS_SCORED.jsonl) records the first look of this distinct family and sample. MLB specialist pitcher and batter studies used overlapping seasons; they were not team-run distribution tests, and this result is exposed rather than independent.

The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its unchanged 30-slate and coverage requirements. No fwd_dec3 gate check, sealed outcome, live database, protected process, real-bet data or placement code was accessed. No priced 750x+ paper ticket or paper hit was produced; joint probability and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) preserves this result without staging unrelated shared-scoreboard changes. Free disk was approximately 5.8 GiB, below the requested 25 GB trigger; this round created no bulky derived files to compress and deleted nothing.
