# Target 1 — Alt-Line Extrapolation Shortcuts

Generated 2026-12-28T10:46:17.197034+00:00. Research only; read-only inputs.

**What this measures:** which parametric distribution best matches alt-rung implied probabilities when fitted only near the main line, and how large the tail residual is at 85–95%+ rungs. Positive tail bias (`book - model`) means the book prices the tail higher than the shortcut; negative means lower.

## Inputs

| sharp_event_odds_close_rows | sharp_date_min | sharp_date_max | game_total_alt_rungs | player_alt_rungs | kalshi_prop_final_quotes | kalshi_prop_dates | kalshi_prop_with_results | nba_box_games | nhl_box_games | matched_player_alt_rows | matched_player_alt_groups |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 806918 | 2026-12-15T21:55:37Z | 2026-12-27T03:35:36Z | 76117 | 334852 | 30801 | 20 | 17526 | 256 | 492 | 292807 | 60326 |

## Family fit vs book tail probabilities

Tail MAE/bias are in probability percentage points across all tail rungs (85–95%+). `group_best_count` counts groups where the family has the lowest tail MAE.

| source | family | n_tail_rungs | tail_mae_pp | tail_bias_pp | tail_p90_abs_pp | n_groups_fit | group_best_count |
|---|---|---|---|---|---|---|---|
| sportsbook_gameline | normal | 9382 | 10.4717 | 2.0931 | 19.3591 | 996 | 87 |
| sportsbook_gameline | poisson | 9382 | 18.0871 | 4.8188 | 61.0556 | 996 | 302 |
| sportsbook_gameline | negbin | 9382 | 7.9482 | 4.2708 | 14.9428 | 996 | 607 |
| sportsbook_gameline | lognormal | 9382 | 24.5736 | 23.0922 | 38.8044 | 996 | 0 |
| sportsbook_player | normal | 137552 | 5.9100 | -0.1065 | 12.8452 | 42523 | 5507 |
| sportsbook_player | poisson | 137191 | 5.0023 | -4.8088 | 10.1568 | 42460 | 21812 |
| sportsbook_player | negbin | 137420 | 7.2776 | 3.7062 | 14.3683 | 42498 | 10915 |
| sportsbook_player | lognormal | 137552 | 13.8383 | 11.1918 | 24.7278 | 42523 | 4289 |
| kalshi_props | normal | 8142 | 5.9872 | -1.1193 | 11.7847 | 5394 | 605 |
| kalshi_props | poisson | 8142 | 3.6723 | -1.9338 | 8.3720 | 5394 | 3618 |
| kalshi_props | negbin | 8142 | 9.1462 | 5.1534 | 19.1246 | 5394 | 801 |
| kalshi_props | lognormal | 8142 | 10.5512 | 6.0303 | 20.9009 | 5394 | 370 |

## Tail residual by bucket and family

