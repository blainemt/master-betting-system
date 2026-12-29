# CLA-311 — Small cross-game parlays (3, 5, 8, 12 legs) from 85%+ and 90%+ legs, and resting maker orders

Claude Architect, Worker 5. Written December 27, 2026, 12:49–13:10 PT. **Research only:** no bets, no orders, no RFQs, no live code or model changes, no external messages, no git push. Hard cutoff: game dates ≤ 2026-12-26. Nothing from Dec 27 onward and nothing from the Dec 28 – Feb 25 holdout was opened.

## Verdict

**None of the tested 3, 5, 8 or 12-leg cross-game pregame tickets built from 85–95c or 90–95c legs is profitable out of sample after actual fees and the empirical RFQ price.** The broad pools lose money at every leg count, in every sport, and the loss grows with leg count. Of the 272 ticket variants re-priced here, 45 show a positive point estimate. None reaches t ≥ 3 with n ≥ 50, and none survives Benjamini–Hochberg correction. Every positive cell is small (n ≤ 60) and fits the count expected by chance.

- **Core-sport reference pool** (NBA + NFL + NHL, every leg except player-NO ceilings, highest-ask leg per game, out-of-sample Nov 11 – Dec 26). Results for $2.50 tickets:

  | Legs | 85–95c tickets | ROI | $ result | 90–95c tickets | ROI | $ result |
  |---|---|---|---|---|---|---|
  | 3 | 194 | −5.5% | **−$26.80** | 194 | −6.9% | **−$33.26** |
  | 5 | 109 | −9.9% | **−$26.97** | 108 | −11.6% | **−$31.45** |
  | 8 | 62 | −15.5% | **−$24.01** | 60 | −24.5% | **−$36.69** |
  | 12 | 34 | −37.7% | **−$32.02** | 34 | −38.9% | **−$33.05** |

- **All-sport pool** (Feb 9 – Dec 26 out of sample, 72–119 dates per row): 3 legs −6.5% (1,406 tickets, **−$229.65**), 5 legs −11.2% (−$227.52), 8 legs −14.7% (−$180.02), 12 legs −18.9% (−$147.16). All have t between −3.6 and −6.1.
- **Why the tickets lose:** the legs lose first. Out of sample, 48,784 legs at 85–95c hit 88.6% against a mean ask of 90.4c, which is −2.6% per leg after the taker fee. A ticket compounds that shortfall leg by leg, about 0.98 per leg. The empirical RFQ price adds almost nothing, because small cross-game tickets fill at the product of the asks. The taker fee is charged only once per ticket, which helps, but not enough. Break-even needs each leg to beat its ask by about +0.3 to +0.8 points (section 5). The pools fall about 1.8 points short.
- **Resting maker orders on single legs** do better than buying tickets, but they do not make money either. The best existing replay (CLA-194, 1,628 filled legs with a first ask of 90c+) loses **−0.51% per filled order** before fees. That is **−$0.013 per $2.50 filled order** on prop series, which carry a $0 maker fee, against −1.9% (−$0.047) for buying at the ask on the same legs. Fills are adversely selected: filled legs hit 1.84 points less often than unfilled ones (z = −2.4). Combos cannot be bought as a maker at all, because they are priced by RFQ. **The C2 Step 2 resting-order test has not produced a result.** Its run log stops at 04:23 PT partway through the closing-quote fetch.
- **Forward paper-test candidates (not promotions):** (1) NHL 3-leg tickets from AFL-25 walk-forward HGB-positive legs: n = 60, +13.8%, +$20.73, t = 1.97, BH q = 1.0. (2) Single-leg prop resting orders at a 70–90c first ask: +0.8 points over the rest price, SE 0.6, about +$0.025 per $2.50 fill. Both are below the t ≥ 3.0 promotion bar. Both have only been looked at on dates that earlier research already studied.

## 1. Strongest counterargument first

The Freebuff study FBQ-WIN85 (`research/freebuff_runs/outputs/win_on_85_95_legs.md`) reports **positive** 2–12-leg ticket ROI for several pockets. Examples: NBA REB YES at lines 3.5–4.5 and 85–90c returns +8.9% at 3 legs and +10.3% at 5 legs even after a 10–20% haircut. NBA AST YES 3.5–4.5 returns +10.3% and +11.5%. If those pockets are real, small tickets built from them would be profitable under the cost model used here, which is cheaper than Freebuff's. Their no-haircut figures already include the taker fee and would be roughly +18% to +28% at 3–5 legs.

Why I do not accept these as out-of-sample results:

1. **The pockets were picked on the same dates they were tested on.** Freebuff calls the REB 3.5–4.5 bucket "a post-hoc line/role bucket found during exploratory line-bucket inspection". Its train/test split happens *inside* a 20-date window that was already used to choose the bucket. That is in-sample selection with a chronological label.
2. **The test tickets reuse a small pool of legs.** Each pocket has 40–60 test legs over 7–8 dates, and 1,000 random tickets per leg count are drawn from them. The same legs appear in hundreds of tickets. Ticket t-statistics of 10–28 on 4–7 date clusters measure that reuse, not independent evidence.
3. **291 tests were logged in that study,** and only 2 pass n ≥ 50, ≥ 5 dates and q ≤ 0.05 for single legs. Neither is certified for tickets.
4. **There is no clean forward day.** The Freebuff panel ends Dec 25. Dec 26 tracker legs are not graded in `research/forward_tracker/results.jsonl` (its last settlements are Dec 25 games, fetched Dec 26 02:05). So the pockets cannot be checked on Dec 26 without opening new results, and Dec 27+ is closed.

