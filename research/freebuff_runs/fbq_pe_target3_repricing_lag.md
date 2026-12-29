# Target 3 — Originator-to-Follower Repricing Lag

Generated 2026-12-28T10:39:56.194764+00:00. Research only; read-only inputs (Dec-2026 book_game_snapshots + Kalshi pregame snapshots).

**Method:** sharp-originator consensus = median de-vigged home win probability across Pinnacle / Circa / lowvig / matchbook / Betfair exchange. A shock is a ≥2pp change between consecutive snapshots. Follower lag = first snapshot after detection where a book moves ≥50% of the shock (at least 0.5pp) in the same direction. Negative lag means the book moved between the pre-shock snapshot and shock detection.

## Shock sample

| n_shocks | n_events | events_matched_kalshi | n_sports | n_news_linked | median_shock_size_pp | median_snapshot_gap_min | p25_snapshot_gap_min | p75_snapshot_gap_min | n_response_opportunities | n_response_moved |
|---|---|---|---|---|---|---|---|---|---|---|
| 400.0000 | 287.0000 | 127.0000 | 5.0000 | 88.0000 | 2.9121 | 30.0000 | 30.0000 | 60.0000 | 9849.0000 | 7554.0000 |

## Shocks by sport

| sport | n_shocks |
|---|---|
| nba | 134 |
| ncaab | 114 |
| ncaaf | 33 |
| nfl | 35 |
| nhl | 84 |

## Lag by book

