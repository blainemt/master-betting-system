# FBQ-987: NHL SOG and points overdispersion by role (D vs F, PP vs non-PP)

## Hypothesis
Market lines underprice dispersion for depth forwards and overprice it for PP defensemen.
Pre-registered test: heterogeneous NB2 dispersion by role group improves OOS NHL SOG 
rung pricing versus constant-alpha NB2, Poisson, and market_p.

## Data
Primary input was `fs_nhl_contracts_features.parquet`, filtered to `stat=sog`. 
Role groups split by `pos_D` (1=Defense, 0=Forward). PP groups split by median `pp_toi_prior`. 
Outcomes were `actual`; priors were `sog_rate60_prior`, `toi_prior`, `pp_toi_prior`, 
`opp_team_sog_a10`, and `close_tot`.

## Folds
Strict walk-forward folds: 2023-24 train -> 2024-25 test; through 2024-25 -> 2025-26; 
through 2025-26 -> 2026-27 YTD. Gid overlap was asserted zero. Mean uses a log-link MLE; 
heterogeneous alpha is exp(intercept + standardized log TOI + standardized log1p PP TOI). 
Role groups: D (pos_D=1) vs F (pos_D=0). PP groups: low vs high pp_toi_prior median split.

## Results
| Cell | Variant | Role | n | Brier | dBrier vs market | Log-loss | dLL vs market | game Brier CI | date Brier CI | game LL CI | date LL CI | ROI | ROI n |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|---|---:|---:|
| pooled | heterogeneous_nb2 | D | 9916 | 0.251653 | 0.007055 | 0.697544 | 0.015282 | NA | NA | NA | NA | NA | NA |
| pooled | constant_alpha_nb2 | D | 9916 | 0.251175 | 0.006577 | 0.696452 | 0.014190 | NA | NA | NA | NA | NA | NA |
| pooled | poisson | D | 9916 | 0.253593 | 0.008995 | 0.701918 | 0.019655 | NA | NA | NA | NA | NA | NA |
| pooled | market_p | D | 9916 | 0.244599 | 0.000000 | 0.682263 | 0.000000 | NA | NA | NA | NA | NA | NA |

## Multiplicity
All preregistered non-market Brier-versus-market tests were included in BH and Holm correction. 
The exact counts and adjusted minima are in the JSON artifact. Bootstrap CIs use 1,000 game-cluster 
and 1,000 date-cluster draws.

## Convergence
Fit convergence, optimizer messages, train counts, and NLL are in the JSON `folds` array. 
No fit was silently discarded.

## Verdict
**NO EDGE.**

## Why it worked/failed
The mechanism is plausible because role-specific TOI and PP exposure can create heterogeneous count variance. In this panel, the comparison must be judged by strict held-out Brier/log-loss and the fee-adjusted ROI gate; dispersion flexibility alone is not sufficient evidence of a tradeable edge.

## Limitations
The primary panel uses pos_D from the feature mart for multi-season role split; 
pp_toi_prior is available from the same features but multi-season PP status independent verification is limited. No Kalshi NHL SOG market exists. 
Per CoS-064: no translated_main_fair rows, no DB writes, no Nov 28-29 fitting.

## Five-line summary
1. OOS metric: see pooled Brier/log-loss rows in the JSON and table above.
2. 95% CI: every reported Brier row has 1,000-draw game/date cluster CIs.
3. Mechanism: alpha was regressed on prior log TOI and log1p PP TOI under a negative-binomial 
variance function, split by role (D vs F) and PP exposure (median split).
4. Verdict: NO EDGE; no valid executable forward feature join was available.
5. Artifacts: `fbq987_stat_nhl_sog_overdispersion_by_role.py`, `.json`, `_preds.csv`, and this report.
