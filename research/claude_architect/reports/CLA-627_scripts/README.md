# CLA-627 scripts

Report: `../cla-627_live_and_sharp_market_integration_possession_length_and_tran.md`. Research only.

- Every number came from inline one-line `jq` (Python was refused in this runner). `cla627_pace_live_gate.py` was **not executed**.
- No SQLite database, parquet file or `-wal`/`-shm` file was opened. No game on or after 2026-12-27 was read.
- `R` below means `/workspace/master-betting/research/claude_architect/reports`. Type the path out, because shell variables are refused in the runner.

## Build steps

B1 `g627_ncaab.jsonl` (1,373 rows): CLA-069 as-of features (both teams with 5+ prior games) joined to CLA-113 DraftKings open/close/final.
```
cat R/CLA-113_scripts/games_ncaab.jsonl R/CLA-069_scripts/game_feats_2027.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, F:[]}; if ($r|has("tc")) then .G[$r.g] = $r else (if ($r.h.f != null and $r.a.f != null and $r.h.f.g >= 5 and $r.a.f.g >= 5) then .F += [$r] else . end) end) | .G as $G | .F[] | . as $f | $G[$f.id] as $g | select($g != null and $g.to != null and $g.tc != null and $g.ft != null) | {g: $f.id, d: $g.d, dayn: $f.dayn, to: $g.to, tc: $g.tc, ft: $g.ft, so: $g.so, sc: $g.sc, ot: $f.ot, apl_x: (($f.h.f.apl_o + $f.a.f.apl_d + $f.a.f.apl_o + $f.h.f.apl_d)/4), tr_x: (($f.h.f.tr_o + $f.a.f.tr_d + $f.a.f.tr_o + $f.h.f.tr_d)/4), apl_act: (if ($f.h.act.ln > 0 and $f.a.act.ln > 0) then (($f.h.act.ls + $f.a.act.ls)/($f.h.act.ln + $f.a.act.ln)) else null end), tr_act: (if ($f.h.act.n > 0) then (($f.h.act.tr + $f.a.act.tr)/($f.h.act.n + $f.a.act.n)) else null end), n_act: (($f.h.act.n + $f.a.act.n)/2)}' > R/CLA-627_scripts/g627_ncaab.jsonl
```

B2 `g627_nba.jsonl` (264 rows): CLA-163 `nba_gf163.jsonl` joined to CLA-113 `games_nba.jsonl`.
```
cat R/CLA-113_scripts/games_nba.jsonl R/CLA-163_scripts/nba_gf163.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, F:[]}; if ($r|has("tc")) then .G[$r.g] = $r else .F += [$r] end) | .G as $G | .F[] | . as $f | $G[$f.id] as $g | select($g != null and $g.to != null and $g.tc != null and $g.ft != null) | {g: $f.id, d: $f.sd, to: $g.to, tc: $g.tc, ft: $g.ft, ot: $f.m.ot, apl_x: $f.f.apl_g, tr_x: $f.f.tr_g, apl_gap: $f.f.apl_gap, apl_act: $f.act.apl, tr_act: $f.act.tr, n_act: $f.act.n}' > R/CLA-627_scripts/g627_nba.jsonl
```

B3 `st627_nba.jsonl`: live NBA states with box possessions.
```
cat /workspace/master-betting/research/live_game/capture/2026-12-09.jsonl … 2026-12-14.jsonl | jq -c -R 'fromjson? | select(.league == "nba" and .status == "in" and .box != null and .poss_est_total != null) | {e: .event_id, t: (.fetched_at[0:19] + "Z" | fromdateiso8601), per: .period, sr: .sec_remaining, tot: .total, ps: .poss_est_total, fga: ((.box.home.fga // 0) + (.box.away.fga // 0)), fta: ((.box.home.fta // 0) + (.box.away.fta // 0)), orb: ((.box.home.oreb // 0) + (.box.away.oreb // 0)), tov: ((.box.home.tov // 0) + (.box.away.tov // 0)), mg: .margin_home, age: .last_play_age_s, mm: .score_mismatch_sb_vs_pbp}' > R/CLA-627_scripts/st627_nba.jsonl
```
NCAAB live states in these files carry no box, so there is no NCAAB live-pace file.

