# CBB game-market calibration — 2026-12-02

**EXPOSED historical validation.** 0 of 18 segments meet the research candidate gate; none is eligible for the betting pool. Confidence in a deployable edge: low. The 2025–26 season was previously reported and is not an untouched holdout.

The permitted forecast files contain no 2023–24 observations: fitting used 2024–25 only. Historical model predictions and sportsbook provider-labeled de-vigged closes are reconstructed; close is only a proxy for a Kalshi ask, with no proof of executable timing, size, or actual Kalshi prices. Only main lines are evaluated, not alternate lines. YES means home/over and NO away/under by analytical convention; this is not verified ticker orientation. Spread/total push games are excluded and probabilities/returns are conditional on no push.

Deltas are calibrated minus close; negative favors the selected model. CIs resample whole games (2,000 draws). Gap is hit rate minus mean calibrated probability. ROI buys every segment row at proxy close + 1 cent, with 0.07 × price × (1 − price) fee, divided by price plus fee; it is not a realized Kalshi return. Holm covers all 18 segments.

| Market | Side | Raw-p bucket | Games | Method | Brier Δ (95% CI) | Log-loss Δ (95% CI) | Gap | ROI | Holm p | Verdict |
|---|---|---|---:|---|---|---|---:|---:|---:|---|
| moneyline | YES | 50-70 | 1312 | bucket_shrink | +0.0005 [-0.0003, +0.0012] | +0.0014 [-0.0006, +0.0033] | -0.0077 | -0.0502 | 1.000 | NOT_CANDIDATE |
| moneyline | YES | 70-90 | 1780 | bucket_shrink | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.0039 | -0.0230 | 1.000 | NOT_CANDIDATE |
| moneyline | YES | 90-95 | 478 | bucket_shrink | +0.0006 [-0.0010, +0.0022] | +0.0024 [-0.0028, +0.0075] | -0.0010 | -0.0031 | 1.000 | NOT_CANDIDATE |
| moneyline | NO | 50-70 | 915 | blend | +0.0003 [-0.0001, +0.0007] | +0.0007 [-0.0002, +0.0016] | -0.0126 | -0.0624 | 1.000 | NOT_CANDIDATE |
| moneyline | NO | 70-90 | 501 | bucket_shrink | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.0258 | +0.0037 | 1.000 | NOT_CANDIDATE |
| moneyline | NO | 90-95 | 74 | blend | +0.0002 [-0.0009, +0.0013] | +0.0008 [-0.0028, +0.0046] | -0.0078 | -0.0239 | 1.000 | NEEDS_FORWARD_DATA |
| spread | YES | 50-70 | 2920 | bucket_shrink | +0.0001 [-0.0000, +0.0002] | +0.0002 [-0.0001, +0.0005] | -0.0161 | -0.0768 | 1.000 | NOT_CANDIDATE |
| spread | YES | 70-90 | 596 | bucket_shrink | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | -0.0317 | -0.1119 | 1.000 | NOT_CANDIDATE |
| spread | YES | 90-95 | 3 | — | — — | — — | — | — | 1.000 | NEEDS_FORWARD_DATA |
| spread | NO | 50-70 | 1932 | platt | -0.0000 [-0.0006, +0.0005] | -0.0001 [-0.0011, +0.0009] | -0.0003 | -0.0527 | 1.000 | NOT_CANDIDATE |
| spread | NO | 70-90 | 257 | bucket_shrink | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | -0.0135 | -0.0777 | 1.000 | NOT_CANDIDATE |
| spread | NO | 90-95 | 6 | bucket_shrink | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | -0.3333 | -0.6840 | 1.000 | NEEDS_FORWARD_DATA |
| total | YES | 50-70 | 3542 | blend | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | -0.0079 | -0.0671 | 1.000 | NOT_CANDIDATE |
| total | YES | 70-90 | 133 | platt | +0.0010 [-0.0029, +0.0046] | +0.0019 [-0.0058, +0.0093] | +0.0386 | -0.0184 | 1.000 | NEEDS_FORWARD_DATA |
| total | YES | 90-95 | 0 | — | — — | — — | — | — | 1.000 | NEEDS_FORWARD_DATA |
| total | NO | 50-70 | 1936 | blend | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.0131 | -0.0273 | 1.000 | NOT_CANDIDATE |
| total | NO | 70-90 | 119 | platt | -0.0016 [-0.0058, +0.0030] | -0.0031 [-0.0117, +0.0060] | -0.0065 | -0.1094 | 1.000 | NEEDS_FORWARD_DATA |
| total | NO | 90-95 | 2 | — | — — | — — | — | — | 1.000 | NEEDS_FORWARD_DATA |

The research gate requires at least 200 games, Brier CI entirely below zero, absolute point calibration gap ≤4 percentage points, and Holm-adjusted p < 0.05. Sparse segments are NEEDS_FORWARD_DATA; failures with sufficient data are NOT_CANDIDATE. Candidate selection used fit-season Brier only, not validation outcomes. Details, gap and ROI intervals, ROI counts, fit scores and parameters are in results.json.

Forward data needed: freeze each candidate method, parameters, segment, and a multiple-testing plan before games; collect at least 200 independent unique post-registration games per segment with timestamped pre-tip model forecasts, actual executable Kalshi side/strike asks and available size, fee, and official settlement. Evaluate paired Brier and log loss against those asks with whole-game intervals and corrected inference, bucket calibration and positive executable fee-adjusted ROI, handling pushes consistently. More than 200 games may be needed for power; a separate prospective decision is required before pool eligibility.

Numerical check: the total-market Platt optimizer reported precision loss despite a finite solution; its analytic mean-loss gradient components were −1.49e−8 and −4.56e−10 at the fitted intercept and slope. That fit is used only in sparse, non-candidate total segments.
