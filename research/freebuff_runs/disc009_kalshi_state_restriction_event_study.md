# DISC-009: Event study of state court/AG restrictions on Kalshi sports contracts vs liquidity, spread and fill/fair ratio (2025-26)

**Verdict: NO EDGE** (no tradeable pricing edge; state restrictions remain a market-access / bankroll-sizing risk input, not an exploitable signal).

Date: 2026-12-27. Research only. All inputs were read-only derived files; no SQLite database was opened or written. Outputs stay in `research/freebuff_runs/`.

---

## 1. Question and pre-registration

Hypothesis: state court/AG restriction events reduce executable depth and widen real asks on affected Kalshi sports series, so our RFQ fill/fair ratio falls around event dates.

Pre-registered decision rule: **NO EDGE** unless an effect is a bankroll/sizing input. Requirements applied: multi-season data (no Nov 28-29 fitting), strict out-of-sample event contrasts (no model fitted on event windows), date-clustered 95% bootstrap CIs, BH (and Holm) correction across series, `n_days >= 14`, comparison against the current production baseline (FBQ-009 / FBQ-003 RFQ markup coefficients), and fee/RFQ-haircut survival.

Validation guardrails followed:
- No claim from `fs_parlay_legs.parquet` `translated_main_fair` (synthetic zero-vig) rows; no such rows were used.
- Real Kalshi asks are reported separately from fair: quote-log `q_ask_fair = side ask / mid`; `fs_parlay_forward_legs.parquet` was excluded because `ask == fair` on every row (zero-vig).
- All timestamps were converted to **America/New_York ET dates** before joining.
- RFQ fills use real fills (`fbq005_fills.csv` + credibility flags + concentration), with all-in and pre-fee ratios.
- No heavy compute; script runs in ~4 s and ~100 MB RAM. No prediction dumps were created, so none needed deletion.

### Data limits (important)

| Source | Span | Coverage | Use |
|---|---|---|---|
| `research/freebuff_runs/ess001_trades.parquet` | 2025-04-14 to 2026-12-16 (2+ seasons) | Sampled Kalshi trade tape: 8 sports series, 80-110 markets/series cache, 733,561 trades, 447 active dates | Depth proxy, trade-based spread proxy, multi-season event study |
| `research/model_continuous/quote_time_log/log/snap_*.parquet` | 2026-12-03 to 2026-12-27 (23 active dates) | 551 snapshots, 17 sports series, ~3.18M quote rows; real top-of-book bid/ask/size | Real spread, depth, real ask/fair around MA event |
| `_fbq711_work/f3_panel.parquet` | 2026-12-03 to 2026-12-25 | 57,566 rows, 8 series, `fair == mid` | Cross-check of real ask/fair |
| `rfq_fills.csv` / `fbq005_fills.csv` / `corr_rfq_concentration.csv` | 2026-10-21 to 2026-12-16 | 210 real RFQ fills (165 credible), 19 dates | Real RFQ fill/fair ratio |

Limit: Kalshi tape/RFQ tables have **no user-state or jurisdiction field**, so a jurisdiction-level test ("legs in restricted states") cannot be run. Tests are series-level. The trade tape is a market sample, not the full exchange tape, so depth is normalized per active ticker. The quote log covers only 23 dates (Dec 2026), so only the MA 2026-12-14 event has both pre and post real quotes; MI and WA events fall in sparse offseason tape windows.

---

## 2. Verified event list (primary sources)

| Event | Date (ET) | State | Action | Primary source | Tape window coverage |
|---|---|---|---|---|---|
| OH | 2026-03-09 | OH | S.D. Ohio denies Kalshi preliminary injunction (Doc. 69) | govinfo / Justia 2:25-cv-01165 | Eligible: 28 win / 50 control days |
| MI | 2026-06-29 | MI | Ingham County Circuit Court grants TRO (MGCB release 2026-06-30) | michigan.gov MGCB release | Not eligible: 13 win / 15 control active days (<14) |
| WA | 2026-07-20 | WA | King County Superior Court signs PI (AG release 2026-07-21; final injunction 2026-08-12) | atg.wa.gov release / order 20260720 | Not eligible: 12 / 12 active days (<14) |
| OH/TN | 2026-09-25 | OH/TN | Sixth Circuit affirms denial of Kalshi PI (vacates TN PI) | 6th Cir. opinion 26a0272p-06 | Eligible: 21 / 34 days |
| NY | 2026-12-02 | NY | S.D.N.Y. TRO bars Kalshi sports betting to NY users under 21 | ag.ny.gov press release + TRO PDF | Eligible (pooled with CA same date): 29 / 28 days |
| CA | 2026-12-02 | CA | California AG files lawsuit against Kalshi | oag.ca.gov press release / complaint | Same date cluster as NY |
| MA | 2026-12-14 | MA | Massachusetts SJC affirms preliminary injunction blocking Kalshi sports wagers | mass.gov AG statement + SJC order | Eligible: 17 / 16 days |

