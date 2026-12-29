# FBQ-883: Same-player PTS/REB/AST/3PM pair copulas by archetype vs RFQ fill prices

## Verdict

**INCONCLUSIVE.** EDGE=false; DEPLOYABLE_FIX=false. Confidence: moderate-high on INCONCLUSIVE (zero standalone 2-leg fills; 42 matched multi-leg tickets / 238 usable embedded pairs cannot identify a 2-leg RFQ joint).

**Strongest counterargument first:** The strongest counterargument is that the real RFQ sample has zero standalone same-player 2-leg fills; the 42 matched multi-leg combos that contain same-player cross-stat legs are 3+ leg tickets, so their combo price cannot be decomposed into a 2-leg joint without a forbidden nth-root or naive-product allocation. Any pair-level gap vs an ask-product reference is therefore descriptive, not a tradable mispricing. A second counterargument is that the historical/F3 copula lift may mainly reflect marginal mispricing or public role information already in Kalshi mids; the model-vs-market tests below do not clear a positive-ROI gate.

## What was tested
- Same-player cross-stat pairs: PTS+REB, PTS+AST, PTS+3PM, REB+AST, REB+3PM, AST+3PM.
- Historical copulas fitted on 2023-24..2025-26 NBA box player-games with season-expanding walk-forward (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26). Archetypes are causal prior-10-game role rules: high_usage_big, playmaker_guard, inside_big, three_pt_specialist, scoring_wing, role_other.
- Marginal model: empirical residual distribution of stat minus prior-10-game mean, by archetype. Copulas: Gaussian, Student-t (df grid), Clayton and Gumbel; parameters from Kendall tau (t df by training log-likelihood). Primary copula per cell is chosen by training log-likelihood among Clayton/Gumbel/Student-t.
- Market baseline: real-vig closing consensus from odds_hist.db (>=2 books, proportional devig, ET date) with the same fitted copula applied to market marginals (B1_copula). This avoids the banned naive-product SGP baseline; independence products appear only as clearly labelled diagnostics.
- Dec-2026 Kalshi F3: real Kalshi asks/mids from the full quote_time_log (nearest pregame T-60 snapshot), results.jsonl settlements, ET slate dates, spread <= 0.05, asks/bids in 0.01..0.99, DNP/void excluded. Train 2026-12-03..12-10, test 2026-12-11..latest settled ET date; zero train/test game overlap.
- Real RFQ audit: unique tickets from real_kalshi_combos.jsonl, canonicalised across duplicate ledger rows; leg outcomes/asks from ticket_legs.parquet; Nov 28-29 excluded; no translated_main_fair rows.

## Data coverage and guardrails
- Box history: 89,048 played player-game rows; seasons {'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 9943}. Archetype counts: {'high_usage_big': 4650, 'inside_big': 4007, 'playmaker_guard': 6968, 'role_other': 51004, 'scoring_wing': 11044, 'three_pt_specialist': 7166}.
- odds_hist.db (opened read-only): raw rows=480,392, 2+ book consensus rows=87,205, matched to box=84,073, matched players=539; historical pair rows=149,547.
- F3 full coverage: quote_time_log pregame tickers=74,969, ET dates=27; matched settled unique tickers=33,736, ET dates=22; full F3 coverage gate=True. Valid NBA prop legs=16,173 over 19 ET dates.
- F3 pair split: {'train_rows': 17318, 'test_rows': 43275, 'train_games': 33, 'test_games': 96, 'train_dates': 7, 'test_dates': 12, 'game_overlap': 0, 'train_et_dates': ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10'], 'test_et_dates': ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']}. Fallback copula cells=12; train box rows=716.
- Guards: translated_main_fair rows used=0; no maker ROI claim; no bets/RFQs/API calls; odds_hist opened with `?mode=ro`; all timestamps converted to America/New_York ET before joining; Nov 28-29 excluded from fitting.

