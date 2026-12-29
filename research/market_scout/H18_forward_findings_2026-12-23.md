# H18 Forward Scoring: Floor-Test Grid Tickets vs Ask-Product & Calibrated Model Joint (Dec 4–17, 2026 PT)

- **Scored:** Wednesday, Dec 23, 2026 ~06:00 AM PT (due on or after Dec 18, 2026 PT per `prereg_2026-12-03_H18_grid_maker_markup_forward.md`, Addendum 1).
- **Script:** `research/market_scout/H18_forward_score.py`
- **Output JSON:** `research/market_scout/H18_forward_results_2026-12-23.json`
- **Inputs (read-only):** `data/real_kalshi_combos.jsonl` + public Kalshi `GET /trade-api/v2/markets/{ticker}`. Paper only; no orders.

## Sample & Exclusions
- **Confirmatory OOS window (Addendum 1):** `slate_date` **2026-12-04 through 2026-12-17** (14 slates).
  - Placed tickets with `model_floor != null`, `placed == true`, `contracts > 0`, deduped by `order_id`: **n = 35** across **4 active slates** (Dec 4: 7, Dec 8: 10, Dec 16: 17, Dec 17: 1).
  - Excluded in confirmatory window: 0 paper, 0 unfilled, 0 duplicate `order_id`, 0 missing ticker.
  - Note on composition: only **17** tickets (Dec 4 + Dec 8) were actual floor-test grid tickets with explicit 70%/75%/50% floors and logged `cal_joint`. The 17 Dec 16 tickets logged `model_floor_source = realized_min` (or unmodeled ask floor) with no `cal_joint` (and 2 top-up receipts lacked `posted_mult`/`ask_joint`), and the 1 Dec 17 ticket (`D17_LIVE40_500`) was a live in-game ticket with `model_hit_prob = 0.03582` vs `ask_joint = 0.00034`.
  - All 35 confirmatory tickets are **finalized** on Kalshi (0 unsettled, 0 scalar voids, 0 API errors).
- **In-sample descriptive (excluded from confirmatory per Addendum 1):** `slate_date = 2026-12-03` — 33 rows with `model_floor`, 3 unfilled excluded, **n = 30 placed**.
- **Post-window descriptive extension (post-hoc, excluded from confirmatory):** `slate_date` **2026-12-18 through 2026-12-22** — **n = 37 placed** (Dec 18: 6, Dec 21: 27, Dec 22: 4), all finalized.

## Primary Results — Confirmatory Window (Dec 4–17, n = 35)

| Metric | Value | Notes |
|---|---:|---|
| **H18a: Pooled net P&L / ROI (after fees)** | **−$71.26 / −100.0%** | $71.26 staked, $0.00 won, **0 / 35 hits** |
| **95% CI (slate-clustered, 2,000 reps, seed 20261218)** | **[−100.0%, −100.0%]** | 4 slates; iid 95% CI also [−100.0%, −100.0%] |
| **H18b vs `Σask_joint` (n = 33)** | **0 hits vs 0.5342 expected** | Exact Poisson-binomial `p(X >= 0) = 1.000`, `P(X = 0) = 57.3%` |
| **H18b vs `Σcal_joint` (n = 18)** | **0 hits vs 0.0675 expected** | Exact Poisson-binomial `p(X >= 0) = 1.000`, `P(X = 0) = 93.4%` |
| **Expected hits at `price_paid` (n = 35)** | **0 hits vs 0.6421 expected** | `P(X = 0) = 51.0%` |
| **Median maker markup (`price_paid / ask_joint`)** | **1.398×** | Median `fill/fair = 0.716` (n = 33) |
| **Median `cal_joint / ask_joint` (n = 18)** | **0.218×** | Logged `cal_joint` is **~4.6× below** `ask_joint`, not above |
| **Tickets where `cal_joint > price_paid`** | **1 / 18** | 0 / 17 on pregame grid tickets (Dec 4 & Dec 8); only live `D17_LIVE40_500` |
| **Preregistered confidence bar** | **LOW** | Requires n >= 200 & CI lower > 0 (high) or n >= 150 & `p_ge < 0.05` (medium) |

**Mandatory power statement (per prereg):** Zero hits is the most likely single outcome under every benchmark (`P(0 hits) = 57.3%` at ask, `93.4%` at calibrated model, `51.0%` at price paid) and is **not** statistical evidence against the floors at `n = 35`.

## Structural Finding (Logged Pre-Placement Numbers)
Even though hit-count power is low, the logged pre-placement numbers answer the structural question directly:
1. **The maker markup is large:** median **1.398×** in Dec 4–17 (and **2.130×** in the Dec 18–22 post-window extension, n = 37; **1.933×** on Dec 3 in-sample, n = 30).
2. **Our logged calibrated model does not even claim enough edge to clear the ask product, let alone the maker markup:** on all **17** pregame floor-test grid tickets (Dec 4 & Dec 8), `cal_joint < ask_joint` (median `cal_joint / ask_joint = 0.218×`), so **0 / 17** pregame grid tickets had `cal_joint > price_paid`. Every single pregame grid ticket was negative-EV by our own calibrated model at the moment it was placed.

