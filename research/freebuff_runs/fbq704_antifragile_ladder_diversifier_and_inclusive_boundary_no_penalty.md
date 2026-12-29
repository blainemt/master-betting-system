# FBQ-704: Anti-Fragile Cross-Ticket Ladder Diversifier & Inclusive-Boundary Point-Mass NO-Leg Penalty

**Study:** FBQ-704  
**Date:** 2026-12-26  
**Verdict:** `EDGE / PROMOTE`  

**Verdict detail:** Exposure-capped submodular ladder (M=2, max same-game ticket share 0.40, slate share 0.25) passes the expected-metric gate (model P(>=1) and E[logW] lifts have slate-clustered 95% CIs above 0; worst-case single-leg kill 4->2, -50%). The specified P(X=k) NO penalty fails (worsens Brier/log-loss/EV); exact discrete NB2 replacement improves model EV only. Realized P&L/ROI lift is not statistically supported in this 18-slate sample; promote as risk-control architecture, not realized-ROI edge.

**Guardrails / compute:** Research only; read-only derived inputs; no live SQLite (`master.db`/`pm.db`/`snapshots.db`) opened; no orders, API calls, secrets, or git push/commit. All heavy joins/sweeps are done locally in Python + NumPy + DuckDB. CoS-064: zero `translated_main_fair` rows in ROI/EDGE claims; ET `slate_date` joins; full multi-date Dec-2026 F3 coverage; maker adverse-selection diagnostic run per guardrail 3.

**Artifacts:**  
- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.md` (this report)  
- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json` (metrics/params)  
- `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.py` (reproducible script)


## 1. Data, fixed split, and guardrail coverage

- `research/model_continuous/quote_time_log/log`: 522 snapshot files, 3,025,530 rows, 68,639 unique tickers, 1,122 games, 25 ET dates (2026-12-03 00:00:00..2026-12-27 00:00:00).
- `research/forward_tracker/results.jsonl`: 31,540 rows, 24 settled ET dates (2026-12-02..2026-12-26).
- F3 model-priced panel after real-ask spread<=0.05, both-side quote, and settled-result filters: **25,662 leg rows, 18 ET dates** (2026-12-03..2026-12-25), 756 games. Raw unique tickers = 68,639 and ET dates = 25, so the 15+ date and 23k+ leg full-F3 gate = **True**.
- ET `slate_date` = `timezone('America/New_York', game_start_utc)`; NBA box dates = UTC `date` converted to `America/New_York`. No raw UTC `[:10]` slicing was used.
- Real Kalshi bids/asks only in ROI/EDGE claims. `price_source=translated_main_fair` / synthetic fair==ask rows used in ROI/EDGE claims: **0**.
- Strata: 18 Dec-2026 ET slates are the strictly OOS walk-forward test set. Discrete PMF dispersion/zero-inflation is fit on earlier ET slates/seasons (NBA 2023-24..2025-26; NBA steals/blocks box dates <=2026-11-30, >=14 ET dates; NFL receptions 2020-2024). No F3 slate enters the PMF fit.

## 2. Exact discrete PMF boundary audit by stat family

For a NO leg on inclusive `N+` (Kalshi `strike_type=greater`, `floor_strike=N-0.5`), the NO leg wins iff `X <= N-1`; the boundary atom `P(X=N)` is a NO loss. Table below reports OOS empirical, NB2, ZINB, and continuous Gaussian approximations at relevant integer boundaries.

