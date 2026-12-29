# SL-2 Web Research Scout 138 / 139 / 141 — Exps 117, 118, 119

Paper only, exploratory/unregistered, no builder/placer change, no RFQs, no push. Next free numbers were 117–119 (115–116 taken). Idea 140 (CFB) was skipped (low priority, not trivial). IDEA-154-style RFQs were not in scope.

Generated Wednesday, December 2, 2026, ~6:08–6:18 AM PT (America/Los_Angeles).

## Exp 117 — Scout 138 (Bartlett & O'Hara SSRN 6615739)

Hypothesis (not shown for sports): one-sided flow predicts maker losses. Planned test: compare CLV on resting fills when pre-post trade flow was lopsided vs balanced.

**Counts (union of the three known fill files, by fill_id; no recursive data/ or \*.db grep):**

| file | n | taker | maker | combo | combo maker |
|---|---:|---:|---:|---:|---:|
| research/risk/raw/fills.json | 296 | 294 | 2 | 290 | 0 |
| research/risk/raw_live/fills.json | 302 | 300 | 2 | 296 | 0 |
| research/risk/raw_historical/hist_fills.json | 530 | 530 | 0 | 510 | 0 |
| **union** | **828** | **826** | **2** | **802** | **0** |

Matches Exp 111 exactly (826/828 taker, 2 maker, 0 combo maker). The two maker fills are both single-leg NFL rec-yards NO on 2026-11-25 PT: Kelce 20+ (`072a5cce-afe1-b428-4e40-66fc0e6b272b`, 1.00 ct, yes 0.81) and Kraft 15+ (`072a5cab-21f1-b5c7-0120-c85306fd40ac`, 0.11 ct, yes 0.85). Neither is on a barred Nov 28–29 night.

**IDEA-56 (maker arm):** date_min=2026-11-25, date_max=2026-11-25, n_days=1, n_games=2, **TOO SHORT**.

**Verdict: UNSCOREABLE, high confidence.** n_maker=2 is too small to split lopsided vs balanced flow or to compute post-fill CLV. No CLV and no flow statistic was computed. Nothing was fabricated.

## Exp 118 — Scout 139 (Curtin SSRN 7115858)

### (a) Demo-environment prices

Scanned 6,873 source/config files under `research/` and `scripts/` (extensions `.py .sh .js .ts .yml .yaml .toml .cfg .ini .env*`; skipped `*.db*` and files >8 MB; no recursive data/ walk as a grep). Demo Kalshi hosts (`external-api.demo.kalshi.co`, `demo-api.kalshi.co`) appear in **12 line-hits** in three paths:

- `research/self_loop/round_2/official_openapi.yaml` lines 12 and 14 — official OpenAPI server list (not a script BASE URL).
- `research/college_pregame_2026-11-28/codex.log` — reprints of that same OpenAPI servers list.
- `research/strategy_lab/exp118_scout139_fee_vs_freeride.py` — this experiment's own scanner needles (not a client).

**Script base-URL assignments pointing at a demo host: 0. backtests_use_demo_prices: false.** Part (a) verdict: **NO_DEMO_PRICES_IN_BACKTESTS**, high confidence. Production research scripts use `https://api.elections.kalshi.com/trade-api/v2`.

### (b) YES-vs-NO and longshot, fee-free vs fee-included

Source: lpe2_load / exp43_cache S-2h NBA+NHL prop sides, both sides, binary settled legs (Exp 99/103 style). Fee = `0.07 * C * P * (1-P)` with C=1, P=ask (June 2026 schedule; **not** a flat 7%). EV_free = y − a; EV_fee = y − a − fee. Per-$1 ROI_free = y/a − 1; ROI_fee = y/(a+fee) − 1. CIs are game-clustered percentile bootstrap, B=2000, seed 118. 2026-11-26 is absent from this cache (21 of 22 Nov 6–27 calendar days).