Note: NY and CA share the same date and are pooled as one date cluster for inference. The NY/CA window (Nov 18 - Dec 16) and MA window (Nov 30 - Dec 28) overlap by 17 days; their estimates are not independent.

---

## 3. Methods

- **Tape metrics (per series-day, ET):** `log_vol_per_ticker = log1p(contracts / active tickers)`, `log_trades_per_ticker`, `log_tickers`, `log_avg_trade_size`, `spread_proxy = mean(yes price | taker=yes) - mean(yes price | taker=no)` across ticker-days with both sides (>=2 trades each), and `block_share`. Depth metrics are per-active-ticker normalized to reduce sampled-market composition bias.
- **Quote-log metrics (per series-day, ET):** `q_spread = yes_ask - yes_bid` (probability points), `q_log_depth = mean log1p(yes_bid_size + yes_ask_size)`, `q_ask_fair = mean(side ask / mid)` on rows with `ask_valid` (real Kalshi ask vs mid fair).
- **Event design:** event window `[d-14, d+14]`; matched control = `[d-42, d-15]` union `[d+15, d+42]`, with all dates inside +/-14 days of **any** event removed from control. Only cells with >=14 active dates in both window and control are eligible. For tape, two views: (a) per-event pooled across series on series-demeaned metrics; (b) per-series pooled across events (union event vs union control masks, no double counting). For the Dec-2026 quote panel, pre = Dec 3-13 and post = Dec 15-27 (event day excluded, partial coverage), with sliding-split placebo empirical p-values and a placebo comparison at other split dates.
- **Inference:** 4,000 date-clustered bootstrap resamples of calendar dates (with replacement), 95% percentile CIs, two-sided bootstrap p-values; BH and Holm across series (and across eligible events in the per-event view).
- **RFQ event test:** real fills, Dec-2026 restriction cluster (NY/CA 12-02 + MA 12-14). Pre = Nov 20 - Dec 1, post = Dec 2-16; Nov 28-29 excluded (known data anomaly, never fitted). Metrics: `fill_fair_allin`, `fill_fair_prefee`, residual of log fill/fair minus the published production baseline prediction (FBQ-009 all-in, FBQ-003 pre-fee: `const + b1*max_legs_per_game + b2*log(n_legs) + b3*log(posted_mult) + b4*post_rule`), and all-in/pre-fee fee ratio. Sensitivity: longer pre from Oct 21; credible-only `rfq_fills.csv` subset.

---

## 4. Results

### 4.1 Trade tape: per-event pooled across series (series-demeaned)

| Event | Metric | Diff (win - ctrl) | 95% CI | p | q_BH | q_Holm | days win/ctrl |
|---|---|---|---|---|---|---|---|
| OH 2026-03-09 | log_vol_per_ticker | -0.130 | [-1.016, +0.759] | 0.793 | 0.793 | 1.000 | 28/50 |
| OH 2026-03-09 | spread_proxy | -0.014 | [-0.054, +0.027] | 0.485 | 0.647 | 0.970 | 25/45 |
| OH 2026-03-09 | log_tickers | -0.067 | [-0.119, -0.017] | 0.008 | 0.016 | 0.024 | 28/50 |
| OH 2026-09-25 | log_vol_per_ticker | -0.161 | [-1.392, +0.946] | 0.784 | 0.793 | 1.000 | 21/34 |
| OH 2026-09-25 | spread_proxy | -0.007 | [-0.042, +0.028] | 0.751 | 0.751 | 0.970 | 21/31 |
| OH 2026-09-25 | log_tickers | +0.308 | [+0.160, +0.492] | <0.001 | 0.002 | 0.002 | 21/34 |
| NY/CA 2026-12-02 | log_vol_per_ticker | +1.221 | [+0.311, +2.119] | 0.010 | 0.040 | 0.040 | 29/28 |
| NY/CA 2026-12-02 | spread_proxy | -0.043 | [-0.075, -0.011] | 0.005 | 0.020 | 0.020 | 28/26 |
| NY/CA 2026-12-02 | log_tickers | +0.031 | [-0.009, +0.072] | 0.137 | 0.183 | 0.274 | 29/28 |
| MA 2026-12-14 | log_vol_per_ticker | +0.565 | [-0.578, +1.629] | 0.321 | 0.642 | 0.963 | 17/16 |
| MA 2026-12-14 | spread_proxy | -0.059 | [-0.106, -0.014] | 0.011 | 0.022 | 0.033 | 17/15 |
| MA 2026-12-14 | log_tickers | +0.027 | [-0.025, +0.083] | 0.308 | 0.308 | 0.308 | 17/16 |

