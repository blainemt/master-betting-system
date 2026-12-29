# CLA-654 scripts: topic A (modelling features) x live, sharp and news inputs

Run from any directory with absolute paths (`R=/workspace/master-betting/research/claude_architect/reports` below is shorthand only; shell variables were refused in this runner). Every pass is a read-only, inline `jq` program over JSON/JSONL extracts already on disk. No SQLite, no network, no orders, no RFQs. `python3` needed approval, so `cla654_modeling_live_gate.py` is a desk-checked prototype that was **not executed**. The jq stages are the reference implementation.

Holdout: every graded row is a game on or before Dec 26, 2026 (e645 covers Dec 3–26; the goalie file ends Dec 22). No Dec 27+ outcome was opened.

## Inputs (all built by earlier briefs)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs with first/last pre-tip ask, bid, cal_p `c`, model_p `mp`, model snapshot time `mg`, outcome `y` |
| `R/CLA-114_scripts/ev.jsonl` | 1,878 | ESPN NBA status events (`to`, ESPN stamp `d`, `tseen`, team `t`, ESPN game id `g`, prior-10 minutes `b10`) |
| `R/CLA-190_scripts/nhl_goalie_start_wf.jsonl` | 3,184 | Walk-forward No.1-goalie start probability `p`, realised `y` (No.1 started), per team-game, to Dec 22 |
| `R/CLA-628_scripts/res_d3_player_halftime.json` | n/a | Halftime H1-surprise persistence (quoted, not re-run) |

## Clock trap (found and fixed in this session)

`e645` `tip`, `t0`, `t1` are PT wall-clock strings parsed as UTC (true epoch − 28,800 s); `mg` was shifted onto the same clock by CLA-645. ESPN `ev.d`/`tseen` are true epoch. Example: game 401910087 has e645 tip 1796317200 and ev tip 1796346000. The first T3 pass compared them raw; it misplaced every event by 8 hours and produced two spurious leads (news-before-first YES +7.7 pp in H1, news-between NO +2.6 pp). The corrected program subtracts 28,800 from ESPN stamps. Both passes are counted in the ledger.

## Outputs

| File | What |
|---|---|
| `t1_dissent_x_steam.json` | T1: model dissent at first quote (mp0 − mid0, ±5 pts) × steam (mid1 − mid0, ±2c), hit vs last mid, all and mid1 ≥ 0.85 |
| `t1b_wf_dissent_blend.json` | T1b: walk-forward blend p = mid1 + β(mp1 − mid1), β from {0,.1,.2,.3,.5} on earlier dates, date-clustered SE |
| `t1c_model_above_first_quote.json` | T1c: model ≥ 5 pts above a tight first quote: hit vs first mid and first ask, by half |
| `j654_nba_news.jsonl` | 14,498 tight NBA legs joined to teammate Out events (b10 ≥ 20, `new`/`chg`, to `Out/OUT`), corrected clock |
| `t3_news_timing.json` | T3: news before first quote / between quotes / after last quote / none, by side and half |
| `t3b_model_fresh_vs_news.json` | T3b: model snapshot older vs newer than the latest pre-quote teammate news |
| `j654_nhl_goalie.jsonl` | 2,082 tight NHL points legs joined to the opponent's goalie-start row |
| `shadow_cla654_nba_dec03_26.jsonl` | 14,498 historical shadow rows in schema `cla654.modeling_live.leg.v1` (graded, research only) |
| `cla654_modeling_live_gate.py` | Prototype gate (not executed) |

## Programs (exact bodies as run; `jq` single-quoted inline)

T1 (cells):
```
jq -c -s '[.[] | select((.s=="nba" or .s=="nhl") and .y!=null and .a1!=null and .b1!=null and .a0!=null and .b0!=null and .mp0!=null and .mp1!=null) | ((.a0+.b0)/2) as $m0 | ((.a1+.b1)/2) as $m1 | select((.a1-.b1) <= 0.05 and $m1 >= 0.05 and $m1 <= 0.98) | {s, d, y, m0:$m0, m1:$m1, D0:(.mp0-$m0), D1:(.mp1-$m1), S:($m1-$m0), hi:($m1>=0.85)}] | . as $L | [ ["all","hi"][] as $band | ($L | map(select($band=="all" or .hi))) | map(. + {db:(if .D0 <= -0.05 then "mdl_below" elif .D0 >= 0.05 then "mdl_above" else "agree" end), sb:(if .S <= -0.02 then "down" elif .S >= 0.02 then "up" else "flat" end)}) | group_by([.db,.sb])[] | {band:$band, db:.[0].db, sb:.[0].sb, n:length, hit:..., m0:..., m1:..., gap_pp:(((map(.y-.m1)|add)/length)*1000|round/10), z:(((map(.y-.m1)|add) / ((map(.m1*(1-.m1))|add)|sqrt))*100|round/100)}]' R/CLA-645_scripts/e645.jsonl
```
(`...` = `((map(.FIELD)|add/length)*1000|round/1000)`.) The split-half variant adds `select(.D0 <= -0.05 and .S >= 0.02)` and `group_by(.d <= "2026-12-12")`.

