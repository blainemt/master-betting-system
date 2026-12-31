# FBQ-976: Role-state features (minutes volatility, starter flips, DNP streaks) in a monotone GBDT instead of sequence nets

- Study: `FBQ-976` | generated: 2026-12-31T02:40:49Z | seed: 9762026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 1325 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | coverage gate=False
- Pre-registered primary test: `PTS_OVER_ALL` (ROLE vs B1_market_close on logloss)
- F3 status: INCONCLUSIVE (full_dec_gate=True, f3_test_et_dates=14) | F3 Design B test ET dates=14 | F3 test rows summed across cells=16045

## Bottom Line (strongest counterargument first)
- **Counterargument:** The prop line already prices minutes volatility, starter changes and DNP risk; role-state summaries are noisy game-to-game, and the real-vig close / Kalshi mid plus exact taker fees and bid-ask spread will exceed any small residual gain.
- **Verdict:** **NO EDGE**; confidence: moderate-high for NO EDGE on the pregame role-state ROI hypothesis; moderate for proper-score non-improvement; low for 2026-27 full-season extrapolation because only Dec-2026 F3 real-ask data exists.
- **Primary result:** PTS_OVER_ALL ROLE vs B1_market_close — F1 dLogLoss=0.003313725447517999, dBrier=0.0016223724772566992 (p_LL=0.9965017491254373); F2 dLogLoss=0.0029229985019381954, dBrier=0.001436736603818239 (p_LL=0.9995002498750625); F3 vs Kalshi_mid dLogLoss=0.01661044775179716, dBrier=0.005389954326959239 (p_LL=1.0); F3 vs B1 close n=269 dLogLoss=0.019303625488881617, dBrier=0.008874281122309447.
- **Primary pooled ROI (F1+F2+F3 real prices, fee-adjusted):** ALL roi=-0.11804667909855046 n=14131 dates=334 placebo=-0.11804667909855046; EDGE0 roi=-0.09602623671379662 n=1317 dates=256 placebo=-0.09919460568273493.
- **Frozen evaluator (F3 primary):** n=1346 hit_rate=0.4279346210995542 brier=0.1925359981605402 vs market=0.187146043833581 roi_post_fee=-0.06395495283210505; blind_recompute=REPRO_OK_NO_EDGE.

## Objective / Hypothesis
- **Parent diagnosis:** FBQ-954 found sequence nets lacked signal beyond recent means; FBQ-960 found coach-rotation PBP microstructure failed pregame. Simple role-state summaries may capture the same information with less variance.
- **Hypothesis:** Adding prior-only role-state features from box scores to a monotone-constrained GBDT residual over market close improves OOS log-loss vs market close on minutes-sensitive props. Both tails of minutes volatility (VOL_HI and VOL_LO) are tested because the direction of dispersion is uncertain.

## Data, Fixed Split and Coverage
- **Box player-games (role-state source):** unified rows=91,286 compact=90,951 + batch10 Dec extension=337; games=4,159 dates=554 range=['2023-10-24', '2026-12-26']; seasons={'2025': 26565, '2023': 26309, '2024': 26231, '2026': 12181}. Role feature coverage mean=0.972.
- **Historical panel (fs_nba_base real-vig consensus_main, 4 stats):** rows=73,146 games=1,284 dates=472 seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548} range=['2023-10-24', '2026-04-12']; fair==ask rate=0.000000 dropped=0; po+pu vig mean=0.0685; banned translated_main_fair used=0; 2026-27 historical season rows=0 (real-vig consensus ends 2026-04-12 -> full-season 2026-27 unavailable).
- **Historical role feature coverage mean=0.989; invented candidate coverage:** {'cand_min_range_10': 0.989, 'cand_usage_trend_5_15': 0.989, 'cand_dnp_risk_10': 0.995, 'cand_rest_x_vol': 0.974, 'cand_pace_x_mincv': 0.983, 'cand_mincv_x_zmean': 0.972, 'cand_starter_dnp_risk': 0.995, 'cand_minvol_x_absspread': 0.983, 'cand_pbp_q1_share': 0.0, 'cand_pbp_q4_share': 0.0, 'cand_pbp_stint_churn': 0.0}.
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero game overlap; Nov 28-29 excluded; ET slate dates already derived via America/New_York. 2026-27 test = Dec-2026 F3 canonical FBQ-911 Design B rolling-origin 3 folds (12-03..06 -> 12-07..13; 12-03..13 -> 12-14..19; 12-03..19 -> 12-21..26 box cap).
- **F3 panel (quote_time_log + results.jsonl + real Kalshi asks):** quote files=650 rows(all sports)=3,821,484; Dec settled all-sport sides=1,617,168 over 24 ET dates; Dec NBA props settled tickers=18,213 dates=21 sides=36,426; main-line pre-box rows=5679; featured rows=5679 dates=18 games=117 b1_close_matched=866; role feature coverage=0.9886; PBP candidate coverage={'cand_pbp_q1_share': 0.3407, 'cand_pbp_q4_share': 0.3407, 'cand_pbp_stint_churn': 0.3407}.
- **PBP mart coverage limitation:** feature_mart/pbp NBA files cover only ['2026-12-20,2026-12-21,2026-12-22,2026-12-23,2026-12-25,2026-12-26']; PBP candidates are WF-tested only within those dates (strict chronological rolling folds [{'fold': 'PBP_f1', 'train_start': '2026-12-21', 'train_end': '2026-12-21', 'test_start': '2026-12-22', 'test_end': '2026-12-22'}, {'fold': 'PBP_f2', 'train_start': '2026-12-21', 'train_end': '2026-12-22', 'test_start': '2026-12-23', 'test_end': '2026-12-26'}]); this is INCONCLUSIVE for multi-season PBP generalization.

