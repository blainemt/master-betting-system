# CLA-198 helper files

Every number in the CLA-198 report came from the single-line inline `jq` programs below, run from the repo root on 2026-12-27 between 02:07 and 02:20 PST. Python and DuckDB were refused in this runner (`python3 -c "print(1+1)"` returned "requires approval"). No database or parquet file was opened. No new extract was written: every program reads an extract saved by an earlier brief.

`R` = `research/claude_architect/reports`.

## Inputs

| File | Rows | Built by | Used for |
|---|---:|---|---|
| `R/CLA-182_scripts/panel.jsonl` | 31,103 graded Kalshi tracker legs, Dec 3–25, 2026 (NBA 14,341; NCAAB 14,626; NHL 2,136) | CLA-182 | P1–P3, P5 |
| `R/CLA-182_scripts/placed_status.jsonl` | 4,334 unique placed legs, Dec 1–23 | CLA-182 | P4 |
| `R/CLA-190_scripts/nhl_goalie_start_wf.jsonl` | 3,184 NHL team-games, Oct 27, 2025 – Dec 22, 2026; `p` = walk-forward P(team's No.1 goalie starts), refit monthly on earlier months | CLA-190 | P5 |
| `R/CLA-113_scripts/games_{nba,nhl,ncaab,ncaaf,nfl,mlb}.jsonl` | 16,734 games; `tc` closing total (`tlc` for NHL), `ft` final total | CLA-113 | P6, P7 |
| `data/raw/weekend_football/20261226T1820/*.json` | 247 Kalshi NFL total rungs, 400 NCAAF total rungs with bid and ask | raw capture | P8 |
| `R/CLA-174_scripts/panel_dec26.jsonl` | 1,265 graded NBA and NHL legs on Dec 26 | CLA-174 | P9 |

## Shared helpers (pasted at the start of each program that uses them)

Date-clustered standard error of a mean over rows `{d, v}`, rounded to two decimals:

```
def cse: (length) as $n | ((map(.v)|add)/$n) as $m | (group_by(.d) | map(map(.v - $m)|add)) as $s | ($s|length) as $D | {m: (($m*100|round)/100), se: (if $D > 1 then (((($D/($D-1)) * ($s|map(.*.)|add)) | sqrt) / $n * 100 | round) / 100 else null end)};
def av(f): ((map(f)|add)/length*1000|round)/10;
```

Units: `v` is multiplied by 100 for hit-rate gaps (percentage points) and by 10,000 for Brier differences (so 2.83 means 0.000283).

## P1. Price bands by sport group and side (report 6.1)

```
jq -s -c '<cse; av> map(select(.w <= 0.05 and .b > 0 and .a < 1)) | map(. + {grp: (if .s == "ncaab" then "ncaab" else "nba_nhl" end), band: (if .mid < 0.3 then "a<30" elif .mid < 0.5 then "b30-50" elif .mid < 0.6 then "c50-60" elif .mid < 0.7 then "d60-70" elif .mid < 0.9 then "e70-90" else "f90+" end)}) | group_by([.grp, .sd, .band]) | map({grp: .[0].grp, sd: .[0].sd, band: .[0].band, n: length, D: (map(.d)|unique|length), hit: av(.y), ask: av(.a), mid: av(.mid), bid: av(.b), hm: (map({d, v: (100*(.y - .mid))}) | cse), ha: (map({d, v: (100*(.y - .a))}) | cse), hb: (map({d, v: (100*(.y - .b))}) | cse), roi_t: (map({d, v: (100*(.y/.a - 1))})|cse), roi_m: (map({d, v: (100*(.y/.b - 1))})|cse)}) | .[]' R/CLA-182_scripts/panel.jsonl
```

## P2. Pooled bands, halves, by sport (report 6.1, 6.2)

Same filter; band cut points 0.3, 0.5, 0.7, 0.9; `half` = `h1` when `d < "2026-12-15"`. Group by `band`, by `[band, half]`, by `[band, s]`.

Check values: 28,537 tight legs. 50–70c: n 2,835, hit 63.9, ask 64.0, hit − ask −0.09 (0.99), taker return −0.27% (1.59). 90c+: n 9,312, hit 94.0, ask 94.9, mid 93.8, hit − ask −0.92 (0.24), hit − mid +0.16 (0.21).

## P3. Walk-forward band shift against the mid (report 6.3)

```
jq -s -c '<cse with n> def bd: (if .mid < 0.5 then "b<50" elif .mid < 0.7 then "c50-70" elif .mid < 0.9 then "e70-90" else "f90+" end); map(select(.w <= 0.05 and .b > 0 and .a < 1) | {d, y, mid, k: ((if .s == "ncaab" then "ncaab" else "nba_nhl" end) + "|" + bd), band: bd}) as $R | ($R | map(.d) | unique) as $D | [range(5; $D|length) as $i | $D[$i] as $td | (reduce ($R[] | select(.d < $td)) as $r ({}; .[$r.k] |= ((. // {s: 0, n: 0}) | .s += ($r.y - $r.mid) | .n += 1))) as $T | $R[] | select(.d == $td) | ($T[.k] // {s: 0, n: 0}) as $c | ($c.s / ($c.n + 200)) as $sh | ([[(.mid + $sh), 0.005] | max, 0.995] | min) as $p | {d, band, sh: $sh, v: (10000 * ((.y - $p) * (.y - $p) - (.y - .mid) * (.y - .mid)))}] as $W | {all: ($W|cse), by_band: ($W | group_by(.band) | map({band: .[0].band, r: cse}))}' R/CLA-182_scripts/panel.jsonl
```

Check values: all +0.46 (0.19) on 21,803 test legs, 16 test dates; 50–70c +2.38 (1.51); 90c+ +0.30 (0.22).

## P4. Placed legs by ask band and protected status (report 6.4, 7)

```
jq -s -c '<cse; av> map(select(.y != null and .ask != null and (.sport | ascii_downcase | test("nba|nfl|nhl|ncaab|ncaaf|mlb|cbb|cfb")))) | map(. + {band: (if .ask < 0.3 then "a<30" elif .ask < 0.5 then "b30-50" elif .ask < 0.7 then "c50-70" elif .ask < 0.9 then "e70-90" elif .ask < 0.95 then "f90-95" else "g95+" end), kind: (if .prot then "PROT" else .sd end)}) | group_by([.band, .kind]) | map({band: .[0].band, kind: .[0].kind, n: length, D: (map(.d)|unique|length), hit: av(.y), ask: av(.ask), ha: (map({d, v: (100*(.y - .ask))}) | cse)}) | .[]' R/CLA-182_scripts/placed_status.jsonl
```

Check values: 4,334 legs. 50–70c YES 126 legs 64.3 vs 60.9; 90–95c NO 1,085 legs 92.4 vs 92.1; 90–95c protected 166 legs 83.7 vs 92.0; 95c+ protected 48 of 48.

## P5. Goalie-start prior joined to NHL points legs (report 5.2)

```
cat R/CLA-190_scripts/nhl_goalie_start_wf.jsonl R/CLA-182_scripts/panel.jsonl | jq -c -n 'def sg: 1/(1+((0 - .)|exp)); def lg: (./(1 - .))|log; <cse; av> reduce inputs as $r ({g: {}, legs: []}; if ($r|has("p0")) then .g[$r.d + "|" + $r.t] = $r.p elif ($r.s == "nhl") then .legs += [$r] else . end) | . as $S | [ $S.legs[] | (.l | split("-")) as $x | ($x[1][7:]) as $gm | ($x[2]) as $seg | (if ($gm|length) == 6 then [$gm[0:3], $gm[3:6]] elif ($gm|length) == 4 then [$gm[0:2], $gm[2:4]] elif ((["TB","NJ","SJ","LA"] | index($gm[0:2])) != null) then [$gm[0:2], $gm[2:5]] else [$gm[0:3], $gm[3:5]] end) as $tt | (if ($seg[0:3] == $tt[0] or $seg[0:3] == $tt[1]) then $seg[0:3] else $seg[0:2] end) as $pt | (if $pt == $tt[0] then $tt[1] else $tt[0] end) as $op | ({"TB":"TBL","NJ":"NJD","SJ":"SJS","LA":"LAK"}[$op] // $op) as $opn | . + {op: $opn, pg: $S.g[.d + "|" + $opn]} ] as $legs | ($legs | map(select(.pg != null and .w <= 0.05 and .b > 0 and .a < 1))) as $J | ($J | map(. + {f: ((0.55 - .pg) * (if .sd == "yes" then 1 else -1 end)), lo: (.mid|lg)})) as $R | ($R | map(.d) | unique) as $D | [range(5; $D|length) as $i | $D[$i] as $td | ($R | map(select(.d < $td))) as $tr | (reduce range(0; 8) as $it (0; . as $b | ($tr | map(((.lo + $b * .f) | sg) as $p | {g: (.f * (.y - $p)), h: (.f * .f * $p * (1 - $p))}) | {g: (map(.g)|add), h: (map(.h)|add)}) as $s | $b + ($s.g / ($s.h + 0.000001)))) as $beta | $R[] | select(.d == $td) | ((.lo + $beta * .f) | sg) as $p | {d, hi: (.mid >= 0.9), beta: $beta, v: (10000 * ((.y - $p) * (.y - $p) - (.y - .mid) * (.y - .mid)))}] as $W | {n_join: ($legs|map(select(.pg != null))|length), n_tight: ($J|length), buckets: ($J | map(. + {bk: (if .pg < 0.35 then "1_backup_likely" elif .pg < 0.7 then "2_mid" else "3_no1_likely" end), hi: (.mid >= 0.9)}) | group_by([.hi, .sd, .bk]) | map({hi: .[0].hi, sd: .[0].sd, bk: .[0].bk, n: length, hit: av(.y), mid: av(.mid), hm: (map({d, v: (100*(.y - .mid))})|cse)})), wf_all: ($W|cse), wf_hi: ($W|map(select(.hi))|cse)}'
```

Kalshi uses two-letter codes for four NHL teams (TB, NJ, SJ, LA); the goalie table uses TBL, NJD, SJS, LAK. The opposing team is the half of the game code that the player code does not start with.

Check values: 2,136 of 2,136 legs joined; 2,082 tight; 90c+ NO, backup likely 80 legs 96.3 vs 91.9; walk-forward tilt all +0.01 (2.58) on 1,280 legs, 90c+ +2.83 (2.03) on 279 legs.

## P6. Six-sport total residuals and side-specific tails (report 4.1, 4.2)

Input: the six `R/CLA-113_scripts/games_*.jsonl` files concatenated with `cat` (nba, nhl, ncaab, ncaaf, nfl, mlb) and piped into:

```
jq -s -c 'def mean(f): (map(f)|add)/length; def sdv(f): (mean(f)) as $m | (mean((f - $m) * (f - $m)) | sqrt); def r4: (. * 10000 | round) / 10000; group_by(.sp) | map( (.[0].sp) as $sp | (map(select(.ft != null and ((.tlc // .tc) != null)) | {d, r: (.ft - (.tlc // .tc))}) | sort_by(.d)) as $A | ($A|length) as $n | ($A | mean(.r)) as $m | ($A | sdv(.r)) as $sd | (($A | mean((.r - $m) * (.r - $m) * (.r - $m))) / ($sd * $sd * $sd)) as $sk | ($A | map(.r) | sort | .[($n/2|floor)]) as $med | [range(1; 5) as $k | ($A[0: ($k * $n / 5 | floor)]) as $tr | ($A[($k * $n / 5 | floor): (($k + 1) * $n / 5 | floor)]) as $te | ($tr | sdv(.r)) as $s | ((1.3 * $s | floor) + 0.25) as $d0 | ($tr | mean(if .r > $d0 then 1 else 0 end)) as $up | ($tr | mean(if .r < (0 - $d0) then 1 else 0 end)) as $dn | (1 - ($up + $dn) / 2) as $ps | (1 - $up) as $pc | (1 - $dn) as $pf | $te[] | (if .r < $d0 then 1 else 0 end) as $yc | (if .r > (0 - $d0) then 1 else 0 end) as $yf | {yc: $yc, yf: $yf, ps: $ps, pc: $pc, pf: $pf, d0: $d0, vc: ((($yc - $pc) * ($yc - $pc)) - (($yc - $ps) * ($yc - $ps))), vf: ((($yf - $pf) * ($yf - $pf)) - (($yf - $ps) * ($yf - $ps)))}] as $T | {sp: $sp, n: $n, d_first: $A[0].d, d_last: $A[-1].d, mean_r: ($m|r4), se_mean: (($sd / ($n|sqrt)) | r4), median_r: $med, sd: ($sd|r4), skew: ($sk|r4), p_over: ($A | mean(if .r > 0 then 1 else 0 end) | r4), p_under: ($A | mean(if .r < 0 then 1 else 0 end) | r4), nt: ($T|length), d0s: ($T|map(.d0)|unique), hit_c: ($T|mean(.yc)|r4), hit_f: ($T|mean(.yf)|r4), ps: ($T|mean(.ps)|r4), pc: ($T|mean(.pc)|r4), pf: ($T|mean(.pf)|r4), dB_c_e4: (($T|mean(.vc)) * 10000 | r4), se_c_e4: ((($T|sdv(.vc)) / (($T|length)|sqrt)) * 10000 | r4), dB_f_e4: (($T|mean(.vf)) * 10000|r4), se_f_e4: ((($T|sdv(.vf)) / (($T|length)|sqrt)) * 10000 | r4)}) | .[]'
```

Definitions: `r` = final total minus closing total. Ceiling leg = NO on "over close + d0" (hits when `r < d0`). Floor leg = YES on "over close − d0" (hits when `r > −d0`). `d0` = whole part of 1.3 × the training-block SD, plus 0.25 so no push is possible. Five chronological blocks; blocks 2–5 are scored with frequencies from all earlier blocks. Standard errors here are per game, not clustered.

Check values: MLB n 10,453, mean_r +0.4167, skew 0.7492, hit_c 0.8634, hit_f 0.9267. NFL n 3,256, mean_r +0.4502, d0 17.25, hit_c 0.8937, hit_f 0.9286. NCAAB n 2,233, hit_c 0.9015, hit_f 0.9082.

## P7. NFL by distance, era and season (report 4.3)

`games_nfl.jsonl`; season = calendar year, minus one for January and February games. Distances 7.25, 10.25, 14.25, 17.25, 21.25. Outputs: full-sample upper and lower tail shares; the same for 2015–2020 and 2021–2026; the per-season gap (upper minus lower) with its mean, standard error across 12 seasons and count of positive seasons; and a season walk-forward (test seasons from the fourth onward, frequencies from all earlier seasons).

```
jq -s -c 'def mean(f): (map(f)|add)/length; def r4: (. * 10000 | round) / 10000; map(select(.ft != null and .tc != null) | {s: (if .d[5:7] < "03" then ((.d[0:4]|tonumber) - 1) else (.d[0:4]|tonumber) end), r: (.ft - .tc)}) as $A | ($A | map(.s) | unique) as $S | [7.25, 10.25, 14.25, 17.25, 21.25] | map(. as $d | {d: $d, n: ($A|length), up: ($A | mean(if .r > $d then 1 else 0 end) | r4), dn: ($A | mean(if .r < (0 - $d) then 1 else 0 end) | r4), era1: ($A | map(select(.s <= 2020)) | {n: length, up: (mean(if .r > $d then 1 else 0 end) | r4), dn: (mean(if .r < (0 - $d) then 1 else 0 end) | r4)}), era2: ($A | map(select(.s > 2020)) | {n: length, up: (mean(if .r > $d then 1 else 0 end) | r4), dn: (mean(if .r < (0 - $d) then 1 else 0 end) | r4)}), by_season_gap: ([$S[] as $s | ($A | map(select(.s == $s))) | (mean(if .r > $d then 1 else 0 end) - mean(if .r < (0 - $d) then 1 else 0 end))] | {k: length, m: (mean(.) | r4), se: ((mean(.) as $m | (map((. - $m) * (. - $m)) | add / (length - 1) | sqrt) / (length | sqrt)) | r4), pos: (map(select(. > 0)) | length)}), wf: ([$S[3:][] as $s | ($A | map(select(.s < $s))) as $tr | ($tr | mean(if .r > $d then 1 else 0 end)) as $up | ($tr | mean(if .r < (0 - $d) then 1 else 0 end)) as $dn | (1 - ($up + $dn) / 2) as $ps | $A[] | select(.s == $s) | (if .r < $d then 1 else 0 end) as $yc | (if .r > (0 - $d) then 1 else 0 end) as $yf | {yc: $yc, yf: $yf, ps: $ps, pc: (1 - $up), pf: (1 - $dn)}] | {n: length, hit_c: (mean(.yc)|r4), hit_f: (mean(.yf)|r4), ps: (mean(.ps)|r4), pc: (mean(.pc)|r4), pf: (mean(.pf)|r4), b_sym_c: (mean((.yc - .ps) * (.yc - .ps))|r4), b_asym_c: (mean((.yc - .pc) * (.yc - .pc))|r4), b_sym_f: (mean((.yf - .ps) * (.yf - .ps))|r4), b_asym_f: (mean((.yf - .pf) * (.yf - .pf))|r4)})}) | .[]' R/CLA-113_scripts/games_nfl.jsonl
```

Check values at 17.25: upper 0.1035, lower 0.0746; season gap +0.0286 (0.0061), 11 of 12 positive; walk-forward n 2,455, hit_c 0.8941, hit_f 0.9287, symmetric claim 0.9094, side-specific 0.8996 / 0.9192.

## P8. Kalshi ladder-implied tails (report 4.4)

```
cat data/raw/weekend_football/20261226T1820/*.json | jq -c '.. | objects | select(has("ticker")) | select(.ticker | test("^KX(NFL|NCAAF)TOTAL-")) | {e: .event_ticker, x: .floor_strike, yb: (.yes_bid_dollars|tonumber), ya: (.yes_ask_dollars|tonumber), ex: .expected_expiration_time}' | jq -s -c 'def interp($x): . as $r | [range(0; ($r|length) - 1) | select($r[.].x <= $x and $r[. + 1].x >= $x)] | if length == 0 then null else .[0] as $i | ($r[$i]) as $a | ($r[$i+1]) as $b | $a.q + ($b.q - $a.q) * ($x - $a.x) / ($b.x - $a.x) end; def l50: . as $r | [range(0; ($r|length) - 1) | select($r[.].q >= 0.5 and $r[. + 1].q < 0.5)] | if length == 0 then null else .[0] as $i | ($r[$i]) as $a | ($r[$i+1]) as $b | $a.x + ($b.x - $a.x) * ($a.q - 0.5) / ($a.q - $b.q) end; def mean: add/length; def r4: (. * 10000 | round) / 10000; map(select(.yb > 0 and .ya < 1 and (.ya - .yb) <= 0.05)) | group_by(.e) | map({e: .[0].e, lg: (if (.[0].e | startswith("KXNFL")) then "nfl" else "ncaaf" end), ex: .[0].ex, r: (map({x, q: ((.yb + .ya)/2)}) | sort_by(.x))}) | map(. + {L: (.r | l50)}) | map(select(.L != null)) | map(. as $g | . + {a: ([14.25, 17.25, 21.25] | map(. as $d | {d: $d, up: ($g.r | interp($g.L + $d)), dnq: ($g.r | interp($g.L - $d))}))}) | (group_by(.lg) | map({lg: .[0].lg, games: length, rows: ([0, 1, 2] as $idx | [ $idx[] as $i | (map(.a[$i] | select(.up != null and .dnq != null))) as $v | {d: [14.25, 17.25, 21.25][$i], n: ($v|length), up: (if ($v|length) > 0 then ($v | map(.up) | mean | r4) else null end), dn: (if ($v|length) > 0 then ($v | map(1 - .dnq) | mean | r4) else null end), pos: ($v | map(select(.up > (1 - .dnq))) | length)}])})) | .[]'
```

`l50` = the total at which the linearly interpolated YES mid crosses 0.50. `interp(x)` = linearly interpolated YES mid at total `x`. Upper tail = `interp(L50 + d)`; lower tail = `1 − interp(L50 − d)`. Games without rungs on both sides at a distance are dropped for that distance.

Check values: NFL 13 games with a 50% crossing; 12 usable at 14.25 and 17.25: upper 0.1485 / lower 0.1237 and 0.1033 / 0.0768; upper above lower in 12 of 12. NCAAF: 5 games at 14.25 (0.1676 / 0.1267), 3 at 17.25.

## P9. Dec 26 holdout by band (report 6.2)

`panel_dec26.jsonl`, rows with `b > 0`, `a < 1`, `a − b <= 0.05`, mid = `(a + b) / 2`, same band cuts as P2. 1,229 tight legs (NBA 942, NHL 287). 50–70c: 92 legs, hit 68.5, ask 65.4. 90c+: 330 legs, hit 94.5, ask 94.0, mid 93.1.

## P10. Goalie prior at listing time (report 5.2, second table)

P5 with three changes: keep NO legs with `fm` (first-quote mid) between 0.02 and 0.98 and `fh >= 6` (first quote six or more hours before the game); feature `f = pg − 0.55`; benchmark and offset are `fm` instead of `mid`. Buckets split on `fm >= 0.9`.

Check values: 1,485 legs, median `fh` 10. First mid 90c+: backup likely 52 legs 88.5 vs 92.9; uncertain 243 legs 91.8 vs 92.9; No.1 likely 133 legs 88.0 vs 93.0. Walk-forward tilt against the first mid: all +1.33 (3.30) on 891 legs, 90c+ +1.75 (1.98) on 225 legs; coefficients −0.47, −0.26, 0.25, 0.31, 0.37, 0.37.

## P11. NHL points rung re-derived from the rung below (report 4.6)

```
jq -s -c '<cse; av> def mu2($m): (reduce range(0; 40) as $i ([0, 10]; ((.[0] + .[1]) / 2) as $u | if (((0 - $u)|exp) * (1 + $u)) > $m then [$u, .[1]] else [.[0], $u] end)) | (.[0] + .[1]) / 2; map(select(.s == "nhl" and .sd == "no" and .w <= 0.05 and .b > 0 and .a < 1)) | map(. + {pk: (.l | split(":")[0] | split("-") | .[0:3] | join("-")), k: (.l | split(":")[0] | split("-")[3] | tonumber)}) | group_by(.pk) | map((map(select(.k == 2)) | .[0]) as $r2 | (map(select(.k == 3)) | .[0]) as $r3 | select($r2 != null and $r3 != null) | (mu2($r2.mid)) as $u | (((0 - $u)|exp) * (1 + $u + ($u * $u / 2))) as $q | {d: $r3.d, y: $r3.y, m3: $r3.mid, q: $q}) | {pairs: length, hit: av(.y), own_mid: av(.m3), pois: av(.q), dB_e4: (map({d, v: (10000*((.y - .q) * (.y - .q) - (.y - .m3) * (.y - .m3)))})|cse)}' R/CLA-182_scripts/panel.jsonl
```

`mu2` solves the Poisson mean from the NO mid on "2 or more" by bisection; the NO probability on "3 or more" is then `exp(−μ)(1 + μ + μ²/2)`. Tight NHL NO legs by rung: 255 at rung 1, 1,544 at rung 2, 242 at rung 3. Only 25 skater-games have rungs 1 and 2 both tight (all 25 hit), so the 2-to-3 pair is the usable one.

Check values: 214 pairs on 14 dates, 25 misses, hit 88.3, own mid 90.4, Poisson 90.4, mean μ 1.07, Brier 0.10492 own against 0.10523 re-derived, difference +3.16 (3.60).

## P12. The queued prompts

`git show HEAD:research/freebuff_runs/queue/EXT-001_unabated_median_to_mean_inversion_alt_rungs.txt`, `…/EXT-002_darko_per_stat_halflife_and_nhl_starting_goalie_prior.txt`, `…/EXT-003_reverse_engineered_sharp_trader_probe_maker_midband_no_tail.txt`. The files are deleted in the working tree and present in HEAD.

## Prototype

`cla198_ext_shadow_proto.py` is a log-only sidecar sketch for the three shadow checks in report section 8. It was written by hand and **never executed** (Python is refused in this runner). Run `--selftest` first; the expected values in the self-test are the check values above.

## Traps found

- The tracker panel holds almost no own-side quotes under 30c (12 legs, all NCAAB), so the "below 30c" claim cannot be scored there.
- A cell with four or fewer slate dates gives a meaningless date-clustered standard error (protected legs at 90–95c: 0.35 on four dates). Quote the binomial error for such cells.
- `games_mlb.jsonl` totals are a multi-book average, not a half-run line; the 0.25 offset in `d0` still prevents ties.
- `games_nhl.jsonl` has only 139 games with a market total. The NHL row of P6 is too small to read.
- The football snapshot folder name (`20261226T1820`) reads as a UTC stamp: the earliest NFL game in it has an expected end of 00:30Z on Dec 27, its markets are `active` and its ladder is still centred on a 50% rung with one-cent widths. I treated the quotes as pre-game on that basis; the capture time is not recorded inside the files.
