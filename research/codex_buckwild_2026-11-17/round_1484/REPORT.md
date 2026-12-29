# Round 1484 — NCAAB forward scoring preparation (paper only)

## Head-coach review
R1483 identified the right failure mode: first-forecast/last-quote custody has to precede scoring. Its selector, however, was not connected to the sample gate or the scoring arithmetic. An analyst could call those pieces out of order. The preceding R1462–R1479 NBA replay sequence also exceeded the family-wide look cap by moving the date window; it supplied no new defensible Kalshi edge. Stop reopening closed families and stop mistaking plumbing or retrospective prices for proof of profit.

## Eligibility and chosen work
The manager's [sole R1464 2026–27 look](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) was already registered and scored; it is not rerun here and the NBA game-winner family is closed. Its 310-game model / Elo / de-vigged DK-field log loss was 0.62336 / 0.64255 / 0.59929; Holm-adjusted p = 0.142 for each paired comparison and both simultaneous 95% game-cluster intervals include zero. The DK-field observation timestamps do not prove pre-tip closing prices. No promotion.

No due, gate-met manager look was identified. The Dec 2 college freeze was already reconciled in model_continuous R441. The existing [college forward plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md), `CBB-CM-2026-12-04-PRESAFE`, starts Dec 4 and requires at least 14 Pacific game dates and 200 eligible settled games, all relevant seals released and overlaps excluded, and a look registered before outcome access. These gates cannot yet be met. The Dec 3 forward looks are not eligible before noon PT. No sealed cohort, outcomes, or frozen data were opened.

The latest pre-noon instruction authorizes NCAAB forward-test preparation. Accordingly, this is preparation for the existing plan, not a new model test or preregistration. Close-as-many-as-you-open and the no-score/no-commit rule prohibit opening another preregistration or making a report-only commit here.

## Preparation and limits
[forward_adapter.py](forward_adapter.py) composes the existing R1482 metadata gate, R1483 first-forecast / last-valid-quote custody functions and R1481 scoring math. It runs the gate before calling supplied data providers, computes one pre-outcome side per game and family using the fixed edge/ticker/side order, and only then requests settlement for those selected pairs. Missing or void selected settlements stop the adapter for independent adjudication; it does not silently choose a replacement after seeing outcomes. It has no database, file-data, network, order or ledger writer, and no actual data providers.

This is **not a complete authorized scorer**: the gate accepts caller attestations and cannot establish their truth, authenticate timestamps, verify all seals and overlap exclusions, ensure the candidate's frozen code and the predictor are correct, or establish that displayed prices filled. A future operator must independently verify those conditions, enforce the sample gates and ledger registration before outcome access, reconcile missing/void settlements against the preregistration, provide auditable providers, and validate the integration before scoring. The adapter does not collect exclusion reasons or produce a complete cohort manifest. The selection step and caller's predictor must themselves remain outcome-blind. A passed synthetic test is not evidence of an edge.

Three [synthetic tests](test_forward_adapter.py) passed: failed gate prevents provider access; selection uses the last eligible quote before settlement is requested; outcome-bearing forecast input is rejected. The 14 prior synthetic component tests in R1480–R1483 also passed. No real cohort was scored.

## Ideas for independently eligible future data
Possible research directions, none registered or tested here: timestamp-verified stale NCAAB asks after line movement; neutral-site identity errors; quote depth and display-to-fill haircut; lineup-news repricing lag; and spread-total dependence in same-game combinations. Each needs its own genuinely prospective, permitted family, executable prices, preregistration, family-cap check and released outcomes. The existing forward plan remains the priority.

## Scoreboard and next step
This round: **0** newly scored games, Kalshi-ask comparisons, forward legs, 750x+ paper tickets or paper hits. New model/market loss, calibration, Holm-adjusted p values, paper ROI and actual-fill joint EV are unavailable. No promotion. No bet, order, RFQ, frozen-list change, production-process change or live database write. Available disk was about 9.7 GiB; this round created no bulky derived files eligible for compression and did not delete or alter others' files.

At or after Dec 4 noon PT, assess the fwd_dec3 looks under their individual gates and seals before registration and scoring. This preparation has no score, so no new preregistration or commit is made.