## Data Source Verification
- `box_compact.parquet` matches `fs_nba_base.parquet` on 73,943 historical rows: minutes match 100%, pts/reb/ast/tpm actuals match 100%, (gid,pid) match 100%.
- `feature_mart/pbp/nba_player_box.parquet` player_id matches batch10 box pid 100% (1,306/1,306 rows).
- `data/odds_hist.db` not opened; all historical odds read from derived `research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` (real-vig consensus_main). No `translated_main_fair` rows.
- No maker-ROI claim; maker_fill_simulator not applicable because no maker claim is made. No SQLite touched.

## Pre-registered Primary Test (`PTS_OVER_ALL`, ROLE vs B1_market_close)
- Historical F1: dBrier=0.0016223724772566992 dLogLoss=0.003313725447517999 p_cons_LL=0.9965017491254373 n=6499 dates=161
- Historical F2: dBrier=0.001436736603818239 dLogLoss=0.0029229985019381954 p_cons_LL=0.9995002498750625 n=6286 dates=159
- F3 vs Kalshi_mid: dBrier=0.005389954326959239 dLogLoss=0.01661044775179716 p_cons_LL=1.0 n=1346 dates=14
- F3 vs B1_market_close: n=269 dBrier=0.008874281122309447 dLogLoss=0.019303625488881617

