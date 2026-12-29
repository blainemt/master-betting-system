# CLA-346 scripts — leg-selection rules, bench-depth minutes stability

Written 2026-12-27 (packaging fork, 6:18–6:31 PM PT). Research only: no bet, database, production file or commit was touched. Results for games dated Dec 27 or later were not read; tonight's tickets appear with pre-bet fields only.

`python3` and `jq -f` are refused in this runner. Every `.jq` file here is a single-line program body that was executed by pasting it inline (`jq '<body>'`). `R` = `research/claude_architect/reports`.

## Run order

| # | File | Command shape | Input | Output |
|---|---|---|---|---|
| A | `pass_a_build_pg346.jq` | `jq -c -s` | `R/CLA-161_scripts/nba_bench_state.jsonl` | `pg346.jsonl` (7,578 player-games with as-of last-10 minutes window) |
| A1 | `pass_a1_short_long_rates.jq` | `jq -s -c` | `pg346.jsonl` | printed |
| B | `pass_b_minutes_comovement.jq` | `jq -s -c` | `pg346.jsonl` | printed |
| C0 | `pass_c0_build_hist_and_legs346.jq` | two bodies, blank line between. First: `jq -c -s` on `nba_bench_state.jsonl` → `hist346.json`. Second: `cat hist346.json R/CLA-161_scripts/nba_legs161.jsonl \| jq -c -n` → `legs346.jsonl` (13,591 legs) | | |
| C1 | `pass_c1_yes_class_band.jq` | `jq -s -c` | `legs346.jsonl` | printed |
| C3 | `pass_c3_pair_dependence.jq` | `jq -s -c` | `R/CLA-161_scripts/nba_legs161.jsonl` (needs the game id `g`, which `legs346.jsonl` does not carry; the first attempt on `legs346.jsonl` returned an empty list) | printed |
| C4 | `pass_c4_walk_forward.jq` | `jq -s -c` | `legs346.jsonl` | printed |
| D | `pass_d_placed_tickets.jq` | `cat hist346.json research/loss_autopsy/legs_all.jsonl \| jq -c -n` | | printed |
| F | `pass_f_spread_ot.jq` | `cat R/CLA-085_scripts/nba_feat.jsonl pg346.jsonl \| jq -c -n` | | printed |
| E | `pass_e_tonight_lint.jq` | `cat R/CLA-251_scripts/shadow_nba_2026-12-27.jsonl R/CLA-331_scripts/d27_tickets_prebet.jsonl \| jq -c -n` | | printed (superseded by the two stages below) |
| R1 | `stage_r1_legrules.jq` | `cat <feed> <tickets> \| jq -c -n` | same two files as E | `shadow_cla346_legrules_2026-12-27.jsonl` (1,427 rows) |
| R2 | `stage_r2_ticketlint.jq` | `cat <R1 output> <tickets> \| jq -c -n` | | `shadow_cla346_ticketlint_2026-12-27.jsonl` (28 `ticket` rows, then 8 `slate_player` rows) |

The pass bodies were saved from the session transcript, not re-run by the fork. R1 and R2 were run by the fork on the real inputs and on the fixture.

## Stage outputs

- Leg row, schema `cla346.minutes_stability_rules.v1`: one per NBA player ticket-leg. `player_key` is the lowercase letters-only name (the join key against the CLA-251 feed); `kalshi_player_key` is the ticket file's own key. Extra fields beyond the brief: `kalshi_player_key`, `team_stale_days`.
- Ticket row, schema `cla346.minutes_stability_ticket.v1`, `row_type: "ticket"`. Extra field: `n_vol_no_stale`.
- Slate row, schema `cla346.minutes_stability_slate.v1`, `row_type: "slate_player"`: one per player holding a `W_VOL_STARTER_NO` or `I_VOL_STARTER_NO_UNTESTED_MARKET` leg, with tickets, dollars (stakes of distinct tickets), share of the slate and `W_VOL_PLAYER_USD_CAP` when dollars exceed 25% of the slate.
- Every row has `blocks: []`, `action: "LOG_ONLY"`; leg rows have `prob_adjustment: 0`, `stake_shift_usd: 0`.

