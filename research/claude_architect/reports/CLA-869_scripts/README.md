# CLA-869 scripts

Support files for `../cla-869_live_and_sharp_market_integration_follow_through_on_report_c.md`. Written by Claude Architect worker 7, 2026-12-30, 1:00–1:35 AM PT. `python3` was refused in this runner, so every program is a single-line inline `jq` call run from the shell with absolute paths. `R` below stands for `/workspace/master-betting/research/claude_architect/reports`, and `S` for `R/CLA-869_scripts`. Write them out in full when re-running: the runner refuses shell variables.

## Inputs (read-only, all on disk; no SQLite)

- `data/raw/nba_v2/summary/4019*.json`: ESPN summaries (header, DraftKings pickcenter open/close)
- `R/CLA-807_scripts/pg807.jsonl`: co-miss panel (player-game × family, contract-first, games Dec 3–26)
- `R/CLA-058_scripts/pg2.jsonl`: player-game box rows with as-of b10/sd10 and prior means mp/mr/ma
- `R/CLA-033_scripts/pq_2026_27.jsonl`: per-quarter stats and substitution times
- `R/CLA-765_scripts/l765.jsonl`: placed legs with placement-time Kalshi steam, lead, age, news

## Outputs

| File | Rows | Program |
|---|---:|---|
| `g869.jsonl` | 346 | P1 |
| `j869.jsonl` | 693 | P2 |
| `ph869.jsonl` | 5,221 | P3 |
| `legs869.jsonl` | 760 | P4 |
| `no869.jsonl` | 1,118 | P9 |
| `a1_comiss_by_gameline.json` | – | P5 |
| `a2_leg_residual_by_steam.json` | – | P6 |
| `a3_minutes_persistence.json` | – | P7 |
| `a4_mv_against_split.json` | – | P8 |
| `a5_l6_halftime_legs.json` | – | P10 |
| `a6_mirror_no_ceilings.json` | – | P9 (second call) |
| `a7_mv_against_loo.json` | – | P11 |
| `multiple_testing_ledger.jsonl` | 8 | – |

## Shared definitions used in the programs

- Team map ESPN→Kalshi: GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS.
- Name key: first initial plus the remaining name tokens without Jr/Jr./Sr/Sr./II/III/IV, uppercased, letters only. The entity key is `date|KalshiTeam+key`.
- `secs($x; $lim)`: on-court seconds up to `$lim` from the sorted substitution events (`si` = ins, `so[][0]` = outs, outs first on ties). A first event that is an out means the player started on court. Full game: `$lim` = max(2880, la). First half: 1440.
- WF class haircut: by slate date, `Σ(pv − y)/(n + 50)` by class over earlier dates; `p = clip(pv − max(shift, 0))`.
- Game-clustered z = Σ_g Σ(y − p) / sqrt(Σ_g (Σ(y − p))²).

## Programs (bodies exactly as run; paths shortened as above)

**P1 game table**
```
cat data/raw/nba_v2/summary/4019*.json | jq -c '(.header.competitions[0]) as $c | ($c.competitors|map({(.homeAway):{ab:.team.abbreviation, sc:(.score|tonumber? // null)}})|add) as $t | (.pickcenter[0] // {}) as $p | {g:(.header.id), d:($c.date[0:10]), ha:$t.home.ab, aa:$t.away.ab, hs:$t.home.sc, as:$t.away.sc, spc:(($p.pointSpread.home.close.line // null)|if .==null then null else tonumber? end), spo:(($p.pointSpread.home.open.line // null)|if .==null then null else tonumber? end), toc:(($p.total.over.close.line // "")|ltrimstr("o")|tonumber? // null), too:(($p.total.over.open.line // "")|ltrimstr("o")|tonumber? // null)}' > S/g869.jsonl
```

**P2 entity join** (`cat pg807 pg2 g869 pq | jq -n -c`). Dispatch: `ent` = pg807 (NBA only), `nm` = pg2, `spc` = g869, `si` = pq. Output per entity: `fams` (+ `thr` = last ticker segment), `bx` = {g,id,min,b10,sd10,st,ha,mar}, `gl` = {spc,spo,toc,too,tsp,tspo,fmar}, `pq` = {fmin,h1min,h1pts,h1reb,h1ast,h1pf}. The validation pass printed `{"n":693,"bx":444,"gl":444,"pq":444,"minerr":{"n":444,"mean":0.346,"w2":437}}`.

**P3 all-player halves** (`cat pg2 pq | jq -n -c`): every pg2 row with min > 0, b10 present and a pq match → `{g,id,sd,t,st,min,fmin,h1min,h2min,b10,sd10,mar,mp,mr,ma,pts,reb,ast,h1pts,h1reb,h1ast,h1pf}`.

**P4 leg panel** (`cat j869 l765 | jq -n -c`): l765 NBA YES rows reduced to the earliest-T placement per `d|tk`, joined to each j869 family → `legs869.jsonl` with `lead`, `kst = mnow − m60`, `age`, `tmN`, `tmK`, `live020`, `T`.

**P5 co-miss by line** (`jq -s -c` on j869): multi-family entities with `gl`. Poisson-binomial P(≥ 2 misses) at the WF-haircut marginals; cells as listed in `a1`. The defs must be filter parameters (`def cell(f)`), not `$f`: a `$f` parameter is evaluated against the whole array and fails.

**P6 leg residuals** (`jq -s -c` on legs869): WF p; `mv = tsp − tspo`, `tmv = toc − too`; cells as listed in `a2`.

**P7 persistence** (`jq -s -c` on ph869, b10 ≥ 15): d1 = h1min − b10/2, d2 = h2min − b10/2; OLS slope and correlation; cells as listed in `a3`.

**P8 date halves and per-game breakdown** of mv ≥ 2 (`jq -s -c` on legs869). Note: an object value with a comparison needs parentheses (`early: (.[0].d < "2026-12-18")`), otherwise jq reports `unexpected '<'`.

**P9 mirror** (`cat pg2 g869 ph869 l765 | jq -n -c`): contract-first NBA `PROP_CEILING_NO`, price = `p2 // mid // a`, joined like P2 → `no869.jsonl`; then cells → `a6`.

**P10 L6 halftime** (`cat ph869 legs869 | jq -n -c`): the slope is fitted on ph869 rows with `sd < 2026-12-01`, b10 ≥ 15 and h1pf < 3 (n 1,912, slope 0.5231). The legs are PTS/REB/AST/PRA family-legs with need = thr − first-half stat > 0. rate = prior mean ÷ b10. M0: λ = rate·b10/2. M1: λ = rate·max(0, b10/2 + slope·d1), with no adjustment if h1pf ≥ 3. PTS and PRA use 2-unit events (λ/2, ceil(need/2)). Poisson tail by reduce. Brier by cell with a game-clustered z of the per-leg Brier difference.

**P11 leave-one-game-out** of mv ≥ 2 (`jq -s -c` on legs869) plus the realized-blowout split.

## Defects and traps hit

1. `def cell($f)` evaluated the selector against the array (`Cannot index array with string "gl"`); fixed with `def cell(f)`.
2. An extra closing parenthesis in P5's marginal map gave a bare `INVALID_CHARACTER` compile error; split long programs or count parentheses.
3. ESPN pickcenter `open` sits under `pointSpread.home.open.line` (a string such as "+3.5"), not under `homeTeamOdds.open` (null for NBA).
4. Mirror NO-ceiling prices are the raw placer mid, not WF-haircut (the NO class runs +2.4 pp above its mid, so the WF haircut is 0 by construction).
