# CLA-220 — Implementation prototype: time-to-throw vs opponent pressure (NFL-04)

**Date:** 2026-12-27 (PT) · **Author:** Claude Architect, Worker 8 · **Scope:** NFL only (one of the six core sports; the catalog item is NFL-04)
**Status:** research prototype, shadow only. No production code, gate, ticket, stake or daemon was touched. Stake impact: **$0**.
**Builds on:** CLA-130 (walk-forward validation of the same topic, 2026-12-26). Files: `research/claude_architect/reports/CLA-220_scripts/`.

Evidence labels: **[M]** measured in this session, **[C]** cited from an earlier report, **[P]** proposal.

---

## 1. Bottom line

1. **The prototype works and is saved beside this report.** It reads the nflverse weekly player files and the games file from disk, builds strictly-prior windows, and writes one shadow row per offence per game (schema `cla220.nfl04.v1`). It ran end to end today: 544 rows for the 2026 season and a 20-row slate file for the ten week-16 games that had not kicked off at 5:45 AM PT [M].
2. **The executed engine is jq, not Python.** Every `python3` call was refused in this runner. A standard-library Python port and a unittest file are saved, but they have **not been run**. Running those tests is the first follow-up.
3. **The output was checked three ways** [M]: all 456 played 2026 team-games match the CLA-130 feature table on every window sum; all 544 rows match an independently written earlier build to four decimals; 17 fixture assertions and 9 checks on the real output pass.
4. **One component earns a probability adjustment, and it is not the interaction.** The opposing quarterback's own sack rate improves defender "under 0.5 sacks" legs. Re-tested here as the prototype's exact shadow formula, expanding walk-forward 2023–2026: Brier 0.09698 → 0.09662 on 22,124 legs (week-clustered t = −3.2), and 0.03891 → 0.03880 on the 12,229 legs rated 90%+ (t = −2.9). It was better in all four test seasons, but the gain shrank every season and 2026 alone is t = −0.8 [M].
5. **The tag separates legs in the expected direction.** Among 90%+ sack-under legs, `RISK`-tagged legs hit 94.9% and the rest hit 96.4% [M].
6. **Time-to-throw × pressure itself still fails on quarterback legs.** `SLOW_VS_HEAT` on 90%+ quarterback floors: gap −1.4 points, z = −0.7, and the walk-forward shift makes Brier worse [M].
7. **One lead on receiver floors, not strong enough to act on.** 90%+ receiver floors tagged `SLOW_VS_HEAT` hit 89.6% against 93.0% predicted (412 legs; gap −4.1 points; z = −1.9; three of four seasons). The walk-forward shift is t = −0.8. Eight flag tests were run, so one at z = −1.9 is unremarkable. Log only [M].
8. **On real placed legs the tags joined cleanly and caught nothing.** They joined to 30 of 30 Dabble sack-under legs and 164 of 164 placed Kalshi NFL passing and receiving legs. All eight `RISK` Dabble legs won; the single Dabble miss was tagged `CLEAN`; none of the 22 Kalshi misses carried a tag [M].
9. **Recommendation: keep everything in shadow.** `promoted` is a constant `false`. The Dabble 16-leg builder takes no NFL legs today (`DABBLE_SPORTS = ('nba', 'nhl')`), so the one useful hook is dormant by design. No leg, rung, price, multiplier or stake changes.

---

## 2. What was built

| File (in `CLA-220_scripts/`) | Purpose | State |
|---|---|---|
| `stage_a_parse.jq` | Games CSV + weekly player CSVs → schedule, team-game sums, quarterback game rows | Executed inline |
| `stage_b_windows.jq` | Strictly-prior last-8 windows per offence per game; kickoff guard; stale-input guard | Executed inline |
| `stage_c_shadow.jq` | Features, tags, shadow row | Executed inline |
| `tests/assertions.jq` + two fixtures + two golden outputs | 17 unit-test examples with hand-derived expected values | Executed inline, 17 of 17 pass |
| `shadow_offence_2026.jsonl` | 544 shadow rows, every 2026 offence-game | Written |
| `shadow_slate_2026w16.jsonl` | 20 rows for today's and tomorrow's ten games | Written |
| `ttt_pressure_shadow.py` | Python port (csv, json, math, zoneinfo only) with consumer lookup helpers | **Not executed** |
| `test_ttt_pressure_shadow.py` | Same 17 cases, helper cases, parity against the jq goldens and against all 544 rows | **Not executed** |
| `bt1_sack_under.json`, `bt23_tag_tests.json` | Backtest outputs | Written |
| `README.md` | Run commands, column map, golden values, analysis programs, traps | Written |

The `.jq` files are copies of the programs that ran. The runner refuses `jq -f`, so the files themselves were not executed; the bodies were pasted inline.

### 2.1 Pipeline

```
nfl_games.csv ─┐
nfl_week_2025 ─┼─► A parse ─► {gm, tg, q} ─► B windows ─► C features + tags ─► shadow JSONL
nfl_week_2026 ─┘              272 games        544 rows        544 rows            (one row per offence per game)
                              1,026 team-games
                              92 quarterbacks
```

### 2.2 What "time to throw" is on disk

| Source | Readable here? | Usable as-of? |
|---|---|---|
| PFF `passing_summary.csv` `avg_time_to_throw` | Yes, one snapshot (2026-12-26) | No. A single season-to-date snapshot leaks later games into earlier ones [C: CLA-118, CLA-130] |
| NGS `ngs_passing.csv.gz` weekly `avg_time_to_throw` | No (gzip readers refused) [C: CLA-130] | Would be, once read |
| nflverse weekly box rows | Yes | Yes |

