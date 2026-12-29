# Round 1482 — NCAAB forward-test gate preparation

## Head-coach review
R1481 supplied scoring arithmetic but left the scorer responsible for every access gate. A mathematically correct result from a sealed, incomplete or unregistered cohort would still be invalid. The next drill is a fail-closed metadata checklist, with independent verification before any outcome reader is run. Repeated exposed replays and date-window hopping have produced no defensible market edge; they are not a substitute for forward evidence.

## Eligibility and decision
The manager's sole authorized R1464 NBA game-winner look was already registered and scored; its family is closed. The Dec 2 college freeze was fully reconciled in [model_continuous round 441](../../model_continuous/round_441/REPORT.md); it is not a new eligible look. The Dec 3 forward looks cannot be scored before noon PT. The planned college cohort `CBB-CM-2026-12-04-PRESAFE` begins Dec 4 and requires at least 14 distinct PT game dates and 200 eligible settled games, all applicable seals released, verified exclusion of closed and sealed overlaps, and a look registered before outcome access. These conditions are not met today. No cohort outcomes were read, no look or new preregistration was opened, and no candidate was scored. Other listed manager plans likewise have unmet sample or time gates; NHL v1's earliest planned assessment is Dec 5 at 07:45 PT.

## Preparation
[ncaab_gate.py](ncaab_gate.py) adds a small, offline, outcome-free checklist for the existing [NCAAB preregistration](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md). It checks exact sample and plan hash, minimum counts, explicit all-classified and overlap-exclusion attestations, hashes and references for evidence, every applicable seal's release, the Dec 11 noon PT earliest r223 boundary, and registration of look 1 after verification and before scoring. It rejects extra fields, including outcome-bearing records. It does not open files, inspect a cohort, register a look, or score a game. It cannot authenticate the caller's attestations or integrate itself into the future scorer: independent verification and a caller that enforces this gate before outcome access remain essential. The earliest boundary does not imply other seals are released then.

Three [synthetic-only tests](test_ncaab_gate.py) pass, including inadequate counts, unreleased seals, early or wrong registration, missing evidence, and an outcome field. Command: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_1482 -p 'test_ncaab_gate.py' -v`.

## Scoreboard
This round: **0** newly scored games or Kalshi-ask comparisons, **0** new forward legs, **0** 750x+ paper tickets and **0** realized paper hits. Model-versus-ask scores, calibration, Holm-adjusted p values, paper ROI and actual-fill joint EV are not newly available. No promotion. No bets, orders, RFQs, live database writes, frozen-list changes or protected-process changes were made. Free disk was approximately 22 GiB at the first check; this round produced no bulky derived files eligible to compress. No raw or other people's files were removed.

After noon PT, check the scheduled fwd_dec3 looks only once their own gates and seals permit. This preparation is not a scored round; the no-score/no-commit rule applies, so no commit or new preregistration was made.
