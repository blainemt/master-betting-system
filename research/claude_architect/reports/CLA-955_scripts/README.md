# CLA-955 scripts

Everything here was produced on 2026-12-30 with inline `jq` (Python and DuckDB are refused in the parallel runner). `cla955_t955_shadow.py` was written by hand and has **not** been executed.

Path shorthand: `R` = `research/claude_architect/reports`, `S` = `R/CLA-955_scripts`. Every program below is one line; paste it inline (`jq -f` is refused).

**Holdout.** No outcome from a game dated December 27, 2026 or later was read. `nfl_total_ladder_raw.jsonl`, `out_m6_nfl_pool_audit.json` and `reg955_nfl_no_over_sealed.jsonl` hold quotes only for sealed games. `n947.jsonl` was already filtered to game dates before December 27; the `nfl_games.csv` pass repeats that filter before parsing scores; the NCAAB pass drops games dated `2026-12-27T08:00Z` or later before reading scores.

## Files

| File | Rows | Content |
|---|---|---|
| `hl955.jsonl` | 29,052 game rows plus one `NEXT` row per player-season | As-of features for a player-game with 5+ earlier games that season: `pm[7]` minutes projection and `rp/rr/ra[7]` per-minute rates for half-lives `[2,3,5,10,20,40,season]`; `lp/lr/la/lm` last 10 values (latest first); tonight `min, pts, reb, ast`. `d: "NEXT"` is the state after the player's last game on file |
| `out_h2_rmse_grid.json` | 2 | Per season: RMSE of minutes by half-life (`m`) and of points/rebounds/assists on the 7×7 grid (`p, r, a`; index = 7 × rate index + minutes index) |
| `out_h2b_frozen_forward.json` | 1 | 2026-27 paired MSE differences, frozen 2025-26 choices against season mean and against half-life 10, date-clustered |
| `lg955.jsonl` | 7,621 | `b927` real Kalshi legs (Dec 3–25) joined to `hl955` by date and ESPN id: `m` mid, `w` width in dollars, `y`, `pm`, `rt` (rate array of the leg's stat), `L` (last 10 of the leg's stat) |
| `map955.json` | 1 | Kalshi ticker player code → ESPN id, by majority vote over legs sharing date, market, side, strike, ask and bid in `CLA-625 j625` and `CLA-916 nba916` (231 of 274 codes kept: 3+ votes and more than twice the runner-up) |
| `lg955_d26.jsonl` | 610 | Dec 26 points/rebounds/assists legs joined to the `NEXT` state |
| `out_l1_leg_buckets.json`, `out_l2_leg_walkforward.json`, `out_l3_dec26_forward.json` | – | Report sections 4.4 and 5 |
| `out_m2_nfl_sym_vs_side.json` | 24 | CLA-947 `nf947` cells: side-specific expanding rate against the pooled symmetric rate |
| `out_m3_nfl_pricers.json` | 1 | 2003–2026 walk-forward of symmetric, mean-shift, two-sided and empirical pricers; Brier ×1e6; paired differences `[mean, se]` clustered by season-week |
| `out_m4_nfl_by_total_level.json` | 1 | NO Over and YES Over rates by distance and level of closing total; the booster rule cell |
| `nfl_total_ladder_raw.jsonl` | 247 | Kalshi NFL game-total rungs from `data/raw/weekend_football/20261226T1820/` (yes bid/ask, floor strike). Quotes only |
| `out_m6_nfl_pool_audit.json` | 7 | Pre-game NFL NO Over total legs in `CLA-878 pool_sharp878` with sharp price, quotes and the all-season historical rate |
| `cbb955.jsonl` | 227 | NCAAB finals before the seal from the 343 summaries left on disk (150 carry a total) |
| `t955_nfl_total_tail_table.json` | 11 | Frozen T955 table by distance |
| `reg955_nfl_no_over_sealed.jsonl` | 7 | Sealed registration: sharp price, quotes, `p_sym`, `p_shift`, `p_skew`; `outcome: null` |
| `multiple_testing_ledger.jsonl` | 10 | Every family of looks |
| `cla955_t955_shadow.py` | – | Unexecuted prototype of report section 9 |

## Shared definitions

