These dates were used before; results can only KILL or NOMINATE a forward paper test, not authorize live trading.

# FBQ-870: 12- and 16-leg anti-correlation tickets

## Verdict

**KILL / do not nominate.** The holdout point estimates do not show a stable improvement: under the 0.80 RFQ haircut, anti-correlation vs random ROI is **+4.72% vs +3.38%** at 12 legs and **-29.45% vs -3.31%** at 16 legs. In the test split, it is **-12.60% / -28.31%** for 12/16 legs versus random **-10.04% / -20.15%**. These are descriptive point estimates, not a valid paired significance test of anti-correlation minus random. The current anti-correlation rule also has direction-label and game-clustering defects (below), so this experiment does **not** establish that the general hypothesis is false; it does not support a forward paper-test nomination for this implementation.

The one-leg-per-game control is not a rescue: its 16-leg holdout is **-33.89%**, with only 21 deterministic date observations. No construction nominates for a forward paper test.

## Inputs and split

- Leg export: 50,022 rows; all had valid dates/outcomes and asks in the 85-95c band. The analysis retained 50,013 after the ET snapshot-date agreement filter, spanning 234 ET dates from 2025-11-03 through 2026-12-26.
- Kalshi snapshot export: 3,028,906 rows; used only to map ticker to game start. 16,414 leg rows matched a snapshot before date filtering; nine were excluded because their export slate date disagreed with the UTC start converted to `America/New_York`, leaving 16,405 matched rows. The run summary's mismatch counter is zero because the script computes it after the mismatch rows were already filtered out.
- Book snapshot export: 1,515,041 rows; metadata columns include bookmaker, market, outcome, point, price, and lead horizon. It was not used to price tickets or claim ROI.
- `data/odds_hist.db` was not used by the exported-file ticket sweep; the sweep script opens no database. The book snapshot export's row count and columns were verified, but book prices were not used to price tickets or infer ROI.
- Fixed split: train through 2026-09-30; test 2026-10-01 through 2026-11-30; holdout 2026-12-01 through 2026-12-26. No results on or after 2026-12-27 were read.

## Construction and pricing

For each date and `k` in `{12,16}`:

- `random`: 1,000 reproducible tickets per eligible date, sampling distinct games and one leg per sampled game.
- `one_leg_per_game`: deterministic highest-ask leg from each selected distinct game.
- `anti_correlation`: greedily selects the highest-ask unused-game leg from distinct `(two-hour ET slot, sport, direction)` buckets, then fills remaining legs from unused games when a date has fewer than `k` buckets. **Direction is only a rough proxy, not a validated market-side label:** the script maps any `stat_family` containing `OVER` or `TOTAL` to `over`, regardless of side; otherwise it maps YES to `favourite` and all other sides to `other`. That does not reliably distinguish over from under or YES from a true favorite, so the intended constraint was not faithfully measured.

Each ticket uses the product of the **real Kalshi asks**. Prices are the product multiplied by 1.00, 0.80, or 0.60. Fee sensitivity is `0.07*P*(1-P)` for taker and `0.0175*P*(1-P)` for the lower-fee stress case, where `P` is the haircutted ticket price. Ticket ROI is `1/cost - 1` on an all-hit ticket and `-1` otherwise. These fee/haircut calculations do not establish executable fills.

The sweep produced 182,364 tickets and 108 ledger variants. The sweep's date-cluster summaries are descriptive; it did not calculate the paired date-level difference between the one anti-correlation ticket and the mean of the same-date random tickets. Its purported game cluster is an **anchor-game proxy**: every multi-game ticket is assigned to only one lexicographically selected game, so it is not valid game-cluster inference. Accordingly, the stored per-variant t/p/BH-q fields must not be read as a test that anti-correlation beats random or as promotion evidence. The prescribed larger-of-game-and-date standard error for the strategy difference remains unestimated.

## Holdout and test comparison

| Construction | Legs | Split | Pricing | Tickets | Hit rate | ROI |
|---|---:|---|---|---:|---:|---:|
| random | 12 | test | taker, 0.80 | 38,000 | 22.53% | -10.04% |
| anti-correlation | 12 | test | taker, 0.80 | 38 | 36.84% | -12.60% |
| random | 16 | test | taker, 0.80 | 36,000 | 13.44% | -20.15% |
| anti-correlation | 16 | test | taker, 0.80 | 36 | 25.00% | -28.31% |
| random | 12 | holdout | taker, 0.80 | 22,000 | 25.73% | +3.38% |
| anti-correlation | 12 | holdout | taker, 0.80 | 22 | 45.45% | +4.72% |
| random | 16 | holdout | taker, 0.80 | 21,000 | 16.10% | -3.31% |
| anti-correlation | 16 | holdout | taker, 0.80 | 21 | 23.81% | -29.45% |

The deterministic controls have one ticket per eligible date; random has 1,000 Monte Carlo tickets per date. The ROI means are useful as descriptive estimates, but the table's counts are not independent observations. A date-paired anti-minus-random analysis with valid game/date clustering was not produced. The result therefore supports a conservative KILL/no-nomination decision, not a formal rejection of the cross-game-correlation hypothesis.

## Maker adverse-selection check

The FBQ-400 `maker_fill_simulator.py` copy in `research/freebuff_runs/fbqx870_work/maker/` was run offloaded on the supplied derived panel copied to `research/freebuff_runs/fbqx870_work/maker_input/fbq404_work/shadow_sim.parquet`; it used strict future minimum ask crossing at bid and bid+1c. The panel has only 10 dates, below the 15-date coverage gate, so it is diagnostic only. The run was successful on an 8-GB Agent37 sandbox, which was deleted after output collection. This limited panel does not meet the expected adverse-selection range of -0.81pp to -2.19pp: its point estimates are positive versus all observations (+2.13pp at bid; +0.47pp at bid+1c). No maker strategy ROI/EDGE is claimed from this under-covered diagnostic.

| Limit | Rows | Fills | Fill rate | Hit all | Hit filled | Filled minus all | Maker-ceil filled ROI | Taker-fee filled stress ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bid | 9,989 | 1,260 | 12.61% | 50.57% | 52.70% | +2.13 pp | -0.97% | -2.28% |
| bid+1c | 9,989 | 2,508 | 25.11% | 50.57% | 51.04% | +0.47 pp | -1.78% | -2.89% |

This diagnostic does not establish a maker edge. The 0.0175 fee ledger rows are fee-rate sensitivities applied to the real ask-product price, not empirical maker-fill returns; they are not evidence of maker profitability. In particular, no ROI/EDGE claim is based on synthetic `translated_main_fair` rows.

## Multiple-testing ledger

Every combination of 3 constructions x 2 leg counts x 3 haircuts x 2 fee stresses x 3 splits was logged: **108 variants**. The complete ledger is at:

`research/freebuff_runs/fbqx870_work/agent37_out_v3/000/output/fbqx870_ledger.csv`

The compact Agent37 result summary is at:

`research/freebuff_runs/fbqx870_work/agent37_out_v3/000/output/fbqx870_results.json`

No orders, RFQs, trading APIs, live models, protected databases, or post-2026-12-26 results were used. No Dec-2026 `quote_time_log`/`results.jsonl` F3 test was run; this study uses the specified 50,022-row leg export and does not rely on `real_kalshi_combos.jsonl`.
