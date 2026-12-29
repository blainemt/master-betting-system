# FBQ-016 — Cross-sport / cross-slate portfolio correlation, RFQ tax decomposition and capped-overlap simulation

Date: 2026-12-16. Research only, read-only inputs (`rfq_fills.csv`, `fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`, `data/real_kalshi_combos.jsonl`). No database was opened or written, no live process/API was touched, no bets or RFQs were sent.

## Verdict: DEPLOYABLE FIX (execution/risk fix; no standalone betting edge)

- **3-sport RFQ penalty is real after controls.** In the Dec 1-16 cohort (n=123 fills, 10 slate dates), the raw 3-sport vs 1-sport gap is -0.613 log points. A controlled regression on leg count, posted multiple, time-to-tip horizon, missing-horizon flag and rule cohort leaves **-0.497 log points** on 3-sport (date-cluster SE 0.109, p=0.0014, date-bootstrap 95% CI [-1.376, -0.147]), about **81% of the raw gap**. The forward time split (train Dec 1-8 n=77, test Dec 9-16 n=46) keeps the coefficient (-0.534) and beats a baseline on log fill error (RMSE 0.401 vs 0.650).
- **Portfolio variance fix.** Splitting the same 9 legs into three single-sport tickets (`sep0`) or three zero-overlap mixed 3-leg tickets (`cap1`) cuts OOS return variance by **90.0%** (date-cluster 95% CI [87.8%, 91.6%]) and **93.4%** ([90.6%, 95.2%]) versus a single 3-sport mega-ticket on 85 OOS slates. OOS max drawdown falls from 0.711 to 0.356 (`sep0`) and 0.185 (`cap1`).
- **Haircut savings.** Observed median fill/fair is 0.514 for 3-sport tickets versus 0.860 for 1-sport tickets (n=50 vs 32 fills). The date-clustered difference in medians (3-sport minus 1-sport) is -0.308, CI [-0.529, -0.088], i.e. **+0.088 to +0.529 per $1 stake** saved by avoiding the 3-sport mix. The controlled model plus simulation implies **~$0.226 net per $1 staked** (observed raw difference ~$0.350 minus explicit fees, which are slightly lower for separate tickets in the simulation). Split-ticket counterfactual quotes are not observed.
- **No betting edge.** Mean OOS return is negative for `mega3` (-0.190/slate), `sep0` (-0.086), `cap1` (-0.018) and `cap2` (-0.065). `cap3` has a positive OOS mean (+0.077, Sharpe 1.89) but is a concentrated top-leg 3x-overlap construction, its mean-diff CI includes zero ([-0.076, +0.559], BH q=0.179), and its all-season mean is -0.049 (Sharpe -1.11). No strategy is a verified after-fee betting edge.

## 1. Data, fee, OOS rules, multiplicity

- Leg universe: `fs_parlay_legs.parquet` (2023-24, 2024-25, 2025-26) plus `fs_parlay_forward_legs.parquet` (2026-27 forward), 1,009,066 usable legs after dropping rows with missing ask/fair/hit and excluding **2026-11-28 and 2026-11-29** from all computations. The forward file had no NFL legs. Leg return = `(hit - cost)/cost`, `cost = ask + 0.07*ask*(1-ask)`.
- Date-level return correlation uses the mean leg return (and, as a robustness metric, mean `hit - fair`) per date x sport. Date clusters are calendar dates; 95% CIs are percentile bootstrap over dates (1,000 resamples). Walk-forward: 2025-26 and 2026-27 forward are OOS; 2023-24/2024-25 are diagnostic only. The portfolio rule is frozen (no refit): per date x sport take the top 3 legs by ex-ante `fair` among ask 0.30-0.98, preferring distinct games; this matches the observed RFQ leg mix (median ask 0.88, 82% of actual legs >= 0.80).
- Fees: Kalshi taker fee per contract `0.07*p*(1-p)` on the ticket price `p = product(leg asks)`. Ticket return per $1 staked is `1/(p+fee) - 1` on a win and `-1` on a loss. Log-wealth and drawdown use a 5% bankroll fraction per slate (`log(1 + 0.05*r)`).
- Multiplicity: 62 tests across correlations, RFQ regression terms and portfolio comparisons with BH and Holm correction; 7 have BH q <= 0.05 and 4 have Holm <= 0.05 (the four OOS variance-reduction tests).

