# CLA-398 scripts

All numbers in `../cla-398_leg_selection_rules_follow_through_on_report_cla_370_leg_sel.md` come from the inline jq programs below, run from the repo root on 2026-12-27 between 21:10 and 21:18 PT. Python was not used. No database was opened. History ends with the Dec 26 slate; no result for a game on or after Dec 27 was read.

Inputs (all reused, none modified):
- `research/claude_architect/reports/CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`: 15,686 NBA tracker legs at tip − 60, 18 slates Dec 3–26, `void_cell`, `p_ref` (mid), `result`, `void`.
- `research/claude_architect/reports/CLA-300_scripts/pgx.jsonl`: NBA player-games with ESPN tier at tip − 360 / 180 / 60 and box-score `bx_played`.
- `research/claude_architect/reports/CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`: 11,130 placed ticket-legs Dec 1–26 (no void legs).
- `research/claude_architect/reports/CLA-300_scripts/combo_grades.jsonl`: 737 graded combos with per-leg hit / miss / void.

Each program is one line, run as `jq -s -c '<program>' <input>`. They are reproduced here without line wrapping changes except that each is shown in its own block.

## Q1. Teammate legs by team-game absence status (report §4.1)

Input: `shadow_hist_t60_v4_nba.jsonl`. Status of the team-game: `surprise_out` (a player NOT_LISTED / PROBABLE / QUESTIONABLE_OLD at tip − 60 voided), `late_scratch` (QUESTIONABLE_FRESH / DTD_OTHER voided), `known_out` (OUT voided), `should_played` (a fresh-Q player played), `none`. Teammate legs are settled legs of non-voided PASS-cell players. SE clusters on team-game. Second output block repeats with mid ≥ 0.85.

```
group_by(.player_key) | map({pk:.[0].player_key, tg:(.[0].player_key|split("-")|.[0]+"-"+(.[1][0:3])), vd:(any(.[]; .void==true)), cell:.[0].void_cell, legs:.}) as $P | ($P | group_by(.tg) | map({tg:.[0].tg, sur:(map(select(.vd and (.cell=="NOT_LISTED" or .cell=="PROBABLE" or .cell=="QUESTIONABLE_OLD")))|length), late:(map(select(.vd and (.cell=="QUESTIONABLE_FRESH" or .cell=="DTD_OTHER")))|length), known:(map(select(.vd and (.cell=="OUT" or .cell=="OUT_OLD")))|length), shq:(map(select((.vd|not) and (.cell=="QUESTIONABLE_FRESH" or .cell=="DTD_OTHER")))|length)}) | reduce .[] as $t ({}; .[$t.tg]=$t)) as $T | [$P[] | select((.vd|not) and (.cell=="NOT_LISTED" or .cell=="PROBABLE" or .cell=="QUESTIONABLE_OLD")) | . as $p | $T[$p.tg] as $t | ($p.legs[] | select(.result!=null and .p_ref!=null) | {tg:$p.tg, cls:.cls, mid:.p_ref, hit:.result, st:(if $t.sur>0 then "surprise_out" elif $t.late>0 then "late_scratch" elif $t.known>0 then "known_out" elif $t.shq>0 then "should_played" else "none" end)})] | (., map(select(.mid>=0.85))) | group_by([.st,.cls]) | map({st:.[0].st, cls:.[0].cls, n:length, ntg:(map(.tg)|unique|length), hit:(map(.hit)|add/length|.*1000|round/1000), mid:(map(.mid)|add/length|.*1000|round/1000), se:((group_by(.tg)|map((map(.hit-.mid)|add)|.*.)|add|sqrt)/length*1000|round/10)} | .d_pp=((.hit-.mid)*1000|round/10))
```

## Q2. Decision-time teammate test and opponent test (report §4.1)

```
group_by(.player_key) | map({pk:.[0].player_key, g:(.[0].player_key|split("-")[0]), tg:(.[0].player_key|split("-")|.[0]+"-"+(.[1][0:3])), vd:(any(.[]; .void==true)), cell:.[0].void_cell, slate:.[0].slate, legs:.}) as $P | ($P | group_by(.tg) | map({tg:.[0].tg, sh:(map(select(.cell=="QUESTIONABLE_FRESH" or .cell=="DTD_OTHER"))|length), unpr:(map(select(.vd and (.cell!="OUT") and (.cell!="OUT_OLD")))|length)}) | reduce .[] as $t ({}; .[$t.tg]=$t)) as $T | [$P[] | select((.vd|not) and (.cell=="NOT_LISTED" or .cell=="PROBABLE" or .cell=="QUESTIONABLE_OLD")) | . as $p | ($p.g + "-" ) as $gp | ($T | to_entries | map(select((.key|startswith($gp)) and (.key != $p.tg))) | .[0].value) as $opp | $T[$p.tg] as $t | ($p.legs[] | select(.result!=null and .p_ref!=null) | {tg:$p.tg, slate:$p.slate, cls:.cls, mid:.p_ref, hit:.result, own_sh:($t.sh>0), own_unpr:($t.unpr>0), opp_unpr:(($opp.unpr // 0)>0)})] | . as $R | [ {grp:"teammate_of_SHOULD", rows:($R|map(select(.own_sh)))}, {grp:"teammate_unpriced_scratch", rows:($R|map(select(.own_unpr)))}, {grp:"opponent_unpriced_scratch", rows:($R|map(select(.opp_unpr and (.own_unpr|not))))} ] | map(.grp as $g | .rows | group_by(.cls) | map({grp:$g, cls:.[0].cls, n:length, ntg:(map(.tg)|unique|length), d_pp:((map(.hit-.mid)|add/length)*1000|round/10), se:((group_by(.tg)|map((map(.hit-.mid)|add)|.*.)|add|sqrt)/length*1000|round/10), tg_pos:(group_by(.tg)|map(select((map(.hit-.mid)|add)>0))|length), slates:(map(.slate)|unique|length)})) | .[][]
```