### Historical F1/F2 cell summary (ROLE dBrier / dLogLoss vs market close)
| fold | cell | n_train | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| F1 | PTS_OVER_ALL | 6356 | 6499 | 161 | +0.00162 | +0.00331 | +0.00068/+0.00588 | +0.00080/+0.00578 | 0.9965 |
| F1 | PTS_UNDER_ALL | 6356 | 6499 | 161 | +0.00162 | +0.00331 | +0.00065/+0.00590 | +0.00083/+0.00577 | 0.9945 |
| F1 | PTS_OVER_VOL_HI | 2000 | 2332 | 160 | +0.00814 | +0.01701 | +0.00881/+0.02499 | +0.00960/+0.02428 | 1.0000 |
| F1 | PTS_UNDER_VOL_HI | 2000 | 2332 | 160 | +0.00814 | +0.01701 | +0.00905/+0.02518 | +0.01002/+0.02439 | 1.0000 |
| F1 | PTS_OVER_VOL_LO | 2000 | 2053 | 161 | +0.00419 | +0.00908 | +0.00116/+0.01676 | +0.00198/+0.01572 | 0.9945 |
| F1 | PTS_UNDER_VOL_LO | 2000 | 2053 | 161 | +0.00419 | +0.00908 | +0.00111/+0.01644 | +0.00202/+0.01580 | 0.9955 |
| F1 | REB_OVER_ALL | 6393 | 6405 | 160 | +0.00197 | +0.00408 | +0.00149/+0.00668 | +0.00145/+0.00673 | 0.9990 |
| F1 | REB_UNDER_ALL | 6393 | 6405 | 160 | +0.00197 | +0.00408 | +0.00148/+0.00671 | +0.00136/+0.00690 | 0.9995 |
| F1 | REB_OVER_VOL_HI | 2009 | 2265 | 159 | +0.00847 | +0.01782 | +0.00972/+0.02556 | +0.00977/+0.02696 | 1.0000 |
| F1 | REB_UNDER_VOL_HI | 2009 | 2265 | 159 | +0.00847 | +0.01782 | +0.00980/+0.02566 | +0.00937/+0.02645 | 1.0000 |
| F1 | REB_OVER_VOL_LO | 2009 | 2043 | 160 | +0.00955 | +0.02017 | +0.01242/+0.02820 | +0.01195/+0.02840 | 1.0000 |
| F1 | REB_UNDER_VOL_LO | 2009 | 2043 | 160 | +0.00955 | +0.02017 | +0.01198/+0.02819 | +0.01196/+0.02869 | 1.0000 |
| F1 | AST_OVER_ALL | 6115 | 6241 | 160 | +0.00217 | +0.00454 | +0.00215/+0.00680 | +0.00246/+0.00667 | 1.0000 |
| F1 | AST_UNDER_ALL | 6115 | 6241 | 160 | +0.00217 | +0.00454 | +0.00231/+0.00686 | +0.00222/+0.00682 | 1.0000 |
| F1 | AST_OVER_VOL_HI | 1922 | 2178 | 159 | +0.00679 | +0.01497 | +0.00697/+0.02292 | +0.00769/+0.02268 | 1.0000 |
| F1 | AST_UNDER_VOL_HI | 1922 | 2178 | 159 | +0.00679 | +0.01497 | +0.00674/+0.02320 | +0.00770/+0.02255 | 1.0000 |
| F1 | AST_OVER_VOL_LO | 1922 | 1987 | 160 | +0.00884 | +0.01870 | +0.01093/+0.02683 | +0.01117/+0.02636 | 1.0000 |
| F1 | AST_UNDER_VOL_LO | 1922 | 1987 | 160 | +0.00884 | +0.01870 | +0.01015/+0.02705 | +0.01117/+0.02599 | 1.0000 |
| F1 | 3PT_OVER_ALL | 5717 | 5865 | 160 | +0.00236 | +0.00505 | +0.00158/+0.00855 | +0.00193/+0.00812 | 1.0000 |
| F1 | 3PT_UNDER_ALL | 5716 | 5858 | 160 | +0.00224 | +0.00476 | +0.00169/+0.00786 | +0.00173/+0.00800 | 0.9985 |
| F1 | 3PT_OVER_VOL_HI | 1794 | 2045 | 158 | +0.00761 | +0.01631 | +0.00815/+0.02459 | +0.00852/+0.02422 | 1.0000 |
| F1 | 3PT_UNDER_VOL_HI | 1793 | 2039 | 158 | +0.00830 | +0.01776 | +0.00927/+0.02616 | +0.00992/+0.02568 | 1.0000 |
| F1 | 3PT_OVER_VOL_LO | 1793 | 1866 | 160 | +0.00977 | +0.02102 | +0.01199/+0.03019 | +0.01208/+0.02954 | 1.0000 |
| F1 | 3PT_UNDER_VOL_LO | 1793 | 1866 | 160 | +0.00977 | +0.02102 | +0.01145/+0.03034 | +0.01178/+0.03004 | 1.0000 |
| F2 | PTS_OVER_ALL | 12855 | 6286 | 159 | +0.00144 | +0.00292 | +0.00107/+0.00493 | +0.00117/+0.00477 | 0.9995 |
| F2 | PTS_UNDER_ALL | 12855 | 6286 | 159 | +0.00144 | +0.00292 | +0.00103/+0.00490 | +0.00114/+0.00477 | 1.0000 |
| F2 | PTS_OVER_VOL_HI | 4332 | 2123 | 159 | +0.00330 | +0.00696 | +0.00134/+0.01267 | +0.00138/+0.01256 | 0.9930 |
| F2 | PTS_UNDER_VOL_HI | 4332 | 2123 | 159 | +0.00330 | +0.00696 | +0.00120/+0.01277 | +0.00133/+0.01263 | 0.9950 |
| F2 | PTS_OVER_VOL_LO | 4053 | 1924 | 159 | +0.00631 | +0.01308 | +0.00668/+0.01931 | +0.00709/+0.01885 | 1.0000 |
| F2 | PTS_UNDER_VOL_LO | 4053 | 1924 | 159 | +0.00631 | +0.01308 | +0.00642/+0.01981 | +0.00653/+0.01942 | 1.0000 |
| F2 | REB_OVER_ALL | 12798 | 6140 | 159 | +0.00078 | +0.00160 | -0.00029/+0.00359 | -0.00025/+0.00352 | 0.9615 |
| F2 | REB_UNDER_ALL | 12798 | 6140 | 159 | +0.00078 | +0.00160 | -0.00035/+0.00358 | -0.00027/+0.00355 | 0.9550 |
| F2 | REB_OVER_VOL_HI | 4274 | 1997 | 159 | +0.00396 | +0.00816 | +0.00212/+0.01395 | +0.00280/+0.01360 | 0.9990 |
| F2 | REB_UNDER_VOL_HI | 4274 | 1997 | 159 | +0.00396 | +0.00816 | +0.00211/+0.01417 | +0.00277/+0.01360 | 0.9975 |
| F2 | REB_OVER_VOL_LO | 4052 | 1923 | 159 | +0.00146 | +0.00295 | -0.00214/+0.00819 | -0.00212/+0.00805 | 0.8701 |
| F2 | REB_UNDER_VOL_LO | 4052 | 1923 | 159 | +0.00146 | +0.00295 | -0.00227/+0.00846 | -0.00210/+0.00786 | 0.8711 |
| F2 | AST_OVER_ALL | 12356 | 5638 | 159 | +0.00078 | +0.00166 | -0.00027/+0.00371 | -0.00034/+0.00370 | 0.9555 |
| F2 | AST_UNDER_ALL | 12356 | 5638 | 159 | +0.00078 | +0.00166 | -0.00035/+0.00366 | -0.00035/+0.00378 | 0.9465 |
| F2 | AST_OVER_VOL_HI | 4100 | 1763 | 158 | +0.00024 | +0.00058 | -0.00550/+0.00678 | -0.00535/+0.00657 | 0.5857 |
| F2 | AST_UNDER_VOL_HI | 4100 | 1763 | 158 | +0.00024 | +0.00058 | -0.00515/+0.00682 | -0.00581/+0.00641 | 0.5922 |
| F2 | AST_OVER_VOL_LO | 3909 | 1831 | 159 | +0.00524 | +0.01094 | +0.00516/+0.01689 | +0.00514/+0.01669 | 1.0000 |
| F2 | AST_UNDER_VOL_LO | 3909 | 1831 | 159 | +0.00524 | +0.01094 | +0.00521/+0.01655 | +0.00500/+0.01677 | 1.0000 |
| F2 | 3PT_OVER_ALL | 11582 | 5484 | 159 | +0.00024 | +0.00054 | -0.00163/+0.00272 | -0.00151/+0.00286 | 0.6937 |
| F2 | 3PT_UNDER_ALL | 11574 | 5484 | 159 | +0.00035 | +0.00075 | -0.00126/+0.00292 | -0.00143/+0.00282 | 0.7671 |
| F2 | 3PT_OVER_VOL_HI | 3839 | 1736 | 159 | +0.00401 | +0.00857 | +0.00278/+0.01460 | +0.00264/+0.01394 | 0.9995 |
| F2 | 3PT_UNDER_VOL_HI | 3832 | 1736 | 159 | +0.00234 | +0.00502 | -0.00096/+0.01070 | -0.00087/+0.01073 | 0.9565 |
| F2 | 3PT_OVER_VOL_LO | 3659 | 1749 | 159 | +0.00404 | +0.00847 | +0.00301/+0.01440 | +0.00283/+0.01420 | 0.9990 |
| F2 | 3PT_UNDER_VOL_LO | 3659 | 1749 | 159 | +0.00404 | +0.00847 | +0.00291/+0.01375 | +0.00297/+0.01395 | 1.0000 |

