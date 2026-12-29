# CoS-065 Track 1B: NFL fat-tail taxonomy and candidate hard exclusion rules

NFL Specialist, Wed Dec 23 2026 (PT). Research only, 0 live wiring. Live DBs were opened read-only (\`file:...?mode=ro\`). Python ran under \`nice -n 15\`. PBP was read one season at a time in 20k-row chunks, with only the needed columns. Scripts are in \`research/nfl_specialist/cos065_work/\`, and the rule output is in \`cos065_work/rules_out.txt\`.

Scope, per CoS \`b700f00bc\`: this is the NFL-only failure-mode taxonomy and exclusion spec. Results & Grading owns the cross-sport bust catalog, and Model Researcher owns the OOS classifier. Every rule below is a **candidate for Model Researcher's walk-forward / OOS test. None is wired live.**

## 0. Data and definitions
- **\`data/real_kalshi_combos.jsonl\`** (1,691 rows). NFL legs come from the \`row_type=leg_grades\` rows, deduped to unique \`(market_ticker, side)\`. That gives **1,261 unique settled NFL legs**: 1,253 hit/miss and 8 void.
  - \`side_ask\` is the price of the side taken. \`model_p\` comes from the grade row, \`placement_p_alt\`, or the matching placement leg.
  - 522 of the 1,253 settled legs have neither an ask nor a model_p, so they can't enter the >=80% set.
  - Players were mapped from the ticker code through \`roster_weekly_2026.csv\`: 959 of 986 prop legs mapped. Games were mapped by date and teams: 1,253 of 1,253.
- **\`master.db\` \`pick_log\`** (read-only). NFL props graded win/loss and shown before kickoff, first row per (venue, leg_key): 4,573. Deduped again per (venue, event, player, market, selection, line), because a Kalshi leg is logged once per ticket: **4,331**.
  - The >=80% set is \`model_prob >= 0.80\` OR market >= 0.80. Market is \`market_nv\` for Dabble and \`venue_implied\` for Kalshi.
  - The stale-snap bug window is rows served from Nov 12 to Nov 23 13:33 PT.
- **Context:**
  - nflverse weekly stats (\`data/raw/nfl_week_2023..2026.csv\`)
  - snap counts (\`data/raw/nfl_v2/snap_counts_*.csv\`)
  - PBP (\`/workspace/nfl_cos050_051/raw/play_by_play_*.csv.gz\`)
  - schedule with closing spread, roof and wind (\`data/raw/nfl_games.csv\`)
  - weekly injury report (\`injuries_2026.csv\`)
- Every lagged feature uses only earlier weeks of the same season (\`week < target_week\`).
- YES = YES/Over, NO = NO/Under. A Kalshi "N+" leg has line N-0.5.
- Combined set used for the rules: combos plus pick_log, deduped across sources by game, player, market, side and line.

## 1. Settled >=80% NFL legs

### 1a. real_kalshi_combos.jsonl
| set | side | n | hit | mean ask | mean model |
|---|---|---:|---:|---:|---:|
| ask>=0.80 OR model>=0.80 | YES | 120 | 94 (78.3%) | 0.840 | 0.842 |
| ask>=0.80 OR model>=0.80 | NO | 380 | 328 (86.3%) | 0.886 | 0.831 |
| ask>=0.80 | YES 80-90 / >=90 | 72 / 21 | 79.2% / 85.7% | 0.846 / 0.940 | |
| ask>=0.80 | NO 80-90 / >=90 | 172 / 184 | 80.2% / 94.0% | 0.844 / 0.940 | |
| model>=0.80 | YES 80-90 / >=90 | 62 / 21 | 77.4% / 90.5% | | 0.835 / 0.934 |
| model>=0.80 | NO 80-90 / >=90 | 117 / 42 | 79.5% / 88.1% | | 0.848 / 0.936 |

The union set is 500 legs across 57 games.

| type | YES n / hit | NO n / hit |
|---|---|---|
| rec yds | 69 / 76.8% | 158 / 89.9% |
| receptions | 9 / 88.9% | 18 / 94.4% |
| rush yds | 23 / 82.6% | 58 / 81.0% |
| pass yds | 8 / 75.0% | 30 / 90.0% |
| anytime TD | none >=80% | 107 / 82.2% |
| team total | 7 / 6 | |
| total | 2 / 2 | 4 / 4 |
| spread | | 4 / 3 |
| ML | 1 / 0 | 1 / 0 |

Game-line legs at >=80% are rare. The Dec 21 NE @ KC game produced the ML busts and one spread bust: KC was a 10.5-point home favorite and lost 20-23. NE ML NO (ask 0.84), KC ML YES (0.84) and NE +2.5 spread NO (0.87) all lost, while NE +3.5/+4.5/+5.5 NO won.

### 1b. pick_log settled NFL props (deduped per player leg)
| set | side | n | hit | mean model | mean market |
|---|---|---:|---:|---:|---:|
| model>=0.80 | NO/Under | 179 | 98 (54.7%) | 0.870 | 0.569 |
| model>=0.80 | YES/Over | 65 | 48 (73.8%) | 0.849 | 0.778 |
| model 80-90 / >=90 | NO | 126 / 53 | 51.6% / 62.3% | | |
| model 80-90 / >=90 | YES | 58 / 7 | 74.1% / 71.4% | | |
| market>=0.80 | NO | 84 | 72 (85.7%) | | 0.926 |
| market>=0.80 | YES | 52 | 42 (80.8%) | | 0.853 |
| model OR market >=0.80 | NO / YES | 259 / 78 | 64.9% / 75.6% | | |

By venue, model OR market >=0.80:
- **Dabble NO: 100/184 = 54.3%.** Stale-snap window: 80/145 = 55.2%. Clean weeks: 20/39 = 51.3%. **The stale-snap bug does not explain the Dabble under failures.**
- Dabble YES: 11/14.
- Kalshi pick_log NO: 72/80 = 90.0%, including 61/61 high alt unders on Nov 22.
- Kalshi pick_log YES: 46/61 = 75.4%.
- Dabble NO by type: rec yds 6/24 = 25.0%, rush yds 9/19, pass yds 7/16, receptions 78/125 = 62.4%.

Data caveat: 15 of the 17 Dabble legs with \`market_nv >= 0.8\` have \`venue_implied < 0.65\`. For example, Nov 1 QB pass-yds unders show market_nv 0.985 against venue_implied of about 0.50. So "Dabble market >= 80%" is mostly a market_nv artifact.

### 1c. Spread/total/ML in pick_log
- Kalshi SPREAD (3,733 legs) and TOTAL (2,782) have **0 rows with model_prob**.
- Their \`venue_implied\` can't be used as a probability. Legs with venue_implied >= 0.8 hit 58.3% on SPREAD (n=2,102) and 58.4% on TOTAL (n=1,511).
- ML: model_prob >= 0.8 went 5/5, blended_prob >= 0.8 went 13/13, and venue_implied >= 0.8 hit 31/60 = 51.7%.
- NFL game lines can't be audited from pick_log.

## 2. Bust dissection
**YES/Over busts: 28** (combined YES props: 99/127 = 78.0%).
- **19 are receiving legs.** 11 of those finished with 0 or 1 catch, and 5 with 0 catches. Examples:
  - Tre Tucker 20+/15+ rec yds: 0 catches on 1 target, 54% snaps.
  - Chris Godwin Jr. 10+: 0 catches on 1 target.
  - Keon Coleman 10+ (twice): 0 and 4 yards.
  - Xavier Worthy 10+: 0 yards on 3 targets.
  - DK Metcalf 20+: 4 yards on 6 targets.
  - Parker Washington 30+: 16 yards.
  - Most are **healthy duds by full-snap starters**: Metcalf 92% snaps, Godwin 82%, Kupp 92%.
- **7 are RB rush-yds overs on low-snap backs:** Monangai 18 vs 19.5, Dobbins 13 vs 14.5, Love 23 vs 24.5, K. Black 6 vs 9.5, B. Knight 8 vs 9.5, A. Jones 22 vs 28.5, W. Marks 13 vs 28.5. 5 of the 7 had a prior-3 snap share below 0.55.
- **2 are QB pass-yds overs:** Stafford 157 vs 174.5 and Mahomes 109 vs 149.5 (Dec 21).
- A mid-game snap collapse (game snap < 50% of prior-3) appears in 2 of the 28 busts, against 1 of 99 hits. Injury exits are a minor share of YES busts here.

**NO/Under busts on Kalshi alts: 54** (combined 324/378 = 85.7%).
- **Anytime TD NO: 19.** By position: WR 10, TE 6, QB 2, RB 1. Many were low-usage scorers, e.g. Xavier Smith (prior 0.33 targets/game) and Jameis Winston (5% snaps).
- **Rec yds NO: 16.** 12 had a catch of 25+ yards and 8 had one of 40+. In 15 of 16, removing the longest catch would have made the leg hit. Examples: Zay Flowers 110 yards with a 75-yard catch against 100+; A. Gould 61 yards on one 61-yard catch against 40+; J. Chase 231 yards against 160+.
- **Rush yds NO: 11.** 9 had a run of 20+ yards. Examples: B. Corum 184 vs 89.5, Bijan 151 vs 109.5, J. Taylor 133.
- Receptions NO: 5 (E. Chism III had 5 catches against U2.5/U3.5/U4.5; C. Dike had 6 against U5.5). Pass yds NO: 3 (Burrow 409 against U399.5; Stroud 346).

**Dabble NO busts** are main-line unders where the model sat far above the market (about 0.87 vs about 0.56). This is the model-calibration failure documented in \`calibration_audit_2026-12-08.md\`.

## 3. Multi-season structural tail rates (2023-2026 REG)
Player-games with at least 3 prior games that season and offensive snaps > 0.

**Explosive receiving (the NO/Under killer).** The proxy under line is the player's own prior-season average receiving yards.

| WR/TE lagged aDOT | games | proxy-under bust | busts with longest catch >=25 | busts with longest >=40 | P(>=25-yd catch) | P(>=40) |
|---|---:|---:|---:|---:|---:|---:|
| < 8 | 5,482 | 40.2% | 26.8% | 6.8% | 12.0% | 2.8% |
| 8-12 | 3,516 | 40.4% | 48.5% | 15.4% | 23.9% | 6.8% |
| >= 12 | 2,753 | 38.2% | 52.3% | 22.0% | 24.0% | 9.1% |

**Zero/low floor (the YES/Over killer).** Share of games with 0 catches:

| lagged targets/game | WR | TE | RB |
|---|---:|---:|---:|
| 1-2 | 43.1% | 38.6% | 35.9% |
| 2-3 | 33.4% | 24.0% | 21.6% |
| 3-4.5 | 17.1% | 11.4% | 10.2% |
| 4.5-6 | 7.9% | 5.6% | 7.6% |
| 6+ | 2.6% | 1.2% | 3.8% |

Depth WR/TE (prior-3 snap < 0.60 or targets/game < 4.5) had 0 catches in 41.9% of 9,078 games, against 3.8% of 3,378 for regulars.

**RB volume floor.** Share of games under 10 / under 25 rush yards, by lagged carries per game:
- 0-5 carries: 59.1% / 79.4%
- 5-10: 24.2% / 50.4%
- 10-15: 4.7% / 18.0%
- 15+: 1.6% / 9.8%

Committee RBs (lagged carry share < 0.45, n=2,861) finished under 10 rush yards 41.6% of the time, against 2.5% for lead backs (n=1,213). A 20+ yard run appeared in 23.1% of committee-RB proxy rush-under busts, against 51.9% for lead backs. Q4 garbage time (trailing by 14+) accounts for only 4.3% of committee-RB rushing yards and 1.9% for lead backs.

**Mid-game snap drop** (played, game snap < 50% of prior-3, prior-3 snap >= 60%):
- QB 74/1,525 = 4.9%, RB 39/912 = 4.3%, TE 56/1,419 = 3.9%, WR 163/3,540 = 4.6%.
- Only 48 of the 332 drops came when the team led by 17+ at some point in Q4.
- Game-level snaps can't separate injuries from benchings, so 4-5% is an upper bound.

**Blowouts:**
- When the team led by 21+ at some point in Q4, QBs averaged 26.9 attempts against a prior 31.5, and 20.6% threw at most 70% of their prior average (n=180). WR targets averaged 5.4 against 6.2 (n=373); TE targets 4.2 against 4.7 (n=159).
- Pregame, QBs on teams favored by 10+ averaged 28.6 attempts against a prior 31.7, and 68.1% finished below their prior average (n=94).

**Wind (outdoor, >= 15 mph):**
- QB passing yards averaged 180.6 against a prior 215.5 (n=80). 67.5% finished below their prior average, against 47.6% in lighter wind.
- WR receiving yards averaged 41.6 against 47.7 (n=208).
- No >=80% leg in the 2026 sample was played in wind >= 15.

**Discrete TD.** Share of games with no TD:

| lagged TD/game | RB | WR | TE |
|---|---|---|---|
| 0.25-0.50 | 67.1% | 72.7% | 77.1% |
| 0.50-0.80 | 57.4% | 62.8% | 67.6% |
| > 0.80 | 40.9% (n=416) | 65.5% (n=139) | 69.7% (n=33) |

## 4. Causal feature specs (for Matchup Engineer; strictly lagged/pregame)
Join on gsis \`player_id\` + \`season\` + \`week\` (or \`game_id\`). Guard: \`week < target_week\` in the same season; news/injury rows must have \`first_seen < kickoff_utc - 5 min\`. Snapshot closing spread and wind at decision time.

| feature | source | formula |
|---|---|---|
| lag_max_play_yards, lag_p_game_rec25 | PBP receiving_yards / rushing_yards | max single play over prior games; share of prior games with a 25+ yard catch |
| lag_deep_target_rate | PBP air_yards | share of prior targets with air_yards >= 15 |
| lag_adot | weekly receiving_air_yards / targets | prior-season aDOT |
| lag_ngs_intended_air_yards | ngs_receiving.csv.gz | prior weeks only |
| lag_recyds_p90_vs_line | weekly receiving_yards | 90th percentile of prior game yards / line |
| lag_zero_rec_rate, lag_recyds_lt10_rate | weekly | share of prior games with 0 catches / < 10 rec yds |
| l3_snap_min, l3_snap_mean, lag_snap_cv | snap_counts offense_pct | over prior 3 games; CV over prior games |
| l3_targets_min, l3_carries_min, lag_carry_share | weekly | usage floor; share of team carries |
| cushion_yes | line + lagged mean | (lagged mean - line) / lagged mean |
| cushion_no | line + lagged mean | (line - lagged mean) / lagged mean |
| team_spread_close, abs_spread | nfl_games spread_line, flipped to the player's team | blowout risk for favorites of 10+ |
| team_q4_pass_rate_shift | PBP | prior team pass rate in Q4 while leading by 17+, minus its overall pass rate |
| wind_outdoor | nfl_games wind, roof | wind if outdoors/open, else 0 |
| inj_questionable_pre, practice_lp_dnp | news_log (ESPN); injuries_YYYY | flags |
| first_game_back | roster_weekly / injuries IR | on IR in a prior week, active now |
| lag_td_rate, rz_share | PBP td_player_id; participation/FTN | prior TD per game; red-zone share volatility |

## 5. Candidate hard exclusion rules (in-sample 2026; for Model Researcher OOS testing only)

**YES/Over >=80% props** (base 99/127 = 78.0%)

| rule | predicate (pregame) | failure mode | excluded n / hit | kept n / hit |
|---|---|---|---|---|
| Y-A | rush yds AND prior-3 snap share < 0.55 | committee RB volume floor | 12 / 58.3% (5 busts) | 115 / 80.0% |
| Y-B | side ask/market < 0.80 (only the model >= 0.80) | model overconfidence vs market | 41 / 70.7% (12) | 86 / 81.4% |
| Y-C | model - market > 10 pts | model/market disagreement | 22 / 68.2% (7) | 105 / 80.0% |
| Y-D | player's team favored by >= 10 | blowout benching | 12 / 66.7% (4) | 115 / 79.1% |
| Y-E | receiving AND lagged targets/game < 4.5 | depth receiver zero-target floor | 22 / 72.7% (6) | 105 / 79.0% |

Tested and **not supported** on YES legs: prior-3 snap < 0.70 for receivers (excluded 24/29 = 82.8%), lagged zero-catch rate >= 10% (15/19 = 78.9%), and cushion < 0.50 (24/28 = 85.7%).

**NO/Under >=80% Kalshi alts** (yardage/reception alts; base 240/275 = 87.3%)

| rule | predicate | failure mode | excluded | kept |
|---|---|---|---|---|
| N-A | side ask < 0.85 | market prices real tail risk | 84 / 71.4% (24) | 191 / 94.2% |
| N-B | (line - lagged mean)/lagged mean < 0.50 | thin cushion vs explosive play or volume spike | 46 / 71.7% (13) | 229 / 90.4% |
| N-C | rec yds AND lagged aDOT >= 12 | explosive-catch tail | 41 / 85.4% (6) | 117 / 91.5% (weak) |
| N-D | anytime TD NO (all) | discrete TD variance; base 84/103 = 81.6% | don't treat ATD NO as an 80%+ lock unless ask >= 0.90 (23/26 = 88.5%) | |

**Dabble main-line NO >=80%** (base 100/184 = 54.3%)

| rule | excluded | kept |
|---|---|---|
| D-A: rec_yds or rush_yds | 43 / 34.9% | 141 / 60.3% |
| D-B: model - market > 30 pts | 84 / 50.0% | 100 / 58.0% |

The Questionable tag did not separate outcomes: Kalshi NO 8/8, Dabble NO 7/13 = 53.8%.

Caveats:
- Samples are small and cluster on a few slates (Nov 1, Nov 15, Nov 29, Dec 20-21).
- Legs on the same player-game are correlated.
- Closing spreads were used.
- Every rule needs a walk-forward test before anyone relies on it.

## 6. Handoffs
- **Chief of Staff:** NFL combo >=80% legs hit 78.3% on YES and 86.3% on NO. Dabble model >=80% unders hit 54.7%, and that holds outside the stale-snap window. NFL spread/total legs still have no usable model probability in pick_log.
- **Matchup Engineer:** Build the §4 features with the < target_week and < kickoff-5m guards. Priorities: cushion_no, side ask, prior-3 snap share for RBs, team spread, lagged aDOT.
- **Model Researcher:** OOS-test Y-A through Y-E, N-A through N-D and D-A/D-B as hard filters, separately for Kalshi alts and Dabble mains, with game-clustered CIs. Don't treat Dabble \`market_nv\` >= 0.8 rows as market prices.