| Family | OOS n | mean | var | k | empirical P(X=k) | NB2 P(X=k) | ZINB P(X=k) | empirical P(X>=k) | Gauss CC P(X>=k) | Gauss no-CC P(X>=k) | mass share of tail |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA 3PT | 3350 | 1.238 | 2.237 | 1 | 0.2313 | 0.2490 | 0.2490 | 0.5693 | 0.6030 | 0.4669 | 0.406 |
| NBA 3PT | 3350 | 1.238 | 2.237 | 2 | 0.1612 | 0.1503 | 0.1503 | 0.3379 | 0.3522 | 0.2583 | 0.477 |
| NBA 3PT | 3350 | 1.238 | 2.237 | 3 | 0.0913 | 0.0839 | 0.0839 | 0.1767 | 0.1844 | 0.1284 | 0.517 |
| NBA 3PT | 3350 | 1.238 | 2.237 | 4 | 0.0454 | 0.0440 | 0.0440 | 0.0854 | 0.0874 | 0.0582 | 0.531 |
| NBA 3PT | 3350 | 1.238 | 2.237 | 5 | 0.0221 | 0.0220 | 0.0220 | 0.0400 | 0.0379 | 0.0243 | 0.552 |
| NBA AST | 3350 | 2.425 | 6.465 | 1 | 0.2000 | 0.2235 | 0.2235 | 0.7475 | 0.7729 | 0.6633 | 0.268 |
| NBA AST | 3350 | 2.425 | 6.465 | 2 | 0.1716 | 0.1686 | 0.1686 | 0.5475 | 0.5581 | 0.4634 | 0.314 |
| NBA AST | 3350 | 2.425 | 6.465 | 3 | 0.1221 | 0.1173 | 0.1173 | 0.3758 | 0.3817 | 0.3132 | 0.325 |
| NBA AST | 3350 | 2.425 | 6.465 | 4 | 0.0887 | 0.0795 | 0.0795 | 0.2537 | 0.2567 | 0.2105 | 0.349 |
| NBA AST | 3350 | 2.425 | 6.465 | 6 | 0.0403 | 0.0366 | 0.0366 | 0.1203 | 0.1169 | 0.0962 | 0.335 |
| NBA STL | 3350 | 0.752 | 0.962 | 1 | 0.2994 | 0.2618 | 0.2618 | 0.4836 | 0.5360 | 0.3490 | 0.619 |
| NBA STL | 3350 | 0.752 | 0.962 | 2 | 0.1257 | 0.1076 | 0.1076 | 0.1842 | 0.2116 | 0.1212 | 0.682 |
| NBA STL | 3350 | 0.752 | 0.962 | 3 | 0.0397 | 0.0427 | 0.0427 | 0.0585 | 0.0663 | 0.0351 | 0.679 |
| NBA STL | 3350 | 0.752 | 0.962 | 4 | 0.0131 | 0.0169 | 0.0169 | 0.0188 | 0.0182 | 0.0093 | 0.698 |
| NBA BLK | 3350 | 0.445 | 0.636 | 1 | 0.2257 | 0.1918 | 0.1918 | 0.3146 | 0.3741 | 0.1962 | 0.717 |
| NBA BLK | 3350 | 0.445 | 0.636 | 2 | 0.0615 | 0.0598 | 0.0598 | 0.0890 | 0.1045 | 0.0561 | 0.691 |
| NBA BLK | 3350 | 0.445 | 0.636 | 3 | 0.0200 | 0.0211 | 0.0211 | 0.0275 | 0.0301 | 0.0163 | 0.728 |
| NFL REC | 32216 | 0.610 | 2.340 | 1 | 0.0657 | 0.0969 | 0.0961 | 0.2086 | 0.2240 | 0.1747 | 0.315 |
| NFL REC | 32216 | 0.610 | 2.340 | 2 | 0.0457 | 0.0452 | 0.0448 | 0.1428 | 0.1459 | 0.1213 | 0.320 |
| NFL REC | 32216 | 0.610 | 2.340 | 3 | 0.0340 | 0.0305 | 0.0302 | 0.0972 | 0.1005 | 0.0831 | 0.350 |
| NFL REC | 32216 | 0.610 | 2.340 | 4 | 0.0227 | 0.0208 | 0.0207 | 0.0631 | 0.0684 | 0.0562 | 0.359 |
| NFL REC | 32216 | 0.610 | 2.340 | 5 | 0.0157 | 0.0142 | 0.0140 | 0.0405 | 0.0459 | 0.0374 | 0.389 |
| NFL REC | 32216 | 0.610 | 2.340 | 6 | 0.0099 | 0.0096 | 0.0095 | 0.0247 | 0.0303 | 0.0244 | 0.402 |
| NBA REB (supp.) | 3350 | 3.965 | 10.867 | 2 | 0.1475 | 0.1545 | 0.1545 | 0.7496 | 0.7552 | 0.6838 | 0.197 |
| NBA REB (supp.) | 3350 | 3.965 | 10.867 | 4 | 0.1128 | 0.1145 | 0.1145 | 0.4648 | 0.4741 | 0.4121 | 0.243 |
| NBA REB (supp.) | 3350 | 3.965 | 10.867 | 6 | 0.0615 | 0.0673 | 0.0673 | 0.2507 | 0.2606 | 0.2218 | 0.245 |
| NBA REB (supp.) | 3350 | 3.965 | 10.867 | 8 | 0.0379 | 0.0363 | 0.0363 | 0.1403 | 0.1354 | 0.1147 | 0.270 |

