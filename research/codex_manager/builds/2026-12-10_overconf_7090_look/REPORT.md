# 70–90% player-line overconfidence: forward look status

**Status: NEEDS_FORWARD_DATA; no look was scored.** This paper-only review used the captures and settlement states available through December 10, 2026, 9:25 p.m. PT. It produced counts only and did not calculate or disclose prospective outcome rates.

## Registered look

The frozen registration is `player_overconf_fwd_20261204_v1`, family `player_prop|leg|recal_70_90`, look 1 of a one-look sample, status `PLANNED`. It was registered at 9:28 a.m. PT on December 4; the frozen `PREREG_NOTE.md` SHA-256 is `f4044eb292fdbbc5c51693594075ea460b3813243048d21b7b728dc327558b06`. Its prospective cohort begins December 4, 2026, PT. The preregistration says to wait for all three conditions:

- At least 30 distinct captured sport slates.
- At least 500 settled binary sides with raw p in `[0.70, 0.90)`, including at least 80 in `[0.80, 0.90)`.
- Every eligible game settled or classified as excluded.

The applicable earlier player-prop tail closure is for the separate p>0.90 sample. This new cohort starts December 4 and its registration is still planned; the preregistration explicitly bars reusing sealed earlier outputs. No earlier sealed outcomes were used here. The Grok rounds index has no duplicate round for this registered cohort.

## Gate counts

There are 3,787 captured sides in `[0.70, 0.90)`. At the cutoff, 3,323 of those were settled binary sides with a valid `p_recal`; 415 were pending and 49 were classified `void_unclassified`. There were 1,823 settled binary sides in `[0.80, 0.90)`.

The 3,323 and 1,823 settled-side thresholds are met. Coverage is only 14 sport-date slates over seven PT dates, below the 30-slate threshold. There are 81 captured games; all captures are graded or classified for 76, while five games have outstanding captures. The complete-settlement condition therefore also fails. The exact counts and projection are in `NEEDS_FORWARD_DATA.md`.

The gate fails, so I did not register a scored look or open performance results. There are no reliability estimates, market/side outcome summaries, raw-versus-corrected scores, confidence intervals, Holm adjustments, or PASS/FAIL result for the research hypothesis.

## Preregistered comparison and seal

The registered primary comparison is paired per-leg corrected-minus-raw log loss and Brier averages on the same valid binary rows whose raw p is `[0.70, 0.90)`, with paired 95% intervals from 10,000 slate-cluster bootstrap resamples and a fixed seed. The note does not give a numeric seed. Its secondary analyses are 5-point-bin ECE; reliability bins with counts, mean p, hits and Wilson intervals; retained and newly qualifying counts at p≥0.80; results for raw `[0.80, 0.90)`; and descriptive splits by sport, market, side, observed pregame main-line distance and season phase. It requires disclosure of missing main lines, small cells and multiple comparisons. Promotion requires both primary intervals below zero, adequate pregame and settlement coverage, and a separate review of calibrated ≥0.80 hit rates and drift.

The conditional request for reliability by market/side against ask, game-clustered intervals and Holm was not run because the registered gate failed. That ask comparison is not part of the frozen primary comparison, and the frozen capture rows contain no exact per-side ask field. Do not reconstruct asks from later prices for this cohort.

## Exposed candidate

`CANDIDATE_70_90.json` freezes a separate global linear shrinkage candidate fitted only on the pre-December 4 historical training snapshot (2,274 eligible binary rows, SHA-256 recorded in the artifact). Within `[0.70, 0.90)`, it applies `p_candidate = 0.5 + h × (p_raw − 0.5)`; outside that band it leaves p unchanged. The fitted `h` is 0.741171263643, with the fit constrained to `[0, 1]` and chosen by pooled historical binary log loss. `fit_candidate.py` reproduces the fit and verifies the frozen input hash.

This candidate is labeled exposed because its fit used historical outcomes already available before December 4. It is separate from the registered `recal.py` forward predictions and is only frozen for a later prospective test; it is not a new scored look or a live-model change.
