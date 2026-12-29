# Round 1567 — scope correction; no eligible score

## Head-coach review

R1566 has a prompt and log but no report, so it provides no documented economic result. R1565 protected the seals and made no new score. This round made a further mistake: it prepared a scorer for the manager's NCAAB study even though that cohort is neither settled nor due-and-unsealed. The pre-noon fallback expressly limits NCAAB preparation to already-settled or due-and-unsealed samples. Recognizing that restriction after coding does not make the work eligible.

## Corrective action and gates

The attempted [scorer](score_forward.py) has been disabled at its entry point, and its [instructions](FORWARD_SCORER.md) are marked out of scope. Do not run it without a later applicable authorization. The code is retained because deletion is prohibited. No actual scoring input, frozen or held-out outcomes, new look, new preregistration, or ledger entry was created. Synthetic unit tests checked parts of the code but are not a research result or a basis for using it.

The centrally planned NCAAB study cannot yet meet its 14-date gate and remains subject to applicable seals and overlap exclusions. The separate NCAAB Elo/margin/rest family has two counted looks; its Dec 4–5 freeze is not yet a completed, due-and-unsealed cohort. The fwd_dec3 looks remain sealed until noon PT and retain their other conditions after release. No independently eligible due look was established in the checked manager plans.

The authorized NBA R1464 2026–27 comparison was already registered and scored: candidate log loss 0.62336 versus provider-labeled de-vigged DK 0.59929, difference +0.02407, game-cluster simultaneous 95% interval [−0.00491, +0.05440], Holm p=0.142. The preregistered market pass failed. Provider fetch timestamps do not establish pre-tip closing prices. The family is closed; this round did not rerun it. [Manager report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md).

## Verification and scoreboard

Six synthetic-only unit tests passed for portions of the attempted code, covering guards, timing validation, side selection and tie-breaks, fee rounding, Holm adjustment, degenerate date clusters, and game-cluster intervals. The production entry point is now disabled. No production scoring data were used.

This round: **0** newly scored games or legs, **0** new priced paper tickets at 750x+, and **0** observed paper hits. New model-versus-ask scores, calibration, ROI, Holm-adjusted inference and fill-adjusted joint EV are unavailable. No promotion. The shared scoreboard has extensive pre-existing uncommitted changes; its round entry and correction were appended without staging those other changes.

Disk free was below 25 GB. This round created no bulky derived file eligible for compression; no raw data or other people's files were removed. Paper only: no bets, orders, RFQs, live database writes, or protected-process changes.
