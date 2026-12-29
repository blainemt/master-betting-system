# CLA-619 scripts: NHL penalty / power-play value × live state, sharp steam and lineup news

All numbers in the report came from the inline jq programs below, run on Dec 28, 2026 at 5:27–5:40 AM PT. python3 needs approval in this runner, so `cla619_pp_live_gate.py` is **unexecuted**. No SQLite database, parquet file or `-wal`/`-shm` file was opened. Every game used was played before Dec 27, 2026: `esp619.jsonl` holds 3 Dec 27 games, and every pass filters them with `utc < "2026-12-27T08:00Z"`. `live619.jsonl` covers Dec 9–13 only.

Run order (absolute paths; `R=/workspace/master-betting/research/claude_architect/reports`, written out in full in each command because shell variables in redirects are refused here):

1. **E1** build `esp619.jsonl` from `data/raw/grading/espn_nhl_4*.json`
2. **E2** `grep '"l":"nhl"' CLA-075_scripts/kq_join.jsonl > CLA-619_scripts/kq_nhl.jsonl`
3. **E3** build `live619.jsonl` (state join)
4. **E4** build `n619.jsonl` (absence table)
5. Passes R1, L1, A3, S1, S1b, S1c, S2, N1, N2, T1

## E1: ESPN extract
```
cat /workspace/master-betting/data/raw/grading/espn_nhl_4*.json | jq -c 'def el(p): ((p.clock.displayValue|split(":")|(.[0]|tonumber)*60 + (.[1]|tonumber))) + ((p.period.number-1)*1200); (.header.competitions[0]) as $c | ($c.competitors|map({key:.homeAway, value:{id, ab:.team.abbreviation, sc:(.score|tonumber)}})|from_entries) as $T | (.pickcenter[0] // {}) as $pc | {eid:(.header.id), utc:$c.date, st:$c.status.type.name, h:$T.home.ab, a:$T.away.ab, hid:$T.home.id, aid:$T.away.id, hg:$T.home.sc, ag:$T.away.sc, ou:$pc.overUnder, too:($pc.total.over.open // null), toc:($pc.total.over.close // null), tuo:($pc.total.under.open // null), tuc:($pc.total.under.close // null), mlo:($pc.moneyline.home.open.odds // null), mlc:($pc.moneyline.home.close.odds // null), mlao:($pc.moneyline.away.open.odds // null), mlac:($pc.moneyline.away.close.odds // null), pen:[.plays[]? | select(.type.penaltyMinutes != null) | {per:.period.number, t:el(.), m:(.type.penaltyMinutes|tonumber), ty:.type.penaltyType, tm:.team.id, wc:.wallclock, str:.strength.abbreviation, tx:.type.text}], gl:[.plays[]? | select(.type.text == "Goal") | {per:.period.number, t:el(.), tm:.team.id, str:.strength.abbreviation, wc:.wallclock}]}' > .../CLA-619_scripts/esp619.jsonl
```
Check values: 320 games, all final, 2,274 penalty plays (Minor 1,933, Major 186, Double Minor 19, Bench 68, Misconduct 56, Game 12), 2,068 goals, 406 labelled power-play, wall clock on every penalty.

