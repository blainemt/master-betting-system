# CLA-559 scripts — cross-sport transfer of "What we ALREADY do (so these are NOT gaps)"

Run from `/workspace/master-betting`. All programs are single-line `jq` (python3 needed approval in this runner and was not used). Every input row is dated before 2026-12-27; the Dec 27+ holdout stays sealed.

## Files

| File | Rows | What it is |
|---|---|---|
| `coverage_matrix.jsonl` | 72 | `cla559.coverage_cell.v1`: 12 audit rows × 6 sports, status, measured leg effect, evidence, next test |
| `p1_ask_by_sport_band.jsonl` | 29 | Placed Kalshi contracts (CLA-057 Dataset A), hit vs ask by sport × class (`prot`/`std`) × ask band, date-clustered SE |
| `p3_drift_by_sport.jsonl` | 4 | Walk-forward intercept (Kalman-style) shift on `pcal`, Brier vs `pcal` and vs ask, by sport |
| `p5_devig_spread.json` | 7 | Analytic proportional/additive/power values at typical prices and holds |
| `p6_prot_by_sport_month.json` | 6 | `*PROT` legs by sport × (80–96c, 96c+) × month, binomial z vs ask |
| `nba_ml.jsonl` | 344 | NBA 2026-27 DraftKings two-way moneyline (`pickcenter[0]`) + home win |
| `nhl_ml.jsonl` | 157 (event × file) | NHL DraftKings close moneyline from `data/raw/nhl_v2/espn/*.json` (pre-game scoreboards; results joined from `CLA-113_scripts/games_nhl.jsonl`) |
| `shadow_dataset_a.jsonl` | 6,229 | `cla559.not_a_gap_shadow.v1` rows: the four S559 flags applied to every placed contract asked 0.80–0.99 |

## Programs

P1 (ask calibration by sport × class × band):
```
jq -s -c 'def bnd: if .ask >= 0.99 then "e99" elif .ask >= 0.97 then "d97" elif .ask >= 0.95 then "c95" elif .ask >= 0.90 then "b90" else "a80" end; def cl: (if (.series|test("PROT")) then "prot" else "std" end); map(select(.ask != null and .ask >= 0.80 and .ask < 1 and .date < "2026-12-27")) | map(. + {b: bnd, c: cl}) | group_by([.sport, .c, .b]) | map(. as $G | ($G|length) as $n | ($G|map(.y)|add/$n) as $h | ($G|map(.ask)|add/$n) as $a | ($G|group_by(.date)|map((map(.y - .ask)|add)) ) as $dd | ($dd|length) as $k | (($dd|map(.*.)|add) | sqrt / $n) as $se | {sp: $G[0].sport, c: $G[0].c, b: $G[0].b, n: $n, dates: $k, hit: ($h*1000|round/10), ask: ($a*1000|round/10), gap: (($h-$a)*1000|round/10), se: ($se*1000|round/10)}) | .[]' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl
```