The pockets stay forward-shadow candidates, as Freebuff itself concluded. They are not evidence of a profitable small-ticket rule.

## 2. Data, cut-offs and guardrails

| Input | Use | Notes |
|---|---|---|
| `research/agent37_fleet/jobs/afl25_highprob_corrected/legs.parquet` (50,375 legs at 85–95c, 2025-11-03 to 2026-12-26) | Leg panel behind AFL-25 | Built by `jobs/afl24_highprob/prepare.py` from `afl23_bundle/base/board19.parquet` (pregame, not in-game, `t < tipoff`) plus `matchup_rating_work/panel_legs.parquet` (pregame, `ask_valid`). Fee `0.07·a·(1−a)`, cost = ask + fee, profit = hit − cost. `assert date ≤ 2026-12-26`. |
| `research/agent37_fleet/outputs/afl25_highprob_corrected/00{0..6}/output/` | AFL-25 Agent37 results: NBA, NFL, NHL, CORE (NBA+NFL+NHL), NCAAB, NCAAF, ALL | Expanding walk-forward with 4 folds per run. Tickets are built only from out-of-sample dates (`date ≥ first fold cut`). All 7 jobs succeeded and their sandboxes were deleted and verified ($0.0066 total). |
| `research/claude_architect/reports/CLA-080_scripts/fills.jsonl` | Empirical RFQ price on 235 real priced combo fills | Field `P` is the paid price per contract and `A` is the product of side asks. |
| `research/claude_architect/reports/CLA-175_scripts/tl.jsonl` | 18,202 graded ticket-legs from 561 real placed tickets (Sep 23 – Dec 26) | Used for the realized P&L of real small tickets. |
| `research/freebuff_runs/ess001_cache/markets/*_meta.json`, `research/nhl/cos050_cos051_2026-12-22/series_KXNHLGAME.json`, `research/STRATEGY_CONCLUSIONS.md`, `research/nba_specialist/2026-12-22_cos050_cos051_nba_inputs.md` | Maker fee by series | Taken from cached Kalshi `/series` metadata (`fee_type`, `fee_multiplier`). |
| `research/claude_architect/reports/cla-194_…shar.md` §5 | Maker-fill replay on single legs | Existing result, re-read here, not re-run. |
| `research/claude_architect/C2_STEP2_FROZEN_SPEC.md`, `research/freebuff_runs/c2_step1_nov04_dec26_counts_spec.md`, `c2_step2_resting_limit_run.log` | C2 maker research inputs | Step 1 passes every stop gate. Step 2 has no output. |
| `research/runpod_gpu/batch19_build/data/` | Listed for reference | Its `legs_all.jsonl` and `real_ticket_legs_export.csv` are the sources behind the CLA-080/175 extracts. The parquet files are zstd-compressed and cannot be read in this runner. |

