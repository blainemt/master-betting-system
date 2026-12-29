# CLA-553 scripts: cross-sport transfer, source status

All passes ran inline in jq on 2026-12-28 between 02:00 and 02:10 PT, because `python3` needs approval in this runner. Paths are relative to `/workspace/master-betting`. No SQLite database was opened.

## Inputs reused (not rebuilt)

| File | What it is |
|---|---|
| `research/claude_architect/reports/CLA-461_scripts/tl3.jsonl` | 18,336 graded ticket-legs from `leg_grades` rows (voids included, none dated Dec 27+), with sport `sp`, phase `ph`, void kind `vk`, ask `a` |
| `research/claude_architect/reports/CLA-272_scripts/shadow_hist_t60.jsonl` | 32,773 tracker legs at tip - 60 min (NBA, NCAAB, NHL) with width, model age, quote change age, mid `p_ref`, result, void |
| `research/claude_architect/reports/CLA-370_scripts/nfl_legs_labeled.jsonl` | NFL placed legs joined to the ESPN NFL injury snapshot in force (`st`, `snap_age_h`) |
| `data/raw/grading/espn_nhl_*.json` | 320 ESPN NHL game summaries (post-game fetches) with an `injuries` block |

## Files written here

- `nhl_inj.jsonl`: one row per ESPN NHL summary: event id, Kalshi-style date key `gk` (tip UTC - 5 h), tip epoch, and injury entries `{tm, k, st, d}` where `k` = first initial + remaining name tokens, letters only, with JR/II/III dropped.
- `nhl_legs.jsonl`: 1,559 unique NHL placed player legs (KXNHLGOAL, KXNHLPTS, KXNHLAST) from `tl3.jsonl`: ticker, side, outcome, ask, date key, game teams token `gt`, player letters `pl`.
- `nhl_legs_lab.jsonl`: the legs joined to the summary of the same date whose injury teams appear in `gt`. `pre` is the status from an entry dated before tip - 60 min; `any` is the status at fetch time (leaky, used only as an upper bound).

## Programs (single-line, run as typed)

P1 per-sport coverage of placed ticket-legs:
```
jq -s -c 'group_by(.sp) | map({sp: .[0].sp, tl: length, tk: (map(.tk)|unique|length), uniq: (map(.mt+":"+.sd)|unique|length), void: (map(select(.o=="void"))|length), miss: (map(select(.o=="miss"))|length), noask: (map(select(.a==null))|length), inv4: (map(select(.inv4==true))|length), ph: (group_by(.ph)|map([.[0].ph, length])), vk: (map(select(.vk!=null))|group_by(.vk)|map([.[0].vk,length])), prot: (map(select(.prot==true))|length)})' research/claude_architect/reports/CLA-461_scripts/tl3.jsonl
```

P2 unique placed legs, hit minus ask by sport and phase (date-clustered SE):
```
jq -s -c 'map(select(.o!="void" and .a!=null)) | group_by(.mt+":"+.sd) | map(.[0]) | group_by([.sp, .ph]) | map({sp: .[0].sp, ph: .[0].ph, n: length, hit: ((map(select(.o=="hit"))|length)/length*1000|round/10), ask: ((map(.a)|add)/length*1000|round/10), days: (map(.gd)|unique|length), se: ((group_by(.gd) | map({k: length, d: ((map(if .o=="hit" then 1 else 0 end)|add) - (map(.a)|add))})) as $D | ($D|map(.k)|add) as $N | (($D|map(.d*.d)|add) | sqrt) / $N * 1000 | round/10)}) | map(. + {d: ((.hit - .ask)*10|round/10)})' research/claude_architect/reports/CLA-461_scripts/tl3.jsonl
```

P3 tracker flags at mid 0.85+ by sport (hit minus mid, slate-clustered SE): see report section 3.3; program body:
```
jq -s -c 'map(select(.void != true and .result != null and .p_ref != null and .p_ref >= 0.85)) | map(. + {hit: (if .result == 1 then 1 else 0 end), fw: ((.width // 0) >= 0.05), fm: ((.model_age_h // 0) >= 6), fq: ((.quote_change_age_min // 0) >= 90)}) | group_by(.sport) | map(. as $S | {sp: .[0].sport, n: length, base: ((map(.hit - .p_ref)|add)/length*1000|round/10), cells: (["fw","fm","fq"] | map(. as $f | ($S | map(select(.[$f]))) as $X | ($X | group_by(.slate) | map({k: length, d: (map(.hit - .p_ref)|add)})) as $D | {f: $f, n: ($X|length), mid: (if ($X|length) > 0 then (($X|map(.p_ref)|add)/($X|length)*1000|round/10) else null end), d: (if ($X|length) > 0 then (($D|map(.d)|add)/($X|length)*1000|round/10) else null end), se: (if ($X|length) > 0 then ((($D|map(.d*.d)|add)|sqrt)/($X|length)*1000|round/10) else null end)}))})' research/claude_architect/reports/CLA-272_scripts/shadow_hist_t60.jsonl
```

