# CLA-192 helper notes

All work was read-only and ran from the repo root on 2026-12-27 PT (01:44–02:10). `python3` was refused in this runner (tested once, on the prototype self-test), so every pass was an inline single-line `jq` program. No SQLite file and no parquet file was opened. `jq -f` is refused, so the passes are described by input, grouping and formula.

## Files

| File | Rows | Built from | Fields |
|---|---:|---|---|
| `nba_placed.jsonl` | 4,776 | `../CLA-104_scripts/legs_m.jsonl` (NBA rows) + `../CLA-077_scripts/nba_games.jsonl` | Every placed NBA leg plus `gs` = `{gid, lp, hm, ot, hsp, tot, pts}` (home margin, overtime flag, DraftKings closing home spread and total, game points). `gs` is null on 1,459 legs (67 of 252 game codes have no ESPN summary on disk, mostly Dec 22–23) |
| `wf_legs.jsonl` | 3,317 | `nba_placed.jsonl` | Walk-forward row per matched leg: `c` class, `a` ask, `m` CLA-104 as-of estimate, `off` as-of class offset, `pi` pregame state probabilities, `tl` as-of tilt per game state, `tb` = Σ π·tilt, `gs` realized state, `sg` as-of margin SD, `hsp` |
| `wf_blocks.jsonl` | 864 | `wf_legs.jsonl` + `../CLA-104_scripts/blocks.jsonl` | Unique NBA ticket-game leg sets with every leg matched: `n`, `nu` distinct units, `y`, `P0` product of asks, `Pm` product of offset-corrected asks, `Pmix` mixture at asks, `Pmixm` mixture at corrected asks, `Porc` realized-state product |
| `nhl_wf.jsonl` | 1,106 | `../CLA-077_scripts/nhl_legs.jsonl` (NO legs, ask 0.85–0.99, graded) + `../CLA-073_scripts/nhl_espn_odds.jsonl` | `gt` team-game key, `a`, `y`, `b` realized own-goal bucket (0 = 0–1 … 4 = 5+), `pf` as-of bucket frequencies, `tl` as-of tilt per bucket, `tbf` = Σ pf·tl, `lam` implied team total (null on 936 rows: the odds extract covers few slates and uses different team codes for LA, NJ, SJ, TB) |
| `cla192_script_mixture.py` | — | — | Prototype of the mixture, dispersion audit and shadow writer. **Never executed** (Python is refused here). Run `--selftest` first and expect `PASS` |

## Definitions

- NBA game state: `OT` if more than four periods; else `H15` if home margin ≥ 15; `A15` if ≤ −15; else `C`. Seen from a leg: side `B` (home) maps `H15` to `W15` and `A15` to `L15`; side `A` the reverse; game-level legs (`side == "G"`) map both to `B15`.
- NBA class: player legs `P.<side><*>.<family>` (`*` = `*PROT`; family SCO = PTS, PRA, 3PT; REB; AST; OTH); team and game legs `<lvl>.<side>`.
- Pregame state probabilities: home margin ~ Normal(−hsp, σ), σ² = (Σ(hm + hsp)² + 30·13.5²)/(games + 30) over earlier dates; P(OT) = (earlier OT games + 3)/(earlier games + 50); P(H15) = (1 − P(OT))·(1 − Φ((14.5 + hsp)/σ)); P(A15) = (1 − P(OT))·Φ((−14.5 + hsp)/σ).
- Tilt: `tl[c][s]` = Σ(y − a)/(n + 30) over legs of class `c` on earlier dates whose game ended in state `s`.
- Conditional probability: `clip(a + tl[s] − Σ π·tl, 0.01, 0.995)`. Mixture joint: Σ_s π_s Π_i p_i|s.
- Script-sim marginal: `clip(a + Σ π·tl)`. Class offset: `clip(a + Σ f·tl)` with `f` the as-of empirical state frequencies of the class. The two differ only through the game's own pregame outlook.
- NHL buckets on own-team goals; `pf` replaces π (no game-specific outlook) for the joint test.
- Dispersion: `D = Σ_g (M_g − E_g)² / Σ_g V_g`, M misses, E = Σ(1 − p), V = Σ p(1 − p), p = price plus the group mean residual; SE = sqrt(Σ((M − E)² − D·V)²)/ΣV.
- Date- or game-clustered SE of a mean `m` over N rows: sqrt(Σ over clusters of (cluster sum − n_cluster·m)²)/N.

## Passes

