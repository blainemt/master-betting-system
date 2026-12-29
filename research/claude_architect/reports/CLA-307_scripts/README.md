# CLA-307 scripts: MLB-05 velocity shadow gate monitor and leg view

Shadow only: nothing here places a bet, sends an RFQ or changes a live model. Every output row
carries `action: "none_shadow_only"`, `stake_usd: 0` and `rating_source: "market_mid"`.

## What ran on 2026-12-27 and what did not

Ran (jq 1.x, inline one-line programs, in this runner):

- Passes A, B, F, C, G2, G1, D, H, I on the CLA-259 extracts -> the `res_*.json` files.
- Stage E (gate monitor) on the 2026 replay, on the 240-row synthetic fixture with
  small and with default thresholds, and on the 8-row tiny fixture.
- Stage F (leg view) on the 2026 replay (summary kept), on the first 24 fixture rows
  and on the tiny fixture.
- The fixture generator (`gen_fixture.jq`).

Never executed (python3 is refused in this runner):

- `velo_gate_monitor.py` and `test_velo_gate_monitor.py` (33 tests).
- `velo_spin_decline_v2.py` and `test_velo_spin_decline_v2.py` (35 tests) from the
  desk check of the CLA-259 port (`port_desk_check.md`).

Treat all four Python files as unrun drafts until `python3 -m unittest -v` passes here.
The jq programs are the reference; the goldens under `tests/` are jq output.

## Inputs (read only)

| File | Rows | Used by |
|---|---|---|
| `../CLA-259_scripts/ev.jsonl` | 19,174 | passes A, B, F, C, I |
| `../CLA-259_scripts/legs259.jsonl` | 28,034 | passes A, G2, G1, D, H |
| `../CLA-259_scripts/shadow_mlb05_2026_replay.jsonl` | 4,423 | stages E and F (schema `cla259.mlb05.velo_spin.shadow.v1`) |

No SQLite database was opened. No result for a game on or after 2026-12-27 was read.

## Files

| File | What it is |
|---|---|
| `stage_e_gate_monitor.jq` | Gate monitor body: P0 capture, P1 ladder tilt, P2 CEILING_RISK, P3 FLOOR_RISK, P6 lock zone. Output schema `cla307.mlb05.velo.gate_status.v1` |
| `stage_f_legview.jq` | Flat per-leg view for the parlay builder, Dabble builder and pre-bet audit. Output schema `cla307.mlb05.velo.legview.v1` |
| `gen_fixture.jq` | Generator for `tests/fixture_graded_shadow.jsonl` (synthetic, 240 starter rows, 2,880 legs) |
| `gate_params_2027.json` | Frozen forward thresholds and variants (primary P1 `v1_b25`, primary P6 `f2325_lin_b16`) |
| `gate_params_replay_2026.json` | Same in replay mode, plus the rejected negative-only variant |
| `gate_status_2026_replay.json` | Stage E on the 2026 replay; every status is `REPLAY_ONLY` |
| `legview_2026_replay_summary.json` | Counts from stage F on the 2026 replay |
| `res_bands.json`, `res_dose.json`, `res_missing.json`, `res_outcome_slopes.json`, `res_frozen.json`, `res_leg_slopes.json`, `res_direction.json`, `res_lock_robust.json`, `res_outcome_floor_buckets.json` | Outputs of passes A, B, F, C, G2, G1, D, H, I in that order |
| `velo_gate_monitor.py` | Python port of stages E and F (stdlib only): `gate_status(rows, params)`, `leg_view(rows, params)`, CLI `gate` and `legview`. Unrun |
| `test_velo_gate_monitor.py` | 33 unittest cases against the jq goldens. Unrun |
| `port_desk_check.md`, `velo_spin_decline_v2.py`, `test_velo_spin_decline_v2.py` | Desk check of the CLA-259 port and a hardened copy. Unrun |
| `tests/fixture_graded_shadow.jsonl` | Synthetic graded shadow rows (15 late-capture rows, 9 with no velocity read) |
| `tests/params_fixture_small_thresholds.json` | Small thresholds so the fixture reaches PASS and KILL; third variant has the wrong sign |
| `tests/golden_gate_status_small.json`, `tests/golden_gate_status_default.json` | Stage E on the fixture with small and default thresholds |
| `tests/golden_legview_first24.jsonl` | Stage F on the first 24 fixture rows (288 leg rows) |
| `tests/fixture_tiny.jsonl`, `tests/params_tiny_forward.json` | 8 hand-built rows (24 legs) for the targeted tests |
| `tests/golden_tiny_gate_forward.json`, `tests/golden_tiny_legview.jsonl` | Stages E and F on the tiny fixture |

