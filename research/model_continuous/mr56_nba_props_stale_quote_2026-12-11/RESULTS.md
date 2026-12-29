# MR-56 RESULTS: the nightly "NBA props beat the last Kalshi ask" finding does not survive removing stale quotes
Scored 2026-12-11 ~8:10 AM PT. PREREG commit 94ac34c76. Paper only; nothing live touched; CALIBRATION_PREREG_V4 not edited.
Data: ../nightly_2026-12-11/health_rows_last.csv.gz (sha256 e8ac1bb5...2f87), sport=nba: 4,628 sides / 33 games / 7 dates (Dec 3-8, Dec 10; no Dec 9). p = served cal_p. lead = tip - logged_at.
Metric: gap = mean Brier(p) - Brier(ask); negative = model better. CI = game-clustered bootstrap, 2,000 draws, seed 20261211. Script score.py, output results.json.

## Reproduction checks (pass)
- Dec 10 all rows: -0.00226 [-0.00421, -0.00057], 1,857 / 13 games = nightly headline (CI differs in the 5th decimal from draw count).
- Blindspots: <=3h -0.00053 (3,615), >3h -0.00581 (1,013), 494 stale rows on Dec 10. All reproduced exactly on the point.

## Arms
| arm | n rows | games | dates | gap [95% CI] | dates with gap<0 |
|---|---|---|---|---|---|
| all rows, incl Dec 10 | 4,628 | 33 | 7 | -0.00169 [-0.00304, -0.00056] | 7/7 |
| all rows, excl Dec 10 | 2,771 | 20 | 6 | -0.00131 [-0.00317, -0.00016] | 6/6 |
| lead <=3h, incl Dec 10 | 3,615 | 33 | 7 | -0.00053 [-0.00143, +0.00007] | 6/7 |
| lead <=3h, excl Dec 10 | 2,252 | 20 | 6 | -0.00019 [-0.00072, +0.00029] | 5/6 |
| lead <=1h, incl Dec 10 | 2,698 | 33 | 7 | -0.00016 [-0.00060, +0.00023] | 5/7 |
| lead <=1h, excl Dec 10 | 1,664 | 20 | 6 | -0.00023 [-0.00087, +0.00034] | 4/6 |
| (desc) lead >3h stale, incl Dec 10 | 1,013 | 33 | 7 | -0.00581 [-0.01183, -0.00156] | 7/7 |
| (desc) lead >3h stale, excl Dec 10 | 519 | 20 | 6 | -0.00614 [-0.01822, -0.00015] | 6/6 |
| (desc) Dec 10 only, all | 1,857 | 13 | 1 | -0.00226 [-0.00421, -0.00057] | - |
| (desc) Dec 10 only, <=3h | 1,363 | 13 | 1 | -0.00109 [-0.00308, +0.00012] | - |
| (desc) Dec 10 only, <=1h | 1,034 | 13 | 1 | -0.00005 [-0.00057, +0.00045] | - |
| (desc) Dec 10 only, >3h | 494 | 13 | 1 | -0.00547 [-0.00963, -0.00140] | - |

Date-clustered bootstrap (descriptive): <=3h -0.00053 [-0.00089, +0.00005]; <=1h -0.00016 [-0.00052, +0.00007]; all -0.00169 [-0.00291, -0.00031]. Same conclusion.

## Per-date gap
| date | all | <=3h | <=1h | >3h stale (n) |
|---|---|---|---|---|
| Dec 3 | -0.00040 | +0.00066 | +0.00050 | -0.00557 (76) |
| Dec 4 | -0.00066 | -0.00035 | -0.00013 | -0.00165 (69) |
| Dec 5 | -0.00025 | -0.00026 | -0.00054 | -0.00024 (107) |
| Dec 6 | -0.00026 | -0.00026 | +0.00001 | -0.00028 (173) |
| Dec 7 | -0.00505 | -0.00054 | -0.00087 | -0.06756 (38) |
| Dec 8 | -0.00031 | -0.00034 | -0.00030 | -0.00015 (56) |
| Dec 10 | -0.00226 | -0.00109 | -0.00005 | -0.00547 (494) |

