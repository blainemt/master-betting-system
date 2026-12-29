# Own quantitative findings

Computed from local read-only data. Reproduce with `OPENBLAS_NUM_THREADS=1 python3 own_research.py` then `python3 own_summarize.py`. All generated files stay in this directory. Full methods, every comparison and CI: [OWN_DETAILS.md](OWN_DETAILS.md). Threshold reliability: [own_reliability.csv](own_reliability.csv). No odds or real market lines were available.

All rolling inputs exclude the current game. Learned parameters use earlier training partitions. NHL position-prior fallback was corrected to use earlier dates rather than the existing script’s full-sample position average. CIs are normal 95% intervals clustered by game; NFL delta intervals cluster by season-week. These are observational forecasts, not causal estimates. Confidence labels below describe evidence in this sample, not betting profitability.

## 1. NHL back-to-backs

Skater baseline: prior-season/earlier-position SOG rate shrunk with 150 minutes, multiplied by prior L5 TOI; at least 10 same-season appearances. Team baseline: prior same-season mean SOG, at least 10 games. Goalie baseline: starter’s prior same-season mean saves, at least 10 starts; includes pulled/short starts. Team-rest flags, not individual days off. CIs cluster skaters by game.

Skater evaluation n=77846, MAE=1.0370.

Skater SOG

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 12683 | -0.0626 | -0.0867 | -0.0385 |
| rest | rested | 65163 | -0.0221 | -0.0330 | -0.0112 |
| opp_rest | B2B | 12602 | 0.0059 | -0.0199 | 0.0316 |
| opp_rest | rested | 65244 | -0.0354 | -0.0461 | -0.0246 |

Team SOG

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 751 | -1.0694 | -1.4886 | -0.6503 |
| rest | rested | 3860 | -0.2152 | -0.4038 | -0.0266 |
| opp_rest | B2B | 743 | 0.2873 | -0.1593 | 0.7340 |
| opp_rest | rested | 3868 | -0.4776 | -0.6641 | -0.2910 |

Starting goalie saves

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 532 | 0.5134 | -0.0596 | 1.0864 |
| rest | rested | 3148 | -0.6835 | -0.9160 | -0.4509 |
| opp_rest | B2B | 595 | -1.0211 | -1.5708 | -0.4714 |
| opp_rest | rested | 3085 | -0.4119 | -0.6465 | -0.1774 |

B2B goalie change: 805/868 = 92.7419%.

**Conclusion: small skater effect, larger team effect; goalie starter selection matters. Confidence: moderate descriptively, low causally.** Model: include own/opponent rest flags and announced goalie identity; do not turn these raw residuals directly into causal penalties.

## 2. NHL distributions

Train 2024 season n=38970; holdout later seasons n=38876. NB2 variance=mu+alpha*mu²; maximum-likelihood alpha=0.071506; training Pearson squared residual/mean=1.1040. Dispersion is fitted only on train; mean stays fixed.

| SOG >= | method | n | Brier | log loss |
| --- | --- | --- | --- | --- |
| 2 | Poisson | 38876 | 0.2126 | 0.6146 |
| 2 | NB | 38876 | 0.2121 | 0.6135 |
| 2 | L10 empirical | 38876 | 0.2290 | 0.7630 |
| 3 | Poisson | 38876 | 0.1505 | 0.4661 |
| 3 | NB | 38876 | 0.1503 | 0.4653 |
| 3 | L10 empirical | 38876 | 0.1623 | 0.7028 |

**Conclusion: mild overdispersion; NB improves slightly, raw L10 hit fractions are much worse. Confidence: moderate.** Model: NB2 with the fitted alpha and unchanged player mean is the probability candidate. Use `P(SOG>=k)=NB.sf(k-1,1/alpha,1/(1+alpha*mu))`; recalibrate on later seasons before pricing. The full decile table is in the linked reliability CSV and detailed report. Empirical rates of zero/one are clipped to avoid infinite scoring loss, not treated as certainty.

