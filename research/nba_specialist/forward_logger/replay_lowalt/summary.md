# NBA paper forward-test scorecard (DRY RUN — not holdout)

Generated 2026-12-16T20:48:04-08:00 PT. Dates: 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13. Paper only; nothing here is a betting signal until the preregistered gate passes.

## Holdout gate (target 100 clean games)

- Final games logged: 48 (holdout-eligible 0)
- Clean blowout-minutes games (T-5 close spread + confirmed starters both teams): **0 / 100**
- Clean Q/DTD-mixture games (injury snapshots at <=T-30 and <=T-5 + graded legs): **0 / 100**
- Legs graded 6574, DNP 0, ungraded 0, Kalshi-vs-box mismatches 0

## Q/DTD empirical play rates (consensus status at last pre-tip capture)

| Status | n | played | rate |
|---|---|---|---|

## (a) Low alt YES (ask >= .85): drop if hist_miss_rate >= 15% (n_prior >= 5)

- all: n=948 g=48 hit=0.900 ask=0.899 hit-ask=+0.001 CI[-0.019,+0.020] roi=-0.006
- kept: n=704 g=48 hit=0.913 ask=0.902 hit-ask=+0.012 CI[-0.008,+0.031] roi=+0.006
- dropped: n=244 g=47 hit=0.861 ask=0.891 hit-ask=-0.030 CI[-0.079,+0.014] roi=-0.041
- lowalt-threshold subset kept: n=641 g=48 hit=0.917 ask=0.903 hit-ask=+0.014 CI[-0.007,+0.035] roi=+0.009
- lowalt-threshold subset dropped: n=213 g=47 hit=0.869 ask=0.892 hit-ask=-0.023 CI[-0.075,+0.027] roi=-0.033

## (b) 0.6*cal_p + 0.4*(1 - hist_miss_rate) on low alt YES

- cal_p: n=942 g=48 mean_p=0.893 hit=0.900 Brier=0.0887 LL=0.3191
- blend40: n=942 g=48 mean_p=0.887 hit=0.900 Brier=0.0862 LL=0.3142
- raw: n=942 g=48 mean_p=0.852 hit=0.900 Brier=0.0887 LL=0.3214
- ask: n=942 g=48 mean_p=0.899 hit=0.900 Brier=0.0904 LL=0.3317
- Brier blend-cal: {'n': 942, 'games': 48, 'diff': -0.00254, 'ci': [-0.0065, 0.0006]}
- LogLoss blend-cal: {'n': 942, 'games': 48, 'diff': -0.00486, 'ci': [-0.0162, 0.005]}

## (c) model_below_ask filter (drop when cal_p < ask)

- low alt YES kept: n=187 g=45 hit=0.904 ask=0.888 hit-ask=+0.016 CI[-0.036,+0.058] roi=+0.010
- low alt YES dropped: n=761 g=48 hit=0.899 ask=0.901 hit-ask=-0.003 CI[-0.024,+0.018] roi=-0.010
- NO ask>=.85 kept: n=379 g=48 hit=0.884 ask=0.888 hit-ask=-0.004 CI[-0.035,+0.026] roi=-0.012
- NO ask>=.85 dropped: n=1883 g=48 hit=0.892 ask=0.917 hit-ask=-0.025 CI[-0.043,-0.009] roi=-0.033

## (d) >15% prior-miss trap filter (YES and NO)

