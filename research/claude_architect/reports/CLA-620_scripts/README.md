# CLA-620 scripts (NHL-08 referee whistle rate: live and sharp-market integration)

Everything here was computed with inline `jq` from `/workspace/master-betting`. `python3` needed approval in this runner and was not run, so `nhl_whistle_live_gate.py` is a prototype that has **not been executed**; the jq programs below are the reference. No SQLite database, parquet file or `-wal`/`-shm` file was opened. Games dated (Pacific) 2026-12-27 or later were dropped at extraction, so the holdout stays sealed.

## Files

| File | Rows | What |
|---|---:|---|
| `g620.jsonl` | 317 | ESPN NHL game rows (Oct 28 to Dec 26 PT): event id `e`, PT date `d`, Kalshi-style team codes `h`/`a`, final score, referees, DK close `ou_c`/`oo_c`/`uo_c`, DK open `ol_o`/`oo_o`/`uo_o`, penalty-play counts `W` (game), `W1`..`W3` (period), `pen` (game-clock second of each penalty play) |
| `j620.jsonl` | 251 | `g620` joined to CLA-427 `gt.jsonl` NHL crew z (`z`, `ppo60`, `gid`) on date + away + home, with Poisson-implied means `mo` (open) and `mc` (close) |
| `gp620.jsonl` | 317 | per-period goals `g1..g3`, power-play goals `ppg` |
| `l620.jsonl` | 1,550 | CLA-075 `kq_join.jsonl` in-game `KXNHLTOTAL` rungs joined to `g620` penalties: `el` game seconds elapsed, `npen` penalties so far, `pp` penalties in the last 120 game seconds, `zp` penalty Poisson z vs 6.33 per 60 |
| `results.json` | – | every number in the report |
| `nhl_whistle_live_gate.py` | – | shadow gate prototype, schema `cla620.nhl_whistle_live.leg.v1` (not executed) |

Penalty play = any ESPN play type outside: Face Off, Shot, Stoppage, Hit, Giveaway, Blocked, Missed, Takeaway, Goal, Period Start/End, End of Game, Shootout End, failed shot attempt, Fighting, Misconduct, Game Misconduct (incl. head coach), Goalie removed own mask, Broken Stick. Coincidental minors count twice. ESPN `clock.displayValue` counts **up** within a period (checked against goal wallclocks).

## Programs (each one line in the session; wrapped here for reading)

Build `g620.jsonl`:
```
cat data/raw/grading/espn_nhl_*.json | jq -c '(["Face Off","Shot","Stoppage","Hit","Giveaway","Blocked","Missed","Takeaway","Goal","Period End","Period Start","End of Game","Shootout End","failed shot attempt","Fighting","Misconduct","Game Misconduct","Game Misconduct - Head Coach","Goalie removed own mask","Broken Stick"]) as $N | .header.competitions[0] as $c | (($c.date[0:16] + ":00Z" | fromdateiso8601) - 28800 | todate[0:10]) as $d | select("2026-12-27" > $d) | ($c.competitors | map({key:.homeAway, value:{ab:.team.abbreviation, s:(.score|tonumber)}}) | from_entries) as $T | (.pickcenter[0] // {}) as $pc | [.plays[] | select(.period.number < 4 or (.period.number == 4)) | select(.type.text as $t | ($N|index($t)) == null) | (.clock.displayValue | split(":") | map(tonumber)) as $cl | {el: ((.period.number - 1) * 1200 + $cl[0]*60 + $cl[1]), p: .period.number, w: .wallclock, ty: .type.text}] as $P | {e: .header.id, d: $d, tip: $c.date, h: $T.home.ab, a: $T.away.ab, hs: $T.home.s, as: $T.away.s, tot: ($T.home.s + $T.away.s), np: ([.plays[] | select(.period.number == 5)] | length), refs: [.gameInfo.officials[] | select(.position.name == "Referee") | .fullName], ou_c: $pc.overUnder, oo_c: $pc.overOdds, uo_c: $pc.underOdds, ol_o: ($pc.total.over.open.line // null), oo_o: ($pc.total.over.open.odds // null), uo_o: ($pc.total.under.open.odds // null), ol_c: ($pc.total.over.close.line // null), W: ($P|length), W1: ($P | map(select(.p == 1)) | length), W2: ($P | map(select(.p == 2)) | length), W3: ($P | map(select(.p == 3)) | length), pen: ($P | map(.el))}' > research/claude_architect/reports/CLA-620_scripts/g620.jsonl
```

Build `j620.jsonl` (devig two-way DK prices; solve the Poisson mean whose P(X > line) equals the devigged over probability by 40-step bisection on [2, 11]):
```
cat research/claude_architect/reports/CLA-427_scripts/gt.jsonl research/claude_architect/reports/CLA-620_scripts/g620.jsonl | jq -c -n 'def ip($a): if $a < 0 then (0 - $a)/((0 - $a) + 100) else 100/($a + 100) end; def cdf($m; $k): reduce range(0; $k + 1) as $i ({s:0, t:((0 - $m)|exp)}; .s += .t | .t = .t * $m / ($i + 1)) | .s; def mu($L; $p): ($L|floor) as $k | reduce range(0; 40) as $i ({lo:2, hi:11}; ((.lo + .hi)/2) as $m | if (1 - cdf($m; $k)) > $p then .hi = $m else .lo = $m end) | (.lo + .hi)/2; reduce inputs as $r ({Z:{}, G:[]}; if ($r|has("zsrc")) then (if $r.sp == "nhl" then .Z[$r.d + $r.a + $r.h] = $r else . end) else .G += [$r] end) | .Z as $Z | .G[] | . as $g | ($Z[$g.d + $g.a + $g.h]) as $z | select($z != null and $z.z != null) | (ip(.oo_c) / (ip(.oo_c) + ip(.uo_c))) as $pc | (ip(.oo_o|tonumber) / (ip(.oo_o|tonumber) + ip(.uo_o|tonumber))) as $po | (.ol_o[1:]|tonumber) as $Lo | {e, d, h, a, tot, W, W1, W2, W3, z: $z.z, ppo60: $z.ppo60, gid: $z.gid, Lc: .ou_c, Lo: $Lo, pc: $pc, po: $po, mc: mu(.ou_c; $pc), mo: mu($Lo; $po), pen, refs}' > research/claude_architect/reports/CLA-620_scripts/j620.jsonl
```

