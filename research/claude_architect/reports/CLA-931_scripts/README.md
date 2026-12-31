# CLA-931 scripts: CSW % walk-forward validation, pass 4

Run 2026-12-30, 05:38 to about 06:10 AM PT, in the parallel runner. `python3 -c` was refused, so every number comes from an inline single-line `jq` program. Paste a body between single quotes (no body contains an apostrophe). Use absolute paths on both sides of any redirect and no `cd`. `R` = `/workspace/master-betting/research/claude_architect/reports`, `D` = `R/CLA-931_scripts`.

No SQLite file was opened. Nothing reads a result dated 2026-12-27 or later (MLB 2026 ended 2026-09-27).

## Inputs (written by earlier briefs, read only)

| File | Rows | Use |
|---|---|---|
| `R/CLA-629_scripts/legs629_path.jsonl` | 26,076 | 2026 Kalshi strikeout legs with as-of CSW, swinging-strike, K rate, expected batters, rest, realized batters, 6 h quote, quote time |
| `R/CLA-629_scripts/g629_steam.jsonl` | 4,560 | 2023–2025 games, both starters' as-of CSW, close, final, M0 tail prices |
| `R/CLA-631_scripts/j631.jsonl` | 6,476 | runs through five innings |
| `R/CLA-525_scripts/mlb_sp_games.jsonl` | 14,568 | starter lines 2023–2025 only (no 2026, so `kdr`/`npa`/`bat` in `l931.jsonl` are null) |

Gone from disk at run time: `CLA-255_scripts/asof.jsonl`, `CLA-350_scripts/legs350.jsonl`, `CLA-444_scripts/g444.jsonl`.

## Frozen constants

- Standardising: `xcsw = (csw - 0.28206)/0.01947`, `xsw = (sw - 0.11781)/0.02045`, `xcs = ((csw - sw) - 0.1635)/0.0157`, `xkg = (ks - (1.739631*csw - 0.269345))/0.0266`.
- Tier cuts (2023–2025 starters, CLA-444): `csw` 0.273721 / 0.289983; `sw` 0.107911 / 0.12555; `bf` 21.899624 / 23.285714.
- Folds: test months May to September 2026; train on every leg dated before the test month.
- Fit classes: `FL` mid ≥ 0.850, `CE` mid ≤ 0.150, `MID` otherwise, compared on `mc = round(mid*1000)`.
- Date-clustered z for a residual: sum over slates of slate sums, divided by the root of the sum of squared slate sums. Brier differences: centred slate sums.

## Extracts

**J1 `l931.jsonl`** (`cat R/CLA-525_scripts/mlb_sp_games.jsonl R/CLA-629_scripts/legs629_path.jsonl | jq -c -n '<body>' > D/l931.jsonl`)

```
reduce inputs as $r ({S:[],L:[]}; if ($r|has("bat")) then (if $r.y == 2026 then .S += [$r] else . end) else .L += [$r] end) | . as $in | ($in.S | sort_by(.d) | group_by(.d) | reduce .[] as $D ({T:{},G:{pa:0,k:0},M:{}}; .T as $T | .G as $G | (if $G.pa > 2000 then ($G.k / $G.pa) else 0.225 end) as $lk | .M = (reduce $D[] as $x (.M; ($T[($x.bat|tostring)] // {pa:0,k:0}) as $h | .[($x.pk|tostring)+"|"+($x.pid|tostring)] = {npa:$h.pa, kdr:((($h.k + 150*$lk)/($h.pa+150))/$lk), bat:$x.bat})) | reduce $D[] as $x (.; ($x.bat|tostring) as $t | .T[$t] = ((.T[$t] // {pa:0,k:0}) | .pa += $x.pa | .k += $x.k) | .G.pa += $x.pa | .G.k += $x.k)) | .M) as $M | $in.L[] | . as $q | ($M[($q.gp|tostring)+"|"+($q.pid|tostring)]) as $o | {d:$q.d,gp:$q.gp,pid:$q.pid,r:$q.r,y:$q.y,mid:$q.mid,bid:$q.bid,ask:$q.ask,csw:$q.csw,sw:$q.sw,ks:$q.ks,bf:$q.bf,rest:$q.rest,apa:$q.apa,a6:$q.a6,b6:$q.b6,qts:$q.qts,tip:$q.tip,kdr:($o.kdr // null),npa:($o.npa // null),bat:($o.bat // null)}
```

