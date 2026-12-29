# CLA-246: Implementation prototype, referee whistle rate (NHL referees, power-play chances per 60)

Worker 5, Claude Architect. Written 2026-12-27 (PT). Research and prototype only: no bets, no RFQs, no production edits, no database opened, nothing committed or pushed. Stakes proposed by this report: $0.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Every Kalshi parlay discussed keeps Protected Picks on and *PROT on every YES player prop. Dabble slips are exactly 16 legs. A ceiling rung at its exposure cap is replaced by a different player, never a tighter rung. Nothing below changes those rules.

---

## 1. Summary

The topic is catalog item NHL-08: "prior penalties per 60 for assigned referees; apply to an upcoming game only after assignments are known." CLA-156 validated it and rejected it as a probability adjustment. CLA-238 built a cross-sport crew prototype that scored December NHL crews from ratings frozen on Nov 28. This brief builds the NHL item itself as a working pipeline, from raw files on disk to shadow rows the builders and the audit can read.

**What was built** (folder `research/claude_architect/reports/CLA-246_scripts/`):

- Seven jq stages: play-by-play parser, right-rail parser, game assembler, as-of rater, context reader, shadow game rows, shadow leg rows. All seven ran on real data.
- Five fixture sets with golden outputs, every value checked by hand (section 9).
- A Python port and 35 unit tests. **Python is refused in this runner, so the port has never been executed.** The jq stages are the reference.
- Shadow output for all 87 December games with a pregame crew, and for 299 real Kalshi NHL legs of Dec 26.

**What is new against CLA-156 and CLA-238:**

1. **Ratings roll forward through December.** Power-play chances are rebuilt from play-by-play penalties (correlation 0.986 with the official count) and joined to pregame crews, so the referee state is current to Dec 22, not Nov 28.
2. **A name alias that was costing coverage.** The pregame source writes "T.J. Luxmore"; the history writes "Thomas John Luxmore". With the alias, all 87 December crews are rated (82 before). The same mismatch leaves the production crew index empty on 10 of 87 games, and the deployed booster veto fails closed on those (section 11).
3. **A forward holdout.** Dec 26 (11 games, 299 real legs) was graded from box scores. No earlier fit saw it.

**Result.** The index works as a whistle forecast and fails as a leg forecast.

| Question | Evidence | Reading |
|---|---|---|
| Does the index predict whistles? | 485 rated games of 2026-27: correlation with the next game's residual 0.21; one crew SD = +0.46 chances per 60 (SE 0.10), +37 s of power-play time (10) | Yes |
| Does it predict goals? | Same games: +0.008 total goals per SD (0.105) | No |
| Does rolling forward help? | 72 December games: correlation with penalties 0.300 rolled, 0.281 frozen | Marginal |
| Does a crew term improve leg calibration? | Fit on Dec 8–18 (1,133 legs), scored on Dec 26 (279 legs): Brier 0.12126 without, 0.12428 with | **Worse out of sample** |
| Is the high-whistle cell real? | Dec 8–18: hit 73.1% against ask 82.4% (104 legs, 5 games). Dec 26: 86.3% against 82.9% (51 legs, 2 games) | Reversed |
| Does the deployed NHL referee veto separate losers? | 87 December games: NO Over 9.5 lost in 1 of 13 vetoed, 5 of 64 kept, 1 of 10 failed closed | No |

**Recommendation.** Ship the shadow rows as a log. Keep the coefficient at 0 and every action at `NONE`. The promotion test CLA-156 registered stays as written; its counters start on Dec 27 and stand at 0 of 250 games.

Three items for the Bet Placer owner, all outside this brief's authority:

1. Add the alias and an apostrophe-insensitive name match to the context builder. `research/context/build_context_2026-12-08.py` line 129 indexes `nhl_referee_index.csv` by the exact referee string. Two names differ between sources (T.J. Luxmore; Frederick L'Ecuyer with a typographic apostrophe), and the production index is null on exactly their 10 games.
2. `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py` line 899; file is 1,281 lines at commit e5fe9f6c9, unchanged in the working tree) should be log-only and fail-open. This repeats the CLA-148, CLA-156 and CLA-238 recommendation with 11 more games.
3. Refresh `research/context/ref_history/nhl_rightrail_slim` daily. It stops at Nov 28. A refresh closes the 105-game crew gap and confirms pregame assignments after the game.

---

## 2. What ran and what did not

| Item | Status |
|---|---|
| jq stages A1, A2, A3, B, C0, C, D on real data | Ran. Every number in this report comes from them |
| jq stages on the five fixtures | Ran. Golden files saved in `tests/` |
| `nhl_ref_whistle.py`, `test_nhl_ref_whistle.py` | Written, **never executed** (`python3 -c "print(1)"` is refused here) |
| DuckDB, parquet | Not used |
| Databases, production code, network | Not touched |

`jq -f` is also refused, so each saved `.jq` body was run by pasting it inline. The saved files are the text that ran.

---

## 3. Data and coverage