So `hold_z` in this prototype is the CLA-130 box-score **twin**, not the measured stat. Across 37 quarterbacks the twin tracks PFF time to throw at r = 0.76, and the defensive QB-hit rate tracks PFF pressure rate at 0.70; QB hits allowed track PFF line pressure at only 0.26 [C: CLA-130]. The twin is half carry share, so "slow hold" leans toward running quarterbacks.

---

## 3. Feature definitions (exact)

All windows are strictly prior: a game enters a window only if `t' < t` with `t = season × 100 + week`, and only from the current or previous season.

| Window | Rows | Size |
|---|---|---|
| `q` | Listed starter's games with 15+ attempts | Last 8; needs 6+ |
| `o` | Own offence's games | Last 8; needs 4+ |
| `d` | Games of offences that faced this defence | Last 8; needs 4+ |

Shrinkage is 150 dropbacks at the 2020–2021 league rate. Every constant below comes from 2020–2021 only [C: CLA-130].

```
qsk  = (q.sacks + 9.12)  / (q.att + q.sacks + 150)              qsk_z  = (qsk  − 0.05895) / 0.01335
qscr = (q.carries + 14.4) / (q.att + q.sacks + q.carries + 150)  qscr_z = (qscr − 0.09325) / 0.03903
adot = (q.air_yards + 1173) / (q.att + 150)                      adot_z = (adot − 7.885)   / 0.6032
hold_z = (0.5·qscr_z + 0.3·qsk_z + 0.2·adot_z − 0.000078) / 0.72381          quarterback hold-time twin

def_qbhit_z        = ((d.qb_hits + 22.5) / (d.att + d.sacks + 150) − 0.15009) / 0.01943    opponent pressure
def_sack_z         = ((d.sacks   + 9.12) / (d.att + d.sacks + 150) − 0.06024) / 0.01111
ol_qbhit_allowed_z = ((o.qb_hits_allowed + 22.5) / (o.att + o.sacks + 150) − 0.14815) / 0.02416   own line
ol_sack_allowed_z  = ((o.sacks + 9.12) / (o.att + o.sacks + 150) − 0.0589) / 0.01243

hxd = hold_z · def_qbhit_z                          the catalog interaction
txp = hxd + ol_qbhit_allowed_z                      interaction plus own line
mis = (hold_z + def_qbhit_z + ol_qbhit_allowed_z) / 1.732
```

Defensive counts are summed before dividing, as the catalog asks.

### 3.1 Tags and thresholds

| Tag | Rule | Attaches to | Evidence in §6 |
|---|---|---|---|
| `OPP_QB_SACK_RISK` | `qsk_z ≥ 1.0` or `hold_z ≥ 1.0` | Sack-under legs of defenders on the **defence** | Holds walk-forward |
| `OPP_QB_QUICK_CLEAN` | `qsk_z ≤ −0.5` and `hold_z ≤ −0.5` | Same | Holds walk-forward |
| `QB_SLOW_HOLD_CEIL` | `hold_z ≥ 1.0` | NO ceilings on the offence's quarterback | In-sample only |
| `SLOW_VS_HEAT` | `hold_z ≥ 0.5` and `def_qbhit_z ≥ 0.5` | YES floors on the offence's quarterback and receivers | Fails on QB; lead on receivers |
| `NO_LISTED_STARTER`, `NO_QB_HISTORY` | No starter id; fewer than 6 qualifying games | Whole row | Data guard |
| `THIN_DEFENCE_HISTORY`, `THIN_OFFENCE_HISTORY` | Fewer than 4 team games | Affected features omitted | Data guard |
| `STALE_INPUTS` | A scheduled earlier game of either team has no stat row | Whole row | Data guard |

`sack_under_tag` is `RISK`, `CLEAN`, `NEUTRAL` or `UNKNOWN` (no quarterback window).

### 3.2 Shadow log-odds delta for sack-under legs

```
sack_under_lo_delta = clip(0.0534 − 0.1459 · qsk_z, −0.5, +0.5)
p_shadow            = sigmoid(logit(p_base) + sack_under_lo_delta)
```

The two coefficients are an offset-logit fit on all 27,939 walk-forward legs, 2022–2026 [M]. The intercept matters: the mean `qsk_z` on those legs is +0.40 (sack rates have risen since 2020–2021), so a slope with no intercept would lower every leg. The delta is zero at `qsk_z = 0.37`. Worked example: a leg at 96.0% against a quarterback at `qsk_z = 2.0` gets delta −0.238 and a shadow probability of 95.0%.

The delta uses the sack rate only. A row can be `RISK` on `hold_z` alone and carry a near-zero delta. That is intended (§6.1, last table).

---

## 4. Shadow-output schema (`cla220.nfl04.v1`)