**J2 `g931.jsonl`** (`cat R/CLA-631_scripts/j631.jsonl R/CLA-629_scripts/g629_steam.jsonl | jq -n -c '<body>' > D/g931.jsonl`)

```
reduce inputs as $r ({R:{},G:[]}; if ($r|has("r5")) then .R[($r.pk|tostring)] = {r5:$r.r5, inn:$r.inn} else .G += [$r] end) | .R as $R | .G[] | . + ($R[(.pk|tostring)] // {r5:null,inn:null})
```

## Stage W1: walk-forward fits → `wf931.jsonl` (`jq -s -c '<body>' D/l931.jsonl > D/wf931.jsonl`, about one minute)

Rows with `coef:true` are the 15 fold fits (`a1` = intercept-only; `bc`, `bs`, `bcs`, `bk` = [intercept, slope] for CSW, swinging-strike, called-strike, K over CSW). Other rows are out-of-sample legs with `p1` (recal), `pc`, `ps`, `pcs`, `pk`.

```
def lo: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def fit1($rows): reduce range(0;8) as $i (0; . as $a | ($rows | reduce .[] as $r ([0,0]; (($r.o + $a)|sg) as $p | [(.[0] + ($r.y - $p)), (.[1] + $p * (1 - $p))])) as $s | $a + ($s[0] / $s[1])); def fit2($rows; $k): reduce range(0;8) as $i ([0,0]; . as $ab | ($rows | reduce .[] as $r ([0,0,0,0,0]; ($r[$k]) as $x | (($r.o + $ab[0] + $ab[1] * $x)|sg) as $p | ($p * (1 - $p)) as $w | [(.[0] + ($r.y - $p)), (.[1] + ($r.y - $p) * $x), (.[2] + $w), (.[3] + $w * $x), (.[4] + $w * $x * $x)])) as $s | (($s[2] * $s[4]) - ($s[3] * $s[3])) as $det | [($ab[0] + (($s[4] * $s[0] - $s[3] * $s[1]) / $det)), ($ab[1] + (($s[2] * $s[1] - $s[3] * $s[0]) / $det))]); map(. + {mc:((.mid * 1000)|round)}) | map(. + {o:(.mid|clip|lo), fc:(if .mc >= 850 then "FL" elif .mc > 150 then "MID" else "CE" end), xcsw:((.csw - 0.28206) / 0.01947), xsw:((.sw - 0.11781) / 0.02045), xcs:(((.csw - .sw) - 0.1635) / 0.0157), xkg:((.ks - (1.739631 * .csw - 0.269345)) / 0.0266)}) as $L | ["2026-05-01","2026-06-01","2026-07-01","2026-08-01","2026-09-01","2026-10-01"] as $E | ["FL","MID","CE"][] as $c | ($L | map(select(.fc == $c))) as $LC | range(0;5) as $i | ($LC | map(select(.d < $E[$i]))) as $tr | ($LC | map(select(.d >= $E[$i] and .d < $E[$i+1]))) as $te | fit1($tr) as $a1 | fit2($tr;"xcsw") as $bc | fit2($tr;"xsw") as $bs | fit2($tr;"xcs") as $bcs | fit2($tr;"xkg") as $bk | ([{coef:true, fc:$c, from:$E[$i], ntr:($tr|length), nte:($te|length), a1:$a1, bc:$bc, bs:$bs, bcs:$bcs, bk:$bk}] + ($te | map({d,gp,pid,r,y,mid,bid,ask,mc,fc,fold:$i,csw,sw,ks,bf,apa,rest,xcsw,xsw,xcs,xkg, p1:((.o + $a1)|sg), pc:((.o + $bc[0] + $bc[1] * .xcsw)|sg), ps:((.o + $bs[0] + $bs[1] * .xsw)|sg), pcs:((.o + $bcs[0] + $bcs[1] * .xcs)|sg), pk:((.o + $bk[0] + $bk[1] * .xkg)|sg)}))) | .[]
```

