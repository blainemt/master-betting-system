# CLA-320 scripts: leg-selection rules for the 8+ defender box rate

Written December 27, 2026 (PT) by the packaging fork of the CLA-320 run. Research and shadow only. Read-only against repo files; no database was opened, nothing was placed, no production file was touched.

`R` below stands for `/workspace/master-betting/research/claude_architect/reports`.

## What ran and what did not

- **Ran:** every `.jq` program here, as a single-line inline `jq` program (the runner refuses `jq -f`, so a saved body is executed by pasting it).
- **Did not run:** `cla320_leg_rules.py` and `test_cla320_leg_rules.py`. `python3 -c` was refused in this runner. The jq outputs are the reference for both.
- The `.jq` files were typed from the programs in the session, then each body was pasted again to produce the `.jsonl` beside it. The copy is checked by output only: every re-run matched the values the main thread saw (section "Re-run check").

## Files

| File | Content |
|---|---|
| `a1_floor_pools_box_flag.jq` / `.jsonl` | Rushing floor pools at 0.75, 0.80, 0.85, 0.90 (tightest qualifying rung per player-game) by box flag (`d8z`, `p8z`; cuts ±0.45), week-clustered contrast against the rest. 24 rows |
| `a1b_floor_rung_split.jq` / `.jsonl` | Same floors split by rung (40 and under, 50 and over). 6 rows |
| `a2_rush_pair_corr.jq` / `.jsonl` | Residual pair correlations among rushing legs: same player (SP), same team (ST), opposing teams (OT); families F floor, C NO ceiling, B 100+ breakout, M rung 50. 26 rows |
| `a3_rush_vs_game_legs.jq` / `.jsonl` | Rushing legs against own-team win (W), cover (CV), NO Over at close +10 / +17 (TN10, TN17), NO Under at close −17 (TU17); all / favourite / underdog. 60 rows |
| `a3b_floor_vs_side.jq` / `.jsonl` | Floors at 0.75 (F), 0.85 (F85), 0.90 (F90) and breakouts against W, AP (opponent does not win by 10+) and AN (own team does not win by 10+). 36 rows |
| `a4_pass_floor_box_flag.jq` / `.jsonl` | Passing floors (QB, receivers) by the opposing defence's box flag. 6 rows |
| `a5_flag_cells_by_season.jq` / `.jsonl` | B100, M50, C90, C97 by flag and season. 36 rows |
| `a5b_flag_contrasts.jq` / `.jsonl` | Same classes, flag against rest, symmetric ±0.45 cut. 8 rows |
| `a5c_flag_contrasts_feed_cut.jq` / `.jsonl` | B100, M50, C97 at the CLA-225 feed cuts (light ≤ −0.45, heavy ≥ +0.35), with seasons. 6 rows |
| `a6_rush_vs_pass_floors.jq` / `.jsonl` | Rushing floors against same-game passing floors (completions, pass yards, receptions, receiving yards), same team and opposing team. 8 rows |
| `stage_tagger.jq` | Tagger v1 exactly as first run. Kept for the record; do not use (defects below) |
| `shadow_d27_all.jsonl` | v1 output on the Dec 27 legs (19 leg rows, 20 ticket rows, 1 slate row) |
| `stage_tagger_v2.jq` | **Reference tagger.** v1 plus defect fixes plus the spread-side fields |
| `shadow_d27_all_v2.jsonl` | v2 output on the Dec 27 legs: the published shadow output |
| `shadow_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl`, `shadow_slate_2026-12-27.jsonl` | `shadow_d27_all_v2.jsonl` split by schema (19 / 20 / 1 rows) |
| `fixtures/fx_*.jsonl` | Seven constructed inputs |
| `fixtures/expected_fx_*.jsonl` | v2 output per fixture (the test reference) |
| `fixtures/v1_on_fixtures.jsonl`, `fixtures/v2_on_fixtures.jsonl` | Both taggers over all seven fixtures in one call; each row carries `fx`, and a crash is recorded as `{fx, error}` |
| `cla320_leg_rules.py`, `test_cla320_leg_rules.py` | Unexecuted Python port of v2 and its unittest file (25 tests) |

