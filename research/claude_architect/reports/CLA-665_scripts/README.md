# CLA-665 scripts: live and sharp-market integration of "Harvest coverage"

Report: `../cla-665_live_and_sharp_market_integration_harvest_coverage.md`. Claude Architect worker 7, Dec 28, 2026. Every pass is a single-line inline `jq` program with absolute paths (`R` below = `/workspace/master-betting/research/claude_architect/reports`; the commands that ran spelled it out). No SQLite database, network call, order or RFQ. No graded result dated Dec 27 or later: `e645.jsonl` and `j650.jsonl` end on Dec 26. `cla665_coverage_live_gate.py` is an **unexecuted** stdlib prototype (python script runs are refused in this runner); its `__main__` block holds the acceptance assertions.

## Inputs (read-only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs NBA/NCAAB/NHL Dec 3–26, first and last pre-tip quote, tip time, outcome |
| `R/CLA-653_scripts/n653.jsonl` | 15,312 | NBA ESPN Out-event counts between quotes (`nw`, `nws`), age of latest same-team Out (`age_news_s`) |
| `R/CLA-650_scripts/j650.jsonl` | 10,953 | Placed ticket-legs with lead, pre-placement quote state (`nq`, `age`, `mnow`, `m60`) |
| `R/CLA-291_scripts/stage_b_thread_tags.jsonl` | 3,122 | Reddit harvest thread → core sport map |
| `research/discovery/reddit_alpha/posts.jsonl` | 6,187 | Harvested threads (title, selftext, alpha_score, top_comments) |

## Outputs and golden values

| File | Golden values |
|---|---|
| `c665.jsonl` | 32,356 rows; NBA gq 3,541 / 5,448 / 6,323; NCAAB 3,808 / 5,262 / 5,545; NHL 615 / 612 / 1,202 |
| `p1_cov_x_steam.jsonl` | all LO against n 133, r −4.3, SE 3.3; all REST against n 398, r +0.7 |
| `p2_cov_x_staleness.json` | LO gt6h first-quote screen n 1,174, r −0.6 vs m0 |
| `p3_cov_x_news_nba.json` | LO none/against n 71, r −6.6, SE 4.8 |
| `pl665.jsonl` | 10,953 rows; NBA gq1 1,306 (397 in play) |
| `p4_placed_cov_x_live.json` | unique legs LO 1,034 / REST 2,905; LO LIVE vs ask −2.4 (SE 2.5) |
| `p5_wf_offsets.json` | 15 test dates, 6,338 legs, Brier mid 0.07544; B cov×steam +0.00013 |
| `p6_against_lo_robustness.json` | LO against H1 −6.2, H2 −2.2 |
| `asof_gq.jsonl` | 32,356 rows; as-of tercile agrees with end-of-day tercile on 25,276 (78.1%) |
| `p8_asof_breadth.json` | as-of LO against n 123, r +1.0, SE 3.6 |
| `p9_calibration_asof.jsonl` | LO 90–95 n 828, hit 90.8 vs mid 92.2 |
| `p7_harvest_live_topics.jsonl` | NHL live 1 thread (0 high-signal); NCAAF live 0 |

## Programs (as run)

Build `c665.jsonl`:
```
cat R/CLA-653_scripts/n653.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n 'reduce inputs as $r ({N:{},L:[]}; if ($r|has("nws")) then .N[$r.l] = {nw:$r.nw, nws:$r.nws, npre:$r.npre, an:$r.age_news_s} else .L += [$r] end) | .N as $N | .L | map((.l|split(":")) as $q | ($q[0]|split("-")) as $p | . + {tkr:$q[0], sd:$q[1], gt:$p[1], m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), w0:(.a0-.b0), w1:(.a1-.b1), lead1:(((.tip-.t1)/60)|floor), span:(((.t1-.t0)/60)|floor)}) | (group_by(.gt) | map({key:.[0].gt, value:(map(.tkr)|unique|length)}) | from_entries) as $G | map(. + {gmb:$G[.gt]}) | group_by(.s + .d) | map((map(.gmb)|sort) as $v | ($v|length) as $n | map(. + {gq:(if .gmb < $v[($n/3|floor)] then 1 elif .gmb < $v[(2*$n/3|floor)] then 2 else 3 end)})) | flatten | .[] | {l, s, mk, sd, g, gt, d, y, n, a0, b0, a1, b1, m0, m1, w0, w1, c1, dr:(.m1-.m0), lead1, span, gmb, gq, hf:(.s=="nhl" or .s=="ncaab")} + ($N[.l] // {})' > R/CLA-665_scripts/c665.jsonl
```