## Shared jq helpers (pasted into passes)
```
def dur(p): if (p.ty == "Minor" or p.ty == "Bench") then 120 elif p.ty == "Double Minor" then 240 elif p.ty == "Major" then 300 else 0 end;
def ivs($G): [$G.pen[] | {t, tm, d: dur(.)} | select(.d > 0)] | group_by(.t) | map(.[0].t as $t | (map(select(.tm == $G.hid)) | map(.d) | sort) as $H | (map(select(.tm == $G.aid)) | map(.d) | sort) as $A | ([($H|length), ($A|length)] | min) as $c | ($H[$c:] | map({tm: $G.hid, d: ., s0: $t})) + ($A[$c:] | map({tm: $G.aid, d: ., s0: $t}))) | add // [];
def am($s): ($s|tonumber) as $x | if 0 > $x then (0-$x)/((0-$x)+100) else 100/($x+100) end;
def pge($n; $l): (1 - (reduce range(0; $n) as $j ({s:0, p:((0 - $l)|exp)}; {s: (.s + .p), p: (.p * $l / ($j + 1))}) | .s));
def solve($n; $m): reduce range(0; 40) as $i ([0.5, 12]; ((.[0] + .[1]) / 2) as $c | if pge($n; $c) < $m then [$c, .[1]] else [.[0], $c] end) | ((.[0] + .[1]) / 2);
def lam($o; $u): ($o.line[1:]|tonumber) as $L | (am($o.odds)) as $po | (am($u.odds)) as $pu | solve(($L + 0.5)|floor; $po/($po+$pu));
def cor($p): ($p|length) as $n | ($p|map(.[0])|add/$n) as $mx | ($p|map(.[1])|add/$n) as $my | ($p|map((.[0]-$mx)*(.[1]-$my))|add) as $sxy | ($p|map((.[0]-$mx)*(.[0]-$mx))|add) as $sxx | ($p|map((.[1]-$my)*(.[1]-$my))|add) as $syy | ($sxy/(($sxx*$syy)|sqrt)) as $r | {n:$n, r:($r*1000|round/1000), z:(($r*(($n-2)|sqrt)/((1-$r*$r)|sqrt))*100|round/100), slope:(($sxy/$sxx)*1000|round/1000)};
```
`ivs` cancels coincidental penalties pairwise at the same clock second (the shorter durations of the team with more penalties survive, which is an approximation). Misconducts, game misconducts and fighting majors paired by the other team carry no power play. In R1, A3 and later passes `ivs` also filters `.per <= 3`.

## E3: live state join (leak-free)
```
cat .../CLA-619_scripts/esp619.jsonl .../CLA-619_scripts/kq_nhl.jsonl | jq -n -c '<dur> <ivs> reduce inputs as $r ({G:{}, K:[]}; if ($r|has("pen")) then .G[$r.eid] = ($r + {iv: ivs($r)}) elif ($r.m == "TOTAL" and $r.per <= 3) then .K += [$r] else . end) | .G as $GG | .K[] | . as $k | $GG[$k.e] as $G | select($G != null) | (3600 - $k.sr) as $s | ([$G.iv[] | . as $i | select($i.s0 <= $s and $s < ($i.s0 + $i.d)) | select(($i.d != 120) or ([$G.gl[] | select(.tm != $i.tm and .str == "power-play" and .t > $i.s0 and .t <= $s)] | length == 0))]) as $act | ($act | map(select(.tm == $G.hid)) ) as $aH | ($act | map(select(.tm == $G.aid))) as $aA | (if ($aH|length) > ($aA|length) then "a" elif ($aA|length) > ($aH|length) then "h" else "ev" end) as $side | ([$G.gl[] | select(.t <= $s)] | length) as $eg | ([$G.pen[] | select(dur(.) > 0) | ((.wc | fromdateiso8601) as $w | select($w <= $k.t) | $k.t - $w)] | min) as $pa | ([$G.gl[] | ((.wc | fromdateiso8601) as $w | select($w <= $k.t) | $k.t - $w)] | min) as $ga | {e: $k.e, t: $k.t, k: $k.k, ya: $k.ya, yb: $k.yb, na: $k.na, nb: $k.nb, yes: $k.yes, per: $k.per, sr: $k.sr, s: $s, tot: ($k.hs + $k.as), eg: $eg, ft: ($G.hg + $G.ag), side: $side, nact: ($act|length), ppl: (if $side == "ev" then 0 else ([$act[] | select(.tm == (if $side == "h" then $G.aid else $G.hid end)) | .s0 + .d - $s] | max) end), pen_age: $pa, gl_age: $ga, mm: $k.mm, lag: $k.lag}' > .../CLA-619_scripts/live619.jsonl
```
In this pass `ivs` does not filter by period, and only regulation-period quote rows are kept. Check values: 1,559 rows, 15 games, 155 snapshots; side ev 1,365 / a 120 / h 74; tape total = ESPN goal count on 1,550 rows; settlement matches `ft > k` on all rows.

