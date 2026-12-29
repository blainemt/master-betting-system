# CLA-055 helper files

Everything in the CLA-055 report was computed with inline `jq` (Python and DuckDB were denied in the runner). No SQLite database was opened.

## Files

- `legs_graded.jsonl`: 704 win/loss legs extracted from `research/freebuff_runs/dabble_hedge_legs.csv`.
  Fields: `era, slip_id, date, cohort, league, player, team, event_id, stat, side, line, hit, p` (slip `p_final`), `pm` (raw manifest model probability), `q` (Dabble no-vig, recent era only), `d` (Dabble decimal, recent era only), `key` (date|event|player|stat|line|side).

## How each table was made

| Report section | Input | Method |
|---|---|---|
| 2.1, 2.2 | none (formula) | Exact Poisson-binomial for 16, 15 and 14 legs; tiers from `data/dabble_payouts.json`; total from CLA-019's law `mu(d) = (d/1.875)^1.113` below 1.875 |
| 3.1 | `legs_graded.jsonl` | `unique_by(.key)`, recent era with `q`; group by league, side, gap `(pm - q)`, decimal band |
| 4.1 | `legs_graded.jsonl` | Residual `z = (hit - q)/sqrt(q(1-q))`; mean `z_i * z_j` over all same-date pairs, grouped by pair type |
| 4.2 | none (formula) | Game-factor Gaussian copula: Phi by Abramowitz-Stegun 26.2.17, inverse by 50-step bisection, 41 quadrature nodes on [-6, 6], block pmfs convolved across games |
| 5 | `data/dabble_board/board_*.json` | Favourite price = min(over_price, under_price); counts by band, league, fixture, player |
| 8.1 | `legs_graded.jsonl` | Per-slip Poisson-binomial from the slip's own probabilities; observed against summed predicted pmf |
| 8.2 | `legs_graded.jsonl` | Greedy pick of 16 by score with one leg per player and a per-game cap, on dates with 30 or more unique priced legs |

## Porting note

Ticket T3 in the report asks for a Python port of the joint library. The golden values are the tables in sections 2.1 and 4.2 of the report; the independent case must equal the Poisson-binomial recursion to 1e-9.
