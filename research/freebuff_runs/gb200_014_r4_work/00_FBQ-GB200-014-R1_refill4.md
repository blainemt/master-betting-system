# 00_FBQ-GB200-014-R1_refill4 — GB200-014 refill pass 4 (r4): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R1 refill pass 4 (r4) (F_submarkets, NHL only) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. Existing `GB200-014.md`, `GB200-014-R1.md`,
`00_FBQ-GB200-014-R1.md`, `00_FBQ-GB200-014-R1_refill2.md` and
`00_FBQ-GB200-014-R1_refill3.md` lane reports, the `leg_filter_scan_nhl.csv` /
`leg_filter_stability_discovery.csv` / `leg_filter_eval.json` sweep ledgers, and all
prior work were read only and are unchanged (no-overwrite guard checked: target path
is not git-tracked and did not exist before this run).

## Summary

- **Universe:** NHL only (never pooled). Source: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  price band `0.80 <= price <= 0.95` (real Kalshi ticket legs; the priority 80–95% per-leg band).
  Discovery (`is_holdout == 0`): **1,049 legs, 168 games, 23 dates** (2026-10-29..2026-12-27).
  Holdout (`is_holdout == 1`): **44 legs, 17 games, 2 dates** (2026-12-28..2026-12-29). Holdout cut
  verified in code: `is_holdout == 1` iff `placed_date >= 2026-12-28`; the discovery script drops
  holdout rows before any statistic and asserts no discovery row is on/after 2026-12-28, then writes
  `frozen_rules.json`; a separate script scores the frozen rules once on the holdout.
- **Refill scope (new variants on untapped dimensions only; no prior test repeated):** all 19 variants
  below are NEW. Every rule string was asserted absent from the lane's prior rules (413-variant ledger
  + R1 8 + refill2 14 + refill3 23 = 458 variants; 453 distinct strings) and the dimensions were also
  checked against the `leg_filter_scan_nhl.csv` sweep cells (436 cells: no cal/ticket/hour/abs_spread
  cells there). Untapped dimensions used here: `cal_p` coverage and cal–price agreement/disagreement,
  the `live` boolean × price complement, `home_away` × mtype combos absent from the ledger
  (spread&away, prop_ast&away), exact `n_tickets` levels, finer ET start-hour buckets, the
  `abs_spread` field itself, the holdout-only `KXNHL1PSPREAD` series, and Kalshi-universe **3-way**
  cells (the prior 105-cell Kalshi ledger had only 1- and 2-way cells).
- **Result: 0 CONFIRMED, 3 NOT CONFIRMED, 16 INCONCLUSIVE.** No NHL 80–95% sub-market filter in this
  family is confirmed for the ladder. NOT CONFIRMED: `n_tickets>=5`, `n_tickets 3–4`,
  `start_et_hour 19-20` (each has holdout n>=10 and >=5 games but fails discovery multiplicity
  and/or fold stability).
- **Multiple testing:** new family m=18 with a discovery p (the `KXNHL1PSPREAD` variant has disc n=0):
  BH q=0.10 rank-1 threshold 0.00556, smallest new p = 0.0831 → **0 pass**; Bonferroni 0.05/18 =
  0.00278 → **0 pass**. Global cumulative family m=475 (457 prior p + 18 new): **0 of the 19 new
  variants pass global BH or Bonferroni** (global smallest p = 0.000106 is the pre-existing historical
  book-contract cell, not in this family, not Kalshi, with no holdout rows). Ledger:
  `research/freebuff_runs/gb200_014_r4_work/multiple_testing_ledger_r4.jsonl`.
- **Variant count: 19 new variants this refill** (16 real-leg + 3 Kalshi-universe) —
  **cumulative lane: 477 rules tested = 458 prior + 19 new** (475 with a non-null discovery p).

## Method red-team notes (schema equivalences verified on discovery only)

- `b2b == True` is **identical** to `rest_days <= 1` on all 950 discovery rows where both are present,
  so any `b2b`-field cell would duplicate the prior `rest_b=b2b` ledger cells — excluded from this family.
- The `live` boolean is near-identical to `lead_h <= 0` (80 live-flag rows vs 82 `lead_h<0` rows,
  2 discordant, 11 rows with `lead_h` null) — the live×price cells below are therefore near-complements
  of the prior `lead_b=live` cells, with materially different masks (price/mtype restrictions).
