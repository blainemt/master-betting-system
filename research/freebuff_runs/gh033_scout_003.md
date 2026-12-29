# GH-033 — Cross-venue Kalshi vs Polymarket same-outcome fee-adjusted spread and lead-lag

**Generated (UTC):** 2026-12-28 · **Study:** GH-033 · **Stem:** `gh033_scout_003`  
**Verdict:** **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`) — provisional for the local 6-date tape; the Tabularium order-book and Dec-2026 Polymarket cross-venue arms are **infeasible** with available read-only inputs.  
**Confidence:** moderate against executable edge on local derived tape; low for any Dec-2026 / live-book deployment claim. Research only: no bets, no trading APIs, no secrets, no protected SQLite writes, no maker ROI claim, no git commit/push.

## Hypothesis

After exact Kalshi taker fees, (1) the Kalshi-vs-Polymarket same-outcome ask spread widens in thin / late windows, and (2) leading-venue quote moves predict lagging-venue ask drift enough to clear execution costs.

**Strongest counterargument first:** the local tape does show both effects — late-in-game gaps are materially wider and Kalshi clearly leads Polymarket — so the tempting conclusion is "trade the lag." The counterargument is that those are mid/last-trade descriptive effects that do **not** survive executable-cost accounting: the mean fee-adjusted round-trip cost is `1.0126` (edge `-1.26pp`), and the Kalshi→PM 3-minute drift (`+1.45pp` mean) is barely above the PM spread proxy (mean `1.23pp`, median `1.00pp`) and is measured on stale last-trade mids, not a live Polymarket ask book.

## Data, coverage and guardrails

| Input / arm | Verified state |
|---|---|
| Local Polymarket trade tape | `research/freebuff_runs/xres_live_2136952075145838812_work/pm_trades.parquet`: 23,686 trades, 52 events, 6 ET dates (`2025-11-08`, `2025-12-31`, `2026-01-01..04`); leagues NBA 5 events, NFL 14, NHL 33 |
| Local Kalshi 1-min bars | `kalshi_min.parquet` 25-26 subset (148,653 rows / 940 events); overlap 52 events / 8,635 rows |
| Outcome mapping | 36 `same` + 16 `complement`; after event-level mapping result agreement **52/52** (100%). Event `3794a894...` has both PM outcomes; filtering to the Kalshi-matching outcome resolves the apparent mismatch. |
| Tabularium order books | **HTTP 401 Unauthorized** for `api.tabularium.markets/v1/datasets/nba/tables/book_snap/files` without an API key; no key used per hard rules. Public MIT `tabularium-examples` answer CSVs used only as external benchmark. |
| Required Dec-2026 cross-venue arm | **Infeasible:** no local Dec-2026 Polymarket tape; `pm.db` excluded by hard rule. Local PM tape is 25-26 only (6 dates), so the requested 2023-26 / Dec-2026 cross-venue walk-forward cannot be run. |
| Dec-2026 F3 Kalshi-only arm | `quote_time_log/log/*.parquet` + finalized `results.jsonl`: **520,252 rows, 32,215 tickers, 973 games, 22 ET dates (2026-12-03..2026-12-27)**; NBA 298,552, NCAAB 183,276, NHL 38,424; Nov 28-29 rows = 0; coverage gate (>=15 dates and >=23k legs) **True**. |
| Fees / guardrails | Exact Kalshi taker `ceil(0.07·p·(1-p))`; PM fee 0 on most markets; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim; no maker-priced ROI/EDGE claim; no SQLite opened in this study; all new files under `research/freebuff_runs/`. |

### Cross-venue panel construction

- Minute grid per event around tip; Kalshi last bar within 180s; PM last matching-outcome trade within 300s.
- **Polymarket ask/bid mapping:** PM `taker_side=BUY` on the same outcome is treated as PM ask; `SELL` on the same outcome as PM bid. For complement-mapped events, a `SELL` of the opposite token is our-side ask (`1 − price`) and a `BUY` of the opposite token is our-side bid. This fixes the earlier all-trades-as-ask bias.
- `pm_mid = (pm_ask + pm_bid)/2` when both are fresh, else `pm_last`.
- `xv_ask_gap = k_ask + fee_k_ask − pm_ask` (positive = PM cheaper); `rt_cost = min(k_ask_eff + (1−pm_bid), pm_ask + k_no_ask_eff)`; `rt_edge = 1 − rt_cost`.
- Coverage: 9,366 grid rows; 6,682 with PM mid proxy; 5,686 with PM ask; 5,170 with PM bid; 5,362 ask-spread rows; **4,103 round-trip rows**; 6 ET dates / 52 events.
- Walk-forward split: train ET `2025-11-08, 2025-12-31, 2026-01-01` (3 dates); test ET `2026-01-02..04` (3 dates); strict chronological `max(train) < min(test)` = True.

## Results

### 1. Fee-adjusted cross-venue spread (ask-vs-ask proxy)

All 5,362 ask-spread rows / 52 events / 6 dates:

| Metric | Value |
|---|---:|
| Mean absolute fee-adjusted ask gap | **2.94pp** |
| Median / p90 absolute gap | **2.00pp / 4.00pp** |
| Mean signed gap (positive = PM cheaper) | **+2.40pp** |
| Mean absolute raw ask gap (before Kalshi fee) | 2.14pp |
| Mean absolute mid gap | 1.89pp |
| PM cheaper / Kalshi cheaper share | **87.2% / 9.2%** |
| Mid gap within 1c / 2c | 68.5% / 85.8% |
| Mean Kalshi taker fee | 1.51pp |
| Mean round-trip cost / edge (n=4,103) | **1.0126 / −1.26pp** |
| Round-trip cost `<1` / `<=0.99` | **9.24% / 7.63%** |

Fee drag is material: Kalshi's exact taker fee flips which venue is cheaper on **19.5%** of all rows (33.7% in the test split).

**By sport**

| Sport | rows / events / dates | mean abs gap | mean signed ask gap | round-trip `<1` |
|---|---:|---:|---:|---:|
| NBA | 416 / 5 / 1 | 3.55pp | +2.26pp | 19.2% |
| NFL | 1,096 / 14 / 2 | 3.45pp | +3.09pp | 10.7% |
| NHL | 3,850 / 33 / 5 | 2.73pp | +2.22pp | 7.6% |

**By price band (all dates)**

| Band | rows | mean abs gap | mean signed ask gap | round-trip `<1` |
|---|---:|---:|---:|---:|
| 00–20 | 1,349 | 1.74pp | +0.94pp | 10.4% |
| 20–40 | 827 | 2.66pp | +1.77pp | 10.1% |
| 40–60 | 1,184 | **4.85pp** | +4.22pp | 9.6% |
| 60–80 | 871 | 2.70pp | +2.54pp | 7.2% |
| 80–100 | 1,131 | 2.75pp | +2.60pp | 8.5% |

**By phase (minutes from tip)**

| Phase | rows | mean abs gap | mean signed ask gap | round-trip `<1` |
|---|---:|---:|---:|---:|
| pregame (`<0m`) | 18 | 2.22pp | +2.22pp | 0.0% |
| 0–60m | 1,591 | 2.11pp | +1.78pp | 9.0% |
| 60–120m | 2,123 | 2.06pp | +1.63pp | 6.2% |
| **120m+** | **1,630** | **4.91pp** | **+4.02pp** | **13.0%** |

- **Late-in-game test (`>=90m` vs earlier, test split):** mean |fee-adjusted ask gap| difference **+1.70pp** (event-clustered 95% CI `[+0.20,+3.80]pp`, p=0.020; date-cluster CI `[+0.90,+2.74]pp`, p=0.002). Train split confirms: **+1.20pp** (`[+0.16,+2.29]pp`, p=0.022).
- Fresh-PM-only sensitivity (`pm_ask_age<=120s`): late difference **+1.84pp** (n=2,806), so the late widening is not merely a stale-PM artifact. Restricting to rows with both PM ask and bid gives **+1.53pp**.
- **Thin proxy (`pm_ask_age>120s`):** mean abs gap 2.75pp vs fresh 2.99pp; test diff **−0.28pp** (event CI `[-1.02,+0.75]pp`, p=0.476) — no evidence that stale-PM windows widen the gap. Raw PM trade-count/volume terciles are confounded by in-game activity (mean abs gap rises from ~1.98pp in lowest trade-count tercile to ~4.46pp in highest) and are not a clean depth proxy.
- 33 sport × band × phase cells with `n>=20` are in the JSON; the 40–60 late-game NBA cell is tiny (n=26) and noisy (22pp mean abs) and should not be used as a standalone finding.

### 2. Lead-lag: Kalshi vs Polymarket

Test split (34 events, 3 dates), changes of at least 1c, clustered by event:

| Signal | n rows | hit rate (95% CI) | mean signed forward drift (95% CI) | p |
|---|---:|---:|---:|---:|
| Kalshi move → PM next 1 min | 1,033 | **69.9%** `[66.9,73.2]` | **+1.61pp** `[+1.16,+2.11]` | 0.002 |
| Kalshi move → PM next 3 min | 1,208 | **66.0%** `[63.7,68.3]` | **+1.45pp** `[+0.92,+2.00]` | 0.002 |
| Kalshi move → PM next 5 min | 1,236 | 63.8% `[61.2,66.4]` | +1.88pp `[+1.16,+2.70]` | 0.002 |
| PM move → Kalshi next 1 min | 736 | 53.8% `[49.7,57.8]` | −0.55pp `[−1.75,+0.33]` | drift 0.302 |
| PM move → Kalshi next 3 min | 833 | 55.1% `[50.9,59.4]` | −0.51pp `[−1.98,+0.61]` | drift 0.446 |
| PM move → Kalshi next 5 min | 888 | 56.6% `[52.8,60.5]` | +0.12pp `[−0.95,+1.19]` | drift 0.871 |

- **Kalshi clearly leads Polymarket.** 3-minute Kalshi→PM hit rate 0.660 vs placebo mean 0.539 / p95 0.564 (one-sided empirical p=0.005, 200 circular time-shift reps). PM→Kalshi 3-minute hit 0.551 vs placebo mean 0.538 / p95 0.563 (one-sided p=0.249).
- Granger-style VAR(1), test: PM next change on lagged Kalshi change beta `[0.063, CI 0.022..0.298]` p=0.002; Kalshi next change on lagged PM change beta `[0.492, CI −0.162..0.688]` p=0.675. Contemporaneous CCF 0.380; lag-1 CCF 0.139 in the Kalshi→PM direction.
- **Tradability caveat:** the positive drift is measured on PM mid, not executable PM ask. PM ask-side/bid-side proxy spread is mean 1.23pp / median 1.00pp, leaving roughly 0.2–0.4pp gross over the mean proxy spread before slippage, latency, and the absence of a live PM book; the PM ask/bid proxies are last trades with 573 negative-spread rows from asynchronous prints. No executable ROI claim is possible from these inputs.

### 3. Cross-venue mid and Brier / log-loss

Test split all minutes: 3,836 rows / 34 events / 3 dates (train 2,108 rows / 18 events). Logistic recalibration on logit(ask), beta fit on train.

| Model | Brier | Log-loss |
|---|---:|---:|
| Raw Kalshi ask | 0.14804 | 0.48063 |
| Raw Kalshi/PM cross-venue mid | 0.14277 | 0.43277 |
| Raw ask-only recalibrated | 0.15647 | 0.49314 |
| Recalibrated ask + cross-venue mid | 0.14606 | 0.44435 |

- **Raw cross-mid vs raw ask:** ΔBrier **−0.00527** (event CI `[-0.01450,+0.00135]`, p=0.122; date CI includes 0, p=0.302); Δlog-loss **−0.04786** (event p=0.046; date p=0.304). Not robust.
- **Recal ask+xmid vs recal ask:** ΔBrier **−0.01041** (event CI `[-0.01754,-0.00330]`, p=0.010; date p=0.002); Δlog-loss **−0.04879** (event p=0.004; date p=0.002); BH q=0.0233, Holm p=0.0400. Caveat: this compares two recalibrated models, both worse than raw ask, on only 18 train events / 3 test dates; it does not show a deployable calibration edge over raw ask.
- Event checkpoints (test n=102 rows / 34 events): recal ask+xmid ΔBrier −0.0755 (event p=0.002), but tiny sample; treat as directional only.

### 4. Multiplicity ledger (primary tests)

| Test | raw p (max event/date where applicable) | BH q | Holm p |
|---|---:|---:|---:|
| Spread late in-game | 0.0200 | 0.0250 | 0.0420 |
| Spread stale PM | 0.4815 | 0.4815 | 0.4815 |
| Kalshi→PM hit h=3 | 0.0020 | 0.0100 | 0.0100 |
| PM→Kalshi hit h=3 | 0.0140 | 0.0233 | 0.0420 |
| Brier recal ask+xmid vs recal ask | 0.0100 | 0.0233 | 0.0400 |

The late-spread and lead-lag statistical signals survive BH/Holm; the economic/execution gate does not.

### 5. Dec-2026 F3 Kalshi-only audit (coverage gate PASS; no PM join)

- Panel: 520,252 rows / 32,215 tickers / 973 games / 22 ET dates (2026-12-03..2026-12-27); gate `>=15 dates and >=23k legs` = **True**.
- Kalshi spread summary: mean 2.05pp, median 2.00pp; mean fee 1.45pp; mean effective round-trip cost **1.0494** / edge **−4.94pp**; positive edge rows **0.0%**.
- Spread widens far from tip and in low-volume buckets: near-tip `<1h` 1.85pp (n=61,116) vs far `>12h` 2.97pp (n=80,886); low volume 2.48pp vs mid 1.84pp vs high 1.60pp.
- By band: 00–20 2.22pp; 20–40 1.88pp; 40–60 1.68pp; 60–80 1.85pp; 80–100 2.05pp.
- This confirms the Kalshi-only fee/spread drag but cannot answer the cross-venue spread/lead-lag question for Dec-2026 because no local Dec-2026 PM tape exists.

### 6. Tabularium public benchmark (external, descriptive only)

Public MIT `tabularium-examples` answer CSVs (not live order books): 49 games, **1,611 arbitrage openings**; median half-gone **50ms** (1053/1611 lasted <0.1s; 444 lasted 0.1–1s; 109 lasted 1–10s; 5 lasted >10s). Venue cost per $100 payout: Polymarket `$103.20`, Kalshi `$103.96`; best-price share: Polymarket 17.8% vs Kalshi 6.7%. Same-game Brier scores were essentially identical across venues (NFL 0.212/0.212; NBA 0.202/0.202; NHL 0.240/0.239; CFB 0.164/0.164). Order-book API was 401 without a key, so live book sanity-check remains unavailable.

## Verdict rationale

**NO EDGE.** The local analysis rejects a simple "free lag" story: Kalshi leads Polymarket in both directional hit rates and VAR/Granger tests, and late-in-game spreads are wider, but the fee-adjusted executable economics fail. Mean round-trip cost is above 1 (`edge −1.26pp`), only 9.2% of last-trade proxy rows show `<1` cost and those are inconsistent with asynchronous last-trade ask/bid proxies; the Kalshi→PM 3-minute drift (`+1.45pp` mid) is within the PM spread proxy and not an executable ask-book edge; raw cross-mid Brier improvement is not significant; and the Dec-2026 Kalshi-only arm has 0% positive round-trip edge. A live/Tabularium-book or Dec-2026 cross-venue confirmation is impossible with available local read-only inputs, so this is a **NO EDGE** with an explicit **coverage/execution caveat**, not a deployable fix.

## Limitations / next branches

- No Tabularium order-book snapshots (401 without key) and no local Dec-2026 Polymarket tape; the required live-book and Dec-2026 cross-venue joins remain open.
- PM prices are last-trade proxies, not quoted bid/ask; asynchronous prints create invalid negative spreads. Revisit only with timestamped PM L2/order-book snapshots and Kalshi order books.
- Only 5/14/33 events per NBA/NFL/NHL and 3 test dates; event/date CIs are wide and multiple specifications were inspected. The Brier recal comparison has 18 train events.
- Next: (1) acquire licensed/authorized Tabularium order-book files for a >=15-date chronological panel; (2) test live PM ask + Kalshi ask round-trip with queue/latency and fee-aware execution; (3) require positive executable ROI after spreads/fees and a pre-registered single signal before any deployment.

## Artifacts and hygiene

- Script: `research/freebuff_runs/scout003_gh033.py` — Agent37 batch `899b898abd674082ba1d50f5f8ba6594`, succeeded (~34s, estimated cost $0.00163), 8GB memory.
- Metrics: `research/freebuff_runs/gh033_scout_003.json`; Agent37 result copy `research/freebuff_runs/gh033_work/agent37_out2/000/output/result.json`.
- This report: `research/freebuff_runs/gh033_scout_003.md`.
- Compact inputs kept in `research/freebuff_runs/gh033_work/input/` (~8.5MB); no `_preds.csv` kept; no tracked report overwritten; no SQLite written; no bets/APIs/secrets; no git commit/push.
