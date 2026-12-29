# SLQ-067 — Pre-tip timing & spread-stability execution drag

- Study: SLQ-067; generated: 2026-12-25T21:43:13.621249+00:00; bootstrap B=2000.
- Verdict: **NO EDGE**. Confidence: **low**.

## Strongest counterargument, tested head-on
Waiting for efficient-looking or stable quotes can select already-picked-over legs; lower spreads can be offset by changed asks or outcome drift. The primary panel therefore keeps only the exact same settled ticker-side observed in E1, E2, and E3, reports paired ask/spread/fee/realized outcome metrics, and separately compares E4/E5 to controls standardized to the control ask-band mix. These are observational timing comparisons, not randomized execution trials.

## Coverage and design
- Real-Kalshi F3 rows: 169,359; common ticker-sides across all three windows before the <=5c filter: 38; primary paired rows after all-window <=5c filter and DNP/date exclusions: 35.
- ET slate dates: 1 (2026-12-12..2026-12-12); games=1. Nov 28-29 are excluded after UTC->America/New_York conversion; exclusions logged in JSON `n_excl`.
- Primary common-panel composition: sports={'NCAAB': 35}; market groups={'game_lines': 35}. Any absent sport/type has no supported timing result; the strict intersection is not a valid proxy for NBA/NHL or props.
- E1 = nearest observation in T-90..T-60 (target T-75); E2 = nearest in T-40..T-20 (target T-30); E3 = nearest in T-15..T-5 (target T-10). The selected real asks and bids are joined by ticker-side to settled `results.jsonl` outcomes.
- Main paired cohort requires each of E1/E2/E3 spreads <=5c, positive executable bid/ask, settled binary outcome, and no NBA/NHL prop DNP. The unfiltered-window spread distribution is audited in JSON.
- No model fitting: arms and thresholds were fixed before measurement. OOS metadata is zero training seasons and test season 2026-27; no data-selected parameters or label-based tuning.
- Exact taker fee: `ceil(0.07*p*(1-p)*100)/100`. Per-leg ROI is `(y-ask-fee)/(ask+fee)`; fee-inclusive execution drag is `(ask+fee-y)`; no `translated_main_fair` or synthetic ask rows are used.

## Per-window levels, stratified

| Stratum | Window | n | dates/status | spread c | ask c | exact fee c | mean per-leg ROI | aggregate ROI | fee-inclusive drag c |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| ALL | E1_early_75 | 35 | 1 / TOO SHORT | 2.2 | 47.14285714 | 1.48571429 | -0.20582841 | -0.05992949 | 2.91428571 |
| ALL | E2_mid_30 | 35 | 1 / TOO SHORT | 1.71428571 | 46.85714286 | 1.51428571 | -0.19587596 | -0.05493207 | 2.65714286 |
| ALL | E3_late_10 | 35 | 1 / TOO SHORT | 1.54285714 | 46.77142857 | 1.51428571 | -0.20094669 | -0.05325444 | 2.57142857 |
| sport=NCAAB | E1_early_75 | 35 | 1 / TOO SHORT | 2.2 | 47.14285714 | 1.48571429 | -0.20582841 | -0.05992949 | 2.91428571 |
| sport=NCAAB | E2_mid_30 | 35 | 1 / TOO SHORT | 1.71428571 | 46.85714286 | 1.51428571 | -0.19587596 | -0.05493207 | 2.65714286 |
| sport=NCAAB | E3_late_10 | 35 | 1 / TOO SHORT | 1.54285714 | 46.77142857 | 1.51428571 | -0.20094669 | -0.05325444 | 2.57142857 |
| market=game_lines | E1_early_75 | 35 | 1 / TOO SHORT | 2.2 | 47.14285714 | 1.48571429 | -0.20582841 | -0.05992949 | 2.91428571 |
| market=game_lines | E2_mid_30 | 35 | 1 / TOO SHORT | 1.71428571 | 46.85714286 | 1.51428571 | -0.19587596 | -0.05493207 | 2.65714286 |
| market=game_lines | E3_late_10 | 35 | 1 / TOO SHORT | 1.54285714 | 46.77142857 | 1.51428571 | -0.20094669 | -0.05325444 | 2.57142857 |
| ask_band=35_65 | E1_early_75 | 4 | 1 / TOO SHORT | 1.0 | 50.5 | 2.0 | -0.03985507 | -0.04761905 | 2.5 |
| ask_band=35_65 | E2_mid_30 | 4 | 1 / TOO SHORT | 1.0 | 50.5 | 2.0 | -0.03985507 | -0.04761905 | 2.5 |
| ask_band=35_65 | E3_late_10 | 4 | 1 / TOO SHORT | 1.0 | 50.5 | 2.0 | -0.03985507 | -0.04761905 | 2.5 |
| ask_band=65_82 | E1_early_75 | 6 | 1 / TOO SHORT | 2.0 | 75.0 | 1.83333333 | -0.33047057 | -0.34924078 | 26.83333333 |
| ask_band=65_82 | E2_mid_30 | 6 | 1 / TOO SHORT | 1.5 | 74.83333333 | 2.0 | -0.33047057 | -0.34924078 | 26.83333333 |
| ask_band=65_82 | E3_late_10 | 6 | 1 / TOO SHORT | 1.5 | 74.66666667 | 1.83333333 | -0.33047057 | -0.34640523 | 26.5 |
| ask_band=83_95 | E1_early_75 | 8 | 1 / TOO SHORT | 2.375 | 89.5 | 1.0 | 0.10705208 | 0.10497238 | -9.5 |
| ask_band=83_95 | E2_mid_30 | 8 | 1 / TOO SHORT | 1.875 | 89.25 | 1.0 | 0.10997504 | 0.10803324 | -9.75 |
| ask_band=83_95 | E3_late_10 | 8 | 1 / TOO SHORT | 1.625 | 88.75 | 1.125 | 0.11484683 | 0.11265647 | -10.125 |
| ask_band=lt35 | E1_early_75 | 17 | 1 / TOO SHORT | 2.47058824 | 16.58823529 | 1.47058824 | -0.34812748 | -0.0228013 | 0.41176471 |
| ask_band=lt35 | E2_mid_30 | 17 | 1 / TOO SHORT | 1.88235294 | 16.17647059 | 1.47058824 | -0.32901265 | -0.0 | 0.0 |
| ask_band=lt35 | E3_late_10 | 17 | 1 / TOO SHORT | 1.64705882 | 16.29411765 | 1.47058824 | -0.34174502 | -0.00662252 | 0.11764706 |

