# Round 27817 — relief-pitcher strikeout calibration

## Head-coach review

R27816 found recency weighting worsened predictions. It also lacked market prices and reused exposed history, so no betting edge was demonstrated. Across earlier work, repeated historical tests and weak baselines have too often been mistaken for progress toward executable value. An individual substantive critique of every prior round remains unfinished. The [preregistration](PREREG.md) considers six ideas and selects a Platt calibration layer from the idea bank.

## Results

Fit the two calibration equations separately on 15,008 eligible 2024 relief appearances and score the 15,105 eligible 2025 appearances in 2,423 games, involving 551 pitchers. Predictions use a pitcher's prior ten appearances, at least five, on strictly earlier dates. Earlier 2025 outcomes can update that pitcher's prior-ten feature, but no 2025 outcomes train the fixed 2024 calibration equations. Recorded appearance is known retrospectively. The 2025 season was held out from fitting, but the sample was exposed by R27812 and R27816; the choice of study followed those results and is not blind or independent validation.

| Strikeouts | Metric | Raw negative binomial | Calibrated | Calibrated − raw | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.228468 | 0.217717 | −0.010750 | [−0.012395, −0.009075] | 0.000800 |
| 1+ | Log loss | 0.650211 | 0.626566 | −0.023645 | [−0.027357, −0.019842] | 0.000800 |
| 2+ | Brier | 0.206259 | 0.201443 | −0.004816 | [−0.005779, −0.003793] | 0.000800 |
| 2+ | Log loss | 0.607577 | 0.591929 | −0.015648 | [−0.018535, −0.012676] | 0.000800 |

Lower is better. All four comparisons favor calibration after the prespecified four-test Holm adjustment. The unadjusted percentile intervals and centered-null p-values use 5,000 whole-game resamples; finite bootstrap resolution limits p-value precision. They do not separately account for repeated pitchers, shared dates or the adaptive search across studies. For 1+, the calibrated mean was 68.00% versus a 67.34% hit rate; in its descriptive 70–90% band, n=5,662, mean 72.68% and hit 72.45%. For 2+, the mean was 29.77% versus 28.75% hit; the 70–90% band had zero observations. Coefficients are intercept/slope 0.5820/0.3835 for 1+ and −0.4376/0.4354 for 2+; they are sample-specific estimates, not validated deployment parameters.

No authenticated pregame selection, contract settlement/void rules, Kalshi asks, fees, quote depth or fills were established. Market log loss, paper ROI and executable edge are unavailable. No promotion or live wiring. The sample now has **three scored looks and is closed**; no variant, sensitivity analysis or shifted window may reopen it. The distinct family has one recorded look, subject to incomplete indexing of older research.

## Custody and checks

The registered protocol and look were committed before scoring as `23cef60ef`, after the initial preregistration `5b8f32f62`. The prior as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its 30-slate and coverage gates. [Code](study.py), [results and source hashes](results.json), and [scored ledger record](../../codex_manager/look_ledger/MLB_R27817_RELIEF_PLATT_SCORED.jsonl) preserve the result. The one-shot runner checks committed preregistration and input preparation, previous look counts and source hashes, and refuses a second run. Three synthetic tests passed for fitting isolation, insufficient training and scoring. sklearn emitted a future deprecation warning for its explicit L2 setting; it did not report convergence failure.

No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed. No priced 750x+ paper ticket or paper hit was produced; joint probability and fill-adjusted EV remain unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Regrading all settled legs and individual critiques of all historical rounds remain unfinished. Free disk was approximately 21 GiB, below 25 GiB; this round produced no bulky derived files of its own to compress and deleted nothing.
