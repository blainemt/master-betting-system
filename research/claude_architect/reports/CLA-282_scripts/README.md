# CLA-282 scripts: game-script factor-copula simulator (C. Simulation & Correlation)

Written 2026-12-27 PT (13:25 to about 14:20) by a Claude Architect parallel worker. Research and shadow only: no database was opened, no order or RFQ was sent, no production file was touched.

**What ran:** every stage is an inline single-line `jq` program; the saved `.jq` files hold those bodies verbatim. `jq -f` and module import are refused in this runner, so to re-run a stage, paste the body (without the `#` header lines) inside single quotes after `jq -s -c`.
**What did not run:** `python3` is refused here, so `cla282_game_script_sim.py` and `tests/test_cla282.py` have **never been executed**. Their expected values come from the jq runs. Run `python3 cla282_game_script_sim.py --selftest` before trusting the port.

## Files

| File | Status | Contents |
|---|---|---|
| `legs_keys.jsonl` | Inherited extract, used as input | 14,598 ticket-leg rows, 413 placed Kalshi tickets, Oct 21 to Dec 26 2026: `tk`, `d`, `stake`, `contracts`, `m` ticker, `s` side, `a` ask, `y` outcome, `cls`, `sport`, `series`, `game`, `lvl` (P/G), `unit`, `fam`, `prot`, `thr`, `ts` (H/A/G), `sgn`, `lk` (game\|unit\|fam) |
| `blocks.jsonl`, `blocks_tau.jsonl`, `blocks_wf.jsonl`, `wf_tickets.jsonl`, `live_ticket_in.jsonl` | Inherited, undocumented, not used | Left by an earlier attempt of this brief (about 10:07 AM); its programs were not saved |
| `stage_a_atoms.jq` → `a_blocks.jsonl` | Ran | Collapse each ticket-game into atoms: same `lk` YES rungs → tightest (min ask, `nest`); YES+NO on one `lk` → `band` with p = max(aY + aN − 1, 0.01); 4,273 blocks, 14,556 unique legs, 14,542 atoms (14 nests, 0 bands) |
| `stage_b1_pairs.jq` → `b_pairs.jsonl` | Ran | Unique legs per game (ticker+side, across tickets); every pair except same `lk`. `rel`: same (player, different family), tm, opp, PT (player × game total), PM (player × spread/moneyline), PTT (player × team total). `oo` orientation product (PM uses dir·side), `ff` = φ(z_i)φ(z_j) |
| `stage_b2_rho_wf.jq` → `b_rho_wf.jsonl` | Ran | Walk-forward per test date t ≥ 2026-11-15: cell means (sport\|cls\|side, +20 prior) from legs with d < t; centered first-order tetrachoric ρ = Σ oo·e_i·e_j / Σ ff per sport × rel over pairs with d < t; also φ, n, G |
| `stage_b3_rho_full_se.jq` → `b_rho_full_se.jsonl` | Ran | Full-sample ρ with game-clustered SE, miss-game count and H1/H2 split at 2026-12-11 (descriptive only, not walk-forward) |
| `stage_c_block_sim.jq` → `c_blocks_full.jsonl`, `c_blocks_sp.jsonl` | Ran (main thread) | Factor-copula quadrature per block. First token `"full" as $var` or `"sp" as $var` selects the variant |
| `cla282_game_script_sim.py` | Never executed | Python port of stages A–C plus `ticket_joint`, `miss_count_pmf`, `slip_miss_pmf`, `worst_pair`, `shadow_row` (schema `cla282.shadow.v1`) and a CLI |
| `tests/fixture_legs.jsonl` → `tests/expected_atoms.jsonl`, `tests/expected_real_blocks.jsonl` | Ran (jq) | Two real tickets: `S202673XKZ44P5DPLTVVG` (NBA, Dec 21, 35 legs, same-player pairs and a spread) and `S2026MRU7UUMZQPGNYTSF` (NHL, Nov 28, 24 legs); Stage A output and Stage C full output against `b_rho_wf.jsonl` |
| `tests/fixture_legs_synth.jsonl` → `tests/expected_atoms_synth.jsonl` | Ran (jq) | Synthetic legs producing one `nest`, one `band`, one game total |
| `tests/fixture_blocks.jsonl` → `tests/expected_blocks.jsonl` | Ran (jq) | Six synthetic blocks with fixed loadings in field `L` (Stage C variant that reads `$B.L` instead of the rho table) |
| `tests/test_cla282.py` | Never executed | unittest: atoms, synthetic and real block joints (1e-9), pmf sums to 1 and pmf[0] = joint, independence = product, flags |

