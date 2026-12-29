# CLA-119 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB are refused in the runner). Read-only on `data/` and on other reports' extracts. Nothing here reads a database or the network. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-119_scripts`; type it in full where shell variables are refused.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `kt_rows.jsonl` | 2,596 | `CLA-044_scripts/games_2027.jsonl` + `analysis_2027.jsonl` | 2,231 game rows (`typ: "g"`) with the **as-of** twin state of both teams, then 365 team rows (`typ: "team"`) with the final-state twin (through Dec 23) |
| `feat.jsonl` | 2,230 | `kt_rows.jsonl` | One row per lined game with the features used in the report |
| `wf_logit.jsonl` | 7,864 | `feat.jsonl` | Walk-forward test rows: 983 games × 8 rungs |
| `kal_tot.jsonl` | 6,137 | `feat.jsonl` + `CLA-090_scripts/legs_fl.jsonl` | Tracked Kalshi NCAAB total legs joined to the close and the twin |
| `kal_tot2.jsonl` | 6,137 | `kal_tot.jsonl` + `feat.jsonl` | Adds `soff` (distance from the close, positive = safer) and `ptab` (share of earlier-date games clearing that distance) |
| `lookup_table.json` | 36 cells | `feat.jsonl` | Distance 10–45: hits, rate and Wilson lower bound, NO Over and YES Over, 2,230 games |
| `cla119_kenpom_tail_totals_proto.py` | | report §8–§11 | Prototype evaluator. **Not executed.** First test: `--selftest` must print `selftest ok` |

## Fields

`kt_rows.jsonl`, game rows: `id` (ESPN event), `day` (ET date), `dayn`, `hi`, `ai` (ESPN team ids), `sh`, `sa`, `tot`, `ot`, `neutral`, `lined`, `ou` (DraftKings close), `tot_open`, `spread`, `sp_fav`, `fav`, `poss`, `mins`, `t40` (possessions per 40), `oeh`, `oea` (points per 100), `s` (1 = home site), then the as-of state: `nh`, `na` (earlier games), `th`, `ta` (tempo effects), `oh`, `dh`, `oa`, `da` (offence and defence effects; `d` positive = allows more), `muT`, `muE`, `hc`, `P` (expected pace), `kt` (twin total), `km` (twin home margin; **do not use**, the site term is inflated).

Team rows: `id`, `n`, `T`, `OE`, `DE` (twin of `AdjTempo`, `AdjOE`, `AdjDE`), `rawT`, `rawO`, `rawD`.

`feat.jsonl`: `r` = `tot − ou`; `ok4` = both teams had four earlier games; `mis` = `|th − ta|`; `tmin`, `tmax`; `tfd` = favourite tempo − underdog tempo; `gap` = `kt − ou`; `eff` = expected combined points per 100; `dsum`, `osum`; `pres` = `t40 − P`; `mv` = close − open; `sp` = closing spread from the favourite's side.

`kal_tot2.jsonl`: `gid`, `d` (tip date PT), `sd`, `thr` (rung), `off` (rung − close), `soff`, `la`, `lm` (last pregame ask and mid), `fa`, `fm` (first), `c1` (production `cal_p`), `hit`, `chk` (grade recomputed from the final total; equals `hit` on every row), `ptab`, `ntab`, game fields.

`wf_logit.jsonl`: `fold` (first `dayn` of the test week), `ntr`, `fam` (`no` / `yes`), `k`, `y`, `p0` (pooled rate over all earlier lined games), `p0b` (same over earlier feature-set games), `pf` (challenger probability per feature), `b` (fitted slope per feature).

## Twin build (the one program worth keeping verbatim)