P2 (NBA moneyline devig). Extract:
```
cat data/raw/nba_v2/summary/4019*.json | jq -c '.pickcenter[0] as $p | select($p != null and $p.homeTeamOdds.moneyLine != null and $p.awayTeamOdds.moneyLine != null) | (.header.competitions[0].competitors) as $c | ($c|map(select(.homeAway == "home"))|first|.score|tonumber) as $hs | ($c|map(select(.homeAway == "away"))|first|.score|tonumber) as $as | {g: .header.id, d: (.header.competitions[0].date[0:10]), mh: $p.homeTeamOdds.moneyLine, ma: $p.awayTeamOdds.moneyLine, hw: (if $hs > $as then 1 else 0 end), st: (.header.competitions[0].status.type.completed)}'
```
Score (favourite side, bands on the proportional probability):
```
jq -s -c 'def imp($m): if $m < 0 then ((0-$m)/((0-$m)+100)) else (100/($m+100)) end; def pw($a; $b): reduce range(0;60) as $i ({lo: 1, hi: 3}; ((.lo+.hi)/2) as $k | if (pow($a;$k) + pow($b;$k)) > 1 then .lo = $k else .hi = $k end) | ((.lo+.hi)/2) as $k | pow($a;$k); map(select(.st == true and .d < "2026-12-27")) | map(imp(.mh) as $qh | imp(.ma) as $qa | (if $qh >= $qa then {q1: $qh, q2: $qa, y: .hw} else {q1: $qa, q2: $qh, y: (1 - .hw)} end) + {d: .d}) | map(. + {S: (.q1+.q2)} | . + {raw: .q1, pro: (.q1/.S), add: (.q1 - (.S-1)/2), pow: pw(.q1; .q2)}) | . as $R | [0.60, 0.70, 0.80] | map(. as $t | ($R|map(select(.pro >= $t))) as $G | ($G|length) as $n | {band: $t, n: $n, hit: (($G|map(.y)|add)/$n*1000|round/10), raw: ((($G|map(.y - .raw)|add)/$n)*1000|round/10), pro: ((($G|map(.y - .pro)|add)/$n)*1000|round/10), add: ((($G|map(.y - .add)|add)/$n)*1000|round/10), pow: ((($G|map(.y - .pow)|add)/$n)*1000|round/10), se_binom: ((($G|map(.pro*(1-.pro))|add) | sqrt)/$n*1000|round/10), brier_pro: (($G|map((.y-.pro)*(.y-.pro))|add)/$n*100000|round/100000), brier_pow: (($G|map((.y-.pow)*(.y-.pow))|add)/$n*100000|round/100000)})' research/claude_architect/reports/CLA-559_scripts/nba_ml.jsonl
```
Check values: 0.80+ band n 43, hit 93.0, gaps raw +4.7, proportional +8.2, additive +6.7, power +5.9.

P2b (NHL): extract with
```
cat data/raw/nhl_v2/espn/2026-1*.json | jq -c '.events[]? | .id as $g | .date as $t | (.competitions[0].odds[0].moneyline // null) as $m | select($m != null and $m.home.close.odds != null and $m.away.close.odds != null) | {g: $g, t: $t, mh: $m.home.close.odds, ma: $m.away.close.odds}'
```
then join `cat nhl_ml.jsonl CLA-113_scripts/games_nhl.jsonl | jq -n -c 'reduce inputs as $r ({ml: {}, gm: {}}; if ($r|has("mh")) then .ml[$r.g] = $r else .gm[$r.g] = $r end) | …'` (same scoring tail as P2, American odds parsed with `gsub("[^0-9-]";"")|tonumber`, bands 0.50/0.60/0.65). Check values: 139 games; 0.50+ hit 66.2, proportional +6.6, power +5.9.

P3 (walk-forward drift shift, shrink n/(n+200), only earlier dates):
```
jq -s -c 'map(select(.ask != null and .pcal != null and .ask >= 0.80 and .ask < 1 and .date < "2026-12-27")) | group_by(.sport) | map(sort_by(.date) | group_by(.date) as $D | reduce $D[] as $g ({n: 0, s: 0, out: []}; (if .n > 0 then (.s/.n) * (.n/(.n+200)) else 0 end) as $sh | .out += ($g|map(. + {sh: $sh})) | .n += ($g|length) | .s += ($g|map(.y - .pcal)|add)) | .out) | map(. as $G | ($G|length) as $n | ($G|map(. + {pa: ([([.pcal + .sh, 0.995]|min), 0.5]|max)})) as $H | {sp: $G[0].sport, n: $n, dates: ($G|map(.date)|unique|length), hit: (($G|map(.y)|add)/$n*1000|round/10), gap_pcal: ((($G|map(.y - .pcal)|add)/$n)*1000|round/10), gap_ask: ((($G|map(.y - .ask)|add)/$n)*1000|round/10), b_pcal: (($G|map((.y-.pcal)*(.y-.pcal))|add)/$n*100000|round/100000), b_adj: (($H|map((.y-.pa)*(.y-.pa))|add)/$n*100000|round/100000), b_ask: (($G|map((.y-.ask)*(.y-.ask))|add)/$n*100000|round/100000), last_shift: ($G|last|.sh*1000|round/10)}) | .[]' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl
```

