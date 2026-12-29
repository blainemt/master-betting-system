# CLA-221 — Implementation Prototype: Opponent Blitz Rate and QB Response (catalog item NFL-05)

Chief Quant & Pre-Live Auditor (Claude). Written December 27, 2026 (PT). Research, spec and prototype only: no production code, database, order, RFQ, daemon or git state was touched.

## Executive summary

1. **Decision: keep this feature in shadow at $0 stake impact. It should not gate, veto, re-price or re-size any leg.** The prototype is built and today's shadow file is written, but the walk-forward evidence says the feature does not improve a 90% leg.
2. **What was built.** A feature pipeline that, before each NFL game, rates the defence a team is about to face (how often it blitzes, how much pressure it gets) and how that team's quarterback has done against blitz-heavy defences. It writes one shadow row per team per game in schema `cla221.nfl05.v1`.
3. **What actually ran.** The research runner refused Python in this session. The pipeline that produced every number here is a set of single-line `jq` programs (in the scripts README). The Python module and its 28 unit tests mirror those programs but **were not executed**; the tests carry the `jq` results as expected values, so their first run is the cross-check.
4. **Real blitz charting is still not readable.** FTN charting sits outside the allowed directory and the participation files are compressed parquet. So the executed tier is a box-score stand-in (the "box twin"): quarterback hits by defensive backs per opponent dropback. CLA-131 measured its fidelity at 0.57 correlation with PFF defensive-back rush share and 0.32 split-half persistence. That is a weak proxy.
5. **Walk-forward result on 2,944 floors rated 90%+ (2023–2026, 76 weeks): no gain.** Baseline Brier 0.06088. A per-bucket correction changes Brier by −0.000012 ± 0.000025 for the blitz bucket and +0.000007 ± 0.000084 for the pressure bucket. Of 16 pre-set tests, none is better at two standard errors.
6. **Calibration by bucket is flat.** Floors against high-blitz defences hit 92.7% (predicted 93.5%), middle 94.6%, low 93.3%. The pattern is not monotone. Legs carrying the headline flag "high-blitz defence and a quarterback who does badly against the blitz" hit 94.3% against 93.8% predicted, so the flag does not mark weak legs.
7. **The December ledger cannot test it.** 223 placed NFL prop legs sit in 10 team-game clusters, and four clusters hold 193 of them. At least 46 were placed after kickoff and 112 have no placement time. On the one forward split available, the ask alone (Brier 0.0592) beat the ask plus either bucket correction (0.0603 and 0.0670).
8. **The effect is small even with perfect data.** A quarterback who loses a full yard per dropback against the blitz, facing a defence that blitzes 6 points more than average, loses about 2 yards a game. That moves a 90% passing-yards floor by roughly half a point, and a more typical pairing by about a quarter of a point (illustrative arithmetic, §6.6).
9. **Shadow output is live-shaped and inert.** `shadow_nfl05_2026w16.jsonl` has 32 rows; 20 are for the 10 games still to kick off today and tomorrow. Every row has `promoted=false`, `action=NONE`, `leg_adjust_pp=0`, `max_stake_change_usd=0`.
10. **Consumers.** The pre-bet audit and the Kalshi parlay builder may log the row's flags as context. The Dabble 16-leg builder takes no NFL legs today (`DABBLE_SPORTS = ('nba', 'nhl')`), so its hook is dormant.

Files are in `research/claude_architect/reports/CLA-221_scripts/` (module, tests, fixtures, shadow rows, leg join, README with every program).

Terms used throughout: a **dropback** is a pass attempt or a sack (the weekly file has no scramble count). A **floor** is a YES leg at a low rung that the baseline rates 90% or higher. **ΔBrier** is the change in mean squared error of the probability; negative is better.

---

## 1. What is on disk (verified today)

| Source | Finding |
|---|---|
| FTN charting (`n_blitzers`, `n_pass_rushers`, `read_thrown`) | Not in the repository. Earlier briefs located it under `/workspace/nfl_cos050_051/raw`, outside the allowed directory; a listing attempt was refused again today. Not read. |
| `research/nfl_specialist/ns9_cos028/raw/pbp_participation_2023..2025.parquet` | Footer confirms `number_of_pass_rushers`, `was_pressure`, `time_to_throw`, `defense_man_zone_type`. Compressed parquet; no reader is available in this runner. Not read. |
| `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` | Built on December 23 from FTN with a real `tb_nfl_opp_blitz_rate` (`build_nfl_tactical.py:40` defines a blitz as `n_blitzers >= 1`; line 196 shrinks to a 0.27 league prior). Parquet, not read. Its evaluation is cited in §6.7. |
| `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` | One snapshot. Columns include `def_gen_pressures`, `pressure_to_sack_rate`, `avg_time_to_throw`; no blitz split. A single snapshot cannot be used as-of (CLA-118). |
| nflverse weekly player files, 2020–2026 | Readable. Columns confirmed: `def_qb_hits`, `def_sacks`, `position_group`, `attempts`, `sacks_suffered`, `passing_yards`. These feed the box twin. |
| `CLA-131_scripts/dtg.jsonl`, `bzf.jsonl`, `fl_cells.jsonl` | The defence team-game table (3,841 rows, 2020 to four week-16 games of 2026), the historical as-of twins, and the floor-panel cell sums from the earlier validation brief. Reused. |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | 272 games of 2026 with kickoff, ESPN id, closing spread and total, and a listed quarterback for unplayed week-16 games. |
| `research/loss_autopsy/legs_all.jsonl` | 422 settled NFL ticket-legs (266 unique), December 6–25. |