- MI (2026-06-29) and WA (2026-07-20) did not meet `n_days >= 14` in the sampled tape (offseason sparse days) and are **not tested**.
- `block_share` is 0 in all windows (no block trades in the sample); `log_avg_trade_size` shows no significant change at any event (min p = 0.178).
- The only BH-significant depth/spread changes (NY/CA and MA) move **opposite** to the hypothesis: higher traded volume/trades per ticker and **narrower** trade-based spread. Both occur in December, where the matched controls (Oct-Nov and late Dec-Jan) are lower-activity periods, and the two windows overlap. They are not evidence of restriction-driven depth loss.
- The two OH events give opposite `log_tickers` signs (-0.067 vs +0.308), consistent with sampled-market composition changes over time, not a restriction effect.

### 4.2 Trade tape: per-series pooled across events (eligible series)

| Series | log_vol_per_ticker diff [CI] p / q_BH | spread_proxy diff [CI] p / q_BH | log_tickers diff [CI] p / q_BH | days win/ctrl |
|---|---|---|---|---|
| KXATPMATCH | -0.467 [-1.706, +0.785] 0.488 / 0.711 | +0.030 [+0.001, +0.059] 0.041 / 0.124 | +0.011 [-0.040, +0.067] 0.728 / 0.796 | 42/58 |
| KXNBAGAME | +0.364 [-0.489, +1.323] 0.415 / 0.711 | -0.012 [-0.080, +0.046] 0.710 / 0.713 | -0.028 [-0.063, +0.000] 0.075 / 0.194 | 22/43 |
| KXNBAPTS | -0.012 [-1.174, +1.092] 0.995 / 0.995 | -0.100 [-0.172, -0.032] 0.004 / 0.024 | -0.009 [-0.065, +0.048] 0.796 / 0.796 | 20/38 |
| KXNBAREB | +0.578 [-0.556, +1.740] 0.318 / 0.711 | -0.016 [-0.092, +0.064] 0.666 / 0.713 | -0.032 [-0.072, +0.000] 0.097 / 0.194 | 20/38 |
| KXNCAAMBGAME | +0.511 [-1.400, +2.459] 0.592 / 0.711 | +0.019 [-0.020, +0.059] 0.349 / 0.698 | -0.035 [-0.145, +0.076] 0.510 / 0.766 | 32/41 |
| KXNHLGAME | +0.606 [-0.902, +2.127] 0.427 / 0.711 | -0.010 [-0.060, +0.041] 0.713 / 0.713 | +0.268 [+0.095, +0.445] 0.001 / 0.009 | 36/44 |

- KXNFLGAME (tape ends 2025-12-14) and KXNBA1H (starts 2026-10-06, 10 event days) are not eligible for the 2026 events.
- Only 2 of 6 series show BH-significant effects, and they are isolated (KXNBAPTS narrower trade spread; KXNHLGAME more tickers). Signs are inconsistent across series and metrics; no systematic depth loss or spread widening.

### 4.3 Real quote log around MA 2026-12-14 (pre Dec 3-13 vs post Dec 15-27)

Pre and post halves each have 11 active dates for most series (8-9 for NFL/NCAAB); total window has 22-23 active dates (>=14 total, but <14 per side). No adjacent matched control exists in the 23-day panel; sliding-split placebo empirical p is reported.