### F3 Design B cell summary (ROLE dBrier / dLogLoss vs Kalshi mid)
| cell | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---:|---:|---:|---:|---|---|---:|
| PTS_OVER_ALL | 1346 | 14 | +0.00539 | +0.01661 | +0.00577/+0.02743 | +0.00618/+0.02732 | 1.0000 |
| PTS_UNDER_ALL | 1337 | 14 | +0.00581 | +0.01818 | +0.00701/+0.02919 | +0.00808/+0.02950 | 1.0000 |
| PTS_OVER_VOL_HI | 291 | 14 | +0.01152 | +0.03492 | +0.01182/+0.05919 | +0.01029/+0.06244 | 1.0000 |
| PTS_UNDER_VOL_HI | 287 | 14 | +0.01327 | +0.03699 | +0.01578/+0.05794 | +0.01394/+0.06246 | 1.0000 |
| PTS_OVER_VOL_LO | 589 | 14 | +0.00741 | +0.02435 | +0.00848/+0.03967 | +0.00938/+0.04135 | 1.0000 |
| PTS_UNDER_VOL_LO | 588 | 14 | +0.00767 | +0.02449 | +0.00847/+0.04180 | +0.00852/+0.04201 | 0.9995 |
| REB_OVER_ALL | 1311 | 14 | +0.00697 | +0.02054 | +0.00722/+0.03502 | +0.00659/+0.03730 | 0.9985 |
| REB_UNDER_ALL | 1306 | 14 | +0.00681 | +0.02026 | +0.00642/+0.03405 | +0.00692/+0.03644 | 0.9985 |
| REB_OVER_VOL_HI | 270 | 14 | +0.00885 | +0.02211 | +0.00668/+0.03871 | +0.00593/+0.04299 | 0.9985 |
| REB_UNDER_VOL_HI | 267 | 14 | +0.00783 | +0.01930 | +0.00493/+0.03418 | +0.00425/+0.03811 | 0.9970 |
| REB_OVER_VOL_LO | 588 | 14 | +0.00678 | +0.02017 | +0.00001/+0.04053 | -0.00316/+0.04488 | 0.9750 |
| REB_UNDER_VOL_LO | 587 | 14 | +0.00785 | +0.02344 | +0.00228/+0.04456 | -0.00006/+0.05012 | 0.9835 |
| AST_OVER_ALL | 1085 | 14 | +0.00751 | +0.02242 | +0.00876/+0.03665 | +0.01575/+0.03190 | 1.0000 |
| AST_UNDER_ALL | 1028 | 14 | +0.00822 | +0.02411 | +0.00975/+0.03943 | +0.01583/+0.03377 | 1.0000 |
| AST_OVER_VOL_HI | 186 | 14 | +0.00099 | +0.00302 | -0.01741/+0.02361 | -0.01377/+0.02196 | 0.6377 |
| AST_UNDER_VOL_HI | 175 | 14 | -0.00083 | -0.00287 | -0.00744/+0.00141 | -0.00597/+0.00076 | 0.1039 |
| AST_OVER_VOL_LO | 544 | 14 | +0.00268 | +0.00882 | -0.00426/+0.02401 | -0.00952/+0.03343 | 0.8911 |
| AST_UNDER_VOL_LO | 526 | 14 | +0.00224 | +0.00806 | -0.00563/+0.02453 | -0.00979/+0.03376 | 0.8486 |
| 3PT_OVER_ALL | 1141 | 14 | +0.00858 | +0.02765 | +0.01412/+0.04071 | +0.01370/+0.03891 | 1.0000 |
| 3PT_UNDER_ALL | 1132 | 14 | +0.00768 | +0.02619 | +0.01186/+0.04191 | +0.01374/+0.03710 | 1.0000 |
| 3PT_OVER_VOL_HI | 203 | 14 | -0.00068 | +0.00046 | -0.01129/+0.01217 | -0.00435/+0.00415 | 0.6132 |
| 3PT_UNDER_VOL_HI | 200 | 14 | +0.00081 | +0.00346 | -0.00997/+0.01702 | -0.00531/+0.01092 | 0.8166 |
| 3PT_OVER_VOL_LO | 532 | 14 | +0.00299 | +0.01450 | -0.00302/+0.03346 | +0.00187/+0.02369 | 0.9855 |
| 3PT_UNDER_VOL_LO | 526 | 14 | +0.00259 | +0.01292 | -0.00685/+0.03216 | +0.00067/+0.02191 | 0.9795 |

