# CLA-612 scripts

Everything here was computed with inline `jq`. Python was not run: `crew_live_gate.py` is a prototype that has not been executed. No SQLite database, parquet file or `-wal`/`-shm` file was opened. Inputs are earlier extracts in `research/claude_architect/reports/` plus `research/live_game/capture/2026-12-09..14.jsonl`. Every input is dated before Dec 27, 2026 (holdout sealed).

## Files

| File | Rows | What |
|---|---:|---|
| `st_nba.jsonl` | 4,971 | NBA in-play states, Dec 9–14 (event, time, period, sec_remaining, combined box fouls and FTA, score, last-play age) |
| `live_nba_tot.jsonl` | 7,470 | CLA-075 `kq_join.jsonl` NBA TOTAL rungs joined exactly to the state row (`t - lag`) |
| `live_nba_feat.jsonl` | 5,015 | Q2–Q4 rows with 300 < sec_remaining < 2280, plus `wx`/`tx` (Poisson z of fouls/FTA vs the in-sample rate), `m` mid, `r` = outcome − mid |
| `crew_fetch_lead.jsonl` | 176 | Minutes from crew fetch to tip (NBA, NHL) |
| `results.json` | — | All numbers quoted in the report |
| `crew_live_gate.py` | — | Shadow gate prototype (schema `cla612.crew_live.leg.v1`), not executed |

## Programs (paste inline; run from `research/claude_architect/reports`)

T1 NBA crew vs DraftKings move:
```
cat CLA-427_scripts/gt.jsonl CLA-113_scripts/games_nba.jsonl | jq -s -c 'def st(a): (a|length) as $n | (a|add/$n) as $m | {n:$n, m:$m, sd: ((a|map(.-$m|.*.)|add)/($n-1)|sqrt)}; def cor(p): (p|map(.[0])) as $x | (p|map(.[1])) as $y | st($x) as $a | st($y) as $b | {n:$a.n, r: ((p|map((.[0]-$a.m)*(.[1]-$b.m))|add)/($a.n-1)/$a.sd/$b.sd), slope: ((p|map((.[0]-$a.m)*(.[1]-$b.m))|add)/($a.n-1)/$a.sd/$a.sd)} | . + {z: (.r*((.n-2)|sqrt)/((1-.r*.r)|sqrt))}; (map(select(has("z") and .z != null)) | map({key:(.sp+"|"+.gid), value:.z}) | from_entries) as $Z | [ .[] | select(has("tc") and .tc != null and .to != null) | . as $g | ($Z[($g.sp|ascii_downcase)+"|"+$g.g]) as $z | select($z != null) | {sp:$g.sp, z:$z, mv:($g.tc-$g.to), res:($g.ft-$g.tc), reso:($g.ft-$g.to)} ] | group_by(.sp) | map({sp:.[0].sp, z_mv: cor(map([.z,.mv])), z_res: cor(map([.z,.res])), z_reso: cor(map([.z,.reso]))})'
```
NHL could not be joined: `games_nhl.jsonl` uses ESPN ids with open = close (`src: espn_last`), and `gt.jsonl` uses NHL ids.

T1 NCAAB with team-style control: same `st`/`cor` helpers, plus `ols`. Inputs: `cat CLA-238_scripts/crew_ncaab.jsonl CLA-113_scripts/games_ncaab.jsonl CLA-344_scripts/g344.jsonl`. Crew z is demeaned within each date. It is residualised on `w = xh + xa`, the CLA-344 expected whistle (team style). The full body is the last NCAAB command in the session log. Its structure: build `$Z` keyed by gid and `$W` keyed by id; join to games; demean within date; `ols(w → zc)`; correlate the residual with move and residuals; split by `conf` and by date ≥ 2026-12-05.

T2 crew fetch lead:
```
jq -c 'select(.sp != "ncaab") | {sp, lead: ((((.tip[0:16] + ":00Z") | fromdateiso8601) - ((.fa[0:19] + "Z") | fromdateiso8601)) / 60 | floor), h: .fa[11:13]}' CLA-238_scripts/pregame_crews.jsonl
```
Both stamps carry −08:00, so treating both as Z is safe.

T3 live states and join:
```
cat /workspace/master-betting/research/live_game/capture/2026-12-09.jsonl ... 2026-12-14.jsonl | jq -c -R 'fromjson? | select(.league == "nba" and .status == "in" and .box != null) | {e: .event_id, t: (.fetched_at[0:19] + "Z" | fromdateiso8601), per: .period, sr: .sec_remaining, f: ((.box.home.fouls // 0) + (.box.away.fouls // 0)), fta: ((.box.home.fta // 0) + (.box.away.fta // 0)), tot: .total, age: .last_play_age_s}' > CLA-612_scripts/st_nba.jsonl
cat CLA-612_scripts/st_nba.jsonl CLA-075_scripts/kq_join.jsonl | jq -c -n 'reduce inputs as $r ({S:{}, K:[]}; if ($r|has("fta")) then .S[$r.e + "_" + ($r.t|tostring)] = $r elif ($r.l == "nba" and $r.m == "TOTAL") then .K += [$r] else . end) | .S as $S | .K[] | . as $k | $S[$k.e + "_" + (($k.t - $k.lag)|tostring)] as $s | select($s != null) | {e, t, tk, k, ya, yb, na, nb, per, sr, tot: ($k.hs + $k.as), yes, f: $s.f, fta: $s.fta}' > CLA-612_scripts/live_nba_tot.jsonl
```
Feature and slope programs: see the report, §3.3. Slopes are pooled OLS of `r` on `wx`/`tx`. The SE is clustered by game: sqrt(Σ_g (Σ_i x_i e_i)²)/Sxx.

## Traps hit

- A `jq -s` command with no file argument waits on stdin until it times out (the first T3 run hung for over 2 minutes). Always pass the file.
- `.[length/4|floor]` inside an array index silently returned an empty result in one compound program. Compute quantiles with explicit parentheses `.[(length/4)|floor]`.
- `tk[10:17]` does not extract the Kalshi date token, because `KXNBATOTAL-` is 11 characters long. Use `capture("-(?<d>26DEC[0-9]+)")`.