**Fit parameters (training):** tpm: alpha=0.1160, zinb_pi=0.0000, n_train=16775; ast: alpha=0.0879, zinb_pi=0.0000, n_train=17690; reb: alpha=0.0913, zinb_pi=0.0000, n_train=18618; pts: alpha=0.2389, zinb_pi=0.0182, n_train=18832; stl: alpha=0.3727, zinb_pi=0.0000, n_train=6222; blk: alpha=0.5170, zinb_pi=0.0000, n_train=6222; rec: alpha=0.1776, zinb_pi=0.0089, n_train=85065.

**Reading:** integer point mass at inclusive boundaries is material (e.g., NBA 3PT P(X=k) at k=1..4 and NFL receptions at k=1..5; mass share of the tail is 20–45%). A Gaussian without continuity correction systematically underestimates `P(X>=k)` for small k, while NB2/ZINB and a continuity-corrected Gaussian are close. The live Dec-2026 model_p on NO legs, however, is already near/above the exact discrete NO probability (see §3); the hazard is the *mechanical* `p - P(X=k)` subtraction, not a lack of point mass in the data.

## 3. Inclusive-boundary NO penalty: OOS evaluation (real Kalshi asks)

Variants: `raw_model_p` = live side model probability; `pen_Peq_NB2` = `p - P_NB2(X=N)`; `pen_Peq_ZINB`; `exact_discrete_NB2` = `1 - P_NB2(X>=N)`; threshold variants subtract `P(X=N)` only when `P(X=N) >= tau`. Improvements are row-level paired differences; 95% CIs are game-clustered bootstrap (B=5000). Positive d_Brier/d_LogLoss means penalized is better; positive d_EV means penalized has higher after-fee EV.

| Scope | n (games) | hit | mean p | mean ask | mean P(X=N) | Variant | Brier | LogLoss | After-fee EV | d_Brier 95% CI | d_EV 95% CI |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | raw_model_p | 0.1307 | 0.4217 | -0.03425 | [+0.00000, +0.00000] | [+0.00000, +0.00000] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_Peq_NB2 | 0.1417 | 0.4499 | -0.11929 | [-0.01365, -0.00818] | [-0.08612, -0.08394] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_Peq_ZINB | 0.1417 | 0.4499 | -0.11929 | [-0.01365, -0.00818] | [-0.08612, -0.08394] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | exact_discrete_NB2 | 0.1304 | 0.4228 | -0.02803 | [-0.00093, +0.00159] | [+0.00406, +0.00842] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_tau_0.05 | 0.1413 | 0.4477 | -0.11139 | [-0.01318, -0.00790] | [-0.07851, -0.07574] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_tau_0.10 | 0.1381 | 0.4372 | -0.07969 | [-0.00940, -0.00514] | [-0.04695, -0.04392] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_tau_0.15 | 0.1342 | 0.4288 | -0.04985 | [-0.00492, -0.00199] | [-0.01702, -0.01424] |
| pooled_evaluable | 4198 (113) | 0.837 | 0.826 | 0.846 | 0.085 | pen_tau_0.20 | 0.1314 | 0.4229 | -0.03761 | [-0.00148, +0.00018] | [-0.00414, -0.00261] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | raw_model_p | 0.1326 | 0.4266 | -0.03364 | [+0.00000, +0.00000] | [+0.00000, +0.00000] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_Peq_NB2 | 0.1452 | 0.4587 | -0.12811 | [-0.01620, -0.00880] | [-0.09582, -0.09308] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_Peq_ZINB | 0.1452 | 0.4587 | -0.12811 | [-0.01620, -0.00880] | [-0.09582, -0.09308] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | exact_discrete_NB2 | 0.1326 | 0.4293 | -0.02912 | [-0.00136, +0.00150] | [+0.00232, +0.00677] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_tau_0.05 | 0.1450 | 0.4578 | -0.12185 | [-0.01593, -0.00873] | [-0.08987, -0.08652] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_tau_0.10 | 0.1417 | 0.4461 | -0.09188 | [-0.01207, -0.00597] | [-0.06010, -0.05633] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_tau_0.15 | 0.1374 | 0.4364 | -0.05763 | [-0.00722, -0.00220] | [-0.02616, -0.02192] |
| 3PT | 2443 (109) | 0.833 | 0.824 | 0.844 | 0.094 | pen_tau_0.20 | 0.1333 | 0.4279 | -0.03860 | [-0.00206, +0.00065] | [-0.00624, -0.00369] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | raw_model_p | 0.1282 | 0.4149 | -0.03549 | [+0.00000, +0.00000] | [+0.00000, +0.00000] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_Peq_NB2 | 0.1371 | 0.4383 | -0.10750 | [-0.01215, -0.00554] | [-0.07334, -0.07072] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_Peq_ZINB | 0.1371 | 0.4383 | -0.10750 | [-0.01215, -0.00554] | [-0.07334, -0.07072] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | exact_discrete_NB2 | 0.1276 | 0.4145 | -0.02647 | [-0.00161, +0.00279] | [+0.00574, +0.01235] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_tau_0.05 | 0.1364 | 0.4345 | -0.09735 | [-0.01141, -0.00487] | [-0.06360, -0.06021] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_tau_0.10 | 0.1330 | 0.4250 | -0.06336 | [-0.00735, -0.00239] | [-0.02999, -0.02569] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_tau_0.15 | 0.1299 | 0.4183 | -0.03944 | [-0.00291, -0.00053] | [-0.00527, -0.00267] |
| AST | 1736 (109) | 0.841 | 0.827 | 0.849 | 0.072 | pen_tau_0.20 | 0.1288 | 0.4161 | -0.03663 | [-0.00133, +0.00014] | [-0.00188, -0.00051] |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | raw_model_p | 0.1743 | 0.5652 | -0.01000 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_Peq_NB2 | 0.1777 | 0.5554 | -0.10420 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_Peq_ZINB | 0.1777 | 0.5554 | -0.10420 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | exact_discrete_NB2 | 0.1860 | 0.6003 | -0.06663 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_tau_0.05 | 0.1777 | 0.5554 | -0.10420 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_tau_0.10 | 0.1836 | 0.5947 | -0.03354 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_tau_0.15 | 0.1743 | 0.5652 | -0.01000 | n/a | n/a |
| STL+BLK_dec25 | 5 (2) | 0.800 | 0.882 | 0.882 | 0.094 | pen_tau_0.20 | 0.1743 | 0.5652 | -0.01000 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | raw_model_p | 0.1076 | 0.3370 | +0.00396 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_Peq_NB2 | 0.0976 | 0.3209 | -0.04796 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_Peq_ZINB | 0.0977 | 0.3209 | -0.04750 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | exact_discrete_NB2 | 0.0857 | 0.2715 | -0.01740 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_tau_0.05 | 0.0945 | 0.3009 | -0.02964 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_tau_0.10 | 0.1076 | 0.3370 | +0.00396 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_tau_0.15 | 0.1076 | 0.3370 | +0.00396 | n/a | n/a |
| REC_dec25 | 14 (2) | 0.857 | 0.906 | 0.891 | 0.052 | pen_tau_0.20 | 0.1076 | 0.3370 | +0.00396 | n/a | n/a |

