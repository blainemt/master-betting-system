# 00_FBQ-GB200-014-R1_refill3 — GB200-014 refill pass 3 (r3): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R1 refill pass 3 (r3) (F_submarkets, NHL only) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. Existing `GB200-014.md`, `00_FBQ-GB200-014-R1.md`,
`00_FBQ-GB200-014-R1_refill2.md` and all prior work were read only and are unchanged
(no-overwrite guard checked: target path is not git-tracked and did not exist before this run).

## Summary

- **Universe:** NHL only (never pooled). Source: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  price band `0.80 <= price <= 0.95` (real Kalshi ticket legs). Discovery (`is_holdout == 0`):
  **1,049 legs, 168 games, 23 dates** (2026-10-29..2026-12-27). Holdout (`is_holdout == 1`):
  **44 legs, 17 games, 2 dates** (2026-12-28..2026-12-29). Holdout cut verified:
  `is_holdout == 1` iff `placed_date >= 2026-12-28`; no discovery row is on/after 2026-12-28.
- **Refill scope (new variants only; no prior test repeated):** all 23 variants below are NEW.
  Every rule string was checked against the 430 distinct rule strings already in the lane
  (413-variant ledger, R1 8, refill2 14) and none matched.
- **Result: 0 CONFIRMED, 5 NOT CONFIRMED, 18 INCONCLUSIVE.** No NHL 80–95% sub-market filter in this
  family is CONFIRMED.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| NHL | mtype=prop_ast & side=no | 65 | 86.2% | 91.5% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | mtype=prop_goal & side=no | 172 | 92.4% | 90.0% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | obscure=obscure & side=no | 290 | 89.0% | 89.7% | 3/3 valid; same sign | 29 | 89.7% | 90.4% | NOT CONFIRMED |
| NHL | price>=0.93 & side=no | 166 | 92.2% | 93.8% | 3/3 valid | 13 | 84.6% | 93.7% | NOT CONFIRMED |
| NHL | mtype=spread & side=no | 50 | 80.0% | 86.3% | 2/3 valid; same sign | 16 | 87.5% | 89.6% | NOT CONFIRMED |
| NHL | opp_b2b_s=opp_b2b & side=no | 210 | 93.8% | 88.4% | 2/3 valid; same sign | 4 | 100.0% | 90.0% | INCONCLUSIVE |
| NHL | mtype=total & price>=0.92 | 19 | 89.5% | 93.0% | 1/3 valid | 4 | 100.0% | 93.8% | INCONCLUSIVE |
| NHL | n_tickets==1 & mtype=prop_pts | 399 | 91.0% | 87.8% | 3/3 valid; same sign | — | — | — | INCONCLUSIVE |
| NHL | n_tickets<=2 & price_b=0.89-0.92 | 241 | 93.8% | 90.3% | 3/3 valid; same sign | 3 | 100.0% | 91.0% | INCONCLUSIVE |
| NHL | leglvl=1 | 42 | 90.5% | 85.9% | 2/3 valid; same sign | 5 | 100.0% | 91.8% | INCONCLUSIVE |
| NHL | leglvl=2 | 52 | 82.7% | 85.4% | 3/3 valid | 8 | 100.0% | 91.6% | INCONCLUSIVE |
| NHL | mtype=spread & lead_b=3-8h | 14 | 78.6% | 86.9% | 1/3 valid | 1 | 100.0% | 91.0% | INCONCLUSIVE |
| NHL | lead_b=live & price>=0.90 | 43 | 97.7% | 93.0% | 2/3 valid | 4 | 75.0% | 91.8% | INCONCLUSIVE |
| NHL | start_et_hour>=17 | 981 | 89.0% | 88.0% | 3/3 valid | 42 | 90.5% | 90.6% | NOT CONFIRMED |
| NHL | mtype=prop_goal & rest_b=3d+ | 51 | 92.2% | 90.1% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | mtype=prop_goal & opp_b2b_s=opp_b2b | 31 | 100.0% | 90.7% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | mtype=prop_ast & lead_b=3-8h | 36 | 86.1% | 91.6% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | game_margin>=4 | 189 | 91.5% | 88.0% | 3/3 valid; same sign | 12 | 75.0% | 89.8% | INCONCLUSIVE |
| NHL | game_margin<=1 | 473 | 90.3% | 87.9% | 3/3 valid | 16 | 100.0% | 91.0% | NOT CONFIRMED |
| NHL | model_p-price<=-0.05 (model-only) | 23 | 100.0% | 91.5% | 1/3 valid | — | — | — | INCONCLUSIVE |
| NHL | game_margin>=5 | 37 | 83.8% | 86.0% | 1/3 valid | 5 | 80.0% | 88.8% | INCONCLUSIVE |
| NHL | side=yes & price_b=0.89-0.92 | 17 | 88.2% | 90.5% | 1/3 valid | 5 | 100.0% | 90.0% | INCONCLUSIVE |
| NHL (kalshi_universe source) | width_b=4c+ & timing_b=<=30m | 81 | 85.2% | 91.1% | 2/3 valid | — | — | — | INCONCLUSIVE |

Variant count: **23 new variants this refill (cumulative lane: 458 rules tested = 435 prior + 23 new).**

## Multiple-testing ledger (this refill)

- New family: m = 23 (all 23 variants have non-null discovery p). BH q=0.10 rank-1 threshold = 0.00435;
  smallest new p = 0.0135 → **0 pass**. Bonferroni 0.05/23 = 0.00217 → **0 pass**.