The catalog entry (`research/discovery/niche_micro_stats_catalog.md:43`) labels NFL-05 a free public API item. That is true of the source, but the data is not readable by this runner, and the catalog's own warning (blitzer counts of 52 and 63 in the 2026 file) is handled in the prototype's sanitiser (§2.3).

---

## 2. Feature definitions

All constants are at the top of `nfl05_blitz_qb_response.py`. One row describes one offence in one game: the defence it faces and its own quarterback.

### 2.1 Windows and timing

- Week code `t = season × 100 + week`. A feature for a game in week `t` uses only games with a smaller code.
- Defence window: the defence's last 8 games (short) and last 16 games (long), reaching back at most one season. Fewer than 4 prior games means the features are missing, never zero.
- League priors are frozen on seasons 2020 and 2021 (1,107 defence team-games, 41,075 dropbacks), so no later season leaks into a prior.
- Within-week rank: among the rated defences **playing that week**, `rank = (number with a strictly lower value) / (n − 1)`. No rank with fewer than 8 rated defences.

### 2.2 Box twin (the executed tier)

For defence `d` over a window with `DB` opponent dropbacks, `H_db` quarterback hits credited to defensive backs, `H` quarterback hits by anyone and `S` sacks:

```
def_dbhit_rate_w = (H_db + 150 × 0.011783) / (DB + 150)     blitz signature, w = 8 or 16 games
def_qbhit_rate_8 = (H    + 150 × 0.150383) / (DB + 150)     pressure signature
def_sack_rate_8  =  S / DB                                   unshrunk, for reference
def_blitz_rank    = within-week rank of def_dbhit_rate_16
def_blitz_rank_8  = within-week rank of def_dbhit_rate_8
def_pressure_rank = within-week rank of def_qbhit_rate_8
```

Why defensive backs only: a hit on the quarterback by a cornerback or safety almost always comes from a blitz. The nflverse group `LB` mixes edge rushers with off-ball linebackers, so it is not a clean signature (CLA-131).

How noisy it is: defensive backs were credited with 484 quarterback hits in 41,075 dropbacks, about one per 85 dropbacks. An 8-game window holds roughly 3.5 such events, so chance alone moves the raw rate by about half its size. The shrinkage and the 16-game rank exist for that reason, and they do not rescue it (persistence 0.32).

### 2.3 Charted tier (`ftn`, and `rush5` as a fallback): coded and unit-tested on synthetic rows only

Each charted dropback is classified before anything is counted:

| State | Rule | Treatment |
|---|---|---|
| `ok` | `0 ≤ n_blitzers ≤ 8`, `0 ≤ n_pass_rushers ≤ 11`, `n_blitzers ≤ n_pass_rushers` | counted; blitz = `n_blitzers ≥ 1`; rush5 = `n_pass_rushers ≥ 5` |
| `invalid` | a count outside those ranges (the 52 and 63 in the 2026 file) | dropped, never clipped; a clipped 52 would score as a blitz |
| `inconsistent` | more blitzers than rushers | dropped; counted separately |
| `missing` | a count absent | dropped |

A game whose `invalid` share exceeds 2% of its dropbacks is treated as mis-charted and gives nothing to any blitz window.

```
ftn_def_blitz_rate_w = (blitzed valid dropbacks + 150 × μ) / (valid dropbacks + 150)
μ = league blitz rate from all clean games before the week; 0.27 until 2,000 dropbacks exist
ftn_def_rush5_rate_w = the same with five-plus rushers
ftn_blitz_invalid_share = invalid rows / dropbacks over the 16-game window
```

### 2.4 Quarterback response

The quarterback is the **expected starter**: the primary passer of the team's previous game. If the schedule file lists a different starter, the row is flagged `QB_CHANGE` and the response fields are null, because they would describe the wrong player.

Box-twin tier (whole games, because the box score cannot split plays):

```
history  = his last 24 games with 15+ attempts, at most two seasons back, before the week
hi       = games whose opponent had def_blitz_rank ≥ 0.667 as known before that game
other    = the rest
requires at least 2 hi games and 3 other games
qb_resp_ypd  = n_hi/(n_hi + 4) × (yards per dropback in hi − yards per dropback in other)
qb_resp_sack = n_hi/(n_hi + 4) × (sack rate in hi − sack rate in other)
```

Charted tier (play level, his last 24 games, `ok` plays only, at least 20 dropbacks in each split):

```
shrink              = nb / (nb + 60)                      nb = blitzed dropbacks
ftn_qb_ypd_vs_blitz = shrink × (yards per blitzed dropback − yards per other dropback)
ftn_qb_sack_vs_blitz, ftn_qb_chk_shift (checkdown read "CHK" or screen), scramble split: same form
ftn_matchup_ypd_shift = (ftn_def_blitz_rate_16 − μ) × ftn_qb_ypd_vs_blitz
```

`ftn_matchup_ypd_shift` is the one number that joins the two halves of the topic: the expected change in yards per dropback from facing more or fewer blitzes than average. Multiplied by expected dropbacks it is yards per game (§6.6).

### 2.5 Buckets and flags

| Field | Rule |
|---|---|
| `blitz_bucket`, `pressure_bucket` | rank below 0.3334 `lo`; below 0.6667 `mid`; else `hi` |
| `qb_resp_bucket` | `qb_resp_ypd` at or below −0.342 `bad`; below 0.127 `mid`; else `good` (cuts carried from CLA-131) |
| `game_blitz_bucket`, `game_pressure_bucket` | mean of the two defences' ranks: below 0.408 `lo`; below 0.592 `mid`; else `hi` (for totals and spreads) |

