# CLA-174 scripts and reproduction

Every number in the CLA-174 report came from single-line `jq` programs pasted inline. The runner refused `python3` (including the prototype's `--selftest`), DuckDB, `jq -f` and shell variables. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-174_scripts` and must be written out in full when pasting.

## Files

| File | What it is |
|---|---|
| `panel_ft.jsonl` | 31,103 graded forward-tracker legs, Dec 3–25: `l` leg, `se` series, `sd` side, `sp` sport, `d` slate date (PT, from the start time), `g` game code, `a` ask, `b` bid (own side), `c` production `cal_p`, `lead` minutes from last quote to start, `y` hit, `src` |
| `panel_dec26.jsonl` | 1,265 Dec 26 legs from `research/model_continuous/round_549/legs_dec26.csv`, same fields plus `lt` quote time and `tip`. Graded from ESPN box scores by round 549, not from Kalshi settlement |
| `wf_rows.jsonl` | 17,010 walk-forward test legs (tight, ask 0.80–0.98, width <= 5c): `a`, `mid`, `y`, `c1` series-and-side cell, `ntr1`/`ntr2` training counts, `p_pool`, `p_s1` (ask + series-side correction), `p_s1m` (mid + correction), `p_s2`, `p_s2m` (series-side-band cells), `o1`, `o1m` trailing cell gaps |
| `cla174_series_tight_monitor.py` | Prototype classifier and nightly monitor. **Not executed.** First test: `python3 cla174_series_tight_monitor.py --selftest` must print `selftest ok` |

Shared helper used by most programs (date-clustered gap of outcome minus a price `f`):

```
def r4: (.*10000|round/10000); def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n: $n, D: $D, hit: (map(.y)|add/$n|r4), p: (map(f)|add/$n|r4), gap: ($r|r4), se: (if $D > 1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end), brier: (map((.y - f)*(.y - f))|add/$n|r4)};
```

## P1. Tracker panel (writes `panel_ft.jsonl`)

```
jq -s -c '(map(select(.ticker != null and (.result == "yes" or .result == "no"))) | reduce .[] as $r ({}; .[$r.ticker] = $r.result)) as $R | map(select(.l != null)) | map(. + {res: $R[(.l | split(":")[0])]}) | map(select(.res != null and .a != null and .b != null)) | .[] | {l, se: (.l|split("-")[0]), sd: .side, sp: .sport, d: .tip[0:10], g: (.l|split("-")[1]), a, b, c, lead: .lead_min, y: (if .res == .side then 1 else 0 end), src: "ft"}' research/forward_tracker/results.jsonl research/claude_architect/reports/CLA-097_scripts/ft_micro.jsonl > S/panel_ft.jsonl
```

## P2. Dec 26 slice (writes `panel_dec26.jsonl`)

The CSV has CRLF line ends; without the `gsub` every row is dropped.

```
jq -R -c 'select(startswith("KX")) | gsub("\r"; "") | split(",") | select(length == 20) | select(.[19] == "" and .[18] != "") | {l: (.[0] + ":" + .[1]), se: (.[0]|split("-")[0]), sd: .[1], sp: .[2], d: .[7], g: (.[0]|split("-")[1]), a: (.[9]|tonumber), b: (if .[10] == "" then null else (.[10]|tonumber) end), c: (if .[12] == "" then null else (.[12]|tonumber) end), lt: .[13][0:19], tip: .[14][0:19], y: (.[18]|tonumber), src: "r549"}' research/model_continuous/round_549/legs_dec26.csv > S/panel_dec26.jsonl
```

## P3. Tight against wide by series (report 3.1)

`jq -s -c '<helper> map(select(.a >= 0.80 and .a <= 0.98)) | map(. + {w: (((.a - .b)*100)|round), mid: ((.a + .b)/2)}) | map(. + {tight: (.w <= 5)}) | (group_by(.se) | map({series: .[0].se, tight_ask: (map(select(.tight))|st(.a)), tight_mid: (map(select(.tight))|st(.mid)), wide_ask: ((map(select(.tight|not))) | if length > 0 then st(.a) else null end), wide_mid: ((map(select(.tight|not))) | if length > 0 then st(.mid) else null end)}))[]' S/panel_ft.jsonl S/panel_dec26.jsonl`

Variants: pooled, and `select(.sp != "ncaab")` for NBA + NHL. Width buckets (3.2): group on `w` as 1, 2, 3, 4, 5, 6–7, 8+ within `ncaab` and not-`ncaab`. Floors (3.3): `.a >= F and .a <= 0.98 and .w <= 5`, by side; 99c legs: `.a > 0.98` grouped by width 1, 2–5, 6+. Blocks (3.4): `d < "2026-12-11"`, `< "2026-12-19"`, else.

## P4. Walk-forward rows (writes `wf_rows.jsonl`)

```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; def band: if . < 0.85 then "b1" elif . < 0.90 then "b2" elif . < 0.95 then "b3" else "b4" end; (map(select(.a >= 0.80 and .a <= 0.98 and ((.a-.b)*100|round) <= 5)) | map(. + {mid: ((.a+.b)/2), c1: (.se + "|" + .sd), c2: (.se + "|" + .sd + "|" + (.a|band))})) as $all | ($all|map(.d)|unique) as $ds | $ds[] as $d | ($all|map(select(.d < $d))) as $tr | select(($tr|map(.d)|unique|length) >= 3) | (($tr|map(.y - .a)|add)/($tr|length)) as $pool | ($tr|group_by(.c1)|map({key: .[0].c1, value: {n: length, da: (map(.y-.a)|add/length), dm: (map(.y-.mid)|add/length)}})|from_entries) as $t1 | ($tr|group_by(.c2)|map({key: .[0].c2, value: {n: length, da: (map(.y-.a)|add/length), dm: (map(.y-.mid)|add/length)}})|from_entries) as $t2 | $all[] | select(.d == $d) | ($t1[.c1] // {n:0,da:0,dm:0}) as $x | ($t2[.c2] // {n:0,da:0,dm:0}) as $z | {l, se, sd, sp, d, g, a, mid, y, src, c1, ntr1: $x.n, ntr2: $z.n, p_pool: ((.a + $pool)|clip), p_s1: ((.a + ($x.n/($x.n+200))*$x.da)|clip), p_s1m: ((.mid + ($x.n/($x.n+200))*$x.dm)|clip), p_s2: ((.a + ($z.n/($z.n+200))*$z.da)|clip), p_s2m: ((.mid + ($z.n/($z.n+200))*$z.dm)|clip), o1: $x.da, o1m: $x.dm}' S/panel_ft.jsonl S/panel_dec26.jsonl > S/wf_rows.jsonl
```

## P5. Scoring (report 3.5)

Brier `map((f - .y)*(f - .y))|add/length`, log loss, and the paired date-clustered difference:

```
def cdiff(f; g): (group_by(.d) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, se: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N) else null end), D: $D};
```

applied as `cdiff(.mid; .a)`, `cdiff(.p_s1; .a)`, `cdiff(.p_s1m; .mid)`, `cdiff(.p_s2m; .mid)` on: all rows; `.sp != "ncaab"`; `.sp == "ncaab"`; `.sp != "ncaab" and .a >= 0.90`; `.d == "2026-12-26"`; and `group_by(.se)`.

## P6. Persistence (report 3.6)

- Trailing class: rows with `ntr1 >= 200`, grouped by `o1m` (>= 0.01, <= -0.01, between), then `st(.mid)`.
- Halves: tight legs, cell = `se|sd`, H1 `d < "2026-12-15"`, H2 `d < "2026-12-26"`, D26; cells with >= 100 legs per half (>= 30 on Dec 26); Pearson correlation of cell gaps and a same-sign count.

## P7. Settled placed contracts (report 4.1)

Input `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl`; filter `.ask >= 0.80 and .ask <= 0.98` and `.sport|test("nba|nfl|nhl|cbb|cfb|mlb")` (college sports are labelled `cbb` and `cfb` there); cell `series|side`; `st` keyed on `.date` with price `.ask`. Walk-forward: training rows `date < d`, at least 500; `p = ask + n/(n+K) * mean(y - ask)` for K = 200 and 50; family cell = sport plus PROT / TEAMTOTAL / TOTAL / SPREAD / GAME / PROP plus side.

## P8. Placed legs with a width (report 4.2)

Input `research/loss_autopsy/legs_all.jsonl`; rows with `.spread != null`, ask 0.80–0.98, result `hit` or `miss`, core sports; `group_by(.ticker + "|" + .side) | map(min_by(.placed))`; `w = (.spread*100)|round`; groups by width and by sport plus PROT / LINE / PROP plus side.

## P9. Dec 26 finals and named examples (report 4.3, 4.4)

```
cat data/raw/grading/espn_nba_40191018[7-9].json data/raw/grading/espn_nba_40191019[0-4].json data/raw/grading/espn_nhl_40189299[4-9].json data/raw/grading/espn_nhl_40189300[0-4].json | jq -c '.header.competitions[0] as $c | {id: .header.id, date: $c.date, st: $c.status.type.name, away: ($c.competitors|map(select(.homeAway=="away"))[0] | {t: .team.abbreviation, s: (.score|tonumber), ls: (.linescores // [] | map(.displayValue))}), home: ($c.competitors|map(select(.homeAway=="home"))[0] | {t: .team.abbreviation, s: (.score|tonumber), ls: (.linescores // [] | map(.displayValue))}), ou: (.pickcenter[0].overUnder // null)}'
```

NFL WAS@MIN is `data/raw/grading/espn_nfl_401873147.json`; bowls are `data/raw/cfb/summary/401874420.json` and `401874422.json`. Player lines: `.boxscore.players[].statistics[]` with `.labels` and `.athletes[].stats`; NBA prop stat values are column 17 (`stat_value`) of the round 549 CSV. The 45 examples were then graded by hand against these values.

## P10. NHL base rates (report 4.5)

```
cat research/claude_architect/reports/CLA-084_scripts/g_hist.jsonl research/claude_architect/reports/CLA-084_scripts/g_2026.jsonl | jq -s -c 'map(select(.src == "g" and .tot != null and .hg != null)) | map(. + {T: (.fin // .tot)}) | group_by(.s) | map({s: .[0].s, n: length, ge10: (map(select(.T >= 10))|length), no_o95: ((map(select(.T < 10))|length)/length), yes_o25: ((map(select(.T > 2))|length)/length), no_o105: ((map(select(.T < 11))|length)/length)})'
```

## Golden values

| Check | Value |
|---|---|
| `panel_ft.jsonl` rows / `panel_dec26.jsonl` rows / `wf_rows.jsonl` rows | 31,103 / 1,265 / 17,010 |
| NBA + NHL, ask 0.80–0.98, width <= 5c | n 11,347; hit 0.8792; ask 0.8854; gap −0.0062 (SE 0.0043) |
| NBA + NHL, ask 0.80–0.98, width > 5c | n 373; hit 0.7265; ask 0.9066; gap −0.1800 (SE 0.0340) |
| NBA + NHL, width >= 8c | n 237; hit 0.6371; ask 0.9087 |
| Walk-forward, all: Brier ask / mid / `p_s1m` | 0.09728 / 0.09721 / 0.09738 |
| `cdiff(.p_s1m; .mid)`, all | +0.00017 (SE 0.00008), 19 dates |
| Half-to-half correlation of cell gaps | −0.2063 over 13 cells, 5 same sign |
| Dec 26 tight legs | n 829; hit 0.8878; ask 0.8880; mid 0.8789 |
| Dataset A walk-forward, K = 200 | Brier ask 0.10062, corrected 0.10065; n 5,666; 30 dates |
| Placed legs with width | <= 5c: n 1,163, gap −0.0116; > 5c: n 42, gap −0.1169 |
| NHL NO Over 9.5 by season | 0.9238, 0.9261, 0.9291, 0.9233 (2026-27 to Dec 22) |

## Traps met

- `series_table.json` (GB-145) holds counts per series only, not leg-level rows, so the 5:00 PM PT universe cannot be re-graded leg by leg.
- The GB-145 snapshot was taken with 11 of 19 open core-sport games in play; compare its asks with pre-game hit rates only after checking start times.
- `research/live_game/capture/` had no `2026-12-27.jsonl` at 1:10 AM PT, so Dec 26 evening finals came from `data/raw/grading/`.
- `h2` in an early cell table included Dec 26; the correlation program splits Dec 26 out. The report uses the split version.
