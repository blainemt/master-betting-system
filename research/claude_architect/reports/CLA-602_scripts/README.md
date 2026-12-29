# CLA-602 scripts and extracts

Rebound-chance conversion % (catalog NBA-01) × live news, steam and in-game state. Research only.
Run from `research/claude_architect/reports/` with inline `jq` (python3 is refused in this runner; `cla602_reb_live_gate.py` was **never executed**).
No SQLite database was opened. No result for a game on or after 2026-12-27 was opened; the newest outcome used is 2026-12-25.

## Extracts

| File | Rows | What it is |
|---|---:|---|
| `mv.jsonl` | 4,448 | One row per Kalshi NBA rebound contract-side from CLA-114 `ft.jsonl`: last pre-tip mid `ml`, ask `al`, width `wl`, minutes before tip `tl`, first quote inside T-6h `me` / `te`, tracker `cpl` / `mpl`, injury label, projected minutes |
| `gm.jsonl` | 109 games × team | game id → `AWAY@HOME` string, used to orient spreads |
| `j1.jsonl` | 3,632 | `mv` joined to CLA-138 `legs138x.jsonl` standard-series legs (gid + letters-only name + rung + side). `ask138 == al` on 3,632 of 3,632, so the graded ask is the last tracker quote |
| `j2.jsonl` | 2,919 | `j1` + CLA-113 `games_nba.jsonl` DraftKings open/close total and home spread; `tsp` = player team's closing spread (negative = favoured; checked: cov(home spread, home margin) = −50.9) |
| `j3.jsonl` | 3,632 | `j1` + teammate absences: CLA-114 `ev.jsonl` Out events stamped before tip with realised minutes 0 and prior-10 minutes ≥ 20; `outreb` = sum of those players' as-of mean rebounds from CLA-228 `hist228.jsonl` (games strictly before the slate), `outmax`, `nout`, `out_pre_q` (stamped before the last quote) |

## Programs (as run, one line each)

P1 build `mv.jsonl`:
```
jq -c 'select(.m == "player_rebounds" and .t < .tip)' CLA-114_scripts/ft.jsonl | jq -s -c 'group_by(.tk + .sd) | map(sort_by(.t)) | map({g: .[0].g, pl: .[0].pl, tm: .[0].tm, k: .[0].thr, sd: .[0].sd, tip: .[0].tip, nq: length, ml: ((.[-1].a + .[-1].b) / 2), al: .[-1].a, wl: (.[-1].a - .[-1].b), tl: ((.[0].tip - .[-1].t) / 60 | floor), inj: .[-1].inj, pmn: .[-1].pmn, cpl: .[-1].cp, mpl: .[-1].mp, e: (map(select(.t >= .tip - 21600)) | .[0])} | . + {me: (if .e then ((.e.a + .e.b) / 2) else null end), te: (if .e then ((.tip - .e.t) / 60 | floor) else null end), cpe: (if .e then .e.cp else null end)} | del(.e)) | .[]' > CLA-602_scripts/mv.jsonl
```

P1 join `j1.jsonl`:
```
cat CLA-602_scripts/mv.jsonl CLA-138_scripts/legs138x.jsonl | jq -c 'select(.src != "prot")' | jq -s -c 'def nk: (. // "") | ascii_downcase | gsub("[^a-z]"; ""); (map(select(has("pl")))) as $mv | (map(select(has("hit"))) | reduce .[] as $r ({}; .[($r.gid + "_" + ($r.nm | nk) + "_" + ($r.k|tostring) + "_" + $r.side)] = $r)) as $L | $mv | map(. as $m | $L[($m.g + "_" + ($m.pl | nk) + "_" + ($m.k|tostring) + "_" + $m.sd)] as $r | select($r != null) | $m + {dt: $r.dt, hit: $r.hit, id: $r.id, pos: $r.pos, mu0: $r.mu0, pmin: $r.pmin, c20s: $r.c20s, pc: $r.pc, ask138: $r.ask, cp138: $r.cp}) | .[]' > CLA-602_scripts/j1.jsonl
```

Shared helpers used by every cell program (game-clustered SE of the residual against the last mid):
```
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.hit)|add/length*1000|round/10), ml: (map(.ml)|add/length*1000|round/10), rl: (map(.hit - .ml)|add/length*1000|round/10), se: (cse(.hit - .ml)*1000|round/10)};
```

