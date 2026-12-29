# CLA-673 scripts (follow-through on CLA-648)

All numbers in the report come from inline `jq` (python3 needed approval in this runner). Inputs are read-only extracts made by earlier briefs; no SQLite database was opened and no Dec 27+ result was read. Pools from Dec 27–28 were used for **quotes and clocks only**.

## Files

| File | What |
|---|---|
| `pool_join.jsonl` | 24,577 pool leg rows (88 runs, Dec 26 19:19 → Dec 28 04:31). Row-aligned join of `CLA-649_scripts/p1_pool_legs.jsonl` (pool fields, pool-clock `pm`) with `shadow_lag0.jsonl` / `shadow_lag15.jsonl` (verified clock `m0`, `m15`, `src`). `ok` = ticker/side match on all three; 0 mismatches. |
| `c1_gate_clock_leak.json` | P1: CLA-648 gate passes that were truly in progress |
| `d1_anchor_availability.json` | P2: `*PROT` anchor availability by verified minutes to start |
| `d2_anchor_persistence.json` | P3: NBA anchor persistence 3–12 h out → under 90 min |
| `cla673_gate_v2_delta.py` | Unexecuted prototype of the gate deltas, with `--selftest` |

## Programs (verbatim, one line each in the shell)

P0 join:
```
cat CLA-649_scripts/p1_pool_legs.jsonl CLA-649_scripts/shadow_lag0.jsonl CLA-649_scripts/shadow_lag15.jsonl | jq -s -c '. as $a | (($a|length)/3) as $n | range(0;$n) as $i | $a[$i] as $p | $a[$i+$n] as $s | $a[$i+2*$n] as $u | {run:$p.run, t:$p.t, sd:$p.sd, ok:($p.t==$s.ticker and $p.sd==$s.side and $p.t==$u.ticker), sport:$p.sport, lt:$p.lt, prot:$p.prot, ask:$p.ask, bid:$p.bid, w:$p.w, ph:$p.ph, pm:$p.min_to_start, m0:$s.clock.min_to_start, m15:$u.clock.min_to_start, src:$s.clock.start_source, gk:$s.game_key, mp:$p.mp}' > CLA-673_scripts/pool_join.jsonl
```

P1 gate clock leak (CLA-648 classes approximated: ANCHOR_OK = `*PROT` YES ask ≥ 0.96; CORE_OK = mid ≥ 0.90; BOOSTER_OK = spread/total NO mid 0.85–0.90; all need bid ≥ 0.30 and width ≤ 4c; NCAAB excluded; L1 = pool `phase` pregame and pool-clock minutes ≥ 1):
```
jq -s -c '(map(select(.ok|not))|length) as $bad | [.[] | select(.sport!="NCAAB") | . + {mid:(if .bid!=null and .bid>=0.30 then (.ask+.bid)/2 else null end)} | . + {cls:(if .mid==null or .w>0.0401 then "NOPASS" elif .lt=="prot_yes_floor" then (if .ask>=0.96 then "ANCHOR_OK" else "NOPASS" end) elif (.lt=="spread_no" or .lt=="tail_total_no" or .lt=="game_total_no" or .lt=="team_total_no") and .mid>=0.85 then (if .mid>=0.90 then "CORE_OK" else "BOOSTER_OK" end) elif .mid>=0.90 then "CORE_OK" else "NOPASS" end)} | select(.cls!="NOPASS")] as $p | {...leak_build: select(.ph=="pregame" and .pm>=1 and .m0<2), leak_t15: ... .m15<2 ...}' pool_join.jsonl
```
Residual leak with a T_submit recompute from the pool clock: `select(.ph=="pregame" and (.pm-15)>=1 and .m15<2 and <pass>)`.

P2 anchor availability: group `*PROT` YES rows with `m0 >= 2` by `run|game`; per group count `ask>=0.96 and w<=0.0401 and bid>=0.30`; bucket by `m0` (0–60, 60–180, 180–360, 360–720, 720+).

P3 persistence: per NBA `*PROT` YES leg, the first anchor observation at 180–720 min vs the last observation under 90 min.

P4 Beta-Binomial reach hazard (Sora, CLA-648 §9), NBA NO from `CLA-053_scripts/nba_panel_box.jsonl`, ask ≥ 0.80, bid ≥ 0.30, width ≤ 4c, n20 ≥ 10; train dt ≤ 2026-12-16, test after:
```
jq -s -c 'def lg(p): (p/(1-p))|log; def sg(z): 1/(1+((0-z)|exp)); def cl(p): if p<0.01 then 0.01 elif p>0.995 then 0.995 else p end; [.[] | select(.side=="no" and .n20!=null and .n20>=10 and .ask>=0.80 and .bid>=0.30 and (.ask-.bid)<=0.0401) | {d:.dt, g:.gid, y:.hit, m:(cl((.ask+.bid)/2)), R:.R20, n:.n20}] as $r | [5,10,20,40] | map(. as $k | [$r[] | . + {x:(lg(cl(1-((.R + $k*(1-.m))/(.n+$k)))) - lg(.m))}] as $rr | ($rr|map(select(.d<="2026-12-16"))) as $tr | ($rr|map(select(.d>"2026-12-16"))) as $te | (reduce range(0;25) as $it (0; . as $b | ($tr|map(sg(lg(.m)+$b*.x) as $p | {g:(($p-.y)*.x), h:($p*(1-$p)*.x*.x)})) as $z | $b - (($z|map(.g)|add)/(($z|map(.h)|add)+0.000001)))) as $beta | ... per-date Brier difference, t = sum / sqrt(sum of squares))'
```

P5 NHL late in-game, `CLA-638_scripts/live_sides.jsonl`: `l=="nhl"`, `qc=="TIGHT"`, `age<120`, `mm` false, mid in [0.85, 0.95), `sr` in [120, 600); first observation per side; per-date, per-type, leave-one-date-out game-clustered z, and first observation per game.

## Results to reproduce

- P1: pass rows 7,405 (871 unique); leak at build 99 rows / 58 legs / 16 games (ANCHOR 33, CORE 59, BOOSTER 7); at +15 min 220 / 146 / 31; residual after recompute 78 / 42 / 11 (24 anchors).
- P2: NBA run-games with ≥1 anchor: 80.4 / 89.5 / 85.9 / 95.1 / 69.2 % by bucket; NFL 25 / 12.5 / 26.7 / 0 / 0 %.
- P3: 41 legs; 23 still anchors, 16 widened, 2 under 96c.
- P4: β 0.026–0.178; ΔBrier −0.000017 to +0.000005; t −0.76 to +0.10 (6 test dates, 2,288 legs).
- P5: 38 sides, 14 games, 3 dates, all hit; one per game 14/14 at 89.8c mid.
