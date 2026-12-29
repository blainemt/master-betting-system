# CLA-088 helper files

Every number labelled [M] or [C] in the CLA-088 report was computed with inline `jq` (Python and DuckDB were denied in the runner). No SQLite database was opened. `dabble_anchor_score.py` is a prototype that has **not been executed**; run it first and expect `PASS`.

## Files

| File | Rows | Content |
|---|---:|---|
| `legs_all.jsonl` | 1,425 | One row per slip leg from every graded source |
| `legs_u.jsonl` | 1,089 | Unique legs (date, player, stat, line, side); 962 have `hit` |
| `x_csv.jsonl` | 711 | `research/freebuff_runs/dabble_hedge_legs.csv` as JSONL |
| `x_nov.jsonl` | 554 | Nov 3–27 slip legs, graded here from box scores (407 graded) |
| `x_dec16.jsonl` | 16 | Dec 16 `1531`, grades from `builders/2026-12-17_dabble/grade_2026-12-17/dabble_ledger.csv` |
| `x_dec17.jsonl` | 80 | Dec 17 slips, graded here (75 graded; 5 NFL legs not graded) |
| `x_dec25.jsonl` | 64 | Dec 25 slips, grades from `reconciliations/2026-12-25_reconciliation.json` |
| `t_slip*.jsonl`, `t_led1216.jsonl` | | Slip-leg and ledger extracts before joining |
| `t_ev_nba.jsonl`, `t_ev_nhl.jsonl` | 4,029 / 5,340 | Player box rows from `research/dabble_tracking/evidence/{nba,nhl}_<espn id>.json` |
| `t_boxnov_nba.jsonl`, `t_boxnov2_nba.jsonl` | 3,466 / about 1,100 | Player box rows from `data/raw/nba_v2/summary` and `data/raw/nba_box` (different layout: `{id, date, players}`) |
| `t_boxnov_nhl.jsonl`, `t_box1217_nhl.jsonl` | 10,440 / 288 | Skater rows from `data/raw/nhl_box` (NHL API; names abbreviated as `A. Kempe`) |
| `dabble_anchor_score.py` | | Prototype scorer (report section 8) |

## Row fields

`src, era, slip, date, cohort, lg, player, team, ev (ESPN event id), stat, line, side, period, result, actual, hit, pe (slip p_est), pm (raw model), q (Dabble no-vig), pf, psrc, mult, dec, size`; November rows add `book, pinn, kal, nb`. `legs_u.jsonl` adds `blk` (E1 through Nov 6, E2 through Nov 27, E3 through Dec 11, E4 after), `nrows`, `in16`.

## Grading

- NBA: join on ESPN event id plus letters-only lowercase player name, falling back to game date (PT) plus name. Double-double = at least two of points, rebounds, assists, steals, blocks at 10 or more.
- NHL: ESPN evidence file by event id and name; otherwise NHL API box by game date and first initial plus surname, with the team used to break ties (`LA` to `LAK`, `TB` to `TBL`, `NJ` to `NJD`, `SJ` to `SJS`). ESPN's `S` column is shots on goal; `SOG` there is shootout goals.
- A leg is a win for Less when actual < line and for More when actual > line. No line was an integer.
- Check: the grader returned the ledger's recorded stat on 633 of 633 CSV legs it matched.
- Not graded: NFL and college football legs, 47 NBA legs on Nov 20, 24, 25 (no box file), 5 NHL legs.

## Method by report section

| Section | Input | Method |
|---|---|---|
| 3.1, 3.2 | `legs_u.jsonl` | Bands on `pinn // book // q` (anchor), `pm`, `pe`, `q`; mean, hit rate, Brier, log loss |
| 3.3, 3.4 | `legs_u.jsonl`, rows with `pm` and `q` | Gap bands on `pm - q`; league by side |
| 3.5, 3.9 | `legs_u.jsonl` | Group by league, stat, side; rows with `pm == null` |
| 3.6 | `legs_u.jsonl`, `legs_all.jsonl` | Residual `z = (hit - p)/sqrt(p(1-p))`, mean `z_i z_j` over same-date pairs by pair type; per-slip hits against the sum of `q // pf` |
| 3.7 | `research/leg_provenance/*_dabble_w*.json`; `slips/2026-12-{16,17,25,26}_dabble16*.json` | Sum of `counts`; `built_at` minus `price_updated`; build and recheck decimals |
| 4.1 | `legs_u.jsonl` | Program below |
| 4.2 | `reports/CLA-053_scripts/nba_panel_box.jsonl` | Same program with anchor = (ask + bid)/2, model = `cp`, test from the fifth date |
| 4.3 | `legs_u.jsonl` | Dates with 24+ distinct players; top 16 by each score, one leg per player |
| 7, 8.3 | none | Exact Poisson-binomial recursion; Hedge table 10000, 250, 20, 8, 3, 1, 0.5 by misses; CLA-019 law `(decimal/1.875)^1.113` per leg below 1.875 |

## Walk-forward program (section 4.1)

One line, run as `jq -s -c '<program>' legs_u.jsonl`:

```
def r3: (.*1000|round/1000); def r4: (.*10000|round/10000); def sq: . * .;
def cl: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end;
def lg: (cl | (. / (1 - .)) | log); def sg: 1 / (1 + ((0 - .) | exp));
def fit2($tr; off; x): reduce range(0; 15) as $k ([0, 0]; . as $b
  | ($tr | reduce .[] as $r ([0,0,0,0,0]; ($r|x) as $x | ((($r|off) + $b[0] + $b[1] * $x) | sg) as $p
      | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $x, .[2] + $p * (1 - $p), .[3] + $p * (1 - $p) * $x, .[4] + $p * (1 - $p) * $x * $x])) as $s
  | (($s[2] * $s[4]) - ($s[3] * $s[3])) as $det
  | if $det == 0 then $b else [$b[0] + (($s[4] * $s[0]) - ($s[3] * $s[1])) / $det, $b[1] + (($s[2] * $s[1]) - ($s[3] * $s[0])) / $det] end);
def fit1($tr): reduce range(0; 15) as $k (0; . as $w
  | ($tr | reduce .[] as $r ([0,0]; (($r.la + $w * $r.d) | sg) as $p | [.[0] + ($r.y - $p) * $r.d, .[1] + $p * (1 - $p) * $r.d * $r.d])) as $s
  | if $s[1] == 0 then $w else $w + $s[0] / $s[1] end);
map(select(.hit != null and .pm != null and (.pinn // .book // .q) != null))
| map((.pinn // .book // .q) as $a | {date, y: .hit, a: $a, pm, la: ($a|lg), d: ((.pm|lg) - ($a|lg))}) as $R
| ($R | map(.date) | unique) as $D
| [$D[] as $dt | ($R | map(select(.date < $dt))) as $tr | select(($tr|length) >= 80)
   | fit2($tr; .la; .d) as $b1 | fit1($tr) as $w1 | fit2($tr; 0; .la) as $b3
   | ($R | map(select(.date == $dt)) | map(. + {m1: ((.la + $b1[0] + $b1[1] * .d)|sg), m2: ((.la + $w1 * .d)|sg), m3: (($b3[0] + $b3[1] * .la)|sg), f15: ((.la + 0.15 * .d)|sg), f50: ((.la + 0.5 * .d)|sg)}))]
| add   # test rows with predictions; score each column with Brier, log loss and date-clustered differences
```

The date-clustered standard error of a mean difference `m` over `N` rows is `sqrt(sum over dates of (sum of row differences on the date - n_date * m)^2) / N`.

The program must be pasted on one line with the comment removed; this runner rejects multi-line `jq` programs and comment lines.
