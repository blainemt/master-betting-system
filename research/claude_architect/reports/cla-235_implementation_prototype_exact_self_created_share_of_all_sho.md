# CLA-235 — Implementation prototype: exact self-created share of all shot attempts (catalog NBA-08)

Claude Architect, Worker 7. Written 2026-12-27, 6:23 to 6:52 AM PT. Research, spec and prototype only. Nothing in production was read for writing, edited, restarted, committed or pushed. No SQLite database, parquet file or network source was opened. No bet was placed and no RFQ was created.

Scope: NBA only. This micro-stat has no counterpart in NFL, NHL, NCAAB, NCAAF or MLB, and no other sport was touched.

## 1. Verdict

**A working prototype exists and runs. It should ship as a $0 shadow feed and nothing more.**

- **What was built.** Eight stages that turn the ESPN game files on disk into a per-player shadow feed for a slate, plus a per-leg view for the Kalshi parlay builder, the Dabble 16-leg builder and the pre-bet audit. Folder: `research/claude_architect/reports/CLA-235_scripts/`.
- **What actually ran.** The stages ran as inline `jq` programs. Python is refused in this runner, so `self_created_share.py` and its 28 unit tests are a port that **has never been executed**. The golden values the tests check against come from the `jq` runs.
- **Is the feature "exact"?** No. A charted exact share is not on disk (catalog NBA-08 says it needs a scraper). The prototype computes the CLA-145 twin: unassisted makes plus misses weighted by how often each ESPN shot type is unassisted league-wide. CLA-145 measured that twin at 0.957 correlation with the paid Basketball Index creation grade.
- **Does it reproduce the validation?** Yes, exactly. Shots, player-games, the league table, features and 12,000 walk-forward rung probabilities match the CLA-145 files with zero difference.
- **Does it help win legs?** No. On 90%+ legs the twin changes Brier score by at most 0.00005 in either direction (standard error 0.00001 to 0.00006). On the one fresh forward day (Dec 26, 105 real legs) the Kalshi ask beat both ladders.
- **New field tested here.** A "role drift" field (last-5 share minus 20-game share) looked strong on stacked rungs (z = 3.1). On one rung per player-game it is +0.9 ± 1.5 points. It is logged in the feed and does nothing.
- **One useful audit catch.** The feed's history cannot see the injury report. On Dec 27, 25 of 155 floor rungs it rated 0.90+ belonged to players listed Out. The leg view marks these `PLAYER_LISTED_OUT`. Consumers must never treat the feed's ladder as a probability to bet on.

**Recommendation:** run `python3 -m unittest test_self_created_share -v` in the folder, then schedule the feed in shadow. Keep `promoted = false`, stake change $0. Do not build the NBA-08 scraper.

## 2. Data, limits and what ran

| Item | Value |
|---|---|
| Source | `data/raw/nba_v2/summary/*.json`: 344 ESPN summaries, Oct 20 to Dec 25 2026 |
| Gaps in that folder | No games for Nov 18 to 30. Most teams' newest game on disk is Dec 19 to 21; four Dec 25 games are present |
| Player-games | 7,578 with box minutes above zero |
| Field-goal attempts | 60,595 shot rows, 332 of them heaves or rows with no shooter |
| Feature rows | 2,862 strictly-prior rows, 280 players, 35 dates (Nov 4 to Dec 25) |
| Walk-forward test set | 2,507 player-games on 28 test dates, four chronological folds |
| Slate inputs | `data/predictions/nba_2026-12-27.json` (424 players, 12 games) and `data/raw/nba_v2/scoreboard/2026-12-2[0-7].json` |
| Forward day | 1,443 graded Dec 26 ticket-legs in `data/real_kalshi_combos.jsonl`, 118 unique points and threes legs |
| Dabble | 39 graded NBA points legs in `CLA-088_scripts/legs_u.jsonl` |

Tool limits in this runner: `python3`, `duckdb` and `jq -f` are refused. All arithmetic, fits and joins are single-line `jq`. The saved `.jq` files hold the program text as run; they were executed by pasting, not by file.

Leak control: every feature for a game uses only that player's earlier games, and the league shot-type table for a date uses only games on earlier Pacific dates. Ladder weights for a test fold were fit on earlier folds only (CLA-145 fits, reused unchanged). The Dec 26 forward day uses weights fit through Dec 15 and games through Dec 25.

## 3. Exact feature definitions

For each field-goal attempt in the play-by-play (`shootingPlay` true, 2 or 3 points attempted):

- `made` = `scoringPlay`. `assisted` = made and the play text contains " assists".
- `tip` = ESPN shot type contains "Tip" or "Putback". Tips count as attempts but never as self-created.
- Heaves, "No Shot" rows and rows with no shooter are dropped.

League table, as of slate date d (Pacific): `u[d][type]` = (makes − assisted makes) / makes over non-tip shots in games before d. A type with fewer than 30 makes uses 0.30.

Per player, over the last 20 games before d (window W):

