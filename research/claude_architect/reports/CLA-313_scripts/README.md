# CLA-313 scripts — leg-selection rules, directional overthrows vs underthrows

Written December 27, 2026 (PT) by the fork of the CLA-313 worker. Research and shadow only: nothing here reads a protected database, places an order or changes production code. No result for a game on or after December 27, 2026 was opened; the December 27 receipts were read for pre-bet fields only.

## How these were run

- `python3` was refused in this runner (`python3 -c "print(1)"` returned "This command requires approval"). **`cla313_leg_rules.py` and `test_cla313_leg_rules.py` were never executed.**
- `jq -f <file>` is also refused here, so a saved `.jq` file cannot be executed directly. Each `.jq` file holds the program body exactly as it was run, on one line. To re-run, paste the body between single quotes in the command shape shown below. No program contains an apostrophe.
- `R` below stands for `/workspace/master-betting/research/claude_architect/reports`. Use absolute paths; do not `cd`.
- The tagger `b2` was re-run twice after the first run: once on the original inputs and once on the slim fixtures. Both outputs are byte-identical (`cmp`) to `shadow_d27_all.json`.

## Files

| File | Rows | Content |
|---|---:|---|
| `panel.jsonl` | 65,467 | Walk-forward leg panel 2022–2026 (CLA-128 rung legs + CLA-218 touch-twin flag) |
| `pair_corr.jsonl` | 12 | Output of `a2` |
| `floor_tail_corr.jsonl` | 14 | Output of `a8` |
| `qb_stability_eval.jsonl` | 4 | Output of `a7` |
| `shadow_d27_all.json` | 1 object | Output of `b2`: `{legs, tickets, slate}` |
| `shadow_legs_2026-12-27.jsonl` | 197 | `.legs[]` of the above |
| `shadow_tickets_2026-12-27.jsonl` | 20 | `.tickets[]` |
| `shadow_slate_2026-12-27.jsonl` | 6 | `.slate[]` |
| `fixtures/d27_receipts_slim.jsonl` | 28 | The 28 December 27 receipts cut down to `ticket`, `stake` and per NFL leg `sport, series, ticker, side, game_key, side_ask, model_p` |
| `fixtures/direction_shadow_slim.jsonl` | 20 | CLA-218 shadow rows cut down to the seven fields the tagger reads |
| `fixtures/expected_shadow_d27_all.json` | 1 object | `b2` run on the two slim fixtures; byte-identical to `shadow_d27_all.json` |
| `*.jq` | 14 | Programs (below) |
| `cla313_leg_rules.py`, `test_cla313_leg_rules.py` | | Unexecuted Python port of `b2` and its unit tests |

### `panel.jsonl` fields

