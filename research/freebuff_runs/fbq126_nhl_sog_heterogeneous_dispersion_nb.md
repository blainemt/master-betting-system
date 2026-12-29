# FBQ-126: NHL SOG heterogeneous-dispersion NB2

## Hypothesis
Pre-registered hypothesis: an NB2 with log(alpha) regressed on prior TOI and power-play TOI improves OOS NHL SOG rung pricing versus constant-alpha NB2, Poisson, and market_p. Features were fixed before scoring test seasons.

Pre-registered variants were heterogeneous NB2, constant-alpha NB2, Poisson, and market_p. Each contract used the integer threshold `k=line+0.5` and the NB survival probability `P(SOG>=k)`; fee-aware historical selection required `p_model > ask + ceil(7*a*(1-a))/100`, with no additional bins or tuned thresholds.

## Data
Primary input was `fs_nhl_contracts_features.parquet`, filtered to `stat=sog`. Outcomes were `actual`; priors were `sog_rate60_prior`, `toi_prior`, `pp_toi_prior`, `opp_team_sog_a10`, and `close_tot`. Nov 28-29, 2026 were excluded. No SQLite access was required.

## Folds
Strict walk-forward folds: 2023-24 train -> 2024-25 test; through 2024-25 -> 2025-26; through 2025-26 -> 2026-27 YTD. Gid overlap was asserted zero. Mean uses a log-link MLE; heterogeneous alpha is exp(intercept + standardized TOI + standardized PP TOI).

## Results
| Cell | Variant | n | Brier | dBrier vs market | Log-loss | game Brier CI | date Brier CI | game LL CI | date LL CI | ROI | ROI n |
|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|
| 2024-25 | heterogeneous_nb2 | 1525 | 0.248784 | 0.002506 | 0.691459 | [0.243851, 0.253716] | [0.244047, 0.254019] | [0.680591, 0.701616] | [0.681843, 0.702125] | NA | 0 |
| 2024-25 | constant_alpha_nb2 | 1525 | 0.248632 | 0.002354 | 0.691154 | [0.243701, 0.253336] | [0.243682, 0.253633] | [0.681191, 0.701308] | [0.680650, 0.702102] | NA | 0 |
| 2024-25 | poisson | 1525 | 0.250248 | 0.003971 | 0.694750 | [0.245234, 0.255509] | [0.245320, 0.255300] | [0.683851, 0.705362] | [0.682737, 0.705085] | NA | 0 |
| 2024-25 | market_p | 1525 | 0.246278 | 0.000000 | 0.685755 | [0.242974, 0.249397] | [0.243290, 0.249161] | [0.679258, 0.692143] | [0.679143, 0.692141] | NA | 0 |
| 2025-26 | heterogeneous_nb2 | 1527 | 0.247008 | 0.004414 | 0.687903 | [0.240757, 0.252826] | [0.240745, 0.253032] | [0.675481, 0.700160] | [0.675023, 0.699570] | NA | 0 |
| 2025-26 | constant_alpha_nb2 | 1527 | 0.246521 | 0.003927 | 0.686830 | [0.240567, 0.251834] | [0.240919, 0.252443] | [0.674992, 0.698704] | [0.674973, 0.699023] | NA | 0 |
| 2025-26 | poisson | 1527 | 0.247968 | 0.005374 | 0.690159 | [0.241733, 0.254699] | [0.242057, 0.254529] | [0.676948, 0.704282] | [0.676645, 0.703960] | NA | 0 |
| 2025-26 | market_p | 1527 | 0.242594 | 0.000000 | 0.678136 | [0.239240, 0.245740] | [0.239411, 0.245816] | [0.671444, 0.684858] | [0.671324, 0.685071] | NA | 0 |
| 2026-27 | heterogeneous_nb2 | 1906 | 0.249083 | 0.004222 | 0.692098 | [0.244145, 0.253799] | [0.243821, 0.253822] | [0.680916, 0.702491] | [0.680197, 0.701609] | NA | 0 |
| 2026-27 | constant_alpha_nb2 | 1906 | 0.249072 | 0.004211 | 0.692128 | [0.244311, 0.254325] | [0.243846, 0.253344] | [0.682574, 0.702938] | [0.681056, 0.700457] | NA | 0 |
| 2026-27 | poisson | 1906 | 0.249933 | 0.005072 | 0.694064 | [0.245145, 0.255134] | [0.244642, 0.254405] | [0.684083, 0.704171] | [0.683076, 0.702645] | NA | 0 |
| 2026-27 | market_p | 1906 | 0.244861 | 0.000000 | 0.682775 | [0.241902, 0.247742] | [0.241882, 0.246995] | [0.676342, 0.689047] | [0.676710, 0.687301] | NA | 0 |
| pooled | heterogeneous_nb2 | 4958 | 0.248352 | 0.003753 | 0.690609 | [0.245301, 0.251173] | [0.245043, 0.251252] | [0.684174, 0.697048] | [0.684035, 0.696971] | NA | 0 |
| pooled | constant_alpha_nb2 | 4958 | 0.248151 | 0.003552 | 0.690196 | [0.245333, 0.250934] | [0.244945, 0.251116] | [0.683873, 0.697281] | [0.683793, 0.696059] | NA | 0 |
| pooled | poisson | 4958 | 0.249425 | 0.004826 | 0.693072 | [0.246375, 0.252726] | [0.246400, 0.252493] | [0.686894, 0.699852] | [0.686263, 0.699451] | NA | 0 |
| pooled | market_p | 4958 | 0.244599 | 0.000000 | 0.682263 | [0.242715, 0.246352] | [0.242837, 0.246182] | [0.678451, 0.685585] | [0.678436, 0.685620] | NA | 0 |

