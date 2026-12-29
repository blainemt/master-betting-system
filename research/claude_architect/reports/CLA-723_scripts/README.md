# CLA-723 scripts: leg-selection rules from CLA-687 (pricing, devig, execution), pass 2

All passes ran on 2026-12-28 between about 08:17 and 08:35 PT as inline single-line `jq` programs. In this runner `python3` needs approval and `jq -f` is refused. So `cla723_leg_rules.py` and its `unittest` suite have **not been executed**, and the `.jq` files in `programs/` are saved copies for reading or pasting. No SQLite database, `-wal`/`-shm` file or parquet was opened, and no Dec 27+ outcome was read: `lp687` stops at Dec 26 and `placed_asof` at Dec 23.

## Inputs (read-only sibling extracts)

| Input | Rows | Used by |
|---|---|---|
| `../CLA-687_scripts/lp687.jsonl` | 30,584 legs (tight pregame quotes, Dec 3–26; fields `hf/hp/hl` = 2 × mid in cents for the first/previous/last tight quote; `al`/`bl` last ask/bid; `cl` cal_p; `n` quote count; `hmin/hmax` path range) | n2, n3, n5, n5c, n6, n7, n8, n8b, n9, n10, n10b |
| `../CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs (non-NFL, Dec 1–23; `c` ticket, `a` fill ask, `y` result, `cls`, `prot`, `tn`, `tw`) | n4, n4b |
| `../CLA-715_scripts/tickets715.json` | 131 fully priced tickets (`n` legs, `pa` = Π ask, `tw`) | ladder_tickets_summary |

## Outputs

| File | Rows | What it holds |
|---|---|---|
| `n2_switch_vs_tighter.json` | 3 keys (`cells` 11, `drop` 2, `supply`) | Safest vs tighter rung calibration by side × band; price drop from rung 1 to rung 2; supply of other players at 90c+ |
| `n3_dabble_caps.json` | 11 arms | Dabble 16 daily replay by band × per-game cap × side: hits, expected, all-16, dispersion |
| `n4_placed_rule_flags.json` | 3 keys (`rows` 12 flags) | Placed-leg rule flags: ticket-leg excess misses and de-duplicated unique-leg hit − ask with game-clustered z |
| `n4b_ticket_clean_dirty.json` | 2 | Ticket level: clean (no NCAAB / PROT<96 / unprotected YES / 98c+) vs dirty tickets |
| `n5_ladder_feasibility.json` | 10 arms | Kappa or mid ordered ladder build 100/250/500/1000x per date (FIXED program, see bug note) |
| `n5c_ladder_safest_rung.json` | 7 arms | n5 re-run with the per-player leg restricted to the safest rung per stem (fork defect D1) |
| `n6_width_tax.json` | 5 | Calibration and ln(ask) − ln(mid) per leg by quote width (2–10 hc) |
| `n7_admission_split_half.json` | 5 arms × 5 subsets | Admission floors 0.85 / 0.90 by side, split halves (Dec 3–14 / Dec 15–26), sport; Brier for mid, ask, cal_p |
| `n8_pair_dependence.json` | 6 | Pairwise joint misses vs product of mids among 90c+ legs (diff game sampled; same/opp team; same/mixed side) |
| `n8b_same_team_cluster.json` | 7 | Same-team same-side joint-miss excess with team-game cluster SE, by sport, half, side |
| `n9_worked_example_dec26.json` | 4 keys | Dec 26 worked example: veto counts, eligible players, Dabble 16, 100x kappa ticket |
| `n10_rescreen_stale.json` | 7 cells | Screen-time first mid vs last mid for legs that fell / rose / stayed |
| `n10b_stability_split_half.json` | 8 | Quote-path stability class × half |
| `multiple_testing_ledger.jsonl` | 9 (8 families + total) | 136 looks, 0 promoted |
| `cla723_leg_rules.py` | | Python port (stdlib only), schema `cla723.leg_rules.v1`, with `unittest` fixtures. **UNEXECUTED.** |
| `programs/*.jq` | 14 | The program bodies exactly as run |

## How to run (inline; `jq -f` is refused here)

Paste the body of `programs/<name>.jq` as the single-quoted program:

```
jq -s -c '<body of programs/n3_dabble_caps.jq>' /workspace/master-betting/research/claude_architect/reports/CLA-687_scripts/lp687.jsonl > .../CLA-723_scripts/n3_dabble_caps.json
```

- `lp687.jsonl` input (with `-s`): n2, n3, n5, n5c, n6, n7, n8, n8b, n9, n10, n10b.
- `placed_asof.jsonl` input (with `-s`): n4, n4b.
- `tickets715.json` input (no `-s`; the file is already an array): ladder_tickets_summary.
- Where `jq -f` works: `jq -s -c -f programs/n3_dabble_caps.jq <input> > out.json`.
- Python: `python3 cla723_leg_rules.py` runs the tests (never run so far).

## Bug note (n5)

The first two ladder runs (the first `n5_ladder_feasibility.json` and `n5b_ladder_variants.json`) used `($s.out|map(.M)|index(.))` inside a `map` over the rung targets. There, `.` is the array, not the target, so `index` is non-null as soon as any rung exists. Every rung after the first one reached was dropped, so 250x, 500x and 1000x all showed 0 feasible. The fixed program binds `. as $M` and tests `($have|index([$M]))`. `n5_ladder_feasibility.json` was overwritten with the fixed run. `n5b_ladder_variants.json` was superseded and deleted. Its 100x numbers matched the fixed run, and its `pool_mean` in the very first n5 run (4) was an object-key count, fixed by binding `length` before the reduce.

## Golden values

- n2: tighter NO rungs 85–90 hit 88.8 vs mid 86.9 (+1.9, SE 1.8, 347 legs); safest NO 90–95 92.5 vs 92.2 (2,383). Rung 1 to rung 2 mean mid: YES 93 to 75.6 (654 stems, only 1 rung-2 at 90c+); NO 94 to 79 (2,627 stems). Supply: mean 82 other stems at 90c+ per date × sport × side (min 9).
- n3: uncapped 0.85–0.97 all sides: 19 dates, 15.11 hits vs 15.36 expected, all-16 6 vs 10.12 expected, dispersion 0.87. Cap 2: 13 dates, 15.00 vs 15.37. Cap 1: 5 dates.
- n4: 7,233 priced ticket-legs, 130.7 excess misses vs ask. Unique legs: PROT YES < 96c −4.9 pp (392 legs, z −1.92); NCAAB −3.0 (634, z −1.51); unprotected YES −0.9 (1,031); player NO ceilings +0.1 (2,185); game share > 3 −1.0 (2,840, z −1.37); clean +0.1 (2,394). No ticket had two rungs of one player-stat-side (f_stack 0, from the second run).
- n4b: dirty 122 tickets, 5.20 misses vs 4.62 expected (+0.58 per ticket), 1 win vs 4.99 expected; clean 9 tickets on 2 dates, 4.33 vs 4.75.
- ladder_tickets_summary: 131 tickets, legs p25/p50/p75 20/34/47, Π(1/ask) 67/164/643, 1 win vs 5.16 expected at the ask.
- n5 (fixed; 0.85 floor, cap 3, kappa order): 100x feasible 11/19 dates, 33.1 legs, P(win) at mid 0.0079, R_mid 0.83; 250x 8, R 0.79; 500x 5, R 0.77; 1000x 4, 51.5 legs, R 0.74. Mid order (0.85, cap 3): 100x 1/19, R 0.50. 0.90 floor, no cap, kappa: 100x 12/19, 57.8 legs, R 0.70; mid order 77.9 legs, R 0.50.
- n6: width 2 hc tax 0.0055 log per leg (3,855 legs, hit 90.5 vs mid 90.1); 4 hc 0.011; 6 hc 0.0165; 8 hc 0.022; 10 hc 0.0275 (hit 89.4 vs mid 89.9).
- n7: floor 0.90 all sides: 3,102 legs, hit 93.4 vs mid 93.0 (+0.4, SE 0.5), H1 −0.7 (SE 0.7), H2 +1.4 (SE 0.7); Brier mid 0.06185, ask 0.06184, cal 0.06176. YES (ask ≥ 0.96): 84 legs, 95.2 vs 95.5.
- n8b: same-team same-side 3,187 pairs, 385 clusters, 25 joint misses vs 12.8 expected, excess 12.2 (SE 6.8); H1 11.1 (5.8), H2 1.1 (3.6).
- n9 (Dec 26): vetoes V_BELOW_FLOOR 659, V_PROT_UNDER_96 129, V_98C_FILLER 23; 229 eligible players. Dabble 16: 16/16 hit, expected 15.24, P(all 16) 0.459. 100x: 33 legs, 107.5x, P(win) at mid 0.0077, 9 misses.
- n10: screened at 90c+ and fell 2c+: 238 legs, hit 89.9, first mid 92.9 (−3.0, SE 2.0), last mid 89.6 (+0.3). Rose 2c+ (85 screen): +2.4 vs first, −0.3 vs last.
- n10b: moved-and-returned H1 +0.5 (SE 1.1), H2 +3.4 (SE 1.0); flat path H1 −1.0, H2 +1.1.

## Fork defect check

The packaging fork desk-checked every stage against the data. Defects that change a reported number are marked **CHANGES**.

- **D1 (CHANGES n5).** In n5 the per-player leg is `max_by(.k)` over all of that player's rungs and stats. Kappa favours lower prices, so it can pick a **tighter rung** of a player whose safer rung is admitted, which the standing rule forbids. n9 already does it correctly (safest rung per stem first). `n5c_ladder_safest_rung.json` re-runs n5 with the safest rung per (date, stem, side) first, then max kappa per player:
  - 0.85, cap 3, kappa: 100x 33.1 → 33.5 legs, R 0.83 → 0.82; 250x R 0.79 (same); 1000x R 0.74 (same).
  - 0.90, no cap: 100x 57.8 → 58.2 legs, R 0.70 (same); 1000x R 0.58 → 0.57.
  - **0.85, cap 2, kappa: 100x realized wins 1 → 0.** The one realized all-hit ticket in n5 depended on a tighter-rung pick.
  - Mid-order arms: R 0.50 unchanged.
  - The conclusions hold (kappa about 1.6x mid order; 85c floor beats 90c at a fixed multiplier). Quote n5c numbers where the safest-rung rule is assumed.
- **D2 (CHANGES n9 Dabble worked example).** In n9 the Dabble 16 is drawn from `$E`, where each player's leg is the **max-kappa** leg, and is only then ranked by mid. n3 and the stated rule pick each player's highest-mid leg inside the 0.85–0.97 band. Re-run with the n3 logic (band filter, safest rung per stem, max mid per player, cap 3): **15/16 hit, expected 15.40, P(all 16) 0.540**, against n9's 16/16, 15.24 and 0.459, with a different set of 16 players (NBA-heavy at 0.97 instead of the NHL 0.955–0.96 points NO legs). The n9 Kalshi 100x example is unaffected.
- **D3 (no number change).** The n8 `diff_game` sampling keeps pairs whose first leg's game id ends in '1' or '8' (char codes 49 and 56 are 0 mod 7), about 20% of games, not 1/7. The control ratio is only a baseline, so this is noise, not bias. The diff-game ratios (0.73 same side, 0.36 mixed) sit below 1 mostly because these legs out-hit their mids (6.6% misses vs 7.0% expected), so compare same-team cells with the cluster excess in n8b, not with the ratio 1.0.
- **D4 (no number change).** PROT substring trap: `placed_asof.prot` is `ticker|test("PROT")`, so 9 Aliaksei Protas legs are marked prot = true. All 9 are NO legs, and every PROT flag in n4/n4b requires `side == "yes"`, so no count changes. The Python port tests the series suffix instead.
- **D5 (no number change).** Null-team check: none of the 3,914 rows in the n8/n8b universe has a null `tm`, so `null == null` cannot fake a same-team pair.
- **D6 (minor).** In n3, n9 and n5, ties in `sort_by(0 - .hl)` keep `group_by` order (sport, then game id, then player), so at equal mid NBA legs come before NHL legs. This could shift which legs fill the last Dabble slots on a tie, not the expected hits.
- **D7 (minor).** n2 `supply` counts stems (player × stat), not players, so 82 per cell overstates distinct players by about 2–3x. There is still at least 9 per cell, so the "a switch is always available" reading stands.
- **D8 (minor).** n4 games come from the ticker event code (`split("-")[1]`). Legs of one game in different series share the code, which is what we want. n4 `f_game4` counts every leg family on the ticket from that event.
- **D9 (minor).** In n7 and n10 the eligibility filter de-duplicates to the safest rung per stem (n7 only), not one per player, so a player can appear for several stats. These cells are calibration cells, not ticket builds.