## 2. Date-level cross-sport return correlation

Pooled date-level Pearson correlations of mean net leg return (metric `ret`), date-cluster bootstrap CIs and BH q across all correlation tests:

| Season | Pair | Dates | r | 95% date CI | p | BH q |
|---|---|---:|---:|---|---:|---:|
| ALL | NBA-NHL | 253 | 0.165 | [0.012, 0.294] | 0.0085 | 0.131 |
| ALL | NBA-NCAAB | 289 | -0.122 | [-0.245, 0.012] | 0.0385 | 0.354 |
| ALL | NBA-NFL | 82 | -0.017 | [-0.239, 0.242] | 0.880 | 0.941 |
| ALL | NHL-NCAAB | 158 | 0.101 | [-0.134, 0.374] | 0.207 | 0.574 |
| ALL | NHL-NFL | 55 | -0.015 | [-0.343, 0.263] | 0.913 | 0.941 |
| ALL | NCAAB-NFL | 50 | 0.202 | [-0.109, 0.497] | 0.160 | 0.574 |
| 2024-25 | NBA-NHL | 83 | 0.080 | [-0.151, 0.297] | 0.474 | 0.834 |
| 2025-26 | NBA-NHL | 80 | -0.029 | [-0.213, 0.173] | 0.799 | 0.941 |
| 2025-26 | NBA-NFL | 28 | -0.529 | [-0.759, -0.246] | 0.0038 | 0.131 |
| 2025-26 | NCAAB-NFL | 24 | 0.538 | [0.003, 0.834] | 0.0067 | 0.131 |
| 2026-27 | NBA-NCAAB | 13 | -0.371 | [-0.815, 0.111] | 0.212 | 0.574 |
| 2026-27 | NHL-NCAAB | 18 | -0.123 | [-0.514, 0.322] | 0.627 | 0.902 |

- **No stable broad calendar covariance.** Pooled correlations are small and flip sign by season. The 2025-26 NBA-NFL (-0.529) and NCAAB-NFL (+0.538) pairs do not survive Holm and do not repeat in earlier seasons. Residual (`hit - fair`) correlations are similarly weak: pooled ALL 3-sport equal-weight covariance share is 0.086 (CI [0.008, 0.161]), and raw-return 3-sport equal-weight covariance share is 0.227 (CI [-0.050, 0.388]).
- **Weekend bias is not visible.** Pooled mean residual is near zero in every sport (NBA -0.37 pp, NHL -0.03 pp, NCAAB -0.60 pp, NFL 0.00 pp), and weekend vs weekday mean returns differ by <=0.6 pp. Weekend pair correlations are not stronger in a consistent direction.
- **Hidden covariance is shared-leg overlap, not broad slate beta.** In raw `data/real_kalshi_combos.jsonl` legs for the 123 RFQ fills on 10 Dec slates (excluding Nov 28-29), 4,367 leg slots map to only 2,338 unique legs: **46.5% extra leg exposure**, with a **maximum single-leg multiple of 13x**. Per-slate extra exposure ranges from 0% to 80.7% (Dec 11: 707 extra exposures on 876 slots, 10x max). This is the main portfolio concentration risk, and it is controllable by capping per-leg exposure.

## 3. Three-sport RFQ fill/fair penalty decomposition

Cohort: 123 credible `rfq_fills.csv` rows from 2026-12-01 to 2026-12-16 on 10 slate dates (50 three-sport, 41 two-sport, 32 one-sport). Nov 28-29 are excluded by construction.

