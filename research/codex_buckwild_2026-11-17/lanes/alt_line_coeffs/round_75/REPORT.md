# Round 75 — historical quarterback sack-rate shrinkage

## Head-coach review and verdict

Round 74 assembled the 70–90% reliability curve and froze a paper haircut but did not validate that adjustment. Treating it as a model improvement would be premature. This round tested one different idea from the idea bank: whether a quarterback's recent pass-play exposure and a league-shrunk sack rate forecast sacks suffered better than the quarterback's recent average sack count. **NEEDS_FORWARD_DATA:** the historical scores favor the shrinkage, but the high-probability predictions are overconfident and no executable market prices were available. Nothing is promoted or wired live.

## Chronological historical result

The fixed candidate shrinks each quarterback's previous eight recorded appearances' sack rate toward the league rate using 50 pseudo pass plays; the league rate is computed only from earlier weeks. Multiplying that rate by the quarterback's prior mean pass plays gives the mean of a Poisson count model. The baseline uses prior mean sacks as the Poisson mean. Attempts plus sacks are a proxy for pass plays and omit scrambles. No current-game count or same-week league outcome enters either forecast. The 2024–25 target seasons were held out from selection of this fixed formula, but the weekly archive and its seasons were exposed in earlier research: this is chronological out-of-fit-sample evidence, not an independently blinded test. There were **1,114 quarterback-games across 541 games** (559 in 2024 and 555 in 2025). The eligible quarterback-game count and game count match the earlier R27764 QB-attempts study; its target and feature were different, but this overlap is conservatively recorded as the second look on the same apparent sample. Prior defender-sack tests had a different target.

| Sacks suffered | Metric | Recent-count baseline | Shrinkage | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.169978 | 0.168368 | −0.001610 | [−0.002942, −0.000295] | 0.0166 |
| 1+ | Log loss | 0.540685 | 0.532578 | −0.008107 | [−0.011876, −0.004306] | 0.000800 |
| 3+ | Brier | 0.226690 | 0.222766 | −0.003925 | [−0.005484, −0.002388] | 0.000800 |
| 3+ | Log loss | 0.654629 | 0.640460 | −0.014170 | [−0.019639, −0.009169] | 0.000800 |

Difference is candidate minus baseline, so negative favors shrinkage. All four tests survive Holm across the four preregistered comparisons. The 5,000-resample percentile intervals resample games and are unadjusted; they do not separately handle quarterbacks repeated across games or shocks shared within weeks. The p-values are two-sided centered-bootstrap estimates with finite-draw correction. The baseline is deliberately simple; neither the value 50 nor a Poisson distribution has been shown optimal.

The candidate predicted **85.17%** for 1+ sacks, while **78.64%** occurred. In its 70–90% band, the candidate averaged **82.24%** versus **75.81%** observed (620 quarterback-games). For 3+ sacks the candidate averaged **35.32%** versus **34.47%** observed; its small 70–90% band averaged **75.08%** versus **51.61%** observed (31 rows). These calibration summaries are descriptive, not additional hypothesis tests. Records condition on an observed QB appearance; they do not prove pregame participation, a listed contract, how voids are settled, or that the retrospective data were available unrevised at kickoff.

## Pricing, scoreboard and custody

No timestamped Kalshi asks, fills or fee observations were matched, so market log loss, ask-based ROI, and executable or parlay value are unavailable. No 750x+ priced paper ticket or hit was produced; its joint probability and fill are unavailable. Gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. A separately registered prospective, priced test would be needed before considering use.

The fixed protocol and look registration were committed as `21a120634` before the outcomes were read. The same-sample and family counts are documented in the scored ledger entry. Source hashes, exclusions, metrics and calibration are in [results.json](results.json); [study.py](study.py) reproduces the study. Two synthetic unit tests passed for duplicate filtering, strict prior-week feature construction, current-week isolation and Holm correction. No sealed outcomes, forward gate, live DB, protected process or real-bet data was accessed.