- `abs_spread` is constant **1.5 on 1,043/1,049 (99.4%)** discovery legs; `abs_spread==0` has n=6 in
  2 games. The "wide-spread contract" field cannot stratify NHL real legs in this extract
  (the Kalshi-universe bid–ask width is the usable wide-spread dimension, tested in the K cells).
- Degenerate/unavailable for this NHL band (`prot` all False, `period` all "full",
  `base_l5_min`/`base_l10_min`/`base_season_min`/`base_start_rate_l10`/`base_dnp_l5`/`proj_min_logged`
  all null on every discovery and holdout row): protected-leg, period, and player-minutes/role
  sub-market splits **cannot** be tested on NHL real legs — recorded here so they are not re-proposed.
- Start times are full timestamps converted to America/New_York (ET hour); no raw UTC date slicing.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `cal_p_missing & mtype=prop_pts` | 344 | 89.8% | 87.4% | 3/3 valid, mixed signs | 0 | — | — | INCONCLUSIVE |
| NHL | `cal_agree_abs_gap<0.02 (cal present)` | 416 | 90.9% | 89.1% | 2/3 valid; same sign | 4 | 100.0% | 88.5% | INCONCLUSIVE |
| NHL | `cal_p-price>=0.03 (cal present)` | 18 | 66.7% | 84.9% | 1/3 valid | 0 | — | — | INCONCLUSIVE |
| NHL | `live==True & price<0.90` | 43 | 79.1% | 84.8% | 1/3 valid | 5 | 100.0% | 88.0% | INCONCLUSIVE |
| NHL | `mtype=spread & ha=away` | 28 | 75.0% | 85.8% | 2/3 valid; same sign | 9 | 77.8% | 89.6% | INCONCLUSIVE |
| NHL | `mtype=prop_ast & ha=away` | 30 | 90.0% | 92.0% | 1/3 valid | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=team_total & side=yes` | 8 | 75.0% | 87.8% | 1/3 valid | 6 | 100.0% | 89.2% | INCONCLUSIVE |
| NHL | `n_tickets==2` | 183 | 89.6% | 87.7% | 3/3 valid; same sign | 4 | 75.0% | 86.5% | INCONCLUSIVE |
| NHL | `n_tickets>=5` | 134 | 88.8% | 89.5% | 2/3 valid, mixed signs | 17 | 88.2% | 91.3% | NOT CONFIRMED |
| NHL | `n_tickets>=3 & n_tickets<=4` | 183 | 86.3% | 87.5% | 3/3 valid, mixed signs | 13 | 92.3% | 89.8% | NOT CONFIRMED |
| NHL | `start_et_hour>=21` | 418 | 88.8% | 88.8% | 3/3 valid, mixed signs | 8 | 87.5% | 89.4% | INCONCLUSIVE |
| NHL | `start_et_hour 19-20` | 539 | 88.9% | 87.4% | 3/3 valid, mixed signs | 34 | 91.2% | 90.8% | NOT CONFIRMED |
| NHL | `start_et_hour==22` | 249 | 89.6% | 88.6% | 3/3 valid, mixed signs | 2 | 50.0% | 85.5% | INCONCLUSIVE |
| NHL | `abs_spread==0` | 6 | 66.7% | 86.5% | 0/3 valid | 0 | — | — | INCONCLUSIVE |
| NHL | `series=KXNHL1PSPREAD` | 0 | — | — | 0/3 valid | 4 | 100.0% | 91.2% | INCONCLUSIVE |
| NHL | `live==True & mtype=total` | 21 | 81.0% | 88.2% | 2/3 valid, mixed signs | 3 | 100.0% | 90.0% | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Total & side=yes & width_b>=2c` | 117 | 85.5% | 87.9% | 3/3 valid, mixed signs | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `leg_type=player_no & width_b>=3c & timing_b=<=30m` | 250 | 89.2% | 90.5% | 2/3 valid, mixed signs | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=NHL Points & ask>=0.93 & width_b>=2c` | 196 | 91.8% | 94.0% | 2/3 valid; same sign | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |

Notes:

- Discovery edges (pp): cal-missing prop_pts +2.47 (p=0.178), cal-agree +1.81 (p=0.318),
  cal>=+0.03 **−18.22 (p=0.0831, n=18, 9 games, 1 valid fold)**, live&price<.90 −5.74 (p=0.256),
  spread&away **−10.82 (p=0.171, fold-stable 2/2)**, prop_ast&away −2.03 (p=0.667),
  team_total YES −12.75 (n=8, p=0.394), nt==2 +1.93 (p=0.409, fold-stable),
  nt>=5 −0.70 (p=0.856), nt3–4 −1.11 (p=0.616), hour>=21 −0.04 (p=0.977),
  hour19–20 +1.49 (p=0.408), hour22 +0.92 (p=0.649), abs_spread0 −19.83 (n=6, 2 games),
  live&total −7.24 (p=0.395); Kalshi K1 −2.45 (p=0.448), K2 −1.27 (p=0.620), K3 −2.14 (p=0.259).
- Holdout coverage is structural: the Dec 28–29 holdout has **zero prop legs**, only 4 cal-present
  legs, and 3–9 rows in most live/ha cells, so those verdicts are INCONCLUSIVE by the fixed rule
  (holdout n<10 or <5 games), not evidence for or against.
- `series=KXNHL1PSPREAD` (1st-period spread) has **zero discovery rows** and 4 holdout rows (4/4 hit
  vs 91.2% price): a contract family that appears only in the holdout sample. It cannot be confirmed
  or refuted here; forward-test only. It is counted in the 19-variant family but excluded from the
  BH denominator (no discovery p), as in prior passes.

## Multiple-testing ledger (this refill)

- New family: m = 18 (19 variants, 1 null p). BH q=0.10 rank-1 threshold = 0.00556; smallest new
  p = 0.0831 (`cal_p-price>=0.03`) → **0 pass**. Bonferroni 0.05/18 = 0.00278 → **0 pass**.
- Global cumulative family: m = 475 (457 prior p + 18 new). BH rank-1 threshold = 0.00021;
  global smallest p = 0.000106 (pre-existing historical `close_ml_b=<0.45` cell) → that cell remains
  the lane's only global BH/Bonferroni passer; **none of the 19 new variants passes global BH or
  Bonferroni**.
- Ledger: `research/freebuff_runs/gb200_014_r4_work/multiple_testing_ledger_r4.jsonl`
  (per-variant p, n, games, BH/Bonferroni flags for new-family and global corrections).

## Descriptive cautions (all unconfirmed — do not deploy)

- `mtype=spread & ha=away` is the most persistent caution in this family: discovery −10.82pp
  (n=28, 25 games, fold-stable 2/2 same sign), holdout −11.78pp on n=9 (<10) → INCONCLUSIVE by
  coverage. Same sign in both samples, but discovery fails multiplicity (p=0.171) — AVOID-candidate
  for forward testing only, consistent with prior spread cautions.
- `cal_p-price>=0.03` discovery −18.22pp is the smallest-p new cell (p=0.0831) but is n=18 in
  9 games with 1 valid fold and zero holdout cal rows in this cell → INCONCLUSIVE; do not treat the
  raw hit rate (66.7%) as a proven avoid rule.
- Sign flips on thin holdout cells (all INCONCLUSIVE, do not act): `live==True & price<0.90`
  (−5.74pp disc → 5/5 holdout), `mtype=team_total & side=yes` (−12.75pp, n=8 → 6/6 holdout),
  `live==True & mtype=total` (−7.24pp → 3/3 holdout), `n_tickets==2` (+1.93pp fold-stable disc →
  3/4 holdout). No variant replicates across discovery folds, multiplicity, **and** the holdout;
  a finding that does not replicate is NOT CONFIRMED.
- `n_tickets` exact levels show no stable pattern: nt==2 fold-stable positive in discovery but
  holdout n=4; nt>=5 and nt3–4 are NOT CONFIRMED (mixed folds; nt3–4 flips sign on holdout).
- ET start-hour buckets are all near-zero discovery edges (−0.04pp to +1.49pp, all p>=0.41) and
  hour19–20 is NOT CONFIRMED (mixed folds, holdout edge only +0.32pp). No early/late-start or
  prime-time NHL sub-market edge is supported.
- Kalshi 3-way cells are all modestly negative (−1.27pp to −2.45pp) with mixed folds except K3
  (fold-stable negative but p=0.259); the Kalshi source ends 2026-12-26, so holdout n=0 by coverage.

## Bottom line for the 4:30 AM NHL ladder

**No new NHL 80–95c sub-market filter is CONFIRMED; do not deploy any of the 19 rules above as a
proven edge.** This extends the cumulative lane conclusion (477 rules tested, 0 confirmed real-Kalshi
filters): the only defensible descriptive cautions remain the prior ones (high-price legs, real-ticket
spread legs — now including away spreads — live/after-start legs, `prop_ast`), all unconfirmed.
The `KXNHL1PSPREAD` series appearing only in the Dec 28–29 holdout (4/4) is a new contract family to
monitor in forward data, not a usable rule tonight. Schema limits recorded above (constant
`abs_spread`, all-null base minutes/start rates, all-False `prot`) mean wide-spread/protected/role
sub-market splits cannot be screened on NHL real legs from this extract at all.

## Data and method

- **Scoring:** two-sided cluster-robust score test of H0 mean(hit − price) = 0, clustered by
  `game_key` for real legs and by `game` for the Kalshi universe; T = sum(hit − price),
  denominator = sqrt(sum_g (sum_{i in g} (hit_i − price_i))²), p = 2·sf(|z|) — the same estimator
  as the R1/refill2/refill3 passes, for comparability.
- **Folds:** discovery date tertiles (cuts 2026-11-21 / 2026-12-08 for real legs; 2026-11-14 /
  2026-12-03 for the Kalshi cells). A fold is valid with n>=8 and >=3 games; fold stability =
  >=2 valid folds with the same edge sign.
- **Verdict rule (fixed before holdout scoring, unchanged from prior passes):** CONFIRMED requires
  discovery BH/Bonferroni significance (new family) + fold stability + holdout n>=10 and >=5 games
  + same edge sign + holdout p<=0.10; NOT CONFIRMED when holdout n>=10 and >=5 games but discovery
  fails multiplicity/fold stability or the sign does not replicate; INCONCLUSIVE otherwise.
- **Freeze discipline:** the discovery script asserts `placed_date < 2026-12-28` on the rows it
  scores and writes `frozen_rules.json`; the holdout script loads holdout rows separately and scores
  once. No holdout outcome was used to choose, drop, or tune any variant.

## Guardrails

- NHL only; never pooled with NBA/NFL/NCAAB/NCAAF. All prices are real Kalshi ticket prices for
  real-leg variants and real Kalshi asks for the Kalshi-universe variants. **No `fs_parlay_legs`
  synthetic-ask rows are used anywhere in this pass** (no translated_main_fair ROI/EDGE claims),
  and no maker-priced claim is made, so no maker-fill adverse-selection simulation was required.
- Holdout (placed >= 2026-12-28) was excluded from all selection and tuning; scored once after freezing.
- No DB opened, no `.db` read, no live model/process/trading API touched, no orders, no git
  operations (no commit/push), no secrets read or printed. Compute was local and lightweight
  (1,049-row NHL discovery band + 2,203-row Kalshi extract; well under the 512 MB local cap and
  the >=3 GiB memory floor), so no fleet offload was needed.

## Files

- `research/freebuff_runs/gb200_014_r4_work/gb200_014_r4_rules.py` — loaders (discovery/holdout separated), derived ET hour, variant definitions, scoring helpers
- `research/freebuff_runs/gb200_014_r4_work/gb200_014_r4_discovery.py` — discovery-only scoring + rule freeze + novelty assertion + BH/ledger
- `research/freebuff_runs/gb200_014_r4_work/gb200_014_r4_holdout.py` — one-time frozen-rule holdout scoring + verdicts
- `research/freebuff_runs/gb200_014_r4_work/discovery_results.json`, `holdout_results.json`, `frozen_rules.json`
- `research/freebuff_runs/gb200_014_r4_work/multiple_testing_ledger_r4.jsonl`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill4.md`
  (copy: `research/freebuff_runs/gb200_014_r4_work/00_FBQ-GB200-014-R1_refill4.md`)
- Read-only inputs and prior lane outputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`,
  `research/freebuff_runs/gb200_014_work/variant_ledger.csv` (413),
  `research/freebuff_runs/gb200_014_r1_work/results.json` (8),
  `research/freebuff_runs/gb200_014_r2_work/discovery_results.json` (14),
  `research/freebuff_runs/gb200_014_r3_work/discovery_results.json` (23),
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`