| Field | Definition |
|---|---|
| `scs20` (the twin) | (unassisted non-tip makes + Σ over non-tip misses of `u[d][type]`) / all attempts |
| `um20` (free proxy) | unassisted non-tip makes / non-tip makes |
| `scm20` | Σ over non-tip misses of `u[d][type]` / non-tip misses |
| `scd20` | type-weighted makes and misses / attempts (ignores the assist flag) |
| `sc36` | self-created attempts per 36 minutes |
| `sc3s20` | same share on three-point attempts only (null under 20 threes) |
| `tipsh20`, `a3sh20` | tip share and three-point share of attempts |
| `scs_season` | the twin over all earlier games |
| `scs5`, `scs_drift5` | the twin over the last 5 games (null under 30 attempts), and `scs5 − scs20` |
| `tier` | low if `scs20` < 0.19, high if `scs20` ≥ 0.34, else mid (CLA-145 fixed cuts) |

Eligibility: 8 or more earlier games, 15 or more mean minutes and 60 or more attempts in the window.

Final league table through Dec 25 (46 shot types), for orientation:

| ESPN shot type | Unassisted share of makes |
|---|---:|
| Step Back Jump Shot | 0.622 |
| Pullup Jump Shot | 0.518 |
| Driving Layup Shot | 0.515 |
| Hook Shot | 0.339 |
| Floating Jump Shot | 0.171 |
| Jump Shot | 0.031 |
| Cutting Dunk Shot | 0.008 |

Reference points ladder (CLA-145 base model, unchanged). For rung k, with `m20` the 20-game points mean:

```
s = 1.6 * sqrt(m20 + 1)          z = (k - 0.5 - m20) / s
region = floor if z <= -0.7 ; ceil if 0.7 <= z <= 4 ; else none
x = [1, z, z^2, ln(m20 + 1) - 2.6, clip((min_l3 - min20) / 5, -2, 2),
     (min20 - 28) / 8, pts_sd20 / s - 1, start5]
p_base = sigmoid(w0 . x)                      # 8 weights per region
p_twin = sigmoid(w2 . [x, clip((scs20 - 0.275) / 0.13, -3, 3)])   # 9 weights
```

Weights are in `ladder_weights.json` (final fold, fit through Dec 15).

Post-mortem tag for a missed floor, from the game that missed:

```
minutes     if minutes < 0.75 * min20
volume      else if attempts per minute < 0.75 * (fga20 / min20)
role        else if attempts >= 8 and tonight's share <= scs20 - 0.10
efficiency  otherwise
```

## 4. The prototype

| Stage | File | Does | Output |
|---|---|---|---|
| 1 | `stage1_shots_box.jq` | ESPN summary → box lines and one row per field-goal attempt | `games235.jsonl` (344) |
| 2 | `stage2_player_game.jq` | shots → per player-game counts by shot type | `pg235.jsonl` (7,578) |
| 3 | `stage3_league_table.jq` | as-of league unassisted share by shot type, per date, plus a final table | `u235.json` |
| 4 | `defs_features.jq` + `stage4_features_replay.jq` | strictly-prior features for every qualifying player-game | `feat235.jsonl` (2,862) |
| 5 | `defs_ladder.jq` + `stage5_ladder_replay.jq` | out-of-fold rung probabilities, rungs 3 to 45 | `wf235.jsonl` (61,831) |
| 6 | `stage6_shadow_feed.jq` | the feed for one slate | `shadow_nba08_2026-12-27.jsonl` (424) |
| 7 | `stage7_forward_day.jq` | graded Kalshi legs joined to as-of features | `fwd_dec26.jsonl` (118) |
| 8 | `stage8_leg_view.jq` | per-leg view for builders and the audit | `tests/expected_leg_views.jsonl` (9) |

Python port: `self_created_share.py` (`stage1`, `stage2`, `league_table`, `table_for_slate`, `feats`, `feature_replay`, `rung_probs`, `miss_tag`, `shadow_row`, `leg_view`, `build_feed`, CLI). Not executed.

Intended command once the tests pass:

```
python3 research/claude_architect/reports/CLA-235_scripts/self_created_share.py \
  --slate 2026-12-28 \
  --out research/claude_architect/reports/CLA-235_scripts/shadow_nba08_2026-12-28.jsonl
```

It reads the summary folder, `data/predictions/nba_<slate>.json`, the scoreboard files for the slate and the seven days before it, and `ladder_weights.json`. It writes one JSONL file and nothing else.

### Parity with CLA-145 (all checks ran)

| Check | Result |
|---|---|
| Shot arrays per game | identical in 344 of 344 games |
| Player-game rows, 27 fields | 7,578 rows, 0 with any difference |
| Play-by-play attempts vs box FGA | equal on 7,548 rows, within one on 7,577 |
| League table | equal on all 49 dates |
| Feature rows, 28 fields | 2,862 of 2,862 matched, largest difference 0 |
| Rung probabilities, both arms | 12,000 of 12,000 rows at rungs 5 to 40, largest difference 0 |

Stage 1 is self-contained: it parses the box score itself, where CLA-145 borrowed the box table from CLA-140.

## 5. Unit-test examples

### 5.1 Hand-worked game (`tests/fixture_summary_game.json`)

A synthetic two-period game, AAA 12, BBB 7, 21 plays. Seventeen shot rows survive: 16 player attempts and one heave with no shooter. Two free throws are dropped. One three has no `pointsAttempted` field and is recognised from the text.