P4 walk-forward Brier of a per-sport flag shift (train slates before Dec 15, test Dec 15 onward, shifted p clipped to [0.5, 0.995]):
```
jq -s -c 'map(select(.void != true and .result != null and .p_ref != null and .p_ref >= 0.85 and .p_ref < 1)) | map(. + {y: (if .result == 1 then 1 else 0 end), fw: ((.width // 0) >= 0.05), fm: ((.model_age_h // 0) >= 6), fq: ((.quote_change_age_min // 0) >= 90)}) | . as $R | [["nba","ncaab","nhl"][] as $sp | ["fw","fm","fq"][] as $f | ($R | map(select(.sport == $sp and .[$f]))) as $X | ($X | map(select(.slate < "2026-12-15"))) as $tr | ($X | map(select(.slate >= "2026-12-15"))) as $te | (if ($tr|length) > 0 then (($tr|map(.y - .p_ref)|add)/($tr|length)) else 0 end) as $sh | {sp: $sp, f: $f, ntr: ($tr|length), nte: ($te|length), shift: ($sh*1000|round/10), b_mid: (if ($te|length)>0 then (($te|map(pow(.y - .p_ref;2))|add)/($te|length)*100000|round/100000) else null end), b_shift: (if ($te|length)>0 then (($te|map(pow(.y - ([([.p_ref + $sh, 0.995]|min), 0.5]|max);2))|add)/($te|length)*100000|round/100000) else null end), te_d: (if ($te|length)>0 then (($te|map(.y - .p_ref)|add)/($te|length)*1000|round/10) else null end)}] | map(. + {gain: (if .b_mid != null then ((.b_mid - .b_shift)*100000|round/100000) else null end)})' research/claude_architect/reports/CLA-272_scripts/shadow_hist_t60.jsonl
```

P5 NHL injury extract:
```
cat data/raw/grading/espn_nhl_*.json | jq -c '(.header.competitions[0].date) as $tip | ($tip | .[0:16] + ":00Z" | fromdateiso8601) as $t | (($t - 18000) | strftime("%y%b%d") | ascii_upcase) as $gk | {src: "inj", ev: .header.id, gk: $gk, tip: $t, upd: .meta.lastUpdatedAt, inj: [.injuries[]? | .team.abbreviation as $tm | .injuries[]? | (.athlete.displayName // "" | ascii_upcase | gsub("[^A-Z ]"; "") | split(" ") | map(select(length > 0)) | map(select(. != "JR" and . != "II" and . != "III"))) as $p | {tm: $tm, k: (($p[0] // "" | .[0:1]) + (($p[1:] | join("")))), st: .status, d: .date}]}' > research/claude_architect/reports/CLA-553_scripts/nhl_inj.jsonl
```

P6 NHL legs extract:
```
jq -s -c 'map(select(.sp=="nhl" and (.ser=="KXNHLGOAL" or .ser=="KXNHLPTS" or .ser=="KXNHLAST"))) | group_by(.mt+":"+.sd) | map((map(select(.a!=null))|first) // .[0]) | .[] | (.mt|split("-")) as $s | {src: "leg", mt, sd, o, a, gd, ser, gk: ($s[1][0:7]), gt: ($s[1][7:]), pl: ($s[2] | gsub("[^A-Z]"; ""))}' research/claude_architect/reports/CLA-461_scripts/tl3.jsonl > research/claude_architect/reports/CLA-553_scripts/nhl_legs.jsonl
```

P7 NHL join (note `. as $e` binding; without it `.tm` indexes the ticker string and the job stops):
```
cat research/claude_architect/reports/CLA-553_scripts/nhl_inj.jsonl research/claude_architect/reports/CLA-553_scripts/nhl_legs.jsonl | jq -c -n '[inputs] as $A | ($A | map(select(.src=="inj")) | group_by(.gk) | map({key: .[0].gk, value: .}) | from_entries) as $G | $A | map(select(.src=="leg")) | .[] | . as $l | (($G[$l.gk] // []) | map(select(any(.inj[]; . as $e | ($l.gt | contains($e.tm)))))) as $gm | ($gm | first) as $g | (if $g == null then null else ($g.inj | map(. as $e | select(($l.pl | endswith($e.k)) and ($l.gt | contains($e.tm))))) end) as $hits | $l + {cov: ($g != null), tip: ($g.tip // null), pre: (if $hits == null then null else ($hits | map(select((.d[0:16] + ":00Z" | fromdateiso8601) < ($g.tip - 3600))) | (first.st // "NOT_LISTED")) end), any: (if $hits == null then null else ($hits | first.st // "NOT_LISTED") end)}' > research/claude_architect/reports/CLA-553_scripts/nhl_legs_lab.jsonl
```