- yes_ask85 kept: n=718 g=48 hit=0.914 ask=0.901 hit-ask=+0.012 CI[-0.006,+0.031] roi=+0.007
- yes_ask85 dropped: n=230 g=47 hit=0.857 ask=0.891 hit-ask=-0.035 CI[-0.085,+0.012] roi=-0.046
- yes_ask70_85 kept: n=344 g=48 hit=0.826 ask=0.797 hit-ask=+0.028 CI[-0.022,+0.075] roi=+0.021
- yes_ask70_85 dropped: n=950 g=48 hit=0.741 ask=0.764 hit-ask=-0.022 CI[-0.050,+0.003] roi=-0.045
- yes_all kept: n=1072 g=48 hit=0.884 ask=0.866 hit-ask=+0.018 CI[-0.002,+0.037] roi=+0.012
- yes_all dropped: n=1257 g=48 hit=0.756 ask=0.780 hit-ask=-0.024 CI[-0.049,-0.002] roi=-0.045
- no_ask85 kept: n=1780 g=48 hit=0.910 ask=0.918 hit-ask=-0.008 CI[-0.021,+0.005] roi=-0.014
- no_ask85 dropped: n=482 g=48 hit=0.820 ask=0.892 hit-ask=-0.072 CI[-0.130,-0.019] roi=-0.088
- no_ask70_85 kept: n=439 g=47 hit=0.797 ask=0.795 hit-ask=+0.003 CI[-0.047,+0.050] roi=-0.011
- no_ask70_85 dropped: n=1287 g=48 hit=0.728 ask=0.765 hit-ask=-0.037 CI[-0.065,-0.012] roi=-0.064
- no_all kept: n=2256 g=48 hit=0.883 ask=0.889 hit-ask=-0.006 CI[-0.021,+0.010] roi=-0.014
- no_all dropped: n=1989 g=48 hit=0.739 ask=0.781 hit-ask=-0.042 CI[-0.065,-0.020] roi=-0.068

## (e) 40-60c mid/main line calibration and anchor -> alt ladder

- YES mid: n=10 g=9 hit=0.700 ask=0.569 hit-ask=+0.131 CI[-0.173,+0.416] roi=+0.194
  - raw n=10 g=9 mean_p=0.734 hit=0.700 Brier=0.2165 LL=0.6282
  - cal n=10 g=9 mean_p=0.591 hit=0.700 Brier=0.2033 LL=0.5984
  - ask n=10 g=9 mean_p=0.569 hit=0.700 Brier=0.2050 LL=0.6024
- NO mid: n=54 g=32 hit=0.556 ask=0.556 hit-ask=+0.000 CI[-0.117,+0.123] roi=-0.030
  - raw n=54 g=32 mean_p=0.742 hit=0.556 Brier=0.2913 LL=0.7990
  - cal n=54 g=32 mean_p=0.580 hit=0.556 Brier=0.2430 LL=0.6790
  - ask n=54 g=32 mean_p=0.556 hit=0.556 Brier=0.2409 LL=0.6748

| raw p bin (mid legs) | n | mean raw | hit | ask |
|---|---|---|---|---|
| 0.7-0.8 | 58 | 0.7313 | 0.6034 | 0.5602 |
| 0.8-0.9 | 6 | 0.8358 | 0.3333 | 0.5333 |

- anchors raw_edge_ge10: n=64 g=36 hit=0.578 ask=0.558 hit-ask=+0.021 CI n/a(<5 games) roi=+0.006
  - same-ladder alt 70-85c: n=50 g=33 hit=0.820 ask=0.792 hit-ask=+0.028 CI[-0.078,+0.123] roi=+0.020
  - same-ladder alt 85-95c: n=15 g=14 hit=0.933 ask=0.904 hit-ask=+0.029 CI[-0.117,+0.105] roi=+0.026
- anchors cal_edge_ge10: n=0
  - same-ladder alt 70-85c: n=0
  - same-ladder alt 85-95c: n=0
- anchors all_anchors: n=64 g=36 hit=0.578 ask=0.558 hit-ask=+0.021 CI n/a(<5 games) roi=+0.006
  - same-ladder alt 70-85c: n=50 g=33 hit=0.820 ask=0.792 hit-ask=+0.028 CI[-0.078,+0.123] roi=+0.020
  - same-ladder alt 85-95c: n=15 g=14 hit=0.933 ask=0.904 hit-ask=+0.029 CI[-0.117,+0.105] roi=+0.026
- baseline all alt 70-85c: n=3020 g=48 hit=0.753 ask=0.773 hit-ask=-0.019 CI n/a(<5 games) roi=-0.040
- baseline all alt 85-95c: n=2570 g=48 hit=0.887 ask=0.894 hit-ask=-0.007 CI n/a(<5 games) roi=-0.015

## (f) 85-95% NO legs with a Q/DTD teammate (report item 6 watch cohort)

- with Q/DTD mate: n=0
  - cal n=0
  - raw n=0
  - p_mix n=0
- without: n=1736 g=48 hit=0.887 ask=0.904 hit-ask=-0.017 CI[-0.034,+0.001] roi=-0.025
- LL p_mix - raw: {'n': 0}