| Player | Attempts | Makes | Assisted makes | Tip or putback attempts | Unassisted non-tip makes | Non-tip misses by type |
|---|---:|---:|---:|---:|---:|---|
| 101 Alan Creator | 6 | 3 | 0 | 0 | 3 | Driving Layup 1, Pullup 1, Jump Shot 1 |
| 102 Bo Finisher Jr. | 4 | 2 | 1 | 2 | 0 | Hook 1 (blocked) |
| 201 Dé Shooter | 5 | 3 | 2 | 0 | 1 | Jump Shot 2 |
| 202 Eli Passer | 1 | 0 | 0 | 0 | 0 | Floating Jump Shot 1 |
| 103 Cy Benchman | — | — | — | — | — | 0 minutes: no row |

With a table of Pullup 0.52, Driving Layup 0.55, Jump Shot 0.03, Hook 0.45:

- Creator: (3 + 0.55 + 0.52 + 0.03) / 6 = **0.683**
- Finisher: (0 + 0.45) / 4 = **0.113** (the tip make and putback miss add nothing)
- Shooter: (1 + 2 × 0.03) / 5 = **0.212**
- Passer: 0.30 / 1 = **0.300** (type missing from the table, fallback 0.30)

The `jq` stages return exactly these counts (`tests/expected_stage2_fixture.jsonl`).

### 5.2 Golden values on real players (slate Dec 27, weights fit through Dec 15)

| Player | `scs20` | `um20` | `scm20` | Tier | Points mean | Rung | Region | P base | P twin |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|
| Shai Gilgeous-Alexander | 0.613 | 0.721 | 0.525 | high | 30.80 | 23+ | floor | 0.8168 | 0.8040 |
| Jalen Brunson | 0.530 | 0.630 | 0.454 | high | 26.55 | 10+ | floor | 0.9805 | 0.9794 |
| Jalen Brunson | | | | | | 35+ | ceiling | 0.1417 | 0.1699 |
| Karl-Anthony Towns | 0.207 | 0.198 | 0.277 | mid | 21.25 | 10+ | floor | 0.9443 | 0.9492 |
| Karl-Anthony Towns | | | | | | 35+ | ceiling | 0.0524 | 0.0394 |
| Jaxson Hayes | 0.040 | 0.000 | 0.165 | low | 10.15 | 23+ | ceiling | 0.0327 | 0.0215 |

P is P(points ≥ rung). Full-precision values for these four players on two slates are in `tests/expected_features.jsonl`.

### 5.3 The test file

`test_self_created_share.py`, 28 tests in four classes:

| Class | Tests | Covers |
|---|---:|---|
| `TestExtraction` | 10 | stages 1 and 2 against the `jq` output, the hand counts above, Pacific date roll-back, heave and free-throw handling, zero-minute players |
| `TestLeagueTable` | 3 | as-of semantics, the 30-make threshold, idle-day lookup, `jq`-style rounding |
| `TestFeaturesAndLadder` | 7 | features, tiers, nine rungs and miss tags for four players on two slates; monotone floors; no region near the mean |
| `TestShadowOutput` | 8 | eight feed rows (five statuses) against the real feed, shadow invariants, Kalshi keys, name rules, nine leg views, the *PROT rule note |

## 6. Shadow-output schema

### 6.1 Feed row: `cla235.nba08.v1`

One JSON line per player on the slate, written before tip. File: `CLA-235_scripts/shadow_nba08_<slate>.jsonl`. 38 keys.

| Group | Fields | Notes |
|---|---|---|
| Identity | `schema_version`, `feature_set`, `mode`, `generated_at_utc`, `sport`, `slate_date`, `espn_event_id`, `tip_utc` | `mode` is always `shadow` |
| Join keys | `kalshi_game_code`, `team`, `team_kalshi`, `opponent`, `home_away`, `athlete_id`, `player_name`, `player_norm`, `pred_key`, `kalshi_player_tokens`, `position` | see 6.3 |
| Production context | `injury_status`, `prod_projected_minutes`, `prod_points_mean` | copied from the forecast file |
| State | `status`, `ladder_fit_through`, `league_table_through`, `history{n_games, last_game_date, days_since_last_game, team_games_not_on_disk, team_missing_dates}` | |
| Features | `features{scs20, um20, scm20, scd20, sc36, sc3s20, tipsh20, a3sh20, scs_season, scs5, scs_drift5, fa20, fa5, n20, min20, min_l3, start5, pts_mean20, pts_sd20, fga20, fta20, tier}` | null unless status is `OK` or `STALE_HISTORY` |
| Ladder | `ladder_inputs{m20, sdp, min20, l3, str, scs}`, `points_rungs[]`, `base_floor_k90`, `base_ceiling_k90` | rungs 5 to 40 by 5 |
| Rung entry | `k`, `region`, `p_base_yes`, `p_base_no`, `p_twin_yes`, `twin_delta_pp`, `prod_p_yes` | `prod_p_yes` from the production pmf |
| Control | `flags[]`, `applies_to[]`, `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd`, `notes` | always `false`, `NONE`, 0, 0 |

`status` values: `OK`, `STALE_HISTORY` (a team game in the last seven days is not on disk), `NO_HISTORY`, `HISTORY_LT_8`, `LOW_MINUTES`, `LOW_ATTEMPTS`.

