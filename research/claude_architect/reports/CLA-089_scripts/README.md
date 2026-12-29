# CLA-089 helper files

Every number labelled [M] or [C] in the CLA-089 report was computed with inline `jq` (Python and DuckDB were denied in the runner). No SQLite database was opened. `cla089_slip_calc.py` is a prototype that has **not been executed**; run `python3 cla089_slip_calc.py --selftest` first and expect `PASS`.

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl_pg.jsonl` | 21,600 | One row per dressed skater per game, 600 NHL games (2026-09-29 to 2026-12-22), from `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` |
| `dabble_nba_states.jsonl` | 476 | Graded NBA Dabble legs from `CLA-088_scripts/legs_u.jsonl` joined to `CLA-058_scripts/pg2.jsonl` (player minutes) and `CLA-073_scripts/nba27.jsonl` (margin, overtime, spread) |
| `dabble_nhl_states.jsonl` | 445 | Graded NHL Dabble legs joined to `nhl_pg.jsonl` on date plus letters-only lowercase player name |
| `cla089_slip_calc.py` | | Slip calculator prototype (report section 7) |

## Fields

`nhl_pg.jsonl`: `gid, d` (game date), `lpt` (last period type: REG, OT, SO), `home` (bool), `tm, pid, nm, pos`, totals `g, a, s` (goals, assists, shots on goal including goals; shootout excluded), and the same three split by situation: `_en` scored or shot into an empty net (defending goalie digit of `situationCode` is 0), `_x6` own goalie pulled, `_ot` overtime period.

`dabble_nba_states.jsonl`: `date, ev, player, team, stat, line, side, hit, actual, a` (anchor = Pinnacle, else book, else Dabble no-vig), `pm` (raw model), `jp` / `jg` (player row / game row found), `min, b10` (prior-10 mean minutes), `sr10, mar` (signed team margin), `am` (absolute margin), `ot, sp` (DraftKings spread), `state` (NA when the game is not in the table; else EXIT when `min <= 0.5 * b10`, OT, BLOW when `am >= 20`, CLEAN).

`dabble_nhl_states.jsonl`: leg fields as above plus `gid, lpt, tot` (stat recounted from play-by-play), `en, ot, x6` (the part of `tot` recorded in each situation), `agree` (`tot` equals the ledger stat), `flip_en / flip_ot / flip_x6` (the stat cleared the line only because of that part), `state` (REG or OT).

## Method by report section

| Section | Input | Method |
|---|---|---|
| 2.1 | `CLA-073_scripts/nba27.jsonl`, `nfl.jsonl` (2017–2025, `gt == "REG"`), `CLA-061_scripts/feat.jsonl`, `CLA-062_scripts/gx.jsonl`, `CLA-063_scripts/games_pp.jsonl` | Group by absolute spread bucket; overtime = more than four period scores (NBA, NCAAF), the `ot` field (NFL, NCAAB), `inn > 9` (MLB) |
| 2.2, 2.3 | `CLA-058_scripts/pg2.jsonl` | Rows with `gap == 0`, same team, `b10 >= 20`, `n20 >= 10`; role = starter when `sr10 >= 0.7`; state order DNP, EXIT, OT, BLOW_W (`mar >= 20`), BLOW_L, CLEAN; pseudo-leg More at `floor(prior-20 mean) + 0.5` |
| 2.4 | `nhl_pg.jsonl` | Flip = stat clears the line and the stat minus the situation part does not; tiers by full-sample player means (15+ games) |
| 2.6 | `CLA-088_scripts/t_ev_nhl.jsonl` vs `t_boxnov_nhl.jsonl` (date + initial + surname, unique keys only); `t_ev_nba.jsonl` vs `t_boxnov_nba.jsonl` and `t_boxnov2_nba.jsonl` (event id + name) | Count rows where a stat differs; one-unit share = share of legs with `abs(actual - line) <= 0.5` |
| 3.1, 5.2 | `CLA-053_scripts/nba_panel_box.jsonl` | `j == "ok"`, both quotes present; mid = (ask + bid) / 2; state from `am` vs `pm`, `per`, `mar` (unsigned there); game-clustered SE = `sqrt(sum over games of (sum of residuals in game - n_game * mean)^2) / N`; walk-forward one-parameter Newton fit as in `CLA-088_scripts/README.md` (`fit1`) |
| 3.2, 5.1 | `dabble_nba_states.jsonl`, `dabble_nhl_states.jsonl` | Group by side and state; walk-forward by date with at least 80 earlier anchored legs; M1 offset = sum of (hit - anchor) over earlier legs in the league-by-side cell / (n + 50); M2 = anchor minus the fixed table; date-clustered SE of Brier differences |
| 3.3, 4.3, 6.2, 7.4 | none (measured rates typed in) | Program below |

## Slip calculator (reference program that was run)

One line, run as `jq -n -c '<program>'`. State order for NBA: clean, home blowout win, away blowout win, overtime. For NHL: other regulation, home scored into empty net, away scored into empty net, overtime or shootout. A leg is `{p, d, e, x}`: marginal, per-state log-odds shifts, exit rate, exit outcome.

```
def sg: 1 / (1 + ((0 - .) | exp)); def r4: (. * 10000 | round / 10000);
def pstate($th; $d; $e; $x): [$d[] | ((1 - $e) * (($th + .) | sg) + $e * $x)];
def marg($th; $d; $pi; $e; $x): (pstate($th; $d; $e; $x)) as $ps | reduce range(0; ($pi | length)) as $s (0; . + $pi[$s] * $ps[$s]);
def solve($p; $d; $pi; $e; $x): reduce range(0; 50) as $i ([(0 - 12), 12]; ((.[0] + .[1]) / 2) as $m | if marg($m; $d; $pi; $e; $x) < $p then [$m, .[1]] else [.[0], $m] end) | ((.[0] + .[1]) / 2);
def conv($a; $b): [range(0; ($a | length) + ($b | length) - 1) as $k | reduce range(0; ($a | length)) as $i (0; if ($k - $i) >= 0 and ($k - $i) < ($b | length) then . + $a[$i] * $b[$k - $i] else . end)];
def pb($ps): reduce $ps[] as $p ([1]; conv(.; [$p, (1 - $p)]));
def wsum($arrs; $w): reduce range(0; ($w | length)) as $s (null; ($arrs[$s] | map(. * $w[$s])) as $a | if . == null then $a else [range(0; length) as $i | .[$i] + $a[$i]] end);
def blk($legs; $pi): ($legs | map(. as $l | solve($l.p; $l.d; $pi; $l.e; $l.x) as $th | pstate($th; $l.d; $l.e; $l.x))) as $ps | wsum([range(0; ($pi | length)) as $s | pb([$ps[] | .[$s]])]; $pi);
def metrics: . as $f | [10000, 250, 20, 8, 3, 1, 0.5] as $t | {P0: .[0], S3: (.[0:4] | add), S5: (.[0:6] | add), S6: (.[0:7] | add), G: (reduce range(0; 7) as $k (0; . + $t[$k] * $f[$k])), EM: (reduce range(0; ($f | length)) as $k (0; . + $k * $f[$k]))};
def neg: map(0 - .); def L($p; $d; $e; $x): {p: $p, d: $d, e: $e, x: $x};
[0.758, 0.099, 0.099, 0.044] as $pn | [0.448, 0.17, 0.156, 0.226] as $ph
| [0, (0 - 0.1923), (0 - 1.0532), 0.205] as $bh | [0, (0 - 1.0532), (0 - 0.1923), 0.205] as $ba
| [0, 0.658, (0 - 0.45), 0.144] as $hh | [0, (0 - 0.45), 0.658, 0.144] as $ha | 0.0086 as $en | 0.003 as $eh
| [[[L(0.62; ($bh | neg); $en; 1), L(0.58; ($bh | neg); $en; 1)], $pn], [[L(0.60; $bh; $en; 0), L(0.66; ($ba | neg); $en; 1)], $pn],
   [[L(0.71; ($bh | neg); $en; 1), L(0.64; ($ba | neg); $en; 1)], $pn], [[L(0.57; $bh; $en; 0), L(0.61; $bh; $en; 0)], $pn],
   [[L(0.72; ($hh | neg); $eh; 1), L(0.68; ($hh | neg); $eh; 1)], $ph], [[L(0.70; ($hh | neg); $eh; 1), L(0.66; ($ha | neg); $eh; 1)], $ph],
   [[L(0.60; $hh; $eh; 0), L(0.74; ($hh | neg); $eh; 1)], $ph], [[L(0.63; ($ha | neg); $eh; 1), L(0.69; ($ha | neg); $eh; 1)], $ph]] as $S
| {mix: ((reduce $S[] as $g ([1]; conv(.; blk($g[0]; $g[1])))) | metrics), indep: (pb([$S[] | .[0][] | .p]) | metrics)}
```

The runner rejects multi-line `jq` programs and comment lines, so join the lines with spaces before running. Output of the run: mixture P0 0.001012, S3 0.1343, S5 0.4919, S6 0.6904, G 14.4914, expected misses 5.59; independent P0 0.000982, S5 0.4918, G 14.151.

The section 6.2 rows use the same definitions with eight identical two-leg games: `blk([leg1, leg2]; $pi)` convolved eight times, `phi = (block[0] - p*p) / (p*(1-p))`.

## NHL extraction (section 2.4)

`cat <pbp dir>/*.json | jq -c '<program>' > nhl_pg.jsonl`. The program keeps `goal` and `shot-on-goal` plays outside the shootout, reads `situationCode` (away goalie, away skaters, home skaters, home goalie), marks an event `en` when the defending goalie digit is 0 and `x6` when the shooting team's own goalie digit is 0, credits the scorer and up to two assists, and emits one row per non-goalie roster spot.