One JSON object per offence per game. Suggested path once scheduled: `research/claude_architect/shadow/cla220_nfl04_<season>w<week>.jsonl` [P] (not created by this brief).

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla220.nfl04.v1` |
| `generated_at_utc` | string | Build time. A consumer must reject a row whose `kickoff_utc` is not later |
| `sport`, `season`, `week`, `game_id` | string, int, int, string | nflverse ids |
| `espn_event_id`, `context_key` | string | `context_key` = `nfl:<espn_event_id>`, the key format the pre-bet audit uses for its context maps |
| `kalshi_teams` | string | Away code + home code as in the Kalshi game code (`JAX` → `JAC`, `LA` → `LAR`) |
| `kickoff_utc`, `kicked_off` | string, bool | From the games file (US Eastern converted) |
| `offence`, `defence`, `offence_is_home` | string, string, bool | nflverse codes |
| `starter_qb_id`, `starter_qb_name`, `starter_source` | string | Listed starter in the games file |
| `status` | string | `OK`, `NO_LISTED_STARTER`, `NO_QB_HISTORY`, `STALE_INPUTS`, `THIN_TEAM_HISTORY` |
| `feature_asof_t` | int | Latest `season × 100 + week` inside any window; always earlier than the game |
| `stale_inputs`, `missing_games` | bool, string[] | Earlier scheduled games with no stat row |
| `windows` | object | Raw sums: `qn qatt qsk qcar qpay on oatt osk oqha dn datt dsk dqha` |
| `features` | object | The z-scores and interactions of §3, four decimals; a key is absent when its window is thin |
| `tags` | string[] | §3.1 |
| `sack_under_tag`, `sack_under_lo_delta` | string, float or null | §3.1, §3.2 |
| `promoted`, `decision_used` | false, false | Constants while in shadow |

Example (real row, today's slate) [M]:

```json
{"schema_version":"cla220.nfl04.v1","generated_at_utc":"2026-12-27T13:45:00Z","sport":"NFL","season":2026,"week":16,
 "game_id":"2026_16_TB_ATL","espn_event_id":"401873146","context_key":"nfl:401873146","kalshi_teams":"TBATL",
 "kickoff_utc":"2026-12-27T18:00:00Z","kicked_off":false,"offence":"TB","defence":"ATL","offence_is_home":false,
 "starter_qb_id":"00-0034855","starter_qb_name":"Baker Mayfield","starter_source":"nflverse_games_file",
 "status":"OK","feature_asof_t":202615,"stale_inputs":false,"missing_games":[],
 "windows":{"qn":8,"qatt":287,"qsk":32,"qcar":26,"qpay":2195,"on":8,"oatt":234,"osk":24,"oqha":37,"dn":8,"datt":222,"dsk":12,"dqha":44},
 "features":{"qsk_z":2.1518,"qscr_z":-0.2981,"adot_z":-0.2949,"hold_z":0.6043,"def_qbhit_z":1.1882,"def_sack_z":-0.4716,
             "ol_qbhit_allowed_z":-0.0959,"ol_sack_allowed_z":1.7922,"hxd":0.7181,"txp":0.6222,"mis":0.9796},
 "tags":["OPP_QB_SACK_RISK","SLOW_VS_HEAT"],"sack_under_tag":"RISK","sack_under_lo_delta":-0.2605,
 "promoted":false,"decision_used":false}
```

### 4.1 How each consumer reads it

A consumer uses a row only when `kicked_off == false` and `status == "OK"`. Otherwise it logs the status and nothing else.

| Consumer | Join | Contract while `promoted = false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | `load_context` (line 736) keys its maps by `"{sport}:{espn_event_id}"`; `_lookup_game_state` (line 767) matches a leg by the away + home string of its Kalshi game code. Use `context_key` or `kalshi_teams`, then `offence` for quarterback and receiver legs or `defence` for defender legs | Print `status`, `tags` and `sack_under_tag` beside each NFL leg as context. Never changes a check status. Join proven on 164 of 164 placed Kalshi NFL legs [M] |
| **Kalshi parlay builder** | `kalshi_teams` plus the team code that starts the ticker's player segment | Copy `tags` into the leg metadata for the post-mortem. No change to leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays `*PROT` |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | `espn_event_id` + the defender's team = `defence`. Join proven on 30 of 30 real sack-under legs [M] | Dormant: line 65 sets `DABBLE_SPORTS = ('nba', 'nhl')` with the comment "NFL props off (CoS-028)". If NFL legs return, log `sack_under_tag` and `p_shadow` per sack-under leg. No leg is added or removed |

Line numbers are from the files as they stood at 5:39 AM PT today; other agents edit these files.

After promotion (§8), and only then [P]:

- A `RISK` sack-under leg is replaced by a **different player** facing a `NEUTRAL` or `CLEAN` offence. The slip stays at exactly 16 legs, filled from the builder's backups (`N_BACKUPS = 6`, line 80).
- Nothing here ever moves a ceiling to a tighter rung. If a safer ceiling rung is at its exposure cap, the builder switches player.
- No tag ever waives `*PROT` on a YES player prop.

### 4.2 Today's slate rows

Ten week-16 games had not kicked off at generation time [M]. Informational only.