## 3. NHL opponent shots allowed

Fit 2024 n=38721, test later n=38649. Opponent prior allowed shrunk by 10 team games to earlier-date league mean. Poisson-offset fitted exponent beta=0.8621; test baseline MAE=1.0328, adjusted=1.0298, delta=-0.0030.

**Conclusion: a small held-out gain, not a major edge. Confidence: moderate.** Model candidate: `mu * (shrunk_opponent_allowed / earlier_league_mean)^0.8621`, with the exponent fitted on the earlier season only. Keep the 10-game shrinkage; require replication before deployment.

## 4. NBA recency and hit rates

Played means nonempty stats and positive minutes; ignored active flag. Local Eastern game date. 26669 player-games loaded; 21186 eligible with at least 10 same-season appearances. Evaluation is sequential without fitted weights; includes all provided games (no reliable REG/playoff marker). Rate predictor = prior cumulative production / prior cumulative minutes × prior L5 minutes, conditional on playing.

MAE on the same eligible rows:

| stat | ewm | l10 | l5 | rate | std |
| --- | --- | --- | --- | --- | --- |
| PRA | 6.2050 | 6.2901 | 6.4273 | 6.2259 | 6.3536 |
| assists | 1.3770 | 1.3984 | 1.4356 | 1.3755 | 1.3897 |
| points | 4.7052 | 4.7730 | 4.9260 | 4.7202 | 4.7885 |
| rebounds | 1.9216 | 1.9567 | 2.0179 | 1.9269 | 1.9392 |

EWMA uses a 10-appearance half-life. Minutes×rate uses prior cumulative production / prior cumulative minutes × prior L5 minutes. No fitted weights are needed for these forecasts.

Hit-rate test: synthetic line `floor(prior same-season mean)+0.5`; measure each of the prior 10 outcomes against that upcoming line. Logistic train before 2026-02-01, test from that date onward; controls prior mean, mean-minus-line and L5 minutes.

| stat | model | train n | test n | Brier | log loss | hit coefficient |
| --- | --- | --- | --- | --- | --- | --- |
| points | mean | 11021 | 10165 | 0.2458 | 0.6847 | nan |
| points | mean+hit | 11021 | 10165 | 0.2428 | 0.6787 | 0.7521 |
| rebounds | mean | 11021 | 10165 | 0.2462 | 0.6855 | nan |
| rebounds | mean+hit | 11021 | 10165 | 0.2441 | 0.6813 | 0.6304 |
| assists | mean | 11021 | 10165 | 0.2424 | 0.6778 | nan |
| assists | mean+hit | 11021 | 10165 | 0.2413 | 0.6754 | 0.5746 |
| PRA | mean | 11021 | 10165 | 0.2432 | 0.6794 | nan |
| PRA | mean+hit | 11021 | 10165 | 0.2402 | 0.6732 | 0.8216 |

points: test L10 >=70% n=1880, actual over rate=0.6277.

rebounds: test L10 >=70% n=1519, actual over rate=0.5727.

assists: test L10 >=70% n=1529, actual over rate=0.5847.

PRA: test L10 >=70% n=2063, actual over rate=0.6471.

**Conclusion: use EWMA for points, rebounds and PRA; minutes×rate narrowly wins assists. L10 hits add modest information beyond mean, but a 70% history is not a 70% future probability. Confidence: moderate for forecasts, low for synthetic-line betting inference.** Keep a calibrated hit-rate feature as a candidate; never use the raw fraction as a fair price. Winner selection on this evaluation still needs a new validation window.

## 5. NBA usage redistribution

Pregame roster proxy: players seen for this team within 30 days, with at least 10 earlier team-season appearances, excluding anyone subsequently seen on another team. Top two ranked by prior mean minutes × prior mean (FGA+0.44 FTA+TOV). Absence = entirely missing from box, or listed DNP with injury/rest/personal-type reason. Other DNPs are not classified as injuries. This is retrospective availability, not timestamped injury news. Baseline = own prior team-season per-appearance mean; historical starter fraction >=0.5 defines role, never current-game starter status. Guard vs big uses recorded position. Trades and long injuries remain potential roster-proxy errors.