## Passes on `wf931.jsonl` (`jq -s -c '<body>' D/wf931.jsonl`)

**A1 Brier by band** → `res_a1_brier_bands.jsonl`

```
def sq: . * .; def agg($X; v): ($X|length) as $N | (($X|map(v)|add) / $N) as $m | (($X|group_by(.d)|map((map(v)|add) - length * $m)|map(. * .)|add|sqrt) / $N) as $se | {d_e4:(($m * 1000000|round) / 100), se_e4:(($se * 1000000|round) / 100), z:(if $se > 0 then (($m / $se * 100|round) / 100) else null end)}; map(select(.coef|not)) | map(. + {band:(if .mc >= 960 then "1_Y96+" elif .mc >= 900 then "2_Y90-96" elif .mc >= 850 then "3_Y85-90" elif .mc > 150 then "4_MID" elif .mc > 100 then "5_N85-90" elif .mc > 40 then "6_N90-96" else "7_N96+" end)}) as $R | (($R|group_by(.band)|map([.[0].band, .])) + [["ALL",$R],["Y90+",($R|map(select(.mc >= 900)))],["Y85+",($R|map(select(.mc >= 850)))],["N90+",($R|map(select(100 >= .mc)))],["N85+",($R|map(select(150 >= .mc)))]]) | map(.[0] as $b | .[1] as $X | {band:$b, n:($X|length), nd:($X|map(.d)|unique|length), yes_rate:(((($X|map(.y)|add) / ($X|length)) * 1000|round) / 10), mid:(((($X|map(.mid)|add) / ($X|length)) * 1000|round) / 10), brier_mid_e4:(((($X|map((.y - .mid)|sq)|add) / ($X|length)) * 10000|round)), cal_vs_mid:agg($X; ((.y - .p1)|sq) - ((.y - .mid)|sq)), csw_vs_cal:agg($X; ((.y - .pc)|sq) - ((.y - .p1)|sq)), sw_vs_cal:agg($X; ((.y - .ps)|sq) - ((.y - .p1)|sq)), cs_vs_cal:agg($X; ((.y - .pcs)|sq) - ((.y - .p1)|sq)), kgap_vs_cal:agg($X; ((.y - .pk)|sq) - ((.y - .p1)|sq))}) | .[]
```

**A2 selection swaps** → `res_a2_selection_swaps.jsonl`

```
map(select(.coef|not)) as $R | def rv($k; $yes): (if $yes then .[$k] else (1 - .[$k]) end) | ((. * 100000)|round) / 100000; def hr($X; $yes): if ($X|length) == 0 then {n:0} else {n:($X|length), hit:(((($X|map(if $yes then .y else (1 - .y) end)|add) / ($X|length)) * 1000 | round) / 10), p:(((($X|map(if $yes then .mid else (1 - .mid) end)|add) / ($X|length)) * 1000 | round) / 10)} end; [[true, 0.90], [true, 0.94], [false, 0.90], [false, 0.94]] | map(.[0] as $yes | .[1] as $t | ($R | map(select(if $yes then .fc == "FL" else .fc == "CE" end))) as $U | ["mid","p1","pc","ps","pcs","pk"] | map(. as $k | ($U | map(select(rv($k;$yes) >= $t))) as $S | ($U | map(select(rv("p1";$yes) >= $t))) as $B | {side:(if $yes then "YES" else "NO" end), t:$t, key:$k, set:hr($S;$yes), added_vs_p1:hr(($S|map(select(rv("p1";$yes) < $t)));$yes), dropped_vs_p1:hr(($B|map(select(rv($k;$yes) < $t)));$yes)})) | add | .[]
```

**A4 top-k by model rank** → `res_a4_topk.jsonl`