T1 slopes (HC0 OLS helper `ols(p)` on `[x, y]` pairs; used throughout):
```
jq -s -c 'def ols(p): (p|length) as $n | (p|map(.[0])|add/$n) as $mx | (p|map(.[1])|add/$n) as $my | (p|map((.[0]-$mx)*(.[0]-$mx))|add) as $sxx | ((p|map((.[0]-$mx)*(.[1]-$my))|add)/$sxx) as $b | (p|map(((.[0]-$mx)*((.[1]-$my) - $b*(.[0]-$mx))) | .*.)|add|sqrt / $sxx) as $se | {n:$n, b:($b*1000|round/1000), se:($se*1000|round/1000), t:($b/$se*100|round/100)}; {z_W: ols(map([.z, .W])), z_ppo60: ols(map(select(.ppo60 != null))|map([.z, .ppo60])), z_mv: ols(map([.z, (.mc-.mo)])), z_res_close: ols(map([.z, (.tot-.mc)])), z_res_open: ols(map([.z, (.tot-.mo)])), W_res_close: ols(map([.W, (.tot-.mc)])), dec8: (map(select(.d >= "2026-12-08")) | {n:length, z_mv: ols(map([.z, (.mc-.mo)])), z_res: ols(map([.z, (.tot-.mc)]))}), pre: (map(select(.d < "2026-12-08")) | {n:length, z_mv: ols(map([.z, (.mc-.mo)])), z_res: ols(map([.z, (.tot-.mc)]))})}' research/claude_architect/reports/CLA-620_scripts/j620.jsonl
```

T1 placebo and terciles: sort by date and event; date-demean z and move; then for shifts s = 1..119 replace each game's z with the z of the game s positions later (mod N) and refit; count |t| ≥ 2.61. Same `ols` helper, `def dm: group_by(.d) | map(...) | add`. Open-reversion control: residualise z on `mo`, and the move on `mo`, then refit.

T2 last-40-minute drift (close capture, Dec 8–14): per event, first vs last row at an unchanged total; devigged over probability change regressed on CLA-246 `shadow_ref_games_dec2026.jsonl` `ref_z`. Veto-by-steam table: the same shadow file joined to `j620` on `event_id`, grouped by `prod_veto_would_fire`.

T3 live join (`l620.jsonl`):
```
cat research/claude_architect/reports/CLA-620_scripts/g620.jsonl research/claude_architect/reports/CLA-075_scripts/kq_join.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, K:[]}; if ($r|has("pen")) then .G[$r.e] = $r elif ($r.l == "nhl" and $r.m == "TOTAL") then .K += [$r] else . end) | .G as $G | .K[] | . as $k | $G[$k.e] as $g | select($g != null and $k.per < 4 and $k.sr > 0) | (3600 - $k.sr) as $el | ($g.pen | map(select(. <= $el)) | length) as $n | ($g.pen | map(select(. <= $el and . > ($el - 120))) | length) as $pp | (6.33 * $el / 3600) as $ex | {e: $k.e, t: $k.t, tk: $k.tk, k: $k.k, per: $k.per, el: $el, g: ($k.hs + $k.as), ya: $k.ya, yb: $k.yb, na: $k.na, nb: $k.nb, yes: (if $k.yes then 1 else 0 end), npen: $n, pp: $pp, zp: (if $ex > 0 then (($n - $ex) / ($ex|sqrt)) else null end), age: $k.age, d: $g.d}' > research/claude_architect/reports/CLA-620_scripts/l620.jsonl
```
T3 slopes: rows with both quotes, `el >= 600`, YES mid in (0.03, 0.97); residual `r = yes - mid`; game-clustered SE `sqrt(sum_g (sum_i x_i e_i)^2) / Sxx`. First observation: per ticker, first row whose YES mid (or NO mid) lies in [0.85, 0.97]; direction `zp >= 1` is a tailwind for YES Over and a headwind for NO Over, `zp <= -1` the reverse.

Mechanism: `gp620` joined to `j620` on `e`; `y = (g2 + g3) - k * mc` with `k = sum(g2+g3)/sum(mc) = 0.673`.

## Traps hit

- `X / Y as $k | body` binds the `as` inside the division; wrap as `((X) / (Y)) as $k`.
- `map(. + {f: (map(.x)...)})` evaluates the inner `map` on the row; compute column means outside first.
- 11 of 251 joined games have a null `ppo60` in `gt.jsonl`; guard before any subtraction (one run aborted at row 251).
- ESPN header dates are UTC; a 7 PM PT game is the next UTC day. Convert to Pacific before applying the Dec 27 seal (13 files dropped, all Dec 27 PT).
- The guardian close capture starts only about 40 minutes before puck drop, so it cannot bracket the ~10 AM PT crew post; use ESPN `pickcenter[0].total.over.open/close` for open-to-close.
- `kq_join.jsonl` NHL covers 28 games but only 15 have an ESPN graded summary (Dec 12–13 PT are mostly missing), so the live sample is 15 games on 3 dates.
