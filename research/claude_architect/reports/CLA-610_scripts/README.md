# CLA-610 scripts: foul-trouble rate (NBA-09) x live state, steam and news

Research only. Built 2026-12-28 by Claude Architect worker 8. Inline jq only (python3 refused in this runner); `cla610_foul_live_gate.py` was **never executed**. No SQLite opened; no outcome dated 2026-12-27+ read. `R = research/claude_architect/reports` (type paths out; shell variables are refused).

## Files

| File | Rows | Content |
|---|---:|---|
| `lv.jsonl` | 7,905 | Kalshi NBA points/rebounds/assists legs (Dec 3-25, 88 games) from `CLA-331_scripts/legsx.jsonl` joined (g + ESPN id) to `CLA-236_scripts/stage_a_pg.jsonl` (fouls by period `q`, half splits `h`) and `CLA-033_scripts/pq_2026_27.jsonl` (Q1 stat). Fields: sd g id nm t mk thr side ask bid cp hit mean sdv st pos b10 an ftr pf36 min pf ot f1 fq1 fq3 h1 h2 full q1s q1q. Outcome-consistent 7,903/7,905; h1+h2 == full on 7,887 |
| `mv610.jsonl` | per contract-side | Pre-tip Kalshi tracker table from `CLA-114_scripts/ft.jsonl` for the three markets: last mid `ml`, ask `al`, width `wl`, minutes before tip `tl`, first quote inside T-6h `me` / `te` |
| `p1_half.json`, `p1_q1.json` | cells | Halftime / end-of-Q1 live re-price residuals by foul state (report 3.1, 3.2) |
| `p3_wf.json` | 1 | Walk-forward v0/v1/v2 (report 3.4) |
| `p2_steam.json` | cells | Steam x FT_HI (report 3.5) |
| `p4_news.json` | cells | Teammate Out x FT_HI (report 3.6) |
| `cla610_foul_live_gate.py` | - | Python port of the gate (unexecuted) |

## Programs (as run)

Build `lv.jsonl`:
```
cat R/CLA-236_scripts/stage_a_pg.jsonl R/CLA-033_scripts/pq_2026_27.jsonl R/CLA-331_scripts/legsx.jsonl | jq -c -n 'reduce inputs as $r ({A: {}, Q: {}, L: []}; if ($r | has("tk")) then .L += [$r] elif ($r | has("rt")) then .Q[$r.g + "_" + $r.id] = $r elif ($r | has("h")) then .A[$r.g + "_" + $r.id] = $r else . end) | . as $S | {player_points: ["p", "pts"], player_rebounds: ["r", "reb"], player_assists: ["a", "ast"]} as $MK | $S.L[] | select(.m == true and ($MK[.mk] != null)) | . as $l | ($S.A[$l.g + "_" + $l.p.id]) as $a | ($S.Q[$l.g + "_" + $l.p.id]) as $q | select($a != null) | $MK[$l.mk] as $k | {sd: $l.sd, g: $l.g, id: $l.p.id, nm: $l.nm, t: $a.t, mk: $l.mk, thr: $l.thr, side: $l.side, ask: $l.ask, bid: $l.bid, cp: $l.cp, hit: $l.hit, mean: $l.x.mean, sdv: $l.x.sdv, st: $a.st, pos: $a.pos, b10: $l.p.a.b10, an: $l.p.a.n, ftr: $l.p.a.ftr, pf36: $l.p.a.pf36, min: $a.min, pf: $a.pf, ot: $a.ot, f1: ($a.q[0] + $a.q[1]), fq1: $a.q[0], fq3: ($a.q[0] + $a.q[1] + $a.q[2]), h1: $a.h[$k[0]][0], h2: $a.h[$k[0]][1], full: $a[$k[1]], q1s: (if $q then $q[$k[1]][0] else null end), q1q: ($q != null)}' > R/CLA-610_scripts/lv.jsonl
```