| book | group | n_opportunities | n_moved | pct_moved | median_lag_min | mean_lag_min | p25_lag_min | p75_lag_min | pct_moved_at_detection | pct_within_60m | pct_within_120m | pct_censored | pct_lead_before_detection | pct_full90 | median_lag90_min | mean_step90_snapshots | mean_cap_at_first_post_shock_snapshot | mean_abs_resid_vs_post_shock_consensus_pp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| betclic_fr | intl_retail | 231 | 170 | 73.5931 | 0.0000 | 10.0588 | 0.0000 | 0.0000 | 90.5882 | 95.2941 | 97.0588 | 8.2251 | 0.0000 | 54.1126 | 0.0000 | 0.4560 | 0.7293 | 2.1401 |
| betsson | intl_retail | 323 | 252 | 78.0186 | 0.0000 | 8.7897 | 0.0000 | 0.0000 | 91.2698 | 95.6349 | 97.6190 | 7.1207 | 0.0000 | 50.4644 | 0.0000 | 0.5215 | 0.7136 | 1.7208 |
| codere_it | intl_retail | 248 | 187 | 75.4032 | 0.0000 | 9.4118 | 0.0000 | 0.0000 | 90.9091 | 96.2567 | 97.3262 | 8.4677 | 0.0000 | 51.2097 | 0.0000 | 0.5669 | 0.7012 | 2.0178 |
| coolbet | intl_retail | 219 | 158 | 72.1461 | 0.0000 | 0.9494 | 0.0000 | 0.0000 | 92.4051 | 96.8354 | 98.7342 | 13.6986 | 0.4566 | 47.0320 | 0.0000 | 0.5243 | 0.7103 | 1.3865 |
| leovegas_se | intl_retail | 368 | 252 | 68.4783 | 0.0000 | 16.9245 | 0.0000 | 0.0000 | 89.2857 | 92.8571 | 95.2381 | 12.5000 | 0.0000 | 50.8152 | 0.0000 | 0.8075 | 0.6591 | 2.1490 |
| marathonbet | intl_retail | 253 | 203 | 80.2372 | 0.0000 | 7.6601 | 0.0000 | 0.0000 | 94.5813 | 96.0591 | 97.5369 | 11.8577 | 0.0000 | 51.7787 | 0.0000 | 0.3664 | 0.7471 | 1.4258 |
| nordicbet | intl_retail | 307 | 244 | 79.4788 | 0.0000 | 6.0247 | 0.0000 | 0.0000 | 93.8525 | 96.3115 | 98.3607 | 6.8404 | 0.0000 | 51.4658 | 0.0000 | 0.5253 | 0.7323 | 1.5723 |
| onexbet | intl_retail | 314 | 201 | 64.0127 | 0.0000 | 16.2936 | 0.0000 | 0.0000 | 87.5622 | 91.5423 | 95.5224 | 15.2866 | 0.0000 | 42.6752 | 0.0000 | 0.6269 | 0.6065 | 2.4959 |
| pmu_fr | intl_retail | 160 | 111 | 69.3750 | 0.0000 | 1.3514 | 0.0000 | 0.0000 | 98.1982 | 99.0991 | 100.0000 | 7.5000 | 0.0000 | 50.6250 | 0.0000 | 0.4321 | 0.6875 | 2.3649 |
| sport888 | intl_retail | 354 | 232 | 65.5367 | 0.0000 | 10.2802 | 0.0000 | 0.0000 | 89.6552 | 96.1207 | 97.4138 | 14.9718 | 0.0000 | 42.0904 | 0.0000 | 0.3154 | 0.6105 | 2.1647 |
| tipico_de | intl_retail | 166 | 128 | 77.1084 | 0.0000 | 2.1094 | 0.0000 | 0.0000 | 96.8750 | 99.2188 | 99.2188 | 13.2530 | 0.0000 | 60.8434 | 0.0000 | 0.2673 | 0.7932 | 1.7158 |
| unibet_fr | intl_retail | 224 | 151 | 67.4107 | 0.0000 | 5.9272 | 0.0000 | 0.0000 | 90.7285 | 97.3510 | 98.6755 | 10.7143 | 0.0000 | 46.8750 | 0.0000 | 0.7333 | 0.6522 | 2.2739 |
| unibet_nl | intl_retail | 367 | 249 | 67.8474 | 0.0000 | 17.0080 | 0.0000 | 0.0000 | 89.1566 | 92.7711 | 95.1807 | 13.0790 | 0.0000 | 51.4986 | 0.0000 | 0.7725 | 0.6534 | 2.1259 |
| unibet_se | intl_retail | 368 | 253 | 68.7500 | 0.0000 | 16.8576 | 0.0000 | 0.0000 | 89.3281 | 92.8854 | 95.2569 | 12.5000 | 0.0000 | 52.1739 | 0.0000 | 0.7969 | 0.6590 | 2.1421 |
| williamhill | intl_retail | 299 | 213 | 71.2375 | 0.0000 | 7.0423 | 0.0000 | 0.0000 | 89.6714 | 95.3052 | 96.7136 | 13.0435 | 0.3344 | 44.1472 | 0.0000 | 0.3258 | 0.6642 | 1.8951 |
| winamax_de | intl_retail | 210 | 148 | 70.4762 | 0.0000 | 5.2027 | 0.0000 | 0.0000 | 91.8919 | 98.6486 | 98.6486 | 12.3810 | 0.0000 | 55.7143 | 0.0000 | 0.6410 | 0.7030 | 1.8990 |
| winamax_fr | intl_retail | 210 | 148 | 70.4762 | 0.0000 | 6.5878 | 0.0000 | 0.0000 | 91.2162 | 97.2973 | 98.6486 | 11.4286 | 0.0000 | 51.9048 | 0.0000 | 0.6239 | 0.6996 | 2.1020 |
| kalshi_mid | kalshi | 100 | 63 | 63.0000 | -25.6000 | -157.7429 | -245.6000 | -5.6000 | 85.7143 | 88.8889 | 92.0635 | 17.0000 | 54.0000 | 47.0000 | -25.6000 | 7.2766 | 0.5787 | 1.5024 |
| betfair_ex_eu | originator | 204 | 198 | 97.0588 | 0.0000 | 0.4545 | 0.0000 | 0.0000 | 98.9899 | 100.0000 | 100.0000 | 2.4510 | 0.0000 | 84.8039 | 0.0000 | 0.1387 | 0.9963 | 1.9427 |
| circasports | originator | 253 | 231 | 91.3043 | 0.0000 | 4.8052 | 0.0000 | 0.0000 | 95.2381 | 97.8355 | 98.7013 | 5.1383 | 0.0000 | 68.3794 | 0.0000 | 0.1734 | 0.9764 | 0.8619 |
| lowvig | originator | 252 | 233 | 92.4603 | 0.0000 | 3.1545 | 0.0000 | 0.0000 | 96.9957 | 98.7124 | 98.7124 | 5.1587 | 0.0000 | 77.7778 | 0.0000 | 0.1480 | 1.0045 | 0.6369 |
| matchbook | originator | 202 | 191 | 94.5545 | 0.0000 | 0.4974 | 0.0000 | 0.0000 | 98.9529 | 100.0000 | 100.0000 | 3.9604 | 0.0000 | 76.2376 | 0.0000 | 0.2662 | 0.9706 | 0.5926 |
| pinnacle | originator | 262 | 251 | 95.8015 | 0.0000 | 3.4064 | 0.0000 | 0.0000 | 96.0159 | 98.4064 | 98.8048 | 4.1985 | 0.0000 | 75.1908 | 0.0000 | 0.4264 | 0.9427 | 0.6667 |
| betanysports | sharp_follower | 183 | 158 | 86.3388 | 0.0000 | 4.7468 | 0.0000 | 0.0000 | 95.5696 | 98.1013 | 98.1013 | 9.2896 | 0.0000 | 64.4809 | 0.0000 | 0.3051 | 0.9034 | 0.9099 |
| betonlineag | sharp_follower | 252 | 233 | 92.4603 | 0.0000 | 3.0258 | 0.0000 | 0.0000 | 97.4249 | 98.7124 | 98.7124 | 5.1587 | 0.0000 | 77.7778 | 0.0000 | 0.1582 | 1.0052 | 0.6385 |
| betus | sharp_follower | 226 | 200 | 88.4956 | 0.0000 | 2.7000 | 0.0000 | 0.0000 | 96.0000 | 99.0000 | 99.5000 | 6.1947 | 0.0000 | 66.8142 | 0.0000 | 0.2252 | 0.9208 | 0.9112 |
| everygame | sharp_follower | 147 | 123 | 83.6735 | 0.0000 | 7.1951 | 0.0000 | 0.0000 | 91.8699 | 95.9350 | 98.3740 | 12.2449 | 0.0000 | 57.8231 | 0.0000 | 0.3294 | 0.8333 | 1.0893 |
| gtbets | sharp_follower | 352 | 280 | 79.5455 | 0.0000 | 3.9464 | 0.0000 | 0.0000 | 93.5714 | 96.7857 | 97.1429 | 4.8295 | 0.2841 | 55.6818 | 0.0000 | 0.3571 | 0.7608 | 1.6084 |
| betmgm | us_retail | 358 | 288 | 80.4469 | 0.0000 | 5.3646 | 0.0000 | 0.0000 | 94.7917 | 97.5694 | 98.2639 | 5.8659 | 0.0000 | 57.5419 | 0.0000 | 0.4709 | 0.7862 | 1.4679 |
| betrivers | us_retail | 368 | 222 | 60.3261 | 0.0000 | 15.2026 | 0.0000 | 0.0000 | 88.7387 | 93.2432 | 95.9459 | 20.1087 | 0.0000 | 44.5652 | 0.0000 | 0.7744 | 0.6333 | 1.9859 |
| bovada | us_retail | 324 | 276 | 85.1852 | 0.0000 | 3.2246 | 0.0000 | 0.0000 | 96.7391 | 98.5507 | 99.2754 | 5.5556 | 0.0000 | 61.1111 | 0.0000 | 0.4242 | 0.8395 | 1.2602 |
| draftkings | us_retail | 382 | 290 | 75.9162 | 0.0000 | 1.6034 | 0.0000 | 0.0000 | 94.4828 | 97.5862 | 98.9655 | 7.0681 | 0.2618 | 52.3560 | 0.0000 | 0.3450 | 0.7452 | 1.6719 |
| fanatics | us_retail | 380 | 279 | 73.4211 | 0.0000 | -0.4839 | 0.0000 | 0.0000 | 96.7742 | 98.5663 | 99.2832 | 8.1579 | 0.2632 | 50.5263 | 0.0000 | 0.3333 | 0.7222 | 1.9061 |
| fanduel | us_retail | 389 | 279 | 71.7224 | 0.0000 | 8.8172 | 0.0000 | 0.0000 | 92.4731 | 96.4158 | 97.4910 | 6.4267 | 0.0000 | 48.5861 | 0.0000 | 0.5979 | 0.6893 | 1.8722 |
| mybookieag | us_retail | 231 | 183 | 79.2208 | 0.0000 | 7.5411 | 0.0000 | 0.0000 | 91.2568 | 96.7213 | 97.8142 | 12.1212 | 0.0000 | 48.9177 | 0.0000 | 0.6372 | 0.7492 | 0.9548 |
| williamhill_us | us_retail | 363 | 276 | 76.0331 | 0.0000 | 4.0036 | 0.0000 | 0.0000 | 93.8406 | 96.7391 | 97.8261 | 5.7851 | 0.2755 | 53.9945 | 0.0000 | 0.5102 | 0.7477 | 1.6012 |

