# CLA-218 — Implementation Prototype: Directional Overthrows vs Underthrows (catalog item NFL-02)

Chief Quant & Pre-Live Auditor (Claude). Written December 27, 2026 (PT). Research, spec and prototype only: no production code, database, order, RFQ, daemon or git state was touched.

This is the second session on this brief. The first (03:10–03:25 PT) wrote a full draft and prototype, then ended on a provider lockout. This session (from 06:58 PT) re-ran everything, corrected what did not reproduce, and added the pieces the draft listed as untested. Section 0 says exactly what changed.

## Executive summary

1. **A working, tested prototype exists; it has nothing real to measure.** No file on disk records whether a pass missed long or short. Four seasons of play-by-play (70,760 aimed passes) hold 11 plays whose text says "overthrown" or "underthrown", none after 2024.
2. **So the prototype does two things.** It ingests a charted label file the day one exists (contract in §6), and until then it computes a play-level stand-in, the "touch twin": incompletions nobody touched versus incompletions a defender reached plus interceptions, by air-yard bucket.
3. **The twin does not improve any 90% player leg.** Walk-forward on 37,970 rung legs (2024–2026, 22 classes, 60 season-weeks): control Brier 0.07915; the four twin features give 0.07915 to 0.07921. Legs predicted at 90%+: control 27,150 legs, predicted 94.96%, hit 95.09%; with the deep-ball twin 27,437 legs, 94.97%, 95.08%.
4. **New: it does not improve tail-total or alt-spread legs either.** 9,392 game legs from 587 games (rungs 10 to 21 points from the close): control Brier 0.10441, changes +0.00001 to +0.00013. Of 64 class tests none is significantly better and one is significantly worse.
5. **New: the null is not caused by guessing the starter.** Re-run with the quarterback who actually started, the pooled changes are 0.00000 to +0.00007.
6. **New: the shadow file now follows the listed starter (schema v2).** Under the first draft's previous-game rule, 5 of today's 20 rows described a quarterback who is not listed to start. Today's file: 20 rows, 16 with a twin, 4 `NO_HISTORY`, 6 informational flags.
7. **New: the three consumers have tested reader functions.** On 266 real placed Kalshi NFL tickers the lookup resolved 229 player legs to the right team (0 mismatches) and 37 game legs to both teams.
8. **Real money gives no test yet.** Placed pre-game passing-game legs: 138, from 4 games; only 5 carry a flag, all from one game.
9. **Decision: keep it in shadow, $0 stake impact, no gate, veto or probability change.** Every row carries `promoted=false`, `action=NONE`, `leg_adjust_pp=0.0`, `max_stake_change_usd=0.0`, and the validator rejects anything else. I agree with CLA-128 that the scraper should not be built this season.
10. **Dabble:** the 16-leg builder rejects NFL legs today (`DABBLE_SPORTS = ('nba', 'nhl')`), so its hook is dormant by design.

Files are in `research/claude_architect/reports/CLA-218_scripts/` (module, 50 unit tests, two check scripts, features, shadow rows, results, README).

---

## 0. What this session verified, corrected and added

**Verified by re-running**

| Item | Result |
|---|---|
| Unit tests from the first draft | 43 of 43 pass |
| `build`, `shadow`, `backtest` through the plain shell command | All three outputs byte-identical to the stored files (`cmp`). The draft had only run them through `python3 -c`. |
| Same again after this session's module edits | Features and walk-forward results still byte-identical |
| Multiplicity ledger (§5.4), flag test (§5.5), text cross-tab, Richardson example, coverage table (§2.7), fold values, starter match rates | All reproduce exactly from `cla218_checks.py` and `cla218_coverage.py` |
| Consumer line references (§4.1) | Unchanged at 07:10 PT |

**Corrected**

