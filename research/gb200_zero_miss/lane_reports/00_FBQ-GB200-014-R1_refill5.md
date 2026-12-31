# 00_FBQ-GB200-014-R1_refill5 — GB200-014 refill pass 5 (r5): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R1 refill pass 5 (r5) (F_submarkets, NHL only) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. Existing `GB200-014.md`, `GB200-014-R1.md`,
`00_FBQ-GB200-014-R1.md`, `00_FBQ-GB200-014-R1_refill2.md`,
`00_FBQ-GB200-014-R1_refill3.md`, `00_FBQ-GB200-014-R1_refill4.md`, the sweep ledgers
`research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`,
`leg_filter_stability_discovery.csv`, `leg_filter_eval.json`, and all prior work were read only
and are unchanged (no-overwrite guard checked: target path is not git-tracked and did not exist
before this run).

## Summary

- **Universe:** NHL only (never pooled). Source: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  price band `0.80 <= price <= 0.95` (real Kalshi ticket legs; the priority 80–95% per-leg band).
  Discovery (`is_holdout == 0`): **1,049 legs, 168 games, 23 dates** (2026-10-29..2026-12-27).
  Holdout (`is_holdout == 1`): **44 legs, 17 games, 2 dates** (2026-12-28..2026-12-29). Holdout cut
  verified in code: `is_holdout == 1` iff `placed_date >= 2026-12-28`; discovery rows are asserted
  strictly before 2026-12-28, and holdout rows on/after 2026-12-28, before any scoring. One
  supporting Kalshi-universe extract: NHL asks 0.85–0.95 (2,203 quotes, 373 games, 51 dates,
  2026-10-21..2026-12-26; ends before holdout so its holdout n is 0 by coverage).
- **Refill scope (new variants only; no prior test repeated):** **34 NEW variants = 26 real-leg +
  8 Kalshi-universe.** Every rule string was asserted absent from the 472 distinct rule strings
  already in the lane (413 ledger rows / 408 unique + R1 8 + refill2 14 + refill3 23 + refill4 19;
  prior p count 475). Untapped dimensions tested here: placement clock-hour in ET (early vs late
  line **placement**; prior timing was start lead only), raw single- vs multi-ticket low-liquidity,
  non-prop-only side / price / single-ticket / rest splits, total live-off / low-price / early-lead
  / side+price cells, spread single-ticket / home / high-price cells, alt-spread home, late
  `prop_pts` line, `prop_pts` ticket-count, `prop_ast` high-price, ET Friday, cal-gap sensitivity
  checks, and Kalshi fine quote timing / game_total / game_team / total-price cells.
- **Result: 0 CONFIRMED, 5 NOT CONFIRMED, 29 INCONCLUSIVE.** No NHL 80–95% sub-market filter in
  this family is confirmed for the 4:30 AM ladder. NOT CONFIRMED (holdout n>=10 and >=5 games,
  same edge sign, but discovery fails BH/Bonferroni and/or fold stability): `placed_et_hour 12-13`,
  `n_tickets==1`, `nonprop & side=no`, `nonprop & n_tickets==1`, `nonprop & price>=0.90`.
- **Multiple testing:** new family m=34 (all 34 have a discovery p): BH q=0.10 rank-1 threshold
  0.00294, smallest new p=0.0050 (`placed_et_hour 12-13`) → **0 pass**; Bonferroni 0.05/34=0.00147
  → **0 pass**. Global cumulative family m=509 (475 prior p + 34 new): **0 of the 34 new variants
  pass global BH or Bonferroni**; the global smallest p=0.0001056 is the pre-existing historical
  `close_ml_b=<0.45` cell (not in this family, not Kalshi, no holdout rows), which passes global BH
  at m=509 (rank-1 threshold 0.000196) but is just above Bonferroni 0.05/509=0.0000982.
  Ledger: `research/freebuff_runs/gb200_014_r5_work/multiple_testing_ledger_r5.jsonl`.
- **Variant count: 34 new variants this refill (26 real-leg + 8 Kalshi-universe) — cumulative lane:
  511 rules tested = 477 prior + 34 new (509 with a non-null discovery p; 506 distinct strings).**

