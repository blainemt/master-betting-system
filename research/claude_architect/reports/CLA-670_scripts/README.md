# CLA-670 scripts: follow-through on CLA-640 (marginal add × live / sharp / news)

Report: `../cla-670_live_and_sharp_market_integration_follow_through_on_report_c.md`. Research only. Python scripts were refused in this runner, so `cla670_gate.py` was **not executed**. Every number came from the single-line inline `jq` programs below, run with absolute paths. Here `R` = `/workspace/master-betting/research/claude_architect/reports`; it was typed out in the real calls. No SQLite database was opened, and no outcome dated on or after Dec 27, 2026 was read.

## Files

| File | Rows | What |
|---|---:|---|
| `gm670.jsonl` | 344 | ESPN NBA id → `AWAY@HOME`, start `dt` (from `data/raw/nba_v2/summary/*.json`) |
| `j670_nba.jsonl` | 172 | Placed NBA `KXNBATOTAL`/`KXNBASPREAD` ticket-legs × DK open/close (`CLA-113 games_nba`); 113 unique, 27 games (DK file has no Dec 22–23 games) |
| `j670_ncaab.jsonl` | 979 | Placed NCAAB total/spread ticket-legs × DK open/close (`CLA-044 analysis_2027`; game code → id from `CLA-643 nc643`); 505 unique, 154 games |
| `r1_calib_mv.json` | | §2.1–2.2 |
| `r2_gap_lead.json` | | §2.3 lead split, gap cells, ADV |
| `r3_wf_anchor.json` | | §2.3 walk-forward anchors |
| `r4_split_replay.json` | | split replay with flat f = 0.0016 (superseded by r5) |
| `r5_split_replay_empirical_f.json` | | §4 |
| `r6_need_empirical.json` | | §3.3 |
| `r7_meter_wf_allowed.json` | | §3.4 |

Join fields: `po`, `pc` are the leg-side book probabilities at the DK open and close. They come from a normal model with σ fitted on games before Dec 1: NBA total 18.0 and margin 14.55; NCAAB total 16.9 and margin 11.87. `mv = pc − po`, `lead` is minutes to tip (CLA-641), and `real` is the outcome recomputed from the final score. `real == y` on 1,148 of 1,151 rows; the 3 mismatches, all on one NCAAB spread ticker, are dropped.

## Programs (as run)

P0 sigmas (pre-December):
```
jq -s -c 'def sd: (add / length) as $m | (map(. - $m | . * .) | add / length | sqrt); map(select(.d < "2026-12-01")) | {tot_sd: (map(select(.tc != null) | .ft - .tc) | sd), spr_sd: (map(select(.sc != null) | .hm + .sc) | sd)}' R/CLA-113_scripts/games_nba.jsonl
```
For NCAAB, the same program runs on `analysis_2027.jsonl` with `.lined == true and .d1 == true and .day < "2026-12-01"`, using `tot − ou` and `mh + spread`.

P1 `gm670`:
```
cat data/raw/nba_v2/summary/*.json | jq -c '(.header.competitions[0]) as $c | {g: .header.id, gm: (($c.competitors[] | select(.homeAway == "away") | .team.abbreviation) + "@" + ($c.competitors[] | select(.homeAway == "home") | .team.abbreviation)), dt: $c.date}' > R/CLA-670_scripts/gm670.jsonl
```

P2 `j670_nba` (ESPN→Kalshi codes GS→GSW, NY→NYK, SA→SAS, NO→NOP, UTAH→UTA, WSH→WAS; date matched at d, d−1 or d+1; total YES = final ≥ k; spread `TEAMn` YES = team margin ≥ n):
```
cat R/CLA-670_scripts/gm670.jsonl R/CLA-113_scripts/games_nba.jsonl R/CLA-641_scripts/tl_lead.jsonl R/CLA-640_scripts/t640.jsonl | jq -n -c 'def Phi: (1 + (. / (2|sqrt) | erf)) / 2; def nm: {"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS"}[.] // .; def mon: {"JAN":"01",...,"DEC":"12"}[.]; reduce inputs as $r ({GM: {}, G: {}, LD: {}, L: []}; if ($r | has("gm")) then .GM[$r.g] = $r.gm elif ($r | has("ft")) and $r.sp == "nba" then .G[$r.g] = $r elif ($r | has("need")) then (if $r.sp == "nba" and (($r.k | startswith("KXNBATOTAL-")) or ($r.k | startswith("KXNBASPREAD-"))) then .L += [$r] else . end) elif ($r | has("lead")) and $r.sp == "nba" then .LD[$r.tk + "|" + $r.m + ":" + $r.s] = $r.lead else . end) | ... (index by AWAYHOME|date; per leg compute kk, real_yes, py_o = 1 - Phi((kk - 0.5 - line_open)/sigma), py_c likewise at close; flip for side no; mv = pc - po)' > R/CLA-670_scripts/j670_nba.jsonl
```
The full body is in the session call log. It differs from P3 only in the code map, the date match and σ.

