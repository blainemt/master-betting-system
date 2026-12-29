These dates were used before: results can only KILL or NOMINATE a forward paper test (no live authorization).

# FBQ-870: Do 12- and 16-leg anti-correlated tickets lose less than random ones?

## Verdict

**KILL.** Anti-correlated tickets do not beat random tickets. In the test and holdout splits the paired anti-minus-random difference is negative at every haircut, leg count and pricing that gates a nomination. No gate row reaches t >= 3.0, and none is positive. The one-leg-per-game control is also worse than random, so the game-dedup constraint alone produces the gap; the slot rule (holdout-only in the slot-known pool) does not reverse it.

This is a KILL for this construction on this data. It is not evidence that cross-game correlation is unimportant in general.

Supersedes `fbqx870_anticorrelated_12_16_leg_report_v1_prior_run_superseded.md`. That v1 run had three defects, so its ROI numbers are invalid: (a) the haircut multiplied the price by 0.80/0.60, which inverts the direction of the RFQ haircut (payout shrinks, so the effective price must rise: P_eff = prod/h); (b) the "over/favourite" direction label was not faithful; (c) the "game cluster" was an anchor-game proxy with no paired date-level test.

## Data and split

- Input: `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`, 50,022 rows, 13 columns, identical copy staged at `research/freebuff_runs/fbqx870_work/input/`. All asks in 0.85-0.95. Dates 2025-11-03 to 2026-12-26 (234 dates). Columns used: date, sport, game, stat_family, leg_type, kalshi_ticker, side, ask, outcome_hit.
- Start times: `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` (3,028,906 rows, identical copy staged). Used only to map ticker to `game_start_utc`, converted to America/New_York slate date and 2-hour slot. Raw UTC dates were not sliced.
- Book snapshot export (`book_game_snapshots_dec.parquet`, 1,515,041 rows) was verified but not used for pricing. `data/odds_hist.db` was not opened. No protected DB, recorder, or live file was touched.
- Split: train <= 2026-09-30 (149 dates), test 2026-10-01..2026-11-30 (61 dates), holdout 2026-12-01..2026-12-26 (24 dates). No results on or after 2026-12-27 were read.
- Cleaning: 16 tickers appear on both YES and NO sides and were dropped. 9 legs whose snapshot ET slate date disagreed with the export date were dropped. Final pool: 49,981 legs, 234 dates, 5,187 games.
- Coverage vs. the F3 gate: 234 dates and 49,981 legs satisfy the 15+ date / 23k+ leg rule. Real_kalshi_combos.jsonl was not used.
- Data limitation: the slot-known pool has zero train and zero test legs (only 16,405 holdout legs over 20 dates). The slot rule therefore has no train or test evidence at all, and the holdout slot result rests on 20 dates.

## Constructions (per date, per k in {12,16}, 1,000 seeded draws each)

- `random`: k distinct legs, unconstrained.
- `one_per_game`: k distinct games, one random leg each.
- `anti`: one leg per game, and at most one "correlated" leg (over/total or team-yes) per (2-hour ET slot, sport). Non-correlated legs are not slot-constrained.
- Pools: `all` (every eligible leg) and `slotknown` (legs with a valid snapshot start time).
- A date is eligible for a construction only if it has enough distinct legs or games; the diffs use only dates where both arms are eligible.

## Pricing

- Ticket price P = prod(ask) / h, with h in {1.00, 0.80, 0.60} (fraction of the named multiple retained; prod/h is the correct direction).
- Cost = P + f * P * (1 - P), f = 0.07 taker, 0.0175 maker-stress fee rate.
- ROI = 1/cost - 1 if every leg hit, else -1.
- Maker-stress rows apply the fee rate only. They are not empirical maker fills and make no maker ROI claim.

## Inference