| Sport count | n | dates | median fill/fair | 95% date median CI | median legs | median posted x | median min to tip |
|---|---:|---:|---:|---|---:|---:|---:|
| 1 | 32 | 9 | 0.860 | [0.674, 0.983] | 33.0 | 307.2 | 13.2 |
| 2 | 41 | 7 | 0.697 | [0.629, 0.846] | 30.0 | 274.0 | 43.4 |
| 3 | 50 | 5 | 0.514 | [0.424, 0.627] | 35.5 | 145.2 | 87.8 |

Controlled OLS on `log(fill_fair_a)` (n=123, 10 date clusters, R²=0.600; cluster-robust SE p and date-bootstrap 95% CI):

| Term | Coef | Cluster SE | p | Date-bootstrap 95% CI |
|---|---:|---:|---:|---|
| three_sport | -0.497 | 0.109 | 0.0014 | [-1.376, -0.147] |
| two_sport | 0.003 | 0.092 | 0.978 | [-0.181, 0.279] |
| log_legs | 0.106 | 0.079 | 0.213 | [-0.092, 0.287] |
| log_posted | -0.214 | 0.046 | 0.0012 | [-0.302, -0.126] |
| log_ttt | -0.044 | 0.024 | 0.095 | [-0.109, 0.015] |
| ttt_missing | -0.321 | 0.147 | 0.057 | [-0.616, 0.484] |
| post_rule | 0.055 | 0.108 | 0.622 | [-0.230, 0.490] |

Controlled decomposition of the 3-sport vs 1-sport mean log gap (-0.6126): sport-mix residual **-0.497** (81.0% of raw), posted multiple -0.062, horizon/missing -0.085, leg count +0.040 (offsets slightly), rule -0.009. Exact Shapley R² shares (full R² 0.600): posted multiple 0.320, sport mix 0.169, leg count 0.063, horizon 0.032, rule 0.016. Partial R²: posted 0.265, sport mix 0.141, leg count 0.006, horizon 0.013, rule 0.001.

Robustness:
- Adding `log_stake`: three_sport -0.514, p=0.0023, CI [-1.362, -0.058].
- Removing horizon controls: three_sport -0.578, p=0.0005, CI [-0.899, -0.294].
- Level fill (and winsorized at 0.02-2.0): three_sport -0.261, p=0.0046, CI [-0.539, -0.122].
- Leave-one-date-out coefficient range: -0.614 to -0.417 (all 10 dates same sign).
- Forward time split (train Dec 1-8 n=77 on 5 dates; test Dec 9-16 n=46 on 5 dates): train coefficient -0.534; test log-fill RMSE 0.401 vs baseline 0.650, MAE 0.257 vs 0.427. Test medians: 3-sport 0.621 (n=20, predicted 0.529), 2-sport 0.921 (n=8, predicted 0.706), 1-sport 0.791 (n=18, predicted 0.668).

Interpretation: the 3-sport penalty is **not** explained by leg count, posted multiple, time-to-tip or rule cohort. Mixing sports per se carries a robust fill haircut of roughly 39% relative (`exp(-0.497)`) after controls.

## 4. Portfolio simulation (OOS 2025-26 + 2026-27 forward)

Slates: 186 dates with 3 sports and at least 3 eligible legs per sport (2023-24: 17, 2024-25: 84, 2025-26: 79, 2026-27 forward: 6). OOS = 85 slates (79 + 6). Every strategy uses the same 9 legs per slate and $1 total stake (`mega3` has one ticket; the others split $1 equally across 3 tickets):

- `mega3`: one 9-leg ticket containing all 3 sports.
- `sep0`: three single-sport 3-leg tickets, zero shared legs.
- `cap1`: three mixed 3-leg tickets (1 leg per sport per ticket), each leg once (max 1x).
- `cap2`: three mixed 6-leg tickets with rank patterns (0,1), (1,2), (2,0); each leg 2x (max 2x).
- `cap3`: three mixed 3-leg tickets all using the top-ranked leg per sport; the top leg is 3x (max 3x).

OOS pooled metrics (85 slates, 5% bankroll fraction for log-wealth/drawdown):

