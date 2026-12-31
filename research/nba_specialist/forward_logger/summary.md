# NBA paper forward-test scorecard (forward holdout from 2026-12-17)

Generated 2026-12-26T08:15:46-08:00 PT. Dates: 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25. Paper only; nothing here is a betting signal until the preregistered gate passes.

## Holdout gate (target 100 clean games)

- Final games logged: 62 (holdout-eligible 62)
- Clean blowout-minutes games (T-5 close spread + confirmed starters both teams): **44 / 100**
- Clean Q/DTD-mixture games (injury snapshots at <=T-30 and <=T-5 + graded legs): **45 / 100**
- Legs graded 18978, DNP 340, ungraded 126, Kalshi-vs-box mismatches 4

## Q/DTD empirical play rates (consensus status at last pre-tip capture)

| Status | n | played | rate |
|---|---|---|---|
| AVAILABLE | 82 | 69 | 0.841 |
| DTD | 3 | 0 | 0.0 |
| OUT | 465 | 0 | 0.0 |
| PROBABLE | 2 | 1 | 0.5 |
| QUESTIONABLE | 1 | 1 | 1.0 |

## (a) Low alt YES (ask >= .85): drop if hist_miss_rate >= 15% (n_prior >= 5)

- all: n=1098 g=46 hit=0.899 ask=0.907 hit-ask=-0.008 CI[-0.030,+0.017] roi=-0.015
- kept: n=770 g=46 hit=0.916 ask=0.915 hit-ask=+0.000 CI[-0.025,+0.022] roi=-0.006
- dropped: n=328 g=46 hit=0.860 ask=0.887 hit-ask=-0.027 CI[-0.060,+0.009] roi=-0.038
- lowalt-threshold subset kept: n=705 g=46 hit=0.923 ask=0.917 hit-ask=+0.006 CI[-0.018,+0.027] roi=+0.001
- lowalt-threshold subset dropped: n=292 g=46 hit=0.860 ask=0.887 hit-ask=-0.027 CI[-0.064,+0.009] roi=-0.038

## (b) 0.6*cal_p + 0.4*(1 - hist_miss_rate) on low alt YES

- cal_p: n=1002 g=46 mean_p=0.895 hit=0.892 Brier=0.0954 LL=0.3377
- blend40: n=1002 g=46 mean_p=0.885 hit=0.892 Brier=0.0958 LL=0.3410
- raw: n=1002 g=46 mean_p=0.849 hit=0.892 Brier=0.1001 LL=0.3555
- ask: n=1002 g=46 mean_p=0.902 hit=0.892 Brier=0.0957 LL=0.3407
- Brier blend-cal: {'n': 1002, 'games': 46, 'diff': 0.00034, 'ci': [-0.0017, 0.0023]}
- LogLoss blend-cal: {'n': 1002, 'games': 46, 'diff': 0.00322, 'ci': [-0.0036, 0.0106]}

## (c) model_below_ask filter (drop when cal_p < ask)

- low alt YES kept: n=115 g=42 hit=0.870 ask=0.895 hit-ask=-0.026 CI[-0.098,+0.038] roi=-0.036
- low alt YES dropped: n=890 g=46 hit=0.895 ask=0.903 hit-ask=-0.008 CI[-0.033,+0.017] roi=-0.015
- NO ask>=.85 kept: n=376 g=46 hit=0.870 ask=0.888 hit-ask=-0.018 CI[-0.053,+0.015] roi=-0.028
- NO ask>=.85 dropped: n=1820 g=46 hit=0.913 ask=0.925 hit-ask=-0.012 CI[-0.027,+0.001] roi=-0.018

## (d) >15% prior-miss trap filter (YES and NO)