## Role-state Increment over BASE (ROLE_vs_BASE, paired OOS)
| fold | cell | dBrier ROLE-BASE | dLogLoss ROLE-BASE | p_cons_LL |
|---|---|---:|---:|---:|
| F1 | PTS_OVER_ALL | -0.00038 | -0.00075 | 0.2324 |
| F1 | PTS_UNDER_ALL | -0.00038 | -0.00075 | 0.2369 |
| F1 | PTS_OVER_VOL_HI | +0.00382 | +0.00808 | 0.9915 |
| F1 | PTS_UNDER_VOL_HI | +0.00382 | +0.00808 | 0.9955 |
| F1 | PTS_OVER_VOL_LO | +0.00110 | +0.00262 | 0.8201 |
| F1 | PTS_UNDER_VOL_LO | +0.00110 | +0.00262 | 0.7926 |
| F1 | REB_OVER_ALL | +0.00054 | +0.00115 | 0.8671 |
| F1 | REB_UNDER_ALL | +0.00054 | +0.00115 | 0.8656 |
| F1 | REB_OVER_VOL_HI | +0.00426 | +0.00888 | 0.9995 |
| F1 | REB_UNDER_VOL_HI | +0.00426 | +0.00888 | 0.9995 |
| F1 | REB_OVER_VOL_LO | +0.00178 | +0.00400 | 0.8676 |
| F1 | REB_UNDER_VOL_LO | +0.00178 | +0.00400 | 0.8766 |
| F1 | AST_OVER_ALL | +0.00088 | +0.00186 | 0.9645 |
| F1 | AST_UNDER_ALL | +0.00088 | +0.00186 | 0.9625 |
| F1 | AST_OVER_VOL_HI | +0.00209 | +0.00484 | 0.9515 |
| F1 | AST_UNDER_VOL_HI | +0.00209 | +0.00484 | 0.9515 |
| F1 | AST_OVER_VOL_LO | +0.00010 | +0.00053 | 0.5717 |
| F1 | AST_UNDER_VOL_LO | +0.00010 | +0.00053 | 0.5907 |
| F1 | 3PT_OVER_ALL | -0.00073 | -0.00152 | 0.1154 |
| F1 | 3PT_UNDER_ALL | -0.00072 | -0.00153 | 0.1074 |
| F1 | 3PT_OVER_VOL_HI | -0.00138 | -0.00301 | 0.2034 |
| F1 | 3PT_UNDER_VOL_HI | -0.00021 | -0.00058 | 0.4458 |
| F1 | 3PT_OVER_VOL_LO | -0.00016 | -0.00029 | 0.4923 |
| F1 | 3PT_UNDER_VOL_LO | -0.00016 | -0.00029 | 0.4783 |
| F2 | PTS_OVER_ALL | -0.00053 | -0.00109 | 0.0865 |
| F2 | PTS_UNDER_ALL | -0.00053 | -0.00109 | 0.0880 |
| F2 | PTS_OVER_VOL_HI | -0.00205 | -0.00395 | 0.0615 |
| F2 | PTS_UNDER_VOL_HI | -0.00205 | -0.00395 | 0.0615 |
| F2 | PTS_OVER_VOL_LO | +0.00156 | +0.00320 | 0.9245 |
| F2 | PTS_UNDER_VOL_LO | +0.00156 | +0.00320 | 0.9200 |
| F2 | REB_OVER_ALL | -0.00005 | -0.00010 | 0.4613 |
| F2 | REB_UNDER_ALL | -0.00005 | -0.00010 | 0.4398 |
| F2 | REB_OVER_VOL_HI | +0.00032 | +0.00070 | 0.6292 |
| F2 | REB_UNDER_VOL_HI | +0.00032 | +0.00070 | 0.6122 |
| F2 | REB_OVER_VOL_LO | -0.00000 | -0.00000 | 0.4933 |
| F2 | REB_UNDER_VOL_LO | -0.00000 | -0.00000 | 0.4938 |
| F2 | AST_OVER_ALL | -0.00018 | -0.00034 | 0.3343 |
| F2 | AST_UNDER_ALL | -0.00018 | -0.00034 | 0.3553 |
| F2 | AST_OVER_VOL_HI | -0.00175 | -0.00358 | 0.0415 |
| F2 | AST_UNDER_VOL_HI | -0.00175 | -0.00358 | 0.0500 |
| F2 | AST_OVER_VOL_LO | +0.00203 | +0.00430 | 0.9595 |
| F2 | AST_UNDER_VOL_LO | +0.00203 | +0.00430 | 0.9510 |
| F2 | 3PT_OVER_ALL | +0.00049 | +0.00104 | 0.8851 |
| F2 | 3PT_UNDER_ALL | +0.00065 | +0.00135 | 0.9310 |
| F2 | 3PT_OVER_VOL_HI | +0.00135 | +0.00270 | 0.8371 |
| F2 | 3PT_UNDER_VOL_HI | -0.00033 | -0.00081 | 0.3893 |
| F2 | 3PT_OVER_VOL_LO | +0.00119 | +0.00258 | 0.8301 |
| F2 | 3PT_UNDER_VOL_LO | +0.00119 | +0.00258 | 0.8301 |
| F3 | PTS_OVER_ALL | +0.00078 | +0.00271 | 0.7126 |
| F3 | PTS_UNDER_ALL | +0.00127 | +0.00443 | 0.8296 |
| F3 | PTS_OVER_VOL_HI | +0.00425 | +0.00919 | 0.9250 |
| F3 | PTS_UNDER_VOL_HI | +0.00512 | +0.00949 | 0.9155 |
| F3 | PTS_OVER_VOL_LO | +0.00199 | +0.00820 | 0.9520 |
| F3 | PTS_UNDER_VOL_LO | +0.00197 | +0.00784 | 0.9625 |
| F3 | REB_OVER_ALL | +0.00302 | +0.00695 | 0.9005 |
| F3 | REB_UNDER_ALL | +0.00254 | +0.00672 | 0.9090 |
| F3 | REB_OVER_VOL_HI | -0.00214 | -0.00794 | 0.1659 |
| F3 | REB_UNDER_VOL_HI | -0.00233 | -0.00703 | 0.0755 |
| F3 | REB_OVER_VOL_LO | -0.00151 | -0.00323 | 0.2839 |
| F3 | REB_UNDER_VOL_LO | +0.00011 | +0.00156 | 0.6102 |
| F3 | AST_OVER_ALL | -0.00074 | -0.00215 | 0.3578 |
| F3 | AST_UNDER_ALL | -0.00021 | +0.00012 | 0.5307 |
| F3 | AST_OVER_VOL_HI | +0.00223 | +0.00632 | 1.0000 |
| F3 | AST_UNDER_VOL_HI | +0.00011 | +0.00008 | 0.5627 |
| F3 | AST_OVER_VOL_LO | +0.00188 | +0.00692 | 0.9450 |
| F3 | AST_UNDER_VOL_LO | +0.00058 | +0.00326 | 0.7751 |
| F3 | 3PT_OVER_ALL | +0.00044 | +0.00160 | 0.6842 |
| F3 | 3PT_UNDER_ALL | +0.00005 | +0.00080 | 0.5597 |
| F3 | 3PT_OVER_VOL_HI | +0.00450 | +0.01128 | 0.9665 |
| F3 | 3PT_UNDER_VOL_HI | +0.00671 | +0.01620 | 0.9890 |
| F3 | 3PT_OVER_VOL_LO | +0.00170 | +0.00482 | 0.9155 |
| F3 | 3PT_UNDER_VOL_LO | +0.00058 | +0.00178 | 0.7621 |

