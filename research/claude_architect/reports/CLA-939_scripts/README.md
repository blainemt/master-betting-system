# CLA-939 scripts: walk-forward validation "By sport" (pass 4)

Claude Architect worker 6, 2026-12-30, about 6:10–6:40 AM PT. Research and shadow prototype only.

- Every number came from inline single-quoted `jq` programs (Python needs approval in this runner). `cla939_period_by_sport_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** Period markets are filtered on the ticker date token (`-26OCTdd`, `-26NOVdd`, `-26DECdd` with dd <= 26) **before** the result field is read. `mk_*.json` and `snapshots.json` on disk do contain Dec 27–29 settlements; none was read or printed.

## Source (new in this pass)

`research/strategy_lab/leg_selection_grid_data/periods/` written by `research/strategy_lab/leg_selection_ingest_periods.py`:

- `mk_<SERIES>.json`: settled Kalshi period markets (27 series: NBA 1Q/2Q/3Q/4Q/1H/2H winner, spread, total, 1H team total; NHL 1P/2P/3P winner, spread, total) with `result` and `floor_strike`.
- `snapshots.json`: `.snaps[ticker] = {T, S, c:{ts,bid,ask}}`. `S` = ESPN game start, `T = S − 2 h`, `c` = close of the last hourly candle ending at or before `T` (YES bid and ask). Every quote is therefore 2 h or more before the game starts.

## Files here

| File | Rows | What |
|---|---:|---|
| `per939_raw.jsonl` | 83,621 | One row per period market with a candle, game dates Nov 6–Dec 26: `tk, sp, per, mt, ev, d, T, S, ts, b, a, fs, sfx, r` (`r` = 1 if the market settled YES; `b`/`a` are YES bid/ask) |
| `wf939.jsonl` | 22,898 | Walk-forward test-fold legs (dates Nov 16–Dec 26): high-side leg, mid `p`, `ask`, outcome `y`, prior shifts `dp` (pooled), `ds` (sport), `dc` (cell, shrunk k = 500), `craw`, `cn`, and predictions `p1`, `p2`, `p3` |
| `cla939_period_by_sport_shadow.py` | | Shadow layer `cla939.period_by_sport_shadow.v1` (unexecuted, standard library only) |

## Leg definition (used everywhere)

```
def leg: . as $r | (($r.a+$r.b)/2) as $m
 | (if $m>=0.5 then {side:"Y",p:$m,ask:$r.a,y:$r.r} else {side:"N",p:(1-$m),ask:(1-$r.b),y:(1-$r.r)} end)
 + {w:($r.a-$r.b), one:(($r.b<=0.001) or ($r.a>=0.999)), sp:$r.sp, per:$r.per, mt:$r.mt, ev:$r.ev, d:$r.d, lead:($r.T-$r.ts)};
```

Scope: `(.one|not) and .w<=0.05 and .p>=0.80 and .p<=0.99` (26,878 legs, 693 games). Cell = `sp/per/mt/side`. Cluster key = `ev` (game). `lead` is `T − ts`; 1,800 s mostly means a half-hour start time (hourly candles end on the hour), not a stale quote.

## Programs

### P1 extract (results joined only after the date filter)
```
cat periods/mk_*.json periods/snapshots.json | jq -c -n '[inputs] as $all
| ($all | map(select(type=="array")) | add | map(select(.ticker|test("-26(OCT|NOV)[0-9][0-9]|-26DEC(0[1-9]|1[0-9]|2[0-6])"))) | map({key:.ticker,value:{r:.result,fs:.floor_strike}}) | from_entries) as $res
| ($all | map(select(type=="object"))[0].snaps) | to_entries[] | select($res[.key]) | .key as $tk | .value as $v | $res[$tk] as $rr
| ($tk|split("-")) as $p | ($p[0]|capture("^KX(?<sp>NBA|NHL)(?<per>[1-4][QHP])(?<mt>.*)$")) as $c
| {tk:$tk, sp:$c.sp, per:$c.per, mt:(if $c.mt=="" then "WIN" else $c.mt end), ev:$p[1], d:(...), T:$v.T, S:$v.S, ts:$v.c.ts, b:($v.c.bid|tonumber), a:($v.c.ask|tonumber), fs:$rr.fs, sfx:$p[2], r:(if $rr.r=="yes" then 1 else 0 end)}' > per939_raw.jsonl
```

### P2 clustered gap (game key)
```
def zc(k): . as $L | ($L|length) as $n | ($L|map(.y-.p)|add/$n) as $g
 | ($L|group_by(k)|map(map(.y-.p)|add)|map(.*.)|add|sqrt/$n) as $se | {n:$n, gap:$g, se:$se, z:($g/$se)};
```

### P3 walk-forward shifts (expanding window, first test fold = 11th date)
For each test date, from all strictly earlier dates: `dp` = mean(y − p) over all legs, `ds` = same within the sport, `dc` = (Σ_cell(y − p) + 500·dp)/(n_cell + 500). Predictions `p1 = clip(p+dp)`, `p2 = clip(p+ds)`, `p3 = clip(p+dc)`, clip to [0.01, 0.995]. Paired Brier difference against the raw mid, date-clustered: `mean = Σ_d Σ_i Δ / N`, `SE = sqrt(Σ_d (Σ_i Δ)²)/N`.

### P4 gate and boost replay
Veto when `dc <= −0.015`, boost when `dc >= +0.015`, pass otherwise; forward gap against the mid with the P2 function.

### P5 selection
Per slate, candidates with `0.90 <= p <= 0.97`, sort by key (`p`, `p2` or `p3`) descending then ticker, greedy with at most one leg per game, K = 16 and K = 8.

### P6 cross-period dependence
Per game and period keep the highest-mid leg of a class with `0.90 <= p <= 0.97` (NHL: 0.85–0.97). For period pairs in the same game: both-hit count against Σ p_a·p_b and the residual correlation Σ r_a r_b / sqrt(Σ r_a² Σ r_b²). Stacks: all listed periods present; all-hit count against Σ Π mid and Σ Π ask.

## Traps found

- The regex `^KX(NBA|NHL)[1-4][QHP]` also matches `KXNBA3PT…` (three-pointer props). Anchor period series as `^KX(NBA|NHL)[1-4][QHP](SPREAD|TOTAL|TEAMTOTAL)?$`. With the loose pattern, 1,021 placed threes legs in `CLA-784_scripts/u784.jsonl` were mislabelled as period legs; only 23 placed legs are true period legs (21 at ask 80–99c, 16 hit).
- `lead` 1,800 s is hour alignment of the candle grid, not staleness.
- `snapshots.json` is 11.7 MB and `mk_*.json` about 30 MB together; the P1 slurp runs in a few seconds.