`flags` values: `SC_HISTORY_STALE`, `SC_MINUTES_BELOW_WINDOW` (production minutes 5 or more under the window mean), `SC_ROLE_DRIFT_UP`, `SC_ROLE_DRIFT_DOWN` (`scs_drift5` beyond ±0.05).

### 6.2 Leg view: `cla235.nba08.leg.v1`

`leg_view(row, leg, weights)` returns one record per candidate leg. Input leg: `venue` (kalshi or dabble), `market` (points or threes), `side` (yes, no, over, under, more, less), `k` or `line`, and optionally `ticker`, `bid`, `ask`, `model_p`.

| Field | Meaning |
|---|---|
| `slate_date`, `espn_event_id`, `athlete_id`, `player_name` | identifiers |
| `venue`, `ticker`, `market`, `side`, `rung`, `line` | the leg; Dabble line L becomes rung floor(L + 0.5), over = yes |
| `prot`, `prot_rule_ok` | `prot` true for a *PROT ticker; `prot_rule_ok` false for a Kalshi YES leg that is not *PROT |
| `bid`, `ask`, `model_p` | passed through |
| `status`, `tier`, `scs20`, `um20`, `scm20`, `sc36`, `sc3s20`, `scs_drift5`, `fa20`, `n20` | from the row |
| `region`, `validated_rung` | ladder region at this rung; `validated_rung` true only at multiples of 5 |
| `p_base_side`, `p_twin_side`, `twin_delta_pp` | reference probabilities for the leg's side (points only) |
| `audit_notes[]` | see below |
| `p_adjust`, `gate_effect`, `stake_change_usd` | always 0, `none`, 0 |
| `result`, `actual`, `minutes`, `t_scs`, `miss_tag` | null before the game; back-filled by the post-mortem |

`audit_notes` values:

| Note | Fires when | Evidence |
|---|---|---|
| `PROT_REQUIRED` | Kalshi YES player prop on a non-*PROT series | standing rule, restated |
| `NO_FEATURE` | the row has no features | — |
| `PLAYER_LISTED_OUT` | `injury_status` is Out | section 7.4 |
| `FEATURE_STALE` | the row carries `SC_HISTORY_STALE` | section 7.4 |
| `PTS_NO_35PLUS_HIGH_CREATION_WATCH` | points NO at 35+ on a high-tier player | CLA-145 audit watch item (BP-87 window) |
| `LOW_CREATION_30PLUS_YES` | points YES at 30+ on a low-tier player | 2 of 427 in walk-forward (section 8.4) |

Every note is information for the audit log. None blocks, resizes or reprices a leg.

### 6.3 How each consumer reads it

| Consumer | Join | Reads | Must not do |
|---|---|---|---|
| Kalshi parlay builder | `kalshi_game_code` + a ticker player token in `kalshi_player_tokens`; if no match, strip a trailing `PG`/`SG`/`SF`/`PF` and retry | `leg_view` per candidate leg; `base_ceiling_k90` to list other players' ceilings when a ceiling rung is at its exposure cap | change a probability; drop to a tighter rung; drop *PROT from a YES prop |
| Dabble 16-leg builder | `player_norm` + `slate_date` | `leg_view` with `line`; `tier` and notes go to the slip log | add or remove a leg (the slip stays at exactly 16) |
| Pre-bet audit | `athlete_id` + `espn_event_id` | `audit_notes`, `status`, `prot_rule_ok` | treat `p_base_side` as a tradable probability |
| Post-mortem | same | back-fills `result`, `actual`, `minutes`, `t_scs`, `miss_tag` | — |

Kalshi team codes differ from ESPN for six teams (`team_kalshi` handles WSH, UTAH, NO, NY, GS, SA). Multi-word surnames are emitted in both spellings (`TSILVA`, `TDASILVA`).

## 7. The Dec 27 feed as written

### 7.1 Contents

| Item | Count |
|---|---:|
| Rows (players), games | 424, 12 |
| Written | 14:30:49 UTC; first tip 20:30 UTC |
| Status `STALE_HISTORY` | 229 |
| Status `LOW_MINUTES` / `HISTORY_LT_8` / `NO_HISTORY` / `LOW_ATTEMPTS` | 84 / 69 / 32 / 10 |
| Status `OK` | 0 |
| Tier high / mid / low (229 rows with features) | 72 / 80 / 77 |
| Rows with a 90%+ base floor rung / ceiling rung | 104 / 225 |
| `SC_ROLE_DRIFT_UP` / `SC_ROLE_DRIFT_DOWN` | 23 / 20 |
| `SC_MINUTES_BELOW_WINDOW` | 2 |

### 7.2 Every row is stale today

All 24 teams on the slate have at least one game from the last seven days missing from the summary folder (6 teams one game, 16 teams two, 2 teams three). Days since a player's last game on disk range from 2 to 67. The feature is a 20-game share and moves slowly, so staleness matters less here than for a minutes feature, but the feed says so on every row.

### 7.3 How far the twin moves a probability