**Dec 16 steals/blocks real-ask audit (not in raw-vs-penalty Brier/EV gate):** n=70, games=13, hit=0.943, mean ask=0.908, mean P(X=N)=0.0371, p_model available=0 (fs_parlay_forward_legs f_p_model is null; used for boundary/ask audit only).

**Penalty gate (specified `P(X=k)` subtraction): `False`.** Pooled d_Brier CI [-0.01365, -0.00818], d_LogLoss CI [-0.03569, -0.02044], d_EV CI [-0.08612, -0.08394]. **Exact discrete NB2 replacement EV check:** pooled d_EV CI [+0.00406, +0.00842], d_Brier CI [-0.00093, +0.00159]. The specified penalty fails: subtracting the boundary atom over-penalizes an already-calibrated/slightly-conservative live NO probability. The exact discrete replacement raises model EV slightly (pooled CI above 0) but leaves Brier/log-loss CIs spanning 0 and after-fee EV still negative; it is not a standalone profitable edge.

## 4. Walk-forward OOS ladder simulation (18 ET slates)

Candidate pool per slate: real Kalshi ask >= 0.8, p_side >= 0.8, p_side < 0.995, spread <= 0.05. One leg per ticker, per-ticket one leg per player, cap each leg to <= M tickets, per-ticket max same-game leg share, slate max same-game leg share. Portfolio = 10/15/20/25-pick tickets, $5 each (4 tickets, $20/slate), bankroll <redacted> for log-wealth. Total candidate legs=14,619 across 18 dates (min 276, max 1717 per slate).

