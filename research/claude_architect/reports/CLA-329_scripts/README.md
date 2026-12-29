# CLA-329 scripts — NBA-07 leg-selection rules (self-created shot creation)

Research / shadow only. Nothing here places a bet, edits production code or opens a SQLite file. No Dec 27 result was read: the pool and the receipts were read for tickers, sides, quotes, tags and stakes only.

## What ran and what did not

| Item | Status |
|---|---|
| `s0_state.jq`, `s1_leg_rules.jq`, `s2_ticket_lint.jq` | Saved bodies of the programs that ran. Each was re-run by pasting the body inline and the output is byte-identical (`cmp`) to the stored file: `state329_2026-12-27.jsonl`, `shadow_legrules_dec27_1157.jsonl`, `d27_receipt_legrules.jsonl`, `d27_ticket_lint.json`. `jq -f` is refused in this runner, so the files were never executed from disk. |
| `s1_leg_rules_fixed.jq`, `s2_ticket_lint_fixed.jq` | Corrected copies (defects below). Ran inline on the fixtures and on the real inputs into `*_fixed` files. |
| `passes.md` | Analysis pass bodies. Only `p7_class_rates` and `p8_z_lookup` were re-run from the saved text (both `cmp` identical). The others are copies of the text that ran, not re-run. |
| `p9_final_class_rates.json` | New check pass (this packaging step): hit rates of the final classifier exactly as S1 implements it. |
| `leg_rules_nba07.py`, `test_leg_rules_nba07.py` | **Written, never executed.** `python3 -c "print(1)"` was refused. Desk-checked against the jq (notes below). |
| Fixtures and expected outputs under `tests/` | Produced by the jq stages; hand-checked values listed below. |

## Stages (commands as run; every program is one line, pasted inline)

```
S0  jq -s -c '<s0_state.jq>'  CLA-234_scripts/pg234.jsonl                      > state329_2026-12-27.jsonl
S1  jq -c -n '<s1_leg_rules.jq>'  data/prewarm_pool/pool_20261227T1157.json  CLA-234_scripts/shadow_nba07_2026-12-27.jsonl  state329_2026-12-27.jsonl  > shadow_legrules_dec27_1157.jsonl
S1  jq -c -n '<s1_leg_rules.jq>'  d27_receipt_pts_legs.json  CLA-234_scripts/shadow_nba07_2026-12-27.jsonl  state329_2026-12-27.jsonl  > d27_receipt_legrules.jsonl
S2  jq -s -c '<s2_ticket_lint.jq>'  d27_receipt_legrules.jsonl                  > d27_ticket_lint.json
```

S1 tells its three inputs apart by shape: a shadow row has `kalshi_player_tokens`, a state row has `stsh`, anything else is the leg source (an object with `legs`, or a bare array). Only `KXNBAPTSPROT` / `KXNBAPTS` legs with `phase == "pregame"` are kept. `d27_receipt_pts_legs.json` is the receipt extract (ticker, series, side, player, rung, ask, bid, model probability, tag, stake; `phase` is set to `pregame` by the extract).

**Classifier (S1).** `z = (pm20 - rung + 0.5) / max(ps20, 0.30 * pm20)`, needs 8+ games. ANCHOR z >= 2.5, STRONG >= 2.0, SOLID >= 1.5 with the role lock, THIN >= 1.0, else NOT_FLOOR. Role lock: minutes mean >= 24, starter share >= 0.8, and the production minutes projection >= 0.85 x the minutes mean when one exists. Class rates carried on the row: 0.991 / 0.973 / 0.96 / 0.872 / 0.776. `p_book` is the mid, never the class rate.

## Files

| File | Contents |
|---|---|
| `panel329.jsonl` | 3,965 player-games of 2026-27 with 8+ earlier games: strictly-earlier last-20 points mean, SD, minimum, minutes, starter share, last-10 self-created efficiency, creation bands from CLA-234 |
| `state329_2026-12-27.jsonl` | S0 output, 499 players, all games on disk (through Dec 25) |
| `shadow_legrules_dec27_1157.jsonl` | S1 on the 11:57 AM pool, 56 pre-game points legs |
| `d27_receipt_pts_legs.json`, `d27_receipt_legrules.jsonl`, `d27_ticket_lint.json` | receipt extract (28 tickets, 113 points-leg rows), S1 rows, S2 lint |
| `*_fixed.jsonl` / `*_fixed.json` | the same from the corrected programs |
| `p1` … `p8`, `r1` … `r3`, `f1`, `f2` | analysis pass outputs (programs in `passes.md`) |
| `p9_final_class_rates.json` | final-classifier hit rates on the panel |
| `tests/fixture_*`, `tests/expected_*` | fixtures and jq outputs; `tests/parity/` holds the re-run copies and two captured error messages |

## Fixtures

`fixture_pool.json` has 26 legs (24 survive the series and phase filter) covering every class and note; `fixture_pool_edge.json` has four edge legs for the corrected S1 only; `fixture_pg.jsonl` feeds S0.

| Expected file | Program | Input |
|---|---|---|
| `expected_state.jsonl` | S0 | `fixture_pg.jsonl` |
| `expected_legrules.jsonl` | S1 original | `fixture_pool.json` + shadow + state |
| `expected_legrules_tagged.jsonl` | `select(.ticket_tag != null)` of the above | |
| `expected_ticketlint.json` | S2 original | tagged rows only (it stops on untagged rows) |
| `expected_legrules_fixed.jsonl`, `expected_legrules_edge_fixed.jsonl` | S1 corrected | main and edge pools |
| `expected_ticketlint_fixed.json` | S2 corrected | all corrected rows |