| Field | Meaning |
|---|---|
| `c` | Leg class `market|rung`: `payd`, `cmp`, `rec`, `recyd` × `floor` (window minimum), `floor2` (60% of it), `ceil` (NO over the window maximum), `ceil2` (125% of it); `int|no2`, `int|no3`, `p40|no2`, `p20|yes1`, `p20|yes2`, `r20|yes1` |
| `fm` | Family: `F` YES floors (floor rungs and `p20|yes1`), `C` NO ceilings (ceil rungs, `int`, `p40`), `T` right tail (`p20|yes2`, `r20|yes1`) |
| `s`, `w`, `t` | Season, week, `season × 100 + week` |
| `g`, `tm`, `pid`, `pos` | nflverse game id, team, player id, position (`QB`, `WR`, `TE`) |
| `y`, `line`, `x` | Leg hit (1/0), the rung, the realised stat |
| `p0` | Class base rate in earlier seasons, `(hits + 1) / (n + 2)`; rows whose class has 30 or fewer earlier legs are dropped |
| `gap`, `dir` | CLA-128 weekly-file proxies for the team's expected starter (miss depth minus completion depth; pre-registered direction index) |
| `ok` | 1 if the expected starter (previous game's primary passer) was this game's primary passer. **Known only after the game.** |
| `dd`, `ur` | CLA-218 touch twin `dir_deep`, `ur_deep` for that team-game; null before the play-by-play window exists |
| `fl` | Twin flag: `S` short-miss profile (`dd` at or below the as-of 10th percentile), `L` long-miss profile (at or above the 90th), `N` neither, null when there is no twin or fewer than 200 earlier twin rows |

### Shadow file fields (`cla313.leg.v1`, `cla313.ticket.v1`, `cla313.slate.v1`)

- **Leg row:** `schema, slate_date, ticket, ticker, side, series, cls, game_key, team, tree, unit, ask, model_p, is_prot, dir_status, qb, starter_changed, window_attempts, tags, action, leg_adjust_pp, stake_change_usd`. `cls` is `pass_qb`, `pass_rec`, `rush`, `game_total`, `game_spread`, `team_total` or `other`. `tree` (`game_key|team`) and `unit` (the player code) are set only for `pass_qb` and `pass_rec` legs. Tags: one direction tag first on every passing leg (`DIR_SHORT`, `DIR_LONG`, `DIR_NONE`, `QB_NO_HISTORY`, `DIR_NO_ROW`), then `QB_LISTED_CHANGE`, `QB_OWN_LEG_NO_HISTORY`, `YES_PROP_NOT_PROT`, `PROT_BELOW_96C`, `MODEL_P_MISSING` or `MODEL_P_BELOW_85`.
- **Ticket row** (only tickets with at least one NFL leg): `schema, slate_date, ticket, stake_usd, nfl_legs, trees[{tree, legs, units}], max_units_tree, max_legs_tree, n_prot_below_96c, n_dir_short, n_dir_long, n_qb_no_history, n_model_p_below_85, n_model_p_missing, tags, action, stake_change_usd`. Tags: `TREE_UNITS_OVER_3`, `TREE_LEGS_OVER_4`, `NO_OVER_WITH_SAME_GAME_QB_FLOOR`, `NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED`, `YES_PROP_NOT_PROT`, `QB_OWN_LEG_NO_HISTORY`.
- **Slate row** (one per passing tree): `schema, slate_date, tree, qb, dir_tag, starter_changed, tickets, slate_tickets, stake_usd, slate_stake_usd, share_of_slate_stake, uniq_legs, units, max_leg_copies, tags, action`. Tags: `TREE_SHARE_OVER_ONE_THIRD` (share above 0.3334), `LEG_COPIES_OVER_ONE_LADDER` (one ticker on more than 5 tickets).
- `action` is `"NONE"` on every row. Leg rows also carry `leg_adjust_pp: 0` and `stake_change_usd: 0`; ticket rows carry `stake_change_usd: 0`; **slate rows carry `action` only.**

## Programs, command shapes and golden outputs

### stage1_panel.jq → `panel.jsonl`

```
cat R/CLA-218_scripts/features_team_game.jsonl R/CLA-128_scripts/legs_all.jsonl | jq -s -c '<stage1_panel.jq>' > R/CLA-313_scripts/panel.jsonl
```

Golden: 65,467 lines. First row: `{"c":"rec|ceil","fm":"C","s":2022,"w":1,"t":202201,"g":"2022_01_KC_ARI","tm":"ARI","pid":"00-0027942","pos":"WR","y":1,"line":7,"x":2,"p0":0.9392080312325711,"gap":6.995,"dir":0.6327,"ok":1,"dd":null,"ur":null,"fl":null}`

### a1_flag_pool.jq — flag as a veto on the 85%+ and 90%+ pools

```
jq -s -c '<a1_flag_pool.jq>' R/CLA-313_scripts/panel.jsonl
```

`diff` is flagged minus unflagged (`N`) in hit rate over `p0`; interval clustered on season-week (68 weeks).

| Family | `p0` floor | Flag | Flagged n | Hit | `p0` | Brier | Unflagged n | Hit | `p0` | Brier | diff | lo | hi |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F | 0.85 | S | 1,028 | 0.9154 | 0.9279 | 0.0766 | 8,097 | 0.9281 | 0.9277 | 0.0658 | −0.0129 | −0.0382 | 0.0124 |
| F | 0.85 | L | 795 | 0.9346 | 0.9272 | 0.0602 | 8,097 | 0.9281 | 0.9277 | 0.0658 | 0.0070 | −0.0180 | 0.0320 |
| F | 0.90 | S | 799 | 0.9274 | 0.9395 | 0.0668 | 6,290 | 0.9391 | 0.9393 | 0.0566 | −0.0118 | −0.0341 | 0.0105 |
| F | 0.90 | L | 611 | 0.9493 | 0.9391 | 0.0479 | 6,290 | 0.9391 | 0.9393 | 0.0566 | 0.0104 | −0.0119 | 0.0327 |
| C | 0.85 | S | 2,432 | 0.9556 | 0.9517 | 0.0417 | 18,986 | 0.9535 | 0.9517 | 0.0436 | 0.0021 | −0.0106 | 0.0148 |
| C | 0.85 | L | 1,890 | 0.9550 | 0.9516 | 0.0421 | 18,986 | 0.9535 | 0.9517 | 0.0436 | 0.0016 | −0.0101 | 0.0134 |
| C | 0.90 | S | 2,432 | 0.9556 | 0.9517 | 0.0417 | 18,986 | 0.9535 | 0.9517 | 0.0436 | 0.0021 | −0.0106 | 0.0148 |
| C | 0.90 | L | 1,890 | 0.9550 | 0.9516 | 0.0421 | 18,986 | 0.9535 | 0.9517 | 0.0436 | 0.0016 | −0.0101 | 0.0134 |

### a2_pair_corr.jq → `pair_corr.jsonl`

```
jq -s -c '<a2_pair_corr.jq>' R/CLA-313_scripts/panel.jsonl > R/CLA-313_scripts/pair_corr.jsonl
```

Primary rungs only (`floor`, `ceil` of the four markets). Key = pair type + families: `SP` same player, `SQ` same team with the quarterback in the pair, `SR` same team receiver with receiver, `OT` opposing teams; `FF`, `CF`, `CC`. `r` is the correlation of residuals to `p0`; `se` is clustered on game.

| Pair | Pairs | Games | r | se | Both hit | Product of `p0` | Both miss | Product of miss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| OT_CC | 50,412 | 1,022 | 0.0084 | 0.0076 | 0.8579 | 0.8578 | 0.0061 | 0.0055 |
| OT_CF | 67,962 | 1,022 | −0.0121 | 0.0059 | 0.8221 | 0.8270 | 0.0073 | 0.0079 |
| OT_FF | 22,911 | 1,001 | 0.0081 | 0.0117 | 0.7905 | 0.7972 | 0.0132 | 0.0115 |
| SP_CC | 8,270 | 1,339 | 0.3846 | 0.0262 | 0.8868 | 0.8577 | 0.0306 | 0.0054 |
| SP_CF | 22,364 | 1,335 | −0.0997 | 0.0049 | 0.8155 | 0.8262 | 0 | 0.0080 |
| SP_FF | 4,470 | 1,310 | 0.5482 | 0.0304 | 0.8251 | 0.7850 | 0.0738 | 0.0121 |
| SQ_CC | 20,964 | 1,227 | 0.1282 | 0.0159 | 0.8645 | 0.8527 | 0.0144 | 0.0058 |
| SQ_CF | 31,936 | 1,227 | −0.0636 | 0.0062 | 0.8191 | 0.8237 | 0.0029 | 0.0082 |
| SQ_FF | 11,730 | 1,197 | 0.1377 | 0.0194 | 0.8074 | 0.7950 | 0.0251 | 0.0117 |
| SR_CC | 25,904 | 1,303 | 0.0001 | 0.0088 | 0.8729 | 0.8622 | 0.0043 | 0.0051 |
| SR_CF | 30,718 | 1,293 | 0.0022 | 0.0087 | 0.8263 | 0.8313 | 0.0078 | 0.0075 |
| SR_FF | 9,041 | 1,167 | 0.0079 | 0.0145 | 0.7843 | 0.8011 | 0.0137 | 0.0110 |

### a3_blowup.jq — multi-miss rates per team-game with 3+ primary floor legs

```
jq -s -c '<a3_blowup.jq>' R/CLA-313_scripts/panel.jsonl
```

| Flag | Team-games | Mean legs | Miss rate | Expected | P(2+ misses) | se | Independent | P(3+) | P(0 misses) | Independent | Overdispersion |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 2,066 | 5.1917 | 0.1104 | 0.1074 | 0.1651 | 0.0082 | 0.1035 | 0.0557 | 0.6723 | 0.5631 | 1.8442 |
| S | 139 | 4.9928 | 0.1268 | 0.1086 | 0.1511 | 0.0304 | 0.0978 | 0.0791 | 0.6331 | 0.5706 | 2.1492 |
| L | 107 | 5.2243 | 0.0894 | 0.1089 | 0.1308 | 0.0326 | 0.1065 | 0.0280 | 0.7103 | 0.5549 | 1.5238 |
| N | 1,088 | 5.1949 | 0.1083 | 0.1082 | 0.1590 | 0.0111 | 0.1052 | 0.0515 | 0.6700 | 0.5612 | 1.7180 |
| none | 732 | 5.2199 | 0.1136 | 0.1058 | 0.1817 | 0.0143 | 0.1014 | 0.0615 | 0.6776 | 0.5657 | 2.0259 |

### a4a_stack_vs_spread.jq and a4b_mixed.jq — ticket simulations

```
jq -s -c '<a4a_stack_vs_spread.jq>' R/CLA-313_scripts/panel.jsonl
jq -s -c '<a4b_mixed.jq>' R/CLA-313_scripts/panel.jsonl
```

| Design | k | Tickets | Weeks | All hit | Product of `p0` | se |
|---|---:|---:|---:|---:|---:|---:|
| stack_same_team | 3 | 1,485 | 104 | 0.7212 | 0.6868 | 0.0116 |
| spread_one_per_game | 3 | 404 | 96 | 0.6955 | 0.6942 | 0.0229 |
| stack_same_team | 4 | 655 | 103 | 0.6366 | 0.6102 | 0.0188 |
| spread_one_per_game | 4 | 301 | 96 | 0.6013 | 0.6144 | 0.0282 |
| stack_same_team | 5 | 109 | 64 | 0.5505 | 0.5477 | 0.0476 |
| spread_one_per_game | 5 | 223 | 91 | 0.5471 | 0.5438 | 0.0333 |
| same_team_2F_2C | 4 | 1,201 | 104 | 0.6686 | 0.6599 | 0.0136 |
| same_team_4F | 4 | 655 | 103 | 0.6366 | 0.6102 | 0.0188 |
| same_team_4C | 4 | 1,223 | 104 | 0.7441 | 0.7106 | 0.0125 |
| cross_game_2F_2C | 4 | 299 | 96 | 0.6488 | 0.6631 | 0.0276 |
| cross_game_4C | 4 | 302 | 96 | 0.7583 | 0.7118 | 0.0246 |

### a5_tree_clean.jq — chance a passing tree is fully clean, by number of floor legs

```
jq -s -c '<a5_tree_clean.jq>' R/CLA-313_scripts/panel.jsonl
```

`one` = one primary floor per player; `all` = every primary floor (a player can carry two markets).

| Design | Legs | Trees | Clean | Product of `p0` | Mean leg hit |
|---|---:|---:|---:|---:|---:|
| one | 1 | 227 | 0.8634 | 0.8892 | 0.8634 |
| one | 2 | 624 | 0.8061 | 0.7825 | 0.8926 |
| one | 3 | 830 | 0.7386 | 0.6829 | 0.8944 |
| one | 4 | 546 | 0.6410 | 0.6091 | 0.8842 |
| one | 5 | 92 | 0.5326 | 0.5479 | 0.8630 |
| one | 6 | 16 | 0.5000 | 0.4768 | 0.8854 |
| one | 7 | 1 | 0 | 0.4415 | 0.8571 |
| all | 1 | 84 | 0.9405 | 0.9182 | 0.9405 |
| all | 2 | 186 | 0.7903 | 0.7994 | 0.8629 |
| all | 3 | 331 | 0.7976 | 0.7238 | 0.9053 |
| all | 4 | 455 | 0.7297 | 0.6353 | 0.8918 |
| all | 5 | 414 | 0.7053 | 0.5723 | 0.9014 |
| all | 6 | 450 | 0.6378 | 0.4965 | 0.8941 |
| all | 7 | 249 | 0.5382 | 0.4511 | 0.8698 |
| all | 8 | 126 | 0.4841 | 0.3848 | 0.8690 |
| all | 9 | 20 | 0.5500 | 0.3559 | 0.8833 |
| all | 10 | 19 | 0.3684 | 0.3125 | 0.8895 |
| all | 11 | 2 | 0.5000 | 0.2877 | 0.9091 |

### a6_qb_ok_split.jq — receiver floors by whether the expected starter was the primary passer

```
jq -s -c '<a6_qb_ok_split.jq>' R/CLA-313_scripts/panel.jsonl
```

Uses `ok`, which is known only after the game. Upper bound, not a usable rule. 104 season-weeks.

| Class | Changed n | Hit | `p0` | Same n | Hit | `p0` | diff | lo | hi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rec\|floor | 488 | 0.9098 | 0.9214 | 4,341 | 0.9205 | 0.9214 | −0.0108 | −0.0354 | 0.0139 |
| recyd\|floor | 266 | 0.7820 | 0.8494 | 2,569 | 0.8470 | 0.8493 | −0.0652 | −0.1192 | −0.0113 |
| rec\|floor2 | 218 | 0.9633 | 0.9747 | 2,002 | 0.9725 | 0.9747 | −0.0092 | −0.0325 | 0.0142 |
| recyd\|floor2 | 142 | 0.8662 | 0.9130 | 1,416 | 0.9103 | 0.9128 | −0.0443 | −0.0909 | 0.0023 |
| all | 1,114 | 0.8842 | 0.9136 | 10,328 | 0.9109 | 0.9126 | −0.0277 | −0.0541 | −0.0013 |

### a7_qb_stability.jq → `qb_stability_eval.jsonl`

```
jq -s -c '<a7_qb_stability.jq>' R/CLA-128_scripts/pg.jsonl > R/CLA-313_scripts/qb_stability_eval.jsonl
```

Receiver primary floors rebuilt from the weekly file without requiring CLA-128 features. Groups known before kickoff: `thin` = expected starter has under 150 window attempts; `unst` = the team's primary passer changed between its two previous games (and not thin); `stable` = the rest. 104 season-weeks.

| Market | Group | n | Hit | `p0` | Brier | Starter-as-expected rate | Stable n | Hit | `p0` | Brier | Rate | diff | lo | hi |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rec | thin | 681 | 0.9075 | 0.9187 | 0.0841 | 0.6916 | 4,436 | 0.9204 | 0.9189 | 0.0733 | 0.9078 | −0.0127 | −0.0366 | 0.0111 |
| rec | unst | 393 | 0.9084 | 0.9188 | 0.0834 | 0.7990 | 4,436 | 0.9204 | 0.9189 | 0.0733 | 0.9078 | −0.0119 | −0.0433 | 0.0195 |
| recyd | thin | 356 | 0.8343 | 0.8483 | 0.1385 | 0.6966 | 2,615 | 0.8417 | 0.8482 | 0.1334 | 0.9147 | −0.0075 | −0.0553 | 0.0403 |
| recyd | unst | 220 | 0.8318 | 0.8481 | 0.1401 | 0.8045 | 2,615 | 0.8417 | 0.8482 | 0.1334 | 0.9147 | −0.0097 | −0.0660 | 0.0466 |

By season (group legs, group hit vs stable hit):

- rec thin: 2022 113, 0.9027 vs 0.9134; 2023 170, 0.9118 vs 0.9251; 2024 136, 0.8897 vs 0.9283; 2025 143, 0.9161 vs 0.9055; 2026 119, 0.9160 vs 0.9328
- rec unst: 2022 66, 0.8636 vs 0.9134; 2023 87, 0.9310 vs 0.9251; 2024 91, 0.9121 vs 0.9283; 2025 81, 0.9506 vs 0.9055; 2026 68, 0.8676 vs 0.9328
- recyd thin: 2022 71, 0.8169 vs 0.8434; 2023 89, 0.8539 vs 0.8434; 2024 73, 0.8493 vs 0.8596; 2025 81, 0.8272 vs 0.8099; 2026 42, 0.8095 vs 0.8586
- recyd unst: 2022 39, 0.7949 vs 0.8434; 2023 56, 0.8214 vs 0.8434; 2024 50, 0.8400 vs 0.8596; 2025 46, 0.9130 vs 0.8099; 2026 29, 0.7586 vs 0.8586

### a8_floor_tail_corr.jq → `floor_tail_corr.jsonl`

```
cat R/CLA-313_scripts/panel.jsonl R/CLA-086_scripts/nfl_wf_legs.jsonl | jq -s -c '<a8_floor_tail_corr.jq>' > R/CLA-313_scripts/floor_tail_corr.jsonl
```

Primary passing floors against same-game tail-total legs from CLA-086 (`TCdd` = NO Over at the close + dd; `TFdd` = YES Over at the close − dd; 2022–2026). `QB` = quarterback floors, `RC` = receiver floors. `indep_both` uses the pair sample's own hit rates.

| Key | Pairs | Games | r | se | Both hit | Floor hit | Tail hit | Independent |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TC17_QB | 3,518 | 1,219 | −0.0580 | 0.0175 | 0.7766 | 0.8863 | 0.8829 | 0.7825 |
| TC17_RC | 7,664 | 1,322 | −0.0463 | 0.0112 | 0.7848 | 0.8904 | 0.8866 | 0.7894 |
| TC21_QB | 3,518 | 1,219 | −0.0391 | 0.0181 | 0.8150 | 0.8863 | 0.9233 | 0.8183 |
| TC21_RC | 7,664 | 1,322 | −0.0231 | 0.0114 | 0.8192 | 0.8904 | 0.9222 | 0.8212 |
| TC24_QB | 3,518 | 1,219 | −0.0388 | 0.0177 | 0.8320 | 0.8863 | 0.9420 | 0.8349 |
| TC24_RC | 7,664 | 1,322 | −0.0099 | 0.0114 | 0.8378 | 0.8904 | 0.9418 | 0.8386 |
| TC28_QB | 3,518 | 1,219 | −0.0497 | 0.0144 | 0.8553 | 0.8863 | 0.9682 | 0.8581 |
| TC28_RC | 7,664 | 1,322 | −0.0015 | 0.0114 | 0.8610 | 0.8904 | 0.9671 | 0.8611 |
| TF14_QB | 3,518 | 1,219 | 0.0951 | 0.0262 | 0.7925 | 0.8863 | 0.8832 | 0.7828 |
| TF14_RC | 7,664 | 1,322 | 0.0519 | 0.0173 | 0.7919 | 0.8904 | 0.8835 | 0.7866 |
| TF17_QB | 3,518 | 1,219 | 0.0882 | 0.0282 | 0.8258 | 0.8863 | 0.9233 | 0.8183 |
| TF17_RC | 7,664 | 1,322 | 0.0473 | 0.0188 | 0.8295 | 0.8904 | 0.9272 | 0.8256 |
| TF21_QB | 3,518 | 1,219 | 0.1092 | 0.0344 | 0.8587 | 0.8863 | 0.9613 | 0.8520 |
| TF21_RC | 7,664 | 1,322 | 0.0561 | 0.0231 | 0.8633 | 0.8904 | 0.9659 | 0.8601 |

### a9_real_ledger_exposure.jq — placed tickets, December 14–25

```
grep -h -E "KXNFL" /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -s -c '<a9_real_ledger_exposure.jq>'
```

This program uses the **older team parse** (no length guard). On these four slates every tree parsed to a real team.

| Slate | Tree | Tickets | Ticket-legs | Unique legs | Most legs in one ticket | Unique hit | Unique miss | Tickets with a tree miss | Tree the sole cause | Tickets won | Stake on losing tickets |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 14 | PITJAC\|JAC | 1 | 5 | 5 | 5 | 4 | 1 | 1 | 0 | 0 | $2.34 |
| Dec 14 | PITJAC\|PIT | 1 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | $2.34 |
| Dec 17 | SFLAC\|LAC | 1 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | $0.96 |
| Dec 17 | SFLAC\|SF | 1 | 2 | 2 | 2 | 1 | 1 | 1 | 0 | 0 | $0.96 |
| Dec 21 | NEKC\|KC | 16 | 54 | 36 | 17 | 25 | 11 | 12 | 0 | 0 | $24.55 |
| Dec 21 | NEKC\|NE | 11 | 40 | 27 | 11 | 22 | 5 | 6 | 0 | 0 | $17.18 |
| Dec 25 | BUFDEN\|BUF | 3 | 5 | 5 | 3 | 5 | 0 | 0 | 0 | 0 | $4.40 |
| Dec 25 | BUFDEN\|DEN | 4 | 7 | 7 | 3 | 7 | 0 | 0 | 0 | 0 | $5.86 |
| Dec 25 | LARSEA\|LAR | 14 | 76 | 43 | 11 | 41 | 2 | 3 | 0 | 3 | $65.19 |
| Dec 25 | LARSEA\|SEA | 15 | 75 | 35 | 8 | 33 | 2 | 4 | 0 | 3 | $66.19 |

Ledger summary printed before this pass: 268 passing-game ticket-legs in 34 tickets; by slate 7, 4, 94, 163.

### b1_d27_exposure.jq (corrected parse) and b1a (older parse, with leg lists)

```
cat /workspace/master-betting/data/real_bets/2026-12-27_D27_*.json | jq -s -c '<b1_d27_exposure.jq>'
```

Golden, `b1` (28 receipts, 20 with NFL legs; pre-bet fields only):

| Tree | Tickets | Stake | Unique legs | Players | Most legs in one ticket | Tickets with 3+ | Most copies of one leg |
|---|---:|---:|---:|---:|---:|---:|---:|
| JACDAL\|DAL | 12 | $34.40 | 6 | 3 | 3 | 1 | 8 |
| JACDAL\|JAC | 18 | $49.01 | 5 | 3 | 3 | 6 | 14 |
| SFKC\|KC | 8 | $19.57 | 4 | 4 | 3 | 2 | 6 |
| SFKC\|SF | 9 | $24.84 | 7 | 4 | 4 | 1 | 5 |
| TENLV\|LV | 13 | $36.78 | 6 | 4 | 3 | 1 | 8 |
| TENLV\|TEN | 14 | $39.26 | 8 | 4 | 3 | 3 | 5 |

- Per game (all NFL legs): JACDAL 20 tickets, $53.91, at most 7 legs in one ticket; SFKC 13, $36.78, 7; TENLV 15, $41.76, 8.
- Tickets holding a NO Over game total: five `D27_PM_PROT_*` tickets each with 0 quarterback floors and 2 receiver floors from that game; `D27_PROT_A_50X` and `D27_PROT_B_50X` with none.
- `c90_model_p`: 49 ticket-legs, 15 unique player legs; 5 without a model probability, 8 with one below 0.90, 0 with an ask below 0.90; `prob_source` NO_MODEL_P 5, model 10.
- `all_model_p`: 41 unique player legs; 9 without a model probability, 20 below 0.85, 8 below 0.80.

`b1a_d27_exposure_leg_lists_oldparse.jq` (same command shape) printed the per-tree leg lists, asks and copy counts used for the worked example. Golden totals: 28 tickets, 20 with NFL legs, stake $80.88, $53.91 on tickets with NFL legs. **It splits the San Francisco tree in two** (`SFKC|SF` 8 tickets $22.47 and a spurious `SFKC|SFK` 5 tickets $15.04 for `SFKALLEN10`); `b1` fixes that. Its per-tree lists show the ask from the first ticket holding each leg; the same leg can carry a different ask on another ticket.

### b2_d27_shadow_tagger.jq → shadow files

```
cat R/CLA-218_scripts/shadow_nfl02_upcoming.jsonl /workspace/master-betting/data/real_bets/2026-12-27_D27_*.json | jq -s -c '<b2_d27_shadow_tagger.jq>' > R/CLA-313_scripts/shadow_d27_all.json
jq -c ".legs[]" R/CLA-313_scripts/shadow_d27_all.json > R/CLA-313_scripts/shadow_legs_2026-12-27.jsonl
jq -c ".tickets[]" R/CLA-313_scripts/shadow_d27_all.json > R/CLA-313_scripts/shadow_tickets_2026-12-27.jsonl
jq -c ".slate[]" R/CLA-313_scripts/shadow_d27_all.json > R/CLA-313_scripts/shadow_slate_2026-12-27.jsonl
```

Golden: 197 leg rows, 20 ticket rows, 6 slate rows.

- Leg classes: `pass_rec` 92, `pass_qb` 38, `game_spread` 37, `rush` 19, `game_total` 7, `team_total` 4, `other` 0.
- Leg tags: `PROT_BELOW_96C` 149 (every YES *PROT leg, passing and rushing), `DIR_SHORT` 54, `MODEL_P_BELOW_85` 45, `DIR_NONE` 39, `QB_LISTED_CHANGE` 38, `MODEL_P_MISSING` 36, `QB_NO_HISTORY` 21, `DIR_LONG` 16, `QB_OWN_LEG_NO_HISTORY` 9. No `YES_PROP_NOT_PROT`, no `DIR_NO_ROW`, no passing leg with a null team, no null ask.
- Ticket tags: `QB_OWN_LEG_NO_HISTORY` on 9 tickets (A_500X, B_1000X, B_100X, B_250X and the five C90 tickets); `NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED` on the five PM tickets; no ticket over the unit or leg cap (largest: 3 units, 4 legs, on C90_1000X).

| Tree | Quarterback | Direction tag | Listed change | Tickets of 28 | Stake | Share of $80.88 | Unique legs | Units | Most copies | Slate tags |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| JACDAL\|DAL | D.Prescott | DIR_SHORT | no | 12 | $34.40 | 0.425 | 6 | 3 | 8 | share, copies |
| JACDAL\|JAC | T.Lawrence | DIR_SHORT | yes | 18 | $49.01 | 0.606 | 5 | 3 | 14 | share, copies |
| SFKC\|KC | P.Mahomes | DIR_NONE | no | 8 | $19.57 | 0.242 | 4 | 4 | 6 | copies |
| SFKC\|SF | B.Purdy | DIR_LONG | no | 9 | $24.84 | 0.307 | 7 | 4 | 5 | — |
| TENLV\|LV | F.Mendoza | QB_NO_HISTORY | no | 13 | $36.78 | 0.455 | 6 | 4 | 8 | share, copies |
| TENLV\|TEN | C.Ward | DIR_NONE | no | 14 | $39.26 | 0.485 | 8 | 4 | 5 | share |

Fixture re-run:

```
cat R/CLA-313_scripts/fixtures/direction_shadow_slim.jsonl R/CLA-313_scripts/fixtures/d27_receipts_slim.jsonl | jq -s -c '<b2_d27_shadow_tagger.jq>' > R/CLA-313_scripts/fixtures/expected_shadow_d27_all.json
cmp R/CLA-313_scripts/fixtures/expected_shadow_d27_all.json R/CLA-313_scripts/shadow_d27_all.json
```

The slim fixtures were written with `jq -c '{ticket, stake, legs: [.legs[] | select(.sport == "NFL") | {sport, series, ticker, side, game_key, side_ask, model_p}]}'` over the receipts and `jq -c '{kalshi_teams, team, status, flags, expected_qb_name, starter_changed, window_attempts}'` over the CLA-218 shadow file.

## Python port

- `cla313_leg_rules.py` — stdlib only. `run(direction_rows, tickets, slate_date)` returns `{legs, tickets, slate}` and validates every row. CLI: `--direction-shadow PATH --receipts PATH [PATH ...] --slate-date YYYY-MM-DD --out-dir DIR`; receipts may be single JSON files or one JSON Lines file, and are processed in the order given (the jq sums stakes in file order).
- Constants at the top: `UNIT_CAP 3`, `LEG_CAP 4`, `TREE_SHARE_CAP 0.3334`, `LEG_COPY_CAP 5`, `PROT_FLOOR 0.96`, `MODEL_P_FLAG 0.85`.
- `validate_row` rejects an unknown schema, a wrong key set, any `action` other than `"NONE"`, a non-zero (or non-numeric) `leg_adjust_pp` or `stake_change_usd`, an unknown tag or class, a passing-tree leg that does not lead with a direction tag, and a slate row whose `dir_tag` is not a direction tag.
- `jq_round` reproduces jq's half-away-from-zero rounding; Python's `round()` would give a different cent on exact halves.
- `parse_team_from_rows` is an extra, stricter team parse that is **not** used by `run` (see defect 1).
- `test_cla313_leg_rules.py` — 50 test methods: team parse, class map, each leg tag and their order, each ticket tag, each slate tag, rounding, validation, and row-for-row parity (values and key order) with the three saved jq outputs through the slim fixtures. Expected values were desk-checked against the jq, not run.

## Defects and behaviours worth knowing

Found by reading every program and by tabulating the saved shadow rows.

**Tagger (`b2`)**

1. **Team parse can still misread a team.** The length guard fixes 4-letter game strings (`SFKC` + `SFKALLEN10` → `SF`). In a 5-letter game string whose 2-letter team is listed first, a player whose first initial equals the other team's first letter is misread: `LVTEN` + `LVTTUCKER1` → `LVT`. Such a leg would get `DIR_NO_ROW` and its own one-leg tree, so tree counts and shares would be understated. Not triggered on December 27 (0 of 130 passing legs unresolved). Fix: resolve the team against the direction rows of that game (`parse_team_from_rows` in the port). `a9` and `b1a` use the older parse with no guard at all.
2. **Player props in class `other` are not checked for the *PROT rule.** `YES_PROP_NOT_PROT` is tested only on `pass_qb`, `pass_rec` and `rush`. A YES touchdown-scorer leg on a non-PROT series would pass untagged. None on December 27.
3. **A combined rushing-plus-receiving series would be classed `pass_rec`**, because the `REC` test runs before the `RSH` test.
4. **`PROT_BELOW_96C` also fires when the ask is missing**, because jq treats null as smaller than any number. No ask was missing on December 27. The port copies this.
5. **The two NO Over tags do not test the leg's side or type.** Any `pass_qb` leg in the game counts (passing touchdowns and an interception NO leg included), not only YES yardage floors. The receiver tag carries no distance from the closing total: the receipts do not hold the close.
6. **Slate share is of all 28 tickets' stake ($80.88)**, NBA-only tickets included, not of the 20 NFL tickets ($53.91).
7. **Slate rows carry `action` only**; they have no `leg_adjust_pp` or `stake_change_usd` key. Ticket rows have no `leg_adjust_pp`. The validator checks each schema for what it has.
8. **`slate_date` is a literal in the jq** (`"2026-12-27"`); the port takes it as an argument.
9. **`dir_tag` is `tags[0]` of the tree's first leg.** This is safe: slate rows hold passing legs only, and a passing leg's first tag is always its direction tag. All legs of a tree share one direction row.
10. **Only two team codes are mapped** from nflverse to Kalshi (`JAX`→`JAC`, `LA`→`LAR`). Any other mismatch would give `DIR_NO_ROW`, not a wrong match. Checked on the six teams of December 27 only.
11. `index()` returning 0 and `//` on a possibly-false value were checked at every use: each `index` sits in a boolean test (0 is true in jq) and each `//` guards a string, a number or null. `starter_changed` is compared with `== true`, not passed through `//`.

**Analysis programs**

12. **`a1`: the NO-ceiling rows at 0.85 and 0.90 are identical.** Every ceiling class is either below 0.85 (`int|no2`) or at 0.90 or above, so the two thresholds select the same legs. The floor pool at 0.85 includes `p20|yes1`.
13. **`a2`: "both hit" against the product of `p0` mixes level with correlation.** The pair sample over-weights teams with many qualifying players, whose legs run below the class base rate (SR_FF: r 0.008 yet both-hit 1.7 points under the product). Read `r` and the both-miss columns; `a8` reports the cleaner contrast from the pair sample's own hit rates.
14. **`a2`: `SP_CF` includes same-market pairs** (a player's receptions floor with his own receptions ceiling), which cannot both miss; that is part of its −0.10.
15. **`a3`: the standard error is a plain binomial over team-games**, not clustered by week; trees include both markets of one player; the `all` row spans 2022–2026 while `S`, `L`, `N` exist only from week 15 of 2023.
16. **`a4a`, `a4b`: the spread and cross-game designs draw different legs from the stack designs** (first team alphabetically per game, first player by id). Compare each design with its own product. `cross_game_4C` beats its product by as much as `same_team_4C` (0.7583 vs 0.7118; 0.7441 vs 0.7106), so the ceiling gap is level, not correlation.
17. **`stage1`: flag cuts are floor-index percentiles** (`v[floor(0.1 n)]`, `v[floor(0.9 n)]`) over twin rows strictly before the week, not the interpolated percentile CLA-218 used, so flag counts can differ slightly from CLA-218 §5.5. `fl` describes the previous-game starter, as in the CLA-218 backtest, not a listed starter.
18. **`a6`: `ok` is post-game knowledge** and includes in-game injuries.
19. **`a7`: `thin` takes priority over `unst`**; a team's first two games (`unst` null) fall into `stable`; `thin` uses weekly-file attempts, an approximation of the CLA-218 `NO_HISTORY` status (which counts aimed passes from play-by-play).
20. **`a9`: the ledger includes in-game placements and counts cash-outs as wins** (see the loss-autopsy notes in memory). "Stake on losing tickets" repeats a ticket's dollars under every tree it holds, so the column must not be summed.
21. The same ticker is quoted at different asks on different tickets (JAC P. Washington 25+ at 0.91 and 0.92), so per-leg asks in `b1a` are one ticket's read.