```
PHI:  def phi: . as $x | (if 0 > $x then (0 - $x) else $x end) as $a | (1 / (1 + 0.2316419 * $a)) as $t | (1 - (0.3989422804 * ((0 - $a * $a / 2)|exp)) * ($t * (0.319381530 + $t * ((0 - 0.356563782) + $t * (1.781477937 + $t * ((0 - 1.821255978) + $t * 1.330274429)))))) as $p | if 0 > $x then (1 - $p) else $p end;

FEAT: def feat: . as $l | ($l.pm[1] - $l.pm[6]) as $dm | ($l.rt[(if $l.mk == "player_rebounds" then 5 else 4 end)] * $l.pm[(if $l.mk == "player_assists" then 0 else 1 end)]) as $pp | ($l.rt[6] * $l.pm[6]) as $pf | (if $l.side == "yes" then 1 else (0 - 1) end) as $sg | ($l.L|length) as $n10 | (if $l.side == "yes" then ($l.L|map(select($l.thr > .))|length) else ($l.L|map(select(. > ($l.thr - 0.5)))|length) end) as $loss | $l + {fr:($sg * $dm / 5), fp:($sg * ($pp - $pf) / (([$pf, 1]|max)|sqrt)), red:(if ($n10 == 10 and $loss > 1) then 1 else 0 end), n10:$n10, loss:$loss};

CL:   def r1: (. * 1000 | round) / 10; def cl: . as $R | ($R|length) as $n | if $n == 0 then {n:0} else (($R|map(.y - .m)|add) / $n) as $mu | ($R|group_by(.d)|map((map(.y - .m - $mu)|add))) as $S | ($S|length) as $D | {n:$n, D:$D, hit:((($R|map(.y)|add) / $n)|r1), mid:((($R|map(.m)|add) / $n)|r1), diff:($mu|r1), se:(if $D > 1 then ((($S|map(. * .)|add) * $D / (($D - 1) * $n * $n))|sqrt|r1) else null end)} end;
```

Index convention in `FEAT`: half-life index 0..6 = `[2,3,5,10,20,40,season]`. Frozen 2025-26 choices: minutes index 1 (3 games); points rate 4 (20) × minutes 1; rebounds rate 5 (40) × minutes 1; assists rate 4 (20) × minutes 0 (2 games). `fr` and `fp` are signed so that positive favours the leg's side. A Kalshi "k+" leg wins YES when the stat is at least `thr`.

## Programs, in run order

### H1 — as-of half-life features → `hl955.jsonl`

```
jq -s -c 'def r5: (. * 100000 | round) / 100000; def H: [2,3,5,10,20,40,1000000]; (H|map(pow(0.5; 1 / .))) as $D | map(select(.min != null and .min > 0 and .pts != null)) | group_by([.s,.id]) | .[] | sort_by(.ts) | foreach (.[], {end:true, s:.[0].s, id:.[0].id}) as $r ({n:0, W:[0,0,0,0,0,0,0], M:[0,0,0,0,0,0,0], P:[0,0,0,0,0,0,0], R:[0,0,0,0,0,0,0], A:[0,0,0,0,0,0,0], lp:[], lr:[], la:[], lm:[], out:null}; . as $s | (if $s.n > 4 then {s:$r.s, id:$r.id, d:($r.d // "NEXT"), g:$r.g, n:$s.n, st:$r.st, min:$r.min, pts:$r.pts, reb:$r.reb, ast:$r.ast, pm:[range(0;7) as $i | (($s.M[$i] / $s.W[$i])|r5)], rp:[range(0;7) as $i | (($s.P[$i] / $s.M[$i])|r5)], rr:[range(0;7) as $i | (($s.R[$i] / $s.M[$i])|r5)], ra:[range(0;7) as $i | (($s.A[$i] / $s.M[$i])|r5)], lp:$s.lp, lr:$s.lr, la:$s.la, lm:$s.lm} else null end) as $o | if $r.end == true then (.out = $o) else {n:($s.n + 1), W:[range(0;7) as $i | ($s.W[$i] * $D[$i] + 1)], M:[range(0;7) as $i | ($s.M[$i] * $D[$i] + $r.min)], P:[range(0;7) as $i | ($s.P[$i] * $D[$i] + $r.pts)], R:[range(0;7) as $i | ($s.R[$i] * $D[$i] + $r.reb)], A:[range(0;7) as $i | ($s.A[$i] * $D[$i] + $r.ast)], lp:(([$r.pts] + $s.lp)[0:10]), lr:(([$r.reb] + $s.lr)[0:10]), la:(([$r.ast] + $s.la)[0:10]), lm:(([$r.min] + $s.lm)[0:10]), out:$o} end; .out | select(. != null))' R/CLA-927_scripts/pg927.jsonl > S/hl955.jsonl
```

