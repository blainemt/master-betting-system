# CLA-963 programs (walk-forward pass 4, candidate X handles)

Run 2026-12-30, 07:21 to 07:50 AM PT, in the Claude Architect parallel runner. `python3` was
refused, so every stage is a single-line `jq` program run inline with absolute paths. `R` below stands
for `/workspace/master-betting/research/claude_architect/reports` and `S` for `R/CLA-963_scripts`;
write the full path when running, because shell variables are refused. No program contains an
apostrophe. `cla963_shadow_tags.py` is **unexecuted**.

Holdout: no result dated 2026-12-27 or later is read. `box963` filters games to
`date < "2026-12-27T08:00Z"`; `st963` filters legs to `sd < "2026-12-27"`; the 160 rows of
`CLA-287_scripts/s2c_dec27.jsonl` have `y` null on every row and only their pre-game fields are used.

## Inputs

| File | Rows | Note |
|---|---|---|
| `data/raw/grading/espn_nhl_4*.json` | 338 files | ESPN NHL summaries; 317 are final and before Dec 27 |
| `R/CLA-921_scripts/j921.jsonl` | 2,400 | graded `KXNHLPTS` legs Dec 3-26: `m` mid 30 min before start, `a`, `b`, `w` (cents), `y`, `tok` = team + initial + surname, `pos` |
| `R/CLA-287_scripts/s2c_dec27.jsonl` | 160 | Dec 27 pre-game rows with prior-season MoneyPuck `ixg60` and `player_key` |
| `R/CLA-956_scripts/e956.jsonl` | 34,266 | NBA player-games; season `s` = B is 2026-27 (7,606 rows, Oct 20-Dec 25) |
| `R/CLA-956_scripts/l956.jsonl` | 9,488 | graded NBA legs Dec 3-25: `k` 0 points, 1 rebounds, 2 assists; `ml` mid, `wl` width in dollars |
| `R/CLA-956_scripts/p956.jsonl` | 394 | placed `*PROT` floors (343 with state, 51 `miss:true`) |
| `R/CLA-921_scripts/dab921.jsonl` | 546 | graded Dabble NHL legs with position |

## Stage A1: `box963.jsonl` (11,412 rows, 317 games, 790 skaters, Oct 28-Dec 26)

```
cat data/raw/grading/espn_nhl_4*.json | jq -c 'def sec: split(":") | ((.[0]|tonumber)*60 + (.[1]|tonumber)); (.header.competitions[0]) as $c | select($c.status.type.name == "STATUS_FINAL" and $c.date < "2026-12-27T08:00Z") | .header.id as $e | ($c.date | strptime("%Y-%m-%dT%H:%MZ") | mktime - 28800 | strftime("%Y-%m-%d")) as $d | .boxscore.players[]? | .team.abbreviation as $t | .statistics[]? | select(.name == "forwards" or .name == "defenses") | .name as $grp | (.keys | index("timeOnIce")) as $it | (.keys | index("shotsTotal")) as $is | (.keys | index("goals")) as $ig | (.keys | index("assists")) as $ia | (.keys | index("powerPlayTimeOnIce")) as $ip | .athletes[]? | select(.stats != null and (.stats|length) > 0) | {e:$e, d:$d, t:$t, id:.athlete.id, nm:.athlete.displayName, pos:(if $grp == "defenses" then "D" else "F" end), toi:(.stats[$it]|sec), pp:(.stats[$ip]|sec), sog:(.stats[$is]|tonumber), g:(.stats[$ig]|tonumber), a:(.stats[$ia]|tonumber)}' > S/box963.jsonl
```

Check: games by month 28 / 189 / 100; ESPN team codes LA, NJ, SJ, TB map to LAK, NJD, SJS, TBL.

## Stage A2: `a963.jsonl` (131 `cal` rows + 2,400 `leg` rows)