- yes_ask85 kept: n=772 g=46 hit=0.914 ask=0.915 hit-ask=-0.001 CI[-0.027,+0.023] roi=-0.007
- yes_ask85 dropped: n=326 g=46 hit=0.862 ask=0.886 hit-ask=-0.024 CI[-0.060,+0.009] roi=-0.035
- yes_ask70_85 kept: n=213 g=45 hit=0.761 ask=0.790 hit-ask=-0.029 CI[-0.094,+0.035] roi=-0.051
- yes_ask70_85 dropped: n=916 g=46 hit=0.746 ask=0.765 hit-ask=-0.019 CI[-0.050,+0.011] roi=-0.041
- yes_all kept: n=1043 g=46 hit=0.859 ask=0.861 hit-ask=-0.002 CI[-0.026,+0.022] roi=-0.011
- yes_all dropped: n=8509 g=46 hit=0.335 ask=0.351 hit-ask=-0.016 CI[-0.030,-0.003] roi=-0.075
- no_ask85 kept: n=2559 g=46 hit=0.928 ask=0.940 hit-ask=-0.011 CI[-0.024,-0.000] roi=-0.016
- no_ask85 dropped: n=423 g=46 hit=0.889 ask=0.891 hit-ask=-0.002 CI[-0.028,+0.023] roi=-0.010
- no_ask70_85 kept: n=432 g=46 hit=0.789 ask=0.798 hit-ask=-0.009 CI[-0.043,+0.027] roi=-0.024
- no_ask70_85 dropped: n=1089 g=46 hit=0.778 ask=0.769 hit-ask=+0.009 CI[-0.019,+0.036] roi=-0.004
- no_all kept: n=3063 g=46 hit=0.897 ask=0.910 hit-ask=-0.014 CI[-0.026,-0.003] roi=-0.021
- no_all dropped: n=6363 g=46 hit=0.461 ask=0.468 hit-ask=-0.008 CI[-0.024,+0.010] roi=-0.043

## (e) 40-60c mid/main line calibration and anchor -> alt ladder

- YES mid: n=1540 g=46 hit=0.478 ask=0.496 hit-ask=-0.018 CI[-0.049,+0.011] roi=-0.069
  - raw n=1540 g=46 mean_p=0.457 hit=0.478 Brier=0.2551 LL=0.7051
  - cal n=1540 g=46 mean_p=0.491 hit=0.478 Brier=0.2477 LL=0.6886
  - ask n=1540 g=46 mean_p=0.496 hit=0.478 Brier=0.2479 LL=0.6890
- NO mid: n=1580 g=46 hit=0.494 ask=0.502 hit-ask=-0.008 CI[-0.037,+0.021] roi=-0.049
  - raw n=1580 g=46 mean_p=0.524 hit=0.494 Brier=0.2532 LL=0.7007
  - cal n=1580 g=46 mean_p=0.505 hit=0.494 Brier=0.2456 LL=0.6842
  - ask n=1580 g=46 mean_p=0.502 hit=0.494 Brier=0.2456 LL=0.6844

| raw p bin (mid legs) | n | mean raw | hit | ask |
|---|---|---|---|---|
| 0.0-0.1 | 1 | 0.0753 | 0.0 | 0.41 |
| 0.1-0.2 | 13 | 0.154 | 0.4615 | 0.4315 |
| 0.2-0.3 | 152 | 0.2635 | 0.4079 | 0.453 |
| 0.3-0.4 | 494 | 0.3588 | 0.4555 | 0.4564 |
| 0.4-0.5 | 1003 | 0.4527 | 0.4676 | 0.4823 |
| 0.5-0.6 | 926 | 0.5465 | 0.5086 | 0.5202 |
| 0.6-0.7 | 416 | 0.6408 | 0.5168 | 0.5489 |
| 0.7-0.8 | 111 | 0.7378 | 0.5856 | 0.5469 |
| 0.8-0.9 | 3 | 0.8653 | 0.6667 | 0.5333 |
| 0.9-1.0 | 1 | 0.9247 | 1.0 | 0.6 |

- anchors raw_edge_ge10: n=387 g=45 hit=0.504 ask=0.500 hit-ask=+0.004 roi=-0.026
  - same-ladder alt 70-85c: n=273 g=44 hit=0.787 ask=0.775 hit-ask=+0.012 CI[-0.048,+0.066] roi=+0.000
  - same-ladder alt 85-95c: n=217 g=44 hit=0.903 ask=0.897 hit-ask=+0.006 CI[-0.031,+0.040] roi=-0.001
- anchors cal_edge_ge10: n=0
  - same-ladder alt 70-85c: n=0
  - same-ladder alt 85-95c: n=0