| Source | Content | Games |
|---|---|---|
| `research/context/ref_history/nhl_rightrail_slim/*.json` | Referees, official power-play chances, penalty minutes | 4,355 (2023-24 to Nov 28 2026) |
| `CLA-148_scripts/nhl_g.jsonl` | Same history with date and teams | 3,935 before 2026-27 |
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Play-by-play, 2026-27 | 600 (to Dec 22) |
| `research/context/2026-12-DD.json` | Pregame referees with fetch time | 87 NHL games on 11 slates, Dec 8–26 |
| `data/raw/nhl_box/2026020601..611.json` | Dec 26 finals and skater lines | 11 |
| `CLA-060_scripts/ft_legs.jsonl` | Real Kalshi NHL points legs, last pregame quote | 299 on Dec 26 |
| `CLA-120_scripts/kl.jsonl` | Graded real Kalshi NHL points legs, Dec 3–21 | 2,136 |
| `CLA-156_scripts/sk_all.jsonl` | Power-play role proxy per skater | 21,600 skater-games |

Coverage of 2026-27 (600 games to Dec 22):

| Crew source | Games | Chance count |
|---|---:|---|
| Right-rail (post-game, to Nov 28) | 419 | Official |
| Pregame context snapshot (Dec 8–22) | 76 | Play-by-play estimate |
| No crew on disk (Nov 29 – Dec 21) | 105 | Play-by-play estimate; feeds league and team terms only |

**Pregame availability.** All 87 December crews were fetched before the scheduled start. Shortest lead 54 minutes, median 5.5 hours.

**Gaps.** No play-by-play after Dec 22, so Dec 26 has penalty minutes and scores but no chance count. No context snapshot for Dec 27 existed at run time, so the latest slate scored is Dec 26. No Kalshi shots-on-goal market is on disk. Linespersons are stored but not rated.

---

## 4. Feature definitions

### 4.1 Game target

```
ppo   = power-play chances, both teams
        official (right-rail "x/y" denominators) when present, else the play-by-play estimate
mins  = 60; 63 when the game went past regulation      [assumption, as in CLA-156]
y     = ppo * 60 / mins
```

### 4.2 Play-by-play estimate of power-play chances (`stage_a1_pbp.jq`)

```
for each penalty event outside the shootout:
    man_minutes = duration        if type is MIN or BEN
                = 5               if type is MAJ or MAT
                = 0               otherwise (misconduct, game misconduct, penalty shot)
group penalties by (period, clock time)
net = man_minutes charged to home - man_minutes charged to away
net > 0 -> one chance for the away team;  net < 0 -> one chance for the home team;  0 -> none
pen = penalties of 2+ minutes, excluding penalty shots      pim = sum of durations
```

Checked against the official count on the 419 games that have both:

| Measure | Value |
|---|---|
| Correlation | 0.986 |
| Exact agreement | 358 of 419 (85.4%) |
| Within one chance | 417 of 419 (99.5%) |
| Mean, estimate vs official | 6.06 vs 6.13 |
| Root mean squared error | 0.40 |
| First half / second half exact | 86.6% (202 games) / 84.3% (217 games) |
| Penalty minutes equal to right-rail | 419 of 419 |

The estimate runs 0.06 low. A double minor counts as one chance here and sometimes as two officially.

### 4.3 As-of rater (`stage_b_rater.jq`)

For game *g* on date *d*, using only games dated strictly before *d*:

```
league_d  = (season-to-date sum of y + 30 * last season's mean) / (games + 30)
team_T    = sum over T's earlier games this season of (y - league) / (n_T + 8)
resid_g   = y_g - league_d - team_home - team_away            # known only after g
rating_i  = sum over referee i's earlier games of resid / (n_i + 100)
            at each season change n_i and the sum are multiplied by 0.6
ref_idx   = rating_ref1 + rating_ref2                         # chances per 60
rated     = two referees and min(n_ref1, n_ref2) >= 10
```

Parameters (K 100, team K 8, 30 prior games, carry 0.6, floor 10) are CLA-156's walk-forward choice. They were not re-tuned.

One change from CLA-156: league and team terms update from **every** finished game. Referee ratings update only from games with a two-referee crew. A game without a crew no longer drops out of the baselines.

Each date of the current season emits a snapshot: referee states, team terms, league base, the z reference, `ref_asof` (last date a crew result entered) and crew coverage.

### 4.4 Names

Lower-case, letters only, then an alias map: `tjluxmore -> thomasjohnluxmore`. That is the only pregame name of 39 that failed to match the history. Typographic apostrophes vanish in the normaliser, so "L’Ecuyer" matches.

### 4.5 Standardisation and flags

```
ref_z        = (ref_idx - mu) / sd     mu, sd over rated games of this season strictly before d
                                       (previous season's values until 100 rated games exist)
ref_z_fixed  = ref_idx / 0.2102        CLA-156's fixed scale; its registered test uses this
HIGH_WHISTLE = rated and ref_z >= 1    LOW_WHISTLE = rated and ref_z <= -1
```

On the 485 rated games of 2026-27 the two scales disagree on balance: `ref_z` gives 62 high and 98 low (mean −0.14), `ref_z_fixed` gives 72 high and 58 low (mean +0.09). On the 87 December crews they nearly agree: 8 high and 21 low against 8 and 20. Neither scale is to be re-chosen on leg outcomes.

### 4.6 Expected whistles

