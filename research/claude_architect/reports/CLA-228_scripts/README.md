# CLA-228 reproduction notes: rebound-chance conversion % prototype (catalog item NBA-01)

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, parquet or network source was opened.

**What ran and what did not.** `python3 -c "print(1)"` was refused at the start of the session, so every number in the report came from inline single-line `jq` programs (no apostrophes, no comment lines). The programs are recorded below as run. `reb_chance_conversion.py` and `test_reb_chance_conversion.py` are a port of those programs and **have never been executed**. Run `python3 -m unittest test_reb_chance_conversion -v` in this folder before using the module; the tests compare it with the jq outputs under `tests/`.

`R=research/claude_architect/reports`, `OUT=$R/CLA-228_scripts` (the real commands used the absolute path on the right of `>`).

## Files

| File | Rows | Content |
|---|---:|---|
| `hist228.jsonl` | 7,605 | One row per player-game with on-floor seconds, 344 games, Oct 20 to Dec 25 2026: `g, d` (slate date), `id, n, t, opp, pos, s` (started), `min, reb, dr, orb` (box), `sec, dc, oc` (on-floor seconds, defensive and offensive rebound chances) |
| `ladder_weights.json` | 1 | Final-fold weights of the CLA-138 base ladder (`floor`, `ceil`; 8 weights each; fit through Dec 25) |
| `wf228.jsonl` | 33,291 | Walk-forward replay of the prototype: one row per test player-game and rung 2 to 16 that falls in a region. `b` fold, `k`, `ev` (even rung), `rg`, `y`, `p` (reference ladder with that fold's weights), `pb` (binomial ladder), `hot`, `cvp`, and `o` (the matching CLA-138 row, even rungs only) |
| `wf228_calibration.jsonl` | 32 | Table rows for report section 6 (`ALL`, `BK_REF`, `BK_BCL`) |
| `wf228_flags.jsonl` | 52 | Table rows for report sections 6.3 and 7.1 (`FOLD90`, `ALL90`, `THIN`, `THINALL`, `HOT`, `HOTFOLD`) |
| `fwd_dec26_raw.jsonl` | 2,141 | Graded Dec 26 rebound legs, one row per ticket-leg, from `leg_grades` rows of `data/real_kalshi_combos.jsonl` |
| `fwd_dec26.jsonl` | 118 | Unique Dec 26 legs with features built from games before Dec 26: `ask` (median over tickets), `y`, `act`, `pbs` (binomial ladder, leg side), `prs` (reference ladder, leg side), `hot` |
| `dabble_reb_legs.jsonl` | 59 | Graded Dabble NBA rebound legs (`CLA-088_scripts/legs_u.jsonl`) with walk-forward reference probability where a region exists |
| `shadow_nba01_2026-12-27.jsonl` | 424 | The shadow feed for the Dec 27 slate, schema `cla228.nba01.v1` |
| `kalshi_tokens_seen.json` | 1 | 294 distinct Kalshi NBA player tokens (jersey number removed) seen in the combo ledger |
| `reb_chance_conversion.py` | | Python port. Not executed |
| `test_reb_chance_conversion.py` | | 22 unit tests. Not executed |
| `tests/fixture_summary_game.json` | | Synthetic two-period game in ESPN summary layout |
| `tests/expected_onfloor_fixture.jsonl` | 12 | jq on-floor counter output for that game (also derived by hand, report section 5) |
| `tests/fixture_hist.jsonl` | 51 | Real history rows for three players (Towns, A. Thompson, S. Adams) |
| `tests/fixture_slate.json` | 1 | Normalised slate input for four players (the three plus one with no history) |
| `tests/expected_features.jsonl` | 6 | Full-precision features, rung probabilities and one miss-cause split per player for slates Dec 16 and Dec 27 |
| `tests/expected_shadow_rows.jsonl` | 4 | The four players' rows copied from the real feed |
| `tests/expected_leg_views.jsonl` | 7 | Leg views for seven made-up legs on those rows |

## Shared definitions

`D1` (features and ladders), used by every program below:

```
def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def sig: 1 / (1 + ((0 - .) | exp)); def mean: add / length; def dot($w; $x): reduce range(0; ($w | length)) as $j (0; . + $w[$j] * $x[$j]); def med: sort | if length % 2 == 1 then .[(length - 1) / 2] else (.[length / 2 - 1] + .[length / 2]) / 2 end; def btail($n; $p; $k): (reduce range(0; $k) as $j ({t: pow(1 - $p; $n), s: 0}; .s += .t | .t = .t * ($n - $j) / ($j + 1) * $p / (1 - $p)) | 1 - .s); def feats($h; $pm): ($h | map(select(.min > 0))) as $hp | ($hp[-20:]) as $a | ($h[-20:]) as $c | ($h[-5:]) as $b | ($a | map(.reb)) as $wr | ($a | map(.min) | mean) as $pmin | ($hp[-3:] | map(.min) | mean) as $l3 | ($a | map(if .s then 1 else 0 end) | mean) as $sr | ($c | map(.dc + .oc) | add) as $ch20 | ($c | map(.dr + .orb) | add) as $rb20 | ($c | map(.sec) | add) as $sec20 | ($b | map(.dc + .oc) | add) as $ch5 | ($b | map(.dr + .orb) | add) as $rb5 | ($b | map(.sec) | add) as $sec5 | (($rb20 + 60 * $pm.conv) / ($ch20 + 60)) as $c20s | (($rb5 + 30 * $c20s) / ($ch5 + 30)) as $c5s | {n_games: ($hp | length), last: $h[-1].d, wr: $wr, mu0: ($wr | mean), md: ($wr | med), pmin: $pmin, l3: $l3, sr: $sr, c20s: $c20s, c5s: $c5s, ch36_20: ($ch20 / $sec20 * 2160), ch36_5: ($ch5 / $sec5 * 2160), conv_vs_pos: (($c20s / $pm.conv) | log), conv_hot: (($c5s / $c20s) | log), oreb_share: (($c | map(.orb) | add) / ($rb20 + 0.001)), N: (($pmin * $pm.ch36 / 36) | round)}; def ladder($f; $pos; $k; $w): (($k - 0.5 - $f.mu0) / (($f.mu0 + 1) | sqrt)) as $z | ($f.wr | map(select(. >= $k)) | length) as $fr | ($f.wr | length) as $nw | [1, $z, ($z * $z), ((($f.mu0 + 1) | log) - 1.8), ((($fr + 0.5) / ($nw - $fr + 0.5)) | log | clip(0 - 4; 4)), ((($f.l3 + 1) / ($f.pmin + 1)) | log), (if $pos == "C" then 1 else 0 end), $f.sr] as $x | dot($w; $x) | sig; def region($f; $k): if $k <= $f.md then "floor" elif ($k >= $f.mu0 + 2 and $k <= $f.mu0 + 9) then "ceil" else null end;
```

`D2` (names and keys):

```
def dia0: ascii_downcase | gsub("č|ć"; "c") | gsub("š"; "s") | gsub("ž"; "z") | gsub("ö|ó|ō"; "o") | gsub("ü|ū|ú"; "u") | gsub("é|è|ē"; "e") | gsub("á|ā"; "a") | gsub("í|ī"; "i") | gsub("ñ|ņ"; "n") | gsub("ģ"; "g") | gsub("ķ"; "k") | gsub("đ"; "d"); def toks: dia0 | gsub("[^a-z ]"; "") | gsub(" (jr|sr|ii|iii|iv)$"; "") | split(" ") | map(select(length > 0)); def pka: toks | (.[0][0:1] + .[-1]) | ascii_upcase; def pkb: toks | (.[0][0:1] + (.[1:] | join(""))) | ascii_upcase; def dnorm: dia0 | gsub("-"; " ") | gsub("[^a-z ]"; "") | gsub("\\b(jr|sr|ii|iii|iv)\\b"; "") | split(" ") | map(select(length > 0)) | join(" "); def kt: {"WSH": "WAS", "UTAH": "UTA", "NO": "NOP", "NY": "NYK", "GS": "GSW", "SA": "SAS"}[.] // .;
```

`D3` (rounding and dates):

```
def r4: (. * 10000 | round) / 10000; def r2: (. * 100 | round) / 100; def ts: (.[0:16] + ":00Z" | fromdateiso8601); def sdate: ((ts - 36000) | todate | .[0:10]); def dnum: (. + "T00:00:00Z" | fromdateiso8601) / 86400;
```

`PMEAN(rows)` below stands for the position-mean reducer, written out in full in each real command:

```
group_by(.pos) | reduce .[] as $a ({}; .[$a[0].pos] = {conv: (($a | map(.dr + .orb) | add) / ($a | map(.dc + .oc) | add)), ch36: (($a | map(.dc + .oc) | add) / ($a | map(.sec) | add) * 2160)})
```

## S1. History table (`hist228.jsonl`)

On-floor counts come from `CLA-138_scripts/onfloor.jsonl` (program P1 in that folder's README, re-run here on the synthetic fixture; see T1). Joined to the box table:

```
cat $R/CLA-138_scripts/onfloor.jsonl $R/CLA-067_scripts/pg.jsonl | jq -s -c '(map(select(has("players"))) | reduce .[] as $g ({}; .[$g.id] = $g)) as $G | map(select(has("sec")))[] | . as $o | $G[$o.g] as $g | select($g != null and $o.sec > 0) | ($g.players | map(select(.id == $o.id)) | .[0]) as $b | select($b != null) | ($g.teams | map(.a)) as $ts | {g: $o.g, d: $g.date, id: $o.id, n: $o.n, t: $o.t, opp: ($ts | map(select(. != $o.t)) | .[0]), pos: $b.pos, s: $b.s, min: $b.min, reb: $b.reb, dr: $b.dreb, orb: $b.oreb, sec: $o.sec, dc: $o.dc, oc: $o.oc}' > OUT/hist228.jsonl
```

Checks: 7,605 rows, 344 games, 49 dates, last date 2026-12-25, `reb == dr + orb` on every row, 64.99 chances per 36 minutes.

## S2. Walk-forward replay (`wf228.jsonl`)

```
cat OUT/hist228.jsonl $R/CLA-138_scripts/oof138.jsonl | jq -s -c 'D1 (map(select(has("sec")))) as $H | (map(select(has("wrow"))) | reduce .[] as $w ({}; .[$w.rg + "|" + ($w.fold | tostring)] = $w.w0)) as $W | (map(select(has("p0")))) as $O | ($O | reduce .[] as $r ({}; .[$r.g + "|" + $r.id + "|" + ($r.k | tostring)] = $r)) as $OK | ($O | group_by(.g + "|" + .id) | map(.[0] | {g, id, sd, b, pos, reb})) as $T | ($H | reduce .[] as $r ({}; .[$r.g] = $r.d)) as $GD | ($H | group_by(.id) | reduce .[] as $a ({}; .[$a[0].id] = ($a | sort_by(.d)))) as $PS | ($T | map($GD[.g]) | unique) as $DS | (reduce $DS[] as $d ({}; .[$d] = ($H | map(select(.d < $d)) | PMEAN))) as $PM | $T[] | . as $t | $GD[$t.g] as $d | (($PS[$t.id] // []) | map(select(.d < $d))) as $h | select(($h | map(select(.min > 0)) | length) >= 8) | ($h[-1].pos) as $pos | $PM[$d][$pos] as $pm | feats($h; $pm) as $f | range(2; 17) as $k | region($f; $k) as $rg | select($rg != null) | $OK[$t.g + "|" + $t.id + "|" + ($k | tostring)] as $o | {g: $t.g, id: $t.id, sd: $t.sd, b: $t.b, pos: $pos, k: $k, ev: ($k % 2 == 0), rg: $rg, y: (if $t.reb >= $k then 1 else 0 end), p: ladder($f; $pos; $k; $W[$rg + "|" + ($t.b | tostring)]), pb: (btail($f.N; $f.c20s; $k) | clip(0.002; 0.998)), hot: $f.conv_hot, cvp: $f.conv_vs_pos, mu0: $f.mu0, pmin: $f.pmin, c20s: $f.c20s, o: (if $o == null then null else {rg: $o.rg, p0: $o.p0, mu0: $o.mu0, pmin: $o.pmin, c20s: $o.c20s} end)}' > OUT/wf228.jsonl
```

Fold `b` weights were fit by CLA-138 on blocks below `b` (block 0 Nov 4-10 train only, 1 Nov 11-17, 2 Dec 1-7, 3 Dec 8-15, 4 Dec 16-25), so every `p` is out of fold. Parity check (33,291 rows; 17,546 even-rung rows, all with a CLA-138 partner; region mismatches 0; largest `|p - p0|` 0; feature mismatches 0):

```
jq -s -c '{n: length, tg: (map(.g + .id) | unique | length), even: (map(select(.ev)) | length), odd: (map(select(.ev | not)) | length), even_with_o: (map(select(.ev and .o != null)) | length), rgmis: (map(select(.o != null and .o.rg != .rg)) | length), maxdp: (map(select(.o != null and .o.rg == .rg) | (.p - .o.p0) | fabs) | max), mu_mis: (map(select(.o != null and ((.mu0 - .o.mu0) | fabs) > 0.000001)) | length), pmin_mis: (map(select(.o != null and ((.pmin - .o.pmin) | fabs) > 0.000001)) | length), c20_mis: (map(select(.o != null and ((.c20s - .o.c20s) | fabs) > 0.000001)) | length)}' OUT/wf228.jsonl
```

The first version of `feats` took every window from rows with on-floor seconds. It disagreed with CLA-138 on 139 rows (35 player-games, 10 low-minute players, largest gap 0.115) because the CLA-082 panel counts a "game played" only when box minutes are above zero. Splitting the windows (box windows on `min > 0`, chance windows on every row) removed every difference.

## S3. Scoring (`wf228_calibration.jsonl`, `wf228_flags.jsonl`)

Side variables: `ps` = `p` for floors and `1 - p` for ceilings; `pbs` likewise from `pb`; `ys` likewise from `y`. `cs(f)` = mean and slate-date-clustered standard error.

```
jq -s -c 'def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, (if $C < 2 then null else ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) end)]; def r4: if . == null then null else (. * 10000 | round) / 10000 end; def bk: if . >= 0.96 then "c 0.96+" elif . >= 0.93 then "b 0.93-0.96" elif . >= 0.90 then "a 0.90-0.93" elif . >= 0.80 then "9 0.80-0.90" else "8 under 0.80" end; map(. + {ps: (if .rg == "floor" then .p else 1 - .p end), pbs: (if .rg == "floor" then .pb else 1 - .pb end), ys: (if .rg == "floor" then .y else 1 - .y end)}) | (group_by([.rg, .ev]) | map({t: "ALL", rg: .[0].rg, even: .[0].ev, n: length, nd: (map(.sd) | unique | length), hit: (map(.ys) | add / length | r4), mp: (map(.ps) | add / length | r4), brier: (map((.ps - .ys) * (.ps - .ys)) | add / length | r4), brier_bcl: (map((.pbs - .ys) * (.pbs - .ys)) | add / length | r4), brier_const: ((map(.ys) | add / length) as $m | ($m * (1 - $m)) | r4)})[]), (group_by([.rg, .ev, (.ps | bk)]) | map({t: "BK_REF", rg: .[0].rg, even: .[0].ev, bk: (.[0].ps | bk), n: length, mp: (map(.ps) | add / length | r4), hit: (map(.ys) | add / length | r4), d: (cs(.ys - .ps) | map(r4)), brier: (map((.ps - .ys) * (.ps - .ys)) | add / length | r4)})[]), (group_by([.rg, .ev, (.pbs | bk)]) | map({t: "BK_BCL", rg: .[0].rg, even: .[0].ev, bk: (.[0].pbs | bk), n: length, mp: (map(.pbs) | add / length | r4), hit: (map(.ys) | add / length | r4), d: (cs(.ys - .pbs) | map(r4))})[]) | select(.t != "BK_REF" or .bk != "8 under 0.80") | select(.t != "BK_BCL" or (.bk | test("^[abc]")))' OUT/wf228.jsonl > OUT/wf228_calibration.jsonl
```

```
jq -s -c 'def cs(f): (as above); def r4: (as above); def st: {n: length, mp: (map(.ps) | add / length | r4), hit: (map(.ys) | add / length | r4), d: (cs(.ys - .ps) | map(r4)), brier: (map((.ps - .ys) * (.ps - .ys)) | add / length | r4)}; map(. + {ps: ..., pbs: ..., ys: ...}) | map(select(.ps >= 0.90)) | (group_by([.rg, .ev, .b]) | map({t: "FOLD90", rg: .[0].rg, even: .[0].ev, b: .[0].b} + st)[]), (group_by([.rg, .ev]) | map({t: "ALL90", rg: .[0].rg, even: .[0].ev} + st)[]), (group_by([.rg, .ev, (.pbs < 0.90)]) | map({t: "THIN", rg: .[0].rg, even: .[0].ev, thin: (.[0].pbs < 0.90)} + st)[]), (group_by([.rg, (.pbs < 0.90)]) | map({t: "THINALL", rg: .[0].rg, thin: (.[0].pbs < 0.90)} + st)[]), (map(select(.rg == "floor")) | group_by([.ev, (.hot >= 0.061)]) | map({t: "HOT", even: .[0].ev, hot: (.[0].hot >= 0.061)} + st)[]), (map(select(.rg == "floor")) | group_by([.ev, .b, (.hot >= 0.061)]) | map({t: "HOTFOLD", even: .[0].ev, b: .[0].b, hot: (.[0].hot >= 0.061)} + st)[])' OUT/wf228.jsonl > OUT/wf228_flags.jsonl
```

Real-leg baseline (CLA-138 legs, flags recomputed; `pb` and `f2` are that file's binomial ladder and hot-conversion fields):

```
jq -s -c 'def cs(f): (as above, clustered on .dt); def st: {n: length, nd: (map(.dt) | unique | length), ask: ..., hit: ..., d: (cs(.hit - .ask) | map(r4)), brier_ask: ...}; map(select(.m == true and .ask >= 0.90 and (.src == "prot" or (.bid != null and .ask - .bid < 0.05)))) | map(. + {pbs: (if .side == "yes" then .pb else 1 - .pb end)}) | (group_by([.src, (.pbs < 0.90)]) | map({t: "THIN", ...} + st)[]), (map(select(.side == "yes")) | group_by([.src, (.f2 >= 0.061)]) | map({t: "HOT", ...} + st)[]), (group_by([.src, .side]) | map({t: "ALL", ...} + st)[])' $R/CLA-138_scripts/legs138x.jsonl
```

## S4. Dec 26 forward day (`fwd_dec26_raw.jsonl`, `fwd_dec26.jsonl`)

```
grep -h "leg_grades" data/real_kalshi_combos.jsonl | grep "26DEC26" | jq -c 'select(.row_type == "leg_grades") | .graded_at as $g | (.ticker // .ref_id) as $tk | (.legs // [])[] | select((.market_ticker // "") | test("^KXNBAREB(PROT)?-26DEC26")) | select(.outcome == "hit" or .outcome == "miss") | {tkr: .market_ticker, side: (.side | ascii_downcase), ask: .side_ask, pcal: .p_cal, mp: .model_p, y: (if .outcome == "hit" then 1 else 0 end), act: (.expiration_value | tonumber? // null), tk: $tk, gr: $g}' > OUT/fwd_dec26_raw.jsonl
```

```
cat OUT/hist228.jsonl OUT/fwd_dec26_raw.jsonl OUT/ladder_weights.json | jq -s -c 'D1 D2 (map(select(has("sec")))) as $H | (map(select(has("fit_through"))) | .[0]) as $W | (map(select(has("tkr"))) | group_by(.tkr + "|" + .side) | map({tkr: .[0].tkr, side: .[0].side, ask: (map(.ask | select(. != null)) | if length == 0 then null else med end), pcal: (map(.pcal | select(. != null)) | if length == 0 then null else med end), y: .[0].y, ys: (map(.y) | unique | length), act: .[0].act, n_tk: (map(.tk) | unique | length)})) as $L | "2026-12-26" as $d | ($H | map(select(.d < $d))) as $HB | ($HB | group_by(.id) | map(sort_by(.d))) as $PL | ($HB | PMEAN) as $PM | ($PL | reduce .[] as $h ({}; reduce ([(($h[-1].t | kt) + ($h[-1].n | pka)), (($h[-1].t | kt) + ($h[-1].n | pkb))] | unique | .[]) as $key (.; .[$key] += [$h]))) as $LK | $L[] | . as $l | ($l.tkr | capture("^(?<ser>[A-Z0-9]+)-(?<gm>[0-9A-Z]+)-(?<tm>[A-Z]{3})(?<pl>[A-Z]+)(?<j>[0-9]*)-(?<k>[0-9]+)$")) as $c | ($c.k | tonumber) as $k | ($LK[$c.tm + $c.pl] // $LK[$c.tm + ($c.pl | sub("(PG|SG|SF|PF)$"; ""))] // []) as $cand | {tkr: $l.tkr, prot: ($c.ser | test("PROT")), side: $l.side, k: $k, ask: $l.ask, pcal: $l.pcal, y: $l.y, ys: $l.ys, act: $l.act, n_tk: $l.n_tk} as $base | if ($cand | length) != 1 then $base + {m: false, why: "no_unique_player", nc: ($cand | length)} else $cand[0] as $h | ($h | map(select(.min > 0)) | length) as $hn | if $hn < 8 then $base + {m: false, why: "history_lt_8", nm: $h[-1].n} else ($h[-1].pos) as $pos | feats($h; $PM[$pos]) as $f | region($f; $k) as $rg | (btail($f.N; $f.c20s; $k) | clip(0.002; 0.998)) as $pb | (if $rg == null then null else ladder($f; $pos; $k; $W[$rg]) end) as $p | $base + {m: true, id: $h[-1].id, nm: $h[-1].n, pos: $pos, hn: $hn, last: $f.last, mu0: $f.mu0, rg: $rg, pbs: (if $l.side == "yes" then $pb else 1 - $pb end), prs: (if $p == null then null elif $l.side == "yes" then $p else 1 - $p end), hot: $f.conv_hot, cvp: $f.conv_vs_pos, c20s: $f.c20s} end end' > OUT/fwd_dec26.jsonl
```

The final-fold weights were fit through Dec 25, so they predate every Dec 26 game. Scoring filter: `m and ask != null`; flags at `ask >= 0.90` (`thin = pbs < 0.90`; `hot = side == "yes" and hot >= 0.061`).

## S5. Dabble legs (`dabble_reb_legs.jsonl`)

Same `D1`; inputs `hist228.jsonl`, `CLA-088_scripts/legs_u.jsonl` (`lg == "nba"`, `stat == "rebounds"`, `hit != null`), `CLA-138_scripts/oof138.jsonl` (weight rows). Name key `ascii_downcase | gsub("[^a-z]"; "")`. Rung `k = floor(line + 0.5)`; side `more` uses `p`, `less` uses `1 - p`. Weights by leg date so that none saw the leg: before Nov 11 none, Nov 11-17 fold 1, Nov 18 to Dec 7 fold 2, Dec 8-15 fold 3, Dec 16 on fold 4.

## S6. Shadow feed (`shadow_nba01_2026-12-27.jsonl`)

```
cat OUT/hist228.jsonl OUT/ladder_weights.json data/predictions/nba_2026-12-27.json data/raw/nba_v2/scoreboard/2026-12-2[0-7].json | jq -s -c 'D1 D2 D3 "2026-12-27" as $slate | now as $now | ($slate[2:4] + ({"01": "JAN", "02": "FEB", "03": "MAR", "04": "APR", "05": "MAY", "06": "JUN", "10": "OCT", "11": "NOV", "12": "DEC"}[$slate[5:7]]) + $slate[8:10]) as $dc | (map(select(has("sec")))) as $H | (map(select(has("fit_through"))) | .[0]) as $W | (map(select(has("injuries_asof"))) | .[0]) as $PR | ([.[] | select(has("events")) | .events[] | {id, tip: .date, sd: (.date | sdate), teams: [.competitions[0].competitors[] | {a: .team.abbreviation, ha: .homeAway}]}] | unique_by(.id)) as $EV | ($H | reduce .[] as $r ({}; .[$r.g] = 1)) as $GD | ($H | map(select(.d < $slate))) as $HB | ($HB | group_by(.id) | reduce .[] as $a ({}; .[$a[0].id] = ($a | sort_by(.d)))) as $PS | ($HB | PMEAN) as $PM | ($EV | map(select(.sd < $slate and $GD[.id] == null)) | reduce .[] as $e ({}; reduce $e.teams[] as $t (.; .[$t.a] += [$e.sd]))) as $MISS | ($EV | map(select(.sd == $slate)) | reduce .[] as $e ({}; .[$e.id] = $e)) as $SL | $PR.players | to_entries[] | .key as $pkey | .value as $v | $SL[$v.event_id] as $e | select($e != null) | select(($v.game_tip_utc | ts) > $now) | ($e.teams | map(select(.a == $v.team)) | .[0]) as $me | ($e.teams | map(select(.a != $v.team)) | .[0]) as $op | ($e.teams | map(select(.ha == "away")) | .[0].a | kt) as $ak | ($e.teams | map(select(.ha == "home")) | .[0].a | kt) as $hk | ($PS[$v.athlete_id] // []) as $h | ($h | map(select(.min > 0)) | length) as $hn | ($MISS[$v.team] // []) as $miss | (if ($h | length) == 0 then "NO_HISTORY" elif $hn < 8 then "HISTORY_LT_8" elif ($miss | length) > 0 then "STALE_HISTORY" else "OK" end) as $status | ($h[-1].pos // null) as $pos | (if $hn >= 8 then feats($h; $PM[$pos]) else null end) as $f | ($v.markets.player_rebounds.pmf // null) as $pmf | ($v.projected_minutes_adjusted // $v.projected_minutes) as $pmn | (if $f == null then [] else [range(2; 17) as $k | region($f; $k) as $rg | (btail($f.N; $f.c20s; $k) | clip(0.002; 0.998)) as $pb | (if $rg == null then null else ladder($f; $pos; $k; $W[$rg]) end) as $p | {k: $k, kalshi_rung: ($k % 2 == 0), region: $rg, p_ref_yes: (if $p == null then null else ($p | r4) end), p_ref_no: (if $p == null then null else (1 - $p | r4) end), bcl_yes: ($pb | r4), bcl_no: (1 - $pb | r4), prod_p_yes: (if $pmf == null then null else (1 - ($pmf[0:$k] | add) | r4) end)}] end) as $rungs | {schema_version: "cla228.nba01.v1", feature_set: "nba01_rebound_chance_conversion", mode: "shadow", generated_at_utc: ($now | todate), sport: "NBA", slate_date: $slate, espn_event_id: $v.event_id, tip_utc: $v.game_tip_utc, kalshi_game_code: ($dc + $ak + $hk), kalshi_teams: ($ak + $hk), team: $v.team, team_kalshi: ($v.team | kt), opponent: ($op.a // null), home_away: ($me.ha // null), athlete_id: $v.athlete_id, player_name: $v.display, player_norm: ($v.display | dnorm), pred_key: $pkey, kalshi_player_tokens: ([(($v.team | kt) + ($v.display | pka)), (($v.team | kt) + ($v.display | pkb))] | unique), position: $pos, injury_status: $v.injury_status, prod_projected_minutes: $pmn, status: $status, ladder_fit_through: $W.fit_through, history: {n_games: $hn, n_onfloor_games: ($h | length), last_game_date: ($h[-1].d // null), days_since_last_game: (if ($h | length) == 0 then null else (($slate | dnum) - ($h[-1].d | dnum)) end), team_games_not_on_disk: ($miss | length), team_missing_dates: $miss}, features: (if $f == null then null else {reb_conv_20: ($f.c20s | r4), reb_conv_5: ($f.c5s | r4), reb_ch36_20: ($f.ch36_20 | r2), reb_ch36_5: ($f.ch36_5 | r2), conv_vs_pos: ($f.conv_vs_pos | r4), conv_hot: ($f.conv_hot | r4), oreb_share: ($f.oreb_share | r4), exp_chances: $f.N, pmin_20: ($f.pmin | r2), min_l3: ($f.l3 | r2), start_share_20: ($f.sr | r4), reb_mean_20: ($f.mu0 | r2), reb_median_20: $f.md, pos_conv: ($PM[$pos].conv | r4), pos_ch36: ($PM[$pos].ch36 | r2)} end), rungs: $rungs, ref_floor_k90: ([$rungs[] | select(.region == "floor" and .p_ref_yes >= 0.90) | .k] | max), ref_floor_k95: ([$rungs[] | select(.region == "floor" and .p_ref_yes >= 0.95) | .k] | max), ref_ceiling_k90: ([$rungs[] | select(.region == "ceil" and .p_ref_no >= 0.90) | .k] | min), ref_ceiling_k95: ([$rungs[] | select(.region == "ceil" and .p_ref_no >= 0.95) | .k] | min), flags: [(if $f != null and $f.conv_hot >= 0.061 then "REB_CONV_HOT" else empty end), (if ($miss | length) > 0 then "REB_HISTORY_STALE" else empty end), (if $f != null and $pmn != null and ($pmn - $f.pmin) <= (0 - 5) then "REB_MINUTES_BELOW_WINDOW" else empty end)], applies_to: ["nba_rebounds_yes_floor", "nba_rebounds_no_ceiling", "dabble_rebounds_over", "dabble_rebounds_under"], promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0, notes: "shadow only; on-floor twin of tracking rebound chances; bcl is not a calibrated probability"}' > OUT/shadow_nba01_2026-12-27.jsonl
```

To run another slate, change the `$slate` constant, the predictions file and the scoreboard glob (the slate date plus the seven days before it). The month table in this program has no July to September entries; the Python port has all twelve.

## Tests (golden values)

- **T1 on-floor counter.** `cat OUT/tests/fixture_summary_game.json | jq -c '<P1 of CLA-138_scripts/README.md, unchanged>' > OUT/tests/expected_onfloor_fixture.jsonl`.
- **T2 features.** `cat OUT/hist228.jsonl OUT/ladder_weights.json | jq -s -c 'D1 ... ("2026-12-16", "2026-12-27") as $slate | ... ("3136195", "4684740", "2991235") as $id | ...'` emits `{id, slate, pos, n_games, pos_mean, feats, rungs, miss_cause}`; `miss_cause` uses the player's first game on or after the slate date (`se = pmin * 60`, `re = ch36_20 / 2160`, `ce = c20s`).
- **T3 shadow rows.** `jq -c 'select(.athlete_id == "3136195" or .athlete_id == "4684740" or .athlete_id == "2991235" or .athlete_id == "4683860")' OUT/shadow_nba01_2026-12-27.jsonl`. `fixture_slate.json` holds the same four players' inputs, the as-of position means and the team missing-date lists.
- **T4 leg views.** A jq pass over the feed that applies the `leg_view` rule (report section 4.3) to seven made-up legs.
- **Token rule.** `kalshi_tokens_seen.json` against every history player's latest team: 284 of 294 real tokens match one of the two spellings; the other ten end in a position code (`PG`, `SG`, `SF`, `PF`).

## Traps met

- Box windows and chance windows are different sets of games (see S2). Keep both rules or the ladder stops matching the panel it was fit on.
- `data/raw/nba_v2/summary` has no games for Dec 22, 23 or 26 and is missing one of five Dec 25 games, so every Dec 27 row is `STALE_HISTORY`.
- Kalshi spells multi-word surnames two ways and sometimes appends a position code instead of a jersey number; match on either spelling, then retry with the code stripped.
- Most Dabble rebound lines sit between the window median and mean + 2, where the reference ladder has no region (29 of 44 legs).
- A program that mixed a redirect, a `grep` pipeline and a third command in one `&&` chain was refused as "multiple operations"; `cat ... | jq ... > file && jq -s ... file` is accepted. A `jq` program whose object held long descriptive strings with parentheses and commas was refused until the strings were removed.
- `leg_grades` rows carry no placement time, so Dec 26 legs could not be checked against tip-off.