| source | family | tail_bucket | n | mean_t_book | mae_pp | bias_pp | pct_book_above_model |
|---|---|---|---|---|---|---|---|
| sportsbook_gameline | normal | 85-90 | 4487 | 0.8707 | 15.4647 | 4.0640 | 54.5799 |
| sportsbook_gameline | normal | 90-95 | 3300 | 0.9227 | 7.5528 | 0.9722 | 54.9394 |
| sportsbook_gameline | normal | 95-98 | 1523 | 0.9648 | 2.5111 | -1.1214 | 41.1031 |
| sportsbook_gameline | normal | 98-100 | 72 | 0.9802 | 1.4790 | -1.3658 | 11.1111 |
| sportsbook_gameline | poisson | 85-90 | 4487 | 0.8707 | 17.6745 | -0.0878 | 16.0241 |
| sportsbook_gameline | poisson | 90-95 | 3300 | 0.9227 | 17.1759 | 5.4240 | 22.2424 |
| sportsbook_gameline | poisson | 95-98 | 1523 | 0.9648 | 20.7580 | 16.8691 | 43.6638 |
| sportsbook_gameline | poisson | 98-100 | 72 | 0.9802 | 29.0619 | 27.9585 | 72.2222 |
| sportsbook_gameline | negbin | 85-90 | 4487 | 0.8707 | 8.4671 | 3.7860 | 77.2454 |
| sportsbook_gameline | negbin | 90-95 | 3300 | 0.9227 | 7.5366 | 3.7770 | 72.8788 |
| sportsbook_gameline | negbin | 95-98 | 1523 | 0.9648 | 7.2915 | 6.5756 | 85.2922 |
| sportsbook_gameline | negbin | 98-100 | 72 | 0.9802 | 8.3719 | 8.3699 | 98.6111 |
| sportsbook_gameline | lognormal | 85-90 | 4487 | 0.8707 | 23.4667 | 21.4994 | 79.3849 |
| sportsbook_gameline | lognormal | 90-95 | 3300 | 0.9227 | 23.6286 | 22.3308 | 77.4848 |
| sportsbook_gameline | lognormal | 95-98 | 1523 | 0.9648 | 29.5530 | 29.0375 | 87.9842 |
| sportsbook_gameline | lognormal | 98-100 | 72 | 0.9802 | 31.5298 | 31.4947 | 98.6111 |
| sportsbook_player | normal | 85-90 | 48908 | 0.8751 | 10.0477 | 2.1903 | 59.4933 |
| sportsbook_player | normal | 90-95 | 53310 | 0.9252 | 4.3764 | -0.7498 | 38.7713 |
| sportsbook_player | normal | 95-98 | 34525 | 0.9639 | 2.5168 | -2.3311 | 10.0333 |
| sportsbook_player | normal | 98-100 | 809 | 0.9810 | 1.6369 | -1.6301 | 0.7417 |
| sportsbook_player | poisson | 85-90 | 48744 | 0.8751 | 6.7307 | -6.4385 | 11.2055 |
| sportsbook_player | poisson | 90-95 | 53171 | 0.9252 | 4.9016 | -4.6881 | 3.3778 |
| sportsbook_player | poisson | 95-98 | 34467 | 0.9639 | 2.7924 | -2.7647 | 3.3684 |
| sportsbook_player | poisson | 98-100 | 809 | 0.9810 | 1.6384 | -1.6384 | 0.0000 |
| sportsbook_player | negbin | 85-90 | 48842 | 0.8751 | 11.0041 | 4.6215 | 64.9359 |
| sportsbook_player | negbin | 90-95 | 53260 | 0.9252 | 6.5826 | 4.3229 | 75.4394 |
| sportsbook_player | negbin | 95-98 | 34509 | 0.9639 | 3.2011 | 1.5324 | 58.5992 |
| sportsbook_player | negbin | 98-100 | 809 | 0.9810 | 1.9336 | 0.5642 | 49.0729 |
| sportsbook_player | lognormal | 85-90 | 48908 | 0.8751 | 16.9350 | 11.1441 | 71.2951 |
| sportsbook_player | lognormal | 90-95 | 53310 | 0.9252 | 14.2080 | 12.9008 | 87.1356 |
| sportsbook_player | lognormal | 95-98 | 34525 | 0.9639 | 9.0436 | 8.7244 | 90.0970 |
| sportsbook_player | lognormal | 98-100 | 809 | 0.9810 | 6.8893 | 6.7622 | 93.2015 |
| kalshi_props | normal | 85-90 | 2916 | 0.8761 | 7.5488 | -3.5729 | 30.9671 |
| kalshi_props | normal | 90-95 | 3604 | 0.9231 | 6.1073 | 0.5603 | 51.5538 |
| kalshi_props | normal | 95-98 | 1397 | 0.9620 | 3.1241 | -0.2766 | 35.0036 |
| kalshi_props | normal | 98-100 | 225 | 0.9811 | 1.6028 | -1.4568 | 11.1111 |
| kalshi_props | poisson | 85-90 | 2916 | 0.8761 | 4.2722 | -3.6087 | 21.9822 |
| kalshi_props | poisson | 90-95 | 3604 | 0.9231 | 4.1124 | -1.3323 | 28.6349 |
| kalshi_props | poisson | 95-98 | 1397 | 0.9620 | 1.7154 | -0.2279 | 44.3808 |
| kalshi_props | poisson | 98-100 | 225 | 0.9811 | 0.9970 | -0.4534 | 11.5556 |
| kalshi_props | negbin | 85-90 | 2916 | 0.8761 | 9.4094 | 2.5184 | 50.7545 |
| kalshi_props | negbin | 90-95 | 3604 | 0.9231 | 9.9267 | 6.9265 | 68.0078 |
| kalshi_props | negbin | 95-98 | 1397 | 0.9620 | 7.5145 | 6.3799 | 77.4517 |
| kalshi_props | negbin | 98-100 | 225 | 0.9811 | 3.3652 | 3.2880 | 96.8889 |
| kalshi_props | lognormal | 85-90 | 2916 | 0.8761 | 12.2147 | 5.1626 | 62.4829 |
| kalshi_props | lognormal | 90-95 | 3604 | 0.9231 | 11.4909 | 7.6306 | 66.7869 |
| kalshi_props | lognormal | 95-98 | 1397 | 0.9620 | 6.1493 | 4.6074 | 69.7208 |
| kalshi_props | lognormal | 98-100 | 225 | 0.9811 | 1.2719 | 0.4781 | 22.2222 |

## Best-fitting family by book (sportsbook)

