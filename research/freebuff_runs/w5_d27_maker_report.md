# W5-D27 — Zero-Fee Pregame Maker Fill EV on 85–95c Kalshi Legs (INTERIM)

**Status: INTERIM REPORT (work in progress).** Research only. No bets, no trading APIs, no live code or model changes, no git commit/push. Hard cutoff `slate_date <= 2026-12-26`. New files only inside `research/freebuff_runs/` with the `w5_d27_maker_` prefix.

Generated (UTC): 2026-12-27 ~22:05. Final report will replace this file at `research/freebuff_runs/w5_d27_maker_report.md` and an identical copy at `research/freebuff_runs/outputs/w5_d27_maker_report.md`.

## Interim verdict

**No deployable edge is established yet.** The conservative trade-through and quote-crossing maker tests on 85–90c and 90–95c legs are still running. Early FBQ-400 adverse-selection simulation on `shadow_sim.parquet` (10 ET dates, Dec 8–21, 2026) shows join-the-bid fill-conditioned ROI of **+4.1%** (fee 0.0175 applied to every leg; +5.3% at zero maker fee) on 1,730 legs at 85–95c, but only **+0.02%** (+1.1% at zero fee) after improving the bid by 1c. Fill rates are low (9.2% at bid; 23.2% at bid+1c), and the result uses quote-crossing fills (not trade-through) on only 10 dates. That is not enough to claim an edge.

## 1. Maker fees verified by series (not assumed)

Queried the public unauthenticated Kalshi series endpoint on 2026-12-27 (`fee_type`, `fee_multiplier`); saved in `w5_d27_maker_work/w5_d27_maker_fee_series.json`. Confirmed with the Kalshi fee schedule: taker fee = `ceil(M * 0.07 * C * P * (1-P))`; maker fee = `ceil(M * 0.0175 * C * P * (1-P))` only for `quadratic_with_maker_fees` (`quadratic` = zero maker fee; `quadratic_with_combo_maker_fees` = 0.035).