| Series | q_spread diff [95% CI] p / q_BH / placebo p | q_log_depth diff p / q_BH | q_ask_fair diff [95% CI] p / q_BH / placebo p |
|---|---|---|---|
| KXNBA3PT | -0.0077 [-0.0186, +0.0018] 0.121 / 0.206 / 0.500 | -0.411 0.049 / 0.183 | -0.0143 0.107 / 0.195 / 0.417 |
| KXNBAAST | -0.0064 0.165 / 0.234 / 0.167 | -0.197 0.374 / 0.776 | -0.0114 0.109 / 0.195 / 0.167 |
| KXNBAGAME | -0.0010 [-0.0018, -0.0001] 0.031 / 0.103 / 0.417 | -0.297 0.578 / 0.819 | -0.0009 0.115 / 0.195 / 0.750 |
| KXNBAPTS | -0.0067 0.116 / 0.206 / 0.167 | -0.209 0.469 / 0.776 | -0.0076 0.240 / 0.340 / 0.167 |
| KXNBAREB | -0.0062 0.252 / 0.329 / 0.250 | -0.288 0.145 / 0.353 | -0.0077 0.382 / 0.464 / 0.333 |
| KXNBASPREAD | -0.0168 [-0.0282, -0.0067] 0.000 / **0.004** / 0.083 | +0.474 0.064 / 0.183 | -0.0398 [-0.0621, -0.0186] 0.001 / **0.008** / 0.083 |
| KXNBATOTAL | -0.0205 [-0.0322, -0.0092] 0.000 / **0.004** / 0.083 | +0.764 0.000 / **0.004** | -0.0409 [-0.0602, -0.0217] 0.000 / **0.008** / 0.167 |
| KXNCAAMBGAME | -0.0038 0.051 / 0.119 / 0.444 | +0.961 0.018 / 0.102 | +0.0087 0.166 / 0.257 / 0.222 |
| KXNCAAMBSPREAD | -0.0096 0.483 / 0.548 / 0.111 | +0.577 0.056 / 0.183 | -0.0027 0.863 / 0.905 / 0.889 |
| KXNCAAMBTOTAL | -0.0360 [-0.0691, -0.0025] 0.036 / 0.103 / 0.333 | +0.238 0.502 / 0.776 | -0.0541 [-0.0978, -0.0130] 0.007 / **0.030** / 0.222 |
| KXNFLGAME | +0.0001 0.135 / 0.209 / 0.636 | +0.037 0.892 / 0.984 | +0.0020 0.047 / 0.114 / 0.182 |
| KXNFLSPREAD | -0.0008 0.304 / 0.370 / 0.455 | +0.011 0.984 / 0.984 | +0.0002 0.905 / 0.905 / 0.909 |
| KXNFLTOTAL | -0.0006 0.560 / 0.595 / 0.455 | +0.035 0.968 / 0.984 | +0.0007 0.765 / 0.867 / 0.545 |
| KXNHLGAME | -0.0009 0.056 / 0.119 / 0.300 | +0.077 0.770 / 0.984 | -0.0009 0.035 / 0.101 / 0.300 |
| KXNHLPTS | -0.0004 0.861 / 0.861 / 0.778 | +0.431 0.000 / **0.004** | +0.0061 0.323 / 0.422 / 0.556 |
| KXNHLSPREAD | -0.0039 [-0.0071, -0.0011] 0.007 / **0.032** / 0.100 | +0.054 0.884 / 0.984 | -0.0079 [-0.0130, -0.0033] 0.001 / **0.008** / 0.100 |
| KXNHLTOTAL | -0.0037 [-0.0065, -0.0012] 0.002 / **0.011** / 0.200 | +0.160 0.466 / 0.776 | -0.0110 [-0.0205, -0.0023] 0.010 / **0.036** / 0.200 |

Summary: 16 of 17 series show narrower quoted spreads and 12 of 17 show higher top-of-book depth after MA. BH-significant spreads are only KXNBASPREAD, KXNBATOTAL, KXNHLSPREAD, KXNHLTOTAL; all have placebo empirical p = 0.08-0.20 (similar pre/post moves occur at other split dates in the same 23-day window). `q_ask_fair` (real Kalshi ask / mid) falls for the same high-spread series, driven by the spread narrowing. This is the **opposite** of the "widen real asks" hypothesis and is consistent with a time/holiday trend rather than the court ruling.