B4 `live627_tot.jsonl`: exact join of CLA-075 live Kalshi NBA TOTAL rungs to the state at `t − lag` (the CLA-612 join).
```
cat R/CLA-627_scripts/st627_nba.jsonl R/CLA-075_scripts/kq_join.jsonl | jq -c -n 'reduce inputs as $r ({S:{}, K:[]}; if ($r|has("ps")) then .S[$r.e + "_" + ($r.t|tostring)] = $r elif ($r.l == "nba" and $r.m == "TOTAL") then .K += [$r] else . end) | .S as $S | .K[] | . as $k | $S[$k.e + "_" + (($k.t - $k.lag)|tostring)] as $s | select($s != null) | {e, t, tk, k, ya, yb, na, nb, per, sr, tot: ($k.hs + $k.as), yes, ps: $s.ps, fga: $s.fga, fta: $s.fta, orb: $s.orb, tov: $s.tov, stot: $s.tot, age: $s.age, lag: $k.lag}' > R/CLA-627_scripts/live627_tot.jsonl
```

B5 `live627_feat.jsonl` (4,901 rows):
```
jq -c 'select(.per >= 2 and .per <= 4 and .sr > 300 and .sr < 2280 and .ps > 20 and (.ya - .yb) <= 0.05) | (2880 - .sr) as $el | ((.ya + .yb)/2) as $m | . + {el: $el, m: $m, y: (if .yes then 1 else 0 end), p48: (.ps/2*2880/$el), ppp: (.tot/.ps), s48: (.tot*2880/$el), d: (.tk | capture("-(?<d>26DEC[0-9]+)").d)} | . + {r: (.y - .m)}' R/CLA-627_scripts/live627_tot.jsonl > R/CLA-627_scripts/live627_feat.jsonl
```

B6 `half627_ncaab.jsonl` (2,751 rows; about 2 minutes in the background). Possessions = FGA + 0.44·FTA − OREB + TOV per half, both teams. NCAAB free throws are all typed `MadeFreeThrow`; FGA = `shootingPlay` and not a free throw. Period 1 = H1, period 2 = H2 (regulation), later periods = overtime.
```
cat /workspace/master-betting/data/cbb/summaries/*.json | jq -c 'select((.plays|length) > 50) | {id: .header.id, P: (reduce .plays[] as $p ({h1:{fga:0,fta:0,orb:0,tov:0}, h2:{fga:0,fta:0,orb:0,tov:0}, s1: 0, s2: 0, mx: 0}; ($p.period.number // 0) as $q | ($p.type.text // "") as $tt | (if $q == 1 then "h1" elif $q == 2 then "h2" else null end) as $h | .mx = ([.mx, $q]|max) | (if $q == 1 then .s1 = (($p.homeScore // 0) + ($p.awayScore // 0)) elif $q == 2 then .s2 = (($p.homeScore // 0) + ($p.awayScore // 0)) else . end) | if $h == null then . else (if ($p.shootingPlay == true and $tt != "MadeFreeThrow") then .[$h].fga += 1 else . end) | (if $tt == "MadeFreeThrow" then .[$h].fta += 1 else . end) | (if $tt == "Offensive Rebound" then .[$h].orb += 1 else . end) | (if ($tt | test("Turnover")) then .[$h].tov += 1 else . end) end))} | {id, h1p: (.P.h1.fga + 0.44*.P.h1.fta - .P.h1.orb + .P.h1.tov), h2p: (.P.h2.fga + 0.44*.P.h2.fta - .P.h2.orb + .P.h2.tov), s1: .P.s1, s2r: (.P.s2 - .P.s1), np: .P.mx}' > R/CLA-627_scripts/half627_ncaab.jsonl
```

