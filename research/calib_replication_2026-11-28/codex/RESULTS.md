# Independent calibration replication

Seed 20261128; 2,000 percentile cluster bootstrap draws. Scores are leg-weighted means; bootstrap resamples whole test nights and retains all legs per sampled night. CI is for Brier(method) minus Brier(ask); negative favors method. Log loss uses probability clipping to [0.000001, 0.999999]. NA means unavailable or fewer than two test nights. No uncertainty interval adjusts for model fitting, model selection, or dependence across nights.

## Input audit

| measure | value |
| --- | --- |
| nightly files | 18 |
| first night | 2026-11-06 |
| last night | 2026-11-27 |
| raw rows | 62200 |
| wins | 26802 |
| losses | 33072 |
| voids | 2326 |
| eligible rows before deduplication | 59874 |
| duplicate night/ticker/side rows | 0 |
| conflicting duplicate keys | 0 |
| eligible unique side rows | 59874 |
| favorite rows | 26327 |
| singleton low-model tickers excluded from favorite sample | 7244 |

Family is PROP prefix versus SPREAD/TOTAL/ML prefix; unknown families are excluded. Favorite is the higher observed model probability per night/ticker, ties choose yes. A lone observed side is kept only if its model probability is at least 0.5, assuming complementary probabilities; missing favorite sides cannot be scored. Both-sides analysis keeps all eligible available sides, including singletons. Unsettled/void and missing/invalid model or ask rows are excluded. Ask is an executable-side price, not a no-vig probability. Grading files are not independent verification of actual outcomes.

| sport | nights | favorite legs | both sides | prop | game |
| --- | --- | --- | --- | --- | --- |
| nba | 17 | 20223 | 45540 | 20223 | 0 |
| nhl | 16 | 3678 | 8710 | 3678 | 0 |
| nfl | 7 | 2426 | 5624 | 1922 | 504 |

## Forward validation

The stack is fit separately per sport, pooling families and line types: sigmoid(intercept + b logit(model) + c logit(ask)), unpenalized leg-weighted maximum likelihood, on earlier sport nights only. Expanding folds require at least five earlier nights with that sport. The 70/30 split uses the first floor(0.7 × sport nights) for training and the rest for testing, independently per sport. Fixed weights are prespecified here; their original selection may have used this same sample. Production uses the coefficient file and the engine logit formula, without promotion gating, only for test dates ≥ 2026-11-10; no fallback where coefficients are absent. As production predictions may be missing, all other methods in its comparison are on their full test cell; where available, production uses the same rows. Reporting the coefficients is not a claim that the engine actually deploys them. Stack and weight fitting are separate for the two samples.

Each score cell contains Brier / log loss; each bracket is the 95% night-cluster CI for Brier difference from ask. Rows include sport totals and all observed family × type cells. Missing cells are listed after the tables. Fixed blend: NBA 0.13, NHL 0.35, NFL 0.00.

### favorite; expanding