- Paired diff per date: mean ROI(construction) - mean ROI(random), same pool, date, k and pricing.
- SEs are clustered by game (the ticket's anchor game, the lowest game code among its legs) and by ET date; the **larger** of the two is reported as `se_larger`. In 228 of the 240 finite ledger rows the date-clustered SE is larger; in 12 test paired-diff rows the game-clustered SE is larger by at most 7.9%, and those t statistics are slightly smaller. All 120 slot-known train/test rows have no eligible dates and are left empty.
- t = mean / SE, p from a normal approximation. BH q-values across all 360 variants are in the ledger.

## Multiple-testing ledger

360 variants in total: 216 level rows (3 constructions x 2 pools x 2 k x 3 haircuts x 2 fee rates x 3 splits, with splits that have no eligible dates left empty) and 144 paired-difference rows (2 constructions vs random x 2 pools x 2 k x 3 haircuts x 2 fees x 3 splits). Each ledger row reports `se_date_clustered`, `se_game_clustered`, `se_larger`, and `t`. Ledger: `research/freebuff_runs/fbqx870_work/v5_out_1/000/output/fbqx870_v5_ledger.csv`. Per-date detail: `.../fbqx870_v5_per_date.csv`. Summary JSON: `.../fbqx870_v5_results.json`.

## Key results: paired diff vs random, taker fee (ROI units)

| Pool | Construction | k | h | Split | Dates | Diff | SE(larger) | t |
|---|---|---:|---:|---|---:|---:|---:|---:|
| all | anti | 12 | 0.80 | train | 41 | -0.0964 | 0.0300 | -3.22 |
| all | anti | 12 | 0.80 | test | 38 | -0.0255 | 0.0167 | -1.53 |
| all | anti | 12 | 0.80 | holdout | 22 | -0.0271 | 0.0191 | -1.42 |
| all | anti | 12 | 0.60 | holdout | 22 | -0.0204 | 0.0144 | -1.42 |
| all | anti | 16 | 0.80 | train | 23 | -0.1804 | 0.0617 | -2.92 |
| all | anti | 16 | 0.80 | test | 36 | -0.0407 | 0.0167 | -2.43 |
| all | anti | 16 | 0.80 | holdout | 21 | -0.0347 | 0.0312 | -1.11 |
| all | one_per_game | 12 | 0.80 | test | 38 | -0.0265 | 0.0168 | -1.57 |
| all | one_per_game | 12 | 0.80 | holdout | 22 | -0.0252 | 0.0138 | -1.82 |
| all | one_per_game | 16 | 0.80 | test | 36 | -0.0325 | 0.0180 | -1.80 |
| all | one_per_game | 16 | 0.80 | holdout | 21 | -0.0271 | 0.0207 | -1.31 |
| slotknown | anti | 12 | 0.80 | holdout | 20 | -0.0407 | 0.0197 | -2.07 |
| slotknown | anti | 16 | 0.80 | holdout | 20 | -0.0515 | 0.0315 | -1.63 |

Signs are negative across the board in every test and holdout row, at every haircut, for both fee rates (the 0.0175 fee rows are in the ledger). The 0.60 haircut rows are the same sign and scale down by about 25%, as expected.

## Level ROI (taker, h = 0.80, test / holdout)

| Pool | Construction | k | Test ROI | Holdout ROI |
|---|---|---:|---:|---:|
| all | random | 12 | -34.4% | -21.7% |
| all | anti | 12 | -39.9% | -33.9% |
| all | one_per_game | 12 | -40.0% | -33.8% |
| all | random | 16 | -33.9% | -33.8% |
| all | anti | 16 | -46.7% | -37.8% |
| all | one_per_game | 16 | -45.9% | -37.0% |

Hit rate is lower for anti than random in every test and holdout row (12 legs test: 23.4% vs 25.2%; 16 legs test: 14.1% vs 16.9%). Average product of asks is about the same across constructions (0.29-0.30 at 12 legs; 0.20 at 16 legs), so the gap is about hit rate, not price.

## Descriptive correlation diagnostic (realised outcomes, not a test)

Co-hit lift P(both hit) / (P(hit_i) P(hit_j)), pooled per split:

| Split | Same-game lift | Cross-game lift |
|---|---:|---:|
| train | 1.0082 | 1.0009 |
| test | 1.0092 | 1.0001 |
| holdout | 1.0022 | 1.0001 |

Same-game legs co-hit slightly more often than independence predicts. Cross-game legs are essentially independent, which matches the CLA-087 near-zero cross-game correlation. The anti rule removes mostly same-game pairs, so it removes a small positive co-hit effect and lowers ticket hit rate. The sign agrees with the hit-rate gap above. These lifts are pooled and not significance-tested, so they are a mechanism hint only.

## Maker adverse-selection check

No maker-priced ROI or EDGE claim is made, so the FBQ-400 `maker_fill_simulator.py` gate on `shadow_sim.parquet` is not triggered for this report. The earlier v1 maker run used the same panel: 10 dates, below the 15-date coverage gate, and it is diagnostic only. It is retained in the superseded v1 report and is not evidence here.

## Decision

- Anti-correlated 12- and 16-leg tickets do not beat random tickets, and they do worse in both test and holdout. The gate required positive t >= 3.0 in both test and holdout for both k, at h in {0.80, 0.60}, with taker fee, for both pools. None passes; the verdict in `fbqx870_v5_results.json` is KILL.
- No construction is nominated for a forward paper test.
- The slot rule cannot be validated: the slot-known pool has no train or test data, so the holdout evidence is 20 dates and insufficient on its own.
- No orders, RFQs, trading APIs, live model changes, or protected DB access were involved. Work ran on Agent37 (`run-batch`, 8 GB, one shard, cost well under $0.01 per run). No git commit or push.

## Reproduction

- Script: `research/freebuff_runs/fbqx870_work/v5/fbqx870_v5_agent37.py`
- Run: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbqx870_work/v5/fbqx870_v5_agent37.py --input research/freebuff_runs/fbqx870_work/input --pip numpy --pip pandas --pip pyarrow --memory 8`
- Output: `research/freebuff_runs/fbqx870_work/v5_out_1/000/output/`
- The prior v4 run is retained at `research/freebuff_runs/fbqx870_work/v4_out_3/000/output/` and has the same 360 variants and verdict; v5 adds explicit game- and date-clustered SE and reports the larger.