## Where the stale gain sits (post-hoc decomposition, descriptive)
- Stale rows (lead >3h) carry sum(bd) = -5.887 of the all-rows total -7.812 (75%), from 22% of rows.
- Of the stale sum, Dec 10 = -2.701 and Dec 7 = -2.567 (90% together). On Dec 7, 28 of 38 stale rows are one game (401937106), median lead 19.8h: hit 0.464 vs p 0.820 vs ask 0.891. A single game with a very old quote.
- Lead bins: (3,6]h -0.00056 [-0.00108, -0.00001] (507); >6h -0.01107 [-0.02222, -0.00295] (506; hit 0.708 vs p 0.771 vs ask 0.787). The stale gain is in quotes more than 6h old.
- Stale rows hit below both p and ask (all stale: hit 0.760, p 0.795, ask 0.804), as Blindspots said: the model is less wrong than an old ask, not right.

## By stat (secondary, Blindspots' own wording: assists at <=1h, CI upper <0 on >=6 dates)
| stat | all rows | <=3h | <=1h | <=1h excl Dec 10 |
|---|---|---|---|---|
| assists | -0.00307 [-0.00481, -0.00154] (903) | -0.00161 [-0.00304, -0.00048] (701) | -0.00093 [-0.00159, -0.00029] (506, 7 dates) | -0.00099 [-0.00192, -0.00015] (324, 6 dates) |
| rebounds | -0.00201 [-0.00400, -0.00043] (1,318) | -0.00052 [-0.00143, +0.00014] (1,011) | -0.00019 [-0.00080, +0.00039] (735) | -0.00050 [-0.00137, +0.00034] (464) |
| points | -0.00088 [-0.00207, +0.00017] (1,190) | +0.00011 [-0.00057, +0.00070] (893) | +0.00023 [-0.00054, +0.00101] (662) | +0.00006 [-0.00091, +0.00093] (418) |
| threes | -0.00110 [-0.00228, -0.00010] (1,217) | -0.00036 [-0.00159, +0.00049] (1,010) | +0.00003 [-0.00046, +0.00052] (795) | +0.00032 [-0.00015, +0.00077] (458) |

Assists passes Blindspots' stat-level test at <=1h (CI upper -0.00029 < 0, 7 dates; also without Dec 10). Rebounds fails it.

## Verdict (prereg rule)
- Qualifying arm <=3h, incl Dec 10: CI upper +0.00007, not below 0 -> FAIL (7 dates present).
- Qualifying arm <=1h, incl Dec 10: CI upper +0.00023, not below 0 -> FAIL (7 dates present).
- Excluding Dec 10 makes both fresh arms closer to zero, not better.
=> The NBA unshrunk exemption (w=1.00 on all four NBA prop stats) in CALIBRATION_PREREG_V4 is NOT justified by "NBA beats the ask". Recommend the V4 owner shrink NBA points, rebounds and threes toward the ask like the other sports. Recommendation only.

## Counterarguments
1. Assists is the exception: at <=1h it still beats the ask, -0.00093 [-0.00159, -0.00029], and without Dec 10 too. A blanket NBA shrink would drop a small assists edge. But assists was one of four stats in a secondary check, the effect is ~0.001 Brier, and it is on selected tracker rows over 33 games. Treat it as a candidate for its own preregistered forward test, not as grounds to keep w=1 for all NBA.
2. "Tie" is not "worse": fresh-quote gaps are slightly negative in point estimate. Shrinking toward the ask cannot hurt much if the model ties, but it removes the unshrunk claim; it does not prove the model is bad.
3. Filtering on lead changes the row mix (fresh rows hit ~0.84 vs stale ~0.76), so fresh and stale rows are different populations. This cuts both ways: it is exactly why "last pre-tip quote" is not a fair price benchmark when logging stops early.
4. Only 33 games and 7 dates, selected candidate rows; CIs are wide relative to effects of 0.0002-0.0005.
5. The >=6-dates condition was non-binding (all arms kept 6-7 dates); the CI condition decided.

## Confidence
- Moderate-high that the pooled significant NBA "edge vs last ask" is driven by stale quotes (fresh arms tie; 75% of the summed gain is in 22% stale rows; 90% of the stale sum is Dec 7 one game + Dec 10).
- Moderate that the V4 NBA w=1 exemption is unjustified for points, rebounds, threes.
- Low-moderate that assists keeps a small real edge near tip.