- Global cumulative family: m = 457 (434 prior p's + 23 new). BH rank-1 threshold = 0.000219;
  global smallest p = 0.000106 (pre-existing historical `close_ml_b=<0.45` cell) → **1 pass globally
  (that pre-existing historical cell only)**; none of the 23 new variants pass global BH or Bonferroni.
- Ledger: `research/freebuff_runs/gb200_014_r3_work/multiple_testing_ledger_r3.jsonl`.

## Descriptive cautions (all unconfirmed)

- `mtype=prop_ast & side=no` (n=65) shows a negative discovery edge (-5.33pp, hit 86.2% vs
  price 91.5%) with only 1 valid fold and zero holdout rows (props are absent from the
  Dec 28-29 holdout).
- `mtype=spread & side=no` (n=50) shows a negative discovery edge (-6.30pp, hit 80.0% vs
  price 86.3%), 2/3 valid folds (same sign); holdout n=16 (hit 87.5% vs price 89.6%, edge
  -2.13pp) but the variant does not pass the new-family multiplicity (smallest new p =
  0.0135 vs BH rank-1 threshold 0.00435), so NOT CONFIRMED.
- `opp_b2b_s=opp_b2b & side=no` (n=210) has the strongest discovery edge in this refill
  (+5.44pp, p=0.0135, fold-stable 2/3); the holdout has only n=4 (<10) → INCONCLUSIVE by
  coverage.
- `n_tickets<=2 & price_b=0.89-0.92` (n=241) is fold-stable positive (+3.48pp, 3/3 valid) but
  the holdout has n=3 (<10) → INCONCLUSIVE by coverage.
- `n_tickets==1 & mtype=prop_pts` (n=399) is fold-stable positive (+3.20pp, 3/3 valid) but
  zero holdout rows (single-ticket prop legs are absent from the Dec 28-29 holdout).
- `game_margin<=1` (n=473) has +2.39pp with 3/3 valid folds but mixed fold signs (not
  stable); the holdout has n=16 (16/16 hits, edge +9.1pp) → NOT CONFIRMED (fold instability).
- `start_et_hour>=17` (n=981) has +0.98pp with 3/3 valid folds (mixed signs, not stable);
  the holdout has n=42 (edge -0.01pp) → NOT CONFIRMED (fold instability).
- Kalshi-universe `width_b=4c+ & timing_b=<=30m` (n=81) shows the widest bid-ask with an early
  quote (hit 85.2% vs ask 91.1%, edge -5.94pp) and is the only variant from a non-real-ticket
  source; its source ends 2026-12-26, so holdout n=0 by coverage.
- No variant replicates across folds and on the holdout; a finding that does not replicate is
  NOT CONFIRMED. Holdout-only rows (e.g. `obscure=obscure & side=no`, n=29) are too thin to
  confirm sign.

## Data and method

- **Scoring:** two-sided cluster-robust score test of H0 mean(hit - price) = 0, clustered by
  `game_key` for real legs and by `game` for the Kalshi universe; T = sum(hit - price),
  denominator = sqrt(sum_g (sum_{i in g} (hit_i - price_i))^2), p = 2*sf(|z|).
- **Folds:** discovery date tertiles (cuts 2026-11-21 / 2026-12-08 for real legs; 2026-11-14 /
  2026-12-03 for the Kalshi cell). A fold is valid with n>=8 and >=3 games; fold stability =
  >=2 valid folds with the same edge sign.
- **Derived buckets** (new for this refill): `side`, `mtype`/`mtype2`, `obscure` flag,
  `lead_b` (from `lead_h`), `rest_b` (from `rest_days`), `b2b_s`/`opp_b2b_s`,
  `tail_num`, `start_et_hour` (full `start` timestamp converted to America/New_York; no UTC date
  slicing), `leglvl` (legs per `game_key`), `game_margin`, `n_tickets`, and
  `model_p - price <= -0.05` (model-only disagreement).
- **Verdict rule (fixed before holdout scoring):** CONFIRMED requires discovery BH/Bonferroni
  significance (new family) + fold stability + holdout n>=10 and >=5 games + same edge sign +
  holdout p<=0.10; NOT CONFIRMED when holdout n>=10 and >=5 games but discovery fails
  multiplicity/fold stability or the sign does not replicate; INCONCLUSIVE otherwise.

## Guardrails

- NHL only; never pooled with NBA/NFL/NCAAB/NCAAF. All prices are real Kalshi ticket prices for
  real-leg variants and real Kalshi asks for the Kalshi-universe variant. No synthetic-ask
  ROI/EDGE claims; no `fs_parlay_legs` rows used; no maker-priced claims, so no maker-fill
  adverse-selection simulation was required.
- Holdout (placed >= 2026-12-28) was excluded from all selection and tuning; scored once after
  freezing.
- No DB opened, no `.db` read, no live model/process/trading API touched, no orders, no git
  operations, no secrets read or printed.

## Files

- `research/freebuff_runs/gb200_014_r3_work/gb200_014_r3_rules.py` — shared variant definitions + scoring helpers
- `research/freebuff_runs/gb200_014_r3_work/gb200_014_r3_discovery.py` — discovery (new variants, novelty check, BH, ledger)
- `research/freebuff_runs/gb200_014_r3_work/gb200_014_r3_holdout.py` — one-time frozen-rule holdout scoring
- `research/freebuff_runs/gb200_014_r3_work/discovery_results.json`, `holdout_results.json`, `frozen_rules.json`
- `research/freebuff_runs/gb200_014_r3_work/multiple_testing_ledger_r3.jsonl`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill3.md`
  (copy: `research/freebuff_runs/gb200_014_r3_work/00_FBQ-GB200-014-R1_refill3.md`)
- Read-only prior lane outputs: `research/freebuff_runs/gb200_014_work/variant_ledger.csv` (413),
  `research/freebuff_runs/gb200_014_r1_work/results.json` (8), `research/freebuff_runs/gb200_014_r2_work/discovery_results.json` (14),
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`