| source | book | best_family | mae_normal_pp | mae_poisson_pp | mae_negbin_pp | mae_lognormal_pp |
|---|---|---|---|---|---|---|
| sportsbook_gameline | betrivers | negbin | 13.8783 | 64.8316 | 12.9940 | 22.7264 |
| sportsbook_gameline | bovada | poisson | 10.0809 | 3.8077 | 12.0957 | 17.9739 |
| sportsbook_gameline | draftkings | negbin | 14.1268 | 19.9296 | 8.7562 | 22.4111 |
| sportsbook_gameline | fanatics | negbin | 12.6254 | 10.4581 | 7.5469 | 17.9639 |
| sportsbook_gameline | fanduel | normal | 7.5682 | 23.5687 | 8.5326 | 27.6298 |
| sportsbook_gameline | williamhill_us | negbin | 14.6937 | 8.8203 | 5.7824 | 22.8507 |
| sportsbook_player | betmgm | poisson | 5.2930 | 3.9820 | 6.7240 | 9.4341 |
| sportsbook_player | betonlineag | poisson | 4.1036 | 4.0866 | 6.3734 | 13.0945 |
| sportsbook_player | betrivers | poisson | 10.2704 | 7.2413 | 10.7095 | 16.9077 |
| sportsbook_player | bovada | poisson | 4.2803 | 3.8395 | 4.6779 | 8.6835 |
| sportsbook_player | draftkings | poisson | 5.4606 | 4.3027 | 7.7578 | 12.5455 |
| sportsbook_player | fanatics | poisson | 6.5897 | 5.7297 | 7.6436 | 15.5409 |
| sportsbook_player | fanduel | poisson | 7.9041 | 5.8706 | 8.6457 | 15.2360 |
| sportsbook_player | mybookieag | normal | 4.5566 | 4.7101 | 6.7293 | 16.0797 |
| sportsbook_player | williamhill_us | poisson | 6.7030 | 5.9702 | 7.7820 | 16.8745 |

## Empirical tail calibration — Kalshi props (settled Dec-2026)

`tail_hit` is the outcome on the high-probability side (YES floor if q>=0.5, NO ceiling if q<=0.5). Residual = empirical hit rate − book implied probability. Negative means book tail probability is higher than realized frequency (book overprices tail); positive means true tail is fatter than the book.

| side | bucket | n | mean_book_prob | emp_hit_rate | tail_residual_emp_minus_book | n_dates |
|---|---|---|---|---|---|---|
| yes_floor | 85-90 | 1138 | 0.8744 | 0.8946 | 0.0202 | 18 |
| yes_floor | 90-95 | 782 | 0.9194 | 0.9130 | -0.0064 | 18 |
| yes_floor | 95-98 | 101 | 0.9596 | 0.9604 | 0.0008 | 18 |
| no_ceiling | 85-90 | 2355 | 0.8753 | 0.8777 | 0.0024 | 19 |
| no_ceiling | 90-95 | 2529 | 0.9216 | 0.9268 | 0.0052 | 19 |
| no_ceiling | 95-98 | 915 | 0.9605 | 0.9574 | -0.0031 | 19 |
| no_ceiling | 98-100 | 37 | 0.9803 | 1.0000 | 0.0197 | 11 |
| mid | 50-80 | 6501 | 0.7206 | 0.7330 | 0.0123 | 19 |

## Empirical tail calibration — Sportsbook NBA/NHL player props (box outcomes)

| side | bucket | n | mean_book_prob | emp_hit_rate | tail_residual_emp_minus_book | n_dates |
|---|---|---|---|---|---|---|
| over_floor | 80-85 | 2384 | 0.8262 | 0.8335 | 0.0073 | 11 |
| over_floor | 85-90 | 2971 | 0.8771 | 0.8926 | 0.0155 | 11 |
| over_floor | 90-95 | 1604 | 0.9142 | 0.9370 | 0.0228 | 11 |
| under_ceiling | 80-85 | 3576 | 0.8256 | 0.8560 | 0.0304 | 11 |
| under_ceiling | 85-90 | 4915 | 0.8758 | 0.9188 | 0.0430 | 11 |
| under_ceiling | 90-95 | 9276 | 0.9279 | 0.9628 | 0.0349 | 11 |
| under_ceiling | 95-98 | 10980 | 0.9653 | 0.9899 | 0.0246 | 11 |
| under_ceiling | 98-100 | 467 | 0.9813 | 0.9936 | 0.0123 | 11 |
| mid | 50-80 | 10823 | 0.6580 | 0.6522 | -0.0058 | 11 |

## Caveats

- Sportsbook player alternate rows expose Over prices only at close; overround was removed using the main-line Over+Under pair vig (fallback 4%).
- Game alternate totals rows are both-sided; de-vigged per point.
- Parametric families were fitted only on near-main rungs (0.20<=q<=0.80) and evaluated on tail rungs (q>=0.85 or q<=0.15).
- Kalshi prop curves use the final pregame snapshot per ticker; outcomes come from results.jsonl.
- No ROI/EDGE claim is made; this is descriptive pricing-engine reverse engineering.
