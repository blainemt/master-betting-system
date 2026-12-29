# CLA-344 packaging fork: findings

Written 2026-12-27, about 5:10 to 5:23 PM PT. Research only. Everything ran as inline one-line `jq`; Python and `jq -f` are refused in this runner. No file under `data/cbb/summaries` was opened and no result from Dec 27 onward was read.

## 1. Re-runs

Passes a, b, b2, c, f, e2, d2 and n2 were re-run from the saved bodies against the saved inputs. Outputs are in `out_<name>.json`. Every value compared against the main thread's printout matched exactly (30 spot values, including: fidelity r 0.326 / 0.381; Nov cuts -0.009415 / 0.038073; pooled walk-forward z 2.514 / 2.382 / 2.1 on 1,283 games; winning-side z 1.486 and 1.998; FTA mean 40.834; player n 8,175, z 2.702 / 2.452; real legs rows 11,571, NO Over 90c+ n 942, spread 90c+ z 1.804; NBA twin z -1.029). **No number differs.**

## 2. Defects, each checked against the real files

| # | Where | Defect | Checked | Effect on reported numbers |
|---|---|---|---|---|
| D1 | `d2_real_legs_tests.jq` (and `n3`) | The quote-width filter `(la - lm) < 0.025` is a float comparison on legs quoted exactly 2.5c wide. 400 of 11,839 NCAAB legs have that width; 132 pass and 268 fail by rounding noise | Re-ran with the cut at 0.0249 (drop all 400) and 0.0251 (keep all 400) | Small, no conclusion changes. NO Over 90c+: n 886 / 942 / 979; high-whistle minus mid +0.006 / +0.008 / +0.008; low-whistle -0.017 / -0.015 / -0.018; slope z -0.32 / -0.20 / -0.22. Spread 90c+ z 1.75 / 1.80 / 1.80. YES Over all z -1.02 / -1.02 / -1.13. NO Over 80-90c high cell +0.034 / +0.034 / +0.028. Moneyline cells unchanged (no 2.5c-wide rows there). Use `< 0.0249` or `<= 0.0251` in any v2 |
| D2 | upstream `CLA-069` table, inherited by `g344.jsonl`, `pl344.jsonl`, `team_state_asof_2026-12-23.jsonl` | Two games on 2026-11-27 (ESPN 401929289 Mississippi State v Penn State, 401920737 Northwestern v Northeastern) have an empty box: FGA, FTA and fouls are 0 for both teams while possessions are 66 and 67. Scores are present | Listed the rows; counted later games | (a) Pass a already drops them (3,456 team rows, not 3,460). (b) Passes b and f count them with 0 free throws: FTA mean 40.834 with them, 40.881 without; r(total miss, FTA) 0.347 with, 0.345 without; both are YES Over -20 misses and both sit in the "FTA at or under 25" group, so that share is 42 of 187 with them and 40 of 185 without (22.5% to 21.6%). P10 and P90 stay 25 and 58. (c) Each game adds about 66 possessions with 0 fouls to four teams' as-of sums, which lowers their `pfr` and `dfr` by roughly 0.015 each from Nov 28 on, so `w` for their later games is about 0.03 too low (0.6 SD). 22 later lined games are affected (1.3% of 1,730), 2 of them in the Dec 21 to 23 replay; California v Northeastern, the lowest-`w` game of the replay, is one. Not re-run here because the fix belongs in the upstream build; headline rates could move in the third decimal |
| D3 | `s1_legrules.jq`, `fav_ml` tag | A null `fav_ftp` falls through to `TIEBREAK_LAST`, because in jq `null < 0.7034` is true | 0 of 1,730 rows have a null FT%, so nothing printed changes | None today. Add an explicit null branch that returns `NA` |
| D4 | `s1_legrules.jq`, classes | Fixed November cuts (-0.0094, 0.0381) while `b2` uses an expanding cut (0.037 to 0.040) | 0 replay games fall between 0.0381 and 0.040, so replay classes are the same either way. The HI share drifts: 33% in November, 37% in December, 50 of 132 (38%) in the replay | None on printed counts. The hard-coded `class_rate_no_over` values are the pooled walk-forward rates, which include Dec 15 to 23, so the replay is not an out-of-sample check. MID and LO carry the same "unflagged" rate by design |
| D5 | `c_winning_side.jq`, FT% terciles | Cuts 0.7034 and 0.7162 come from November, when the shrunk FT% is tightly bunched. In December 431 of 854 games (50%) are "high" and 188 (22%) "mid" | Counts from `out_c.json` | The "top tercile" is not a stable class; its meaning changes as shrinkage relaxes. Report the FT% lead as a continuous slope (z 2.0 on 507 games) and not as a fixed threshold |
| D6 | `d1_real_legs_join.jq` | Spread and moneyline legs join to a side by exact team-name equality. 1,079 of 5,717 such legs have no match and drop out of the side tests | Counted `gt == null` | The side tests cover 81% of spread and moneyline legs. Totals are unaffected |
| D7 | `g344.jsonl` | 6 games carry a spread of -1.5 with a market probability of 0.50 to 0.505 (pick-em rows where the favourite label and the spread sign disagree) | Listed them | They fall outside every bucket of `by_sp` in pass f (the four buckets sum to 1,724, not 1,730) and sit in the lowest spread bin in `b2`. Negligible |
| D8 | `g344.jsonl` | 129 of 1,730 games have no market win probability | Counted | Pass c runs on 1,601 games; S1 tags those games `NA` (17 of 132 in the replay). As intended |
| D9 | `e2_player_floors.jq`, `n2_nba_twin_box_tests.jq` | Tercile cuts are full-sample, not as-of | Read the programs | Cell tables are descriptive; the slope z values do not depend on the cuts |
| D10 | `s1_legrules.jq` input | S1 reads the graded table `g344.jsonl`, so it can only replay. There is no pre-game adapter (slate plus `team_state`), and `team_state` has no FT% column and includes 11 non-D1 teams without names | Read the files | A live shadow run needs that adapter; it does not exist yet |
| D11 | `s2_ticketlint.jq` | `PLAYER_NO` legs raise no finding, although the standing order bans player NO ceilings | Fixture F03 holds one; no code fires for it | Outside the code list given for this stage; add a BLOCK code in v2 |

## 3. Ticket lint (`s2_ticketlint.jq`)

Ran on 10 fixture tickets and 8 real games from the replay file (outcome fields removed). All ten verdicts match the design: 3 BLOCK, 4 WARN, 3 PASS; every code fires at least once. Choices made where the brief was silent:

- `NO_OVER_WITH_POINTS_FLOOR` and `YES_OVER_WITH_POINTS_FLOOR` attach to the points-floor leg, one finding per such leg.
- `SAME_GAME_TAIL_PAIR` attaches to the second and any later tail leg of the game.
- `GAME_EXPOSURE_CAP` is computed on the wave and attached as a WARN to every ticket that holds the game, so it changes those verdicts; it is also listed in the wave row.
- `protected` is tested with `!= true`. jq `//` treats `false` as missing, so `(.protected // false)` style defaults must not be used on booleans; fixture F03 has one explicit `false` and one absent key and both are blocked.
- Tail distance uses half-point lines, which are exact in floating point, so the 15-point comparison is safe.

## 4. Not done

- No Python port and no parity test file were written (time).
- `n3_nba_real_total_legs.jq` was saved but not re-run: the tracked-leg table has no NBA total legs (0 rows), so there is nothing to test.
- The upstream fix for D2 was not attempted.
