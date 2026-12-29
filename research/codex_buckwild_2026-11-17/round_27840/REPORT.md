# Round 27840 — long-snapper role recency

## Head-coach review

R27839 improved a joint continuity score on exposed offensive-line data, but its baseline was underconfident, and it established neither the dependence mechanism nor a priced betting edge. That sample is now closed. A series of unpriced historical tests and repeated gate-status rounds has not established a profitable system. This round tests one narrow, previously unregistered role-stability equation; it does not repair the lack of independent market evidence. Substantive individual critiques of every previous round remain unfinished. Six ideas and the single selected B-FORM-01 adaptation are documented in [PREREG.md](PREREG.md).

## Result

For a recorded NFL long snapper with a positive special-teams snap count, predict whether his share of special-teams snaps is at least 30%. Both probabilities use five to ten strictly earlier qualifying appearances with the same beta smoothing. The baseline weights them equally; the candidate weights them with a four-appearance half-life. The effective prior weight also changes. The 30% threshold was fixed in advance but is an arbitrary research choice, not an exchange line or a validated measure of snapping quality.

The exposed 2024–25 historical evaluation contains **1,058 appearances, 543 games and 40 players**; 529 appearances in each season. Earlier test-season weeks inform later forecasts. No threshold, time window, or parameter was tuned in this study; the seasons had been exposed to prior research and are **not an independently blind holdout**. Of 3,384 2020–25 LS records, 156 were invalid or outside the preregistered scope and no duplicate rows remained to remove. This is a conditional role-share forecast; it does not predict whether a snapper will be active or perform well.

| Metric | Equal-weight baseline | Four-appearance decay | Candidate − baseline | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.255200 | 0.255700 | +0.000500 | [−0.002714, +0.003810] | 1.000 |
| Log loss | 0.707681 | 0.707340 | −0.000341 | [−0.007611, +0.007021] | 1.000 |

Neither comparison met the preregistered improvement criterion. The baseline mean forecast was **58.23%**, the candidate **56.64%**, and the observed rate **57.37%**. In the candidate's inclusive 70–90% band, 182 correlated appearances averaged **75.70%** forecast against **63.74%** observed; this is descriptive, not a separate hypothesis test.

Intervals resample entire games 5,000 times and are not multiplicity-adjusted; the p-values are Holm-adjusted across the two prespecified losses. Game clustering does not separately capture dependence from the same 40 players across weeks, shared week shocks, selection across the broader adaptive research program, or input corrections. Source receipt times, active status, lineup selection, game identity and settlement terms were not independently authenticated. No matched Kalshi asks, fees, depth or fills were joined. Market log loss, ROI, an executable edge and a 750x/1000x joint-ticket valuation are unavailable. No model or coefficient is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27840_LS_SNAP_RECENCY_LOOK.jsonl) were committed as `f481679d4` before scoring. The [implementation and synthetic tests](test_study.py) were committed as `1e294c184`; both tests passed, covering chronological histories, target-week isolation, duplicate removal, score arithmetic and game-bootstrap/Holm output. Input hashes matched before and after the single score. [Results](results.json) retain the numerical output and hashes; the [scored ledger record](../../codex_manager/look_ledger/NFL_R27840_LS_SNAP_RECENCY_SCORED.jsonl) counts the first identified look in this distinct family and LS sample. Older unindexed work could overlap. The runner refuses a second score.

Earlier work completed the NHL v2 grade/v3 workload test (R27760), college clock comparison (R27761), and player-line curve and frozen proposal (alt-line lane R74). The as-of A1/A3/A4 protocol remains unfit and unscored subject to its existing 30-slate and coverage requirements; this report does not waive or retire it. No fwd_dec3 gate or sealed outcome was checked; no live database, real-bet data, protected process or placement code was accessed, and no bet was placed.

The [separate scoreboard entry](SCOREBOARD_ENTRY.md) records this unpriced result without staging unrelated shared-scoreboard changes. No priced 750x+ paper ticket or new paper hit was produced; fair pre-fee break-even probability is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading was outside this one-item round. Disk was below 25 GiB; this round generated no bulky derived artifact suitable for compression, and no files were deleted.
