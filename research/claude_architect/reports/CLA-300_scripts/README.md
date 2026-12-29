# CLA-300 scripts: availability / void-risk overlay (shadow only)

Research prototype beside the CLA-300 report. Nothing here places orders, sends RFQs,
opens a database or touches live code. Every shadow row carries `action: "none"` and
`stake_usd: 0`. Data cutoff for all history: slates through 2026-12-26.

## What ran and what did not

- **Ran (jq, inline):** every `stage_*.jq` and analysis `.jq` file. All numbers in the report
  come from these.
- **Re-run for parity (2026-12-27):** saved `stage_b4_overlay.jq`, `stage_f_swap.jq` and
  `stage_c4_player_board.jq` reproduce the main-thread outputs byte for byte (`cmp`):
  1,413 / 11 / 259 rows. Copies are in `tests/parity_*.jsonl`.
- **Did NOT run:** `cla300_availability.py` (506 lines) and `test_cla300_availability.py`
  (31 tests). Python is refused in the research runner. The port mirrors the jq stages and
  the tests compare it with jq-produced fixtures; run
  `python3 -m unittest test_cla300_availability.py` from this folder before any use.

## Files

Stage programs (one line each, body only, no single quotes):

| file | reads | writes | jq flags |
|---|---|---|---|
| `stage_l1_espn_extract.jq` | `grep -h "" data/raw/nba_v2/injuries/*.json` | `espn_inj_raw.jsonl` (16,475) | `-c -R` |
| `stage_l1b_label.jq` | `espn_inj_raw.jsonl` | `espn_labels.jsonl` (16,475) | `-c` |
| `stage_l2_asof_avail.jq` | `cat labels rows` (labels first) | rows + `.avail` | `-c -n` |
| `stage_b4_overlay.jq` | rows + `.avail` | `cla300.source_status.v4` | `-c` |
| `stage_f_swap.jq` | v4 candidate rows, one slate | `cla300.swap_plan.v1` | `-c -s` |
| `stage_c4_player_board.jq` | v4 rows, one as-of | `cla300.player_status.v2` | `-c -s` |
| `stage_d4_ticket.jq` | v4 ticket-leg rows | `cla300.ticket_status.v2` | `-c -s` |
| `stage_e4_void_postmortem.jq` | `pgx.jsonl` + `combo_grades.jsonl` | `void_postmortem_tickets.json` | see body |

Analysis programs: `build_pgx.jq`, `wf_void_tables.jq`, `wf_paired.jq`, `hit_by_tier.jq`,
`eval_swap_hist.jq`, `eval_swap_hist_summary.jq`, `snapshot_age_split.jq`,
`combo_grades_extract.jq`, `prot_outcome_table.jq`.

Data extracts (rows, `wc -l`): `espn_inj_raw` 16,475 · `espn_labels` 16,475 · `box_played` 140 ·
`nba_legs_t60` 15,686 · `pg` 1,588 · `pgx` 1,588 · `tokg` 117 · `swap_eval_t60` 336 ·
`placed_nba_props` 6,565 · `placed_nba_avail` 5,880 · `combo_grades` 737 · `ledger_rows` 16 ·
`stage_a_quotes_2026-12-27_1120` 4,653 · `in_today_1120` 1,413 · `in2_today_1120` 1,413 ·
`shadow_v3_today_1120` 1,413 · `l2_today_1120` 1,413 ·
`shadow_source_status_v4_2026-12-27_1120` 1,413 · `swap_plan_2026-12-27_1120` 11 ·
`player_board_v2_2026-12-27_1120` 259 · `shadow_hist_t60_v4_nba` 15,686 ·
`l2_placed_ticket_legs` 11,130 · `shadow_placed_ticket_legs_v4` 11,130 ·
`shadow_tickets_placed_v2` 294.

Fixtures in `tests/` (hand-built inputs; expected files made by running the saved stages):

| input | rows | expected | rows | stage |
|---|---|---|---|---|
| `fixture_tier_cases.jsonl` | 25 | `fixture_expected_tiers.jsonl` | 25 | L1b (match by row order; no `case` field) |
| `fixture_label_raw.jsonl` | 14 | `fixture_labels.jsonl` | 14 | L1b |
| `fixture_labels` + `fixture_v3_rows.jsonl` (36 candidates + 42 ticket legs) | 78 | `fixture_expected_l2.jsonl` | 78 | L2 |
| `fixture_expected_l2.jsonl` | 78 | `fixture_expected_v4.jsonl` | 78 | B4 |
| `fixture_v4_candidates.jsonl` (`ticket == null`) | 36 | `fixture_expected_swaps.jsonl` | 16 | F |
| `fixture_v4_candidates.jsonl` | 36 | `fixture_expected_board.jsonl` | 20 | C4 |
| `fixture_expected_v4.jsonl` | 78 | `fixture_expected_tickets.jsonl` | 5 | D4 |

## How to run a stage

Paste the file body as the program, in single quotes, with the flags from the table:

```
jq -c    '<body of stage_l1b_label.jq>'      espn_inj_raw.jsonl        > espn_labels.jsonl
cat espn_labels.jsonl rows_v3.jsonl | jq -c -n '<body of stage_l2_asof_avail.jq>' > l2.jsonl
jq -c    '<body of stage_b4_overlay.jq>'     l2.jsonl                  > v4.jsonl
jq -c -s '<body of stage_f_swap.jq>'         v4.jsonl                  > swap_plan.jsonl
jq -c -s '<body of stage_c4_player_board.jq>' v4.jsonl                 > player_board.jsonl
jq -c -s '<body of stage_d4_ticket.jq>'      v4_ticket_legs.jsonl      > tickets.jsonl
```

Python equivalent (untested): `python3 cla300_availability.py --stage l2 --in labels.jsonl rows.jsonl --out l2.jsonl`,
and `--stage l1b|b4|f|c4|d4 --in file.jsonl`.

## Input contracts

- **Label row (L1b out):** `lab:1, sport, ts` (snapshot epoch s), `team` (3-letter code, `UNK` if
  unmapped), `key` (first initial + last name, letters only, JR/SR/II/III/IV dropped), `st`, `fs`,
  `note_t` (epoch s or null), `tier` in OUT / DOUBTFUL / QUESTIONABLE / PROBABLE / DTD_OTHER.
- **v3 row (L2/B4 in):** `asof_utc` (`YYYY-MM-DDTHH:MM:SSZ`), `sport`, `ticker`, `leg`, `side`,
  `cls` (`floor`, `ceil` or other), `prot`, `player_key` (`sport-TEAMKEY…`, null for game legs),
  `p_ref`, `width`, `phase`, `inj_label` (tracker label or null), `flags` (array), optional
  `capped`, `rung_capped`, and for ticket legs `ticket`, `venue`, `ticket_n_legs`.
- **Rules frozen in B4:** ESPN snapshot used only if at most 180 minutes old at as-of, else the
  tracker label; note is fresh if under 24 h old. Void table v2 (k = 20, base 34/1,489):
  OUT 0.4416, QUESTIONABLE_FRESH 0.2364, QUESTIONABLE_OLD 0.0134, PROBABLE 0.0176,
  NOT_LISTED 0.0072, DTD_OTHER / OUT_OLD / TRK_DAY_TO_DAY / TRK_OTHER_LISTED 0.276,
  TRK_QUESTIONABLE 0.0792, TRK_NOT_LISTED 0.0099. `must` = OUT cell (flag `VOID_RISK_OUT`);
  `should` = QUESTIONABLE_FRESH, OUT_OLD, DTD_OTHER, TRK_DAY_TO_DAY, TRK_QUESTIONABLE,
  TRK_OTHER_LISTED (flag `VOID_RISK_INJ`); RED stays RED.
- **Swap (F):** replacement is a different player, GREEN, pre-game, not capped, same as-of, sport
  and class, with mid no more than 0.5c below the flagged leg; same series first (level 1), then
  any series (level 2), else `drop_leg`. A capped rung never moves to a tighter rung of the same
  player. A floor replacement still needs its `*PROT` twin (`swap_needs_prot_twin`).
- **Ticket (D4):** Dabble must have exactly 16 legs (`DABBLE_NOT_16`) and no must-swap player
  (`DABBLE_OUT_PLAYER`); every Kalshi YES player prop must be `*PROT` (`YES_PROP_NOT_PROT`).

## Check values (history through Dec 26)

- Cells, Dec 3–25 player-games (n / voids): OUT 15 / 15, QUESTIONABLE_FRESH 20 / 9,
  QUESTIONABLE_OLD 14 / 0, PROBABLE 6 / 0, NOT_LISTED 1,432 / 10.
- Walk-forward, 1,234 test player-games, Brier: base rate 0.02220, tier table 0.01770,
  tier by freshness 0.01719, tracker label 0.01985.
- Swap history: 336 flagged legs, 335 with a replacement.
- Today file (11:20 as-of, quotes only, no outcomes): 1,413 v4 rows, 11 swap rows, 259 players.

## Traps met

1. Leg hit must compare the market result with the leg side (scoring the raw result gave 42.6%
   instead of 82.6%).
2. `CLA-185_scripts/placed.jsonl` drops void legs; do not use it to count voids.
3. The name join needs the team, suffix stripping and a position-suffix fallback
   (`(PG|SG|SF|PF)$`); with all three the match went from 734 to 798 of 798.
4. Two corrupt snapshot files are skipped by `fromjson?`; one duplicated snapshot timestamp is harmless.
5. jq semantics the port must keep: `round` is half away from zero, `group_by` sorts with null
   first and is stable inside a group, `max_by` returns the last of tied maxima, `//` keeps 0.

## Known stage behaviours to handle downstream (stage files unchanged)

1. Stage F does not filter source legs by status, so a RED in-play leg on an OUT player still
   gets a swap row (fixture `red_live_out_player`). Consumers should ignore swap rows for RED legs.
2. Stage B4 falls back to the tracker label when the snapshot is older than 180 minutes, even if
   that snapshot said OUT (fixture `stale_snapshot_out_ignored`: `avail_tier` OUT, cell
   TRK_NOT_LISTED, priority none). Refresh the snapshot before a build.
3. Stage C4 groups by sport and player only; feed it one as-of at a time.
4. Stage F treats every input row as a candidate; pass candidate rows only (`ticket == null`).
5. The swap tolerance and tie-break use raw double arithmetic; the port does the same and must not round first.