```
map(select((.coef|not) and .fc == "FL")) as $R | ["mid","pc","ps","pcs","pk"] | map(. as $k | [3,4] | map(. as $K | ($R | group_by(.d) | map(group_by(.pid) | map(max_by(.[$k])) | sort_by([(0 - .[$k]), (.ask - .bid), .pid]) | select(length >= $K) | .[0:$K])) as $T | {key:$k, K:$K, slates:($T|length), leg_hit:((($T|map(map(.y)|add)|add) / (($T|length) * $K) * 1000 | round) / 10), all_hit:((($T|map(if (map(.y)|add) == $K then 1 else 0 end)|add) / ($T|length) * 1000 | round) / 10), prod_mid:((($T|map(reduce .[] as $l (1; . * $l.mid))|add) / ($T|length) * 1000 | round) / 10), mean_leg_mid:((($T|map(map(.mid)|add)|add) / (($T|length) * $K) * 1000 | round) / 10), mult:((($T|map(1 / (reduce .[] as $l (1; . * $l.ask)))|add) / ($T|length) * 1000 | round) / 1000), gross_per_dollar:((($T|map(if (map(.y)|add) == $K then (1 / (reduce .[] as $l (1; . * $l.ask))) else 0 end)|add) / ($T|length) * 1000 | round) / 1000)})) | add | .[]
```

**A5 tier buckets, test window** → `res_a5_bucket_tiers.jsonl`

```
def r1: (. * 1000|round) / 10; map(select(.coef|not)) | map(. + {ct:(if .csw < 0.273721 then "lo" elif .csw < 0.289983 then "mid" else "hi" end), st:(if .sw < 0.107911 then "lo" elif .sw < 0.12555 then "mid" else "hi" end), band:(if .mc >= 900 then "Y90+" elif .mc >= 850 then "Y85-90" elif 100 >= .mc then "N90+" elif 150 >= .mc then "N85-90" else "MID" end)}) | map(select(.band != "MID")) | map(. + {h:(if .mc >= 850 then .y else (1 - .y) end), p:(if .mc >= 850 then .mid else (1 - .mid) end)}) as $R | def cell($X): ($X|length) as $N | (($X|map(.h - .p)|add) / $N) as $m | ($X|group_by(.d)|map(map(.h - .p)|add)) as $dd | {n:$N, hit:(($X|map(.h)|add) / $N|r1), p:(($X|map(.p)|add) / $N|r1), res:($m|r1), z:((($dd|add) / (($dd|map(. * .)|add)|sqrt) * 100|round) / 100), brier_e4:((($X|map((.h - .p)|. * .)|add) / $N * 10000)|round), months_pos:($X|group_by(.fold)|map(if (map(.h - .p)|add) > 0 then 1 else 0 end)|add)}; ($R|group_by(.band)|map(. as $B | {band:.[0].band, all:cell($B), csw:($B|group_by(.ct)|map({t:.[0].ct} + cell(.))), sw:($B|group_by(.st)|map({t:.[0].st} + cell(.))), lowcsw_shortleash:cell($B|map(select(.csw < 0.273721 and .bf < 21.899624)))})) | .[]
```

## Passes on `l931.jsonl` (`jq -s -c '<body>' D/l931.jsonl`)

Shared helpers used below (prepend where a body starts with `<H>`):

```
def r1: (. * 1000|round) / 10; def cell($X): ($X|length) as $N | if $N == 0 then {n:0} else ($X|group_by(.d)|map(map(.y - .mid)|add)) as $dd | {n:$N, hit:(($X|map(.y)|add) / $N|r1), mid:(($X|map(.mid)|add) / $N|r1), res:((($X|map(.y - .mid)|add) / $N)|r1), z:((($dd|add) / (($dd|map(. * .)|add)|sqrt) * 100|round) / 100)} end;
```

**C1 CSW × leash grid, YES mid ≥ 0.90** → `res_c1_grid_y90.json`

```
<H> def grid($R; $g): [range(0;3)] | map(. as $c | [range(0;3)] | map(. as $b | {t:$c, bf:$b} + cell($R|map(select(.[$g] == $c and .bt == $b))))) | flatten; map(. + {mc:((.mid * 1000)|round)}) | map(select(.mc >= 900)) | map(. + {ct:(if .csw < 0.273721 then 0 elif .csw < 0.289983 then 1 else 2 end), st:(if .sw < 0.107911 then 0 elif .sw < 0.12555 then 1 else 2 end), bt:(if .bf < 21.899624 then 0 elif .bf < 23.285714 then 1 else 2 end)}) as $R | {full_n:($R|length), full_csw_bf:grid($R;"ct"), full_sw_bf:grid($R;"st"), bf_only:([range(0;3)]|map(. as $b | {bf:$b} + cell($R|map(select(.bt == $b))))), rung:($R|group_by(.r)|map({r:.[0].r} + cell(.)))}
```

