# CLA-560 scripts and extracts

This folder supports the cross-sport transfer report on the gap-audit list (`../cla-560_cross_sport_transfer_top_gaps_we_are_not_doing_yet_prioritiz.md`). It was built on 2026-12-28 in the Claude Architect parallel runner. Python was refused there, so every program is one line of `jq`, run from `research/claude_architect/reports` with absolute output paths.

No data dated 2026-12-27 or later was read. The ESPN NHL files used stop at 2026-12-22, and the a3 table is filtered with `d < "2026-12-27"`.

## Files

| File | Rows | What |
|---|---|---|
| `hl_nhl.jsonl` | 14,945 | NHL skater-game: `d`, `n` prior games, `v` TOI, `y{s,p}`, `E[0..7]{m,s,p}` at half-lives 1, 2, 3, 5, 10, 20, 40, flat (prior appearances with TOI > 0, at most 60) |
| `hl_ncaab.jsonl` | — | NCAAB: `v` minutes, `y{r}` rebounds, `E[]{m,r}` |
| `hl_nfl.jsonl` | — | NFL WR/TE: `d` = season-week, `v` targets, `y{c,y}` receptions and yards, `E[]{m,c,y}` |
| `hl_mlb.jsonl` | — | MLB SP: `v` batters faced, `y{k}`, `E[]{m,k}` |
| `out_hl_<sport>.json` | 1 | Walk-forward half-life selection summary (RMSE flat/global/per-stat, z, choice frequencies) |
| `hl_nhl2.jsonl` | 14,945 | NHL with ids: `g` game, `id` player, `nm`, `tm`, `E[0]` = h3, `E[1]` = flat, `l10{n,p1,p2,p3}` |
| `nhl_rung_rows.jsonl` | 57,100 | Player-game × rung (s2, s3, s4, p1, p2): `y`, `pr` production pmf, `pa` Poisson(production mean), `ph` two-clock Poisson, `pf` flat Poisson |
| `out_nhl_rung_brier.jsonl` | 5 | Brier by rung and arm, date-clustered z |
| `nhl_trend_rows.jsonl` | — | NHL rows with `tr` (TOI h3/flat), production means and rung probabilities |
| `nhl_tl_legs.jsonl` | 2,100 | Kalshi KXNHLPTS legs (last pre-tip quote) joined to last-10 and `tr` |
| `out_nhl_traffic_light.json` | 1 | Hit − mid by light, half, TOI bucket, threshold |
| `out_median_mean_tails.jsonl` | 5 | Six-sport tail-rung walk-forward (NHL has no lines in a3) |
| `out_mlb_bf_blend_wf.json` | 2 | MLB BF blend walk-forward by test season |
| `nhl_espn_lines.jsonl` | 139 | ESPN DraftKings NHL totals with Eastern date `de` (Nov 26–Dec 22 files) |
| `out_nhl_tail_rungs.jsonl` | 4 | NHL rungs: hit vs live normal (SD 2.2), fitted normal (2.78), Poisson(line + 0.25) |

## Programs (bodies exactly as run; `R=/workspace/master-betting/research/claude_architect/reports`, written out in full when run)

### P1 half-life rows (NHL shown; other sports change the group key, volume and stat fields)

```
jq -c -s 'group_by(.id) | map(sort_by(.date)) | .[] | . as $gs | range(0; length) as $i | $gs[$i] as $r | select($r.m > 0) | ($gs[0:$i] | map(select(.m > 0)) | reverse | .[0:60]) as $pr | select(($pr|length) >= 3) | [1,2,3,5,10,20,40,100000] as $H | {d:$r.date, n:($pr|length), dm:$r.d, v:$r.m, y:{s:$r.s, p:$r.p}, E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | ($w|map(.w * .m)|add) as $sm | {m:($sm / $sw), s:(($w|map(.w * .s)|add) / $sm), p:(($w|map(.w * .p)|add) / $sm)} ]}' R/CLA-060_scripts/sg.jsonl > R/CLA-560_scripts/hl_nhl.jsonl
```

- NCAAB: `group_by(.p)`, sort by `.d`, volume `.min`, stat `r:.reb`; input `CLA-509_scripts/ncaab_pg.jsonl`.
- NFL: first `map(select(.pos == "WR" or .pos == "TE") | . + {dk: season-week zero-padded})`, `group_by(.pid)`, sort by `.dk`. All prior rows are kept (targets may be 0). Volume `.tgt`, stats `c:.rec`, `y:.recy`, with a zero-denominator guard. Input `CLA-066_scripts/pg.jsonl`.
- MLB: `map(select(.apa != null and .ak != null))`, `group_by(.pid)`, volume `.apa`, stat `k:.ak`; input `CLA-517_scripts/mlb_asof.jsonl`.