## Tonight (pre-bet only)

- 28 tickets, $80.88; 1,427 NBA player ticket-legs (1,247 YES, 180 NO); 28 unmatched (five names with accented letters).
- `E_YES_NOT_PROT`: 0. YES tiers: 212 `anchor_96`, 847 `filler_90_95`, 188 `sub90`. YES by `min_class`: stable 501, middle 459, non_starter 154, volatile 113, unknown 20.
- NO legs by market: steals 66, threes 38, blocks 20, points 18, double_double 17, rebounds 12, assists 8, other 1.
- Volatile-starter NO ticket-legs: 27, of which 12 are in tested markets (`W_VOL_STARTER_NO`) and 15 are steals, blocks or double-double (`I_VOL_STARTER_NO_UNTESTED_MARKET`). `W_SHORT2_NO`: 10.
- All of them sit on the four `D27_NBA_NO90` tickets ($13.37). No player exceeds 25% of the slate.

## Fixtures

- `fixtures_legs.jsonl`: 9 constructed feed rows, one non-player feed row, two tickets (`FX_A` 8 legs, `FX_B` 10 legs). Edges covered: ask exactly 0.955 and 0.895, null bid, `pmsd` exactly 6.0 and 5.99, `psr` exactly 0.5, `pn` 4, `n_short` 2 with `pmsd` 5, stale volatile starter, steals NO on a volatile starter, YES on a non-PROT series with `protected` false and null, `protected` true on a non-PROT series, an accented name, one player with two NO legs and two YES legs, a starter with null `pmsd`, a non-NBA leg, a NO game total in a game with NO player legs.
- `fixtures_stage_r1.jsonl`, `fixtures_stage_r2.jsonl`: stage outputs on the fixture. `fixtures_expected.jsonl` is the two concatenated (15 leg rows, 2 ticket rows, 2 slate rows).

## Defects found and behaviours to know

1. **Fixed.** R2 filed any row without `legs` under its `ticket_tag`; a feed row in the stream has none and would be filed under a null key. The reduce now ignores rows that are neither tickets nor leg rows. The real output is byte-identical before and after.
2. **Fixed in the stage (differs from pass E).** Pass E counted every NO leg on a volatile starter. The panel evidence covers points, rebounds, assists and threes only, so R1 splits tested markets (`W_VOL_STARTER_NO`, with `shadow_p`) from untested ones (`I_VOL_STARTER_NO_UNTESTED_MARKET`, no `shadow_p`).
3. **Guarded.** jq orders null below numbers, so a null ask or null `pmsd` would pass `< 0.955` or `< 4`. Both are checked for null first; a starter with null `pmsd` is `middle`.
4. **Guarded.** Two feed rows with the same name key would silently take the last row in pass E. R1 treats them as no match and adds `W_MIN_AMBIGUOUS_KEY` (0 tonight).
5. `max_no_per_game` and `max_no_per_team` count legs, not players; a player with two NO legs counts twice.
6. `I_VOL_STARTER_STALE` fires for any status other than `OK`, including `TEAM_CHANGED`.
7. `E_YES_NOT_PROT` needs both a non-PROT series and `protected` not true, as specified; `protected: true` on a non-PROT series therefore passes.
8. `KXNBAPRAPROT` (26 YES legs) and `KXNBA3DPROT` (1 NO leg) map to market `other`.
9. `W_VOL_PLAYER_USD_CAP` also fires for a player whose only flagged leg is in an untested market.
10. Accented names do not match the feed key: 28 ticket-legs on five players tonight.

## Not done

No Python port was written in this folder; the executed reference is the pair of jq stages. The CLA-251 module (`R/CLA-251_scripts/bench_minutes_stability.py`) remains the tested feed builder.
