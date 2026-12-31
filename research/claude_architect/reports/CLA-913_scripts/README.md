# CLA-913 scripts and extracts

Walk-forward validation of opponent free-throw drawing and Cleaning the Glass usage (catalog NBA-10), pass 4. Research only.
Every number came from inline single-line `jq` programs (`python3` and `duckdb` need approval in this runner). The Python in report section 10.3 is unexecuted.
No SQLite database, parquet file or network source was opened. No outcome for a game on or after 2026-12-27 was opened; the newest outcome used is the Dec 26 slate (tracker grading in `g781.jsonl` and `u794.jsonl`).

`R = /workspace/master-betting/research/claude_architect/reports`, `C = /workspace/master-betting/data/_guardian_paid_feeds/cleaning_the_glass` (the real commands used absolute paths on both sides of `>`).

## Files

| File | Rows | Content |
|---|---:|---|
| `ctg913.json` | 1 | `t26`, `t27`, `tp`: team maps (CTG abbreviation → `{o, d}` = offensive / defensive FT Rate; `AVG` = league row) for the Dec 26 snapshot, the Dec 27 snapshot and the 2025-26 history. `p26`, `p27`: player maps keyed team + first initial + surname letters → `{nm, fk, u, mpg, min, psa, pos}`. `pp`: 2025-26 players keyed by full-name letters → `{min, um, u}` (minutes-weighted usage) |
| `p913.jsonl` | 15,095 | `g781` NBA legs + `tm, opp, key, home`, vendor current `cu, cmpg, pos, cd, co`, vendor prior `pu, pmin_prev, pd, po`, as-of twin `f` (CLA-147 fields `dfl, dfl10, ofl, dep, pf36, usg, usgv, ucv, umu, fpm`), `pmin`, `mup`. `y` = leg hit, `m` = leg-side mid, `w` = width in cents |
| `wfq913.jsonl` | 104 + 12,217 | Fast walk-forward. Weight rows (`wrow: 1`, `d`, `sd`, `mk`, `c` = coefficient per feature) then out-of-fold legs with `e` (clipped mid), `x` (signed scaled features) and `P.a2`…`P.a7` (leg-space arm probabilities) |
| `wf913.jsonl` | 104 + 12,217 | Full Newton walk-forward, arms `P.a1`…`P.a7` (`a1` = recalibrated mid). Took about 14 minutes |
| `t2_slopes.jsonl` | 16 | Slope grid: per market × side × band, `[points per SD, z]` for 14 signed features |
| `t3_buckets.json` | 1 | Bucket tables (usage bands, opponent bands, mid bands) |
| `t4_wf_scores.jsonl` | 20 | Fast walk-forward gains `[1e-4 Brier, t]` per class and arm |
| `t5_totals.json` | 1 | Total-minus-close and spread regressions, tercile tails |
| `tg913.jsonl` | 344 | Games before the Dec 27 slate: `g, dt, ou, sp, prov, tm[] {ab, ha, sc}, bx[] {ab, fta, fga, pf}` (ESPN abbreviations) |
| `multiple_testing_ledger.jsonl` | 10 | Families, cells, promotions |

## Arms and scaling

Signed by side (`sg` = +1 YES, −1 NO). `pd` = `sg × pd / 2`; `pdd` = `pd × (dep − 1)` with `dep − 1` clipped to [−1, 2]; `df` = `sg × dfl / 0.08` clipped ±3; `dfd` = `df × (dep − 1)`; `pu` = `sg × (pu − 20) / 6`; `us` = `sg × (usg × 100 − 20) / 6`; `cd` = `sg × cd / 2`; `cu` = `sg × (cu − 20) / 6`; `ftm` = `sg × (pf36 − 3) × ofl / 0.08` clipped ±4. Missing feature = 0.
A2 = `pd + pdd`, A3 = `df + dfd`, A4 = `pu`, A5 = `us`, A6 = `cd + cu` (leak arm for Dec 3–25, as-of for Dec 26), A7 = `ftm`.

## Programs