### P2 walk-forward selection (generic; set `$S` to the stat keys: NHL `["s","p"]`, NCAAB `["r"]`, NFL `["c","y"]`, MLB `["k"]`)

```
jq -c -s '["s","p"] as $S | ($S|length) as $nS | def am2($m): [range(0;8) as $i | range(0;8) as $j | [$m[$i][$j], $i, $j]] | min_by(.[0]) | [.[1], .[2]]; def am1($v): [range(0;8) as $j | [$v[$j], $j]] | min_by(.[0]) | .[1]; map(select(.n >= 5)) | group_by(.d) | map(. as $rs | {d:$rs[0].d, n:($rs|length), mse:[range(0;8) as $j | ($rs|map((.E[$j].m - .v)|.*.)|add)], sse:[$S[] as $s | [range(0;8) as $i | [range(0;8) as $j | ($rs|map(((.E[$i][$s] * .E[$j].m) - .y[$s])|.*.)|add)]]]}) as $D | ($D|length) as $L | (($L/4)|floor) as $k0 | [foreach range(0;$L) as $t ({C:null, M:null, e:null}; $D[$t] as $c | (if $t >= $k0 then (.C as $C | .M as $M | [range(0;$nS) as $a | am2($C[$a])] as $ps | ([range(0;8) as $h | [([range(0;$nS) as $a | $C[$a][$h][$h] / $C[$a][7][7]] | add), $h]] | min_by(.[0]) | .[1]) as $gh | am1($M) as $mh | {d:$c.d, n:$c.n, ps:$ps, gh:$gh, mh:$mh, ef:[range(0;$nS) as $a | $c.sse[$a][7][7]], eg:[range(0;$nS) as $a | $c.sse[$a][$gh][$gh]], ep:[range(0;$nS) as $a | $c.sse[$a][$ps[$a][0]][$ps[$a][1]]], mf:$c.mse[7], mg:$c.mse[$gh], mm:$c.mse[$mh]}) else null end) as $e | .e = $e | .C = (if .C == null then $c.sse else (.C as $C | [range(0;$nS) as $a | [range(0;8) as $i | [range(0;8) as $j | ($C[$a][$i][$j] + $c.sse[$a][$i][$j])]]]) end) | .M = (if .M == null then $c.mse else (.M as $M | [range(0;8) as $j | $M[$j] + $c.mse[$j]]) end); .e | select(. != null))] as $F | ($F|map(.n)|add) as $N | def zz(f; g): ($F | map((f) - (g))) as $x | ($x|add) as $tot | ($x|length) as $k | ($tot/$k) as $mu | ($x|map((. - $mu)*(. - $mu))|add) as $ss | (if $ss > 0 then (($ss * $k/($k-1)) | sqrt) as $se | ($tot / $se * 1000 | round / 1000) else null end); def r3: . * 10000 | round / 10000; {N:$N, folds:($F|length), first_test:($F|first|.d), stats:[range(0;$nS) as $a | {st:$S[$a], rmse_flat:(($F|map(.ef[$a])|add)/$N|sqrt|r3), rmse_global:(($F|map(.eg[$a])|add)/$N|sqrt|r3), rmse_perstat:(($F|map(.ep[$a])|add)/$N|sqrt|r3), z_perstat_vs_flat:zz(.ep[$a]; .ef[$a]), z_global_vs_flat:zz(.eg[$a]; .ef[$a]), choice_freq:($F|map(.ps[$a]|tostring)|group_by(.)|map([.[0], length]))}], vol:{rmse_flat:(($F|map(.mf)|add)/$N|sqrt|r3), rmse_global:(($F|map(.mg)|add)/$N|sqrt|r3), rmse_sel:(($F|map(.mm)|add)/$N|sqrt|r3), z_sel_vs_flat:zz(.mm; .mf), mh_freq:($F|map(.mh)|group_by(.)|map([.[0], length]))}, last:($F|last|{ps,gh,mh})}' R/CLA-560_scripts/hl_nhl.jsonl > R/CLA-560_scripts/out_hl_nhl.json
```

Golden values: NHL volume RMSE 2.5086 → 2.4342 (z −6.763); NCAAB 6.6607 → 6.5354; NFL 2.6473 → 2.4930; MLB 4.3062 → 4.2088.

### P3 NHL ids + last-10 (`hl_nhl2.jsonl`)

This is P1 with `[3,100000] as $H` plus the fields `g:$r.gid, id:$r.id, nm:$r.n, tm:$r.team` and `l10:($pr[0:10] | {n:length, p1:(map(select(.p >= 1))|length), p2:(…p >= 2…), p3:(…p >= 3…)})`.

### P4 NHL rung rows vs production (stage A; stage B aggregates)