| Arm | Model P(>=1) | Model E[logW] | Exp ROI (gross) | Max single-leg kill | Realized slate hit | Realized tickets hit | Realized P&L ($5x4) | Realized ROI after fee | Realized E[logW] | Mean leg p | Mean leg ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0.8855 | 4.6993 | +55.50% | 4.00 | 0.889 | 3.17 | +11.28 | +50.12% | 4.7002 | 0.986 | 0.963 |
| capped_M1 | 0.9857 | 4.7759 | +109.46% | 1.00 | 0.833 | 1.72 | -2.40 | -16.87% | 4.5711 | 0.970 | 0.939 |
| capped_M2 | 0.9593 | 4.8398 | +156.20% | 2.00 | 0.833 | 2.22 | +10.00 | +41.99% | 4.6741 | 0.978 | 0.939 |
| capped_M3 | 0.9381 | 4.8574 | +167.58% | 3.00 | 0.833 | 2.28 | +10.44 | +44.05% | 4.6787 | 0.981 | 0.939 |
| capped_pen_M1 | 0.9855 | 4.7752 | +109.03% | 1.00 | 0.833 | 1.72 | -2.40 | -16.86% | 4.5711 | 0.970 | 0.939 |
| capped_pen_M2 | 0.9593 | 4.8396 | +156.11% | 2.00 | 0.833 | 2.22 | +10.00 | +41.99% | 4.6741 | 0.978 | 0.939 |
| capped_pen_M2_tau0.1 | 0.9593 | 4.8398 | +156.20% | 2.00 | 0.833 | 2.22 | +10.00 | +41.99% | 4.6741 | 0.978 | 0.939 |
| capped_pen_M2_tau0.15 | 0.9593 | 4.8398 | +156.20% | 2.00 | 0.833 | 2.22 | +10.00 | +41.99% | 4.6741 | 0.978 | 0.939 |

**Slate-clustered 95% bootstrap lifts (5000 slate resamples):**

| Lift | Metric | Mean lift | 95% CI | P(lift>0) | Kill reduction |
|---|---|---:|---|---:|---:|
| capped_M1_vs_baseline | p_ge1 | +0.10023 | [+0.08905, +0.12028] | 1.000 | +75.00% |
| capped_M1_vs_baseline | expected_log_wealth | +0.07660 | [+0.02779, +0.12891] | 1.000 | +75.00% |
| capped_M1_vs_baseline | realized_slate_hit | -0.05556 | [-0.16667, +0.00000] | 0.000 | +75.00% |
| capped_M1_vs_baseline | realized_pnl | -13.67779 | [-21.11339, -6.40403] | 0.000 | +75.00% |
| capped_M1_vs_baseline | realized_roi_after_fee | -0.66990 | [-1.01814, -0.32035] | 0.000 | +75.00% |
| capped_M1_vs_baseline | realized_log_wealth | -0.12910 | [-0.19953, -0.06258] | 0.000 | +75.00% |
| capped_M2_vs_baseline | p_ge1 | +0.07383 | [+0.06684, +0.08378] | 1.000 | +50.00% |
| capped_M2_vs_baseline | expected_log_wealth | +0.14046 | [+0.08958, +0.19582] | 1.000 | +50.00% |
| capped_M2_vs_baseline | realized_slate_hit | -0.05556 | [-0.16667, +0.00000] | 0.000 | +50.00% |
| capped_M2_vs_baseline | realized_pnl | -1.27187 | [-12.11634, +10.76905] | 0.409 | +50.00% |
| capped_M2_vs_baseline | realized_roi_after_fee | -0.08132 | [-0.59729, +0.48342] | 0.375 | +50.00% |
| capped_M2_vs_baseline | realized_log_wealth | -0.02607 | [-0.11648, +0.06993] | 0.276 | +50.00% |
| capped_M3_vs_baseline | p_ge1 | +0.05265 | [+0.04761, +0.05847] | 1.000 | +25.00% |
| capped_M3_vs_baseline | expected_log_wealth | +0.15803 | [+0.11073, +0.20981] | 1.000 | +25.00% |
| capped_M3_vs_baseline | realized_slate_hit | -0.05556 | [-0.16667, +0.00000] | 0.000 | +25.00% |
| capped_M3_vs_baseline | realized_pnl | -0.83203 | [-11.02997, +10.95074] | 0.431 | +25.00% |
| capped_M3_vs_baseline | realized_roi_after_fee | -0.06067 | [-0.54662, +0.48329] | 0.394 | +25.00% |
| capped_M3_vs_baseline | realized_log_wealth | -0.02149 | [-0.10690, +0.06936] | 0.301 | +25.00% |
| capped_pen_M2_vs_baseline | p_ge1 | +0.07382 | [+0.06684, +0.08376] | 1.000 | +50.00% |
| capped_pen_M2_vs_baseline | expected_log_wealth | +0.14030 | [+0.08926, +0.19582] | 1.000 | +50.00% |
| capped_pen_M2_vs_baseline | realized_slate_hit | -0.05556 | [-0.16667, +0.00000] | 0.000 | +50.00% |
| capped_pen_M2_vs_baseline | realized_pnl | -1.27187 | [-12.11634, +10.76905] | 0.409 | +50.00% |
| capped_pen_M2_vs_baseline | realized_roi_after_fee | -0.08124 | [-0.59713, +0.48342] | 0.375 | +50.00% |
| capped_pen_M2_vs_baseline | realized_log_wealth | -0.02607 | [-0.11648, +0.06993] | 0.276 | +50.00% |