Cross-check on `f3_panel.parquet` (different filter, 8 series, 4-7 post days): ask/fair diffs are mixed and small (-0.024 to +0.019); 5 of 8 positive. The two sources do not show a consistent ask/fair increase. No synthetic zero-vig fair rows were used.

### 4.4 Real RFQ fill/fair ratio around the Dec-2026 restriction cluster

Main sample: real fills, credible, pre = Nov 20 - Dec 1 (35 fills, 7 dates), post = Dec 2-16 (122 fills, 9 dates), Nov 28-29 excluded.

| Metric | Pre mean | Post mean | Diff [95% CI] | p | Dates pre/post |
|---|---|---|---|---|---|
| `fill_fair_allin` | 0.5242 | 0.6307 | +0.1065 [-0.0989, +0.2912] | 0.256 | 7/9 |
| `fill_fair_prefee` | 0.5543 | 0.6731 | +0.1188 [-0.0844, +0.3116] | 0.231 | 7/9 |
| residual vs FBQ-009 baseline (log) | -0.4407 | +0.0291 | +0.4698 [+0.0917, +1.0819] | 0.012 | 7/9 |
| residual vs FBQ-003 baseline (log) | -0.3930 | +0.0546 | +0.4476 [+0.0783, +1.0013] | 0.011 | 7/9 |
| all-in / pre-fee fee ratio | 0.9416 | 0.9365 | -0.0051 [-0.0117, +0.0006] | 0.086 | 7/9 |

- Pre side has only 7 dates (<14), so this test is **underpowered** and does not meet `n_days >= 14` on the pre window. Report as supporting/descriptive only.
- Raw all-in and pre-fee `fill_fair` move **up** (better fill ratio, fewer haircuts) post-event, not down; CIs include 0. The baseline residual result is driven by unusually bad pre-window fills relative to the published production baseline.
- Sensitivity with longer pre from 2026-10-21 (56 fills, 11 dates): `fill_fair_allin` diff +0.037 [-0.125, +0.199] p=0.616; `fill_fair_prefee` +0.043 [-0.129, +0.215] p=0.562; residual vs FBQ-009 +0.294 [-0.039, +0.703] p=0.084. Not significant.
- Sensitivity credible-only `rfq_fills.csv` subset (pre 16 fills / 4 dates, post 117 / 9): all-in +0.083 [-0.202, +0.365] p=0.574; pre-fee +0.097 p=0.529.
- Fee/RFQ-haircut survival: all-in/pre-fee ratio is essentially unchanged (0.942 vs 0.937, p=0.086); fees do not amplify or mask an event effect.

---

## 5. Interpretation and verdict

1. **No evidence for the stated hypothesis.** Across the multi-season trade tape (2025-04 to 2026-12), no eligible event shows a BH-significant depth loss or spread widening. The significant December 2026 changes go the other way (more volume/trades, narrower trade spread, narrower real quotes) and are confounded by December seasonality and overlapping event windows.
2. **The only real-quote event (MA 2026-12-14) is not robust.** Spreads narrow after the event across nearly all series, which contradicts "wider real asks". Placebo split-date p-values for the BH-significant series are 0.08-0.20, and the 23-day panel has no adjacent matched control and fewer than 14 days per half. The f3_panel cross-check is mixed.
3. **MI and WA events cannot be tested** with the current sampled tape (offseason, <14 active dates in the +/-14d window). The RFQ fill/fair test has only 7 pre dates (<14) and shows no significant raw change (higher point estimate post-event, CI includes 0).
4. **Jurisdiction-level exposure is not measurable** from these tables (no user-state field). The discovery note is a **market-access risk** item: a state halt could remove execution venue access and should feed bankroll/sizing/concentration limits, not a pricing signal.
5. **Pre-registered verdict rule applied:** no effect is a bankroll/sizing input estimate and no tradeable pricing edge is present. Therefore: **NO EDGE**.

---

## 6. Files and reproducibility

- Script: `research/freebuff_runs/disc009_kalshi_state_restriction_event_study.py`
- Compact results JSON: `research/freebuff_runs/disc009_kalshi_state_restriction_event_study.json`
- This report: `research/freebuff_runs/disc009_kalshi_state_restriction_event_study.md`
- No raw prediction CSV/parquet dumps were created, so disk-hygiene deletion was not needed.
- Re-run: `python3 research/freebuff_runs/disc009_kalshi_state_restriction_event_study.py` (read-only inputs, ~4 s, deterministic seed 20261227).