- anchors all_anchors: n=3120 g=46 hit=0.486 ask=0.499 hit-ask=-0.013 roi=-0.059
  - same-ladder alt 70-85c: n=1990 g=46 hit=0.772 ask=0.779 hit-ask=-0.006 CI[-0.024,+0.010] roi=-0.023
  - same-ladder alt 85-95c: n=1784 g=46 hit=0.886 ask=0.896 hit-ask=-0.010 CI[-0.028,+0.005] roi=-0.019
- baseline all alt 70-85c: n=2650 g=46 hit=0.767 ask=0.774 hit-ask=-0.007 roi=-0.024
- baseline all alt 85-95c: n=2553 g=46 hit=0.890 ask=0.897 hit-ask=-0.007 roi=-0.015

## (f) 85-95% NO legs with a Q/DTD teammate (report item 6 watch cohort)

- with Q/DTD mate: n=0
  - cal n=0
  - raw n=0
  - p_mix n=0
- without: n=1587 g=46 hit=0.896 ask=0.905 hit-ask=-0.009 CI[-0.026,+0.007] roi=-0.017
- LL p_mix - raw: {'n': 0}


## Addendum — Dec 28 2026 post-slate catch-up (Dec 26 and Dec 27 PT)

Generated by the Dec 28 2026 8:20 AM PT post-slate run. Paper only.

### Missing graded logs (bug)

`logs/` now contains only `2026-12-24` (empty), `2026-12-25`, `2026-12-26`, and `2026-12-27`. The Dec 17–23 forward logs, including `graded_ladder.jsonl`, are gone. The logs directory mtime is Dec 28 2026 00:31 PT. No copy of `graded_ladder.jsonl` was found under `/workspace`. `runs.jsonl` still records the earlier `grade_slate` runs.

Because `summarize.py` rebuilds the cumulative scorecard only from graded files still on disk, running it on Dec 28 rewrote this file down to Dec 25–27 only (25 final games, 18 clean, 7,724 legs). That truncated rewrite was **not kept**. The Dec 17–25 cumulative scorecard above is the last committed version (`62ab77ad2`, generated 2026-12-26 08:15 PT) and is restored unchanged. Full-sample bootstrap CIs, Brier, and filter splits **cannot be recomputed** until the missing graded logs are restored.

### Cumulative holdout gate (countable from the committed baseline plus newly graded games)

| | Final games | Clean blowout | Clean Q/DTD |
|---|---|---|---|
| Through Dec 25 (committed) | 62 | 44 | 45 |
| Dec 26 | +8 | +5 | +5 |
| Dec 27 | +12 | +11 | +11 |
| **Through Dec 27** | **82** | **60 / 100** | **61 / 100** |

Leg counts, if the Dec 25 definition of `legs_graded` is unchanged: 18,978 + 2,443 + 3,990 = **25,411**. DNP 340 + 0 + 104 = **444**. Ungraded 126 + 21 + 2 = **149**. Kalshi-vs-box mismatches 4 + 4 + 0 = **8**. These additions are arithmetic on the published baseline, not a fresh pooled bootstrap.

### Window that can still be recomputed (Dec 25–27 only; not the full holdout)

From the on-disk graded files: 25 final games, 18 clean blowout, 18 clean Q/DTD, 7,724 legs, 136 DNP, 32 ungraded, 4 mismatches.

- Low alt YES ask >= .85: all n=478 g=20 hit=0.895 ask=0.910 (-0.015 CI[-0.048,+0.019] roi=-0.022); kept n=326 hit=0.945 ask=0.917 (**+0.028 CI[+0.001,+0.054]** roi=+0.025); dropped n=152 hit=0.789 ask=0.895 (-0.106 CI[-0.218,-0.003] roi=-0.124).
- `lowalt_thr` kept n=297 hit=0.946 (+0.028 CI[+0.003,+0.050]) vs dropped n=131 hit=0.817 (-0.076).
- `blend40` n=437 g=20: cal Brier 0.0920 / LL 0.3196 vs blend Brier 0.0851 / LL 0.3029 (diff Brier -0.00695 CI[-0.0192,+0.0020]).
- `model_below_ask` low alt YES kept n=42 hit=0.976 (+0.080 CI[+0.029,+0.113]) vs dropped n=395 (-0.023). Small kept sample.
- Trap >15%: yes_ask85 kept +0.028 vs dropped -0.106. no_ask85 kept -0.011 vs dropped -0.057. no_ask70_85 kept +0.045 vs dropped +0.035.
- Mid 40–60c: YES n=649 cal Brier 0.2451 vs ask 0.2459; NO n=656 cal Brier 0.2470 vs ask 0.2475.