## Autonomous Candidate Discovery (all invented, verified columns, WF OOS, included in BH/Holm)
| candidate | verified source columns | coverage | hist F1/F2 test | F3 test |
|---|---|---:|---|---|
| cand_min_range_10 | box_compact min (rolling range last 10 played) | 0.989 | F1 PTS_OVER_ALL dLL=+0.00472 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00315 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00273 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00517 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01634 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01882 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02214 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02498 qBH=1.0 |
| cand_usage_trend_5_15 | box_compact fga,tov,min (usage proxy trend) | 0.989 | F1 PTS_OVER_ALL dLL=+0.00404 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00252 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00234 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00641 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01643 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01519 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02657 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02301 qBH=1.0 |
| cand_dnp_risk_10 | box_compact dnp (rate x streak) | 0.995 | F1 PTS_OVER_ALL dLL=+0.00440 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00286 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00217 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00594 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01514 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01443 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02506 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02571 qBH=1.0 |
| cand_rest_x_vol | fs_nba_base rest_days, box_compact min (interaction) | 0.974 | F1 PTS_OVER_ALL dLL=+0.00441 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00357 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00422 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00544 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01256 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01909 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02306 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02393 qBH=1.0 |
| cand_pace_x_mincv | fs_nba_base pace_game, box_compact min (interaction) | 0.983 | F1 PTS_OVER_ALL dLL=+0.00419 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00239 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00311 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00535 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01185 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01857 qBH=1.0; F3 AST_OVER_ALL dLL=+0.01791 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.01961 qBH=1.0 |
| cand_mincv_x_zmean | fs_nba_base z_mean, box_compact min (interaction) | 0.972 | F1 PTS_OVER_ALL dLL=+0.00418 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00459 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00316 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00750 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01831 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01576 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02634 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02413 qBH=1.0 |
| cand_starter_dnp_risk | box_compact starter,dnp (rate product) | 0.995 | F1 PTS_OVER_ALL dLL=+0.00440 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00286 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00217 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00594 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01522 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01363 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02501 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02518 qBH=1.0 |
| cand_minvol_x_absspread | fs_nba_base blowout_proxy, box_compact min (interaction) | 0.983 | F1 PTS_OVER_ALL dLL=+0.00495 qBH=1.0; F1 REB_OVER_ALL dLL=+0.00269 qBH=1.0; F1 AST_OVER_ALL dLL=+0.00243 qBH=1.0; F1 3PT_OVER_ALL dLL=+0.00563 qBH=1.0 | F3 PTS_OVER_ALL dLL=+0.01817 qBH=1.0; F3 REB_OVER_ALL dLL=+0.01711 qBH=1.0; F3 AST_OVER_ALL dLL=+0.02506 qBH=1.0; F3 3PT_OVER_ALL dLL=+0.02519 qBH=1.0 |
| cand_pbp_q1_share | feature_mart/pbp nba_player_box q1_minutes,minutes_box | 0.341 | n/a | F3_PBP PTS_OVER_ALL dLL=-0.01757 qBH=1.0; F3_PBP REB_OVER_ALL dLL=+0.01488 qBH=1.0; F3_PBP AST_OVER_ALL dLL=+0.01191 qBH=1.0; F3_PBP 3PT_OVER_ALL dLL=+0.01692 qBH=1.0 |
| cand_pbp_q4_share | feature_mart/pbp nba_player_box q4_minutes,minutes_box | 0.341 | n/a | F3_PBP PTS_OVER_ALL dLL=-0.02491 qBH=1.0; F3_PBP REB_OVER_ALL dLL=-0.01013 qBH=1.0; F3_PBP AST_OVER_ALL dLL=+0.00534 qBH=1.0; F3_PBP 3PT_OVER_ALL dLL=+0.01828 qBH=1.0 |
| cand_pbp_stint_churn | feature_mart/pbp nba_stints rows + nba_player_box minutes_box | 0.341 | n/a | F3_PBP PTS_OVER_ALL dLL=+0.00536 qBH=1.0; F3_PBP REB_OVER_ALL dLL=+0.01315 qBH=1.0; F3_PBP AST_OVER_ALL dLL=+0.01010 qBH=1.0; F3_PBP 3PT_OVER_ALL dLL=+0.02269 qBH=1.0 |