P1 `ctg913.json`: `grep -H "" C/2026-12-26/league_four_factors_*.csv C/2026-12-27/league_four_factors_*.csv C/history/2025-26/league_four_factors_*.csv C/2026-12-26/players_offensive_overview_*.csv C/2026-12-27/players_offensive_overview_*.csv C/history/2025-26/players_offensive_overview_*.csv | jq -R -s -c`. Lines are split with `capture("^(?<f>[^:]+):(?<l>.*)\\z")`, tagged by path, fields by `split(",")`. Columns: four factors 0 = Team, 14 = `OFFENSE: FT Rate`, 24 = `DEFENSE: FT Rate`; players 0 = Player, 2 = Team, 3 = Pos, 4 = MIN, 5 = MPG, 7 = Usage, 9 = PSA. Helpers:

```
def num: gsub("[%+]"; "") | (tonumber? // null);
def nk: ascii_upcase | sub(" (JR\\.?|SR\\.?|II|III|IV)\\z"; "");
def pk: nk | split(" ") | (.[0][0:1] + (.[1:] | join(""))) | gsub("[^A-Z]"; "");
def fk: nk | gsub("[^A-Z]"; "");
```

City → abbreviation map: Atlanta ATL, Boston BOS, Brooklyn BKN, Charlotte CHA, Chicago CHI, Cleveland CLE, Dallas DAL, Denver DEN, Detroit DET, Golden State GSW, Houston HOU, Indiana IND, LA Clippers LAC, LA Lakers LAL, Memphis MEM, Miami MIA, Milwaukee MIL, Minnesota MIN, New Orleans NOP, New York NYK, Oklahoma City OKC, Orlando ORL, Philadelphia PHI, Phoenix PHX, Portland POR, Sacramento SAC, San Antonio SAS, Toronto TOR, Utah UTA, Washington WAS. A second player with the same team key is marked `{dup: 1}` (none occurred).

P2 history persistence (report section 5): `grep -H "" C/history/*/league_four_factors*.csv C/history/*/players_offensive_overview*.csv | jq -R -s -c` with `capture("history/(?<s>[0-9]{4}-[0-9]{2})/(?<k>league_four|players_off)[^:]*:(?<l>.*)\\z")`; team values rel to the `Average` row, matched by city name across consecutive seasons; players matched on `fk` with 500+ minutes in both seasons; Pearson r and OLS slope.

P3 `p913.jsonl`: `grep -h '"s":"nba"' R/CLA-781_scripts/g781.jsonl | cat ctg913.json R/CLA-611_scripts/j611b.jsonl - | jq -n -c`. `input as $Z`, `[inputs] as $all`. As-of lookup `$J` keyed `dt + "|" + team + pk(pl)` from `j611b` rows with `f` (ESPN team codes mapped GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS). Leg token = third dash field of the ticker with trailing digits removed; if not in `p26`, a trailing `PG|SG|SF|PF|C` is removed. Team = token[0:3]; opponent = the other code in `g[7:13]`.

P4 slope grid (`t2_slopes.jsonl`): tight legs (`w <= 5`), residual `y − m`, signed features, by `mk × side × (m >= 0.9)`:

```
def sc(r; f): (map(f) | add / length) as $m | (map((f - $m) * (f - $m)) | add / length | sqrt) as $s | (map(r) | add / length) as $rm | (group_by(.d) | map(map(((f - $m) / $s) * ((r) - $rm)) | add)) as $c | ($c | add) as $S | [($S / length * 1000 | round / 10), ($S / ($c | map(. * .) | add | sqrt) * 100 | round / 100)];
```

P5 fast walk-forward (`wfq913.jsonl`): per side × market and date, sufficient statistics `Σ x (y − e)` and `Σ x² e (1 − e)` for the nine features; coefficient for test date `d` = sum over dates `< d` of the first ÷ (sum of the second + 1); test dates are `$D[5:]`; `P.aK = sig(lg(e) + Σ c x)`.

P6 full walk-forward (`wf913.jsonl`): the CLA-904 `fit` / `solve` / `dot` helpers (8 Newton steps, ridge 1 on columns 2+), `xv` = `[1, lg(e), features…]` per arm, 728 fits. Slow in jq (path updates on the Hessian): run it in the background and use P5 for iteration.

