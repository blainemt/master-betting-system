# FBQ-AC1230-2 — Attention bias in Kalshi NO/under 80–97c asks

**Verdict: NO EDGE.** The primary attention hypothesis fails the pre-registered gate: the OOS top-minus-bottom attention-quintile edge difference is **+0.38c**, date-cluster 95% CI **[−2.15c, +3.68c]**, p **0.84**, BH q **0.84**; the dose-response is non-monotone (3 of 4 upward steps); and all 20 primary quintile cells have BH q > 0.05. The CoS-052 construction is negative and not improved by attention. No live model, placer, or Kalshi betting change was made; research only.

## Scope and real-ask gate

- **Question:** does retail attention cause Kalshi YES outcomes to be over-priced, leaving NO/under legs in the **80–97c ask** band systematically under-priced (`hit − real ask` > 0)?
- **Primary sample:** settled Dec-2026 Kalshi NO legs with real quoted asks in `[0.80, 0.97]`; `hit` is the trust label; `edge = hit − real ask` on the NO side (1c = 0.01 per $1 payout contract).
- **Walk-forward:** ET-date expanding fit with **7 warm-up dates** (Dec 3–9), then **14 OOS test dates** (Dec 10–27), n = **9,881** OOS and **14,031** total target rows.
- **Attention score:** equal-weight percentile ranks within the training window of `log_market_vol`, `log_market_oi`, `log_event_vol`, `log_event_oi`, and `log_event_n_tickers`, plus binary `national_tv`, `holiday`, and `star` flags. Event aggregates dedupe ticker snapshots per `(event_ticker, ts)` before volume/OI sums.
- **Costs:** real Kalshi asks only (no synthetic `translated_main_fair` ROI); CoS-064 exact taker fee `ceil(0.07 * p * (1-p) * 100 - 1e-12) / 100`; correlation tax **H_REAL = 1.398903774125** (`tax.overall.median_h_gross` from FBQ-966). Gross edge tables are before fee/tax; construction uses both fee and H_REAL.
- **Multiple testing:** BH correction within each family; date- and game-cluster bootstraps (2,000 draws). Date CIs use the 14 OOS ET dates unless noted; game CIs use unique game clusters.

## Data and audit

| Block | Rows / coverage | Notes |
|---|---:|---|
| Dec-2026 panel | 81,181 legs; 21 ET dates (`2026-12-03..2026-12-27`) | 40,728 tickers; 14,031 target NO 80–97c rows |
| Target sample by sport | NBA 6,951; NCAAB 4,822; NFL 557; NHL 1,701 | Sum 14,031 |
| Target sample by market | spread 4,774; total 3,438; prop_points 2,419; prop_threes 1,259; prop_rebounds 1,077; prop_assists 888; moneyline 176 | Sum 14,031 |
| Exact quote join | 81,140 / 81,181 = **99.9495%** | Target sample 14,031 / 14,031 joined; matched ask max diff ~1e-7 |
| Flags/star join | Dec game coverage 100% all sports | NBA 127 games/30 national; NCAAB 605/163; NFL 36/17; NHL 133/34 |
| Historical panel | 318,550 rows, seasons 2023-24..2025-26 | Real-vig `fs_parlay_legs`; 80–97 NO n = 2,178; all-ask NO n = 159,275 |

- **Overall target summary:** hit **.8848**, mean real ask **.8931**, gross edge **−0.84c** (OOS: hit .8807, ask .8929, edge **−1.22c**). The raw NO 80–97c band is not profitable on average.
- **Platt baseline:** `cal_p = sigmoid(−4.645344679399442e-05 + 1.0222075916245756 * logit(entry_mid))` from FBQ-AC1229-2. No full LightGBM weights were available; `cal_p` is the available mid-anchored Platt proxy.

## Primary result: OOS attention quintiles (80–97c, n = 9,881)