## Empirical Role-Volatility Coupling (high vs low 2023-24 q67/q33 role_min_cv_10)
| stat | outcome | delta (hi-lo) | CI_gid | CI_date | p_cons |
|---|---|---:|---|---|---:|
| pts | resid_line | +0.3059 | [+0.0846, +0.5404] | [+0.0703, +0.5372] | 0.0095 |
| pts | resid_mkt | -0.0024 | [-0.0210, +0.0169] | [-0.0212, +0.0168] | 0.5937 |
| reb | resid_line | +0.0087 | [-0.0849, +0.1079] | [-0.0933, +0.1131] | 0.4408 |
| reb | resid_mkt | -0.0156 | [-0.0347, +0.0024] | [-0.0341, +0.0035] | 0.9555 |
| ast | resid_line | -0.0360 | [-0.1115, +0.0384] | [-0.1078, +0.0379] | 0.8366 |
| ast | resid_mkt | -0.0224 | [-0.0399, -0.0041] | [-0.0386, -0.0052] | 0.9935 |
| tpm | resid_line | +0.0459 | [-0.0068, +0.1001] | [-0.0102, +0.0994] | 0.0475 |
| tpm | resid_mkt | -0.0006 | [-0.0190, +0.0184] | [-0.0181, +0.0176] | 0.5397 |