## E4: absence table
```
cat CLA-434_scripts/rg434.jsonl CLA-340_scripts/elig340.jsonl | jq -n -c 'reduce inputs as $r ({P:{}, TG:{}, E:{}}; if ($r.kind == "P") then .P[($r.gid|tostring) + "_" + ($r.p|tostring)] = 1 | .TG[$r.T][($r.gid|tostring)] = $r.d elif ($r|has("pp1")) then .E[($r.gid|tostring) + "_" + $r.T] += [$r] else . end) | . as $S | $S.TG | to_entries[] | .key as $T | (.value | to_entries | sort_by(.value, .key) | map(.key)) as $gl | range(1; $gl|length) as $i | $gl[$i] as $g | $gl[$i-1] as $g0 | ($S.E[$g0 + "_" + $T] // []) as $prev | ([$prev[] | select(.pp1 >= 0.20 and ($S.P[$g + "_" + (.p|tostring)] == null))]) as $abs | ($S.E[$g + "_" + $T] // [])[] | . + {VA: ($abs|map(.a)|add // 0), nabs: ($abs|length), absn: ($abs|map(.nm))}' > CLA-619_scripts/n619.jsonl
```
(Run with absolute paths.) 14,215 rows; 42 team-games with an absent PP regular.

## R1: PP and even-strength goal rates
```
jq -s -c '<dur> <ivs with .per <= 3> def ppsec($G): [ivs($G)[] | . as $i | ([$G.gl[] | select(.tm != $i.tm and .str == "power-play" and .t > $i.s0 and .t <= ($i.s0 + $i.d)) | .t] | min) as $end | (if ($i.d == 120 and $end != null) then $end else ([$i.s0 + $i.d, 3600] | min) end) - $i.s0] | add // 0; [.[] | select(.utc < "2026-12-27T08:00Z") | . as $G | {pre: (.utc < "2026-12-09"), pps: ppsec($G), npp: (ivs($G)|length), gpp: ([.gl[] | select(.per <= 3 and .str == "power-play")] | length), gsh: ([.gl[] | select(.per <= 3 and .str == "short-handed")] | length), gev: ([.gl[] | select(.per <= 3 and .str != "power-play" and .str != "short-handed")] | length)}] | group_by(.pre) | map({pre: .[0].pre, games: length, pp_per_game: (map(.npp)|add/length), pp_sec_per_game: (map(.pps)|add/length), conv: ((map(.gpp)|add)/(map(.npp)|add)), r_pp_per60: (((map(.gpp + .gsh)|add)/(map(.pps)|add))*3600), r_ev_per60: (((map(.gev)|add)/(map(3600 - .pps)|add))*3600)})' esp619.jsonl
```
This pass uses realized PP-goal termination, which is fine for estimating rates and is never used as a live feature. Pre-Dec 9: 267 games, 5.58 PP per game, 603 s, conv 0.2257, 8.16 vs 5.82 per 60.

## L1: live PP-state residual and Poisson adjustment → `res_L1_live_pp_state.json`
```
jq -s -c '<pge> def solve($n; $m): reduce range(0; 40) as $i ([0.0001, 12]; ...same...); 0.00074 as $dr | [.[] | select(.mm == false and .tot == .eg) | ((.ya + .yb) / 2) as $m | (.k + 0.5 - .tot) as $n | select($n > 0 and $m > 0.02 and 0.98 > $m) | solve($n; $m) as $lam | (if .side == "ev" then 0 else $dr * .ppl end) as $dl | . + {m: $m, n: $n, lam: $lam, p1: pge($n; $lam + $dl), y: (if .yes then 1 else 0 end)}] | . as $R | def cell(f): ($R | map(select(f))) as $c | ($c|length) as $N | if $N == 0 then {N:0} else {N: $N, snaps: ($c|map(.e + (.t|tostring))|unique|length), games: ($c|map(.e)|unique|length), hit: ($c|map(.y)|add/$N), mid: ($c|map(.m)|add/$N), p1: ($c|map(.p1)|add/$N), res: ($c|map(.y - .m)|add/$N), b_mid: ($c|map((.y - .m)*(.y - .m))|add/$N), b_p1: ($c|map((.y - .p1)*(.y - .p1))|add/$N), gres: ($c | group_by(.e) | map(map(.y - .m)|add) | (map(.*.)|add|sqrt)/$N)} end; {all: cell(true), ev: cell(.side == "ev"), pp: cell(.side != "ev"), pp_tailNO: cell(.side != "ev" and 0.15 >= .m), ev_tailNO: cell(.side == "ev" and 0.15 >= .m), pp_near: cell(.side != "ev" and .m > 0.15 and 0.85 > .m), ev_near: cell(.side == "ev" and .m > 0.15 and 0.85 > .m), pp_fresh60: cell(.side != "ev" and 60 >= .pen_age), pp_old: cell(.side != "ev" and .pen_age > 60), dl_mean: ($R | map(select(.side != "ev")) | map(.p1 - .m) | [min, max, (add/length)])}' live619.jsonl
```
In `pge` used here, `$n <= 0` returns 1. `gres` is the game-clustered SE of the mean residual.