| Attention quintile | n | Hit | Mean ask | Edge | Date-cluster 95% CI | p (date) | BH q |
|---|---:|---:|---:|---:|---|---:|---:|
| Q1 lowest | 1,174 | .8867 | .8983 | **−1.16c** | [−4.22c, +1.27c] | 0.369 | 0.779 |
| Q2 | 1,669 | .8928 | .8935 | **−0.07c** | [−1.64c, +1.56c] | 0.912 | 0.912 |
| Q3 | 2,266 | .8689 | .8958 | **−2.68c** | [−4.79c, −0.61c] | 0.011 | 0.107 |
| Q4 | 2,401 | .8809 | .8921 | **−1.12c** | [−2.61c, +0.58c] | 0.195 | 0.488 |
| Q5 highest | 2,371 | .8802 | .8880 | **−0.78c** | [−2.51c, +0.91c] | 0.389 | 0.779 |

- **Q5 − Q1:** OOS **+0.38c**, date-cluster CI **[−2.15c, +3.68c]**, p **0.84**, BH q **0.84**; game-cluster CI **[−3.06c, +3.80c]**, p 0.819 (539 game clusters). The point estimate is economically negligible and the CI includes both meaningful harm and only a small positive effect.
- **Monotonicity:** false; Q3 is the worst quintile and only 3 of 4 steps rise. Spearman quintile-vs-edge rho **+0.0438**, p 1.31e-5 (n = 9,881), statistically nonzero only because of sample size and opposite to a useful dose-response economically.
- **Full-sample descriptive (21 dates, n = 14,031):** quintile edges are −0.09c, −1.13c, −1.26c, −0.69c, −1.01c; Q5 − Q1 **−0.92c**, date CI **[−2.91c, +1.00c]**, p 0.30. The full-sample trend is slightly negative, confirming the OOS near-zero result is not stable.
- **Primary shared-family ledger:** 20 cells with n ≥ 150; 3 uncorrected p < 0.05; **0 BH q < 0.05**. The Q3 (−2.68c) and band cells are the only uncorrected signals and do not survive correction.

### Band sensitivity (OOS Q5 − Q1)

| Ask band | n | Q5 − Q1 | Date-cluster 95% CI | p (date) | BH q |
|---|---:|---:|---|---:|---:|
| 80–85c | 2,141 | +0.79c | [−3.56c, +7.83c] | 0.757 | 0.840 |
| 85–90c | 2,663 | +2.89c | [−1.13c, +7.31c] | 0.169 | 0.677 |
| 90–97c | 5,077 | −1.09c | [−3.54c, +1.69c] | 0.362 | 0.724 |

No band has a positive and significant Q5 − Q1; 85–90c is directionally positive but its CI spans zero and the point estimate is far smaller than the correlated construction cost of using these legs at ~2+ leg tickets.

## Secondary attention proxies (OOS, walk-forward high vs low)

High/low cutoff is the top/bottom ~20% of the expanding training distribution (fixes the earlier zero-inflated continuous-quintile issue). Results in the regenerated Stage B2 run:

| Proxy | n | High / true n | Edge high − low | Date-cluster 95% CI | p (date) | BH q | Valid |
|---|---:|---:|---:|---|---:|---:|---|
| `log_market_vol` | 4,741 | 1,944 | −0.66c | [−2.62c, +1.73c] | 0.567 | 0.966 | yes |
| `log_market_oi` | 4,718 | 1,918 | −0.89c | [−3.09c, +1.72c] | 0.491 | 0.966 | yes |
| `log_event_vol` | 3,713 | 2,075 | −0.69c | [−3.51c, +1.78c] | 0.683 | 0.966 | yes |
| `log_event_oi` | 3,690 | 2,026 | −0.46c | [−3.19c, +2.13c] | 0.793 | 0.966 | yes |
| `log_event_n_tickers` | 3,950 | 2,691 | +0.07c | [−2.45c, +2.84c] | 0.966 | 0.966 | yes |
| `national_tv` | 9,881 | 2,003 | −0.12c | [−2.29c, +2.10c] | 0.913 | 0.966 | yes |
| `holiday` | 9,881 | 1,473 | **+3.05c** | [+1.21c, +10.84c] | 0.000 | **0.000** | yes |
| `star_props` | 4,409 | 503 | −0.23c | [−4.83c, +4.96c] | 0.949 | 0.966 | yes |

