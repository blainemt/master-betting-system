# 00_FBQ-SPORTSBOOK_PRICING_ENGINE_REVERSE_ENG — Final Report

**Study:** Reverse-Engineer & Continuously Monitor Sportsbook / Kalshi RFQ Pricing Engines  
**Owners:** Kai (Execution, RFQ & Cash-Out), Devon (Alpha/Sim), Maya (Audit), Nadia (Intel/Scanner)  
**Date:** 2026-12-28 (UTC)  
**Scope:** Research and monitoring only. Zero live bets, zero trading APIs, zero edits to live code, no credentials read, no git commit/push.

## Deliverables and path note

The task brief names `research/rfq_monitor/...`, but the hard rule for this run requires **all new files under `research/freebuff_runs/`**. All deliverables therefore live under `research/freebuff_runs/`:

- `research/freebuff_runs/00_FBQ-SPORTSBOOK_PRICING_ENGINE_REVERSE_ENG_REPORT.md` — this report
- `research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py` — zero-Grok drift monitor
- `research/freebuff_runs/rfq_monitor/PRICING_DRIFT_REPORT.md` — latest monitor output (Morning Brief feed)
- `research/freebuff_runs/rfq_monitor/SPORTSBOOK_ARCHITECTURE_PLAYBOOK.md` — odds-feed supply chain, risk-desk mechanics, parlay/SGP margin architecture playbook
- `research/freebuff_runs/rfq_monitor/drift_metrics_history.json` — rolling monitor baseline
- `research/freebuff_runs/fbq_pe_target1_alt_extrapolation.py/.json/.md` — Target 1
- `research/freebuff_runs/fbq_pe_target2_rfq_haircut.py/.json/.md` — Target 2
- `research/freebuff_runs/fbq_pe_target3_repricing_lag.py/.json/.md` — Target 3
- `research/freebuff_runs/fbq_pe_target4_period_scaling.py/.json/.md` — Target 4
- `research/freebuff_runs/fbq_pe_common.py` — shared helpers

To activate the exact path expected by Blaine's Morning Brief, copy `research/freebuff_runs/rfq_monitor/` to `research/rfq_monitor/` (the monitor discovers the repo root itself and runs unchanged from either location). No git-tracked report was overwritten; all files above are new and untracked. No prediction CSV/parquet dumps were created.

---

## 1. Target 1 — Alt-Line Extrapolation Shortcuts

**Question:** Which parametric families (Normal, Poisson, NegBin, LogNormal) do books/Kalshi use to extrapolate 85–95%+ alt tails from the main line, and where are the tail residuals?

**Inputs / coverage**
- `sharp_event_odds.parquet`, `kind='close'` (Dec 15–27 2026; 806,918 close rows)
- Game-total alt rungs: 76,117 rungs, 3,207 events/groups
- Player prop alt rungs: 334,852 usable rungs (Over-only); sportsbook main pairs 66,177
- Kalshi prop final pregame quotes: 30,801 tickers, 17,526 with settled result, 20 dates
- Matched empirical player alt rows: 292,807 rows over 60,326 unique event/player/market/point groups (NBA 256 box games, NHL 492 box games)

**Family fit results** (fit near main line 0.20 ≤ q ≤ 0.80; tail MAE measured on rungs with q ≥ 0.85 or q ≤ 0.15; bias = book tail − model tail):

| Source | Family | Groups best-fit | Tail MAE (pp) | Mean tail bias (pp) |
|---|---|---:|---:|---:|
| Sportsbook game totals/spreads | Normal | 87 / 996 | 10.47 | +2.09 |
| Sportsbook game totals/spreads | Poisson | 302 / 996 | 18.09 | +4.82 |
| **Sportsbook game totals/spreads** | **NegBin** | **607 / 996** | **7.95** | **+4.27** |
| Sportsbook game totals/spreads | LogNormal | 0 / 996 | 24.57 | +23.09 |
| Sportsbook player props | Normal | 5,507 / 42,523 | 5.91 | −0.11 |
| **Sportsbook player props** | **Poisson** | **21,812 / 42,523** | **5.00** | **−4.81** |
| Sportsbook player props | NegBin | 10,915 / 42,498 | 7.28 | +3.71 |
| Sportsbook player props | LogNormal | 4,289 / 42,523 | 13.84 | +11.19 |
| Kalshi player props | Normal | 605 / 5,394 | 5.99 | −1.12 |
| **Kalshi player props** | **Poisson** | **3,618 / 5,394** | **3.67** | **−1.93** |
| Kalshi player props | NegBin | 801 / 5,394 | 9.15 | +5.15 |
| Kalshi player props | LogNormal | 370 / 5,394 | 10.55 | +6.03 |