```
exp_pp_chances_60         = league_next + team_home + team_away + ref_idx
exp_pp_sec_shift_per_team = 18 * ref_z_fixed          # CLA-156: one crew SD = 18 s per team
```

### 4.7 Leg sign and role (`stage_d_shadow_legs.jq`)

```
market sign : +1 for points, goals, assists, shots_on_goal, power_play_points, total, team_total
              0 for spread and moneyline
side sign   : +1 for yes / over / more;  -1 for no / under / less
role weight : 0 when the leg names a player whose pp_role is "none"; 1 otherwise
signed_z    = market sign * side sign * role weight * ref_z     # null unless the crew is usable
advisory    = WHISTLE_TAILWIND if signed_z >= 1; WHISTLE_HEADWIND if <= -1; NEUTRAL; NONE if null
p_shadow    = sigmoid(logit(p_base) + coef * signed_z),  coef = 0
```

`pp_role` is supplied by the caller. The Dec 26 run used the CLA-156 proxy (last season's power-play ice time, or this season's power-play shot attempts). CLA-152's exact ice-time share is the better label where it exists.

### 4.8 Statuses

| Status | Condition (first match wins) | Usable pre-bet |
|---|---|---|
| `CREW_MISSING` | Fewer than two referees listed | No |
| `STATE_MISSING` | No snapshot dated before the slate | No |
| `STATE_UNSCALED` | Snapshot has no z reference | No |
| `CREW_POSTTIP` | Crew fetched at or after the start | No |
| `CREW_UNRATED` | A referee has fewer than 10 effective games | No |
| `RATED` | Otherwise | Yes, when fetch time is known to precede the start |

Flags: `HIGH_WHISTLE`, `LOW_WHISTLE`, `STATE_STALE` (referee state older than 14 days), `FETCH_TIME_UNKNOWN`, `UNKNOWN_REF` (a referee with zero games: check the alias map), `PROD_INDEX_DISAGREES` (opposite sign to the production z and at least 1 apart), `BP88_NHL_REF_VETO`, `BP88_NHL_REF_FAIL_CLOSED`.

---

## 5. Pipeline

```
play-by-play ----A1----> results ----+
right-rail ------A2----> crews ------+--A3--> games_all --B--> ref_asof (games, snapshots, state)
context json ----C0----> pregame ----+                              |
                              |                                     v
                              +-------------------------C--> shadow game rows --D--> shadow leg rows
                                                                    ^
                                                         leg requests (builder or audit)
```

Daily run order: A1 and A2 on new finals, C0 on the day's context snapshot, A3, B, C. Stage D runs whenever a builder or the audit has candidate legs. Stage B takes under ten seconds on 4,535 games. Commands are in the scripts README.

Stage C always scores a slate with the latest snapshot dated strictly before it. Stage B never lets same-date games inform each other.

---

## 6. Shadow-output schema and consumer contract

### 6.1 Game rows: `cla246.nhl_ref_whistle.game.v1` (60 keys)

One line per NHL game per build, proposed path `research/officiating/shadow/nhl_ref_games_YYYY-MM-DD.jsonl`.

| Group | Fields |
|---|---|
| Identity | `schema_version`, `feature_set`, `mode`, `generated_at_utc`, `sport`, `slate_date`, `game_key`, `event_id`, `home`, `away`, `tip_local` |
| Crew | `ref_names`, `ref_keys`, `linespersons`, `ref_source`, `ref_source_url`, `ref_fetched_at`, `ref_known_pregame` |
| State | `baseline_asof`, `baseline_age_days`, `ref_state_asof`, `ref_state_age_days`, `crew_coverage_season`, `shrink_k`, `season_carry`, `min_ref_games` |
| Index | `ref_n`, `ref_rating_pp60`, `ref_n_min`, `ref_idx_pp60`, `ref_z`, `ref_z_fixed`, `z_ref_src`, `z_ref_n`, `z_ref_mu`, `z_ref_sd` |
| Expectation | `league_pp60`, `team_adj_home`, `team_adj_away`, `exp_pp_chances_60`, `exp_pp_sec_shift_per_team` |
| Decision | `status`, `rated`, `usable_prebet`, `flag_high_whistle`, `flag_low_whistle`, `flags`, `audit_status` |
| Production comparison | `prod_pp_opp_z`, `prod_pim_z`, `prod_veto_would_fire` |
| Inert by contract | `promoted` (false), `weight` (0), `p_shift` (0), `stake_delta_usd` (0), `action` ("NONE"), `gate_effect` ("none") |
| Grader fills | `pp_chances_actual`, `pp_chances_resid`, `graded_utc` |

Example (Dec 26, real):

```json
{"game_key":"NHL:VAN@CGY:2026-12-26","ref_names":["Chris Schlenker","Cody Beach"],"ref_known_pregame":true,
 "baseline_asof":"2026-12-22","ref_state_age_days":4,"ref_n_min":104,"ref_idx_pp60":0.6016,"ref_z":3.0438,
 "ref_z_fixed":2.8618,"exp_pp_chances_60":5.6857,"status":"RATED","usable_prebet":true,
 "flags":["HIGH_WHISTLE","BP88_NHL_REF_VETO"],"action":"NONE","stake_delta_usd":0}
```