| Rung set on the feed | Rung entries | Mean absolute twin − base | Range |
|---|---:|---:|---|
| All rungs in a region | 1,063 | 0.82 points | −6.9 to +12.8 |
| Rungs the base rates 0.90+ | 704 | 0.42 points | −2.7 to +6.3 |

### 7.4 The ladder is blind to injuries

On 155 floor rungs the base ladder rated 0.90+:

| Production probability vs base | Rungs | Mean gap |
|---|---:|---:|
| Within 10 points | 127 | −0.2 points |
| 10+ points lower, player listed Out | 25 | −95.8 points |
| 10+ points lower, Day-To-Day or not listed | 3 | −14 points |

Example: Shai Gilgeous-Alexander is listed Out for Dec 27, and the history-only ladder still rates his 15+ floor above 0.90. This is why the leg view carries `PLAYER_LISTED_OUT` and why the production probability, not this ladder, must drive every decision.

## 8. Walk-forward replay of the prototype

Setup: 28 test dates in four chronological folds (Nov 11–17, Dec 1–7, Dec 8–15, Dec 16–25); weights for each fold fit on earlier folds only. 2,507 player-games. The replay scores every integer rung from 3 to 45 (61,831 rung rows). Rungs at multiples of 5 are the ones the weights were fit on; the others are new here and are what Dabble lines land on.

"Hit" below is the leg's side winning: points ≥ k for floors, points < k for ceilings. ± is one standard error clustered by date.

### 8.1 Calibration and Brier score on 90%+ legs

| Region | Rungs | Rows | Players | Hit | Rated, base | Hit − rated | Brier, base | Brier, twin | Twin − base |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Floor | multiples of 5 | 1,770 | 130 | 0.9644 | 0.9586 | +0.6 ± 0.5 pts | 0.03387 | 0.03387 | 0.00000 ± 0.00001 |
| Floor | other integers | 7,441 | 192 | 0.9613 | 0.9586 | +0.3 ± 0.4 pts | 0.03648 | 0.03648 | 0.00000 ± 0.00001 |
| Ceiling | multiples of 5 | 6,692 | 279 | 0.9710 | 0.9691 | +0.2 ± 0.3 pts | 0.02739 | 0.02744 | +0.00005 ± 0.00006 |
| Ceiling | other integers | 25,970 | 279 | 0.9709 | 0.9683 | +0.3 ± 0.2 pts | 0.02762 | 0.02760 | −0.00003 ± 0.00006 |

Reading: the base ladder is calibrated at rungs it never saw. The twin adds nothing measurable. This repeats the CLA-145 result on about five times as many rung rows.

By probability bucket (base ladder):

| Region | Rungs | 0.90–0.93: n, hit, rated | 0.93–0.96: n, hit, rated | 0.96+: n, hit, rated |
|---|---|---|---|---|
| Floor | multiples of 5 | 360, 0.931, 0.916 | 469, 0.947, 0.945 | 941, 0.986, 0.982 |
| Floor | other | 1,612, 0.919, 0.915 | 1,903, 0.951, 0.946 | 3,926, 0.984, 0.983 |
| Ceiling | multiples of 5 | 780, 0.913, 0.915 | 1,272, 0.949, 0.946 | 4,640, 0.987, 0.984 |
| Ceiling | other | 3,327, 0.920, 0.916 | 4,850, 0.952, 0.946 | 17,793, 0.986, 0.984 |

By fold (all rungs, 90%+):

| Fold (test dates) | Floor: n, hit, rated | Floor Brier base / twin | Ceiling: n, hit, rated | Ceiling Brier base / twin |
|---|---|---|---|---|
| 1 (Nov 11–17) | 2,291, 0.956, 0.964 | 0.04171 / 0.04172 | 8,042, 0.962, 0.970 | 0.03561 / 0.03561 |
| 2 (Dec 1–7) | 1,829, 0.966, 0.956 | 0.03207 / 0.03207 | 6,483, 0.970, 0.966 | 0.02782 / 0.02794 |
| 3 (Dec 8–15) | 2,284, 0.955, 0.957 | 0.04231 / 0.04229 | 7,950, 0.970, 0.969 | 0.02856 / 0.02844 |
| 4 (Dec 16–25) | 2,807, 0.970, 0.957 | 0.02869 / 0.02869 | 10,187, 0.979, 0.969 | 0.02031 / 0.02028 |

These rows stack several rungs per player-game, so they overstate the independent sample. Section 8.2 removes the stacking.

### 8.2 One rung per player-game, at Kalshi rungs

Tightest rung the base rates 0.90+ (highest floor, lowest ceiling), multiples of 5 only:

| Side | Player-games | Players | Hit | Rated, base | Rated, twin | Hit − rated (date / player clusters) | Brier base / twin |
|---|---:|---:|---:|---:|---:|---|---|
| Floor | 1,152 | 130 | 0.9505 | 0.9426 | 0.9426 | +0.8 ± 0.7 / ± 0.6 pts | 0.0468 / 0.0468 |
| Ceiling | 2,499 | 279 | 0.9408 | 0.9406 | 0.9409 | +0.0 ± 0.4 / ± 0.5 pts | 0.0552 / 0.0553 |

### 8.3 By creation tier, one rung per player-game

