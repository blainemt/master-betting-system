# CLA-248 test fixtures: what each expected number is and why

All expected files were produced by running the jq stage programs inline (python3 and `jq -f` are refused in the runner). The numbers below were worked out by hand first and the jq output matched every one.

## `fixture_pbp_game.json` -> `expected_stage1_fixture.json` (stage 1)

Synthetic game 2099020001, home `HOM` (team id 10, skaters 101-106, goalie 190), away `AWY` (team id 20, skaters 201-206, goalie 290). 27 plays; the last is a shootout play.

`situationCode` digits are away goalie, away skaters, home skaters, home goalie. `0651` = away goalie pulled (away six-on-five, home attacks an empty net). `1560` = home goalie pulled.

Elapsed seconds are `(period - 1) * 1200 + mm:ss`. Each play holds its code until the next play of the same period.

| Expected | Value | Why |
|---|---:|---|
| `S.apA` (away goalie pulled, all) | 110 | Period 3: 17:00->17:30 (30) + 17:30->18:00 (30) + 18:30->19:00 (30) + 19:00->19:20 (20). The goals at 18:00 and 19:20 are followed by a `1551` faceoff at the same clock, so they add 0. |
| `S.apL` (away pulled, period 3, away trailing) | 110 | Away trails 1-3 and then 2-3 during all four stretches. |
| `S.hpA` (home goalie pulled, all) | 5 | Delayed-penalty play at 19:50 with `1560`, next play 19:55. |
| `S.hpL` | 0 | Home leads 4-2 at 19:50, so it is not a trailing pull. |
| `m55` | [3, 1] | Last play at or before 55:00 (3,300 s) is the 48:00 shot; score entering it is 3-1. |
| `hg`, `ag` | 4, 2 | From the last non-shootout goal (19:20 of period 3). The shootout play says 4-3 and must be ignored. |
| `lpt` | "SO" | Period type of the last play in the file (the only place the shootout play is used). |

Per-skater parts (absent key means 0):

| Skater | Expected | Why |
|---|---|---|
| 101 (home C) | `ev 7, g 1, s 1, a 2, eo 2, eoL 2, a_eo 1` | Named in 7 plays. Two of them with the away goalie pulled while leading in period 3 (lost faceoff at 17:00, assist at 19:20). The 19:20 assist is on the empty-net goal. |
| 102 (home L) | `ev 4, s 2, a 1, eo 1, eoL 1, s_eo 1` | Shot on goal at 19:00 with the away goalie pulled is the empty-net-state shot. |
| 103 (home R) | `ev 2, g 2, s 2, eo 1, eoL 1, g_eo 1, s_eo 1` | Scored the empty-net goal at 19:20 (a goal also counts as a shot). |
| 104, 105, 106 | `ev 2, a 1` / `ev 1` / `ev 3, g 1, s 1` | No involvement in a pulled-goalie state. |
| 201 (away C) | `ev 6, g 1, s 1, xo 2, xoL 2, a 1, a_xo 1` | Own goalie pulled and trailing for the 17:00 faceoff win and the 18:00 assist. The shootout "goal" is not counted (`g` stays 1). |
| 202 (away L) | `ev 2, a 1, xo 1, xoL 1, s 1, s_xo 1` | Shot on goal at 17:30 at six-on-five. |
| 204 (away D) | `ev 3, xo 1, xoL 1` | Giveaway at 18:30 with own goalie pulled. The 19:55 penalty is at `1551`. |
| 205 (away D) | `ev 1, xo 1, xoL 1, g 1, s 1, g_xo 1, s_xo 1` | Scored the six-on-five goal at 18:00. |
| 203, 206 | `ev 2, s 1` / `ev 2` | No involvement in a pulled-goalie state. |

Goalies (190, 290) are dropped from `P`. Home skater goals sum to 4 and away to 2, matching `hg` / `ag`.

## `fixture_box_game.json` -> `expected_stage1b_fixture.json` (stage 1b)

