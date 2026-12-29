# CLA-033 reproduction notes

Run from the repo root. Read-only on `data/`. Writes only into this folder. No SQLite, no network.
Each command was run by hand on 2026-12-26; this file was not executed as a script.
The runner accepts only single-line jq programs with no apostrophes and no `#`.

`OUT=research/claude_architect/reports/CLA-033_scripts`

## 1. Per-player per-quarter counts, 2025-26 (`pq_2025_26.jsonl`, 26,821 rows)

```
cat data/nba_factors/summary_slim/*.json | jq -c 'def per(f): [range(1;6) as $q | (map(select(.p == $q) | f) | add // 0)]; . as $g | [$g.plays[]? | select((.ath | length) > 0) | (if .p > 4 then 5 else .p end) as $p | (.t // "") as $t | (.x // "") as $x | (if ($t | test("Rebound")) then {id: .ath[0], p: $p, k: "r"} elif (($t | test("Foul")) and ($t | test("Technical|Turnover") | not)) then {id: .ath[0], p: $p, k: "f"} elif ($x | test(" makes ")) then ({id: .ath[0], p: $p, k: "s", v: (if ($t | test("Free Throw")) then 1 elif ($x | test("three point")) then 3 else 2 end)}, (if (($x | test("assists")) and ((.ath | length) > 1)) then {id: .ath[1], p: $p, k: "a"} else empty end)) elif $t == "Substitution" then ({id: .ath[0], p: $p, k: "i"}, (if (.ath | length) > 1 then {id: .ath[1], p: $p, k: "o"} else empty end)) else {id: .ath[0], p: $p, k: "z"} end)] | group_by(.id) | .[] | {g: $g.id, d: $g.date, id: .[0].id, reb: per(select(.k == "r") | 1), pf: per(select(.k == "f") | 1), pts: per(select(.k == "s") | .v), ast: per(select(.k == "a") | 1)}' > $OUT/pq_2025_26.jsonl
```

Arrays are [Q1, Q2, Q3, Q4, all overtime]. Personal fouls exclude technicals and the duplicate "Offensive Foul Turnover" play.
Known defect: points parsed from text match the box on 89.6% of 2026-27 player-games. Use score deltas (ticket R1).

## 2. Same for 2026-27 with event times (`pq_2026_27.jsonl`, 7,631 rows)

Same classification on `data/raw/nba_v2/summary/*.json` (fields `.type.text`, `.text`, `.period.number`, `.clock.displayValue`, `.participants[].athlete.id`, `.wallclock`).
Extra fields: `rt` = [[elapsed_s, wall_epoch], ...] per rebound; `ft` = foul elapsed seconds; `si` = substitution-in elapsed seconds;
`so` = [[elapsed_s, wall_epoch], ...] per substitution out; `la` = last elapsed second with any play; `w0` = first wall clock.
Elapsed seconds: `(period - 1) * 720 + 720 - clock` in regulation; `2880 + (period - 5) * 300 + 300 - clock` in overtime.

## 3. Expanding priors and proxy rungs (`rows.jsonl`, 24,550 rows)

```
jq -s -c 'def p90: (sort | .[((length * 0.9) | ceil) - 1]); map({id, g, d, s: (if .d < "2026-08" then "A" else "B" end), reb, ast, pts, pf, R: (.reb | add), A: (.ast | add), P: (.pts | add), F: (.pf | add)}) | group_by(.s + "|" + .id) | map(sort_by(.d) | . as $a | range(10; length) as $i | ($a[0:$i]) as $h | ($h[([($i - 20), 0] | max):]) as $l | $a[$i] + {n0: $i, muR: (($h | map(.R) | add) / $i), muA: (($h | map(.A) | add) / $i), muP: (($h | map(.P) | add) / $i), muF: (($h | map(.F) | add) / $i), KR: (($l | map(.R) | p90) + 1), KA: (($l | map(.A) | p90) + 1), KP: (($l | map(.P) | p90) + 1)}) | .[]' $OUT/pq_2025_26.jsonl $OUT/pq_2026_27.jsonl > $OUT/rows.jsonl
```

`mu*` = mean of the player's earlier games that season (at least 10). `K*` = ceil-index 90th percentile of the previous 20 games, plus 1.

## 4. Model grid (report section 2.3), rebounds