B7 `half627_nba.jsonl` (344 rows): the same with periods 1–2 = H1 and 3–4 = H2, free throws matched by `test("Free Throw")`, and turnovers by `test("Turnover|Traveling")`. The text is identical to B6 except for those three tests and `select((.plays|length) > 100)`, reading `cat /workspace/master-betting/data/raw/nba_v2/summary/4019*.json`.

B8 `ht627.jsonl` (1,637 rows):
```
cat R/CLA-627_scripts/half627_ncaab.jsonl R/CLA-627_scripts/half627_nba.jsonl R/CLA-627_scripts/g627_ncaab.jsonl R/CLA-627_scripts/g627_nba.jsonl | jq -c -n 'reduce inputs as $r ({H:{}, G:[]}; if ($r|has("h1p")) then .H[$r.id] = $r else .G += [$r] end) | .H as $H | .G[] | . as $g | $H[$g.g] as $h | select($h != null and $h.h1p > 20 and $h.h2p > 20) | {sp: (if ($g|has("dayn")) then "ncaab" else "nba" end), g: $g.g, d: $g.d, tc: $g.tc, to: $g.to, ft: $g.ft, ot: ($h.np > (if ($g|has("dayn")) then 2 else 4 end)), apl_x: $g.apl_x, s1: $h.s1, s2r: $h.s2r, h1p: $h.h1p, h2p: $h.h2p, chk: ($g.ft - $h.s1 - $h.s2r)}' > R/CLA-627_scripts/ht627.jsonl
```
Check: `chk == 0` in 1,297 of 1,297 regulation NCAAB games and 249 of 253 regulation NBA games.

B9 `legs627.jsonl` (8,750 rows): CLA-607 `j607b.jsonl` (steam, quote age, Outs) joined to CLA-163 `nba_legs163.jsonl` features on `sd|id|mk|side|threshold`, last width ≤ 5¢.
```
cat R/CLA-163_scripts/nba_legs163.jsonl R/CLA-607_scripts/j607b.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, L:[]}; if ($r|has("src")) then (if $r.f != null then .F[$r.sd + "|" + $r.id + "|" + $r.mk + "|" + $r.side + "|" + ($r.thr|tostring)] = $r.f else . end) else .L += [$r] end) | .F as $F | .L[] | . as $l | $F[$l.sd + "|" + $l.id + "|" + $l.mk + "|" + $l.side + "|" + ($l.k|tostring)] as $f | select($f != null and $l.wl <= 0.05 and $l.ml != null) | {tk, sd, g, id, t, mk, side, k, hit, ml, me, tl, nout, tm_pre_q, nopp, op_pre_q, vpts, apl_exp: $f.apl_exp, tr_exp: $f.tr_exp, apl_g: $f.apl_g, tr_g: $f.tr_g, ptr: $f.ptr, opp_trd: $f.opp_trd}' > R/CLA-627_scripts/legs627.jsonl
```

## Analysis passes

Shared helpers (paste in front of any pass that uses them):
- Game-level correlation: `def st(a): (a|length) as $n | (a|add/$n) as $m | {n:$n, m:$m, sd: ((a|map(.-$m|.*.)|add)/($n-1)|sqrt)}; def cor(p): … r, slope per SD, z = r·sqrt(n−2)/sqrt(1−r²)`.
- Game-clustered SE of a mean residual: `def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;` (NCAAB Kalshi legs group by `.gid`; `*PROT` legs group by `sd|sorted team pair`).