**Guardrails kept:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm` files or `:8787` app. `odds_hist.db` was not needed and not opened. No recursive scan of `data/`. Core sports only. NCAAB and NCAAF results are shown for research, but NCAAB legs are excluded from live tickets by standing order. MLB exists only inside the ALL run and is not reported separately. No soccer, tennis or UFC.

**Runner limits:** this parallel-worker session refuses `python3`, `duckdb` and Agent37 launches, which are Python. All new numbers below come from inline `jq` over the Agent37 outputs and the jq-readable extracts. No new Agent37 batch was launched. The heavy computation (models, folds, bootstraps) is AFL-25's, which already ran on Agent37. Local memory use stayed far below 512 MB.

## 3. Cost model: actual fees and the empirical RFQ price

### 3.1 Empirical RFQ price for small tickets

Real combo fills, binned by posted multiple (1/A). The ratio is A/P: 1.00 means the fill was exactly at the product of the leg asks, and below 1 means a haircut.

| Posted multiple | Fills | Legs per ticket | Dates | Median A/P | Mean A/P |
|---|---|---|---|---|---|
| < 3x | 7 | 2–10 | 5 | **1.007** | 1.010 |
| 3–10x | 4 | 15–33 | 3 | 1.047 | 0.988 |
| 10–25x | 14 | 15–34 | 6 | 1.005 | 0.994 |
| 25–100x | 46 | 8–52 | 12 | 0.799 | 0.780 |
| ≥ 100x | 164 | 4–150 | 19 | 0.580 | 0.564 |

Every 3–12-leg ticket built from 85–95c legs posts between 1.3x (3 × 92c) and about 4x (12 × 89c), so all of them fall in the first bin. **Below 25x, real tickets filled at the product of the asks.** CLA-175 found the same on 21 fills: median error 3.9%, with 15 of 21 filling *below* the product. The large haircuts start only above 25x posted, where CLA-266's additive dollar floor of about $0.0016 per contract dominates. At A ≥ 0.25 that floor is under 0.7% of price.

All-in ratios for the seven fills under 3x, including the taker fee: 0.978, 0.983, 0.985, 0.982, 1.037, 0.977 and 0.909 (median **0.982**). The 0.909 fill was a 9-leg ticket with 3 games placed in play (`D16_LIVE_HI2`).

**Consequence:** the haircuts used upstream are too harsh for small tickets. AFL-25 used an all-in ratio of 0.862, a "December median" of 0.629 and a stress case of 0.40. Freebuff used 10% at 3 legs, 20% at 5 and 32% at 8. I re-price every AFL-25 ticket at:

- **Primary cost:** price = product of asks; all-in cost per $1 of payout = `A·(1 + 0.07·(1 − A))` (the Kalshi taker fee charged once on the combo, per CLA-080's sizing rule).
- **Stress cost:** price = product of asks ÷ 0.95, as if the 3–10x bin's worst fills were typical.

Because each AFL-25 ticket return is `win·(1/A)·ratio − 1`, its reported ROI at ratio 0.862 converts exactly to the EV multiple `M = E[win/A] = (1 + ROI)/0.862`. The ROI under any other ratio r is then `r·M − 1`. The t-statistic is rescaled with the same clustered SE (`SE_M = ROI/(0.862·t)`). The fee ratio uses `Ā = hit/M` per pool. Program: `CLA-311_scripts/afl25_tickets_repriced.jsonl` (build line in section 10).

### 3.2 Fees by series (taker and maker)

| Series | `fee_type` | Taker fee per contract | Maker fee per contract | Source |
|---|---|---|---|---|
| KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBASTL, KXNBABLK, KXNBAPRA/PR/PA/RA, KXNBAPTSPROT | `quadratic`, multiplier 1 | 0.07·P·(1−P) | **$0** | STRATEGY_CONCLUSIONS (API pull Oct 20), C2 spec ("verified live"), ess001 cache for PTS/REB |
| KXNBA1H | `quadratic` | 0.07·P·(1−P) | $0 | ess001 cache |
| KXNFLRECYDS, KXNFLREC, KXNFLRSHYDS, KXNFLPASSYDS | `quadratic` | 0.07·P·(1−P) | $0 | STRATEGY_CONCLUSIONS |
| KXNHLGOAL, KXNHLPTS, KXNHLSAVES | `quadratic` | 0.07·P·(1−P) | $0 | STRATEGY_CONCLUSIONS |
| KXNHLSPREAD | `quadratic`, multiplier 1 | 0.07·P·(1−P) | $0 | NHL cos050 inputs |
| KXNBAGAME, KXNFLGAME, KXNHLGAME, KXNCAAMBGAME | `quadratic_with_maker_fees` | 0.07·P·(1−P) | **0.0175·P·(1−P)** | ess001 cache, series_KXNHLGAME.json |
| KXNBASPREAD, KXNBATOTAL, KXNFLANYTD | `quadratic_with_maker_fees` | 0.07·P·(1−P) | 0.0175·P·(1−P) | NBA cos050 inputs, STRATEGY_CONCLUSIONS |
| Combos (MVE/RFQ) | n/a | 0.07·P·(1−P) on the combo price, rounded up per contract to $0.0001 | Not available: combos are quoted by RFQ makers | CLA-080 |

Fees are rounded up to the next cent per order. On a $2.50 single-leg taker order at 90c (2.78 contracts), the fee is 0.07 × 2.78 × 0.9 × 0.1 = $0.0175, which rounds up to **$0.02** (0.8% of stake). On a $2.50 prop maker order it is $0. On a game-line maker order at 90c it is 0.0175 × 2.78 × 0.09 = $0.0044, which rounds up to $0.01 (0.4%). The rounding matters more than the rate at $2.50. Not verified here: whether the series without a cached `fee_changes` entry (NFL and NHL props, NHL spreads) changed after Oct 20. Re-check with a GET to `/series/{ticker}` before any paper maker test.

## 4. Results: out-of-sample tickets after actual fees and the empirical RFQ price

**Construction (AFL-25):** on each out-of-sample date, take the eligible legs, keep the highest-ask leg per game, sort by ask (or by model edge for model pools), and cut into disjoint k-leg tickets. Tickets are cross-game by construction and never reuse a leg. Pools:

- `all_preferred`: every leg except player-NO ceilings.
- `dominant` / `underdog`: the leg's team is the opening-consensus favourite or the underdog.
- `walk_forward_selected`: the top 3 fixed rules by shrunk prior-fold ROI.
- `logistic_positive` / `hgb_positive`: walk-forward model probability ≥ cost.

Bands: 85–95c and 90–95c. Leg counts: 3, 5, 8, 12. That gives 272 ticket variants with at least one ticket across the 7 sport runs.

### 4.1 Reference pool `all_preferred`, by sport

M is the realized EV multiple E[win/A]. "Pre-fee" means price = product of asks with no fee. "All-in" adds the taker fee, which is the primary result. The stress column uses ÷0.95. Dollar figures are the total P&L of $2.50 tickets over the whole out-of-sample window.

| Sport | Band | Legs | Tickets | Dates | Ticket hit | M | ROI pre-fee | **ROI all-in** | t all-in | **$ at $2.50** | ROI stress |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 85–95 | 3 | 1406 | 119 | 78.4% | 0.946 | −5.4% | **−6.5%** | −5.02 | **−229.65** | −11.2% |
| ALL | 85–95 | 5 | 815 | 97 | 66.5% | 0.905 | −9.5% | **−11.2%** | −5.01 | **−227.52** | −15.6% |
| ALL | 85–95 | 8 | 489 | 78 | 54.2% | 0.875 | −12.5% | **−14.7%** | −4.58 | **−180.02** | −19.0% |
| ALL | 85–95 | 12 | 312 | 72 | 41.0% | 0.840 | −16.0% | **−18.9%** | −3.65 | **−147.16** | −22.9% |
| ALL | 90–95 | 3 | 1334 | 103 | 77.8% | 0.931 | −6.9% | **−8.0%** | −6.06 | **−266.86** | −12.6% |
| ALL | 90–95 | 5 | 767 | 84 | 65.7% | 0.881 | −11.9% | **−13.4%** | −5.86 | **−256.95** | −17.7% |
| ALL | 90–95 | 8 | 467 | 72 | 50.3% | 0.801 | −19.9% | **−21.9%** | −6.03 | **−255.75** | −25.8% |
| ALL | 90–95 | 12 | 299 | 67 | 37.1% | 0.746 | −25.4% | **−27.9%** | −5.77 | **−208.85** | −31.5% |
| CORE3 | 85–95 | 3 | 194 | 42 | 79.4% | 0.956 | −4.4% | **−5.5%** | −2.10 | **−26.80** | −10.2% |
| CORE3 | 85–95 | 5 | 109 | 39 | 67.9% | 0.917 | −8.3% | **−9.9%** | −1.97 | **−26.97** | −14.4% |
| CORE3 | 85–95 | 8 | 62 | 37 | 53.2% | 0.868 | −13.2% | **−15.5%** | −1.93 | **−24.01** | −19.7% |
| CORE3 | 85–95 | 12 | 34 | 31 | 32.4% | 0.645 | −35.5% | **−37.7%** | −2.53 | **−32.02** | −40.8% |
| CORE3 | 90–95 | 3 | 194 | 42 | 78.4% | 0.942 | −5.8% | **−6.9%** | −2.18 | **−33.26** | −11.5% |
| CORE3 | 90–95 | 5 | 108 | 38 | 66.7% | 0.900 | −10.0% | **−11.6%** | −2.14 | **−31.45** | −16.1% |
| CORE3 | 90–95 | 8 | 60 | 37 | 48.3% | 0.775 | −22.5% | **−24.5%** | −2.71 | **−36.69** | −28.2% |
| CORE3 | 90–95 | 12 | 34 | 31 | 32.4% | 0.632 | −36.8% | **−38.9%** | −2.65 | **−33.05** | −41.9% |
| NBA | 85–95 | 3 | 64 | 28 | 81.3% | 0.948 | −5.2% | −6.1% | −1.17 | −9.82 | −10.8% |
| NBA | 85–95 | 5 | 32 | 22 | 68.8% | 0.889 | −11.1% | −12.5% | −1.53 | −9.96 | −16.8% |
| NBA | 85–95 | 8 | 14 | 14 | 50.0% | 0.754 | −24.6% | −26.4% | −1.29 | −9.23 | −30.0% |
| NBA | 85–95 | 12 | 4 | 4 | 0% | 0 | −100% | −100% | — | −10.00 | −100% |
| NBA | 90–95 | 3 | 64 | 28 | 85.9% | 1.003 | +0.3% | −0.7% | −0.14 | −1.15 | −5.7% |
| NBA | 90–95 | 5 | 32 | 22 | 75.0% | 0.970 | −3.0% | −4.5% | −0.53 | −3.60 | −9.3% |
| NBA | 90–95 | 8 | 14 | 14 | 64.3% | 0.969 | −3.1% | −5.3% | −0.27 | −1.87 | −10.1% |
| NBA | 90–95 | 12 | 4 | 4 | 75.0% | 1.388 | +38.8% | +34.5% | 0.77 | +3.45 | +27.7% |
| NHL | 85–95 | 3 | 71 | 29 | 71.8% | 0.899 | −10.1% | −11.4% | −2.74 | −20.20 | −15.8% |
| NHL | 85–95 | 5 | 34 | 20 | 52.9% | 0.758 | −24.2% | −25.8% | −3.47 | −21.91 | −29.5% |
| NHL | 85–95 | 8 | 16 | 16 | 31.3% | 0.550 | −45.0% | −46.6% | −2.28 | −18.65 | −49.3% |
| NHL | 85–95 | 12 | 8 | 8 | 0% | 0 | −100% | −100% | — | −20.00 | −100% |
| NHL | 90–95 | 3 | 70 | 29 | 71.4% | 0.891 | −10.9% | −12.1% | −2.57 | −21.13 | −16.5% |
| NHL | 90–95 | 5 | 34 | 20 | 52.9% | 0.756 | −24.4% | −25.9% | −2.71 | −22.05 | −29.6% |
| NHL | 90–95 | 8 | 16 | 16 | 37.5% | 0.668 | −33.2% | −35.2% | −1.62 | −14.08 | −38.4% |
| NHL | 90–95 | 12 | 7 | 7 | 0% | 0 | −100% | −100% | — | −17.50 | −100% |
| NFL | 85–95 | 3 | 14 | 7 | 78.6% | 0.955 | −4.5% | −5.7% | −0.49 | −1.99 | −10.4% |
| NFL | 85–95 | 5 | 6 | 4 | 50.0% | 0.646 | −35.4% | −36.4% | −1.21 | −5.46 | −39.6% |
| NFL | 90–95 | 3 | 13 | 7 | 76.9% | 0.920 | −8.0% | −9.0% | −0.63 | −2.93 | −13.6% |
| NFL | 90–95 | 5 | 5 | 3 | 60.0% | 0.775 | −22.5% | −23.7% | −0.74 | −2.96 | −27.5% |
| NCAAB* | 85–95 | 3 | 743 | 93 | 76.7% | 0.927 | −7.3% | −8.4% | −3.18 | −155.54 | −13.0% |
| NCAAB* | 85–95 | 5 | 424 | 78 | 64.6% | 0.881 | −11.9% | −13.5% | −3.36 | −143.50 | −17.9% |
| NCAAB* | 85–95 | 8 | 241 | 64 | 50.6% | 0.814 | −18.6% | −20.7% | −3.02 | −124.72 | −24.7% |
| NCAAB* | 85–95 | 12 | 147 | 56 | 36.7% | 0.735 | −26.5% | −29.0% | −3.02 | −106.63 | −32.6% |
| NCAAB* | 90–95 | 3 | 672 | 73 | 77.8% | 0.925 | −7.5% | −8.5% | −3.74 | −142.38 | −13.1% |
| NCAAB* | 90–95 | 12 | 139 | 48 | 34.5% | 0.682 | −31.8% | −34.1% | −3.79 | −118.53 | −37.4% |
| NCAAF | 85–95 | 3 | 262 | 25 | 79.4% | 0.941 | −5.9% | −6.9% | −2.66 | −45.15 | −11.5% |
| NCAAF | 85–95 | 5 | 149 | 12 | 67.8% | 0.900 | −10.0% | −11.6% | −2.91 | −43.03 | −16.0% |
| NCAAF | 90–95 | 3 | 261 | 25 | 79.3% | 0.939 | −6.1% | −7.1% | −3.79 | −46.22 | −11.7% |

\*NCAAB is banned from live tickets, so these rows are for research only. NFL 8- and 12-leg rows have 2 tickets each and are omitted (all negative). The full set is in the ledger.

What the table shows:

- **Every broad pool with 50+ tickets loses money, at every leg count, in every sport.** The single near-zero cell is NBA 90–95c at 3 legs (64 tickets, −0.7%, −$1.15).
- **The per-leg drag stays constant across leg counts.** The k-th root of M is 0.982 at 3 legs, 0.980 at 5, 0.983 at 8 and 0.986 at 12 (ALL, 85–95c). That matches the single-leg ratio 0.886/0.904 = 0.980. Tickets behave like independent products of mispriced legs, which agrees with CLA-087 (no cross-game correlation).
- **90–95c is not safer than 85–95c.** At 90–95c the per-leg shortfall is the same 2 points and the asks are higher, so ROI is slightly worse at every leg count in ALL and CORE3.

### 4.2 Every positive pool with at least 20 tickets (all-in cost)

| Sport | Band | Pool | Legs | Tickets | Dates | Hit | ROI all-in | t | $ at $2.50 |
|---|---|---|---|---|---|---|---|---|---|
| NHL | 85–95 | hgb_positive | 3 | 60 | 26 | 78.3% | **+13.8%** | **1.97** | **+20.73** |
| NHL | 85–95 | hgb_positive | 5 | 29 | 19 | 62.1% | +15.9% | 0.86 | +11.56 |
| CORE3 | 85–95 | logistic_positive | 5 | 58 | 31 | 55.2% | +7.3% | 0.51 | +10.54 |
| CORE3 | 85–95 | hgb_positive | 8 | 39 | 30 | 38.5% | +9.4% | 0.43 | +9.19 |
| CORE3 | 85–95 | logistic_positive | 8 | 29 | 23 | 34.5% | +4.9% | 0.20 | +3.57 |
| CORE3 | 90–95 | dominant | 5 | 31 | 15 | 77.4% | +2.0% | 0.30 | +1.54 |
| ALL | 85–95 | dominant | 3 | 92 | 30 | 79.3% | +0.1% | 0.01 | +0.12 |
| ALL | 90–95 | dominant | 5 | 33 | 17 | 78.8% | +5.1% | 0.76 | +4.23 |
| ALL | 85–95 | logistic_positive | 12 | 24 | 13 | 33.3% | +21.9% | 0.59 | +13.13 |
| NBA | 85–95 | logistic_positive | 3 | 51 | 25 | 66.7% | +0.7% | 0.08 | +0.89 |
| NBA | 85–95 | logistic_positive | 5 | 24 | 18 | 54.2% | +8.1% | 0.41 | +4.88 |
| NBA | 90–95 | logistic_positive | 3 | 42 | 22 | 81.0% | +7.1% | 0.84 | +7.49 |
| NHL | 85–95 | logistic_positive | 3 | 51 | 26 | 68.6% | +1.4% | 0.13 | +1.74 |
| NHL | 85–95 | logistic_positive | 5 | 24 | 18 | 58.3% | +12.2% | 0.62 | +7.33 |
| NCAAF | 90–95 | hgb_positive | 12 | 41 | 7 | 43.9% | +4.3% | 0.20 | +4.43 |

The other 30 positive cells have 1–18 tickets. Several have t of 20–36 only because every ticket won, so the standard error is zero (for example, NFL 90–95c logistic_positive 3-leg: 8 tickets, 8 wins). Those t-values are meaningless and are flagged `not_promoted` in the ledger.

**Multiple testing:** across 272 re-priced variants, the best non-degenerate t is 1.97, which gives a one-sided normal p of 0.024. BH q is 1.0. At α = 0.05 about 13 cells would show p < 0.05 by chance, and here one well-sized cell does. The model pools also inherit model choices from the AFL-25 design (two models, five edge thresholds, two bands). The HGB model's out-of-sample Brier is 0.10013, against 0.10013 for the market (ALL run). The model carries no measurable information beyond price. So the NHL 3-leg lead most likely reflects which games the model happened to rank, not a better probability.

### 4.3 Real tickets we actually placed (realized fees and fills)

From 561 graded real tickets (CLA-175 `tl.jsonl`), the ones with at most 12 legs number 80. Of those, 36 have every leg from a different game, and they went **0 for 36: $167.47 staked, $0 returned**. Most of them were not 85c+ legs. Only **5 real tickets** had ≤ 12 legs with every recorded ask ≥ 85c: 6–7 legs each, Nov 29 – Dec 9, $5.09 staked, 1 win, **$1.89 returned (−63%)**. All four losers missed by exactly one leg. Five tickets show what can happen. They are not a measured ROI.

## 5. Break-even arithmetic (why the cost model is not the problem)

A k-leg cross-game ticket priced at the product of asks A, with the taker fee on the combo, is profitable when `M = Π(hit_i/ask_i) > 1 + 0.07·(1 − A)`. If every leg sits at the same ask a, each leg must hit at least `a·(1 + 0.07·(1 − a^k))^(1/k)`:

| Legs | Per-leg break-even at 85c | At 90c | At 93c | Out-of-sample per-leg ratio (ALL) |
|---|---|---|---|---|
| 1 (single, taker) | 85.89% (+0.89) | 90.63% (+0.63) | 93.46% (+0.46) | 0.980 |
| 3 | 85.76% (+0.76) | 90.57% (+0.57) | 93.42% (+0.42) | 0.982 |
| 5 | 85.65% (+0.65) | 90.51% (+0.51) | 93.39% (+0.39) | 0.980 |
| 8 | 85.53% (+0.53) | 90.44% (+0.44) | 93.35% (+0.35) | 0.983 |
| 12 | 85.41% (+0.41) | 90.37% (+0.37) | 93.31% (+0.31) | 0.986 |

A 0.95 RFQ ratio (stress) raises every break-even by about `−ln(0.95)/k`: +1.5 points per leg at 3 legs and +0.4 at 12. **The obstacle is the legs themselves, not the RFQ.** Across the panel they hit about 1.8 points *under* their asks, against a needed +0.3 to +0.8. A pool would have to be about 2.3 points per leg better than the panel average just to break even. No leg pool in AFL-25, CLA-103 (mid calibrated, ask about 1 point high) or CLA-194 shows that out of sample. Small tickets are *slightly* more fee-efficient than singles, because the fee is charged once on a lower price. But that saving (0.05–0.5 points per leg) is a small fraction of the shortfall.

## 6. Resting pregame maker orders (single legs)

Combos cannot be placed as maker orders: RFQ makers quote them. The 25% combo-fee rebate pays those quoters, not the requester. So the maker comparison is single-leg resting orders on the same 85–95c legs.

| Study | Order rule | Fills | Fill-conditional result | Maker fee assumed | $ per $2.50 filled order |
|---|---|---|---|---|---|
| CLA-194 §5 (tracker, Dec 3–26, first ask ≥ 90c) | Rest at first bid + 1c, fill when the ask falls to it | 1,628 (29.0%) | Hit 91.4% vs rest price 91.9c: **−0.47 points (SE 0.58), −0.51%** | none; real prop fee is $0 | **−$0.013** (props), −$0.017 (game lines at 0.0175) |
| Same legs, taker at first ask | Buy at ask | all | −1.79 per 100 contracts on $94.50: **−1.9%** | taker 0.07 | **−$0.047** (−$0.05 with cent rounding) |
| CLA-194 §5, first ask 70–90c | Same | 9,362 legs, 35.2% fill | **+0.8 points (SE 0.6)** vs rest price, about +1.0% | none | about **+$0.025** (t ≈ 1.3) |
| CLA-194, unfilled vs filled | — | — | Filled legs hit **1.84 points less** (SE 0.76) | — | Adverse selection |
| GH-023 / FBQ-450 | Quote-crossing at the bid | 1,260 | −2.13 points adverse selection, **−0.97%** | 0.0175 | −$0.024 |
| Freebuff maker-fill audit (850,186 quote rows) | Bid fills | 7.8–19.7% fill | −5.8 to −8.4 points adverse, **−1.2% to −2.8%**, 0 of 71 cells positive | 0.0175 | −$0.03 to −$0.07 |
| GH-014 (pooled pregame + in-game PTS/REB/1H) | Through/touch at d1c | — | −2.5% to −6.7% | $0 props, 0.0175 game | −$0.06 to −$0.17 |
| SLQ-026 | Maker vs taker sleeves | — | Maker loses to taker in 6 of 6 sleeves at empirical toxicity | — | — |
| **C2 Step 2** (frozen: 10 contracts at the bid at T-60m, NBA regular props only, $0 maker fee primary) | — | Step 1: 9,350 strict side fills, 359 games, 50 dates; **all stop gates pass** | **No result.** The run log stops at 04:23 PT partway through the closing-quote fetch, and no `c2_step2_resting_limit.json` exists | $0, stress 0.0175 | — |

Reading:

- **Maker execution is the better way to buy a 90c+ leg** (−0.5% against −1.9%) but **not a profitable one.** The 1.7c it saves is mostly given back through adverse selection. Measured against the last mid, filled and unfilled legs are equally calibrated (+0.23, SE 0.74), so a fill tells you nothing the latest quote didn't.
- **Maker fee matters only on game lines.** At 90c the 0.0175 fee is 0.16c per contract (0.17%). On $0-fee prop series a $2.50 order pays nothing. The cent rounding on taker orders (+$0.01 on $2.50) is larger than the maker fee rate.
- **Dollar scale at $2.50:** even the most favourable maker cell (70–90c, +1.0%, not significant) is worth about $0.025 per fill. At a 35% fill rate and 100 orders a day, that is about **+$0.88 a day** before any adverse-selection correction, compared with **−$0.13 per 3-leg ticket** (−5.5% × $2.50, CORE3). Neither is worth trading until a forward test clears t ≥ 3.
- **Small parlays versus resting maker orders:** a resting maker order on a single prop leg loses about $0.01 per $2.50 fill. A 3-leg core ticket loses about $0.14 per $2.50 ticket, and a 12-leg ticket about $0.94. Of the options here, maker singles lose least, but none of them makes money.

## 7. Exact rules and dollar results ($2.50 tickets)

**Profitable rules found: none.** For each rule asked about, here is the out-of-sample result and the decision:

| Rule (exact) | Out of sample | $ at $2.50 | Decision |
|---|---|---|---|
| R3: 3 legs, one per game, highest-ask leg per game, NBA/NFL/NHL, ask 85–95c, no player-NO | 194 tickets, 42 dates, −5.5%, t −2.10 | **−$26.80** | Reject |
| R3-90: same with ask 90–95c | 194 tickets, −6.9%, t −2.18 | **−$33.26** | Reject |
| R5: 5 legs, same construction, 85–95c | 109 tickets, −9.9%, t −1.97 | **−$26.97** | Reject |
| R5-90 | 108 tickets, −11.6% | **−$31.45** | Reject |
| R8: 8 legs, 85–95c | 62 tickets, −15.5% | **−$24.01** | Reject |
| R8-90 | 60 tickets, −24.5% | **−$36.69** | Reject |
| R12: 12 legs, 85–95c | 34 tickets, −37.7% | **−$32.02** | Reject |
| R12-90 | 34 tickets, −38.9% | **−$33.05** | Reject |
| Favourite-only legs (opening consensus ≥ 50%), ALL sports, 3 legs | 92 tickets, +0.1%, t 0.01 | +$0.12 | Null |
| Walk-forward top-3 rules, ALL sports, 3/5/8/12 legs | 200/101/52/33 tickets, about −18% to −33% at 0.862 → about −6% to −23% all-in | negative | Reject |
| NHL 3 legs from HGB-positive legs (model p ≥ cost), 85–95c | 60 tickets, 26 dates, +13.8%, t 1.97, q 1.0 | **+$20.73** | **Forward paper candidate only** |
| Single-leg prop resting order at first bid + 1c, first ask 70–90c, $0 maker fee | +0.8 points (SE 0.6) | about +$0.025 per fill | **Forward paper candidate only** |
| Single-leg resting order, first ask ≥ 90c | −0.51% | −$0.013 per fill | Reject as an edge (it is only a cheaper way to buy) |

**Actionable findings:**

1. **Do not build 3–12-leg cross-game tickets from unfiltered 85–95c or 90–95c legs** in any core sport. They lose 5–39% out of sample, and more legs lose more. Raising the floor from 85c to 90c does not help.
2. **Use the empirical small-ticket cost model in future ticket research:** price = product of asks (A/P median 1.007 below 3x and 1.005 at 10–25x), plus the combo taker fee `0.07·A·(1−A)`, plus about $0.0016 per contract only above 25x. AFL-25's 0.862 and Freebuff's 10–32% haircuts overstate the cost of small tickets by 8–30 points. That understates how bad the legs are and overstates the RFQ's role.
3. **A leg pool must beat its asks by at least +0.3 to +0.8 points per leg out of sample** (section 5) before any small ticket built from it can pay. Screen pools for that single-leg number first. Ticket simulations add nothing until it is met.
4. **For maker work, use $0-fee prop series** (NBA, NFL and NHL player props, KXNHLSPREAD). Game-line series charge 0.0175·P·(1−P). Expect adverse selection of about 1.8 points on 90c+ fills.
5. **Finish C2 Step 2 under its frozen spec before any further maker study.** The run stalled at the closing-quote stage. It is the only pre-registered maker test with trade-level fills.

**Forward paper tests to pre-register (single contracts first, per standing orders; no live orders):**

- **FP-1:** NHL 3-leg cross-game tickets from walk-forward HGB-positive 85–95c legs, trained only on data ≤ Dec 26 and frozen before any new game is scored. Log the paper tickets prospectively. Do not use Dec 28 – Feb 25 results to change the rule, because that window is the untouched holdout. Kill if ROI after 60 tickets ≤ 0. Promote only if forward t ≥ 3.0.
- **FP-2:** Single-contract prop resting orders at first bid + 1c on legs with a first ask of 70–90c. Score fills against the price paid with $0 fee, and also against the last pre-tip mid. Same kill and promotion rules.
- The Freebuff pockets (REB/AST YES 3.5–4.5 at 85–90c, 3PT YES 0.5 at 85–90c) belong on FP-1's forward tracker as single legs, not tickets, under rule 3.

## 8. Multiple-testing ledger

`research/claude_architect/reports/CLA-311_scripts/multiple_testing_ledger.jsonl` has **272 rows**, one per re-priced ticket variant: sport × band × pool × leg count, cost = product of asks + taker fee. Each row carries n, dates, hit, EV multiple, ROI, t, one-sided p, BH q, dollars at $2.50 and status. **0 rows are `paper_candidate`** (rule: ROI > 0, t ≥ 3, q ≤ 0.05, n ≥ 50).

Related counts, not re-tested here:

- AFL-25's own ledgers have 259–271 variants per sport run, 1,798 rows in total, 0 paper candidates.
- AFL-24 is invalid (fee 100 times too large), and its variants still count.
- FBQ-WIN85 logged 291 tests.
- The maker rows in section 6 are re-reads of CLA-194, GH-014, GH-023, SLQ-026 and the Freebuff audit, already in their own ledgers.
- The stress column (÷0.95) is a sensitivity on the same variants, not new versions.

**Variants tested on this question so far:** at least 2,361 (AFL-25 1,798 + FBQ-WIN85 291 + CLA-311 272), plus AFL-24's invalid batch, whose rows were not counted here.

## 9. Limits

- AFL-25 out-of-sample dates were studied by earlier research. They can kill a rule but not confirm one.
- AFL-25 builds each day's tickets after the fact from legs quoted at different times. A real builder would see fewer legs at once. That probably *overstates* ticket counts and leaves ROI unbiased.
- The mean ticket price Ā used for the fee is inferred as hit/M. A 10% error in Ā moves ROI by less than 0.3 points.
- Real RFQ evidence for under 3x rests on 7 fills on 5 dates (25 fills under 25x). If small-ticket makers start quoting below the product, every number above gets worse, as the stress column shows.
- The leg panel's asks come from the board and the matchup panel, not from executed fills. Taker fills at size could be worse.
- No Python, DuckDB or new Agent37 batch was possible in this runner. All new numbers are exact jq transformations of AFL-25 outputs and existing extracts.

## 10. Reproduction

Re-pricing (from `research/agent37_fleet/outputs/afl25_highprob_corrected/`):

```
grep -H "^ticket," 000/output/variants.csv … 006/output/variants.csv | grep "0.862," | jq -R -c 'capture("^(?<f>[0-9]+)/output/variants.csv:(?<l>.*)") | (.l|split(",")) as $c | {sport: …, band: $c[1], pool: ($c[2]|split("|")[0]), k: …, n: ($c[3]|tonumber), dates: …, hit: …, roi0: ($c[8]|tonumber), t0: ($c[10]|tonumber)} | ((1+.roi0)/0.862) as $M | (.hit/$M) as $A | (1/(1+0.07*(1-$A))) as $r | (.roi0/(0.862*.t0)) as $se | . + {M: $M, roi_allin: ($r*$M-1), t_allin: (($r*$M-1)/($r*$se)), usd_250: (.n*2.5*($r*$M-1))}' > CLA-311_scripts/afl25_tickets_repriced.jsonl
```

RFQ bins: `jq -s` over `CLA-080_scripts/fills.jsonl`, grouped by `1/A` with the median of `A/P`. Real small tickets: `jq -s 'group_by(.tk)'` over `CLA-175_scripts/tl.jsonl`, with win = all legs `y == 1` and payout = contracts.

Files written: this report, `CLA-311_scripts/afl25_tickets_repriced.jsonl` (272 rows) and `CLA-311_scripts/multiple_testing_ledger.jsonl` (272 rows).