| sport | family | type | n | nights | raw | ask | fixed | stack | production |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | all | all | 14080 | 12 | 0.2002 / 0.6282 [0.0056, 0.0109] | 0.1921 / 0.5685 | 0.1922 / 0.5686 [-0.0002, 0.0004] | 0.1923 / 0.5688 [-0.0002, 0.0004] | 0.2002 / 0.5998 [0.0067, 0.0097] |
| nba | prop | main | 4618 | 12 | 0.2490 / 0.7267 [0.0061, 0.0110] | 0.2407 / 0.6742 | 0.2408 / 0.6745 [-0.0002, 0.0005] | 0.2410 / 0.6748 [-0.0003, 0.0008] | 0.2463 / 0.6883 [0.0030, 0.0089] |
| nba | prop | alt | 9462 | 12 | 0.1764 / 0.5801 [0.0053, 0.0109] | 0.1684 / 0.5170 | 0.1685 / 0.5170 [-0.0003, 0.0003] | 0.1685 / 0.5170 [-0.0003, 0.0004] | 0.1777 / 0.5566 [0.0076, 0.0109] |
| nhl | all | all | 2841 | 11 | 0.1964 / 0.5748 [-0.0006, 0.0033] | 0.1949 / 0.5711 | 0.1949 / 0.5710 [-0.0008, 0.0007] | 0.1949 / 0.5716 [-0.0008, 0.0008] | NA |
| nhl | prop | main | 1622 | 11 | 0.2435 / 0.6801 [-0.0010, 0.0040] | 0.2417 / 0.6760 | 0.2418 / 0.6761 [-0.0009, 0.0008] | 0.2411 / 0.6747 [-0.0021, 0.0007] | NA |
| nhl | prop | alt | 1219 | 11 | 0.1338 / 0.4346 [-0.0006, 0.0027] | 0.1326 / 0.4314 | 0.1326 / 0.4312 [-0.0006, 0.0006] | 0.1335 / 0.4343 [-0.0002, 0.0019] | NA |
| nfl | all | all | 526 | 2 | 0.2272 / 0.6512 [0.0118, 0.0361] | 0.1990 / 0.5829 | 0.1990 / 0.5829 [0.0000, 0.0000] | 0.2011 / 0.5872 [0.0003, 0.0029] | 0.2067 / 0.6051 [0.0043, 0.0148] |
| nfl | prop | main | 70 | 2 | 0.2856 / 0.7692 [0.0278, 0.0457] | 0.2460 / 0.6833 | 0.2460 / 0.6833 [0.0000, 0.0000] | 0.2532 / 0.6984 [0.0017, 0.0102] | 0.2412 / 0.6774 [-0.0283, 0.0403] |
| nfl | prop | alt | 351 | 2 | 0.2116 / 0.6209 [0.0143, 0.0346] | 0.1836 / 0.5467 | 0.1836 / 0.5467 [0.0000, 0.0000] | 0.1855 / 0.5516 [0.0002, 0.0027] | 0.1942 / 0.5713 [0.0101, 0.0117] |
| nfl | game | main | 9 | 2 | 0.2484 / 0.6899 [-0.0733, 0.0685] | 0.2272 / 0.6450 | 0.2272 / 0.6450 [0.0000, 0.0000] | 0.2289 / 0.6488 [-0.0050, 0.0051] | 0.2265 / 0.6439 [-0.0118, 0.0215] |
| nfl | game | alt | 96 | 2 | 0.2396 / 0.6722 [-0.0021, 0.0318] | 0.2184 / 0.6363 | 0.2184 / 0.6363 [0.0000, 0.0000] | 0.2173 / 0.6303 [-0.0017, 0.0003] | 0.2254 / 0.6722 [0.0056, 0.0076] |

### favorite; split