### H2 — RMSE grids by season → `out_h2_rmse_grid.json`

```
jq -c -n 'def r4: (. * 10000 | round) / 10000; def z7: [0,0,0,0,0,0,0]; def z49: [range(0;49) | 0]; reduce (inputs|select(.d != "NEXT")) as $r ({}; .[$r.s] |= ((. // {n:0, m:z7, p:z49, r:z49, a:z49}) | .n += 1 | .m = [range(0;7) as $j | (.m[$j] + (($r.pm[$j] - $r.min) | . * .))] | .p = [range(0;49) as $q | (.p[$q] + (($r.rp[($q / 7 | floor)] * $r.pm[$q % 7] - $r.pts) | . * .))] | .r = [range(0;49) as $q | (.r[$q] + (($r.rr[($q / 7 | floor)] * $r.pm[$q % 7] - $r.reb) | . * .))] | .a = [range(0;49) as $q | (.a[$q] + (($r.ra[($q / 7 | floor)] * $r.pm[$q % 7] - $r.ast) | . * .))])) | to_entries | map(.value.n as $n | {s:.key, n:$n, m:(.value.m|map((. / $n)|sqrt|r4)), p:(.value.p|map((. / $n)|sqrt|r4)), r:(.value.r|map((. / $n)|sqrt|r4)), a:(.value.a|map((. / $n)|sqrt|r4))} | . + {best_m:(.m|index(min)), best_p:(.p|index(min)), best_r:(.r|index(min)), best_a:(.a|index(min))})' S/hl955.jsonl
```

### H2b — season-forward paired test → `out_h2b_frozen_forward.json`

```
jq -s -c 'def sq: . * .; def cmp(a; b): . as $R | length as $n | ((map((a|sq) - (b|sq))|add) / $n) as $mu | (group_by(.d)|map(map((a|sq) - (b|sq) - $mu)|add)) as $S | ($S|length) as $D | {n:$n, D:$D, dmse:$mu, se:((($S|map(sq)|add) * $D / (($D - 1) * $n * $n))|sqrt)}; map(select(.s == "B" and .d != "NEXT")) | {min_ps_vs_flat:cmp(.pm[1] - .min; .pm[6] - .min), min_ps_vs_glob:cmp(.pm[1] - .min; .pm[3] - .min), pts_ps_vs_flat:cmp(.rp[4] * .pm[1] - .pts; .rp[6] * .pm[6] - .pts), pts_ps_vs_glob:cmp(.rp[4] * .pm[1] - .pts; .rp[3] * .pm[3] - .pts), reb_ps_vs_flat:cmp(.rr[5] * .pm[1] - .reb; .rr[6] * .pm[6] - .reb), reb_ps_vs_glob:cmp(.rr[5] * .pm[1] - .reb; .rr[3] * .pm[3] - .reb), ast_ps_vs_flat:cmp(.ra[4] * .pm[0] - .ast; .ra[6] * .pm[6] - .ast), ast_ps_vs_glob:cmp(.ra[4] * .pm[0] - .ast; .ra[3] * .pm[3] - .ast)}' S/hl955.jsonl
```

### L0 — join real legs → `lg955.jsonl`

```
cat S/hl955.jsonl R/CLA-927_scripts/b927.jsonl | jq -c -n 'reduce inputs as $r ({H:{}, L:[]}; if ($r|has("pm")) then (if $r.s == "B" then .H[($r.d + "|" + $r.id)] = $r else . end) else .L += [$r] end) | .H as $H | .L[] | . as $l | ($H[($l.sd + "|" + $l.id)]) as $h | select($h != null) | (if $l.mk == "player_points" then [$h.rp, $h.lp] elif $l.mk == "player_rebounds" then [$h.rr, $h.lr] else [$h.ra, $h.la] end) as $x | {d:$l.sd, g:$l.g, id:$l.id, mk:$l.mk, side:$l.side, thr:$l.thr, a:$l.ask, m:$l.ml, w:$l.wl, y:$l.hit, n:$h.n, pm:$h.pm, rt:$x[0], L:$x[1], lm:$h.lm}' > S/lg955.jsonl
```

### L1 — bucket tables → `out_l1_leg_buckets.json`

