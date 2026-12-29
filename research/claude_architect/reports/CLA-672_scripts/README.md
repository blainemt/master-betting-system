# CLA-672 scripts and extracts

Report: `../cla-672_live_and_sharp_market_integration_follow_through_on_report_c.md`.
All numbers come from inline jq (python3 needs approval in the parallel-worker shell). `cla672_source_status_v2.py`
has **not been executed**; run `python3 cla672_source_status_v2.py --selftest` before any use.
No SQLite database was opened. No result for a game on or after 2026-12-27 was opened (newest outcome: Dec 26).

## Files

| File | Rows | What it is |
|---|---:|---|
| `abs_tier.jsonl` | 11,364 | First-pass join of CLA-646 `nba_news_abs.jsonl` (as published, `p1` row) to CLA-609 `j1.jsonl` creator tier. Superseded by `abs2.jsonl`; kept to reproduce section 3.1 of the report |
| `abs2.jsonl` | 14,230 | **Corrected panel.** NBA tracker legs from CLA-209 `asof.jsonl` with `c1` (the row in force at tip − 60) as the quote: `mid`, `w`, `qt`, `cls`; plus the CLA-646 `p1` versions `midp`, `wp`, `qtp`, `clsp`; newest teammate event type `etype` (NEW / RELIST / TRANS), `rel` (news player had Kalshi props in the prior 14 days), opponent news class `ocls`, and the tip − 180 versions `mid3`, `w3`, `cls3` |
| `r1_corrected_cells.json` | – | corrected cells: any news, 80¢+/90¢+ bands, date thirds, event type, relevance, opponent mirror, stat |
| `r2_walkforward.json` | – | walk-forward offsets on the corrected panel |
| `r3_t180.json` | – | horizon check at tip − 180 (`c3`) |
| `r4_tier_split.json` | – | creator-tier split (CLA-609 tiers; points, assists, threes) on the corrected panel |
| `r5_prototype_emulation.json` | – | the CLA-646 prototype's decisions on 24,577 pool rows, as written vs corrected |
| `r6_calibration.json` | – | reliability bins and Brier by news class and side |
| `r7_last_move.json` | – | reclassification matrix p1 → c1 with last-move size and residuals |
| `cla672_source_status_v2.py` | – | corrected gate prototype (defects D1–D9), unexecuted |

## Programs (exact, as run; absolute paths shortened to `R/` = `research/claude_architect/reports/`)

