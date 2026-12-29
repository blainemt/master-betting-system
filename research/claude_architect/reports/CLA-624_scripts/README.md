# CLA-624 scripts: bench depth and continuity × live, sharp-market and injury news

Report: `../cla-624_live_and_sharp_market_integration_bench_depth_and_continuity.md`. Research only.

- Every program below ran as an inline one-line `jq` call from the parallel worker on 2026-12-28 between 05:35 and about 06:00 AM PT, with absolute paths. `R` below stands for `/workspace/master-betting/research/claude_architect/reports`; the runner refuses shell variables, so the path was typed out.
- `python3 -c` was refused ("requires approval"), so `cla624_bench_live_gate.py` has **not been executed**. Run `python3 cla624_bench_live_gate.py --selftest` before using it.
- No SQLite database, parquet file or network source was opened. No production file was read or changed.
- No game on or after 2026-12-27 was used. The panel ends on 2026-12-25 (NBA) and 2026-12-23 (NCAAB). The CLA-250 `fwd26` rows are from the Dec 26 slate.

## Inputs reused

| Input | From | What it supplies |
|---|---|---|
| `CLA-250_scripts/legs250_joined.jsonl` | CLA-250 | 18,358 NBA legs with pre-game team bench state `T` (`bshc` = competitive bench share), player window `P` (`mm10` = last-10 minutes), `deep`, `star`, `flag_a`, and realised minutes and margin |
| `CLA-607_scripts/j607b.jsonl` | CLA-607 | Points/assists/threes legs with the tracker's last mid `ml`, the T−6 h mid `me`, last-quote age `tl` (minutes before tip), width `wl`, and teammate Outs (`nout`, `vpts`, `tm_pre_q`) |
| `CLA-602_scripts/j3.jsonl` | CLA-602 | The same fields for rebound legs (`outreb`, `out_pre_q`) |
| `CLA-113_scripts/games_nba.jsonl` and `CLA-602_scripts/gm.jsonl` | CLA-113, CLA-602 | DraftKings open/close spread and total; home team |
| `CLA-607_scripts/ht607.jsonl` | CLA-607 | Halftime leg panel (first- and second-half points per leg) |
| `data/raw/nba_v2/summary/4019*.json` | ESPN | Quarter line scores |
| `CLA-160_scripts/legs_kal.jsonl` | CLA-160 | 11,889 real Kalshi NCAAB moneyline, spread and total legs with as-of continuity `x.cmin` (the lower of the two teams) |
| `CLA-044_scripts/analysis_2027.jsonl` | CLA-044 | NCAAB DraftKings open and close total and spread |

## Files

| File | Rows | Notes |
|---|---:|---|
| `j624.jsonl` | 12,818 | NBA panel legs (13,215) joined to the tracker/news fields on date, player id, stat, side and strike. Points, assists and threes come from `j607b`; rebounds come from `j3`. 844 rows have no T−6 h mid. 2,505 rows have no DK spread because the team abbreviation did not match the home map |
| `ls624.jsonl` | 344 | NBA games: halftime, after-Q3 and final points per team, and the number of periods |
| `ht624.jsonl` | 2,560 | Points legs from `ht607`, plus bench state, team halftime margin `htm`, after-Q3 margin `q3m` and an overtime flag |
| `nc624.jsonl` | 11,889 | NCAAB Kalshi legs plus DK open/close total (`to`, `tc`) and home spread (`so`, `scl`) |
| `cla624_bench_live_gate.py` | | Shadow gate prototype. **Not executed** |

## Programs (as run)