```
cat S/box963.jsonl R/CLA-921_scripts/j921.jsonl R/CLA-287_scripts/s2c_dec27.jsonl | jq -n -c 'def fold: ascii_downcase | gsub("[^a-z]"; ""); def tmap: {"LA":"LAK","NJ":"NJD","SJ":"SJS","TB":"TBL"} as $M | ($M[.] // .); def tk($t; $nm): ($nm | split(" ")) as $w | (($t|tmap) + "|" + (($w[0][0:1] + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]"; ""))); reduce inputs as $r ({B:{}, K:{}, N:{}, P:{}, L:[], C:{}}; if ($r|has("sog")) then (.B[$r.id] += [$r] | .K[tk($r.t; $r.nm)] = $r.id | .N[($r.nm|fold)] = $r.id | .P[$r.id] = {pos:$r.pos, nk:($r.nm|fold)}) elif ($r|has("tok")) then .L += [$r] elif ($r|has("slate_date")) then (if ($r.ixg60 != null and ($r.amb|not)) then .C[$r.player_key] = $r.ixg60 else . end) else . end) | . as $S | def st($id; $d): ([($S.B[$id] // [])[] | select(.d < $d)]) as $h | {n:($h|length), toi:($h|map(.toi)|add // 0), sog:($h|map(.sog)|add // 0), gl:($h|map(.g)|add // 0), pts:($h|map(.g + .a)|add // 0), pp:($h|map(.pp)|add // 0)}; (($S.C | to_entries[] | . as $c | $S.N[$c.key] as $id | select($id != null) | st($id; "2026-12-27") as $s | {kind:"cal", nk:$c.key, id:$id, pos:$S.P[$id].pos, ixg:$c.value} + $s), ($S.L[] | . as $l | $S.K[$l.tok] as $id | (if $id != null then st($id; $l.d) else null end) as $s | {kind:"leg", l:$l.l, d:$l.d, g:$l.g, side:$l.side, thr:$l.thr, y:$l.y, m:$l.m, a:$l.a, b:$l.b, w:$l.w, cp:$l.cp, tm:$l.tm, tok:$l.tok, posn:$l.pos, r:$l.r, pp1:$l.pp1, id:$id, pos:(if $id != null then $S.P[$id].pos else null end), ixg:(if $id != null then $S.C[$S.P[$id].nk] else null end)} + ($s // {n:null})))' > S/a963.jsonl
```

Leg fields: `pos` is the ESPN position (null when unjoined), `posn` is the position carried by `j921`,
`ixg` is the prior-season MoneyPuck value when the player is on the Dec 27 slate rows, `n`/`toi`/`sog`
are as-of sums over games dated before the leg date.

Check values: 2,376 of 2,400 legs joined, 2,287 with `n >= 8`, 769 with `ixg`; calibration 127 players
with `n >= 8`; `k_D` 0.06425, `k_F` 0.13517 (sum of `ixg` over sum of `sog/toi*3600` by position);
r 0.642 raw, 0.829 twin; flag agreement 38 / 2 / 4 / 83.

## Stage B1: `st963.jsonl` (9,831 rows: 9,488 standard + 343 placed `*PROT`)

```
cat R/CLA-956_scripts/e956.jsonl R/CLA-956_scripts/l956.jsonl R/CLA-956_scripts/p956.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, L:[]}; if ($r|has("s")) then (if $r.s == "B" then .G[$r.id] += [{d:$r.d, v:[$r.pts,$r.reb,$r.ast]}] else . end) else .L += [$r] end) | .G as $G | .L[] | . as $l | select($l.id != null and $l.k != null and $l.sd < "2026-12-27") | ([($G[$l.id] // [])[] | select(.d < $l.sd)] | sort_by(.d) | reverse) as $h | ($h | map(.v[$l.k]) | map(if $l.side == "no" then (. < $l.thr) else (. >= $l.thr) end)) as $hit | {sd:$l.sd, g:$l.g, id:$l.id, k:$l.k, side:$l.side, thr:$l.thr, ask:$l.ask, ml:$l.ml, wl:$l.wl, tm:$l.tm, tw:$l.tw, mt:$l.mt, y:$l.y, ng:($h|length), streak:(($hit | index(false)) // ($hit|length)), l10:(if ($hit|length) >= 10 then ($hit[0:10] | map(if . then 1 else 0 end) | add) else null end), l5:(if ($hit|length) >= 5 then ($hit[0:5] | map(if . then 1 else 0 end) | add) else null end)}' > S/st963.jsonl
```