Shared helpers (prefix to the cell programs):
```
def Phi: . as $x | ($x | if . < 0 then 0 - . else . end) as $z | (1 / (1 + 0.2316419 * $z)) as $t | ($t * (0.319381530 + $t * ((0 - 0.356563782) + $t * (1.781477937 + $t * ((0 - 1.821255978) + $t * 1.330274429))))) as $p | (((0 - ($z * $z / 2)) | exp) / 2.5066282746) as $d | (1 - $d * $p) as $c | if $x >= 0 then $c else 1 - $c end;
def pge($n; $l): if $n <= 0 then 1 else 1 - (reduce range(0; $n) as $i ({s: 0, t: ((0 - $l) | exp)}; {s: (.s + .t), t: (.t * $l / ($i + 1))}) | .s) end;
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.hit)|add/length*1000|round/10), pb: (map(.pb)|add/length*1000|round/10), rs: (map(.hit - .pb)|add/length*1000|round/10), se: (cse(.hit - .pb)*1000|round/10)};
```

Halftime cells (`p1_half.json`; jq -s on lv.jsonl):
```
map(select(.h1 != null and .mean != null and .ot == false)) | map(. + {need: (.thr - .h1), mu: (.mean * 0.5)}) | map(select(.need >= 1)) | map(. + {py: (if .mk == "player_points" then (1 - (((.need - 0.5 - .mu) / ([(.sdv * 0.7071), 1] | max)) | Phi)) else pge(.need; .mu) end)}) | map(. + {pb: (if .side == "yes" then .py else 1 - .py end), b: (if .f1 >= 4 then "t4" elif .f1 == 3 then "t3" else "c" end)}) | group_by(.mk + .side) | map({mk: .[0].mk, sd: .[0].side, all: (group_by(.b) | map({b: .[0].b} + st)), band: (map(select(.pb >= 0.8 and .pb <= 0.99)) | group_by(.b) | map({b: .[0].b} + st))})
```
Q1 cells (`p1_q1.json`): same with `.q1s` for `.h1`, share 0.75, SD factor 0.866, buckets on `.fq1` (>=3 t3, ==2 t2, else c).

Mechanism (report 3.3; jq -s on lv.jsonl):
```
map(select(.h1 != null and .mean != null and .ot == false)) | unique_by(.g + .id + .mk) | map(. + {b: (if .f1 >= 4 then "t4" elif .f1 == 3 then "t3" else "c" end), e2: (.mean * 0.5)}) | map(. + {rr: (.h2 - .e2)}) | group_by(.mk) | map({mk: .[0].mk, cells: (group_by(.b) | map({b: .[0].b, n: length, gm: (map(.g)|unique|length), ratio: (((map(.h2)|add) / (map(.e2)|add)) * 1000 | round / 1000), h1r: (((map(.h1)|add) / (map(.e2)|add)) * 1000 | round / 1000), d: ((map(.rr)|add/length) * 100 | round / 100), se: (cse(.rr) * 100 | round / 100), minr: (((map(.min)|add) / (map(.b10 // .min)|add)) * 1000 | round / 1000)}))})
```

Walk-forward (`p3_wf.json`): train `sd <= 2026-12-14` unique player-games: `s_mk = 0.5 * sum(h2) / sum(0.5 * mean)`; foul multiplier `m = (sum h2 / sum mean | T3+) / (same | clean)` shrunk `1 + (m - 1) * nt / (nt + 50)`; test legs `sd > 2026-12-14`, `need >= 1`; `pr($s)` = Poisson/normal with SD scaled `sdv * 0.7071 * sqrt($s / 0.5)`; Brier v0 (0.5), v1 (s_mk), v2 (s_mk * m if f1 >= 3); t = mean / SE of per-game summed Brier gains. Full body is the long one-liner in the session; rerun by pasting the helpers plus:
```
map(select(.h1 != null and .mean != null and .ot == false)) | map(. + {b: (if .f1 >= 3 then "t" else "c" end), tr: (.sd <= "2026-12-14")}) | . as $A | ($A | map(select(.tr)) | unique_by(.g + .id + .mk)) as $T | (reduce ($T | group_by(.mk))[] as $G ({}; .[$G[0].mk] = {s: (0.5 * ($G | map(.h2) | add) / ($G | map(.mean * 0.5) | add)), m: ((($G | map(select(.b == "t"))) as $t | ($G | map(select(.b == "c"))) as $c | ((($t | map(.h2) | add) / ($t | map(.mean) | add)) / (($c | map(.h2) | add) / ($c | map(.mean) | add)))) as $raw | ($G | map(select(.b == "t")) | length) as $nt | (1 + ($raw - 1) * $nt / ($nt + 50))), nt: ($G | map(select(.b == "t")) | length)})) as $P | $A | map(select(.tr | not)) | map(. + {need: (.thr - .h1)}) | map(select(.need >= 1)) | map(. as $l | $P[$l.mk] as $q | $l + {p0: pr(0.5), p1: pr($q.s), p2: pr($q.s * (if $l.b == "t" then $q.m else 1 end))}) | ...Brier and t summaries...
```
with `def pr($s): (if .mk == "player_points" then (1 - (((.need - 0.5 - (.mean * $s)) / ([(.sdv * 0.7071 * ($s / 0.5 | sqrt)), 1] | max)) | Phi)) else pge(.need; .mean * $s) end) as $py | (if .side == "yes" then $py else 1 - $py end);`