## Headline paired differences
Positive ask/spread/fee/cost/drag difference means the first window costs more than E2; positive ROI difference means it performed better.

| Contrast vs E2 | Metric | Difference | Game-cluster 95% CI | Date-cluster 95% CI | n | dates |
|---|---|---:|---|---|---:|---:|
| E1_early_75_minus_E2_mid_30 | spread_c | 0.48571429 | [None, None] | [None, None] | 35 | 1 |
| E1_early_75_minus_E2_mid_30 | ask_c | 0.28571429 | [None, None] | [None, None] | 35 | 1 |
| E1_early_75_minus_E2_mid_30 | fee_c | -0.02857143 | [None, None] | [None, None] | 35 | 1 |
| E1_early_75_minus_E2_mid_30 | allin_cost_c | 0.25714286 | [None, None] | [None, None] | 35 | 1 |
| E1_early_75_minus_E2_mid_30 | roi_row | -0.00995245 | [None, None] | [None, None] | 35 | 1 |
| E1_early_75_minus_E2_mid_30 | drag_c | 0.25714286 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | spread_c | -0.17142857 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | ask_c | -0.08571429 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | allin_cost_c | -0.08571429 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | roi_row | -0.00507074 | [None, None] | [None, None] | 35 | 1 |
| E3_late_10_minus_E2_mid_30 | drag_c | -0.08571429 | [None, None] | [None, None] | 35 | 1 |

## Sport, market-type, and ask-band paired grid

These are the predeclared strata from the same common ticker-side cohort. `TOO SHORT` means fewer than 14 ET dates; multiplicity columns use the complete formal grid, including all timing and gate tests.

