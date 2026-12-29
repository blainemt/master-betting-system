# Round 148 — dated coaching evidence for college basketball

## Head-coach review

Round 147 produced exploratory improvements against an intentionally simple baseline but had no coaching data, price or authenticated source timestamps. Repeatedly testing manufactured outcomes cannot establish a coaching effect. This round adds a small sourced evidence set and guards its information boundaries; it does not claim an empirical coefficient or complete the NCAAB walk-forward.

## What changed

Three historical source assertions from two official athletics announcements are recorded in [coach_evidence.json](coach_evidence.json): North Carolina identified Hubert Davis as its new coach on April 5, 2021; Duke identified Mike Krzyzewski as its current coach and Jon Scheyer as his successor beginning with the 2022–23 season on June 2, 2021. Sources: [North Carolina Athletics](https://goheels.com/news/2021/4/5/hubert-davis-named-head-mens-basketball-coach) and [Duke Athletics](https://goduke.com/news/2021/6/2/mens-basketball-krzyzewski-announces-2021-22-as-final-season-scheyer-named-next-head-coach). Their own published date and wording are evidence; the historical page contents, receipt times and uninterrupted employment are not independently authenticated. The successor's announcement is **not** his effective start.

[coach_evidence.py](coach_evidence.py) selects article evidence after a conservative date-only cutoff, labels historical verification false, and retains appointment descriptions as article-relative statements even years later. It never converts a future appointment into an active coach, asserts current coverage or derives tenure. The cutoff is an explicit assumption for these US Eastern sources, not a reconstructed receipt timestamp. Strict validation rejects duplicate IDs, naive decision times, missing fields, noncanonical dates, unsupported appointment types, claimed effective starts and verified-receipt claims. The small, manually transcribed data set is a source seed, not a league-wide archive.

## Verification and limitations

The [protocol](PREREG.md) and coach drill were committed as `14e3d8ef5` before testing. Four [tests](test_coach_evidence.py) passed: availability boundary, future-versus-current designation, a later valid article's exclusion from earlier selections, and malformed-input rejection. No sports outcomes were used. No scored exploratory look was opened, and no coefficient, game-clustered confidence interval, Holm-adjusted score, ask-based ROI, ticket or promotion resulted.

The missing substantive work is an eligible, unclosed NCAAB sample and a sufficiently complete, independently timestamped, versioned coaching history, followed by the requested four-family walk-forward. A source article retrieved years later cannot itself prove what a model actually received before tip, and a past current-coach statement cannot establish later continuity. Any scored look also needs prior registration in the shared `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl`, which the round-specific permitted write paths exclude. The other numbered queue items were previously reported in lane round 89; the current as-of fit and fwd_dec3 look remain closed by the December 9 instruction. This round did not access their outcomes, any sealed cohort, live database, protected process, placement code or real-bet files.