The bodies of passes A to I were run inline; they are saved in `pass_programs.md`
(re-typed from the executed commands, not re-run from that file). Their outputs are
the `res_*.json` files and the report describes each pass.

## How to run

Each `.jq` file holds one program on one line. This runner refuses `jq -f`, so
paste the body between single quotes. Where `jq -f` is allowed it gives the same result.

    # stage E: params object first, then the shadow rows
    cat gate_params_2027.json graded_shadow.jsonl | jq -s '<body of stage_e_gate_monitor.jq>' > gate_status.json

    # stage F: same inputs, one JSON line per leg
    cat gate_params_2027.json shadow.jsonl | jq -c -s '<body of stage_f_legview.jq>' > legview.jsonl

    # fixture
    jq -n -c '<body of gen_fixture.jq>' > tests/fixture_graded_shadow.jsonl

    # Python port, once python3 is available
    python3 velo_gate_monitor.py gate gate_params_2027.json graded_shadow.jsonl --out gate_status.json
    python3 velo_gate_monitor.py legview gate_params_2027.json shadow.jsonl --out legview.jsonl
    python3 -m unittest test_velo_gate_monitor -v

The params file is `{"params": {...}}`; the programs find it by that key and treat
every other input object as a shadow row. Forward mode scores only rows with
`capture_ok == true`; replay mode also accepts `capture_ok` null and can never
return PASS or KILL.

## Reading the gate status

- `REPLAY_ONLY`: mode replay; not evidence for promotion.
- `PENDING`: not enough rows, or the criteria are not met and the kill rule has not fired.
- `PASS`: every criterion in `thresholds` met. Still needs Blaine to say yes.
- `KILL`: enough rows and the effect has the wrong sign.
- P6 lock zone: a YES quote counts when `yes_ask >= 0.85` or `1 - yes_bid >= 0.85`. Pass rule:
  pitcher-clustered Brier z <= -3.0 on 8,000+ quotes, both halves and both sides negative.

## Traps met

1. Zero-spread cells. When every value in a cell is equal the unrounded standard
   error is about 1e-17, not 0, and z printed near 2e15. Stage E now returns z null
   when se < 1e-9. The three stage E outputs were regenerated after the fix.
2. Statuses are decided on values already rounded to 5 decimals. A Brier change
   between -0.000005 and 0 reads as 0, fails `< 0` and counts toward KILL. The
   lock-zone effect on the replay (-0.00013) has two significant digits at that
   rounding. The Python port copies this on purpose.
3. `dz` computes its z from the rounded mean and se of the two cells.
4. Stage E counts a YES quote with `yes_bid <= 0.15` as a lock-zone row (the implied
   NO ceiling). Stage F marks `lock_zone` only for the leg as written, so a YES leg
   at 17c is not lock-zone in the leg view.
5. Stage F raises `LOCK_FLOOR_VELO_DOWN` on a Dabble K leg whose band comes from
   `p_base` (no quote). An OUTS leg can be `lock_zone: true` but never gets a LOCK code.
6. `slope_min_n` must stay above 0: the Newton fit divides by zero on an empty cell
   or when every row has the same velocity change.
7. jq orders null below every number, so `null < 0` is true. Each PASS rule carries
   an explicit null check so an empty cell cannot pass; keep those checks in any port.
8. Runner: no `python3`, no `jq -f`, no shell variables, no apostrophe or hash sign in a program.
9. In `test_velo_gate_monitor.py` the replay-mode numbers on the tiny fixture (7 rows, 21 K
   legs, 15 YES quotes, tagged mean -0.445) are hand counts; every other number is jq output.

Every leg row carries the standing rules: Protected Picks on, `*PROT` on every YES player
prop, Dabble slips of exactly 16 legs, capped ceiling rung means switch player.