| sport | family | type | n | nights | raw | ask | fixed | stack | production |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | all | all | 7372 | 6 | 0.1986 / 0.6180 [0.0026, 0.0119] | 0.1918 / 0.5673 | 0.1917 / 0.5671 [-0.0005, 0.0003] | 0.1917 / 0.5671 [-0.0006, 0.0003] | 0.1996 / 0.5970 [0.0056, 0.0108] |
| nba | prop | main | 2421 | 6 | 0.2458 / 0.7184 [0.0035, 0.0103] | 0.2391 / 0.6708 | 0.2390 / 0.6706 [-0.0005, 0.0004] | 0.2392 / 0.6710 [-0.0004, 0.0004] | 0.2438 / 0.6824 [0.0010, 0.0089] |
| nba | prop | alt | 4951 | 6 | 0.1756 / 0.5688 [0.0021, 0.0125] | 0.1687 / 0.5167 | 0.1686 / 0.5164 [-0.0006, 0.0003] | 0.1686 / 0.5164 [-0.0007, 0.0003] | 0.1780 / 0.5553 [0.0076, 0.0120] |
| nhl | all | all | 1121 | 5 | 0.1916 / 0.5618 [-0.0005, 0.0036] | 0.1898 / 0.5587 | 0.1897 / 0.5580 [-0.0009, 0.0004] | 0.1891 / 0.5572 [-0.0019, 0.0001] | NA |
| nhl | prop | main | 622 | 5 | 0.2427 / 0.6785 [-0.0018, 0.0050] | 0.2406 / 0.6738 | 0.2404 / 0.6734 [-0.0015, 0.0006] | 0.2394 / 0.6713 [-0.0037, 0.0005] | NA |
| nhl | prop | alt | 499 | 5 | 0.1279 / 0.4164 [-0.0009, 0.0033] | 0.1264 / 0.4151 | 0.1264 / 0.4142 [-0.0008, 0.0006] | 0.1264 / 0.4148 [-0.0006, 0.0005] | NA |
| nfl | all | all | 714 | 3 | 0.2226 / 0.6405 [0.0118, 0.0361] | 0.1965 / 0.5768 | 0.1965 / 0.5768 [0.0000, 0.0000] | 0.1985 / 0.5813 [0.0009, 0.0031] | 0.2073 / 0.6039 [0.0043, 0.0192] |
| nfl | prop | main | 93 | 3 | 0.2754 / 0.7480 [-0.0122, 0.0457] | 0.2487 / 0.6892 | 0.2487 / 0.6892 [0.0000, 0.0000] | 0.2536 / 0.6996 [-0.0041, 0.0106] | 0.2630 / 0.7246 [-0.0283, 0.0726] |
| nfl | prop | alt | 479 | 3 | 0.2074 / 0.6105 [0.0139, 0.0346] | 0.1831 / 0.5461 | 0.1831 / 0.5461 [0.0000, 0.0000] | 0.1851 / 0.5511 [0.0006, 0.0030] | 0.1952 / 0.5734 [0.0101, 0.0159] |
| nfl | game | main | 12 | 3 | 0.2478 / 0.6886 [-0.0733, 0.0685] | 0.2246 / 0.6402 | 0.2246 / 0.6402 [0.0000, 0.0000] | 0.2298 / 0.6510 [-0.0053, 0.0150] | 0.2186 / 0.6284 [-0.0218, 0.0215] |
| nfl | game | alt | 130 | 3 | 0.2384 / 0.6698 [-0.0021, 0.0642] | 0.2059 / 0.6038 | 0.2059 / 0.6038 [0.0000, 0.0000] | 0.2060 / 0.6016 [-0.0017, 0.0022] | 0.2109 / 0.6277 [-0.0009, 0.0073] |

### both-sides; expanding

| sport | family | type | n | nights | raw | ask | fixed | stack | production |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | all | all | 31633 | 12 | 0.1853 / 0.5861 [0.0046, 0.0091] | 0.1787 / 0.5349 | 0.1786 / 0.5346 [-0.0003, 0.0002] | 0.1786 / 0.5346 [-0.0002, 0.0002] | 0.1831 / 0.5517 [0.0034, 0.0055] |
| nba | prop | main | 9247 | 12 | 0.2488 / 0.7262 [0.0049, 0.0109] | 0.2413 / 0.6756 | 0.2411 / 0.6752 [-0.0005, 0.0003] | 0.2414 / 0.6759 [-0.0001, 0.0005] | 0.2455 / 0.6858 [0.0024, 0.0061] |
| nba | prop | alt | 22386 | 12 | 0.1590 / 0.5282 [0.0041, 0.0086] | 0.1528 / 0.4768 | 0.1528 / 0.4765 [-0.0003, 0.0002] | 0.1527 / 0.4763 [-0.0003, 0.0001] | 0.1573 / 0.4963 [0.0033, 0.0056] |
| nhl | all | all | 6724 | 11 | 0.1763 / 0.5252 [-0.0010, 0.0030] | 0.1751 / 0.5229 | 0.1749 / 0.5219 [-0.0009, 0.0005] | 0.1751 / 0.5225 [-0.0008, 0.0008] | NA |
| nhl | prop | main | 3256 | 11 | 0.2432 / 0.6795 [-0.0007, 0.0047] | 0.2410 / 0.6747 | 0.2410 / 0.6747 [-0.0010, 0.0010] | 0.2413 / 0.6752 [-0.0007, 0.0013] | NA |
| nhl | prop | alt | 3468 | 11 | 0.1134 / 0.3803 [-0.0017, 0.0018] | 0.1133 / 0.3804 | 0.1128 / 0.3785 [-0.0011, 0.0002] | 0.1130 / 0.3792 [-0.0010, 0.0005] | NA |
| nfl | all | all | 1229 | 2 | 0.2043 / 0.5937 [0.0084, 0.0334] | 0.1791 / 0.5339 | 0.1791 / 0.5339 [0.0000, 0.0000] | 0.1803 / 0.5359 [-0.0007, 0.0021] | 0.1994 / 0.6027 [0.0197, 0.0215] |
| nfl | prop | main | 140 | 2 | 0.2856 / 0.7692 [0.0280, 0.0476] | 0.2447 / 0.6808 | 0.2447 / 0.6808 [0.0000, 0.0000] | 0.2477 / 0.6871 [0.0006, 0.0042] | 0.2913 / 0.7890 [0.0462, 0.0474] |
| nfl | prop | alt | 857 | 2 | 0.1812 / 0.5433 [0.0133, 0.0293] | 0.1572 / 0.4790 | 0.1572 / 0.4790 [0.0000, 0.0000] | 0.1588 / 0.4831 [-0.0001, 0.0025] | 0.1762 / 0.5444 [0.0183, 0.0194] |
| nfl | game | main | 18 | 2 | 0.2484 / 0.6899 [-0.0710, 0.0675] | 0.2270 / 0.6447 | 0.2270 / 0.6447 [0.0000, 0.0000] | 0.2285 / 0.6481 [-0.0071, 0.0057] | 0.2269 / 0.6462 [-0.0151, 0.0300] |
| nfl | game | alt | 214 | 2 | 0.2397 / 0.6723 [-0.0188, 0.0376] | 0.2200 / 0.6483 | 0.2200 / 0.6483 [0.0000, 0.0000] | 0.2181 / 0.6390 [-0.0036, -0.0011] | 0.2297 / 0.7108 [0.0070, 0.0156] |