Screen used by P1, P3, P5, P6, P8, P9 (tight on both quotes, first-quote mid 85c+):
`select(.w0<=0.0501 and .b0>=0.30 and .m0>=0.85 and .a0<=0.99 and .w1<=0.0501 and .b1>=0.30)`. P2 drops the last-quote part for the first-quote ("stale screen") arm.

Steam bin: `against` if `dr = m1 − m0 <= −0.02`, `with` if `>= +0.02`, else `flat`. `cv` = `LO` if `gq==1` else `REST`.

Cell helper (game-clustered SE with a binomial floor, so 100%-hit cells do not get SE ≈ 0):
```
def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $mu | (group_by(.gt)|map((map(f)|add) - (length*$mu))|map(.*.)|add|sqrt/$n) as $se | (map(.y)|add/$n) as $h | ([$se, (($h*(1-$h)+0.0025)/$n|sqrt)]|max) as $sf | {n:$n, g:(map(.gt)|unique|length), hit:($h*1000|round/10), r:($mu*1000|round/10), se:($sf*1000|round/10), z:($mu/$sf*100|round/100)} end;
```
P1 alone used the helper without the binomial floor, which is why its two 100%-hit cells print z 11.79 and 18.96; read them as n 22 and n 13 cells with no information.

P2: `l0 = lead1 + span` (minutes from first quote to tip); `lb0` le2h / 2_6h / gt6h, residual `y − m0`; `lb1` le60 / 60_120 / gt120 on the last quote, residual `y − m1`.

P3: NBA only. `nc` = `same` if `nws>0`, `opp` if `nw>0`, else `none` (includes games with no ESPN status coverage); `fresh` = `news_le60` if `an <= 60`.

Placed join `pl665.jsonl`:
```
cat R/CLA-665_scripts/c665.jsonl R/CLA-650_scripts/j650.jsonl | jq -c -n 'reduce inputs as $r ({G:{},R:[]}; if ($r|has("ticket")) then .R += [$r] else .G[$r.gt] = {gq:$r.gq, gmb:$r.gmb} end) | .G as $G | .R[] | {ticket, d, tk, sd, sport, cls, game, y, a, b, mid, p2, lead, prot, nq, age, mnow, m60, wnow} + ($G[.game] // {gq:0, gmb:null})' > R/CLA-665_scripts/pl665.jsonl
```
P4 filter: `gq>0 and b>=0.30 and mid!=null and lead!=null`, then `unique_by(.tk+.sd)`; phase `LIVE` if `lead<=0`; 60-minute steam `mnow − m60` at ±0.03; age bin 90 min. SE clustered by `game`.

P5 walk-forward: expanding window, test dates from Dec 10; offset per key = sum(y − m1)/(n + k), k = 50 (arm E: 200); clip [0.005, 0.995]; scored by Brier against m1. Arms: A `s+st`, B `s+cv+st`, C `s+cv`, D single LO×against cell.

As-of breadth `asof_gq.jsonl`:
```
jq -s -c 'map((.l|split(":")[0]) as $tk | {l, s, d, gt:($tk|split("-")[1]), tk:$tk, t0, t1}) | (group_by(.gt) | map({key:.[0].gt, value:(group_by(.tk) | map(map(.t0)|min) | sort)}) | from_entries) as $F | map(.t1 as $t | ($F[.gt]|bsearch($t)) as $i | . + {gma:(if $i < 0 then (-1 - $i) else $i + 1 end)}) | group_by(.s + .d) | map((map(.gma)|sort) as $v | ($v|length) as $n | map({l, gma, gqa:(if .gma < $v[($n/3|floor)] then 1 elif .gma < $v[(2*$n/3|floor)] then 2 else 3 end)})) | flatten | .[]' R/CLA-645_scripts/e645.jsonl > R/CLA-665_scripts/asof_gq.jsonl
```
`gma` = distinct tickers in the game whose first logged quote is at or before this leg's last pre-tip quote. P8 and P9 join it on `l` with `cat asof_gq.jsonl c665.jsonl | jq -s` and `has("gqa")` dispatch.

P7 harvest topic audit: join `stage_b_thread_tags` (`sps`) to `posts.jsonl` on `id`; lower-cased `title + selftext`; regexes
- steam `steam|line move|line movement|reverse line|sharp money|sharp action|sharp book|pinnacle`
- live `live bet|in-game|in game|in-play|live odds|halftime|live line|live model`
- news `injur|scratch|lineup news|late news|beat writer|questionable|ruled out`
- stale `stale|latency|delay|lag|seconds|api limit|websocket` (broad; over-matches)

high-signal = `alpha_score >= 12`; `hi_with_cm` = high-signal with at least one captured top comment. `none` = thread not mapped to a core sport.
