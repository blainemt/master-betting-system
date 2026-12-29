# Exp 228 results (run 2026-12-09T06:10:41-08:00): IDEA-300 band control, V-300a, IDEA-301 descriptives, V-297b. In-sample Dec 3-8, TOO SHORT (6 days), leads only
Spec exp228_SPEC.md (hash in exp228_SHA256.txt). m: 3693 + 34 retro cells + 4 pre-registered forward tests = 3731

## Code-path check vs Exp 227 V-295c (not counted in m)
- faded all legs: n 88 games 37 date_min 2026-12-03 date_max 2026-12-08 n_days 6 TOO SHORT hit 92.0% mean late ask 79.8c e_ask +11.17c [+5.54, +16.41]
- faded one per game: n 37 games 37 date_min 2026-12-03 date_max 2026-12-08 n_days 6 TOO SHORT hit 91.9% mean late ask 77.5c e_ask +13.18c [+3.54, +21.24]
- expect: Exp 227: faded all n 88 / 37 games e +11.17c; opg n 37 e +13.18c [+3.54,+21.24], ask 77.51, hit 91.89%

## IDEA-300 + V-300a (primary)
### Band .74-.82 (band 0.74-0.82; 498 settled in-band legs)
| arm | version | n legs | games | hit | mean late ask c | e after fees c [95% game CI] |
|---|---|---|---|---|---|---|
| FADED | one_per_game | 22 | 22 | 95.5% | 78.0 | +16.26 [+6.81, +21.46] |
| FADED | all_legs | 32 | 22 | 96.9% | 78.4 | +17.26 [+10.69, +21.16] |
| FLAT | one_per_game | 77 | 77 | 75.3% | 78.5 | -4.32 [-14.35, +4.67] |
| FLAT | all_legs | 290 | 77 | 77.6% | 78.4 | -1.97 [-6.21, +1.94] |
| STEAMED | one_per_game | 26 | 26 | 73.1% | 78.3 | -6.38 [-25.35, +9.34] |
| STEAMED | all_legs | 35 | 26 | 77.1% | 78.3 | -2.36 [-21.53, +12.15] |

date_min/date_max/n_days (FADED opg): 2026-12-03 / 2026-12-08 / 6 -> TOO SHORT (n_days<14)
- FADED minus FLAT (opg): n_a 22 n_b 77 games 22/77 diff 20.58c [7.01, 32.59]
- FADED minus FLAT (all legs): n_a 32 n_b 290 games 22/77 diff 19.23c [10.81, 26.36]
- STEAMED minus FLAT (opg, V-300a): n_a 26 n_b 77 games 26/77 diff -2.06c [-20.56, 16.03]
- STEAMED minus FLAT (all legs): n_a 35 n_b 290 games 26/77 diff -0.39c [-19.46, 15.34]
- **IDEA-300 verdict (opg)**: FADE SURVIVES the band control (FLAT not >0 with CI>0 and FADED-FLAT CI excludes 0); in-sample, TOO SHORT
- IDEA-300 verdict (all legs): FADE SURVIVES the band control (FLAT not >0 with CI>0 and FADED-FLAT CI excludes 0); in-sample, TOO SHORT
- **V-300a verdict (opg)**: no detectable STEAMED-FLAT difference in band (CI includes 0)

### Sens: FLAT picked by smallest |d|
- FLAT: n 77 games 77 date_min 2026-12-03 date_max 2026-12-08 n_days 6 TOO SHORT hit 79.2% mean late ask 78.5c e_ask -0.44c [-9.78, +8.65]
- FADED minus FLAT: n_a 22 n_b 77 games 22/77 diff 16.69c [3.69, 29.6]

### Control: every NON-FADED in-band leg (flat+mid+steamed), one per game
- NONFADED: n 108 games 108 date_min 2026-12-03 date_max 2026-12-08 n_days 6 TOO SHORT hit 76.8% mean late ask 78.0c e_ask -2.30c [-10.28, +5.15]
- FADED minus NONFADED: n_a 22 n_b 108 games 22/108 diff 18.56c [5.09, 30.01]

### Sens band .75-.80 (band 0.75-0.80; 316 settled in-band legs)
| arm | version | n legs | games | hit | mean late ask c | e after fees c [95% game CI] |
|---|---|---|---|---|---|---|
| FADED | one_per_game | 17 | 17 | 94.1% | 77.8 | +15.14 [+2.92, +21.54] |
| FADED | all_legs | 21 | 17 | 95.2% | 77.9 | +16.18 [+5.97, +21.50] |
| FLAT | one_per_game | 64 | 64 | 73.4% | 77.6 | -5.37 [-16.29, +5.21] |
| FLAT | all_legs | 184 | 64 | 79.3% | 77.6 | +0.57 [-5.90, +6.34] |
| STEAMED | one_per_game | 14 | 14 | 78.6% | 78.0 | -0.63 [-22.54, +20.87] |
| STEAMED | all_legs | 20 | 14 | 85.0% | 77.9 | +5.90 [-15.85, +20.93] |

