# Round 1494 — NCAAB paper forecast custody

## Head-coach review

R1493 captured 54 future game forecasts, but no executable asks, settled comparisons or market edge. R1491–R1492 improved synthetic scoring calculations, which still do not establish live custody, eligible prices or a complete gated scorer. R1462–R1479 repeatedly shifted NBA game-winner windows past the family cap. The drill is to preserve the already planned college test and judge it only when its gates are met.

## Eligibility

The [one authorized R1464 NBA 2026–27 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) is already registered and scored. For 310 games, candidate / Elo / DK-field log loss was 0.62336 / 0.64255 / 0.59929; Holm-adjusted p was 0.142 for both comparisons, and simultaneous game-clustered confidence intervals included zero. DK-field timestamps do not establish pre-tip closing prices. The family is closed; no rerun was performed.

No due, gate-met manager look was identified. The Dec 3 forward looks are sealed until Dec 4 noon PT; the NHL initial assessments are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT. The existing [NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, requires at least 14 Pacific game dates, 200 eligible settled games, release of all applicable seals, verified exclusions and registration before scoring. The gates are not met; no outcomes or interim performance were inspected. No new preregistration or look was registered.

## Forward preparation under the existing plan

[capture_dec10.py](capture_dec10.py) used the existing hash-verified frozen predictor and pre-Nov-26 historical inputs to create [forecast_dec10.jsonl](forecast_dec10.jsonl) exclusively for the Dec 10 PT schedule. It read no prices or subsequent outcomes. Capture was at 2026-12-04 06:17:44 PT: **19 unique scheduled games**, all before their listed starts; the earliest listed start was Dec 10 at 11:00 PT. SHA-256: `aa8392c4b9ab6b306c1dd73907d171da1655c023511921ac1d2620a4b7f87752`.

The manager's original forecast snapshot and R1487–R1490 and R1493 captures were checked for duplicate model/game IDs and input changes during capture. Structural verification passed for uniqueness, slate date, pre-tip timestamps, paper-only flags, complementary win probabilities and absence of obvious outcome fields. Other independent forecast files still need checking before identifying the first forecast for each game. Schedules can change, inputs are stale by design, and these are forecasts, not priced or settled observations. This capture does not arrange daily collection or establish quote timing, mappings, depth, settlement or fill. The existing preregistration governs the one later look; all seals, exclusions and the family cap must be checked and the look registered first.

## Future hypotheses

Untested, unregistered ideas: lineup-news arrival versus college ask repricing; neutral-site event identity mismatches; actual fills versus displayed depth; same-game spread/total dependence versus combo prices; and roster turnover interacting with stale ratings. Each needs an eligible open family and its own prospective plan. None establishes an edge.

## Scoreboard and next action

New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable. No model was promoted. No bets, orders, RFQs, protected-file edits or protected-process changes were made.

Free disk was approximately 9.5 GiB. This round produced no bulky derived files suitable for compression; no files were deleted. After noon PT, assess the Dec 3 forward looks against their individual gates and seals. This is permitted pre-noon preparation, not an economic score. The close-as-many-as-you-open and no-score/no-commit rules mean there is no additional preregistration or report-only commit.
