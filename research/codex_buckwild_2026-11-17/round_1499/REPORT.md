# Round 1499 — NCAAB forward settlement preparation, paper only

## Head-coach review

R1498 saved 15 future forecasts, but they contain no independently timed Kalshi asks or settled evidence. Capturing more distant schedules does not demonstrate an edge. R1484/R1492's experimental adapter also stops on a void or missing grade and does not count exclusions. R1462–R1479 exceeded the NBA game-winner family cap by changing windows; no further look is allowed. The next useful drill is to preserve exclusion evidence for a future eligible college look without opening its outcomes.

## Eligibility

The one authorized [R1464 2026–27 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) has already been registered and scored; the NBA family is closed. For 310 games, candidate / Elo / DK-field log loss was 0.62336 / 0.64255 / 0.59929; both paired Holm-adjusted p values were 0.142, and both simultaneous game-clustered intervals included zero. The recorded DK-field timestamps do not establish pre-tip closes. No promotion.

At approximately 06:30 PT Dec 4, no due and gate-met manager look was identified. The [existing NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, requires at least 14 distinct Pacific game dates, 200 eligible settled games, all relevant seals released, verified exclusion of overlapping closed or sealed observations, and registration before outcome access. These conditions cannot yet be met. The fwd_dec3 looks remain unavailable until noon PT; the NHL initial assessments have later scheduled gates. No outcomes, protected test sets or sealed cohorts were opened, and no new look or preregistration was registered.

## Preparation

[settlement_accounting.py](settlement_accounting.py) is a small, in-memory helper for a future authorized NCAAB assessment. It records terminal binary, void and push classifications against already-selected contracts, retains exclusion evidence and counts, complements NO outcomes, and stops on missing, duplicate, contradictory, nonterminal or unrecognized records. It never chooses a replacement after seeing a result. Two synthetic tests passed: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_1499 -p 'test_settlement_accounting.py' -v`.

This helper is **not a complete scorer or a registration, provenance, seal or eligibility check**. It accepts a supplied evidence reference without authenticating it. In particular, the preregistration calls for terminal yes/no eligibility and void/push exclusions; independently review the timing of selection versus those exclusions and adjudicate under the frozen plan before integrating it with R1492. It does not solve missing source quotes, quote depth, actual fillability, mapping, exclusion before selection, or the 14-date and 200-game gates. No real data were used to test it.

## Candidate ideas for future independent cohorts

Unregistered and untested: (1) receipt-timed lineup news and subsequent ask changes; (2) neutral-site mapping discrepancies; (3) depth versus actual fill cost; (4) same-game spread/total dependence versus combo quotes; (5) roster turnover interacting with aged ratings. Each requires an open family, prospective prices, its own permitted preregistration, and released outcomes.

## Scoreboard and next action

Newly scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / paper hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable. No promotion. After noon PT, check the fwd_dec3 looks under their individual gates and seals before registration and scoring. This is pre-noon preparation, not a scored economic test; no new preregistration or report-only commit was made under the close-as-many-as-you-open and no-score/no-commit rules.

Free disk was approximately 9.4 GiB. This round made no bulky derived file eligible for compression; its active loop log and other people's files were left alone. No files were deleted. No bet, order, RFQ, live database write or protected-process change was made.
