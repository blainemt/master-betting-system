# CLA-799 scripts (worker 7, 2026-12-28, 11:25 to about 12:00 PT)

Research and shadow only. No SQLite, parquet, network, git, bet or RFQ. No result for a game on or after Dec 27 was read: every graded leg has a `26DEC2[1-6]` ticker token; injury snapshots stop at 2026-12-27T02:15:23Z (Dec 26 18:15 PT).

`python3` needed approval in this runner, so **the Python prototype and its tests were written but not executed here**. Every number in the report comes from inline `jq` programs (below) that implement the same arithmetic. The unit-test expected values were computed with those jq programs, so a first `python3 -m unittest test_cla799_live_sharp` run is the parity check.

`R` = `/workspace/master-betting/research/claude_architect/reports`.

## Files

| File | Rows | Content |
|---|---:|---|
| `cla799_live_sharp.py` | — | Prototype: NB inversion, L1–L6, injury feed (changes + returns), live/shadow gates, pre-bet audit, Dabble 16-leg check, `--replay`, `--selftest` |
| `test_cla799_live_sharp.py` | 17 tests | unittest; fixtures are real Dec 21 legs |
| `trk_base.jsonl` | 3,291 | Tracked tight legs (`src` trk/d26, width ≤ 5c, Dec 21–26) whose `t+sd` was never placed; `pwf` (CLA-684 walk-forward) + `onb`, `osnap`, `qt` (CLA-659 e1) |
| `close_main_inv.jsonl` | 3,841 | Close two-way main-line inversion (`pcm`, `cn0`, `cp0`, `cnb`, `csnap`) for tracked + placed legs |
| `inj_returns_raw.json` | 83 events | ESPN list removals persisting 2 snapshots (30 snapshots after partial-pull filter) |
| `x799_legs.jsonl` | 3,841 | Unified extract: placed (550, from CLA-775 `x775d`) + tracked (3,291), with `pcm`, `cnb`, return windows `r_own`, `r_own_out`, `r_opp`, `self_ret` |
| `shadow_cla799_legs.jsonl` | 3,841 | Shadow rows, schema `cla799.live_sharp_leg.v2` (jq twin of `replay_row`) |

## Stage programs

1. `trk_base.jsonl`: `cat R/CLA-659_scripts/e1_legs_asof.jsonl R/CLA-684_scripts/w1_wf.jsonl | jq -n -c 'reduce inputs …'` — e1 rows give `{onb, osnap, qt}` keyed `t:sd:src` and the placed key set `P[t:sd]` (src plc/p26); w1_wf rows with `d ≥ 2026-12-21`, src trk/d26, `b != null`, `a − b ≤ 0.0501`, not in `P`, `unique_by([t,sd])`.
2. `close_main_inv.jsonl`: input `cat w1_params.json close_twoway.jsonl(CLA-775) trk_base.jsonl x775c.jsonl`. Close rows grouped by `d:fam:k1`; a key shared by 2+ player names → null; keep `snap < tip`; main = `min_by([|pw2 − 0.5|, −nb2])`. Leg key = ticker segment 3, trailing digits removed, lower-cased, first hit among `[2:]`, `[3:]`, `[4:]`. `pcm = sg(lg(clip(side(nbsf(n; solve(cn0; cp0; r); r)))) + sh[side])` with that date's `r[fam]`, `sh`.
   - **Check:** on placed legs, 542 of 546 CLA-775 `pcm` values reproduced with max abs difference 0; 4 present only in CLA-775. Tracked: 3,252 of 3,291 joined.
3. `inj_returns_raw.json`: `cat data/raw/nba_v2/injuries/2026-12-2[0-6]_T*.json | jq -c '{ts, nt, L}' | jq -s -c '…'` — keep `ts ≤ 1798337723`, drop snapshots with `nt < median − 3`, a return = entry in snapshot k with non-null status absent from snapshots k+1 and k+2; event time = snapshot k+1. Check: 30 snapshots (2026-12-20T23:56Z to 2026-12-27T02:15Z), 83 returns (55 prev DTD, 28 prev Out), 4 where the whole team left the list.
4. `x799_legs.jsonl`: input `cat inj_returns_raw.json x775d.jsonl trk_base.jsonl close_main_inv.jsonl`, routed by `has("R")`, `has("tmok")`, `has("old")`, else tracked. Placed `a` = `ab` when `a < 0.96` and `ab` non-null. Tracked `tip` = game tip from the placed rows (2,436 of 3,291 tracked legs get one). Windows exclude the player himself: `r_own` = own-team returns with `osnap < te ≤ tip`; `r_own_out` = subset with prev Out; `r_opp`; `self_ret` = player's own return within 72 h before tip (placed only; tracked rows have no name). Team map Kalshi code → ESPN name is the `KALSHI_TO_ESPN_NBA` dict in the prototype.
5. `shadow_cla799_legs.jsonl`: one `jq -c` over `x799_legs.jsonl`, same branch order as `replay_row()`.
   - **Check:** placed `gate_live` BLOCK_R1_floor_96c 479 (391 hit), R1_PASS 24 (24), V3_TIMING_UNVERIFIED 47 (47) — identical to CLA-775. Shadow: placed R2_KEPT 151 (136), V1_BLOCK 72 (51), NOT_EVALUATED_L2 15 (15), R1 71 (71); tracked R2_KEPT 633 (592), V1_BLOCK 81 (60), NOT_EVALUATED_L2 47 (45), R1 243 (229). `steam_rescue_shadow` true 46 (36 hit).

## Analysis helpers

- `cz(A)`: CLA-731's game-clustered difference of two means (rows carry `v`, `y`, `g`).
- `rz(A)`: mean of `y − ask` with game-clustered SE.
- Band = `0.90 ≤ a < 0.96`; placed band additionally requires tier KEPT/VET (238 legs; CLA-775's 240 includes 2 legs later bought at 96c+).

## Check values (report sections)

- Tracked V1 (761 band legs, 41 games): vetoed 65/86, kept 632/675, −18.0 pp, z −3.68. One book: 5/5 vs 40/42. Two+ books: 60/81 vs 592/633, −19.4, z −3.65.
- Tracked L1 (701 legs, ≥ 2 books, close joined): cells VM 27/34, Vm 33/47, vM 9/10, vm 570/610. Open −19.3 (z −3.63); close −10.0 (−1.51); either −17.6 (−3.75); close within V +9.2 (+0.83). Brier ask 0.0804, mid 0.0801, pwf 0.0788, pcm 0.0790.
- Rescue: tracked 26/34 at ask 91.9; pooled 36/46 at 92.0 (−13.7 pp, z −1.69).
- Pooled (923 legs, 40 games): open −20.2 (z −4.18); vetoed residual −19.3 (z −4.03); kept residual +0.3 (z +0.21).
- Returns: kept with an Out teammate returning 132/148 vs 442/475 (−3.9, z −0.88).

## Traps

- `w1_wf.jsonl` has no book count or snapshot time; join `e1_legs_asof.jsonl` on `t:sd:src`, not `t` (a ticker can be both tracked and placed).
- Tracked rows have no player name, so `self_ret` and own-player status are placed-only.
- jq `index()` inside a filter whose input is an array: bind the needle first (`.tm as $tt | ($T1|index($tt))`), else jq tries to index the array with a string.
