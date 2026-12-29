# CLA-334 scripts: NHL shot-attempt-to-SOG leg rules (shadow only)

Everything here reads JSON / JSONL extracts and writes only into this folder. No SQLite database, parquet
file, network source or production module was opened. Nothing here places, sizes or blocks a bet: every
output row carries `action: "NONE"`, `gate_decision_changed: false`, `max_stake_change_usd: 0`.

The analysis programs behind the report tables (pair dependence, miss attribution, floor bands, walk-forward)
are in **`analysis_passes.md`** (written by the main thread); their outputs are the `res_A` … `res_T` files.

## What ran and what did not

`python3` and `jq -f` are refused in the worker session (2026-12-27).

| File | Executed here? | How |
|---|---|---|
| `stage_r_rules.jq` | Yes, inline | Re-run on the real slate: output byte-identical (`cmp`) to `shadow_rules_2026-12-27.jsonl` (48 rows) |
| `stage_r_rules_fixed.jq` | Yes, inline | Real slate → `shadow_rules_2026-12-27_fixed.jsonl`; fixture → `tests/expected_stage_r_fixed.jsonl` |
| `stage_pm_classify.jq` | Yes, inline | `floor_legs.jsonl` → `floor_legs_pm.jsonl`, counts in `res_PM_counts.json` |
| `stage_t_ticket_lint.jq` | Yes, inline | Fixtures only → `tests/expected_tickets.jsonl` (no real ticket carries a SOG leg) |
| `cla334_sog_leg_rules.py`, `test_cla334_sog_leg_rules.py` | **No** | Desk-checked port and 23 unittest cases. Run `python3 cla334_sog_leg_rules.py --selftest` and `python3 -m unittest test_cla334_sog_leg_rules -v` first |

The saved `.jq` files are the executed programs re-flowed over several lines. To run one, join its lines and
paste the body inside single quotes (no apostrophes, no comments in any of them).

## Run order

`R=research/claude_architect/reports`, `OUT=$R/CLA-334_scripts` (type the paths out; shell variables are
refused in the runner).

```
jq -s -c '<stage_r_rules.jq>'        $R/CLA-239_scripts/shadow_nhl01_<date>.jsonl          > $OUT/shadow_rules_<date>.jsonl
jq -s -c '<stage_r_rules_fixed.jq>'  $R/CLA-239_scripts/shadow_nhl01_<date>.jsonl          > $OUT/shadow_rules_<date>_fixed.jsonl
jq -c    '<stage_pm_classify.jq>'    $OUT/floor_legs.jsonl                                 > $OUT/floor_legs_pm.jsonl
cat $OUT/shadow_rules_<date>_fixed.jsonl <tickets.jsonl> | jq -s -c '<stage_t_ticket_lint.jq>' > <ticket rows>
```

Stage R input is the CLA-239 stage C shadow file (`cla239.nhl01.v1` player rows). Stage T takes rule rows
(`row_type: "leg"`) and ticket rows (`row_type: "ticket"`, `product` one of `kalshi_100x`, `kalshi_250x`,
`kalshi_500x`, `kalshi_1000x`, `dabble_16`) in one slurped array.

## Defects found in `stage_r_rules.jq` (the program that produced `shadow_rules_2026-12-27.jsonl`)

None of them changes a row on the real Dec 27 slate: the fixed stage gives the same 48 players, tiers
(31 BELOW_BAR, 6 CORE, 1 HOLD, 10 WATCH), reasons, ranks and 14 `cap_ok` rows. They show on the fixture.

| # | Behaviour | Fixture row | Fixed variant |
|---|---|---|---|
| 1 | The game cap ranks every eligible leg, including legs already out on the team cap, so a game with 3 eligible legs on one team and 1 on the other passes only 2 legs where the cap allows 3 | `9004` game_rank 4, `cap_ok` false | New `game_rank_capped` ranks only team-cap passers; `cap_ok = game_rank_capped <= 3` |
| 2 | A player listed twice is emitted twice and takes two cap slots | `9012` twice | Dedupe on event + player, keep the lower `p_min` |
| 3 | Rank ties fall to input order | `9013` ahead of `9012` | Tie-break on `player_id` |
| 4 | `rungs[0]` is read as rung 1 without checking `k` | `9018` (first rung is `k: 2`) emitted as a rung-1 CORE leg | Select the rung with `k == 1`; drop the player if absent |
| 5 | A null `p_blend` makes `min` null and the player disappears with no row | `9014` | Row kept as HOLD with `P_BLEND_MISSING`, `p_min = p_prod` |
| 6 | Missing `att_pg` / `conv_ratio` are reported as `ATT_PG_LT_5_5` / `CONV_LO` (with `conv_class` null) | `9017` | `ATT_PG_MISSING` / `CONV_MISSING` |
| 7 | Grouping uses `event_id + "\|" + team`; a numeric `event_id` would raise | — | `tostring` on ids |