| Offence (QB) vs defence | Status | `qsk_z` | `hold_z` | `def_qbhit_z` | `hxd` | Sack-under tag (for the defence's players) | Delta | Other tags |
|---|---|---:|---:|---:|---:|---|---:|---|
| TB (Mayfield) vs ATL | OK | 2.15 | 0.60 | 1.19 | 0.72 | RISK | −0.26 | SLOW_VS_HEAT |
| ATL (D. Jones) vs TB | OK | 0.91 | 0.34 | 0.31 | 0.11 | NEUTRAL | −0.08 | |
| CLE (Sanders) vs BAL | OK | 2.07 | 1.17 | 1.88 | 2.20 | RISK | −0.25 | QB_SLOW_HOLD_CEIL, SLOW_VS_HEAT |
| BAL (Brissett) vs CLE | OK | −0.39 | −0.61 | 1.26 | −0.77 | NEUTRAL | +0.11 | |
| LAC (Herbert) vs MIA | OK | 2.90 | 1.57 | 0.04 | 0.06 | RISK | −0.37 | QB_SLOW_HOLD_CEIL |
| MIA (McCord) vs LAC | NO_QB_HISTORY (5 games) | | | 0.05 | | UNKNOWN | | |
| ARI (Slovis) vs NO | NO_QB_HISTORY (2) | | | 0.83 | | UNKNOWN | | |
| NO (Rattler) vs ARI | OK | 1.54 | 0.92 | −0.66 | −0.61 | RISK | −0.17 | |
| NE (DeVito) vs NYJ | NO_QB_HISTORY (5) | | | 1.90 | | UNKNOWN | | |
| NYJ (G. Smith) vs NE | OK | 0.46 | −0.32 | 0.33 | −0.11 | NEUTRAL | −0.01 | |
| CAR (Young) vs PIT | OK | 0.88 | −0.87 | −1.05 | 0.92 | NEUTRAL | −0.08 | |
| PIT (Howard) vs CAR | NO_QB_HISTORY (0) | | | −1.25 | | UNKNOWN | | |
| TEN (Ward) vs LV | OK | 0.45 | 0.01 | −1.61 | −0.01 | NEUTRAL | −0.01 | |
| LV (Mendoza) vs TEN | NO_QB_HISTORY (5) | | | −1.34 | | UNKNOWN | | |
| SF (Purdy) vs KC | OK | 0.36 | 0.22 | 0.77 | 0.17 | NEUTRAL | 0.00 | |
| KC (Mahomes) vs SF | OK | −0.99 | −1.05 | 1.40 | −1.47 | CLEAN | +0.20 | |
| JAX (Lawrence) vs DAL | OK | −1.36 | −0.35 | 0.28 | −0.10 | NEUTRAL | +0.25 | |
| DAL (Prescott) vs JAX | OK | 0.10 | 0.88 | 0.09 | 0.08 | NEUTRAL | +0.04 | |
| NYG (McCarthy) vs DET | OK | 1.28 | 1.59 | 0.72 | 1.15 | RISK | −0.13 | QB_SLOW_HOLD_CEIL, SLOW_VS_HEAT |
| DET (Goff) vs NYG | OK | 0.12 | −0.10 | 1.41 | −0.14 | NEUTRAL | +0.04 | |

Five of twenty rows (25%) have no quarterback window, above the season rate of 15% (83 of 544 rows are `NO_QB_HISTORY`) [M]. A twin that needs six qualifying starts goes blind exactly when late-season replacements start.

---

## 5. Verification

| Check | Result [M] |
|---|---|
| Windows vs CLA-130 `tf.jsonl` (built by different code from the same files) | 456 of 456 played 2026 team-games equal on all 13 window sums and on the starter id |
| Windows and features vs an earlier independent CLA-220 build | 544 of 544 windows equal; largest feature difference 0 at four decimals on all nine features |
| Fixture assertions (hand-derived expectations) | 17 of 17 pass |
| Checks on the real 544-row output | 9 of 9 pass |
| Python port | Not run. Its test file asserts equality with the jq goldens on the fixtures and on all 544 rows |

The earlier build was left on disk by a session that stopped before writing its programs or a report. Its outputs were used as an independent reference and then replaced by this session's files.

### 5.1 Unit-test examples

Stage B (windows), fixture `tests/fixture_stage_a.json`:

| Test | What it proves | Expected |
|---|---|---|
| B1 | The game being predicted (60 attempts) and a 10-attempt game stay out of the quarterback window | 8 games, 240 attempts, 16 sacks, 24 carries, 1,920 air yards |
| B2 | Only the last 8 offence games count; a ninth-most-recent opponent with 50 QB hits drops out | QB hits allowed = 40 |
| B3 | A game two seasons back never counts, even when the window is short | 4 games, 131 attempts, 14 sacks, 27 QB hits |
| B4 | A quarterback with four games in the two-season span is thin | `qn` = 4 |
| B5 | A scheduled earlier game with no stat row sets the stale flag | `missing` = `["2026_09_DDD_XXX"]` |
| B6 | A blank starter id becomes null, not a lookup | `qid` null, empty windows |
| B7 | Defence window takes the last 8 offences faced | 8 games, 200 attempts, 8 sacks, 24 QB hits |
| B8 | 13:00 Eastern on 15 November is 18:00 UTC | `2026-11-15T18:00:00Z` |
| B9 | Kickoff guard | Week 9 game kicked off, week 10 game not |

Stage C (features and tags), fixture `tests/fixture_windows.jsonl`:

| Test | Window | Expected |
|---|---|---|
| C1 sack-prone passer | 240 att, 28 sacks, 20 carries, 1,900 air yards; defence 260 att, 16 sacks, 38 hits | `qsk_z` 2.236, `hold_z` 0.664, `def_qbhit_z` −0.415; tag `RISK`; delta −0.273; status `OK` |
| C2 quick, clean passer | 300 att, 6 sacks, 8 carries, 2,000 air yards | `qsk_z` −1.932, `hold_z` −1.979; tag `CLEAN`; delta +0.335 |
| C3 slow scrambler vs heat | 220 att, 18 sacks, 70 carries; defence 250 att, 25 sacks, 60 hits | `hold_z` 2.144, `def_qbhit_z` 2.266, `hxd` 4.857; three tags |
| C4 five qualifying games | `qn` = 5 | Status `NO_QB_HISTORY`; no quarterback features; delta null |
| C5 thin defence, stale inputs | `dn` = 3, gap flag set | Status `STALE_INPUTS`; no `def_qbhit_z`, no `hxd`, no `SLOW_VS_HEAT` |
| C6 | Every row | `promoted` and `decision_used` false |
| C7 | Every row | Delta inside ±0.5 |
| C8 | No event id | `context_key` null |

---

## 6. Walk-forward backtests

Design common to all: features use only games before the prediction week; models and coefficients are fitted on seasons before the test season; errors are clustered by season-week. Baselines are the CLA-130 box models (walk-forward themselves), **not market prices**. No historical Kalshi or Dabble quotes for these NFL legs are on disk.

### 6.1 Sack-under shadow delta (the prototype's one probability output) [M]

Legs: 27,939 defender under-0.5-sacks legs, 2022–2026 (`CLA-130_scripts/legs_df2.jsonl`). For each test season the delta's two coefficients are refitted on earlier seasons' out-of-sample legs, then applied.

| Fold (test season) | Training legs | Intercept `a` | Slope `b` per SD |
|---|---:|---:|---:|
| 2023 | 5,815 | +0.062 | −0.141 |
| 2024 | 11,306 | +0.036 | −0.152 |
| 2025 | 16,741 | +0.043 | −0.152 |
| 2026 | 22,935 | +0.044 | −0.148 |
| Frozen for forward use (all) | 27,939 | +0.053 | −0.146 |

The slope is stable across folds.

| Test season | Legs | Hit | Baseline p | Shadow p | Brier base | Brier shadow | Δ Brier | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 5,491 | 86.29% | 87.00% | 86.88% | 0.10068 | 0.10009 | −0.00059 | −2.59 |
| 2024 | 5,435 | 87.56% | 87.74% | 87.39% | 0.09651 | 0.09608 | −0.00043 | −1.59 |
| 2025 | 6,194 | 87.38% | 87.47% | 87.24% | 0.09600 | 0.09573 | −0.00027 | −1.39 |
| 2026 | 5,004 | 87.75% | 87.37% | 87.23% | 0.09463 | 0.09448 | −0.00015 | −0.76 |
| **All** | **22,124** | **87.24%** | **87.40%** | **87.18%** | **0.09698** | **0.09662** | **−0.00036** | **−3.25** |
| **Baseline p ≥ 0.90** | **12,229** | **95.88%** | **96.11%** | **96.01%** | **0.03891** | **0.03880** | **−0.00011** | **−2.91** |

82 season-weeks. Four of four seasons improve. **The improvement has shrunk in every successive season**, and 2026 on its own is not distinguishable from zero.

Tag cells, test seasons 2023–2026:

| Tag | All legs: n | Hit | Baseline p | Shadow p | 90%+ legs: n | Hit | Baseline p | Shadow p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `RISK` | 7,708 | 85.05% | 87.23% | 85.39% | 4,257 | 94.90% | 96.04% | 95.27% |
| `NEUTRAL` | 11,795 | 88.22% | 87.38% | 87.83% | 6,504 | 96.20% | 96.13% | 96.31% |
| `CLEAN` | 2,621 | 89.24% | 87.98% | 89.56% | 1,468 | 97.28% | 96.24% | 96.85% |

In the 90%+ zone the baseline gives all three groups about 96%; realised rates run from 94.9% to 97.3%, and the shadow probability follows them. `RISK` fires on 35% of legs.

`RISK` by season (all legs; hit minus baseline, points): 2023 −2.7, 2024 −1.8, 2025 −2.4, 2026 −1.8. `CLEAN`: +1.0, +1.1, +2.3, +0.9. The tag residuals are present in every season including 2026, even though the 2026 Brier gain is small.

By position group (all legs; n, hit, baseline, shadow):

| Group | `RISK` | `NEUTRAL` | `CLEAN` |
|---|---|---|---|
| DL | 1,887 · 71.7% · 74.9% · 71.5% | 2,970 · 77.3% · 75.4% · 76.2% | 649 · 79.0% · 76.8% · 79.8% |
| LB | 2,425 · 79.6% · 83.3% · 81.0% | 3,635 · 84.5% · 83.5% · 84.0% | 798 · 84.8% · 83.5% · 85.6% |
| DB | 3,396 · 96.4% · 96.9% · 96.3% | 5,190 · 97.0% · 97.0% · 97.1% | 1,174 · 97.9% · 97.2% · 97.6% |

The effect is largest for linemen and linebackers, whose legs sit below 90%. For defensive backs, the group that fills the 90%+ zone, the spread is about 1.5 points.

Calibration, test seasons 2023–2026, 2.5-point buckets from 80% up:

| Bucket | Shadow p: n | Hit | Mean p | Baseline p: n | Hit | Mean p |
|---|---:|---:|---:|---:|---:|---:|
| 0.800–0.825 | 945 | 79.3% | 81.3% | 886 | 81.0% | 81.3% |
| 0.825–0.850 | 1,189 | 84.1% | 83.8% | 1,286 | 82.3% | 83.8% |
| 0.850–0.875 | 1,422 | 85.2% | 86.3% | 1,366 | 85.7% | 86.2% |
| 0.875–0.900 | 1,714 | 88.2% | 88.8% | 1,834 | 88.0% | 88.7% |
| 0.900–0.925 | 1,953 | 91.1% | 91.3% | 2,284 | 91.8% | 91.6% |
| 0.925–0.950 | 1,474 | 93.9% | 93.5% | 989 | 93.0% | 93.3% |
| 0.950–0.975 | 2,844 | 96.3% | 96.7% | 1,955 | 95.3% | 96.4% |
| 0.975–1.000 | 5,943 | 97.8% | 98.0% | 7,001 | 97.8% | 97.9% |

The baseline's 0.95–0.975 bucket over-predicts by 1.0 point; the shadow version over-predicts by 0.4. Neither is badly calibrated.

Which half of the `RISK` rule carries it (all five seasons 2022–2026, 90%+ legs; n, hit, baseline):

| Cell | n | Hit | Baseline p | Hit − p |
|---|---:|---:|---:|---:|
| Sack rate ≥ 1 **and** hold ≥ 1 | 2,204 | 94.15% | 95.99% | −1.8 |
| Hold ≥ 1 only | 1,176 | 94.90% | 96.17% | −1.3 |
| Sack rate ≥ 1 only | 2,112 | 95.27% | 96.01% | −0.7 |
| Neutral | 8,292 | 96.09% | 96.11% | 0.0 |
| Clean | 1,956 | 97.44% | 96.18% | +1.3 |

Both halves under-hit, so the "or" rule stands. The opponent's pressure rate plays no part in any of this: it is the quarterback's own profile [C: CLA-130 found the pressure product makes the sack forecast worse].

### 6.2 Tags on quarterback and receiver legs rated 90%+ [M]

"Gap" is (hit − p) for flagged legs minus the same for the rest, in points, with a week-clustered z. "Walk-forward shift" refits a flag shift inside the zone on earlier seasons and scores the next; Δ Brier is against an intercept-only recalibration, so negative means the flag itself helps.

| Family × flag | Flagged n | Hit | p | Rest n | Hit | p | Gap | z | Walk-forward n | Δ Brier | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| QB floors × `SLOW_VS_HEAT` | 386 | 91.5% | 93.4% | 3,996 | 93.5% | 94.1% | −1.4 | −0.7 | 3,420 | +0.00012 | +1.3 |
| QB NO ceilings × `QB_SLOW_HOLD_CEIL` | 1,859 | 96.1% | 94.4% | 4,646 | 92.7% | 93.8% | +2.9 | +3.5 | 5,225 | −0.00017 | −1.4 |
| Receiver floors × `SLOW_VS_HEAT` | 412 | 89.6% | 93.0% | 3,489 | 94.1% | 93.5% | −4.1 | −1.9 | 2,823 | −0.00012 | −0.8 |
| Receiver floors × pressure only (`def_qbhit_z ≥ 0.5`) | 1,549 | 92.6% | 93.4% | 2,352 | 94.3% | 93.5% | −1.6 | −1.2 | 2,823 | −0.00008 | −0.6 |
| Receiver floors × slow only (`hold_z ≥ 0.5`) | 979 | 92.5% | 93.0% | 2,922 | 94.0% | 93.6% | −0.9 | −0.8 | 2,823 | +0.00001 | +0.7 |
| Receiver floors × pressure, not slow | 1,137 | 93.8% | 93.6% | 2,764 | 93.6% | 93.4% | 0.0 | 0.0 | 2,823 | +0.00007 | +1.3 |
| Receiver NO ceilings × `hold_z ≥ 1` | 2,874 | 95.3% | 95.7% | 9,814 | 95.6% | 95.8% | −0.2 | −0.3 | 9,389 | +0.00007 | +1.5 |
| Receiver NO ceilings × `SLOW_VS_HEAT` | 1,982 | 94.9% | 95.8% | 10,706 | 95.6% | 95.8% | −0.7 | −1.1 | 9,389 | 0.00000 | −0.2 |

QB legs span 2022–2026 (104 weeks); receiver legs 2023–2026 (70 weeks). Receiver floors are YES at 15/25/40 yards and 2/3/4 receptions; receiver NO ceilings are the NO side of 75+/100+ yards and 6+/8+ receptions.

Reading:

- **Quarterback floors:** the interaction does nothing. Flagged hit rates by season were 89.6%, 95.8%, 88.7%, 95.5%, 89.3%. Reject as a veto.
- **Quarterback NO ceilings:** the in-sample gap is large, yet the walk-forward gain is t = −1.4 and 2026 went the other way (flagged 94.2% against 94.6% predicted). Same reading as CLA-130. Shadow only.
- **Receiver floors:** this is the only place the catalog's interaction shows up as an interaction. Slow-but-not-pressured receivers hit about 94.7% against 93.1% (567 legs, by subtraction), pressured-but-not-slow 93.8% against 93.6%, and the both cell 89.6% against 93.0%. By season the both cell hit 89.3% (131 legs), 93.4% (122), 88.0% (92), 85.1% (67). The walk-forward shift brings the flagged probability to 90.1% against a realised 89.7%, but the Brier gain is t = −0.8. Among eight flag tests, at least one at |z| ≥ 1.9 turns up by chance about 40% of the time. **Log it; do not act on it.**
- **Receiver NO ceilings:** nothing.

### 6.3 Tail totals and alternate spreads

Not re-run. CLA-130 found the game-level versions made 15 of 16 tail classes worse [C]. The prototype emits no game-level tag, and the booster builder has no reason to read this file.

### 6.4 Replay on real legs [M]

**Dabble sack-under legs.** 30 unique legs in six 16-leg slips, 15–25 November. All 30 joined on event id and team; all 30 graded from box rows; 29 hit. Their stored probability is an estimate labelled `p_est` (0.853 to 0.917, mean 0.892); the Dabble decimals were 1.10 to 1.18.

| Shadow tag | Legs | Hits |
|---|---:|---:|
| `CLEAN` | 12 | 11 |
| `NEUTRAL` | 7 | 7 |
| `RISK` | 8 | 8 |
| `UNKNOWN` (no quarterback window) | 3 | 3 |

A `RISK` veto would have swapped out eight winning legs and kept the one loser (a `CLEAN` leg: Minnesota's Elijah Williams, who recorded a sack against Jordan Love). At a true 1.5-point difference, thirty legs cannot show anything either way. The table is here as a working join and an honest scoreboard, not as evidence.

**Kalshi NFL passing and receiving legs.** 164 unique placed legs (ticker + side), 14–25 December, from five games. All 164 joined; 142 hit (86.6%).

| Slice | Legs | Hits |
|---|---:|---:|
| Row status `OK` | 135 | 118 (87.4%) |
| Row status `NO_QB_HISTORY` | 29 | 24 (82.8%) |
| Tagged `SLOW_VS_HEAT` (same seven legs also `QB_SLOW_HOLD_CEIL`; two games) | 7 | 7 |
| Misses carrying any quarterback or receiver tag | 0 of 22 | |
| `*PROT` YES legs (all families) | 41 | 28 (68.3%) |

The tags would have prevented none of the 22 misses. Five games is one weekend's worth of dependence, so none of these rates is a finding. The `*PROT` YES line is noted because it is far below the 90%+ those legs are meant to carry; the ledger rows hold no ask for them, so it cannot be priced here. It fits the earlier finding that `*PROT` YES legs need 96c or better [C: CLA-210].

---

## 7. Impact on the brief's priorities

| Priority | What the prototype changes | Evidence |
|---|---|---|
| Protected star floors (`*PROT`) | Nothing. `SLOW_VS_HEAT` is logged on quarterback and receiver YES floors | QB floors z = −0.7; receiver floors z = −1.9, walk-forward t = −0.8 |
| Right-tail breakouts | Nothing | Null at 75+/100+ yards and 6+/8+ receptions [C: CLA-130] |
| NO ceilings | Nothing. `QB_SLOW_HOLD_CEIL` is logged. A capped rung still means a different player, never a tighter rung | Walk-forward t = −1.4; reversed in 2026 |
| Independent tail-total and spread boosters | Nothing; no game-level field is emitted | 15 of 16 classes worse [C] |
| Dabble 16-leg accuracy | A calibrated shadow probability and a three-way tag for sack-under legs. Dormant while the builder excludes NFL | Walk-forward t = −3.2 (all), −2.9 (90%+); 94.9% vs 96.4% |
| Combo multiplier efficiency | Nothing. No Kalshi leg probability moves, so no multiplier or quote comparison changes | — |
| Pre-bet and post-mortem auditing | A joinable row per offence with status and tags; join keys proven on 194 real legs | §6.4 |

Size of the one real effect: swapping a `RISK` sack-under leg for an unflagged one is worth about 1.5 points on that leg (94.9% → 96.4%). On a 16-leg slip with two such swaps the slip's win probability rises by a factor of about 1.03. It is a small edge on a dormant leg family.

---

## 8. Promotion criteria [P]

Nothing is promoted by this brief. Each gate is binding.

| Item | Gate | Pass condition | If it fails |
|---|---|---|---|
| The prototype itself | **G0 engineering** | `python3 -m unittest …/test_ttt_pressure_shadow.py` passes where Python runs, including the 544-row parity case. Shadow file written before the first kickoff of two consecutive slates with zero `STALE_INPUTS` rows among that week's games | Fix the port; the jq files remain the reference |
| Sack-under tag and delta (Dabble) | **G1 replay** | Against the probability the builder would actually use, on 3,000+ past defender-games rated 0.85+: flagged legs under-hit matched unflagged legs by 1.0 point or more; week-clustered z ≤ −2.5; negative in at least 4 of 5 seasons; the delta lowers Brier at t ≤ −2; **and the most recent season's Δ Brier is not positive** | Keep the tag for audit only |
| | G2 forward | Tags logged before lock on every real sack-under leg; after 150 graded legs the flagged hit rate is not above the unflagged rate. This is a no-reversal check only: at 95% against 96.4%, 150 legs cannot confirm the effect | Hold |
| | G3 guard | A vetoed leg is replaced by a different player; the slip stays at exactly 16 legs; no rung is tightened | — |
| | G4 owner | An explicit decision to re-enable NFL legs in the Dabble builder (off since CoS-028) | Stays dormant |
| `QB_SLOW_HOLD_CEIL` | G5 | Walk-forward shift reaches t ≤ −2 with 2027 added and 2027 itself not adverse; and 200+ real Kalshi NO-ceiling quotes under 5c wide show flagged legs hitting 1 point or more above ask | Drop after the 2027 season |
| `SLOW_VS_HEAT` on receiver floors | G6 | Gap z ≤ −2.5 on 600+ flagged legs (412 now; about 100 a season, so not before the 2028 season) and walk-forward shift t ≤ −2 | Drop if not met after the 2028 season |
| `SLOW_VS_HEAT` on quarterback floors | — | Rejected now (z = −0.7; walk-forward worse) | Tag stays in the row for the receiver test only |
| True time to throw | G7 | NGS weekly `avg_time_to_throw` read as-of and substituted for `hold_z`; all of §6 rerun | The twin stays; CLA-130 expects no reversal on QB legs |

On G1: the 30 real sack-under legs carry a `p_est` between 0.853 and 0.917. Where that estimate comes from was not traced in this brief, and no history of Dabble NFL sack prices is on disk beyond those legs (the board archive ends 14 November [C: CLA-055 notes]). G1 therefore needs either a forward price log or an explicit decision to accept the box baseline of §6.1 as the replay model.

---

## 9. Limitations

- **Twin, not the stat.** Weekly time to throw could not be read. Half of `hold_z` is quarterback carry share.
- **Box baselines, not prices.** Every Brier figure is against a box model. On real legs the ask has out-predicted box models before [C: CLA-102]. The sack-under result could be already priced.
- **Decay.** The sack-under gain fell from −0.00059 (2023) to −0.00015 (2026). The tag residuals did not fade, so this may be the baseline's level improving rather than the signal dying, but it is the main reason for the recency clause in G1.
- **Stale z constants.** Means and SDs are from 2020–2021. Mean `qsk_z` on 2022–2026 legs is +0.40, so the `RISK` rule fires on 35% of legs, more often than its thresholds suggest. The thresholds were tested as they stand; the delta's intercept absorbs the shift.
- **Listed starter.** For played games the games file holds the actual starter, which the backtest therefore knows. Live, a late change needs a re-run with the corrected id; the Python port takes the id from the same file and has no override yet.
- **No window for new starters.** 15% of 2026 rows are `NO_QB_HISTORY`, concentrated on exactly the rookies and replacements where a quarterback read would matter most.
- **Python port unexecuted.** It was written against the jq reference line by line and uses only the standard library, but it has never run.
- **Multiple testing.** §6.2 ran eight flag tests; CLA-130 ran 212 add-on tests on the same legs. Nothing in §6.2 survives a correction.
- **Real-leg samples are tiny.** Thirty Dabble legs and five Kalshi games.
- **Kalshi team codes.** Two code differences are mapped (`JAX`, `LA`). They covered all 164 placed legs, which involved ten teams; other teams' codes are unverified.

---

## 10. Next steps [P]

| # | Ticket | Size | Depends on |
|---|---|---|---|
| T1 | Run `test_ttt_pressure_shadow.py` in an environment where Python runs; fix any difference from the jq goldens | Small | — |
| T2 | Schedule the build after each nflverse refresh and again 90 minutes before the first kickoff; write the dated shadow file; no consumer reads it yet | Small | T1 |
| T3 | Pre-bet audit: attach `status`, `tags`, `sack_under_tag` to NFL legs via `context_key` / `kalshi_teams`; context only, no check status change | Small | T2 |
| T4 | Post-mortem: for each missed NFL leg record tag presence; compare with base rates (`RISK` 35% of 90%+ sack-under legs; `SLOW_VS_HEAT` 8.8% of QB floors and 10.6% of receiver floors; `QB_SLOW_HOLD_CEIL` 28.6% of QB ceilings) | Small | T2 |
| T5 | Add a starter override (`TEAM=QB_ID`) to the Python CLI and a test for it | Small | T1 |
| T6 | Start a forward log of Dabble NFL sack-under prices so G1 has something to replay against | Medium | Owner decision G4 |
| T7 | NGS weekly time to throw: read, build as-of, rerun §6 (gate G7) | Medium | A runner that reads gzip |

Standing rules are unchanged by anything here: Protected Picks on for every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, a capped ceiling rung means a different player, stakes in dollars ($0 moved by this brief).

---

## Appendix A. Reference pseudocode

```
A. parse
   for each weekly player row (previous + current season):
       team_game[game, team] += attempts, sacks_suffered, def_qb_hits, def_sacks
       if position == QB and attempts > 0: qb_rows[player] += {t, attempts, sacks, carries, air_yards}
   schedule = games-file rows for the season (ids, kickoff, listed starters)

B. windows, for each scheduled game and each side (offence O, defence D, starter Q), t = season*100 + week
   prior(r) = r.t < t and r.season >= season - 1
   o = last 8 of team_game[*, O] where prior          (QB hits allowed = opponent's def_qb_hits that game)
   d = last 8 of team_game rows whose opponent is D where prior
   q = last 8 of qb_rows[Q] where prior and attempts >= 15
   stale = any earlier scheduled game of O or D has no team_game row
   kicked_off = kickoff_utc <= generated_at

C. row
   quarterback features if Q listed and len(q) >= 6; defence features if len(d) >= 4; offence features if len(o) >= 4
   tags and status per section 3.1; delta per section 3.2
   promoted = false; decision_used = false
```

## Appendix B. Sources

- Inputs read: `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv`, `…/nfl_week_2026.csv`, `data/raw/nfl_week_2025.csv`.
- Leg files: `CLA-130_scripts/legs_df2.jsonl`, `legs_qb.jsonl`, `legs_rc.jsonl`, `def.jsonl`, `tf.jsonl`.
- Real legs: `CLA-088_scripts/legs_u.jsonl` (Dabble), `research/loss_autopsy/legs_all.jsonl` (Kalshi).
- Consumer code read, not edited: `research/preflight/prebet_audit.py` (lines 736–781), `research/dabble_tracking/build_dabble16_v2.py` (lines 64–80).
- Catalog: `research/discovery/niche_micro_stats_catalog.md`, row NFL-04.
- Prior reports: CLA-130 (this topic's validation), CLA-118 (snapshot leak), CLA-102 (ask vs box model), CLA-210 (`*PROT` YES band).
- No SQLite database, `-wal` or `-shm` file was opened. No web source was used.