```
cat CLA-560_scripts/hl_nhl2.jsonl CLA-068_scripts/joined.jsonl | jq -c -n 'def pois($m; $k): if $k == 0 then 1 else 1 - ([range(0;$k) as $x | (($x * ($m|log)) - $m - ([range(1; $x+1)] | map(log) | add // 0)) | exp] | add) end; def tail($a; $k): 1 - ($a[0:$k] | add // 0); reduce inputs as $r ({H:{}, J:{}}; if ($r|has("sp")) then .J[($r.id|tostring) + "|" + ($r.p|tostring)] = {sm:$r.sm, pm:$r.pm, sp:$r.sp, pp:$r.pp} else .H[($r.g|tostring) + "|" + ($r.id|tostring)] = $r end) | .H as $H | .J as $J | $H | to_entries[] | .value as $h | ($J[.key]) as $j | select($j != null and $h.n >= 5) | ($h.E[1].s * $h.E[0].m) as $ms | ($h.E[1].s * $h.E[1].m) as $mf | ($h.E[1].p * $h.E[0].m) as $mp | ($h.E[1].p * $h.E[1].m) as $mpf | [["s",2],["s",3],["s",4],["p",1],["p",2]][] as $q | (if $q[0] == "s" then {y:(if $h.s >= $q[1] then 1 else 0 end), pr:tail($j.sp; $q[1]), pa:pois($j.sm; $q[1]), ph:pois($ms; $q[1]), pf:pois($mf; $q[1])} else {y:(if $h.p >= $q[1] then 1 else 0 end), pr:tail($j.pp; $q[1]), pa:pois($j.pm; $q[1]), ph:pois($mp; $q[1]), pf:pois($mpf; $q[1])} end) + {d:$h.d, rung:($q[0] + ($q[1]|tostring)), nm:$h.nm, tm:$h.tm}' > CLA-560_scripts/nhl_rung_rows.jsonl
```

Stage B drops rows with a null `pr/pa/ph/pf` (1,169 of them). It then reports Brier per arm by `group_by(.rung)` and a date-clustered z of the per-date summed Brier difference. Golden value: SOG 2+ b_prod 0.21451, b_hl 0.22162, z +6.17.

### P5 Kalshi NHL leg join (`nhl_tl_legs.jsonl`)

The join key is first initial + last name (letters only) + team + Pacific tip date. Team codes are mapped LA→LAK, NJ→NJD, SJ→SJS, TB→TBL, and the raw code is tried as a fallback. `mid = (ask + bid)/2` of the last pre-tip quote. `side10` counts the leg side's wins in the last 10 games. Analysis filter: `mid >= 0.85`, `0.05 >= w`, `n10 == 10`. The date-clustered SE is `sqrt(Σ_d (S_d − μ n_d)²)/N`.

### P6 six-sport tail table (`out_median_mean_tails.jsonl`)

Input `CLA-550_scripts/a3_games_unified.jsonl` with `d < "2026-12-27"`. Per sport, sort by date and train on the first 60%. Arm A: `r <= z·sd`. Arm B: `r <= gap + z·sd`. Arm C: `r <=` the train quantile (floor index). Mirror floors use `>=`. Golden value: MLB arm A over-tail at 95% −2.6.

### P7 MLB BF blend walk-forward (`out_mlb_bf_blend_wf.json`)

β is the OLS slope of (BF − `bf_exp`) on (BF̂_{h5} − `bf_exp`) over seasons before the test season. K rung p = Poisson(`k_s` × BF) at k = 4..7. Golden value: 2025 β 0.424, BF RMSE 4.085 → 4.054.

### P8 NHL lines + tail rungs

```
cat 2026-11-*.json 2026-12-0*.json 2026-12-1*.json 2026-12-2[0-2].json   (run inside data/raw/nhl_v2/espn)
 | jq -c '.events[]? | {dt:.date, ou:(.competitions[0].odds[0].overUnder // null), h:(…homeAway == "home"… .team.abbreviation), a:(…away…)} | select(.ou != null) | . + {de:((.dt | sub("Z";":00Z") | fromdateiso8601) - 18000 | todate | .[0:10])}' > CLA-560_scripts/nhl_espn_lines.jsonl
```

Join to `CLA-073_scripts/nhl26_actual.jsonl` on `h|a|de` (UTAH→UTA plus the four codes above), then `unique_by`. The normal CDF is Abramowitz–Stegun 26.2.17. The Poisson mean is line + 0.25. Golden value: NO Over 9.5 hit 87.2 vs normal-2.2 claim 93.1 (n 109).

## Traps found

- `CLA-509_scripts/nhl_ou.jsonl` `d` is a UTC date. Key on `de` (Eastern) or 70% of games fail to join.
- Every NHL row in `CLA-550_scripts/a3_games_unified.jsonl` has `L: null`.
- In jq, `sqrt` takes no argument, and `X/2 as $m | …` binds wrongly (wrap the division in parentheses).
- `prewarm_pool.py:863` `TOTAL_SD["nhl"] = 2.2` (read-only, 02:27 PT Dec 28).