### 6.2 Leg rows: `cla246.nhl_ref_whistle.leg.v1` (47 keys)

| Group | Fields |
|---|---|
| Identity | `schema_version`, `feature_set`, `mode`, `generated_at_utc`, `leg_key`, `ticket_id`, `platform`, `sport`, `slate_date`, `game_key`, `event_id`, `market`, `side`, `player`, `player_id`, `rung`, `ticker` |
| Rules | `prot_required` (true on every Kalshi YES player prop) |
| Role | `pp_role`, `pp_role_known` |
| Crew | `ref_status`, `ref_usable_prebet`, `ref_z`, `ref_z_fixed`, `ref_n_min`, `game_flags` |
| Leg feature | `whistle_sign`, `signed_z`, `ref_aligned_against`, `advisory`, `same_game_no_pts_legs`, `exp_pp_sec_shift_team` |
| Quote | `p_base`, `ask`, `bid`, `width`, `quote_ts` |
| Shadow probability | `coef` (0), `p_shadow` (equals `p_base` while `coef` is 0) |
| Inert by contract | `p_shift` (0), `stake_delta_usd` (0), `promoted` (false), `action` ("NONE"), `gate_effect` ("none") |
| Audit and grading | `audit_status`, `outcome`, `actual` |

### 6.3 Consumer contract

| Consumer | Reads | Must not |
|---|---|---|
| Parlay builder (Kalshi) | `advisory`, `signed_z`, `same_game_no_pts_legs` for logging beside each NHL leg | Change a probability, a stake or a leg. Drop *PROT from a YES player prop. Protected Picks stays on |
| Dabble 16-leg builder | `advisory` on More and Less legs, for the slip log | Change the leg count from 16. Swap a leg on this field |
| Pre-bet audit | `ref_names`, `ref_z`, `ref_n_min`, `ref_known_pregame`, `ref_state_age_days`, `flags`, `audit_status` | Fail a ticket. `WARN` is a printed line, not a block |
| Post-mortem | `signed_z`, `ref_aligned_against`, `pp_chances_resid` | Attribute one loss or one night to a crew |

Rules that hold in every state, including after any later promotion:

- **Fail-open.** A missing, late, unrated or stale crew sets `advisory` to `NONE` and blocks nothing.
- **Replacement.** If a ceiling rung is ever passed over, the replacement is a different player in another game. Never a tighter rung on the same player.
- **Dollars.** `stake_delta_usd` is 0 on every row.

---

## 7. Does the index work?

### 7.1 Parity with CLA-156

Stage B reproduces `CLA-156_scripts/nhl_ref.jsonl` on all 4,354 games through Nov 28 2026. Largest gap in the index: 0.

### 7.2 Persistence, strictly as-of (2026-27, 485 rated games)

| Block | Games | Correlation of index with next-game residual | With power-play seconds |
|---|---:|---:|---:|
| Sep 29 – Oct 24 | 176 | 0.202 | 0.198 |
| Oct 25 – Nov 11 | 117 | 0.251 | 0.179 |
| Nov 12 – Nov 28 | 116 | 0.111 | 0.008 |
| Dec 8 – Dec 22 (pregame crews) | 76 | 0.283 | 0.224 |
| All | 485 | 0.207 | — |

The slope of residual on index is 2.45 (SE 0.53) against a target of 1.0. The index is under-dispersed this season, as CLA-156 found (2.4).

### 7.3 What one crew SD is worth (per unit of `ref_z`, ordinary standard errors)

| Outcome, both teams | Per SD | SE |
|---|---:|---:|
| Power-play chances per 60 | +0.455 | 0.101 |
| Penalties of 2+ minutes | +0.386 | 0.166 |
| Power-play seconds | +36.5 | 10.4 |
| Total goals | +0.008 | 0.105 |

| Crew flag | Games | Chances per 60 | Penalties | Power-play seconds | Total goals |
|---|---:|---:|---:|---:|---:|
| High (z ≥ 1) | 62 | 6.79 | 8.35 | 676 | 6.45 |
| Middle | 325 | 5.98 | 7.79 | 639 | 6.35 |
| Low (z ≤ −1) | 98 | 5.11 | 6.79 | 553 | 6.31 |

High against low: 1.7 more chances and two more minutes of power-play time per game. 0.14 goals.

### 7.4 Rolled-forward against frozen ratings

72 December games rated under both (Dec 8–22). Correlation between the two indices: 0.993.

| Correlation with | Frozen at Nov 28 | Rolled forward |
|---|---:|---:|
| Penalties | 0.281 | 0.300 |
| Power-play seconds | 0.227 | 0.242 |
| Chances per 60 | 0.321 | 0.338 |
| Residual | 0.276 | 0.296 |

Mean absolute change 0.08 SD, largest 0.30 SD, 4 of 72 flag changes. Rolling forward is the right design and makes little difference over three weeks. The alias matters more: it rates 4 more of these games and 5 of 87 overall.

Other checks on the 87 December pregame crews: correlation with the production `pp_opp_z` 0.917 (77 games with a production value); with realised penalty minutes 0.18 (0.31 without the 139-minute TB–FLA game); with total goals −0.01.