**C2 month-by-month cell picker** → `res_c2_cell_picker.jsonl` (cell key = tier × 3 + leash tier; `gc` CSW grid, `gs` swinging-strike grid)

```
def r1: (. * 1000|round) / 10; def cellv($X): ($X|length) as $N | if $N == 0 then {n:0} else ($X|group_by(.d)|map(map(.v)|add)) as $dd | {n:$N, hit:(($X|map(.h)|add) / $N|r1), p:(($X|map(.p)|add) / $N|r1), res:((($X|map(.v)|add) / $N)|r1), z:((($dd|add) / (($dd|map(. * .)|add)|sqrt) * 100|round) / 100)} end; ["2026-05-01","2026-06-01","2026-07-01","2026-08-01","2026-09-01","2026-10-01"] as $E | map(. + {mc:((.mid * 1000)|round), ct:(if .csw < 0.273721 then 0 elif .csw < 0.289983 then 1 else 2 end), st:(if .sw < 0.107911 then 0 elif .sw < 0.12555 then 1 else 2 end), bt:(if .bf < 21.899624 then 0 elif .bf < 23.285714 then 1 else 2 end)}) as $all | ["YES","NO"] | map(. as $side | ($all | map(select(if $side == "YES" then .mc >= 900 else 100 >= .mc end)) | map(. + {h:(if $side == "YES" then .y else (1 - .y) end), p:(if $side == "YES" then .mid else (1 - .mid) end)}) | map(. + {v:(.h - .p), gc:(.ct * 3 + .bt), gs:(.st * 3 + .bt)})) as $R | ["gc","gs"] | map(. as $g | ([range(0;5)] | map(. as $i | ($R|map(select(.d < $E[$i]))) as $tr | ($R|map(select(.d >= $E[$i] and .d < $E[$i+1]))) as $te | ($tr|group_by(.[$g])|map({key:.[0][$g], n:length, m:((map(.v)|add) / length)})|map(select(.n >= 15))) as $cs | ($cs|max_by(.m)) as $best | ($cs|min_by(.m)) as $worst | {from:$E[$i], best:$best, worst:$worst, tb:($te|map(select(.[$g] == $best.key))), tw:($te|map(select(.[$g] == $worst.key))), ta:$te})) as $F | {side:$side, grid:$g, folds:($F|map({from, best_key:.best.key, best_n:.best.n, best_m:(.best.m|r1), worst_key:.worst.key, worst_n:.worst.n, worst_m:(.worst.m|r1), tb_n:(.tb|length), tb_res:(if (.tb|length) > 0 then (((.tb|map(.v)|add) / (.tb|length))|r1) else null end), tw_n:(.tw|length), tw_res:(if (.tw|length) > 0 then (((.tw|map(.v)|add) / (.tw|length))|r1) else null end)})), best_pooled:cellv($F|map(.tb)|add), worst_pooled:cellv($F|map(.tw)|add), all:cellv($F|map(.ta)|add)})) | flatten | .[]
```

Note: the NO side of C2 does not require `bid > 0`; C10 does, which is why C10 has 4,498 legs over the season.

**C6 / C7 flag offsets, walk-forward.** Same `lo`, `sg`, `clip`, `fit1`, `fit2` as W1, with `fit2` guarded by `if $det < 0.0000001 then $ab else … end`, and `agg` as in A1 with an `n` field. Flags: `f1` = csw < 0.273721 and bf < 21.899624; `f2` = sw < 0.107911; `f3` = csw < 0.273721; `f4` = bf < 21.899624; `f5` = bf < 21.899624 and csw < 0.289983; `xbf` = (bf − 22.6)/1.1. For each fit floor (`mc` ≥ 850 or ≥ 900; C7 uses 900 only) and each flag: five folds, `fit1` and `fit2($tr; flag)`, test rows scored as `db` = Brier(flag model) − Brier(intercept-only) and `dm` = Brier(flag model) − Brier(mid). Outputs `res_c6_flag_offset_wf.jsonl` (f1, f2, f3 at both floors) and the `wf` block of `res_c7_leash.json` (f4, f5, xbf). C7 also writes `months` (cell by `.d[0:7]` for short, other, f1), `leash_rung` (short yes/no × rung 2, 3, 4+), `halves` and the under-18-batters rates.