**Ladder gate (model-expected P(>=1)/E[logW] + >=50% kill cut): `True`.** **Realized-outcome gate: `False`.** The model-expected gate passes for M=2 (and M=1); the realized P&L/ROI lift is not statistically supported in this 18-slate sample (CI spans 0; M=1 is significantly worse on realized ROI), so the cap is a risk-control improvement, not a proven realized-ROI edge.

**Cap parameter grid (top rows; kill reduction vs baseline max kill 4):**

| M | max_game_ticket_frac | max_game_slate_frac | slates | Model P(>=1) | Model E[logW] | Mean max kill | Kill reduction | Realized slate hit | Realized ROI |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.40 | 0.20 | 18 | 0.9857 | 4.7761 | 1.00 | +75.00% | 0.833 | -12.01% |
| 1 | 0.30 | 0.20 | 18 | 0.9857 | 4.7761 | 1.00 | +75.00% | 0.833 | -12.08% |
| 1 | 0.40 | 0.30 | 18 | 0.9857 | 4.7759 | 1.00 | +75.00% | 0.833 | -12.01% |
| 1 | 0.30 | 0.30 | 18 | 0.9857 | 4.7759 | 1.00 | +75.00% | 0.833 | -12.08% |
| 2 | 0.40 | 0.30 | 18 | 0.9593 | 4.8401 | 2.00 | +50.00% | 0.833 | +50.02% |
| 2 | 0.30 | 0.30 | 18 | 0.9594 | 4.8395 | 2.00 | +50.00% | 0.833 | +49.26% |
| 2 | 0.40 | 0.20 | 18 | 0.9601 | 4.8387 | 2.00 | +50.00% | 0.833 | +38.55% |
| 2 | 0.30 | 0.20 | 18 | 0.9600 | 4.8383 | 2.00 | +50.00% | 0.833 | +50.79% |
| 3 | 0.30 | 0.30 | 18 | 0.9383 | 4.8581 | 3.00 | +25.00% | 0.833 | +52.53% |
| 3 | 0.40 | 0.30 | 18 | 0.9383 | 4.8580 | 3.00 | +25.00% | 0.833 | +52.32% |
| 3 | 0.30 | 0.20 | 18 | 0.9371 | 4.8578 | 3.00 | +25.00% | 0.833 | +42.47% |
| 3 | 0.40 | 0.20 | 18 | 0.9370 | 4.8561 | 3.00 | +25.00% | 0.833 | +41.56% |

**Optimal cap parameters (grid, subject to >=50% kill reduction):** M=2 tickets/leg, max_game_ticket_frac=0.40, max_game_slate_frac=0.30. The grid is nearly flat around M=2; the pre-registered gate default M=2, ticket_frac=0.40, slate_frac=0.25 differs by <0.0005 model E[logW] and also passes. Point-mass penalty threshold default tau=0.05 (tested tau=0.05/0.10/0.15/0.20; the penalty arm is essentially identical to capped because high-p candidate NO legs sit on high thresholds with P(X=N) ~0.05-0.08 and the specified P(X=k) penalty is not supported by OOS calibration).

## 5. Dec 25, 2026 counterfactual replay

From `data/real_kalshi_combos.jsonl` final `leg_grades` plus the three cashed-out tickets' correction rows: **28 tickets, 849 leg slots, 843 non-void, 754 hits, 89 misses, 6 void** — matches `dec25_final_postmortem.md` exactly.

**Cross-ticket single-leg exposure / kills (actual Dec 25 tickets):**

