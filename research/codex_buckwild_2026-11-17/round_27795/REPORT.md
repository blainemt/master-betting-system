# Round 27795 — defensive-back interception recency

## Head-coach review

R27794's recency model made pass-defense forecasts worse and did not establish market value. Earlier rounds too often recycled exposed observations, shifted windows, used weak controls or reported waiting as progress. The next drill is a fixed comparison with honest uncertainty and eventual independently priced forward evidence. An individual substantive critique of every earlier round remains unfinished. This round's [preregistration](PREREG.md) considered six hypotheses and selected the four-appearance half-life in backlog B-FORM-01 for one distinct recorded statistic.

## Registered historical result

The protocol and shared planned look were committed as `0ad8a9c18` before reading this round's historical target outcomes. For each recorded defensive-back appearance, both forecasts use the prior five to eight recorded appearances and a negative binomial with variance μ + 0.15μ². The baseline mean weights them equally; the candidate uses exponentially decaying weights with a four-appearance half-life. Both estimate the chance of at least one interception. Only strictly earlier player-weeks inform each prediction; 2024 and 2025 are evaluation seasons, with 3,616 and 3,710 player-games respectively. Earlier weeks may inform later weeks. The archive is previously exposed, so the seasons were held out from this equation's specification but are **not independently blinded**.

The fixed sample contains **7,326 player-games, 441 players and 544 games**. Source hashes and all eligible player/game identities matched R27793; this is conservatively the **third and final look on that overlapping sample**, now closed. These are recorded appearances, not authenticated pregame availability or a complete player roster. The source's exact stat revision timing and contract settlement rules were not independently verified.

| Metric | Equal-weight | Four-appearance decay | Decay minus baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | .071651 | .072330 | +.000679 | [+.000218, +.001108] | .0056 |
| Log loss | .364965 | .366975 | +.002011 | [+.000260, +.003690] | .0218 |

Lower is better. Both comparisons show deterioration at the local two-test Holm threshold; this fixed recency equation fails its prespecified improvement criterion. The 5,000-resample percentile intervals are unadjusted and cluster whole games, not repeated players, teams or common weekly shocks. The local multiplicity adjustment does not cover the broader adaptive research program. This does not establish that all recency models fail.

The candidate averaged **6.98%** against **7.26%** observed, and had **zero forecasts** in the inclusive 70–90% band. These calibration summaries are descriptive. No timestamp-matched Kalshi asks, settlement authentication, depth, fees or fills were available, so market log loss and paper ROI are unknown. No priced 750x+ ticket or paper hit was produced; model joint probability and fill-adjusted EV are unknown. Gross fair break-even before fees is 0.1333% at 750x and 0.1000% at 1000x. **No promotion or live wiring.**

## Custody and verification

Two synthetic tests passed for strict earlier-only histories, decay, duplicate removal, probability calculation and Holm adjustment. [Study code](study.py) verifies the committed preregistration and planned record, verifies input hashes and eligible identities against R27793, and refuses to repeat a completed score. [Results](results.json) retain the counts, hashes and statistics; the shared ledger records the scored and closed sample. The shared scoreboard contained unrelated working-tree edits, so this round's [scoped entry](SCOREBOARD_ENTRY.md) was also saved separately for a clean commit.

The pre-existing as-of A1/A3/A4 coefficient preregistration is formally reported unfit and unscored; its original 30-distinct-slate and coverage requirements remain unchanged. The earlier clock, player-line reliability and NHL v3 tasks were reported in R27761, alt-line lane R74 and R27760 respectively. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. The requested broad regrade of settled real/paper legs was not performed in this single-item round. Disk was below 25 GB free; this round made no bulky derived files to compress and no files were deleted or archived.