### both-sides; split

| sport | family | type | n | nights | raw | ask | fixed | stack | production |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | all | all | 16569 | 6 | 0.1831 / 0.5758 [0.0021, 0.0092] | 0.1780 / 0.5328 | 0.1777 / 0.5320 [-0.0006, 0.0001] | 0.1777 / 0.5319 [-0.0004, -0.0001] | 0.1820 / 0.5480 [0.0028, 0.0059] |
| nba | prop | main | 4850 | 6 | 0.2456 / 0.7178 [0.0020, 0.0096] | 0.2401 / 0.6731 | 0.2396 / 0.6721 [-0.0009, 0.0000] | 0.2399 / 0.6727 [-0.0004, 0.0001] | 0.2437 / 0.6820 [0.0013, 0.0059] |
| nba | prop | alt | 11719 | 6 | 0.1573 / 0.5170 [0.0017, 0.0093] | 0.1523 / 0.4748 | 0.1520 / 0.4740 [-0.0005, 0.0001] | 0.1520 / 0.4737 [-0.0004, -0.0002] | 0.1565 / 0.4926 [0.0030, 0.0062] |
| nhl | all | all | 2615 | 5 | 0.1716 / 0.5119 [-0.0009, 0.0026] | 0.1706 / 0.5114 | 0.1701 / 0.5094 [-0.0012, -0.0000] | 0.1700 / 0.5094 [-0.0008, -0.0004] | NA |
| nhl | prop | main | 1245 | 5 | 0.2422 / 0.6773 [-0.0018, 0.0061] | 0.2400 / 0.6727 | 0.2397 / 0.6719 [-0.0017, 0.0008] | 0.2396 / 0.6718 [-0.0008, -0.0001] | NA |
| nhl | prop | alt | 1370 | 5 | 0.1076 / 0.3616 [-0.0018, 0.0018] | 0.1075 / 0.3649 | 0.1069 / 0.3617 [-0.0013, 0.0001] | 0.1068 / 0.3617 [-0.0012, -0.0003] | NA |
| nfl | all | all | 1671 | 3 | 0.2006 / 0.5861 [0.0084, 0.0334] | 0.1766 / 0.5277 | 0.1766 / 0.5277 [0.0000, 0.0000] | 0.1778 / 0.5300 [-0.0010, 0.0023] | 0.1965 / 0.5946 [0.0187, 0.0215] |
| nfl | prop | main | 186 | 3 | 0.2754 / 0.7480 [-0.0129, 0.0476] | 0.2479 / 0.6877 | 0.2479 / 0.6877 [0.0000, 0.0000] | 0.2497 / 0.6916 [-0.0028, 0.0046] | 0.2949 / 0.7972 [0.0462, 0.0482] |
| nfl | prop | alt | 1172 | 3 | 0.1786 / 0.5380 [0.0118, 0.0293] | 0.1578 / 0.4815 | 0.1578 / 0.4815 [0.0000, 0.0000] | 0.1594 / 0.4858 [-0.0001, 0.0028] | 0.1769 / 0.5490 [0.0183, 0.0195] |
| nfl | game | main | 24 | 3 | 0.2478 / 0.6886 [-0.0710, 0.0675] | 0.2240 / 0.6390 | 0.2240 / 0.6390 [0.0000, 0.0000] | 0.2257 / 0.6427 [-0.0107, 0.0066] | 0.2211 / 0.6344 [-0.0151, 0.0300] |
| nfl | game | alt | 289 | 3 | 0.2378 / 0.6687 [-0.0188, 0.0774] | 0.2032 / 0.6026 | 0.2032 / 0.6026 [0.0000, 0.0000] | 0.2019 / 0.5959 [-0.0055, 0.0025] | 0.2103 / 0.6458 [-0.0003, 0.0156] |