| Strategy | Mean ret/slate | SD | Variance | Annualized Sharpe | Max drawdown | Median log growth | Total log growth | Win rate | Mean fee/$1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mega3 | -0.190 | 1.521 | 2.314 | -1.98 | 0.711 | -0.0513 | -1.043 | 0.235 | 0.0131 |
| sep0 | -0.086 | 0.480 | 0.231 | -2.85 | 0.356 | -0.0127 | -0.391 | 0.306 | 0.0098 |
| cap1 | -0.018 | 0.392 | 0.154 | -0.71 | 0.185 | -0.0001 | -0.091 | 0.494 | 0.0156 |
| cap2 | -0.065 | 0.830 | 0.689 | -1.25 | 0.414 | -0.0123 | -0.349 | 0.259 | 0.0162 |
| cap3 | 0.077 | 0.650 | 0.422 | 1.89 | 0.167 | 0.0205 | 0.282 | 0.741 | 0.0149 |

Comparisons vs `mega3` on OOS (date-cluster paired bootstrap, 1,000 resamples; variance-reduction % = `(var_mega - var_strategy)/var_mega`):

| Strategy | Variance reduction | 95% date CI | BH q / Holm | Mean diff vs mega3 | 95% date CI | BH q |
|---|---:|---|---|---:|---|---:|
| sep0 | 90.0% | [87.8%, 91.6%] | 0.00 / 0.00 | +0.104 | [-0.175, +0.339] | 0.422 |
| cap1 | 93.4% | [90.6%, 95.2%] | 0.00 / 0.00 | +0.173 | [-0.134, +0.444] | 0.267 |
| cap2 | 70.2% | [65.0%, 74.1%] | 0.00 / 0.00 | +0.125 | [-0.073, +0.301] | 0.267 |
| cap3 | 81.8% | [69.0%, 87.9%] | 0.00 / 0.00 | +0.267 | [-0.076, +0.559] | 0.179 |

- The variance reduction is large and survives BH/Holm, driven by removing the all-9-leg single ticket and by avoiding shared-top-leg concentration (`cap2` recovers variance as overlap rises; `cap3` concentrates on one leg per sport).
- No mean-return difference vs `mega3` survives multiplicity correction; all CIs include zero. `cap3`'s positive OOS mean is not stable: all-season (186 slates) mean is -0.049, Sharpe -1.11, max drawdown 0.639; 2026-27 forward `cap3` mean is -0.235. This is a risk-structure fix, not a betting edge.
- 2025-26-only check: variance `mega3` 2.446 vs `sep0` 0.245 vs `cap1` 0.161; median log growth -0.0513 vs -0.0127 vs +0.0004. 2026-27 forward (6 slates, descriptive only): variance `mega3` 0.589 vs `sep0` 0.055 vs `cap1` 0.058.

## 5. Fee and haircut savings

RFQ-matched representative specs: 3-sport fills median 35.5 legs, posted 145.2x, time-to-tip 87.8 min; 1-sport fills median 33.0 legs, posted 307.2x, time-to-tip 13.2 min. Simulated 9-leg/3-leg ticket posted multiples are much smaller (median 3.68x / 1.74x), so the regression prediction below is a matched-spec extrapolation, while the observed difference uses real fills directly.

| Quantity | Value per $1 stake | 95% date CI / note |
|---|---:|---|
| Observed median fill/fair, 3-sport (n=50) | 0.514 | [0.424, 0.627] |
| Observed median fill/fair, 1-sport (n=32) | 0.860 | [0.674, 0.983] |
| Observed median difference (1-sport minus 3-sport) | **+0.346** | [0.088, 0.529] (reverse sign of 3-1 CI [-0.529, -0.088]) |
| Controlled model predicted fill/fair, mega3 spec | 0.441 | n/a |
| Controlled model predicted fill/fair, sep0 spec | 0.664 | n/a |
| Model-implied haircut savings, sep vs mega | +0.223 | n/a |
| Simulated explicit fee, mega3 | 0.0134 | mean per slate |
| Simulated explicit fee, sep0 | 0.0099 | mean per slate |
| Explicit fee change (sep minus mega) | -0.0034 | savings, not a cost |
| Net haircut savings, model-implied | **+0.226** | pred + explicit fee saving |
| Net haircut savings, observed raw | **+0.350** | observed + explicit fee saving |

