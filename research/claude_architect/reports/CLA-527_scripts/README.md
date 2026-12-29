# CLA-527 scripts: cross-sport whistle split-half, decomposition and halftime analog

Run from `/workspace/master-betting` as single-line inline jq (the parallel runner refuses `python3` and `jq -f`). All outputs below were produced by exactly these programs on 2026-12-28 between 01:05 and 01:12 PT. Holdout: every row with date ≥ 2026-12-27 (UTC) is dropped at the normalisation step.

## Extracts

### E1 NBA per-period fouls, FTA, line scores, close -> `nba_half.jsonl` (344 rows)
```
cat data/raw/nba_v2/summary/4019*.json | jq -c '(.header.competitions[0]) as $c | {gid: $c.id, d: $c.date[0:10], ou: (.pickcenter[0].overUnder // null), ls: ([$c.competitors[] | select(.homeAway == "home") | [.linescores[]?.displayValue | tonumber]] | first), la: ([$c.competitors[] | select(.homeAway == "away") | [.linescores[]?.displayValue | tonumber]] | first), pf: ([.plays[]? | select((.type.text | test("Foul")) and ((.type.text | test("Turnover|Technical")) | not)) | .period.number] | reduce .[] as $p ([0,0,0,0,0]; .[([$p,5] | min) - 1] += 1)), fta: ([.plays[]? | select(.type.text | test("Free Throw")) | .period.number] | reduce .[] as $p ([0,0,0,0,0]; .[([$p,5] | min) - 1] += 1))}' > research/claude_architect/reports/CLA-527_scripts/nba_half.jsonl
```
Check: game 401909088 gives 12+11+10+15 = 48 fouls, equal to CLA-344 `nba344.pf`.

### E2 NFL / E3 NCAAF accepted penalties per quarter -> `nfl_half.jsonl` (89), `cfb_half.jsonl` (314)
```
cat data/raw/grading/espn_nfl_*.json | jq -c '(.header.competitions[0]) as $c | [.drives.previous[]?.plays[]? | select(((.type.text // "") == "Penalty") or ((.text // "") | test("PENALTY"))) | select(((.text // "") | test("declined|offset|Offset|DECLINED")) | not) | .period.number] as $P | {gid: $c.id, d: $c.date, ou: (.pickcenter[0].overUnder // null), sp: (.pickcenter[0].spread // null), ls: ([$c.competitors[] | select(.homeAway == "home") | [.linescores[]?.displayValue | tonumber]] | first), la: ([$c.competitors[] | select(.homeAway == "away") | [.linescores[]?.displayValue | tonumber]] | first), pen: ($P | reduce .[] as $p ([0,0,0,0,0]; .[([$p,5] | min) - 1] += 1)), np: ([.drives.previous[]?.plays[]?] | length)}' > research/claude_architect/reports/CLA-527_scripts/nfl_half.jsonl
```
NCAAF: same program over `cat data/raw/cfb/summary/*[0-9].json`, adding `st: $c.status.type.completed`. Means: NFL 12.2 accepted penalties per game, NCAAF 11.7.

