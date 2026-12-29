# CLA-593 scripts: live and sharp-market integration, catchable target rate (NFL-03)

Run on 2026-12-28 (04:25–04:50 PT) as a Claude Architect parallel worker. Everything ran as inline `jq`. Python was refused, so `live_catch_gate.py` and `test_live_catch_gate.py` are **unexecuted**; run the tests first.

Paths: `R=/workspace/master-betting/research/claude_architect/reports`, `S=$R/CLA-593_scripts`. Write the paths in full in redirects; the runner refuses `$VAR` in redirect targets.

## Files

| File | Rows | Built by |
|---|---:|---|
| `plays_pre27.jsonl` | 5,077 | R1 + R1b: classified pass plays with `per`, `clk`, `wc`, `hs`, `as`, `yds`, `home`, `away`; 81 games with first play before 2026-12-27T08:00Z |
| `rg_half.jsonl` | 1,282 | R2: receiver-game H1/H2 `t/c/y/u`, team context `tm_` {q1, q2, qchg, tt1, tt2, tu1, tu2, mg1}, CLA-129 pregame `rec` / `recy` {pid, k, p2, x, vol4, fav, mu} (561 WR/TE joined) |
| `ht_legs.jsonl` | 1,088 | R4: walk-forward halftime legs, splits S = 12 and S = 13, with `st` (won_h1 / lost_h1 / open), `need`, `lp` {b0, b1, c} |
| `live_catch_gate.py` | — | Prototype (S1–S5, ST1–ST3, N1–N4, G-LIVE-REC-1, shadow writer, parquet loader) |
| `test_live_catch_gate.py` | — | 13 tests; golden values from R9 |

**Holdout.** R1 first wrote `plays_q.jsonl` over all 89 summaries. R1b dropped the 8 games kicking off Dec 27 PT or later, and the unfiltered file was deleted before any aggregate ran. Only their kickoff times were seen.

## Programs

### R1. Play table (all summaries; then R1b filters)
```
cat /workspace/master-betting/data/raw/grading/espn_nfl_*.json | jq -c '<CLA-219 P1 classifier> ... (.header.id) as $id | (.header.week) as $wk | (.header.competitions[0].competitors | map({key: .homeAway, value: (.team.abbreviation | fix)}) | from_entries) as $HA | .drives.previous[]? | ((.team.abbreviation) | fix) as $tm | .plays[]? | select(.text != null) | . as $p | cls(.text) | select(. != null) | {id: $id, wk: $wk, tm: $tm, home: $HA.home, away: $HA.away, per: $p.period.number, clk: $p.clock.displayValue, wc: $p.wallclock, hs: $p.homeScore, as: $p.awayScore, yds: (if .cls == "CMP" then $p.statYardage else 0 end), q, r, dep, cls}' > .../plays_q.jsonl
```
The `cls` and `nm` definitions are character for character those of `CLA-219_scripts/README.md` P1, plus `def fix: if . == "WSH" then "WAS" elif . == "LAR" then "LA" else . end;`.

### R1b. Holdout filter
```
jq -s -c 'group_by(.id) | map(select((map(.wc)|min) < "2026-12-27T08:00:00Z")) | .[][]' .../plays_q.jsonl > .../plays_pre27.jsonl
rm .../plays_q.jsonl
```