## Dec 2026 forward sanity check
The real-ask NHL panel has 490 rows dated Dec 1-16, 2026, but zero rows join to this study's feature panel by gid/player with the required prior features. Its populated `f_p_model` was not used. Therefore the zero-refit heterogeneous model forward check is not evaluable from the supplied derived files, rather than being treated as evidence.

## Multiplicity
All 12 preregistered non-market Brier-versus-market tests were included in BH and Holm correction; minimum BH q and Holm p were both 1.0. Bootstrap CIs use 1,000 game-cluster and 1,000 date-cluster draws. Fee screening used `ceil(7*a*(1-a))/100`; no historical row passed the model-probability minus ask-minus-fee gate, so ROI and its CIs are not estimable rather than zero.

## Convergence
Fit convergence, optimizer messages, train counts, and NLL are in the JSON `folds` array. No fit was silently discarded.

## Verdict
**NO EDGE.** The primary test is historical pricing/calibration evidence, and no executable positive post-fee result is established. Proxy historical prices cannot earn EDGE; the required Dec 2026 real-ask model slice was not feature-joinable.

## Why it worked/failed
The mechanism is plausible because unstable TOI can create heterogeneous count variance. In this panel, the comparison must be judged by strict held-out Brier/log-loss and the lack of a valid forward executable join; dispersion flexibility alone is not sufficient evidence of a tradeable edge.

## Limitations
The primary panel is main-line heavy; historical decimal prices are book proxies. The forward panel lacks the required feature join. Bootstrap intervals are cluster resamples, not a model uncertainty interval. No tuning used test seasons.

## Five-line summary
1. OOS metric: see pooled Brier/log-loss rows in the JSON and table above.
2. 95% CI: every reported Brier row has 1,000-draw game/date cluster CIs.
3. Mechanism: alpha was regressed on prior TOI and PP TOI under a negative-binomial variance function.
4. Verdict: NO EDGE; no valid Dec 2026 executable feature join was available.
5. Artifacts: `fbq126_nhl_sog_heterogeneous_dispersion_nb.py`, `.json`, `_preds.csv`, and this report.