## Normalised half tables (holdout filter here)
- NBA -> `h_nba.jsonl`: `select(.d < "2026-12-27" and .ou != null and (.ls|length) >= 4 and (.la|length) >= 4)`; `w1 = pf[0]+pf[1]`, `w2 = pf[2]+pf[3]`, `w3 = pf[2]`, `f1/f2` FTA halves, `s1/s2` combined points by half (Q3+Q4 only for s2), `mg3` margin after Q3.
- NFL / NCAAF -> `h_nfl.jsonl`, `h_cfb.jsonl`: same split on `pen`; NCAAF also `.st`.
- NHL -> `h_nhl.jsonl`:
```
cat research/claude_architect/reports/CLA-246_scripts/res26.jsonl research/claude_architect/reports/CLA-517_scripts/nhl_pen_g.jsonl | jq -c -n 'reduce inputs as $r ({}; if ($r | has("com")) then .[($r.g | tostring)].p = $r else .[($r.gid | tostring)].r = $r end) | to_entries[] | .value | select(.p != null and .r != null) | select(.r.d < "2026-12-27") | (.p.com | to_entries | map(.value)) as $c | ($c | map(.p1) | add // 0) as $w1 | ($c | map(.mn + .mj + .ms) | add // 0) as $wt | {sp: "NHL", gid: .r.gid, d: .r.d, w1: $w1, w2: ([$wt - $w1, 0] | max), wn: .p.n, ppo: (.r.ppo_h + .r.ppo_a), tot: (.r.hg + .r.ag), ot: .r.ot}' > research/claude_architect/reports/CLA-527_scripts/h_nhl.jsonl
```
- NCAAB -> `h_ncaab.jsonl` (2,106 regulation games):
```
cat research/claude_architect/reports/CLA-148_scripts/ncaab_g.jsonl research/claude_architect/reports/CLA-061_scripts/pbp_marks.jsonl research/claude_architect/reports/CLA-061_scripts/feat.jsonl | jq -c -n 'reduce inputs as $r ({}; if ($r | has("refs")) then .[$r.gid].g = $r elif ($r | has("pf1h")) then .[$r.id].m = $r elif ($r | has("tres")) then .[$r.id].f = $r else . end) | to_entries[] | .value | select(.g != null and .m != null and .f != null) | select(.f.day < "2026-12-27" and (.f.ot | not) and .g.pf != null and .f.ou != null) | {sp: "NCAAB", gid: .g.gid, d: .f.day, ou: .f.ou, w1: (.m.pf1h | add), w2: (.g.pf - (.m.pf1h | add)), s1: (.m.half | add), s2: ((.m.reg | add) - (.m.half | add)), tot: .f.tot, ot: false}' > research/claude_architect/reports/CLA-527_scripts/h_ncaab.jsonl
```

## Shared jq definitions (paste in front of each analysis program)
```
def cor($a; $b): ($a | length) as $n | ($a | add / $n) as $ma | ($b | add / $n) as $mb | ([range(0; $n)] | map(($a[.] - $ma) * ($b[.] - $mb)) | add) / (($a | map((. - $ma) * (. - $ma)) | add | sqrt) * ($b | map((. - $mb) * (. - $mb)) | add | sqrt));
def zs($a): ($a | add / length) as $m | ($a | map((. - $m) * (. - $m)) | add / length | sqrt) as $s | $a | map((. - $m) / $s);
def inv: length as $n | [range(0; $n) as $i | .[$i] + [range(0; $n) as $j | if $i == $j then 1 else 0 end]] | reduce range(0; $n) as $c (.; (.[$c][$c]) as $pv | .[$c] = (.[$c] | map(. / $pv)) | .[$c] as $pr | reduce range(0; $n) as $r (.; if $r == $c then . else (.[$r][$c]) as $f | .[$r] = ([.[$r], $pr] | transpose | map(.[0] - $f * .[1])) end)) | map(.[$n:]);
def ols($X; $y): ($X[0] | length) as $k | ($X | length) as $n | ([range(0; $k) as $i | [range(0; $k) as $j | ([range(0; $n)] | map($X[.][$i] * $X[.][$j]) | add)]] | inv) as $A | [range(0; $k) as $i | ([range(0; $n)] | map($X[.][$i] * $y[.]) | add)] as $v | [range(0; $k) as $i | ([range(0; $k)] | map($A[$i][.] * $v[.]) | add)] as $b | [range(0; $n) as $t | $y[$t] - ([range(0; $k)] | map($X[$t][.] * $b[.]) | add)] as $e | [range(0; $k) as $i | [range(0; $k) as $j | ([range(0; $n)] | map($X[.][$i] * $X[.][$j] * $e[.] * $e[.]) | add)]] as $M | [range(0; $k) as $i | [range(0; $k) as $j | ([range(0; $k) as $p | range(0; $k) as $q | $A[$i][$p] * $M[$p][$q] * $A[$q][$j]] | add)]] as $V | ($y | add / $n) as $my | {b: $b, se: [range(0; $k) | $V[.][.] | sqrt], r2: (1 - ($e | map(. * .) | add) / ($y | map((. - $my) * (. - $my)) | add))};
```
`inv` is Gauss-Jordan without pivoting; safe here because every regressor is z-scored plus an intercept. `ols` returns HC0 standard errors. (The saved outputs round b and se to 0.01 and r2 to 0.001.)