## Inputs

| Program | Input files (in argument order) |
|---|---|
| a1, a1b, a5, a5b, a5c | `R/CLA-225_scripts/legs225c.jsonl` |
| a2 | `R/CLA-135_scripts/legs135.jsonl` |
| a3, a3b | `R/CLA-081_scripts/gm.jsonl`, `R/CLA-135_scripts/legs135.jsonl` |
| a4 | `R/CLA-225_scripts/legs225c.jsonl`, `R/CLA-313_scripts/panel.jsonl` |
| a6 | `R/CLA-135_scripts/legs135.jsonl`, `R/CLA-313_scripts/panel.jsonl` |
| tagger | `R/CLA-313_scripts/shadow_legs_2026-12-27.jsonl`, `R/CLA-313_scripts/shadow_tickets_2026-12-27.jsonl`, `R/CLA-225_scripts/shadow_nfl09_upcoming_final.jsonl` |

The Dec 27 inputs are pre-bet rows (asks, stored model probabilities, stakes). They hold no outcomes, so the holdout on games from December 27 onward is untouched.

## How to run

Analysis programs and the tagger are slurp programs:

```
jq -s -c '<body of file.jq on one line>' <input files> > <output>.jsonl
```

The fixture runs wrap the tagger body so one call covers several slates and records a crash instead of stopping:

```
jq -n -c '[inputs | . + {fxf: (input_filename | split("/") | last)}] | group_by(.fxf)[] | (.[0].fxf) as $fx | try ((<tagger body>) | . + {fx: $fx}) catch {fx: $fx, error: .}' fixtures/fx_main.jsonl fixtures/fx_d1_empty_slate.jsonl ... > fixtures/v2_on_fixtures.jsonl
```

`expected_<fixture>.jsonl` is that file filtered on `fx` with the `fx` field deleted. Name each fixture file in full: a glob as a jq argument is refused in the runner.

Python (not run here): `python3 cla320_leg_rules.py --legs L.jsonl --tickets T.jsonl --box B.jsonl --out out.jsonl`; tests with `python3 -m unittest test_cla320_leg_rules -v` from this folder.

## Golden values

