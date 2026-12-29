# CLA-206 scripts and extracts

Support files for `../cla-206_walk_forward_validation_follow_through_on_report_cla_177_wal.md` (follow-through on CLA-177: replay of its shadow rules R1–R8 on real tickets through Dec 26).

Everything was computed on 2026-12-27 with single-line inline `jq` (the runner refuses `python3` and `duckdb`). No database, network call, RFQ or order. Paths are relative to `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---|---|
| `tl2.jsonl` | 18,202 | `CLA-175_scripts/tl.jsonl` (561 graded tickets, Sep 23 – Dec 26) plus `rg` (rank inside the game on that ticket by ask, 1 = highest), `st` (`solo` / `first` / `added`) and `c7` (the CLA-177 class: `prot_yes`, `prop_yes`, `prop_no`, `game_total`, `team_total`, `spread`, `moneyline`) |
| `replay.jsonl` | 197 | One row per real fill with every leg priced and graded: zone slope, tick, legs flagged sub-tick under the CLA-177 R2 formula, legs at 98.5c+, misses inside and outside each flag |
| `replay_wf.jsonl` | 151 | One row per real fill that logged a numeric rung target, Dec 3 – Dec 26. Walk-forward price-curve coefficients for its day (`b`), its own curve residual (`e`), gross multiple ÷ target (`overg`), posted multiple, and three trim results (`hiask`, `offfirst`, `loask`): legs dropped, misses among them, misses among kept legs, product of dropped asks (`aprod`), predicted price after the trim on the tick grid (`pnew`) |
| `overshoot.jsonl` | 151 | First draft of the trim replay using a local zone slope. **Superseded by `replay_wf.jsonl`**; kept only because the local-slope version empties long tickets (it is the reason the trim uses the whole curve) |

Standard leg filter (same as CLA-177): `select(.sp!="cwbb" and .a!=null and .a>0.03 and .a<0.995)` gives 14,675 rows on 416 tickets, 8,062 unique `[m, s]`, 47 dates, Oct 21 – Dec 26.

## Builds

**`tl2.jsonl`:**

```
jq -s -c 'def c7: if (.ser|test("PROT")) then "prot_yes" elif (.ser|test("TEAMTOTAL")) then "team_total" elif (.ser|test("TOTAL")) then "game_total" elif (.ser|test("SPREAD")) then "spread" elif (.ser|test("GAME|1H|RACE|WINMARGIN")) then "moneyline" elif .s=="yes" then "prop_yes" else "prop_no" end; group_by([.tk,.g]) | map(sort_by([(0 - (.a // 0)), .m]) | to_entries | map(.value + {rg:(.key+1), c7:(.value|c7)} | . + {st:(if .k==1 then "solo" elif .rg==1 then "first" else "added" end)})) | add | .[]' CLA-175_scripts/tl.jsonl > CLA-206_scripts/tl2.jsonl
```

**`replay_wf.jsonl` (trim to rung, walk-forward):** `cat CLA-079_scripts/obs.jsonl CLA-206_scripts/tl2.jsonl | jq -c -n '…'` with `reduce inputs`, dispatching on `has("src")`. Steps inside the one program:

1. Pricing panel = the CLA-177 filter (`src != "gb145"`, all legs core-sport and priced, `A`, `day`, `P > 0`): 344 rows, 21 days. `u = ln(1/A)`, `y = ln(P/A)`, hinges at `ln 20`, `ln 300`, `ln 3000`.
2. For each day from the sixth on, fit `y ~ h1 + h2 + h3` (no intercept, the CLA-177 `ols`/`gj` functions) on earlier days only → `b[day]`.
3. For each day, class-by-sport offsets `sum(y − a) / (n + 200)` from unique legs with game date before that day.
4. For each fill with a numeric `target` and all legs priced and graded: ticket residual `e = y − m(u; b)` with `m(u; b) = b1·(u − ln 20)⁺ + b2·(u − ln 300)⁺ + b3·(u − ln 3000)⁺`.
5. Trim: walk the legs in a fixed order; drop a leg while the predicted price of the remaining legs, `rnd(exp(−(u_keep − m(u_keep; b) − e)))`, still gives a gross multiple at or above the target; stop at the first leg that does not fit. `rnd` rounds up to $0.0001 below $0.00995 and to $0.001 at or above.
6. Orders: `hiask` = highest ask first; `offfirst` = most negative walk-forward class offset first, then highest ask; `loask` = lowest ask first.

**Stage gap with date-clustered error:** per-date influence `sum_fs(e − mean_fs)/n_fs − sum_added(e − mean_added)/n_added`, `SE = sqrt(D/(D−1) · sum u_d²)`, on rows unique by `[m, s, first-or-solo / added]`.

**Walk-forward Brier:** unique legs = earliest ticket per `[m, s]`; dates in order; first five dates are training only; offsets `sum(y − a)/(n + 200)` per `class/sport`, per stage group, per `class/stage`; predictions clamped to [0.01, 0.995].

**R4 estimators:** `cat CLA-076_scripts/rfq_flat.jsonl CLA-076_scripts/var_maker.jsonl | jq -n '…'`; reference maker `3bfc7aa4`; EPL variants left out. Same-second `y = ln(price / product of that RFQ's leg asks)`. Bracket = `ln(pv / ((pp + pn)/2)) + naive` (the CLA-177 section 6.4 formula). Drift = `|ln(pn / pp)|`.

**R5 firing rates:** the CLA-177 walk-forward M4 residual `e4` on the 219 test fills; flags `e4 > 0.30`, logged quotes fewer than 2, `ln(second/best) > 0.50`.

**Tracker high-ask legs:** `CLA-103_scripts/panel_trk.jsonl` (25,712 quoted legs, Dec 3 – Dec 25), `a >= 0.985`, by `sp` and `fam`; tight = `a − m < 0.025`.

**Dabble pairs:** `CLA-088_scripts/legs_u.jsonl`, rows with `hit` and `pf` in (0.02, 0.98), `z = (hit − pf)/sqrt(pf(1 − pf))`; pair sums from group sums `(S² − Q)/2` per date for same player, same event, whole date.

## Check values

| Quantity | Value |
|---|---|
| Unique legs at 90c+ through Dec 26 | 3,183 on 41 dates; ask 93.0, hit 92.5, 238 misses |
| Stage gap at 90c+ (first-or-solo minus added) | all +0.5 (SE 0.8), 15 of 27 days positive; non-`*PROT` −0.1 (0.7); `*PROT` +3.4 (1.6); `*PROT` 90–95c +1.5 (2.0) |
| Walk-forward Brier at 90c+ (3,083 test legs) | ask 0.06922; class-sport 0.06911; stage 0.06924; class-stage 0.06899 |
| Dec 26 at 90c+ (184 legs) | ask 0.05179; stage 0.05175; class-stage 0.05195 |
| Tight tracker legs with mid at or above ask | 0 of 17,493 |
| Leg-level sub-tick flags on 197 fills | 1,677 of 6,950 legs; 796 of 819 above 3,000x posted |
| Targeted fills | 151 on 15 days; 35 with posted multiple below the target label; 116 reachable |
| Gross multiple ÷ target, 116 reachable | P10 0.667, Q1 0.87, median 1.053, Q3 1.235, P90 1.493; short 41, within 5% 15, over 60 |
| Trim, highest ask first | 51 tickets, 224 legs, 23 misses, mean ask 91.5; 0 tickets saved; expected wins 1.283 → 1.437 on the 116 |
| Trim, offset first / lowest ask first | 175 legs, 20 misses / 64 legs, 11 misses |
| Tracker legs at 98.5c+ | 783, hit 97.6%, 19 misses; against 99.2%: −1.6 points (date-clustered SE 0.9) |
| Placed legs at 97c+ / 98.5c+ through Dec 26 | 299 with 12 misses / 64 with 3 misses |
| R4, same-second | independent n 16, median 0.0020, SD 0.0181, 1 above 0.03; same-game n 8, median 0.0593, 7 above 0.03 |
| R4, bracket validity | drift within 1%: 6 of 24, none same-game; both bases within 30 s: 0 of 24 |
| R5 on 219 test fills | residual above +0.30: 32; fewer than two logged quotes: 202; MAE 0.325 (Dec 2–12) and 0.290 (Dec 16–26) |
| Dabble, 893 legs | same player +0.369 (51 pairs); same event, other player +0.027 (2,277); other event, same date +0.046 (12,647) |

## Traps

- `target` in `obs.jsonl` is not always the ticket's own rung: 35 of 151 targeted fills have a posted multiple below the label (Dec 3 letter tags such as `MAa`, target 100 at 68x posted). Keep `posted >= target` before reading rung attainment.
- A local zone slope cannot be used to drop several legs: above 3,000x it says every leg is free and empties the ticket. Use the whole curve and keep the ticket's own residual.
- The CLA-177 R2 formula applied leg by leg flags legs that jointly move the price by a factor of two or more; it only means something for the marginal leg past the rung.
- The CLA-177 R1 test `p_hit < ask^slope` is true for every leg whenever `p_hit <= ask`, which is always (mid is below ask on every tight quote).
- The stage gap inside `*PROT` is a price-band effect: first-or-solo legs are 42% at 95c+, added legs 26%.
- `quotes` in `obs.jsonl` holds logged prices, often only the accepted one, so a "fewer than two quotes" rule cannot be replayed.
- `jq` divides by zero on empty groups in a summary; guard every ratio.