T1b (walk-forward blend): expanding window over sorted dates, first 4 dates train only; per fold choose β minimising training Brier of `clip(m1 + β·D1, 0.005, 0.995)`; score test-date Brier difference against `m1`; date-clustered SE = sd(fold sums)·√folds / n. Body in session log; key line: `group_by(.d) as $G | [range(4; $G|length) as $k | ($G[0:$k]|add) as $tr | ($G[$k]) as $te | ([0,0.1,0.2,0.3,0.5] | map(. as $b | {b:$b, br:($tr|map(((.m1+$b*.D1)|clip) as $p | ($p-.y)*($p-.y))|add)}) | min_by(.br).b) as $bstar | $te[] | ...]`.

T3 join (corrected clock):
```
cat R/CLA-114_scripts/ev.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n '{"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"} as $map | reduce inputs as $r ({E:{},L:[]}; if ($r|has("tseen")) then (if ($r.to=="Out/OUT") and (($r.b10//0) >= 20) and ($r.ty=="new" or $r.ty=="chg") then .E[($r.g|tostring) + ":" + ($map[$r.t] // $r.t)] += [{t:(($r.d // $r.tseen) - 28800), nm:$r.nm}] else . end) elif ($r.s=="nba" and $r.y!=null and $r.a1!=null and $r.b1!=null and $r.a0!=null and $r.b0!=null) then .L += [$r] else . end) | . as $S | .L[] | . as $x | ($x.l|split("-")[2][0:3]) as $tm | ((($x.a1+$x.b1)/2)) as $m1 | select(($x.a1-$x.b1) <= 0.05 and $m1 >= 0.05 and $m1 <= 0.98) | ([($S.E[($x.g|tostring)+":"+$tm] // [])[] | select(.t < $x.tip)]) as $ev | {l:$x.l, d:$x.d, mk:$x.mk, side:($x.l|split(":")[1]), y:$x.y, m0:(($x.a0+$x.b0)/2), m1:$m1, a1:$x.a1, mp1:$x.mp1, mg1:$x.mg1, t0:$x.t0, t1:$x.t1, tip:$x.tip, nb:([$ev[]|select(.t <= $x.t0)]|length), nm:([$ev[]|select(.t > $x.t0 and .t <= $x.t1)]|length), na:([$ev[]|select(.t > $x.t1)]|length), lastnews:([$ev[].t]|max), lastnews_pre_t1:([$ev[]|select(.t <= $x.t1)|.t]|max)}' > R/CLA-654_scripts/j654_nba_news.jsonl
```

T2 join (NHL; Kalshi two-letter codes LA/NJ/SJ/TB map to LAK/NJD/SJS/TBL; Kalshi date token built from the goalie row date; player team = game-code half the player code starts with; opponent row = the other half):
```
cat R/CLA-190_scripts/nhl_goalie_start_wf.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n '{"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"} as $km | ["JAN",...,"DEC"] as $mo | reduce inputs as $r ({G:{},L:[]}; if ($r|has("gid")) then (($r.d[2:4] + $mo[($r.d[5:7]|tonumber)-1] + $r.d[8:10]) as $dt | .G[$dt + ":" + ($km[$r.t] // $r.t)] = $r) elif ($r.s=="nhl" and ...) then .L += [$r] else . end) | ... | {..., cls:(if $og.y==1 then "opp_n1" elif $og.p >= 0.5 then "opp_backup_surprise" else "opp_backup_expected" end)}' > R/CLA-654_scripts/j654_nhl_goalie.jsonl
```

Statistic used everywhere: `gap = mean(y − p)`, `z = Σ(y − p) / sqrt(Σ p(1 − p))` (leg-level binomial; not game-clustered, so treat |z| < 2.5 as noise).