Absence team-events=865, affected eligible teammate rows=10322, participating rows=7836, missing top-player slots=1066.

Participating teammates versus their own earlier team-season averages:

| role | change | n | mean | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| ('bench',) | minutes | 4870 | 3.2113 | 2.9072 | 3.5153 |
| ('bench',) | FGA | 4870 | 1.4403 | 1.2923 | 1.5882 |
| ('bench',) | points | 4870 | 1.8712 | 1.6619 | 2.0804 |
| ('starter',) | minutes | 2966 | 0.1634 | -0.1142 | 0.4410 |
| ('starter',) | FGA | 2966 | 0.8710 | 0.7190 | 1.0230 |
| ('starter',) | points | 2966 | 1.0010 | 0.7509 | 1.2510 |
| ('big',) | minutes | 3976 | 2.0277 | 1.7614 | 2.2940 |
| ('big',) | FGA | 3976 | 1.1286 | 0.9929 | 1.2643 |
| ('big',) | points | 3976 | 1.4555 | 1.2438 | 1.6671 |
| ('guard',) | minutes | 3860 | 2.0884 | 1.8028 | 2.3740 |
| ('guard',) | FGA | 3860 | 1.3239 | 1.1676 | 1.4802 |
| ('guard',) | points | 3860 | 1.6307 | 1.3984 | 1.8630 |

Conditional-on-participation net gains, divided by missing top-player baseline production (not a causal conserved allocation):

| historical role | rows | FGA / missing FGA | points / missing points | share of participant FGA gain | share of participant points gain |
| --- | --- | --- | --- | --- | --- |
| bench | 4870 | 0.4159 | 0.3937 | 0.7308 | 0.7543 |
| starter | 2966 | 0.1532 | 0.1283 | 0.2692 | 0.2457 |

Among participants, usage-proportional model slope=0.5762; MAE=3.1398, versus zero-change MAE=3.1345. This is a descriptive test conditioned on actual participation. Including all proxy-roster nonparticipants as zero changes the net FGA/missing-FGA ratio to -0.3423 and points ratio to -0.3109; concurrent absences and roster inference dominate that accounting.

**Conclusion: participating bench players gain more minutes and production than remaining historical starters; simple proportional redistribution is not a reliable allocation rule here. Confidence: low.** Model: require timestamped confirmed absences and a reliable active roster, then model minutes and usage separately. Do not deploy a fixed absorption percentage from these boxscores. Other absent teammates and new/low-history players prevent a full-team production conservation estimate.

## 6. NBA back-to-backs

Prior own same-season mean residual, at least 10 previous appearances; conditional on playing. CIs cluster by game. Excludes zero-minute DNPs, so this does not measure rest-related probability of sitting out.

Minutes:

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 3788 | 1.2753 | 0.9403 | 1.6104 |
| rest | rested | 17335 | 0.4171 | 0.2624 | 0.5718 |

Points:

| split | group | n | mean residual | CI low | CI high |
| --- | --- | --- | --- | --- | --- |
| rest | B2B | 3788 | 0.7446 | 0.4977 | 0.9915 |
| rest | rested | 17335 | 0.2549 | 0.1425 | 0.3674 |

**Conclusion: participating players show positive residuals, not a blanket fatigue penalty. Confidence: moderate descriptively, low causally.** Model: estimate availability separately from minutes given participation; test rest flags there. The positive result can reflect selection, season trend, opponent mix or schedule composition.

## 7. NFL usage versus production