**C11 the S931-1 cell forward** → `res_c11_s931_wf.json`: the C6 program on `mc` ≥ 900 with one flag `f6` = bf < 21.899624 and rung = 2; adds `months` (cell by `.d[0:7]` on flagged legs), `test_window` (flagged, May onward), `pre_may`, and `test_window_other_r2` (unflagged rung 2, May onward).

**C8 ticket replay with tilts** → `res_c8_tilt_tickets.jsonl` (forward-picked cell keys from C2 are hard-coded per fold)

```
def r1: (. * 1000|round) / 10; [0,1,2,2,0] as $bc | [3,0,0,3,3] as $bs | map(. + {mc:((.mid * 1000)|round)}) | map(select(.mc >= 850 and .d >= "2026-05-01")) | map(. + {fold:(if .d < "2026-06-01" then 0 elif .d < "2026-07-01" then 1 elif .d < "2026-08-01" then 2 elif .d < "2026-09-01" then 3 else 4 end), ct:(if .csw < 0.273721 then 0 elif .csw < 0.289983 then 1 else 2 end), st:(if .sw < 0.107911 then 0 elif .sw < 0.12555 then 1 else 2 end), bt:(if .bf < 21.899624 then 0 elif .bf < 23.285714 then 1 else 2 end)}) | map(. + {none:0, f1:(if .ct == 0 and .bt == 0 then 1 else 0 end), f4:(if .bt == 0 then 1 else 0 end), wfc:(if (.ct * 3 + .bt) == $bc[.fold] then 1 else 0 end), wfs:(if (.st * 3 + .bt) == $bs[.fold] then 1 else 0 end)}) as $R | ["none","f1","f4","wfc","wfs"] | map(. as $k | [3,4,8,16] | map(. as $K | ($R | group_by(.d) | map(group_by(.pid) | map(max_by(.mid)) | sort_by([(0 - (.mid + 0.03 * .[$k])), (.ask - .bid), .pid]) | select(length >= $K) | .[0:$K])) as $T | if ($T|length) == 0 then {key:$k, K:$K, slates:0} else {key:$k, K:$K, slates:($T|length), leg_hit:((($T|map(map(.y)|add)|add) / (($T|length) * $K))|r1), all_hit:((($T|map(if (map(.y)|add) == $K then 1 else 0 end)|add) / ($T|length))|r1), prod_mid:((($T|map(reduce .[] as $l (1; . * $l.mid))|add) / ($T|length))|r1), mean_mid:((($T|map(map(.mid)|add)|add) / (($T|length) * $K))|r1), flagged_share:((($T|map(map(.[$k])|add)|add) / (($T|length) * $K))|r1), mean_misses:((($T|map($K - (map(.y)|add))|add) / ($T|length) * 100|round) / 100), gross_per_dollar:((($T|map(if (map(.y)|add) == $K then (1 / (reduce .[] as $l (1; . * $l.ask))) else 0 end)|add) / ($T|length) * 1000 | round) / 1000)} end)) | flatten | .[]
```

**C9 robustness of the short-leash 2+ K cell** → `res_c9_leash_robust.json`

