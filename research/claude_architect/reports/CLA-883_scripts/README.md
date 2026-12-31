# CLA-883 scripts and outputs

Worker 6, Dec 30, 2026, 2:22 AM PT onward. Research only: no bets, no RFQs, no SQLite, no parquet, no production edits, no git.
Every number in the report comes from the inline `jq` programs below (`python3` needs approval in this runner and was not run).
The Python in report §6.3 is unexecuted.

Holdout: graded rows are Dec 23, 25 and 26 (`CLA-871_scripts/legs871.jsonl`). The 215 pool snapshots (Dec 26 19:19 to Dec 29 23:53 PT) are read for quotes and metadata only.
**Do not print the pool's top-level `watch_items` field: its text quotes a Dec 28–29 hit rate.** No program here reads it.

Paths: `R/` = `/workspace/master-betting/research/claude_architect/reports/`, `P/` = `/workspace/master-betting/data/prewarm_pool/`, `S/` = `R/CLA-883_scripts/`.
"Old" = snapshots with `gen <= 2026-12-28T11:40` (CLA-801's 103); "new" = the 112 after.

## Outputs

| File | What |
|---|---|
| `s1_pool_legs215.jsonl` | Stage 1. One row per snapshot; compact legs `t,k,sp,gk,pk,a,b,m,w,blk,inj,ss,ps,st,sd,gt,mgh,oi,vol,ph,shp,sam,ifa,mp`. Matches `CLA-801_scripts/p3_pool_legs.jsonl` on 103 of 103 old snapshots (leg count, blocked count, summed ask) |
| `c1_schema_timeline.jsonl` | Per snapshot: sport, `prob_source`, `start_source`, phase counts; counts of legs carrying `game_tip_utc`, `model_generated`, `open_interest`, `injury_fetched_at`; `sharp_age_min` values |
| `s2_gate_by_snapshot.jsonl` | Stage 2. v4.1 (CLA-801 program, unchanged logic) and v4.2 verdict counts, hold codes, capped Kalshi ceilings, Dabble 16 |
| `p7f_prot_pass_stability_by_era.json` | `*PROT` 96c/4c pass stability by gap and window, with failure reasons |
| `e1_prot_events.jsonl` | One row per `*PROT` YES leg per consecutive snapshot pair: `ty` W (pass then wide), C (pass then pass), F (not pass then pass); cents moves `da`, `db`; minutes to start; later states `path` = `[[minutes, state], ...]` up to 95 min |
| `a1_width_requote_forward.json` | Re-quote recovery, horizons, price drops, side moved, two-read stability, by window |
| `a2_clustered_tests.json` | Game-clustered two-sample tests on `e1` |
| `a3_staleness_fields.json` | Per-leg `sharp_age_min` against build-level sharp age; model age on passing `*PROT` legs; builds dominated by `NO_MODEL_P` |
| `a4_sam_s3_and_width_supply.json` | S3 on the per-leg field; `*PROT` supply inside and outside the 4c width rule |
| `r1_build_place_replay.jsonl`, `r1_summary.json` | Build at snapshot j-1, re-gate at j, refill by switching player; Kalshi 8 legs and Dabble 16 |
| `o1_graded_prot_by_width.json` | Graded pregame `*PROT` YES legs by width at fill (exclusive bins) |
| `a5_prod_band_durability.json` | Next-read durability of pregame `*PROT` YES legs with ask 87–95c (production's band per CLA-871), with and without a 4c width test. States: in, above, below, started, gone. Program: the `e1` pair loop with `stt` returning the band state; shares are over legs present at the next read |
| `multiple_testing_ledger.jsonl` | 25 tested versions |

## Programs as run

### Stage 1
CLA-801's stage-1 program (see `R/CLA-801_scripts/README.md`) with these additions inside the leg object, and `(.game_tip_utc)` / `(.model_generated)` parsed before it:
```
(if ((.game_tip_utc // "")|length) > 15 then ((.game_tip_utc[0:16] + ":00Z")|fromdateiso8601) else null end) as $gt
(if ((.model_generated // "")|length) > 18 then (.model_generated|ts) else null end) as $mg
... b: $b, gt: $gt, mgh: (if $mg != null then ((($G - $mg)/360|round)/10) else null end), oi: .open_interest, vol: .volume, ph: .phase, shp: (.sharp_p != null), sam: .sharp_age_min, ifa: (.injury_fetched_at // null), mp: .model_p
```
Input `cat P/pool_2026*.json`, output `S/s1_pool_legs215.jsonl`. The `blk` boolean is CLA-801's, unchanged.

### Stage 2
CLA-801's stage-2 program with these bindings added per leg, and `v42` built from them:
```
($hu and $l.ss != "espn_schedule") as $hu42
($l.shp and ($S.sage // 9999) > 40) as $hs42
($l.gt != null and $S.T > ($l.gt - 1)) as $tipin
v42: (if ($l.blk or $tipin) then "B" elif ($hn41 or $hi or $hu42 or $hs42) then "H" elif $dem then "D" else "E" end)
```
Outputs per snapshot: `v41`, `v42` counts; `hold` {nhl, inj, unt, unt42, shp, shp42, tipin, esched, msharp}; `kal_v41`, `kal_v42`, `kal_v42_nonblk`; `d16_v41`, `d16_v42`; `prot_E42`. `sage` is the build-level sharp age (minutes since the last snapshot with `fetched > 0`), as in CLA-801. The per-leg `sam` version of S3 is counted in `a4`.

### P7 forward (stability by gap and window)
```
jq -s -c 'def r3: . * 1000 | round / 1000; map({T, gen, day: .gen[0:10], era: (if .gen > "2026-12-28T11:40" then "new" else "old" end), P: (.L|map(select(.k == "prot_prop" and (.blk|not)))|map({key: .t, value: 1})|from_entries), A: (.L|map(select(.k == "prot_prop"))|map({key: .t, value: [.a, .w, .st, .ph]})|from_entries)}) as $S | [range(0; $S|length) as $i | range($i + 1; $S|length) as $j | select($S[$i].day == $S[$j].day) | (($S[$j].T - $S[$i].T)/60) as $gap | select(361 > $gap and $gap > 0) | ($S[$i].P|keys) as $K | {era: $S[$i].era, gb: (if 20.5 > $gap then "a_0_20" elif 45.5 > $gap then "b_20_45" elif 90.5 > $gap then "c_45_90" elif 180.5 > $gap then "d_90_180" else "e_180_360" end), n: ($K|length), gone: ..., still: ..., started: ..., wide: ..., ask95: ...}] | group_by([.era, .gb]) | map(<sums and shares>)' S/s1_pool_legs215.jsonl
```
`started` = present, not passing, and (phase not pregame or T past `st`); `wide` = not started, ask 96–99c, width over 4c; `ask95` = not started, ask under 96c. A pair is assigned to the window of its earlier snapshot.

### Events extract (`e1`)
```
jq -s -c 'def stt($x; $T): if $x == null then "gone" elif $x.p then "pass" elif ($x.ph != "pregame" or ($x.st != null and $T > $x.st - 1)) then "started" elif $x.a > 0.9901 then "ask99" elif 0.9599 > $x.a then "ask95" elif $x.w > 0.0801 then "wide8" elif $x.w > 0.0401 then "wide48" else "other" end; map({T, gen, day: .gen[0:10], era: (if .gen > "2026-12-28T11:40" then "new" else "old" end), A: (.L|map(select(.k == "prot_prop" and (.t|endswith(":yes"))))|map({key: .t, value: {a, b, w, st, ph, p: (.blk|not)}})|from_entries)}) as $S | ($S|length) as $n | [range(1; $n) as $j | select($S[$j].day == $S[$j-1].day and 1500.5 > ($S[$j].T - $S[$j-1].T)) | $S[$j] as $J | $S[$j-1] as $I | ($J.A|keys[]) as $k | $J.A[$k] as $x | stt($x; $J.T) as $sj | stt($I.A[$k]; $I.T) as $si | (if $si == "pass" and ($sj == "wide48" or $sj == "wide8") then "W" elif $si == "pass" and $sj == "pass" then "C" elif $si != "pass" and $sj == "pass" then "F" else null end) as $ty | select($ty != null) | {ty: $ty, era: $J.era, gen: $J.gen, k: $k, si: $si, sj: $sj, a: $x.a, b: $x.b, w: $x.w, da: (if $I.A[$k] != null then (($x.a - $I.A[$k].a)*100|round) else null end), db: (if $I.A[$k] != null then (($x.b - $I.A[$k].b)*100|round) else null end), mts: (if $x.st != null then (($x.st - $J.T)/60|round) else null end), path: [range($j + 1; $n) as $l | select($S[$l].day == $J.day and 5700.5 > ($S[$l].T - $J.T)) | [(($S[$l].T - $J.T)/60|round), stt($S[$l].A[$k]; $S[$l].T)]]}] | .[]' S/s1_pool_legs215.jsonl > S/e1_prot_events.jsonl
```

### a1 (recovery tables)
Helpers: `nx` = rows with a first later read at most 25.5 min away; `win($X)` = rows with at least one read within X min, with `pw` = those reads. Shares are `[count, n, share]`.
- Next-read recovery: `sh($W|nx|map(select(.path[0][1] != "gone")); .path[0][1] == "pass")`.
- Ever pass within X: `sh($W|win($X); (.pw|map(.[1])|index("pass")) != null)` for X in 20, 45, 90.
- Ask under 96c within X: same with `"ask95"`, for W and for C.
- Two-read stability: the next-read expression on C and on F.
- Side moved: `if .da > 0 and .db == 0 then "ask_up" elif .da == 0 and 0 > .db then "bid_down" elif .da > 0 and 0 > .db then "both_out" else "other" end`.
- Minutes to start: `if 60 > .mts then "a_lt60" elif 180 > .mts then "b_60_180" else "c_180p" end`.

### a2 (clustered tests)
```
def dz(A; B): (A|length) as $na | (B|length) as $nb | (A|map(.y)|add/$na) as $pa | (B|map(.y)|add/$nb) as $pb | (((A|map({g, e: ((.y - $pa)/$na)})) + (B|map({g, e: (0 - (.y - $pb)/$nb)}))) | group_by(.g) | map(map(.e)|add|. * .) | add) as $v | {na: $na, nb: $nb, pa, pb, diff_pp, z: (($pa - $pb)/($v|sqrt))};
```
Cluster `g` = `.k|split("-")|.[1]` (date token plus teams). Tests: C vs F on next-read pass; W vs C on ask under 96c within 90 min; W new vs W old on next-read pass.

### a3, a4 (staleness and supply)
- a3 recomputes the build-level sharp age with the stage-2 `reduce`, then compares it with the per-build max of `sam`; model age `mgh` on legs with `k == "prot_prop" and (.blk|not)`; builds where `NO_MODEL_P` legs exceed half the pool.
- a4 counts non-blocked legs with `.shp and .sam > 40` (S3 on the per-leg field), sharp legs with null `sam`, and `*PROT` YES pregame legs with ask 96–99c by width: passing (≤ 4c), 4–8c, and exactly 5c.

### Replay (`r1`)
```
jq -s -c 'def cap(S): <as stage 2>; def kalo: map(. + {tau: ((.m|log)/(.a|log))})|sort_by(.tau, (0 - .m)); def dabo: sort_by(0 - .m, .w); sort_by(.T) | <sage reduce as stage 2> | map(. as $S | ($S.gen[11:16] > "14:29") as $aft | {gen, T, day: .gen[0:10], V: ($S.L|map(. as $l | <v42 verdict> | {t, k, gk, pk, a, m, w, v}))}) as $Q | [range(1; $Q|length) as $j | select($Q[$j].day == $Q[$j-1].day and 1500.5 > ($Q[$j].T - $Q[$j-1].T)) | $Q[$j-1] as $I | $Q[$j] as $J | ($J.V|map({key: .t, value: .v})|from_entries) as $M | ($I.V|map(select(.v == "E"))) as $EI | ($J.V|map(select(.v == "E"))) as $EJ | (["kal8", 8], ["dab16", 16]) as [$prod, $N] | ((if $prod == "kal8" then cap($EI|kalo) else cap($EI|dabo) end) | .[0:$N]) as $P | select(($P|length) == $N) | ($P|map(. + {vj: ($M[.t] // "G")})) as $PV | ($PV|map(select(.vj != "E"))) as $X | ($X|map(select(.pk != null))|map({key: .pk, value: true})|from_entries) as $XP | ($PV|map(select(.vj == "E"))) as $K | ($K|map({key: .t, value: true})|from_entries) as $KT | ($EJ|map(select($KT[.t] == null and (.pk == null or $XP[.pk] == null)))) as $FR | (cap($K + (if $prod == "kal8" then ($FR|kalo) else ($FR|dabo) end)) | .[0:$N]) as $RG | {era, prod: $prod, gen: $J.gen, gap, flips: ($X|length), reasons: ($X|map(.vj)), prot, prot_flips, refill_ok: (($RG|length) == $N)}] | .[]' S/s1_pool_legs215.jsonl > S/r1_build_place_replay.jsonl
```
`vj` = "G" when the pick is absent from the later snapshot. Only pairs where the earlier snapshot yields a complete ticket are scored.

### O1 (graded width split)
```
jq -s -c '<cell(R): n, games, hits, mean mid, mean ask, hit - mid in pp, game-clustered z, Brier at mid>; map(select(.o == "hit" or .o == "miss")) as $A | ($A|map(select(.inplay|not))) as $P | {pre96_tight: cell($P|map(select(.ask_c > 95.9 and 99.1 > .ask_c and 4.01 > .pw_c))), pre96_wide: cell($P|map(select(.ask_c > 95.9 and 99.1 > .ask_c and .pw_c > 4.01 and 8.01 > .pw_c))), pre_all_tight: ..., pre_all_wide: ..., pre_all_gt8: ..., pre_lt96_tight: ..., pre_lt96_wide: ...}' R/CLA-871_scripts/legs871.jsonl > S/o1_graded_prot_by_width.json
```
Trap found and fixed: `pw_c` is averaged over fill copies and can be fractional (4.5, 4.75). A first run with bins `5 > .pw_c` and `.pw_c > 4` counted three legs twice. The file on disk is the corrected run with exclusive bins. The in-play cell quoted in the report (n 50, 5 games, hit 0.82, 5.9 pp under the mid, z −1.72) came from that first run as `cell($A|map(select(.inplay)))`; it does not use `pw_c` and is unaffected.

## jq traps met in this pass
- Fractional `pw_c` (above).
- `cut`-printing a pool's top-level object can expose `watch_items`; select fields explicitly.
- Gap buckets cut at 20.5 / 45.5 / 90.5 / 180.5 min here, so old-window P7 counts differ slightly from CLA-801's table (938 vs 971 at 0–20 min).