`jq -s -c '<CL> <FEAT> map(feat) | map(select(.m > 0.8999 and 0.9851 > .m and 0.0501 > .w)) | . as $T | [("yes","no") as $sd | ($T|map(select(.side == $sd))) as $X | {side:$sd, all:($X|cl), red:($X|map(select(.red == 1))|cl), red_h1:($X|map(select(.red == 1 and "2026-12-15" > .d))|cl), red_h2:($X|map(select(.red == 1 and .d > "2026-12-14"))|cl), notred:($X|map(select(.red == 0 and .n10 == 10))|cl), loss0:($X|map(select(.n10 == 10 and .loss == 0))|cl), role_adverse:($X|map(select((0 - 0.4) > .fr))|cl), role_flat:($X|map(select(.fr > (0 - 0.4001) and 0.4 > .fr))|cl), role_fav:($X|map(select(.fr > 0.3999))|cl), proj_adverse:($X|map(select((0 - 0.15) > .fp))|cl), proj_flat:($X|map(select(.fp > (0 - 0.1501) and 0.15 > .fp))|cl), proj_fav:($X|map(select(.fp > 0.1499))|cl)}]' S/lg955.jsonl`

### L2 — daily walk-forward offsets → `out_l2_leg_walkforward.json`

```
jq -s -c 'def lgt: (. / (1 - .)) | log; def ex: 1 / (1 + ((0 - .)|exp)); <FEAT> def wf(f): . as $T | ($T|map(.d)|unique) as $DS | [range(3; $DS|length) as $i | $DS[$i] as $d | ($T|map(select($d > .d))) as $tr | (reduce range(0;8) as $it (0; . as $b | ($tr|map((((.m|lgt) + $b * f)|ex) as $p | [((.y - $p) * f), ($p * (1 - $p) * f * f)])) as $g | $b + (($g|map(.[0])|add) / (($g|map(.[1])|add) + 1)))) as $b | ($T|map(select(.d == $d))|map((((.m|lgt) + $b * f)|ex) as $p | (((.y - $p) | . * .) - ((.y - .m) | . * .)))) | {d:$d, b:$b, n:length, s:add}] | . as $F | ($F|map(.n)|add) as $n | (($F|map(.s)|add) / $n) as $mu | ($F|length) as $D | {n:$n, days:$D, dbrier:$mu, se:((($F|map((.s - .n * $mu) | . * .)|add) * $D / (($D - 1) * $n * $n))|sqrt), b_first:($F|first|.b), b_last:($F|last|.b)}; map(feat) | map(select(0.9851 > .m and 0.0501 > .w and .m > 0.5)) | . as $A | ($A|map(select(.m > 0.8999))) as $T | {t90_role:($T|wf(.fr)), t90_proj:($T|wf(.fp)), t90_red:($T|wf(.red)), all_role:($A|wf(.fr)), all_proj:($A|wf(.fp)), all_red:($A|wf(.red)), brier_mid_90:(($T|map((.y - .m) | . * .)|add) / ($T|length)), n90:($T|length), nall:($A|length)}' S/lg955.jsonl
```

Newton steps on one coefficient with a ridge of 1 in the denominator; first three slate dates are burn-in.

### L3 — Dec 26 forward

Map: `cat R/CLA-625_scripts/j625.jsonl R/CLA-916_scripts/nba916.jsonl | jq -c -n 'reduce inputs as $r ({I:{}, V:{}}; if ($r|has("nm")) then (if $r.id != null then (([$r.sd,$r.mk,$r.side,$r.thr,$r.ask,$r.bid]|tostring) as $k | .I[$k] = (((.I[$k] // []) + [$r.id])|unique)) else . end) elif ($r|has("odbr")) then (([$r.d,$r.mk,$r.side,$r.thr,$r.a,$r.b]|tostring) as $k | (.I[$k] // []) as $c | reduce $c[] as $e (.; .V[$r.id][$e] = ((.V[$r.id][$e] // 0) + 1))) else . end) | .V | to_entries | map((.value|to_entries|sort_by(0 - .value)) as $s | {code:.key, eid:$s[0].key, v1:$s[0].value, v2:($s[1].value // 0)}) | {map:(map(select(.v1 > 2 and .v1 > (2 * .v2))) | map({key:.code, value:.eid}) | from_entries), n_codes:length, n_kept:(map(select(.v1 > 2 and .v1 > (2 * .v2)))|length), weak:(map(select((.v1 > 2 and .v1 > (2 * .v2))|not))|length)}' > S/map955.json`

