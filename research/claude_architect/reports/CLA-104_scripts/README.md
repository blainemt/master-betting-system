# CLA-104 helper notes

All work was read-only and ran from the repo root on 2026-12-26 PT (22:02–22:35). Python and DuckDB are refused in this runner, so every pass was an inline single-line `jq` program. No SQLite file or parquet file was opened. `jq -f` is refused, so the programs are described below by input, grouping and formula instead of being saved as `.jq` files.

## Files

| File | Rows | Origin | Fields |
|---|---|---|---|
| `legs_u.jsonl` | 7,669 | Inherited from an interrupted earlier run of this brief (21:38–21:55); its programs were not saved | `k` ticker and side joined by a pipe, `sp` (nba, nhl, nfl, cbb, cfb), `st` stat, `s` side, `prot`, `a` ask at placement, `p` logged calibrated p (null on 2,233 rows; not used), `y` outcome, `d` slate date, `g` game code, `lvl` (P player, T team, G game), `u` unit, `side` (A, B or G), `r` rung, `nt` tickets holding the leg |
| `blocks.jsonl` | 2,045 | Inherited | One row per ticket-game: `sp`, `g`, `d`, `ks` leg keys, `n`, `y` joint outcome |
| `pairs.jsonl`, `wf_pairs.jsonl` | 70,539 each | Inherited | Not used. The walk-forward columns `P1`, `P2` could not be reproduced without the program |
| `legs_m.jsonl` | 7,669 | This run | `legs_u` plus `t` type key (sport, stat, side, P or S for the `*PROT` flag), `m` = clip(a + S/(n + 50)) where S and n are the sum of (y − a) and the count over legs of the same type on earlier dates, `np` = that count |
| `pairs2.jsonl` | 102,784 | This run | Every pair of unique legs in one game: `sp`, `d`, `g`, `rel`, `c` (two leg labels `STAT.side`, `*` = `*PROT`, ordered player < team < game then by stat), `a1`, `a2`, `m1`, `m2`, `y1`, `y2`, `r1`, `r2`. 1,801 rows are `ladder` |
| `wf2.jsonl` | 102,784 | This run | Walk-forward joint forecasts: `y` (both hit), `P0` product of asks, `Pm` product of `m`, `P1` cell overlay, `P2` cell overlay backed off to the sport-relation value, `Gc` earlier games in the cell, `phc` raw as-of cell φ |
| `wf3.jsonl` | 102,784 | This run | For the conditional test: `fk` family key, `a1`, `a2`, `y1`, `y2`, `v`, `phC` shrunk as-of cell φ, `phF` shrunk as-of family φ (class-centered products pooled over the family), `Gc`, `Gf` |
| `blocks2.jsonl` | 2,045 | This run | `sp`, `g`, `d`, `n`, `pa` product of asks, `pm` product of `m`, `mina`, `y`, `yb` (the inherited outcome), `nP` player legs, `nprot`, `nyes`, `npl` distinct players |
| `cla104_phi_table.json` | — | This run | The fixed table of report §9.2 plus every Tentative cell flagged `shadow` |
| `cla104_same_game_joint.py` | — | This run | Prototype. **Never executed.** Run `--selftest` first |

## Checks on the inherited files

