# CLA-646 scripts and extracts

Report: `../cla-646_live_and_sharp_market_integration_source_status.md`.

All analysis was run with jq (python3 is refused in the parallel-worker shell). `cla646_source_status.py` is a
prototype that has **not been executed**. No SQLite database was opened. No production code was changed.

## Files

| File | Rows | What it holds |
|---|---|---|
| `pool_legs.jsonl` | 24,577 | One row per leg per prewarm pool snapshot (88 snapshots, Dec 26 19:19 PT to Dec 28 04:31 PT; 1,641 unique ticker:side). Fields: `f` file, `g` generated_pt, `t` ticker, `sp`, `k` kind, `lt` leg_type, `ph` phase, `su` start_utc, `src` prob_source, `ss` sharp_source, `sa` sharp_age_min, `sb` sharp_books, `st` sharp_tier, `spp` sharp_p, `inj` injury_status, `ask`, `bid`, `bp` best_p, `mp` market_implied_p, `side`, `pl` player, `prot`. Decision-time metadata only: **no Dec 27+ results were opened.** |
| `nba_out_events.jsonl` | 420 | NBA ESPN Out/Doubtful "news events" built from `CLA-300_scripts/espn_labels.jsonl`: first row of each Out/Doubtful run (previous row a different tier, or a gap of more than 36 h). `e` = news time (ESPN note time if within 24 h before the snapshot, else snapshot time); `snap` = first snapshot showing it; `run_end` = last consecutive Out/Doubtful row. |
| `nba_news_abs.jsonl` | 11,364 | NBA tracker legs (Dec 3–26, from `CLA-209_scripts/asof.jsonl`, row in force at tip − 60) with teammate-news class: `none` (no fresh teammate event), `absorbed` (leg's last Kalshi quote change at or after the newest teammate news time), `unabsorbed` (quote not changed since the news). Fields: `mid` (CLA-470 anchor), `w` width in cents, `qt` quote change time, `D` decision time, `nt` teammate events, `lag_q` minutes from news to quote change, `y` hit (1/0). |

## Programs (run from `research/claude_architect/reports/`)

P1 — pool extract (inputs must be listed explicitly; shell globs are refused):

```
cd data/prewarm_pool && jq -c 'input_filename as $f | .generated_pt as $g | .legs[] | {f:$f, g:$g, t:.ticker, sp:.sport, k:.kind, lt:.leg_type, ph:.phase, su:.start_utc, src:.prob_source, ss:.sharp_source, sa:.sharp_age_min, sb:.sharp_books, st:.sharp_tier, spp:.sharp_p, inj:.injury_status, ask:.side_ask, bid:.side_bid, bp:.best_p, mp:.market_implied_p, side:.side, pl:.player, prot:.protected}' pool_20261226T1919.json ... pool_20261228T0431.json > .../CLA-646_scripts/pool_legs.jsonl
```

P2 — Odds API timestamp semantics (cache mtime 1798461067 = Dec 28 04:31:07 PT):

```
jq -c 'input_filename as $f | [.[] | .commence_time as $c | .bookmakers[] | .key as $b | .markets[] | {b:$b, m:.key, age:((1798461067 - (.last_update|fromdateiso8601))/60), tip:((($c|fromdateiso8601) - 1798461067)/60)}] | {f:($f|split("/")|last), n:length, pin:(map(select(.b=="pinnacle"))|length), med:(map(.age)|sort|.[length/2|floor]), p90:(map(.age)|sort|.[(length*0.9)|floor]), max:(map(.age)|max), gt10:(map(select(.age>10))|length), tipmin:(map(.tip)|min)}' data/prewarm_pool/odds_cache/game_nba.json data/prewarm_pool/odds_cache/game_nfl.json data/prewarm_pool/odds_cache/game_nhl.json data/prewarm_pool/odds_cache/game_ncaaf.json
```

P3 — gate firing rates in pools (`rows_by_sport`): the program in the report §3.2; flags
`f_phase` (live or start passed), `f_one` (bid < 0.30), `f_wide` (width > 5¢), `f_inj` (NBA DTD/Q, NFL Q/Active),
`f_der` (sharp_source matches `ml_margin|derived|normal_shift`), `f_age20/60` (sharp_age_min), `f_nomodel`,
`f_prot96` (protected YES with ask < 0.96), `f_noinj` (prop with null injury_status).

P4 — sharp-vs-Kalshi disagreement by derivation class and by phase: `dis = (sharp_p − (ask+bid)/2)·100`.

P5 — news events (`nba_out_events.jsonl`):

```
jq -s -c 'map(select(.sport=="nba")) | group_by(.team+"|"+.key) | map(sort_by(.ts) | . as $r | [range(0;length)] | map(. as $i | $r[$i] as $x | select(($x.tier=="OUT" or $x.tier=="DOUBTFUL") and ($i==0 or (($r[$i-1].tier!="OUT" and $r[$i-1].tier!="DOUBTFUL") or ($x.ts - $r[$i-1].ts) > 129600))) | {team:$x.team, key:$x.key, name:$x.name, tier:$x.tier, snap:$x.ts, first_row:($i==0), e:(if ($x.note_t!=null and $x.note_t <= $x.ts and $x.note_t >= ($x.ts-86400)) then $x.note_t else $x.ts end), prev_tier:(if $i>0 then $r[$i-1].tier else null end), run_end:([$r[$i:][] ] | (reduce .[] as $y ({go:true,last:$x.ts}; if .go and ($y.tier=="OUT" or $y.tier=="DOUBTFUL") then .last=$y.ts else .go=false end)) | .last)})) | flatten | .[]' CLA-300_scripts/espn_labels.jsonl > CLA-646_scripts/nba_out_events.jsonl
```

P6 — absorption join (`nba_news_abs.jsonl`; `--slurpfile` is refused, so events and legs share one stream):

```
cat CLA-646_scripts/nba_out_events.jsonl CLA-209_scripts/asof.jsonl | jq -n -c 'reduce inputs as $r ({E:{},L:[]}; if $r.snap then .E[$r.team] += [$r] elif ($r.s=="nba" and $r.p1!=null) then .L += [$r] else . end) | .E as $E | .L[] | (.l|split(":")[0]|split("-")) as $p | ($p[1]) as $tok | ($p[2][0:3]) as $tm | ($p[2][3:]|sub("[0-9]+$";"")) as $self | (.tip-3600) as $D | [ ($E[$tm] // [])[] | . as $x | select($x.e <= $D and $x.e >= ($D-86400) and $x.run_end >= ($D-21600) and (($self|startswith($x.key))|not)) ] as $tev | (if .p1.b >= 0.30 then (.p1.a+.p1.b)/2 else .p1.a end) as $m | {l, d, tok:$tok, tm:$tm, sd, m:.m, y, mid:$m, w:((.p1.a-.p1.b)*100|round), qt:.p1.t, D:$D, nt:($tev|length), emax:(if ($tev|length)>0 then ($tev|map(.e)|max) else null end), lag_q:(if ($tev|length)>0 then ((.p1.t - ($tev|map(.e)|max))/60|round) else null end), cls:(if ($tev|length)==0 then "none" elif .p1.t >= ($tev|map(.e)|max) then "absorbed" else "unabsorbed" end)}' > CLA-646_scripts/nba_news_abs.jsonl
```

P7 — cell statistics (game-clustered SE = sqrt(Σ_game (Σ residual)²)/n; residual = y − mid):

```
jq -s -c 'def st: {n:length, g:(map(.tok)|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mid)|add)/length*1000|round/10), d:(((map(.y-.mid)|add)/length)*1000|round/10), se:((group_by(.tok)|map((map(.y-.mid)|add))|map(.*.)|add|sqrt)/length*1000|round/10), bri:((map((.y-.mid)*(.y-.mid))|add)/length)}; map(select(.w<=5)) | group_by(.cls+"|"+.sd) | map({k:(.[0].cls+"|"+.[0].sd)}+st)' CLA-646_scripts/nba_news_abs.jsonl
```

Variants: `select(.mid>=0.80 and .mid<=0.99)`, `.mid>=0.90`, date thirds (≤ Dec 10, ≤ Dec 18, later), change age
`(.D-.qt)/60` buckets 60/240/720, by market `.m`, single vs multiple teammate events.

P8 — walk-forward offset (prior dates only, at least 3 prior dates; `p = clip(mid + b_D, 0.01, 0.995)`;
ΔBrier = mean[(y−p)² − (y−mid)²], game-clustered SE): see the report §4.4 for the program.