**IDEA-56 primary (Nov 6–27, used for the verdict):** date_min=2026-11-06, date_max=2026-11-27, n_days=21, n_games=311, **not TOO SHORT**.

**Barred Nov 28–29 (descriptive only, not used to pick):** date_min=2026-11-28, date_max=2026-11-29, n_days=2, n_games=30, TOO SHORT.

**One-look Nov 30 (descriptive only):** date_min=2026-11-30, date_max=2026-11-30, n_days=1, n_games=12, TOO SHORT.

#### Primary per-contract EV and per-dollar ROI (game-clustered 95% CIs)

| cell | n | mean fee | EV_free | EV_fee | fee share of fee-included shortfall | ROI_free | ROI_fee |
|---|---:|---:|---|---|---:|---|---|
| all sides | 115,460 | 0.011040 | −0.013125 [−0.013804, −0.012465] | −0.024165 [−0.024857, −0.023482] | 0.4569 | −5.5336% [−6.5819, −4.4550] | −8.5094% [−9.4893, −7.5018] |
| YES | 57,730 | 0.011290 | −0.014623 [−0.021757, −0.007497] | −0.025913 [−0.033067, −0.018762] | 0.4357 | −8.2874% [−11.2969, −5.2699] | −12.0610% [−14.9063, −9.2316] |
| NO | 57,730 | 0.010789 | −0.011628 [−0.018762, −0.004472] | −0.022417 [−0.029526, −0.015292] | 0.4813 | −2.7797% [−4.3820, −1.1379] | −4.9578% [−6.4869, −3.3726] |
| longshot ask < 0.30 | 36,271 | 0.008611 | −0.015938 [−0.020800, −0.011122] | −0.024549 [−0.029425, −0.019754] | 0.3508 | −13.2312% [−16.9646, −9.4177] | −18.0658% [−21.5841, −14.4705] |
| favorite ask ≥ 0.70 | 40,274 | 0.007927 | −0.010449 [−0.015137, −0.005696] | −0.018376 [−0.023024, −0.013616] | 0.4314 | −1.1791% [−1.7519, −0.6002] | −2.1400% [−2.7032, −1.5654] |

All five primary cells: both EV_free and EV_fee CIs exclude 0 and are negative. The per-contract gap EV_free − EV_fee equals mean fee by construction. Fee-free EV does **not** close the shortfall (fee is 45.69% of the all-sides fee-included shortfall). Curtin's “taker bleed = the fee” is **not** supported on this primary: bleed is the fee **plus** a further ~1.3¢ per contract of hit-minus-ask.

#### YES-vs-NO cost-matched D (points; positive = NO beats YES)

| window | D_fee | D_free |
|---|---|---|
| primary all | +0.1720 [−1.3054, +1.6532], n=113,103 | +0.1639 [−1.3135, +1.6451] |
| primary ask < 0.30 | −0.2076 [−1.3547, +0.9895], n=36,271 | −0.1775 [−1.3259, +1.0194] |
| barred all (descriptive) | +1.4424 [−2.3632, +5.2811], n=10,800 | +1.4379 [−2.3661, +5.2810] |
| Nov 30 all (descriptive) | −2.4757 [−9.7999, +5.5438], n=3,898 | −2.4671 [−9.7910, +5.5556] |

Every D CI includes 0. No YES-vs-NO rule is adopted.

#### Primary longshot / ask bands (per-contract EV)

Fee-free CI includes 0 (so the fee can “explain” the fee-included shortfall in that band) only in **0.00–0.05**, **0.35–0.50**, and **0.65–0.80**. Everywhere else on the primary, fee-free EV is already significantly negative.

