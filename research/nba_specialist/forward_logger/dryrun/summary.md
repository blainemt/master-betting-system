# NBA paper forward-test scorecard (DRY RUN — not holdout)

Generated 2026-12-17T08:18:43-08:00 PT. Dates: 2026-12-16. Paper only; nothing here is a betting signal until the preregistered gate passes.

## Holdout gate (target 100 clean games)

- Final games logged: 13 (holdout-eligible 0)
- Clean blowout-minutes games (T-5 close spread + confirmed starters both teams): **0 / 100**
- Clean Q/DTD-mixture games (injury snapshots at <=T-30 and <=T-5 + graded legs): **0 / 100**
- Legs graded 264, DNP 170, ungraded 5256, Kalshi-vs-box mismatches 0

## Q/DTD empirical play rates (consensus status at last pre-tip capture)

| Status | n | played | rate |
|---|---|---|---|
| AVAILABLE | 22 | 19 | 0.864 |
| DTD | 1 | 0 | 0.0 |
| OUT | 124 | 0 | 0.0 |
| QUESTIONABLE | 1 | 1 | 1.0 |

## (a) Low alt YES (ask >= .85): drop if hist_miss_rate >= 15% (n_prior >= 5)

- all: n=6 g=1 hit=0.833 ask=0.937 hit-ask=-0.103 CI n/a(<5 games) roi=-0.114
- kept: n=0
- dropped: n=6 g=1 hit=0.833 ask=0.937 hit-ask=-0.103 CI n/a(<5 games) roi=-0.114
- lowalt-threshold subset kept: n=0
- lowalt-threshold subset dropped: n=3 g=1 hit=0.667 ask=0.957 hit-ask=-0.290 CI n/a(<5 games) roi=-0.305

## (b) 0.6*cal_p + 0.4*(1 - hist_miss_rate) on low alt YES

- cal_p: n=4 g=1 mean_p=0.881 hit=0.750 Brier=0.2196 LL=0.6938
- blend40: n=4 g=1 mean_p=0.714 hit=0.750 Brier=0.2584 LL=0.7352
- raw: n=4 g=1 mean_p=0.483 hit=0.750 Brier=0.4920 LL=1.2826
- ask: n=4 g=1 mean_p=0.940 hit=0.750 Brier=0.2150 LL=0.6733
- Brier blend-cal: {'n': 4, 'games': 1, 'diff': 0.03886, 'ci': None}
- LogLoss blend-cal: {'n': 4, 'games': 1, 'diff': 0.04148, 'ci': None}

## (c) model_below_ask filter (drop when cal_p < ask)

- low alt YES kept: n=0
- low alt YES dropped: n=4 g=1 hit=0.750 ask=0.940 hit-ask=-0.190 CI n/a(<5 games) roi=-0.205
- NO ask>=.85 kept: n=1 g=1 hit=1.000 ask=0.890 hit-ask=+0.110 CI n/a(<5 games) roi=+0.115
- NO ask>=.85 dropped: n=49 g=1 hit=0.980 ask=0.954 hit-ask=+0.025 CI n/a(<5 games) roi=+0.023

## (d) >15% prior-miss trap filter (YES and NO)

- yes_ask85 kept: n=0
- yes_ask85 dropped: n=6 g=1 hit=0.833 ask=0.937 hit-ask=-0.103 CI n/a(<5 games) roi=-0.114
- yes_ask70_85 kept: n=0
- yes_ask70_85 dropped: n=6 g=1 hit=0.500 ask=0.763 hit-ask=-0.263 CI n/a(<5 games) roi=-0.356
- yes_all kept: n=4 g=1 hit=0.000 ask=0.290 hit-ask=-0.290 CI n/a(<5 games) roi=-1.000
- yes_all dropped: n=127 g=1 hit=0.142 ask=0.227 hit-ask=-0.085 CI n/a(<5 games) roi=-0.395
- no_ask85 kept: n=23 g=1 hit=0.870 ask=0.960 hit-ask=-0.091 CI n/a(<5 games) roi=-0.097
- no_ask85 dropped: n=37 g=1 hit=0.973 ask=0.948 hit-ask=+0.025 CI n/a(<5 games) roi=+0.023
- no_ask70_85 kept: n=2 g=1 hit=1.000 ask=0.770 hit-ask=+0.230 CI n/a(<5 games) roi=+0.278
- no_ask70_85 dropped: n=6 g=1 hit=0.833 ask=0.805 hit-ask=+0.028 CI n/a(<5 games) roi=+0.021
- no_all kept: n=37 g=1 hit=0.622 ask=0.684 hit-ask=-0.063 CI n/a(<5 games) roi=-0.097
- no_all dropped: n=96 g=1 hit=0.469 ask=0.486 hit-ask=-0.017 CI n/a(<5 games) roi=-0.045

