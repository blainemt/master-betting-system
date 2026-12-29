# Round 1490 — NCAAB forward forecast preparation, paper only

## Head-coach review
R1489 captured 20 forecasts for Dec 7, but forecasts are not wins, not executable prices, and not a market comparison. The string of NCAAB preparation rounds has produced no new economic score. Earlier, R1462–R1479 repeatedly changed NBA game-winner windows and violated the family-wide look cap; that is not a path to an edge. The next useful drill is to preserve a truly prospective sample while enforcing the existing look and seal gates.

## Eligibility
The manager's [one authorized R1464 2026–27 NBA look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already registered and scored. Its 310-game candidate / Elo / de-vigged DK-field log losses were 0.62336 / 0.64255 / 0.59929. Holm-adjusted p was 0.142 for each of the two comparisons, and simultaneous game-clustered intervals included zero. The DK-field price timestamps do not prove pre-tip closes. That NBA game-winner family is closed; this round did not rerun it.

No due and gate-met manager look was identified. The Dec 2 college freeze was reconciled in model_continuous R441. The NHL initial look is no earlier than Dec 5 07:45 PT, and NHL v2 no earlier than Dec 6 noon PT. The fwd_dec3 looks are not eligible before Dec 4 noon PT. The [existing NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, begins Dec 4 and requires at least 14 PT game dates, 200 eligible settled games, all applicable seals lifted, exclusions verified, and pre-score registration. Its gates are not met. No outcomes or sealed cohort material were accessed.

## Forward preparation under the existing plan
[capture_dec08.py](capture_dec08.py) used the existing hash-verified frozen predictor and historical inputs for the Dec 8 PT schedule. It read no market prices or subsequent results and created [forecast_dec08.jsonl](forecast_dec08.jsonl) exclusively. It checked the manager's original snapshot and R1487–R1489 forecast files for duplicate model/game IDs and changes during capture, without changing them. Additional independent forecast files must also be checked to establish the first forecast per game.

The capture at 2026-12-04 06:07:51 PT contains **56 unique scheduled-game forecasts**, all before the listed starts; earliest scheduled start is Dec 8 15:00 PT. SHA-256: `e57bba6be3d48f1885be0539261fd9f3b870d7b0cf1c9c3c492ed644019bd43f`. A structural verification checked distinct IDs, date, paper-only flag, pre-tip timestamps, complementary home/away probabilities, and absence of obvious outcome fields. These are scheduled forecasts, not settled games or eligible priced observations. Schedule changes, later first-forecast discovery, overlapping seals, stale inputs, unavailable quote timestamps, contract mapping, depth, and settlement can reduce or exclude the sample. This one-time capture does not arrange later daily forecasts or collect prices.

The manager's existing preregistration remains the sole plan. No new hypothesis or scoring look was registered, no outcomes scored, and no model promoted. The scorer must separately verify schedule/identity and first forecast, valid independently recorded pre-tip Kalshi asks, settlement rules, all sample and seal gates, closed-cohort exclusions and the family cap; it must register before accessing results.

## Candidate ideas for independently eligible future work
Untested and unregistered: (1) lineup-news arrival versus NCAAB ask repricing; (2) neutral-site team-identity errors; (3) observed fill cost versus displayed depth; (4) same-game spread/total dependence versus combo prices; (5) aged-rating sensitivity to roster changes. None is evidence of an edge or authorization to open another cohort.

## Scoreboard and next action
New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market losses, calibration, Holm-adjusted p, paper ROI and fill-adjusted joint EV are unavailable. No bet, order, RFQ, replay, frozen-list edit, live database write or process change was made. Available disk was about 10 GiB; this round made no bulky derived file suitable for compression, and no files were deleted.

At or after noon PT, assess fwd_dec3 against its own gates and seals. This is permitted pre-noon NCAAB preparation, not an economic score: the close-as-many-as-you-open and no-score/no-commit rules mean no new preregistration or report-only commit is made.
