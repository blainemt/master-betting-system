# CLA-254 — Implementation prototype: charted transition and half-court possession types

Worker 3, 2026-12-27. Research, spec and prototype only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened. No production file was edited. Dollars staked or changed by this brief: **$0**.

## 0. Read this first

**What was built.** A four-stage shadow pipeline that turns ESPN play-by-play into possession-type features for NCAAB (catalog row NCAAB-06) and for the NBA (where our player props, `*PROT` legs and Dabble legs actually are):

| Stage | What it does | Ran on real data? |
|---|---|---|
| A | Classifies every possession into six types by how it started and how fast the first action came | Yes: 344 NBA games, 2,757 NCAAB games |
| B | Builds strictly as-of team, matchup and player features for past games and for upcoming slates | Yes: 5,140 history rows, 156 target rows |
| C | Writes the shadow feed (`cla254.ptype.v1`) the parlay builder, the Dabble 16-leg builder and the pre-bet audit read | Yes: 528 rows for tonight and tomorrow |
| D | Post-mortem tagger: joins graded legs to the shadow rows and files each into a forward-test cell | Yes: 2,168 legs from three unseen slates |

**Verdict: ship the feed as a zero-dollar shadow; promote nothing.** The ten continuous features do not improve on the Kalshi mid walk-forward. Three flag cells looked strong on the 15 dates used for fitting; none beat its ask on the three slates held back (§7.4). Every row carries `action: "none"`, `p_adj: 0`, `stake_usd: 0`.

**What ran and what did not.**

| Item | Status |
|---|---|
| The four stages, the fixtures and 43 assertions | Run as inline `jq`. 43 of 43 pass |
| `ptype_shadow.py` and `test_ptype_shadow.py` | **Written, never executed.** `python3` is refused in this runner. They port the same stages and compare against the `jq` outputs in `tests/` |
| The saved `.jq` files | Re-typed copies of the programs that ran. `jq -f` is refused, so the files themselves were not run. With whitespace removed, the text of each of the five files appears inside a command that did run |
| True charted data (Synergy, CBB Analytics, Barttorvik) | Not on disk for any sport [V, CLA-164]. Web access is withheld. The pipeline is the free twin CLA-164 validated |
| NFL, NHL, NCAAF, MLB | The quantity does not exist there. Scope stays inside the six core sports; only the two basketball sports produce rows |

**Labels.** [M] measured in this run. [C] computed from measured values. [V] read from another report.

## 1. Bottom line

1. **The classifier reproduces both earlier tables exactly.** NBA: possessions, 8-second transition counts and transition points equal CLA-163's in 688 of 688 team-games, and rebuilt points equal the final score in all 688 [M]. NCAAB: all 33,641 type cells equal CLA-164's in counts and points [M].
2. **The NBA now has the six-type split it lacked.** Steal transition is 6.1% of possessions at 1.345 points; rebound transition 9.8% at 1.194; late-clock half court 31.4% at 1.097 [M] (§3.2).
3. **The feed is leak-free by construction and by check.** Features for a slate use games from earlier slates only. Zero of 5,296 rows fail the guard; a fixture with a same-day game confirms it [M].
4. **Continuous features: null against the mid.** On 10,029 tracked NBA legs with a tight quote, 9 of 50 walk-forward tests lowered the Brier score, none by two standard errors; 4 raised it by two or more [M] (§7.2).
5. **Three flag cells looked good in sample and failed out of sample.** On unseen legs at an ask of 90¢ or more: NO ceilings on transition-dependent scorers hit 78 of 86 (90.7%) against a 93.7¢ mean ask; YES floors in high-transition matchups 31 of 34 (91.2%) against 93.6¢; YES floors against transition-allowing opponents 38 of 41 (92.7%) against 93.8¢ [M] (§7.4).
6. **Protected legs and Dabble legs: nothing usable.** 178 `*PROT` YES legs at 90¢+ hit 87.6% against a 93.4¢ ask; two flag cells look better (35 of 36, 25 of 26) on four dates, and the opposite flag also looks better, so the pattern is not directional [M] (§7.5). 260 matched Dabble legs show no cell outside sampling noise [M] (§7.6).
7. **NCAAB has no new evidence.** Play-by-play on disk still ends Dec 23, the last date CLA-164 used. Its rejection stands [V]. Tonight and tomorrow have 40 NCAAB games; 11 are between two Division I teams with enough history and get full rows [M].

**Decision.** Run stages A to C before each basketball slate and stage D after grading. Log only. Change no probability, rung, gate, veto, multiplier or stake. Three forward tests are pre-registered in §10 with pass and kill rules.

## 2. Inputs

| Input | Path | Used for |
|---|---|---|
| NBA summaries, 2026-27 | `data/raw/nba_v2/summary/4019*.json` (344 final games, slates Oct 20 to Dec 25) | Stage A |
| NCAAB summaries, 2026-27 | `data/cbb/summaries/*.json` (2,757 final games, Nov 1 to Dec 23) | Stage A |
| NCAAB game table | `CLA-044_scripts/analysis_2027.jsonl` | Division I flag for history games |
| NBA slates | `data/raw/nba_v2/scoreboard/2026-12-22..24.json`; `CLA-236_scripts/targets_2026-12-27.jsonl`, `fwd26_targets.jsonl` | Target rows |
| NCAAB slates | `data/cbb/scoreboard_20261227.json`, `scoreboard_20261228.json` | Target rows |
| Tracked NBA legs | `CLA-053_scripts/nba_panel_box.jsonl` (13,215 legs, Dec 3 to 25) | §7 |
| Placed Dec 26 legs | `CLA-236_scripts/fwd26_legs.jsonl` (265 matched) | §7.4 |
| Protected YES legs | `CLA-102_scripts/prot_yes_joined.jsonl` (376) | §7.5 |
| Dabble legs | `CLA-088_scripts/legs_u.jsonl` (476 graded NBA legs) | §7.6 |

