# CLA-159 helper files

Everything here was produced with inline `jq` (Python, DuckDB and `jq -f` are refused in the headless worker). No database was opened. Inputs are other briefs' extracts, which trace back to `data/cbb/summaries/*.json` (ESPN summaries) and the forward-tracker log.

## Files

| File | Rows | What it is |
|---|---:|---|
| `tg159.jsonl` | 3,460 | One row per team side of 1,730 lined D1-vs-D1 NCAAB games, 2026-11-09 to 2026-12-23, both teams with 3+ earlier games |
| `pg159.jsonl` | 10,129 | Player-games with 6+ earlier games and 22+ mean minutes |
| `wf_box.jsonl` | 56 | Walk-forward cells on box-score total, team-total and spread tail legs |
| `wf_kalshi.jsonl` | 20 | Walk-forward cells on real Kalshi NCAAB total and spread legs (baseline = last pregame mid) |
| `wf_player.jsonl` | 42 | Walk-forward cells on player floor, NO-ceiling and breakout proxies |
| `cla159_foul_matchup_shadow.py` | — | Shadow prototype. Never executed |

## Field guide

`tg159.jsonl`: `id` (ESPN event), `d` (days since 1970-01-01, Eastern date), `day`, `s` (`h`/`a`), `tid`, `oid`, `neutral`, `ot`, `ou` (DraftKings total as stored by CLA-044), `spr` (this side's spread, negative = favoured), `itt` (implied team total), `pts`, `opts`, `tot`, `Lftr`, `Lpfr` (league rates before that date), `g`, `og` (earlier games for team and opponent), `ftr_o`, `ftr_d_opp`, `dfr`, `pfr_opp` (as-of shrunk rates), `ft_add`, `ft_mult`, `foul_add` (matchup values), `a_fta`, `a_fga`, `a_opf`, `a_n` (this game's realised FTA, FGA, fouls drawn, possessions).

`pg159.jsonl`: `id`, `d`, `aid`, `tm`, `hm`, `st`, realised `min`, `pts`, `fta`, `pf`; as-of `g`, `mm` (mean minutes), `mp` (mean points), `sp` (SD of points), `fta36`, `ftsh` (0.71 x FTA / points), `pf36`, `w` (last 10 point totals); game context `itt`, `spr`, `ou`; opponent and team as-of rates `opp_pfr`, `opp_ftr_d`, `tm_ftr_o`, `tm_dfr`.

`wf_*.jsonl`: `fam` = `LEG:feature` (player cells: `LEG:group:feature`), `n`, `days`, `hit`, `p0` (mean baseline), `ter` (thirds: `n`, `hit`, `p0`), `d31` (top minus bottom gap in hit minus baseline, date-clustered `se`, `z`), `h1`, `h2` (same gap in each half of the dates), `slope` (pooled slope per SD), `brier` (`b0` baseline, `b1` with the tercile correction, `del` = b1 - b0, date-clustered `se`, `z`).

## Build programs

`tg159.jsonl` from `../CLA-069_scripts/game_feats_2027.jsonl` (run with `jq -c`):

```
select(.d1 and .lined and .h.f != null and .a.f != null and .ou != null and .spread != null) | . as $g | ({s: "h", S: .h, O: .a, pts: .sh, opts: .sa, itt: ((.ou - .spread) / 2), spr: .spread}, {s: "a", S: .a, O: .h, pts: .sa, opts: .sh, itt: ((.ou + .spread) / 2), spr: (0 - .spread)}) | {id: $g.id, d: $g.dayn, day: $g.day, s, tid: .S.id, oid: .O.id, neutral: $g.neutral, ot: $g.ot, ou: $g.ou, spr, itt, pts, opts, tot: ($g.sh + $g.sa), Lftr: $g.L.ftr, Lpfr: $g.L.pfr, g: .S.f.g, og: .O.f.g, ftr_o: .S.f.ftr_o, ftr_d_opp: .O.f.ftr_d, dfr: .S.f.dfr, pfr_opp: .O.f.pfr, ft_add: (.S.f.ftr_o + .O.f.ftr_d - $g.L.ftr), ft_mult: (.S.f.ftr_o * .O.f.ftr_d / $g.L.ftr), foul_add: (.S.f.dfr + .O.f.pfr - $g.L.pfr), a_fta: .S.act.fta, a_fga: .S.act.fga, a_opf: .S.act.opf, a_n: .S.act.n}
```

`pg159.jsonl`: `cat ../CLA-069_scripts/pbp_game_2027.jsonl ../CLA-069_scripts/game_feats_2027.jsonl | jq -s -c` with a program that maps game id to the `pl` rows, walks the games grouped by `dayn`, emits each qualifying player row from the state before that date, then adds the date's rows to the state (minutes, points, points squared, FTA, fouls, last-10 window).

## Walk-forward harness (paste before the row mapping; input rows are `{fam, d, y, x}` plus `p` when a price baseline exists)