NBA game and NHL game cells have no eligible observations in these inputs. NHL prop has no production coefficients. NFL expanding test begins only after its fifth observed NFL night; small test-night counts limit inference. Score estimates reflect graded and quoted legs, not a random sample of all markets. Training nights are defined by slate date, not verified timestamp of label availability; the Nov 15 grade file is dated Nov 17, so on Nov 17 a before-game fit is not established.

## Best linear weight stability

Brier-optimal w in [0,1], leg-weighted, on favorite rows per sport pooling families/types. Expanding values are computed on each fold’s training nights, never the test night; leave-one-night-out weights use all other nights and are descriptive, not forward validation. Ranges report minima and maxima; boundaries indicate constrained optima.

| sport | nights | exp folds | train min | train max | test oracle min | test oracle max | LOO fits | LOO min | LOO max | full w |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | 17 | 12 | 0.0000 | 0.0972 | 0.0000 | 0.5841 | 17 | 0.0337 | 0.0786 | 0.0547 |
| nhl | 16 | 11 | 0.1335 | 0.7319 | 0.0000 | 1.0000 | 16 | 0.0468 | 0.2847 | 0.1808 |
| nfl | 7 | 2 | 0.1004 | 0.1466 | 0.0000 | 0.2466 | 7 | 0.0298 | 0.1728 | 0.1067 |

The test-oracle weight minimizes Brier on each test night using its outcomes, and is shown solely as a descriptive measure of variation; it is never used for forward predictions.

Expanding weights by test date:

| sport | test night | training nights | training w | test oracle w |
| --- | --- | --- | --- | --- |
| nba | 2026-11-14 | 5 | 0.0972 | 0.0000 |
| nba | 2026-11-15 | 6 | 0.0473 | 0.0000 |
| nba | 2026-11-17 | 7 | 0.0000 | 0.0000 |
| nba | 2026-11-18 | 8 | 0.0000 | 0.1280 |
| nba | 2026-11-19 | 9 | 0.0122 | 0.0000 |
| nba | 2026-11-20 | 10 | 0.0074 | 0.1113 |
| nba | 2026-11-21 | 11 | 0.0192 | 0.0000 |
| nba | 2026-11-22 | 12 | 0.0000 | 0.5841 |
| nba | 2026-11-23 | 13 | 0.0273 | 0.2226 |
| nba | 2026-11-24 | 14 | 0.0491 | 0.4925 |
| nba | 2026-11-25 | 15 | 0.0579 | 0.0457 |
| nba | 2026-11-27 | 16 | 0.0571 | 0.0345 |
| nhl | 2026-11-14 | 5 | 0.2705 | 1.0000 |
| nhl | 2026-11-15 | 6 | 0.7319 | 0.4878 |
| nhl | 2026-11-17 | 7 | 0.7008 | 0.0000 |
| nhl | 2026-11-18 | 8 | 0.3244 | 1.0000 |
| nhl | 2026-11-19 | 9 | 0.3673 | 0.1926 |
| nhl | 2026-11-21 | 10 | 0.3327 | 0.0000 |
| nhl | 2026-11-22 | 11 | 0.1451 | 0.6110 |
| nhl | 2026-11-23 | 12 | 0.1773 | 0.0000 |
| nhl | 2026-11-24 | 13 | 0.1386 | 0.6018 |
| nhl | 2026-11-25 | 14 | 0.1609 | 0.0151 |
| nhl | 2026-11-27 | 15 | 0.1335 | 0.5415 |
| nfl | 2026-11-26 | 5 | 0.1466 | 0.0000 |
| nfl | 2026-11-27 | 6 | 0.1004 | 0.2466 |