- **No market-attention proxy works**; all continuous volume/OI/n proxies are negative or zero, with CIs including zero.
- **Holiday is the only significant proxy**, but it is **date-confounded**: OOS holiday rows occur on the final four test dates (Dec 24–27), so the date bootstrap cannot distinguish holiday from those specific dates. Game-cluster CI is [+0.18c, +5.51c], p 0.039; true holiday absolute edge is **+1.37c** vs non-holiday **−1.68c**. This is a secondary, post-hoc date signal, not evidence that attention is mispriced in general, and not actionable from this study.
- `national_tv` and `star_props` are null in Dec; no broad-attention effect.

## Attention model vs ask-only baseline (OOS)

The attention model is a logistic model of `hit` on attention components plus `cal_p`, constrained monotone (+1) in attention; `ask_model` replaces attention with raw ask only. All models use only training dates before each OOS date.

| Model | MAE | Brier | Notes |
|---|---:|---:|---|
| Raw ask | **0.19585** | 0.10273 | no fitted calibration |
| `cal_p` only | 0.19904 | **0.10260** | mid-anchored Platt proxy |
| Ask-only model (`ask_model`) | 0.20133 | 0.10266 | attention replaced by ask |
| Attention + `cal_p` (`attn_cal`) | 0.19958 | 0.10289 | pre-specified monotone attention |
| Attention + `cal_p` + ask | 0.19952 | 0.10289 | sensitivity |
| Unconstrained attention + `cal_p` | 0.20235 | 0.10418 | sensitivity; worse |

- **Attention adds no calibration value.** `attn_cal` is worse than `cal_p`-only on both MAE and Brier and worse than raw ask on MAE; the unconstrained attention model is worse than the monotone model (MAE +0.00277, date p 0.027; Brier +0.00129, date p 0.005), so attention does not help even when allowed to be non-monotone.
- **Top-decile model edges:** every tested model's top-decile actual edge is negative. `attn_cal` top decile (n ≈ 989): **−0.73c**, date CI [−2.09c, +1.78c], p 0.53; `ask_model` top decile: **−1.32c**, date CI [−1.49c, −0.61c] p 0.00 but only **2 dates** (game CI [−4.36c, +1.27c], p 0.34). Attention minus ask-only top-decile edge is **+0.59c**, date CI [−1.18c, +2.93c], p 0.588; game CI [−3.38c, +4.93c], p 0.754.
- **Conclusion:** the residual attention model is not deployable and does not beat an ask-only or `cal_p` baseline; no live model change is warranted.

## CoS-052 construction test (real asks + fee + H_REAL)

Tickets are built from OOS dates with highest predicted/model leg edge (attention top vs ask-only top vs attention Q5 top), up to K legs and one leg per game/ticker as implemented in Stage B. ROI is cost-weighted and includes exact fees and correlation tax. All ticket rows are paper-evaluated.

| K | Method | n tickets | Mean prod ask | Hit | Net ROI | Date ROI 95% CI | Attn − ask ROI diff (95% CI; p) |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | `attn_top` | 14 | .8664 | .786 | **−10.6%** | [−35.1%, +12.7%] | **−12.9 pp** [−37.9, +11.0] p .336 |
| 1 | `ask_top` | 14 | .9700 | 1.000 | **+2.04%** | [+2.04%, +2.04%] | — |
| 2 | `attn_top` | 13 | .7717 | .692 | **−36.0%** | [−57.5%, −16.1%] | −7.6 pp [−35.0, +19.4] p .579 |
| 2 | `ask_top` | 13 | .9409 | .923 | **−29.9%** | [−41.6%, −24.0%] | — |
| 3 | `attn_top` | 13 | .6960 | .615 | **−37.2%** | [−67.1%, −13.1%] | +1.3 pp [−31.5, +34.1] p .911 |
| 3 | `ask_top` | 13 | .9127 | .769 | **−39.8%** | [−57.8%, −21.7%] | — |
| 4 | `attn_top` | 13 | .6042 | .462 | **−46.3%** | [−74.0%, −14.4%] | −1.6 pp [−40.4, +38.3] p .935 |
| 4 | `ask_top` | 13 | .8853 | .692 | **−44.1%** | [−62.7%, −25.5%] | — |

