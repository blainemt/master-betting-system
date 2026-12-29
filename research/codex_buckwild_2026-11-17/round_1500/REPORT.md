# Round 1500 — NCAAB forward quote chronology preparation

## Head-coach review

R1499 prepared settlement exclusion accounting but did not establish a real priced edge. R1492's selector requires both the forecast and quote to precede tip, but does not check their order: it can associate a price observed before the forecast existed with that forecast. Calling such a quote an executable opportunity would be unsupported. A pregame timestamp alone is not proof that the price persisted, that the contract was mapped correctly, or that any size could fill. R1462–R1479 also breached the family-wide look cap by shifting NBA game-winner windows; the single subsequent authorized market look is complete and that family is closed.

## Eligibility

The manager's [one R1464 2026–27 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already registered and scored. On 310 games the candidate, Elo, and DK-field log losses were 0.62336, 0.64255 and 0.59929. The two paired Holm-adjusted p values were 0.142; both simultaneous game-clustered confidence intervals include zero. The DK-field observations have not been proved to be pre-tip closing prices. The pass bar failed. No replay, new window or variant is authorized.

At approximately 06:30 PT December 4, the manager's pending NHL looks have not reached their December 5 and 6 scheduled gates, and the fwd_dec3 looks must wait until noon PT. The [existing NCAAB forward plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, starts December 4 and requires at least 14 Pacific game dates and 200 eligible settled games, release of all applicable seals, verified overlap exclusions and registration before scoring. These gates cannot yet all be satisfied. No forward outcomes, protected cohort contents or interim performance were accessed; no new look or preregistration was opened.

## Preparation

[quote_chronology.py](quote_chronology.py) is an in-memory annotation helper for eventual forward-test preparation. It distinguishes a quote before a forecast, a timestamp tie with unknown ordering, and a quote after a forecast, while separately flagging whether each precedes scheduled tip. Three synthetic tests pass, including timezone equivalence, the strict tip boundary and rejection of naive timestamps. The helper reads no files or databases and chooses no contracts or exclusions.

The frozen plan does not explicitly state that the quote must be observed after the forecast. This helper therefore **does not amend the preregistration, alter the selected cohort, or automatically exclude any row**. Before the one authorized look, independently review how to report or adjudicate any such pairs under the frozen plan, without using their outcomes to make that decision. Even `forecast_before_quote` proves neither authentic receipt order nor a live fill: source clock precision, timestamps, actual start, quote persistence and size need independent evidence. The helper is not connected to the existing scorer and cannot verify gates, seals, contract mappings, provenance, settlement, look registration or family capacity.

Validation: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_1500 -p 'test_quote_chronology.py' -v` — 3 passed. No real observations were tested.

## Future ideas, not preregistered or tested

1. Measure receipt-timed college lineup news against subsequent actual ask changes.
2. Check neutral-site event mapping against documented settlement terms.
3. Compare displayed depth with independently observed fill cost, where available.
4. Compare same-game spread/total dependence with independently captured combo prices.
5. Examine roster turnover and forecast age on a fresh, prospective college cohort.

Each needs an open family, prospective eligibility and its own permitted registration; none justifies opening a closed or sealed sample. The existing forward plan remains the priority.

## Scoreboard and next action

New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New model-versus-market loss, calibration, Holm-adjusted inference, paper ROI and actual-fill joint EV are unavailable. No promotion. After noon PT assess fwd_dec3 only under its individual gates and seals. This is explicitly permitted pre-noon NCAAB preparation, not a scored economic result; close-as-many-as-you-open and the no-score/no-commit rule prohibit a new preregistration or report-only commit.

Free disk was 24.12 GiB. This round created no bulky derived file to compress; the active loop log and others' files were left alone. No files were deleted. No bet, order, RFQ, protected-process change or frozen-file edit was made.
