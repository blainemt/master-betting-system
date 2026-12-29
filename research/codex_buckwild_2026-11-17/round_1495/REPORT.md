# Round 1495 — NCAAB forward forecast capture, paper only

## Head-coach review

R1494 preserved 19 pregame forecasts but obtained no priced, settled comparison. R1491–R1492 improved synthetic arithmetic without establishing the complete custody and eligibility needed for a real score. R1462–R1479 hopped historical NBA game-winner windows in violation of the family-wide limit. Forecast volume is not proof of an edge: the drill is to preserve genuine forward predictions and later compare them with valid recorded Kalshi asks, without breaking a seal.

## Eligibility

The manager already registered and scored the one authorized R1464 NBA 2026–27 look. Across 310 games candidate / Elo / de-vigged DK-field log loss was 0.62336 / 0.64255 / 0.59929; Holm-adjusted p was 0.1418 for each comparison and both simultaneous game-clustered intervals included zero. The recorded DK-field timestamps do not establish pre-tip closing prices. The NBA game-winner family is closed. See the [manager report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md); this round did not rerun it.

At capture time no due, gate-met manager look was identified. The Dec 3 forward looks are sealed until noon PT; the NHL planned looks are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. The existing [NCAAB preregistration](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), sample `CBB-CM-2026-12-04-PRESAFE`, requires at least 14 distinct Pacific game dates, 200 eligible settled games, release of all applicable seals, verified overlap exclusions and look registration before outcome access. These gates are not met. No sealed or interim outcomes were accessed. No new preregistration or look was opened.

## Forward capture under the existing plan

[capture_dec12.py](capture_dec12.py) ran the existing hash-verified frozen predictor on the Dec 12 PT schedule using the pre-Nov-26 historical input snapshot. It reads schedule identity and timing fields, no prices, and no subsequent outcomes. It saved [101 unique scheduled-game forecasts](forecast_dec12.jsonl) at 2026-12-04 06:19:35 PT; earliest listed tip is Dec 12 at 09:00 PT. Output SHA-256: `b83fd2cdff740d4988e433c9c3ef230cc35b44d5e269ad115cdb030e269719b9`. It checked the manager's initial snapshot and R1487–R1490, R1493 and R1494 capture files for duplicate model/game identities, verified their hashes and the schedule hash did not change during capture, and refused to overwrite its output. Other independently produced forecasts still need checking when determining the first forecast for each game.

A separate structural check confirmed unique model/game IDs, the requested date, pre-tip timestamps, paper-only flags, complementary winner probabilities and absence of obvious outcome fields. The capture is a snapshot of the current schedule and can become stale; model inputs are deliberately stale. It does not authenticate actual tip times, independent pre-tip asks, event/contract mapping, settlement terms, liquidity, fills or overlap exclusion. All must be established separately before the single registered score, and ambiguous or sealed overlaps must be excluded as the existing plan requires.

## Future hypotheses

Unregistered ideas needing an eligible open family and a prospective design: (1) lineup-news receipt versus ask repricing; (2) neutral-site mapping errors; (3) displayed depth versus actual fill cost; (4) spread-total dependence versus real combo quotes; (5) roster turnover interacting with stale ratings. None was tested or found profitable in this round.

## Scoreboard and next action

Newly scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market log loss, calibration, Holm-adjusted inference, paper ROI and fill-adjusted joint EV are unavailable; no promotion. Break-even joint probability is 0.1333% at 750x and 0.1000% at 1000x; no validated ticket joint was produced. No bet, order, RFQ, protected-file edit or protected-process change was made.

Free space was below 25 GiB at the initial check; this round created no bulky derived files suitable for compression and no files were deleted. At or after noon PT, assess the Dec 3 forward looks against their individual gates and applicable seals. This is expressly permitted pre-noon preparation, not an economic score. The close-as-many-as-you-open and no-score/no-commit rules prevent an additional preregistration or a report-only commit.
