# Round 1496 — NCAAB forward capture, paper only

## Head-coach review

R1495 preserved 101 forecasts for Dec 12, but that is not a scored market comparison. The Dec 11 capture was missing from the identified series; an incomplete cohort and scattered snapshots complicate the eventual first-forecast audit. R1462–R1479 also repeatedly shifted NBA game-winner windows after the family limit. Preserve the existing college test, close its gaps prospectively, and do not confuse forecast volume with proof of edge.

## Eligibility

The one authorized R1464 NBA 2026–27 look was already registered and scored. The candidate's log loss was 0.62336 versus 0.64255 for Elo and 0.59929 for the recorded de-vigged DK field, with Holm-adjusted p = 0.142 for each comparison and simultaneous game-clustered intervals including zero. Recorded timestamps do not establish that the DK-field values were pre-tip closes. The family is closed; see the [manager report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md). This round did not rerun it.

No due, gate-met manager look was identified. The fwd_dec3 looks are sealed until Dec 4 noon PT; the NHL looks are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. The [existing NCAAB preregistration](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), sample `CBB-CM-2026-12-04-PRESAFE`, begins Dec 4 and requires at least 14 distinct PT game dates, 200 eligible settled games, release of all applicable seals, verified exclusions and registration before outcome access. The date and seal gates cannot yet be met. No new preregistration or look was opened and no forward outcomes were read.

## Forward preparation

[capture_dec11.py](capture_dec11.py) used the existing hash-verified frozen predictor and fixed pre-Nov-26 history to create [18 Dec 11 forecasts](forecast_dec11.jsonl), captured 2026-12-04 06:21:24 PT. The earliest listed tip is Dec 11 08:00 PT. Forecast SHA-256: `a69c435e0e13baad08d7a2e06a8c613eba33b9789918b6893923242f0deab962`. The schedule and prior snapshots were hashed before and after capture, and the snapshot was created exclusively without modifying existing forecasts. Prior inputs checked were the manager's original file and R1487–R1490 and R1493–R1495 snapshots. Only schedule identity and timing, not post-cutoff game results or prices, were used.

An independent structural check verified 18 unique model/game IDs, listed Dec 11 Pacific starts strictly after capture, paper flags, complementary win probabilities, absence of obvious outcome fields, and no overlapping model/game IDs in the eight specified prior files. It does not rule out earlier snapshots elsewhere. Future scoring must independently verify first forecasts, actual game time and contract identity, valid independently timed pre-tip Kalshi asks and settlement terms, exclusion of closed or sealed cohorts, all gates and pre-score registration. Forecasts are not graded observations; stale inputs and schedule changes can reduce eligibility. This capture does not schedule itself or collect prices.

## Future ideas

Unregistered and untested ideas requiring an open family and a prospective, permitted design: (1) lineup-news receipt versus ask repricing; (2) neutral-site identity mismatches; (3) observed depth versus fill cost; (4) spread/total dependence versus real combo quotes; (5) aged ratings interacting with roster turnover. None was scored or promoted.

## Scoreboard and next action

New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, fee-adjusted paper ROI and fill-adjusted joint EV are unavailable. No promotion, bet, order, RFQ, protected-file change or protected-process change was made. This is authorized pre-noon forward preparation, not an economic score. The Dec 3 forward looks should be assessed after noon PT against their own gates and seals. No report-only commit or extra preregistration was created.

Free space was 20.32 GiB, below the 25 GiB threshold; this round produced no bulky derived files suitable for compression. Existing files and active logs were left intact.