| Item | First draft | Now |
|---|---|---|
| Reliability row 85–90% with `dir_deep` (§5.4) | 4,421 / 87.68% / 87.85% | 4,460 / 87.70% / 87.85% |
| Reliability row 90–93% with `dir_deep` | 8,118 / 91.61% / 92.05% | 8,079 / 91.62% / 92.08% (the draft's rows summed to 39 more legs than its own 90%+ count) |
| PFF fidelity (§5.6) | r 0.47 / 0.61 / 0.91; 2,312 untouched; 547 hit incompletions; attempt ratio 1.003 | r 0.46 / 0.62 / 0.92; 2,296; 543; ratio 0.994. The draft's join program was not saved; mine is. Conclusions unchanged. |
| SD of `dir_all` (§2.7) | 0.184 | 0.183 |
| Shadow rows for 5 teams | Described the previous game's primary passer | Describe the listed starter (§4) |
| Docstring pointer to the label contract | "section 5.1" | "section 6" |

**Added**

- Schema v2 with the listed starter, and reader functions for the three consumers, with 7 new unit tests (50 pass in total).
- A real-ticker test of the reader on 266 placed legs (§4.2).
- Tail-total and alt-spread walk-forward (§5.9), known-starter sensitivity (§5.10), post-mortem tag of placed legs (§5.11).
- Two check scripts so that every number in this report can be regenerated.

**Could not do:** remove three `verify_*` scratch files and a `__pycache__` folder from the scripts folder (`rm` was refused). They are described in the README.

---

## 1. What is on disk (verified)

| Source | Finding |
|---|---|
| `research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2025.csv.gz` and `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` | Readable with pandas. Useful here: `air_yards` (present on all but 1 aimed pass), `complete_pass`, `incomplete_pass`, `interception`, `qb_hit`, `pass_defense_1_player_id`, `desc`. Absent: `was_pressure`, `time_to_throw`, any miss-direction field. |
| Play text (`desc`) | "overthrown" on 9 plays (1 in 2023, 8 in 2024), "underthrown" on 2 (2024), "thrown away" on 86 (54 in 2023, 32 in 2024). Nothing in 2025 or 2026. |
| `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` | One snapshot. Has `accuracy_percent`, `thrown_aways`, `drops`, `bats`, `hit_as_threw`; no direction split. Used in §5.6 only as a same-season fidelity check. |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Schedule, closing spread and total, final scores, ESPN event id, and `home_qb_id` / `away_qb_id`. The quarterback columns are filled for unplayed week-16 and week-17 games (56 of 88 unplayed team-games; week 18 blank), so the file carries a listed starter before kickoff. |
| `research/claude_architect/reports/CLA-128_scripts/legs_all.jsonl` | Rung-leg panel from the earlier walk-forward (floors, second floors, NO ceilings, interception and 20+/40+ rungs for QBs, WRs and TEs). 51,489 legs from 2023 on. |
| `research/claude_architect/reports/CLA-217_scripts/shadow_rows_placed_nfl.jsonl` | 266 unique placed Kalshi NFL legs (November 30 to December 25) with ask, result and an in-game label. Used in §4.2 and §5.11. |
| FTN charting, PFR advanced, NGS | Not in the repository. Not read. |

The catalog label for NFL-02, **NEEDS SCRAPER** (`research/discovery/niche_micro_stats_catalog.md:40`), is confirmed.

---

## 2. Feature definitions

All constants are at the top of `overthrow_underthrow.py`.

### 2.1 Plays counted

An **aimed pass** is a row with `play_type == "pass"`, `sack == 0`, `qb_spike == 0`, `two_point_attempt == 0`, a passer and a possession team, and one of complete / incomplete / interception set. Penalty no-plays drop out through `play_type`. When the same `(game_id, play_id)` appears in two files the later file wins, so the freshest file is listed last.

### 2.2 Air-yard buckets

| Bucket | `air_yards` | Used for direction |
|---|---|---|
| `behind` | below 0 | No (screens) |
| `short` | 0 to 9 | Yes |
| `inter` | 10 to 19 | Yes |
| `deep` | 20 and over | Yes |

### 2.3 Three information tiers

| Tier | Source | What is published |
|---|---|---|
| `charted` | Label file (§6): each aimed pass marked `over`, `under`, `wide`, `accurate`, `throwaway`, `batted`, `drop` or `unknown` | `over_rate_b`, `under_rate_b`, `over_minus_under_b` per bucket and `over_minus_under_all`. Requires at least 60 labelled aimed passes in the window. |
| `text` | Play description says "overthrown" / "underthrown" | Counts only (`text_over_n`, `text_under_n`, `text_throwaway_n`). Never a rate. |
| `twin_only` | Nothing but play-by-play | The touch twin below. Charted fields are null. |

### 2.4 The touch twin (stand-in, not a measured direction)

Each aimed pass gets one class from fields that exist in every season:

| Class | Rule | Reads as |
|---|---|---|
| `comp` | completed | |
| `int` | intercepted | ball reached a defender |
| `inc_reach` | incomplete and a defender is credited with a pass defensed | ball arrived within reach of the catch point |
| `inc_hit` | incomplete, `qb_hit == 1`, no pass defensed | arm disrupted; direction uninformative |
| `inc_untouched` | incomplete, no pass defensed, not hit | nobody got a hand on it: long, wide, thrown away or dropped |

For bucket `b` over the quarterback's window, with `A_b` aimed passes, `U_b` untouched incompletions, `R_b` reached incompletions plus interceptions, league rates `μU_b`, `μR_b` from all games strictly before the current week, and prior strength `k_b` (short 100, inter 60, deep 40 attempts):

```
ou_b  = (U_b + k_b·μU_b) / (A_b + k_b)        untouched-miss rate, shrunk
ur_b  = (R_b + k_b·μR_b) / (A_b + k_b)        reached-or-intercepted rate, shrunk
dir_b = ln(ou_b / μU_b) − ln(ur_b / μR_b)     > 0: misses lean untouched (long/wide-like)
                                              < 0: misses lean reached/intercepted (short-like)
dir_all = Σ_b w_b·dir_b / Σ_b w_b             w_b = as-of league share of aimed passes in bucket b
hit_share     = qb_hit attempts / attempts
hit_miss_rate = (non-completions on qb_hit attempts + 30·μ) / (qb_hit attempts + 30)
```

Pressure uses `qb_hit` because `was_pressure` is not in these files; the catalog's "by pressure" split is only partly met.

### 2.5 Charted features (active only with a label file)

With `L_b` labelled aimed passes in the bucket (labels `throwaway`, `batted`, `unknown` excluded from the denominator), `O_b` labelled `over`, `N_b` labelled `under`, and league label rates `μO_b`, `μN_b` from at least 200 earlier labelled passes in that bucket:

```
over_rate_b  = (O_b + k_b·μO_b) / (L_b + k_b)
under_rate_b = (N_b + k_b·μN_b) / (L_b + k_b)
over_minus_under_b   = over_rate_b − under_rate_b
over_minus_under_all = Σ_b w_b·over_minus_under_b / Σ_b w_b
```

### 2.6 Timing rules (no look-ahead)

- **Whose window, in the backtest:** the team's expected starter is the primary passer (most aimed passes) of the team's previous game. He was the actual primary passer in 1,850 of 2,134 team-games (86.7%; 1,519 of 1,707, 89.0%, where features exist).
- **Whose window, in the shadow file:** the starter listed in the schedule file for a game that has not kicked off; the previous-game rule only when nothing is listed. The row records which was used (`starter_source`).
- **Window:** his last 10 games with at least 10 aimed passes, strictly before the game's week, current or previous season. Under 150 window attempts every feature is null and the row is `NO_HISTORY`.
- **League priors:** cumulative over weeks strictly before the game's week; games in the same week never feed the prior.
- **Flag cuts:** 10th and 90th percentile of `dir_deep` over team-games strictly before the week, and only once 200 such rows exist (first flag: week 15 of 2023).
- Unit tests `test_no_lookahead_changing_the_future_changes_nothing`, `test_same_week_games_do_not_feed_the_league_prior` and `test_tag_legs_uses_prior_cuts_and_marks_missing_twins` prove these by altering later games and checking that earlier values do not move.

### 2.7 Coverage on real data

| Item | Value |
|---|---|
| Aimed passes | 70,760 (2023: 19,185; 2024: 18,505; 2025: 18,287; 2026 to part of week 16: 14,783) |
| Buckets | short 34,756; inter 14,841; behind 12,878; deep 8,284; missing 1 |
| Classes | comp 45,799; inc_untouched 13,024; inc_reach 7,467; inc_hit 2,878; int 1,592 |
| Team-games | 2,166; twin available for 1,707 (78.8%); no window 459 (2023: 248 of 570; 2024: 69; 2025: 73; 2026: 69 of 456, 15.1%) |
| Window size where available | mean 303 aimed passes, 36 deep (range 9 to 74) |
| `ou_deep` / `ur_deep` | mean 0.357 (SD 0.044) / mean 0.216 (SD 0.038); correlation −0.42 |
| `dir_deep` / `dir_all` | SD 0.251 / 0.183; correlation 0.38 |

Class mix by bucket (% of aimed passes):

| Bucket | comp | inc_untouched | inc_reach | inc_hit | int |
|---|---:|---:|---:|---:|---:|
| behind | 77.4 | 10.3 | 7.9 | 3.6 | 0.7 |
| short | 71.3 | 15.1 | 8.8 | 3.4 | 1.4 |
| inter | 54.4 | 23.7 | 13.6 | 4.7 | 3.6 |
| deep | 35.8 | 35.4 | 16.5 | 6.5 | 5.7 |

---

## 3. The prototype

`research/claude_architect/reports/CLA-218_scripts/overthrow_underthrow.py` (pandas and numpy only; no database, network or trading call).

| Function | Purpose |
|---|---|
| `depth_bucket`, `text_label`, `touch_class` | Play-level primitives (§2.2–2.4) |
| `load_pbp`, `build_play_table` | Read play-by-play, filter to aimed passes, attach bucket, class, text and charted label |
| `load_direction_labels` | Validate and load the charted label file (§6) |
| `qb_game_counts`, `team_games`, `league_priors_asof` | Passer-game counts, expected starter, as-of league rates |
| `window_features`, `asof_features` | The features of §2.4–2.5 for one quarterback / every team-game |
| `make_shadow_row`, `validate_shadow_row`, `expanding_flag_cuts`, `upcoming_shadow` | Shadow output (§4) |
| `load_shadow`, `index_shadow`, `row_is_pregame` | **New.** Read and validate a shadow file; index it by Kalshi game code, ESPN event id and `(game_id, team)`; check a row is still pre-game |
| `kalshi_leg_context`, `dabble_leg_context` | **New.** One call per leg for the parlay builder and audit (Kalshi ticker) or the Dabble builder (event id + team) |
| `tag_legs` | **New.** Post-mortem: attach the as-of twin and flag to graded legs |
| `walk_forward`, `summarize`, `block_persistence`, `load_cla128_legs` | Evaluation (§5) |
| `main` | CLI: `build`, `shadow`, `backtest` (all accept `--labels`) |

**Unit tests** (`test_overthrow_underthrow.py`, synthetic fixtures only, **50 passed**):

| Theme | Example assertions |
|---|---|
| Primitives | bucket edges at 0, 10, 20 and NaN; "Pass was overthrown" → `over`; pass defensed beats `qb_hit` |
| Twin behaviour | a quarterback built to miss untouched gets `dir_deep > 0.5`; one built to be reached gets `< −0.5` |
| No look-ahead | rewriting weeks 8+ leaves every week ≤ 8 feature identical; week 9 does change |
| Thin history | 80 window attempts → all null, tier `none`; 160 → populated |
| Starter change | previous-game rule: a new starter's first game uses the old starter; his second game has a 40-attempt window and null features |
| Listed starter (new) | a different listed quarterback replaces the previous passer and brings his own profile; a listed quarterback with no passes gives `NO_HISTORY` with no flags; nothing listed falls back to the previous-game rule |
| Play filter | sacks, spikes, two-point tries and no-plays are dropped by `load_pbp` |
| Label contract | unknown label value, missing column and duplicate play each raise; 30 labels keep tier `twin_only`; full labels flip the tier and sign `over_minus_under_deep` correctly |
| Shadow rows | exact key set; JSON-safe (no NaN); `promoted=true`, `action=VETO`, non-zero `leg_adjust_pp` or `max_stake_change_usd`, `status=BLOCK`, `sport=SOCCER`, a v1 schema string, an unknown `starter_source` and an extra key each raise |
| Readers (new) | a *PROT passing ticker returns its team's row with `is_prot=true`; a spread ticker returns both teams; a rushing ticker is returned with `applies=false`; an NBA ticker returns nothing; one tampered row rejects the whole file; `LAR` and `JAC` map to `LA` and `JAX`; a row stops being pre-game at kickoff |
| Post-mortem tag (new) | flags use cuts from earlier weeks only; adding 200 extreme later games changes no flag |
| Kickoff guard | 13:00 ET → 18:00 UTC; a game that has kicked off is skipped |
| Harness | a planted 6-point effect is found in 3 of 3 folds; a null stays null; a relationship that exists only in the test season does not leak into its predictions |

**How it was run.** Python worked in this session. The three CLI commands ran in the plain shell form and the test file ran through pytest; exact commands are in the scripts README.

---

## 4. Shadow-output schema (`cla218.nfl02.v2`)

One JSON object per line, one row per team per scheduled game. Fields marked * are new in v2.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla218.nfl02.v2` |
| `generated_at_utc` | string | When the file was built |
| `sport` | string | Always `NFL` |
| `game_id`, `season`, `week` | string, int, int | nflverse game id |
| `team`, `opponent`, `away_team`, `home_team` | string | nflverse team codes |
| `espn_event_id` | string or null | ESPN event id (the Dabble builder's `event_id`) |
| `kalshi_teams` | string or null | Away + home in Kalshi codes (`JAX`→`JAC`, `LA`→`LAR`), the string the audit parses from a leg's game code |
| `gameday`, `gametime_et`, `kickoff_utc` | string or null | Schedule; rows are not written for games already kicked off |
| `expected_qb_id`, `expected_qb_name` | string or null | The quarterback the features describe |
| `starter_source` * | string | `listed` (schedule file names him), `prev_game` (previous primary passer), `none` |
| `prev_game_qb_id` * | string or null | The team's previous primary passer |
| `starter_changed` * | bool or null | True when the two differ |
| `asof_through_week_code` | int or null | Last week (`season×100 + week`) of the team's data used |
| `status` | string | `OK_CHARTED`, `OK_TWIN_ONLY`, `NO_HISTORY`, `NO_PRIOR_GAME` |
| `direction_tier` | string | `charted`, `text`, `twin_only`, `none` |
| `window_attempts`, `window_games` | int | Size of the window |
| `features` | object | 31 fixed keys (§2.4–2.5); null when unavailable |
| `flags` | list | `TWIN_LONG_MISS_PROFILE_DEEP`, `TWIN_SHORT_MISS_PROFILE_DEEP`, `CHARTED_OVER_LEAN_DEEP`, `CHARTED_UNDER_LEAN_DEEP`; informational |
| `applies_to` | list | Leg families the row would bear on if promoted: QB pass yards, completions, interceptions, longest completion; WR/TE receptions, receiving yards, longest reception |
| `promoted` | bool | Always `false` in this version |
| `action` | string | Always `NONE` |
| `leg_adjust_pp` | float | Always `0.0` |
| `max_stake_change_usd` | float | Always `0.0` (dollars) |
| `notes` | string | Plain-language caveat |

Sample (today's file, features abridged):

```json
{"schema_version": "cla218.nfl02.v2", "generated_at_utc": "2026-12-27T15:10:00Z", "sport": "NFL",
 "game_id": "2026_16_SF_KC", "season": 2026, "week": 16, "team": "SF", "opponent": "KC",
 "espn_event_id": "401873153", "away_team": "SF", "home_team": "KC", "kalshi_teams": "SFKC",
 "gameday": "2026-12-27", "gametime_et": "16:25", "kickoff_utc": "2026-12-27T21:25:00Z",
 "expected_qb_id": "00-0037834", "expected_qb_name": "B.Purdy", "starter_source": "listed",
 "prev_game_qb_id": "00-0037834", "starter_changed": false, "asof_through_week_code": 202615,
 "status": "OK_TWIN_ONLY", "direction_tier": "twin_only", "window_attempts": 300, "window_games": 10,
 "features": {"a_deep": 27, "ou_deep": 0.34542, "ur_deep": 0.14796, "dir_deep": 0.38614,
              "dir_all": -0.16045, "over_rate_deep": null, "under_rate_deep": null, "...": "..."},
 "flags": ["TWIN_LONG_MISS_PROFILE_DEEP"], "applies_to": ["qb_pass_yards", "..."],
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
 "notes": "shadow only; twin is not a measured miss direction"}
```

**Today's file** (`shadow_nfl02_upcoming.jsonl`, built 07:10 PT for the 10 games kicking off December 27–28 ET): 20 rows, all `starter_source=listed`; 16 `OK_TWIN_ONLY`; 4 `NO_HISTORY` (ARI Slovis 51 window attempts, NE DeVito 140, LV Mendoza 138, PIT Howard 0); 6 flags (short-miss profile: ATL, BAL, DAL, JAX; long-miss profile: TB, SF). The two December 26 games are skipped because they had kicked off.

**Why v2.** Five teams have a listed starter who was not the previous game's primary passer:

| Team | v1 row described | v2 row describes | Effect |
|---|---|---|---|
| ATL | A.Dalton, `NO_HISTORY` | D.Jones, twin available | gains a short-miss flag |
| JAX | Q.Ewers, `NO_HISTORY` | T.Lawrence, twin available | gains a short-miss flag |
| MIA | M.Willis, twin available | K.McCord, twin available (172 attempts) | different quarterback's numbers |
| PIT | M.Rudolph, twin available | W.Howard, `NO_HISTORY` | Rudolph's numbers no longer shown for a game he is not listed to start |
| ARI | C.Beck, `NO_HISTORY` | K.Slovis, `NO_HISTORY` | name only |

A quarter of the v1 rows carried the wrong quarterback. That would have polluted the post-mortem log even with no action attached. Caveat: the listing comes from one file pulled December 26 at 10:27 PT; how often a listing made a day ahead is right has not been measured (§9).

### 4.1 How each consumer reads it

Line numbers refer to the working tree at 07:10 PT on December 27. None of the four files has uncommitted changes; last commits `d56fdf33e` (December 26, 18:48 PT) and, for the gate, `093b45bf6` (December 26, 17:50 PT).

| Consumer | Call | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | `kalshi_leg_context(pg.leg_ticker(leg), idx, now_utc)`. `leg_ticker` is `preplacement_gate.py:229`. The reader parses the game code with the same pattern the audit uses in `_lookup_game_state` (lines 767–779). | Store the returned object under the availability pillar's `context` entry (the pillar is assembled at lines 1379–1381; its inputs load at 1162–1166). Make no `ck.add` call, so the pillar status cannot move. The object carries `audit_status_cap: "PASS"`. A missing or stale file is not `UNVERIFIED`; the feed is optional. |
| **Kalshi parlay builder** | Same call per candidate leg. | Copy `flags`, `status`, `starter_changed` into the ticket's leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a *PROT ticker; the reader reports `is_prot` but enforcing it stays with the audit's `is_prot_leg` (line 232) and the gate's `leg_is_prot` (`preplacement_gate.py:939`). |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | `dabble_leg_context(event_id, team, idx, stat=...)`. The builder keys legs by ESPN `event_id` (for example lines 241 and 872). | Dormant: `DABBLE_SPORTS = ('nba', 'nhl')` (line 65) and a slip with any other league is a violation (`non_nba_nhl_leg`, lines 611–612). If NFL props return, log flags only. `N_LEGS = 16` (line 79) is never changed by this feed. |

What a consumer gets back (real output from today's file):

```json
{"feed": "nfl02_direction", "sport": "NFL", "scope": "player_team", "series": "KXNFLPASSYDSPROT",
 "is_prot": true, "applies": true, "audit_status_cap": "PASS",
 "teams": [{"schema_version": "cla218.nfl02.v2", "generated_at_utc": "2026-12-27T15:10:00Z",
            "game_id": "2026_16_SF_KC", "team": "SF", "kickoff_utc": "2026-12-27T21:25:00Z",
            "expected_qb_id": "00-0037834", "expected_qb_name": "B.Purdy", "starter_source": "listed",
            "starter_changed": false, "status": "OK_TWIN_ONLY", "direction_tier": "twin_only",
            "flags": ["TWIN_LONG_MISS_PROFILE_DEEP"], "promoted": false, "action": "NONE",
            "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0, "pregame": true}]}
```

- `scope` is `player_team` (one row) for player and team-total legs and `game` (both teams' rows) for spread, total and moneyline legs.
- `applies` is true only for passing, completion, interception, passing-touchdown, reception and receiving-yard series. Other NFL legs still get the context, marked out of scope.
- `pregame` is true only between the file's build time and kickoff. A consumer must ignore a row whose `pregame` is false.
- `load_shadow` validates every row; one bad row rejects the file, so a hand-edited row cannot slip an action through.

Rules that hold after any future promotion (written into §8):

- A flag may only **remove** a leg from consideration or mark it for the audit. It never adds a leg and never tightens a rung.
- If a removed leg leaves a Dabble slip short, the builder fills from its backups (`N_BACKUPS = 6`, line 80) so the slip is exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player. This feed can rank the alternatives (prefer a player whose team row has no flag); it must not suggest a tighter rung on the same player.
- Stakes are in dollars and this feed's stake change is $0.

Not traced: which module assembles NFL combos. `research/live_snipe/select_combo.py` is an NBA in-game selector (`league='nba'` at line 36, `KXNBA*` kinds at line 29). The reader needs only a ticker string, which every leg dict in the gate carries, so the wiring is a small ticket (§10), not a verified integration.

### 4.2 Real-ticker test of the reader

Every one of the 266 placed Kalshi NFL legs in the CLA-217 extract was looked up through rows built for its game (34 team rows, 17 games).

| Check | Result |
|---|---|
| Player and team-total legs resolved to the same team CLA-217's own parser assigned | 229 of 229 (0 mismatches) |
| Spread, total and moneyline legs returned as game scope with both teams | 37 (23 spread, 9 total, 5 moneyline) |
| Legs with no row found | 0 |
| `is_prot` agrees with CLA-217's label | 266 of 266 |
| `applies` agrees with CLA-217's passing-game grouping | 266 of 266 |

---

## 5. Walk-forward backtest

### 5.1 Design

- **Legs:** the CLA-128 rung panel, 2023 onward (51,489 legs; all join; 47,080 have a twin). Each rung is set from the player's own prior 10 games (floor = minimum, second floor = 60% of it, NO ceiling = maximum, second ceiling = 125% of it, plus interception, 20+ and 40+ rungs), so every leg is defined with pre-game information only.
- **Folds:** test 2024 (train 2023), test 2025 (train 2023–24), test 2026 (train 2023–25). 37,970 test legs: 13,302 / 13,952 / 10,716.
- **Model per leg class and fold:** class base rate `p0` (training seasons, Laplace) → shrunk tercile shift for the non-directional inaccuracy control from CLA-127 (`pc`) → shrunk tercile shift of the residual for the twin feature (`pf`). Shrink 200 legs per cell. Tercile cuts come from training seasons.
- **Scoring:** Brier of `pf` against `pc`; 95% intervals from season-week clusters (60); top-minus-bottom tercile gap in hit rate over control; reliability at 90%+ and 95%+.
- **Features tested (fixed before the first run):** `ou_deep`, `ur_deep`, `dir_deep`, `dir_all`.
- These are rung legs with model probabilities, not quoted prices. Real legs are in §5.11.

### 5.2 Pooled result (37,970 legs; hit rate 88.79%)

Brier: base rate 0.07911, control 0.07915.

| Feature | Brier | Change vs control (95% interval) | Folds better | Top − bottom tercile (95% interval) | 90%+ legs: n / predicted / hit |
|---|---:|---|---:|---|---|
| Control | 0.07915 | — | — | — | 27,150 / 94.96% / 95.09% |
| `ou_deep` | 0.07918 | +0.00003 (−0.00001 to +0.00008) | 0 of 3 | +0.30 pp (−0.56 to +1.15) | 26,978 / 95.04% / 95.12% |
| `ur_deep` | 0.07915 | −0.00000 (−0.00006 to +0.00005) | 2 of 3 | −0.96 pp (−1.78 to −0.14) | 27,224 / 94.98% / 95.09% |
| `dir_deep` | 0.07916 | +0.00001 (−0.00009 to +0.00011) | 1 of 3 | +0.89 pp (+0.15 to +1.64) | 27,437 / 94.97% / 95.08% |
| `dir_all` | 0.07921 | +0.00006 (−0.00003 to +0.00014) | 1 of 3 | −0.09 pp (−0.96 to +0.78) | 27,699 / 94.92% / 94.99% |

At 95%+: control 12,603 legs, predicted 97.73%, hit 97.93%; `dir_deep` 13,059 legs, 97.70%, 97.83%.

Two tercile gaps exclude zero (`ur_deep`, `dir_deep`), yet neither lowers Brier. The gaps come from the right-tail family below, which is not a 90% leg.

### 5.3 By leg family

**YES floors** (10,485 legs; hit 91.24%; control Brier 0.07841; 90%+ control: 6,447 legs, predicted 93.92%, hit 93.72%)

| Feature | Brier change (95% interval) | Folds better | Top − bottom tercile |
|---|---|---:|---|
| `ou_deep` | +0.00006 (−0.00002 to +0.00015) | 0 of 3 | +1.31 pp (−0.49 to +3.11) |
| `ur_deep` | +0.00003 (−0.00002 to +0.00008) | 1 of 3 | −0.73 pp (−2.66 to +1.20) |
| `dir_deep` | +0.00004 (−0.00004 to +0.00012) | 1 of 3 | +1.31 pp (−0.43 to +3.05) |
| `dir_all` | **+0.00014 (+0.00001 to +0.00026)** | 0 of 3 | −0.22 pp (−2.03 to +1.59) |

**NO ceilings** (22,669 legs; hit 94.88%; control Brier 0.04741; 90%+ control: 20,703 legs, predicted 95.29%, hit 95.52%)

| Feature | Brier change (95% interval) | Folds better | Top − bottom tercile |
|---|---|---:|---|
| `ou_deep` | −0.00001 (−0.00005 to +0.00004) | 1 of 3 | −0.10 pp (−1.28 to +1.08) |
| `ur_deep` | 0.00000 (−0.00004 to +0.00004) | 1 of 3 | −0.30 pp (−1.41 to +0.81) |
| `dir_deep` | +0.00001 (−0.00004 to +0.00006) | 2 of 3 | +0.26 pp (−0.82 to +1.34) |
| `dir_all` | +0.00001 (−0.00003 to +0.00005) | 0 of 3 | +0.58 pp (−0.38 to +1.55) |

**Right tail: 20+ yard completion/reception rungs** (4,816 legs; hit 54.80%; control Brier 0.23017; not 90% legs)

| Feature | Brier change (95% interval) | Folds better | Top − bottom tercile |
|---|---|---:|---|
| `ou_deep` | +0.00015 (−0.00004 to +0.00035) | 0 of 3 | −0.06 pp (−3.75 to +3.63) |
| `ur_deep` | −0.00010 (−0.00045 to +0.00025) | 2 of 3 | **−4.58 pp (−8.33 to −0.84)** |
| `dir_deep` | −0.00005 (−0.00063 to +0.00053) | 1 of 3 | +2.98 pp (−0.62 to +6.57) |
| `dir_all` | +0.00009 (−0.00041 to +0.00059) | 1 of 3 | −3.04 pp (−7.09 to +1.00) |

Reading: quarterbacks whose deep balls are often reached or intercepted produce a 20+ yard play less often. This is the same direction as the one survivor in CLA-128. It does not lower Brier significantly and it is a 55% event.

### 5.4 Multiplicity ledger and reliability

- 88 feature-by-class tests (4 × 22). Brier lower in 23 (`ou_deep` 6, `ur_deep` 8, `dir_deep` 7, `dir_all` 2). Significantly lower in **1** (completions second floor with `dir_deep`: 426 legs, −0.00006, interval −0.00009 to −0.00002). Significantly higher in 0. One hit in 88 is fewer than chance alone would give.
- By fold for `dir_deep`: +0.00003 (2024), −0.00002 (2025), +0.00003 (2026). For `ur_deep`: +0.00006, −0.00002, −0.00007.

Reliability, control against `dir_deep`:

| Predicted | Control: n / predicted / hit | With `dir_deep`: n / predicted / hit |
|---|---|---|
| below 85% | 6,062 / 61.20% / 61.13% | 6,073 / 61.17% / 61.09% |
| 85–90% | 4,758 / 87.82% / 88.08% | 4,460 / 87.70% / 87.85% |
| 90–93% | 9,023 / 91.89% / 92.13% | 8,079 / 91.62% / 92.08% |
| 93–96% | 5,713 / 93.72% / 93.63% | 7,456 / 93.91% / 93.72% |
| 96–98% | 6,825 / 97.04% / 97.27% | 5,957 / 97.15% / 97.26% |
| 98%+ | 5,589 / 98.67% / 98.71% | 5,945 / 98.69% / 98.67% |

Both are calibrated to within half a point in every bucket; the twin adds nothing.

### 5.5 The shadow flags, tested as written

Flag = `dir_deep` at or beyond the as-of 10th / 90th percentile. Test seasons 2024–2026; difference is hit rate over the class base rate, flagged minus unflagged, season-week clustered.

| Family | Flag | Flagged: n / hit / base | Unflagged: n / hit / base | Difference (95% interval) |
|---|---|---|---|---|
| YES floors | short-miss | 1,121 / 89.83% / 91.06% | 8,487 / 91.32% / 91.11% | −1.44 pp (−4.27 to +1.40) |
| YES floors | long-miss | 877 / 92.36% / 90.99% | same | +1.16 pp (−1.70 to +4.02) |
| NO ceilings | short-miss | 2,449 / 94.73% / 94.56% | 18,325 / 94.89% / 94.59% | −0.13 pp (−1.51 to +1.25) |
| NO ceilings | long-miss | 1,895 / 94.99% / 94.54% | same | +0.15 pp (−1.08 to +1.37) |
| Right tail | short-miss | 520 / 50.58% / 55.25% | 3,898 / 55.52% / 55.19% | **−5.00 pp (−9.41 to −0.59)** |
| Right tail | long-miss | 398 / 53.27% / 55.80% | same | −2.86 pp (−7.98 to +2.27) |

No flag separates floors or ceilings. The short-miss flag lines up with fewer 20+ plays, as in §5.3.

### 5.6 How good is the twin as a stand-in? (fidelity)

| Check | Result |
|---|---|
| Text-labelled plays | 9 "overthrown": 8 in `inc_untouched`, 1 an interception. 2 "underthrown": both in `inc_untouched`, none in `inc_reach`. Tiny sample, but the "short-like" class caught neither underthrow. |
| Text "thrown away" (86) | 64 in `inc_untouched`, 22 in `inc_hit`. Throwaways contaminate the untouched class. |
| PFF 2026 season, 35 quarterbacks with 150+ attempts in both sources (attempt ratio 0.994) | Correlation with PFF inaccuracy (100 − accuracy %): untouched rate 0.46, reached-or-intercepted rate 0.62, plain incompletion rate 0.92. |
| Composition | Those 35 quarterbacks have 2,296 untouched incompletions; PFF counts 661 throwaways and 512 drops for them. If every one sits in that class the share is 51%; using the text sample's 74% for throwaways it is about 44%. Roughly half of the class is not an off-target throw at all, and the rest is split among over, under and wide. |
| `qb_hit` vs PFF "hit as threw" | 543 `inc_hit` plays against 161 PFF hit-as-threw (correlation 0.66). `qb_hit` is the broader flag. |
| Persistence (117 pairs of consecutive 10-game blocks, raw rates) | untouched: deep 0.31, inter 0.15, short 0.48; reached-or-intercepted: deep 0.22, inter 0.20, short 0.30; all incompletions 0.39. |

The PFF comparison uses one season-to-date snapshot against the same season's plays; it describes the twin and is not a forecast test. No charted truth exists to score the twin against directly, so its correlation with real miss direction is **unknown**.

### 5.7 The motivating example

Anthony Richardson, 2026: 92 aimed passes in weeks 8, 11, 12, 14 and 15 (PFF also shows 92 attempts). 53 complete, 25 untouched incompletions (27.2%), 10 reached, 3 hit-as-thrown, 1 interception. Deep: 10 attempts, 3 complete, 5 untouched, 1 reached, 1 hit. That is below the 150-attempt minimum, so any row for him is `NO_HISTORY` with null features. A split of roughly 25 misses into long and short would carry a sampling error near ±10 points. The feature is unavailable exactly where the question was asked, as CLA-127 and CLA-128 also found.

### 5.8 What this means for each priority

| Priority | Finding |
|---|---|
| Protected star floors (*PROT YES) | No gain. Floors: Brier +0.00003 to +0.00014; flagged floors differ by −1.4 / +1.2 pp with intervals of about ±2.8 pp. No veto. |
| Right-tail breakouts | Only place with a pattern: short-miss profile → 20+ plays about 5 pp less often. Not significant on Brier; log in shadow for right-tail work, no action. |
| Tail-total and alt-spread boosters | Tested in §5.9: no gain at any distance from the close; one class significantly worse. |
| Dabble 16-leg accuracy | No NFL legs are built today. Nothing to change. |
| Combo multiplier efficiency | The feed cannot change a leg, a rung or a price, so the multiplier is untouched. |
| Pre-bet and post-mortem auditing | The one live use: context written at bet time (§4.1) and `tag_legs` after grading (§5.11) let the loss autopsy tabulate misses by profile once enough placed NFL legs exist. |

### 5.9 New: tail-total and alt-spread legs

- **Games:** 703 regular-season games from 2023 with a closing total, a closing spread and a twin for both expected starters (2023: 116; 2024: 216; 2025: 206; 2026: 165). Test folds 2024–2026: 587 games, 52 season-weeks.
- **Legs (16 per game, fixed distance `d` from the close, `d` = 10, 14, 17, 21):** NO Over at total + d + 0.5; YES Over at total − d − 0.5; home side with d − 0.5 extra points against the closing spread; away side likewise. Each is defined from the closing line only.
- **Features (fixed before the run):** sum of the two starters' `dir_deep`, `ur_deep`, `ou_deep`, and the absolute difference of their `dir_deep`.
- **Model:** the §5.1 harness with the closing total as the control.

| Distance | Legs | Hit | Control Brier | `dir_deep` sum | `ur_deep` sum | `ou_deep` sum | `dir_deep` abs. difference |
|---|---:|---:|---:|---|---|---|---|
| 10 | 2,348 | 79.26% | 0.16522 | −0.00017 (−0.00064 to +0.00030) | +0.00004 (−0.00026 to +0.00033) | +0.00015 (−0.00023 to +0.00053) | +0.00026 (−0.00026 to +0.00078) |
| 14 | 2,348 | 86.37% | 0.11778 | +0.00005 (−0.00019 to +0.00030) | +0.00021 (−0.00004 to +0.00045) | −0.00002 (−0.00029 to +0.00025) | +0.00016 (−0.00011 to +0.00043) |
| 17 | 2,348 | 90.84% | 0.08322 | +0.00008 (−0.00011 to +0.00027) | +0.00012 (−0.00007 to +0.00032) | −0.00004 (−0.00022 to +0.00014) | +0.00001 (−0.00026 to +0.00029) |
| 21 | 2,348 | 94.55% | 0.05143 | +0.00007 (−0.00009 to +0.00023) | **+0.00017 (+0.00003 to +0.00031)** | +0.00006 (−0.00004 to +0.00017) | −0.00011 (−0.00026 to +0.00004) |
| All | 9,392 | 87.76% | 0.10441 | +0.00001 (−0.00021 to +0.00022) | +0.00013 (−0.00004 to +0.00031) | +0.00004 (−0.00017 to +0.00024) | +0.00008 (−0.00018 to +0.00034) |

Cells are Brier change against the control with season-week 95% intervals.

- Hit rates at 21 points: NO Over 92.67%, YES Over 96.42%, home side 95.74%, away side 93.36%. At 17 points: 88.76%, 92.50%, 91.99%, 90.12%.
- Calibration at 90%+: control 3,763 legs, predicted 93.45%, hit 93.28%; with the `dir_deep` sum 3,949 legs, 93.40%, 93.11%.
- 64 feature-by-class tests: Brier lower in 21; significantly lower in 0; significantly higher in 1 (`ur_deep` sum on YES Over at 21 points).
- Three of 36 group-level tercile gaps exclude zero (`ou_deep` sum on YES Over legs +5.9 pp; `ou_deep` sum at 10 points +3.9 pp; `dir_deep` difference on home-side legs +5.5 pp). None comes with a Brier gain and about two would be expected by chance.

Conclusion: the twin is not a booster filter. This matches CLA-128, where 15 of 16 weekly-proxy tests on 15,405 tail legs raised Brier.

### 5.10 New: is the null an artefact of the starter rule?

The backtest's expected starter is wrong in 13.3% of team-games. To bound what a perfect starter source could add, the walk-forward was re-run with the window of the quarterback named in the games file. For played games that is the man who did start, which is known at kickoff and not always at bet time, so this is a **sensitivity check, not a promotable result**.

| Family | Legs | Hit | Control Brier | `ou_deep` | `ur_deep` | `dir_deep` | `dir_all` |
|---|---:|---:|---:|---|---|---|---|
| All | 36,846 | 88.95% | 0.07876 | 0.00000 (−0.00004 to +0.00004) | +0.00001 (−0.00005 to +0.00007) | +0.00002 (−0.00008 to +0.00013) | +0.00007 (−0.00002 to +0.00015) |
| YES floors | 10,206 | 91.53% | 0.07618 | +0.00001 (−0.00008 to +0.00009) | +0.00005 (0.00000 to +0.00011) | +0.00003 (−0.00004 to +0.00011) | **+0.00014 (+0.00001 to +0.00028)** |
| NO ceilings | 21,987 | 94.81% | 0.04809 | 0.00000 (−0.00005 to +0.00004) | 0.00000 (−0.00004 to +0.00004) | 0.00000 (−0.00005 to +0.00006) | +0.00002 (−0.00002 to +0.00005) |
| Right tail | 4,653 | 55.62% | 0.22937 | −0.00001 (−0.00018 to +0.00017) | −0.00002 (−0.00046 to +0.00041) | +0.00010 (−0.00055 to +0.00075) | +0.00013 (−0.00040 to +0.00067) |

With `dir_deep`, legs predicted at 90%+ number 26,498, predicted 94.92%, hit 95.08%. The right-tail tercile gap for `ur_deep` is still there (−4.55 pp, −8.12 to −0.99). Knowing the starter changes nothing on floors or ceilings.

Starter facts from the same run: the games-file starter was the primary passer in 2,023 of 2,134 team-games (94.8%); the previous-game rule in 1,850 (86.7%).

### 5.11 New: post-mortem tag on real placed legs

`tag_legs` was run on the 266 unique placed Kalshi NFL legs (CLA-217 extract; 257 join a team-game row).

| Item | Value |
|---|---|
| Passing-game legs (QB passing or receiving) | 164 |
| Placed before kickoff | 138, from 4 games (PIT at JAX December 14: 7; NE at KC December 21: 41; BUF at DEN December 25: 12; LA at SEA December 25: 78) |
| With an ask recorded | 114 |
| Expected starter was the primary passer | 138 of 138 |

| Flag | Legs | Games | Hit |
|---|---:|---:|---:|
| unflagged | 116 | 3 | 91.38% |
| no twin | 17 | 2 | 94.12% |
| short-miss profile | 5 | 1 | 80.00% |
| long-miss profile | 0 | 0 | — |

By family among unflagged legs: *PROT floors 31 legs, hit 74.19% (8 misses: 6 in NE at KC, the game CLA-217 described, and 2 in LA at SEA; the 14 with an ask recorded have a mean ask of 87.29% and hit 57.14%); NO ceilings 64 legs, hit 96.88% (mean ask 88.27%); YES props not on a *PROT series 21 legs, hit 100% (mean ask 81.57%).

Five flagged legs from one game is not a test. The table shows the tagger working on real tickets and puts a number on how far away a real-price check is (§8, criterion 10). It also repeats a CLA-217 finding the audit should keep enforcing: 26 of these 138 legs were YES player props not on a *PROT series, which the standing rule forbids.

---

## 6. Charted label contract (for the day labels exist)

File: CSV, one row per charted aimed pass, accurate passes included so the denominator is known.

| Column | Type | Rule |
|---|---|---|
| `game_id` | string | nflverse id, e.g. `2026_16_SF_KC` |
| `play_id` | int | nflverse play id; unique with `game_id` |
| `miss_dir` | string | one of `over`, `under`, `wide`, `accurate`, `throwaway`, `batted`, `drop`, `unknown` |
| `provider` | string | who charted it (store with every feature, as the catalog requires) |
| `captured_at_utc` | string | when the label was captured; must precede the kickoff of any game it is used for |

`load_direction_labels` rejects unknown labels, missing columns and duplicate plays. Tier `charted` needs 60 labelled aimed passes in the window and 200 earlier labelled league passes in the bucket; below that the charted rates stay null.

If the provider only publishes season totals per quarterback (likely for PFF player pages; not verified, no web access here), store one dated snapshot per week and difference consecutive snapshots to get per-game counts. A single end-of-season snapshot must not be used for earlier games: CLA-127 measured that kind of leak at roughly 2–4 times the true predictive strength.

Sampling error to expect: a typical window has about 36 deep attempts and 23 deep non-completions. If about half are true misses, that is about 12 directional deep misses, and a long-versus-short share has a standard error near 14 points. Across all depths (about 105 non-completions, perhaps 50 true misses) it is near 7 points. Shrinkage (§2.5) is therefore not optional.

---

## 7. Decision

**Hold in shadow. No leg probability, gate, veto, Dabble slip or stake changes ($0).** The stand-in has now failed four ways: weekly proxies (CLA-128), play-level twin on player rungs (§5.2–5.5), the same on tail totals and alt spreads (§5.9), and with the starter known (§5.10). Its link to real miss direction is unmeasured. The prototype's value is that ingestion, features, tests, the output contract and the consumer readers are ready, so a label source can be evaluated in a day instead of a week.

On the scraper: I agree with CLA-128's "do not build this season". The floor-family tercile gap has a standard error of 0.89 pp on three seasons; one season of labels gives about 1.54 pp, so a single-season test detects only gaps of about 4.3 pp or more (80% power), and two seasons about 3.0 pp. The largest floor gap the twin shows is 1.3 pp.

---

## 8. Promotion criteria

All must hold. Until then `PROMOTED` stays `False` in code.

**A. Data**
1. Charted labels for at least 2 full seasons or 30,000 labelled aimed passes, each with a capture time before the kickoff it is used for.
2. At least 90% of aimed passes labelled in each included game.
3. Agreement of at least 80% with the play-text labels where both exist, and a documented correlation with the touch twin.
4. A starter listing captured before kickoff that matches the actual primary passer in at least 90% of 200 or more team-games (the previous-game rule manages 86.7%; the post-game field 94.8%).

**B. Feature**
5. Block-to-block persistence of `over_minus_under_deep` or `over_minus_under_all` of at least 0.35 on 100+ block pairs (the twin's deep rates manage 0.22–0.31).

**C. Legs (walk-forward by season, season-week clusters, the §5 harness)**
6. At most 4 pre-registered features; Holm-adjusted p below 0.05.
7. On YES floors, NO ceilings, or tail legs 17 or more points from the close: Brier change versus the control with a 95% interval entirely below zero, and the same sign in every test season (at least 2).
8. Calibration at 90%+ within ±1.0 pp on at least 2,000 legs.
9. A flagged-versus-unflagged gap of at least 3.0 pp with an interval excluding zero on at least 500 flagged legs.
10. On real quoted Kalshi legs: lower Brier than the fresh mid under the `min(model, mid)` rule on at least 300 pre-game legs from at least 30 games (today: 138 legs from 4 games). A feature that only beats a base rate does not qualify.

**D. Rollout if A–C pass**
11. First four weeks: audit status `FLAG` at most (never `BLOCK`), veto-only, probability shading capped at 2.0 pp, stake change $0.
12. Kill rule: after 200 flagged legs, if flagged and unflagged hit rates are within 1.0 pp, retire the flag.
13. Standing rules unchanged: Protected Picks on, *PROT on every YES player prop, Dabble slips exactly 16 legs (refill from backups), switch player rather than tighten a capped ceiling rung, stakes in dollars, core six sports only.

**Twin sunset:** if no label source exists by week 8 of the 2027 season, drop the two `TWIN_*` flags from the shadow file. They have shown nothing on 90% legs and should not accumulate into a habit.

---

## 9. Verified, hypothesised, not verified

**Verified in this session (re-run from saved programs)**
- Play-by-play contents, counts and class mixes (§1, §2.7); 11 direction text labels; no direction field.
- 50 unit tests pass; the three CLI commands run in shell form; features and walk-forward outputs are byte-identical to the first session's; all 20 shadow rows pass `load_shadow`.
- Every number in §5 (`wf_results.json`, `checks_results.json`, `cla218_coverage.py` output).
- Consumer line references in §4.1, and the reader on 266 real tickers (§4.2).

**Hypotheses (my reading)**
- The touch twin carries some direction information in the deep bucket. Supported only by 8 of 9 overthrown plays landing in the untouched class; contradicted by both underthrown plays landing there too.
- The right-tail pattern (short-miss profile → fewer 20+ plays) is real. Same sign as CLA-128's survivor and still present with the starter known, but not significant on Brier and tested on overlapping seasons, so these are not independent confirmations.

**Not verified**
- Whether any provider publishes a usable over/under split, at what granularity, or how far back. No web access in this runner.
- The charted tier on real labels: tested on synthetic labels only.
- How often a starter listed a day ahead is the man who starts. One schedule file is on disk; two of its five week-16 changes are new names (ATL, PIT) and three repeat the week-15 listing in a game where another quarterback threw more of the passes (ARI, JAX, MIA).
- Pressure splits as the catalog defines them: `was_pressure` is absent, `qb_hit` is broader than "hit as threw".
- Which module assembles NFL combos; no consumer reads the shadow file yet.
- The ESPN team-code map in `dabble_leg_context` (`WSH`, `LAR`) and Dabble stat names beyond the three seen on graded slips: no NFL Dabble slip can be built today to check them.
- The Kalshi team-code map beyond the 17 games in §4.2.

**Limitations**
- Three test seasons, and the first has one training season.
- The player test bed is self-referenced rungs, not market prices; a null against a base-rate control is strong evidence against a veto, but a positive result there would still need criterion 10.
- Tail legs in §5.9 are nested (16 per game), so they carry less information than their count suggests; the intervals are clustered by season-week to allow for it.
- The 2026 play-by-play was pulled December 26 at 10:28 PT; it does not include the two games played that evening.

---

## 10. Tickets

| ID | Work | Size | Depends on |
|---|---|---|---|
| T1 | Schedule `shadow` once per NFL slate after the play-by-play and schedule refresh; write to a dated file | Small | — |
| T2 | Pre-bet audit: call `kalshi_leg_context` per NFL leg and store the result under the availability pillar's context; no `ck.add`, so no status can change | Small | T1 |
| T3 | Find the module that assembles NFL combos and copy the same context into leg metadata | Small | T1 |
| T4 | Loss autopsy: run `tag_legs` on graded NFL passing-game legs; report when 300 pre-game legs from 30 games exist (criterion 10) | Small | T2 |
| T5 | Save the schedule file daily so listed starters can be scored against actual starters (criterion 4) | Small | — |
| T6 | Label-source scouting before the 2027 season: confirm what a provider publishes, granularity and history; if season totals only, design weekly snapshots | Medium | web access |
| T7 | On first label file: run `backtest --labels`, add `over_minus_under_*` to the tested list, score against §8 | Small | T6 |
| T8 | Twin sunset review at week 8 of 2027 | Trivial | — |

No ticket changes a production probability, gate, slip or stake.