## Q3. Per-team-game teammate floor residuals (report §4.1 table B)

```
group_by(.player_key) | map({tg:(.[0].player_key|split("-")|.[0]+"-"+(.[1][0:3])), vd:(any(.[]; .void==true)), cell:.[0].void_cell, slate:.[0].slate, pk:.[0].player_key, legs:.}) as $P | ($P | group_by(.tg) | map({tg:.[0].tg, sc:(map(select(.vd and (.cell!="OUT") and (.cell!="OUT_OLD")))|map(.pk+"/"+.cell))}) | map(select(.sc|length>0)) | reduce .[] as $t ({}; .[$t.tg]=$t.sc)) as $T | [$P[] | select((.vd|not) and (.cell=="NOT_LISTED" or .cell=="PROBABLE" or .cell=="QUESTIONABLE_OLD")) | select($T[.tg]!=null) | . as $p | ($p.legs[] | select(.result!=null and .p_ref!=null and .cls=="floor") | {tg:$p.tg, slate:$p.slate, sc:$T[$p.tg], mid:.p_ref, hit:.result, pk:$p.pk})] | group_by(.tg) | map({tg:.[0].tg, scratched:.[0].sc, n:length, players:(map(.pk)|unique|length), hit:(map(.hit)|add), exp:(map(.mid)|add|.*10|round/10), resid:((map(.hit-.mid)|add)*10|round/10), brier_mid:((map(pow(.hit-.mid;2))|add/length)*10000|round/10000)})|.[]
```

## Q4. Label transitions tip − 360 to tip − 60 (report §4.2)

Input: `pgx.jsonl`.

```
map(select(.bx_played!=null)) | group_by([.e360.tier, .e60.tier]) | map({e360:.[0].e360.tier, e60:.[0].e60.tier, n:length, void:(map(select(.bx_played==false))|length)})
```

## Q5. Per-slate player concentration and stake touched by one player's misses (report §4.3)

Input: `shadow_placed_ticket_legs_v4.jsonl`.

```
map(select(.ticket!=null)) | group_by(.ticket) | map({t:.[0].ticket, slate:(map(.slate)|max), stake:(.[0].placed_stake_usd // 0), miss_pl:(map(select(.result==0 and .player_key!=null)|.player_key)|unique), miss_n:(map(select(.result==0))|length), pl:(map(select(.player_key!=null)|.player_key)|unique)}) | group_by(.slate) | map(. as $tk | ($tk|map(.stake)|add) as $S | select($S>0) | ($tk|map(.pl[])|unique) as $players | {slate:.[0].slate, tickets:length, stake:($S*100|round/100), won:(map(select(.miss_n==0))|length), max_share:([ $players[] as $p | (($tk|map(select(.pl|index($p)))|map(.stake)|add) // 0)/$S ]|max // 0|.*100|round/100), max_killed_by_one:([ $players[] as $p | (($tk|map(select(.miss_pl|index($p)))|map(.stake)|add) // 0)/$S ]|max // 0|.*100|round/100), sole_killer_max:([ $players[] as $p | (($tk|map(select(.miss_pl==[$p] and .miss_n<=2))|map(.stake)|add) // 0)/$S ]|max // 0|.*100|round/100)}) | map(select(.tickets>=5)) | .[]
```

## Q6. Void combos (report §4.4) and NHL placed-leg voids (report §4.5)

Input: `combo_grades.jsonl`.

```
[.[]|select(.nv>0)] | {with_void:length, void_no_miss:(map(select(.nm==0))|map({tk:.tk[0:40],ga,tr,n,nh,nv,nu,pnl,stake})), void_and_miss:(map(select(.nm>0))|length), by_void_legs:(map(.legs[]|select(.o=="void")|{sp,mt:(.mt|split("-")[0])})|group_by([.sp,.mt])|map({k:.[0],n:length}))}
```

```
[.[]|.ga[0:10] as $d|.legs[]|select(.sp=="nhl" or .sp=="NHL")|{mt,sd,o,d:$d,ser:(.mt|split("-")[0])}] | unique_by([.mt,.sd]) | {uniq:length, voids:(map(select(.o=="void"))|length), by_ser:(group_by([.ser,.sd])|map({k:(.[0].ser+":"+.[0].sd),n:length,v:(map(select(.o=="void"))|length)})), void_list:(map(select(.o=="void"))|map(.mt+":"+.sd+" "+.d))}
```

Note: `ga` is the grading time, not the game date; the game date is the ticker's date token.