- **a1:** floor 0.85, `d8z` light: n 236, hit 0.9237, rated 0.8998, against rest +0.0399 (SE 0.0285). Floor 0.90, heavy: n 91, hit 0.9011, rated 0.9259, −0.0179 (0.0367). No cell reaches |z| 2.
- **a1b:** rung 40 and under, light: n 322, +0.0425 (0.0242). Rung 50 and over: 35 / 21 / 20 legs, too few to read.
- **a2:** OT_FF 883 pairs, r −0.0903 (0.0282), both hit 0.6693 against 0.6812 expected. ST_FF 107 pairs, r +0.0204 (0.1038). ST_MM −0.0242 (0.0174). OT_MM −0.0743 (0.0138). SP_FM +0.5871. SP_CF −0.1095. SP_BC −0.546.
- **a3:** floor against own win, all: n 2,206, r +0.1999 (0.0213), hit 0.903 if won, 0.7434 if lost. Floor against TN17: r +0.0077 (0.021). Breakout against own win: r +0.1488 (0.0144), 0.1376 against 0.0468. Breakout against TN17: −0.0538 (0.0146). NO ceiling against own win: −0.1253 (0.015).
- **a3b:** F85 all: n 1,462, hit 0.9049, rated 0.9005; AP r +0.1548 (0.0333), 0.9292 if AP hit, 0.8 if not; AN r −0.0819 (0.0211), 0.8874 against 0.9584. F85 favourite side: n 679, hit 0.9234, rated 0.9001. F85 underdog side: n 441, hit 0.8685, rated 0.9005. F90 underdog side: n 239, hit 0.8912, rated 0.9298.
- **a4:** QB floors, heavy: n 349, +0.0097 (0.0201); light: n 534, −0.0166 (0.0151). Receivers, heavy: n 773, +0.0082 (0.0146).
- **a5:** B100 heavy by season: 0.053 / 0.0818 / 0.0678 against about 0.105 rated. B100 light: 0.0611 / 0.1506 / 0.1107. M50 light: 0.4105 / 0.4633 / 0.4706 against about 0.40 rated.
- **a5b (±0.45):** B100 heavy n 468, hit 0.0684, rated 0.1047, residual −0.0363 (0.0103). M50 light n 777, +0.0489 (0.0136). M50 heavy −0.0317 (0.0232). C97 light −0.0127 (0.0094).
- **a5c (heavy ≥ 0.35):** B100 heavy n 517, hit 0.0851, rated 0.105, residual −0.0199 (0.0106). M50 heavy n 517, against rest −0.0644 (0.0225).
- **a6:** same team: completions −0.031 (0.0238), pass yards +0.0105 (0.0281), receptions −0.0227 (0.0148), receiving yards −0.0349 (0.0198). Opposing team: −0.0138, +0.0105, −0.0164, −0.0298.
- **Tagger v2, Dec 27:** 40 rows. 19 rushing ticket-legs on 8 of 20 tickets; slate stake $53.9128; box feed `DARK`. Units: `LVAJEANTY2` 5 tickets, $12.2491, 22.72% of dollars; `SFCMCCAFFREY23` 4, $9.8291; `SFKBLACK26` 4, $9.7387; `TENTPOLLARD20` 3, $7.3187; `LVMWASHINGTON4` 3, $7.2809. Side links: 10 aligned, 2 opposed, 7 none. `RUSH_FLOOR_DOG_SIDE`: the three `TENTPOLLARD20` rows (tickets `D27_PROT_A_1000X`, `D27_PROT_A_500X`, `D27_PROT_B_250X`; `team_fav_pts` −3); every SF and LV rusher carries +3 and `fav`. `n_dog_side_floors` is 1 on those three tickets and 0 elsewhere. `MODEL_P_BELOW_85` on 10 of 19 ticket-legs.

## Re-run check

Every saved body was pasted and re-run. `a3b` is byte-identical to the file the main thread wrote. For the other nine, all printed fields of all rows (counts, hit rates, correlations, standard errors) equal the values in the session. No mismatch.

On Dec 27, v2 with the four new fields and the new tag removed is byte-identical to v1 (`shadow_d27_all.jsonl`): none of the v1 defects is triggered by that slate.

## Tagger v2: what changed from v1

Additions requested by the main thread:

1. The box lookup keeps `team_fav_pts` (the feed carries it even when the status is `NO_BOX_SOURCE`).
2. Leg fields `team_fav_pts` and `spread_side` (`fav` at +3 or more, `dog` at −3 or less, `pk` between, null without a feed row), placed after `box_flag`.
3. Tag `RUSH_FLOOR_DOG_SIDE` for a floor on the underdog side.
4. Leg field `shadow_side_shift_pp` after `shadow_cond_shift_pp`: −3.2 for a dog-side floor, +2.3 for a fav-side floor, otherwise 0.
5. Ticket field `n_dog_side_floors` after `n_opposed`.
6. `would_action`, `action`, `leg_adjust_pp`, `stake_change_usd` are unchanged; `action` is always `"NONE"`.

Schema strings are unchanged (`cla320.leg.v1`, `cla320.ticket.v1`, `cla320.slate.v1`) although v2 adds fields; a reader should key on field presence.

### Defects found in v1 and fixed in v2