```
def r1: (. * 1000|round) / 10; def zc($X; k; v): ($X|group_by(k)|map(map(v)|add)) as $dd | if ($dd|length) == 0 then null else ((($dd|add) / (($dd|map(. * .)|add)|sqrt) * 100|round) / 100) end; def cell($X): ($X|length) as $N | if $N == 0 then {n:0} else {n:$N, hit:(($X|map(.y)|add) / $N|r1), mid:(($X|map(.mid)|add) / $N|r1), ask:(($X|map(.ask)|add) / $N|r1), width_c:((($X|map(.ask - .bid)|add) / $N * 1000|round) / 10), z_mid_date:zc($X; .d; .y - .mid), z_mid_pitcher:zc($X; .pid; .y - .mid), z_ask_date:zc($X; .d; .y - .ask), pitchers:($X|map(.pid)|unique|length), top_pitcher_n:($X|group_by(.pid)|map(length)|max)} end; map(. + {mc:((.mid * 1000)|round), wc:(((.ask - .bid) * 100)|round), age:((.tip - .qts) / 60), short:(.bf < 21.899624)}) as $A | ($A|map(select(.mc >= 900))) as $Y | ($Y|map(select(.short))) as $S | ($S|map(select(.r == 2))) as $S2 | {S_short_y90:cell($S), S2_short_r2:cell($S2), S2_tight2c:cell($S2|map(select(2 >= .wc))), S2_wide3c:cell($S2|map(select(.wc >= 3))), S2_fresh90m:cell($S2|map(select(90 >= .age))), S2_stale:cell($S2|map(select(.age > 90))), S2_rest5plus:cell($S2|map(select(.rest >= 5))), S2_rest_le4:cell($S2|map(select(4 >= .rest))), S2_h1:cell($S2|map(select(.d < "2026-07-01"))), S2_h2:cell($S2|map(select(.d >= "2026-07-01"))), other_r2:cell($Y|map(select((.short|not) and .r == 2))), other_r2_fresh:cell($Y|map(select((.short|not) and .r == 2 and 90 >= .age))), S_6h:(($A|map(select(.short and .a6 != null and .b6 != null))|map(. + {mid:((.a6 + .b6) / 2), ask:.a6, bid:.b6})|map(select(((.mid * 1000)|round) >= 900))) as $H | cell($H)), other_6h:(($A|map(select((.short|not) and .a6 != null and .b6 != null))|map(. + {mid:((.a6 + .b6) / 2), ask:.a6, bid:.b6})|map(select(((.mid * 1000)|round) >= 900))) as $H | cell($H)), S85_90:cell($A|map(select(.short and .mc >= 850 and .mc < 900))), S85_90_r2:cell($A|map(select(.short and .mc >= 850 and .mc < 900 and .r == 2)))}
```

**C10 NO ceilings** → `res_c10_no_ceilings.json`: legs with `mc` ≤ 100 and `bid > 0`; cell on the NO side (hit = 1 − y, residual = mid − y) for all, by leash tier, CSW tier, swinging-strike tier, low-swinging-strike × long leash by half, three claimed-probability bands (`mc` 0–40, 40–70, 70–100) and by month.

**C3 ask bands** (printed only): `ac = round(ask*100)`; cells for `ac` 96–99 (all, width ≤ 2c, by CSW tier), 93–95, 90–92.

**Mechanism row** (printed only): YES `mc` ≥ 900 and rung 2, grouped by `bf < 21.899624`: mean `bf`, mean `apa`, mean `apa − bf`, share with `apa < 18`, mean `ks`, mean `csw`, misses.

## Passes on `g931.jsonl` (`jq -s -c '<body>' D/g931.jsonl`)

**B1 season-forward tiers** → `res_b1_totals_tiers.jsonl`