| Stratum | Contrast | Metric | Difference | Date-cluster 95% CI | BH date | Holm date | n | dates/status |
|---|---|---|---:|---|---:|---:|---:|---|
| sport=NCAAB | E1_early_75_minus_E2_mid_30 | spread_c | 0.48571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E1_early_75_minus_E2_mid_30 | ask_c | 0.28571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E1_early_75_minus_E2_mid_30 | fee_c | -0.02857143 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E1_early_75_minus_E2_mid_30 | roi_row | -0.00995245 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E1_early_75_minus_E2_mid_30 | drag_c | 0.25714286 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E3_late_10_minus_E2_mid_30 | spread_c | -0.17142857 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E3_late_10_minus_E2_mid_30 | ask_c | -0.08571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E3_late_10_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E3_late_10_minus_E2_mid_30 | roi_row | -0.00507074 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| sport=NCAAB | E3_late_10_minus_E2_mid_30 | drag_c | -0.08571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E1_early_75_minus_E2_mid_30 | spread_c | 0.48571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E1_early_75_minus_E2_mid_30 | ask_c | 0.28571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E1_early_75_minus_E2_mid_30 | fee_c | -0.02857143 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E1_early_75_minus_E2_mid_30 | roi_row | -0.00995245 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E1_early_75_minus_E2_mid_30 | drag_c | 0.25714286 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E3_late_10_minus_E2_mid_30 | spread_c | -0.17142857 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E3_late_10_minus_E2_mid_30 | ask_c | -0.08571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E3_late_10_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E3_late_10_minus_E2_mid_30 | roi_row | -0.00507074 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| market=game_lines | E3_late_10_minus_E2_mid_30 | drag_c | -0.08571429 | [None, None] | 1.0000 | 1.0000 | 35 | 1 / TOO SHORT |
| ask_band=35_65 | E1_early_75_minus_E2_mid_30 | spread_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E1_early_75_minus_E2_mid_30 | ask_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E1_early_75_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E1_early_75_minus_E2_mid_30 | roi_row | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E1_early_75_minus_E2_mid_30 | drag_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E3_late_10_minus_E2_mid_30 | spread_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E3_late_10_minus_E2_mid_30 | ask_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E3_late_10_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E3_late_10_minus_E2_mid_30 | roi_row | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=35_65 | E3_late_10_minus_E2_mid_30 | drag_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 4 | 1 / TOO SHORT |
| ask_band=65_82 | E1_early_75_minus_E2_mid_30 | spread_c | 0.5 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E1_early_75_minus_E2_mid_30 | ask_c | 0.16666667 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E1_early_75_minus_E2_mid_30 | fee_c | -0.16666667 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E1_early_75_minus_E2_mid_30 | roi_row | 0.0 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E1_early_75_minus_E2_mid_30 | drag_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E3_late_10_minus_E2_mid_30 | spread_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E3_late_10_minus_E2_mid_30 | ask_c | -0.16666667 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E3_late_10_minus_E2_mid_30 | fee_c | -0.16666667 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E3_late_10_minus_E2_mid_30 | roi_row | 0.0 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=65_82 | E3_late_10_minus_E2_mid_30 | drag_c | -0.33333333 | [None, None] | 1.0000 | 1.0000 | 6 | 1 / TOO SHORT |
| ask_band=83_95 | E1_early_75_minus_E2_mid_30 | spread_c | 0.5 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E1_early_75_minus_E2_mid_30 | ask_c | 0.25 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E1_early_75_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E1_early_75_minus_E2_mid_30 | roi_row | -0.00292295 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E1_early_75_minus_E2_mid_30 | drag_c | 0.25 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E3_late_10_minus_E2_mid_30 | spread_c | -0.25 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E3_late_10_minus_E2_mid_30 | ask_c | -0.5 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E3_late_10_minus_E2_mid_30 | fee_c | 0.125 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E3_late_10_minus_E2_mid_30 | roi_row | 0.0048718 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=83_95 | E3_late_10_minus_E2_mid_30 | drag_c | -0.375 | [None, None] | 1.0000 | 1.0000 | 8 | 1 / TOO SHORT |
| ask_band=lt35 | E1_early_75_minus_E2_mid_30 | spread_c | 0.58823529 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E1_early_75_minus_E2_mid_30 | ask_c | 0.41176471 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E1_early_75_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E1_early_75_minus_E2_mid_30 | roi_row | -0.01911483 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E1_early_75_minus_E2_mid_30 | drag_c | 0.41176471 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E3_late_10_minus_E2_mid_30 | spread_c | -0.23529412 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E3_late_10_minus_E2_mid_30 | ask_c | 0.11764706 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E3_late_10_minus_E2_mid_30 | fee_c | 0.0 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E3_late_10_minus_E2_mid_30 | roi_row | -0.01273237 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |
| ask_band=lt35 | E3_late_10_minus_E2_mid_30 | drag_c | 0.11764706 | [None, None] | 1.0000 | 1.0000 | 17 | 1 / TOO SHORT |

## E4/E5 gates, ask-band matched

Gate-versus-control means are standardized to the E2 control ask-band distribution. This removes gross price-band mix differences; it does not remove within-band selection confounding. Gate estimates require an observed prior quote 15-45 minutes earlier (closest to 30m).

