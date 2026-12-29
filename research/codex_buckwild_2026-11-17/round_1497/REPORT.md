# Round 1497 — NCAAB forward capture, paper only

## Head-coach review

R1496 preserved 18 future college forecasts, but it did not establish any market edge. Repeating distant forecast captures does not solve the larger problem: the one-look test still needs genuinely timestamped asks, reliable mappings and enough settled dates. R1462–R1479 also violated the family-wide look cap by moving NBA game-winner windows; the manager's one remaining market look is now finished, and that family is closed.

## Eligibility

The manager registered and scored the sole authorized R1464 2026–27 look before this round. In 310 games the candidate, Elo and de-vigged DK-field log losses were 0.62336, 0.64255 and 0.59929, respectively. Both game-clustered simultaneous intervals included zero and Holm-adjusted p was 0.142 for each comparison. The DK-field timestamps do not establish pre-tip closes. The candidate failed its pass bar; no further NBA game-winner replay, window or variant is permitted. See the [manager's scored report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md).

At 06:22 PT no due, gate-met manager look was identified. The Dec 3 forward looks cannot be considered until noon PT; NHL initial looks are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. The [existing NCAAB study](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, requires at least 14 distinct PT dates, 200 eligible settled games, released applicable seals, verified overlap exclusions and registration before outcome access. Its date gates cannot yet be met. No look was registered or scored, and no sealed or interim outcomes were inspected.

## Forward capture

[capture_dec13.py](capture_dec13.py) used the existing hash-verified frozen predictor and pre-Nov-26 historical input to write [37 Dec 13 scheduled-game forecasts](forecast_dec13.jsonl) exclusively at 2026-12-04 06:23:27 PT. Earliest listed tip is Dec 13 09:00 PT. Output SHA-256: `e574c01e604e54069f7140286fe35038e8566a99711a6d9219f6edc3e8d7d8aa`. It read schedule identity and timing, not subsequent results or prices; it checked input hashes and excluded IDs present in the manager's original file and R1487–R1490 and R1493–R1496 snapshots. Other independent forecast files must still be checked when determining each first forecast.

A separate structural check verified 37 unique model/game IDs, listed date and pre-tip timestamps, paper flags, complementary winner probabilities and absence of obvious outcome fields. Schedule changes, deliberate input staleness, absent independent pre-tip asks, contract mapping, settlement terms, depth and fillability remain unresolved. These are scheduled forecasts, not scored observations. The existing one-look plan and all seals govern any later evaluation; the capture does not schedule future updates or collect prices.

## Unregistered ideas

Five ideas for future, independently eligible research are lineup-news receipt versus college ask repricing; neutral-site mapping discrepancies; displayed depth versus observed fill cost; spread/total dependence versus actual combo quotes; and roster turnover interacting with aging ratings. None was tested or preregistered in this round; each needs an open family, prospective data and its own appropriate gates.

## Scoreboard and next action

New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and fill-adjusted joint EV are unavailable. No promotion. After noon PT, assess the Dec 3 forward looks against their individual gates and seals. No new preregistration or report-only commit was created under the applicable close-as-many-as-you-open and no-score rules.

Free disk was below 25 GiB. This round created no bulky derived files to compress; no files were deleted. No bet, order, RFQ or protected-process change was made.