This window includes Dec 25, which is already inside the committed cumulative, and it includes 34 Dec 27 empty-book legs (both sides ask ~0.98, last_price 0). It is **not** a substitute for the full Dec 17–27 cumulative, and the positive kept low-alt YES CI on this short window is **not** treated as a verified actionable edge. The ~100-game gate is not reached (60 and 61).

### Slate notes

See `POST_SLATE_2026-12-26.md` and `POST_SLATE_2026-12-27.md`.


## Addendum — Dec 29 2026 post-slate (Dec 28 PT)

Generated by the Dec 29 2026 8:18 AM PT post-slate run. Paper only. `grade_slate.py --date 2026-12-28 --no-summary` was used. The committed Dec 17–25 scorecard above, and the Dec 28 catch-up addendum, are unchanged.

### Missing graded logs (bug, worse)

`logs/` now contains `2026-12-24` (empty), `2026-12-26` (graded files only), `2026-12-27`, and `2026-12-28`. The Dec 17–23 forward logs are still gone. **Dec 25 is now gone as well** (it was present for the Dec 28 8:20 AM PT catch-up). `logs/` directory mtime is Dec 28 2026 8:22 PM PT. `summarize.py` was not allowed to rewrite this file.

Full-sample bootstrap CIs, Brier, and filter splits still **cannot be recomputed**.

### Cumulative holdout gate (countable from the committed baseline plus newly graded games)

| | Final games | Clean blowout | Clean Q/DTD |
|---|---|---|---|
| Through Dec 25 (committed) | 62 | 44 | 45 |
| Dec 26 | +8 | +5 | +5 |
| Dec 27 | +12 | +11 | +11 |
| Dec 28 | +4 | +4 | +4 |
| **Through Dec 28** | **86** | **64 / 100** | **65 / 100** |

Leg counts, arithmetic on the published baseline plus later slate counts, not a fresh pool: 25,411 + 1,658 = **27,069** graded legs. DNP 444 + 0 = **444**. Ungraded 149 + 0 = **149**. Kalshi-vs-box mismatches 8 + 0 = **8**.

### Window that can still be recomputed (Dec 26–28 only; not the full holdout)

From the on-disk graded files: 24 final games, 20 clean blowout, 20 clean Q/DTD, 8,091 legs, 104 DNP, 23 ungraded, 4 mismatches. Dec 25 is no longer in this window. The window still includes the Dec 27 empty-book legs noted in the previous addendum.

- Low alt YES ask >= .85: all n=502 g=21 hit=0.888 ask=0.909 (-0.021 CI[-0.051,+0.012] roi=-0.029); kept n=355 hit=0.930 ask=0.914 (**+0.015 CI[-0.013,+0.043]** roi=+0.011); dropped n=147 hit=0.789 ask=0.897 (-0.108 CI[-0.233,-0.004] roi=-0.127).
- `lowalt_thr` kept n=326 hit=0.936 (+0.019 CI[-0.007,+0.046]) vs dropped n=125 hit=0.816 (-0.079 CI[-0.168,-0.004]).
- `blend40` n=454 g=21: cal Brier 0.0996 / LL 0.3429 vs blend Brier 0.0929 / LL 0.3282 (diff Brier -0.00667 CI[-0.0191,+0.0020]; LL diff -0.01462 CI[-0.0523,+0.0128]).
- `model_below_ask` low alt YES kept n=51 g=18 hit=0.980 (+0.086 CI[+0.035,+0.112] roi=+0.088) vs dropped n=405 (-0.035 CI[-0.063,-0.003]). Small kept sample, and this is not the full holdout.
- Trap >15%: yes_ask85 kept +0.015 CI[-0.013,+0.043] vs dropped -0.108 CI[-0.233,-0.004]. no_ask85 kept -0.018 CI[-0.034,-0.003] vs dropped -0.070 CI[-0.154,-0.004]. no_ask70_85 kept +0.028 vs dropped +0.017.
- Mid 40–60c: YES n=679 cal Brier 0.2469 vs ask 0.2476; NO n=684 cal Brier 0.2477 vs ask 0.2480.