| Ticker | Side | Series | Tickets exposed | Tickets killed | Capped kills (M=2) | Kills bounded away |
|---|---|---|---:|---:|---:|---:|
| KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8 | yes | KXNBAREBPROT | 10 | 10 | 2 | 8 |
| KXNBAREB-26DEC25DENGSW-DENDJONES5-8 | no | KXNBAREB | 8 | 8 | 2 | 6 |
| KXNBA3PT-26DEC25OKCMIN-OKCKWILLIAMSSF-1 | yes | KXNBA3PT | 4 | 4 | 2 | 2 |
| KXNBAPTS-26DEC25DENGSW-GSWCBASSEY28-5 | yes | KXNBAPTS | 4 | 4 | 2 | 2 |
| KXNBAPTS-26DEC25OKCMIN-OKCBSTIRTZ14-5 | yes | KXNBAPTS | 4 | 4 | 2 | 2 |
| KXNBAPTSPROT-26DEC25OKCMIN-OKCKWILLIAMSSF-5 | yes | KXNBAPTSPROT | 4 | 4 | 2 | 2 |
| KXNBA3PT-26DEC25OKCMIN-OKCBSTIRTZ14-1 | yes | KXNBA3PT | 3 | 3 | 2 | 1 |
| KXNBA3PTPROT-26DEC25MIABOS-MIAKTHOMPSON11-2 | yes | KXNBA3PTPROT | 3 | 3 | 2 | 1 |
| KXNBA3PTPROT-26DEC25OKCMIN-OKCBSTIRTZ14-1 | yes | KXNBA3PTPROT | 3 | 3 | 2 | 1 |
| KXNBAAST-26DEC25OKCMIN-OKCAMARA15-2 | yes | KXNBAAST | 3 | 3 | 2 | 1 |
| KXNBAASTPROT-26DEC25MIABOS-MIADMITCHELL2-4 | yes | KXNBAASTPROT | 3 | 3 | 2 | 1 |
| KXNBAPRA-26DEC25OKCMIN-OKCBSTIRTZ14-10 | yes | KXNBAPRA | 3 | 3 | 2 | 1 |
| KXNBAPRAPROT-26DEC25MIABOS-MIAKTHOMPSON11-10 | yes | KXNBAPRAPROT | 3 | 3 | 2 | 1 |
| KXNBAPTS-26DEC25OKCMIN-OKCKWILLIAMSSF-5 | yes | KXNBAPTS | 3 | 3 | 2 | 1 |
| KXNBAPTSPROT-26DEC25OKCMIN-OKCBSTIRTZ14-5 | yes | KXNBAPTSPROT | 3 | 3 | 2 | 1 |

**Key post-mortem killers recovered:**
- **Giannis 8+ REB YES**: exposed on 10 tickets, killed 10; a cap of M=2 bounds this to at most 2 tickets (8 exposures removed).
- **DJJ 8+ REB NO**: exposed on 8 tickets, killed 8; a cap of M=2 bounds this to at most 2 tickets (6 exposures removed).
- **DJJ 3+ STL NO**: exposed on 3 tickets, killed 3; a cap of M=2 bounds this to at most 2 tickets (1 exposures removed).
- **Jokic 14+ AST NO**: exposed on 2 tickets, killed 2; a cap of M=2 bounds this to at most 2 tickets (0 exposures removed).
- **JSN 9+ REC NO**: exposed on 3 tickets, killed 3; a cap of M=2 bounds this to at most 2 tickets (1 exposures removed).

**Counterfactual 10/15/20/25-pick ladder on the actual Dec 25 ticket-leg pool:**

Unique bot/manual legs with a real side ask and model probability: 260 (filters p>=0.75, ask>=0.7).
| Arm | Model P(>=1) | Model E[logW] | Max single-leg kill | Realized tickets hit | Realized P&L | Realized ROI |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0.8348 | 4.6941 | 4 | 4 | +35.69 | +178.45% |
| capped_M1 | 0.9350 | 4.6369 | 1 | 2 | +0.56 | +2.78% |
| capped_M2 | 0.8960 | 4.6735 | 2 | 2 | -1.92 | -9.62% |
| capped_pen_M2 | 0.8960 | 4.6735 | 2 | 2 | -1.92 | -9.62% |

**Counterfactual on the F3 Dec 25 slate candidate pool (same rules as §4):**

| Arm | Model P(>=1) | Model E[logW] | Max killer | Realized tickets hit | Realized P&L | Realized ROI |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0.5897 | 4.5973 | 4 | 4 | +39.03 | +195.14% |
| capped_M1 | 0.8531 | 4.5892 | 1 | 1 | -10.20 | -50.99% |
| capped_M2 | 0.7358 | 4.5971 | 2 | 2 | +2.89 | +14.43% |
| capped_pen_M2 | 0.7356 | 4.5943 | 2 | 2 | +2.89 | +14.43% |