Caveat: split-ticket counterfactual quotes do not exist in the data. The observed 1-sport tickets differ in leg count, posted multiple and placer/date mix from the 3-sport tickets; the controlled regression narrows this gap but does not remove it. The direction is consistent across raw and controlled estimates: avoiding 3-sport mixing avoids a large RFQ haircut.

## 6. Multiplicity, limitations and deployment recommendation

- **Multiplicity:** 62 tests total. BH q <= 0.05: 7 (four OOS variance reductions, RFQ three_sport q=0.014, RFQ log_posted q=0.014, 2025-26 NBA-NFL correlation q=0.033). Holm <= 0.05: 4 (the four variance reductions). RFQ three_sport Holm p=0.077 and log_posted Holm p=0.069; correlations do not survive Holm.
- **Small RFQ sample:** only 123 fills on 10 dates (5 pre + 5 post; 3-sport n=50 on 5 dates). Cluster bootstrap CIs are wide. The coefficient is stable across leave-one-date-out and forward time split, but unseen planner/date confounders can remain. `time_to_tip_min` is the only horizon proxy; no timezone span field exists in `rfq_fills.csv`.
- **Simulation scope:** 3-sport slates only, with a frozen high-probability leg rule; 2026-27 forward has only 6 such slates. Same-game legs were allowed as filler when fewer than 3 distinct games existed for a sport; this affects all strategies equally. Results are not a claim that any selected leg set is profitable.
- **Deployable fix (supported):** do not submit 3-sport mixed RFQ mega-tickets; split into single-sport tickets where possible, and cap any leg at **1x exposure** across simultaneous tickets (prefer <=2x only when necessary). Keep the existing hard fill/fair floor and leg/multiple caps. Expected effect from the data: ~90-93% lower portfolio return variance, max drawdown reduced from ~0.71 to ~0.19-0.36, and ~$0.22-0.35 per $1 staked less RFQ haircut, with no added explicit fee. This is an execution/risk fix, not a standalone edge.

## 5-line summary

1. Cross-sport date-level return correlations are weak and unstable (pooled NBA-NHL r=0.165, 95% date CI [0.012, 0.294], BH q=0.131; 3-sport equal-weight covariance share 0.227, CI [-0.050, 0.388]); the real hidden covariance is shared-leg overlap: 46.5% extra leg exposure and up to 13x single-leg multiple across Dec RFQ tickets.
2. In Dec 1-16 RFQ fills (n=123), 3-sport median fill/fair is 0.514 (CI [0.424, 0.627]) vs 0.860 for 1-sport; the controlled log-fill penalty is -0.497 (p=0.0014, date CI [-1.376, -0.147]), 81% of the raw gap, with forward test RMSE 0.401 vs 0.650 baseline.
3. On 85 OOS 3-sport slates, splitting the same legs into single-sport tickets or zero-overlap mixed tickets cuts return variance by 90.0% (CI [87.8%, 91.6%]) and 93.4% (CI [90.6%, 95.2%]) and lowers max drawdown from 0.711 to 0.356/0.185; all BH/Holm q<=0.05.
4. Avoiding the 3-sport mix saves about $0.35 per $1 stake in observed median fill/fair (1-sport minus 3-sport, CI [0.088, 0.529]) and ~$0.226 net in the controlled model; no mean-return difference vs the mega-ticket survives multiplicity correction.
5. Verdict: DEPLOYABLE FIX (split 3-sport RFQ tickets into single-sport tickets and cap per-leg exposure at 1x; lowers variance/drawdown and RFQ haircut) — not EDGE, because after-fee OOS mean returns remain negative for mega3, sep0, cap1 and cap2 and no strategy has a verified positive betting edge.
