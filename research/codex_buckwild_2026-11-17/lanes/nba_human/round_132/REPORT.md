# Head coach: the rotation signal still has not earned a price

Round 131 fixed the SAN/SAS identity mismatch and found an omitted 56-second appearance, but its apparent 20+ rotation gain still rests on incomplete player histories and already-mined seasons. Its coaching drill improved the data audit, not the model's evidence against Kalshi. This round asked a sharper question: do workload, rest or recent margin change the rotation signal after the baseline already includes rotation variability? They did not pass the fixed correction. Next, rebuild a complete second-level game and roster spine and run a truly prospective, feature-matched price test; do not keep re-slicing the same tape.

**Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for executable economics.** Confidence is high in reproduction of these calculations on the existing extract, low in generalization because the historical seasons have been repeatedly searched, and unknown for any edge over the market. The [protocol](PREREG.md) was committed as `4d0f4ca3e` before these calculations. No 2026–27 or named sealed holdout was opened.

## P12 historical interaction drill

The discovery sample contains 42,146 conditional-on-appearance player-games. The exposed 2024–25 and 2025–26 validation sample contains **27,503 player-games, 1,838 games and 295 dates**. Forecasts exclude non-appearances; last-appearance rest is not team rest, previous margin is not a betting spread, and rotation volatility is derived from an imperfect minute feed. Baseline and challenger share the same .01 ridge penalty and volatility main effect. All interactions were residualized using discovery only. Gain means baseline minus challenger log loss, so positive favors the challenger. Intervals are 95% game-cluster bootstraps.

| Floor and interaction | LL gain [95% game CI] | Date CI | BY q, 12 slots | Gate |
|---|---:|---:|---:|---|
| 10+ × prior minutes | +0.000196 [+0.000073, +0.000318] | [+0.000054, +0.000328] | 0.160 | fail |
| 10+ × last-appearance rest | −0.000003 [−0.000008, +0.000001] | [−0.000008, +0.000001] | 1.000 | fail |
| 10+ × team margin | −0.000001 [−0.000004, +0.000001] | [−0.000004, +0.000002] | 1.000 | fail |
| 20+ × prior minutes | −0.000003 [−0.000044, +0.000035] | [−0.000047, +0.000037] | 1.000 | fail |
| 20+ × last-appearance rest | −0.000002 [−0.000037, +0.000032] | [−0.000036, +0.000031] | 1.000 | fail |
| 20+ × team margin | −0.000038 [−0.000073, −0.000002] | [−0.000072, −0.000004] | 0.678 | fail |

The 10+ workload interaction's pooled baseline/challenger LL was .511812/.511616 and Brier .170384/.170322; the observed rate was 49.50%, baseline mean 49.59%, challenger mean 49.60%. The gain was +.000223 and +.000164 in the two validation seasons, but −.000055 in November 2025; the latter is descriptive, not a separate registered test. Its two-sided raw p=.0043 becomes BH q=.0516 and BY q=.160 over the prespecified 12 slots, so it **does not pass**. The 20+ margin interaction's nominal interval favors the baseline, but q=.678: do not claim a corrected harmful effect either. Detailed per-season metrics, p-values, date intervals, and calibration for all six tests are in [results.json](results.json).

Six predictive comparisons ran; zero of six reserved economic comparisons ran and each unavailable slot received p=1. The local BH/BY family does not correct the larger adaptive archive. Bootstrap intervals condition on the fitted training parameters, and neither game nor date clustering alone captures all cross-game player/team dependence. An independent Newton fit reproduced the six gains within 5.1×10⁻¹⁰; it did not independently authenticate sources, selection, or intervals ([verification](verification.json)).

The same R131 extract inherits truncated historical minutes, an independently observed omitted player, unverified full schedule completeness, and invalid second encodings. The computed associations do not identify causation. No missing player or true second-level value was imputed.

## Real-price and parlay score

No independently custodied, feature-matched, sized native Kalshi ask plus final settlement was evaluated. NBA points model-versus-ask LL, Brier, calibration and paper ROI at ask (and +1¢ stress, with `0.07 × ask × (1−ask)` per-contract fee) are **unknown; n=0**. NBA game lines and other sports were not evaluated. Newly graded independent model legs in the 75–<85% / 85–<95% bands: **0 / 0**. This is an economic evidence gap, not a measured zero return.

This round created **0** paper 750x+ tickets and observed 0 fills or hits; day-wide ticket totals, joint probability, real maker fill haircut and EV are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; no model-to-break-even gap can be computed without a defensible joint forecast and actual price. No executable 99%-versus-50% gap was found. No model, feature, bet, order or RFQ was placed or promoted.

## Next rep

Secure a full historical NBA player-box source with exact seconds, including sub-minute appearances and DNP semantics, and reconcile its dated game list and player IDs against an independent schedule. Preregister the second-level ambiguity test in [FEATURE_UNIVERSE.md](FEATURE_UNIVERSE.md), then rerun predeclared rotation features using a matched baseline on past seasons. Separately freeze a timestamped future NBA forecast and capture an eligible native ask, displayed size and settlement without opening any sealed cohort. Source reconstruction is prerequisite work; only the prospective priced gate could justify promotion.