**Reading:** the actual Dec 25 killer concentration is exactly the failure mode in the postmortem: Giannis 8+ REB YES was on 10 tickets (10 killed), DJJ 8+ REB NO on 8 (8 killed), DJJ 3+ STL NO on the 3 cashed-out 45/45/50 tickets (3 killed). An exposure cap M=2 structurally bounds each leg to at most 2 tickets, removing 8, 6 and 1 ticket exposures respectively. The counterfactual ladder on the actual leg pool also shows lower concentration/kill exposure; realized P&L remains sensitive to which boundaries hit.

## 6. Maker fill-conditional adverse-selection diagnostic (CoS-064 guardrail 3)

Ran `maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (spread<=0.05; raw `shadow_quotes.db` is absent and was not opened): rows=9989, dates=10 (2026-12-08..2026-12-21), games=435.
- Fill at bid L: fill rate=0.1261, y_fill=0.5270 vs y_unfilled=0.5026 (y_all=0.5057; fill-minus-all=+0.0213, 95% game-clustered CI [-0.0173, +0.0546]; fill-minus-unfilled=+0.0244), roi_fill_ceil=-0.0097, roi_fill_ceil_07=-0.0228.
- Fill at bid+1c passive: fill rate=0.2511, y_fill=0.5104, fill-minus-all=+0.0047, roi_fill_ceil=-0.0178, roi_fill_ceil_07=-0.0289.
- Low-count NBA props subset (n=5536): fill at bid L rate=0.1223, y_fill=0.5362, fill-minus-all=+0.0358, roi_fill_ceil=-0.0361, roi_fill_ceil_07=-0.0470.
- No maker-ROI/EDGE claim is made anywhere in this study; the maker simulation is a required adverse-selection guardrail diagnostic only. All ladder/single-leg ROI/EV numbers above are taker real-Kalshi-ask (exact ceil taker fee).

## 7. Gate assessment & limitations

- **Ladder gate (expected metrics + kill cut >=50%): `True`.** M=2: Model P(>=1) lift +0.0738 (95% CI [+0.06684, +0.08378]); expected log-wealth lift +0.1405 (95% CI [+0.08958, +0.19582]); worst-case single-leg kill 4 -> 2 (+50.00% reduction). Realized slate-hit lift -0.0556 (CI [-0.16667, +0.00000]); realized ROI after-fee lift -0.0813 (CI [-0.59729, +0.48342]) — not statistically supported.
- **Penalty gate (specified P(X=k) subtraction): `False`.** It worsens Brier/log-loss/EV with game-clustered CIs below 0. Exact discrete NB2 replacement improves model after-fee EV (CI above 0) but not Brier/log-loss and remains negative EV after fees; reported as a calibration diagnostic, not a standalone edge.
- **Overall:** `EDGE / PROMOTE` — Exposure-capped submodular ladder (M=2, max same-game ticket share 0.40, slate share 0.25) passes the expected-metric gate (model P(>=1) and E[logW] lifts have slate-clustered 95% CIs above 0; worst-case single-leg kill 4->2, -50%). The specified P(X=k) NO penalty fails (worsens Brier/log-loss/EV); exact discrete NB2 replacement improves model EV only. Realized P&L/ROI lift is not statistically supported in this 18-slate sample; promote as risk-control architecture, not realized-ROI edge.
- **Limitations:** (1) F3 model-priced panel excludes protected-series legs (`KXNBAREBPROT` etc.) and NFL props that are not in quote_time_log; Dec 25 actual replay supplements this with real_kalshi_combos leg_grades. (2) F3 walk-forward uses model_p as the probability model; the realized 18-slate sample is small (18 slate clusters), so realized ROI CIs are wide. (3) Leg outcomes are treated as independent in the exact shared-leg inclusion-exclusion; same-game/cross-player correlation (CLA-002 priors) is not added to the model-expected metrics, which likely makes both arms' P(>=1) slightly optimistic. (4) f_p_model is null for the Dec 16 steals/blocks rows, so those legs are used for PMF/ask audit only. (5) No maker-priced ROI/EDGE claim is made; maker adverse-selection diagnostic is reported separately.

## 8. Reproducibility

- Script: `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.py`
- JSON metrics/params: `research/freebuff_runs/fbq704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.json`
- Inputs: `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_parlay_forward_legs.parquet`, `data/real_kalshi_combos.jsonl`, `data/raw/nba_v2/box/*.json` + `data/raw/nba_box/*.json`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (maker diagnostic), `research/results_grading/dec25_final_postmortem.md` (reference), `research/claude_architect/reports/CLA-002_copula_correlation_spec.md` (correlation/ET conventions).
