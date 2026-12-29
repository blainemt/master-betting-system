# CLA-347 scripts: tempo suppression and pace control, leg-selection rules

Built 2026-12-27 by Claude Architect Worker 5. Report: `../cla-347_leg_selection_rules_tempo_suppression_and_pace_control.md`.

**What ran and what did not.** Python is refused in this runner (`python3 <file>` and `python3 -c` both), as are `jq -f` and DuckDB. Every number and output file came from single-line jq programs pasted inline between single quotes. `stage_r_pace_rules.jq` holds the text of the stage as it ran inline; it was not run from file. `cla347_pace_rules.py` is a port that has **never been executed**; run `python3 cla347_pace_rules.py --selftest` in a normal shell before relying on it. No database was opened, no production file was edited, no network call was made, and no result for a game dated December 27 or later was read. The December 27 rows used by the stage are pre-game features and closing lines only.

`R` = `research/claude_architect/reports`, `S` = this folder.

## Inputs (all built by earlier briefs)

| File | Rows | Used for |
|---|---:|---|
| `R/CLA-253_scripts/legs253.jsonl` | 13,174 | NBA graded Kalshi legs, Dec 3 to Dec 25, 2026 (12,818 tracked panel, 356 Protected), with pre-game pace features `p.poss_exp`, `p.apl_exp`, `p.apl_g`, `p.opp_apld`, `p.Lapl` |
| `R/CLA-253_scripts/pm253.jsonl` | 13,174 | Same legs with realised possessions and overtime (10,490 rows have them) |
| `R/CLA-085_scripts/nba_feat.jsonl` | 344 | NBA games Oct 20 to Dec 25, 2026: closing total and spread, total residual `tres`, overtime, as-of team pace |
| `R/CLA-120_scripts/gf26.jsonl` | 601 lines | NHL games 2026-27: final total, realised shot-event counts `R.xh.n`, `R.xa.n`; 433 games enter the test (both teams with 8+ earlier games, 30+ earlier games for the cuts) |
| `R/CLA-253_scripts/shadow_poss_nba_2026-12-27.jsonl` | 24 game-side rows | Pre-game pace rows for the stage |

## Outputs

| File | Content |
|---|---|
| `res_a1_nba_pace_cells.json` | Hit rate against the mid by as-of pace third and by opponent suppression third, overall and by market |
| `res_a2_nba_pace_walkforward.json` | Walk-forward Brier: mid alone against mid plus pace-cell offset |
| `res_a3_nba_pace_shock.json` | Hit rate by realised pace shock third and overtime (post-mortem only) |
| `res_a4_nba_same_game_pairs.json` | Same-game pair correlation, before and after removing the pace shock |
| `res_a5_nba_priority_cells.json` | 90c+ band and points floors by pace third (the Protected and right-tail cells are empty there; see a6) |
| `res_a6_nba_prot_mismatch_crossgame.json` | Protected legs by pace third against the ask; pace-mismatch cells; cross-game same-slate correlation |
| `res_b1_nba_totals_by_pace.json` | NBA total residual spread and tail rates by as-of pace third and pace mismatch |
| `res_b2_nba_overtime_by_spread.json` | NBA overtime counts, points added, tails by spread and total band |
| `res_b3_nba_total_tails_by_spread_halves.json` | NBA total tails by spread band in two halves of the season |
| `res_b4_nba_close_spread_walkforward.json` | Walk-forward test of the close-spread band rate on legs 20 points from the close |
| `res_c1_nhl_event_rate_tails.json` | NHL tail-total rates by as-of shot-event third |
| `fixtures_tickets_2026-12-27.jsonl` | Five lint fixtures (three Kalshi at $2.50, two Dabble at $5.00). Player names are placeholders. Not tickets to place |
| `shadow_cla347_pace_rules_2026-12-27.jsonl` | Stage output: 12 game rows, 5 ticket rows, 1 wave row |
| `analysis_passes.md` | The jq program text of every pass |

## Commands

```
# analysis passes (program text in analysis_passes.md)
jq -s -c '<pass a1|a2|a5|a6>' R/CLA-253_scripts/legs253.jsonl
jq -s -c '<pass a3|a4>'       R/CLA-253_scripts/pm253.jsonl
jq -s -c '<pass b1|b2|b3|b4>' R/CLA-085_scripts/nba_feat.jsonl
jq -s -c '<pass c1>'          R/CLA-120_scripts/gf26.jsonl
# rule and lint stage
cat R/CLA-253_scripts/shadow_poss_nba_<slate>.jsonl tickets.jsonl | jq -s -c '<stage_r_pace_rules.jq>' > S/shadow_cla347_pace_rules_<slate>.jsonl
# Python port (not yet run)
python3 S/cla347_pace_rules.py --selftest
cat R/CLA-253_scripts/shadow_poss_nba_<slate>.jsonl tickets.jsonl | python3 S/cla347_pace_rules.py
```

## Golden values

| Check | Value |
|---|---|
| Leg filter (graded, bid present, width under 5c, ask 85c+) | 6,110 legs: 1,875 YES, 4,235 NO; 112 games, 17 slates; 5,104 legs on the 12 slates with pace thirds |
| YES floors by pace third (a1) | SLOW 696 legs 90.5% against 89.0c mid; MID 610, 89.0% against 89.3c; FAST 279, 88.2% against 89.3c |
| Walk-forward (a2) | 4,242 legs, 10 slates: Brier 0.08624 mid, 0.08641 with pace offset; 2 of 10 slates better |
| Realised shock (a3) | 88 games, shock SD 3.74 possessions; YES floors 90.5% SHORT, 91.5% MID, 89.3% LONG |
| Same-game pairs (a4) | 4,536 unique legs; six cells between -0.015 and +0.012 |
| Cross-game (a6) | 4,715 unique legs, 12 slates: -0.0002 (SE 0.0005) |
| Protected YES (a6) | 351 legs, 29 games: 85.2% against an 88.9c ask |
| Close-spread under tail (b3) | Total 20+ under the close: 21 of 126 games with spread under 4; 15 of 218 otherwise |
| Walk-forward (b4) | 237 games: YES Over minus 20 hit 88.4% (86 close) and 95.4% (151 wide); Brier 0.07078 to 0.06983, z -0.62 |
| NHL (c1) | 433 games: NO Over 9.5 at 90.9%, 92.4%, 90.7% by event third |
| Stage, Dec 27 | 12 games: 4 SLOW, 5 MID, 3 FAST; 5 MISMATCH; 4 close-spread; fixtures PASS, BLOCK, BLOCK, BLOCK, PASS |

## Traps

- Protected rows in `legs253.jsonl` have a null `bid`; any `ask - bid` filter must test for it first, and Protected legs can only be scored against the ask.
- `gf26.jsonl` ends with rows that have no `h`; select `.h != null` before building team state.
- `poss_exp` runs about 1.4 possessions above the realised count in this sample; the shock thirds are cut on the raw difference, so they are relative, not signed around zero.
- The pace thirds in a1, a2, a5 and a6 use expanding cuts from earlier slates only (first 5 slates are burn-in). The stage freezes the cuts from games before Dec 25: 98.50 and 100.50 possessions; 0.1697 and 0.3433 seconds.
- Expanding thirds are uneven: in b1 the SLOW cell holds 99 of 190 games because early-season pace estimates start at the league default.
- The wave cap is not evaluated under 8 Kalshi tickets; with the three fixtures every game is above 25%.
- `date` in this runner advanced about 7 minutes while the work felt like 35; check it before cutting scope.