- **Pooled K = 1–4 OOS:** `attn_top` n = 53, win .642, net ROI **−32.4%**, date CI [−55.5%, −10.5%], p 0.0013; `ask_top` n = 53, win .849, net ROI **−29.2%**, date CI [−40.9%, −19.4%], p 0. **(Attention is not better.)**
- **Q5-top-ask sensitivity:** K1 ROI +2.04% (identical to `ask_top` at K1); K2 −35.7%; K3 −39.7%; K4 −37.6%. K4 Q5-top-ask minus `ask_top` ROI is +6.5 pp, CI [−12.3, +25.4], p 0.417 — not significant and based on 13 tickets. At K1 the high-ask leg is essentially the 97c tail; it won all 14 games in a short OOS window and is not an attention edge.
- **Why K ≥ 2 loses:** tickets in this 80–97c NO band mostly cost more than $1 after product ask and **H_REAL**, while fees add more; the structural cost drag dominates. Attention top selection is worse than ask top at K1 and K2 and produces no meaningful paired advantage at any K.

## Historical real-vig context (2023-24..2025-26)

Historical `fs_parlay_legs` uses real-vig consensus asks, not Kalshi asks. The 80–97c edge of **−8.20c** is dominated by vig/composition and is **not directly comparable** to the Kalshi ask edge; it is included only to test whether attention correlates with relative NO performance.

**80–97c NO panel:** n = **2,178**, 304 dates, 638 games; hit **.7695**, ask **.8515**, edge **−8.20c**, date CI [−10.10c, −6.17c], p 0.000 (game CI [−10.11c, −6.31c], p 0.000).

| Slice | n | Hit | Ask | Edge |
|---|---:|---:|---:|---:|
| NBA | 211 | .7820 | .8302 | −4.83c |
| NCAAB | 8 | .8750 | .8436 | +3.14c |
| NFL | 1,485 | .7374 | .8414 | −10.41c |
| NHL | 474 | .8629 | .8925 | −2.96c |
| 2023-24 | 1,428 | .7857 | .8656 | −7.99c |
| 2024-25 | 693 | .7316 | .8234 | −9.18c |
| 2025-26 | 57 | .8246 | .8378 | −1.32c |

| Historical proxy | Sample | n / true | Diff true − false | Date 95% CI | p (date) | BH q | Valid |
|---|---|---:|---:|---|---:|---:|---|
| `national_tv` | 80–97 | 1,704 / 288 | **+6.62c** | [+1.64c, +11.26c] | 0.006 | **0.030** | yes |
| `holiday` | 80–97 | 2,178 / 145 | +1.71c | [−5.97c, +14.93c] | 0.638 | — | no (n < 150) |
| `star_props` | 80–97 | 2,170 / 243 | −1.41c | [−6.79c, +3.71c] | 0.650 | 0.865 | yes |
| `national_tv` | all asks | 149,124 / 32,938 | +0.13c | [−0.66c, +0.94c] | 0.833 | 0.865 | yes |
| `holiday` | all asks | 159,275 / 11,180 | −0.12c | [−1.04c, +0.91c] | 0.825 | 0.865 | yes |
| `star_props` | all asks | 125,132 / 14,708 | −0.17c | [−1.51c, +1.11c] | 0.865 | 0.865 | yes |

- **Historical national TV** is significant in the tiny 80–97c panel but with the **opposite sign** to the attention-overpricing thesis: NO legs on national TV were less negative, not more negative (true edge −4.15c vs false −10.77c; game-cluster 95% CI [+1.35c, +11.68c], p 0.014). With n = 288 true and cross-sport composition, this is not a confirmation of attention overpricing.
- **Historical star and holiday** are null; all-ask national TV/holiday/star are all null. Historical totals context (under asks ~.524, n = 23,411 flagged rows) shows national TV diff **+1.58c**, date CI [+0.12c, +3.02c], p 0.034 (game p 0.028), and holiday +1.22c, CI [−1.17c, +3.42c], p 0.292 — again positive, not negative, and outside the 80–97c band.
- **Historical conclusion:** no historical support for the hypothesis that attention makes NO/under legs in the target band systematically underpriced; the one nominal result points the other way, and the historical baseline is not a Kalshi baseline.

