# GH-019: Conformal Selective Pricing and Abstention for 90%+ NCAAB Alt Legs

Research only. All inputs are derived files (parquet/jsonl); no database is
opened, no recorder/live process/model/API/bet action is touched.

## 1. Inputs and F3 coverage
- historical: `research/freebuff_runs/fs_parlay_legs.parquet` (NCAAB, `book_game_contract`, ask>=0.90, seasons 2024-25/2025-26)
- forward: `research/freebuff_runs/ncaab_legs.parquet` (real Kalshi ask a>=0.90, partial 2026-27)
- F3 coverage (quote_time_log + results.jsonl, ET slate_date): dates=21, legs=57450 (gates: dates>=15, legs>=23000 -> PASS)

## 2. DISC-005 two-fold recreation (2024-25 <-> 2025-26)
- TWOFOLD|2025-26|logloss|fitted_w_vs_raw: improvement=0.000921308 ci95=[-0.00181088, 0.00377901] p2=0.514297
- TWOFOLD|2025-26|brier|fitted_w_vs_raw: improvement=6.7141e-05 ci95=[-0.000242292, 0.000401446] p2=0.693061
- TWOFOLD|2024-25|logloss|fitted_w_vs_raw: improvement=0.00109013 ci95=[-0.00123782, 0.00365087] p2=0.383923
- TWOFOLD|2024-25|brier|fitted_w_vs_raw: improvement=0.000215339 ci95=[-8.23734e-05, 0.000540446] p2=0.159568

## 3. Conformal selective pricing
- fit_season=2025-26 median_date_split=2026-01-10
- proper_train n=780 dates=65
- calibration n=350 dates=64
- abstention threshold tau=0.952096 (chosen on calibration dates only)
- eval set heldout_2024_25: n=1201 games=1201 dates=127
  - raw: n=1201 abstained=0 brier=0.0549348 logloss=0.211062
  - calib: n=1201 abstained=0 brier=0.0547895 logloss=0.21104
  - abstain: n=1200 abstained=1 brier=0.0540117 logloss=0.20694
- eval set fwd_2026_27: n=17239 games=1693 dates=43
  - raw: n=17239 abstained=0 brier=0.0621931 logloss=0.267307
  - calib: n=17239 abstained=0 brier=0.0621886 logloss=0.247883
  - abstain: n=17124 abstained=115 brier=0.0559698 logloss=0.215097

## 4. Bootstrap differences (raw vs candidate; positive improvement = candidate better)
- heldout_2024_25 calib|logloss: improvement=2.29486e-05 ci95_gid=[-0.00486034, 0.00534223] ci95_date=[-0.00468167, 0.00521425] p2=0.981404
- heldout_2024_25 calib|brier: improvement=0.00014531 ci95_gid=[-0.000645176, 0.00102718] ci95_date=[-0.000673794, 0.00111009] p2=0.734653
- heldout_2024_25 abstain|logloss: improvement=0.000460241 ci95_gid=[-0.00413854, 0.00568128] ci95_date=[-0.00436092, 0.00581146] p2=0.884223
- heldout_2024_25 abstain|brier: improvement=0.000152182 ci95_gid=[-0.000618997, 0.00101228] ci95_date=[-0.000670798, 0.00111811] p2=0.737053
- fwd_2026_27 calib|logloss: improvement=0.0194233 ci95_gid=[0.0102016, 0.0296998] ci95_date=[0.00873296, 0.0326466] p2=0.00039992
- fwd_2026_27 calib|brier: improvement=4.55035e-06 ci95_gid=[-0.000222926, 0.000240528] ci95_date=[-0.000234251, 0.000235566] p2=0.991402
- fwd_2026_27 abstain|logloss: improvement=0.00237002 ci95_gid=[0.000512566, 0.00433472] ci95_date=[-8.916e-05, 0.00493024] p2=0.0131974
- fwd_2026_27 abstain|brier: improvement=3.34164e-05 ci95_gid=[-0.000195719, 0.000269383] ci95_date=[-0.000213068, 0.000276894] p2=0.794641

## 5. Cells (abstain vs raw) and BH/Holm
- logloss: n_tests=10
  - cell NCAAB|0.90-0.93: bh_q=0.931369 holm_p=1
  - cell NCAAB|0.93-0.95: bh_q=0.14897 holm_p=0.357528
  - cell NCAAB|0.95-0.97: bh_q=0.933013 holm_p=1
  - cell NCAAB|0.97-0.99: bh_q=0.107978 holm_p=0.30234
  - cell NCAAB|0.99-1.001: bh_q=0.0019996 holm_p=0.0039992
  - cell NCAAB|0.90-0.93: bh_q=0.04999 holm_p=0.14997
  - cell NCAAB|0.93-0.95: bh_q=0.039992 holm_p=0.119976
  - cell NCAAB|0.95-0.97: bh_q=0.0139972 holm_p=0.0391922
  - cell NCAAB|0.97-0.99: bh_q=0.0139972 holm_p=0.035193
  - cell NCAAB|0.99-1.001: bh_q=0.0019996 holm_p=0.0039992
