# CLA-237 — Implementation prototype: opponent free-throw drawing and CTG usage (catalog row NBA-10)

**Author:** Claude Architect, Worker 4 · **Written:** 2026-12-27 (PT) · **Status:** research prototype, shadow only, $0 at risk
**Builds on:** CLA-147 (walk-forward validation of the same catalog row, written 2026-12-26)
**Files:** `research/claude_architect/reports/CLA-237_scripts/` (programs, fixtures, feeds, README)

---

## 1. Verdict

1. **What was built.** A four-stage pipeline (plus a converter for the vendor files) that turns ESPN box scores and the Cleaning the Glass (CTG) snapshot into (a) as-of opponent free-throw allowance and drawing indices, (b) player free-throw dependence, foul rate and a box-score twin of CTG usage, (c) a per-player shadow row for an upcoming slate (schema `cla237.nba10.v1`; 424 rows written for today's 12-game slate), and (d) a settled-game post-mortem row that splits a points shortfall into minutes, free-throw attempts, free-throw makes and shooting (schema `cla237.nba10.pm.v1`). The state stage reproduces the CLA-147 feature block exactly on 128 player-opponent pairs.

2. **What ran.** The jq programs ran, on real data and on a synthetic fixture whose answers I worked out by hand before running it. **The Python port (`ft_usage_shadow.py`, 1,181 lines) and its 33 unit tests were written and never executed**: this runner refuses `python3`. The tests assert equality with the jq outputs, so the first action for whoever picks this up is `python3 -m unittest test_ft_usage_shadow -v`.

3. **What the data say.** Nothing here changes CLA-147's verdict. The four flags fixed in CLA-147 were re-scored on the same 17 dates of real Kalshi legs, on calibration bands, in an expanding walk-forward haircut, in a walk-forward logistic model, and on one new date (Dec 26):
   - `F1` (points YES against an opponent that allows few free throws), the on-topic flag: 419 flagged legs priced 70c or higher hit 79.0% against an 81.4% ask; 655 unflagged hit 80.0% against 81.6%. Contrast **−0.9 ± 1.9 points**. At 90c and above the sign is reversed (+6.4 ± 6.1). A walk-forward haircut made Brier worse by 0.0014 ± 0.0012.
   - With all four flags added to the ask in a logistic model fitted on earlier dates only, Brier on 9,536 test legs was 0.12816 against 0.12804 for the raw ask. The flags make the probability slightly worse.
   - On Dec 26 all four flagged *PROT points legs hit; 32 of 38 unflagged hit.
   - No flag has a date-clustered |z| of 2 or more on the full sample. `F4` (foul-prone player against a foul-drawing opponent) is the only one negative in every cell, and it shrinks from −11.1 ± 5.0 in the first half of the dates to −0.3 ± 2.3 in the second.

4. **Why the idea is small.** The mechanism is real and tiny. Across 1,780 player-games of rotation regulars, a stingy opponent cost **0.15 ± 0.07 points** of free-throw attempts and a soft one added 0.34 ± 0.10. A 90% points floor sits about 8 points under a 20-point scorer's mean. Of 146 proxy-floor misses, 104 were shooting nights and 42 were minutes shortfalls; **none was a free-throw shortfall**.

5. **Recommendation.** Run the feed as a $0 shadow log and audit line. Promote nothing. The promotion criteria CLA-147 fixed on Dec 26 stand unchanged (section 12). The part of this prototype most worth keeping is not a flag: it is the **vendor-snapshot guard** (the CTG block is dropped whenever the snapshot was captured after the forecast time, which is the leak CLA-147 measured at 1.8 to 2.0 times inflation) and the **post-mortem split**.

6. **One operational fact limits everything.** `data/raw/nba_v2/summary/` still holds 344 games. For today's slate 20 of 24 teams have one to three recent games missing from the feature state, and 389 of 424 rows carry `FT_STALE_STATE`. Backfilling that folder comes before any forward test.

| Priority in the brief | What this prototype delivers | Change to live behaviour |
|---|---|---|
| Protected star floors | Opponent band, expected free-throw point shift and `F1`/`F4` labels on every *PROT YES candidate | None. *PROT points YES: 74.2% of 31 flagged, 76.7% of 60 unflagged, both about 11 points under the ask |
| Right-tail breakouts | `F2` label on ceilings; BP-87 refusal marked per rung | None. −2.1 ± 3.9, sign flips between halves |
| Tail-total and spread boosters | `game_ft_idx` per game | None (CLA-147 section 9: the close already holds it) |
| Dabble 16-leg accuracy | Rows keyed by player name key; 210 of 210 graded Dabble NBA players match | None; slips stay exactly 16 legs |
| Combo multiplier efficiency | No probability changes, so no multiplier changes | None |
| Pre-bet audit | One printed line per flagged floor, with staleness | Print only |
| Post-mortem | Four-way split of every points shortfall | New label in the autopsy; no veto |

---

## 2. Scope, data and constraints

### 2.1 Sources (all read-only)

| Source | Use | Coverage |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | Box scores (stage 1) | 344 games, Oct 20 to Dec 25, 2026; 688 team-games; FGA 60,266, FTA 16,889, FTM 13,165, fouls 14,851, points 77,786 |
| `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/players_offensive_overview_12_26_2026.csv`, `league_four_factors_12_26_2026.csv`, `manifest.json` | CTG `Usage`, `PSA`, `TOV%`, offence and defence `FT Rate`; capture time | One snapshot, captured 2026-12-26 09:25 AM PT; 389 players, 30 teams |
| `data/predictions/nba_2026-12-27.json` | Slate, injuries, projected minutes, production points pmf | 424 players, 12 games; built 2026-12-27 12:01 AM PT |
| `data/raw/nba_v2/scoreboard/2026-12-*.json` | Schedule, home/away, missing-game count | December |
| `../CLA-147_scripts/legs147x.jsonl` | Real Kalshi legs with CLA-147 features | 13,215 tracked legs + 376 *PROT legs, Dec 3–25 |
| `../CLA-147_scripts/feat147.jsonl` | As-of player-game table | 3,965 player-games |
| `data/real_kalshi_combos.jsonl` (`leg_grades` rows) | Dec 26 graded legs | 253 unique points, rebounds and assists legs |
| `../CLA-088_scripts/legs_u.jsonl` | Dabble key-match check | 523 graded NBA legs |

No SQLite file, parquet file or network source was opened. Nothing outside `research/claude_architect/reports/` was written.

### 2.2 Runner constraints

`python3 -c "print(1)"` was refused at the start of the session, as were `jq -f` and DuckDB in earlier sessions. Every program is a single-line inline `jq` call. The Python files are a port written against the jq bodies and are labelled unexecuted wherever they are mentioned.

### 2.3 Method in one paragraph

Every feature for slate date D uses games whose slate date (tip time in UTC minus 10 hours) is strictly before D. The vendor snapshot is attached only when its capture time is before the forecast build time. Backtests split by date: halves at Dec 12, and an expanding walk-forward in which each date is scored with a correction estimated on earlier dates only. Real-leg comparisons use quotes under 5c wide. Standard errors are clustered by slate date. Hit rate, mean ask, mean production calibrated probability, Brier score and sample size are reported for every cell.

---

## 3. Prototype design

```
ESPN summaries ──1──► g237.jsonl ──2──► state237_<cutoff>.jsonl ──3──► shadow_nba10_<slate>.jsonl
CTG CSVs ───────1b──► ctg237_<snapshot>.jsonl ────────────────────┘         (pre-game, per player)
                                         └──4──► postmortem_nba10_<date>.jsonl (settled, per player)
```

| Stage | Program | Python function | Rows on real data |
|---|---|---|---|
| 1 | `stage1_games.jq` | `parse_summary` | 344 games, 7,606 player lines |
| 1b | `stage1b_ctg.jq` | `parse_ctg` | 389 players + 30 teams |
| 2 | `stage2_state.jq` | `build_state` | 1 league + 30 teams + 406 players |
| 3 | `stage3_shadow.jq` | `shadow_rows` | 424 |
| 4 | `stage4_postmortem.jq` | `postmortem_rows` | 36 (two Dec 25 games on disk) |

Stage 1 output is byte-identical to CLA-147's `g147.jsonl`. Stages 2 to 4 take about a second each. Exact commands are in the scripts README.

---

## 4. Feature definitions

All sums run over games with slate date strictly before the cutoff. `la` is the league FTA / FGA over all team-games before the cutoff (0.2802 today).

### 4.1 Team block (needs 8 or more games, else null)

| Field | Definition |
|---|---|
| `ft_allow_idx` (iD) | (FTA allowed / FGA allowed) / `la`. Below 1 means the team gives up few free throws |
| `ft_allow_idx_l10` | Same over the team's last 10 games |
| `ft_draw_idx` (iO) | (own FTA / own FGA) / `la` |
| `ft_draw_idx_l10` | Same over the last 10 games |
| `band` | `stingy` if iD < 0.95, `soft` if iD ≥ 1.10, else `neutral` |
| `game_ft_idx` | Mean of the four indices of the two teams in the game |

FTA / FGA is used in place of the vendor's FTM per 100 FGA because makes add free-throw shooting luck.

### 4.2 Player block (needs 8 or more games played; window W = last 20 games played, S = all prior games)

| Field | Definition |
|---|---|
| `mean_min_l20`, `mean_pts_l20`, `mean_ftm_l20`, `mean_fta_l20` | Window means |
| `ft_dep` | (W FTM / max(W points, 1)) / 0.17. Values above 1 mean a larger share of points from free throws than the league norm |
| `ft_pct_l20` | W FTM / W FTA |
| `pf36` | W fouls × 36 / W minutes |
| `usage_twin` | Σ(FGA + 0.44·FTA + TOV) / Σ(minutes × team (FGA + 0.44·FTA + TOV) / (team minutes / 5)) over W. Box-score twin of CTG `Usage` |
| `usage_cv` | SD / mean of per-game usage in W (per-game values rounded to 3 decimals; null with fewer than 3 games) |
| `psa_shrunk` | (S points + 114.9) / (S FGA + 0.44·S FTA + 100): points per shot attempt shrunk toward the league value |
| `mean_pts_usage` | W (FGA + 0.44·FTA) per game × `psa_shrunk`: the scoring mean implied by shot volume, with shooting luck removed |
| `umu` | ln((`mean_pts_usage` + 1) / (`mean_pts_l20` + 1)). Positive when the raw mean is depressed by cold shooting |

### 4.3 Vendor block `ctg` (null unless the snapshot was captured before the forecast was built)

`usage`, `usage_rank`, `psa`, `tov_pct`, `mpg` from the player file; `opp_def_ft_rate` (+ rank) and `own_off_ft_rate` (+ rank) from the four-factors file; `snapshot_date`, `captured_at_utc`, `age_days`; `usage_gap_pts` = `usage_twin` × 100 − `usage`; `player_matched`; `multi_row` (true when CTG lists the player under two teams; the row matching the forecast team is used, otherwise the one with more minutes); `garbage_time_filter_verified` is always `false`, because the manifest records no filter setting (CLA-147 section 4).

### 4.4 Expectation block `exp` (display only)

| Field | Definition |
|---|---|
| `ftm_exp_base` | `mean_ftm_l20` × projected minutes / `mean_min_l20` |
| `ft_pts_shift` | `ftm_exp_base` × 0.47 × (iD − 1). The 0.47 is CLA-147's team-level pass-through (t = 4.0). Section 10.3 re-estimates it at the player level: 0.29 ± 0.16 |
| `pts_usage_gap` | `mean_pts_usage` − `mean_pts_l20` |

Today the shift ranges from −0.42 points (Kevin Durant against Oklahoma City) to +0.53.

### 4.5 Leg flags (the four CLA-147 flags, thresholds unchanged)

| Flag | Fires when | Applies to |
|---|---|---|
| `F1_stingy_ft_floor` | iD < 0.95 | points YES (plain or *PROT) |
| `F2_soft_ft_ceiling` | iD ≥ 1.10 and `ft_dep` ≥ 1.3 | points NO |
| `F3_high_foul_points` | `pf36` ≥ 4.0 | any points leg |
| `F4_foul_trouble_matchup` | `pf36` ≥ 4.0 and iO ≥ 1.05 | any YES leg |

`leg_flags` is null unless `status` is `OK`.

### 4.6 Rungs

For each `OK` player with a production points pmf and each rung k in 5, 10, …, 45: P(points ≥ k) from the pmf. A rung is a `floor` (side `yes`) at 0.85 or more and a `ceiling` (side `no`) at 0.15 or less; rungs in between are not listed. Each rung carries the flags that apply to it and `bp87_refuses_no` (true for a points NO below 35+, which the BP-87 gate already refuses).

### 4.7 Status and row flags

`status`: `PLAYER_OUT` (injury status Out) → `NO_HISTORY` (fewer than 8 games) → `NO_OPP_HISTORY` (opponent has fewer than 8 games) → `LOW_MINUTES` (window mean under 12) → `OK`, in that order of precedence.

`flags[]`: `FT_STINGY_OPP`, `FT_SOFT_OPP_FT_SCORER`, `FT_HIGH_FOUL`, `FT_FOUL_TROUBLE_MATCHUP` (the four leg flags as row labels), `FT_STALE_STATE` (the player's team or the opponent has a scheduled, not postponed, game after its last game in the state and before the slate), `FT_LOW_SAMPLE` (window under 12 games), `FT_TEAM_CHANGED`, `FT_VENDOR_STALE` (snapshot more than 7 days old), `FT_USAGE_GAP` (twin and vendor usage differ by 4 points or more).

### 4.8 Post-mortem split

With window rates per minute taken from W and tonight's line (min, pts, FTA, FTM):

```
minutes     = (min − mean_min) × (W.pts / W.min)
ft_attempts = (FTA − (W.fta / W.min) × min) × ft%          ft% = W.ftm / W.fta (league value if W.fta = 0)
ft_makes    = FTM − FTA × ft%
shooting    = (pts − FTM) − ((W.pts − W.ftm) / W.min) × min
minutes + ft_attempts + ft_makes + shooting = pts − mean_pts        (exact)
```

`pm_class` is `none` when points are at or above the window mean, otherwise the most negative component. `foul_trouble` is true with 5 or more fouls, or 4 fouls and minutes under 75% of the mean. `team_ft_realised_idx` is the team's FTA / FGA tonight over `la`.

---

## 5. Unit tests and parity checks

### 5.1 Fixture

Two teams, AAA and BBB, play nine identical games, so every expected value is a ratio that can be checked by hand.

| Per game | FGA | FTA | FTM | TOV | PF | Min | Pts |
|---|---|---|---|---|---|---|---|
| Alan Able (AAA) | 20 | 10 | 8 | 4 | 2 | 36 | 30 |
| Bo Baker Jr. (AAA) | 10 | 2 | 1 | 1 | 3 | 24 | 10 |
| Cy Cole (AAA) | 4 | 0 | 0 | 0 | 1 | 10 | 4 |
| Dan Dunn (BBB) | 16 | 12 | 9 | 2 | 1 | 30 | 20 |
| Ed Eads (BBB) | 14 | 6 | 5 | 3 | 5 | 30 | 16 |

A tenth game on the slate date gives Alan Able 30 minutes, 14 points, 2-of-4 free throws and 5 fouls. The scoreboard adds one AAA game that is absent from the state and one postponed BBB game. The vendor file lists "Bo Baker" (no suffix) under two teams and misspells Ed Eads.

### 5.2 Hand values against the jq output (all ran, all agree)

| Quantity | By hand | jq |
|---|---|---|
| League FTA / FGA | 30 / 64 = 0.46875 | 0.46875 |
| AAA `ft_allow_idx`, `ft_draw_idx` | (18/30)/0.46875 = 1.28; (12/34)/0.46875 = 0.7529 | 1.28; 0.752941 |
| Alan Able `ft_dep`, `pf36` | (8/30)/0.17 = 1.5686; 2.0 | 1.568627; 2 |
| Alan Able `usage_twin` | 28.4 / (36 × 44.28 / 14) = 0.2494 | 0.249423 |
| Alan Able `psa_shrunk`, `mean_pts_usage`, `umu` | 384.9/319.6 = 1.2043; 29.385; −0.0200 | 1.204318; 29.385357; −0.020026 |
| Alan Able leg flags (opponent BBB, iD 0.7529) | F1 only | F1 only |
| Bo Baker `pf36`; leg flags (BBB iO 1.28) | 4.5; F1, F3, F4 | 4.5; F1, F3, F4 |
| Ed Eads leg flags (opponent AAA, iD 1.28, `ft_dep` 1.84, `pf36` 6.0, AAA iO 0.75) | F2, F3 | F2, F3 |
| Alan Able `exp` | 8; 8 × 0.47 × (0.7529 − 1) = −0.9289; −0.6146 | 8; −0.9289; −0.6146 |
| Ed Eads `ft_pts_shift` | 5 × 0.47 × 0.28 = 0.658 | 0.658 |
| Alan Able `ctg` | age 2 days; gap 24.94 − 25.9 = −0.958 | 2; −0.9577 |
| Bo Baker vendor row | suffix fallback, team match, usage 15, `multi_row` | same |
| Ed Eads vendor row | not matched | `player_matched: false` |
| Missing games | AAA 1, BBB 0 (postponed game ignored) | 1, 0 |
| Statuses | OK, OK, LOW_MINUTES, PLAYER_OUT, OK, NO_HISTORY | same |
| Alan Able rungs (pmf 0.1 at 25, 0.8 at 30, 0.1 at 41) | 5–25 floor 1.0; 30 floor 0.9; 35, 40 ceiling 0.9; 45 ceiling 1.0; floors carry F1 | same |
| Post-mortem, Alan Able | −5.0, −3.4667, −1.2, −6.3333, sum −16; class shooting; foul trouble | same |
| AAA `team_ft_realised_idx` | (6/29)/0.46875 = 0.4414 | 0.4414 |

### 5.3 Guard tests that ran

- **No look-ahead.** The fixture's tenth game is dated on the cutoff and has very different numbers; the state at that cutoff is built from nine games (`games: 9`, `last_d: 2030-01-09`).
- **Vendor leak guard.** With the manifest captured nine hours after the forecast, all six rows have `ctg: null` and are otherwise identical to the run with the earlier manifest.
- **Never acts.** All 12 fixture rows and all 424 real rows have `promoted: false`, `action: "NONE"`, `leg_adjust_pp: 0`, `max_stake_change_usd: 0`. No row with a status other than `OK` carries rungs or leg flags.
- **Written before tip.** All 424 real rows were written at 6:39 AM PT on Dec 27; the first tip is 12:30 PM PT.
- **Post-mortem identity.** On the 36 real Dec 25 rows the four components sum to the points difference within 0.0001 (rounding to four decimals).

### 5.4 Parity with CLA-147 (ran)

Stage 2 at a Dec 21 cutoff against the CLA-147 leg table, 128 player-opponent pairs: maximum absolute difference **0** on `ft_dep`, `pf36`, `usage_twin`, `umu`, mean FTM, mean minutes, mean points, ln(iD), ln(iD last 10) and ln(iO). `usage_cv` differs by up to 0.0013 because the state rounds per-game usage to three decimals, as CLA-147's player-game table does, and its leg table did not. A second cutoff (Dec 25, 72 pairs) gives a maximum difference of 0 on the same fields.

### 5.5 Python tests (`test_ft_usage_shadow.py`, **not executed**)

The module (1,181 lines) and the test file (741 lines, 33 test methods) were written by a parallel fork of this session from the saved jq bodies while the main thread ran the backtests. I read the module's jq-compatibility helpers, the state builder and the consumer helpers, and the list of tests; I did not check every assertion line by line.

The 33 tests: 7 on helpers, 2 on stages 1 and 1b, 5 on stage 2, 12 on stage 3, 4 on stage 4, and 3 on the real extracts. They assert, with a numeric tolerance of 1e-9: each stage's output against its golden file in `tests/`; the hand values of section 5.2; the no-look-ahead guard (rewriting the settled tenth game must leave the state unchanged, and a game dated on the cutoff is excluded); the vendor leak guard; the never-acts invariants on every row; rungs only on `OK` rows; the post-mortem identity; a `ValueError` when the state cutoff differs from the settled date; the helper functions (jq-style rounding, name keys, Kalshi keys, ticker tokens, `leg_flags_for`, `usable`, `audit_note`); and three checks against the real extracts that skip themselves when those files are absent.

None of it has run. The fork made one attempt (`python3 -m unittest discover … -v`), which the runner refused, and did not retry. Until the tests run, the jq stages are the implementation and the Python port is a draft. Known places where a port can drift from jq, each covered by a test: jq rounds halves away from zero and Python's `round` does not; jq's `//` treats `false` like null; `group_by` sorts by key; jq prints a negative zero as `-0`.

Places where the port is known to differ from the jq, as reported by its author and not covered by a golden file:

| Case | jq | Python port |
|---|---|---|
| Stat name missing from an ESPN box header | stops with an error | reads the stat as 0 |
| Vendor row with null usage | stops with an error | returns a null usage gap |
| Number parsing | `tonumber` | a strict pattern that may reject a few forms jq accepts |
| State file without a league row | not tested | raises `ValueError` |
| Kalshi ticker player token | not in the five stage files; the Dec 26 join used a separate analysis pass (README) | strips a trailing PG/SG/SF/PF only when the token has no jersey number; this is the author's reading of the rule, with no golden file behind it |

The first two matter in production: the jq fails loudly on a malformed input and the port fails quietly. Before the port replaces the jq, change both to raise. The largest unverified risk is real-data parity of `build_state`: `test_real_state_parity_20261221` compares 426 rows against the jq output and has never run.

---

## 6. Shadow-output schema

### 6.1 Pre-game row, `cla237.nba10.v1`

One JSON object per line, one line per player in the production forecast file, 45 top-level keys. Suggested location if adopted: `data/shadow/nba10_ft_usage/<slate_date>.jsonl` (nothing was created there; today's file is `CLA-237_scripts/shadow_nba10_20261227.jsonl`).

| Key | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode`, `sport` | string | `cla237.nba10.v1`, `nba10_opp_ft_drawing_ctg_usage`, `shadow`, `NBA` |
| `generated_at_utc`, `forecast_generated_utc`, `tip_utc` | ISO time | When the row was written, when the forecast was built, tip |
| `slate_date`, `espn_event_id`, `team`, `opponent`, `home_away` | string | ESPN team codes |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key`, `player_key_nosuffix` | string | Lower-case letters only, with and without Jr./Sr./II/III/IV (Dabble join) |
| `kalshi_team`, `kalshi_player_key`, `kalshi_player_key_alt` | string | Kalshi three-letter team code; initial + all surname words; initial + last word (Kalshi ticker join) |
| `injury_status`, `injury_asof_utc`, `status` | string | Section 4.7 |
| `asof_last_game_date`, `asof_games` | string, int | The player's latest game in the state and games played |
| `state_cutoff`, `state_last_date` | string | Cutoff and newest game date in the state |
| `team_games_missing`, `opp_games_missing` | int or null | Scheduled games after the team's last state game and before the slate |
| `league_fta_per_fga` | number | `la` |
| `opp` | object or null | `team`, `n_games`, `last_game_date`, `ft_allow_idx`, `ft_allow_idx_l10`, `ft_draw_idx`, `ft_draw_idx_l10`, `band` |
| `own` | object or null | `n_games`, `last_game_date`, `ft_draw_idx`, `ft_allow_idx` |
| `game_ft_idx` | number or null | Section 4.1 |
| `player` | object or null | `n20` + the 13 fields of section 4.2 |
| `ctg` | object or null | Section 4.3 |
| `exp` | object or null | Section 4.4 |
| `prod` | object | `pts_mean`, `pts_sd`, `projected_minutes` from the forecast |
| `rungs` | array | Section 4.6: `market`, `k`, `region`, `side`, `prod_p`, `flags`, `bp87_refuses_no` |
| `leg_flags` | object or null | The four booleans of section 4.5 |
| `flags` | array of string | Section 4.7 |
| `applies_to` | array of string | `kalshi_nba_points_yes_prot`, `kalshi_nba_points_no`, `kalshi_nba_yes_prot_any_stat`, `dabble_nba_points`, `prebet_audit`, `post_mortem` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | bool, string, number, number | Always `false`, `"NONE"`, `0`, `0` |
| `notes` | string | Fixed text |

Example (real row, rungs trimmed):

```json
{"schema_version":"cla237.nba10.v1","mode":"shadow","slate_date":"2026-12-27","espn_event_id":"401910195",
 "tip_utc":"2026-12-27T20:30Z","team":"HOU","opponent":"OKC","home_away":"home",
 "player_id":"3037789","player_name":"Bogdan Bogdanovic","player_key":"bogdanbogdanovic",
 "kalshi_team":"HOU","kalshi_player_key":"BBOGDANOVIC","status":"OK",
 "asof_last_game_date":"2026-12-20","team_games_missing":1,"opp_games_missing":0,
 "opp":{"team":"OKC","n_games":22,"ft_allow_idx":0.8514,"ft_allow_idx_l10":0.8128,"ft_draw_idx":0.939,"band":"stingy"},
 "own":{"n_games":23,"ft_draw_idx":1.0758,"ft_allow_idx":0.923},"game_ft_idx":0.9473,
 "player":{"n20":20,"mean_min_l20":12.1,"mean_pts_l20":5.15,"mean_ftm_l20":0.6,"ft_dep":0.6853,"pf36":3.5702,
           "usage_twin":0.1554,"usage_cv":0.5637,"mean_pts_usage":4.7103,"umu":-0.0742},
 "ctg":{"snapshot_date":"2026-12-26","age_days":1,"garbage_time_filter_verified":false,"usage":14.4,
        "usage_gap_pts":1.1355,"opp_def_ft_rate":18.7,"opp_def_ft_rate_rank":2,"own_off_ft_rate":23.5},
 "exp":{"ftm_exp_base":0.5486,"ft_pts_shift":-0.0383,"pts_usage_gap":-0.4397},
 "rungs":[{"market":"player_points","k":10,"region":"ceiling","side":"no","prod_p":0.9095,"flags":[],"bp87_refuses_no":true}],
 "leg_flags":{"F1_stingy_ft_floor":true,"F2_soft_ft_ceiling":false,"F3_high_foul_points":false,"F4_foul_trouble_matchup":false},
 "flags":["FT_STINGY_OPP","FT_STALE_STATE"],"promoted":false,"action":"NONE","leg_adjust_pp":0,"max_stake_change_usd":0}
```

### 6.2 Post-mortem row, `cla237.nba10.pm.v1`

`slate_date`, `espn_event_id`, `team`, `opponent`, `player_id`, `player_name`, `player_key`; `pre` (window means, `ft_dep`, `pf36`, `usage_twin`, opponent indices and the four leg flags as they stood before the game); `act` (minutes, points, FGA, FTA, FTM, fouls); `team_ft_realised_idx`; `pm` (`pts_delta` and the four components); `foul_trouble`; `pm_class`. Fixture example: `"pm":{"pts_delta":-16,"minutes":-5,"ft_attempts":-3.4667,"ft_makes":-1.2,"shooting":-6.3333},"foul_trouble":true,"pm_class":"shooting"`.

### 6.3 How each consumer reads it

**Rules common to all three**

1. Use a row only if `schema_version == "cla237.nba10.v1"` and `status == "OK"`.
2. Drop a row whose `generated_at_utc` is not before `tip_utc`.
3. If `team_games_missing + opp_games_missing > 0`, treat the indices as stale: print them, do not log them toward the forward test.
4. While `promoted` is `false` the row is display and logging only. No probability, stake or leg list changes. Stake change: $0.
5. If a flag is ever promoted, its only permitted action is to **skip the leg and substitute a different player**.

**Kalshi parlay builder.** Join on `slate_date` + `kalshi_team` + `kalshi_player_key`; retry with `kalshi_player_key_alt`, then with a trailing `PG`/`SG`/`SF`/`PF` removed from the ticker token. This rule joined 251 of 253 unique Dec 26 legs. Call `leg_flags_for(row, market, side)` and store the result with the candidate. Protected Picks stay enabled on every parlay and *PROT stays mandatory on every YES player prop; the feed labels the protected ticker the same way as the plain one. If a safer ceiling rung is at its exposure cap, the builder switches to a different player; it does not move to a tighter rung, and no field in this feed suggests otherwise. `bp87_refuses_no` only repeats what the BP-87 gate already does.

**Dabble 16-leg builder.** Join on `slate_date` + `player_key`, falling back to `player_key_nosuffix`. All 210 distinct players in the 523 graded Dabble NBA legs match a player key in today's state. Only points-family lines read `F1` and `F3` (80 of the 523: 39 points, 34 points-rebounds-assists, 7 other points combinations); any YES-style "more" line reads `F4`. A slip is always exactly 16 legs; a promoted flag would swap the leg for a different player so the count stays 16.

**Pre-bet audit.** Print `audit_note(row)` for every candidate floor with a flag. A jq one-liner with the same content (saved in the README; the Python helper words the line slightly differently) ran on today's feed; first lines:

```
FT-audit 2026-12-27 Kevin Durant (HOU v OKC): opp allows 0.8514x league FTA rate [stingy], expected FT shift -0.4235 pts, pf36 1.6241, usage twin 25.4 vs CTG 24.0 (1d old), leg flags F1, STALE 1+0 games missing | shadow only, stake change 0 USD
FT-audit 2026-12-27 Alperen Sengun (HOU v OKC): opp allows 0.8514x league FTA rate [stingy], expected FT shift -0.3031 pts, pf36 3.5315, usage twin 26.3 vs CTG 28.7 (1d old), leg flags F1, STALE 1+0 games missing | shadow only, stake change 0 USD
```

The audit prints; it does not block.

---

## 7. Today's feed (Dec 27 slate, 12 games, 424 players)

| Item | Count |
|---|---|
| `status`: OK / PLAYER_OUT / NO_HISTORY / LOW_MINUTES | 235 / 72 / 68 / 49 |
| Rows with `FT_STALE_STATE` | 389 (20 of 24 teams have 1 to 3 games missing) |
| OK players with at least one floor rung | 111 |
| Floor rungs (production P ≥ 0.85) / of which `F1` / `F3` / `F4` | 158 / 52 / 11 / 2 |
| Floor rungs at production P ≥ 0.90 / of which `F1` | 120 / 36 |
| Ceiling rungs / of which `F2` / `F3` | 1,386 / 44 / 339 |
| Players labelled `FT_STINGY_OPP` / `FT_SOFT_OPP_FT_SCORER` / `FT_HIGH_FOUL` / `FT_FOUL_TROUBLE_MATCHUP` | 79 / 7 / 51 / 12 |
| `FT_LOW_SAMPLE` / `FT_TEAM_CHANGED` / `FT_USAGE_GAP` / `FT_VENDOR_STALE` | 43 / 1 / 11 / 0 |
| Rows with a vendor player match | 298 (2 with `multi_row`) |

**Twin against vendor on this slate.** `usage_twin` against CTG `Usage`: r = 0.955 on 227 OK players; mean gap +0.27 points, mean absolute gap 1.45 (291 matched rows). Opponent `ft_allow_idx` against CTG `DEFENSE: FT Rate`: r = 0.956 on 24 teams. Own `ft_draw_idx` against `OFFENSE: FT Rate`: r = 0.889. These match CLA-147's full-league figures (0.965, 0.958, 0.939). Of the 11 `FT_USAGE_GAP` rows, eight are bench players or short windows (under 22 minutes a game or 12 or fewer games). Three are regulars, and in each the twin sits 4 to 5 points below the vendor figure: Trae Young (23.0 against 27.4), Andrew Nembhard (19.5 against 23.6) and Draymond Green (11.5 against 16.1). I have not found the cause; the missing games in the window are the first thing to rule out.

The largest expected shifts on 90%+ floors today are Kevin Durant (−0.42 points), Nickeil Alexander-Walker (−0.36) and Alperen Sengun (−0.30). Against a floor cushion of 8 or more points these are not material, which is the point of section 10.

---

## 8. Walk-forward results on real Kalshi legs

Tracked legs from the CLA-053 panel as joined in CLA-147 (`legs147x.jsonl`), quote width under 5c, features present, 17 slate dates (Dec 3–25). "cp" is the production calibrated probability. Contrast = flagged minus unflagged of (hit − ask), in points, ± date-clustered standard error. Halves split at Dec 12.

### 8.1 Hit rate, ask, Brier and contrasts

| Flag and population | Flagged n | Hit | Ask | cp | Brier (ask) | Unflagged n | Hit | Ask | Brier (ask) | Contrast | First half | Second half |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1, points YES, 70c+ | 419 | 79.0 | 81.4 | 80.8 | 0.1632 | 655 | 80.0 | 81.6 | 0.1554 | −0.9 ± 1.9 | +1.7 ± 3.3 | −3.2 ± 2.6 |
| F1, points YES, 90c+ | 57 | 91.2 | 91.5 | 91.0 | 0.0797 | 101 | 85.1 | 91.8 | 0.1307 | +6.4 ± 6.1 | +5.4 ± 14.9 | +7.7 ± 4.6 |
| F2, points NO, 70c+ | 76 | 81.6 | 84.5 | 84.3 | 0.1496 | 1,832 | 84.6 | 85.4 | 0.1250 | −2.1 ± 3.9 | −10.5 ± 4.2 | +4.8 ± 3.5 |
| F3, points both sides, 70c+ | 522 | 83.5 | 84.7 | 84.3 | 0.1327 | 2,460 | 82.5 | 83.8 | 0.1387 | +0.1 ± 1.2 | 0.0 ± 2.2 | +0.1 ± 1.4 |
| F3, points both sides, 90c+ | 159 | 94.3 | 94.2 | 93.7 | 0.0538 | 672 | 90.5 | 92.8 | 0.0858 | +2.5 ± 1.5 | +1.0 ± 2.8 | +3.4 ± 1.8 |
| F4, all YES, 70c+ | 157 | 77.7 | 82.6 | 81.9 | 0.1668 | 4,014 | 82.5 | 83.1 | 0.1387 | −4.4 ± 2.8 | −11.1 ± 5.0 | −0.3 ± 2.3 |
| F4, all YES, 90c+ | 35 | 91.4 | 93.0 | 92.6 | 0.0796 | 976 | 91.7 | 92.5 | 0.0757 | −0.8 ± 3.6 | −2.0 ± 7.7 | −0.4 ± 4.2 |
| Placebo: F1 rule on rebounds + assists YES, 70c+ | 1,218 | 82.2 | 83.2 | 82.8 | 0.1405 | 1,879 | 83.9 | 83.8 | 0.1286 | −1.2 ± 1.5 | +0.4 ± 2.2 | −2.4 ± 1.9 |

Reading:

- **F1** is null at 70c+ and wrong-signed where we trade (90c+). The placebo markets show the same small negative (−1.2), so even the point estimate is a team-night effect, not a free-throw effect.
- **F3** is null at 70c+. At 90c+ high-foul players beat the ask by 2.5 points (z = 1.7), the opposite of a veto. CLA-146 rejected foul rate as a pre-game input; this agrees.
- **F4** shows −4.4 ± 2.8 at 70c+ (z = −1.6), carried entirely by the first half (−11.1) and absent in the second (−0.3) and at 90c+ (−0.8). It is the only cell worth watching forward, on 157 legs.
- **F2** flips sign between halves.
- The production calibrated probability and the ask have the same Brier score in every cell (differences of 0.0005 or less).

Seventeen clusters is few for a sandwich standard error, so the main contrasts were also bootstrapped by resampling whole dates (4,000 draws). 95% intervals: F1 at 70c+ −4.8 to +3.1; F1 at 90c+ −5.6 to +18.2; F3 at 90c+ −0.3 to +5.6; F4 at 70c+ −9.8 to +1.5 (94% of draws negative); F4 at 90c+ −8.9 to +7.5. Every interval contains zero.

### 8.2 Calibration by ask band (hit % against mean ask %)

| Ask band | F1 flagged, points YES | F1 unflagged | F3 flagged, points | F3 unflagged | F4 flagged, all YES | F4 unflagged |
|---|---|---|---|---|---|---|
| 0.70–0.80 | 74.7 vs 75.0 (170) | 71.7 vs 75.1 (279) | 76.8 vs 75.4 (151) | 72.9 vs 74.8 (780) | 70.0 vs 75.0 (60) | 73.8 vs 74.7 (1,414) |
| 0.80–0.90 | 79.2 vs 84.1 (192) | 86.5 vs 84.4 (275) | 80.2 vs 84.3 (212) | 84.6 vs 84.8 (1,008) | 77.4 vs 84.2 (62) | 84.5 vs 84.6 (1,624) |
| 0.90–0.95 | 90.6 vs 91.3 (53) | 84.5 vs 91.6 (97) | 95.4 vs 92.1 (87) | 89.1 vs 91.8 (523) | 92.3 vs 92.0 (26) | 90.7 vs 91.6 (783) |
| 0.95+ | 100 vs 95.0 (4) | 100 vs 95.5 (4) | 93.1 vs 96.6 (72) | 95.3 vs 96.1 (149) | 88.9 vs 96.0 (9) | 95.9 vs 96.0 (193) |

The F1 gap is not ordered across bands: flagged legs are better in 0.70–0.80, worse in 0.80–0.90, better in 0.90–0.95. CLA-147's rule 5 (ordered shape) fails on the back data.

### 8.3 Expanding walk-forward haircut

For each date with at least 100 flagged and 100 unflagged legs on earlier dates, flagged legs were re-priced at ask + (earlier flagged gap − earlier unflagged gap), and scored.

| Flag | Test legs | Test dates | Brier, ask | Brier, adjusted | Difference ± SE |
|---|---:|---:|---:|---:|---:|
| F1, points YES, 70c+ | 268 | 10 | 0.1799 | 0.1813 | +0.0014 ± 0.0012 |
| F3, points, 70c+ | 419 | 12 | 0.1321 | 0.1326 | +0.0005 ± 0.0003 |
| F3, points, 90c+ | 43 | 4 | 0.0458 | 0.0457 | −0.0001 ± 0.0007 |
| F4, all YES, 70c+ | 37 | 4 | 0.1434 | 0.1467 | +0.0033 ± 0.0054 |

No adjustment improves on the ask. Three of four make it worse. F1 at 90c+, F2 and F4 at 90c+ never reach 100 earlier flagged legs and cannot be scored this way yet.

### 8.3b Walk-forward logistic with all four flags

The stricter version of the same question. Model: logit(p) = logit(ask) + a + b1·F1 + b2·F2 + b3·F3 + b4·F4, each flag switched on only for the legs it applies to, ridge penalty 1 on the b terms, eight Newton steps. For each of the last 12 dates the model was fitted on all earlier dates and scored on that date. Population: 11,453 legs with ask 0.70–0.99 and width under 5c; 9,536 test legs. "Intercept only" is the same model without flags.

| Test legs | n | Hit | Mean ask | Brier, ask | Brier, intercept only | Brier, with flags | With flags − ask (± SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 9,536 | 84.1 | 84.7 | 0.12804 | 0.12808 | 0.12816 | +0.00012 ± 0.00008 |
| Any flag on | 841 | 82.3 | 83.8 | 0.14040 | 0.14039 | 0.14126 | +0.00086 ± 0.00076 |
| Ask ≥ 0.90 | 3,091 | 92.6 | 93.4 | 0.06800 | 0.06800 | 0.06805 | +0.00005 ± 0.00005 |
| Any flag on and ask ≥ 0.90 | 219 | 93.6 | 93.4 | 0.06044 | 0.06053 | 0.06127 | +0.00083 ± 0.00053 |
| F1 legs | 343 | 77.8 | 81.6 | 0.17003 | 0.16979 | 0.16946 | −0.00057 ± 0.00113 |
| F4 legs | 122 | 80.3 | 82.8 | 0.14820 | 0.14791 | 0.14998 | +0.00178 ± 0.00343 |

Log loss on all test legs: 0.41604 for the ask, 0.41640 with flags. Coefficients fitted on all 17 dates (log-odds): F1 −0.107, F2 −0.167, F3 −0.007, F4 −0.262. Every flag gets a negative in-sample coefficient and the model still loses to the raw ask out of sample in five of six rows; the one improvement (F1 legs) is half its standard error. Rule 6 of section 12.2 is not met by any flag.

### 8.4 Protected floors (*PROT), four dates, asks not width-filtered

| Split | Flagged n | Hit | Ask | Unflagged n | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|
| F1, *PROT points YES | 31 | 74.2 | 85.4 | 60 | 76.7 | 87.1 |
| F3, *PROT points YES | 10 | 90.0 | 83.1 | 81 | 74.1 | 87.0 |
| F4, *PROT YES, all stats | 14 | 92.9 | 90.2 | 337 | 84.9 | 88.9 |

Protected points floors under-hit the ask by about 11 points whether or not the opponent is stingy (contrast −0.8 points). The two foul flags point the "wrong" way on 10 and 14 legs. With four dates, one of them the known Dec 21 cluster, none of this is evidence; a clustered standard error on four clusters is not reliable and is not quoted.

### 8.5 Does usage stabilise floors?

Points YES legs at 90c+, split at the median usage twin (0.258): the high-usage half hit **83.5% of 79** against a 91.7% ask; the low-usage half hit **91.1% of 79** against 91.7%. The catalog's suggestion runs the wrong way on real legs (−7.6 ± 5.3 points, unclustered). CLA-147 found the same on its cuts. Usage is logged and used for nothing.

---

## 9. Dec 26: one date outside the CLA-147 panel

The CLA-147 flags and thresholds were fixed on Dec 26 using legs through Dec 25. Dec 26 graded legs (`leg_grades` rows, 253 unique points, rebounds and assists legs; 251 joined; 19 carry no ask) were scored with features from games before Dec 26.

| Flag and population | Flagged | Mean ask | Unflagged | Mean ask |
|---|---|---:|---|---:|
| F1, points YES (all 42 are *PROT) | 4 of 4 hit | 88.8 | 32 of 38 hit (84.2%) | 88.1 |
| F1, points YES, 90c+ | 2 of 2 | 90.5 | 14 of 15 | 93.0 |
| F2, points NO | 3 of 3 | 83.3 | 32 of 37 (86.5%) | 84.2 |
| F3, points, both sides | 9 of 10 | 86.6 | 62 of 72 (86.1%) | 86.4 |
| F4, all YES | 4 of 5 | 96.0 | 125 of 143 (87.4%) | 90.3 |
| Placebo: F1 rule on rebounds + assists YES | 12 of 15 (80.0%) | 91.9 | 81 of 91 (89.0%) | 91.3 |

Three caveats, each of which matters more than the counts. This is one date with a handful of flagged legs. The rows were not written before tip, and `leg_grades` carries no placement time, so this is an out-of-panel check, not the forward test of section 12. And every feature was 5 to 7 days stale: the newest game on disk for the players in these legs is Dec 21 (152 legs), Dec 20 (77) or Dec 19 (19). For what it is worth, no flag did harm: the on-topic flag went 4 for 4.

---

## 10. What the post-mortem split shows

Run on CLA-147's as-of player-game table: 1,935 player-games of 183 players averaging 24 or more minutes, opponents with 8 or more games, 35 dates (Nov 4 to Dec 25; halves split at Dec 4). A proxy floor is the largest multiple of 5 at or below 60% of the player's last-20 mean; 1,780 player-games have one, and it was cleared **91.8% ± 0.7** of the time, so it behaves like a 90% floor.

### 10.1 Why points floors miss

| Group | n | Shooting | Minutes | FT attempts | FT makes |
|---|---:|---:|---:|---:|---:|
| All below-mean games | 988 | 63.6% | 22.4% | 12.8% | 1.3% |
| Proxy-floor misses | 146 | **71.2%** (104) | **28.8%** (42) | **0** | **0** |
| — first half of dates | 70 | 77.1% | 22.9% | 0 | 0 |
| — second half | 76 | 65.8% | 34.2% | 0 | 0 |

Mean components in the 146 misses: shooting −6.5 points, minutes −3.0, free-throw attempts −1.0, free-throw makes −0.1. In 38.4% of misses the player logged under 75% of his usual minutes. Five or more fouls occurred in 8.2% of misses and 8.1% of all proxy floors: foul trouble is not over-represented.

Free throws are the largest single cause of a below-mean night about one time in eight, and of a floor miss never in this sample. A floor is lost to cold shooting or lost minutes.

### 10.2 Size of the opponent effect

| Opponent band | Proxy floors | Hit | Free-throw-attempt component (points) |
|---|---:|---:|---:|
| Stingy (iD < 0.95) | 700 | 90.0 ± 1.0 | −0.15 ± 0.07 |
| All others (iD ≥ 0.95) | 1,080 | 93.0 ± 0.8 | +0.04 ± 0.07 |
| — of which soft (iD ≥ 1.10) | 429 | 92.3 ± 1.2 | +0.34 ± 0.10 |

The opponent moves free-throw scoring in the expected direction by a few tenths of a point. The 3-point gap in proxy-floor hit rate between stingy and other opponents is far too large to come from 0.2 points of free throws. The stingy label is mostly a label for good teams. Across the 30 teams in today's state, `ft_allow_idx` correlates +0.40 with points allowed per field-goal attempt *excluding* free throws, +0.39 with points allowed per game and −0.45 with scoring margin. The 10 stingy teams allow 111.1 points a game with a +3.3 margin; the other 20 allow 114.0 with a −1.8 margin. The Kalshi ask already knows which teams those are: on real legs the same split is −0.9 ± 1.9, and reversed at 90c+. This is the mechanism behind CLA-147's box-score result (94.7% against 97.5%) failing on real legs.

### 10.3 Pass-through constant

Regressing each player's free-throw surprise (FTM minus his window rate at tonight's minutes) on `mean FTM × minutes ratio × (iD − 1)` gives **0.29 ± 0.16** (first half 0.40 ± 0.20, second half 0.14 ± 0.28). CLA-147's team-level estimate is 0.47. The feed keeps 0.47 for `ft_pts_shift` because that is the published specification; the player-level estimate says the displayed shift may be about 40% too large, and the weaker second half matches CLA-147's finding that team allowance persists less late in the sample. The field is display only either way.

---

## 11. Effect on each priority in the brief

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Stingy-opponent label does not separate good *PROT points floors from bad (74.2% vs 76.7%; Dec 26: 4 of 4 vs 32 of 38). The 11-point shortfall of protected points floors is unrelated to free throws | Label only. *PROT stays on every YES prop |
| Right-tail breakouts | Soft opponent × free-throw scorer adds 0.34 points on average; `F2` is null with a sign flip | Label only. BP-87 already refuses points NO below 35+ |
| Tail-total and spread boosters | `game_ft_idx` is carried per game; CLA-147 found no filter and nothing here reopens it | None |
| Dabble 16-leg accuracy | Keys match 210 of 210 graded Dabble NBA players; 80 of 523 graded legs are points-family | Label only; always 16 legs |
| Combo multiplier efficiency | No probability change, so no multiplier change | None |
| Pre-bet audit | One line per flagged floor with staleness and vendor age | Print |
| Post-mortem | 71% of floor misses are shooting, 29% minutes, 0% free throws | Add `pm_class` to the autopsy record |

For scale: were the F1 point estimate at 70c+ exactly true, a ticket holding one flagged leg would win 0.990 times as often as one holding an unflagged leg ((0.790/0.814)/(0.800/0.816)), about **$0.25 of expected return on a $25 ticket**. The interval on that contrast (−4.6 to +2.8 points) spans roughly −$1.40 to +$0.85. At 90c+, where the tickets are built, the estimate has the opposite sign.

---

## 12. Thresholds, promotion criteria and build order

### 12.1 Constants (all fixed; none tuned in this brief)

| Constant | Value | Source |
|---|---|---|
| Minimum player games / team games | 8 / 8 | CLA-147 |
| Player window / team recent window | 20 / 10 games | CLA-147 |
| Stingy / soft band | iD < 0.95 / iD ≥ 1.10 | CLA-147 |
| High free-throw dependence | `ft_dep` ≥ 1.3 | CLA-147 |
| High foul rate | `pf36` ≥ 4.0 | CLA-147 |
| Foul-drawing opponent | iO ≥ 1.05 | CLA-147 |
| Low minutes / low sample | mean < 12 minutes / window < 12 games | this brief (status only) |
| Floor / ceiling region | production P ≥ 0.85 / ≤ 0.15 | this brief (display only) |
| Pass-through | 0.47 | CLA-147 section 5.1 |
| Vendor stale / usage gap | > 7 days / ≥ 4 points | this brief (labels only) |
| Scoreable quote width | < 5c | CLA-125, CLA-147 |

### 12.2 Promotion criteria for a flag (CLA-147 section 11, unchanged)

A flag becomes a veto only if **all** of the following hold on rows written before tip from the first slate after the summary backfill, with quote width under 5c and `FT_STALE_STATE` absent:

1. **Sample.** F1: at least 1,200 flagged points YES legs at 70c+, at least 150 of them *PROT, on at least 30 slate dates.
2. **Effect.** Flagged minus unflagged (hit − ask) at or below −3.0 points, date-clustered z at or below −2.0.
3. **Stability.** Same sign in both halves of the forward dates, and at 90c+ taken alone.
4. **Placebo.** The same split on rebounds and assists YES legs inside ±1.5 points.
5. **Shape.** Gap ordered across bands (under 0.90, 0.90–0.95, 0.95–1.05, 1.05+).
6. **Forward value.** A walk-forward haircut (section 8.3 method) lowers Brier by at least 0.0002 with z at or below −2.

F3 and F4 use the same rules on their own populations. F2 and F4 retire after 60 days unless they meet rule 2. Any flag whose gap has the wrong sign after 600 flagged legs is dropped. On the back data F1 fails rules 2, 3, 5 and 6 and comes within the placebo band only because both are near zero.

If a flag is ever promoted, the single permitted action is to skip the leg and substitute a **different player**: never a tighter rung, never without *PROT, never with Protected Picks off, never a Dabble slip of other than 16 legs. Stake change stays $0 until a separate sizing review.

**What does not count as evidence:** anything computed with the Dec 26 vendor file joined to earlier games (the guard prevents it); comparisons against quotes 5c or wider; box-score hit rates without an ask; rows written after tip; rows with stale state.

### 12.3 Criteria for moving the prototype itself to a scheduled shadow job

1. `python3 -m unittest test_ft_usage_shadow -v` passes with no test weakened; the jq goldens are the reference.
2. The three real-extract tests pass (state parity at Dec 21, row counts, never-acts).
3. `data/raw/nba_v2/summary/` backfilled so that fewer than 10% of OK rows carry `FT_STALE_STATE` on a normal slate.
4. Fourteen consecutive slates with the feed written before the first tip and after the last injury refresh.
5. A dated CTG capture at least weekly, each with a manifest capture time; `FT_VENDOR_STALE` otherwise.

### 12.4 Build order

1. Run the Python tests; fix the port until they pass.
2. Backfill summaries for Nov 18–30, Dec 22–23, Dec 25 (three games) and Dec 26; rerun stage 1.
3. Schedule stage 2 and stage 3 after the morning forecast file and again after each injury refresh, passing every scoreboard file since the oldest team `last_d`.
4. Schedule stage 2 (cutoff = yesterday) and stage 4 after box scores settle; attach `pm_class` to autopsy rows by event id and player id.
5. Wire the audit print. Leave both builders untouched apart from logging `leg_flags`.
6. After 30 clean dates, score against section 12.2.

---

## 13. Limitations

- One partial season: 344 of roughly 466 games played through Dec 26 are on disk. "Last 20 games" means last 20 on disk.
- The Python port and its tests were not executed. Only the jq programs are verified.
- Real-leg results use tracked legs, not placed tickets, on 17 dates; protected legs on four dates. Dec 26 is one date with stale features and no placement times.
- Sections 8 to 10 re-use the legs CLA-147 used; apart from Dec 26 they are a re-scoring with new cuts, not new data. About 60 real-leg contrasts are shown; two first-half cells (F2 −10.5 ± 4.2, F4 −11.1 ± 5.0) exceed |z| = 2 and both vanish or reverse in the second half, which is what chance produces at this count.
- The proxy floor in section 10 is a box-score rung with no ask. It describes why floors miss; it is not evidence that any leg is mispriced.
- The post-mortem split is an accounting identity, not a causal model: a player who shoots badly may also be benched, and the split books that to minutes.
- The pass-through constant is 0.47 in the feed and 0.29 ± 0.16 at the player level.
- CTG's garbage-time filter setting is not recorded. The vendor block is labelled unverified, and no vendor field feeds a flag.
- The production pmf defines floor and ceiling regions; its own calibration is outside this brief.
- `team_games_missing` relies on scoreboard files being present for every date since each team's last game in the state.

---

## 14. Files and reproduction

Everything is under `research/claude_architect/reports/CLA-237_scripts/`; the README there lists each command as run, the analysis programs and the traps met.

| File | Content |
|---|---|
| `stage1_games.jq`, `stage1b_ctg.jq`, `stage2_state.jq`, `stage3_shadow.jq`, `stage4_postmortem.jq` | The programs that ran |
| `ft_usage_shadow.py`, `test_ft_usage_shadow.py` | Python port and tests, **unexecuted** |
| `g237.jsonl`, `ctg237_20261226.jsonl` | Stage 1 and 1b outputs |
| `state237_20261225.jsonl`, `state237_20261226.jsonl`, `state237_20261227.jsonl` | Stage 2 outputs |
| `shadow_nba10_20261227.jsonl` | Today's shadow feed (424 rows) |
| `postmortem_nba10_20261225.jsonl` | Post-mortem rows (36) |
| `fwd_dec26_raw.jsonl`, `fwd_dec26_legs.jsonl` | Dec 26 graded legs, raw and joined |
| `tests/` | Fixtures, goldens, parity state, cutoff files |
| `README.md` | Commands, field notes, traps |

No production file was edited, no daemon was touched, nothing was committed, and no bet, RFQ or order was created.
