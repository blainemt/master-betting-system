# 2026-12-26 Dabble 16 slip v2 (HELD FOR REVIEW)

Held for review; not delivered; not placed; exclude_from_grading. provenance: blend not live. Board fetched 2026-12-26T15:05:07-08:00. Selector dabble16_v2.1.

Joint p_est (indep) 4.244e-03; P(15/16) 0.0285; all-16 est 0.608x; 15/16 est 0.015x.
Anchors 6 / medium 3 / other 7; legs market_fair >= 80%: 6; sharp-anchored legs 10/16; avg market_fair 0.718; avg p_est 0.718.

Flags: PAYOUT_BELOW_FLOOR: all-16 est 0.61x < 20.0x; kept higher-probability legs (never swap an 80% shield for a 55% 0.8x leg); medium count 3 outside 6-10; BELOW_PROB_FLOOR: only 11 players cleared market_fair_p >= 0.70; fill tier fill_any; 10 legs below the 0.70 market floor (board-limited)

## Diagnostic

Expected legs hit: **11.48 / 16** (avg leg market probability 0.718, min 0.623).
P(16/16) 0.42%; P(15/16) 2.85%; P(14/16) 8.87%; P(>=15) 3.28%; P(>=14) 12.14%; P(>=13) 29.04%.
Legs >= 80%: 6; >= 75%: 6; >= 70%: 6; < 65%: 8; rare-event Less legs: 6; sharp-anchored: 10/16.
Payout multiple: all-16 est 0.61x (high bracket 23.263x); 15/16 est 0.01x. Multipliers {'0.7': 3, '0.5': 9, '0.6': 4}.
Board supply: players >= 80% 8, >= 75% 10, >= 70% 11; fill tier fill_any.
Assumption: independent legs (Poisson-binomial); same-game legs are correlated, so treat tails as guides.

| Lg | Tip | Game | Player | Stat | Pick | p_est | model | market_fair | anchor | sharp | Dabble nv | gap | dec | mult |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NHL | 4:00 PM PT | DET @ NSH | Ryan O'Reilly (NSH) | points | More 0.5 | 63.4% | 54.9% | 63.4% | sharp | 63.4% | 59.7% | -8.5 | 1.68 | 0.7x |
| NHL | 4:00 PM PT | NJ @ BUF | Tage Thompson (BUF) | points | More 0.5 | 64.8% | 60.9% | 64.8% | sharp | 64.8% | 66.1% | -3.9 | 1.52 | 0.5x |
| NHL | 4:00 PM PT | NYI @ BOS | David Pastrnak (BOS) | points | More 0.5 | 65.7% | 63.6% | 65.7% | dabble | n/a | 65.7% | -2.1 | 1.53 | 0.5x |
| NHL | 4:00 PM PT | NYI @ BOS | JJ Peterka (BOS) | shots on goal | More 1.5 | 62.3% | 67.6% | 62.3% | sharp | 62.3% | 60.0% | +5.3 | 1.67 | 0.7x |
| NHL | 4:00 PM PT | TOR @ MTL | Auston Matthews (TOR) | points | More 0.5 | 63.1% | 57.2% | 63.1% | dabble | n/a | 63.1% | -5.9 | 1.59 | 0.6x |
| NHL | 4:00 PM PT | WPG @ MIN | Mark Scheifele (WPG) | points | More 0.5 | 63.4% | 59.4% | 63.4% | sharp | 63.4% | 63.0% | -4.1 | 1.59 | 0.6x |
| NHL | 4:00 PM PT | WPG @ MIN | Maxim Shabanov (MIN) | shots on goal | More 1.5 | 64.7% | 55.1% | 64.7% | sharp | 64.7% | 57.6% | -9.6 | 1.74 | 0.7x |
| NHL | 7:00 PM PT | UTA @ LA | Logan Cooley (UTA) | points | More 0.5 | 62.8% | 56.9% | 62.8% | sharp | 62.8% | 62.6% | -5.8 | 1.6 | 0.6x |
| NBA | 4:00 PM PT | TOR @ ORL | Allen Graves (TOR) | 3-pointers | More 0.5 | 67.7% | 58.3% | 67.7% | dabble | n/a | 67.7% | -9.4 | 1.48 | 0.5x |
| NBA | 4:00 PM PT | TOR @ ORL | Collin Murray-Boyles (TOR) | double-double | Less 0.5 | 81.3% | 91.4% | 81.3% | dabble | n/a | 81.3% | +10.0 | 1.23 | 0.5x |
| NBA | 4:00 PM PT | TOR @ ORL | Jalen Suggs (ORL) | double-double | Less 0.5 | 85.8% | 83.1% | 85.8% | sharp | 85.8% | 87.1% | -2.8 | 1.15 | 0.5x |
| NBA | 5:00 PM PT | DET @ CHI | John Collins (DET) | double-double | Less 0.5 | 90.4% | 93.7% | 90.4% | dabble | n/a | 90.4% | +3.3 | 1.11 | 0.5x |
| NBA | 5:00 PM PT | DET @ CHI | Matas Buzelis (CHI) | 3-pointers | More 1.5 | 62.6% | 59.8% | 62.6% | dabble | n/a | 62.6% | -2.8 | 1.6 | 0.6x |
| NBA | 5:00 PM PT | DET @ CHI | Nic Claxton (CHI) | double-double | Less 0.5 | 86.8% | 96.0% | 86.8% | sharp | 86.8% | 88.6% | +9.1 | 1.13 | 0.5x |
| NBA | 5:00 PM PT | PHX @ DAL | Khaman Maluach (PHX) | double-double | Less 0.5 | 80.1% | 93.6% | 80.1% | sharp | 80.1% | 86.4% | +13.4 | 1.16 | 0.5x |
| NBA | 7:30 PM PT | MEM @ LAC | Cameron Boozer (MEM) | double-double | Less 0.5 | 83.3% | 80.1% | 83.3% | sharp | 83.3% | 88.7% | -3.2 | 1.13 | 0.5x |