J1 `j624` (one call; about one minute):
```
cat $R/CLA-607_scripts/j607b.jsonl $R/CLA-602_scripts/j3.jsonl $R/CLA-602_scripts/gm.jsonl $R/CLA-113_scripts/games_nba.jsonl $R/CLA-250_scripts/legs250_joined.jsonl | jq -c -n 'def sm: if . == "player_points" then "pts" elif . == "player_assists" then "ast" elif . == "player_threes" then "3pt" else "x" end; reduce inputs as $r ({Q: {}, H: {}, D: {}, L: []}; if ($r|has("mk")) then .Q[$r.sd + "|" + $r.id + "|" + ($r.mk|sm) + "|" + $r.side + "|" + ($r.k|tostring)] = {g: $r.g, opp: $r.opp, ml: $r.ml, me: $r.me, tl: $r.tl, wl: $r.wl, nout: $r.nout, vx: $r.vpts, preq: $r.tm_pre_q, inj: $r.inj, mean: $r.mean, fpm: $r.fpm} elif ($r|has("outreb")) then .Q[$r.dt + "|" + $r.id + "|reb|" + $r.sd + "|" + ($r.k|tostring)] = {g: $r.g, ml: $r.ml, me: $r.me, tl: $r.tl, wl: $r.wl, nout: $r.nout, vx: $r.outreb, preq: $r.out_pre_q, inj: $r.inj, mean: $r.mu0, fpm: $r.pmin} elif ($r|has("gm")) then .H[$r.g] = ($r.gm | split("@") | .[1]) elif ($r|has("tc")) then .D[$r.g] = $r elif ($r.src == "panel") then .L += [$r] else . end) | . as $S | $S.L[] | . as $l | ($S.Q[$l.sd + "|" + $l.id + "|" + $l.stat + "|" + $l.side + "|" + ($l.thr|tostring)]) as $q | select($q != null) | ($S.D[$q.g]) as $d | ($S.H[$q.g]) as $h | (if $h == null then null elif $h == $l.tm then 1 else -1 end) as $hs | {sd: $l.sd, g: $q.g, id: $l.id, nm: $l.nm, tm: $l.tm, stat: $l.stat, side: $l.side, k: $l.thr, ask: $l.ask, y: $l.y, ml: $q.ml, me: $q.me, tl: $q.tl, wl: $q.wl, nout: $q.nout, vx: $q.vx, preq: $q.preq, inj: $q.inj, mean: $q.mean, fpm: $q.fpm, bshc: $l.T.bshc, bsh: $l.T.bsh, n10c: $l.T.n10c, ngc: $l.T.ngc, mm10: $l.P.mm10, sr10: $l.P.sr10, deep: $l.deep, star: $l.star, fa: $l.flag_a, rmin: $l.real.min, rmar: $l.real.mar, comp: $l.real.comp, cause: $l.cause, hs: $hs, sp_o: (if $d and $hs then $d.so * $hs else null end), sp_c: (if $d and $hs then $d.sc * $hs else null end), to: ($d.to // null), tc: ($d.tc // null)}' > $R/CLA-624_scripts/j624.jsonl
```
Note: `sp_o` and `sp_c` are the player team's DK spread (negative means favourite). `vx` holds absent teammates' prior points for points/assists/threes legs, and their prior rebounds for rebound legs.

J2 `ls624`:
```
cat data/raw/nba_v2/summary/4019*.json | jq -c '(.header.id) as $g | (.header.competitions[0]) as $c | select(($c.status.type.completed // false) == true) | $c.competitors as $T | select(($T|length) == 2) | [$T[] | {t: .team.abbreviation, q: ((.linescores // []) | map((.displayValue // .value // "0") | tonumber? // 0))}] as $X | {g: $g, a: $X[0].t, b: $X[1].t, ha: ($X[0].q[0:2] | add), hb: ($X[1].q[0:2] | add), q3a: ($X[0].q[0:3] | add), q3b: ($X[1].q[0:3] | add), fa: ($X[0].q | add), fb: ($X[1].q | add), nq: ($X[0].q | length)}' > $R/CLA-624_scripts/ls624.jsonl
```