| Side | Tier | Player-games | Players | Hit | Rated, base | Rated, twin | Hit − base (date clusters) |
|---|---|---:|---:|---:|---:|---:|---:|
| Floor | high | 576 | 72 | 0.946 | 0.944 | 0.942 | +0.2 ± 0.8 pts |
| Floor | mid | 407 | 52 | 0.956 | 0.944 | 0.945 | +1.2 ± 0.9 pts |
| Floor | low | 169 | 24 | 0.953 | 0.934 | 0.937 | +1.9 ± 1.6 pts |
| Ceiling | high | 795 | 92 | 0.936 | 0.938 | 0.925 | −0.2 ± 0.8 pts |
| Ceiling | mid | 852 | 117 | 0.934 | 0.940 | 0.942 | −0.6 ± 1.0 pts |
| Ceiling | low | 852 | 113 | 0.952 | 0.944 | 0.954 | +0.8 ± 0.7 pts |

No tier differs from its rating by two standard errors. On high-tier ceilings the twin lowers the NO probability by 1.3 points and the players hit the base rating anyway, so the twin is slightly worse there (Brier 0.0599 base, 0.0602 twin).

### 8.4 Right-tail breakouts

Rows in the ceiling region at each rung; "yes" is the breakout happening.

| Rung | High tier: yes / n, base, twin | Mid tier: yes / n, base, twin | Low tier: yes / n, base, twin |
|---|---|---|---|
| 30+ | 37 / 574 (6.4%), 5.8%, 6.6% | 27 / 573 (4.7%), 4.2%, 3.7% | 2 / 427 (0.5%), 1.6%, 1.2% |
| 35+ | 32 / 584 (5.5%), 5.0%, 5.6% | 5 / 432 (1.2%), 2.6%, 2.2% | 0 / 179, 0.9%, 0.7% |
| 40+ | 10 / 491 (2.0%), 2.9%, 3.3% | 3 / 304 (1.0%), 1.8%, 1.4% | 0 / 57, 0.6%, 0.4% |
| 45+ | 4 / 385 (1.0%), 1.5%, 1.7% | 1 / 141 (0.7%), 1.4%, 1.1% | 0 / 12 |

Breakouts come from high-creation players, and the points mean already places them there. Low-creation players reached 30 twice in 427 chances, which is the basis for the `LOW_CREATION_30PLUS_YES` audit note. CLA-145 found the matching NO legs priced near 99 cents, so the note guards against a mistake and is not an edge.

## 9. New field tested here: role drift

`scs_drift5` = last-5 share minus 20-game share. Distribution over 2,138 player-games: 10th percentile −0.045, median +0.004, 90th percentile +0.058. The ±0.05 cut flags about one player in ten on each side.

### 9.1 It looked like a finding

90%+ floors, stacked rungs:

| Drift group | Rungs | Rows | Hit | Rated | Hit − rated |
|---|---|---:|---:|---:|---:|
| Up (≥ +0.05) | other integers | 989 | 0.973 | 0.958 | +1.5 ± 0.5 pts (z = 3.1) |
| Up (≥ +0.05) | multiples of 5 | 244 | 0.980 | 0.957 | +2.3 ± 0.8 pts (z = 2.8) |
| Flat | multiples of 5 | 1,388 | 0.961 | 0.959 | +0.2 ± 0.6 pts |
| Down (≤ −0.05) | multiples of 5 | 136 | 0.971 | 0.957 | +1.4 ± 1.2 pts |

### 9.2 It does not survive

| Check | Result |
|---|---|
| One rung per player-game, any integer rung | Up: 221 player-games, 81 players, hit 0.923 vs rated 0.914: **+0.9 ± 1.5 pts** |
| One rung per player-game, multiples of 5 | Up: 164 player-games, 57 players, 0.970 vs 0.942: +2.8 ± 1.2 pts (z = 2.2) |
| By fold (any rung), up minus the rest, in hit − rated | +2.8, −5.5, +3.0, +0.1 points |
| Regression of (hit − rated) on drift per 0.05, with points form, attempt trend and minutes trend | any rung: 0.007 ± 0.007 (date) / ± 0.008 (player); multiples of 5: 0.006 ± 0.006 / ± 0.007 |
| Real Kalshi points YES legs, ask 0.90+, width under 5 cents (Dec 3–25) | Up: 26 legs, 16 players, hit 0.923 vs ask 0.913: +1.0 ± 4.6 pts. Flat: 92 legs, −2.6 ± 2.6. Down: 12 legs, −16.8 ± 13.2 |
| Dec 26 points YES legs | Up: 8 of 10 (ask 0.862). Flat: 21 of 25 (ask 0.884) |

Across all 24 real-leg cells (four markets, two sides, three drift groups), two cells with 40 or more legs reach |z| ≥ 2 (points NO, down group, +4.8 ± 2.1 on 42 legs; threes NO, up group, +3.6 ± 1.5 on 96 legs). About one is expected by chance. A third cell has six legs, all hits, and is not counted.

Verdict: the stacked-rung z of 3.1 was the same player-games counted several times. `scs_drift5` stays in the feed as a logged field. The two drift flags carry no action.

## 10. Forward day: Dec 26 real Kalshi legs