Rows with `mt` non-null are placed `*PROT` floors. Check: median `ng` 17; 38.1% of rows have `streak >= 6`.

## Shared defs

Cell summary for NHL rows (date field `d`, mid `m`, ask `a`); the NBA version uses `sd`, `ml`, `ask`:

```
def cl($R): ($R|length) as $n | if $n == 0 then {n:0} else {n:$n, dates:($R|map(.d)|unique|length), miss:($n - ($R|map(.y)|add)), exp_miss:(($R|map(1 - .m)|add)*10|round/10), hit:(($R|map(.y)|add)/$n*1000|round/10), mid:(($R|map(.m)|add)/$n*1000|round/10), ask:(($R|map(.a)|add)/$n*1000|round/10), res:(($R|map(.y - .m)|add)/$n*1000|round/10), se:((($R|group_by(.d)|map(map(.y - .m)|add)|map(. * .)|add|sqrt))/$n*1000|round/10)} end;
```

Exact Poisson-binomial lower tail (probability of `$k` or fewer misses given miss probabilities `$ps`):

```
def pbt($ps; $k): (reduce $ps[] as $p ([1]; . as $d | [range(0; ([($d|length) + 1, $k + 1]|min)) as $j | (($d[$j] // 0) * (1 - $p)) + (if $j > 0 then ($d[$j - 1] // 0) * $p else 0 end)])) | add;
```

Walk-forward (rows need `d`, `y`, `m`, `o` = log-odds of `m`, `f`; first four dates are burn-in; ridge 0.5 on `b`):

```
def sg: 1/(1 + ((0 - .)|exp)); def lo: (. / (1 - .)) | log;
def fit1($R): reduce range(0;25) as $i (0; . as $p | ($R|map((.o + $p | sg) as $q | [(.y - $q), ($q*(1 - $q))])) as $T | $p + (($T|map(.[0])|add) / (($T|map(.[1])|add) + 0.000001)));
def fit2($R): reduce range(0;25) as $i ([0,0]; . as $p | ($R|map((.o + $p[0] + $p[1]*.f | sg) as $q | ($q*(1 - $q)) as $v | [(.y - $q), ((.y - $q)*.f), $v, ($v*.f), ($v*.f*.f)])) as $T | ($T|map(.[0])|add) as $g0 | (($T|map(.[1])|add) - 0.5*$p[1]) as $g1 | (($T|map(.[2])|add) + 0.000001) as $a | ($T|map(.[3])|add) as $b | (($T|map(.[4])|add) + 0.5) as $c | ($a*$c - $b*$b) as $det | [$p[0] + ($c*$g0 - $b*$g1)/$det, $p[1] + ($a*$g1 - $b*$g0)/$det]);
def wf($R): ($R|map(.d)|unique) as $D | [range(4; $D|length) as $i | ($R|map(select(.d < $D[$i]))) as $tr | ($R|map(select(.d == $D[$i]))) as $te | fit1($tr) as $a | fit2($tr) as $p | {d:$D[$i], n:($te|length), sM:($te|map((.y - .m)*(.y - .m))|add), sA:($te|map((.y - (.o + $a|sg)) as $e | $e*$e)|add), sF:($te|map((.y - (.o + $p[0] + $p[1]*.f|sg)) as $e | $e*$e)|add), b:$p[1]}] | . as $W | ($W|map(.n)|add) as $N | (($W|map(.sF - .sA)|add)/$N) as $dl | {N:$N, G:($W|length), brier_mid:(($W|map(.sM)|add)/$N), dFA_e4:($dl*10000), se_e4:((($W|map(((.sF - .sA) - $dl*.n) as $x | $x*$x)|add|sqrt)/$N)*10000), pos_folds:($W|map(select(.sF > .sA))|length), b_path:($W|map(.b))};
```