| Expected | Value | Why |
|---|---:|---|
| `len` | 3600 | `max(3600, home goalie TOI 3595 + 0, away goalie TOI 3490)`. |
| `B.hp` (home goalie pulled seconds) | 5 | 3600 - 3595 (starter 59:55, backup 00:00). Equals play-by-play `S.hpA`. |
| `B.ap` (away goalie pulled seconds) | 110 | 3600 - 3490 (58:10). Equals play-by-play `S.apA`. |
| `B.heng` (home empty-net goals for) | 1 | Home skater goals 4 minus away goalies goals against 3. |
| `B.aeng` | 0 | Away skater goals 2 minus home goalies goals against 2. |
| `B.hsg`, `B.asg` | 4, 2 | Skater goal sums. |
| skater `toi` | seconds | `mm:ss` converted, e.g. 101 = 1200. |

## `expected_stage2_fixture.jsonl` (stage 2, cutoff 2099-01-06)

Built from the two expected files above. One game, so every sum is that game's value.

- League: `lg.n 2` team-games, `seo 115` (110 + 5), `seoL 110`, `geo 1`, `gxo 1`, `teo 4` (home involvements with the away net empty: 101 twice, 102, 103), `txo 5` (201 twice, 202, 204, 205), `tev 35` (19 home + 16 away), `gf 6`. Box side: `nb 2`, `bsec 115`, `beng 1`.
- Team `HOM`: `seo 110` (opponent goalie pulled), `sxo 5` (own goalie pulled), `geo 1`, `gxa 1` (six-on-five goal against), `gf 4`, `ga 2`; box `bseo 110`, `bsxo 5`, `beng 1`.
- Team `AWY`: mirror image (`seo 5`, `sxo 110`, `gxo 1`, `gea 1`).
- Player 101: `n 1, toi 1200, ev 7, eo 2, pe 1` (the empty-net assist), `pts 3, s 1, teo 4, tev 19, ttoi 6600, tseo 110, tsxo 5`.
- Player 205: `xo 1, px 1` (six-on-five goal), `sx 1, txo 5, tev 16, ttoi 6300, tseo 5, tsxo 110`.

## `golden_state_20261128.jsonl` (real data, cutoff 2026-11-28)

League row, player 8481542 (DET, D), and team rows DET and NSH (the opponent in game 2026020417). These reproduce the CLA-158 golden row: player `ev 306, tev 5223, eo 7, teo 63, xo 15, txo 122`; DET `n 25, seo 550, sxo 1327`; NSH `n 25, seo 970, sxo 453`; league `seo 25563, n 828`. The stage 3 formulas on these rows give `evsh 0.058587, reo 1.680487, rxo 1.943869, ceo 0.560223, cxo 1.791400, Fp 1.018599` (checked to 1e-6 in `assertions.jq`).

## `golden_shadow_20261221.jsonl` and `golden_shadow_inputs_20261221.jsonl` (real data, Dec 21 slate)

Four shadow rows with `generated_at_utc` removed: Carter Verhaeghe (OK, `EN_6V5_ROLE` + `EN_HEAVY_FAV`), Aaron Ekblad (OK, `EN_HEAVY_FAV`), Auston Matthews (OK, no pre-game line, forecast stamped after the start), Ben Danford (`THIN_STATE`, 4 prior games).

The inputs file is a self-contained stream that stage 3 reads on its own: the league row, four team rows (FLA, STL, TOR, WSH), four player rows, the cuts file, the forecast file cut down to those four players, and the schedule and ESPN files cut down to the fields stage 3 reads. Running stage 3 on it and deleting `generated_at_utc` reproduces the golden rows: every field of all four rows is equal (`tojson` equality and a path-by-path comparison, both run). The raw bytes differ, because the golden file went through a second jq pass and jq rewrites the text of a number it merely passes through: a first pass prints `2.7755575615628914e-15`, a second pass prints `2.7755575615628914E-15` (capital E). After both files pass through `jq -c .` the md5 sums are equal (checked). Compare values, or normalise both files that way first; do not compare the raw md5 of a first-pass file against a second-pass file.

## `rerun_shadow_20261221.jsonl`

A second full run of stage 3 on the Dec 21 inputs. Equal to `../shadow_nhl10_20261221.jsonl` after deleting `generated_at_utc` (222 rows, md5 equality checked).

## `assertions.jq` -> `res_assertions.json`

Run as `jq -s -c '<body of assertions.jq>' golden_state_20261128.jsonl expected_stage1_fixture.json expected_stage1b_fixture.json`. Each check is a named boolean; the result file lists every name with true or false plus the pass count.