Flags are labels only: `HI_BLITZ`, `LO_BLITZ`, `HI_PRESSURE`, `LO_PRESSURE`, `HI_BLITZ_BAD_RESPONSE`, `HI_BLITZ_GOOD_RESPONSE`, `QB_CHANGE`, `GAME_HI_BLITZ_PAIR`, `GAME_LO_BLITZ_PAIR`, `GAME_HI_PRESSURE_PAIR`, `GAME_LO_PRESSURE_PAIR`.

---

## 3. The prototype

| File | Role | Executed here |
|---|---|---|
| README programs A1–A11 (`jq`) | Schedule, as-of features, shadow rows, leg join, bucket statistics, walk-forward, unit examples, parity check, placement timing | Yes; all results in this report |
| `nfl05_blitz_qb_response.py` | Python port: `tables_from_weekly`, `build_twin_history`, `build_week`, charted-tier functions, `make_shadow_row`, `validate_shadow_row`, consumer helpers, CLI | **No** |
| `test_nfl05_blitz_qb_response.py` | 28 tests in 6 classes | **No** |
| `shadow_nfl05_2026w16.jsonl` | Shadow output for week 16 | Built by A3 |

The module opens no database and makes no network or trading call. `PROMOTED = False` is a constant, and the `build-week` command refuses to write a file if any row fails `validate_shadow_row`.

An earlier launch of this brief (03:19 PT) left four extracts and no report. I rebuilt them from documented programs: the week-16 features match to a maximum difference of 0 across 32 rows, and the leg join is identical on 266 of 266 legs.

---

## 4. Unit-test examples

The examples below were run as `jq` programs today and printed the values shown. The same cases are in the Python test file with the same expected values.

| # | Example | Input | Expected and printed |
|---|---|---|---|
| 1 | Bad charting is dropped, not clipped | 12 synthetic dropbacks with blitzer counts 52 and 63 | 10 valid, 4 blitz, 5 five-plus rushes, 2 invalid, invalid share 0.1667, game dropped |
| 2 | Inconsistent row | 7 dropbacks, one with 5 blitzers and 4 rushers | 6 valid, 3 blitz, 2 five-plus rushes, 1 inconsistent, game kept |
| 3 | Shrinkage | 46 blitzes in 150 valid dropbacks, prior 0.27, strength 150 | 0.288333 |
| 4 | Charted quarterback response | 60 blitzed dropbacks at 5.0 yards, 140 others at 7.0 | −1.0 yards per dropback; sack split +0.025; checkdown shift +0.05 |
| 5 | Matchup shift | example 3 defence, example 4 quarterback, 38 dropbacks | −0.0183 yards per dropback, −0.70 yards per game |
| 6 | Real defence, golden values | Philadelphia before week 16: 8 games, 262 dropbacks, 2 defensive-back hits, 43 hits, 24 sacks | `def_dbhit_rate_8` 0.009144; `def_qbhit_rate_8` 0.159120; sack rate 0.091603 |
| 7 | No look-ahead and bye-week parity | Rebuild week 10 of 2026 (28 teams playing) from data before it; compare with the historical table built by slicing each defence's past | 28 of 28 rows found; maximum difference 0 on rates, ranks and response; same expected quarterback on 28 |
| 8 | Shadow contract | Today's file | 32 rows, 2 per game, 0 missing keys, 0 rows with a non-null action, 0 flag-bucket mismatches, 0 responses under `QB_CHANGE` |

Python-only cases (not executed): bucket edges, Eastern-to-UTC kickoff across the daylight-time change, minimum-games and season-gap rules, rank ties, expected-starter selection, the validator rejecting `promoted=true`, a non-zero stake or any action, the Kalshi ticker lookup (`JAX`→`JAC`, `LA`→`LAR`), and a full 32-row parity test against the `jq` output.

---

## 5. Shadow-output schema (`cla221.nfl05.v1`)

