# CLA-222 scripts: NFL-06 QB scramble rate vs man coverage (shadow prototype)

Written 2026-12-27 (PT). Research only. Report:
`../cla-222_implementation_prototype_qb_scramble_rate_vs_man_coverage.md`.

The runner refused Python, DuckDB and gzip, so the working prototype is three `jq` programs. They were run
inline (the runner also refuses `jq -f`), and the files below hold the exact text that was pasted. Outside this
runner they run as written with `jq -f`.

## Files

| File | What it is | Executed here |
|---|---|---|
| `stage_a_scramble_twin.jq` | Stage A: label-free scramble count per QB-game | yes |
| `stage_b_asof_features.jq` | Stage B: strictly-prior features, previous starter and other quarterbacks, kickoff guard | yes |
| `stage_c_shadow_rows.jq` | Stage C: Kalshi ladder join, protected-twin rule, man multiplier, flags, shadow rows | yes |
| `ladder_coef.json` | Frozen base-ladder coefficients (CLA-132 all-data fold) | input |
| `meta.jsonl` | Run time, data cut-off, quote time for the Week 16 run | input |
| `pt.jsonl` | 3,842 team-games 2020 to 2026 Week 16: `g`, `tm`, `df`, `db` (team `qb_dropback`) from `data/raw/nfl_v2/v3/pbp_teams.csv` | input |
| `up.jsonl` | The 10 Week 16 games not yet kicked off (from `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv`) | input |
| `qg_stage_a.jsonl` | Stage A output on real data: 4,602 QB-games | output |
| `feat_asof.jsonl` | Stage B output: 3,157 historical starts (`up: 0`) and 44 upcoming quarterback rows (`up: 1`) | output |
| `shadow_nfl06_2026w16.jsonl` | Stage C output: 350 shadow rows, 21 quarterbacks, 10 games | output |
| `tests/fixture_*.jsonl`, `tests/expected_*.jsonl` | Five fixtures and the golden outputs the assertions were run on | yes |
| `cla222_scramble_man.py` | Python port of the three stages, consumer lookups, audit line, man-label job (DuckDB) | **no** |
| `test_cla222_scramble_man.py` | 20 `unittest` cases replaying the fixtures against the golden files | **no** |
| `feat_diag.jsonl`, `qg.jsonl`, `_probe.py` | Left by an earlier interrupted attempt; superseded by the files above | n/a |

## Commands (repo root; `S=research/claude_architect/reports/CLA-222_scripts`)

```
cat $S/pt.jsonl research/claude_architect/reports/CLA-066_scripts/pg.jsonl \
  | jq -c -n -f $S/stage_a_scramble_twin.jq > $S/qg_stage_a.jsonl
cat $S/qg_stage_a.jsonl $S/up.jsonl $S/meta.jsonl \
  | jq -c -s -f $S/stage_b_asof_features.jq > $S/feat_asof.jsonl
grep -h '"up":1' $S/feat_asof.jsonl \
  | cat $S/ladder_coef.json $S/meta.jsonl - research/claude_architect/reports/CLA-108_scripts/kx16.jsonl [man_prev.jsonl] \
  | jq -c -s -f $S/stage_c_shadow_rows.jq > $S/shadow_nfl06_2026w16.jsonl
```

Stage A takes `-n` (it reads with `inputs`); stages B and C take `-s`. `man_prev.jsonl` is optional: rows
`{"src":"man","season","defteam","man_rate","n_lab"}` and `{"src":"man_lg","season","man_rate","ratio"}` from
`python3 cla222_scramble_man.py labels --pbp <glob> --participation <glob> --out man_prev.jsonl`.

Python equivalent (not run here):

```
python3 -m unittest research/claude_architect/reports/CLA-222_scripts/test_cla222_scramble_man.py
python3 $S/cla222_scramble_man.py run --pt $S/pt.jsonl --pg <pg.jsonl> --up $S/up.jsonl --meta $S/meta.jsonl \
    --coef $S/ladder_coef.json --kx <kx.jsonl> [--man man_prev.jsonl] --out <shadow.jsonl>
```

## Tests run (all pass)

| Suite | Input | Assertions | Covers |
|---|---|---:|---|
| A | `fixture_a_pt_pg.jsonl` | 5 | dropback identity, clip at 0, non-QB pass in team attempts, split by share, dropped rows |
| B | `fixture_b_qg_up.jsonl` | 11 | window rules, shrinkage, median, previous starter, other quarterback row, defence index, nulls, no look-ahead, kickoff time |
| G | B + `fixture_b2_meta_at_kickoff.jsonl` | 1 | kickoff guard (run time equal to kickoff gives no rows) |
| C | `fixture_c_feat_kx_man.jsonl` | 17 | ladder value, protected twin, price anchor, wide quote, team-code and suffix matching, man shrinkage and multiplier, zero weight |
| D | `fixture_d_cap_stale_split.jsonl` | 7 | 0.90 cap, stale quote, split starter, missing labels, 60+ rung |
| E | `fixture_e_listed_mismatch.jsonl` | 6 | listed quarterback is not the previous starter |
| R | `shadow_nfl06_2026w16.jsonl` | 10 | invariants on the real output |
| Parity | `qg_stage_a.jsonl`, `feat_asof.jsonl` vs `CLA-132_scripts` | 2 | 4,602 of 4,602 scramble rows; 3,155 of 3,155 `sr8`; 3,145 of 3,155 `oadj8` |

The 10 `oadj8` differences are all in 2020: this build keeps two rescheduled Week 5 starts (PHI at PIT, BUF at
TEN) that the CLA-132 table lost in its game-line join, and they enter the PIT and TEN defence windows.

## Golden values (2026-12-27 run, `generated_at_utc` 13:45Z)

- Stage A: 4,602 QB-game rows. Stage B: 3,157 historical starts, 44 upcoming rows (20 previous starters, 24 others).
- Stage C: 350 rows; statuses OK 332, NO_HISTORY 18; audit BLOCK_YES_NO_PROT 175, WARN 156, INFO 19.
- 128 rung quotes for 18 quarterbacks, 86 tight (under 5 cents), all 19.4 hours old (`STALE_QUOTE`).
- Flags: HIGH_SCRAMBLER 120, LEAKY_DEF_DISPLAY 114, NO_CEILING_LOW_RUNG 129, WIDE_QUOTE 72,
  QB_SPLIT_LAST_GAME 18, QB_NOT_LISTED 16, QB_NOT_PREV_STARTER 16, MAN_LABELS_MISSING 350.
- Ladder at `ry8 = rymd = 25`, `car8 = e^1.45 - 1`, rung 25: 0.332347.

## Traps

- A team's previous starter is not always the quarterback Kalshi lists (Week 16: JAX lists Trevor Lawrence,
  last week's passer was Quinn Ewers). Stage B therefore emits a row for every quarterback with a 10-dropback
  game for the team this season, and stage C keeps the non-starters that have a ladder.
- A first-time starter with no such game gets no row (Week 16: PIT lists Will Howard). The audit must treat a
  missing row as "not covered".
- The Dec 26 capture lists the protected rushing series `KXNFLRSHYDSPROT` but holds no priced market in it, so
  every YES row is `BLOCK_YES_NO_PROT`.
- `jq`'s `max_by` keeps the last of tied maxima; the Python port copies that.
- Commands longer than about 20,000 characters are refused by the runner's parser; run one stage per call.
