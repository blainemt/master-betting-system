# GH-035: Reuse weijianzhg/edgeforager evidence-gated verification

## Verdict

**NO EDGE** (confidence: moderate-high). EGV rows clearing every promotion gate on executable-price folds: 0; EGV rows with BH q<=0.05 and ROI>0: 0 (0 on executable-price folds); EGV rows with date-CI strictly negative (n>=50, >=10 dates): 1 (1 executable); calibration improvements vs analyst with dBrier CI<0: 5; interventions beating the market baseline with dBrier CI<0: 2; interventions beating BOTH baselines on the same fold: 0; secondary BH<=0.05: 7; F3 Dec-2026 coverage gate: True.
- negative-CI EGV row: `kalshi_panel_t60_dec2026` / `egv_sign` n=1,813 dates=14 ROI -3.09% date-CI [-6.71%, -0.73%].
- No intervention beats the analyst AND the market on the same fold: every vs-analyst gain occurs on folds where the analyst itself is worse than the market, so the gain is explained by falling back to the market baseline.

## Headline findings

- **Real Kalshi T-60 (fold B)**: the analyst fee'd-edge gate returns ROI -4.44% on n=4,192 / 15 dates (date-CI [-8.23%, -1.74%], BH q=0.9950), and the EGV-corroborated gate (`egv_sign`) returns ROI -3.09% on n=1,813 / 14 dates (date-CI [-6.71%, -0.73%], BH q=0.9950): independent corroboration does not rescue the analyst's post-fee selection.
- The only positive gated point estimate on an executable-price fold is `corr_legs` `egv_sign`, which returns ROI 5.59% on n=214 / 14 dates (date-CI [-6.45%, 20.24%], BH q=0.9950) -> not distinguishable from zero.
- `reviewer_only` confirms the port's design constraint: a reviewer anchored to the market reference essentially never clears ask+fee alone (n=0, 0, 449 rows on the two season folds and fold B; fold B ROI 1.21%), so the reviewer's role must be corroboration, not independent pricing.
- Calibration: demote/shrink beat the analyst on fold B and fold C (dBrier -0.0037 / -0.0054, BH q=0.005) but are *worse* than the market there (+0.0024 / +0.0021): the gain is a fallback to market, not gate skill. No fold has an intervention beating both baselines simultaneously.
- Joint probabilities stay overconfident: Dabble slips overstate by 0.12pp (analyst) vs 0.06pp (demoted), and EGV-filtered Kalshi top-3 bundles overstate by 10.82pp vs 3.96pp for the unfiltered baseline -- filtering to corroborated, higher-probability legs makes the multiplicative overconfidence worse, not better.

## What was ported (EdgeForager, Apache-2.0)

| EdgeForager source | Ported into this study |
|---|---|
| `config/ideas/small-gap.json` (`min_net_bps`, lookback) | cost-aware minimum-net-edge rule: a side only fires if fee'd net edge >= max(empirical threshold, 0) |
| `config/dex-calibration.json` (`nearest_rank_quantile`) | thresholds tau_A / tau_R are nearest-rank quantiles of the **training-window** fee'd net-edge distribution (q in [0.9, 0.95, 0.99]), never a hardcoded constant |
| ARCHITECTURE.md + `docs/validation.md` (analyst in OpenShell B; independent rules worker + reviewer in C; alert only when both agree; never trades) | independent reviewer = logistic regression fit only on strictly-earlier data with market-structure features (zero analyst columns); the gate fires only when the analyst clears its empirical fee'd-edge threshold AND the reviewer independently corroborates the same side (direction agreement vs the market reference plus a nearest-rank magnitude threshold) |

## Data, folds and guardrails