**Empirical tail calibration** (realized tail hit rate − de-vigged book-implied tail probability, in pp; equal weight per unique event/player/market/point group):

| Bucket | Sportsbook player over-floor (n, days) | Sportsbook player under-ceiling (n, days) | Kalshi props YES floor (n, dates) | Kalshi props NO ceiling (n, dates) |
|---|---:|---:|---:|---:|
| 80–85% | +0.73pp (2,384; 11) | +3.04pp (3,576; 11) | — | — |
| 85–90% | +1.55pp (2,971; 11) | **+4.30pp** (4,915; 11) | **+2.02pp** (1,138; 18) | +0.24pp (2,355; 19) |
| 90–95% | +2.28pp (1,604; 11) | +3.49pp (9,276; 11) | −0.64pp (782; 18) | +0.52pp (2,529; 19) |
| 95–98% | — | +2.46pp (10,980; 11) | +0.08pp (101; 18) | −0.31pp (915; 19) |
| 98–100% | — | +1.23pp (467; 11) | — | +1.97pp (37; 11) |
| 50–80% (mid) | — | −0.58pp (10,823; 11) | +1.23pp (6,501; 19) | — |

**Verdict**
- Kalshi and sportsbook player props are best described by a **Poisson count shortcut** near the main line; sportsbook game totals are best described by **NegBin** (Normal second). LogNormal is poor for every family.
- The book tail curve is systematically **thinner than realized tails** at high-probability player-prop ceilings/floors (0.7–4.3pp), largest on 85–95% under-ceilings and 90–95% over-floors. Kalshi tails are closer at 90–95% but still show +2.0pp at 85–90% YES floors and +2.0pp at 98–100% NO ceilings.
- **Guardrail:** tail residuals use de-vigged book probabilities (not executable asks) and are **not** an ROI/EDGE claim. They identify structural mis-calibration candidates that must be re-tested with real-vig asks, real limits, and frozen evaluation.

**Caveats:** close-snapshot window is limited to Dec 15–27 2026; sportsbook player alternates are Over-only; empirical matching uses ET slate dates and equal-weights each unique event/player/market/point group across books (median book probability), so book-specific residual differences are not claimed here; some high-prob cells are dominated by deep rungs of a few players.

---

## 2. Target 2 — Kalshi RFQ Correlation-Haircut Model

**Question:** How do RFQ makers discount multi-leg payouts by leg count, same-game vs cross-game, sport, prop type, and `*PROT` flag?

**Inputs / coverage** (real receipts in `data/real_bets/**/*.json`; real leg side asks only):
- 567 JSON receipts; 409 combo docs; **245 usable real fills** after drops: missing price/ask 154, duplicate 1, bad day 3, Nov 28–29 excluded 6
- 17 days: 2026-10-28 .. 2026-12-27; K = 2..129; 80 PROT fills
- Definition: `y = ln(p_fill / Π real leg side ask)`; `retention = exp(y)`; positive y = fill price above product of real single-leg asks.

**Main regression (M3_full, R² = 0.322, n = 245, day-cluster p-values):**

| Term | β | HC1 p | Day-cluster p |
|---|---:|---:|---:|
| intercept | −2.452 | 2.8e-6 | 0.0028 |
| logK | **+0.627** | 8.6e-8 | **0.0009** |
| same_game_pair_share | **+1.797** | 0.0006 | **0.0200** |
| cross_sport_pair_share | **+0.642** | 3.2e-5 | **0.0159** |
| log_mean_ask | **−2.841** | 2.9e-7 | **0.0077** |
| is_prot | +0.082 | 0.397 | 0.452 (n.s.) |
| prop_share | +0.013 | 0.920 | 0.954 (n.s.) |
| same_team_pair_share | −2.353 | 0.014 | 0.131 (n.s.) |