P1 cells: `map(select(.me != null)) | map(. + {b: (if (.ml - .me) <= -0.02 then "dn2" elif (.ml - .me) >= 0.02 then "up2" else "flat" end)}) | group_by(.sd) | map({sd: .[0].sd, all: st, by: (group_by(.b) | map({b: .[0].b} + st))})` on `j1.jsonl`, plus the 14 robustness cuts in report §4.1 (width ≤ 5c, Dec 3–14 / 15–25, up4, price ≥ / < 85c).

P2 join `j2.jsonl`: `cat gm.jsonl games_nba.jsonl j1.jsonl | jq -s` with lookups `$GM[g]` (home team = text after `@`) and `$G[g]`; `tsp = sc` if home else `−sc`. Cells: `tc − to ≥ 2`, `≤ −2`, `tc ≥ 235`, `tc ≤ 222`, `tsp ≤ −10`, `tsp ≥ 10`, `tsp − tspo ≤ −1.5`, `≥ 1.5`, each by side.

P3 join `j3.jsonl`:
```
cat CLA-114_scripts/ev.jsonl CLA-228_scripts/hist228.jsonl CLA-602_scripts/j1.jsonl | jq -s -c '(map(select(has("tseen") and ((.to // "") | startswith("Out")) and .min == 0 and .d < .tip)) | group_by(.id + "_" + .g) | map(min_by(.d))) as $O | (map(select(has("dc") and .min > 0)) | group_by(.id) | reduce .[] as $p ({}; .[$p[0].id] = ($p | map({d, reb, min})))) as $H | ($O | map(. as $o | ($H[$o.id] // []) as $h | ($h | map(select(.d < ($o.tip | todate | .[0:10])))) as $pr | $o + {prn: ($pr | length), prr: (if ($pr|length) > 0 then ($pr | map(.reb) | add / length) else null end)}) | reduce .[] as $o ({}; .[$o.g + "_" + $o.t] += [$o])) as $OG | map(select(has("hit"))) | map(. as $l | (($OG[$l.g + "_" + $l.tm] // []) | map(select(.id != $l.id and .b10 >= 20))) as $tm | $l + {nout: ($tm|length), outreb: ($tm | map(.prr // 0) | add // 0), outmax: ($tm | map(.prr // 0) | max // 0), out_pre_q: ($tm | map(select(.d < ($l.tip - $l.tl * 60))) | length), out_lag_min: ($tm | map(($l.tip - $l.tl * 60 - .d) / 60 | floor) | min // null)}) | .[]' > CLA-602_scripts/j3.jsonl
```
Leakage note: `.min == 0` (realised minutes of the absent player) is used only to keep Out stamps that held; the live definition uses the official report / ESPN status at evaluation time. The absent player's rebound mean uses games strictly before the slate.

P3 mechanism (one row per player-game, realised box from `hist228`, prior 20 games strictly before the slate): `dreb = reb − prior mean`, `dmin`, `dch36` = on-floor chances per 36 minus prior, `dcv_pp` = conversion minus prior. Trap: do not pass `j3.jsonl` as a file argument after `cat … |`; jq then ignores stdin (my first run returned `[]`).

P4 live halftime: `cat CLA-033_scripts/pq_2026_27.jsonl CLA-602_scripts/j1.jsonl | jq -s`, first-half rebounds = rebound events with game second < 1440 (`rt`), first-half fouls = `pf[0] + pf[1]`, `need = k − h1`. Poisson re-price: `λ = 0.5 × mu0 × (0.8 if f1 ≥ 3)`, `p_yes = P(Poisson(λ) ≥ need)` with `def pge($n; $l)` (jq `exp` is arity 0: `((0 - $l) | exp)`).

P5 walk-forward: shift fitted on Dec 3–14 flagged NO legs, shrunk by n/(n+100), capped at 0.995, scored on Dec 15–25; gain = Brier(mid) − Brier(shifted), t over per-game summed gains (all test games, zeros included):
```
def wf(flag): map(. + {f: flag}) | (map(select(.dt <= "2026-12-14" and .f))) as $tr | ($tr | map(.hit - .ml) | add / length) as $raw | ($raw * ($tr|length) / (($tr|length) + 100)) as $sh | map(select(.dt > "2026-12-14")) | map(. + {p2: (if .f then ([0.995, (.ml + $sh)] | min) else .ml end)}) | map(. + {gain: (pow(.hit - .ml; 2) - pow(.hit - .p2; 2))}) | (group_by(.g) | map(map(.gain) | add)) as $gs | {...}
```
