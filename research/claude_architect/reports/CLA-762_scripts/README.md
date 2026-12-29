# CLA-762 scripts: cross-sport transfer of CLA-713 (live gate v2), pass 2

Report: `../cla-762_cross_sport_transfer_follow_through_on_report_cla_713_implem.md`.

This is research only. No database was opened, no network call was made, no order or RFQ was sent and no production file was edited. Every graded outcome comes from a game whose ticker date token falls between 26DEC03 and 26DEC26. `python3` was refused in this worker, so every number comes from inline jq. The Python port and its tests were **NOT EXECUTED**.

| File | What it holds |
|---|---|
| `nfl_ko.jsonl` | NFL Kalshi game token → kickoff in UTC, built from `data/raw/nfl_games.csv` weeks 13–16 of 2026. The code fixes are JAX→JAC and LA→LAR. It matches 265 of 265 unique placed NFL legs. |
| `pl762.jsonl` | 8,743 valid-book placed ticket-legs from `CLA-735_scripts/pl735b.jsonl`. It adds the NFL `lead` from the kickoff join and the fill-to-fill steam fields `f2f` (cents), `f2f_gap` (minutes) and `p_prev`. It also adds `prior`, the count of strictly earlier placements of the same leg, and `widx`. |
| `settle762.jsonl` | 22,267 tracker legs (NBA, NHL, NCAAB) built from `CLA-638_scripts/q_slim.jsonl` joined to `CLA-667_scripts/legs667.jsonl` outcomes. Each row is either the first pregame move of 2c or more with the new mid in [0.80, 0.98] (`m0`, `m`, `m_set`, `delay`, `m_last`, `lead`), or a FLAT control priced at the leg's middle quote. |
| `p1_f2f.json` | Fill-to-fill steam calibration: one row per leg (its first re-placement), by sport. |
| `p2_trk_reuse.json` | Tracker steam recounted with unique-leg dedupe, and build-time reuse buckets (0 / 1–4 / 5+), both by sport. |
| `p3_prot_phase.json` | `*PROT` YES legs by submit-mid band and phase, plus a pregame vs in-play split by sport. NFL phase comes from the kickoff join. |
| `p4_settle.json` | Settle test by sport: the gap at the move mid, at the settled mid and at the last mid; continuation in cents; median delay. |
| `p5_pairs_trk.json`, `p7_nhl_pairs.json` | Same-game, distinct-player double-miss counts on tracker props (NBA, NHL), with an NHL same-team vs opposite-team split by half. |
| `p6_pairs_dabble.json` | The same count on graded Dabble slips (`CLA-088_scripts/legs_u.jsonl`). The expected value uses the date × league miss rate. |
| `p8_pairs_placed.json` | The same count on placed prop legs (NBA, NFL, NHL). |
| `p9_half_kappa.json` | Reuse cells by half, `*PROT` early vs late, and kappa (ln hit ÷ ln mid) by sport × family. |
| `multiple_testing_ledger.jsonl` | 163 cells with a z score, flattened from the p-files. There are about 15 more looks without z in `p6` and `p9.kappa`, so about 178 looks in all. 0 cells exceed the Bonferroni bar of 3.63. |
| `cla762_xsport_gate.py` | Port: `nfl_kickoff_map`, `f2f_steam`, `settle_event`, `pair_coupling`, `xsport_leg_shadow` and `dabble16_xsport`. **NOT EXECUTED.** |
| `test_cla762_xsport_gate.py` | 7 unittest cases. **NOT EXECUTED.** |

## Conventions

- **Unique leg:** `group_by(.leg)`, following CLA-735. Steam and PROT cells use the first row per leg, f2f cells use the first row with `f2f != null`, and reuse cells use the last row (the largest build-time prior count).
- **Game-clustered z:** Σ(y − p) / sqrt(Σ_g (Σ_g(y − p))²). For pairs the residual is (both_miss − expected).
- **Halves:** h1 runs Dec 3–15 and h2 runs Dec 16–26.
- **Legal:** strict G7 passes (`g7 == null`) and the sport is not NCAAB.

## Core stage programs (as run)

The `pl762` build used one line, with the two input files catted into it:

```
jq -n -c 'reduce inputs as $r ({ko:{},rows:[]}; if ($r|has("ko_utc")) then .ko[$r.g]=$r.ko_utc elif $r.v then .rows += [$r] else . end) | .ko as $ko | .rows | map(. + {tsu: (((.ts[0:19]+"Z")|fromdateiso8601)+28800)}) | map(if .sp=="nfl" and ($ko[.g] != null) then .lead = (((($ko[.g]) - .tsu)/60)|floor) else . end) | group_by(.leg) | map(sort_by(.tsu) | . as $L | [range(0;length)] | map(. as $i | $L[$i] as $c | ([$L[0:$i][] | select(.tsu <= $c.tsu - 1800)] | last) as $pv | $c + {f2f: (if $pv then ((100*($c.p - $pv.p))|round) else null end), f2f_gap: (if $pv then ((($c.tsu-$pv.tsu)/60)|floor) else null end), p_prev: (if $pv then $pv.p else null end), prior:([$L[0:$i][]|select(.tsu < $c.tsu)]|length), widx:$i})) | .[] | .[]'
```

The settle build used `cat legs667.jsonl q_slim.jsonl | jq -n -c` with this logic:
1. Reduce the inputs into `y[leg]` and `q[leg]`. A row goes into `q` only if it is tight (bid > 0.299 and width < 0.0501) and pregame (`tip > t`).
2. For each leg, sort its quotes by time and take the first index `i` where |Δmid| > 0.0199 and the mid is in (0.7999, 0.9801).
3. Then take the first `j > i` where |Δmid| < 0.0101.
4. Emit MOVE or FLAT, as in `settle_event()` in the port.

The analysis passes are one-line `jq -s -c` programs over `pl762.jsonl` or `settle762.jsonl`. Each one uses the `cz`/`cell` helpers above, and its output file is listed in the table.
