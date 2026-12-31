# CLA-887 scripts: additions made after packaging

Dec 30, 2026, about 3:05–3:15 AM PT. Inline `jq` only.

## Extra files

| File | What | Invocation |
|---|---|---|
| `a10_s887_prereg_cell.jq`, `a10_s887_prereg_cell.json` | The S887-1 cell on all 14 dates: ask 0.90–0.99, first 60 minutes, width 5c or less, first observation per ticker, side and window. Adds robustness cuts and the list of suspect games | `cat g887.jsonl f887.jsonl` piped to `jq -n -c` with the body of `a10_s887_prereg_cell.jq` |

## Check values

- With steam: n 1,794, 91 games, hit 0.962 vs ask 0.946, +1.62 pp (SE 1.28, t 1.26).
- Against steam: n 1,244, −1.08 pp (SE 1.69). Flat line: n 1,430, −2.99 pp (SE 2.13).
- With-minus-against contrast vs the mid: +1.52 pp (SE 1.09, t 1.40).
- Leave-one-game-out range of the with-steam cell: +1.55 to +2.25 pp. 10 of 14 dates are positive.
- Suspect games (a live line stored as the `pickcenter` close): GSW@IND Dec 16; OKC@MIN, PHI@LAL and SAS@NYK Dec 25.

The walk-forward figure in `a9_steam_walkforward.json` (+2.54 pp, t 2.44) covers test dates Dec 13–26 only. Dec 11 and Dec 12 are the cell's two worst dates and fall outside that window. The report carries the all-dates figure forward.

## Half-cent re-run of the staleness cells (main thread)

Same rule as `c2_stale_halfcent_check.json`: the mid move is rounded to integer half-cents before the "fell by less than 1c" test. Run as `jq -s -c` on `f887.jsonl`, with `a4_stale_vs_score.jq` changed so that the move is `((.mid - .pmid) * 200) | round` and the stale tests are `> -2` (against) and `< 2` (for).

- Stale-against: n 92, 38 games, hit 0.946 vs ask 0.967, −2.12 pp (SE 3.15). At 60+ minutes: n 40, −4.40 (SE 5.58).
- Repriced-against: n 2,175, +0.21 pp (SE 1.62). Share repriced: 2,175 of 2,267.
- Stale-against by cushion left: 20+ points 42 of 42 hit; 10–20 points 35 of 40 hit (−8.98 pp, SE 7.05, 23 games); under 10 points 10 of 10 hit.
- Stale-for: n 32, all hit.

The report uses these figures in §5. `c3_stale_by_cushion.json` uses the original float rule (47, 46 and 12 rows).

## Ledger

Row `P11` in `multiple_testing_ledger.jsonl` records the all-dates S887-1 cell.