- Season folds (`fs_parlay_oos_*`): 264,411 side rows (both sides priced where the dataset carries `ask_no`; NCAAB has no `ask_no` and is over-side only), test seasons ['2024-25', '2025-26']; reviewer fit on `fs_parlay_base_*` earlier seasons (382,561 rows); thresholds from the first 35% of in-season dates (chronological).
- Fold B **real Kalshi** T-60 (`panel_entries.parquet`): 49,022 rows, 18 ET dates ['2026-12-03', '2026-12-25']; expanding walk-forward (15 refits; per test date the reviewer is fit on the earlier ~70% of strictly-prior ET dates and the thresholds are calibrated on the later ~30%); cent-tick rate 1.0.
- Fold C leg panel (`corr_legs.parquet`): 57,986 rows, 43 dates ['2026-11-01', '2026-12-16']; reviewer fit <=2026-11-16, thresholds 2026-11-17..27, test Dec-01..16; cent-tick rate 1.0.
- Fold D Dabble (`dabble_hedge_legs.csv`): 570 analyst-priced legs / 38 slips; the archive era carries no Dabble decimal prices, so the reviewer is fit on archive-era rows <=2026-11-29 (price optional, imputed), thresholds come from the priced window 2026-11-30..12-04 and the test window is Dec 07 - 11 (2026-11-28/29 excluded from fit and eval).
- F3 Dec-2026 coverage (`quote_time_log` + `results.jsonl`, ET game dates, cutoff 2026-12-26): 32,217 joined legs over 21 ET dates from 615 quote files (post-cutoff ticker lines skipped before result parse: 2687) -> gate=**True** (>=15 dates and >=23,000 legs).
- Guardrails: SQLite opened=False, bets=False, APIs=False, synthetic-ask ROI rows=0, translated_main_fair=0, UTC raw-slice joins=0, Nov-28/29 in fit=0, Dec-27+ results parsed=0, maker claims=False (taker asks only -> FBQ-400 maker sim not applicable). fs `fair==ask` rate = 0.0 (zero synthetic-ask rows).

## Method

Reviewer: logistic regression on market-structure features only (logit of the market reference, line, alt-distance, spread/depth where available, market/series one-hots); fit strictly before each threshold window, and the threshold window is disjoint from and strictly earlier than the test window (so reviewer nets used to calibrate thresholds are out-of-sample for the reviewer). Rules layer: ask in (0,1), fee = `ceil(0.07*p*(1-p))` rounded up to the cent, cost = ask + fee, and nearest-rank thresholds on threshold-window fee'd net edges (tau_A, tau_R) plus a nearest-rank magnitude threshold tau_mag on |p_rev - market_ref|. Gate variants: `analyst_only` (analyst fee'd edge >= tau_A), `reviewer_only` (ablation: reviewer must clear ask+fee alone), `egv_sign` (analyst gate + same-direction corroboration), `egv_q90`/`egv_q95` (analyst gate + direction agreement + |p_rev-ref| >= tau_mag); at most one side per leg. Probability interventions: `egv_demote` (keep the analyst probability only when analyst and reviewer agree on direction vs market, else demote to market) and `egv_shrink50`, each scored against the analyst AND against the market baseline.

## Calibration (all eval rows)

| fold | n | dates | analyst Brier | market Brier | reviewer Brier | demote Brier | shrink Brier | dBrier demote (95% CI) | p | agree |
|---|---|---|---|---|---|---|---|---|---|---|
| fs_A1_2024-25 | 76,552 | 130 | 0.24154 | 0.24119 | 0.24118 | 0.24127 | 0.24127 | -0.000267 [-0.000548, 0.000005] | 0.0320 | 52.7% |
| fs_A2_2025-26 | 87,137 | 129 | 0.23689 | 0.23717 | 0.23713 | 0.23691 | 0.23686 | 0.000020 [-0.000083, 0.000134] | 0.6284 | 62.7% |
| kalshi_panel_t60_dec2026 | 41,037 | 15 | 0.13569 | 0.12953 | 0.12948 | 0.13196 | 0.13289 | -0.003724 [-0.004408, -0.003143] | 0.0010 | 44.8% |
| corr_legs_dec2026 | 22,928 | 16 | 0.15783 | 0.15038 | 0.15229 | 0.15247 | 0.15397 | -0.005358 [-0.007081, -0.003600] | 0.0010 | 55.5% |
| dabble_hedge_recent | 154 | 5 | 0.22875 | 0.22383 | 0.24358 | 0.22868 | 0.22814 | -0.000076 [-0.005659, 0.009778] | 0.4765 | 48.7% |

## Selection / fee-adjusted ROI (primary family)

