# Round 27800 — punt-return opportunity distribution

## Head-coach review

R27799's inside-20 punt proxy produced no Holm-significant gain and had no real-price comparison. Earlier rounds repeatedly used exposed data, weak controls and status reports as if they were fresh evidence. A substantive individual review of every preceding round remains incomplete. This round fixes one comparison in advance, checks its sample against closed cohorts and reports the result without claiming a betting edge. Five alternatives are recorded in [PREREG.md](PREREG.md).

## Historical comparison

For the opportunity-model idea in backlog B-FORM-03 and the idea bank's punt-return opportunity concept, compare a Poisson with a negative-binomial count distribution with the same mean and fixed size 2. The mean uses up to eight previous recorded appearances, at least five, with previous mean at least 0.5 punt returns. The outcomes are at least two and at least three returns. This is a narrow return-count model; it does not test the idea bank's blowout or game-script mechanism.

The protocol and first planned look were committed as `43955a1f5`. Before any selected outcomes were opened, a check found that its 2024–25 sample could overlap already-closed defensive-back and other player samples. The original look was withdrawn unscored. The same fixed equation was amended in commit `45ef93e07` to use the separate 2022–23 regular-season sample, with 2020–21 history. Prior weeks of the evaluation seasons may enter later predictions. Earlier football archives and outcomes were previously exposed, so this is chronological and out-of-fit, not a blind independent validation. There are **1,171 player-games, 532 games and 91 players**: 589 player-games in 2022 and 582 in 2023. Observed source records are not proof of pregame availability or a listed market. Missing return counts were excluded rather than imputed as zero; the source's recording and correction timing were not independently authenticated.

| Outcome | Metric | Poisson | Negative binomial | Difference | Game-clustered 95% CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 2+ returns | Brier | 0.232461 | 0.229043 | −0.003418 | [−0.007119, +0.000128] | 0.07399 |
| 2+ returns | Log loss | 0.656387 | 0.648114 | −0.008273 | [−0.016229, −0.000775] | 0.07399 |
| 3+ returns | Brier | 0.163788 | 0.159369 | −0.004419 | [−0.005859, −0.003102] | 0.00080 |
| 3+ returns | Log loss | 0.519238 | 0.499795 | −0.019443 | [−0.025771, −0.013400] | 0.00080 |

Lower is better; difference is negative-binomial minus Poisson. Both 3+ comparisons meet the preregistered Holm criterion; neither 2+ comparison does. Unadjusted percentile intervals resample whole games 5,000 times; the centered-bootstrap p-values use plus-one correction and Holm over all four comparisons. Clustering does not separately address repeated players, shared weeks or uncertainty around the chosen fixed dispersion; multiplicity from the wider adaptive research program is not included. The comparator is a simple Poisson, not necessarily the best established return model.

The candidate predicted **34.80%** on average for 2+ returns versus **39.11%** observed, and **18.95%** for 3+ versus **19.47%** observed. Neither candidate forecast had a probability in the inclusive 70–90% band, so that band has no calibration estimate. Selection conditions on a recorded appearance; missing appearances, changing role, game-day participation and subsequent rule or regime changes may affect application.

## Economics, custody and checks

No timestamp-matched Kalshi asks, fees or fills were joined. Market log loss, paper ROI and executable edge are unavailable. No 750x+ priced paper ticket or hit was produced; joint probability, maker payout and fill-adjusted EV are unknown. Before costs, fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x. **No promotion or live wiring.**

[Study code](study.py) verifies the committed amended preregistration and shared planned entry before reading historical inputs and refuses a repeat score. [Results](results.json) preserve input hashes, exclusions, metrics and calibration; the shared ledger records the scored first look. Three synthetic tests passed for strictly prior history, missing counts, duplicate-week removal, probability arithmetic and Holm adjustment. The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its original 30-slate and coverage requirements. The fwd_dec3 gate was not checked. No sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed.

The shared scoreboard has unrelated existing edits; the [scoped scoreboard entry](SCOREBOARD_ENTRY.md) documents this study. The broad regrade and individual review of every prior round were not performed. Disk had about 20 GiB free, below 25 GiB; this round generated no bulky derived files of its own to compress, and no files were deleted.