P8 NHL label tables, entry-date distribution and void rate by side/period:
```
jq -s -c '{n: length, cov: (map(select(.cov))|length), cov_void: (map(select(.cov and .o=="void"))|length), void: (map(select(.o=="void"))|length), pre: (map(select(.cov))|group_by(.pre)|map({st: .[0].pre, n: length, void: (map(select(.o=="void"))|length)})), any: (map(select(.cov))|group_by(.any)|map({st: .[0].any, n: length, void: (map(select(.o=="void"))|length)}))}' research/claude_architect/reports/CLA-553_scripts/nhl_legs_lab.jsonl
jq -s -c '[.[] | .tip as $t | .inj[] | (((.d[0:16] + ":00Z" | fromdateiso8601) - $t) / 3600)] | {n: length, pre1h: (map(select(. < -1))|length), pre24h: (map(select(. < -24))|length), post: (map(select(. > 0))|length), med: (sort | .[length/2|floor] | round)}' research/claude_architect/reports/CLA-553_scripts/nhl_inj.jsonl
jq -s -c 'group_by([.sd, (.gd >= "2026-11-01")]) | map({sd: .[0].sd, late: (.[0].gd >= "2026-11-01"), n: length, void: (map(select(.o=="void"))|length)})' research/claude_architect/reports/CLA-553_scripts/nhl_legs_lab.jsonl
```

P9 NFL label cells by side (date-clustered SE) and snapshot age:
```
jq -s -c 'group_by(.mt+":"+.sd) | map(.[0]) | map(select(.o!="void" and .a!=null)) | group_by([.st, .sd]) | map(. as $X | ($X | group_by(.date) | map({k: length, d: ((map(if .o=="hit" then 1 else 0 end)|add) - (map(.a)|add))})) as $D | {st: .[0].st, sd: .[0].sd, n: length, days: ($D|length), hit: ((map(select(.o=="hit"))|length)/length*1000|round/10), ask: ((map(.a)|add)/length*1000|round/10), d: (($D|map(.d)|add)/length*1000|round/10), se: ((($D|map(.d*.d)|add)|sqrt)/length*1000|round/10), maxday: ($D|map(.k)|max)})' research/claude_architect/reports/CLA-370_scripts/nfl_legs_labeled.jsonl
jq -s -c 'group_by(.mt+":"+.sd) | map(.[0]) | map(select(.snap_age_h != null)) | map(.snap_age_h) | sort | {n: length, p25: .[length/4|floor], med: .[length/2|floor], p75: .[length*3/4|floor], le24: (map(select(. < 24.5))|length), le3: (map(select(. < 3.5))|length)}' research/claude_architect/reports/CLA-370_scripts/nfl_legs_labeled.jsonl
```

P10 per-sport void exposure and multiplier waste (sum of ln(1/ask) over voided priced ticket-legs):
```
jq -s -c 'group_by(.sp) | map(. as $S | ($S | group_by(.mt+":"+.sd) | map(.[0])) as $U | {sp: .[0].sp, uniq: ($U|length), uvoid: ($U|map(select(.o=="void"))|length), tk: ($S|map(.tk)|unique|length), tk_void: ($S|map(select(.o=="void"))|map(.tk)|unique|length), tk_void_nomiss: ($S|group_by(.tk)|map(select(any(.[]; .o=="void") and all(.[]; .o!="miss")))|length), waste: ($S|map(select(.o=="void" and .a!=null and .a > 0))|map(1/.a|log)|add // 0|.*100|round/100), void_noask: ($S|map(select(.o=="void" and .a==null))|length)})' research/claude_architect/reports/CLA-461_scripts/tl3.jsonl
```

## Traps met

- `gk` min/max printed by `unique` is alphabetical (`26DEC01` .. `26OCT31`), not chronological.
- ESPN NHL summaries carry the team injury list at fetch time, not at the game: a Nov 12 game lists entries dated Dec 9. Only the entry `date` makes an as-of filter possible.
- `tk_void_nomiss` in P10 is computed over each sport's own legs; a mixed-sport ticket can show no miss there and still have a miss in another sport.
