# CLA-754 scripts: cross-sport transfer of CLA-725 leg rules

**What ran:** inline `jq` only (python3 needed approval in this runner). `lsr754_reread.py` is an **unexecuted** stdlib port of the rule logic. No SQLite DB, no `-wal`/`-shm`, no production file. Outcomes only for Pacific dates up to and including 2026-12-26; pool snapshots read for prices and starts only.

R = `/workspace/master-betting/research/claude_architect/reports`

## Extracts

| File | Rows | Built from |
|---|---:|---|
| `gl_grading.jsonl` | NBA + NHL 324 + NFL 90 (NFL rows not used; NFL comes from CLA-594) | `cat data/raw/grading/espn_*.json \| jq -c` (program P1) |
| `gl_nbasum.jsonl` | NBA summaries; with gl_grading, 655 NBA rows, 459 unique events | `cat data/raw/nba_v2/summary/*.json \| jq -c` (P1) |
| `gl_cfb.jsonl` | 260 | `data/raw/cfb/games.jsonl` (P2) |
| `gl754.jsonl` | 3,891 (NBA 447, NHL 317, NFL 802, NCAAB 2,065, NCAAF 260) | P3: unify + seal (`d < 2026-12-27`) + dedupe |
| `poolsnap754.jsonl` | 25,530 leg rows, 92 builds | `cat data/prewarm_pool/pool_2026*.json \| jq -c` (P0) |

## Programs (as run, one line each in the shell)

P0 poolsnap:
```
.generated_pt as $g | ($g[0:19] + "Z" | fromdateiso8601) as $gl | ($g[19:22] | tonumber) as $off | ($gl - $off*3600) as $gu | .legs[] | {gu: $gu, tk: (.ticker // .market_ticker), s: (.side // "yes"), sp: .sport, gk: .game_key, kind, prot: .protected, su: (if .start_utc then (.start_utc[0:19] + "Z" | fromdateiso8601) else null end), ss: .start_source, a: .side_ask, b: .side_bid, mp: .model_p, ps: .prob_source}
```

P1 ESPN pickcenter (NBA/NHL/NFL):
```
def am: if . == null then null else (tostring | if (ascii_downcase) == "even" then 100 else (tonumber? // null) end) end; def ln: if . == null then null else (tostring | gsub("[ou+]";"") | tonumber? // null) end; (.header.competitions[0]) as $c | ((.pickcenter // [])[0]) as $p | select($p != null and $p.moneyline != null) | {lg: (.header.league.abbreviation // .header.league.name), ev: .header.id, dt: $c.date, done: $c.status.type.completed, hs: ([$c.competitors[] | select(.homeAway=="home") | .score | tonumber?][0]), as: ([$c.competitors[] | select(.homeAway=="away") | .score | tonumber?][0]), mho: ($p.moneyline.home.open.odds|am), mhc: ($p.moneyline.home.close.odds|am), mao: ($p.moneyline.away.open.odds|am), mac: ($p.moneyline.away.close.odds|am), sho: ($p.pointSpread.home.open.line|ln), shc: ($p.pointSpread.home.close.line|ln), to: ($p.total.over.open.line|ln), tc: ($p.total.over.close.line|ln)}
```

P2 NCAAF games.jsonl:
```
select(.odds != null and (.odds|length) > 0) | .odds[0] as $o | ([.teams[] | select(.home == true)][0]) as $h | ([.teams[] | select(.home != true)][0]) as $a | {lg: "NCAAF", ev: (.event|tostring), dt: (.kickoff // .date), done: .completed, hs: $h.score, as: $a.score, mho: ($o.homeTeamOdds.open.moneyLine.american // null | tonumber?), mhc: ($o.homeTeamOdds.close.moneyLine.american // null | tonumber?), mao: ($o.awayTeamOdds.open.moneyLine.american // null | tonumber?), mac: ($o.awayTeamOdds.close.moneyLine.american // null | tonumber?), sho: ($o.homeTeamOdds.open.pointSpread.american // null | tonumber?), shc: ($o.homeTeamOdds.close.pointSpread.american // null | tonumber?), to: ($o.open.total.american // $o.open.total.alternateDisplayValue // null | tonumber?), tc: ($o.close.total.american // $o.close.total.alternateDisplayValue // null | tonumber?)}
```