- `cat ../CLA-101_scripts/tickets.jsonl legs_u.jsonl | jq -n 'reduce inputs …'`: build a lookup of ticker + side → outcome from the ticket panel, compare with `y`. Result: 7,669 agree, 0 disagree, 0 unmatched.
- `blocks2.jsonl`: `y` (minimum of the legs' outcomes) equals the inherited `yb` on all 2,045 rows.
- Asks were not re-derived.

## Passes

| Pass | Input | Method | Report section |
|---|---|---|---|
| As-of leg estimate | `legs_u.jsonl` | Sort by date; for each date emit `m` from the state, then add the date's legs to the per-type sums | 7.1 |
| Pair build | `legs_m.jsonl` | Group by game; all i < j pairs; relation from level, unit, team side and stat | 1.3 |
| Class table | `pairs2.jsonl` | Group by sport, relation, class. Centered residuals e = y − a − cell mean. φ = Σe₁e₂ / Σv, v = √(a₁(1−a₁)a₂(1−a₂)). SE from game sums of (e₁e₂ − φv) with G/(G−1) | 2 |
| Family table | `pairs2.jsonl` | Center within class, then pool by family (stat groups: SCO = PTS, PRA, 3PT) | 2 |
| Miss-game count | `pairs2.jsonl` | Per family, distinct games with `y2 == 0` | 2.3, 2.4 |
| Decomposition | `pairs2.jsonl` | mean(y₁y₂ − a₁a₂) = mean((y₁−a₁)a₂ + (y₂−a₂)a₁) + mean((y₁−a₁)(y₂−a₂)) | 7.2 |
| Walk-forward joint | `pairs2.jsonl` → `wf2.jsonl` | By date: cell state {n, Σ(y₁−a₁), Σ(y₂−a₂), Σ products, Σv, games}; φ = (Σprod/n − means product)/(Σv/n); weight games/(games + 10); forecast clipped to the feasible range; then update | 7.2 |
| Walk-forward conditional | `pairs2.jsonl` → `wf3.jsonl` | Same states; family φ = Σ over the family's classes of (Σprod − Σe₁Σe₂/n) / Σv, shrunk by family games/(games + 10). Score: Brier of a_B + φv(y_A − a_A)/(a_A(1−a_A)) against Brier of a_B, both directions averaged; date-clustered SE | 7.3 |
| Blocks | `legs_m.jsonl` + `blocks.jsonl` → `blocks2.jsonl` | Lookup by leg key; table by sport and size; walk-forward lift = (Σy + 10)/(Σpa + 10) per sport and size bucket, forecast min(mina, pa × lift) | 5.2, 7.4 |
| YES floors vs script events | `../CLA-077_scripts/nba_legs.jsonl` | YES legs, ask 0.80–0.98. Events from `pt`, `mar`, `tot`, `line`: own team points (pt + mar)/2 above (tot − line)/2 − 14; pt above tot − 20; mar above −15; absolute mar below 15. Miss rates, κ, residual difference with game-clustered SE; halves split at 2026-12-11 | 3.1 |
| Spread buckets | same | hit − ask by the team's closing line bucket, game-clustered SE | 3.3 |
| Blowout minutes | `../CLA-077_scripts/nba_pl.jsonl` | Rows with `st`, `b10 >= 28`, `mp >= 15`. Buckets on `mar`, `q3m`, `line`. min − b10; share with min ≤ b10 − 5; pts − mp; share with pts ≥ 0.6·mp | 3.2 |
| Maker pricing | `../CLA-076_scripts/haircut_seed_obs.jsonl` | Rows on the six core sports only (series test on the NBA, NFL, NHL, NCAAF, NCAAB, MLB prefixes; 28 of 31 rows) with `maker_present`; `ln_rho` by `relation` | 6 |
| Stack calculator | none | joint, G, κ, G/1.057, implied φ = 0.057·p₁p₂/v | 5.1 |

## Golden values

| Quantity | Value |
|---|---|
| Non-ladder pairs, games | 100,983; 623 |
| Test window (2026-11-15 to 2026-12-25) non-ladder pairs, games, dates | 94,947; 483; 29 |
| Joint hit, product of asks (test window) | 0.7342; 0.7581 |
| Joint Brier: product of asks, cell overlay, backed-off overlay | 0.1855; 0.1856; 0.1857 |
| Conditional Brier change, ladder | −0.02086 ± 0.00662 |
| Conditional Brier change, same player, family φ | −0.00370 ± 0.00156 |
| `nhl tm PTS.no+PTS.no` | 1,833 pairs, 90 games, φ 0.149 ± 0.051 |
| `nba same` SCO.yes+SCO.yes family | 232 pairs, 67 games, φ 0.718 ± 0.133 |
| Block Brier (1,703 blocks): product of asks, recalibrated, lift | 0.1985; 0.1992; 0.2007 |
| Leg Brier: ask, as-of offset | 0.1192; 0.1196 |

## Pitfalls met

- A cell whose legs all run below their asks looks positively correlated unless residuals are centered within the cell. The `*PROT` points YES legs hit 72.7% at 86.4¢, which alone would add about +0.16 to an uncentered φ.
- Game-clustered standard errors are not trustworthy when the script leg missed in fewer than 5 games (most team-total NO and NHL total NO cells). Count miss games before reading a cell.
- Pairs weight legs by how many other legs share their game, so pair-weighted hit rates differ from leg-weighted ones (86.1% and 84.8% against 85.0%).
- Blocks overlap across tickets on a slate; use game and date counts as the sample size.
- A `jq` option placed after the program (for example a trailing `-r`) was refused by the harness; put options first.
