# Round 1533 — paper forecast preparation and scope correction

## Head-coach review

R1532 correctly protected the NBA family and the forward seals, but another eligibility recap creates no evidence. The next useful work is to score a registered, gate-met cohort against independently timestamped prices, not to repeat a closed sample or loosen the gates.

## Eligibility and result

At approximately 07:33 PT on December 4, the one permitted R1464 NBA game-winner look was already registered and scored. Its family is closed; no NBA replay or new look was run here. The existing [market-look report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) gives n=310, model log loss 0.62336 vs the DK-field 0.59929; candidate minus DK +0.02407, simultaneous game-clustered 95% interval [−0.00491, +0.05440], Holm p=0.142. Those provider-labeled close records were not independently verified as observed before tip.

The planned [college study](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) has no due look: it requires 14 distinct Pacific game dates, 200 eligible settled games, applicable seals released, verified exclusions and advance registration of the scored look. Related family exposure is unresolved. The existing 21 Dec 4 forecasts already cover the 21 currently listed future games; that comparison read schedule and forecast inputs only, not outcomes.

## Scope correction — do not score the Dec 5 file

I generated [121 Dec 5 forecast records](presafe_dec05_forecasts.jsonl) with the existing frozen predictor at 2026-12-04 15:33:50 UTC, before all their listed starts. SHA-256: `224248d6860dade9fe562354767d5c6fe03f718e1628f677284b10855b0bce4e`. They contain no market prices or outcomes. They were generated before recognizing that the current pre-noon fallback only permits NCAAB forward-test preparation on already-settled or due-and-unsealed samples. The planned multi-day study is not yet due. This preparation was outside that restriction. **Retain the file for audit only; do not use these records as eligible study forecasts or score them without separate authorization.** The original frozen forecast list and preregistration were not altered. No new preregistration or look was opened, and no result was computed.

The fwd_dec3 looks remain sealed until noon PT and must meet their other gates before scoring. No further NBA game-winner look is authorized. Five future ideas, unregistered and untested, are independently timestamped lineup-news repricing, neutral-site mapping, roster-change forecast age, executable quote depth, and spread/total dependence in combo prices. They do not waive the family cap or seal rules.

No newly scored games, Kalshi-ask comparisons, legs, 750x+ paper tickets or hits. New log loss, Brier, calibration, ROI and Holm-adjusted inference are unavailable. No promotion, bet, order, RFQ, sealed outcome read, or live process change. This correction does not constitute a scored round; no report-only commit was made.

Available disk was about 21 GiB. This round made no bulky derived artifact eligible for compression; no files were deleted.