## A3: within-game persistence → `res_A3_within_game.json`
Per game (`utc < Dec 27 08:00Z`): `p1` = intervals with `s0 < 1200`, `p12` with `s0 < 2400`, `p23` with `s0 ≥ 1200`, `p3` with `s0 ≥ 2400`; goals by period; `carry` = intervals with `s0 < 2400 < s0 + d`. All counts are demeaned within `utc[0:7]` month groups, then `cor` pairs. Full body as run:
```
jq -s -c '<dur> <ivs .per<=3> <cor> [.[] | select(.utc < "2026-12-27T08:00Z") | . as $G | ivs($G) as $I | {mo: .utc[0:7], p1: ($I|map(select(1200 > .s0))|length), p12: ($I|map(select(2400 > .s0))|length), p23: ($I|map(select(.s0 >= 1200))|length), p3: ($I|map(select(.s0 >= 2400))|length), g1: ([.gl[]|select(.per == 1)]|length), g12: ([.gl[]|select(2 >= .per)]|length), g23: ([.gl[]|select(.per == 2 or .per == 3)]|length), g3: ([.gl[]|select(.per == 3)]|length), ppg12: ([.gl[]|select(2 >= .per and .str == "power-play")]|length), ppg3: ([.gl[]|select(.per == 3 and .str == "power-play")]|length), carry: ([$I[] | select(2400 > .s0 and (.s0 + .d) > 2400)] | length)}] | (group_by(.mo) | map((map(.p1)|add/length) as $a | (map(.p23)|add/length) as $b | (map(.p3)|add/length) as $c | (map(.g23)|add/length) as $d | (map(.g3)|add/length) as $e | (map(.p12)|add/length) as $f | map(. + {p1d: (.p1 - $a), p23d: (.p23 - $b), p3d: (.p3 - $c), g23d: (.g23 - $d), g3d: (.g3 - $e), p12d: (.p12 - $f)})) | add) as $R | {games: ($R|length), p1_vs_p23_pens: cor($R|map([.p1d, .p23d])), p12_vs_p3_pens: cor($R|map([.p12d, .p3d])), p1pens_vs_g23: cor($R|map([.p1d, .g23d])), p12pens_vs_g3: cor($R|map([.p12d, .g3d])), ppg12_vs_g3: cor($R|map([.ppg12, .g3d])), g12_vs_g3: cor($R|map([.g12, .g3d])), carry_into_p3: {...}, means: {...}}' esp619.jsonl
```

## S1: steam vs PP expectation → `res_S1_steam.json`
```
cat CLA-339_scripts/gm339.jsonl CLA-619_scripts/esp619.jsonl | jq -n -c '<am> <pge> <solve [0.5,12]> <lam> <cor> reduce inputs as $r ({X:{}, E:[]}; if ($r|has("xo_h")) then (if $r.eid != null then .X[$r.eid] = $r else . end) elif ($r|has("pen")) then .E += [$r] else . end) | .X as $X | [.E[] | select(.utc < "2026-12-27T08:00Z" and .too != null and .tuo != null and .toc != null and .tuc != null) | . as $g | $X[.eid] as $x | select($x != null) | lam(.too; .tuo) as $lo | lam(.toc; .tuc) as $lc | {eid, d: .utc[0:10], lo: $lo, lc: $lc, mv: ($lc - $lo), ft: (.hg + .ag), xo: ($x.xo_h + $x.xo_a), ppo: ($x.ppo_h + $x.ppo_a), Lc: (.toc.line[1:]|tonumber), ppg: ([.gl[] | select(.str == "power-play")] | length)}] | . as $R | {n, mean_lo, mean_mv, sd_mv, big_mv, xo_vs_lo: cor(xo, lo), xo_vs_mv, mv_vs_res_open: cor(mv, ft - lo), mv_vs_res_close: cor(mv, ft - lc), xo_vs_res_close, xo_vs_ppo, ppg_vs_res_close, ...}'
```
(The object at the end is abbreviated here; every key is a `cor($R|map([a, b]))` of the named pair.)