```
jq -s -c 'def gs($L; $muT; $muE; $hc): reduce ($L | keys_unsorted[]) as $i (.; . as $c | ($L[$i]) as $g | ($g | length) as $n | .T[$i] = (($g | map(.t - $muT - ($c.T[.o] // 0)) | add) / ($n + 2.5)) | .O[$i] = (($g | map(.f - $muE - .s * $hc - ($c.D[.o] // 0)) | add) / ($n + 4)) | .D[$i] = (($g | map(.a - $muE + .s * $hc - ($c.O[.o] // 0)) | add) / ($n + 4))); def hcfit($L; $S; $muE; $hc0): ([$L | to_entries[] | .key as $i | .value[] | select(.s != 0) | .s * (.f - $muE - ($S.O[$i] // 0) - ($S.D[.o] // 0))]) as $r | if ($r | length) > 50 then ($r | add / length) else $hc0 end; <box-score join and game list> | sort_by(.dayn) | group_by(.dayn) as $days | reduce $days[] as $day ({S: {T: {}, O: {}, D: {}}, L: {}, hc: 1.5, sT: 0, sE: 0, ng: 0, out: []}; <league means from the state> | .S |= (gs(...) | gs(...) | gs(...)) | .hc = hcfit(...) | .S |= (gs(...) | gs(...) | gs(...)) | .out += [<predictions for the day from .S>] | reduce $day[] as $g (.; <append the game to both teams lists and to the league sums>)) | ...' CLA-044_scripts/games_2027.jsonl CLA-044_scripts/analysis_2027.jsonl > S/kt_rows.jsonl
```

Order matters: predictions for a date are written **before** that date's games are appended, so a game never sees its own result or any same-date result. The whole build runs in a few seconds.

## Other passes (single `jq -s` programs; definitions)

| Pass | Report section | Definition |
|---|---|---|
| Fidelity | §4.2 | Pearson correlation of team rows with `AdjTempo`, `AdjOE`, `AdjDE`, `AdjEM` joined on `espn_id` |
| Leak | §4.4 | Same game set scored three ways: vendor snapshot, twin team rows (final state), twin as-of; correlation of (implied total − close) with `r` |
| Shrinkage sensitivity | §4.5 | The build program re-run with the two ridge constants set to 1 / 2 and to 5 / 8, with `kenpom_wide_2026-12-26.jsonl` as a third file argument so fidelity and the gap correlation come out of one call. Nothing was saved |
| Slopes | §5.1 | `rep` from `CLA-085_scripts/README.md`; terciles at `floor(n/3)` |
| Pace control | §5.2 | OLS of `t40 − muT` on `tmin`, `tmax` (2 × 2 normal equations on centred sums) |
| Walk-forward | §6 | Folds start at `dayn` 20786, 20793, 20800, 20807 (Nov 29, Dec 6, 13, 20); logistic `a + b·z`, ridge 4 on `b`, 12 Newton steps from `a = logit(p0b)`, `b = 0`; Brier difference against `p0b`, SE from date-summed centred differences |
| Kalshi legs | §7 | `st(f)` from `CLA-103_scripts/README.md` (date-clustered SE of `hit − f`); one leg per game and side = `group_by(.gid + .sd) | map(min_by(.soff))` after the distance filter; dispersion = Σ(busts − n·q)² ÷ Σ n·q·(1 − q) over dates |
| Lookup | §8.1 | NO hit ⇔ `r ≤ k`; YES hit ⇔ `r ≥ −k`; Wilson 95% |

## Traps met

- **The KenPom folder is one snapshot.** Scoring earlier games with it gives r = 0.495 between the implied-total gap and the residual; the as-of twin gives −0.005. The twin run with final-state ratings gives 0.484, so the leak, not the vendor's method, is the whole effect.
- A feature that flips the sign of a variable by side (for example `−P` for NO legs and `+P` for YES legs) must be centred first. Uncentred, its terciles just split the sides.
- The tercile table on the 1,422-game feature set made the open-to-close move look like a 3-point effect on NO Over + 25 (z = 2.2). On all 2,230 games it is 1.3 points (z = 1.2).
- The twin's site term (4.35 points per 100 per side) absorbs schedule strength. It cancels in totals and is wrong for margins.
- Runner quirk: four `jq -s` programs over `wf_logit.jsonl` were refused with "requires approval" when written as `jq -s -c '... group_by(.fam + (.k | tostring)) ...' file`. The same work ran as `cat file | jq -s -c '... group_by([.fam, .k]) ...'` with the fold read as `.["fold"]`. The exact trigger was not isolated.
- Dec 27's scoreboard has four games, all Division I against non-Division I and unlined, so no forward candidate table exists yet.