| fold | variant | n | dates | ROI | date 95% CI | game 95% CI | perm p | t(date) | BH q | Holm | selective calib gap |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fs_A1_2024-25 | analyst_only | 1,633 | 19 | -8.40% | [-13.02%, -0.66%] | [-16.73%, -0.89%] | 0.9690 | -0.95 | 0.9950 | 1.0000 | 0.0995 |
| fs_A1_2024-25 | reviewer_only | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| fs_A1_2024-25 | egv_sign | 792 | 14 | -7.92% | [-17.60%, 6.06%] | [-18.62%, 2.40%] | 0.8881 | -0.59 | 0.9950 | 1.0000 | 0.0938 |
| fs_A1_2024-25 | egv_q90 | 2 | 2 | -25.25% | [-100.00%, 47.59%] | [-100.00%, 47.59%] | — | — | — | — | 0.1800 |
| fs_A1_2024-25 | egv_q95 | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| fs_A2_2025-26 | analyst_only | 111 | 40 | -16.69% | [-44.57%, 7.90%] | [-42.47%, 9.33%] | 0.9075 | -2.32 | 0.9950 | 1.0000 | 0.0915 |
| fs_A2_2025-26 | reviewer_only | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| fs_A2_2025-26 | egv_sign | 39 | 22 | 0.85% | [-30.05%, 25.01%] | [-30.50%, 28.49%] | 0.4618 | -0.84 | 0.9950 | 1.0000 | 0.0009 |
| fs_A2_2025-26 | egv_q90 | 3 | 2 | -6.72% | [-100.00%, 32.82%] | [-100.00%, 32.82%] | — | — | — | — | 0.0546 |
| fs_A2_2025-26 | egv_q95 | 2 | 2 | -28.67% | [-100.00%, 30.96%] | [-100.00%, 30.96%] | — | — | — | — | 0.2074 |
| kalshi_panel_t60_dec2026 | analyst_only | 4,192 | 15 | -4.44% | [-8.23%, -1.74%] | [-9.46%, 0.37%] | 0.9950 | -1.69 | 0.9950 | 1.0000 | 0.1428 |
| kalshi_panel_t60_dec2026 | reviewer_only | 449 | 14 | 1.21% | [-13.46%, 16.47%] | [-6.05%, 6.69%] | 0.2949 | 0.85 | 0.9950 | 1.0000 | -0.0495 |
| kalshi_panel_t60_dec2026 | egv_sign | 1,813 | 14 | -3.09% | [-6.71%, -0.73%] | [-7.71%, 1.28%] | 0.9720 | -2.08 | 0.9950 | 1.0000 | 0.1416 |
| kalshi_panel_t60_dec2026 | egv_q90 | 273 | 14 | -2.78% | [-11.24%, 4.52%] | [-12.88%, 7.55%] | 0.7591 | -0.93 | 0.9950 | 1.0000 | 0.1461 |
| kalshi_panel_t60_dec2026 | egv_q95 | 89 | 13 | 0.81% | [-16.10%, 14.15%] | [-16.78%, 20.11%] | 0.4568 | -0.44 | 0.9950 | 1.0000 | 0.1631 |
| corr_legs_dec2026 | analyst_only | 1,659 | 15 | -5.12% | [-12.02%, 2.57%] | [-14.03%, 3.90%] | 0.9250 | -0.76 | 0.9950 | 1.0000 | 0.2155 |
| corr_legs_dec2026 | reviewer_only | 254 | 7 | -3.52% | [-10.98%, 0.80%] | [-11.43%, 5.07%] | 0.8576 | -0.75 | 0.9950 | 1.0000 | -0.0022 |
| corr_legs_dec2026 | egv_sign | 214 | 14 | 5.59% | [-6.45%, 20.24%] | [-9.04%, 19.69%] | 0.1949 | 0.25 | 0.9950 | 1.0000 | 0.1472 |
| corr_legs_dec2026 | egv_q90 | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| corr_legs_dec2026 | egv_q95 | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| dabble_hedge_recent | analyst_only | 22 | 5 | -11.22% | [-29.75%, 36.10%] | [-47.38%, 22.02%] | 0.7221 | 0.16 | 0.9950 | 1.0000 | 0.1590 |
| dabble_hedge_recent | reviewer_only | 23 | 4 | -21.41% | [-83.05%, 1.94%] | [-50.94%, 9.80%] | — | -1.53 | — | — | 0.1117 |
| dabble_hedge_recent | egv_sign | 3 | 2 | -38.88% | [-100.00%, -2.71%] | [-100.00%, 92.31%] | — | — | — | — | 0.2768 |
| dabble_hedge_recent | egv_q90 | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |
| dabble_hedge_recent | egv_q95 | 0 | 0 | — | [—, —] | [—, —] | — | — | — | — | — |