**Referee pool on Dec 22.** 46 referees, 42 with 30 or more effective games. Rating SD 0.150 chances per 60. Highest: Cody Beach +0.39, Jake Brenk +0.30, Riley Brace +0.25. Lowest: Wes McCauley −0.31, Carter Sandlak −0.24, Thomas John Luxmore −0.24.

---

## 8. Walk-forward backtest on real legs

Legs: real Kalshi NHL points NO legs with a last pregame quote under 5c wide, in games with a rated pregame crew. `p_base` = min(production calibrated probability, mid), the CLA-184 anchor. The crew term is `logit(p_base) + c * (−ref_z)`, fitted with a ridge penalty of 2. Standard errors are game-clustered.

Nothing here uses information dated after the leg's last pregame quote. Ratings for each slate come from the snapshot before it.

### 8.1 Samples

| Sample | Legs | Games | Hit rate | Mean ask | Mean `p_base` |
|---|---:|---:|---:|---:|---:|
| Dec 8–18 (8 slates) | 1,133 | 57 | 84.4% | 83.1% | 82.2% |
| Dec 26 holdout | 279 | 11 | 83.9% | 83.4% | 82.5% |
| Dec 26, ask 90c+ | 99 | 11 | 97.0% | 93.1% | 92.1% |

The Dec 26 legs were graded here from `data/raw/nhl_box` (292 of 299 matched to a skater line; 7 names did not match and are ungraded).

### 8.2 Hit rate against ask by crew flag

| Sample | Flag | Legs | Games | Hit | Ask | Hit − ask |
|---|---|---:|---:|---:|---:|---:|
| Dec 8–18 | High | 104 | 5 | 73.1% | 82.4% | −9.3 |
| Dec 8–18 | Middle | 797 | 40 | 85.6% | 83.2% | +2.4 |
| Dec 8–18 | Low | 232 | 12 | 85.3% | 83.2% | +2.2 |
| Dec 26 | High | 51 | 2 | 86.3% | 82.9% | +3.4 |
| Dec 26 | Middle | 105 | 4 | 86.7% | 83.1% | +3.6 |
| Dec 26 | Low | 123 | 5 | 80.5% | 83.9% | −3.4 |

At 90c and above: Dec 8–18 high 86.7% against 91.9% (30 legs, 5 games), middle 93.4% against 92.5% (227), low 92.6% against 92.4% (68). Dec 26 high 16 of 16, middle 36 of 39, low 44 of 44.

The Dec 8–18 high cell is the one CLA-156 flagged as five games, three of them nine-goal games. Dec 26 points the other way on two games.

### 8.3 Slope of (hit − ask) on `ref_z`, points of hit rate per SD

| Sample | All NO legs | Legs on power-play skaters |
|---|---:|---:|
| Dec 8–18 | −1.53 (SE 1.28), 1,133 legs | −3.82 (1.96), 460 first-unit legs |
| Dec 26 | +1.60 (1.42), 279 legs | +2.48 (1.50), 230 first- and second-unit legs |
| Pooled, inverse-variance | −0.13 (0.95), 68 games | — |