| Pass | Input | Method | Report section |
|---|---|---|---|
| Join | `legs_m.jsonl`, `nba_games.jsonl` | Game key = `YY` + month + day of (tip − 10 h) + away + home with ESPN codes NY, GS, SA, NO, UTAH, WSH mapped to NYK, GSW, SAS, NOP, UTA, WAS | 3 |
| Oracle table, tracked | `nba_games.jsonl` + `../CLA-077_scripts/nba_legs.jsonl`, ask ≥ 0.90 | Class = side.market; state from team margin and overtime; hit, ask, game-clustered SE | 4.1 |
| Oracle table, placed | `nba_placed.jsonl` | Same with the class and relative state above | 4.1 |
| Variance ceiling | tracked legs, ask ≥ 0.90 | Between-group share of Σ(e − mean)², e = hit − ask, for 4 states, 16 states (margin 5 bins × total-minus-line 3 bins, plus OT) and team-game; adjusted = share − (K − 1)/n | 4.2 |
| Walk-forward legs and blocks | `nba_placed.jsonl`, `blocks.jsonl` | By date: emit forecasts from the state, then add the date's legs and games | 4.3–4.6 |
| Pair correlation | `wf_legs.jsonl`, test window | Pairs of player legs on different units in one game; φ = Σe₁e₂/Σv with e = y − clip(a + off); mixture φ from the conditional probabilities | 4.5 |
| Line buckets | `nba_legs.jsonl`, `nba_placed.jsonl` | hit − ask by the team's closing line; split at 2026-12-14 (tracked) and 2026-12-03 (placed) | 4.7 |
| NHL | `nhl_legs.jsonl` | Oracle table by own goals; walk-forward tilts; team-game blocks of one leg per player (lowest ask) | 4.8 |
| Placed dispersion | `../CLA-178_scripts/wf_legs.jsonl`, ask ≥ 0.90 | By sport: all legs by game; one leg per unit by game; one leg per game by slate | 4.9 |
| Tail files | `../CLA-086_scripts/nfl_wf_legs.jsonl` (classes starting `T`), `mlb_wf_legs.jsonl`, `../CLA-084_scripts/wf_lr.jsonl` (`kind == "r"`, q = 1 − p), `../CLA-085_scripts/nba_wf_legs.jsonl`, `../CLA-083_scripts/ncaaf_oof.jsonl` (`rg == "up"`) | Highest-probability leg at 0.90+ per game; slate = NFL season-week, else date; D by slate; top four per slate against the product | 4.9 |
| Dabble | `../CLA-111_scripts/wf_slips.jsonl`, `wf_slips_tau.jsonl`, `wf_legs.jsonl` | Variance ratio of hits; residual pair correlation by relation; walk-forward choice of the slip factor (10-slip burn-in) scored by log pmf of the actual hit count | 4.10 |

## Golden values

| Quantity | Value |
|---|---|
| NBA placed legs, matched, matched games | 4,776; 3,317; 185 |
| Test window (2026-11-15 to 2026-12-25): legs, games, dates | 2,434; 93; 13 |
| Leg Brier, test, all: ask, class offset, script-sim, realized state | 0.10549; 0.10547; 0.10531; 0.10462 |
| Leg Brier, test, ask ≥ 0.90 (n 1,110): same order | 0.07407; 0.07436; 0.07451; 0.07466 |
| Unique blocks in test, wins, Σ product of asks, Σ mixture | 608; 311; 317.25; 317.84 |
| Block Brier: product of asks, mixture, realized state | 0.20362; 0.20364; 0.20300 |
| Check: block outcome equals the minimum leg outcome | 0 mismatches of 608 |
| Last `wf_legs` row state probabilities (hsp −3.5, σ 14.4325) | OT 0.04292, H15 0.21341, A15 0.10161, C 0.64206 |
| NHL test window (from 2026-12-08): legs, team-games, dates | 667; 122; 9 |
| NHL team-game blocks: N, wins, Σ product of asks, Σ mixture | 119; 76; 68.63; 74.87 |
| NFL totals, one per game: games, weeks, D | 4,591; 357; 0.905 ± 0.092 |
| MLB, one per game: games, dates, D | 8,665; 685; 1.050 ± 0.072 |
| Dabble graded 16-leg slips, dates, variance ratio | 54; 28; 1.58 |

## Pitfalls met

- `(.id|tostring + .tm)` binds as `.id | (tostring + .tm)` and fails; write `((.id|tostring) + .tm)`.
- `nhl_espn_odds.jsonl` has rows with a null total and null team codes; guard before dividing or indexing.
- The placed-leg test window has protected YES legs on only 2 dates (12 games) once joined to game results. Read every protected-floor number in that light.
- The big-underdog YES cell (section 4.7) is negative from Dec 3 and positive before it; the December placed legs overlap the tracked panel, so they are not a second sample.
- Top-four tail sets fall short of their product while slate dispersion sits at 1. That is overstatement at the top of a ranking, not dependence.