Baselines (no verification gate):

| fold | baseline | n | dates | ROI | date 95% CI | perm p |
|---|---|---|---|---|---|---|
| fs_A1_2024-25 | baseline_topdecile | 7,655 | 124 | -9.02% | [-11.25%, -6.67%] | 1.0000 |
| fs_A1_2024-25 | baseline_all | 76,552 | 130 | -9.10% | [-9.41%, -8.77%] | 1.0000 |
| fs_A2_2025-26 | baseline_topdecile | 8,714 | 128 | -5.26% | [-7.61%, -2.70%] | 1.0000 |
| fs_A2_2025-26 | baseline_all | 87,137 | 129 | -9.47% | [-9.69%, -9.25%] | 1.0000 |
| kalshi_panel_t60_dec2026 | baseline_topdecile | 4,104 | 15 | -4.67% | [-7.86%, -1.82%] | 0.9985 |
| kalshi_panel_t60_dec2026 | baseline_all | 41,037 | 15 | -4.39% | [-4.47%, -4.32%] | 1.0000 |
| corr_legs_dec2026 | baseline_topdecile | 2,293 | 16 | -4.63% | [-11.24%, 2.86%] | 0.9030 |
| corr_legs_dec2026 | baseline_all | 22,928 | 16 | -2.95% | [-3.58%, -2.18%] | 0.9995 |
| dabble_hedge_recent | baseline_topdecile | 15 | 3 | -1.41% | [-17.89%, 74.68%] | — |
| dabble_hedge_recent | baseline_all | 154 | 5 | 4.14% | [-6.36%, 11.69%] | 0.2439 |

## Secondary family (calibration interventions)

| fold | test | dBrier / gap | 95% CI | one-sided p | BH q | Holm | n |
|---|---|---|---|---|---|---|---|
| fs_A1_2024-25 | dbrier_demote_vs_analyst | -0.000267 | [-0.000548, 0.000005] | 0.0320 | 0.0799 | 0.4156 | 76552 |
| fs_A1_2024-25 | dbrier_shrink_vs_analyst | -0.000266 | [-0.000443, -0.000100] | 0.0030 | 0.0120 | 0.0480 | 76552 |
| fs_A1_2024-25 | dbrier_demote_vs_market | 0.000079 | [-0.000174, 0.000351] | 0.6973 | 0.9961 | 1.0000 | 76552 |
| fs_A1_2024-25 | dbrier_shrink_vs_market | 0.000081 | [-0.000254, 0.000420] | 0.6833 | 0.9961 | 1.0000 | 76552 |
| fs_A2_2025-26 | dbrier_demote_vs_analyst | 0.000020 | [-0.000083, 0.000134] | 0.6284 | 0.9961 | 1.0000 | 87137 |
| fs_A2_2025-26 | dbrier_shrink_vs_analyst | -0.000022 | [-0.000076, 0.000034] | 0.2298 | 0.5106 | 1.0000 | 87137 |
| fs_A2_2025-26 | dbrier_demote_vs_market | -0.000268 | [-0.000489, -0.000061] | 0.0070 | 0.0200 | 0.0979 | 87137 |
| fs_A2_2025-26 | dbrier_shrink_vs_market | -0.000310 | [-0.000564, -0.000067] | 0.0060 | 0.0200 | 0.0899 | 87137 |
| kalshi_panel_t60_dec2026 | dbrier_demote_vs_analyst | -0.003724 | [-0.004408, -0.003143] | 0.0010 | 0.0050 | 0.0200 | 41037 |
| kalshi_panel_t60_dec2026 | dbrier_shrink_vs_analyst | -0.002803 | [-0.003142, -0.002503] | 0.0010 | 0.0050 | 0.0200 | 41037 |
| kalshi_panel_t60_dec2026 | dbrier_demote_vs_market | 0.002430 | [0.001370, 0.003697] | 1.0000 | 1.0000 | 1.0000 | 41037 |
| kalshi_panel_t60_dec2026 | dbrier_shrink_vs_market | 0.003351 | [0.002058, 0.004763] | 1.0000 | 1.0000 | 1.0000 | 41037 |
| corr_legs_dec2026 | dbrier_demote_vs_analyst | -0.005358 | [-0.007081, -0.003600] | 0.0010 | 0.0050 | 0.0200 | 22928 |
| corr_legs_dec2026 | dbrier_shrink_vs_analyst | -0.003862 | [-0.004850, -0.002927] | 0.0010 | 0.0050 | 0.0200 | 22928 |
| corr_legs_dec2026 | dbrier_demote_vs_market | 0.002089 | [0.000749, 0.003311] | 0.9990 | 1.0000 | 1.0000 | 22928 |
| corr_legs_dec2026 | dbrier_shrink_vs_market | 0.003586 | [0.001746, 0.005439] | 1.0000 | 1.0000 | 1.0000 | 22928 |
| dabble_hedge_recent | dbrier_demote_vs_analyst | -0.000076 | [-0.005659, 0.009778] | 0.4765 | 0.8664 | 1.0000 | 154 |
| dabble_hedge_recent | dbrier_shrink_vs_analyst | -0.000616 | [-0.003836, 0.004458] | 0.3996 | 0.7992 | 1.0000 | 154 |
| dabble_hedge_recent | dbrier_demote_vs_market | 0.004844 | [0.002702, 0.009248] | 1.0000 | 1.0000 | 1.0000 | 154 |
| dabble_hedge_recent | dbrier_shrink_vs_market | 0.004304 | [0.002802, 0.006264] | 1.0000 | 1.0000 | 1.0000 | 154 |
| dabble_hedge_recent | joint_slip_analyst | -0.001213 | [-0.002136, -0.000558] | — | — | — | 10 |
| dabble_hedge_recent | joint_slip_egv_demote | -0.000602 | [-0.000934, -0.000329] | — | — | — | 10 |
| kalshi_panel_t60_dec2026 | joint_bundle_baseline_top3 | -0.039594 | [-0.075135, -0.004909] | — | — | — | 529 |
| kalshi_panel_t60_dec2026 | joint_bundle_egv_top3 | -0.108175 | [-0.160117, -0.061240] | — | — | — | 364 |

