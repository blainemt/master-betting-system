# Head coach: the referee adjustment was too small; fix the shaky NHL baseline

Round 66's referee adjustment did not clear its test, used a previously examined season and had no executable prop price. The next drill was to check why NHL shot forecasts were so far too high. A recency-aware baseline materially improves that historical replay, but it has not beaten Kalshi and is not ready for use.

## NHL shot forecast: historical research lead, no promotion

The [second preregistration](PREREG_v2.md) was committed as `b234376c12679432e15924d9603c24946e3fc60e` before this forecast test. It compares round 58's old-history baseline with a new version using each team's last 20 relevant games and the league's last 300 prior games. Predictions use only earlier dates; the same date's games update the history afterward. The target is the visiting team's shots on goal, not an individual player prop.

| Threshold | 2025–26 games | Old / new log loss | Old minus new, 95% game interval | BY q |
|---|---:|---:|---:|---:|
| 25+ shots | 1,269 | 0.79596 / 0.62751 | +0.16845 [0.13383, 0.20292] | 0.00018 |
| **30+ shots, primary** | **1,269** | **0.75930 / 0.61461** | **+0.14469 [0.11311, 0.17653]** | **0.00018** |
| 35+ shots | 1,269 | 0.44068 / 0.35793 | +0.08275 [0.05912, 0.10615] | 0.00018 |

Lower log loss is better. For 30+ shots, the old model predicted **56.28%**, the new model **34.06%**, and **34.20%** actually happened. Brier score improved from **0.27701 to 0.21320**. The 2024–25 development replay had 1,256 games and a primary gain of **0.15648** [0.12294, 0.19067]; its old/new predictions were 62.69%/39.64% versus 37.34% observed. The 2025–26 replay contains 167 dates; the sample is the available source, not every NHL game.

This meets the numerical rule for an **exposed historical predictive lead**, not a blind validation. The three thresholds were corrected within each of the two years; six forecast tests and five source-audit tests ran in total. The corrections do not cover the wider adaptive research program. Game intervals do not fully account for shared teams or dates. The old baseline was badly miscalibrated, so beating it is a useful repair target, not proof the new model is good against a competent market. A [separate reconstruction](recency_verification.json) reproduced the 2025 primary game count, predictions and log losses, but did not independently audit every source game or the bootstrap. Full [results](recency_results.json) and [code](recency.py).

There are **no matched Kalshi prices, depth, independently custodied forecasts or settlements** for this test. Model-versus-market log loss, fee-adjusted ROI and +1¢ stress are unavailable. **NEEDS_FORWARD_DATA for economics; no feature or model promoted.** The 2025–26 season was already examined in this project; the 2026–27 historical holdout was not opened.

## Source check: informative but partly built in

The [first preregistration](PREREG.md), committed as `673ed8a39cca7903102d043ff488410bd48239f2` before the check, selected 20 regularly spaced games per completed season, 100 total. All 100 archived visiting shot totals matched the current NHL play-by-play team total. Each season's mean source-minus-official difference was **0.00** [0.00, 0.00] using the registered game bootstrap; all five BH and BY q values were **1.0**. The zero-width bootstrap intervals merely reflect 20 identical zero errors per season; they do **not** prove the true error rate is zero.

**Important limitation:** the [original collector](../round_1/nhl_collect.py) had already rejected games whose event count disagreed with that same NHL team-total field. Thus this is partly a repeat of a built-in acceptance rule, not an independent estimate of source error or missing-game bias. Five separate current official box-score responses, one selected game per season, also matched ([check](verification.json)); that small check shares the NHL data provider. Player attribution, revisions, failed source collection and unsampled games remain unaudited. The 100 exact response hashes and game IDs are in [receipts](audit_receipts.json); complete response bodies were not retained.

## Frozen forward paper tests

At **7:15 PM PT Nov 28**, the [read-only inventory](status_fast.json) still had zero stored paper grades. A refreshed public settlement reconciliation of the existing Nov 25–Nov 28 **5:24 PM PT** cohort reused 1,635 finalized ticker receipts and queried 300 more; **906 planned tickers remain unqueried**, alongside unresolved and future games. This is an incomplete selected subset, not a verified full-cohort outcome or proof of execution. See [reconciliation](reconciliation.json).

- **Wind W1/W1e/W1a2:** provisional matched results were respectively NFL **2/2**, **2/2**, **1/1** and CFB **1/2**, **1/1**, **1/2**. These groups can overlap. **W1m** matched NFL **27/32 rungs in two games** and CFB **18/36 in two games**. Rungs within a game are dependent. Each sport needs at least 40 windy games plus the frozen conditions: **NEEDS_FORWARD_DATA**.
- **NBA scorekeeper S1L:** 1,735 matched rungs in 24 games; adjusted / midpoint log loss **0.447890 / 0.447636**, difference **+0.000254** [−0.001317, +0.001682] by game. Adjusted probability averaged **40.60%**, observed **40.58%**. This is against a midpoint, not an executable ask; partial settlement and eligibility checks remain. Although 150 rungs were exceeded, those unresolved conditions prevent a final verdict: **NEEDS_FORWARD_DATA**.
- **NBA scorekeeper S1P:** 6 wins in 16 matched picks across 8 games; illustrative fee-proxy ROI **−25.32%** [−54.26%, +9.29%], **−26.84%** with a 1¢ worse entry. Displayed prices do not prove fills; pending results could change this partial estimate. **NEEDS_FORWARD_DATA**.
- **N1b injury-news CLV:** zero stored signals and zero verified 30-minute follow-ups versus the 100-signal gate; CLV unavailable. **NEEDS_FORWARD_DATA**.

The shared status program opens the database for writing and overwrites a shared file, so this round used a [bounded read-only local inventory](status_fast.py). The collector was already running and was not modified. The settlement fee approximation is `0.07 × price × (1 − price)`; real fee rounding and fills remain unverified.

## Parlay readiness and next drill

This round built **0** paper 750x+ combinations, observed **0** maker prices and settled **0/0**. Whole-day count, calibrated joint chance, actual payout and fill haircut are unknown. Gross 750x and 1000x require chances above **0.1333%** and **0.1000%**, respectively, before costs; the model-to-break-even gap is unknown. There are zero newly independently graded legs in the 75–<85% and 85–<95% buckets. [Scoreboard entry](SCOREBOARD_ENTRY.md).

Next: lock the recency model and check it against independently frozen NHL shot forecasts and native asks where those markets actually exist, with valid rules, timestamped pregame roster, displayed side/size and settlement. Independently audit omitted games and player shot assignment, then test whether a fixed rink adjustment adds to this improved baseline on genuinely new data. Do not retune the already-exposed 2025–26 season. [Five ranked ideas and an open claim](IDEAS_AND_CLAIM.md) are local handoffs; shared catalog and playbook are outside this round's authorized write scope.

Firecrawl used **0 credits** in this round; the live balance was **59,538 at 7:15 PM PT**, above the 15,000 reserve and subject to concurrent use. Public NHL and Kalshi settlement endpoints were read only. No bets, orders, RFQs or exchange tickets were placed.