P3 unify (input: `cat gl_grading.jsonl gl_nbasum.jsonl gl_cfb.jsonl ../CLA-044_scripts/analysis_2027.jsonl ../CLA-594_scripts/nfl_lines_v2.jsonl | jq -c -n`):
```
def ip: if . == null then null elif . < 0 then (0 - .)/((0 - .) + 100) else 100/(. + 100) end; def nv(h; a): if (h|ip) == null or (a|ip) == null then null else (h|ip)/((h|ip)+(a|ip)) end; [inputs | if has("ph_o") then (if .hs == null then empty else {sp: "NFL", ev: .ev, d: .gday, hs, as, pho: .ph_o, phc: .ph_c, sho: .sp_o, shc: .sp_c, to: .tl_o, tc: .tl_c, src: "oddsapi_snap"} end) elif has("p_fav_open") then (if .lined != true or .ph_open == null then empty else {sp: "NCAAB", ev: .id, d: .day, hs: .sh, as: .sa, pho: .ph_open, phc: .ph_prop, sho: .sp_h_open, shc: .spread, to: .tot_open, tc: .ou, src: "dk_espn"} end) elif .lg == "NFL" then empty else {sp: .lg, ev: .ev, d: ((.dt[0:16] + ":00Z" | fromdateiso8601) - 28800 | todate | .[0:10]), hs, as, pho: nv(.mho; .mao), phc: nv(.mhc; .mac), sho, shc, to, tc, src: "dk_espn"} end] | map(select(.d < "2026-12-27" and .hs != null and .as != null and .pho != null and .phc != null)) | group_by(.sp + "|" + (.ev|tostring)) | map(.[0]) | .[]
```

A1 moneyline move buckets (report §3.1), `jq -s -c` on gl754:
```
def r3: . * 1000 | round / 1000; def bk: if . <= -0.05 then "a_dn5" elif . <= -0.02 then "b_dn2" elif . < 0.02 then "c_flat" elif . < 0.05 then "d_up2" else "e_up5" end; map(select(.hs != .as) | (if .phc >= 0.5 then {pc: .phc, po: .pho, y: (if .hs > .as then 1 else 0 end)} else {pc: (1 - .phc), po: (1 - .pho), y: (if .as > .hs then 1 else 0 end)} end) + {sp, d}) | map(select(.pc >= 0.70 or .po >= 0.70) | . + {m: (.pc - .po)} | . + {b: (.m|bk)}) | group_by(.sp) | map(. as $S | {sp: $S[0].sp, n: ($S|length), cells: ($S | group_by(.b) | map(length as $n | (map(.y)|add/$n) as $h | {b: .[0].b, n: $n, hit: ($h|r3), po: (map(.po)|add/$n|r3), pc: (map(.pc)|add/$n|r3), h_po: (($h - (map(.po)|add/$n))*100|r3), h_pc: (($h - (map(.pc)|add/$n))*100|r3), se: (($h*(1-$h)/$n)|sqrt*100|r3), bro: (map(pow(.y - .po;2))|add/$n|. * 10000|round/10000), brc: (map(pow(.y - .pc;2))|add/$n|. * 10000|round/10000)}))})
```
The pooled version wraps the same cell code over `[(., map(select(.sp != "NFL")))]`.

A2 walk-forward β (report §3.2): expanding window per sport; scoring starts at index floor(0.3 × number of dates); β = Σ(po−pc)(y−pc) / Σ(po−pc)² on earlier dates (0 when no training rows); p = clamp(pc + β(po−pc), 0.005, 0.995). Full program is the one in the session log with `add // 0` guards.

A3 total/margin β (report §3.2): OLS with intercept of (hs+as−tc) on (tc−to) and of (hs−as+shc) on (sho−shc), per sport.

A4 tail anchor (report §3.3): σ = {NBA 17.67, NCAAB 16.86, NCAAF 14.9, NFL 12.94, NHL 2.45} (close-residual SD from A3); move bucket ±1.5 pts (NHL ±0.5); rates of T > tc + kσ and T > to + kσ for k = 1, 1.5, and T < line − σ. A4b splits each sport at its median date.

A5 volatility (report §3.4): z = (T − tc)/σ; SD and share |z| > 1.5 for moved vs flat.

K1/K2 pool drift (report §3.5): pregame rows with `ss == "odds_api_commence"`, grouped by `tk|s`; first and last listed build ≥ 1 h apart; K2 adds `dropped` = some build exists after the leg last appeared and more than 30 min before start.

N1 NFL path (report §3.6) on `../CLA-594_scripts/nfl_lines_v2.jsonl`: for h in 48, 24, 12, 8, 3, 1, take the path point with the smallest hours-to-kick ≥ h and compare its total/spread with the last point.

## Check values

- gl754 per-sport n: NBA 447, NCAAB 2,065, NCAAF 260, NFL 802, NHL 317; max d 2026-12-26.
- A1 pooled up ≥ 5: n 328, hit − open +17.577, hit − close +3.238.
- A4 pooled 1.5σ over, risers: close-anchored 75/984, open-anchored 116/984.
- A5 moved SD 1.003 (n 2,228), flat 0.997 (n 1,663).
- K1 NBA *PROT: n 497, still 5c+ wide 30.916% of 262.
- N1 T−8 h total moved ≥ 1 pt: 31.227% of 823.