## Descriptive Breakdowns (No Claims Drawn From Slices)

### By Slate (Confirmatory Dec 4–17)
| Slate | n | Stake $ | Won $ | Hits | `Σask_joint` | `Σcal_joint` | `Σprice_paid` | Med markup | Med fill/fair |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-04 | 7 | 7.26 | 0.00 | 0 | 0.0423 | 0.0125 | 0.0612 | 1.460× | 0.685 |
| 2026-12-08 | 10 | 11.45 | 0.00 | 0 | 0.0709 | 0.0192 | 0.0743 | 1.089× | 0.921 |
| 2026-12-16 | 17 | 51.60 | 0.00 | 0 | 0.4208 | — (n=0) | 0.5048 | 1.429× | 0.700 |
| 2026-12-17 | 1 | 0.96 | 0.00 | 0 | 0.0003 | 0.0358 | 0.0018 | 5.354× | 0.187 |

### By `model_floor` (Confirmatory Dec 4–17)
| Floor | n | Stake $ | Hits | `Σask_joint` | `Σcal_joint` (n) | Med markup |
|---|---:|---:|---:|---:|---:|---:|
| 70% | 6 | 7.28 | 0 | 0.0421 | 0.0167 (6) | 1.300× |
| 75% | 10 | 10.39 | 0 | 0.0677 | 0.0130 (10) | 1.280× |
| 80% | 4 | 8.30 | 0 | 0.0056 | 0.0358 (1) | 1.764× |
| 85% | 0 | 0.00 | 0 | 0.0000 | 0.0000 (0) | — |
| `realized_min` (Dec 16) | 11 | 34.48 | 0 | 0.4144 | — (0) | 1.398× |
| other (0.50 / 0.83–0.89) | 4 | 10.80 | 0 | 0.0046 | 0.0019 (1) | 1.384× |

### By `target_multiple` (Confirmatory Dec 4–17)
| Target | n | Stake $ | Hits | `Σask_joint` | Med markup |
|---|---:|---:|---:|---:|---:|
| 50x | 5 | 6.29 | 0 | 0.0714 | 1.078× |
| 100x | 3 | 3.14 | 0 | 0.0241 | 0.975× |
| 250x | 5 | 6.61 | 0 | 0.0128 | 1.460× |
| 500x | 8 | 13.86 | 0 | 0.0860 | 1.467× |
| 750x | 1 | 1.02 | 0 | 0.0015 | 1.264× |
| 1000x | 4 | 13.22 | 0 | 0.0114 | 1.709× |
| other / none (8x–1500x, top-ups) | 9 | 27.12 | 0 | 0.3270 | 1.398× |

### Labeled Reference Lines (Excluded From Confirmatory)
- **In-sample Dec 3 (excluded per Addendum 1):** n = 30, $31.46 staked, 0/30 hits, `Σask_joint = 0.9307`, `Σcal_joint = 0.8352`, `Σprice_paid = 1.1517`, median markup **1.933×** (replicates Blindspots' Dec 3 check: 0.835 cal / 0.931 ask).
- **Post-window descriptive extension (Dec 18–22, post-hoc):** n = 37, $49.72 staked, 0/37 hits, `Σask_joint = 0.1897`, `Σcal_joint = 0.1594` (n = 37), `Σprice_paid = 0.3062`, median markup **2.130×** (median `fill/fair = 0.470`).

## Blunt Verdict & Handoffs
1. **H18 verdict: INCONCLUSIVE ON HIT COUNT (confidence: low, n = 35 vs 150/200 bar; 0/35 hits, −$71.26, P(0 hits) = 57.3% at ask), STRUCTURALLY NEGATIVE-EV BY LOGGED MODEL.**
2. **For Edge Scout (E2 leaderboard):** Record H18 as scored (low confidence on hit count; 0/35 confirmatory, 0/37 post-window Dec 18–22; median maker markup 1.40× Dec 4–17 and 2.13× Dec 18–22). No evidence that model floors overcome RFQ maker markup.
3. **For Bet Placer & Model Researcher:** On pregame grid tickets (Dec 4 & Dec 8, n = 17), `cal_joint` was below `ask_joint` on **17/17** tickets (median 0.22×) and below `price_paid` on **17/17** tickets. Adding a hard pre-placement gate requiring `cal_joint > price_paid` (or testing why `cal_joint` sits far below `ask_joint` on multi-leg combos) is essential before scaling any longshot parlay. Also note: 17 Dec 16 receipts logged `model_floor` without `cal_joint`, and 2 top-ups lacked `posted_mult`.