## Reliability and high-probability substitution

Descriptive, all eligible favorite observations, not out-of-sample model-selection evidence. Bins are left-closed/right-open except the last includes 1. Brier and log-loss changes are replacement minus raw model, first within the flagged group and then across all sport legs (only flagged predictions are replaced). Negative is improvement. The NFL [0.80,0.90) row is separate.

| sport | model bin | n | nights | hit | mean model | mean ask |
| --- | --- | --- | --- | --- | --- | --- |
| nba | 0.50–0.60 | 4821 | 17 | 0.5642 | 0.5507 | 0.5643 |
| nba | 0.60–0.70 | 4945 | 17 | 0.6532 | 0.6504 | 0.6686 |
| nba | 0.70–0.80 | 5294 | 17 | 0.7584 | 0.7506 | 0.7669 |
| nba | 0.80–0.90 | 4513 | 17 | 0.8278 | 0.8442 | 0.8409 |
| nba | 0.90–0.95 | 471 | 17 | 0.8174 | 0.9161 | 0.8696 |
| nba | 0.95–1.00 | 179 | 14 | 0.6034 | 0.9918 | 0.6037 |
| nhl | 0.50–0.60 | 1087 | 16 | 0.5087 | 0.5499 | 0.5559 |
| nhl | 0.60–0.70 | 875 | 16 | 0.6331 | 0.6444 | 0.6435 |
| nhl | 0.70–0.80 | 591 | 16 | 0.7293 | 0.7492 | 0.7394 |
| nhl | 0.80–0.90 | 854 | 16 | 0.8349 | 0.8543 | 0.8426 |
| nhl | 0.90–0.95 | 256 | 16 | 0.9297 | 0.9166 | 0.8831 |
| nhl | 0.95–1.00 | 15 | 7 | 0.8667 | 0.9592 | 0.8847 |
| nfl | 0.50–0.60 | 867 | 7 | 0.5871 | 0.5367 | 0.5948 |
| nfl | 0.60–0.70 | 358 | 7 | 0.6145 | 0.6520 | 0.5888 |
| nfl | 0.70–0.80 | 387 | 7 | 0.6667 | 0.7486 | 0.6525 |
| nfl | 0.80–0.90 | 407 | 7 | 0.7174 | 0.8498 | 0.7232 |
| nfl | 0.90–0.95 | 218 | 7 | 0.7890 | 0.9235 | 0.7867 |
| nfl | 0.95–1.00 | 189 | 7 | 0.8201 | 0.9731 | 0.8172 |

| sport | bin | n | nights | hit | mean model | mean ask | group ΔBrier | group Δlogloss | all ΔBrier | all Δlogloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | >=0.95 | 179 | 14 | 0.6034 | 0.9918 | 0.6037 | -0.2108 | -4.5855 | -0.0019 | -0.0406 |
| nhl | >=0.95 | 15 | 7 | 0.8667 | 0.9592 | 0.8847 | -0.0072 | -0.0482 | -0.0000 | -0.0002 |
| nfl | >=0.95 | 189 | 7 | 0.8201 | 0.9731 | 0.8172 | -0.0266 | -0.2120 | -0.0021 | -0.0165 |
| nfl | [0.80,0.90) | 407 | 7 | 0.7174 | 0.8498 | 0.7232 | -0.0312 | -0.0935 | -0.0052 | -0.0157 |

For the NBA ≥0.95 favorite group, counts at model ≥ 0.999999 and corresponding losses are shown below. Log loss for those losses depends directly on the clipping threshold; Brier is essentially unaffected.

| sport | model >= 0.999999 | losses |
| --- | --- | --- |
| nba | 143 | 65 |
| nhl | 0 | 0 |
| nfl | 0 | 0 |

## Real-leg source checks