J3 `ht624`:
```
cat $R/CLA-624_scripts/ls624.jsonl $R/CLA-624_scripts/j624.jsonl $R/CLA-607_scripts/ht607.jsonl | jq -c -n 'reduce inputs as $r ({G: {}, P: {}, L: []}; if ($r|has("nq")) and ($r|has("ha")) then .G[$r.g] = $r elif ($r|has("bshc")) then .P[$r.g + "_" + $r.id] = {tm: $r.tm, bshc: $r.bshc, mm10: $r.mm10, sp_c: $r.sp_c, fa: $r.fa} elif ($r|has("p1")) and $r.mk2 == "points" then .L += [$r] else . end) | . as $S | $S.L[] | . as $l | ($S.G[$l.g]) as $x | ($S.P[$l.g + "_" + $l.id]) as $p | select($x != null and $p != null) | (if $p.tm == $x.a then ($x.ha - $x.hb) elif $p.tm == $x.b then ($x.hb - $x.ha) else null end) as $hm | select($hm != null) | $l + {tm: $p.tm, bshc: $p.bshc, mm10: $p.mm10, sp_c: $p.sp_c, fa: $p.fa, htm: $hm, q3m: (if $p.tm == $x.a then ($x.q3a - $x.q3b) else ($x.q3b - $x.q3a) end), ot: ($x.nq > 4)}' > $R/CLA-624_scripts/ht624.jsonl
```

J4 `nc624`:
```
cat $R/CLA-044_scripts/analysis_2027.jsonl $R/CLA-160_scripts/legs_kal.jsonl | jq -c -n 'reduce inputs as $r ({G: {}, L: []}; if ($r|has("tot_open")) then .G[$r.id] = {to: $r.tot_open, tc: $r.ou, so: $r.sp_h_open, scl: $r.spread, tot: $r.tot} elif ($r|has("grp")) then .L += [$r] else . end) | . as $S | $S.L[] | . as $l | ($S.G[$l.gid]) as $d | select($d != null) | {g: $l.gid, day: $l.day, dn: $l.dn, m: $l.m, sd: $l.sd, thr: $l.thr, la: $l.la, lm: $l.lm, y: $l.y, o: $l.o, sp: $l.sp, ou: $l.ou, cmin: $l.x.cmin, csum: $l.x.csum, bmin: $l.x.bmin, to: $d.to, tc: $d.tc, so: $d.so, scl: $d.scl}' > $R/CLA-624_scripts/nc624.jsonl
```

### Shared helpers

All cell programs use the game-clustered standard error of the residual against the last mid:
```
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.y)|add/length*1000|round/10), ml: (map(.ml)|add/length*1000|round/10), rl: (map(.y - .ml)|add/length*1000|round/10), se: (cse(.y - .ml)*1000|round/10)};
def mg: {n: length, gm: (map(.g)|unique|length), dmin: (map(.rmin - .mm10)|add/length*100|round/100), se: (cse(.rmin - .mm10)*100|round/100)};
```

### Passes (all on `jq -s -c` over the named file)

- **P1 flag × quote age × Kalshi move** (`j624`, `wl <= 0.05`):
  - `fa` legs grouped by `tl` (up to 120, 121–360, over 360 minutes) and by `ml - me` (−2c or more down, flat, +2c or more up);
  - YES points/rebounds legs at ask ≥ 0.90 grouped by `[deep, star]`;
  - the same legs with `mm10 >= 30`, grouped by `bshc >= 0.38` and `mm10 >= 34`.
- **P2 minutes inheritance** (`j624`):
  - points rows with `rmin > 0`, `unique_by(.g + .id)`, `mm10 >= 24`;
  - `vb` = v0 (`nout == 0`), v_lo (`vx < 15`), v_hi (`vx >= 15`);
  - `db` = deep (`bshc >= 0.38`), mid (`>= 0.32`), shallow;
  - `mg` per `db_vb` cell, also restricted to `mm10 >= 30`.
- **P2b leg residuals by news** (`j624`, points and rebounds, `wl <= 0.05`): YES `ml >= 0.85`, YES star, and NO `ml >= 0.80`, each by `deep × (nout > 0)`. For legs with a teammate out, the split is `late` (`preq < nout`, the Out came after the last quote) against `priced`.
- **P3 DK spread and steam** (`j624`, `sp_c != null`):
  - `sb` = absolute closing spread under 5, 5 to under 10, 10 or more;
  - `mvb` = `fav_up` if `sp_c - sp_o <= -1.5`, `fav_dn` if `>= 1.5`, else flat;
  - star minutes (`mg`) and YES 90c+ star legs by `db × sb` and `db × mvb`.