- 0.00–0.05 (n=2,431, 299 games): EV_free −0.005529 [−0.011322, +0.000289] includes 0; EV_fee −0.007764 [−0.013564, −0.001936]. Fee share 0.2879.
- 0.05–0.10 (n=8,057): EV_free −0.016996 [−0.022367, −0.011458]; EV_fee −0.021584 [−0.026934, −0.016058]. Fee share 0.2126.
- 0.10–0.20 (n=14,233): EV_free −0.015370 [−0.021201, −0.009082]; EV_fee −0.023898 [−0.029726, −0.017603].
- 0.20–0.35 (n=16,876): EV_free −0.019116 [−0.026281, −0.011467]; EV_fee −0.032719 [−0.039886, −0.025074].
- 0.35–0.50 (n=14,757): EV_free −0.006089 [−0.013503, +0.001486] includes 0; EV_fee −0.022989 [−0.030404, −0.015409]. Fee share 0.7351.
- 0.50–0.65 (n=13,871): EV_free −0.018844 [−0.025907, −0.011596]; EV_fee −0.035854 [−0.042916, −0.028607].
- 0.65–0.80 (n=15,909): EV_free −0.005899 [−0.013108, +0.000719] includes 0; EV_fee −0.019812 [−0.027021, −0.013196]. Fee share 0.7023.
- 0.80–0.87 (n=8,922): EV_free −0.013135 [−0.022246, −0.004251]; EV_fee −0.022943 [−0.032048, −0.014054].
- 0.87–0.93 (n=8,951): EV_free −0.008471 [−0.015514, −0.001232]; EV_fee −0.014987 [−0.022035, −0.007757].
- 0.93–0.99 (n=11,453): EV_free −0.016208 [−0.020601, −0.011486]; EV_fee −0.018720 [−0.023126, −0.014001]. Fee share 0.1342 (shortfall is almost all hit-minus-ask).

Barred all-sides (descriptive): EV_free −0.011869 [−0.012837, −0.010860]; EV_fee −0.022912 [−0.024036, −0.021720]; mean fee 0.011042. Nov 30 all-sides: EV_free −0.008182 [−0.008922, −0.007595]; EV_fee −0.019015 [−0.019979, −0.017931].

**Verdict: ALIVE_DESCRIPTIVE, high confidence.** No construction or fee rule is adopted. Part (b): shortfall exceeds the fee on the primary all-sides, YES, NO, longshot, and favorite cells.

## Exp 119 — Scout 141 (Yushkov SSRN 7550440)

Required, already-joined fields: model_p and price at a known time t, a later price at t′ > t, an activity/volume marker for a thin-vs-active split, and a settled outcome for fee-net ROI. Exclude model_p ≥ 0.999. No new fetches and no invented join.

Inventory of existing sources:

- paper_trial (`data/paper_trial_2026-11-06_to_2026-12-05/days`): **21 nights**, 70,284 rows with model_p, 193 of them model_p ≥ 0.999, asks and win/loss grades present. **One frozen snapshot per night; no later price; no volume.**
- exp43 snapshots: one S-2h bid/ask per ticker; no model_p; no later price.
- `research/strategy_lab/chalk_capture/data`: empty.
- scratch copy `/workspace/scratch/market_scout_2026-12-02/nw.db` of edge_watch `news_watch.db` (read-only; not a recursive data/\*.db grep): tables news, news_state, quote (yes_bid/ask, no_bid/ask, last, fetched_at), quote_state, poll. Quote time series could be a later-price source, but **no model_p, no volume, no outcome**.
- exp39_cache: single-day shadow/grade files, not a model_p + later-price panel.

**n_eligible_rows = 0.** No coefficients were fitted; no thin-vs-active split; no fee-net ROI. Saturated-point filtering never arose because the test was not run.

**IDEA-56:** no eligible set (date_min/max null, n_days=0, n_games=0, **TOO SHORT**).

**Verdict: UNSCOREABLE, high confidence.** A join of paper_trial model_p onto later edge_watch quotes was not built: the brief requires data that already exists with those fields together, and the thin-vs-active split would still lack a volume field.

## Files

- `exp117_scout138_maker_flow.py` → `exp117_scout138_results.json`
- `exp118_scout139_fee_vs_freeride.py` → `exp118_scout139_results.json`
- `exp119_scout141_model_vs_price.py` → `exp119_scout141_results.json`
