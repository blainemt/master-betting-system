# CLA-441 scripts: tempo suppression and pace control post-mortem

Written 2026-12-27, about 10:20–10:45 PM PT, by Claude Architect worker 2. Every program ran as inline single-line `jq`.
In this runner `python3 -c` needed approval, so no Python was executed. No SQLite database was opened. No results from
games on Dec 27, 2026 or later were read: every input is filtered to dates before 2026-12-27, and the placed-leg
file ends on Dec 26.

## Inputs (all read-only, produced by earlier briefs)

| File | Use |
|---|---|
| `../CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 placed Kalshi ticket-legs, 277 tickets, Dec 3–26 (ticker, side, class, ask `a`, result `y`, ticket, stake, contracts) |
| `../CLA-253_scripts/stage_b_nba.jsonl` | NBA team-game rows (`r == "tg"`): realised possessions `n`, scores, DraftKings close `ou`/`spr` (344 games, Oct 20–Dec 25) |
| `../CLA-253_scripts/legs253.jsonl` | 13,174 tracker NBA legs (placed or not) with ask, bid, result: the universe for the passed-winner side |
| `../CLA-252_scripts/stage_b_asof.jsonl` | 2,234 NCAAB Division I games with as-of tempo `exp_pace`, `steal_under_flag`, `features_ok`, close, final total, realised pace residual `pres` |
| `../CLA-120_scripts/gf26.jsonl` | 600 NHL games (to Dec 22) with realised shot-event counts |
| `../CLA-214_scripts/panel2.jsonl` | Kalshi game token to ESPN game id (used for NCAAB) |
| `../CLA-088_scripts/legs_u.jsonl` | graded Dabble legs with ESPN event ids |

## Outputs

| File | Rows | Content |
|---|---|---|
| `gmap.jsonl` | | Kalshi game token `k` to ESPN id `g` |
| `nba_games.jsonl` | 344 | NBA game table with Kalshi key, close, realised possessions |
| `nba_games_asof.jsonl` | 344 | adds strictly as-of team pace (shrunk 5 games to league), expected pace `px`, mismatch `mm` |
| `nhl_games_asof.jsonl` | 600 | NHL as-of shot-event rate `er`, realised `ev` |
| `cuts.jsonl` | | walk-forward thirds per date (cuts use games strictly before the date, 30+ games) for `nba`, `nba_mm`, `ncaab`, `nhl` |
| `legs441.jsonl` | 10,953 | placed ticket-legs with game pace fields (`pm` = matched) |
| `legs441a.jsonl` | 6,909 | matched legs with `fam`, as-of `th`, `mmt`, realised bucket `rs` |
| `legs441_nba.jsonl` | 3,848 | NBA rows of `legs441a` plus final margin `mg`, `blow` (abs margin 15+) |
| `tk441.jsonl` | 277 | tickets with every leg and the rule tags it carries |
| `u441_nba_tracker.jsonl` | 4,850 | tracker universe NBA legs (ask 85–97c, width under 5c or Protected) with `th`, `mmt` |
| `p1_cells_unique.json` | | unique placed legs by sport × family × as-of third and × realised bucket |
| `p2_ncaab_universe.json` | | NCAAB universe: total residual and synthetic rungs by as-of third and steal flag |
| `p3_ncaab_placed_totals.json` | | placed NCAAB total legs by flag, third, half; fast-game miss list |
| `p4_nba_shock_blowout.json` | | NBA player legs by realised pace bucket × blowout |
| `p5_ticket_counterfactuals.jsonl` | 10 | ticket counterfactual per rule |
| `p6_nba_mismatch_yes.json` | | stress tests of the mismatch YES rule |
| `p7_dabble_pace.json` | | Dabble legs by pace third |
| `p8_nba_tracker_universe.json` | | universe cells by side × third and × mismatch third |
| `p9_nba_yes_by_spread_universe.json` | | universe YES floors by closing spread band |
| `p10_spread_and_reuse.json` | | placed YES by spread band; NBA leg reuse among misses |
| `p11_walkforward_brier.json` | | walk-forward Brier of pace-cell offsets on the mid |
| `shadow_cla441_tempo_replay.jsonl` | 6,909 | shadow rows, schema `cla441_tempo_shadow_v1`, `action: LOG_ONLY` |

## Definitions

- `fam`: `PLAYER_YES` = `PROT_FLOOR_YES` or `STD_PROP_YES`; `PLAYER_NO` = `PROP_CEILING_NO`; `TOTAL_YES` = `TOTAL_FLOOR_YES`; `TOTAL_NO` = `TAIL_TOTAL_NO`; `SPREAD`; `ML`.
- NBA team as-of pace: `tp = (sum of realised game possessions in earlier slates + 5 × league mean) / (games + 5)`; `px = tp_home + tp_away − league`; `mm = abs(tp_home − tp_away)`. Requires 8+ earlier games per team. Same-slate games never update each other (state is updated at each date change).
- NCAAB: `exp_pace` and `steal_under_flag` exactly as CLA-252 stage B (parity with CLA-162).
- NHL: `er` = mean of the two teams' earlier average shot-event counts per game; 8+ earlier games per team.
- Thirds: `SLOW` if value ≤ the lower tercile of all earlier games, `FAST` if ≥ the upper tercile.
- Realised shock (hindsight only): NBA possessions − `px`, NCAAB `pres`, NHL `ev − er`; `R_SLOW` ≤ −4 (NHL −10), `R_FAST` ≥ +4 (NHL +10).
- Statistics: hit − ask in percentage points with game-clustered standard errors; unique legs are `unique_by(ticker + side)`.

## Stage programs (run in this order from the repo root)

Stage 1, NBA game table:
```
jq -s -c 'def kal: {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"}[.] // .; def mon: ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"][(.[5:7]|tonumber)-1]; map(select(.r=="tg" and .slate < "2026-12-27")) | group_by(.g) | map(select(length==2) | (map(select(.ha=="home"))[0]) as $h | (map(select(.ha=="away"))[0]) as $a | select($h != null and $a != null) | {g:$h.g, d:$h.slate, key:($h.slate[2:4] + ($h.slate|mon) + $h.slate[8:10] + ($a.t|kal) + ($h.t|kal)), h:$h.t, a:$a.t, ou:$h.ou, spr:$h.spr, tot:($h.sc + $a.sc), pos:(($h.n + $a.n)/2), apl_h:$h.L.apl, apl_a:$a.L.apl, np_h:$h.L.n, np_a:$a.L.n, pe:(if $h.L.apl and $a.L.apl then (2880/($h.L.apl + $a.L.apl)) else null end), rapl:(($h.ls + $a.ls)/($h.ln + $a.ln))}) | sort_by(.d) | .[]' research/claude_architect/reports/CLA-253_scripts/stage_b_nba.jsonl > research/claude_architect/reports/CLA-441_scripts/nba_games.jsonl
```
Trap: `L` in `stage_b_nba.jsonl` is a league-level prior (both teams carry identical `apl`, and `L.n` counts possessions, not games), so `pe` is not a team feature. Stage 2 builds the team feature.

Stage 2, NBA as-of team pace:
```
jq -s -c 'reduce .[] as $r ({st:{}, lg:{n:0,s:0}, out:[], cur:"", buf:[]}; if $r.d != .cur then (reduce .buf[] as $b (.; .st[$b.h] = {n:((.st[$b.h].n // 0)+1), s:((.st[$b.h].s // 0)+$b.pos)} | .st[$b.a] = {n:((.st[$b.a].n // 0)+1), s:((.st[$b.a].s // 0)+$b.pos)} | .lg = {n:(.lg.n+1), s:(.lg.s+$b.pos)})) | .buf = [] | .cur = $r.d else . end | (if .lg.n > 0 then .lg.s/.lg.n else 99.5 end) as $L | (.st[$r.h] // {n:0,s:0}) as $H | (.st[$r.a] // {n:0,s:0}) as $A | (($H.s + 5*$L)/($H.n + 5)) as $th | (($A.s + 5*$L)/($A.n + 5)) as $ta | .out += [$r + {lg:$L, gh:$H.n, ga:$A.n, tp_h:$th, tp_a:$ta, px:($th + $ta - $L), mm:(($th - $ta)|fabs)}] | .buf += [$r]) | .out[]' research/claude_architect/reports/CLA-441_scripts/nba_games.jsonl > research/claude_architect/reports/CLA-441_scripts/nba_games_asof.jsonl
```
Check: on 220 games with 8+ earlier games per team, `px` correlates 0.38 with realised possessions and 0.74 with the closing total.

Stage 3, NHL as-of event rate:
```
jq -s -c 'def k: {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"}[.] // .; map(select(.h != null and .a != null and .tot != null and .d != null)) | sort_by(.d, .gid) | reduce .[] as $r ({st: {}, out: []}; (.st[$r.h] // {n: 0, s: 0}) as $h | (.st[$r.a] // {n: 0, s: 0}) as $a | (if ($r.R.xh.n == null or $r.R.xa.n == null) then null else ($r.R.xh.n + $r.R.xa.n) end) as $ev | .out += [{gid:$r.gid, d: $r.d, tm:(($r.a|k)+($r.h|k)), tot: $r.tot, otf:$r.otf, gh:$h.n, ga:$a.n, er: (if $h.n>0 and $a.n>0 then (($h.s / $h.n + $a.s / $a.n) / 2) else null end), ev: $ev}] | if $ev == null then . else .st[$r.h] = {n: ($h.n + 1), s: ($h.s + $ev)} | .st[$r.a] = {n: ($a.n + 1), s: ($a.s + $ev)} end) | .out[]' research/claude_architect/reports/CLA-120_scripts/gf26.jsonl > research/claude_architect/reports/CLA-441_scripts/nhl_games_asof.jsonl
```

Stage 4, game map: `jq -c 'select(.g != null and .ev != null) | {k:(.ev|split("-")[1]), g:(.g|tostring), sp}' …/CLA-214_scripts/panel2.jsonl | jq -s -c 'unique_by(.k)|.[]' > …/gmap.jsonl`

Stage 5, walk-forward cuts:
```
cat …/nba_games_asof.jsonl …/CLA-252_scripts/stage_b_asof.jsonl …/nhl_games_asof.jsonl | jq -s -c 'def cuts($G; $sp): ($G|map(.d)|unique) as $D | [ $D[] as $x | ([$G[] | select(.d < $x) | .v] | sort) as $p | select(($p|length) >= 30) | {sp:$sp, d:$x, n:($p|length), lo:$p[($p|length)/3|floor], hi:$p[($p|length)*2/3|floor]} ]; (map(select(.px != null and .gh >= 8 and .ga >= 8)) | map({d, v:.px})) as $A | (map(select(.steal_under_flag != null and .features_ok == true)) | map({d:.day, v:.exp_pace})) as $B | (map(select(.gid != null and .er != null and .gh >= 8 and .ga >= 8)) | map({d, v:.er})) as $C | (map(select(.px != null and .gh >= 8 and .ga >= 8)) | map({d, v:.mm})) as $M | (cuts($A;"nba") + cuts($B;"ncaab") + cuts($C;"nhl") + cuts($M;"nba_mm")) | .[]' > …/cuts.jsonl
```

Stage 6, leg join (`legs441.jsonl`): `cat nba_games_asof stage_b_asof nhl_games_asof gmap audit_legs_replay | jq -c -n` with a `reduce inputs` that dispatches on `.ticket` / `.px` / `.steal_under_flag` / `.gid` / `.k`, then per leg: NBA by Kalshi key == game token; NCAAB by `gmap[token]` == `id`; NHL by `date|teams`, falling back to date + 1 day (the NHL file dates some late games in UTC). Body as run is in the session log; the field list is `gd, num, pm, gpe, glg, gmm, gok, gpos, gou, gspr, gtot, gsh, gflag, got, gev`.

Stage 7, labels (`legs441a.jsonl`):
```
cat …/cuts.jsonl …/legs441.jsonl | jq -c -n 'def fam: if (.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES") then "PLAYER_YES" elif .cls=="PROP_CEILING_NO" then "PLAYER_NO" elif .cls=="TOTAL_FLOOR_YES" then "TOTAL_YES" elif .cls=="TAIL_TOTAL_NO" then "TOTAL_NO" elif (.cls|test("SPREAD")) then "SPREAD" else "ML" end; def lab($v; $c): if $c == null or $v == null then null elif $v <= $c.lo then "SLOW" elif $v >= $c.hi then "FAST" else "MID" end; reduce inputs as $r ({c:{}, L:[]}; if $r.lo != null then .c[$r.sp + "|" + $r.d] = $r else .L += [$r] end) | . as $S | ($S.c | to_entries | map(.value) | group_by(.sp) | map({key:.[0].sp, value:sort_by(.d)}) | from_entries) as $CL | $S.L[] | select(.pm and .gok == true) | .gd as $gd | ([$CL[.sport][]? | select(.d <= $gd)] | last) as $cu | ([$CL["nba_mm"][]? | select(.d <= $gd)] | last) as $cm | (if .sport=="nhl" then 10 else 4 end) as $sk | . + {fam:fam, th:lab(.gpe; $cu), mmt:(if .sport=="nba" then lab(.gmm; $cm) else null end), rs:(if .gsh == null then null elif .gsh <= (0 - $sk) then "R_SLOW" elif .gsh >= $sk then "R_FAST" else "R_MID" end), tkmk:(.tk|split("-")[0])}' > …/legs441a.jsonl
```

Stage 8, tickets (`tk441.jsonl`) and pass P5: rule tags are computed per leg by `def rules` (T1–T8, H1, H2; definitions in the report, section 6) and joined to the full ticket from `audit_legs_replay.jsonl`, so a ticket's `won` and `miss` count every leg, including legs with no pace data. P5 then computes for each rule: legs vetoed, misses and hits removed, expected misses at the ask, tickets touched, tickets rescued (lost tickets whose every miss is vetoed), winning tickets touched, and dollars (rescued payout = contracts × product of vetoed asks; winner payout lost = contracts × (1 − product of vetoed asks)). Fees are ignored.

## Analysis passes

All use the clustered statistic `S` shown in P1 (`group_by(.game)` sums of `y − a`, sandwich over games). P8, P9 and P11 score against the mid (`(ask + bid)/2`; the ask when Protected rows have a null bid) and cluster on the game key `date|teams`.

P1 (`p1_cells_unique.json`):
```
jq -s -c 'def S: if length == 0 then {n:0} else (length) as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.game) | map({s:(map(.y - .a)|add), n:length})) as $g | ($g|length) as $G | ((map(.y - .a)|add)/$n) as $m | (if $G > 1 then (($g | map(pow(.s - .n*$m; 2)) | add) * $G / ($G - 1) | sqrt / $n) else null end) as $se | {n:$n, G:$G, miss:(map(select(.y==0))|length), hit:($h*1000|round/10), ask:($a*1000|round/10), hma:(($h-$a)*1000|round/10), se:(if $se then ($se*1000|round/10) else null end), z:(if $se and $se > 0 then (($h-$a)/$se*100|round/100) else null end)} end; map(select(.a != null)) | unique_by(.tk + "|" + .sd) | {asof:(group_by(.sport + "|" + .fam) | map(.[0].sport as $s | .[0].fam as $f | {k:($s + "|" + $f), all:S, cells:(group_by(.th) | map({th:.[0].th} + S))})), hind:(group_by(.sport + "|" + .fam) | map({k:(.[0].sport + "|" + .[0].fam), cells:(group_by(.rs) | map({rs:.[0].rs} + S))}))}' …/legs441a.jsonl
```

P11 (walk-forward): for each test date from Dec 12, offsets per `side|th|mmt` cell are `sum(y − q)/(n + 200)` over strictly earlier dates, added to the mid and clipped to [0.01, 0.995]; Brier is compared with the mid. The date-clustered SE is `sd(daily sums of delta) × sqrt(D) / n`.

## Golden values (for any re-implementation)

- 277 tickets, 4 won, stake $661.14, payout $149.01; 6,909 of 10,953 ticket-legs carry as-of pace.
- Unique NBA player YES legs: 784, hit 85.1% vs ask 87.5%; by third FAST +2.9, MID −7.6, SLOW −2.8 pp.
- Unique NCAAB total YES flagged by the steal-under flag: 58 legs, 60.3% vs 81.6%.
- T3 (NBA mismatch YES): 774 ticket-legs, 143 misses vs 87.8 expected; 2 tickets rescued ($135.70 payout), both Dec 25.
- Universe (P8): 4,850 tracker NBA legs, every side × third cell within ±2.0 pp of the mid.
- P11: Brier mid 0.08816, offsets 0.08833; mean delta +0.00018, SE 0.00006; 6 of 7 dates worse.