P3 `j670_ncaab` (home if the game-code team string ends with the spread team):
```
cat R/CLA-643_scripts/nc643.jsonl R/CLA-044_scripts/analysis_2027.jsonl R/CLA-641_scripts/tl_lead.jsonl R/CLA-640_scripts/t640.jsonl | jq -n -c 'def Phi: (1 + (. / (2|sqrt) | erf)) / 2; reduce inputs as $r ({GC: {}, G: {}, LD: {}, L: []}; if ($r | has("dcl")) then .GC[($r.l | split("-")[1])] = $r.g elif ($r | has("dayn")) then .G[$r.id] = {to: $r.tot_open, tc: $r.ou, ft: $r.tot, so: $r.sp_h_open, sc: $r.spread, hm: $r.mh} elif ($r | has("need")) then (if $r.sp == "cbb" and (($r.k | startswith("KXNCAAMBTOTAL-")) or ($r.k | startswith("KXNCAAMBSPREAD-"))) then .L += [$r] else . end) elif ($r | has("lead")) and $r.sp == "cbb" then .LD[$r.tk + "|" + $r.m + ":" + $r.s] = $r.lead else . end) | ... same leg block with sigma 16.9 / 11.87 ...' > R/CLA-670_scripts/j670_ncaab.jsonl
```

P4 `r1`: run `cat j670_nba.jsonl j670_ncaab.jsonl | jq -s` with filter `y == real, po != null, 0.5 <= a <= 0.995`, then take unique legs with `group_by(.k) | map(min_by(.te))`. Report cells by phase (`lead > 0`), sport and family, and by `mv` bucket (≤ −4c, −4..−2c, flat, ≥ +2c). Columns: hit, ask, po, pc, game-clustered z vs ask and vs pc, and Brier for the ask, pc and 50/50 blend.

P5 `r2`: on the same filter with `lead > 0`, build `late = lead ≤ 120`, `gap = pc − a` and `adv = (mv ≤ −0.02) and (gap ≤ −0.04)`. Report cells by late × (mv ≤ −2c), by gap bucket (≤ −6, −6..−3, flat, ≥ +3c), by adv × late, by adv × sport, and ticket-level `mean(y/need − 1)` by adv.

P6 `r3` (walk-forward): `. as $U` after the unique-leg map; train = `d ≤ 2026-12-14`. Grid w ∈ {0, 0.1, 0.25, 0.5, 0.75, 1} for `p = (a − 0.01) + w·(pc − a + 0.01)`, best on train Brier. Test arms: ask − 1c, w-best, `min(a − 0.01, pc)`, and ADV → pc. The game-clustered z is on the per-leg Brier gain.

P7 `r5` (split replay, empirical curve):
```
jq -s -c 'def ratio($A): (1 / $A) as $m | if $m < 10 then 1.023 elif $m < 30 then 1.176 elif $m < 100 then 1.381 elif $m < 300 then 1.545 else 2.255 end; group_by(.tk) | map(select(length >= 4)) | map(sort_by(.k) | ... halves L[0:n/2], L[n/2:]; ev_one = S*Q/P; ev_split = (S/2)*Q1/(A1*ratio(A1)) + (S/2)*Q2/(A2*ratio(A2)); win_* from graded y ...)' R/CLA-640_scripts/t640.jsonl
```

P8 price curve (§3.1): per ticket `group_by(.tk) | map(.[0])`, banded by `1/A` (<10, 10–30, 30–100, 100–300, ≥300). Report median `fobs`, median `P/A`, and early and late medians.

P9 `r6`/`r7` curve need: `lr($A)` is piecewise-linear `ln r` through the knots (1.19, 0.0227), (2.61, 0.162), (4.20, 0.323), (5.09, 0.435), (6.93, 0.813), with slope 0.206 beyond. Then `needE = a·exp(lr(A) − lr(A/a))`. `r7` filters `0.8 ≤ a ≤ 0.995` and `sp != "cbb"`, defines allowed = TAIL_NO, TEAM_YES or PROT_YES with a ≥ 0.96, and uses p̂ = a − 0.01. Cost bands are <2%, 2–5% and ≥5%.

## Prototype

`cla670_gate.py` provides `r_hat()`, `need_curve()`, `decide()` (returns a `cla670.marginal_add_live.v2` row), `ticket_ev_per_dollar()` and `split_ev_per_dollar()`. First tests once Python is allowed:
- `need_curve(0.9, 1/30)` is about 0.910.
- `need_curve(0.9, 1/1000)` is about 0.920.
- The `__main__` demo returns `action == "REQUOTE"` with tag `ADV`.