**Stratified effective multiplier / haircut:**

| Slice | n | Median K | Median y | Mean y | Median retention | Mean same-game pair share |
|---|---:|---:|---:|---:|---:|---:|
| K 2–10 | 11 | 8 | −0.007 | +0.021 | 0.993 | 0.151 |
| K 11–25 | 66 | 19 | +0.332 | +0.370 | 1.394 | 0.110 |
| K 26–50 | 104 | 37 | +0.368 | +0.548 | 1.445 | 0.156 |
| K 51–80 | 44 | 61 | +0.413 | +0.562 | 1.511 | 0.091 |
| K 81+ | 20 | 101 | +1.122 | +1.434 | 3.080 | 0.111 |
| PROT | 80 | 49.5 | +0.471 | +0.695 | 1.603 | 0.146 |
| non-PROT | 165 | 32 | +0.335 | +0.482 | 1.398 | 0.119 |
| CBB | 18 | 31.5 | +0.077 | +0.154 | 1.082 | 0.019 |
| NBA | 144 | 38.5 | +0.318 | +0.542 | 1.374 | 0.159 |
| NHL | 43 | 22 | +0.604 | +0.808 | 1.829 | 0.078 |
| NFL | 6 | 45 | +0.667 | +0.605 | 1.952 | 0.272 |

Per-leg ratio `exp(y/K)` is ~1.01 in every K bucket: the drag compounds almost geometrically with K. Median retention rises from ~0.99 (2–10 legs) to ~3.08 (81+ legs).

**Settled-outcome check:** 203 settled matched fills; 3 hits = 1.48% realized hit rate vs mean fill price 2.99% (median 0.78%). This says selected longshot tickets were priced above realized frequency (maker premium / adverse selection); **no ROI/EDGE claim**.

**Verdict**
- Kalshi RFQ makers price multi-leg tickets with a **leg-count compounding multiplier** plus a large **same-game correlation haircut**; cross-sport share and low leg ask level also carry positive drag. `*PROT` has no significant incremental conditional effect once K and leg ask are controlled — the raw PROT premium is a mix effect from long, high-probability floor stacks (mean K 57.2 vs 33.3; mean leg ask 0.898 vs 0.834).
- No pure same-game tickets in the sample (same-game pair share mean 0.126); results are about partial same-game mixtures.

**Caveats:** receipt sample is strategy-selected and only 17 days; K=2–10 bucket has n=11; some sport buckets small (NFL n=6); tickets are not a random sample of all RFQ flow; maker fill simulation was not run because no maker-priced ROI claim is made.

---

## 3. Target 3 — Originator-to-Follower Repricing Lag

**Question:** Which originators move first on injury/goalie/lineup news, and how long do Kalshi/retail books lag?

**Inputs / coverage**
- `book_game_snapshots_dec.parquet` h2h no-vig plus Kalshi NBA game-line quotes matched by team codes with ±25-min tip tolerance
- **400 shocks / 287 events / 5 sports** (NBA 134, NCAAB 114, NCAAF 33, NFL 35, NHL 84); median shock size 2.91pp; 127 events matched to Kalshi; 100 matched Kalshi shocks
- Snapshot resolution: median gap 30 min (p25 30, p75 60); 9,849 book response opportunities, 7,554 moved

**Group response table** (shock = originator consensus median q change ≥2pp between consecutive snapshots; first post-shock snapshot capture; full90 = ≥90% of shock repriced):

