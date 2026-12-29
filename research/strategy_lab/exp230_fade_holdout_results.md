# Exp 230 results (IDEA-303 fade holdout, V-303a), run 2026-12-09T07:08:36-08:00
Oct 21-Dec 2 ladder snapshots (NBA/NHL/NFL props, no CBB). Spec exp230_SPEC_fade_holdout.md (hash in exp230_SHA256.txt). m: 3753 + 20 = 3773
**VERDICT: NOT PASSED (date-clustered FADED e>0 and FADED-FLAT>0 CI rule not met; league check unavailable)**

## Counts
```
{
 "rows_scanned": 3346996,
 "sides_with_early_8h": 205078,
 "sides_with_late_3h": 228440,
 "sides_with_both_windows": 172172,
 "tickers_with_both_windows": 86086,
 "both_narrow_le_6c": 93130,
 "late_ask_070_099": 28401
}
settled arm legs 22138, unsettled 192
```

## Primary: band .74-.82, one leg per game
- FADED: n 156 games 156 dates 29 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 80.8% ask 77.8c e +1.77c game CI [-4.81, +7.74] date CI [-4.4, 7.83]
- FLAT: n 383 games 383 dates 31 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 76.8% ask 78.4c e -2.82c game CI [-7.12, +1.35] date CI [-6.84, 1.13]
- FADED minus FLAT: n 156/383 games 156/383 dates 29/31 diff +4.59c game CI [-3.42, 12.12] date CI [-2.9, 11.27]
- STEAMED: n 157 games 157 dates 29 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 78.3% ask 77.3c e -0.16c game CI [-6.89, +6.10] date CI [-7.74, 6.48]
- STEAMED minus FLAT (V-300a): n 157/383 games 157/383 dates 29/31 diff +2.66c game CI [-5.19, 10.12] date CI [-6.03, 10.89]

## Same band, all legs
- FADED: n 421 games 156 dates 29 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 79.6% ask 77.8c e +0.58c game CI [-4.74, +5.58] date CI [-3.9, 5.22]
- FLAT: n 4111 games 383 dates 31 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 77.3% ask 78.2c e -2.15c game CI [-3.63, -0.67] date CI [-3.81, -0.54]
- FADED minus FLAT: n 421/4111 games 156/383 dates 29/31 diff +2.72c game CI [-2.59, 7.94] date CI [-2.51, 7.75]

## V-303a by league (band .74-.82, opg)
### nba (faded games 105, flat games 139)
- FADED: n 105 games 105 dates 24 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 80.0% ask 77.9c e +0.91c game CI [-7.03, +7.93] date CI [-8.52, 9.68]
- FLAT: n 139 games 139 dates 25 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 77.0% ask 78.5c e -2.74c game CI [-9.64, +3.99] date CI [-8.3, 3.22]
- FADED minus FLAT: n 105/139 games 105/139 dates 24/25 diff +3.65c game CI [-7.42, 14.49] date CI [-7.04, 12.71]
### nhl (faded games 9, flat games 191)
- FADED: n 9 games 9 dates 5 date_min 2026-11-13 date_max 2026-11-30 TOO SHORT(n_days<14) hit 100.0% ask 78.0c e +20.80c game CI [+19.20, +22.51] date CI [19.2, 22.25]
- FLAT: n 191 games 191 dates 28 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 76.4% ask 78.3c e -3.06c game CI [-9.43, +2.61] date CI [-8.83, 2.71]
- FADED minus FLAT: n 9/191 games 9/191 dates 5/28 diff +23.87c game CI [17.94, 30.46] date CI [17.66, 30.07]
### nfl (faded games 42, flat games 53)
- FADED: n 42 games 42 dates 13 date_min 2026-10-29 date_max 2026-11-29 TOO SHORT(n_days<14) hit 78.6% ask 77.5c e -0.17c game CI [-12.46, +11.76] date CI [-14.67, 6.71]
- FLAT: n 53 games 53 dates 14 date_min 2026-10-29 date_max 2026-11-30 n_days>=14 hit 77.4% ask 78.4c e -2.18c game CI [-13.79, +8.76] date CI [-16.5, 10.52]
- FADED minus FLAT: n 42/53 games 42/53 dates 13/14 diff +2.01c game CI [-15.52, 19.95] date CI [-15.22, 15.15]

NBA/NHL sign check: {'nba': True, 'nhl': None}

## Context (all late asks .70-.99, all legs)
- FADED: n 988 games 207 dates 30 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 78.7% ask 79.6c e -2.00c game CI [-6.87, +2.45] date CI [-6.05, 1.48]
- FLAT: n 19896 games 431 dates 31 date_min 2026-10-28 date_max 2026-12-01 n_days>=14 hit 86.5% ask 87.6c e -1.82c game CI [-2.58, -1.06] date CI [-2.8, -0.95]
- FADED minus FLAT: n 988/19896 games 207/431 dates 30/31 diff -0.18c game CI [-5.17, 4.07] date CI [-4.14, 3.25]

## Alt-rung skew descriptives
```
{
 "FADED_in_band_all_legs": {
  "yes_share": 0.373,
  "series": {
   "KXNBASPREAD": 60,
   "KXNFLRECYDS": 59,
   "KXNBAPTS": 55,
   "KXNFLREC": 37,
   "KXNBA3PT": 37,
   "KXNBAREB": 36,
   "KXNFLRSHYDS": 32,
   "KXNBAAST": 31
  },
  "legs_per_game": 2.7,
  "mean_early_lead_h": 20.5
 },
 "FLAT_in_band_all_legs": {
  "yes_share": 0.274,
  "series": {
   "KXNHLGOAL": 801,
   "KXNFLRECYDS": 689,
   "KXNFLREC": 356,
   "KXNFLRSHYDS": 263,
   "KXNBA3PT": 257,
   "KXNHLPTS": 196,
   "KXNHLTOTAL": 192,
   "KXNFLSPREAD": 181
  },
  "legs_per_game": 10.73,
  "mean_early_lead_h": 21.3
 },
 "note": "ladders: many rungs of one player share a game; opg handles it; no CBB in this data"
}
```