| Gate | Metric | Gate minus control | Game 95% CI | Date 95% CI | selected n | dates | matched bands |
|---|---|---:|---|---|---:|---:|---|
| gate_E4 | spread_c | -0.23918367 | [None, None] | [None, None] | 30 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E4 | ask_c | 0.04367347 | [None, None] | [None, None] | 30 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E4 | fee_c | -0.02040816 | [None, None] | [None, None] | 30 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E4 | roi_row | -0.01141935 | [None, None] | [None, None] | 30 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E4 | drag_c | -0.05836735 | [None, None] | [None, None] | 30 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E5 | spread_c | 0.0 | [None, None] | [None, None] | 35 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E5 | ask_c | 0.0 | [None, None] | [None, None] | 35 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E5 | fee_c | 0.0 | [None, None] | [None, None] | 35 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E5 | roi_row | 0.0 | [None, None] | [None, None] | 35 | 1 | lt35, 35_65, 65_82, 83_95 |
| gate_E5 | drag_c | 0.0 | [None, None] | [None, None] | 35 | 1 | lt35, 35_65, 65_82, 83_95 |

## Positive model-edge decay audit

`model_p` is interpreted as YES probability and inverted for NO rows. To prevent model leakage, only predictions with `model_obs_utc <= snapshot_ts_utc` are used. This is diagnostic only; model_p is not treated as an execution guarantee or standalone ROI claim.

| T-60 initial edge | later window | initial n | as-of model n | mean initial edge | later edge | mean change | spread T60 -> later (shrink) | date CI on change | nonnegative edge share | status |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| 2% | E2_mid_30 | 11 | 11 | 0.39371665 | 0.40008029 | 0.00636364 | 2.81818182 -> 2.0 (0.81818182) | [None, None] | 1.0 | TOO SHORT |
| 2% | E3_late_10 | 11 | 11 | 0.39371665 | 0.40008029 | 0.00636364 | 2.81818182 -> 1.63636364 (1.18181818) | [None, None] | 1.0 | TOO SHORT |
| 4% | E2_mid_30 | 9 | 9 | 0.47624082 | 0.48290749 | 0.00666667 | 3.0 -> 2.11111111 (0.88888889) | [None, None] | 1.0 | TOO SHORT |
| 4% | E3_late_10 | 9 | 9 | 0.47624082 | 0.48290749 | 0.00666667 | 3.0 -> 1.77777778 (1.22222222) | [None, None] | 1.0 | TOO SHORT |

## Maker adverse-selection diagnostic (not a deployment claim)

Uses `maker_fill_simulator.py` on the derived shadow cache, restricted to 35-95c asks per FBQ-400; total source rows=9,989, analyzed rows=5,543, dates=10 (**TOO SHORT**). The strict fill event is `min future side ask <= L`; L is bid or passive-capped bid+1c.

| limit | n | fills | fill rate | E[y|fill]-E[y|all] | E[y|fill]-E[y|unfilled] | fill ROI (maker ceil fee; date CI) |
|---|---:|---:|---:|---:|---:|---|
| bid | 5,543 | 860 | 15.515% | -4.840% | -5.728% | -0.480% ([-0.04046864157804518, 0.03273275453430902]) |
| bid1c | 5,543 | 1,531 | 27.620% | -1.724% | -2.381% | -0.825% ([-0.02853107238936434, 0.013550624405516146]) |

## Inference and guardrails

- Full formal grid: 112 tests; BH q<=0.05: 0 game-cluster / 0 date-cluster; Holm<=0.05: 0 game / 0 date.
- XRES-033: conservative external 30-day leg-ROI Delta_control is 0.1073; required lift is >0.2146. The F3 paired ROI lifts and pass flags are in JSON. This historical all-sport control-noise reference is not specific to timing or a single sport.
- Game- and ET-date-cluster bootstrap uses B=2,000. Circular block bootstrap is not applicable: no compounding path or bankroll-growth claim is made.
- Maker adverse-selection check: `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; 10 ET dates, coverage `TOO SHORT`. It uses strict future min-side-ask <= L fill logic and reports filled-vs-unfilled adverse selection. fill-conditional adverse-selection diagnostic only; not a maker deployment or ROI claim.
- Verified full F3 gate from FBQ-571 parent audit: 270,332 trajectory rows / 18 ET dates and 30,434 settled results; global gate pass=True. The strict three-window paired intersection is separately flagged TOO SHORT.
- No historical sportsbook ROI, zero-vig ask, standalone maker ROI/EDGE, or live execution claim is made. The maker table is a fill-conditional adverse-selection diagnostic produced by the mandated reusable simulator.

## Blunt conclusion
No timing policy cleared the combined deployment bar: a date-clustered fee-inclusive drag reduction surviving full-grid BH and Holm plus the conservative XRES-033 >2x control-noise floor. Any lower observed spread is therefore not a verified deployable benefit net of the ask/outcome drift and selection effects. No independent taker alpha is established.

Artifacts: this report, JSON results, and reproducible Python analysis script. `MASTER_FINDINGS.md` is Git-tracked; the no-modification guard prevented appending to it.
