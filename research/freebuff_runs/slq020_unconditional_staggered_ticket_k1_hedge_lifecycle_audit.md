# SLQ-020: Unconditional End-to-End Staggered Ticket + K-1 Hedge Lifecycle Audit

**Verdict: NO EDGE** (confidence: high)

## Strongest counterargument (tested first)

Hedging leg K only reduces variance on an **already-alive** ticket. It cannot rescue a negative-EV RFQ combo entry: Kalshi's empirical RFQ haircut `H = allin_mult / posted_mult` is below 1 (median 0.589 overall; by target multiple 20x: 0.744 (n=1), 50x: 0.706 (n=13), 100x: 0.634 (n=10), 250x: 0.615 (n=14), 500x: 0.503 (n=18)) and taker fees apply at entry. Unconditionally, initiating staggered high-multiple tickets to play the K-1 hedge game is expected to have negative `E[log W]` and higher ruin than holding cash.

**Result:** the counterargument is confirmed. The conditional hedge benefit is positive, but the unconditional full-lifecycle `dLogW` is negative vs cash in every primary cell (F1/F2, empirical H, q_fill=0.5, all tiers). No cell passes the positive-dLogW + BH<=0.05 gate. Verdict is **NO EDGE**.

## Data, folds, and hard rules

- Read-only SQLite on `file:/workspace/master-betting/data/odds_hist.db?mode=ro` only, for NBA `events.commence_time`. No other production DB, recorder, daemon, or trading API touched.
- Sources: `fs_parlay_legs.parquet` (NBA/NCAAB legs), `fs_nhl_dataset.parquet` (full-slate NHL prior-rate prop legs), `fs_ncaab_features.parquet` (NCAAB start times), `rfq_fills.csv` and `real_kalshi_combos.jsonl` (read-only), parent `fbq263` JSON.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded everywhere.
- Zero `gid` overlap check: {"F1": {"n_test_final_gids": 818, "overlap_with_train_leg_gids": 0}, "F2": {"n_test_final_gids": 827, "overlap_with_train_leg_gids": 0}}.
- Unconditional tickets: 2932 total across test seasons; empirical fraction where legs 1..K-1 all won = 0.0457. Selection was never conditioned on earlier legs winning.
  - NBA: 1000 tickets, seasons ['2024-25', '2025-26']
  - NHL: 981 tickets, seasons ['2024-25', '2025-26']
  - NCAAB: 951 tickets, seasons ['2024-25', '2025-26']
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`, per contract, exact cent rounding. Entry combo contract cost `c=1/(H*M_fair)` plus this taker fee (minimum $0.01 per contract).
- Sizing: desired stake max($1, 1% of bankroll), risk budget <= 50% of unreserved bankroll, integer contracts, $1 minimum trade. Ruin = wealth <= $1. Bankroll tiers: $10/$100/$1,000.
- Hedge only on tickets where legs 1..K-1 actually won; `s=clip(Kelly(p_K,c_eff,x),0,s_max)`; sport ask-gaps NBA 0.00c, NHL 3.40c, NCAAB 2.38c; `q_fill` in {0.0, 0.5, 1.0}; exact maker/taker fees. Hedged strategy reserves r=0.25 bankroll idle on each slate (opportunity drag).
- Conformal singles baseline: isotonic `p_model->hit` map fit on earliest 70% of training dates, 90% abs-error margin on final 30%, accept `p_low > ask + taker_fee`; taker YES, max 10 accepted per date. Available allowed model probabilities are market-derived for NBA/NHL (no historical model score in the allowed panels) and NCAAB `f_p_model` for F2; NCAAB F1 has no 2023-24 training panel. Under this gate zero legs are accepted in every fold/sport, so CONFORMAL_SINGLES degenerates to CASH_ZERO. This is reported explicitly rather than hidden.

## Empirical RFQ haircut H by target multiple

| Target M | n fills | median H | mean H | q25 | q75 | median n_legs |
|---|---:|---:|---:|---:|---:|---:|
| 20 | 1 | 0.744 | 0.744 | 0.744 | 0.744 | 34 |
| 50 | 13 | 0.706 | 0.780 | 0.678 | 0.928 | 33 |
| 100 | 10 | 0.634 | 0.691 | 0.512 | 0.859 | 34 |
| 250 | 14 | 0.615 | 0.625 | 0.410 | 0.810 | 36 |
| 500 | 18 | 0.503 | 0.556 | 0.416 | 0.691 | 41 |

Overall H median 0.589 (q25 0.436, q75 0.822, n=165). All medians are below 1.0.

## Primary strategy comparison (empirical H, q_fill=0.5)

Daily log-growth (`dLogW`), paired 5,000-path date-block bootstrap. `CASH_ZERO` is 0 by construction. ROI is realized unconditional `(total payout - total staked) / total staked`.

### Fold F1 -- ALL sports

| Tier | Strategy | dates | n tickets | realized ROI | realized dLogW/day | boot dLogW CI95 | boot P(ruin) | median terminal W |
|---:|---|---:|---:|---:|---:|---|---:|---:|
| $10 | UNHEDGED | 156 | 1463 | -0.2085 | -0.01305 | [-0.0396, +0.0221] | 0.615 | $1.04 |
| $10 | HEDGED | 156 | 1463 | -0.1416 | -0.01117 | [-0.0333, +0.0200] | 0.546 | $1.37 |
| $10 | SINGLES | 156 | 1463 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $10.00 |
| $10 | CASH_ZERO | 156 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $10.00 |
| $100 | UNHEDGED | 156 | 1463 | -0.6819 | -0.02736 | [-0.0456, -0.0111] | 0.375 | $1.56 |
| $100 | HEDGED | 156 | 1463 | -0.4540 | -0.02546 | [-0.0395, -0.0128] | 0.270 | $2.05 |
| $100 | SINGLES | 156 | 1463 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $100.00 |
| $100 | CASH_ZERO | 156 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $100.00 |
| $1000 | UNHEDGED | 156 | 1463 | -0.7084 | -0.04125 | [-0.0635, -0.0205] | 0.399 | $1.63 |
| $1000 | HEDGED | 156 | 1463 | -0.4727 | -0.03859 | [-0.0550, -0.0239] | 0.238 | $2.46 |
| $1000 | SINGLES | 156 | 1463 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $1000.00 |
| $1000 | CASH_ZERO | 156 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $1000.00 |

Paired differences (HEDGED - CASH and HEDGED - UNHEDGED) at <redacted>:
- HEDGED_vs_CASH: dLogW -0.03859, 95% CI [-0.0550, -0.0239], p=0
- HEDGED_vs_UNHEDGED: dLogW +0.00266, 95% CI [-0.0148, +0.0182], p=0.7136
- UNHEDGED_vs_CASH: dLogW -0.04125, 95% CI [-0.0635, -0.0205], p=0
- SINGLES_vs_CASH: dLogW +0.00000, 95% CI [+0.0000, +0.0000], p=1

### Fold F2 -- ALL sports

| Tier | Strategy | dates | n tickets | realized ROI | realized dLogW/day | boot dLogW CI95 | boot P(ruin) | median terminal W |
|---:|---|---:|---:|---:|---:|---|---:|---:|
| $10 | UNHEDGED | 159 | 1469 | -1.0000 | -0.01056 | [-0.0226, -0.0020] | 0.225 | $2.01 |
| $10 | HEDGED | 159 | 1469 | -1.0000 | -0.01056 | [-0.0208, -0.0022] | 0.205 | $1.91 |
| $10 | SINGLES | 159 | 1469 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $10.00 |
| $10 | CASH_ZERO | 159 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $10.00 |
| $100 | UNHEDGED | 159 | 1469 | -0.8914 | -0.02624 | [-0.0431, -0.0114] | 0.353 | $1.66 |
| $100 | HEDGED | 159 | 1469 | -0.7654 | -0.02419 | [-0.0378, -0.0120] | 0.227 | $2.29 |
| $100 | SINGLES | 159 | 1469 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $100.00 |
| $100 | CASH_ZERO | 159 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $100.00 |
| $1000 | UNHEDGED | 159 | 1469 | -0.9008 | -0.04211 | [-0.0624, -0.0244] | 0.418 | $1.36 |
| $1000 | HEDGED | 159 | 1469 | -0.7946 | -0.03861 | [-0.0628, -0.0080] | 0.415 | $1.94 |
| $1000 | SINGLES | 159 | 1469 | +0.0000 | +0.00000 | [+0.0000, +0.0000] | 0.000 | $1000.00 |
| $1000 | CASH_ZERO | 159 | 0 | +0.0000 | +0.00000 | [0,0] | 0.000 | $1000.00 |

Paired differences (HEDGED - CASH and HEDGED - UNHEDGED) at <redacted>:
- HEDGED_vs_CASH: dLogW -0.03861, 95% CI [-0.0628, -0.0080], p=0.0164
- HEDGED_vs_UNHEDGED: dLogW +0.00350, 95% CI [-0.0179, +0.0321], p=0.858
- UNHEDGED_vs_CASH: dLogW -0.04211, 95% CI [-0.0624, -0.0244], p=0
- SINGLES_vs_CASH: dLogW +0.00000, 95% CI [+0.0000, +0.0000], p=1

## Stress grid on H (B=$1,000, q_fill=0.5, ALL sports)

| Fold | H scenario | unhedged ROI | hedged ROI | hedged dLogW/day | hedged CI95 | P(ruin) | median W hedged | hedged vs cash p |
|---|---|---:|---:|---:|---|---:|---:|---:|
| F1 | emp | -0.7084 | -0.4727 | -0.03859 | [-0.0550, -0.0239] | 0.238 | $2.46 | 0 |
| F1 | H0.65 | -0.7227 | -0.4872 | -0.03819 | [-0.0537, -0.0243] | 0.208 | $2.59 | 0 |
| F1 | H0.75 | -0.7010 | -0.4581 | -0.04078 | [-0.0574, -0.0259] | 0.337 | $1.76 | 0 |
| F1 | H0.85 | -0.6817 | -0.4321 | -0.04110 | [-0.0581, -0.0259] | 0.348 | $1.67 | 0 |
| F1 | H0.95 | -0.6646 | -0.4113 | -0.03948 | [-0.0550, -0.0250] | 0.266 | $2.15 | 0 |
| F1 | H1.00 | -0.6571 | -0.4032 | -0.03998 | [-0.0553, -0.0258] | 0.286 | $2.00 | 0 |
| F2 | emp | -0.9008 | -0.7946 | -0.03861 | [-0.0628, -0.0080] | 0.415 | $1.94 | 0.0164 |
| F2 | H0.65 | -0.9098 | -0.7840 | -0.04019 | [-0.0651, -0.0080] | 0.472 | $1.47 | 0.0172 |
| F2 | H0.75 | -0.9000 | -0.7492 | -0.03802 | [-0.0632, -0.0044] | 0.415 | $2.06 | 0.0292 |
| F2 | H0.85 | -0.8895 | -0.7184 | -0.03760 | [-0.0624, -0.0060] | 0.389 | $2.26 | 0.0228 |
| F2 | H0.95 | -0.8801 | -0.6925 | -0.03801 | [-0.0615, -0.0080] | 0.398 | $2.13 | 0.0152 |
| F2 | H1.00 | -0.8755 | -0.6804 | -0.04012 | [-0.0652, -0.0096] | 0.462 | $1.56 | 0.0132 |

## Unconditional vs conditional decomposition (per-ticket, empirical H, q=0.5)

Conditional hedge effect is measured only on tickets where legs 1..K-1 actually won. Unconditional expected dLog is over all tickets (including those killed by an earlier leg), per $1,000 bankroll with 1% stake fraction, using fair leg probabilities and empirical H/fees.

| Fold | Sport | dates | n days | n tickets | n games | survival actual | uncond ROI/ticket | ROI date CI95 | ROI game CI95 | cond hedge dLogW (survived) | uncond E[dLogW] | E[dLogW] date CI95 | E[dLogW] game CI95 |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|
| F1 | ALL | 2024-10-08..2025-04-17 | 156 | 1463 | 818 | 0.0458 | -0.7419 | [-0.8773, -0.5710] | [-0.8740, -0.5870] | +0.00528 | -0.00667 | [-0.0068, -0.0066] | [-0.0068, -0.0066] |
| F1 | NBA | 2024-10-27..2025-04-06 | 32 | 500 | 46 | 0.0160 | -0.6270 | [-0.9372, -0.2448] | [-0.9396, -0.2243] | -0.00525 | -0.00665 | [-0.0068, -0.0065] | [-0.0068, -0.0065] |
| F1 | NHL | 2024-10-08..2025-04-17 | 120 | 492 | 331 | 0.0976 | -0.7828 | [-0.9499, -0.5597] | [-0.9517, -0.5430] | +0.01034 | -0.00679 | [-0.0069, -0.0066] | [-0.0069, -0.0066] |
| F1 | NCAAB | 2024-11-04..2025-04-02 | 103 | 471 | 441 | 0.0234 | -0.8212 | [-0.9766, -0.6136] | [-0.9725, -0.6181] | -0.00914 | -0.00657 | [-0.0067, -0.0064] | [-0.0067, -0.0064] |
| F2 | ALL | 2025-10-07..2026-04-16 | 159 | 1469 | 827 | 0.0456 | -0.6704 | [-0.8230, -0.4895] | [-0.8097, -0.5049] | +0.00597 | -0.00670 | [-0.0068, -0.0066] | [-0.0068, -0.0066] |
| F2 | NBA | 2025-10-26..2026-04-07 | 40 | 500 | 60 | 0.0180 | -0.7740 | [-0.9691, -0.5175] | [-0.9715, -0.5218] | +0.02007 | -0.00664 | [-0.0068, -0.0065] | [-0.0068, -0.0065] |
| F2 | NHL | 2025-10-07..2026-04-16 | 123 | 489 | 320 | 0.0982 | -0.3936 | [-0.7457, +0.0103] | [-0.7486, +0.0297] | +0.00559 | -0.00682 | [-0.0070, -0.0066] | [-0.0070, -0.0067] |
| F2 | NCAAB | 2025-11-03..2026-04-01 | 98 | 480 | 447 | 0.0208 | -0.8445 | [-0.9758, -0.6670] | [-0.9756, -0.6618] | -0.00490 | -0.00664 | [-0.0068, -0.0065] | [-0.0068, -0.0065] |

All cells have n_days >= 14 (no TOO SHORT flags). Conditional hedge dLogW can be positive while unconditional expected dLogW is negative: the entry haircut and fees dominate, and most tickets die before leg K.

## Break-even frontier

Solved numerically with expected log-growth at 1% stake fraction, empirical q_fill=0.5, sport ask-gaps. `e` is additive per-leg probability edge (`p_true = clip(p_fair + e)`).

| Per-leg edge e | minimum H for positive unconditional dLogW | status |
|---:|---:|---|
| 0.00 | 12.7522 | interior |
| 0.01 | 6.8034 | interior |
| 0.02 | 4.2654 | interior |
| 0.05 | 1.5045 | interior |
| 0.10 | 0.4331 | interior |

Minimum per-leg edge `e*` at fixed H:

| H | e* | status |
|---:|---:|---|
| 0.65 | 0.0820 | interior |
| 0.75 | 0.0760 | interior |
| 0.85 | 0.0710 | interior |
| 0.95 | 0.0666 | interior |
| 1.00 | 0.0647 | interior |

Empirical H vs break-even at e=0, by target multiple:

| Target M | observed median H | n fills | H_min at e=0 | observed below break-even |
|---:|---:|---:|---:|---|
| 20 | 0.7439 | 1 | 1.4642 | True |
| 50 | 0.7060 | 13 | 3.8968 | True |
| 100 | 0.6345 | 10 | n/a | True |
| 250 | 0.6152 | 14 | n/a | True |
| 500 | 0.5031 | 18 | n/a | True |

Empirical-mix scenario: e* = 0.0796 (interior); mean unconditional expected dLogW at e=0 = -0.006694.

**Blunt statement:** observed Kalshi RFQ haircuts sit below the break-even frontier. Even at H=1.00 the required per-leg probability edge is positive, and at observed H the required edge is larger still. The empirical entry haircut alone removes 22-50% of payout multiple before any fees or sport ask-gap.

Reserve opportunity drag (hedged with reserve r=0.00 vs r=0.25, B=$1,000, q_fill=0.5, empirical H):

| Fold | Universe | dLogW/day r=0 | dLogW/day r=0.25 | drag (r0 - r025) | r0 staked | r025 staked |
|---|---|---:|---:|---:|---:|---:|
| F1 | ALL | -0.04086 | -0.03859 | -0.00227 | 2335.30 | 2110.57 |
| F1 | NBA | -0.14639 | -0.14105 | -0.00534 | 1699.76 | 1685.04 |
| F1 | NHL | -0.05262 | -0.05013 | -0.00249 | 2654.19 | 2371.56 |
| F1 | NCAAB | -0.06162 | -0.06169 | +0.00007 | 1237.25 | 1228.26 |
| F2 | ALL | -0.04008 | -0.03861 | -0.00147 | 1241.29 | 1255.84 |
| F2 | NBA | -0.16635 | -0.15203 | -0.01432 | 1295.71 | 1264.71 |
| F2 | NHL | -0.01677 | -0.01838 | +0.00161 | 3522.90 | 2893.71 |
| F2 | NCAAB | -0.06651 | -0.06252 | -0.00399 | 1085.52 | 1080.82 |

Reserve drag is zero at $1,000 when the per-ticket desired stake binds first; it is smaller/negative where the reserve cap binds hedges at low tiers.

## Multiplicity and statistical gate

- Tested comparison cells across the entire grid (2 folds x 4 universes x 6 H scenarios x 3 q_fill x 3 tiers x 4 comparisons): 1728.
- Cells with BH q <= 0.05: 614. Cells with Holm q <= 0.05: 370.
- Cells where HEDGED_vs_CASH has dLogW > 0 with 95% CI > 0 and BH q <= 0.05: 0.
- BH-significant cells (614) are all NEGATIVE dLogW vs CASH (HEDGED_vs_CASH 341 and UNHEDGED_vs_CASH 273); no significant cell is positive.
- All primary cells report explicit date_min/date_max/n_days/n; every cell has n_days >= 14.
- Date- and game-clustered 95% CIs (B=1,000) are in the decomposition table and JSON `cluster_cells`.

## Conclusion and limits

- **Verdict: NO EDGE.** The unconditional lifecycle cannot overcome negative entry EV from the empirical RFQ haircut plus exact taker fees.
- The conditional K-1 hedge is a variance-reduction mechanism on an already-alive ticket; it is not a standalone edge and does not rescue entries with H<1.
- Limits: historical leg panels use consensus/book fair prices; combo RFQ haircuts come from 165 fill records with small per-target samples (especially M=20, n=1); conformal singles for NCAAB F1 are absent due to no 2023-24 training panel; bootstrap resamples held-out test dates as a horizon stress path, not new seasons.
- No environment secrets, credentials, or production databases were read or written; no bets or trading APIs were called; no git actions were taken.