P7 scoring (`t4_wf_scores.jsonl`; same form on `wf913.jsonl` with `e = m` clipped to [0.005, 0.995]):

```
def tt(f): (group_by(.d) | map(map(f) | add)) as $c | ($c | length) as $C | (($c | add) / $C) as $m | (($c | map((. - $m) * (. - $m)) | add) / ($C - 1) | sqrt) as $sd | if $sd == 0 then 0 else ($m / ($sd / ($C | sqrt)) * 100 | round / 100) end;
def gn($k): [(((map((.e - .y) * (.e - .y)) | add / length) - (map((.P[$k] - .y) * (.P[$k] - .y)) | add / length)) * 1000000 | round / 100), tt(((.e - .y) * (.e - .y)) - ((.P[$k] - .y) * (.P[$k] - .y)))];
```

P8 90%+-only fit (report 6.4): `wfq913` leg rows with `m >= 0.9`, pooled markets, coefficient from earlier test dates only (0 when fewer than 50 training legs).

P9 buckets (`t3_buckets.json`) and Dec 26 cells: game-clustered SE

```
def cse(f): (map(f) | add / length) as $m | ((group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length);
```

Usage bands `>= 24` high, `<= 17` low; opponent bands `<= -1.5` stingy, `>= 1.5` soft; FT dependence `>= 1.3` / `<= 0.7`; periods `d <= 2026-12-13`, later, Dec 26.

P10 protected floors: `grep -h -E "KXNBA(PTS|REB|AST|3PT|PRA)PROT" R/CLA-794_scripts/u794.jsonl | cat ctg913.json - | jq -n -c`; ticker in `leg` with `:side`; ask `a`; same token parsing as P3; residual `y − a`.

P11 `tg913.jsonl`: `cat data/raw/nba_v2/summary/4019*.json | jq -c 'select(.header.competitions[0].date < "2026-12-27T08:00Z") | …'`; closing line = first `pickcenter` entry with `overUnder`; team FTA/FGA from `boxscore.teams[].statistics` (`freeThrowsMade-freeThrowsAttempted`, `fieldGoalsMade-fieldGoalsAttempted`), fouls from `fouls`.

P12 totals (`t5_totals.json`): games sorted by date; `ft_env_prior` from `ctg913.tp`; `ft_env_twin` from expanding team sums (own and allowed FTA / FGA, 8+ prior games each, minus 4 × expanding league rate, × 100); plain OLS t; tails at ±15 and ±20 of total − close; sweep of cuts 0…5; leave-one-team-out z; halves by game order; overtime flag from `R/CLA-611_scripts/hq611.jsonl` (any OT points or OT team FTA).

P13 selection (report 9.3): the CLA-904 `pick(f; $n)` helper with `.key` as the player id on `wfq913` YES legs with `m >= 0.9`.

## Traps met

- A jq array of the form `[X * 1000000 | round / 100, tt(...)]` pipes into both elements; parenthesise the first.
- An object construction with `(.header | keys?)` on a file with no `header` yields nothing at all, not a null field.
- `data/nba_factors/summary_slim/*.json` (2025-26) has keys `attendance, broadcasts, competitors, date, id, injuries, officials, plays, venue`: no odds, so no last-season totals test.
- `data/raw/nba_v2/summary/` has no files for the Dec 22, 23 or 26 slates and two for the sealed Dec 27 slate; filter on the header date.
- The Dec 28 and Dec 29 vendor snapshots aggregate sealed games. Their CSVs were not read. The `history/2025-26` files are named `*_12_29_2026.csv` but hold last season.
- Kalshi player tokens drop Jr./II/III and sometimes end in a position code (`DETKHUERTERSF`, `MINBHYLANDPG`).
- `CLA-147_scripts/` now holds only its README and prototype; `j611b.jsonl` is the surviving carrier of the CLA-147 as-of features (points-leg players, Dec 3–25).
- `python3 -c` and `python3 <file>` both need approval; `rm` of an own file under `reports/` works.