- brier: n_tests=10
  - cell NCAAB|0.90-0.93: bh_q=0.836277 holm_p=1
  - cell NCAAB|0.93-0.95: bh_q=0.159968 holm_p=0.383923
  - cell NCAAB|0.95-0.97: bh_q=0.89862 holm_p=1
  - cell NCAAB|0.97-0.99: bh_q=0.119976 holm_p=0.335933
  - cell NCAAB|0.99-1.001: bh_q=0.0019996 holm_p=0.0039992
  - cell NCAAB|0.90-0.93: bh_q=0.0393255 holm_p=0.134373
  - cell NCAAB|0.93-0.95: bh_q=0.0393255 holm_p=0.134373
  - cell NCAAB|0.95-0.97: bh_q=0.0269946 holm_p=0.0671866
  - cell NCAAB|0.97-0.99: bh_q=0.0269946 holm_p=0.0755849
  - cell NCAAB|0.99-1.001: bh_q=0.0019996 holm_p=0.0039992

## 6. Fee / RFQ-haircut diagnostics (probability diagnostics; no ROI/EDGE claim)
- heldout_2024_25 raw: mean_ask=0.952152 mean_p=0.952152
  - mean_edge_gross_pp=0 mean_edge_after_taker_fee_pp=-1 mean_edge_after_fee_rfq_haircut_pp=-6.06396
- heldout_2024_25 calib: mean_ask=0.952152 mean_p=0.938122
  - mean_edge_gross_pp=-1.40302 mean_edge_after_taker_fee_pp=-2.40302 mean_edge_after_fee_rfq_haircut_pp=-7.46697
- heldout_2024_25 abstain: mean_ask=0.95212 mean_p=0.938075
  - mean_edge_gross_pp=-1.40453 mean_edge_after_taker_fee_pp=-2.40453 mean_edge_after_fee_rfq_haircut_pp=-7.46832
- fwd_2026_27 raw: mean_ask=0.953881 mean_p=0.953881
  - mean_edge_gross_pp=0 mean_edge_after_taker_fee_pp=-0.94524 mean_edge_after_fee_rfq_haircut_pp=-6.01541
- fwd_2026_27 calib: mean_ask=0.953881 mean_p=0.940376
  - mean_edge_gross_pp=-1.35043 mean_edge_after_taker_fee_pp=-2.29567 mean_edge_after_fee_rfq_haircut_pp=-7.36585
- fwd_2026_27 abstain: mean_ask=0.953625 mean_p=0.940016
  - mean_edge_gross_pp=-1.36096 mean_edge_after_taker_fee_pp=-2.30712 mean_edge_after_fee_rfq_haircut_pp=-7.37599

## 7. Maker fill-conditional adverse selection (shadow_sim.parquet via maker_fill_simulator.py)
- bid: n_fill=1260 E[y|fill]=0.526984 E[y|unfill]=0.502578 adverse_pp=2.44065 E[y|fill_ac]=0.526984 adverse_pp_ac=2.44065
- bid+1c: n_fill=6686 E[y|fill]=0.502393 E[y|unfill]=0.512262 adverse_pp=-0.986852
- local shadow_sim.parquet computation: adverse_pp(bid)=2.44065, adverse_pp(bid+1c)=-0.986852; no maker-priced ROI/EDGE claim is made

## 8. Guardrails
- synthetic_ask_roi_claims: none; no ROI/EDGE claim; all asks are real-vig book/Kalshi asks (ask>fair or real Kalshi ask), never translated_main_fair
- et_slate_date_joins: ET slate_date from game_start_utc (UTC -> America/New_York) for F3 coverage; no UTC [:10] slicing of nba_box/box-score JSONs
- full_f3_coverage: quote_time_log + results.jsonl multi-date audit (21 ET dates, 57,450 legs in the all-window audit)
- nov28_29_excluded: 2026-11-28/29 blackout excluded from the 2026-27 F3 diagnostic (NOV/FWD split)
- databases_read_only: no SQLite opened by this script (derived parquet/jsonl inputs only)
- maker_adverse_selection_sim: run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c)
- no_bets_or_apis: no bets, RFQs, live Kalshi endpoints, or trading API calls

## 9. Method note
- MAPIE (BSD-3) and Regression-UQ-Benchmark were reviewed; MAPIE 1.6 does not expose the classic SplitConformal entry points used by this pre-registered design and Regression-UQ-Benchmark is not published on PyPI, so the implemented conformal construction is the date-split isotonic calibrator with a calibration-set abstention threshold (see conformal.abstention_threshold.rule).

## 10. Verdict
- verdict: INCONCLUSIVE
- F3 coverage gate passes (>=15 ET dates, >=23000 legs); DISC-005 two-fold ask-shrink and the conformal calib/abstain log-loss improvements are not all positive with game-clustered 95% CIs excluding 0, so no promotion.

