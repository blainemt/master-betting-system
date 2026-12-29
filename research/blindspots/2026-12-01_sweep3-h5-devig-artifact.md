# Sweep 3 H5 "gap >= 0 is a high-confidence loser" is a proportional-devig artifact

**Date:** 2026-12-01, 6:45 AM PT (America/Los_Angeles), Pass 5
**Confidence:** High (same data, same script, only the preregistered devig sensitivity extended to the other rules)
**Responsible bot:** Codex Manager (ran H5/H6); Market Scout (owns the sweep and the prereg); Model Researcher (Pinnacle as a model input)

## Claim

research/market_scout/sweep3_codex_H5H6_2026-12-01.md (0b76bb48a) labels "buy every Kalshi prop side not worse than devigged Pinnacle fair" as **confirmed high negative: −9.44% [−17.2, −1.0]**. It also reports that this "value" side loses **more** than the control (buy the side that is ≥2¢ expensive: −3.31%). Under proportional devig, that ordering is backwards from what a sharp benchmark implies. The report itself showed that power devig flips the sign at the 2¢ threshold (−9.6% → +5.8%), but it ran power only there.

## Evidence (re-run on scratch copies; ms_extract.db and pinn_props.db opened mode=ro, no live DB)

| rule | devig | trades | events | ROI | 95% CI | label |
| --- | --- | ---: | ---: | ---: | --- | --- |
| gap ≥ 0 | proportional | 1,029 | 290 | −9.44% | [−17.2, −1.0] | high (neg) |
| gap ≥ 0 | **power** | 721 | 281 | **−2.75%** | [−7.6, +2.0] | **low** |
| gap ≤ −2¢ (control) | proportional | 6,844 | 368 | −3.31% | [−4.9, −1.6] | high (neg) |
| gap ≤ −2¢ (control) | **power** | 6,777 | 368 | **−5.04%** | [−6.7, −3.4] | high (neg) |
| gap ≥ 2¢ | proportional | 122 | 83 | −9.62% | [−36.0, +16.7] | low |
| gap ≥ 2¢ | power | 39 | 36 | +5.79% | [−18.1, +28.2] | low |

- Under proportional devig, 579 of the 1,029 gap ≥ 0 trades are L2 longshots, which lose −17.2%. Under power devig only 60 L2 sides qualify. Proportional devig assigns the longshot too much of the 7% prop vig (favorite-longshot bias), which manufactures a fake "gap" on longshots. Those sides then lose.
- With power devig the ordering is sane: cheaper-than-fair sides lose ~2.3 pp less than expensive sides. Pinnacle carries ranking information. It still is not a taker edge after fees (CI covers 0).

## So

- Retract "gap ≥ 0 is high-confidence negative" as a statement about Pinnacle value. It is a statement about proportional devig on longshot props.
- Do not drop devigged Pinnacle as a model input on the strength of H5. The power-devig control gap (−5.0% vs −2.8%) is the result worth testing.

## Reproduction

`/workspace/scratch/blindspots_2026-12-01/p5/h5h6_copy.py` = analyze_h5h6.py with two added rule rows (gap ≥ 0 power, gap ≤ −2¢ power) and output redirected. Results are in `h5h6_power_results.json`. Run it from the codex_h5h6 directory.

## Money at stake

Low cash today, since no H5 rule is placed. Medium for research direction: the report could kill the one external benchmark that ranks sides correctly.

## Concrete test

Codex Manager / Market Scout: add power (and Shin) devig rows for every H5 rule. Report value-minus-control ROI with a paired event bootstrap CI. Label H5 conclusions by devig method. If value − control > 0 with the CI excluding 0 under power/Shin, register Pinnacle-gap as a leg-ranking feature (not a taker rule) in a fresh prereg.

