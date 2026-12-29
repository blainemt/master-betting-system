# Round 27773 — same-team defensive sack dependence

## Head-coach review

R27772 improved a tackle-count score against a simple baseline, but its data were exposed and it had no executable prices. Earlier rounds repeatedly confused the appearance of progress with repeated replays or status checks. Here the drill is a fixed, registered joint-probability equation relevant to parlays, with no claim of a market edge. The [preregistration](PREREG.md) lists six candidate ideas and selects only one.

## Result

The preregistration and planned look were committed as `c830edd60` before historical outcomes were read. The IDEAS_BANK.md proposes same-team defensive sack dependence. For the two qualifying defensive linemen with the highest prior eight-appearance sack-credit means on each team, the candidate assumes a shared gamma-distributed pass-rush opportunity factor. The comparator assumes independence using the **same** individual gamma-Poisson marginal forecasts. Both use fixed shape 4, without fitting any parameter on the 2024–25 test seasons. The event is that both receive at least half a sack. Recorded appearances supply the inputs and select the pairs, with at least five earlier appearances per player.

The exposed retrospective archive gives **1,085 team-game pairs from 544 games**: 544 pairs in 2024 and 541 in 2025. There were no duplicate player-game or player-week rows and no inconsistent team-game dates removed. Counts and input hashes are in [results.json](results.json). Season/week inputs are strictly prior; the archive has previously been studied and the seasons are not a globally blinded holdout.

| Metric | Independence | Shared opportunity | Difference | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.119700 | 0.128192 | +0.008492 | [+0.007629, +0.009377] | 0.000400 |
| Log loss | 0.402550 | 0.422565 | +0.020016 | [+0.017779, +0.022322] | 0.000400 |

Lower is better: **both scores worsen** after the prespecified Holm correction across the two tests. Whole-game percentile intervals use 5,000 resamples, are unadjusted for multiplicity and do not separately cluster repeated players or weeks. The adjusted p-value is limited by bootstrap resolution.

Joint hits occurred **106/1,085 (9.77%)**, against **24.87%** predicted by independence and **27.05%** by the shared-factor equation. The individual marginals were also severely high: the first player averaged **57.17% predicted versus 31.80% observed**; the second, **40.47% versus 25.81%**. This misspecification makes the comparison a poor test of the true dependence between well-calibrated marginals: it does not show that the actual dependence is negative or that a different dependence model would fail. Treating half-sack credits as gamma-Poisson counts is a rough model of official credit allocation. Requiring recorded, valid historical stat rows and choosing two from the retrospective file does not reproduce a pregame roster, player availability, or contract and void rules; prior recorded appearances may be selectively missing. Historical receipt times were not certified.

No synchronized native asks, sizes, fees, fills or settlement rules were joined. Market log loss, paper ROI and executable joint edge are unknown. **The candidate is not promoted or wired live.**

## Custody and scoreboard

[Study code](study.py), [results](results.json) and the shared planned and scored ledger records preserve the fixed design and full comparison. The [scoreboard entry](SCOREBOARD_ENTRY.md) records the available NFL joint result and its missing market metrics. No priced 750x+ ticket or paper hit was created; fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x, before costs. The separate as-of coefficient preregistration was formally reported in the prereg: no fit or score, and its original 30-slate and coverage requirements remain in force. The fwd_dec3 gate was not checked and sealed outcomes were not opened.

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27773/study.py` reproduces the study against the current files; their hashes are recorded but the inputs are not immutable. Two synthetic tests passed, covering the joint equation, chronological history, pair ordering and duplicate exclusion. No live database, placement code, real-bet data or protected process was accessed. Disk was about 4 GiB free, below the 25 GB trigger; this round created no bulky finished derived artifacts to compress. No files were deleted.

A substantive individual critique of every prior round remains unfinished; this report reviews the previous round and the recurring evidence failures without claiming an exhaustive review. The shared scoreboard already has unrelated working-tree edits; the scoped entry is appended without staging those edits.
