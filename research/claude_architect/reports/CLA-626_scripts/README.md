# CLA-626 scripts: tempo suppression and pace control, live and sharp-market integration

Everything here was computed with inline single-line `jq`. Python needed approval and was not run, so `tempo_live_gate.py` is a prototype that has **never been executed**. No SQLite database, parquet file or `-wal`/`-shm` file was opened. No game dated 2026-12-27 PT or later was used. Report: `../cla-626_live_and_sharp_market_integration_tempo_suppression_and_pace.md`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = this folder, `C` = `/workspace/master-betting/research/live_game/capture`.

## Files

| File | Rows | What |
|---|---:|---|
| `st626.jsonl` | 15,347 | NBA live states, Dec 9–26 PT capture files (`live_state_v1`): event, time, status, period, `sr` = **game** seconds remaining, score, `poss` = `poss_est_total`, FGA/FTA/TOV/fouls, last-play age, score mismatch |
| `ck626.jsonl` | 195 | Nearest state within 60 s of `sr` 2160 / 1440 / 720, joined to the DK close `ou`, regulation total `reg`, OT flag, as-of pace (`R/CLA-085_scripts/nba_feat.jsonl`) |
| `half626.json`, `hj626.json` | 107 / 72 | First halftime-table attempt (first P3 state; superseded by `ck626` because capture gaps put some first-P3 states in Q4) |
| `lq626.jsonl` | 7,470 | `R/CLA-075_scripts/kq_join.jsonl` NBA TOTAL rungs joined to `st626` at exactly `t - lag`, plus close |
| `nhl_shots626.jsonl` | 317 | NHL regulation shot attempts `[el, is_home, is_goal, is_on_goal]` from `data/raw/grading/espn_nhl_*.json`, Dec 27+ dropped |
| `res_mf_nba.json` | — | NBA pace persistence and market-free remaining-points OLS (box-sane filter) |
| `res_live_nba.json` | — | NBA in-game residual vs Kalshi mid; first-observation leg buckets |
| `res_nhl.json` | — | NHL market-free, attempt persistence, pregame pace vs DK open/move/residual |
| `res_live_nhl.json` | — | NHL in-game residual vs Kalshi mid |
| `results.json` | — | Every number quoted in the report, including the T1 NBA/NCAAB passes printed to the console |
| `tempo_live_gate.py` | — | Shadow gate prototype (schema `cla626.tempo_live.leg.v1`), not executed |

## Programs (as run)

Shared helpers pasted into several programs:
```
def st(a): (a|length) as $n | (a|add/$n) as $m | {n:$n, m:$m, sd: ((a|map(.-$m|.*.)|add)/($n-1)|sqrt)};
def cor(p): (p|map(.[0])) as $x | (p|map(.[1])) as $y | st($x) as $a | st($y) as $b | {n:$a.n, r: ((p|map((.[0]-$a.m)*(.[1]-$b.m))|add)/($a.n-1)/$a.sd/$b.sd), slope: ((p|map((.[0]-$a.m)*(.[1]-$b.m))|add)/($a.n-1)/$a.sd/$a.sd)} | . + {t: (.r*((.n-2)|sqrt)/((1-.r*.r)|sqrt))};
def ols2(R): two-regressor OLS on centred .a, .b → .y, game- or date-clustered sandwich over .g (full body in the report session; structure: 2x2 inverse $I, betas, U_g = sum x e per cluster, V = I M I)
def olsk(R; K): K-regressor OLS by Gauss-Jordan inverse, cluster sandwich over .g (used for the NCAAB control regression)
```

1. NBA live states (background, about 1 min):
```
cat C/2026-12-09.jsonl … C/2026-12-26.jsonl | jq -c -R 'fromjson? | select(.league == "nba" and (.status == "in" or .is_final == true)) | {e: .event_id, t: (.fetched_at[0:19] + "Z" | fromdateiso8601), st: .status, fin: .is_final, per: .period, sr: .sec_remaining, hs: .home_score, as: .away_score, tot: .total, poss: .poss_est_total, ph: .box.home.poss_est, pa: .box.away.poss_est, fga: ((.box.home.fga // 0) + (.box.away.fga // 0)), fta: ((.box.home.fta // 0) + (.box.away.fta // 0)), tov: ((.box.home.tov // 0) + (.box.away.tov // 0)), f: ((.box.home.fouls // 0) + (.box.away.fouls // 0)), age: .last_play_age_s, mm: .score_mismatch_sb_vs_pbp, su: .start_utc, h: .home_abbr, a: .away_abbr}' > S/st626.jsonl
```
(Dec 24 has no capture file. The list skips it.)

2. Checkpoints:
```
cat R/CLA-085_scripts/nba_feat.jsonl S/st626.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, S:{}}; if ($r|has("ou")) then .F[$r.id] = $r elif ($r.st == "in" and $r.poss != null) then .S[$r.e] += [[$r.sr, $r.tot, $r.poss, $r.age, $r.mm, $r.per, $r.t]] else . end) | .F as $F | .S | to_entries[] | .key as $e | $F[$e] as $f | select($f != null and $f.ou != null and $f.regtot != null) | .value as $v | (2160, 1440, 720) as $c | ($v | map(select(((.[0] - $c)|fabs) <= 60)) | min_by((.[0] - $c)|fabs)) as $s | select($s != null) | {e: $e, d: $f.d, c: $c, ou: $f.ou, reg: $f.regtot, ot: $f.ot, sr: $s[0], tot: $s[1], poss: $s[2], age: $s[3], mm: $s[4], t: $s[6], pe: (($f.H.pace + $f.A.pace)/2 - $f.lgp), fs: $f.fs, hs: $f.hs, as: $f.as}' > S/ck626.jsonl
```