1,443 graded ticket-legs on 38 tickets reduce to 118 unique points and threes legs. 108 have an ask; 115 join to eligible features; 105 have both, across 58 players. Features came from games through Dec 25 and weights through Dec 15, so nothing saw Dec 26. Each player's newest game on disk was Dec 19 to 21, so the features were 5 to 7 days old.

The ledger rows have no placement time, so legs placed after tip cannot be separated.

### 10.1 All legs with an ask

| Market | Side | Series | Legs | Mean ask | Hit | Brier of ask | Brier of production calibrated p |
|---|---|---|---:|---:|---:|---:|---:|
| Points | YES | *PROT | 42 | 0.882 | 0.857 | 0.1147 | — |
| Points | NO | standard | 31 | 0.841 | 0.871 | 0.1082 | 0.1080 |
| Threes | YES | *PROT | 21 | 0.914 | 0.810 | 0.1443 | — |
| Threes | YES | standard | 14 | 0.832 | 0.714 | 0.2075 | 0.2140 |

At an ask of 0.90 or more: 44 legs, 41 hits (0.932) against a mean ask of 0.933.

Audit observation: 14 unique threes YES legs sit on the standard (non-*PROT) series in graded combo rows. The fields read here do not say whether those tickets were placed. The standing rule is *PROT on every YES player prop, so the audit should confirm these were tracker-only rows.

### 10.2 By creation tier

| Tier | Legs | Hits | Hit rate | Mean ask | Brier of ask |
|---|---:|---:|---:|---:|---:|
| High | 45 | 36 | 0.800 | 0.861 | 0.1593 |
| Mid | 42 | 36 | 0.857 | 0.883 | 0.1116 |
| Low | 18 | 15 | 0.833 | 0.861 | 0.1221 |

High-tier legs ran 6 points under the ask, about 1.2 binomial standard errors on 45 legs. At an ask of 0.90+ on points legs: high 12 of 13, mid 12 of 13, low 1 of 1. No tier signal.

### 10.3 Ladder against the ask

60 points legs fall in a ladder region:

| Probability source | Mean | Brier |
|---|---:|---:|
| Kalshi ask | 0.871 | **0.1103** |
| Base ladder | 0.850 | 0.1208 |
| Twin ladder | 0.847 | 0.1192 |
| Outcome | 0.867 hit | |

On the 26 NO legs the production calibrated p scored 0.0987, the ask 0.1006, the base ladder 0.1084 and the twin 0.1095. One date, no interval; the direction matches every earlier brief: the price beats the box model.

### 10.4 Protected floors on the day

40 *PROT points YES legs with features: 34 hits (0.850) against a mean ask of 0.883. Only two were priced at 0.96 or more (both hit). The 38 below 0.96 hit 32 times (0.842) against 0.879. Small, but the same direction as the standing finding that *PROT YES legs need an ask of 0.96 or more.

Two 40+ points NO legs on high-tier players were graded (one hit at 31 points, one miss at 41). Neither had a recorded ask.

## 11. Dabble points legs

| Item | Value |
|---|---|
| Graded NBA points legs, Oct 21 to Dec 25 | 39 |
| With eligible features | 25, on 7 dates |
| Line position (z) | −0.74 to +0.74, median −0.05 |
| Legs in a ladder region | 3 (two with out-of-sample weights, both hit) |
| Hits by tier | high 3 of 8, mid 7 of 9, low 2 of 8 |
| Slip's own model p on 24 legs | mean 0.605 against a 0.458 hit rate (Brier 0.275) |

Dabble main lines sit at the player's mean, where the ladder has no region and creation tier has no measured effect. The feed gives the 16-leg builder a tier label and audit notes and no ranking. The model-p gap on these 24 legs is a known Dabble calibration problem, not something this feature addresses.

## 12. Post-mortem value

Tightest 90%+ Kalshi-rung floor per player-game, walk-forward: 1,152 player-games, 57 misses.

| Tag | Misses | Share | High tier | Mid tier | Low tier |
|---|---:|---:|---:|---:|---:|
| minutes | 21 | 37% | 14 | 6 | 1 |
| efficiency | 18 | 32% | 9 | 5 | 4 |
| volume | 16 | 28% | 7 | 6 | 3 |
| role | 2 | 4% | 1 | 1 | 0 |

A change in shot-creation role explains 2 of 57 floor misses. Lost minutes explain the most, and most of all for high-creation players (14 of 31). The `miss_tag` field is cheap and worth logging; the `role` tag will rarely fire.

## 13. What this means for each priority

| Priority | Finding from the prototype |
|---|---|
| Protected star floors | No change to any probability. Floors are calibrated without the twin; tiers do not separate. Star-floor misses are minutes, not role. Keep *PROT on every YES prop; the leg view restates it |
| Right-tail breakouts | High-creation players supply the breakouts and the points mean already prices that. `LOW_CREATION_30PLUS_YES` is an audit note only |
| Tail-total and spread boosters | Not built. CLA-145 showed the team-level contrast fails across the 30 teams, so the feed has no game-level field |
| Dabble 16-leg accuracy | Main lines sit where the ladder has no region. No selection rule; the slip stays at 16 legs |
| Combo multiplier efficiency | The twin moves 90%+ rungs by 0.4 points on average, with no Brier gain. No multiplier input changes |
| Pre-bet audit | Three notes worth having: `PLAYER_LISTED_OUT`, `FEATURE_STALE`, `PROT_REQUIRED`. One watch item: points NO at 35+ on creators |
| Post-mortem audit | `miss_tag` and realised share are logged per leg |
| Ceiling rung at its exposure cap | Switch player. `base_ceiling_k90` lists each player's lowest 90%+ ceiling rung to find one; creators need not be avoided as replacements (high-tier ceilings hit 0.936 against 0.938 rated) |

