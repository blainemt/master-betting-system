# CLA-661 scripts and extracts

All programs ran inline (jq only; Python execution is refused in the parallel-worker runner). Paths are relative to `/workspace/master-betting`.

| File | Rows | What |
|---|---|---|
| `posts661.jsonl` | 2,038 | Every logged X post from `CLA-197_scripts/posts.jsonl` with creation time decoded from the post id (`tc`, epoch s), capture time (`tcap`), capture lag in hours (`lag_h`), channel (`src`), capture date (`cd`), text where logged (`txt`). |
| `cla661_xhandle_gate_proto.py` | n/a | Shadow-only prototype of the X-news router and hold gate (pure functions, no network, no DB). Not executed in this runner. |

## P1 Snowflake decode check (524 rows with `created_at`)

```
jq -s -c 'map(select(.created_at)) | map(((.id|tonumber)/4194304 + 1288834974657)/1000 - (.created_at|sub("\\.000Z";"Z")|fromdateiso8601)) | {n:length, min:min, max:max}' research/claude_architect/reports/CLA-197_scripts/posts.jsonl
```
Check value: `{"n":524,"min":0.0024,"max":0.9994}` (the decode is within 1 s; `created_at` is truncated to whole seconds).

## P2 Build `posts661.jsonl`

Capture times: date-only scan rows take the mtime of that date's scan file in `research/discovery/x_research/` (16 Dec 22:10, 17 Dec 12:39, 23 Dec 12:36, 24 Dec 19:19, 25 Dec 19:14 PT). That's an upper bound on capture time, so it can only overstate the lag. Rows with `added_pt` use that stamp.

```
jq -c '{"2026-12-16":"2026-12-17T06:10:09Z","2026-12-17":"2026-12-17T20:39:27Z","2026-12-23":"2026-12-23T20:36:29Z","2026-12-24":"2026-12-25T03:19:08Z","2026-12-25":"2026-12-26T03:14:30Z"} as $scan | {"2026-12-26T09:12:00-08:00":"2026-12-26T17:12:00Z","2026-12-26T19:20:00-08:00":"2026-12-27T03:20:00Z"} as $ap | (((.id|tonumber)/4194304 + 1288834974657)/1000|floor) as $tc | (if .added_pt then $ap[.added_pt] elif .seen_date then $scan[.seen_date] else $scan[.first_seen] end) as $cap | {id, h:(.user//.handle//.author), src:(.source//.query//.track//"scan"), cd:(.first_seen//.seen_date//(.added_pt|.[0:10])), tc:$tc, tcap:($cap|fromdateiso8601), lag_h:((($cap|fromdateiso8601) - $tc)/3600*100|round/100), txt:(.text//null), rev:(.reviewed//false), likes:(.likes//0)}' research/claude_architect/reports/CLA-197_scripts/posts.jsonl > research/claude_architect/reports/CLA-661_scripts/posts661.jsonl
```

## P3 Lag distribution (check values: n 2,038, p50 80.81 h, 104 within 3 h, 0 negative)

```
jq -s -c 'def q($p): (sort|.[(length*$p|floor)]); map(.lag_h) as $l | {n:length, neg:(map(select(.lag_h<0))|length), p10:($l|q(0.1)), p25:($l|q(0.25)), p50:($l|q(0.5)), p75:($l|q(0.75)), p90:($l|q(0.9)), le1:(map(select(.lag_h>=0 and .lag_h<=1))|length), le3:(map(select(.lag_h>=0 and .lag_h<=3))|length), le6:(map(select(.lag_h>=0 and .lag_h<=6))|length), gt24:(map(select(.lag_h>24))|length), gt168:(map(select(.lag_h>168))|length), bycd:(group_by(.cd)|map({cd:.[0].cd,n:length,med:(map(.lag_h)|q(0.5)),le3:(map(select(.lag_h>=0 and .lag_h<=3))|length)}))}' research/claude_architect/reports/CLA-661_scripts/posts661.jsonl
```
By channel on Dec 26: replace the body with `map(select(.cd=="2026-12-26")) | group_by(.src) | map({src:.[0].src, n:length, p50:(map(.lag_h)|q(0.5)), le3:(map(select(.lag_h<=3))|length), le6:(map(select(.lag_h<=6))|length)})`.

## P4 Live-list triage lag (four hits in `live_hits.md`)

```
jq -s -c '["2136465547822838217","2136944352773779512","2136952075145838812","2137144555770396715"] as $ids | ["2026-12-25T14:15:00Z","2026-12-26T22:05:00Z","2026-12-26T22:35:00Z","2026-12-27T11:15:00Z"] as $tr | [range(0;4) | {id:$ids[.], created:((($ids[.]|tonumber)/4194304+1288834974657)/1000|floor|todate), lag_min:((($tr[.]|fromdateiso8601) - (($ids[.]|tonumber)/4194304+1288834974657)/1000)/60|round)}]' research/claude_architect/reports/CLA-661_scripts/posts661.jsonl
```
Check values: 1, 8, 7, 3 minutes.

## P5 Game-level news classifier over logged text (check: 1,511 texts, 13 news-term hits, 219 core-sport hits, 2 both, both product pitches)

```
jq -s -c 'map(select(.txt)) as $t | ($t|length) as $n | "(?i)(ruled out|questionable|doubtful|scratch|will not play|won.t play|out tonight|starting goalie|in net|confirmed start|game.time decision|\\bGTD\\b|inactive|lineup|injury report|probable|day-to-day|load manage|rest(ed|ing) tonight)" as $news | "(?i)(\\bNBA\\b|\\bNFL\\b|\\bNHL\\b|\\bMLB\\b|NCAAB|college basketball|CBB|NCAAF|CFB|college football|goalie|quarterback|touchdown|rebounds|assists|puck)" as $sport | {n:$n, news:($t|map(select(.txt|test($news)))|length), sport:($t|map(select(.txt|test($sport)))|length), both:($t|map(select((.txt|test($news)) and (.txt|test($sport))))|length), ex:($t|map(select((.txt|test($news)) and (.txt|test($sport))))|map({h,lag_h,t:.txt[0:150]}))}' research/claude_architect/reports/CLA-661_scripts/posts661.jsonl
```

## P6 NHL 90c+ tight-leg baseline by chronological fold (`CLA-197_scripts/nhl_legs.jsonl`)

```
jq -s -c 'map(select(.wd < 0.05 and .ask >= 0.9)) | sort_by(.d) | group_by(if .d <= "2026-12-07" then "f1" elif .d <= "2026-12-12" then "f2" elif .d <= "2026-12-16" then "f3" else "f4" end) | map({fold:(.[0].d), last:(.[-1].d), n:length, hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mid)|add)/length*1000|round/10), ask:((map(.ask)|add)/length*1000|round/10), brier_mid:((map((.mid-.y)*(.mid-.y))|add)/length*100000|round/100000), brier_ask:((map((.ask-.y)*(.ask-.y))|add)/length*100000|round/100000)})' research/claude_architect/reports/CLA-197_scripts/nhl_legs.jsonl
```

## P7 Two-arm sample size for t = 3 at 80% power

```
echo '[0.92,0.90,0.95]' | jq -c '. as $b | [ [0.01,0.02,0.03,0.05][] as $d | $b[] as $p | {p:$p, d:$d, n:((3+0.8416)*(3+0.8416)*($p*(1-$p)+($p-$d)*(1-$p+$d))/($d*$d)|ceil)} ]'
```