## Method red-team notes

- Placement hour uses the full `placed` timestamp converted to **America/New_York** (`placed_et_hour`);
  game day-of-week uses full `start` timestamp converted to ET (`start_et_dow`). No raw UTC date
  slicing anywhere.
- `nonprop` = `mtype in {spread, total, team_total, moneyline}` (164 discovery legs, 92 games); all
  props are excluded from those masks (the Dec 28–29 holdout has zero prop legs anyway).
- `placed_et_hour 12-13` discovery is concentrated: 162 legs on **5 dates**, with 154/162 legs in a
  single discovery fold (29 games) — hence only 1 valid fold. This is why it fails fold stability
  even though the pooled discovery p=0.0050. Treat any early-placement signal as a forward-test
  hypothesis, not a confirmed edge.
- `cal_p` is present on 544/1,049 discovery rows; `cal_p-price>=0.05` has only n=2 (1 game), and
  `cal_p-price<=-0.03` n=68 (21 games). These are cal-only sensitivity checks (distinct from the
  prior `gap_b` cells, which used `model_p - price`).
- Holdout feature coverage is structural: 0 prop legs, 0 Friday-start legs, and only 4 cal-present
  legs; most rule verdicts are INCONCLUSIVE by coverage, not by evidence.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Fold validity counts valid folds (n>=8 and >=3 games) among discovery date tertiles (cuts
2026-11-21 / 2026-12-08 for real legs; 2026-11-14 / 2026-12-03 for Kalshi). "stable" means >=2 valid
folds with the same edge sign.

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `placed_et_hour 12-13` | 162 | 93.8% | 0.863 | 1 valid; unstable | 10 | 100.0% | 0.922 | NOT CONFIRMED |
| NHL | `placed_et_hour 14-16` | 381 | 88.7% | 0.880 | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `placed_et_hour 17-19` | 333 | 88.3% | 0.880 | 3 valid; mixed | 6 | 83.3% | 0.918 | INCONCLUSIVE |
| NHL | `placed_et_hour>=20` | 155 | 87.1% | 0.891 | 3 valid; mixed | 9 | 88.9% | 0.897 | INCONCLUSIVE |
| NHL | `n_tickets==1` | 549 | 90.0% | 0.878 | 3 valid; mixed | 10 | 100.0% | 0.916 | NOT CONFIRMED |
| NHL | `n_tickets==1 & price<0.90` | 345 | 87.5% | 0.853 | 3 valid; mixed | 3 | 100.0% | 0.877 | INCONCLUSIVE |
| NHL | `nonprop & side=no` | 108 | 82.4% | 0.864 | 3/3 valid; stable (neg) | 37 | 89.2% | 0.908 | NOT CONFIRMED |
| NHL | `nonprop & side=yes` | 56 | 89.3% | 0.873 | 2/2 valid; stable (pos) | 7 | 100.0% | 0.893 | INCONCLUSIVE |
| NHL | `nonprop & n_tickets==1` | 86 | 81.4% | 0.860 | 3 valid; mixed | 10 | 100.0% | 0.916 | NOT CONFIRMED |
| NHL | `nonprop & price>=0.90` | 48 | 89.6% | 0.921 | 3/3 valid; stable (neg) | 31 | 90.3% | 0.919 | NOT CONFIRMED |
| NHL | `mtype=total & live==False` | 74 | 89.2% | 0.857 | 2/2 valid; stable (pos) | 6 | 83.3% | 0.927 | INCONCLUSIVE |
| NHL | `mtype=total & price<0.86` | 47 | 80.8% | 0.826 | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=total & lead_h>=4` | 31 | 87.1% | 0.863 | 1 valid; unstable | 5 | 100.0% | 0.930 | INCONCLUSIVE |
| NHL | `mtype=spread & n_tickets==1` | 25 | 72.0% | 0.845 | 2/2 valid; stable (neg) | 2 | 100.0% | 0.895 | INCONCLUSIVE |
| NHL | `mtype=spread & ha=home` | 22 | 86.4% | 0.869 | 1 valid; unstable | 7 | 100.0% | 0.897 | INCONCLUSIVE |
| NHL | `mtype=spread & price>=0.90` | 14 | 85.7% | 0.919 | 1 valid; unstable | 9 | 88.9% | 0.914 | INCONCLUSIVE |
| NHL | `mtype2=alt_spread & ha=home` | 14 | 78.6% | 0.894 | 1 valid; unstable | 7 | 100.0% | 0.897 | INCONCLUSIVE |
| NHL | `mtype=prop_pts & lead_h<0.5` | 42 | 78.6% | 0.861 | 3/3 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=prop_pts & n_tickets>=2` | 249 | 87.5% | 0.867 | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=prop_ast & price>=0.92` | 39 | 89.7% | 0.935 | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `start_et_dow==4 (Friday)` | 247 | 90.7% | 0.885 | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=spread & ha=away & price>=0.90` | 8 | 87.5% | 0.914 | 0 valid | 5 | 80.0% | 0.922 | INCONCLUSIVE |
| NHL | `cal_p-price>=0.05 (cal present)` | 2 | 100.0% | 0.850 | 0 valid | 0 | — | — | INCONCLUSIVE |
| NHL | `cal_p-price<=-0.03 (cal present)` | 68 | 89.7% | 0.876 | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `nonprop & rest_days>=3` | 24 | 91.7% | 0.881 | 1 valid; unstable | 4 | 100.0% | 0.897 | INCONCLUSIVE |
| NHL | `mtype=total & side=yes & price>=0.90` | 10 | 90.0% | 0.922 | 0 valid | 1 | 100.0% | 0.900 | INCONCLUSIVE |
| NHL (kalshi_universe) | `quote 120-360m` | 107 | 87.8% | 0.893 | 2 valid; mixed | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `quote >=360m` | 43 | 95.3% | 0.899 | 2/2 valid; stable (pos) | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Total & side=no & ask>=0.90` | 328 | 90.8% | 0.925 | 3/3 valid; stable (neg) | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Total & side=yes & ask>=0.90` | 100 | 91.0% | 0.910 | 3 valid; mixed | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `leg_type=game_total & ask>=0.90 & timing_b=<=30m` | 148 | 89.2% | 0.920 | 2 valid; mixed | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Total & timing_b=<=30m & width_b>=2c` | 41 | 85.4% | 0.902 | 1 valid; unstable | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask>=0.90 & width_b>=2c & timing_b=30-120m` | 109 | 93.6% | 0.926 | 2 valid; mixed | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `leg_type=game_team & ask>=0.90 & timing_b=<=30m` | 39 | 92.3% | 0.918 | 1 valid; unstable | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |

Notes:

- Discovery edges (pp): early-placement hour 12–13 **+7.51 (p=0.0050, n=162, 5 dates, only 1 valid
  fold)**, hour 14–16 +0.70 (p=0.707), hour 17–19 +0.26 (p=0.904), hour>=20 −2.05 (p=0.326);
  `n_tickets==1` +2.18 (p=0.123), tickets==1 & price<.90 +2.24 (p=0.256); nonprop & NO **−3.96
  (p=0.294, fold-stable)**, nonprop & YES +2.02 (p=0.607), nonprop & tickets==1 −4.58 (p=0.287),
  nonprop & price>=.90 **−2.56 (p=0.614, fold-stable)**; total & live-off +3.45 (p=0.343),
  total & price<.86 −1.72 (p=0.758), total & lead>=4 +0.84 (p=0.889); spread & tickets==1 **−12.48
  (p=0.170, fold-stable)**, spread & home −0.55 (p=0.954), spread & price>=.90 −6.21 (p=0.511),
  alt_spread & home −10.86 (p=0.453); prop_pts & lead<.5h **−7.48 (p=0.163, fold-stable)**, prop_pts
  & tickets>=2 +0.88 (p=0.672), prop_ast & price>=.92 −3.74 (p=0.294); Friday +2.20 (p=0.378);
  spread & away & price>=.90 −3.88 (n=8); cal-gap +15.0 (n=2) / cal gap<=−.03 +2.12 (n=68);
  nonprop & rest>=3 +3.54 (n=24); total YES & price>=.90 −2.20 (n=10).