## (e) 40-60c mid/main line calibration and anchor -> alt ladder

- YES mid: n=12 g=1 hit=0.417 ask=0.509 hit-ask=-0.092 CI n/a(<5 games) roi=-0.209
  - raw n=12 g=1 mean_p=0.215 hit=0.417 Brier=0.1671 LL=0.5039
  - cal n=9 g=1 mean_p=0.476 hit=0.556 Brier=0.2164 LL=0.6251
  - ask n=12 g=1 mean_p=0.509 hit=0.417 Brier=0.2383 LL=0.6696
- NO mid: n=9 g=1 hit=0.444 ask=0.484 hit-ask=-0.040 CI n/a(<5 games) roi=-0.114
  - raw n=9 g=1 mean_p=0.500 hit=0.444 Brier=0.3190 LL=0.8869
  - cal n=9 g=1 mean_p=0.486 hit=0.444 Brier=0.2609 LL=0.7150
  - ask n=9 g=1 mean_p=0.484 hit=0.444 Brier=0.2574 LL=0.7078

| raw p bin (mid legs) | n | mean raw | hit | ask |
|---|---|---|---|---|
| 0.0-0.1 | 7 | 0.0616 | 0.2857 | 0.5086 |
| 0.1-0.2 | 2 | 0.1431 | 0.0 | 0.47 |
| 0.3-0.4 | 4 | 0.3671 | 0.5 | 0.4725 |
| 0.4-0.5 | 1 | 0.4307 | 1.0 | 0.49 |
| 0.5-0.6 | 3 | 0.579 | 0.3333 | 0.4533 |
| 0.6-0.7 | 3 | 0.6367 | 0.6667 | 0.5633 |
| 0.8-0.9 | 1 | 0.8167 | 1.0 | 0.54 |

- anchors raw_edge_ge10: n=4 g=1 hit=0.500 ask=0.480 hit-ask=+0.020 roi=+0.006
  - same-ladder alt 70-85c: n=0
  - same-ladder alt 85-95c: n=3 g=1 hit=1.000 ask=0.903 hit-ask=+0.097 CI n/a(<5 games) roi=+0.100
- anchors cal_edge_ge10: n=0
  - same-ladder alt 70-85c: n=0
  - same-ladder alt 85-95c: n=0
- anchors all_anchors: n=21 g=1 hit=0.429 ask=0.499 hit-ask=-0.070 roi=-0.169
  - same-ladder alt 70-85c: n=0
  - same-ladder alt 85-95c: n=8 g=1 hit=0.875 ask=0.909 hit-ask=-0.034 CI n/a(<5 games) roi=-0.043
- baseline all alt 70-85c: n=14 g=1 hit=0.714 ask=0.782 hit-ask=-0.068 roi=-0.100
- baseline all alt 85-95c: n=26 g=1 hit=0.846 ask=0.910 hit-ask=-0.064 roi=-0.076

## (f) 85-95% NO legs with a Q/DTD teammate (report item 6 watch cohort)

- with Q/DTD mate: n=0
  - cal n=0
  - raw n=0
  - p_mix n=0
- without: n=28 g=1 hit=0.964 ask=0.939 hit-ask=+0.025 CI n/a(<5 games) roi=+0.022
- LL p_mix - raw: {'n': 0}