Build `abs2.jsonl`:
```
cat R/CLA-646_scripts/nba_out_events.jsonl R/CLA-209_scripts/asof.jsonl | jq -n -c 'def mid(q): if q.b >= 0.30 then (q.a+q.b)/2 else q.a end; def cls(evs; qt): if (evs|length)==0 then "none" elif qt == null then "unknown" elif qt >= (evs|map(.e)|max) then "absorbed" else "unabsorbed" end; def fresh(arr; $D; $self): [ arr[] | . as $x | select($x.e <= $D and $x.e >= ($D-86400) and $x.run_end >= ($D-21600) and (($self|startswith($x.key))|not)) ]; reduce inputs as $r ({E:{},L:[],R:{},S0:9999999999}; if $r.snap then .E[$r.team] += [$r] | .S0 = ([.S0,$r.snap]|min) elif ($r.s=="nba" and $r.c1!=null) then .L += [$r] | (($r.l|split(":")[0]|split("-")) as $p | .R[($p[2][0:3])+"|"+($p[2][3:]|sub("[0-9]+$";""))] += [$r.d]) else . end) | .E as $E | .S0 as $S0 | .R as $R | .L[] | (.l|split(":")[0]|split("-")) as $p | ($p[1]) as $tok | ($p[2][0:3]) as $tm | ($tok[7:10]) as $t1 | ($tok[10:13]) as $t2 | (if $tm==$t1 then $t2 else $t1 end) as $opp | ($p[2][3:]|sub("[0-9]+$";"")) as $self | (.tip-3600) as $D | (.tip-10800) as $D3 | fresh(($E[$tm] // []); $D; $self) as $tev | fresh(($E[$opp] // []); $D; "~") as $oev | fresh(($E[$tm] // []); $D3; $self) as $tev3 | (if ($tev|length)>0 then ($tev|max_by(.e)) else null end) as $nw | {l, d, tok:$tok, tm:$tm, opp:$opp, sd, m:.m, y, k:($p[3]|tonumber), mid:mid(.c1), w:((.c1.a-.c1.b)*100|round), qt:.c1.t, midp:(if .p1 then mid(.p1) else null end), wp:(if .p1 then ((.p1.a-.p1.b)*100|round) else null end), qtp:(.p1.t // null), nt:($tev|length), cls:cls($tev; .c1.t), clsp:(if .p1 then cls($tev; .p1.t) else null end), lag:(if $nw then ((.c1.t - $nw.e)/60|round) else null end), etype:(if $nw == null then null elif ($nw.first_row and $nw.snap == $S0) then "START" elif $nw.first_row then "NEW" elif ($nw.prev_tier=="OUT" or $nw.prev_tier=="DOUBTFUL") then "RELIST" else "TRANS" end), rel:(if $nw == null then null else ((($nw.e - 28800)|todate|.[0:10]) as $ed | (($nw.e - 28800 - 1209600)|todate|.[0:10]) as $ed0 | (($R[$tm+"|"+$nw.key] // []) | map(select(. < $ed and . >= $ed0)) | length) > 0) end), ocls:cls($oev; .c1.t), mid3:(if .c3 then mid(.c3) else null end), w3:(if .c3 then ((.c3.a-.c3.b)*100|round) else null end), cls3:(if .c3 then cls($tev3; .c3.t) else null end)}' > R/CLA-672_scripts/abs2.jsonl
```

Cell helper used by r1/r3/r4/r6 (game-clustered SE; residual = y − mid):
```
def st(f): {n:length, g:(map(.tok)|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(f)|add)/length*1000|round/10), d:(((map(.y-f)|add)/length)*1000|round/10), se:((group_by(.tok)|map((map(.y-f)|add))|map(.*.)|add|sqrt)/length*1000|round/10)};
```
Reproduction of CLA-646 §4.3: `map(select(.midp!=null and .wp<=5)) | group_by(.clsp+"|"+.sd) | map(... st(.midp))`.
Corrected: `map(select(.w<=5)) | group_by(.cls+"|"+.sd) | map(... st(.mid))`.

Walk-forward (r2): the CLA-646 P8 `wf(f)` definition unchanged, applied to `abs2.jsonl` with `.mid` = in-force mid and
filters `news_no` (`.cls!="none" and .sd=="no"`), `news_no_90` (+ `.mid>=0.90 and .mid<=0.99`), `abs_no`, `abs_no_90`,
`rel_no` (`.rel==true`), `abs_yes_90`, `news_yes`; all after `map(select(.w<=5))`.

Tier join (r4): `cat R/CLA-609_scripts/j1.jsonl R/CLA-672_scripts/abs2.jsonl | jq -n -c` with key
`date|team|market|side|threshold|player key`, where the player key is first initial + remaining name tokens
(upper case, letters only, Jr/Sr/II/III/IV dropped) on the j1 side and the ticker player token with trailing digits
removed on the leg side. Matches 4,994 of the width ≤ 5¢ points/assists/threes legs that CLA-609 covers (j1 covers
only games with CLA-145 features; it ends Dec 25).

Prototype emulation (r5): for each pool row, `now` = pool `generated_pt`; G1 = phase live or start − now < 5 min;
G2 ask null; G3 bid null or < 0.30; G4 width > 8¢; G5 protected YES ask < 0.96. "As written" = BLOCK if any reason else
REQUOTE (v1 Q2 fires whenever `book_fetch_ts` is None, which `run()` never passes). "Corrected" = BLOCK if any reason,
CONFIRM if a prop with null `injury_status`, else PASS.