- Kalshi edges (pp): quote 120–360m −1.48 (p=0.672), quote>=360m **+5.47 (p=0.119, fold-stable)**,
  Total NO & ask>=.90 **−1.68 (p=0.293, fold-stable)**, Total YES & ask>=.90 −0.00 (p=1.0), game_total
  & ask>=.90 & <=30m −2.85 (p=0.253), Total & <=30m & width>=2c −4.88 (p=0.369), ask>=.90 & width>=2c
  & 30–120m +1.00 (p=0.654), game_team & ask>=.90 & <=30m +0.51 (p=0.907).
- `placed_et_hour 12-13` is the smallest new p (0.0050) and is 10/10 on the holdout (6 games,
  +7.8pp, p=0.0207, same sign), but it fails discovery multiplicity (BH rank-1 threshold 0.00294)
  and fold stability (154/162 discovery legs in one fold) → **NOT CONFIRMED** by the fixed rule.
  Do not deploy it as a proven edge; forward-test only.
- `n_tickets==1` is also 10/10 on holdout (6 games, +8.4pp, p=0.028, same sign) but discovery folds
  are mixed (F1 −4.1pp, F2 +2.4pp, F3 +4.8pp) and p=0.123 fails multiplicity → **NOT CONFIRMED**.
- Persistent descriptive cautions (all **NOT CONFIRMED**, do not treat as proven):
  `nonprop & side=no` (fold-stable −3.96pp discovery; holdout n=37 −1.57pp same sign, p=0.779) and
  `nonprop & price>=0.90` (fold-stable −2.56pp discovery; holdout n=31 −1.58pp same sign, p=0.810)
  both fail multiplicity but replicate the negative sign on the holdout; `nonprop & n_tickets==1`
  splits sign on holdout (10/10) and is NOT CONFIRMED.
- Other caution cells with no or thin holdout coverage: `mtype=spread & n_tickets==1` (−12.48pp,
  n=25, holdout n=2, 2/2 negative folds), `mtype=prop_pts & lead_h<0.5` (−7.48pp, n=42, 3/3 negative
  folds, no holdout props), `mtype=prop_ast & price>=0.92` (−3.74pp, n=39) — all INCONCLUSIVE.
- Kalshi `quote >=360m` (+5.47pp, n=43, 14 games, 2/2 positive folds) is the only fold-stable
  positive Kalshi cell but p=0.119 fails multiplicity and the source has no holdout rows →
  INCONCLUSIVE. Kalshi `Total & side=no & ask>=.90` is 3/3 fold-stable negative (n=328, 51 dates)
  but p=0.293 and no holdout → INCONCLUSIVE.

## Multiple-testing ledger (this refill)

- New family: m = 34 (all 34 have non-null discovery p). BH q=0.10 rank-1 threshold = 0.10/34 =
  0.00294; smallest new p = 0.0050 (`placed_et_hour 12-13`) → **0 pass**. Bonferroni 0.05/34 =
  0.00147 → **0 pass**.
- Global cumulative family: m = 509 (475 prior p + 34 new). Global smallest p = 0.0001056
  (pre-existing historical `close_ml_b=<0.45` cell) passes global BH (rank-1 threshold 0.000196)
  but is above Bonferroni 0.05/509 = 0.0000982; **none of the 34 new variants passes global BH or
  Bonferroni**.
- Ledger: `research/freebuff_runs/gb200_014_r5_work/multiple_testing_ledger_r5.jsonl`
  (per-variant p, n, games, edge, fold flags, BH/Bonferroni flags for new-family and global).

## Bottom line for the 4:30 AM NHL ladder

**No new NHL 80–95c sub-market filter is CONFIRMED; do not deploy any of the 34 rules above as a
proven edge.** This extends the cumulative lane conclusion (511 variants tested, 0 confirmed
real-Kalshi filters). The most useful forward-test hypotheses are `placed_et_hour 12-13`
(smallest new p, 10/10 holdout but single-fold discovery and fails multiplicity) and `n_tickets==1`
(low-liquidity single-ticket, 10/10 holdout but mixed discovery folds); neither is confirmed. The
most persistent descriptive avoid-cautions remain high-price non-prop legs, non-prop NO legs,
low-liquidity spread legs, late-line `prop_pts`, and `prop_ast` — all unconfirmed and several with
thin/no holdout coverage. Schema limits from prior passes still hold (all-null base minutes/start
rates, all-False `prot`, constant `abs_spread` on 99.4% of discovery legs), so protected/role/wide-
spread splits are not screenable on these real NHL legs.