One JSON object per line; one row per team per scheduled game. `team` is the offence, `opponent` the defence it faces.

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set` | string | `cla221.nfl05.v1`, `nfl05_blitz_qb_response` |
| `generated_at_utc` | string | Build time |
| `sport` | string | Always `NFL` |
| `game_id`, `season`, `week` | string, int, int | nflverse game id |
| `gameday`, `gametime_et`, `kickoff_utc` | string | Schedule |
| `pregame` | bool | `kickoff_utc > generated_at_utc`. Pre-bet consumers read only `true` rows; post-mortem reads all |
| `espn_event_id`, `kalshi_teams` | string | Join keys the pre-bet audit already uses: ESPN event id, and away+home in Kalshi spelling |
| `away_team`, `home_team`, `team`, `opponent`, `home_away` | string | nflverse team codes |
| `tier` | string | `box_twin`, `ftn` or `rush5` |
| `status` | string | `OK_TWIN`, `OK_FTN`, `NO_HISTORY` |
| `asof_cutoff_t`, `def_last_game_t` | int | Week code of the game; last week of the defence's data used |
| `expected_qb_id`, `expected_qb_name`, `expected_qb_last_t` | string, string, int | Previous game's primary passer |
| `listed_qb_id`, `listed_qb_name`, `qb_change` | string, string, bool | Starter listed in the schedule file; `true` when it differs |
| `features` | object | 24 fixed keys (§2.2–2.4): 11 defence, 4 response, 2 game-pair means, 7 charted (null in the box-twin tier) |
| `blitz_bucket`, `pressure_bucket`, `qb_resp_bucket`, `game_blitz_bucket`, `game_pressure_bucket` | string or null | §2.5 |
| `flags` | list | §2.5; informational |
| `applies_to` | list | Leg families the row would bear on if ever promoted |
| `promoted` | bool | Always `false` |
| `action` | string | Always `NONE` |
| `leg_adjust_pp` | float | Always `0` |
| `max_stake_change_usd` | float | Always `0` (dollars) |
| `notes` | string | Plain-language caveat |

Sample (today's file, features abridged):

```json
{"schema_version": "cla221.nfl05.v1", "feature_set": "nfl05_blitz_qb_response",
 "generated_at_utc": "2026-12-27T13:36:00Z", "sport": "NFL", "game_id": "2026_16_SF_KC",
 "season": 2026, "week": 16, "kickoff_utc": "2026-12-27T21:25:00Z", "pregame": true,
 "espn_event_id": "401873153", "kalshi_teams": "SFKC", "team": "SF", "opponent": "KC",
 "tier": "box_twin", "status": "OK_TWIN", "expected_qb_name": "Brock Purdy", "qb_change": false,
 "features": {"def_dbhit_rate_16": 0.013776, "def_blitz_rank": 0.6129, "def_qbhit_rate_8": 0.165220,
              "def_pressure_rank": 0.5806, "qb_resp_ypd": -1.2252, "qb_resp_games_hi": 8,
              "qb_resp_games_other": 16, "ftn_def_blitz_rate_16": null, "...": "..."},
 "blitz_bucket": "mid", "pressure_bucket": "mid", "qb_resp_bucket": "bad",
 "flags": ["GAME_HI_PRESSURE_PAIR"], "promoted": false, "action": "NONE",
 "leg_adjust_pp": 0, "max_stake_change_usd": 0}