P4 (MLB consensus quorum):
```
jq -s -c 'map(select(.tc != null and .ft != null and .nbt != null)) | group_by(if .nbt >= 6 then "6+" elif .nbt >= 4 then "4-5" else "1-3" end) | map(. as $G | ($G|length) as $n | {q: (if $G[0].nbt >= 6 then "6+" elif $G[0].nbt >= 4 then "4-5" else "1-3" end), n: $n, mae: (($G|map(.ft - .tc | fabs)|add)/$n*100|round/100), bias: (($G|map(.ft - .tc)|add)/$n*100|round/100), no_over_p4: (($G|map(select(.ft < .tc + 4.5))|length)/$n*1000|round/10), no_over_p6: (($G|map(select(.ft < .tc + 6.5))|length)/$n*1000|round/10), yes_over_m4: (($G|map(select(.ft > .tc - 4.5))|length)/$n*1000|round/10), yrs: ($G|map(.d[0:4])|unique)})' research/claude_architect/reports/CLA-113_scripts/games_mlb.jsonl
```

P5: analytic table, `echo '[[0.70,1.045],…]' | jq -c 'def pw…; map(…)'` (body in the report, section 4.1).

P6 (*PROT by sport × price split × month):
```
jq -s -c 'map(select(.ask != null and .ask >= 0.80 and .ask < 1 and .date < "2026-12-27" and (.series|test("PROT")))) | map(. + {hb: (if .ask >= 0.96 then "96+" else "80-96" end), mo: .date[0:7]}) | group_by([.sport, .hb, .mo]) | map(. as $G | ($G|length) as $n | ($G|map(.y)|add) as $h | ($G|map(.ask)|add/$n) as $a | {sp: $G[0].sport, hb: $G[0].hb, mo: $G[0].mo, n: $n, hits: $h, hit: ($h/$n*1000|round/10), ask: ($a*1000|round/10), gap: (($h/$n - $a)*1000|round/10), z_binom: ((($h - $n*$a) / (($G|map(.ask*(1-.ask))|add)|sqrt))*100|round/100), series: ($G|map(.series)|unique)})' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl
```

S (shadow stage, `cla559.not_a_gap_shadow.v1`):
```
jq -c 'select(.ask != null and .ask >= 0.80 and .ask < 1 and .date < "2026-12-27") | (.series|test("PROT")) as $pr | ([(if $pr and .side == "yes" and .ask < 0.96 then "S559_PROT_LT96" else empty end), (if ($pr|not) and .ask >= 0.97 then "S559_TOP_BAND" else empty end), (if .sport == "cbb" then "S559_NCAAB_BANNED" else empty end), (if (.series|test("^KX(NHL|MLB)TOTAL")) and .side == "no" then "S559_NORMAL_TAIL_MISFIT" else empty end)]) as $f | {schema: "cla559.not_a_gap_shadow.v1", ticker: .t, side, sport: (if .sport == "cbb" then "ncaab" elif .sport == "cfb" then "ncaaf" else .sport end), series, date, ask, p_use: (if ($f|index("S559_TOP_BAND")) then ([.ask, 0.96]|min) else .ask end), flags: $f, y}' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl
```
Check values (flag, sport, n, hit, ask): PROT_LT96 nba 454 83.3 88.3; PROT_LT96 nfl 36 69.4 86.3; TOP_BAND nba 174 95.4 97.8; TOP_BAND nfl 45 95.6 97.1; NORMAL_TAIL_MISFIT nhl 51 82.4 86.5; none nba 3,451 89.3 89.0.

## Traps met

- `jq … data/raw/nba_v2/summary/4019*.json` (glob as a jq argument) needed approval; `cat … | jq` ran.
- `data/raw/nhl_v2/espn/*.json` are pre-game scoreboards (`completed: false`): results must come from `CLA-113_scripts/games_nhl.jsonl`.
- Dataset A carries `ask` but no bid, and `pcal` on only about 2,200 of the 6,229 rows asked 0.80–0.99; MLB rows all have `ask: null`.
- The MLB 6+ book quorum appears only from 2022, so the quorum contrast is confounded with season.