Dec 28 alone reversed the miss-rate drop: kept low-alt YES -0.012 vs dropped +0.107, and all 18 dropped legs hit. The short-window kept CI includes 0. Not a verified actionable edge. The ~100-game gate is not reached (64 and 65).

### Slate notes

See `POST_SLATE_2026-12-28.md`.


## Addendum — Dec 30 2026 post-slate (Dec 29 PT)

Generated by the Dec 30 2026 8:23 AM PT post-slate run. Paper only. `grade_slate.py --date 2026-12-29 --no-summary` was used. The committed Dec 17–25 scorecard above, and the earlier addenda, are unchanged.

### Missing graded logs (bug, unchanged since Dec 29)

`logs/` now contains `2026-12-24` (empty), `2026-12-26` (graded files only), `2026-12-27`, `2026-12-28`, and `2026-12-29`. The Dec 17–23 forward logs are still gone, and Dec 25 is still gone. `summarize.py` was not allowed to rewrite this file.

Full-sample bootstrap CIs, Brier, and filter splits still **cannot be recomputed**.

### Cumulative holdout gate (countable from the committed baseline plus newly graded games)

| | Final games | Clean blowout | Clean Q/DTD |
|---|---|---|---|
| Through Dec 25 (committed) | 62 | 44 | 45 |
| Dec 26 | +8 | +5 | +5 |
| Dec 27 | +12 | +11 | +11 |
| Dec 28 | +4 | +4 | +4 |
| Dec 29 | +9 | +9 | +9 |
| **Through Dec 29** | **95** | **73 / 100** | **74 / 100** |

Leg counts, arithmetic on the published baseline plus later slate counts, not a fresh pool: 27,069 + 3,795 = **30,864** graded legs (metric legs with `0 < ask < 1`). DNP 444 + 58 = **502**. Ungraded 149 + 13 = **162**. Kalshi-vs-box mismatches 8 + 0 = **8**. The 13 ungraded Dec 29 legs are NO asks of 1.00, all hits.

### Window that can still be recomputed (Dec 26–29 only; not the full holdout)

From the on-disk graded files: 33 final games, 29 clean blowout, 29 clean Q/DTD, 11,886 metric legs, 162 DNP, 36 ungraded, 4 mismatches. The window still includes the Dec 27 empty-book legs noted earlier.

- Low alt YES ask >= .85: all n=704 g=30 hit=0.901 ask=0.907 (-0.007 CI[-0.034,+0.019] roi=-0.014); kept n=502 hit=0.932 ask=0.913 (**+0.019 CI[-0.005,+0.041]** roi=+0.015); dropped n=202 hit=0.822 ask=0.893 (-0.071 CI[-0.171,+0.010] roi=-0.086).
- `lowalt_thr` kept n=459 hit=0.937 (+0.021 CI[-0.001,+0.042]) vs dropped n=174 hit=0.839 (-0.052 CI[-0.126,+0.007]).
- `blend40` n=630 g=30: cal Brier 0.0920 / LL 0.3230 vs blend Brier 0.0880 / LL 0.3152 (diff Brier -0.00399 CI[-0.0137,+0.0024]; LL diff -0.00775 CI[-0.0364,+0.0121]). Raw Brier on this slice is 0.0852, better than both.
- `model_below_ask` low alt YES kept n=83 g=27 hit=0.952 (+0.057 CI[-0.002,+0.102] roi=+0.056) vs dropped n=549 (-0.019 CI[-0.045,+0.009]). Small kept sample, CI includes 0, and this is not the full holdout.
- Trap >15%: yes_ask85 kept +0.019 CI[-0.005,+0.041] vs dropped -0.072 CI[-0.172,+0.009]. no_ask85 kept -0.016 CI[-0.031,-0.001] vs dropped -0.043 CI[-0.112,+0.013]. no_ask70_85 kept +0.007 vs dropped +0.008.
- Mid 40–60c: YES n=990 cal Brier 0.2469 vs ask 0.2473; NO n=1006 cal Brier 0.2477 vs ask 0.2479.

Dec 29 alone did not separate the miss-rate drop: kept low-alt YES +0.028 vs dropped +0.029. The short-window kept CI still includes 0. Not a verified actionable edge. The ~100-game gate is not reached (73 and 74).

### Slate notes

See `POST_SLATE_2026-12-29.md`.