Backups:


Estimated payout: 0.608x for 16/16; 0.015x for 15/16. Shield payouts are not strictly multiplicative; the actual app betslip payout controls.
All legs and backups are feed-only, unverified in the app.

Gate stats: {"rows": 2220, "sides_considered": 1163, "sharp_matched_sides": 800, "eligible_after_gates": 157, "eligible_players": 132, "pool_after_floor": 157, "pool_players": 132, "prob_floor_relaxed": true, "fill_tier": "fill_any", "players_market_ge_70": 11, "players_market_ge_75": 10, "players_market_ge_80": 8, "skip": {"market_not_allowed": 665, "model_below_market_gt_10pp": 65, "disagree_gt_7pp": 131, "multiplier_outside_0.5_1.0": 384, "leak_market_without_sharp_75:nba_threes_less": 19, "period": 107, "rare_event_more_side": 19, "no_model_market": 840, "standard_1x_market_below_65": 79, "leak_market_without_sharp_75:nba_assists_less": 10, "leak_market_without_sharp_75:nba_points": 48, "sharp_vs_dabble_disagree_gt_8pp": 17, "roster_injury": 8, "not_played_last_game": 9, "leak_market_without_sharp_75:nhl_sog_less": 61, "app_not_offered:unverified_and_likely_missing": 187, "leak_market_without_sharp_75:nhl_points_less": 5}, "injury_pdf": "https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-26_06_00PM.pdf", "unstarted_games": ["nba Detroit Pistons @ Chicago Bulls", "nba Memphis Grizzlies @ Los Angeles Clippers", "nba Phoenix Suns @ Dallas Mavericks", "nba Toronto Raptors @ Orlando Magic", "nhl Columbus Blue Jackets @ Washington Capitals", "nhl Detroit Red Wings @ Nashville Predators", "nhl New Jersey Devils @ Buffalo Sabres", "nhl New York Islanders @ Boston Bruins", "nhl Pittsburgh Penguins @ Carolina Hurricanes", "nhl Toronto Maple Leafs @ Montreal Canadiens", "nhl Utah Mammoth @ Los Angeles Kings", "nhl Vancouver Canucks @ Calgary Flames", "nhl Vegas Golden Knights @ San Jose Sharks", "nhl Winnipeg Jets @ Minnesota Wild"], "odds_api": {"events_listed": 14, "events_requested": 0, "events_cached": 0, "credits_used": 0, "errors": [], "key_present": true}, "fetch": {"feed_dir": "/tmp/dab_v2_test/snapwork2"}, "sharp_index_keys": 5848}