`dFA_e4` is Brier(F) minus Brier(A) times 10,000; `se_e4` is its date-clustered standard error;
`pos_folds` counts test dates on which F was worse. A8 and B5 add `dFM_e4` (F against the raw mid).

## Result files and their selectors

| File | Input and selector | Check values |
|---|---|---|
| `res_A4_nhl_twin_cells.json` | `a963` legs with `side == "no" and a >= 0.9 and w < 5 and n >= 8 and toi > 0`; `tw = k_pos*sog/toi*3600`; `f = tw < 0.591`; blocks by `d` | 653 legs; NO 2+ low 170 (9 misses, 13.5 expected), high 300 (24, 27.3); Dec 7-26 low 113 (4, 9.0) |
| `res_A5_nhl_twin_wf.jsonl` | `a963` NO legs, `w < 5`, `n >= 8`, `0.02 < m < 0.98`; `fl` flag, `fc = clip(0.591 - tw, -1, 1)`; bands `no2_90`, `no23_90`, `no2_85_90`, `no_all` | `no2_90` flag N 317, -0.2 (0.7); `no23_90` flag N 443, -0.7 (0.5) |
| `res_A6_nhl_position_cells.json` | `a963` NO legs, `w < 5`, `posn != null`; NO 2+ at `a >= 0.9` by `posn`, block and ask band | D 138 (6 misses, 10.7 expected), F 346 (28, 31.2); D at 90-92c 50 (1, 4.9) |
| `res_A7_nhl_position_tails.json` | same universe; `pbt` at mid and at ask, date and game clustered SE, sum of `-log(a)` | D P 0.0822 at mid, 0.1625 at ask; D Dec 7-26 97 legs, P 0.0153 / 0.032; miss per ln-multiplier D 0.61, F 0.96 |
| `res_A8_nhl_position_wf.jsonl` | `f = (posn == "D")`, same four bands | `no2_90` N 327, -0.6 (1.0); coefficient path -0.19 to +0.40 |
| `res_B3_nba_streak_wf.jsonl` | `st963` rows with `mt == null and wl <= 0.05 and ng >= 6 and 0.02 < ml < 0.98`; flags `streak >= 6`, `>= 10`, `== 0`; bands `yes90`, `no90`, `mid40_70`, `all` | `yes90` N 569, +2.3 (1.7); `all` N 7,836, +0.2 (0.7) |
| `res_B4_nba_claim_vs_mid.json` | `st963` rows with `mt == null and wl <= 0.05 and l10 != null`; `pc = (l10 + 1)/12` | 8,926 legs; Brier mid 0.1343, claim 0.1465, difference 122 (12) e-4 |
| `res_B5_nba_l10_le8_wf.jsonl` | same rows with `0.9 <= ml < 0.98`; `f = (l10 <= 8)` | both sides N 1,941, +0.2 (1.2); flagged test legs 298, -2.7 (1.5) |

Cells not saved to a file (printed during the run and quoted in the report): NBA streak-length buckets
(four bands by seven streak cells, rows `mt == null and wl <= 0.05 and ng >= 6`), placed `*PROT` cells
(rows `mt != null and ng >= 6`, 343 legs), the Dec 27 outcome-free counts (38 eligible: 9 D, 22 F,
7 unmatched; 10 twin low, 12 MoneyPuck low) and the Dabble position cells (`dab921` rows before Dec 27).

Post ids decode to creation time with `((id|tonumber)/4194304 + 1288834974657)/1000` (epoch seconds).

## Traps met in this run

- `if x then 1 else 0 end` written without `then 1` fails with "unexpected else"; test a long program
  with `| length` before saving its output.
- `grep ... | head; grep ...` chains are refused; run each grep as its own call.
- The ESPN NHL folder covers about half the schedule and includes sealed games; filter on the
  competition date before reading any box row.
- The MoneyPuck cache folder and the CLA-197 extracts are empty; the prior-season ixG value survives
  only in `CLA-287_scripts/s2c_dec27.jsonl`.
- `research/data_arch/reports/nba_shot_science_and_trends.md` is rewritten daily and carries last-10
  aggregates through sealed dates; do not use it as a research input.