```

### 5.1 Today's pre-game rows (10 games, 20 rows; generated 05:36 PT)

Ranks run from 0 (lowest in the league this week) to 1 (highest). "Response" is the quarterback's shrunk yards per dropback against blitz-heavy opponents minus the rest.

| Game | Offence | Faces | Blitz rank | Pressure rank | Expected QB | Response | Flags of note |
|---|---|---|---:|---:|---|---:|---|
| TB@ATL | TB | ATL | 0.13 lo | 0.74 hi | Baker Mayfield | −0.91 bad | |
| | ATL | TB | 0.74 hi | 0.42 mid | Andy Dalton | null | `QB_CHANGE` (Daniel Jones listed) |
| CLE@BAL | CLE | BAL | 0.81 hi | 0.87 hi | Shedeur Sanders | −0.94 bad | `HI_BLITZ_BAD_RESPONSE` |
| | BAL | CLE | 0.90 hi | 0.77 hi | Jacoby Brissett | +0.29 good | `HI_BLITZ_GOOD_RESPONSE` |
| LAC@MIA | LAC | MIA | 0.65 mid | 0.29 lo | Justin Herbert | −0.36 bad | |
| | MIA | LAC | 0.29 lo | 0.26 lo | Malik Willis | null | `QB_CHANGE` (Kyle McCord listed) |
| ARI@NO | ARI | NO | 0.16 lo | 0.68 hi | Carson Beck | null | `QB_CHANGE` (Kedon Slovis listed) |
| | NO | ARI | 0.55 mid | 0.16 lo | Spencer Rattler | −0.22 mid | |
| NE@NYJ | NE | NYJ | 0.84 hi | 0.90 hi | Tommy DeVito | −0.41 bad | `HI_BLITZ_BAD_RESPONSE` |
| | NYJ | NE | 0.71 hi | 0.45 mid | Geno Smith | −0.99 bad | `HI_BLITZ_BAD_RESPONSE` |
| CAR@PIT | CAR | PIT | 0.03 lo | 0.13 lo | Bryce Young | −0.51 bad | |
| | PIT | CAR | 0.10 lo | 0.10 lo | Mason Rudolph | null | `QB_CHANGE` (Will Howard listed) |
| TEN@LV | TEN | LV | 0.77 hi | 0.00 lo | Cam Ward | +0.10 mid | |
| | LV | TEN | 0.68 hi | 0.06 lo | Fernando Mendoza | −0.26 mid | |
| SF@KC | SF | KC | 0.61 mid | 0.58 mid | Brock Purdy | −1.23 bad | |
| | KC | SF | 0.35 mid | 0.81 hi | Patrick Mahomes | −0.88 bad | |
| JAX@DAL | JAX | DAL | 0.45 mid | 0.35 mid | Quinn Ewers | null | `QB_CHANGE` (Trevor Lawrence listed) |
| | DAL | JAX | 0.39 mid | 0.32 lo | Dak Prescott | −0.04 mid | |
| NYG@DET | NYG | DET | 0.58 mid | 0.55 mid | J.J. McCarthy | −1.16 bad | |
| | DET | NYG | 0.29 lo | 0.84 hi | Jared Goff | +0.24 good | |

These rows are for logging. Given §6, none of them is a reason to add, drop or resize a leg today. The two Saturday games (CIN@IND, WAS@MIN) are in the file with `pregame=false`; the schedule pull predates them.

### 5.2 How each consumer reads it

Line numbers were re-checked today at about 05:33 PT. The join semantics of the audit are taken from CLA-218 §4.1; I confirmed only that the named functions and constants are still at those lines.

| Consumer | Join | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | `load_context` (line 736) and `_lookup_game_state` (line 767) key game context by ESPN event id and by the away+home string in a leg's Kalshi game code. Use `espn_event_id` or `kalshi_teams`, then `team`. NFL passing, rushing and receiving series are in `PLAYER_PROP_SERIES` (lines 92–97). | Record `tier`, the buckets and `flags` in the receipt as context (`audit_context()` in the module returns that dict with status `INFO`). The feed never raises a leg above `PASS`. A missing or stale file is not a finding. |
| **Kalshi parlay builder** | Same keys. A receiver's or runner's leg maps to his own team's row; a total has no team and uses the game-pair buckets. | Copy the flags into the ticket's leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a *PROT ticker; `leg_family()` maps a *PROT series like its base series and the schema has no field that could say otherwise. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | Player's team and game. | Dormant: `DABBLE_SPORTS = ('nba', 'nhl')` (line 65), so no NFL leg reaches a slip. `N_LEGS = 16` (line 79) is never changed by this feed. If NFL props return, log flags only. |
| **Post-mortem** (loss autopsy) | `kalshi_teams` + team from the ticker, as in README program A4. | Attach the buckets to each settled NFL leg so the forward sample in §8 accumulates without new work. |

Rules that hold after any future promotion:

- A flag may only remove a leg from consideration or mark it for the audit. It never adds a leg and never moves a leg to a tighter rung.
- If a removed leg leaves a Dabble slip short, the builder fills from its backups (`N_BACKUPS = 6`, line 80) so the slip is exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, the builder switches to a different player. This feed may rank the alternatives; it must not suggest a tighter rung on the same player.
- Stakes are in dollars. This feed's stake change is $0: a $25 ticket stays a $25 ticket.

---

## 6. Walk-forward backtest

### 6.1 Design

- **Test bed.** The CLA-105 floor panel as cell sums (`fl_cells.jsonl`): quarterback passing-yards floors, reception floors for receivers, tight ends and backs, and running-back rushing-yards floors. Each leg has a baseline probability `p0` that was itself built walk-forward from earlier weeks. Only legs with `p0 ≥ 0.90` are used here.
- **Features.** The box twin of §2.2 and §2.4, each computed before the game. Four bucketings are tested: blitz bucket, pressure bucket, response bucket, and the interaction (high-blitz defence split by response).
- **Splits.** Test seasons 2023, 2024, 2025, 2026. For each, a correction per bucket is fitted on all earlier seasons only (2021 onward), shrunk with 50 pseudo-legs. The control is one pooled correction fitted the same way.
- **Metric.** ΔBrier = Brier(bucket correction) − Brier(pooled correction), with a standard error clustered on the 76 season-weeks.
- **No prices.** There are no historical Kalshi asks for NFL props on disk, so this panel tests against a model baseline. §6.4 uses the real December asks.

### 6.2 Hit rate and calibration by bucket (test seasons 2023–2026)

All 90%+ floors: 2,944 legs, predicted 93.45%, hit 93.48%, Brier 0.06088.

| Bucket | Legs | Predicted | Hit | Gap (± SE) | Brier |
|---|---:|---:|---:|---:|---:|
| Blitz high | 1,002 | 93.47% | 92.71% | −0.75 ± 0.84 | 0.06753 |
| Blitz middle | 902 | 93.39% | 94.57% | +1.18 ± 0.81 | 0.05121 |
| Blitz low | 1,040 | 93.50% | 93.27% | −0.23 ± 0.87 | 0.06286 |
| Pressure high | 993 | 93.47% | 92.55% | −0.92 ± 0.87 | 0.06907 |
| Pressure middle | 971 | 93.43% | 93.82% | +0.39 ± 0.84 | 0.05820 |
| Pressure low | 980 | 93.46% | 94.08% | +0.62 ± 0.78 | 0.05525 |
| Response bad | 665 | 93.67% | 93.68% | +0.02 ± 0.95 | 0.05905 |
| Response middle | 1,215 | 93.60% | 94.40% | +0.80 ± 0.72 | 0.05318 |
| Response good | 809 | 93.26% | 93.33% | +0.07 ± 0.91 | 0.06187 |
| High blitz, bad response (the flag) | 226 | 93.75% | 94.25% | +0.50 ± 1.48 | 0.05451 |
| High blitz, middle response | 405 | 93.52% | 93.33% | −0.19 ± 1.40 | 0.06232 |
| High blitz, good response | 290 | 93.32% | 92.07% | −1.26 ± 1.65 | 0.07306 |
| Not high blitz | 1,768 | 93.51% | 94.29% | +0.77 ± 0.60 | 0.05384 |

Reading it:

- No bucket is more than 1.5 standard errors from its prediction.
- The blitz buckets are not monotone: the middle third is the best, which a real blitz effect would not produce.
- The flag points the wrong way. Legs with a high-blitz defence and a "bad response" quarterback hit above prediction; those with a "good response" quarterback hit below. Response as measured here is noise, as CLA-131 concluded.

By leg family (hit rate, legs in brackets):

| Family (legs, predicted) | Blitz high | Blitz mid | Blitz low | Pressure high | Pressure mid | Pressure low |
|---|---:|---:|---:|---:|---:|---:|
| QB passing yards (657, 95.66%) | 93.81% (226) | 96.20% (184) | 93.12% (247) | 92.44% (225) | 94.44% (216) | 95.83% (216) |
| Receptions, all positions (878, 95.14%) | 93.96% (298) | 96.35% (274) | 95.42% (306) | 94.59% (296) | 94.37% (284) | 96.64% (298) |
| RB rushing yards (1,409, 91.37%) | 91.42% (478) | 92.79% (444) | 91.99% (487) | 91.31% (472) | 93.21% (471) | 91.63% (466) |

The largest single gap is passing-yards floors against high-pressure defences: 92.44% against 95.66% predicted (−3.22 ± 1.89, 1.7 standard errors). It is a pressure reading, not a blitz reading, and it fails the Brier test below.

### 6.3 Walk-forward Brier

| Group | Feature | Legs | Brier, no correction | Pooled | Bucket | ΔBrier (± SE) | t | Sign by season (2023→2026) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| All floors | Blitz | 2,944 | 0.06088 | 0.06091 | 0.06090 | −0.000012 ± 0.000025 | −0.46 | + − − − |
| | Pressure | 2,944 | 0.06088 | 0.06091 | 0.06092 | +0.000007 ± 0.000084 | +0.08 | + − − + |
| | Response | 2,689 | 0.05725 | 0.05726 | 0.05729 | +0.000038 ± 0.000031 | +1.25 | + + + + |
| | Interaction | 2,689 | 0.05725 | 0.05726 | 0.05727 | +0.000017 ± 0.000065 | +0.27 | + − − + |
| Receptions | Blitz | 878 | 0.04562 | 0.04598 | 0.04586 | −0.000115 ± 0.000059 | −1.94 | − 0 − − |
| | Pressure | 878 | 0.04562 | 0.04598 | 0.04587 | −0.000109 ± 0.000179 | −0.61 | − − − + |
| | Response | 802 | 0.03963 | 0.04000 | 0.03999 | −0.000016 ± 0.000130 | −0.13 | + − − + |
| | Interaction | 802 | 0.03963 | 0.04000 | 0.03980 | −0.000203 ± 0.000264 | −0.77 | − − − + |
| QB passing yards | Blitz | 657 | 0.05484 | 0.05512 | 0.05529 | +0.000167 ± 0.000133 | +1.25 | + − 0 + |
| | Pressure | 657 | 0.05484 | 0.05512 | 0.05539 | +0.000271 ± 0.000180 | +1.51 | + + + 0 |
| | Response | 637 | 0.05507 | 0.05544 | 0.05542 | −0.000013 ± 0.000228 | −0.06 | − + − + |
| | Interaction | 637 | 0.05507 | 0.05544 | 0.05554 | +0.000103 ± 0.000083 | +1.25 | 0 + 0 + |
| RB rushing yards | Blitz | 1,409 | 0.07321 | 0.07364 | 0.07360 | −0.000036 ± 0.000069 | −0.52 | − − − + |
| | Pressure | 1,409 | 0.07321 | 0.07364 | 0.07388 | +0.000245 ± 0.000314 | +0.78 | + − 0 + |
| | Response | 1,250 | 0.06966 | 0.06994 | 0.06987 | −0.000079 ± 0.000209 | −0.38 | − − − + |
| | Interaction | 1,250 | 0.06966 | 0.06994 | 0.07004 | +0.000096 ± 0.000176 | +0.55 | − + − + |

- In the last column, `0` marks a season whose change is smaller than 0.00001 in size.
- 16 tests; none is better at two standard errors, and with 16 tests the bar is about 2.95 (a 5% error rate shared across the tests).
- The nearest is the blitz bucket on reception floors (t = −1.94). Its gain is 0.0001 of Brier, its buckets are not monotone (middle best), and even the corrected Brier (0.04586) is worse than applying no correction at all (0.04562).
- In every group the uncorrected baseline has the lowest Brier of the three. Neither kind of correction earns its place.
- The passing-yards pressure reading from §6.2 makes Brier worse when used walk-forward (+0.000271).

This agrees with CLA-131 (414 tests, one better at two standard errors, 50 worse).

### 6.4 Placed December legs (real asks)

README program A4 joins the 266 unique settled NFL legs in the loss-autopsy ledger (December 6–25, 17 games) to the as-of buckets. 220 carry an ask.

| Slice | Legs | Hit | Priced legs | Mean ask | Hit (priced) | Brier vs ask |
|---|---:|---:|---:|---:|---:|---:|
| All NFL legs | 266 | 84.6% | 220 | 85.9% | 85.5% | 0.1157 |
| Player-prop legs | 223 | 85.7% | 194 | 86.1% | 85.6% | 0.1144 |
| Props, blitz high | 148 | 84.5% | 142 | 86.7% | 84.5% | 0.1209 |
| Props, blitz middle | 19 | 89.5% | 10 | 87.8% | 90.0% | 0.0875 |
| Props, blitz low | 56 | 87.5% | 42 | 83.9% | 88.1% | 0.0990 |
| Props, pressure high | 69 | 94.2% | 56 | 87.4% | 96.4% | 0.0441 |
| Props, pressure middle | 53 | 75.5% | 53 | 85.6% | 75.5% | 0.1749 |
| Props, pressure low | 101 | 85.1% | 85 | 85.6% | 84.7% | 0.1230 |
| Flag: high blitz, bad response | 96 | 78.1% | 96 | 86.3% | 78.1% | 0.1622 |
| Other high-blitz props | 52 | 96.2% | 46 | 87.3% | 97.8% | 0.0346 |
| *PROT YES props | 49 | 71.4% | 27 | 84.3% | 59.3% | 0.2800 |
| Game legs (spread, total, team total, winner) | 43 | 79.1% | 26 | 84.6% | 84.6% | 0.1256 |

The flag row looks like a finding (78% against an 86% ask). It is not. The 223 prop legs come from 10 team-game clusters:

| Team-game | Date | Blitz | Pressure | Legs | Hits | *PROT YES legs | *PROT hits |
|---|---|---|---|---:|---:|---:|---:|
| KC vs NE | Dec 21 | hi | mid | 53 | 40 | 16 | 5 |
| NE vs KC | Dec 21 | hi | lo | 43 | 35 | 4 | 4 |
| LA vs SEA | Dec 25 | hi | hi | 52 | 50 | 11 | 10 |
| SEA vs LA | Dec 25 | lo | lo | 45 | 41 | 11 | 10 |
| Six other clusters | Dec 14–25 | mixed | mixed | 30 | 25 | 7 | 6 |

- All 96 flagged legs belong to one game (New England at Kansas City, December 21). The other high-blitz cluster hit 50 of 52.
- The "pressure middle" collapse is the same Kansas City cluster: 16 *PROT YES legs, 5 hits. Outside it, *PROT YES legs hit 30 of 33.
- Legs on one team in one game rise and fall together, so the effective sample is about 10, not 223. No bucket conclusion can be drawn from it in either direction.

Placement timing is a second problem (a trap first reported by CLA-217; counts below are from README program A11, which keeps the priced copy of each leg):

| Placement, prop legs | Legs | Hits | Hit rate |
|---|---:|---:|---:|
| Before kickoff | 65 | 55 | 84.6% |
| After kickoff (1 to 32 minutes in) | 46 | 32 | 69.6% |
| Date only, time unknown (all December 25) | 112 | 104 | 92.9% |

- A pre-game feature says nothing about a leg bought once the game is under way, and an in-game ask already reflects the score.
- The flagged game splits the same way: of its 96 legs, 54 were placed before kickoff and hit 46 (85.2%, in line with an ask near 86%), and 42 were placed after kickoff and hit 29 (69.0%). The apparent 8-point shortfall of the flag is mostly the in-game placements.
- Across all 266 legs, 51 were placed after kickoff, 85 before, and 130 cannot be timed.

### 6.5 The one forward split available on real asks

Priced prop legs, corrections fitted on December 6–21 (104 legs) and applied to December 25 (90 legs; mean ask 86.8%, hit 94.4%):

| Probability used | Brier on Dec 25 |
|---|---:|
| Ask alone | **0.0592** |
| Ask + pooled correction | 0.0697 |
| Ask + pressure-bucket correction | 0.0603 |
| Ask + blitz-bucket correction | 0.0670 |

The ask alone is best. Two slates are not a walk-forward series, 46 of the 104 fitting legs were placed after kickoff, and none of the 90 test legs can be timed. The table is reported because it is the only chronological test against price that the ledger allows.

### 6.6 Why a null is the expected result (illustrative arithmetic)

The charted matchup term is `(defence blitz rate − league rate) × (quarterback's yards per dropback against the blitz minus otherwise) × dropbacks`.

- The league rate in the repo's FTN builder is 0.27. A team-to-team spread of about 6 points in blitz rate and a true quarterback split of about half a yard per dropback are my assumptions, not measurements from disk.
- With 38 dropbacks: `0.06 × 0.5 × 38 ≈ 1.1` yards per game for a one-standard-deviation defence against a one-standard-deviation quarterback. A full-yard split doubles it to about 2.3 yards.
- A passing-yards floor rated 90% sits about 1.28 standard deviations below the mean. With a game-to-game standard deviation near 70 yards, 1.1 yards moves that probability by about 0.3 points, and 2.3 yards by about 0.6 points.

Detecting a 0.3-point effect is out of reach. With hit rates near 93.5%, separating two buckets by 1 point at 2.5 standard errors needs about 7,600 legs per bucket; this panel has about 1,000 per bucket over four seasons, enough to see a gap of roughly 3 points. The largest observed high-to-low gap is 1.5 points (pressure) and 0.6 points (blitz).

### 6.7 Earlier studies that did use charted blitz data

These are cited from the CLA-131 report §8, which read them; I did not re-open them today.

| Study | Feature | Sample | Result |
|---|---|---|---|
| CoS-061 Track B | FTN `opp_blitz_rate` and target share against the blitz, with other tactical fields | 28,409 NFL rows, 388 games | ΔBrier +0.001255 for the linear model (worse); 0 of 2 folds pass; no rows in the 85–95% band |
| FBQ-374 | Blitz × depth-of-target score against the early line | 1,584 legs | ΔBrier +0.00363 (worse) |
| FBQ-521 | QB rushing yards against high-blitz and man-coverage defences | 3,020 rows, 558 games | No edge in 138 tests |
| FBQ-827 | Right-tail receiver and quarterback breakouts from man and blitz matchups | 44,763 rows | No edge in 24 tests |

So the null is not only a weakness of the box twin: four studies with real charting, on mid-band and right-tail legs, also found nothing.

### 6.8 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors (*PROT YES) | No bucket separates good floors from bad ones (§6.2, §6.3). The December *PROT shortfall is one game (§6.4). No change. |
| Right-tail breakouts | CLA-131 found NO ceilings at 95.8–96.7% in every blitz and pressure bucket (largest gap 0.7 points), and FBQ-827 found no breakout signal from charted blitz matchups. No change. |
| Tail totals and spreads | CLA-131 found totals flat across game-pair buckets. The 43 placed game legs here are too few to say anything. No change. |
| Dabble 16-leg accuracy | No NFL legs enter the slip. Dormant. |
| Combo multiplier efficiency | Unaffected: the feed changes no leg, price or count. |
| Pre-bet audit and post-mortem | The useful part. Logging the buckets on every NFL leg costs nothing and builds the forward sample that §8 requires. |

---

## 7. Decision

Keep NFL-05 in shadow. Stake impact $0. No gate, veto, probability shift or sizing rule.

Reasons, in order of weight:

1. Walk-forward on 2,944 floors rated 90%+: 16 tests, none better at two standard errors; the uncorrected baseline has the lowest Brier everywhere.
2. The headline flag points the wrong way on the panel (94.3% hit against 93.8% predicted).
3. The first-order effect is a quarter to half a point at a 90% floor even with perfect charting.
4. Four earlier charted-data studies were null or worse.
5. The executed tier is a weak proxy, and the Python port has not been run.

I do not recommend spending engineering time to make FTN readable for this feature alone. If it becomes readable for another reason, the `ftn` tier costs one command to run.

---

## 8. Promotion criteria

All must hold. Until then `PROMOTED` stays `False`.

| # | Criterion | Threshold | Today |
|---|---|---|---|
| 1 | Code executed | All 28 unit tests pass, including the 32-row parity test | Not run |
| 2 | Charted data | FTN (or equivalent) readable for 3+ seasons; 99%+ of dropbacks joined; `invalid` share under 0.5%; fewer than 1% of games dropped | Not readable |
| 3 | Signal stability | Split-half persistence of the defence rate at least 0.50 | 0.32 (box twin) |
| 4 | Walk-forward sample | At least 2,000 out-of-sample legs rated 90%+ in at least 60 season-weeks | 2,944 legs, 76 weeks (box twin only) |
| 5 | Walk-forward gain | ΔBrier at or below −0.0005 with week-clustered t at or below −2.95 (16 tests), negative in at least 3 of 4 test seasons, and lower Brier than the uncorrected baseline | Best −0.000115, t −1.94, and worse than uncorrected |
| 6 | Dose-response | Flagged bucket at least 2.0 points below its prediction, with the middle bucket between the outer two | Not monotone |
| 7 | Against price | At least 300 priced legs placed before kickoff, across at least 30 team-game clusters; Brier(ask + rule) below Brier(ask) with a cluster-bootstrap 90% interval excluding zero | 194 priced legs in 10 clusters, of which 58 are known to be pre-game; ask alone better |
| 8 | Forward shadow | At least 6 NFL weeks logged with at least 150 flagged legs hitting 3+ points below their mean ask | 0 weeks |

Scope if ever promoted: veto only. It may remove a leg or prefer a different player; it never adds a leg, never tightens a rung, never touches the *PROT requirement or Protected Picks, never changes the 16-leg Dabble count, and moves $0 of stake for its first four weeks.

Kill rule: any later season with ΔBrier above zero at t above 1 returns it to shadow.

---

## 9. Verified, assumed, not verified

**Verified today (programs in the README)**

- League priors: 484 defensive-back quarterback hits and 6,177 quarterback hits in 41,075 dropbacks (2020–2021).
- Week-16 features for 32 teams; identical to the earlier extract.
- Bye-week parity with the historical table (week 10 of 2026: 28 rows, maximum difference 0).
- Shadow file contract: 32 rows, 20 pre-game, no action fields set.
- Tables in §6.2–§6.5.
- Consumer line positions: `build_dabble16_v2.py:65, 79, 80`; `prebet_audit.py:92–97, 232, 736, 767`.

**Carried from earlier reports, not re-derived**

- Box-twin fidelity (0.57 against PFF defensive-back rush share) and persistence (0.32): CLA-131.
- NO-ceiling and totals results; the four charted-data studies: CLA-131 §5 and §8.
- How the audit joins a leg to game context: CLA-218 §4.1.

**Assumed**

- Team blitz-rate spread of about 6 points, quarterback split of about 0.5 yards per dropback, passing-yards standard deviation near 70 (§6.6).
- The listed quarterback in the schedule file is pre-game information. If it is filled after the fact, `QB_CHANGE` would leak; the prototype only nulls fields on that flag, so the leak could not help a backtest.

**Not verified**

- The Python module and tests have not been executed.
- The `ftn` and `rush5` tiers have never seen real charting. The FTN column names are those in `build_nfl_tactical.py:24`; the plausibility ranges (blitzers 0–8, rushers 0–11, blitzers not above rushers) are my choices and should be checked against the real distribution before use.
- The response cuts (−0.342, +0.127) come from CLA-131 and I did not confirm they were set on training seasons only. They affect labels, not the Brier tests of the blitz and pressure buckets.
- The Kalshi combo builder's own leg loader was not traced.
- Placement time for the 130 legs of December 25 (the ledger stores a date only), so their pre-game status is unknown.

---

## 10. Tickets

| # | Owner | Ticket | Done when |
|---|---|---|---|
| T1 | Research runner owner | Run `python3 -m unittest test_nfl05_blitz_qb_response -v` in `CLA-221_scripts/` on a host that allows Python | 28 tests pass, or the failing case is reported with the `jq` value as reference |
| T2 | Post-mortem owner | Add `blitz_bucket`, `pressure_bucket`, `qb_resp_bucket`, game-pair buckets and `flags` to each settled NFL leg (README program A4 is the join) | Fields present on the next NFL slate's autopsy rows |
| T3 | Bet Placer | Optional sidecar reader keyed by `kalshi_teams` + team; log only; ignore rows with `pregame=false` | A dry-run receipt shows the flags and an unchanged ticket |
| T4 | Data engineering (low priority) | Only if FTN or participation data is being made readable for another brief: export dropback rows as JSONL with the fields in `tests/fixture_ftn_dropbacks.jsonl` | `ftn` tier produces `OK_FTN` rows and criterion 2 can be measured |
| T5 | Chief Quant | Re-score criteria 7 and 8 after the playoffs | A dated table of flagged-leg hit rate against ask by team-game cluster |

No ticket changes a stake, a gate or a production file.
