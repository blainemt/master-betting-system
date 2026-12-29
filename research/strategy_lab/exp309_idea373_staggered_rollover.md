# Exp 309 — IDEA-373 + V-373a & V-373b: Same-Night Staggered Time-Zone Rollover (Zero RFQ Haircut)

- **Dates:** `2026-12-03` to `2026-12-22` (`20` calendar days, `16` NBA/NHL slate days in `quote_time_log`, `n_qtl_closed_legs = 27,221`, zero Nov 28–29).
- **Data:** Read-only `quote_time_log/log/snap_*.parquet`, `forward_tracker/results.jsonl` (real Kalshi UTC `settled` timestamps, `scalar`/`void_scalar` excluded), and `data/real_kalshi_combos.jsonl` (`n=134` pregame auctions).
- **Strongest counterargument:**
  1. Against an **equivalent 2-leg RFQ** (mean posted mult `1.5x–3.3x`, empirical `<25x` pregame mean `H = 0.9281` / `7.19%` haircut, and `<6x` `H = 0.9944`), 2-wave maker rollover gains only **`+5.46pp` to `+7.85pp`** on pooled `50–92c` legs (`+5.46pp` at 90% fill `[+4.65pp, +6.43pp]`, `+6.83pp` at 70% fill `[+3.95pp, +10.01pp]`, `+7.85pp` at 50% fill `[+3.38pp, +12.64pp]`, `BH q=0.0000`, `Holm q=0.0000`) — **below the `+10pp` gate**.
  2. Against **multi-leg 13%–48% RFQ haircuts** (Exp 306: `H=0.870` at 13% haircut, `H=0.744` for 25–100x, `H=0.520` at 48%), 2-wave maker rollover clears `+10pp` easily (`+11.17pp` to `+25.94pp`, `95% CI > 0`).
  3. **Absolute EV remains NEGATIVE** across `50–92c` pooled (`-3.40%` ceil / `-1.89%` exact at 90% maker fill; `-5.46%` ceil / `-4.37%` exact taker) and `80–92c` (`-5.23%` ceil `[-10.68%, -0.10%]`). Lower fill rates (50% vs 90%) only improve ROI because failing to fill a negative-EV bet preserves cash. Same-night rollover is strictly an **execution-cost & compounding-velocity upgrade** (doubles nightly turnover vs 1-leg/day on eligible nights), NOT a standalone positive-EV edge.
- **Confidence:** **High** on feasibility and relative haircut math; **Moderate** on `V-373b` (`n_days=5`, `TOO SHORT`).

## Exact Settlement-vs-Tip Feasibility
- **Real Kalshi settlement elapsed time from tip:** All NBA/NHL `median = 165.7 min` (`p25 154.2m`, `p75 175.4m`, `p90 185.1m`); NBA props `163.3 min`; NHL props `176.6 min`.
- **IDEA-373 (2-wave East `<=4:30 PM PT` -> West `>=6:45 PM PT`):** **`11 / 20` calendar nights (`55.0%`)** and **`11 / 16` slate nights (`68.75%`)** settle before Wave-2 tip at 0-min and 5-min buffers (`10/20 = 50.0%` at 15-min buffer; `109/199 = 54.77%` of W1xW2 game pairs). **PASSES `>=50%` feasibility gate.**
- **V-373a (3-wave 4:00 -> 5:30 -> 7:30 PM PT):** **`0 / 20` nights (`0.0%`)** even at 0-min buffer (4:00 PM PT games settle ~6:46 PM PT, >1h after 5:30 PM PT tip). Only `3/20` weekend matinee nights (`Dec 6, 12, 13`) had any unconstrained 3-wave chain. **HARD FAIL.**
- **V-373b (Hybrid two 3-leg Wave-1/Wave-2 mini-RFQs vs one 6-leg RFQ):** Eligible on only **`5 / 20` nights (`25.0%`, `n_days=5`, `TOO SHORT`)**. Beats empirical 6-leg `H6=0.789` by `+7.69pp` `[+4.30pp, +9.54pp]` under conservative `H3=0.928` (`+2.74pp` under Exp 306 regression; `+18.17pp` under optimistic `H3=0.98`), with negative absolute ROI `-8.92%` `[-47.49%, +12.91%]`. **FAIL / TOO SHORT.**

## Verdict
- **IDEA-373:** **CONDITIONAL / EXECUTION UPGRADE ONLY** (PASSES `>=50%` feasibility at `55.0%` cal / `68.75%` slate; FAILS `+10pp` gate vs matched `<25x` 2-leg RFQ at `+5.5–7.9pp`, PASSES `+11–26pp` vs 13–48% multi-leg RFQ haircuts; negative absolute EV without positive-EV leg selection).
- **V-373a:** **FAIL (0/20 nights)**.
- **V-373b:** **FAIL / TOO SHORT (5/20 nights, +7.69pp conservative)**.
