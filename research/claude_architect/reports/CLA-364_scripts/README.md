# CLA-364 scripts

Report: `../cla-364_leg_selection_rules_4_blueprint_all_sport_booster_engine.md`. All passes ran as inline `jq` (python3 was refused), Dec 27 2026, 8:10–8:30 PM PT. No row dated Dec 27+ was graded.

Inputs: `../CLA-361_scripts/tickets.jsonl` (162 graded placed tickets, Nov 30 – Dec 26), `../CLA-073_scripts/{nhl26_actual,nhl_espn_odds,nhl_ga,nba27,nfl}.jsonl`.

| File | Pass | Content |
|---|---|---|
| `p1_component_cells.jsonl` | P1 | Unique placed legs (dedup ticker:side, earliest placement) by sport × component: n, hit, ask, hit−ask, date-clustered SE, Brier, Dec ≤14 / ≥15 halves |
| `p2_group_band_cells.jsonl` | P2 | Ex-NCAAB, ask ≥ 0.80: group × price band; team-tail sub-components |
| `p3_miss_attribution.jsonl` | P3 | Ticket-leg expected vs realised misses per component; solo-game vs shared-game legs |
| `p4_team_tail_wf.jsonl` | P4 | Team-level tails (ex-NCAAB, ex-player): all, halves, by sport, dates |
| `p5_nfl_wind_tails.jsonl` | P5 | NFL 1999–2015 vs 2016–2025 tail rates by wind bucket |
| `p6_nba_tail_rates.jsonl` | P6 | NBA 2026-27 tail-total rates vs DraftKings close by month, OT share |
| `p7_nhl_tail_rates.jsonl` | P7 | NHL 2026-27 total-goal tail rates by month and by ESPN line |
| `p8_admission_replay.jsonl` | P8 | Rule-set replay (K1/K3/K5/K6/K7/K7b) on unique placed legs |

Golden values (P8): ALL_ADMIT n 1386 hit 0.906 ask 0.897; ALL_BLOCK n 1541 hit 0.865 ask 0.882; BLOCK_PROT_LT96 n 260 diff −4.9; ADMIT_TEAM_TAIL n 173 diff +4.1.

## Shared functions

Component (P1/P8 form):

```
def comp: (.k|split("-")[0]) as $s | (.k|split(":")[1]) as $sd | if .sp=="cbb" then "NCAAB" elif (.cls=="PROT_YES") then "PROT_YES" elif (.cls=="PLAYER_NO") then "PLAYER_NO" elif (.cls=="PLAYER_YES_STD") then "PLAYER_YES_STD" elif ($s|test("TOTAL|SPREAD|WINMARGIN")) then "TEAM_TAIL" elif ($s|test("GAME")) then "ML_"+$sd else "OTHER" end;
```

Unique-leg selection: `[.[] | .pd as $d | .legs[] | . + {d:$d}] | group_by(.k) | map(min_by(.d))`.

Date-clustered cell: `def cell: . as $g | ($g|length) as $n | (($g|map(.y-.a)|add)/$n) as $m | (($g|map(.y)|add)/$n) as $h | (($g|map(.a)|add)/$n) as $aa | ($g|group_by(.d)|map(map(.y-.a-$m)|add)) as $s | {n:$n,days:($s|length),hit:($h*1000|round/1000),ask:($aa*1000|round/1000),diff_pp:($m*1000|round/10),se_pp:(if ($s|length)>1 then (($s|map(.*.)|add)|sqrt)/$n*1000|round/10 else null end),brier_ask:(($g|map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000),eff:(if $h>0 and $h<1 then ($h|log)/($aa|log)*1000|round/1000 else null end)};`

Trap: `($g|map(.a)|add)/$n as $aa | …` parses as `…/($n as $aa | …)` and crashes; parenthesise the division.

## P8 rule function (verbatim)

```
def rule: if .c=="NCAAB" then "BLOCK_NCAAB" elif .c=="PLAYER_YES_STD" then "BLOCK_YES_NOT_PROT" elif .c=="PROT_YES" then (if .a>=0.96 then "ADMIT_PROT_96" else "BLOCK_PROT_LT96" end) elif .c=="PLAYER_NO" then (if .a>=0.85 and .a<0.95 then "ADMIT_NO_CEIL_BAND" elif .a<0.85 then "BLOCK_NO_CEIL_LT85" else "BLOCK_NO_CEIL_95P" end) elif .c=="TEAM_TAIL" then (if .a>=0.82 and .a<0.97 then "ADMIT_TEAM_TAIL" else "BLOCK_TEAM_TAIL_BAND" end) elif .c=="ML_yes" then (if .a>=0.85 then "ADMIT_ML_FAV" else "BLOCK_ML_LT85" end) else "BLOCK_OTHER" end;
```

Driver: `jq -s -c '<comp> <rule> <cell> <unique-leg selection> | map(. + {c: comp}) | map(select(.a >= 0.80)) | map(. + {r: rule}) | map(. + {adm: (.r|startswith("ADMIT"))}) | (group_by(.r) | map({r:.[0].r} + cell) | .[]), (group_by(.adm) | …), (map(select(.adm)) | group_by(.d <= "2026-12-14") | …)' tickets.jsonl`

## P5 (NFL wind) core

```
map(select(.s <= 2025 and .tl != null and .sp != null and .hs != null)) | map((.hs + .as) as $tot | {s, dome:(.roof=="dome" or .roof=="closed"), wind:(.wind // -1), o14:(if $tot >= .tl + 13.5 then 1 else 0 end), u14:(if $tot <= .tl - 13.5 then 1 else 0 end)}) | map(. + {wb:(if .dome then "dome" elif .wind < 0 then "na" elif .wind >= 15 then "w15p" elif .wind >= 10 then "w10_14" else "w0_9" end), era:(if .s <= 2015 then "train_1999_2015" else "test_2016_2025" end)}) | group_by([.era,.wb]) | …
```

## P7 (NHL) core

`cat nhl26_actual.jsonl nhl_espn_odds.jsonl | jq -s -c '(map(select(.src=="espn" and .ou != null)) | reduce .[] as $o ({}; .[$o.d + "|" + $o.h] = $o.ou)) as $ou | map(select(.gid != null and .hg != null and .d < "2026-12-27")) | map((.hg+.ag) as $t | {m:.d[0:7], ou:$ou[.d + "|" + .h], g10:(if $t>=10 then 1 else 0 end), …}) | group_by(.m) …'`. ESPN abbreviations (UTAH, NJ) differ from NHL ones, so only 29 games join a line.