Summaries are missing for the Dec 22, 23, 24 and 26 NBA slates. Features for those slates are still computable, because they need earlier games only. That is what makes Dec 22, 23 and 26 usable as unseen test slates.

## 3. Stage A: the possession classifier

### 3.1 Rule

Events kept: shots, free throws, turnovers, offensive and defensive rebounds, steals. A possession is a run of events by one team inside one period.

| Step | NBA | NCAAB |
|---|---|---|
| Clock | 4 × 720 s, overtime 300 s | 2 × 1,200 s, overtime 300 s |
| Start `L` (steal) | Previous event is a turnover whose text names a steal; clock starts at that turnover | A `Steal` event; if it is listed before its own turnover at the same second, the two are swapped first |
| Start `D` | Defensive rebound by a player; clock starts at the rebound | Defensive rebound |
| Start `M` | Previous possession ended on a make | Same |
| Start `P`, `X`, `d` | Period start; any other change; team rebound (NBA) | Period start; any other |
| First action | First shot, free throw or turnover; `first` = its time minus the start time | Same |
| Early window `w1` | 8 s | 10 s |
| Middle window `w2` | 16 s | 20 s |

| Type | Definition |
|---|---|
| `TS` | start `L`, `first ≤ w1` (steal transition) |
| `TD` | start `D`, `first ≤ w1` (rebound transition) |
| `EM` | start `M`, `first ≤ w1` (early offence after a make) |
| `HE` | any other start, `first ≤ w1` |
| `HM` | `w1 < first ≤ w2` (half court, middle of the clock) |
| `HL` | `first > w2` (half court, late clock) |
| `U` | no shot, free throw or turnover recorded, or a negative time |

Each team-game row holds `[possessions, points]` per type for the team (`c`) and its opponent (`oc`). NBA rows also hold, per player, points and field-goal attempts split into transition (`tp`, `tf`), early (`ep`, `ef`) and late clock (`lp`, `lf`). The slate is the tip time minus ten hours, so late West-coast games stay on their own date.

### 3.2 Type tables [M]

| Type | NBA possessions | Share | Points per possession | NCAAB possessions | Share | Points per possession |
|---|---|---|---|---|---|---|
| `TS` | 4,164 | 6.1% | 1.345 | 27,554 | 7.1% | 1.336 |
| `TD` | 6,658 | 9.8% | 1.194 | 67,881 | 17.6% | 1.141 |
| `EM` | 2,750 | 4.0% | 0.996 | 23,246 | 6.0% | 1.022 |
| `HE` | 1,041 | 1.5% | 1.126 | 8,397 | 2.2% | 1.031 |
| `HM` | 31,906 | 46.8% | 1.155 | 157,810 | 40.8% | 1.060 |
| `HL` | 21,400 | 31.4% | 1.097 | 98,397 | 25.5% | 1.004 |
| `U` | 288 | 0.4% | 0 | 3,193 | 0.8% | 0 |
| All | 68,207 | | 1.140 | 386,478 | | 1.068 [C] |

NBA players: 7,221 player-game rows, 77,786 points, of which 17.4% came on transition possessions, 5.0% on early ones and 30.2% on late-clock ones [M].

### 3.3 Parity with the validation briefs [M]

| Check | Result |
|---|---|
| NBA rebuilt points equal the final score | 688 of 688 team-games |
| NBA possessions, 8-second transition count, transition points equal `CLA-163_scripts/nba_tg.jsonl` | 688, 688, 688 of 688 (10,822 transition possessions in both) |
| NCAAB type cells equal `CLA-164_scripts/ptype_game_2027.jsonl` in count and points | 33,641 of 33,641 |
| NCAAB team-games in CLA-164 with no row here | 1 (70 possessions credited to a team id that is not one of the two listed competitors) |

## 4. Stage B: as-of features

For each sport, slates are processed in date order. Features for every game on a slate are read from the state **before** that slate's games are added. Target rows never update the state.

**Eligibility of a history game:** both teams have 40 or more rebuilt possessions; for NCAAB the game is Division I against Division I.

**League values `L`** (all eligible earlier games): `tr` = (TS + TD) share, `ts` = TS share, `em` = (EM + HE) share, `hl` = HL share, `pt` = points per transition possession, `ph` = points per non-transition possession, `pp` = points per possession.

**Team rates** (4 or more earlier games, else null), shrunk toward the league value: shares use `(count + 150·L) / (possessions + 150)`; points per possession use 225 in place of 150. Offence versions end `_o`; allowed versions end `_d`. `pace` is mean possessions per team per game.

**Matchup features** for team S against opponent O:

| Field | Formula |
|---|---|
| `tr`, `ts`, `em`, `hl`, `pt`, `ph`, `pp` | `f_o(S) + f_d(O) − L` |
| `mixd` | `tr·pt + (1 − tr)·ph − pp` (what the type mix adds beyond aggregate efficiency) |
| `tdep` | `tr_o·pt_o / pp_o` (share of S's points expected from transition) |
| `deny` | `(tr_o(S) − L.tr)·(L.tr − tr_d(O))` |
| `P` | mean of the two paces |

**Player features (NBA; 5 or more earlier games):** `ppg`; `tppg` transition points per game; `trp` = `(transition points + 60·LP.tr) / (points + 60)`; `lcp` the same for late-clock points; `trf` = `(transition attempts + 30·LP.trf) / (attempts + 30)`. `LP` holds the league shares over all earlier player rows.

**League values before tonight [M].** NBA: `tr` 0.1587, `ts` 0.0610, `em` 0.0556, `hl` 0.3138, `pt` 1.252, `ph` 1.119, `pp` 1.140; player transition share of points 0.1742, late-clock share 0.3018. NCAAB: `tr` 0.2360, `ts` 0.0677, `em` 0.0802, `hl` 0.2689, `pt` 1.191, `ph` 1.039, `pp` 1.075.

**Spread of the centred matchup features over history rows [M]** (these set the flag cuts in §5):

| Feature (minus league) | NBA SD | NCAAB SD |
|---|---|---|
| `tr` | 0.0207 | 0.0439 |
| `hl` | 0.0452 | 0.0634 |
| Opponent `tr_d` | 0.0140 | 0.0291 |
| Game mean `ts` | 0.0090 | 0.0123 |
| Player `trp` (8+ points per game, 3,100 rows) | 0.0479 | n/a |
| Player `lcp` | 0.0556 | n/a |

**Row counts and checks [M].**

| Check | NBA | NCAAB |
|---|---|---|
| History rows | 688 | 4,452 (2,226 games, as in CLA-164) |
| History rows with matchup features | 564 | 2,832 (as in CLA-164) |
| Target rows | 76 (Dec 22, 23, 26, 27) | 80 (Dec 27, 28) |
| Rows whose latest input date is not before the slate | 0 | 0 |
| Player rows failing the same check | 0 | n/a |
| NCAAB matchup features equal CLA-164's to 1e-9 | n/a | 2,676 of 2,832; 154 more within 0.002; 2 larger (largest 0.017) |

The 156 NCAAB differences trace to five games that fall on a different date under the tip-minus-ten-hours rule than under CLA-164's Eastern date, which shifts which games count as "earlier" for those teams and for the league values.

## 5. Stage C: shadow-output schema `cla254.ptype.v1`

File per slate: `shadow_ptype_<slate>.jsonl` (prototype output: `CLA-254_scripts/shadow_ptype_2026-12-27_28.jsonl`). Proposed production home: `research/shadow/ptype/` (not created). Two row kinds.

### 5.1 Fields common to both kinds

| Field | Type | Definition |
|---|---|---|
| `schema`, `source` | string | `"cla254.ptype.v1"`, `"espn_pbp_ptype_twin_v2"` |
| `written_utc` | string | Write time. The audit compares it with `tip_utc` |
| `sport` | string | `"nba"` or `"ncaab"` |
| `game_id`, `tip_utc`, `slate` | string | ESPN event id, scheduled tip, slate date |
| `team`, `opp` | string | Abbreviations |
| `team_key`, `opp_key` | string | Join keys: abbreviation (NBA), ESPN team id (NCAAB) |
| `is_home` | bool | |
| `kind` | string | `"team"` or `"player"` |
| `status` | string | See §5.4 |
| `leak_ok` | bool | Every input date is before `slate` |
| `flags` | string[] | See §5.5 |
| `action`, `p_adj`, `stake_usd` | string, number, number | Always `"none"`, `0`, `0` |

### 5.2 Team row (both sports)

| Field | Definition |
|---|---|
| `asof_team`, `asof_opp` | Latest slate inside each side's rates |
| `g_prior_team`, `g_prior_opp`, `n_poss_prior_team`, `n_poss_prior_opp` | Sample sizes |
| `league` | `{tr, ts, em, hl, pt, ph, pp}` as of the slate |
| `exp` | `{tr, ts, em, hl, pt, ph, pp, mixd, tdep, deny, pace}` matchup values (§4); null without features |
| `centred` | `{tr_c, hl_c, ts_c, opp_tr_allow_c, g_tr_c, g_ts_c, g_hl_c}`: matchup minus league; `opp_tr_allow_c` = opponent `tr_d` minus league; `g_*` = mean of both sides minus league |

### 5.3 Player row (NBA)

| Field | Definition |
|---|---|
| `athlete_id`, `player` | ESPN athlete id and display name |
| `name_key` | Lower-case letters only (`"ayodosunmu"`): joins to tracker and Dabble rows |
| `kalshi_key` | First initial plus surname in capitals, suffixes dropped (`"ADOSUNMU"`): joins to Kalshi tickers |
| `inj`, `proj_min` | Listing and projected minutes copied from the slate input |
| `asof_player`, `g_prior` | Latest slate and games inside the player's rates |
| `ppg`, `tr_ppg` | Points and transition points per game |
| `tr_pts_share`, `late_pts_share`, `tr_fga_share` | `trp`, `lcp`, `trf` (§4) |
| `tr_dep_c`, `late_c` | `trp` and `lcp` minus the league player value |
| `tr_c`, `hl_c`, `opp_tr_allow_c` | Copied from the team row |
| `hints` | `{prot_yes_floor, no_ceiling, dabble_16}`; see §5.6 |

### 5.4 Status

| Status | Meaning | Reader behaviour |
|---|---|---|
| `OK` | 8+ team games (10+ for a player), latest input within 7 days (NBA) or 10 days (NCAAB) | Log flags |
| `OK_STALE` | Latest input older than that | Log flags and a staleness note |
| `THIN` | Fewer games than the `OK` bar | Log values, ignore flags |
| `NO_HISTORY`, `OPP_NO_HISTORY`, `TEAM_NO_FEATURES` | Fewer than 4 team games (5 for a player), unknown opponent, or no team row | Treat as absent |

### 5.5 Flags

Cuts are one SD of the centred feature (§4), fixed on history through Dec 25 before any leg result was read.

| Flag | Row | NBA cut | NCAAB cut |
|---|---|---|---|
| `TR_ENV_HI` / `TR_ENV_LO` | team, player | `tr_c ≥ +0.021` / `≤ −0.021` | `±0.044` |
| `LATE_CLOCK_HI` | team, player | `hl_c ≥ +0.045` | `+0.064` |
| `OPP_TR_ALLOW_HI` / `OPP_TR_DENY` | team, player | `opp_tr_allow_c ≥ +0.014` / `≤ −0.014` | `±0.029` |
| `STEAL_ENV_HI` / `STEAL_ENV_LO` | team, player | `g_ts_c ≥ +0.009` / `≤ −0.009` | `±0.005` (CLA-164's cuts) |
| `TR_DEP_HI` | player | `tr_dep_c ≥ +0.05` | n/a |
| `LATE_SCORER` | player | `late_c ≥ +0.055` | n/a |
| `TR_DEP_DENIED` / `TR_DEP_FED` | player | `TR_DEP_HI` with `OPP_TR_DENY` / `OPP_TR_ALLOW_HI` | n/a |
| `LISTED_OUT`, `LISTED_UNCERTAIN` | player | From `inj` | n/a |

### 5.6 What each reader does with it

| Reader | Join key | Reads | Must not do |
|---|---|---|---|
| Parlay builder | `(game_id, athlete_id)` or `(game_id, kalshi_key)`; team legs by `(game_id, team_key)` | Copies `flags`, `hints`, `status` into the leg's audit record | Change a probability, rung or stake. Protected Picks stay on and `*PROT` stays mandatory on every YES player prop whatever a row says |
| Dabble 16-leg builder | `(game_id, name_key)` | Copies `flags` and `status` per leg. `hints.dabble_16` is always `"none"` | Add, drop or reorder legs. Slips stay at exactly 16 |
| Pre-bet audit | Whole file | File present for the slate; `written_utc` before the first tip; every `leak_ok` true; two team rows per game; share of `NO_HISTORY`; zero rows with a non-`none` action | Block a ticket on a flag |
| Post-mortem | Stage D | `pm_tag`, `cells` per graded leg | n/a |

`hints` are labels for the forward tests, not instructions. `no_ceiling: "shadow_tailwind"` marks `TR_DEP_HI` players scoring 10+ points per game (lead L1). `prot_yes_floor: "shadow_tailwind"` marks `OPP_TR_ALLOW_HI` (lead L3). If L1 ever passes §10, its use is as an ordering for the standing rule "when a safer ceiling rung is at its exposure cap, switch to a different player": flagged players would be offered first. It would never justify a tighter rung.

### 5.7 Tonight's file [M]

528 rows for the Dec 27 NBA slate and the Dec 27 to 28 NCAAB slates. Zero leak failures. Zero rows with a non-`none` action.

| Rows | Count | Status |
|---|---|---|
| NBA team | 24 (12 games) | 24 `OK` |
| NBA player | 424 | 228 `OK`, 74 `OK_STALE`, 34 `THIN`, 88 `NO_HISTORY` |
| NCAAB team | 80 (40 games) | 21 `OK`, 1 `OK_STALE`, 29 `NO_HISTORY`, 29 `OPP_NO_HISTORY` |

The 58 NCAAB rows without features are games in which one side has fewer than four eligible Division I games. On a post-holiday slate that is mostly non-Division I opponents (not counted separately), and dropping them is the intended guard. NBA player flags tonight: `TR_DEP_HI` 49, `LATE_SCORER` 58, `TR_DEP_DENIED` 8, `TR_DEP_FED` 4, `TR_ENV_HI` 53, `TR_ENV_LO` 53, `LATE_CLOCK_HI` 105, `OPP_TR_ALLOW_HI` 53, `OPP_TR_DENY` 72. Nineteen players carry the L1 label and 53 the L3 label.

## 6. Stage D: post-mortem tagger (`cla254.ptype.pm.v1`)

Input: shadow player rows plus graded legs `{game_id, athlete_id or name_key, market, side, ask, hit}`. Output per leg: `row_status`, `flags`, `cells`, `pm_tag`, with `action: "none"` and `stake_usd: 0`.

| `cells` entry | Condition |
|---|---|
| `L1_NO_TRDEP` | NO leg, ask ≥ 0.90, `TR_DEP_HI` |
| `L2_YES_TRENV_HI` | YES leg, ask ≥ 0.90, `TR_ENV_HI` |
| `L3_YES_OPP_ALLOW` | YES leg, ask ≥ 0.90, `OPP_TR_ALLOW_HI` |

| `pm_tag` | Condition, first match wins |
|---|---|
| `NO_ROW` | No shadow row for the player |
| `HIT_IN_LEAD_CELL`, `HIT` | Leg hit, with or without a cell |
| `MISS_IN_LEAD_CELL` | Miss inside any cell |
| `MISS_LOW_TRANSITION_ENV` | YES miss with `TR_ENV_LO` |
| `MISS_LATE_CLOCK_ENV` | YES miss with `LATE_CLOCK_HI` |
| `MISS_TRANSITION_FED` | NO miss with `TR_DEP_FED` |
| `MISS_NO_PTYPE_SIGNAL` | Any other miss |

Run on the three unseen slates (2,168 legs) [M]: of 57 misses at an ask of 90¢ or more, 12 sat inside a lead cell, 6 were YES legs in a low-transition matchup and 39 carried no possession-type signal. Possession type explains few of our misses.

## 7. Backtest on real legs

### 7.1 Design

- **Legs.** 13,215 tracked Kalshi NBA player legs, Dec 3 to 25, 17 dates. 12,596 join to a feature row (95.3%) [M].
- **Fit dates.** 15 dates with play-by-play on disk (10,512 legs).
- **Held-back slates.** Dec 22 and 23 (2,084 tracked legs) and Dec 26 (265 placed legs). No result from these was read until the flags and cuts were fixed.
- **Baseline.** The last pre-game mid. Legs need a quote under 5¢ wide. "90¢+" means mid ≥ 0.90 in §7.2 and §7.3 and ask ≥ 0.90 (the executable definition) in §7.4.
- **Information timing.** Every feature uses games from earlier slates only (§4).
- **Clustering.** By date (15 clusters, so compare z with t on 14 degrees of freedom: 2.14 at 5%, 2.98 at 1%), and by player or game where stated.

Baseline calibration on the fit dates [M]:

| Group | Legs | Player-games | Hit | Mid | Ask | Brier, mid | Brier, ask | Brier, production `cp` |
|---|---|---|---|---|---|---|---|---|
| YES, mid ≥ 90¢ | 613 | 452 | 92.3% | 92.4% | 93.2% | 0.07076 | 0.07087 | 0.07081 |
| YES points, mid ≥ 90¢ | 89 | 89 | 89.9% | 91.7% | 92.5% | 0.09210 | 0.09259 | 0.09236 |
| NO, mid ≥ 90¢ | 1,884 | 918 | 93.9% | 93.4% | 94.3% | 0.05664 | 0.05662 | 0.05650 |
| NO points, mid ≥ 90¢ | 451 | 451 | 93.6% | 93.2% | 94.0% | 0.05986 | 0.05979 | 0.05971 |
| All tight legs | 10,029 | 1,051 | 83.2% | 82.6% | 83.4% | 0.13253 | 0.13252 | 0.13243 |
| Points, all prices | 2,620 | 1,045 | 81.8% | 81.9% | 82.6% | 0.14056 | 0.14062 | 0.14052 |

### 7.2 Ten continuous features against the mid [M]

Features: player `trp`, `lcp`; matchup `tr`, `hl`, `pt`, `ph`, `mixd`; opponent `tr_d`, `hl_d`; and `dep` = player `trp` × opponent `tr_d` (all centred). In the two pooled groups each feature is multiplied by −1 on NO legs. Model: `logit(p) = logit(mid) + a + b·z`, fitted on earlier dates, scored on Dec 10 to 14, Dec 15 to 19 and Dec 20 to 25.

| Group | Score tests with \|z\| ≥ 2.14 | Walk-forward tests lowering Brier | Lower by 2+ SE | Higher by 2+ SE |
|---|---|---|---|---|
| YES, mid ≥ 90¢ | 0 of 10 | 3 of 10 (largest −0.00074, z = −0.4, `tr`) | 0 | 1 (`trp`, z = 2.5) |
| YES points, mid ≥ 90¢ | 0 of 10 | not run (fewer than 100 training legs) | n/a | n/a |
| NO, mid ≥ 90¢ | 0 of 10 | 0 of 10 | 0 | 1 (`hl_d`, z = 3.4) |
| NO points, mid ≥ 90¢ | 1 of 10 (`trp`, 2.9) | 1 of 10 (−0.00002) | 0 | 0 |
| All tight legs, signed | 0 of 10 | 2 of 10 (both under 0.00002) | 0 | 1 (`trp`, z = 2.0) |
| Points, signed | 0 of 10 | 3 of 10 (largest −0.00032, z = −0.4) | 0 | 1 (`trp`, z = 4.5) |
| **All** | **1 of 60** | **9 of 50** | **0** | **4** |

Chance alone predicts three score tests past 2.14. The promotion bar from CLA-164 is a Brier change of −0.0005 with z ≤ −2.5; the one change larger than that in size (`tr` on YES floors) has z = −0.4. The single significant score test (`trp` on NO points legs) made the walk-forward Brier worse (+0.0017).

### 7.3 Flag cells on the fit dates [M]

Nine flags on four groups, 36 cells. Entries are flagged versus unflagged legs; "diff" is the difference in `hit − mid`.

| Group | Flag | Flagged: n, hit, mid, ask | Unflagged: n, hit | Diff | z (date) |
|---|---|---|---|---|---|
| YES 90¢+ | `TR_ENV_HI` | 102, 97.1%, 92.8%, 93.6% | 511, 91.4% | +5.3 | 3.2 |
| YES 90¢+ | `TR_ENV_LO` | 95, 86.3%, 92.0%, 92.8% | 518, 93.4% | −6.6 | −1.3 |
| YES 90¢+ | `OPP_TR_ALLOW_HI` | 95, 94.7%, 92.7%, 93.5% | 518, 91.9% | +2.5 | 1.0 |
| YES 90¢+ | `OPP_TR_DENY` | 110, 89.1%, 92.3%, 93.1% | 503, 93.0% | −3.8 | −1.2 |
| YES 90¢+ | `LATE_CLOCK_HI` | 110, 95.5%, 92.7%, 93.5% | 503, 91.7% | +3.5 | 1.5 |
| YES 90¢+ | `TR_DEP_HI` | 93, 92.5%, 92.8%, 93.6% | 520, 92.3% | −0.3 | −0.1 |
| YES 90¢+ | `LATE_SCORER` | 104, 93.3%, 92.6%, 93.5% | 509, 92.1% | +0.9 | 0.4 |
| NO 90¢+ | `TR_DEP_HI` | 324, 97.2%, 93.2%, 94.1% | 1,560, 93.3% | +4.3 | 3.8 |
| NO 90¢+ | `OPP_TR_ALLOW_HI` | 302, 96.4%, 93.5%, 94.4% | 1,582, 93.5% | +2.8 | 2.5 |
| NO 90¢+ | `TR_ENV_HI` | 292, 91.4%, 93.6%, 94.5% | 1,592, 94.4% | −3.1 | −2.0 |
| NO 90¢+ | `TR_ENV_LO` | 291, 91.4%, 93.1%, 94.0% | 1,593, 94.4% | −2.6 | −1.3 |
| NO 90¢+ | `LATE_SCORER` | 320, 92.2%, 93.5%, 94.4% | 1,564, 94.3% | −2.2 | −1.6 |
| NO 90¢+ | `LATE_CLOCK_HI` | 246, 93.5%, 93.5%, 94.4% | 1,638, 94.0% | −0.6 | −0.4 |
| NO 90¢+ | `OPP_TR_DENY` | 407, 93.6%, 93.3%, 94.2% | 1,477, 94.0% | −0.2 | −0.1 |

The two combined flags sit on cells too small to read (9 to 35 player-games each; two of the four hit 100%, which makes a clustered z meaningless).

**Lead L1, NO ceilings on transition-dependent scorers.** It survived every in-sample check I ran [M]:

| Check | Result |
|---|---|
| Clustered by player (225 players) | z = 3.5 |
| One leg per player-game | 142 flagged at 97.2% against a 92.9¢ ask; 776 unflagged at 93.3%; z = 2.9 |
| By week (Dec 3–9, 10–16, 17–25) | +6.1, +3.2, +4.1 points |
| By market | points +6.3 (75 legs at 98.7%), threes +4.5, rebounds +3.3, assists +2.5 |
| Dose (`tr_dep_c` under −0.05, to 0, to 0.05, to 0.08, above) | 94.8%, 92.2%, 93.9%, 96.8%, 97.5% |
| By scoring band, flagged vs unflagged | under 10 points per game 92.5% vs 94.0%; 10 to 16: 99.4% (169 legs, 17 players) vs 93.6%; 16+: 98.4% (62 legs, 8 players) vs 92.0% |
| Without the six most frequent flagged players | 96.2% (213 legs, 32 players) vs 93.3% |
| Expanding rule (shift learned from earlier flagged legs) | 301 legs, Brier change −0.0012, z = −1.4 |

**Lead L2, YES floors in high-transition matchups.** Clustered by game (88 games) z = 2.5; one leg per player-game 77 at 97.4% against 375 at 91.7%; same sign in each week (+3.7, +4.2, +8.0). All of it is rebounds and assists (78 of 78 hit); points legs were 9 of 10 and threes 12 of 14. The expanding rule made Brier worse (+0.0006 on 76 legs).

**Lead L3, YES floors against opponents that allow transition.** Weak here (+2.5 points, z = 1.0) but it is the direction CLA-163 logged as a lead before this brief [V].

### 7.4 The held-back slates [M]

Stage D applied the cells exactly as defined in §6 (ask ≥ 0.90) to legs the fit never saw.

| Cell | Tracked, Dec 22–23: n, hits, hit rate, mean ask | Placed, Dec 26: n, hits, mean ask | Combined hit rate | Combined mean ask |
|---|---|---|---|---|
| All YES, ask ≥ 90¢ | 173, 159, 91.9%, 92.9¢ | 94, 87, 94.7¢ | 92.1% | 93.5¢ |
| All NO, ask ≥ 90¢ | 418, 382, 91.4%, 93.9¢ | 23, 23, 91.6¢ | 91.8% | 93.8¢ |
| L1 `L1_NO_TRDEP` | 83, 75, 90.4%, 93.8¢ | 3, 3, 92.0¢ | **90.7%** (78 of 86) | 93.7¢ |
| L2 `L2_YES_TRENV_HI` | 24, 22, 91.7%, 92.9¢ | 10, 9, 95.2¢ | **91.2%** (31 of 34) | 93.6¢ |
| L3 `L3_YES_OPP_ALLOW` | 21, 20, 95.2%, 93.0¢ | 20, 18, 94.7¢ | **92.7%** (38 of 41) | 93.8¢ |

No cell beat its ask. L1's flagged legs hit 90.4% on Dec 22–23 against 91.6% for the other 335 NO legs, so even the ordering is gone on the executable definition. On the mid-based definition used for fitting, the same two days show 70 flagged legs at 94.3% against 289 unflagged at 90.7%: the sign depends on whether the 13 legs that qualify on the ask but not on the mid are counted. A result that flips on which side of the quote defines "90¢" is not a result.

Other flags on Dec 22–23 (mid-based) [M]: `OPP_TR_ALLOW_HI` on NO legs reversed (88.7% on 53 against 91.8%); `TR_ENV_HI` on YES rebounds and assists reversed (92.9% on 14 against 96.3%); `OPP_TR_DENY` on YES legs went 22 of 22 where the fit dates had it under-hitting.

**What L1 would be worth if the fit dates were the truth [C].** At a 94.1¢ ask and a 97.2% hit rate, $100 buys 106.3 contracts and expects $103.30 back: +$3.30. At the held-back 90.7% it expects $96.40: −$3.60. The sign of the dollar value depends on which sample is right, so the stake is $0.

### 7.5 Protected YES legs [M]

349 of 376 `*PROT` YES legs joined (Dec 21, 22, 23 and 25); 346 graded.

| Set | Legs | Player-games | Hit | Ask | Brier at the ask |
|---|---|---|---|---|---|
| All | 346 | 201 | 84.4% | 88.8% | 0.130 |
| Ask ≥ 90¢ | 178 | 134 | 87.6% | 93.4% | 0.109 |

| Flag, ask ≥ 90¢ | Flagged: n, hit | Unflagged: n, hit |
|---|---|---|
| `OPP_TR_ALLOW_HI` | 36, 97.2% | 142, 85.2% |
| `TR_ENV_HI` | 26, 96.2% | 152, 86.2% |
| `TR_ENV_LO` | 26, 92.3% | 152, 86.8% |
| `OPP_TR_DENY` | 32, 87.5% | 146, 87.7% |
| `TR_DEP_HI` | 25, 88.0% | 153, 87.6% |
| `LATE_SCORER` | 28, 85.7% | 150, 88.0% |
| `LATE_CLOCK_HI` | 9, 100% | 169, 87.0% |

Protected floors at 90 to 95¢ under-hit their ask by about six points, as CLA-205 and CLA-210 found [V]. Two flags look like they pick the better legs. Both the high-transition and the low-transition matchup flags beat the middle, which a real transition effect would not do. The sample is four dates and 134 player-games, and under the pooled 87.6% rate a cell of 36 legs hits 35 or more about 5% of the time [C]. No floor rung changes. `*PROT` stays mandatory on every YES player prop.

### 7.6 Dabble legs [M]

476 graded NBA Dabble legs; 260 joined (the rest fall on slates without features or before a player's fifth game).

| Side | Legs | Hit | Mean model probability |
|---|---|---|---|
| More | 73 | 64.4% | 57.5% |
| Less | 187 | 59.4% | 62.7% |

Largest cells: Less with `LATE_SCORER` 43 legs at 65.1% against 57.6% unflagged; Less with `TR_ENV_HI` 31 at 67.7% against 57.7%; Less with `TR_DEP_HI` 30 at 53.3% against 60.5%. The standard error on 30 legs near 60% is nine points. Nothing clears it, and the `TR_DEP_HI` cell points the opposite way from L1. No change to leg selection; slips stay at exactly 16 legs.

### 7.7 Tail totals, alt spreads and NCAAB

Not re-run. CLA-163 tested NBA transition share and possession length on tail totals (114 walk-forward tests, 0 better by two SE) and CLA-164 tested all six NCAAB types on tail totals, alt spreads, team totals and 10,752 real Kalshi legs (0 of 63 better than the mid by two SE) [V]. No game has been added to either sample since. The feed logs the team and game-level fields those tests would need, including `STEAL_ENV_HI/LO` at CLA-164's cuts for the forward cell CLA-164 handed to CLA-162.

## 8. Verdict by use

| Use | Evidence | Verdict |
|---|---|---|
| Protected star floors (`*PROT` YES) | Fit dates: two matchup flags +2.5 to +5.3 points. Held-back: 31 of 34 and 38 of 41, both under their asks. `*PROT` cells non-directional | **Shadow only.** `*PROT` stays mandatory |
| Right-tail breakouts and NO ceilings | L1 +4.3 points on fit dates, z = 3.5 by player; held-back 78 of 86 against a 93.7¢ ask | **Shadow only.** Not a veto, not a selector |
| Tail-total and alt-spread boosters | No new data; CLA-163 and CLA-164 rejected | **Reject** (unchanged) |
| Dabble 16-leg accuracy | 260 legs, no cell outside noise | **Reject.** Slips stay at 16 legs |
| Combo multiplier efficiency | No cell beats its ask out of sample | **Reject** |
| Pre-bet and post-mortem audit | Feed and tagger run end to end; 39 of 57 unseen 90¢+ misses carry no possession-type signal | **Adopt as logging** |

## 9. Prototype files and tests

Folder: `research/claude_architect/reports/CLA-254_scripts/`. `README.md` there has the run order and field guides.

| File | Content |
|---|---|
| `stage_a_nba.jq`, `stage_a_ncaab.jq` | Classifiers (§3) |
| `stage_b_asof.jq` | As-of features (§4) |
| `stage_c_shadow.jq` | Shadow feed (§5) |
| `stage_d_postmortem.jq` | Tagger (§6) |
| `ptype_shadow.py`, `test_ptype_shadow.py` | Python port and unit tests. **Never executed** |
| `stage_a_nba.jsonl`, `stage_a_ncaab.jsonl` | 688 and 5,514 team-game rows |
| `stage_b_asof.jsonl` | 5,296 rows (history and targets) |
| `shadow_ptype_2026-12-27_28.jsonl`, `shadow_ptype_all_targets.jsonl` | 528 and 1,251 shadow rows |
| `postmortem_ptype_unseen_dec22_23_26.jsonl` | 2,168 tagged legs |
| `legs254.jsonl`, `prot254.jsonl`, `dabble254.jsonl`, `fwd26_254.jsonl` | Leg tables joined to features |
| `res_wf_nba.jsonl`, `res_flags_nba.jsonl`, `res_robust_nba.jsonl`, `res_holdout_dec22_23.json` | §7 results |
| `tests/` | Fixtures, `jq` outputs on them, and three `*.cmd.txt` files holding the generator and assertion command lines exactly as they ran |

**Fixtures.**

- Two synthetic summaries (NBA 300 plays, NCAAB 160 plays) built from a repeating cycle of 15 plays (16 for NCAAB) that produces every type, a steal listed before its turnover, a team rebound, a two-shot foul with an offensive rebound, and period changes. Expected counts were derived by hand before the run: NBA home `HM [44, 68]`, `HL [36, 32]`, `HE [20, 0]`; away `EM [40, 40]`, `TD [20, 60]`, `TS [20, 40]`, `U [20, 0]`.
- A stage B league: four NBA teams with fixed fast and slow profiles over six slates, one NCAAB pair over five, plus a game under 40 possessions, a non-Division I game, a game on the target's own slate with absurd counts, targets with 3 and 4 earlier games, and an unknown opponent. Expected matchup values are closed-form (for example `172.5/750 + 152.5/750 − 0.19`).
- Seven graded legs, one per tagger branch.

**Assertions: 43 of 43 pass** [M]. Ten on stage A, eighteen on stage B (closed-form values to 1e-12, minimum-games rules, eligibility drops, the same-slate leak guard, the mix identity), eleven on stage C (flags, a threshold boundary 0.0133 against 0.014, statuses, constant key sets, zero action) and four on stage D.

**Pseudocode.**

```
A  for each final game: keep shot / free throw / turnover / rebound / steal events
     new possession when team or period changes
       start = P (period), D (def. rebound), L (steal), M (after a make), else X
     first = time of first shot, free throw or turnover minus start time
     type  = U | TS | TD | EM | HE | HM | HL   (windows 8/16 s NBA, 10/20 s NCAAB)
     add [1, points] to (team, type); NBA: add player points and attempts to the type bucket
B  for each sport, for each slate in date order:
     L = league rates from state;  f(team) = shrunk rates (>= 4 games)
     m(S, O) = f_o(S) + f_d(O) - L;  player rates (>= 5 games)
     emit rows for this slate's games and targets
     then add this slate's eligible history games to state      # targets never update state
C  for each target row: status, centred values, flags at fixed cuts,
     one team row + one row per listed player; action none, p_adj 0, stake 0
D  for each graded leg: find the player row; cells L1 / L2 / L3; pm_tag
```

## 10. Promotion and kill criteria

**Rejected now:** every field in §5 as a probability input, gate, veto, booster filter, leg selector or stake modifier.

**Forward tests (start Dec 27; cells exactly as stage D defines them; quote under 5¢ wide; one leg per player-game, the one with the lowest ask at or above 90¢).**

| Test | Cell | Pass, all required | Kill |
|---|---|---|---|
| L1 | NO leg, `TR_DEP_HI`, player at 10+ points per game | 300+ legs over 30+ slates in two calendar months; hit rate at least 1.5 points above mean ask; Wilson 95% lower bound above mean ask; flagged minus unflagged at least +2 points with player-clustered z ≥ 2.5 | Hit rate under mean ask after 150 legs |
| L2 | YES rebounds or assists leg, `TR_ENV_HI` | Same thresholds, clustered by game | Same |
| L3 | YES leg, `OPP_TR_ALLOW_HI` | Same thresholds, clustered by game | Same |

Today's count toward these, from §7.4 (all legs, not yet reduced to one per player-game): L1 78 of 86, L2 31 of 34, L3 38 of 41. All three are currently under their asks.

**What a pass would unlock.** L1: an ordering only. When a NO ceiling rung is at its exposure cap, the builder switches to a different player (never a tighter rung), and flagged players would be offered first. L2 and L3: a tie-break among `*PROT` YES floors that already clear the gate; `*PROT` is never removed. Any first stake after a pass is capped at $25 per ticket for 20 tickets, then reviewed.

**Probability use** needs more: 3,000+ graded legs at 90¢+ over 40+ slates and two months, a walk-forward Brier change against the mid of −0.0005 or better with clustered z ≤ −2.5, and the same sign in each month (CLA-164's bar, unchanged).

**Kill rule for the feed.** Drop the player columns after 60 NBA slates if all three tests are killed. Drop the NCAAB team rows on CLA-164's schedule (60 slate dates without |z| ≥ 2 against the mid on 90¢+ legs).

**Charted data.** Do not buy or scrape it. CLA-164's bound stands [V]: sampling noise, not labelling, limits the twin. Nothing here changes it.

## 11. Standing constraints

- Scope is the six core sports. Only NBA and NCAAB produce rows; possession type does not exist in the other four.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop.
- Dabble slips are always exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, switch to a different player. Never drop to a tighter rung.
- Leg hit probability and calibration come before quote value. No flag here is used because a price looks cheap.
- Stakes are in dollars. This brief stakes $0 and changes $0.
- Research only: no production edit, no bet, no RFQ, no daemon restart, no commit, no push, no SQLite file opened.

## 12. Limits

- **Python was not run.** The port and its tests are a specification until someone executes them against `tests/`. The `.jq` files are re-typed copies; if one disagrees with a golden output, the golden output is right. A text comparison with whitespace removed found all five inside commands that ran, which confirms the text and is not a run of the file.
- **One season, 15 fit dates.** Clustered z values on 15 clusters are generous. The three leads were chosen after looking at 36 cells; only the cuts were fixed beforehand.
- **Held-back sample is small and uneven.** Dec 22 had three games. L1 has 86 unseen legs from roughly 35 player-games; that cannot confirm or bury a 4-point effect, which is why §10 asks for 300 one-per-player-game legs.
- **Stale windows.** With summaries missing for Dec 22 to 24 and 26, 74 of tonight's player rows rest on a window more than seven days old.
- **Dec 22–23 rosters** were taken from each player's last team before the slate, so a player traded that week would sit on the wrong team row.
- **NCAAB Division I flag** comes from CLA-044's game table for history games. A production run needs that flag from the schedule feed; without it, games against non-Division I teams would enter the rates.
- **NCAAB has no player props** on Kalshi or Dabble in our data, so the NCAAB lane is team rows only.
- **Team rebounds and dead-ball starts** are lumped into `X` and `d`; ESPN logs no inbound event, so a possession after a timeout is timed from the previous event.
- **Slate rule.** Tip minus ten hours differs from CLA-164's Eastern date on five NCAAB games (§4).