Checked and fine: thresholds are inclusive (`p_min` 0.93, `att_pg` 5.5, `conv_ratio` 0.986 all pass; 14 days
is fresh, 15 is HOLD; 1.030 is MID, 1.031 HI); null `days_since_player_game` gives HOLD; a forecast stamped at
or after the start gives HOLD; an empty slate returns no rows and no error; BELOW_BAR is decided before HOLD.

Not fixed, by design or for want of a better input: `c_pregame` compares the first 19 characters of two
timestamp strings, so it assumes both are UTC with a `T` separator; `class_hit_backtest` is a constant per
tier taken from the in-sample table; `venue` is a constant (no board is read).

Stage T notes: an unknown `product` string gets no product-specific check (no violation is raised for it);
a SOG YES leg with a null `rung` is treated as rung 1; duplicate rule rows for one event + player resolve to
the last one read; team / game / count caps count SOG legs of both sides, while rung, rules-membership and
WATCH checks apply to YES legs only.

Stage PM note: classes follow the report definitions in order, so a miss with attempts but no blocked and no
missed shot would be `MISS_CONV_BLOCKED`. That needs the play-by-play SOG count to exceed the box score; the
extra field `pbp_sog_gt_box` marks it (2 of 961 real rows, 1 of them a miss; no real miss has both counts zero).

## Results reproduced by the stages

- `res_PM_counts.json`: 961 floors; 893 HIT, 7 MISS_VOLUME, 61 conversion misses (9 blocked-only, 16
  missed-only, 36 mixed). Ice time under 70% of the as-of mean: 9 of 889 hits, 3 of 67 misses (5 rows unknown).

## Files

| File | Rows | Content |
|---|---:|---|
| `analysis_passes.md` | | Main-thread analysis programs (passes A–F, T) |
| `floor_legs.jsonl` | 961 | Production 90%+ 1+ SOG floors, Nov 1–Dec 22, with attempts, blocked, missed, ice-time flag |
| `floor_legs_pm.jsonl` | 961 | The same plus `pm_class`, `toi_short`, `pbp_sog_gt_box` |
| `res_A_pair_dependence.json`, `res_B_miss_attribution.json`, `res_D_floor_bands.json`, `res_E_walkforward_rule.json`, `res_F_walkforward_composite.json`, `res_T_team_goals.json` | | Main-thread result files |
| `res_PM_counts.json` | | Post-mortem class counts |
| `shadow_rules_2026-12-27.jsonl` | 48 | Stage R on the Dec 27 slate (`cla334.rules.v1`), as run by the main thread |
| `shadow_rules_2026-12-27_fixed.jsonl` | 48 | Fixed stage on the same input; adds `checks.c_blend` and `game_rank_capped` |
| `stage_r_rules.jq`, `stage_r_rules_fixed.jq`, `stage_pm_classify.jq`, `stage_t_ticket_lint.jq` | | Stage programs |
| `cla334_sog_leg_rules.py`, `test_cla334_sog_leg_rules.py` | | Unexecuted port (`rule_rows(rows, fixed)`, `pm_classify`, `ticket_lint`, `--selftest`) and tests |
| `tests/fixture_shadow_players.jsonl` | 18 | Synthetic `cla239.nhl01.v1` player rows, one per branch |
| `tests/expected_stage_r.jsonl`, `tests/expected_stage_r_fixed.jsonl` | 15, 14 | jq outputs of the original and fixed stage |
| `tests/fixture_pm.jsonl`, `tests/expected_pm.jsonl` | 10, 10 | Post-mortem fixtures and jq output |
| `tests/fixture_rule_rows_extra.jsonl` | 4 | Extra CORE rule rows so each ticket violation can be isolated |
| `tests/fixture_tickets.jsonl`, `tests/expected_tickets.jsonl` | 15, 15 | Two clean tickets, one per violation, a boundary case and an empty ticket; jq output (`cla334.ticket.v1`) |
| `err_*.txt` | 0 bytes | Empty stderr captures from the main-thread passes |

## Added by the main thread after packaging (2026-12-27, 4:48 PM PT)

- stage_t_ticket_lint_v2.jq is the reference ticket lint. It differs from stage_t_ticket_lint.jq in two ways: expected SOG misses and the block probability use the rule row p_min (not class_hit_backtest), and it adds the flag SOG_MISS_BUDGET (expected misses above 0.20 on a Kalshi product, above 0.35 on dabble_16). It ran inline on the fixture inputs (tests/expected_stage_r_fixed.jsonl + tests/fixture_rule_rows_extra.jsonl + tests/fixture_tickets.jsonl) into tests/expected_tickets_v2.jsonl: all 15 verdicts match the first lint; T05, T09a and T09b gain SOG_MISS_BUDGET.
- example_tickets_2026-12-27.jsonl holds three illustrative tickets built from shadow_rules_2026-12-27_fixed.jsonl (they are not real tickets); example_ticket_rows_2026-12-27.jsonl is the v2 lint output for them.
- The Python port ticket_lint still follows the first lint file; port the two v2 changes and compare against tests/expected_tickets_v2.jsonl before use.