```
jq -s -c 'def ptail($m; $r): if $r <= 0 then 1 else (1 - (reduce range(0; $r) as $j ({t: ((0 - $m) | exp), s: 0}; .s += .t | .t = .t * $m / ($j + 1)) | .s)) end; def clip: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def r4: . * 10000 | round / 10000; [.[] | select(.muR >= 5) | {s, x: .reb, mu: .muR, K: .KR, T: .R}] as $rows | ([$rows[] | select(.s == "A")]) as $A | ([1, 2, 3] | map(. as $n | (($A | map(.x[0:$n] | add) | add) / ($A | map(.T) | add)))) as $sh | [range(0; 3) as $ci | $sh[$ci] as $s | $rows[] | (.x[0:($ci + 1)] | add) as $x | select($x < .K) | (.K - $x) as $r | (if .T >= .K then 1 else 0 end) as $y | .mu as $mu | .K as $K | .s as $sn | (["LIN", ($x * (1 - $s) / $s)], ([0.25, 0.5, 1, 2, 4, 8, 100000][] | ["t" + tostring, ((1 - $s) * ($mu * . + $x) / (. + $s))])) as $m | {sn: $sn, c: $ci, m: $m[0], p: (ptail($m[1]; $r) | clip), y: $y}, {sn: $sn, c: $ci, m: "PRE", p: (ptail($mu; $K) | clip), y: $y}] | {shares: $sh, res: (group_by(.sn + (.c | tostring) + .m) | map({sn: .[0].sn, c: .[0].c, m: .[0].m, n: length, rate: ((map(.y) | add) / length | r4), meanp: ((map(.p) | add) / length | r4), brier: ((map((.p - .y) * (.p - .y)) | add) / length | r4), ll: ((map(if .y == 1 then (0 - (.p | log)) else (0 - ((1 - .p) | log)) end) | add) / length | r4)}))} | .shares, .res[]' $OUT/rows.jsonl
```

The PRE rows print n eight times too large (the row is emitted once per model); their Brier and log loss are unaffected.
Assists: replace `.muR >= 5`, `.reb`, `.muR`, `.KR`, `.R` with `.muA >= 4`, `.ast`, `.muA`, `.KA`, `.A`.
Points: `.muP >= 12` and the negative binomial tail below with k in {4, 8}.

Negative binomial tail used for the dispersion, paired and reliability passes:

```
def nbtail($m; $k; $r): if $r <= 0 then 1 else (1 - (reduce range(0; $r) as $j ({t: pow($k / ($k + $m); $k), s: 0}; .s += .t | .t = .t * ($j + $k) / ($j + 1) * $m / ($k + $m)) | .s)) end;
```

## 5. Other passes (same files, same conventions)

| Report section | Inputs | What the pass does |
|---|---|---|
| 2.2 | `rows.jsonl` | Q1 open legs with muR >= 5, grouped by Q1 rebounds (0-1, 2-3, 4, 5, 6+): mean prior, 0.727 x prior, actual remainder, bust rate, mean probability for LIN, tau 8 Poisson, tau 8 NB k 10 |
| 2.3 paired table | `rows.jsonl`, season B | Per-leg loss differences summed by game; `se = sqrt(G/(G-1) * sum((D_g - n_g*dbar)^2)) / N` |
| 2.4 | `rows.jsonl` | tau 8 with NB k = 20 / 10 / 5 at Q1 / half / Q3; buckets <5, 5-15, 15-30, 30-50, 50-75, 75+; and need = 1, 2 |
| 2.5 | both `pq_*.jsonl` | All player-games with Q1 rebounds >= 4, grouped 4, 5, 6, 7, 8+ |
| 2.5, 2.6, Appendix B | any one-line JSON as input | Grid over mu0 in {8, 10, 12}, bust at 14, shares 0.273 / 0.527 / 0.781 |
| 2.7 | `rows.jsonl` (season B, muR >= 5) + `pq_2026_27.jsonl` (`rt`) | Walk rebounds in time order; share clock linear inside quarters; first rebound with P >= theta while alive is the alarm; lead = time to the K-th rebound |
| 2.8 | `rows.jsonl`, muP >= 10 | Group by fouls through Q1 / half / Q3 (capped at 3 / 4 / 5, rows with 6 dropped); foul-out rate; sum(actual remainder) / sum((1 - share) x prior) for points, rebounds, fouls; shares from season A |
| 2.9 | `CLA-048_scripts/box_extract_2026_27.jsonl` + `pq_2026_27.jsonl` | Starters with expanding prior minutes >= 28 (5+ games), abs margin after Q3 < 15; each substitution out before 2,160 s; return = next substitution in or any later play; duration to return or to 2,880 s |
| 2.9 text search | `data/raw/nba_v2/summary/*.json` | Plays whose text matches injur, eject, leaves the game, helped off, locker room, or whose type matches Eject or Injur |
| 2.10 | `ls_2025_26.jsonl` + `box_extract_2026_27.jsonl` | Phi by Abramowitz-Stegun 7.1.26; sigma in {10, 11.5, 13, 14.5}, home edge in {0, 2.5} |
| 2.11 | `research/live_game/capture/2026-12-25.jsonl` | NBA rows with `is_final == false`, `period >= 1`; gaps between `fetched_at` per event; `last_play_age_s` |
| 0 (extract check) | `box_extract_2026_27.jsonl` + `pq_2026_27.jsonl` | Share of player-games where the play-by-play total equals the box value |