### R2. Receiver half table joined to CLA-129 pregame rows
```
grep '"s":2026' $R/CLA-129_scripts/j3.jsonl | cat $S/plays_pre27.jsonl - | jq -s -c 'def sn: (split(" ")) as $p | ($p[0][0:1] + "." + ($p[1:] | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not)) | join(""))); def sm(f): map(f) | add // 0; (map(select(.mk != null))) as $J | (reduce $J[] as $j ({}; .[($j.w|tostring) + "|" + $j.tm + "|" + ($j.nm | sn) + "|" + $j.mk] = {pid: $j.pid, k: $j.k, p2: $j.p2, x: $j.x, vol4: $j.vol4, fav: $j.fav, mu: $j.mu})) as $JX | (map(select(.cls != null))) as $P | ($P | group_by([.id, .tm]) | map(. as $g | ($g | map(select(.per <= 2))) as $a | ($g | map(select(.per >= 3))) as $b | ($a | map(select(.q != null)) | group_by(.q) | max_by(length) | .[0].q) as $q1 | ($b | map(select(.q != null)) | group_by(.q) | max_by(length) | .[0].q) as $q2 | ($a | max_by([.per, (.clk|split(":")|map(tonumber)|(0 - (.[0]*60+.[1])))])) as $last | {key: ($g[0].id + "|" + $g[0].tm), value: {q1: $q1, q2: $q2, qchg: ($q1 != null and $q2 != null and $q1 != $q2), tt1: ($a | map(select(.r != null)) | length), tt2: ($b | map(select(.r != null)) | length), tu1: ($a | map(select(.cls == "CLEAN" or .cls == "HIT")) | length), tu2: ($b | map(select(.cls == "CLEAN" or .cls == "HIT")) | length), mg1: (if $last == null then null elif $g[0].tm == $g[0].home then ($last.hs - $last.as) else ($last.as - $last.hs) end)}}) | from_entries) as $TM | $P | map(select(.r != null)) | group_by([.id, .tm, .r]) | .[] | . as $g | ($g | map(select(.per <= 2))) as $a | ($g | map(select(.per >= 3))) as $b | (($g[0].wk|tostring) + "|" + $g[0].tm + "|" + $g[0].r) as $k | {id: $g[0].id, wk: $g[0].wk, tm: $g[0].tm, r: $g[0].r, t1: ($a|length), c1: ($a | map(select(.cls=="CMP")) | length), y1: ($a | sm(.yds)), u1: ($a | map(select(.cls == "CLEAN" or .cls == "HIT")) | length), t2: ($b|length), c2: ($b | map(select(.cls=="CMP")) | length), y2: ($b | sm(.yds)), u2: ($b | map(select(.cls == "CLEAN" or .cls == "HIT")) | length), tm_: $TM[$g[0].id + "|" + $g[0].tm], rec: $JX[$k + "|rec"], recy: $JX[$k + "|recy"]}' > .../rg_half.jsonl
```
Check: 561 rows joined to both markets; receptions match the box on 556; yards match exactly on 524 and within 3 on 528; 162 team-games; 3 team-games with `qchg`.