## Lag by book group

| group | n_shocks | n_obs | n_moved | pct_moved | median_lag_min | mean_lag_min | pct_lead_before_detection | pct_full90 | median_lag90_min | mean_step90_snapshots | mean_cap_at_first_post_shock_snapshot | mean_abs_resid_vs_post_shock_consensus_pp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| intl_retail | 393 | 4621 | 3300 | 71.4131 | 0.0000 | 9.6500 | 0.0433 | 49.8377 | 0.0000 | 0.5667 | 0.6827 | 1.9880 |
| kalshi | 100 | 100 | 63 | 63.0000 | -25.6000 | -157.7429 | 54.0000 | 47.0000 | -25.6000 | 7.2766 | 0.5787 | 1.5024 |
| originator | 400 | 1173 | 1104 | 94.1176 | 0.0000 | 2.6132 | 0.0000 | 76.1296 | 0.0000 | 0.2329 | 0.9773 | 0.9161 |
| sharp_follower | 369 | 1160 | 994 | 85.6897 | 0.0000 | 4.0090 | 0.0862 | 64.3103 | 0.0000 | 0.2668 | 0.8760 | 1.0892 |
| us_retail | 395 | 2795 | 2093 | 74.8837 | 0.0000 | 5.2962 | 0.1073 | 52.1646 | 0.0000 | 0.4979 | 0.7374 | 1.6291 |
| us_retail_median | 400 | 2795 | 2093 | 74.8837 | 0.0000 | 5.2962 | 0.1073 | 52.1646 | 0.0000 | 0.4979 | 0.7374 | 1.6291 |
| intl_retail_median | 400 | 4621 | 3300 | 71.4131 | 0.0000 | 9.6500 | 0.0433 | 49.8377 | 0.0000 | 0.5667 | 0.6827 | 1.9880 |
| sharp_follower_median | 400 | 1160 | 994 | 85.6897 | 0.0000 | 4.0090 | 0.0862 | 64.3103 | 0.0000 | 0.2668 | 0.8760 | 1.0892 |