| Group | n obs | % moved | Mean lag (min) | Mean capture at first post-shock snapshot | % fully repriced (full90) | Mean step90 | 6h abs residual vs post-shock consensus (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Originator | 1,173 | 94.1% | 2.6 | **0.977** | **76.1%** | 0.233 | **0.92** |
| Sharp follower | 1,160 | 85.7% | 4.0 | 0.876 | 64.3% | 0.267 | 1.09 |
| US retail | 2,795 | 74.9% | 5.3 | 0.737 | 52.2% | 0.498 | 1.63 |
| International retail | 4,621 | 71.4% | 9.7 | 0.683 | 49.8% | 0.567 | 1.99 |
| Kalshi (NBA mid) | 100 | 63.0% | grid artifact | 0.579 | 47.0% | 7.28 | 1.50 |

**Kalshi vs originator:** 63 matched NBA shocks where Kalshi moved; median Kalshi−originator lag = −25.6 min. This is a **snapshot-grid artifact** (Kalshi timestamps fall between book snapshots; book detection gap 30–60 min), not evidence that Kalshi leads sharp books. Kalshi capture 0.579 and residual 1.50pp are the reliable metrics.

**Injury/news subsample:** 68 news-flagged shocks vs 262 non-news; median US-retail lag 0 min in both; mean lag +1.91 min (news) vs −0.55 min (non-news). Median lag is 0 for most books because snapshots share a common grid; rely on capture/full90/residual metrics.

**Verdict**
- Originators move first and completely (97.7% capture, 76.1% full90, 0.92pp residual). US retail is the next tier but **partially** adjusts at the same snapshot (73.7% capture, 52.2% full90, 1.63pp residual); international retail lags more (68.3% capture, 49.8% full90, 1.99pp residual); Kalshi shows weakest first-snapshot capture (57.9%) and 1.50pp residual.
- The exploitable lag is in **completeness of repricing** (partial adjustment and residual persistence), not in multi-hour stale quotes.

**Caveats:** book snapshots cannot resolve sub-30-min latency; Kalshi quote timestamps differ in cadence; Dabble quote history absent from allowed inputs (documented gap); injury/goalie/lineup news flags are a rough proxy.

---

## 4. Target 4 — 1Q / 1H Fractional Scaling Shortcuts

**Question:** Do books derive 1Q/1H lines with crude constant fractions of full-game lines instead of true period-specific distributions?

**Inputs / coverage**
- Period Kalshi snapshots: 80,002 rows, 28 period series + `mk_*.json` settlements; full-game `kalshi_pregame_snapshots.parquet` (NBA 131 events, NHL 144 events)
- Empirical 2026-27 NBA games: 344 games (Oct 20–Dec 26), quarter linescores from `data/raw/nba_v2/summary/*.json`

**Ratio tests: Kalshi period main line / full-game main line:**

| Test | n games | Period mean | Full mean | Ratio mean | Ratio median | Ratio SD | Ratio p10–p90 | OLS slope | OLS resid SD | Pearson r | % within 2pp of simple fraction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| KXNBA1QTOTAL | 131 | 56.30 | 223.20 | **0.252** | 0.254 | 0.007 | 0.243–0.261 | 0.173 | 1.56 | 0.630 | 100.0% of 0.25 |
| KXNBA1HTOTAL | 131 | 112.12 | 223.20 | **0.502** | 0.510 | 0.014 | 0.485–0.518 | 0.350 | 2.86 | 0.669 | 93.9% of 0.50 |
| KXNBA1QSPREAD | 131 | 2.01 | 5.68 | 0.472 | 0.333 | 0.270 | 0.231–1.000 | 0.214 | 0.544 | 0.816 | 11.5% (discrete line rounding) |
| KXNBA1HSPREAD | 131 | 3.16 | 5.68 | 0.608 | 0.586 | 0.211 | 0.333–1.000 | 0.533 | 0.757 | 0.930 | 0.0% (discrete line rounding) |
| KXNHL1PTOTAL | 144 | 1.50 | 6.22 | **0.242** | 0.231 | 0.019 | 0.231–0.273 | 0.000 | 0.00 | n/a | n/a (line nearly always 1.5) |
| KXNHL1PSPREAD | 144 | 1.50 | 1.52 | 0.992 | 1.000 | 0.057 | 1.000–1.000 | 0.000 | 0.00 | n/a | n/a (fixed 1.5) |

**Empirical 2026-27 NBA ratios (n = 344 games):**

| Ratio | n | Mean | Median | SD | OLS slope | OLS resid SD | Pearson r |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1Q total / full total | 344 | **0.249** | 0.247 | **0.033** | 0.198 | 7.27 | 0.448 |
| 1H total / full total | 344 | **0.500** | 0.502 | **0.039** | 0.416 | 8.67 | 0.662 |
| 1Q spread / full spread (abs) | 344 | 1.041 | 0.545 | 1.599 | — | — | — |
| 1H spread / full spread (abs) | 344 | 1.166 | 0.718 | 1.808 | — | — | — |
| 1H / 1Q total | 344 | 2.033 | 2.019 | 0.216 | — | — | — |

**Period tail calibration highlights** (realized − book-implied, pp):

| Series | Side | Bucket | n | Realized − book |
|---|---|---|---:|---:|
| KXNBA1HTOTAL | no_ceiling | 85–90 | 456 | +1.4pp |
| KXNBA1HTOTAL | no_ceiling | 90–95 | 578 | +1.6pp |
| KXNBA1HTOTAL | no_ceiling | 95–98 | 96 | +1.3pp |
| KXNBA1HTEAMTOTAL | yes_floor | 85–90 | 619 | +2.7pp |
| KXNBA1HTEAMTOTAL | yes_floor | 90–95 | 201 | +2.9pp |
| KXNBA1HTEAMTOTAL | no_ceiling | 90–95 | 293 | +2.3pp |
| KXNBA1QTOTAL | no_ceiling | 85–90 | 319 | +4.3pp |
| KXNBA1HSPREAD | no_ceiling | 95–98 | 581 | −2.8pp |
| KXNBA1Q | no_ceiling | 90–95 | 52 | −2.0pp |
| KXNHL3PTOTAL | yes_floor | 85–90 | 41 | +5.9pp |

**Verdict**
- Kalshi NBA 1Q/1H totals are **near-constant fractions of the full-game line**: 1Q ≈ 0.252 × full (SD 0.007), 1H ≈ 0.502 × full (SD 0.014). The per-game scaling slope is compressed (0.173 vs 0.25; 0.350 vs 0.50), meaning the line is anchored to a near-fixed fraction of the average total with only partial game-specific adjustment. Realized ratios vary 4.7×/2.8× more (SD 0.033 / 0.039), so the book suppresses true period variance.
- Kalshi NHL 1P total and spread are essentially **fixed at 1.5** regardless of full-game total (slope 0; full mean 6.22 goals), the crudest constant-line shortcut in the sample.
- Period-market tails show fatter realized tails on NBA 1H totals/team totals (+1.3 to +2.9pp) and 1Q totals ceilings (+4.3pp at 85–90%), while 1H spreads are thinner at 95–98% (−2.8pp).

**Caveats:** period main line is the strike with mid closest to 0.5 at a single recorded snapshot per ticker; full-game line is the closest-to-0.5 strike at the last pregame snapshot; spread lines are discrete (0.5/1.0 rounding), making NBA spread ratio SD noisy; period settlement joins use `mk_*.json`; no ROI/EDGE claim. (An earlier run had a full-game snapshot_id selection bug; fixed and re-run — the numbers above are from the fixed run.)

---

## 5. Continuous Pricing-Drift Monitor

**File:** `research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py`  
**Run:** `python3 research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py`  
**First-run result:** status **OK**, no alerts; 245 usable fills; 1 history snapshot; runtime ~0.2s; stdlib only, no DBs/APIs/Grok.

**What it tracks**
1. **RFQ effective multiplier / haircut** recomputed from real receipts by K bucket, PROT, same-game pair-share buckets / all-same-game, sport, and prop mix: n, median/mean y, median retention, per-leg ratio, median K.
2. **Alt-rung tail mispricing residuals** from Target-1 JSON: tail MAE/bias by source/family and empirical calibration residuals by side/bucket.
3. **Repricing lag** from Target-3 JSON: originator/sharp-follower/US-retail/intl-retail/Kalshi capture, full90, residual, and Kalshi-minus-originator lag.
4. **Coverage/freshness:** receipt file count, fill day range, study JSON presence; alerts if latest fill day >3 days old.

**Alert thresholds vs rolling baseline (median of previous up to 7 runs):**
- RFQ |Δ median y| ≥ 0.15 log units or |relative Δ median retention| ≥ 25%
- Alt tail |Δ| ≥ 2.0pp
- Lag |Δ full90 lag| ≥ 30 min, |Δ capture| ≥ 0.10, or |Δ residual| ≥ 0.50pp
- Data freshness > 3 days or missing study JSON

**Outputs:** `rfq_monitor/PRICING_DRIFT_REPORT.md` (status, alert list, tables with current vs baseline vs delta, coverage, threshold-to-pod-action table) and `rfq_monitor/drift_metrics_history.json`. The report is written for Blaine's 8:00 AM PT Morning Brief; copy directory to `research/rfq_monitor/` if that exact path is required.

---

## 6. Sportsbook Architecture Playbook

**File:** `research/freebuff_runs/rfq_monitor/SPORTSBOOK_ARCHITECTURE_PLAYBOOK.md`

Covers:
- **Odds-feed supply chain:** tiered engine map (sharp originators -> sharp followers -> US retail -> international retail -> Kalshi RFQ -> feed vendors like Sportradar/Genius/Kambi/Swish/Angstrom labeled as industry background), our measured capture/residual table, blueprint for inferring shared engines from cross-book lag clustering and alt-curve residual correlation, Kalshi RFQ maker fingerprint, and feed-chain operating rules.
- **Risk-desk & liability mechanics:** public-bias shading, alt-rung exposure caps, empirical tail table vs book-implied probabilities, Kalshi maker inventory/skew and mix-adjusted PROT interpretation, operational rulebook per situation.
- **Parlay & SGP margin architecture:** retail SGP vs Kalshi MVE RFQ vs Dabble fixed-multiplier table (all-in 2=3x, 3=6x, 4=10x, 5=20x, 6=40x, 7=80x, 8=150x, 9=275x, 10=500x, 11=1000x, 12=1500x; hedge tables 13–16 legs; max 16 legs; one stat per player; void reduces leg count), where vig hides, actionable pricing rules, and drift-monitor thresholds/actions.

---

## 7. Validation guardrails and safety compliance

- **No synthetic-ask ROI/EDGE claims:** all RFQ analysis uses real fill receipts with real leg side asks (`side_ask/ask/yes_ask`); no translated fair/zero-vig rows used for ROI; no maker-priced ROI/EDGE claim made (no maker fill simulator needed).
- **ET slate dates & coverage:** empirical player-alt matching converts box timestamps to America/New_York ET game dates; Kalshi props cover 20 dates and 17,526 settled quote rows; book closes cover Dec 15–27 2026; no single-date real_kalshi_combos-only claims.
- **Read-only data:** only derived parquet/JSON/receipt files used; protected DBs (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, WAL/SHM) were not opened; no credential files read.
- **No-overwrite:** all report/script/JSON outputs are new untracked files under `research/freebuff_runs/`; `git ls-files --error-unmatch` confirmed none were tracked before creation. No git commit/push.
- **Compute:** all scripts are lightweight and ran locally in seconds (Target 1 ~177s due to 48k group fits); no heavy offload needed; no large prediction dumps created (only compact JSON/markdown/scripts).
- **No live bets, no trading APIs, no live code/process edits.**

## 8. Limitations and next steps

1. **Snapshot resolution (~30–60 min):** cannot measure sub-30-min lead-lag; use dense Kalshi quote log/orderbook or increase book snapshot cadence.
2. **Dabble lag gap:** no Dabble quote time series in allowed inputs; the playbook treats Dabble fixed multipliers from `data/dabble_payouts.json` structurally, not empirically.
3. **RFQ sample size:** 245 fills over 17 days, strategy-selected; refresh monitor daily as receipts accumulate; re-run Target-2 regression monthly / after 50+ new fills.
4. **Tail residuals are de-vigged, not executable:** convert candidate tail mis-calibrations into a gated, real-ask frozen evaluation before any pod treats them as value.
5. **Spread/period line rounding:** period spread ratio tests are noisy from discrete 0.5/1.0 lines; focus on period totals and 1H team totals.
6. **Playbook industry tags [B]:** vendor/feed claims must be re-verified with primary sources or our own shared-engine clustering before operational use.