| fee_type | Maker fee | Series (queried) |
|---|---|---|
| `quadratic` (maker $0) | 0 | `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNBASTL`, `KXNBABLK`, `KXNBAPRA`, `KXNBAPR`, `KXNBAPA`, `KXNBARA`, `KXNHLPTS`, `KXNHLSPREAD`, `KXNHLTOTAL`, `KXMLBSPREAD`, `KXMLBTOTAL` |
| `quadratic_with_maker_fees` (maker 0.0175, M=1) | `ceil(0.0175 * C * P * (1-P))` | `KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, `KXNHLGAME`, `KXNCAAMBGAME`, `KXNCAAMBSPREAD`, `KXNCAAMBTOTAL`, `KXNFLGAME`, `KXNFLSPREAD`, `KXNFLTOTAL`, `KXNCAAFGAME`, `KXNCAAFSPREAD`, `KXNCAAFTOTAL`, `KXMLBGAME` |

**Implication:** the zero-fee assumption is valid for NBA/NHL player-prop series and some NHL/MLB markets, but NOT for NBA/NHL/NFL/NCAAF/NCAAB game, spread and total series (NCAAB all three markets, NBA/NHL game markets, NFL all three). Every maker EV below uses the series-specific maker fee (0 or 0.0175) and exact order-level cent rounding on 10-contract orders.

## 2. Mandated FBQ-400 fill-conditional adverse-selection simulation (preview)

Ran `maker_fill_simulator.py` (FBQ-400, from `xres042_work/inputs/maker_fill_simulator.py`; also present at `fbq667_work/maker_fill_simulator.py`) against `shadow_sim.parquet` (`xres042_work/inputs/shadow_sim.parquet`; `fbq404_work/shadow_sim.parquet` path is absent on this box). Source is the raw shadow-quote DB cache, 9,989 rows / 10 ET dates / 286 games; strict `min ask <= L` fill rule at bid (`L_bid`) and bid+1c (`L_1c`). Full JSON: `w5_d27_maker_work/w5_d27_maker_shadow_sim_bands.json`.

| band (L=bid) | n / games / dates | variant | fill rate | E[hit \| fill] | adverse vs all | ROI per fill (rate 0.0175) | ROI per fill (fee 0) |
|---|---|---|---|---:|---:|---:|---:|---:|
| 85–90c | 992 / 233 / 10 | join bid | 11.3% | 0.9107 | +2.1pp | +3.31% | +4.50% |
| 85–90c | 992 / 233 / 10 | bid+1c | 26.8% | 0.8722 | -1.8pp | -1.75% | -0.63% |
| 90–95c | 738 / 216 / 10 | join bid | 6.5% | 0.9792 | +5.1pp | +6.00% | +7.16% |
| 90–95c | 738 / 216 / 10 | bid+1c | 18.4% | 0.9632 | +3.5pp | +3.32% | +4.44% |
| 85–95c | 1,730 / 286 / 10 | join bid | 9.2% | 0.9313 | +2.5pp | +4.14% | +5.32% |
| 85–95c | 1,730 / 286 / 10 | bid+1c | 23.2% | 0.9030 | -0.3pp | +0.02% | +1.14% |

Caveat: these are quote-crossing fills (ask touches limit), not trade-through; small sample (10 dates) and the pooled rate 0.0175 overstates fee for NBA props/NHL PTS (fee-0 column). Final report will use series-specific fees and conservative trade-through fills.

## 3. Data inventory and guardrails

- **Real Kalshi F3 quote panel:** `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` (3,028,906 rows, 523 snapshots, 2026-12-03..2026-12-26, 17 series; NBA/NCAAB/NHL/NFL), real yes/no bid/ask. Outcomes from `research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl` (58,445 yes/no results; NFL absent). ET `slate_date` computed from `game_start_utc` converted to `America/New_York`.
- **Conservative trade-through fills:** `_c2_step2_trades_cache.jsonl` (41,459 NBA regular-prop tickers, Nov 4–Dec 26; T-60m bid join; harsh = strict trade-through at bid with >=10 contracts; generous = at/through bid, which equals strict trade-through at bid+1c in cent ticks). For Dec 3–26 and the four series with quote/settlement coverage, 2,461 settled legs are in the 85–95c band (1,163 at 85–90c; 1,298 at 90–95c), harsh fill rate 10.3%/9.7%, generous (bid+1c strict-through) 21.6%/23.0%. Exact T-60 candle bid/ask will be fetched from the public Kalshi candle endpoint for those tickers; entry prices and fees then applied.
- **Historical past seasons (proxy only):** `xres042_work/inputs/hist_oos.parquet` (40,747 rows) and `hist_nba_oos.parquet` (48,564 rows) are real-vig sportsbook/consensus asks, not Kalshi execution prices; any results from them are labeled separately and cannot support maker/EDGE claims.
- **Guardrails:** no forbidden DBs opened; no Dec 27+ or holdout rows opened; no synthetic-ask (`translated_main_fair`) rows; `odds_hist.db` not needed so far; no git writes. Exact maker fees applied by series. Heavy ticket Monte Carlo will run on Agent37 Tier 2; local Python stays lightweight.

## 4. Predeclared variants (frozen before full evaluation)

- **Bands:** 85–90c (`0.85 <= ask < 0.90`) and 90–95c (`0.90 <= ask < 0.95`) by entry-side ask; spread <= 5c primary, <= 10c sensitivity; one entry snapshot per ticker-side per horizon (nearest target within window).
- **Entry styles:** (1) join bid (`L=bid`); (2) improve bid +1c without crossing (`L=min(bid+0.01, ask-0.01)`); (3) taker at ask.
- **Fills:** trade-through primary (C2 cache, NBA props, T-60m, harsh at bid / generous=strict-through at bid+1c); quote-crossing secondary (`future min ask <= L` on F3 panel, labeled optimistic).
- **Horizons (time to start):** H15 (0–22.5m), H30 (22.5–45m), H60 (45–75m, primary), H120 (105–135m).
- **Walk-forward:** chronological train 2026-12-03..2026-12-12 vs test 2026-12-13..2026-12-26; BH correction across all logged variants; game/date clustered t-stats; positive OOS test ROI after series-specific fees required before any edge claim.
- **Metrics:** n, games, dates, hit rate, avg price, fee-adjusted ROI per fill and per posted order, fill rate, adverse selection (`E[hit|fill] - E[hit]`), markout to last pregame mid, splits by sport, band, side, dominant/underdog (game/spread) and time to start.
- **Tickets:** 3/5/8/12-leg cross-game tickets from surviving leg pools after empirical RFQ haircut (k=3 10%, k=5 20%, k=8 32.24%, k=12 17.27%), Agent37 Monte Carlo.

*(Final report will replace this interim with full tables, out-of-sample results, ledger counts, and exact actionable rules or a plain statement that none made money.)*
