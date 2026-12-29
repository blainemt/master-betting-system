### Playbook claims round 134 — selected same-game pairs

Exposed discovery only, not independent OOS; quote time, depth, game identity, settlement and forecast custody are unauthenticated. No fresh individual scores. The table below reproduces the wider single-leg R98 reference sample (not the 75¢-filtered pair sample); ROI uses all valid-price legs, while model/ask scores use valid paired forecasts. No ROI CIs were computed.

| Sport / market NO | Legs (model/ask paired n) | Model / ask log loss | Model / ask Brier | Hit − model / ask, pp | Saved-ask fee-proxy ROI / +1¢ |
|---|---:|---:|---:|---:|---:|
| NHL points | 1,587 (1,587) | .50468 / .50158 | .16415 / .16325 | −0.74 / −0.40 | −2.47% / −3.63% |
| NBA assists | 188 (187) | .39505 / .38654 | .11651 / .11420 | +1.07 / −1.13 | −2.33% / −3.41% |
| NBA points | 314 (311) | .45972 / .44863 | .13903 / .13674 | −1.31 / −3.70 | −5.17% / −6.21% |
| NBA points + rebounds + assists | 55 (55) | .48711 / .52693 | .15651 / .16733 | +4.87 / −5.53 | −7.72% / −8.73% |
| NBA rebounds | 212 (211) | .45602 / .44325 | .13773 / .13574 | −1.49 / −3.35 | −4.90% / −5.95% |
| NBA threes | 327 (322) | .40868 / .39166 | .11961 / .11530 | +0.86 / −0.74 | −2.17% / −3.24% |

R134 pair-hit minus ask-product: NHL +0.92 pp [−3.10, +4.79], NBA −2.93 pp [−7.05, +1.11]; model-product: NHL −0.34 pp [−4.37, +3.64], NBA +1.40 pp [−2.95, +5.54], 95% game-block CIs, local BY q=1 across m=4. Pairs share games and are not independent; product benchmarks are not observed combo fill prices. [Report](lanes/playbook_claims/round_134/REPORT.md).

Fresh independently graded legs: **0**. Round-built 750x+ paper constructs / maker-priced / positive EV verified / settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day counts unknown. Gross payout-implied chance: **0.13333%** at 750x, **0.10000%** at 1000x. Actual fill, joint probability and net EV gap unknown. Other sports/markets not evaluated.