## 14. Promotion criteria

Stage 0, required before anything else:

1. `python3 -m unittest test_self_created_share -v` passes all 28 tests.
2. The Python feed for Dec 27 equals `shadow_nba08_2026-12-27.jsonl` apart from `generated_at_utc`.
3. The summary folder is current: status `OK` on 90% or more of eligible rows for 25 consecutive slates.
4. Every row is written before its tip.

Stage 1, statistical gates (unchanged from CLA-145 section 11.3), on shadow rows collected after Dec 27, quote width under 5 cents, ask 0.90+:

1. 400 or more flagged legs over 30 slate dates and 60 players in the cell being promoted.
2. Flagged minus unflagged gap in (hit − ask) of 3 points or more, z ≥ 2.5 with date clusters and with player clusters.
3. The gap survives a regression with prior points mean, ask and rung (player-clustered z ≥ 2).
4. Same sign and at least half the size in the later half of dates.
5. Walk-forward Brier gain of 0.0005 or more on 90%+ legs, clustered z ≥ 2.
6. Legs the feature removes from the 90%+ set hit less often than legs it adds.
7. The miss-side term is significant next to the free proxy. If only the free proxy passes, promote the free proxy and close NBA-08.

Added by this brief:

8. Every contrast is scored on **one rung per player-game**. A stacked-rung result does not count.
9. Any role-drift rule must also clear the form-controlled regression of section 9.2 at z ≥ 2 with player clusters.

Kill rule: if gates 2 and 3 fail at 400 flagged legs, stop writing the feed.

Stakes: $0 change at every stage defined here. If a cell ever passes, the first live step is a veto only (a leg removed, never a stake raised), reviewed after 100 vetoed legs.

Standing today:

| Gate | Status |
|---|---|
| Stage 0.1, 0.2 | Not run (Python refused) |
| Stage 0.3 | Fails: 0 of 229 eligible rows are `OK` on Dec 27 |
| Stage 0.4 | Passes for Dec 27 (written six hours before the first tip) |
| Gate 1 | Fails (26 flagged real points YES legs in the drift-up cell, against 400 needed) |
| Gates 2, 3 | Fail (+1.0 ± 4.6 points; regression z about 1) |
| Gate 5 | Fails (Brier change at most 0.00005 either way, against 0.0005 needed) |
| Gates 4, 6, 7 | Fail, carried from CLA-145 |

## 15. Caveats

- The Python port and its tests have not run. Treat them as a careful draft until they do.
- One partial season, 28 test dates, one forward date. Walk-forward rows at different rungs share player-games; only the one-rung tables are close to independent, and players still repeat across dates.
- The reference ladder is a compact stand-in for the production model. On real legs it loses to the ask and to the production calibrated p.
- The twin is not the charted statistic. ESPN credits an assist on about half of made pull-up shots, so "unassisted" follows the scorer's convention.
- Tier cuts (0.19, 0.34) and scaling constants were set on the full CLA-145 feature sample.
- All Dec 27 rows are stale by 2 to 67 days because recent summaries are missing from disk.
- Dec 26 ledger rows carry no placement time and 10 of 118 legs have no ask.
- The feed's month table and name rules were checked against Dec 27 only. Position-suffixed Kalshi tokens need the retry described in 6.3.

## 16. Files

`research/claude_architect/reports/CLA-235_scripts/`

| File | Content |
|---|---|
| `README.md` | what ran, stage commands, parity checks, traps |
| `stage1_shots_box.jq` … `stage8_leg_view.jq`, `defs_features.jq`, `defs_ladder.jq`, `defs_names.jq` | the programs as run |
| `score_wf.jq`, `score_drift.jq`, `score_forward_and_real_legs.jq`, `score_small_passes.md` | scoring programs as run |
| `self_created_share.py`, `test_self_created_share.py` | Python port and 28 tests, not executed |
| `games235.jsonl`, `pg235.jsonl`, `u235.json`, `feat235.jsonl` | stage outputs |
| `ladder_weights.json` | CLA-145 fold weights and the final fold |
| `wf235.jsonl`, `wf235_scores.json`, `tier_one_row.json` | walk-forward replay and its tables |
| `drift_checks.json`, `drift_real_legs.json` | role-drift tests |
| `fwd_dec26_raw.jsonl`, `fwd_dec26.jsonl` | Dec 26 forward day |
| `dabble_points_check.json` | Dabble points legs |
| `shadow_nba08_2026-12-27.jsonl` | the feed, 424 rows |
| `tests/` | fixtures and golden values (see README) |

Related: `cla-145_walk_forward_validation_exact_self_created_share_of_all_shot.md` (the validation this prototype implements) and `research/discovery/niche_micro_stats_catalog.md` rows NBA-07 and NBA-08.