## Model (Stage C)

Per atom i: X_i = aT·T + aM·M + aV·V_team + aU·U_player + sd·e, hit iff X_i > −Φ⁻¹(p_i). T, M integrated by 7-point Gauss–Hermite, V and U by 5-point.

- Shrunk ρ: r = ρ·G/(G+30) from the `b_rho_wf.jsonl` row with t = block date (pairs strictly earlier).
- Player loadings: lT = clip(r_PT/0.85, ±0.45), lM = clip(r_PM/0.85, ±0.45), lV² = clip(r_tm − lT² − lM², 0, 0.3), lU² = clip(r_same − lT² − lM² − lV², 0, 0.6). Atom loadings: aT = dir·lT, aM = dir·side·lM, aV = dir·lV, aU = dir·lU (dir +1 YES, −1 NO; side +1 home, −1 away).
- Game legs: totals aT = dir·0.85, spread/moneyline aM = dir·side·0.85, first-half/first-quarter 0.6, team totals aT = dir·0.6 and aM = dir·side·0.6. Band atoms have zero loadings.
- Total loading variance capped at 0.9 by rescaling. Single-atom blocks return p exactly.
- Variant `sp`: lT = lM = lV² = 0, lU² = clip(r_same, 0, 0.6), game legs unloaded (sd 1). Isolates same-player dependence from game script.
- Ticket = product of blocks (cross-game correlation measured as zero in CLA-087).

## Golden values (jq)

| Check | Value |
|---|---|
| SYN2 (same player, two 0.90 YES, lU² = 0.5) | 0.8314377788512504 (product 0.81) |
| SYN3 (home spread YES 0.80 + home player YES 0.90, lM = 0.3) | 0.7332615123197982 (product 0.72) |
| SYN4 (zero loadings, 0.9 × 0.8) | 0.7199999995895797; Gauss–Hermite weights sum to 1 − ~6e-10 |
| SYN5 (band 0.30 × total NO 0.90, aT = −0.85) | 0.2698638520499125 against exact 0.27: the 7-point rule loses about 1.4e-4 on a single heavily loaded game leg |
| SYN6 (five mixed atoms) | 0.5363892559643125 (product 0.5210568) |
| Real NBA block 26DEC21MEMNOP | pc 0.601161672 → ps 0.6160454522691918 |
| Real NHL block 26NOV28SJCOL | pc 0.5106 → ps 0.5161673918929013 |

## Port notes (desk-check against the jq)

- jq `group_by` is a stable sort; the port's `_group` and `_first_by` reproduce ordering, so products run in the same order. `min_by(.a)` ties only affect fields that are equal within an `lk` group.
- `miss_count_pmf` returns `[p, 1 − p]` for single-atom blocks so that pmf[0] matches `block_joint` exactly; for multi-atom blocks pmf[0] equals the joint up to float association (~1e-16).
- `shadow_row` takes `L` as `{sport: {rel: shrunk rho}}` for the slate date and derives both variants itself. `fill_multiple` from legs_keys is `contracts / stake`; `posted_multiple` is not on disk and is passed as null by the CLI.
- `PROT_MISSING_ON_YES_PROP` keys on `series` not ending in `PROT` for a player YES leg; legs_keys has `series` on every row.
- Added by the main thread after this README was written: stage_d_scoring.md (the four scoring programs and golden values), d_block_scores.json, b_rho_full_se.jsonl, c_blocks_full.jsonl / c_blocks_sp.jsonl (Stage C outputs, 4,273 rows each; 13 Dec 26 rows have ps null because a leg was asked at 1.00). The port now clamps p to [1e-4, 1-1e-4] in ninv and adds shadow fields n_stacked_player_legs, p_stack_haircut_shadow and recommended_anchor; those edits are not covered by fixtures.
