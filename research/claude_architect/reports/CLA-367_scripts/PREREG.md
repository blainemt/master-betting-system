# CLA-367 pre-registration (written before any outcome statistic by role-lock group was computed)

Written 2026-12-27 about 6:00 PM PT. At this point only the file profile had been run
(row counts by sport / leg_type / stat_family / split, ask and spread histograms, 14 sample rows).
No hit rate or profit had been computed for any role-lock group.

## Structural facts already known (from the profile, no outcomes)

- Player legs: 12,571 (player_yes 2,620; player_no 9,951).
- NFL player legs: 2026-09-27 .. 2026-11-30 (29 dates). Train holds 2 NFL dates only (402 legs, 33 player_yes).
- NBA player legs: 2026-12-03 .. 2026-12-25 (17 dates), all holdout.
- NHL player legs: 2026-12-03 .. 2026-12-21 (14 dates), all holdout; 1 player_yes leg.
- So NO role-locked leg can exist in train (the flag needs 3 earlier slate dates; train has at most 1 earlier date).
  "Choose rules on train only" therefore cannot select anything. Every definition below is fixed a priori here,
  the brief's own definition is the single primary, and everything else is a labelled sensitivity variant.

## Primary definition (D1)

A player leg on date d is role-locked when, over the player's team's previous 5 slate dates before d
(dates strictly earlier than d on which that team has a game in this file and the sport has player-leg coverage),
the same (sport, player) has at least one leg (player_yes or player_no) in the same stat_family on at least 3 of them.
Fewer than 5 earlier team dates: use what exists (so the flag is impossible with fewer than 3 earlier dates).

## Sensitivity definitions (all reported in the ledger)

- D2: as D1 but the earlier legs must have the same leg_type (yes history for yes legs, no history for no legs).
- D3: at least 2 of 5.  D4: at least 4 of 5.  D5: 5 of 5.  D6: 3 of the previous 3.
- D7: alternative reading of "their slate dates": the player's own previous 5 dates with any leg in the file; same family on >= 3.
- D8: window = the sport's previous 5 player-coverage dates (not the team's).
- D9: D1, both groups restricted to legs whose team has a full window (>= 5 earlier team slate dates). Warm-up control.
- D10: D1, tight quotes only (ask - bid <= 0.02).
- D11: D1, one leg per player / date / stat_family / leg_type (the highest ask; ties by lowest ticker).
- D12: dose table, count of the previous 5 team slate dates with a same-family leg (0..5).
- D0: no rule (all legs), the baseline.

## Populations, cells, metrics

- Populations: player_yes (main), player_no (contrast).
- Cells: pooled, sport, sport x stat_family, ask band (0.85-0.89 / 0.90-0.95), sport x band, sport x family x band,
  three-band (0.85-0.87 / 0.88-0.91 / 0.92-0.95) pooled and by sport.
- Profit per $1 contract = hit - ask - 0.07*ask*(1-ask). Calibration gap = hit - ask.
- SE: cluster-robust (CR1) by game and by date, the LARGER is reported; t = estimate / SE.
- Controlled contrast: OLS profit ~ locked + ask + stat_family FE + date FE within sport.

## Decision rule (fixed now)

NOMINATE-FOR-FORWARD-PAPER only if ALL hold for player_yes under D1:
1. role-locked legs have mean profit after fee > 0 with t >= 2.0 (larger-cluster SE) pooled over test + holdout;
2. the locked-minus-not profit contrast is > 0 with t >= 2.0 in the full-window control D9;
3. the role-locked profit is > 0 in both NFL (test) and NBA (holdout).
Otherwise KILL. Sub-cell winners among the sensitivity variants do not rescue a failed primary; they are listed
as leads only if t >= 3.0 after counting every variant in the ledger.