- **P4a second-half mechanism** (`ht624`, `unique_by(.g + .id)`, `mm10 >= 28`, no overtime):
  - `d2 = p2 - 0.5 * mean` (second-half points against half the leg's forecast mean) and `min - mm10`;
  - grouped by deep × |halftime margin| (under 8, 8–14, 15 or more), by deep among teams leading by 15+, and by deep × |after-Q3 margin| ≥ 20.
- **P4b halftime re-price** (`ht624`, points legs with `p1 < k`, no overtime):
  - `mu2 = 0.5 * mean`, `need = k - p1`, `p_yes = 1 - Phi((need - 0.5 - mu2) / sqrt(2.9 * mu2))` (Abramowitz–Stegun 26.2.17; write `exp` as `(x | exp)`);
  - kept legs with p ≥ 0.80 on their side, grouped by deep × blowout (|htm| ≥ 15).
- **P5 NCAAB total steam × continuity** (`nc624`, totals, `lm >= 0.80`):
  - `mv = tc - to`, signed toward the leg (YES = over);
  - `cb` = cLow if `cmin < 0.22`;
  - `mb` = toward if the signed move is +2 or more, against if −2 or less, else flat;
  - `st` uses `lm` as the mid.
- **P5b NCAAB spread steam × continuity** (`nc624`, spreads, `lm >= 0.80`):
  - team move = `(scl - so) * (o == "h" ? 1 : -1)`, then flipped for YES so that positive means toward the leg;
  - buckets at ±1.5 points.
- **P6 walk-forward shift** (`j624`, YES points/rebounds, `ml >= 0.85`, `wl <= 0.05`):
  - training window A = Dec 3–14, test window B = Dec 15–25;
  - shift = raw A residual × n / (n + 100), applied to flagged B legs and clipped to [0.01, 0.995];
  - t is the mean of game-summed Brier gains over their SE:
```
def wf(flag): map(. + {fl: flag, hh: (if .sd > "2026-12-14" then "B" else "A" end)}) | (map(select(.hh == "A" and .fl))) as $tr | ($tr | map(.y - .ml) | add / length) as $raw | ($raw * ($tr|length) / (($tr|length) + 100)) as $sh | map(select(.hh == "B")) | map(. + {p2: (if .fl then ([0.995, ([0.01, (.ml + $sh)] | max)] | min) else .ml end)}) | map(. + {gain: (pow(.y - .ml; 2) - pow(.y - .p2; 2))}) | (group_by(.g) | map(map(.gain) | add)) as $gs | ($gs | add / length) as $mg | ($gs | map(pow(. - $mg; 2)) | add / (length - 1) | sqrt) as $sd | {ntr: ($tr|length), raw: ($raw*1000|round/10), shift: ($sh*1000|round/10), nte_fl: (map(select(.fl))|length), te_hit: ..., te_ml: ..., t: ($mg / ($sd / ($gs|length|sqrt)) * 100 | round / 100)};
```
  The five flags tested:
  - w1: `bshc >= 0.38 and mm10 >= 30 and ask >= 0.90`;
  - w2: `bshc >= 0.38 and mm10 >= 30 and nout > 0`;
  - w3: `bshc >= 0.38 and mm10 >= 30`;
  - w4: w3 plus `tl <= 120`;
  - w5: `bshc >= 0.38`.
- **P7 Kalshi reaction to news** (`j624`, YES points/rebounds, `mm10 >= 28`, `ml >= 0.70`, `me != null`): mean `ml - me` by deep × (n0 / late / early).
- **P8 placed / `*PROT` / forward / Dabble** (`CLA-250_scripts/legs250_joined.jsonl`): YES points/rebounds with `y != null`, by `src` and `flag_a` at ask ≥ 0.90. Placed rows are `unique_by(.tk + "|" + .side)`. The average ask is computed only over rows where `ask` is not null; Dabble rows have no ask.

## Traps met

- jq 1.6 in this runner has no `exp/1` function form; write `(x | exp)`.
- A misplaced closing parenthesis in `map((…) as $m | … ) as $py | …` gives INVALID_CHARACTER, not a parenthesis error.
- `legs250_joined.jsonl` Dabble rows have `ask: null`; averaging over them stops the stream.
- `j624` `fa` (flag_a) is set at any ask; filter `ask >= 0.90` to reproduce the CLA-250 headline cell.
