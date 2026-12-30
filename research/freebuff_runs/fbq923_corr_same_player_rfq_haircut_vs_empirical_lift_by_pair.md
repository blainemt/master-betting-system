# fbq923_corr_same_player_rfq_haircut_vs_empirical_lift_by_pair
Verdict: **NO EDGE**
Matched legs: 20,049 (79.63%) | same-player pairs: 114,660 | train 31,460 / test 83,200 | test ET dates 12

## Train empirical lift per pair type (obs joint - leg-ask product)
| pair | n | lift_pp |
|---|---:|---:|
| 3PM+PTS | 5,689 | +3.07 |
| AST+PTS | 4,365 | -0.50 |
| PTS+REB | 5,396 | -0.51 |
| AST+REB | 4,830 | -0.78 |
| 3PM+REB | 6,061 | -0.87 |
| 3PM+AST | 5,119 | -1.43 |

## Test fee-adjusted ROI by haircut (selection net_edge>0; CI date-clustered)
| haircut | pair | n | roi% | CI95 lo | CI95 hi | tot_pl $ |
|---|---|---:|---:|---:|---:|---:|
| none | 3PM+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| none | AST+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| none | PTS+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| none | AST+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| none | 3PM+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| none | 3PM+AST | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | 3PM+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | AST+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | PTS+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | AST+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | 3PM+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq853_2leg_2.36pct | 3PM+AST | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | 3PM+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | AST+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | PTS+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | AST+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | 3PM+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq864_tax_7.05pct | 3PM+AST | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | 3PM+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | AST+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | PTS+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | AST+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | 3PM+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_anysp_9.8pct | 3PM+AST | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | 3PM+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | AST+PTS | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | PTS+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | AST+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | 3PM+REB | 0 | +0.00 | +0.00 | +0.00 | +0.00 |
| fbq849_samesp_present_28.6pct | 3PM+AST | 0 | +0.00 | +0.00 | +0.00 | +0.00 |

## Multiplicity (one-sided test for positive net edge; per pair type)
| pair | net_edge_mean_pp | p | BH q | Holm q |
|---|---:|---:|---:|---:|
| 3PM+PTS | -83.43 | 1.0000 | 1.0000 | 1.0000 |
| AST+PTS | -74.74 | 1.0000 | 1.0000 | 1.0000 |
| PTS+REB | -83.95 | 1.0000 | 1.0000 | 1.0000 |
| AST+REB | -73.44 | 1.0000 | 1.0000 | 1.0000 |
| 3PM+REB | -68.44 | 1.0000 | 1.0000 | 1.0000 |
| 3PM+AST | -60.51 | 1.0000 | 1.0000 | 1.0000 |

## Calibration (test, bet subset)
{}

## Verdict rationale
NO EDGE. See metrics JSON for full gate detail.

## Guardrails
{
  "translated_main_fair_rows_used": 0,
  "synthetic_ask_roi_claims": 0,
  "maker_roi_claims": 0,
  "et_slate_date_joins": true,
  "nov_28_29_excluded": true,
  "real_kalshi_combos_modified": false,
  "independence_as_null_only": true,
  "read_only": true
}