## Analysis passes
- **P1 split-half -> `out_rel.json`.** Over all five `h_*.jsonl`, `group_by(.sp)`: `r12 = cor(w1; w2)`, Fisher SE `1/sqrt(n-3)`, week-demeaned r (ISO week of `d`), full-game reliability `2r/(1+r)` (NHL: `rho1 = (r^2 + sqrt(r^4 + 8 r^2))/4`, `rho3 = 3 rho1/(1 + 2 rho1)`), game whistle mean, SD and Poisson SD; NBA also `cor(w1; w3)` and `cor(f1; f2)`.
- **P2 halftime link -> `out_live.json`.** NBA, NCAAB, NFL, NCAAF: `ols([1, z(ou), z(s1), z(w1)]; s2)`, oracle `ols([1, z(ou), z(s1), z(w2)]; s2)`, projection `ols([1, z(w1)]; w2)`, NBA FTA variant.
- **P3 NCAAB decomposition -> `out_ncaab_decomp.json`.** Join `h_ncaab` + CLA-238 `crew_ncaab.jsonl` (`zw` non-null) + CLA-344 `g344.jsonl` (`xh + xa`); n 1,479. Fits: W on crew; W on team; W on crew, team, close; w2 on w1, crew, team; s2 on close, s1, w1 with and without crew and team.
- **P4 NCAAB margin control -> `out_ncaab_margin.json`.** Adds `|half[0]-half[1]|` from `pbp_marks`. (Its last block, `s2_minus_last2min_ctrl`, multiplies the late-foul count by 0 and so duplicates the margin fit; ignore it.)
- **P5 NHL decomposition -> `out_nhl_decomp.json`.** Sort `res26` by date and run a reduce over as-of team PP taken/drawn, shrunk `(sum + 10*3.2)/(n + 10)`, expected `x = (H_tk + A_dr)/2 + (A_tk + H_dr)/2`; keep games with both teams n ≥ 10, CLA-341 `gz.z` non-null and in `h_nhl` (n 326). Fits: ppo on crew; on team; on both; w2 on w1; w2 on w1, crew, team.
- **P6 NBA decomposition -> `out_nba_decomp.json`.** Join `h_nba` + CLA-427 `gt.jsonl` (`sp == "nba"`, `z`) + CLA-344 `nba344.jsonl` (`w` non-null); n 266. Same fits as P3.
- **P7 walk-forward -> `out_live_wf.json`.** For NCAAB (fold starts 2026-11-22, 12-01, 12-09, 12-16, end 12-24) and NBA (11-15, 11-29, 12-08, 12-17, end 12-27): fit `s2 ~ [1, ou, s1]` (base) and `[1, ou, s1, w1]` (challenger) on games before the fold; line `L = s1 + base_pred + 1.2816 * base_rsd`; outcome NO = `s1 + s2 <= L`; probabilities from a normal CDF (Abramowitz-Stegun 26.2.17) with each model's own mean and residual SD; Brier per fold; high/low split at the training mean of w1. Pooled hit rates in the report come from a follow-up jq over `out_live_wf.json` (`hit_hiw * n_hiw` sums).

## Traps found
- **Split-half reliability understates the stable part when within-game compensation exists** (NBA: controlled second-half-on-first-half slope −0.34). Use it as a bound only when that slope is ≥ 0.
- ESPN NBA play types include both "Offensive Foul" and "Offensive Foul Turnover" for the same event; count only the first.
- The NHL `research/nhl/cos050_cos051_2026-12-22/phys/` folder is no longer on disk; per-period penalties survive only in CLA-517 `nhl_pen_g.jsonl` (`p1`). Per-period NHL goals are not available.
- A jq object field of the form `{k: f(x) as $v | ...}` fails to compile ("unexpected as"); wrap it in parentheses.