The two samples differ by 3.1 points with a standard error of 1.9. The role labels differ between samples (CLA-120's first-unit flag in the first, the CLA-156 proxy in the second), so the right-hand column is not a like-for-like pair.

### 8.4 Brier score

| Sample | `p_base` | Ask | Mid | With crew term |
|---|---:|---:|---:|---:|
| Dec 8–18, in sample | 0.12513 | 0.12493 | 0.12519 | fitted: c = 0.136 |
| Dec 10–18, walk-forward (882 legs) | 0.11415 | — | — | 0.11376 |
| **Dec 26, c fitted on Dec 8–18** | **0.12126** | 0.12115 | 0.12142 | **0.12428** |
| Dec 26, first-unit-only term (c = 0.256) | 0.12126 | — | — | 0.12297 |
| Dec 26, ask 90c+ (99 legs) | 0.03071 | — | — | 0.03104 |

Walk-forward folds inside Dec 8–18 (fit on earlier slates, score the next):

| Test slate | Legs | c | `p_base` | With term |
|---|---:|---:|---:|---:|
| Dec 10 | 226 | 0.085 | 0.12063 | 0.11975 |
| Dec 11 | 81 | 0.156 | 0.15494 | 0.15479 |
| Dec 12 | 255 | 0.149 | 0.11722 | 0.11608 |
| Dec 16 | 88 | 0.169 | 0.10224 | 0.10282 |
| Dec 17 | 162 | 0.159 | 0.07978 | 0.07939 |
| Dec 18 | 70 | 0.157 | 0.12937 | 0.13179 |

Inside December's first two weeks the term looked like a small gain: 0.0004 of Brier, better in 4 of 6 folds. On the first slate outside that window it cost 0.0030. A coefficient of 0.136 moves a 92% leg under a two-SD crew to 89.8%. That is 1.1 points per SD, two to ten times the 0.1 to 0.5 points CLA-156 derived from the mechanism, which is what a five-game cell fitted as signal looks like.

### 8.5 Calibration of `p_base` on Dec 26

| `p_base` bin | Legs | Mean `p_base` | Hit rate |
|---|---:|---:|---:|
| Below 0.80 | 109 | 0.724 | 0.706 |
| 0.80 – 0.90 | 93 | 0.856 | 0.871 |
| 0.90 – 0.95 | 65 | 0.924 | 0.985 |
| 0.95 and above | 12 | 0.959 | 1.000 |

One slate: 11 games, and legs within a game move together. No conclusion about the 90c+ bins should be drawn from it.

### 8.6 Shadow advisory on the Dec 26 board (all 299 legs, 292 graded)

| Advisory | Legs | Games | Hit | Ask |
|---|---:|---:|---:|---:|
| `WHISTLE_HEADWIND` | 44 | 4 | 90.7% (39 of 43) | 82.8% |
| `NEUTRAL` | 148 | 11 | 84.9% (124 of 146) | 82.0% |
| `WHISTLE_TAILWIND` | 107 | 6 | 80.6% (83 of 103) | 84.5% |

Headwind legs beat their ask and tailwind legs missed it. On one slate that is noise in either direction; it is certainly not support.

---

## 9. Unit-test examples

Fixtures and golden outputs are in `CLA-246_scripts/tests/`. Each value below was worked by hand and equals the jq output.

**A1, play-by-play** (`fixture_a1_pbp.jsonl`):

| Game | Events | Expected |
|---|---|---|
| 2026029001 | Home minor; coincident minors; away double minor; matched fighting majors; away misconduct; home penalty shot | `ppo_h` 1, `ppo_a` 1, `pen` 7, `pim` 30, `ot` false |
| 2026029002 | Home minor plus misconduct at one time; away bench minor; away minor in overtime | `ppo_h` 2, `ppo_a` 1, `pen` 4, `pim` 16, `ot` true |
| 2026029003 | One home minor against two away minors at one time; a shootout "penalty" | `ppo_h` 1, `ppo_a` 0, `pen` 3, `pim` 6, `ot` true |

**A2, right-rail:** `"0/2"` and `"1/4"` give `ppo` 6. "Frederick L’Ecuyer" gives `fredericklecuyer`. "T.J. Luxmore" gives `thomasjohnluxmore`. A one-referee row gives null chances.

**B, rater** (`fixture_b_games.jsonl`, two seasons):

| Game | Check | Value |
|---|---|---|
| g1, g2 (same date) | League = that date's mean 7; neither informs the other | `idx` 0 and 0; residuals −1 and +1 |
| g3 | Team terms −1/9 and +1/9 | residual −3 |
| g4 (new season) | League = (0 + 30 × 6) / 30; ratings carried at 0.6 | `lg` 6; `idx` = −2.4 / 101.2 = −0.023715; `nmin` 1.2 |
| g5 (no crew) | Baselines move, ratings do not | `lg` 187/31 = 6.032258; `idx` null; snapshot `ref_asof` stays Oct 1 |
| g6 (unknown referee r4) | r1 rating 1/102.2; r4 counts zero | `idx` 0.0097847; `nmin` 0; residual 3.003584 |
| Duplicate g6, unfinished g7 | Dropped | 6 game rows |

**C, shadow games** (`fixture_c_inputs.jsonl`; snapshot of Dec 5: alpha {50, 20}, beta {40, −10}, delta {60, −30}, epsilon {80, 45}; mu 0.02, sd 0.2):

| Game | Check | Value |
|---|---|---|
| TB@FLA Dec 6 | 20/150 − 10/140 | `ref_idx_pp60` 0.0619; `ref_z` 0.2095; `ref_z_fixed` 0.2945; expected chances 5.8 − 0.1 + 0.3 + 0.0619 = 6.0619; replica veto true (production z 1.2) |
| NYR@NYI | gamma has 5 games | `CREW_UNRATED` |
| SEA@VAN | One referee | `CREW_MISSING` |
| DAL@STL | Fetched 35 minutes after the start | `CREW_POSTTIP`; z −1.3946 but no flag |
| BOS@MTL | −30/160 − 10/140 = −0.2589 | `LOW_WHISTLE`, `PROD_INDEX_DISAGREES`, audit `WARN` |
| OTT@TOR Nov 30 | No snapshot before the slate | `STATE_MISSING` |
| COL@MIN Dec 25 | Referee state 21 days old; no start time | `STATE_STALE`, `FETCH_TIME_UNKNOWN`; not usable |
| TB@FLA Dec 2 | Must use the Dec 1 snapshot: 26/148 − 9/139 | `ref_idx_pp60` 0.1109; `ref_z` 0.4259 |
| WPG@CHI | omega unseen | `UNKNOWN_REF`, `CREW_UNRATED` |
| EDM@CGY | 20/150 + 45/180 = 0.3833 | `ref_z` 1.8167; `HIGH_WHISTLE`; replica veto true (penalty-minute index 0.8 above 0.75) |

**D, shadow legs** (`fixture_d_legs.jsonl`):

| Leg | Case | `signed_z` | Advisory | Other |
|---|---|---:|---|---|
| L1 | Kalshi NO points, first unit, high crew | −1.8167 | Headwind | `WARN`; same-game count 2 |
| L2 | Kalshi YES points, same game | +1.8167 | Tailwind | `prot_required` true |
| L3 | NO points, no power-play role | 0 | Neutral | Not in the same-game count |
| L4 | Dabble Less shots, low crew, joined by event id | +1.3946 | Tailwind | `prot_required` false |
| L5 | NO Over total, high crew | −1.8167 | Headwind | `WARN` |
| L6 | NO points, unrated crew | null | None | |
| L7 | Spread | 0 | Neutral | |
| L8 | YES points, role unknown | +0.2095 | Neutral | `prot_required` true; `pp_role_known` false |
| L9 | No game row | null | None | `NO_GAME_ROW` |
| L10 | NO points, second unit, same ticket as L1 | −1.8167 | Headwind | Same-game count 2 |

Every fixture row has `p_shadow` equal to `p_base`, `p_shift` 0, `stake_delta_usd` 0 and `action` "NONE".

The Python test file asserts all of the above, golden parity for each stage, the as-of property (adding a later game changes no earlier row) and order independence. It has not been run.

---

## 10. Reading by priority area

| Area | What this prototype gives | What it does not support |
|---|---|---|
| Protected star floors (YES, 90%+) | `prot_required` is set on every Kalshi YES player prop. `advisory` is logged | Any floor veto or boost. Dec 26 carried 7 YES legs. CLA-156: shots floors +0.2 points per SD (SE 1.0) |
| Right-tail breakouts | `signed_z` on YES rungs for the forward log | Any breakout pick. CLA-156: first-unit 2+ point slope +0.4 (0.9) on 481 games |
| Tail-total and spread boosters | `prod_veto_would_fire` and both flags per game, so the deployed veto can be scored daily | The veto itself (section 11). Spread legs carry sign 0 |
| Dabble 16-leg accuracy | Leg rows accept More and Less requests | Any swap. Slips stay at 16 legs. CLA-156: +2.4 (2.9) on 347 legs |
| Combo multiplier efficiency | `same_game_no_pts_legs` per ticket and game | Any stacking cap. The Dec 26 board listed up to 26 such legs in one game |
| Pre-bet and post-mortem audit | Crew names, z, sample size, fetch time, state age, a `WARN` line, and after grading the whistle residual | Blocking a ticket or blaming a crew for a loss |

---

## 11. Audit of the deployed NHL referee veto

`check_nhl_referees` vetoes an NHL tail-total leg when the production crew index has `pp_opp_z` or `pim_z` at 1.0 or more, a chance index above 0.15, or a penalty-minute index above 0.75 (thresholds at lines 40–42). With `strict=True` it fails closed when the index is missing. Stage C replicates the decision from the production numbers stored in each context snapshot.

All 87 December games with a pregame crew, Dec 8–26:

| Replica decision | Games | NO Over 9.5 lost (10+ goals) | 9+ goals | Mean total | Median penalty minutes |
|---|---:|---:|---:|---:|---:|
| Veto fires | 13 | 1 (7.7%) | 4 (30.8%) | 6.77 | 20 |
| Kept | 64 | 5 (7.8%) | 8 (12.5%) | 6.11 | 16 |
| Fail-closed, no production index | 10 | 1 (10.0%) | 3 (30.0%) | 7.30 | 18 |

The veto and the fail-closed rule together remove 23 of 87 games (26%). Their NO Over 9.5 loss rate is 2 of 23 (8.7%) against 5 of 64 (7.8%) for the games kept. No separation.

Vetoed games did carry more nine-goal games (4 of 13 against 8 of 64). The gap is 18 points with a standard error near 13.5. Three seasons of history say the long-run gap at 9.5 is under one point (CLA-156: 92.2% against 92.9% on 3,042 games).

On Dec 26 the veto fired on NYI–BOS (7 goals) and VAN–CGY (3 goals). The two ten-goal games were CBJ–WSH, which it kept, and PIT–CAR, which had no index.

**The fail-closed games are a name-matching fault.** The production index is null on exactly 10 games: the 5 refereed by T.J. Luxmore and the 5 refereed by Frederick L’Ecuyer. `nhl_referee_index.csv` lists them as "Thomas John Luxmore" and "Frederick L'Ecuyer" (plain apostrophe), and the builder indexes that file by the exact string (line 129). I did not trace the lookup code after that line. Two referees of 46 work about 11% of games, and the booster currently refuses every tail-total leg in them.

By this prototype's own flags the picture is the same: high-whistle 8 games (1 lost, mean total 7.5), low 21 (3 lost, 6.67), middle 58 (3 lost, 6.07).

---

## 12. Promotion criteria and kill rule

### 12.1 Implementation gates (all must hold before any leg test is read)

| Gate | Threshold | Today |
|---|---|---|
| G1. Python port passes `test_nhl_ref_whistle` and reproduces the 87 game rows and 299 leg rows value for value | 100% | Not run |
| G2. Pregame crew present with 30+ minutes of lead | 95% of games over 14 days | 87 of 87; shortest lead 54 minutes |
| G3. `UNKNOWN_REF` count | 0 over 14 days | 0 after the alias; 1 before |
| G4. `ref_state_age_days` at most 7 | 90% of slates | 10 of 11 slates (Dec 8 was 10 days) |
| G5. Play-by-play estimate against the official count | 80% exact, 99% within one, on 200+ new games | 85.4% and 99.5% on 419 |
| G6. Pregame crew equals post-game crew | 97% on 100+ games | Not measurable until the right-rail refresh resumes |

### 12.2 Leg test (CLA-156 section 15, unchanged)

Forward window: legs dated 2026-12-27 or later, `ref_usable_prebet` true, quote width under 5c. Dec 26 precedes the window and does not count.

Primary statistic: β = slope of (hit − ask) on `ref_z_fixed` for real Kalshi NHL points NO legs on first- and second-unit skaters, game-clustered. A veto of power-play skaters' points ceilings under `HIGH_WHISTLE` may be proposed only if all hold:

1. At least 250 rated games with legs and 40 flagged games. Today: 0 and 0.
2. β at or below −2.0 points per SD at three clustered standard errors.
3. Flagged legs at least 4 points below unflagged legs, relative to ask, in each chronological half.
4. Cyclic-shift placebo with step 1: fewer than 1 in 100 shifts reach β.
5. Box-score replication on the same games: first-unit 2+ point rate slope at least +1.5 per SD at two standard errors.
6. Weekly-refit walk-forward Brier at least 0.0003 better than the ask at two clustered standard errors.

Added here: criterion 6 must also hold on the last third of the window alone. The Dec 8–18 folds met a 0.0004 gain and the next slate lost 0.0030.

If promoted, the action is to pass over the flagged ceiling and take a different player in another game. Protected Picks and *PROT are unaffected.

### 12.3 Kill rule

After 250 rated games with legs, if the 95% interval for β lies inside ±1.5 points per SD, stop computing the index. Keep referee names in the context snapshot and nothing else.

### 12.4 Tail totals

The referee veto returns from log-only to a veto only if, on 300 or more new flagged games, NO Over 9.5 hits at least 2.5 points below unflagged games at 2.5 standard errors (the CLA-148 bar).

Stakes while in shadow: $0.

---

## 13. The other five sports

Not rebuilt here. CLA-238 holds the cross-sport crew prototype (NBA and NCAAB from ESPN summaries, same shadow contract shape). CLA-148 holds the verdicts: NBA and NCAAB persist and do not reach legs; NFL referee identity does not persist; NCAAF summaries list no officials; MLB plate-umpire tendency is catalog item MLB-06 and a separate brief.

---

## 14. Limits

- **The Python port is unexecuted.** Treat it as a specification until G1 passes.
- **One holdout slate.** Dec 26 is 11 games. Its slope has a standard error of 1.4 points per SD. It cannot settle a 2-point effect; it shows only that the Dec 8–18 fit did not carry.
- **December crews are pregame assignments.** No post-game crew is on disk after Nov 28. A late referee change would be credited to the wrong referee. CLA-148 measured 59 of 60 for the NBA; the NHL rate is unmeasured.
- **105 games have no crew** (Nov 29 – Dec 21). They inform the league and team terms only. `crew_coverage_season` is 0.825.
- **The chance estimate differs from the official count by one in 14% of games** and runs 0.06 low. December ratings carry that noise.
- **Role labels are proxies**, and the two leg samples in section 8.3 use different ones.
- **Seven of 299 Dec 26 legs are ungraded** (name mismatches with the box score, for example "Elias Pettersson (#25)").
- **Game-clustered errors on 11 to 57 games are rough**, and rows from one game are not independent tests.
- **Overtime length is assumed** at 63 minutes.
- **`ref_z` and `ref_z_fixed` disagree on balance** over the season (62 high and 98 low against 72 and 58). Flags near ±1 can differ.
- **Sections 7.3 and 7.4 use ordinary standard errors** on one row per game.
- **The veto replica** reads four index fields. The deployed function also accepts `penalty_rate` and a `high_penalty` flag, which no context snapshot carries.

---

## 15. Files

`research/claude_architect/reports/CLA-246_scripts/` (README has commands, golden values and traps):

| File | Rows | Content |
|---|---:|---|
| `stage_a1_pbp.jq` … `stage_d_shadow_legs.jq`, `build_leg_requests.jq` | | The eight programs that ran |
| `nhl_ref_whistle.py`, `test_nhl_ref_whistle.py` | | Python port and 35 tests, unexecuted |
| `res26.jsonl` | 600 | 2026-27 results with penalties and estimated chances |
| `rr_all.jsonl` | 4,355 | Referees and official chances per game |
| `games_all.jsonl` | 4,535 | Assembled game table |
| `ref_asof.jsonl` | 4,576 | As-of index per game, 40 snapshots, state of Dec 22 |
| `pregame_crews_nhl.jsonl` | 87 | Pregame crews, Dec 8–26 |
| `shadow_ref_games_dec2026.jsonl`, `shadow_ref_games_2026-12-26.jsonl` | 87, 11 | Shadow game rows |
| `leg_requests_2026-12-26.jsonl`, `shadow_ref_legs_2026-12-26.jsonl` | 299, 299 | Graded leg requests and shadow leg rows |
| `box_dec26.jsonl`, `ot_hist.jsonl`, `clock_run.json` | 11, 4,535, 1 | Supporting extracts |
| `tests/` | | Five fixtures and five golden outputs |