Join: `cat S/map955.json S/hl955.jsonl R/CLA-916_scripts/nba916.jsonl | jq -c -n 'reduce inputs as $r ({M:null, H:{}, out:[]}; if ($r|has("map")) then .M = $r.map elif ($r|has("pm")) then (if ($r.s == "B" and $r.d == "NEXT") then .H[$r.id] = $r else . end) elif ($r.d == "2026-12-26" and $r.mk != "player_threes") then .out += [$r] else . end) | .M as $M | .H as $H | .out[] | . as $l | ($M[$l.id]) as $eid | select($eid != null) | ($H[$eid]) as $h | select($h != null) | (if $l.mk == "player_points" then [$h.rp, $h.lp] elif $l.mk == "player_rebounds" then [$h.rr, $h.lr] else [$h.ra, $h.la] end) as $x | {d:$l.d, g:$l.g, id:$eid, mk:$l.mk, side:$l.side, thr:$l.thr, a:$l.a, m:$l.m, w:($l.w / 100), y:$l.y, n:$h.n, pm:$h.pm, rt:$x[0], L:$x[1], lm:$h.lm}' > S/lg955_d26.jsonl`

Scoring is the L1 program on `lg955_d26.jsonl` with one slate (no clustered error), plus an 80c+ cut.

### M1 — NFL distribution

```
jq -s -c 'def st: . as $R | length as $n | ((map(.e)|add) / $n) as $mu | (((map((.e - $mu) * (.e - $mu))|add) / $n)|sqrt) as $sd | {n:$n, over:(map(select(.e > 0))|length), under:(map(select(0 > .e))|length), push:(map(select(.e == 0))|length), mean:$mu, se_mean:($sd / ($n|sqrt)), med:(sort_by(.e)|.[(length / 2|floor)].e), sd:$sd, skew:(((map((.e - $mu) * (.e - $mu) * (.e - $mu))|add) / $n) / ($sd * $sd * $sd)), tails:[10.5,13.5,16.5,19.5,22.5,25.5] | map(. as $k | {k:$k, hi:($R|map(select(.e > $k))|length), lo:($R|map(select((0 - $k) > .e))|length)})}; map(. + {e:(.tot - .tl), f:((if .sl > 0 then .res else (0 - .res) end) - (if .sl > 0 then .sl else (0 - .sl) end))}) | {total_all: st, total_era:(group_by(if .se > 2018 then "c2019_26" elif .se > 2010 then "b2011_18" else "a1999_2010" end)|map({k:.[0].se, s:st})), fav_margin_all:(map(. + {e:.f}) | st)}' R/CLA-947_scripts/n947.jsonl
```

Overtime split reads `data/raw/nfl_games.csv` with `jq -R -s`, columns 4 (game date), 13 (total), 14 (overtime), 29 (total line), filtered to `"2026-12-27" > .[4]`. Season, spread-size and total-level splits are `group_by` variants of the same pass.

### M3 — pricer walk-forward → `out_m3_nfl_pricers.json`