## S1b / S1c: tail by move, and chronological halves
Per game: `lo`, `lc`, `mv`, `y9 = final ≥ 9`, `y10 = final ≥ 10`; cells by `mv > 0.1`, `-0.1 ≤ mv ≤ 0.1`, `mv < -0.1`, and by `utc ≥ 2026-12-01`. Observed rate vs `mean(pge(9; lc))` and `mean(pge(9; lo))`; Brier of `pge(9; lc)` vs `pge(9; lo)`. Output: `res_S1b_tail_by_move.json`, `res_S1c_tail_halves.json`.

## S2: steam vs realized whistle → `res_S2_steam_vs_whistle.json`
Adds the devigged home moneyline move `mlmv = pc − po` (from `mlo/mlao`, `mlc/mlac`), realized PP-creating penalties `npen`, realized chances `ppo`, PP goals, and the home-minus-away realized vs expected chance differential.

## N1: inheritance cells → `res_N1_vacated_pp.json`
`cell(f)` over `n619.jsonl` rows: mean `a`, `ppp`, `ppp − a` with SE clustered by team-game, same for `pts − r`, 1+ point hit and `1 − exp(−r)`. Cells: `nabs == 0` / `> 0` × `pp1 ≥ 0.10` / `< 0.10`, plus `VA ≥ 0.25`.

## N2: real Kalshi legs in vacated team-games (printed, not saved)
```
cat CLA-619_scripts/n619.jsonl CLA-340_scripts/legs340.jsonl | jq -n -c 'reduce inputs as $r ({N:{}, L:[]}; if ($r|has("VA")) then .N[($r.gid|tostring) + "_" + ($r.p|tostring)] = $r elif ($r|has("sd")) then .L += [$r] else . end) | .N as $N | [.L[] | . as $l | $N[($l.gid|tostring) + "_" + ($l.p|tostring)] as $n | select($n != null and .sd == "no") | {g: .gid, d, w, m: ((.ask + .bid)/2), ask, vac: ($n.nabs > 0)}] | . as $R | def cl($c): ($c|length) as $k | {n: $k, games: ($c|map(.g)|unique|length), res: (($c|map(.w - .m)|add)/$k*1000|round/10), se: (($c|group_by(.g)|map(map(.w - .m)|add)|map(.*.)|add|sqrt)/$k*1000|round/10), b_mid: (($c|map((.w - .m)*(.w - .m))|add)/$k*10000|round/10000)}; {vac_all: cl($R|map(select(.vac))), vac_85: cl($R|map(select(.vac and .ask >= 0.85))), none_85: cl($R|map(select((.vac|not) and .ask >= 0.85))), vac_dates: ..., vac_85_wo_top_game: ($R|map(select(.vac and .ask >= 0.85)) | group_by(.g) | sort_by(map(.w - .m)|add) | .[1:] | add | cl(.))}'
```
Output: vac_85 n 63, 11 games, −5.4 ± 5.7; none_85 n 1,156, +0.6 ± 1.1; without the worst game −1.2 ± 4.0.

## T1: tape vs ESPN staleness
`jq -s -c '[.[] | select(.tot != .eg)]' live619.jsonl` gives 9 rows, all one snapshot of event 401892894. There the tape showed 3 goals, ESPN 4 (goal 94 s before the quote), and the Kalshi 1.5–3.5 rungs were at YES bid 99c / ask 100c.

## Traps hit
- `cd` into this folder made the harness move the working directory. Use absolute paths everywhere.
- ESPN NHL penalty plays are typed by infraction (`Hooking`, `Roughing`…). Select on `type.penaltyMinutes != null`, not on the text.
- ESPN NHL clock is **elapsed** time in the period. It is not time remaining.
- Kalshi `kq_join` uses ESPN event ids; `gm339` carries `eid` for 317 games. NHL gids and ESPN ids differ.
- Only 15 of the 28 in-game Kalshi NHL games have an ESPN play file. `data/raw/grading/espn_nhl_*` has no Dec 12–13 games. CLA-618 joined all 28 through the Kalshi event code to `CLA-154_scripts/pen.jsonl`; reuse its `CLA-618_scripts/live_rows.jsonl` for any re-run. `data/raw/nhl_pbp` and `data/raw/nhl_espn` are archived to Drive, and the CLA-068 `phys/pbp` folder is gone.