## Data and method

- **Scoring:** two-sided cluster-robust score test of H0 mean(hit − price) = 0, clustered by
  `game_key` for real legs and by `game` for the Kalshi universe; T = sum(hit − price), denominator
  = sqrt(sum_g (sum_{i in g} (hit_i − price_i))²), p = 2·sf(|z|) — same estimator as R1/refill2/
  refill3/refill4 for comparability.
- **Folds:** discovery date tertiles (cuts 2026-11-21 / 2026-12-08 for real legs; 2026-11-14 /
  2026-12-03 for the Kalshi cells). A fold is valid with n>=8 and >=3 games; fold stability =
  >=2 valid folds with the same edge sign.
- **Verdict rule (fixed before holdout scoring, unchanged from prior passes):** CONFIRMED requires
  discovery BH/Bonferroni significance (new family) + fold stability + holdout n>=10 and >=5 games
  + same edge sign + holdout p<=0.10; NOT CONFIRMED when holdout n>=10 and >=5 games but discovery
  fails multiplicity/fold stability or the sign does not replicate; INCONCLUSIVE otherwise.
- **Freeze discipline:** the discovery script asserts `placed_date < 2026-12-28` on rows it scores
  and writes `frozen_rules.json`; the holdout script loads holdout rows separately and scores the
  frozen rules once. No holdout outcome was used to choose, drop, or tune any variant.

## Guardrails

- NHL only; never pooled with NBA/NFL/NCAAB/NCAAF. All prices are real Kalshi ticket prices for
  real-leg variants and real Kalshi asks for the Kalshi-universe variants. **No `fs_parlay_legs`
  synthetic-ask rows are used anywhere in this pass** (no translated_main_fair ROI/EDGE claims), and
  no maker-priced claim is made, so no maker-fill adverse-selection simulation was required.
- Holdout (placed >= 2026-12-28) was excluded from all selection and tuning; scored once after
  freezing. ET conversions used full timestamps; no raw UTC date slicing.
- No DB opened, no `.db` read, no live model/process/trading API touched, no orders, no git
  operations (no commit/push), no secrets read or printed. Compute was local and lightweight
  (1,049-row NHL discovery band + 2,203-row Kalshi extract; well under the 512 MB local cap and the
  >=3 GiB memory floor), so no fleet offload was needed.

## Files

- `research/freebuff_runs/gb200_014_r5_work/gb200_014_r5_rules.py` — loaders, ET fields, variant
  definitions, scoring helpers, prior-ledger collector (includes r4)
- `research/freebuff_runs/gb200_014_r5_work/gb200_014_r5_discovery.py` — discovery-only scoring,
  rule freeze, novelty assertion, BH/Bonferroni ledger
- `research/freebuff_runs/gb200_014_r5_work/gb200_014_r5_holdout.py` — one-time frozen-rule holdout
  scoring + verdicts
- `research/freebuff_runs/gb200_014_r5_work/discovery_results.json`, `holdout_results.json`,
  `frozen_rules.json`, `multiple_testing_ledger_r5.jsonl`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill5.md`
  (copy: `research/freebuff_runs/gb200_014_r5_work/00_FBQ-GB200-014-R1_refill5.md`)
- Read-only inputs and prior lane outputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`,
  `research/freebuff_runs/gb200_014_work/variant_ledger.csv` (413 rows),
  `research/freebuff_runs/gb200_014_r1_work/results.json`,
  `research/freebuff_runs/gb200_014_r2_work/discovery_results.json`,
  `research/freebuff_runs/gb200_014_r3_work/discovery_results.json`,
  `research/freebuff_runs/gb200_014_r4_work/discovery_results.json`,
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`,
  `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`