## Historical OOS results (real-vig consensus marginals; same copula for model and B1)
| Fold | Test season | Pair rows | Games | ET dates | Selected | Obs joint | Pred model | Pred B1_copula | Brier model | Brier B1_copula | LogLoss model | LogLoss B1_copula |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2024-25 | 44,957 | 441 | 161 | {'student_t': 15, 'clayton': 21} | 0.2671 | 0.1990 | 0.2972 | 0.2071 | 0.1934 | 0.6323 | 0.5741 |
| F2 | 2025-26 | 41,465 | 437 | 160 | {'student_t': 18, 'clayton': 18} | 0.2665 | 0.2005 | 0.2936 | 0.2061 | 0.1933 | 0.6250 | 0.5740 |

Per-copula descriptive Brier/log-loss across tested cells (selected model uses the training-loglik choice per cell):
| Fold | Copula | n | Brier | LogLoss |
|---|---|---:|---:|---:|
| F1 | gaussian | 44,957 | 0.2134 | 0.9971 |
| F1 | student_t | 44,957 | 0.2082 | 0.6713 |
| F1 | clayton | 44,957 | 0.2064 | 0.6262 |
| F1 | gumbel | 44,957 | 0.2034 | 0.6105 |
| F2 | gaussian | 41,465 | nan | nan |
| F2 | student_t | 41,465 | 0.2070 | 0.6515 |
| F2 | clayton | 41,465 | 0.2053 | 0.6192 |
| F2 | gumbel | 41,465 | 0.2026 | 0.6061 |

Historical per-cell tests are in the multiplicity ledger (`HISTCAL`, `HISTMIS`). Primary pass/fail endpoints compare model (archetype residual marginals + fitted copula) to B1_copula (real-vig marginals + same copula): delta Brier < 0 favours model; edge_pp > 0 means model joint exceeds market-close copula.

## Dec-2026 Kalshi F3 results (real Kalshi asks/mids; no 2-leg combo ask available)
- Pair rows: 60,593; train rows=17,318 (7 ET dates); test rows=43,275 (12 ET dates); train/test game overlap=0.
- Test overall: observed joint=0.1821; predicted model=0.1809; predicted Kalshi-mid copula=0.1823; Brier model=0.1042 vs mid-copula=0.0987; LogLoss model=0.3615 vs mid-copula=0.3341.
- No ROI or EDGE claim is made: a 2-leg SGP requires a real combo ask, and none exists in F3; treating the product of two single-leg asks as an SGP price is forbidden. The F3 test has fewer than 15 ET dates, so the EDGE date gate also fails.

## Real RFQ fill audit (the binding constraint)
- Unique parseable tickets in real_kalshi_combos.jsonl with same-player cross-stat legs: 47; tickets with exactly 2 total legs: **0**. That is below the 30-fill minimum, so the required verdict is INCONCLUSIVE.
- Matched in ticket_legs: 42; raw pair observations=316; usable pair observations after Nov 28-29 exclusion, resolution, asks and outcomes=238.
- Ticket-level pricing context: yes_price available n=34 median=0.00250; prod_ask available n=9 median=0.000403; yes_price/prod_ask n=9 median=3.223. These are 9-150 leg tickets; the ratio cannot be allocated to a same-player pair without a forbidden smear.
- Embedded-pair descriptive only: n=238, tickets=39, dates=9, observed joint=0.7479, model mean=0.7609, leg-ask-product reference mean=0.7623; correlation lift (model - model-independence)=0.0117; Brier model=0.2010 vs ask-product reference=0.1861. The ask-product reference is a diagnostic, not an SGP baseline.