## Response curve by minutes since shock (captured fraction of shock; 1.0 = fully repriced; abs residual vs post-shock originator consensus)

| group | lag_bucket | n_obs | mean_captured_frac | median_captured_frac | mean_abs_resid_pp | pct_full90 |
|---|---|---|---|---|---|---|
| intl_retail | <=0m | 4495 | 0.6849 | 0.7776 | 1.9616 | 39.0879 |
| intl_retail | 0-30m | 1754 | 0.7036 | 0.7975 | 1.8488 | 42.5884 |
| intl_retail | 30-60m | 2418 | 0.7322 | 0.8124 | 2.2144 | 43.7552 |
| intl_retail | 60-90m | 1102 | 0.6033 | 0.6195 | 2.6674 | 36.0254 |
| intl_retail | 90-120m | 1137 | 0.6008 | 0.6424 | 2.6066 | 36.7634 |
| intl_retail | 120-240m | 2785 | 0.6406 | 0.6989 | 2.6725 | 38.9228 |
| intl_retail | 240-360m | 1549 | 0.8461 | 0.9250 | 1.4699 | 52.4855 |
| kalshi | <=0m | 608 | 0.4558 | 0.4344 | 2.0104 | 25.8224 |
| kalshi | 0-30m | 83 | 0.5872 | 0.6330 | 1.1615 | 33.7349 |
| kalshi | 30-60m | 63 | 0.4426 | 0.3450 | 1.4786 | 25.3968 |
| kalshi | 60-90m | 59 | 0.5019 | 0.3919 | 1.6526 | 27.1186 |
| kalshi | 90-120m | 65 | 0.4572 | 0.4432 | 1.9528 | 30.7692 |
| kalshi | 120-240m | 165 | 0.4182 | 0.1361 | 1.8427 | 26.0606 |
| kalshi | 240-360m | 85 | 0.2579 | 0.0162 | 2.3631 | 20.0000 |
| originator | <=0m | 1131 | 0.9768 | 1.0000 | 0.4653 | 69.6729 |
| originator | 0-30m | 438 | 0.9566 | 1.0000 | 0.9444 | 65.7534 |
| originator | 30-60m | 601 | 0.9501 | 1.0000 | 1.3302 | 65.2246 |
| originator | 60-90m | 277 | 0.9134 | 0.9914 | 1.6691 | 60.6498 |
| originator | 90-120m | 296 | 0.8704 | 0.9726 | 1.9971 | 59.7973 |
| originator | 120-240m | 698 | 0.9265 | 1.0000 | 1.7612 | 63.1805 |
| originator | 240-360m | 444 | 0.9713 | 0.9841 | 1.0388 | 60.8108 |
| sharp_follower | <=0m | 1115 | 0.8723 | 0.9589 | 0.9617 | 56.9507 |
| sharp_follower | 0-30m | 395 | 0.8853 | 0.9589 | 1.0647 | 57.2152 |
| sharp_follower | 30-60m | 579 | 0.9063 | 0.9925 | 1.3510 | 60.6218 |
| sharp_follower | 60-90m | 235 | 0.8856 | 1.0000 | 1.7218 | 60.0000 |
| sharp_follower | 90-120m | 279 | 0.8222 | 0.9271 | 1.9485 | 53.7634 |
| sharp_follower | 120-240m | 694 | 0.8641 | 0.9593 | 1.7620 | 54.8991 |
| sharp_follower | 240-360m | 502 | 0.9388 | 0.9593 | 0.9249 | 56.5737 |
| us_retail | <=0m | 2715 | 0.7358 | 0.8312 | 1.5784 | 42.7624 |
| us_retail | 0-30m | 1095 | 0.7108 | 0.8090 | 1.6461 | 42.2831 |
| us_retail | 30-60m | 1533 | 0.7458 | 0.8283 | 1.9429 | 44.6184 |
| us_retail | 60-90m | 755 | 0.6633 | 0.7693 | 2.3709 | 40.7947 |
| us_retail | 90-120m | 814 | 0.6769 | 0.7727 | 2.4352 | 41.6462 |
| us_retail | 120-240m | 2021 | 0.6908 | 0.7693 | 2.5101 | 42.1079 |
| us_retail | 240-360m | 1197 | 0.8329 | 0.9010 | 1.1960 | 50.5430 |