## Multiplicity & Gates
- Tests by family: {'hist_score': {'n': 192, 'bh_le_005': 0, 'holm_le_005': 0}, 'hist_score_role_vs_base': {'n': 96, 'bh_le_005': 0, 'holm_le_005': 0}, 'hist_candidate': {'n': 128, 'bh_le_005': 0, 'holm_le_005': 0}, 'hist_roi': {'n': 288, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_score_mid': {'n': 96, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_score_close': {'n': 96, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_roi': {'n': 141, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_score_role_vs_base': {'n': 48, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_candidate': {'n': 64, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_candidate_pbp': {'n': 24, 'bh_le_005': 0, 'holm_le_005': 0}, 'pooled_roi': {'n': 144, 'bh_le_005': 0, 'holm_le_005': 0}, 'empirical': {'n': 8, 'bh_le_005': 0, 'holm_le_005': 0}}
- BH q<=0.05: 0 (beneficial 0); Holm<=0.05: 0 (beneficial 0)
- ROI passing all ROI gates: []; EDGE candidates: []
- Hist cells where ROLE beats B1 close on both Brier and log-loss: []
- F3 cells where ROLE beats Kalshi mid on both metrics: []
- F3 cells where ROLE beats B1 close on both metrics: []

## Interpretation
- **Why NO EDGE:** the market close / Kalshi mid is already at the information frontier for public box-score role summaries; prior-only minutes volatility, starter flips and DNP streaks do not beat the market on both Brier and log-loss with clustered CI support, and after exact ceil taker fees and spread the real-price ROI is not positive with both clustered CI lower bounds > 0 and BH/Holm significance.
- The monotone GBDT residual over market logit is a small correction: BASE and ROLE both stay close to market, and the role-state increment does not replicate consistently across F1/F2/F3 or across stats and tails.
- **Next branch 1:** live/in-game role-state update at first rotation event (minutes-so-far + foul trouble + blowout state) evaluated on strict pre-tip line with real Kalshi fills and a fill-conditional maker simulation before any maker claim.
- **Next branch 2:** acquire multi-season real-vig consensus/2026-27 full-season and full multi-season PBP stint coverage (beyond 6 Dec dates) plus player injury/availability snapshots to measure whether role-state adds value only when availability news is stale; pre-register on >=15 ET-date forward window.

## Artifacts
- Script: `research/freebuff_runs/fbq976_ml_role_state_features_from_box_minutes_volatility.py`; metrics JSON: `fbq976_ml_role_state_features_from_box_minutes_volatility.json`; report: `fbq976_ml_role_state_features_from_box_minutes_volatility.md`; OOS preds CSV kept=False (kept only if EDGE or DEPLOYABLE FIX); intermediate work files and temp prediction CSVs deleted after run.

## Guardrails / Compliance
- No SQLite database opened or changed; all inputs read-only derived files; no WAL/SHM touched; no secrets printed; no bets/trading APIs; no recorder/live process touched.
- No translated_main_fair synthetic rows used; historical real-vig consensus_main + real Kalshi asks only; exact ceil taker fee; spread<=0.05 on Kalshi quotes; DNP/void excluded; ET slate dates via America/New_York; no Nov 28-29 fitting.
- No maker-ROI claim. No independent SGP baseline. Git commit local only on own files; no push.