### R3. Within-game persistence (§4.1)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def corr: (length) as $n | (map(.[0]) | add / $n) as $mx | (map(.[1]) | add / $n) as $my | ((map((.[0] - $mx) * (.[1] - $my)) | add) / (((map((.[0] - $mx) * (.[0] - $mx)) | add) * (map((.[1] - $my) * (.[1] - $my)) | add)) | sqrt)) as $r | {n: $n, r: ($r | r3), se: ((1 - $r * $r) / (($n - 2) | sqrt) | r3)}; (map(.tm_ + {k: (.id + .tm)}) | unique_by(.k)) as $T | {team_unc_share: ($T | map(select(.tt1 >= 10 and .tt2 >= 10)) | map([(.tu1 / .tt1), (.tu2 / .tt2)]) | corr), team_targets: ($T | map([.tt1, .tt2]) | corr), rcv_unc_share_t4: (map(select(.t1 >= 4 and .t2 >= 4)) | map([(.u1 / .t1), (.u2 / .t2)]) | corr), rcv_catch_rate_t4: (map(select(.t1 >= 4 and .t2 >= 4)) | map([(.c1 / .t1), (.c2 / .t2)]) | corr), rcv_tshare: (map(select(.tm_.tt1 >= 8 and .tm_.tt2 >= 8 and .rec != null)) | map([(.t1 / .tm_.tt1), (.t2 / .tm_.tt2)]) | corr), rcv_tgt: (map(select(.rec != null)) | map([.t1, .t2]) | corr), rcv_rec: (map(select(.rec != null)) | map([.c1, .c2]) | corr), rcv_yds: (map(select(.rec != null)) | map([.y1, .y2]) | corr), lg_unc_h1: (($T | map(.tu1) | add) / ($T | map(.tt1) | add) | r3), lg_unc_h2: (($T | map(.tu2) | add) / ($T | map(.tt2) | add) | r3), resid_c2_on_unc: (map(select(.t2 >= 3 and .t1 >= 3)) | map([(.u1 / .t1), (.c2 / .t2)]) | corr), team_u1_vs_rcv_c2rate: (map(select(.t2 >= 3 and .tm_.tt1 >= 10)) | map([(.tm_.tu1 / .tm_.tt1), (.c2 / .t2)]) | corr)}' $S/rg_half.jsonl
```

### R4. Walk-forward halftime legs (pass 1, writes `ht_legs.jsonl`)
Helpers: `gj` (Gauss-Jordan), `ols`, `dot`, `ptail` (Poisson tail), `feats` (b0 / b1 / c design rows), `tgt`, `legs` (pregame 85%+ YES highest rung, NO lowest rung index ≥ 2 at `p2 ≤ 0.15`). Then for `$S` in (12, 13) and `$m` in (rec, recy): fit on `wk < $S` and score `wk ≥ $S`. Receptions use a Poisson tail; yards use the empirical (y2 + 5)/(fit + 5) ratio distribution of the fit set. NO legs flip at the end with `map_values(1 - .)`. The full one-line program is in the session log. Note: the first single-pass version failed with jq `INVALID_CHARACTER` (the CLA-113 trap again); splitting into a pass that writes legs and a pass that aggregates them ran.

### R5. Aggregate (§4.3)
```
jq -s -c 'def r4: (. * 10000 | round / 10000); def cse(f): (length) as $N | (map(f) | add / $N) as $m | (group_by(.id) | map([length, (map(f) | add)])) as $G | ($G | length) as $C | [($m | r4), (((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1)) | sqrt) / $N | r4)]; def bs(f): map((f - .y) * (f - .y)) | add / length | r4; group_by([.S, .m, .side]) | map(. as $L | ($L | map(select(.st == "open"))) as $O | {S: $L[0].S, m: $L[0].m, side: $L[0].side, coef_b1: ($L[0].coef | map(r4)), coef_c: ($L[0].coefc | map(r4)), n: ($L | length), games: ($L | map(.id) | unique | length), pre: ($L | map(.pp) | add / length | r4), hit_all: ($L | map(.y) | add / length | r4), won_h1: ($L | map(select(.st == "won_h1")) | length), lost_h1: ($L | map(select(.st == "lost_h1")) | length), open_n: ($O | length), open_g: ($O | map(.id) | unique | length), open_hit: ($O | map(.y) | add / length | r4), open_pre: ($O | map(.pp) | add / length | r4), open_b0: ($O | map(.lp.b0) | add / length | r4), open_b1: ($O | map(.lp.b1) | add / length | r4), open_c: ($O | map(.lp.c) | add / length | r4), br: {pre: ($O | bs(.pp)), b0: ($O | bs(.lp.b0)), b1: ($O | bs(.lp.b1)), c: ($O | bs(.lp.c))}, d_pre_b1: ($O | cse(((.pp - .y) * (.pp - .y)) - ((.lp.b1 - .y) * (.lp.b1 - .y)))), d_b0_b1: ($O | cse(((.lp.b0 - .y) * (.lp.b0 - .y)) - ((.lp.b1 - .y) * (.lp.b1 - .y)))), d_c_b1: ($O | cse(((.lp.c - .y) * (.lp.c - .y)) - ((.lp.b1 - .y) * (.lp.b1 - .y))))}) | .[]' $S/ht_legs.jsonl
```

### R6. Calibration, need and H1-target tables (§4.4)
Bands on `.lp.b1` (< 0.60, 0.60–0.80, 0.80–0.90, 0.90–0.95, ≥ 0.95) for `S == 12` open legs, then YES legs by `need`. H1-target bands use `rg_half.jsonl`, weeks ≥ 12, receptions floors not cleared at H1.

### R7. Real placed receiving legs (§4.5)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); map(select(.cls == "pass_rec" and .d < 261227 and .ask != null and (.o == "hit" or .o == "miss") and .timing != "UNK")) | map(. + {y: (if .o == "hit" then 1 else 0 end), pg: (.g + "|" + (.unit // ""))}) | group_by([.timing, .s]) | map(. as $L | ($L | length) as $N | ($L | map(.y - .ask) | add / $N) as $m | ($L | group_by(.pg) | map([length, (map(.y - .ask) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {k: [$L[0].timing, $L[0].s], n: $N, pg: $C, hit: ($L | map(.y) | add / $N | r3), ask: ($L | map(.ask) | add / $N | r3), gap: ($m | r3), se: ($se | r3), t: ($m / $se * 100 | round / 100), brier_ask: ($L | map((.ask - .y) * (.ask - .y)) | add / $N | r3)}) | .[]' $R/CLA-407_scripts/dec_nfl_legs_v2.jsonl
```