## Multiple-testing ledger

- **Primary 80–97c quintile cells:** 20 cells with n ≥ 150; 3 uncorrected p < 0.05; **0 BH q < 0.05**.
- **Primary Q5−Q1 band tests:** 4 tests (overall + three bands); 0 BH q < 0.05; minimum BH q 0.677.
- **Secondary Dec proxies:** 8 tests; **1 BH q < 0.05** (`holiday`), which is date-confounded and not the primary attention construct.
- **Historical proxy tests:** 6 tests, 5 valid (holiday 80–97c invalid due n=145); **1 valid BH q < 0.05** (`national_tv` in 80–97c), opposite direction to the hypothesis.
- **Construction:** no attention ROI is positive and significant; the pooled K1–4 attention ROI is significantly **negative** (p 0.0013). No positive ticket ROI test survives correction.
- **Interpretation:** the only corrected signals are a short-window holiday effect and a small historical national-TV subsample; neither supports deploying an attention rule, and neither is the primary test.

## Decision and forward-shadow spec

- **Verdict: NO EDGE.** Kill criteria are triggered: top attention quintile does not beat bottom quintile with a CI excluding zero; monotonicity fails; the attention model does not beat ask-only/cal_p; construction loses and is not better than ask-only. **No live change, no Kalshi orders, no placer or model change.** Keep current production code and Bet Placer unchanged.
- **What remains valid for monitoring only:** the attention feature definitions and the audit trail are reusable, but treat `holiday` as a distinct date-confounded observation and `national_tv` as a null/opposite historical signal. Do not use `model_p`; use real asks and keep the `hit − ask` definition.
- **Conditional forward-shadow spec for Dec 31 / Jan 1 (NOT ACTIVATED):** because the primary gate failed, do **not** start a live shadow or any betting. Only if Blaine explicitly requests a paper-only diagnostic, pre-register before Dec 31 a one-shot log of all Dec 31 and Jan 1 ET settled NO/under 80–97c legs: freeze attention/residual scoring from data through Dec 30, record quote, real ask, holiday flag, attention quintile, hit, and gross edge, and evaluate date-cluster CI after any ticket-level fee + H_REAL analysis. Activation of any future shadow requires n ≥ 150 holiday rows outside Dec 24–27, a pre-registered rule fixed before outcomes, and a date-cluster CI excluding zero; otherwise remain **NO EDGE** and paper-only. No live orders under any branch.
- **If revisited:** require larger independent date samples, a pre-specified attention mechanism, and separation of the Dec 24–27 holiday window from ordinary dates. Do not claim maker-priced edge without `maker_fill_simulator.py`; this study makes no maker claim.

## Files

- Final report: `research/freebuff_runs/fbq_ac1230_2_attention_bias.md`
- Machine ledger: `research/freebuff_runs/fbq_ac1230_2_attention_bias.json`
- Work/build/study: `research/freebuff_runs/fbq_ac1230_2_work/`
  - `build_flags.py`, `prep_historical.py`, `stageA_kalshi.py`, `stageB_study.py`
  - `flags_audit.json`, `hist_audit.json`, `league_game_flags.parquet`, `star_map.parquet`, `hist_totals.parquet`, `hist_panel.parquet`
  - Stage A outputs: `agent37_out_A2/000/output/kalshi_attn.parquet`, `attn_audit.json`
  - Stage B (regenerated with high/low proxy fix): `agent37_out_B2/000/output/stageB_results.json`, `kalshi_scored.parquet`, `construction_tickets.parquet`
- Primary source panel: `research/freebuff_runs/fbq_ac1230_3_work/dec_legs.parquet`
- Quote log: `research/freebuff_runs/fbq950_work/quotes_compact.parquet`
- Historical legs: `research/freebuff_runs/fs_parlay_legs.parquet`