Build `mv610.jsonl`:
```
jq -c 'select((.m == "player_points" or .m == "player_rebounds" or .m == "player_assists") and .t < .tip)' R/CLA-114_scripts/ft.jsonl | jq -s -c 'group_by(.tk + .sd) | map(sort_by(.t)) | map({g: .[0].g, pl: .[0].pl, m: .[0].m, k: .[0].thr, sd: .[0].sd, tip: .[0].tip, nq: length, ml: ((.[-1].a + .[-1].b) / 2), al: .[-1].a, wl: (.[-1].a - .[-1].b), tl: ((.[0].tip - .[-1].t) / 60 | floor), inj: .[-1].inj, e: (map(select(.t >= .tip - 21600)) | .[0])} | . + {me: (if .e then ((.e.a + .e.b) / 2) else null end), te: (if .e then ((.tip - .e.t) / 60 | floor) else null end)} | del(.e)) | .[]' > R/CLA-610_scripts/mv610.jsonl
```

Steam x flag (`p2_steam.json`): `cat mv610.jsonl lv.jsonl | jq -s`, join key `g _ letters-only lowercase name _ market _ rung _ side`, keep `.me != null and .an >= 8`, `fh = ftr >= 0.15`, move buckets at +/-2c of `ml - me`, residual `hit - ml`, game-clustered SE.

News x flag (`p4_news.json`): `cat R/CLA-114_scripts/ev.jsonl lv.jsonl | jq -s`; Outs = `has("tseen") and (.to|startswith("Out")) and .min == 0 and .d < .tip and .b10 >= 20`, first per id+g, grouped by `g _ t`; legs `an >= 8 and (ask - bid) < 0.05`; residual `hit - (ask+bid)/2`; event rate on unique player-games `f1 >= 3 or fq1 >= 2`, minutes ratio `sum(min)/sum(b10)`.

Oracle (report 3.7): lv legs `(ask - bid) < 0.05 and ask >= 0.85`; state `fo` (pf >= 6), `ev` (f1 >= 3 or fq1 >= 2), else `c`; residual vs mid.

Tape staleness (report 3.8):
```
grep -h '"league":"nba"' research/live_game/capture/2026-12-09.jsonl research/live_game/capture/2026-12-1[0-9].jsonl research/live_game/capture/2026-12-2[0-6].jsonl | jq -R -c 'fromjson? | select(.status == "in") | {g: .event_id, a: .last_play_age_s, mm: .score_mismatch_sb_vs_pbp, ...}' | jq -s -c '<quantiles and shares>'
```
Dec 27 capture file deliberately excluded (sealed).

## Golden values

| Check | Value |
|---|---|
| lv rows / games / dates | 7,905 / 88 / 15 |
| WF test legs / games / T3+ | 2,888 / 40 / 181 |
| WF Brier v0 / v1 / v2 | 0.10860 / 0.10781 / 0.10779 |
| WF t v1 vs v0 / v2 vs v1 | 2.91 / 1.16 |
| s_mk points / assists / rebounds | 0.4917 / 0.4805 / 0.4753 |
| foul multiplier points / assists / rebounds | 0.9993 / 1.0261 / 0.9913 |
| Steam join rows | 7,034 |
| News legs / with teammate Out | 7,253 / 3,443 |
| Tape in-play NBA rows / games / cadence p50 | 15,239 / 109 / 46 s |
| sb != pbp score, all / play age < 60 s | 25.1% / 31.9% |