### R8. NFL Odds API snapshot timing from parquet footers (§4.6)
```
strings -n 3 /workspace/master-betting/data/odds_api_historical/event_odds/sport=nfl/kind=close/*.parquet | tr '\n' ' ' | grep -o -E "requested_date [^ ]+ [^ ]+ |commence_time [^ ]+ [^ ]+ " | tr '\n' '|' | jq -R -c '<pair requested_date with the next commence_time; minutes between>'
```
Close: 22 pairs, lead 1 / 1 / 3 / 4 / 6 min (min, q1, median, q3, max). Open: 22 pairs, lead 11.9 / 95.9 / 96 / 96 / 96 h. File counts: open 22, close 27, close_alts 801.

### R10. ITT move × walk-forward receiving legs, 2023 (§4.7)
```
cat $R/CLA-591_scripts/glx.jsonl $R/CLA-314_scripts/legs.jsonl | jq -s -c 'def r4: (. * 10000 | round / 10000); (reduce (.[] | select(.itt_nv != null and .rg == null)) as $x ({}; .[$x.g + "|" + $x.tm] = $x)) as $X | map(select(.rg != null) | . as $l | $X[$l.g + "|" + $l.tm] as $x | select($x != null) | . + {mv: $x.mv, ok: $x.ok}) | {joined: length, seasons: (map(.s) | unique), cells: (group_by([.rg, .mk, (if .mv <= -1.5 then "a_down1.5" elif .mv >= 1.5 then "c_up1.5" else "b_flat" end)]) | map(. as $c | ($c | length) as $n | {k: [.[0].rg, .[0].mk, (if .[0].mv <= -1.5 then "a_down1.5" elif .[0].mv >= 1.5 then "c_up1.5" else "b_flat" end)], n: $n, wks: ($c | map(.wk) | unique | length), rated: ($c | map(.p) | add / $n | r4), hit: ($c | map(.y) | add / $n | r4), gap: (($c | map(.y - .p) | add / $n) | r4), se: (($c | map(.y - .p) | add / $n) as $m | ($c | group_by(.wk) | map((map(.y - .p) | add) - length * $m)) as $G | ($G | length) as $C | (if $C > 1 then (($G | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n else null end) | if . == null then null else r4 end)})), starter_change: (group_by([.rg, .ok]) | map({k: [.[0].rg, .[0].ok], n: length, rated: (map(.p) | add / length | r4), hit: (map(.y) | add / length | r4)}))}'
```
7,928 legs joined, season 2023 only. The CLA-314 legs start in 2023 and `glx.jsonl` covers 2021–23. Extending to 2024 needs `ev_lines.jsonl` → ITT for 2024 (see the CLA-591 README).

### R9. Shipped coefficients and golden values
Yards b1 on weeks 7–12 (n 415): `[0.95365, 0.82126, -0.03575, 1.04137]`; ratio quantiles at 0.02, 0.05, 0.10, 0.20, …, 0.98 = 0.142, 0.174, 0.192, 0.254, 0.347, 0.540, 0.745, 0.922, 1.253, 1.694, 2.296, 2.921, 3.409. Receptions residual variance/mean = 1.229.

Golden values: receptions YES, rung 4, mu 5, c1 2, t1 3 → λ 2.20775, P = 0.6473151. Yards NO, rung 75, mu 60, y1 30, t1 4 → fit 28.6873, ratio 1.484239, P(NO) = 0.7524351.