| Output | Input | What it computes (report section) |
|---|---|---|
| `res_p1_pregame_steam.json` | B1 + B2 | correlations of `apl_x`/`tr_x` with move, residuals, close, realised pace; all / before Dec 5 / Dec 5+ (§3.1) |
| `res_p2_tail_cells.json` | B1 + B2 | K15/K20/U15 hit rates by pace third × move bucket (§3.2) |
| `res_p3_live_ols.json` | B5 | standardise `p48`, `ppp`; two-regressor OLS of `r`, SE clustered by game `e`, by slice (§5.1) |
| `res_p4_leg_cells.json` | B9 | leg-weighted thirds of `apl_g`; cells by steam, quote age, news, YES 85¢+ × transition (§4.1–4.4) |
| `res_p5_leg_wf.json` | B9 | YES/NO 85¢+ and stale cells split Dec 3–13 / Dec 14–25 (§4.3, §4.5) |
| `res_p6_halftime_wf.json` | B8 | Gauss-Jordan OLS fits of M0/M1 on training dates, test RMSE, normal-tail Brier and calibration (§5.2) |
| `res_p7_ncaab_kalshi_tails.json` | CLA-113 + CLA-163 `ncaab_kal163` | 85¢+ NCAAB totals by pace third × move, one leg per game (§6) |
| `res_p8_slow85_wf.json` | B9 | SLOW85 with a game-level cut fixed on Dec 3–13 (§4.5) |
| `res_p9_prot_pace.json` | CLA-163 `nba_legs163` (`src == "prot"`, null hit/ask dropped) | `*PROT` YES by pace third (§4.6) |
| `res_p10_slow85_brier.json` | B9 | walk-forward Brier of a train-fitted constant offset (§4.5) |

P6 body (the longest, kept verbatim):
```
jq -s -c 'def gjr: length as $k | reduce range(0;$k) as $i (.; (.[$i][$i]) as $d | .[$i] = (.[$i]|map(./$d)) | .[$i] as $pr | . as $M | [range(0;$k)] | map(. as $r | if $r == $i then $pr else ($M[$r][$i]) as $f | [range(0; ($pr|length))] | map($M[$r][.] - $f*$pr[.]) end)); def fit(R): (R[0].x|length) as $k | ([range(0;$k)] | map(. as $i | ([range(0;$k)] | map(. as $j | R|map(.x[$i]*.x[$j])|add)) + [R|map(.x[$i]*.y)|add] + ([range(0;$k)]|map(if . == $i then 1 else 0 end))) | gjr) as $G | ($G|map(.[$k])) as $b | (R|map(. as $o | ($o.y - ([range(0;$k)]|map($b[.]*$o.x[.])|add)))) as $e | (($e|map(.*.)|add)/((R|length)-$k)) as $s2 | {b: $b, se: ([range(0;$k)]|map(($s2*$G[.][$k+1+.])|sqrt)), sd: ($s2|sqrt)}; def pred($F): [range(0;(.x|length))] as $I | . as $o | ($I|map($F.b[.]*$o.x[.])|add); def Phi: if . < 0 then 1 - ((0 - .)|Phi) else (1/(1+0.2316419*.)) as $t | 1 - (0.3989422804*((0 - .*.)/2|exp))*$t*(0.319381530 + $t*((0 - 0.356563782) + $t*(1.781477937 + $t*((0 - 1.821255978) + $t*1.330274429)))) end; … (see report §5.2 for the model list; cut dates NCAAB 2026-12-05, NBA 2026-12-01; u1/u2 fitted on training rows only)' R/CLA-627_scripts/ht627.jsonl
```
The full text of P1–P10 and of the live-possession validation is in `passes.md`, copied verbatim from the calls that ran. Every pass is a single `jq -s -c` program over the inputs listed above.

## Traps met

- `jq` object literals with `… as $x | …` inside a value fail to compile ("unexpected as"); bind before the object.
- `nba_legs163.jsonl` has 5 `*PROT` rows with null `hit` or `ask`; guard before subtracting.
- The live `poss_est_total` is the box formula, about 2.4% above the play-by-play reconstruction.
- The `hls`/`hln` fields in CLA-069 `pbp_game_2027.jsonl` are half-court possession seconds and counts, not first-half values. Per-half counts needed the new B6 pass.