```
jq -s -c '<PHI> def sq: . * .; def bs(p): (((map((p - .y)|sq)|add) / length) * 1000000|round); def dz(a; b): . as $R | length as $n | ((map(((a - .y)|sq) - ((b - .y)|sq))|add) / $n) as $mu | (group_by(.cw)|map(map(((a - .y)|sq) - ((b - .y)|sq) - $mu)|add)) as $S | [($mu * 1000000|round), (((($S|map(sq)|add) / ($n * $n))|sqrt) * 1000000|round)]; def pc(p): (((map(p)|add) / length) * 10000|round) / 100; def cell: {n:length, hit:pc(.y), pN:pc(.pN), pM:pc(.pM), pS:pc(.pS), pE:pc(.pE), bN:bs(.pN), bM:bs(.pM), bS:bs(.pS), bE:bs(.pE), M_N:dz(.pM; .pN), S_N:dz(.pS; .pN), S_M:dz(.pS; .pM), S_E:dz(.pS; .pE)}; [10.5,13.5,16.5,19.5,22.5,25.5] as $K | map(. + {e:(.tot - .tl)}) as $G | ($G|group_by(.se)|map({se:.[0].se, n:length, s1:(map(.e)|add), s2:(map(.e|sq)|add), nh:(map(select(.e > 0))|length), s2h:(map(select(.e > 0)|.e|sq)|add), nl:(map(select(0 > .e))|length), s2l:(map(select(0 > .e)|.e|sq)|add), cu:[$K[] as $k | (map(select($k > .e))|length)], co:[$K[] as $k | (map(select(.e > (0 - $k)))|length)]})) as $T | ([range(2003;2027) as $S | ($T|map(select($S > .se))) as $P | ($P|map(.n)|add) as $n | (($P|map(.s1)|add) / $n) as $dl | (($P|map(.s2)|add) / $n) as $m2 | {key:($S|tostring), value:{n:$n, sg:($m2|sqrt), dl:$dl, sm:(($m2 - $dl * $dl)|sqrt), sh:((($P|map(.s2h)|add) / ($P|map(.nh)|add))|sqrt), sl:((($P|map(.s2l)|add) / ($P|map(.nl)|add))|sqrt), eu:[range(0;6) as $i | ((($P|map(.cu[$i])|add) + 1) / ($n + 2))], eo:[range(0;6) as $i | ((($P|map(.co[$i])|add) + 1) / ($n + 2))]}}] | from_entries) as $W | [$G[] | select(.se > 2002) | . as $g | $W[($g.se|tostring)] as $w | range(0;6) as $i | $K[$i] as $k | ({c:"TU", y:(if $k > $g.e then 1 else 0 end), pN:(($k / $w.sg)|phi), pM:((($k - $w.dl) / $w.sm)|phi), pS:(($k / $w.sh)|phi), pE:$w.eu[$i]}, {c:"TO", y:(if $g.e > (0 - $k) then 1 else 0 end), pN:(($k / $w.sg)|phi), pM:((($k + $w.dl) / $w.sm)|phi), pS:(($k / $w.sl)|phi), pE:$w.eo[$i]}) + {k:$k, se:$g.se, cw:(($g.se * 100) + $g.wk)}] as $L | {params_2003:$W["2003"], params_2026:$W["2026"], cells:($L|group_by([.c,.k])|map({c:.[0].c, k:.[0].k} + cell)), far:($L|map(select(.k > 19))|group_by(.c)|map({c:.[0].c, k:"19.5+"} + cell)), far_both:($L|map(select(.k > 19))|cell), far_recent:($L|map(select(.k > 19 and .se > 2018))|cell)}' R/CLA-947_scripts/n947.jsonl
```

`TU` = NO Over (`e < k`), `TO` = YES Over (`e > −k`). `pN` symmetric, `pM` mean shift, `pS` two-sided, `pE` expanding empirical rate with a Laplace prior.

### M6 — Kalshi ladder and pool audit

Ladder extract: `grep -h "" data/raw/weekend_football/20261226T1820/*.json | jq -R -c 'fromjson? | [.. | objects | select(.ticker? != null and (.ticker|type) == "string" and (.ticker|test("^KXNFLTOTAL-")))] | .[] | {t:.ticker, yb:(.yes_bid // .yes_bid_dollars), ya:(.yes_ask // .yes_ask_dollars), nb:(.no_bid // .no_bid_dollars), na:(.no_ask // .no_ask_dollars), fs:(.floor_strike // .cap_strike), st:.status}' > S/nfl_total_ladder_raw.jsonl`

Symmetry: per event (the two Dec 26 games are dropped as possibly in play), sort rungs by strike, take the YES mid, interpolate the strike where the mid crosses 0.5 (`M`), then read `1 − mid(M + k)` and `mid(M − k)` by linear interpolation for `k` in 10.5, 13.5, 16.5, 19.5, 22.5 and average over events.

Pool audit: `cat R/CLA-947_scripts/n947.jsonl R/CLA-878_scripts/pool_sharp878.jsonl | jq -c -n 'reduce inputs as $r ({E:[], P:{}}; if ($r|has("tl")) then .E += [($r.tot - $r.tl)] elif ($r.kind == "game_total" and $r.sp == "NFL" and $r.ph == "pregame") then .P[$r.tk + ":" + $r.side] = $r else . end) | ...'` keeps the last pre-game snapshot per ticker. Production form check: `Φ((L − main) / 13.5 + imp)` reproduces `s0` to four decimals on all seven rows.

## Traps met

- `b927` has no threes and ends Dec 25; `nba916` carries Dec 26 but keys players by Kalshi code, hence the vote map.
- `pg927` has closing totals for 2026-27 only.
- `data/cbb/summaries` now holds 343 files (it held 2,757 on Dec 26); the `status.period` field is absent, so overtime cannot be flagged there.
- The pool's `imp` field is a z-score shift, not points; ignoring it makes three of the seven sharp prices look like a different SD.
- jq object values of the form `x:(A) * 100|round) / 100` fail to parse; compute into a variable first.