```
def mean: if length == 0 then null else (add / length) end;
def tsum($R): [0, 1, 2] | map(. as $t | ($R | map(select(.t == $t))) as $q | {n: ($q | length), hit: ($q | map(.y) | mean), p0: ($q | map(.p0) | mean)});
def cdiff($R): ($R | map(select(.t == 2))) as $A | ($R | map(select(.t == 0))) as $B | if ($A | length) < 5 or ($B | length) < 5 then null else ($A | map(.y - .p0) | mean) as $ma | ($B | map(.y - .p0) | mean) as $mb | ($A | length) as $na | ($B | length) as $nb | ($R | map(select(.t != 1)) | group_by(.d) | map(map(if .t == 2 then ((.y - .p0 - $ma) / $na) else (0 - ((.y - .p0 - $mb) / $nb)) end) | add) | map(. * .) | add | sqrt) as $se | {diff: ($ma - $mb), se: $se, z: (if $se > 0 then (($ma - $mb) / $se) else null end)} end;
def cbrier($R): ($R | length) as $n | ($R | map((.y - .p1) * (.y - .p1) - (.y - .p0) * (.y - .p0)) | add / $n) as $del | ($R | group_by(.d) | map((map((.y - .p1) * (.y - .p1) - (.y - .p0) * (.y - .p0)) | add) - (length * $del)) | map(. * .) | add | sqrt | . / $n) as $se | {b0: ($R | map((.y - .p0) * (.y - .p0)) | mean), b1: ($R | map((.y - .p1) * (.y - .p1)) | mean), del: $del, se: $se, z: (if $se > 0 then ($del / $se) else null end)};
def wf: (sort_by(.d) | group_by(.d)) as $days | reduce $days[] as $D ({xs: [], st: [{s: 0, n: 0}, {s: 0, n: 0}, {s: 0, n: 0}], pb: {s: 0, n: 0}, out: []}; . as $S | ($S.xs | sort) as $sx | ($sx | length) as $m | (if $m >= 150 then [$sx[($m / 3 | floor)], $sx[(2 * $m / 3 | floor)]] else null end) as $cut | (if $S.pb.n >= 150 then ($S.pb.s / $S.pb.n) else null end) as $pe | ($D | map(. as $r | (if $r.p != null then $r.p else $pe end) as $p0 | (if $cut == null then null elif $r.x <= $cut[0] then 0 elif $r.x <= $cut[1] then 1 else 2 end) as $t | $r + {p0: $p0, t: $t, p1: (if $p0 == null or $t == null then null else (($p0 + ($S.st[$t].s / ($S.st[$t].n + 100))) | if . > 0.999 then 0.999 elif . < 0.001 then 0.001 else . end) end)})) as $ev | .out += $ev | .xs += ($D | map(.x)) | .pb.s += ($D | map(.y) | add) | .pb.n += ($D | length) | reduce ($ev[] | select(.p0 != null and .t != null)) as $r (.; .st[$r.t].s += ($r.y - $r.p0) | .st[$r.t].n += 1)) | .out | map(select(.p1 != null));
```

`rep` (per `fam`) calls `wf`, then reports `tsum`, `cdiff` on all rows and on each half of the dates, a pooled slope, and `cbrier`. The programs must be pasted as one line.

Row mappings:

- Box totals: `y = tot < ou + D` (NO Over) or `tot > ou - D` (YES Over); `x = gfoul` or `gft` (sum of both sides' `foul_add` / `ft_add`).
- Team totals: `y = pts > itt - D` (floor) or `pts < itt + D` (NO ceiling); `x = ft_add`, `ft_mult` or `foul_add`.
- Spreads: favourite = side with `spr < 0`; `fm = pts - opts`, `sp = -spr`; `y = fm < sp + D` (NO favourite) or `fm > sp - D` (NO underdog); `x = ft_add(fav) - ft_add(dog)` or `gft`.
- Kalshi totals: `../CLA-119_scripts/kal_tot2.jsonl`, keep `2 * (la - lm) < 0.05`, `p = lm`, `y = hit`, join on `gid`.
- Kalshi spreads: `../CLA-090_scripts/legs_fl.jsonl` rows with `s == "ncaab"` and `m == "spread"`. Team side: strip `KXNCAAMBSPREAD-` and the date from `.e`, strip digits from the last ticker segment; home if the event string ends with that abbreviation, away if it starts with it. This reproduces the recorded result on 5,280 of 5,336 legs.
- Players: rows with `mp >= 8`; floors `pts >= 0.5 / 0.35 / 0.25 * mp`, NO ceilings `pts < 1.75 / 2 * mp`, breakout `pts >= 1.5 * mp`; groups ALL, HI (`fta36 >= 5`), LO (`fta36 < 2.5`); `x = opp_pfr`, `opp_ftr_d`, or `pm = fta36 * opp_ftr_d / Lftr`.

Controlled slopes use an inline OLS with a date-clustered sandwich (Gauss-Jordan inverse of X'X; regressors standardised). The same `def inv`, `def mm`, `def ols` appear in CLA-069's `q06_lpm.jq` family; here they were pasted inline.

## Traps met

- Inside a jq object, a quotient needs its own parentheses: `{r: ((a | add) / (b | add))}`.
- Four team rows have an empty box (`a_fga == 0`); filter before dividing.
- `pm` and `fta36` correlate 0.49 with the player's scoring mean, and ratio rungs are easier for higher scorers. Any player trait must be tested with the scoring mean controlled.
- The first dates of every walk-forward cell are burn-in (150 earlier rows for the cuts), so walk-forward cells have fewer legs than the controlled regressions on the same panel.