| # | Fixture | v1 behaviour | v2 |
|---|---|---|---|
| D1 | `fx_d1_empty_slate` | Crash, "Cannot iterate over null": no leg rows gives a null leg list | One slate row, zero counts |
| D2 | `fx_d2_no_stake_table`, `fx_d2b_unstaked_unit` | Crash in the slate row, "null and number cannot be multiplied": a unit whose tickets have no stake, or an empty stake table, sends null into the rounding helper (an empty table would also divide by zero) | Null stake, null shares |
| D3 | `fx_d3_rung_token` | Crash, "null cannot be parsed as a number": a rushing ticker with no rung token | `rung` null |
| D4 | `fx_d4_null_team` | Crash, "Cannot index object with null": a rushing leg with a null team reaches the alias table | Row emitted with `NO_BOX_ROW`, side link `NONE` |
| D5a | `fx_d5_wrong_values`, ticket `W01` | `n_opposing_floor_pairs` 0.5: a rushing NO leg counted the opposing YES floor but not the reverse | 0 (only YES legs count pairs) |
| D5b | `fx_d5_wrong_values`, ticket `W02` | A spread NO leg with a null team was read as `ALIGNED` (+2.4 shadow shift) | Side legs with a null team are ignored |

`fx_main` cannot run under v1 at all (D4 fires first).

### Behaviours left as they are (know them before reading output)

- `PROT_BELOW_96C` is set on any protected YES leg under 96c, whatever its role.
- A missing or null `is_prot` on a YES prop is read as not protected (`YES_PROP_NOT_PROT`).
- `n_tickets` and the share denominators come from the stake table, not from the leg rows; a ticket missing from the table still gets a ticket row with a null stake.
- A slate unit groups every leg of one player code, so a NO leg and a YES leg of one player share a row, and `ask` / `model_p` there are the first leg's.
- Unit-level `aligned` / `opposed` counts leave out legs whose link is `BOTH`.
- A rushing leg with a null ticker would still crash the jq stage; the Python port treats it as an empty ticker. No fixture covers it.
- The box flag reads `d_box8_z_week` alone; the feed's own 60-charted-runs guard is not re-applied here.
- Kalshi team codes are mapped to feed codes by a three-entry alias table (`JAC`, `LAR`, `WSH`). Any other mismatch gives `NO_BOX_ROW`, which reads the same as a dark feed.

## Fixture coverage (`fixtures/fx_main.jsonl`, 19 tickets)

Aligned by spread NO on the opponent (T01) and by spread YES on the own team (T02); opposed and dog side (T03); both (T04, shift +0.6); floors on opposing teams (T05); two backs on one team (T06); one player at two rungs (T07); rushing NO leg (T08); breakout with a heavy box row and a same-game NO Over (T09); light box row through the JAC→JAX alias, pick'em (T10); neutral box row, dog side (T11); non-protected YES prop (T12); null `model_p` (T13); null ask with `model_p` present (T14); no rushing leg (T15); ticket absent from the stake table and no feed row (T16); null team (T17); no rung token (T18); spread leg with a null team (T19). Fav, dog, pk and missing-feed-row cases are T01, T03 / T11, T09 / T10 and T16 / T18.

## Added by the main thread after packaging

- a7_floor_calibration_by_side.jq and .jsonl: report section 4.6. Run as jq -s -c over CLA-081_scripts/gm.jsonl then CLA-135_scripts/legs135.jsonl. Reference: F85 fav n 679 hit 0.9234 rated 0.9001; F85 dog n 441 hit 0.8685 rated 0.9005.
- b1_rush_graded_rows.jq: grep leg_grades data/real_kalshi_combos.jsonl piped to jq -c, writes rush_graded_rows.jsonl. Keeps KXNFLRSH legs whose ticker date is on or before 26DEC26 (holdout lock: later games are never read).
- b2_rush_graded_legs.jq: jq -s -c over CLA-081_scripts/gm.jsonl then rush_graded_rows.jsonl, writes rush_graded_legs.jsonl (174 distinct graded legs, 73 games, 115 with an ask; team resolved against the two game codes).
- b3_rush_graded_summary.jq: jq -s -c over rush_graded_legs.jsonl, report section 4.7. Reference: YES ask 0.80 or more n 24 hit 0.875 ask 0.8817; NO ask 0.80 or more n 55 hit 0.8 ask 0.8927.