| measure | value |
| --- | --- |
| graded records | 2089 |
| distinct referenced file names | 127 |
| records with referenced data/real_bets file | 1949 |
| records matching ticker/side in referenced file | 1949 |
| ask matches / comparable | 988 / 988 |
| model matches / comparable | 1267 / 1267 |
| ticker/side also found in a receipt | 961 |
| outcome matches / overlapping nightly grades | 397 / 397 |
| receipt files read | 102 |

Comparison of price/model checks uses absolute tolerances 0.0051 and 0.0011, respectively; asks over 1 are converted from cents. Receipt membership is ticker/side presence and does not establish a fill for a particular referenced leg. Nightly grade overlap is a consistency check, not independent outcome verification. Grade provenance includes historical reconstructed rules and live bets, and the file is a selected/deduplicated derivative rather than raw fills; it is not pooled into the forward paper tests. Raw receipt files do not generally contain settled outcomes. Live flags and source labels are those in the derivative, not independently established.

| source | live | n |
| --- | --- | --- |
| real_bets | False | 1034 |
| real_bets | True | 81 |
| rules_eval_final | False | 215 |
| rules_eval_hist | False | 759 |

| sport | model | n | hit | mean model | mean ask | model Brier | ask Brier | model logloss | ask logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | all | 906 | 0.8422 | 0.8080 | 0.8266 | 0.1282 | 0.1195 | 0.4251 | 0.3933 |
| nba | >=0.95 | 50 | 0.9000 | 0.9721 | 0.8786 | 0.0953 | 0.0780 | 0.3939 | 0.2675 |
| nhl | all | 370 | 0.8243 | 0.8420 | 0.8260 | 0.1376 | 0.1370 | 0.4412 | 0.4407 |
| nhl | >=0.95 | 12 | 0.9167 | 0.9639 | 0.9342 | 0.0798 | 0.0767 | 0.3266 | 0.2840 |
| nfl | all | 186 | 0.8226 | 0.7858 | 0.8492 | 0.1463 | 0.1217 | 0.4701 | 0.3802 |
| nfl | >=0.95 | 6 | 1.0000 | 0.9750 | 0.9550 | 0.0008 | 0.0032 | 0.0254 | 0.0467 |

## RFQ haircut

One observation per RFQ with at least one positive recorded maker quote; choose the highest maker multiplier, before fees. The quote file stores normalized quote ratios, so maker multiplier is reconstructed as max(quote ratios) × recorded posted; strict analysis divides this by the independently recomputed product-of-asks posted from an RFQ-matched receipt. The source ratios are rounded and raw quote provenance is heterogeneous. The strict receipt subset is selected and is not representative of all requests; recorded posted includes estimates in the supplementary sample. Dates are recorded RFQ dates. No clipping of ratios or predictions; ratios can exceed 1. The flat baseline is the training median ratio. MAE is on ratio scale, and the log-linear fit is OLS on log ratio; its slope interval resamples training dates, not individual quotes. Excluded no-quote requests have no observed maker multiplier.

| measure | value |
| --- | --- |
| RFQ records | 272 |
| date + posted + positive quotes | 78 |
| linked receipt with full asks and matching RFQ | 47 |
| rebuilt/recorded posted within 1% | 47 |
| complete-date records matched to combo ledger RFQ | 39 |
| combo ledger records | 111 |

| sample | RFQs | dates | train n | test n | last train | first test | intercept | slope | slope CI low | slope CI high | 10x multiplier | fit MAE | median MAE | train median | placed n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| receipt-rebuilt | 47 | 8 | 31 | 16 | 2026-11-25 | 2026-11-26 | 0.4579 | -0.2736 | -0.3858 | -0.1521 | 0.5326 | 0.1960 | 0.2525 | 0.5718 | 47 |
| recorded-posted | 78 | 13 | 57 | 21 | 2026-11-23 | 2026-11-25 | 0.9141 | -0.3395 | -0.5482 | -0.1161 | 0.4577 | 0.1938 | 0.2511 | 0.5980 | 77 |

The 10x value is 10^slope: a multiplicative change in quoted/posted ratio for a 10-fold increase in posted payout. This is not a causal estimate; quote availability, RFQ selection, date drift, leg correlation, and fee differences may confound it. The recorded-posted sample is a sensitivity analysis, not independently reconstructed for every RFQ. Some RFQs with a filled ratio but no list of maker quotes are excluded. Best quote may not be the accepted quote; filled-only records do not stand in for observed maker quote lists.