`*_vs_analyst` = intervention minus analyst Brier (negative = intervention better); `*_vs_market` = intervention minus market Brier (negative = intervention beats just using the market, i.e. the gain is not merely a fallback to market).

## Joint calibration

- **dabble_slips / analyst**: n=10, mean joint p=0.001213, realized=0.000000, gap=-0.001213 CI [-0.002136, -0.000558].
- **dabble_slips / egv_demote**: n=10, mean joint p=0.000602, realized=0.000000, gap=-0.000602 CI [-0.000934, -0.000329].
- **kalshi_panel_bundles / baseline_top3**: n=529, mean joint p=0.277779, realized=0.238185, gap=-0.039594 CI [-0.075135, -0.004909].
- **kalshi_panel_bundles / egv_top3**: n=364, mean joint p=0.561471, realized=0.453297, gap=-0.108175 CI [-0.160117, -0.061240].

## Multiplicity

- Primary family: 25 tests (5 folds x 5 gate variants), one-sided date sign-flip permutation p for H0: ROI<=0; BH q<=0.05 significant: 0; Holm<=0.05: 0.
- Secondary family: 24 tests (dBrier demote/shrink vs analyst AND vs market + joint gaps); BH q<=0.05: 7.

## Limits

- Executable-price ROI evidence comes from real Kalshi asks (fold B) and the cent-tick leg panel (fold C, derived provenance); season-fold ROI uses book-consensus prices with the Kalshi fee formula as a non-executable diagnostic.
- Test windows: fold B has 15 ET dates, fold C 16, fold D 5; the standing >=15-date promotion gate binds on several folds.
- Fold D's reviewer is fit on the archive era, which carries no Dabble decimal prices, so `market_ref`/`logit_ref` are all-NaN in that fit window and are dropped by the imputer: that reviewer is a base-rate + line/market one-hots model, and its corroboration magnitude thresholds are consequently large.
- The reviewer is a single logistic specification; a stronger GBDT reviewer was deliberately not fit locally (compute-plane rule: heavy model training belongs on Agent37/Runpod) and is the natural follow-up.
- No maker-priced ROI is claimed, so FBQ-400's `maker_fill_simulator.py` is not applicable (taker asks only).

## Reproducibility

- Script: `research/freebuff_runs/gh035_edgeforager_reuse.py` (seed 20261235, runtime 30.2s); outputs `gh035_edgeforager_reuse.json` / `.md`. No SQLite opened, no APIs, no bets, no secrets, no live-process contact, no git push.

