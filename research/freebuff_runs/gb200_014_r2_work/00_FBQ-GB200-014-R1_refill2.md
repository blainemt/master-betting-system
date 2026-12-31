# 00_FBQ-GB200-014-R1 (refill2) — GB200-014: NHL sub-markets (F_submarkets), NEW variants

**Lane:** 00_FBQ-GB200-014-R1 refill pass, second versioned run · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. The existing `GB200-014.md`, `GB200-014-R1.md`, and
`00_FBQ-GB200-014-R1.md` lane reports were read only and are unchanged (no-overwrite guard checked:
target path is not git-tracked and did not exist before this run).

## Summary

- **Universe:** NHL only (never pooled with any other sport). Real distinct Kalshi ticket legs,
  `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, price band `0.80 <= price <= 0.95`.
  Discovery (`is_holdout == 0`): **1,049 legs, 168 games, 2026-10-29..2026-12-27**. Holdout
  (`is_holdout == 1`): **44 legs, 17 games, 2026-12-28..2026-12-29**. Holdout cut verified exactly
  (`is_holdout == 1` iff `placed_date >= 2026-12-28`). One additional variant uses the Kalshi 85–95c
  pregame-universe extract separately (NHL asks 0.85–0.95, 2,203 quotes, 373 games,
  2026-10-21..2026-12-26; that source ends before the holdout, so its holdout n is 0 by coverage).
- **What is new here:** **14 NEW variants** built from feature dimensions the GB200-014 413-variant
  ledger and the first R1 refill's 8 variants did not test: the non-alt `mtype2=spread` split,
  `team_total` alone (previously excluded at n<30), spread ticker-suffix partition, ticket-popularity
  (`n_tickets`), exact cap prices (0.95 / 0.80), game start time in ET (afternoon start, weekend
  start), model-only strong disagreement (`model_p - price <= -0.10`), `prop_goal` line-2 suffix,
  high-price NO totals, and mid-price YES legs — plus one new Kalshi-universe spread-side cell.
  Rule labels were checked against the 413-variant ledger and the R1 eight; none repeat.
- **Freeze discipline:** the discovery script dropped all holdout rows before computing any variant
  statistic and wrote `frozen_rules.json`; a separate second script then scored the frozen rules
  once on the 44-leg holdout. No holdout outcome was used to choose or tune any variant.
- **Result: 0 CONFIRMED, 3 NOT CONFIRMED, 11 INCONCLUSIVE.** No NHL 80–95c sub-market filter in this
  family is confirmed for the ladder. NOT CONFIRMED: `mtype=team_total` (discovery −8.50pp flips to
  +4.05pp on 19 holdout legs), `mtype=spread & tail_num>=3` (−4.85pp → +1.30pp on 10 holdout legs),
  and `n_tickets>=4` (−0.80pp discovery, mixed folds → −6.25pp on 20 holdout legs; discovery fails
  multiplicity and fold stability).
- **Multiple testing:** BH q=0.10 and Bonferroni 0.05 across the 14 new variants: **0 pass**
  (smallest discovery p = 0.0086 vs BH rank-1 threshold 0.00714 and Bonferroni 0.00357).
  Cumulatively the lane has now tested 435 rules (413 + 8 + 14; 434 with a non-null discovery p):
  **0 of the 14 new variants pass global BH/Bonferroni** (global rank-1 BH threshold 0.00023;
  Bonferroni 0.000115). The only globally passing cell remains the previously reported historical
  book-contract cell, which is not in this family, is not Kalshi, and has no holdout rows.
- **Descriptive cautions only (all INCONCLUSIVE, do not deploy):** exact 80c legs hit 70.3% in
  discovery (n=37, −9.73pp, 3/3 folds negative, holdout n=0); non-alt spreads hit 68.4%
  (n=19, −13.37pp, only 1 valid fold, holdout n=1); single-ticket high-price legs (`n_tickets==1 &
  price>=0.90`) are fold-stable positive in discovery (+2.07pp, n=204) and 7/7 on holdout but
  holdout n=7 < 10 by the fixed rule; `prop_goal & tail_num==2` is 14/14 in discovery (+7.36pp,
  p=0.0086) but from 8 games / 1 valid fold with zero holdout prop legs.
- **Variant count: 14 new variants this refill run (cumulative lane total: 435 rules tested).**

## Candidate filters (new variants, discovery → holdout)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `mtype2=spread (non-alt)` | 19 | 68.4% | 81.8% | 1/1 valid, not stable (needs ≥2) | 1 | 0.0% | 84.0% | INCONCLUSIVE |
| NHL | `mtype=team_total` | 10 | 80.0% | 88.5% | 1/1 valid, not stable | 19 | 94.7% | 90.7% | NOT CONFIRMED |
| NHL | `mtype=spread & tail_num>=3` | 39 | 82.1% | 86.9% | 2/2 valid, same sign (neg) | 10 | 90.0% | 88.7% | NOT CONFIRMED |
| NHL | `n_tickets>=4` | 210 | 87.6% | 88.4% | 3 valid, mixed signs | 20 | 85.0% | 91.3% | NOT CONFIRMED |
| NHL | `n_tickets==1 & price>=0.90` | 204 | 94.1% | 92.0% | 3/3 valid, same sign (pos) | 7 | 100.0% | 93.3% | INCONCLUSIVE |
| NHL | `price==0.95` | 36 | 94.4% | 95.0% | 2 valid, mixed signs | 2 | 100.0% | 95.0% | INCONCLUSIVE |
| NHL | `price==0.80` | 37 | 70.3% | 80.0% | 3/3 valid, same sign (neg) | 0 | — | — | INCONCLUSIVE |
| NHL | `start_ET_hour<17` (afternoon start) | 68 | 91.2% | 86.8% | 1/1 valid, not stable | 2 | 100.0% | 89.5% | INCONCLUSIVE |
| NHL | `start_ET_weekend (Sat/Sun)` | 273 | 88.3% | 87.3% | 3 valid, mixed signs | 0 | — | — | INCONCLUSIVE |
| NHL | `model_p-price<=-0.10 (model-only)` | 19 | 100.0% | 92.1% | 0 valid (single date, 2 games) | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=prop_goal & tail_num==2` | 14 | 100.0% | 92.6% | 1/1 valid, not stable | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=total & side=no & price>=0.90` | 18 | 94.4% | 92.2% | 1/1 valid, not stable | 7 | 85.7% | 92.4% | INCONCLUSIVE |
| NHL | `side=yes & price 0.83-0.86` | 16 | 87.5% | 84.8% | 1/1 valid, not stable | 0 | — | — | INCONCLUSIVE |
| NHL | `stat_family=Spread & side=no & ask>=0.90` (Kalshi universe) | 95 | 91.6% | 91.9% | 3 valid, mixed signs | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |

Notes:

- `tail_num` is the trailing number of the market ticker, used as an opaque contract-suffix
  partition. For `prop_goal` it follows the prior lane's prop-line derivation; for spread it is
  **not** interpreted as a goal margin.
- `n_tickets` is the extract's ticket-count field for the distinct leg (popularity proxy).
  `start_ET_*` converts the `start` timestamp to America/New_York; no raw UTC date slicing is used.
- The Kalshi-universe row is a separate source, never pooled with real ticket legs; its price is
  the real Kalshi ask in `kalshi_legs_85_95.csv.gz`. No `fs_parlay_legs` synthetic-ask rows are
  used anywhere in this run, and no maker-priced claim is made (so no maker-fill simulation applies).
- Edge = mean(hit) − mean(price). Discovery edges (pp): non-alt spread −13.37, team_total −8.50,
  spread tail>=3 −4.85, n_tickets>=4 −0.80, tickets==1 & price>=.90 +2.07, price .95 −0.56,
  price .80 −9.73, afternoon +4.34, weekend +0.98, model-disagree +7.89, prop_goal line2 +7.36,
  total NO high-price +2.28, YES mid-price +2.69, Kalshi Spread NO >=.90 −0.29.
- The Dec 28–29 holdout (Mon/Tue) contains no weekend-start and no prop legs, so those verdicts are
  INCONCLUSIVE by coverage, not by evidence.

## Multiple-testing ledger

- New family: 14 variants, all with non-null discovery p. BH q=0.10: 0 pass (smallest p = 0.0086,
  `prop_goal & tail_num==2`, vs rank-1 threshold 0.00714). Bonferroni 0.05/14 = 0.00357: 0 pass.
- Global lane family: 435 cumulative rules, 434 with non-null discovery p (413 prior + 7 R1 with
  p + 14 new). BH rank-1 threshold at m=434 is 0.00023; Bonferroni is 0.000115. 0 of the 14 new
  variants pass either global correction.
- Ledger: `research/freebuff_runs/gb200_014_r2_work/multiple_testing_ledger_r2.jsonl`
  (per-variant p, n, games, BH/Bonferroni flags for new-family and global corrections).
- Tests are two-sided cluster-robust (by `game_key` for real legs, by game for the Kalshi cell)
  score tests of mean(hit − price) = 0 — the same estimator as the first R1 refill, for
  comparability. Folds are discovery date tertiles (cuts 2026-11-21 / 2026-12-08 for real legs;
  2026-11-14 / 2026-12-03 for the Kalshi cell). Fold stability requires ≥2 valid folds
  (≥8 rows, ≥3 games) all with the same edge sign.
- Concentration warnings recorded in discovery data: `model_p-price<=-0.10` comes from a single
  placed date (2026-11-13) in 2 games; the afternoon-start cell's only valid fold contains 62 legs
  from 8 games; `team_total` discovery is 10 legs on 2026-12-26/27 in 6 games. None of these is
  treated as evidence beyond its INCONCLUSIVE/NOT CONFIRMED verdict.

## Verdict rule (fixed before holdout scoring)

CONFIRMED requires discovery BH/Bonferroni significance (new family) + fold stability + holdout
n≥10 and ≥5 games + same edge sign + holdout p≤0.10. NOT CONFIRMED when holdout n≥10 and ≥5 games
but discovery fails multiplicity/fold stability or the sign does not replicate. INCONCLUSIVE
otherwise (holdout n<10, <5 games, or no holdout coverage). Applied once to the frozen rules.

## Bottom line for the 4:30 AM NHL ladder

**No new NHL 80–95c sub-market filter is CONFIRMED; do not deploy any of the 14 rules above as a
proven edge.** The strongest descriptive cautions from this family (unconfirmed): avoid treating
exact-80c legs and non-alt spread legs as safe 80% legs (discovery hit rates 70% and 68%, but
thin/incomplete holdout coverage); do not use the discovery-negative `team_total` or
spread-tail>=3 cells as avoid rules either — both flip positive on the holdout (NOT CONFIRMED).
Single-ticket high-price legs and 2-goal-line prop legs remain forward-test hypotheses only
(holdout n=7 and n=0 respectively). This extends, and does not overturn, the GB200-014 / first-R1
conclusion of 0 confirmed NHL sub-market filters.

## Guardrails

NHL only; no pooling. Real Kalshi ticket prices/asks only — no synthetic-ask ROI/EDGE claims, no
`fs_parlay_legs` rows, no maker claims. Holdout (placed ≥ 2026-12-28) excluded from all selection
and scored once after freezing. Databases untouched (only the derived parquet/csv extracts in
`research/gb200_zero_miss/inputs/` were read); no live model, `:8787`, recorder, or trading API
touched; no bets or orders; no git commit/push; no secrets read or printed. Compute was local and
lightweight (≤1,049-row NHL band; well under the 512 MB local cap), so no fleet offload was needed.

## Files

- `research/freebuff_runs/gb200_014_r2_work/gb200_014_r2_discovery.py` — discovery-only analysis + rule freeze
- `research/freebuff_runs/gb200_014_r2_work/gb200_014_r2_holdout.py` — one-time frozen-rule holdout scoring
- `research/freebuff_runs/gb200_014_r2_work/discovery_results.json`, `holdout_results.json`, `frozen_rules.json`
- `research/freebuff_runs/gb200_014_r2_work/multiple_testing_ledger_r2.jsonl` — multiple-testing ledger (14 variants)
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill2.md`
  (copy: `research/freebuff_runs/gb200_014_r2_work/00_FBQ-GB200-014-R1_refill2.md`)
- Read-only inputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`; prior ledgers:
  `research/freebuff_runs/gb200_014_work/variant_ledger.csv` (413),
  `research/freebuff_runs/gb200_014_r1_work/results.json` (8)