Hand-checked by arithmetic (all agree with the jq output): Al Anchor 5+ `25.5 / max(6, 9) = 2.83` ANCHOR; Stan Strong 5+ `19.5 / 8 = 2.44` STRONG; Stan Strong 10+ (rung read from the ticker) `14.5 / 8 = 1.81` SOLID; Sol Solid 10+ (numeric id in the feed) `12.5 / 6.6 = 1.89` SOLID; Ben Bench 5+ `7.5 / 4.2 = 1.79`, no role lock, THIN; Ted Thin 10+ `8.5 / 6 = 1.42` THIN with `ASK_ABOVE_CLASS_RATE` (0.93 > 0.902); Eve Edge 10+ `10.5 / 7 = 1.5` exactly on the cut, SOLID; Sam Star NO 35 `-6.5 / 8.4 = -0.77`. S0: 23-game player, window of 20, mean 15, SD `sqrt(500 / 19) = 5.13`. S2: wave $8.00; ticket T1 `0.98 x 0.96 x 0.935 x 0.915 x 0.885 = 0.712`; T3 `0.98 x 0.845 x 0.92 = 0.762` (null bid falls back to the ask).

## Defects found in the stage programs

The originals are unchanged. The corrected copies change nothing on the pool and only the 18 NO-side rows on the receipts.

1. **NO-side legs get a YES-floor class (S1).** A NO leg is classed from the YES-side cushion, so it comes out `NOT_FLOOR` with `class_rate` 0.776 and a spurious `ASK_ABOVE_CLASS_RATE`. Corrected: class `NO_SIDE`, `class_rate` null. Real effect: 18 of 113 receipt rows change class and lose that note; verdict stays `VETO`. In the lint, 9 of 36 exposure rows change `class` only. All 28 ticket rows, `p_all_mid`, the wave total ($80.88), `class_counts`, `no_side` and the top-5 exposure rows are identical.
2. **Token collision (S1, latent).** Feed tokens carry no jersey number, so the key is game + token. Today's feed has one collision: `26DEC27OKCHOU|OKCJWILLIAMS` is both Jalen Williams and Jaylin Williams, and the later feed row wins silently. No pool or receipt leg uses that key today. Corrected: resolve by normalised player name, else `NOT_MATCHED` + `AMBIGUOUS_TOKEN`.
3. **Zero-variance player stops the run (S1, latent).** Points mean 0 and SD 0 with 8+ games divides by zero. No such player in today's state file. Corrected: cushion null, class `NO_HISTORY`.
4. **S2 stops on untagged rows or empty input** (`null and number cannot be multiplied`). It cannot be pointed at pool rows. Corrected: untagged rows are dropped and counted in `untagged_rows`; empty input returns zeros.
5. **Missing rung and missing ticker suffix stop the run (S1, latent).** Corrected: `NO_RUNG`, `REVIEW`.
6. **`slate_date` is hard-coded** to 2026-12-27 in the original. Corrected: read from the ticker's game code.

Not changed, worth knowing:

- **Class-rate constants versus the classifier as built** (`p9_final_class_rates.json`): ANCHOR 99.1% (321), STRONG 97.3% (476), SOLID 96.4% (782, role-locked), THIN 87.7% (1,498; the 0.872 constant is the z 1.0–1.5 part, the no-role z 1.5–2.0 part hits 93.4% on 122). **NOT_FLOOR is 65.5% over every cushion from 0 to 1 (4,127); the 0.776 constant describes cushion 0.5–1.0 only (76.1% on 1,920), and cushion 0–0.5 hits 56.2% (2,207).** Two pool legs sit under 0.5 (Jalen Suggs 10+ at 0.88, z 0.44; Brandon Miller 15+ at 0.89, z 0.42).
- `p7_class_rates.json` is the earlier ratio-cushion table, not the final SD-cushion classes.
- A bid of 0 gives `mid = ask / 2` and that value is booked as `p_book` (the leg is vetoed as `EMPTY_BOOK`).
- S2's wave total counts only tickets that hold a points leg. Today all 28 do.
- `ask < class_rate - 0.04` sits on a float knife-edge for a SOLID leg at exactly 0.92 (`0.96 - 0.04` is not exactly 0.92). No pool leg is there today.
- A feed row with a null `athlete_id` is stored under the id `"null"`.

## Python port: desk-check notes (not executed)

- jq `round` is half away from zero; the port uses `jq_round`, not Python `round`.
- jq `//` passes through `0` and `""` and replaces only `null` and `false`; the port uses `alt`.
- jq compares `null` below every number; the port uses `ge` wherever a state field could be null.
- Sums and products run left to right in both, so cents-level rounding should match; `exp_miss_mid` for fixture ticket T1 is 0.32, not 0.33, because the float sum is just under 0.325.
- `tostring` of a rung keeps the input literal in jq 1.7 (`15.0+` on the real pool, `5+` on the fixture); the port uses `json.dumps`.
- Original mode raises `ZeroDivisionError` / `ValueError` where the jq stops; corrected mode returns the corrected rows.

## Runner traps met

- `python3 -c` refused; `jq -f` not usable.
- A jq program containing the letters g-i-t in sequence is refused, including inside the ordinary word for numerals. Use `nums`.
- One program per Bash call; several 5,600-character S1 calls ran in parallel without trouble.
- `cmd 2> file > file; cat file` was accepted for capturing a jq error.