REG only. Train 2020–2023 n=14630, test 2024–2025 n=7662. At least 3 earlier same-season recorded appearances; L1/L3 refer to appearances, not necessarily adjacent calendar weeks. Conditional on appearing in weekly stats; missing player-weeks are not imputed zeros. Team pass proxy is prior team mean QB pass attempts. Fit a separate affine calibration for each feature, position, and target using training only; uncalibrated same-unit baselines are also shown. No 2026 outcomes enter evaluation.

Lowest MAE single-feature affine-calibrated forecasts (full L1/L3/STD comparisons, uncalibrated baselines and slopes are in the detailed report):

| position | outcome | feature | test n | MAE | R2 |
| --- | --- | --- | --- | --- | --- |
| WR | targets | share_att_std | 3601 | 1.9647 | 0.4758 |
| WR | receiving_yards | receiving_yards_std | 3601 | 21.7121 | 0.3297 |
| TE | targets | share_att_std | 1777 | 1.6288 | 0.4335 |
| TE | receiving_yards | receiving_yards_std | 1777 | 16.2612 | 0.3161 |
| RB | targets | share_att_std | 2284 | 1.2902 | 0.3544 |
| RB | receiving_yards | share_att_std | 2284 | 10.4202 | 0.2186 |

Direct usage-versus-production comparison for future receiving yards:

| position | feature | test n | MAE | R2 |
| --- | --- | --- | --- | --- |
| WR | targets_l3 | 3601 | 22.1427 | 0.3151 |
| WR | targets_std | 3601 | 21.7561 | 0.3262 |
| WR | receiving_yards_l3 | 3601 | 22.8233 | 0.2943 |
| WR | receiving_yards_std | 3601 | 21.7121 | 0.3297 |
| TE | targets_l3 | 1777 | 16.6714 | 0.2792 |
| TE | targets_std | 1777 | 16.3319 | 0.3070 |
| TE | receiving_yards_l3 | 1777 | 16.9295 | 0.2655 |
| TE | receiving_yards_std | 1777 | 16.2612 | 0.3161 |
| RB | targets_l3 | 2284 | 10.6123 | 0.2010 |
| RB | targets_std | 2284 | 10.4407 | 0.2174 |
| RB | receiving_yards_l3 | 2284 | 11.1366 | 0.1670 |
| RB | receiving_yards_std | 2284 | 10.7436 | 0.2058 |

**Conclusion: L3 targets beat L3 yards for receiving yards in every position, but season-to-date yards slightly beat season-to-date targets for WR/TE; RB favors usage. Confidence: moderate.** “Usage beats production” is not universal. Model: prior target share × prior team attempts for targets; retain both volume and production for yards, with position-specific coefficients. These affine conversions are learned on train only, so targets and yards are compared in matching outcome units.

## 8. NFL defense versus position

Opponent prior same-season total receiving yards allowed per position-game, including zero-position games, shrunk by 8 defense games to league positional mean from strictly earlier weeks. Feature is shrunk allowed minus prior league mean; coefficient units are player yards per extra positional yard allowed. Additive OLS, all coefficients trained 2020–2023; holdout 2024–2025. Delta CIs cluster by season-week. Baseline uses L3 targets, STD targets, STD receiving yards and STD target-share × prior team attempts.

| position | train n | test n | DvP coefficient | base MAE | DvP MAE | delta MAE | delta CI low | delta CI high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WR | 6995 | 3601 | 0.1078 | 21.3103 | 21.3203 | 0.0099 | -0.0296 | 0.0494 |
| TE | 3327 | 1777 | 0.1289 | 16.1231 | 16.0927 | -0.0304 | -0.0709 | 0.0101 |
| RB | 4308 | 2284 | 0.1560 | 10.3670 | 10.3494 | -0.0176 | -0.0437 | 0.0085 |

**Conclusion: no convincing incremental DvP benefit; all delta-MAE CIs include zero. Confidence: moderate for this specification.** Model: default these receiving-yard DvP coefficients to zero. Do not use a full-season position ranking as a pregame adjustment. The baseline already includes L3 targets, STD targets, STD yards, and STD share × earlier team attempts.