```
def q($p): sort | .[((length - 1) * $p | floor)]; def b(c): if c then 1 else 0 end; def cm($X; v): ($X|length) as $N | if $N == 0 then null else (($X|map(v)|add) / $N) as $m | (($X|group_by(.d)|map((map(v)|add) - length * $m)|map(. * .)|add|sqrt) / $N) as $se | {n:$N, m:(($m * 10000|round) / 10000), se:(($se * 10000|round) / 10000)} end; def dz($H; $L; v): cm($H; v) as $h | cm($L; v) as $l | {hi:$h.m, lo:$l.m, diff:((($h.m - $l.m) * 10000|round) / 10000), z:((($h.m - $l.m) / ((($h.se * $h.se) + ($l.se * $l.se))|sqrt) * 100|round) / 100)}; . as $A | [2024, 2025] | map(. as $T | ($A|map(select(.y < $T))) as $tr | ($A|map(select(.y == $T))) as $te0 | ($tr|map(.c2)|[q(0.3333), q(0.6667)]) as $cut | (($tr|map(select(.r5 != null))|map(.r5)|add) / ($tr|map(select(.r5 != null))|map(.tl)|add)) as $phi | ($te0|map(. + {t:(if .c2 < $cut[0] then 0 elif .c2 < $cut[1] then 1 else 2 end)})) as $te | ($te|map(select(.t == 2))) as $H | ($te|map(select(.t == 0))) as $L | {test:$T, ntr:($tr|length), nte:($te|length), cut:$cut, phi:$phi, tiers:($te|group_by(.t)|map(. as $X | {t:.[0].t, n:length, tl:cm($X; .tl).m, tot_minus_tl:cm($X; .tot - .tl), over_res:cm(($X|map(select(.tot != .tl))); b(.tot > .tl) - .tp), bust6:cm($X; b(.tot > .tl + 6)), bust7:cm($X; b(.tot > .tl + 7)), bust8:cm($X; b(.tot > .tl + 8)), pc6:cm(($X|map(select(.pc != null))); .pc[0]), pc7:cm(($X|map(select(.pc != null))); .pc[1]), pc8:cm(($X|map(select(.pc != null))); .pc[2]), low5:cm($X; b(.tot < .tl - 5)), pf5:cm(($X|map(select(.pf != null))); .pf[0]), f5res:cm(($X|map(select(.r5 != null))); .r5 - $phi * .tl), lateres:cm(($X|map(select(.r5 != null))); (.tot - .r5) - (1 - $phi) * .tl)})), hi_lo:{tot:dz($H;$L; .tot - .tl), f5:dz(($H|map(select(.r5 != null))); ($L|map(select(.r5 != null))); .r5 - $phi * .tl), late:dz(($H|map(select(.r5 != null))); ($L|map(select(.r5 != null))); (.tot - .r5) - (1 - $phi) * .tl), bust6:dz($H;$L; b(.tot > .tl + 6)), bust7:dz($H;$L; b(.tot > .tl + 7)), bust8:dz($H;$L; b(.tot > .tl + 8)), bust7_vs_pc:dz(($H|map(select(.pc != null))); ($L|map(select(.pc != null))); b(.tot > .tl + 7) - .pc[1]), low5:dz($H;$L; b(.tot < .tl - 5)), over:dz(($H|map(select(.tot != .tl))); ($L|map(select(.tot != .tl))); b(.tot > .tl) - .tp)}}) | .[]
```

Pooled values in the report are inverse-variance combinations of the two seasons' `diff` with SE = `diff / z`.

**B2 tail offset, one season to the other** → `res_b2_tail_offset_wf.jsonl`: rows with `pc != null`; for train/test pairs [2024, 2025] and [2025, 2024], k index 0–2 (close+6, +7, +8) and feature in `c2`, `cmin`, `w2`, `k2` (standardised on the training season): offset `logit(pc[k])`, outcome `tot > tl + 6 + k`, `fit1` and `fit2` with 10 Newton steps; test Brier of intercept-only against `pc`, and of the slope model against intercept-only, slate-clustered.

**B3 stratified contrast** → `res_b3_tail_stratified.jsonl`: `c2` and `k2` terciles from earlier seasons; residual = bust close+7 − `pc[1]`; high-minus-low `c2` within each `k2` tier and the reverse; `k2` overall; hit rate of NO Over close+7 for all games and with the low `c2` tier dropped. Cells with 7 to 23 games (off-diagonal) are not interpretable.

**Three-season cut** (printed only): `c2` terciles over all 4,560 games = 0.276258 / 0.288090.

## Traps met

- A stream written as `(obj), (rows[])` at top level was avoided (earlier runs had it refused); the fold row and test rows are concatenated into one array and unpacked with `.[]`.
- Mids must be compared in tenths of a cent (`round(mid*1000)`); `0.9` is stored as `0.9` on some rows and `0.8999…` on others.
- `ks` is an existing field (strikeout rate): a derived grid key must not reuse the name.
- Sibling extracts disappear between sessions. `l931.jsonl` and `g931.jsonl` are self-contained copies of everything this brief used.
- The session clock ran at well under half the pace it felt: all analysis took about 20 minutes of wall clock.