## Kalshi vs sharp originators (matched NBA shocks)

| n_matched_nba_shocks_kalshi_moved | median_kalshi_lag_min | median_originator_lag_min_on_same_shocks | median_kalshi_minus_originator_min |
|---|---|---|---|
| 63.0000 | -25.6000 | 0.0000 | -25.6000 |

## Lag by sport and group

| sport | group | n_moved | median_lag_min | p25_lag_min | p75_lag_min | pct_within_60m |
|---|---|---|---|---|---|---|
| nba | intl_retail | 1403 | 0.0000 | 0.0000 | 0.0000 | 96.8639 |
| nba | kalshi | 63 | -25.6000 | -245.6000 | -5.6000 | 88.8889 |
| nba | originator | 407 | 0.0000 | 0.0000 | 0.0000 | 99.0172 |
| nba | sharp_follower | 265 | 0.0000 | 0.0000 | 0.0000 | 96.2264 |
| nba | us_retail | 665 | 0.0000 | 0.0000 | 0.0000 | 97.8947 |
| ncaab | intl_retail | 360 | 0.0000 | 0.0000 | 0.0000 | 85.5556 |
| ncaab | originator | 209 | 0.0000 | 0.0000 | 0.0000 | 97.1292 |
| ncaab | sharp_follower | 220 | 0.0000 | 0.0000 | 0.0000 | 98.1818 |
| ncaab | us_retail | 486 | 0.0000 | 0.0000 | 0.0000 | 94.2387 |
| ncaaf | intl_retail | 203 | 0.0000 | 0.0000 | 0.0000 | 98.0296 |
| ncaaf | originator | 93 | 0.0000 | 0.0000 | 0.0000 | 98.9247 |
| ncaaf | sharp_follower | 113 | 0.0000 | 0.0000 | 0.0000 | 99.1150 |
| ncaaf | us_retail | 199 | 0.0000 | 0.0000 | 0.0000 | 99.4975 |
| nfl | intl_retail | 350 | 0.0000 | 0.0000 | 0.0000 | 98.5714 |
| nfl | originator | 114 | 0.0000 | 0.0000 | 0.0000 | 100.0000 |
| nfl | sharp_follower | 95 | 0.0000 | 0.0000 | 0.0000 | 97.8947 |
| nfl | us_retail | 227 | 0.0000 | 0.0000 | 0.0000 | 99.5595 |
| nhl | intl_retail | 984 | 0.0000 | 0.0000 | 0.0000 | 95.4268 |
| nhl | originator | 281 | 0.0000 | 0.0000 | 0.0000 | 99.6441 |
| nhl | sharp_follower | 301 | 0.0000 | 0.0000 | 0.0000 | 98.3389 |
| nhl | us_retail | 516 | 0.0000 | 0.0000 | 0.0000 | 96.5116 |

## NBA injury-news subsample (US retail median lag)

| news_flag | n_shocks | median_us_retail_lag_min | mean_us_retail_lag_min |
|---|---|---|---|
| False | 262 | 0.0000 | -0.5534 |
| True | 68 | 0.0000 | 1.9118 |

## Limitations

- Book snapshots are taken roughly hourly (median gap reported); lag estimates are quantized to that grid and are lower-bound/step-resolution estimates, not tick-level latencies.
- Moneyline (h2h) only; spreads/totals and player props not included in this lag pass.
- Dabble is not present in the allowed read-only local snapshots, so Dabble lag is not measured (data gap).
- Kalshi lag comparison is NBA-only (team-code mapping available); Kalshi snapshot ids are UTC timestamps.
- Shock detection uses originator consensus; aggressive originator moves that do not persist can create heterogeneous shock sets.
- Descriptive research only; no trading signal or ROI claim.