date_min/date_max/n_days (FADED opg): 2026-12-03 / 2026-12-08 / 6 -> TOO SHORT (n_days<14)
- FADED minus FLAT (opg): n_a 17 n_b 64 games 17/64 diff 20.52c [2.94, 35.85]
- FADED minus FLAT (all legs): n_a 21 n_b 184 games 17/64 diff 15.6c [3.3, 26.28]
- STEAMED minus FLAT (opg, V-300a): n_a 14 n_b 64 games 14/64 diff 4.74c [-20.18, 28.37]
- STEAMED minus FLAT (all legs): n_a 20 n_b 184 games 14/64 diff 5.32c [-17.49, 21.8]
- **IDEA-300 verdict (opg)**: FADE SURVIVES the band control (FLAT not >0 with CI>0 and FADED-FLAT CI excludes 0); in-sample, TOO SHORT
- IDEA-300 verdict (all legs): FADE SURVIVES the band control (FLAT not >0 with CI>0 and FADED-FLAT CI excludes 0); in-sample, TOO SHORT
- **V-300a verdict (opg)**: no detectable STEAMED-FLAT difference in band (CI includes 0)

## IDEA-301 descriptives (no outcomes used)
```
{
 "n_legs": 1277,
 "n_games": 180,
 "date_min": "2026-12-03",
 "date_max": "2026-12-08",
 "n_days": 6,
 "flag": "TOO SHORT (n_days<14)",
 "n_late_ask_ge_070": 1155,
 "X_cents_mean": 2.327,
 "X_cents_quantiles_5_25_50_75_95": [
  -1.6,
  1.0,
  2.5,
  3.5,
  6.5
 ]
}
```

## V-297b (NBA only; NEWS3 = status change in NBA official injury report between tip-3h and the late quote; late ask [.70,.99))
### primary_window_tip-3h_to_late_quote|FADED
n NBA legs 67, UNC 0
- NEWS3: n 47 games 9 date_min 2026-12-04 date_max 2026-12-08 n_days 4 TOO SHORT hit 91.5% mean late ask 81.0c e_ask +9.46c [+0.93, +16.20]
- NO3: n 20 games 10 date_min 2026-12-03 date_max 2026-12-07 n_days 5 TOO SHORT hit 95.0% mean late ask 79.7c e_ask +14.24c [+7.13, +24.04]
- NEWS3 minus NO3: n_a 47 n_b 20 games 9/10 diff -4.78c [-19.46, 5.68]
### primary_window_tip-3h_to_late_quote|FLAT
n NBA legs 867, UNC 0
- NEWS3: n 477 games 12 date_min 2026-12-04 date_max 2026-12-08 n_days 4 TOO SHORT hit 85.5% mean late ask 86.9c e_ask -2.13c [-4.25, +0.54]
- NO3: n 390 games 19 date_min 2026-12-03 date_max 2026-12-08 n_days 6 TOO SHORT hit 87.4% mean late ask 86.0c e_ask +0.61c [-2.78, +4.05]
### sens_window_tip-3h_to_tip|FADED
n NBA legs 67, UNC 0
- NEWS3: n 54 games 13 date_min 2026-12-03 date_max 2026-12-08 n_days 5 TOO SHORT hit 92.6% mean late ask 80.4c e_ask +11.09c [+4.02, +16.98]
- NO3: n 13 games 5 date_min 2026-12-03 date_max 2026-12-06 n_days 3 TOO SHORT hit 92.3% mean late ask 81.2c e_ask +10.03c [+4.09, +24.86]
- NEWS3 minus NO3: n_a 54 n_b 13 games 13/5 diff 1.05c [-17.48, 10.29]
### sens_window_tip-3h_to_tip|FLAT
n NBA legs 867, UNC 0
- NEWS3: n 673 games 14 date_min 2026-12-03 date_max 2026-12-08 n_days 5 TOO SHORT hit 86.2% mean late ask 86.7c e_ask -1.28c [-3.37, +1.35]
- NO3: n 194 games 5 date_min 2026-12-03 date_max 2026-12-06 n_days 3 TOO SHORT hit 87.1% mean late ask 85.9c e_ask +0.42c [-2.51, +4.01]
- **VERDICT: INCONCLUSIVE (rule: either faded cell <10 games) NEWS3 games 9, NO3 games 10**
