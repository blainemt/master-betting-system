# CLA-051 helper files

Everything here was produced with `jq`, `grep` and `cut` only. Python, DuckDB and `jq -f` / `--rawfile` were refused in the headless worker, so each program was passed to `jq` inline. The `.jq` files hold the program text for reuse where `jq -f` is allowed. Nothing here reads a SQLite database or writes outside this directory.

| File | What it is | How it was made |
|---|---|---|
| `q01_build_wide.jq` | Joins the six KenPom CSVs and the CoS-100 team crosswalk into one row per team | See the header of the file |
| `kenpom_wide_2026-12-26.jsonl` | 365 rows, 130 keys: `Season`, `TeamName`, 125 vendor columns (`off_` / `def_` prefixes on the four-factor files), `espn_id`, `espn_name`, `match_method`. Regenerable; safe to delete | Output of q01 |
| `q02_upset_splits.jq` | Game join, fit statistics, KenPom margin bands and the 24 heavy-favourite tercile splits | `jq -s -c -f q02_upset_splits.jq kenpom_wide_2026-12-26.jsonl ../CLA-044_scripts/analysis_2027.jsonl` |

The game table `../CLA-044_scripts/analysis_2027.jsonl` belongs to CLA-044 (2,757 ESPN summaries, DraftKings open and close, as-of tempo). It was read, not modified.

## Programs run inline and not saved verbatim

Two further `jq -s` programs produced report numbers. Their definitions:

**Column profile (report §2.3, §3).** Over `kenpom_wide_2026-12-26.jsonl`, for each value column: values of type number, sorted; quantile index `floor(n·q)` (0-based) for q = 0.1, 0.5, 0.9; mean; sample SD. Pearson correlations between `AdjEM` and each field. Identity checks: `AdjEM − (AdjOE − AdjDE)`, `off_TOPct − (100·OppStlRate + NSTRate)`, `def_TOPct − (100·StlRate + OppNSTRate)`, `HgtEff − (Hgt5 + Hgt4)/2`, and the sums `Off_1..3`, `Pts1..5`, `OR1..5`.

**Team level and golden values (report §6.2, §6.4, §6.5, §7.2, §7.3, §9.4).** Same join as q02, with both margin forms:

```
additive:        poss = T_h + T_a − T̄ ;  m = poss·(EM_h − EM_a)/100 ;  t = poss·(OE_h + DE_a + OE_a + DE_h − 2Ē)/100
multiplicative:  poss = T_h·T_a/T̄ ;     m = poss·(OE_h·DE_a − OE_a·DE_h)/Ē/100 ;  t = poss·(OE_h·DE_a + OE_a·DE_h)/Ē/100
site term        = mean(actual home margin − m) over non-neutral games, added to non-neutral games
```

Per team, over its D1-against-D1 games: games, wins, `sos = mean opponent AdjEM`, `luck_k = (wins − Σ Φ(margin/11))/games` with the multiplicative margin, `luck_m = (wins − Σ p)/games` where `p` is the power-de-vigged closing probability, or `Φ(−spread/11.745)` when the game has a spread but no moneyline. SOS ratio proxy: `Ē·(DE/AdjDE − OE/AdjOE)`. Market bands use `p_fav_pow` in [0.85, 0.90), [0.90, 0.94), [0.94, 0.97), [0.97, 1]. The upset grid uses `Φ(−(gap·N/100 ± 3.5)/(11·√(N/68.4)))`.

`Φ` is the Abramowitz–Stegun 7.1.26 approximation of the error function (absolute error below 1.5e-7).

## Known gaps

- The CSV parser assumes no comma inside a field. That holds for these six files; a ragged row raises an error.
- `"NA"` is kept as a string in the wide file (West Florida `Continuity`, `RankContinuity`). Filter on `type == "number"`.
- Every game-level number is look-ahead: the snapshot was captured on 2026-12-26, after every game in the table.