3. Market-free NBA (`res_mf_nba.json`). Each row gets `el = 2880 - sr`, `nx = ou/1.1075*el/2880`, `a = (poss - nx)*1.1075`, `b = (tot - ou*el/2880) - a`, `y = (reg - tot) - ou*sr/2880`. Filter `0.85 <= tot/poss <= 1.35`, `|a| <= 22`, `mm != true`. Persistence pairs are `[(poss - nx), ((fp - poss) - (ou/1.1075 - nx))]`, with `fp` the final-state possessions on non-OT games. Then `ols2` by checkpoint and by date half.

4. Live NBA join and test:
```
cat R/CLA-085_scripts/nba_feat.jsonl S/st626.jsonl R/CLA-075_scripts/kq_join.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, S:{}, K:[]}; if ($r|has("ou")) then .F[$r.id] = {ou: $r.ou, reg: $r.regtot, ot: $r.ot, d: $r.d} elif ($r|has("poss")) then (if $r.poss != null then .S[$r.e + "_" + ($r.t|tostring)] = $r else . end) elif ($r.l == "nba" and $r.m == "TOTAL") then .K += [$r] else . end) | .F as $F | .S as $S | .K[] | . as $k | $S[$k.e + "_" + (($k.t - $k.lag)|tostring)] as $s | $F[$k.e] as $f | select($s != null and $f != null and $f.ou != null) | {e: $k.e, d: $f.d, t: $k.t, lag: $k.lag, tk: $k.tk, k: $k.k, ya: $k.ya, yb: $k.yb, na: $k.na, nb: $k.nb, yes: $k.yes, per: $s.per, sr: $s.sr, tot: $s.tot, poss: $s.poss, age: $s.age, mm: $s.mm, ou: $f.ou, ot: $f.ot}' > S/lq626.jsonl
```
The test keeps rows with `mm != true`, `120 <= sr <= 2280`, box-sane, and mid 3–97c. `y = yes - mid`, and `ols2` on `a`, `b` uses game-clustered SE. First observation per `tk + side` is taken for 85–97c side legs, with `dir = a` for YES and `-a` for NO.

5. NHL shots (background):
```
cat /workspace/master-betting/data/raw/grading/espn_nhl_*.json | jq -c '.header.competitions[0] as $c | (($c.date[0:16] + ":00Z" | fromdateiso8601) - 28800 | todate[0:10]) as $d | select("2026-12-27" > $d) | ($c.competitors | map({key: .homeAway, value: .team.id}) | from_entries) as $T | {e: .header.id, d: $d, hid: $T.home, aid: $T.away, S: [.plays[] | select(.period.number < 4) | select(.type.text == "Shot" or .type.text == "Missed" or .type.text == "Blocked" or .type.text == "Goal") | (.clock.displayValue | split(":") | map(tonumber)) as $cl | [((.period.number - 1) * 1200 + $cl[0]*60 + $cl[1]), (if .team.id == $T.home then 1 else 0 end), (if .type.text == "Goal" then 1 else 0 end), (if .type.text == "Shot" or .type.text == "Goal" then 1 else 0 end)]]}' > S/nhl_shots626.jsonl
```

6. NHL tests (`res_nhl.json`): `cat R/CLA-620_scripts/j620.jsonl R/CLA-620_scripts/gp620.jsonl S/nhl_shots626.jsonl | jq -c -n 'reduce inputs …'`, dispatching on `mc` / `g1` / `S`.
- As-of team attempt rates are built with `reduce` over `group_by(.d)` date groups. Features for a date are taken before that date's games update the state.
- Market-free: `y = (g2+g3) - 0.673*mc`, `a = p1 attempts - 36.88`, `b = p1 goals - 0.327*mc`.

7. NHL live (`res_live_nhl.json`): `l620` rows with `600 <= el <= 3600` and mid 3–97c. `z = (attempts with clock <= el - 111.67*el/3600)/sqrt(111.67*el/3600)`.

8. T1 NBA and NCAAB passes: printed to the console and copied into `results.json`.
- NBA filter: `.H.g >= 8 and .A.g >= 8`, with `pe = (H.pace+A.pace)/2 - lgp`, `mm = |H.pace - A.pace|`, `mv = ou - ouo`, `res = total - ou`.
- NCAAB filter: `lined and d1 and pace40 != null and tempo_h/a != lg_pace and day >= 2026-11-20`.
- NCAAB walk-forward: from each date ≥ Dec 1, earlier dates give the 2/3 mismatch cut and the high/rest rates of `res > -15` and `res < 15`, shrunk to the pool with weight 20. The Brier gain is summed by date; t = sum / sqrt(sum of squared date sums).

## Traps hit

- **Stale ESPN box.** Event 401910130 at end-Q3 had possessions 52 below the close-implied rate. Unfiltered, it produced Q3 → Q4 persistence r −0.65 (t −6.3). Always apply the points-per-possession sanity band before using `poss_est_total`.
- `sec_remaining` in `live_state_v1` is **game** seconds remaining (2880 at tip), not period seconds.
- The first P3 state is not always near the start of P3 (capture gaps), so pick the state nearest the checkpoint within 60 s.
- jq precedence: `A / B as $x | body` binds as `A / (B as $x | body)`. Wrap the division in parentheses before `as`. This failed twice here.
- jq: inside `map(select(.[0] <= .el))` the `.el` indexes the array element. Bind the outer row with `. as $q` first.
- `analysis_2027.jsonl` has a null `pace40` on its last row. Guard it before subtracting.