## Feature discovery (walk-forward OOS, BH/Holm ledger)
Four new causal candidates from box/schedule tables: `b2b_team` (schedule fatigue), `min_cv10` (rotation instability), `team_pace_prior10` (pace environment), `pct_low_min10` (bench/role fragility). The base is a logistic recalibration of the copula prediction plus pair dummies, fitted on train seasons only; each model adds one z-scored feature and is tested on the next season.
| Fold | Feature | Train n | Test n | Coef | Brier base | Brier augmented | Delta Brier | p (primary cluster) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | b2b_team | 63,125 | 44,957 | 0.00448 | 0.19392 | 0.19393 | 0.00001 | 0.4414 |
| F1 | min_cv10 | 63,125 | 44,957 | 0.07534 | 0.19392 | 0.19398 | 0.00006 | 0.6808 |
| F1 | team_pace_prior10 | 63,125 | 44,957 | -0.04178 | 0.19392 | 0.19400 | 0.00008 | 0.1970 |
| F1 | pct_low_min10 | 63,125 | 44,957 | 0.06665 | 0.19392 | 0.19409 | 0.00017 | 0.1372 |
| F2 | b2b_team | 108,082 | 41,465 | -0.00570 | 0.19330 | 0.19329 | -0.00001 | 0.1621 |
| F2 | min_cv10 | 108,082 | 41,465 | 0.05278 | 0.19330 | 0.19337 | 0.00007 | 0.5262 |
| F2 | team_pace_prior10 | 108,082 | 41,465 | -0.02015 | 0.19330 | 0.19333 | 0.00002 | 0.3666 |
| F2 | pct_low_min10 | 108,082 | 41,465 | 0.03861 | 0.19330 | 0.19333 | 0.00003 | 0.6010 |

## Multiplicity and gates
- Ledger tests=225; BH q<=0.05 count=152; Holm count=0. Families: {'hist_calibration': 72, 'hist_mispricing': 72, 'feature_discovery': 8, 'f3_calibration': 36, 'f3_mispricing': 36, 'rfq_legprod_ref': 1}.
- Direction of BH-significant tests: 6 of 152 favour the model; the rest favour the market baseline. No test survives Holm.
- Gate status: FAIL/INCONCLUSIVE: exact 2-leg real fills < 30; no 2-leg RFQ-implied joint; F3 test ET dates < 15; no ROI proof.
- Calibration/process check: historical model beats B1_copula on Brier in both folds = False; F3 model beats Kalshi-mid copula on Brier = False. These do not overcome the fill-count, 2-leg price, ROI, date and multiplicity gates.

## Forward-logging spec (required before any EDGE claim)
- Collect every standalone pregame same-player 2-leg PTS/REB/AST/3PM RFQ request and fill (append-only JSONL, T-60 or earlier).
- Required fields: ET slate date, game id, player/pid, archetype, pair, both leg tickers/sides/lines/bids/asks/sizes, rfq/quote ids, timestamp, minutes to tip, RFQ yes bid/ask, filled yes price per contract, contracts, fees, implied_pair_joint (fill price; **no nth-root smear**), leg product reference, model marginals/copula p_joint, actual box stats, both leg outcomes, pair outcome, source.
- Minimum: >=50 settled standalone 2-leg fills over >=15 ET dates, strict chronological pregame split, BH/Holm across archetype x pair cells, fee-adjusted ROI with game- and ET-date-clustered 95% bootstrap CI lower bound > 0, and model beats B1_market_close and Kalshi mid.

## What would change the verdict
- **Two next branches:** (1) run the forward logger for standalone 2-leg same-player RFQ fills and price the pair directly; (2) separate marginal skill from copula dependence by fitting player-archetype marginals on real-vig lines and testing copula lift after marginal recalibration, role/injury covariates and price-matched placebos.
- If the exact 2-leg fill count stays below 30, the study remains INCONCLUSIVE regardless of historical calibration.

## Artifacts
- Script: `fbq883_corr_same_player_cross_stat_copula_vs_rfq.py`.
- Metrics: `fbq883_corr_same_player_cross_stat_copula_vs_rfq.json`.
- OOS prediction CSV is not written: verdict is INCONCLUSIVE and the rule permits it only for EDGE or DEPLOYABLE FIX.
- Intermediate prediction dumps: none written; no raw dumps to clean.
